"""Phase 0 -- GEOTRACES IDP2021v2 harvest (seawater trace-element & isotope geochemistry).

Source
------
GEOTRACES Intermediate Data Product 2021 version 2 (IDP2021v2), Seawater Discrete
Sample dataset.  Distributed by the GEOTRACES International Data Assembly Centre at
the British Oceanographic Data Centre (BODC) through the BODC Published Data Library.

  Landing / DOI : https://doi.org/10.5285/ff46f034-f47c-05f9-e053-6c86abc0dc7e
                  -> https://www.bodc.ac.uk/data/published_data_library/catalogue/
                     10.5285/ff46f034-f47c-05f9-e053-6c86abc0dc7e/
  Product page  : https://www.geotraces.org/geotraces-intermediate-data-product-2021/
  Discrete file : GEOTRACES_IDP2021_Seawater_Discrete_Sample_Data_v2.csv
                  (ODV spreadsheet ASCII; 1,188 columns, 105,417 bottle rows)

Download (openly scriptable -- NO login, NO account, anonymous)
---------------------------------------------------------------
IDP2021 is open access.  The BODC Published Data Library serves the data package
through a "BODCACS" prepare/check flow behind its single-page app.  There is NO
interactive data-use-agreement wall on the file bytes -- the Fair Data Use
Statement is a PDF bundled inside the package, not a click-through gate.  The flow
(reproduced here) is:
  1. POST  <api>/download/prepare/<uuid>   (empty JSON body) -> {"submitstatus":"success"}
  2. POST  <api>/download/check/<uuid>     (empty JSON body) -> {"status":"ready",
                                                                 "filename":"<zip>"}
  3. GET   <catalogue>/<doi>/<filename>    -> the 236 MB package zip
where <uuid> = ff46f034-f47c-05f9-e053-6c86abc0dc7e and <api> =
https://www.bodc.ac.uk/data/published_data_library/api .  The package zip nests
per-domain zips; we pull only the seawater ASCII discrete-sample CSV.

License (VERIFIED, read from the BODC PDL catalogue API)
--------------------------------------------------------
  GET <api>/doi/ff46f034-f47c-05f9-e053-6c86abc0dc7e
  -> .licence == {"url": "https://creativecommons.org/licenses/by/4.0/",
                  "name": "CC-BY 4.0 Licence"}
CC-BY-4.0 is permissive and redistributable (harvest conventions section 6).  Attribution:
"GEOTRACES Intermediate Data Product Group (2023). The GEOTRACES Intermediate Data
Product 2021 version 2 (IDP2021v2). NERC, British Oceanographic Data Centre, National
Oceanography Centre, Liverpool. doi:10.5285/ff46f034-f47c-05f9-e053-6c86abc0dc7e".

What the triples encode -- the "sample" is one TEI measurement
--------------------------------------------------------------
A bottle row carries many trace-element-and-isotope (TEI) concentration columns.  To
keep each element bound to its own concentration, one "sample" node is minted per
(bottle x TEI-variable) measurement, matching the target schema exactly:

  samp:geotraces_<cruise>_<stn>_<bottle>_<var>
      --collected_at_station-->  station:<cruise>_<stn>   (connector for graph linkage)
      --measures_element-->      elem:fe                  (periodic-table BRIDGE)
      --has_concentration_bin--> bin:conc_<var>_<lo>_<hi>_<unit>
      --at_depth_bin-->          bin:depth_<lo>_<hi>_m
  station:<cruise>_<stn>
      --sampled_on_cruise-->     cruise:<slug>
      --in_ocean_basin-->        class:basin/<slug>

`collected_at_station` is added (beyond the five target patterns) so the sample-side
and station-side of the graph are connected -- it is a real fact (the measurement was
taken at that station), not fabricated.

elem:<symbol> is the corpus-wide periodic-table bridge (shared with georoc, tmqm,
supercon, ...): the base element token of the TEI variable, lowercased for the id and
proper-cased for the text (Fe, Th, Cs, Pu, Ra ...).  Isotope/species variables
(Cs_137, Th_230, Pu_239, Fe_II, Hg_Me, Cu_Cu') all fold onto their base element.

Quality control
---------------
Only SeaDataNet quality flags 1 (good) and 2 (probably good) are kept.  Flags
3/4 (bad), 6 (below detection), 5/7/8 and non-numeric are dropped so binned
distributions reflect only trustworthy values.  258,351 of 270,695 non-empty TEI
cells survive.

Binning -- QUARTILES (as required by the task brief)
----------------------------------------------------
* concentration: QUARTILE bins computed PER TEI variable-column (mandatory -- the
  columns mix nmol/kg, pmol/kg, fmol/kg, umol/kg, uBq/kg, mBq/kg, atoms/kg, so a
  single global binning would be meaningless).  Bins are NAMED with their real
  numeric edges + unit: bin:conc_fe_d_conc_bottle_0.12_0.45_nmol_kg -> "0.12-0.45 nmol/kg".
* depth: QUARTILE bins over the retained measurements' sample depth (metres).

Ocean basin
-----------
Derived from the GEOTRACES section-code convention (the letter after "G" in the
Cruise field): A=Atlantic, P=Pacific, I=Indian, N=Arctic, S=Southern.  The one
ambiguous family is GIPY ("GEOTRACES International Polar Year"), which spans both
poles; it is resolved per cruise by the sign of its mean station latitude
(>=0 -> Arctic, <0 -> Southern).  No coordinate-based basin guessing is used for the
non-polar sections -- the section code is the authoritative GEOTRACES metadata.

Provenance / year / doi
-----------------------
provenance = "geotraces#<bottle>/<var>" (measurements) or
             "geotraces#station/<cruise>_<stn>" (station metadata).
year       = the calendar year of the bottle's own sampling datetime (real, per row).
doi        = the dataset DOI 10.5285/ff46f034-f47c-05f9-e053-6c86abc0dc7e (single
             product DOI; the IDP has no per-sample DOIs).

Size
----
258,351 retained measurements x 4 triples + 3,268 stations x 2 ~= 1.04M triples --
under the ~2M cap, so the FULL good-quality dataset is used (no subsampling).

Additive contract: writes only under data/{raw,processed}/geotraces/.

Run:
    python -m data_pipeline.harvest_geotraces
"""
from __future__ import annotations

import csv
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
RAW = os.path.join(DATA_ROOT, "raw", "geotraces")
PROC = os.path.join(DATA_ROOT, "processed", "geotraces")

BODC = "https://www.bodc.ac.uk"
API = f"{BODC}/data/published_data_library/api"
UUID = "ff46f034-f47c-05f9-e053-6c86abc0dc7e"
DATASET_DOI = "10.5285/ff46f034-f47c-05f9-e053-6c86abc0dc7e"
LICENSE_NAME = "CC-BY 4.0 Licence"
SOURCE_DOMAIN = "geotraces"
CSV_NAME = "GEOTRACES_IDP2021_Seawater_Discrete_Sample_Data_v2.csv"
N_QUANTILES = 4  # quartiles

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi"]

# canonical element symbols (periodic-table bridge)
_ELEMENTS = {
    "h", "he", "li", "be", "b", "c", "n", "o", "f", "ne", "na", "mg", "al", "si",
    "p", "s", "cl", "ar", "k", "ca", "sc", "ti", "v", "cr", "mn", "fe", "co",
    "ni", "cu", "zn", "ga", "ge", "as", "se", "br", "kr", "rb", "sr", "y", "zr",
    "nb", "mo", "tc", "ru", "rh", "pd", "ag", "cd", "in", "sn", "sb", "te", "i",
    "xe", "cs", "ba", "la", "ce", "pr", "nd", "pm", "sm", "eu", "gd", "tb", "dy",
    "ho", "er", "tm", "yb", "lu", "hf", "ta", "w", "re", "os", "ir", "pt", "au",
    "hg", "tl", "pb", "bi", "po", "at", "rn", "fr", "ra", "ac", "th", "pa", "u",
    "np", "pu",
}
_BASIN = {"a": "Atlantic Ocean", "p": "Pacific Ocean", "i": "Indian Ocean",
          "n": "Arctic Ocean", "s": "Southern Ocean"}
_CONC_RE = re.compile(r"^([A-Za-z][A-Za-z0-9]*)_.*CONC_")


# ---------------------------------------------------------------- download
def _download(url: str, dest: str) -> None:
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


def _post_json(url: str) -> dict:
    if shutil.which("curl"):
        rc = subprocess.run(["curl", "-sS", "--fail", "--max-time", "120",
                             "-X", "POST", "-H", "Content-Type: application/json",
                             "-d", "{}", url], capture_output=True, text=True)
        if rc.returncode != 0:
            raise RuntimeError(f"POST failed {url}: {rc.stderr.strip()}")
        return json.loads(rc.stdout)
    req = urllib.request.Request(url, data=b"{}",
                                 headers={"Content-Type": "application/json"},
                                 method="POST")
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())


def _verify_license() -> None:
    meta_path = os.path.join(RAW, "catalogue_doi.json")
    if not os.path.exists(meta_path):
        _download(f"{API}/doi/{UUID}", meta_path)
    with open(meta_path) as fh:
        meta = json.load(fh)
    lic = (meta.get("licence") or {}).get("name")
    assert lic == LICENSE_NAME, \
        f"GEOTRACES license changed: {lic!r} -- STOP and re-check redistribution terms"
    print(f"[geotraces] license verified from BODC PDL API: {lic}")


def _ensure_raw() -> str:
    """Fetch the IDP2021v2 package via the BODCACS flow, extract the seawater
    discrete-sample CSV.  Returns the CSV path."""
    os.makedirs(RAW, exist_ok=True)
    csv_path = os.path.join(RAW, CSV_NAME)
    if os.path.exists(csv_path):
        return csv_path

    _verify_license()

    # 1/2. prepare + check -> filename
    assert _post_json(f"{API}/download/prepare/{UUID}").get("submitstatus") == "success", \
        "BODCACS prepare did not report success"
    chk = _post_json(f"{API}/download/check/{UUID}")
    assert chk.get("status") == "ready" and chk.get("filename"), \
        f"BODCACS check not ready: {chk!r}"
    pkg_name = chk["filename"]

    # 3. download package zip
    pkg = os.path.join(RAW, pkg_name)
    if not os.path.exists(pkg):
        url = f"{BODC}/data/published_data_library/catalogue/{DATASET_DOI}/{pkg_name}"
        print(f"[geotraces] downloading package {pkg_name} ...", flush=True)
        _download(url, pkg)
    print(f"  package: {os.path.getsize(pkg) / 1e6:.1f} MB")

    # nested extraction: package -> seawater_ascii.zip -> discrete.zip -> CSV
    import zipfile

    def _member(zf, needle):
        for n in zf.namelist():
            if n.endswith(needle):
                return n
        raise KeyError(f"{needle} not in {zf.filename}")

    with zipfile.ZipFile(pkg) as z0:
        sw = _member(z0, "GEOTRACES_IDP2021_v2_seawater_ascii.zip")
        sw_path = os.path.join(RAW, "seawater_ascii.zip")
        with z0.open(sw) as src, open(sw_path, "wb") as dst:
            shutil.copyfileobj(src, dst)
    with zipfile.ZipFile(sw_path) as z1:
        ds = _member(z1, "GEOTRACES_IDP2021_Seawater_Discrete_Sample_Data_v2.zip")
        ds_path = os.path.join(RAW, "discrete.zip")
        with z1.open(ds) as src, open(ds_path, "wb") as dst:
            shutil.copyfileobj(src, dst)
    with zipfile.ZipFile(ds_path) as z2:
        member = _member(z2, CSV_NAME)
        with z2.open(member) as src, open(csv_path, "wb") as dst:
            shutil.copyfileobj(src, dst)
    print(f"  extracted {CSV_NAME} ({os.path.getsize(csv_path) / 1e6:.1f} MB)")
    return csv_path


# ---------------------------------------------------------------- normalisation
_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-.]+")


def _slug(s) -> str:
    s = "" if s is None else str(s)
    s = _WS.sub("_", s.strip().lower())
    s = _IDBAD.sub("_", s)
    return re.sub(r"_+", "_", s).strip("_")


def _fmt(x: float) -> str:
    return f"{x:.4g}"


def _num(v):
    s = "" if v is None else str(v).strip()
    if not s:
        return None
    try:
        f = float(s)
    except ValueError:
        return None
    return None if f != f else f


def _quartile_edges(vals: list[float]) -> list[float]:
    s = pd.Series(vals)
    q = min(N_QUANTILES, max(2, s.nunique()))
    e = sorted(set(s.quantile([i / q for i in range(q + 1)]).tolist()))
    return e if len(e) >= 2 else []


def _bin_of(edges: list[float], val: float) -> tuple[float, float]:
    for lo, hi in zip(edges, edges[1:]):
        if lo <= val <= hi:
            return lo, hi
    return (edges[0], edges[1]) if val < edges[0] else (edges[-2], edges[-1])


# ---------------------------------------------------------------- build
def harvest_geotraces() -> pd.DataFrame:
    csv_path = _ensure_raw()

    with open(csv_path, encoding="latin-1", newline="") as fh:
        header = next(csv.reader(fh))
    i_cruise = header.index("Cruise")
    i_station = [i for i, c in enumerate(header) if c.startswith("Station")][0]
    i_dt = header.index("yyyy-mm-ddThh:mm:ss.sss")
    i_lat = header.index("Latitude [degrees_north]")
    i_depth = header.index("DEPTH [m]")
    i_bottle = [i for i, c in enumerate(header) if c.startswith("BODC Bottle Number")][0]

    # TEI concentration columns: (value_idx, qv_idx, colstem, unit, element)
    conc_cols = []
    for i, c in enumerate(header):
        if c.startswith("QV:"):
            continue
        m = _CONC_RE.match(c)
        if not m or m.group(1).lower() not in _ELEMENTS:
            continue
        stem = c.split(" [", 1)[0].strip()
        unit = ""
        um = re.search(r"\[([^\]]*)\]", c)
        if um:
            unit = um.group(1).strip()
        conc_cols.append((i, i + 1, stem, unit, m.group(1).lower()))
    print(f"[geotraces] {len(conc_cols)} element concentration columns")

    # ---- pass 1: stream rows, collect measurements + station meta ----------
    # A few BODC bottle numbers recur across replicate rows, so each measurement is
    # keyed by the deterministic CSV data-row ordinal (one row = one sampling event),
    # which is injective; the real bottle number is kept in text + provenance.
    measurements = []   # (rowidx, cruise, stn, bottle, colstem, colslug, unit, elem, value, depth, year)
    stations: dict[tuple, dict] = {}
    cruise_lat: dict[str, list[float]] = {}
    n_rows = 0
    with open(csv_path, encoding="latin-1", newline="") as fh:
        r = csv.reader(fh)
        next(r)
        for rowidx, row in enumerate(r):
            n_rows += 1
            if len(row) <= i_bottle:
                continue
            cruise = row[i_cruise].strip()
            stn = row[i_station].strip()
            if not cruise or not stn:
                continue
            skey = (cruise, stn)
            year = row[i_dt][:4]
            year = int(year) if year.isdigit() else None
            lat = _num(row[i_lat])
            if lat is not None:
                cruise_lat.setdefault(cruise, []).append(lat)
            st = stations.get(skey)
            if st is None:
                stations[skey] = {"cruise": cruise, "year": year}
            elif st["year"] is None and year is not None:
                st["year"] = year
            depth = _num(row[i_depth])
            bottle = row[i_bottle].strip() or f"{_slug(cruise)}_{_slug(stn)}_r{n_rows}"
            for vi, qi, stem, unit, elem in conc_cols:
                if qi >= len(row):
                    continue
                if row[qi].strip() not in ("1", "2"):
                    continue
                val = _num(row[vi])
                if val is None:
                    continue
                measurements.append((rowidx, cruise, stn, bottle, stem, _slug(stem),
                                     unit, elem, val, depth, year))
    print(f"[geotraces] {n_rows:,} bottle rows -> {len(measurements):,} good measurements; "
          f"{len(stations):,} stations")

    # ---- resolve ocean basin per cruise ------------------------------------
    def basin_of(cruise: str) -> tuple[str, str]:
        c = cruise.upper()
        if c.startswith("GIPY"):
            lats = cruise_lat.get(cruise, [0.0])
            mean = sum(lats) / len(lats)
            name = "Arctic Ocean" if mean >= 0 else "Southern Ocean"
        else:
            name = _BASIN[c[1].lower()]
        return _slug(name), name

    # ---- quartile edges ----------------------------------------------------
    depth_vals = [m[9] for m in measurements if m[9] is not None]
    depth_edges = _quartile_edges(depth_vals)
    print(f"[geotraces] depth quartile edges (m): "
          f"{[round(x, 1) for x in depth_edges]}")

    conc_vals: dict[str, list[float]] = {}
    for m in measurements:
        conc_vals.setdefault(m[5], []).append(m[8])
    conc_edges = {k: _quartile_edges(v) for k, v in conc_vals.items()}
    conc_edges = {k: e for k, e in conc_edges.items() if e}

    # ---- emit triples ------------------------------------------------------
    ent_text: dict[str, str] = {}
    ent_type: dict[str, str] = {}
    rel_text: dict[str, str] = {}
    rows: list[tuple] = []

    def node(eid: str, text: str, etype: str) -> str:
        if eid not in ent_text:
            ent_text[eid] = text
            ent_type[eid] = etype
        return eid

    def add(h, r, t, rtx, ht, tt, prov, year, doi=DATASET_DOI):
        rel_text.setdefault(r, rtx)
        rows.append((h, r, t, rtx, ht, tt, prov, year, doi))

    # station metadata triples
    for (cruise, stn), meta in stations.items():
        cslug, cname = _slug(cruise), cruise
        sid = node(f"station:{cslug}_{_slug(stn)}", f"Station {stn} ({cruise})", "Station")
        cid = node(f"cruise:{cslug}", cname, "Cruise")
        bslug, bname = basin_of(cruise)
        bid = node(f"class:basin/{bslug}", bname, "Class")
        yr = meta["year"]
        sprov = f"geotraces#station/{cslug}_{_slug(stn)}"
        add(sid, "sampled_on_cruise", cid, "sampled on cruise",
            "Station", "Cruise", sprov, yr)
        add(sid, "in_ocean_basin", bid, "in ocean basin",
            "Station", "Class", sprov, yr)

    # measurement (sample) triples
    dropped = 0
    sample_seen: set[str] = set()
    for (rowidx, cruise, stn, bottle, stem, cslug_col, unit, elem, val, depth, year) in measurements:
        edges = conc_edges.get(cslug_col)
        if not edges:
            dropped += 1
            continue
        cs, ss = _slug(cruise), _slug(stn)
        sample_id = f"samp:geotraces_r{rowidx}_{cslug_col}"
        assert sample_id not in sample_seen, f"non-injective sample id {sample_id}"
        sample_seen.add(sample_id)
        stext = f"{stem} @ bottle {bottle} ({cruise} stn {stn})"
        node(sample_id, stext, "Sample")
        prov = f"geotraces#{bottle}/{stem}"
        # link to station (connector)
        st_id = f"station:{cs}_{ss}"
        add(sample_id, "collected_at_station", st_id, "collected at station",
            "Sample", "Station", prov, year)
        # element (periodic-table bridge)
        eid = node(f"elem:{elem}", elem[:1].upper() + elem[1:], "Element")
        add(sample_id, "measures_element", eid, "measures element",
            "Sample", "Element", prov, year)
        # concentration quartile bin
        lo, hi = _bin_of(edges, val)
        us = _slug(unit) or "ratio"
        bid = node(f"bin:conc_{cslug_col}_{_fmt(lo)}_{_fmt(hi)}_{us}",
                   f"{_fmt(lo)}-{_fmt(hi)} {unit}".strip(), "Bin")
        add(sample_id, "has_concentration_bin", bid, "has concentration bin",
            "Sample", "Bin", prov, year)
        # depth quartile bin
        if depth is not None and depth_edges:
            dlo, dhi = _bin_of(depth_edges, depth)
            dbid = node(f"bin:depth_{_fmt(dlo)}_{_fmt(dhi)}_m",
                        f"{_fmt(dlo)}-{_fmt(dhi)} m", "Bin")
            add(sample_id, "at_depth_bin", dbid, "at depth bin",
                "Sample", "Bin", prov, year)
    if dropped:
        print(f"[geotraces] {dropped} measurements dropped (single-value column, no bin)")

    # ---- assemble ----------------------------------------------------------
    triples = pd.DataFrame(
        [(h, r, t, ent_text[h], rtx, ent_text[t], ht, tt,
          SOURCE_DOMAIN, prov, y, DATASET_DOI)
         for (h, r, t, rtx, ht, tt, prov, y, doi) in rows], columns=COLS)
    triples = triples[triples.head_id != triples.tail_id]
    triples = triples.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    # year: nullable integer per spec ("int or null")
    triples["year"] = triples["year"].astype("Int64")

    used = set(triples.head_id) | set(triples.tail_id)
    ents = pd.DataFrame([(e, ent_text[e], ent_type[e]) for e in sorted(used)],
                        columns=["id", "text", "type"])
    rels = pd.DataFrame(sorted(rel_text.items()), columns=["relation_id", "relation_text"])
    rels = rels[rels.relation_id.isin(set(triples.relation_id))].reset_index(drop=True)

    os.makedirs(PROC, exist_ok=True)
    triples.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[geotraces] {len(triples):,} triples | {len(ents):,} entities | "
          f"{len(rels)} relations   (CC-BY-4.0)")
    print("  triples by relation:")
    for r, n in triples.relation_id.value_counts().items():
        print(f"    {r:24s} {n:,}")
    print("  entities by type:")
    for t, n in ents["type"].value_counts().items():
        print(f"    {t:10s} {n:,}")
    return triples


if __name__ == "__main__":
    harvest_geotraces()
