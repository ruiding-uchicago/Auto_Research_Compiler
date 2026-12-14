"""Label-free per-query agreement gate for reranking SciKGFM's top-20 (Appendix A.21.3, Table A42).

A reranker (for example a frontier language model) reorders SciKGFM's top-20 candidates twice per
query: once with the candidates in SciKGFM's order (forward) and once in reversed order. The gate
accepts the reranked list only when both presentations put the SAME original candidate first, and
otherwise keeps SciKGFM's ranking. The rule reads neither the answer key nor SciKGFM's scores.
Queries that only one presentation reranked keep the forward run's result.

Inputs
  --topm-dir      SciKGFM top-20 dumps (dump_topm.py): qid -> retriever_rank
  --forward-dir   reranker outputs with candidates in SciKGFM order
  --reversed-dir  reranker outputs with candidates in reversed order
Each reranker directory holds one JSON per graph, <kg>.json, of the form
  {"kg": ..., "retriever_only_mrr": float, "splice_mrr": float,
   "per_query": [{"qid": str, "source": "llm" | "retriever", "rank_used": int,
                  "ordering": [the reranked list, best first, as 1-based positions in
                               SciKGFM's original top-20 order, for both presentations]}]}
`source` is "llm" when the reranker's order was used, `rank_used` the true answer's rank in the
spliced list (reranked top-20 followed by SciKGFM's tail). The reranker driver is not part of this
repository; any reranker that writes this format can be gated.

Outputs per graph: always-accept and gated MRR delta versus SciKGFM alone, and the agreement rate.

    python evaluation/agreement_gate.py --forward-dir F --reversed-dir R [--topm-dir T] [--name vendor]
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scikgfm import paths  # noqa: E402


def _per_kg(d):
    out = {}
    for p in sorted(glob.glob(os.path.join(d, "*.json"))):
        r = json.load(open(p))
        out[r.get("kg") or os.path.basename(p)[:-5]] = r
    return out


def _retriever_ranks(topm_dir, kg):
    p = os.path.join(topm_dir, f"{kg}.jsonl")
    if not os.path.exists(p):
        return None
    return {q["qid"]: int(q["retriever_rank"]) for q in map(json.loads, open(p))}


def gate_graph(fwd, rev, rr_by_qid):
    """Per-graph statistics for one reranker on one graph.

    A query pair is comparable when both presentations were reranked (source "llm"). On a comparable
    pair the gate keeps the forward reranking if both runs put the same candidate first, else
    SciKGFM's own rank. A query that is not comparable keeps the forward run's spliced rank.
    """
    rq = {q["qid"]: q for q in rev["per_query"]}
    n_pairs, n_agree, gated_rr = 0, 0, []
    for f in fwd["per_query"]:
        r = rq.get(f["qid"])
        comparable = (r is not None and f["source"] == "llm" and r["source"] == "llm"
                      and f.get("ordering") and r.get("ordering"))
        if not comparable:
            gated_rr.append(1.0 / f["rank_used"])
            continue
        n_pairs += 1
        if f["ordering"][0] == r["ordering"][0]:
            n_agree += 1
            gated_rr.append(1.0 / f["rank_used"])
        else:
            gated_rr.append(1.0 / rr_by_qid[f["qid"]])
    base_mrr = fwd["retriever_only_mrr"]
    return {"n_queries": len(gated_rr), "comparable_pairs": n_pairs, "agree": n_agree,
            "retriever_only_mrr": base_mrr,
            "delta_always": fwd["splice_mrr"] - base_mrr,
            "delta_gated": sum(gated_rr) / len(gated_rr) - base_mrr}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--forward-dir", required=True)
    ap.add_argument("--reversed-dir", required=True)
    ap.add_argument("--topm-dir", default=paths.TOPM)
    ap.add_argument("--name", default="reranker")
    ap.add_argument("--out-json", default=None)
    a = ap.parse_args()
    F, R = _per_kg(a.forward_dir), _per_kg(a.reversed_dir)
    common = sorted(set(F) & set(R))
    per = {}
    for kg in common:
        ranks = _retriever_ranks(a.topm_dir, kg)
        if ranks is None:
            raise SystemExit(f"no SciKGFM top-m dump for {kg} in {a.topm_dir}")
        per[kg] = gate_graph(F[kg], R[kg], ranks)
    pairs = sum(v["comparable_pairs"] for v in per.values())
    agree = sum(v["agree"] for v in per.values())
    summ = {"reranker": a.name, "graphs": len(per), "comparable_query_pairs": pairs,
            "agreement": round(agree / pairs, 4) if pairs else None,
            "mean_delta_always_accept": round(st.mean(v["delta_always"] for v in per.values()), 5),
            "mean_delta_gated": round(st.mean(v["delta_gated"] for v in per.values()), 5),
            "graphs_improved_always_accept": sum(v["delta_always"] > 0 for v in per.values()),
            "graphs_improved_gated": sum(v["delta_gated"] > 0 for v in per.values())}
    print(json.dumps(summ, indent=1))
    if a.out_json:
        json.dump({"summary": summ, "per_graph": per}, open(a.out_json, "w"), indent=1)


if __name__ == "__main__":
    main()
