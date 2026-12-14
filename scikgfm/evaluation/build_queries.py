"""Build the per-graph query panel used for confidence gating and reranking (Appendix A.21.2-A.21.3).

Per graph: take the test split, remove cross-boundary overlap triples, draw up to 150 test triples
with numpy default_rng(20260726), and emit both a tail query (h, r, ?) and a head query (?, r, t) for
each. Over the 150-graph panel this yields 36,560 queries.

Output: $SCIKGFM_DATA/queries/<kg>.jsonl, one query per line:
  kg, qid, direction, query_text, relation, relation_text, known_id, known_text, true_id, true_text

    python evaluation/build_queries.py               # every panel graph with a split
    python evaluation/build_queries.py --kg zif_orr
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "training"))
sys.path.insert(0, os.path.dirname(HERE))
from scikgfm import paths  # noqa: E402
from data_pipeline.tsv_path import ents as _ents  # noqa: E402
import scikgfm_folds as F  # noqa: E402

SEED = 20260726
N_TRIPLES = 150
KEY = ["head_id", "relation_id", "tail_id"]


def load_maps(kg):
    e = pd.read_csv(_ents(os.path.join(paths.PROCESSED, kg)), sep="\t", dtype=str, keep_default_na=False)
    c = list(e.columns)
    txt = dict(zip(e[c[0]], e[c[1] if len(c) > 1 else c[0]]))
    typ = dict(zip(e[c[0]], e[c[2] if len(c) > 2 else c[0]]))
    r = pd.read_csv(os.path.join(paths.PROCESSED, kg, "relations.tsv"), sep="\t", dtype=str, keep_default_na=False)
    return txt, typ, dict(zip(r.iloc[:, 0], r.iloc[:, 1]))


def leaked_set(kg):
    fold = F.fold_of(kg)
    p = os.path.join(paths.DEDUP, fold, f"{kg}.leaked.parquet") if fold else None
    if p and os.path.exists(p):
        return set(map(tuple, pd.read_parquet(p)[KEY].itertuples(index=False, name=None)))
    return set()


def build_kg(kg, n_triples=N_TRIPLES):
    sp = os.path.join(paths.SPLITS, kg, "id_disjoint.parquet")
    if not os.path.exists(sp):
        return None
    df = pd.read_parquet(sp)
    txt, typ, rtx = load_maps(kg)
    test = df[df.split == "test"].reset_index(drop=True)
    lk = leaked_set(kg)
    if lk:
        keep = [t not in lk for t in test[KEY].itertuples(index=False, name=None)]
        test = test[pd.Series(keep, index=test.index)].reset_index(drop=True)
    rng = np.random.default_rng(SEED)
    idx = rng.permutation(len(test))[:n_triples]
    out = []
    for i in idx:
        h, r, t = test.head_id[i], test.relation_id[i], test.tail_id[i]
        rtext = rtx.get(r, r)
        for role in ("tail", "head"):
            known, true_e = (h, t) if role == "tail" else (t, h)
            kt = f"{txt.get(known, known)} [{typ.get(known, '')}]".strip()
            q = f"{kt} {rtext} what?" if role == "tail" else f"what {rtext} {kt} ?"
            out.append({"kg": kg, "qid": f"{kg}_{len(out)}", "direction": role, "query_text": q,
                        "relation": r, "relation_text": rtext,
                        "known_id": known, "known_text": txt.get(known, known),
                        "true_id": true_e, "true_text": txt.get(true_e, true_e)})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kg", default=None)
    ap.add_argument("--n-triples", type=int, default=N_TRIPLES)
    a = ap.parse_args()
    os.makedirs(paths.QUERIES, exist_ok=True)
    total = 0
    for kg in ([a.kg] if a.kg else F.ALL_KGS):
        rows = build_kg(kg, a.n_triples)
        if rows is None:
            print(f"{kg:22s} skip (no split)")
            continue
        with open(os.path.join(paths.QUERIES, f"{kg}.jsonl"), "w") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        total += len(rows)
        print(f"{kg:22s} {len(rows):4d} queries")
    print(f"total {total} queries -> {paths.QUERIES}")


if __name__ == "__main__":
    main()
