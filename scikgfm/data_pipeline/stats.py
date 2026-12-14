"""Per-KG stats for the Phase 0 data table + Go/No-Go gate."""
from __future__ import annotations

import json
import os

import pandas as pd

# Go/No-Go thresholds for a usable graph: at least 5,000 triples and 5 relation types.
MIN_TRIPLES = 5000
MIN_RELATIONS = 5


def compute_stats(df: pd.DataFrame, name: str, meta: dict | None = None) -> dict:
    ents = set(df["head_id"]) | set(df["tail_id"])
    rel_counts = df["relation_id"].value_counts()
    n_triples = int(len(df))
    n_relations = int(df["relation_id"].nunique())
    stats = {
        "name": name,
        "n_triples": n_triples,
        "n_entities": int(len(ents)),
        "n_relations": n_relations,
        "top_relations": {str(k): int(v) for k, v in rel_counts.head(50).items()},
        "parse_ok": n_triples > 0,
        "go_nogo_pass": n_triples >= MIN_TRIPLES and n_relations >= MIN_RELATIONS,
    }
    if meta:
        for k in ("layer", "role", "license", "source", "domains"):
            if k in meta:
                stats[k] = meta[k]
    return stats


def write_stats(stats: dict, out_path: str) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(stats, f, indent=2, ensure_ascii=False)
    flag = "PASS" if stats.get("go_nogo_pass") else "check"
    print(f"[stat] {stats['name']}: {stats['n_triples']:,} triples / "
          f"{stats['n_relations']} rel / {stats['n_entities']:,} ent  [{flag}]")
