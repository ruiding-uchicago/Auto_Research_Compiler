"""Phase 0 harvest -- GLLB-SC band gaps of A2BB'O6 double perovskites
(id="mdf_dblperov").

CAMPAIGN IDENTITY
-----------------
    MDF source_id : double_perovskite_bandgap_v1.1
    primary_doi   : 10.18126/lss6-o5x4
    title         : "Machine learning bandgaps of double perovskites"
    paper_doi     : 10.1038/srep19375  (Pilania, Mannodi-Kanakkithodi, Uberuaga,
                    Ramprasad, Gubernatis, Lookman -- Sci. Rep. 6, 19375 (2016));
                    carried per-row in the file's own `Paper citation` column.
    generation    : HT-DFT -- band gaps computed with the GLLB-SC functional,
                    which includes the derivative discontinuity and therefore
                    gives gaps far closer to experiment than plain PBE.
    retrieved_at  : 2026-07-18

Independent of `mdf_wolverton_oxides` (10.18126/h15n-7wu8, paper
10.1038/sdata.2017.153): that campaign is single-perovskite ABO3 at PBE with
formation energies and vacancy energetics; this one is DOUBLE perovskites
(two distinct A cations and two distinct B cations per cell) at GLLB-SC with
band gaps only.  Different cell stoichiometry, different functional, different
observable, different paper.  Not a split.

Also independent of the already-registered `bandgap` KG, which is
ChemDataExtractor text-mined EXPERIMENTAL band gaps from the literature
(figshare 10.6084/m9.figshare.14079863) -- text-mined experiment vs first-
principles calculation, no shared records.

LICENSE (read from the dataset's MDF Search record)
------------------------------------------------------
    content.dc.rightsList == [{"rights": "CC-BY 4.0"}]  => CC-BY-4.0.

RAW FILE
--------
    https://data.materialsdatafacility.org/foundry/double_perovskite_bandgap_v1.1/Dataset_double_perovskites_gap_v1.csv
    1,306 compounds; columns formula, a_1, b_1, a_2, b_2, gap gllbsc.

KG MODEL
--------
The four sublattice columns are the substance of this dataset -- a double
perovskite is defined by WHICH cation sits on WHICH of the two A and two B
sites.  Flattening them into `contains_element` would destroy exactly the
information the dataset exists to encode, so both views are emitted:

    mat:agnblaalo6 --has_a_site_element-->     elem:ag, elem:la
    mat:agnblaalo6 --has_b_site_element-->     elem:nb, elem:al
    mat:agnblaalo6 --contains_element-->       elem:ag, elem:nb, elem:la, elem:al, elem:o
    mat:agnblaalo6 --has_chemical_formula-->   formula:agnblaalo6

The band gap is functional-dependent, so it is reified rather than written as
`has_gllbsc_band_gap` (the harvest conventions sec. 4) -- this also lets a future GW or
HSE recomputation of the same compounds attach to the same material node:

    mat:agnblaalo6 --has_measurement-->        meas:dblperov_agnblaalo6_gap
    meas:...       --measures_property-->      class:band_gap
    meas:...       --computed_with_functional-->class:gllb_sc
    meas:...       --has_value_bin-->          bin:band_gap_4_5_ev

BINNING: physically meaningful eV brackets on the standard
metal / narrow-gap / visible-absorber / wide-gap boundaries (0, 0.5, 1.0, 1.5,
2.0, 2.5, 3.0, 4.0, 5.0), not quantiles.

Run:
    python -m data_pipeline.harvest_mdf_dblperov
"""
from __future__ import annotations

import math
import os
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

import pandas as pd

from data_pipeline._mdf_common import (KG, PHASE0, Binner, elements_of,
                                       formula_slug, fetch,
                                       slug)

KG_ID = "mdf_dblperov"
DOI = "10.18126/lss6-o5x4"
PAPER_DOI = "10.1038/srep19375"
YEAR = 2016
REL_PATH = ("foundry/double_perovskite_bandgap_v1.1/"
            "Dataset_double_perovskites_gap_v1.csv")
RAW = os.path.join(DATA_ROOT, "raw", KG_ID,
                   "Dataset_double_perovskites_gap_v1.csv")

EDGES = {
    "band_gap": ([0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, math.inf],
                 "ev", "eV"),
}

_SITES = [("a_1", "has_a_site_element", "has A site element"),
          ("a_2", "has_a_site_element", "has A site element"),
          ("b_1", "has_b_site_element", "has B site element"),
          ("b_2", "has_b_site_element", "has B site element")]


def harvest() -> None:
    fetch(REL_PATH, RAW)
    df = pd.read_csv(RAW, encoding="utf-8-sig")
    print(f"[{KG_ID}] {len(df):,} double perovskites")
    b = Binner(EDGES)
    kg = KG(KG_ID, doi=DOI, year=YEAR)

    for _idx, row in df.iterrows():
        formula = str(row.get("formula") or "").strip()
        if not formula:
            continue
        m_id, m_txt = f"mat:{formula_slug(formula)}", formula
        prov = f"{KG_ID}#{formula}"

        kg.add(m_id, m_txt, "Material",
               "has_chemical_formula", "has chemical formula",
               f"formula:{formula_slug(formula)}", formula, "Formula", prov,
               doi=PAPER_DOI)
        for el in elements_of(formula):
            kg.add(m_id, m_txt, "Material",
                   "contains_element", "contains element",
                   f"elem:{el.lower()}", el, "Element", prov, doi=PAPER_DOI)

        for col, rid, rtxt in _SITES:
            el = str(row.get(col) or "").strip()
            if el and el.lower() != "nan":
                kg.add(m_id, m_txt, "Material", rid, rtxt,
                       f"elem:{el.lower()}", el, "Element", prov,
                       doi=PAPER_DOI)

        hit = b("band_gap", row.get("gap gllbsc"))
        if hit:
            ev_id = f"meas:dblperov_{slug(formula)}_gap"
            ev_txt = f"GLLB-SC band gap of {formula}"
            kg.add(m_id, m_txt, "Material",
                   "has_measurement", "has measurement",
                   ev_id, ev_txt, "Measurement", prov, doi=PAPER_DOI)
            kg.add(ev_id, ev_txt, "Measurement",
                   "measures_property", "measures property",
                   "class:band_gap", "band gap", "Class", prov, doi=PAPER_DOI)
            kg.add(ev_id, ev_txt, "Measurement",
                   "computed_with_functional", "computed with functional",
                   "class:gllb_sc", "GLLB-SC", "Class", prov, doi=PAPER_DOI)
            kg.add(ev_id, ev_txt, "Measurement",
                   "has_value_bin", "has value bin",
                   hit[0], hit[1], "Bin", prov, doi=PAPER_DOI)

    kg.write()


if __name__ == "__main__":
    harvest()
