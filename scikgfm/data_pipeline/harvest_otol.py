"""Phase 0 — Open Tree of Life reference taxonomy (OTT) harvest.

Source
------
Open Tree of Life Reference Taxonomy (OTT) version 3.7.3, released 2025-12-20.

    https://tree.opentreeoflife.org/
    https://files.opentreeoflife.org/ott/ott3.7.3/ott3.7.3.tgz
        taxonomy.tsv  (4,529,570 taxa)

Primary citation: Hinchliff, C.E. et al. "Synthesis of phylogeny and taxonomy into
a comprehensive tree of life." PNAS 112, 12764-12769 (2015).
https://doi.org/10.1073/pnas.1423041112

License (VERIFIED)
------------------
The `properties.json` file distributed with the release contains verbatim:
    "legal": "cc0"
This is confirmed on the Open Tree website and is consistent with the Open Tree
of Life project's long-standing CC0 dedication for all taxonomy data.
Registry license string: "CC0-1.0".  redistribute=True.

Download (idempotent; taxonomy.tsv cached under data/raw/otol/ott3.7.3/):
    mkdir -p data/raw/otol
    curl -L -o data/raw/otol/ott3.7.3.tgz \\
        https://files.opentreeoflife.org/ott/ott3.7.3/ott3.7.3.tgz
    cd data/raw/otol && tar -xzf ott3.7.3.tgz ott3.7.3/taxonomy.tsv

File used: taxonomy.tsv, pipe-delimited with |, columns:
    uid | parent_uid | name | rank | sourceinfo | uniqname | flags |

Triple schema
-------------
Three relation types, all unconditional (no reification per harvest conventions §4):

  1. ott:<ottid>   --child_of-->       ott:<parent_ottid>
     The parent-child edge in the OTT tree (child points to parent, i.e. "is
     classified under").  Root (uid=805080, "life") has no parent_uid, so its
     edge is dropped.

  2. ott:<ottid>   --has_rank-->       class:rank/<slug>
     The biological rank (species, genus, family, …, no_rank).
     Slugged with slug() so "no rank - terminal" → "class:rank/no_rank_-_terminal".

  3. ott:<ottid>   --has_ncbi_id-->    taxon:<ncbi_taxid>
     Cross-reference to the NCBI Taxonomy namespace, extracted from the
     `sourceinfo` field (e.g. "silva:X,ncbi:131567,gbif:3" → taxon:131567).
     This reuses the corpus-wide `taxon:` prefix (shared with ncbitaxon and
     cellosaurus) and thereby bridges OTT organisms to the NCBI-keyed subgraphs
     in the corpus.  Only emitted when a positive (>0) NCBI id is present.

Entity-ID prefixes used
-----------------------
  ott:    Open Tree of Life taxon, keyed by numeric OTT uid.
          type = Taxon.

  class:  Rank category entities (e.g. class:rank/species, class:rank/genus).
          Slash in the id body is valid per the ID_RE pattern in the validator.
          type = TaxonomicRank.
          NEW to this KG: class:rank/no_rank_-_terminal for OTT terminal nodes.

  taxon:  NCBI Taxonomy node (cross-reference bridge), keyed by NCBI taxid.
          type = NCBITaxon.
          Reused prefix from ncbitaxon and cellosaurus — these nodes connect OTT
          to the ncbitaxon KG wherever OTT and NCBI share a taxid.

No continuous quantities → NO binning (harvest conventions §3).
No conditional measurements → no reification (harvest conventions §4).
Not trajectory data (harvest conventions §5 not applicable).

Cap rule (harvest conventions §6 — ≤2 M triples)
------------------------------------------
Full taxonomy has 4,529,570 taxa.  At 2-3 triples/taxon that is 9–14 M triples,
far above the 2 M cap.  Two-stage deterministic restriction:

STAGE 1 — Exclude sub-species and infra-species ranks entirely:
    Excluded ranks: subspecies (23,742), varietas (7,347), forma (445),
    no rank - terminal (126,339), species group (326), species subgroup (125),
    section (356), subsection (25), forma specialis (0 in this release).
    Total excluded: 158,705 taxa.
    Rationale: these are below or orthogonal to standard Linnaean species resolution;
    parent lineages (species and above) are fully retained so no gap is introduced.
    After STAGE 1: 4,370,865 taxa eligible.

STAGE 2 — Species budget cap.
    ALL 567,158 backbone (non-species, non-sub-species) taxa are always kept.
    Backbone estimated triples ≈ 1,246,128 (567,158×2 −1 root-edge + 111,813 NCBI edges).
    Species budget = floor((2,000,000 − 1,246,128) / 2.45) ≈ 307,742 species.
      (2.45 = avg triples per species = 2 base + 0.452 NCBI fraction)
    3,803,707 species → deterministically subsample to SPECIES_BUDGET using blake2b
    keyed hash on "ott:<ottid>\x1fotol" (same algorithm as kg_common.deterministic_subsample
    so the selection is reproducible and uniform).
    After STAGE 2: ~875,000 taxa total.

Final triple count: ≤ 2,000,000 (exact count printed by finalize()).

Run
---
    python data_pipeline/harvest_otol.py
"""
from __future__ import annotations

import hashlib
import os
import re
import sys

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
sys.path.insert(0, _HERE)

from kg_common import EntityTable, clean_text, finalize, slug

RAW  = os.path.join(DATA_ROOT, "raw",  "otol", "ott3.7.3")
PROC = os.path.join(DATA_ROOT, "processed", "otol")
KG   = "otol"

TAXONOMY_TSV = os.path.join(RAW, "taxonomy.tsv")

# OTT uid of the root node ("life"); it has no parent row → child_of edge dropped
ROOT_UID = 805080

# Sub-species / infra-species ranks excluded by STAGE 1
SUB_SPECIES_RANKS: frozenset[str] = frozenset({
    "subspecies",
    "varietas",
    "forma",
    "forma specialis",
    "no rank - terminal",
    "species group",
    "species subgroup",
    "section",
    "subsection",
})

# Triple budget
CAP_TOTAL = 2_000_000

# Heuristic avg triples-per-species (base 2 + NCBI fraction):
# 1,720,425 NCBI-mapped / 3,803,707 species ≈ 0.452 extra triple per species
# → avg ≈ 2.452
AVG_SPECIES_TRIPLES = 2.452

# Provenance prefix
PROV_PFX = "otol#"

# Regex to extract the first ncbi:<taxid> from the sourceinfo column
_NCBI_RE = re.compile(r"\bncbi:(\d+)\b")


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------

def _parse_line(line: str) -> list[str]:
    """OTT taxonomy.tsv: fields separated by '\\t|\\t', trailing '\\t|\\n'."""
    return [p.strip() for p in line.rstrip("\n\t|").split("\t|\t")]


def _extract_ncbi(sourceinfo: str) -> str | None:
    """Return the numeric NCBI taxid from sourceinfo, or None if absent / zero."""
    m = _NCBI_RE.search(sourceinfo)
    if m:
        v = int(m.group(1))
        return str(v) if v > 0 else None
    return None


# ---------------------------------------------------------------------------
# Deterministic species subsampling
# ---------------------------------------------------------------------------

def _blake2b_hash(s: str) -> bytes:
    return hashlib.blake2b(s.encode(), digest_size=8).digest()


def select_species(species_uids: list[int], budget: int) -> frozenset[int]:
    """Deterministic uniform subsample of species by blake2b(ott:<uid>\\x1fotol)."""
    if len(species_uids) <= budget:
        return frozenset(species_uids)
    keyed = [(u, _blake2b_hash(f"ott:{u}\x1f{KG}")) for u in species_uids]
    keyed.sort(key=lambda x: x[1])         # stable sort by hash bytes
    selected = frozenset(u for u, _ in keyed[:budget])
    print(
        f"[cap] species subsample: {len(species_uids):,} -> {len(selected):,} "
        f"({len(selected) / len(species_uids):.2%} retained, blake2b keyed hash, "
        f"key='ott:<uid>\\x1f{KG}')"
    )
    return selected


# ---------------------------------------------------------------------------
# ID / text helpers
# ---------------------------------------------------------------------------

def ott_id(uid: int) -> str:
    return f"ott:{uid}"


def rank_id(rank: str) -> str:
    return f"class:rank/{slug(rank)}"


def rank_text(rank: str) -> str:
    return rank if rank else "no rank"


# ---------------------------------------------------------------------------
# Main build
# ---------------------------------------------------------------------------

def load_taxonomy() -> tuple[
    dict[int, int],       # uid -> parent_uid  (missing for root)
    dict[int, str],       # uid -> rank
    dict[int, str],       # uid -> name
    dict[int, str | None],# uid -> ncbi_taxid (None if absent)
]:
    """Single-pass parse of taxonomy.tsv."""
    parents: dict[int, int]       = {}
    ranks:   dict[int, str]       = {}
    names:   dict[int, str]       = {}
    ncbis:   dict[int, str | None] = {}

    with open(TAXONOMY_TSV, encoding="utf-8", errors="replace") as fh:
        fh.readline()               # skip header
        for line in fh:
            parts = _parse_line(line)
            if len(parts) < 4:
                continue
            try:
                uid = int(parts[0])
            except ValueError:
                continue
            parent_str = parts[1]
            name       = clean_text(parts[2]) if len(parts) > 2 else f"ott:{parts[0]}"
            rank       = parts[3].strip()          if len(parts) > 3 else "no rank"
            sourceinfo = parts[4]                  if len(parts) > 4 else ""

            if parent_str:
                try:
                    parents[uid] = int(parent_str)
                except ValueError:
                    pass

            ranks[uid] = rank if rank else "no rank"
            names[uid] = name or f"ott:{uid}"
            ncbis[uid] = _extract_ncbi(sourceinfo)

    print(f"[load] {len(ranks):,} taxa parsed from taxonomy.tsv")
    return parents, ranks, names, ncbis


def build() -> dict:
    # ---- load ----
    parents, ranks, names, ncbis = load_taxonomy()

    # ---- partition ----
    species_uids:    list[int] = []
    backbone_uids:   list[int] = []
    n_excluded = 0

    for uid, rank in ranks.items():
        if rank in SUB_SPECIES_RANKS:
            n_excluded += 1
        elif rank == "species":
            species_uids.append(uid)
        else:
            backbone_uids.append(uid)

    n_backbone = len(backbone_uids)
    n_species  = len(species_uids)
    print(
        f"[partition] backbone={n_backbone:,} | species={n_species:,} "
        f"| sub-species excluded={n_excluded:,}"
    )

    # ---- STAGE 2: compute species budget ----
    backbone_ncbi_count = sum(1 for u in backbone_uids if ncbis.get(u))
    backbone_triples_est = n_backbone * 2 - 1 + backbone_ncbi_count  # -1 for root
    species_budget = max(0, int((CAP_TOTAL - backbone_triples_est) / AVG_SPECIES_TRIPLES))
    print(
        f"[cap] backbone triples est {backbone_triples_est:,}; "
        f"species budget = {species_budget:,}"
    )

    kept_species = select_species(species_uids, species_budget)
    retained: frozenset[int] = frozenset(backbone_uids) | kept_species
    print(f"[retain] {len(retained):,} taxa retained of {len(ranks):,} total")

    # ---- build triples ----
    ents  = EntityTable()
    rows: list[dict] = []

    def emit(h: str, r: str, t: str,
             ht: str, rt: str, tt: str,
             hty: str, tty: str, prov: str) -> None:
        ents.put(h, ht, hty)
        ents.put(t, tt, tty)
        rows.append(dict(
            head_id=h, relation_id=r, tail_id=t,
            head_text=ht, relation_text=rt, tail_text=tt,
            head_type=hty, tail_type=tty,
            source_domain=KG, provenance=prov,
        ))

    n_child   = 0
    n_rank    = 0
    n_ncbi    = 0
    n_no_par  = 0

    for uid in sorted(retained):        # sorted for deterministic row order
        oid   = ott_id(uid)
        oname = names.get(uid, f"ott:{uid}")
        rank  = ranks.get(uid, "no rank")
        prov  = f"{PROV_PFX}{uid}"

        # --- triple 1: child_of (parent relationship) ---
        par = parents.get(uid)
        if par is not None and par != uid:
            pid   = ott_id(par)
            pname = names.get(par, f"ott:{par}")
            emit(oid, "child_of", pid,
                 oname, "child of", pname,
                 "Taxon", "Taxon", prov)
            n_child += 1
        else:
            n_no_par += 1   # root or missing parent — drop edge

        # --- triple 2: has_rank ---
        rid   = rank_id(rank)
        rtxt  = rank_text(rank)
        emit(oid, "has_rank", rid,
             oname, "has rank", rtxt,
             "Taxon", "TaxonomicRank", prov)
        n_rank += 1

        # --- triple 3: has_ncbi_id (bridge to ncbitaxon / cellosaurus) ---
        ncbi_txid = ncbis.get(uid)
        if ncbi_txid:
            ncbi_id   = f"taxon:{ncbi_txid}"
            # Best text: use name of OTT taxon (NCBI name may differ)
            emit(oid, "has_ncbi_id", ncbi_id,
                 oname, "has ncbi id", ncbi_txid,
                 "Taxon", "NCBITaxon", prov)
            n_ncbi += 1

    print(
        f"[build] child_of edges={n_child:,} | has_rank edges={n_rank:,} | "
        f"has_ncbi_id edges={n_ncbi:,} | no-parent dropped={n_no_par}"
    )

    return finalize(
        rows, ents, PROC, KG,
        extra=dict(
            source_version="ott3.7.3",
            n_total_taxa_in_source=len(ranks),
            n_backbone_taxa_kept=n_backbone,
            n_species_taxa_total=n_species,
            n_species_taxa_kept=len(kept_species),
            n_sub_species_excluded=n_excluded,
            n_no_parent_dropped=n_no_par,
            n_child_triples=n_child,
            n_rank_triples=n_rank,
            n_ncbi_id_triples=n_ncbi,
            cap_rule=(
                "STAGE 1: sub-species ranks excluded (subspecies/varietas/forma/"
                "no rank - terminal/species group/species subgroup/section/subsection), "
                f"{n_excluded:,} taxa; "
                "STAGE 2: ALL backbone (genus+above+no_rank) taxa always kept "
                f"({n_backbone:,}); species deterministically subsampled "
                f"{len(kept_species):,}/{n_species:,} using blake2b hash of "
                f"'ott:<uid>\\x1fotol'; cap=2,000,000 triples"
            ),
            license_verified="CC0-1.0 from properties.json field 'legal':'cc0'",
            retrieved_at="2026-07-22",
            ott_version_url="https://files.opentreeoflife.org/ott/ott3.7.3/",
            ncbi_bridge_note=(
                "has_ncbi_id -> taxon:<ncbi_taxid> reuses the corpus-wide 'taxon:' "
                "prefix (ncbitaxon, cellosaurus) so OTT taxa bridge to NCBI-keyed "
                "subgraphs without additional canonicalization"
            ),
        ),
        cap=CAP_TOTAL,
        with_year=False,
    )


if __name__ == "__main__":
    build()
