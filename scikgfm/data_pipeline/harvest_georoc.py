"""Phase 0 -- GEOROC harvest (igneous-rock geochemistry).

    *** LICENSE WARNING: CC BY-SA 4.0 -- SHARE-ALIKE / VIRAL. ***
    This KG must ship as a SEPARATE LAYER from the permissive corpus.  Any
    published derivative that mixes georoc triples with the rest inherits the
    ShareAlike obligation.  The registry entry records license="CC-BY-SA-4.0"
    and share_alike=True for exactly this reason.

Source
------
GEOROC ("Geochemistry of Rocks of the Oceans and Continents"), DIGIS / Georg-
August-Universitaet Goettingen.  Distributed through the Goettingen Research
Online Dataverse:

  Dataverse API : https://data.goettingen-research-online.de/api
  Dataset       : "GEOROC Compilation: Rock Types", doi:10.25625/2JETOA
                  90 CSV files (373 MB), one per igneous rock type
  Landing       : https://data.goettingen-research-online.de/dataset.xhtml
                  ?persistentId=doi:10.25625/2JETOA

NB the legacy hand-built index at https://georoc.eu/georoc/precompiled/ currently
returns a PHP error and must NOT be used; the Dataverse API is the live route.

License (VERIFIED, read from the Dataverse dataset record)
-----------------------------------------------------------
  GET /api/datasets/:persistentId/?persistentId=doi:10.25625/2JETOA
  -> data.latestVersion.license ==
       {"name": "CC BY-SA 4.0",
        "uri": "http://creativecommons.org/licenses/by-sa/4.0",
        "iconUri": "https://licensebuttons.net/l/by-sa/4.0/88x31.png"}
ShareAlike is permitted by harvest conventions section 6 ("allowed but you must record
it -- it ships as a separate layer"), NOT NC and NOT ND, so it is harvestable.

What the triples encode -- measurement events are REIFIED
---------------------------------------------------------
  samp:georoc_100549 --collected_at-->        loc:andean_arc/.../quimsacocha
  loc:.../quimsacocha --part_of_location-->   loc:andean_arc/...   (GEOROC's own
                                              " / "-delimited locality hierarchy)
  samp --in_tectonic_setting-->   class:tectonic/convergent_margin
  samp --has_matrix-->            class:rock/adakite      (compilation rock type)
  samp --has_rock_name-->         class:rockname/adakite  (as reported)
  samp --has_rock_class-->        class:rockclass/volcanic_rock   (GEOL. code)
  samp --has_material-->          class:material/whole_rock       (MATERIAL code)
  samp --has_mineral-->           class:mineral/olivine
  samp --has_rock_texture-->      class:texture/porphyritic
  samp --has_alteration-->        class:alteration/fresh
  samp --in_land_or_sea-->        class:setting/subaerial
  samp --has_age_bin-->           bin:age_1e6_1e7_yr
  samp --has_elevation_bin-->     bin:elevation_0_1000_m

  samp --has_measurement-->       meas:georoc_100549_sio2
  meas --measured_element-->      elem:sr             (element symbol)
  meas --measured_analyte-->      class:analyte/sio2  (oxide / isotope ratio)
  meas --has_result_bin-->        bin:sio2_54.2_58.9_wt_pct

Method is deliberately ABSENT and that is not an oversight
-----------------------------------------------------------
harvest conventions section 4 wants the analytical method as a first-class node.  The
Rock Types compilation carries no method column.  GEOROC's METHOD field lives in
a different compilation ("GEOROC Compilation: Sample Metadata", doi:10.25625/
4EZ7ID) and there it is a per-SAMPLE semicolon-separated list aligned to coarse
ANALYSIS TYPE groups ("MJ; REE; TE" <-> "SSMS; SSMS_ID; XRF"), which cannot be
resolved to an individual analyte without guessing.  Attaching a guessed method
to a measurement would be fabricated provenance, so no used_method edge is
emitted.  See the report.

Binning
-------
* analyte results: QUANTILE bins (quintiles) per (analyte, unit) over GEOROC's
  own retained distribution -- required because wt%, ppm, ppb and dimensionless
  isotope ratios share the same table.  Bins are NAMED with their real numeric
  edges: bin:sio2_54.2_58.9_wt_pct -> "54.2-58.9 WT%".
* sample age: fixed decade (log) edges in years -- 1e4 / 1e5 / 1e6 / 1e7 / 1e8.
* elevation: fixed edges -4000 / -2000 / 0 / 1000 / 3000 m.

Cell cleaning and the file footer
---------------------------------
GEOROC appends bracketed citation keys to almost every cell
("ADAKITE [4687]", "s_QC-249 [4687]", "WR [4687] ").  Those brackets are stripped
before slugging -- otherwise every sample would mint its own rock-type node.

Each CSV ends with a single-field footer: an "Abbreviations: ..." legend, then
"References:", then one line per cited reference carrying its year and often a
DOI.  Rather than discard it, the footer is parsed into a {citation key: (year,
doi)} table and joined back through the CITATIONS column, so year/doi are the
sample's ACTUAL source publication.  Data rows are separated from footer lines
by field count (a data row has the full header width), which is exact -- no
heuristic line matching, no parser error-skipping.

Size cap
--------
The Rock Types compilation holds ~370k distinct samples (a sample can appear in
more than one rock-type file, e.g. BASALT and THOLEIITIC_BASALT, and is emitted
once) x up to 172 analyte columns -- far over the ~2M-triple cap.  Two
deterministic uniform-stride subsamples are applied (fixed, seedless):
  1. SAMPLES: sorted by (rock type, UNIQUE_ID), every k-th kept, k chosen to
     retain ~45,000 samples.
  2. ANALYSES: the retained samples' analyte values are sorted by
     (UNIQUE_ID, analyte) and strided to fill whatever of the 1,900,000-triple
     budget the sample-metadata layer leaves.
Uniform strides over a sorted key -- never head slices -- so every rock type and
every analyte stays represented.

Provenance / year / doi
-----------------------
provenance = "georoc#<UNIQUE_ID>" / "georoc#<UNIQUE_ID>/<analyte>".
year       = publication year of the sample's own cited reference, resolved from
             the CSV footer through the CITATIONS key, else "".  GEOROC's
             ERUPTION YEAR column is a geological eruption date, NOT a
             publication year, and is never used here.
doi        = the cited reference's own DOI when the footer supplies one,
             otherwise the compilation DOI 10.25625/2JETOA.  Never invented.

Additive contract: writes only under data/{raw,processed}/georoc/.

Run:
    python -m data_pipeline.harvest_georoc
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import urllib.request

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "georoc")
PROC = os.path.join(DATA_ROOT, "processed", "georoc")

DV = "https://data.goettingen-research-online.de"
DATASET_DOI = "10.25625/2JETOA"
LICENSE_NAME = "CC BY-SA 4.0"
SOURCE_DOMAIN = "georoc"
TRIPLE_CAP = 1_900_000
TARGET_SAMPLES = 45_000
N_QUANTILES = 5

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi"]

_ELEMENTS = {
    "h", "he", "li", "be", "b", "c", "n", "o", "f", "ne", "na", "mg", "al", "si",
    "p", "s", "cl", "ar", "k", "ca", "sc", "ti", "v", "cr", "mn", "fe", "co",
    "ni", "cu", "zn", "ga", "ge", "as", "se", "br", "kr", "rb", "sr", "y", "zr",
    "nb", "mo", "tc", "ru", "rh", "pd", "ag", "cd", "in", "sn", "sb", "te", "i",
    "xe", "cs", "ba", "la", "ce", "pr", "nd", "pm", "sm", "eu", "gd", "tb", "dy",
    "ho", "er", "tm", "yb", "lu", "hf", "ta", "w", "re", "os", "ir", "pt", "au",
    "hg", "tl", "pb", "bi", "po", "at", "rn", "fr", "ra", "ac", "th", "pa", "u",
}
# GEOROC's own abbreviation legend (printed at the foot of every CSV)
_GEOL = {"MET": "metamorphic rock", "PEG": "pegmatite", "PER": "mantle xenolith",
         "PLU": "plutonic rock", "SED": "sedimentary rock", "VOL": "volcanic rock",
         "VEIN": "vein", "ORE": "ore"}
_MATERIAL = {"WR": "whole rock", "GL": "volcanic glass",
             "MIN": "mineral / component (incl. groundmass)",
             "INC": "inclusion", "LEACH": "leach"}
_LANDSEA = {"SAE": "subaerial", "SAQ": "subaquatic"}
_ALTER = {"F": "fresh", "E": "extensively altered", "M": "moderately altered",
          "S": "slightly altered", "T": "almost totally altered"}

# non-analyte descriptive columns (everything else in the header is an analyte)
_META_COLS = {
    "CITATIONS", "TECTONIC SETTING", "LOCATION", "LOCATION COMMENT",
    "LATITUDE MIN", "LATITUDE MAX", "LONGITUDE MIN", "LONGITUDE MAX",
    "LAND OR SEA", "ELEVATION MIN", "ELEVATION MAX", "SAMPLE NAME", "ROCK NAME",
    "MIN. AGE (YRS.)", "MAX. AGE (YRS.)", "GEOL.", "AGE", "ERUPTION DAY",
    "ERUPTION MONTH", "ERUPTION YEAR", "ROCK TEXTURE", "ROCK TYPE",
    "DRILL DEPTH MIN", "DRILL DEPTHAX", "DRILL DEPTH MAX", "ALTERATION",
    "MINERAL", "MATERIAL", "UNIQUE_ID",
}


# ---------------------------------------------------------------- download
def _download(url: str, dest: str) -> None:
    """curl-first fetch (urllib stalls on IPv6 fallback on some hosts)."""
    tmp = dest + ".part"
    if shutil.which("curl"):
        rc = subprocess.run(["curl", "-sSL", "--fail", "--max-time", "1800",
                             "-o", tmp, url], capture_output=True, text=True)
        if rc.returncode != 0:
            raise RuntimeError(f"curl failed for {url}: {rc.stderr.strip()}")
    else:
        with urllib.request.urlopen(url, timeout=1800) as r, open(tmp, "wb") as fh:
            shutil.copyfileobj(r, fh)
    os.replace(tmp, dest)


def _ensure_raw() -> list[tuple[str, str]]:
    """Fetch the dataset record + every CSV.  Returns [(rock_type, path), ...]."""
    os.makedirs(RAW, exist_ok=True)
    meta_path = os.path.join(RAW, "dataset.json")
    if not os.path.exists(meta_path):
        _download(f"{DV}/api/datasets/:persistentId/?persistentId=doi:{DATASET_DOI}",
                  meta_path)
    with open(meta_path) as fh:
        version = json.load(fh)["data"]["latestVersion"]

    lic = version.get("license") or {}
    assert lic.get("name") == LICENSE_NAME, \
        f"GEOROC license changed: {lic!r} -- STOP and re-check redistribution terms"
    print(f"[georoc] license verified from Dataverse: {lic['name']} ({lic['uri']})")

    out: list[tuple[str, str]] = []
    for f in version["files"]:
        df = f["dataFile"]
        fn = df["filename"]
        if not fn.endswith(".csv"):
            continue
        p = os.path.join(RAW, fn)
        if not os.path.exists(p):
            _download(f"{DV}/api/access/datafile/{df['id']}", p)
            print(f"  fetched {fn} ({os.path.getsize(p) / 1e6:.1f} MB)", flush=True)
        # "2026-06-2JETOA_ALKALI_BASALT_part1.csv" -> "ALKALI BASALT"
        stem = fn.rsplit(".csv", 1)[0].split(f"{DATASET_DOI.split('/')[1]}_", 1)[-1]
        stem = re.sub(r"_part\d+$", "", stem)
        out.append((stem.replace("_", " "), p))
    return sorted(out)


# ---------------------------------------------------------------- normalisation
_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-./+]+")
_BRACKET = re.compile(r"\[[^\]]*\]")


def _clean(s) -> str:
    """Strip GEOROC's bracketed citation keys and collapse whitespace."""
    s = "" if s is None else str(s)
    s = _BRACKET.sub(" ", s)
    return _WS.sub(" ", s.strip())


def _slug(s) -> str:
    s = _clean(s).lower()
    s = _WS.sub("_", s)
    s = _IDBAD.sub("_", s)
    return re.sub(r"_+", "_", s).strip("_")


def _num(v):
    s = _clean(v)
    if not s:
        return None
    try:
        f = float(s)
    except ValueError:
        return None
    return None if f != f else f


_AGE_EDGES = [1e4, 1e5, 1e6, 1e7, 1e8]


def _age_bin(v):
    f = _num(v)
    if f is None or f <= 0:
        return None
    if f < _AGE_EDGES[0]:
        return ("age_lt_1e4_yr", "< 10 kyr")
    for lo, hi in zip(_AGE_EDGES, _AGE_EDGES[1:]):
        if lo <= f < hi:
            return (f"age_{lo:.0e}_{hi:.0e}_yr".replace("+", ""),
                    f"{lo:.0e}-{hi:.0e} yr")
    return ("age_gt_1e8_yr", "> 100 Myr")


_ELEV_EDGES = [-4000, -2000, 0, 1000, 3000]


def _elev_bin(v):
    f = _num(v)
    if f is None:
        return None
    if f < _ELEV_EDGES[0]:
        return ("elevation_lt_-4000_m", "< -4000 m")
    for lo, hi in zip(_ELEV_EDGES, _ELEV_EDGES[1:]):
        if lo <= f < hi:
            return (f"elevation_{lo}_{hi}_m", f"{lo}-{hi} m")
    return ("elevation_gt_3000_m", "> 3000 m")


_ANALYTE = re.compile(r"^(?P<an>[^(]+?)\s*(\((?P<un>[^)]*)\))?$")

# ---------------------------------------------------------------- CSV + footer
# Every GEOROC CSV ends with single-field footer lines:
#   Abbreviations: MET: METAMORPHIC ROCK; ...
#   References:
#   [2212] KAY R. W.: ALEUTIAN MAGNESIAN ANDESITES ... [1978] 117-132 doi: 10.1016/...
# The reference block is the per-sample lineage: the CITATIONS column of a data
# row holds the "[2212]"-style keys, so year and DOI can be attached to the exact
# sample they came from instead of being left blank or faked.
_REF_LINE = re.compile(r"^\[(?P<key>[^\]]+)\]")
_REF_YEAR = re.compile(r"\[((?:19|20)\d{2})\]")
_REF_DOI = re.compile(r"doi:\s*(\S+)", re.I)
_CIT_KEY = re.compile(r"\[([^\]]+)\]")


def _read_georoc_csv(path: str) -> tuple[pd.DataFrame, dict[str, tuple[str, str]]]:
    """Return (data rows only, {citation key: (year, doi)}) for one GEOROC CSV.

    Splits the file at the footer instead of trusting a parser to cope with it:
    a data row has the full header width, a footer line has one field.
    """
    import csv as _csv

    refs: dict[str, tuple[str, str]] = {}
    rows: list[list[str]] = []
    with open(path, encoding="latin-1", newline="") as fh:
        r = _csv.reader(fh)
        header = next(r)
        width = len(header)
        for row in r:
            if len(row) == width:
                rows.append(row)
                continue
            line = row[0] if row else ""
            m = _REF_LINE.match(line.strip())
            if m:
                y = _REF_YEAR.search(line)
                d = _REF_DOI.search(line)
                refs[m.group(1).strip()] = (
                    y.group(1) if y else "",
                    (d.group(1).rstrip(".,;") if d else ""))
    return pd.DataFrame(rows, columns=header, dtype=str), refs


def _parse_analyte(col: str):
    m = _ANALYTE.match(col.strip())
    if not m:
        return None
    an = m.group("an").strip()
    if not an:
        return None
    return an, (m.group("un") or "").strip()


# ---------------------------------------------------------------- build
def harvest_georoc() -> pd.DataFrame:
    files = _ensure_raw()
    print(f"[georoc] {len(files)} CSV files across "
          f"{len({r for r, _ in files})} rock types")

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

    def add(bucket, h, r, t, rtx, ht, tt, prov, year="", doi=DATASET_DOI):
        rel_text.setdefault(r, rtx)
        bucket.append((h, r, t, rtx, ht, tt, prov, year, doi))

    # ---- pass 1: read every file, collect sample metadata + analyte values
    samples: list[dict] = []
    values: list[tuple] = []          # (uid, analyte, unit, value)
    seen_uid: set[str] = set()
    dup_uid = 0

    citations: dict[str, tuple[str, str]] = {}
    for rock_type, path in files:
        d, refs = _read_georoc_csv(path)
        citations.update(refs)
        d = d[d["UNIQUE_ID"].map(_clean) != ""]
        if d.empty:
            continue
        analyte_cols = [c for c in d.columns if c.strip() not in _META_COLS
                        and _parse_analyte(c)]
        for rec in d.to_dict("records"):
            uid = _clean(rec.get("UNIQUE_ID"))
            if not uid or uid in seen_uid:
                dup_uid += 1
                continue
            seen_uid.add(uid)
            samples.append({"uid": uid, "rock_type": rock_type, "rec": rec,
                            "cols": analyte_cols})
        print(f"  {os.path.basename(path):48s} {len(d):7,} rows "
              f"({len(analyte_cols)} analyte cols)", flush=True)
    print(f"[georoc] {len(samples):,} distinct samples "
          f"({dup_uid:,} duplicate/blank UNIQUE_IDs dropped)")

    # ---- deterministic uniform-stride sample subsample ------------------
    samples.sort(key=lambda s: (s["rock_type"], s["uid"]))
    stride = max(1, len(samples) // TARGET_SAMPLES)
    kept = samples[::stride]
    # id injectivity: UNIQUE_ID -> samp id must not collapse
    sids = [f"samp:georoc_{_slug(s['uid'])}" for s in kept]
    assert len(set(sids)) == len(kept), \
        "sample id map not injective -- UNIQUE_IDs would silently merge"
    print(f"[georoc] sample stride {stride} -> {len(kept):,} samples kept")

    # ---- sample metadata triples ---------------------------------------
    _SIMPLE = [
        ("TECTONIC SETTING", "in_tectonic_setting", "in tectonic setting", "tectonic", None),
        ("ROCK NAME", "has_rock_name", "has rock name", "rockname", None),
        ("ROCK TEXTURE", "has_rock_texture", "has rock texture", "texture", None),
        ("MINERAL", "has_mineral", "has mineral", "mineral", None),
        ("GEOL.", "has_rock_class", "has rock class", "rockclass", _GEOL),
        ("MATERIAL", "has_material", "has material", "material", _MATERIAL),
        ("LAND OR SEA", "in_land_or_sea", "in land or sea", "setting", _LANDSEA),
        ("ALTERATION", "has_alteration", "has alteration", "alteration", _ALTER),
    ]
    sample_ref: dict[str, tuple[str, str]] = {}
    for s in kept:
        uid, rec = s["uid"], s["rec"]
        sid = node(f"samp:georoc_{_slug(uid)}",
                   _clean(rec.get("SAMPLE NAME")) or f"GEOROC sample {uid}", "Sample")
        prov = f"georoc#{uid}"
        # CITATIONS holds "[2212]"-style keys resolved by the CSV footer; take the
        # first key that resolves.  Falls back to the compilation DOI, never faked.
        yr, doi = "", DATASET_DOI
        for key in _CIT_KEY.findall(str(rec.get("CITATIONS") or "")):
            if key.strip() in citations:
                y, d = citations[key.strip()]
                yr, doi = y, (d or DATASET_DOI)
                break
        sample_ref[uid] = (yr, doi)
        rt = cnode("rock", s["rock_type"])
        if rt:
            add(meta_rows, sid, "has_matrix", rt, "has matrix",
                "Sample", "Class", prov, yr, doi)
        # GEOROC locality is a " / "-delimited hierarchy: keep it as a chain
        parts = [p.strip() for p in _clean(rec.get("LOCATION")).split("/") if p.strip()]
        prev = None
        for i, p in enumerate(parts):
            lid = node("loc:" + "/".join(_slug(x) for x in parts[:i + 1]), p, "Location")
            if prev:
                add(meta_rows, lid, "part_of_location", prev, "part of location",
                    "Location", "Location", f"georoc#loc/{lid}", "", DATASET_DOI)
            prev = lid
        if prev:
            add(meta_rows, sid, "collected_at", prev, "collected at",
                "Sample", "Location", prov, yr, doi)
        for col, rid, rtx, ns, table in _SIMPLE:
            raw = _clean(rec.get(col))
            if not raw:
                continue
            txt = table.get(raw.upper(), raw) if table else raw
            t = cnode(ns, txt)
            if t:
                add(meta_rows, sid, rid, t, rtx, "Sample", "Class", prov, yr, doi)
        ab = _age_bin(rec.get("MIN. AGE (YRS.)")) or _age_bin(rec.get("MAX. AGE (YRS.)"))
        if ab:
            t = node(f"bin:{ab[0]}", ab[1], "Bin")
            add(meta_rows, sid, "has_age_bin", t, "has age bin",
                "Sample", "Bin", prov, yr, doi)
        eb = _elev_bin(rec.get("ELEVATION MIN")) or _elev_bin(rec.get("ELEVATION MAX"))
        if eb:
            t = node(f"bin:{eb[0]}", eb[1], "Bin")
            add(meta_rows, sid, "has_elevation_bin", t, "has elevation bin",
                "Sample", "Bin", prov, yr, doi)
        # analyte values of this retained sample
        for c in s["cols"]:
            v = _num(rec.get(c))
            if v is None:
                continue
            an, un = _parse_analyte(c)
            values.append((uid, an, un, v))
    print(f"[georoc] sample-metadata layer: {len(meta_rows):,} triples; "
          f"{len(values):,} analyte values available")

    # ---- second uniform stride over analyses ----------------------------
    vd = pd.DataFrame(values, columns=["uid", "analyte", "unit", "value"])
    vd = vd.sort_values(["uid", "analyte"], kind="mergesort").reset_index(drop=True)
    budget = TRIPLE_CAP - len(meta_rows)
    vstride = 1
    while len(vd[::vstride]) * 3 > budget:      # 3 triples per measurement event
        vstride += 1
    vd = vd.iloc[::vstride].reset_index(drop=True)
    print(f"[georoc] analysis stride {vstride} -> {len(vd):,} measurement events "
          f"(budget {budget:,} triples)")

    # ---- quantile bins per (analyte, unit) ------------------------------
    def _fmt(x: float) -> str:
        return f"{x:.4g}"

    edges_by: dict[tuple, list] = {}
    for (an, un), g in vd.groupby(["analyte", "unit"], sort=True):
        v = g["value"]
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
        us = _slug(un) or "ratio"
        return (f"{_slug(an)}_{_fmt(lo)}_{_fmt(hi)}_{us}",
                f"{_fmt(lo)}-{_fmt(hi)} {un}".strip())

    for r in vd.itertuples(index=False):
        sid = f"samp:georoc_{_slug(r.uid)}"
        mid = node(f"meas:georoc_{_slug(r.uid)}_{_slug(r.analyte)}",
                   f"{r.analyte} analysis of GEOROC sample {r.uid}", "Measurement")
        prov = f"georoc#{r.uid}/{r.analyte}"
        yr, doi = sample_ref.get(r.uid, ("", DATASET_DOI))
        add(ana_rows, sid, "has_measurement", mid, "has measurement",
            "Sample", "Measurement", prov, yr, doi)
        a = r.analyte.lower()
        if a in _ELEMENTS:
            # elem: nodes are shared, so use the canonical symbol casing
            # ("SR" as GEOROC writes it -> "Sr"), not the source table's casing.
            t = node(f"elem:{a}", a[:1].upper() + a[1:], "Element")
            add(ana_rows, mid, "measured_element", t, "measured element",
                "Measurement", "Element", prov, yr, doi)
        else:
            t = cnode("analyte", r.analyte)
            if t:
                add(ana_rows, mid, "measured_analyte", t, "measured analyte",
                    "Measurement", "Class", prov, yr, doi)
        b = bin_of(r.analyte, r.unit, r.value)
        if b:
            t = node(f"bin:{b[0]}", b[1], "Bin")
            add(ana_rows, mid, "has_result_bin", t, "has result bin",
                "Measurement", "Bin", prov, yr, doi)

    # ---- assemble --------------------------------------------------------
    rows = meta_rows + ana_rows
    triples = pd.DataFrame(
        [(h, r, t, ent_text[h], rtx, ent_text[t], ht, tt,
          SOURCE_DOMAIN, prov, y, doi)
         for (h, r, t, rtx, ht, tt, prov, y, doi) in rows], columns=COLS)
    triples = triples[triples.head_id != triples.tail_id]
    triples = triples.drop_duplicates().reset_index(drop=True)

    merged = {k: sorted(v) for k, v in id_sources.items()
              if len({s.lower() for s in v}) > 1}
    print(f"[georoc] id map: {len(id_sources):,} ids; {len(merged)} received "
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

    yn = int((triples["year"].astype(str).str.len() > 0).sum())
    dn = int((triples["doi"] != DATASET_DOI).sum())
    print(f"  {len(citations):,} footer references parsed; year on {yn:,} triples, "
          f"a per-reference DOI on {dn:,} (rest fall back to the compilation DOI)")
    print(f"[georoc] {len(triples):,} triples | {len(ents):,} entities | "
          f"{len(rels)} relations   *** CC-BY-SA 4.0 -- SHARE-ALIKE LAYER ***")
    print("  triples by relation:")
    for r, n in triples.relation_id.value_counts().items():
        print(f"    {r:26s} {n:,}")
    print("  entities by type:")
    for t, n in ents["type"].value_counts().items():
        print(f"    {t:14s} {n:,}")
    return triples


if __name__ == "__main__":
    harvest_georoc()
