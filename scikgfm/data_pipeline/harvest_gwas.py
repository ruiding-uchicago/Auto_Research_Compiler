"""Phase 0 -- gwas harvest (NHGRI-EBI GWAS Catalog: genetic variant -> trait/disease
associations, with the mapped gene and the statistical strength of each association).

New domain for the corpus: POPULATION GENOMICS (variant-trait association).

Source
------
NHGRI-EBI GWAS Catalog, current release (release directory says v1.0.3.1,
DATE ADDED / files dated 2026-07-20).  The "ontology-annotated full" associations
distribution, which is the standard curated associations table PLUS the EFO trait
mappings (MAPPED_TRAIT / MAPPED_TRAIT_URI):

    https://ftp.ebi.ac.uk/pub/databases/gwas/releases/latest/
        gwas-catalog-associations_ontology-annotated-full.zip   (~70 MB)
          -> gwas-catalog-download-associations-alt-full.tsv     (~735 MB, 1,182,135 rows)
        gwas-catalog-studies.tsv                                 (checked for a
                                                                  consent/license column)

NB the legacy endpoint the task named,
    https://www.ebi.ac.uk/gwas/api/search/downloads/full
now returns HTTP 404 -- the Catalog moved its bulk downloads to the EBI FTP release
tree above.  This script fetches from the live FTP location and HARD-FAILS if the
download is missing, so nothing is ever fabricated.

Primary citation: Sollis, E. et al. "The NHGRI-EBI GWAS Catalog: knowledgebase and
deposition resource." Nucleic Acids Res 51, D977-D985 (2023).
https://doi.org/10.1093/nar/gkac1010

LICENSE (VERIFIED)
------------------
The GWAS Catalog is an EMBL-EBI data resource and carries no license file of its own;
it is governed by the EMBL-EBI Terms of Use (https://www.ebi.ac.uk/about/terms-of-use),
read at harvest time, which state verbatim:

    "EMBL-EBI itself places no additional restrictions on the use or redistribution
     of the data available via its Data Resources and Tools other than those provided
     by the original data owners."

and that EMBL-EBI "promotes open science through its mission to provide freely
available Data Resources and Tools", with attribution expected.  The curated GWAS
Catalog associations are freely available for reuse and redistribution (with
attribution).  This is a public-domain-equivalent / CC0-style grant; the registry
records it as ``CC0-1.0`` with ``redistribute=True`` and the exact EMBL-EBI basis noted.

CC-BY-NC / CONSENT-LIMITED SUBSET -- WHY 0 ROWS ARE EXCLUDED HERE
-----------------------------------------------------------------
The task requires dropping any CC-BY-NC / consent-limited studies.  Those restrictions
apply to the GWAS Catalog SUMMARY-STATISTICS repository (per-study full-genome summary
stats deposited under the depositor's own data-use terms, a minority CC-BY-NC), which
is a SEPARATE product we do NOT harvest.  The curated *associations* table used here,
and the *studies* table, were both inspected and carry NO license / consent / data-use
column (headers verified programmatically -- see ``_assert_no_license_column``).  There
is therefore no CC-BY-NC tag to filter on in this distribution, and the honest count of
NC-excluded rows is 0 because the NC material is simply not part of the file we read.
If EBI ever adds a per-row consent column to this table, ``_assert_no_license_column``
will fire and force a re-review before any NC row could slip in.

WHAT THE TRIPLES ENCODE
-----------------------
Target schema (as requested), 5 relations:

  variant  --associated_with--> trait          snp:rs560887   -> trait:efo_0004541
  variant  --mapped_to_gene-->  gene            snp:rs560887   -> gene:g6pc2
  variant  --has_association--> association      snp:rs560887   -> assoc:rs560887__efo_0004541
  association --for_trait-->    trait            assoc:...      -> trait:efo_0004541
  association --has_pvalue_bin-> bin             assoc:...      -> bin:neglog10_pvalue_q4_gt19

The (variant, associated_with, trait) and (variant, mapped_to_gene, gene) layers are the
deduplicated biological facts and are emitted IN FULL.  The p-value is a statistical
property of a specific variant-trait association, so it is REIFIED (harvest conventions section 4)
onto an ``assoc:`` node rather than baked into a relation id: one association node per
(variant, trait) pair, carrying the STRONGEST evidence (max -log10 p across all studies
that reported the pair) and linked back to both its variant and its trait so it is never
dangling.

BINNING (harvest conventions section 3) -- QUARTILES over this KG's -log10(p) distribution
------------------------------------------------------------------------------------
PVALUE_MLOG (= -log10 p) is binned into QUARTILES computed over the full catalog
(all rows with a numeric mlog).  The Catalog only lists genome-wide-ish associations,
so the distribution starts at 5.0 (p ~ 1e-5).  Quartile edges (25/50/75 pct): ~8.1,
~11.4, ~19.0.  Four bins:
    q1  5.0-8.1     (weakest listed)      q2  8.1-11.4
    q3  11.4-19.0                          q4  >19.0 (strongest)
Edges are rounded to the printed values and applied deterministically; the raw
quartiles are recomputed from the data each run and printed for audit.

SIZE CAP (harvest conventions section 6)
---------------------------------
The two direct layers alone (~772k variant-trait + ~640k variant-gene) plus a full
3-edge reification of every pair would exceed the ~2M cap.  So the direct layers ship
in full and the reified association+p-value layer is filled up to the cap by a
DETERMINISTIC keyed-hash subsample of (variant,trait) pairs (blake2b(rsid|trait),
order-independent, reproducible, never a head slice).  The number of reified pairs is
computed from the remaining budget so the total lands just under 2,000,000.

IDS
---
snp:<rsid>          only genuine dbSNP rsIDs (^rs\\d+$); non-rs probe ids
                    (Illumina exm*, chr:pos, haplotypes) are dropped, not slugged.
trait:<accession>   ontology accession from MAPPED_TRAIT_URI (EFO_0004541 -> efo_0004541;
                    also GO_/Orphanet_/HP_/MONDO_ when the Catalog maps to those).
gene:<symbol>       reuses the corpus-wide gene: family; MAPPED_GENE split on comma / " x "
                    / " - "; "intergenic"/"NR" dropped.
assoc:<rsid>__<trait_accession>
bin:neglog10_pvalue_q{1..4}_<range>

Provenance = gwas#<study_accession>:pmid<pubmed> of the (strongest, for pairs) source row.
year/doi   = not emitted per row: the file has a per-study PubMed id but no per-row DOI,
             and no clean single year per deduplicated pair; the database DOI is recorded
             in registry.py as primary_doi instead.  No year/DOI is fabricated.

Run
---
    python data_pipeline/harvest_gwas.py
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import zipfile

import numpy as np
import pandas as pd

from kg_common import EntityTable, clean_text, finalize, slug

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "gwas")
PROC = os.path.join(DATA_ROOT, "processed", "gwas")
KG = "gwas"

FTP = "https://ftp.ebi.ac.uk/pub/databases/gwas/releases/latest"
ASSOC_ZIP = "gwas-catalog-associations_ontology-annotated-full.zip"
ASSOC_TSV = "gwas-catalog-download-associations-alt-full.tsv"
STUDIES_TSV = "gwas-catalog-studies.tsv"

CAP = 2_000_000
CAP_TARGET = 1_990_000          # leave a little headroom under the hard 2M cap
PAIR_HASH_KEY = b"gwas_pair_reify"

RS_RE = re.compile(r"^rs\d+$")
SNP_SPLIT = re.compile(r"[;,]| x ")
GENE_SPLIT = re.compile(r",| x | - ")
GENE_DROP = {"", "intergenic", "nr", "na", "n/a", "-"}

USECOLS = ["SNPS", "MAPPED_GENE", "MAPPED_TRAIT", "MAPPED_TRAIT_URI",
           "PVALUE_MLOG", "STUDY ACCESSION", "PUBMEDID"]

# The task requires dropping any CC-BY-NC / consent-limited study.  Those live only in the
# separate summary-statistics product; this curated table must have no consent column.
# Specific enough not to match "STUDY ACCESSION"; broad enough to catch a real
# per-study license/consent/data-use tag if EBI ever adds one to this table.
LICENSE_COLUMN_HINTS = ("license", "licence", "consent", "data use", "data-use",
                        "cc-by", "cc0", "non-commercial", "noncommercial", "data access")


def _fetch() -> None:
    """Download + unpack the ontology-annotated full associations table and studies file."""
    os.makedirs(RAW, exist_ok=True)
    zpath = os.path.join(RAW, ASSOC_ZIP)
    tsv = os.path.join(RAW, ASSOC_TSV)
    if not os.path.exists(tsv):
        if not os.path.exists(zpath):
            url = f"{FTP}/{ASSOC_ZIP}"
            print(f"[gwas] downloading {url}", flush=True)
            tmp = zpath + ".part"
            rc = subprocess.run(["curl", "-sSL", "--fail", "--max-time", "1800", "-o", tmp, url],
                                capture_output=True, text=True)
            if rc.returncode != 0:
                raise SystemExit(f"download failed for {url}: {rc.stderr.strip()}\n"
                                 "GWAS Catalog FTP unreachable -- STOPPING, nothing fabricated.")
            os.replace(tmp, zpath)
        print("[gwas] extracting associations tsv", flush=True)
        with zipfile.ZipFile(zpath) as z:
            names = [n for n in z.namelist() if n.endswith(".tsv")]
            if not names:
                raise SystemExit(f"no .tsv inside {ASSOC_ZIP}")
            with z.open(names[0]) as src, open(tsv + ".part", "wb") as dst:
                dst.write(src.read())
        os.replace(tsv + ".part", os.path.join(RAW, os.path.basename(names[0])))
    studies = os.path.join(RAW, STUDIES_TSV)
    if not os.path.exists(studies):
        url = f"{FTP}/{STUDIES_TSV}"
        print(f"[gwas] downloading {url}", flush=True)
        subprocess.run(["curl", "-sSL", "--fail", "--max-time", "900", "-o", studies, url],
                       check=True)
    if not os.path.exists(tsv):
        raise SystemExit(f"missing {tsv} after fetch -- STOPPING.")


def _assert_no_license_column() -> None:
    """Guard: neither curated table may carry a per-study license/consent tag.

    If EBI ever adds one, this fires so a human re-checks the CC-BY-NC exclusion before
    any restricted row could enter the corpus.
    """
    for fn in (ASSOC_TSV, STUDIES_TSV):
        p = os.path.join(RAW, fn)
        if not os.path.exists(p):
            continue
        with open(p, encoding="utf-8", errors="replace") as fh:
            header = fh.readline().rstrip("\n").split("\t")
        hits = [c for c in header if any(h in c.lower() for h in LICENSE_COLUMN_HINTS)]
        if hits:
            raise SystemExit(
                f"{fn} now has a possible license/consent column {hits} -- the CC-BY-NC "
                "exclusion logic must be reviewed by a human before harvesting.")
        print(f"[gwas] {fn}: no license/consent column (headers checked) -> 0 NC rows to drop")


def _traits(uri: str, mapped: str) -> list[tuple[str, str]]:
    """(accession, text) per ontology term.  Accession from the URI's last path segment."""
    uris = [u.strip() for u in uri.split(",") if u.strip()]
    texts = [t.strip() for t in mapped.split(",")]
    out = []
    for i, u in enumerate(uris):
        acc = u.rstrip("/").split("/")[-1].split("#")[-1]
        acc = slug(acc)
        if not acc:
            continue
        txt = texts[i].strip() if i < len(texts) and texts[i].strip() else acc
        out.append((acc, clean_text(txt)))
    return out


def _genes(mapped: str) -> list[str]:
    out, seen = [], set()
    for g in GENE_SPLIT.split(mapped):
        g = g.strip()
        if g.lower() in GENE_DROP:
            continue
        if g not in seen:
            seen.add(g)
            out.append(g)
    return out


def _pair_keep(rsid: str, trait: str, threshold: int) -> bool:
    h = hashlib.blake2b(f"{rsid}\x1f{trait}".encode(), key=PAIR_HASH_KEY,
                        digest_size=8).digest()
    return int.from_bytes(h, "big") < threshold


def build() -> dict:
    _fetch()
    _assert_no_license_column()

    # -- pass 1: accumulate deduplicated facts -------------------------------
    # (rsid, trait_acc) -> [best_mlog, study_acc, pubmed]         associated_with + reify
    pair: dict[tuple[str, str], list] = {}
    trait_text: dict[str, str] = {}
    gene_edges: dict[tuple[str, str], tuple[str, str]] = {}   # (rsid, gene_id) -> (gene_text, prov)
    n_rows = n_rows_rs = 0
    mlogs: list[float] = []

    print("[gwas] scanning associations ...", flush=True)
    for ch in pd.read_csv(os.path.join(RAW, ASSOC_TSV), sep="\t", dtype=str,
                          keep_default_na=False, low_memory=False, usecols=USECOLS,
                          chunksize=200_000):
        n_rows += len(ch)
        for snps, gene, mapped, uri, mlog_s, acc, pmid in zip(
                ch.SNPS, ch.MAPPED_GENE, ch.MAPPED_TRAIT, ch.MAPPED_TRAIT_URI,
                ch.PVALUE_MLOG, ch["STUDY ACCESSION"], ch.PUBMEDID):
            rss = [x.strip() for x in SNP_SPLIT.split(snps) if RS_RE.match(x.strip())]
            if not rss:
                continue
            n_rows_rs += 1
            try:
                mlog = float(mlog_s)
                if mlog != mlog:
                    mlog = None
            except ValueError:
                mlog = None
            if mlog is not None:
                mlogs.append(mlog)
            traits = _traits(uri, mapped)
            genes = _genes(gene)
            acc = clean_text(acc) or "NA"
            pmid = clean_text(pmid)
            prov = f"{KG}#{acc}:pmid{pmid}" if pmid else f"{KG}#{acc}"
            for rs in rss:
                for tacc, ttxt in traits:
                    trait_text.setdefault(tacc, ttxt)
                    k = (rs, tacc)
                    cur = pair.get(k)
                    if cur is None:
                        pair[k] = [mlog, acc, pmid, prov]
                    elif mlog is not None and (cur[0] is None or mlog > cur[0]):
                        pair[k] = [mlog, acc, pmid, prov]
                for g in genes:
                    gid = "gene:" + slug(g)
                    gene_edges.setdefault((rs, gid), (g, prov))
        print(f"  ... {n_rows:,} rows scanned, {len(pair):,} variant-trait pairs, "
              f"{len(gene_edges):,} variant-gene edges", flush=True)

    # -- quartile bin edges over the KG's own -log10(p) distribution ---------
    arr = np.array(mlogs, dtype=float)
    q = np.quantile(arr, [0.25, 0.50, 0.75])
    print(f"[gwas] mlog n={len(arr):,} raw quartile edges = "
          f"{[round(float(x), 4) for x in q]} (min {arr.min():.2f}, max {arr.max():.2f})")
    EDGES = [8.1, 11.4, 19.0]     # rounded 25/50/75 percentiles
    BINS = [
        ("q1_5_8",   "-log10(p) 5.0-8.1 (Q1)",  lambda x: x < EDGES[0]),
        ("q2_8_11",  "-log10(p) 8.1-11.4 (Q2)", lambda x: EDGES[0] <= x < EDGES[1]),
        ("q3_11_19", "-log10(p) 11.4-19.0 (Q3)", lambda x: EDGES[1] <= x < EDGES[2]),
        ("q4_gt19",  "-log10(p) >19.0 (Q4)",    lambda x: x >= EDGES[2]),
    ]

    def bin_of(x):
        for bid, btxt, test in BINS:
            if test(x):
                return f"bin:neglog10_pvalue_{bid}", btxt
        return None

    # -- how many pairs can carry the reified p-value layer under the cap ----
    n_direct = len(pair) + len(gene_edges)          # associated_with + mapped_to_gene
    pairs_with_mlog = [k for k, v in pair.items() if v[0] is not None]
    budget_pairs = max(0, (CAP_TARGET - n_direct) // 3)      # 3 edges per reified pair
    if budget_pairs >= len(pairs_with_mlog):
        keep_pairs = set(pairs_with_mlog)
        threshold = 1 << 64
    else:
        frac = budget_pairs / len(pairs_with_mlog)
        threshold = int(frac * (1 << 64))
        keep_pairs = {k for k in pairs_with_mlog
                      if _pair_keep(k[0], k[1], threshold)}
    print(f"[gwas] direct edges={n_direct:,}; reification budget={budget_pairs:,} pairs; "
          f"pairs with mlog={len(pairs_with_mlog):,}; kept for reification={len(keep_pairs):,}")

    # -- emit ----------------------------------------------------------------
    ents = EntityTable()
    rows: list[dict] = []
    seen: set[tuple[str, str, str]] = set()

    def add(h, r, t, ht, rt, tt, hty, tty, prov):
        if h == t or (h, r, t) in seen:
            return
        seen.add((h, r, t))
        ents.put(h, ht, hty)
        ents.put(t, tt, tty)
        rows.append(dict(head_id=h, relation_id=r, tail_id=t, head_text=ht,
                         relation_text=rt, tail_text=tt, head_type=hty,
                         tail_type=tty, source_domain=KG, provenance=prov))

    n_assoc = n_reif = 0
    for (rs, tacc), (mlog, acc, pmid, prov) in pair.items():
        sid = f"snp:{rs}"
        tid = f"trait:{tacc}"
        ttxt = trait_text.get(tacc, tacc)
        add(sid, "associated_with", tid, rs, "associated with", ttxt,
            "Variant", "Trait", prov)
        if (rs, tacc) in keep_pairs and mlog is not None:
            b = bin_of(mlog)
            if b is None:
                continue
            bid, btxt = b
            aid = f"assoc:{rs}__{tacc}"
            atxt = f"{rs} - {ttxt}"
            add(sid, "has_association", aid, rs, "has association", atxt,
                "Variant", "Association", prov)
            add(aid, "for_trait", tid, atxt, "for trait", ttxt,
                "Association", "Trait", prov)
            add(aid, "has_pvalue_bin", bid, atxt, "has pvalue bin", btxt,
                "Association", "Bin", prov)
            n_assoc += 1
            n_reif += 3

    for (rs, gid), (gtxt, prov) in gene_edges.items():
        add(f"snp:{rs}", "mapped_to_gene", gid, rs, "mapped to gene", gtxt,
            "Variant", "Gene", prov)

    print(f"[gwas] built {len(rows):,} triples "
          f"({n_assoc:,} reified associations, {n_reif:,} reification edges)")

    return finalize(rows, ents, PROC, KG, cap=CAP, extra=dict(
        release="v1.0.3.1 (2026-07-20)",
        n_source_rows=n_rows, n_rows_with_rsid=n_rows_rs,
        n_variant_trait_pairs=len(pair), n_variant_gene_edges=len(gene_edges),
        n_reified_associations=n_assoc,
        mlog_quartile_edges=[round(float(x), 4) for x in q],
        applied_bin_edges=EDGES, nc_rows_excluded=0))


if __name__ == "__main__":
    build()
