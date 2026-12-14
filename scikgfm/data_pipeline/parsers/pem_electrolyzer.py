"""PEM water electrolyzer ML dataset (Ding et al., ACS Sustain. Chem. Eng. 2022).

DOI 10.1021/acssuschemeng.1c08522 — github:ruiding-uchicago/PEM_Electrolyzer.
Each row is one PEM-electrolyzer cell / experiment (a literature-mined MEA test).
Device-centric typed schema (mirrors the perovskite parser): the cell head node
connects to CategoryValue tails for component / categorical descriptors
(country, anode catalyst, MEA prep method, membrane, support, flow-field) and to
quartile-bucketed tails for continuous operating + performance variables
(temperature, pressure, catalyst loadings, current at each voltage, decay rate…).

Two literature tables are ingested under disjoint head-id namespaces so their
records do not collide:
  * database_unfilled_CD.csv (578 rows) — performance / current-density table,
    keeps the raw categorical text columns (Country, Anode Catalyst Type,
    MEA Preparation Method, Type=membrane) that the "filled" export drops.
  * database_filled_ST.csv  (87 rows)  — stability table, adds the Decay Rate
    target plus Anode Catalyst Type.

Files are Excel-exported CSVs in gb18030 (the degree / micro symbols in the
headers are GB-encoded), so we decode with that codec.
"""
from __future__ import annotations

import os

import pandas as pd

from ..schema import COLUMNS

ENC = "gb18030"
SRC = "Part I Data Preprocessing"
CD_FILE = "database_unfilled_CD.csv"   # 578 rows, richest (categorical text kept)
ST_FILE = "database_filled_ST.csv"     # 87 rows, adds Decay Rate target

# ---- categorical / component columns -> has_<x> / contains_<x> -> CategoryValue
# (rel, CategoryValue subtype, title-case-normalise?)
CAT_COLS = {
    "Country":                ("reported_by_country", "Country", True),
    "Anode Catalyst Type":    ("has_anode_catalyst", "AnodeCatalyst", False),
    "MEA Preparation Method": ("uses_MEA_method", "MEAMethod", True),
    "Type":                   ("has_membrane", "Membrane", False),
}
# binary/coded component flags -> readable CategoryValue tail
SUPPORT_COL = "Pure_0/Supported_1"          # 0 unsupported, 1 supported catalyst
ELECTRODE_COL = "CCM_0/GDE_1"               # 0 = CCM, 1 = GDE electrode config

# ---- continuous columns -> has_<x> -> quartile bucket (CategoryValue) ----
NUM_COLS = {
    "Operating Temperature": ("has_operating_temperature", "Temperature"),
    "Operating Pressure":    ("has_operating_pressure", "Pressure"),
    "Flow Rate":             ("has_flow_rate", "FlowRate"),
    "Active Area":           ("has_active_area", "ActiveArea"),
    "Ir wt. %":              ("has_Ir_content", "IrContent"),
    "Ru wt.%":               ("has_Ru_content", "RuContent"),
    "Pt wt. %":              ("has_Pt_content", "PtContent"),
    "I/C in Anode":          ("has_anode_ionomer_ratio", "AnodeIC"),
    "I/C in Cathode":        ("has_cathode_ionomer_ratio", "CathodeIC"),
    "Anode Precious Metal Loading":   ("has_anode_loading", "AnodeLoading"),
    "Cathode Precious Metal Loading": ("has_cathode_loading", "CathodeLoading"),
    "Membrane Thickness":    ("has_membrane_thickness", "MembraneThickness"),
    "EW":                    ("has_membrane_EW", "MembraneEW"),
    "Current at 1.5 V":      ("has_current_at_1p5V", "Current15"),
    "Current at 1.6 V":      ("has_current_at_1p6V", "Current16"),
    "Current at 1.7 V":      ("has_current_at_1p7V", "Current17"),
    "Current at 1.8 V":      ("has_current_at_1p8V", "Current18"),
    "Current at 1.9 V":      ("has_current_at_1p9V", "Current19"),
    "Current at 2.0 V":      ("has_current_at_2p0V", "Current20"),
    "Decay Rate":            ("has_decay_rate", "DecayRate"),
}


def download(raw_dir, meta):
    """Data ships in the cloned git repo (data/raw/pem_electrolyzer/source)."""
    return raw_dir


def _resolve(raw_dir, fname):
    """Locate a data CSV whether raw_dir is the package root or the source dir."""
    for cand in (
        os.path.join(raw_dir, "source", SRC, fname),
        os.path.join(raw_dir, SRC, fname),
        os.path.join(raw_dir, fname),
    ):
        if os.path.exists(cand):
            return cand
    raise FileNotFoundError(f"{fname} not found under {raw_dir}")


def _col(df, key):
    """Match a column by prefix (headers carry unit suffixes / GB symbols)."""
    if key in df.columns:
        return key
    for c in df.columns:
        if c.startswith(key):
            return c
    return None


def _qbucket(series):
    s = pd.to_numeric(series, errors="coerce")
    qs = s.quantile([.25, .5, .75]).values
    if len(set(qs)) < 2:          # degenerate (near-constant) column
        return s.map(lambda v: None)
    q1, q2, q3 = qs
    L = ["very-low", "low", "high", "very-high"]
    return s.map(lambda v: None if pd.isna(v) else
                 L[0] if v < q1 else L[1] if v < q2 else L[2] if v < q3 else L[3])


def _parse_table(df, prefix, label, src_tag, rows):
    def emit(i, rel, val, ttype):
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return
        v = str(val).strip().replace("\n", " ")
        v = " ".join(v.split())
        if not v or v.lower() == "nan":
            return
        rows.append((f"{prefix}:{i}", rel, f"{ttype}:{v}", f"{label}-{i}",
                     rel.replace("_", " "), v, "Electrolyzer", ttype,
                     "pem_electrolyzer", f"{src_tag}#{i}"))

    # categorical / component text columns
    for key, (rel, ttype, norm) in CAT_COLS.items():
        c = _col(df, key)
        if c is None:
            continue
        for i, val in df[c].items():
            if val is None or (isinstance(val, float) and pd.isna(val)):
                continue
            v = str(val).strip()
            if norm:
                v = v.title()
            emit(i, rel, v, ttype)

    # binary coded component flags
    c = _col(df, SUPPORT_COL)
    if c is not None:
        m = {0: "unsupported", 1: "supported"}
        for i, v in pd.to_numeric(df[c], errors="coerce").items():
            if pd.notna(v):
                emit(i, "has_catalyst_support", m.get(int(v)), "CatalystSupport")
    c = _col(df, ELECTRODE_COL)
    if c is not None:
        m = {0: "CCM", 1: "GDE"}
        for i, v in pd.to_numeric(df[c], errors="coerce").items():
            if pd.notna(v):
                emit(i, "has_electrode_config", m.get(int(v)), "ElectrodeConfig")

    # continuous -> quartile bucket
    for key, (rel, ttype) in NUM_COLS.items():
        c = _col(df, key)
        if c is None:
            continue
        for i, b in _qbucket(df[c]).items():
            emit(i, rel, b, ttype)


def parse(raw_dir, meta) -> pd.DataFrame:
    rows = []
    cd = pd.read_csv(_resolve(raw_dir, CD_FILE), encoding=ENC).reset_index(drop=True)
    _parse_table(cd, "pem_electrolyzer", "cell", "pem-cd", rows)

    st_path = _resolve(raw_dir, ST_FILE)
    st = pd.read_csv(st_path, encoding=ENC).reset_index(drop=True)
    _parse_table(st, "pem_electrolyzer:st", "cell-st", "pem-st", rows)

    return pd.DataFrame(rows, columns=COLUMNS)
