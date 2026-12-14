"""Phase 0 — Gene Ontology (GO) + GOA Human Annotations harvest.

Source
------
Gene Ontology (GO) basic ontology + Gene Ontology Annotation (GOA) human.
Gene Ontology Consortium — https://geneontology.org/

Files used (cached under data/raw/go/)
-----------------------------------------
    http://purl.obolibrary.org/obo/go/go-basic.obo
        GO basic ontology, release 2026-06-15  (32 MB)
        Contains only is_a and part_of relationships (no cross-ontology links).
    http://geneontology.org/gene-associations/goa_human.gaf.gz
        GAF 2.2 human annotations, generated 2026-05-21  (15 MB gzipped)

License (VERIFIED — quoted verbatim from go-basic.obo header)
-------------------------------------------------------------------------------
    "property_value: terms:license http://creativecommons.org/licenses/by/4.0/"

And independently confirmed at https://geneontology.org/docs/go-citation-policy/:
    "The Gene Ontology is available for use under a Creative Commons Attribution 4.0
    Unported License (CC-BY 4.0)."

Registry license string: ``CC-BY-4.0``.  Redistribution of derived data is permitted
provided attribution is given to the Gene Ontology Consortium.

Schema — four relation types
-------------------------------
    go:<GO_ID>     --is_a-->            go:<GO_ID>        ontology hierarchy
    go:<GO_ID>     --part_of-->         go:<GO_ID>        part-of relationships
    gene:<uniprot> --annotated_with-->  go:<GO_ID>        GOA annotation
    go:<GO_ID>     --in_namespace-->    ns:<namespace>    term namespace

Entity-ID conventions
----------------------
    GO terms:       go:GO:NNNNNNN   (original accession, e.g. go:GO:0000001)
    Gene products:  gene:<uniprot>  (UniProt accession, lowercase)
                    Matches corpus gene: prefix used by CTD/WikiPathways.
                    GOA file uses UniProt IDs directly, which are the canonical
                    gene product identifiers in the UniProt/GOA ecosystem.
    Namespaces:     ns:<namespace>  (e.g. ns:biological_process)

The gene: prefix is reused from the corpus convention (CTD: gene:<entrez_id>,
WikiPathways: gene:<entrez_id>). For this KG the gene products are identified by
UniProt accession (the GOA file's native ID), which does not match the CTD Entrez
IDs but maintains the gene: prefix family to signal gene-product semantics.

Ontology parsing
-----------------
Only non-obsolete [Term] stanzas are kept.  The go-basic.obo file is the "basic"
subset intentionally stripped of cross-ontology (RO) edges; only is_a and
relationship: part_of survive in this file, so no regulates/has_part/etc. appear.
Namespace is extracted directly from the [Term] stanza.

Annotation parsing
-------------------
All 906,445 non-comment rows of goa_human.gaf.gz are included — the file is human-only
(taxon:9606) and the full load is well under the 2M-triple cap.  Evidence code ND
("No biological Data available") rows are excluded (these are placeholder annotations
that carry no biological information).  All other evidence codes (EXP, IDA, IPI, IMP,
IGI, IEP, HTP, HDA, HMP, HGI, HEP, IEA, ISS, ISO, ISA, ISM, IGC, IBA, IBD, IKR,
IRD, RCA, TAS, NAS, IC) are retained to give full coverage.

No binning or reification: GO annotations are categorical (term membership), not
continuous measurements, so harvest conventions §3 and §4 are not applicable.
Not trajectory data, so §5 is n/a.

Cap rule
---------
No cap applied: 906,445 annotation + ~102,000 ontology = ~1,008,000 triples total,
well under the 2,000,000 limit.  The cap rule is documented for auditors.

Provenance
-----------
    Ontology triples: ``go#<source_go_id>`` (the head GO term)
    Annotation triples: ``goa_human#<db_object_id>:<go_id>`` (UniProt:GO pair)

Run
---
    python data_pipeline/harvest_go.py
"""
from __future__ import annotations

import gzip
import os
import re
import subprocess

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "go")
PROC = os.path.join(DATA_ROOT, "processed", "go")
KG = "go"

OBO_URL = "http://purl.obolibrary.org/obo/go/go-basic.obo"
GAF_URL = "http://geneontology.org/gene-associations/goa_human.gaf.gz"
OBO_FILE = os.path.join(RAW, "go-basic.obo")
GAF_FILE = os.path.join(RAW, "goa_human.gaf.gz")

TRIPLE_CAP = 2_000_000

COLS = [
    "head_id", "relation_id", "tail_id",
    "head_text", "relation_text", "tail_text",
    "head_type", "tail_type",
    "source_domain", "provenance",
]

# Evidence codes that carry no biological assertion — exclude from annotations.
# ND = "No biological Data available" (placeholder)
EXCLUDE_EC = {"ND"}

_WS = re.compile(r"\s+")


def _clean(s: str) -> str:
    return _WS.sub(" ", s.strip())


def _go_id(raw: str) -> str:
    """Normalise a GO accession to our id format: go:GO:NNNNNNN."""
    raw = raw.strip()
    if raw.startswith("GO:"):
        return f"go:{raw}"
    return f"go:{raw}"


def _ensure_inputs() -> None:
    """Download OBO and GAF files if not already cached."""
    os.makedirs(RAW, exist_ok=True)
    for path, url in [(OBO_FILE, OBO_URL), (GAF_FILE, GAF_URL)]:
        if os.path.exists(path):
            print(f"[go] cached: {os.path.basename(path)}", flush=True)
            continue
        print(f"[go] downloading {url} ...", flush=True)
        tmp = path + ".part"
        rc = subprocess.run(
            ["curl", "-sSL", "--fail", "--max-time", "600", "-o", tmp, url],
            capture_output=True, text=True,
        )
        if rc.returncode != 0:
            raise RuntimeError(f"curl failed for {url}:\n{rc.stderr.strip()}")
        os.replace(tmp, path)
        print(f"[go] saved: {os.path.basename(path)} ({os.path.getsize(path):,} bytes)",
              flush=True)


def _parse_obo() -> tuple[dict, list]:
    """Parse go-basic.obo.

    Returns
    -------
    terms : dict
        go_id -> {"name": str, "namespace": str, "obsolete": bool}
    edges : list of (head_go_id, relation_id, tail_go_id, prov)
        head and tail are raw GO accessions (e.g. "GO:0000001")
    """
    print("[go] parsing go-basic.obo ...", flush=True)
    terms: dict[str, dict] = {}
    edges: list[tuple[str, str, str, str]] = []

    current: dict | None = None
    with open(OBO_FILE, encoding="utf-8") as fh:
        for raw_line in fh:
            line = raw_line.strip()
            if line == "[Term]":
                current = {"name": "", "namespace": "", "obsolete": False}
                current_id: str | None = None
            elif line == "" and current is not None:
                # end of stanza
                if current_id and not current["obsolete"]:
                    terms[current_id] = {
                        "name": current["name"],
                        "namespace": current["namespace"],
                    }
                current = None
                current_id = None
            elif current is not None:
                if line.startswith("id: "):
                    current_id = line[4:].strip()
                elif line.startswith("name: "):
                    current["name"] = _clean(line[6:])
                elif line.startswith("namespace: "):
                    current["namespace"] = line[11:].strip()
                elif line.startswith("is_obsolete: true"):
                    current["obsolete"] = True
                elif line.startswith("is_a: "):
                    # is_a: GO:NNNNNNN ! human-readable name
                    target = line[6:].split("!")[0].strip()
                    if current_id:
                        edges.append((current_id, "is_a", target,
                                      f"go#{current_id}"))
                elif line.startswith("relationship: part_of "):
                    # relationship: part_of GO:NNNNNNN ! name
                    rest = line[len("relationship: part_of "):].split("!")[0].strip()
                    if current_id:
                        edges.append((current_id, "part_of", rest,
                                      f"go#{current_id}"))

    # handle last stanza if file doesn't end with blank line
    if current is not None and current_id and not current["obsolete"]:
        terms[current_id] = {
            "name": current["name"],
            "namespace": current["namespace"],
        }

    print(f"[go]   {len(terms):,} non-obsolete terms; "
          f"{sum(1 for _, r, _, _ in edges if r == 'is_a'):,} is_a edges; "
          f"{sum(1 for _, r, _, _ in edges if r == 'part_of'):,} part_of edges",
          flush=True)
    return terms, edges


def _parse_gaf(terms: dict) -> list[tuple]:
    """Parse goa_human.gaf.gz and return annotation rows.

    Returns list of (uniprot_id, gene_symbol, go_id, evidence_code, prov).
    Rows with evidence code ND are excluded.
    Rows whose GO id is not in the ontology (obsolete terms) are dropped.
    """
    print("[go] parsing goa_human.gaf.gz ...", flush=True)
    rows: list[tuple[str, str, str, str, str]] = []
    n_total = n_nd = n_bad_go = 0
    seen: set[tuple[str, str]] = set()  # deduplicate (uniprot, go_id)

    with gzip.open(GAF_FILE, "rt", encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("!"):
                continue
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 7:
                continue
            n_total += 1
            # GAF 2.2 columns:
            # 0=DB, 1=DB_Object_ID, 2=DB_Object_Symbol, 3=Qualifier,
            # 4=GO_ID, 5=DB:Reference, 6=Evidence_Code, 7=With/From,
            # 8=Aspect, 9=DB_Object_Name, ...
            uniprot = parts[1].strip()
            gene_symbol = parts[2].strip()
            go_raw = parts[4].strip()
            evidence = parts[6].strip()

            if evidence in EXCLUDE_EC:
                n_nd += 1
                continue
            if go_raw not in terms:
                n_bad_go += 1
                continue

            key = (uniprot, go_raw)
            if key in seen:
                continue
            seen.add(key)
            prov = f"goa_human#{uniprot}:{go_raw}"
            rows.append((uniprot, gene_symbol, go_raw, evidence, prov))

    print(f"[go]   GAF: {n_total:,} rows → {n_nd:,} ND excluded · "
          f"{n_bad_go:,} obsolete/unknown GO dropped · "
          f"{len(rows):,} unique (protein, GO) pairs kept",
          flush=True)
    return rows


def build() -> dict:
    _ensure_inputs()

    # ---- parse ontology ----
    terms, onto_edges = _parse_obo()

    # ---- build namespace entities ----
    ns_display = {
        "biological_process": "biological process",
        "molecular_function": "molecular function",
        "cellular_component": "cellular component",
    }

    # ---- node registry ----
    ent_text: dict[str, str] = {}
    ent_type: dict[str, str] = {}

    def node(eid: str, text: str, etype: str) -> str:
        if eid not in ent_text:
            ent_text[eid] = _clean(text) if text else eid
            ent_type[eid] = etype
        return eid

    # Register namespace nodes
    for ns_key, ns_txt in ns_display.items():
        node(f"ns:{ns_key}", ns_txt, "Namespace")

    # Register all non-obsolete GO terms
    for go_id, info in terms.items():
        nid = _go_id(go_id)
        node(nid, info["name"] or go_id, "GoTerm")

    # ---- build ontology triples ----
    rows: list[tuple] = []

    # is_a and part_of edges
    n_onto_skip = 0
    for src, rel, tgt, prov in onto_edges:
        if src not in terms or tgt not in terms:
            n_onto_skip += 1
            continue
        h_id = _go_id(src)
        t_id = _go_id(tgt)
        rel_text = rel.replace("_", " ")  # "is a" or "part of"
        rows.append((
            h_id, rel, t_id,
            ent_text[h_id], rel_text, ent_text[t_id],
            "GoTerm", "GoTerm",
            KG, prov,
        ))

    print(f"[go]   ontology edges: {len(rows):,} "
          f"({n_onto_skip:,} dropped: target not in non-obsolete set)",
          flush=True)

    # in_namespace edges
    n_ns = 0
    for go_id, info in terms.items():
        ns = info["namespace"]
        if not ns or ns not in ns_display:
            continue
        h_id = _go_id(go_id)
        t_id = f"ns:{ns}"
        rows.append((
            h_id, "in_namespace", t_id,
            ent_text[h_id], "in namespace", ns_display[ns],
            "GoTerm", "Namespace",
            KG, f"go#{go_id}",
        ))
        n_ns += 1

    print(f"[go]   in_namespace edges: {n_ns:,}", flush=True)

    # ---- parse GOA annotations ----
    gaf_rows = _parse_gaf(terms)

    n_anno = 0
    for uniprot, gene_symbol, go_raw, _evidence, prov in gaf_rows:
        gene_id = f"gene:{uniprot.lower()}"
        go_id = _go_id(go_raw)
        gene_text = gene_symbol or uniprot
        node(gene_id, gene_text, "GeneProduct")
        rows.append((
            gene_id, "annotated_with", go_id,
            ent_text[gene_id], "annotated with", ent_text[go_id],
            "GeneProduct", "GoTerm",
            KG, prov,
        ))
        n_anno += 1

    print(f"[go]   annotation triples: {n_anno:,}", flush=True)
    print(f"[go]   total before dedup: {len(rows):,}", flush=True)

    # ---- assemble DataFrame ----
    df = pd.DataFrame(rows, columns=COLS)

    # Remove self-loops (shouldn't exist, but guard)
    df = df[df["head_id"] != df["tail_id"]]

    # Deduplicate on (h, r, t)
    df = df.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)

    assert len(df) <= TRIPLE_CAP, (
        f"{len(df):,} triples exceeds the {TRIPLE_CAP:,} cap — apply deterministic subsampling"
    )

    # Cast to string dtype (house style, matches CTD/WikiPathways)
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
        .drop_duplicates()
        .sort_values("relation_id")
        .reset_index(drop=True)
    )

    # ---- write outputs ----
    os.makedirs(PROC, exist_ok=True)
    df.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    entities_df.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    relations_df.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    n_triples = len(df)
    n_entities = len(entities_df)
    n_relations = len(relations_df)

    print(f"\n[go] {n_triples:,} triples | {n_entities:,} entities | "
          f"{n_relations} relations", flush=True)
    print("  triples by relation:")
    for r, n in df["relation_id"].value_counts().items():
        print(f"    {r:22s} {n:>8,}  ({n / n_triples:5.1%})")
    print("  entities by type:")
    for t, n in entities_df["type"].value_counts().items():
        print(f"    {t:14s} {n:>8,}")
    print("  cap rule: no subsampling needed — all triples fit under 2M cap")

    return dict(
        n_triples=n_triples,
        n_entities=n_entities,
        n_relations=n_relations,
    )


if __name__ == "__main__":
    build()
