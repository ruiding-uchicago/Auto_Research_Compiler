"""CO2RR electrocatalysis ML dataset (Ding et al., Nano Research 2022).

DOI 10.1007/s12274-022-4763-y. Repo ruiding-uchicago/CO2RR_Machine-Learning;
the cleaned table lives on the `master` branch under 'Data Preprocessing/'.

One row = one CO2-reduction (mostly metal-N-C single-atom) catalyst experiment
curated from the literature. We map each row to a Catalyst node and emit:
  * categorical descriptors (metal, support, electrolyte, membrane, substrate,
    product) -> has_<col> / contains_<col> -> CategoryValue,
  * binary fabrication / cell flags (=1 only) -> is_<flag> -> CategoryValue,
  * the source publication DOI -> studied_in_DOI -> Publication,
  * continuous synthesis params + electrochemical targets (FE, partial current
    density, potential, overpotential, TOF, Tafel slope, ...) -> has_<col> ->
    quartile bucket, so value tails are shared across catalysts (KGE-useful).

The source CSV is GBK-encoded (°C / μm chars) with no reproducible download URL
on the default branch, so download() is a best-effort fetch of the master-branch
raw file; parse() reads whatever 'Data Preprocessing' CSV is present.
"""
from __future__ import annotations

import glob
import os

import pandas as pd

from ..io_utils import download as _dl
from ..schema import COLUMNS

# Raw single-file fallback (master branch, URL-encoded space).
RAW_URL = ("https://raw.githubusercontent.com/ruiding-uchicago/"
           "CO2RR_Machine-Learning/master/Data%20Preprocessing/unfilled%20database.csv")
CSV_NAME = "unfilled database.csv"
ENCODING = "gbk"  # Windows Chinese locale; UTF-8 fails on the degree/micro signs.

# Categorical columns -> (relation, CategoryValue tail-type). Multi-valued-looking
# supports still carry one literal label per row.
CATEGORICAL = [
    ("Main Transition Metal Type", "has_main_metal", "Metal"),
    ("Second Transition Metal Type", "has_second_metal", "Metal"),
    ("Carbon Material Type", "has_support", "Support"),
    ("Product", "has_product", "Product"),
    ("Electrolyte", "has_electrolyte", "Electrolyte"),
    ("Nafion Membrane", "has_membrane", "Membrane"),
    ("Electrode Substrate Type", "has_electrode_substrate", "ElectrodeSubstrate"),
]

# Binary 0/1 flag columns -> relation; emit the "yes" CategoryValue only when ==1.
FLAGS = [
    ("ZIF or MOF Derived", "is_ZIF_or_MOF_derived"),
    ("Hard or Soft Templated", "is_templated"),
    ("Graphene/Carbon Nanosheets or other 2D Structures", "is_2D_structured"),
    ("Polymer Derived", "is_polymer_derived"),
    ("Carbon Nanofiber/Nanotubes", "is_nanofiber_or_nanotube"),
    ("Carbon Black Derived", "is_carbon_black_derived"),
    ("Biomass or other Organic Derived", "is_biomass_derived"),
    ("Acid Wash", "is_acid_washed"),
    ("Flow Cell/H-type Cell", "uses_flow_cell"),
]

# Continuous columns -> (relation, bucket tail-type). Per-voltage FE / partial
# current-density series are summarised by the "...at Maximum FE" columns below.
CONTINUOUS = [
    ("Main Transition Metal Content (wt. %)", "has_metal_content", "MetalContent"),
    ("Nitrogen Cotent (wt. %)", "has_nitrogen_content", "NitrogenContent"),
    ("Metal-N Coordination Number (XAS)", "has_metal_N_coordination", "Coordination"),
    ("Raman ID/IG Ratio", "has_raman_IDIG_ratio", "RamanIDIG"),
    ("BET Surface Area (m2/g)", "has_BET_surface_area", "BETArea"),
    ("Pyrolysis Temperature (°C)", "has_pyrolysis_temperature", "PyrolysisTemp"),
    ("Pyrolysis Time (h)", "has_pyrolysis_time", "PyrolysisTime"),
    ("Rising Rate (°C min-1)", "has_heating_rate", "HeatingRate"),
    ("Electrolyte Concentration (M)", "has_electrolyte_concentration", "Concentration"),
    ("Catalyst Loading (mg cm-2)", "has_catalyst_loading", "CatalystLoading"),
    ("Electrolyte pH", "has_electrolyte_pH", "pH"),
    ("Maximum FE", "has_max_faradaic_efficiency", "FaradaicEfficiency"),
    ("Partial Current Density at Maximum FE (mA/cm2)", "has_partial_current_density", "CurrentDensity"),
    ("Potential for Maximum FE of Product (CO) (vs.RHE)", "has_potential_at_max_FE", "Potential"),
    ("Overpotential (V)", "has_overpotential", "Overpotential"),
    ("TOF Reported (h-1)", "has_turnover_frequency", "TOF"),
    ("Tafel Slope", "has_tafel_slope", "TafelSlope"),
]

# Values treated as "missing/not-applicable" for categorical tails.
_SKIP = {"", "nan", "none", "not mentioned", "n/a", "na", "/"}

# Per-column spelling/case canonicalisation (keyed by lowercased raw value) so
# equal entities share one tail node. Kept column-scoped on purpose: e.g. "co"
# means the CO product but "Co" is the cobalt metal — they must NOT merge.
_CANON = {
    "Product": {"co": "CO"},
    "Electrolyte": {"khco3": "KHCO3"},          # case typo for KHCO3
    "Carbon Material Type": {"graphne": "graphene"},
}


def download(raw_dir, meta):
    """Best-effort: grab the single raw CSV from the master branch."""
    os.makedirs(raw_dir, exist_ok=True)
    if not _find_csv(raw_dir):
        try:
            _dl(RAW_URL, os.path.join(raw_dir, CSV_NAME))
        except Exception:
            pass  # parse() will surface a clear error if nothing is present.


def _find_csv(raw_dir):
    # Prefer the named source file anywhere under raw_dir (e.g. cloned repo).
    for pat in (CSV_NAME, os.path.join("**", CSV_NAME)):
        hits = glob.glob(os.path.join(raw_dir, pat), recursive=True)
        if hits:
            return sorted(hits, key=len)[0]
    return None


def _qbucket(series):
    s = pd.to_numeric(series, errors="coerce")
    q1, q2, q3 = s.quantile([.25, .5, .75]).values
    labels = ["very-low", "low", "high", "very-high"]

    def lab(v):
        if pd.isna(v):
            return None
        return labels[0] if v < q1 else labels[1] if v < q2 else labels[2] if v < q3 else labels[3]
    return s.map(lab)


def _clean_cat(val, canon=None):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    v = str(val).strip()
    if v.lower() in _SKIP:
        return None
    return (canon or {}).get(v.lower(), v)


def parse(raw_dir, meta) -> pd.DataFrame:
    path = _find_csv(raw_dir)
    if not path:
        raise FileNotFoundError(
            f"CO2RR source '{CSV_NAME}' not found under {raw_dir}. "
            "Clone the master branch of ruiding-uchicago/CO2RR_Machine-Learning "
            "(folder 'Data Preprocessing'), or run download().")
    df = pd.read_csv(path, encoding=ENCODING).reset_index(drop=True)

    names = df["Sample Name"].astype(str) if "Sample Name" in df.columns else None
    dois = df["DOI"].astype(str) if "DOI" in df.columns else None
    rows = []

    def head_text(i):
        if names is not None:
            n = names.iloc[i].strip()
            if n and n.lower() != "nan":
                return n
        return f"catalyst-{i}"

    def emit(i, rel, tail_val, ttype):
        if tail_val is None or (isinstance(tail_val, float) and pd.isna(tail_val)):
            return
        v = str(tail_val).strip()
        if not v or v.lower() == "nan":
            return
        prov = f"co2rr#{i}"
        if dois is not None:
            d = dois.iloc[i].strip()
            if d and d.lower() != "nan":
                prov = f"{prov}|doi:{d}"
        rows.append((f"co2rr:{i}", rel, f"{ttype}:{v}", head_text(i),
                     rel.replace("_", " "), v, "Catalyst", ttype, "co2rr", prov))

    # Categorical descriptors.
    for col, rel, ttype in CATEGORICAL:
        if col not in df.columns:
            continue
        canon = _CANON.get(col)
        for i, raw in df[col].items():
            emit(i, rel, _clean_cat(raw, canon), ttype)

    # Binary fabrication / cell flags (only when set).
    for col, rel in FLAGS:
        if col not in df.columns:
            continue
        on = pd.to_numeric(df[col], errors="coerce").fillna(0) > 0
        for i in df.index[on]:
            emit(i, rel, "yes", "Flag")

    # Source publication as a shared node.
    if dois is not None:
        for i, d in dois.items():
            dd = d.strip()
            if dd and dd.lower() != "nan":
                emit(i, "studied_in_DOI", dd, "Publication")

    # Continuous params + targets -> quartile buckets.
    for col, rel, ttype in CONTINUOUS:
        if col not in df.columns:
            continue
        for i, b in _qbucket(df[col]).items():
            emit(i, rel, b, ttype)

    return pd.DataFrame(rows, columns=COLUMNS)
