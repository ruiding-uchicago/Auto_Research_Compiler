"""Phase 0 harvest — NIST/TRC ThermoML experimental thermophysical data (id="thermoml").

Source
------
The NIST/TRC **ThermoML Data Archive**, the IUPAC-standard XML/JSON archive of
experimental thermophysical and thermochemical property data extracted from five
thermodynamics journals (J. Chem. Eng. Data; J. Chem. Thermodyn.; Fluid Phase
Equilib.; Thermochim. Acta; Int. J. Thermophys.).

    landing : https://data.nist.gov/od/id/mds2-2422
    doi     : 10.18434/mds2-2422
    download: https://data.nist.gov/od/ds/mds2-2422/ThermoML.v2020-09-30.tgz  (189 MB)

    curl -L -o data/raw/thermoml/ThermoML.v2020-09-30.tgz \
      https://data.nist.gov/od/ds/mds2-2422/ThermoML.v2020-09-30.tgz
    tar xzf data/raw/thermoml/ThermoML.v2020-09-30.tgz -C data/raw/thermoml/

Expands to 11,923 JSON files laid out as `<doi-prefix>/<doi-suffix>.json`
(10.1007/, 10.1016/, 10.1021/) — the *path is the source-article DOI*.

*** COVERAGE ENDS AT CALENDAR YEAR 2019. *** The archive was frozen 2020-09-30
and NIST's own description states data run "from initial cooperation (around
2003) through the 2019 calendar year". Nothing newer exists in this KG.

License (READ from https://www.nist.gov/open/license, not assumed)
------------------------------------------------------------------
NIST Open License. "works of NIST employees are not subject to copyright
protection in the United States". NIST grants users

    "the non-exclusive irrevocable and unconditional right to print, publish,
     prepare derivative works and distribute the NIST data, in any medium...
     on a royalty-free basis throughout the world."

and "You may improve, modify, and create derivative works of the data or any
portion of the data, and you may copy and distribute such modifications or
works." Attribution is required: users must "explicitly acknowledge the National
Institute of Standards and Technology as the source of the data" and note
changes. Redistribution of this derived KG is therefore permitted.

Source JSON model (as actually observed, not as documented)
-----------------------------------------------------------
Top level: Version · Citation · Compound · PureOrMixtureData [· ReactionData].
Every node also carries a `tml_elements` list naming its populated children; it
is metadata, never data, and is ignored throughout.

  Compound[]            sStandardInChIKey / sStandardInChI / sFormulaMolec /
                        sCommonName (str OR list) / RegNum.nOrgNum
                        `nOrgNum` is a *file-local* integer handle — it is NOT a
                        global compound id (see ID INJECTIVITY below).
  PureOrMixtureData[]   one experimental block:
      Component[]       {RegNum:{nOrgNum}}  -> which compounds the system holds
      PhaseID[].ePhase  "Liquid" / "Crystal" / "Gas" / ...
      Property[]        nPropNumber +
                        Property-MethodID.PropertyGroup.<Group>.{ePropName,
                        sMethodName}
      Constraint[]      FIXED conditions  (ConstraintType + nConstraintValue)
      Variable[]        VARYING conditions (nVarNumber + VariableType)
      NumValues[]       the data rows: VariableValue[]{nVarNumber,nVarValue}
                        + PropertyValue[]{nPropNumber,nPropValue}

A row's full condition is therefore Constraints (fixed) MERGED WITH that row's
VariableValues (varying). Temperature and pressure each arrive by either route.

KG model — MEASUREMENT EVENTS ARE REIFIED  (the harvest conventions sec 4)
---------------------------------------------------------------
Every ThermoML property is a function of temperature, pressure, phase and
measurement method, so conditions must never be baked into relation ids
(`has_density_at_298K` would mint a relation per temperature). The condition is
a property OF THE EVENT:

    cmp:rtzyczcegqawks  --has_measurement-->    meas:<doi>_<blk>_<prop>_<tbin>
    meas:...            --measures_property-->  class:mass_density
    meas:...            --at_temperature_bin--> bin:temperature_273p15_298p15_k
    meas:...            --at_pressure_bin-->    bin:pressure_100_1000_kpa
    meas:...            --has_value_bin-->      bin:mass_density_q3_kg_m3
    meas:...            --in_phase-->           class:liquid
    meas:...            --used_method-->        class:vibtub
    meas:...            --of_system-->          class:binary_mixture
    meas:...            --involves_compound-->  cmp:...   (every component)

plus unconditional compound facts:

    cmp:x --contains_element--> elem:c
    cmp:x --has_inchikey-->     class:<inchikey>
    cmp:x --has_formula-->      class:<molecular formula>

AGGREGATION — one event per (file, block, property, temperature bin)
--------------------------------------------------------------------
`NumValues` is a whole isotherm/isobar/composition sweep: 2.58 M raw data rows
across the archive. Emitting one triple per row would be fabricated redundancy
(the harvest conventions sec 6) — hundreds of near-identical rows differing only in the 4th
decimal of a mole fraction. Instead each (file, PureOrMixtureData block,
property, temperature bin) becomes ONE event carrying the MEDIAN value and the
MEDIAN pressure over the rows in that bin. That is an 11.9x compression
(2.58 M rows -> 217 k events) and it preserves the physically meaningful signal:
the temperature dependence survives as the sequence of per-band values.

Deliberate consequence, stated plainly: within one event, COMPOSITION is
averaged over. A block that sweeps mole fraction at fixed T collapses to a
single event whose value is the median across the composition range. The
component identities are kept (`involves_compound`) but the mixing ratio is not.
Composition-resolved modelling is out of scope for this KG.

Binning — MIXED scheme, stated explicitly per the harvest conventions sec 3
-----------------------------------------------------------------
* temperature — PHYSICAL, process-meaningful brackets (K):
      <100 cryogenic · 100-200 · 200-250 · 250-273.15 · 273.15-298.15 ·
      298.15-323.15 · 323.15-373.15 · 373.15-473.15 · 473.15-673.15 ·
      673.15-1000 · >1000
* pressure — PHYSICAL decades of kPa (1e-3 ... 1e5); ambient 101 kPa lands in
      the 100-1000 kPa band.
* property VALUES — QUANTILE (quintile) bins computed per property over this
      KG's own distribution. ThermoML carries ~90 distinct properties in
      mutually incomparable units (kg/m3, Pa*s, kJ/mol, S/m, dimensionless
      mole fractions...). Hand-designing a physical decade scale for each would
      be 90 opportunities to invent a wrong one; quintiles over the actual
      distribution are defensible, uniform and reproducible. the harvest conventions sec 3
      explicitly permits quantile bins. Properties with fewer than 25 events, or
      fewer than 3 distinct quintile edges, fall back to log-decade bins.

year : from Citation.yrPubYr — a real recorded publication year, never invented.
doi  : from Citation.sDOI when present, else the archive path (which IS the
       source-article DOI). Never fabricated.

ID INJECTIVITY (asserted, not assumed)
--------------------------------------
The first harvest wave silently merged 239 species by formatting int64 ids
through `%g`. ThermoML is the same trap wearing a different hat: `nOrgNum` is a
*file-local* handle, so compound 1 in one paper is a different substance from
compound 1 in the next. Compounds are therefore keyed by **Standard InChIKey**
(observed present on 2039/2041 sampled compounds), and the script asserts
key->id injectivity explicitly before writing. Compounds genuinely lacking an
InChIKey get an explicit `noik_` id derived from formula+name and are counted,
never silently folded together.

Result (2026-07-18 run)
-----------------------
11,923 files parsed, 0 unparseable · 2.58 M raw data rows -> 217,572 events
(11.9x) · 8,526 distinct compounds · full archive would yield 1,980,637 triples,
which exceeds the cap, so 95.4% of DOIs are kept by uniform fractional stride:

    1,884,953 triples · 230,483 entities · 12 relation types
    year populated 97.6% (2003-2019) · doi populated 97.6%
    validate_kg.py thermoml --strict-registry -> PASS, 0 warnings

Run:
    python -m data_pipeline.harvest_thermoml
"""
from __future__ import annotations

import json
import math
import os
import re
from collections import defaultdict

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "thermoml")
PROC = os.path.join(DATA_ROOT, "processed", "thermoml")

SOURCE_DOMAIN = "thermoml"
TRIPLE_CAP = 1_900_000          # stay under the ~2M per-KG cap (the harvest conventions sec 6)
MIN_EVENTS_FOR_QUANTILES = 25   # below this a property uses log-decade bins

# ---- bin edges -------------------------------------------------------------
_T_EDGES = [0, 100, 200, 250, 273.15, 298.15, 323.15, 373.15, 473.15, 673.15,
            1000, math.inf]
_P_EDGES = [0, 1e-3, 1e-2, 1e-1, 1, 10, 100, 1000, 1e4, 1e5, math.inf]

_SLUG_RE = re.compile(r"[^a-z0-9]+")
_ELEM_RE = re.compile(r"([A-Z][a-z]?)(\d*)")
_UNIT_RE = re.compile(r"^[A-Za-z0-9µ*/^.\-()]+$")


def _slug(t, maxlen: int = 80) -> str:
    return _SLUG_RE.sub("_", str(t).strip().lower()).strip("_")[:maxlen]


def _num_slug(x: float) -> str:
    if x == math.inf:
        return "inf"
    if float(x).is_integer():
        return str(int(x))
    return f"{x:g}".replace(".", "p").replace("-", "neg").replace("+", "")


def _num_txt(x: float) -> str:
    if x == math.inf:
        return "inf"
    return str(int(x)) if float(x).is_integer() else f"{x:g}"


def _L(x):
    """ThermoML emits a bare dict where a single-element list is expected."""
    if isinstance(x, dict):
        return [x]
    if isinstance(x, list):
        return x
    return []


def _first_str(d):
    """First non-`tml_elements` string value of a *Type node (e.g. 'Temperature, K')."""
    if not isinstance(d, dict):
        return None
    for k, v in d.items():
        if k == "tml_elements":
            continue
        if isinstance(v, str):
            return v
        if isinstance(v, list) and v and isinstance(v[0], str):
            return v[0]
    return None


def _as_float(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _split_unit(prop_name: str):
    """'Mass density, kg/m3' -> ('Mass density', 'kg/m3'); 'Mole fraction' -> (name, '')."""
    name = str(prop_name).strip()
    if ", " in name:
        head, tail = name.rsplit(", ", 1)
        if len(tail) <= 15 and _UNIT_RE.match(tail):
            return head.strip(), tail.strip()
    return name, ""


def _bin_fixed(prop: str, v, edges, unit_slug: str, unit_txt: str):
    """Bin onto a fixed physical edge list."""
    if v is None or not math.isfinite(v):
        return None
    for lo, hi in zip(edges[:-1], edges[1:]):
        if lo <= v < hi:
            bid = f"bin:{prop}_{_num_slug(lo)}_{_num_slug(hi)}"
            if unit_slug:
                bid += f"_{unit_slug}"
            txt = f"{_num_txt(lo)}-{_num_txt(hi)}"
            if unit_txt:
                txt += f" {unit_txt}"
            return bid, txt
    return None


def _decade_edges(vals):
    """Log-decade edges spanning the observed magnitudes (fallback binner)."""
    a = np.abs(np.asarray([v for v in vals if v not in (None, 0)], float))
    a = a[np.isfinite(a) & (a > 0)]
    if a.size == 0:
        return None
    lo = math.floor(math.log10(a.min()))
    hi = math.ceil(math.log10(a.max()))
    hi = max(hi, lo + 1)
    return [-math.inf] + [10.0 ** e for e in range(lo, hi + 1)] + [math.inf]


def _elements(formula: str):
    """'CH2Cl2' -> ['C','H','Cl'].  Ignores charges/parenthesised groups' digits."""
    f = str(formula or "")
    if not f:
        return []
    out, seen = [], set()
    for sym, _n in _ELEM_RE.findall(f):
        if sym and sym not in seen:
            seen.add(sym)
            out.append(sym)
    return out


# ---------------------------------------------------------------------------
# Parsing one file into measurement events
# ---------------------------------------------------------------------------
def _parse_file(path: str, doi_path: str):
    """Return (compounds, events) for one ThermoML JSON, or (None, None) on failure.

    compounds : {nOrgNum: dict(inchikey, inchi, formula, name)}
    events    : list of dict (one per file/block/property/temperature-bin)
    """
    with open(path, "r", errors="replace") as fh:
        doc = json.load(fh)
    if not isinstance(doc, dict):
        return None, None

    cit = doc.get("Citation") or {}
    year = None
    yr = _as_float(cit.get("yrPubYr"))
    if yr and 1800 < yr < 2100:
        year = int(yr)
    doi = str(cit.get("sDOI") or "").strip() or doi_path

    # ---- compounds ---------------------------------------------------------
    compounds = {}
    for c in _L(doc.get("Compound")):
        if not isinstance(c, dict):
            continue
        org = (c.get("RegNum") or {}).get("nOrgNum")
        if org is None:
            continue
        name = c.get("sCommonName")
        if isinstance(name, list):
            name = name[0] if name else ""
        compounds[org] = dict(
            inchikey=str(c.get("sStandardInChIKey") or "").strip(),
            inchi=str(c.get("sStandardInChI") or "").strip(),
            formula=str(c.get("sFormulaMolec") or "").strip(),
            name=str(name or "").strip(),
        )

    # ---- experimental blocks ----------------------------------------------
    events = []
    for blk in _L(doc.get("PureOrMixtureData")):
        if not isinstance(blk, dict):
            continue
        blk_no = blk.get("nPureOrMixtureDataNumber")

        comps = []
        for cm in _L(blk.get("Component")):
            org = (cm.get("RegNum") or {}).get("nOrgNum")
            if org is not None and org in compounds:
                comps.append(org)
        if not comps:
            continue
        comps = sorted(set(comps))

        phases = [p.get("ePhase") for p in _L(blk.get("PhaseID"))
                  if isinstance(p, dict) and p.get("ePhase")]
        phase = phases[0] if phases else ""

        # property table: nPropNumber -> (name, unit, method)
        props = {}
        for pr in _L(blk.get("Property")):
            if not isinstance(pr, dict):
                continue
            pg = (pr.get("Property-MethodID") or {}).get("PropertyGroup") or {}
            pname = method = ""
            for gname, body in pg.items():
                if gname == "tml_elements" or not isinstance(body, dict):
                    continue
                pname = str(body.get("ePropName") or "")
                method = str(body.get("sMethodName") or "")
                break
            if not pname:
                continue
            nm, unit = _split_unit(pname)
            props[pr.get("nPropNumber")] = (nm, unit, method)
        if not props:
            continue

        # variable table: nVarNumber -> type string
        varmap = {}
        for v in _L(blk.get("Variable")):
            if not isinstance(v, dict):
                continue
            vt = _first_str((v.get("VariableID") or {}).get("VariableType"))
            if vt:
                varmap[v.get("nVarNumber")] = vt

        # fixed conditions
        fixed_t = fixed_p = None
        for cn in _L(blk.get("Constraint")):
            if not isinstance(cn, dict):
                continue
            ct = _first_str((cn.get("ConstraintID") or {}).get("ConstraintType"))
            val = _as_float(cn.get("nConstraintValue"))
            if not ct or val is None:
                continue
            if ct.startswith("Temperature"):
                fixed_t = val
            elif ct.startswith("Pressure"):
                fixed_p = val

        # ---- rows -> per-(property, tbin) accumulators ---------------------
        acc = defaultdict(lambda: dict(vals=[], press=[], n=0))
        for nv in _L(blk.get("NumValues")):
            if not isinstance(nv, dict):
                continue
            vv = {}
            for x in _L(nv.get("VariableValue")):
                if isinstance(x, dict):
                    vv[x.get("nVarNumber")] = _as_float(x.get("nVarValue"))
            temp, pres = fixed_t, fixed_p
            for n, vtype in varmap.items():
                got = vv.get(n)
                if got is None:
                    continue
                if vtype.startswith("Temperature"):
                    temp = got
                elif vtype.startswith("Pressure"):
                    pres = got

            tkey = "na"
            if temp is not None:
                for lo, hi in zip(_T_EDGES[:-1], _T_EDGES[1:]):
                    if lo <= temp < hi:
                        tkey = f"{_num_slug(lo)}_{_num_slug(hi)}"
                        break

            for pv in _L(nv.get("PropertyValue")):
                if not isinstance(pv, dict):
                    continue
                pn = pv.get("nPropNumber")
                val = _as_float(pv.get("nPropValue"))
                if pn not in props or val is None:
                    continue
                a = acc[(pn, tkey, temp is not None)]
                a["vals"].append(val)
                a["n"] += 1
                if pres is not None:
                    a["press"].append(pres)

        for (pn, tkey, has_t), a in acc.items():
            if not a["vals"]:
                continue
            nm, unit, method = props[pn]
            events.append(dict(
                doi_path=doi_path, doi=doi, year=year,
                blk=blk_no, propno=pn, prop=nm, unit=unit, method=method,
                phase=phase, comps=comps, tkey=tkey, has_t=has_t,
                value=float(np.median(a["vals"])),
                pressure=(float(np.median(a["press"])) if a["press"] else None),
                nrows=a["n"],
            ))
    return compounds, events


# ---------------------------------------------------------------------------
def harvest_thermoml() -> None:
    os.makedirs(PROC, exist_ok=True)
    files = sorted(
        os.path.join(dp, fn)
        for dp, _dn, fns in os.walk(RAW)
        for fn in fns if fn.endswith(".json")
    )
    if not files:
        raise FileNotFoundError(
            f"No ThermoML JSON under {RAW}. Download+extract once with:\n"
            "  curl -L -o data/raw/thermoml/ThermoML.v2020-09-30.tgz "
            "https://data.nist.gov/od/ds/mds2-2422/ThermoML.v2020-09-30.tgz\n"
            "  tar xzf data/raw/thermoml/ThermoML.v2020-09-30.tgz -C data/raw/thermoml/")

    # ---- pass 1: parse everything -----------------------------------------
    # compound identity is GLOBAL (InChIKey); nOrgNum is only a file-local handle
    cmp_info: dict[str, dict] = {}          # inchikey-or-noik key -> descriptor
    file_org2key: dict[str, dict] = {}      # doi_path -> {nOrgNum: global key}
    all_events: list[dict] = []
    n_bad = n_noik = 0

    for path in files:
        doi_path = os.path.relpath(path, RAW)[:-len(".json")]
        try:
            compounds, events = _parse_file(path, doi_path)
        except Exception:
            n_bad += 1
            continue
        if compounds is None:
            n_bad += 1
            continue

        org2key = {}
        for org, info in compounds.items():
            ik = info["inchikey"]
            if ik:
                key = ik.upper()
            else:
                # never silently fold unidentified compounds together
                n_noik += 1
                key = "NOIK:" + (_slug(info["formula"]) or "x") + ":" + (_slug(info["name"]) or "x")
            org2key[org] = key
            prev = cmp_info.get(key)
            if prev is None or (not prev.get("formula") and info.get("formula")):
                cmp_info[key] = info
        file_org2key[doi_path] = org2key
        all_events.extend(events)

    print(f"[thermoml] files={len(files)} unparseable={n_bad} "
          f"events={len(all_events):,} compounds={len(cmp_info):,} "
          f"(no-InChIKey occurrences={n_noik})")

    # ---- ID INJECTIVITY: global key -> entity id must be a bijection -------
    key2id = {}
    for key in cmp_info:
        if key.startswith("NOIK:"):
            eid = "cmp:noik_" + _slug(key[len("NOIK:"):], maxlen=70)
        else:
            eid = "cmp:" + key.lower()
        key2id[key] = eid
    assert len(set(key2id.values())) == len(set(key2id)), (
        "compound id collision: %d distinct source keys collapsed onto %d ids"
        % (len(set(key2id)), len(set(key2id.values()))))
    print(f"  id injectivity OK: {len(key2id):,} compound keys -> "
          f"{len(set(key2id.values())):,} distinct ids")

    # ---- value bins: quintiles per property over THIS KG's distribution ----
    # Computed ONCE over the FULL event set and held fixed across the
    # subsampling pass below, so the bin edges are a property of the archive
    # rather than of whichever subset survived the cap.
    by_prop = defaultdict(list)
    for e in all_events:
        by_prop[(e["prop"], e["unit"])].append(e["value"])
    prop_edges, prop_mode = {}, {}
    for pk, vals in by_prop.items():
        if len(vals) >= MIN_EVENTS_FOR_QUANTILES:
            q = np.quantile(np.asarray(vals, float), [0.2, 0.4, 0.6, 0.8])
            edges = [-math.inf] + sorted(set(round(float(x), 12) for x in q)) + [math.inf]
            if len(edges) >= 4:                     # need >=3 usable bins
                prop_edges[pk], prop_mode[pk] = edges, "quintile"
                continue
        edges = _decade_edges(vals)
        if edges:
            prop_edges[pk], prop_mode[pk] = edges, "decade"
    print(f"  value bins: {sum(1 for m in prop_mode.values() if m=='quintile')} properties "
          f"on quintiles, {sum(1 for m in prop_mode.values() if m=='decade')} on log-decades")

    # ---- emit --------------------------------------------------------------
    def build(events):
        return _emit_all(events, cmp_info, file_org2key, key2id,
                         prop_edges, prop_mode)

    df, ent, rels, n_events = build(all_events)
    print(f"  full archive yields {len(df):,} triples from {n_events:,} events")

    # ---- deterministic subsample to respect the ~2M triple cap -------------
    # The yield above is EXACT (post-deduplication), so the keep-fraction can be
    # computed directly instead of guessed from a per-event triple estimate.
    # DOIs are then thinned by a UNIFORM FRACTIONAL STRIDE over the sorted DOI
    # list -- index int(j*step) for j = 0..n_keep-1. Deterministic, reproducible,
    # spread evenly across the whole archive; NOT a head slice and not an
    # unseeded random sample. Bin edges stay fixed at their full-archive values.
    if len(df) > TRIPLE_CAP:
        dois = sorted({e["doi_path"] for e in all_events})
        full = len(df)
        frac = TRIPLE_CAP / full
        # The triples/DOI yield is not perfectly uniform, so one proportional
        # shot can land just over. Shrink by 0.5% and re-measure until it fits
        # (converges in 1-2 rounds); every round is still a uniform stride.
        for _ in range(8):
            n_keep = max(1, int(len(dois) * frac))
            step = len(dois) / n_keep
            keep = {dois[int(j * step)] for j in range(n_keep)}
            df, ent, rels, n_events = build(
                [e for e in all_events if e["doi_path"] in keep])
            if len(df) <= TRIPLE_CAP:
                break
            frac *= 0.995
        print(f"  > cap {TRIPLE_CAP:,} (full={full:,}): uniform fractional stride "
              f"step={step:.4f} over {len(dois):,} sorted DOIs -> {len(keep):,} "
              f"kept ({100*len(keep)/len(dois):.1f}%), {n_events:,} events, "
              f"{len(df):,} triples")
    else:
        print(f"  <= cap {TRIPLE_CAP:,}: no subsampling applied")

    assert len(df) > 0, "no triples built"
    df.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    pd.DataFrame([(k, v[0], v[1]) for k, v in ent.items()],
                 columns=["id", "text", "type"]).sort_values("id").to_csv(
        os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    pd.DataFrame(sorted(rels.items()),
                 columns=["relation_id", "relation_text"]).to_csv(
        os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"  events emitted={n_events:,}")
    print(f"  triples={len(df):,} entities={len(ent):,} relations={len(rels)}")
    print(df["relation_id"].value_counts().to_string())


def _emit_all(all_events, cmp_info, file_org2key, key2id, prop_edges, prop_mode):
    """Emit the full triple set for `all_events`. Returns (df, ent, rels, n_events)."""
    rows: list[dict] = []
    ent: dict[str, tuple[str, str]] = {}
    rels: dict[str, str] = {}

    def add_ent(eid, text, etype):
        ent.setdefault(eid, (text, etype))

    def emit(h_id, h_txt, h_ty, rid, rtxt, t_id, t_txt, t_ty, prov, year, doi):
        add_ent(h_id, h_txt, h_ty)
        add_ent(t_id, t_txt, t_ty)
        rels.setdefault(rid, rtxt)
        rows.append(dict(
            head_id=h_id, relation_id=rid, tail_id=t_id,
            head_text=h_txt, relation_text=rtxt, tail_text=t_txt,
            head_type=h_ty, tail_type=t_ty,
            source_domain=SOURCE_DOMAIN, provenance=prov, year=year, doi=doi))

    def cmp_text(key):
        info = cmp_info[key]
        return info["name"] or info["formula"] or key

    # -- unconditional compound facts (only for compounds actually referenced)
    used_keys = set()
    for e in all_events:
        for org in e["comps"]:
            k = file_org2key[e["doi_path"]].get(org)
            if k:
                used_keys.add(k)

    for key in sorted(used_keys):
        info = cmp_info[key]
        cid, ctxt = key2id[key], cmp_text(key)
        prov = f"thermoml#compound/{key}"
        for sym in _elements(info["formula"]):
            emit(cid, ctxt, "Compound", "contains_element", "contains element",
                 f"elem:{sym.lower()}", sym, "Element", prov, None, "")
        if info["formula"]:
            emit(cid, ctxt, "Compound", "has_formula", "has formula",
                 f"class:formula_{_slug(info['formula'])}", info["formula"],
                 "Class", prov, None, "")
        if not key.startswith("NOIK:"):
            emit(cid, ctxt, "Compound", "has_inchikey", "has inchikey",
                 f"class:inchikey_{key.lower()}", key, "Class", prov, None, "")

    _SYS = {1: ("pure", "pure compound"), 2: ("binary_mixture", "binary mixture"),
            3: ("ternary_mixture", "ternary mixture"),
            4: ("quaternary_mixture", "quaternary mixture")}

    # injectivity guard: both sides tracked separately, because a dict keyed by
    # ev_id would hide a collision behind last-write-wins
    ev_ids: set[str] = set()
    ev_keys: set[tuple] = set()
    n_events = 0
    for e in all_events:
        keys = [file_org2key[e["doi_path"]].get(o) for o in e["comps"]]
        keys = [k for k in keys if k]
        if not keys:
            continue
        pk = (e["prop"], e["unit"])
        edges = prop_edges.get(pk)
        if not edges:
            continue

        prop_slug = _slug(e["prop"])
        unit_slug = _slug(e["unit"])
        # Event id must carry the FULL aggregation key (doi, block, property
        # NUMBER, temperature bin). Keying on the property NAME instead of its
        # nPropNumber silently merged 3,664 distinct events in an earlier run:
        # one block routinely reports the same property name twice (e.g. "Mole
        # fraction" for component 1 and component 2 -> prop1 and prop2), which
        # are physically different measurements. The DOI slug is likewise left
        # untruncated -- a 60-char cap collides on long DOIs.
        ev_key = (e["doi_path"], e["blk"], e["propno"], e["tkey"])
        ev_id = (f"meas:{_slug(e['doi_path'], maxlen=120)}_{e['blk']}"
                 f"_p{e['propno']}_{prop_slug}_{e['tkey']}")
        ev_ids.add(ev_id)
        ev_keys.add(ev_key)
        unit_txt = f" {e['unit']}" if e["unit"] else ""
        ev_txt = (f"{e['prop']}{unit_txt} of "
                  f"{' + '.join(cmp_text(k) for k in keys)}"
                  f" ({e['nrows']} pts)")
        prov = f"thermoml#{e['doi_path']}/pmd{e['blk']}/prop{e['propno']}/{e['tkey']}"
        year, doi = e["year"], e["doi"]
        n_events += 1

        # value bin (quintile or decade, per property)
        vb = None
        for lo, hi in zip(edges[:-1], edges[1:]):
            if lo <= e["value"] < hi:
                mode = prop_mode[pk]
                bid = f"bin:{prop_slug}_{_num_slug(lo)}_{_num_slug(hi)}"
                if unit_slug:
                    bid += f"_{unit_slug}"
                vb = (bid, f"{_num_txt(lo)}-{_num_txt(hi)}{unit_txt} ({mode})")
                break
        if vb is None:
            continue

        # primary anchor: first component (sorted) carries has_measurement;
        # every component is linked via involves_compound
        anchor = keys[0]
        emit(key2id[anchor], cmp_text(anchor), "Compound",
             "has_measurement", "has measurement",
             ev_id, ev_txt, "Measurement", prov, year, doi)
        emit(ev_id, ev_txt, "Measurement", "measures_property", "measures property",
             f"class:{prop_slug}", e["prop"], "Class", prov, year, doi)
        emit(ev_id, ev_txt, "Measurement", "has_value_bin", "has value bin",
             vb[0], vb[1], "Bin", prov, year, doi)

        if e["has_t"] and e["tkey"] != "na":
            lo_s, hi_s = e["tkey"].split("_")
            lo = float(lo_s.replace("p", "."))
            hi = math.inf if hi_s == "inf" else float(hi_s.replace("p", "."))
            emit(ev_id, ev_txt, "Measurement", "at_temperature_bin",
                 "at temperature bin",
                 f"bin:temperature_{lo_s}_{hi_s}_k",
                 f"{_num_txt(lo)}-{_num_txt(hi)} K", "Bin", prov, year, doi)

        pb = _bin_fixed("pressure", e["pressure"], _P_EDGES, "kpa", "kPa")
        if pb:
            emit(ev_id, ev_txt, "Measurement", "at_pressure_bin", "at pressure bin",
                 pb[0], pb[1], "Bin", prov, year, doi)

        if e["phase"]:
            emit(ev_id, ev_txt, "Measurement", "in_phase", "in phase",
                 f"class:{_slug(e['phase'])}", e["phase"], "Class", prov, year, doi)

        if e["method"]:
            # sMethodName is a colon-delimited code stack ("VIBTUB:UFactor:4");
            # the leading token is the actual apparatus/method code.
            mcode = str(e["method"]).split(":")[0].strip()
            if mcode:
                emit(ev_id, ev_txt, "Measurement", "used_method", "used method",
                     f"class:method_{_slug(mcode)}", mcode, "Class", prov, year, doi)

        sysid, systxt = _SYS.get(len(keys), ("multicomponent_mixture",
                                             "multicomponent mixture"))
        emit(ev_id, ev_txt, "Measurement", "of_system", "of system",
             f"class:{sysid}", systxt, "Class", prov, year, doi)

        for k in keys:
            emit(ev_id, ev_txt, "Measurement", "involves_compound", "involves compound",
                 key2id[k], cmp_text(k), "Compound", prov, year, doi)

    df = pd.DataFrame(rows, columns=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain",
        "provenance", "year", "doi"])
    # identical (h,r,t) from the SAME source record is one fact asserted twice
    # (e.g. a compound reused across blocks of one paper); genuine repeats from
    # different records keep their distinct provenance.
    df = df.drop_duplicates(subset=["head_id", "relation_id", "tail_id", "provenance"])
    df = df.drop_duplicates()
    df = df[df.head_id != df.tail_id]                     # no self-loops
    # ---- ID INJECTIVITY: measurement ids ----------------------------------
    # One event id must correspond to exactly one (doi, block, property number,
    # temperature bin). Without this guard the earlier property-name-keyed id
    # merged 3,664 distinct events in silence.
    assert len(ev_ids) == len(ev_keys), (
        f"measurement id collision: {len(ev_keys)} aggregation keys collapsed "
        f"onto {len(ev_ids)} ids")

    df["year"] = df["year"].astype("Int64")
    df["doi"] = df["doi"].fillna("").astype(str)

    # entities.tsv must describe exactly the entities that survive into the
    # deduplicated triple table, so rebuild it from the final frame.
    live = set(df.head_id) | set(df.tail_id)
    ent = {k: v for k, v in ent.items() if k in live}
    rels = {k: v for k, v in rels.items() if k in set(df.relation_id)}
    return df, ent, rels, n_events


if __name__ == "__main__":
    harvest_thermoml()
