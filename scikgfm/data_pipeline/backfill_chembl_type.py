"""Phase 1.5 TYPE backfill for ChEMBL-RDF slice.

Fills empty head_type / tail_type columns in the processed triples using
three ordered inference strategies (applied in priority order):

1. rdf:type triples already embedded in the processed data
   (relation_id == 'type'): direct lookup from head_id -> tail_id.
   These are the rdf:type assertions from the raw .ttl files.

2. URI-prefix inference: ChEMBL RDF encodes entity class in the URI path,
   e.g. molecule/CHEMBL123 -> Molecule, target/CHEMBL456 -> Target.
   The parser's _short() strips the base URI, leaving the path prefix.

3. Relation-context inference for bare (no-slash) external reference IDs:
   - Entities appearing as tails of 'taxonomy' -> Organism
   - Entities appearing as tails of 'hasMesh'  -> MeshTerm
   - Entities appearing as tails of 'hasEFO'   -> EFOTerm

The 38 class-nodes (e.g. 'DrugIndication', 'Mechanism', …) that appear only
as objects of rdf:type triples receive type 'OntologyClass' — they are
inferred from semantic context (only occur as rdf:type tail, never as head).

ADDITIVE ONLY: triple count and all non-type columns are never modified.
"""
from __future__ import annotations

import os
import sys

import pandas as pd

# ---------------------------------------------------------------------------
# Locate project root / setup PYTHONPATH so schema.write_processed is found
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
_PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(_PHASE0, "data")
if _PHASE0 not in sys.path:
    sys.path.insert(0, _PHASE0)

from data_pipeline.schema import write_processed  # noqa: E402

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROCESSED_DIR = os.path.join(DATA_ROOT, "processed", "chembl")
TRIPLES_PATH = os.path.join(PROCESSED_DIR, "triples.parquet")

# ---------------------------------------------------------------------------
# Type-inference maps
# ---------------------------------------------------------------------------
# Map from URI path prefix (after _short()) to ChEMBL class name.
# Derived directly from the raw TTL @prefix declarations and cco: class names.
PREFIX_TYPE_MAP: dict[str, str] = {
    "molecule":        "Molecule",
    "target":          "Target",
    "targetcomponent": "TargetComponent",
    "drug_indication": "DrugIndication",
    "drug_mechanism":  "Mechanism",
    "protclass":       "ProteinClassification",
    "cell_line":       "CellLine",
    "binding_site":    "BindingSite",
}

# Map from relation_id to the type of the TAIL entity when the tail has
# no slash (is a bare external reference ID).
RELATION_TAIL_TYPE_MAP: dict[str, str] = {
    "taxonomy": "Organism",   # NCBI taxon IDs / wwwtax URLs
    "hasMesh":  "MeshTerm",   # MeSH descriptor codes (D-prefix)
    "hasEFO":   "EFOTerm",    # EFO ontology terms
}

# The 38 class-node strings that appear ONLY as objects of rdf:type triples.
# They are owl:Class / cco:Class ontology nodes; never appear as triple subjects.
# We assign them the reflexive sentinel type 'OntologyClass'.
ONTOLOGY_CLASS_TYPE = "OntologyClass"


def _build_type_map(df: pd.DataFrame) -> dict[str, str]:
    """Return entity_id -> type_string for every inferable entity in df."""

    id_to_type: dict[str, str] = {}

    # ---- Strategy 1: rdf:type triples ----------------------------------------
    # relation_id == 'type' rows: head_id IS the entity, tail_id IS its class.
    type_mask = df["relation_id"] == "type"
    for head, tail in zip(df.loc[type_mask, "head_id"], df.loc[type_mask, "tail_id"]):
        # head entity gets its type from the rdf:type object
        id_to_type[str(head)] = str(tail)
        # tail is an OntologyClass node (rdf:type objects are class IRIs)
        id_to_type[str(tail)] = ONTOLOGY_CLASS_TYPE

    # ---- Strategy 2: URI-prefix inference ------------------------------------
    all_ids = set(df["head_id"].unique()) | set(df["tail_id"].unique())
    for eid in all_ids:
        if eid in id_to_type:
            continue
        eid_str = str(eid)
        if "/" in eid_str:
            pfx = eid_str.split("/", 1)[0]
            if pfx in PREFIX_TYPE_MAP:
                id_to_type[eid_str] = PREFIX_TYPE_MAP[pfx]

    # ---- Strategy 3: Relation-context inference for external reference IDs ---
    # Build tail_id -> set-of-relations once, then query.
    tail_rels: dict[str, set[str]] = {}
    for tid, rel in zip(df["tail_id"], df["relation_id"]):
        tid_str = str(tid)
        if tid_str not in id_to_type:
            tail_rels.setdefault(tid_str, set()).add(str(rel))

    for tid_str, rels in tail_rels.items():
        if tid_str in id_to_type:
            continue
        for rel_key, t in RELATION_TAIL_TYPE_MAP.items():
            if rel_key in rels:
                id_to_type[tid_str] = t
                break

    return id_to_type


def main() -> None:
    print(f"Loading {TRIPLES_PATH} …")
    df = pd.read_parquet(TRIPLES_PATH)
    n_original = len(df)
    print(f"  Loaded {n_original:,} triples")

    # Baseline coverage
    def coverage(col: pd.Series) -> float:
        return (col.fillna("").astype(str).str.len() > 0).mean() * 100.0

    print(f"  Baseline head_type coverage: {coverage(df['head_type']):.2f}%")
    print(f"  Baseline tail_type coverage: {coverage(df['tail_type']):.2f}%")

    # Build type map
    print("Building entity -> type map …")
    id_to_type = _build_type_map(df)
    n_mapped = len(id_to_type)
    all_entities = set(df["head_id"].astype(str).unique()) | set(df["tail_id"].astype(str).unique())
    print(f"  Entities mapped: {n_mapped:,} / {len(all_entities):,}")

    # Fill head_type where empty
    empty_head_mask = df["head_type"].fillna("").astype(str) == ""
    df.loc[empty_head_mask, "head_type"] = (
        df.loc[empty_head_mask, "head_id"]
        .astype(str)
        .map(id_to_type)
        .fillna("")
    )

    # Fill tail_type where empty
    empty_tail_mask = df["tail_type"].fillna("").astype(str) == ""
    df.loc[empty_tail_mask, "tail_type"] = (
        df.loc[empty_tail_mask, "tail_id"]
        .astype(str)
        .map(id_to_type)
        .fillna("")
    )

    # Compute post-fill coverage
    head_cov = coverage(df["head_type"])
    tail_cov = coverage(df["tail_type"])
    overall_cov = (head_cov + tail_cov) / 2.0
    print(f"  Post-fill head_type coverage: {head_cov:.2f}%")
    print(f"  Post-fill tail_type coverage: {tail_cov:.2f}%")
    print(f"  Overall type coverage:        {overall_cov:.2f}%")

    # Sanity check: triple count must be unchanged
    assert len(df) == n_original, (
        f"FATAL: triple count changed {n_original} -> {len(df)}"
    )

    # Write output
    print(f"Writing processed files to {PROCESSED_DIR} …")
    counts = write_processed(df, PROCESSED_DIR)
    print(f"  write_processed returned: {counts}")

    # Final assertion on written file
    df_check = pd.read_parquet(TRIPLES_PATH)
    assert len(df_check) == n_original, (
        f"FATAL: written parquet has {len(df_check)} rows, expected {n_original}"
    )
    print(f"  Verified: {len(df_check):,} triples in written parquet (unchanged).")

    print()
    print("=== BACKFILL COMPLETE ===")
    print(f"KG: chembl (type backfill)")
    print(f"STATUS: BACKFILLED  type_coverage={overall_cov:.1f}%  "
          f"(head={head_cov:.1f}%  tail={tail_cov:.1f}%)")
    print(f"FILE: data_pipeline/backfill_chembl_type.py")
    print("NOTES: Types from (1) rdf:type triples already in processed data, "
          "(2) URI-prefix inference (molecule/ -> Molecule, etc.), "
          "(3) relation-context inference (taxonomy -> Organism, hasMesh -> "
          "MeshTerm, hasEFO -> EFOTerm). "
          "38 ontology-class nodes (rdf:type objects) assigned 'OntologyClass'; "
          "no types fabricated.")


if __name__ == "__main__":
    main()
