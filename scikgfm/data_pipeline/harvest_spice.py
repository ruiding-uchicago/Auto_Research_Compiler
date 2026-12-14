"""Phase 0 harvest -- SPICE small-molecule / peptide quantum-chemistry KG (id="spice").

Source
------
Eastman, Behara, Dotson, Galvelis, Herr, Horton, Dong, Peastman, Wang, Chodera et al.
(2023), "SPICE, A Dataset of Drug-like Molecules and Peptides for Training Machine
Learning Potentials", Sci. Data 10:11.
  dataset DOI : 10.5281/zenodo.8222043  (release "SPICE 1.1.4", SPICE-1.1.4.hdf5, 16.06 GB)
  paper   DOI : 10.1038/s41597-022-01882-6
  LICENSE     : CC0-1.0  (Zenodo API  metadata.license.id == "cc-zero", i.e. Creative
                Commons Zero / public domain dedication)          [verified 2026-07-18]

Download once with:
    curl -sSL -o data/raw/spice/SPICE-1.1.4.hdf5 \
      "https://zenodo.org/records/8222043/files/SPICE-1.1.4.hdf5?download=1"
16 GB, so the payload is not committed.

CONFORMER AGGREGATION LAYER  (harvest conventions section 5)
-------------------------------------------------------
SPICE 1.1.4 holds 19,238 molecules and ~1.1M conformations (each HDF5 group stores a
'conformations' array of shape (n_conf, n_atoms, 3) with per-conformer energies, gradients
and multipoles). Emitting per-conformer triples would be ~1M near-duplicate rows that all
share the molecule's composition and differ only in geometry, so we aggregate to the
MOLECULE layer: each molecule becomes ONE node represented by its LOWEST-dft_total_energy
conformation (the most stable geometry in the ensemble).

Information from the discarded ensemble is not thrown away silently -- it is summarised
into two binned features on the molecule node:
    has_conformer_count          how many conformations the ensemble had
    has_conformer_energy_range   max-min dft_total_energy over the ensemble (strain span)

The bulky per-conformer arrays (conformations, dft_total_gradient, mayer_indices,
mbis_*, wiberg_lowdin_indices) are never read.

Reification -- deliberately NOT used here
-----------------------------------------
Every SPICE value is computed at ONE level of theory (wB97M-D3BJ/def2-TZVPPD) at a single
state point; nothing varies with temperature, pressure, solvent or method. Per
harvest conventions section 4 ("If a property is unconditional ... plain triples are fine"), the
properties are emitted as plain Molecule->Bin triples rather than inventing measurement
events that would carry no conditions. (qm9 / qm7x / qmugs DO reify, because there the
same property genuinely recurs at different temperatures or levels of theory.)

KG model
--------
    (Molecule)-[in_subset]->(Class)              # Dipeptides / PubChem Set n / DES370K ...
    (Molecule)-[contains_element]->(Element)
    (Molecule)-[has_molecular_formula]->(Formula)
    (Molecule)-[has_net_charge]->(Class)
    (Molecule)-[has_heavy_atom_count|has_conformer_count|has_formation_energy|
                has_dipole_moment|has_conformer_energy_range]->(Bin)

Binning
-------
Quintiles (5 bins) over all 19,238 molecules for the continuous quantities (formation
energy, dipole moment, conformer energy range), edges rounded to 3 significant figures;
integer counts use physical buckets. No raw floats are emitted as tails.

Run:
    python -m data_pipeline.harvest_spice
"""
from __future__ import annotations

import hashlib
import os
import re
from collections import Counter

import h5py
import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "spice")
PROC = os.path.join(DATA_ROOT, "processed", "spice")
H5 = os.path.join(RAW, "SPICE-1.1.4.hdf5")

SOURCE_DOMAIN = "spice"
DOI = "10.5281/zenodo.8222043"
YEAR = 2023
N_BINS = 5

HARTREE_EV = 27.211386245988
EA0_DEBYE = 2.541746473  # 1 e*a0 in Debye

Z2SYM = {1: "H", 3: "Li", 6: "C", 7: "N", 8: "O", 9: "F", 11: "Na", 12: "Mg",
         15: "P", 16: "S", 17: "Cl", 19: "K", 20: "Ca", 35: "Br", 53: "I"}

_BRACKET_RE = re.compile(r"\[([^\]]*)\]")
_CHARGE_RE = re.compile(r"([+-])(\d*)")


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text).strip().lower()).strip("_")


def _mol_id(name: str) -> str:
    """Collision-free molecule id.

    SPICE group names are NOT all simple ids -- many are SMILES strings such as
    'CC(=C)C.[Na+]'. Slugging alone is LOSSY: 'CC(=C)C.[Na+]' and 'CC(C)C.[Na+]'
    (isobutene vs isobutane sodium pairs) both collapse to 'cc_c_c_na', silently
    merging chemically distinct molecules into one node. We therefore append a
    short digest of the EXACT original name, which keeps the id readable while
    making it injective. The unabbreviated name is preserved in head_text.
    """
    digest = hashlib.sha1(name.encode("utf-8")).hexdigest()[:8]
    return f"mol:spice_{_slug(name)}_{digest}".replace("__", "_")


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


def _hill(counts: Counter) -> str:
    out = ""
    for el in ("C", "H"):
        if counts.get(el):
            out += el + (str(counts[el]) if counts[el] > 1 else "")
    for el in sorted(k for k in counts if k not in ("C", "H")):
        out += el + (str(counts[el]) if counts[el] > 1 else "")
    return out


def _net_charge(smiles: str) -> int:
    """Net charge from the atom-mapped SMILES: sum of bracket-atom formal charges."""
    q = 0
    for tok in _BRACKET_RE.findall(smiles):
        # drop the ':n' atom-map suffix so its digits are not read as a charge count
        tok = tok.split(":")[0]
        for sign, mag in _CHARGE_RE.findall(tok):
            q += (1 if sign == "+" else -1) * (int(mag) if mag else 1)
    return q


def _clean_subset(s: str) -> str:
    """'SPICE PubChem Set 6 Single Points Dataset v1.2' -> 'PubChem Set 6'."""
    s = re.sub(r"^SPICE\s+", "", s.strip())
    s = re.sub(r"\s+Single Points Dataset.*$", "", s)
    s = re.sub(r"\s+Dataset.*$", "", s)
    return s.strip()


def harvest_spice() -> None:
    os.makedirs(PROC, exist_ok=True)
    if not os.path.exists(H5):
        raise FileNotFoundError(f"missing {H5} -- see the download command in this file's docstring")

    recs: list[dict] = []
    with h5py.File(H5, "r") as f:
        names = list(f.keys())
        print(f"[spice] molecule groups: {len(names):,}", flush=True)
        for i, name in enumerate(names):
            g = f[name]
            try:
                e_tot = np.asarray(g["dft_total_energy"], dtype=float).ravel()
                e_form = np.asarray(g["formation_energy"], dtype=float).ravel()
                dip = np.asarray(g["scf_dipole"], dtype=float).reshape(-1, 3)
                z = np.asarray(g["atomic_numbers"]).ravel().astype(int)
                smi = g["smiles"][()]
                sub = g["subset"][()]
            except (KeyError, ValueError):
                continue
            if e_tot.size == 0:
                continue
            smi = (smi[0] if isinstance(smi, np.ndarray) else smi)
            sub = (sub[0] if isinstance(sub, np.ndarray) else sub)
            smi = smi.decode() if isinstance(smi, bytes) else str(smi)
            sub = sub.decode() if isinstance(sub, bytes) else str(sub)

            k = int(np.argmin(e_tot))  # lowest-energy conformation
            elements = Counter(Z2SYM.get(int(v), f"Z{int(v)}") for v in z)
            recs.append(dict(
                name=name,
                subset=_clean_subset(sub),
                elements=elements,
                formula=_hill(elements),
                n_heavy=int(sum(v for e, v in elements.items() if e != "H")),
                n_conf=int(e_tot.size),
                charge=_net_charge(smi),
                e_form=float(e_form[k]) * HARTREE_EV if e_form.size > k else np.nan,
                dipole=float(np.linalg.norm(dip[k])) * EA0_DEBYE if dip.shape[0] > k else np.nan,
                e_range=float(e_tot.max() - e_tot.min()) * HARTREE_EV,
            ))
            if (i + 1) % 5000 == 0:
                print(f"  scanned {i + 1:,}/{len(names):,}", flush=True)

    print(f"[spice] molecules aggregated: {len(recs):,}")
    binners = {
        "e_form": Binner("formation_energy", "ev", "eV", [r["e_form"] for r in recs]),
        "dipole": Binner("dipole_moment", "debye", "D", [r["dipole"] for r in recs]),
        "e_range": Binner("conformer_energy_range", "ev", "eV", [r["e_range"] for r in recs]),
    }

    rows, ent, rels = [], {}, {}

    def add_ent(eid, text, etype):
        ent.setdefault(eid, (text, etype))

    def emit(h_id, h_txt, h_ty, rid, rtxt, t_id, t_txt, t_ty, prov):
        add_ent(h_id, h_txt, h_ty)
        add_ent(t_id, t_txt, t_ty)
        rels.setdefault(rid, rtxt)
        rows.append((h_id, rid, t_id, h_txt, rtxt, t_txt, h_ty, t_ty,
                     SOURCE_DOMAIN, prov, YEAR, DOI))

    ids = {_mol_id(r["name"]) for r in recs}
    assert len(ids) == len(recs), (
        f"molecule id collision: {len(recs)} molecules -> {len(ids)} ids")

    for r in recs:
        h_id = _mol_id(r["name"])
        h_txt = f"SPICE molecule {r['name']}"
        prov = f"spice#{r['name']}"

        emit(h_id, h_txt, "Molecule", "in_subset", "in subset",
             f"class:subset_{_slug(r['subset'])}", r["subset"], "Class", prov)
        for el in sorted(r["elements"]):
            emit(h_id, h_txt, "Molecule", "contains_element", "contains element",
                 f"elem:{el.lower()}", el, "Element", prov)
        if r["formula"]:
            emit(h_id, h_txt, "Molecule", "has_molecular_formula", "has molecular formula",
                 f"formula:{_slug(r['formula'])}", r["formula"], "Formula", prov)

        q = r["charge"]
        q_id = f"class:net_charge_{'m' + str(-q) if q < 0 else ('p' + str(q) if q > 0 else '0')}"
        emit(h_id, h_txt, "Molecule", "has_net_charge", "has net charge",
             q_id, f"net charge {q:+d}" if q else "net charge 0", "Class", prov)

        bid, btx = _count_bin(r["n_heavy"], [5, 10, 20, 30], "heavy_atom_count", "atoms")
        emit(h_id, h_txt, "Molecule", "has_heavy_atom_count", "has heavy atom count",
             bid, btx, "Bin", prov)
        bid, btx = _count_bin(r["n_conf"], [10, 25, 50], "conformer_count", "conformers")
        emit(h_id, h_txt, "Molecule", "has_conformer_count", "has conformer count",
             bid, btx, "Bin", prov)

        for key, rid in (("e_form", "has_formation_energy"),
                         ("dipole", "has_dipole_moment"),
                         ("e_range", "has_conformer_energy_range")):
            v = r[key]
            if not np.isfinite(v):
                continue
            bid, btx = binners[key](v)
            emit(h_id, h_txt, "Molecule", rid, rid.replace("_", " "), bid, btx, "Bin", prov)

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

    print(f"[spice] triples={len(out):,} entities={len(ent):,} relations={len(rels)}")
    print(out.relation_id.value_counts().to_string())
    for k, b in binners.items():
        print(f"  bins {b.prop}: {b.edges} ({b.unit_text})")
    print("  subsets:", sorted({r["subset"] for r in recs}))


if __name__ == "__main__":
    harvest_spice()
