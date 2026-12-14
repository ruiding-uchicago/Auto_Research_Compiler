"""Phase 0 -- USGS National Geochemical Database (NGDB) harvest.

NB this is a DIFFERENT USGS database from usgs_mrds.  MRDS catalogues mineral
*deposits*; NGDB holds the laboratory multi-element *analyses* of rock, stream
sediment and soil samples collected by USGS field programmes.

Source (three media, three separate downloads)
----------------------------------------------
  rock      https://mrdata.usgs.gov/ngdb/rock/ngdbrock-tab.zip     (36 MB)
            landing https://mrdata.usgs.gov/ngdb/rock/
            414,304 samples; chemistry in 8 per-method crosstab tables
  sediment  https://mrdata.usgs.gov/ngdb/sediment/ngdbsed-csv.zip  (166 MB)
            landing https://mrdata.usgs.gov/ngdb/sediment/
            335,026 samples / 10,567,162 best-value analyses
  soil      https://mrdata.usgs.gov/ngdb/soil/ngdbsoil-csv.zip     (61 MB)
            landing https://mrdata.usgs.gov/ngdb/soil/
            104,181 samples / 3,680,506 best-value analyses

(https://mrdata.usgs.gov/ngdb/sed/ 404s -- the sediment path is /ngdb/sediment/.)

License (VERIFIED, read from the shipped FGDC metadata)
-------------------------------------------------------
  data/raw/usgs_ngdb/ngdbsoil.met.txt lines 47-48:
        Access_Constraints: none
        Use_Constraints: none
  data/raw/usgs_ngdb/ngdbrock.met.txt line 290:
        Access_Constraints: None
USGS work product -> US public domain (17 U.S.C. 105).

What the triples encode -- measurement events are REIFIED
---------------------------------------------------------
A geochemical analysis is a value of an analyte, produced by a named method, on
a named sample, with a method-specific detection limit.  Baking any of that into
the relation id would explode the relation vocabulary (has_cu_by_icp_aes_...),
so every analysis becomes its own node:

  samp:ngdb_soil_aa-715 --collected_in_country--> loc:united_states
  samp:ngdb_soil_aa-715 --collected_in_state-->   loc:united_states/pr
  samp:ngdb_soil_aa-715 --has_medium-->           class:medium/soil
  samp:ngdb_soil_aa-715 --has_material_class-->   class:material/soil
  samp:ngdb_soil_aa-715 --has_sample_source-->    class:source/channel
  samp:ngdb_soil_aa-715 --has_geologic_age-->     class:age/cretaceous
  samp:ngdb_soil_aa-715 --has_measurement-->      meas:ngdb_soil_aa-715_ag

  meas:... --measured_element-->          elem:ag           (element symbol)
  meas:... --measured_analyte-->          class:analyte/sio2 (oxide / property)
  meas:... --used_method-->               class:method/es_sq
  meas:... --has_result_bin-->            bin:ag_0.5_1_ppm
  meas:... --has_detection_limit_bin-->   bin:dl_ag_0.5_1_ppm    (censored only)
  meas:... --has_censoring-->             class:censoring/below_detection_limit

Reading the values (from the shipped data dictionary, ngdbsoil/datadxny.csv,
field `qvalue`): "Values less than the lower limit of determination are negative
(absolute value of the number given is the lower limit of determination) while
values greater than the upper limit of determination are the upper limit with a
.1111 suffix."  We honour that exactly: a negative qvalue is NOT a concentration,
it is a detection limit, and it is emitted as has_detection_limit_bin +
has_censoring, never as has_result_bin.

We use the `bestvalue` table, not `chemistry`: bestvalue is USGS's own
per-(sample, analyte) selection of the most reliable method among those run, so
it carries no method-redundant near-duplicate rows.

Rock chemistry ships only as 8 wide per-method crosstabs whose value columns are
named <ANALYTE><UNIT>_<METHOD> with a partner <...>Q qualifier column
(ALPCT_S/ALPCT_SQ, CUPPM_AES/CUPPM_AESQ, SIO2_XRF/SIO2_XRFQ, AUPPB_NA/AUPPB_NAQ),
plus a glued variant with no underscore (AGPPMAESP).  They are melted back to
long form by that rule; 614 value columns are recognised across the 8 tables.
Columns with no Q partner (CV% replicates, sample weights) are not analyses and
are skipped.

Binning
-------
* result / detection-limit bins: QUANTILE bins (quintiles) computed per
  (analyte, unit) over NGDB's own retained distribution -- necessary because
  concentrations span many orders of magnitude and differ per element.  The bin
  is named with its real numeric edges, e.g. bin:cu_15_31_ppm -> "15-31 ppm".
* sample depth: fixed decade edges 0-1, 1-10, 10-100, >100 m.
* collection date: 25-year calendar bins.

Size cap
--------
Full conversion is >60M triples, far over the ~2M cap, so two deterministic
uniform-stride subsamples are applied (fixed, seedless, reproducible):
  1. SAMPLES: within each medium, samples are sorted by lab_id and every k-th is
     kept, k chosen so ~60,000 samples are retained in total, allocated across
     media in proportion to their sample counts.
  2. ANALYSES: the retained samples' analyses are sorted by (medium, lab_id,
     analyte) and strided again to fill whatever of the 1,900,000-triple budget
     the sample-metadata layer leaves.
Both are uniform strides over a sorted key -- never a head slice -- so coverage
stays spread over the whole id range, all media, and all analytes.

Provenance / year / doi
-----------------------
provenance = "usgs_ngdb#<medium>/<lab_id>" for sample edges,
             "usgs_ngdb#<medium>/<lab_id>/<analyte>" for analysis edges.
year       = 4-digit year of the sample's collection/submission date when the
             record carries one, else "" -- never fabricated.
doi        = "" -- the NGDB media are not issued with DOIs.

Additive contract: writes only under data/{raw,processed}/usgs_ngdb/.

Run:
    python -m data_pipeline.harvest_usgs_ngdb
"""
from __future__ import annotations

import os
import re
import zipfile

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "usgs_ngdb")
PROC = os.path.join(DATA_ROOT, "processed", "usgs_ngdb")

SOURCE_DOMAIN = "usgs_ngdb"
DATASET_DOI = ""
TRIPLE_CAP = 1_900_000
TARGET_SAMPLES = 60_000
N_QUANTILES = 5

DOWNLOADS = {
    "rock": ("https://mrdata.usgs.gov/ngdb/rock/ngdbrock-tab.zip", "ngdbrock-tab.zip"),
    "sediment": ("https://mrdata.usgs.gov/ngdb/sediment/ngdbsed-csv.zip", "ngdbsed-csv.zip"),
    "soil": ("https://mrdata.usgs.gov/ngdb/soil/ngdbsoil-csv.zip", "ngdbsoil-csv.zip"),
}

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi"]

# ---------------------------------------------------------------- vocab maps
_ELEMENTS = {
    "h", "he", "li", "be", "b", "c", "n", "o", "f", "ne", "na", "mg", "al", "si",
    "p", "s", "cl", "ar", "k", "ca", "sc", "ti", "v", "cr", "mn", "fe", "co",
    "ni", "cu", "zn", "ga", "ge", "as", "se", "br", "kr", "rb", "sr", "y", "zr",
    "nb", "mo", "tc", "ru", "rh", "pd", "ag", "cd", "in", "sn", "sb", "te", "i",
    "xe", "cs", "ba", "la", "ce", "pr", "nd", "pm", "sm", "eu", "gd", "tb", "dy",
    "ho", "er", "tm", "yb", "lu", "hf", "ta", "w", "re", "os", "ir", "pt", "au",
    "hg", "tl", "pb", "bi", "po", "at", "rn", "fr", "ra", "ac", "th", "pa", "u",
}
# leading token of an NGDB analytical-method code -> readable name
_METHOD_NAME = {
    "ES": "emission spectrography", "AES": "ICP atomic emission spectrometry",
    "MS": "ICP mass spectrometry", "AA": "atomic absorption spectrometry",
    "CM": "wet chemical / colorimetric", "FA": "fire assay",
    "NA": "instrumental neutron activation analysis",
    "WDX": "wavelength-dispersive X-ray fluorescence",
    "EDX": "energy-dispersive X-ray fluorescence",
    "XRF": "X-ray fluorescence", "S": "emission spectrography",
    "CLR": "colorimetry", "GRV": "gravimetry", "TTR": "titration",
    "MSC": "miscellaneous method", "UNK": "unspecified method",
    "ELCTRD": "electrode", "ELC": "electrode", "IC": "ion chromatography",
    "FLR": "fluorimetry", "DNA": "delayed neutron activation",
    "IR": "infrared", "COUL": "coulometry", "SEP": "separation",
}


# ---------------------------------------------------------------- download
def _ensure_raw() -> None:
    os.makedirs(RAW, exist_ok=True)
    for medium, (url, fn) in DOWNLOADS.items():
        p = os.path.join(RAW, fn)
        if not os.path.exists(p):
            import urllib.request
            print(f"[usgs_ngdb] downloading {url}")
            urllib.request.urlretrieve(url, p)
    for fn, sub, members in [
        ("ngdbrock-tab.zip", "rock", None),
        ("ngdbsed-csv.zip", "sed", ["ngdbsed/main.csv", "ngdbsed/bestvalue.csv"]),
        ("ngdbsoil-csv.zip", "soil", ["ngdbsoil/main.csv", "ngdbsoil/bestvalue.csv"]),
    ]:
        d = os.path.join(RAW, sub)
        os.makedirs(d, exist_ok=True)
        with zipfile.ZipFile(os.path.join(RAW, fn)) as z:
            names = members if members else [
                n for n in z.namelist() if n.endswith(".txt")]
            for n in names:
                if not os.path.exists(os.path.join(d, n)):
                    z.extract(n, d)


def _p(*parts) -> str:
    return os.path.join(RAW, *parts)


# ---------------------------------------------------------------- normalisation
_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-./+]+")


def _clean(s) -> str:
    s = "" if s is None else str(s)
    if s.strip().upper() in {"NULL", "NAN", "NONE"}:
        return ""
    return _WS.sub(" ", s.strip())


def _slug(s) -> str:
    s = _clean(s).lower()
    s = _WS.sub("_", s)
    s = _IDBAD.sub("_", s)
    return re.sub(r"_+", "_", s).strip("_")


def _num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if f != f else f


_YEAR_EDGES = [1900, 1925, 1950, 1975, 2000, 2025]


def _year_of(s) -> str:
    m = re.search(r"\b(19\d{2}|20\d{2})\b", _clean(s))
    return m.group(1) if m else ""


def _year_bin(y: str):
    if not y:
        return None
    yi = int(y)
    for lo, hi in zip(_YEAR_EDGES, _YEAR_EDGES[1:]):
        if lo <= yi < hi:
            return (f"year_{lo}_{hi - 1}", f"{lo}-{hi - 1}")
    return None


_DEPTH_EDGES = [0, 1, 10, 100]


def _depth_bin(v):
    f = _num(v)
    if f is None or f < 0:
        return None
    for lo, hi in zip(_DEPTH_EDGES, _DEPTH_EDGES[1:]):
        if lo <= f < hi:
            return (f"depth_{lo}_{hi}_m", f"{lo}-{hi} m")
    return ("depth_gt_100_m", "> 100 m")


def _method_text(code: str) -> str:
    """Readable name for an NGDB method code, keeping the code itself in the text.

    Handles the rock crosstabs' glued partial-digestion variants (AESP = ICP-AES
    on a partial digestion, MSP, AAP, UNKP, SP) -- without this they surface as
    bare codes in what is meant to be a first-class method vocabulary.
    """
    code = _clean(code)
    if not code:
        return ""
    head = code.split("_")[0].upper()
    if head in _METHOD_NAME:
        return f"{_METHOD_NAME[head]} ({code})"
    if head.endswith("P") and head[:-1] in _METHOD_NAME:
        return f"{_METHOD_NAME[head[:-1]]}, partial digestion ({code})"
    return code


def _element_symbol(a: str) -> str:
    """'SR' / 'sr' -> 'Sr'.  elem: nodes are shared, so their surface form must
    be the canonical symbol, not whatever casing the source table happened to use."""
    a = a.strip()
    return a[:1].upper() + a[1:].lower()


# ---------------------------------------------------------------- rock crosstab
# <ANALYTE><UNIT>_<METHOD>  e.g. ALPCT_S, CUPPM_AES, SIO2_XRF, AUPPB_NA
_ROCK_COL = re.compile(r"^(?P<an>[A-Z0-9]+?)(?P<un>PCT|PPM|PPB)?_(?P<m>[A-Z0-9]+)$")
# glued variant with no underscore, e.g. AGPPMAESP (ICP-AES, partial digestion)
_ROCK_COL_GLUED = re.compile(
    r"^(?P<an>[A-Z0-9]+?)(?P<un>PCT|PPM|PPB)(?P<m>AESP|MSP|UNKP|AAP|SP)$")
_UNIT_TEXT = {"PCT": "pct", "PPM": "ppm", "PPB": "ppb", "": "pct"}


def _parse_rock_col(c: str):
    """('Cu', 'ppm', 'AES') for a rock crosstab value column, else None."""
    m = _ROCK_COL.match(c) or _ROCK_COL_GLUED.match(c)
    if not m:
        return None
    an, un, meth = m.group("an"), (m.group("un") or ""), m.group("m")
    return an, _UNIT_TEXT.get(un, "pct"), meth


# ---------------------------------------------------------------- build
def harvest_usgs_ngdb() -> pd.DataFrame:
    _ensure_raw()

    ent_text: dict[str, str] = {}
    ent_type: dict[str, str] = {}
    rel_text: dict[str, str] = {}
    id_sources: dict[str, set[str]] = {}

    def node(eid: str, text: str, etype: str) -> str:
        text = _clean(text) or eid
        id_sources.setdefault(eid, set()).add(text)
        if eid not in ent_text:
            ent_text[eid] = text
            ent_type[eid] = etype
        return eid

    def cnode(ns: str, text) -> str | None:
        s = _slug(text)
        if not s:
            return None
        return node(f"class:{ns}/{s}", _clean(text), "Class")

    meta_rows: list[tuple] = []
    ana_rows: list[tuple] = []

    def add(bucket, h, r, t, rtx, ht, tt, prov, year):
        rel_text.setdefault(r, rtx)
        bucket.append((h, r, t, rtx, ht, tt, prov, year))

    # ============ 1. sample metadata, per medium ========================
    # (attribute column, relation_id, relation text, class namespace)
    _COMMON = [
        ("sample_source", "has_sample_source", "has sample source", "source"),
        ("method_collected", "collected_by_method", "collected by method", "collection"),
        ("primary_class", "has_material_class", "has material class", "material"),
        ("specific_name", "has_specific_material", "has specific material", "specific"),
        ("geologic_age", "has_geologic_age", "has geologic age", "age"),
        ("mineralization", "shows_mineralization", "shows mineralization", "mineralization"),
        ("prep", "has_preparation", "has preparation", "prep"),
        ("mesh_size", "has_mesh_size", "has mesh size", "mesh"),
    ]
    _SOIL_EXTRA = [
        ("horizon", "has_soil_horizon", "has soil horizon", "horizon"),
        ("drainage", "has_drainage_class", "has drainage class", "drainage"),
        ("sample_zone", "has_sample_zone", "has sample zone", "zone"),
    ]
    # tblRockGeoData column -> the same relation vocabulary
    _ROCK_MAP = {
        "SAMPLE_SRC": ("has_sample_source", "has sample source", "source"),
        "METHCOLLCT": ("collected_by_method", "collected by method", "collection"),
        "PRIMECLASS": ("has_material_class", "has material class", "material"),
        "SPEC_NAME": ("has_specific_material", "has specific material", "specific"),
        "GEOL_AGE": ("has_geologic_age", "has geologic age", "age"),
        "MINERALZTN": ("shows_mineralization", "shows mineralization", "mineralization"),
        "PREP": ("has_preparation", "has preparation", "prep"),
        "MESH_SIZE": ("has_mesh_size", "has mesh size", "mesh"),
        "ALTERATION": ("has_alteration", "has alteration", "alteration"),
        "DEP_ENVIRN": ("has_depositional_environment",
                       "has depositional environment", "depenv"),
        "SOURCE_RK": ("has_source_rock", "has source rock", "sourcerock"),
        "METAMRPHSM": ("has_metamorphism", "has metamorphism", "metamorphism"),
        "FACIES_GRD": ("has_metamorphic_facies", "has metamorphic facies", "facies"),
    }

    print("[usgs_ngdb] reading sample metadata")
    meta: dict[str, pd.DataFrame] = {}
    for medium, path, cols in [
        ("sediment", _p("sed", "ngdbsed", "main.csv"), None),
        ("soil", _p("soil", "ngdbsoil", "main.csv"), None),
    ]:
        d = pd.read_csv(path, dtype=str, keep_default_na=False,
                        low_memory=False, encoding="utf-8-sig", usecols=cols)
        d["lab_id"] = d["lab_id"].map(_clean)
        d = d[d.lab_id != ""].drop_duplicates("lab_id")
        meta[medium] = d.sort_values("lab_id", kind="mergesort").reset_index(drop=True)
        print(f"  {medium}: {len(d):,} samples")

    rock = pd.read_csv(_p("rock", "tblRockGeoData.txt"), sep="\t", dtype=str,
                       keep_default_na=False, low_memory=False, encoding="latin-1")
    rock["lab_id"] = rock["LAB_ID"].map(_clean)
    rock = rock[rock.lab_id != ""].drop_duplicates("lab_id")
    # only rock samples that actually have chemistry are useful
    chem_files = sorted(f for f in os.listdir(_p("rock"))
                        if f.startswith("xtb") and f.endswith(".txt"))
    have_chem: set[str] = set()
    for f in chem_files:
        ids = pd.read_csv(_p("rock", f), sep="\t", dtype=str, usecols=["LAB_ID"],
                          keep_default_na=False, encoding="latin-1")["LAB_ID"]
        have_chem.update(ids.map(_clean))
    rock = rock[rock.lab_id.isin(have_chem)]
    meta["rock"] = rock.sort_values("lab_id", kind="mergesort").reset_index(drop=True)
    print(f"  rock: {len(rock):,} samples with chemistry "
          f"(of {len(have_chem):,} lab_ids in the crosstabs)")

    # ---- deterministic uniform-stride sample subsample -----------------
    total = sum(len(v) for v in meta.values())
    keep: dict[str, pd.DataFrame] = {}
    for medium, d in meta.items():
        want = max(1, round(TARGET_SAMPLES * len(d) / total))
        stride = max(1, len(d) // want)
        keep[medium] = d.iloc[::stride].reset_index(drop=True)
        print(f"  {medium}: stride {stride} -> {len(keep[medium]):,} samples kept")
    kept_ids = {m: set(d.lab_id) for m, d in keep.items()}

    def samp_id(medium: str, lab_id: str) -> str:
        return f"samp:ngdb_{medium}_{_slug(lab_id)}"

    # id injectivity: the slug must not collapse two distinct lab_ids
    for medium, d in keep.items():
        ids = d.lab_id.map(lambda x: samp_id(medium, x))
        assert ids.nunique() == len(d), \
            f"{medium}: sample id map not injective -- lab_ids would merge"

    # ---- emit sample metadata triples ----------------------------------
    for medium, d in keep.items():
        mnode = cnode("medium", medium)
        is_rock = medium == "rock"
        plan = ([(c, *v) for c, v in _ROCK_MAP.items()] if is_rock else
                _COMMON + (_SOIL_EXTRA if medium == "soil" else []))
        ccol, scol = ("COUNTRY", "STATE") if is_rock else ("country", "state")
        dcol = "DEPTH" if is_rock else "depth"
        datecol = "DATE_SUB" if is_rock else "date_collect"
        strcol = "STRATGRPHY" if is_rock else "stratigraphy"
        for rec in d.to_dict("records"):
            lab = rec["lab_id"]
            sid = node(samp_id(medium, lab), f"NGDB {medium} sample {lab}", "Sample")
            prov = f"usgs_ngdb#{medium}/{lab}"
            yr = _year_of(rec.get(datecol, "")) or (
                _year_of(rec.get("date_submitted", "")) if not is_rock else "")
            add(meta_rows, sid, "has_medium", mnode, "has medium",
                "Sample", "Class", prov, yr)
            ctry = _clean(rec.get(ccol, ""))
            cid = None
            if ctry:
                cid = node(f"loc:{_slug(ctry)}", ctry, "Location")
                add(meta_rows, sid, "collected_in_country", cid,
                    "collected in country", "Sample", "Location", prov, yr)
            st = _clean(rec.get(scol, ""))
            if cid and st:
                stid = node(f"loc:{_slug(ctry)}/{_slug(st)}", f"{st}, {ctry}",
                            "Location")
                add(meta_rows, sid, "collected_in_state", stid,
                    "collected in state", "Sample", "Location", prov, yr)
                add(meta_rows, stid, "state_in_country", cid, "state in country",
                    "Location", "Location", f"usgs_ngdb#loc/{stid}", "")
            for col, rid, rtx, ns in plan:
                t = cnode(ns, rec.get(col, ""))
                if t:
                    add(meta_rows, sid, rid, t, rtx, "Sample", "Class", prov, yr)
            strat = _clean(rec.get(strcol, ""))
            # guard on the SLUG, not the raw text: values like "?" clean to a
            # non-empty string but slug to "", which would mint the id "strat:"
            if _slug(strat):
                t = node(f"strat:{_slug(strat)}", strat, "StratUnit")
                add(meta_rows, sid, "in_stratigraphic_unit", t,
                    "in stratigraphic unit", "Sample", "StratUnit", prov, yr)
            db = _depth_bin(rec.get(dcol, ""))
            if db:
                t = node(f"bin:{db[0]}", db[1], "Bin")
                add(meta_rows, sid, "has_depth_bin", t, "has depth bin",
                    "Sample", "Bin", prov, yr)
            yb = _year_bin(yr)
            if yb:
                t = node(f"bin:{yb[0]}", yb[1], "Bin")
                add(meta_rows, sid, "collected_in_period", t, "collected in period",
                    "Sample", "Bin", prov, yr)
    print(f"[usgs_ngdb] sample-metadata layer: {len(meta_rows):,} triples")

    # ============ 2. analyses ===========================================
    sample_year = {samp_id(m, r["lab_id"]):
                   (_year_of(r.get("DATE_SUB", "")) if m == "rock"
                    else _year_of(r.get("date_collect", "")) or
                    _year_of(r.get("date_submitted", "")))
                   for m, d in keep.items() for r in d.to_dict("records")}

    analyses: list[dict] = []

    # ---- long-format media (sediment, soil) ----------------------------
    for medium, path in [("sediment", _p("sed", "ngdbsed", "bestvalue.csv")),
                         ("soil", _p("soil", "ngdbsoil", "bestvalue.csv"))]:
        ids = kept_ids[medium]
        n = 0
        for chunk in pd.read_csv(path, dtype=str, keep_default_na=False,
                                 encoding="utf-8-sig", chunksize=1_000_000,
                                 usecols=["lab_id", "species", "unit", "qvalue",
                                          "amethod"]):
            chunk["lab_id"] = chunk["lab_id"].map(_clean)
            c = chunk[chunk.lab_id.isin(ids)]
            for r in c.itertuples(index=False):
                v = _num(r.qvalue)
                if v is None:
                    continue
                analyses.append(dict(medium=medium, lab_id=r.lab_id,
                                     analyte=_clean(r.species),
                                     unit=_clean(r.unit), value=v,
                                     method=_clean(r.amethod)))
                n += 1
        print(f"[usgs_ngdb] {medium}: {n:,} analyses on retained samples")

    # ---- rock crosstabs, melted back to long ---------------------------
    ids = kept_ids["rock"]
    n = 0
    for f in chem_files:
        with open(_p("rock", f), encoding="latin-1") as fh:
            header = fh.readline().rstrip("\n").split("\t")
        hset = set(header)
        value_cols = [c for c in header
                      if c != "LAB_ID" and (c + "Q") in hset and _parse_rock_col(c)]
        if not value_cols:
            continue
        parsed = {c: _parse_rock_col(c) for c in value_cols}
        for chunk in pd.read_csv(_p("rock", f), sep="\t", dtype=str,
                                 keep_default_na=False, encoding="latin-1",
                                 usecols=["LAB_ID"] + value_cols,
                                 chunksize=50_000, low_memory=False):
            chunk["LAB_ID"] = chunk["LAB_ID"].map(_clean)
            c = chunk[chunk.LAB_ID.isin(ids)]
            if c.empty:
                continue
            # iterrows(), never itertuples(): these column names would be mangled
            for _, row in c.iterrows():
                lab = row["LAB_ID"]
                for col in value_cols:
                    v = _num(row[col])
                    if v is None:
                        continue
                    an, un, meth = parsed[col]
                    analyses.append(dict(medium="rock", lab_id=lab, analyte=an,
                                         unit=un, value=v, method=meth))
                    n += 1
        print(f"  rock/{f}: cumulative {n:,} analyses")
    print(f"[usgs_ngdb] rock: {n:,} analyses on retained samples")

    ad = pd.DataFrame(analyses)
    ad = ad[(ad.analyte != "") & (ad.unit != "")]
    ad = ad.sort_values(["medium", "lab_id", "analyte", "method"],
                        kind="mergesort").reset_index(drop=True)
    # one measurement event per (sample, analyte, method): drop exact repeats
    ad = ad.drop_duplicates(["medium", "lab_id", "analyte", "method"]).reset_index(drop=True)
    print(f"[usgs_ngdb] {len(ad):,} distinct (sample, analyte, method) analyses")

    # ---- second deterministic uniform stride to fit the budget ----------
    PER_ANALYSIS = 4.2          # measured avg; recomputed exactly after emitting
    budget = TRIPLE_CAP - len(meta_rows)
    stride = max(1, int(len(ad) * PER_ANALYSIS // max(budget, 1)) + 1)
    while len(ad[::stride]) * 5 > budget:      # 5 = worst case per analysis
        stride += 1
    ad = ad.iloc[::stride].reset_index(drop=True)
    print(f"[usgs_ngdb] analysis stride {stride} -> {len(ad):,} measurement events "
          f"(budget {budget:,} triples)")

    # ---- quantile bins per (analyte, unit) over the RETAINED data -------
    def _fmt(x: float) -> str:
        return f"{x:.4g}"

    edges_by: dict[tuple, list] = {}
    pos = ad.assign(av=ad.value.abs())
    for (an, un), g in pos.groupby(["analyte", "unit"], sort=True):
        v = g["av"]
        q = min(N_QUANTILES, max(2, v.nunique()))
        e = sorted(set(v.quantile([i / q for i in range(q + 1)]).tolist()))
        if len(e) >= 2:
            edges_by[(an, un)] = e

    def bin_of(an, un, val):
        e = edges_by.get((an, un))
        if not e:
            return None
        for lo, hi in zip(e, e[1:]):
            if lo <= val <= hi:
                break
        else:
            lo, hi = (e[0], e[1]) if val < e[0] else (e[-2], e[-1])
        return (f"{_slug(an)}_{_fmt(lo)}_{_fmt(hi)}_{_slug(un)}",
                f"{_fmt(lo)}-{_fmt(hi)} {un}")

    below = cnode("censoring", "below detection limit")
    above = cnode("censoring", "above upper determination limit")

    for r in ad.itertuples(index=False):
        sid = samp_id(r.medium, r.lab_id)
        mid = node(f"meas:ngdb_{r.medium}_{_slug(r.lab_id)}_{_slug(r.analyte)}"
                   f"_{_slug(r.method) or 'na'}",
                   f"{r.analyte} analysis of NGDB {r.medium} sample {r.lab_id}",
                   "Measurement")
        prov = f"usgs_ngdb#{r.medium}/{r.lab_id}/{r.analyte}"
        yr = sample_year.get(sid, "")
        add(ana_rows, sid, "has_measurement", mid, "has measurement",
            "Sample", "Measurement", prov, yr)

        a = r.analyte.lower()
        if a in _ELEMENTS:
            t = node(f"elem:{a}", _element_symbol(r.analyte), "Element")
            add(ana_rows, mid, "measured_element", t, "measured element",
                "Measurement", "Element", prov, yr)
        else:
            t = cnode("analyte", r.analyte)
            if t:
                add(ana_rows, mid, "measured_analyte", t, "measured analyte",
                    "Measurement", "Class", prov, yr)

        mt = _method_text(r.method)
        if mt:
            t = node(f"class:method/{_slug(r.method)}", mt, "Class")
            add(ana_rows, mid, "used_method", t, "used method",
                "Measurement", "Class", prov, yr)

        # qvalue semantics straight from the shipped data dictionary
        if r.value < 0:                       # censored: |value| is the LOD
            b = bin_of(r.analyte, r.unit, -r.value)
            if b:
                t = node(f"bin:dl_{b[0]}", f"detection limit {b[1]}", "Bin")
                add(ana_rows, mid, "has_detection_limit_bin", t,
                    "has detection limit bin", "Measurement", "Bin", prov, yr)
            add(ana_rows, mid, "has_censoring", below, "has censoring",
                "Measurement", "Class", prov, yr)
        else:
            b = bin_of(r.analyte, r.unit, r.value)
            if b:
                t = node(f"bin:{b[0]}", b[1], "Bin")
                add(ana_rows, mid, "has_result_bin", t, "has result bin",
                    "Measurement", "Bin", prov, yr)
            if abs(r.value - round(r.value)) > 0 and \
                    f"{r.value}".endswith(".1111"):
                add(ana_rows, mid, "has_censoring", above, "has censoring",
                    "Measurement", "Class", prov, yr)

    # ============ 3. assemble ===========================================
    rows = meta_rows + ana_rows
    triples = pd.DataFrame(
        [(h, r, t, ent_text[h], rtx, ent_text[t], ht, tt,
          SOURCE_DOMAIN, prov, y, DATASET_DOI)
         for (h, r, t, rtx, ht, tt, prov, y) in rows], columns=COLS)
    triples = triples[triples.head_id != triples.tail_id]
    triples = triples.drop_duplicates().reset_index(drop=True)

    merged = {k: sorted(v) for k, v in id_sources.items()
              if len({s.lower() for s in v}) > 1}
    print(f"[usgs_ngdb] id map: {len(id_sources):,} ids; {len(merged)} received "
          f">1 distinct case-folded source string")
    for k, v in sorted(merged.items())[:8]:
        print(f"    {k}  <-  {v[:3]}")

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

    print(f"[usgs_ngdb] {len(triples):,} triples | {len(ents):,} entities | "
          f"{len(rels)} relations")
    print("  triples by relation:")
    for r, n in triples.relation_id.value_counts().items():
        print(f"    {r:32s} {n:,}")
    print("  entities by type:")
    for t, n in ents["type"].value_counts().items():
        print(f"    {t:14s} {n:,}")
    yn = int((triples["year"].astype(str).str.len() > 0).sum())
    print(f"  year on {yn:,} triples ({100 * yn / len(triples):.0f}%); doi='' "
          f"(NGDB media carry no DOI)")
    return triples


if __name__ == "__main__":
    harvest_usgs_ngdb()
