"""Phase 0 harvest — creep test records of nuclear structural materials
(id="mc_creep").

Source
------
"Creep dataset from peer-reviewed literature of nuclear structural materials"
(Idaho National Laboratory / Nuclear Energy programme).

    Materials Cloud Archive record  s60kq-qg914
    https://archive.materialscloud.org/records/s60kq-qg914
    DOI (record)  10.24435/materialscloud:99-xr
    published     2026-04-28
    retrieved_at  2026-07-18

Download (~480 kB):

    mkdir -p data/raw/mc_creep
    for f in Creep_Data.csv References.csv Column_Descriptions.csv ; do
      curl -L -o data/raw/mc_creep/$f \
        "https://archive.materialscloud.org/records/s60kq-qg914/files/$f"
    done

License
-------
CC-BY-4.0.  VERIFIED from the Archive REST API record metadata,
    GET https://archive.materialscloud.org/api/records/s60kq-qg914
    metadata.rights = [{"id": "cc-by-4.0",
                        "title": {"en": "Creative Commons Attribution 4.0 International"}}]

INDEPENDENT CAMPAIGN — evidence
-------------------------------
This is an EXPERIMENTAL, text-and-table-curated dataset, and the only such
dataset in this batch: 1,413 individual creep tests on nuclear structural alloys
(A709, SA508, SA533B, SS316/316H/316L/316LN, SS304L, Inconel 600/617, Zircaloy-4)
digitised from 50 peer-reviewed papers and national-laboratory reports, each row
carrying its own reference id.  Its relation vocabulary is mechanical-testing
and time-dependent-deformation semantics — applied stress, test temperature,
rupture life, minimum creep rate, reduction of area, specimen geometry, heat
treatment — which appears nowhere else in the corpus.  Generation process:
EXPERIMENTAL, curated from literature (not simulation, not text-mined by an NLP
pipeline; the authors transcribed tables and digitised plots by hand and ship a
`Column_Descriptions.csv` documenting every field).

WHAT WAS DELIBERATELY LEFT OUT (harvest conventions section 6)
-------------------------------------------------------
The `Time (h)` / `Strain (%)` pair holds sampled points of creep CURVES.  Those
are a pure time series: triple-ifying them would emit one near-duplicate edge per
sampled point and inflate the KG with fabricated redundancy.  They are DROPPED.
Only the discrete, per-test endpoint quantities are harvested — rupture life,
minimum creep rate, strain to rupture, reduction of area — which is the
mechanical-testing analogue of the "final state only" rule.

Also dropped: free-text `Comments and Notes`, `Sample Identiefiers` (sic) and
raw specimen dimensions (length/width/thickness/fillet radius), which are
per-specimen scalars with no shared vocabulary.

KG design — reified test events (harvest conventions section 4)
---------------------------------------------------------
A creep life means nothing without the stress and temperature it was measured
at: a 316LN bar lasts 94,177 h at low stress and under an hour at high stress.
So every row becomes a test event with its conditions attached, and NOT a
`has_rupture_life_at_600C_150MPa` relation.

    (mat)-[belongs_to_alloy_group]->(class:alloy_group_<g>)
    (mat)-[contains_element]->(elem:<sym>)              wt% > 0
    (mat)-[has_major_alloying_element]->(elem:<sym>)    wt% >= 1.0

    (mat)-[has_creep_test]->(meas:creep_<n>)
    (meas)-[at_test_temperature]->(bin:test_temperature_...)
    (meas)-[at_applied_stress]->(bin:applied_stress_...)
    (meas)-[has_creep_rupture_life]->(bin:rupture_life_...)
    (meas)-[has_minimum_creep_rate]->(bin:min_creep_rate_...)
    (meas)-[has_strain_to_rupture]->(bin:...)
    (meas)-[has_reduction_of_area]->(bin:...)
    (meas)-[has_grain_size]->(bin:...)
    (meas)-[used_test_method]->(class:creep_test_uniaxial|small_punch|small_ring)
    (meas)-[used_heat_treatment]->(class:treatment_<cat>)
    (meas)-[at_treatment_temperature]->(bin:...)
    (meas)-[has_specimen_shape|has_specimen_stock|has_notch_geometry|
            has_microstructure|has_grain_morphology|
            has_test_environment]->(class:...)
    (meas)-[received_irradiation_dose]->(class:irradiation_dose_<d>)   2 rows
    (meas)-[reported_in]->(pub:ref_<n>)

`pub:` nodes carry the reference title from References.csv, so the KG records
which paper each measurement came from.  Note the edge-level `doi` column holds
the DATASET doi (10.24435/materialscloud:99-xr), never the cited paper's — the
per-row `Source` string (which for many rows literally contains the original
paper's DOI or an OSTI id) goes into `provenance`, following the same
dataset-doi/upstream-provenance split used by harvest_qmof.py.

Binning
-------
All PHYSICALLY MEANINGFUL fixed edges (creep engineering has standard scales;
quantiles fitted to whichever alloys these 50 papers happened to test would be
the wrong ruler):
  test temperature  <400 / 400-500 / 500-600 / 600-700 / 700-800 / >800 C
  applied stress    <50 / 50-100 / 100-200 / 200-300 / 300-500 / >500 MPa
  rupture life      DECADES: <10 / 10-100 / 100-1000 / 1e3-1e4 / >1e4 h
  min creep rate    DECADES: <1e-8 / 1e-8-1e-6 / 1e-6-1e-4 / 1e-4-1e-2 /
                    1e-2-1 / >1 %/h
  strain to rupture <5 / 5-15 / 15-30 / 30-50 / >50 %
  reduction of area <20 / 20-40 / 40-60 / >60 %
  grain size        <10 / 10-30 / 30-60 / 60-100 / >100 um
  treatment temp    <700 / 700-900 / 900-1100 / >1100 C

Run:
    python -m data_pipeline.harvest_mc_creep
"""
from __future__ import annotations

import os
import re

import numpy as np
import pandas as pd

from data_pipeline.schema import COLUMNS, write_processed

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "mc_creep")
PROC = os.path.join(DATA_ROOT, "processed", "mc_creep")
DATA = os.path.join(RAW, "Creep_Data.csv")
REFS = os.path.join(RAW, "References.csv")

SOURCE_DOMAIN = "mc_creep"
DOI = "10.24435/materialscloud:99-xr"
YEAR = "2026"

# "C, wt.%" -> "C"
_WT_RE = re.compile(r"^([A-Z][a-z]?),\s*wt\.%$")


def _norm(s) -> str:
    s = re.sub(r"\s+", "_", str(s).strip().lower())
    return re.sub(r"[^a-z0-9_.+/\-]", "", s)


def _num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if f != f else f


def _txt(v):
    if v is None:
        return None
    s = str(v).strip()
    return None if s == "" or s.lower() in ("nan", "none", "na") else s


def _fixed_bin(v, prop, edges, labels):
    if v is None:
        return None
    i = int(np.searchsorted(np.asarray(edges, dtype=float), v, side="right"))
    lo = "min" if i == 0 else str(edges[i - 1])
    hi = "inf" if i == len(edges) else str(edges[i])
    bid = f"{prop}_{lo}_{hi}".replace(".", "p").replace("-", "m").replace("+", "e")
    return bid, labels[i]


_TEMP = ([400, 500, 600, 700, 800],
         ["<400 C", "400-500 C", "500-600 C", "600-700 C", "700-800 C", ">800 C"])
_STRESS = ([50, 100, 200, 300, 500],
           ["<50 MPa", "50-100 MPa", "100-200 MPa", "200-300 MPa",
            "300-500 MPa", ">500 MPa"])
_LIFE = ([10, 100, 1000, 10000],
         ["<10 h", "10-100 h", "100-1000 h", "1000-10000 h", ">10000 h"])
_RATE = ([1e-8, 1e-6, 1e-4, 1e-2, 1.0],
         ["<1e-8 %/h", "1e-8 to 1e-6 %/h", "1e-6 to 1e-4 %/h",
          "1e-4 to 1e-2 %/h", "1e-2 to 1 %/h", ">1 %/h"])
_STRAIN = ([5, 15, 30, 50],
           ["<5 %", "5-15 %", "15-30 %", "30-50 %", ">50 %"])
_RA = ([20, 40, 60], ["<20 %", "20-40 %", "40-60 %", ">60 %"])
_GRAIN = ([10, 30, 60, 100],
          ["<10 um", "10-30 um", "30-60 um", "60-100 um", ">100 um"])
_TTEMP = ([700, 900, 1100], ["<700 C", "700-900 C", "900-1100 C", ">1100 C"])

# (column, relation_id, relation_text)  -- categorical conditions
_CATEGORICAL = [
    # The CSV carries the header "Creep Test Type" TWICE (pandas renames the
    # second to "...1") and they are DIFFERENT fields: the first is the test
    # geometry (Uniaxial / Small Punch / Small Ring Test), the second the
    # loading mode (Constant Stress / Constant Force).  Verified by crosstab:
    # every Small Punch row is Constant Force, every Small Ring row is Constant
    # Stress. Collapsing them into one relation would destroy both.
    ("Creep Test Type", "used_test_method", "used test method", "creep_test"),
    ("Creep Test Type.1", "has_loading_mode", "has loading mode", "loading_mode"),
    ("Treatment categories", "used_heat_treatment", "used heat treatment", "treatment"),
    ("Specimen Shape", "has_specimen_shape", "has specimen shape", "specimen_shape"),
    ("Specimen Stock Type", "has_specimen_stock", "has specimen stock", "specimen_stock"),
    ("Notch", "has_notch_geometry", "has notch geometry", "notch"),
    ("Microstructure", "has_microstructure", "has microstructure", "microstructure"),
    ("Morphology", "has_grain_morphology", "has grain morphology", "morphology"),
    ("Irradiation Dose", "received_irradiation_dose", "received irradiation dose",
     "irradiation_dose"),
]

# (column, relation_id, relation_text, bin-spec)
_NUMERIC = [
    ("Temperature of Creep Test (C)", "at_test_temperature", "at test temperature",
     "test_temperature", _TEMP),
    ("Stress (Mpa)", "at_applied_stress", "at applied stress", "applied_stress", _STRESS),
    ("Creep Rupture Life (h)", "has_creep_rupture_life", "has creep rupture life",
     "rupture_life", _LIFE),
    ("Minimum Creep Rate (%/h)", "has_minimum_creep_rate", "has minimum creep rate",
     "min_creep_rate", _RATE),
    ("Strain to Rupture (%)", "has_strain_to_rupture", "has strain to rupture",
     "strain_to_rupture", _STRAIN),
    ("Reduction of Area (%)", "has_reduction_of_area", "has reduction of area",
     "reduction_of_area", _RA),
    ("Grain size (μm)", "has_grain_size", "has grain size", "grain_size", _GRAIN),
    ("Treatment temperature, C", "at_treatment_temperature", "at treatment temperature",
     "treatment_temperature", _TTEMP),
]


def _alloy(rec) -> tuple[str, str]:
    """(id-suffix, display name) for the alloy this test was run on."""
    des = _txt(rec.get("Alloy Designation")) or "unknown_alloy"
    grade = _txt(rec.get("Alloy Grade"))
    name = f"{des}-{grade}" if grade else des
    return _norm(name), name


def build_triples(d: pd.DataFrame, refs: dict[str, str]) -> pd.DataFrame:
    rows: list[tuple] = []

    def emit(hid, htext, htype, rel, rtext, tid, ttext, ttype, prov):
        rows.append((hid, rel, tid, htext, rtext, ttext, htype, ttype,
                     SOURCE_DOMAIN, prov, YEAR, DOI))

    wt_cols = [(c, _WT_RE.match(c).group(1)) for c in d.columns if _WT_RE.match(c)]
    print(f"[load] {len(wt_cols)} composition columns: {[s for _, s in wt_cols]}")

    seen_alloy: set[str] = set()

    # NB: iterrows(), not itertuples() -- the column names here carry commas,
    # spaces, '%' and a Greek mu, all of which itertuples() would mangle into
    # positional _NN names and silently empty every lookup.
    for n, (_, row) in enumerate(d.iterrows()):
        rec = row.to_dict()
        aid_suffix, aname = _alloy(rec)
        hid = f"mat:{aid_suffix}"
        prov = f"mc_creep#{n}"
        src = _txt(rec.get("Source"))
        if src:
            prov = f"{prov}|source:{src[:160]}"
        M = "Material"

        if hid not in seen_alloy:
            seen_alloy.add(hid)
            grp = _txt(rec.get("Alloy Group"))
            if grp:
                emit(hid, aname, M, "belongs_to_alloy_group", "belongs to alloy group",
                     f"class:alloy_group_{_norm(grp)}", grp, "Class", prov)
            for col, sym in wt_cols:
                w = _num(rec.get(col))
                if w is None or w <= 0:
                    continue
                emit(hid, aname, M, "contains_element", "contains element",
                     f"elem:{_norm(sym)}", sym, "Element", prov)
                if w >= 1.0:
                    emit(hid, aname, M, "has_major_alloying_element",
                         "has major alloying element", f"elem:{_norm(sym)}", sym,
                         "Element", prov)

        ev = f"meas:creep_{n:05d}"
        temp = _num(rec.get("Temperature of Creep Test (C)"))
        stress = _num(rec.get("Stress (Mpa)"))
        evtext = (f"{aname} creep test"
                  + (f" at {stress:g} MPa" if stress is not None else "")
                  + (f", {temp:g} C" if temp is not None else ""))
        emit(hid, aname, M, "has_creep_test", "has creep test",
             ev, evtext, "Measurement", prov)

        for col, rel, rtext, prefix, spec in _NUMERIC:
            b = _fixed_bin(_num(rec.get(col)), prefix, *spec)
            if b:
                emit(ev, evtext, "Measurement", rel, rtext, f"bin:{b[0]}", b[1],
                     "Bin", prov)

        for col, rel, rtext, prefix in _CATEGORICAL:
            v = _txt(rec.get(col))
            if v:
                emit(ev, evtext, "Measurement", rel, rtext,
                     f"class:{prefix}_{_norm(v)}", v, "Class", prov)

        vac = _txt(rec.get("Vacuum"))
        if vac:
            lab = "vacuum" if vac.strip().lower() in ("yes", "y", "true") else "not_vacuum"
            emit(ev, evtext, "Measurement", "has_test_environment", "has test environment",
                 f"class:environment_{lab}", lab.replace("_", " "), "Class", prov)

        ref = _txt(rec.get("Reference"))
        if ref:
            ref = str(int(float(ref))) if re.fullmatch(r"\d+(\.0)?", ref) else ref
            title = refs.get(ref, f"reference {ref}")
            emit(ev, evtext, "Measurement", "reported_in", "reported in",
                 f"pub:ref_{_norm(ref)}", title[:300], "Publication", prov)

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


def harvest_mc_creep() -> dict:
    if not os.path.exists(DATA):
        raise SystemExit(f"missing {DATA} — see the download command in this file's docstring")
    # Row 0 of the CSV is a spanning group header ("Composition, wt.%", ...);
    # the real column names are on row 1.
    d = pd.read_csv(DATA, header=1, low_memory=False)
    refs = {}
    if os.path.exists(REFS):
        r = pd.read_csv(REFS)
        for _, rr in r.iterrows():
            k = str(rr["Reference No."]).strip()
            k = str(int(float(k))) if re.fullmatch(r"\d+(\.0)?", k) else k
            refs[k] = str(rr["Source"]).strip()
    print(f"[load] {len(d)} creep tests · {len(refs)} references")
    df = build_triples(d, refs)
    assert_ids_injective(df)
    os.makedirs(PROC, exist_ok=True)
    stats = write_processed(df, PROC)
    print(f"[mc_creep] triples={stats['n_triples']} entities={stats['n_entities']} "
          f"relations={stats['n_relations']}")
    for rel, n in df["relation_id"].value_counts().items():
        print(f"    {rel:34} {n}")
    return stats


if __name__ == "__main__":
    harvest_mc_creep()
