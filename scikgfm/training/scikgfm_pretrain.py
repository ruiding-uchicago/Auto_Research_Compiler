"""Pretrain SciKGFM from scratch on one fold's mix of scientific knowledge graphs.

The architecture is ULTRA, unmodified (dim 64, 6 layers, distmult messages, sum aggregation:
168,705 parameters), so the pretraining corpus is the only variable. The training loop is ULTRA's
multigraph loop (script/pretrain.py: adversarial BCE with strict negative sampling) with one change:
each step samples a GRAPH uniformly, then a batch of its edges, so large graphs do not dominate the
mix. Every mix graph is subgraph-sampled to a 100,000-edge cap, which bounds the NBFNet
[batch x num_nodes] propagation tensor.

Released configuration (configs/folds.json, `pretraining_hparams`):
    --steps 300000 --batch-size 8 --num-negative 32 --lr 5e-4 --cap 100000 --dim 64 --layers 6 --seed 1

OUTPUT (under --out-ckpt-dir, default $SCIKGFM_REBUILD_DIR or <module root>/checkpoints_rebuild,
so the released checkpoints in checkpoints/ are never overwritten):
    scikgfm_<tag>.pth            {"model", "optimizer", "step", "scikgfm_tag", "mix_sig"}
    scikgfm_<tag>.resume.pth     adds RNG state and the best validation MRR, for resumption
    scikgfm_<tag>.best.pth       best multigraph validation MRR
    scikgfm_<tag>.manifest.json  held-out set, mix, hyperparameters and per-graph load statistics
A run with the same --tag resumes from its .resume.pth; resuming onto a different mix is refused.

    # one released fold (A..F); the mix and the held-out set come from configs/folds.json
    python training/scikgfm_pretrain.py --tag A_full --fold A

    # CPU smoke test on three small graphs
    python training/scikgfm_pretrain.py --tag smoke --mix zif_orr,co2rr,hymarc --heldout supercon \
        --steps 30 --save-every 15 --valid-every 15 --dim 32 --layers 3 --batch-size 4 --cap 4000 \
        --device cpu --fast-valid 200 --out-ckpt-dir ./checkpoints_smoke
"""
from __future__ import annotations

import os

# Set before torch is imported: expandable segments reduce fragmentation-driven CUDA OOM in the
# multigraph message passing.
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

import argparse  # noqa: E402
import json  # noqa: E402
import logging  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from functools import partial  # noqa: E402

import torch  # noqa: E402
from torch import optim  # noqa: E402
from torch.nn import functional as F  # noqa: E402
from torch.utils import data as torch_data  # noqa: E402
from torch_geometric.data import Data  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from scikgfm import paths  # noqa: E402

paths.add_ultra_to_path()

from ultra import datasets, tasks  # noqa: E402
import ultra_runtime  # noqa: E402,F401  (torch>=2.6 safe-globals for cached PyG datasets)
import to_ultra  # noqa: E402
from scikgfm.model import build_ultra  # noqa: E402
from scikgfm_folds import FOLDS, NEAR_TWINS, NOT_PUBLIC, ALL_KGS, MAIN_FOLD, mix_for_fold  # noqa: E402

DATA_DIR = paths.ULTRA_DATA


def build_mix_and_heldout(heldout, mix_override=None, drop_twins=True):
    """(mix, heldout): the mix defaults to every panel graph not held out, minus near-twins of held-out graphs."""
    heldout = list(dict.fromkeys(heldout))
    mix = list(dict.fromkeys(mix_override)) if mix_override else [k for k in ALL_KGS if k not in heldout]
    banned = set(heldout)
    if drop_twins:
        for h in heldout:
            banned.update(NEAR_TWINS.get(h, []))
    return [k for k in mix if k not in banned], heldout


def multigraph_collator(batch, train_graphs):
    """Graph-uniform sampling: pick one graph with equal probability, then a batch of its edges.
    (ULTRA's collator samples graphs in proportion to their edge count.)"""
    probs = torch.ones(len(train_graphs)).float()
    probs /= probs.sum()
    graph = train_graphs[torch.multinomial(probs, 1, replacement=False).item()]
    bs = len(batch)
    edge_mask = torch.randperm(graph.target_edge_index.shape[1])[:bs]
    batch = torch.cat([graph.target_edge_index[:, edge_mask],
                       graph.target_edge_type[edge_mask].unsqueeze(0)]).t()
    return graph, batch


# A mix entry "ultra:<Class>" loads one of ULTRA's released benchmark datasets through the same
# pipeline, for a generic-corpus control trained with the identical recipe.
ULTRA_PREFIX = "ultra:"


def _load_native_ultra(spec, logger):
    name = spec[len(ULTRA_PREFIX):]
    cls = getattr(datasets, name, None)
    if cls is None:
        raise SystemExit(f"unknown native ULTRA dataset {name!r}; check ultra.datasets")
    ds = cls(root=DATA_DIR)
    g0 = ds[0]
    n_rel = int(g0.target_edge_type.max()) + 1 if g0.target_edge_type.numel() else 0
    meta = {"kg": spec, "dataset_id": f"ultra_{name}", "role": "src",
            "n_entities": int(g0.num_nodes), "n_relations": n_rel,
            "n_train": int(g0.target_edge_index.shape[1]),
            "n_valid": int(ds[1].target_edge_index.shape[1]),
            "n_test": int(ds[2].target_edge_index.shape[1]),
            "cap": None, "subgraph_sampled": False, "sample_seed": None,
            "_prop_edges": int(g0.edge_index.shape[1]),
            "_tgt_edges_loaded": int(g0.target_edge_index.shape[1]),
            "_nodes_loaded": int(g0.num_nodes)}
    logger.warning(f"  mix[{name:16s}] native ULTRA dataset, nodes={meta['_nodes_loaded']} rels={n_rel}")
    return ds, meta


def load_graph(kg, cap, seed, logger):
    """Build (if needed) and load one mix graph's train graph under the per-graph edge cap."""
    if kg.startswith(ULTRA_PREFIX):
        return _load_native_ultra(kg, logger)
    meta = to_ultra.build(kg, "src", cap=cap, seed=seed)
    did = meta["dataset_id"]
    datasets.register_scikgfm_dataset(did)
    ds = datasets.SCIKGFM_REGISTRY[did](root=DATA_DIR)
    g0 = ds[0]
    meta["_prop_edges"] = int(g0.edge_index.shape[1])          # directed, incl. reverse edges
    meta["_tgt_edges_loaded"] = int(g0.target_edge_index.shape[1])
    meta["_nodes_loaded"] = int(g0.num_nodes)
    logger.warning(f"  mix[{kg:22s}] id={did} nodes={meta['_nodes_loaded']:>8} "
                   f"rels={meta['n_relations']:>4} tgt_edges={meta['_tgt_edges_loaded']:>8}")
    return ds, meta


def make_valid_metric(model, valid_graphs, device, fast_valid, logger, eval_batch=4):
    """Mean over graphs of the filtered MRR on `fast_valid` validation edges per graph."""
    model.eval()
    mrrs = []
    with torch.no_grad():
        for g in valid_graphs:
            n = g.target_edge_index.shape[1]
            if n == 0:
                continue
            try:
                idx = torch.randperm(n)[:min(fast_valid, n)]
                triplets = torch.cat([g.target_edge_index[:, idx], g.target_edge_type[idx].unsqueeze(0)]).t()
                filt = Data(edge_index=g.edge_index, edge_type=g.edge_type, num_nodes=g.num_nodes).to(device)
                rankings = []
                for batch in torch_data.DataLoader(triplets, eval_batch):
                    t_b, h_b = tasks.all_negative(g, batch)
                    t_pred, h_pred = model(g, t_b), model(g, h_b)
                    t_mask, h_mask = tasks.strict_negative_mask(filt, batch)
                    ph, pt, _ = batch.t()
                    rankings.append(tasks.compute_ranking(t_pred, pt, t_mask))
                    rankings.append(tasks.compute_ranking(h_pred, ph, h_mask))
                mrrs.append((1.0 / torch.cat(rankings).float()).mean().item())
            except (RuntimeError, MemoryError) as e:
                if device.type == "cuda":
                    torch.cuda.empty_cache()
                logger.warning(f"  [valid] skipped a graph ({str(e)[:80]})")
    model.train()
    return sum(mrrs) / max(len(mrrs), 1)


def atomic_save(obj, path):
    tmp = path + ".tmp"
    torch.save(obj, tmp)
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True, help="checkpoint -> scikgfm_<tag>.pth")
    ap.add_argument("--fold", choices=list(FOLDS), default=None,
                    help="use the frozen held-out set and mix of this fold (configs/folds.json)")
    ap.add_argument("--heldout", default=None, help="comma list of held-out graphs (default: fold A)")
    ap.add_argument("--mix", default=None, help="comma list overriding the pretraining mix")
    ap.add_argument("--no-drop-twins", action="store_true")
    ap.add_argument("--steps", type=int, default=300000)
    ap.add_argument("--save-every", type=int, default=5000)
    ap.add_argument("--valid-every", type=int, default=10000)
    ap.add_argument("--fast-valid", type=int, default=1000)
    ap.add_argument("--dim", type=int, default=64)
    ap.add_argument("--layers", type=int, default=6)
    ap.add_argument("--lr", type=float, default=5.0e-4)
    ap.add_argument("--batch-size", type=int, default=8)
    ap.add_argument("--num-negative", type=int, default=32)
    ap.add_argument("--adversarial-temperature", type=float, default=1.0)
    ap.add_argument("--cap", type=int, default=100000, help="per-graph edge cap")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--out-ckpt-dir", default=os.environ.get("SCIKGFM_REBUILD_DIR")
                    or os.path.join(paths.MODULE_ROOT, "checkpoints_rebuild"))
    ap.add_argument("--skip-missing", action="store_true",
                    help="drop mix graphs whose processed triples are absent instead of stopping")
    a = ap.parse_args()

    logging.basicConfig(format="%(asctime)s %(message)s", datefmt="%H:%M:%S", level=logging.INFO)
    logger = logging.getLogger(f"scikgfm.{a.tag}")
    torch.manual_seed(a.seed)
    device = torch.device("cuda") if (a.device == "cuda" and torch.cuda.is_available()) else torch.device("cpu")
    logger.warning(f"=== scikgfm pretrain tag={a.tag} device={device} ===")

    if a.fold:
        heldout, mix = list(FOLDS[a.fold]), mix_for_fold(a.fold)
    else:
        ho = [x for x in (a.heldout or ",".join(FOLDS[MAIN_FOLD])).split(",") if x]
        mix, heldout = build_mix_and_heldout(ho, a.mix.split(",") if a.mix else None,
                                             drop_twins=not a.no_drop_twins)
    missing = [k for k in mix if not k.startswith(ULTRA_PREFIX)
               and not os.path.exists(os.path.join(paths.PROCESSED, k, "triples.parquet"))]
    private = [k for k in missing if k in NOT_PUBLIC]
    if private:
        logger.warning(f"non-public panel graph(s) {private} not built here -> dropped from the mix")
        mix = [k for k in mix if k not in private]
        missing = [k for k in missing if k not in private]
    if missing:
        msg = f"{len(missing)} mix graph(s) have no processed triples: {missing}"
        if not a.skip_missing:
            raise SystemExit(msg + " (build them with data_pipeline, or pass --skip-missing)")
        logger.warning(msg + " -> dropped")
        mix = [k for k in mix if k not in missing]
    logger.warning(f"held-out ({len(heldout)}): {heldout}")
    logger.warning(f"pretrain mix ({len(mix)}): {mix}")
    assert mix, "empty pretrain mix"

    out_dir = os.path.abspath(a.out_ckpt_dir)
    os.makedirs(out_dir, exist_ok=True)
    ckpt_path = os.path.join(out_dir, f"scikgfm_{a.tag}.pth")
    resume_path = os.path.join(out_dir, f"scikgfm_{a.tag}.resume.pth")
    manifest_path = os.path.join(out_dir, f"scikgfm_{a.tag}.manifest.json")

    t0 = time.time()
    graphs, metas = [], []
    for kg in mix:
        ds, meta = load_graph(kg, a.cap, a.seed, logger)
        graphs.append(ds); metas.append(meta)
    train_data = [g[0].to(device) for g in graphs]
    valid_data = [g[1].to(device) for g in graphs]
    logger.warning(f"loaded {len(train_data)} graphs in {time.time() - t0:.1f}s")

    model = build_ultra(a.dim, a.layers).to(device)
    optimizer = optim.AdamW(model.parameters(), lr=a.lr)
    nparams = sum(p.numel() for p in model.parameters())
    logger.warning(f"model params: {nparams} (dim={a.dim} layers={a.layers})")

    # Resume only onto the identical mix: the mix signature is stamped into every checkpoint.
    cur_mix_sig = sorted(m["kg"] for m in metas)
    start_step, best_valid = 0, float("-inf")
    if os.path.exists(resume_path):
        st = torch.load(resume_path, map_location=device, weights_only=False)
        if st.get("mix_sig") is None or list(st["mix_sig"]) != cur_mix_sig:
            raise RuntimeError(f"resume checkpoint {resume_path} was trained on a different mix; "
                               f"remove scikgfm_{a.tag}.* or use a new --tag")
        model.load_state_dict(st["model"])
        optimizer.load_state_dict(st["optimizer"])
        start_step = int(st.get("step", 0))
        best_valid = float(st.get("best_valid", float("-inf")))
        if "rng" in st:
            torch.set_rng_state(st["rng"].cpu())
        logger.warning(f"resumed at step {start_step} (best_valid={best_valid:.4f})")

    manifest = {
        "tag": a.tag, "heldout": heldout, "mix": [m["kg"] for m in metas],
        "mix_dataset_ids": [m["dataset_id"] for m in metas],
        "n_mix": len(metas), "dim": a.dim, "layers": a.layers, "lr": a.lr,
        "batch_size": a.batch_size, "num_negative": a.num_negative, "cap": a.cap,
        "total_steps": a.steps, "seed": a.seed, "n_params": nparams, "edge_budget_cap": a.cap,
        "mix_stats": {m["kg"]: {"ents": m["n_entities"], "rels": m["n_relations"],
                                "train": m["n_train"], "sampled": m["subgraph_sampled"],
                                "tgt_edges_loaded": m.get("_tgt_edges_loaded"),
                                "prop_edges_loaded": m.get("_prop_edges"),
                                "nodes_loaded": m.get("_nodes_loaded")} for m in metas},
        "max_tgt_edges_loaded": max((m.get("_tgt_edges_loaded", 0) for m in metas), default=0),
        "max_nodes_loaded": max((m.get("_nodes_loaded", 0) for m in metas), default=0),
    }
    json.dump(manifest, open(manifest_path, "w"), indent=1)

    train_triplets = torch.cat([torch.cat([g.target_edge_index, g.target_edge_type.unsqueeze(0)]).t()
                                for g in train_data])
    loader = torch_data.DataLoader(train_triplets, a.batch_size, shuffle=True,
                                   collate_fn=partial(multigraph_collator, train_graphs=train_data))
    model.train()
    step, losses, tlast, done, oom_skips = start_step, [], time.time(), start_step >= a.steps, 0
    while not done:
        for train_graph, batch in loader:
            try:
                batch = tasks.negative_sampling(train_graph, batch, a.num_negative, strict=True)
                pred = model(train_graph, batch)
                target = torch.zeros_like(pred); target[:, 0] = 1
                loss = F.binary_cross_entropy_with_logits(pred, target, reduction="none")
                neg_weight = torch.ones_like(pred)
                if a.adversarial_temperature > 0:
                    with torch.no_grad():
                        neg_weight[:, 1:] = F.softmax(pred[:, 1:] / a.adversarial_temperature, dim=-1)
                else:
                    neg_weight[:, 1:] = 1 / a.num_negative
                loss = ((loss * neg_weight).sum(dim=-1) / neg_weight.sum(dim=-1)).mean()
                loss.backward()
                optimizer.step()
                optimizer.zero_grad()
                losses.append(loss.item())
            except (RuntimeError, MemoryError) as e:
                if "out of memory" not in str(e).lower() and not isinstance(e, MemoryError):
                    raise
                oom_skips += 1
                optimizer.zero_grad(set_to_none=True)
                if device.type == "cuda":
                    torch.cuda.empty_cache()
                if oom_skips <= 5 or oom_skips % 50 == 0:
                    logger.warning(f"step {step}: CUDA OOM, batch skipped (total {oom_skips})")
                continue
            step += 1
            if step % 100 == 0:
                dt = time.time() - tlast; tlast = time.time()
                logger.warning(f"[{a.tag}] step {step}/{a.steps} bce={sum(losses[-100:]) / min(len(losses), 100):.4f} "
                               f"({10.0 * dt:.1f} ms/step)")
            if step % a.save_every == 0 or step >= a.steps:
                atomic_save({"model": model.state_dict(), "optimizer": optimizer.state_dict(),
                             "step": step, "scikgfm_tag": a.tag, "mix_sig": cur_mix_sig}, ckpt_path)
                atomic_save({"model": model.state_dict(), "optimizer": optimizer.state_dict(),
                             "step": step, "best_valid": best_valid, "mix_sig": cur_mix_sig,
                             "rng": torch.get_rng_state()}, resume_path)
            if step % a.valid_every == 0 or step >= a.steps:
                vmrr = make_valid_metric(model, valid_data, device, a.fast_valid, logger)
                logger.warning(f"[{a.tag}] valid multigraph MRR @ step {step}: {vmrr:.4f}")
                if vmrr > best_valid:
                    best_valid = vmrr
                    atomic_save({"model": model.state_dict(), "step": step, "valid_mrr": vmrr,
                                 "scikgfm_tag": a.tag}, os.path.join(out_dir, f"scikgfm_{a.tag}.best.pth"))
            if step >= a.steps:
                done = True
                break

    print(json.dumps({"tag": a.tag, "final_step": step, "ckpt": os.path.basename(ckpt_path),
                      "best_valid_mrr": best_valid, "n_mix": len(metas), "heldout": heldout}, indent=1))


if __name__ == "__main__":
    main()
