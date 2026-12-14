"""MC2D — Materials Cloud 2D structure database (NEAR; 2D-heterostructure).

Acquired from the Materials Cloud Archive REST API (record 17gf6-84915,
DOI 10.24435/materialscloud:36-nd): structure_2d.json (3078 monolayers) +
lattice_matching.zip (heterostructure matches). Complements 2DMatPedia/C2DB and
uniquely adds the lattice_matches (heterostructure) relation.
"""
from __future__ import annotations

import json
import os
import re
import zipfile

import numpy as np
import pandas as pd

from ..schema import COLUMNS

ELEM = re.compile(r"[A-Z][a-z]?")


def download(raw_dir, meta):
    # Acquired via archive.materialscloud.org/api/records/17gf6-84915/files/<f>/content (curl -L).
    pass


def _num(v):
    if isinstance(v, dict):
        v = v.get("value")
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _bg_class(bg):
    if bg is None:
        return None
    if bg <= 1e-6:
        return "metal"
    if bg < 1:
        return "narrow-gap(<1eV)"
    if bg < 3:
        return "mid-gap(1-3eV)"
    return "wide-gap(>=3eV)"


def parse(raw_dir, meta) -> pd.DataFrame:
    recs = json.load(open(os.path.join(raw_dir, "structure_2d.json")))
    be_vals = [be for r in recs if (be := _num(r.get("binding_energy_per_substructure_per_unit_area_df2"))) is not None]
    beq = np.quantile(np.array(be_vals), [.25, .5, .75]) if be_vals else None

    rows = []

    def add(h, rel, tid, htext, ttext, htype, ttype, prov):
        rows.append((h, rel, tid, htext, rel.replace("_", " "), ttext, htype, ttype, "mc2d", prov))

    for r in recs:
        mid = r.get("as_extracted_2D_structure_uuid") or r.get("optimized_2D_structure_uuid")
        if not mid:
            continue
        f = r.get("formula", "") or ""
        h, prov = f"mc2d:{mid}", f"mc2d:{mid}"
        bgc = _bg_class(_num(r.get("band_gap")))
        if bgc:
            add(h, "has_bandgap_class", f"BG:{bgc}", f, bgc, "Monolayer2D", "BandgapClass", prov)
        be = _num(r.get("binding_energy_per_substructure_per_unit_area_df2"))
        if be is not None and beq is not None:
            b = "very-low" if be < beq[0] else "low" if be < beq[1] else "high" if be < beq[2] else "very-high"
            add(h, "has_binding_energy_class", f"BE:{b}", f, b, "Monolayer2D", "BindingEnergyClass", prov)
        for field, rel, ttype, pfx in [("space_group", "has_spacegroup", "Spacegroup", "SG"),
                                       ("point_group", "has_point_group", "PointGroup", "PG"),
                                       ("prototype", "has_prototype", "FormulaPrototype", "AF"),
                                       ("number_of_species", "has_num_species", "NumSpecies", "NS")]:
            v = r.get(field)
            if v not in (None, ""):
                add(h, rel, f"{pfx}:{v}", f, str(v), "Monolayer2D", ttype, prov)
        for el in set(ELEM.findall(f)):
            add(h, "contains_element", f"EL:{el}", f, el, "Monolayer2D", "Element", prov)
        sdb, dbid, pf = r.get("initial_3D_source_db"), r.get("initial_3D_db_id"), r.get("initial_3D_formula")
        if sdb and dbid:
            pid = f"bulk:{sdb}:{dbid}"
            add(h, "exfoliated_from", pid, f, pf or f"{sdb}:{dbid}", "Monolayer2D", "BulkCrystal3D", prov)
            add(pid, "in_source_database", f"DB:{sdb}", pf or pid, sdb, "BulkCrystal3D", "Database", prov)

    # heterostructure lattice matches (monolayer <-> monolayer)
    zp = os.path.join(raw_dir, "lattice_matching.zip")
    if os.path.exists(zp):
        try:
            with zipfile.ZipFile(zp) as z:
                for nm in z.namelist():
                    if not nm.endswith(".json"):
                        continue
                    try:
                        data = json.loads(z.read(nm))
                    except Exception:
                        continue
                    items = data.values() if isinstance(data, dict) else (data if isinstance(data, list) else [])
                    for grp in items:
                        for p in (grp if isinstance(grp, list) else [grp]):
                            if not isinstance(p, dict):
                                continue
                            u1 = p.get("uuid1") or p.get("formula1")
                            u2 = p.get("uuid2") or p.get("formula2")
                            if u1 and u2:
                                add(f"mc2d:{u1}", "lattice_matches", f"mc2d:{u2}",
                                    str(p.get("formula1", "")), str(p.get("formula2", "")),
                                    "Monolayer2D", "Monolayer2D", "mc2d:lattice")
        except Exception:
            pass

    return pd.DataFrame(rows, columns=COLUMNS)
