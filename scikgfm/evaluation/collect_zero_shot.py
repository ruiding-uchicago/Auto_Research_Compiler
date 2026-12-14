"""Aggregate zero-shot result JSONs: per-graph table and per-model median MRR / Hits@10.

    python evaluation/collect_zero_shot.py [--results-dir DIR] [--out-csv FILE]

SciKGFM rows are the fold checkpoints (scikgfm_<fold>_full), pooled into one "SciKGFM" model since
each graph is scored by exactly one of them.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scikgfm import paths  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-dir", default=os.path.join(paths.RESULTS, "zero_shot"))
    ap.add_argument("--out-csv", default=os.path.join(paths.RESULTS, "zero_shot_per_graph.csv"))
    a = ap.parse_args()

    rows = []
    for p in sorted(glob.glob(os.path.join(a.results_dir, "*.json"))):
        r = json.load(open(p))
        if not r.get("_complete") or r.get("k") != 0:
            continue
        model = "SciKGFM" if r["ckpt_name"].startswith("scikgfm_") else r["ckpt_name"]
        m = r["metrics"]
        rows.append({"model": model, "ckpt": r["ckpt_name"], "graph": r["target"], "fold": r.get("fold"),
                     "mrr": m["mrr"], "hits@10": m["hits@10"], "n_test_eval": m.get("_n_test_eval"),
                     "n_entities": r.get("n_target_entities")})
    if not rows:
        raise SystemExit(f"no complete zero-shot results in {a.results_dir}")
    os.makedirs(os.path.dirname(os.path.abspath(a.out_csv)), exist_ok=True)
    with open(a.out_csv, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)

    print(f"{'model':16s} {'graphs':>6s} {'median MRR':>10s} {'median H@10':>11s} {'mean MRR':>9s}")
    for model in sorted({r["model"] for r in rows}):
        rs = [r for r in rows if r["model"] == model]
        print(f"{model:16s} {len(rs):>6d} {st.median(r['mrr'] for r in rs):>10.4f} "
              f"{st.median(r['hits@10'] for r in rs):>11.4f} {st.mean(r['mrr'] for r in rs):>9.4f}")
    print(f"\nper-graph table -> {a.out_csv}")


if __name__ == "__main__":
    main()
