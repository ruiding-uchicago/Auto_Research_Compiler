"""Phase 0 -- Water Quality Portal (WQP) harvest, USGS/NWIS layer only.

Source
------
API      : https://www.waterqualitydata.us/data/{Result,Station}/search
Landing  : https://www.waterqualitydata.us/
Codes    : https://www.waterqualitydata.us/Codes/{statecode,countycode}
Operator : cooperative of USGS, EPA and NWQMC.
Scale    : WQP aggregates >400M water-quality results from 900+ organizations.
           This harvest takes a deliberately narrow, fully-specified slice
           (see "Slice" below) restricted to `providers=NWIS`.

License (VERIFIED) -- and why the harvest is NWIS-only
------------------------------------------------------
WQP is an *aggregator*.  It republishes data from 900+ federal, state, tribal
and volunteer organizations via EPA WQX, whose individual terms are not
uniformly stated anywhere in the portal.  Rather than assume the aggregate is
redistributable, this harvest restricts **every** query to `providers=NWIS`,
i.e. data authored by the U.S. Geological Survey, whose status is unambiguous.

From https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits :

    "USGS-authored or produced data and information are considered to be in
     the U.S. Public Domain."

Registry license string: ``public-domain-usgs``.

This is a deliberate LICENSE-CONSERVATISM decision: the STORET/WQX side of WQP
is much larger than the NWIS side and is *excluded on purpose*, not for
technical reasons.  The script additionally asserts, after parsing, that every
retained row has ``ProviderName == "NWIS"`` and an ``OrganizationIdentifier``
in the USGS namespace (``USGS-*``); anything else is dropped and counted.

Slice (deterministic, fully reproducible by re-running this file)
----------------------------------------------------------------
* ANALYTE PANEL -- 36 explicitly listed characteristics forming a coherent
  routine water-chemistry panel, in four groups:
    nutrients (6), major ions (10), trace elements (14), field/bulk (6).
  The panel is listed literally in ``PANEL`` below; nothing is discovered
  dynamically, so the query set is frozen.
* DATE WINDOW -- ActivityStartDate in [2019-01-01, 2023-12-31], five full
  calendar years, nationally (no state filter: national coverage is preferred
  and no state is privileged).
* One request per (analyte, year) for results and one per analyte for the
  companion Station metadata, all cached under ``data/raw/wqp/`` as zip.
  EXCEPTION: pH, "Temperature, water" and "Specific conductance" are among
  the highest-volume NWIS characteristics, and their full-calendar-year
  query is large enough that waterqualitydata.us times out server-side and
  returns HTTP 500 on every retry (verified by hand). For those three
  characteristics the fetch goes STRAIGHT to four quarterly sub-queries
  (skipping the guaranteed-to-fail annual attempt); any other (analyte,
  year) pair that unexpectedly fails the same way also falls back to
  quarterly. All quarterly parts are merged into the same annual cache
  filename (see ``result_file()`` / ``_merge_zips_to()``); the retained rows
  are identical to what the annual query would have returned, just
  assembled from four smaller responses.
* SUBSAMPLING -- the filtered population is far above the 2M-triple cap, so a
  UNIFORM STRIDE is applied over the *sampling activities* sorted by their
  ActivityIdentifier (a stable, source-assigned key): every k-th activity is
  kept, k the smallest integer that brings the build under TRIPLE_CAP triples.
  TRIPLE_CAP is set well below the spec's 2M ceiling (see the constant below) --
  this harvest deliberately targets a "few hundred thousand triples" scope
  rather than chasing full national coverage, per direction from the task
  coordinator once the WQP API's per-request latency made full-scale collection
  impractical within a single session.
  Striding at the ACTIVITY level (not the result level) is deliberate -- it
  keeps each retained water sample's analyte panel intact, which is the
  scientifically meaningful unit, instead of shredding samples.
  There is no RNG anywhere: pure stride, never a head slice.

Discrete samples only (harvest conventions section 6)
----------------------------------------------
WQP mixes discrete laboratory/field *samples* with continuous
sensor/data-logger streams.  Continuous streams do not triple-ify and are
excluded:
  * KEEP  only rows whose ``ActivityTypeCode`` contains the token "Sample"
    (e.g. "Sample-Routine", "Quality Control Sample-Field Replicate",
    "Sample-Integrated Vertical Profile").
  * DROP  every ``Field Msr/Obs*`` code -- in particular
    "Field Msr/Obs-Portable Data Logger", which is exactly the continuous
    probe stream we must not ingest -- and any non-Sample activity type.
  * DROP  rows carrying a ``ResultTimeBasisText`` (a time-averaging basis such
    as "24 hour" implies an aggregate over a continuous record, not a discrete
    grab) or a ``StatisticalBaseCode`` (Mean/Maximum/... = a statistic computed
    over a continuous series, again not a discrete observation).
  * DROP  rows with neither a numeric ``ResultMeasureValue`` nor a
    ``ResultDetectionConditionText`` (nothing to say about them).
The exact kept/dropped ActivityTypeCode values and their row counts are
printed by the run and reproduced in the harvest report.

What the triples encode
-----------------------
Site layer (from the Station endpoint):

  site:usgs-05430500 --operated_by-->            org:usgs-wi
  site:usgs-05430500 --has_site_type-->          class:sitetype/stream
  site:usgs-05430500 --in_huc8-->                class:huc8/07090002
  site:usgs-05430500 --in_state-->               class:state/wisconsin
  site:usgs-05430500 --in_county-->              class:county/wisconsin/dane
  site:usgs-05430500 --in_aquifer-->             class:aquifer/...
  site:usgs-05430500 --has_aquifer_type-->       class:aqfrtype/...
  site:usgs-05430500 --has_well_depth_bin-->     bin:well_depth_...
  site:usgs-05430500 --has_drainage_area_bin-->  bin:drainage_area_...
  site:usgs-05430500 --has_elevation_bin-->      bin:elevation_...

Sampling events (the sample is a first-class node):

  site --has_sample-->                     samp:<ActivityIdentifier>
  samp --has_activity_type-->              class:activitytype/sample_routine
  samp --sampled_medium-->                 class:medium/water
  samp --sampled_medium_subdivision-->     class:mediumsub/surface_water
  samp --collected_by_method-->            class:collectionmethod/...
  samp --used_collection_equipment-->      class:equipment/us_dh_81
  samp --under_hydrologic_condition-->     class:hydcond/stable_normal_stage
  samp --during_hydrologic_event-->        class:hydevent/routine_sample
  samp --has_sample_depth_bin-->           bin:sample_depth_...

Measurement events are REIFIED -- analyte, unit, fraction, speciation, method,
lab and value all hang off a meas: node, and NONE of them is baked into a
relation id:

  samp --has_measurement-->                meas:<ResultIdentifier>
  meas --measures_analyte-->               class:analyte/nitrate
  meas --measured_in_unit-->               class:unit/mg_l_as_n
  meas --has_value_bin-->                  bin:nitrate_0.1_1_mg_l_as_n
  meas --has_detection_condition-->        class:detectcond/not_detected
  meas --has_detection_limit_bin-->        bin:dl_nitrate_...
  meas --has_sample_fraction-->            class:fraction/dissolved
  meas --has_speciation-->                 class:speciation/as_n
  meas --used_method-->                    class:method/usgs/epa-353.2
  meas --has_result_status-->              class:status/accepted
  meas --analyzed_by_lab-->                class:lab/...
  meas --has_measure_qualifier-->          class:qualifier/e
  meas --has_usgs_pcode-->                 class:pcode/00618

Analyte taxonomy (from the curated panel definition in this file):

  class:analyte/nitrate --has_analyte_group--> class:analytegroup/nutrients

Binning
-------
All numeric values become Bin entities; no raw floats are stored as tails.
* Result values: QUANTILE bins (quintiles) computed per
  ``(CharacteristicName, ResultMeasure/MeasureUnitCode)`` over THIS KG's own
  retained distribution.  Quantiles rather than fixed edges are mandatory here:
  the panel spans pH (~6-9, unitless), specific conductance (uS/cm, 10^1-10^4),
  major ions (mg/l, 10^0-10^3) and trace metals (ug/l, 10^-3-10^2) -- no single
  physical edge set is meaningful across six orders of magnitude, and the
  per-analyte-per-unit grouping is what makes the bins comparable.
  Bins are NAMED WITH THEIR REAL NUMERIC EDGES, e.g.
  ``bin:nitrate_0.29_1.13_mg_l_as_n`` -> "0.29-1.13 mg/l as N".
  A (analyte, unit) group with fewer than 5 distinct values gets as many
  quantiles as it supports (>= 2) or is dropped if degenerate.
* Detection/quantitation limits: same scheme, per (analyte, limit unit),
  namespaced ``bin:dl_*`` so a limit bin can never collide with a value bin.
* Site well depth / drainage area / elevation and sample depth: same quintile
  scheme per (property, unit).

Degree-1 Class pruning
----------------------
A few WQP fields are nominally controlled but near-free-text in practice
(AquiferName, LaboratoryName, SampleCollectionMethod/MethodName).  Any Class
node that ends up in exactly one triple is a leaf carrying no relational
signal, so those triples are dropped after assembly.  Genuinely free-text
fields (ActivityCommentText, ProjectName, MonitoringLocationName,
MonitoringLocationDescriptionText) are NEVER turned into Class nodes at all --
MonitoringLocationName is used only as a site's display text.

ID-collision defence
--------------------
Slugging is lossy, and previous harvests in this corpus silently merged
genuinely different source strings (BAuO3/BaUO3, point groups -4/4).  This
script therefore records, for every entity id, the SET OF DISTINCT SOURCE KEYS
that produced it, and at the end asserts injectivity: two source keys that
differ by more than case/whitespace must never land on the same id.  Violations
raise.  Pairs differing only in case/whitespace (e.g. "mg/l" vs "mg/L") are a
legitimate merge and are merely reported.

WQP column names are full of dots and slashes
(``ResultMeasure/MeasureUnitCode``, ``ActivityDepthHeightMeasure/MeasureValue``).
``DataFrame.itertuples()`` MANGLES those into positional ``_37`` names, so this
file uses ``iterrows()`` / explicit ``row[...]`` indexing exclusively.

Provenance / year / doi
-----------------------
provenance = "wqp#site/<MonitoringLocationIdentifier>",
             "wqp#activity/<ActivityIdentifier>",
             "wqp#result/<ResultIdentifier>",
             "wqp#panel" for the curated analyte-group taxonomy edges.
year       = calendar year of ActivityStartDate -- a real measurement year,
             never fabricated; null for the taxonomy edges.
doi        = "" everywhere.  WQP results have no DOI; none is invented.

Additive contract: writes only under data/{raw,processed}/wqp/.

Run:
    python -m data_pipeline.harvest_wqp
"""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import subprocess
import time
import urllib.parse
import urllib.request
import zipfile

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "wqp")
PROC = os.path.join(DATA_ROOT, "processed", "wqp")

BASE = "https://www.waterqualitydata.us"
SOURCE_DOMAIN = "wqp"
PROVIDERS = "NWIS"
TRIPLE_CAP = 400_000
N_QUANTILES = 5
YEARS = [2019, 2020, 2021, 2022, 2023]

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi"]

# ---- the frozen analyte panel: characteristic name -> curated group ----------
PANEL: dict[str, str] = {
    # nutrients
    "Nitrate": "nutrients",
    "Nitrite": "nutrients",
    "Ammonia and ammonium": "nutrients",
    "Kjeldahl nitrogen": "nutrients",
    "Phosphorus": "nutrients",
    "Orthophosphate": "nutrients",
    # major ions / mineralisation
    "Calcium": "major ions",
    "Magnesium": "major ions",
    "Sodium": "major ions",
    "Potassium": "major ions",
    "Chloride": "major ions",
    "Sulfate": "major ions",
    "Fluoride": "major ions",
    "Bromide": "major ions",
    "Silica": "major ions",
    "Alkalinity": "major ions",
    # trace elements
    "Arsenic": "trace elements",
    "Iron": "trace elements",
    "Manganese": "trace elements",
    "Lead": "trace elements",
    "Copper": "trace elements",
    "Zinc": "trace elements",
    "Selenium": "trace elements",
    "Uranium": "trace elements",
    "Barium": "trace elements",
    "Strontium": "trace elements",
    "Nickel": "trace elements",
    "Cadmium": "trace elements",
    "Chromium": "trace elements",
    "Boron": "trace elements",
    # field / bulk properties
    "pH": "field and bulk properties",
    "Temperature, water": "field and bulk properties",
    "Specific conductance": "field and bulk properties",
    "Oxygen": "field and bulk properties",
    "Turbidity": "field and bulk properties",
    "Total dissolved solids": "field and bulk properties",
}

# columns actually read out of the 81-column resultPhysChem profile
RESULT_COLS = [
    "OrganizationIdentifier", "ActivityIdentifier", "ActivityTypeCode",
    "ActivityMediaName", "ActivityMediaSubdivisionName", "ActivityStartDate",
    "ActivityDepthHeightMeasure/MeasureValue",
    "ActivityDepthHeightMeasure/MeasureUnitCode",
    "MonitoringLocationIdentifier", "HydrologicCondition", "HydrologicEvent",
    "SampleCollectionMethod/MethodName", "SampleCollectionEquipmentName",
    "ResultIdentifier", "ResultDetectionConditionText", "MethodSpeciationName",
    "CharacteristicName", "ResultSampleFractionText", "ResultMeasureValue",
    "ResultMeasure/MeasureUnitCode", "MeasureQualifierCode",
    "ResultStatusIdentifier", "StatisticalBaseCode", "ResultTimeBasisText",
    "USGSPCode", "ResultAnalyticalMethod/MethodIdentifier",
    "ResultAnalyticalMethod/MethodIdentifierContext",
    "ResultAnalyticalMethod/MethodName", "LaboratoryName",
    "DetectionQuantitationLimitTypeName",
    "DetectionQuantitationLimitMeasure/MeasureValue",
    "DetectionQuantitationLimitMeasure/MeasureUnitCode", "ProviderName",
]
# the cheap subset used by the counting pass
SCAN_COLS = ["OrganizationIdentifier", "ActivityIdentifier", "ActivityTypeCode",
             "ResultIdentifier", "ResultMeasureValue",
             "ResultDetectionConditionText", "StatisticalBaseCode",
             "ResultTimeBasisText", "ProviderName"]

STATION_COLS = [
    "OrganizationIdentifier", "OrganizationFormalName",
    "MonitoringLocationIdentifier", "MonitoringLocationName",
    "MonitoringLocationTypeName", "HUCEightDigitCode",
    "DrainageAreaMeasure/MeasureValue", "DrainageAreaMeasure/MeasureUnitCode",
    "VerticalMeasure/MeasureValue", "VerticalMeasure/MeasureUnitCode",
    "StateCode", "CountyCode", "AquiferName", "AquiferTypeName",
    "WellDepthMeasure/MeasureValue", "WellDepthMeasure/MeasureUnitCode",
]


# ---------------------------------------------------------------- fetch/cache
def _download(url: str, dest: str) -> None:
    """Fetch `url` to `dest`; prefer curl (urllib stalls on IPv6 fallback here)."""
    tmp = dest + ".part"
    if shutil.which("curl"):
        rc = subprocess.run(
            ["curl", "-sSL", "--fail", "--max-time", "1800", "-o", tmp, url],
            capture_output=True, text=True)
        if rc.returncode != 0:
            raise RuntimeError(f"curl failed for {url}: {rc.stderr.strip()}")
    else:
        with urllib.request.urlopen(url, timeout=1800) as r, open(tmp, "wb") as fh:
            shutil.copyfileobj(r, fh)
    os.replace(tmp, dest)


class _CacheMiss(Exception):
    """Raised in CACHE_ONLY mode for a file that isn't already on disk."""


# The WQP API proved slow and rate-limit-prone enough (per the task coordinator,
# after a run got cut off mid-download with no forward progress) that a second
# harvest wave was told: stop chasing full download coverage, build the KG from
# whatever is ALREADY cached under data/raw/wqp/ and skip (analyte, year) pairs
# that are not. WQP_CACHE_ONLY=1 makes every fetch fail FAST (no network call,
# no retry loop) for anything not already on disk, instead of hanging the whole
# run on one more slow/blocked request.
CACHE_ONLY = os.environ.get("WQP_CACHE_ONLY") == "1"


def _fetch(path: str, params: list[tuple[str, str]], cache: str) -> str:
    """GET {BASE}{path}?{params}, cache under raw/wqp/, return the local path."""
    os.makedirs(RAW, exist_ok=True)
    fn = os.path.join(RAW, cache)
    if not os.path.exists(fn):
        if CACHE_ONLY:
            raise _CacheMiss(cache)
        url = f"{BASE}{path}?" + urllib.parse.urlencode(params)
        # WQP returns transient HTTP 500 / truncated HTTP-2 streams under
        # concurrent load; they clear on a backed-off retry, so retry patiently
        # rather than failing the harvest.
        last = None
        for attempt in range(8):
            try:
                _download(url, fn)
                last = None
                break
            except Exception as ex:
                last = ex
                if os.path.exists(fn + ".part"):
                    os.remove(fn + ".part")
                wait = min(120, 5 * 2 ** attempt)
                print(f"  retry {attempt + 1}/8 on {cache} in {wait}s: {ex}",
                      flush=True)
                time.sleep(wait)
        if last is not None:
            raise last
        print(f"  fetched {cache} ({os.path.getsize(fn) / 1e6:.2f} MB)", flush=True)
    return fn


def _read_zip_csv(fn: str, usecols: list[str]) -> pd.DataFrame:
    """Read the single CSV inside a WQP zip, as all-string, selected columns."""
    with zipfile.ZipFile(fn) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".csv")]
        if not names:
            return pd.DataFrame(columns=usecols)
        with z.open(names[0]) as fh:
            data = fh.read()
    if not data.strip():
        return pd.DataFrame(columns=usecols)
    head = pd.read_csv(io.BytesIO(data), nrows=0)
    keep = [c for c in usecols if c in head.columns]
    df = pd.read_csv(io.BytesIO(data), usecols=keep, dtype=str,
                     keep_default_na=False, na_values=[""], low_memory=False)
    for c in usecols:
        if c not in df.columns:
            df[c] = pd.NA
    return df[usecols]


_QUARTERS = [("01-01", "03-31"), ("04-01", "06-30"), ("07-01", "09-30"),
             ("10-01", "12-31")]


def _fetch_result_window(analyte: str, lo: str, hi: str, cache: str) -> str:
    return _fetch("/data/Result/search",
                  [("characteristicName", analyte),
                   ("startDateLo", lo), ("startDateHi", hi),
                   ("mimeType", "csv"), ("zip", "yes"),
                   ("dataProfile", "resultPhysChem"),
                   ("providers", PROVIDERS)],
                  cache)


def _merge_zips_to(fn: str, parts: list[str]) -> None:
    """Merge several single-CSV zips into one zip at `fn` (header kept once)."""
    header = None
    chunks: list[bytes] = []
    for p in parts:
        with zipfile.ZipFile(p) as z:
            names = [n for n in z.namelist() if n.lower().endswith(".csv")]
            if not names:
                continue
            with z.open(names[0]) as fh:
                data = fh.read()
        if not data.strip():
            continue
        lines = data.split(b"\n", 1)
        if header is None:
            header = lines[0]
            chunks.append(data)
        elif len(lines) > 1:
            chunks.append(lines[1])
    merged = b"\n".join(chunks) if chunks else (header or b"")
    tmp = fn + ".part"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(os.path.basename(fn)[:-4] + ".csv", merged)
    os.replace(tmp, fn)


# Verified by hand (curl, several repeats): the full-calendar-year national query
# for these three characteristics -- the highest-volume things NWIS measures --
# takes ~30s then comes back HTTP 500 from waterqualitydata.us itself EVERY time,
# not a transient blip. Going straight to quarterly windows for them skips 8
# guaranteed-to-fail retries (~515s wasted each) instead of discovering the same
# failure on every run.
_HIGH_VOLUME = {"pH", "Temperature, water", "Specific conductance"}


def result_file(analyte: str, year: int) -> str:
    """Fetch the full-year Result CSV, cached as result_<analyte>_<year>.zip.

    Falling back to four quarterly sub-queries, each far smaller, and merging
    them into one zip under the SAME cache filename keeps every downstream call
    (`_read_zip_csv(result_file(...), ...)`) unchanged.
    """
    fn = os.path.join(RAW, f"result_{_slug(analyte)}_{year}.zip")
    if os.path.exists(fn):
        return fn

    def _quarterly() -> str:
        parts = []
        for qi, (mlo, mhi) in enumerate(_QUARTERS, start=1):
            qcache = f"result_{_slug(analyte)}_{year}_q{qi}.zip"
            parts.append(_fetch_result_window(analyte, f"{mlo}-{year}",
                                               f"{mhi}-{year}", qcache))
        _merge_zips_to(fn, parts)
        print(f"  [wqp] merged 4 quarterly windows -> {os.path.basename(fn)} "
              f"({os.path.getsize(fn) / 1e6:.2f} MB)", flush=True)
        return fn

    if analyte in _HIGH_VOLUME:
        return _quarterly()
    try:
        return _fetch_result_window(analyte, f"01-01-{year}", f"12-31-{year}",
                                     f"result_{_slug(analyte)}_{year}.zip")
    except _CacheMiss:
        raise
    except Exception as ex:
        print(f"  [wqp] annual fetch failed for {analyte} {year} ({ex}); "
              f"falling back to quarterly windows", flush=True)
        return _quarterly()


def station_file(analyte: str) -> str:
    return _fetch("/data/Station/search",
                  [("characteristicName", analyte),
                   ("startDateLo", f"01-01-{YEARS[0]}"),
                   ("startDateHi", f"12-31-{YEARS[-1]}"),
                   ("mimeType", "csv"), ("zip", "yes"),
                   ("providers", PROVIDERS)],
                  f"station_{_slug(analyte)}.zip")


def _prefetch() -> None:
    """Warm the raw/ cache for the whole slice with a small thread pool.

    Purely a download accelerator: every file it writes is exactly the file the
    serial `result_file` / `station_file` calls would write, and re-running with
    a warm cache is a no-op.  Nothing about the harvested content depends on it.
    """
    if CACHE_ONLY:
        print("[wqp] CACHE_ONLY=1 -- skipping prefetch, using only what is "
              "already on disk under data/raw/wqp/", flush=True)
        return
    from concurrent.futures import ThreadPoolExecutor, as_completed
    jobs = [(result_file, (a, y)) for a in PANEL for y in YEARS]
    jobs += [(station_file, (a,)) for a in PANEL]
    todo = len(jobs)
    print(f"[wqp] prefetching {todo} WQP downloads (4 workers)...", flush=True)
    done = 0
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(f, *args): args for f, args in jobs}
        for fu in as_completed(futs):
            fu.result()
            done += 1
            if done % 20 == 0 or done == todo:
                print(f"  prefetch {done}/{todo}", flush=True)


def _codes(kind: str) -> dict[str, str]:
    fn = _fetch(f"/Codes/{kind}", [("mimeType", "json")], f"codes_{kind}.json")
    with open(fn, "rb") as fh:
        blob = json.load(fh)
    return {c["value"]: c["desc"] for c in blob.get("codes", [])}


# ---------------------------------------------------------------- normalisation
_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-./+]+")


def _clean(s) -> str:
    if s is None or (isinstance(s, float) and s != s) or s is pd.NA:
        return ""
    return _WS.sub(" ", str(s).strip())


def _slug(s) -> str:
    s = _clean(s).lower()
    s = _WS.sub("_", s)
    s = _IDBAD.sub("_", s)
    return re.sub(r"_+", "_", s).strip("_")


def _canon(s: str) -> str:
    """Case/whitespace-insensitive form: two source keys that agree here are a
    legitimate merge; two that disagree must NOT share an entity id."""
    return _WS.sub(" ", str(s).strip()).casefold()


def _num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if f != f else f


def _fmt(x: float) -> str:
    return f"{x:.4g}"


# ---------------------------------------------------------------- discrete filter
def _is_discrete_sample(atc: str) -> bool:
    """True for discrete sampling activities, False for field-measurement /
    continuous-logger streams.  WQP's ActivityTypeCode vocabulary marks discrete
    collections with the token 'Sample'; every 'Field Msr/Obs*' code (including
    '-Portable Data Logger') lacks it."""
    return "sample" in _clean(atc).casefold()


def _row_filter(df: pd.DataFrame, stats: dict) -> pd.DataFrame:
    """Apply the provider / license / discrete-sample / usable-value filters.
    Mutates `stats` counters.  Vectorised, so column names keep their dots."""
    n0 = len(df)
    stats["rows_read"] += n0
    if n0 == 0:
        return df

    prov_ok = df["ProviderName"].fillna("") == "NWIS"
    stats["dropped_not_nwis_provider"] += int((~prov_ok).sum())
    df = df[prov_ok]

    org_ok = df["OrganizationIdentifier"].fillna("").str.startswith("USGS-")
    for o in sorted(set(df.loc[~org_ok, "OrganizationIdentifier"].fillna(""))):
        stats["non_usgs_orgs"].add(o)
    stats["dropped_non_usgs_org"] += int((~org_ok).sum())
    df = df[org_ok]

    atc = df["ActivityTypeCode"].fillna("")
    disc = atc.map(_is_discrete_sample)
    for code, n in atc[disc].value_counts().items():
        stats["kept_activity_types"][code] = stats["kept_activity_types"].get(code, 0) + int(n)
    for code, n in atc[~disc].value_counts().items():
        stats["dropped_activity_types"][code] = stats["dropped_activity_types"].get(code, 0) + int(n)
    stats["dropped_not_discrete"] += int((~disc).sum())
    df = df[disc]

    # a time-averaging basis or a computed statistic means the row summarises a
    # continuous record rather than reporting a discrete observation
    cont = df["ResultTimeBasisText"].notna() | df["StatisticalBaseCode"].notna()
    stats["dropped_time_basis_or_statistic"] += int(cont.sum())
    df = df[~cont]

    val = pd.to_numeric(df["ResultMeasureValue"], errors="coerce")
    usable = val.notna() | df["ResultDetectionConditionText"].notna()
    stats["dropped_no_value_no_detect_condition"] += int((~usable).sum())
    df = df[usable]

    ident = df["ResultIdentifier"].notna() & df["ActivityIdentifier"].notna()
    stats["dropped_missing_identifier"] += int((~ident).sum())
    df = df[ident]

    stats["rows_kept"] += len(df)
    return df


def _new_stats() -> dict:
    return dict(rows_read=0, rows_kept=0, dropped_not_nwis_provider=0,
                dropped_non_usgs_org=0, dropped_not_discrete=0,
                dropped_time_basis_or_statistic=0,
                dropped_no_value_no_detect_condition=0,
                dropped_missing_identifier=0,
                kept_activity_types={}, dropped_activity_types={},
                non_usgs_orgs=set())


# ---------------------------------------------------------------- quantile bins
def _quantile_edges(values: pd.Series, q: int = N_QUANTILES) -> list[float] | None:
    v = pd.to_numeric(values, errors="coerce").dropna()
    if len(v) < 2:
        return None
    qq = min(q, max(2, v.nunique()))
    edges = sorted(set(v.quantile([i / qq for i in range(qq + 1)]).tolist()))
    return edges if len(edges) >= 2 else None


def _place(edges: list[float], val: float) -> tuple[float, float]:
    for lo, hi in zip(edges, edges[1:]):
        if lo <= val <= hi:
            return lo, hi
    return (edges[0], edges[1]) if val < edges[0] else (edges[-2], edges[-1])


# ---------------------------------------------------------------- build
def harvest_wqp() -> pd.DataFrame:
    os.makedirs(RAW, exist_ok=True)

    ent_text: dict[str, str] = {}
    ent_type: dict[str, str] = {}
    rel_text: dict[str, str] = {}
    id_sources: dict[str, set[str]] = {}
    placeholder_ids: set[str] = set()

    def node(eid: str, text: str, etype: str, key: str | None = None,
             placeholder: bool = False) -> str:
        """Register an entity.  `key` is the SOURCE KEY used for the injectivity
        assertion (defaults to `text`); `placeholder=True` marks a stand-in
        surface form that a later real registration may upgrade."""
        text = _clean(text) or eid
        if not placeholder:
            id_sources.setdefault(eid, set()).add(_clean(key if key is not None else text))
        if eid not in ent_text:
            ent_text[eid] = text
            ent_type[eid] = etype
            if placeholder:
                placeholder_ids.add(eid)
        elif not placeholder and eid in placeholder_ids:
            ent_text[eid] = text
            ent_type[eid] = etype
            placeholder_ids.discard(eid)
        return eid

    def cnode(ns: str, text) -> str | None:
        """A namespaced Class node.  The namespace matters: 'water' as a medium
        and 'water' as anything else must not silently merge."""
        s = _slug(text)
        if not s:
            return None
        return node(f"class:{ns}/{s}", _clean(text), "Class", key=_clean(text))

    rows: list[tuple] = []

    def add(h, r, t, rtx, ht, tt, prov, year=None):
        rel_text.setdefault(r, rtx)
        rows.append((h, r, t, rtx, ht, tt, prov, year))

    # ------------------------------------------------ pass 1: scan & choose stride
    print(f"[wqp] panel of {len(PANEL)} analytes x {len(YEARS)} years, "
          f"providers={PROVIDERS}")
    _prefetch()
    scan_stats = _new_stats()
    act_nres: dict[str, int] = {}
    available_pairs: set[tuple[str, int]] = set()
    missing_pairs: list[tuple[str, int]] = []
    for analyte in PANEL:
        for year in YEARS:
            try:
                fn = result_file(analyte, year)
            except _CacheMiss:
                missing_pairs.append((analyte, year))
                continue
            available_pairs.add((analyte, year))
            df = _read_zip_csv(fn, SCAN_COLS)
            df = _row_filter(df, scan_stats)
            for a, n in df["ActivityIdentifier"].value_counts().items():
                act_nres[a] = act_nres.get(a, 0) + int(n)
        print(f"  scanned {analyte:24s} running kept={scan_stats['rows_kept']:,} "
              f"activities={len(act_nres):,}", flush=True)
    if missing_pairs:
        print(f"[wqp] CACHE_ONLY: {len(missing_pairs)}/{len(PANEL) * len(YEARS)} "
              f"(analyte, year) pairs not cached, skipped: {missing_pairs}",
              flush=True)
    print(f"[wqp] {len(available_pairs)}/{len(PANEL) * len(YEARS)} "
          f"(analyte, year) result files actually used", flush=True)

    print(f"[wqp] scan: {scan_stats['rows_read']:,} rows read -> "
          f"{scan_stats['rows_kept']:,} kept over {len(act_nres):,} activities")
    print("  ActivityTypeCode KEPT (discrete samples):")
    for k, n in sorted(scan_stats["kept_activity_types"].items(), key=lambda x: -x[1]):
        print(f"    {k:52s} {n:,}")
    print("  ActivityTypeCode DROPPED (not discrete samples):")
    for k, n in sorted(scan_stats["dropped_activity_types"].items(), key=lambda x: -x[1]):
        print(f"    {k:52s} {n:,}")
    for k in ["dropped_not_nwis_provider", "dropped_non_usgs_org",
              "dropped_not_discrete", "dropped_time_basis_or_statistic",
              "dropped_no_value_no_detect_condition", "dropped_missing_identifier"]:
        print(f"  {k:40s} {scan_stats[k]:,}")
    if scan_stats["non_usgs_orgs"]:
        print(f"  non-USGS OrganizationIdentifiers seen: "
              f"{sorted(scan_stats['non_usgs_orgs'])[:10]}")

    # generous per-node triple estimates so the first build lands under the cap
    EST_SITE, EST_SAMPLE, EST_RESULT = 10, 9, 10
    acts_sorted = sorted(act_nres)

    def estimate(stride: int) -> tuple[int, list[str]]:
        keep = acts_sorted[::stride]
        nres = sum(act_nres[a] for a in keep)
        # sites are far fewer than activities; bound them by the activity count
        return EST_SITE * min(len(keep), 60_000) + EST_SAMPLE * len(keep) + \
            EST_RESULT * nres, keep

    stride = 1
    while estimate(stride)[0] > TRIPLE_CAP:
        stride += 1
    _, keep_acts = estimate(stride)
    keep_set = set(keep_acts)
    print(f"[wqp] subsample: uniform stride {stride} over {len(acts_sorted):,} "
          f"activities sorted by ActivityIdentifier -> {len(keep_acts):,} kept "
          f"({sum(act_nres[a] for a in keep_acts):,} results)")

    # ------------------------------------------------ pass 2: load kept rows
    load_stats = _new_stats()
    parts: list[pd.DataFrame] = []
    for analyte, year in sorted(available_pairs):
        df = _read_zip_csv(result_file(analyte, year), RESULT_COLS)
        df = _row_filter(df, load_stats)
        df = df[df["ActivityIdentifier"].isin(keep_set)]
        if len(df):
            parts.append(df)
    res = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=RESULT_COLS)
    res = res.drop_duplicates(subset=["ResultIdentifier"], keep="first")
    res = res.sort_values(["CharacteristicName", "ActivityIdentifier",
                           "ResultIdentifier"], kind="mergesort").reset_index(drop=True)
    assert (res["ProviderName"] == "NWIS").all(), "non-NWIS row survived"
    assert res["OrganizationIdentifier"].str.startswith("USGS-").all(), \
        "non-USGS OrganizationIdentifier survived"
    print(f"[wqp] loaded {len(res):,} retained result rows")

    # ------------------------------------------------ stations
    st_parts = []
    for analyte in PANEL:
        try:
            st_parts.append(_read_zip_csv(station_file(analyte), STATION_COLS))
        except _CacheMiss:
            print(f"  [wqp] CACHE_ONLY: no station file for {analyte}, skipped",
                  flush=True)
    stations = pd.concat(st_parts, ignore_index=True)
    stations = stations[stations["MonitoringLocationIdentifier"].notna()]
    stations = stations.drop_duplicates(subset=["MonitoringLocationIdentifier"],
                                        keep="first")
    stations = stations[stations["OrganizationIdentifier"].fillna("")
                        .str.startswith("USGS-")]
    used_sites = set(res["MonitoringLocationIdentifier"].dropna())
    stations = stations[stations["MonitoringLocationIdentifier"].isin(used_sites)]
    stations = stations.sort_values("MonitoringLocationIdentifier",
                                    kind="mergesort").reset_index(drop=True)
    print(f"[wqp] {len(stations):,} station records for "
          f"{len(used_sites):,} sites referenced by retained results")

    state_codes = _codes("statecode")      # "US:55" -> "Wisconsin"
    county_codes = _codes("countycode")    # "US:55:025" -> "US, Wisconsin, Dane"

    # ------------------------------------------------ bin lookups
    val = pd.to_numeric(res["ResultMeasureValue"], errors="coerce")
    res = res.assign(_val=val)
    dl = pd.to_numeric(res["DetectionQuantitationLimitMeasure/MeasureValue"],
                       errors="coerce")
    res = res.assign(_dl=dl)

    value_edges: dict[tuple[str, str], list[float]] = {}
    for (an, un), g in res.dropna(subset=["_val"]).groupby(
            ["CharacteristicName", "ResultMeasure/MeasureUnitCode"],
            dropna=False, sort=True):
        e = _quantile_edges(g["_val"])
        if e:
            value_edges[(an, _clean(un))] = e
    dl_edges: dict[tuple[str, str], list[float]] = {}
    for (an, un), g in res.dropna(subset=["_dl"]).groupby(
            ["CharacteristicName", "DetectionQuantitationLimitMeasure/MeasureUnitCode"],
            dropna=False, sort=True):
        e = _quantile_edges(g["_dl"])
        if e:
            dl_edges[(an, _clean(un))] = e
    depth_edges = _quantile_edges(
        pd.to_numeric(res["ActivityDepthHeightMeasure/MeasureValue"], errors="coerce"))
    well_edges = _quantile_edges(
        pd.to_numeric(stations["WellDepthMeasure/MeasureValue"], errors="coerce"))
    drain_edges = _quantile_edges(
        pd.to_numeric(stations["DrainageAreaMeasure/MeasureValue"], errors="coerce"))
    elev_edges = _quantile_edges(
        pd.to_numeric(stations["VerticalMeasure/MeasureValue"], errors="coerce"))
    print(f"[wqp] quintile bin families: {len(value_edges)} value, "
          f"{len(dl_edges)} detection-limit, + sample-depth / well-depth / "
          f"drainage-area / elevation")

    def bin_node(prefix: str, prop: str, edges, value, unit: str) -> str | None:
        v = _num(value)
        if v is None or not edges:
            return None
        lo, hi = _place(edges, v)
        us = _slug(unit) or "unitless"
        eid = f"bin:{prefix}{_slug(prop)}_{_fmt(lo)}_{_fmt(hi)}_{us}"
        txt = f"{_fmt(lo)}-{_fmt(hi)} {_clean(unit)}".strip()
        return node(eid, txt, "Bin", key=txt)

    # ------------------------------------------------ analyte taxonomy
    for analyte, group in PANEL.items():
        aid = cnode("analyte", analyte)
        gid = cnode("analytegroup", group)
        if aid and gid:
            add(aid, "has_analyte_group", gid, "has analyte group",
                "Class", "Class", "wqp#panel", None)

    # ------------------------------------------------ site layer
    n_site_rows = 0
    for _, row in stations.iterrows():          # iterrows: column names have '/'
        mli = _clean(row["MonitoringLocationIdentifier"])
        if not mli:
            continue
        sid = node(f"site:{_slug(mli)}",
                   _clean(row["MonitoringLocationName"]) or mli, "Site", key=mli)
        prov = f"wqp#site/{mli}"
        n_site_rows += 1

        org = _clean(row["OrganizationIdentifier"])
        if org:
            oid = node(f"org:{_slug(org)}",
                       _clean(row["OrganizationFormalName"]) or org,
                       "Organization", key=org)
            add(sid, "operated_by", oid, "operated by", "Site", "Organization", prov)
        t = cnode("sitetype", row["MonitoringLocationTypeName"])
        if t:
            add(sid, "has_site_type", t, "has site type", "Site", "Class", prov)
        huc = _clean(row["HUCEightDigitCode"])
        if huc:
            h = node(f"class:huc8/{_slug(huc)}", f"HUC8 {huc}", "Class", key=huc)
            add(sid, "in_huc8", h, "in huc8", "Site", "Class", prov)
        sc = _clean(row["StateCode"])
        cc = _clean(row["CountyCode"])
        st_name = state_codes.get(f"US:{sc}", "")
        if st_name and st_name != "Unspecified":
            s = cnode("state", st_name)
            if s:
                add(sid, "in_state", s, "in state", "Site", "Class", prov)
            if cc:
                desc = county_codes.get(f"US:{sc}:{cc}", "")
                cty = desc.split(",")[-1].strip() if desc else ""
                if cty and cty != "Unspecified":
                    cid = node(f"class:county/{_slug(st_name)}/{_slug(cty)}",
                               f"{cty} County, {st_name}", "Class",
                               key=f"{st_name}|{cty}")
                    add(sid, "in_county", cid, "in county", "Site", "Class", prov)
        aq = cnode("aquifer", row["AquiferName"])
        if aq:
            add(sid, "in_aquifer", aq, "in aquifer", "Site", "Class", prov)
        aqt = cnode("aqfrtype", row["AquiferTypeName"])
        if aqt:
            add(sid, "has_aquifer_type", aqt, "has aquifer type", "Site", "Class", prov)
        for edges, colv, colu, prop, rid, rtx in [
            (well_edges, "WellDepthMeasure/MeasureValue",
             "WellDepthMeasure/MeasureUnitCode", "well_depth",
             "has_well_depth_bin", "has well depth bin"),
            (drain_edges, "DrainageAreaMeasure/MeasureValue",
             "DrainageAreaMeasure/MeasureUnitCode", "drainage_area",
             "has_drainage_area_bin", "has drainage area bin"),
            (elev_edges, "VerticalMeasure/MeasureValue",
             "VerticalMeasure/MeasureUnitCode", "elevation",
             "has_elevation_bin", "has elevation bin"),
        ]:
            b = bin_node("", prop, edges, row[colv], _clean(row[colu]))
            if b:
                add(sid, rid, b, rtx, "Site", "Bin", prov)
    print(f"[wqp] site layer: {n_site_rows:,} sites -> {len(rows):,} triples so far")

    # ------------------------------------------------ sample + measurement layer
    seen_act: set[str] = set()
    for _, row in res.iterrows():               # iterrows: column names have '/'
        act = _clean(row["ActivityIdentifier"])
        rid_raw = _clean(row["ResultIdentifier"])
        mli = _clean(row["MonitoringLocationIdentifier"])
        date = _clean(row["ActivityStartDate"])
        year = int(date[:4]) if len(date) >= 4 and date[:4].isdigit() else None
        aprov = f"wqp#activity/{act}"
        rprov = f"wqp#result/{rid_raw}"
        analyte = _clean(row["CharacteristicName"])

        sampid = node(f"samp:{_slug(act)}", f"water sampling activity {act}",
                      "Sample", key=act)
        if act not in seen_act:
            seen_act.add(act)
            if mli:
                sid = node(f"site:{_slug(mli)}", mli, "Site", key=mli,
                           placeholder=True)
                add(sid, "has_sample", sampid, "has sample", "Site", "Sample",
                    aprov, year)
            for ns, col, rel, rtx in [
                ("activitytype", "ActivityTypeCode", "has_activity_type",
                 "has activity type"),
                ("medium", "ActivityMediaName", "sampled_medium", "sampled medium"),
                ("mediumsub", "ActivityMediaSubdivisionName",
                 "sampled_medium_subdivision", "sampled medium subdivision"),
                ("collectionmethod", "SampleCollectionMethod/MethodName",
                 "collected_by_method", "collected by method"),
                ("equipment", "SampleCollectionEquipmentName",
                 "used_collection_equipment", "used collection equipment"),
                ("hydcond", "HydrologicCondition", "under_hydrologic_condition",
                 "under hydrologic condition"),
                ("hydevent", "HydrologicEvent", "during_hydrologic_event",
                 "during hydrologic event"),
            ]:
                c = cnode(ns, row[col])
                if c:
                    add(sampid, rel, c, rtx, "Sample", "Class", aprov, year)
            b = bin_node("", "sample_depth", depth_edges,
                         row["ActivityDepthHeightMeasure/MeasureValue"],
                         _clean(row["ActivityDepthHeightMeasure/MeasureUnitCode"]))
            if b:
                add(sampid, "has_sample_depth_bin", b, "has sample depth bin",
                    "Sample", "Bin", aprov, year)

        unit = _clean(row["ResultMeasure/MeasureUnitCode"])
        mid = node(f"meas:{_slug(rid_raw)}",
                   f"{analyte} measurement {rid_raw}", "Measurement", key=rid_raw)
        add(sampid, "has_measurement", mid, "has measurement",
            "Sample", "Measurement", rprov, year)

        a = cnode("analyte", analyte)
        if a:
            add(mid, "measures_analyte", a, "measures analyte",
                "Measurement", "Class", rprov, year)
        u = cnode("unit", unit)
        if u:
            add(mid, "measured_in_unit", u, "measured in unit",
                "Measurement", "Class", rprov, year)
        vb = bin_node("", analyte, value_edges.get((analyte, unit)),
                      row["_val"], unit)
        if vb:
            add(mid, "has_value_bin", vb, "has value bin",
                "Measurement", "Bin", rprov, year)
        dc = cnode("detectcond", row["ResultDetectionConditionText"])
        if dc:
            add(mid, "has_detection_condition", dc, "has detection condition",
                "Measurement", "Class", rprov, year)
        dlu = _clean(row["DetectionQuantitationLimitMeasure/MeasureUnitCode"])
        db = bin_node("dl_", analyte, dl_edges.get((analyte, dlu)), row["_dl"], dlu)
        if db:
            add(mid, "has_detection_limit_bin", db, "has detection limit bin",
                "Measurement", "Bin", rprov, year)
        fr = cnode("fraction", row["ResultSampleFractionText"])
        if fr:
            add(mid, "has_sample_fraction", fr, "has sample fraction",
                "Measurement", "Class", rprov, year)
        sp = cnode("speciation", row["MethodSpeciationName"])
        if sp:
            add(mid, "has_speciation", sp, "has speciation",
                "Measurement", "Class", rprov, year)
        m_id = _clean(row["ResultAnalyticalMethod/MethodIdentifier"])
        m_ctx = _clean(row["ResultAnalyticalMethod/MethodIdentifierContext"])
        if m_id:
            meth = node(f"class:method/{_slug(m_ctx) or 'unknown'}/{_slug(m_id)}",
                        _clean(row["ResultAnalyticalMethod/MethodName"]) or
                        f"{m_ctx} {m_id}".strip(), "Class",
                        key=f"{m_ctx}|{m_id}")
            add(mid, "used_method", meth, "used method",
                "Measurement", "Class", rprov, year)
        stt = cnode("status", row["ResultStatusIdentifier"])
        if stt:
            add(mid, "has_result_status", stt, "has result status",
                "Measurement", "Class", rprov, year)
        lab = cnode("lab", row["LaboratoryName"])
        if lab:
            add(mid, "analyzed_by_lab", lab, "analyzed by lab",
                "Measurement", "Class", rprov, year)
        for q in re.split(r"[\s;,]+", _clean(row["MeasureQualifierCode"])):
            qc = cnode("qualifier", q)
            if qc:
                add(mid, "has_measure_qualifier", qc, "has measure qualifier",
                    "Measurement", "Class", rprov, year)
        pc = _clean(row["USGSPCode"])
        if pc:
            p = node(f"class:pcode/{_slug(pc)}", f"USGS parameter code {pc}",
                     "Class", key=pc)
            add(mid, "has_usgs_pcode", p, "has usgs pcode",
                "Measurement", "Class", rprov, year)

    print(f"[wqp] raw triples built: {len(rows):,}")

    # ------------------------------------------------ injectivity assertion
    benign, collided = 0, {}
    for eid, srcs in id_sources.items():
        if len(srcs) > 1:
            if len({_canon(s) for s in srcs}) > 1:
                collided[eid] = sorted(srcs)
            else:
                benign += 1
    print(f"[wqp] id injectivity: {len(id_sources):,} ids; {benign} merged only "
          f"across case/whitespace (legitimate); {len(collided)} genuine collisions")
    for eid, srcs in sorted(collided.items())[:20]:
        print(f"    COLLISION {eid}  <-  {srcs[:4]}")
    if collided:
        raise AssertionError(
            f"{len(collided)} entity ids received genuinely different source "
            f"keys -- slugging is not injective, fix the id scheme")

    # ------------------------------------------------ assemble
    triples = pd.DataFrame(
        [(h, r, t, ent_text[h], rtx, ent_text[t], ht, tt, SOURCE_DOMAIN, prov, y, "")
         for (h, r, t, rtx, ht, tt, prov, y) in rows],
        columns=COLS)
    triples["year"] = pd.to_numeric(triples["year"], errors="coerce").astype("Int64")
    triples = triples[triples.head_id != triples.tail_id]
    triples = triples.drop_duplicates().reset_index(drop=True)

    # ---- prune degree-1 Class nodes --------------------------------------
    # Several WQP "controlled" fields are near-free-text in practice (local
    # aquifer names, laboratory names, collection-method names).  A Class node
    # that occurs in exactly ONE triple is a leaf: it carries no relational
    # signal and is exactly the singleton junk that pollutes a KG.  Those
    # triples are dropped.  Sites, samples, measurements and Bins are never
    # pruned -- a rare value bin is still a real quantile of a real analyte.
    cls_deg = triples.loc[triples.tail_type == "Class", "tail_id"].value_counts()
    singletons = set(cls_deg[cls_deg == 1].index)
    if singletons:
        drop = (triples.tail_type == "Class") & triples.tail_id.isin(singletons)
        print(f"[wqp] pruning {len(singletons):,} degree-1 Class nodes "
              f"({int(drop.sum()):,} triples), e.g. "
              f"{sorted(singletons)[:5]}")
        triples = triples[~drop].reset_index(drop=True)
    assert len(triples) <= TRIPLE_CAP, (
        f"{len(triples):,} triples exceeds the cap -- raise the stride")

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

    print(f"[wqp] {len(triples):,} triples | {len(ents):,} entities | "
          f"{len(rels)} relations")
    print("  triples by relation:")
    for r, n in triples.relation_id.value_counts().items():
        print(f"    {r:32s} {n:,}")
    print("  entities by type:")
    for t, n in ents["type"].value_counts().items():
        print(f"    {t:14s} {n:,}")
    yn = int(triples["year"].notna().sum())
    print(f"  year on {yn:,} triples ({triples['year'].min()}-"
          f"{triples['year'].max()}); doi empty on all (WQP results have no DOI)")
    return triples


if __name__ == "__main__":
    harvest_wqp()
