"""Phase-0 harvester — RedDB v2 redox-flow-battery electrolyte KG (id="reddb").

Source
------
RedDB v2 — "A computational database of electroactive molecules for aqueous
redox flow batteries", Harvard Dataverse, doi:10.7910/DVN/F3QFSQ.
Two tab-separated tables are used (the 400 MB .sql dump and the 320 MB .xlsx are
redundant copies of the same content and are not downloaded):

    RedDBv2_molecule.tab   31,618 molecules, one row per unique InChIKey
    RedDBv2_reaction.tab   15,882 redox (hydrogenation) half-reactions

Licence (verified 2026-07-18 via the Dataverse API,
`GET /api/datasets/:persistentId/?persistentId=doi:10.7910/DVN/F3QFSQ`, field
`data.latestVersion.license`):

    {"name": "CC0 1.0",
     "uri": "http://creativecommons.org/publicdomain/zero/1.0",
     "rightsIdentifier": "CC0-1.0", "rightsIdentifierScheme": "SPDX"}

KG design
---------
Molecules keyed by InChIKey (`mol:<inchikey>`), which is deliberately the SAME
namespace SOMAS uses — the two KGs are joinable on molecular identity while
carrying orthogonal relations (RedDB = computed redox thermochemistry,
SOMAS = experimental aqueous solubility).

    (Molecule)-[contains_element]->(Element)                elemental bridge to materials KGs
    (Molecule)-[derived_from_parent_molecule]->(Molecule)   substitution lineage
    (Molecule)-[has_functional_group]->(Class)              COOH / F / NH2 / OH / SO3H
    (Molecule)-[has_point_group]->(Class)                   molecular symmetry
    (Molecule)-[has_homo_energy|has_lumo_energy|has_homo_lumo_gap
               |has_aqueous_solubility|has_molecular_weight]->(Bin)

Half-reactions are REIFIED (harvest conventions §4) because the thermochemistry belongs to the
(reactant, product, bond-type) event and not to either molecule alone:

    (Molecule)-[participates_in_redox_reaction]->(Reaction)
    (Reaction)-[has_oxidized_form]->(Molecule)     reactant
    (Reaction)-[has_reduced_form]->(Molecule)      product
    (Reaction)-[has_redox_bond_type]->(Class)      N-H or O-H hydrogenation
    (Reaction)-[has_reaction_energy]->(Bin)

NOT emitted: standard redox potential
-------------------------------------
The distributed tables carry `reaction_energy` (Hartree) but no redox-potential
column.  Converting it needs RedDB's full thermodynamic cycle (H2/H+ reference,
solvation corrections); naively applying E = -ΔE/nF - 4.28 V to this column gives
a mean of -3.97 V vs SHE, which is unphysical for aqueous RFB chemistry and
proves the column is not the cycle-corrected ΔG.  Rather than guess the missing
reference terms, only the raw reaction energy is emitted (binned, in eV).

Binning
-------
Quintiles of this KG's own distribution for every continuous property, edges
rounded to 2–4 significant figures.  Quantiles rather than physical decades
because HOMO/LUMO/ΔE_rxn have no canonical domain breakpoints; log-solubility is
already a log quantity and is likewise quintiled.  Hartree → eV first.

Provenance / year / doi
-----------------------
provenance = "reddb#mol-<id>" / "reddb#rxn-<id>".  RedDB entries are computed,
not literature-extracted: there is no per-record publication year or DOI, so
`year` is omitted and `doi` is "".

Run:
    python -m data_pipeline.harvest_reddb
"""
from __future__ import annotations

import os
import re

import numpy as np
import pandas as pd

try:
    import requests
except Exception:  # pragma: no cover
    requests = None

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
PROC = os.path.join(DATA_ROOT, "processed")
RAW = os.path.join(DATA_ROOT, "raw")

_KG = "reddb"
_RAW_DIR = os.path.join(RAW, _KG)
_MOL = os.path.join(_RAW_DIR, "RedDBv2_molecule.tab")
_RXN = os.path.join(_RAW_DIR, "RedDBv2_reaction.tab")
_OUT_DIR = os.path.join(PROC, _KG)

# Dataverse datafile ids inside doi:10.7910/DVN/F3QFSQ
_FILES = {_MOL: 6573578, _RXN: 6573579}
_DV = "https://dataverse.harvard.edu/api/access/datafile/"

COLUMNS = ["head_id", "relation_id", "tail_id",
           "head_text", "relation_text", "tail_text",
           "head_type", "tail_type", "source_domain", "provenance", "doi"]

HARTREE_EV = 27.211386

_MOL_COLS = ["id", "smiles", "inchiKey", "parentMolecule_id", "stoichiometry",
             "moleculer_weight", "single_point_homo_solution",
             "single_point_lumo_solution", "solubility", "molecular_point_group"]
_RXN_COLS = ["reaction_id", "bond_type", "functional_group_stoichiometry",
             "reactant_inchiKey", "product_inchiKey", "reaction_energy",
             "reactant_smiles", "product_smiles"]


def download() -> None:
    os.makedirs(_RAW_DIR, exist_ok=True)
    for path, fid in _FILES.items():
        if os.path.exists(path) and os.path.getsize(path) > 1_000_000:
            continue
        if requests is None:
            raise RuntimeError(f"requests unavailable and {path} not cached")
        r = requests.get(_DV + str(fid), timeout=900)
        r.raise_for_status()
        with open(path, "wb") as f:
            f.write(r.content)


# ---------------------------------------------------------------------------
# Binning: quintiles of this KG's own distribution
# ---------------------------------------------------------------------------

def _sig(x: float) -> str:
    if x == 0:
        return "0"
    a = abs(x)
    d = 2 if a >= 10 else (3 if a >= 1 else 4)
    return f"{x:.{d}g}".replace("+", "").replace("e0", "e")


def quantile_bins(series: pd.Series, prop: str, unit: str, n: int = 5):
    v = pd.to_numeric(series, errors="coerce")
    edges = np.unique(np.nanquantile(v.dropna(), np.linspace(0, 1, n + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    lab_lo = [_sig(e) for e in edges[:-1]]
    lab_hi = [_sig(e) for e in edges[1:]]
    lab_lo[0], lab_hi[-1] = "min", "max"
    idx = pd.cut(v, bins=edges, labels=False, include_lowest=True)
    uslug = re.sub(r"[^a-z0-9]+", "_", unit.lower()).strip("_")
    pretty = prop.replace("_", " ")
    ids, texts = [], []
    for i in idx:
        if pd.isna(i):
            ids.append(None); texts.append(None); continue
        i = int(i)
        lo, hi = lab_lo[i], lab_hi[i]
        sid = re.sub(r"[^a-z0-9]+", "_", f"{lo}_{hi}".lower().replace("-", "neg")).strip("_")
        ids.append(f"bin:{prop}_{sid}_{uslug}" if uslug else f"bin:{prop}_{sid}")
        u = f" {unit}" if unit else ""
        texts.append(f"{pretty} below {hi}{u}" if lo == "min" else
                     f"{pretty} above {lo}{u}" if hi == "max" else
                     f"{pretty} {lo} to {hi}{u}")
    return ids, texts


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(s).lower()).strip("_")


_FORMULA_RE = re.compile(r"([A-Z][a-z]?)(\d*)")


def _elements(stoich: str) -> list[str]:
    """Distinct element symbols of a molecular formula, e.g. 'C5H4O2' -> C,H,O."""
    out = []
    for sym, _ in _FORMULA_RE.findall(str(stoich)):
        if sym and sym not in out:
            out.append(sym)
    return out


def parse() -> pd.DataFrame:
    m = pd.read_csv(_MOL, sep="\t", usecols=_MOL_COLS)
    r = pd.read_csv(_RXN, sep="\t", usecols=_RXN_COLS)

    m["gap"] = (m.single_point_lumo_solution - m.single_point_homo_solution) * HARTREE_EV
    m["homo_ev"] = m.single_point_homo_solution * HARTREE_EV
    m["lumo_ev"] = m.single_point_lumo_solution * HARTREE_EV

    mol_bins = {
        "has_homo_energy": ("has homo energy",) + quantile_bins(m.homo_ev, "homo_energy", "eV"),
        "has_lumo_energy": ("has lumo energy",) + quantile_bins(m.lumo_ev, "lumo_energy", "eV"),
        "has_homo_lumo_gap": ("has homo lumo gap",) + quantile_bins(m.gap, "homo_lumo_gap", "eV"),
        "has_aqueous_solubility": ("has aqueous solubility",)
        + quantile_bins(m.solubility, "aqueous_solubility", "log S"),
        "has_molecular_weight": ("has molecular weight",)
        + quantile_bins(m.moleculer_weight, "molecular_weight", "g/mol"),
    }

    id2key = dict(zip(m.id, m.inchiKey))
    rows: list[tuple] = []

    def emit(hid, htext, rid, rtext, tid, ttext, htype, ttype, prov):
        rows.append((hid, rid, tid, htext, rtext, ttext, htype, ttype, _KG, prov, ""))

    # ---- molecules -------------------------------------------------------
    for n, row in enumerate(m.itertuples(index=False)):
        key = str(row.inchiKey)
        hid, htext = f"mol:{key.lower()}", str(row.smiles)
        prov = f"reddb#mol-{row.id}"

        for e in _elements(row.stoichiometry):
            emit(hid, htext, "contains_element", "contains element",
                 f"elem:{e.lower()}", e, "Molecule", "Element", prov)

        parent = id2key.get(row.parentMolecule_id)
        if parent and parent != key:  # self-parent = scaffold itself, not an edge
            emit(hid, htext, "derived_from_parent_molecule", "derived from parent molecule",
                 f"mol:{str(parent).lower()}", str(parent), "Molecule", "Molecule", prov)

        pg = row.molecular_point_group
        if isinstance(pg, str) and pg.strip():
            emit(hid, htext, "has_point_group", "has point group",
                 f"class:point_group_{_slug(pg)}", f"point group {pg.strip()}",
                 "Molecule", "Class", prov)

        for rid, (rtext, ids, texts) in mol_bins.items():
            if ids[n] is None:
                continue
            emit(hid, htext, rid, rtext, ids[n], texts[n], "Molecule", "Bin", prov)

    # ---- reified half-reactions -----------------------------------------
    e_ids, e_texts = quantile_bins(r.reaction_energy * HARTREE_EV, "reaction_energy", "eV")
    for n, row in enumerate(r.itertuples(index=False)):
        rxn = f"proc:reddb_rxn_{row.reaction_id}"
        rxn_text = f"RedDB redox reaction {row.reaction_id}"
        prov = f"reddb#rxn-{row.reaction_id}"
        ox = f"mol:{str(row.reactant_inchiKey).lower()}"
        red = f"mol:{str(row.product_inchiKey).lower()}"

        emit(ox, str(row.reactant_smiles), "participates_in_redox_reaction",
             "participates in redox reaction", rxn, rxn_text, "Molecule", "Reaction", prov)
        emit(red, str(row.product_smiles), "participates_in_redox_reaction",
             "participates in redox reaction", rxn, rxn_text, "Molecule", "Reaction", prov)
        emit(rxn, rxn_text, "has_oxidized_form", "has oxidized form",
             ox, str(row.reactant_smiles), "Reaction", "Molecule", prov)
        emit(rxn, rxn_text, "has_reduced_form", "has reduced form",
             red, str(row.product_smiles), "Reaction", "Molecule", prov)

        bt = str(row.bond_type)
        emit(rxn, rxn_text, "has_redox_bond_type", "has redox bond type",
             f"class:{_slug(bt)}_bond_hydrogenation",
             f"{bt[0]}-{bt[1]} bond hydrogenation", "Reaction", "Class", prov)

        if e_ids[n] is not None:
            emit(rxn, rxn_text, "has_reaction_energy", "has reaction energy",
                 e_ids[n], e_texts[n], "Reaction", "Bin", prov)

        fg = row.functional_group_stoichiometry
        if isinstance(fg, str) and fg.strip():
            emit(ox, str(row.reactant_smiles), "has_functional_group", "has functional group",
                 f"class:functional_group_{_slug(fg)}", f"{fg.strip()} functional group",
                 "Molecule", "Class", prov)

    out = pd.DataFrame(rows, columns=COLUMNS)
    out = out[out.head_id != out.tail_id]
    out = out.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    return out


def _write(df: pd.DataFrame):
    os.makedirs(_OUT_DIR, exist_ok=True)
    df.to_parquet(os.path.join(_OUT_DIR, "triples.parquet"), index=False)
    ent = pd.concat([
        df[["head_id", "head_text", "head_type"]].rename(
            columns={"head_id": "id", "head_text": "text", "head_type": "type"}),
        df[["tail_id", "tail_text", "tail_type"]].rename(
            columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"}),
    ], ignore_index=True).drop_duplicates(subset="id").sort_values("id")
    ent.to_csv(os.path.join(_OUT_DIR, "entities.tsv"), sep="\t", index=False)
    rel = (df[["relation_id", "relation_text"]].drop_duplicates(subset="relation_id")
           .sort_values("relation_id"))
    rel.to_csv(os.path.join(_OUT_DIR, "relations.tsv"), sep="\t", index=False)
    return ent, rel


def harvest_reddb() -> None:
    download()
    df = parse()
    assert len(df) > 0
    ent, rel = _write(df)
    print(f"[reddb] triples={len(df):,}  entities={len(ent):,}  relations={len(rel)}")
    print(df["relation_id"].value_counts().to_string())


if __name__ == "__main__":
    harvest_reddb()
