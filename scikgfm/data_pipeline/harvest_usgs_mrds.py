"""Phase 0 -- USGS MRDS (Mineral Resources Data System) harvest.

Source
------
Bulk CSV : https://mrdata.usgs.gov/mrds/mrds-csv.zip   (25.8 MB zip -> mrds.csv 137 MB
           + mrds.met FGDC metadata)
Landing  : https://mrdata.usgs.gov/mrds/
Scale    : 304,632 records x 46 fields, edition 20160315.

License (VERIFIED, read from the shipped FGDC metadata mrds.met)
----------------------------------------------------------------
    Access_Constraints: none
    Use_Constraints: none
US Geological Survey work product -> US public domain (17 U.S.C. 105).
The metadata's Distribution_Liability is the standard USGS no-warranty clause; it
imposes no redistribution restriction.

What the triples encode
-----------------------
Each MRDS record is a mineral *site* (mine / prospect / occurrence).  MRDS is
already almost entirely categorical, so very little binning is required -- the
one genuinely continuous family is calendar years, which are binned.

  site --in_region/located_in_country/_state/_county-->  loc:...        (geography)
  loc:state --state_in_country--> loc:country                          (dedup'd hierarchy)
  loc:county --county_in_state--> loc:state

  site --has_primary_commodity-->    mat:gold                          (commod1)
  site --has_secondary_commodity-->  mat:silver                        (commod2)
  site --has_tertiary_commodity-->   mat:copper                        (commod3)
  site --contains_ore_material-->    mat:galena                        (ore)
  site --contains_gangue_material--> mat:quartz                        (gangue)
  site --contains_other_material-->  mat:carnotite                     (other_matl)

  site --hosted_in_rock_type-->      class:limestone                   (hrock_type)
  site --associated_with_rock_type-->class:diorite                     (arock_type)
  site --has_deposit_type/_model/_development_status/_operation_type/
        _work_type/_production_size/_orebody_form/_commodity_type-->  class:...
  site --in_tectonic_setting-->      class:basin_and_range

  site --discovered_in_period-->       bin:year_1900_1924              (disc_yr)
  site --first_production_in_period--> bin:year_1925_1949              (yr_fst_prd)
  site --last_production_in_period-->  bin:year_1950_1974              (yr_lst_prd)

No measurement reification is needed here: MRDS asserts unconditional site
attributes, not condition-dependent measurements (contrast usgs_ngdb / georoc,
where measurement events ARE reified).

Multi-valued fields (the silent-merge trap)
-------------------------------------------
mrds.met says of COMMOD1/2/3: "a comma-separated list.  Commodity qualifiers
follow each commodity, delimited by a hyphen."  In practice qualifiers are ALSO
comma-delimited -- "Stone, Crushed/Broken" and "Sand and Gravel, Construction"
are each ONE commodity -- so naive comma-splitting shreds them.  But the ore /
gangue / rock-type fields behave differently: those are plain alphabetised lists
(91% of their multi-valued cells are in alphabetical order) whose members are
single mineral or rock names, so there a plain comma split is correct.  Applying
one rule to both families is what produces silently merged ids.  So:

  * COMMODITY family (commod1/2/3) -- derive the qualifier vocabulary from the
    data: a comma-part is a QUALIFIER iff it never occurs standalone and never
    occurs as the first part of a list (28 such tokens: Construction, Dimension,
    Crushed/Broken, High Calcium, Potash, Smelter, ...).  Qualifiers are re-joined
    to the preceding commodity; everything else opens a new value.  This keeps
    "Stone, Crushed/Broken" whole while splitting "Gold, Silver" in two.
  * MINERAL family (ore/gangue/other_matl) and ROCK family (hrock_type/
    arock_type) -- plain comma split.  Their tokens are mineral/rock names; the
    "never a head" test would misfire on them purely because the lists are
    alphabetised (Aguilarite never sorts first, but it IS a mineral).

Binning
-------
Only calendar years are binned, on fixed physically-meaningful (calendar) edges:
pre-1850, then 25-year bins 1850-1874 ... 2000-2024.  8 bins.

Size cap
--------
The full conversion exceeds the ~2M-triple per-KG cap, so sites are subsampled
DETERMINISTICALLY by a uniform stride over dep_id-sorted records (every k-th
site, k the smallest integer keeping the total <= 1,900,000).  A uniform stride
-- not a head slice -- so the retained sites stay spread over the whole id range.
An injectivity assertion guarantees no two distinct dep_ids collapse to one node.

Provenance / year / doi
-----------------------
provenance = "usgs_mrds#<dep_id>" for site-anchored edges,
             "usgs_mrds#loc/<child-id>" for the dedup'd location hierarchy.
year       = a plausible 19xx/20xx year parsed out of the free-text `ref`
             citation when one is unambiguously present, else "" (never faked).
doi        = "" -- MRDS is not issued with a DOI.

Additive contract: writes only under data/{raw,processed}/usgs_mrds/.

Run:
    python -m data_pipeline.harvest_usgs_mrds
"""
from __future__ import annotations

import os
import re
import zipfile

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "usgs_mrds")
PROC = os.path.join(DATA_ROOT, "processed", "usgs_mrds")

_ZIP_URL = "https://mrdata.usgs.gov/mrds/mrds-csv.zip"
_ZIP = os.path.join(RAW, "mrds-csv.zip")
_CSV = os.path.join(RAW, "mrds.csv")
_MET = os.path.join(RAW, "mrds.met")

SOURCE_DOMAIN = "usgs_mrds"
DATASET_DOI = ""            # MRDS has no DOI
TRIPLE_CAP = 1_900_000

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi"]


# ---------------------------------------------------------------- download
def _ensure_raw() -> None:
    os.makedirs(RAW, exist_ok=True)
    if not os.path.exists(_ZIP):
        import urllib.request
        print(f"[usgs_mrds] downloading {_ZIP_URL}")
        urllib.request.urlretrieve(_ZIP_URL, _ZIP)
    if not os.path.exists(_CSV):
        with zipfile.ZipFile(_ZIP) as z:
            z.extractall(RAW)
    assert os.path.exists(_CSV), "mrds.csv missing after extract"


# ---------------------------------------------------------------- normalisation
_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-./+()]+")


def _clean(s) -> str:
    """Human-readable surface form: strip, collapse internal whitespace."""
    return _WS.sub(" ", str(s or "").strip())


def _slug(s: str) -> str:
    """Deterministic id suffix: lowercase, whitespace -> '_', drop junk chars."""
    s = _clean(s).lower()
    s = _WS.sub("_", s)
    s = _IDBAD.sub("_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return s


_YEAR = re.compile(r"\b(18\d{2}|19\d{2}|20\d{2})\b")
_YEAR_MIN, _YEAR_MAX = 1800, 2026


def _year_from_ref(ref: str) -> str:
    """Latest plausible calendar year in a free-text citation, else ''."""
    ys = [y for y in _YEAR.findall(ref or "") if _YEAR_MIN <= int(y) <= _YEAR_MAX]
    return max(ys) if ys else ""


# ---------------------------------------------------------------- year bins
# Fixed calendar edges (not quantiles): mining-history quarter-centuries.
_YEAR_EDGES = [1850, 1875, 1900, 1925, 1950, 1975, 2000, 2025]


def _year_bin(v: str) -> tuple[str, str] | None:
    """('year_1900_1924', '1900-1924') for a 4-digit year string, else None."""
    m = re.search(r"\b(1[6-9]\d{2}|20\d{2})\b", str(v or ""))
    if not m:
        return None
    y = int(m.group(1))
    if y < _YEAR_EDGES[0]:
        return ("year_pre_1850", "before 1850")
    for lo, hi in zip(_YEAR_EDGES, _YEAR_EDGES[1:]):
        if lo <= y < hi:
            return (f"year_{lo}_{hi - 1}", f"{lo}-{hi - 1}")
    return None            # beyond the table -> not a plausible year


# ---------------------------------------------------------------- multi-value split
def _qualifier_vocab(df: pd.DataFrame, cols: list[str]) -> set[str]:
    """Tokens of a field family that only ever appear as a NON-leading comma part.

    Such a token cannot be a value in its own right, so it is a qualifier of the
    value it follows ("Stone, Crushed/Broken").  Only meaningful for the
    commodity family -- see the module docstring.
    """
    heads: set[str] = set()
    tails: set[str] = set()
    v = pd.concat([df[c] for c in cols], ignore_index=True)
    for x in v[v.str.strip() != ""]:
        parts = [p.strip() for p in str(x).split(",") if p.strip()]
        if not parts:
            continue
        heads.add(parts[0])
        tails.update(parts[1:])
    return tails - heads


def _split_multi(cell: str, qualifiers: set[str] | None) -> list[str]:
    """Split a comma-separated MRDS list.

    `qualifiers=None` -> plain comma split (mineral / rock families).
    Otherwise a part in `qualifiers` is re-joined to the value it follows.
    """
    cell = _clean(cell)
    if not cell:
        return []
    parts = [p.strip() for p in cell.split(",") if p.strip()]
    if qualifiers is None:
        return parts
    out: list[str] = []
    for part in parts:
        if out and part in qualifiers:
            out[-1] = out[-1] + ", " + part
        else:
            out.append(part)
    return out


# ---------------------------------------------------------------- field plan
# (csv column, relation_id, relation_text, tail prefix, tail type, multi-valued)
_SINGLE_CLASS = [
    ("dep_type",   "has_deposit_type",        "has deposit type",        "class", "Class"),
    ("model",      "has_deposit_model",       "has deposit model",       "class", "Class"),
    ("dev_stat",   "has_development_status",  "has development status",  "class", "Class"),
    ("oper_type",  "has_operation_type",      "has operation type",      "class", "Class"),
    ("work_type",  "has_work_type",           "has work type",           "class", "Class"),
    ("orebody_fm", "has_orebody_form",        "has orebody form",        "class", "Class"),
    ("tectonic",   "in_tectonic_setting",     "in tectonic setting",     "class", "Class"),
]
_MULTI_MAT = [
    ("commod1",    "has_primary_commodity",   "has primary commodity"),
    ("commod2",    "has_secondary_commodity", "has secondary commodity"),
    ("commod3",    "has_tertiary_commodity",  "has tertiary commodity"),
    ("ore",        "contains_ore_material",   "contains ore material"),
    ("gangue",     "contains_gangue_material", "contains gangue material"),
    ("other_matl", "contains_other_material", "contains other material"),
]
_MULTI_ROCK = [
    ("hrock_type", "hosted_in_rock_type",      "hosted in rock type"),
    ("arock_type", "associated_with_rock_type", "associated with rock type"),
]
_YEAR_FIELDS = [
    ("disc_yr",    "discovered_in_period",       "discovered in period"),
    ("yr_fst_prd", "first_production_in_period", "first production in period"),
    ("yr_lst_prd", "last_production_in_period",  "last production in period"),
]
# controlled single-letter code fields
_COM_TYPE = {"M": "metallic commodity", "N": "non-metallic commodity",
             "B": "metallic and non-metallic commodity"}
_PROD_SIZE = {"S": "small production", "M": "medium production",
              "L": "large production", "Y": "production reported",
              "N": "no production reported", "U": "production size unknown"}
_REGION = {"NA": "North America", "SA": "South America", "EU": "Europe",
           "AS": "Asia", "AF": "Africa", "OC": "Oceania", "AN": "Antarctica",
           "CR": "Caribbean", "CA": "Central America", "ME": "Middle East"}
# values that mean "no information"; emitting them is noise, not knowledge
_NULLISH = {"", "unknown", "not known", "n/a", "na", "none", "not applicable",
            "undetermined", "not determined", "unk"}


def _usable(v: str) -> bool:
    return _clean(v).lower() not in _NULLISH


# ---------------------------------------------------------------- build
def harvest_usgs_mrds() -> pd.DataFrame:
    _ensure_raw()
    df = pd.read_csv(_CSV, dtype=str, keep_default_na=False, low_memory=False)
    assert len(df) > 0, "mrds.csv is empty"
    print(f"[usgs_mrds] loaded {len(df):,} records x {df.shape[1]} fields")

    # dep_id is the primary key; keep it as the STRING pandas read (never %g /
    # int64-truncate it) and prove the id map is injective.
    df["dep_id"] = df["dep_id"].map(_clean)
    assert (df["dep_id"] != "").all(), "blank dep_id"
    df = df.sort_values("dep_id", kind="mergesort").reset_index(drop=True)
    site_ids = ("site:mrds_" + df["dep_id"])
    assert site_ids.nunique() == df["dep_id"].nunique() == len(df), \
        "site id map is not injective -- ids would silently merge"

    commod_qual = _qualifier_vocab(df, ["commod1", "commod2", "commod3"])
    print(f"[usgs_mrds] commodity qualifier vocabulary ({len(commod_qual)}): "
          f"{sorted(commod_qual)}")
    print("[usgs_mrds] mineral / rock-type fields use a plain comma split")

    ent_text: dict[str, str] = {}
    ent_type: dict[str, str] = {}
    rel_text: dict[str, str] = {}
    # id -> every distinct source string that slugged to it.  Case/whitespace
    # variants merging is intended; anything else is a SILENT MERGE and is
    # reported below so it can never pass unnoticed.
    id_sources: dict[str, set[str]] = {}

    def ent(prefix: str, text: str, etype: str) -> str | None:
        text = _clean(text)
        if not text:
            return None
        slug = _slug(text)
        if not slug:
            return None
        eid = f"{prefix}:{slug}"
        id_sources.setdefault(eid, set()).add(text)
        if eid not in ent_text:
            ent_text[eid] = text
            ent_type[eid] = etype
        return eid

    def _per_site(rec: dict) -> list[tuple]:
        """All (h, r, t, rtext, htype, ttype) for one record. No I/O, no state
        beyond the entity tables -- called twice (count pass, emit pass)."""
        out: list[tuple] = []
        sid = "site:mrds_" + rec["dep_id"]

        # ---- geography -------------------------------------------------
        reg = rec["region"].strip()
        if reg and reg.upper() in _REGION:
            t = ent("loc", _REGION[reg.upper()], "Location")
            if t:
                out.append((sid, "in_region", t, "in region", "Site", "Location"))
        cty = _clean(rec["country"])
        cid = ent("loc", cty, "Location") if _usable(cty) else None
        if cid:
            out.append((sid, "located_in_country", cid, "located in country",
                        "Site", "Location"))
        st = _clean(rec["state"])
        sid_state = None
        if cid and _usable(st):
            # state names collide across countries -> qualify the id by country
            sid_state = f"loc:{_slug(cty)}/{_slug(st)}"
            ent_text.setdefault(sid_state, f"{st}, {cty}")
            ent_type.setdefault(sid_state, "Location")
            out.append((sid, "located_in_state", sid_state, "located in state",
                        "Site", "Location"))
        co = _clean(rec["county"])
        if sid_state and _usable(co):
            # county names collide across states -> qualify by state
            cnty_id = f"{sid_state}/{_slug(co)}"
            ent_text.setdefault(cnty_id, f"{co} County, {st}, {cty}")
            ent_type.setdefault(cnty_id, "Location")
            out.append((sid, "located_in_county", cnty_id, "located in county",
                        "Site", "Location"))

        # ---- commodities / minerals -----------------------------------
        for col, rid, rtx in _MULTI_MAT:
            qual = commod_qual if col.startswith("commod") else None
            for v in _split_multi(rec[col], qual):
                if not _usable(v):
                    continue
                t = ent("mat", v, "Material")
                if t:
                    out.append((sid, rid, t, rtx, "Site", "Material"))

        # ---- host / associated rock types ------------------------------
        for col, rid, rtx in _MULTI_ROCK:
            for v in _split_multi(rec[col], None):
                if not _usable(v):
                    continue
                t = ent("class", v, "Class")
                if t:
                    out.append((sid, rid, t, rtx, "Site", "Class"))

        # ---- controlled single-valued classes --------------------------
        for col, rid, rtx, pfx, ttype in _SINGLE_CLASS:
            v = _clean(rec[col])
            if not _usable(v):
                continue
            t = ent(pfx, v, ttype)
            if t:
                out.append((sid, rid, t, rtx, "Site", ttype))

        ct = rec["com_type"].strip().upper()
        if ct in _COM_TYPE:
            t = ent("class", _COM_TYPE[ct], "Class")
            out.append((sid, "has_commodity_type", t, "has commodity type",
                        "Site", "Class"))
        ps = rec["prod_size"].strip().upper()
        if ps in _PROD_SIZE and ps != "U":
            t = ent("class", _PROD_SIZE[ps], "Class")
            out.append((sid, "has_production_size", t, "has production size",
                        "Site", "Class"))

        # ---- binned calendar years -------------------------------------
        for col, rid, rtx in _YEAR_FIELDS:
            b = _year_bin(rec[col])
            if b:
                key, txt = b
                bid = f"bin:{key}"
                ent_text.setdefault(bid, txt)
                ent_type.setdefault(bid, "Bin")
                out.append((sid, rid, bid, rtx, "Site", "Bin"))
        return out

    recs = df.to_dict("records")

    # ---- pass 1: exact triple count per site, then pick the stride -----
    counts = [len(_per_site(r)) for r in recs]
    total_all = sum(counts)
    stride = 1
    while sum(counts[::stride]) > TRIPLE_CAP:
        stride += 1
    kept_idx = list(range(0, len(recs), stride))
    print(f"[usgs_mrds] full conversion = {total_all:,} triples; "
          f"stride={stride} keeps {len(kept_idx):,}/{len(recs):,} sites "
          f"-> {sum(counts[::stride]):,} site triples (cap {TRIPLE_CAP:,})")

    # entity tables were populated by the count pass over ALL records; reset so
    # only entities of the RETAINED sites are registered.
    ent_text.clear()
    ent_type.clear()
    id_sources.clear()

    # ---- pass 2: emit --------------------------------------------------
    rows: list[tuple] = []
    seen_state_in_country: set[tuple[str, str]] = set()
    seen_county_in_state: set[tuple[str, str]] = set()
    hier: list[tuple] = []

    for i in kept_idx:
        rec = recs[i]
        prov = f"usgs_mrds#{rec['dep_id']}"
        year = _year_from_ref(rec.get("ref", ""))
        for (h, r, t, rtx, ht, tt) in _per_site(rec):
            rel_text.setdefault(r, rtx)
            rows.append((h, r, t, ent_text[h] if h in ent_text else h,
                         rtx, ent_text[t], ht, tt, SOURCE_DOMAIN, prov,
                         year, DATASET_DOI))
            # location hierarchy, deduped, emitted once per distinct pair
            if r == "located_in_state":
                cid = "loc:" + t.split(":", 1)[1].split("/")[0]
                if (t, cid) not in seen_state_in_country:
                    seen_state_in_country.add((t, cid))
                    hier.append((t, "state_in_country", cid, "state in country",
                                 "Location", "Location", f"usgs_mrds#loc/{t}"))
            elif r == "located_in_county":
                parent = t.rsplit("/", 1)[0]
                if (t, parent) not in seen_county_in_state:
                    seen_county_in_state.add((t, parent))
                    hier.append((t, "county_in_state", parent, "county in state",
                                 "Location", "Location", f"usgs_mrds#loc/{t}"))

    # site nodes need a surface form too (site_name), registered lazily here
    for i in kept_idx:
        rec = recs[i]
        sid = "site:mrds_" + rec["dep_id"]
        nm = _clean(rec["site_name"]) or f"MRDS site {rec['dep_id']}"
        ent_text[sid] = nm
        ent_type[sid] = "Site"

    for (h, r, t, rtx, ht, tt, prov) in hier:
        rel_text.setdefault(r, rtx)
        rows.append((h, r, t, ent_text[h], rtx, ent_text[t], ht, tt,
                     SOURCE_DOMAIN, prov, "", DATASET_DOI))

    triples = pd.DataFrame(rows, columns=COLS)
    # head_text for site rows was filled before site names were registered; redo
    triples["head_text"] = triples["head_id"].map(ent_text)
    triples["tail_text"] = triples["tail_id"].map(ent_text)
    assert triples["head_text"].notna().all() and triples["tail_text"].notna().all()

    triples = triples.drop_duplicates().reset_index(drop=True)

    # ---- id injectivity report ---------------------------------------
    merged = {k: sorted(v) for k, v in id_sources.items()
              if len({s.lower() for s in v}) > 1}
    print(f"[usgs_mrds] id map: {len(id_sources):,} value ids; "
          f"{len(merged)} received >1 distinct case-folded source string")
    for k, v in sorted(merged.items())[:10]:
        print(f"    {k}  <-  {v}")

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

    print(f"[usgs_mrds] {len(triples):,} triples | {len(ents):,} entities | "
          f"{len(rels)} relations")
    print("  triples by relation:")
    for r, n in triples.relation_id.value_counts().items():
        print(f"    {r:30s} {n:,}")
    print("  entities by type:")
    for t, n in ents["type"].value_counts().items():
        print(f"    {t:14s} {n:,}")
    yn = int((triples["year"].str.len() > 0).sum())
    print(f"  year populated on {yn:,} triples ({100*yn/len(triples):.0f}%); doi='' (MRDS has no DOI)")
    return triples


if __name__ == "__main__":
    harvest_usgs_mrds()
