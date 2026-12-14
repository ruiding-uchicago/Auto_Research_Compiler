"""Phase 0 harvest — NOAA/NCEI Storm Events Database KG (id="noaa_storm").

Source
------
NOAA National Centers for Environmental Information (NCEI), Storm Events Database.
  Bulk CSV : https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/
             StormEvents_details-ftp_v1.0_dYYYY_cYYYYMMDD.csv.gz  (one file per year)
  Landing  : https://www.ncei.noaa.gov/stormevents/
  License  : US Government work product -> US public domain (17 U.S.C. 105).
             NCEI open-data policy; no access or use constraints on the bulk FTP
             csvfiles directory. Redistribution of derived data is permitted.
  Retrieved: 2026-07-22

Coverage / cap (the full DB is 1.7M+ events back to 1950)
---------------------------------------------------------
RESTRICTED to the recent decade 2014-2023 (10 yearly files, 629,141 events, all
54 event types).  A faithful conversion of the decade is ~2.84M triples, over the
~2M per-KG cap, so events are subsampled DETERMINISTICALLY by a uniform stride
over EVENT_ID-sorted records (every k-th event, k the smallest integer keeping
the total <= 1,900,000; empirically k=2 -> 314,571 events, ~1.42M triples).
A uniform stride -- not a head slice -- keeps all years and event types represented.

What the triples encode (5 relations, all unconditional per-event attributes;
no measurement reification needed -- each event IS the observation)
------------------------------------------------------------------------------
  storm:<event_id> --has_type-->           class:stormtype/<slug>   (EVENT_TYPE)
  storm:<event_id> --occurred_in_state-->  class:state/<slug>       (STATE)
  storm:<event_id> --occurred_in_month-->  class:month/<slug>       (MONTH_NAME)
  storm:<event_id> --has_magnitude_bin-->  bin:magnitude_...        (MAGNITUDE, when present)
  storm:<event_id> --caused_deaths_bin-->  bin:deaths_...           (DEATHS_DIRECT+DEATHS_INDIRECT)

Binning (quantiles over the FULL 2014-2023 decade distribution, computed before
the stride so the bins describe the population, not the sample)
------------------------------------------------------------------------------
MAGNITUDE carries two incompatible unit families, binned separately:
  * wind (MAGNITUDE_TYPE EG/ES/MG/MS + all non-hail magnitudes; unit = knots):
    quartiles at [50, 52, 55] kts ->
      4-50 kts | 50-52 kts | 52-55 kts | 55-173 kts        (4 bins)
  * hail (EVENT_TYPE contains "Hail"; unit = inches):
    quartile edges [1.0, 1.0, 1.5] are degenerate (Q1==Q2==1.0 in), so after
    dedup 3 bins remain ->
      0.13-1.0 in | 1.0-1.5 in | 1.5-6.42 in               (3 bins)
DEATHS (direct + indirect) is zero-inflated (99.2% of events kill nobody), so
plain quartiles are all-zero and meaningless.  Zero is pinned to its own bin and
the nonzero tail is split at its empirical quantiles (75% of fatal events kill
exactly 1):
      0 deaths | 1 death | 2-4 deaths | 5 or more deaths   (4 bins)

Entity types
------------
  StormEvent  storm:<event_id>            e.g. storm:503953
  StormType   class:stormtype/<slug>      e.g. class:stormtype/thunderstorm_wind
  State       class:state/<slug>          e.g. class:state/new_hampshire
  Month       class:month/<slug>          e.g. class:month/february
  Bin         bin:...                     e.g. bin:magnitude_wind_50_52_kts

provenance = "noaa_storm#<EVENT_ID>" ;  year = event YEAR (int) ;  doi = ""
(the bulk CSV distribution carries no DOI -- never fabricated).

Additive contract: writes only under data/{raw,processed}/noaa_storm/.

Run:
    python -m data_pipeline.harvest_noaa_storm
"""
from __future__ import annotations

import glob
import os
import re
import urllib.request

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "noaa_storm")
PROC = os.path.join(DATA_ROOT, "processed", "noaa_storm")

_BASE = "https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/"
# Exact filenames as listed in the FTP directory on 2026-07-22 (the cYYYYMMDD
# suffix is NCEI's file-creation date and changes when they re-publish a year).
_FILES = [
    "StormEvents_details-ftp_v1.0_d2014_c20260323.csv.gz",
    "StormEvents_details-ftp_v1.0_d2015_c20260323.csv.gz",
    "StormEvents_details-ftp_v1.0_d2016_c20260323.csv.gz",
    "StormEvents_details-ftp_v1.0_d2017_c20260519.csv.gz",
    "StormEvents_details-ftp_v1.0_d2018_c20260323.csv.gz",
    "StormEvents_details-ftp_v1.0_d2019_c20260323.csv.gz",
    "StormEvents_details-ftp_v1.0_d2020_c20260323.csv.gz",
    "StormEvents_details-ftp_v1.0_d2021_c20260323.csv.gz",
    "StormEvents_details-ftp_v1.0_d2022_c20260625.csv.gz",
    "StormEvents_details-ftp_v1.0_d2023_c20260323.csv.gz",
]

SOURCE_DOMAIN = "noaa_storm"
DATASET_DOI = ""            # the bulk CSV distribution has no DOI
TRIPLE_CAP = 1_900_000

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi"]

RELATIONS = {
    "has_type":           "has type",
    "occurred_in_state":  "occurred in state",
    "occurred_in_month":  "occurred in month",
    "has_magnitude_bin":  "has magnitude bin",
    "caused_deaths_bin":  "caused deaths bin",
}

_USECOLS = ["EVENT_ID", "EVENT_TYPE", "STATE", "YEAR", "MONTH_NAME", "CZ_NAME",
            "MAGNITUDE", "DEATHS_DIRECT", "DEATHS_INDIRECT"]


# ---------------------------------------------------------------- download
def _ensure_raw() -> list[str]:
    os.makedirs(RAW, exist_ok=True)
    paths = []
    for fname in _FILES:
        p = os.path.join(RAW, fname)
        if not os.path.exists(p):
            url = _BASE + fname
            print(f"[noaa_storm] downloading {url}")
            tmp = p + ".part"
            urllib.request.urlretrieve(url, tmp)
            os.replace(tmp, p)
        paths.append(p)
    return paths


# ---------------------------------------------------------------- normalisation
_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-./]+")


def _clean(s) -> str:
    return _WS.sub(" ", str(s or "").strip())


def _slug(s: str) -> str:
    s = _clean(s).lower()
    s = _WS.sub("_", s)
    s = _IDBAD.sub("_", s)
    return re.sub(r"_+", "_", s).strip("_")


def _fmt(x: float) -> str:
    """Bin-edge label: int when whole, else short float ('50', '1.5', '0.13')."""
    return str(int(x)) if float(x) == int(x) else f"{float(x):g}"


# ---------------------------------------------------------------- deaths bins
# Zero-inflated: 0 pinned; nonzero split at empirical quantiles (see docstring).
_DEATH_BINS = [
    # (predicate on total deaths, bin id, bin text)
    (lambda d: d == 0,          "bin:deaths_0",      "0 deaths"),
    (lambda d: d == 1,          "bin:deaths_1",      "1 death"),
    (lambda d: 2 <= d <= 4,     "bin:deaths_2_4",    "2-4 deaths"),
    (lambda d: d >= 5,          "bin:deaths_5_plus", "5 or more deaths"),
]


def _death_bin(d: int) -> tuple[str, str]:
    for pred, bid, txt in _DEATH_BINS:
        if pred(d):
            return bid, txt
    raise ValueError(d)


# ---------------------------------------------------------------- build
def harvest_noaa_storm() -> pd.DataFrame:
    paths = _ensure_raw()
    dfs = []
    for p in paths:
        d = pd.read_csv(p, usecols=_USECOLS, dtype=str, keep_default_na=False)
        dfs.append(d)
        print(f"[noaa_storm] {os.path.basename(p)}: {len(d):,} events")
    df = pd.concat(dfs, ignore_index=True)
    print(f"[noaa_storm] decade 2014-2023 total: {len(df):,} events")

    df["EVENT_ID"] = df["EVENT_ID"].map(_clean)
    assert (df["EVENT_ID"] != "").all(), "blank EVENT_ID"
    # EVENT_ID is the DB primary key; sort on it (numeric) for a deterministic
    # stride order and prove the id map is injective.
    df["_eid_num"] = pd.to_numeric(df["EVENT_ID"], errors="raise")
    df = df.sort_values("_eid_num", kind="mergesort").reset_index(drop=True)
    assert df["EVENT_ID"].nunique() == len(df), \
        "EVENT_ID not unique -- event nodes would silently merge"

    # ---- magnitude parsing: two unit families ----------------------------
    mag = pd.to_numeric(df["MAGNITUDE"].replace("", np.nan), errors="coerce")
    is_hail = df["EVENT_TYPE"].str.contains("Hail", case=False)
    wind_mag = mag.where(mag.notna() & ~is_hail)   # knots
    hail_mag = mag.where(mag.notna() & is_hail)    # inches

    # Quartile edges over the FULL decade distribution (before the stride).
    def _edges(s: pd.Series, name: str) -> list[float]:
        v = s.dropna()
        e = list(np.percentile(v, [0, 25, 50, 75, 100]))
        e = sorted(set(round(x, 2) for x in e))    # dedup degenerate quartiles
        print(f"[noaa_storm] {name} n={len(v):,} quartile edges -> {e}")
        return e

    wind_edges = _edges(wind_mag, "wind magnitude (kts)")
    hail_edges = _edges(hail_mag, "hail magnitude (in)")

    def _bin_series(s: pd.Series, edges: list[float], fam: str, unit: str,
                    unit_txt: str) -> tuple[pd.Series, dict[str, str]]:
        ids = [f"bin:magnitude_{fam}_{_fmt(lo)}_{_fmt(hi)}_{unit}"
               for lo, hi in zip(edges, edges[1:])]
        texts = {i: f"{_fmt(lo)}-{_fmt(hi)} {unit_txt}"
                 for i, (lo, hi) in zip(ids, zip(edges, edges[1:]))}
        binned = pd.cut(s, bins=edges, labels=ids, include_lowest=True)
        return binned.astype(object), texts

    wind_bin, wind_txt = _bin_series(wind_mag, wind_edges, "wind", "kts", "kts")
    hail_bin, hail_txt = _bin_series(hail_mag, hail_edges, "hail", "in", "in")
    mag_bin = wind_bin.where(wind_bin.notna(), hail_bin)
    bin_texts = {**wind_txt, **hail_txt}

    # ---- deaths ----------------------------------------------------------
    deaths = (pd.to_numeric(df["DEATHS_DIRECT"], errors="coerce").fillna(0)
              + pd.to_numeric(df["DEATHS_INDIRECT"], errors="coerce").fillna(0)
              ).astype(int)

    # ---- per-event triple emission ---------------------------------------
    ent_text: dict[str, str] = {}
    ent_type: dict[str, str] = {}

    def ent(eid: str, text: str, etype: str) -> str:
        if eid not in ent_text:
            ent_text[eid] = text
            ent_type[eid] = etype
        return eid

    recs = df.to_dict("records")
    mag_bin_l = mag_bin.tolist()
    deaths_l = deaths.tolist()

    def _per_event(i: int) -> list[tuple]:
        rec = recs[i]
        out: list[tuple] = []
        sid = f"storm:{rec['EVENT_ID']}"
        etype = _clean(rec["EVENT_TYPE"])
        state = _clean(rec["STATE"]).title()
        month = _clean(rec["MONTH_NAME"])
        if etype:
            t = ent(f"class:stormtype/{_slug(etype)}", etype, "StormType")
            out.append((sid, "has_type", t, "StormEvent", "StormType"))
        if state:
            t = ent(f"class:state/{_slug(state)}", state, "State")
            out.append((sid, "occurred_in_state", t, "StormEvent", "State"))
        if month:
            t = ent(f"class:month/{_slug(month)}", month, "Month")
            out.append((sid, "occurred_in_month", t, "StormEvent", "Month"))
        mb = mag_bin_l[i]
        if isinstance(mb, str):
            t = ent(mb, bin_texts[mb], "Bin")
            out.append((sid, "has_magnitude_bin", t, "StormEvent", "Bin"))
        bid, btxt = _death_bin(deaths_l[i])
        t = ent(bid, btxt, "Bin")
        out.append((sid, "caused_deaths_bin", t, "StormEvent", "Bin"))
        return out

    # ---- pass 1: exact counts, pick the stride ---------------------------
    counts = [len(_per_event(i)) for i in range(len(recs))]
    total_all = sum(counts)
    stride = 1
    while sum(counts[::stride]) > TRIPLE_CAP:
        stride += 1
    kept_idx = list(range(0, len(recs), stride))
    print(f"[noaa_storm] full decade = {total_all:,} triples; stride={stride} "
          f"keeps {len(kept_idx):,}/{len(recs):,} events -> "
          f"{sum(counts[::stride]):,} triples (cap {TRIPLE_CAP:,})")

    # entity tables were populated by the count pass over ALL events; reset so
    # only entities of the RETAINED events are registered.
    ent_text.clear()
    ent_type.clear()

    # ---- pass 2: emit ----------------------------------------------------
    rows: list[tuple] = []
    for i in kept_idx:
        rec = recs[i]
        sid = f"storm:{rec['EVENT_ID']}"
        etxt = _clean(rec["EVENT_TYPE"]) or "Storm event"
        loc = _clean(rec["CZ_NAME"]).title()
        st = _clean(rec["STATE"]).title()
        where = ", ".join(x for x in (loc, st) if x)
        label = f"{etxt}, {where}, {rec['YEAR']}" if where else f"{etxt}, {rec['YEAR']}"
        ent(sid, label, "StormEvent")
        prov = f"noaa_storm#{rec['EVENT_ID']}"
        year = int(rec["YEAR"])
        for (h, r, t, ht, tt) in _per_event(i):
            rows.append((h, r, t, ent_text[h], RELATIONS[r], ent_text[t],
                         ht, tt, SOURCE_DOMAIN, prov, year, DATASET_DOI))

    triples = pd.DataFrame(rows, columns=COLS)
    triples["year"] = triples["year"].astype("int64")
    before = len(triples)
    triples = triples.drop_duplicates().reset_index(drop=True)
    assert before == len(triples), "unexpected duplicate rows"
    assert len(triples) <= 2_000_000, "over the 2M cap"

    used = set(triples.head_id) | set(triples.tail_id)
    ents = pd.DataFrame([(e, ent_text[e], ent_type[e]) for e in sorted(used)],
                        columns=["id", "text", "type"])
    rels = pd.DataFrame([(r, t) for r, t in RELATIONS.items()
                         if r in set(triples.relation_id)],
                        columns=["relation_id", "relation_text"])

    os.makedirs(PROC, exist_ok=True)
    triples.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[noaa_storm] {len(triples):,} triples | {len(ents):,} entities | "
          f"{len(rels)} relations")
    print("  triples by relation:")
    for r, n in triples.relation_id.value_counts().items():
        print(f"    {r:22s} {n:,}")
    print("  entities by type:")
    for t, n in ents["type"].value_counts().items():
        print(f"    {t:12s} {n:,}")
    print("  magnitude bin distribution:")
    for b, n in triples.loc[triples.relation_id == "has_magnitude_bin",
                            "tail_id"].value_counts().sort_index().items():
        print(f"    {b}  {n:,}")
    print("  deaths bin distribution:")
    for b, n in triples.loc[triples.relation_id == "caused_deaths_bin",
                            "tail_id"].value_counts().sort_index().items():
        print(f"    {b}  {n:,}")
    print("  years kept:", sorted(triples.year.unique().tolist()))
    return triples


if __name__ == "__main__":
    harvest_noaa_storm()
