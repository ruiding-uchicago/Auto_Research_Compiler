"""Phase 0 -- Open Exoplanet Catalogue harvest (exoplanets + host stars + systems).

Source
------
Repo     : https://github.com/OpenExoplanetCatalogue/open_exoplanet_catalogue
Landing  : https://openexoplanetcatalogue.com
Download : https://codeload.github.com/OpenExoplanetCatalogue/open_exoplanet_catalogue/tar.gz/refs/heads/master
Citation : Rein, H. (2012) "A proposal for a standardized exoplanet catalogue
           format", arXiv:1211.7121.
Scale    : 7,019 planetary systems / 7,239 stars / 9,239 planets, one XML file
           per system, validated against the repo's own oec.xsd.

License (VERIFIED -- read from the repo's README.md, lines 195-204)
------------------------------------------------------------------
    Copyright (C) 2012 Hanno Rein

    Permission is hereby granted, free of charge, to any person obtaining a copy
    of this database and associated scripts (the "Database"), to deal in the
    Database without restriction, including without limitation the rights to
    use, copy, modify, merge, publish, distribute, sublicense, and/or sell
    copies of the Database, and to permit persons to whom the Database is
    furnished to do so, subject to the following conditions: [attribution]

i.e. a verbatim MIT licence applied to the DATABASE.  README line 17 states it
explicitly: "The database is licensed under an MIT license (see below), which
basically says you can do everything with it."  MIT is on the permitted-license list of
harvest conventions section 6, so redistribution of derived triples is allowed.

WHY THIS SOURCE AND NOT THE OBVIOUS ALTERNATIVES
------------------------------------------------
The NASA Exoplanet Archive carries no explicit licence grant and Gaia's data is
NC-encumbered; both are excluded from this corpus by harvest conventions section 6.  OEC is the
MIT-licensed option and is therefore the one used here.  NB OEC's maintainer
imports non-time-critical rows FROM the NASA archive (README line 6), so OEC is
partly a re-publication -- recorded in the registry as an upstream lineage note.

DEDUPLICATION -- the 'same filename, different content' trap
------------------------------------------------------------
The repo ships TWO system directories, `systems/` and `systems_kepler/`, and 16
filenames occur in BOTH with DIFFERENT md5s (KOI-1194, KOI-1257, KOI-1474,
KOI-1599, KOI-1612, KOI-1783, KOI-1843, KOI-1860, KOI-1873, KOI-1894, KOI-2113,
KOI-2672, KOI-2700, KOI-3503, KOI-3680, KOI-4427).  In every case the
`systems/` copy is the larger, more fully curated record.  `systems/` therefore
WINS and the `systems_kepler/` twin is dropped; the script asserts the count is
exactly 16 so that a future upstream change cannot silently re-introduce
duplicate objects.  Without this, 16 systems / 15 stars / 14 planets would be
counted twice under two slightly different parameter sets.

What the triples encode
-----------------------
Hierarchy (a system is a tree: system > [binary] > star > planet):

  sys:hd_189733   --contains_star-->        star:hd_189733_a
  sys:hd_189733   --contains_binary-->      bnr:hd_189733_0
  bnr:hd_189733_0 --binary_contains_star--> star:hd_189733_a
  star:hd_189733_a --hosts_planet-->        pl:hd_189733_a_b
  sys:hd_189733   --contains_planet-->      pl:...     (circumbinary / free-floating)

Categoricals:

  sys:*  --in_constellation-->     class:constellation/vulpecula
  star:* --has_spectral_type-->    class:spectraltype/k2v
  star:* --has_spectral_class-->   class:spectralclass/k     (derived: leading letter)
  pl:*   --discovered_by_method--> class:discoverymethod/transit
  pl:*   --in_catalogue_list-->    class:list/confirmed_planets
  pl:*   --has_flag-->             class:flag/transiting     (only when istransiting=1)

Binned numeric properties (see "Binning" below):

  pl:*   --has_mass_bin / has_radius_bin / has_orbital_period_bin /
           has_semimajoraxis_bin / has_eccentricity_bin / has_inclination_bin /
           has_temperature_bin --> bin:*
  star:* --has_mass_bin / has_radius_bin / has_temperature_bin /
           has_metallicity_bin / has_age_bin / has_magnitude_bin --> bin:*
  sys:*  --has_distance_bin / has_magnitude_bin --> bin:*
  bnr:*  --has_separation_bin / has_orbital_period_bin / has_eccentricity_bin --> bin:*

NO MEASUREMENT REIFICATION HERE -- and that is deliberate
----------------------------------------------------------
harvest conventions section 4 requires reification "whenever a value depends on
temperature/pressure/solvent/method/instrument".  An OEC planet mass or stellar
radius is an UNCONDITIONAL property of the object: the XML records one adopted
value per (object, property) with an error bar, and attaches no per-value
method, instrument or observing condition that could be modelled as a node.
`discoverymethod` describes how the planet was FOUND, not the provenance of any
individual number, so it is a property of the planet, not of a measurement
event.  Inventing a meas: node per value here would add a node layer carrying
no information -- harvest conventions section 4 explicitly permits plain triples for
unconditional properties.  (The sibling harvests gwosc/wqp/ambench DO reify,
because there the conditions are real and recorded.)

Binning
-------
QUANTILE bins (quintiles) computed per property over OEC's own distribution.
Quantiles rather than fixed physical edges because the dynamic range is extreme
and wildly non-uniform -- orbital periods span ~0.09 d to ~10^7 d and are
strongly piled up at the short end, so decade edges would put the great
majority of planets in one or two bins and destroy the signal.  Magnitudes from
the seven photometric bands (B,V,R,I,J,H,K) are binned per BAND and hang off a
single `has_magnitude_bin` relation with the band in the bin id -- so the band
is preserved without the relation vocabulary exploding one relation per band.
Bins are NAMED with their real numeric edges, e.g.
`bin:planet_orbital_period_3.524_11.09_d` -> "3.524-11.09 d".
A property is binned only if it has >= 50 finite values and >= 2 distinct
quantile edges; otherwise it is dropped rather than forced.

Units are baked into the bin id and text because OEC's units are fixed by its
schema and are NOT SI: planet mass/radius are in Jupiter units, stellar
mass/radius in Solar units, semimajoraxis in AU, period in days, distance in
parsecs, temperature in K, age in Gyr.

ID injectivity
--------------
Every id records the set of distinct source strings that produced it and the
script ASSERTS the map is injective (no id built from two genuinely different
names) and that no id is claimed by two entity types.  Prior harvests in this
corpus silently merged `BAuO3`/`BaUO3` and `Sigma+`/`Sigma-` this way.  Planet
designations here differ only by a trailing letter or an interior 'A'/'B'
component ("HD 189733 A b" vs "HD 189733 b"), which is exactly the failure mode,
so the check is load-bearing rather than ceremonial.  Multi-name objects use
their FIRST <name> as canonical; the alternates are aliases of the same object
and are deliberately NOT emitted as separate nodes.

Provenance / year / doi
-----------------------
provenance = "exoplanet#<dir>/<file>.xml", the exact source file.
year       = the planet's <discoveryyear> when present, propagated to that
             planet's triples; null elsewhere.  Never fabricated.
doi        = "" throughout -- OEC records literature in git commit messages, not
             in the XML, so there is no per-record DOI to read.  Not fabricated.

Additive contract: writes only under data/{raw,processed}/exoplanet/.

Run:
    python -m data_pipeline.harvest_exoplanet
"""
from __future__ import annotations

import glob
import hashlib
import os
import re
import shutil
import subprocess
import tarfile
import urllib.request
import xml.etree.ElementTree as ET

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "exoplanet")
PROC = os.path.join(DATA_ROOT, "processed", "exoplanet")

TARBALL = ("https://codeload.github.com/OpenExoplanetCatalogue/"
           "open_exoplanet_catalogue/tar.gz/refs/heads/master")
SOURCE_DOMAIN = "exoplanet"
N_QUANTILES = 5
MIN_VALUES_TO_BIN = 50
# systems/ wins; this many filenames are expected to collide with systems_kepler/
EXPECTED_DUP_FILES = 16

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi"]

# (xml tag, property key, unit id fragment, unit display)
SYSTEM_NUM = [("distance", "system_distance", "pc", "pc")]
STAR_NUM = [("mass", "star_mass", "msun", "M_sun"),
            ("radius", "star_radius", "rsun", "R_sun"),
            ("temperature", "star_temperature", "k", "K"),
            ("metallicity", "star_metallicity", "dex", "dex"),
            ("age", "star_age", "gyr", "Gyr")]
PLANET_NUM = [("mass", "planet_mass", "mjup", "M_jup"),
              ("radius", "planet_radius", "rjup", "R_jup"),
              ("period", "planet_orbital_period", "d", "d"),
              ("semimajoraxis", "planet_semimajoraxis", "au", "AU"),
              ("eccentricity", "planet_eccentricity", "", ""),
              ("inclination", "planet_inclination", "deg", "deg"),
              ("temperature", "planet_temperature", "k", "K"),
              ("age", "planet_age", "gyr", "Gyr")]
BINARY_NUM = [("separation", "binary_separation", "au", "AU"),
              ("period", "binary_orbital_period", "d", "d"),
              ("semimajoraxis", "binary_semimajoraxis", "au", "AU"),
              ("eccentricity", "binary_eccentricity", "", ""),
              ("inclination", "binary_inclination", "deg", "deg")]
MAG_BANDS = ["magB", "magV", "magR", "magI", "magJ", "magH", "magK", "magU"]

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


# ------------------------------------------------------------------ download
def _fetch() -> str:
    """Download + unpack the OEC tarball into raw/exoplanet/, return its root."""
    os.makedirs(RAW, exist_ok=True)
    tgz = os.path.join(RAW, "open_exoplanet_catalogue.tar.gz")
    if not os.path.exists(tgz):
        tmp = tgz + ".part"
        if shutil.which("curl"):
            rc = subprocess.run(["curl", "-sSL", "--fail", "--max-time", "900",
                                 "-o", tmp, TARBALL],
                                capture_output=True, text=True)
            if rc.returncode != 0:
                raise RuntimeError(f"curl failed: {rc.stderr.strip()}")
        else:
            with urllib.request.urlopen(TARBALL, timeout=900) as r, \
                    open(tmp, "wb") as fh:
                shutil.copyfileobj(r, fh)
        os.replace(tmp, tgz)
        print(f"  fetched {TARBALL} ({os.path.getsize(tgz) / 1e6:.1f} MB)")
    root = os.path.join(RAW, "open_exoplanet_catalogue-master")
    if not os.path.isdir(root):
        with tarfile.open(tgz) as tf:
            tf.extractall(RAW)
    return root


def _system_files(root: str) -> list[tuple[str, str]]:
    """Return [(path, provenance)] with systems/ winning over systems_kepler/."""
    main = {os.path.basename(f): f
            for f in sorted(glob.glob(os.path.join(root, "systems", "*.xml")))}
    kep = {os.path.basename(f): f
           for f in sorted(glob.glob(os.path.join(root, "systems_kepler", "*.xml")))}
    dups = sorted(set(main) & set(kep))
    assert len(dups) == EXPECTED_DUP_FILES, (
        f"expected {EXPECTED_DUP_FILES} filenames in both systems/ and "
        f"systems_kepler/, found {len(dups)}: {dups[:20]}")
    identical = [d for d in dups
                 if hashlib.md5(open(main[d], "rb").read()).hexdigest()
                 == hashlib.md5(open(kep[d], "rb").read()).hexdigest()]
    print(f"[exoplanet] {len(main):,} systems/ + {len(kep):,} systems_kepler/ files; "
          f"{len(dups)} shared filenames ({len(identical)} byte-identical, "
          f"{len(dups) - len(identical)} genuinely divergent) -- systems/ wins")
    out = [(p, f"exoplanet#systems/{n}") for n, p in main.items()]
    out += [(p, f"exoplanet#systems_kepler/{n}") for n, p in kep.items()
            if n not in main]
    return sorted(out, key=lambda x: x[1])


# ------------------------------------------------------------------ build
def harvest_exoplanet() -> pd.DataFrame:
    root = _fetch()
    files = _system_files(root)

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
        elif ent_type[eid] != etype:
            raise AssertionError(
                f"id {eid!r} claimed by two types: {ent_type[eid]} and {etype}")
        return eid

    # slug -> the first source string that claimed it, per namespace
    slug_owner: dict[tuple[str, str], str] = {}

    def cnode(ns: str, text: str) -> str | None:
        """Namespaced Class node.

        The namespace stops 'transit' the discovery method from merging with
        any other vocabulary that happens to say 'transit'.

        DISAMBIGUATION: slugging is lossy, and in spectral types the lost
        characters are meaningful -- `M` vs `M?` (uncertain), `M0V` vs `M0V:`
        (uncertain), `M6` vs `M6-gamma` (luminosity class) all collapse to the
        same slug.  Silently merging them is precisely the `Sigma+`/`Sigma-`
        failure that earlier harvests in this corpus shipped.  When a slug is
        claimed by a genuinely different source string, a short deterministic
        hash of that string is appended so the two stay distinct entities.
        """
        s = _slug(text)
        if not s:
            return None
        txt = _clean(text)
        key = (ns, s)
        owner = slug_owner.setdefault(key, txt)
        if owner != txt:
            s = f"{s}-x{hashlib.md5(txt.encode()).hexdigest()[:6]}"
        return node(f"class:{ns}/{s}", txt, "Class")

    # pass 1 collects numeric values so quantile edges can be computed before
    # any triple is emitted; pass 2 emits.
    values: dict[str, list[float]] = {}
    records: list[dict] = []

    def walk(el, sys_id, parent_star, parent_binary, rec, depth=0):
        """Recursively descend system > binary > star > planet."""
        for i, child in enumerate(el):
            tag = child.tag
            if tag == "binary":
                bid = f"bnr:{sys_id.split(':', 1)[1]}_{depth}_{i}"
                rec["binaries"].append((bid, child, parent_binary))
                for t, key, _u, _ud in BINARY_NUM:
                    v = _num(child.findtext(t))
                    if v is not None:
                        values.setdefault(key, []).append(v)
                walk(child, sys_id, None, bid, rec, depth + 1)
            elif tag == "star":
                nm = _clean(child.findtext("name"))
                st = f"star:{_slug(nm)}" if nm else None
                if st:
                    rec["stars"].append((st, nm, child, parent_binary))
                    for t, key, _u, _ud in STAR_NUM:
                        v = _num(child.findtext(t))
                        if v is not None:
                            values.setdefault(key, []).append(v)
                    for b in MAG_BANDS:
                        v = _num(child.findtext(b))
                        if v is not None:
                            values.setdefault(f"mag_{b[3:].lower()}", []).append(v)
                walk(child, sys_id, st, parent_binary, rec, depth + 1)
            elif tag == "planet":
                nm = _clean(child.findtext("name"))
                if nm:
                    pid = f"pl:{_slug(nm)}"
                    rec["planets"].append((pid, nm, child, parent_star,
                                           parent_binary))
                    for t, key, _u, _ud in PLANET_NUM:
                        v = _num(child.findtext(t))
                        if v is not None:
                            values.setdefault(key, []).append(v)
                walk(child, sys_id, parent_star, parent_binary, rec, depth + 1)

    for path, prov in files:
        r = ET.parse(path).getroot()
        nm = _clean(r.findtext("name"))
        if not nm:
            continue
        sid = f"sys:{_slug(nm)}"
        rec = {"sys": sid, "name": nm, "el": r, "prov": prov,
               "binaries": [], "stars": [], "planets": []}
        for t, key, _u, _ud in SYSTEM_NUM:
            v = _num(r.findtext(t))
            if v is not None:
                values.setdefault(key, []).append(v)
        for b in MAG_BANDS:
            v = _num(r.findtext(b))
            if v is not None:
                values.setdefault(f"mag_{b[3:].lower()}", []).append(v)
        walk(r, sid, None, None, rec)
        records.append(rec)

    # ---- quantile bin edges per property ------------------------------
    edges: dict[str, list[float]] = {}
    for key, vals in sorted(values.items()):
        s = pd.Series(vals, dtype="float64")
        if len(s) < MIN_VALUES_TO_BIN:
            continue
        q = min(N_QUANTILES, max(2, s.nunique()))
        e = sorted(set(s.quantile([i / q for i in range(q + 1)]).tolist()))
        if len(e) >= 2:
            edges[key] = e
    dropped = sorted(set(values) - set(edges))
    print(f"[exoplanet] binned {len(edges)} properties by quintile; dropped "
          f"{len(dropped)} with <{MIN_VALUES_TO_BIN} values or degenerate edges: "
          f"{dropped}")

    def vbin(key: str, val: float, unit_id: str, unit_disp: str):
        e = edges.get(key)
        if e is None:
            return None
        for lo, hi in zip(e, e[1:]):
            if lo <= val <= hi:
                break
        else:
            lo, hi = (e[0], e[1]) if val < e[0] else (e[-2], e[-1])
        suffix = f"_{unit_id}" if unit_id else ""
        bid = f"bin:{key}_{_fmt(lo)}_{_fmt(hi)}{suffix}"
        txt = f"{_fmt(lo)}-{_fmt(hi)} {unit_disp}".strip()
        return node(bid, txt, "Bin")

    rows: list[tuple] = []

    def add(h, r, t, rtx, ht, tt, prov, year="", doi=""):
        rel_text.setdefault(r, rtx)
        rows.append((h, r, t, rtx, ht, tt, prov, year, doi))

    for rec in records:
        sid, prov = rec["sys"], rec["prov"]
        node(sid, rec["name"], "System")
        el = rec["el"]

        c = cnode("constellation", el.findtext("constellation"))
        if c:
            add(sid, "in_constellation", c, "in constellation",
                "System", "Class", prov)
        for t, key, uid, ud in SYSTEM_NUM:
            v = _num(el.findtext(t))
            if v is not None:
                b = vbin(key, v, uid, ud)
                if b:
                    add(sid, "has_distance_bin", b, "has distance bin",
                        "System", "Bin", prov)
        for band in MAG_BANDS:
            v = _num(el.findtext(band))
            if v is not None:
                b = vbin(f"mag_{band[3:].lower()}", v, f"mag_{band[3:].lower()}",
                         f"mag {band[3:]}")
                if b:
                    add(sid, "has_magnitude_bin", b, "has magnitude bin",
                        "System", "Bin", prov)

        for bid, bel, parent_binary in rec["binaries"]:
            node(bid, f"binary in {rec['name']}", "Binary")
            if parent_binary:
                add(parent_binary, "binary_contains_binary", bid,
                    "binary contains binary", "Binary", "Binary", prov)
            else:
                add(sid, "contains_binary", bid, "contains binary",
                    "System", "Binary", prov)
            for t, key, uid, ud in BINARY_NUM:
                v = _num(bel.findtext(t))
                if v is None:
                    continue
                b = vbin(key, v, uid, ud)
                if b:
                    rid = {"binary_separation": ("has_separation_bin",
                                                 "has separation bin"),
                           "binary_orbital_period": ("has_orbital_period_bin",
                                                     "has orbital period bin"),
                           "binary_semimajoraxis": ("has_semimajoraxis_bin",
                                                    "has semimajoraxis bin"),
                           "binary_eccentricity": ("has_eccentricity_bin",
                                                   "has eccentricity bin"),
                           "binary_inclination": ("has_inclination_bin",
                                                  "has inclination bin")}[key]
                    add(bid, rid[0], b, rid[1], "Binary", "Bin", prov)

        for stid, stname, sel, parent_binary in rec["stars"]:
            node(stid, stname, "Star")
            if parent_binary:
                add(parent_binary, "binary_contains_star", stid,
                    "binary contains star", "Binary", "Star", prov)
            add(sid, "contains_star", stid, "contains star",
                "System", "Star", prov)
            sp = _clean(sel.findtext("spectraltype"))
            if sp:
                c = cnode("spectraltype", sp)
                if c:
                    add(stid, "has_spectral_type", c, "has spectral type",
                        "Star", "Class", prov)
                m = re.match(r"^([OBAFGKMLTYWSCD])", sp.upper())
                if m:
                    c2 = cnode("spectralclass", m.group(1))
                    if c2:
                        add(stid, "has_spectral_class", c2, "has spectral class",
                            "Star", "Class", prov)
            for t, key, uid, ud in STAR_NUM:
                v = _num(sel.findtext(t))
                if v is None:
                    continue
                b = vbin(key, v, uid, ud)
                if b:
                    rid = {"star_mass": ("has_mass_bin", "has mass bin"),
                           "star_radius": ("has_radius_bin", "has radius bin"),
                           "star_temperature": ("has_temperature_bin",
                                                "has temperature bin"),
                           "star_metallicity": ("has_metallicity_bin",
                                                "has metallicity bin"),
                           "star_age": ("has_age_bin", "has age bin")}[key]
                    add(stid, rid[0], b, rid[1], "Star", "Bin", prov)
            for band in MAG_BANDS:
                v = _num(sel.findtext(band))
                if v is not None:
                    b = vbin(f"mag_{band[3:].lower()}",
                             v, f"mag_{band[3:].lower()}", f"mag {band[3:]}")
                    if b:
                        add(stid, "has_magnitude_bin", b, "has magnitude bin",
                            "Star", "Bin", prov)

        for pid, pname, pel, parent_star, parent_binary in rec["planets"]:
            node(pid, pname, "Planet")
            y = _clean(pel.findtext("discoveryyear"))
            y = y if re.fullmatch(r"\d{4}", y) else ""
            if parent_star:
                add(parent_star, "hosts_planet", pid, "hosts planet",
                    "Star", "Planet", prov, y)
            elif parent_binary:
                add(parent_binary, "binary_hosts_planet", pid,
                    "binary hosts planet", "Binary", "Planet", prov, y)
            add(sid, "contains_planet", pid, "contains planet",
                "System", "Planet", prov, y)
            c = cnode("discoverymethod", pel.findtext("discoverymethod"))
            if c:
                add(pid, "discovered_by_method", c, "discovered by method",
                    "Planet", "Class", prov, y)
            for lst in pel.findall("list"):
                c = cnode("list", lst.text)
                if c:
                    add(pid, "in_catalogue_list", c, "in catalogue list",
                        "Planet", "Class", prov, y)
            if _clean(pel.findtext("istransiting")) == "1":
                c = cnode("flag", "transiting")
                add(pid, "has_flag", c, "has flag", "Planet", "Class", prov, y)
            for t, key, uid, ud in PLANET_NUM:
                v = _num(pel.findtext(t))
                if v is None:
                    continue
                b = vbin(key, v, uid, ud)
                if b:
                    rid = {"planet_mass": ("has_mass_bin", "has mass bin"),
                           "planet_radius": ("has_radius_bin", "has radius bin"),
                           "planet_orbital_period": ("has_orbital_period_bin",
                                                     "has orbital period bin"),
                           "planet_semimajoraxis": ("has_semimajoraxis_bin",
                                                    "has semimajoraxis bin"),
                           "planet_eccentricity": ("has_eccentricity_bin",
                                                   "has eccentricity bin"),
                           "planet_inclination": ("has_inclination_bin",
                                                  "has inclination bin"),
                           "planet_temperature": ("has_temperature_bin",
                                                  "has temperature bin"),
                           "planet_age": ("has_age_bin", "has age bin")}[key]
                    add(pid, rid[0], b, rid[1], "Planet", "Bin", prov, y)

    # ---- id injectivity assertion -------------------------------------
    collisions = {k: sorted(v) for k, v in id_sources.items() if len(v) > 1}
    print(f"[exoplanet] id map: {len(id_sources):,} ids; "
          f"{len(collisions)} received >1 distinct source string")
    for k, v in sorted(collisions.items())[:10]:
        print(f"    {k}  <-  {v[:4]}")
    hard = {k: v for k, v in collisions.items()
            if k.startswith(("sys:", "star:", "pl:"))}
    assert not hard, (
        f"ID COLLISION on {len(hard)} object ids -- two different objects "
        f"normalised to the same id: {list(hard.items())[:5]}")

    triples = pd.DataFrame(
        [(h, r, t, ent_text[h], rtx, ent_text[t], ht, tt,
          SOURCE_DOMAIN, prov, (int(y) if y else None), doi)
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

    print(f"[exoplanet] {len(triples):,} triples | {len(ents):,} entities | "
          f"{len(rels)} relations")
    print("  triples by relation:")
    for r, n in triples.relation_id.value_counts().items():
        print(f"    {r:28s} {n:,}")
    print("  entities by type:")
    for t, n in ents["type"].value_counts().items():
        print(f"    {t:14s} {n:,}")
    print(f"  year on {int(triples['year'].notna().sum()):,} triples")
    return triples


if __name__ == "__main__":
    harvest_exoplanet()
