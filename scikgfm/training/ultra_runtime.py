"""Thin runtime around the vendored ULTRA: dataset registration, config, fine-tuning and evaluation.

Every SciKGFM number goes through ULTRA's own `tasks.all_negative`, `tasks.strict_negative_mask`
and `tasks.compute_ranking` (full-entity candidates, filtered setting, pessimistic tie-breaking),
called from ULTRA's `script/run.py`.
"""
from __future__ import annotations

import os
import sys
import time

import torch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scikgfm import paths  # noqa: E402

paths.add_ultra_to_path()

import easydict  # noqa: E402
from torch_geometric.data import Data  # noqa: E402
from ultra import datasets  # noqa: E402
import run as ultra_run  # noqa: E402  (third_party/ULTRA/script/run.py)

DATA_DIR = paths.ULTRA_DATA
DEFAULT_MAX_TEST = 5000   # evaluation edges per graph (fixed sample, seed 0)

# torch>=2.6 defaults torch.load to weights_only=True; allow ULTRA's cached PyG datasets.
try:
    import torch_geometric.data.data as _pd
    import torch_geometric.data.storage as _ps
    torch.serialization.add_safe_globals([getattr(_m, _n) for _m, _n in [
        (_pd, "Data"), (_pd, "DataEdgeAttr"), (_pd, "DataTensorAttr"), (_ps, "GlobalStorage"),
        (_ps, "BaseStorage"), (_ps, "NodeStorage"), (_ps, "EdgeStorage")] if hasattr(_m, _n)])
except Exception as _e:  # pragma: no cover
    print("warn: safe_globals:", _e)

_IDX_ATTRS = ("edge_index", "edge_type", "target_edge_index", "target_edge_type")


def _coerce_int64(d):
    """Index and type tensors as int64. A few-shot build with an empty per-relation array can
    produce float32 types; the cast is exact and a no-op for int64 tensors."""
    for attr in _IDX_ATTRS:
        t = getattr(d, attr, None)
        if t is not None and getattr(t, "dtype", None) is not None and t.dtype != torch.int64:
            setattr(d, attr, t.long())
    return d


def register_dataset(dataset_id: str):
    """Create and register a TransductiveDataset subclass reading $SCIKGFM_DATA/ultra/<dataset_id>."""
    if hasattr(datasets, dataset_id):
        return getattr(datasets, dataset_id)
    _base = datasets.TransductiveDataset

    def _getitem(self, idx):
        return _coerce_int64(_base.__getitem__(self, idx))

    cls = type(dataset_id, (datasets.TransductiveDataset,), {
        "name": dataset_id, "delimiter": "\t", "urls": ["", "", ""],
        "download": lambda self: None, "__getitem__": _getitem})
    setattr(datasets, dataset_id, cls)
    return cls


def get_device(name):
    if name == "cuda" and torch.cuda.is_available():
        return torch.device("cuda")
    return torch.device("cpu")   # ULTRA's rspmm kernel has CPU and CUDA builds, no MPS build


def make_cfg(steps, lr, batch_size, num_negative, eval_batch_size, ds_class):
    cfg = easydict.EasyDict({
        "task": {"name": "TransductiveInference", "num_negative": num_negative,
                 "strict_negative": True, "adversarial_temperature": 1,
                 "metric": ["mr", "mrr", "hits@1", "hits@3", "hits@10"]},
        "optimizer": {"class": "AdamW", "lr": lr},
        "train": {"gpus": None, "batch_size": batch_size,
                  "num_epoch": 1 if steps > 0 else 0, "log_interval": 100,
                  "batch_per_epoch": steps if steps > 0 else None},
        "dataset": {"class": ds_class},
    })
    cfg["_eval_batch_size"] = eval_batch_size
    return cfg


def filtered_graph(ds, device):
    """All known triples of the dataset, for the filtered ranking setting."""
    return Data(edge_index=ds._data.target_edge_index.long(), edge_type=ds._data.target_edge_type.long(),
                num_nodes=ds[0].num_nodes).to(device)


def finetune(model, ds, cfg, device, logger, tag):
    t0 = time.time()
    ultra_run.train_and_validate(cfg, model, ds[0].to(device), ds[1].to(device),
                                 filtered_data=filtered_graph(ds, device), device=device,
                                 batch_per_epoch=cfg.train.batch_per_epoch, logger=logger)
    dt = time.time() - t0
    logger.warning(f"[{tag}] {cfg.train.batch_per_epoch} steps {dt:.1f}s")
    return dt


def evaluate(model, ds, cfg, device, logger, max_test=DEFAULT_MAX_TEST):
    """Filtered full-entity ranking of up to `max_test` test edges (fixed sample, seed 0), both directions."""
    full = ds[2].to(device)
    n = full.target_edge_index.shape[1]
    if max_test and n > max_test:
        g = torch.Generator().manual_seed(0)
        idx = torch.randperm(n, generator=g)[:max_test]
        td = full.clone(); td.target_edge_index = full.target_edge_index[:, idx]
        td.target_edge_type = full.target_edge_type[idx]; n = max_test
    else:
        td = full
    cfg.train.batch_size = cfg["_eval_batch_size"]
    t0 = time.time()
    m = ultra_run.test(cfg, model, td.to(device), filtered_data=filtered_graph(ds, device),
                       device=device, logger=logger, return_metrics=True)
    out = {k: float(v) for k, v in m.items()}
    out["_n_test_eval"] = int(n); out["_eval_seconds"] = round(time.time() - t0, 1)
    return out
