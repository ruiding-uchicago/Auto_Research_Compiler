"""Phase 0 -- ATNF Pulsar Catalogue harvest (rotation-powered pulsars).

Source
------
Catalogue : ATNF Pulsar Catalogue (PSRCAT) v2.8.1, 4,393 pulsars
Landing   : https://www.atnf.csiro.au/research/pulsar/psrcat/
Download  : https://www.atnf.csiro.au/research/pulsar/psrcat/downloads/psrcat_pkg.tar.gz
            (the "psrcat source code and public catalogue" tarball; the data file
            inside is psrcat_tar/psrcat.db, a plain-text parameter database)
Citation  : "The ATNF Pulsar Catalogue", R. N. Manchester, G. B. Hobbs,
            A. Teoh & M. Hobbs, Astronomical Journal, 129, 1993-2006 (2005),
            DOI 10.1086/428488.

License (VERIFIED LIVE 2026-07-22 -- read this carefully, it is copyleft)
-------------------------------------------------------------------------
The "Copyright and Referencing" section of the official download page
(https://www.atnf.csiro.au/research/pulsar/psrcat/download.html) states VERBATIM:

    "PSRCAT is free software: you can redistribute it and/or modify
     it under the terms of the GNU General Public License as published by
     the Free Software Foundation, either version 3 of the License, or
     (at your option) any later version."

and the package README defines the licensed object as BOTH code and data:

    "This package contains the source code of "psrcat" and the public
     database (psrcat.db)."

The same page ALSO states:

    "The programs and databases remain the property of the Australia Telescope
     National Facility, CSIRO, and are covered by the CSIRO Legal Notice and
     Disclaimer linked at the bottom of this page."

Reading: redistribution IS explicitly permitted (GPL-3.0-or-later grant on the
distributed package, which by the page's own description contains "the latest
psrcat source code and public catalogue"), and the CSIRO sentence asserts
ownership + warranty disclaimer, not a revocation of that grant.  HOWEVER,
GPL-3.0 is a COPYLEFT license and is not on harvest conventions section 6's permitted
list (CC0/CC-BY/PD/MIT/Apache-2.0); it is the software-world analogue of
ShareAlike.  Following the bindingdb / ord precedent, this KG is therefore
registered with share_alike=True + separate_layer=True, and additionally
license_needs_human_review=True (-> LICENSE_HOLD) because the exact scope of a
GPL grant over a *database* deserves a human call before corpus release.
NOT registered as CC/PD -- that would be a false license.

The NASA HEASARC mirror (heasarc.gsfc.nasa.gov/W3Browse/all/atnfpulsar.html)
was checked as an alternative basis: it is a weekly re-publication of this same
ATNF table and states only an acknowledgement request; HEASARC hosting does not
change the upstream ATNF/CSIRO rights, so the explicit ATNF grant is the honest
basis and the primary source is used directly.

What the triples encode (schema fixed by the task brief)
--------------------------------------------------------
  psr:j0437-4715 --has_spin_period_bin--> bin:spin_period_*_s
  psr:j0437-4715 --has_dm_bin-->          bin:dm_*_pc_cm3
  psr:j0437-4715 --classified_as-->       class:binary | class:millisecond |
                                          class:magnetar | class:high_energy |
                                          class:rrat | class:non_radio | class:xins
  psr:j0024-7204c --member_of-->          class:cluster/47tuc      (globular cluster)
  psr:j0002+6216 --discovered_in-->       class:survey/fermiblind  (discovery survey)

Field semantics (psrcat.db):
  P0     : barycentric spin period (s).  When absent, derived as 1/F0 (F0 in Hz)
           -- this is an identity, not a model.
  DM     : dispersion measure (pc cm^-3).
  BINARY : binary-model parameter; its presence means the pulsar is in a binary
           system (value is the timing model, e.g. ELL1/BT/DD; '?' = model
           undetermined but orbit detected) -> class:binary.
  TYPE   : psrcat type codes, refs stripped; codes flagged "(?)" (uncertain) are
           SKIPPED, not asserted.  AXP -> class:magnetar (psrcat uses AXP for
           anomalous X-ray pulsars / soft gamma-ray repeaters, i.e. magnetars);
           HE -> class:high_energy; RRAT -> class:rrat; NRAD -> class:non_radio;
           XINS -> class:xins.
  millisecond: derived, P < 0.03 s (the standard MSP convention, Lorimer &
           Kramer 2004 "Handbook of Pulsar Astronomy").
  ASSOC  : "GC:<name>" entries -> member_of globular cluster.  Cluster names are
           CANONICALIZED: psrcat writes the same cluster as e.g. "M15",
           "M15(NGC7078)", or "NGC6341(M92)" depending on the reference; the
           "A(B)" alias pairs are union-found into groups and one deterministic
           canonical name is chosen per group (prefer the Messier name, then any
           non-NGC proper name such as 47Tuc/Terzan5, then the NGC name).
           Without this, M15 would be two different nodes.
  SURVEY : "Surveys that detected the pulsar (discovery survey first)" (psrcat
           help, section 'Survey').  Only the FIRST code is emitted, as
           discovered_in.  Survey display names are taken from the survey table
           in psrcat_help.html section 4 (embedded below); unknown codes fall
           back to the code itself.

Binning
-------
QUARTILES (4 bins) over this catalogue's own distribution, per the task brief,
for spin period and DM.  Quantile edges are invariant under monotone transforms,
so "quartiles in log space" would give identical bins -- plain quantiles used.
Bin ids carry the real numeric edges: bin:spin_period_0.005757_0.4854_s etc.
NO measurement reification: P0 and DM in psrcat are the adopted, unconditional
best values per pulsar (one value each, with a reference), not condition-
dependent measurements -- harvest conventions section 4 permits plain triples.

Provenance / year / doi
-----------------------
provenance = "psrcat<version>#<JNAME>"  (version read from the #CATALOGUE header)
year       = null throughout: psrcat.db does not record a per-pulsar discovery
             year (discovery epochs live in the reference codes, not as data).
             Not fabricated.
doi        = "" throughout: no per-record DOI in psrcat.db.  Not fabricated.

Additive contract: writes only under data/{raw,processed}/atnf_psr/.

Run:
    python -m data_pipeline.harvest_atnf_psr
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tarfile
import urllib.request

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "atnf_psr")
PROC = os.path.join(DATA_ROOT, "processed", "atnf_psr")

TARBALL = "https://www.atnf.csiro.au/research/pulsar/psrcat/downloads/psrcat_pkg.tar.gz"
SOURCE_DOMAIN = "atnf_psr"
N_QUANTILES = 4          # quartiles, per the task brief
MSP_PERIOD_S = 0.03      # millisecond-pulsar convention: P < 30 ms

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi"]

# psrcat TYPE code -> (class slug, display text).  Codes flagged (?) are skipped.
TYPE_CLASSES = {
    "AXP":  ("magnetar",    "magnetar (anomalous X-ray pulsar / soft gamma-ray repeater)"),
    "HE":   ("high_energy", "high-energy pulsed emission pulsar (X-ray/gamma-ray)"),
    "RRAT": ("rrat",        "rotating radio transient (RRAT)"),
    "NRAD": ("non_radio",   "non-radio pulsar (pulsed emission only above radio)"),
    "XINS": ("xins",        "X-ray isolated neutron star (XINS)"),
}

# Survey code -> survey name, transcribed from psrcat_help.html section 4
# ("The Surveys"), retrieved 2026-07-22.  Codes absent here fall back to the code.
SURVEY_NAMES = {
    "ar1": "Arecibo Survey 1", "ar2": "Arecibo Survey 2", "ar3": "Arecibo Survey 3",
    "ar4": "Arecibo Survey 4", "palfa": "Arecibo Multibeam Survey",
    "ar327": "Arecibo 327 MHz Drift-Scan Survey", "fast_uwb1": "FAST UWB",
    "FermiBlind": "Fermi Gamma-ray Observatory blind survey",
    "FermiAssoc": "Searches of unidentified Fermi gamma-ray sources",
    "gb1": "Green Bank Northern Hemisphere survey", "gb2": "Princeton-NRAO survey",
    "gb3": "Green Bank short-period survey", "gb4": "Green Bank fast pulsar survey",
    "gbt350": "Green Bank 350 MHz drift-scan survey",
    "gbncc": "Green Bank North Celestial Cap survey",
    "ghrss": "GMRT High Resolution Southern Sky Survey",
    "htru_eff": "High time resolution survey - Effelsberg",
    "htru_pks": "High time resolution survey - Parkes",
    "jb1": "Jodrell A survey", "jb2": "Jodrell B survey",
    "mol1": "1st Molonglo survey", "mol2": "2nd Molonglo Survey",
    "pks1": "Parkes 20-cm survey", "pks70": "Parkes Southern Sky survey",
    "pkshl": "Parkes high-latitude multibeam pulsar survey",
    "pksgc": "Parkes globular cluster survey",
    "pksmb": "Parkes multibeam pulsar survey",
    "pkssw": "Parkes-Swinburne multibeam survey",
    "pkspa": "Parkes Perseus Arm multibeam survey",
    "pksngp": "Parkes deep northern Galactic Plane survey",
    "pks_superb": "Parkes survey for pulsars and extragalactic radio bursts",
    "lotaas": "LOFAR Tied Array All-sky Survey",
    "fast_crafts": "FAST Drift Scan Surveys", "fast_gpps": "FAST GPPS Survey",
    "chime": "CHIME Pulsar Survey", "meerkat_trapum": "MeerKAT TRAPUM survey",
    "tulipp": "LOFAR Targetted Search for Polarized Pulsars",
    "mwa_smart": "MWA SMART pulsar survey",
    "pumps": "Puschino Muktibeam Pulsar Survey",
    "misc": "miscellaneous (non-survey discovery)",
    "mmgps-l": "Shallow L-band MPIfR MeerKAT Galactic Plane survey",
}

_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-.+]+")
_REF = re.compile(r"\[[^\]]*\]?")       # [wcp+18] annotations (possibly truncated)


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
    """Download + unpack psrcat_pkg.tar.gz into raw/atnf_psr/, return psrcat.db path."""
    os.makedirs(RAW, exist_ok=True)
    tgz = os.path.join(RAW, "psrcat_pkg.tar.gz")
    if not os.path.exists(tgz):
        tmp = tgz + ".part"
        if shutil.which("curl"):
            rc = subprocess.run(["curl", "-sSL", "--fail", "--max-time", "900",
                                 "-o", tmp, TARBALL], capture_output=True, text=True)
            if rc.returncode != 0:
                raise RuntimeError(f"curl failed: {rc.stderr.strip()}")
        else:
            with urllib.request.urlopen(TARBALL, timeout=900) as r, open(tmp, "wb") as fh:
                shutil.copyfileobj(r, fh)
        os.replace(tmp, tgz)
        print(f"  fetched {TARBALL} ({os.path.getsize(tgz) / 1e6:.1f} MB)")
    db = os.path.join(RAW, "psrcat_tar", "psrcat.db")
    if not os.path.exists(db):
        with tarfile.open(tgz) as tf:
            tf.extractall(RAW)
    return db


# ------------------------------------------------------------------ parse
def _parse_db(path: str) -> tuple[str, list[dict]]:
    """Parse psrcat.db into (catalogue_version, [record dicts]).

    Records are separated by '@---' lines.  Within a record each non-comment
    line is 'PARAM value [err] [ref]'; only the first occurrence of a PARAM in
    a record is used (the adopted value).
    """
    text = open(path, encoding="utf-8", errors="replace").read()
    m = re.search(r"^#CATALOGUE\s+(\S+)", text, re.M)
    version = m.group(1) if m else "unknown"
    records = []
    for chunk in re.split(r"^@-+\s*$", text, flags=re.M):
        fields: dict[str, str] = {}
        for line in chunk.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            toks = line.split()
            if len(toks) < 2:
                continue
            fields.setdefault(toks[0], toks[1])
        if "PSRJ" in fields:
            records.append(fields)
    return version, records


def _canonical_clusters(records: list[dict]) -> dict[str, tuple[str, str]]:
    """Map every raw GC name -> (canonical name, display text) via alias union-find.

    psrcat's ASSOC field writes 'GC:A(B)' where B is an alias of A, but is
    inconsistent about which alias is primary and sometimes drops the alias
    entirely ('GC:M15' vs 'GC:M15(NGC7078)').  Union the alias pairs, then pick
    one canonical name per group: Messier name > other proper name > NGC name.
    """
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        parent[find(a)] = find(b)

    raw_names = set()
    for f in records:
        for a in _REF.sub("", f.get("ASSOC", "")).split(","):
            if a.startswith("GC:"):
                raw_names.add(a[3:].strip())
    for name in raw_names:
        m = re.fullmatch(r"([^()]+)\(([^()]+)\)", name)
        if m:
            union(m.group(1), m.group(2))
        else:
            find(name)

    groups: dict[str, set[str]] = {}
    for n in list(parent):
        groups.setdefault(find(n), set()).add(n)

    def rank(n: str) -> tuple:
        is_messier = bool(re.fullmatch(r"M\d+", n))
        is_ngc = n.upper().startswith("NGC")
        return (not is_messier, is_ngc, n)

    out: dict[str, tuple[str, str]] = {}
    for members in groups.values():
        canon = sorted(members, key=rank)[0]
        alias = sorted(m for m in members if m != canon)
        disp = f"globular cluster {canon}" + (f" ({', '.join(alias)})" if alias else "")
        for raw in raw_names:
            base = re.fullmatch(r"([^()]+)\(([^()]+)\)", raw)
            parts = {base.group(1), base.group(2)} if base else {raw}
            if parts & members:
                out[raw] = (canon, disp)
    return out


# ------------------------------------------------------------------ build
def harvest_atnf_psr() -> pd.DataFrame:
    db_path = _fetch()
    version, records = _parse_db(db_path)
    print(f"[atnf_psr] psrcat.db version {version}: {len(records):,} pulsars")

    cluster_map = _canonical_clusters(records)
    n_clusters = len({c for c, _ in cluster_map.values()})
    print(f"[atnf_psr] {len(cluster_map)} raw GC name strings -> {n_clusters} canonical clusters")

    # ---- pass 1: collect P0/DM for quartile edges ------------------------
    def period_of(f: dict):
        p = _num(f.get("P0"))
        if p is not None and p > 0:
            return p
        f0 = _num(f.get("F0"))
        return (1.0 / f0) if (f0 is not None and f0 > 0) else None

    periods = [p for p in (period_of(f) for f in records) if p is not None]
    dms = [d for d in (_num(f.get("DM")) for f in records) if d is not None and d > 0]

    def qedges(vals: list[float]) -> list[float]:
        s = pd.Series(vals, dtype="float64")
        e = sorted(set(s.quantile([i / N_QUANTILES for i in range(N_QUANTILES + 1)]).tolist()))
        assert len(e) >= 2, "degenerate quartile edges"
        return e

    p_edges = qedges(periods)
    dm_edges = qedges(dms)
    print(f"[atnf_psr] spin period: {len(periods):,} values, quartile edges "
          f"{[_fmt(x) for x in p_edges]} s")
    print(f"[atnf_psr] DM: {len(dms):,} values, quartile edges "
          f"{[_fmt(x) for x in dm_edges]} pc cm^-3")

    def pick(edges: list[float], v: float) -> tuple[float, float]:
        for lo, hi in zip(edges, edges[1:]):
            if lo <= v <= hi:
                return lo, hi
        return (edges[0], edges[1]) if v < edges[0] else (edges[-2], edges[-1])

    # ---- entity / relation registries ------------------------------------
    ent_text: dict[str, str] = {}
    ent_type: dict[str, str] = {}
    rel_text: dict[str, str] = {}
    rows: list[tuple] = []

    def node(eid: str, text: str, etype: str) -> str:
        text = _clean(text) or eid
        if eid not in ent_text:
            ent_text[eid] = text
            ent_type[eid] = etype
        elif ent_type[eid] != etype:
            raise AssertionError(f"id {eid!r} claimed by two types: {ent_type[eid]} / {etype}")
        return eid

    def add(h, r, t, rtx, ht, tt, prov):
        rel_text.setdefault(r, rtx)
        rows.append((h, r, t, rtx, ht, tt, prov))

    node("class:binary", "binary pulsar (orbiting companion detected in timing)", "Class")
    node("class:millisecond", "millisecond pulsar (spin period < 30 ms)", "Class")
    for slug, txt in TYPE_CLASSES.values():
        node(f"class:{slug}", txt, "Class")

    # ---- pass 2: emit ----------------------------------------------------
    n_p = n_dm = n_cls = n_gc = n_srv = 0
    for f in records:
        jname = f["PSRJ"]
        pid = node(f"psr:{_slug(jname)}", f"PSR {jname}", "Pulsar")
        prov = f"psrcat{version}#{jname}"

        p = period_of(f)
        if p is not None:
            lo, hi = pick(p_edges, p)
            b = node(f"bin:spin_period_{_fmt(lo)}_{_fmt(hi)}_s",
                     f"{_fmt(lo)}-{_fmt(hi)} s", "Bin")
            add(pid, "has_spin_period_bin", b, "has spin period bin",
                "Pulsar", "Bin", prov)
            n_p += 1
            if p < MSP_PERIOD_S:
                add(pid, "classified_as", "class:millisecond", "classified as",
                    "Pulsar", "Class", prov)
                n_cls += 1

        d = _num(f.get("DM"))
        if d is not None and d > 0:
            lo, hi = pick(dm_edges, d)
            b = node(f"bin:dm_{_fmt(lo)}_{_fmt(hi)}_pc_cm3",
                     f"{_fmt(lo)}-{_fmt(hi)} pc cm^-3", "Bin")
            add(pid, "has_dm_bin", b, "has dm bin", "Pulsar", "Bin", prov)
            n_dm += 1

        if "BINARY" in f:
            add(pid, "classified_as", "class:binary", "classified as",
                "Pulsar", "Class", prov)
            n_cls += 1

        for code in _REF.sub("", f.get("TYPE", "")).split(","):
            code = code.strip()
            if code.endswith("(?)"):     # uncertain -- do not assert
                continue
            if code in TYPE_CLASSES:
                slug, _txt = TYPE_CLASSES[code]
                add(pid, "classified_as", f"class:{slug}", "classified as",
                    "Pulsar", "Class", prov)
                n_cls += 1

        for a in _REF.sub("", f.get("ASSOC", "")).split(","):
            a = a.strip()
            if a.startswith("GC:") and a[3:].strip() in cluster_map:
                canon, disp = cluster_map[a[3:].strip()]
                c = node(f"class:cluster/{_slug(canon)}", disp, "Cluster")
                add(pid, "member_of", c, "member of", "Pulsar", "Cluster", prov)
                n_gc += 1

        survey = _REF.sub("", f.get("SURVEY", "")).split(",")[0].strip()
        if survey:
            s = node(f"class:survey/{_slug(survey)}",
                     SURVEY_NAMES.get(survey, survey), "Survey")
            add(pid, "discovered_in", s, "discovered in", "Pulsar", "Survey", prov)
            n_srv += 1

    print(f"[atnf_psr] emitted: {n_p:,} period bins, {n_dm:,} dm bins, "
          f"{n_cls:,} classifications, {n_gc:,} cluster memberships, "
          f"{n_srv:,} discovery surveys")

    # ---- assemble --------------------------------------------------------
    triples = pd.DataFrame(
        [(h, r, t, ent_text[h], rtx, ent_text[t], ht, tt,
          SOURCE_DOMAIN, prov, None, "")
         for (h, r, t, rtx, ht, tt, prov) in rows],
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

    print(f"[atnf_psr] {len(triples):,} triples | {len(ents):,} entities | "
          f"{len(rels)} relations")
    print("  triples by relation:")
    for r, n in triples.relation_id.value_counts().items():
        print(f"    {r:24s} {n:,}")
    print("  entities by type:")
    for t, n in ents["type"].value_counts().items():
        print(f"    {t:10s} {n:,}")
    print("  classifications by class:")
    cls = triples[triples.relation_id == "classified_as"]
    for t, n in cls.tail_id.value_counts().items():
        print(f"    {t:22s} {n:,}")
    return triples


if __name__ == "__main__":
    harvest_atnf_psr()
