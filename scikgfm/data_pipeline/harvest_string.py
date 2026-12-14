"""Phase 0 — STRING protein-protein interaction network harvest.

Source
------
STRING v12.0 (Search Tool for the Retrieval of Interacting Genes/Proteins),
the reference database of known and predicted protein-protein interactions.
https://string-db.org/  ·  https://stringdb-downloads.org/

Download URLs (idempotent, fetched by this script)
---------------------------------------------------
    https://stringdb-downloads.org/download/protein.links.v12.0/<taxid>.protein.links.v12.0.txt.gz
    https://stringdb-downloads.org/download/protein.info.v12.0/<taxid>.protein.info.v12.0.txt.gz

links file (space-separated):   protein1 protein2 combined_score
info  file (tab-separated):      #string_protein_id  preferred_name  protein_size  annotation

STRING protein ids are `<taxid>.<locus>` (e.g. 9606.ENSP00000000233). The leading
taxid is used directly for the ``in_organism`` bridge.

License (VERIFIED — https://string-db.org/cgi/access, "Download" / "Access" page):
----------------------------------------------------------------------------------
    "All the data and download files that we distribute are freely available under
     the 'Creative Commons Attribution 4.0 International' (CC BY 4.0) license."
CC-BY-4.0 permits redistribution, commercial use and derivative works with attribution.
Registry license string: ``CC-BY-4.0``, redistribute=True.

CAP / scope (harvest conventions §6 — STRING is enormous, full corpus is billions of edges)
------------------------------------------------------------------------------------
Restricted to FIVE key model organisms and HIGH-CONFIDENCE edges only:
    9606   Homo sapiens
    10090  Mus musculus
    4932   Saccharomyces cerevisiae
    511145 Escherichia coli str. K-12 substr. MG1655
    3702   Arabidopsis thaliana
and combined_score >= 700 (STRING's "high confidence" threshold, scores are 0-1000).
Each undirected pair is emitted ONCE (the links file lists every edge in both
directions; we keep protein1 < protein2 to de-duplicate). This yields ~907k pairs and
the KG lands under the 2,000,000-triple cap with all high-confidence edges retained —
no subsampling required.

Schema — three relation types (as specified by the task)
--------------------------------------------------------
    protein:<sid>       --interacts_with-->    protein:<sid>      one per undirected pair
    interaction:<a>__<b> --has_confidence_bin--> bin:combined_score_<lo>_<hi>
    protein:<sid>       --in_organism-->        taxon:<ncbi>       one per protein

The interaction is a REIFIED node whose id encodes both endpoints, so the confidence
bin is tied to the specific pair (harvest conventions §4). combined_score is a continuous
value and is therefore binned, not stored raw (harvest conventions §3).

Continuous value -> bins (harvest conventions §3)
------------------------------------------
combined_score (700-999 after the high-confidence cut) is binned into QUARTILES computed
over the retained pair distribution across all five organisms. Four bins Q1..Q4,
edges are data-derived integer quantiles (printed at build time, recorded in registry).

Entity-ID conventions (``taxon:`` REUSED as the cross-KG bridge)
----------------------------------------------------------------
    Protein:      protein:<taxid>.<locus>   e.g. protein:9606.ensp00000000233
    Interaction:  interaction:<sid_a>__<sid_b>  (endpoints lowercased, sorted)
    Taxon:        taxon:<ncbi>              e.g. taxon:9606  (bridges the bio KGs)
    Bin:          bin:combined_score_<lo>_<hi>

year/doi are NOT emitted — the links flat file carries no per-edge publication date or
DOI (STRING integrates many evidence channels). The STRING database DOI is in registry.py.

Run
---
    python data_pipeline/harvest_string.py
"""
from __future__ import annotations

import gzip
import os
import subprocess

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW_DIR = os.path.join(DATA_ROOT, "raw", "string")
PROC_DIR = os.path.join(DATA_ROOT, "processed", "string")
KG = "string"

VERSION = "v12.0"
SCORE_CUT = 700  # STRING "high confidence" threshold (combined_score is 0-1000)

# (taxid, organism display name) for the five model organisms in scope
ORGANISMS = [
    ("9606", "Homo sapiens"),
    ("10090", "Mus musculus"),
    ("4932", "Saccharomyces cerevisiae"),
    ("511145", "Escherichia coli str. K-12 substr. MG1655"),
    ("3702", "Arabidopsis thaliana"),
]

COLS = [
    "head_id", "relation_id", "tail_id",
    "head_text", "relation_text", "tail_text",
    "head_type", "tail_type",
    "source_domain", "provenance",
]

LINKS_URL = "https://stringdb-downloads.org/download/protein.links.{v}/{tax}.protein.links.{v}.txt.gz"
INFO_URL = "https://stringdb-downloads.org/download/protein.info.{v}/{tax}.protein.info.{v}.txt.gz"


def _fetch(url: str, dest: str) -> str:
    if os.path.exists(dest):
        print(f"[string] cached: {os.path.basename(dest)}", flush=True)
        return dest
    print(f"[string] downloading {url} ...", flush=True)
    tmp = dest + ".part"
    rc = subprocess.run(
        ["curl", "-sSL", "--fail", "--max-time", "600", "-o", tmp, url],
        capture_output=True, text=True,
    )
    if rc.returncode != 0:
        raise RuntimeError(f"curl failed for {url}:\n{rc.stderr.strip()}")
    os.replace(tmp, dest)
    print(f"[string] saved {os.path.basename(dest)}", flush=True)
    return dest


def _ensure_files() -> None:
    os.makedirs(RAW_DIR, exist_ok=True)
    for tax, _ in ORGANISMS:
        _fetch(LINKS_URL.format(v=VERSION, tax=tax),
               os.path.join(RAW_DIR, f"{tax}.protein.links.{VERSION}.txt.gz"))
        _fetch(INFO_URL.format(v=VERSION, tax=tax),
               os.path.join(RAW_DIR, f"{tax}.protein.info.{VERSION}.txt.gz"))


def _load_names(tax: str) -> dict[str, str]:
    """string_protein_id -> preferred_name for one organism."""
    path = os.path.join(RAW_DIR, f"{tax}.protein.info.{VERSION}.txt.gz")
    names: dict[str, str] = {}
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        next(fh)  # header
        for line in fh:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2:
                names[parts[0]] = parts[1].strip() or parts[0]
    return names


def _read_pairs(tax: str) -> list[tuple[str, str, int]]:
    """Undirected high-confidence pairs (sid_a < sid_b) for one organism."""
    path = os.path.join(RAW_DIR, f"{tax}.protein.links.{VERSION}.txt.gz")
    pairs: list[tuple[str, str, int]] = []
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        next(fh)  # header
        for line in fh:
            p1, p2, s = line.split()
            score = int(s)
            if score < SCORE_CUT:
                continue
            if p1 < p2:  # keep each undirected pair once
                pairs.append((p1, p2, score))
    return pairs


def _quartile_edges(scores: np.ndarray) -> list[tuple[int, int]]:
    """Four contiguous integer-quantile bins over the retained score distribution."""
    q = np.quantile(scores, [0.25, 0.5, 0.75])
    q25, q50, q75 = int(round(q[0])), int(round(q[1])), int(round(q[2]))
    lo, hi = int(scores.min()), int(scores.max())
    # contiguous, non-overlapping integer edges
    return [(lo, q25 - 1), (q25, q50 - 1), (q50, q75 - 1), (q75, hi)]


def build() -> dict:
    _ensure_files()

    # ---- gather all pairs + names ----
    all_pairs: list[tuple[str, str, str, int]] = []  # (tax, sid_a, sid_b, score)
    names: dict[str, str] = {}
    for tax, oname in ORGANISMS:
        names.update(_load_names(tax))
        pairs = _read_pairs(tax)
        print(f"[string] {tax} ({oname}): {len(pairs):,} high-confidence pairs", flush=True)
        for a, b, s in pairs:
            all_pairs.append((tax, a, b, s))
    print(f"[string] total pairs: {len(all_pairs):,}", flush=True)

    scores = np.fromiter((p[3] for p in all_pairs), dtype=np.int32, count=len(all_pairs))
    edges = _quartile_edges(scores)
    print(f"[string] quartile bin edges (combined_score): {edges}", flush=True)

    def bin_for(score: int) -> tuple[str, str]:
        for k, (lo, hi) in enumerate(edges, start=1):
            if lo <= score <= hi:
                bid = f"bin:combined_score_{lo}_{hi}"
                btext = f"combined score {lo}-{hi} (Q{k})"
                return bid, btext
        # fallback (should not happen) — clamp into last bin
        lo, hi = edges[-1]
        return f"bin:combined_score_{lo}_{hi}", f"combined score {lo}-{hi} (Q4)"

    # ---- node registries ----
    ent_text: dict[str, str] = {}
    ent_type: dict[str, str] = {}

    def node(eid: str, text: str, etype: str) -> str:
        if eid not in ent_text:
            ent_text[eid] = text
            ent_type[eid] = etype
        return eid

    # taxon + bin nodes
    tax_node = {}
    for tax, oname in ORGANISMS:
        tax_node[tax] = node(f"taxon:{tax}", oname, "Taxon")
    for k, (lo, hi) in enumerate(edges, start=1):
        node(f"bin:combined_score_{lo}_{hi}", f"combined score {lo}-{hi} (Q{k})", "Bin")

    rows: list[tuple] = []
    seen_protein: set[str] = set()

    def pid(sid: str) -> str:
        return f"protein:{sid.lower()}"

    for tax, a, b, score in all_pairs:
        na = names.get(a, a)
        nb = names.get(b, b)
        pa = node(pid(a), na, "Protein")
        pb = node(pid(b), nb, "Protein")
        prov = f"string#{tax}:{a}-{b}"

        # protein --interacts_with--> protein  (undirected, kept once)
        rows.append((pa, "interacts_with", pb, na, "interacts with", nb,
                     "Protein", "Protein", KG, prov))

        # interaction (reified) --has_confidence_bin--> bin
        inter_id = f"interaction:{a.lower()}__{b.lower()}"
        node(inter_id, f"{na}-{nb} interaction", "Interaction")
        bid, btext = bin_for(score)
        rows.append((inter_id, "has_confidence_bin", bid,
                     f"{na}-{nb} interaction", "has confidence bin", btext,
                     "Interaction", "Bin", KG, f"{prov}:score{score}"))

        # protein --in_organism--> taxon  (once per protein)
        for sid, nm, pn in ((a, na, pa), (b, nb, pb)):
            if pn not in seen_protein:
                seen_protein.add(pn)
                rows.append((pn, "in_organism", tax_node[tax], nm, "in organism",
                             names_org(tax), "Protein", "Taxon", KG, f"string#{tax}:{sid}"))

    df = pd.DataFrame(rows, columns=COLS)
    df = df[df["head_id"] != df["tail_id"]]
    df = df.drop_duplicates().reset_index(drop=True)
    for col in COLS:
        df[col] = df[col].astype("string")

    # ---- side tables ----
    used_ids = pd.unique(pd.concat([df["head_id"], df["tail_id"]], ignore_index=True))
    entities_df = pd.DataFrame(
        [(eid, ent_text[eid], ent_type[eid]) for eid in sorted(used_ids)],
        columns=["id", "text", "type"],
    )
    relations_df = (
        df[["relation_id", "relation_text"]]
        .drop_duplicates().sort_values("relation_id").reset_index(drop=True)
    )

    os.makedirs(PROC_DIR, exist_ok=True)
    df.to_parquet(os.path.join(PROC_DIR, "triples.parquet"), index=False)
    entities_df.to_csv(os.path.join(PROC_DIR, "entities.tsv"), sep="\t", index=False)
    relations_df.to_csv(os.path.join(PROC_DIR, "relations.tsv"), sep="\t", index=False)

    n_triples = len(df)
    print(f"\n[string] {n_triples:,} triples | {len(entities_df):,} entities | "
          f"{len(relations_df)} relations", flush=True)
    print("  triples by relation:")
    for r, n in df["relation_id"].value_counts().items():
        print(f"    {r:22s} {n:>10,}  ({n / n_triples:5.1%})")
    print("  entities by type:")
    for ty, n in entities_df["type"].value_counts().items():
        print(f"    {ty:12s} {n:>10,}")
    return dict(n_triples=n_triples, n_entities=len(entities_df),
                n_relations=len(relations_df), edges=edges)


# organism display name lookup
_ORG = dict(ORGANISMS)


def names_org(tax: str) -> str:
    return _ORG[tax]


if __name__ == "__main__":
    build()
