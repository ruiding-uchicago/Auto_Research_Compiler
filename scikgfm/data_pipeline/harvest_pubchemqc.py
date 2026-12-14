"""Phase 0 harvest -- PubChemQC B3LYP/6-31G* ground-state electronic structure KG (id="pubchemqc").

Source
------
Nakata, Maeda et al., "PubChemQC B3LYP/6-31G*//PM6 Data Set: The Electronic
Structures of 86 Million Molecules using B3LYP/6-31G* Calculations."
  arXiv:2305.18454 (2023).   dataset DOI/URL: https://nakatamaho.riken.jp/pubchemqc.riken.jp/
  original PubChemQC method paper: Nakata & Shimazaki, J. Chem. Inf. Model. 2017,
     57, 1300  (10.1021/acs.jcim.7b00083)

We consume the HuggingFace mirror `molssiai-hub/pubchemqc-b3lyp`:
    https://huggingface.co/datasets/molssiai-hub/pubchemqc-b3lyp
  LICENSE : cc-by-4.0  (Creative Commons Attribution 4.0 International;
            read live from the HF dataset card `license: cc-by-4.0`,
            verified 2026-07-22).  Redistribution of derived data permitted with attribution.

SCALE / SUBSET
--------------
The full dataset is ~85.9M molecules (7.67 TB) sharded into 1584 JSON files of
~253k molecules each under data/b3lyp_pm6/train/. We DO NOT download the whole thing.
We stream exactly the FIRST shard (000000001-000253696.json, ~253,696 molecules,
~4.8 GB) via huggingface_hub, parse it incrementally with ijson, and STOP.
A deterministic seeded subsample of N_MOLECULES molecules is then kept for the KG so
the triple count lands well under the ~2M per-KG cap.

The raw shard (4.8 GB) is > the 500 MB commit threshold, so it is NOT committed.
Re-download it with:
    from huggingface_hub import hf_hub_download
    hf_hub_download("molssiai-hub/pubchemqc-b3lyp",
        "data/b3lyp_pm6/train/000000001-000253696.json", repo_type="dataset")

EXCITED STATE / UV-VIS
----------------------
The requested TDDFT / UV-vis excited-state fields are NOT present in this HF
release -- every record is state == "S0" (ground state) and carries only
B3LYP/6-31G* electronic structure (no oscillator strengths / excitation energies).
We therefore ship the GROUND-STATE properties only: HOMO, LUMO, HOMO-LUMO gap,
molecular formula, and constituent elements. No excited-state triples are fabricated.

KG model (all facts are unconditional at a single fixed level of theory
B3LYP/6-31G*, so the method is KG-level metadata -> plain triples):
    (Molecule)-[has_formula]->(Formula)
    (Molecule)-[contains_element]->(Element)
    (Molecule)-[has_homo_bin]->(Bin)      # HOMO energy, eV
    (Molecule)-[has_lumo_bin]->(Bin)      # LUMO energy, eV
    (Molecule)-[has_gap_bin]->(Bin)       # HOMO-LUMO gap, eV

IDS
---
mol:<canonical_smiles>  (pubchem-obabel-canonical-smiles) -- the SAME raw-SMILES
`mol:` convention used by uspto_rxn, so this KG bridges to the other molecular KGs
(qm9/spice/uspto_rxn/...) through shared molecule / element / formula nodes.

Binning
-------
HOMO, LUMO and gap (all in eV) are each binned into QUARTILES (4 bins) whose edges
are fit on the KEPT subsample distribution, rounded to 3 significant figures for
readable labels. No raw floats are emitted as tails.

Run:
    python -m data_pipeline.harvest_pubchemqc
"""
from __future__ import annotations

import os
import random
import re

import ijson
import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
PROC = os.path.join(DATA_ROOT, "processed", "pubchemqc")

SHARD_REPO = "molssiai-hub/pubchemqc-b3lyp"
SHARD_PATH = "data/b3lyp_pm6/train/000000001-000253696.json"
# local cache used for streaming (NOT committed); override with PUBCHEMQC_SHARD env var
CACHE_DIR = os.environ.get(
    "PUBCHEMQC_CACHE",
    os.path.join(DATA_ROOT, "raw", "pubchemqc", "hf_cache"),
)

SOURCE_DOMAIN = "pubchemqc"
DOI = "10.48550/arXiv.2305.18454"
YEAR = 2023
SEED = 20260722
N_MOLECULES = 200_000   # deterministic subsample kept for the KG
N_BINS = 4              # quartiles
METHOD_TEXT = "B3LYP/6-31G*"

_FORMULA_RE = re.compile(r"([A-Z][a-z]?)(\d*)")


def _slug(text: str) -> str:
    t = str(text).strip().lower()
    t = re.sub(r"[^a-z0-9]+", "_", t)
    return t.strip("_")


def _num_tok(x: float) -> str:
    s = f"{x:g}"
    return s.replace("-", "m").replace(".", "p")


def _sig3(x: float) -> float:
    if x == 0 or not np.isfinite(x):
        return 0.0
    return float(f"{x:.3g}")


def _elements(formula: str):
    els = set()
    for sym, _n in _FORMULA_RE.findall(formula or ""):
        if sym:
            els.add(sym)
    return sorted(els)


class Binner:
    """Quartile binner fit on the kept subsample; emits (bin_id, bin_text)."""

    def __init__(self, prop: str, unit_id: str, unit_text: str, values: np.ndarray):
        self.prop = prop
        self.unit_id = unit_id
        self.unit_text = unit_text
        qs = np.percentile(values, np.linspace(0, 100, N_BINS + 1)[1:-1])
        self.edges = sorted({_sig3(q) for q in qs})

    def __call__(self, v: float):
        i = int(np.searchsorted(self.edges, v, side="right"))
        lo = self.edges[i - 1] if i > 0 else None
        hi = self.edges[i] if i < len(self.edges) else None
        ptx = self.prop.replace("_", " ")
        if lo is None:
            return (f"bin:{self.prop}_lt_{_num_tok(hi)}_{self.unit_id}",
                    f"{ptx} < {hi:g} {self.unit_text}")
        if hi is None:
            return (f"bin:{self.prop}_gt_{_num_tok(lo)}_{self.unit_id}",
                    f"{ptx} > {lo:g} {self.unit_text}")
        return (f"bin:{self.prop}_{_num_tok(lo)}_{_num_tok(hi)}_{self.unit_id}",
                f"{ptx} {lo:g} to {hi:g} {self.unit_text}")


def _get_shard_path() -> str:
    from huggingface_hub import hf_hub_download
    return hf_hub_download(SHARD_REPO, SHARD_PATH, repo_type="dataset", cache_dir=CACHE_DIR)


def stream_records(path: str):
    """Yield minimal per-molecule dicts from the local JSON-array shard."""
    with open(path, "rb") as fh:
        for obj in ijson.items(fh, "item", use_float=True):
            smi = obj.get("pubchem-obabel-canonical-smiles") or obj.get("pubchem-isomeric-smiles")
            if not smi:
                continue
            smi = str(smi).strip()
            if not smi or any(c.isspace() for c in smi):
                continue
            homo = obj.get("energy-alpha-homo")
            lumo = obj.get("energy-alpha-lumo")
            gap = obj.get("energy-alpha-gap")
            formula = obj.get("pubchem-molecular-formula")
            if homo is None or lumo is None or gap is None:
                continue
            yield {
                "cid": obj.get("cid"),
                "smiles": smi,
                "formula": str(formula) if formula else "",
                "homo": float(homo),
                "lumo": float(lumo),
                "gap": float(gap),
            }


def harvest_pubchemqc() -> None:
    os.makedirs(PROC, exist_ok=True)
    path = _get_shard_path()
    print(f"[pubchemqc] streaming shard: {path}")

    recs = []
    for i, r in enumerate(stream_records(path)):
        recs.append(r)
        if (i + 1) % 50_000 == 0:
            print(f"[pubchemqc] parsed {i + 1:,} usable molecules ...", flush=True)
    print(f"[pubchemqc] total usable molecules parsed: {len(recs):,}")

    # deterministic subsample by canonical smiles (dedups identical molecules too)
    by_smiles = {}
    for r in recs:
        by_smiles.setdefault(r["smiles"], r)  # first cid wins -> stable, deduped
    uniq = sorted(by_smiles.keys())
    rng = random.Random(SEED)
    rng.shuffle(uniq)
    keep = uniq[:N_MOLECULES]
    kept = [by_smiles[s] for s in keep]
    print(f"[pubchemqc] unique molecules: {len(uniq):,}; keeping {len(kept):,} (seed={SEED})")

    homo = np.array([r["homo"] for r in kept], float)
    lumo = np.array([r["lumo"] for r in kept], float)
    gap = np.array([r["gap"] for r in kept], float)
    b_homo = Binner("homo_energy", "ev", "eV", homo)
    b_lumo = Binner("lumo_energy", "ev", "eV", lumo)
    b_gap = Binner("homo_lumo_gap", "ev", "eV", gap)

    rows = []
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

    for r in kept:
        smi = r["smiles"]
        h_id = f"mol:{smi}"
        h_txt = smi
        prov = f"pubchemqc#cid{r['cid']}"

        if r["formula"]:
            emit(h_id, h_txt, "Molecule", "has_formula", "has formula",
                 f"formula:{_slug(r['formula'])}", r["formula"], "Formula", prov)
            for el in _elements(r["formula"]):
                emit(h_id, h_txt, "Molecule", "contains_element", "contains element",
                     f"elem:{el.lower()}", el, "Element", prov)

        bid, btx = b_homo(r["homo"])
        emit(h_id, h_txt, "Molecule", "has_homo_bin", "has homo bin", bid, btx, "Bin", prov)
        bid, btx = b_lumo(r["lumo"])
        emit(h_id, h_txt, "Molecule", "has_lumo_bin", "has lumo bin", bid, btx, "Bin", prov)
        bid, btx = b_gap(r["gap"])
        emit(h_id, h_txt, "Molecule", "has_gap_bin", "has gap bin", bid, btx, "Bin", prov)

    cols = ["head_id", "relation_id", "tail_id", "head_text", "relation_text", "tail_text",
            "head_type", "tail_type", "source_domain", "provenance", "year", "doi"]
    out = pd.DataFrame(rows, columns=cols)
    out = out.drop_duplicates().reset_index(drop=True)
    out["year"] = out["year"].astype("int64")

    if len(out) > 2_000_000:
        raise RuntimeError(f"triple count {len(out):,} exceeds cap; lower N_MOLECULES")

    out.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    pd.DataFrame([(k, v[0], v[1]) for k, v in ent.items()],
                 columns=["id", "text", "type"]).sort_values("id").to_csv(
        os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    pd.DataFrame(sorted(rels.items()), columns=["relation_id", "relation_text"]).to_csv(
        os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[pubchemqc] triples={len(out):,} entities={len(ent):,} relations={len(rels)}")
    print(out.relation_id.value_counts().to_string())
    print(f"  homo bins (eV): {b_homo.edges}")
    print(f"  lumo bins (eV): {b_lumo.edges}")
    print(f"  gap  bins (eV): {b_gap.edges}")


if __name__ == "__main__":
    harvest_pubchemqc()
