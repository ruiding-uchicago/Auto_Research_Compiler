"""Phase 0 — globi harvest (GLOBAL BIOTIC INTERACTIONS: who eats, hosts, pollinates whom).

Source
------
Global Biotic Interactions (GloBI), the daily-rebuilt aggregation of species-interaction
records, snapshot retrieved 2026-07-18:

    https://depot.globalbioticinteractions.org/snapshot/target/data/tsv/interactions.tsv.gz
        25,590,274 interaction records, 92 columns
    https://depot.globalbioticinteractions.org/snapshot/target/data/tsv/datasets.tsv.gz
        451 contributing upstream dataset namespaces

Primary citation: Poelen, J.H., Simons, J.D. & Mungall, C.J. "Global Biotic Interactions:
An open infrastructure to share and analyze species-interaction datasets."
Ecological Informatics 24, 148-159 (2014).  https://doi.org/10.1016/j.ecoinf.2014.08.005

LICENSE -- THE AGGREGATE'S LICENSE IS NOT THE UPSTREAM DATASETS' LICENSE
========================================================================
GloBI's own statement (https://github.com/globalbioticinteractions/globalbioticinteractions,
README "Licenses", read 2026-07-18, quoted verbatim):

    "Unless otherwise noted, source code is released under GLPv3 and data is available
     under Creative Commons Attribution 4.0 International License. We are trying to do
     the best we can to ensure that the references to the original data sources are
     preserved and attributed."

That CC-BY-4.0 covers GloBI's *aggregation*.  It CANNOT relicense a contributed dataset
that is CC-BY-NC or CC-BY-ND, and `datasets.tsv.gz` ships exactly ONE column
(`namespace`) -- there is no license column to filter on.  Redistributing the whole dump
as CC-BY would therefore be an unverified claim about 451 third parties.

So we screen every upstream dataset independently
(`data_pipeline/globi_license_screen.py`, output
`data/raw/globi/namespace_licenses.tsv`) and keep ONLY rows whose `sourceNamespace`
resolves to a positively-verified permitted license (CC0 / CC-BY / public domain / MIT /
Apache-2.0).  Anything unresolved is EXCLUDED -- fail closed, per harvest conventions §6 and the
"when in doubt, don't take it" rule.  The screen's verdict per namespace, and the
evidence URL it came from, are in that TSV; the exclusion tally is in the build stats and
the report.  This is by far the largest single act of data reduction in this harvest and
it is a LICENSING decision, not a size decision.

Download
--------
    B=https://depot.globalbioticinteractions.org/snapshot/target/data/tsv
    curl -L -o data/raw/globi/datasets.tsv.gz     $B/datasets.tsv.gz
    curl -L -o data/raw/globi/interactions.tsv.gz $B/interactions.tsv.gz   # 2.6 GB
    python data_pipeline/globi_license_screen.py

DEDUPLICATION (harvest conventions §5 analogue)
-----------------------------------------
GloBI rows are OBSERVATIONS, not facts: the same (taxon A, eats, taxon B) assertion
recurs across thousands of specimen records.  We emit ONE triple per distinct
(source taxon, interaction type, target taxon), carry the number of supporting
observations and the first supporting record in `provenance`, and take `year` from the
EARLIEST supporting observation date (never fabricated -- omitted when no record carries
a parseable date).

WHAT THE TRIPLES ENCODE
-----------------------
    spec:varroa_destructor --has_host-->        spec:apis_mellifera
    spec:apis_mellifera    --pollinates-->      spec:malus_domestica
    spec:apis_mellifera    --has_parent_taxon-->spec:apis
    spec:apis_mellifera    --has_taxon_rank momentum--> class:rank_species
The interaction vocabulary is GloBI's own RO-aligned set (48 types in this snapshot,
47 with an `http://purl.obolibrary.org/obo/RO_*` id plus `hasDispersalVector`, which
GloBI marks `no:match`); we snake_case the names and keep the RO id in `provenance` so
the ontology grounding survives.

No continuous quantities exist in the interaction layer, so NO binning was required and
no measurement events were reified (harvest conventions §3, §4).

Run
---
    python data_pipeline/harvest_globi.py
"""
from __future__ import annotations

import csv
import gzip
import os
import re
import sys

from kg_common import EntityTable, clean_text, finalize, slug

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "globi")
PROC = os.path.join(DATA_ROOT, "processed", "globi")
KG = "globi"

GLOBI_DOI = "10.1016/j.ecoinf.2014.08.005"

INTERACTIONS = os.path.join(RAW, "interactions.tsv.gz")
LICENSES = os.path.join(RAW, "namespace_licenses.tsv")

# ranks we lift out of the taxon path, coarse -> fine, to build has_parent_taxon chains
RANK_ORDER = ["kingdom", "phylum", "class", "order", "family", "genus", "species"]

csv.field_size_limit(sys.maxsize)


def permitted_namespaces() -> dict[str, str]:
    """namespace -> verified license string, for namespaces that passed the screen."""
    out = {}
    with open(LICENSES) as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["verdict"].startswith("permitted"):
                out[r["namespace"]] = r["evidence"].split("|")[-1]
    return out


def rel_name(interaction: str) -> tuple[str, str]:
    """'hasHost' -> ('has_host', 'has host');  'preysOn' -> ('preys_on', 'preys on')."""
    s = re.sub(r"(?<!^)(?=[A-Z])", "_", interaction.strip()).lower()
    s = re.sub(r"[^a-z0-9_]", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return s, s.replace("_", " ")


def _year(event_date: str) -> str:
    m = re.match(r"\s*(\d{4})", event_date or "")
    if m and 1600 <= int(m.group(1)) <= 2100:
        return m.group(1)
    return ""


def build() -> dict:
    allowed = permitted_namespaces()
    print(f"[license] {len(allowed)} of 451 upstream datasets passed the license screen")

    ents = EntityTable()
    # (h, r, t) -> [head_text, rel_text, tail_text, prov, year, doi, n_obs]
    facts: dict[tuple[str, str, str], list] = {}
    taxon_id: dict[str, str] = {}          # taxon name -> spec: id (injectivity guard)
    taxon_rank: dict[str, str] = {}        # taxon name -> rank
    parent_edges: dict[tuple[str, str], str] = {}   # (child, parent) -> provenance

    n_rows = n_kept = n_skipped_ns = 0
    ns_kept: dict[str, int] = {}

    def taxon(name: str) -> str | None:
        n = clean_text(name)
        if not n or n.lower() in ("no name", "no:match", "nan"):
            return None
        tid = "spec:" + slug(n)
        taxon_id[n] = tid
        ents.put(tid, n, "Taxon")
        return tid

    with gzip.open(INTERACTIONS, "rt", errors="replace", newline="") as fh:
        rd = csv.reader(fh, delimiter="\t", quoting=csv.QUOTE_NONE)
        header = next(rd)
        ix = {c: i for i, c in enumerate(header)}
        need = ["sourceTaxonName", "sourceTaxonRank", "sourceTaxonPathNames",
                "sourceTaxonPathRankNames", "interactionTypeName", "interactionTypeId",
                "targetTaxonName", "targetTaxonRank", "targetTaxonPathNames",
                "targetTaxonPathRankNames", "eventDate", "referenceDoi",
                "sourceNamespace"]
        missing = [c for c in need if c not in ix]
        assert not missing, f"interactions.tsv is missing columns {missing}"

        for row in rd:
            n_rows += 1
            if n_rows % 2_000_000 == 0:
                print(f"  ... {n_rows:,} rows scanned, {n_kept:,} kept, "
                      f"{len(facts):,} distinct interactions")
            if len(row) <= ix["sourceNamespace"]:
                continue
            ns = row[ix["sourceNamespace"]]
            if ns not in allowed:
                n_skipped_ns += 1
                continue
            n_kept += 1
            ns_kept[ns] = ns_kept.get(ns, 0) + 1

            itype = clean_text(row[ix["interactionTypeName"]])
            h = taxon(row[ix["sourceTaxonName"]])
            t = taxon(row[ix["targetTaxonName"]])
            if not (itype and h and t) or h == t:
                continue
            rid, rtxt = rel_name(itype)
            if not rid:
                continue

            for side, name_col, rank_col, path_col, prank_col in (
                    ("s", "sourceTaxonName", "sourceTaxonRank",
                     "sourceTaxonPathNames", "sourceTaxonPathRankNames"),
                    ("t", "targetTaxonName", "targetTaxonRank",
                     "targetTaxonPathNames", "targetTaxonPathRankNames")):
                nm = clean_text(row[ix[name_col]])
                rk = clean_text(row[ix[rank_col]]).lower()
                if nm and rk and nm not in taxon_rank:
                    taxon_rank[nm] = rk
                # lineage: PathNames and PathRankNames are parallel '|' lists
                names = [clean_text(x) for x in row[ix[path_col]].split("|")]
                ranks = [clean_text(x).lower() for x in row[ix[prank_col]].split("|")]
                if len(names) != len(ranks):
                    continue
                lin = [(rk_, nm_) for rk_, nm_ in zip(ranks, names)
                       if rk_ in RANK_ORDER and nm_]
                lin.sort(key=lambda p: RANK_ORDER.index(p[0]))
                for i in range(len(lin) - 1, 0, -1):
                    child, parent = lin[i][1], lin[i - 1][1]
                    if child != parent:
                        parent_edges.setdefault((child, parent), f"globi#lineage:{ns}")

            key = (h, rid, t)
            yr = _year(row[ix["eventDate"]])
            doi = clean_text(row[ix["referenceDoi"]])
            rec = facts.get(key)
            if rec is None:
                facts[key] = [clean_text(row[ix["sourceTaxonName"]]), rtxt,
                              clean_text(row[ix["targetTaxonName"]]),
                              f"globi#{ns}:{clean_text(row[ix['interactionTypeId']])}",
                              yr, doi, 1]
            else:
                rec[6] += 1
                if yr and (not rec[4] or yr < rec[4]):
                    rec[4] = yr                     # earliest supporting observation
                if doi and not rec[5]:
                    rec[5] = doi

    print(f"[build] scanned {n_rows:,} rows; {n_kept:,} from permitted namespaces "
          f"({n_kept / max(n_rows, 1):.1%}); {n_skipped_ns:,} excluded by license screen")

    # Taxon ids are slugged from FREE TEXT, so spelling variants merging is CORRECT,
    # not a loss -- GloBI carries "Citrus aurantium"/"Citrus x aurantium",
    # "wild bees"/"wild_bees", "Beetle"/"beetle", "? aster"/"aster" as variants of one
    # label.  assert_text_ids_injective therefore permits merges that are case /
    # whitespace / punctuation only, and still fails on any merge of genuinely
    # different names.  (It also shows the vocabulary is not purely Linnaean: GloBI
    # admits informal participants like "Sand" and "Fly", which we keep as-is rather
    # than silently dropping -- they are real records, just coarse ones.)
    n_spelling_merges = ents.assert_text_ids_injective(
        taxon_id, "GloBI taxon name -> spec: id")

    rows: list[dict] = []

    def emit(h, r, t, ht, rt, tt, hty, tty, prov, year="", doi=""):
        # register BOTH endpoints here rather than at the call sites: an earlier
        # revision put the taxon nodes but not the class:rank_* tails, and finalize()
        # caught it as "entity in triples missing from entities.tsv".  Doing the put
        # inside emit makes that class of omission impossible.
        ents.put(h, ht, hty)
        ents.put(t, tt, tty)
        rows.append(dict(head_id=h, relation_id=r, tail_id=t, head_text=ht,
                         relation_text=rt, tail_text=tt, head_type=hty,
                         tail_type=tty, source_domain=KG, provenance=prov,
                         year=year, doi=doi))

    for (h, r, t), (ht, rt, tt, prov, yr, doi, n_obs) in facts.items():
        emit(h, r, t, ht, rt, tt, "Taxon", "Taxon", f"{prov}:{n_obs}obs", yr, doi)

    n_parent = 0
    for (child, parent), prov in parent_edges.items():
        cid, pid = "spec:" + slug(child), "spec:" + slug(parent)
        if cid == pid:
            continue
        ents.put(cid, child, "Taxon")
        ents.put(pid, parent, "Taxon")
        emit(cid, "has_parent_taxon", pid, child, "has parent taxon", parent,
             "Taxon", "Taxon", prov)
        n_parent += 1

    n_rank = 0
    for name, rk in taxon_rank.items():
        if rk not in RANK_ORDER:
            continue
        tid = "spec:" + slug(name)
        ents.put(tid, name, "Taxon")
        emit(tid, "has_taxon_rank", f"class:rank_{slug(rk)}", name, "has taxon rank",
             rk, "Taxon", "Class", f"globi#rank:{slug(name)}")
        n_rank += 1

    return finalize(rows, ents, PROC, KG, with_year=True, extra=dict(
        n_source_rows=n_rows, n_rows_from_permitted=n_kept,
        n_rows_excluded_by_license=n_skipped_ns,
        n_permitted_namespaces=len(allowed), n_namespaces_with_data=len(ns_kept),
        n_distinct_interactions=len(facts), n_parent_edges=n_parent,
        n_rank_edges=n_rank, n_taxa=len(taxon_id),
        n_name_spelling_merges=n_spelling_merges))


if __name__ == "__main__":
    build()
