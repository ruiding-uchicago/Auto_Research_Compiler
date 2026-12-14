"""Phase 0 harvest -- high-throughput piezoelectric tensors (id="mdf_piezo").

CAMPAIGN IDENTITY
-----------------
    MDF source_id : piezoelectric_tensor_v1.1
    primary_doi   : 10.18126/p280-xrvg
    title         : "A database to enable discovery and design of piezoelectric
                     materials"
    paper_doi     : 10.1038/sdata.2015.53  (de Jong, Chen, Geerlings, Asta,
                    Persson -- Sci. Data 2, 150053 (2015)); carried per-row in
                    the file's own `Paper citation` column.
    generation    : HT-DFT -- DFPT Born charges and piezoelectric tensors for
                    non-centrosymmetric compounds.
    retrieved_at  : 2026-07-18
    upstream_dataset_ids : Materials Project (mp-* keys and input structures).

Distinct from `mdf_elastic` (10.18126/9fg1-528u, paper 10.1038/sdata.2015.9):
same first author, different paper, different DOI, different tensor, different
screening set (this one is restricted to the 941 non-centrosymmetric compounds
that can be piezoelectric at all).  Not a split.

LICENSE (read from the dataset's MDF Search record)
------------------------------------------------------
    content.dc.rightsList == [{"rights": "CC-BY 4.0"}]  => CC-BY-4.0.

RAW FILE
--------
    https://data.materialsdatafacility.org/foundry/piezoelectric_tensor_v1.1/Dataset_piezoelectric_tensor_v1.csv
    941 compounds.  The raw `piezoelectric_tensor` column is not emitted; its
    scalar figure of merit `eij_max` is.  `v_max` is the Cartesian direction of
    the maximum longitudinal response -- a 3-vector, not a relation, so it is
    also dropped rather than fabricated into pseudo-entities.

The dedicated `space_group` / `point_group` COLUMNS are used; no structural
metadata is read out of any CIF text (see `harvest_mdf_dielectric.py` for the
stripped-`P 1` finding that motivates this rule).

CRYSTALLOGRAPHIC POINT GROUP IS THE INTERESTING RELATION HERE
--------------------------------------------------------------
Piezoelectricity is symmetry-forbidden in centrosymmetric crystals, so the point
group is not decoration -- it is the selection rule that decides whether the
property can be non-zero.  It is emitted as a first-class edge:

    mat:mp_22925 --has_point_group-->            class:point_group_43m
    mat:mp_22925 --has_space_group-->            class:space_group_216
    mat:mp_22925 --has_chemical_formula-->       formula:agi
    mat:mp_22925 --contains_element-->           elem:ag, elem:i
    mat:mp_22925 --has_cell_volume_bin-->        bin:cell_volume_...
    mat:mp_22925 --has_measurement-->            meas:piezo_mp_22925_eijmax
    meas:...     --measures_property-->          class:max_piezoelectric_modulus
    meas:...     --computed_with_method-->       class:dfpt
    meas:...     --has_value_bin-->              bin:max_piezoelectric_modulus_...

The single measurement is still reified rather than flattened to
`has_eij_max_bin`, because the value is method-dependent (DFPT, clamped-ion) and
the corpus needs that condition to be comparable with other piezoelectric
sources later.

BINNING: `eij_max` (C/m^2) gets physically meaningful brackets -- 0.1 / 0.25 /
0.5 / 1 / 2 / 5 C/m^2 spans "negligible" to "better than PZT".  Cell volume gets
quantiles over this KG's own distribution.

Run:
    python -m data_pipeline.harvest_mdf_piezo
"""
from __future__ import annotations

import math
import os
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

import pandas as pd

from data_pipeline._mdf_common import (KG, PHASE0, Binner, elements_of,
                                       formula_slug, fetch,
                                       hm_slug, slug, to_float)

KG_ID = "mdf_piezo"
DOI = "10.18126/p280-xrvg"
PAPER_DOI = "10.1038/sdata.2015.53"
YEAR = 2015
REL_PATH = ("foundry/piezoelectric_tensor_v1.1/"
            "Dataset_piezoelectric_tensor_v1.csv")
RAW = os.path.join(DATA_ROOT, "raw", KG_ID, "Dataset_piezoelectric_tensor_v1.csv")


def harvest() -> None:
    fetch(REL_PATH, RAW)
    df = pd.read_csv(RAW, encoding="utf-8-sig")
    print(f"[{KG_ID}] {len(df):,} compounds")

    edges = {
        "max_piezoelectric_modulus": (
            [0, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0, math.inf],
            "c_m2", "C/m^2"),
        "cell_volume": (Binner.quantile_edges(
            [to_float(v) for v in df["volume"]], n=6), "ang3", "A^3"),
    }
    b = Binner(edges)
    kg = KG(KG_ID, doi=DOI, year=YEAR)

    for _idx, row in df.iterrows():
        mpid = str(row.get("material_id") or "").strip()
        formula = str(row.get("formula") or "").strip()
        if not mpid or not formula:
            continue
        m_id, m_txt = f"mat:{slug(mpid)}", mpid
        prov = f"{KG_ID}#{mpid}"

        kg.add(m_id, m_txt, "Material",
               "has_chemical_formula", "has chemical formula",
               f"formula:{formula_slug(formula)}", formula, "Formula", prov,
               doi=PAPER_DOI)
        for el in elements_of(formula):
            kg.add(m_id, m_txt, "Material",
                   "contains_element", "contains element",
                   f"elem:{el.lower()}", el, "Element", prov, doi=PAPER_DOI)

        sg = to_float(row.get("space_group"))
        if sg is not None:
            n = int(sg)
            kg.add(m_id, m_txt, "Material", "has_space_group", "has space group",
                   f"class:space_group_{n}", f"space group {n}", "Class", prov,
                   doi=PAPER_DOI)

        pg = str(row.get("point_group") or "").strip()
        if pg and pg.lower() != "nan":
            kg.add(m_id, m_txt, "Material",
                   "has_point_group", "has point group",
                   f"class:point_group_{hm_slug(pg)}", f"point group {pg}",
                   "Class", prov, doi=PAPER_DOI)

        hit = b("cell_volume", row.get("volume"))
        if hit:
            kg.add(m_id, m_txt, "Material",
                   "has_cell_volume_bin", "has cell volume bin",
                   hit[0], hit[1], "Bin", prov, doi=PAPER_DOI)

        hit = b("max_piezoelectric_modulus", row.get("eij_max"))
        if hit:
            ev_id = f"meas:piezo_{slug(mpid)}_eijmax"
            ev_txt = f"maximum piezoelectric modulus of {mpid}"
            kg.add(m_id, m_txt, "Material",
                   "has_measurement", "has measurement",
                   ev_id, ev_txt, "Measurement", prov, doi=PAPER_DOI)
            kg.add(ev_id, ev_txt, "Measurement",
                   "measures_property", "measures property",
                   "class:max_piezoelectric_modulus",
                   "maximum piezoelectric modulus", "Class", prov,
                   doi=PAPER_DOI)
            kg.add(ev_id, ev_txt, "Measurement",
                   "computed_with_method", "computed with method",
                   "class:dfpt", "density functional perturbation theory",
                   "Class", prov, doi=PAPER_DOI)
            kg.add(ev_id, ev_txt, "Measurement",
                   "has_value_bin", "has value bin",
                   hit[0], hit[1], "Bin", prov, doi=PAPER_DOI)

    kg.write()


if __name__ == "__main__":
    harvest()
