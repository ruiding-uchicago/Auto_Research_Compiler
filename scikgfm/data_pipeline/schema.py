"""Unified triple schema shared by every KG parser.

Every parser emits rows with these columns. IDs are KG-local strings (no global
entity resolution across graphs; every graph keeps its own id space).
Property-table sources represent a measured value as a literal tail node:
    head=material, relation=has_<property>, tail=<value> (tail_type="value").
"""
from __future__ import annotations

import os
from dataclasses import dataclass, asdict
from typing import Iterable

import pandas as pd

COLUMNS = [
    "head_id", "relation_id", "tail_id",
    "head_text", "relation_text", "tail_text",
    "head_type", "tail_type",
    "source_domain", "provenance",
]

# Phase 0.5 provenance harvest: optional, additive columns. A parser/harvester may
# attach a per-edge source-paper year and/or DOI; absent for KGs without provenance.
# Never required; _coerce preserves them only when present, never drops the core 10.
OPTIONAL_COLUMNS = ["year", "doi"]


@dataclass(slots=True)
class Triple:
    head_id: str
    relation_id: str
    tail_id: str
    head_text: str = ""
    relation_text: str = ""
    tail_text: str = ""
    head_type: str = ""
    tail_type: str = ""
    source_domain: str = ""
    provenance: str = ""


def triples_to_frame(triples: Iterable[Triple]) -> pd.DataFrame:
    df = pd.DataFrame([asdict(t) for t in triples], columns=COLUMNS)
    return _coerce(df)


def _coerce(df: pd.DataFrame) -> pd.DataFrame:
    for c in COLUMNS:
        if c not in df.columns:
            df[c] = ""
    # Phase 0.5: preserve optional provenance columns (year/doi) when present;
    # never required, never dropped if a harvested parser emits them.
    present_opt = [c for c in OPTIONAL_COLUMNS if c in df.columns]
    df = df[COLUMNS + present_opt]
    for c in COLUMNS + present_opt:
        df[c] = df[c].astype("string").fillna("")
    return df


def write_processed(df: pd.DataFrame, out_dir: str) -> dict:
    """Write triples.parquet + entities.tsv + relations.tsv. Returns counts."""
    os.makedirs(out_dir, exist_ok=True)
    df = _coerce(df)
    before = len(df)
    df = df.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    df.to_parquet(os.path.join(out_dir, "triples.parquet"), index=False)

    heads = df[["head_id", "head_text", "head_type"]].rename(
        columns={"head_id": "id", "head_text": "text", "head_type": "type"})
    tails = df[["tail_id", "tail_text", "tail_type"]].rename(
        columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"})
    ents = (pd.concat([heads, tails], ignore_index=True)
            .drop_duplicates(subset=["id"]).reset_index(drop=True))
    ents.to_csv(os.path.join(out_dir, "entities.tsv"), sep="\t", index=False)

    rels = df[["relation_id", "relation_text"]].drop_duplicates(
        subset=["relation_id"]).reset_index(drop=True)
    rels.to_csv(os.path.join(out_dir, "relations.tsv"), sep="\t", index=False)

    return {
        "n_triples_raw": int(before),
        "n_triples": int(len(df)),
        "n_entities": int(len(ents)),
        "n_relations": int(len(rels)),
    }
