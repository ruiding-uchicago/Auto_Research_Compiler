"""Phase 0 harvest -- openFDA device 510(k) clearances KG (id="fda510k").

Source
------
Bulk     : https://download.open.fda.gov/device/510k/device-510k-0001-of-0001.json.zip
Manifest : https://api.fda.gov/download.json  (results.device.510k)
API      : https://api.fda.gov/device/510k.json  (same records, paged)
Landing  : https://open.fda.gov/apis/device/510k/
Scale    : 175,559 premarket-notification (510k) submissions, export_date 2026-07-22.
Retrieved: 2026-07-22
Domain   : medical-device regulatory science.

License (VERIFIED, read from the payload's own meta block and the manifest)
--------------------------------------------------------------------------
    results.device.510k ... and  meta.license == "https://open.fda.gov/license/"
openFDA's stated policy at that URL: "The data is in the public domain ... published
under Creative Commons CC0 1.0 Universal dedication." -> CC0-1.0, redistribution of
derived data permitted. The meta.disclaimer (unvalidated data, do not use for medical
decisions) is a warranty disclaimer, not a redistribution restriction.

GMDN OMITTED (deliberate license carve-out)
-------------------------------------------
The GMDN (Global Medical Device Nomenclature) Agency's terms forbid redistribution of
GMDN term text/codes. This 510(k) export does NOT contain any gmdn field (verified: no
key matching /gmdn/i in either the top-level records or the nested openfda block), so
nothing GMDN-derived is emitted. No other openFDA endpoint is joined in.

What the triples encode (all categorical -- no continuous values, no binning)
-----------------------------------------------------------------------------
Each record is one 510(k) submission. Five relation types:

  k:<knumber>       --concerns_device-->        device:<slug(device_name)>      (Submission->Device)
  k:<knumber>       --submitted_by-->           applicant:<slug(applicant)>     (Submission->Organization... typed Class? no: Applicant)
  device:<slug>     --has_product_code-->       class:productcode/<code>        (Device->Class)   [deduped device<->code]
  k:<knumber>       --has_decision-->           class:decision/<code>           (Submission->Class)
  k:<knumber>       --in_advisory_committee-->  class:committee/<slug(desc)>    (Submission->Class)

Modelling decisions
-------------------
* IDs: k_number is the unique submission key (verified 175,559 distinct / 175,559 rows).
  device / applicant nodes are slugged surface strings, so trade-name and company-name
  spelling variants deliberately merge (normalization), exactly as usgs_mrds merges
  mineral-name variants. This is intended de-duplication, not fabrication.
* has_product_code is anchored on the DEVICE, not the submission (per target schema), so
  it is emitted once per distinct (device, product_code) pair -- deduped -- with one
  representative k_number as provenance.
* Decision node keyed on the granular FDA decision_code (11 distinct values: SESE, SN,
  SESK, DENG, SESU, SEKD, ST, SESD, SESP, PT, SI); tail_text is the FDA-supplied
  decision_description VERBATIM (decision_code->description is 1:1 in the data). Six
  low-frequency codes carry FDA's own description "Unknown"; that string is copied from
  the source, never invented -- the code distinction is preserved in the id.
* Committee node keyed on advisory_committee_description (100% populated, human-readable:
  Cardiovascular, Orthopedic, ...). Records whose committee description is "Unknown"
  (4,664 rows, blank committee code) assert NO committee edge -- an uninformative value is
  skipped, exactly as fars skips Not-Reported/Unknown weather & light codes.
* product_code blank on 1,441 rows -> no has_product_code edge for those (device/decision/
  applicant/committee edges still emitted).
* All values are categorical. No continuous quantities exist in the target schema, so
  there is NO binning and NO measurement reification -- decision/committee/product-code
  are unconditional attributes of a submission, not condition-dependent measurements.

Provenance / year / doi
-----------------------
provenance = "fda510k#<k_number>" (submission-anchored edges) or the representative
             k_number for a deduped device<->code edge.
year       = calendar year parsed from decision_date (YYYY-MM-DD, 100% present).
doi        = "" -- the 510(k) database is not issued with a DOI.

Size
----
Full conversion is ~0.8M triples, comfortably under the ~2M per-KG cap, so NO subsampling
is applied -- every one of the 175,559 submissions is converted in full.

Additive contract: writes only under data/{raw,processed}/fda510k/.

Run:
    python -m data_pipeline.harvest_fda510k
"""
from __future__ import annotations

import json
import os
import re
import zipfile

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "fda510k")
PROC = os.path.join(DATA_ROOT, "processed", "fda510k")

_ZIP_URL = ("https://download.open.fda.gov/device/510k/"
            "device-510k-0001-of-0001.json.zip")
_ZIP = os.path.join(RAW, "device-510k-0001-of-0001.json.zip")
_JSON = os.path.join(RAW, "device-510k-0001-of-0001.json")

SOURCE_DOMAIN = "fda510k"
DATASET_DOI = ""            # the 510(k) database is not issued with a DOI
TRIPLE_CAP = 2_000_000      # corpus per-KG cap (not reached: full conversion ~0.8M)

COLS = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi"]

RELATIONS = {
    "concerns_device": "concerns device",
    "submitted_by": "submitted by",
    "has_product_code": "has product code",
    "has_decision": "has decision",
    "in_advisory_committee": "in advisory committee",
}

# ---------------------------------------------------------------- normalisation
_WS = re.compile(r"\s+")
_IDBAD = re.compile(r"[^a-z0-9_\-.]+")


def _clean(s) -> str:
    """Human-readable surface form: strip, collapse internal whitespace."""
    return _WS.sub(" ", str(s or "").strip())


def _slug(s: str) -> str:
    """Deterministic id suffix: lowercase, whitespace -> '_', drop junk chars."""
    s = _clean(s).lower()
    s = _WS.sub("_", s)
    s = _IDBAD.sub("_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return s


# ---------------------------------------------------------------- download
def _ensure_raw() -> None:
    os.makedirs(RAW, exist_ok=True)
    if not os.path.exists(_JSON):
        if not os.path.exists(_ZIP):
            import urllib.request
            print(f"[fda510k] downloading {_ZIP_URL}")
            urllib.request.urlretrieve(_ZIP_URL, _ZIP)
        with zipfile.ZipFile(_ZIP) as z:
            z.extractall(RAW)
    assert os.path.exists(_JSON), "510k json missing after extract"


# ---------------------------------------------------------------- build
def harvest_fda510k() -> pd.DataFrame:
    _ensure_raw()
    with open(_JSON) as f:
        payload = json.load(f)

    lic = payload.get("meta", {}).get("license", "")
    print(f"[fda510k] meta.license = {lic!r}")
    # hard guard: never emit anything GMDN-derived
    recs = payload["results"]
    assert not any("gmdn" in k.lower()
                   for r in recs[:2000]
                   for k in list(r.keys()) + list(r.get("openfda", {}).keys())), \
        "GMDN field present -- must be omitted per GMDN Agency terms"
    print(f"[fda510k] loaded {len(recs):,} 510(k) submissions")

    ent_text: dict[str, str] = {}
    ent_type: dict[str, str] = {}

    def ent(eid: str, text: str, etype: str) -> str:
        if eid not in ent_text:
            ent_text[eid] = text
            ent_type[eid] = etype
        return eid

    rows: list[tuple] = []
    dev_code_seen: set[tuple[str, str]] = set()   # dedupe device<->product_code

    def emit(h, r, t, prov, year):
        rows.append((h, r, t, ent_text[h], RELATIONS[r], ent_text[t],
                     ent_type[h], ent_type[t], SOURCE_DOMAIN, prov, year,
                     DATASET_DOI))

    for rec in recs:
        kn = _clean(rec.get("k_number", ""))
        if not kn:
            continue
        prov = f"fda510k#{kn}"
        dd = str(rec.get("decision_date", ""))
        m = re.match(r"^(\d{4})-\d\d-\d\d", dd)
        year = int(m.group(1)) if m else pd.NA

        k_id = ent(f"k:{kn}", f"510(k) {kn}", "Submission")

        # 1. submission --concerns_device--> device
        dn = _clean(rec.get("device_name", ""))
        dev_id = None
        if dn and _slug(dn):
            dev_id = ent(f"device:{_slug(dn)}", dn, "Device")
            emit(k_id, "concerns_device", dev_id, prov, year)

        # 2. submission --submitted_by--> applicant
        ap = _clean(rec.get("applicant", ""))
        if ap and _slug(ap):
            ap_id = ent(f"applicant:{_slug(ap)}", ap, "Applicant")
            emit(k_id, "submitted_by", ap_id, prov, year)

        # 3. device --has_product_code--> product code   (deduped)
        pc = _clean(rec.get("product_code", "")).upper()
        if dev_id and pc and _slug(pc):
            code_id = ent(f"class:productcode/{_slug(pc)}", pc, "Class")
            if (dev_id, code_id) not in dev_code_seen:
                dev_code_seen.add((dev_id, code_id))
                emit(dev_id, "has_product_code", code_id, prov, year)

        # 4. submission --has_decision--> decision (keyed on granular decision_code)
        dc = _clean(rec.get("decision_code", "")).upper()
        if dc and _slug(dc):
            desc = _clean(rec.get("decision_description", "")) or dc
            dec_id = ent(f"class:decision/{_slug(dc)}", desc, "Class")
            emit(k_id, "has_decision", dec_id, prov, year)

        # 5. submission --in_advisory_committee--> committee (skip Unknown)
        cdesc = _clean(rec.get("advisory_committee_description", ""))
        if cdesc and cdesc.lower() != "unknown" and _slug(cdesc):
            com_id = ent(f"class:committee/{_slug(cdesc)}", cdesc, "Class")
            emit(k_id, "in_advisory_committee", com_id, prov, year)

    t = pd.DataFrame(rows, columns=COLS)
    t["year"] = t["year"].astype("Int64")

    before = len(t)
    t = t[t.head_id != t.tail_id]
    t = t.drop_duplicates().reset_index(drop=True)
    if len(t) != before:
        print(f"[fda510k] dropped {before - len(t):,} self-loop/duplicate rows")

    assert len(t) <= TRIPLE_CAP, f"{len(t)} exceeds cap {TRIPLE_CAP}"

    # ---- side files -------------------------------------------------------
    used = set(t.head_id) | set(t.tail_id)
    ents = pd.DataFrame([(e, ent_text[e], ent_type[e]) for e in sorted(used)],
                        columns=["id", "text", "type"])
    rels = pd.DataFrame(sorted(RELATIONS.items()),
                        columns=["relation_id", "relation_text"])
    rels = rels[rels.relation_id.isin(set(t.relation_id))].reset_index(drop=True)

    os.makedirs(PROC, exist_ok=True)
    t.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    print(f"[fda510k] {len(t):,} triples | {len(ents):,} entities | "
          f"{len(rels)} relations")
    print("  triples by relation:")
    for r, n in t.relation_id.value_counts().items():
        print(f"    {r:24s} {n:,}")
    print("  entities by type:")
    for ty, n in ents["type"].value_counts().items():
        print(f"    {ty:12s} {n:,}")
    yn = int(t["year"].notna().sum())
    print(f"  year populated on {yn:,}/{len(t):,} triples "
          f"({100*yn/len(t):.0f}%); doi='' (no DOI)")
    return t


if __name__ == "__main__":
    harvest_fda510k()
