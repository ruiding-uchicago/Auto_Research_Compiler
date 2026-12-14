"""Phase 0 — CORR-DATA (NACE-NIST Corrosion Data Program) harvest.

Source
------
NIST public data: https://opendata.nist.gov/1851/CORR-DATA_Database.zip
Dataset DOI:      10.18434/M3TH4R  (CORR-DATA Database)
Provenance:       NACE-NIST Corrosion Data Program, 1982-1997; 24,721 records
                  extracted from >250 source documents.

The zip contains a single flat table (CORR-DATA_Database.csv, 24,721 rows x 15
cols) plus a codebook (columnDefinitions.txt) and an about file.  Each row is
ONE corrosion observation: a `Material` (alloy) observed in an `Environment`
(a potentially corrosive medium) under stated `Concentration` / `Temperature`,
yielding a corrosion `Rate`/`Rating` and (optionally) a `Localized Attack`
morphology.  Materials carry a `Material Group` / `Material Family` taxonomy and
a `UNS` designation.

KG model
--------
Corrosion behaviour is a property of the (material, environment, condition)
TUPLE, not of a material alone — the same alloy is "Resistant" in one medium and
"Poor" in another.  So each record is reified as an Observation node that ties
the shared real-world entities together:

  Observation  -[observed_material]->      Material            (always)
  Observation  -[observed_in_environment]-> Environment        (always)
  Observation  -[has_corrosion_rate]->      CorrosionClass     (Value; if rated)
  Observation  -[at_temperature]->          TemperatureClass   (Value; if given)
  Observation  -[at_concentration]->        ConcentrationClass (Value; if given)
  Observation  -[shows_localized_attack]->  LocalizedAttack    (if given)

Plus deduped material-level entity->entity edges (the codebook taxonomy and the
hint's headline (alloy)-[corrodes_in]->(environment) relation):

  Material -[corrodes_in]->         Environment          (deduped pair)
  Material -[belongs_to_group]->    MaterialGroup
  Material -[belongs_to_family]->   MaterialFamily
  Material -[has_uns_designation]-> UNS

Rate binning uses the codebook's own resistance thresholds (letter ratings A/B/C/D
map directly; numeric mm/yr values are binned with the same inch/yr cutoffs).

Provenance / year / doi
-----------------------
provenance = "corrdata#<row-index>" for observation-anchored edges (the source
record); "corrdata#material/<mat>" for deduped material-level edges.
doi        = "10.18434/M3TH4R" (the real dataset DOI; applies to every record).
year       = a 19xx/20xx published year parsed from the `Reference` string when
             one is unambiguously present, else "" (no fabrication).

Additive contract
-----------------
Writes ONLY under data/processed/corrdata/ and data/raw/corrdata/.  Caches
the download and reuses it on retry.

Run:
    python -m data_pipeline.harvest_corrdata
"""
from __future__ import annotations

import os
import re
import zipfile

import pandas as pd

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "corrdata")
PROC = os.path.join(DATA_ROOT, "processed", "corrdata")

_ZIP_URL = "https://opendata.nist.gov/1851/CORR-DATA_Database.zip"
_ZIP = os.path.join(RAW, "CORR-DATA_Database.zip")
_CSV = os.path.join(RAW, "CORR-DATA_Database.csv")

SOURCE_DOMAIN = "corrdata"
DATASET_DOI = "10.18434/M3TH4R"

# ---------------------------------------------------------------------------
# Download (cached, reused on retry)
# ---------------------------------------------------------------------------
def _ensure_raw() -> None:
    os.makedirs(RAW, exist_ok=True)
    if not os.path.exists(_ZIP):
        import urllib.request
        print(f"[corrdata] downloading {_ZIP_URL}")
        urllib.request.urlretrieve(_ZIP_URL, _ZIP)
    if not os.path.exists(_CSV):
        with zipfile.ZipFile(_ZIP) as z:
            z.extractall(RAW)
    assert os.path.exists(_CSV), "CORR-DATA_Database.csv missing after extract"


# ---------------------------------------------------------------------------
# Normalisation helpers
# ---------------------------------------------------------------------------
_WS = re.compile(r"\s+")


def _norm(s: str) -> str:
    """Normalise text for an id suffix: lowercase, strip, collapse whitespace."""
    return _WS.sub(" ", (s or "").strip().lower())


def _clean(s: str) -> str:
    """Human-readable text: strip + collapse whitespace, keep original case."""
    return _WS.sub(" ", (s or "").strip())


def _mid_number(s: str) -> float | None:
    """Extract a representative float from a value that may be a range/expr.

    Handles "149", "200-400" (midpoint), "0.05 max", "<0.002", "2 max".
    Returns None if no number is parseable.
    """
    if not s:
        return None
    nums = re.findall(r"-?\d+(?:\.\d+)?", s.replace(",", ""))
    if not nums:
        return None
    vals = [float(n) for n in nums]
    # a hyphenated range like "200-400" splits into two positive numbers
    if re.search(r"\d\s*-\s*\d", s):
        return sum(vals[:2]) / 2.0
    return vals[0]


# ---------------------------------------------------------------------------
# Value binning (codebook-driven)
# ---------------------------------------------------------------------------
# Codebook resistance thresholds (inches/year):
#   A Resistant  < 0.002 in/yr   (= 0.0508 mm/yr)
#   B Good       < 0.020 in/yr   (= 0.508  mm/yr)
#   C Questionable 0.020-0.050    (= 0.508-1.27 mm/yr)
#   D Poor       > 0.050 in/yr   (= 1.27   mm/yr)
_LETTER_TO_CLASS = {
    "a": ("resistant", "Resistant (< 0.002 in/yr)"),
    "b": ("good", "Good (< 0.020 in/yr)"),
    "c": ("questionable", "Questionable (0.020-0.050 in/yr)"),
    "d": ("poor", "Poor (> 0.050 in/yr)"),
}


def _corrosion_class(rate_mm: str) -> tuple[str, str] | None:
    """Map a 'Rate (mm/yr) or Rating' cell to (class_key, class_text)."""
    raw = (rate_mm or "").strip()
    if not raw:
        return None
    low = raw.lower()
    m = re.match(r"\s*([abcd])\b", low)  # letter rating, e.g. "A (Resistant)"
    if m:
        return _LETTER_TO_CLASS[m.group(1)]
    v = _mid_number(raw)  # numeric mm/yr -> same codebook cutoffs
    if v is None:
        return None
    if v < 0.0508:
        return _LETTER_TO_CLASS["a"]
    if v < 0.508:
        return _LETTER_TO_CLASS["b"]
    if v <= 1.27:
        return _LETTER_TO_CLASS["c"]
    return _LETTER_TO_CLASS["d"]


def _temperature_class(tc: str) -> tuple[str, str] | None:
    raw = (tc or "").strip()
    if not raw:
        return None
    low = raw.lower()
    if "boil" in low:
        return ("boiling", "Boiling")
    if "room" in low or "ambient" in low:
        return ("ambient", "Ambient / room")
    v = _mid_number(raw)
    if v is None:
        return None
    if v < 20:
        return ("cold", "Cold (< 20 C)")
    if v < 40:
        return ("ambient", "Ambient / room")
    if v < 100:
        return ("warm", "Warm (40-100 C)")
    if v < 200:
        return ("hot", "Hot (100-200 C)")
    return ("very-hot", "Very hot (> 200 C)")


def _concentration_class(cc: str) -> tuple[str, str] | None:
    raw = (cc or "").strip()
    if not raw:
        return None
    low = raw.lower()
    for kw, key, text in (
        ("saturat", "saturated", "Saturated"),
        ("concentrat", "concentrated", "Concentrated"),
        ("anhydr", "anhydrous", "Anhydrous"),
        ("fused", "fused", "Fused"),
        ("pure", "pure", "Pure"),
    ):
        if kw in low:
            return (key, text)
    if low == "all":
        return ("all", "All concentrations")
    v = _mid_number(raw)
    if v is None:
        return None
    if v < 5:
        return ("dilute", "Dilute (< 5%)")
    if v < 25:
        return ("low", "Low (5-25%)")
    if v < 50:
        return ("medium", "Medium (25-50%)")
    if v < 75:
        return ("high", "High (50-75%)")
    return ("concentrated", "Concentrated (> 75%)")


_YEAR = re.compile(r"\b(19\d{2}|20\d{2})\b")
# Sane publication window for the CORR-DATA source corpus. The regex above can
# match citation-parse artifacts (e.g. a page/volume token like "2091"); anything
# outside this window is not a real publication year and is blanked (never
# fabricated, never a nonsensical future year). Upper bound = current year.
_YEAR_MIN = 1900
_YEAR_MAX = 2026


def _year_from_ref(ref: str) -> str:
    """Return the latest plausible 19xx/20xx year in the reference string, else ''.

    Only years in [_YEAR_MIN, _YEAR_MAX] are accepted; out-of-window matches
    (parse artifacts such as an impossible future year) are discarded.
    """
    yrs = [y for y in _YEAR.findall(ref or "") if _YEAR_MIN <= int(y) <= _YEAR_MAX]
    return max(yrs) if yrs else ""


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def harvest_corrdata() -> pd.DataFrame:
    _ensure_raw()
    df = pd.read_csv(_CSV, dtype=str, keep_default_na=False)
    assert len(df) > 0, "CORR-DATA csv is empty"

    COLS = [
        "head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi",
    ]
    rows: list[dict] = []
    ent_type: dict[str, str] = {}   # id -> type
    ent_text: dict[str, str] = {}   # id -> text
    rel_text: dict[str, str] = {}   # relation_id -> relation_text

    # dedup sets for material-level entity->entity edges
    seen_corrodes: set[tuple[str, str]] = set()
    seen_group: set[tuple[str, str]] = set()
    seen_family: set[tuple[str, str]] = set()
    seen_uns: set[tuple[str, str]] = set()

    def ent(prefix: str, text: str, etype: str) -> str | None:
        text = _clean(text)
        if not text:
            return None
        eid = f"{prefix}:{_norm(text)}"
        ent_type.setdefault(eid, etype)
        ent_text.setdefault(eid, text)
        return eid

    def add(h, r, t, rtext, htype, ttype, prov, year):
        rel_text.setdefault(r, rtext)
        rows.append(dict(
            head_id=h, relation_id=r, tail_id=t,
            head_text=ent_text[h], relation_text=rtext, tail_text=ent_text[t],
            head_type=htype, tail_type=ttype,
            source_domain=SOURCE_DOMAIN, provenance=prov,
            year=year, doi=DATASET_DOI,
        ))

    for i, rec in df.iterrows():
        rid = f"corrdata#{i}"
        year = _year_from_ref(rec["Reference"])

        mat = ent("mat", rec["Material"], "Material")
        env = ent("env", rec["Environment"], "Environment")
        if mat is None or env is None:
            continue  # a record with no material or environment is unusable

        # observation node reifies this record's condition-specific facts
        obs = f"obs:corrdata-{i}"
        ent_type.setdefault(obs, "Observation")
        ent_text.setdefault(obs, f"CORR-DATA observation {i}")

        add(obs, "observed_material", mat, "observed material",
            "Observation", "Material", rid, year)
        add(obs, "observed_in_environment", env, "observed in environment",
            "Observation", "Environment", rid, year)

        # corrosion rate / rating (prefer mm/yr col, fall back to mils/yr)
        cc = _corrosion_class(rec["Rate (mm/yr) or Rating"]) \
            or _corrosion_class(rec["Rate (mils/yr) or Rating"])
        if cc:
            key, txt = cc
            tid = ent("corrclass", txt, "Value")
            # keep a stable short id from the class key, not the long text
            tid = f"corrclass:{key}"
            ent_type.setdefault(tid, "Value")
            ent_text.setdefault(tid, txt)
            add(obs, "has_corrosion_rate", tid, "has corrosion rate",
                "Observation", "Value", rid, year)

        tcl = _temperature_class(rec["Temperature (deg C)"])
        if tcl:
            key, txt = tcl
            tid = f"tempclass:{key}"
            ent_type.setdefault(tid, "Value")
            ent_text.setdefault(tid, txt)
            add(obs, "at_temperature", tid, "at temperature",
                "Observation", "Value", rid, year)

        ncl = _concentration_class(rec["Concentration (Vol %)"])
        if ncl:
            key, txt = ncl
            tid = f"concclass:{key}"
            ent_type.setdefault(tid, "Value")
            ent_text.setdefault(tid, txt)
            add(obs, "at_concentration", tid, "at concentration",
                "Observation", "Value", rid, year)

        atk = ent("attack", rec["Localized Attack"], "LocalizedAttack")
        if atk:
            add(obs, "shows_localized_attack", atk, "shows localized attack",
                "Observation", "LocalizedAttack", rid, year)

        # ---- deduped material-level entity->entity edges ----
        mprov = f"corrdata#material/{_norm(rec['Material'])}"
        if (mat, env) not in seen_corrodes:
            seen_corrodes.add((mat, env))
            add(mat, "corrodes_in", env, "corrodes in",
                "Material", "Environment", rid, "")

        grp = ent("grp", rec["Material Group"], "MaterialGroup")
        if grp and (mat, grp) not in seen_group:
            seen_group.add((mat, grp))
            add(mat, "belongs_to_group", grp, "belongs to group",
                "Material", "MaterialGroup", mprov, "")

        fam = ent("fam", rec["Material Family"], "MaterialFamily")
        if fam and (mat, fam) not in seen_family:
            seen_family.add((mat, fam))
            add(mat, "belongs_to_family", fam, "belongs to family",
                "Material", "MaterialFamily", mprov, "")

        uns = ent("uns", rec["UNS"], "UNS")
        if uns and (mat, uns) not in seen_uns:
            seen_uns.add((mat, uns))
            add(mat, "has_uns_designation", uns, "has UNS designation",
                "Material", "UNS", mprov, "")

    triples = pd.DataFrame(rows, columns=COLS)

    # ---- entities.tsv / relations.tsv ----
    ents = pd.DataFrame(
        [(eid, ent_text[eid], ent_type[eid]) for eid in ent_type],
        columns=["id", "text", "type"],
    )
    # keep only entities that actually appear in triples
    used = set(triples["head_id"]) | set(triples["tail_id"])
    ents = ents[ents["id"].isin(used)].reset_index(drop=True)

    rels = pd.DataFrame(
        sorted(rel_text.items()), columns=["relation_id", "relation_text"]
    )

    # ---- write ----
    os.makedirs(PROC, exist_ok=True)
    triples.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    # ---- report ----
    yr_n = (triples["year"].str.len() > 0).sum()
    print(f"[corrdata] {len(triples)} triples | {len(ents)} entities | "
          f"{len(rels)} relations")
    print(f"  records processed: {len(df)}")
    print("  triples by relation:")
    for r, n in triples["relation_id"].value_counts().items():
        print(f"    {r:28s} {n}")
    print("  entities by type:")
    for t, n in ents["type"].value_counts().items():
        print(f"    {t:20s} {n}")
    print(f"  year populated on {yr_n} triples ({100*yr_n/len(triples):.0f}%); "
          f"doi = {DATASET_DOI} on all")
    return triples


if __name__ == "__main__":
    harvest_corrdata()
