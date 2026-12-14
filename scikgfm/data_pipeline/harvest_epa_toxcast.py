"""Phase 0 — epa_toxcast harvest (ToxCast / Tox21 in-vitro high-throughput screening).

Source
------
EPA ToxCast database, invitrodb version 4.3 (AUG2024), the summary distribution:

    https://epa.figshare.com/articles/dataset/ToxCast_Database_invitroDB_/6062623
    -> clowder.edap-cluster.com space 687e388ce4b02565bc3e28e4, "Summary_Files"
       INVITRODB_SUMMARY.zip
         mc5-6_winning_model_fits-flags_invitrodbv4_3_AUG2024.csv   3,527,285 results
       assay_annotations_invitrodb_v4_3_AUG2024.xlsx    1,583 endpoints annotated
       assay_target_mappings_invitrodb_v4_3_AUG2024.xlsx  endpoint -> gene target

Primary citation: Feshuk, M. et al. "The ToxCast pipeline: updates to curve-fitting
approaches and database structure."  Front Toxicol 5:1275980 (2023).
https://doi.org/10.3389/ftox.2023.1275980

License (verified 2026-07-18 via the figshare REST API, not assumed)
---------------------------------------------------------------------
    GET https://api.figshare.com/v2/articles/6062623
    -> "title":   "ToxCast Database: invitrodb version 4.3"
       "license": {"value": 2, "name": "CC0",
                   "url": "https://creativecommons.org/publicdomain/zero/1.0/"}

CC0 -> redistribution of derived data permitted (harvest conventions §6).  This is the EPA's
own machine-readable statement; it is a genuine open dedication, unlike ECOTOX (see
harvest_epa_ecotox.py), whose EPA disclaimer restricts use to non-commercial scientific
and educational purposes.  The three EPA-derived KGs in this batch therefore do NOT
share a license and must not be assumed to.

Download
--------
    B=https://clowder.edap-cluster.com/api/files
    curl -L -o assay_target_mappings_invitrodb_v4_3.xlsx $B/68af6bd3e4b02565fc7c3aa0/blob
    curl -L -o assay_annotations_invitrodb_v4_3.xlsx     $B/68af6bd3e4b02565fc7c3aa8/blob
    curl -L -o INVITRODB_SUMMARY.zip                     $B/68af6b70e4b02565fc7c3a98/blob
    # extract only the level 5/6 winning fits (the 7.5 GB archive is not kept)
    python -c "import zipfile;zipfile.ZipFile('INVITRODB_SUMMARY.zip').extract(
        'mc5-6_winning_model_fits-flags_invitrodbv4_3_AUG2024.csv')"
NB: clowder answers HEAD with 404 but GET with 200 -- probe these URLs with GET.

WHICH PIPELINE LEVEL (the harvest conventions §5 question)
----------------------------------------------------
tcpl produces a stack of levels: mc3 = per-well normalised response, mc4 = ALL candidate
model fits, mc5/mc6 = the WINNING model fit plus caution flags.  Emitting mc4 would put
every rejected candidate curve in the graph (its csv alone is 7.7 GB) -- the same
fabricated redundancy §5 forbids for trajectory frames.  We use ONLY the mc5/mc6 winning
model fit: one row per (sample, assay endpoint), which is the analogue of "final/relaxed
state only".

CLASS BALANCE -> DETERMINISTIC SUBSAMPLE OF THE INACTIVES (harvest conventions §6)
---------------------------------------------------------------------------
The screening matrix is 3,527,285 results over 9,800 chemicals x 1,583 endpoints, of
which 340,352 (9.6%) are active (hitc >= 0.9) and 3,186,933 are inactive.  Converting all
of it is ~13M triples.  Dropping the inactives entirely would be worse than large: an
"inactive" call is real evidence, and a KG of actives-only silently encodes a prior that
every tested pair is a hit.  So we keep EVERY active and a uniform, keyed-hash
subsample of the inactives (INACTIVE_KEEP), documented and reproducible, never a head
slice.  The retained inactive fraction is recorded in the build stats so downstream
users know the class balance is engineered, not natural.

MEASUREMENT EVENTS ARE REIFIED (harvest conventions §4)
-------------------------------------------------
Activity depends on the assay context -- cell line, tissue, organism, exposure duration,
detection technology -- so those live on the ASSAY node and the potency lives on a
measurement node.  Nothing is baked into a relation id:

    mol:dtxsid7020637 --has_assay_result-->            meas:tcpl_1234567
    meas:tcpl_1234567 --tested_in_assay-->             assay:aeid_759
    meas:tcpl_1234567 --has_activity_call-->           class:active
    meas:tcpl_1234567 --has_ac50_bin-->                bin:ac50_1_10_um
    assay:aeid_759    --targets_gene-->                gene:esr1
    assay:aeid_759    --has_intended_target_family-->  class:target_family_nuclear_receptor
    assay:aeid_759    --measured_in_organism-->        spec:homo_sapiens
    assay:aeid_759    --uses_cell_line-->              class:cell_hepg2
    assay:aeid_759    --has_timepoint_bin-->           bin:timepoint_16_24_hr

BINNING (harvest conventions §3)
-------------------------
AC50 potency is binned on DECADES in micromolar -- the natural scale for a
concentration-response midpoint -- not on quantiles:
    <0.01, 0.01-0.1, 0.1-1, 1-10, 10-100, >100 uM
Assay exposure time is binned on the standard HTS timepoints: <1, 1-6, 6-16, 16-24,
24-48, 48-72, >72 hr.

Run
---
    python data_pipeline/harvest_epa_toxcast.py
"""
from __future__ import annotations

import hashlib
import os

import pandas as pd

from kg_common import (BIN_LABEL, EntityTable, bin_text, bin_value, clean_text,
                       finalize, slug)

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "epa_toxcast")
PROC = os.path.join(DATA_ROOT, "processed", "epa_toxcast")
KG = "epa_toxcast"

TOXCAST_DOI = "10.3389/ftox.2023.1275980"

MC5 = os.path.join(RAW, "mc5-6_winning_model_fits-flags_invitrodbv4_3_AUG2024.csv")
ANNOT = os.path.join(RAW, "assay_annotations_invitrodb_v4_3.xlsx")
TARGETS = os.path.join(RAW, "assay_target_mappings_invitrodb_v4_3.xlsx")

HIT_THRESHOLD = 0.9            # tcpl v4 continuous hitcall -> active
INACTIVE_KEEP = 0.047          # uniform keyed-hash sample of the 3.19M inactives
HASH_KEY = b"epa_toxcast"

AC50_EDGES = [0.01, 0.1, 1, 10, 100]          # micromolar, decades
TIMEPOINT_EDGES = [1, 6, 16, 24, 48, 72]      # hours

CHUNK = 500_000

# annotation column -> (relation_id, relation_text, class prefix, tail_type)
ASSAY_ANNOTATIONS = [
    ("organism", "measured_in_organism", "measured in organism", "", "Organism"),
    ("tissue", "measured_in_tissue", "measured in tissue", "tissue", "Class"),
    ("cell_short_name", "uses_cell_line", "uses cell line", "cell", "Class"),
    ("intended_target_family", "has_intended_target_family",
     "has intended target family", "target_family", "Class"),
    ("biological_process_target", "has_biological_process_target",
     "has biological process target", "bioprocess", "Class"),
    ("detection_technology_type", "uses_detection_technology",
     "uses detection technology", "detection", "Class"),
    ("assay_source_name", "from_assay_source", "from assay source", "source", "Class"),
]


def keep_inactive(m5id) -> bool:
    """Uniform, order-independent, reproducible membership test for the negatives."""
    h = hashlib.blake2b(str(m5id).encode(), key=HASH_KEY, digest_size=8).digest()
    return int.from_bytes(h, "big") % 1_000_000_000 < int(INACTIVE_KEEP * 1_000_000_000)


def build() -> dict:
    ents = EntityTable()
    rows: list[dict] = []
    seen: set[tuple[str, str, str]] = set()

    def add(h, r, t, ht, rt, tt, hty, tty, prov, domain=KG):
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
                         tail_type=tty, source_domain=domain, provenance=prov,
                         doi=TOXCAST_DOI))

    # ---------------------------------------------------------- 1. assay annotations
    ann = pd.read_excel(ANNOT, sheet_name="annotations_combined")
    ann = ann.drop_duplicates(subset=["aeid"])
    assay_ids: dict[str, str] = {}
    assay_txt: dict[int, str] = {}
    n_ann = 0
    # iterrows(), NOT itertuples(): several columns here contain dots
    # (assay_component_endpoint_name.x) and itertuples silently renames them to _N.
    for _, r in ann.iterrows():
        aeid = r["aeid"]
        if pd.isna(aeid):
            continue
        aeid = int(aeid)
        aid = f"assay:aeid_{aeid}"
        assay_ids[str(aeid)] = aid
        atxt = clean_text(r.get("assay_component_endpoint_name")) or f"aeid {aeid}"
        assay_txt[aeid] = atxt
        prov = f"{KG}#assay:{aeid}"

        for col, rel, reltxt, pref, tty in ASSAY_ANNOTATIONS:
            v = clean_text(r.get(col))
            if not v or v.lower() in ("nan", "none", "na", "-"):
                continue
            tid = ("spec:" + slug(v)) if not pref else f"class:{pref}_{slug(v)}"
            add(aid, rel, tid, atxt, reltxt, v, "Assay", tty, prov)
            n_ann += 1

        b = bin_value(r.get("timepoint_hr"), TIMEPOINT_EDGES)
        if b is not None:
            lo, hi = b
            add(aid, "has_timepoint_bin", f"bin:timepoint_{BIN_LABEL(lo, hi, '{:g}')}_hr",
                atxt, "has timepoint bin", bin_text(lo, hi, "hr", "{:g}"),
                "Assay", "Bin", prov)
            n_ann += 1
    ents.assert_injective(assay_ids, "invitrodb aeid -> assay: id")
    print(f"[build] annotated assay endpoints = {len(assay_ids):,}")

    # ------------------------------------------------------------- 2. gene targets
    tgt = pd.read_excel(TARGETS)
    n_gene = 0
    gene_ids: dict[str, str] = {}
    for _, r in tgt.iterrows():
        aeid, sym = r.get("aeid"), clean_text(r.get("official_symbol"))
        if pd.isna(aeid) or not sym or sym.lower() in ("nan", "none"):
            continue
        aeid = int(aeid)
        if aeid not in assay_txt:
            continue
        # Gene symbols are NOT unique across species: the mapping table carries
        # human ESR1, mouse Esr1 and zebrafish esr1 as three distinct targets, and
        # slugging alone folds all three onto "gene:esr1".  `assert_injective` caught
        # exactly that (41 collisions), so the NCBI taxon is part of the id.
        taxon = clean_text(r.get("ncbi_taxon_id")) or "unk"
        taxon = taxon.split(".")[0]
        gid = f"gene:{slug(sym)}_tax{slug(taxon)}"
        gene_ids[f"{sym}|{taxon}"] = gid
        full = clean_text(r.get("official_full_name")) or sym
        add(f"assay:aeid_{aeid}", "targets_gene", gid, assay_txt[aeid],
            "targets gene", full, "Assay", "Gene", f"{KG}#target:{aeid}:{sym}")
        n_gene += 1
    ents.assert_injective(gene_ids, "official gene symbol -> gene: id")

    # ---------------------------------------------------- 3. the screening results
    usecols = ["m5id", "aeid", "spid", "casn", "chnm", "dsstox_substance_id",
               "hitc", "ac50"]
    n_rows = n_active = n_inactive_kept = n_inactive_seen = n_ac50 = 0
    mol_ids: dict[str, str] = {}

    for ch in pd.read_csv(MC5, usecols=usecols, chunksize=CHUNK, low_memory=False):
        n_rows += len(ch)
        ch = ch[ch["dsstox_substance_id"].notna() & ch["aeid"].notna()
                & ch["m5id"].notna() & ch["hitc"].notna()]
        active = ch["hitc"] >= HIT_THRESHOLD
        n_inactive_seen += int((~active).sum())
        keep = active | (~active & ch["m5id"].map(keep_inactive))
        ch = ch[keep]

        for _, r in ch.iterrows():
            dtx = clean_text(r["dsstox_substance_id"])
            aeid = int(r["aeid"])
            if aeid not in assay_txt:
                continue
            mid = "mol:dtxsid_" + slug(dtx)
            mol_ids[dtx] = mid
            mtxt = clean_text(r["chnm"]) or dtx
            m5id = int(r["m5id"])
            eid = f"meas:tcpl_{m5id}"
            is_active = float(r["hitc"]) >= HIT_THRESHOLD
            etxt = f"{mtxt} in {assay_txt[aeid]}"
            prov = f"{KG}#mc5:{m5id}:aeid{aeid}:{clean_text(r['spid'])}"
            dom = f"{KG}/{'active' if is_active else 'inactive'}"

            add(mid, "has_assay_result", eid, mtxt, "has assay result", etxt,
                "Molecule", "Measurement", prov, dom)
            add(eid, "tested_in_assay", f"assay:aeid_{aeid}", etxt, "tested in assay",
                assay_txt[aeid], "Measurement", "Assay", prov, dom)
            add(eid, "has_activity_call",
                "class:active" if is_active else "class:inactive", etxt,
                "has activity call", "active" if is_active else "inactive",
                "Measurement", "Class", prov, dom)

            if is_active:
                n_active += 1
                b = bin_value(r["ac50"], AC50_EDGES)
                if b is not None:
                    lo, hi = b
                    add(eid, "has_ac50_bin",
                        f"bin:ac50_{BIN_LABEL(lo, hi, '{:g}')}_um", etxt,
                        "has ac50 bin", bin_text(lo, hi, "uM", "{:g}"),
                        "Measurement", "Bin", prov, dom)
                    n_ac50 += 1
            else:
                n_inactive_kept += 1
        print(f"  ... scanned {n_rows:,}  active {n_active:,}  inactive kept "
              f"{n_inactive_kept:,}  triples {len(rows):,}")

    ents.assert_injective(mol_ids, "DTXSID -> mol: id")

    return finalize(rows, ents, PROC, KG, extra=dict(
        n_results_in_source=n_rows, n_assay_endpoints=len(assay_ids),
        n_chemicals=len(mol_ids), n_active=n_active,
        n_inactive_in_source=n_inactive_seen, n_inactive_kept=n_inactive_kept,
        inactive_keep_fraction=INACTIVE_KEEP, n_ac50_bins=n_ac50,
        n_assay_annotation_edges=n_ann, n_gene_edges=n_gene))


if __name__ == "__main__":
    build()
