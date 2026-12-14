"""Phase 0 harvest -- G4MP2 thermochemistry + implicit-solvation energies in
five solvents (id="mdf_g4mp2_solv").

CAMPAIGN IDENTITY
-----------------
    MDF source_id : foundry_g4mp2_solvation_v1.2
    primary_doi   : 10.18126/jos5-wj65
    title         : "DFT Estimates of Solvation Energy in Multiple Solvents"
    generation    : simulation -- new G4MP2 and implicit-solvation calculations
    retrieved_at  : 2026-07-18
    upstream_dataset_ids : QM9 / GDB-9 (`dsgdb9nsd_*`).  The MOLECULE SET is
        QM9's; the ENERGIES harvested here are not.  This matters for our lineage
        audit and is recorded honestly rather than hidden: the already-registered
        `qm9` KG carries B3LYP properties of the same molecules, so this KG
        deliberately emits ONLY the quantities QM9 does not have -- the five
        solvation energies and the G4MP2 thermochemistry.  No B3LYP HOMO / LUMO /
        gap / dipole is emitted, precisely so that this KG is not a re-issue of
        `qm9` under a second DOI.

LICENSE (read from the dataset's MDF Search record)
------------------------------------------------------
    content.dc.rightsList == [{"rights": "CC-BY 4.0"}]  => CC-BY-4.0.

RAW FILE
--------
    https://data.materialsdatafacility.org/foundry/foundry_g4mp2_solvation_v1.2/g4mp2_data.json
    206 MB JSON-lines, 130,257 molecules.  `xyz` / `atomic_charges` are read and
    discarded (coordinates and per-atom charges do not triple-ify).

Units are taken from the dataset's own Foundry `keys` metadata, not guessed:
    sol_acetone / sol_acn / sol_dmso / sol_ethanol / sol_water : kcal/mol
    g4mp2_hf298 : kcal/mol (standard enthalpy of formation, 298 K)
    g4mp2_atom  : Ha      (atomization energy at 0 K)

KG MODEL -- SOLVENT IS A CONDITION, SO THE MEASUREMENT IS REIFIED
------------------------------------------------------------------
A solvation energy is only meaningful together with its solvent.  Writing
`has_solvation_energy_in_water` would multiply the relation vocabulary by the
solvent count across the whole corpus, which the harvest conventions sec. 4 forbids:

    mol:dsgdb9nsd_000001 --has_measurement-->   meas:g4mp2_000001_sol_water
    meas:...             --measures_property--> class:solvation_energy
    meas:...             --in_solvent-->        class:water
    meas:...             --has_value_bin-->     bin:solvation_energy_...

The G4MP2 quantities are conditioned on the *level of theory* instead, and get
the same treatment with `computed_with_method` in place of `in_solvent`:

    mol:...  --has_measurement-->        meas:g4mp2_000001_hf298
    meas:... --measures_property-->      class:standard_enthalpy_of_formation
    meas:... --computed_with_method-->   class:g4mp2
    meas:... --has_value_bin-->          bin:enthalpy_of_formation_..._kcal_mol

Unconditional facts stay as plain triples:

    mol:...  --has_molecular_formula-->  formula:ch4
    mol:...  --contains_element-->       elem:c, elem:h

Molecules are keyed by their GDB-9 identifier (`mol:dsgdb9nsd_000001`) rather
than by InChIKey: rdkit is not installed in this environment, and inventing a
key from the InChI string by hand would risk exactly the silent-id-merge bug we
are guarding against.  The GDB-9 id is the authoritative identifier for this
molecule set and is stable across the QM9-derived corpus.

SUBSAMPLING: 130,257 molecules x ~32 triples would be ~4.2M, over the ~2M
per-KG cap (the harvest conventions sec. 6).  We take a deterministic uniform-stride
sample of 55,000 molecules -- stride, not a head slice, because the file is in
GDB-9 index order which correlates with molecule size, so a head slice would
return only the smallest molecules.

BINNING: sextiles over this KG's own distribution for every continuous column.
Quantiles rather than physical brackets because the sign/reference convention of
these implicit-solvation numbers is not stated in the release, and inventing
"physically meaningful" edges on top of an unstated convention would be a guess.

Run:
    python -m data_pipeline.harvest_mdf_g4mp2_solv
"""
from __future__ import annotations

import json
import os
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

from data_pipeline._mdf_common import (KG, PHASE0, Binner, elements_of,
                                       formula_slug, fetch,
                                       slug, stride_subsample, to_float)

KG_ID = "mdf_g4mp2_solv"
DOI = "10.18126/jos5-wj65"
YEAR = 2022
REL_PATH = "foundry/foundry_g4mp2_solvation_v1.2/g4mp2_data.json"
RAW = os.path.join(DATA_ROOT, "raw", KG_ID, "g4mp2_data.json")

MAX_MOLECULES = 55_000

# column -> (solvent slug, solvent surface form)
_SOLVENTS = {
    "sol_water": ("water", "water"),
    "sol_ethanol": ("ethanol", "ethanol"),
    "sol_acetone": ("acetone", "acetone"),
    "sol_acn": ("acetonitrile", "acetonitrile"),
    "sol_dmso": ("dimethyl_sulfoxide", "dimethyl sulfoxide"),
}

# column -> (property slug, property text, short tag, unit slug, unit text)
_G4MP2 = {
    "g4mp2_hf298": ("standard_enthalpy_of_formation",
                    "standard enthalpy of formation at 298 K",
                    "hf298", "kcal_mol", "kcal/mol"),
    "g4mp2_atom": ("atomization_energy", "atomization energy at 0 K",
                   "atom", "ha", "Ha"),
}

_SOL_PROP = "solvation_energy"


def _read(path: str):
    with open(path, "r") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            d.pop("xyz", None)
            d.pop("atomic_charges", None)
            yield d


def _formula_from_inchi(inchi: str) -> str:
    """First layer of an InChI string is the Hill formula."""
    s = str(inchi or "").strip()
    if not s.startswith("InChI="):
        return ""
    parts = s.split("/")
    if len(parts) < 2:
        return ""
    f = parts[1].strip()
    return f if f and all(c.isalnum() or c == "." for c in f) else ""


def harvest() -> None:
    fetch(REL_PATH, RAW)

    print(f"[{KG_ID}] pass 1/2: reading + fitting quantile bins ...")
    recs = list(_read(RAW))
    print(f"  {len(recs):,} molecules in file")
    keep = stride_subsample(len(recs), MAX_MOLECULES)
    if keep is not None:
        recs = [r for i, r in enumerate(recs) if i in keep]
        print(f"  deterministic uniform-stride subsample -> {len(recs):,}")

    edges: dict[str, tuple[list[float], str, str]] = {}
    # one shared bin scale across all five solvents, so that "water is more
    # stabilising than acetone for this molecule" is expressible in the graph
    sol_vals = [to_float(r.get(c)) for r in recs for c in _SOLVENTS]
    edges[_SOL_PROP] = (Binner.quantile_edges(sol_vals, n=8),
                        "kcal_mol", "kcal/mol")
    for col, (prop, _t, _s, unit, unit_txt) in _G4MP2.items():
        vals = [to_float(r.get(col)) for r in recs]
        edges[prop] = (Binner.quantile_edges(vals, n=6), unit, unit_txt)
    b = Binner(edges)

    kg = KG(KG_ID, doi=DOI, year=YEAR)

    print(f"[{KG_ID}] pass 2/2: emitting triples ...")
    for r in recs:
        name = str(r.get("name") or r.get("filename") or "").strip()
        name = name[:-4] if name.endswith(".xyz") else name
        if not name:
            continue
        m_id, m_txt = f"mol:{slug(name)}", name
        prov = f"{KG_ID}#{name}"

        formula = _formula_from_inchi(r.get("inchi_1") or r.get("inchi_0"))
        if formula:
            kg.add(m_id, m_txt, "Molecule",
                   "has_molecular_formula", "has molecular formula",
                   f"formula:{formula_slug(formula)}", formula, "Formula", prov)
            for el in elements_of(formula):
                kg.add(m_id, m_txt, "Molecule",
                       "contains_element", "contains element",
                       f"elem:{el.lower()}", el, "Element", prov)

        # ---- solvation energies: one reified event per solvent -------------
        for col, (sol_slug, sol_txt) in _SOLVENTS.items():
            hit = b(_SOL_PROP, r.get(col))
            if not hit:
                continue
            ev_id = f"meas:g4mp2_{slug(name)}_sol_{sol_slug}"
            ev_txt = f"solvation energy of {name} in {sol_txt}"
            kg.add(m_id, m_txt, "Molecule",
                   "has_measurement", "has measurement",
                   ev_id, ev_txt, "Measurement", prov)
            kg.add(ev_id, ev_txt, "Measurement",
                   "measures_property", "measures property",
                   f"class:{_SOL_PROP}", "solvation energy", "Class", prov)
            kg.add(ev_id, ev_txt, "Measurement", "in_solvent", "in solvent",
                   f"class:{sol_slug}", sol_txt, "Class", prov)
            kg.add(ev_id, ev_txt, "Measurement",
                   "has_value_bin", "has value bin",
                   hit[0], hit[1], "Bin", prov)

        # ---- G4MP2 thermochemistry: conditioned on level of theory ---------
        for col, (prop, prop_txt, tag, _u, _ut) in _G4MP2.items():
            hit = b(prop, r.get(col))
            if not hit:
                continue
            ev_id = f"meas:g4mp2_{slug(name)}_{tag}"
            ev_txt = f"G4MP2 {prop_txt} of {name}"
            kg.add(m_id, m_txt, "Molecule",
                   "has_measurement", "has measurement",
                   ev_id, ev_txt, "Measurement", prov)
            kg.add(ev_id, ev_txt, "Measurement",
                   "measures_property", "measures property",
                   f"class:{prop}", prop_txt, "Class", prov)
            kg.add(ev_id, ev_txt, "Measurement",
                   "computed_with_method", "computed with method",
                   "class:g4mp2", "G4MP2", "Class", prov)
            kg.add(ev_id, ev_txt, "Measurement",
                   "has_value_bin", "has value bin",
                   hit[0], hit[1], "Bin", prov)

    kg.write()


if __name__ == "__main__":
    harvest()
