"""Phase 0 harvest — JARVIS-DFT (NIST) materials KG  (id="jarvis_dft").

Source
------
JARVIS-DFT ``dft_3d`` dataset (NIST), obtained via ``jarvis-tools``:

    from jarvis.db.figshare import data
    d = data("dft_3d")            # ~93.9k OptB88vdW DFT-relaxed materials

Each record is a dict of DFT-computed properties for one material (unique
``jid`` e.g. ``JVASP-90856``, formula e.g. ``TiCuSiAs``).  The raw list is
cached (pickled) under ``data/raw/jarvis_dft/dft_3d.pkl`` and REUSED on
retry — the figshare download (~48 MB / 147 MB unpacked) only runs once.

License: public domain (US Government work, NIST).
Provenance DOI: 10.1016/j.commatsci.2025.114063 (JARVIS-DFT, Choudhary et al.);
figshare mirror 10.6084/m9.figshare.6815699.  This dataset-level citation is
the real, verifiable source of every edge, so it is attached as (doi, year) on
all triples — no per-edge paper DOIs exist and none are fabricated.

KG design (entity-attribute-value + relational)
-----------------------------------------------
Node types:  Material, Element, CrystalSystem, SpaceGroup, Dimensionality,
             and one ``<prop>_class`` literal-value type per binned property.

Per material we emit:
  (mat)-[has_formation_energy]->(formation_energy_class:<q>)   quartile bins
  (mat)-[has_bandgap]->(bandgap_class:<metal|narrow|moderate|wide>)
  (mat)-[has_energy_above_hull]->(stability_class:<stable|metastable|unstable>)
  (mat)-[has_density]->(density_class:<q>)
  (mat)-[has_bulk_modulus]->(bulk_modulus_class:<q>)     (where computed)
  (mat)-[has_shear_modulus]->(shear_modulus_class:<q>)   (where computed)
  (mat)-[is_magnetic]->(magnetic_class:<magnetic|nonmagnetic>)
  (mat)-[has_crystal_system]->(crys:<system>)
  (mat)-[has_space_group]->(spg:<symbol>)
  (mat)-[has_dimensionality]->(dim:<label>)
  (mat)-[contains_element]->(elem:<symbol>)              one per element

Continuous-property quartile edges are computed on the FULL 93.9k dataset so
the class boundaries are stable/representative, then materialised only for a
deterministic representative subset (~8k materials -> ~100k triples: a real KG,
not the whole dump).

Outputs (additive; only touches data/{raw,processed}/jarvis_dft/):
  data/processed/jarvis_dft/triples.parquet  (12 cols incl. year, doi)
  data/processed/jarvis_dft/entities.tsv
  data/processed/jarvis_dft/relations.tsv

Run:
    python -m data_pipeline.harvest_jarvis_dft
"""
from __future__ import annotations

import os
import pickle
import random

import numpy as np
import pandas as pd

from data_pipeline.schema import COLUMNS, write_processed  # core 10 cols + writer

# ---------------------------------------------------------------------------
# Paths / constants
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "jarvis_dft")
PROC = os.path.join(DATA_ROOT, "processed", "jarvis_dft")
_PKL = os.path.join(RAW, "dft_3d.pkl")

SOURCE_DOMAIN = "jarvis_dft"
DOI = "10.1016/j.commatsci.2025.114063"   # JARVIS-DFT database citation
YEAR = "2025"

N_SUBSET = 8000        # representative material subset -> ~100k triples
SEED = 42

_NA = {"na", "", "none", "nan", "-", "n/a"}


# ---------------------------------------------------------------------------
# Raw load (download once, reuse cache)
# ---------------------------------------------------------------------------
def _load_raw() -> list:
    os.makedirs(RAW, exist_ok=True)
    if os.path.exists(_PKL) and os.path.getsize(_PKL) > 0:
        print(f"[skip] dft_3d.pkl cached ({os.path.getsize(_PKL)/1e6:.1f} MB)")
        with open(_PKL, "rb") as f:
            return pickle.load(f)
    print("[get ] jarvis.db.figshare.data('dft_3d') ...")
    from jarvis.db.figshare import data  # lazy import (heavy)
    d = data("dft_3d")
    with open(_PKL, "wb") as f:
        pickle.dump(d, f)
    print(f"[done] cached {len(d)} records -> {_PKL}")
    return d


# ---------------------------------------------------------------------------
# Value helpers
# ---------------------------------------------------------------------------
def _num(v):
    """Return float or None for 'na'/blank/non-numeric JARVIS fields."""
    if v is None:
        return None
    if isinstance(v, str):
        if v.strip().lower() in _NA:
            return None
        try:
            v = float(v)
        except ValueError:
            return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if f != f else f  # drop NaN


_QLABELS = ["very-low", "low", "high", "very-high"]


def _quartile_binner(vals: list[float]):
    """Return a fn mapping value -> very-low/low/high/very-high using full-set quartiles."""
    a = np.asarray([x for x in vals if x is not None], dtype=float)
    q1, q2, q3 = np.quantile(a, [0.25, 0.50, 0.75])

    def binner(v):
        if v is None:
            return None
        return (_QLABELS[0] if v < q1 else _QLABELS[1] if v < q2
                else _QLABELS[2] if v < q3 else _QLABELS[3])
    return binner, (q1, q2, q3)


def _bandgap_class(v):
    if v is None:
        return None
    if v <= 0.01:
        return "metal"
    if v < 1.0:
        return "narrow"
    if v < 3.0:
        return "moderate"
    return "wide"


def _stability_class(ehull):
    if ehull is None:
        return None
    if ehull < 0.1:
        return "stable"
    if ehull < 0.5:
        return "metastable"
    return "unstable"


def _magnetic_class(m):
    if m is None:
        return None
    return "magnetic" if abs(m) >= 0.1 else "nonmagnetic"


def _elements(rec) -> list[str]:
    """Element symbols from the 'search' field, e.g. '-As-Cu-Si-Ti'."""
    s = rec.get("search", "") or ""
    return [e for e in s.strip("-").split("-") if e]


def _norm(s: str) -> str:
    return str(s).strip().lower()


# ---------------------------------------------------------------------------
# Build triples
# ---------------------------------------------------------------------------
def build_triples(recs: list) -> pd.DataFrame:
    # --- fit continuous-property bins on the FULL dataset (stable boundaries) ---
    fe_bin, fe_q = _quartile_binner([_num(r.get("formation_energy_peratom")) for r in recs])
    de_bin, de_q = _quartile_binner([_num(r.get("density")) for r in recs])
    bm_bin, bm_q = _quartile_binner([_num(r.get("bulk_modulus_kv")) for r in recs])
    sm_bin, sm_q = _quartile_binner([_num(r.get("shear_modulus_gv")) for r in recs])
    print(f"[bins] formation_energy q={tuple(round(x,3) for x in fe_q)}")
    print(f"[bins] density          q={tuple(round(x,3) for x in de_q)}")
    print(f"[bins] bulk_modulus     q={tuple(round(x,3) for x in bm_q)}")
    print(f"[bins] shear_modulus    q={tuple(round(x,3) for x in sm_q)}")

    # --- deterministic representative subset of materials ---
    idx = list(range(len(recs)))
    random.Random(SEED).shuffle(idx)
    sub = [recs[i] for i in sorted(idx[:min(N_SUBSET, len(recs))])]
    print(f"[subset] {len(sub)} / {len(recs)} materials (seed={SEED})")

    rows: list[tuple] = []

    def emit(hid, htext, rel, rtext, tid, ttext, ttype, prov):
        rows.append((
            hid, rel, tid,
            htext, rtext, ttext,
            "Material", ttype,
            SOURCE_DOMAIN, prov, YEAR, DOI,
        ))

    # (relation_id, relation_text, value-fn, class-type, id-prefix)
    CONT = [
        ("has_formation_energy", "has formation energy",
         lambda r: fe_bin(_num(r.get("formation_energy_peratom"))),
         "formation_energy_class", "formation_energy_class"),
        ("has_density", "has density",
         lambda r: de_bin(_num(r.get("density"))),
         "density_class", "density_class"),
        ("has_bulk_modulus", "has bulk modulus",
         lambda r: bm_bin(_num(r.get("bulk_modulus_kv"))),
         "bulk_modulus_class", "bulk_modulus_class"),
        ("has_shear_modulus", "has shear modulus",
         lambda r: sm_bin(_num(r.get("shear_modulus_gv"))),
         "shear_modulus_class", "shear_modulus_class"),
        ("has_bandgap", "has bandgap",
         lambda r: _bandgap_class(_num(r.get("optb88vdw_bandgap"))),
         "bandgap_class", "bandgap_class"),
        ("has_energy_above_hull", "has energy above hull",
         lambda r: _stability_class(_num(r.get("ehull"))),
         "stability_class", "stability_class"),
        ("is_magnetic", "is magnetic",
         lambda r: _magnetic_class(_num(r.get("magmom_outcar"))),
         "magnetic_class", "magnetic_class"),
    ]

    for r in sub:
        jid = r.get("jid")
        if not jid:
            continue
        formula = str(r.get("formula", jid))
        hid = f"mat:{_norm(jid)}"
        prov = f"jarvis_dft#{jid}"

        # entity-attribute-value (binned) edges
        for rel, rtext, fn, ttype, pref in CONT:
            cls = fn(r)
            if cls is None:
                continue
            emit(hid, formula, rel, rtext, f"{pref}:{cls}", cls, ttype, prov)

        # relational / categorical edges (shared entity nodes)
        crys = r.get("crys")
        if crys and _norm(crys) not in _NA:
            emit(hid, formula, "has_crystal_system", "has crystal system",
                 f"crys:{_norm(crys)}", str(crys), "CrystalSystem", prov)

        spg = r.get("spg_symbol")
        if spg and _norm(spg) not in _NA:
            emit(hid, formula, "has_space_group", "has space group",
                 f"spg:{_norm(spg)}", str(spg), "SpaceGroup", prov)

        dim = r.get("dimensionality")
        if dim and _norm(dim) not in _NA:
            emit(hid, formula, "has_dimensionality", "has dimensionality",
                 f"dim:{_norm(dim)}", str(dim), "Dimensionality", prov)

        for el in _elements(r):
            emit(hid, formula, "contains_element", "contains element",
                 f"elem:{_norm(el)}", el, "Element", prov)

    cols12 = COLUMNS + ["year", "doi"]
    df = pd.DataFrame(rows, columns=cols12)
    df = df.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    return df


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def harvest_jarvis_dft() -> dict:
    recs = _load_raw()
    df = build_triples(recs)

    os.makedirs(PROC, exist_ok=True)
    stats = write_processed(df, PROC)  # writes triples.parquet + entities/relations tsv

    # report
    rel_counts = df["relation_id"].value_counts()
    print(f"[jarvis_dft] triples={stats['n_triples']} "
          f"entities={stats['n_entities']} relations={stats['n_relations']}")
    print("  per-relation edge counts:")
    for rel, n in rel_counts.items():
        print(f"    {rel:24} {n}")
    n_mat = df["head_id"].nunique()
    print(f"  materials={n_mat}  year={YEAR}  doi={DOI}")
    return stats


if __name__ == "__main__":
    harvest_jarvis_dft()
