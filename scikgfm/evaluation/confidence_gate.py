"""Label-free confidence gating of SciKGFM predictions (Appendix A.21.2, Table A40).

Each query's confidence is read off SciKGFM's own top-20 score vector, never off the answer:
  entropy   softmax entropy of the top-20 scores (lower = more confident)
  margin    top-1 score minus top-2 score (higher = more confident)
Two null orderings sharpen the result:
  random      uniform shuffle (seeded)
  candidates  candidate-set size, smallest first (a pure difficulty proxy)
For each ordering, the reported number is the MRR of the most-confident X% of queries.
A second table splits the queries into four equal strata by candidate-set size and applies margin
triage within each stratum.

Input: $SCIKGFM_DATA/topm/<kg>.jsonl from dump_topm.py (fields retriever_rr, topm_scores, n_candidates).

    python evaluation/confidence_gate.py [--topm-dir DIR] [--out-json FILE]
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scikgfm import paths  # noqa: E402

COVERAGES = (0.05, 0.10, 0.20, 0.50)


def entropy(scores):
    m = max(scores)
    e = [math.exp(s - m) for s in scores]
    z = sum(e)
    return -sum((x / z) * math.log(x / z) for x in e if x > 0)


def margin(scores):
    return scores[0] - scores[1] if len(scores) > 1 else float("inf")


def load(topm_dir):
    rows = []
    for p in sorted(glob.glob(os.path.join(topm_dir, "*.jsonl"))):
        for line in open(p):
            q = json.loads(line)
            s = q["topm_scores"]
            rows.append({"rr": q["retriever_rr"], "entropy": entropy(s), "margin": margin(s),
                         "n_cand": q["n_candidates"]})
    return rows


def mrr_at(order, rows, cov):
    k = max(1, int(round(cov * len(order))))
    return sum(rows[i]["rr"] for i in order[:k]) / k


def orderings(rows, seed):
    idx = list(range(len(rows)))
    rnd = idx[:]
    random.Random(seed).shuffle(rnd)
    return {
        "random (null A)": rnd,
        "candidate-set size (null B)": sorted(idx, key=lambda i: rows[i]["n_cand"]),
        "top-1 minus top-2 margin": sorted(idx, key=lambda i: -rows[i]["margin"]),
        "softmax entropy": sorted(idx, key=lambda i: rows[i]["entropy"]),
    }


def stratified(rows, n_strata=4, cov=0.10):
    by_size = sorted(range(len(rows)), key=lambda i: rows[i]["n_cand"])
    step = len(by_size) // n_strata
    out = []
    for s in range(n_strata):
        part = by_size[s * step:(s + 1) * step] if s < n_strata - 1 else by_size[s * step:]
        base = sum(rows[i]["rr"] for i in part) / len(part)
        tri = sorted(part, key=lambda i: -rows[i]["margin"])
        top = mrr_at(tri, rows, cov)
        out.append({"stratum": s + 1, "n": len(part),
                    "candidates": [rows[part[0]]["n_cand"], rows[part[-1]]["n_cand"]],
                    "stratum_mrr": round(base, 3), f"top{int(cov * 100)}pct_by_margin": round(top, 3),
                    "lift_pct": round(100 * (top / base - 1), 0)})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topm-dir", default=paths.TOPM)
    ap.add_argument("--seed", type=int, default=0, help="seed of the random null ordering")
    ap.add_argument("--out-json", default=os.path.join(paths.RESULTS, "confidence_gate.json"))
    a = ap.parse_args()
    rows = load(a.topm_dir)
    if not rows:
        raise SystemExit(f"no top-m dumps in {a.topm_dir}; run evaluation/dump_topm.py first")
    pooled = sum(r["rr"] for r in rows) / len(rows)
    table = {name: {f"{int(c * 100)}%": round(mrr_at(o, rows, c), 3) for c in COVERAGES}
             for name, o in orderings(rows, a.seed).items()}
    strata = stratified(rows)
    print(f"{len(rows)} queries, pooled MRR {pooled:.4f}\n")
    print(f"{'ordering':32s}" + "".join(f"{f'{int(c * 100)}%':>8s}" for c in COVERAGES))
    for name, vals in table.items():
        print(f"{name:32s}" + "".join(f"{v:>8.3f}" for v in vals.values()))
    print("\nmargin triage within candidate-size strata (top 10%):")
    for s in strata:
        print(f"  {s['candidates'][0]:>7,}-{s['candidates'][1]:>7,}  n={s['n']:>5}  "
              f"stratum MRR {s['stratum_mrr']:.3f} -> {s['top10pct_by_margin']:.3f} ({s['lift_pct']:+.0f}%)")
    os.makedirs(os.path.dirname(os.path.abspath(a.out_json)), exist_ok=True)
    json.dump({"n_queries": len(rows), "pooled_mrr": round(pooled, 4), "risk_coverage": table,
               "strata": strata}, open(a.out_json, "w"), indent=1)


if __name__ == "__main__":
    main()
