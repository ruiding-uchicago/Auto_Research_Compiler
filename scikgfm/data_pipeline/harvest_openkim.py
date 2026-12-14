"""Phase 0 harvest — OpenKIM: Knowledgebase of Interatomic Models (id="openkim").

Source
------
OpenKIM, the Knowledgebase of Interatomic Models (NSF cyberinfrastructure,
U. Minnesota).  Public MongoDB behind https://query.openkim.org/api ,
item pages at https://openkim.org/id/<extended-id>.

    retrieved_at   2026-07-18
    primary DOI    10.1007/s11837-011-0102-6
                   E. B. Tadmor, R. S. Elliott, J. P. Sethna, R. E. Miller,
                   C. A. Becker, "The Potential of Atomistic Simulations and the
                   Knowledgebase of Interatomic Models", JOM 63, 17 (2011)
    KIM API DOI    10.25950/ff8f563a
    generation     curated repository + automated simulation pipeline
    pipeline       own parser over the public query API (no scraping of item source)

WHY THIS KG EXISTS — it is NOT another material-property table
--------------------------------------------------------------
Every other physical-science KG in this corpus answers "what is the value of
property P for material M".  OpenKIM answers a *methodological* question:
"which interatomic MODEL reproduces which PROPERTY, on which TEST, and does it
pass the checks a model must pass to be physically admissible at all".

The entities are therefore INTERATOMIC MODELS, MODEL DRIVERS, TESTS, TEST
DRIVERS, VERIFICATION CHECKS, PROPERTY DEFINITIONS and CRYSTAL PROTOTYPES.
The relation vocabulary is `tested_by`, `computes_property`,
`passes_verification`, `fails_verification`, `errors_on_test`,
`built_on_model_driver` — an epistemic / software-verification layer that has
no analogue anywhere else in the corpus.

    model  --tested_by-------------> test  --computes_property--> property
    model  --passes_verification---> verification_check
    model  --supports_element------> element
    test   --has_aflow_prototype---> crystal prototype

WHAT IS DELIBERATELY *NOT* HARVESTED
------------------------------------
OpenKIM also archives 135,201 "Reference Data" (rd) items, of which 73,289
(54%) are verbatim imports from the Materials Project, carried with citation-only
attribution and NO license assertion by OpenKIM (their item archives contain no
LICENSE file at all).  Importing those would (a) re-import third-party material
facts we already hold from other sources, dressed up as OpenKIM facts, and
(b) redistribute Materials Project content under an unverified license.
**No `rd` item is touched by this harvester.**  This KG is strictly the
model / test / verification layer.

Likewise no numeric test-result payload is imported: a test result here is the
edge "this model was successfully run against this test", not the property value
it produced.  Importing the values would re-create a property table and would
also require judging 94k heterogeneous result schemas.

LICENSE — verified PER ITEM, not assumed
----------------------------------------
OpenKIM has no site-wide data license page (openkim.org/terms/, /license/,
/data-license/ all 404).  Licensing is governed per item by the KIM Licensing
Policy v3.0 (https://openkim.org/kim-licensing/, dated May 26 2021), quoted
verbatim:

    "1) All copyrightable works uploaded to https://openkim.org must be
     licensed under one of the following categories:
     1.0) Preferred Licenses: KIM highly recommends the following licenses:
     1.0.0) GNU Lesser General Public License v2.1 or later (LGPL-2.1-or-later)
     1.0.1) Apache License 2.0 (Apache-2.0)
     1.0.2) Public Domain content
     ...
     1.1) Other Licenses: KIM accepts content under any license that allows for
     redistribution, but prefers the licenses listed in Section 1.0 ..."

The superseded policy v2.0 (https://openkim.org/kim-licensing-v2/, Mar 2018)
mandated CDDL-1.0, which is why legacy items still ship `LICENSE.CDDL`.

Because the policy is not machine-enforced (there is NO `license` field in the
query API — `query={"license":{"$exists":true}}` returns []), this harvester
downloads and classifies the actual LICENSE file of all 1,519 mo/sm/md/td/vc
items (see `data/raw/openkim/licenses_full.json`, built by the block quoted
under "Download" below).  Result:

      755  BSD-3-Clause      (Seko PolyMLP family)
      386  CDDL-1.0          (legacy policy v2.0 items)
      171  LGPL-2.1
      122  public-domain     ("This work is dedicated to the public domain.")
       57  GPL-2.0
       12  MIT
        3  GPL-3.0
        1  MPL-2.0
        1  Apache-2.0
    -----
     1508  redistributable                                        -> KEPT
        1  NC / non-redistributable                               -> EXCLUDED
       10  no LICENSE file at all (9 sm + 1 td)                   -> EXCLUDED

EXCLUDED, quoting the offending text verbatim:
  * MO_971738391444_001 (MEAM Al-Li, Roy/Dutta/Chakraborti) --
        "No commercial usage without permission is allowed for this file. It can
         however be freely used for any academic purpose without permission at
         the user's own risk, provided the abovementioned journal article is
         cited."
    That is a non-commercial restriction; harvest conventions section 6 forbids NC.
  * SM_107643900657_001, SM_222964216001_001, SM_306840588959_000,
    SM_327381922729_001, SM_429148913211_001, SM_449472104549_001,
    SM_584143153761_001, SM_847706399649_000, SM_974345878378_001,
    TD_601231739727_000 -- ship no LICENSE file of any name, so there is no
    grant of redistribution.  Absence of a license is not permission.

Every kept item carries its own license into the graph as a first-class edge
    model --has_license--> class:license_bsd_3_clause
so the copyleft layer is separable with a single filter.

PERMISSIVE-ONLY MODE.  harvest conventions section 6 names CC0/CC-BY/public-domain/
MIT/Apache-2.0 as "Permitted" and CC-BY-SA as "allowed but you must record it".
CDDL-1.0, LGPL-2.1, GPL-2.x/3.0 and MPL-2.0 are the software-world analogue of
ShareAlike: reciprocal, but they *require* redistributability, and OpenKIM
policy 1.1 admits nothing that does not.  `PERMISSIVE_ONLY = True` restricts the
harvest to BSD-3-Clause/MIT/Apache-2.0/public-domain items; it is left False by
default because the copyleft set is exactly the classical EAM/MEAM/Tersoff
models that carry almost all of the test and verification results, and dropping
it would remove the relational core this KG exists for.  See the report.

NOTE ON WHAT IS ACTUALLY REDISTRIBUTED.  This KG contains no line of any
licensed work: no potential file, no parameter, no source code, no numeric
result.  It contains identifiers, titles, element lists, and the boolean/graded
outcome of running item A against item B.  Those are facts about the software,
not the software.  The per-item screen above is applied regardless, because the
task requires it and because absence of a license is a real signal.

Download (~140 MB of JSON; the ~35 GB of item archives are NOT downloaded):

    python -m data_pipeline.harvest_openkim --fetch

    # equivalently, per object type, e.g.:
    #   curl https://query.openkim.org/api \
    #     --data-urlencode 'query={"type":"mo"}' --data-urlencode 'limit=0'
    # and for the graded verification verdicts (property-instance database):
    #   curl https://query.openkim.org/api --data-urlencode 'database=data' \
    #     --data-urlencode 'query={"meta.type":"vr"}' --data-urlencode 'limit=0'
    # and per-item licenses (site-global cache-buster ts=1759075555):
    #   curl https://openkim.org/files/1759075555/<short-id>/LICENSE

ID DISCIPLINE — the traps that were actually present in this source
-------------------------------------------------------------------
1. The API returns two byte-identical records for MO_041269750353_000 and for
   MD_532469991695_004 (an upstream duplicate, same extended-id).  Deduping on
   short-id is therefore safe, but the script ASSERTS short-id -> exactly one
   extended-id before trusting it.
2. `species` is not always a chemical element: the universal LJ model and some
   MEAM models declare `electron` and `user01`..`user20` placeholder species.
   Those are NOT emitted as `elem:` nodes (they would silently invent 21 fake
   elements that then collide with every other KG's element vocabulary).
3. Test names are AFLOW prototype labels (`A2B_cF96_227_cf_e_HfIr`).  Their
   Pearson symbols are case-bearing (`cF96`, `hR22`, `tI10`) and lowercasing
   them is only safe because it happens to be injective here -- 830 distinct
   Pearson symbols, 4,016 distinct stoichiometries, 0 case collisions.  The
   script re-checks this every run rather than trusting the observation, and
   the global injectivity assert would catch any future regression.
4. The trailing element string of a test name is stripped ONLY when it equals
   ''.join(sorted(species)) exactly, so a prototype label is never truncated by
   a lucky substring match.

Binning
-------
There is nothing continuous in this layer -- OpenKIM verification verdicts are
already categorical (pass/fail, or the letter grades A/B/C/D/F that the
verification checks themselves assign from an error-vs-machine-epsilon score).
They are emitted as `class:` values, not `bin:` values, because they are the
source's own discrete grades and not a discretization we invented.  No `bin:`
entity appears in this KG.

Reification
-----------
A verification result is reified: the grade belongs to the (model, check) PAIR,
so it cannot hang off either endpoint.
    model --has_verification_result--> meas:vr_<VC>_<MO>
    meas  --result_of_verification_check--> vcheck
    meas  --has_verification_grade--> class:vc_grade_b
A test result is NOT reified: with the numeric payload deliberately excluded
(see above) the pair carries no attribute beyond its own existence, and a
reified node with no attributes is padding.  It is a plain
    model --tested_by--> test

Run:
    python -m data_pipeline.harvest_openkim
"""
from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter, defaultdict

import pandas as pd

from data_pipeline.schema import COLUMNS, write_processed

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "openkim")
PROC = os.path.join(DATA_ROOT, "processed", "openkim")

SOURCE_DOMAIN = "openkim"
KIM_DOI = "10.1007/s11837-011-0102-6"   # project citation, used when an item has no own DOI

# Set True to keep ONLY BSD-3-Clause / MIT / Apache-2.0 / public-domain items.
PERMISSIVE_ONLY = False
PERMISSIVE = {"BSD-3-Clause", "MIT", "Apache-2.0", "public-domain", "USGov-PD"}

# `species` values that are placeholders, not chemical elements.
PSEUDO_SPECIES = {"electron"} | {f"user{i:02d}" for i in range(1, 21)}

_PEARSON_RE = re.compile(r"^[acfhmot][PCIFRA]\d+$")
_STOICH_RE = re.compile(r"^(?:[A-Z]\d*)+$")


def _norm(s) -> str:
    s = re.sub(r"\s+", "_", str(s).strip().lower())
    return re.sub(r"[^a-z0-9_.+\-]", "", s)


def _doi_norm(raw) -> str:
    """Canonicalise a DOI out of a BibTeX `source-citations` field.

    TRAP: these strings are lifted straight out of .bib records, so the SAME doi
    arrives both bare and brace-wrapped -- `10.1080/01418618708204485` and
    `{10.1080/01418618708204485}` -- and also as a dx.doi.org URL.  Feeding those
    through the generic `_norm` (which deletes `/` and `{}`) collapsed them onto
    one id while keeping two different surface texts; the injectivity assert
    caught it.  DOIs are case-insensitive but `/` and `.` are significant, so the
    id keeps them verbatim (the harvest conventions only requires no whitespace after the
    prefix) and only case/wrapper junk is stripped.
    """
    s = str(raw or "").strip()
    s = re.sub(r"^https?://(dx\.)?doi\.org/", "", s, flags=re.I)
    s = s.strip("{}[]() \t\n\"'").rstrip(".,;")
    s = re.sub(r"\s+", "", s).lower()
    if not s.startswith("10.") or "/" not in s:
        return ""
    return s


def _load(name):
    with open(os.path.join(RAW, name + ".json")) as fh:
        return json.load(fh)


# ---------------------------------------------------------------- licensing --

def classify_license(text: str) -> str:
    """Map a LICENSE file's full text to an SPDX-ish identifier."""
    t = text
    if "COMMON DEVELOPMENT AND DISTRIBUTION LICENSE" in t:
        return "CDDL-1.0"
    if "GNU LESSER GENERAL PUBLIC LICENSE" in t:
        return "LGPL-2.1"
    if "GNU GENERAL PUBLIC LICENSE" in t:
        return "GPL-3.0" if "Version 3" in t[:400] else "GPL-2.0"
    if "BSD 3-Clause License" in t:
        return "BSD-3-Clause"
    if "Mozilla Public License" in t:
        return "MPL-2.0"
    if "Apache License" in t and "Version 2.0" in t[:200]:
        return "Apache-2.0"
    if "The MIT License" in t or "MIT license as follows" in t:
        return "MIT"
    if "dedicated to the public domain" in t:
        return "public-domain"
    if "employee of the United States government" in t and "not subject to copyright" in t:
        return "USGov-PD"
    return "UNCLASSIFIED"


def load_license_screen() -> dict[str, str]:
    """short-id -> SPDX id, for items that may be harvested. Others are absent."""
    raw = _load("licenses_full")
    keep, dropped = {}, Counter()
    for key, val in raw.items():
        sid = key.split("/", 1)[1]
        if not val.get("file"):
            dropped["no-license-file"] += 1
            continue
        cls = classify_license(val["text"])
        if cls == "UNCLASSIFIED":
            # Not a recognised open license -> must be read by a human before use.
            # The one such item (MO_971738391444_001) is non-commercial. Excluded.
            dropped["unclassified/non-open"] += 1
            continue
        if PERMISSIVE_ONLY and cls not in PERMISSIVE:
            dropped["copyleft (PERMISSIVE_ONLY)"] += 1
            continue
        keep[sid] = cls
    print(f"[license] kept {len(keep)} items; dropped {dict(dropped)}")
    print(f"[license] kept breakdown: {dict(Counter(keep.values()).most_common())}")
    return keep


# ------------------------------------------------------------------ helpers --

def dedupe_by_short_id(records, kind):
    """API returns duplicate rows for a couple of items. Assert they are true duplicates."""
    by_sid = defaultdict(set)
    out = {}
    for r in records:
        sid = r["short-id"]
        by_sid[sid].add(r.get("extended-id"))
        out.setdefault(sid, r)
    bad = {k: v for k, v in by_sid.items() if len(v) > 1}
    if bad:
        raise AssertionError(f"{kind}: short-id maps to >1 extended-id — NOT a safe key: {bad}")
    n_dup = len(records) - len(out)
    if n_dup:
        print(f"[dedupe] {kind}: {n_dup} duplicate API row(s) collapsed "
              f"(same extended-id) -> {len(out)} items")
    return out


def parse_prototype(prefix: str, species: list[str]):
    """`EquilibriumCrystalStructure_A2B_cF96_227_cf_e_HfIr` ->
       (family, aflow_label, stoichiometry, pearson, space_group)."""
    parts = prefix.split("_")
    family = parts[0]
    rest = parts[1:]
    # strip the trailing element string ONLY on an exact match
    if rest and species and rest[-1] == "".join(sorted(species)):
        rest = rest[:-1]
    if not rest or not _STOICH_RE.match(rest[0]):
        return family, None, None, None, None
    stoich = rest[0]
    pearson = rest[1] if len(rest) > 1 and _PEARSON_RE.match(rest[1]) else None
    sg = None
    if len(rest) > 2 and rest[2].isdigit() and 1 <= int(rest[2]) <= 230:
        sg = rest[2]
    label = "_".join(rest) if pearson and sg else None
    return family, label, stoich, pearson, sg


# ------------------------------------------------------------------- build ---

def build_triples() -> pd.DataFrame:
    lic = load_license_screen()

    mo = dedupe_by_short_id(_load("mo"), "mo")
    sm = dedupe_by_short_id(_load("sm"), "sm")
    md = dedupe_by_short_id(_load("md"), "md")
    te = dedupe_by_short_id(_load("te"), "te")
    td = dedupe_by_short_id(_load("td"), "td")
    vc = dedupe_by_short_id(_load("vc"), "vc")
    tr, vr_data, er = _load("tr"), _load("vr_data"), _load("er")

    # license screen applies to every uploaded item type
    mo = {k: v for k, v in mo.items() if k in lic}
    sm = {k: v for k, v in sm.items() if k in lic}
    md = {k: v for k, v in md.items() if k in lic}
    td = {k: v for k, v in td.items() if k in lic}
    vc = {k: v for k, v in vc.items() if k in lic}
    print(f"[screen] mo={len(mo)} sm={len(sm)} md={len(md)} te={len(te)} "
          f"td={len(td)} vc={len(vc)}")

    rows: list[tuple] = []
    text_of: dict[str, tuple[str, str]] = {}

    def node(nid, text, ntype):
        prev = text_of.get(nid)
        if prev is None:
            text_of[nid] = (text, ntype)
        elif prev != (text, ntype):
            raise AssertionError(f"id {nid!r} used for {prev} and for {(text, ntype)}")
        return nid

    def emit(h, r, rt, t, prov, year="", doi=""):
        rows.append((h, r, t, text_of[h][0], rt, text_of[t][0],
                     text_of[h][1], text_of[t][1], SOURCE_DOMAIN, prov, year, doi))

    def cls(key, text):
        return node(f"class:{_norm(key)}", text, "Class")

    def element(sym):
        return node(f"elem:{_norm(sym)}", sym, "Element")

    def prop_node(tag):
        short = tag.rsplit("/", 1)[-1]
        return node(f"prop:{_norm(short)}", short.replace("-", " "), "PropertyDefinition")

    # ---- item-level nodes and their intrinsic edges -------------------------
    n_pseudo = 0

    def item_edges(sid, rec, nid, itype, elem_rel):
        nonlocal n_pseudo
        prov = f"openkim#{sid}"
        year = str(rec.get("publication-year") or "")
        doi = str(rec.get("doi") or "")
        emit(nid, "has_license", "has license",
             cls(f"license_{lic[sid]}", lic[sid]), prov, year, doi)
        for s in rec.get("species") or []:
            if s in PSEUDO_SPECIES:
                n_pseudo += 1
                continue
            emit(nid, elem_rel, elem_rel.replace("_", " "), element(s), prov, year, doi)
        pt = rec.get("potential-type")
        if pt:
            emit(nid, "has_potential_type", "has potential type",
                 cls(f"potential_type_{pt}", str(pt)), prov, year, doi)
        sim = rec.get("simulator-name")
        if sim:
            emit(nid, "runs_in_simulator", "runs in simulator",
                 cls(f"simulator_{sim}", str(sim)), prov, year, doi)
        for c in rec.get("source-citations") or []:
            cdoi = _doi_norm(c.get("doi"))
            if not cdoi:
                continue
            pid = node(f"pub:{cdoi}", cdoi, "Publication")
            emit(nid, "derived_from_publication", "derived from publication",
                 pid, prov, year, doi)

    # models
    for sid, rec in mo.items():
        nid = node(f"model:{_norm(sid)}", rec.get("title") or sid, "InteratomicModel")
        item_edges(sid, rec, nid, "mo", "supports_element")
        drv = rec.get("model-driver")
        if drv:
            dsid = drv.rsplit("__", 1)[-1]
            if dsid in md:
                did = node(f"mdriver:{_norm(dsid)}", md[dsid].get("title") or dsid, "ModelDriver")
                emit(nid, "built_on_model_driver", "built on model driver", did,
                     f"openkim#{sid}", str(rec.get("publication-year") or ""),
                     str(rec.get("doi") or ""))
        api = rec.get("kim-api-version")
        if api:
            emit(nid, "requires_kim_api_version", "requires kim api version",
                 cls(f"kim_api_{api}", f"KIM API {api}"), f"openkim#{sid}",
                 str(rec.get("publication-year") or ""), str(rec.get("doi") or ""))

    # simulator models
    for sid, rec in sm.items():
        nid = node(f"simmodel:{_norm(sid)}", rec.get("title") or sid, "SimulatorModel")
        item_edges(sid, rec, nid, "sm", "supports_element")

    # model drivers
    for sid, rec in md.items():
        node(f"mdriver:{_norm(sid)}", rec.get("title") or sid, "ModelDriver")
        item_edges(sid, rec, f"mdriver:{_norm(sid)}", "md", "supports_element")

    # test drivers
    for sid, rec in td.items():
        nid = node(f"tdriver:{_norm(sid)}", rec.get("title") or sid, "TestDriver")
        item_edges(sid, rec, nid, "td", "applies_to_element")
        for tag in rec.get("properties") or []:
            emit(nid, "computes_property", "computes property", prop_node(tag),
                 f"openkim#{sid}", str(rec.get("publication-year") or ""),
                 str(rec.get("doi") or ""))

    # verification checks
    for sid, rec in vc.items():
        nid = node(f"vcheck:{_norm(sid)}", rec.get("title") or sid, "VerificationCheck")
        item_edges(sid, rec, nid, "vc", "applies_to_element")
        for tag in rec.get("properties") or []:
            emit(nid, "checks_property", "checks property", prop_node(tag),
                 f"openkim#{sid}", str(rec.get("publication-year") or ""),
                 str(rec.get("doi") or ""))

    # ---- tests --------------------------------------------------------------
    pearson_case, stoich_case = defaultdict(set), defaultdict(set)
    for sid, rec in te.items():
        title = rec.get("title") or rec.get("extended-id") or sid
        nid = node(f"test:{_norm(sid)}", title, "Test")
        prov = f"openkim#{sid}"
        year = str(rec.get("publication-year") or "")
        drv = rec.get("test-driver")
        if drv:
            dsid = drv.rsplit("__", 1)[-1]
            if dsid in td:
                emit(nid, "built_on_test_driver", "built on test driver",
                     f"tdriver:{_norm(dsid)}", prov, year)
        for s in rec.get("species") or []:
            if s in PSEUDO_SPECIES:
                n_pseudo += 1
                continue
            emit(nid, "applies_to_element", "applies to element", element(s), prov, year)
        for tag in (rec.get("driver", {}) or {}).get("properties") or rec.get("properties") or []:
            emit(nid, "computes_property", "computes property", prop_node(tag), prov, year)

        fam, label, stoich, pearson, sg = parse_prototype(
            rec.get("kimid-prefix") or "", rec.get("species") or [])
        if fam:
            emit(nid, "in_test_family", "in test family",
                 cls(f"test_family_{fam}", fam), prov, year)
        if label:
            pid = node(f"proto:{_norm(label)}", label, "CrystalPrototype")
            emit(nid, "has_aflow_prototype", "has aflow prototype", pid, prov, year)
            # NORMALISATION: stoichiometry / Pearson symbol / space group are
            # properties of the PROTOTYPE, not of each of the ~9 tests that use it.
            # Hanging them off the test instead cost 357k near-duplicate edges and
            # asserted the same fact once per test; hanging them off the 12,987
            # distinct prototypes says it once and makes the prototype node
            # meaningful rather than an opaque string.
            if stoich:
                stoich_case[stoich.lower()].add(stoich)
                emit(pid, "has_prototype_stoichiometry", "has prototype stoichiometry",
                     cls(f"stoichiometry_{stoich}", stoich), f"openkim#proto:{label}")
            if pearson:
                pearson_case[pearson.lower()].add(pearson)
                emit(pid, "has_pearson_symbol", "has pearson symbol",
                     cls(f"pearson_{pearson}", pearson), f"openkim#proto:{label}")
            if sg:
                emit(pid, "has_space_group", "has space group",
                     cls(f"space_group_{sg}", f"space group {sg}"), f"openkim#proto:{label}")

    for nm, d in [("Pearson symbol", pearson_case), ("stoichiometry", stoich_case)]:
        bad = {k: v for k, v in d.items() if len(v) > 1}
        if bad:
            raise AssertionError(f"{nm} lowercasing is NOT injective: {list(bad.items())[:5]}")
    print(f"[check] {len(pearson_case)} Pearson symbols, {len(stoich_case)} stoichiometries, "
          f"0 case collisions")
    print(f"[check] {n_pseudo} pseudo-species mentions (electron/userNN) dropped, not made elements")

    # ---- test results: model --tested_by--> test ----------------------------
    seen = set()
    n_tr_skipped = 0
    for r in tr:
        msid, tsid = r["subject"]["short-id"], r["runner"]["short-id"]
        if tsid not in te or (msid not in mo and msid not in sm):
            n_tr_skipped += 1
            continue
        if (msid, tsid) in seen:
            continue
        seen.add((msid, tsid))
        nid = f"model:{_norm(msid)}" if msid in mo else f"simmodel:{_norm(msid)}"
        emit(nid, "tested_by", "tested by", f"test:{_norm(tsid)}",
             f"openkim#{r['uuid']}")
    print(f"[tr] {len(seen)} distinct (model,test) pairs; {n_tr_skipped} skipped "
          f"(license-screened or unknown item)")

    # ---- verification results (reified) ------------------------------------
    grade_txt = {"P": "pass", "F": "fail", "A": "grade A", "B": "grade B",
                 "C": "grade C", "D": "grade D", "N/A": "not applicable"}
    n_vr, n_pf = 0, 0
    seen_vr = set()
    for r in vr_data:
        meta = r.get("meta") or {}
        vsid = (meta.get("runner") or {}).get("short-id")
        msid = (meta.get("subject") or {}).get("short-id")
        if not vsid or not msid or vsid not in vc or (msid not in mo and msid not in sm):
            continue
        grade = (r.get("vc-grade") or {}).get("source-value")
        basis = (r.get("vc-grade-basis") or {}).get("source-value")
        if grade is None:
            continue
        if (vsid, msid) in seen_vr:
            continue
        seen_vr.add((vsid, msid))
        mid = f"model:{_norm(msid)}" if msid in mo else f"simmodel:{_norm(msid)}"
        ev = node(f"meas:vr_{_norm(vsid)}_{_norm(msid)}",
                  f"verification of {msid} by {vsid}", "VerificationResult")
        prov = f"openkim#{meta.get('uuid')}"
        emit(mid, "has_verification_result", "has verification result", ev, prov)
        emit(ev, "result_of_verification_check", "result of verification check",
             f"vcheck:{_norm(vsid)}", prov)
        emit(ev, "has_verification_grade", "has verification grade",
             cls(f"vc_grade_{grade}", grade_txt.get(grade, str(grade))), prov)
        n_vr += 1
        if basis == "passfail" and grade in ("P", "F"):
            rel = "passes_verification" if grade == "P" else "fails_verification"
            emit(mid, rel, rel.replace("_", " "), f"vcheck:{_norm(vsid)}", prov)
            n_pf += 1
        # a graded run that scored F is also a failure
        elif basis == "graded" and grade == "F":
            emit(mid, "fails_verification", "fails verification",
                 f"vcheck:{_norm(vsid)}", prov)
            n_pf += 1
        cat = (r.get("vc-category") or {}).get("source-value")
        if cat:
            emit(f"vcheck:{_norm(vsid)}", "has_check_category", "has check category",
                 cls(f"vc_category_{cat}", str(cat)), f"openkim#{vsid}")
    print(f"[vr] {n_vr} verification results reified; {n_pf} pass/fail edges")

    # ---- errors: model failed to run against test / check -------------------
    n_er = 0
    seen_er = set()
    for r in er:
        rs, ss = r.get("runner") or {}, r.get("subject") or {}
        rsid, ssid = rs.get("short-id"), ss.get("short-id")
        if not rsid or not ssid or (ssid not in mo and ssid not in sm):
            continue
        mid = f"model:{_norm(ssid)}" if ssid in mo else f"simmodel:{_norm(ssid)}"
        if rs.get("kimid-typecode") == "te" and rsid in te:
            key, rel, tgt = (mid, rsid), "errors_on_test", f"test:{_norm(rsid)}"
        elif rs.get("kimid-typecode") == "vc" and rsid in vc:
            key, rel, tgt = (mid, rsid), "errors_on_verification_check", f"vcheck:{_norm(rsid)}"
        else:
            continue
        if key in seen_er:
            continue
        seen_er.add(key)
        emit(mid, rel, rel.replace("_", " "), tgt, f"openkim#{r['uuid']}")
        n_er += 1
    print(f"[er] {n_er} error edges")

    df = pd.DataFrame(rows, columns=COLUMNS + ["year", "doi"])
    df = df.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    df = df[df.head_id != df.tail_id].reset_index(drop=True)
    return df


def assert_ids_injective(df: pd.DataFrame) -> None:
    e = pd.concat([
        df[["head_id", "head_text", "head_type"]].rename(
            columns={"head_id": "id", "head_text": "text", "head_type": "type"}),
        df[["tail_id", "tail_text", "tail_type"]].rename(
            columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"}),
    ], ignore_index=True).drop_duplicates()
    bad = e.groupby("id").size()
    bad = bad[bad > 1]
    if len(bad):
        ex = e[e.id.isin(bad.index[:5])].sort_values("id")
        raise AssertionError(f"{len(bad)} ids carry >1 (text,type) — silent merge:\n{ex}")
    print(f"[check] id injectivity ok ({len(e):,} entities, 1 (text,type) each)")


def harvest_openkim() -> dict:
    df = build_triples()
    assert_ids_injective(df)
    os.makedirs(PROC, exist_ok=True)
    stats = write_processed(df, PROC)
    print(f"[openkim] triples={stats['n_triples']} entities={stats['n_entities']} "
          f"relations={stats['n_relations']}")
    for rel, n in df["relation_id"].value_counts().items():
        print(f"    {rel:34} {n}")
    return stats


# --------------------------------------------------------------------- fetch --

_API = "https://query.openkim.org/api"
_UA = {"User-Agent": "SciKG-Transfer/1.0"}
# site-global cache-buster in https://openkim.org/files/<ts>/<short-id>/<file>
_FILES_TS = "1759075555"
_LICENSE_NAMES = ["LICENSE", "LICENSE.CDDL", "LICENSE.LGPL", "LICENSE.GPL",
                  "LICENSE.MIT", "LICENSE.APACHE", "LICENSE.MPL", "LICENSE.BSD",
                  "LICENSE.txt", "LICENSE.md", "COPYING"]

_FIELDS = {
    "mo": {"short-id": 1, "extended-id": 1, "kimcode": 1, "title": 1, "species": 1,
           "potential-type": 1, "model-driver": 1, "publication-year": 1,
           "kim-api-version": 1, "source-citations": 1, "kimid-prefix": 1,
           "kimid-version": 1, "maintainer-id": 1, "content-origin": 1, "doi": 1,
           "simulator-name": 1, "latest": 1, "developer": 1},
    "sm": {"short-id": 1, "extended-id": 1, "title": 1, "species": 1, "potential-type": 1,
           "publication-year": 1, "simulator-name": 1, "source-citations": 1,
           "kimid-prefix": 1, "doi": 1, "developer": 1, "run-compatibility": 1},
    "md": {"short-id": 1, "extended-id": 1, "title": 1, "publication-year": 1,
           "kim-api-version": 1, "source-citations": 1, "kimid-prefix": 1, "doi": 1,
           "developer": 1},
    "te": {"short-id": 1, "extended-id": 1, "title": 1, "species": 1, "test-driver": 1,
           "publication-year": 1, "matching-models": 1, "kimid-prefix": 1, "doi": 1,
           "driver.properties": 1, "simulator-name": 1, "properties": 1},
    "td": {"short-id": 1, "extended-id": 1, "title": 1, "properties": 1,
           "publication-year": 1, "kimid-prefix": 1, "doi": 1, "simulator-name": 1},
    "vc": {"short-id": 1, "extended-id": 1, "title": 1, "properties": 1,
           "publication-year": 1, "kimid-prefix": 1, "doi": 1, "simulator-name": 1,
           "description": 1},
    "tr": {"uuid": 1, "test": 1, "model": 1, "runner.short-id": 1,
           "subject.short-id": 1, "created_on": 1, "latest": 1},
    "vr": {"uuid": 1, "verification-check": 1, "model": 1, "runner.short-id": 1,
           "subject.short-id": 1, "created_on": 1, "latest": 1},
    "er": {"uuid": 1, "runner.short-id": 1, "subject.short-id": 1,
           "runner.kimid-typecode": 1, "subject.kimid-typecode": 1, "latest": 1},
}


def fetch_raw() -> None:
    """Populate data/raw/openkim/ (~150 MB of JSON). Idempotent: skips what exists."""
    import hashlib
    import time
    import urllib.error
    import urllib.parse
    import urllib.request
    import concurrent.futures as cf

    os.makedirs(RAW, exist_ok=True)

    def post(payload, timeout=900):
        data = urllib.parse.urlencode(payload).encode()
        req = urllib.request.Request(_API, data=data, headers=_UA)
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    return json.load(r)
            except Exception as ex:
                print(f"   retry {attempt}: {ex}", flush=True)
                time.sleep(5 * (attempt + 1))
        raise SystemExit("openkim query API unreachable")

    for name, fields in _FIELDS.items():
        out = os.path.join(RAW, name + ".json")
        if os.path.exists(out):
            print("skip", name)
            continue
        print("fetch", name, flush=True)
        d = post({"query": json.dumps({"type": name}),
                  "fields": json.dumps(fields), "limit": "0"})
        json.dump(d, open(out, "w"))
        print(f"  {name}: {len(d)} records", flush=True)

    # graded verification verdicts live in the property-instance database, NOT in
    # the object metadata: a `vr` object carries no vc-grade.
    out = os.path.join(RAW, "vr_data.json")
    if not os.path.exists(out):
        print("fetch vr_data (property instances)", flush=True)
        d = post({"database": "data",
                  "query": json.dumps({"meta.type": "vr"}),
                  "fields": json.dumps({"meta.uuid": 1, "meta.runner.short-id": 1,
                                        "meta.subject.short-id": 1, "property-id": 1,
                                        "vc-name": 1, "vc-grade": 1,
                                        "vc-grade-basis": 1, "vc-category": 1}),
                  "limit": "0"})
        json.dump(d, open(out, "w"))
        print(f"  vr_data: {len(d)} records", flush=True)

    # per-item LICENSE files -- there is NO license field in the API, so the only
    # way to screen items is to read each item's own LICENSE file.
    out = os.path.join(RAW, "licenses_full.json")
    if os.path.exists(out):
        print("skip licenses_full")
        return
    items = sorted({(t, x["short-id"])
                    for t in ("mo", "sm", "md", "td", "vc")
                    for x in _load(t)})
    print(f"fetch licenses for {len(items)} items", flush=True)

    def probe(item):
        t, sid = item
        for nm in _LICENSE_NAMES:
            url = f"https://openkim.org/files/{_FILES_TS}/{sid}/{nm}"
            for attempt in range(5):
                try:
                    body = urllib.request.urlopen(
                        urllib.request.Request(url, headers=_UA), timeout=45).read()
                    return f"{t}/{sid}", {"file": nm,
                                          "sha1": hashlib.sha1(body).hexdigest(),
                                          "bytes": len(body),
                                          "text": body.decode("utf8", "replace")}
                except urllib.error.HTTPError as e:
                    if e.code == 404:
                        break                      # that name does not exist; try next
                    time.sleep(2 * (attempt + 1))  # 503 -> back off, retry SAME name
                except Exception:
                    time.sleep(2 * (attempt + 1))
            else:
                return f"{t}/{sid}", {"file": None, "error": "exhausted-retries"}
        return f"{t}/{sid}", {"file": None}

    done = {}
    with cf.ThreadPoolExecutor(4) as ex:   # >4 threads gets 503-throttled
        for i, (k, v) in enumerate(ex.map(probe, items), 1):
            done[k] = v
            if i % 250 == 0:
                print(f"  {i}/{len(items)}", flush=True)
    json.dump(done, open(out, "w"))
    print(f"  licenses_full: {len(done)} items")


if __name__ == "__main__":
    if "--fetch" in sys.argv:
        fetch_raw()
    else:
        harvest_openkim()
