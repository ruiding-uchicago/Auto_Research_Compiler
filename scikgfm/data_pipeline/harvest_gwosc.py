"""Phase 0 -- GWOSC harvest (gravitational-wave events, analyses, parameter estimates).

Source
------
API      : https://gwosc.org/api/v2   (open, no key, no registration)
Landing  : https://gwosc.org
Citation : Abbott, R. et al. (LIGO/Virgo/KAGRA) "Open data from the third
           observing run of LIGO, Virgo, KAGRA and GEO", ApJS 267, 29 (2023).
Scale    : 671 event versions across 17 catalogues and 10 observing runs, each
           carrying 1-6 independent search / parameter-estimation analyses.

Endpoints used (all cached under data/raw/gwosc/)
--------------------------------------------------
  /api/v2/runs                                          observing runs + detectors
  /api/v2/event-versions?page=N                          671 event versions
  /api/v2/event-versions/<name>-v<n>/parameters          per-analysis posteriors

License (VERIFIED)
------------------
From https://gwosc.org/acknowledgement/ :
    "Data from this web site are licensed under a Creative Commons Attribution
     4.0 International License."
linking to https://creativecommons.org/licenses/by/4.0/ .  The same statement is
repeated in the site-wide footer on every gwosc.org page: "Data released under a
CC BY 4.0 License."  CC-BY-4.0 is on the permitted-license list of harvest conventions section 6.

WHAT IS DELIBERATELY NOT HARVESTED -- the strain time series
------------------------------------------------------------
GWOSC's bulk payload is calibrated STRAIN: 4 kHz / 16 kHz h(t) time series in
gwf and hdf5, gigabytes per event.  harvest conventions section 6 forbids forcing pure
time series into triples, and it is right to -- a strain series has no
relational structure, only samples.  **No strain sample is read and no strain
file is downloaded.**  The ONLY thing taken from the strain layer is the
`detectors` list on the event-version METADATA, i.e. the fact that H1/L1/V1
participated in an observation.  That is a discrete membership fact, not a
signal.  Everything else here is event metadata and posterior SUMMARIES
(median + asymmetric credible-interval errors), which is what GWOSC itself
publishes as tabular data.

What the triples encode
-----------------------
Observation structure:

  evt:gw150914      --has_version-->           ver:gw150914-v3
  ver:gw150914-v3   --in_catalog-->            class:catalog/gwtc-1-confident
  ver:gw150914-v3   --in_observing_run-->      run:o1
  ver:gw150914-v3   --observed_by_detector-->  det:h1
  run:o1            --operated_detector-->     det:h1

An event's observing run is resolved by testing its GPS time against the
`gps_start`/`gps_end` of each run READ FROM /api/v2/runs -- not hard-coded and
not guessed.  Events outside every published run window simply get no run edge.

MEASUREMENT REIFICATION -- mandatory here, and the whole point
--------------------------------------------------------------
A GW parameter value is meaningless without the analysis that produced it: the
same event has a `mass_1_source` from cWB, from gstlal, from PyCBC, and from
several parameter-estimation runs using different waveform families, and they
DISAGREE.  Baking that into relation ids (`has_mass_1_source_from_gstlal`, ...)
would explode the relation vocabulary exactly as harvest conventions section 4 forbids.  So the
analysis and the individual estimate are both first-class nodes:

  ver:gw150914-v3 --has_analysis-->        pe:gw150914-v3_gwtc1_cwb_gw150914
  pe:*            --used_pipeline-->       class:pipeline/cwb
  pe:*            --has_pipeline_type-->   class:pipelinetype/search
  pe:*            --used_waveform_family-->class:waveform/seobnrv4phm
  pe:*            --has_flag-->            class:flag/preferred_analysis
  pe:*            --has_measurement-->     meas:<analysis>_<parameter>
  meas:*          --measures_property-->   class:parameter/mass_1_source
  meas:*          --has_value_bin-->       bin:mass_1_source_31.6_38.9_m_sun
  meas:*          --has_uncertainty_bin--> bin:rel_uncertainty_mass_1_source_...
  meas:*          --has_flag-->            class:flag/upper_limit

`waveform_family`, `description` and `data_url` are frequently the literal
string "na" in this API; those are treated as absent and produce no edge rather
than a `class:waveform/na` junk node.

Binning
-------
QUANTILE bins (quintiles) per (parameter name, unit) over GWOSC's own
distribution.  Quantiles rather than physical edges because the parameters live
on incomparable scales -- `far` spans ~1e-7 to ~1e2 /yr, `luminosity_distance`
~30 to ~10000 Mpc, `chi_eff` is confined to [-1, 1].  Bins are named with their
real numeric edges, e.g. `bin:luminosity_distance_430_800_mpc` -> "430-800 Mpc".
Uncertainty is binned as a RELATIVE uncertainty,
  ((upper_error - lower_error) / 2) / |best|,
also by quintile, per parameter -- an absolute error bar is not comparable
across parameters, a fractional one is.  A parameter is binned only with >= 50
finite values and >= 2 distinct edges; otherwise it is dropped, not forced.

ID injectivity
--------------
Every id records the set of distinct source strings that produced it, and the
script ASSERTS injectivity for object ids (events, versions, analyses,
measurements, runs, detectors) and that no id is claimed by two types.  Earlier
harvests in this corpus silently merged `Sigma+`/`Sigma-` into `sigma` and
`GAMMA*` into `GAMMA` by slugging away the distinguishing character.  Analysis
names here differ by exactly that kind of suffix (`pycbc_bbh_*` vs
`pycbc_broad_*`), so the check is load-bearing.  Class-vocabulary slugs that
would collide get a short deterministic hash suffix instead of merging.

Provenance / year / doi
-----------------------
provenance = "gwosc#<event>-v<version>" / "gwosc#<event>-v<n>/<analysis>" /
             "gwosc#run/<name>".
year       = parsed from the GWYYMMDD event designation, which encodes the UTC
             date of the detection itself -- read from the name, NOT converted
             from GPS (which would need a leap-second table) and NOT taken from
             `date_added` (that is a catalogue release date, not a measurement
             date).  Names that do not match GW\\d{6} get null.  Never fabricated.
doi        = the event version's own `doi` field from the API (e.g.
             10.7935/k8et-b503), with the https://doi.org/ prefix stripped;
             "" when the API supplies none.  Never fabricated.

Additive contract: writes only under data/{raw,processed}/gwosc/.

Run:
    python -m data_pipeline.harvest_gwosc
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import urllib.request

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "gwosc")
PROC = os.path.join(DATA_ROOT, "processed", "gwosc")

API = "https://gwosc.org/api/v2"
SOURCE_DOMAIN = "gwosc"
N_QUANTILES = 5
MIN_VALUES_TO_BIN = 50
NA = {"", "na", "n/a", "none", "null"}

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi"]

_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-.+]+")


def _clean(s) -> str:
    return _WS.sub(" ", str(s if s is not None else "").strip())


def _slug(s) -> str:
    s = _clean(s).lower().replace(" ", "_")
    s = _IDBAD.sub("_", s)
    return re.sub(r"_+", "_", s).strip("_")


def _isna(s) -> bool:
    return _clean(s).lower() in NA


def _num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if f != f else f


def _fmt(x: float) -> str:
    return f"{x:.4g}"


# ---------------------------------------------------------------- fetch/cache
def _download(url: str, dest: str) -> None:
    """curl-first: gwosc.org sits behind a CDN that 403s urllib's default UA."""
    tmp = dest + ".part"
    if shutil.which("curl"):
        rc = subprocess.run(["curl", "-sSL", "--fail", "--max-time", "300",
                             "-o", tmp, url], capture_output=True, text=True)
        if rc.returncode != 0:
            raise RuntimeError(f"curl failed for {url}: {rc.stderr.strip()}")
    else:
        req = urllib.request.Request(url, headers={"User-Agent": "curl/8"})
        with urllib.request.urlopen(req, timeout=300) as r, open(tmp, "wb") as fh:
            shutil.copyfileobj(r, fh)
    os.replace(tmp, dest)


def _get(path: str, cache: str) -> dict:
    os.makedirs(RAW, exist_ok=True)
    fn = os.path.join(RAW, cache)
    if not os.path.exists(fn):
        for attempt in range(4):
            try:
                _download(f"{API}/{path}", fn)
                break
            except Exception as ex:
                if attempt == 3:
                    raise
                print(f"  retry {attempt + 1} on {path}: {ex}", flush=True)
                time.sleep(3 * (attempt + 1))
        time.sleep(0.05)
    with open(fn, "rb") as fh:
        return json.load(fh)


def _paged(path: str, prefix: str) -> list[dict]:
    out, page = [], 1
    while True:
        sep = "&" if "?" in path else "?"
        d = _get(f"{path}{sep}page={page}", f"{prefix}_p{page}.json")
        out += d.get("results", [])
        if not d.get("next"):
            break
        page += 1
    return out


# ---------------------------------------------------------------- build
def harvest_gwosc() -> pd.DataFrame:
    os.makedirs(RAW, exist_ok=True)

    ent_text: dict[str, str] = {}
    ent_type: dict[str, str] = {}
    rel_text: dict[str, str] = {}
    id_sources: dict[str, set[str]] = {}
    slug_owner: dict[tuple[str, str], str] = {}

    def node(eid: str, text: str, etype: str) -> str:
        text = _clean(text) or eid
        id_sources.setdefault(eid, set()).add(text)
        if eid not in ent_text:
            ent_text[eid] = text
            ent_type[eid] = etype
        elif ent_type[eid] != etype:
            raise AssertionError(
                f"id {eid!r} claimed by two types: {ent_type[eid]} and {etype}")
        return eid

    def cnode(ns: str, text) -> str | None:
        """Namespaced Class node with collision disambiguation (see docstring)."""
        if _isna(text):
            return None
        txt = _clean(text)
        s = _slug(txt)
        if not s:
            return None
        key = (ns, s)
        if slug_owner.setdefault(key, txt) != txt:
            s = f"{s}-x{hashlib.md5(txt.encode()).hexdigest()[:6]}"
        return node(f"class:{ns}/{s}", txt, "Class")

    rows: list[tuple] = []

    def add(h, r, t, rtx, ht, tt, prov, year=None, doi=""):
        rel_text.setdefault(r, rtx)
        rows.append((h, r, t, rtx, ht, tt, prov, year, doi))

    # ---------------- observing runs -----------------------------------
    runs = _paged("runs", "runs")
    print(f"[gwosc] {len(runs)} observing runs")
    run_windows: list[tuple[float, float, str]] = []
    for r in runs:
        rid = node(f"run:{_slug(r['name'])}", _clean(r["name"]), "ObservingRun")
        prov = f"gwosc#run/{r['name']}"
        for det in r.get("detectors") or []:
            did = node(f"det:{_slug(det)}", _clean(det), "Detector")
            add(rid, "operated_detector", did, "operated detector",
                "ObservingRun", "Detector", prov)
        gs, ge = _num(r.get("gps_start")), _num(r.get("gps_end"))
        if gs is not None and ge is not None:
            run_windows.append((gs, ge, rid))

    def run_for(gps):
        g = _num(gps)
        if g is None:
            return None
        for gs, ge, rid in run_windows:
            if gs <= g <= ge:
                return rid
        return None

    # ---------------- event versions ------------------------------------
    versions = _paged("event-versions?format=json", "event_versions")
    print(f"[gwosc] {len(versions)} event versions")

    # pass 1: collect parameter values for quantile edges
    analyses: list[tuple[dict, list]] = []
    values: dict[tuple[str, str], list[float]] = {}
    unc_values: dict[str, list[float]] = {}
    for i, v in enumerate(versions, 1):
        short = v["shortName"]
        d = _get(f"event-versions/{short}/parameters",
                 f"params_{_slug(short)}.json")
        res = d.get("results", [])
        analyses.append((v, res))
        for a in res:
            for p in a.get("parameters") or []:
                b = _num(p.get("best"))
                if b is None:
                    continue
                key = (_clean(p["name"]), _clean(p.get("unit")))
                values.setdefault(key, []).append(b)
                ue, le = _num(p.get("upper_error")), _num(p.get("lower_error"))
                if ue is not None and le is not None and b != 0:
                    unc_values.setdefault(_clean(p["name"]), []).append(
                        abs((ue - le) / 2.0) / abs(b))
        if i % 100 == 0:
            print(f"  ...{i}/{len(versions)} parameter sets", flush=True)

    def _edges(series: pd.Series):
        if len(series) < MIN_VALUES_TO_BIN:
            return None
        q = min(N_QUANTILES, max(2, series.nunique()))
        e = sorted(set(series.quantile([j / q for j in range(q + 1)]).tolist()))
        return e if len(e) >= 2 else None

    val_edges = {k: e for k, vs in values.items()
                 if (e := _edges(pd.Series(vs, dtype="float64"))) is not None}
    unc_edges = {k: e for k, vs in unc_values.items()
                 if (e := _edges(pd.Series(vs, dtype="float64"))) is not None}
    print(f"[gwosc] value bins for {len(val_edges)}/{len(values)} "
          f"(parameter, unit) pairs; uncertainty bins for "
          f"{len(unc_edges)}/{len(unc_values)} parameters "
          f"(dropped: <{MIN_VALUES_TO_BIN} values or degenerate)")

    def _pick(e, val):
        for lo, hi in zip(e, e[1:]):
            if lo <= val <= hi:
                return lo, hi
        return (e[0], e[1]) if val < e[0] else (e[-2], e[-1])

    def value_bin(name, unit, val):
        e = val_edges.get((name, unit))
        if e is None:
            return None
        lo, hi = _pick(e, val)
        us = _slug(unit)
        bid = f"bin:{_slug(name)}_{_fmt(lo)}_{_fmt(hi)}" + (f"_{us}" if us else "")
        return node(bid, f"{_fmt(lo)}-{_fmt(hi)} {unit}".strip(), "Bin")

    def unc_bin(name, rel):
        e = unc_edges.get(name)
        if e is None:
            return None
        lo, hi = _pick(e, rel)
        return node(f"bin:rel_uncertainty_{_slug(name)}_{_fmt(lo)}_{_fmt(hi)}",
                    f"relative uncertainty {_fmt(lo)}-{_fmt(hi)}", "Bin")

    # pass 2: emit
    _YEAR = re.compile(r"^GW(\d{2})\d{4}")
    n_meas = 0
    for v, res in analyses:
        name, short = _clean(v["name"]), _clean(v["shortName"])
        eid = node(f"evt:{_slug(name)}", name, "Event")
        vid = node(f"ver:{_slug(short)}", short, "EventVersion")
        prov = f"gwosc#{short}"
        m = _YEAR.match(name)
        year = 2000 + int(m.group(1)) if m else None
        doi = _clean(v.get("doi")).replace("https://doi.org/", "")
        doi = "" if _isna(doi) else doi

        add(eid, "has_version", vid, "has version",
            "Event", "EventVersion", prov, year, doi)
        c = cnode("catalog", v.get("catalog"))
        if c:
            add(vid, "in_catalog", c, "in catalog",
                "EventVersion", "Class", prov, year, doi)
        rid = run_for(v.get("gps"))
        if rid:
            add(vid, "in_observing_run", rid, "in observing run",
                "EventVersion", "ObservingRun", prov, year, doi)
        for det in v.get("detectors") or []:
            did = node(f"det:{_slug(det)}", _clean(det), "Detector")
            add(vid, "observed_by_detector", did, "observed by detector",
                "EventVersion", "Detector", prov, year, doi)

        for a in res:
            an = _clean(a.get("name"))
            if not an:
                continue
            aid = node(f"pe:{_slug(short)}_{_slug(an)}", an, "Analysis")
            aprov = f"gwosc#{short}/{an}"
            add(vid, "has_analysis", aid, "has analysis",
                "EventVersion", "Analysis", aprov, year, doi)
            for ns, rid_, rtx, val in [
                    ("pipeline", "used_pipeline", "used pipeline",
                     a.get("pipeline")),
                    ("pipelinetype", "has_pipeline_type", "has pipeline type",
                     a.get("pipeline_type")),
                    ("waveform", "used_waveform_family",
                     "used waveform family", a.get("waveform_family"))]:
                c = cnode(ns, val)
                if c:
                    add(aid, rid_, c, rtx, "Analysis", "Class", aprov, year, doi)
            if a.get("is_preferred"):
                add(aid, "has_flag", cnode("flag", "preferred analysis"),
                    "has flag", "Analysis", "Class", aprov, year, doi)

            for p in a.get("parameters") or []:
                pn, unit = _clean(p.get("name")), _clean(p.get("unit"))
                b = _num(p.get("best"))
                if not pn or b is None:
                    continue
                mid = node(f"meas:{_slug(short)}_{_slug(an)}_{_slug(pn)}",
                           f"{pn} of {name} from {an}", "Measurement")
                n_meas += 1
                add(aid, "has_measurement", mid, "has measurement",
                    "Analysis", "Measurement", aprov, year, doi)
                pc = cnode("parameter", pn)
                if pc:
                    add(mid, "measures_property", pc, "measures property",
                        "Measurement", "Class", aprov, year, doi)
                vb = value_bin(pn, unit, b)
                if vb:
                    add(mid, "has_value_bin", vb, "has value bin",
                        "Measurement", "Bin", aprov, year, doi)
                ue, le = _num(p.get("upper_error")), _num(p.get("lower_error"))
                if ue is not None and le is not None and b != 0:
                    ub = unc_bin(pn, abs((ue - le) / 2.0) / abs(b))
                    if ub:
                        add(mid, "has_uncertainty_bin", ub,
                            "has uncertainty bin",
                            "Measurement", "Bin", aprov, year, doi)
                if p.get("is_upper_limit"):
                    add(mid, "has_flag", cnode("flag", "upper limit"),
                        "has flag", "Measurement", "Class", aprov, year, doi)
                elif p.get("is_lower_limit"):
                    add(mid, "has_flag", cnode("flag", "lower limit"),
                        "has flag", "Measurement", "Class", aprov, year, doi)

    print(f"[gwosc] {n_meas:,} reified parameter estimates")

    # ---- id injectivity assertion --------------------------------------
    collisions = {k: sorted(v) for k, v in id_sources.items() if len(v) > 1}
    print(f"[gwosc] id map: {len(id_sources):,} ids; "
          f"{len(collisions)} received >1 distinct source string")
    for k, v in sorted(collisions.items())[:10]:
        print(f"    {k}  <-  {v[:4]}")
    hard = {k: v for k, v in collisions.items()
            if k.startswith(("evt:", "ver:", "pe:", "meas:", "run:", "det:"))}
    assert not hard, (
        f"ID COLLISION on {len(hard)} object ids: {list(hard.items())[:5]}")

    triples = pd.DataFrame(
        [(h, r, t, ent_text[h], rtx, ent_text[t], ht, tt,
          SOURCE_DOMAIN, prov, y, doi)
         for (h, r, t, rtx, ht, tt, prov, y, doi) in rows],
        columns=COLS)
    triples["year"] = triples["year"].astype("Int64")
    triples = triples[triples.head_id != triples.tail_id]
    triples = triples.drop_duplicates().reset_index(drop=True)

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

    print(f"[gwosc] {len(triples):,} triples | {len(ents):,} entities | "
          f"{len(rels)} relations")
    print("  triples by relation:")
    for r, n in triples.relation_id.value_counts().items():
        print(f"    {r:26s} {n:,}")
    print("  entities by type:")
    for t, n in ents["type"].value_counts().items():
        print(f"    {t:14s} {n:,}")
    print(f"  year on {int(triples['year'].notna().sum()):,} triples, "
          f"doi on {int((triples['doi'].str.len() > 0).sum()):,} triples")
    return triples


if __name__ == "__main__":
    harvest_gwosc()
