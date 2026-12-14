"""Phase 0 harvest — openFDA FAERS drug adverse-event KG (id="faers").

Source
------
FDA Adverse Event Reporting System (FAERS), spontaneous adverse-event reports,
served by openFDA as quarterly-partitioned JSON bulk downloads:
  Listing  : https://api.fda.gov/download.json   (results.drug.event.partitions)
  Files    : https://download.open.fda.gov/drug/event/<YYYYqQ>/drug-event-XXXX-of-YYYY.json.zip
             (each partition holds 12,000 report records)
  License  : CC0 1.0 (openFDA / U.S. FDA public-domain open data). Every openFDA
             record carries the openFDA disclaimer (unvalidated data, not for
             clinical decisions), but the data are public-domain and free to
             redistribute. See https://open.fda.gov/license/  and the per-record
             meta.disclaimer captured at run time.
  Scale    : ~1.4M new reports / quarter; ~19M reports total across 90 quarters.
  Retrieved: 2026-07-22   (export_date 2026-07-22)
  Domain   : pharmacovigilance / drug-safety spontaneous reporting.

Recent-slice & cap rule (deterministic, documented)
---------------------------------------------------
A full quarter is ~4.2M raw per-report triples, above the corpus per-KG cap of
2,000,000. We therefore restrict to a FIXED, DETERMINISTIC recent slice:

    SLICE = the most recent quarter (2026q1), partitions 0001..0008 of 0034,
            ordered by file index  =>  96,000 raw report records.

Partitions are openFDA's own arbitrary ~equal splits of the quarter; taking the
first 8 by index is a reproducible subsample (no random seed needed). The
per-report layer (lists_drug + has_reaction) is emitted in full for exactly
these reports. The aggregate co_reported_with_reaction layer is de-noised by a
support threshold (a drug/reaction pair must be co-reported in >= CO_MIN_SUPPORT
distinct reports of the slice) — this both removes one-off coincidences and
keeps the KG under the cap. The kept slice and final counts are logged at run
time. If the total ever exceeds the cap, RAISE CO_MIN_SUPPORT (documented) — we
never drop reports mid-slice.

What the triples encode (all categorical)
-----------------------------------------
  report:<safetyreportid>  --lists_drug-->               drug:<generic_name_slug>
  report:<safetyreportid>  --has_reaction-->             reaction:<meddra_pt_slug>
  drug:<generic_name_slug> --co_reported_with_reaction-->reaction:<meddra_pt_slug>

De-noising / modelling decisions
--------------------------------
* Drugs are keyed on openFDA-resolved GENERIC names (openfda.generic_name), not
  the raw reporter-typed brand string (medicinalproduct). Drug entries that
  openFDA could not map to a generic name (~17-18% of entries) are SKIPPED — this
  is the point of "use generic drug names": it collapses OZEMPIC/brand spellings
  to drug:semaglutide. A combination product contributes one drug node per
  distinct generic in its openfda.generic_name list.
* Reactions are keyed on the MedDRA Preferred Term (reactionmeddrapt) — already a
  controlled vocabulary, so no further de-noising is needed.
* Per report, drugs and reactions are de-duplicated (a report that lists a drug
  twice yields one lists_drug triple).
* co_reported_with_reaction is aggregated across the slice: support = number of
  distinct reports in which that (generic drug, MedDRA PT) pair co-occurs; only
  pairs with support >= CO_MIN_SUPPORT are kept. The support count is recorded in
  the per-row provenance (faers#coreport_nN). This is a co-occurrence signal, NOT
  a causal/curated drug-reaction assertion (contrast chembl/ctd).
* All values are categorical — no continuous binning, no measurement reification
  (a spontaneous report is not a controlled measurement).
* year: per-report rows carry the report's receivedate year (genuine, may be
  2025 or 2026 within 2026q1). co_reported rows span many reports/years, so their
  year is left null (never fabricated). doi = "" (FAERS has no dataset DOI).

Outputs (writes only under data/{raw,processed}/faers/):
  data/processed/faers/triples.parquet
  data/processed/faers/entities.tsv
  data/processed/faers/relations.tsv
Raw slice (~1.3 GB of .json.zip) lands in data/raw/faers/ and may be deleted
after the build; re-running re-downloads only missing partitions.

Run:
    python -m data_pipeline.harvest_faers
"""
from __future__ import annotations

import io
import json
import os
import re
import urllib.request
import zipfile
from collections import Counter, defaultdict

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "faers")
PROC = os.path.join(DATA_ROOT, "processed", "faers")

SOURCE_DOMAIN = "faers"
QUARTER = "2026q1"          # most recent full quarter at retrieval
N_PARTS = 8                 # partitions 0001..0008 of 0034 (deterministic slice)
TOTAL_PARTS = 34
TRIPLE_CAP = 2_000_000      # corpus per-KG cap
CO_MIN_SUPPORT = 2          # co_reported pair must appear in >= this many reports

_URL = ("https://download.open.fda.gov/drug/event/{q}/"
        "drug-event-{i:04d}-of-{n:04d}.json.zip")

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi"]

RELATIONS = {
    "lists_drug": "lists drug",
    "has_reaction": "has reaction",
    "co_reported_with_reaction": "co reported with reaction",
}

_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-.]+")


def _slug(s: str) -> str:
    s = _WS.sub("_", str(s).strip().lower())
    s = _IDBAD.sub("_", s)
    return re.sub(r"_+", "_", s).strip("_")


def _titlecase(s: str) -> str:
    """Human-readable surface form for a generic/PT name (leaves acronyms sane)."""
    s = _WS.sub(" ", str(s).strip())
    return s[:1].upper() + s[1:].lower() if s else s


# ---------------------------------------------------------------------------
# Download / extract
# ---------------------------------------------------------------------------
def _ensure_zip(idx: int) -> str:
    os.makedirs(RAW, exist_ok=True)
    fname = f"drug-event-{idx:04d}-of-{TOTAL_PARTS:04d}.json.zip"
    dst = os.path.join(RAW, f"{QUARTER}_{fname}")
    if os.path.exists(dst):
        return dst
    url = _URL.format(q=QUARTER, i=idx, n=TOTAL_PARTS)
    print(f"[faers] downloading {url}")
    tmp = dst + ".part"
    urllib.request.urlretrieve(url, tmp)
    os.replace(tmp, dst)
    return dst


def _read_records(zpath: str) -> list:
    with zipfile.ZipFile(zpath) as z:
        name = z.namelist()[0]
        return json.load(io.BytesIO(z.read(name)))["results"]


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def harvest_faers() -> pd.DataFrame:
    # per-report triples accumulate here; co-report support is counted separately
    rows_report_drug = []      # (report_id, drug_slug, drug_text, year)
    rows_report_react = []     # (report_id, react_slug, react_text, year)
    pair_support = Counter()   # (drug_slug, react_slug) -> #distinct reports
    drug_text = {}             # slug -> surface form
    react_text = {}            # slug -> surface form

    n_reports = 0
    n_drug_entries = 0
    n_drug_unmapped = 0
    disclaimer = ""

    for idx in range(1, N_PARTS + 1):
        zpath = _ensure_zip(idx)
        recs = _read_records(zpath)
        for r in recs:
            rid = r.get("safetyreportid")
            if not rid:
                continue
            rid = str(rid).strip()
            p = r.get("patient") or {}

            # report year from receivedate (YYYYMMDD); null if absent/bad
            yr = None
            rd = r.get("receivedate")
            if rd and re.match(r"^\d{8}$", str(rd)):
                yr = int(str(rd)[:4])

            # ---- drugs (openFDA generic names, de-duplicated per report) ----
            drugs = set()
            for d in (p.get("drug") or []):
                n_drug_entries += 1
                gens = (d.get("openfda") or {}).get("generic_name") or []
                if not gens:
                    n_drug_unmapped += 1
                    continue
                for g in gens:
                    g = str(g).strip()
                    if not g:
                        continue
                    slug = _slug(g)
                    if not slug:
                        continue
                    drugs.add(slug)
                    drug_text.setdefault(slug, _titlecase(g))

            # ---- reactions (MedDRA PT, de-duplicated per report) ------------
            reacts = set()
            for rc in (p.get("reaction") or []):
                pt = rc.get("reactionmeddrapt")
                if not pt:
                    continue
                pt = str(pt).strip()
                slug = _slug(pt)
                if not slug:
                    continue
                reacts.add(slug)
                react_text.setdefault(slug, _titlecase(pt))

            if not drugs and not reacts:
                continue
            n_reports += 1
            for s in drugs:
                rows_report_drug.append((rid, s, yr))
            for s in reacts:
                rows_report_react.append((rid, s, yr))
            for ds in drugs:
                for rs in reacts:
                    pair_support[(ds, rs)] += 1

        if not disclaimer:
            # capture the license disclaimer once from the raw payload meta
            with zipfile.ZipFile(zpath) as z:
                meta = json.load(io.BytesIO(z.read(z.namelist()[0]))).get("meta", {})
                disclaimer = meta.get("disclaimer", "")[:120]
        print(f"[faers] partition {idx}/{N_PARTS}: cumulative reports={n_reports:,} "
              f"pairs={len(pair_support):,}")

    print(f"[faers] parsed {n_reports:,} reports; drug entries={n_drug_entries:,} "
          f"(unmapped-to-generic skipped={n_drug_unmapped:,}, "
          f"{100*n_drug_unmapped/max(n_drug_entries,1):.1f}%)")
    print(f"[faers] license disclaimer (from meta): {disclaimer!r}")

    # ---- assemble the three relation layers -------------------------------
    parts = []

    def report_text(rid):
        return f"FAERS report {rid}"

    rd = pd.DataFrame(rows_report_drug, columns=["rid", "slug", "year"])
    parts.append(pd.DataFrame({
        "head_id": "report:" + rd.rid,
        "relation_id": "lists_drug",
        "tail_id": "drug:" + rd.slug,
        "head_text": rd.rid.map(report_text),
        "relation_text": RELATIONS["lists_drug"],
        "tail_text": rd.slug.map(drug_text),
        "head_type": "Report", "tail_type": "Drug",
        "source_domain": SOURCE_DOMAIN,
        "provenance": "faers#" + rd.rid,
        "year": rd.year,
    }))

    rr = pd.DataFrame(rows_report_react, columns=["rid", "slug", "year"])
    parts.append(pd.DataFrame({
        "head_id": "report:" + rr.rid,
        "relation_id": "has_reaction",
        "tail_id": "reaction:" + rr.slug,
        "head_text": rr.rid.map(report_text),
        "relation_text": RELATIONS["has_reaction"],
        "tail_text": rr.slug.map(react_text),
        "head_type": "Report", "tail_type": "Reaction",
        "source_domain": SOURCE_DOMAIN,
        "provenance": "faers#" + rr.rid,
        "year": rr.year,
    }))

    # ---- co_reported aggregate (support-thresholded, de-noised) -----------
    kept_pairs = [(d, r, n) for (d, r), n in pair_support.items()
                  if n >= CO_MIN_SUPPORT]
    print(f"[faers] co_reported pairs: {len(pair_support):,} distinct -> "
          f"{len(kept_pairs):,} with support >= {CO_MIN_SUPPORT}")
    cp = pd.DataFrame(kept_pairs, columns=["dslug", "rslug", "support"])
    parts.append(pd.DataFrame({
        "head_id": "drug:" + cp.dslug,
        "relation_id": "co_reported_with_reaction",
        "tail_id": "reaction:" + cp.rslug,
        "head_text": cp.dslug.map(drug_text),
        "relation_text": RELATIONS["co_reported_with_reaction"],
        "tail_text": cp.rslug.map(react_text),
        "head_type": "Drug", "tail_type": "Reaction",
        "source_domain": SOURCE_DOMAIN,
        "provenance": "faers#coreport_n" + cp.support.astype(str),
        "year": pd.NA,   # aggregate over many reports/years — never fabricated
    }))

    t = pd.concat(parts, ignore_index=True)
    t["doi"] = ""
    t["year"] = t["year"].astype("Int64")
    t = t[COLS]

    # dedup + drop any self-loops (different prefixes, so none expected)
    before = len(t)
    t = t[t.head_id != t.tail_id]
    t = t.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    if len(t) != before:
        print(f"[faers] dropped {before - len(t):,} self-loop/duplicate rows")

    assert len(t) <= TRIPLE_CAP, (
        f"{len(t):,} triples exceeds cap {TRIPLE_CAP:,} — raise CO_MIN_SUPPORT "
        f"or reduce N_PARTS")

    # ---- side files -------------------------------------------------------
    heads = t[["head_id", "head_text", "head_type"]].rename(
        columns={"head_id": "id", "head_text": "text", "head_type": "type"})
    tails = t[["tail_id", "tail_text", "tail_type"]].rename(
        columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"})
    ents = (pd.concat([heads, tails]).drop_duplicates("id")
            .sort_values("id").reset_index(drop=True))
    rels = pd.DataFrame(sorted(RELATIONS.items()),
                        columns=["relation_id", "relation_text"])
    rels = rels[rels.relation_id.isin(set(t.relation_id))].reset_index(drop=True)

    os.makedirs(PROC, exist_ok=True)
    t.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[faers] FINAL: {len(t):,} triples | {len(ents):,} entities | "
          f"{len(rels)} relations | slice {QUARTER} parts 1-{N_PARTS} "
          f"({n_reports:,} reports)")
    print("  by relation:")
    for r, n in t.relation_id.value_counts().items():
        print(f"    {r:28s} {n:,}")
    print("  entities by type:")
    for ty, n in ents["type"].value_counts().items():
        print(f"    {ty:10s} {n:,}")
    return t


if __name__ == "__main__":
    harvest_faers()
