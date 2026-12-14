"""Effect of unconditional (always-accept) reranking of SciKGFM's top-20 (Appendix A.21.3, Table A41).

Per graph, delta = spliced MRR - SciKGFM-only MRR. Reports the full-panel median delta and the number
of improved graphs, and the high-accuracy band where SciKGFM is strongest (base MRR 0.68-0.84 by
default) cell by cell.

Input: one directory per reranker, each holding <kg>.json in the format documented in
agreement_gate.py (only `retriever_only_mrr` and `splice_mrr` are read).

    python evaluation/rerank_effect.py --run vendorA=DIR_A --run vendorB=DIR_B [--band 0.68,0.84]
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import statistics as st


def load(d):
    out = {}
    for p in sorted(glob.glob(os.path.join(d, "*.json"))):
        r = json.load(open(p))
        out[r.get("kg") or os.path.basename(p)[:-5]] = (r["retriever_only_mrr"], r["splice_mrr"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="append", required=True, metavar="NAME=DIR")
    ap.add_argument("--band", default="0.68,0.84")
    ap.add_argument("--out-json", default=None)
    a = ap.parse_args()
    lo, hi = map(float, a.band.split(","))
    runs = {n: load(d) for n, d in (x.split("=", 1) for x in a.run)}
    summary, band_cells = {}, []
    for name, per in runs.items():
        deltas = {k: s - b for k, (b, s) in per.items()}
        band = {k: deltas[k] for k, (b, _) in per.items() if lo <= b <= hi}
        summary[name] = {"graphs": len(per), "median_delta": round(st.median(deltas.values()), 4),
                         "mean_delta": round(st.mean(deltas.values()), 5),
                         "graphs_improved": sum(d > 0 for d in deltas.values()),
                         "band_graphs": len(band), "band_negative": sum(d < 0 for d in band.values()),
                         "band_median_delta": round(st.median(band.values()), 4) if band else None}
        band_cells += [(k, name, per[k][0], d) for k, d in band.items()]
    print(json.dumps(summary, indent=1))
    if band_cells:
        ds = [c[3] for c in band_cells]
        print(f"\nband {lo}-{hi}: {sum(d < 0 for d in ds)}/{len(ds)} graph x reranker cells negative, "
              f"median {st.median(ds):+.3f}, worst {min(ds):+.3f}")
        for k in sorted({c[0] for c in band_cells}, key=lambda k: -next(c[2] for c in band_cells if c[0] == k)):
            row = {c[1]: round(c[3], 4) for c in band_cells if c[0] == k}
            base = next(c[2] for c in band_cells if c[0] == k)
            print(f"  {k:22s} base {base:.4f}  " + "  ".join(f"{n} {v:+.4f}" for n, v in row.items()))
    if a.out_json:
        json.dump({"summary": summary, "band_cells": band_cells}, open(a.out_json, "w"), indent=1)


if __name__ == "__main__":
    main()
