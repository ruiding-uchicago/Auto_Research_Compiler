"""Phase 0 — cellosaurus harvest (cell-line identity, provenance and disease graph).

Source
------
Cellosaurus version 56.0 (25-June-2026), the expert-curated knowledge resource on cell
lines maintained by the CALIPHO group at the SIB Swiss Institute of Bioinformatics.
    https://www.cellosaurus.org/

Primary citation:
    Bairoch, A. "The Cellosaurus, a Cell-Line Knowledge Resource." J. Biomol. Tech. 29,
    25-38 (2018).  https://doi.org/10.7171/jbt.18-2902-002

Download (idempotent; file cached under data/raw/cellosaurus/):
    mkdir -p data/raw/cellosaurus
    curl -sSL --fail -o data/raw/cellosaurus/cellosaurus.txt \\
        https://ftp.expasy.org/databases/cellosaurus/cellosaurus.txt

File used: cellosaurus.txt  (117 MB flat file, 168,970 cell lines, version 56.0)

License (VERIFIED — quoted verbatim from the cellosaurus.txt file header, lines 15-22):
    "we have chosen to apply the Creative Commons Attribution 4.0 International
     (CC BY 4.0) license to Cellosaurus (https://creativecommons.org/licenses/by/4.0/).
     This means that you are free to copy and redistribute Cellosaurus in any medium
     or format. You can remix, transform, and build upon Cellosaurus for any purpose,
     even commercially. You must give appropriate credit, provide a link to the license,
     and indicate if changes were made."
Registry license: 'CC-BY-4.0'.  redistribute=True.

WHAT THE TRIPLES ENCODE
-----------------------
Seven relation types are emitted, covering identity, provenance, tissue of origin,
disease model, lineage, deposition and misidentification:

    cvcl:cvcl_0030  --from_organism-->       taxon:9606         [human]
    cvcl:cvcl_0030  --derived_from_tissue--> uberon:uberon_0000002  [uterus, cervix]
    cvcl:cvcl_0030  --models_disease-->      ncit:c27677        [endocervical adenocarcinoma]
    cvcl:cvcl_0058  --derived_from-->        cvcl:cvcl_0030     [HeLa S3 from HeLa]
    cvcl:cvcl_0030  --deposited_at-->        coll:atcc          [ATCC repository]
    cvcl:cvcl_????  --misidentified_as-->    cvcl:????          [cross-contamination]
    cvcl:cvcl_0030  --has_category-->        class:cancer_cell_line  [CA field]

from_organism bridges to the corpus-wide taxon:<ncbi_taxid> namespace.

Field-to-relation mapping:
    OX   NCBI_TaxID=9606; ! Homo sapiens  →  from_organism (taxon:<taxid>)
    CC   Derived from site: ...; Tissue; UBERON=UBERON_XXXXXXX  →  derived_from_tissue
    DI   NCIt; C12345; Disease name  →  models_disease (ncit:<code>)
    DI   ORDO; Orphanet_XXXXX; ...  →  models_disease (ordo:<id>)
    HI   CVCL_YYYY ! parent name    →  derived_from (cvcl:<parent>)
    DR   ATCC; CRL-2                →  deposited_at (coll:atcc)
    CC   Misidentified ... (Cellosaurus=CVCL_YYYY)  →  misidentified_as
    CA   Cancer cell line           →  has_category (class:<slug>)

Entity prefixes added (beyond the harvest conventions standard list):
    cvcl:   cell line (Cellosaurus CVCL accession, lowercased) — new prefix
    taxon:  NCBI Taxonomy organism (bridge, reused per corpus spec)
    uberon: UBERON anatomical structure — new prefix
    ncit:   NCI Thesaurus disease concept — new prefix
    ordo:   Orphanet disease concept — new prefix
    coll:   cell line collection / biobank — new prefix
    class:  category values (existing the harvest conventions prefix)

No continuous values exist in the identity layer, so NO BINNING is needed
(harvest conventions §3) and no measurement events are reified (§4).  This is not
trajectory data, so harvest conventions §5 does not apply.

Provenance: per-triple value is  cellosaurus#<CVCL_accession>  (the head entity's own
accession, unique enough for line-level sourcing since all facts come from a single
curated flat file).

Size: ~750 k triples expected, well under the 2M cap.

Retrieved: 2026-07-22.

Run
---
    python data_pipeline/harvest_cellosaurus.py
"""
from __future__ import annotations

import os
import re
import sys

import pandas as pd

# ---------------------------------------------------------------------------
# Allow running as a script from any cwd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kg_common import EntityTable, clean_text, finalize, slug

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "cellosaurus")
PROC = os.path.join(DATA_ROOT, "processed", "cellosaurus")
KG = "cellosaurus"

FLAT_FILE = os.path.join(RAW, "cellosaurus.txt")
EXPECTED_VERSION = "56"         # guard against silently harvesting a different release
TRIPLE_CAP = 2_000_000

# ---------------------------------------------------------------------------
# Compiled patterns for the flat file
OX_RE = re.compile(r"NCBI_TaxID=(\d+);\s*!\s*(.+)")
UBERON_RE = re.compile(
    r"Derived from site:\s*[^;]+;\s*([^;]+?);\s*UBERON=(UBERON_\d+)", re.IGNORECASE
)
HI_RE = re.compile(r"(CVCL_[A-Z0-9]+)\s*!\s*(.+)")
DI_RE = re.compile(r"^(NCIt|ORDO);\s*([^;]+);\s*(.+)$")
CVCL_MISID_RE = re.compile(r"Cellosaurus=(CVCL_[A-Z0-9]+)")

# ---------------------------------------------------------------------------
# Cell banks included in the deposited_at relation.
# Only REAL cell-line biobanks are included; databases, assay registries,
# proteomics repositories and generic public data archives are excluded.
CELL_BANKS: dict[str, str] = {
    "ATCC":   "American Type Culture Collection (ATCC)",
    "ECACC":  "European Collection of Authenticated Cell Cultures (ECACC)",
    "DSMZ":   "DSMZ German Collection of Microorganisms and Cell Cultures",
    "Coriell":"Coriell Institute for Medical Research",
    "RCB":    "RIKEN BioResource Research Center (RCB)",
    "JCRB":   "Japan Cancer Research Resources Bank (JCRB)",
    "DSHB":   "Developmental Studies Hybridoma Bank (DSHB)",
    "MMRRC":  "Mutant Mouse Resource and Research Centers (MMRRC)",
    "SKIP":   "Stem Cell Bank Institut Pasteur Korea (SKIP)",
    "hPSCreg":"Human Pluripotent Stem Cell Registry (hPSCreg)",
    "WiCell": "WiCell Research Institute",
    "ICLC":   "Interlab Cell Line Collection (ICLC)",
    "FCDI":   "Fujifilm Cellular Dynamics International (FCDI)",
    "KCLB":   "Korean Cell Line Bank (KCLB)",
    "BCRJ":   "Banco de Celulas do Rio de Janeiro (BCRJ)",
    "CCRID":  "China Center for Type Culture Collection (CCRID)",
    "BCRC":   "Bioresource Collection and Research Center (BCRC)",
    "AddexBio":"AddexBio Technologies",
}

# ---------------------------------------------------------------------------
# Helper: make a cvcl: node id from a CVCL accession string
def cvcl_id(acc: str) -> str:
    """'CVCL_0030' -> 'cvcl:cvcl_0030'"""
    return "cvcl:" + acc.strip().lower()


def _check_version(path: str) -> None:
    """Hard-fail if the file is not the documented release version."""
    with open(path, errors="replace") as fh:
        head = fh.read(4000)
    if f"Version: {EXPECTED_VERSION}" not in head:
        raise SystemExit(
            f"cellosaurus.txt does not declare 'Version: {EXPECTED_VERSION}'. "
            f"Upstream has moved on — re-verify before harvesting."
        )


# ---------------------------------------------------------------------------
def _iter_records(path: str):
    """Yield raw records as dicts of field -> list-of-values (raw strings).

    Only fields used by this harvest are collected; others are discarded.
    """
    fields = ("ID", "AC", "OX", "DI", "HI", "CC", "DR", "CA")
    rec: dict[str, list[str]] = {f: [] for f in fields}
    started = False

    with open(path, errors="replace") as fh:
        for raw in fh:
            line = raw.rstrip("\n")
            code = line[:2]
            body = line[5:]          # everything after the 5-char "XX   " prefix

            if line.startswith("//"):
                if started and rec.get("AC"):
                    yield rec
                rec = {f: [] for f in fields}
                started = False
                continue

            if code in fields:
                rec.setdefault(code, []).append(body)
                started = True


# ---------------------------------------------------------------------------
def build() -> dict:
    _check_version(FLAT_FILE)
    print(f"[cellosaurus] parsing {FLAT_FILE} …", flush=True)

    # ---- pass 1: build entity table for ALL cell lines --------------------
    # We need ALL cvcl: entities registered BEFORE emitting triples so that
    # references in HI / misidentified_as lines always resolve.
    ents = EntityTable()
    cvcl_name: dict[str, str] = {}   # CVCL_XXXX -> human-readable name
    cvcl_category: dict[str, str] = {}  # CVCL_XXXX -> CA category string

    print("[cellosaurus] pass 1: entity table …", flush=True)
    n_records = 0
    for rec in _iter_records(FLAT_FILE):
        ac_lines = rec.get("AC", [])
        if not ac_lines:
            continue
        acc = ac_lines[0].split(";")[0].strip()  # primary accession: CVCL_XXXX
        if not acc.startswith("CVCL_"):
            continue
        # Use first ID line as the human-readable name
        names = rec.get("ID", [])
        name = clean_text(names[0]) if names else acc
        cat = clean_text(rec.get("CA", [""])[0]).strip()
        cvcl_name[acc] = name
        cvcl_category[acc] = cat
        nid = cvcl_id(acc)
        ents.put(nid, name, "CellLine")
        n_records += 1

    print(f"[cellosaurus]   {n_records:,} cell lines registered", flush=True)

    # ---- pass 2: emit triples -------------------------------------------
    print("[cellosaurus] pass 2: emitting triples …", flush=True)
    rows: list[dict] = []

    # Counters for diagnostics
    n_organism = n_tissue = n_disease = n_derived = n_deposited = 0
    n_misid = n_category = 0
    n_misid_no_target = 0      # CC lines with CVCL ref where target not in entity table

    def emit(h: str, r: str, t: str, ht: str, rt: str, tt: str,
             hty: str, tty: str, prov: str) -> None:
        """Register both endpoints (so entities.tsv is always complete) and record row."""
        ents.put(h, ht, hty)
        ents.put(t, tt, tty)
        rows.append(dict(
            head_id=h, relation_id=r, tail_id=t,
            head_text=ht, relation_text=rt, tail_text=tt,
            head_type=hty, tail_type=tty,
            source_domain=KG, provenance=prov,
        ))

    for rec in _iter_records(FLAT_FILE):
        ac_lines = rec.get("AC", [])
        if not ac_lines:
            continue
        acc = ac_lines[0].split(";")[0].strip()
        if not acc.startswith("CVCL_") or acc not in cvcl_name:
            continue

        nid = cvcl_id(acc)
        name = cvcl_name[acc]
        prov = f"cellosaurus#{acc}"

        # ---- from_organism (OX lines) -----------------------------------
        for ox in rec.get("OX", []):
            m = OX_RE.search(ox)
            if not m:
                continue
            taxid, taxname = m.group(1), clean_text(m.group(2))
            tid = f"taxon:{taxid}"
            emit(nid, "from_organism", tid,
                 name, "from organism", taxname,
                 "CellLine", "Taxon", prov)
            n_organism += 1

        # ---- derived_from_tissue (CC "Derived from site" lines) ---------
        # A cell line may have at most one Derived from site CC line;
        # we emit one triple per UBERON reference.
        seen_uberon: set[str] = set()
        for cc in rec.get("CC", []):
            if "Derived from site" not in cc:
                continue
            m = UBERON_RE.search(cc)
            if not m:
                continue
            tissue_name = clean_text(m.group(1))
            uberon_raw = m.group(2)            # e.g. "UBERON_0000178"
            uid = "uberon:" + uberon_raw.lower()
            if uid in seen_uberon:
                continue
            seen_uberon.add(uid)
            emit(nid, "derived_from_tissue", uid,
                 name, "derived from tissue", tissue_name,
                 "CellLine", "Tissue", prov)
            n_tissue += 1

        # ---- models_disease (DI lines) ----------------------------------
        for di in rec.get("DI", []):
            m = DI_RE.match(di.strip())
            if not m:
                continue
            prefix, did_raw, dname = m.group(1), m.group(2).strip(), clean_text(m.group(3))
            if prefix == "NCIt":
                did = "ncit:" + did_raw.lower()
            elif prefix == "ORDO":
                did = "ordo:" + did_raw.lower().replace(" ", "_")
            else:
                continue
            emit(nid, "models_disease", did,
                 name, "models disease", dname,
                 "CellLine", "Disease", prov)
            n_disease += 1

        # ---- derived_from (HI hierarchy lines) --------------------------
        for hi in rec.get("HI", []):
            m = HI_RE.search(hi)
            if not m:
                continue
            parent_acc = m.group(1).strip()      # e.g. "CVCL_0030"
            parent_name = clean_text(m.group(2))
            if parent_acc not in cvcl_name:
                # Use name from HI line if not in entity table
                parent_name = parent_name or parent_acc
            else:
                parent_name = cvcl_name[parent_acc]
            pid = cvcl_id(parent_acc)
            ents.put(pid, parent_name, "CellLine")
            if pid == nid:
                continue                         # skip self-loop
            emit(nid, "derived_from", pid,
                 name, "derived from", parent_name,
                 "CellLine", "CellLine", prov)
            n_derived += 1

        # ---- deposited_at (DR lines for known cell banks) ---------------
        seen_banks: set[str] = set()
        for dr in rec.get("DR", []):
            parts = dr.split("; ", 1)
            if len(parts) < 1:
                continue
            bank = parts[0].strip()
            if bank not in CELL_BANKS or bank in seen_banks:
                continue
            seen_banks.add(bank)
            bank_name = CELL_BANKS[bank]
            cid = "coll:" + slug(bank.lower())
            ents.put(cid, bank_name, "Collection")
            emit(nid, "deposited_at", cid,
                 name, "deposited at", bank_name,
                 "CellLine", "Collection", prov)
            n_deposited += 1

        # ---- misidentified_as (CC lines mentioning another CVCL in
        #      a misidentification / contamination context) ---------------
        for cc in rec.get("CC", []):
            cc_lower = cc.lower()
            is_problematic = (
                "misidentified" in cc_lower
                or "misidentified/contaminated" in cc_lower
                or ("contaminated" in cc_lower and "cellosaurus" in cc_lower)
            )
            if not is_problematic:
                continue
            for ref_acc in CVCL_MISID_RE.findall(cc):
                if ref_acc == acc:
                    continue          # skip self-reference
                rid = cvcl_id(ref_acc)
                ref_name = cvcl_name.get(ref_acc, ref_acc)
                ents.put(rid, ref_name, "CellLine")
                emit(nid, "misidentified_as", rid,
                     name, "misidentified as", ref_name,
                     "CellLine", "CellLine", prov)
                n_misid += 1

        # ---- has_category (CA line) -------------------------------------
        cat = cvcl_category.get(acc, "").strip()
        if cat:
            cat_id = "class:" + slug(cat.lower())
            cat_text = cat
            ents.put(cat_id, cat_text, "Class")
            emit(nid, "has_category", cat_id,
                 name, "has category", cat_text,
                 "CellLine", "Class", prov)
            n_category += 1

    # ---- diagnostics -----------------------------------------------------
    print(f"[cellosaurus] triples before dedup/cap:")
    print(f"  from_organism       {n_organism:>8,}")
    print(f"  derived_from_tissue {n_tissue:>8,}")
    print(f"  models_disease      {n_disease:>8,}")
    print(f"  derived_from        {n_derived:>8,}")
    print(f"  deposited_at        {n_deposited:>8,}")
    print(f"  misidentified_as    {n_misid:>8,}")
    print(f"  has_category        {n_category:>8,}")
    total_raw = (n_organism + n_tissue + n_disease + n_derived +
                 n_deposited + n_misid + n_category)
    print(f"  TOTAL               {total_raw:>8,}")
    if total_raw > TRIPLE_CAP:
        print(f"[cellosaurus] WARNING: raw triple count {total_raw:,} exceeds cap "
              f"{TRIPLE_CAP:,}; deterministic subsample will be applied by finalize()")

    # ---- finalize: dedup, cap, write outputs ----------------------------
    return finalize(rows, ents, PROC, KG, cap=TRIPLE_CAP, extra=dict(
        n_records=n_records,
        n_organism_triples_raw=n_organism,
        n_tissue_triples_raw=n_tissue,
        n_disease_triples_raw=n_disease,
        n_derived_triples_raw=n_derived,
        n_deposited_triples_raw=n_deposited,
        n_misidentified_triples_raw=n_misid,
        n_category_triples_raw=n_category,
        cellosaurus_version=EXPECTED_VERSION,
        source_url="https://ftp.expasy.org/databases/cellosaurus/cellosaurus.txt",
    ))


if __name__ == "__main__":
    build()
