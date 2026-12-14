"""Cross-boundary triple overlap between each held-out graph and its fold's pretraining mix.

Graphs share bridge entities by design (elem:<Z>, class:*, mol:<SMILES>, mat:mp-*), so a full
triple can appear in two graphs. A held-out graph's valid/test triple that also appears anywhere in a
mix graph's full triples is written to

    $SCIKGFM_DATA/dedup/<fold>/<kg>.leaked.parquet

and evaluation removes those triples identically for SciKGFM and every comparator. Membership is
checked against each mix graph's FULL triples, independent of the pretraining edge sample.
A summary goes to $SCIKGFM_DATA/dedup/leakage_report.csv.

  python training/crossboundary_dedup.py --check     # report only
  python training/crossboundary_dedup.py             # report + write filters
  python training/crossboundary_dedup.py --fold A
"""
from __future__ import annotations

import argparse
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scikgfm import paths  # noqa: E402
from scikgfm_folds import FOLDS, heldout, mix_for_fold  # noqa: E402

PROC = paths.PROCESSED
SPLITS = paths.SPLITS
OUT = paths.DEDUP
CACHE = os.path.join(OUT, "_hashcache")
KEY = ["head_id", "relation_id", "tail_id"]


def _hash_triples(df: pd.DataFrame) -> np.ndarray:
    """Stable vectorized uint64 hash of (head_id, relation_id, tail_id)."""
    s = (df["head_id"].astype(str) + "\x1f" + df["relation_id"].astype(str) + "\x1f"
         + df["tail_id"].astype(str))
    return pd.util.hash_pandas_object(s, index=False).to_numpy(dtype=np.uint64)


def _kg_full_hashes(kg: str) -> np.ndarray:
    cp = os.path.join(CACHE, f"{kg}.npy")
    if os.path.exists(cp):
        return np.load(cp)
    df = pd.read_parquet(os.path.join(PROC, kg, "triples.parquet"), columns=KEY)
    h = np.unique(_hash_triples(df))
    os.makedirs(CACHE, exist_ok=True)
    np.save(cp, h)
    return h


def _heldout_eval(kg: str) -> pd.DataFrame | None:
    sp = os.path.join(SPLITS, kg, "id_disjoint.parquet")
    if not os.path.exists(sp):
        return None
    df = pd.read_parquet(sp)
    return df[df["split"].isin(["test", "valid"])][KEY + ["split"]].reset_index(drop=True)


def audit_fold(fold: str, write: bool) -> list[dict]:
    mix = [k for k in mix_for_fold(fold) if os.path.exists(os.path.join(PROC, k, "triples.parquet"))]
    parts = [_kg_full_hashes(k) for k in mix]
    mixset = np.unique(np.concatenate(parts)) if parts else np.empty(0, np.uint64)
    rows = []
    for kg in heldout(fold):
        ev = _heldout_eval(kg)
        if ev is None or len(ev) == 0:
            rows.append({"fold": fold, "kg": kg, "n_eval": 0, "n_leaked": 0, "leak_pct": 0.0,
                         "note": "no split"})
            continue
        eh = _hash_triples(ev)
        if len(mixset):
            idx = np.clip(np.searchsorted(mixset, eh), 0, len(mixset) - 1)
            hit = mixset[idx] == eh
        else:
            hit = np.zeros(len(eh), bool)
        n_leak = int(hit.sum())
        rows.append({"fold": fold, "kg": kg, "n_eval": int(len(ev)), "n_leaked": n_leak,
                     "leak_pct": round(100.0 * n_leak / len(ev), 4), "note": ""})
        if write and n_leak > 0:
            od = os.path.join(OUT, fold)
            os.makedirs(od, exist_ok=True)
            ev[hit].to_parquet(os.path.join(od, f"{kg}.leaked.parquet"), index=False)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="report only; do not write filters")
    ap.add_argument("--fold", help="one fold (default: all)")
    a = ap.parse_args()
    folds = [a.fold] if a.fold else list(FOLDS)
    allrows = []
    for f in folds:
        print(f"== fold {f}: mix={len(mix_for_fold(f))} held-out={len(heldout(f))} ==", flush=True)
        rows = audit_fold(f, not a.check)
        for r in rows:
            print(f"  {r['kg']:22s} eval={r['n_eval']:>7} overlap={r['n_leaked']:>6}")
        allrows += rows
    if not a.check:
        os.makedirs(OUT, exist_ok=True)
        pd.DataFrame(allrows).to_csv(os.path.join(OUT, "leakage_report.csv"), index=False)
    tot_ev = sum(r["n_eval"] for r in allrows)
    tot_lk = sum(r["n_leaked"] for r in allrows)
    print(f"\nTOTAL: {tot_lk}/{tot_ev} eval triples overlap the mix "
          f"({100.0 * tot_lk / tot_ev if tot_ev else 0:.4f}%) across {len(folds)} fold(s)")


if __name__ == "__main__":
    main()
