"""Phase 0 harvest -- impurity charge-state transition levels in zinc-blende
semiconductors (id="mdf_semidefects").

CAMPAIGN IDENTITY
-----------------
    MDF source_id : semiconductor_defectlevels_v1.1
    primary_doi   : 10.18126/ite0-3iah
    title         : "Machine learning for impurity charge-state transition
                     levels in semiconductors"
    paper_doi     : 10.1063/5.0083877  (carried per-row in the file's own
                    `Paper citation` column, so this is the dataset's own claim
                    about its provenance, not our guess)
    generation    : HT-DFT -- PBE and HSE06 supercell calculations of 63 impurity
                    species on lattice and interstitial sites of 14 zinc-blende
                    hosts, in consecutive charge states.
    retrieved_at  : 2026-07-18

DELIBERATELY NOT SHIPPED ALONGSIDE THIS ONE
-------------------------------------------
MDF also holds `cdx_impurity_levels_dft_v1.1` (DOI 10.18126/oq93-9asv,
npj Comput. Mater. 6, 39 (2020)), Cd-chalcogenide impurity formation energies
and charge transition levels from the same group.  88% of the rows in the file
harvested here are Cd-chalcogenide hosts, so the two releases are overlapping
views of one continuing DFT campaign, not two independent campaigns.  Shipping
both would be exactly the "count the same campaign twice" failure this batch is
supposed to avoid, so only this one -- the broader release, 14 hosts and both
PBE and HSE06 levels -- is harvested.  See the report.

LICENSE (read from the dataset's MDF Search record)
------------------------------------------------------
    content.dc.rightsList == [{"rights": "CC-BY 4.0"}]  => CC-BY-4.0.

RAW FILE
--------
    https://data.materialsdatafacility.org/foundry/semiconductor_defectlevels_v1.1/Dataset_semiconductor_defectlevels_v1.csv
    2,910 rows.  The file is UTF-8 with a BOM (read with utf-8-sig) and is read
    with `iterrows()`, never `itertuples()`: several column names contain dots
    and brackets (`host bandgap_[eV]`), which `itertuples` silently mangles.

The ~15 `M_*` / `is_*` columns are one-hot FEATURIZATION of the site and impurity
columns, not independent measurements, and are not emitted -- re-encoding a
one-hot of `site` as extra triples would fabricate redundancy.

KG MODEL -- CHARGE TRANSITION x METHOD IS THE REIFIED EVENT
------------------------------------------------------------
A defect level is meaningless without saying *which charge transition* and *at
what level of theory*; `has_defect_level_pbe_2_to_1` would be exactly the
relation-vocabulary explosion the harvest conventions sec. 4 forbids.  So the defect is a
node, and each (transition, method) pair is an event:

    mat:cds  --has_point_defect-->        def:cds_v_m_cd
    def:...  --has_impurity_element-->    elem:v
    def:...  --substitutes_element-->     elem:cd
    def:...  --occupies_site-->           class:m_cd
    def:...  --has_defect_geometry-->     class:substitutional
    def:...  --has_charge_transition-->   meas:cds_v_m_cd_q2to1_pbe
    meas:... --from_charge_state-->       class:charge_state_p2
    meas:... --to_charge_state-->         class:charge_state_p1
    meas:... --computed_with_method-->    class:pbe
    meas:... --has_defect_level_bin-->    bin:defect_level_..._ev

Host properties do not depend on the defect, so they are plain triples on the
host material node:

    mat:cds  --contains_element-->            elem:cd, elem:s
    mat:cds  --has_band_gap_bin-->            bin:band_gap_..._ev
    mat:cds  --has_lattice_constant_bin-->    bin:lattice_constant_..._ang
    mat:cds  --has_dielectric_constant_bin--> bin:dielectric_constant_...

BINNING: defect levels are quoted relative to the VBM and physically live inside
the host gap, so they get fixed 0.25 eV brackets from -1 to 3 eV plus overflow
bins -- physically meaningful, not quantiles.  Host band gap / lattice constant /
dielectric constant also get physical brackets.  Stated here and in the report.

Run:
    python -m data_pipeline.harvest_mdf_semidefects
"""
from __future__ import annotations

import math
import os
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

import pandas as pd

from data_pipeline._mdf_common import (KG, PHASE0, Binner, elements_of,
                                       formula_slug, fetch,
                                       slug, to_float)

KG_ID = "mdf_semidefects"
DOI = "10.18126/ite0-3iah"
YEAR = 2022
REL_PATH = ("foundry/semiconductor_defectlevels_v1.1/"
            "Dataset_semiconductor_defectlevels_v1.csv")
RAW = os.path.join(DATA_ROOT, "raw", KG_ID,
                   "Dataset_semiconductor_defectlevels_v1.csv")

_DEFECT_LEVEL_EDGES = [-math.inf] + [round(-1.0 + 0.25 * i, 2)
                                     for i in range(17)] + [math.inf]

EDGES = {
    "defect_level": (_DEFECT_LEVEL_EDGES, "ev", "eV"),
    "band_gap": ([0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, math.inf], "ev", "eV"),
    "lattice_constant": ([0, 5.5, 5.7, 5.9, 6.1, 6.3, 6.5, math.inf],
                         "ang", "A"),
    "dielectric_constant": ([0, 8, 10, 12, 14, 16, math.inf], "", ""),
}

_METHODS = {
    "pbe defect level (relative to VBM)_[eV]": ("pbe", "PBE"),
    "hse defect level (relative to VBM)_[eV]": ("hse06", "HSE06"),
}


def _charge_class(q: float) -> tuple[str, str]:
    i = int(round(q))
    if i > 0:
        return f"class:charge_state_p{i}", f"charge state +{i}"
    if i < 0:
        return f"class:charge_state_n{abs(i)}", f"charge state {i}"
    return "class:charge_state_0", "charge state 0"


def harvest() -> None:
    fetch(REL_PATH, RAW)
    df = pd.read_csv(RAW, encoding="utf-8-sig")
    print(f"[{KG_ID}] {len(df):,} rows x {len(df.columns)} columns")

    b = Binner(EDGES)
    kg = KG(KG_ID, doi=DOI, year=YEAR)
    seen_host: set[str] = set()
    seen_defect: set[str] = set()

    # iterrows(), NOT itertuples(): column names here contain spaces, dots and
    # brackets, which itertuples renames to positional `_12` fields.
    for idx, row in df.iterrows():
        host = str(row.get("host_material") or "").strip()
        imp = str(row.get("impurity") or "").strip()
        site = str(row.get("site") or "").strip()
        if not host or not imp or not site:
            continue
        prov = f"{KG_ID}#{idx}"

        h_id, h_txt = f"mat:{formula_slug(host)}", host
        d_key = f"{formula_slug(host)}_{slug(imp)}_{slug(site)}"
        d_id = f"def:{d_key}"
        d_txt = f"{imp} at {site} in {host}"

        # ---- host-level facts, emitted once per host ------------------------
        if host not in seen_host:
            seen_host.add(host)
            hprov = f"{KG_ID}#host:{host}"
            for el in elements_of(host):
                kg.add(h_id, h_txt, "Material",
                       "contains_element", "contains element",
                       f"elem:{el.lower()}", el, "Element", hprov)
            for col, prop, rid, rtxt in (
                    ("host bandgap_[eV]", "band_gap",
                     "has_band_gap_bin", "has band gap bin"),
                    ("host lattice constant_[Ang.]", "lattice_constant",
                     "has_lattice_constant_bin", "has lattice constant bin"),
                    ("host_epsilon", "dielectric_constant",
                     "has_dielectric_constant_bin",
                     "has dielectric constant bin")):
                hit = b(prop, row.get(col))
                if hit:
                    kg.add(h_id, h_txt, "Material", rid, rtxt,
                           hit[0], hit[1], "Bin", hprov)

        # ---- defect-level facts, emitted once per defect --------------------
        if d_key not in seen_defect:
            seen_defect.add(d_key)
            dprov = f"{KG_ID}#defect:{d_key}"
            kg.add(h_id, h_txt, "Material",
                   "has_point_defect", "has point defect",
                   d_id, d_txt, "Defect", dprov)
            kg.add(d_id, d_txt, "Defect",
                   "has_impurity_element", "has impurity element",
                   f"elem:{imp.lower()}", imp, "Element", dprov)
            kg.add(d_id, d_txt, "Defect", "occupies_site", "occupies site",
                   f"class:{slug(site)}", site, "Class", dprov)
            interstitial = to_float(row.get("is_interstitial")) == 1.0
            geom = "interstitial" if interstitial else "substitutional"
            kg.add(d_id, d_txt, "Defect",
                   "has_defect_geometry", "has defect geometry",
                   f"class:{geom}", geom, "Class", dprov)
            removed = str(row.get("removed_element") or "").strip()
            if removed and not interstitial and removed.lower() != "nan":
                kg.add(d_id, d_txt, "Defect",
                       "substitutes_element", "substitutes element",
                       f"elem:{removed.lower()}", removed, "Element", dprov)

        # ---- one reified event per (charge transition, level of theory) -----
        q_from = to_float(row.get("charge_from"))
        q_to = to_float(row.get("charge_to"))
        if q_from is None or q_to is None:
            continue
        fc_id, fc_txt = _charge_class(q_from)
        tc_id, tc_txt = _charge_class(q_to)
        tag = f"q{int(q_from)}to{int(q_to)}".replace("-", "n")

        for col, (m_slug, m_txt) in _METHODS.items():
            hit = b("defect_level", row.get(col))
            if not hit:
                continue
            ev_id = f"meas:{d_key}_{tag}_{m_slug}"
            ev_txt = (f"{m_txt} {int(q_from)}/{int(q_to)} transition level of "
                      f"{imp} at {site} in {host}")
            kg.add(d_id, d_txt, "Defect",
                   "has_charge_transition", "has charge transition",
                   ev_id, ev_txt, "Measurement", prov)
            kg.add(ev_id, ev_txt, "Measurement",
                   "from_charge_state", "from charge state",
                   fc_id, fc_txt, "Class", prov)
            kg.add(ev_id, ev_txt, "Measurement",
                   "to_charge_state", "to charge state",
                   tc_id, tc_txt, "Class", prov)
            kg.add(ev_id, ev_txt, "Measurement",
                   "computed_with_method", "computed with method",
                   f"class:{m_slug}", m_txt, "Class", prov)
            kg.add(ev_id, ev_txt, "Measurement",
                   "has_defect_level_bin", "has defect level bin",
                   hit[0], hit[1], "Bin", prov)

    kg.write()


if __name__ == "__main__":
    harvest()
