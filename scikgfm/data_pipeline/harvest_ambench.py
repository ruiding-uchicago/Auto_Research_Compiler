"""Phase 0 -- NIST AM Bench harvest (additive manufacturing: process -> structure -> property).

Source
------
Catalog  : https://ambench2022.nist.gov  -- the AM Bench measurements metadata
           catalog, a NIST Materials Data Curation System (MDCS/CDCS) instance.
API      : POST https://ambench2022.nist.gov/rest/data/query/  (anonymous, open;
           body {"query":"{}"}, paginated 10/page, 1029 records)
           GET  https://ambench2022.nist.gov/rest/template-version-manager/global/
Landing  : https://www.nist.gov/ambench
Registry : https://data.nist.gov/rmm/records?searchphrase=AM+Bench  (the NIST
           Public Data Repository records the catalog documents point at)
Scale    : 1,029 curated XML documents (980 AMDoc + 49 AMBlob) validated against
           the AM Bench 2022 schema (doi:10.18434/mds2-2933).

NB the GET /rest/data/ endpoint is 401 (auth required) but the POST
/rest/data/query/ endpoint is anonymous and returns full xml_content -- so this
is NOT a registration-walled source in the sense of harvest conventions section 6.

License (VERIFIED -- and this is the crux for this source)
-----------------------------------------------------------
Every AM Bench record in the NIST Public Data Repository carries, in its NERDm
metadata, the field:
    "license": "https://www.nist.gov/open/license"
That page distinguishes two regimes, and AM Bench falls in the SECOND:

  * NIST Standard Reference Data (SRD) IS copyrighted -- "The Standard Reference
    Data Act, 15 U.S.C. section 290e, empowers the Secretary of Commerce to
    secure copyright on behalf of the United States in Standard Reference Data
    (SRD) prepared by NIST."  The SRD family is excluded from this corpus for
    exactly that reason.

  * AM Bench is NOT SRD.  It is a NIST Public Data Repository data publication,
    and the same page states: "Data/works created by NIST employees that are not
    covered by the Standard Reference Data Act are subject to 17 U.S.C. section
    105 and generally are not subject to copyright protection within the United
    States."

So AM Bench is US-Government public domain, verified per-DOI via the `license`
field on each PDR record rather than assumed from the NIST domain name.
Registry license string: "public-domain-nist-17usc105".

WHAT IS DELIBERATELY NOT HARVESTED
-----------------------------------
1. **Raw measurement payloads.**  The property values behind these measurements
   live in per-dataset archives in the PDR (e.g. an 8.8 GB stress-strain zip for
   CHAL-AMB2022-04-MaTTO).  Those are time series -- load-displacement traces,
   thermography frame stacks, XCT volumes -- and harvest conventions section 6 forbids
   forcing pure time series into triples.  Only file-level metadata is read.
2. **The challenge "answer key" spreadsheets.**  A handful of small xlsx files
   (e.g. "AMB2025-02 prediction answers.xlsx", "CHAL-AMB2025-06-PMPG_AnswerKey.
   xlsx") DO carry the headline numbers -- elastic modulus 123.6 +/- 5.9 GPa,
   0.2% yield strength 690.7 +/- 3.1 MPa.  They are NOT harvested because each
   one has a bespoke hand-made sheet layout with no shared schema; there are ~7
   of them, they would contribute a few dozen triples, and extracting them would
   mean seven fragile one-off parsers whose breakage would be silent.  Per the
   brief's own standing rule -- prefer a clean partial deliverable to a forced
   one -- the numeric property layer is SKIPPED and reported, not faked.
   CONSEQUENCE, stated plainly: the process->structure->property chain is
   complete and quantitative on the PROCESS side (real binned laser power, scan
   speed, spot size, substrate temperature) and on the measurement-CONDITION
   side, but the terminal property VALUE is represented by the property CLASS
   the measurement targets (`measures_quantity -> class:quantity/yield_stress`),
   not a value bin.  There is no `specimen --has_yield_strength--> bin:` edge,
   because the metadata catalog does not contain that number.

What the triples encode
-----------------------
PROCESS layer (the AM Bench value proposition):

  proc:aamb2022-ti64-d1-o2_pbf-lb --has_build_process_type--> class:processtype/laserpowderbedfusion
  proc:*  --used_build_machine-->            dev:aps_am_simulator
  proc:*  --performed_at_facility-->         class:facility/aps
  proc:*  --has_build_atmosphere-->          class:atmosphere/argon
  proc:*  --uses_substrate-->                samp:<substrate>
  proc:*  --has_substrate_temperature_bin--> bin:substrate_temperature_*
  proc:*  --produces-->                      samp:<build>
  proc:*  --addresses_challenge-->           class:challenge/chal-amb2022-01-scan-aa
  proc:*  --has_component_process-->         proc:<component>

Laser parameters hang off the COMPONENT process, not the build process, because
one build runs several components at different settings -- so the setting is a
property of a node, never of a relation id:

  proc:<component> --has_laser_power_bin-->     bin:laser_power_285_473_w
  proc:<component> --has_scan_speed_bin-->      bin:scan_speed_600_1000_mm_s
  proc:<component> --has_beam_spot_size_bin-->  bin:beam_spot_size_*
  proc:<component> --has_laser_parameter_type-->class:laserparamtype/infill
  proc:<component> --has_power_profile-->       class:powerprofile/gaussian
  proc:<component> --has_layer_count_bin-->     bin:*
  proc:<component> --monitored_by_measurement-->meas:<in-situ measurement>

STRUCTURE / specimen layer:

  samp:*  --made_from_material-->  mat:<powder or stock>
  samp:*  --part_of-->             samp:<parent part>
  samp:*  --has_condition-->       class:condition/as_built
  samp:*  --has_purpose-->         class:purpose/serial_sectioning
  samp:*  --for_benchmark-->       class:benchmark/amb2022-01
  samp:*  --located_at-->          class:location/afrl
  mat:*   --supplied_by-->         class:supplier/electro_optical_systems_finland
  mat:*   --has_atomization_type-->class:atomization/nitrogen

materialClass is a "; "-delimited taxonomy chain ("metal; alloy; Ni alloy;
Ni-based super alloy; IN625") and is expanded into a real class hierarchy rather
than kept as one opaque string:

  samp:*  --has_material_class-->  class:materialclass/in625
  class:materialclass/in625 --is_subclass_of--> class:materialclass/ni-based_super_alloy
  class:materialclass/ni-based_super_alloy --is_subclass_of--> class:materialclass/ni_alloy   (etc.)

PROPERTY / measurement layer -- REIFIED, per harvest conventions section 4:

  meas:*  --used_technique-->         class:technique/scanning_electron_microscopy
  meas:*  --has_measurement_type-->   class:meastype/mechanical_testing
  meas:*  --measures_quantity-->      class:quantity/yield_stress
  meas:*  --used_instrument-->        dev:mts_858
  meas:*  --performed_at_facility-->  class:facility/nist
  meas:*  --performed_on_specimen-->  samp:*
  meas:*  --has_specimen_condition--> class:condition/cross-sectioned
  meas:*  --related_to_measurement--> meas:*
  meas:*  --uses_modeling_approach--> class:modeling/finite_element_modeling
  meas:*  --addresses_challenge-->    class:challenge/*
  meas:*  --has_flag-->               class:flag/calibration_measurement

Instrument settings are CONDITIONS of a measurement and get their own nodes --
never `has_accelerating_voltage_at_20kv`-style relation ids:

  meas:*  --has_condition-->     cond:<measurement>_accelerating_voltage
  cond:*  --condition_property-->class:configparam/accelerating_voltage
  cond:*  --has_value_bin-->     bin:accelerating_voltage_15_20_kv

Elemental composition is reified per constituent:

  meas:<composition> --has_constituent_measurement--> meas:<composition>_ni
  meas:<composition>_ni --measures_element-->         elem:ni
  meas:<composition>_ni --has_mass_fraction_bin-->    bin:mass_fraction_*

Cross-document links are resolved through the catalog's own PID system
(<pid>, specimenPID, substratePID, productPID, sourceMaterialPID, parentPID,
measurementPID).  A PID that does not resolve to a harvested document is
dropped rather than turned into a dangling stub node.

Binning
-------
QUANTILE bins per (property, unit) over AM Bench's own distribution, named with
their real numeric edges (e.g. `bin:laser_power_285_473_w` -> "285-473 W").
AM Bench is a deliberately small, densely curated benchmark corpus -- a few
dozen build conditions, not a million -- so the quantile count ADAPTS to the
sample size, q = min(5, max(2, n // 4)), and a property is binned once it has
>= 12 values.  Using the sibling harvests' fixed 50-value / quintile rule would
discard laser power and scan speed, i.e. exactly the process variables this KG
exists to represent.  Properties below the threshold are dropped, not forced.

ID injectivity
--------------
Every id records the set of distinct source strings that produced it.  The
script ASSERTS injectivity for object ids (proc/samp/mat/meas/cond/dev/elem) and
that no id is claimed by two entity types.  Earlier harvests in this corpus
silently merged `BAuO3`/`BaUO3` and point groups `-4`/`4` by slugging away the
distinguishing character; AM Bench specimen designations
(`AMB2022-718-AMMT-B8-P2-L4-L5-L6`) differ by exactly such suffixes, so the
check is load-bearing.  Class-vocabulary slugs that would collide get a short
deterministic hash suffix rather than silently merging.

Provenance / year / doi
-----------------------
provenance = "ambench#cdcs/<record id>" -- the CDCS record the triple came from.
year       = calendar year of the document's own startDate (build start /
             measurement start) when present, else null.  A real recorded
             experiment date; never fabricated, never taken from a release date.
doi        = the document's journalPublication/referencePublication DOI when the
             record carries one, else "".  Never fabricated.

Additive contract: writes only under data/{raw,processed}/ambench/.

Run:
    python -m data_pipeline.harvest_ambench
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "ambench")
PROC = os.path.join(DATA_ROOT, "processed", "ambench")

CDCS = "https://ambench2022.nist.gov"
SOURCE_DOMAIN = "ambench"
MIN_VALUES_TO_BIN = 12
MAX_QUANTILES = 5

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi"]

# AMDoc child tag -> (measurement technique label)
MEAS_TAGS = {
    "AMScanningElectronMicroscopy": "scanning electron microscopy",
    "AMOpticalMicroscopy": "optical microscopy",
    "AMMechanicalTesting": "mechanical testing",
    "AMThermography": "thermography",
    "AMComposition": "composition analysis",
    "AMRadiography": "radiography",
    "AMLaserAbsorptivity": "laser absorptivity",
}
# Ids are namespaced by DOCUMENT CLASS inside the prefix (house style, cf.
# macrostrat's `class:lith/shale`).  This is not cosmetic: AM Bench reuses the
# same internal identifier across document classes -- `AAMB2022-AA5182-D1-O1`
# names BOTH an AMBuild and an AMBuildPart -- so a flat `samp:<id>` would fuse a
# whole build with one of its parts into a single node.  The type-collision
# assertion in node() caught exactly that, which is why the namespace exists.
SAMPLE_TAGS = {"AMBuildPart": ("samp:part/", "Specimen"),
               "AMBuild": ("samp:build/", "Build"),
               "AMSubstrate": ("samp:substrate/", "Substrate")}
MATERIAL_TAGS = {"Material": ("mat:material/", "Material"),
                 "Powder": ("mat:powder/", "Powder")}
PROCESS_TAGS = {"PBFLBAMBuildProcess"}

_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-.+]+")


def _clean(s) -> str:
    return _WS.sub(" ", str(s if s is not None else "").strip())


def _slug(s) -> str:
    s = _clean(s).lower().replace(" ", "_")
    s = _IDBAD.sub("_", s)
    return re.sub(r"_+", "_", s).strip("_")


def _num(v):
    try:
        f = float(_clean(v))
    except (TypeError, ValueError):
        return None
    return None if f != f else f


def _fmt(x: float) -> str:
    return f"{x:.4g}"


def _txt(el, path):
    return _clean(el.findtext(path)) if el is not None else ""


def _year(s):
    m = re.match(r"^(\d{4})-", _clean(s))
    return int(m.group(1)) if m else None


# ---------------------------------------------------------------- fetch/cache
def _fetch_records() -> list[dict]:
    """Page the anonymous CDCS query endpoint; cache one JSON per page."""
    os.makedirs(RAW, exist_ok=True)
    page, out = 1, []
    while True:
        fn = os.path.join(RAW, f"cdcs_p{page}.json")
        if not os.path.exists(fn):
            tmp = fn + ".part"
            rc = subprocess.run(
                ["curl", "-sSL", "--fail", "--max-time", "300", "-X", "POST",
                 f"{CDCS}/rest/data/query/?page={page}",
                 "-H", "Content-Type: application/json",
                 "-d", '{"query":"{}"}', "-o", tmp],
                capture_output=True, text=True)
            if rc.returncode != 0:
                raise RuntimeError(f"curl failed page {page}: {rc.stderr.strip()}")
            os.replace(tmp, fn)
            time.sleep(0.2)
        with open(fn, "rb") as fh:
            d = json.load(fh)
        out += d.get("results", [])
        if page == 1:
            print(f"[ambench] catalog advertises {d['count']} records")
        if not d.get("next"):
            break
        page += 1
    byid = {r["id"]: r for r in out}
    assert len(byid) == len(out), (
        f"CDCS returned {len(out)} rows but only {len(byid)} unique ids -- "
        f"pagination is repeating records")
    print(f"[ambench] fetched {len(byid)} unique records over {page} pages")
    return sorted(byid.values(), key=lambda r: r["id"])


# ---------------------------------------------------------------- build
def harvest_ambench() -> pd.DataFrame:
    records = _fetch_records()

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
        txt = _clean(text)
        if not txt or txt.lower() in {"na", "n/a", "none", "unknown"}:
            return None
        s = _slug(txt)
        if not s:
            return None
        key = (ns, s)
        if slug_owner.setdefault(key, txt) != txt:
            s = f"{s}-x{hashlib.md5(txt.encode()).hexdigest()[:6]}"
        return node(f"class:{ns}/{s}", txt, "Class")

    rows: list[tuple] = []

    def add(h, r, t, rtx, ht, tt, prov, year=None, doi=""):
        if h and t:
            rel_text.setdefault(r, rtx)
            rows.append((h, r, t, rtx, ht, tt, prov, year, doi))

    # ---------------- pass 1: index documents, collect numeric values -----
    docs: list[dict] = []
    pid_to_node: dict[str, tuple[str, str]] = {}   # pid -> (node id, node type)
    id_to_node: dict[str, tuple[str, str]] = {}    # internal ID -> (node, type)
    values: dict[tuple[str, str], list[float]] = {}

    def remember(el, nid, ntype, pid):
        if pid:
            pid_to_node[pid] = (nid, ntype)
        iid = _txt(el.find("identifier"), "ID") or _txt(el, "name")
        if iid:
            id_to_node.setdefault(iid, (nid, ntype))

    for r in records:
        root = ET.fromstring(r["xml_content"])
        if root.tag != "AMDoc":
            continue                     # AMBlob = image/binary payloads only
        pid = _txt(root, "pid")
        for child in root:
            tag = child.tag
            name = _txt(child, "name")
            iid = _txt(child.find("identifier"), "ID") or name
            if not iid:
                continue
            if tag in PROCESS_TAGS:
                nid, ntype = f"proc:build/{_slug(iid)}", "BuildProcess"
            elif tag in SAMPLE_TAGS:
                pfx, ntype = SAMPLE_TAGS[tag]
                nid = f"{pfx}{_slug(iid)}"
            elif tag in MATERIAL_TAGS:
                pfx, ntype = MATERIAL_TAGS[tag]
                nid = f"{pfx}{_slug(iid)}"
            elif tag in MEAS_TAGS:
                nid, ntype = f"meas:{_slug(iid)}", "Measurement"
            else:
                continue
            node(nid, name or iid, ntype)
            remember(child, nid, ntype, pid)
            docs.append({"rec": r["id"], "tag": tag, "el": child,
                         "nid": nid, "ntype": ntype})

            # numeric harvest for bin edges
            for q in child.iter("quantity"):
                v = _num(q.findtext("value"))
                if v is None:
                    continue
                parent_name = ""
                for f in child.iter("field"):
                    if q in list(f):
                        parent_name = _clean(f.findtext("name"))
                        break
                if not parent_name:
                    continue
                values.setdefault(
                    (parent_name, _clean(q.findtext("unit"))), []).append(v)
            for tagname, key in [("nominalBuildLaserPower", "laser_power"),
                                 ("nominalScanSpeed", "scan_speed"),
                                 ("beamSpotSize", "beam_spot_size"),
                                 ("substrateTemperature", "substrate_temperature")]:
                for e in child.iter(tagname):
                    v = _num(e.findtext("value"))
                    if v is not None:
                        values.setdefault((key, _clean(e.findtext("unit"))),
                                          []).append(v)
            for e in child.iter("totalNumberLayers"):
                v = _num(e.text)
                if v is not None:
                    values.setdefault(("layer_count", ""), []).append(v)

    print(f"[ambench] {len(docs)} typed documents "
          f"({len(records) - sum(1 for r in records if ET.fromstring(r['xml_content']).tag == 'AMDoc')} "
          f"AMBlob records skipped -- binary/image payloads only)")

    # ---- adaptive quantile edges ---------------------------------------
    edges: dict[tuple[str, str], list[float]] = {}
    for key, vals in sorted(values.items()):
        s = pd.Series(vals, dtype="float64")
        if len(s) < MIN_VALUES_TO_BIN:
            continue
        q = min(MAX_QUANTILES, max(2, len(s) // 4), max(2, s.nunique()))
        e = sorted(set(s.quantile([j / q for j in range(q + 1)]).tolist()))
        if len(e) >= 2:
            edges[key] = e
    print(f"[ambench] binned {len(edges)}/{len(values)} (property, unit) pairs "
          f"(adaptive quantiles, >= {MIN_VALUES_TO_BIN} values)")

    def vbin(prop, unit, val):
        e = edges.get((prop, unit))
        if e is None:
            return None
        for lo, hi in zip(e, e[1:]):
            if lo <= val <= hi:
                break
        else:
            lo, hi = (e[0], e[1]) if val < e[0] else (e[-2], e[-1])
        us = _slug(unit)
        bid = f"bin:{_slug(prop)}_{_fmt(lo)}_{_fmt(hi)}" + (f"_{us}" if us else "")
        return node(bid, f"{_fmt(lo)}-{_fmt(hi)} {unit}".strip(), "Bin")

    def resolve(pid, iid):
        """PID first, internal ID as fallback; None if neither is harvested."""
        if pid and pid in pid_to_node:
            return pid_to_node[pid]
        if iid and iid in id_to_node:
            return id_to_node[iid]
        return (None, None)

    # The material-class taxonomy is a CONTROLLED VOCABULARY, not a per-document
    # assertion: 476 documents each restate "alloy is_subclass_of metal".  Those
    # are emitted ONCE under a vocabulary provenance -- the same treatment
    # harvest_macrostrat.py gives its lith/env/econ taxonomy -- so the graph
    # carries the hierarchy without 1,898 redundant rows.  The per-document
    # `has_material_class` edge is of course still per-document.
    taxonomy: set[tuple[str, str]] = set()

    def material_class(el, subject, stype, prov, year, doi):
        """Expand 'metal; alloy; Ni alloy; IN625' into a real class hierarchy."""
        for mi in el.iter("materialInfo"):
            raw = _clean(mi.findtext("materialClass"))
            if not raw:
                continue
            parts = [p for p in (x.strip() for x in raw.split(";")) if p]
            chain = [c for c in (cnode("materialclass", p) for p in parts) if c]
            if not chain:
                continue
            add(subject, "has_material_class", chain[-1], "has material class",
                stype, "Class", prov, year, doi)
            for spec, gen in zip(chain[::-1], chain[::-1][1:]):
                taxonomy.add((spec, gen))

    # ---------------- pass 2: emit ---------------------------------------
    for d in docs:
        el, nid, ntype, tag = d["el"], d["nid"], d["ntype"], d["tag"]
        prov = f"ambench#cdcs/{d['rec']}"
        year = _year(el.findtext("startDate")) or _year(el.findtext("completeDate"))
        doi = ""
        for p in ("journalPublication", "referencePublication"):
            sub = el.find(p)
            if sub is not None and _clean(sub.findtext("DOI")):
                doi = _clean(sub.findtext("DOI"))
                break

        material_class(el, nid, ntype, prov, year, doi)
        for fld, rel, rtx, ns in [
                ("facility", "performed_at_facility", "performed at facility",
                 "facility"),
                ("location", "located_at", "located at", "location"),
                ("purpose", "has_purpose", "has purpose", "purpose"),
                ("condition", "has_condition", "has condition", "condition"),
                ("AMBenchmarkID", "for_benchmark", "for benchmark", "benchmark"),
                ("supplier", "supplied_by", "supplied by", "supplier"),
                ("atomizationType", "has_atomization_type",
                 "has atomization type", "atomization")]:
            c = cnode(ns, el.findtext(fld))
            if c:
                add(nid, rel, c, rtx, ntype, "Class", prov, year, doi)
        for ch in el.findall("challengeID"):
            c = cnode("challenge", ch.text)
            if c:
                add(nid, "addresses_challenge", c, "addresses challenge",
                    ntype, "Class", prov, year, doi)

        # ---- specimen provenance ----------------------------------------
        if tag in SAMPLE_TAGS:
            for mi in el.iter("materialInfo"):
                tgt, tt = resolve(_clean(mi.findtext("sourceMaterialPID")), "")
                if tgt:
                    add(nid, "made_from_material", tgt, "made from material",
                        ntype, tt, prov, year, doi)
            par = el.find("parent")
            if par is not None:
                tgt, tt = resolve(_clean(par.findtext("parentPID")), "")
                if tgt:
                    add(nid, "part_of", tgt, "part of", ntype, tt,
                        prov, year, doi)

        # ---- build process ----------------------------------------------
        if tag in PROCESS_TAGS:
            c = cnode("processtype",
                      _txt(el.find("buildProcessInfo"), "buildProcessType"))
            if c:
                add(nid, "has_build_process_type", c, "has build process type",
                    ntype, "Class", prov, year, doi)
            for bm in el.iter("buildMachine"):
                mn = _clean(bm.findtext("name"))
                if mn:
                    did = node(f"dev:{_slug(mn)}", mn, "Device")
                    add(nid, "used_build_machine", did, "used build machine",
                        ntype, "Device", prov, year, doi)
            for atm in el.iter("buildAtmosphere"):
                c = cnode("atmosphere", atm.findtext("atmosphereComposition"))
                if c:
                    add(nid, "has_build_atmosphere", c, "has build atmosphere",
                        ntype, "Class", prov, year, doi)
            bps = el.find("buildProcessSubstrate")
            if bps is not None:
                tgt, tt = resolve(_clean(bps.findtext("substratePID")),
                                  _clean(bps.findtext("substrateID")))
                if tgt:
                    add(nid, "uses_substrate", tgt, "uses substrate",
                        ntype, tt, prov, year, doi)
                st = bps.find("substrateTemperature")
                if st is not None:
                    v = _num(st.findtext("value"))
                    if v is not None:
                        b = vbin("substrate_temperature",
                                 _clean(st.findtext("unit")), v)
                        if b:
                            add(nid, "has_substrate_temperature_bin", b,
                                "has substrate temperature bin",
                                ntype, "Bin", prov, year, doi)
            for out in el.findall("buildProcessOutput"):
                tgt, tt = resolve(_clean(out.findtext("productPID")),
                                  _clean(out.findtext("productID")))
                if tgt:
                    add(nid, "produces", tgt, "produces", ntype, tt,
                        prov, year, doi)

            for cp in el.iter("componentProcess"):
                cn = _clean(cp.findtext("name"))
                if not cn:
                    continue
                cid = node(f"proc:component/{_slug(cn)}", cn, "ComponentProcess")
                add(nid, "has_component_process", cid, "has component process",
                    ntype, "ComponentProcess", prov, year, doi)
                for out in cp.findall("componentProcessOutput"):
                    tgt, tt = resolve(_clean(out.findtext("productPID")),
                                      _clean(out.findtext("productID")))
                    if tgt and tgt != cid:
                        add(cid, "produces", tgt, "produces",
                            "ComponentProcess", tt, prov, year, doi)
                    for ism in out.findall("in-situMeasurement"):
                        tgt2, tt2 = resolve(
                            _clean(ism.findtext("measurementPID")),
                            _txt(ism.find("measurementIdentifier"), "ID"))
                        if tgt2:
                            add(cid, "monitored_by_measurement", tgt2,
                                "monitored by measurement",
                                "ComponentProcess", tt2, prov, year, doi)
                for las in cp.iter("laser"):
                    for tagname, key, rel, rtx in [
                            ("nominalBuildLaserPower", "laser_power",
                             "has_laser_power_bin", "has laser power bin"),
                            ("nominalScanSpeed", "scan_speed",
                             "has_scan_speed_bin", "has scan speed bin"),
                            ("beamSpotSize", "beam_spot_size",
                             "has_beam_spot_size_bin",
                             "has beam spot size bin")]:
                        e = las.find(tagname)
                        if e is None:
                            continue
                        v = _num(e.findtext("value"))
                        if v is None:
                            continue
                        b = vbin(key, _clean(e.findtext("unit")), v)
                        if b:
                            add(cid, rel, b, rtx, "ComponentProcess", "Bin",
                                prov, year, doi)
                    c = cnode("laserparamtype", las.findtext("laserParameterType"))
                    if c:
                        add(cid, "has_laser_parameter_type", c,
                            "has laser parameter type",
                            "ComponentProcess", "Class", prov, year, doi)
                    c = cnode("powerprofile", las.findtext("powerProfile"))
                    if c:
                        add(cid, "has_power_profile", c, "has power profile",
                            "ComponentProcess", "Class", prov, year, doi)
                for sl in cp.iter("solidLayers"):
                    v = _num(sl.findtext("totalNumberLayers"))
                    if v is not None:
                        b = vbin("layer_count", "", v)
                        if b:
                            add(cid, "has_layer_count_bin", b,
                                "has layer count bin",
                                "ComponentProcess", "Bin", prov, year, doi)

        # ---- measurements -----------------------------------------------
        if tag in MEAS_TAGS:
            c = cnode("technique", MEAS_TAGS[tag])
            if c:
                add(nid, "used_technique", c, "used technique",
                    ntype, "Class", prov, year, doi)
            mi = el.find("measurementInfo")
            if mi is not None:
                c = cnode("meastype", mi.findtext("measurementType"))
                if c:
                    add(nid, "has_measurement_type", c, "has measurement type",
                        ntype, "Class", prov, year, doi)
                for fld, rel, rtx, ns in [
                        ("measuredQuantity", "measures_quantity",
                         "measures quantity", "quantity"),
                        ("modelingApproach", "uses_modeling_approach",
                         "uses modeling approach", "modeling")]:
                    for part in _clean(mi.findtext(fld)).split(";"):
                        c = cnode(ns, part)
                        if c:
                            add(nid, rel, c, rtx, ntype, "Class",
                                prov, year, doi)
            if _clean(el.findtext("isCalibrationMeasurement")).upper() == "Y":
                add(nid, "has_flag", cnode("flag", "calibration measurement"),
                    "has flag", ntype, "Class", prov, year, doi)
            sp = el.find("specimen")
            if sp is not None:
                tgt, tt = resolve(_clean(sp.findtext("specimenPID")),
                                  _clean(sp.findtext("specimenID")))
                if tgt:
                    add(nid, "performed_on_specimen", tgt,
                        "performed on specimen", ntype, tt, prov, year, doi)
                c = cnode("condition", sp.findtext("condition"))
                if c:
                    add(nid, "has_specimen_condition", c,
                        "has specimen condition", ntype, "Class",
                        prov, year, doi)
            for rm in el.findall("relatedMeasurement"):
                tgt, tt = resolve(_clean(rm.findtext("measurementPID")),
                                  _txt(rm.find("measurementIdentifier"), "ID"))
                if tgt and tgt != nid:
                    add(nid, "related_to_measurement", tgt,
                        "related to measurement", ntype, tt, prov, year, doi)
            for inst in el.iter("instrument"):
                inm = _clean(inst.findtext("name"))
                if inm:
                    did = node(f"dev:{_slug(inm)}", inm, "Device")
                    add(nid, "used_instrument", did, "used instrument",
                        ntype, "Device", prov, year, doi)

            # instrument settings -> reified conditions
            for ec in el.iter("experimentConfiguration"):
                for f in ec.iter("field"):
                    fn = _clean(f.findtext("name"))
                    q = f.find("quantity")
                    if not fn or q is None:
                        continue
                    v = _num(q.findtext("value"))
                    if v is None:
                        continue
                    unit = _clean(q.findtext("unit"))
                    cid = node(f"cond:{_slug(nid.split(':', 1)[1])}_{_slug(fn)}",
                               f"{fn} of {ent_text[nid]}", "MeasurementCondition")
                    add(nid, "has_condition", cid, "has condition",
                        ntype, "MeasurementCondition", prov, year, doi)
                    pc = cnode("configparam", fn)
                    if pc:
                        add(cid, "condition_property", pc, "condition property",
                            "MeasurementCondition", "Class", prov, year, doi)
                    b = vbin(fn, unit, v)
                    if b:
                        add(cid, "has_value_bin", b, "has value bin",
                            "MeasurementCondition", "Bin", prov, year, doi)

            # elemental composition -> reified constituents
            for obj in el.iter("object"):
                enm = frac = funit = None
                for f in obj.findall("field"):
                    fn = _clean(f.findtext("name"))
                    if fn == "Element":
                        enm = _clean(f.findtext("value"))
                    elif fn == "Fraction":
                        q = f.find("quantity")
                        if q is not None:
                            frac = _num(q.findtext("value"))
                            funit = _clean(q.findtext("unit"))
                if not enm or frac is None:
                    continue
                eid = node(f"elem:{_slug(enm)}", enm, "Element")
                cmid = node(f"{nid}_{_slug(enm)}",
                            f"{enm} content of {ent_text[nid]}", "Measurement")
                add(nid, "has_constituent_measurement", cmid,
                    "has constituent measurement", ntype, "Measurement",
                    prov, year, doi)
                add(cmid, "measures_element", eid, "measures element",
                    "Measurement", "Element", prov, year, doi)
                b = vbin("Fraction", funit or "", frac)
                if b:
                    add(cmid, "has_mass_fraction_bin", b,
                        "has mass fraction bin", "Measurement", "Bin",
                        prov, year, doi)

    # ---- drop per-specimen storage-slot "locations" ---------------------
    # AM Bench's <location> field is overloaded: most values are real shared
    # facilities ("NIST Boulder", "ORNL", "CHESS") but ~95 of them are
    # single-use storage-slot codes ("NIST Boulder, 02/2809" ... "02/2902") and
    # even dispositions ("Shipped to Newell at NIST Boulder on 6/2/2021").  A
    # location referenced by exactly one entity is a degree-1 Class node: it
    # connects nothing, generalises to nothing, and would have made up ~31% of
    # this KG's class vocabulary.  Values occurring exactly once are therefore
    # dropped.  The rule is frequency-based on purpose -- pattern-matching the
    # slot codes would mean guessing at the source's conventions.
    loc_counts: dict[str, int] = {}
    for r in rows:
        if r[1] == "located_at":
            loc_counts[r[2]] = loc_counts.get(r[2], 0) + 1
    singletons = {k for k, n in loc_counts.items() if n == 1}
    before = len(rows)
    rows = [r for r in rows
            if not (r[1] == "located_at" and r[2] in singletons)]
    print(f"[ambench] located_at: dropped {before - len(rows)} edges to "
          f"{len(singletons)} single-use storage-slot codes; kept "
          f"{len(loc_counts) - len(singletons)} shared locations")

    # ---- controlled-vocabulary taxonomy, emitted once -------------------
    for spec, gen in sorted(taxonomy):
        add(spec, "is_subclass_of", gen, "is subclass of", "Class", "Class",
            "ambench#vocab/materialclass")
    print(f"[ambench] material-class taxonomy: {len(taxonomy)} deduped "
          f"is_subclass_of edges")

    # ---- id injectivity assertion --------------------------------------
    collisions = {k: sorted(v) for k, v in id_sources.items() if len(v) > 1}
    print(f"[ambench] id map: {len(id_sources):,} ids; "
          f"{len(collisions)} received >1 distinct source string")
    for k, v in sorted(collisions.items())[:10]:
        print(f"    {k}  <-  {v[:4]}")
    hard = {k: v for k, v in collisions.items()
            if k.split(":", 1)[0] in {"proc", "samp", "mat", "meas", "cond",
                                      "dev", "elem"}}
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

    print(f"[ambench] {len(triples):,} triples | {len(ents):,} entities | "
          f"{len(rels)} relations")
    print("  triples by relation:")
    for r, n in triples.relation_id.value_counts().items():
        print(f"    {r:32s} {n:,}")
    print("  entities by type:")
    for t, n in ents["type"].value_counts().items():
        print(f"    {t:22s} {n:,}")
    print(f"  year on {int(triples['year'].notna().sum()):,} triples, "
          f"doi on {int((triples['doi'].str.len() > 0).sum()):,} triples")
    return triples


if __name__ == "__main__":
    harvest_ambench()
