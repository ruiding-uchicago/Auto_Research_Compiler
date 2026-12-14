#!/usr/bin/env python3
"""Turn the frozen IZA CIFs into ONE shared RASPA fixture and one library entry each.

RUN THIS WITH A RICHER INTERPRETER THAN THE ENGINE'S
----------------------------------------------------
    $PHYSROUTE_UMA_PYTHON library/tools/build_zeolite_fixture.py

Same reason as `tools/raspa_framework_entry.py`: a CIF stores an asymmetric unit plus
symmetry operations, and expanding it needs a crystallography library the engine's
interpreter does not have. This is an offline generator; its output is data the worker
only reads.

ONE FIXTURE, NOT 255 COPIES
---------------------------
`workers/raspa3_gcmc.py` stages a run by copying exactly three files out of the entry's
fixture directory: `force_field.json`, the adsorbate definition, and the entry's own CIF.
Nothing says those three have to be alone in there. Every all-silica zeolite has the same
two atom types, so all 255+ entries name the SAME fixture directory and differ only in
their `cif` field -- one force field, one copy of each adsorbate definition, and one CIF
per topology. No code change, no per-framework duplication.

THE CIFs ARE REWRITTEN, NOT COPIED
----------------------------------
RASPA matches a framework atom to a pseudo-atom by the CIF's `_atom_site_label`, and IZA
labels its sites `T1`, `O1`, `O2`... So each CIF is expanded to P1 and rewritten with the
element symbol as the label, in the same shape as the built-in MFI fixture. That is what
makes a single two-atom-type force field serve every topology: after the rewrite every
framework atom in all 255 files is called either `Si` or `O`.

WHY THIS FAMILY
---------------
`raspa3_gcmc`'s own exclusions say ChargeMethod=None "for an uncharged all-silica
framework ... is exact". These frameworks are the case where the engine's dominant
approximation is not an approximation. The force field below is Lennard-Jones only, with
the framework charges set to ZERO rather than carried and ignored, so the model on disk
is the model that runs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

LANE = Path(__file__).resolve().parents[2]

# TraPPE-zeo Lennard-Jones for all-silica frameworks. These are the SAME numbers the
# pinned MFI_SI fixture carries, so a loading computed on this library and a loading
# computed on the built-in framework are the same model. The charges Bai's model carries
# (O -1.025, Si +2.05) are dropped rather than reproduced: ChargeMethod=None would not sum
# them anyway, and an uncharged framework on disk is an honest description of what runs.
ZEOLITE_SOURCE = ("P. Bai, M. Tsapatsis, J. I. Siepmann, J. Phys. Chem. C 2013, 117, "
                  "24375-24387 (TraPPE-zeo Lennard-Jones); framework charges set to zero "
                  "because raspa3_gcmc runs ChargeMethod=None, for which an uncharged "
                  "all-silica framework is exact")
FRAMEWORK_ATOMS = [
    {"name": "Si", "framework": True, "print_to_output": True, "element": "Si",
     "print_as": "Si", "mass": 28.0855, "charge": 0.0, "source": ZEOLITE_SOURCE},
    {"name": "O", "framework": True, "print_to_output": True, "element": "O",
     "print_as": "O", "mass": 15.9994, "charge": 0.0, "source": ZEOLITE_SOURCE},
]
FRAMEWORK_INTERACTIONS = [
    {"name": "Si", "type": "lennard-jones", "parameters": [22.0, 2.3],
     "source": ZEOLITE_SOURCE},
    {"name": "O", "type": "lennard-jones", "parameters": [53.0, 3.3],
     "source": ZEOLITE_SOURCE},
]
MASS = {"Si": 28.0855, "O": 15.9994}

# raspa3_gcmc's declared ceiling on `unit_cells_per_side`, and twice its 12 A cutoff.
# A framework whose shortest perpendicular width times MAX_CELLS is under MINIMUM_IMAGE_A
# cannot satisfy minimum image at any box size the contract allows, and saying so in the
# manifest is cheaper than a refusal after dispatch.
MAX_CELLS = 5
MINIMUM_IMAGE_A = 24.0

CIF_TEMPLATE = """data_{name}

# Idealised all-silica framework type {code}, from the IZA-SC Database of Zeolite
# Structures (Ch. Baerlocher and L. B. McCusker), https://www.iza-structure.org/databases/
# IZA's own header: "The atom coordinates and the cell parameters were optimized with
# DLS76 assuming a pure SiO2 composition."
#
# Rewritten to P1 for RASPA by library/tools/build_zeolite_fixture.py: the symmetry
# operations are applied here, every site label is the element symbol so a single shared
# force field covers every topology, and the charges are zero.
#
# source CIF sha256 {source_sha256}

_cell_length_a    {a:.6f}
_cell_length_b    {b:.6f}
_cell_length_c    {c:.6f}
_cell_angle_alpha {alpha:.6f}
_cell_angle_beta  {beta:.6f}
_cell_angle_gamma {gamma:.6f}

_symmetry_cell_setting          triclinic
_symmetry_space_group_name_Hall 'P 1'
_symmetry_space_group_name_H-M  'P 1'
_symmetry_Int_Tables_number     1

loop_
_symmetry_equiv_pos_as_xyz
 'x,y,z'

loop_
_atom_site_label
_atom_site_type_symbol
_atom_site_fract_x
_atom_site_fract_y
_atom_site_fract_z
_atom_site_charge
{sites}"""


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:                                                     # noqa: C901
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--source", default=str(LANE / "library/zeolites/source_cif"))
    parser.add_argument("--fixture", default=str(LANE / "library/zeolites/fixture"))
    parser.add_argument("--adsorbates", default=str(LANE / "library/adsorbates"))
    parser.add_argument("--manifest", default=str(LANE / "library/zeolites/manifest.json"))
    arguments = parser.parse_args()

    import numpy as np
    from ase.io import read

    source = Path(arguments.source)
    fixture = Path(arguments.fixture)
    fixture.mkdir(parents=True, exist_ok=True)

    adsorbates = Path(arguments.adsorbates)
    guest = json.loads((adsorbates / "guest_force_field.json").read_text(encoding="utf-8"))
    # RASPA3 refuses a force field carrying a key it does not know -- `[ForceField Error]:
    # Unknown input '_comment'` and the run dies before it starts. So the provenance
    # bookkeeping stays in `library/adsorbates/guest_force_field.json`, which RASPA never
    # reads, and is stripped out of the copy that does get loaded. Only the keys the
    # accepted MFI fixture uses survive.
    ATOM_KEYS = ("name", "framework", "print_to_output", "element", "print_as", "mass",
                 "charge", "source")
    INTERACTION_KEYS = ("name", "type", "parameters", "source")

    def strip(items, keys):
        return [{k: item[k] for k in keys if k in item} for item in items]

    force_field = {
        "MixingRule": "Lorentz-Berthelot",
        "TruncationMethod": "shifted",
        "TailCorrections": False,
        "PseudoAtoms": FRAMEWORK_ATOMS + strip(guest["PseudoAtoms"], ATOM_KEYS),
        "SelfInteractions": (FRAMEWORK_INTERACTIONS
                             + strip(guest["SelfInteractions"], INTERACTION_KEYS)),
    }
    # Framework and guest atom types share one namespace in RASPA. `Si` and `O` collide
    # with nothing the adsorbate library ships, but that is a fact about the current guest
    # set, not a guarantee, and a silent collision would replace a guest's parameters with
    # the framework's.
    clash = {atom["name"] for atom in guest["PseudoAtoms"]} & {"Si", "O"}
    if clash:
        raise SystemExit(f"the guest force field defines {sorted(clash)}, which collides "
                         f"with the all-silica framework atom types")
    (fixture / "force_field.json").write_text(
        json.dumps(force_field, indent=2) + "\n", encoding="utf-8")
    for definition in sorted((adsorbates / "definitions").glob("*.json")):
        shutil.copy(definition, fixture / definition.name)
    # methane and CO2 are the pinned built-in adsorbates: their definitions live in the
    # accepted MFI fixture and every framework has to carry a copy or the worker refuses
    # the pair by name.
    builtin = LANE / "studies/co2_ch4_separation/fixtures/MFI"
    for name in ("methane.json", "CO2.json"):
        shutil.copy(builtin / name, fixture / name)

    metadata_path = LANE / "library/zeolites/iza_metadata.json"
    metadata = (json.loads(metadata_path.read_text(encoding="utf-8"))["frameworks"]
                if metadata_path.is_file() else {})

    entries, skipped = {}, {}
    for cif in sorted(source.glob("*.cif")):
        code = cif.stem.replace("STAR-", "*")
        name = f"IZA_{cif.stem}"
        try:
            atoms = read(str(cif))
        except Exception as error:                                       # noqa: BLE001
            skipped[code] = f"ase could not read the CIF: {type(error).__name__}: {error}"
            continue
        symbols = atoms.get_chemical_symbols()
        stray = sorted(set(symbols) - {"Si", "O"})
        if stray:
            # The shared force field has exactly two atom types. A framework carrying
            # anything else would silently run against undefined pseudo-atoms.
            skipped[code] = (f"not pure SiO2: the expanded cell contains {stray}, which "
                             f"the shared two-atom-type force field does not define")
            continue
        cell = np.asarray(atoms.get_cell(), dtype=float)
        volume = abs(float(np.linalg.det(cell)))
        if volume <= 1.0:
            skipped[code] = f"degenerate cell, volume {volume:.4g} A^3"
            continue
        widths = [volume / float(np.linalg.norm(np.cross(cell[(i + 1) % 3],
                                                         cell[(i + 2) % 3])))
                  for i in range(3)]
        shortest = min(widths)
        fractional = np.asarray(atoms.get_scaled_positions(wrap=True), dtype=float)
        counts = {"Si": symbols.count("Si"), "O": symbols.count("O")}
        mass = sum(MASS[element] * number for element, number in counts.items())

        lengths = atoms.cell.cellpar()
        rows = "".join(
            f"{symbol:<4s} {symbol:<4s} {point[0]:12.8f} {point[1]:12.8f} "
            f"{point[2]:12.8f}   0.0\n"
            for symbol, point in zip(symbols, fractional))
        target = fixture / f"{name}.cif"
        target.write_text(CIF_TEMPLATE.format(
            name=name, code=code, source_sha256=sha256(cif),
            a=lengths[0], b=lengths[1], c=lengths[2],
            alpha=lengths[3], beta=lengths[4], gamma=lengths[5], sites=rows),
            encoding="utf-8")

        info = metadata.get(code, {})
        aperture = info.get("max_ring")
        diffuse = info.get("sphere_diffuse_A")
        entries[code] = {
            "entry": {
                "name": name,
                "cif": f"{name}.cif",
                "fixture": "library/zeolites/fixture",
                "shortest_cell_A": round(shortest, 4),
                "unit_cell_g_per_mol": round(mass, 6),
                "formula": f"Si{counts['Si']}O{counts['O']}",
                "charge_method": "None",
                "note": (
                    f"IZA framework type {code}, idealised all-silica, DLS76-optimised, "
                    f"from the IZA-SC Database of Zeolite Structures. "
                    f"{len(symbols)} atoms in the unit cell, volume {volume:.1f} A^3"
                    + (f", largest ring {aperture}" if aperture else "")
                    + (f", largest sphere that can diffuse along a/b/c "
                       f"{diffuse[0]}/{diffuse[1]}/{diffuse[2]} A" if diffuse else "")
                    + ". Uncharged all-silica framework, so ChargeMethod=None is exact "
                      "and the generic-UFF caveat does not apply: the framework "
                      "Lennard-Jones parameters are TraPPE-zeo, not UFF"),
            },
            "iza_code": code,
            "atom_count": len(symbols),
            "volume_A3": round(volume, 4),
            "cell_widths_A": [round(w, 4) for w in widths],
            "source_cif_sha256": sha256(cif),
            "fixture_cif_sha256": sha256(target),
            "max_ring": aperture,
            "ring_sizes": info.get("ring_sizes"),
            "channel_dimensionality": info.get("channel_dimensionality"),
            "sphere_included_A": info.get("sphere_included_A"),
            "sphere_diffuse_A": diffuse,
            "accessible_volume_percent": info.get("accessible_volume_percent"),
            "framework_density_T_per_1000A3": info.get("framework_density_T_per_1000A3"),
            "min_cells_for_minimum_image": -(-MINIMUM_IMAGE_A // shortest),
            "runnable_within_declared_box": shortest * MAX_CELLS >= MINIMUM_IMAGE_A,
        }

    for record in entries.values():
        value = record["min_cells_for_minimum_image"]
        record["min_cells_for_minimum_image"] = int(value) if value is not None else None

    (Path(arguments.manifest)).write_text(json.dumps({
        "source": "IZA-SC Database of Zeolite Structures, idealised all-silica CIFs",
        "fixture": "library/zeolites/fixture",
        "force_field_sha256": sha256(fixture / "force_field.json"),
        "framework_model": ZEOLITE_SOURCE,
        "count": len(entries),
        "skipped": skipped,
        "frameworks": entries,
    }, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    runnable = sum(1 for e in entries.values() if e["runnable_within_declared_box"])
    print(f"{len(entries)} all-silica frameworks -> {fixture}")
    print(f"  skipped {len(skipped)}: "
          + ", ".join(sorted(skipped)[:12]) + ("..." if len(skipped) > 12 else ""))
    print(f"  {runnable} satisfy minimum image at unit_cells_per_side <= {MAX_CELLS}; "
          f"{len(entries) - runnable} cannot at any allowed box size")


if __name__ == "__main__":
    main()
