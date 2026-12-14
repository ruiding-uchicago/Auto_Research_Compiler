"""Phase 0 -- NOAA/NCEI Significant Volcanic Eruptions Database harvest.

Source
------
Landing  : https://www.ngdc.noaa.gov/hazel/view/hazards/volcano/event-data
API base : https://www.ngdc.noaa.gov/hazel/hazard-service/api/v1/volcanoes
DOI      : 10.7289/V5JW8BSH  (NOAA/NCEI Significant Volcanic Eruptions Database)
Scale    : 900 eruption events at 278 distinct volcano locations.

License (VERIFIED — US Federal Government work product)
--------------------------------------------------------
NOAA/NCEI is a US Federal agency; NOAA data products are US Government works
and are not subject to copyright protection in the United States under 17 U.S.C.
§ 105.  The NGDC/NCEI web interface carries no access or use restrictions ("no
access constraints, no use constraints"), consistent with US-Gov public domain
status.  Redistribution of derived data is therefore permitted.

What the triples encode
-----------------------
Each database record is a significant volcanic eruption event, linked to a named
volcano (location entity).  Both the eruption and the volcano are modelled as
first-class nodes.

  volcano:<name_slug>      --had_eruption-->        proc:eruption_<id>
  proc:eruption_<id>       --has_vei_bin-->          class:vei/<n>
  proc:eruption_<id>       --caused-->               class:hazard/<slug>
  proc:eruption_<id>       --located_in_country-->   class:country/<slug>
  proc:eruption_<id>       --has_deaths_bin-->        bin:deaths_order_<n>
  volcano:<name_slug>      --has_type-->             class:morphology/<slug>
  volcano:<name_slug>      --located_in_country-->   class:country/<slug>
  proc:eruption_<id>       --has_evidence_type-->     class:evidence_type/<slug>
  proc:eruption_<id>       --occurred_in_era-->       class:era/<slug>

Entity types
------------
Volcano:   'Volcano'  (volcano: prefix — new, closest to 'samp:' but volcanoes
                        are geological objects not samples; adding prefix per harvest conventions §2)
Eruption:  'Process'  (proc: prefix — an eruption is a geological process event)
Class:     'Class'
Bin:       'Bin'

VEI encoding
------------
VEI (Volcanic Explosivity Index) is an internationally standardised discrete
ordinal scale (0–8).  The triple schema calls for class:vei/<n> IDs, so VEI values
are modelled as Class entities, not continuous bins.  743 of 900 eruptions have
VEI assigned; the rest have no recorded VEI.

Deaths encoding
---------------
The NOAA database ships deaths as an ordinal order-of-magnitude code
(deathsAmountOrderTotal, 0–4):
  0 = no deaths, 1 = 1–50, 2 = 51–100, 3 = 101–1000, 4 = 1001+
These are treated as Bin entities (bin:deaths_order_<n>).  293 of 900 events have
no deaths code (null → eruption predates reliable casualty records or no deaths).

Hazard agents
-------------
The 'agent' field in each event lists the hazard types associated with the
eruption, using a controlled code vocabulary:
  T=tsunami, S=seismic/earthquake, I=injuries, F=fires, M=missing persons,
  m=mudflows/lahars, P=property damage, W=waves/water, L=landslide, A=air
  blast/tephra, G=ground deformation, E=electrical activity.
One `caused` triple is emitted per (eruption, hazard) pair.

Evidence type
-------------
The 'status' field records how the eruption is documented
(Historical, Radiocarbon, Anthropology, Holocene, Uncertain, Fumarolic,
Tephrochronology, Pleistocene).

Era encoding
------------
The eruption year is binned into five historical eras:
  Ancient:      y < 0   (pre-Common Era)
  Medieval:     0 ≤ y < 1500
  Early Modern: 1500 ≤ y < 1800
  Modern:       1800 ≤ y < 1950
  Contemporary: y ≥ 1950

No measurement reification: all properties are unconditional attributes of the
eruption event (not dependent on instrument/condition/method).

Provenance / year / doi
-----------------------
provenance = "noaa_volcano#event_<id>"
year       = eruption year from the database record (genuinely historical dates
             go back to 4360 BCE; stored as Int64 with negatives for BCE years).
doi        = "10.7289/V5JW8BSH"

Additive contract: writes only under data/{raw,processed}/noaa_volcano/.

Run:
    python -m data_pipeline.harvest_noaa_volcano
"""
from __future__ import annotations

import os
import re
import time
import json
import urllib.request

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "noaa_volcano")
PROC = os.path.join(DATA_ROOT, "processed", "noaa_volcano")

_API_BASE = "https://www.ngdc.noaa.gov/hazel/hazard-service/api/v1/volcanoes"
_LISTING_PAGES = 5   # 5 pages × 200 items = 900 total (verified 2026-07-22)
_PAGE_SIZE = 200
SOURCE_DOMAIN = "noaa_volcano"
DATASET_DOI = "10.7289/V5JW8BSH"

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi"]

# ---- hazard agent code -> human label -----------------------------------
AGENT_LABELS: dict[str, str] = {
    "T": "tsunami",
    "S": "seismic activity",
    "I": "injuries",
    "F": "fires",
    "M": "missing persons",
    "m": "mudflows and lahars",
    "P": "property damage",
    "W": "waves and water",
    "L": "landslide",
    "A": "air blast and tephra",
    "G": "ground deformation",
    "E": "electrical activity",
}

# ---- NOAA deaths amount-order code -> bin label -------------------------
DEATHS_BINS: dict[int, tuple[str, str]] = {
    0: ("deaths_order_0", "no deaths"),
    1: ("deaths_order_1", "1-50 deaths"),
    2: ("deaths_order_2", "51-100 deaths"),
    3: ("deaths_order_3", "101-1000 deaths"),
    4: ("deaths_order_4", "1001 or more deaths"),
}

# ---- historical era bins ------------------------------------------------
ERA_BINS = [
    ("ancient",      None, 0,    "Ancient (pre-CE)"),
    ("medieval",     0,    1500, "Medieval (0-1500 CE)"),
    ("early_modern", 1500, 1800, "Early Modern (1500-1800)"),
    ("modern",       1800, 1950, "Modern (1800-1950)"),
    ("contemporary", 1950, None, "Contemporary (1950+)"),
]


# ---- normalisation helpers ----------------------------------------------
_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-.]+")


def _clean(s) -> str:
    return _WS.sub(" ", str(s if s is not None else "").strip())


def _slug(s: str) -> str:
    s = _clean(s).lower().replace(" ", "_")
    s = _IDBAD.sub("_", s)
    return re.sub(r"_+", "_", s).strip("_")


def _year_int(y) -> int | None:
    """Return integer year or None."""
    if y is None:
        return None
    try:
        return int(y)
    except (TypeError, ValueError):
        return None


# ---- download -----------------------------------------------------------
def _fetch_json(url: str, retries: int = 3) -> dict:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception as exc:
            if attempt == retries - 1:
                raise RuntimeError(f"Failed to fetch {url}: {exc}") from exc
            time.sleep(2)
    raise RuntimeError("unreachable")


def _ensure_raw() -> tuple[list[dict], dict[str, dict]]:
    """Return (listing_items, {str(event_id): detail_dict})."""
    os.makedirs(RAW, exist_ok=True)
    listing_file = os.path.join(RAW, "events_all.json")
    detail_file = os.path.join(RAW, "events_detail.json")

    # ---- listing (5 pages, 200 items each) ----
    if os.path.exists(listing_file):
        with open(listing_file) as f:
            listing = json.load(f)
        print(f"[noaa_volcano] loaded {len(listing)} events from cache")
    else:
        listing = []
        for page in range(1, _LISTING_PAGES + 1):
            url = f"{_API_BASE}?page={page}&pageSize={_PAGE_SIZE}"
            d = _fetch_json(url)
            items = d.get("items", [])
            listing.extend(items)
            print(f"[noaa_volcano] listing page {page}: {len(items)} events")
            time.sleep(0.1)
        with open(listing_file, "w") as f:
            json.dump(listing, f)
        print(f"[noaa_volcano] saved {len(listing)} events to {listing_file}")

    # ---- detail records (one per event, carries VEI) ----
    if os.path.exists(detail_file):
        with open(detail_file) as f:
            details_raw = json.load(f)
        # keys might be ints when serialised from int keys; normalise to str
        details = {str(k): v for k, v in details_raw.items()}
        print(f"[noaa_volcano] loaded {len(details)} event details from cache")
    else:
        details = {}
        ids = [x["id"] for x in listing]
        for i, eid in enumerate(ids):
            url = f"{_API_BASE}/{eid}"
            try:
                d = _fetch_json(url)
                details[str(eid)] = d
            except Exception as e:
                print(f"  ERROR id={eid}: {e}")
                details[str(eid)] = {}
            if (i + 1) % 100 == 0:
                print(f"[noaa_volcano] fetched {i + 1}/{len(ids)} event details")
            time.sleep(0.05)
        with open(detail_file, "w") as f:
            json.dump(details, f)
        print(f"[noaa_volcano] saved {len(details)} event details")

    return listing, details


# ---- era assignment -----------------------------------------------------
def _era(year: int | None) -> tuple[str, str] | None:
    if year is None:
        return None
    for name, lo, hi, label in ERA_BINS:
        if (lo is None or year >= lo) and (hi is None or year < hi):
            return (f"class:era/{name}", label)
    return None


# ---- build --------------------------------------------------------------
def harvest_noaa_volcano() -> pd.DataFrame:
    listing, details = _ensure_raw()
    print(f"[noaa_volcano] building triples from {len(listing)} events")

    ent_text: dict[str, str] = {}
    ent_type: dict[str, str] = {}
    rel_text: dict[str, str] = {}

    def node(eid: str, text: str, etype: str) -> str:
        text = _clean(text) or eid
        if eid not in ent_text:
            ent_text[eid] = text
            ent_type[eid] = etype
        return eid

    rows: list[tuple] = []

    def add(h: str, r: str, t: str, rtx: str, ht: str, tt: str,
            prov: str, year, doi: str = DATASET_DOI) -> None:
        rel_text.setdefault(r, rtx)
        rows.append((h, r, t, rtx, ht, tt, prov, year, doi))

    # ---- index listing by volcanoLocationId for volcano dedup -----------
    volc_by_loc: dict[int, dict] = {}
    for ev in listing:
        lid = ev["volcanoLocationId"]
        if lid not in volc_by_loc:
            volc_by_loc[lid] = ev

    # ---- pre-register all volcano nodes ---------------------------------
    # Volcano IDs: volcano:<name_slug> for named ones; for the 3 "Unnamed"
    # cases we append the locationId to disambiguate.
    slug_to_locids: dict[str, list[int]] = {}
    for lid, ev in volc_by_loc.items():
        s = _slug(ev["name"])
        slug_to_locids.setdefault(s, []).append(lid)
    ambiguous = {s for s, lids in slug_to_locids.items() if len(lids) > 1}

    def volcano_id(ev: dict) -> str:
        s = _slug(ev["name"])
        if s in ambiguous:
            return f"volcano:{s}_loc{ev['volcanoLocationId']}"
        return f"volcano:{s}"

    def volcano_text(ev: dict) -> str:
        return _clean(ev["name"])

    for lid, ev in volc_by_loc.items():
        vid = volcano_id(ev)
        node(vid, volcano_text(ev), "Volcano")

    # ---- emit volcano-level triples (one per unique location) -----------
    for lid, ev in volc_by_loc.items():
        vid = volcano_id(ev)
        prov = f"noaa_volcano#loc_{lid}"

        # has_type (morphology/rock type)
        morph = _clean(ev.get("morphology", ""))
        if morph:
            tid = f"class:morphology/{_slug(morph)}"
            node(tid, morph, "Class")
            add(vid, "has_type", tid, "has type", "Volcano", "Class",
                prov, None)

        # located_in_country (volcano-level)
        country = _clean(ev.get("country", ""))
        if country:
            cid = f"class:country/{_slug(country)}"
            node(cid, country, "Class")
            add(vid, "located_in_country", cid, "located in country",
                "Volcano", "Class", prov, None)

    # ---- emit eruption events -------------------------------------------
    for ev in listing:
        eid = ev["id"]
        prov = f"noaa_volcano#event_{eid}"
        year_int = _year_int(ev.get("year"))

        # eruption node
        erupt_id = f"proc:eruption_{eid}"
        # human readable: "Eruption of <Volcano> (<year>)"
        vname = _clean(ev.get("name", f"volcano loc {ev['volcanoLocationId']}"))
        yr_str = str(abs(year_int)) + (" BCE" if year_int and year_int < 0 else " CE") \
            if year_int is not None else "unknown year"
        erupt_text = f"Eruption of {vname} ({yr_str})"
        node(erupt_id, erupt_text, "Process")

        # had_eruption: volcano -> eruption
        vid = volcano_id(ev)
        add(vid, "had_eruption", erupt_id, "had eruption",
            "Volcano", "Process", prov, year_int)

        # eruption located_in_country
        country = _clean(ev.get("country", ""))
        if country:
            cid = f"class:country/{_slug(country)}"
            node(cid, country, "Class")
            add(erupt_id, "located_in_country", cid, "located in country",
                "Process", "Class", prov, year_int)

        # has_vei_bin: from detail record
        det = details.get(str(eid), {})
        vei = det.get("vei")
        if vei is not None:
            vei_id = f"class:vei/{int(vei)}"
            node(vei_id, f"VEI {int(vei)}", "Class")
            add(erupt_id, "has_vei_bin", vei_id, "has vei bin",
                "Process", "Class", prov, year_int)

        # has_deaths_bin: from deathsAmountOrderTotal
        dcode = ev.get("deathsAmountOrderTotal")
        if dcode is not None and dcode in DEATHS_BINS:
            bin_key, bin_txt = DEATHS_BINS[int(dcode)]
            bid = f"bin:{bin_key}"
            node(bid, bin_txt, "Bin")
            add(erupt_id, "has_deaths_bin", bid, "has deaths bin",
                "Process", "Bin", prov, year_int)

        # caused: from agent codes in listing (same as detail)
        agent_str = _clean(ev.get("agent", ""))
        if agent_str:
            for code in agent_str.replace(" ", "").split(","):
                code = code.strip()
                label = AGENT_LABELS.get(code)
                if label:
                    hid = f"class:hazard/{_slug(label)}"
                    node(hid, label, "Class")
                    add(erupt_id, "caused", hid, "caused",
                        "Process", "Class", prov, year_int)

        # has_evidence_type: from status field
        status = _clean(ev.get("status", ""))
        if status:
            sid2 = f"class:evidence_type/{_slug(status)}"
            node(sid2, status, "Class")
            add(erupt_id, "has_evidence_type", sid2, "has evidence type",
                "Process", "Class", prov, year_int)

        # occurred_in_era
        era = _era(year_int)
        if era:
            era_id, era_txt = era
            node(era_id, era_txt, "Class")
            add(erupt_id, "occurred_in_era", era_id, "occurred in era",
                "Process", "Class", prov, year_int)

    # ---- assemble dataframe ---------------------------------------------
    triples = pd.DataFrame(
        [(h, r, t, ent_text.get(h, h), rtx, ent_text.get(t, t),
          ent_type.get(h, ""), ent_type.get(t, ""),
          SOURCE_DOMAIN, prov,
          (int(y) if y is not None else None), doi)
         for (h, r, t, rtx, ht, tt, prov, y, doi) in rows],
        columns=COLS,
    )
    # head_type / tail_type come from entity table, not the row tuple
    # (the tuple above already looks them up via ent_type.get; re-apply cleanly)
    triples["head_type"] = triples["head_id"].map(lambda x: ent_type.get(x, ""))
    triples["tail_type"] = triples["tail_id"].map(lambda x: ent_type.get(x, ""))

    triples["year"] = triples["year"].astype("Int64")
    triples["doi"] = triples["doi"].fillna(DATASET_DOI)

    # remove null required fields (head_text / tail_text can't be empty)
    for c in ["head_id", "relation_id", "tail_id", "head_text",
              "relation_text", "tail_text", "head_type", "tail_type",
              "source_domain", "provenance"]:
        pre = len(triples)
        triples = triples[triples[c].notna() & (triples[c].astype(str).str.strip() != "")]
        if len(triples) < pre:
            print(f"[noaa_volcano] dropped {pre - len(triples)} rows with null/empty {c}")

    triples = triples[triples.head_id != triples.tail_id]
    triples = triples.drop_duplicates().reset_index(drop=True)

    # ---- side files -----------------------------------------------------
    used = set(triples.head_id) | set(triples.tail_id)
    ents = pd.DataFrame(
        [(e, ent_text[e], ent_type[e]) for e in sorted(used)],
        columns=["id", "text", "type"],
    )
    rels = pd.DataFrame(
        sorted(rel_text.items()), columns=["relation_id", "relation_text"]
    )
    rels = rels[rels.relation_id.isin(set(triples.relation_id))].reset_index(drop=True)

    # ---- write ----------------------------------------------------------
    os.makedirs(PROC, exist_ok=True)
    triples.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[noaa_volcano] {len(triples):,} triples | {len(ents):,} entities | "
          f"{len(rels)} relations")
    print("  triples by relation:")
    for r, n in triples.relation_id.value_counts().items():
        print(f"    {r:35s} {n:,}")
    print("  entities by type:")
    for t, n in ents["type"].value_counts().items():
        print(f"    {t:14s} {n:,}")
    yn = int(triples["year"].notna().sum())
    print(f"  year on {yn:,}/{len(triples):,} triples; doi='{DATASET_DOI}'")
    return triples


if __name__ == "__main__":
    harvest_noaa_volcano()
