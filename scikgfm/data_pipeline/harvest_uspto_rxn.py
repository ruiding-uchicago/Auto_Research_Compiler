"""Phase 0 — uspto_rxn harvest (USPTO text-mined chemical reactions, Lowe).

New domain for the corpus: ORGANIC-REACTION SYNTHESIS. This is distinct from the
existing biological pathway/reaction KGs (reactome, rhea, wikipathways), which encode
enzyme-catalysed metabolic conversions; here every edge comes from a synthetic organic
reaction text-mined from a US patent.

Source
------
Daniel M. Lowe, "Chemical reactions from US patents (1976-Sep2016)".
figshare dataset, DOI 10.6084/m9.figshare.5104873 (v1, published 2017-06-13).
    https://figshare.com/articles/dataset/5104873
File used: 1976_Sep2016_USPTOgrants_smiles.7z
    -> 1976_Sep2016_USPTOgrants_smiles.rsmi   (1,808,937 reactions)
Tab-separated columns:
    ReactionSmiles  PatentNumber  ParagraphNum  Year  TextMinedYield  CalculatedYield
Each ReactionSmiles is atom-mapped and has the canonical reaction form
    reactants > reagents > products
where each of the three roles is a '.'-separated set of component SMILES.

License (verified 2026-07-22 from the figshare v2 API license field for article 5104873)
------------------------------------------------------------------------------------------
    {"value": 2, "name": "CC0", "url": "https://creativecommons.org/publicdomain/zero/1.0/"}
CC0 / public domain -> redistribution of derived data permitted (harvest conventions §6).

Download
--------
    curl -L -o data/raw/uspto_rxn/USPTOgrants_smiles.7z \
        https://ndownloader.figshare.com/files/8664379          # 75,191,394 bytes
    # extract 1976_Sep2016_USPTOgrants_smiles.rsmi from the 7z (py7zr used here)

SIZE CAP -> REACTION-LEVEL DETERMINISTIC SUBSAMPLE (harvest conventions §6)
--------------------------------------------------------------------
A faithful conversion of all 1.81M reactions is ~13.6M triples (~7.5 edges/reaction),
~7x the ~2M per-KG cap. We do NOT take a head slice (that would bias toward the oldest
patents, 1976 first) and we do NOT thin edges uniformly across the whole triple set
(that leaves each reaction with a random, incomplete role set). Instead we select a
uniform random subset of REACTIONS by a keyed hash of the reaction id and emit each
kept reaction's COMPLETE record (all reactants/reagents/products + its patent):

    keep reaction  <=>  blake2b(rxn_id, key="uspto_rxn")[:8] % 10**9 < KEEP_FRACTION*10**9

Same input -> same subset on any machine, no RNG state, independent of row order/count.
Every retained reaction keeps all of its edges (a genuine induced subgraph).

SCHEMA (categorical, no binning -- reactions carry no continuous property here)
-------------------------------------------------------------------------------
    rxn:<sha1(reaction_smiles)[:16]>  --has_reactant--> mol:<canonical_smiles>
    rxn:<...>                         --has_reagent-->  mol:<canonical_smiles>
    rxn:<...>                         --has_product-->  mol:<canonical_smiles>
    rxn:<...>                         --reported_in-->  patent:<us_number>

mol: ids REUSE the corpus convention of using the SMILES string itself as the id body
(cf. deep4chem's `mol:<smiles>`), here the RDKit-canonical, atom-map-stripped SMILES so
that the same molecule appearing as reactant in one reaction and product in another maps
to a single node. Molecule SMILES that RDKit cannot parse fall back to the atom-map-
stripped raw string (coverage kept, never dropped); such rows are counted.

No continuous values -> no bins, no reified measurement events (harvest conventions §3/§4 N/A).

Run
---
    python data_pipeline/harvest_uspto_rxn.py
"""
from __future__ import annotations

import hashlib
import os
import re

from rdkit import Chem, RDLogger

from kg_common import EntityTable, clean_text, finalize

RDLogger.DisableLog("rdApp.*")   # bad SMILES are handled explicitly, don't spam stderr

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "uspto_rxn")
PROC = os.path.join(DATA_ROOT, "processed", "uspto_rxn")
RSMI = os.path.join(RAW, "1976_Sep2016_USPTOgrants_smiles.rsmi")
KG = "uspto_rxn"

FIGSHARE_DOI = "10.6084/m9.figshare.5104873"

# Measured (clean-parse build): 0.19 -> 1.568M triples after dedup. Identical reaction
# strings across patents collapse to one reaction node and shared molecules merge, so the
# triple count grows sub-linearly. 0.235 lands ~1.9M triples -- maximising this new-domain's
# coverage while staying safely under the 2M per-KG cap.
KEEP_FRACTION = 0.235
HASH_KEY = b"uspto_rxn"

_ATOM_MAP_RE = re.compile(r":\d+\]")

# cache raw-component-SMILES -> canonical (or fallback), keyed on the atom-mapped token.
_canon_cache: dict[str, str | None] = {}


def keep_reaction(rxn_id: str) -> bool:
    """Uniform, order-independent, reproducible membership test on the reaction id."""
    h = hashlib.blake2b(rxn_id.encode(), key=HASH_KEY, digest_size=8).digest()
    return int.from_bytes(h, "big") % 1_000_000_000 < int(KEEP_FRACTION * 1_000_000_000)


def strip_atom_maps(smiles: str) -> str:
    """Drop `:<n>]` atom-map suffixes, e.g. `[CH3:6]` -> `[CH3]`. String-level only."""
    return _ATOM_MAP_RE.sub("]", smiles)


def canon_molecule(token: str):
    """RDKit-canonical, atom-map-free SMILES for one component. None if empty.

    Returns (smiles, ok): ok=False means RDKit could not parse it and we fell back to
    the string-stripped form so the reaction is still recorded faithfully.
    """
    if token in _canon_cache:
        c = _canon_cache[token]
        return c, (c is not None and _canon_cache.get("__ok__" + token, True))
    m = Chem.MolFromSmiles(token, sanitize=True)
    ok = m is not None
    if ok:
        for a in m.GetAtoms():
            a.SetAtomMapNum(0)
        out = Chem.MolToSmiles(m)
        if not out:
            out, ok = strip_atom_maps(token), False
    else:
        out = strip_atom_maps(token)
    # SMILES itself contains no whitespace; a space only introduces a CXSMILES extension
    # block (e.g. `[NH4+].[OH-] |f:0.1|` salt fragment grouping). Drop it so the id body is
    # whitespace-free and distinct ion tokens like `[OH-] |f:0.1|` normalise to `[OH-]`.
    out = re.split(r"\s", out, maxsplit=1)[0].strip()
    if not out:
        _canon_cache[token] = None
        return None, False
    _canon_cache[token] = out
    _canon_cache["__ok__" + token] = ok
    return out, ok


def components(segment: str) -> list[str]:
    return [x for x in segment.split(".") if x]


def build() -> dict:
    ents = EntityTable()
    rows: list[dict] = []
    seen: set[tuple[str, str, str]] = set()

    def add(h, r, t, ht, rt, tt, hty, tty, prov, year):
        if h == t:
            return
        k = (h, r, t)
        if k in seen:
            return
        seen.add(k)
        ents.put(h, ht, hty)
        ents.put(t, tt, tty)
        rows.append(dict(head_id=h, relation_id=r, tail_id=t, head_text=ht,
                         relation_text=rt, tail_text=tt, head_type=hty, tail_type=tty,
                         source_domain=KG, provenance=prov, year=year, doi=""))

    ROLES = [("has_reactant", "has reactant", 0),
             ("has_reagent", "has reagent", 1),
             ("has_product", "has product", 2)]

    n_seen = n_kept = n_badsplit = n_fallback = n_mol_edges = 0

    with open(RSMI, "r", encoding="utf-8", errors="replace") as f:
        f.readline()   # header
        for line in f:
            n_seen += 1
            parts = line.rstrip("\n").split("\t")
            rsmi = parts[0]
            # Strip any whole-reaction CXSMILES extension (` |f:2.3|` fragment grouping,
            # enhanced stereo, etc.) BEFORE parsing: its `|f:a.b|` markers contain '.'
            # characters that would otherwise be mis-split into junk molecule tokens.
            rsmi_core = re.split(r"\s", rsmi, maxsplit=1)[0]
            segs = rsmi_core.split(">")
            if len(segs) != 3:
                n_badsplit += 1
                continue
            rxn_id = "rxn:" + hashlib.sha1(rsmi.encode()).hexdigest()[:16]
            if not keep_reaction(rxn_id):
                continue
            n_kept += 1

            patent = parts[1].strip() if len(parts) > 1 else ""
            para = parts[2].strip() if len(parts) > 2 else ""
            yr_raw = parts[3].strip() if len(parts) > 3 else ""
            year = int(yr_raw) if yr_raw.isdigit() else None
            prov = f"uspto_rxn#{patent}:{para}" if patent else f"uspto_rxn#{rxn_id[4:]}"
            rxn_text = clean_text(strip_atom_maps(rsmi_core))

            for rel, reltxt, idx in ROLES:
                for token in components(segs[idx]):
                    smi, ok = canon_molecule(token)
                    if smi is None:
                        continue
                    if not ok:
                        n_fallback += 1
                    add(rxn_id, rel, "mol:" + smi, rxn_text, reltxt, smi,
                        "Reaction", "Molecule", prov, year)
                    n_mol_edges += 1

            if patent:
                add(rxn_id, "reported_in", "patent:" + patent.lower(), rxn_text,
                    "reported in", patent, "Reaction", "Patent", prov, year)

            if n_seen % 200_000 == 0:
                print(f"  ... scanned {n_seen:,} / kept {n_kept:,} / triples {len(rows):,}")

    return finalize(rows, ents, PROC, KG, with_year=True, extra=dict(
        n_reactions_in_source=n_seen, n_reactions_kept=n_kept,
        keep_fraction=KEEP_FRACTION, n_badsplit=n_badsplit,
        n_molecule_edges=n_mol_edges, n_rdkit_fallback=n_fallback,
        n_unique_molecules=sum(1 for k in _canon_cache if not k.startswith("__ok__"))))


if __name__ == "__main__":
    build()
