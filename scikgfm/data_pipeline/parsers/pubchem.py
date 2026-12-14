"""PubChemRDF slice — chemistry bridge KG (source-only).

A focused, tractable slice of PubChemRDF (the full set is ~80B triples / 13TB;
we take ~260 MB of clearly *relational* entity->entity subdomains):

  * compound/general/pc_compound2parent.ttl.gz  -> compound -has_parent-> compound
  * compound/general/pc_compound_role.ttl.gz    -> compound -has_role->  FDAApprovedDrugs
  * pathway/pc_pathway.ttl.gz                    -> pathway  -has_participant-> compound/protein/gene
                                                   (+ pathwayComponent, skos:related pathway->pathway)
  * cooccurrence/pc_cooccurrence_chemical_{chemical,disease,gene}_000001.ttl.gz
        -> compound -cooccurs_with_{chemical,disease,gene}-> {compound,disease,gene}

The cooccurrence dumps reify each pair as a node `cooccurrence:CID<a>_<b>` whose
local id encodes both endpoints (void exampleResource: cooccurrence/CID3672_CID1983);
the type-declaration chunk (..._000001) carries every pair, so the edge is recovered
by splitting the node id on the first underscore after the `CID<digits>` head. The
per-pair pubmed counts live in separate sio property chunks we deliberately skip.

Predicates verified by download+parse (rdflib 7.x / streaming):
  obo:RO_0000087  = has role
  obo:RO_0000057  = has participant
  vocab:has_parent
  bp3:pathwayComponent ; skos:related

License: PubChem data are public domain (US NLM/NCBI).
"""
from __future__ import annotations

import gzip
import os
import re

import pandas as pd

from ..io_utils import download as _dl
from ..schema import COLUMNS

BASE = "https://ftp.ncbi.nlm.nih.gov/pubchem/RDF"
FILES = {
    "pc_compound2parent.ttl.gz": f"{BASE}/compound/general/pc_compound2parent.ttl.gz",
    "pc_compound_role.ttl.gz": f"{BASE}/compound/general/pc_compound_role.ttl.gz",
    "pc_pathway.ttl.gz": f"{BASE}/pathway/pc_pathway.ttl.gz",
    "pc_cooccurrence_chemical_chemical_000001.ttl.gz":
        f"{BASE}/cooccurrence/pc_cooccurrence_chemical_chemical_000001.ttl.gz",
    "pc_cooccurrence_chemical_disease_000001.ttl.gz":
        f"{BASE}/cooccurrence/pc_cooccurrence_chemical_disease_000001.ttl.gz",
    "pc_cooccurrence_chemical_gene_000001.ttl.gz":
        f"{BASE}/cooccurrence/pc_cooccurrence_chemical_gene_000001.ttl.gz",
}

# Keep the processed slice tractable for KGE baselines: each raw cooccurrence
# type-chunk holds 12-15M pairs; cap per type. parent/pathway/role parsed in full.
# Override with PUBCHEM_COOC_LIMIT (0 or negative = keep all).
COOC_LIMIT = int(os.environ.get("PUBCHEM_COOC_LIMIT", "200000"))

_PFX = re.compile(r"^\w+:")          # strip "compound:" / "pathway:" / etc.
_COOC_HEAD = re.compile(r"^(CID\d+)_(.+)$")   # cooccurrence head is always CID<digits>


def download(raw_dir, meta):
    for fname, url in FILES.items():
        _dl(url, os.path.join(raw_dir, fname))


def _local(term: str) -> str:
    """compound:CID2244 -> CID2244 ; <...#FDAApprovedDrugs> handled by caller."""
    return _PFX.sub("", term)


def _iter_triples(path):
    """Yield (subj, pred, obj) tokens from a tab-delimited PubChem turtle dump.

    PubChem ttl is 1 statement-line/triple, tab-separated `subj \t pred \t obj`,
    but repeated objects under one subject/predicate are emitted as a turtle
    `,`-list whose tail elements appear on continuation lines that start with
    whitespace (`\t\tobj ,`). We carry (subj, pred) across such continuations.
    Tokens are returned verbatim (prefixed CURIEs or <full-uris>); the caller
    strips prefixes. `@prefix` lines are skipped.
    """
    subj = pred = None
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for raw in fh:
            if not raw.strip() or raw.startswith("@"):
                continue
            # continuation line: starts with whitespace -> reuse last subj/pred
            cont = raw[0].isspace()
            parts = [t for t in raw.strip().split("\t") if t != ""]
            if not parts:
                continue
            if cont and subj is not None and pred is not None:
                obj = parts[0]
            elif len(parts) >= 3:
                subj, pred, obj = parts[0], parts[1], parts[2]
            else:
                continue
            obj = obj.strip().rstrip(" .;,").strip()
            if obj:
                yield subj, pred, obj


def _rows_parent(path):
    for s, p, o in _iter_triples(path):
        if p != "vocab:has_parent":
            continue
        yield dict(head_id="compound:" + _local(s), relation_id="has_parent",
                   tail_id="compound:" + _local(o), relation_text="has parent",
                   head_type="Compound", tail_type="Compound", provenance="pc_compound2parent")


def _rows_role(path):
    for s, p, o in _iter_triples(path):
        if p != "obo:RO_0000087":
            continue
        role = _local(o.split("#")[-1])
        yield dict(head_id="compound:" + _local(s), relation_id="has_role",
                   tail_id="role:" + role, relation_text="has role", tail_text=role,
                   head_type="Compound", tail_type="Role", provenance="pc_compound_role")


_PW_TAIL_TYPE = {"compound": "Compound", "protein": "Protein", "gene": "Gene"}


def _rows_pathway(path):
    for s, p, o in _iter_triples(path):
        if p == "obo:RO_0000057":  # has participant -> compound / protein / gene
            ns = o.split(":", 1)[0] if ":" in o else ""
            tt = _PW_TAIL_TYPE.get(ns)
            if tt is None:
                continue
            yield dict(head_id="pathway:" + _local(s), relation_id="has_participant",
                       tail_id=f"{ns}:" + _local(o), relation_text="has participant",
                       head_type="Pathway", tail_type=tt, provenance="pc_pathway")
        elif p == "bp3:pathwayComponent":
            yield dict(head_id="pathway:" + _local(s), relation_id="pathway_component",
                       tail_id="pathway:" + _local(o), relation_text="pathway component",
                       head_type="Pathway", tail_type="Pathway", provenance="pc_pathway")
        elif p == "skos:related":
            if o.startswith("pathway:"):
                yield dict(head_id="pathway:" + _local(s), relation_id="related_pathway",
                           tail_id="pathway:" + _local(o), relation_text="related pathway",
                           head_type="Pathway", tail_type="Pathway", provenance="pc_pathway")


def _rows_cooc(path, rel, tail_ns, tail_type, limit):
    """Reconstruct compound -> X edges from cooccurrence node ids."""
    n = 0
    seen = set()
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            if "vocab:Cooccurrence" not in line:
                continue
            node = line.split(None, 1)[0]
            if node.startswith("cooccurrence:"):
                local = node[len("cooccurrence:"):]
            elif "/cooccurrence/" in node:  # full-uri form <...>
                local = node.rstrip(">").rsplit("/", 1)[-1]
            else:
                continue
            m = _COOC_HEAD.match(local)
            if not m:
                continue
            head, tail = m.group(1), m.group(2)
            if (head, tail) in seen:
                continue
            seen.add((head, tail))
            yield dict(head_id="compound:" + head, relation_id=rel,
                       tail_id=f"{tail_ns}:" + tail, relation_text=rel.replace("_", " "),
                       head_type="Compound", tail_type=tail_type,
                       provenance=os.path.basename(path).replace(".ttl.gz", ""))
            n += 1
            if limit and limit > 0 and n >= limit:
                break


def parse(raw_dir, meta) -> pd.DataFrame:
    p = lambda f: os.path.join(raw_dir, f)
    rows = []
    rows += _rows_parent(p("pc_compound2parent.ttl.gz"))
    rows += _rows_role(p("pc_compound_role.ttl.gz"))
    rows += _rows_pathway(p("pc_pathway.ttl.gz"))
    rows += _rows_cooc(p("pc_cooccurrence_chemical_chemical_000001.ttl.gz"),
                       "cooccurs_with_chemical", "compound", "Compound", COOC_LIMIT)
    rows += _rows_cooc(p("pc_cooccurrence_chemical_disease_000001.ttl.gz"),
                       "cooccurs_with_disease", "disease", "Disease", COOC_LIMIT)
    rows += _rows_cooc(p("pc_cooccurrence_chemical_gene_000001.ttl.gz"),
                       "cooccurs_with_gene", "gene", "Gene", COOC_LIMIT)

    df = pd.DataFrame(rows)
    df["source_domain"] = "pubchem"
    for c in COLUMNS:
        if c not in df.columns:
            df[c] = ""
    return df[COLUMNS]
