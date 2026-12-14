"""Phase 0.5 provenance harvest for mkg.

MKG is reconstructed from NERRE annotations of materials papers (TrainSet1.0.json
and TrainSet2.0.json). Each item's `input` field is the source paper abstract;
no DOI or year are stored in the raw files. We resolve year (and DOI) via Crossref
bibliographic search on the abstract text, caching results locally.

Only matches with Crossref relevance score >= 80 AND year in [1950, 2026] are
accepted, mirroring the conservative approach of crossref_titles().

Usage:
    python data_pipeline/harvest_mkg.py
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.parse
import urllib.request

import pandas as pd

# ---------------------------------------------------------------------------
# Paths (self-contained: does not import harvest_provenance to avoid side-effects)
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
PROC = os.path.join(DATA_ROOT, "processed")
RAW = os.path.join(DATA_ROOT, "raw")
CACHE_DIR = os.path.join(RAW, "_provenance_cache")
os.makedirs(CACHE_DIR, exist_ok=True)

CACHE_FILE = os.path.join(CACHE_DIR, "mkg_abstract_year.json")

_NAME = "mkg"
_FILES = ["TrainSet1.0.json", "TrainSet2.0.json"]
_RAW_DIR = os.path.join(RAW, _NAME)

MAILTO = os.environ.get("SCIKGFM_CONTACT_EMAIL", "")
SCORE_THRESHOLD = 80          # minimum Crossref relevance score
YEAR_MIN, YEAR_MAX = 1950, 2026  # plausible publication range


# ---------------------------------------------------------------------------
# Crossref abstract search (one record at a time, with persistent cache)
# ---------------------------------------------------------------------------

def _crossref_abstract(abstract_text: str, cache: dict, sleep: float = 0.07):
    """Return (year, doi) from Crossref for `abstract_text`, updating `cache`.

    Cache key = first 300 chars of abstract (normalised).  Returns ('', '') if
    score < SCORE_THRESHOLD or year is outside [YEAR_MIN, YEAR_MAX].
    """
    key = " ".join(abstract_text.strip()[:300].split())
    if key in cache:
        entry = cache[key]
        return entry.get("year", ""), entry.get("doi", "")

    url = ("https://api.crossref.org/works?rows=1&query.bibliographic="
           + urllib.parse.quote(abstract_text[:400])
           + "&mailto=" + MAILTO)
    req = urllib.request.Request(
        url, headers={"User-Agent": f"SciKG-Transfer/0.5 (mailto:{MAILTO})"})
    yr, doi = "", ""
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            items = json.load(r)["message"].get("items", [])
        if items:
            first = items[0]
            score = first.get("score", 0)
            if score >= SCORE_THRESHOLD:
                for k in ("published-print", "published-online", "issued", "created"):
                    dp = (first.get(k) or {}).get("date-parts") or []
                    if dp and dp[0] and dp[0][0]:
                        candidate = str(dp[0][0])
                        if YEAR_MIN <= int(candidate) <= YEAR_MAX:
                            yr = candidate
                        break
                raw_doi = str(first.get("DOI") or "").strip()
                if raw_doi and raw_doi.lower() != "nan" and score >= SCORE_THRESHOLD:
                    doi = raw_doi
    except Exception:
        pass

    cache[key] = {"year": yr, "doi": doi}
    time.sleep(sleep)
    return yr, doi


# ---------------------------------------------------------------------------
# Main harvester
# ---------------------------------------------------------------------------

def harvest_mkg():
    # Load processed triples
    parquet_path = os.path.join(PROC, _NAME, "triples.parquet")
    df = pd.read_parquet(parquet_path)
    n0 = len(df)

    # Load cache
    cache: dict = json.load(open(CACHE_FILE)) if os.path.exists(CACHE_FILE) else {}

    # Build provenance -> (year, doi) by reading raw files exactly as the parser does.
    # Parser iterates FILES in order, uses enumerate(data) -> pi as paragraph index.
    prov2yr: dict[str, str] = {}
    prov2doi: dict[str, str] = {}

    all_provs = set(df["provenance"].unique())
    total_unique = len(all_provs)
    resolved = 0
    cache_hits = 0

    print(f"[mkg] {n0} triples | {total_unique} unique paragraphs to resolve", flush=True)

    for fname in _FILES:
        fpath = os.path.join(_RAW_DIR, fname)
        data = json.load(open(fpath))
        for pi, item in enumerate(data):
            prov_key = f"mkg-trainset:{fname}#{pi}"
            if prov_key not in all_provs:
                continue  # paragraph produced no triples; skip to save API calls

            abstract_text = item.get("input", "")
            if not abstract_text.strip():
                prov2yr[prov_key] = ""
                prov2doi[prov_key] = ""
                continue

            cache_key = " ".join(abstract_text.strip()[:300].split())
            was_cached = cache_key in cache
            yr, doi = _crossref_abstract(abstract_text, cache)

            if was_cached:
                cache_hits += 1
            else:
                resolved += 1
                # Checkpoint cache every 50 new lookups
                if resolved % 50 == 0:
                    json.dump(cache, open(CACHE_FILE, "w"))
                    print(f"  [{resolved} new lookups done, {cache_hits} from cache]",
                          flush=True)

            prov2yr[prov_key] = yr
            prov2doi[prov_key] = doi

    # Persist final cache
    json.dump(cache, open(CACHE_FILE, "w"))
    print(f"  [cache saved: {resolved} new, {cache_hits} from cache]", flush=True)

    # Attach year/doi columns (additive)
    df["year"] = df["provenance"].map(lambda p: prov2yr.get(p, ""))
    df["doi"] = df["provenance"].map(lambda p: prov2doi.get(p, ""))

    # --- sanity: row count must be unchanged ---
    assert len(df) == n0, f"row count changed {n0}->{len(df)} (refusing to write)"

    # Rewrite parquet
    df.to_parquet(parquet_path, index=False)

    # Report
    yr_filled = df["year"].astype(str).str.len().gt(0).sum()
    doi_filled = df["doi"].astype(str).str.len().gt(0).sum()
    years = [int(y) for y in df["year"] if y and str(y).strip()]
    span = f"{min(years)}-{max(years)}" if years else "N/A"
    print(f"[mkg] {n0} triples | "
          f"year {yr_filled} ({100 * yr_filled / max(1, n0):.0f}%) | "
          f"doi {doi_filled} ({100 * doi_filled / max(1, n0):.0f}%) | "
          f"span {span}", flush=True)


if __name__ == "__main__":
    harvest_mkg()
