"""Phase 0 harvest — fatigue database of complex metallic alloys (fatigue_cma).

Source
------
"Fatigue database of complex metallic alloys"
Zhang, Yuheng & Xu, Xin (2022). Scientific Data.

    figshare article  10.6084/m9.figshare.23007362.v2
    URL               https://figshare.com/articles/dataset/23007362
    retrieved_at      2026-07-22

License (VERIFIED)
------------------
CC BY 4.0. Verified from the figshare REST API:
    GET https://api.figshare.com/v2/articles/23007362
    → license.name = "CC BY 4.0"
    → license.url  = "https://creativecommons.org/licenses/by/4.0/"

Download (~7.7 MB):

    mkdir -p data/raw/fatigue_cma
    curl -L -o data/raw/fatigue_cma/FatigueData-CMA2022.json \\
        "https://ndownloader.figshare.com/files/41461437"

Dataset description
-------------------
272 curated fatigue datasets from 115 peer-reviewed papers on two material
families: metallic glasses (MG) and multi-principal element alloys (MPEA /
high-entropy alloys).  Three experiment types are present:

  sn  : stress–life (S-N) curves — 163 datasets, 1 492 individual specimens
  en  : strain–life (ε-N) curves —  26 datasets,   237 individual specimens
  dadn: crack-growth-rate curves  —  83 datasets, 167 348 curve points
        (treated as trajectory data per harvest conventions §5; only dataset-level
         metadata is harvested, not individual curve points)

KG design
---------
Three entity tiers:

  1. MATERIAL (mat:)   — per unique alloy name; carries mat_type + element edges
  2. SPECIMEN (samp:)  — per individual data point in sn/en datasets; the main
                         entity of interest
  3. MEASUREMENT EVENT (meas:) — per da/dN dataset; dataset-level summary only

Specimen relations:
  (samp) -[made_of_alloy]-----------> (mat)
  (samp) -[tested_under]------------> (class:condition/...)   [R + T combined]
  (samp) -[has_fatigue_life_bin]----> (bin:fatigue_life_...)
  (samp) -[has_stress_amplitude_bin]> (bin:stress_amplitude_...) [sn only]
  (samp) -[has_strain_amplitude_bin]> (bin:strain_amplitude_...) [en only]
  (samp) -[is_runout]-------------->> (class:runout_yes/no)
  (samp) -[has_fatigue_test_type]---> (class:fat_type_...)
  (samp) -[reported_in]-------------> (pub:...)

Material relations:
  (mat) -[has_material_class]-------> (class:material_type_...)
  (mat) -[contains_element]---------> (elem:...)

Measurement-event relations (da/dN datasets only):
  (mat) -[has_crack_growth_test]----> (meas:cg_...)
  (meas) -[tested_under]-----------> (class:condition/...)
  (meas) -[has_fatigue_test_type]--> (class:fat_type_...)
  (meas) -[reported_in]-----------> (pub:...)

Binning (harvest conventions §3)
-------------------------
Fatigue life (cycles) — physically-meaningful decade boundaries, aligned with
the data quartiles (Q25=10k, Q50=71k, Q75=920k):
  bin:fatigue_life_lt1e4_cycles      < 1×10^4 cycles
  bin:fatigue_life_1e4_1e5_cycles    1×10^4 – 1×10^5 cycles
  bin:fatigue_life_1e5_1e6_cycles    1×10^5 – 1×10^6 cycles
  bin:fatigue_life_gt1e6_cycles      ≥ 1×10^6 cycles

Stress amplitude (MPa) — quartile edges (Q25≈251 MPa, Q50≈380 MPa, Q75≈541 MPa):
  bin:stress_amplitude_lt250_mpa     < 250 MPa
  bin:stress_amplitude_250_380_mpa   250 – 380 MPa
  bin:stress_amplitude_380_540_mpa   380 – 540 MPa
  bin:stress_amplitude_gt540_mpa     ≥ 540 MPa

Strain amplitude (mm/mm) — quartile edges (Q25≈0.0025, Q50≈0.0048, Q75≈0.0070):
  bin:strain_amplitude_lt0p0025      < 0.0025 mm/mm
  bin:strain_amplitude_0p0025_0p0048 0.0025 – 0.0048 mm/mm
  bin:strain_amplitude_0p0048_0p0070 0.0048 – 0.0070 mm/mm
  bin:strain_amplitude_gt0p0070      ≥ 0.0070 mm/mm

Lineage audit
-------------
primary_doi         : 10.6084/m9.figshare.23007362
upstream_dataset_ids: none (primary experimental compilation)
generation_process  : EXPERIMENTAL, curated from 115 peer-reviewed papers
                      (digitized S-N / ε-N / da/dN curves)
extraction_pipeline : own parser (harvest_fatigue_cma.py)
retrieved_at        : 2026-07-22

Orthogonality note
------------------
- hea KG      : composition + phase + mechanical properties (DFT+exp), no cyclic
                 fatigue; alloy overlap limited to HEA/MPEA family
- mc_creep KG : time-dependent rupture (creep), NOT cyclic fatigue

Run:
    python -m data_pipeline.harvest_fatigue_cma
"""
from __future__ import annotations

import json
import math
import os
import re

import pandas as pd

from data_pipeline.schema import COLUMNS, write_processed

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "fatigue_cma")
PROC = os.path.join(DATA_ROOT, "processed", "fatigue_cma")
JSON_FILE = os.path.join(RAW, "FatigueData-CMA2022.json")

SOURCE_DOMAIN = "fatigue_cma"
DATASET_DOI = "10.6084/m9.figshare.23007362"
DATASET_YEAR = "2022"

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _norm(s: str) -> str:
    """Lowercase id slug: remove spaces, collapse to alnum+.-_/+"""
    s = str(s).strip().lower()
    s = re.sub(r"\s+", "_", s)
    s = re.sub(r"[^a-z0-9_.+/\-]", "", s)
    return s


def _num(v) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if f != f else f


def _txt(v) -> str | None:
    if v is None:
        return None
    s = str(v).strip()
    return None if s in ("", "nan", "none", "na", "null") else s


# ---------------------------------------------------------------------------
# binning
# ---------------------------------------------------------------------------

def _fatigue_life_bin(cycles: float) -> tuple[str, str]:
    """Decades-aligned quartile bins for fatigue life (cycles)."""
    if cycles < 1e4:
        return "bin:fatigue_life_lt1e4_cycles", "< 10k cycles"
    elif cycles < 1e5:
        return "bin:fatigue_life_1e4_1e5_cycles", "10k–100k cycles"
    elif cycles < 1e6:
        return "bin:fatigue_life_1e5_1e6_cycles", "100k–1M cycles"
    else:
        return "bin:fatigue_life_gt1e6_cycles", "≥ 1M cycles"


def _stress_amp_bin(mpa: float) -> tuple[str, str]:
    """Quartile-edge bins for stress amplitude (MPa).
    Quartile edges from data: Q25≈251 MPa, Q50≈380 MPa, Q75≈541 MPa.
    """
    if mpa < 250.0:
        return "bin:stress_amplitude_lt250_mpa", "< 250 MPa"
    elif mpa < 380.0:
        return "bin:stress_amplitude_250_380_mpa", "250–380 MPa"
    elif mpa < 540.0:
        return "bin:stress_amplitude_380_540_mpa", "380–540 MPa"
    else:
        return "bin:stress_amplitude_gt540_mpa", "≥ 540 MPa"


def _strain_amp_bin(mm_mm: float) -> tuple[str, str]:
    """Quartile-edge bins for strain amplitude (mm/mm).
    Quartile edges from data: Q25≈0.0025, Q50≈0.0048, Q75≈0.0070.
    """
    if mm_mm < 0.0025:
        return "bin:strain_amplitude_lt0p0025", "< 0.0025 mm/mm"
    elif mm_mm < 0.0048:
        return "bin:strain_amplitude_0p0025_0p0048", "0.0025–0.0048 mm/mm"
    elif mm_mm < 0.0070:
        return "bin:strain_amplitude_0p0048_0p0070", "0.0048–0.0070 mm/mm"
    else:
        return "bin:strain_amplitude_gt0p0070", "≥ 0.0070 mm/mm"


# ---------------------------------------------------------------------------
# build
# ---------------------------------------------------------------------------

def _r_slug(r: float) -> str:
    """Stress ratio slug: -1.0→rm1p0, 0.1→r0p1, etc."""
    s = f"{r:.2f}".replace("-", "m").replace(".", "p")
    return f"r{s}"


def _t_slug(t: float) -> str:
    """Temperature slug: -196→tm196c, 25→t25c."""
    s = f"{int(round(t))}".replace("-", "m")
    return f"t{s}c"


def _condition_id(r_vals: list, t_vals: list) -> tuple[str, str]:
    """Combined condition id and text for stress ratio + temperature."""
    r_part = "_".join(_r_slug(r) for r in sorted(set(r_vals))) if r_vals else "runknown"
    t_part = "_".join(_t_slug(t) for t in sorted(set(t_vals))) if t_vals else "tunknown"
    cid = f"class:condition/{r_part}_{t_part}"
    # human text
    r_text = ",".join(f"R={r:g}" for r in sorted(set(r_vals))) if r_vals else "R=?"
    t_text = ",".join(f"{int(round(t))}°C" for t in sorted(set(t_vals))) if t_vals else "T=?"
    return cid, f"{r_text} {t_text}"


def _pub_id(meta: dict, art_idx: int) -> tuple[str, str]:
    doi = _txt(meta.get("doi", ""))
    if doi:
        return f"pub:{_norm(doi)}", doi
    return f"pub:fatigue_cma_article_{art_idx:03d}", meta.get("title", f"article {art_idx}")[:200]


def _mat_id(mat_name: str) -> str:
    return "mat:" + _norm(mat_name) if mat_name else "mat:unknown"


def _emit(rows: list, head_id: str, head_text: str, head_type: str,
          rel_id: str, rel_text: str,
          tail_id: str, tail_text: str, tail_type: str,
          prov: str, year: str, doi: str) -> None:
    rows.append((head_id, rel_id, tail_id,
                 head_text, rel_text, tail_text,
                 head_type, tail_type,
                 SOURCE_DOMAIN, prov, year, doi))


def build_triples(data: dict) -> pd.DataFrame:
    articles = data["fatiguedata_cma2022"]["articles"]
    rows: list[tuple] = []

    seen_mat: set[str] = set()       # mat_id → emitted alloy-level edges

    for ai, art in enumerate(articles):
        meta = art["metadata"]
        art_year = str(meta.get("year", "")) if meta.get("year") else ""
        art_doi = _txt(meta.get("doi", "")) or ""
        art_title = str(meta.get("title", f"article {ai}"))[:300]
        pub_id, pub_text = _pub_id(meta, ai)
        prov_base = f"fatigue_cma#art{ai:03d}"

        for di, ds in enumerate(art["scidata"]["datasets"]):
            fat = ds.get("fatigue", {})
            mats = ds.get("materials", {})
            test = ds.get("testing", {})
            fdata_type = fat.get("fdata_type", "")
            fat_data = fat.get("fat_data", [])

            mat_name = _txt(mats.get("mat_name", "")) or "unknown"
            mat_type = _txt(mats.get("mat_type", "")) or "unknown"
            mid = _mat_id(mat_name)
            prov_ds = f"{prov_base}_ds{di:02d}"

            # -- material-level edges (once per unique alloy) ---------
            if mid not in seen_mat:
                seen_mat.add(mid)
                type_cls = "class:material_type_" + _norm(mat_type)
                _emit(rows, mid, mat_name, "Material",
                      "has_material_class", "has material class",
                      type_cls, mat_type.replace("_", " "), "Class",
                      prov_ds, art_year, art_doi)

                comp = mats.get("composition", [])
                for item in comp:
                    if isinstance(item, list) and len(item) >= 2:
                        el = _txt(str(item[0]))
                        if not el:
                            continue
                        _emit(rows, mid, mat_name, "Material",
                              "contains_element", "contains element",
                              "elem:" + el.lower(), el, "Element",
                              prov_ds, art_year, art_doi)

            # condition node
            r_vals = [r for r in test.get("fat_r", []) if r is not None]
            t_vals = [t for t in test.get("fat_temp", []) if t is not None]
            cond_id, cond_text = _condition_id(r_vals, t_vals)

            # fat_type class
            fat_type_raw = _txt(test.get("fat_type", "")) or "unspecified"
            fat_type_cls = "class:fat_type_" + _norm(fat_type_raw)

            # -- S-N specimens (one entity per data point) ------------
            if fdata_type == "sn":
                for pi, pt in enumerate(fat_data):
                    if not isinstance(pt, (list, tuple)) or len(pt) < 2:
                        continue
                    life_raw = _num(pt[0])
                    stress_raw = _num(pt[1])
                    if life_raw is None or stress_raw is None:
                        continue
                    if life_raw <= 0 or stress_raw <= 0:
                        continue

                    sid = f"samp:sn_{ai:03d}_{di:02d}_{pi:04d}"
                    stext = f"{mat_name} S-N specimen ({stress_raw:.1f} MPa)"
                    prov = f"{prov_ds}_sn{pi:04d}"

                    # runout flag
                    runout = len(pt) >= 3 and _num(pt[2]) == 1.0
                    runout_cls = "class:runout_yes" if runout else "class:runout_no"
                    runout_text = "runout (did not fail)" if runout else "failure"

                    _emit(rows, sid, stext, "Specimen",
                          "made_of_alloy", "made of alloy",
                          mid, mat_name, "Material",
                          prov, art_year, art_doi)
                    _emit(rows, sid, stext, "Specimen",
                          "tested_under", "tested under",
                          cond_id, cond_text, "Condition",
                          prov, art_year, art_doi)
                    _emit(rows, sid, stext, "Specimen",
                          "has_fatigue_test_type", "has fatigue test type",
                          fat_type_cls, fat_type_raw, "Class",
                          prov, art_year, art_doi)
                    _emit(rows, sid, stext, "Specimen",
                          "is_runout", "is runout",
                          runout_cls, runout_text, "Class",
                          prov, art_year, art_doi)

                    life_bin_id, life_bin_text = _fatigue_life_bin(life_raw)
                    _emit(rows, sid, stext, "Specimen",
                          "has_fatigue_life_bin", "has fatigue life bin",
                          life_bin_id, life_bin_text, "Bin",
                          prov, art_year, art_doi)

                    stress_bin_id, stress_bin_text = _stress_amp_bin(stress_raw)
                    _emit(rows, sid, stext, "Specimen",
                          "has_stress_amplitude_bin", "has stress amplitude bin",
                          stress_bin_id, stress_bin_text, "Bin",
                          prov, art_year, art_doi)

                    _emit(rows, sid, stext, "Specimen",
                          "reported_in", "reported in",
                          pub_id, pub_text, "Publication",
                          prov, art_year, art_doi)

            # -- E-N specimens (strain-life) ---------------------------
            elif fdata_type == "en":
                for pi, pt in enumerate(fat_data):
                    if not isinstance(pt, (list, tuple)) or len(pt) < 2:
                        continue
                    life_raw = _num(pt[0])
                    strain_raw = _num(pt[1])
                    if life_raw is None or strain_raw is None:
                        continue
                    if life_raw <= 0 or strain_raw <= 0:
                        continue

                    sid = f"samp:en_{ai:03d}_{di:02d}_{pi:04d}"
                    stext = f"{mat_name} ε-N specimen ({strain_raw:.4f} mm/mm)"
                    prov = f"{prov_ds}_en{pi:04d}"

                    runout = len(pt) >= 3 and _num(pt[2]) == 1.0
                    runout_cls = "class:runout_yes" if runout else "class:runout_no"
                    runout_text = "runout (did not fail)" if runout else "failure"

                    _emit(rows, sid, stext, "Specimen",
                          "made_of_alloy", "made of alloy",
                          mid, mat_name, "Material",
                          prov, art_year, art_doi)
                    _emit(rows, sid, stext, "Specimen",
                          "tested_under", "tested under",
                          cond_id, cond_text, "Condition",
                          prov, art_year, art_doi)
                    _emit(rows, sid, stext, "Specimen",
                          "has_fatigue_test_type", "has fatigue test type",
                          fat_type_cls, fat_type_raw, "Class",
                          prov, art_year, art_doi)
                    _emit(rows, sid, stext, "Specimen",
                          "is_runout", "is runout",
                          runout_cls, runout_text, "Class",
                          prov, art_year, art_doi)

                    life_bin_id, life_bin_text = _fatigue_life_bin(life_raw)
                    _emit(rows, sid, stext, "Specimen",
                          "has_fatigue_life_bin", "has fatigue life bin",
                          life_bin_id, life_bin_text, "Bin",
                          prov, art_year, art_doi)

                    strain_bin_id, strain_bin_text = _strain_amp_bin(strain_raw)
                    _emit(rows, sid, stext, "Specimen",
                          "has_strain_amplitude_bin", "has strain amplitude bin",
                          strain_bin_id, strain_bin_text, "Bin",
                          prov, art_year, art_doi)

                    _emit(rows, sid, stext, "Specimen",
                          "reported_in", "reported in",
                          pub_id, pub_text, "Publication",
                          prov, art_year, art_doi)

            # -- da/dN datasets — dataset-level metadata only ---------
            # Individual crack-propagation curve points are NOT harvested
            # (trajectory data per harvest conventions §5; emitting per-point triples
            # would create 167k near-duplicate edges for a single da/dN curve).
            elif fdata_type == "dadn":
                meas_id = f"meas:cg_{ai:03d}_{di:02d}"
                meas_text = f"{mat_name} crack-growth-rate dataset"
                prov = f"{prov_ds}_dadn"

                _emit(rows, mid, mat_name, "Material",
                      "has_crack_growth_test", "has crack growth test",
                      meas_id, meas_text, "Measurement",
                      prov, art_year, art_doi)
                _emit(rows, meas_id, meas_text, "Measurement",
                      "tested_under", "tested under",
                      cond_id, cond_text, "Condition",
                      prov, art_year, art_doi)
                _emit(rows, meas_id, meas_text, "Measurement",
                      "has_fatigue_test_type", "has fatigue test type",
                      fat_type_cls, fat_type_raw, "Class",
                      prov, art_year, art_doi)
                _emit(rows, meas_id, meas_text, "Measurement",
                      "reported_in", "reported in",
                      pub_id, pub_text, "Publication",
                      prov, art_year, art_doi)

    df = pd.DataFrame(rows, columns=COLUMNS + ["year", "doi"])
    # dedup on (h, r, t) — same fact from the same provenance record can appear once
    df = df.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    # no self-loops
    df = df[df.head_id != df.tail_id].reset_index(drop=True)
    return df


def harvest_fatigue_cma() -> dict:
    if not os.path.exists(JSON_FILE):
        raise SystemExit(
            f"missing {JSON_FILE}\n"
            "Download with:\n"
            "  mkdir -p data/raw/fatigue_cma\n"
            "  curl -L -o data/raw/fatigue_cma/FatigueData-CMA2022.json \\\n"
            "    'https://ndownloader.figshare.com/files/41461437'"
        )

    print(f"[fatigue_cma] loading {JSON_FILE} ...")
    with open(JSON_FILE) as f:
        data = json.load(f)

    articles = data["fatiguedata_cma2022"]["articles"]
    print(f"[fatigue_cma] {len(articles)} articles loaded")

    df = build_triples(data)
    os.makedirs(PROC, exist_ok=True)
    stats = write_processed(df, PROC)

    print(f"[fatigue_cma] triples={stats['n_triples']:,}  "
          f"entities={stats['n_entities']:,}  "
          f"relations={stats['n_relations']}")
    print("relation breakdown:")
    for rel, n in df["relation_id"].value_counts().items():
        print(f"    {rel:40s} {n:6,}")
    print("entity types:")
    ent = pd.concat([
        df[["head_id", "head_type"]].rename(columns={"head_id": "id", "head_type": "type"}),
        df[["tail_id", "tail_type"]].rename(columns={"tail_id": "id", "tail_type": "type"}),
    ], ignore_index=True).drop_duplicates(subset=["id"])
    for tp, n in ent["type"].value_counts().items():
        print(f"    {tp:30s} {n:6,}")
    return stats


if __name__ == "__main__":
    harvest_fatigue_cma()
