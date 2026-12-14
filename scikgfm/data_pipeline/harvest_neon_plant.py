"""Phase 0 -- NEON Plant Presence and Percent Cover (DP1.10058.001) harvest.

Source
------
NSF NEON data product : Plant presence and percent cover, DP1.10058.001
Landing / DOI         : https://data.neonscience.org/data-products/DP1.10058.001
                        product DOI 10.48443/zp67-s364 (resolves 200, 2026-07-22)
Native table used     : div_1m2Data (the "basic" package), field `percentCover` --
                        the quantitative 1 m^2 subplot cover estimates; the presence-only
                        div_10m2Data100m2Data table is NOT used (no cover value).
Sampling design       : plant cover estimated in six 1 m^2 subplots within 400 m^2 plots,
                        percent of subplot ground covered as viewed from above, at ~47
                        terrestrial sites across the USA, multiple bouts per year.

ACCESS NOTE -- the live NEON API is now login-walled (verified 2026-07-22)
-------------------------------------------------------------------------
As of 2026-06-30 NEON requires a user account / API token to DOWNLOAD data. The
metadata endpoint is still open:
    GET https://data.neonscience.org/api/v0/products/DP1.10058.001   -> 200 (47 sites)
but the file/download endpoint is not:
    GET https://data.neonscience.org/api/v0/data/DP1.10058.001/ABBY/2016-08
        -> {"error":{"status":403,"detail":"Access Denied"}}   (403, with or without UA)
and the neon-publication GCS bucket only serves per-object *signed* URLs minted after
auth (anonymous object GET -> 403, anonymous list -> 401). No NEON token is available in
this environment, so a live pull of the raw NEON API payload is BLOCKED.

We therefore build from a faithful, publicly-redistributable archive of the SAME
DP1.10058.001 records: the `genophenoenvo/neon-datasets` repository (MIT-licensed),
whose `plant_cover/curate_data.R` downloads DP1.10058.001 via `neonstore::neon_download`
and reads the `div_1m2Data-basic` table, keeping exactly these native NEON fields:
    uid, siteID, decimalLatitude, decimalLongitude, plotID, subplotID,
    endDate, scientificName, taxonRank (== "species"), percentCover
(renamed in the archive to: uid, lat, lon, sitename = siteID_plotID_subplotID,
 date = endDate, species = scientificName, canopy_cover = percentCover).
That archive is 293,078 records, 2013-2019, 39 sites -- real NEON observations, one row
per NEON `uid`. NO fabrication: every triple carries its originating NEON uid.

    archive CSV: https://raw.githubusercontent.com/genophenoenvo/neon-datasets/main/plant_cover/plant_cover.csv

LICENSE (VERIFIED LIVE, 2026-07-22)
-----------------------------------
NEON data product license, quoted verbatim from https://www.neonscience.org/usage-policies :
    "All data collected by NEON and provided as data products, with the exception of data
     related to rare, threatened, or endangered (RTE) species, are released under the
     Creative Commons Attribution 4.0 International license (CC BY 4.0)."
(Confirmed via NEON blog "Upcoming Required Logins and Data Licensing Updates": data moved
 from CC0 to CC BY 4.0 effective 2026-06-30.) The redistributed archive is additionally
 MIT-licensed (github.com/genophenoenvo/neon-datasets/LICENSE.md). Both permit
 redistribution of derived data with attribution -> harvest permitted (harvest conventions section 6).

WHAT THE TRIPLES ENCODE (target schema)
---------------------------------------
    obs:<uid>   --observed_taxon--> taxon:<species-slug>
    obs:<uid>   --at_site-------->  class:site/<NEON_code>
    obs:<uid>   --in_bout_year-->   year:<yyyy>
    obs:<uid>   --has_cover_bin-->  bin:percent_cover_*        (only when percentCover present)
    plot:<plotID> --at_site----->   class:site/<NEON_code>

Continuous value -> bins (harvest conventions section 3): percentCover is binned into QUARTILES.
The 25/50/75 percentiles of the observed percentCover distribution are 0.5 / 1 / 4 %,
giving four data-derived quartile bins (the distribution is heavily tied at 0.5%, so the
lowest bin holds >25% of records -- inherent to the discrete field, documented, not padded):
    Q1  cover <= 0.5%         bin:percent_cover_0_0p5_pct   "0-0.5% cover"
    Q2  0.5 < cover <= 1%     bin:percent_cover_0p5_1_pct   "0.5-1% cover"
    Q3  1   < cover <= 4%     bin:percent_cover_1_4_pct     "1-4% cover"
    Q4  4   < cover <= 100%   bin:percent_cover_4_100_pct   "4-100% cover"
No measurement-event reification is needed: each 1 m^2 record is itself the observation
event (obs:<uid>), and the cover value is unconditional given that event.

Size: ~293k observations -> ~1.17M triples, under the 2,000,000 per-KG cap (no subsampling).

IDs
---
    obs:<uid>                     (NEON record uid)
    taxon:<scientificName slug>   (name-slug; USDA/taxonID code not retained in this archive)
    class:site/<NEON site code>
    plot:<plotID slug>            (NEON plotID, e.g. dsny_017)
    year:<yyyy>
    bin:percent_cover_<lo>_<hi>_pct

Run:
    python data_pipeline/harvest_neon_plant.py
"""
from __future__ import annotations

import os
import re
import urllib.request

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "neon_plant")
PROC = os.path.join(DATA_ROOT, "processed", "neon_plant")

KG = "neon_plant"
SOURCE_DOMAIN = "neon_plant"
PRODUCT_DOI = "10.48443/zp67-s364"
TRIPLE_CAP = 2_000_000

ARCHIVE_URL = ("https://raw.githubusercontent.com/genophenoenvo/neon-datasets/"
               "main/plant_cover/plant_cover.csv")
CSV = os.path.join(RAW, "plant_cover.csv")

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi"]

_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-.]+")


def _clean(s) -> str:
    return _WS.sub(" ", str(s or "").strip())


def _slug(s) -> str:
    s = _WS.sub("_", _clean(s).lower())
    s = _IDBAD.sub("_", s)
    return re.sub(r"_+", "_", s).strip("_")


def _ensure_raw() -> None:
    os.makedirs(RAW, exist_ok=True)
    if not os.path.exists(CSV):
        print(f"[neon_plant] downloading archive {ARCHIVE_URL}")
        urllib.request.urlretrieve(ARCHIVE_URL, CSV)
    assert os.path.exists(CSV), "plant_cover.csv missing after download"


def _cover_bin(v: float):
    """Return (bin_id, bin_text) for a percentCover value, using data quartiles
    (25/50/75 pct = 0.5/1/4). Returns None for missing/invalid."""
    if v is None or pd.isna(v):
        return None
    if v <= 0.5:
        return "bin:percent_cover_0_0p5_pct", "0-0.5% cover"
    if v <= 1.0:
        return "bin:percent_cover_0p5_1_pct", "0.5-1% cover"
    if v <= 4.0:
        return "bin:percent_cover_1_4_pct", "1-4% cover"
    return "bin:percent_cover_4_100_pct", "4-100% cover"


def harvest_neon_plant() -> pd.DataFrame:
    _ensure_raw()
    df = pd.read_csv(CSV, dtype=str, keep_default_na=False, low_memory=False)
    assert len(df) > 0, "archive CSV is empty"
    df = df.sort_values("uid", kind="mergesort").reset_index(drop=True)
    print(f"[neon_plant] loaded {len(df):,} DP1.10058.001 1m2 cover records")
    print(f"[neon_plant] cap rule: kept all records (<= {TRIPLE_CAP:,} triples), no subsample")

    ent_text: dict[str, str] = {}
    ent_type: dict[str, str] = {}
    rel_text: dict[str, str] = {}
    rows: list[tuple] = []

    def node(eid: str, text: str, etype: str) -> str:
        if eid not in ent_text:
            ent_text[eid] = _clean(text) or eid
            ent_type[eid] = etype
        return eid

    def add(h, r, t, rtx, ht, tt, prov, year="", doi=PRODUCT_DOI):
        rel_text.setdefault(r, rtx)
        rows.append((h, r, t, ent_text[h], rtx, ent_text[t], ht, tt,
                     SOURCE_DOMAIN, prov, year, doi))

    seen_plot_site: set[str] = set()
    n_cover = n_nocover = 0

    for rec in df.itertuples(index=False):
        uid = _clean(rec.uid)
        if not uid:
            continue
        # sitename = siteID_plotID_subplotID, e.g. "DSNY_DSNY_017_32.4.1"
        parts = _clean(rec.sitename).split("_")
        if len(parts) != 4:
            continue
        site_code = parts[0]
        plot_id = f"{parts[1]}_{parts[2]}"      # NEON plotID, e.g. DSNY_017
        species = _clean(rec.species)
        if not species:
            continue
        year = _clean(rec.date)[:4]
        year_out = year if re.fullmatch(r"\d{4}", year) else ""

        oid = node(f"obs:{uid}", f"1m2 cover record {uid[:8]}", "Observation")
        prov_o = f"neon_plant#uid/{uid}"

        # observation -> taxon
        tid = node(f"taxon:{_slug(species)}", species, "Taxon")
        add(oid, "observed_taxon", tid, "observed taxon",
            "Observation", "Taxon", prov_o, year_out)

        # observation -> site
        sid = node(f"class:site/{site_code}", site_code, "Site")
        add(oid, "at_site", sid, "at site",
            "Observation", "Site", prov_o, year_out)

        # observation -> year
        if year_out:
            yid = node(f"year:{year_out}", year_out, "Year")
            add(oid, "in_bout_year", yid, "in bout year",
                "Observation", "Year", prov_o, year_out)

        # observation -> cover bin
        cov = _clean(rec.canopy_cover)
        try:
            covf = float(cov) if cov != "" else None
        except ValueError:
            covf = None
        cb = _cover_bin(covf)
        if cb is not None:
            bid = node(cb[0], cb[1], "Bin")
            add(oid, "has_cover_bin", bid, "has cover bin",
                "Observation", "Bin", prov_o, year_out)
            n_cover += 1
        else:
            n_nocover += 1

        # plot -> site (once per plot)
        pid = node(f"plot:{_slug(plot_id)}", plot_id, "Plot")
        pkey = f"{pid}|{sid}"
        if pkey not in seen_plot_site:
            seen_plot_site.add(pkey)
            add(pid, "at_site", sid, "at site",
                "Plot", "Site", f"neon_plant#plot/{plot_id}", "")

    triples = pd.DataFrame(rows, columns=COLS)
    triples = triples[triples.head_id != triples.tail_id]
    triples = triples.drop_duplicates(
        subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    # normalize year column to nullable int
    triples["year"] = pd.to_numeric(triples["year"], errors="coerce").astype("Int64")
    assert len(triples) <= TRIPLE_CAP, f"exceeds cap: {len(triples):,}"

    used = set(triples.head_id) | set(triples.tail_id)
    ents = pd.DataFrame([(e, ent_text[e], ent_type[e]) for e in sorted(used)],
                        columns=["id", "text", "type"])
    rels = pd.DataFrame(sorted(rel_text.items()),
                        columns=["relation_id", "relation_text"])
    rels = rels[rels.relation_id.isin(set(triples.relation_id))].reset_index(drop=True)

    os.makedirs(PROC, exist_ok=True)
    triples.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[neon_plant] {len(triples):,} triples | {len(ents):,} entities | "
          f"{len(rels)} relations | cover-binned {n_cover:,} / no-cover {n_nocover:,}")
    for r, n in triples.relation_id.value_counts().items():
        print(f"    {r:18s} {n:,}")
    for t, n in ents['type'].value_counts().items():
        print(f"    type {t:12s} {n:,}")
    return triples


if __name__ == "__main__":
    harvest_neon_plant()
