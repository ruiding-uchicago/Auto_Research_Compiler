"""Locations used by the SciKGFM code. Every location can be overridden with an environment variable.

    SCIKGFM_DATA       root for raw downloads, processed graphs, splits and ULTRA-format datasets
                       (default: <module root>/data)
    SCIKGFM_CKPT_DIR   directory holding scikgfm_<fold>_full.pth (default: <module root>/checkpoints)
    SCIKGFM_RESULTS    directory for evaluation outputs (default: $SCIKGFM_DATA/results)
"""
from __future__ import annotations

import os
import sys

MODULE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(MODULE_ROOT, "data")

RAW = os.path.join(DATA_ROOT, "raw")                # upstream downloads, one directory per graph
PROCESSED = os.path.join(DATA_ROOT, "processed")    # <kg>/triples.parquet, entities.tsv, relations.tsv
SPLITS = os.path.join(DATA_ROOT, "splits")          # <kg>/id_disjoint.parquet
ULTRA_DATA = os.path.join(DATA_ROOT, "ultra")       # <dataset_id>/raw/{train,valid,test}.txt + vocab/
DEDUP = os.path.join(DATA_ROOT, "dedup")            # <fold>/<kg>.leaked.parquet
QUERIES = os.path.join(DATA_ROOT, "queries")        # <kg>.jsonl, the per-graph query panel
TOPM = os.path.join(DATA_ROOT, "topm")              # <kg>.jsonl, SciKGFM top-20 per query
RESULTS = os.environ.get("SCIKGFM_RESULTS") or os.path.join(DATA_ROOT, "results")

CKPT_DIR = os.environ.get("SCIKGFM_CKPT_DIR") or os.path.join(MODULE_ROOT, "checkpoints")
CONFIG_DIR = os.path.join(MODULE_ROOT, "configs")
FOLDS_JSON = os.path.join(CONFIG_DIR, "folds.json")

ULTRA_SRC = os.path.join(MODULE_ROOT, "third_party", "ULTRA")


def add_ultra_to_path() -> None:
    """Make the vendored ULTRA package (`ultra`) and its runner (`run`) importable."""
    for p in (os.path.join(ULTRA_SRC, "script"), ULTRA_SRC):
        if p not in sys.path:
            sys.path.insert(0, p)


def add_module_root_to_path() -> None:
    """Make `scikgfm`, `data_pipeline`, `training` and `evaluation` importable from any script."""
    for p in (os.path.join(MODULE_ROOT, "training"), MODULE_ROOT):
        if p not in sys.path:
            sys.path.insert(0, p)
