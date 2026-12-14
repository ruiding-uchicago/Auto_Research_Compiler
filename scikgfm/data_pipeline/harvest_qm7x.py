"""Phase 0 harvest -- QM7-X quantum-chemistry KG (id="qm7x").

Source
------
Hoja, Medrano Sandonas, Ernst, Vazquez-Mayagoitia, DiStasio, Tkatchenko (2021),
"QM7-X: A comprehensive dataset of quantum-mechanical properties spanning the
chemical space of small organic molecules", Sci. Data 8:43.
  dataset DOI : 10.5281/zenodo.4288677
  paper   DOI : 10.1038/s41597-021-00812-2
  LICENSE     : CC-BY-4.0  (Zenodo API  metadata.license.id == "cc-by-4.0")  [verified 2026-07-18]

Files (8 xz-compressed HDF5 shards, 9.6 GB compressed):
    https://zenodo.org/records/4288677/files/{1000..8000}.xz
    https://zenodo.org/records/4288677/files/DupMols.dat
    https://zenodo.org/records/4288677/files/README.txt
Download once with:
    for f in 1000 2000 3000 4000 5000 6000 7000 8000 DupMols.dat README.txt; do
      curl -sSL -o data/raw/qm7x/$f \
        "https://zenodo.org/records/4288677/files/$f?download=1"; done
The decompressed HDF5 is ~50 GB, so the payload is NOT committed; this script
decompresses one shard at a time and (with --purge) deletes it after scanning.

CONFORMER AGGREGATION LAYER  (harvest conventions section 5)
-----------------------------------------------------
QM7-X ships ~4.2M structures: for every equilibrium conformer it also stores 100
non-equilibrium DISPLACED structures ('Geom-m<r>-i<s>-c<t>-d1..d100').  Emitting a
triple per structure would be ~4M near-duplicate rows, so we use ONLY the
EQUILIBRIUM layer:

  * we keep only idconf ending in '-opt'  (DFTB3+MBD optimized geometries);
    all '-d*' displaced structures are dropped outright;
  * the label 'Geom-m<r>-i<s>-c<t>-opt' means r = constitutional isomer (SMILES),
    s = stereoisomer, t = (meta)stable conformer.  s indexes genuinely DIFFERENT
    molecules, t indexes conformers of the SAME molecule, so we define
        molecule := (r, s)
    and represent it by its LOWEST-ePBE0+MBD '-opt' conformer (the global energy
    minimum among that molecule's optimized conformers).  One node, one value set.
  * the number of '-opt' conformers found for a molecule is itself kept as a
    binned 'conformational flexibility' feature, so the aggregation is recorded
    in the graph rather than silently discarded.
  * duplicated equilibrium structures listed in DupMols.dat are excluded, as the
    dataset README instructs.

KG model
--------
    (Molecule)-[contains_element]->(Element)
    (Molecule)-[has_molecular_formula]->(Formula)
    (Molecule)-[has_heavy_atom_count]->(Bin)
    (Molecule)-[has_conformer_count]->(Bin)
    (Molecule)-[has_atomization_energy|has_homo_energy|has_lumo_energy|
                has_homo_lumo_gap|has_dipole_moment|has_polarizability|
                has_c6_coefficient]->(Bin)
Total energy is reported by QM7-X at TWO different levels of theory, so it is a
method-conditioned quantity and is REIFIED (harvest conventions section 4):
    (Molecule)-[has_measurement]->(Measurement)
    (Measurement)-[measures_property]->(Class)      # total energy
    (Measurement)-[has_value_bin]->(Bin)
    (Measurement)-[computed_with_method]->(Class)   # PBE0+MBD | DFTB+MBD

Binning
-------
Quintiles (5 bins) over the full set of retained molecules, edges rounded to 3
significant figures. No raw floats are emitted as tails.

Run:
    python -m data_pipeline.harvest_qm7x [--purge]
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from collections import Counter

import h5py
import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "qm7x")
PROC = os.path.join(DATA_ROOT, "processed", "qm7x")

SOURCE_DOMAIN = "qm7x"
DOI = "10.5281/zenodo.4288677"
YEAR = 2021
N_BINS = 5
SHARDS = ["1000", "2000", "3000", "4000", "5000", "6000", "7000", "8000"]

Z2SYM = {1: "H", 6: "C", 7: "N", 8: "O", 16: "S", 17: "Cl"}

PLAIN = [
    # (hdf5 key, relation_id,               property slug,        unit id,   unit text)
    ("eAT", "has_atomization_energy", "atomization_energy", "ev", "eV"),
    ("eH", "has_homo_energy", "homo_energy", "ev", "eV"),
    ("eL", "has_lumo_energy", "lumo_energy", "ev", "eV"),
    ("HLgap", "has_homo_lumo_gap", "homo_lumo_gap", "ev", "eV"),
    ("DIP", "has_dipole_moment", "dipole_moment", "e_ang", "e.Ang"),
    ("mPOL", "has_polarizability", "polarizability", "bohr3", "Bohr^3"),
    ("mC6", "has_c6_coefficient", "c6_coefficient", "ha_bohr6", "Ha.Bohr^6"),
]
METHODS = [
    # (hdf5 key,     method id,             method text)
    ("ePBE0+MBD", "class:pbe0_mbd", "PBE0+MBD"),
    ("eDFTB+MBD", "class:dftb_mbd", "DFTB+MBD"),
]

_CONF_RE = re.compile(r"^Geom-m(\d+)-i(\d+)-c(\d+)-opt$")


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text).strip().lower()).strip("_")


def _num_tok(x: float) -> str:
    return f"{x:g}".replace("-", "m").replace(".", "p")


def _sig3(x: float) -> float:
    if x == 0 or not np.isfinite(x):
        return 0.0
    return float(f"{x:.3g}")


class Binner:
    def __init__(self, prop, unit_id, unit_text, values):
        self.prop, self.unit_id, self.unit_text = prop, unit_id, unit_text
        qs = np.percentile(np.asarray(values, float), np.linspace(0, 100, N_BINS + 1)[1:-1])
        self.edges = sorted({_sig3(q) for q in qs})

    def __call__(self, v):
        i = int(np.searchsorted(self.edges, v, side="right"))
        lo = self.edges[i - 1] if i > 0 else None
        hi = self.edges[i] if i < len(self.edges) else None
        name = self.prop.replace("_", " ")
        if lo is None:
            return (f"bin:{self.prop}_lt_{_num_tok(hi)}_{self.unit_id}",
                    f"{name} < {hi:g} {self.unit_text}")
        if hi is None:
            return (f"bin:{self.prop}_gt_{_num_tok(lo)}_{self.unit_id}",
                    f"{name} > {lo:g} {self.unit_text}")
        return (f"bin:{self.prop}_{_num_tok(lo)}_{_num_tok(hi)}_{self.unit_id}",
                f"{name} {lo:g} to {hi:g} {self.unit_text}")


def _hill(counts: Counter) -> str:
    out = ""
    for el in ("C", "H"):
        if counts.get(el):
            out += el + (str(counts[el]) if counts[el] > 1 else "")
    for el in sorted(k for k in counts if k not in ("C", "H")):
        out += el + (str(counts[el]) if counts[el] > 1 else "")
    return out


def _ensure_hdf5(shard: str, purge_xz: bool = False) -> str | None:
    """Decompress <shard>.xz -> <shard>.hdf5 on demand.

    The decompressed corpus is ~50 GB, so shards are expanded one at a time.
    --purge-xz additionally drops the .xz once expanded (for low-disk machines);
    the payload is re-downloadable from the URL in this file's docstring.
    """
    h5 = os.path.join(RAW, f"{shard}.hdf5")
    xz = os.path.join(RAW, f"{shard}.xz")
    if os.path.exists(h5):
        return h5
    if not os.path.exists(xz):
        return None
    print(f"  decompressing {shard}.xz ...", flush=True)
    with open(h5, "wb") as out:
        subprocess.run(["xz", "-dkc", xz], stdout=out, check=True)
    if purge_xz:
        os.remove(xz)
    return h5


def scan_shard(path: str, dup: set[str]) -> dict[tuple[str, str], dict]:
    """molecule key (idmol, stereoisomer) -> record of its lowest-energy opt conformer."""
    best: dict[tuple[str, str], dict] = {}
    with h5py.File(path, "r") as f:
        for idmol in f.keys():
            g = f[idmol]
            for idconf in g.keys():
                m = _CONF_RE.match(idconf)
                if not m or idconf in dup:
                    continue  # displaced structure, or a known duplicate
                r, s, _t = m.groups()
                c = g[idconf]
                try:
                    e_tot = float(np.asarray(c["ePBE0+MBD"]).ravel()[0])
                except Exception:
                    continue
                key = (r, s)
                slot = best.get(key)
                if slot is not None:
                    slot["n_conf"] += 1
                    if e_tot >= slot["e_tot"]:
                        continue
                    n_conf = slot["n_conf"]
                else:
                    n_conf = 1
                z = np.asarray(c["atNUM"]).ravel().astype(int)
                elements = Counter(Z2SYM.get(int(v), f"Z{int(v)}") for v in z)
                rec = dict(
                    e_tot=e_tot, n_conf=n_conf, idconf=idconf,
                    elements=elements,
                    n_heavy=int(sum(v for e, v in elements.items() if e != "H")),
                )
                for k, *_ in PLAIN:
                    rec[k] = float(np.asarray(c[k]).ravel()[0])
                for k, *_ in METHODS:
                    rec[k] = float(np.asarray(c[k]).ravel()[0])
                best[key] = rec
    return best


def harvest_qm7x(purge: bool = False, purge_xz: bool = False) -> None:
    os.makedirs(PROC, exist_ok=True)
    dup_path = os.path.join(RAW, "DupMols.dat")
    dup = set()
    if os.path.exists(dup_path):
        with open(dup_path) as fh:
            dup = {ln.strip() for ln in fh if ln.strip()}
    print(f"[qm7x] excluding {len(dup)} duplicated equilibrium structures (DupMols.dat)")

    mols: dict[tuple[str, str], dict] = {}
    used_shards = []
    for shard in SHARDS:
        h5 = _ensure_hdf5(shard, purge_xz)
        if h5 is None:
            print(f"  shard {shard}: MISSING, skipped")
            continue
        got = scan_shard(h5, dup)
        # keys are globally unique (idmol is unique across shards)
        mols.update(got)
        used_shards.append(shard)
        print(f"  shard {shard}: {len(got)} molecules (running total {len(mols)})", flush=True)
        if purge:
            os.remove(h5)
    if not mols:
        raise RuntimeError("no QM7-X shards found -- see the download command in the docstring")
    print(f"[qm7x] shards used: {used_shards}")

    keys = sorted(mols.keys(), key=lambda k: (int(k[0]), int(k[1])))
    binners = {k: Binner(prop, uid, utx, [mols[x][k] for x in keys])
               for k, _rid, prop, uid, utx in PLAIN}
    binners.update({k: Binner("total_energy", "ev", "eV", [mols[x][k] for x in keys])
                    for k, _mid, _mtx in METHODS})

    rows, ent, rels = [], {}, {}

    def add_ent(eid, text, etype):
        ent.setdefault(eid, (text, etype))

    def emit(h_id, h_txt, h_ty, rid, rtxt, t_id, t_txt, t_ty, prov):
        add_ent(h_id, h_txt, h_ty)
        add_ent(t_id, t_txt, t_ty)
        rels.setdefault(rid, rtxt)
        rows.append((h_id, rid, t_id, h_txt, rtxt, t_txt, h_ty, t_ty,
                     SOURCE_DOMAIN, prov, YEAR, DOI))

    def heavy_bin(n):
        if n <= 3:
            return "bin:heavy_atom_count_1_3_atoms", "heavy atom count 1 to 3 atoms"
        if n <= 5:
            return "bin:heavy_atom_count_4_5_atoms", "heavy atom count 4 to 5 atoms"
        return "bin:heavy_atom_count_6_7_atoms", "heavy atom count 6 to 7 atoms"

    def conf_bin(n):
        if n == 1:
            return "bin:conformer_count_1_1_conformers", "conformer count 1 conformer"
        if n <= 3:
            return "bin:conformer_count_2_3_conformers", "conformer count 2 to 3 conformers"
        if n <= 9:
            return "bin:conformer_count_4_9_conformers", "conformer count 4 to 9 conformers"
        return "bin:conformer_count_gt_10_conformers", "conformer count 10 or more conformers"

    for key in keys:
        rec = mols[key]
        r, s = key
        h_id = f"mol:qm7x_m{r}_i{s}"
        h_txt = f"QM7-X molecule m{r}-i{s}"
        prov = f"qm7x#{rec['idconf']}"

        for el in sorted(rec["elements"]):
            emit(h_id, h_txt, "Molecule", "contains_element", "contains element",
                 f"elem:{el.lower()}", el, "Element", prov)
        formula = _hill(rec["elements"])
        if formula:
            emit(h_id, h_txt, "Molecule", "has_molecular_formula", "has molecular formula",
                 f"formula:{_slug(formula)}", formula, "Formula", prov)
        bid, btx = heavy_bin(rec["n_heavy"])
        emit(h_id, h_txt, "Molecule", "has_heavy_atom_count", "has heavy atom count",
             bid, btx, "Bin", prov)
        bid, btx = conf_bin(rec["n_conf"])
        emit(h_id, h_txt, "Molecule", "has_conformer_count", "has conformer count",
             bid, btx, "Bin", prov)

        for k, rid, _prop, _uid, _utx in PLAIN:
            bid, btx = binners[k](rec[k])
            emit(h_id, h_txt, "Molecule", rid, rid.replace("_", " "), bid, btx, "Bin", prov)

        for k, mid, mtx in METHODS:
            m_id = f"meas:qm7x_m{r}_i{s}_total_energy_{_slug(mtx)}"
            m_txt = f"QM7-X m{r}-i{s} total energy ({mtx})"
            emit(h_id, h_txt, "Molecule", "has_measurement", "has measurement",
                 m_id, m_txt, "Measurement", prov)
            emit(m_id, m_txt, "Measurement", "measures_property", "measures property",
                 "class:total_energy", "total energy", "Class", prov)
            bid, btx = binners[k](rec[k])
            emit(m_id, m_txt, "Measurement", "has_value_bin", "has value bin",
                 bid, btx, "Bin", prov)
            emit(m_id, m_txt, "Measurement", "computed_with_method", "computed with method",
                 mid, mtx, "Class", prov)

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

    print(f"[qm7x] molecules={len(keys):,} triples={len(out):,} "
          f"entities={len(ent):,} relations={len(rels)}")
    print(out.relation_id.value_counts().to_string())
    for k, _rid, prop, _uid, utx in PLAIN:
        print(f"  bins {prop}: {binners[k].edges} ({utx})")


if __name__ == "__main__":
    harvest_qm7x(purge="--purge" in sys.argv, purge_xz="--purge-xz" in sys.argv)
