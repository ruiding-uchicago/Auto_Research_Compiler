"""Phase 0 harvest -- OSDB, the zeolite / organic-structure-directing-agent
docking database (id="mdf_osdb").

CAMPAIGN IDENTITY (why this is ONE independent KG, not a slice of something else)
--------------------------------------------------------------------------------
    MDF source_id : foundry_osdb_v1.1
    primary_doi   : 10.18126/c5z9-zej7
    title         : "Data for: Ab initio control of zeolite synthesis and
                     intergrowth with high-throughput simulations"
    paper         : Schwalbe-Koda, Kwon, Paris, Bello-Jurado, Jensen, Olivetti,
                    Willhammar, Corma, Moliner, Roman-Leshkov, Gomez-Bombarelli.
    generation    : simulation -- high-throughput molecular docking + force-field
                    energy evaluation of OSDA molecules inside zeolite frameworks.
    retrieved_at  : 2026-07-18
    upstream      : zeolite frameworks are IZA framework codes; the OSDA molecules
                    and the binding energies are computed HERE, they are not
                    imported from another database.

This is a *different campaign* from the already-registered `zeosyn` KG
(ZeoSyn, ACS Cent. Sci. 2024, 10.1021/acscentsci.4c00297).  ZeoSyn is
literature-mined *hydrothermal synthesis routes* (gel composition, temperature,
time) with no energetics.  OSDB is *simulated host-guest docking energetics*
(binding / templating / competition energies per pose).  Disjoint DOIs, disjoint
papers, disjoint measurements; they share only the IZA framework-code
vocabulary, which is exactly the kind of cross-KG anchor we want.

LICENSE (read from the dataset's MDF Search record, not assumed)
-------------------------------------------------------------------
    MDF Search API, index 1a57bbe5-5272-477f-9d31-343b8258b7a5
      -> content.dc.rightsList == [{"rights": "CC-BY 4.0"}]
    => CC-BY-4.0, redistribution of derived data permitted.

RAW FILE
--------
    https://data.materialsdatafacility.org/foundry/foundry_osdb_v1.1/data/osdb.json
    1.7 GB, JSON-lines, 112,425 docking poses, one JSON object per line.
    The `lattice` and `nxyz` fields (the actual relaxed coordinates) are read and
    discarded -- coordinates do not triple-ify, and the descriptors derived from
    them are already columns in the record.

KG MODEL -- THE DOCKING POSE IS THE REIFIED MEASUREMENT EVENT
-------------------------------------------------------------
A binding energy is meaningless without saying *which OSDA*, *in which
framework*, *at what loading*.  Baking any of that into a relation id would
explode the relation vocabulary, so (the harvest conventions sec. 4):

    zeo:aco   --has_docking_pose-->            meas:osdb_<crystal_id>
    meas:...  --docks_osda-->                  mol:dpblxkkoblcelk_uhfffaoyna_n
    meas:...  --at_osda_loading-->             bin:osda_loading_2_3_per_cell
    meas:...  --has_binding_energy_per_si_bin-->      bin:...
    meas:...  --has_binding_energy_per_osda_bin-->    bin:...
    meas:...  --has_templating_energy_bin-->   bin:...
    meas:...  --has_directivity_bin-->         bin:...
    meas:...  --has_competition_energy_bin-->  bin:...
    meas:...  --has_data_origin-->             class:simulation

Framework- and molecule-level facts that do NOT depend on the pose are plain
triples hung off the framework / molecule node instead:

    mol:...   --has_molecular_formula-->       formula:c5h13n
    mol:...   --contains_element-->            elem:c / elem:h / elem:n
    mol:...   --has_synthetic_complexity_bin-->bin:scscore_...
    mol:...   --has_molecular_volume_bin-->    bin:osda_volume_...
    mol:...   --has_major_axis_bin-->          bin:osda_axis1_...
    mol:...   --has_minor_axis_bin-->          bin:osda_axis2_...
    zeo:...   --has_literature_osda-->         mol:...   (In literature? == 1)

`In literature?` is a genuine relational fact (this OSDA is *reported* to make
this framework) and is therefore an edge between the framework and the molecule,
not a property of the pose.

NOT A TRAJECTORY.  Each line is one already-relaxed docking pose, i.e. the final
state, so the harvest conventions sec. 5 is satisfied by construction; there are no frames
to collapse.  Multiple poses of the same (zeolite, OSDA) pair at different
loadings are physically distinct systems, not redundant frames, and are kept.

BINNING: quantiles (sextiles) computed over this KG's own distribution for every
continuous energy/geometry column, because these force-field energies are in
arbitrary-ish kJ/mol-per-Si units with no standard physical brackets.  Loading
is a small integer count and gets unit-width integer bins.

`year`: the dataset record carries a dataset-level publicationYear (2021) but no
per-pose year -> emitted as the dataset year, which is a real field, not a guess.

Run:
    python -m data_pipeline.harvest_mdf_osdb
"""
from __future__ import annotations

import json
import math
import os
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

from data_pipeline._mdf_common import (KG, PHASE0, Binner, elements_of,
                                       formula_slug, fetch,
                                       slug, stride_subsample, to_float)

KG_ID = "mdf_osdb"
DOI = "10.18126/c5z9-zej7"
YEAR = 2021
REL_PATH = "foundry/foundry_osdb_v1.1/data/osdb.json"
RAW = os.path.join(DATA_ROOT, "raw", KG_ID, "osdb.json")

# ~2M triple cap (the harvest conventions sec. 6). 112,425 poses x ~9 pose triples plus the
# per-molecule facts lands comfortably under it, so no subsampling is expected;
# the guard stays in so the script cannot silently blow the cap if MDF ships a
# bigger version later.
MAX_POSES = 200_000

_ENERGY_COLS = {
    "Binding (SiO2)": ("binding_energy_per_si", "has_binding_energy_per_si_bin",
                       "has binding energy per Si bin", "kj_mol_si", "kJ/mol/Si"),
    "Binding (OSDA)": ("binding_energy_per_osda", "has_binding_energy_per_osda_bin",
                       "has binding energy per OSDA bin", "kj_mol_osda", "kJ/mol/OSDA"),
    "Templating": ("templating_energy", "has_templating_energy_bin",
                   "has templating energy bin", "kj_mol_si", "kJ/mol/Si"),
    "Directivity (SiO2)": ("directivity", "has_directivity_bin",
                           "has directivity bin", "kj_mol_si", "kJ/mol/Si"),
    "Competition (SiO2)": ("competition_energy", "has_competition_energy_bin",
                           "has competition energy bin", "kj_mol_si", "kJ/mol/Si"),
}

_MOL_COLS = {
    "SCScore": ("scscore", "has_synthetic_complexity_bin",
                "has synthetic complexity bin", "", ""),
    "Volume (Angstrom3)": ("osda_volume", "has_molecular_volume_bin",
                           "has molecular volume bin", "ang3", "A^3"),
    "Axis 1 (Angstrom)": ("osda_axis1", "has_major_axis_bin",
                          "has major axis bin", "ang", "A"),
    "Axis 2 (Angstrom)": ("osda_axis2", "has_minor_axis_bin",
                          "has minor axis bin", "ang", "A"),
}


def _read(path: str):
    """Yield the descriptor part of each pose; coordinates are dropped."""
    with open(path, "r") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            d.pop("nxyz", None)
            d.pop("lattice", None)
            yield d


def harvest() -> None:
    fetch(REL_PATH, RAW)

    print(f"[{KG_ID}] pass 1/2: reading descriptors + fitting quantile bins ...")
    recs = list(_read(RAW))
    keep = stride_subsample(len(recs), MAX_POSES)
    if keep is not None:
        recs = [r for i, r in enumerate(recs) if i in keep]
        print(f"  deterministic uniform-stride subsample -> {len(recs):,} poses")
    print(f"  {len(recs):,} poses")

    edges: dict[str, tuple[list[float], str, str]] = {}
    for col, (prop, _r, _rt, unit, unit_txt) in {**_ENERGY_COLS, **_MOL_COLS}.items():
        vals = [to_float(r.get(col)) for r in recs]
        edges[prop] = (Binner.quantile_edges(vals, n=6), unit, unit_txt)
    # loading is a small integer count -> unit-width bins, not quantiles
    loadings = [to_float(r.get("Loading")) for r in recs]
    lo_max = max([v for v in loadings if v is not None] or [8])
    edges["osda_loading"] = (
        [float(i) for i in range(0, int(lo_max) + 2)] + [math.inf],
        "per_cell", "per unit cell")
    b = Binner(edges)

    kg = KG(KG_ID, doi=DOI, year=YEAR)

    print(f"[{KG_ID}] pass 2/2: emitting triples ...")
    seen_mol: set[str] = set()
    for r in recs:
        code = str(r.get("Zeolite") or "").strip()
        ik = str(r.get("InchiKey") or "").strip()
        cid = r.get("crystal_id")
        if not code or not ik or cid is None:
            continue

        z_id, z_txt = f"zeo:{slug(code)}", code
        m_id, m_txt = f"mol:{slug(ik)}", ik
        ev_id = f"meas:osdb_{slug(str(cid))}"
        ev_txt = f"docking of {ik} in zeolite {code} (pose {cid})"
        prov = f"{KG_ID}#{cid}"

        kg.add(z_id, z_txt, "ZeoliteFramework",
               "has_docking_pose", "has docking pose",
               ev_id, ev_txt, "Measurement", prov)
        kg.add(ev_id, ev_txt, "Measurement", "docks_osda", "docks OSDA",
               m_id, m_txt, "Molecule", prov)
        kg.add(ev_id, ev_txt, "Measurement",
               "has_data_origin", "has data origin",
               "class:simulation", "simulation", "Class", prov)

        hit = b("osda_loading", r.get("Loading"))
        if hit:
            kg.add(ev_id, ev_txt, "Measurement",
                   "at_osda_loading", "at OSDA loading",
                   hit[0], hit[1], "Bin", prov)

        for col, (prop, rid, rtxt, _u, _ut) in _ENERGY_COLS.items():
            hit = b(prop, r.get(col))
            if hit:
                kg.add(ev_id, ev_txt, "Measurement", rid, rtxt,
                       hit[0], hit[1], "Bin", prov)

        # ---- framework <-> molecule literature evidence (a real relation) ----
        if to_float(r.get("In literature?")) == 1.0:
            kg.add(z_id, z_txt, "ZeoliteFramework",
                   "has_literature_osda", "has literature OSDA",
                   m_id, m_txt, "Molecule", prov)

        # ---- pose-independent molecule facts, emitted once per molecule ----
        if ik in seen_mol:
            continue
        seen_mol.add(ik)
        mprov = f"{KG_ID}#osda:{ik}"
        formula = str(r.get("Ligand formula") or "").strip()
        if formula:
            kg.add(m_id, m_txt, "Molecule",
                   "has_molecular_formula", "has molecular formula",
                   f"formula:{formula_slug(formula)}", formula, "Formula", mprov)
            for el in elements_of(formula):
                kg.add(m_id, m_txt, "Molecule",
                       "contains_element", "contains element",
                       f"elem:{el.lower()}", el, "Element", mprov)
        for col, (prop, rid, rtxt, _u, _ut) in _MOL_COLS.items():
            hit = b(prop, r.get(col))
            if hit:
                kg.add(m_id, m_txt, "Molecule", rid, rtxt,
                       hit[0], hit[1], "Bin", mprov)

    kg.write()


if __name__ == "__main__":
    harvest()
