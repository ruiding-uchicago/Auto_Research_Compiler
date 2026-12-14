"""Thermoelectric materials DB (Sierepeklis & Cole, Sci Data 2022).

Wide property table inf_tedb.csv (Name, Temperature, ZT, PF, S^2, sigma, kappa).
Continuous properties -> quartile buckets so tail nodes are shared (KGE-useful).
"""
from __future__ import annotations

import os

import pandas as pd

from ..io_utils import download as _dl, extract as _ex
from ..schema import COLUMNS

FILE_URL = "https://ndownloader.figshare.com/files/36554916"   # TE_databases.zip
CSV = "TE_databases/CSV/inf_tedb.csv"
PROPS = {
    "ZT": "has_ZT",
    "PF": "has_power_factor",
    "S^2": "has_seebeck_squared",
    "s": "has_electrical_conductivity",
    "k": "has_thermal_conductivity",
}


def download(raw_dir, meta):
    z = os.path.join(raw_dir, "TE_databases.zip")
    _dl(FILE_URL, z)
    if not os.path.exists(os.path.join(raw_dir, CSV)):
        _ex(z, raw_dir)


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


def parse(raw_dir, meta) -> pd.DataFrame:
    df = pd.read_csv(os.path.join(raw_dir, CSV))
    df = df[df["Name"].notna()].reset_index(drop=True)
    rows = []

    def emit(name, rel, val, ttype):
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return
        rows.append((f"mat:{str(name).lower()}", rel, f"{ttype}:{val}",
                     str(name), rel.replace("_", " "), str(val),
                     "Material", ttype, "thermoelectric", "thermoelectric-inf_tedb"))

    for col, rel in PROPS.items():
        if col not in df.columns:
            continue
        ttype = rel.replace("has_", "") + "_class"
        for name, b in zip(df["Name"], _buckets(df[col])):
            emit(name, rel, b, ttype)
    for name, b in zip(df["Name"], pd.to_numeric(df["Temperature_Value"], errors="coerce").map(_temp)):
        emit(name, "measured_at_temperature", b, "TemperatureRange")

    return pd.DataFrame(rows, columns=COLUMNS)
