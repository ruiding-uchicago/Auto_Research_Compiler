"""Evaluate one checkpoint on one held-out graph and write one result JSON.

Defaults are the zero-shot full-context protocol of the paper (Section 4.4, Appendix A.21.1):
  --k 0         zero-shot: the checkpoint scores the target with no fine-tuning
  --tgt-cap 0   full context: the target's whole train graph is the message-passing graph
  --max-test 5000  up to 5,000 test edges per graph (fixed sample, seed 0), both directions
Ranking is ULTRA's filtered full-entity ranking with pessimistic tie-breaking. Cross-boundary
overlap triples (training/crossboundary_dedup.py) are removed from the target's eval split, identically
for SciKGFM and every comparator.

--k > 0 fine-tunes on k support edges per relation; --k -1 fine-tunes on the full train graph.
--tgt-cap -1 caps every target's message-passing graph at 100,000 edges.

    python evaluation/scikgfm_eval.py --ckpt checkpoints/scikgfm_A_full.pth --target zif_orr
    python evaluation/scikgfm_eval.py --ckpt path/to/ultra_50g.pth --ckpt-name ultra_50g --target zif_orr
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys

import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "training"))
sys.path.insert(0, os.path.dirname(HERE))
from scikgfm import paths  # noqa: E402
from scikgfm.model import build_ultra, infer_dim_layers  # noqa: E402
import ultra_runtime as ur  # noqa: E402
import to_ultra  # noqa: E402
from scikgfm_folds import fold_of  # noqa: E402
from ultra import datasets  # noqa: E402

SCIKGFM_TGT_CAP = 100_000


def leaked_path_for(target):
    """The overlap filter of `target`, keyed by the fold that holds it out (None if no overlap)."""
    f = fold_of(target)
    if f is None:
        return None
    p = os.path.join(paths.DEDUP, f, f"{target}.leaked.parquet")
    return p if os.path.exists(p) else None


def resolve_tgt_cap(tgt_cap):
    """-1 = cap every target at 100,000 edges; 0 = full context; >0 = explicit cap."""
    if tgt_cap in (None, -1):
        return SCIKGFM_TGT_CAP
    return tgt_cap or None


def load_checkpoint(ckpt_path, device):
    st = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    sd = st["model"] if "model" in st else st
    dim, layers = infer_dim_layers(sd)
    model = build_ultra(dim, layers)
    model.load_state_dict(sd)
    return model.to(device), dim, layers


def cell_id(ckpt_name, target, k, seed):
    ksuf = "zeroshot" if k == 0 else ("full" if k < 0 else f"k{k}")
    return f"scikgfm__{ckpt_name}__{target}__{ksuf}__s{seed}"


def run_eval_cell(ckpt, ckpt_name, target, k=0, seed=1, *, lr=5e-4, batch_size=8, num_negative=128,
                  eval_batch_size=8, max_test=5000, ft_steps=2000, device_name="cuda",
                  out_dir=None, tgt_cap=0, export_ranks_dir=None):
    out_dir = os.path.abspath(out_dir or os.path.join(paths.RESULTS, "zero_shot"))
    cid = cell_id(ckpt_name, target, k, seed)
    out_path = os.path.join(out_dir, cid + ".json")
    if os.path.exists(out_path) and json.load(open(out_path)).get("_complete") and not export_ranks_dir:
        print(f"[skip] {cid} already complete")
        return json.load(open(out_path))

    logging.basicConfig(format="%(asctime)s %(message)s", datefmt="%H:%M:%S", level=logging.INFO)
    logger = logging.getLogger(cid)
    torch.manual_seed(seed)
    device = ur.get_device(device_name)

    cwd0 = os.getcwd()
    scratch = os.path.join(out_dir, "_scratch", cid)     # ULTRA writes model_epoch_*.pth into CWD
    os.makedirs(scratch, exist_ok=True)
    os.chdir(scratch)
    try:
        eff_cap = resolve_tgt_cap(tgt_cap)
        shots = k if k > 0 else None
        leaked = leaked_path_for(target)
        tgt_meta = to_ultra.build(target, "tgt", seed=seed, shots=shots,
                                  cap=(eff_cap if eff_cap else to_ultra.DEFAULT_CAP), drop_leaked=leaked)
        tgt_id = tgt_meta["dataset_id"]
        ur.register_dataset(tgt_id)
        tgt = getattr(datasets, tgt_id)(root=paths.ULTRA_DATA)

        model, dim, layers = load_checkpoint(ckpt, device)
        if device.type == "cuda":
            torch.cuda.reset_peak_memory_stats()
        steps = 0 if k == 0 else ft_steps
        cfg = ur.make_cfg(steps, lr, batch_size, num_negative, eval_batch_size, tgt_id)
        if export_ranks_dir:
            os.makedirs(export_ranks_dir, exist_ok=True)
            cfg.task.export_ranks_to = os.path.join(os.path.abspath(export_ranks_dir), f"{cid}.ranks.json")
        timings = {}
        if steps > 0:
            timings["tgt_finetune_s"] = ur.finetune(model, tgt, cfg, device, logger, "tgt")
        metrics = ur.evaluate(model, tgt, cfg, device, logger, max_test)
        result = {
            "cell_id": cid, "ckpt": os.path.basename(ckpt), "ckpt_name": ckpt_name, "target": target,
            "fold": fold_of(target), "k": k,
            "regime": "zeroshot" if k == 0 else ("full" if k < 0 else "fewshot"),
            "seed": seed, "device": str(device), "model_dim": dim, "model_layers": layers,
            "hparams": {"steps": steps, "lr": lr, "batch_size": batch_size, "num_negative": num_negative,
                        "max_test": max_test, "tgt_cap": eff_cap, "shots": shots},
            "tgt_dataset": tgt_id, "overlap_filter_applied": bool(leaked),
            "n_target_train": tgt_meta["n_train"], "n_target_entities": tgt_meta.get("n_entities"),
            "n_target_test": tgt_meta.get("n_test"), "n_target_valid": tgt_meta.get("n_valid"),
            "peak_gpu_gb": round(torch.cuda.max_memory_allocated() / 1e9, 2) if device.type == "cuda" else None,
            "metrics": metrics, "timings_s": timings,
            "_complete": metrics.get("mrr") is not None,
        }
        os.makedirs(out_dir, exist_ok=True)
        tmp = out_path + ".tmp"
        json.dump(result, open(tmp, "w"), indent=1)
        os.replace(tmp, out_path)
        logger.warning(f"WROTE {out_path} mrr={metrics.get('mrr')} hits@10={metrics.get('hits@10')}")
        return result
    finally:
        os.chdir(cwd0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", required=True, help="checkpoint path (SciKGFM fold or an ULTRA release)")
    ap.add_argument("--ckpt-name", default=None, help="short name for result files (default: basename)")
    ap.add_argument("--target", required=True)
    ap.add_argument("--k", type=int, default=0, help="0 zero-shot, >0 k-shot per relation, -1 full fine-tune")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--lr", type=float, default=5.0e-4)
    ap.add_argument("--batch-size", type=int, default=8)
    ap.add_argument("--num-negative", type=int, default=128)
    ap.add_argument("--eval-batch-size", type=int, default=8)
    ap.add_argument("--max-test", type=int, default=5000, help="0 = every test edge")
    ap.add_argument("--ft-steps", type=int, default=2000)
    ap.add_argument("--tgt-cap", type=int, default=0, help="0 full context (default), -1 cap at 100k, >0 explicit")
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--export-ranks-dir", default=None, help="also write per-query ranks here")
    ap.add_argument("--out-dir", default=None)
    a = ap.parse_args()
    ckpt = os.path.abspath(a.ckpt)
    if not os.path.exists(ckpt):
        raise FileNotFoundError(ckpt)
    run_eval_cell(ckpt, a.ckpt_name or os.path.splitext(os.path.basename(ckpt))[0], a.target, a.k, a.seed,
                  lr=a.lr, batch_size=a.batch_size, num_negative=a.num_negative,
                  eval_batch_size=a.eval_batch_size, max_test=(a.max_test or None), ft_steps=a.ft_steps,
                  device_name=a.device, out_dir=a.out_dir, tgt_cap=a.tgt_cap,
                  export_ranks_dir=a.export_ranks_dir)


if __name__ == "__main__":
    main()
