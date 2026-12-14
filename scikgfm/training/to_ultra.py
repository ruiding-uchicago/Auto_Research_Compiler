"""Convert a processed graph into ULTRA's raw input, as a pretraining source or an evaluation target.

  role="tgt"  evaluation target. train/valid/test come from the relation-stratified ID-disjoint split
              written by build_splits.py ($SCIKGFM_DATA/splits/<kg>/id_disjoint.parquet).
  role="src"  pretraining source. Only the TRAIN graph is consumed; the 90/5/5 valid/test slices exist
              so ULTRA has the files. Sources are subgraph-sampled to an edge cap that bounds GPU memory
              (NBFNet propagates a [batch x num_nodes] tensor). Pretraining uses cap=100,000.

Output: $SCIKGFM_DATA/ultra/<dataset_id>/raw/{train,valid,test}.txt  (head<TAB>rel<TAB>tail, integer ids)
        $SCIKGFM_DATA/ultra/<dataset_id>/vocab/{entities,relations}.tsv  (int_id<TAB>original id)
  dataset_id = "<kg>__tgt"                      uncapped target
             = "<kg>__tgt__cap<cap>__s<seed>"   capped target
             = "<kg>__tgt__k<shots>__s<seed>"   few-shot target (k support edges per relation)
             = "<kg>__src__cap<cap>__s<seed>"   pretraining source
  A "__dl" suffix marks a target whose eval edges had cross-boundary overlap removed.

Ids are remapped to integers because some processed ids carry free text; the original strings are
kept in vocab/.

  python training/to_ultra.py --kg zif_orr --role tgt
  python training/to_ultra.py --kg pubchem --role src --cap 100000 --seed 1
  python training/to_ultra.py --all-targets
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import deque

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scikgfm import paths  # noqa: E402

PROCESSED = paths.PROCESSED
SPLITS = paths.SPLITS
DATA = paths.ULTRA_DATA
COLS = ["head_id", "relation_id", "tail_id"]
DEFAULT_CAP = 250_000   # default source edge cap; the pretraining driver passes cap=100,000
SAMPLE_SEED = 20260609


def _write_int_tsv(df: pd.DataFrame, path: str, emap: dict, rmap: dict):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    out = pd.DataFrame({0: df["head_id"].map(emap), 1: df["relation_id"].map(rmap),
                        2: df["tail_id"].map(emap)})
    out.to_csv(path, sep="\t", header=False, index=False)
    return len(out)


def _build_vocab(*frames: pd.DataFrame) -> tuple[dict, dict, int]:
    """Deterministic string->int maps over the union of frames. Returns (emap, rmap, n_bad)."""
    cat = pd.concat(frames, ignore_index=True)
    ents = sorted(map(str, pd.unique(pd.concat([cat["head_id"], cat["tail_id"]], ignore_index=True))))
    rels = sorted(map(str, pd.unique(cat["relation_id"])))
    n_bad = sum(("\t" in x or "\n" in x or "\r" in x) for x in ents + rels)
    return {e: i for i, e in enumerate(ents)}, {r: i for i, r in enumerate(rels)}, n_bad


def _save_vocab(out_dir: str, emap: dict, rmap: dict):
    vd = os.path.join(out_dir, "vocab")
    os.makedirs(vd, exist_ok=True)

    def _san(s):
        return str(s).replace("\t", " ").replace("\n", " ").replace("\r", " ")
    pd.DataFrame({"int_id": list(emap.values()), "orig": [_san(k) for k in emap]}
                 ).to_csv(os.path.join(vd, "entities.tsv"), sep="\t", index=False)
    pd.DataFrame({"int_id": list(rmap.values()), "orig": [_san(k) for k in rmap]}
                 ).to_csv(os.path.join(vd, "relations.tsv"), sep="\t", index=False)


def dataset_id(kg: str, role: str, cap: int, seed: int, shots: int = None) -> str:
    if role == "tgt":
        if shots:
            return f"{kg}__tgt__k{shots}__s{seed}"
        return f"{kg}__tgt" if not cap else f"{kg}__tgt__cap{cap}__s{seed}"
    return f"{kg}__src__cap{cap}__s{seed}"


def _subgraph_sample(df: pd.DataFrame, cap: int, seed: int,
                     mode: str = "uniform") -> tuple[pd.DataFrame, bool]:
    """Deterministically subsample a graph to an edge budget.

    mode="uniform" (default, used for every released checkpoint and table): keep <=cap edges drawn
    uniformly at random. mode="connected": grow a connected subgraph by BFS to the node count the
    uniform sample would produce and keep every induced edge, so the candidate set is unchanged while
    large sparse graphs keep their paths.
    """
    if cap is None or len(df) <= cap:
        return df, False
    rng = np.random.RandomState(seed)
    if mode == "uniform":
        idx = rng.permutation(len(df))[:cap]
        return df.iloc[np.sort(idx)].reset_index(drop=True), True

    u = df.iloc[rng.permutation(len(df))[:cap]]
    budget = len(pd.unique(pd.concat([u.head_id, u.tail_id], ignore_index=True)))
    h = df.head_id.to_numpy(); tl = df.tail_id.to_numpy()
    adj = {}
    for i, (a, b) in enumerate(zip(h, tl)):
        adj.setdefault(a, []).append(i)
        adj.setdefault(b, []).append(i)
    order = rng.permutation(list(adj.keys()))
    keep_nodes, qi = set(), 0
    while len(keep_nodes) < budget and qi < len(order):
        seed_node = order[qi]; qi += 1
        if seed_node in keep_nodes:
            continue
        q = deque([seed_node]); keep_nodes.add(seed_node)
        while q and len(keep_nodes) < budget:
            cur = q.popleft()
            for ei in adj.get(cur, ()):
                other = tl[ei] if h[ei] == cur else h[ei]
                if other not in keep_nodes:
                    if len(keep_nodes) >= budget:
                        break
                    keep_nodes.add(other); q.append(other)
    mask = np.fromiter((a in keep_nodes and b in keep_nodes for a, b in zip(h, tl)),
                       dtype=bool, count=len(df))
    return df[mask].reset_index(drop=True), True


def build(kg: str, role: str, cap: int = DEFAULT_CAP, seed: int = SAMPLE_SEED,
          out_root: str = DATA, shots: int = None, drop_leaked: str = None) -> dict:
    """Write one ULTRA dataset and return its metadata.

    role="tgt": cap=DEFAULT_CAP means uncapped. A positive cap subgraph-samples the target's TRAIN
    (message-passing) graph; eval edges are then restricted to entities and relations that survive.
    shots=K keeps K support edges per relation (few-shot). drop_leaked is the path of a
    <fold>/<kg>.leaked.parquet written by crossboundary_dedup.py; those triples are removed from
    valid/test so the zero-shot score is free of cross-boundary overlap.
    """
    if role == "tgt" and cap == DEFAULT_CAP:
        cap = None
    did = dataset_id(kg, role, cap, seed, shots)
    if role == "tgt" and drop_leaked and os.path.exists(drop_leaked):
        did = did + "__dl"
    raw = os.path.join(out_root, did, "raw")

    if role == "tgt":
        sp = os.path.join(SPLITS, kg, "id_disjoint.parquet")
        if not os.path.exists(sp):
            raise FileNotFoundError(f"no id_disjoint split for {kg}; run training/build_splits.py")
        df = pd.read_parquet(sp)
        tr = df[df.split == "train"]; va = df[df.split == "valid"]; te = df[df.split == "test"]
        sampled = False
        if shots:
            rng = np.random.RandomState(seed)
            tr = tr.reset_index(drop=True)
            keep = []
            for _, grp in tr.groupby("relation_id"):
                keep.extend(rng.permutation(grp.index.to_numpy())[:shots])
            tr = tr.loc[sorted(keep)].reset_index(drop=True)
            sampled = True
        elif cap and len(tr) > cap:
            tr, sampled = _subgraph_sample(tr.reset_index(drop=True), cap, seed)
        if shots or (cap and sampled):
            kent = set(tr.head_id) | set(tr.tail_id); krel = set(tr.relation_id)

            def _keep(x):
                return x[x.head_id.isin(kent) & x.tail_id.isin(kent) & x.relation_id.isin(krel)]
            va, te = _keep(va), _keep(te)
        if drop_leaked and os.path.exists(drop_leaked):
            lk = pd.read_parquet(drop_leaked)[COLS]
            lkset = set(map(tuple, lk.itertuples(index=False, name=None)))

            def _drop(x):
                if not lkset:
                    return x
                m = [t not in lkset for t in x[COLS].itertuples(index=False, name=None)]
                return x[pd.Series(m, index=x.index)]
            va, te = _drop(va), _drop(te)
    else:
        tp = os.path.join(PROCESSED, kg, "triples.parquet")
        df = pd.read_parquet(tp, columns=COLS).astype(str).drop_duplicates(COLS).reset_index(drop=True)
        df, sampled = _subgraph_sample(df, cap, seed)
        rng = np.random.RandomState(seed + 1)
        perm = rng.permutation(len(df))
        nv = max(1, int(0.05 * len(df))); ns = max(1, int(0.05 * len(df)))
        va = df.iloc[perm[:nv]]; te = df.iloc[perm[nv:nv + ns]]; tr = df.iloc[perm[nv + ns:]]

    emap, rmap, n_bad = _build_vocab(tr, va, te)
    nt = _write_int_tsv(tr, os.path.join(raw, "train.txt"), emap, rmap)
    nv = _write_int_tsv(va, os.path.join(raw, "valid.txt"), emap, rmap)
    ns = _write_int_tsv(te, os.path.join(raw, "test.txt"), emap, rmap)
    _save_vocab(os.path.join(out_root, did), emap, rmap)
    meta = {"dataset_id": did, "kg": kg, "role": role,
            "n_train": nt, "n_valid": nv, "n_test": ns,
            "n_entities": int(len(emap)), "n_relations": int(len(rmap)),
            "n_ids_with_embedded_whitespace": int(n_bad),
            "cap": cap if role == "src" else None,
            "subgraph_sampled": bool(sampled),
            "sample_seed": seed if role == "src" else None}
    json.dump(meta, open(os.path.join(out_root, did, "meta.json"), "w"), indent=1)
    return meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kg")
    ap.add_argument("--role", choices=["tgt", "src"])
    ap.add_argument("--cap", type=int, default=DEFAULT_CAP)
    ap.add_argument("--seed", type=int, default=SAMPLE_SEED)
    ap.add_argument("--all-targets", action="store_true",
                    help="build the uncapped target dataset of every panel graph that has a split")
    args = ap.parse_args()
    if args.all_targets:
        import scikgfm_folds as F
        for kg in F.ALL_KGS:
            if not os.path.exists(os.path.join(SPLITS, kg, "id_disjoint.parquet")):
                print(f"[skip {kg}] no split"); continue
            m = build(kg, "tgt")
            print(f"[tgt {kg:22s}] train={m['n_train']:>9} valid={m['n_valid']:>7} "
                  f"test={m['n_test']:>7} ents={m['n_entities']:>9} rel={m['n_relations']}")
        return
    if not args.kg or not args.role:
        ap.error("need --kg and --role (or --all-targets)")
    print(json.dumps(build(args.kg, args.role, args.cap, args.seed), indent=1))


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main()
