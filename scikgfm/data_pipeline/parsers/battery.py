"""ChemDataExtractor battery materials DB (Huang & Cole, Sci Data 2020).

Substitutes for the unobtainable LIB cathode KG. material -[has_<property>]->
value-bucket for the 5 battery properties (capacity/voltage/energy/coulombic
efficiency/conductivity).
"""
from __future__ import annotations

import os

import pandas as pd

from ..io_utils import download as _dl, extract as _ex
from ..schema import COLUMNS

FILE_URL = "https://ndownloader.figshare.com/files/22789760"   # Battery Data.zip
CSV = "ext/battery.csv"
REL = {
    "Capacity": "has_capacity",
    "Voltage": "has_voltage",
    "Energy": "has_energy",
    "Coulombic Efficiency": "has_coulombic_efficiency",
    "Conductivity": "has_conductivity",
}


def download(raw_dir, meta):
    z = os.path.join(raw_dir, "BatteryData.zip")
    _dl(FILE_URL, z)
    if not os.path.exists(os.path.join(raw_dir, CSV)):
        _ex(z, os.path.join(raw_dir, "ext"))


def _qbucket(s):
    s = pd.to_numeric(s, errors="coerce")
    q1, q2, q3 = s.quantile([.25, .5, .75]).values
    L = ["very-low", "low", "high", "very-high"]
    return s.map(lambda v: None if pd.isna(v) else
                 L[0] if v < q1 else L[1] if v < q2 else L[2] if v < q3 else L[3])


def parse(raw_dir, meta) -> pd.DataFrame:
    df = pd.read_csv(os.path.join(raw_dir, CSV), usecols=["Property", "Name", "Value"])
    df = df[df["Name"].notna()]
    rows = []
    for prop, rel in REL.items():
        sub = df[df["Property"] == prop]
        if sub.empty:
            continue
        ttype = rel.replace("has_", "") + "_class"
        for name, b in zip(sub["Name"], _qbucket(sub["Value"])):
            if b is None or (isinstance(b, float) and pd.isna(b)):
                continue
            rows.append((f"mat:{str(name).lower()}", rel, f"{ttype}:{b}", str(name),
                         rel.replace("_", " "), str(b), "Material", ttype, "battery", "battery-cde"))
    return pd.DataFrame(rows, columns=COLUMNS)
