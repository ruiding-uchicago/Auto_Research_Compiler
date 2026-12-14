"""Phase 0 harvest — ReSpecTh combustion-kinetics KG (id="respecth").

Source
------
ReSpecTh (REaction kinetics, SPECTroscopy, THermochemistry) Kinetics Data
repository, Chemical Kinetics Laboratory, Institute of Chemistry, ELTE,
Budapest.  Harvested from the **OSF mirror** https://osf.io/nbmzv/ because the
primary site respecth.elte.hu is registration-walled (the harvest conventions sec 6 forbids
registration-walled bulk).

License (READ from the OSF node metadata, not assumed):
    https://api.osf.io/v2/nodes/nbmzv/  ->  relationships.license ->
    https://api.osf.io/v2/licenses/563c1cf88c5e4a3877f9e96a/
        {"data": {"attributes": {"name": "CC-By Attribution 4.0 International"}}}
CC-BY-4.0 — redistribution of derived data permitted with attribution.

    download (once):
      # 443 "direct" rate-coefficient determinations
      curl -sL -o direct_xmls_v2.5.zip https://osf.io/download/y8sz5/
      # 12 per-fuel "indirect" experiment archives, ids from
      #   https://api.osf.io/v2/nodes/nbmzv/files/osfstorage/67168f7f67cec09deb014ed7/
      # e.g. hydrogen: https://osf.io/download/6716900181a7f78563a5e911/
    then unzip under data/raw/respecth/{direct,indirect}/.

Scope — 4,039 XML files (NB: 3,596 indirect + 443 direct; the indirect count is
larger than the repository's advertised figure because several fuel archives
were revised upward at v2.3/v2.5).

    <kdetermination>  443   direct elementary-reaction rate coefficients
    <experiment>     3596   indirect experiments, 12 fuel families
                            (H2, syngas, syngas_NOx, H2_O2_NOx, NH3, methane,
                             methanol, methanol_NOx, ethanol, butanol,
                             ethylene, pentane)

What is DELIBERATELY SKIPPED (the harvest conventions sec 6 — pure time series do not
triple-ify): 940 dataGroups whose only columns are (time, volume) or
(pressure, time, volume) — these are rapid-compression-machine *volume
histories*, i.e. reactor-geometry model input, not measured observables — and
61 (distance, temperature) burner temperature profiles.  Counted and reported.

KG model — MEASUREMENT EVENTS ARE REIFIED  (the crux for this KG)
-----------------------------------------------------------------
Every observable here is conditioned on temperature / pressure / equivalence
ratio / apparatus.  Encoding that as `has_ignition_delay_at_1200K` would mint a
relation per condition and destroy the shared relation vocabulary.  Instead the
conditions are properties OF THE MEASUREMENT EVENT:

    spec:n_butanol --has_measurement-->      meas:x50007034_dg1_t1300_1500k
    meas:...       --measures_property-->    class:ignition_delay
    meas:...       --at_temperature_bin-->   bin:temperature_1300_1500_k
    meas:...       --at_pressure_bin-->      bin:pressure_20_50_atm
    meas:...       --at_equivalence_ratio_bin--> bin:equivalence_ratio_0p9_1p1
    meas:...       --has_value_bin-->        bin:ignition_delay_0p1_1_ms
    meas:...       --used_apparatus-->       class:shock_tube
    meas:...       --has_experiment_type-->  class:ignition_delay_measurement
    meas:...       --involves_species-->     spec:oxygen / spec:argon / ...
    meas:...       --has_fuel-->             spec:n_butanol
    meas:...       --in_fuel_family-->       class:butanol
and for the direct files additionally
    rxn:co_o_m_co2_m --has_reactant--> spec:carbon_monoxide
    rxn:...          --has_product-->  spec:carbon_dioxide
    meas:...         --determines_rate_of--> rxn:...

AGGREGATION — one event per (file, dataGroup, condition cell), NOT per point.
A dataGroup holds a whole measurement series (median 11, mean 50, max 2,872
dataPoints; ~257k points overall).  Points are grouped into cells of
(temperature bin x pressure bin x equivalence-ratio bin) and the MEDIAN value
inside each cell becomes ONE measurement event.  A 2,476-point concentration
profile at fixed (T,p) therefore yields ONE event, not 2,476 near-duplicate
triples (cf. the harvest conventions sec 6 and the first-wave scan-file lesson).

Species identity — keyed by InChI, which is the only injective handle here
-------------------------------------------------------------------------
`preferredKey` and `chemName` are BOTH non-injective in this corpus and keying
on either silently merges distinct chemistry:
    preferredKey 'OH'      -> {1S/HO/h1H (hydroxyl radical), 1S/H2O/h1H2/p-1 (hydroxide ION)}
    chemName    'hydroxyl' -> the same two distinct InChI
Conversely the same InChI appears under case variants (Ar/AR, nC4H9OH/NC4H9OH),
which SHOULD merge.  So: identity = the InChI string; the readable id is built
from the canonical chemName and, whenever one name is claimed by more than one
InChI, disambiguated with a short deterministic InChI hash.  Injectivity is
asserted, not assumed.
379 of 18,220 speciesLink elements carry no InChI; they are resolved through a
global preferredKey->InChI map built from the links that do, and only where that
map is unambiguous (so 'OH' is never guessed).  Unresolvable ones fall back to a
disjoint `spec:key_<preferredKey>` namespace so they can never collide with an
InChI-derived id.

Binning: physically meaningful combustion brackets, not quantiles.
    temperature        K     500/700/900/1100/1300/1500/1800/2200
    pressure           atm   0.1/0.5/1/2/5/10/20/50            (decade-ish)
    equivalence ratio  -     0.5/0.7/0.9/1.1/1.3/1.6/2.0       (lean|stoich|rich)
    ignition delay     ms    decades 0.01/0.1/1/10/100/1000
    laminar burning velocity cm/s 10/20/40/60/80/120/200
    mole fraction      -     decades 1e-6 .. 1e-1
    rate coefficient         decades of log10, BINNED SEPARATELY PER UNIT
                             FAMILY (cm3 mol-1 s-1, cm6 mol-2 s-1, s-1, ...)
                             because k for different reaction orders is not
                             physically comparable.

Units are heterogeneous in the source and normalised before binning:
pressure {atm,bar,Pa,kPa,MPa,mPa,mbar,Torr,torr} -> atm; ignition delay
{us,ms,s} -> ms; burning velocity {cm/s,m/s,mm/s} -> cm/s; composition
{mole fraction,ppm,percent} -> mole fraction.  Temperature is uniformly K.

year: from <bibliographyLink><details><year> — a real recorded field.
doi : from <bibliographyLink referenceDOI=...> (the source article). The
      ReSpecTh file's own DOI (<fileDOI>, 10.24388/...) goes to `provenance`.
Neither is ever fabricated; missing -> null / "".

New entity prefix declared: `rxn:` (elementary reaction), alongside the
convention-standard spec:/meas:/class:/bin:/elem:.

Run:
    python -m data_pipeline.harvest_respecth
"""
from __future__ import annotations

import glob
import hashlib
import math
import os
import re
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "respecth")
PROC = os.path.join(DATA_ROOT, "processed", "respecth")

SOURCE_DOMAIN = "respecth"

# ---- bin edges (physically meaningful combustion brackets) -----------------
_T_EDGES = [0, 500, 700, 900, 1100, 1300, 1500, 1800, 2200, math.inf]
_P_EDGES = [0, 0.1, 0.5, 1, 2, 5, 10, 20, 50, math.inf]
_PHI_EDGES = [0, 0.5, 0.7, 0.9, 1.1, 1.3, 1.6, 2.0, math.inf]
_TAU_EDGES = [0, 0.01, 0.1, 1, 10, 100, 1000, math.inf]          # ms
_LBV_EDGES = [0, 10, 20, 40, 60, 80, 120, 200, math.inf]          # cm/s
_X_EDGES = [0, 1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1, math.inf]      # mole fraction

# ---- unit normalisation ----------------------------------------------------
_P_TO_ATM = {"atm": 1.0, "bar": 0.986923, "pa": 9.86923e-6, "kpa": 9.86923e-3,
             "mpa": 9.86923, "mbar": 9.86923e-4, "torr": 1.0 / 760.0}
# NB: 'mPa' (millipascal) appears once; ElementTree preserves case so we key the
# case-sensitive exceptions before lowercasing.
_P_TO_ATM_CASE = {"mPa": 9.86923e-9, "MPa": 9.86923, "mbar": 9.86923e-4}
_TAU_TO_MS = {"us": 1e-3, "ms": 1.0, "s": 1e3}
_LBV_TO_CMS = {"cm/s": 1.0, "m/s": 100.0, "mm/s": 0.1}
_X_TO_MOLEFRAC = {"mole fraction": 1.0, "ppm": 1e-6, "percent": 1e-2}

MEAS_PROPS = {"ignition delay", "laminar burning velocity", "rate coefficient"}
SPECIATION_PROPS = {"composition", "concentration"}

# Reaction-scheme placeholders, not chemical species: "PRODUCTS" is a lumped
# sink in an elementary-step key and "M" is a generic third body.
PLACEHOLDER_SPECIES = {"products", "product", "m", "others", "other"}

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _slug(t: str, maxlen: int = 60) -> str:
    return _SLUG_RE.sub("_", str(t).strip().lower()).strip("_")[:maxlen] or "na"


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


def _bin(prop: str, v, edges, unit: str = "", unit_txt: str = ""):
    """Return (bin_id, bin_text) for value v, or None."""
    if v is None or not np.isfinite(v):
        return None
    for lo, hi in zip(edges[:-1], edges[1:]):
        if lo <= v < hi:
            bid = f"bin:{prop}_{_num_slug(lo)}_{_num_slug(hi)}"
            if unit:
                bid += f"_{unit}"
            txt = f"{_num_txt(lo)}-{_num_txt(hi)}"
            if unit_txt:
                txt += f" {unit_txt}"
            return bid, txt
    return None


def _decade_bin(prop: str, v, unit_slug: str, unit_txt: str):
    """Log-decade bin, used for rate coefficients (per unit family)."""
    if v is None or not np.isfinite(v) or v <= 0:
        return None
    e = int(math.floor(math.log10(v)))
    bid = f"bin:{prop}_1e{e}_1e{e + 1}"
    txt = f"1e{e}-1e{e + 1}"
    if unit_slug:
        bid += f"_{unit_slug}"
    if unit_txt:
        txt += f" {unit_txt}"
    return bid, txt


def _canon_k_units(u: str) -> str:
    """Canonicalise rate-coefficient units so token order / typos don't split families."""
    if not u:
        return ""
    s = u.replace("_", " ").lower().replace("moecule", "molecule")
    return " ".join(sorted(s.split()))


def _f(x):
    try:
        v = float(str(x).strip())
        return v if np.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _to_atm(v, units):
    if v is None or not units:
        return None
    if units in _P_TO_ATM_CASE:
        return v * _P_TO_ATM_CASE[units]
    f = _P_TO_ATM.get(units.strip().lower())
    return v * f if f else None


def _conv(v, units, table):
    if v is None or not units:
        return None
    f = table.get(units.strip().lower()) or table.get(units.strip())
    return v * f if f else None


# ---------------------------------------------------------------------------
# species registry
# ---------------------------------------------------------------------------
_FORMULA_RE = re.compile(r"([A-Z][a-z]?)(\d*)")


def _elements_from_inchi(inchi: str) -> list[str]:
    """Elements from the InChI formula layer, e.g. '1S/C4H10O/c1-...' -> C,H,O."""
    if not inchi:
        return []
    parts = inchi.split("/")
    if len(parts) < 2:
        return []
    formula = parts[1]
    if not re.fullmatch(r"[A-Za-z0-9.]+", formula):
        return []
    out = []
    for sym, _n in _FORMULA_RE.findall(formula):
        if sym and sym not in out:
            out.append(sym)
    return out


class SpeciesRegistry:
    """InChI-keyed species identity with asserted injectivity."""

    def __init__(self):
        self.inchi_names: dict[str, Counter] = defaultdict(Counter)
        self.key_to_inchi: dict[str, set] = defaultdict(set)
        self.id_of_inchi: dict[str, str] = {}
        self.text_of_inchi: dict[str, str] = {}
        self.fallback_ids: dict[str, str] = {}

    def observe(self, sl):
        inchi = (sl.get("InChI") or "").strip()
        key = (sl.get("preferredKey") or "").strip()
        name = (sl.get("chemName") or "").strip()
        if inchi:
            if name:
                self.inchi_names[inchi][name.lower()] += 1
            else:
                self.inchi_names[inchi]["" ] += 0
                self.inchi_names.setdefault(inchi, Counter())
            if key:
                self.key_to_inchi[key.lower()].add(inchi)

    def finalize(self):
        """Assign ids. Collisions on the readable name are broken by InChI hash."""
        base_of: dict[str, str] = {}
        for inchi, names in self.inchi_names.items():
            if names and max(names.values(), default=0) > 0:
                # deterministic: most frequent name, ties broken lexicographically
                best = sorted(names.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
            else:
                best = ""
            base_of[inchi] = _slug(best) if best else _slug(inchi)
        claims: dict[str, list] = defaultdict(list)
        for inchi, base in base_of.items():
            claims[base].append(inchi)
        for base, inchis in claims.items():
            if len(inchis) == 1:
                self.id_of_inchi[inchis[0]] = f"spec:{base}"
            else:
                # ambiguous readable name (e.g. 'hydroxyl' = radical AND ion):
                # disambiguate ALL of them, deterministically, by InChI hash
                for inchi in inchis:
                    h = hashlib.sha1(inchi.encode()).hexdigest()[:6]
                    self.id_of_inchi[inchi] = f"spec:{base}_{h}"
        for inchi in self.inchi_names:
            names = self.inchi_names[inchi]
            best = sorted(names.items(), key=lambda kv: (-kv[1], kv[0]))[0][0] if names else ""
            self.text_of_inchi[inchi] = best or inchi

        # ---- INJECTIVITY ASSERTION (the harvest conventions / first-wave silent-merge bug)
        ids = list(self.id_of_inchi.values())
        assert len(set(ids)) == len(self.id_of_inchi), (
            f"species id collision: {len(self.id_of_inchi)} distinct InChI collapsed "
            f"onto {len(set(ids))} ids")

    def resolve(self, sl):
        """Return (spec_id, text, inchi_or_empty) for a speciesLink."""
        inchi = (sl.get("InChI") or "").strip()
        key = (sl.get("preferredKey") or "").strip()
        name = (sl.get("chemName") or "").strip()
        if inchi and inchi in self.id_of_inchi:
            return self.id_of_inchi[inchi], self.text_of_inchi[inchi], inchi
        if key:
            if key.lower() in PLACEHOLDER_SPECIES:
                return None, None, ""
            cands = self.key_to_inchi.get(key.lower(), set())
            if len(cands) == 1:                       # unambiguous -> safe to resolve
                i = next(iter(cands))
                return self.id_of_inchi[i], self.text_of_inchi[i], i
            # ambiguous (e.g. 'OH') or unknown -> disjoint namespace, never merged
            sid = f"spec:key_{_slug(key)}"
            self.fallback_ids[key.lower()] = sid
            return sid, name or key, ""
        return None, None, ""


# ---------------------------------------------------------------------------
def _iter_files():
    for f in sorted(glob.glob(os.path.join(RAW, "direct", "**", "*.xml"), recursive=True)):
        yield f, "direct", ""
    for f in sorted(glob.glob(os.path.join(RAW, "indirect", "**", "*.xml"), recursive=True)):
        rel = os.path.relpath(f, os.path.join(RAW, "indirect"))
        fuel = rel.split(os.sep)[0].split("__")[0]
        yield f, "indirect", fuel


def _common_scalar(root, name):
    """A scalar condition from <commonProperties>: returns (value, units)."""
    cp = root.find("commonProperties")
    if cp is None:
        return None, None
    for p in cp.findall("property"):
        if p.get("name") == name:
            v = _f(p.findtext("value"))
            if v is not None:
                return v, p.get("units")
    return None, None


def _initial_composition(root):
    """[(speciesLink, amount, units)] from commonProperties initial composition."""
    out = []
    cp = root.find("commonProperties")
    if cp is None:
        return out
    for p in cp.findall("property"):
        if p.get("name") not in ("initial composition", "composition"):
            continue
        for comp in p.findall("component"):
            sl = comp.find("speciesLink")
            if sl is None:
                continue
            amt = comp.find("amount")
            out.append((sl, _f(amt.text if amt is not None else None),
                        (amt.get("units") if amt is not None else None) or p.get("units")))
    return out


def harvest_respecth() -> None:
    os.makedirs(PROC, exist_ok=True)
    files = list(_iter_files())
    if not files:
        raise FileNotFoundError(
            f"No XML under {RAW}. Download from the OSF mirror osf.io/nbmzv "
            f"(see module docstring) and unzip into direct/ and indirect/.")

    # ---- pass 1: species registry ----------------------------------------
    reg = SpeciesRegistry()
    for path, _kind, _fuel in files:
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError:
            continue
        for sl in root.iter("speciesLink"):
            reg.observe(sl)
    reg.finalize()

    rows: list[dict] = []
    ent: dict[str, tuple[str, str]] = {}
    rels: dict[str, str] = {}
    meas_keys: dict[str, str] = {}          # measurement id -> source key (injectivity)

    def add_ent(eid, text, etype):
        ent.setdefault(eid, (str(text), etype))

    def emit(h_id, h_txt, h_ty, rid, rtxt, t_id, t_txt, t_ty, prov, year, doi):
        if not h_id or not t_id or h_id == t_id:
            return
        add_ent(h_id, h_txt, h_ty)
        add_ent(t_id, t_txt, t_ty)
        rels.setdefault(rid, rtxt)
        rows.append(dict(
            head_id=h_id, relation_id=rid, tail_id=t_id,
            head_text=str(h_txt), relation_text=rtxt, tail_text=str(t_txt),
            head_type=h_ty, tail_type=t_ty,
            source_domain=SOURCE_DOMAIN, provenance=prov, year=year, doi=doi))

    stats = Counter()

    for path, kind, fuel in files:
        stats["files_seen"] += 1
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError:
            stats["files_parse_error"] += 1
            continue
        stem = os.path.splitext(os.path.basename(path))[0]

        # ---- bibliography -------------------------------------------------
        bib = root.find("bibliographyLink")
        doi = ""
        year = None
        if bib is not None:
            doi = (bib.get("referenceDOI") or bib.findtext("referenceDOI") or "").strip()
            det = bib.find("details")
            if det is not None:
                y = _f(det.findtext("year"))
                if y is not None and 1800 < y < 2100:
                    year = int(y)
        file_doi = (root.findtext("fileDOI") or "").strip()
        prov = f"respecth#{file_doi}" if file_doi else f"respecth#{stem}"

        exp_type = (root.findtext("experimentType") or "").strip()
        ap = root.find("apparatus")
        ap_kind = (ap.findtext("kind") or "").strip() if ap is not None else ""
        ap_mode = (ap.findtext("mode") or "").strip() if ap is not None else ""

        # ---- constant conditions from commonProperties ---------------------
        t_c, t_u = _common_scalar(root, "temperature")
        p_c, p_u = _common_scalar(root, "pressure")
        phi_c, _ = _common_scalar(root, "equivalence ratio")
        p_c_atm = _to_atm(p_c, p_u) if p_c is not None else None

        # ---- initial composition -> species involved ----------------------
        init = _initial_composition(root)
        involved: list[tuple[str, str, str, float]] = []   # (id, text, inchi, amount)
        for sl, amt, units in init:
            sid, stext, inchi = reg.resolve(sl)
            if sid:
                x = _conv(amt, units, _X_TO_MOLEFRAC) if amt is not None else None
                involved.append((sid, stext, inchi, x if x is not None else float("nan")))
        # the fuel = the non-oxidiser, non-diluent species with the smallest
        # mole fraction is unreliable; instead use the ReSpecTh convention that
        # the fuel is the first component that is neither O2 nor a bath gas.
        _BATH = {"argon", "helium", "nitrogen", "oxygen", "dioxygen"}
        fuel_sid = fuel_txt = None
        for sid, stext, _i, _x in involved:
            if (stext or "").lower() not in _BATH:
                fuel_sid, fuel_txt = sid, stext
                break

        # ---- direct files: the elementary reaction -------------------------
        rxn_id = rxn_txt = None
        rx = root.find("reaction")
        if rx is not None:
            pk = (rx.get("preferredKey") or "").strip()
            if pk:
                rxn_id = f"rxn:{_slug(pk, 80)}"
                rxn_txt = pk
                for tag, rel, reltxt in (("reactant", "has_reactant", "has reactant"),
                                         ("product", "has_product", "has product")):
                    for el in rx:
                        if not el.tag.startswith(tag):
                            continue
                        nm = (el.text or "").strip()
                        if not nm or nm.lower() in PLACEHOLDER_SPECIES:
                            continue
                        cands = reg.key_to_inchi.get(nm.lower(), set())
                        if len(cands) == 1:
                            i = next(iter(cands))
                            sid, stext = reg.id_of_inchi[i], reg.text_of_inchi[i]
                        else:
                            sid, stext = f"spec:key_{_slug(nm)}", nm
                        emit(rxn_id, rxn_txt, "Reaction", rel, reltxt,
                             sid, stext, "Species", prov, year, doi)
                if rx.get("bulkgas"):
                    bg = rx.get("bulkgas").strip()
                    emit(rxn_id, rxn_txt, "Reaction", "has_bath_gas", "has bath gas",
                         f"class:{_slug(bg)}", bg, "Class", prov, year, doi)

        # ---- dataGroups ----------------------------------------------------
        for gi, g in enumerate(root.findall("dataGroup"), 1):
            props = g.findall("property")
            by_id = {p.get("id"): p for p in props if p.get("id")}
            names = {p.get("id"): p.get("name") for p in props if p.get("id")}

            # measured column(s)
            prim_id = next((i for i, n in names.items() if n in MEAS_PROPS), None)
            spec_cols = [i for i, n in names.items()
                         if n in SPECIATION_PROPS and by_id[i].find("speciesLink") is not None]
            if prim_id is None and not spec_cols:
                stats["datagroups_skipped_timeseries"] += 1
                continue

            pts = g.findall("dataPoint")
            if not pts:
                continue
            # column series
            def col(cid):
                out = []
                for dp in pts:
                    e = dp.find(cid)
                    out.append(_f(e.text) if e is not None else None)
                return out

            # condition series (dataGroup column overrides commonProperties)
            t_id = next((i for i, n in names.items() if n == "temperature"), None)
            p_id = next((i for i, n in names.items() if n == "pressure"), None)
            phi_id = next((i for i, n in names.items() if n == "equivalence ratio"), None)

            n = len(pts)
            T = col(t_id) if t_id else [t_c] * n
            if t_id and (by_id[t_id].get("units") or "K").strip().upper() != "K":
                T = [None] * n                       # unknown scale -> drop condition
            P_raw = col(p_id) if p_id else [p_c] * n
            p_units = by_id[p_id].get("units") if p_id else p_u
            P = [_to_atm(v, p_units) for v in P_raw]
            PHI = col(phi_id) if phi_id else [phi_c] * n

            # ---- build (T,P,phi) cells -----------------------------------
            cells: dict[tuple, list[int]] = defaultdict(list)
            for i in range(n):
                tb = _bin("temperature", T[i], _T_EDGES, "k", "K")
                pb = _bin("pressure", P[i], _P_EDGES, "atm", "atm")
                fb = _bin("equivalence_ratio", PHI[i], _PHI_EDGES)
                cells[(tb, pb, fb)].append(i)

            # ---- targets: (property, value-series, binner, species) -------
            targets = []
            if prim_id is not None:
                pname = names[prim_id]
                units = by_id[prim_id].get("units") or ""
                vals = col(prim_id)
                if pname == "ignition delay":
                    vals = [_conv(v, units, _TAU_TO_MS) for v in vals]
                    targets.append((pname, vals,
                                    lambda v: _bin("ignition_delay", v, _TAU_EDGES, "ms", "ms"),
                                    None))
                elif pname == "laminar burning velocity":
                    vals = [_conv(v, units, _LBV_TO_CMS) for v in vals]
                    targets.append((pname, vals,
                                    lambda v: _bin("laminar_burning_velocity", v,
                                                   _LBV_EDGES, "cm_s", "cm/s"),
                                    None))
                elif pname == "rate coefficient":
                    fam = _canon_k_units(units)
                    fslug, ftxt = _slug(fam, 40), fam
                    targets.append((pname, vals,
                                    lambda v, fs=fslug, ft=ftxt:
                                        _decade_bin("rate_coefficient", v, fs, ft),
                                    None))
            for cid in spec_cols:
                sl = by_id[cid].find("speciesLink")
                sid, stext, _i = reg.resolve(sl)
                if not sid:
                    continue
                units = by_id[cid].get("units") or "mole fraction"
                vals = [_conv(v, units, _X_TO_MOLEFRAC) for v in col(cid)]
                targets.append(("concentration", vals,
                                lambda v: _bin("mole_fraction", v, _X_EDGES),
                                (sid, stext)))

            for pname, vals, binner, meas_spec in targets:
                pslug = _slug(pname)
                for (tb, pb, fb), idx in sorted(
                        cells.items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1]), str(kv[0][2]))):
                    vv = [vals[i] for i in idx
                          if vals[i] is not None and np.isfinite(vals[i])]
                    if not vv:
                        continue
                    val = float(np.median(vv))
                    vb = binner(val)
                    if vb is None:
                        stats["events_dropped_unbinnable_value"] += 1
                        continue

                    # Bin ids are self-describing (each embeds its property
                    # name), so omitting absent conditions stays unambiguous;
                    # the collision assertion below is the real guarantee.
                    cell_slug = "_".join(x[0].split(":", 1)[1]
                                         for x in (tb, pb, fb) if x) or "unconditioned"
                    ev_id = f"meas:{stem}_dg{gi}_{pslug}"
                    if meas_spec:
                        ev_id += f"_{meas_spec[0].split(':', 1)[1]}"
                    ev_id += f"_{cell_slug}"
                    ev_key = (path, gi, pname, meas_spec[0] if meas_spec else "", cell_slug)
                    if ev_id in meas_keys and meas_keys[ev_id] != str(ev_key):
                        raise AssertionError(
                            f"measurement id collision: {ev_id} <- {meas_keys[ev_id]} and {ev_key}")
                    meas_keys[ev_id] = str(ev_key)

                    ev_txt = f"{pname} of {fuel_txt or stem} ({exp_type or kind}), {vb[1]}"
                    stats["events"] += 1

                    emit(ev_id, ev_txt, "Measurement", "measures_property", "measures property",
                         f"class:{pslug}", pname, "Class", prov, year, doi)
                    emit(ev_id, ev_txt, "Measurement", "has_value_bin", "has value bin",
                         vb[0], vb[1], "Bin", prov, year, doi)
                    if tb:
                        emit(ev_id, ev_txt, "Measurement", "at_temperature_bin",
                             "at temperature bin", tb[0], tb[1], "Bin", prov, year, doi)
                    if pb:
                        emit(ev_id, ev_txt, "Measurement", "at_pressure_bin",
                             "at pressure bin", pb[0], pb[1], "Bin", prov, year, doi)
                    if fb:
                        emit(ev_id, ev_txt, "Measurement", "at_equivalence_ratio_bin",
                             "at equivalence ratio bin", fb[0], fb[1], "Bin", prov, year, doi)
                    if ap_kind:
                        emit(ev_id, ev_txt, "Measurement", "used_apparatus", "used apparatus",
                             f"class:{_slug(ap_kind)}", ap_kind, "Class", prov, year, doi)
                    if ap_mode:
                        emit(ev_id, ev_txt, "Measurement", "has_apparatus_mode",
                             "has apparatus mode", f"class:{_slug(ap_mode)}", ap_mode,
                             "Class", prov, year, doi)
                    if exp_type:
                        emit(ev_id, ev_txt, "Measurement", "has_experiment_type",
                             "has experiment type", f"class:{_slug(exp_type)}", exp_type,
                             "Class", prov, year, doi)
                    if fuel:
                        emit(ev_id, ev_txt, "Measurement", "in_fuel_family", "in fuel family",
                             f"class:{_slug(fuel)}", fuel, "Class", prov, year, doi)
                    if meas_spec:
                        emit(ev_id, ev_txt, "Measurement", "measures_species", "measures species",
                             meas_spec[0], meas_spec[1], "Species", prov, year, doi)
                    if rxn_id:
                        emit(ev_id, ev_txt, "Measurement", "determines_rate_of",
                             "determines rate of", rxn_id, rxn_txt, "Reaction",
                             prov, year, doi)
                    for sid, stext, _i, _x in involved:
                        emit(ev_id, ev_txt, "Measurement", "involves_species",
                             "involves species", sid, stext, "Species", prov, year, doi)
                    if fuel_sid:
                        emit(ev_id, ev_txt, "Measurement", "has_fuel", "has fuel",
                             fuel_sid, fuel_txt, "Species", prov, year, doi)
                    # anchor: the fuel species owns the measurement
                    anchor = fuel_sid or (meas_spec[0] if meas_spec else None)
                    anchor_txt = fuel_txt or (meas_spec[1] if meas_spec else None)
                    if anchor:
                        emit(anchor, anchor_txt, "Species", "has_measurement", "has measurement",
                             ev_id, ev_txt, "Measurement", prov, year, doi)

    # ---- unconditional species facts (global, once per species) -----------
    # Emitted from the species registry rather than from whichever file happened
    # to mention a species first, so coverage does not depend on traversal order.
    # Elements come ONLY from the InChI formula layer: the name-fallback species
    # (CH3, HO2, C5H10O1-4, ...) are mechanism nicknames, and guessing a formula
    # from them would invent chemistry that the source never stated.
    for inchi, sid in sorted(reg.id_of_inchi.items()):
        stext = reg.text_of_inchi[inchi]
        for el in _elements_from_inchi(inchi):
            emit(sid, stext, "Species", "contains_element", "contains element",
                 f"elem:{el.lower()}", el, "Element",
                 f"respecth#inchi:{inchi}", None, "")
            stats["element_facts"] += 1

    # ---- frame ------------------------------------------------------------
    df = pd.DataFrame(rows, columns=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain",
        "provenance", "year", "doi"])
    assert len(df) > 0, "no triples built"
    df["year"] = df["year"].astype("Int64")
    df["doi"] = df["doi"].fillna("").astype(str)
    df = df.drop_duplicates(subset=["head_id", "relation_id", "tail_id", "provenance"])

    # ---- final injectivity checks ----------------------------------------
    assert df.head_id.map(lambda v: ":" in v).all(), "malformed head_id"
    assert df.tail_id.map(lambda v: ":" in v).all(), "malformed tail_id"
    ent_ids = set(df.head_id) | set(df.tail_id)
    assert ent_ids <= set(ent), "entity referenced in triples but missing from entities"

    df.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    pd.DataFrame([(k, v[0], v[1]) for k, v in ent.items()],
                 columns=["id", "text", "type"]).sort_values("id").to_csv(
        os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    pd.DataFrame(sorted(rels.items()),
                 columns=["relation_id", "relation_text"]).to_csv(
        os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[respecth] files={stats['files_seen']} "
          f"parse_errors={stats['files_parse_error']} events={stats['events']}")
    print(f"  dataGroups skipped as pure time series: {stats['datagroups_skipped_timeseries']}")
    print(f"  events dropped (unbinnable value): {stats['events_dropped_unbinnable_value']}")
    print(f"  species: {len(reg.id_of_inchi)} InChI-keyed + {len(reg.fallback_ids)} name-fallback")
    print(f"  triples={len(df)} entities={len(ent)} relations={len(rels)}")
    print(f"  year present: {df.year.notna().mean():.1%}  doi present: {(df.doi != '').mean():.1%}")
    print(df["relation_id"].value_counts().to_string())


if __name__ == "__main__":
    harvest_respecth()
