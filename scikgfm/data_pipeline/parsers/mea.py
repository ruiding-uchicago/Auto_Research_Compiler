"""Membrane-Electrode-Assembly ML dataset (Ding et al., J. Mater. Chem. A 2021).

One row = one fabricated/operated MEA (PEMFC cathode) experiment curated from the
literature. Experiment-centric typed schema like perovskite.py: a MEA node links to
its catalyst composition, support, nanostructure, synthesis route, ionomer/loading,
membrane, hot-press conditions, operating conditions and bucketed fuel-cell
performance (ECSA, mass/specific activity, half-wave potential, max power density,
voltage along the polarization curve).

Source CSV (`Module I/database.csv`, the master 918-experiment / 124-named-column
table all four analysis modules derive from) is GBK-encoded (Chinese unit
annotations in some headers). Continuous columns are quartile-bucketed so tail
nodes are shared across experiments (KGE-useful); categorical columns become shared
CategoryValue tails.
"""
from __future__ import annotations

import os

import pandas as pd

from ..schema import COLUMNS

REPO = ("https://github.com/ruiding-uchicago/Applying-Machine-Learning-to-Boost-"
        "the-Development-of-High-performance-Membrane-Electrode-Assembly")
CSV = "source/Module I/database.csv"          # master table (relative to raw_dir)
ENCODING = "gbk"                               # latin-1 also decodes but mangles units

# Sentinel strings that mean "absent / not reported" -> skip as category tails.
_NULLISH = {"", "nan", "none", "noen", "noe", "not-mentioned", "not mentioned",
            "na", "n/a", "0", "/", "-", "--"}

# Categorical / component columns -> has_<rel> -> CategoryValue tail.
# (col_name, relation, tail_type, treat_zero_one_as_flag)
CATEGORICAL = [
    ("carbon substrate type", "has_support", "Support", False),
    ("special sturcture", "has_nanostructure", "Nanostructure", False),
    ("Reducing agent( chemical name in english)", "uses_reducing_agent",
        "ReducingAgent", False),
    ("Membrane", "has_membrane", "Membrane", False),
    ("Anodic catalyst type x wt% Pt/C", "has_anode_catalyst_Pt_wtpct",
        "AnodeCatalystWtPct", False),
    ("mircrowave(0/1)", "uses_microwave_synthesis", "MicrowaveFlag", True),
    ("GDE for 1", "uses_GDE_fabrication", "GDEFlag", True),
]

# Continuous columns -> has_<rel> -> quartile bucket tail.
# (col_name, relation, tail_type)
CONTINUOUS = [
    # --- catalyst composition / structure ---
    ("Pt at% in metal element", "has_Pt_atpct", "PtAtPct"),
    ("total metal mass ratio wt%", "has_metal_loading", "MetalLoading"),
    ("Particle diameter \uff08nm\uff09", "has_particle_diameter", "ParticleDiameter"),
    ("support BET surface area(m2/g)", "has_support_BET_area", "BETArea"),
    # --- synthesis ---
    ("Reduction Temperature", "reduced_at_temperature", "ReductionTemp"),
    ("Reduction Time/min", "reduced_for_time", "ReductionTime"),
    ("Annealing Temperature", "annealed_at_temperature", "AnnealTemp"),
    ("Annealing Time/h", "annealed_for_time", "AnnealTime"),
    ("pH", "synthesized_at_pH", "pH"),
    # --- half-cell electrochemistry ---
    ("ECSA m2/g", "has_ECSA", "ECSA"),
    ("Mass Activity mA mg-1", "has_mass_activity", "MassActivity"),
    ("Specific Activity mA cm-2", "has_specific_activity", "SpecificActivity"),
    ("Half wave potential \uff08V vsRHE\uff09", "has_half_wave_potential", "HalfWavePotential"),
    ("Onset Potential \uff08V vsRHE\uff09", "has_onset_potential", "OnsetPotential"),
    # --- MEA fabrication ---
    ("I/C Ratio(ionomer/catalyst)", "has_IC_ratio", "ICRatio"),
    ("Area cm2", "has_active_area", "ActiveArea"),
    ("Cathodic Loading Amount mgPt cm-2", "has_cathode_Pt_loading", "CathodePtLoading"),
    ("Anodic Platinum Loading Amount mgPt cm-2", "has_anode_Pt_loading",
        "AnodePtLoading"),
    ("membrane thickness", "has_membrane_thickness", "MembraneThickness"),
    ("Hot Press Temperature", "hot_pressed_at_temperature", "HotPressTemp"),
    ("Hot Press Time min", "hot_pressed_for_time", "HotPressTime"),
    ("Hot Press Pressure Mpa", "hot_pressed_at_pressure", "HotPressPressure"),
    # --- operating conditions ---
    ("Humidity %", "operated_at_humidity", "Humidity"),
    ("celltemp", "operated_at_cell_temperature", "CellTemp"),
    ("Back Pressure Mpa", "operated_at_back_pressure", "BackPressure"),
    ("Cathode gas oxygen ratio", "has_cathode_oxygen_ratio", "OxygenRatio"),
    # --- single-cell performance ---
    ("Maximum Power Density mW cm-2", "has_max_power_density", "MaxPowerDensity"),
    ("Open Circuit Voltage V", "has_open_circuit_voltage", "OCV"),
    ("Voltage 500mA cm0", "has_voltage_at_500mA", "VoltageAt500"),
    ("Voltage 1000mA cm0", "has_voltage_at_1000mA", "VoltageAt1000"),
    ("Voltage 1500mA cm0", "has_voltage_at_1500mA", "VoltageAt1500"),
    ("Voltage 2000mA cm0", "has_voltage_at_2000mA", "VoltageAt2000"),
]


def download(raw_dir, meta):
    """git clone --depth 1 the dataset repo into <raw_dir>/source."""
    dest = os.path.join(raw_dir, "source")
    if os.path.exists(os.path.join(raw_dir, CSV)):
        print(f"[skip] {CSV} exists")
        return
    import subprocess
    subprocess.run(["git", "clone", "--depth", "1", REPO, dest], check=True)


def _qbucket(series):
    s = pd.to_numeric(series, errors="coerce")
    q1, q2, q3 = s.quantile([.25, .5, .75]).values
    L = ["very-low", "low", "high", "very-high"]
    return s.map(lambda v: None if pd.isna(v) else
                 L[0] if v < q1 else L[1] if v < q2 else L[2] if v < q3 else L[3])


def parse(raw_dir, meta) -> pd.DataFrame:
    df = pd.read_csv(os.path.join(raw_dir, CSV), encoding=ENCODING)
    df = df.dropna(how="all").reset_index(drop=True)
    rows = []

    def emit(i, rel, val, ttype):
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return
        v = str(val).strip()
        if v.lower() in _NULLISH:
            return
        rows.append((f"mea:{i}", rel, f"{ttype}:{v}", f"MEA-{i}",
                     rel.replace("_", " "), v, "MEA", ttype, "mea", f"mea-db#{i}"))

    for col, rel, ttype, is_flag in CATEGORICAL:
        if col not in df.columns:
            continue
        for i, val in df[col].items():
            if is_flag:
                # binary flag: only emit the positive ("1") case as a present feature
                num = pd.to_numeric(val, errors="coerce")
                if pd.isna(num) or num <= 0:
                    continue
                emit(i, rel, "yes", ttype)
            else:
                emit(i, rel, val, ttype)

    for col, rel, ttype in CONTINUOUS:
        if col not in df.columns:
            continue
        for i, b in _qbucket(df[col]).items():
            emit(i, rel, b, ttype)

    return pd.DataFrame(rows, columns=COLUMNS)
