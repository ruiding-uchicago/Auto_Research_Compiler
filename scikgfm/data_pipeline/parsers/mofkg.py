"""MOF-KG / KG-FM (Bai et al., npj Comp Mat 2025) — framework materials (NEAR).

The repo's JSON intermediates are already triples ({start_node, relationship,
end_node}), one file per paper. We reconstruct the graph directly from MOF +
COF + HOF JSON (no Neo4j load needed).
"""
from __future__ import annotations

import glob
import json
import os

import pandas as pd

from ..io_utils import download as _dl, extract as _ex
from ..schema import COLUMNS

BASE = "https://raw.githubusercontent.com/MontageBai/KGFM/main/Json%20File"
ZIPS = {"MOF": "MOFJsonfile.zip", "COF": "COFJsonfile.zip", "HOF": "HOFJsonfile.zip"}
# LLM extraction produces a long tail of one-off free-text relation phrases; keep
# only relations seen >= this many times so the relation vocabulary is controlled.
MIN_REL_FREQ = 50


def download(raw_dir, meta):
    for fam, z in ZIPS.items():
        zp = os.path.join(raw_dir, z)
        _dl(f"{BASE}/{z}", zp)
        outdir = os.path.join(raw_dir, "ext", fam)
        if not glob.glob(os.path.join(outdir, "**", "*.json"), recursive=True):
            _ex(zp, outdir)


def parse(raw_dir, meta) -> pd.DataFrame:
    rows = []
    for p in glob.glob(os.path.join(raw_dir, "ext", "**", "*.json"), recursive=True):
        try:
            trips = json.load(open(p))
        except Exception:
            continue
        if not isinstance(trips, list):
            continue
        src = os.path.splitext(os.path.basename(p))[0]
        for t in trips:
            if not isinstance(t, dict):
                continue
            h, r, o = t.get("start_node"), t.get("relationship"), t.get("end_node")
            if not (h and r and o):
                continue
            h, r, o = str(h).strip(), str(r).strip().lower().replace(" ", "_"), str(o).strip()
            if not (h and r and o):
                continue
            rows.append((f"ent:{h.lower()}", r, f"ent:{o.lower()}", h, r.replace("_", " "), o,
                         "", "", "mofkg", f"kgfm:{src}"))
    df = pd.DataFrame(rows, columns=COLUMNS)
    vc = df["relation_id"].value_counts()
    keep = set(vc[vc >= MIN_REL_FREQ].index)
    return df[df["relation_id"].isin(keep)].reset_index(drop=True)
