"""MatKG (Venugopal & Olivetti, Sci Data 2024) — co-occurrence KG.

SUBRELOBJ.csv columns: Subject, Object, Rel, Count
`Rel` is a typed-pair code (e.g. CMT-PRO) = head_type-tail_type; the "relation"
is a typed co-occurrence between two MatKG entity types.
"""
from __future__ import annotations

import os

import pandas as pd

from ..io_utils import download as _dl

FILE_URL = "https://zenodo.org/api/records/10144972/files/SUBRELOBJ.csv/content"

TYPE_MAP = {
    "MAT": "Material", "PRO": "Property", "APL": "Application",
    "CMT": "CharacterizationMethod", "SMT": "SynthesisMethod",
    "DSC": "Descriptor", "SPL": "PhaseLabel", "PUT": "PropertyUnit",
    "STR": "Structure",
}


def download(raw_dir, meta):
    _dl(FILE_URL, os.path.join(raw_dir, "SUBRELOBJ.csv"))


def parse(raw_dir, meta) -> pd.DataFrame:
    path = os.path.join(raw_dir, "SUBRELOBJ.csv")
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    df = df[df["Rel"].str.contains("-", na=False)].reset_index(drop=True)
    parts = df["Rel"].str.split("-", n=1, expand=True)
    htype = parts[0].map(lambda c: TYPE_MAP.get(c, c))
    ttype = parts[1].map(lambda c: TYPE_MAP.get(c, c))
    return pd.DataFrame({
        "head_id": parts[0] + ":" + df["Subject"],
        "relation_id": df["Rel"],
        "tail_id": parts[1] + ":" + df["Object"],
        "head_text": df["Subject"],
        "relation_text": htype + " co-occurs with " + ttype,
        "tail_text": df["Object"],
        "head_type": htype,
        "tail_type": ttype,
        "source_domain": "matkg",
        "provenance": "matkg-1.4:count=" + df["Count"],
    })
