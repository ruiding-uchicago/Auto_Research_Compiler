"""Phase 0 harvest — WRI Global Power Plant Database KG (id="wri_powerplant").

Source
------
WRI Global Power Plant Database v1.3.0
  Repository : https://github.com/wri/global-power-plant-database
  Data file  : output_database/global_power_plant_database.csv
  Landing    : https://datasets.wri.org/dataset/globalpowerplantdatabase
  License    : Creative Commons Attribution 4.0 International (CC-BY-4.0)
               Verified from repository README.md section "License":
               "The database is licensed under a Creative Commons Attribution
               4.0 International License" (SPDX: CC-BY-4.0; redistribution
               of derived works is permitted with attribution).
  Scale      : 34,936 plants in 167 countries.
  Retrieved  : 2026-07-22

Coverage
--------
Each plant (identified by its unique gppd_idnr) contributes up to 4 triples:
  1. (plant, uses_fuel, fuel)              — primary_fuel (always present)
  2. (plant, uses_fuel, fuel)              — other_fuel1/2/3 (when non-null)
  3. (plant, located_in_country, country)  — ISO-3166-1 alpha-3 country code
  4. (plant, has_capacity_bin, bin)        — capacity_mw binned into quartiles
  5. (plant, commissioned_in_era, era)     — commissioning_year (50% of plants)

Entity types
------------
  PowerPlant   plant:<gppd_idnr>              e.g. plant:geodb0040538
  Fuel         class:fuel/<slug>              e.g. class:fuel/solar
  Country      class:country/<iso3>           e.g. class:country/afg
  Bin          bin:capacity_<lo>_<hi>_mw      e.g. bin:capacity_4.9_16.75_mw
  Era          class:era/<era_label>          e.g. class:era/2005_2014

Capacity binning (quartiles over the full 34,936-plant distribution):
  Q1 : 1.0–4.9 MW        → bin:capacity_1.0_4.9_mw     "1.0-4.9 MW"
  Q2 : 4.9–16.75 MW      → bin:capacity_4.9_16.75_mw   "4.9-16.75 MW"
  Q3 : 16.75–75.34 MW    → bin:capacity_16.75_75.34_mw "16.75-75.34 MW"
  Q4 : >75.34 MW         → bin:capacity_75.34_22500_mw ">75.34 MW"

Era binning (physically meaningful epoch boundaries):
  pre-1970   : before 1970         → class:era/pre_1970
  1970–1989  : 1970-1989           → class:era/1970_1989
  1990–2004  : 1990-2004           → class:era/1990_2004
  2005–2014  : 2005-2014           → class:era/2005_2014
  2015+      : 2015 onward         → class:era/2015_plus

No measurement reification: capacity and era are unconditional per-plant
properties, not condition-dependent measurements.

Outputs (additive; writes only under data/{raw,processed}/wri_powerplant/):
  data/processed/wri_powerplant/triples.parquet
  data/processed/wri_powerplant/entities.tsv
  data/processed/wri_powerplant/relations.tsv

Run:
    python -m data_pipeline.harvest_wri_powerplant
"""
from __future__ import annotations

import os
import re
import urllib.request

import pandas as pd

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "wri_powerplant")
PROC = os.path.join(DATA_ROOT, "processed", "wri_powerplant")

_CSV_FNAME = "global_power_plant_database.csv"
_CSV = os.path.join(RAW, _CSV_FNAME)
_URL = ("https://raw.githubusercontent.com/wri/global-power-plant-database"
        "/master/output_database/global_power_plant_database.csv")

SOURCE_DOMAIN = "wri_powerplant"

# ---------------------------------------------------------------------------
# Relations
# ---------------------------------------------------------------------------
RELATIONS = {
    "uses_fuel": "uses fuel",
    "located_in_country": "located in country",
    "has_capacity_bin": "has capacity bin",
    "commissioned_in_era": "commissioned in era",
}

# ---------------------------------------------------------------------------
# Capacity quartile bin edges (computed from full 34,936-plant distribution)
# Q0=1.0  Q1=4.9  Q2=16.745  Q3=75.34425  Q4=22500  (from pd describe)
# Rounded to 2 d.p. for readable bin ids/labels; inclusive on both ends via pd.cut.
# ---------------------------------------------------------------------------
_CAP_EDGES = [1.0, 4.9, 16.75, 75.34, 22500.0]
_CAP_IDS = [
    "bin:capacity_1.0_4.9_mw",
    "bin:capacity_4.9_16.75_mw",
    "bin:capacity_16.75_75.34_mw",
    "bin:capacity_75.34_22500_mw",
]
_CAP_TEXTS = [
    "1.0-4.9 MW",
    "4.9-16.75 MW",
    "16.75-75.34 MW",
    "75.34-22500 MW",
]

# ---------------------------------------------------------------------------
# Era bins — physically meaningful epoch boundaries
# ---------------------------------------------------------------------------
_ERA_DEFS = [
    # (label_id, text, year_lo_inclusive, year_hi_inclusive)
    ("pre_1970",  "before 1970",  None, 1969),
    ("1970_1989", "1970-1989",    1970, 1989),
    ("1990_2004", "1990-2004",    1990, 2004),
    ("2005_2014", "2005-2014",    2005, 2014),
    ("2015_plus", "2015 onward",  2015, None),
]


def _era_for_year(year: float) -> str | None:
    """Return the era class id for a commissioning year, or None."""
    y = int(round(year))
    for label, _txt, lo, hi in _ERA_DEFS:
        if (lo is None or y >= lo) and (hi is None or y <= hi):
            return f"class:era/{label}"
    return None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-./]+")


def _slug(s: str) -> str:
    """Normalise a short string to a safe id fragment."""
    s = _WS.sub("_", str(s).strip().lower())
    s = _IDBAD.sub("_", s)
    return re.sub(r"_+", "_", s).strip("_")


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------
def _ensure_csv() -> str:
    if os.path.exists(_CSV):
        return _CSV
    os.makedirs(RAW, exist_ok=True)
    print(f"[wri_powerplant] downloading {_URL}")
    tmp = _CSV + ".part"
    urllib.request.urlretrieve(_URL, tmp)
    os.replace(tmp, _CSV)
    print(f"[wri_powerplant] saved to {_CSV}")
    return _CSV


# ---------------------------------------------------------------------------
# Main harvester
# ---------------------------------------------------------------------------
def harvest_wri_powerplant() -> None:
    csv_path = _ensure_csv()
    df = pd.read_csv(csv_path, low_memory=False)
    print(f"[wri_powerplant] raw rows: {len(df):,}  columns: {list(df.columns)}")

    # Sanity-check key columns are present
    for col in ("gppd_idnr", "primary_fuel", "country", "capacity_mw"):
        assert col in df.columns, f"Expected column missing: {col}"

    # ---- capacity bins (quartiles) ----------------------------------------
    # pd.cut with _CAP_EDGES (include_lowest=True so min value falls in Q1)
    cap_bin_codes = pd.cut(
        df["capacity_mw"],
        bins=_CAP_EDGES,
        labels=_CAP_IDS,
        include_lowest=True,
        right=True,
    )

    # ---- build triples -------------------------------------------------------
    triples: list[dict] = []

    def _add(head_id, rel, tail_id, head_text, tail_text, head_type, tail_type, prov):
        triples.append(dict(
            head_id=head_id,
            relation_id=rel,
            tail_id=tail_id,
            head_text=head_text,
            relation_text=RELATIONS[rel],
            tail_text=tail_text,
            head_type=head_type,
            tail_type=tail_type,
            source_domain=SOURCE_DOMAIN,
            provenance=prov,
        ))

    for idx, row in df.iterrows():
        gppd = str(row["gppd_idnr"]).strip()
        plant_id = f"plant:{gppd.lower()}"
        plant_text = str(row["name"]).strip() if pd.notna(row["name"]) else gppd
        prov = f"wri_powerplant#{gppd}"

        # ---- uses_fuel (primary) -------------------------------------------
        pf = str(row["primary_fuel"]).strip()
        if pf and pf.lower() != "nan":
            fuel_slug = _slug(pf)
            _add(plant_id, "uses_fuel", f"class:fuel/{fuel_slug}",
                 plant_text, pf, "PowerPlant", "Fuel", prov)

        # ---- uses_fuel (secondary fuels) ------------------------------------
        for fcol in ("other_fuel1", "other_fuel2", "other_fuel3"):
            fv = row.get(fcol)
            if pd.notna(fv) and str(fv).strip() and str(fv).strip().lower() != "nan":
                fs = str(fv).strip()
                _add(plant_id, "uses_fuel", f"class:fuel/{_slug(fs)}",
                     plant_text, fs, "PowerPlant", "Fuel", prov)

        # ---- located_in_country ---------------------------------------------
        iso3 = str(row["country"]).strip().lower()
        country_text = str(row["country_long"]).strip() if pd.notna(row.get("country_long")) else iso3.upper()
        _add(plant_id, "located_in_country", f"class:country/{iso3}",
             plant_text, country_text, "PowerPlant", "Country", prov)

        # ---- has_capacity_bin -----------------------------------------------
        cap_bin_id = cap_bin_codes.iloc[idx]
        if pd.notna(cap_bin_id):
            bin_idx = _CAP_IDS.index(cap_bin_id)
            _add(plant_id, "has_capacity_bin", cap_bin_id,
                 plant_text, _CAP_TEXTS[bin_idx], "PowerPlant", "Bin", prov)

        # ---- commissioned_in_era (only when year is present) ----------------
        cy = row.get("commissioning_year")
        if pd.notna(cy):
            era_id = _era_for_year(float(cy))
            if era_id is not None:
                # find matching era definition
                era_slug = era_id.split("/")[-1]
                era_text = next(t for l, t, *_ in _ERA_DEFS if l == era_slug)
                _add(plant_id, "commissioned_in_era", era_id,
                     plant_text, era_text, "PowerPlant", "Era", prov)

    # ---- assemble DataFrame --------------------------------------------------
    out = pd.DataFrame(triples, columns=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
    ])

    # Drop fully-duplicate rows (should be none, but be safe)
    before = len(out)
    out = out.drop_duplicates().reset_index(drop=True)
    if before != len(out):
        print(f"[wri_powerplant] dropped {before - len(out)} fully-duplicate rows")

    assert len(out) > 0, "No triples produced — check CSV schema."

    # ---- entities.tsv --------------------------------------------------------
    heads = out[["head_id", "head_text", "head_type"]].rename(
        columns={"head_id": "id", "head_text": "text", "head_type": "type"})
    tails = out[["tail_id", "tail_text", "tail_type"]].rename(
        columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"})
    # Drop-duplicate keeping first (head_text for plants is the authoritative plant name)
    ents = (pd.concat([heads, tails])
              .drop_duplicates("id")
              .reset_index(drop=True))

    # ---- relations.tsv -------------------------------------------------------
    used_rels = set(out["relation_id"])
    rels = pd.DataFrame(
        [(r, t) for r, t in RELATIONS.items() if r in used_rels],
        columns=["relation_id", "relation_text"],
    )

    # ---- write ---------------------------------------------------------------
    os.makedirs(PROC, exist_ok=True)
    out.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    # ---- report --------------------------------------------------------------
    print(f"[wri_powerplant] triples={len(out):,}  entities={len(ents):,}  "
          f"relations={len(rels)}")
    print("  by relation:")
    for rel, n in out["relation_id"].value_counts().items():
        print(f"    {rel:25s} {n:,}")
    print("  entity types:")
    for t, n in ents["type"].value_counts().items():
        print(f"    {t:15s} {n:,}")
    print("  capacity bin distribution:")
    cap_triples = out[out.relation_id == "has_capacity_bin"]
    for bid, n in cap_triples["tail_id"].value_counts().items():
        print(f"    {bid}  {n:,}")
    print("  era distribution:")
    era_triples = out[out.relation_id == "commissioned_in_era"]
    for eid, n in era_triples["tail_id"].value_counts().sort_index().items():
        print(f"    {eid}  {n:,}")


if __name__ == "__main__":
    harvest_wri_powerplant()
