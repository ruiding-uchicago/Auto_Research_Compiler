"""Phase 0 harvest -- QM9 quantum-chemistry KG (id="qm9").

Source
------
Ramakrishnan, Dral, Rupp, von Lilienfeld (2014), "Quantum chemistry structures and
properties of 134 kilo molecules", Sci. Data 1:140022.
  collection DOI : 10.6084/m9.figshare.c.978904
  article  DOI   : 10.6084/m9.figshare.978904_D12  ("Data for 133885 GDB-9 molecules")
  LICENSE        : CC0 1.0  (figshare API  license.name == "CC0",
                   https://creativecommons.org/publicdomain/zero/1.0/)   [verified 2026-07-18]

We consume the widely-mirrored MoleculeNet packaging of exactly that dataset, which
ships the structures and the 19 properties as two aligned files:
    https://deepchemdata.s3-us-west-1.amazonaws.com/datasets/gdb9.tar.gz   (44.9 MB)
      -> gdb9.sdf       133,885 B3LYP/6-31G(2df,p) relaxed geometries (OEChem SDF)
      -> gdb9.sdf.csv   mol_id + 19 computed properties

Download once with:
    curl -sSL -o data/raw/qm9/gdb9.tar.gz \
      "https://deepchemdata.s3-us-west-1.amazonaws.com/datasets/gdb9.tar.gz"
    tar xzf data/raw/qm9/gdb9.tar.gz -C data/raw/qm9/

Conformers
----------
QM9 stores exactly ONE relaxed (equilibrium) geometry per molecule, so there is no
trajectory/conformer aggregation to do here -- the molecule layer IS the data layer.
(qm7x / spice / transition1x, which DO carry many conformers per molecule, aggregate.)

KG model
--------
Structural facts (unconditional -> plain triples):
    (Molecule)-[contains_element]->(Element)
    (Molecule)-[has_molecular_formula]->(Formula)
    (Molecule)-[has_bond_type]->(BondType)
    (Molecule)-[has_heavy_atom_count]->(Bin)

Electronic/structural properties (single fixed level of theory for the whole dataset,
so the condition is KG-level metadata, not per-triple -> plain triples to Bin):
    has_dipole_moment, has_polarizability, has_homo_energy, has_lumo_energy,
    has_homo_lumo_gap, has_electronic_spatial_extent, has_zero_point_energy

Thermochemistry (SAME property evaluated at DIFFERENT temperatures / thermodynamic
potentials -> REIFIED measurement events, per harvest conventions section 4):
    (Molecule)-[has_measurement]->(Measurement)
    (Measurement)-[measures_property]->(Class)
    (Measurement)-[has_value_bin]->(Bin)
    (Measurement)-[at_temperature_bin]->(Bin)
    (Measurement)-[computed_with_method]->(Class)

Binning
-------
Every continuous property is binned into QUINTILES (5 bins) computed over the FULL
133,885-molecule distribution, with edges rounded to 3 significant figures for
readable labels. No raw floats are ever emitted as tails.

Size control
------------
All 133,885 molecules are parsed and used to fit the bin edges. Triples are then
emitted for a DETERMINISTIC subsample of N_MOLECULES molecules (seed SEED, sorted
mol_id list shuffled once) so the KG lands ~1.4M triples, under the ~2M cap.

Run:
    python -m data_pipeline.harvest_qm9
"""
from __future__ import annotations

import os
import random
import re
from collections import Counter

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "qm9")
PROC = os.path.join(DATA_ROOT, "processed", "qm9")

SDF = os.path.join(RAW, "gdb9.sdf")
CSV = os.path.join(RAW, "gdb9.sdf.csv")

SOURCE_DOMAIN = "qm9"
DOI = "10.6084/m9.figshare.c.978904"
YEAR = 2014
SEED = 20260718
N_MOLECULES = 40_000
N_BINS = 5  # quintiles

HARTREE_EV = 27.211386245988
METHOD_ID = "class:b3lyp_6_31g_2df_p"
METHOD_TEXT = "B3LYP/6-31G(2df,p)"

BOND_TYPES = {1: "single", 2: "double", 3: "triple", 4: "aromatic"}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _slug(text: str) -> str:
    t = str(text).strip().lower()
    t = re.sub(r"[^a-z0-9]+", "_", t)
    return t.strip("_")


def _num_tok(x: float) -> str:
    """Format a bin edge into an id-safe token: -0.5 -> m0p5, 1.45 -> 1p45."""
    s = f"{x:g}"
    return s.replace("-", "m").replace(".", "p")


def _sig3(x: float) -> float:
    if x == 0 or not np.isfinite(x):
        return 0.0
    return float(f"{x:.3g}")


class Binner:
    """Quintile binner fitted on the full dataset; emits (bin_id, bin_text)."""

    def __init__(self, prop: str, unit_id: str, unit_text: str, values: np.ndarray):
        self.prop = prop
        self.unit_id = unit_id
        self.unit_text = unit_text
        qs = np.percentile(values, np.linspace(0, 100, N_BINS + 1)[1:-1])
        edges = sorted({_sig3(q) for q in qs})
        self.edges = edges  # interior edges, ascending

    def __call__(self, v: float):
        i = int(np.searchsorted(self.edges, v, side="right"))
        lo = self.edges[i - 1] if i > 0 else None
        hi = self.edges[i] if i < len(self.edges) else None
        if lo is None:
            bid = f"bin:{self.prop}_lt_{_num_tok(hi)}_{self.unit_id}"
            btx = f"{self.prop.replace('_', ' ')} < {hi:g} {self.unit_text}"
        elif hi is None:
            bid = f"bin:{self.prop}_gt_{_num_tok(lo)}_{self.unit_id}"
            btx = f"{self.prop.replace('_', ' ')} > {lo:g} {self.unit_text}"
        else:
            bid = f"bin:{self.prop}_{_num_tok(lo)}_{_num_tok(hi)}_{self.unit_id}"
            btx = f"{self.prop.replace('_', ' ')} {lo:g} to {hi:g} {self.unit_text}"
        return bid, btx


def _hill_formula(counts: Counter) -> str:
    out = ""
    for el in ("C", "H"):
        if counts.get(el):
            out += el + (str(counts[el]) if counts[el] > 1 else "")
    for el in sorted(k for k in counts if k not in ("C", "H")):
        out += el + (str(counts[el]) if counts[el] > 1 else "")
    return out


def parse_sdf(path: str) -> dict[str, dict]:
    """Return {mol_id: {elements: Counter, bonds: set[str], n_heavy: int}}."""
    mols: dict[str, dict] = {}
    with open(path, "r", errors="replace") as fh:
        lines = fh.read().split("\n")
    i, n = 0, len(lines)
    while i < n:
        title = lines[i].strip()
        if not title:
            i += 1
            continue
        # counts line is the 4th line of a V2000 record
        counts_line = lines[i + 3] if i + 3 < n else ""
        try:
            n_atoms = int(counts_line[0:3])
            n_bonds = int(counts_line[3:6])
        except ValueError:
            # not a record start; skip to next delimiter
            while i < n and lines[i].strip() != "$$$$":
                i += 1
            i += 1
            continue
        a0 = i + 4
        elements: Counter = Counter()
        for k in range(n_atoms):
            parts = lines[a0 + k].split()
            if len(parts) >= 4:
                elements[parts[3]] += 1
        b0 = a0 + n_atoms
        bonds: set[str] = set()
        for k in range(n_bonds):
            ln = lines[b0 + k]
            try:
                bt = int(ln[6:9])
            except ValueError:
                continue
            if bt in BOND_TYPES:
                bonds.add(BOND_TYPES[bt])
        mols[title] = dict(
            elements=elements,
            bonds=bonds,
            n_heavy=sum(v for e, v in elements.items() if e != "H"),
        )
        while i < n and lines[i].strip() != "$$$$":
            i += 1
        i += 1
    return mols


# ---------------------------------------------------------------------------
# harvest
# ---------------------------------------------------------------------------
def harvest_qm9() -> None:
    os.makedirs(PROC, exist_ok=True)
    for p in (SDF, CSV):
        if not os.path.exists(p):
            raise FileNotFoundError(f"missing {p} -- see the download command in this file's docstring")

    df = pd.read_csv(CSV)
    sdf = parse_sdf(SDF)
    df = df[df.mol_id.isin(sdf)].reset_index(drop=True)
    print(f"[qm9] csv rows with a matching SDF record: {len(df)}")

    # unit conversions --------------------------------------------------------
    df["homo_ev"] = df["homo"] * HARTREE_EV
    df["lumo_ev"] = df["lumo"] * HARTREE_EV
    df["gap_ev"] = df["gap"] * HARTREE_EV
    df["zpve_ev"] = df["zpve"] * HARTREE_EV

    # plain (unconditional) properties ---------------------------------------
    PLAIN = [
        # (csv col, relation_id,                  property slug,             unit id, unit text)
        ("mu", "has_dipole_moment", "dipole_moment", "debye", "D"),
        ("alpha", "has_polarizability", "polarizability", "bohr3", "Bohr^3"),
        ("homo_ev", "has_homo_energy", "homo_energy", "ev", "eV"),
        ("lumo_ev", "has_lumo_energy", "lumo_energy", "ev", "eV"),
        ("gap_ev", "has_homo_lumo_gap", "homo_lumo_gap", "ev", "eV"),
        ("r2", "has_electronic_spatial_extent", "electronic_spatial_extent", "bohr2", "Bohr^2"),
        ("zpve_ev", "has_zero_point_energy", "zero_point_energy", "ev", "eV"),
    ]
    # reified thermochemistry: same molecule, different T / thermodynamic potential
    THERMO = [
        # (csv col, property slug,            property text,                 unit id,    unit text,   T id,  T text)
        ("u0_atom", "atomization_energy", "atomization energy", "kcal_mol", "kcal/mol", "0_k", "0 K"),
        ("h298_atom", "atomization_enthalpy", "atomization enthalpy", "kcal_mol", "kcal/mol", "298_k", "298.15 K"),
        ("g298_atom", "atomization_free_energy", "atomization free energy", "kcal_mol", "kcal/mol", "298_k", "298.15 K"),
        ("cv", "heat_capacity", "heat capacity", "cal_mol_k", "cal/mol/K", "298_k", "298.15 K"),
    ]

    binners = {}
    for col, _rid, prop, uid, utx in PLAIN:
        binners[col] = Binner(prop, uid, utx, df[col].to_numpy(float))
    for col, prop, _ptx, uid, utx, _ti, _tt in THERMO:
        binners[col] = Binner(prop, uid, utx, df[col].to_numpy(float))

    # deterministic molecule subsample ---------------------------------------
    all_ids = sorted(df.mol_id.tolist())
    rng = random.Random(SEED)
    rng.shuffle(all_ids)
    keep = set(all_ids[:N_MOLECULES])
    sub = df[df.mol_id.isin(keep)].reset_index(drop=True)
    print(f"[qm9] emitting triples for {len(sub)} molecules (seed={SEED})")

    rows: list[tuple] = []
    ent: dict[str, tuple[str, str]] = {}
    rels: dict[str, str] = {}

    def add_ent(eid, text, etype):
        ent.setdefault(eid, (text, etype))

    def emit(h_id, h_txt, h_ty, rid, rtxt, t_id, t_txt, t_ty, prov):
        add_ent(h_id, h_txt, h_ty)
        add_ent(t_id, t_txt, t_ty)
        rels.setdefault(rid, rtxt)
        rows.append((h_id, rid, t_id, h_txt, rtxt, t_txt, h_ty, t_ty,
                     SOURCE_DOMAIN, prov, YEAR, DOI))

    add_ent(METHOD_ID, METHOD_TEXT, "Class")

    # heavy-atom-count bins: QM9 spans 1..9 heavy atoms -> 3 physical buckets
    def heavy_bin(n: int):
        if n <= 3:
            return "bin:heavy_atom_count_1_3_atoms", "heavy atom count 1 to 3 atoms"
        if n <= 6:
            return "bin:heavy_atom_count_4_6_atoms", "heavy atom count 4 to 6 atoms"
        return "bin:heavy_atom_count_7_9_atoms", "heavy atom count 7 to 9 atoms"

    for rec in sub.itertuples(index=False):
        mid = rec.mol_id
        s = sdf[mid]
        h_id = f"mol:qm9_{_slug(mid)}"
        h_txt = f"QM9 {mid}"
        prov = f"qm9#{mid}"

        for el, _c in sorted(s["elements"].items()):
            emit(h_id, h_txt, "Molecule", "contains_element", "contains element",
                 f"elem:{el.lower()}", el, "Element", prov)

        formula = _hill_formula(s["elements"])
        if formula:
            emit(h_id, h_txt, "Molecule", "has_molecular_formula", "has molecular formula",
                 f"formula:{_slug(formula)}", formula, "Formula", prov)

        for bt in sorted(s["bonds"]):
            emit(h_id, h_txt, "Molecule", "has_bond_type", "has bond type",
                 f"class:bond_{bt}", f"{bt} bond", "BondType", prov)

        bid, btx = heavy_bin(s["n_heavy"])
        emit(h_id, h_txt, "Molecule", "has_heavy_atom_count", "has heavy atom count",
             bid, btx, "Bin", prov)

        for col, rid, prop, _uid, _utx in PLAIN:
            v = getattr(rec, col)
            if pd.isna(v):
                continue
            bid, btx = binners[col](float(v))
            emit(h_id, h_txt, "Molecule", rid, rid.replace("_", " "),
                 bid, btx, "Bin", prov)

        for col, prop, ptx, _uid, _utx, tid, ttx in THERMO:
            v = getattr(rec, col)
            if pd.isna(v):
                continue
            m_id = f"meas:qm9_{_slug(mid)}_{prop}_{tid}"
            m_txt = f"QM9 {mid} {ptx} at {ttx}"
            emit(h_id, h_txt, "Molecule", "has_measurement", "has measurement",
                 m_id, m_txt, "Measurement", prov)
            emit(m_id, m_txt, "Measurement", "measures_property", "measures property",
                 f"class:{prop}", ptx, "Class", prov)
            bid, btx = binners[col](float(v))
            emit(m_id, m_txt, "Measurement", "has_value_bin", "has value bin",
                 bid, btx, "Bin", prov)
            emit(m_id, m_txt, "Measurement", "at_temperature_bin", "at temperature bin",
                 f"bin:temperature_{tid}", ttx, "Bin", prov)
            emit(m_id, m_txt, "Measurement", "computed_with_method", "computed with method",
                 METHOD_ID, METHOD_TEXT, "Class", prov)

    cols = ["head_id", "relation_id", "tail_id", "head_text", "relation_text", "tail_text",
            "head_type", "tail_type", "source_domain", "provenance", "year", "doi"]
    out = pd.DataFrame(rows, columns=cols)
    out = out.drop_duplicates().reset_index(drop=True)
    out["year"] = out["year"].astype("int64")
    out.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)

    pd.DataFrame([(k, v[0], v[1]) for k, v in ent.items()],
                 columns=["id", "text", "type"]).sort_values("id").to_csv(
        os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    pd.DataFrame(sorted(rels.items()), columns=["relation_id", "relation_text"]).to_csv(
        os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[qm9] triples={len(out):,} entities={len(ent):,} relations={len(rels)}")
    print(out.relation_id.value_counts().to_string())
    for col, _rid, prop, _uid, utx in PLAIN:
        print(f"  bins {prop}: {binners[col].edges} ({utx})")


if __name__ == "__main__":
    harvest_qm9()
