"""ChEMBL-RDF slice (BRIDGE, source-only) — molecule<->target<->mechanism<->indication.

Uses the small relational .ttl.gz files (skips the 1.3GB molecule / 956MB
activity dumps). Object-property triples become typed edges; cco predicate local
names are the relations.
"""
from __future__ import annotations

import gzip
import os

import pandas as pd
import rdflib
from rdflib.namespace import RDF, RDFS

from ..io_utils import download as _dl
from ..schema import COLUMNS

BASE = "https://ftp.ebi.ac.uk/pub/databases/chembl/ChEMBL-RDF/latest/"
FILES = ["chembl_36.0_moa.ttl.gz", "chembl_36.0_indication.ttl.gz",
         "chembl_36.0_target.ttl.gz", "chembl_36.0_targetcmpt.ttl.gz",
         "chembl_36.0_molhierarchy.ttl.gz", "chembl_36.0_targetrel.ttl.gz",
         "chembl_36.0_protclass.ttl.gz"]
PREFIXES = ["http://rdf.ebi.ac.uk/resource/chembl/", "http://rdf.ebi.ac.uk/terms/chembl#",
            "http://purl.obolibrary.org/obo/"]


def download(raw_dir, meta):
    for f in FILES:
        _dl(BASE + f, os.path.join(raw_dir, f))


def _short(uri):
    s = str(uri)
    for p in PREFIXES:
        if s.startswith(p):
            return s[len(p):]
    return s.rsplit("/", 1)[-1].split("#")[-1]


def _local(uri):
    return str(uri).rsplit("/", 1)[-1].split("#")[-1]


def parse(raw_dir, meta) -> pd.DataFrame:
    g = rdflib.Graph()
    for f in FILES:
        with gzip.open(os.path.join(raw_dir, f), "rb") as fh:
            g.parse(fh, format="turtle")

    label = {str(s): str(o) for s, _, o in g.triples((None, RDFS.label, None))}
    rows = []
    for s, p, o in g:
        if isinstance(o, rdflib.Literal) or p == RDFS.label:
            continue
        rel = "type" if p == RDF.type else _local(p)
        rows.append((_short(s), rel, _short(o),
                     label.get(str(s), _local(s)), rel.replace("_", " "), label.get(str(o), _local(o)),
                     "", "", "chembl", "chembl-36"))
    return pd.DataFrame(rows, columns=COLUMNS)
