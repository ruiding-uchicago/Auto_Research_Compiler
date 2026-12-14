#!/usr/bin/env python3
"""Turn a CIF into a `_raspa_library_extra.json` framework entry and a force field.

RUN THIS WITH A RICHER INTERPRETER THAN THE ENGINE'S
----------------------------------------------------
    $PHYSROUTE_UMA_PYTHON tools/raspa_framework_entry.py --cif X.cif

`raspa3_gcmc` runs on $PHYSROUTE_SYSTEM_PYTHON, which has no ase and no pymatgen. A CIF
stores an asymmetric unit plus a list of symmetry operations, so without a
crystallography library you cannot count the atoms in the unit cell, cannot sum their
masses, and cannot expand a structure at all. That is exactly why `workers/_raspa_library.py`
TABULATES `unit_cell_g_per_mol` and `shortest_cell_A` instead of deriving them at run time,
and why this generator is a separate offline tool: it is run once per framework and its
output is data the worker only reads. This tool needs ase (3.27 in that environment); the
worker needs neither it nor this file.

WHAT IT COMPUTES (rather than asks for)
---------------------------------------
  * the unit-cell molar mass, after applying the CIF's symmetry operations
  * the SHORTEST PERPENDICULAR WIDTH of the cell, min over i of V / |a_j x a_k|. This is
    what the minimum-image gate needs. It is NOT a lattice parameter: for a non-orthogonal
    cell a 30 A axis can have a perpendicular width of 12 A, and taking the axis length
    would pass a box that violates minimum image in that direction.
  * the chemical formula for the unit cell, elements in CIF label order
  * the number of atoms in the unit cell

FORCE FIELD
-----------
A CIF alone is not runnable: RASPA needs Lennard-Jones parameters for every framework atom
type and a molecule definition for the guest. With `--assemble` this tool writes a
`force_field.json` in the same shape as the accepted fixtures, giving every framework
pseudo-atom generic UFF parameters by element (Rappe et al., JACS 1992, 114, 10024) and
copying the guest blocks verbatim from the built-in MFI fixture so the adsorbate side stays
the pinned literature model. A generic force field is the dominant error in this kind of
screen: a loading computed on one is a screening number, not a prediction, and a framework
whose host-guest chemistry matters should bring its own parameters.

USAGE
-----
    # print an entry, computed from the CIF, ready to paste
    python tools/raspa_framework_entry.py --cif path/to/UiO-66.cif

    # build the fixture directory next to the CIF and add the entry to the side file
    python tools/raspa_framework_entry.py --cif path/to/UiO-66.cif --assemble --write
"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import sys
from pathlib import Path

LANE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LANE / "workers"))

import _raspa_library as library  # noqa: E402

# kcal/mol expressed in kelvin: 4184 J/mol divided by the gas constant. RASPA takes
# Lennard-Jones epsilon in K and sigma in Angstrom; UFF is published as a well depth D in
# kcal/mol and a minimum-energy distance x in Angstrom, so sigma = x / 2**(1/6).
KCAL_PER_MOL_IN_K = 503.2195
SIGMA_FROM_X = 2.0 ** (-1.0 / 6.0)

# element -> (standard atomic weight, UFF D in kcal/mol, UFF x in Angstrom).
#
# The weights are the IUPAC values the RASPA force fields themselves use (O 15.9994,
# Si 28.0855, C 12.0107, H 1.00794), not the latest revision, so that a mass computed here
# agrees with the mass in the force field the run actually loads. The UFF columns are
# Rappe et al., J. Am. Chem. Soc. 1992, 114, 10024-10035, Table 1, taking the standard
# hybridisation for each element.
ELEMENTS = {
    "H": (1.00794, 0.044, 2.886),    "He": (4.002602, 0.056, 2.362),
    "Li": (6.941, 0.025, 2.451),     "Be": (9.012182, 0.085, 2.745),
    "B": (10.811, 0.180, 4.083),     "C": (12.0107, 0.105, 3.851),
    "N": (14.0067, 0.069, 3.660),    "O": (15.9994, 0.060, 3.500),
    "F": (18.9984032, 0.050, 3.364), "Ne": (20.1797, 0.042, 3.243),
    "Na": (22.98977, 0.030, 2.983),  "Mg": (24.3050, 0.111, 3.021),
    "Al": (26.9815386, 0.505, 4.499), "Si": (28.0855, 0.402, 4.295),
    "P": (30.973762, 0.305, 4.147),  "S": (32.065, 0.274, 4.035),
    "Cl": (35.453, 0.227, 3.947),    "Ar": (39.948, 0.185, 3.868),
    "K": (39.0983, 0.035, 3.812),    "Ca": (40.078, 0.238, 3.399),
    "Sc": (44.955912, 0.019, 3.295), "Ti": (47.867, 0.017, 3.175),
    "V": (50.9415, 0.016, 3.144),    "Cr": (51.9961, 0.015, 3.023),
    "Mn": (54.938045, 0.013, 2.961), "Fe": (55.845, 0.013, 2.912),
    "Co": (58.933195, 0.014, 2.872), "Ni": (58.6934, 0.015, 2.834),
    "Cu": (63.546, 0.005, 3.495),    "Zn": (65.38, 0.124, 2.763),
    "Ga": (69.723, 0.415, 4.383),    "Ge": (72.64, 0.379, 4.280),
    "As": (74.92160, 0.309, 4.230),  "Se": (78.96, 0.291, 4.205),
    "Br": (79.904, 0.251, 4.189),    "Kr": (83.798, 0.220, 4.141),
    "Rb": (85.4678, 0.040, 4.114),   "Sr": (87.62, 0.235, 3.641),
    "Y": (88.90585, 0.072, 3.345),   "Zr": (91.224, 0.069, 3.124),
    "Nb": (92.90638, 0.059, 3.165),  "Mo": (95.96, 0.056, 3.052),
    "Ru": (101.07, 0.056, 2.963),    "Rh": (102.90550, 0.053, 2.929),
    "Pd": (106.42, 0.048, 2.899),    "Ag": (107.8682, 0.036, 3.148),
    "Cd": (112.411, 0.228, 2.848),   "In": (114.818, 0.599, 4.463),
    "Sn": (118.710, 0.567, 4.392),   "Sb": (121.760, 0.449, 4.420),
    "Te": (127.60, 0.398, 4.470),    "I": (126.90447, 0.339, 4.500),
    "Xe": (131.293, 0.332, 4.404),   "Cs": (132.9054519, 0.045, 4.517),
    "Ba": (137.327, 0.364, 3.703),   "La": (138.90547, 0.017, 3.522),
    "Ce": (140.116, 0.013, 3.556),   "Pr": (140.90765, 0.010, 3.612),
    "Nd": (144.242, 0.010, 3.575),
    "Sm": (150.36, 0.008, 3.520),    "Eu": (151.964, 0.008, 3.496),
    "Gd": (157.25, 0.009, 3.368),    "Tb": (158.92535, 0.007, 3.451),
    "Dy": (162.500, 0.007, 3.428),   "Ho": (164.93032, 0.007, 3.409),
    "Er": (167.259, 0.007, 3.391),   "Tm": (168.93421, 0.006, 3.374),
    "Yb": (173.054, 0.228, 3.355),   "Lu": (174.9668, 0.041, 3.640),
    "Hf": (178.49, 0.072, 2.798),    "Ta": (180.94788, 0.081, 2.824),
    "W": (183.84, 0.067, 2.734),     "Re": (186.207, 0.066, 2.632),
    "Os": (190.23, 0.037, 3.120),    "Ir": (192.217, 0.073, 2.840),
    "Pt": (195.084, 0.080, 2.754),   "Au": (196.966569, 0.039, 3.293),
    "Hg": (200.59, 0.385, 2.705),    "Pb": (207.2, 0.663, 4.297),
    "Bi": (208.98040, 0.518, 4.370),
}

UFF_SOURCE = "UFF: A. K. Rappe et al., J. Am. Chem. Soc. 1992, 114, 10024-10035"


def normalise_element(token: str) -> str:
    """'Zn1' / 'O2-' / 'SI' -> 'Zn' / 'O' / 'Si'."""
    letters = "".join(character for character in token if character.isalpha())
    for width in (2, 1):
        candidate = letters[:width].capitalize()
        if candidate in ELEMENTS:
            return candidate
    raise SystemExit(f"cannot map the atom-site token {token!r} to an element; "
                     f"tools/raspa_framework_entry.py knows {len(ELEMENTS)} elements and "
                     f"this is not one of them")


def cif_sites(path: Path) -> list[tuple[str, str, float]]:
    """(label, element, charge) for every row of the CIF's atom-site loop, in file order.

    Read straight from the text rather than from the parsed structure, because the
    force field has to key its pseudo-atoms on the CIF's own `_atom_site_label` strings --
    RASPA matches framework atoms to pseudo-atoms by that label, so 'Zn1' and 'Zn' are
    different atom types even though they are the same element.
    """
    rows: list[tuple[str, str, float]] = []
    tags: list[str] = []
    in_loop = False
    reading = False
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            in_loop = reading = False
            tags = []
            continue
        if line.lower() == "loop_":
            in_loop, reading, tags = True, False, []
            continue
        if line.startswith("_"):
            if in_loop and not reading:
                tags.append(line.split()[0].lower())
            else:
                in_loop = reading = False
                tags = []
            continue
        if in_loop and tags and "_atom_site_label" in tags:
            reading = True
            fields = shlex.split(line)
            if len(fields) < len(tags):
                continue
            record = dict(zip(tags, fields))
            label = record["_atom_site_label"]
            element = normalise_element(
                record.get("_atom_site_type_symbol") or label)
            try:
                charge = float(record.get("_atom_site_charge", 0.0))
            except ValueError:
                charge = 0.0
            rows.append((label, element, charge))
        elif in_loop:
            reading = False
    if not rows:
        raise SystemExit(f"{path} has no _atom_site_label loop")
    return rows


def cell_metrics(path: Path) -> tuple[list[str], float, float, int]:
    """(expanded element list, shortest perpendicular width in A, cell volume, atom count).

    The symmetry expansion is the whole reason this tool needs ase.
    """
    try:
        import numpy as np
        from ase.io import read
    except ImportError as error:                                        # noqa: BLE001
        raise SystemExit(
            f"{error}. Run this with an interpreter that has ase, for example "
            f"$PHYSROUTE_UMA_PYTHON -- the engine's own "
            f"$PHYSROUTE_SYSTEM_PYTHON has no crystallography library, which is why this "
            f"generator exists")
    atoms = read(str(path))
    cell = np.asarray(atoms.get_cell(), dtype=float)
    volume = abs(float(np.linalg.det(cell)))
    if volume <= 0.0:
        raise SystemExit(f"{path} has a degenerate unit cell")
    # V / |a_j x a_k| is the distance between the two faces spanned by a_j and a_k, which
    # is the width the minimum-image convention is about. For an orthorhombic cell it
    # coincides with the lattice parameters; for anything sheared it does not.
    widths = [volume / float(np.linalg.norm(np.cross(cell[(i + 1) % 3], cell[(i + 2) % 3])))
              for i in range(3)]
    return atoms.get_chemical_symbols(), min(widths), volume, len(atoms)


def framework_entry(cif: Path, code: int, name: str, fixture: Path) -> dict:
    sites = cif_sites(cif)
    symbols, shortest, volume, natoms = cell_metrics(cif)

    counts: dict[str, int] = {}
    for symbol in symbols:
        element = normalise_element(symbol)
        counts[element] = counts.get(element, 0) + 1
    mass = sum(ELEMENTS[element][0] * number for element, number in counts.items())

    # Formula elements in the order the CIF introduces them, which is how the built-in
    # entries are written (Si96O192, Zn32O104C192H96) and is stable for a given file.
    ordered = []
    for _, element, _ in sites:
        if element not in ordered:
            ordered.append(element)
    for element in counts:
        if element not in ordered:
            ordered.append(element)
    formula = "".join(f"{element}{counts[element]}" for element in ordered
                      if counts.get(element))

    try:
        recorded_fixture = str(fixture.resolve().relative_to(LANE))
    except ValueError:
        recorded_fixture = str(fixture.resolve())

    return {
        "entry": {
            "name": name,
            "cif": cif.name,
            "fixture": recorded_fixture,
            "shortest_cell_A": round(shortest, 4),
            "unit_cell_g_per_mol": round(mass, 6),
            "formula": formula,
            "charge_method": "None",
            "note": (f"generated by tools/raspa_framework_entry.py from {cif.name}: "
                     f"{natoms} atoms in the unit cell, cell volume {volume:.2f} A^3. "
                     f"Framework Lennard-Jones parameters are generic UFF by element"),
        },
        "code": code,
        "sites": sites,
        "atom_count": natoms,
        "volume_A3": volume,
        "shortest_cell_A": shortest,
        "unit_cell_g_per_mol": mass,
        "counts": counts,
    }


def force_field(sites: list[tuple[str, str, float]]) -> dict:
    """A RASPA force field for these framework atom types, in the fixtures' own shape.

    Framework pseudo-atoms get UFF by element; the guest pseudo-atoms and their self
    interactions are copied verbatim from the built-in MFI fixture, so methane, CO2 and N2
    keep the literature models the accepted runs used.
    """
    reference_path = os.path.join(library.FRAMEWORKS[0]["fixture"], "force_field.json")
    with open(reference_path, "r", encoding="utf-8") as handle:
        reference = json.load(handle)
    guest_atoms = [atom for atom in reference["PseudoAtoms"] if not atom.get("framework")]
    guest_names = {atom["name"] for atom in guest_atoms}
    guest_interactions = [item for item in reference["SelfInteractions"]
                          if item["name"] in guest_names]

    pseudo_atoms, interactions, seen = [], [], set()
    for label, element, charge in sites:
        if label in seen:
            continue
        seen.add(label)
        if label in guest_names:
            raise SystemExit(f"the CIF's atom label {label!r} collides with a guest "
                             f"pseudo-atom of the same name; rename it in the CIF")
        mass, well_depth, minimum_distance = ELEMENTS[element]
        pseudo_atoms.append({
            "name": label,
            "framework": True,
            "print_to_output": True,
            "element": element,
            "print_as": element,
            "mass": mass,
            "charge": charge,
            "source": UFF_SOURCE,
        })
        interactions.append({
            "name": label,
            "type": "lennard-jones",
            "parameters": [round(well_depth * KCAL_PER_MOL_IN_K, 4),
                           round(minimum_distance * SIGMA_FROM_X, 4)],
            "source": UFF_SOURCE,
        })
    return {
        "MixingRule": reference.get("MixingRule", "Lorentz-Berthelot"),
        "TruncationMethod": reference.get("TruncationMethod", "shifted"),
        "TailCorrections": reference.get("TailCorrections", False),
        "PseudoAtoms": pseudo_atoms + guest_atoms,
        "SelfInteractions": interactions + guest_interactions,
    }


def assemble(fixture: Path, cif: Path, sites) -> list[str]:
    """Make the fixture runnable: the CIF, a force field, and the guest definitions."""
    fixture.mkdir(parents=True, exist_ok=True)
    written = []
    if cif.resolve().parent != fixture.resolve():
        shutil.copy(cif, fixture / cif.name)
        written.append(str(fixture / cif.name))
    path = fixture / "force_field.json"
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(force_field(sites), handle, indent=2)
        handle.write("\n")
    written.append(str(path))
    # Every adsorbate the library knows needs its definition in this fixture, or the worker
    # refuses that pair by name. They are guest-side files with no framework content, so
    # they are copied from the fixture they already live in.
    for adsorbate in library.ADSORBATES.values():
        source = os.path.join(library.FRAMEWORKS[0]["fixture"], adsorbate["definition"])
        if os.path.isfile(source):
            shutil.copy(source, fixture / adsorbate["definition"])
            written.append(str(fixture / adsorbate["definition"]))
    return written


def write_side_file(code: int, entry: dict) -> str:
    path = Path(library.EXTRA_LIBRARY)
    payload = {}
    if path.exists():
        with open(path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
    frameworks = payload.setdefault("frameworks", {})
    frameworks[str(code)] = entry
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.write("\n")
    # Re-read it the way the worker will, so a bad entry fails here rather than at dispatch.
    import importlib
    importlib.reload(library)
    if code not in library.FRAMEWORKS:
        raise SystemExit(f"{path} was written but code {code} did not merge back")
    return str(path)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__.split("\n")[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cif", required=True, help="path to the framework CIF")
    parser.add_argument("--code", type=int, default=None,
                        help="framework code (default: the next free one)")
    parser.add_argument("--name", default=None,
                        help="framework name (default: the CIF stem). RASPA looks for "
                             "<name>.cif unless the entry's cif field says otherwise")
    parser.add_argument("--fixture", default=None,
                        help="fixture directory to record (default: the CIF's directory)")
    parser.add_argument("--assemble", action="store_true",
                        help="write force_field.json and the guest definitions into the "
                             "fixture directory, copying the CIF in if it is elsewhere")
    parser.add_argument("--write", action="store_true",
                        help=f"merge the entry into {library.EXTRA_LIBRARY} and re-read it")
    arguments = parser.parse_args()

    cif = Path(arguments.cif).expanduser().resolve()
    if not cif.is_file():
        raise SystemExit(f"no such CIF: {cif}")
    code = (arguments.code if arguments.code is not None
            else max(library.FRAMEWORKS) + 1)
    if code in library.BUILTIN_FRAMEWORK_CODES:
        raise SystemExit(f"code {code} is a built-in framework "
                         f"({library.FRAMEWORKS[code]['name']!r}) and is pinned into "
                         f"retained records; use a code above "
                         f"{max(library.BUILTIN_FRAMEWORK_CODES)}")
    name = arguments.name or cif.stem
    fixture = Path(arguments.fixture).expanduser() if arguments.fixture else cif.parent

    computed = framework_entry(cif, code, name, fixture)
    entry = computed["entry"]

    print(f"{cif}", file=sys.stderr)
    print(f"  atoms in the unit cell   {computed['atom_count']}", file=sys.stderr)
    print(f"  formula                  {entry['formula']}", file=sys.stderr)
    print(f"  unit-cell molar mass     {computed['unit_cell_g_per_mol']:.4f} g/mol",
          file=sys.stderr)
    print(f"  shortest cell width      {computed['shortest_cell_A']:.4f} A  "
          f"(minimum image needs >= 24 A across the whole box)", file=sys.stderr)
    print(f"  distinct atom labels     "
          f"{', '.join(sorted({label for label, _, _ in computed['sites']}))}",
          file=sys.stderr)

    if arguments.assemble:
        for path in assemble(fixture, cif, computed["sites"]):
            print(f"  wrote {path}", file=sys.stderr)
    if arguments.write:
        print(f"  merged into {write_side_file(code, entry)}", file=sys.stderr)
        print(f"  framework codes now {sorted(library.FRAMEWORKS)}", file=sys.stderr)

    json.dump({"frameworks": {str(code): entry}}, sys.stdout, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
