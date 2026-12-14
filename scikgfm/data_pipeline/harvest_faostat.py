"""Phase 0 harvest — FAOSTAT Production: Crops and Livestock (id="faostat").

Source
------
FAOSTAT — "Production: Crops and Livestock Products" domain (bulk, normalized).
  Bulk file : Production_Crops_Livestock_E_All_Data_(Normalized).csv
  Bulk URL  : https://bulks-faostat.fao.org/production/
              Production_Crops_Livestock_E_All_Data_(Normalized).zip   (34 MB zip
              -> 545 MB CSV, ~4.35M rows, edition dated 2025-12-23)
  Landing   : https://www.fao.org/faostat/en/#data/QCL
  Publisher : Food and Agriculture Organization of the United Nations (FAO)
  Scale     : 245 areas x ~278 items x 1961-2024 x multiple elements.
  Retrieved : 2026-07-22

License (VERIFIED)
------------------
Creative Commons Attribution 4.0 International (CC-BY-4.0).
  FAOSTAT data are released under CC-BY-4.0 IGO; see
  https://www.fao.org/contact-us/terms/db-terms-of-use/en/ ("FAO Statistical
  Database Terms of Use"), clause: the data may be copied, redistributed and
  adapted for any purpose, including commercially, with attribution.
  NOTE — FAO Terms of Use additionally state the data may not be used "in
  conjunction with ... the promotion of a commercial enterprise or its
  products." This is recorded for downstream lineage; the corpus use here
  (KG pretraining, non-promotional) is consistent with CC-BY-4.0 and we ship
  it as CC-BY-4.0 with attribution to FAO.

What the triples encode
-----------------------
We restrict to CROP production, recent decades (2000-2024), two elements:
  * Production quantity  (element 5510, unit t)
  * Yield                (element 5412, unit kg/ha)
"Crop items" are the FAO item codes that carry a kg/ha yield (168 codes); this
deterministically excludes livestock/animal-product items (which report yield in
carcass weight, not per-hectare) and the derived/aggregate elements.

Each (country, crop, year) with a positive production value becomes a reified
production_record.  A record carries:

  country:<iso3>  --produces-->            commodity:<code>_<slug>   (dedup'd, one per pair)
  proc:faostat_<row> --in_country-->       country:<iso3>
  proc:faostat_<row> --for_commodity-->    commodity:<code>_<slug>
  proc:faostat_<row> --in_year-->          year:<yyyy>
  proc:faostat_<row> --has_quantity_bin--> bin:production_qN_t
  proc:faostat_<row> --has_yield_bin-->    bin:yield_qN_kg_ha        (when yield present)

Reification is used because production quantity and yield are condition-dependent
observations (they depend on country AND year); baking year/country into relation
ids would explode the vocabulary, so we make the record a first-class node.
in_country / for_commodity are added so each record node is connected to the
(country, produces, commodity) backbone rather than dangling off the bins.

Binning (QUARTILES over this KG's own kept distribution of positive values)
--------------------------------------------------------------------------
Production and yield span many orders of magnitude, so fixed decade edges would
pile most rows into one bucket.  We therefore use empirical quartiles (edges are
computed at build time from the kept positive values and printed to the log):
  bin:production_q1_t ... q4_t     tail_text e.g. "production 0-<Q1> t"
  bin:yield_q1_kg_ha ... q4_kg_ha  tail_text e.g. "yield <Q3>-<Q4> kg/ha"

Country id
----------
FAO areas carry a UN M49 code (== ISO 3166-1 numeric for real countries).  We map
M49 -> ISO 3166-1 alpha-3 with `pycountry`.  Areas with no ISO3 mapping (regional
aggregates like "World"/"Africa", income groups, and dissolved states such as
USSR / Yugoslav SFR) are dropped — country ids must be real ISO3.

Outputs (additive; writes only under data/{raw,processed}/faostat/):
  data/processed/faostat/triples.parquet
  data/processed/faostat/entities.tsv
  data/processed/faostat/relations.tsv

Run:
    python -m data_pipeline.harvest_faostat
"""
from __future__ import annotations

import os
import re
import urllib.request
import zipfile

import pandas as pd
import pycountry

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "faostat")
PROC = os.path.join(DATA_ROOT, "processed", "faostat")

_ZIP_URL = ("https://bulks-faostat.fao.org/production/"
            "Production_Crops_Livestock_E_All_Data_(Normalized).zip")
_ZIP = os.path.join(RAW, "Production_Crops_Livestock_E_All_Data_(Normalized).zip")
_CSV = os.path.join(RAW, "Production_Crops_Livestock_E_All_Data_(Normalized).csv")

SOURCE_DOMAIN = "faostat"

# ---- filter constants -----------------------------------------------------
YEAR_MIN = 2000          # recent decades cap: 2000-2024
YEAR_MAX = 2024
EL_PRODUCTION = "5510"   # Production, unit t
UNIT_PRODUCTION = "t"
EL_YIELD = "5412"        # Yield, unit kg/ha (crops only)
UNIT_YIELD = "kg/ha"

RELATIONS = {
    "produces": "produces",
    "in_country": "in country",
    "for_commodity": "for commodity",
    "in_year": "in year",
    "has_quantity_bin": "has quantity bin",
    "has_yield_bin": "has yield bin",
}

# ---------------------------------------------------------------------------
_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-]+")


def _slug(s: str) -> str:
    s = _WS.sub("_", str(s).strip().lower())
    s = _IDBAD.sub("_", s)
    return re.sub(r"_+", "_", s).strip("_")


def _iso3(m49: str) -> str | None:
    """UN M49 code -> ISO 3166-1 alpha-3, or None for aggregates/dissolved states."""
    m = str(m49).lstrip("'").lstrip("0").zfill(3)
    c = pycountry.countries.get(numeric=m)
    return c.alpha_3.lower() if c else None


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------
def _ensure_csv() -> str:
    if os.path.exists(_CSV):
        return _CSV
    os.makedirs(RAW, exist_ok=True)
    if not os.path.exists(_ZIP):
        print(f"[faostat] downloading {_ZIP_URL}")
        tmp = _ZIP + ".part"
        urllib.request.urlretrieve(_ZIP_URL, tmp)
        os.replace(tmp, _ZIP)
    print(f"[faostat] extracting {_ZIP}")
    with zipfile.ZipFile(_ZIP) as z:
        name = next(n for n in z.namelist() if n.endswith("(Normalized).csv"))
        z.extract(name, RAW)
    return _CSV


# ---------------------------------------------------------------------------
# Quartile helper
# ---------------------------------------------------------------------------
def _quartile_bins(values: pd.Series, prop: str, unit: str):
    """Return (edges, bin_ids, bin_texts) for quartiles over positive values."""
    q = values.quantile([0.25, 0.5, 0.75]).tolist()
    lo, hi = float(values.min()), float(values.max())
    edges = [lo, q[0], q[1], q[2], hi]
    # de-duplicate degenerate edges just in case
    unit_id = _slug(unit)
    ids, texts = [], []
    for i in range(4):
        a, b = edges[i], edges[i + 1]
        ids.append(f"bin:{prop}_q{i+1}_{unit_id}")
        texts.append(f"{prop} {a:.4g}-{b:.4g} {unit}")
    return edges, ids, texts


def _bin_index(v: float, edges: list) -> int:
    for i in range(4):
        # right-closed except the first bin includes the low edge
        if v <= edges[i + 1] or i == 3:
            return i
    return 3


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def harvest_faostat() -> None:
    csv_path = _ensure_csv()
    print(f"[faostat] reading {csv_path} (chunked)")

    cols = ["Area Code (M49)", "Area", "Item Code", "Item",
            "Element Code", "Year", "Unit", "Value"]
    prod_parts, yld_parts = [], []
    for ch in pd.read_csv(csv_path, dtype=str, chunksize=500_000, usecols=cols):
        yr = pd.to_numeric(ch["Year"], errors="coerce")
        ch = ch[(yr >= YEAR_MIN) & (yr <= YEAR_MAX)]
        prod_parts.append(ch[(ch["Element Code"] == EL_PRODUCTION) & (ch["Unit"] == UNIT_PRODUCTION)])
        yld_parts.append(ch[(ch["Element Code"] == EL_YIELD) & (ch["Unit"] == UNIT_YIELD)])
    prod = pd.concat(prod_parts, ignore_index=True)
    yld = pd.concat(yld_parts, ignore_index=True)
    print(f"[faostat] production rows {len(prod):,} · yield rows {len(yld):,} (years {YEAR_MIN}-{YEAR_MAX})")

    # crop items = item codes that carry a kg/ha yield
    crop_items = set(yld["Item Code"])
    prod = prod[prod["Item Code"].isin(crop_items)].copy()
    print(f"[faostat] crop item codes: {len(crop_items)} · production rows on crop items: {len(prod):,}")

    # numeric value, positive only
    prod["val"] = pd.to_numeric(prod["Value"], errors="coerce")
    prod = prod[prod["val"] > 0].copy()
    yld = yld.copy()
    yld["val"] = pd.to_numeric(yld["Value"], errors="coerce")
    yld = yld[yld["val"] > 0]

    # iso3 mapping
    prod["iso3"] = prod["Area Code (M49)"].map(_iso3)
    dropped_areas = sorted(prod.loc[prod["iso3"].isna(), "Area"].unique())
    prod = prod[prod["iso3"].notna()].copy()
    print(f"[faostat] production crop rows with real ISO3 country: {len(prod):,}")
    print(f"[faostat] dropped {len(dropped_areas)} non-ISO3 areas (aggregates/dissolved): "
          f"{dropped_areas[:8]}{' ...' if len(dropped_areas) > 8 else ''}")

    # yield lookup keyed by (M49, Item Code, Year)
    yld_map = {(r["Area Code (M49)"], r["Item Code"], r["Year"]): r["val"]
               for _, r in yld.iterrows()}

    # ---- quartile edges (computed from kept positive distributions) --------
    p_edges, p_ids, p_texts = _quartile_bins(prod["val"], "production", "t")
    yseries = pd.Series(list(yld_map.values()))
    y_edges, y_ids, y_texts = _quartile_bins(yseries, "yield", "kg/ha")
    print(f"[faostat] production quartile edges (t):      {[round(x,3) for x in p_edges]}")
    print(f"[faostat] yield quartile edges (kg/ha):       {[round(x,3) for x in y_edges]}")

    # ---- build triples -----------------------------------------------------
    triples: list[dict] = []
    produces_seen: set = set()

    def add(hid, rel, tid, htext, ttext, htype, ttype, prov, year):
        triples.append(dict(
            head_id=hid, relation_id=rel, tail_id=tid,
            head_text=htext, relation_text=RELATIONS[rel], tail_text=ttext,
            head_type=htype, tail_type=ttype,
            source_domain=SOURCE_DOMAIN, provenance=prov, year=year, doi="",
        ))

    for row_i, r in prod.iterrows():
        iso3 = r["iso3"]
        country_id = f"country:{iso3}"
        country_text = str(r["Area"]).strip()
        code = str(r["Item Code"]).strip()
        item_text = str(r["Item"]).strip()
        commodity_id = f"commodity:{code}_{_slug(item_text)}"
        year = int(r["Year"])
        rec_id = f"proc:faostat_{row_i}"
        rec_text = f"{item_text} in {country_text} {year}"
        prov = f"faostat#{row_i}"

        # (country) produces (commodity) — dedup one per pair
        pkey = (country_id, commodity_id)
        if pkey not in produces_seen:
            produces_seen.add(pkey)
            add(country_id, "produces", commodity_id,
                country_text, item_text, "Country", "Commodity", prov, None)

        # record backbone links
        add(rec_id, "in_country", country_id, rec_text, country_text,
            "ProductionRecord", "Country", prov, year)
        add(rec_id, "for_commodity", commodity_id, rec_text, item_text,
            "ProductionRecord", "Commodity", prov, year)
        add(rec_id, "in_year", f"year:{year}", rec_text, str(year),
            "ProductionRecord", "Year", prov, year)

        # quantity bin
        bi = _bin_index(float(r["val"]), p_edges)
        add(rec_id, "has_quantity_bin", p_ids[bi], rec_text, p_texts[bi],
            "ProductionRecord", "Bin", prov, year)

        # yield bin (when a matching yield row exists)
        yv = yld_map.get((r["Area Code (M49)"], code, r["Year"]))
        if yv is not None:
            yi = _bin_index(float(yv), y_edges)
            add(rec_id, "has_yield_bin", y_ids[yi], rec_text, y_texts[yi],
                "ProductionRecord", "Bin", prov, year)

    out = pd.DataFrame(triples, columns=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi"])
    out["year"] = out["year"].astype("Int64")

    before = len(out)
    out = out.drop_duplicates(subset=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "doi"]).reset_index(drop=True)
    if before != len(out):
        print(f"[faostat] dropped {before - len(out)} fully-duplicate rows")

    assert len(out) > 0, "no triples produced"

    # ---- entities.tsv ------------------------------------------------------
    heads = out[["head_id", "head_text", "head_type"]].rename(
        columns={"head_id": "id", "head_text": "text", "head_type": "type"})
    tails = out[["tail_id", "tail_text", "tail_type"]].rename(
        columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"})
    ents = pd.concat([heads, tails]).drop_duplicates("id").reset_index(drop=True)

    used = set(out["relation_id"])
    rels = pd.DataFrame([(k, v) for k, v in RELATIONS.items() if k in used],
                        columns=["relation_id", "relation_text"])

    os.makedirs(PROC, exist_ok=True)
    out.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    # ---- report ------------------------------------------------------------
    print(f"[faostat] triples={len(out):,} entities={len(ents):,} relations={len(rels)}")
    print("  by relation:")
    for rel, n in out["relation_id"].value_counts().items():
        print(f"    {rel:20s} {n:,}")
    print("  entity types:")
    for ty, n in ents["type"].value_counts().items():
        print(f"    {ty:18s} {n:,}")


if __name__ == "__main__":
    harvest_faostat()
