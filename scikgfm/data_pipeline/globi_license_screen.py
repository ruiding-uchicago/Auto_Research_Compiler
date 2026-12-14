"""GloBI per-upstream-dataset LICENSE SCREEN (harvest conventions §6).

GloBI aggregates 451 independently-licensed upstream datasets and its
`datasets.tsv.gz` ships a SINGLE column (`namespace`) -- there is NO license column.
The GloBI *aggregate* is CC-BY-4.0, but that cannot launder a CC-BY-NC or CC-BY-ND
upstream contribution.  So we resolve each namespace's own declared license and keep
ONLY the namespaces whose license is on the permitted-license list of harvest conventions section 6.

Where the license actually lives
-------------------------------
GitHub-hosted namespaces ("<org>/<repo>", 437 of 451) are probed on three independent
routes, ALL of them on raw.githubusercontent.com (never api.github.com -- see
`github_globi_json` for why the API silently ruins this screen):
  1. `globi.json` at the repo root -- GloBI's own dataset descriptor, key "license"
     or the British "licence".
  2. a Zenodo deposition referenced from that descriptor -- many GloBI mirrors are thin
     wrappers around a Zenodo archive that carries the real license metadata.
  3. a LICENSE / LICENCE / COPYING file at the repo root, matched on its text.
ChecklistBank namespaces ("urn:lsid:checklistbank.org:dataset:<key>", 14 of 451) resolve
against https://api.checklistbank.org/dataset/<key>, field "license".

All routes are consulted and then combined (see `resolve`): any NonCommercial or
NoDerivatives signal excludes outright, otherwise the most specific permitted signal
wins.  Anything left unresolved is EXCLUDED -- fail closed.

    python data_pipeline/globi_license_screen.py
writes data/raw/globi/namespace_licenses.tsv  (namespace, license_raw, verdict, evidence)
"""
from __future__ import annotations

import concurrent.futures as cf
import gzip
import json
import os
import re
import urllib.request

_HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(os.path.dirname(_HERE), "raw", "globi")
OUT = os.path.join(RAW, "namespace_licenses.tsv")

UA = {"User-Agent": "KGFM-harvest/1.0"}

# harvest conventions §6 permitted: CC0, CC-BY, public domain, MIT, Apache-2.0.
# CC-BY-SA is allowed-but-flagged. NC / ND / unresolvable => excluded.
PERMITTED = "permitted"
SHAREALIKE = "permitted_sharealike"
EXCLUDED = "excluded"


def classify(raw: str) -> tuple[str, str]:
    """-> (verdict, normalized license string).  Fail-closed."""
    if not raw or str(raw).strip().lower() in ("other-open", "other", "notspecified"):
        return EXCLUDED, "unresolved"
    s = re.sub(r"\s+", " ", str(raw)).strip()
    low = s.lower()
    # kill NC / ND first -- they must never be rescued by a later CC-BY match
    if re.search(r"\bnc\b|noncommercial|non-commercial", low):
        return EXCLUDED, s
    if re.search(r"\bnd\b|noderiv|no-deriv", low):
        return EXCLUDED, s
    if "cc0" in low or "publicdomain/zero" in low or "zero/1.0" in low:
        return PERMITTED, "CC0-1.0"
    if "publicdomain/mark" in low or low in ("public domain", "pd"):
        return PERMITTED, "public-domain"
    if re.search(r"by-sa|attribution.share", low):
        return SHAREALIKE, "CC-BY-SA"
    if re.search(r"\bby\b|licenses/by/|attribution", low) and "creativecommons" in low:
        return PERMITTED, "CC-BY"
    if re.search(r"^cc[- ]?by([- ]?4|[- ]?3|[- ]?2)?", low) or low.startswith("cc by"):
        return PERMITTED, "CC-BY"
    if "mit" == low or "mit license" in low:
        return PERMITTED, "MIT"
    if "apache" in low and "2" in low:
        return PERMITTED, "Apache-2.0"
    return EXCLUDED, s


def get(url: str, timeout: int = 25) -> bytes | None:
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except Exception:
        return None


LICENSE_FILES = ["LICENSE", "LICENSE.md", "LICENSE.txt", "LICENCE", "LICENCE.md",
                 "COPYING", "license.txt"]

# Recognisable license bodies, checked against a repo LICENSE file's text.
_TEXT_SIGNS = [
    (r"CC0 1\.0|Creative Commons Zero|publicdomain/zero", "CC0-1.0"),
    (r"Attribution[- ]NonCommercial|creativecommons\.org/licenses/by-nc", "CC-BY-NC"),
    (r"Attribution[- ]NoDerivat|creativecommons\.org/licenses/by-nd", "CC-BY-ND"),
    (r"Attribution[- ]ShareAlike|creativecommons\.org/licenses/by-sa", "CC-BY-SA"),
    (r"creativecommons\.org/licenses/by/4\.0|Creative Commons Attribution 4\.0", "CC-BY-4.0"),
    (r"MIT License", "MIT"),
    (r"Apache License[\s\S]{0,80}Version 2\.0", "Apache-2.0"),
    (r"GNU GENERAL PUBLIC LICENSE", "GPL"),
]


def github_globi_json(ns: str) -> tuple[str, str]:
    """The GloBI dataset descriptor, where GloBI itself expects the license.

    NB: we deliberately never call api.github.com -- unauthenticated it allows 60
    requests/hour, so across 451 namespaces the quota dies after ~13% of the list and
    silently turns "rate-limited" into "unlicensed", making the screen look far
    stricter than it is.  raw.githubusercontent.com has no such limit here.
    """
    for ref in ("HEAD", "master", "main"):
        b = get(f"https://raw.githubusercontent.com/{ns}/{ref}/globi.json")
        if not b:
            continue
        try:
            d = json.loads(b.decode("utf-8", "replace"))
        except Exception:
            return "", ""
        if isinstance(d, dict):
            for k in ("license", "licence", "licenseURL", "licenseUrl", "rights",
                      "dcterms:license", "dc:rights"):
                if d.get(k):
                    return str(d[k]), f"globi.json@{ref}:{k}"
        return "", ""
    return "", ""


def github_zenodo(ns: str) -> tuple[str, str]:
    """Several GloBI mirrors are thin wrappers around a Zenodo archive; the Zenodo
    record carries the machine-readable license the wrapper repo lacks."""
    for ref in ("HEAD", "master", "main"):
        b = get(f"https://raw.githubusercontent.com/{ns}/{ref}/globi.json")
        if not b:
            continue
        txt = b.decode("utf-8", "replace")
        m = (re.search(r"zenodo\.org/records?/(\d+)", txt)
             or re.search(r"zenodo\.org/api/records/(\d+)", txt)
             or re.search(r"10\.5281/zenodo\.(\d+)", txt))
        if not m:
            return "", ""
        zb = get(f"https://zenodo.org/api/records/{m.group(1)}")
        if not zb:
            return "", ""
        try:
            zd = json.loads(zb.decode("utf-8", "replace"))
            lic = (zd.get("metadata", {}).get("license") or {})
            lic = lic.get("id") or lic.get("identifier") or ""
            if lic:
                return str(lic), f"zenodo:{m.group(1)}:metadata.license.id"
        except Exception:
            pass
        return "", ""
    return "", ""


def github_license_file(ns: str) -> tuple[str, str]:
    """A LICENSE file committed at the repo root, matched on its text."""
    for fn in LICENSE_FILES:
        b = get(f"https://raw.githubusercontent.com/{ns}/HEAD/{fn}")
        if not b:
            continue
        txt = b.decode("utf-8", "replace")[:6000]
        for pat, name in _TEXT_SIGNS:
            if re.search(pat, txt, re.I):
                return name, f"repo:{fn}"
        return "unrecognized-license-file", f"repo:{fn}"
    return "", ""


def resolve_checklistbank(ns: str) -> tuple[str, str]:
    key = ns.rsplit(":", 1)[-1]
    b = get(f"https://api.checklistbank.org/dataset/{key}")
    if b:
        try:
            d = json.loads(b.decode("utf-8", "replace"))
            if d.get("license"):
                return str(d["license"]), "checklistbank-api:license"
        except Exception:
            pass
    return "", "unresolved"


def resolve(ns: str) -> tuple[str, str, str, str]:
    """Collect ALL available evidence, then decide -- never first-match-wins.

    An earlier revision short-circuited on the first route that answered, which let a
    vague Zenodo `other-open` id override a repo LICENSE that plainly said MIT, and the
    dataset was excluded for the wrong reason.  Now: any single NC/ND signal excludes
    (restrictions are contagious), otherwise the most specific permitted signal wins.
    """
    if ns.startswith("urn:lsid:checklistbank"):
        cands = [resolve_checklistbank(ns)]
    else:
        cands = [c for c in (github_globi_json(ns), github_zenodo(ns),
                             github_license_file(ns)) if c[0]]
    if not cands:
        return ns, "", EXCLUDED, "unresolved|unresolved"

    graded = [(classify(raw)[0], classify(raw)[1], raw, ev) for raw, ev in cands]
    # Only a genuine DATA restriction poisons the verdict.  A GPL LICENSE file is a
    # CODE license and says nothing about the records; letting it veto a globi.json
    # that plainly says CC0 would exclude datasets for a reason that isn't real.
    for verdict, norm, raw, ev in graded:
        if re.search(r"\bnc\b|noncommercial|non-commercial|\bnd\b|noderiv|no-deriv",
                     str(norm).lower()):
            return ns, raw, EXCLUDED, f"{ev}|{norm}"
    for want in (PERMITTED, SHAREALIKE):
        for verdict, norm, raw, ev in graded:
            if verdict == want:
                return ns, raw, want, f"{ev}|{norm}"
    return ns, cands[0][0], EXCLUDED, f"{cands[0][1]}|unresolved"


def main() -> None:
    with gzip.open(os.path.join(RAW, "datasets.tsv.gz"), "rt") as fh:
        ns_list = [l.strip() for l in fh][1:]
    ns_list = [n for n in ns_list if n]
    print(f"[screen] resolving licenses for {len(ns_list)} GloBI upstream datasets")

    rows = []
    with cf.ThreadPoolExecutor(max_workers=12) as ex:
        for i, r in enumerate(ex.map(resolve, ns_list), 1):
            rows.append(r)
            if i % 50 == 0:
                print(f"  ... {i}/{len(ns_list)}")

    with open(OUT, "w") as fh:
        fh.write("namespace\tlicense_raw\tverdict\tevidence\n")
        for ns, raw, v, ev in sorted(rows):
            fh.write(f"{ns}\t{raw}\t{v}\t{ev}\n")

    from collections import Counter
    print("[screen] verdicts:", Counter(r[2] for r in rows))
    print("[screen] wrote", OUT)


if __name__ == "__main__":
    main()
