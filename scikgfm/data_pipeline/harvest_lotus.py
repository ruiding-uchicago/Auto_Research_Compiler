"""Phase 0 — lotus harvest (NATURAL PRODUCT <-> PRODUCING ORGANISM occurrences).

Source
------
The LOTUS Initiative for Open Natural Products Research -- the referenced
structure/organism occurrence resource distilled from Wikidata.
Zenodo concept DOI 10.5281/zenodo.5794106; this build uses the 2026-04-13 frozen
release, record 19360665 (DOI 10.5281/zenodo.19360665):

    260413_frozen.csv.gz           (structure_inchikey, organism_name, reference_doi, ...)
    260413_frozen_metadata.csv.gz  structural descriptors, NPClassifier + ClassyFire
                                   chemical taxonomy, Open Tree of Life organism taxonomy

Primary citation: Rutz, A. et al. "The LOTUS initiative for open knowledge management
in natural products research." eLife 11:e70780 (2022). https://doi.org/10.7554/eLife.70780

License (verified 2026-07-18, read from the Zenodo REST API, not assumed)
-------------------------------------------------------------------------
    GET https://zenodo.org/api/records/19360665
    -> metadata.license = {"id": "cc-by-4.0"}

So the REDISTRIBUTED ARTIFACT we actually consumed is CC-BY-4.0.  Note: the LOTUS
project describes its underlying data as CC0 (it is mirrored from Wikidata, which is
CC0), but the Zenodo deposition we downloaded is stamped cc-by-4.0 and that stricter,
machine-readable statement is what we record.  Both are on the harvest conventions §6
permitted list, so redistribution of derived data is fine either way.

Download
--------
    B=https://zenodo.org/api/records/19360665/files
    curl -L -o data/raw/lotus/frozen.csv.gz          $B/260413_frozen.csv.gz/content
    curl -L -o data/raw/lotus/frozen_metadata.csv.gz $B/260413_frozen_metadata.csv.gz/content

WHAT THE TRIPLES ENCODE
-----------------------
LOTUS is a chemistry<->biology bridge: a *structure* is asserted to occur in a
*taxon*, with a literature reference.  We keep the occurrence as the spine and hang
chemical taxonomy, elemental composition, binned descriptors and the organism's own
taxonomic lineage off it:

    mol:zqbxexs...  --found_in_organism-->        spec:annona_muricata
    mol:zqbxexs...  --has_np_pathway-->           class:np_pathway_polyketides
    mol:zqbxexs...  --has_np_superclass-->        class:np_superclass_...
    mol:zqbxexs...  --has_np_class-->             class:np_class_...
    mol:zqbxexs...  --has_chemical_class-->       class:cf_class_...
    mol:zqbxexs...  --contains_element-->         elem:n
    mol:zqbxexs...  --has_exact_mass_bin-->       bin:exact_mass_500_700_da
    mol:zqbxexs...  --has_xlogp_bin-->            bin:xlogp_5_7_logp
    spec:annona_muricata --has_parent_taxon-->    spec:annona

DEDUPLICATION (analogue of harvest conventions §5)
-------------------------------------------
The frozen table is one row per (structure, organism, REFERENCE): 674,454 rows over
only ~400k distinct (structure, organism) pairs, i.e. the same occurrence restated by
several papers.  Emitting one triple per reference row would be fabricated redundancy.
We keep ONE `found_in_organism` triple per (structure, organism) pair, carry the
lexicographically-smallest supporting DOI in the `doi` column, and record the number
of supporting references in `provenance`.  References are therefore NOT nodes.

BINNING (harvest conventions §3)
-------------------------
Two continuous descriptors are binned with FIXED, physically meaningful edges (not
quantiles), so the bin vocabulary is stable across releases:
  exact_mass  Da   : 0-200, 200-300, 300-400, 400-500, 500-700, 700-1000, 1000-1500, >1500
                     (500 Da is the Lipinski "rule of five" cut; 200/300/400 split the
                      small-molecule range; >1000 marks peptides/glycosides)
  xlogp       logP : <-2, -2-0, 0-1, 1-2, 2-3, 3-5, 5-7, >7
                     (0/5 are the classic hydrophilic / Lipinski logP cuts)
No measurement events are reified: LOTUS descriptors are computed from the structure
alone and depend on no temperature/solvent/method condition (harvest conventions §4).

Run
---
    python data_pipeline/harvest_lotus.py
"""
from __future__ import annotations

import os
import re

import pandas as pd

from kg_common import (BIN_LABEL, EntityTable, add_element_triples, bin_text,
                       bin_value, finalize, slug)

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "lotus")
PROC = os.path.join(DATA_ROOT, "processed", "lotus")
KG = "lotus"

LOTUS_DOI = "10.7554/eLife.70780"

MASS_EDGES = [0, 200, 300, 400, 500, 700, 1000, 1500]
XLOGP_EDGES = [-2, 0, 1, 2, 3, 5, 7]

# metadata columns -> (relation_id, relation_text, class-id prefix, tail_type)
CHEM_TAX = [
    ("structure_taxonomy_npclassifier_01pathway", "has_np_pathway", "has np pathway",
     "np_pathway", "ChemicalClass"),
    ("structure_taxonomy_npclassifier_02superclass", "has_np_superclass",
     "has np superclass", "np_superclass", "ChemicalClass"),
    ("structure_taxonomy_npclassifier_03class", "has_np_class", "has np class",
     "np_class", "ChemicalClass"),
    ("structure_taxonomy_classyfire_03class", "has_chemical_class",
     "has chemical class", "cf_class", "ChemicalClass"),
]

# organism lineage, finest -> coarsest; consecutive non-null pairs become has_parent_taxon
TAX_RANKS = ["organism_taxonomy_09species", "organism_taxonomy_08genus",
             "organism_taxonomy_06family", "organism_taxonomy_05order",
             "organism_taxonomy_04class", "organism_taxonomy_03phylum",
             "organism_taxonomy_02kingdom", "organism_taxonomy_01domain"]


def mol_id(inchikey: str) -> str:
    """InChIKey is a fixed-width hash -> already an injective, collision-free id."""
    return "mol:inchikey_" + str(inchikey).strip().upper()


def build() -> dict:
    frozen = pd.read_csv(os.path.join(RAW, "frozen.csv.gz"),
                         dtype=str, keep_default_na=False)
    meta = pd.read_csv(os.path.join(RAW, "frozen_metadata.csv.gz"),
                       low_memory=False)
    print(f"[build] frozen rows={len(frozen):,}  metadata rows={len(meta):,}")

    # ---- one row per (structure, organism); keep smallest DOI + reference count ----
    frozen["organism_name"] = frozen["organism_name"].map(lambda s: re.sub(r"\s+", " ", str(s)).strip())
    frozen = frozen[(frozen.structure_inchikey != "") & (frozen.organism_name != "")]
    occ = (frozen.groupby(["structure_inchikey", "organism_name"], sort=True)
           .agg(doi=("reference_doi", lambda s: min(x for x in s if str(x).strip()) if any(str(x).strip() for x in s) else ""),
                n_refs=("reference_doi", "size"))
           .reset_index())
    print(f"[build] distinct (structure, organism) occurrences = {len(occ):,} "
          f"(from {len(frozen):,} structure/organism/reference rows)")

    # ---- per-structure chemistry (metadata is one row per structure/organism pair) ----
    struct = (meta.sort_values("structure_inchikey")
              .drop_duplicates(subset=["structure_inchikey"], keep="first")
              .set_index("structure_inchikey"))
    print(f"[build] distinct structures with metadata = {len(struct):,}")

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

    # ------------------------------------------------------------------ organisms
    # slug() is not injective on its own (two distinct names could collapse); we assert
    # injectivity explicitly rather than discovering silent merges later.
    org_names = sorted(set(occ.organism_name))
    org_id = {}
    for name in org_names:
        oid = "spec:" + slug(name)
        org_id[name] = oid
    ents.assert_injective(org_id, "organism_name -> spec: id")

    # ------------------------------------------------------- 1. the occurrence spine
    n_occ = 0
    for ik, name, doi, n_refs in occ.itertuples(index=False, name=None):
        add(mol_id(ik), "found_in_organism", org_id[name],
            _mol_text(struct, ik), "found in organism", name,
            "Molecule", "Organism", f"lotus#occurrence:{ik}:{slug(name)}:{n_refs}refs",
            doi=str(doi))
        n_occ += 1

    used_mols = set(occ.structure_inchikey)

    # ---------------------------------------------------- 2. chemical taxonomy + bins
    n_tax = n_elem = n_bin = 0
    for ik in sorted(used_mols):
        if ik not in struct.index:
            continue
        r = struct.loc[ik]
        mid, mtxt = mol_id(ik), _mol_text(struct, ik)
        prov = f"lotus#structure:{ik}"

        for col, rel, reltxt, pref, tty in CHEM_TAX:
            v = r.get(col)
            if isinstance(v, str) and v.strip():
                v = re.sub(r"\s+", " ", v).strip()
                add(mid, rel, f"class:{pref}_{slug(v)}", mtxt, reltxt, v,
                    "Molecule", tty, prov)
                n_tax += 1

        formula = r.get("structure_molecular_formula")
        if isinstance(formula, str) and formula.strip():
            n_elem += add_element_triples(add, mid, mtxt, formula, prov,
                                          skip={"C", "H"})

        for col, prop, unit, disp, edges in (
                ("structure_exact_mass", "exact_mass", "da", "Da", MASS_EDGES),
                ("structure_xlogp", "xlogp", "logp", "logP", XLOGP_EDGES)):
            b = bin_value(r.get(col), edges)
            if b is None:
                continue
            lo, hi = b
            add(mid, f"has_{prop}_bin", f"bin:{prop}_{BIN_LABEL(lo, hi)}_{unit}",
                mtxt, f"has {prop.replace('_', ' ')} bin",
                bin_text(lo, hi, disp), "Molecule", "Bin", prov)
            n_bin += 1

    # -------------------------------------------------- 3. organism taxonomic lineage
    n_lin = 0
    lineage = (meta[["organism_name"] + TAX_RANKS]
               .dropna(subset=["organism_name"])
               .drop_duplicates(subset=["organism_name"]))
    for row in lineage.itertuples(index=False, name=None):
        name = re.sub(r"\s+", " ", str(row[0])).strip()
        chain = [name] + [re.sub(r"\s+", " ", str(v)).strip()
                          for v in row[1:] if isinstance(v, str) and str(v).strip()]
        # dedupe while preserving order (species often == organism_name)
        seq, seen_t = [], set()
        for x in chain:
            if x and x.lower() not in seen_t:
                seen_t.add(x.lower())
                seq.append(x)
        for child, parent in zip(seq, seq[1:]):
            cid = org_id.get(child, "spec:" + slug(child))
            pid = org_id.get(parent, "spec:" + slug(parent))
            add(cid, "has_parent_taxon", pid, child, "has parent taxon", parent,
                "Organism", "Organism", f"lotus#lineage:{slug(child)}")
            n_lin += 1

    # SIZE CAP (harvest conventions §6).  The faithful conversion is 2.19M triples, a 1.1x
    # overshoot of the ~2M cap, so a uniform EDGE-level deterministic subsample to 1.9M
    # is the right tool: it thins each molecule's record by ~13% and leaves every
    # molecule present and recognisable.  (harvest_coconut.py overshoots by 4x instead,
    # where edge-level thinning would shred every record, so it subsamples MOLECULES
    # and keeps their records complete.  Same principle -- never a head slice -- applied
    # at whichever granularity preserves the graph.)
    stats = finalize(rows, ents, PROC, KG, cap=1_900_000, extra=dict(
        n_occurrence_rows_in=len(frozen), n_occurrences=n_occ,
        n_structures=len(used_mols), n_organisms=len(org_names),
        n_chem_taxonomy=n_tax, n_element=n_elem, n_bins=n_bin, n_lineage=n_lin))
    return stats


def _mol_text(struct: pd.DataFrame, ik: str) -> str:
    """Prefer a human name; fall back to the InChIKey itself (never fabricate)."""
    if ik in struct.index:
        for col in ("structure_nameTraditional", "structure_nameIupac"):
            v = struct.loc[ik].get(col)
            if isinstance(v, str) and v.strip() and v.strip().lower() != "nan":
                return re.sub(r"\s+", " ", v).strip()[:200]
    return str(ik)


if __name__ == "__main__":
    build()
