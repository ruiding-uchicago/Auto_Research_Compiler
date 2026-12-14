"""Phase 0.5 provenance harvest — enanomapper.

Source: AMBIT REST JSON export (4 DBs: nanoreg1, nanoreg2, gracious, calibrate).
Provenance fields used:
  * citation.year  — valid 4-digit years (19xx/20xx) present on most study records.
  * citation.title — some DBs (nanoreg2, gracious) embed a 'https://doi.org/10.xxx'
                     URL here; the DOI is extracted and Crossref-resolved to a year
                     (overrides a bogus citation.year where present, e.g. year='1905').

Strategy per nanomaterial uid:
  1.  For every study record belonging to that uid, extract:
        a) DOI from citation.title via doi.org URL pattern
        b) valid citation.year (regex ^(19|20)\\d{2}$)
  2.  If any study has a DOI → uid2doi[uid] = that DOI (first found);
      year = Crossref-resolved year for the DOI (takes priority over citation.year).
  3.  Else → year = earliest valid citation.year across studies for that uid.
  4.  Both year and doi default to '' if not found (honest partial coverage).

head_id scheme (from parsers/enanomapper.py):  enm:<i5uuid>
e.g.  enm:NNRG-2cb3446e-c9c4-24f2-4519-e06fa3aacb50

Run:
  python data_pipeline/harvest_enanomapper.py
"""
from __future__ import annotations

import json
import os
import re

import pandas as pd

from data_pipeline.harvest_provenance import crossref_years, PROC, RAW

_YEAR = re.compile(r"^(19|20)\d{2}$")
DBS = ["nanoreg1", "nanoreg2", "gracious", "calibrate"]


def harvest_enanomapper():
    name = "enanomapper"
    raw_dir = os.path.join(RAW, name)

    # ------------------------------------------------------------------ #
    # Pass 1: collect uid -> (year, doi) from raw study files             #
    # ------------------------------------------------------------------ #
    uid2year: dict[str, str] = {}
    uid2doi: dict[str, str] = {}

    for db in DBS:
        stf = os.path.join(raw_dir, f"{db}_studies.json")
        if not os.path.exists(stf):
            continue
        data: dict = json.load(open(stf))

        for uid, recs in data.items():
            if isinstance(recs, dict):
                recs = recs.get("study", [])
            for rec in (recs or []):
                cit = rec.get("citation") or {}
                yr = str(cit.get("year", "") or "").strip()
                title = str(cit.get("title", "") or "")

                # DOI embedded in title as https://doi.org/10.xxx
                m = re.search(r"doi\.org/(10\.\S+)", title)
                if m:
                    raw_doi = m.group(1).split("#")[0].rstrip(".")
                    # First DOI seen wins; year will be resolved via Crossref below
                    uid2doi.setdefault(uid, raw_doi)

                # citation.year fallback (only if no DOI override yet for this uid)
                if _YEAR.match(yr) and uid not in uid2doi:
                    existing = uid2year.get(uid)
                    if existing is None or yr < existing:
                        uid2year[uid] = yr

    # ------------------------------------------------------------------ #
    # Pass 2: Crossref-resolve all unique DOIs                            #
    # ------------------------------------------------------------------ #
    all_dois = [d for d in dict.fromkeys(uid2doi.values()) if d]
    doi_year_map: dict[str, str] = {}
    if all_dois:
        doi_year_map = crossref_years(all_dois, "enanomapper_doi_year.json")

    # For uids that have a DOI, set year from Crossref result
    for uid, doi in uid2doi.items():
        cr_yr = doi_year_map.get(doi, "")
        if cr_yr:
            uid2year[uid] = cr_yr        # Crossref year overrides (fixes e.g. year='1905')

    # ------------------------------------------------------------------ #
    # Pass 3: load triples, attach columns, assert count, rewrite         #
    # ------------------------------------------------------------------ #
    parquet_path = os.path.join(PROC, name, "triples.parquet")
    df = pd.read_parquet(parquet_path)
    n_before = len(df)

    uid_col = df["head_id"].str.extract(r"^enm:(.+)$")[0]
    df["year"] = uid_col.map(lambda x: uid2year.get(x, "") if pd.notna(x) else "")
    df["doi"]  = uid_col.map(lambda x: uid2doi.get(x, "")  if pd.notna(x) else "")

    # ------------------------------------------------------------------ #
    # Verify & rewrite                                                    #
    # ------------------------------------------------------------------ #
    assert len(df) == n_before, f"row count changed {n_before}->{len(df)} — refusing to write"

    df.to_parquet(parquet_path, index=False)

    # Report
    n = len(df)
    yr_n  = (df["year"].astype(str).str.len() > 0).sum()
    doi_n = (df["doi"].astype(str).str.len()  > 0).sum()
    yr_pct  = 100 * yr_n  / max(1, n)
    doi_pct = 100 * doi_n / max(1, n)

    valid_years = df["year"][df["year"].astype(str).str.len() > 0]
    span = f"{valid_years.min()}–{valid_years.max()}" if len(valid_years) else "N/A"

    print(f"[{name}] {n} triples | "
          f"year {yr_n} ({yr_pct:.0f}%) | "
          f"doi {doi_n} ({doi_pct:.0f}%) | "
          f"span {span}")


if __name__ == "__main__":
    harvest_enanomapper()
