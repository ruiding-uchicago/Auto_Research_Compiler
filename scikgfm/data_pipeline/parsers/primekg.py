"""PrimeKG (Zitnik Lab, Sci Data 2023) — precision-medicine KG (FAR domain).

edges.csv (relation, display_relation, x_index, y_index) joined to nodes.tab
(node_index -> id/type/name). 30 relation types. Edges stored both directions.
"""
from __future__ import annotations

import os

import pandas as pd

from ..io_utils import download as _dl
from ..schema import COLUMNS

EDGES_URL = "https://dataverse.harvard.edu/api/access/datafile/6180616"
NODES_URL = "https://dataverse.harvard.edu/api/access/datafile/6180617"


def download(raw_dir, meta):
    _dl(NODES_URL, os.path.join(raw_dir, "nodes.tab"))
    _dl(EDGES_URL, os.path.join(raw_dir, "edges.csv"))


def parse(raw_dir, meta) -> pd.DataFrame:
    nodes = pd.read_csv(os.path.join(raw_dir, "nodes.tab"), sep="\t", dtype=str)
    idx = nodes["node_index"].astype(str)
    idx_id = dict(zip(idx, nodes["node_type"] + "::" + nodes["node_id"]))
    idx_name = dict(zip(idx, nodes["node_name"]))
    idx_type = dict(zip(idx, nodes["node_type"]))

    e = pd.read_csv(os.path.join(raw_dir, "edges.csv"), dtype=str)
    return pd.DataFrame({
        "head_id": e["x_index"].map(idx_id),
        "relation_id": e["relation"],
        "tail_id": e["y_index"].map(idx_id),
        "head_text": e["x_index"].map(idx_name),
        "relation_text": e["display_relation"],
        "tail_text": e["y_index"].map(idx_name),
        "head_type": e["x_index"].map(idx_type),
        "tail_type": e["y_index"].map(idx_type),
        "source_domain": "primekg",
        "provenance": "primekg-dataverse",
    })[COLUMNS]
