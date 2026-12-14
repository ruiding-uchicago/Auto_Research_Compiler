"""Phase 0.5 provenance harvest — perovskite.

Strategy:
  1. Paginate all ~43 k entries in the NOMAD 'Perovskite Solar Cell Database Project'
     dataset (fast entries/query, ~44 pages at 1000/page, ~3 min total) to build a
     device_id → source_doi map, cached in raw/_provenance_cache/perovskite_nomad_refs.json.
  2. Resolve each unique DOI → year via Crossref (with perovskite_doi_year.json cache;
     first run ~30 min, rerun instant).
  3. Map pvkdev:{i}  →  df.loc[i, 'Ref_ID']  →  doi  →  year.
     Ref_ID is stored in the raw descriptors.xlsx (loaded exactly as the parser does)
     and serves as the NOMAD device index.

Run:
  python data_pipeline/harvest_perovskite.py
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

import pandas as pd

PHASE0 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
PROC = os.path.join(DATA_ROOT, "processed")
RAW = os.path.join(DATA_ROOT, "raw")
CACHE = os.path.join(RAW, "_provenance_cache")
os.makedirs(CACHE, exist_ok=True)

# ── helpers copied/adapted from harvest_provenance (no import to keep self-contained) ─────

_YEAR_RE = re.compile(r"(?:19|20)\d{2}")
_MAILTO = os.environ.get("SCIKGFM_CONTACT_EMAIL", "")

NOMAD_DATASET_ID = "bVE6OHGxSxag_i8Y0NC4wQ"  # "Perovskite Solar Cell Database Project"
NOMAD_DB_DOI = "s41560-021-00941-3"           # skip this reference (database paper DOI)
NOMAD_DB_SITE = "perovskitedatabase.com"       # skip this reference (project website)


def _crossref_years(dois: list[str], cache_name: str, sleep: float = 0.05) -> dict:
    """Resolve {doi: 'YYYY'} via Crossref with a persistent JSON cache; resumable."""
    path = os.path.join(CACHE, cache_name)
    cache: dict = json.load(open(path)) if os.path.exists(path) else {}
    uniq = [d for d in dict.fromkeys(dois) if d]
    todo = [d for d in uniq if d not in cache]
    print(f"  crossref: {len(uniq)} unique DOIs, {len(todo)} to resolve "
          f"({len(uniq) - len(todo)} cached)", flush=True)
    for k, doi in enumerate(todo):
        url = ("https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="")
               + "?mailto=" + _MAILTO)
        yr = ""
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": f"SciKG-Transfer/0.5 (mailto:{_MAILTO})"})
            with urllib.request.urlopen(req, timeout=15) as r:
                msg = json.load(r)["message"]
            for key in ("published-print", "published-online", "issued", "created"):
                dp = (msg.get(key) or {}).get("date-parts") or []
                if dp and dp[0] and dp[0][0]:
                    yr = str(dp[0][0])
                    break
        except Exception:
            yr = ""
        cache[doi] = yr
        if (k + 1) % 100 == 0:
            json.dump(cache, open(path, "w"))
            print(f"  crossref {k + 1}/{len(todo)}", flush=True)
        time.sleep(sleep)
    json.dump(cache, open(path, "w"))
    return cache


def _rewrite(name: str, df: pd.DataFrame) -> None:
    out = os.path.join(PROC, name, "triples.parquet")
    n0 = len(pd.read_parquet(out, columns=["head_id"]))
    assert len(df) == n0, f"row count changed {n0}->{len(df)} (refusing to write)"
    df.to_parquet(out, index=False)
    yr = df["year"].astype(str).str.len().gt(0).sum() if "year" in df else 0
    doi = df["doi"].astype(str).str.len().gt(0).sum() if "doi" in df else 0
    print(f"[perovskite] {len(df)} triples | "
          f"year {yr} ({100*yr/max(1,len(df)):.1f}%) | "
          f"doi {doi} ({100*doi/max(1,len(df)):.1f}%)", flush=True)


# ── NOMAD harvest ─────────────────────────────────────────────────────────────────────────

def _fetch_nomad_refs(cache_path: str) -> dict:
    """Paginate NOMAD entries/query to build {device_id_str: doi_str}; resumable via cache."""
    cache: dict = json.load(open(cache_path)) if os.path.exists(cache_path) else {}

    # If we already have a full harvest (43 k+) skip re-fetching
    if len(cache) >= 43000:
        print(f"  NOMAD refs: {len(cache)} entries loaded from cache (full)", flush=True)
        return cache

    url = "https://nomad-lab.eu/prod/v1/api/v1/entries/query"
    page_size = 1000
    page_after: str | None = None
    fetched = 0

    print(f"  NOMAD refs: {len(cache)} cached; fetching remainder …", flush=True)
    while True:
        pag: dict = {"page_size": page_size, "order_by": "entry_id"}
        if page_after:
            pag["page_after_value"] = page_after

        payload = json.dumps({
            "owner": "visible",
            "query": {"datasets": {"dataset_id": NOMAD_DATASET_ID}},
            "pagination": pag,
            "required": {"include": ["mainfile", "references"]},
        }).encode()
        req = urllib.request.Request(
            url, data=payload,
            headers={"Accept": "application/json",
                     "Content-Type": "application/json",
                     "User-Agent": f"SciKG-Transfer/0.5 (mailto:{_MAILTO})"},
            method="POST")
        resp = urllib.request.urlopen(req, timeout=30)
        data = json.load(resp)

        entries = data.get("data", [])
        if not entries:
            break

        for entry in entries:
            mainfile = entry.get("mainfile", "")
            m = re.search(r"/(\d+)\.archive\.json$", mainfile)
            if not m:
                continue
            device_id = m.group(1)          # keep as str key
            if device_id in cache:
                continue                    # already have it

            refs = entry.get("references", [])
            source_doi = ""
            for ref in refs:
                if NOMAD_DB_SITE in ref or NOMAD_DB_DOI in ref:
                    continue
                doi = (ref.replace("https://doi.org/", "")
                           .replace("http://doi.org/", "")
                           .replace("https://dx.doi.org/", "")
                           .strip())
                if doi.startswith("10."):
                    source_doi = doi
                    break
            cache[device_id] = source_doi
            fetched += 1

        pag_info = data.get("pagination", {})
        page_after = pag_info.get("next_page_after_value")

        if fetched and fetched % 5000 < page_size:
            json.dump(cache, open(cache_path, "w"))
            print(f"  NOMAD: {len(cache)} entries collected …", flush=True)

        if not page_after or len(entries) < page_size:
            break

        time.sleep(0.1)

    json.dump(cache, open(cache_path, "w"))
    print(f"  NOMAD refs: {len(cache)} total entries", flush=True)
    return cache


# ── main harvester ────────────────────────────────────────────────────────────────────────

def harvest_perovskite() -> None:
    name = "perovskite"
    df = pd.read_parquet(os.path.join(PROC, name, "triples.parquet"))

    # Load the raw descriptors exactly as the parser does
    raw = pd.read_excel(
        os.path.join(RAW, name, "descriptors.xlsx")
    ).reset_index(drop=True)
    # Ref_ID column: the NOMAD device ID for row i
    ref_id_series = raw["Ref_ID"]          # dtype int64, 1-indexed device IDs with gaps

    # Build row_index -> device_id string (= mainfile number in NOMAD)
    idx2device = {i: str(int(ref_id_series.iloc[i]))
                  for i in range(len(ref_id_series))}

    # Step 1: fetch NOMAD device_id → source DOI
    nomad_cache = os.path.join(CACHE, "perovskite_nomad_refs.json")
    device2doi = _fetch_nomad_refs(nomad_cache)

    # Step 2: row_index → doi
    # v2 schema (2026-07-19): the parser now hangs most triples off per-device
    # `layer:<row>_<role>` and `meas:{jv,stab}_<row>` nodes instead of `pvkdev:<row>`
    # directly (device/process hierarchy, see parsers/perovskite.py docstring). All three
    # id shapes embed the same raw-row index, so provenance still attaches correctly to
    # every triple in a device's subgraph -- not just the device-node-headed ones.
    _ROW_RE = re.compile(r"^pvkdev:(\d+)$|^layer:(\d+)_[a-z]+$|^meas:(?:jv|stab)_(\d+)$")

    def doi_for(idx_str: str) -> str:
        m = _ROW_RE.match(idx_str)
        if not m:
            return ""
        row = int(next(g for g in m.groups() if g is not None))
        dev = idx2device.get(row, "")
        return device2doi.get(dev, "")

    df["doi"] = df["head_id"].map(doi_for)

    # Step 3: DOI → year via Crossref (cached)
    unique_dois = [d for d in df["doi"].unique() if d]
    print(f"  {len(unique_dois)} unique source DOIs to resolve via Crossref", flush=True)
    year_map = _crossref_years(unique_dois, "perovskite_doi_year.json")

    df["year"] = df["doi"].map(lambda d: year_map.get(d, "") if d else "")

    # Step 4: sanity and write
    _rewrite(name, df)

    # Step 5: report
    yrs = df["year"][df["year"].astype(str).str.len().gt(0)]
    if len(yrs):
        yr_vals = pd.to_numeric(yrs, errors="coerce").dropna().astype(int)
        span = f"{yr_vals.min()}–{yr_vals.max()}" if len(yr_vals) else "?"
    else:
        span = "?"

    n = len(df)
    n_yr = yrs.shape[0]
    n_doi = df["doi"].astype(str).str.len().gt(0).sum()
    print(f"\n=== SUMMARY ===", flush=True)
    print(f"KG: perovskite", flush=True)
    print(f"n_triples: {n}", flush=True)
    print(f"year: {n_yr} ({100*n_yr/max(1,n):.1f}%)", flush=True)
    print(f"doi: {n_doi} ({100*n_doi/max(1,n):.1f}%)", flush=True)
    print(f"year span: {span}", flush=True)


if __name__ == "__main__":
    harvest_perovskite()
