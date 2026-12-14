"""Phase 0 harvest — NHTSA FARS fatal-crash KG (id="fars").

Source
------
NHTSA Fatality Analysis Reporting System (FARS), yearly National CSV bundles:
  Landing  : https://www.nhtsa.gov/file-downloads?p=nhtsa/downloads/FARS/
  Files    : https://static.nhtsa.gov/nhtsa/downloads/FARS/<YYYY>/National/FARS<YYYY>NationalCSV.zip
             (members ACCIDENT.csv / VEHICLE.csv / PERSON.csv; naming case and
              zip-internal folder vary by year — matched case-insensitively by basename)
  License  : US Government work product (NHTSA, US DOT). FARS data are produced by a
             US Federal agency and are not subject to copyright in the United States
             (17 U.S.C. § 105) — public domain; redistribution of derived data permitted.
  Scale    : ~30k-40k fatal crashes / ~45k-61k vehicles / ~74k-96k persons per year.
  Retrieved: 2026-07-23
  Domain   : transport-safety epidemiology.

Decade & cap rule (deterministic, documented)
---------------------------------------------
The harvest is restricted to the fixed decade 2013-2022. A full decade yields
~3.3M triples, above the corpus per-KG cap of 2M, so the cap is applied by
KEEPING WHOLE YEARS, newest first: triples are built for every year, then the
maximal suffix of most recent consecutive years whose cumulative triple count
is <= 2,000,000 is kept. No row-level subsampling — the kept years are complete.
The kept years are logged at run time and stamped into the per-row `year` column.

What the triples encode (all categorical; join key ST_CASE within year)
-----------------------------------------------------------------------
  crash:<st_case>_<year>   --involved_vehicle-->        vehicle:<st_case>_<year>_<veh_no>
  person:<..._per_no>      --occupant_of-->             vehicle:<st_case>_<year>_<veh_no>
  person:<..._per_no>      --involved_in-->             crash:<st_case>_<year>
  crash:<st_case>_<year>   --occurred_under_condition--> class:condition/weather_<slug>
  crash:<st_case>_<year>   --occurred_under_condition--> class:condition/light_<slug>
  crash:<st_case>_<year>   --in_state-->                class:state/<slug>
  person (driver only)     --has_impairment-->          class:impairment/{alcohol,drugs}

Modelling decisions
-------------------
* IDs: ST_CASE is unique only within a year, so year is baked into crash /
  vehicle / person ids. Person key is (ST_CASE, VEH_NO, PER_NO) — verified
  unique; non-motorists carry VEH_NO=0.
* occupant_of is emitted only for PER_TYP in {1 driver, 2 passenger, 9 unknown
  occupant} whose (ST_CASE, VEH_NO) exists in VEHICLE.csv (in-transport
  vehicles). Occupants of not-in-transport (parked/working) vehicles have no
  vehicle node and get only involved_in.
* involved_in is emitted for every person record, including pedestrians and
  cyclists.
* Conditions: WEATHER and LGT_COND codes are mapped through fixed dictionaries
  (codes verified stable 2013-2022). "Not Reported" (weather 98, light 8) and
  "Unknown" (weather 99, light 9) are skipped — no triple asserted.
* has_impairment uses the police-reported involvement flags DRINKING==1 →
  class:impairment/alcohol and DRUGS==1 → class:impairment/drugs, drivers
  (PER_TYP==1) only. These are officer-reported involvement, NOT chemical test
  results. Codes 0/8/9 (no / not reported / unknown) assert nothing.
* All values are categorical — no continuous binning needed. No measurement
  reification: weather/light are unconditional attributes of the crash event.
* STATE: FIPS code → name map is derived from the STATENAME column of years
  that ship it (2016+) and applied to earlier years (codes are FIPS, stable).
* year column = crash year (genuine); doi = "" (FARS has no dataset DOI).

Outputs (additive; writes only under data/{raw,processed}/fars/):
  data/processed/fars/triples.parquet
  data/processed/fars/entities.tsv
  data/processed/fars/relations.tsv

Run:
    python -m data_pipeline.harvest_fars
"""
from __future__ import annotations

import io
import os
import re
import urllib.request
import zipfile

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "fars")
PROC = os.path.join(DATA_ROOT, "processed", "fars")

SOURCE_DOMAIN = "fars"
DECADE = list(range(2013, 2023))          # fixed decade 2013-2022
TRIPLE_CAP = 2_000_000                    # corpus per-KG cap

_URL = ("https://static.nhtsa.gov/nhtsa/downloads/FARS/{y}/National/"
        "FARS{y}NationalCSV.zip")

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi"]

RELATIONS = {
    "involved_vehicle": "involved vehicle",
    "occupant_of": "occupant of",
    "involved_in": "involved in",
    "occurred_under_condition": "occurred under condition",
    "in_state": "in state",
    "has_impairment": "has impairment",
}

# ---- FARS code dictionaries (verified stable across 2013-2022 CSVs) --------
WEATHER = {  # code -> (slug, text); 98 Not Reported / 99 Unknown are skipped
    1: ("clear", "clear weather"),
    2: ("rain", "rain"),
    3: ("sleet_or_hail", "sleet or hail"),
    4: ("snow", "snow"),
    5: ("fog_smog_smoke", "fog, smog or smoke"),
    6: ("severe_crosswinds", "severe crosswinds"),
    7: ("blowing_sand_soil_dirt", "blowing sand, soil or dirt"),
    8: ("other_weather", "other weather condition"),
    10: ("cloudy", "cloudy weather"),
    11: ("blowing_snow", "blowing snow"),
    12: ("freezing_rain_or_drizzle", "freezing rain or drizzle"),
}
LIGHT = {  # code -> (slug, text); 8 Not Reported / 9 Unknown are skipped
    1: ("daylight", "daylight"),
    2: ("dark_not_lighted", "dark, not lighted"),
    3: ("dark_lighted", "dark, lighted"),
    4: ("dawn", "dawn"),
    5: ("dusk", "dusk"),
    6: ("dark_unknown_lighting", "dark, unknown lighting"),
    7: ("other_light", "other light condition"),
}
PER_TYP_SHORT = {  # short surface label for the person entity text
    1: "driver", 2: "passenger", 3: "occupant of parked vehicle",
    4: "occupant of non-motor transport device", 5: "pedestrian",
    6: "bicyclist", 7: "other cyclist", 8: "person on personal conveyance",
    9: "unknown occupant", 10: "person in or on a building",
    19: "unknown non-motorist",
}

_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-.]+")


def _slug(s: str) -> str:
    s = _WS.sub("_", str(s).strip().lower())
    s = _IDBAD.sub("_", s)
    return re.sub(r"_+", "_", s).strip("_")


# ---------------------------------------------------------------------------
# Download / extract
# ---------------------------------------------------------------------------
def _ensure_zip(year: int) -> str:
    os.makedirs(RAW, exist_ok=True)
    dst = os.path.join(RAW, f"FARS{year}NationalCSV.zip")
    if os.path.exists(dst):
        return dst
    url = _URL.format(y=year)
    print(f"[fars] downloading {url}")
    tmp = dst + ".part"
    urllib.request.urlretrieve(url, tmp)
    os.replace(tmp, dst)
    return dst


def _read_member(zpath: str, kind: str) -> pd.DataFrame:
    """Read ACCIDENT/VEHICLE/PERSON csv from the yearly zip.

    Member naming varies by year (case, zip-internal folder), so match the
    basename case-insensitively and EXACTLY (avoids vehiclesf.csv/personrf.csv).
    """
    with zipfile.ZipFile(zpath) as z:
        cands = [n for n in z.namelist()
                 if os.path.basename(n).lower() == f"{kind}.csv"]
        assert len(cands) == 1, f"{zpath}: expected 1 {kind}.csv, got {cands}"
        with z.open(cands[0]) as f:
            df = pd.read_csv(io.BytesIO(f.read()), encoding="latin-1",
                             low_memory=False)
    # 2022 files carry a UTF-8 BOM on the first column name
    df.columns = [c.replace("﻿", "").replace("ï»¿", "").upper()
                  for c in df.columns]
    return df


# ---------------------------------------------------------------------------
# Per-year triple builder (vectorized)
# ---------------------------------------------------------------------------
def _year_triples(year: int, state_names: dict[int, str]) -> pd.DataFrame:
    zpath = _ensure_zip(year)
    acc = _read_member(zpath, "accident")
    veh = _read_member(zpath, "vehicle")
    per = _read_member(zpath, "person")

    for col in ("ST_CASE", "STATE", "WEATHER", "LGT_COND"):
        assert col in acc.columns, f"{year} accident missing {col}"
    for col in ("ST_CASE", "VEH_NO"):
        assert col in veh.columns, f"{year} vehicle missing {col}"
    for col in ("ST_CASE", "VEH_NO", "PER_NO", "PER_TYP", "DRINKING", "DRUGS"):
        assert col in per.columns, f"{year} person missing {col}"
    assert not acc.duplicated("ST_CASE").any()
    assert not veh.duplicated(["ST_CASE", "VEH_NO"]).any()
    assert not per.duplicated(["ST_CASE", "VEH_NO", "PER_NO"]).any()

    # learn / verify the FIPS state-code -> name map
    if "STATENAME" in acc.columns:
        for c, n in zip(acc["STATE"], acc["STATENAME"]):
            state_names.setdefault(int(c), str(n).strip())
    missing = set(acc["STATE"].astype(int)) - set(state_names)
    assert not missing, f"{year}: no state name for FIPS codes {sorted(missing)}"

    # ---- entity id / text columns -----------------------------------------
    acc = acc.copy()
    acc["crash_id"] = ("crash:" + acc.ST_CASE.astype(str) + f"_{year}")
    acc["state_nm"] = acc.STATE.astype(int).map(state_names)
    acc["crash_tx"] = (f"fatal crash {year}-" + acc.ST_CASE.astype(str)
                       + " (" + acc.state_nm + ")")
    crash_ids = dict(zip(acc.ST_CASE, acc.crash_id))
    crash_txs = dict(zip(acc.ST_CASE, acc.crash_tx))

    veh = veh.copy()
    veh["veh_id"] = ("vehicle:" + veh.ST_CASE.astype(str) + f"_{year}_"
                     + veh.VEH_NO.astype(str))
    veh["veh_tx"] = ("vehicle " + veh.VEH_NO.astype(str) + f" in crash {year}-"
                     + veh.ST_CASE.astype(str))
    veh_ids = dict(zip(zip(veh.ST_CASE, veh.VEH_NO), veh.veh_id))
    veh_txs = dict(zip(zip(veh.ST_CASE, veh.VEH_NO), veh.veh_tx))

    per = per.copy()
    per["per_id"] = ("person:" + per.ST_CASE.astype(str) + f"_{year}_"
                     + per.VEH_NO.astype(str) + "_" + per.PER_NO.astype(str))
    per["per_tx"] = (per.PER_TYP.astype(int).map(PER_TYP_SHORT)
                     .fillna("person").astype(str)
                     + f" in crash {year}-" + per.ST_CASE.astype(str))

    prov_acc = "fars#" + acc.ST_CASE.astype(str) + f"_{year}"
    prov_of = lambda s: "fars#" + s.astype(str) + f"_{year}"  # noqa: E731

    parts: list[pd.DataFrame] = []

    def emit(h, r, t, htx, ttx, hty, tty, prov):
        parts.append(pd.DataFrame({
            "head_id": h, "relation_id": r, "tail_id": t,
            "head_text": htx, "relation_text": RELATIONS[r], "tail_text": ttx,
            "head_type": hty, "tail_type": tty,
            "source_domain": SOURCE_DOMAIN, "provenance": prov,
        }))

    # 1. crash --involved_vehicle--> vehicle
    emit(veh.ST_CASE.map(crash_ids), "involved_vehicle", veh.veh_id,
         veh.ST_CASE.map(crash_txs), veh.veh_tx, "Crash", "Vehicle",
         prov_of(veh.ST_CASE))

    # 2. person --occupant_of--> vehicle  (in-transport occupants only)
    occ = per[(per.VEH_NO > 0) & (per.PER_TYP.isin([1, 2, 9]))].copy()
    occ["vkey"] = list(zip(occ.ST_CASE, occ.VEH_NO))
    occ = occ[occ.vkey.isin(veh_ids)]
    emit(occ.per_id, "occupant_of", occ.vkey.map(veh_ids),
         occ.per_tx, occ.vkey.map(veh_txs), "Person", "Vehicle",
         prov_of(occ.ST_CASE))

    # 3. person --involved_in--> crash  (every person incl. non-motorists)
    emit(per.per_id, "involved_in", per.ST_CASE.map(crash_ids),
         per.per_tx, per.ST_CASE.map(crash_txs), "Person", "Crash",
         prov_of(per.ST_CASE))

    # 4. crash --occurred_under_condition--> weather / light condition
    for codemap, col, facet in ((WEATHER, "WEATHER", "weather"),
                                (LIGHT, "LGT_COND", "light")):
        known = acc[acc[col].astype(int).isin(codemap)]
        slugs = known[col].astype(int).map(lambda c: codemap[c][0])
        texts = known[col].astype(int).map(lambda c: codemap[c][1])
        emit(known.crash_id, "occurred_under_condition",
             "class:condition/" + facet + "_" + slugs,
             known.crash_tx, texts, "Crash", "Class", prov_of(known.ST_CASE))

    # 5. crash --in_state--> state
    emit(acc.crash_id, "in_state",
         "class:state/" + acc.state_nm.map(_slug),
         acc.crash_tx, acc.state_nm, "Crash", "Class", prov_acc)

    # 6. driver --has_impairment--> alcohol / drugs (police-reported flags)
    drv = per[per.PER_TYP == 1]
    for flag, slug, text in (("DRINKING", "alcohol", "alcohol involvement"),
                             ("DRUGS", "drugs", "drug involvement")):
        pos = drv[drv[flag].astype(int) == 1]
        emit(pos.per_id, "has_impairment", f"class:impairment/{slug}",
             pos.per_tx, text, "Person", "Class", prov_of(pos.ST_CASE))

    t = pd.concat(parts, ignore_index=True)
    t["year"] = year
    t["doi"] = ""
    print(f"[fars] {year}: crashes={len(acc):,} vehicles={len(veh):,} "
          f"persons={len(per):,} -> triples={len(t):,}")
    return t


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def harvest_fars() -> pd.DataFrame:
    state_names: dict[int, str] = {}
    by_year: dict[int, pd.DataFrame] = {}
    # newest first so STATENAME-bearing years populate the map before 2013-2015
    for y in sorted(DECADE, reverse=True):
        by_year[y] = _year_triples(y, state_names)

    # ---- cap: keep whole years, newest first, cumulative <= TRIPLE_CAP ----
    kept, total = [], 0
    for y in sorted(DECADE, reverse=True):
        n = len(by_year[y])
        if total + n > TRIPLE_CAP:
            break
        kept.append(y)
        total += n
    kept = sorted(kept)
    dropped = [y for y in DECADE if y not in kept]
    print(f"[fars] cap rule: kept years {kept} ({total:,} triples <= "
          f"{TRIPLE_CAP:,}); dropped {dropped} to honor the per-KG cap")

    t = pd.concat([by_year[y] for y in kept], ignore_index=True)[COLS]
    t["year"] = t["year"].astype("Int64")

    before = len(t)
    t = t[t.head_id != t.tail_id]
    t = t.drop_duplicates().reset_index(drop=True)
    if len(t) != before:
        print(f"[fars] dropped {before - len(t):,} self-loop/duplicate rows")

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

    print(f"[fars] FINAL: {len(t):,} triples | {len(ents):,} entities | "
          f"{len(rels)} relations | years {kept[0]}-{kept[-1]}")
    print("  by relation:")
    for r, n in t.relation_id.value_counts().items():
        print(f"    {r:28s} {n:,}")
    print("  entities by type:")
    for ty, n in ents["type"].value_counts().items():
        print(f"    {ty:10s} {n:,}")
    return t


if __name__ == "__main__":
    harvest_fars()
