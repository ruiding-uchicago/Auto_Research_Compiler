"""Phase 0 harvest -- the complete elastic-tensor database (id="mdf_elastic").

CAMPAIGN IDENTITY
-----------------
    MDF source_id : elastic_tensor_v1.1
    primary_doi   : 10.18126/9fg1-528u
    title         : "Charting the complete elastic properties of inorganic
                     crystalline compounds"
    paper_doi     : 10.1038/sdata.2015.9   (de Jong, Chen, Angsten, Jain, Notestine,
                    Gamst, Sluiter, Krishna Ande, van der Zwaag, Plata, Toher,
                    Curtarolo, Ceder, Persson, Asta -- Sci. Data 2, 150009 (2015))
                    The DOI is carried per-row in the file's own `Paper citation`
                    column, so the linkage is the dataset's own claim.
    generation    : HT-DFT -- full second-order elastic tensors from finite
                    lattice distortions.
    retrieved_at  : 2026-07-18
    upstream_dataset_ids : Materials Project (the `material_id` mp-* keys and the
                    input structures).  The elastic tensors themselves are this
                    campaign's own output.

INDEPENDENCE FROM THE OTHER TWO MP-KEYED KGs IN THIS BATCH
-----------------------------------------------------------
`mdf_piezo` (10.18126/p280-xrvg, paper 10.1038/sdata.2015.53) and
`mdf_dielectric` (10.18126/racd-go9m, paper 10.1038/sdata.2016.134) are separate
MDF DOIs, separate papers and separate DFT campaigns computing different response
tensors.  They are NOT splits of one release.  What they legitimately share is
the Materials Project material vocabulary (`mat:mp_*`), which is a cross-KG
anchor, not duplicated content -- no property triple appears in more than one of
the three.

LICENSE (read from the dataset's MDF Search record)
------------------------------------------------------
    content.dc.rightsList == [{"rights": "CC-BY 4.0"}]  => CC-BY-4.0.

RAW FILE
--------
    https://data.materialsdatafacility.org/foundry/elastic_tensor_v1.1/Dataset_elastic_tensor_2015_v1.csv
    1,181 compounds.  The raw 6x6 `elastic_tensor`, `compliance_tensor` and
    `elastic_tensor_original` columns are NOT emitted: a tensor is not a
    relation, and the isotropic averages derived from it already are columns.

DO NOT TRUST THE EMBEDDED CIF.  The `cif` column in the sibling `dielectric`
release has every structure stamped `_symmetry_space_group_name_H-M 'P 1'` --
the symmetry was stripped when the CIFs were written.  This KG therefore takes
the space group from the dedicated integer `space_group` column and never parses
structural metadata out of the CIF text.

KG MODEL -- AVERAGING SCHEME IS A CONDITION, SO MODULI ARE REIFIED
--------------------------------------------------------------------
Reuss, Voigt and Voigt-Reuss-Hill are three averaging schemes for the SAME
physical quantity.  `has_shear_modulus_voigt` / `has_shear_modulus_reuss` would
bake the condition into the relation id, which the harvest conventions sec. 4 forbids:

    mat:mp_2741 --has_measurement-->         meas:elastic_mp_2741_g_vrh
    meas:...    --measures_property-->       class:shear_modulus
    meas:...    --used_averaging_scheme-->   class:voigt_reuss_hill
    meas:...    --has_value_bin-->           bin:shear_modulus_50_100_gpa

Quantities that have no averaging-scheme condition stay as plain triples:

    mat:mp_2741 --has_chemical_formula-->        formula:al2o3
    mat:mp_2741 --contains_element-->            elem:al, elem:o
    mat:mp_2741 --has_space_group-->             class:space_group_167
    mat:mp_2741 --has_cell_volume_bin-->         bin:cell_volume_...
    mat:mp_2741 --has_poisson_ratio_bin-->       bin:poisson_ratio_...
    mat:mp_2741 --has_elastic_anisotropy_bin-->  bin:elastic_anisotropy_...

BINNING: physically meaningful brackets for the moduli (decade-ish GPa steps
spanning soft molecular crystals to diamond) and for Poisson's ratio (the
thermodynamically allowed -1..0.5 window); quantiles for cell volume and for the
universal anisotropy index, which have no standard bracketing.  Stated in the
report as required.

Run:
    python -m data_pipeline.harvest_mdf_elastic
"""
from __future__ import annotations

import math
import os
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

import pandas as pd

from data_pipeline._mdf_common import (KG, PHASE0, Binner, elements_of,
                                       formula_slug, fetch,
                                       slug, to_float)

KG_ID = "mdf_elastic"
DOI = "10.18126/9fg1-528u"
PAPER_DOI = "10.1038/sdata.2015.9"
YEAR = 2015
REL_PATH = "foundry/elastic_tensor_v1.1/Dataset_elastic_tensor_2015_v1.csv"
RAW = os.path.join(DATA_ROOT, "raw", KG_ID, "Dataset_elastic_tensor_2015_v1.csv")

# (column, property slug, property text, averaging-scheme slug, scheme text)
_MODULI = [
    ("K_Voigt", "bulk_modulus", "bulk modulus", "voigt", "Voigt"),
    ("K_Reuss", "bulk_modulus", "bulk modulus", "reuss", "Reuss"),
    ("K_VRH", "bulk_modulus", "bulk modulus",
     "voigt_reuss_hill", "Voigt-Reuss-Hill"),
    ("G_Voigt", "shear_modulus", "shear modulus", "voigt", "Voigt"),
    ("G_Reuss", "shear_modulus", "shear modulus", "reuss", "Reuss"),
    ("G_VRH", "shear_modulus", "shear modulus",
     "voigt_reuss_hill", "Voigt-Reuss-Hill"),
]

_MODULUS_EDGES = [-math.inf, 0, 10, 25, 50, 75, 100, 150, 200, 300, math.inf]


def harvest() -> None:
    fetch(REL_PATH, RAW)
    df = pd.read_csv(RAW, encoding="utf-8-sig")
    print(f"[{KG_ID}] {len(df):,} compounds")

    edges = {
        "bulk_modulus": (_MODULUS_EDGES, "gpa", "GPa"),
        "shear_modulus": (_MODULUS_EDGES, "gpa", "GPa"),
        # thermodynamically allowed window for an isotropic solid
        "poisson_ratio": ([-math.inf, 0.0, 0.1, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5,
                           math.inf], "", ""),
        "cell_volume": (Binner.quantile_edges(
            [to_float(v) for v in df["volume"]], n=6), "ang3", "A^3"),
        "elastic_anisotropy": (Binner.quantile_edges(
            [to_float(v) for v in df["elastic_anisotropy"]], n=6), "", ""),
    }
    b = Binner(edges)
    kg = KG(KG_ID, doi=DOI, year=YEAR)

    # iterrows(), not itertuples(): 'K_VRH' etc. are fine but 'Paper citation'
    # and 'log(...)'-style names are mangled by itertuples' identifier rules.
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

        # space group from the INTEGER COLUMN, never from the stripped CIF text
        sg = to_float(row.get("space_group"))
        if sg is not None:
            n = int(sg)
            kg.add(m_id, m_txt, "Material", "has_space_group", "has space group",
                   f"class:space_group_{n}", f"space group {n}", "Class", prov,
                   doi=PAPER_DOI)

        for col, prop, rid, rtxt in (
                ("volume", "cell_volume",
                 "has_cell_volume_bin", "has cell volume bin"),
                ("poisson_ratio", "poisson_ratio",
                 "has_poisson_ratio_bin", "has poisson ratio bin"),
                ("elastic_anisotropy", "elastic_anisotropy",
                 "has_elastic_anisotropy_bin", "has elastic anisotropy bin")):
            hit = b(prop, row.get(col))
            if hit:
                kg.add(m_id, m_txt, "Material", rid, rtxt,
                       hit[0], hit[1], "Bin", prov, doi=PAPER_DOI)

        # ---- moduli: one reified event per (property, averaging scheme) ----
        for col, prop, prop_txt, sch, sch_txt in _MODULI:
            hit = b(prop, row.get(col))
            if not hit:
                continue
            ev_id = f"meas:elastic_{slug(mpid)}_{slug(col)}"
            ev_txt = f"{sch_txt}-averaged {prop_txt} of {mpid}"
            kg.add(m_id, m_txt, "Material",
                   "has_measurement", "has measurement",
                   ev_id, ev_txt, "Measurement", prov, doi=PAPER_DOI)
            kg.add(ev_id, ev_txt, "Measurement",
                   "measures_property", "measures property",
                   f"class:{prop}", prop_txt, "Class", prov, doi=PAPER_DOI)
            kg.add(ev_id, ev_txt, "Measurement",
                   "used_averaging_scheme", "used averaging scheme",
                   f"class:{sch}", sch_txt, "Class", prov, doi=PAPER_DOI)
            kg.add(ev_id, ev_txt, "Measurement",
                   "has_value_bin", "has value bin",
                   hit[0], hit[1], "Bin", prov, doi=PAPER_DOI)

    kg.write()


if __name__ == "__main__":
    harvest()
