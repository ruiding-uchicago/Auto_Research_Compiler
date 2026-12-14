"""Phase 0 harvest -- Transition1x reaction-path KG (id="transition1x").

Source
------
Schreiner, Bhowmik, Vegge, Busk, Winther (2022), "Transition1x -- a dataset for
building generalizable reactive machine learning potentials", Sci. Data 9:779.
  dataset DOI : 10.6084/m9.figshare.19614657 (v4)   -> Transition1x.h5, 6.62 GB
  paper   DOI : 10.1038/s41597-022-01870-w
  LICENSE     : MIT  (figshare API  license.name == "MIT",
                https://opensource.org/licenses/MIT)                [verified 2026-07-18]

Download once with:
    curl -sSL -o data/raw/transition1x/Transition1x.h5 \
      "https://ndownloader.figshare.com/files/36035789"
6.6 GB, so the payload is not committed.

TRAJECTORY AGGREGATION LAYER  (harvest conventions section 5)
-------------------------------------------------------
Transition1x stores ~9.6M individual configurations: for each of the 10,073
reactions it keeps EVERY image of the NEB (nudged elastic band) optimisation
path (the '/data/<formula>/<rxn>/positions' array is (n_frames, n_atoms, 3),
with n_frames ranging from ~100 to several thousand).  Emitting one triple per
frame would be millions of near-duplicate rows.

We therefore use ONLY the three chemically meaningful STATIONARY POINTS that the
dataset stores explicitly per reaction:
        reactant   /   transition_state   /   product
and drop the entire NEB path (the 'positions' + per-frame energy/force arrays are
never read).  Each reaction contributes ONE reaction node with one forward
barrier, one reverse barrier and one reaction energy.

Species identity comes from the dataset's own 'hash' dataset, so a species that
occurs in several reactions becomes ONE node -- the KG is a genuine reaction
network, not a bag of independent reactions.

KG model
--------
    (Reaction)-[has_reactant|has_product|has_transition_state]->(Molecule)
    (Reaction)-[has_molecular_formula]->(Formula)
    (Reaction)-[contains_element]->(Element)
    (Reaction)-[in_dataset_split]->(Class)          # train | val | test
    (Reaction)-[computed_with_method]->(Class)      # wB97x/6-31G(d)
    (Reaction)-[has_reaction_energy]->(Bin)
    (Molecule)-[has_molecular_formula]->(Formula)
    (Molecule)-[contains_element]->(Element)

Forward and reverse activation barriers are the SAME property measured in two
different directions, so they are REIFIED (harvest conventions section 4) rather than
baked into two relation ids:
    (Reaction)-[has_measurement]->(Measurement)
    (Measurement)-[measures_property]->(class:activation_barrier)
    (Measurement)-[in_direction]->(class:forward | class:reverse)
    (Measurement)-[has_value_bin]->(Bin)

Binning
-------
PHYSICAL bins (not quantiles) -- activation barriers and reaction energies have
natural chemical scales in eV, so fixed chemically-readable edges are used:
    barrier          : <0.5, 0.5-1, 1-2, 2-3, 3-5, >5 eV
    reaction energy  : <-3, -3..-1, -1..-0.3, -0.3..0.3, 0.3..1, 1..3, >3 eV
No raw floats are emitted as tails.

Run:
    python -m data_pipeline.harvest_transition1x
"""
from __future__ import annotations

import os
import re
from collections import Counter

import h5py
import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "transition1x")
PROC = os.path.join(DATA_ROOT, "processed", "transition1x")
H5 = os.path.join(RAW, "Transition1x.h5")

SOURCE_DOMAIN = "transition1x"
DOI = "10.6084/m9.figshare.19614657"
YEAR = 2022
ENERGY_KEY = "wB97x_6-31G(d).energy"
METHOD_ID = "class:wb97x_6_31gd"
METHOD_TEXT = "wB97x/6-31G(d)"

Z2SYM = {1: "H", 5: "B", 6: "C", 7: "N", 8: "O", 9: "F", 15: "P", 16: "S", 17: "Cl"}

BARRIER_EDGES = [0.5, 1.0, 2.0, 3.0, 5.0]
RXN_E_EDGES = [-3.0, -1.0, -0.3, 0.3, 1.0, 3.0]


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text).strip().lower()).strip("_")


def _num_tok(x: float) -> str:
    """Token for BIN EDGES only (small rounded floats)."""
    return f"{x:g}".replace("-", "m").replace(".", "p")


def _int_tok(i: int) -> str:
    """Lossless token for the dataset's int64 species hashes.

    NB: do NOT use _num_tok here -- '%g' renders 77314398 as '7.73144e+07',
    which truncates to 6 significant figures and would silently merge
    distinct species into one node.
    """
    i = int(i)
    return f"m{-i}" if i < 0 else str(i)


def _phys_bin(v: float, edges: list[float], prop: str, unit_id="ev", unit_text="eV"):
    i = int(np.searchsorted(edges, v, side="right"))
    lo = edges[i - 1] if i > 0 else None
    hi = edges[i] if i < len(edges) else None
    name = prop.replace("_", " ")
    if lo is None:
        return (f"bin:{prop}_lt_{_num_tok(hi)}_{unit_id}", f"{name} < {hi:g} {unit_text}")
    if hi is None:
        return (f"bin:{prop}_gt_{_num_tok(lo)}_{unit_id}", f"{name} > {lo:g} {unit_text}")
    return (f"bin:{prop}_{_num_tok(lo)}_{_num_tok(hi)}_{unit_id}",
            f"{name} {lo:g} to {hi:g} {unit_text}")


def _elements(z: np.ndarray) -> list[str]:
    return sorted({Z2SYM.get(int(v), f"Z{int(v)}") for v in np.asarray(z).ravel()})


def _split_membership(f: h5py.File) -> dict[str, str]:
    """rxn name -> train|val|test (the /data group is the union)."""
    out: dict[str, str] = {}
    for split in ("train", "val", "test"):
        if split not in f:
            continue
        for formula in f[split].keys():
            for rxn in f[split][formula].keys():
                out[rxn] = split
    return out


def harvest_transition1x() -> None:
    os.makedirs(PROC, exist_ok=True)
    if not os.path.exists(H5):
        raise FileNotFoundError(f"missing {H5} -- see the download command in this file's docstring")

    rows, ent, rels = [], {}, {}
    species_seen: dict[str, dict] = {}

    def add_ent(eid, text, etype):
        ent.setdefault(eid, (text, etype))

    def emit(h_id, h_txt, h_ty, rid, rtxt, t_id, t_txt, t_ty, prov):
        add_ent(h_id, h_txt, h_ty)
        add_ent(t_id, t_txt, t_ty)
        rels.setdefault(rid, rtxt)
        rows.append((h_id, rid, t_id, h_txt, rtxt, t_txt, h_ty, t_ty,
                     SOURCE_DOMAIN, prov, YEAR, DOI))

    with h5py.File(H5, "r") as f:
        splits = _split_membership(f)
        add_ent(METHOD_ID, METHOD_TEXT, "Class")
        n_rxn = 0
        for formula in f["data"].keys():
            fg = f["data"][formula]
            f_id, f_txt = f"formula:{_slug(formula)}", formula
            for rxn in fg.keys():
                g = fg[rxn]
                try:
                    e_r = float(np.asarray(g["reactant"][ENERGY_KEY]).ravel()[0])
                    e_p = float(np.asarray(g["product"][ENERGY_KEY]).ravel()[0])
                    e_t = float(np.asarray(g["transition_state"][ENERGY_KEY]).ravel()[0])
                except (KeyError, IndexError):
                    continue
                n_rxn += 1
                r_id = f"proc:t1x_{_slug(rxn)}"
                r_txt = f"Transition1x reaction {rxn} ({formula})"
                prov = f"transition1x#{formula}/{rxn}"
                els = _elements(g["atomic_numbers"])

                emit(r_id, r_txt, "Reaction", "has_molecular_formula", "has molecular formula",
                     f_id, f_txt, "Formula", prov)
                for el in els:
                    emit(r_id, r_txt, "Reaction", "contains_element", "contains element",
                         f"elem:{el.lower()}", el, "Element", prov)
                sp = splits.get(rxn)
                if sp:
                    emit(r_id, r_txt, "Reaction", "in_dataset_split", "in dataset split",
                         f"class:split_{sp}", f"{sp} split", "Class", prov)
                emit(r_id, r_txt, "Reaction", "computed_with_method", "computed with method",
                     METHOD_ID, METHOD_TEXT, "Class", prov)

                # stationary points -> species nodes keyed by the dataset's own hash
                for role, rel in (("reactant", "has_reactant"),
                                  ("product", "has_product"),
                                  ("transition_state", "has_transition_state")):
                    sg = g[role]
                    hsh = int(np.asarray(sg["hash"]).ravel()[0])
                    s_id = f"mol:t1x_sp_{_int_tok(hsh)}"
                    s_txt = f"Transition1x species {hsh} ({formula})"
                    emit(r_id, r_txt, "Reaction", rel, rel.replace("_", " "),
                         s_id, s_txt, "Molecule", prov)
                    species_seen.setdefault(s_id, dict(text=s_txt, formula=formula,
                                                       els=els, prov=prov))

                # reaction energy (plain) -----------------------------------
                bid, btx = _phys_bin(e_p - e_r, RXN_E_EDGES, "reaction_energy")
                emit(r_id, r_txt, "Reaction", "has_reaction_energy", "has reaction energy",
                     bid, btx, "Bin", prov)

                # forward / reverse barrier: same property, two directions -> reified
                for direction, val in (("forward", e_t - e_r), ("reverse", e_t - e_p)):
                    m_id = f"meas:t1x_{_slug(rxn)}_barrier_{direction}"
                    m_txt = f"Transition1x {rxn} {direction} activation barrier"
                    emit(r_id, r_txt, "Reaction", "has_measurement", "has measurement",
                         m_id, m_txt, "Measurement", prov)
                    emit(m_id, m_txt, "Measurement", "measures_property", "measures property",
                         "class:activation_barrier", "activation barrier", "Class", prov)
                    emit(m_id, m_txt, "Measurement", "in_direction", "in direction",
                         f"class:direction_{direction}", f"{direction} direction", "Class", prov)
                    bid, btx = _phys_bin(max(val, 0.0), BARRIER_EDGES, "activation_barrier")
                    emit(m_id, m_txt, "Measurement", "has_value_bin", "has value bin",
                         bid, btx, "Bin", prov)

    # species-level attributes -------------------------------------------------
    for s_id, s in species_seen.items():
        emit(s_id, s["text"], "Molecule", "has_molecular_formula", "has molecular formula",
             f"formula:{_slug(s['formula'])}", s["formula"], "Formula", s["prov"])
        for el in s["els"]:
            emit(s_id, s["text"], "Molecule", "contains_element", "contains element",
                 f"elem:{el.lower()}", el, "Element", s["prov"])

    cols = ["head_id", "relation_id", "tail_id", "head_text", "relation_text", "tail_text",
            "head_type", "tail_type", "source_domain", "provenance", "year", "doi"]
    out = pd.DataFrame(rows, columns=cols).drop_duplicates().reset_index(drop=True)
    out["year"] = out["year"].astype("int64")
    out.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    pd.DataFrame([(k, v[0], v[1]) for k, v in ent.items()],
                 columns=["id", "text", "type"]).sort_values("id").to_csv(
        os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    pd.DataFrame(sorted(rels.items()), columns=["relation_id", "relation_text"]).to_csv(
        os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[transition1x] reactions={n_rxn:,} unique species={len(species_seen):,}")
    print(f"[transition1x] triples={len(out):,} entities={len(ent):,} relations={len(rels)}")
    print(out.relation_id.value_counts().to_string())


if __name__ == "__main__":
    harvest_transition1x()
