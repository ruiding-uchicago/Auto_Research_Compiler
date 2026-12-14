"""ChEBI — chemical-entity ontology (BRIDGE, source-only).

Stream-parse the .obo: is_a + relationship edges (has_role / has_part /
is_conjugate_acid_of / has_functional_parent / ...). ~10 relation types.
"""
from __future__ import annotations

import os

import pandas as pd

from ..io_utils import download as _dl
from ..schema import COLUMNS

URL = "https://ftp.ebi.ac.uk/pub/databases/chebi/ontology/chebi.obo"


def download(raw_dir, meta):
    _dl(URL, os.path.join(raw_dir, "chebi.obo"))


def _iter_terms(path):
    block = []
    with open(path) as f:
        for line in f:
            if not line.strip():
                if block and block[0].startswith("[Term]"):
                    yield block
                block = []
            else:
                block.append(line.rstrip("\n"))
    if block and block[0].startswith("[Term]"):
        yield block


def parse(raw_dir, meta) -> pd.DataFrame:
    path = os.path.join(raw_dir, "chebi.obo")

    name = {}
    for blk in _iter_terms(path):
        cid = nm = None
        for l in blk:
            if l.startswith("id: "):
                cid = l[4:].strip()
            elif l.startswith("name: "):
                nm = l[6:].strip()
        if cid:
            name[cid] = nm or cid

    rows = []
    for blk in _iter_terms(path):
        cid = nm = None
        obsolete = False
        edges = []
        for l in blk:
            if l.startswith("id: "):
                cid = l[4:].strip()
            elif l.startswith("name: "):
                nm = l[6:].strip()
            elif l.startswith("is_obsolete: true"):
                obsolete = True
            elif l.startswith("is_a: "):
                edges.append(("is_a", l[6:].split("!")[0].strip()))
            elif l.startswith("relationship: "):
                parts = l[len("relationship: "):].split("!")[0].split()
                if len(parts) >= 2:
                    edges.append((parts[0], parts[1]))
        if not cid or obsolete:
            continue
        for rel, tgt in edges:
            rows.append((cid, rel, tgt, nm or cid, rel.replace("_", " "),
                         name.get(tgt, tgt), "ChemicalEntity", "ChemicalEntity", "chebi", "chebi"))
    return pd.DataFrame(rows, columns=COLUMNS)
