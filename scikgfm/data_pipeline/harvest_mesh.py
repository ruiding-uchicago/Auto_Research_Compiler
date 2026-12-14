"""Phase 0 — mesh harvest (Medical Subject Headings RDF).

Source
------
MeSH RDF N-Triples (2023 release), published by the US National Library of Medicine:
    Download URL:  https://nlmpubs.nlm.nih.gov/projects/mesh/rdf/mesh.nt.gz
    Browse UI:     https://id.nlm.nih.gov/mesh/
    Vocabulary:    https://hhs.github.io/meshrdf/

Retrieved 2026-07-22.
File: mesh.nt.gz (129 MB compressed → 2.1 GB / 18,334,034 N-Triple lines uncompressed).

Primary citation
----------------
National Library of Medicine. "Medical Subject Headings (MeSH)."
https://www.nlm.nih.gov/mesh/

License (VERIFIED)
------------------
MeSH is produced by the US National Library of Medicine (NLM), a component of the
National Institutes of Health (NIH) and an agency of the US Government.
Per 17 U.S.C. §105, works of the US Government are not subject to copyright and
are in the public domain within the United States.
NLM's MeSH use statement (https://www.nlm.nih.gov/mesh/meshhome.html, retrieved
2026-07-22) reads verbatim:
    "MeSH is provided free to the public. If you use or redistribute MeSH data,
     please acknowledge the National Library of Medicine as the data provider."
Registry license string: "US-Gov-PD".  redistribute=True.

Download (idempotent; file cached under data/raw/mesh/):
----------------------------------------------------------
    mkdir -p data/raw/mesh
    curl -L -o data/raw/mesh/mesh.nt.gz \\
        https://nlmpubs.nlm.nih.gov/projects/mesh/rdf/mesh.nt.gz
    # Optionally decompress for faster repeated runs (~4x speed):
    gunzip -k data/raw/mesh/mesh.nt.gz

Triple schema (9 relation types)
---------------------------------
MeSH RDF predicate            → relation_id               | head_type  | tail_type
------------------------------|---------------------------|------------|----------
vocab#broaderDescriptor        → broader_descriptor        | Descriptor | Descriptor
vocab#seeAlso                  → related_to                | Descriptor | Descriptor
vocab#pharmacologicalAction    → has_pharmacological_action| Descriptor | Descriptor
vocab#preferredConcept         → has_preferred_concept     | Descriptor | Concept
vocab#concept                  → has_concept               | Descriptor | Concept
vocab#treeNumber               → has_tree_number           | Descriptor | TreeNumber
vocab#parentTreeNumber         → has_parent_tree_number    | TreeNumber | TreeNumber
vocab#preferredTerm            → has_preferred_term        | Concept    | Term
vocab#term                     → has_term                  | Concept    | Term

Note: vocab#preferredTerm appears on both Concept (M*) and SupplementalDescriptor (C*)
entities in MeSH RDF; entity types are assigned from rdf:type triples collected in the
same pass.

Entity-ID prefix
----------------
mesh:  — used for ALL MeSH entity types (Descriptor, Concept, Term, TreeNumber, Qualifier).
         Local IDs are lowercased: mesh:d000001, mesh:m0000001, mesh:t000001, mesh:a01.111.
         NEW prefix — no existing the harvest conventions prefix fits a medical ontology entity.

No continuous values exist in MeSH RDF (all relations are structural: taxonomy,
cross-references, concept/term links). NO BINNING required (harvest conventions §3).
No measurement events to reify (harvest conventions §4).

Cap rule (harvest conventions §6 — ≤ 2M triples)
------------------------------------------
Estimated combined predicate count before dedup (from a full-file predicate scan):
  broader_descriptor       42,114
  related_to                9,193
  has_pharmacological_action 15,707
  has_preferred_concept   357,736
  has_concept             111,360
  has_tree_number          64,660
  has_parent_tree_number   81,591
  has_preferred_term      824,712
  has_term                396,721
  ──────────────────────────────
  estimated total       1,903,794

Well under the 2M cap with no subsampling needed.
If the actual deduped count exceeds 2M, finalize() applies deterministic
blake2b-hash subsampling (seed = "mesh").

Registry entry (do NOT add to registry.py — report only)
---------------------------------------------------------
"mesh": {
    "layer": "far",
    "role": "source",
    "fmt": "nt",
    "license": "US-Gov-PD",
    "domains": ["medical-ontology", "pharmacology", "anatomy", "disease"],
    "source": (
        "MeSH (Medical Subject Headings) RDF 2023 release, NLM/NIH. "
        "https://nlmpubs.nlm.nih.gov/projects/mesh/rdf/mesh.nt.gz. "
        "~1.9M triples: descriptor hierarchy (broaderDescriptor), tree-number "
        "positions (treeNumber/parentTreeNumber), concept/term links, "
        "pharmacological-action cross-refs, and seeAlso descriptor relations."
    ),
}

Lineage
-------
primary_doi:          none (NLM data product, not a paper)
upstream_dataset_ids: none (primary NLM curation)
generation_process:   curated (expert NLM editorial curation)
extraction_pipeline:  own parser (this script)
retrieved_at:         2026-07-22

Run
---
    python data_pipeline/harvest_mesh.py
"""
from __future__ import annotations

import gzip
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kg_common import EntityTable, clean_text, finalize

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "mesh")
PROC = os.path.join(DATA_ROOT, "processed", "mesh")
KG = "mesh"

NT_FILE = os.path.join(RAW, "mesh.nt")      # uncompressed (preferred, ~4× faster)
NT_GZ = os.path.join(RAW, "mesh.nt.gz")     # compressed fallback

MESH_BASE = "http://id.nlm.nih.gov/mesh/"
VOCAB_BASE = "http://id.nlm.nih.gov/mesh/vocab#"

RDFS_LABEL_P = "<http://www.w3.org/2000/01/rdf-schema#label>"
RDF_TYPE_P = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>"
PREF_LABEL_P = f"<{VOCAB_BASE}prefLabel>"

# MeSH RDF predicate URI → (relation_id, relation_text)
TARGET_PRED_MAP: dict[str, tuple[str, str]] = {
    f"<{VOCAB_BASE}broaderDescriptor>":     ("broader_descriptor",         "broader descriptor"),
    f"<{VOCAB_BASE}seeAlso>":               ("related_to",                 "related to"),
    f"<{VOCAB_BASE}pharmacologicalAction>": ("has_pharmacological_action",  "has pharmacological action"),
    f"<{VOCAB_BASE}preferredConcept>":      ("has_preferred_concept",       "has preferred concept"),
    f"<{VOCAB_BASE}concept>":               ("has_concept",                 "has concept"),
    f"<{VOCAB_BASE}treeNumber>":            ("has_tree_number",             "has tree number"),
    f"<{VOCAB_BASE}parentTreeNumber>":      ("has_parent_tree_number",      "has parent tree number"),
    f"<{VOCAB_BASE}preferredTerm>":         ("has_preferred_term",          "has preferred term"),
    f"<{VOCAB_BASE}term>":                  ("has_term",                    "has term"),
}

# rdf:type object URI → entity type in our schema
VOCAB_TYPE_MAP: dict[str, str] = {
    f"<{VOCAB_BASE}Descriptor>":                  "Descriptor",
    f"<{VOCAB_BASE}TopicalDescriptor>":            "Descriptor",
    f"<{VOCAB_BASE}GeographicalDescriptor>":       "Descriptor",
    f"<{VOCAB_BASE}CheckTag>":                     "Descriptor",
    f"<{VOCAB_BASE}PublicationType>":              "Descriptor",
    f"<{VOCAB_BASE}SupplementalDescriptor>":       "Descriptor",
    f"<{VOCAB_BASE}Concept>":                      "Concept",
    f"<{VOCAB_BASE}Term>":                         "Term",
    f"<{VOCAB_BASE}TreeNumber>":                   "TreeNumber",
    f"<{VOCAB_BASE}Qualifier>":                    "Qualifier",
    f"<{VOCAB_BASE}AllowedDescriptorQualifierPair>": "DescriptorQualifierPair",
}

CAP = 2_000_000


# ─────────────────────────────────────────── helpers ──────────────────────────

def _local(uri_token: str) -> str | None:
    """Extract MeSH local ID from an NT URI token '<http://id.nlm.nih.gov/mesh/D000001>'.

    Returns None for non-MeSH URIs (owl:, rdf:, rdfs:, blank nodes, xsd:, etc.).
    """
    if not (uri_token.startswith("<") and uri_token.endswith(">")):
        return None
    inner = uri_token[1:-1]
    if not inner.startswith(MESH_BASE):
        return None
    local = inner[len(MESH_BASE):]
    return local if local else None


def _mesh_id(local: str) -> str:
    """MeSH local ID → our entity ID.

    'D000001'           → 'mesh:d000001'
    'A01.111'           → 'mesh:a01.111'
    'M0040001'          → 'mesh:m0040001'
    'T000001'           → 'mesh:t000001'
    """
    return f"mesh:{local.lower()}"


def _literal_text(obj: str) -> str | None:
    """Extract plain text from an NT literal token.

    Handles:
      "Penicillins"@en                 → "Penicillins"
      "A01.111"@en                     → "A01.111"
      "true"^^<xsd:boolean>            → "true"
      "text with \\"quotes\\""@en       → 'text with "quotes"'
      \\uXXXX unicode escapes           → decoded
    Returns None if the token is not a quoted literal.
    """
    if not obj.startswith('"'):
        return None
    chars: list[str] = []
    i = 1
    while i < len(obj):
        c = obj[i]
        if c == "\\":
            if i + 1 >= len(obj):
                break
            nc = obj[i + 1]
            if nc == '"':
                chars.append('"')
            elif nc == 'n':
                chars.append(' ')       # normalise embedded newline → space
            elif nc == 't':
                chars.append(' ')       # normalise embedded tab → space
            elif nc == '\\':
                chars.append('\\')
            elif nc == 'u' and i + 5 < len(obj):
                hex4 = obj[i + 2: i + 6]
                try:
                    chars.append(chr(int(hex4, 16)))
                    i += 6
                    continue
                except ValueError:
                    chars.append(nc)
            elif nc == 'U' and i + 9 < len(obj):
                hex8 = obj[i + 2: i + 10]
                try:
                    chars.append(chr(int(hex8, 16)))
                    i += 10
                    continue
                except ValueError:
                    chars.append(nc)
            else:
                chars.append(nc)
            i += 2
        elif c == '"':
            break                       # end of quoted literal
        else:
            chars.append(c)
            i += 1
    text = "".join(chars).strip()
    return text if text else None


def _infer_type(local: str) -> str:
    """Fallback entity-type inference from MeSH local ID pattern.

    Used only for entities whose rdf:type triple was not in VOCAB_TYPE_MAP
    (e.g. owl:Thing, skos:Concept from owl/skos overlays).

    Pattern:
      contains '.' → TreeNumber  (e.g. A01.111, D02.355.291.933.125)
      starts with 'D' + digits  → Descriptor
      starts with 'C'           → Descriptor (supplemental record)
      starts with 'M'           → Concept
      starts with 'T'           → Term
      starts with 'Q'           → Qualifier
      else                      → Descriptor (default)
    """
    if '.' in local:
        return "TreeNumber"
    first = local[0].upper() if local else ''
    return {
        'D': "Descriptor",
        'C': "Descriptor",     # SupplementalDescriptor IDs start with C
        'M': "Concept",
        'T': "Term",
        'Q': "Qualifier",
    }.get(first, "Descriptor")


def _parse_nt_line(raw: str) -> tuple[str, str, str] | None:
    """Parse one N-Triple line → (subject, predicate, object) tokens.

    NLM MeSH RDF uses tab-separated NT lines ending with ' .' (space-dot).
    The ` .` sentinel is stripped before splitting; if the object contains
    escaped tab characters (rare) they survive inside the literal string.
    Returns None for blank, comment, or malformed lines.
    """
    line = raw.rstrip("\n")
    if not line or line.startswith("#"):
        return None
    if line.endswith(" ."):
        line = line[:-2]
    parts = line.split("\t")
    if len(parts) >= 3:
        subj = parts[0].strip()
        pred = parts[1].strip()
        obj  = "\t".join(parts[2:]).strip()
        return (subj, pred, obj) if subj and pred and obj else None
    # Fallback: some NT serialisers use spaces; split on first two spaces
    parts2 = line.split(" ", 2)
    if len(parts2) >= 3:
        return parts2[0].strip(), parts2[1].strip(), parts2[2].strip()
    return None


def _open_source():
    """Open the NT source file; prefer the uncompressed copy if present."""
    if os.path.exists(NT_FILE):
        return open(NT_FILE, encoding="utf-8", errors="replace")
    if os.path.exists(NT_GZ):
        return gzip.open(NT_GZ, "rt", encoding="utf-8", errors="replace")
    raise FileNotFoundError(
        f"MeSH NT source not found at {NT_FILE} or {NT_GZ}.\n"
        f"Download:\n"
        f"  mkdir -p {RAW}\n"
        f"  curl -L -o {NT_GZ} "
        f"https://nlmpubs.nlm.nih.gov/projects/mesh/rdf/mesh.nt.gz\n"
        f"  gunzip -k {NT_GZ}   # optional: uncompressed is ~4x faster to parse"
    )


# ──────────────────────────────────────────── build ───────────────────────────

def build() -> dict:
    """Parse MeSH RDF N-Triples and write the three phase-0 deliverables."""

    # ── PASS 1: single scan — collect labels, types, relation triples ────────
    labels:    dict[str, str] = {}               # local_id → label text
    ent_types: dict[str, str] = {}               # local_id → entity type string
    raw_rels:  list[tuple[str, str, str, str]] = []  # (subj_local, rel_id, rel_text, obj_local)
    pred_counts: dict[str, int] = {}
    total_lines = 0

    print(f"[mesh] scanning {NT_FILE if os.path.exists(NT_FILE) else NT_GZ} …",
          flush=True)

    with _open_source() as fh:
        for raw in fh:
            total_lines += 1
            if total_lines % 2_000_000 == 0:
                print(f"[mesh]   {total_lines:,} lines scanned …", flush=True)

            parsed = _parse_nt_line(raw)
            if not parsed:
                continue
            subj, pred, obj = parsed

            # ── labels (rdfs:label and vocab#prefLabel) ──────────────────────
            if pred == RDFS_LABEL_P or pred == PREF_LABEL_P:
                loc = _local(subj)
                if loc and loc not in labels:
                    text = _literal_text(obj)
                    if text:
                        labels[loc] = text
                continue

            # ── entity types (rdf:type with a known MeSH vocab URI) ──────────
            if pred == RDF_TYPE_P:
                etype = VOCAB_TYPE_MAP.get(obj)
                if etype:
                    loc = _local(subj)
                    if loc and loc not in ent_types:
                        ent_types[loc] = etype
                continue

            # ── target relation triples ──────────────────────────────────────
            rel = TARGET_PRED_MAP.get(pred)
            if rel:
                rel_id, rel_text = rel
                s_loc = _local(subj)
                o_loc = _local(obj)
                if s_loc and o_loc:
                    raw_rels.append((s_loc, rel_id, rel_text, o_loc))
                    pred_counts[rel_id] = pred_counts.get(rel_id, 0) + 1

    print(
        f"[mesh] scan done: {total_lines:,} lines | "
        f"{len(labels):,} labels | {len(ent_types):,} typed entities | "
        f"{len(raw_rels):,} raw relation triples",
        flush=True,
    )
    print(f"[mesh] per-relation raw counts: {pred_counts}", flush=True)

    # ── PASS 2: build KG rows ────────────────────────────────────────────────

    def get_text(local: str) -> str:
        """Entity label; falls back to local ID (never empty)."""
        return labels.get(local) or local

    def get_type(local: str) -> str:
        """Entity type from rdf:type scan or ID-pattern inference."""
        return ent_types.get(local) or _infer_type(local)

    ents = EntityTable()
    rows: list[dict] = []

    for s_loc, rel_id, rel_text, o_loc in raw_rels:
        h_id    = _mesh_id(s_loc)
        t_id    = _mesh_id(o_loc)
        h_text  = clean_text(get_text(s_loc))
        t_text  = clean_text(get_text(o_loc))
        h_type  = get_type(s_loc)
        t_type  = get_type(o_loc)
        prov    = f"mesh#{s_loc}"     # source entity's raw MeSH ID as provenance

        # Guard: clean_text can strip to "" for degenerate inputs; fall back to ID
        if not h_text:
            h_text = s_loc
        if not t_text:
            t_text = o_loc

        ents.put(h_id, h_text, h_type)
        ents.put(t_id, t_text, t_type)
        rows.append(dict(
            head_id=h_id,       relation_id=rel_id,    tail_id=t_id,
            head_text=h_text,   relation_text=rel_text, tail_text=t_text,
            head_type=h_type,   tail_type=t_type,
            source_domain=KG,   provenance=prov,
        ))

    print(f"[mesh] {len(rows):,} rows before dedup / self-loop removal / cap",
          flush=True)

    # ── finalize: dedup, cap, write parquet + TSVs ───────────────────────────
    return finalize(
        rows, ents, PROC, KG,
        cap=CAP,
        extra=dict(
            source_url="https://nlmpubs.nlm.nih.gov/projects/mesh/rdf/mesh.nt.gz",
            nt_retrieved="2026-07-22",
            total_nt_lines=total_lines,
            n_labels_collected=len(labels),
            n_types_collected=len(ent_types),
            n_raw_relation_triples=len(raw_rels),
            per_relation_raw_counts=pred_counts,
            cap_rule=(
                "Estimated ~1.9M triples across 9 relations (broaderDescriptor, "
                "seeAlso, pharmacologicalAction, preferredConcept, concept, "
                "treeNumber, parentTreeNumber, preferredTerm, term); "
                "all under the 2M cap without subsampling. "
                "If actual deduped count exceeds 2M, finalize() applies "
                "deterministic blake2b-hash subsampling (seed='mesh')."
            ),
            license_verified=(
                "US Government work (NLM/NIH). 17 U.S.C. §105 — not subject to copyright. "
                "NLM statement: 'MeSH is provided free to the public.' "
                "Registry: US-Gov-PD, redistribute=True."
            ),
        ),
        with_year=False,
    )


if __name__ == "__main__":
    build()
