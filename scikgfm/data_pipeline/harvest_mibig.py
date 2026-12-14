"""Phase 0 -- mibig harvest (Minimum Information about a Biosynthetic Gene cluster).

Source
------
MIBiG 4.0, the community-curated repository of experimentally characterised
biosynthetic gene clusters (Wageningen / secondarymetabolites.org):

    https://mibig.secondarymetabolites.org/download
    -> https://dl.secondarymetabolites.org/mibig/mibig_json_4.0.tar.gz
       mibig_json_4.0/BGC*.json   3,013 curated BGC metadata records (one JSON per BGC)

Primary citation: Zdouc, M.M. et al. "MIBiG 4.0: advancing biosynthetic gene cluster
curation through global collaboration." Nucleic Acids Res 53, D678-D690 (2025).
https://doi.org/10.1093/nar/gkae1115   (PMC11701617)

License (verified live 2026-07-22)
----------------------------------
The MIBiG data is distributed under the Creative Commons Attribution 4.0 (CC-BY-4.0)
license. Quoted from the MIBiG 4.0 / 3.0 publications (Nucleic Acids Research, Oxford
University Press, open access): "This is an Open Access article distributed under the
terms of the Creative Commons Attribution License
(https://creativecommons.org/licenses/by/4.0/), which permits unrestricted reuse,
distribution, and reproduction in any medium, provided the original work is properly
cited." The MIBiG site further states there is "no access restriction for academic or
commercial use of the repository and its data"; the code/schema on github.com/mibig-secmet
is under an OSI-approved open-source license. CC-BY-4.0 -> redistribution of derived data
permitted (harvest conventions section 6).

Download (reproducible)
-----------------------
    curl -L -o data/raw/mibig/mibig_json_4.0.tar.gz \
        https://dl.secondarymetabolites.org/mibig/mibig_json_4.0.tar.gz
    tar xzf data/raw/mibig/mibig_json_4.0.tar.gz -C data/raw/mibig/

WHAT THE TRIPLES ENCODE  (categorical; no continuous values -> no bins, no reification)
---------------------------------------------------------------------------------------
    bgc:BGC0000001 --produces_compound-->      compound:abyssomicin-c
    bgc:BGC0000001 --in_organism-->            taxon:263358          (NCBI taxid; BRIDGE)
    bgc:BGC0000001 --has_biosynthetic_class--> class:bgcclass/pks
    bgc:BGC0000001 --encodes_gene-->           gene:bgc0000001__aek75497.1

ID SCHEME -- and why genes are namespaced PER BGC (false-merge guard, the harvest conventions lesson)
------------------------------------------------------------------------------------------
    bgc:<accession>              MIBiG accession, e.g. bgc:BGC0000001 (unique by construction)
    compound:<name-slug>         compound name slugged; GLOBAL, so the 610 compounds made by
                                 more than one BGC correctly share a node (legitimate bridge)
    taxon:<ncbiTaxId>            NCBI Taxonomy node, e.g. taxon:263358 -- REUSES the corpus-wide
                                 `taxon:` bridge namespace (string/go/otol/pdb/... ), text = the
                                 source organism name
    class:bgcclass/<slug>        biosynthetic class value (only 6 exist: PKS, NRPS, ribosomal,
                                 other, terpene, saccharide)
    gene:<bgc>__<id-slug>        gene id NAMESPACED by its BGC.  MIBiG gene ids include automated
                                 contig-ORF placeholders (e.g. `ctg1_orf5` recurs in 13 different
                                 BGCs) that are NOT the same protein across clusters; MIBiG asserts
                                 no cross-BGC gene identity.  Slugging the bare id to a global node
                                 would fuse unrelated genes into a false hub -- exactly the silent
                                 id-merge failure the harvest conventions warns about -- so every gene node is
                                 scoped to its cluster.

ORTHOGONALITY to lotus / coconut
--------------------------------
lotus and coconut are natural-product *structure* databases keyed by molecule (SMILES /
InChIKey / scaffold / chemical class).  MIBiG is keyed by the *biosynthetic gene cluster*
(the genomic machinery) -- its edges are cluster->{compound name, source organism, enzyme
class, gene}.  The only shared vocabulary is (a) compound *names* (not structures) and (b)
the `taxon:` NCBI bridge.  No structure, scaffold, formula, element or descriptor is emitted.

BINNING / REIFICATION / TRAJECTORIES
------------------------------------
None.  Every value here is categorical (a compound name, a taxon, a class label, a gene id),
so there are no continuous values to bin (harvest conventions section 3) and no condition-dependent
measurements to reify (section 4).  MIBiG carries no trajectory data (section 5).

Run
---
    python data_pipeline/harvest_mibig.py
"""
from __future__ import annotations

import glob
import json
import os

from kg_common import EntityTable, clean_text, finalize, slug

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "mibig", "mibig_json_4.0")
PROC = os.path.join(DATA_ROOT, "processed", "mibig")
KG = "mibig"

MIBIG_DOI = "10.1093/nar/gkae1115"


def build() -> dict:
    ents = EntityTable()
    rows: list[dict] = []
    seen: set[tuple[str, str, str]] = set()

    def add(h, r, t, ht, rt, tt, hty, tty, prov):
        if h == t:
            return
        k = (h, r, t)
        if k in seen:
            return
        seen.add(k)
        ents.put(h, ht, hty)
        ents.put(t, tt, tty)
        rows.append(dict(head_id=h, relation_id=r, tail_id=t, head_text=ht,
                         relation_text=rt, tail_text=tt, head_type=hty,
                         tail_type=tty, source_domain=KG, provenance=prov, doi=""))

    files = sorted(glob.glob(os.path.join(RAW, "BGC*.json")))
    if not files:
        raise SystemExit(f"no MIBiG JSON files under {RAW} -- run the curl/tar download first")

    counts = {k: 0 for k in ("compound", "taxon", "class", "gene")}
    n_bgc = 0

    for path in files:
        with open(path) as fh:
            d = json.load(fh)
        acc = d.get("accession")
        if not acc:
            continue
        n_bgc += 1
        bid = "bgc:" + acc                      # e.g. bgc:BGC0000001
        btxt = acc
        prov = f"mibig#{acc}"

        # --- produced compounds (name only; structures deliberately not emitted) ---
        for c in (d.get("compounds") or []):
            name = clean_text(c.get("name"))
            if not name:
                continue
            add(bid, "produces_compound", "compound:" + slug(name), btxt,
                "produces compound", name, "BiosyntheticGeneCluster", "Compound", prov)
            counts["compound"] += 1

        # --- source organism -> NCBI taxon bridge ---
        tax = d.get("taxonomy") or {}
        tid = tax.get("ncbiTaxId")
        if isinstance(tid, int) and tid > 0:
            tname = clean_text(tax.get("name")) or f"taxon {tid}"
            add(bid, "in_organism", f"taxon:{tid}", btxt, "in organism",
                tname, "BiosyntheticGeneCluster", "Taxon", prov)
            counts["taxon"] += 1

        # --- biosynthetic class(es) ---
        for bc in ((d.get("biosynthesis") or {}).get("classes") or []):
            cls = clean_text(bc.get("class"))
            if not cls:
                continue
            add(bid, "has_biosynthetic_class", "class:bgcclass/" + slug(cls), btxt,
                "has biosynthetic class", cls, "BiosyntheticGeneCluster", "Class", prov)
            counts["class"] += 1

        # --- encoded genes (namespaced per BGC; see module docstring) ---
        g = d.get("genes") or {}
        gene_entries = (g.get("annotations") or []) + (g.get("to_add") or [])
        for ge in gene_entries:
            gid = ge.get("id")
            if not gid:
                continue
            gid = str(gid).strip()
            if not gid:
                continue
            # human-readable label prefers the gene name, then product, then the id
            gtxt = clean_text(ge.get("name")) or clean_text(ge.get("product")) or gid
            node = f"gene:{acc.lower()}__{slug(gid)}"
            add(bid, "encodes_gene", node, btxt, "encodes gene", gtxt,
                "BiosyntheticGeneCluster", "Gene", prov)
            counts["gene"] += 1

    print(f"[build] parsed {n_bgc:,} BGC records")
    return finalize(rows, ents, PROC, KG, extra=dict(n_bgc=n_bgc, **counts))


if __name__ == "__main__":
    build()
