#!/usr/bin/env python3
"""Assemble the shared adsorbate set for `raspa3_gcmc` from RASPA3's own data.

WHAT THIS IS
------------
A COPY, not a download. RASPA3's source tree carries molecule definitions and the force
fields that go with them; this script lifts them into `library/adsorbates/` so every
framework fixture the lane ships can use the same guest models, and records where each one
came from so the copy can be checked against the source.

    python3 library/tools/build_adsorbates.py --raspa <raspa3 source root>

WHAT RASPA3 ACTUALLY HAS ON DISK
--------------------------------
N2, CO2, methane, water (TIP5P-Ew), the n-alkanes propane through nonane, four C6 isomers,
benzene and acetylene. It does NOT ship O2, H2, Ar, Kr, Xe, ethylene, propylene, isobutane
or SF6 -- that set is RASPA2's `share/raspa/molecules/TraPPE/*.def`, which is not in this
checkout. So:

  * `copied_from_raspa3` entries are byte-level copies of RASPA3's files, and their force
    field blocks are lifted verbatim from the RASPA3 example force field that ships beside
    them.
  * `constructed` entries are written here from a named literature source. There are four,
    they are all trivial models, and they are flagged as such in the manifest so nobody
    reads them as RASPA-provided:
      - ethane, two TraPPE united-atom CH3 sites at the TraPPE C-C bond length. The CH3
        pseudo-atom itself is RASPA3's, unmodified.
      - argon, krypton, xenon, one Lennard-Jones site each.

THE GUEST FORCE FIELD IS SHARED
-------------------------------
`guest_force_field.json` holds the union of every guest pseudo-atom and self-interaction
these definitions need. A framework fixture's own `force_field.json` is then
framework-blocks + this file, which is what `library/tools/build_raspa_fixture.py` does.
Framework-guest electrostatics are not summed (ChargeMethod=None), so the site charges in
these models are carried but inert against the framework; guest-guest electrostatics are
also off. For water that is a large approximation and it is stated on the entry.
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import shutil
from pathlib import Path

LANE = Path(__file__).resolve().parents[2]
OUT = LANE / "library" / "adsorbates"
BUILTIN_FIXTURE = LANE / "studies" / "co2_ch4_separation" / "fixtures" / "MFI"

# code -> (raspa file basename, component name, note). Codes 0 and 1 are the pinned
# built-ins (methane, CO2) and are deliberately absent: they live in
# `workers/_raspa_library.py` and must not be shadowed.
COPIED = [
    (2, "N2.json", "N2",
     "three-site N2 with a charged centre-of-mass site. Its pseudo-atoms are already in "
     "the built-in MFI force field, so this is the one added adsorbate the pinned "
     "fixtures could in principle carry too"),
    (3, "water.json", "water",
     "TIP5P-Ew. Read this one carefully: with ChargeMethod=None a water loading is "
     "Lennard-Jones on the oxygen site alone, and water in a polar framework is "
     "electrostatics-dominated. It is a humidity axis, not a humidity prediction"),
    (5, "propane.json", "propane"),
    (6, "butane.json", "butane"),
    (7, "pentane.json", "pentane"),
    (8, "hexane.json", "hexane"),
    (9, "heptane.json", "heptane"),
    (10, "octane.json", "octane"),
    (11, "nonane.json", "nonane"),
    (12, "2-methylpentane.json", "2-methylpentane"),
    (13, "3-methylpentane.json", "3-methylpentane"),
    (14, "22-dimethylbutane.json", "22-dimethylbutane"),
    (15, "23-dimethylbutane.json", "23-dimethylbutane"),
    (16, "benzene.json", "benzene"),
    (17, "C2H2.json", "C2H2"),
]

# TraPPE ethane is two united-atom CH3 sites at the TraPPE C-C bond length; the CH3
# pseudo-atom and the harmonic bond form are RASPA3's own, taken from butane.json.
ETHANE = {
    "CriticalTemperature": 305.32,
    "CriticalPressure": 4872000.0,
    "AcentricFactor": 0.099,
    "Type": "flexible",
    "pseudoAtoms": [["CH3", [0.0, 0.0, 0.0]], ["CH3", [0.0, 0.0, 1.54]]],
    "Connectivity": [[0, 1]],
    "Bonds": [[["CH3", "CH3"], "HARMONIC", [96500.0, 1.54]]],
}

# Single-site Lennard-Jones noble gases. Argon is the canonical LJ argon; krypton and
# xenon are the values RASPA2's TraPPE file carries, from the Talu-Myers fit.
NOBLE = {
    18: ("argon", "Ar", 39.948, 119.8, 3.405,
         "single-site Lennard-Jones argon (classic LJ parameters)"),
    19: ("krypton", "Kr", 83.798, 162.58, 3.6274,
         "single-site Lennard-Jones krypton, O. Talu and A. L. Myers, AIChE J. 2001, 47, "
         "1160-1168"),
    20: ("xenon", "Xe", 131.293, 226.14, 3.949,
         "single-site Lennard-Jones xenon, O. Talu and A. L. Myers, AIChE J. 2001, 47, "
         "1160-1168"),
}
NOBLE_CRITICAL = {"argon": (150.687, 4863000.0, -0.002),
                  "krypton": (209.48, 5525000.0, -0.001),
                  "xenon": (289.733, 5842000.0, 0.002)}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find(root: Path, name: str) -> Path:
    hits = sorted(glob.glob(str(root / "**" / name), recursive=True))
    if not hits:
        raise SystemExit(f"{name} is not anywhere under {root}")
    return Path(hits[0])


# RASPA3's examples do not agree with each other, and taking whichever force field glob
# order happened to reach first is how you ship the wrong parameter. The united-atom
# quaternary carbon `C` is the case that bit: the alkane examples give it the TraPPE value
# (eps 0.8 K, sigma 6.38 A, Dubbeldam 2004), while an unrelated MOF example defines a
# guest atom of the same name at 52.83 K / 3.43 A. So the chemistry-specific examples are
# searched first, in a fixed order, and only then everything else.
# N_n2 is the same failure a second time: `data/forcefields/example_molecule_forcefield`
# declares the pseudo-atom but gives it no Lennard-Jones row at all, so it would have been
# shipped as a charge-only site and N2 would have adsorbed nothing.
PREFERRED = (
    "examples/basic/12_mc_henry_coefficient_of_co2_n2_methane_in_mfi/force_field.json",
    "examples/basic/9_mc_adsorption_of_butane_in_mfi/force_field.json",
    "examples/non_basic/8_mc_adsorption_c6_isomers_in_mfi/force_field.json",
    "examples/non_basic/5_md_benzene_in_irmof_1/force_field.json",
    "examples/external_fields/1_mc_water_in_cylinder_channel/force_field.json",
    "examples/density_grids/5_mc_adsorption_of_c2h2_in_cpl_1_split_density_equitable_binning/"
    "force_field.json",
    "examples/basic/2_mc_adsorption_of_co2_in_mfi/force_field.json",
)


def guest_blocks(root: Path, needed: set[str]) -> tuple[list, list]:
    """Every guest pseudo-atom and self-interaction these definitions name, from RASPA3."""
    atoms: dict[str, dict] = {}
    interactions: dict[str, dict] = {}
    ordered = [str(root / rel) for rel in PREFERRED if (root / rel).is_file()]
    ordered += [p for p in sorted(glob.glob(str(root / "**" / "force_field.json"),
                                            recursive=True)) if p not in ordered]
    for path in ordered:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        selves = {item["name"]: item for item in data.get("SelfInteractions", [])}
        for atom in data.get("PseudoAtoms", []):
            name = atom.get("name")
            if name in needed and not atom.get("framework") and name not in atoms:
                where = str(Path(path).relative_to(root))
                atoms[name] = dict(atom, raspa3_source_file=where)
                # A massless, LJ-free site -- water's lone pairs, N2's centre of mass --
                # carries charge and nothing else, so RASPA3's force fields give it no
                # SelfInteractions row at all. The built-in MFI fixture spells that case
                # out explicitly as type "none", and copying that shape keeps every guest
                # atom present in the merged force field rather than silently dropped.
                interactions[name] = (
                    dict(selves[name], raspa3_source_file=where) if name in selves
                    else {"name": name, "type": "none", "parameters": [0.0, 1.0],
                          "raspa3_source_file": where,
                          "source": "charge-only site: no Lennard-Jones interaction"})
    missing = needed - set(atoms)
    if missing:
        raise SystemExit(f"no RASPA3 force field defines the guest pseudo-atoms {sorted(missing)}")
    return ([atoms[k] for k in sorted(atoms)], [interactions[k] for k in sorted(interactions)])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--raspa", required=True, help="RASPA3 source root (has data/ and examples/)")
    arguments = parser.parse_args()
    root = Path(arguments.raspa).expanduser().resolve()

    definitions = OUT / "definitions"
    definitions.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, dict] = {}
    needed: set[str] = set()

    for entry in COPIED:
        code, basename, name = entry[0], entry[1], entry[2]
        note = entry[3] if len(entry) > 3 else None
        source = find(root, basename)
        target = definitions / basename
        shutil.copy(source, target)
        payload = json.loads(target.read_text(encoding="utf-8"))
        needed.update(site[0] for site in payload["pseudoAtoms"])
        manifest[str(code)] = {
            "name": name, "definition": basename, "origin": "copied_from_raspa3",
            "raspa3_path": str(source.relative_to(root)),
            "sha256": sha256(target), "sites": len(payload["pseudoAtoms"]),
            "molecule_type": payload.get("Type"),
            "note": note or (f"{name}, copied verbatim from RASPA3's own "
                             f"{source.relative_to(root)}"),
        }

    target = definitions / "ethane.json"
    target.write_text(json.dumps(ETHANE, indent=2) + "\n", encoding="utf-8")
    needed.update(site[0] for site in ETHANE["pseudoAtoms"])
    manifest["4"] = {
        "name": "ethane", "definition": "ethane.json", "origin": "constructed",
        "sha256": sha256(target), "sites": 2, "molecule_type": "flexible",
        "note": "TraPPE-UA ethane, two CH3 united-atom sites at the TraPPE C-C bond "
                "length. NOT a RASPA3 file: RASPA3's data directory has no ethane. The "
                "CH3 pseudo-atom and the harmonic bond form are RASPA3's own, taken "
                "unmodified from butane.json (M. G. Martin and J. I. Siepmann, J. Phys. "
                "Chem. B 1998, 102, 2569-2577)",
    }

    noble_atoms, noble_interactions = [], []
    for code, (name, element, mass, epsilon, sigma, note) in NOBLE.items():
        critical_t, critical_p, acentric = NOBLE_CRITICAL[name]
        payload = {
            "CriticalTemperature": critical_t, "CriticalPressure": critical_p,
            "AcentricFactor": acentric, "Type": "rigid",
            "pseudoAtoms": [[element, [0.0, 0.0, 0.0]]],
        }
        target = definitions / f"{name}.json"
        target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        noble_atoms.append({"name": element, "framework": False, "print_to_output": True,
                            "element": element, "print_as": element, "mass": mass,
                            "charge": 0.0, "source": note})
        noble_interactions.append({"name": element, "type": "lennard-jones",
                                   "parameters": [epsilon, sigma], "source": note})
        manifest[str(code)] = {
            "name": name, "definition": f"{name}.json", "origin": "constructed",
            "sha256": sha256(target), "sites": 1, "molecule_type": "rigid",
            "note": f"{note}. NOT a RASPA3 file: RASPA3's data directory has no noble "
                    f"gases, so this was written from the cited literature",
        }

    # The two PINNED built-in adsorbates are not in COPIED -- their codes belong to
    # `workers/_raspa_library.py` and must not be redefined -- but every fixture this
    # library ships still has to be able to run them, and the worker's own fixture check
    # only looks for the definition FILE. A force field without CH4 in it passes that
    # check and then dies inside RASPA with "unknown pseudo-atom 'CH4'". So the built-in
    # guest atoms are lifted from the accepted MFI fixture, which is where they are pinned.
    for name in ("methane.json", "CO2.json"):
        payload = json.loads((BUILTIN_FIXTURE / name).read_text(encoding="utf-8"))
        needed.update(site[0] for site in payload["pseudoAtoms"])
    atoms, interactions = guest_blocks(root, needed)
    force_field = {
        "_comment": "Guest-side blocks only. A framework fixture's force_field.json is "
                    "its own framework pseudo-atoms plus everything here. Every entry "
                    "below carries the RASPA3 file it was lifted from, except the noble "
                    "gases, whose source field names the paper instead.",
        "MixingRule": "Lorentz-Berthelot",
        "TruncationMethod": "shifted",
        "TailCorrections": False,
        "PseudoAtoms": atoms + noble_atoms,
        "SelfInteractions": interactions + noble_interactions,
    }
    path = OUT / "guest_force_field.json"
    path.write_text(json.dumps(force_field, indent=2) + "\n", encoding="utf-8")

    (OUT / "manifest.json").write_text(
        json.dumps({
            "raspa3_source_root": str(root),
            "guest_force_field_sha256": sha256(path),
            "guest_pseudo_atoms": sorted({a["name"] for a in force_field["PseudoAtoms"]}),
            "adsorbates": manifest,
        }, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{len(manifest)} adsorbate definitions -> {definitions}")
    print(f"guest pseudo-atoms: {sorted({a['name'] for a in force_field['PseudoAtoms']})}")


if __name__ == "__main__":
    main()
