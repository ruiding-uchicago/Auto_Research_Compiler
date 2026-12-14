"""Phase 0.5 provenance harvest — thermoelectric KG.

Source: inf_tedb.csv (Sierepeklis & Cole, Sci Data 2022) — every row carries a
DOI and Publication_Year (100% coverage).  The parser uses material-aggregated
triples: many raw rows can map to the same (head_id, relation_id, tail_id) triple
via bucket quantisation.  We attach the *first-reported* year (minimum
Publication_Year) for each triple together with the DOI of that earliest row,
following the same strategy used by harvest_battery in harvest_provenance.py.

Run:
    python -m data_pipeline.harvest_thermoelectric
"""
from __future__ import annotations

import os

import pandas as pd

from data_pipeline.harvest_provenance import PROC, RAW, _rewrite

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_RAW_CSV = os.path.join(RAW, "thermoelectric", "TE_databases", "CSV", "inf_tedb.csv")
_KG_NAME = "thermoelectric"

# Property columns as defined in thermoelectric.py
_PROPS = {
    "ZT": "has_ZT",
    "PF": "has_power_factor",
    "S^2": "has_seebeck_squared",
    "s": "has_electrical_conductivity",
    "k": "has_thermal_conductivity",
}


# ---------------------------------------------------------------------------
# Helpers — replicated EXACTLY from thermoelectric.py so bucket keys match
# ---------------------------------------------------------------------------

def _buckets(col: pd.Series) -> pd.Series:
    s = pd.to_numeric(col, errors="coerce")
    q1, q2, q3 = s.quantile([.25, .5, .75]).values
    labels = ["very-low", "low", "high", "very-high"]

    def lab(v):
        if pd.isna(v):
            return None
        return labels[0] if v < q1 else labels[1] if v < q2 else labels[2] if v < q3 else labels[3]

    return s.map(lab)


def _temp(v):
    if pd.isna(v):
        return None
    return "low-T(<400K)" if v < 400 else "mid-T(400-700K)" if v < 700 else "high-T(>700K)"


# ---------------------------------------------------------------------------
# Main harvester
# ---------------------------------------------------------------------------

def harvest_thermoelectric():
    """Attach year and doi columns to data/processed/thermoelectric/triples.parquet.

    Strategy (matching harvest_battery):
      - For each unique triple (head_id, relation_id, tail_id) find the raw row(s)
        in inf_tedb.csv that produced it, pick the one with the minimum
        Publication_Year, and record that year and its DOI.
      - All 27 510 triples are expected to receive non-empty year + doi (100 %
        coverage, since inf_tedb.csv has no nulls in those columns).
    """
    df = pd.read_parquet(os.path.join(PROC, _KG_NAME, "triples.parquet"))
    n0 = len(df)

    # Load raw CSV exactly as the parser does
    csv = pd.read_csv(_RAW_CSV)
    csv = csv[csv["Name"].notna()].reset_index(drop=True)

    rec: dict[tuple, tuple[str, str]] = {}  # key -> (year_str, doi_str)

    def _update(key, yr_raw, doi_raw):
        """Keep the entry with the minimum year for key."""
        y = str(int(yr_raw)) if pd.notna(yr_raw) else ""
        d = str(doi_raw).strip() if pd.notna(doi_raw) and str(doi_raw).strip().lower() != "nan" else ""
        cur = rec.get(key)
        if cur is None or (y and (not cur[0] or y < cur[0])):
            rec[key] = (y, d)

    # --- property columns ---
    for col, rel in _PROPS.items():
        if col not in csv.columns:
            continue
        ttype = rel.replace("has_", "") + "_class"
        buckets = _buckets(csv[col])
        for name, b, yr, doi in zip(csv["Name"], buckets,
                                    csv["Publication_Year"], csv["DOI"]):
            if b is None:
                continue
            key = (f"mat:{str(name).lower()}", rel, f"{ttype}:{b}")
            _update(key, yr, doi)

    # --- temperature column ---
    temp_vals = pd.to_numeric(csv["Temperature_Value"], errors="coerce")
    for name, tv, yr, doi in zip(csv["Name"], temp_vals,
                                 csv["Publication_Year"], csv["DOI"]):
        b = _temp(tv)
        if b is None:
            continue
        key = (f"mat:{str(name).lower()}", "measured_at_temperature", f"TemperatureRange:{b}")
        _update(key, yr, doi)

    # --- attach columns ---
    keys = list(zip(df["head_id"], df["relation_id"], df["tail_id"]))
    df["year"] = [rec.get(k, ("", ""))[0] for k in keys]
    df["doi"]  = [rec.get(k, ("", ""))[1] for k in keys]

    # --- sanity ---
    assert len(df) == n0, f"row count changed {n0} -> {len(df)}"

    yr_pct  = 100 * df["year"].astype(str).str.len().gt(0).sum() / n0
    doi_pct = 100 * df["doi"].astype(str).str.len().gt(0).sum() / n0
    year_vals = pd.to_numeric(df["year"], errors="coerce").dropna().astype(int)
    span = f"{year_vals.min()}–{year_vals.max()}" if len(year_vals) else "N/A"

    _rewrite(_KG_NAME, df)
    print(f"  year span: {span}")
    print(f"  year%={yr_pct:.1f}  doi%={doi_pct:.1f}  n={n0}")


if __name__ == "__main__":
    harvest_thermoelectric()
