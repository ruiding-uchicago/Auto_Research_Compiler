"""Phase 0 -- NREL Annual Technology Baseline (ATB) Electricity KG harvest.

Source
------
Dataset   : NREL Annual Technology Baseline (ATB) Electricity 2023
URL       : https://data.openei.org/submissions/6006
DOI       : 10.25984/2377191
S3 path   : s3://oedi-data-lake/ATB/electricity/csv/2023/ATBe.csv
License   : CC-BY-4.0 (verified: https://data.openei.org/submissions/6006;
            OEDI submissions carry Creative Commons Attribution 4.0 license)
Retrieved : 2026-07-22
Scale     : 500,544 rows; 20 technologies; 2023 ATB edition projecting 2021-2050
File size : ~88 MB (CSV)

What the triples encode
-----------------------
The ATB is NREL's annual techno-economic dataset providing CAPEX, LCOE, and O&M
cost projections for electricity-generating and storage technologies under three
scenarios (Advanced, Moderate, Conservative) for each projected year 2021-2050.

The KG models each (technology, resource_class) pair as a Technology node with:
  - tech:X --has_capex_bin-->      bin:capex_<lo>_<hi>_usd_kw
  - tech:X --has_lcoe_bin-->       bin:lcoe_<lo>_<hi>_usd_mwh
  - tech:X --has_fixed_om_bin-->   bin:fixed_om_<lo>_<hi>_usd_kw_yr
  - tech:X --has_variable_om_bin-->bin:variable_om_<lo>_<hi>_usd_mwh
  - tech:X --in_scenario-->        class:scenario/<slug>
  - tech:X --in_year-->            class:year/<yyyy>
  - tech:X --has_resource_class--> class:resource_class/<slug>

Binning
-------
QUARTILE bins (4 bins per metric) computed globally across all filtered rows per
metric. Bin edges are the per-metric 0/25/50/75/100 percentiles over the full
filtered distribution. Bin IDs record the exact numeric edges and unit string.

Technology entities
-------------------
Entity ID format: tech:<technology_slug>[_<techdetail_slug>]
  - Non-empty techdetail (e.g. "Class5", "NPD1"): tech:utilitypv_class5
  - Empty techdetail (Coal_FE, NaturalGas_FE, retrofits): tech:coal_fe

Filtering
---------
Rows included: crpyears=30 (standard 30-year capital recovery period),
  scenario in {Advanced, Moderate, Conservative} (drop '*' aggregate),
  core_metric_parameter in {CAPEX, LCOE, Fixed O&M, Variable O&M},
  techdetail != '*' (drop aggregate/representative class).
Coal_Retrofits and NaturalGas_Retrofits have no CAPEX or LCOE, so they
appear only in Fixed O&M and Variable O&M triples.

Measurement reification
-----------------------
NOT reified: the combination of scenario/year context comes from separate
in_scenario and in_year triples sharing the same technology entity. The
individual metric-bin triple carries core_metric_key as provenance (unique per
row), which encodes the full {tech, techdetail, metric, scenario, year, crp}
context. This follows the flat schema specified for this KG.

Provenance
----------
Metric-bin triples: provenance = core_metric_key (unique row identifier, e.g.
  "M30CAPEXUPVV5A25" = CRP30 CAPEX UtilityPV Class5 Advanced 2025).
Categorical triples: provenance = "nrel_atb#<tech_slug>" (deduped).

Additive contract: writes only under data/{raw,processed}/nrel_atb/.

Run (from repo root):
    python -m data_pipeline.harvest_nrel_atb
"""
from __future__ import annotations

import os
import re

import pandas as pd

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW_DIR = os.path.join(DATA_ROOT, "raw", "nrel_atb")
PROC_DIR = os.path.join(DATA_ROOT, "processed", "nrel_atb")

RAW_CSV = os.path.join(RAW_DIR, "ATBe_2023.csv")
S3_URL = "https://oedi-data-lake.s3.amazonaws.com/ATB/electricity/csv/2023/ATBe.csv"

SOURCE_DOMAIN = "nrel_atb"
ATB_YEAR = 2023
DOI = "10.25984/2377191"

# Metrics to include and their properties
METRICS = {
    "CAPEX":        {"relation": "has_capex_bin",       "metric_slug": "capex",       "unit_id": "usd_kw",     "unit_disp": "$/kW"},
    "LCOE":         {"relation": "has_lcoe_bin",         "metric_slug": "lcoe",        "unit_id": "usd_mwh",    "unit_disp": "$/MWh"},
    "Fixed O&M":    {"relation": "has_fixed_om_bin",     "metric_slug": "fixed_om",    "unit_id": "usd_kw_yr",  "unit_disp": "$/kW-yr"},
    "Variable O&M": {"relation": "has_variable_om_bin",  "metric_slug": "variable_om", "unit_id": "usd_mwh",    "unit_disp": "$/MWh"},
}

SCENARIOS = {"Advanced", "Moderate", "Conservative"}
CRP_YEAR = 30  # 30-year capital recovery period (ATB standard for most comparisons)

_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-]+")


def _slug(s: str) -> str:
    """Deterministic, lowercase, url-safe slug."""
    s = _WS.sub("_", str(s).strip().lower())
    s = _IDBAD.sub("_", s)
    return re.sub(r"_+", "_", s).strip("_")


def _fmt(x: float) -> str:
    """Format float for use in bin IDs — up to 6 sig figs, no trailing zeros."""
    return f"{x:.6g}"


def _quartile_bins(values: pd.Series) -> list[float]:
    """Return 5-element list [min, Q1, Q2, Q3, max] over non-null values."""
    v = values.dropna().astype(float)
    edges = [v.quantile(q) for q in [0.0, 0.25, 0.50, 0.75, 1.0]]
    # Deduplicate while preserving order (handles degenerate distributions)
    seen: list[float] = []
    for e in edges:
        if not seen or abs(e - seen[-1]) > 1e-12:
            seen.append(e)
    return seen


def _bin_label(val: float, edges: list[float], unit_id: str, unit_disp: str,
                metric_slug: str) -> tuple[str, str]:
    """Return (bin_id, bin_text) for val given precomputed edges."""
    lo, hi = edges[0], edges[-1]
    for i in range(len(edges) - 1):
        if val <= edges[i + 1] + 1e-12:
            lo, hi = edges[i], edges[i + 1]
            break
    bid = f"bin:{metric_slug}_{_fmt(lo)}_{_fmt(hi)}_{unit_id}"
    btxt = f"{_fmt(lo)}-{_fmt(hi)} {unit_disp}"
    return bid, btxt


# ---------------------------------------------------------------------------
# Download helper
# ---------------------------------------------------------------------------

def _ensure_raw() -> None:
    os.makedirs(RAW_DIR, exist_ok=True)
    if os.path.exists(RAW_CSV):
        return
    import urllib.request
    import shutil
    print(f"  Downloading ATB CSV from {S3_URL} ...")
    tmp = RAW_CSV + ".part"
    with urllib.request.urlopen(S3_URL, timeout=900) as r, open(tmp, "wb") as fh:
        shutil.copyfileobj(r, fh)
    os.replace(tmp, RAW_CSV)
    print(f"  Saved to {RAW_CSV}  ({os.path.getsize(RAW_CSV) / 1e6:.1f} MB)")


# ---------------------------------------------------------------------------
# Main harvester
# ---------------------------------------------------------------------------

def harvest_nrel_atb() -> pd.DataFrame:
    _ensure_raw()

    print(f"[nrel_atb] Loading {RAW_CSV} ...")
    raw = pd.read_csv(RAW_CSV, index_col=0, low_memory=False)
    print(f"[nrel_atb] Raw shape: {raw.shape}")

    # ------------------------------------------------------------------
    # Filter
    # ------------------------------------------------------------------
    filt = raw[
        (raw["crpyears"].astype(str) == str(CRP_YEAR)) &
        (raw["scenario"].isin(SCENARIOS)) &
        (raw["core_metric_parameter"].isin(METRICS)) &
        (raw["techdetail"].fillna("").astype(str) != "*")
    ].copy()
    filt["techdetail"] = filt["techdetail"].fillna("").astype(str).str.strip()
    filt["value"] = pd.to_numeric(filt["value"], errors="coerce")
    print(f"[nrel_atb] After filter: {len(filt):,} rows")

    # ------------------------------------------------------------------
    # Global quartile bin edges per metric
    # ------------------------------------------------------------------
    bin_edges: dict[str, list[float]] = {}
    for m, props in METRICS.items():
        sub = filt[filt["core_metric_parameter"] == m]["value"].dropna()
        if len(sub) < 4:
            print(f"  [warn] {m}: only {len(sub)} values, skipping bins")
            continue
        bin_edges[m] = _quartile_bins(sub)
        e = bin_edges[m]
        print(f"  {m}: {len(sub):,} values, "
              f"bin edges = [{', '.join(_fmt(v) for v in e)}] {props['unit_disp']}")

    # ------------------------------------------------------------------
    # Build entity registry
    # ------------------------------------------------------------------
    ent_text: dict[str, str] = {}
    ent_type: dict[str, str] = {}

    def node(eid: str, text: str, etype: str) -> str:
        if eid not in ent_text:
            ent_text[eid] = text
            ent_type[eid] = etype
        return eid

    # Pre-register technology entities
    for _, row in filt[["technology", "techdetail"]].drop_duplicates().iterrows():
        tech = str(row["technology"])
        det = str(row["techdetail"])
        if det:
            eid = f"tech:{_slug(tech)}_{_slug(det)}"
            txt = f"{tech} ({det})"
        else:
            eid = f"tech:{_slug(tech)}"
            txt = tech
        node(eid, txt, "Technology")

    # ------------------------------------------------------------------
    # Build rows
    # ------------------------------------------------------------------
    rows: list[dict] = []

    def add(h: str, rel_id: str, rel_txt: str, t: str,
            ht: str, tt: str, prov: str) -> None:
        rows.append({
            "head_id":       h,
            "relation_id":   rel_id,
            "tail_id":       t,
            "head_text":     ent_text[h],
            "relation_text": rel_txt,
            "tail_text":     ent_text[t],
            "head_type":     ht,
            "tail_type":     tt,
            "source_domain": SOURCE_DOMAIN,
            "provenance":    prov,
            "year":          ATB_YEAR,
            "doi":           DOI,
        })

    # Track which categorical triples we've already emitted (deduplicate)
    seen_cat: set[tuple] = set()

    def add_cat(h: str, rel_id: str, rel_txt: str, t: str,
                ht: str, tt: str) -> None:
        key = (h, rel_id, t)
        if key in seen_cat:
            return
        seen_cat.add(key)
        prov = f"nrel_atb#{h.split(':', 1)[1]}"
        add(h, rel_id, rel_txt, t, ht, tt, prov)

    print("[nrel_atb] Building triples ...")
    n_metric = 0
    n_skip = 0

    for _, row in filt.iterrows():
        tech = str(row["technology"])
        det = str(row["techdetail"])
        metric = str(row["core_metric_parameter"])
        scenario = str(row["scenario"])
        proj_year = int(row["core_metric_variable"])
        val = row["value"]
        prov = str(row["core_metric_key"])

        # Build tech entity id
        if det:
            hid = f"tech:{_slug(tech)}_{_slug(det)}"
        else:
            hid = f"tech:{_slug(tech)}"

        # --- Categorical triples (deduplicated) ---
        # in_scenario
        sc_id = f"class:scenario/{_slug(scenario)}"
        node(sc_id, scenario, "Class")
        add_cat(hid, "in_scenario", "in scenario", sc_id, "Technology", "Class")

        # in_year
        yr_id = f"class:year/{proj_year}"
        node(yr_id, str(proj_year), "Class")
        add_cat(hid, "in_year", "in year", yr_id, "Technology", "Class")

        # has_resource_class (only for non-empty techdetail)
        if det:
            rc_id = f"class:resource_class/{_slug(det)}"
            node(rc_id, det, "Class")
            add_cat(hid, "has_resource_class", "has resource class", rc_id, "Technology", "Class")

        # --- Metric-bin triple ---
        if pd.isna(val) or metric not in bin_edges:
            n_skip += 1
            continue

        props = METRICS[metric]
        edges = bin_edges[metric]
        bid, btxt = _bin_label(float(val), edges, props["unit_id"], props["unit_disp"], props["metric_slug"])
        node(bid, btxt, "Bin")

        add(hid, props["relation"], props["relation"].replace("_", " "),
            bid, "Technology", "Bin", prov)
        n_metric += 1

    print(f"[nrel_atb] Metric-bin triples: {n_metric:,}  |  Skipped (null/no-edge): {n_skip}")
    print(f"[nrel_atb] Categorical triples: {len(seen_cat):,}")

    # ------------------------------------------------------------------
    # Assemble DataFrame
    # ------------------------------------------------------------------
    COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
            "tail_text", "head_type", "tail_type", "source_domain", "provenance",
            "year", "doi"]
    triples = pd.DataFrame(rows, columns=COLS)
    triples["year"] = triples["year"].astype("Int64")

    # Drop any fully-identical rows (shouldn't exist given unique provenance per metric row)
    before = len(triples)
    triples = triples.drop_duplicates().reset_index(drop=True)
    if before != len(triples):
        print(f"[nrel_atb] Dropped {before - len(triples)} fully-identical duplicate rows")

    # Remove self-loops (head == tail, shouldn't occur here)
    triples = triples[triples["head_id"] != triples["tail_id"]].reset_index(drop=True)

    # Cap at 2M if needed
    CAP = 2_000_000
    if len(triples) > CAP:
        print(f"[nrel_atb] CAPPING {len(triples):,} → {CAP:,} triples (deterministic seed=42)")
        triples = triples.sample(CAP, random_state=42).reset_index(drop=True)

    # ------------------------------------------------------------------
    # Build side files
    # ------------------------------------------------------------------
    used_ents = sorted(set(triples["head_id"]) | set(triples["tail_id"]))
    ents = pd.DataFrame(
        [(e, ent_text[e], ent_type[e]) for e in used_ents],
        columns=["id", "text", "type"]
    )

    used_rels = sorted(triples["relation_id"].unique())
    rel_text = {
        "has_capex_bin":       "has capex bin",
        "has_lcoe_bin":        "has lcoe bin",
        "has_fixed_om_bin":    "has fixed om bin",
        "has_variable_om_bin": "has variable om bin",
        "in_scenario":         "in scenario",
        "in_year":             "in year",
        "has_resource_class":  "has resource class",
    }
    rels = pd.DataFrame(
        [(r, rel_text.get(r, r.replace("_", " "))) for r in used_rels],
        columns=["relation_id", "relation_text"]
    )

    # ------------------------------------------------------------------
    # Write outputs
    # ------------------------------------------------------------------
    os.makedirs(PROC_DIR, exist_ok=True)
    triples.to_parquet(os.path.join(PROC_DIR, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC_DIR, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC_DIR, "relations.tsv"), sep="\t", index=False)

    print(f"\n[nrel_atb] Written to {PROC_DIR}")
    print(f"  triples:   {len(triples):,}")
    print(f"  entities:  {len(ents):,}")
    print(f"  relations: {len(rels)}")
    print("  Relations:")
    for _, rr in triples["relation_id"].value_counts().items():
        pass
    for rel, cnt in triples["relation_id"].value_counts().items():
        print(f"    {rel:28s} {cnt:>8,}")
    print("  Entity types:")
    for tp, cnt in ents["type"].value_counts().items():
        print(f"    {tp:16s} {cnt:>6,}")
    dup_hrt = int(triples.duplicated(subset=["head_id", "relation_id", "tail_id"]).sum())
    print(f"  Duplicate (h,r,t) with different provenance: {dup_hrt:,} (fine if intentional)")
    return triples


if __name__ == "__main__":
    harvest_nrel_atb()
