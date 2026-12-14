"""Phase 0 -- Macrostrat harvest (stratigraphy + stratigraphic geochemistry).

Source
------
API      : https://macrostrat.org/api/v2   (open, no key, no registration)
Landing  : https://macrostrat.org
Citation : Peters, S.E., Husson, J.M., Czaplewski, J. (2018) "Macrostrat: A
           Platform for Geological Data Integration and Deep-Time Earth Crust
           Research", Geochemistry, Geophysics, Geosystems.  doi:10.1029/2018GC007467
Scale    : 133,418 stratigraphic units across 3,878 columns in 12 projects,
           plus ~1.25M geochemical / geochronological measurements.

License (VERIFIED)
------------------
Every v2 API response carries the license inline:
    {"success": {"v": 2, "license": "CC-BY 4.0", ...}}
i.e. CC-BY-4.0 -- attribution only, redistribution of derived data permitted.

Endpoints used (all cached under data/raw/macrostrat/)
-------------------------------------------------------
  /defs/projects?all                              project list
  /columns?all&project_id=<p>                     column metadata
  /units?all&project_id=<p>&response=long         the stratigraphic units
  /defs/{lithologies,environments,econs,intervals,refs}?all     controlled vocab
  /measurements?measurement_id=<m>&response=long&show_values    measurements

NB project_id=14 ("core") is a re-packaging of the other projects and is EXCLUDED
-- including it would duplicate 39,338 units.  The 12 remaining projects sum to
exactly the 133,418 units Macrostrat advertises.

What the triples encode
-----------------------
Stratigraphic architecture (units are the nodes):

  unit --in_column-->            col:<col_id>
  unit --in_section-->           sect:<section_id>
  unit --overlies-->             unit:<unit_id>        (superposition; units_below)
  unit --has_lithology-->        class:lith/shale
  unit --has_environment-->      class:env/delta_plain
  unit --has_economic_attribute->class:econ/coal
  unit --has_top_interval-->     intv:holocene
  unit --has_bottom_interval-->  intv:holocene
  unit --has_stratigraphic_name->strat:<strat_name_id>
  unit --has_thickness_bin-->    bin:thickness_10_100_m
  col  --in_project-->           class:project/north_america
  col  --in_column_group-->      class:colgroup/southern_appalachians

Controlled-vocabulary taxonomy (deduped, from the /defs endpoints):

  class:lith/shale --has_lithology_type--> class:lithtype/siliciclastic
  class:lithtype/siliciclastic --has_lithology_class--> class:lithclass/sedimentary
  (same shape for environments and economic attributes)
  intv:holocene --has_interval_type--> class:intvtype/age

Measurement events are REIFIED -- a Macrostrat measurement is a value of a
property measured on a phase by a method on a sample, so the conditions must be
first-class nodes and must NOT be baked into relation ids:

  unit --has_measurement-->        meas:ms_<measuremeta>_<measurement>
  meas --taken_from_sample-->      samp:ms_<measuremeta_id>
  meas --measured_property-->      class:property/sio2
  meas --measured_on_phase-->      class:phase/whole_rock
  meas --used_method-->            class:method/xrf
  meas --has_value_bin-->          bin:sio2_45.2_52.8_weight_pct
  samp --has_matrix-->             class:lith/shale

Binning
-------
* unit thickness: fixed decade edges 0-1, 1-10, 10-100, 100-1000, >1000 m
  (physically meaningful, spans the observed range).
* measurement values: QUANTILE bins (quintiles) computed per
  (measurement, measure_units) over Macrostrat's own distribution -- necessary
  because the value scale differs by orders of magnitude between properties
  (weight pct vs ppm vs Ma).  The bin is *named* with its real numeric edges,
  e.g. bin:sio2_45.20_52.80_weight_pct  ->  "45.20-52.80 weight pct".
  Properties with fewer than 50 values are binned with as many quantiles as the
  data supports (>= 2) or dropped if degenerate.

Size cap
--------
Full conversion exceeds the ~2M-triple cap.  The stratigraphic layer is kept in
full; the MEASUREMENT layer is subsampled DETERMINISTICALLY by a uniform stride
over measurement groups sorted by (measurement_id, measuremeta_id) -- every k-th
group, k the smallest integer that brings the total under 1,900,000.  Uniform
stride, not a head slice, so the kept measurements stay spread across all
properties and samples.

Provenance / year / doi
-----------------------
provenance = "macrostrat#unit/<unit_id>", "macrostrat#col/<col_id>",
             "macrostrat#meas/<measuremeta_id>/<measurement_id>",
             "macrostrat#defs/<vocab>" for the deduped taxonomy edges.
year       = pub_year of the source reference (/defs/refs) when the record cites
             one, else "" -- never fabricated.
doi        = the reference's own DOI when /defs/refs supplies one, else "".

Additive contract: writes only under data/{raw,processed}/macrostrat/.

Run:
    python -m data_pipeline.harvest_macrostrat
"""
from __future__ import annotations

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
RAW = os.path.join(DATA_ROOT, "raw", "macrostrat")
PROC = os.path.join(DATA_ROOT, "processed", "macrostrat")

API = "https://macrostrat.org/api/v2"
SOURCE_DOMAIN = "macrostrat"
EXCLUDE_PROJECTS = {14}          # "core" duplicates the other projects
TRIPLE_CAP = 1_900_000
N_QUANTILES = 5                  # quintiles for measurement-value bins

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi"]


# ---------------------------------------------------------------- fetch/cache
def _download(url: str, dest: str) -> None:
    """Fetch `url` to `dest`.

    Prefers curl: on some hosts Python's urllib stalls ~90s per request on
    IPv6 happy-eyeballs fallback while curl connects instantly, and this script
    makes ~150 requests.  Falls back to urllib when curl is unavailable.
    """
    tmp = dest + ".part"
    if shutil.which("curl"):
        rc = subprocess.run(
            ["curl", "-sSL", "--fail", "--max-time", "900", "-o", tmp, url],
            capture_output=True, text=True)
        if rc.returncode != 0:
            raise RuntimeError(f"curl failed for {url}: {rc.stderr.strip()}")
    else:
        with urllib.request.urlopen(url, timeout=900) as r, open(tmp, "wb") as fh:
            shutil.copyfileobj(r, fh)
    os.replace(tmp, dest)


def _get(path: str, cache: str) -> list[dict]:
    """GET {API}/{path}, cache the raw JSON under raw/macrostrat/, return data."""
    os.makedirs(RAW, exist_ok=True)
    fn = os.path.join(RAW, cache)
    if not os.path.exists(fn):
        url = f"{API}/{path}"
        for attempt in range(4):
            try:
                _download(url, fn)
                break
            except Exception as ex:            # transient 502s on big payloads
                if attempt == 3:
                    raise
                print(f"  retry {attempt + 1} on {url}: {ex}", flush=True)
                time.sleep(5 * (attempt + 1))
        print(f"  fetched {url} -> {cache} "
              f"({os.path.getsize(fn) / 1e6:.1f} MB)", flush=True)
    with open(fn, "rb") as fh:
        blob = json.load(fh)
    ok = blob["success"]
    assert ok["license"] == "CC-BY 4.0", f"unexpected license {ok['license']!r}"
    return ok["data"]


# ---------------------------------------------------------------- normalisation
_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-./+]+")


def _clean(s) -> str:
    return _WS.sub(" ", str(s if s is not None else "").strip())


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
    return None if f != f else f          # drop NaN


# ---------------------------------------------------------------- thickness bins
# Fixed decade edges in metres -- physically meaningful, not quantiles.
_THICK_EDGES = [0, 1, 10, 100, 1000]


def _thickness_bin(v) -> tuple[str, str] | None:
    f = _num(v)
    if f is None or f <= 0:
        return None
    for lo, hi in zip(_THICK_EDGES, _THICK_EDGES[1:]):
        if lo <= f < hi:
            return (f"thickness_{lo}_{hi}_m", f"{lo}-{hi} m")
    return ("thickness_gt_1000_m", "> 1000 m")


# ---------------------------------------------------------------- build
def harvest_macrostrat() -> pd.DataFrame:
    os.makedirs(RAW, exist_ok=True)

    ent_text: dict[str, str] = {}
    ent_type: dict[str, str] = {}
    rel_text: dict[str, str] = {}
    id_sources: dict[str, set[str]] = {}

    placeholder_ids: set[str] = set()

    def node(eid: str, text: str, etype: str, placeholder: bool = False) -> str:
        """Register an entity.

        `placeholder=True` marks a stand-in surface form minted because the node
        was first reached through an edge (e.g. `overlies` naming a unit we have
        not read yet).  A later real name UPGRADES it -- without this, ~90% of
        StratUnit surface forms end up as "unit 12345" purely from edge order.
        Real names never overwrite each other: first real registration wins.
        """
        text = _clean(text) or eid
        if not placeholder:
            id_sources.setdefault(eid, set()).add(text)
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

    def cnode(ns: str, text: str) -> str | None:
        """A namespaced Class node.  The namespace is essential: 'shale' as a
        lithology and 'shale' as anything else must not silently merge."""
        s = _slug(text)
        if not s:
            return None
        return node(f"class:{ns}/{s}", _clean(text), "Class")

    strat_rows: list[tuple] = []          # stratigraphic layer (kept in full)
    meas_rows: list[tuple] = []           # measurement layer   (subsampled)

    def add(bucket: list, h, r, t, rtx, ht, tt, prov, year="", doi=""):
        rel_text.setdefault(r, rtx)
        bucket.append((h, r, t, rtx, ht, tt, prov, year, doi))

    # ---------------- references (year / doi lookup) -------------------
    refs = {r["ref_id"]: r for r in _get("defs/refs?all", "defs_refs.json")}

    def ref_meta(ref_id):
        r = refs.get(ref_id)
        if not r:
            return "", ""
        y = r.get("pub_year")
        return (str(int(y)) if y else ""), (r.get("doi") or "")

    # ---------------- controlled vocabularies + taxonomy ---------------
    liths = _get("defs/lithologies?all", "defs_lithologies.json")
    envs = _get("defs/environments?all", "defs_environments.json")
    econs = _get("defs/econs?all", "defs_econs.json")
    intervals = _get("defs/intervals?all", "defs_intervals.json")

    lith_by_id, env_by_id, econ_by_id = {}, {}, {}
    for rows, key, ns, tns, cns, rid_t, rid_c, by_id in [
        (liths, "lith_id", "lith", "lithtype", "lithclass",
         ("has_lithology_type", "has lithology type"),
         ("has_lithology_class", "has lithology class"), lith_by_id),
        (envs, "environ_id", "env", "envtype", "envclass",
         ("has_environment_type", "has environment type"),
         ("has_environment_class", "has environment class"), env_by_id),
        (econs, "econ_id", "econ", "econtype", "econclass",
         ("has_economic_type", "has economic type"),
         ("has_economic_class", "has economic class"), econ_by_id),
    ]:
        for d in rows:
            nid = cnode(ns, d["name"])
            if nid is None:
                continue
            by_id[d[key]] = (nid, _clean(d["name"]))
            tid = cnode(tns, d.get("type"))
            cid = cnode(cns, d.get("class"))
            prov = f"macrostrat#defs/{ns}/{d[key]}"
            if tid:
                add(strat_rows, nid, rid_t[0], tid, rid_t[1], "Class", "Class", prov)
                if cid:
                    add(strat_rows, tid, rid_c[0], cid, rid_c[1], "Class", "Class",
                        f"macrostrat#defs/{tns}/{_slug(d.get('type'))}")
            elif cid:
                add(strat_rows, nid, rid_c[0], cid, rid_c[1], "Class", "Class", prov)

    # Intervals are keyed by NAME, not int_id, on purpose: the same chron can
    # appear as several definition rows across timescales (e.g. "Matuyama" is
    # int_id 1508 and 1514) and those are one geologic interval, not two.  The
    # merge is therefore intended -- but it means the taxonomy edge would be
    # emitted once per definition row, so it is deduped here.
    intv_by_id: dict[int, str] = {}
    seen_intv_type: set[tuple[str, str]] = set()
    for d in intervals:
        s = _slug(d["name"])
        if not s:
            continue
        iid = node(f"intv:{s}", _clean(d["name"]), "Interval")
        intv_by_id[d["int_id"]] = iid
        t = cnode("intvtype", d.get("int_type"))
        if t and (iid, t) not in seen_intv_type:
            seen_intv_type.add((iid, t))
            add(strat_rows, iid, "has_interval_type", t, "has interval type",
                "Interval", "Class", f"macrostrat#defs/intervals/{d['int_id']}")

    # ---------------- projects & columns --------------------------------
    projects = [p for p in _get("defs/projects?all", "defs_projects.json")
                if p["project_id"] not in EXCLUDE_PROJECTS]
    print(f"[macrostrat] {len(projects)} projects "
          f"({sum(p['t_units'] for p in projects):,} units advertised)")

    col_ids: set[int] = set()
    for p in projects:
        pid = p["project_id"]
        pnode = cnode("project", p["project"])
        for c in _get(f"columns?all&project_id={pid}", f"columns_p{pid}.json"):
            cid = node(f"col:{c['col_id']}", _clean(c["col_name"]) or
                       f"column {c['col_id']}", "Column")
            col_ids.add(c["col_id"])
            prov = f"macrostrat#col/{c['col_id']}"
            y, doi = ref_meta((c.get("refs") or [None])[0])
            if pnode:
                add(strat_rows, cid, "in_project", pnode, "in project",
                    "Column", "Class", prov, y, doi)
            g = cnode("colgroup", c.get("col_group"))
            if g:
                add(strat_rows, cid, "in_column_group", g, "in column group",
                    "Column", "Class", prov, y, doi)
    print(f"[macrostrat] {len(col_ids):,} columns")

    # ---------------- units ---------------------------------------------
    seen_units: set[int] = set()
    n_units = 0
    for p in projects:
        pid = p["project_id"]
        units = _get(f"units?all&project_id={pid}&response=long",
                     f"units_p{pid}.json")
        for u in units:
            uid_int = u["unit_id"]
            if uid_int in seen_units:      # projects must not overlap; assert it
                raise AssertionError(f"unit_id {uid_int} seen in two projects")
            seen_units.add(uid_int)
            n_units += 1
            uid = node(f"unit:{uid_int}",
                       _clean(u.get("unit_name")) or f"unit {uid_int}", "StratUnit")
            prov = f"macrostrat#unit/{uid_int}"
            y, doi = ref_meta((u.get("refs") or [None])[0])

            if u.get("col_id"):
                cid = node(f"col:{u['col_id']}", f"column {u['col_id']}", "Column",
                           placeholder=True)
                add(strat_rows, uid, "in_column", cid, "in column",
                    "StratUnit", "Column", prov, y, doi)
            if u.get("section_id"):
                sid = node(f"sect:{u['section_id']}",
                           f"section {u['section_id']}", "Section")
                add(strat_rows, uid, "in_section", sid, "in section",
                    "StratUnit", "Section", prov, y, doi)
            for lb in (u.get("units_below") or []):
                if lb and lb != uid_int:
                    bid = node(f"unit:{lb}", f"unit {lb}", "StratUnit",
                               placeholder=True)
                    add(strat_rows, uid, "overlies", bid, "overlies",
                        "StratUnit", "StratUnit", prov, y, doi)
            for d in (u.get("lith") or []):
                lid = lith_by_id.get(d.get("lith_id"))
                if lid:
                    add(strat_rows, uid, "has_lithology", lid[0], "has lithology",
                        "StratUnit", "Class", prov, y, doi)
            for d in (u.get("environ") or []):
                eid = env_by_id.get(d.get("environ_id"))
                if eid:
                    add(strat_rows, uid, "has_environment", eid[0],
                        "has environment", "StratUnit", "Class", prov, y, doi)
            for d in (u.get("econ") or []):
                cid2 = econ_by_id.get(d.get("econ_id"))
                if cid2:
                    add(strat_rows, uid, "has_economic_attribute", cid2[0],
                        "has economic attribute", "StratUnit", "Class", prov, y, doi)
            for fld, rid, rtx in [("t_int_id", "has_top_interval", "has top interval"),
                                  ("b_int_id", "has_bottom_interval",
                                   "has bottom interval")]:
                iid = intv_by_id.get(u.get(fld))
                if iid:
                    add(strat_rows, uid, rid, iid, rtx,
                        "StratUnit", "Interval", prov, y, doi)
            if u.get("strat_name_id"):
                snid = node(f"strat:{u['strat_name_id']}",
                            _clean(u.get("strat_name_long")) or
                            f"strat name {u['strat_name_id']}", "StratName")
                add(strat_rows, uid, "has_stratigraphic_name", snid,
                    "has stratigraphic name", "StratUnit", "StratName", prov, y, doi)
            tb = _thickness_bin(u.get("max_thick"))
            if tb:
                bid = node(f"bin:{tb[0]}", tb[1], "Bin")
                add(strat_rows, uid, "has_thickness_bin", bid, "has thickness bin",
                    "StratUnit", "Bin", prov, y, doi)
    print(f"[macrostrat] {n_units:,} units -> {len(strat_rows):,} stratigraphic triples")

    # ---------------- measurements (reified) -----------------------------
    mdefs = _get("defs/measurements?all", "defs_measurements.json")
    groups: list[dict] = []
    for d in sorted(mdefs, key=lambda x: x["measure_id"]):
        mid = d["measure_id"]
        rows = _get(
            f"measurements?measurement_id={mid}&response=long&show_values",
            f"meas_{mid}.json")
        for r in rows:
            vals = [x for x in (_num(v) for v in (r.get("measure_value") or []))
                    if x is not None]
            if not vals or not r.get("unit_id"):
                continue
            groups.append(dict(
                measurement_id=mid,
                measuremeta_id=r["measuremeta_id"],
                measurement=_clean(r.get("measurement")) or d["name"],
                units=_clean(r.get("measure_units")),
                phase=_clean(r.get("measure_phase")),
                method=_clean(r.get("method")),
                unit_id=r["unit_id"],
                samp_lith_id=r.get("samp_lith_id"),
                sample_name=_clean(r.get("sample_name")),
                ref_id=r.get("ref_id"),
                value=sum(vals) / len(vals),
            ))
    print(f"[macrostrat] {len(groups):,} measurement groups fetched")

    md = pd.DataFrame(groups).sort_values(
        ["measurement_id", "measuremeta_id"], kind="mergesort").reset_index(drop=True)
    # keep only measurements whose unit actually exists in our unit set
    md = md[md.unit_id.isin(seen_units)].reset_index(drop=True)

    # ---- quantile bins per (measurement, units) -------------------------
    def _fmt(x: float) -> str:
        return f"{x:.4g}"

    bin_lookup: dict[tuple, list] = {}
    for (m, un), g in md.groupby(["measurement", "units"], sort=True):
        v = g["value"]
        q = min(N_QUANTILES, max(2, v.nunique()))
        try:
            edges = sorted(set(v.quantile([i / q for i in range(q + 1)]).tolist()))
        except Exception:
            continue
        if len(edges) < 2:
            continue
        bin_lookup[(m, un)] = edges

    def value_bin(m, un, val):
        edges = bin_lookup.get((m, un))
        if not edges:
            return None
        for lo, hi in zip(edges, edges[1:]):
            if lo <= val <= hi:
                break
        else:
            lo, hi = (edges[0], edges[1]) if val < edges[0] else (edges[-2], edges[-1])
        us = _slug(un) or "unitless"
        return (f"{_slug(m)}_{_fmt(lo)}_{_fmt(hi)}_{us}",
                f"{_fmt(lo)}-{_fmt(hi)} {un}".strip())

    def emit_measurement(r) -> list[tuple]:
        out: list[tuple] = []
        mkey = f"meas:ms_{r.measuremeta_id}_{r.measurement_id}"
        sid = f"samp:ms_{r.measuremeta_id}"
        uid = f"unit:{r.unit_id}"
        prov = f"macrostrat#meas/{r.measuremeta_id}/{r.measurement_id}"
        y, doi = ref_meta(r.ref_id)
        node(mkey, f"{r.measurement} measurement on sample {r.measuremeta_id}",
             "Measurement")
        node(sid, r.sample_name or f"macrostrat sample {r.measuremeta_id}", "Sample")
        node(uid, f"unit {r.unit_id}", "StratUnit", placeholder=True)
        out.append((uid, "has_measurement", mkey, "has measurement",
                    "StratUnit", "Measurement", prov, y, doi))
        out.append((mkey, "taken_from_sample", sid, "taken from sample",
                    "Measurement", "Sample", prov, y, doi))
        p = cnode("property", r.measurement)
        if p:
            out.append((mkey, "measured_property", p, "measured property",
                        "Measurement", "Class", prov, y, doi))
        ph = cnode("phase", r.phase)
        if ph:
            out.append((mkey, "measured_on_phase", ph, "measured on phase",
                        "Measurement", "Class", prov, y, doi))
        me = cnode("method", r.method)
        if me:
            out.append((mkey, "used_method", me, "used method",
                        "Measurement", "Class", prov, y, doi))
        vb = value_bin(r.measurement, r.units, r.value)
        if vb:
            bid = node(f"bin:{vb[0]}", vb[1], "Bin")
            out.append((mkey, "has_value_bin", bid, "has value bin",
                        "Measurement", "Bin", prov, y, doi))
        lt = lith_by_id.get(r.samp_lith_id)
        if lt:
            out.append((sid, "has_matrix", lt[0], "has matrix",
                        "Sample", "Class", f"macrostrat#samp/{r.measuremeta_id}",
                        y, doi))
        return out

    per_meas = [len(emit_measurement(r)) for r in md.itertuples(index=False)]
    budget = TRIPLE_CAP - len(strat_rows)
    stride = 1
    while budget > 0 and sum(per_meas[::stride]) > budget:
        stride += 1
    keep = list(range(0, len(md), stride)) if budget > 0 else []
    print(f"[macrostrat] measurement layer: {sum(per_meas):,} triples at full "
          f"resolution; budget {budget:,} -> stride {stride} keeps "
          f"{len(keep):,}/{len(md):,} measurement groups")

    md_keep = md.iloc[keep]
    for r in md_keep.itertuples(index=False):
        for row in emit_measurement(r):
            rel_text.setdefault(row[1], row[3])
            meas_rows.append(row)

    # ---------------- assemble ------------------------------------------
    rows = strat_rows + meas_rows
    triples = pd.DataFrame(
        [(h, r, t, ent_text[h], rtx, ent_text[t], ht, tt,
          SOURCE_DOMAIN, prov, y, doi)
         for (h, r, t, rtx, ht, tt, prov, y, doi) in rows],
        columns=COLS)
    triples = triples[triples.head_id != triples.tail_id]
    triples = triples.drop_duplicates().reset_index(drop=True)

    merged = {k: sorted(v) for k, v in id_sources.items()
              if len({s.lower() for s in v}) > 1}
    print(f"[macrostrat] id map: {len(id_sources):,} ids; {len(merged)} received "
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

    print(f"[macrostrat] {len(triples):,} triples | {len(ents):,} entities | "
          f"{len(rels)} relations")
    print("  triples by relation:")
    for r, n in triples.relation_id.value_counts().items():
        print(f"    {r:28s} {n:,}")
    print("  entities by type:")
    for t, n in ents["type"].value_counts().items():
        print(f"    {t:14s} {n:,}")
    yn = int((triples["year"].astype(str).str.len() > 0).sum())
    dn = int((triples["doi"].astype(str).str.len() > 0).sum())
    print(f"  year on {yn:,} triples, doi on {dn:,} triples")
    return triples


if __name__ == "__main__":
    harvest_macrostrat()
