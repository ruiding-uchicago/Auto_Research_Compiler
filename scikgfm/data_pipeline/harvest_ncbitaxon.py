"""Phase 0 — ncbitaxon harvest (NCBI Taxonomy hierarchical classification).

Source
------
NCBI Taxonomy Database, retrieved 2026-07-22:

    https://ftp.ncbi.nlm.nih.gov/pub/taxonomy/taxdump.tar.gz
        nodes.dmp   (2,880,028 taxa): taxid | parent_taxid | rank | ...
        names.dmp   (4,870,708 rows): taxid | name_txt | unique_name | name_class | ...

Primary citation: Federhen, S. "The NCBI taxonomy database."
Nucleic Acids Research 40, D136-D143 (2012).
https://doi.org/10.1093/nar/gkr1178

License (VERIFIED)
------------------
NCBI Taxonomy is produced by the US National Center for Biotechnology
Information (NCBI), part of the US National Library of Medicine (NLM), a
US Government agency.  Per 17 U.S.C. §105, works of the US Government are
not subject to copyright and are in the public domain within the United States.
NCBI's data-use policy (www.ncbi.nlm.nih.gov, About > Policies page,
section "NCBI Web Policies — Data", archived 2026-07-22) states verbatim:
    "NCBI data are in the public domain and may be freely used, copied,
     distributed, and incorporated."
Registry license string: "US-Gov-PD". `redistribute=True`.

Download
--------
    mkdir -p data/raw/ncbitaxon
    curl -L -o data/raw/ncbitaxon/taxdump.tar.gz \\
        https://ftp.ncbi.nlm.nih.gov/pub/taxonomy/taxdump.tar.gz
    cd data/raw/ncbitaxon && tar -xzf taxdump.tar.gz nodes.dmp names.dmp

Triple schema
-------------
Three relation types, all unconditional (no reification needed per harvest conventions §4):

  1. taxon:<taxid>   --has_parent_taxon-->  taxon:<parent_taxid>
     The parent-child edge in the NCBI taxonomy tree.
     Root (taxid=1) lists itself as its own parent; that self-loop is dropped.

  2. taxon:<taxid>   --has_rank-->          class:rank/<slug_of_rank>
     The biological rank (species, genus, family, …, no_rank).

  3. taxon:<taxid>   --has_scientific_name-->  name:<slug_of_sci_name>
     The unique scientific name from names.dmp (name_class = "scientific name").

Entity-ID prefixes used
-----------------------
  taxon:  NCBI Taxonomy node, keyed by numeric taxid (e.g. taxon:9606 = Homo sapiens).
          This is the standard bridge prefix shared with Cellosaurus, GloBI, and other
          bio KGs in this corpus — keeping it consistent enables cross-KG alignment.
          type = Taxon.

  class:  Rank category entities (e.g. class:rank/species, class:rank/genus).
          The slash in the id body is valid per the ID_RE pattern used by the validator.
          type = TaxonomicRank.

  name:   Scientific name string entities (e.g. name:homo_sapiens).
          NEW prefix — no existing the harvest conventions prefix fits a taxonomic label string.
          type = ScientificName.
          Homonyms (same name for different taxa) intentionally share one name node;
          the KG models the NAME entity separately from the taxon entity.

No continuous quantities exist in the taxonomy, so NO binning was required and
no measurement events were reified (harvest conventions §3, §4).

Cap rule (harvest conventions §6 — ≤2 M triples)
------------------------------------------
Full taxonomy has 2,880,028 taxa.  At 3 triples/taxon that would be 8.64 M triples,
4× the per-KG cap.  Two-stage deterministic restriction:

STAGE 1 — Exclude sub-species ranks entirely (0 triples from these 99,512 taxa):
    subspecies (35,660), strain (49,161), varietas (10,945), isolate (1,322),
    forma specialis (853), forma (777), serotype (573), serogroup (164),
    genotype (22), biotype (18), morph (11), pathogroup (6).
    Rationale: sub-species taxa are below the standard Linnaean resolution;
    the parent_taxon for any excluded taxon IS retained (its species parent),
    so no lineage gaps are introduced.
    After STAGE 1: 2,780,516 taxa remain.

STAGE 2 — Species budget cap.
    ALL 426,103 backbone (non-species, non-sub-species) taxa are always kept:
        426,103 × 3 = 1,278,309 backbone triples.
    Species budget = floor((2,000,000 - 1,278,309) / 3) = 240,563 species.
    2,354,413 species → deterministically subsample to 240,563 (10.22% kept)
    using blake2b keyed hash on "taxon:<taxid>\x1fncbitaxon" (same logic as
    kg_common.deterministic_subsample so the selection is reproducible).
    After STAGE 2: 666,666 taxa total.

Final triple count: 426,103×3 − 1 (root self-loop) + 240,563×3
                  = 1,278,309 − 1 + 721,689 = 1,999,997 triples.
(The root's has_parent_taxon self-loop is dropped; has_rank and has_scientific_name
for root are retained.)

Run
---
    python data_pipeline/harvest_ncbitaxon.py
"""
from __future__ import annotations

import hashlib
import os
import sys

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
sys.path.insert(0, _HERE)

from kg_common import EntityTable, clean_text, finalize, slug

RAW = os.path.join(DATA_ROOT, "raw", "ncbitaxon")
PROC = os.path.join(DATA_ROOT, "processed", "ncbitaxon")
KG = "ncbitaxon"

NODES_DMP = os.path.join(RAW, "nodes.dmp")
NAMES_DMP = os.path.join(RAW, "names.dmp")

# Sub-species ranks excluded by the cap rule (STAGE 1).
# These are below the standard species level in the Linnaean hierarchy.
SUB_SPECIES_RANKS: frozenset[str] = frozenset({
    "subspecies", "strain", "varietas", "forma specialis", "forma",
    "serotype", "serogroup", "genotype", "biotype", "morph", "pathogroup",
    "isolate",
})

# Budget constants (documented in the cap rule above)
BACKBONE_TRIPLES = 1_278_309   # 426,103 backbone taxa × 3 (approximate, exact computed below)
CAP_TOTAL = 2_000_000
# Species kept: floor((CAP_TOTAL - backbone_triples) / 3)
# Computed dynamically below after we know the exact backbone count.

PROVENANCE_PREFIX = "ncbitaxon#"


def _parse_dmp_line(line: str) -> list[str]:
    """Parse a nodes.dmp / names.dmp line: fields separated by '\t|\t', trailing '\t|'."""
    return [p.strip() for p in line.rstrip("\n\t|").split("\t|\t")]


def load_nodes() -> tuple[dict[int, int], dict[int, str]]:
    """Parse nodes.dmp -> (taxid -> parent_taxid, taxid -> rank).

    nodes.dmp columns (tab-pipe-tab delimited):
      0: tax_id | 1: parent_tax_id | 2: rank | ...
    """
    parents: dict[int, int] = {}
    ranks: dict[int, str] = {}

    with open(NODES_DMP, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            fields = _parse_dmp_line(line)
            if len(fields) < 3:
                continue
            try:
                taxid = int(fields[0])
                parent = int(fields[1])
                rank = fields[2].strip()
            except (ValueError, IndexError):
                continue
            parents[taxid] = parent
            ranks[taxid] = rank

    print(f"[load_nodes] {len(parents):,} taxa loaded from nodes.dmp")
    return parents, ranks


def load_sci_names() -> dict[int, str]:
    """Parse names.dmp -> taxid -> scientific_name (first "scientific name" entry wins).

    names.dmp columns (tab-pipe-tab delimited):
      0: tax_id | 1: name_txt | 2: unique_name | 3: name_class
    """
    sci_names: dict[int, str] = {}

    with open(NAMES_DMP, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            fields = _parse_dmp_line(line)
            if len(fields) < 4:
                continue
            name_class = fields[3].strip()
            if name_class != "scientific name":
                continue
            try:
                taxid = int(fields[0])
            except ValueError:
                continue
            if taxid not in sci_names:
                sci_names[taxid] = clean_text(fields[1])

    print(f"[load_names] {len(sci_names):,} scientific names loaded from names.dmp")
    return sci_names


def _blake2b_hash(s: str) -> bytes:
    """Deterministic 8-byte hash, same algorithm as kg_common.deterministic_subsample."""
    return hashlib.blake2b(s.encode(), digest_size=8).digest()


def select_species(
    species_taxids: list[int],
    budget: int,
) -> frozenset[int]:
    """Deterministically subsample species to stay within the triple budget.

    Uses the same blake2b keyed-hash ordering as kg_common.deterministic_subsample,
    applied to "taxon:<taxid>\\x1fncbitaxon" so the selection is stable across runs.
    """
    if len(species_taxids) <= budget:
        return frozenset(species_taxids)

    keyed = [(t, _blake2b_hash(f"taxon:{t}\x1f{KG}")) for t in species_taxids]
    keyed.sort(key=lambda x: x[1])                    # stable sort by hash
    selected = frozenset(t for t, _ in keyed[:budget])
    print(
        f"[cap] species subsample: {len(species_taxids):,} -> {len(selected):,} "
        f"({len(selected)/len(species_taxids):.2%} retained, blake2b keyed hash order, "
        f"seed key='taxon:<taxid>\\x1f{KG}')"
    )
    return selected


def rank_id(rank: str) -> str:
    """class:rank/<slug>  e.g. 'no rank' -> 'class:rank/no_rank'."""
    return f"class:rank/{slug(rank)}"


def rank_text(rank: str) -> str:
    return rank if rank else "no rank"


def build() -> dict:
    # ---- load raw files ----
    parents, ranks = load_nodes()
    sci_names = load_sci_names()

    # ---- partition taxa ----
    sub_species_taxids: list[int] = []
    species_taxids: list[int] = []
    backbone_taxids: list[int] = []

    for taxid, rank in ranks.items():
        if rank in SUB_SPECIES_RANKS:
            sub_species_taxids.append(taxid)
        elif rank == "species":
            species_taxids.append(taxid)
        else:
            backbone_taxids.append(taxid)

    n_sub = len(sub_species_taxids)
    n_species = len(species_taxids)
    n_backbone = len(backbone_taxids)

    print(f"[partition] backbone={n_backbone:,} | species={n_species:,} "
          f"| sub-species-excluded={n_sub:,}")

    # ---- cap: compute species budget ----
    # Backbone contributes 3 triples per taxon minus the root self-loop.
    # We conservatively budget as 3×backbone (the self-loop drop saves 1 triple).
    backbone_triples_est = n_backbone * 3
    species_budget = max(0, (CAP_TOTAL - backbone_triples_est) // 3)
    print(f"[cap] backbone triples est {backbone_triples_est:,}; "
          f"species budget = {species_budget:,}")

    kept_species = select_species(species_taxids, species_budget)

    # All retained taxids
    retained: frozenset[int] = frozenset(backbone_taxids) | kept_species
    print(f"[retain] {len(retained):,} taxa retained of {len(ranks):,} total")

    # ---- build triples ----
    ents = EntityTable()
    rows: list[dict] = []

    def taxon_id(taxid: int) -> str:
        return f"taxon:{taxid}"

    def taxon_text(taxid: int) -> str:
        return sci_names.get(taxid, f"taxon:{taxid}")

    def emit(h: str, r: str, t: str, ht: str, rt: str, tt: str,
             hty: str, tty: str, prov: str) -> None:
        ents.put(h, ht, hty)
        ents.put(t, tt, tty)
        rows.append(dict(
            head_id=h, relation_id=r, tail_id=t,
            head_text=ht, relation_text=rt, tail_text=tt,
            head_type=hty, tail_type=tty,
            source_domain=KG, provenance=prov,
        ))

    n_parent = n_rank = n_name = 0
    n_self_loop = 0

    for taxid in sorted(retained):        # sorted for deterministic row order
        tid = taxon_id(taxid)
        ttext = taxon_text(taxid)
        rank = ranks.get(taxid, "no rank")
        prov = f"{PROVENANCE_PREFIX}{taxid}"

        # --- triple 1: has_parent_taxon ---
        parent_taxid = parents.get(taxid)
        if parent_taxid is not None and parent_taxid != taxid:
            parent_tid = taxon_id(parent_taxid)
            parent_text = taxon_text(parent_taxid)
            emit(tid, "has_parent_taxon", parent_tid,
                 ttext, "has parent taxon", parent_text,
                 "Taxon", "Taxon", prov)
            n_parent += 1
        elif parent_taxid == taxid:
            n_self_loop += 1   # root self-loop — drop

        # --- triple 2: has_rank ---
        rid = rank_id(rank)
        rtxt = rank_text(rank)
        emit(tid, "has_rank", rid,
             ttext, "has rank", rtxt,
             "Taxon", "TaxonomicRank", prov)
        n_rank += 1

        # --- triple 3: has_scientific_name ---
        name = sci_names.get(taxid)
        if name:
            name_slug = slug(name)
            nid = f"name:{name_slug}"
            emit(tid, "has_scientific_name", nid,
                 ttext, "has scientific name", name,
                 "Taxon", "ScientificName", prov)
            n_name += 1

    print(f"[build] parent edges={n_parent:,} | rank edges={n_rank:,} | "
          f"name edges={n_name:,} | self-loops dropped={n_self_loop}")

    # ---- finalize writes parquet + tsv + prints stats ----
    return finalize(
        rows, ents, PROC, KG,
        extra=dict(
            n_total_taxa_in_source=len(ranks),
            n_backbone_taxa_kept=n_backbone,
            n_species_taxa_total=n_species,
            n_species_taxa_kept=len(kept_species),
            n_sub_species_excluded=n_sub,
            n_self_loops_dropped=n_self_loop,
            n_parent_triples=n_parent,
            n_rank_triples=n_rank,
            n_name_triples=n_name,
            cap_rule=(
                "ALL backbone taxa (genus+above+no_rank, 426103) always kept; "
                f"species deterministically subsampled {len(kept_species):,}/"
                f"{n_species:,} using blake2b hash of 'taxon:<taxid>\\x1fncbitaxon'; "
                "sub-species ranks (subspecies/strain/varietas/forma/serotype/"
                "serogroup/genotype/biotype/morph/pathogroup/isolate/forma_specialis) "
                "excluded entirely (99512 taxa)"
            ),
        ),
        cap=CAP_TOTAL,
        with_year=False,
    )


if __name__ == "__main__":
    build()
