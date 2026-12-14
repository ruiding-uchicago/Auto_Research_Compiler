"""Phase 0 harvest -- high-throughput ABO3 perovskite-oxide DFT database
(id="mdf_wolverton_oxides").

CAMPAIGN IDENTITY
-----------------
    MDF source_id : wolverton_oxides_v1.1
    primary_doi   : 10.18126/h15n-7wu8
    title         : "High-throughput DFT calculations of formation energy,
                     stability and oxygen vacancy formation energy of ABO3
                     perovskites"
    paper_doi     : 10.1038/sdata.2017.153  (Emery & Wolverton, Sci. Data 4,
                    170153 (2017)); carried per-row in the file's own
                    `Paper citation` column.
    generation    : HT-DFT -- for each A/B cation pair, five candidate ABO3
                    distortions were relaxed and the lowest-energy one retained,
                    plus an oxygen-vacancy supercell.
    retrieved_at  : 2026-07-18
    upstream_dataset_ids : none -- the structures are generated combinatorially
                    from the A/B cation lists, not imported from another database.

Independent of the already-registered `perovskite` KG, which is the experimental
perovskite *solar-cell device* database from perovskitedatabase.com (device
stack, efficiency, stability) -- a different material class (halide, not oxide),
a different measurement type (experimental device metrics, not DFT energetics)
and a different DOI.  No overlap beyond the word "perovskite".

LICENSE (read from the dataset's MDF Search record)
------------------------------------------------------
    content.dc.rightsList == [{"rights": "CC-BY 4.0"}]  => CC-BY-4.0.

RAW FILE
--------
    https://data.materialsdatafacility.org/foundry/wolverton_oxides_v1.1/Dataset_wolverton_oxides_v1.csv
    4,914 ABO3 compounds.

WHY THE SUBLATTICE EDGES MATTER
--------------------------------
`atom a` and `atom b` are the A-site and B-site cations.  Emitting them only via
`contains_element` would throw away the site assignment, which is the whole point
of a perovskite database -- Ac on the A site and Ac on the B site are different
chemistry.  So both the generic and the site-resolved edges are emitted:

    mat:ac2o3 --has_a_site_element-->            elem:ac
    mat:ac2o3 --has_b_site_element-->            elem:ac
    mat:ac2o3 --contains_element-->              elem:ac, elem:o
    mat:ac2o3 --has_chemical_formula-->          formula:ac2o3
    mat:ac2o3 --has_lowest_energy_distortion-->  class:cubic
    mat:ac2o3 --has_formation_energy_bin-->      bin:formation_energy_...
    mat:ac2o3 --has_energy_above_hull_bin-->     bin:energy_above_hull_...
    mat:ac2o3 --has_band_gap_bin-->              bin:band_gap_...
    mat:ac2o3 --has_magnetic_moment_bin-->       bin:magnetic_moment_...
    mat:ac2o3 --has_volume_per_atom_bin-->       bin:volume_per_atom_...
    mat:ac2o3 --has_oxygen_vacancy_formation_energy_bin--> bin:...

`lowest distortion` is the relaxation OUTCOME (which of the five trial
distortions won), not a condition on a value, so it is a plain edge rather than
a measurement condition.  All values in this file are already the lowest-energy
relaxed result -- the harvest conventions sec. 5's "final state only" rule is satisfied by
the source itself; the four losing distortions are not in the release and we do
not invent them.

The lattice parameters a/b/c/alpha/beta/gamma are NOT emitted: six correlated
floats per compound would triple the KG for no relational content, and the
distortion class already carries the qualitative shape.

BINNING: physically meaningful brackets throughout -- formation energy in eV/atom
around the 0 stability line, energy above hull on the standard 0 / 25 / 50 /
100 meV/atom metastability ladder, band gap on semiconductor/insulator
boundaries, magnetic moment in integer Bohr magnetons.  No quantiles.

Run:
    python -m data_pipeline.harvest_mdf_wolverton_oxides
"""
from __future__ import annotations

import math
import os
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

import pandas as pd

from data_pipeline._mdf_common import (KG, PHASE0, Binner, elements_of,
                                       formula_slug, fetch,
                                       slug)

KG_ID = "mdf_wolverton_oxides"
DOI = "10.18126/h15n-7wu8"
PAPER_DOI = "10.1038/sdata.2017.153"
YEAR = 2017
REL_PATH = "foundry/wolverton_oxides_v1.1/Dataset_wolverton_oxides_v1.csv"
RAW = os.path.join(DATA_ROOT, "raw", KG_ID, "Dataset_wolverton_oxides_v1.csv")

EDGES = {
    "formation_energy": ([-math.inf, -3.5, -3.0, -2.5, -2.0, -1.5, -1.0, 0.0,
                          math.inf], "ev_atom", "eV/atom"),
    # standard metastability ladder, in eV/atom
    "energy_above_hull": ([0, 0.025, 0.050, 0.100, 0.200, 0.500, math.inf],
                          "ev_atom", "eV/atom"),
    "band_gap": ([0, 0.1, 0.5, 1.0, 2.0, 3.0, 4.0, math.inf], "ev", "eV"),
    "magnetic_moment": ([0, 0.1, 1.0, 2.0, 3.0, 4.0, 5.0, math.inf],
                        "mu_b", "mu_B"),
    "volume_per_atom": ([0, 10, 12.5, 15, 17.5, 20, 25, math.inf],
                        "ang3_atom", "A^3/atom"),
    "oxygen_vacancy_formation_energy": (
        [-math.inf, 0, 1, 2, 3, 4, 5, 6, math.inf], "ev", "eV"),
}

# column -> (property slug, relation id, relation text)
_PROPS = {
    "e_form": ("formation_energy",
               "has_formation_energy_bin", "has formation energy bin"),
    "e_hull": ("energy_above_hull",
               "has_energy_above_hull_bin", "has energy above hull bin"),
    "gap pbe": ("band_gap", "has_band_gap_bin", "has band gap bin"),
    "mu_b": ("magnetic_moment",
             "has_magnetic_moment_bin", "has magnetic moment bin"),
    "vpa": ("volume_per_atom",
            "has_volume_per_atom_bin", "has volume per atom bin"),
    "e_form oxygen": ("oxygen_vacancy_formation_energy",
                      "has_oxygen_vacancy_formation_energy_bin",
                      "has oxygen vacancy formation energy bin"),
}


def harvest() -> None:
    fetch(REL_PATH, RAW)
    df = pd.read_csv(RAW, encoding="utf-8-sig")
    print(f"[{KG_ID}] {len(df):,} ABO3 compounds")
    b = Binner(EDGES)
    kg = KG(KG_ID, doi=DOI, year=YEAR)

    # iterrows(): 'gap pbe' and 'e_form oxygen' contain spaces and would be
    # renamed to positional fields by itertuples().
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

        for col, rid, rtxt in (("atom a", "has_a_site_element",
                                "has A site element"),
                               ("atom b", "has_b_site_element",
                                "has B site element")):
            el = str(row.get(col) or "").strip()
            if el and el.lower() != "nan":
                kg.add(m_id, m_txt, "Material", rid, rtxt,
                       f"elem:{el.lower()}", el, "Element", prov,
                       doi=PAPER_DOI)

        dist = str(row.get("lowest distortion") or "").strip()
        if dist and dist.lower() != "nan":
            kg.add(m_id, m_txt, "Material",
                   "has_lowest_energy_distortion", "has lowest energy distortion",
                   f"class:{slug(dist)}", dist, "Class", prov, doi=PAPER_DOI)

        for col, (prop, rid, rtxt) in _PROPS.items():
            hit = b(prop, row.get(col))
            if hit:
                kg.add(m_id, m_txt, "Material", rid, rtxt,
                       hit[0], hit[1], "Bin", prov, doi=PAPER_DOI)

    kg.write()


if __name__ == "__main__":
    harvest()
