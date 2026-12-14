"""Relation-stratified ID-disjoint train/valid/test split for every panel graph.

Protocol (deterministic, seed 20260609):
  1. deduplicate triples on (head_id, relation_id, tail_id);
  2. a graph above `cap` edges (default 250,000) is first subgraph-sampled to `cap` edges, uniformly
     at random with the same seed, so every evaluation target has a tractable size;
  3. relation-stratified 80/10/10 partition: every relation with >=3 edges appears in all three
     splits, rarer relations go entirely to train;
  4. any valid/test edge whose head, tail or relation is absent from TRAIN moves back to train, so
     every evaluation entity and relation is known to the message-passing graph.

Reads $SCIKGFM_DATA/processed/<kg>/triples.parquet, writes $SCIKGFM_DATA/splits/<kg>/id_disjoint.{parquet,json}.

  python training/build_splits.py --all           # every public panel graph that has been built
  python training/build_splits.py --only zif_orr,co2rr
  python training/build_splits.py --check --all
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scikgfm import paths  # noqa: E402
import scikgfm_folds as F  # noqa: E402

PROCESSED = paths.PROCESSED
OUT = paths.SPLITS
SEED = 20260609
RATIOS = (0.80, 0.10, 0.10)
DEFAULT_CAP = 250_000
COLS = ["head_id", "relation_id", "tail_id"]


def _subgraph_cap(df: pd.DataFrame, cap: int, seed: int) -> tuple[pd.DataFrame, bool]:
    if not cap or len(df) <= cap:
        return df, False
    rng = np.random.RandomState(seed)
    idx = rng.permutation(len(df))[:cap]
    return df.iloc[np.sort(idx)].reset_index(drop=True), True


def _stratified_partition(df: pd.DataFrame, seed: int) -> pd.Series:
    rng = np.random.RandomState(seed)
    split = np.array(["train"] * len(df), dtype=object)
    rel = df["relation_id"].astype(str).values
    for r in sorted(np.unique(rel)):
        idx = np.where(rel == r)[0]
        if len(idx) < 3:
            continue
        perm = rng.permutation(idx)
        n_val = max(1, int(RATIOS[1] * len(perm)))
        n_test = max(1, int(RATIOS[2] * len(perm)))
        split[perm[:n_val]] = "valid"
        split[perm[n_val:n_val + n_test]] = "test"
    return pd.Series(split, index=df.index)


def _filter_to_known(df: pd.DataFrame) -> pd.DataFrame:
    train = df[df.split == "train"]
    known_ent = set(train.head_id) | set(train.tail_id)
    known_rel = set(train.relation_id)
    is_eval = df.split.isin(["valid", "test"])
    unknown = is_eval & (~df.head_id.isin(known_ent) | ~df.tail_id.isin(known_ent)
                         | ~df.relation_id.isin(known_rel))
    df.loc[unknown, "split"] = "train"
    return df


def build_one(kg: str, cap: int = DEFAULT_CAP) -> dict:
    tp = os.path.join(PROCESSED, kg, "triples.parquet")
    if not os.path.exists(tp):
        raise FileNotFoundError(tp)
    df = pd.read_parquet(tp, columns=COLS).astype(str)
    n_raw = len(df)
    df = df.drop_duplicates(COLS).reset_index(drop=True)
    n_dedup = len(df)
    df, capped = _subgraph_cap(df, cap, SEED)
    df["split"] = _stratified_partition(df, SEED)
    for _ in range(3):
        before = (df.split != "train").sum()
        df = _filter_to_known(df)
        if (df.split != "train").sum() == before:
            break
    counts = df.split.value_counts().to_dict()
    train = df[df.split == "train"]
    meta = {"kg": kg, "seed": SEED, "ratios": RATIOS, "n_raw": int(n_raw), "n_dedup": int(n_dedup),
            "subgraph_capped": bool(capped), "cap": int(cap or 0), "n_after_cap": int(len(df)),
            "n_train": int(counts.get("train", 0)), "n_valid": int(counts.get("valid", 0)),
            "n_test": int(counts.get("test", 0)),
            "n_entities": int(len(set(df.head_id) | set(df.tail_id))),
            "n_relations": int(df.relation_id.nunique()),
            "n_train_relations": int(train.relation_id.nunique()),
            "split_kind": "id_disjoint_capped" if capped else "id_disjoint"}
    out_dir = os.path.join(OUT, kg)
    os.makedirs(out_dir, exist_ok=True)
    df.to_parquet(os.path.join(out_dir, "id_disjoint.parquet"), index=False)
    json.dump(meta, open(os.path.join(out_dir, "id_disjoint.json"), "w"), indent=1)
    return meta


def check_one(kg: str) -> list[str]:
    p = os.path.join(OUT, kg, "id_disjoint.parquet")
    if not os.path.exists(p):
        return [f"{kg}: MISSING"]
    df = pd.read_parquet(p)
    probs = []
    train = df[df.split == "train"]
    known_ent = set(train.head_id) | set(train.tail_id)
    known_rel = set(train.relation_id)
    for sp in ("valid", "test"):
        sub = df[df.split == sp]
        if len(sub) == 0:
            probs.append(f"{kg}: empty {sp}")
            continue
        if not set(sub.head_id).issubset(known_ent) or not set(sub.tail_id).issubset(known_ent):
            probs.append(f"{kg}: {sp} has entities unseen in train")
        if not set(sub.relation_id).issubset(known_rel):
            probs.append(f"{kg}: {sp} has relations unseen in train")
    if df.duplicated(COLS).any():
        probs.append(f"{kg}: duplicate triples across splits")
    return probs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="every public panel graph with processed triples")
    ap.add_argument("--only", default=None, help="comma-separated graph names")
    ap.add_argument("--cap", type=int, default=DEFAULT_CAP, help="pre-split edge cap; 0 disables")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.only:
        kgs = [k for k in a.only.split(",") if k]
    elif a.all:
        kgs = [k for k in F.ALL_KGS
               if os.path.exists(os.path.join(PROCESSED, k, "triples.parquet"))]
    else:
        ap.error("need --all or --only")
    if a.check:
        probs = [p for kg in kgs for p in check_one(kg)]
        if probs:
            print("PROBLEMS:\n  - " + "\n  - ".join(probs))
            raise SystemExit(1)
        print(f"[check] {len(kgs)} splits OK (eval entities and relations train-known, no cross-split duplicates)")
        return
    for kg in kgs:
        m = build_one(kg, a.cap)
        flag = "capped" if m["subgraph_capped"] else "full"
        print(f"[{kg:22s}] dedup={m['n_dedup']:>10,} {flag:6s} train={m['n_train']:>8,} "
              f"valid={m['n_valid']:>7,} test={m['n_test']:>7,} rel {m['n_train_relations']}/{m['n_relations']}")


if __name__ == "__main__":
    main()
