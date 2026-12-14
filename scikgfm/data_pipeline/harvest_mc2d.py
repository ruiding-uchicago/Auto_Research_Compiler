"""Phase 0.5 — mc2d provenance harvest.

Source:  ``data/raw/mc2d/structure_2d.json``
Method:  Each 2D monolayer was exfoliated from a 3D parent structure whose
         provenance tag lives in ``initial_3D_source_db`` / ``initial_3D_db_id``.
         Parent sources are ICSD, MPDS, and COD.

         * COD (Crystallography Open Database) — **public REST API** at
           https://www.crystallography.net/cod/result.php?id=<id>&format=json
           returns per-entry ``year`` (publication year) and ``doi`` directly.
           ~722 unique parent records; ~678 unique ids after case-normalisation.

         * ICSD and MPDS — proprietary closed databases; no public per-entry
           year/DOI API.  Those edges receive year="" doi="" — no fabrication.

         UUID mapping strategy
         --------------------
         The parser (parsers/mc2d.py) assigns head_ids as follows:

           ``mc2d:<as_extracted_2D_structure_uuid>``   (or optimized if absent)
           for monolayer property / exfoliated_from edges.

           ``mc2d:<uuid1>``   (optimized_2D_structure_uuid from lattice JSON)
           for lattice_matches edges.

           ``bulk:COD:<id>``   for bulk-parent nodes.

         We build two lookup tables from structure_2d.json:
           extracted_uuid -> (source_db, db_id)
           optimized_uuid -> (source_db, db_id)
         and merge them (extracted takes priority where both exist).

Coverage
--------
  ~29 % of triples have a COD-derived year/doi (the lattice_matches relation
  alone is 320 k of 351 k rows, and ~30 % of lattice heads have a COD parent).
  ICSD/MPDS heads (~1 374 + ~921 parents) receive year="" doi="".

Additive contract
-----------------
* Loads ``data/processed/mc2d/triples.parquet`` (row count N₀).
* Adds ``year`` and ``doi`` columns; core columns / row count are unchanged.
* ASSERTs row count before write.
* Only rewrites ``data/processed/mc2d/triples.parquet``; no other KG touched.

Run:
    python -m data_pipeline.harvest_mc2d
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
# Paths
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
PROC = os.path.join(DATA_ROOT, "processed")
RAW = os.path.join(DATA_ROOT, "raw")

_RAW_JSON = os.path.join(RAW, "mc2d", "structure_2d.json")
_PARQUET = os.path.join(PROC, "mc2d", "triples.parquet")
_CACHE_DIR = os.path.join(RAW, "_provenance_cache")
_CACHE_FILE = os.path.join(_CACHE_DIR, "mc2d_cod_year_doi.json")

os.makedirs(_CACHE_DIR, exist_ok=True)

_MAILTO = os.environ.get("SCIKGFM_CONTACT_EMAIL", "")


# ---------------------------------------------------------------------------
# COD REST API query (cached)
# ---------------------------------------------------------------------------

def _cod_fetch_batch(cod_ids: list[str], sleep: float = 0.12) -> dict[str, tuple[str, str]]:
    """Query COD REST API for each unique id; return {id: (year, doi)}.

    Results are persisted in _CACHE_FILE so re-runs are instant.
    API endpoint: https://www.crystallography.net/cod/result.php?id=<id>&format=json
    Returns year as 4-digit string (or ""), doi as string (or "").
    """
    # Load existing cache
    cache: dict[str, list[str]] = {}  # {id: [year, doi]}
    if os.path.exists(_CACHE_FILE):
        raw_cache = json.load(open(_CACHE_FILE))
        # Normalise: old entries might be stored as lists or single strings
        for k, v in raw_cache.items():
            if isinstance(v, list):
                cache[k] = v
            else:
                cache[k] = [str(v), ""]

    uniq = list(dict.fromkeys(c for c in cod_ids if c))
    todo = [c for c in uniq if c not in cache]
    print(f"  cod_api: {len(uniq)} unique IDs, {len(todo)} to resolve "
          f"({len(uniq) - len(todo)} cached)", flush=True)

    for k, cod_id in enumerate(todo):
        url = ("https://www.crystallography.net/cod/result.php?id="
               + urllib.parse.quote(cod_id, safe="") + "&format=json")
        yr, doi = "", ""
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": f"SciKG-Transfer/0.5 (mailto:{_MAILTO})"},
            )
            with urllib.request.urlopen(req, timeout=15) as r:
                data = json.load(r)
            if isinstance(data, list) and data:
                entry = data[0]
                yr_raw = entry.get("year")
                doi_raw = entry.get("doi")
                if yr_raw:
                    # year is an integer or string like "2001"
                    m = re.search(r"(?:19|20)\d{2}", str(yr_raw))
                    yr = m.group(0) if m else ""
                if doi_raw and str(doi_raw).strip().lower() not in ("", "none", "null"):
                    doi = str(doi_raw).strip()
        except Exception:
            yr, doi = "", ""
        cache[cod_id] = [yr, doi]

        if (k + 1) % 50 == 0:
            json.dump(cache, open(_CACHE_FILE, "w"))
            print(f"  cod_api {k + 1}/{len(todo)} resolved", flush=True)

        time.sleep(sleep)

    json.dump(cache, open(_CACHE_FILE, "w"))
    # Return as {id: (year, doi)}
    return {k: (v[0], v[1]) for k, v in cache.items()}


# ---------------------------------------------------------------------------
# Build uuid → COD id mapping from structure_2d.json
# ---------------------------------------------------------------------------

def _build_uuid_to_cod() -> dict[str, str]:
    """Return {uuid: cod_id} for all UUIDs whose parent source is COD.

    Uses BOTH as_extracted and optimized UUIDs; extracted takes priority.
    Only populates entries where source_db upper-cased == 'COD'.
    """
    recs = json.load(open(_RAW_JSON))
    # optimized first so extracted can overwrite
    result: dict[str, str] = {}
    for r in recs:
        sdb = (r.get("initial_3D_source_db") or "").upper()
        dbid = str(r.get("initial_3D_db_id") or "").strip()
        if sdb != "COD" or not dbid:
            continue
        ou = r.get("optimized_2D_structure_uuid")
        eu = r.get("as_extracted_2D_structure_uuid")
        if ou:
            result[ou] = dbid
        if eu:
            result[eu] = dbid  # extracted overwrites optimized if both present
    return result


# ---------------------------------------------------------------------------
# Main harvester
# ---------------------------------------------------------------------------

def harvest_mc2d() -> None:
    # -- load parquet -----------------------------------------------------------
    df = pd.read_parquet(_PARQUET)
    n0 = len(df)
    assert n0 > 0, "triples.parquet is empty — did Phase 0 complete?"

    # -- build lookup: uuid → cod_id -------------------------------------------
    uuid_to_cod = _build_uuid_to_cod()
    print(f"  uuid_to_cod entries (COD parents only): {len(uuid_to_cod)}", flush=True)

    # -- collect all COD ids we need to query ----------------------------------
    def _cod_id_for(head_id: str) -> str:
        """Return the COD id string for a head_id, or '' if not COD-provenance."""
        if head_id.startswith("bulk:COD:"):
            return head_id[len("bulk:COD:"):].strip()
        if head_id.startswith("mc2d:"):
            uuid = head_id[len("mc2d:"):]
            return uuid_to_cod.get(uuid, "")
        return ""

    cod_ids_series = df["head_id"].map(_cod_id_for)
    unique_cod_ids = [c for c in cod_ids_series.unique() if c]
    print(f"  Unique COD ids across triples: {len(unique_cod_ids)}", flush=True)

    # -- query COD API (cached) ------------------------------------------------
    cod_lookup = _cod_fetch_batch(unique_cod_ids)

    # -- attach year and doi ---------------------------------------------------
    def _yr(cod_id: str) -> str:
        return cod_lookup.get(cod_id, ("", ""))[0]

    def _doi(cod_id: str) -> str:
        return cod_lookup.get(cod_id, ("", ""))[1]

    df["year"] = cod_ids_series.map(_yr)
    df["doi"] = cod_ids_series.map(_doi)

    # -- assert row count is unchanged ----------------------------------------
    assert len(df) == n0, (
        f"Row count changed {n0} -> {len(df)} — refusing to write."
    )

    # -- write -----------------------------------------------------------------
    df.to_parquet(_PARQUET, index=False)

    # -- report ----------------------------------------------------------------
    yr_n = df["year"].astype(str).str.len().gt(0).sum()
    doi_n = df["doi"].astype(str).str.len().gt(0).sum()
    years_present = sorted(
        df.loc[df["year"].astype(str).str.len().gt(0), "year"].unique()
    )
    span = f"{years_present[0]}–{years_present[-1]}" if years_present else "N/A"
    print(
        f"[mc2d] {n0} triples | "
        f"year {yr_n} ({100 * yr_n / n0:.1f}%) | "
        f"doi {doi_n} ({100 * doi_n / n0:.1f}%) | "
        f"span {span}"
    )
    print(
        f"  Sources: ICSD and MPDS parents ({{}}) have no public per-entry API "
        f"— year/doi left blank for those edges."
    )
    print(
        f"  COD parents: {len(unique_cod_ids)} unique IDs queried from "
        f"crystallography.net REST API."
    )


if __name__ == "__main__":
    harvest_mc2d()
