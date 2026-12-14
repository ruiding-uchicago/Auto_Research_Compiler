"""Hetionet v1.0 — biomedical heterograph (FAR-domain anchor).

Native typed edges (.sif: source, metaedge, target). 24 metaedges; nodes.tsv
gives readable names + kinds. IDs are already "Type::localid".
"""
from __future__ import annotations

import gzip
import os

import pandas as pd

from ..io_utils import download as _dl
from ..schema import COLUMNS

NODES_URL = "https://raw.githubusercontent.com/hetio/hetionet/main/hetnet/tsv/hetionet-v1.0-nodes.tsv"
EDGES_URL = "https://media.githubusercontent.com/media/hetio/hetionet/main/hetnet/tsv/hetionet-v1.0-edges.sif.gz"


def download(raw_dir, meta):
    _dl(NODES_URL, os.path.join(raw_dir, "nodes.tsv"))
    _dl(EDGES_URL, os.path.join(raw_dir, "edges.sif.gz"))


def parse(raw_dir, meta) -> pd.DataFrame:
    nodes = pd.read_csv(os.path.join(raw_dir, "nodes.tsv"), sep="\t", dtype=str)
    name = dict(zip(nodes["id"], nodes["name"]))
    kind = dict(zip(nodes["id"], nodes["kind"]))

    src, rel, tgt = [], [], []
    with gzip.open(os.path.join(raw_dir, "edges.sif.gz"), "rt") as f:
        next(f)  # header
        for line in f:
            s, m, t = line.rstrip("\n").split("\t")
            src.append(s); rel.append(m); tgt.append(t)

    df = pd.DataFrame({"head_id": src, "relation_id": rel, "tail_id": tgt})
    df["head_text"] = df["head_id"].map(name).fillna("")
    df["tail_text"] = df["tail_id"].map(name).fillna("")
    df["head_type"] = df["head_id"].map(kind).fillna(df["head_id"].str.split("::").str[0])
    df["tail_type"] = df["tail_id"].map(kind).fillna(df["tail_id"].str.split("::").str[0])
    df["relation_text"] = df["relation_id"]
    df["source_domain"] = "hetionet"
    df["provenance"] = "hetionet-v1.0"
    return df[COLUMNS]
