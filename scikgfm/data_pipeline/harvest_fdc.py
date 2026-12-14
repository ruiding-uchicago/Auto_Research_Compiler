"""Phase 0 harvest — USDA FoodData Central food-composition KG (id="fdc").

Source
------
USDA FoodData Central (FDC) — https://fdc.nal.usda.gov/download-datasets/
License: CC0 1.0 Public Domain (explicitly stated at
    https://www.ars.usda.gov/northeast-area/beltsville-md-bhnrc/
    beltsville-human-nutrition-research-center/methods-and-application-of-food-
    composition-laboratory/mafcl-site-pages/sr17-doc/ and confirmed on the FDC
    download page: "USDA FoodData Central data are in the public domain.")
Retrieved: 2026-07-22

Datasets used
-------------
Two clean analytical/curated subsets (no branded foods):

1. SR Legacy (Standard Reference Legacy, release 2018-04):
       FoodData_Central_sr_legacy_food_csv_2018-04.zip
   ~7 793 foods, each with up to ~100 nutrients per food (644 125 total
   nutrient records), all foods categorised.

2. Foundation Foods (release 2026-04-30), foundation_food data_type only:
       FoodData_Central_foundation_food_csv_2026-04-30.zip
   469 foods representing the most precisely analytically characterised
   USDA reference foods, ~46 nutrients per food (21 459 nutrient records).

These two datasets share no fdcIds (FDC-assigned identifiers are globally
unique across all FDC datasets).

KG schema
---------
Entity prefixes
    food:<fdcId>                    Food            (e.g. food:167512)
    nutrient:<nutrientId>           Nutrient        (e.g. nutrient:1003)
    class:foodcategory/<slug>       Class           (e.g. class:foodcategory/baked_products)
    class:unit/<slug>               Class           (e.g. class:unit/g)
    bin:<nutrient_slug>_<lo>_<hi>_<unit_slug>  Bin  (e.g. bin:protein_2.5_10.4_g)

Relations (4 types)
    in_food_category     Food → Class(FoodCategory)   one per food
    has_nutrient         Food → Nutrient               one per food-nutrient pair with amount > 0
    has_nutrient_amount_bin  Food → Bin               one per food-nutrient pair with amount > 0
    measured_in_unit     Nutrient → Class(Unit)        one per nutrient present in data

Continuous-value binning (harvest conventions §3 / P-BUCKET)
-------------------------------------------------------
Quartile bins (4 bins) per nutrient, computed over amount > 0 values
across BOTH datasets together.  Edges are real numeric values from the
distribution, rounded to 4 significant figures for the bin entity ID.
Nutrients with fewer than 5 distinct non-zero values get as many quantile
bands as they can support (min 2); degenerate nutrients (< 2 distinct
values) are still emitted for has_nutrient but not for has_nutrient_amount_bin.

Year / DOI
----------
year  = 4-digit integer extracted from food.publication_date where available;
        null (pd.NA) for the measured_in_unit nutrient-definition triples.
doi   = "" everywhere (FDC foods have no per-food DOI; none fabricated).

2 M-triple cap
--------------
The combined dataset produces ~990 k triples, well under the 2 M cap.
No subsampling is needed.  If re-run against a future FDC release that
expands the dataset beyond 2 M triples, add deterministic subsampling
(fixed seed, stride on food fdcIds sorted ascending) at the marked point
below (search: CAP_SUBSAMPLE).

Outputs (writes only under data/{raw,processed}/fdc/):
    data/processed/fdc/triples.parquet
    data/processed/fdc/entities.tsv
    data/processed/fdc/relations.tsv

Run:
    python -m data_pipeline.harvest_fdc
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import zipfile

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Paths and constants
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
PROC = os.path.join(DATA_ROOT, "processed", "fdc")
RAW = os.path.join(DATA_ROOT, "raw", "fdc")

SOURCE_DOMAIN = "fdc"
TRIPLE_CAP = 2_000_000

# Download URLs
SRL_ZIP_URL = (
    "https://fdc.nal.usda.gov/fdc-datasets/"
    "FoodData_Central_sr_legacy_food_csv_2018-04.zip"
)
FDN_ZIP_URL = (
    "https://fdc.nal.usda.gov/fdc-datasets/"
    "FoodData_Central_foundation_food_csv_2026-04-30.zip"
)
SRL_ZIP = os.path.join(RAW, "FoodData_Central_sr_legacy_food_csv_2018-04.zip")
FDN_ZIP = os.path.join(
    RAW, "FoodData_Central_foundation_food_csv_2026-04-30.zip"
)

SRL_PREFIX = "FoodData_Central_sr_legacy_food_csv_2018-04"
FDN_PREFIX = "FoodData_Central_foundation_food_csv_2026-04-30"

# Relation vocabulary
RELATIONS: dict[str, str] = {
    "in_food_category": "in food category",
    "has_nutrient": "has nutrient",
    "has_nutrient_amount_bin": "has nutrient amount bin",
    "measured_in_unit": "measured in unit",
}

COLS = [
    "head_id", "relation_id", "tail_id",
    "head_text", "relation_text", "tail_text",
    "head_type", "tail_type",
    "source_domain", "provenance", "year", "doi",
]

# ---------------------------------------------------------------------------
# Utility functions
# ---------------------------------------------------------------------------
_NONSAFE = re.compile(r"[^a-z0-9]+")


def _slug(s: str) -> str:
    """Lowercase, collapse non-alphanumeric runs to '_', strip leading/trailing."""
    s = _NONSAFE.sub("_", str(s).strip().lower())
    return re.sub(r"_+", "_", s).strip("_")


def _fmt(v: float) -> str:
    """Format a float for use in a bin entity ID (4 sig figs, decimal form preferred)."""
    # Avoid scientific notation for typical nutrient value ranges.
    if v == 0.0:
        return "0"
    abs_v = abs(v)
    if 0.0001 <= abs_v < 10000:
        # Use %g-style with 4 sig figs; strip trailing zeros
        s = f"{v:.4g}"
    else:
        # Fallback: fixed precision
        s = f"{v:.6f}".rstrip("0").rstrip(".")
    # Remove any '+' in exponent notation (makes ID safer, though validator
    # allows non-whitespace chars after the colon)
    return s.replace("e+0", "e").replace("e+", "e").replace("e-0", "em").replace("e-", "em")


def _quartile_edges(values: pd.Series, q: int = 4) -> list[float] | None:
    """Compute quartile bin edges over the given Series (drops NaN).
    Returns None if fewer than 2 distinct values.
    """
    v = pd.to_numeric(values, errors="coerce").dropna()
    if len(v) < 2:
        return None
    n_q = min(q, max(2, v.nunique()))
    edges = sorted(set(v.quantile([i / n_q for i in range(n_q + 1)]).tolist()))
    return edges if len(edges) >= 2 else None


def _assign_bin(edges: list[float], value: float) -> tuple[float, float]:
    """Assign value to the appropriate (lo, hi) interval in edges."""
    for lo, hi in zip(edges, edges[1:]):
        if lo <= value <= hi:
            return lo, hi
    if value < edges[0]:
        return edges[0], edges[1]
    return edges[-2], edges[-1]


# ---------------------------------------------------------------------------
# Download helpers
# ---------------------------------------------------------------------------
def _download(url: str, dest: str) -> None:
    """Download url to dest using curl if available, else urllib."""
    tmp = dest + ".part"
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if shutil.which("curl"):
        rc = subprocess.run(
            ["curl", "-sSL", "--fail", "--max-time", "600", "-o", tmp, url],
            capture_output=True, text=True,
        )
        if rc.returncode != 0:
            raise RuntimeError(f"curl failed for {url}:\n{rc.stderr.strip()}")
    else:
        import urllib.request
        urllib.request.urlretrieve(url, tmp)
    os.replace(tmp, dest)


def _ensure_zip(zip_path: str, url: str) -> None:
    """Ensure the zip file exists at zip_path, downloading if needed."""
    if os.path.exists(zip_path):
        return
    print(f"[fdc] downloading {os.path.basename(zip_path)} ...")
    _download(url, zip_path)
    sz = os.path.getsize(zip_path) / 1e6
    print(f"[fdc]   -> {sz:.1f} MB")


def _read_zip_csv(
    zip_path: str,
    inner_prefix: str,
    filename: str,
    **kwargs,
) -> pd.DataFrame:
    """Read a CSV file from inside a zip archive."""
    inner = f"{inner_prefix}/{filename}"
    with zipfile.ZipFile(zip_path) as z:
        with z.open(inner) as fh:
            return pd.read_csv(fh, dtype=str, keep_default_na=False, **kwargs)


# ---------------------------------------------------------------------------
# Main harvest
# ---------------------------------------------------------------------------
def harvest_fdc() -> None:
    os.makedirs(RAW, exist_ok=True)
    os.makedirs(PROC, exist_ok=True)

    # ---- 1. Ensure raw zips are present ----------------------------------- #
    _ensure_zip(SRL_ZIP, SRL_ZIP_URL)
    _ensure_zip(FDN_ZIP, FDN_ZIP_URL)

    # ---- 2. Load SR Legacy ------------------------------------------------ #
    print("[fdc] loading SR Legacy ...")
    srl_food = _read_zip_csv(SRL_ZIP, SRL_PREFIX, "food.csv")
    srl_fn = _read_zip_csv(SRL_ZIP, SRL_PREFIX, "food_nutrient.csv",
                           usecols=["id", "fdc_id", "nutrient_id", "amount"])
    srl_nut = _read_zip_csv(SRL_ZIP, SRL_PREFIX, "nutrient.csv")
    srl_cat = _read_zip_csv(SRL_ZIP, SRL_PREFIX, "food_category.csv")

    print(f"[fdc]   SRL foods: {len(srl_food):,}  nutrient records: {len(srl_fn):,}")

    # ---- 3. Load Foundation Foods (foundation_food type only) ------------- #
    print("[fdc] loading Foundation Foods (foundation_food type only) ...")
    fdn_food_all = _read_zip_csv(FDN_ZIP, FDN_PREFIX, "food.csv")
    fdn_food = fdn_food_all[fdn_food_all["data_type"] == "foundation_food"].copy()
    fdn_fn_all = _read_zip_csv(FDN_ZIP, FDN_PREFIX, "food_nutrient.csv",
                                usecols=["id", "fdc_id", "nutrient_id", "amount"])
    fdn_nut = _read_zip_csv(FDN_ZIP, FDN_PREFIX, "nutrient.csv")
    # food_category is the same schema in both zips
    fdn_cat = _read_zip_csv(FDN_ZIP, FDN_PREFIX, "food_category.csv")
    fdn_ids = set(fdn_food["fdc_id"])
    fdn_fn = fdn_fn_all[fdn_fn_all["fdc_id"].isin(fdn_ids)].copy()

    print(f"[fdc]   FDN foods: {len(fdn_food):,}  nutrient records: {len(fdn_fn):,}")

    # ---- 4. Build merged nutrient lookup ---------------------------------- #
    # Foundation Foods nutrient table is a superset (+2 nutrients vs SR Legacy)
    nut = pd.concat([srl_nut, fdn_nut], ignore_index=True).drop_duplicates("id")
    nut = nut.set_index("id")[["name", "unit_name"]]
    print(f"[fdc]   total distinct nutrients: {len(nut):,}")

    # Build merged food-category lookup (same content across both zips)
    cat_df = pd.concat([srl_cat, fdn_cat], ignore_index=True).drop_duplicates("id")
    cat_lookup: dict[str, tuple[str, str]] = {}  # cat_id -> (slug, description)
    for _, row in cat_df.iterrows():
        cid = row["id"].strip()
        desc = row["description"].strip()
        cat_lookup[cid] = (_slug(desc), desc)

    # ---- 5. Merge food tables --------------------------------------------- #
    # Tag source
    srl_food = srl_food.copy()
    fdn_food = fdn_food.copy()
    srl_food["_src"] = "srl"
    fdn_food["_src"] = "fdn"
    food_df = pd.concat(
        [srl_food[["fdc_id", "description", "food_category_id",
                   "publication_date", "_src"]],
         fdn_food[["fdc_id", "description", "food_category_id",
                   "publication_date", "_src"]]],
        ignore_index=True,
    )
    print(f"[fdc]   total foods: {len(food_df):,}")

    # ---- 6. Merge food-nutrient tables ------------------------------------ #
    srl_fn = srl_fn.copy()
    fdn_fn = fdn_fn.copy()
    srl_fn["_src"] = "srl"
    fdn_fn["_src"] = "fdn"
    fn_df = pd.concat([srl_fn, fdn_fn], ignore_index=True)
    fn_df["amount_f"] = pd.to_numeric(fn_df["amount"], errors="coerce")
    # Keep only rows with a positive amount (see docstring for rationale)
    fn_pos = fn_df[fn_df["amount_f"] > 0].copy()
    print(
        f"[fdc]   food-nutrient records: {len(fn_df):,}  "
        f"(amount > 0: {len(fn_pos):,})"
    )

    # ---- 7. Compute quartile bin edges per nutrient ----------------------- #
    # (harvest conventions §3 / P-BUCKET: quartiles over THIS KG's distribution)
    print("[fdc] computing quartile bin edges per nutrient ...")
    bin_edges: dict[str, list[float]] = {}  # nutrient_id -> edges
    for nut_id, grp in fn_pos.groupby("nutrient_id"):
        edges = _quartile_edges(grp["amount_f"])
        if edges:
            bin_edges[str(nut_id)] = edges
    print(f"[fdc]   nutrients with valid bin edges: {len(bin_edges):,}")

    # ---- 8. Build year lookup from food.csv publication_date -------------- #
    pub_year: dict[str, int] = {}
    for _, row in food_df.iterrows():
        fid = row["fdc_id"].strip()
        pd_str = row.get("publication_date", "")
        if pd_str and len(pd_str) >= 4 and pd_str[:4].isdigit():
            pub_year[fid] = int(pd_str[:4])

    # ---- 9. Assemble triples --------------------------------------------- #
    print("[fdc] assembling triples ...")

    # De-duplication: track seen (head_id, relation_id, tail_id) keys
    seen: set[tuple[str, str, str]] = set()
    rows: list[dict] = []

    def _emit(
        head_id: str, rel: str, tail_id: str,
        head_text: str, tail_text: str,
        head_type: str, tail_type: str,
        provenance: str, year=None,
    ) -> None:
        key = (head_id, rel, tail_id)
        if key in seen:
            return
        seen.add(key)
        rows.append(dict(
            head_id=head_id, relation_id=rel, tail_id=tail_id,
            head_text=head_text, relation_text=RELATIONS[rel], tail_text=tail_text,
            head_type=head_type, tail_type=tail_type,
            source_domain=SOURCE_DOMAIN, provenance=provenance,
            year=year, doi="",
        ))

    # 9a. in_food_category triples
    n_no_cat = 0
    for _, row in food_df.iterrows():
        fid = row["fdc_id"].strip()
        desc = row["description"].strip()
        cat_id = row["food_category_id"].strip()
        yr = pub_year.get(fid)
        prov = f"fdc#{row['_src']}_food/{fid}"

        if not cat_id or cat_id not in cat_lookup:
            n_no_cat += 1
            continue
        cat_slug, cat_desc = cat_lookup[cat_id]
        _emit(
            f"food:{fid}", "in_food_category",
            f"class:foodcategory/{cat_slug}",
            desc, cat_desc,
            "Food", "Class",
            prov, yr,
        )

    print(f"[fdc]   in_food_category: {sum(1 for r in rows if r['relation_id']=='in_food_category'):,} "
          f"(skipped {n_no_cat} foods with no category)")

    # 9b. has_nutrient and has_nutrient_amount_bin triples
    n_no_nut_meta = 0
    n_no_bin = 0
    food_lookup: dict[str, str] = {}  # fdc_id -> description
    for _, row in food_df.iterrows():
        food_lookup[row["fdc_id"].strip()] = row["description"].strip()

    for _, row in fn_pos.iterrows():
        fid = row["fdc_id"].strip()
        nut_id = row["nutrient_id"].strip()
        fn_rec_id = row["id"].strip()
        src = row["_src"]
        amount = row["amount_f"]
        yr = pub_year.get(fid)
        prov = f"fdc#fn_{fn_rec_id}"

        food_text = food_lookup.get(fid, f"FDC food {fid}")
        if nut_id not in nut.index:
            n_no_nut_meta += 1
            continue
        nut_name = nut.at[nut_id, "name"].strip()
        nut_unit = nut.at[nut_id, "unit_name"].strip()

        # has_nutrient
        _emit(
            f"food:{fid}", "has_nutrient", f"nutrient:{nut_id}",
            food_text, nut_name,
            "Food", "Nutrient",
            prov, yr,
        )

        # has_nutrient_amount_bin
        if nut_id not in bin_edges:
            n_no_bin += 1
            continue
        edges = bin_edges[nut_id]
        lo, hi = _assign_bin(edges, amount)
        unit_slug = _slug(nut_unit) or "unit"
        nut_slug = _slug(nut_name)[:40].strip("_")
        bin_id = f"bin:{nut_slug}_{_fmt(lo)}_{_fmt(hi)}_{unit_slug}"
        bin_text = f"{_fmt(lo)}-{_fmt(hi)} {nut_unit}"
        _emit(
            f"food:{fid}", "has_nutrient_amount_bin", bin_id,
            food_text, bin_text,
            "Food", "Bin",
            prov, yr,
        )

    print(f"[fdc]   has_nutrient: {sum(1 for r in rows if r['relation_id']=='has_nutrient'):,}")
    print(f"[fdc]   has_nutrient_amount_bin: {sum(1 for r in rows if r['relation_id']=='has_nutrient_amount_bin'):,}")
    print(f"[fdc]   skipped (no nutrient meta): {n_no_nut_meta}  skipped (degenerate bin): {n_no_bin}")

    # 9c. measured_in_unit triples (nutrient → unit, one per nutrient in data)
    used_nut_ids = set(fn_pos["nutrient_id"].unique())
    for nut_id in sorted(used_nut_ids):
        if nut_id not in nut.index:
            continue
        nut_name = nut.at[nut_id, "name"].strip()
        nut_unit = nut.at[nut_id, "unit_name"].strip()
        if not nut_unit:
            continue
        unit_slug = _slug(nut_unit) or "unit"
        unit_id = f"class:unit/{unit_slug}"
        _emit(
            f"nutrient:{nut_id}", "measured_in_unit", unit_id,
            nut_name, nut_unit,
            "Nutrient", "Class",
            f"fdc#nutrient_{nut_id}", None,
        )

    print(f"[fdc]   measured_in_unit: {sum(1 for r in rows if r['relation_id']=='measured_in_unit'):,}")

    # ---- 10. CAP_SUBSAMPLE check ----------------------------------------- #
    # (No subsampling needed: ~990k triples << 2M cap)
    if len(rows) > TRIPLE_CAP:
        print(f"[fdc] WARNING: {len(rows):,} rows exceed {TRIPLE_CAP:,} cap — "
              f"subsampling by food fdcId stride (seed=42)")
        # Deterministic subsample on foods: keep every k-th food (sorted ascending)
        all_foods = sorted({r["head_id"] for r in rows if r["head_type"] == "Food"})
        k = 1
        while len(all_foods[::k]) * (len(rows) / max(len(all_foods), 1)) > TRIPLE_CAP:
            k += 1
        keep = set(all_foods[::k])
        rows = [r for r in rows
                if r["head_type"] != "Food" or r["head_id"] in keep]
        print(f"[fdc]   stride={k}, kept {len(keep):,} foods, {len(rows):,} triples")

    # ---- 11. Build DataFrame --------------------------------------------- #
    out = pd.DataFrame(rows, columns=COLS)
    out["year"] = pd.to_numeric(out["year"], errors="coerce").astype("Int64")
    # Guarantee no fully-identical duplicates (should be zero from _emit logic)
    out = out.drop_duplicates().reset_index(drop=True)
    assert len(out) > 0, "no triples built"

    # ---- 12. entities.tsv ----------------------------------------------- #
    heads = out[["head_id", "head_text", "head_type"]].rename(
        columns={"head_id": "id", "head_text": "text", "head_type": "type"})
    tails = out[["tail_id", "tail_text", "tail_type"]].rename(
        columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"})
    ents = (pd.concat([heads, tails], ignore_index=True)
              .drop_duplicates("id")
              .reset_index(drop=True))

    # ---- 13. relations.tsv ----------------------------------------------- #
    rels = pd.DataFrame(
        [(r, t) for r, t in RELATIONS.items() if r in set(out["relation_id"])],
        columns=["relation_id", "relation_text"],
    )

    # ---- 14. Write outputs ----------------------------------------------- #
    out.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    # ---- 15. Report ------------------------------------------------------- #
    print(f"\n[fdc] DONE")
    print(f"  triples:  {len(out):,}")
    print(f"  entities: {len(ents):,}")
    print(f"  relations: {len(rels)}")
    print("  by relation:")
    for r_id, n in out["relation_id"].value_counts().items():
        print(f"    {r_id:30s} {n:>9,}")
    print("  entity types:")
    for t, n in ents["type"].value_counts().items():
        print(f"    {t:20s} {n:>7,}")
    yn = int(out["year"].notna().sum())
    print(f"  year coverage: {yn:,}/{len(out):,} "
          f"({100*yn/len(out):.0f}%)  doi: empty on all (no per-food DOI in FDC)")


if __name__ == "__main__":
    harvest_fdc()
