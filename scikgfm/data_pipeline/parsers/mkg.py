"""MKG (Materials Knowledge Graph, NeurIPS 2024) — public sample only.

The full 18k-entity/90k-triple graph was never released; the repo ships NERRE
training annotations (652 paragraphs). We reconstruct MKG's native ontology
schema (Material -[has_property / used_in_application / synthesized_by /
characterized_by / has_descriptor / has_structure]-> attribute) from the gold
`output` of each paragraph — i.e. paragraph-level typed co-occurrence.
"""
from __future__ import annotations

import json
import os

import pandas as pd

from ..io_utils import download as _dl
from ..schema import COLUMNS

BASE = "https://raw.githubusercontent.com/MasterAI-EAM/Material-Knowledge-Graph/main/data"
FILES = ["TrainSet1.0.json", "TrainSet2.0.json"]
MAT_CATS = ["Name", "Formula", "Acronym"]
ATTR_REL = {
    "Property": ("has_property", "Property"),
    "Application": ("used_in_application", "Application"),
    "Synthesis": ("synthesized_by", "SynthesisMethod"),
    "Characterization": ("characterized_by", "CharacterizationMethod"),
    "Descriptor": ("has_descriptor", "Descriptor"),
    "Structure/Phase": ("has_structure", "PhaseStructure"),
}


def download(raw_dir, meta):
    for f in FILES:
        _dl(f"{BASE}/{f}", os.path.join(raw_dir, f))


def _terms(val) -> list[str]:
    """Normalize a category value (list of str | list of dict | dict) to term strings."""
    out: list[str] = []
    if isinstance(val, dict):
        val = [val]
    if isinstance(val, list):
        for x in val:
            if isinstance(x, dict):
                out.extend(str(k) for k in x.keys())
            elif isinstance(x, str):
                s = x.strip()
                if ":" in s and (s[:1] in "'\""):   # Property entries: "'roughness': []"
                    s = s.split(":")[0].strip().strip("'\"")
                if s:
                    out.append(s)
    return list(dict.fromkeys(t.strip() for t in out if t and t.strip()))


def parse(raw_dir, meta) -> pd.DataFrame:
    rows = []
    for f in FILES:
        data = json.load(open(os.path.join(raw_dir, f)))
        for pi, item in enumerate(data):
            try:
                o = json.loads(item["output"])
            except Exception:
                continue
            mats = []
            for c in MAT_CATS:
                mats.extend(_terms(o.get(c, [])))
            mats = list(dict.fromkeys(mats))
            if not mats:
                continue
            for cat, (rel, ttype) in ATTR_REL.items():
                for a in _terms(o.get(cat, [])):
                    for m in mats:
                        rows.append((
                            f"Material:{m.lower()}", rel, f"{ttype}:{a.lower()}",
                            m, rel.replace("_", " "), a, "Material", ttype,
                            "mkg", f"mkg-trainset:{f}#{pi}",
                        ))
    return pd.DataFrame(rows, columns=COLUMNS)
