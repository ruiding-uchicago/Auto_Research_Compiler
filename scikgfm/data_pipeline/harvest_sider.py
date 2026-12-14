"""Phase 0 harvest — SIDER 4.1 drug side-effect KG (id="sider").

Source
------
SIDER ("Side Effect Resource") 4.1 — marketed-drug adverse drug reactions
(ADRs) text-mined from public drug labels / package inserts, keyed to the
MedDRA controlled vocabulary and STITCH/PubChem compound ids.
  Home     : http://sideeffects.embl.de/
  Download : http://sideeffects.embl.de/download/  (files under /media/download/)
             meddra_all_se.tsv.gz   drug_names.tsv   meddra_freq.tsv.gz
  Version  : SIDER 4.1 (released 2015-10-21): 1430 drugs, ~5.9k ADRs.
  Paper    : Kuhn et al., "The SIDER database of drugs and side effects",
             Nucleic Acids Research 2016; DOI 10.1093/nar/gkv1075.
  Retrieved: 2026-07-22

License (verified LIVE at the download page, 2026-07-22)
-------------------------------------------------------
The download page carries, verbatim:
  "Except as otherwise noted, this work is licensed under a
   Creative Commons Attribution-Share Alike 4.0 License."
with rel="license" href="https://creativecommons.org/licenses/by-sa/4.0/"
(CC-BY-SA-4.0). The basic-info files (drug_names.tsv, drug_atc.tsv) are
released under CC0; the MedDRA side-effect files (meddra_all_se, meddra_freq)
are CC-BY-SA-4.0. We use the side-effect files, so the KG is SHARE-ALIKE /
VIRAL and MUST ship as a SEPARATE LAYER (registry: share_alike=True,
separate_layer=True). There is NO NonCommercial or NoDerivatives clause on the
authoritative page (some third-party catalogues list an outdated "NC" variant;
the live page link is plain by-sa/4.0 — no "nc").

File formats
------------
drug_names.tsv:  <STITCH flat CID> <drug name>
meddra_all_se.tsv (6 cols):
  1 STITCH flat compound id (CID1...)   2 STITCH stereo id (CID0...)
  3 UMLS concept id (from label)        4 MedDRA concept type (LLT | PT)
  5 UMLS concept id for MedDRA term     6 side-effect name
meddra_freq.tsv (10 cols):
  1 STITCH flat id  2 STITCH stereo id  3 UMLS(label)  4 placebo flag
  5 frequency descriptor  6 freq lower bound  7 freq upper bound
  8 MedDRA type  9 UMLS(MedDRA)  10 side-effect name

Modelling decisions
-------------------
* PT (MedDRA Preferred Term) rows ONLY. LLT (Lowest Level Term) rows are
  hierarchical children that duplicate the same ADR concept; keeping both would
  fabricate redundancy. PT is the controlled standard.
* Drug node: keyed on the STITCH flat CID, labelled with drug_names.tsv name
  (CC0). id = drug:<name_slug> (fall back to drug:<flat_cid> if unnamed).
* ADR node: id = adr:<side_effect_name_slug>, tail_text = the MedDRA PT name.
* Layer 1 (curated fact):  drug --has_side_effect--> adr   (from meddra_all_se,
  PT rows, de-duplicated per (drug, adr)).
* Layer 2 (reified frequency events): a (drug, adr) pair with a reported
  on-drug frequency becomes a SideEffectEvent node so the frequency does not
  bloat the relation vocabulary:
     side_effect_event --for_drug-->          drug
     side_effect_event --for_side_effect-->   adr
     side_effect_event --has_frequency_bin--> bin:se_frequency_q*
  Placebo-arm rows (col4 == "placebo") are EXCLUDED — they are control-arm
  rates, not the drug's side-effect frequency.
* Frequency binning = QUARTILES (available): SIDER gives numeric lower/upper
  bounds for every row (descriptive terms like "rare"/"common" are mapped to
  ranges upstream). Per (drug, adr) event we take the mean of (lower+upper)/2
  across its non-placebo rows, then cut the distribution of those event means
  into 4 quartile bins. Bin edges are computed from the data at run time and
  printed; bin ids embed the actual percentage edges.
* No genuine per-triple year or DOI exists (SIDER is a static label-mining
  release), so year/doi columns are OMITTED rather than fabricated — the 10
  required columns only.

Outputs (writes only under data/{raw,processed}/sider/):
  data/processed/sider/triples.parquet
  data/processed/sider/entities.tsv
  data/processed/sider/relations.tsv
Raw files (~4.5 MB) live in data/raw/sider/ and are re-downloaded if missing.

Run:
    python -m data_pipeline.harvest_sider
"""
from __future__ import annotations

import gzip
import os
import re
import urllib.request

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "sider")
PROC = os.path.join(DATA_ROOT, "processed", "sider")

SOURCE_DOMAIN = "sider"
TRIPLE_CAP = 2_000_000
BASE_URL = "http://sideeffects.embl.de/media/download/"
FILES = ["meddra_all_se.tsv.gz", "drug_names.tsv", "meddra_freq.tsv.gz"]

RELATIONS = {
    "has_side_effect": "has side effect",
    "for_drug": "for drug",
    "for_side_effect": "for side effect",
    "has_frequency_bin": "has frequency bin",
}

_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-.]+")


def _slug(s: str) -> str:
    s = _WS.sub("_", str(s).strip().lower())
    s = _IDBAD.sub("_", s)
    return re.sub(r"_+", "_", s).strip("_")


def _titlecase(s: str) -> str:
    s = _WS.sub(" ", str(s).strip())
    return s[:1].upper() + s[1:].lower() if s else s


def _ensure(fname: str) -> str:
    os.makedirs(RAW, exist_ok=True)
    dst = os.path.join(RAW, fname)
    if os.path.exists(dst) and os.path.getsize(dst) > 0:
        return dst
    url = BASE_URL + fname
    print(f"[sider] downloading {url}")
    tmp = dst + ".part"
    urllib.request.urlretrieve(url, tmp)
    os.replace(tmp, dst)
    return dst


def _read_tsv(path: str, ncol: int) -> pd.DataFrame:
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt", encoding="utf-8", errors="replace") as fh:
        rows = [ln.rstrip("\n").split("\t") for ln in fh if ln.strip()]
    rows = [r for r in rows if len(r) >= ncol]
    return pd.DataFrame([r[:ncol] for r in rows])


def harvest_sider() -> pd.DataFrame:
    se_p = _ensure("meddra_all_se.tsv.gz")
    dn_p = _ensure("drug_names.tsv")
    fq_p = _ensure("meddra_freq.tsv.gz")

    # ---- drug name map (flat CID -> name, CC0) ----------------------------
    dn = _read_tsv(dn_p, 2)
    dn.columns = ["flat_cid", "name"]
    name_of = dict(zip(dn.flat_cid, dn.name))
    print(f"[sider] drug_names: {len(name_of):,} named compounds")

    def drug_id_text(flat_cid: str):
        nm = name_of.get(flat_cid)
        if nm:
            return "drug:" + _slug(nm), _titlecase(nm)
        return "drug:" + _slug(flat_cid), flat_cid

    # ---- Layer 1: has_side_effect (PT rows only) --------------------------
    se = _read_tsv(se_p, 6)
    se.columns = ["flat", "stereo", "umls_label", "mtype", "umls_pt", "se_name"]
    se = se[se.mtype == "PT"].copy()
    print(f"[sider] meddra_all_se PT rows: {len(se):,}")

    di = se.flat.map(drug_id_text)
    se["drug_id"] = di.map(lambda x: x[0])
    se["drug_text"] = di.map(lambda x: x[1])
    se["adr_id"] = "adr:" + se.se_name.map(_slug)
    se["adr_text"] = se.se_name.map(_titlecase)
    se = se[(se.drug_id != "drug:") & (se.adr_id != "adr:")]

    l1 = (se.drop_duplicates(subset=["drug_id", "adr_id"])
            [["drug_id", "drug_text", "adr_id", "adr_text", "flat", "umls_pt"]]
            .reset_index(drop=True))
    part1 = pd.DataFrame({
        "head_id": l1.drug_id, "relation_id": "has_side_effect", "tail_id": l1.adr_id,
        "head_text": l1.drug_text, "relation_text": RELATIONS["has_side_effect"],
        "tail_text": l1.adr_text, "head_type": "Drug", "tail_type": "SideEffect",
        "source_domain": SOURCE_DOMAIN,
        "provenance": "sider#se:" + l1.flat + ":" + l1.umls_pt,
    })

    # authoritative id/text lookups for entities used everywhere
    adr_text = dict(zip(l1.adr_id, l1.adr_text))
    drug_text = dict(zip(l1.drug_id, l1.drug_text))

    # ---- Layer 2: reified frequency events (PT, non-placebo) --------------
    fq = _read_tsv(fq_p, 10)
    fq.columns = ["flat", "stereo", "umls_label", "placebo", "freq_desc",
                  "lo", "hi", "mtype", "umls_pt", "se_name"]
    fq = fq[(fq.mtype == "PT") & (fq.placebo.str.strip() != "placebo")].copy()
    fq["lo"] = pd.to_numeric(fq.lo, errors="coerce")
    fq["hi"] = pd.to_numeric(fq.hi, errors="coerce")
    fq = fq.dropna(subset=["lo", "hi"])
    fq["mean_freq"] = (fq.lo + fq.hi) / 2.0
    fq = fq[fq.mean_freq > 0]

    fdi = fq.flat.map(drug_id_text)
    fq["drug_id"] = fdi.map(lambda x: x[0])
    fq["drug_text"] = fdi.map(lambda x: x[1])
    fq["adr_id"] = "adr:" + fq.se_name.map(_slug)
    fq["adr_text"] = fq.se_name.map(_titlecase)
    fq = fq[(fq.drug_id != "drug:") & (fq.adr_id != "adr:")]

    # one event per (drug, adr): mean over its reported on-drug frequencies
    ev = (fq.groupby(["drug_id", "adr_id"], as_index=False)
            .agg(mean_freq=("mean_freq", "mean"),
                 drug_text=("drug_text", "first"),
                 adr_text=("adr_text", "first")))
    print(f"[sider] frequency events (drug,adr, on-drug): {len(ev):,}")

    # QUARTILE bins over the event-mean frequency distribution
    qs = ev.mean_freq.quantile([0.25, 0.50, 0.75]).values
    edges = np.concatenate([[0.0], qs, [1.0]])
    edges = np.unique(edges)  # guard against ties
    labels_pct = [f"{lo*100:g}-{hi*100:g}%" for lo, hi in zip(edges[:-1], edges[1:])]
    print(f"[sider] quartile edges (fraction): {edges.tolist()}")
    ev["bin_idx"] = pd.cut(ev.mean_freq, bins=edges, labels=False,
                           include_lowest=True, duplicates="drop")

    def bin_id(i):
        lo, hi = edges[int(i)], edges[int(i) + 1]
        return f"bin:se_frequency_{lo*100:g}_{hi*100:g}_pct"

    def bin_text(i):
        return f"{labels_pct[int(i)]} occurrence (Q{int(i)+1})"

    ev["event_id"] = ("meas:se_" + ev.drug_id.str.replace("drug:", "", regex=False)
                      + "__" + ev.adr_id.str.replace("adr:", "", regex=False))
    ev["event_text"] = ev.drug_text + " side-effect: " + ev.adr_text
    ev["bin_id"] = ev.bin_idx.map(bin_id)
    ev["bin_text"] = ev.bin_idx.map(bin_text)

    part_for_drug = pd.DataFrame({
        "head_id": ev.event_id, "relation_id": "for_drug", "tail_id": ev.drug_id,
        "head_text": ev.event_text, "relation_text": RELATIONS["for_drug"],
        "tail_text": ev.drug_text, "head_type": "SideEffectEvent", "tail_type": "Drug",
        "source_domain": SOURCE_DOMAIN, "provenance": "sider#freq",
    })
    part_for_se = pd.DataFrame({
        "head_id": ev.event_id, "relation_id": "for_side_effect", "tail_id": ev.adr_id,
        "head_text": ev.event_text, "relation_text": RELATIONS["for_side_effect"],
        "tail_text": ev.adr_text, "head_type": "SideEffectEvent", "tail_type": "SideEffect",
        "source_domain": SOURCE_DOMAIN, "provenance": "sider#freq",
    })
    part_freq = pd.DataFrame({
        "head_id": ev.event_id, "relation_id": "has_frequency_bin", "tail_id": ev.bin_id,
        "head_text": ev.event_text, "relation_text": RELATIONS["has_frequency_bin"],
        "tail_text": ev.bin_text, "head_type": "SideEffectEvent", "tail_type": "Bin",
        "source_domain": SOURCE_DOMAIN,
        "provenance": "sider#freq:" + ev.mean_freq.round(4).astype(str),
    })

    t = pd.concat([part1, part_for_drug, part_for_se, part_freq], ignore_index=True)

    # sanity: no self-loops, no fully-identical rows
    before = len(t)
    t = t[t.head_id != t.tail_id]
    t = t.drop_duplicates().reset_index(drop=True)
    if len(t) != before:
        print(f"[sider] dropped {before - len(t):,} self-loop/duplicate rows")
    assert len(t) <= TRIPLE_CAP, f"{len(t):,} exceeds cap {TRIPLE_CAP:,}"

    # ---- side files -------------------------------------------------------
    heads = t[["head_id", "head_text", "head_type"]].rename(
        columns={"head_id": "id", "head_text": "text", "head_type": "type"})
    tails = t[["tail_id", "tail_text", "tail_type"]].rename(
        columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"})
    ents = (pd.concat([heads, tails]).drop_duplicates("id")
            .sort_values("id").reset_index(drop=True))
    rels = pd.DataFrame(sorted(RELATIONS.items()), columns=["relation_id", "relation_text"])
    rels = rels[rels.relation_id.isin(set(t.relation_id))].reset_index(drop=True)

    os.makedirs(PROC, exist_ok=True)
    t.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[sider] FINAL: {len(t):,} triples | {len(ents):,} entities | {len(rels)} relations")
    print("  by relation:")
    for r, n in t.relation_id.value_counts().items():
        print(f"    {r:20s} {n:,}")
    print("  entities by type:")
    for ty, n in ents["type"].value_counts().items():
        print(f"    {ty:16s} {n:,}")
    return t


if __name__ == "__main__":
    harvest_sider()
