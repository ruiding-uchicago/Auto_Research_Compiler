"""Phase 0 harvest — EPA Toxics Release Inventory (TRI) facility-release KG (id="epa_tri").

Source
------
US EPA Toxics Release Inventory (TRI) Basic Data Files, national CSV per year.
  Landing  : https://www.epa.gov/toxics-release-inventory-tri-program/tri-basic-data-files-calendar-years-1987-present
  Direct   : https://data.epa.gov/efservice/downloads/tri/mv_tri_basic_download/<YEAR>_US/csv
             (Envirofacts DMAP materialized view; national file = "<YEAR>_US".
              One row per reporting form R / form A = one facility-chemical-year
              release report, 122 "Basic" fields.)
  License  : US Government work (EPA). US federal government works are not subject
             to domestic copyright (17 U.S.C. sec. 105) -> public domain; the TRI
             program explicitly publishes these for public download and reuse.
             Redistribution of derived data is permitted.
  Scale    : ~80k reporting forms / ~22k facilities / ~520 chemicals per year.
  Retrieved: 2026-07-22
  Domain   : environmental chemical-release reporting (industrial emissions).

This KG encodes facility-level REPORTED releases (self-reported to EPA) and is
DISTINCT from epa_dsstox (chemical structures) and epa_toxcast (in-vitro assays):
no assay/structure information here, only who released what, where, how much.

Decade & cap rule (deterministic, documented)
---------------------------------------------
Restricted to the recent decade 2015-2024. A full decade exceeds the corpus
per-KG cap of 2,000,000 triples, so the cap is applied by KEEPING WHOLE YEARS,
newest first: years are added most-recent-first while the cumulative EXACT
deduplicated triple count stays <= 2,000,000. No row-level subsampling — kept
years are complete. Kept years are logged at run time and stamped into the
per-row `year` column of the release-event triples.
(Observed on 2026-07-22: kept 2018-2024, dropped 2015-2017.)

What the triples encode
-----------------------
Static (facility attributes / summary, deduplicated across kept years):
  facility:<trifid>  --releases_chemical-->  chem:<cas|slug>
  facility:<trifid>  --in_industry-->        class:naics/<code>
  facility:<trifid>  --in_state-->           class:state/<slug>
Dynamic (one reified release-report EVENT per reporting form per year):
  facility:<trifid>  --reported_release-->     release:<year>_<doc_ctrl_num>
  release:<...>      --release_of_chemical-->  chem:<cas|slug>
  release:<...>      --has_amount_bin-->       bin:total_release_{zero|qN}_lb

The release EVENT is reified (the harvest conventions sec.4) so the binned amount is an
attribute of a specific form-year report, not baked into a relation id, and it
stays connected to both its facility and its chemical.

Binning (the harvest conventions sec.3)
----------------------------
Continuous TOTAL RELEASES (on-site + off-site, lbs) -> value entities.
Grams-reported rows (dioxin, unit "Grams") are converted to pounds
(1 g = 0.00220462 lb) so all amounts are comparable in lb. Empirical QUARTILES
are computed over strictly-positive amounts pooled across the KEPT years (edges
Q1,Q2,Q3 logged); zero-release reports (a real, common TRI outcome) get their
own bin. Five bins total: zero, q1..q4. Quartiles (not fixed decades) because
the distribution is extremely right-skewed (max ~3e8 lb, median ~5e2 lb).

IDs
---
  facility:<trifid lowercased>            head_type Facility
  chem:<cas>  (CAS like 7439-92-1) or chem:<name-slug> when CAS is not a real
              CAS number (chemical categories, dioxin group)  type Chemical
  class:naics/<6-digit code>             type Class
  class:state/<state-name-slug>          type Class
  release:<year>_<doc_ctrl_num-slug>     type Release   (NEW prefix: a reified
              TRI release-report event; triple schema)
  bin:total_release_{zero,q1..q4}_lb     type Bin
year column = reporting year (genuine); doi = "" (TRI has no dataset DOI).

Outputs (additive; writes only under data/{raw,processed}/epa_tri/):
  data/processed/epa_tri/triples.parquet
  data/processed/epa_tri/entities.tsv
  data/processed/epa_tri/relations.tsv

Run:
    python -m data_pipeline.harvest_epa_tri
"""
from __future__ import annotations

import os
import re
import urllib.request

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "epa_tri")
PROC = os.path.join(DATA_ROOT, "processed", "epa_tri")

SOURCE_DOMAIN = "epa_tri"
DECADE = list(range(2015, 2025))          # recent decade 2015-2024
TRIPLE_CAP = 2_000_000                     # corpus per-KG cap
G_TO_LB = 0.00220462                       # grams -> pounds

_URL = ("https://data.epa.gov/efservice/downloads/tri/"
        "mv_tri_basic_download/{y}_US/csv")

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi"]

RELATIONS = {
    "releases_chemical": "releases chemical",
    "in_industry": "in industry",
    "in_state": "in state",
    "reported_release": "reported release",
    "release_of_chemical": "release of chemical",
    "has_amount_bin": "has amount bin",
}

# USPS state + territory abbreviation -> full name (TRI 'ST' column)
STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas",
    "CA": "California", "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware",
    "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana",
    "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan",
    "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana",
    "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey",
    "NM": "New Mexico", "NY": "New York", "NC": "North Carolina",
    "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon",
    "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina",
    "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah",
    "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
    "PR": "Puerto Rico", "VI": "U.S. Virgin Islands", "GU": "Guam",
    "AS": "American Samoa", "MP": "Northern Mariana Islands",
}

_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-.]+")
_CAS_RE = re.compile(r"^\d{2,7}-\d{2}-\d$")


def _slug(s: str) -> str:
    s = _WS.sub("_", str(s).strip().lower())
    s = _IDBAD.sub("_", s)
    return re.sub(r"_+", "_", s).strip("_")


# ---------------------------------------------------------------------------
# Download / parse one year into a records frame (one row per reporting form)
# ---------------------------------------------------------------------------
_NEED = {
    "YEAR": "year", "TRIFD": "trifid", "FACILITY NAME": "fac_name", "ST": "st",
    "INDUSTRY SECTOR": "sector", "PRIMARY NAICS": "naics",
    "DOC_CTRL_NUM": "doc", "CHEMICAL": "chem_name", "CAS#": "cas",
    "CLASSIFICATION": "classification", "UNIT OF MEASURE": "unit",
    "TOTAL RELEASES": "total_rel",
}
_PREFIX = re.compile(r"^\s*\d+\.\s*")


def _ensure_csv(year: int) -> str:
    os.makedirs(RAW, exist_ok=True)
    dst = os.path.join(RAW, f"{year}_US.csv")
    if os.path.exists(dst) and os.path.getsize(dst) > 0:
        return dst
    url = _URL.format(y=year)
    print(f"[epa_tri] downloading {url}")
    tmp = dst + ".part"
    urllib.request.urlretrieve(url, tmp)
    os.replace(tmp, dst)
    return dst


def _parse_year(year: int) -> pd.DataFrame:
    path = _ensure_csv(year)
    df = pd.read_csv(path, dtype=str, low_memory=False, encoding="latin-1")
    # normalize column names: strip "N. " numeric prefix, uppercase, squeeze ws
    canon = {}
    for c in df.columns:
        key = _WS.sub(" ", _PREFIX.sub("", str(c)).replace("﻿", "")
                      .strip().upper())
        canon[key] = c
    missing = [k for k in _NEED if k not in canon]
    assert not missing, f"{year}: TRI columns not found: {missing}"
    out = pd.DataFrame({dst: df[canon[src]] for src, dst in _NEED.items()})
    out["year"] = int(year)
    out = out.dropna(subset=["trifid", "doc", "chem_name"])
    out["trifid"] = out["trifid"].str.strip()
    out = out[out["trifid"] != ""]

    # amount (lb): total releases, grams rows converted to pounds
    amt = pd.to_numeric(out["total_rel"], errors="coerce")
    is_g = out["unit"].astype(str).str.strip().str.lower().eq("grams")
    amt = amt.where(~is_g, amt * G_TO_LB)
    out["amt_lb"] = amt

    # chemical id: CAS when it is a real CAS number, else name slug
    cas = out["cas"].astype(str).str.strip()
    good = cas.map(lambda v: bool(_CAS_RE.match(v)))
    out["chem_id"] = ("chem:" + cas.where(good, "")).where(
        good, "chem:" + out["chem_name"].map(_slug))
    out["fac_id"] = "facility:" + out["trifid"].str.lower().map(_slug)
    out["naics"] = out["naics"].astype(str).str.strip()
    out["st"] = out["st"].astype(str).str.strip().str.upper()
    print(f"[epa_tri] {year}: forms={len(out):,} facilities="
          f"{out.fac_id.nunique():,} chemicals={out.chem_id.nunique():,}")
    return out


# ---------------------------------------------------------------------------
# Triple count of a combined records frame (exact, deduplicated)
# ---------------------------------------------------------------------------
def _exact_triple_count(recs: pd.DataFrame) -> int:
    static = (
        recs[["fac_id", "chem_id"]].drop_duplicates().shape[0]
        + recs.loc[recs.naics != "", ["fac_id", "naics"]]
              .drop_duplicates().shape[0]
        + recs.loc[recs.st.isin(STATES), ["fac_id", "st"]]
              .drop_duplicates().shape[0]
    )
    dynamic = 3 * len(recs)  # reported_release + release_of_chemical + has_amount_bin
    return static + dynamic


# ---------------------------------------------------------------------------
# Quartile bins over kept-years positive amounts
# ---------------------------------------------------------------------------
def _bin_defs(pos: pd.Series):
    q1, q2, q3 = pos.quantile([0.25, 0.5, 0.75]).tolist()

    def fmt(x):
        return f"{x:,.1f}" if x < 1000 else f"{x:,.0f}"

    defs = [
        ("bin:total_release_zero_lb", "0 lb (no on/off-site release reported)"),
        ("bin:total_release_q1_lb", f"total release 0-{fmt(q1)} lb"),
        ("bin:total_release_q2_lb", f"total release {fmt(q1)}-{fmt(q2)} lb"),
        ("bin:total_release_q3_lb", f"total release {fmt(q2)}-{fmt(q3)} lb"),
        ("bin:total_release_q4_lb", f"total release >{fmt(q3)} lb"),
    ]
    return (q1, q2, q3), defs


def _assign_bin(amt: pd.Series, edges) -> pd.Series:
    q1, q2, q3 = edges
    out = pd.Series("bin:total_release_q4_lb", index=amt.index)
    out = out.mask(amt <= q3, "bin:total_release_q3_lb")
    out = out.mask(amt <= q2, "bin:total_release_q2_lb")
    out = out.mask(amt <= q1, "bin:total_release_q1_lb")
    out = out.mask(amt <= 0, "bin:total_release_zero_lb")
    out = out.mask(amt.isna(), "bin:total_release_zero_lb")  # unreported -> zero
    return out


# ---------------------------------------------------------------------------
# Build final triples from combined kept records
# ---------------------------------------------------------------------------
def _build(recs: pd.DataFrame) -> pd.DataFrame:
    pos = recs.loc[recs.amt_lb > 0, "amt_lb"]
    edges, bin_defs = _bin_defs(pos)
    bin_text = dict(bin_defs)
    print(f"[epa_tri] quartile edges (lb, over kept-years positive): "
          f"Q1={edges[0]:,.2f} Q2={edges[1]:,.2f} Q3={edges[2]:,.2f}")

    recs = recs.copy()
    recs["chem_text"] = recs["chem_name"].astype(str).str.strip()
    recs["fac_text"] = (recs["fac_name"].astype(str).str.strip()
                        .replace("", "facility"))
    recs["state_nm"] = recs["st"].map(STATES)
    recs["state_id"] = ("class:state/"
                        + recs["state_nm"].map(_slug, na_action="ignore"))
    recs["naics_id"] = "class:naics/" + recs["naics"]
    recs["rel_id"] = ("release:" + recs["year"].astype(str) + "_"
                      + recs["doc"].astype(str).map(_slug))
    recs["rel_text"] = (recs["chem_text"] + " release at " + recs["fac_text"]
                        + " (" + recs["year"].astype(str) + ")")
    recs["bin_id"] = _assign_bin(recs["amt_lb"], edges)
    prov = "epa_tri#" + recs["doc"].astype(str)

    parts: list[pd.DataFrame] = []

    def emit(h, r, t, htx, ttx, hty, tty, prov, yr=None):
        d = pd.DataFrame({
            "head_id": h, "relation_id": r, "tail_id": t,
            "head_text": htx, "relation_text": RELATIONS[r], "tail_text": ttx,
            "head_type": hty, "tail_type": tty,
            "source_domain": SOURCE_DOMAIN, "provenance": prov,
        })
        d["year"] = yr if yr is not None else pd.NA
        parts.append(d)

    # ---- static (deduped across kept years) --------------------------------
    rc = recs[["fac_id", "chem_id", "fac_text", "chem_text"]].drop_duplicates(
        ["fac_id", "chem_id"])
    emit(rc.fac_id, "releases_chemical", rc.chem_id, rc.fac_text, rc.chem_text,
         "Facility", "Chemical", "epa_tri#facility-chemical")

    ind = recs.loc[recs.naics != "",
                   ["fac_id", "naics_id", "fac_text", "naics"]
                   ].drop_duplicates(["fac_id", "naics_id"])
    emit(ind.fac_id, "in_industry", ind.naics_id, ind.fac_text,
         "NAICS " + ind.naics, "Facility", "Class", "epa_tri#facility-naics")

    stt = recs.loc[recs.st.isin(STATES),
                   ["fac_id", "state_id", "fac_text", "state_nm"]
                   ].drop_duplicates(["fac_id", "state_id"])
    emit(stt.fac_id, "in_state", stt.state_id, stt.fac_text, stt.state_nm,
         "Facility", "Class", "epa_tri#facility-state")

    # ---- dynamic reified release events (year-stamped) ---------------------
    emit(recs.fac_id, "reported_release", recs.rel_id, recs.fac_text,
         recs.rel_text, "Facility", "Release", prov, recs.year)
    emit(recs.rel_id, "release_of_chemical", recs.chem_id, recs.rel_text,
         recs.chem_text, "Release", "Chemical", prov, recs.year)
    emit(recs.rel_id, "has_amount_bin", recs.bin_id, recs.rel_text,
         recs.bin_id.map(bin_text), "Release", "Bin", prov, recs.year)

    t = pd.concat(parts, ignore_index=True)
    t["year"] = t["year"].astype("Int64")
    t["doi"] = ""
    t = t[COLS]

    before = len(t)
    t = t[t.head_id != t.tail_id]
    t = t.drop_duplicates().reset_index(drop=True)
    if len(t) != before:
        print(f"[epa_tri] dropped {before - len(t):,} self-loop/duplicate rows")
    return t


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def harvest_epa_tri() -> pd.DataFrame:
    kept: list[int] = []
    combined: list[pd.DataFrame] = []
    for y in sorted(DECADE, reverse=True):        # newest first
        recs = _parse_year(y)
        trial = pd.concat(combined + [recs], ignore_index=True)
        cnt = _exact_triple_count(trial)
        if cnt > TRIPLE_CAP and kept:
            print(f"[epa_tri] adding {y} would give {cnt:,} > {TRIPLE_CAP:,}; "
                  f"stop (keep whole years newest-first)")
            break
        combined.append(recs)
        kept.append(y)
        print(f"[epa_tri] keep {y}: cumulative exact triples ~{cnt:,}")
    kept = sorted(kept)
    dropped = [y for y in DECADE if y not in kept]
    print(f"[epa_tri] cap rule: kept years {kept}; dropped {dropped} "
          f"to honor the {TRIPLE_CAP:,} per-KG cap")

    recs = pd.concat(combined, ignore_index=True)
    t = _build(recs)

    # ---- side files -------------------------------------------------------
    heads = t[["head_id", "head_text", "head_type"]].rename(
        columns={"head_id": "id", "head_text": "text", "head_type": "type"})
    tails = t[["tail_id", "tail_text", "tail_type"]].rename(
        columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"})
    ents = (pd.concat([heads, tails]).drop_duplicates("id")
            .sort_values("id").reset_index(drop=True))
    rels = pd.DataFrame(sorted(RELATIONS.items()),
                        columns=["relation_id", "relation_text"])
    rels = rels[rels.relation_id.isin(set(t.relation_id))
                ].reset_index(drop=True)

    os.makedirs(PROC, exist_ok=True)
    t.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[epa_tri] FINAL: {len(t):,} triples | {len(ents):,} entities | "
          f"{len(rels)} relations | years {kept[0]}-{kept[-1]}")
    print("  by relation:")
    for r, n in t.relation_id.value_counts().items():
        print(f"    {r:22s} {n:,}")
    print("  entities by type:")
    for ty, n in ents["type"].value_counts().items():
        print(f"    {ty:10s} {n:,}")
    return t


if __name__ == "__main__":
    harvest_epa_tri()
