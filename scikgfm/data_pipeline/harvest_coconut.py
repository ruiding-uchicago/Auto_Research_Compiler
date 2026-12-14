r"""Phase 0 — coconut harvest (COlleCtion of Open NatUral producTs).

Source
------
COCONUT 2.0, the aggregated open natural-product database (Steinbeck Lab /
Friedrich-Schiller-Universität Jena), release 2026-07:

    https://coconut.naturalproducts.net/download
    -> https://coconut.s3.uni-jena.de/prod/downloads/2026-07/coconut_csv-07-2026.zip
       coconut_csv-07-2026.csv   738,827 curated natural products

Primary citation: Chandrasekhar, V. et al. "COCONUT 2.0: a comprehensive overhaul and
curation of the collection of open natural products database."
Nucleic Acids Res 53, D634-D643 (2025).  https://doi.org/10.1093/nar/gkae1063

License (verified 2026-07-18, quoted verbatim from https://coconut.naturalproducts.net/about)
---------------------------------------------------------------------------------------------
    "COCONUT infrastucture code is licensed under the MIT license.
     Complete curated dataset is available for download under CC0 License."

CC0 -> redistribution of derived data permitted (harvest conventions §6).

Download
--------
    curl -L -o data/raw/coconut/coconut_csv.zip \
        https://coconut.s3.uni-jena.de/prod/downloads/2026-07/coconut_csv-07-2026.zip
    unzip data/raw/coconut/coconut_csv.zip -d data/raw/coconut/

SIZE CAP -> MOLECULE-LEVEL DETERMINISTIC SUBSAMPLE (harvest conventions §6)
--------------------------------------------------------------------
A faithful conversion of all 738,827 compounds is ~8.0M triples, 4x the ~2M per-KG cap.
We do NOT take a head slice (that would bias towards whatever COCONUT happens to sort
first) and we do NOT thin edges uniformly across the whole triple set (that leaves every
molecule with a random, incomplete record).  Instead we select a uniform random subset of
MOLECULES by a keyed hash of the COCONUT identifier and emit their COMPLETE records:

    keep identifier  <=>  blake2b(identifier, key="coconut")[:8] % 10**9 < KEEP_FRACTION*10**9

Same input -> same subset on any machine, no RNG state, no dependence on row order or
row count.  Every retained molecule keeps all of its edges, so the result is a genuine
induced subgraph rather than a punctured one.

ID SCHEME -- and why the scaffold id is a hash (first-wave post-mortem)
-----------------------------------------------------------------------
The previous harvest wave lost 226 molecules to SILENT ID MERGES: SMILES strings were
slugged into ids, and slugging strips exactly the characters (= # / \ @ + [ ]) that carry
SMILES semantics, so distinct structures collapsed onto one id.  Murcko frameworks here
are SMILES, so they get a content hash instead of a slug:

    scaf:<sha1(framework_smiles)[:16]>     text = the framework SMILES itself

and `mol:coconut_<identifier>` uses COCONUT's own primary key (CNP...), which is unique
by construction.  Both maps are run through `EntityTable.assert_injective`, so a
collision is a hard build failure, not a silent loss.  NB: `standard_inchi_key` is NOT
used as the id -- it is not 1:1 in COCONUT (199,207 distinct keys over a 200,000-row
sample), and merging on it would repeat the first-wave mistake by choice.

WHAT THE TRIPLES ENCODE
-----------------------
    mol:coconut_cnp0381105.1 --found_in_organism-->    spec:hortia_oreadica
    mol:coconut_cnp0381105.1 --has_scaffold-->         scaf:9f2c...
    mol:coconut_cnp0381105.1 --has_chemical_class-->   class:cf_class_indoles_and_derivatives
    mol:coconut_cnp0381105.1 --has_np_pathway-->       class:np_pathway_alkaloids
    mol:coconut_cnp0381105.1 --has_np_class-->         class:np_class_carboline_alkaloids
    mol:coconut_cnp0381105.1 --contains_element-->     elem:n
    mol:coconut_cnp0381105.1 --has_sugar_content-->    class:sugar_free
    mol:coconut_cnp0381105.1 --has_molecular_weight_bin--> bin:molecular_weight_400_500_da

BINNING (harvest conventions §3)
-------------------------
Fixed, chemically meaningful edges (NOT quantiles), deliberately reusing the same
molecular-weight and logP cuts as harvest_lotus.py so the two natural-product KGs share
a bin vocabulary:
  molecular_weight Da : 0-200, 200-300, 300-400, 400-500, 500-700, 700-1000, 1000-1500, >1500
  alogp        logP   : <-2, -2-0, 0-1, 1-2, 2-3, 3-5, 5-7, >7
  np_likeness  score  : <-1, -1-0, 0-1, 1-2, 2-3, >3   (Ertl NP-likeness, native range ~-5..5)
Descriptors are computed from the structure and depend on no experimental condition, so
no measurement events are reified (harvest conventions §4).

Run
---
    python data_pipeline/harvest_coconut.py
"""
from __future__ import annotations

import hashlib
import os
import re

import pandas as pd

from kg_common import (BIN_LABEL, EntityTable, add_element_triples, bin_text,
                       bin_value, clean_text, finalize, slug)

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "coconut")
PROC = os.path.join(DATA_ROOT, "processed", "coconut")
CSV = os.path.join(RAW, "coconut_csv-07-2026.csv")
KG = "coconut"

COCONUT_DOI = "10.1093/nar/gkae1063"

# ~10.8 edges/molecule measured on a 200k-row sample -> 170k molecules ~= 1.8M triples
KEEP_FRACTION = 0.230
HASH_KEY = b"coconut"

MW_EDGES = [0, 200, 300, 400, 500, 700, 1000, 1500]
ALOGP_EDGES = [-2, 0, 1, 2, 3, 5, 7]
NPL_EDGES = [-1, 0, 1, 2, 3]

CHUNK = 100_000


def keep_molecule(identifier: str) -> bool:
    """Uniform, order-independent, reproducible membership test."""
    h = hashlib.blake2b(str(identifier).encode(), key=HASH_KEY, digest_size=8).digest()
    return int.from_bytes(h, "big") % 1_000_000_000 < int(KEEP_FRACTION * 1_000_000_000)


def scaffold_id(smiles: str) -> str:
    """Content hash, NOT a slug -- slugging SMILES silently merges distinct scaffolds."""
    return "scaf:" + hashlib.sha1(smiles.encode()).hexdigest()[:16]


def _pipe(v) -> list[str]:
    if not isinstance(v, str):
        return []
    out, seen = [], set()
    for part in v.split("|"):
        p = re.sub(r"\s+", " ", part).strip()
        if p and p.lower() not in seen:
            seen.add(p.lower())
            out.append(p)
    return out


def build() -> dict:
    ents = EntityTable()
    rows: list[dict] = []
    seen: set[tuple[str, str, str]] = set()

    def add(h, r, t, ht, rt, tt, hty, tty, prov, doi=""):
        if h == t:
            return
        k = (h, r, t)
        if k in seen:
            return
        seen.add(k)
        ents.put(h, ht, hty)
        ents.put(t, tt, tty)
        rows.append(dict(head_id=h, relation_id=r, tail_id=t, head_text=ht,
                         relation_text=rt, tail_text=tt, head_type=hty,
                         tail_type=tty, source_domain=KG, provenance=prov, doi=doi))

    mol_ids: dict[str, str] = {}      # identifier -> mol id   (injectivity guard)
    scaf_ids: dict[str, str] = {}     # framework SMILES -> scaf id (injectivity guard)
    n_seen = n_kept = 0
    counts = {k: 0 for k in ("organism", "scaffold", "class", "element", "bin", "sugar")}

    usecols = ["identifier", "name", "molecular_formula", "organisms",
               "chemical_class", "np_classifier_pathway", "np_classifier_class",
               "murcko_framework", "contains_sugar", "molecular_weight", "alogp",
               "np_likeness", "dois"]

    for chunk in pd.read_csv(CSV, usecols=usecols, chunksize=CHUNK, low_memory=False):
        n_seen += len(chunk)
        chunk = chunk[chunk["identifier"].map(keep_molecule)]
        n_kept += len(chunk)
        # iterrows(), NOT itertuples(): itertuples mangles column names containing dots
        # and silently renames them to _1/_2 -- a first-wave data-loss bug.
        for _, r in chunk.iterrows():
            ident = str(r["identifier"]).strip()
            mid = "mol:coconut_" + slug(ident)
            mol_ids[ident] = mid
            mtxt = clean_text(r["name"]) or ident
            prov = f"coconut#{ident}"
            doi = (_pipe(r["dois"]) or [""])[0]

            for org in _pipe(r["organisms"]):
                add(mid, "found_in_organism", "spec:" + slug(org), mtxt,
                    "found in organism", org, "Molecule", "Organism", prov, doi)
                counts["organism"] += 1

            fw = r["murcko_framework"]
            if isinstance(fw, str) and fw.strip():
                fw = fw.strip()
                sid = scaffold_id(fw)
                scaf_ids[fw] = sid
                add(mid, "has_scaffold", sid, mtxt, "has scaffold", fw,
                    "Molecule", "Scaffold", prov, doi)
                counts["scaffold"] += 1

            for col, rel, reltxt, pref in (
                    ("chemical_class", "has_chemical_class", "has chemical class", "cf_class"),
                    ("np_classifier_pathway", "has_np_pathway", "has np pathway", "np_pathway"),
                    ("np_classifier_class", "has_np_class", "has np class", "np_class")):
                v = r[col]
                if isinstance(v, str) and v.strip():
                    v = re.sub(r"\s+", " ", v).strip()
                    add(mid, rel, f"class:{pref}_{slug(v)}", mtxt, reltxt, v,
                        "Molecule", "ChemicalClass", prov, doi)
                    counts["class"] += 1

            counts["element"] += add_element_triples(
                add, mid, mtxt, r["molecular_formula"], prov, skip={"C", "H"})

            sug = r["contains_sugar"]
            if isinstance(sug, (bool,)) or (isinstance(sug, str) and sug.strip()):
                yes = str(sug).strip().lower() in ("true", "1", "yes")
                add(mid, "has_sugar_content",
                    "class:contains_sugar" if yes else "class:sugar_free", mtxt,
                    "has sugar content",
                    "contains sugar moiety" if yes else "no sugar moiety",
                    "Molecule", "Class", prov, doi)
                counts["sugar"] += 1

            for col, prop, unit, disp, edges in (
                    ("molecular_weight", "molecular_weight", "da", "Da", MW_EDGES),
                    ("alogp", "alogp", "logp", "logP", ALOGP_EDGES),
                    ("np_likeness", "np_likeness", "score", "NP-likeness", NPL_EDGES)):
                b = bin_value(r[col], edges)
                if b is None:
                    continue
                lo, hi = b
                add(mid, f"has_{prop}_bin", f"bin:{prop}_{BIN_LABEL(lo, hi)}_{unit}",
                    mtxt, f"has {prop.replace('_', ' ')} bin", bin_text(lo, hi, disp),
                    "Molecule", "Bin", prov, doi)
                counts["bin"] += 1

        print(f"  ... scanned {n_seen:,} / kept {n_kept:,} / triples {len(rows):,}")

    ents.assert_injective(mol_ids, "coconut identifier -> mol: id")
    ents.assert_injective(scaf_ids, "murcko framework SMILES -> scaf: id")

    return finalize(rows, ents, PROC, KG, extra=dict(
        n_molecules_in_source=n_seen, n_molecules_kept=n_kept,
        keep_fraction=KEEP_FRACTION, n_scaffolds=len(scaf_ids), **counts))


if __name__ == "__main__":
    build()
