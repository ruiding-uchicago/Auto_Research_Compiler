"""Phase 0 harvest -- QMugs drug-like-molecule quantum-chemistry KG (id="qmugs").

Source
------
Isert, Atz, Jimenez-Luna, Schneider (2022), "QMugs, quantum mechanical properties of
drug-like molecules", Sci. Data 9:273.
  dataset DOI : 10.3929/ethz-b-000482129 (ETH Research Collection)
  paper   DOI : 10.1038/s41597-022-01390-7
  LICENSE     : CC-BY-SA-3.0  -- ShareAlike, so it ships as a SHAREALIKE-encumbered layer.
                Verified two ways [2026-07-18]:
                  * DSpace REST metadata for handle 20.500.11850/482129:
                      dc.rights.license = "Creative Commons Attribution-ShareAlike 3.0 Unported"
                      dc.rights.uri     = "http://creativecommons.org/licenses/by-sa/3.0/"
                  * the distribution's own LICENSE file, first lines:
                      "Creative Commons / Attribution-ShareAlike 3.0 Unported"
                and REQUIRED_ATTRIBUTION: "Under the -BY clause, we request attribution
                for subsequent use of QMugs."
  UPSTREAM    : QMugs molecules are taken from ChEMBL 27 (which is itself CC-BY-SA-3.0);
                the ChEMBL id is preserved as the molecule identity, and the KG records
                the provenance explicitly via (Molecule)-[has_source_database]->(ChEMBL 27).

Data used
---------
Only 'summary.csv' (2.03 GB) from the libdrive share:
    curl -sSL -u "X5vOBNSITAG5vzM:" -o data/raw/qmugs/summary.csv \
      "https://libdrive.ethz.ch/public.php/webdav/summary.csv"
It holds per-conformer structural descriptors plus GFN2-xTB and DFT (wB97X-D/def2-SVP)
properties for all ~2M conformers of ~665k molecules. The 7 TB of wavefunctions and the
structure SDFs are NOT needed for a KG and are not downloaded.

CONFORMER AGGREGATION LAYER  (harvest conventions section 5)
-------------------------------------------------------
QMugs stores up to ~3 conformers per molecule (~2M conformer rows for ~665k molecules).
Emitting per-conformer triples would produce near-duplicate rows, since conformers of one
molecule share every structural descriptor and differ only slightly in energy. We
therefore aggregate to the MOLECULE layer: each ChEMBL id becomes ONE node, represented
by its LOWEST-GFN2_TOTAL_ENERGY conformer (the most stable optimized geometry). The
conformer count is retained as a binned feature so the aggregation is visible in the KG.

Size control
------------
~665k molecules x ~35 triples would be ~23M triples, far over the ~2M cap, so triples are
emitted for a DETERMINISTIC subsample of N_MOLECULES molecules: the sorted list of ChEMBL
ids is shuffled once with random.Random(SEED) and truncated. Bin edges are fitted on the
FULL molecule set, so the bins stay representative of all of QMugs.

KG model
--------
    (Molecule)-[has_source_database]->(class:chembl_27)
    (Molecule)-[contains_element]->(Element)          # parsed from the SMILES
    (Molecule)-[has_conformer_count]->(Bin)
    (Molecule)-[has_molecular_weight|has_heavy_atom_count|has_ring_count|
                has_rotatable_bond_count|has_hbond_donor_count|
                has_hbond_acceptor_count|has_stereocenter_count]->(Bin)
Every quantum property in QMugs is reported at TWO levels of theory (GFN2-xTB and
wB97X-D/def2-SVP), i.e. the value is method-conditioned, so those are REIFIED
(harvest conventions section 4) instead of becoming has_gfn2_* / has_dft_* relation pairs:
    (Molecule)-[has_measurement]->(Measurement)
    (Measurement)-[measures_property]->(Class)        # formation energy | dipole | gap
    (Measurement)-[has_value_bin]->(Bin)
    (Measurement)-[computed_with_method]->(Class)     # GFN2-xTB | wB97X-D/def2-SVP

Binning
-------
Quintiles (5 bins) over the full molecule set for continuous quantities, edges rounded to
3 significant figures; small-count descriptors use physical integer buckets. No raw floats
are emitted as tails.

Run:
    python -m data_pipeline.harvest_qmugs
"""
from __future__ import annotations

import os
import random
import re

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "qmugs")
PROC = os.path.join(DATA_ROOT, "processed", "qmugs")
CSV = os.path.join(RAW, "summary.csv")

SOURCE_DOMAIN = "qmugs"
DOI = "10.3929/ethz-b-000482129"
YEAR = 2022
SEED = 20260718
N_MOLECULES = 30_000
N_BINS = 5

HARTREE_EV = 27.211386245988

USECOLS = [
    "chembl_id", "conf_id", "smiles", "mw", "heavy_atoms", "rings",
    "rotatable_bonds", "stereocenters", "hbond_acceptors", "hbond_donors",
    "GFN2_TOTAL_ENERGY", "GFN2_FORMATION_ENERGY", "GFN2_DIPOLE_TOT", "GFN2_HOMO_LUMO_GAP",
    "DFT_FORMATION_ENERGY", "DFT_DIPOLE_TOT", "DFT_HOMO_LUMO_GAP",
]

# continuous descriptors -> quintile bins
CONT = [
    # (col,        relation_id,          property slug,      unit id, unit text)
    ("mw", "has_molecular_weight", "molecular_weight", "da", "Da"),
]
# small-integer descriptors -> physical integer buckets
COUNTS = [
    # (col,              relation_id,                property slug,        unit,        buckets)
    ("heavy_atoms", "has_heavy_atom_count", "heavy_atom_count", "atoms", [15, 25, 35, 45]),
    ("rings", "has_ring_count", "ring_count", "rings", [1, 2, 3, 4, 5]),
    ("rotatable_bonds", "has_rotatable_bond_count", "rotatable_bond_count", "bonds", [1, 3, 5, 8]),
    ("stereocenters", "has_stereocenter_count", "stereocenter_count", "centers", [1, 2, 3]),
    ("hbond_acceptors", "has_hbond_acceptor_count", "hbond_acceptor_count", "acceptors", [2, 4, 6, 8]),
    ("hbond_donors", "has_hbond_donor_count", "hbond_donor_count", "donors", [1, 2, 3]),
]
# method-conditioned quantum properties -> reified measurements
REIFIED = [
    # (property slug,     property text,      unit id, unit text, [(col, method id, method text)])
    ("formation_energy", "formation energy", "ev", "eV",
     [("GFN2_FORMATION_ENERGY", "class:gfn2_xtb", "GFN2-xTB"),
      ("DFT_FORMATION_ENERGY", "class:wb97x_d_def2_svp", "wB97X-D/def2-SVP")]),
    ("dipole_moment", "total dipole moment", "debye", "D",
     [("GFN2_DIPOLE_TOT", "class:gfn2_xtb", "GFN2-xTB"),
      ("DFT_DIPOLE_TOT", "class:wb97x_d_def2_svp", "wB97X-D/def2-SVP")]),
    ("homo_lumo_gap", "HOMO-LUMO gap", "ev", "eV",
     [("GFN2_HOMO_LUMO_GAP", "class:gfn2_xtb", "GFN2-xTB"),
      ("DFT_HOMO_LUMO_GAP", "class:wb97x_d_def2_svp", "wB97X-D/def2-SVP")]),
]
# columns whose native unit is Hartree and which we convert to eV for readable bins
HARTREE_COLS = {"GFN2_FORMATION_ENERGY", "DFT_FORMATION_ENERGY",
                "GFN2_HOMO_LUMO_GAP", "DFT_HOMO_LUMO_GAP"}

# SMILES element extraction (no RDKit in this venv; presence-only, which is all the KG needs)
_BRACKET_RE = re.compile(r"\[([^\]]*)\]")
_BRACKET_SYM_RE = re.compile(r"^\d*([A-Z][a-z]?|[a-z])")
_ORGANIC_RE = re.compile(r"Cl|Br|Si|Se|As|[BCNOPSFIbcnops]")
_AROMATIC = {"b": "B", "c": "C", "n": "N", "o": "O", "p": "P", "s": "S", "se": "Se", "as": "As"}


def smiles_elements(smi: str) -> list[str]:
    els: set[str] = set()
    for tok in _BRACKET_RE.findall(smi):
        m = _BRACKET_SYM_RE.match(tok)
        if m:
            s = m.group(1)
            els.add(_AROMATIC.get(s, s if s[0].isupper() else s.upper()))
    rest = _BRACKET_RE.sub("", smi)
    for s in _ORGANIC_RE.findall(rest):
        els.add(_AROMATIC.get(s, s))
    return sorted(e for e in els if e and e[0].isalpha())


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
        v = np.asarray(values, float)
        v = v[np.isfinite(v)]
        qs = np.percentile(v, np.linspace(0, 100, N_BINS + 1)[1:-1])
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


def _count_bin(v: int, buckets: list[int], prop: str, unit: str):
    i = int(np.searchsorted(buckets, v, side="right"))
    lo = buckets[i - 1] if i > 0 else None
    hi = buckets[i] if i < len(buckets) else None
    name = prop.replace("_", " ")
    if lo is None:
        return f"bin:{prop}_lt_{hi}_{unit}", f"{name} < {hi} {unit}"
    if hi is None:
        return f"bin:{prop}_gte_{lo}_{unit}", f"{name} {lo} or more {unit}"
    if hi - lo == 1:
        return f"bin:{prop}_{lo}_{unit}", f"{name} {lo} {unit}"
    return f"bin:{prop}_{lo}_{hi - 1}_{unit}", f"{name} {lo} to {hi - 1} {unit}"


def harvest_qmugs() -> None:
    os.makedirs(PROC, exist_ok=True)
    if not os.path.exists(CSV):
        raise FileNotFoundError(f"missing {CSV} -- see the download command in this file's docstring")

    print("[qmugs] reading summary.csv (2 GB) ...", flush=True)
    df = pd.read_csv(CSV, usecols=USECOLS)
    print(f"[qmugs] conformer rows={len(df):,} molecules={df.chembl_id.nunique():,}")

    for c in HARTREE_COLS:
        df[c] = df[c] * HARTREE_EV

    # ---- aggregate to the molecule layer: lowest-GFN2-total-energy conformer ----
    n_conf = df.groupby("chembl_id", sort=False).size().rename("n_conf")
    idx = df.groupby("chembl_id", sort=False)["GFN2_TOTAL_ENERGY"].idxmin()
    mol = df.loc[idx].set_index("chembl_id").join(n_conf)
    print(f"[qmugs] aggregated to {len(mol):,} molecules "
          f"(mean {n_conf.mean():.2f} conformers/molecule)")

    # ---- fit bins on ALL molecules -------------------------------------------
    binners = {c: Binner(prop, uid, utx, mol[c].to_numpy(float))
               for c, _rid, prop, uid, utx in CONT}
    for prop, _ptx, uid, utx, variants in REIFIED:
        for col, _mid, _mtx in variants:
            binners[col] = Binner(prop, uid, utx, mol[col].to_numpy(float))

    # ---- deterministic molecule subsample -------------------------------------
    ids = sorted(mol.index.tolist())
    rng = random.Random(SEED)
    rng.shuffle(ids)
    keep = ids[:N_MOLECULES]
    print(f"[qmugs] emitting triples for {len(keep):,} molecules (seed={SEED})")

    rows, ent, rels = [], {}, {}

    def add_ent(eid, text, etype):
        ent.setdefault(eid, (text, etype))

    def emit(h_id, h_txt, h_ty, rid, rtxt, t_id, t_txt, t_ty, prov):
        add_ent(h_id, h_txt, h_ty)
        add_ent(t_id, t_txt, t_ty)
        rels.setdefault(rid, rtxt)
        rows.append((h_id, rid, t_id, h_txt, rtxt, t_txt, h_ty, t_ty,
                     SOURCE_DOMAIN, prov, YEAR, DOI))

    sub = mol.loc[keep]
    for chembl_id, rec in sub.iterrows():
        h_id = f"mol:qmugs_{_slug(chembl_id)}"
        h_txt = str(chembl_id)
        prov = f"qmugs#{chembl_id}/{rec.conf_id}"

        emit(h_id, h_txt, "Molecule", "has_source_database", "has source database",
             "class:chembl_27", "ChEMBL 27", "Class", prov)

        for el in smiles_elements(str(rec.smiles)):
            emit(h_id, h_txt, "Molecule", "contains_element", "contains element",
                 f"elem:{el.lower()}", el, "Element", prov)

        bid, btx = _count_bin(int(rec.n_conf), [1, 2, 3], "conformer_count", "conformers")
        emit(h_id, h_txt, "Molecule", "has_conformer_count", "has conformer count",
             bid, btx, "Bin", prov)

        for c, rid, _prop, _uid, _utx in CONT:
            v = rec[c]
            if pd.isna(v):
                continue
            bid, btx = binners[c](float(v))
            emit(h_id, h_txt, "Molecule", rid, rid.replace("_", " "), bid, btx, "Bin", prov)

        for c, rid, prop, unit, buckets in COUNTS:
            v = rec[c]
            if pd.isna(v):
                continue
            bid, btx = _count_bin(int(v), buckets, prop, unit)
            emit(h_id, h_txt, "Molecule", rid, rid.replace("_", " "), bid, btx, "Bin", prov)

        for prop, ptx, _uid, _utx, variants in REIFIED:
            for col, m_cls, m_txt_cls in variants:
                v = rec[col]
                if pd.isna(v):
                    continue
                m_id = f"meas:qmugs_{_slug(chembl_id)}_{prop}_{_slug(m_txt_cls)}"
                m_txt = f"{chembl_id} {ptx} ({m_txt_cls})"
                emit(h_id, h_txt, "Molecule", "has_measurement", "has measurement",
                     m_id, m_txt, "Measurement", prov)
                emit(m_id, m_txt, "Measurement", "measures_property", "measures property",
                     f"class:{prop}", ptx, "Class", prov)
                bid, btx = binners[col](float(v))
                emit(m_id, m_txt, "Measurement", "has_value_bin", "has value bin",
                     bid, btx, "Bin", prov)
                emit(m_id, m_txt, "Measurement", "computed_with_method", "computed with method",
                     m_cls, m_txt_cls, "Class", prov)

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

    print(f"[qmugs] triples={len(out):,} entities={len(ent):,} relations={len(rels)}")
    print(out.relation_id.value_counts().to_string())
    for k, b in binners.items():
        print(f"  bins {k}: {b.edges} ({b.unit_text})")


if __name__ == "__main__":
    harvest_qmugs()
