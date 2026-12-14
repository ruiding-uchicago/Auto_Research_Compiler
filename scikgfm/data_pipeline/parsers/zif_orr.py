"""ZIF-derived ORR electrocatalyst ML dataset (Ding et al., ACS Catal. 2021).

First-author dataset behind 10.1021/acscatal.1c01473. The repo curates 225
ZIF/MOF-derived non-precious-metal oxygen-reduction-reaction electrocatalysts,
each described by composition (metal / N / O / S content, N-species speciation),
texture (BET, micro/meso-pore ratios, Raman ID/IG), synthesis route (precursor
ratios, ZIF prep + pyrolysis temperature/time, route flags, acid wash) and ORR
performance (onset / half-wave potential, limiting current).

One row = one catalyst -> head ``zif_orr:{i}`` typed ``Catalyst``.

Two CSVs (identical 225-row order):
  * ``Data_Preprocessing/database_filled.csv``   (41 cols, imputed, model-ready)
  * ``Data_Preprocessing/database_unfilled.csv`` (61 cols, raw; adds Sample Name,
    Year, Onset Potential, Limiting current, extra metals, durability, ...)
We read both and join by positional index: the filled table supplies the clean
numeric features, the unfilled table supplies catalyst names + a few raw-only
fields. Files are latin-1 (degree sign mangled as "¡æ", some Chinese headers).

Categorical columns (synthesis-route flags, publication year, rotating speed)
-> ``uses_<route>`` / ``has_<col>`` -> CategoryValue tail (shared across rows).
Continuous columns -> ``has_<col>`` -> quartile bucket (very-low/low/high/
very-high) so tail nodes are shared and the KG is KGE-useful.
"""
from __future__ import annotations

import os

import pandas as pd

from ..io_utils import git_clone
from ..schema import COLUMNS

REPO_URL = "https://github.com/ruiding-uchicago/ZIF-ORR-machine-learning"


def download(raw_dir, meta):
    """Clone the public source repository into <raw_dir>/source."""
    git_clone(REPO_URL, os.path.join(raw_dir, "source"))


SUBDIR = "source/Data_Preprocessing"
FILLED = "database_filled.csv"
UNFILLED = "database_unfilled.csv"

# --- continuous features (quartile-bucketed). (column, relation, tail_type). ---
# Columns present in the model-ready filled table.
CONT_FILLED = [
    ("Zn Content (wt. %)", "has_Zn_content", "ZnContent"),
    ("Co Cotent (wt. %)", "has_Co_content", "CoContent"),
    ("Fe Cotent (wt. %)", "has_Fe_content", "FeContent"),
    ("N Content (at. %)", "has_N_content", "NContent"),
    ("O Content (at. %)", "has_O_content", "OContent"),
    ("S Content (at. %)", "has_S_content", "SContent"),
    ("Pyridinic Ratio", "has_pyridinic_ratio", "PyridinicRatio"),
    ("Pyrrolic Ratio", "has_pyrrolic_ratio", "PyrrolicRatio"),
    ("Graphitic Ratio", "has_graphitic_ratio", "GraphiticRatio"),
    ("Oxidized Ratio", "has_oxidized_ratio", "OxidizedRatio"),
    ("Content of Pyridinic Species (at. %)", "has_pyridinic_content", "PyridinicContent"),
    ("Content of Pyrrolic Species (at. %)", "has_pyrrolic_content", "PyrrolicContent"),
    ("Content of Graphitic Species (at. %)", "has_graphitic_content", "GraphiticContent"),
    ("Content of Oxidized Species (at. %)", "has_oxidized_content", "OxidizedContent"),
    ("Raman ID/IG Ratio", "has_raman_id_ig_ratio", "RamanIdIg"),
    ("BET Surface Area (m2 g-1)", "has_BET_surface_area", "BET"),
    ("Micropore Ratio", "has_micropore_ratio", "MicroporeRatio"),
    ("Mesopore Ratio", "has_mesopore_ratio", "MesoporeRatio"),
    ("Catalyst Loading on RDE/RRDE(mg cm-2)", "has_catalyst_loading", "CatalystLoading"),
    ("Fe Precursor Ratio", "has_Fe_precursor_ratio", "FePrecursorRatio"),
    ("Zn Precursor Ratio", "has_Zn_precursor_ratio", "ZnPrecursorRatio"),
    ("2-Methylimidazole Precursor Ratio", "has_2mim_precursor_ratio", "MimPrecursorRatio"),
    ("Additive (Other) Precursor Ratio", "has_additive_precursor_ratio", "AdditivePrecursorRatio"),
    ("ZIF Preparation Temperature (\xa1\xe6)", "has_ZIF_prep_temperature", "ZifPrepTemp"),
    ("ZIF Preparation Time (h)", "has_ZIF_prep_time", "ZifPrepTime"),
    ("Pyrolysis Temperature (\xa1\xe6)", "has_pyrolysis_temperature", "PyrolysisTemp"),
    ("Pyrolysis Time (h)", "has_pyrolysis_time", "PyrolysisTime"),
    ("Temperature Rising Rate (\xa1\xe6 min-1)", "has_temperature_rising_rate", "RisingRate"),
    ("Half Wave Potential in Acid Condition (vs. RHE)", "has_half_wave_potential", "HalfWavePotential"),
]
# Continuous features that only exist in the raw (unfilled) table.
CONT_UNFILLED = [
    ("Onset Potential in Acid Condition (vs. RHE)", "has_onset_potential", "OnsetPotential"),
    ("Limiting current", "has_limiting_current", "LimitingCurrent"),
    ("diameter/nm", "has_particle_diameter", "ParticleDiameter"),
    ("Durability in O2 mV/10000Cycle", "has_durability", "Durability"),
]

# --- categorical route flags (0/1): emit a CategoryValue only when present. ---
ROUTE_FLAGS = [
    ("One-Pot Method", "uses_one_pot_method", "SynthesisRoute", "one-pot"),
    ("Post-Adsorb Method", "uses_post_adsorb_method", "SynthesisRoute", "post-adsorb"),
    ("Carbon-Derivative Adsorb Method", "uses_carbon_derivative_adsorb_method", "SynthesisRoute", "carbon-derivative-adsorb"),
    ("Seconde Pyrolysis", "uses_second_pyrolysis", "SynthesisRoute", "second-pyrolysis"),
    ("Acid Wash", "uses_acid_wash", "SynthesisRoute", "acid-wash"),
]


def _read(raw_dir, fname):
    return pd.read_csv(os.path.join(raw_dir, SUBDIR, fname), encoding="latin-1")


def _qbucket(series):
    s = pd.to_numeric(series, errors="coerce")
    q1, q2, q3 = s.quantile([.25, .5, .75]).values
    labels = ["very-low", "low", "high", "very-high"]

    def lab(v):
        if pd.isna(v):
            return None
        return labels[0] if v < q1 else labels[1] if v < q2 else labels[2] if v < q3 else labels[3]
    return s.map(lab)


def parse(raw_dir, meta) -> pd.DataFrame:
    filled = _read(raw_dir, FILLED).reset_index(drop=True)
    try:
        unfilled = _read(raw_dir, UNFILLED).reset_index(drop=True)
    except (OSError, ValueError):
        unfilled = None
    # join by positional index (both files are the same 225-row table)
    if unfilled is not None and len(unfilled) == len(filled):
        names = unfilled.get("Sample Name")
    else:
        unfilled, names = None, None

    rows = []

    def name_of(i):
        if names is not None and pd.notna(names.iloc[i]):
            n = str(names.iloc[i]).strip()
            if n and n.lower() != "nan":
                return n
        return f"catalyst-{i}"

    def emit(i, rel, tval, ttype):
        if tval is None or (isinstance(tval, float) and pd.isna(tval)):
            return
        v = str(tval).strip()
        if not v or v.lower() == "nan":
            return
        rows.append((f"zif_orr:{i}", rel, f"{ttype}:{v}", name_of(i),
                     rel.replace("_", " "), v, "Catalyst", ttype,
                     "zif_orr", f"acscatal-1c01473#{i}"))

    # continuous -> quartile buckets (filled table)
    for col, rel, ttype in CONT_FILLED:
        if col not in filled.columns:
            continue
        for i, b in _qbucket(filled[col]).items():
            emit(i, rel, b, ttype)

    # continuous -> quartile buckets (raw-only columns)
    if unfilled is not None:
        for col, rel, ttype in CONT_UNFILLED:
            if col not in unfilled.columns:
                continue
            for i, b in _qbucket(unfilled[col]).items():
                emit(i, rel, b, ttype)

    # categorical: synthesis-route flags (emit only when flag == 1)
    for col, rel, ttype, label in ROUTE_FLAGS:
        if col not in filled.columns:
            continue
        flag = pd.to_numeric(filled[col], errors="coerce").fillna(0)
        for i in filled.index[flag > 0]:
            emit(i, rel, label, ttype)

    # categorical: rotating speed (few discrete values -> CategoryValue)
    if "Rotating Speed (rpm)" in filled.columns:
        rpm = pd.to_numeric(filled["Rotating Speed (rpm)"], errors="coerce")
        for i, v in rpm.items():
            if pd.notna(v):
                emit(i, "measured_at_rotating_speed", f"{int(round(v))}rpm", "RotatingSpeed")

    # categorical: publication year (clean integer field in the raw table)
    if unfilled is not None and "Year" in unfilled.columns:
        yr = pd.to_numeric(unfilled["Year"], errors="coerce")
        for i, v in yr.items():
            if pd.notna(v):
                emit(i, "reported_in_year", str(int(v)), "Year")

    return pd.DataFrame(rows, columns=COLUMNS)
