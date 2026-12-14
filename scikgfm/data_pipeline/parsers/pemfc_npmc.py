"""PEMFC non-precious-metal electrocatalyst ML dataset (Ding et al., Angew. 2020).

First-author dataset behind 10.1002/ange.202006928. `database.csv` is a wide
ML feature/performance table: one row = one M-N-C catalyst / membrane-electrode
assembly (MEA) tested in a PEM fuel cell. 140 rows x 176 cols spanning
elemental composition, N-species speciation, ~77 synthesis precursors, pyrolysis
conditions, BET/pore texture, RDE half-cell metrics, MEA build parameters, and
single-cell polarization performance.

Device-centric typed schema (mirrors perovskite.py):
  Catalyst -[contains_precursor]-> Precursor          (shared categorical tails)
  Catalyst -[uses_membrane]->      Membrane           (normalized categorical)
  Catalyst -[has_paper_type]->     PaperClass
  Catalyst -[from_year]->          Year
  Catalyst -[exceeds_700mW]->      PowerClass         (yes/no flag)
  Catalyst -[has_<feature>]->      quartile bucket     (continuous -> SHARED bucket)

Continuous columns become very-low/low/high/very-high quartile buckets so tail
nodes are shared across catalysts (KGE-useful), exactly as in thermoelectric.py
/ battery.py. Sparse precursor columns (a non-zero mg dosage means "this reagent
was used") become categorical contains_precursor edges to shared reagent tails.
"""
from __future__ import annotations

import os
import re

import pandas as pd

from ..schema import COLUMNS

# git clone the first-author repo (raw database.csv lives at the repo root).
REPO = ("https://github.com/ruiding-uchicago/Designing-AI-aided-analysis-and-"
        "prediction-models-for-nonprecious-metal-electrocatalyst-based-proton")
CSV = "source/database.csv"

# --- continuous feature/performance columns -> (relation, tail_type) ----------
# Composition: Fe/N/O are well-spread quartile features. Pt/Zn/Mn/Cu/Co/S are
# strongly zero-inflated (these are NON-precious-metal catalysts, so most rows
# have 0% Pt etc.) -> a presence flag carries the real signal; see DOPANTS below.
COMPOSITION = {
    "Fe Cotent wt/%(ICP for metal)": ("has_Fe_content", "FeContent"),
    "N Content at/%": ("has_N_content", "NContent"),
    "O Content at/%": ("has_O_content", "OContent"),
    "Pyridinic N+metal N Content ratio at/%": ("has_pyridinic_N_ratio", "PyridinicNRatio"),
    "Pyrrolic N Content ratio at/%": ("has_pyrrolic_N_ratio", "PyrrolicNRatio"),
    "Graphitic N Content ratio at/%": ("has_graphitic_N_ratio", "GraphiticNRatio"),
    "Oxidized N Content ratio at/%": ("has_oxidized_N_ratio", "OxidizedNRatio"),
}
# Zero-inflated metal contents -> binary "contains dopant" edges (shared tail =
# the element symbol) instead of a degenerate single-bucket continuous edge.
DOPANTS = {
    "Pt Content wt/%": "Pt",
    "Zn Content wt/%": "Zn",
    "Mn Cotent wt/%": "Mn",
    "Cu Cotent wt/%": "Cu",
    "Co Cotent wt/%": "Co",
    "S Content at/%": "S",
}
# Synthesis / pyrolysis conditions and pore texture.
SYNTHESIS = {
    "First Pyrolysis Temperature in inert atomosphere/\xa1\xe6": ("has_pyrolysis_temp_inert", "PyrolysisTempInert"),
    "First Pyrolysis Temperature in amonia /\xa1\xe6": ("has_pyrolysis_temp_ammonia", "PyrolysisTempAmmonia"),
    "Second Pyrolysis temperature inert/\xa1\xe6": ("has_second_pyrolysis_temp", "SecondPyrolysisTemp"),
    "Rising Rate \xa1\xe6/min": ("has_heating_rate", "HeatingRate"),
    "Acid concentration (M)": ("has_acid_concentration", "AcidConcentration"),
    "Raman ID/IG ratio ": ("has_Raman_IDIG_ratio", "RamanIDIG"),
    "BET Surface Area cm2/g": ("has_BET_surface_area", "BETArea"),
    "Micropore ratio": ("has_micropore_ratio", "MicroporeRatio"),
    "Mesopore ratio": ("has_mesopore_ratio", "MesoporeRatio"),
}
# MEA build parameters (continuous).
MEA = {
    "Cathodic Loading Amount mg cm-2": ("has_cathode_loading", "CathodeLoading"),
    "Anodic Platinum Loading Amount mgPt cm-2": ("has_anode_Pt_loading", "AnodePtLoading"),
    "Anodic catalyst type x wt% Pt/C": ("has_anode_PtC_fraction", "AnodePtCFraction"),
    "I/C Ratio(ionomer/catalyst)": ("has_ionomer_catalyst_ratio", "ICRatio"),
    "Membrane Thickness": ("has_membrane_thickness", "MembraneThickness"),
    "Operating Temperature \xa1\xe6": ("has_operating_temperature", "OperatingTemp"),
    "Back Pressure Mpa": ("has_back_pressure", "BackPressure"),
}
# Half-cell (RDE) + single-cell (MEA) performance.
PERFORMANCE = {
    "Onset Potential in Acid Condition (vs. RHE)": ("has_onset_potential", "OnsetPotential"),
    "Half Wave Potential in Acid Condition (vs. RHE)": ("has_half_wave_potential", "HalfWavePotential"),
    "Durability in O2 mV/10000Cycle": ("has_durability_O2", "DurabilityO2"),
    "Maximum Power Density mW cm-2 ": ("has_max_power_density", "MaxPowerDensity"),
    "Current density at 0.6V mA/cm2": ("has_current_at_0p6V", "CurrentAt0p6V"),
    "Current density at 0.8V mA/cm2": ("has_current_at_0p8V", "CurrentAt0p8V"),
    "Open Circuit Voltage V": ("has_open_circuit_voltage", "OpenCircuitVoltage"),
}
# Polarization-curve voltage at each measured current density (the dataset's
# core single-cell output). Every catalyst has a distinct voltage at each load,
# and all share the same 4-bucket tail vocabulary, so these are genuine
# shared-tail performance edges (not near-dup noise).
POLARIZATION = {f"Voltage {ma}mA cm0": (f"has_voltage_at_{ma}mA", "PolarizationVoltage")
                for ma in range(100, 2900, 100)}

CONTINUOUS = {**COMPOSITION, **SYNTHESIS, **MEA, **PERFORMANCE, **POLARIZATION}

# Precursor reagent columns: a non-zero dosage (mg) => reagent was used.
# Identified by position (cols between "Precursor Type(mg)" and the first
# pyrolysis column) so duplicate header names (Fe(acac)3, ZnO) are handled.
_PRECURSOR_START = "Precursor Type(mg)"
_PRECURSOR_END = "First Pyrolysis Temperature in amonia /\xa1\xe6"

_WS = re.compile(r"\s+")
# The CSV is GBK-ish content decoded as latin-1, leaving a few mojibake bytes in
# reagent names (e.g. FeC2O4·2H2O, Fe—Ccorrole). Repair the known sequences so
# tail texts are clean / shareable.
_MOJIBAKE = {"\xa1\xa4": "·", "\xa8C": "—", "\xa1\xe6": "℃"}


def _demojibake(s: str) -> str:
    for bad, good in _MOJIBAKE.items():
        s = s.replace(bad, good)
    return s


def download(raw_dir, meta):
    src = os.path.join(raw_dir, "source")
    if os.path.exists(os.path.join(raw_dir, CSV)):
        print(f"[skip] {CSV} exists")
        return
    import subprocess
    subprocess.run(["git", "clone", "--depth", "1", REPO, src], check=True)


def _qbucket(series):
    s = pd.to_numeric(series, errors="coerce")
    q1, q2, q3 = s.quantile([.25, .5, .75]).values
    # Degenerate / heavily zero-inflated column: quartiles collapse so every
    # value would map to one bucket (a useless single-tail relation). Skip it.
    if not (q1 < q2 < q3):
        return pd.Series([None] * len(s), index=s.index)
    L = ["very-low", "low", "high", "very-high"]
    return s.map(lambda v: None if pd.isna(v) else
                 L[0] if v < q1 else L[1] if v < q2 else L[2] if v < q3 else L[3])


def _clean_precursor(name: str) -> str:
    """Strip pandas dedup suffix (.1) and surrounding whitespace from a header."""
    name = _demojibake(_WS.sub(" ", str(name)).strip())
    return re.sub(r"\.\d+$", "", name)


def _norm_membrane(v: str) -> str:
    """Collapse 'Nafion 211' / 'Nafion211' style variants to a canonical token."""
    s = _WS.sub(" ", str(v)).strip()
    m = re.match(r"(?i)nafion\s*([0-9]{3})", s)
    if m:
        return f"Nafion {m.group(1)}"
    return s


def parse(raw_dir, meta) -> pd.DataFrame:
    df = pd.read_csv(os.path.join(raw_dir, CSV), encoding="latin-1").reset_index(drop=True)
    cols = list(df.columns)
    rows = []

    def label(i):
        nm = df.at[i, "Sample Name"]
        nm = "" if pd.isna(nm) else str(nm).strip()
        return nm or f"catalyst-{i}"

    def emit(i, rel, val, ttype):
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return
        v = _WS.sub(" ", str(val)).strip()
        if not v or v.lower() == "nan":
            return
        rows.append((f"pemfc_npmc:{i}", rel, f"{ttype}:{v}", label(i),
                     rel.replace("_", " "), v, "Catalyst", ttype,
                     "pemfc_npmc", f"pemfc-npmc#row{i}"))

    # 1) continuous feature/performance columns -> quartile buckets (shared tails)
    for col, (rel, ttype) in CONTINUOUS.items():
        if col not in df.columns:
            continue
        for i, b in _qbucket(df[col]).items():
            emit(i, rel, b, ttype)

    # 1b) zero-inflated metal contents -> contains_dopant presence flag
    for col, elem in DOPANTS.items():
        if col not in df.columns:
            continue
        present = pd.to_numeric(df[col], errors="coerce").fillna(0) > 0
        for i in df.index[present]:
            emit(i, "contains_dopant", elem, "Dopant")

    # 2) precursor reagents -> contains_precursor (shared categorical tails)
    if _PRECURSOR_START in cols and _PRECURSOR_END in cols:
        a = cols.index(_PRECURSOR_START) + 1
        b = cols.index(_PRECURSOR_END)
        for j in range(a, b):
            reagent = _clean_precursor(cols[j])
            if not reagent or reagent.lower() in ("nan", "unnamed"):
                continue
            present = pd.to_numeric(df.iloc[:, j], errors="coerce").fillna(0) > 0
            for i in df.index[present]:
                emit(i, "contains_precursor", reagent, "Precursor")

    # 3) categorical MEA / metadata edges
    if "Membrane" in df.columns:
        for i, v in df["Membrane"].items():
            if pd.notna(v):
                emit(i, "uses_membrane", _norm_membrane(v), "Membrane")

    ptype_col = "Paper Type(1 for material papers 0 for fuel cell papers)"
    if ptype_col in df.columns:
        for i, v in df[ptype_col].items():
            if pd.notna(v):
                lab = "material-paper" if int(v) == 1 else "fuel-cell-paper"
                emit(i, "has_paper_type", lab, "PaperClass")

    if "Year" in df.columns:
        for i, v in df["Year"].items():
            if pd.notna(v):
                emit(i, "from_year", str(int(v)), "Year")

    if "higher than 700" in df.columns:
        for i, v in df["higher than 700"].items():
            if pd.notna(v):
                emit(i, "exceeds_700mW", "yes" if int(v) == 1 else "no", "PowerClass")

    if "Acid Wash (1 for yes 0 for no)" in df.columns:
        for i, v in df["Acid Wash (1 for yes 0 for no)"].items():
            if pd.notna(v):
                emit(i, "uses_acid_wash", "yes" if int(v) == 1 else "no", "AcidWashFlag")

    return pd.DataFrame(rows, columns=COLUMNS)
