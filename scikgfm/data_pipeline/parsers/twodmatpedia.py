"""2DMatPedia (Sci Data 2019) — 2D materials. JSONL dump (one monolayer/line).

Emit typed triples: structural (spacegroup/crystal-system/prototype/element),
provenance (derived_from bulk parent), and bucketed electronic/stability
properties (continuous values binned so tails are shared = useful KGE structure).
"""
from __future__ import annotations

import json
import os

import pandas as pd

from ..io_utils import download as _dl
from ..schema import COLUMNS

URL = "https://raw.githubusercontent.com/migueldiascosta/2dmatpedia/master/db.json"


def download(raw_dir, meta):
    _dl(URL, os.path.join(raw_dir, "db.json"))


def _bandgap_class(bg, is_metal):
    if is_metal or bg is None or bg <= 1e-6:
        return "metal"
    if bg < 1.0:
        return "narrow-gap(<1eV)"
    if bg < 3.0:
        return "mid-gap(1-3eV)"
    return "wide-gap(>=3eV)"


def _bin(v, edges, labels):
    if v is None:
        return None
    for e, lab in zip(edges, labels):
        if v < e:
            return lab
    return labels[-1]


def parse(raw_dir, meta) -> pd.DataFrame:
    rows = []

    def add(hid, rel, tid, htext, ttext, ttype, prov):
        rows.append((hid, rel, tid, htext, rel.replace("_", " "), ttext,
                     "Material2D", ttype, "2dmatpedia", prov))

    with open(os.path.join(raw_dir, "db.json")) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            mid = r.get("material_id")
            if not mid:
                continue
            formula = r.get("formula_pretty", "")
            hid, prov = f"2dm:{mid}", f"2dmatpedia:{mid}"
            sg = r.get("spacegroup") or {}
            sym = sg.get("symbol") or r.get("sg_symbol")
            cs = sg.get("crystal_system")
            if sym:
                add(hid, "has_spacegroup", f"SG:{sym}", formula, sym, "Spacegroup", prov)
            if cs:
                add(hid, "has_crystal_system", f"CS:{cs}", formula, cs, "CrystalSystem", prov)
            af = r.get("formula_anonymous")
            if af:
                add(hid, "has_prototype", f"AF:{af}", formula, af, "FormulaPrototype", prov)
            for el in (r.get("elements") or []):
                add(hid, "contains_element", f"EL:{el}", formula, el, "Element", prov)
            pid = r.get("parent_id")
            if pid:
                add(hid, "derived_from", f"bulk:{pid}", formula, pid, "BulkMaterial", prov)
            dp = r.get("discovery_process")
            if dp:
                add(hid, "discovered_via", f"DP:{dp}", formula, dp, "DiscoveryProcess", prov)
            bs = r.get("bandstructure") or {}
            bgc = _bandgap_class(r.get("bandgap"), bs.get("is_metal", False))
            add(hid, "has_bandgap_class", f"BG:{bgc}", formula, bgc, "BandgapClass", prov)
            sc = _bin(r.get("energy_above_hull_per_atom"), [0.05, 0.2],
                      ["stable", "metastable", "unstable"])
            if sc:
                add(hid, "has_stability_class", f"ST:{sc}", formula, sc, "StabilityClass", prov)
            ec = _bin(r.get("exfoliation_energy_per_atom"), [0.1, 0.2],
                      ["easily-exfoliable", "moderately-exfoliable", "hard-to-exfoliate"])
            if ec:
                add(hid, "has_exfoliation_class", f"EX:{ec}", formula, ec, "ExfoliationClass", prov)

    return pd.DataFrame(rows, columns=COLUMNS)
