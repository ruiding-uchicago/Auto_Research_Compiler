"""Phase 0 harvest -- high-throughput dielectric / optical constants
(id="mdf_dielectric").

CAMPAIGN IDENTITY
-----------------
    MDF source_id : dielectric_constant_v1.1
    primary_doi   : 10.18126/racd-go9m
    title         : "High-throughput screening of inorganic compounds for the
                     discovery of novel dielectric and optical materials"
    paper_doi     : 10.1038/sdata.2016.134  (Petousis, Mrdjenovich, Ballouz, Liu,
                    Winston, Chen, Bystrom, Sun, Chrzan, Asta, Persson, Reed --
                    Sci. Data 4, 160134 (2017)); carried per-row in the file's own
                    `Paper citation` column.
    generation    : HT-DFT -- DFPT electronic and ionic dielectric tensors.
    retrieved_at  : 2026-07-18
    upstream_dataset_ids : Materials Project (mp-* keys and input structures);
                    the dielectric tensors are this campaign's own output.

Independent of `mdf_elastic` and `mdf_piezo`: three different MDF DOIs, three
different papers, three different response tensors.  They share only the
Materials Project material vocabulary.

LICENSE (read from the dataset's MDF Search record)
------------------------------------------------------
    content.dc.rightsList == [{"rights": "CC-BY 4.0"}]  => CC-BY-4.0.

RAW FILE
--------
    https://data.materialsdatafacility.org/foundry/dielectric_constant_v1.1/Dataset_dielectric_constant_v1.csv
    1,056 compounds.

THE STRIPPED-CIF TRAP -- CHECKED, NOT ASSUMED
----------------------------------------------
This file carries a `cif` column, and EVERY structure in it is written with

    _symmetry_space_group_name_H-M          'P 1'

i.e. the symmetry was discarded when PyCifRW wrote the CIFs.  Reading the space
group out of that text would have silently stamped all 1,056 compounds as
triclinic.  This script reads the dedicated integer `space_group` column instead
and never parses the CIF, and the same rule is applied in the sibling scripts.

`e_electronic` / `e_total` are the raw 3x3 tensors and are not emitted -- a
tensor is not a relation, and its isotropic averages (`poly_electronic`,
`poly_total`) are separate columns that are.

KG MODEL -- ELECTRONIC vs TOTAL IS A CONDITION, SO IT IS REIFIED
------------------------------------------------------------------
The electronic (high-frequency, clamped-ion) and total (static, ion-relaxed)
dielectric constants are the same physical property measured under different
response conditions.  `has_electronic_dielectric_constant` would bake that
condition into the relation id, so instead:

    mat:mp_441 --has_measurement-->              meas:diel_mp_441_electronic
    meas:...   --measures_property-->            class:dielectric_constant
    meas:...   --has_response_contribution-->    class:electronic
    meas:...   --has_value_bin-->                bin:dielectric_constant_...

Unconditional facts stay plain:

    mat:mp_441 --has_chemical_formula-->         formula:rb2te
    mat:mp_441 --contains_element-->             elem:rb, elem:te
    mat:mp_441 --has_space_group-->              class:space_group_225
    mat:mp_441 --has_band_gap_bin-->             bin:band_gap_1p5_2_ev
    mat:mp_441 --has_refractive_index_bin-->     bin:refractive_index_...
    mat:mp_441 --is_ferroelectric_candidate-->   class:yes / class:no

BINNING: physical brackets for band gap (eV, standard semiconductor/insulator
boundaries), refractive index (standard optical-materials brackets) and the
dielectric constant (decade-ish); no quantiles are used in this KG.

Run:
    python -m data_pipeline.harvest_mdf_dielectric
"""
from __future__ import annotations

import math
import os
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

import pandas as pd

from data_pipeline._mdf_common import (KG, PHASE0, Binner, elements_of,
                                       formula_slug, fetch,
                                       slug, to_float)

KG_ID = "mdf_dielectric"
DOI = "10.18126/racd-go9m"
PAPER_DOI = "10.1038/sdata.2016.134"
YEAR = 2017
REL_PATH = ("foundry/dielectric_constant_v1.1/"
            "Dataset_dielectric_constant_v1.csv")
RAW = os.path.join(DATA_ROOT, "raw", KG_ID, "Dataset_dielectric_constant_v1.csv")

EDGES = {
    "dielectric_constant": ([0, 3, 5, 8, 12, 20, 40, 100, math.inf], "", ""),
    "band_gap": ([0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, math.inf], "ev", "eV"),
    "refractive_index": ([0, 1.4, 1.6, 1.8, 2.0, 2.5, 3.0, math.inf], "", ""),
    "cell_volume": ([0, 50, 100, 200, 400, 800, math.inf], "ang3", "A^3"),
}

# column -> (response-contribution slug, surface form)
_RESPONSE = {
    "poly_electronic": ("electronic", "electronic (high-frequency)"),
    "poly_total": ("total", "total (static, ion-relaxed)"),
}


def harvest() -> None:
    fetch(REL_PATH, RAW)
    df = pd.read_csv(RAW, encoding="utf-8-sig")
    print(f"[{KG_ID}] {len(df):,} compounds")
    b = Binner(EDGES)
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

        for col, prop, rid, rtxt in (
                ("band_gap", "band_gap", "has_band_gap_bin", "has band gap bin"),
                ("n", "refractive_index",
                 "has_refractive_index_bin", "has refractive index bin"),
                ("volume", "cell_volume",
                 "has_cell_volume_bin", "has cell volume bin")):
            hit = b(prop, row.get(col))
            if hit:
                kg.add(m_id, m_txt, "Material", rid, rtxt,
                       hit[0], hit[1], "Bin", prov, doi=PAPER_DOI)

        pf = str(row.get("pot_ferroelectric")).strip().lower()
        if pf in ("true", "false"):
            val = "yes" if pf == "true" else "no"
            kg.add(m_id, m_txt, "Material",
                   "is_ferroelectric_candidate", "is ferroelectric candidate",
                   f"class:{val}", val, "Class", prov, doi=PAPER_DOI)

        # ---- one reified event per response contribution -------------------
        for col, (resp, resp_txt) in _RESPONSE.items():
            hit = b("dielectric_constant", row.get(col))
            if not hit:
                continue
            ev_id = f"meas:diel_{slug(mpid)}_{resp}"
            ev_txt = f"{resp_txt} dielectric constant of {mpid}"
            kg.add(m_id, m_txt, "Material",
                   "has_measurement", "has measurement",
                   ev_id, ev_txt, "Measurement", prov, doi=PAPER_DOI)
            kg.add(ev_id, ev_txt, "Measurement",
                   "measures_property", "measures property",
                   "class:dielectric_constant", "dielectric constant", "Class",
                   prov, doi=PAPER_DOI)
            kg.add(ev_id, ev_txt, "Measurement",
                   "has_response_contribution", "has response contribution",
                   f"class:{resp}", resp_txt, "Class", prov, doi=PAPER_DOI)
            kg.add(ev_id, ev_txt, "Measurement",
                   "has_value_bin", "has value bin",
                   hit[0], hit[1], "Bin", prov, doi=PAPER_DOI)

    kg.write()


if __name__ == "__main__":
    harvest()
