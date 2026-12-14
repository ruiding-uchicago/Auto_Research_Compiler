"""Phase 0 harvest -- OrbNet Denali off-equilibrium conformer / DFT dataset (id="orbnet_denali").

Source
------
Christensen, Sirumalla, Qiao, O'Connor, Smith, Ding, Bygrave, Anandkumar, Welborn,
Manby, Miller III (2021), "OrbNet Denali: A machine learning potential for biological
and organic chemistry with semi-empirical cost and DFT accuracy", J. Chem. Phys. 155,
204103;  arXiv:2107.00299.

    figshare article : 14883867  "OrbNet Denali Training Data"
    DOI              : 10.6084/m9.figshare.14883867.v2
    files            : denali_labels.tar.gz    (147,009,977 B) -> denali_labels.csv
                       denali_xyz_files.tar.gz (2,793,390,253 B) -> xyz_files/<mol_id>/<sample_id>.xyz

LICENSE -- read from the figshare REST API, not assumed [verified 2026-07-18]:
    GET https://api.figshare.com/v2/articles/14883867
    -> "license": {"value": 1, "name": "CC BY 4.0",
                   "url": "https://creativecommons.org/licenses/by/4.0/"}
CC-BY-4.0 permits redistribution of derived data with attribution.

Download once with:
    mkdir -p data/raw/orbnet_denali && cd data/raw/orbnet_denali
    curl -sSL -o denali_labels.tar.gz    "https://ndownloader.figshare.com/files/28672248"
    curl -sSL -o denali_xyz_files.tar.gz "https://ndownloader.figshare.com/files/28672287"
    tar xzf denali_labels.tar.gz

=============================================================================
CONFORMER AGGREGATION -- harvest conventions section 5.  READ THIS BEFORE EDITING.
=============================================================================
denali_labels.csv has 2,344,594 rows and each row is ONE off-equilibrium
CONFORMER (``sample_id``) of one molecule (``mol_id``); there are 212,905 distinct
mol_ids.  One triple set per conformer would be ~2.3M near-identical molecules --
exactly the fabricated redundancy harvest conventions section 5 forbids.

We therefore emit at the MOLECULE layer:
  * the representative frame of a mol_id is its LOWEST ``dft_energy`` conformer,
    and every property triple is read off that single frame;
  * the other 2,131,689 frames contribute NO triples of their own.  They are read
    only to compute three honest molecule-level aggregates that are undefined for
    a single frame: the conformer count, the DFT conformer energy spread, and the
    RMSD between GFN1-xTB and DFT *relative* conformer energies (i.e. how well the
    semi-empirical method reproduces the DFT conformational landscape).

Composition comes from ONE xyz frame per mol_id (composition is invariant across
a mol_id's conformers), obtained by streaming denali_xyz_files.tar.gz once; the
resulting mol_id -> element-count map is cached at
``data/raw/orbnet_denali/composition.json`` so re-runs skip the 2.8 GB scan.

KG model
--------
Plain triples (unconditional facts about the molecule):
    (Molecule)-[contains_element]->(Element)
    (Molecule)-[has_molecular_formula]->(Formula)
    (Molecule)-[has_heavy_atom_count]->(Bin)
    (Molecule)-[has_formal_charge]->(Class)
    (Molecule)-[in_subset]->(Class)
    (Molecule)-[derived_from_compound]->(Molecule)     # the ChEMBL parent, when the
                                                       # mol_id encodes one
    (Molecule)-[has_conformer_count]->(Bin)
    (Molecule)-[has_conformer_energy_spread]->(Bin)

Energies exist at TWO levels of theory (wB97X-D3/def2-TZVP and GFN1-xTB), i.e. the
same property under different conditions -> REIFIED measurement events per
harvest conventions section 4, never ``has_energy_at_xtb``-style relation ids:
    (Molecule)-[has_measurement]->(Measurement)
    (Measurement)-[measures_property]->(Class)
    (Measurement)-[computed_with_method]->(Class)
    (Measurement)-[has_value_bin]->(Bin)

Binning
-------
QUINTILES over the retained-molecule distribution for the continuous properties
(edges rounded to 3 s.f.); fixed integer brackets for counts.  Total energy is
size-extensive so it is binned PER ATOM.  No raw float is ever a tail.

Size control
------------
All 212,905 molecules are aggregated; triples are emitted for a DETERMINISTIC
UNIFORM subsample of N_MOLECULES (sorted mol_id list, shuffled once with
random.Random(SEED), head taken) -- a uniform sample, not a biased head slice of
the source ordering.

Run:
    python -m data_pipeline.harvest_orbnet_denali
"""
from __future__ import annotations

import json
import os
import random
import re
import tarfile
from collections import Counter

import numpy as np
import pandas as pd

from data_pipeline.kg_build import (Binner, IdMint, KGWriter, count_bin,
                                    hill_formula, slug, verbatim)

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "orbnet_denali")
PROC = os.path.join(DATA_ROOT, "processed", "orbnet_denali")

LABELS = os.path.join(RAW, "denali_labels.csv")
XYZ_TAR = os.path.join(RAW, "denali_xyz_files.tar.gz")
COMP_CACHE = os.path.join(RAW, "composition.json")

SOURCE_DOMAIN = "orbnet_denali"
DOI = "10.6084/m9.figshare.14883867.v2"
YEAR = 2021
SEED = 20260718
N_MOLECULES = 80_000

HARTREE_KCAL = 627.5094740631

DFT_ID, DFT_TXT = "class:wb97x_d3_def2_tzvp", "wB97X-D3/def2-TZVP"
XTB_ID, XTB_TXT = "class:gfn1_xtb", "GFN1-xTB"

_CHEMBL = re.compile(r"(CHEMBL\d+)")


def build_composition(cache: str = COMP_CACHE) -> dict[str, dict[str, int]]:
    """mol_id -> {element: count}, from ONE xyz frame per mol_id.

    Streams the 2.8 GB tarball exactly once and skips every frame of a mol_id
    after the first (composition cannot vary between conformers of a mol_id).
    """
    if os.path.exists(cache):
        return json.load(open(cache))
    if not os.path.exists(XYZ_TAR):
        raise FileNotFoundError(
            f"missing {XYZ_TAR} -- see the download commands in this file's docstring")
    comp: dict[str, dict[str, int]] = {}
    n = 0
    with tarfile.open(XYZ_TAR, "r|gz") as tf:
        for m in tf:
            if not m.isfile() or not m.name.endswith(".xyz"):
                continue
            n += 1
            mol_id = m.name.split("/")[-2]
            if mol_id in comp:
                continue
            fh = tf.extractfile(m)
            if fh is None:
                continue
            lines = fh.read().decode("utf-8", "replace").splitlines()
            try:
                n_at = int(lines[0].strip())
            except (ValueError, IndexError):
                continue
            c: Counter = Counter()
            for ln in lines[2:2 + n_at]:
                p = ln.split()
                if p:
                    c[p[0]] += 1
            if n_at > 0 and sum(c.values()) == n_at:
                comp[mol_id] = dict(c)
            if n % 500_000 == 0:
                print(f"  [xyz] {n:,} frames scanned, {len(comp):,} molecules", flush=True)
    json.dump(comp, open(cache, "w"))
    print(f"[orbnet_denali] composition from {n:,} xyz frames -> {len(comp):,} molecules")
    return comp


def _charge_class(q: int) -> tuple[str, str]:
    if q == 0:
        return "class:formal_charge_neutral", "formal charge 0 (neutral)"
    sign = "plus" if q > 0 else "minus"
    return f"class:formal_charge_{sign}_{abs(q)}", f"formal charge {q:+d}"


def harvest_orbnet_denali() -> None:
    os.makedirs(PROC, exist_ok=True)
    if not os.path.exists(LABELS):
        raise FileNotFoundError(
            f"missing {LABELS} -- see the download commands in this file's docstring")

    comp = build_composition()

    df = pd.read_csv(LABELS, usecols=["sample_id", "subset", "mol_id", "charge",
                                      "dft_energy", "xtb1_energy"])
    n_frames = len(df)
    print(f"[orbnet_denali] frames_in={n_frames:,}  molecules={df.mol_id.nunique():,}")

    # ---- molecule-level aggregation (harvest conventions section 5) -----------------
    agg: dict[str, dict] = {}
    for mol_id, g in df.groupby("mol_id", sort=True):
        e = g["dft_energy"].to_numpy(float)
        ok = np.isfinite(e)
        if not ok.any():
            continue
        i_best = int(np.argmin(np.where(ok, e, np.inf)))
        rec = dict(
            subset=str(g["subset"].iloc[0]),
            charge=int(g["charge"].iloc[i_best]),
            n_conf=int(len(g)),
            spread=float((e[ok].max() - e[ok].min()) * HARTREE_KCAL),
            dft=float(e[i_best]),
            xtb=float(g["xtb1_energy"].to_numpy(float)[i_best]),
        )
        # aggregate that legitimately uses every frame without emitting one each:
        # how well GFN1-xTB reproduces the DFT *relative* conformer energies.
        x = g["xtb1_energy"].to_numpy(float)
        both = np.isfinite(e) & np.isfinite(x)
        if both.sum() >= 3:
            de = (e[both] - e[both].min()) * HARTREE_KCAL
            dx = (x[both] - x[both].min()) * HARTREE_KCAL
            rec["xtb_rmsd"] = float(np.sqrt(np.mean((de - dx) ** 2)))
        agg[str(mol_id)] = rec
    n_mols = len(agg)
    print(f"[orbnet_denali] molecules_out={n_mols:,}  "
          f"frames_dropped={n_frames - n_mols:,} "
          f"(only the lowest-dft_energy frame of each molecule carries triples)")

    # ---- deterministic uniform subsample ------------------------------------
    keys = sorted(agg)
    random.Random(SEED).shuffle(keys)
    keep = [k for k in keys if k in comp][:N_MOLECULES]
    print(f"[orbnet_denali] deterministic uniform subsample: {len(keep):,}/{n_mols:,} "
          f"molecules (sorted, then random.Random({SEED}).shuffle, then head)")

    # ---- bins ---------------------------------------------------------------
    def col(name, fn):
        return np.array([fn(agg[k]) for k in keep if fn(agg[k]) is not None], dtype=float)

    n_atoms = {k: sum(comp[k].values()) for k in keep}
    e_pa = np.concatenate([
        np.array([agg[k]["dft"] / n_atoms[k] for k in keep]),
        np.array([agg[k]["xtb"] / n_atoms[k] for k in keep if np.isfinite(agg[k]["xtb"])]),
    ])
    binners = {
        "energy_per_atom": Binner("energy_per_atom", "hartree_atom", "Ha/atom", e_pa),
        "conformer_energy_spread": Binner("conformer_energy_spread", "kcal_mol", "kcal/mol",
                                          col("spread", lambda r: r["spread"])),
        "xtb_dft_conformer_energy_rmsd": Binner(
            "xtb_dft_conformer_energy_rmsd", "kcal_mol", "kcal/mol",
            col("xtb_rmsd", lambda r: r.get("xtb_rmsd"))),
    }

    # ---- emit ---------------------------------------------------------------
    kg = KGWriter(SOURCE_DOMAIN, year=YEAR, doi=DOI)
    mint = IdMint()
    kg.add_entity(DFT_ID, DFT_TXT, "Class")
    kg.add_entity(XTB_ID, XTB_TXT, "Class")

    for mol_id in keep:
        r = agg[mol_id]
        c = comp[mol_id]
        # mol_id is case-significant ('..._Ammonium' vs '..._ammonium'), so it is
        # kept VERBATIM rather than slugified, and IdMint asserts injectivity.
        m_id = mint.mint("mol", f"denali_{verbatim(mol_id)}", mol_id)
        m_txt = f"OrbNet Denali {mol_id}"
        prov = f"orbnet_denali#{mol_id}"

        for el in sorted(c):
            kg.emit(m_id, m_txt, "Molecule", "contains_element", "contains element",
                    f"elem:{el.lower()}", el, "Element", prov)
        formula = hill_formula(c)
        kg.emit(m_id, m_txt, "Molecule", "has_molecular_formula", "has molecular formula",
                f"formula:{slug(formula)}", formula, "Formula", prov)

        n_heavy = sum(v for k, v in c.items() if k != "H")
        b = count_bin("heavy_atom_count", n_heavy, [0, 10, 20, 30, 45, 60], "atoms")
        kg.emit(m_id, m_txt, "Molecule", "has_heavy_atom_count", "has heavy atom count",
                b[0], b[1], "Bin", prov)

        cid, ctx = _charge_class(r["charge"])
        kg.emit(m_id, m_txt, "Molecule", "has_formal_charge", "has formal charge",
                cid, ctx, "Class", prov)
        kg.emit(m_id, m_txt, "Molecule", "in_subset", "in subset",
                f"class:subset_{slug(r['subset'])}", f"Denali {r['subset']} subset",
                "Class", prov)

        parent = _CHEMBL.search(mol_id)
        if parent:
            kg.emit(m_id, m_txt, "Molecule", "derived_from_compound", "derived from compound",
                    f"mol:chembl_{parent.group(1).lower()}", parent.group(1), "Molecule", prov)

        b = count_bin("conformer_count", r["n_conf"], [1, 2, 5, 10, 20, 50], "frames")
        kg.emit(m_id, m_txt, "Molecule", "has_conformer_count", "has conformer count",
                b[0], b[1], "Bin", prov)
        b = binners["conformer_energy_spread"](r["spread"])
        kg.emit(m_id, m_txt, "Molecule", "has_conformer_energy_spread",
                "has conformer energy spread", b[0], b[1], "Bin", prov)

        # reified: same property (total electronic energy per atom), two methods
        for val, mid, mtx, tag in ((r["dft"], DFT_ID, DFT_TXT, "dft"),
                                   (r["xtb"], XTB_ID, XTB_TXT, "xtb")):
            if not np.isfinite(val):
                continue
            ev = f"meas:denali_{verbatim(mol_id)}_energy_{tag}"
            ev_txt = f"total electronic energy of {mol_id} at {mtx}"
            kg.emit(m_id, m_txt, "Molecule", "has_measurement", "has measurement",
                    ev, ev_txt, "Measurement", prov)
            kg.emit(ev, ev_txt, "Measurement", "measures_property", "measures property",
                    "class:energy_per_atom", "energy per atom", "Class", prov)
            kg.emit(ev, ev_txt, "Measurement", "computed_with_method", "computed with method",
                    mid, mtx, "Class", prov)
            bb = binners["energy_per_atom"](val / n_atoms[mol_id])
            kg.emit(ev, ev_txt, "Measurement", "has_value_bin", "has value bin",
                    bb[0], bb[1], "Bin", prov)

        if "xtb_rmsd" in r:
            ev = f"meas:denali_{verbatim(mol_id)}_xtb_conformer_rmsd"
            ev_txt = f"GFN1-xTB vs DFT relative conformer energy RMSD for {mol_id}"
            kg.emit(m_id, m_txt, "Molecule", "has_measurement", "has measurement",
                    ev, ev_txt, "Measurement", prov)
            kg.emit(ev, ev_txt, "Measurement", "measures_property", "measures property",
                    "class:xtb_dft_conformer_energy_rmsd",
                    "xTB vs DFT conformer energy RMSD", "Class", prov)
            kg.emit(ev, ev_txt, "Measurement", "computed_with_method", "computed with method",
                    XTB_ID, XTB_TXT, "Class", prov)
            bb = binners["xtb_dft_conformer_energy_rmsd"](r["xtb_rmsd"])
            kg.emit(ev, ev_txt, "Measurement", "has_value_bin", "has value bin",
                    bb[0], bb[1], "Bin", prov)

    kg.write(PROC)
    for p, b in binners.items():
        print(f"  bins {p}: {b.edges} ({b.unit_text})")


if __name__ == "__main__":
    harvest_orbnet_denali()
