"""eNanoMapper — nanomaterial safety (NEAR; nano domain).

Acquired from the open AMBIT REST API at apps.ideaconsult.net (NOT the dead
api.ideaconsult.net Gravitee gateway) across 4 open DBs: nanoreg1, nanoreg2,
gracious, calibrate. Raw = <db>_{substances,studies,compositions}.json.

Triples: nanomaterial -has_material_type-> ontology type; -studied_in_category->
P-CHEM/TOX/ECOTOX; -assessed_for-> endpoint; -has_<endpoint>-> value (numeric
bucketed per endpoint, or categorical); -has_core/has_constituent/has_coating->
constituent compound.
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

from ..schema import COLUMNS

DBS = ["nanoreg1", "nanoreg2", "gracious", "calibrate"]


def download(raw_dir, meta):
    # Acquired by AMBIT REST crawl (apps.ideaconsult.net/<db>/substance|study|composition).
    # Raw JSON already present; re-crawl script not re-run here (data is in data/raw/enanomapper/).
    pass


def _ep(eff, proto):
    e = eff.get("endpoint") or proto.get("endpoint") or (proto.get("category") or {}).get("code")
    return str(e).strip().replace(" ", "_")[:60] if e else None


def parse(raw_dir, meta) -> pd.DataFrame:
    rows = []
    numeric = {}      # endpoint -> [(uid, name, value)]
    seen = set()

    def add(h, rel, tid, htext, ttext, htype, ttype, prov):
        rows.append((h, rel, tid, htext, rel.replace("_", " ").lower(), ttext, htype, ttype, "enanomapper", prov))

    for db in DBS:
        sp = os.path.join(raw_dir, f"{db}_substances.json")
        if not os.path.exists(sp):
            continue
        subs = json.load(open(sp))
        subs = subs.get("substance", subs) if isinstance(subs, dict) else subs
        name = {}
        for s in subs:
            uid = s.get("i5uuid")
            if not uid:
                continue
            nm = s.get("name") or s.get("publicname") or uid
            name[uid] = nm
            st = s.get("substanceType")
            if st:
                add(f"enm:{uid}", "has_material_type", f"mtype:{st}", nm, st, "NanoMaterial", "MaterialType", f"enm:{db}")

        stf = os.path.join(raw_dir, f"{db}_studies.json")
        if os.path.exists(stf):
            for uid, recs in json.load(open(stf)).items():
                nm = name.get(uid, uid)
                if isinstance(recs, dict):
                    recs = recs.get("study", [])
                for rec in recs or []:
                    proto = rec.get("protocol") or {}
                    topcat = proto.get("topcategory")
                    if topcat and (uid, "cat", topcat) not in seen:
                        seen.add((uid, "cat", topcat))
                        add(f"enm:{uid}", "studied_in_category", f"cat:{topcat}", nm, topcat, "NanoMaterial", "AssayCategory", f"enm:{db}")
                    for eff in rec.get("effects") or []:
                        ep = _ep(eff, proto)
                        if not ep:
                            continue
                        if (uid, "ep", ep) not in seen:
                            seen.add((uid, "ep", ep))
                            add(f"enm:{uid}", "assessed_for", f"endpoint:{ep}", nm, ep, "NanoMaterial", "Endpoint", f"enm:{db}")
                        res = eff.get("result") or {}
                        lo, tv = res.get("loValue"), res.get("textValue")
                        if lo is not None:
                            try:
                                numeric.setdefault(ep, []).append((uid, nm, float(lo)))
                            except (TypeError, ValueError):
                                pass
                        elif tv:
                            add(f"enm:{uid}", f"has_{ep}", f"{ep}:{str(tv)[:40]}", nm, str(tv)[:40], "NanoMaterial", f"{ep}_value", f"enm:{db}")

        cf = os.path.join(raw_dir, f"{db}_compositions.json")
        if os.path.exists(cf):
            for uid, entry in json.load(open(cf)).items():
                nm = name.get(uid, uid)
                for comp in (entry.get("composition", []) if isinstance(entry, dict) else []):
                    rel = (comp.get("relation") or "HAS_COMPONENT").lower()
                    formula = (((comp.get("component") or {}).get("compound") or {}).get("formula") or "").strip()
                    if formula:
                        add(f"enm:{uid}", rel, f"compound:{formula}", nm, formula, "NanoMaterial", "Compound", f"enm:{db}")

    for ep, vals in numeric.items():
        arr = np.array([v for _, _, v in vals])
        q1, q2, q3 = np.quantile(arr, [.25, .5, .75])
        for uid, nm, v in vals:
            b = "very-low" if v < q1 else "low" if v < q2 else "high" if v < q3 else "very-high"
            add(f"enm:{uid}", f"has_{ep}", f"{ep}:{b}", nm, b, "NanoMaterial", f"{ep}_value", "enm:val")

    return pd.DataFrame(rows, columns=COLUMNS)
