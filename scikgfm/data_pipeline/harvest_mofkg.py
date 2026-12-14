"""Phase 0.5 provenance harvest — mofkg.

Each edge in mofkg has provenance = 'kgfm:{num}' where {num} is the basename
of the source JSON file (one JSON per paper, from the KGFM GitHub repo).
The MOFAbstracttext.zip (same repo) contains {num}.txt files with:
  TI <paper title>
  AB <abstract text>

Year extraction priority order (no fabrication, no guessing):
  1. (C) YYYY copyright notice in the abstract text        (~14% of papers, direct)
  2. CY YYYY conference-year tag in the abstract text      (~ 3% of papers, direct)
  3. DOI embedded in abstract text → Crossref year         (<0.1% of papers)
  4. Crossref bibliographic title search (resumable cache) (remaining papers)

DOI sources (priority order):
  a. Embedded in abstract text (from WoS publisher footnote)
  b. OpenAlex title-search doi — only used if mofkg_oa_title.json cache exists
     and contains a non-empty doi for that normalized title

The Crossref title search takes a long time for all ~56K unresolved papers
(resumable: each run picks up from the persistent cache).  A single run gets
direct-year papers (strategies 1-3) to parquet immediately at 100%, then extends
coverage as Crossref responses accumulate.

Constraints:
  - Additive only: row count / core columns / other KGs untouched.
  - Only data/processed/mofkg/triples.parquet is rewritten.
  - Never fabricates a year.

Run:
  python data_pipeline/harvest_mofkg.py

Re-run to extend year coverage (uses cache; only unresolved titles are re-queried).
"""
from __future__ import annotations

import json
import os
import re
import socket
import time
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
PROC = os.path.join(DATA_ROOT, "processed")
RAW = os.path.join(DATA_ROOT, "raw")
CACHE_DIR = os.path.join(RAW, "_provenance_cache")
os.makedirs(CACHE_DIR, exist_ok=True)

ABSTRACT_ZIP = os.path.join(RAW, "mofkg", "MOFAbstracttext.zip")
TRIPLES_PATH = os.path.join(PROC, "mofkg", "triples.parquet")
CROSSREF_CACHE = os.path.join(CACHE_DIR, "mofkg_title_year.json")  # {norm_title: year_str}
DOI_CACHE = os.path.join(CACHE_DIR, "mofkg_doi_year.json")          # {doi: year_str}
OA_CACHE = os.path.join(CACHE_DIR, "mofkg_oa_title.json")           # {norm_title: [year, doi]}

MAILTO = os.environ.get("SCIKGFM_CONTACT_EMAIL", "")
_COPYRIGHT_RE = re.compile(r"\([Cc]\)\s*((?:19|20)\d{2})")
_CONF_YEAR_RE = re.compile(r"\bCY\s+\S+\s+\S+,\s*((?:19|20)\d{2})")
_DOI_RE = re.compile(r"(10\.\d{4,}/[^\s\])\(,;]+)")

# Crossref title search: 12 threads (Crossref polite pool tolerates it w/ mailto);
# bibliographic search is ~1-2s/req so concurrency is the only lever. Resumable cache.
CROSSREF_WORKERS = 12
CROSSREF_BATCH = 240
CROSSREF_BATCH_SLEEP = 0.02  # sleep between batch submissions (not per-query)


def _extract_ti(content: str) -> str:
    for line in content.split("\n"):
        line = line.strip()
        if line.startswith("TI "):
            return line[3:].strip()
    return ""


def _norm(t: str) -> str:
    return " ".join(str(t).strip().lower().split())


def _api_get(url: str, timeout: int = 12) -> dict | None:
    """HTTP GET with robust socket-level timeout."""
    old = socket.getdefaulttimeout()
    try:
        socket.setdefaulttimeout(timeout)
        req = urllib.request.Request(
            url, headers={"User-Agent": f"SciKG-Transfer/0.5 (mailto:{MAILTO})"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except Exception:
        return None
    finally:
        socket.setdefaulttimeout(old)


def _crossref_doi_years(dois: list[str]) -> dict:
    """Resolve {doi: 'YYYY'} for embedded DOIs; persistent cache."""
    cache = json.load(open(DOI_CACHE)) if os.path.exists(DOI_CACHE) else {}
    todo = [d for d in dict.fromkeys(dois) if d and d not in cache]
    print(f"  crossref-doi: {len(dict.fromkeys(dois))} unique, {len(todo)} to resolve "
          f"({len(dict.fromkeys(dois)) - len(todo)} cached)", flush=True)
    for k, d in enumerate(todo):
        url = ("https://api.crossref.org/works/" + urllib.parse.quote(d, safe="")
               + "?mailto=" + MAILTO)
        yr = ""
        resp = _api_get(url)
        if resp:
            msg = resp.get("message") or {}
            for key in ("published-print", "published-online", "issued", "created"):
                dp = (msg.get(key) or {}).get("date-parts") or []
                if dp and dp[0] and dp[0][0]:
                    yr = str(dp[0][0])
                    break
        cache[d] = yr
        time.sleep(0.1)
    json.dump(cache, open(DOI_CACHE, "w"))
    return cache


def _crossref_title_years(need: dict[str, str]) -> dict:
    """Resolve {norm_title: 'YYYY'} via Crossref bibliographic search.

    Processes in small batches with 3 threads; saves cache after each batch.
    The cache is persistent — re-runs skip already-resolved titles.
    """
    cache = json.load(open(CROSSREF_CACHE)) if os.path.exists(CROSSREF_CACHE) else {}
    todo = [(k, v) for k, v in need.items() if k and k not in cache]
    print(f"  crossref-title: {len(need)} titles, {len(todo)} to resolve "
          f"({len(need) - len(todo)} cached)", flush=True)

    def _one(args):
        kk, t = args
        url = ("https://api.crossref.org/works?rows=1&query.bibliographic="
               + urllib.parse.quote(str(t)) + "&mailto=" + MAILTO)
        resp = _api_get(url)
        yr = ""
        if resp:
            items = (resp.get("message") or {}).get("items", [])
            if items:
                for key in ("published-print", "published-online", "issued", "created"):
                    dp = (items[0].get(key) or {}).get("date-parts") or []
                    if dp and dp[0] and dp[0][0]:
                        yr = str(dp[0][0])
                        break
        return kk, yr

    done = 0
    with ThreadPoolExecutor(max_workers=CROSSREF_WORKERS) as ex:
        for batch_start in range(0, len(todo), CROSSREF_BATCH):
            batch = todo[batch_start: batch_start + CROSSREF_BATCH]
            for kk, yr in ex.map(_one, batch):
                cache[kk] = yr
                done += 1
            json.dump(cache, open(CROSSREF_CACHE, "w"))
            print(f"  crossref-title {done}/{len(todo)} done", flush=True)
            time.sleep(CROSSREF_BATCH_SLEEP)

    json.dump(cache, open(CROSSREF_CACHE, "w"))
    return cache


def _rewrite(df: pd.DataFrame):
    """Assert row count == on-disk, then overwrite."""
    n0 = len(pd.read_parquet(TRIPLES_PATH, columns=["head_id"]))
    assert len(df) == n0, f"row count changed {n0}->{len(df)} (refusing to write)"
    df.to_parquet(TRIPLES_PATH, index=False)
    yr = df["year"].astype(str).str.len().gt(0).sum()
    doi = df["doi"].astype(str).str.len().gt(0).sum()
    n = len(df)
    years_vals = sorted(
        int(y) for y in df["year"][df["year"].astype(str).str.len().gt(0)])
    span = f"  span={years_vals[0]}-{years_vals[-1]}" if years_vals else ""
    print(f"[mofkg] {n} triples | year {yr} ({100*yr/max(1,n):.1f}%)"
          f" | doi {doi} ({100*doi/max(1,n):.1f}%){span}", flush=True)


def harvest_mofkg():
    # ------------------------------------------------------------------
    # 1. Load triples
    # ------------------------------------------------------------------
    df = pd.read_parquet(TRIPLES_PATH)
    print(f"[mofkg] loaded {len(df)} triples", flush=True)

    # ------------------------------------------------------------------
    # 2. Read abstract zip
    # ------------------------------------------------------------------
    if not os.path.exists(ABSTRACT_ZIP):
        raise FileNotFoundError(
            f"MOFAbstracttext.zip not found at {ABSTRACT_ZIP}.\n"
            "Download from: https://raw.githubusercontent.com/MontageBai/KGFM/main/"
            "Abstract%%20Text/MOFAbstracttext.zip"
        )

    print("[mofkg] reading abstract zip ...", flush=True)
    z = zipfile.ZipFile(ABSTRACT_ZIP)
    zip_index = {name.replace(".txt", ""): name
                 for name in z.namelist() if name.endswith(".txt")}

    prov_re = re.compile(r"^kgfm:(\d+)$")
    unique_nums = set()
    for p in df["provenance"].dropna().unique():
        m = prov_re.match(str(p))
        if m:
            unique_nums.add(m.group(1))
    print(f"[mofkg] unique paper nums in triples: {len(unique_nums)}", flush=True)

    # ------------------------------------------------------------------
    # 3. Parse each abstract file
    # ------------------------------------------------------------------
    num2yr: dict[str, str] = {}
    num2doi: dict[str, str] = {}
    num2title: dict[str, str] = {}
    num2norm: dict[str, str] = {}

    for num in unique_nums:
        fname = zip_index.get(num)
        if fname is None:
            continue
        content = z.read(fname).decode("utf-8", errors="replace").strip()

        mc = _COPYRIGHT_RE.search(content)
        if mc:
            num2yr[num] = mc.group(1)
        else:
            mcy = _CONF_YEAR_RE.search(content)
            if mcy:
                num2yr[num] = mcy.group(1)

        md = _DOI_RE.search(content)
        if md:
            doi_str = md.group(1).rstrip(".,)")
            if doi_str:
                num2doi[num] = doi_str

        ti = _extract_ti(content)
        if ti:
            num2title[num] = ti
            num2norm[num] = _norm(ti)

    print(f"[mofkg] direct year (copyright/conf): {len(num2yr)}", flush=True)
    print(f"[mofkg] DOI in abstract text: {len(num2doi)}", flush=True)

    # ------------------------------------------------------------------
    # 4. Crossref DOI lookup (for embedded DOIs)
    # ------------------------------------------------------------------
    if num2doi:
        doi_yr = _crossref_doi_years(list(num2doi.values()))
        for num, doi_str in num2doi.items():
            if num not in num2yr:
                yr = doi_yr.get(doi_str, "")
                if yr:
                    num2yr[num] = yr

    # ------------------------------------------------------------------
    # 5. Apply existing caches (Crossref title + OpenAlex) BEFORE new API calls
    #    This lets a re-run quickly update the parquet from cached data.
    # ------------------------------------------------------------------
    cr_cache = json.load(open(CROSSREF_CACHE)) if os.path.exists(CROSSREF_CACHE) else {}
    oa_cache = json.load(open(OA_CACHE)) if os.path.exists(OA_CACHE) else {}

    for num, nk in num2norm.items():
        if num not in num2yr:
            yr = cr_cache.get(nk, "")
            if yr:
                num2yr[num] = yr
        if num not in num2yr:
            entry = oa_cache.get(nk, [])
            if entry and entry[0]:
                num2yr[num] = entry[0]
        # doi from OA cache
        if num not in num2doi:
            entry = oa_cache.get(nk, [])
            if entry and len(entry) > 1 and entry[1]:
                num2doi[num] = entry[1]

    print(f"[mofkg] papers with year after caches: {len(num2yr)}", flush=True)

    # ------------------------------------------------------------------
    # 6. Crossref title search for remaining papers
    # ------------------------------------------------------------------
    need: dict[str, str] = {}
    num_to_norm: dict[str, str] = {}
    for num in unique_nums:
        if num not in num2yr and num in num2norm:
            nk = num2norm[num]
            need[nk] = num2title[num]
            num_to_norm[num] = nk

    print(f"[mofkg] papers needing Crossref title lookup: {len(need)}", flush=True)
    if need:
        cr_result = _crossref_title_years(need)
        for num, nk in num_to_norm.items():
            yr = cr_result.get(nk, "")
            if yr:
                num2yr[num] = yr

    # ------------------------------------------------------------------
    # 7. Attach year / doi columns and rewrite parquet
    # ------------------------------------------------------------------
    print(f"[mofkg] papers with year resolved: {len(num2yr)}", flush=True)

    def _get_yr(prov):
        m = prov_re.match(str(prov)) if prov else None
        return num2yr.get(m.group(1), "") if m else ""

    def _get_doi(prov):
        m = prov_re.match(str(prov)) if prov else None
        return num2doi.get(m.group(1), "") if m else ""

    df["year"] = df["provenance"].map(_get_yr).fillna("").astype("string")
    df["doi"] = df["provenance"].map(_get_doi).fillna("").astype("string")

    _rewrite(df)


if __name__ == "__main__":
    harvest_mofkg()
