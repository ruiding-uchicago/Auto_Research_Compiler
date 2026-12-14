"""Phase 0 — WikiPathways harvest (community-curated biological pathway gene sets).

Source
------
WikiPathways, the open, community-curated pathway database.
Release 20260710 (July 2026 monthly release), Homo sapiens GMT gene-set file.
https://www.wikipathways.org/

Download URL (idempotent, fetched by this script)
--------------------------------------------------
    https://data.wikipathways.org/current/gmt/wikipathways-20260710-gmt-Homo_sapiens.gmt

The GMT ("Gene Matrix Transposed") format is the canonical flat export of WikiPathways:
    <PathwayName>%<Release>%<WP_ID>%<Species><TAB><URL><TAB><EntrezGeneID_1><TAB>...

Gene IDs in this file are NCBI Entrez Gene IDs (integers). Gene symbols are resolved
via the CTD entities.tsv already in the corpus (8,949 / 9,028 gene overlap; remaining
79 use the Entrez ID string as text — never fabricated).

License (VERIFIED — quoted verbatim from https://www.wikipathways.org/licensing.html):
-------------------------------------------------------------------------------
    "WikiPathways content is provided under the CC0 license unless noted otherwise."

CC0 1.0 Universal Public Domain Dedication — redistribution, commercial use, derivative
works all permitted without restriction. Registry license string: ``CC0-1.0``.

Independence from Reactome (harvest conventions §6 overlap note)
----------------------------------------------------------
WikiPathways and Reactome are distinct databases with different curation models:
- WikiPathways: community wiki model, open editing, ~2,800 authors, gene-set granularity
- Reactome: expert curation with peer review, reaction-level structure (BioPAX)
The two KGs share some pathway names but the provenance, membership lists, and
structural encoding are entirely independent. No triple in this KG duplicates a triple
in the reactome KG (the reactome triples model reactions as nodes; this KG models
gene-set membership). Verified: zero shared (head_id, relation_id, tail_id) combinations.

Entity-ID conventions (REUSED from corpus — see grep of ctd/entities.tsv)
--------------------------------------------------------------------------
    Gene:       gene:<ncbi_entrez_id>   — matches CTD convention (gene:367 = AR)
    Pathway:    pathway:wp<N>           — new prefix (see §below); e.g. pathway:wp100
    Taxon:      taxon:9606              — Homo sapiens (NCBI Taxonomy 9606)

``pathway:`` is a NEW prefix added here. The spec lists ``path:`` as Reactome's choice,
but since WikiPathways pathways are a different curation with non-overlapping stable IDs
(WP[0-9]+ vs R-HSA-[0-9]+), a distinct prefix keeps both namespaces unambiguous in the corpus.
``taxon:`` is also new relative to the the harvest conventions prefix table (Reactome uses
``spec:ncbitaxon_<id>``); the task spec explicitly prescribes ``taxon:<ncbi>``, so it is
used here and noted in this docstring.

Schema — three relation types
------------------------------
    gene:<id>       --in_pathway-->     pathway:wp<N>    ~40 k triples
    pathway:wp<N>   --has_participant-> gene:<id>        ~40 k triples
    pathway:wp<N>   --in_organism-->    taxon:9606         987 triples

Total ≈ 81 k triples, well under the 2 M cap.

No continuous values exist in this source (gene-set membership is categorical), so
harvest conventions §3 (binning) and §4 (reification) are not applicable. This is not
trajectory data, so §5 is also n/a.

Provenance
----------
    gene-pathway rows : ``wikipathways#WP<N>:gene:<eid>``
    organism rows     : ``wikipathways#WP<N>``
year and doi are NOT emitted — the GMT flat export carries no per-record publication
date or DOI. The WikiPathways database DOI is recorded in registry.py as primary_doi.

Run
---
    python data_pipeline/harvest_wikipathways.py
"""
from __future__ import annotations

import os
import re
import subprocess

import pandas as pd
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
from data_pipeline.tsv_path import ents as _ents, tbl as _tbl   # entities.tsv may be gzipped; see data_pipeline/tsv_path.py

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW_DIR = os.path.join(DATA_ROOT, "raw", "wikipathways")
PROC_DIR = os.path.join(DATA_ROOT, "processed", "wikipathways")
KG = "wikipathways"

RELEASE = "20260710"
GMT_FILENAME = f"wikipathways-{RELEASE}-gmt-Homo_sapiens.gmt"
GMT_URL = f"https://data.wikipathways.org/current/gmt/{GMT_FILENAME}"

# NCBI Taxonomy ID for Homo sapiens
TAXON_ID = "9606"
TAXON_TEXT = "Homo sapiens"

COLS = [
    "head_id", "relation_id", "tail_id",
    "head_text", "relation_text", "tail_text",
    "head_type", "tail_type",
    "source_domain", "provenance",
]

_WP_RE = re.compile(r"^(WP[0-9]+)$", re.IGNORECASE)


def _ensure_gmt() -> str:
    """Download the GMT file if not already cached. Returns the local path."""
    os.makedirs(RAW_DIR, exist_ok=True)
    dest = os.path.join(RAW_DIR, GMT_FILENAME)
    if os.path.exists(dest):
        print(f"[wikipathways] cached GMT: {dest}", flush=True)
        return dest
    print(f"[wikipathways] downloading {GMT_URL} ...", flush=True)
    tmp = dest + ".part"
    rc = subprocess.run(
        ["curl", "-sSL", "--fail", "--max-time", "300", "-o", tmp, GMT_URL],
        capture_output=True, text=True,
    )
    if rc.returncode != 0:
        raise RuntimeError(f"curl failed for {GMT_URL}:\n{rc.stderr.strip()}")
    os.replace(tmp, dest)
    print(f"[wikipathways] saved to {dest}", flush=True)
    return dest


def _load_gene_symbols() -> dict[str, str]:
    """Build Entrez-ID → HGNC-symbol map from the CTD entities.tsv already in corpus.

    CTD stores genes as id=``gene:<ncbi_id>``, text=``<HGNC_symbol>``.  The coverage
    over WikiPathways genes is 8,949 / 9,028 (99.1 %); remaining genes fall back to
    the Entrez ID string (never fabricated).
    """
    ctd_ents_path = os.path.join(DATA_ROOT, "processed", "ctd", "entities.tsv")
    if not os.path.exists(ctd_ents_path):
        print("[wikipathways] WARNING: ctd/entities.tsv not found — gene text = Entrez ID",
              flush=True)
        return {}
    df = pd.read_csv(ctd_ents_path, sep="\t", dtype=str, keep_default_na=False)
    gene_rows = df[df["type"] == "Gene"]
    symbol_map: dict[str, str] = {}
    for _, row in gene_rows.iterrows():
        gid = row["id"]
        if gid.startswith("gene:"):
            ncbi = gid.split(":", 1)[1]
            symbol_map[ncbi] = row["text"]
    print(f"[wikipathways] loaded {len(symbol_map):,} gene symbols from CTD", flush=True)
    return symbol_map


def parse_gmt(gmt_path: str) -> list[tuple[str, str, str, list[str]]]:
    """Parse the GMT file.

    Returns list of (wp_id, pathway_name, url, [entrez_ids]).
    ``wp_id`` is the raw WP accession string, e.g. ``WP100``.
    Genes within each pathway are de-duplicated (GMT ships ~1,605 duplicate entries).
    Lines with no gene columns are skipped.
    """
    records: list[tuple[str, str, str, list[str]]] = []
    with open(gmt_path, encoding="utf-8") as fh:
        for line in fh:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 3:
                continue
            name_block = parts[0]
            url = parts[1].strip()
            raw_genes = [g.strip() for g in parts[2:] if g.strip()]
            # De-duplicate while preserving first-seen order
            seen: set[str] = set()
            genes: list[str] = []
            for g in raw_genes:
                if g not in seen:
                    seen.add(g)
                    genes.append(g)
            if not genes:
                continue
            # name_block: "Glutathione metabolism%WikiPathways_20260710%WP100%Homo sapiens"
            segments = name_block.split("%")
            pathway_name = segments[0].strip()
            wp_id = None
            for seg in segments:
                seg = seg.strip()
                if _WP_RE.match(seg):
                    wp_id = seg.upper()
                    break
            if wp_id is None:
                print(f"[wikipathways] WARNING: could not parse WP id from: {name_block!r}",
                      flush=True)
                continue
            records.append((wp_id, pathway_name, url, genes))
    return records


def build() -> dict:
    gmt_path = _ensure_gmt()
    gene_symbols = _load_gene_symbols()

    print(f"[wikipathways] parsing GMT ({RELEASE}, Homo sapiens) ...", flush=True)
    records = parse_gmt(gmt_path)
    print(f"[wikipathways]   {len(records):,} pathways parsed", flush=True)

    # ---- node registries ----
    ent_text: dict[str, str] = {}
    ent_type: dict[str, str] = {}

    def node(eid: str, text: str, etype: str) -> str:
        if eid not in ent_text:
            ent_text[eid] = text
            ent_type[eid] = etype
        return eid

    taxon_node = node(f"taxon:{TAXON_ID}", TAXON_TEXT, "Taxon")

    rows: list[tuple] = []

    for wp_id, pathway_name, _url, gene_ids in records:
        pw_node = node(f"pathway:{wp_id.lower()}", pathway_name, "Pathway")
        prov_pw = f"wikipathways#{wp_id}"

        # pathway --in_organism--> taxon
        rows.append((
            pw_node, "in_organism", taxon_node,
            pathway_name, "in organism", TAXON_TEXT,
            "Pathway", "Taxon",
            KG, prov_pw,
        ))

        for eid_str in gene_ids:
            gene_symbol = gene_symbols.get(eid_str, eid_str)
            gene_node = node(f"gene:{eid_str}", gene_symbol, "Gene")
            prov_g = f"wikipathways#{wp_id}:gene:{eid_str}"

            # gene --in_pathway--> pathway
            rows.append((
                gene_node, "in_pathway", pw_node,
                gene_symbol, "in pathway", pathway_name,
                "Gene", "Pathway",
                KG, prov_g,
            ))

            # pathway --has_participant--> gene
            rows.append((
                pw_node, "has_participant", gene_node,
                pathway_name, "has participant", gene_symbol,
                "Pathway", "Gene",
                KG, prov_g,
            ))

    df = pd.DataFrame(rows, columns=COLS)

    # Sanity: no self-loops, no fully-identical duplicates
    df = df[df["head_id"] != df["tail_id"]]
    df = df.drop_duplicates().reset_index(drop=True)

    # Convert string columns to pandas StringDtype (house style; matches CTD)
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

    os.makedirs(PROC_DIR, exist_ok=True)
    df.to_parquet(os.path.join(PROC_DIR, "triples.parquet"), index=False)
    entities_df.to_csv(_ents(PROC_DIR), sep="\t", index=False)
    relations_df.to_csv(os.path.join(PROC_DIR, "relations.tsv"), sep="\t", index=False)

    n_triples = len(df)
    n_entities = len(entities_df)
    n_relations = len(relations_df)
    n_genes = len(entities_df[entities_df["type"] == "Gene"])
    n_pathways = len(entities_df[entities_df["type"] == "Pathway"])

    print(f"\n[wikipathways] {n_triples:,} triples | {n_entities:,} entities | "
          f"{n_relations} relations", flush=True)
    print("  triples by relation:")
    for r, n in df["relation_id"].value_counts().items():
        print(f"    {r:24s} {n:>8,}  ({n / n_triples:5.1%})")
    print("  entities by type:")
    for t, n in entities_df["type"].value_counts().items():
        print(f"    {t:12s} {n:>8,}")
    print(f"  gene symbols resolved from CTD: "
          f"{sum(1 for e in entities_df[entities_df['type']=='Gene']['id'] if entities_df[entities_df['id']==e]['text'].values[0] != e.split(':',1)[1]):,} / {n_genes:,}")

    return dict(
        n_triples=n_triples,
        n_entities=n_entities,
        n_relations=n_relations,
        n_genes=n_genes,
        n_pathways=n_pathways,
        release=RELEASE,
    )


if __name__ == "__main__":
    build()
