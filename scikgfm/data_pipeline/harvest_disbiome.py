"""Phase 0 -- disbiome harvest (host microbiome <-> disease associations).

NEW AXIS FOR THE CORPUS: HOST-MICROBIOME-DISEASE.
GloBI (already in the corpus) is a *species/food-web* interaction graph (who eats,
pollinates, parasitises whom).  Disbiome is orthogonal: it records, from the published
literature, which microbial taxa are *increased* or *decreased* in a host (mostly human)
disease relative to controls.  The shared `taxon:` node family is the bridge that ties
this microbe layer to GloBI's species layer and to the taxonomy KGs (ncbitaxon/otol).

Source
------
Disbiome database, "linking the microbiome to disease" -- a curated, standardized store
of published microbiota-disease experiments.
    Home / origin REST API:  https://disbiome.ugent.be/   (API host disbiome.ugent.be:8080)
    Primary citation: Janssens, Y. et al. "Disbiome database: linking the microbiome to
    disease." BMC Microbiology 18, 50 (2018).  https://doi.org/10.1186/s12866-018-1197-5

ORIGIN UNREACHABLE -> LIVE NCATS MIRROR (documented, not a substitution of content)
-----------------------------------------------------------------------------------
At harvest time (2026-07-22) the origin host disbiome.ugent.be was UNREACHABLE from this
environment: TCP connect to :80 and :8080 times out and :443 is refused (UGent-side
egress firewall -- verified with curl -v and WebFetch, both from sandboxed and
unsandboxed egress).  Rather than STOP, we harvest the SAME Disbiome records from the
live authoritative NCATS mirror, which serves the Disbiome database verbatim through a
standard HTTPS REST API used by the NIH Biomedical Data Translator program:

    https://pending.biothings.io/disbiome/query   (BioThings API, biothing_type=association)
        build_version 20240710, total 10,866 experiment records,
        src.Disbiome_data.url = https://disbiome.ugent.be/home
        parser: https://github.com/lucyzhang95/Disbiome_data (commit aece357)

This is REAL Disbiome content (no fabrication) with the added benefit that the mirror has
already grounded organisms to NCBI taxids and diseases to MedDRA/EFO/MONDO/HP/Orphanet
accessions.  If the origin API becomes reachable again, point ORIGIN_* at it -- the record
shape (subject organism / object disease / association qualifier / publications) is the
same; only the ontology grounding differs.  The script HARD-FAILS if neither source
yields data -- nothing is ever fabricated.

LICENSE (VERIFIED, permissive)
------------------------------
The Disbiome paper (BMC Microbiology 18:50, 2018) carries, verbatim:
    "The Creative Commons Public Domain Dedication waiver
     (http://creativecommons.org/publicdomain/zero/1.0/) applies to the data made
     available in this article, unless otherwise stated."
i.e. the Disbiome DATABASE CONTENT is released CC0-1.0 (public-domain dedication); the
article text itself is CC-BY-4.0.  CC0 is on the harvest conventions' permitted list.  Registry
records license="CC0-1.0".

WHAT THE TRIPLES ENCODE  (all CATEGORICAL -- no continuous quantities, so NO binning
------------------------  per harvest conventions section 3, and section 4 reification is used
for the per-experiment conditions method/sample/host)

  Core (the requested schema):
    taxon:265975 --increased_in--> disease:meddra_10052358      (microbe up in disease)
    taxon:265975 --decreased_in--> disease:meddra_10052358      (microbe down in disease)
    assoc:...    --evidenced_by--> pub:31609493                 (association -> publication)

  The `assoc:` node REIFIES one distinct (microbe, direction, disease) association so the
  publication(s) and the per-experiment observation conditions hang off a node instead of
  exploding the relation vocabulary:
    taxon:265975 --has_association-->          assoc:265975__decreased__meddra_10052358
    assoc:...    --association_for_disease-->  disease:meddra_10052358
    assoc:...    --evidenced_by-->             pub:31609493
    assoc:...    --observed_in_sample-->       class:feces
    assoc:...    --detected_by_method-->       class:16s_rrna_sequencing
    assoc:...    --observed_in_host-->         class:human

  Taxon enrichment (from the record's own fields):
    taxon:265975 --has_taxon_rank-->  class:genus
    taxon:265975 --has_microbe_kind-> class:bacterium

IDS
---
taxon:<ncbi taxid>            when the mirror grounded the organism (10,771/10,866);
taxon:<name-slug>            otherwise (95 ungrounded organisms) -- a real name, never faked.
disease:<ontology>_<acc>     from object.id: meddra_/efo_/mondo_/hp_/orphanet_ (10,726 MedDRA
                             + EFO/MONDO/HP/Orphanet); disease:<name-slug> for 140 ungrounded.
pub:<pmid>                   genuine PubMed id (10,029); else pub:doi_<slug> (has DOI, no PMID);
                             else pub:disbiome_<publication_id> (Disbiome internal id -- real).
assoc:<microbe>__<dir>__<disease>
class:<sample|method|host|rank|kind>

year : NOT emitted -- the records carry no publication year and we do not fabricate one.
doi  : emitted on `evidenced_by` rows only (the publication's real DOI, 10,619 have one);
       "" elsewhere.

Run
---
    python data_pipeline/harvest_disbiome.py
"""
from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request

from kg_common import EntityTable, clean_text, finalize, slug

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "disbiome")
PROC = os.path.join(DATA_ROOT, "processed", "disbiome")
KG = "disbiome"

DISBIOME_DOI = "10.1186/s12866-018-1197-5"
RAW_JSON = os.path.join(RAW, "experiments_biothings.json")

# Live NCATS mirror (used because the UGent origin API is firewalled from here; see docstring)
MIRROR_QUERY = "https://pending.biothings.io/disbiome/query"

KIND = {"biolink:Bacterium": "bacterium", "biolink:Fungus": "fungus",
        "biolink:Virus": "virus", "biolink:Archaea": "archaea"}


def _get(url: str) -> dict:
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=90) as r:
                return json.load(r)
        except Exception as e:            # noqa: BLE001
            print(f"  [fetch] retry after error: {e}", flush=True)
            time.sleep(3)
    raise SystemExit(f"download failed for {url} -- STOPPING, nothing fabricated.")


def fetch() -> list[dict]:
    """Return all Disbiome experiment records, from local cache or the live mirror."""
    if os.path.exists(RAW_JSON):
        with open(RAW_JSON) as fh:
            data = json.load(fh)
        print(f"[fetch] loaded {len(data):,} cached records from {RAW_JSON}")
        return data
    os.makedirs(RAW, exist_ok=True)
    print(f"[fetch] scrolling {MIRROR_QUERY} (origin disbiome.ugent.be:8080 unreachable)")
    q = urllib.parse.urlencode({"q": "__all__", "fetch_all": "true", "fields": "all"})
    d = _get(f"{MIRROR_QUERY}?{q}")
    total = d.get("total")
    hits = list(d.get("hits", []))
    sid = d.get("_scroll_id")
    while sid:
        d = _get(f"{MIRROR_QUERY}?{urllib.parse.urlencode({'scroll_id': sid})}")
        h = d.get("hits", [])
        if not h:
            break
        hits.extend(h)
        sid = d.get("_scroll_id")
        print(f"  ... {len(hits):,}/{total}", flush=True)
    if not hits:
        raise SystemExit("mirror returned 0 records -- STOPPING, nothing fabricated.")
    with open(RAW_JSON, "w") as fh:
        json.dump(hits, fh)
    print(f"[fetch] saved {len(hits):,} records -> {RAW_JSON}")
    return hits


def microbe_id(subj: dict) -> tuple[str, str, str, str] | None:
    """-> (taxon_id, text, rank, kind) or None if unusable."""
    name = clean_text(subj.get("scientific_name") or subj.get("name"))
    if not name:
        return None
    taxid = subj.get("taxid")
    mid = f"taxon:{int(taxid)}" if taxid not in (None, "", "None") else f"taxon:{slug(name)}"
    rank = clean_text(subj.get("rank")).lower()
    kind = KIND.get(subj.get("type"), "")
    return mid, name, rank, kind


def disease_id(obj: dict) -> tuple[str, str] | None:
    """-> (disease_id, text) or None."""
    name = clean_text(obj.get("name"))
    oid = obj.get("id")
    if oid and oid != "None" and ":" in str(oid):
        pre, loc = str(oid).split(":", 1)
        did = f"disease:{slug(pre)}_{slug(loc)}"
    elif obj.get("meddra"):
        did = f"disease:meddra_{obj['meddra']}"
    elif name:
        did = f"disease:{slug(name)}"
    else:
        return None
    return did, (name or did)


def pub_node(pub: dict) -> tuple[str, str, str]:
    """-> (pub_id, text, doi).  doi is '' when absent."""
    pmid = clean_text(pub.get("pmid"))
    doi = clean_text(pub.get("doi"))
    pid = pub.get("publication_id")
    if pmid:
        pubid = f"pub:{pmid}"
    elif doi:
        pubid = f"pub:doi_{slug(doi)}"
    else:
        pubid = f"pub:disbiome_{pid}"
    text = clean_text(pub.get("title")) or pubid.split(":", 1)[1]
    return pubid, text, doi


def build() -> dict:
    data = fetch()

    ents = EntityTable()
    rows: list[dict] = []
    seen: set[tuple[str, str, str]] = set()

    def add(h, r, t, ht, rt, tt, hty, tty, prov, doi=""):
        if h == t or (h, r, t) in seen:
            return
        seen.add((h, r, t))
        ents.put(h, ht, hty)
        ents.put(t, tt, tty)
        rows.append(dict(head_id=h, relation_id=r, tail_id=t, head_text=ht,
                         relation_text=rt, tail_text=tt, head_type=hty,
                         tail_type=tty, source_domain=KG, provenance=prov, doi=doi))

    # -- aggregate distinct facts / association evidence ---------------------
    # (mid, direction) fact -> disease; assoc node collects pubs + conditions
    fact_prov: dict[tuple[str, str, str], str] = {}     # (mid,rel,did) -> first exp id
    micro: dict[str, tuple[str, str, str]] = {}         # mid -> (name, rank, kind)
    dis_text: dict[str, str] = {}
    n_used = n_skip = 0

    for rec in data:
        m = microbe_id(rec.get("subject", {}))
        dz = disease_id(rec.get("object", {}))
        assoc = rec.get("association", {}) or {}
        qual = assoc.get("qualifier")
        if not m or not dz or qual not in ("increased", "decreased"):
            n_skip += 1
            continue
        mid, mname, rank, kind = m
        did, dname = dz
        rel = "increased_in" if qual == "increased" else "decreased_in"
        direction = "increased" if qual == "increased" else "decreased"
        eid = clean_text(rec.get("_id")) or "na"
        pubid, ptext, doi = pub_node(rec.get("publications", {}) or {})
        aid = f"assoc:{mid.split(':', 1)[1]}__{direction}__{did.split(':', 1)[1]}"
        atext = f"{mname} {direction} in {dname}"
        n_used += 1

        micro.setdefault(mid, (mname, rank, kind))
        dis_text.setdefault(did, dname)
        fact_prov.setdefault((mid, rel, did), f"{KG}#exp:{eid}")

        # core direct fact
        add(mid, rel, did, mname, rel.replace("_", " "), dname,
            "Microbe", "Disease", f"{KG}#exp:{eid}")
        # reification hub
        add(mid, "has_association", aid, mname, "has association", atext,
            "Microbe", "Association", f"{KG}#exp:{eid}")
        add(aid, "association_for_disease", did, atext, "association for disease", dname,
            "Association", "Disease", f"{KG}#exp:{eid}")
        # required: association -> publication
        add(aid, "evidenced_by", pubid, atext, "evidenced by", ptext,
            "Association", "Publication", f"{KG}#exp:{eid}", doi=doi)
        # per-experiment conditions (reified onto the association)
        sample = clean_text(assoc.get("sources")).lower()
        if sample:
            add(aid, "observed_in_sample", f"class:{slug(sample)}", atext,
                "observed in sample", sample, "Association", "Class", f"{KG}#exp:{eid}")
        method = clean_text(assoc.get("method_name"))
        if method:
            add(aid, "detected_by_method", f"class:{slug(method)}", atext,
                "detected by method", method, "Association", "Class", f"{KG}#exp:{eid}")
        host = clean_text(assoc.get("host_type")).lower()
        if host:
            add(aid, "observed_in_host", f"class:{slug(host)}", atext,
                "observed in host", host, "Association", "Class", f"{KG}#exp:{eid}")

    # -- taxon enrichment ----------------------------------------------------
    for mid, (mname, rank, kind) in micro.items():
        if rank:
            add(mid, "has_taxon_rank", f"class:{slug(rank)}", mname, "has taxon rank",
                rank, "Microbe", "Class", f"{KG}#taxon:{mid.split(':', 1)[1]}")
        if kind:
            add(mid, "has_microbe_kind", f"class:{slug(kind)}", mname, "has microbe kind",
                kind, "Microbe", "Class", f"{KG}#taxon:{mid.split(':', 1)[1]}")

    print(f"[build] used {n_used:,} experiment records, skipped {n_skip:,} "
          f"(missing microbe/disease/qualifier)")

    return finalize(rows, ents, PROC, KG, extra=dict(
        source="NCATS BioThings live mirror of Disbiome (origin disbiome.ugent.be:8080 "
               "firewalled at harvest time)",
        mirror_build="20240710", n_source_records=len(data),
        n_records_used=n_used, n_records_skipped=n_skip,
        n_microbes=len(micro), n_diseases=len(dis_text),
        n_distinct_facts=len(fact_prov)))


if __name__ == "__main__":
    build()
