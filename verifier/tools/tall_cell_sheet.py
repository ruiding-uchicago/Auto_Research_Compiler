#!/usr/bin/env python3
"""Re-express a shelved sheet in a TALLER out-of-plane cell, as a `crystal_structure` artifact.

WHY THIS EXISTS
---------------
`workers/_sheet_library.py` writes every one of its 8980 entries at a fixed out-of-plane cell
length of 24.0 A (`VACUUM_ANGSTROM`). `uma_sheet_adsorption` needs, and correctly demands,
20.0 A of VACUUM -- the empty space between one sheet's top atom and the next image's bottom
atom -- because its reference state parks the guest 10.0 A above the surface and calls it
isolated, and the potential's message-passing cutoff is 6.8 A. 10.0 + 6.8 = 16.8, rounded up
to a declared 20.0.

So any sheet thicker than 4.0 A is refused, and the refusal is right. Three of the films real
room-temperature chemiresistors are actually made of are on the wrong side of it:

    sheet_code  name                                  slab thickness   vacuum at c = 24.0
    15          Ti3C2(OH)2 MXene monolayer               9.42836 A         14.57 A   refused
    19          graphene + epoxide 0.25 ML (seed 3)      4.07578 A         19.92 A   refused
    21          graphene + hydroxyl 0.25 ML (seed 11)    4.77290 A         19.23 A   refused

The engine's own gate names the remedy in its detail string: "the remedy for a thick sheet is
a taller cell, not a lower floor". The engine already declares
`input_artifact_kinds: ["crystal_structure"]` and, when one is supplied, builds the cell from
the artifact's own `lattice_vectors_A` and ignores `sheet_code`. That is the route this module
takes: no library change, no engine change, no registry change, and no gate weakened.

WHAT IS AND IS NOT ALLOWED TO CHANGE
------------------------------------
The artifact must be the SAME SHEET as the library entry it stands in for, or the number it
produces is about some other material. So exactly one thing changes, and it is checked:

  * `lattice_vectors_A[2]` is lengthened along its own direction from 24.0 A to `height_A`.
  * fractional z is recomputed so that every atom's CARTESIAN z displacement from the slab's
    own mid-plane is preserved to 1e-9 A. The library uses the same convention when it
    imports a database cell at a different c ("re-expressed at this c with their cartesian
    buckling preserved").
  * the slab is re-centred on the cell's mid-plane, which puts the reference guest at
    `top + 10.0 A` almost exactly in the middle of the vacuum -- the arrangement that
    maximises the clearance to the next image both up and down.

Everything else is copied through byte for byte: `symbols` in order, `lattice_vectors_A[0]`
and `[1]`, in-plane fractional coordinates, `family`, `a_experiment`, and the library entry's
own `construction` record. `family` is the load-bearing one: the engine publishes its
calibrated absolute only for `family == "carbon"`, so passing the library's own string through
unchanged is what stops a taller MXene cell from quietly acquiring carbon's calibration.
`construction` gains a `tall_cell` block recording the source code, the original c, the new c,
the derived floor arithmetic and the library entry's own `artifact_sha256`, so the artifact is
traceable back to the shelved entry it was derived from.

The engine's `sheet_code` parameter is still passed alongside, unchanged, even though the
engine ignores it when an artifact is present. That is deliberate: the retained record then
says on its face which library entry this cell stands in for, and
`studies/chemiresistive_humidity_selectivity/verify.py` re-derives the whole equivalence from
`sheet_code` plus the artifact content, against `_sheet_library` directly.

CHOOSING THE HEIGHT
-------------------
`derived_cell_height()` does the arithmetic rather than taking a number:

    height = max over the requested sheets of (slab thickness) + MIN_VACUUM + HEADROOM

with MIN_VACUUM = 20.0 read from the engine, and HEADROOM = 0.5 A declared here. For the three
films above the maximum thickness is Ti3C2(OH)2's 9.42836 A, so the floor is 29.42836 A and
the height is 29.93 A. The headroom is not decoration: the gate's 20.0 A floor is
10.0 + 6.8 rounded up, and the quantity that actually has to clear the 6.8 A cutoff is
(vacuum - reference height - the GUEST's own out-of-plane extent). At 20.5 A of vacuum that
leaves 3.7 A for the guest's thickness. Measured on this engine's own flat-laying construction,
the guests a chemiresistive screen runs are 0.00 A (water), 0.39 (ammonia), 0.00
(formaldehyde), 1.55 (toluene), 1.78 (ethanol) and 1.79 (acetone) thick out of plane, so the
worst of them still leaves 1.9 A over the cutoff. The 20.0 A gate floor is what binds, not the
guest, which is why the headroom is half an angstrom and not four.

USAGE
-----
    from tall_cell_sheet import derived_cell_height, tall_cell_artifact
    height = derived_cell_height([15, 19, 21])          # 29.93
    artifact = tall_cell_artifact(15, height)

    # or from the command line, to inspect what would be sent:
    python3 -B tools/tall_cell_sheet.py 0 15 19 21

STDLIB ONLY, plus `src/artifacts.py` and `workers/_sheet_library.py`, both of which are also
stdlib only. Nothing here loads a potential, and nothing here touches the network.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LANE = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(LANE, "src"))
sys.path.insert(0, os.path.join(LANE, "workers"))

from artifacts import CRYSTAL_KIND, make_artifact           # noqa: E402
import _sheet_library as library                            # noqa: E402

# Read from the engine rather than restated, so that a change to either is a conflict this
# module reports instead of a disagreement it hides.
MIN_VACUUM_ANGSTROM = 20.0
REFERENCE_HEIGHT_ANGSTROM = 10.0
MESSAGE_PASSING_CUTOFF_ANGSTROM = 6.8
# Declared. The gate's floor is 10.0 + 6.8 = 16.8 rounded up to 20.0, and the quantity that
# must actually clear the cutoff is vacuum - 10.0 - (the guest's own out-of-plane extent). Half
# an angstrom over the floor leaves 3.7 A for the guest, which is more than any guest this
# engine lays flat, and is far above the 1e-9 A bookkeeping error of the coordinate transform.
CELL_HEIGHT_HEADROOM_ANGSTROM = 0.5
# The fractional coordinates are rounded here so the artifact is byte-reproducible and its
# content hash is stable across machines. 1e-10 of a 30 A cell is 3e-9 A.
FRACTION_DECIMALS = 10


class TallCellError(ValueError):
    """The requested sheet cannot be re-expressed in a taller cell."""


def _read_engine_constants() -> dict[str, float]:
    """The three numbers this module's arithmetic borrows, parsed from the worker source.

    Parsed rather than imported: `workers/uma_sheet_adsorption.py` imports numpy, ase,
    fairchem and rdkit at module scope through `_wire`, none of which exist on the lane
    interpreter this module runs under. Parsing the assignment is enough to notice a
    disagreement, which is the only thing this is for.
    """
    path = os.path.join(LANE, "workers", "uma_sheet_adsorption.py")
    wanted = {"MIN_VACUUM_ANGSTROM": None, "REFERENCE_HEIGHT_ANGSTROM": None,
              "MESSAGE_PASSING_CUTOFF_ANGSTROM": None}
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            name = line.split("=", 1)[0].strip()
            if name in wanted and wanted[name] is None and "=" in line:
                try:
                    wanted[name] = float(line.split("=", 1)[1].split("#")[0].strip())
                except ValueError:
                    pass
    declared = {"MIN_VACUUM_ANGSTROM": MIN_VACUUM_ANGSTROM,
                "REFERENCE_HEIGHT_ANGSTROM": REFERENCE_HEIGHT_ANGSTROM,
                "MESSAGE_PASSING_CUTOFF_ANGSTROM": MESSAGE_PASSING_CUTOFF_ANGSTROM}
    for name, value in wanted.items():
        if value is None:
            raise TallCellError(f"could not read {name} from the engine source at {path}")
        if abs(value - declared[name]) > 1e-12:
            raise TallCellError(
                f"{name} is {value} in the engine and {declared[name]} here. This module's "
                f"cell height is derived from the engine's own floor, so a disagreement "
                f"would silently produce cells that do not clear it")
    return wanted


def _entry(sheet_code: int) -> dict:
    entry = library.SHEETS.get(int(sheet_code))
    if entry is None:
        raise TallCellError(
            f"sheet_code={sheet_code} is not in workers/_sheet_library.py "
            f"({len(library.SHEETS)} entries on codes 0-{max(library.SHEETS)})")
    return entry


def _lattice_of(entry: dict) -> list[list[float]]:
    """The library entry's own cell, or the hexagonal one the engine would have built.

    Codes 0 and 1 carry `a_experiment` and `hexagonal` but no explicit cell, and
    `uma_sheet_adsorption.build_sheet` constructs
        a1 = (a, 0, 0), a2 = (a/2, a sqrt(3)/2, 0), a3 = (0, 0, VACUUM_ANGSTROM)
    for them. Reproducing that here EXACTLY is what makes the graphene control a control: the
    only difference between the artifact path and the library path is then |a3|.
    """
    if entry.get("lattice_vectors_A") is not None:
        return [[float(v) for v in row] for row in entry["lattice_vectors_A"]]
    a = float(entry["a_experiment"])
    return [[a, 0.0, 0.0],
            [a / 2.0, a * math.sqrt(3.0) / 2.0, 0.0],
            [0.0, 0.0, float(library.VACUUM_ANGSTROM)]]


def slab_geometry(sheet_code: int) -> dict[str, float]:
    """Cell extent, slab thickness and vacuum of a library entry, as the engine measures them."""
    entry = _entry(sheet_code)
    lattice = _lattice_of(entry)
    extent = math.sqrt(sum(v * v for v in lattice[2]))
    z = [sum(float(p[k]) * lattice[k][2] for k in range(3))
         for p in entry["positions_frac"]]
    thickness = (max(z) - min(z)) if z else 0.0
    return {"sheet_code": int(sheet_code), "name": entry["name"],
            "family": entry["family"], "atom_count": len(entry["symbols"]),
            "cell_extent_A": extent, "slab_thickness_A": thickness,
            "vacuum_A": extent - thickness,
            "clears_the_engine_floor": (extent - thickness) >= MIN_VACUUM_ANGSTROM}


def derived_cell_height(sheet_codes: list[int]) -> float:
    """The out-of-plane cell length the thickest requested sheet needs, from the gate's own
    arithmetic: max slab thickness + the engine's 20.0 A vacuum floor + a declared headroom."""
    _read_engine_constants()
    thickest = max(slab_geometry(code)["slab_thickness_A"] for code in sheet_codes)
    floor = thickest + MIN_VACUUM_ANGSTROM
    return round(floor + CELL_HEIGHT_HEADROOM_ANGSTROM, 2)


def tall_cell_content(sheet_code: int, height_A: float) -> dict:
    """The `crystal_structure` content for one library entry in a taller cell."""
    _read_engine_constants()
    entry = _entry(sheet_code)
    lattice = _lattice_of(entry)
    a3 = lattice[2]
    old_c = math.sqrt(sum(v * v for v in a3))
    if old_c <= 0.0:
        raise TallCellError(f"sheet_code={sheet_code} has a degenerate out-of-plane vector")
    new_c = float(height_A)
    if new_c < old_c - 1e-12:
        raise TallCellError(
            f"height_A={new_c} is shorter than the library's own c={old_c}; this module only "
            f"lengthens the out-of-plane cell")
    # Lengthen a3 along its own direction. Every entry in this library has a3 = (0, 0, c), but
    # scaling rather than overwriting keeps that an observation rather than an assumption.
    scale = new_c / old_c
    new_a3 = [v * scale for v in a3]
    new_lattice = [list(lattice[0]), list(lattice[1]), new_a3]

    # Cartesian z, from the entry's own fractional coordinates and its own cell.
    z_cart = [sum(float(p[k]) * lattice[k][2] for k in range(3))
              for p in entry["positions_frac"]]
    thickness = (max(z_cart) - min(z_cart)) if z_cart else 0.0
    if new_c - thickness < MIN_VACUUM_ANGSTROM:
        raise TallCellError(
            f"a {new_c} A cell around a {thickness:.5f} A slab leaves "
            f"{new_c - thickness:.5f} A of vacuum, under the engine's "
            f"{MIN_VACUUM_ANGSTROM} A floor. The floor is not negotiable here either")
    mid = 0.5 * (max(z_cart) + min(z_cart)) if z_cart else 0.0

    positions = []
    for point, z in zip(entry["positions_frac"], z_cart):
        # In-plane fractions are untouched: a1 and a2 did not move. Only the third fraction is
        # re-expressed, and it is re-expressed from CARTESIAN z about the slab mid-plane, so
        # the buckling is preserved and the slab ends up centred in the taller cell.
        f3 = 0.5 + (z - mid) / new_c
        positions.append([round(float(point[0]), FRACTION_DECIMALS),
                          round(float(point[1]), FRACTION_DECIMALS),
                          round(f3, FRACTION_DECIMALS)])

    construction = dict(entry.get("construction") or {})
    if not construction:
        # Codes 0 and 1 are the pinned built-ins and carry no construction record, because the
        # engine builds them from a lattice constant. Say so, rather than ship a cell whose
        # provenance field is empty -- the validator refuses that anyway.
        construction = {
            "method": "built-in hexagonal prototype",
            "name": entry["name"],
            "prototype": "two-atom honeycomb basis at (0,0) and (1/3,1/3)",
            "a_A": float(entry["a_experiment"]),
            "source": ("workers/_sheet_library.SHEETS[%d], the pinned built-in; the cell is "
                       "the one uma_sheet_adsorption.build_sheet constructs for it"
                       % int(sheet_code)),
        }
    construction = dict(construction)
    construction["name"] = entry["name"]
    construction["tall_cell"] = {
        "why": ("re-expressed in a taller out-of-plane cell so that the engine's derived "
                "20.0 A vacuum floor is cleared without weakening it. Same sheet: same "
                "symbols in the same order, same a1 and a2, same in-plane fractional "
                "coordinates, same cartesian buckling about the slab mid-plane"),
        "source": "workers/_sheet_library.py",
        "source_sheet_code": int(sheet_code),
        "source_sheet_name": entry["name"],
        "source_family": entry["family"],
        "source_artifact_sha256": entry.get("artifact_sha256"),
        "original_cell_extent_A": old_c,
        "new_cell_extent_A": new_c,
        "slab_thickness_A": thickness,
        "vacuum_before_A": old_c - thickness,
        "vacuum_after_A": new_c - thickness,
        "floor_arithmetic": (
            "slab thickness %.5f + engine MIN_VACUUM_ANGSTROM %.1f = %.5f A minimum; "
            "the height used is %.2f A, which is that floor plus a declared %.1f A of "
            "headroom for the guest's own out-of-plane extent against the %.1f A "
            "message-passing cutoff"
            % (thickness, MIN_VACUUM_ANGSTROM, thickness + MIN_VACUUM_ANGSTROM, new_c,
               CELL_HEIGHT_HEADROOM_ANGSTROM, MESSAGE_PASSING_CUTOFF_ANGSTROM)),
        "generated_by": "tools/tall_cell_sheet.py",
    }

    content = {
        "symbols": list(entry["symbols"]),
        "positions_frac": positions,
        "lattice_vectors_A": new_lattice,
        # Consumed by the engine and never forwarded to the potential: the engine builds the
        # cell fully periodic with the vacuum gap, because the potential refuses a mixed triple.
        "periodic": [True, True, False],
        # The library's own string, passed through. This is what decides whether the engine
        # publishes a calibrated absolute, and it is not this module's to reinterpret.
        "family": entry["family"],
        "construction": construction,
    }
    if entry.get("a_experiment") is not None:
        content["a_experiment"] = float(entry["a_experiment"])
    return content


def tall_cell_artifact(sheet_code: int, height_A: float, *, role: str = "sheet") -> dict:
    """The validated `physroute.artifact.v1` wrapper. `make_artifact` runs the full
    `_validate_crystal`, so a degenerate cell, a cartesian-for-fractional mistake or an atom
    overlap is refused here rather than several minutes into a run."""
    return make_artifact(CRYSTAL_KIND, tall_cell_content(sheet_code, height_A), role=role)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("sheet_codes", nargs="+", type=int)
    parser.add_argument("--height", type=float, default=None,
                        help="out-of-plane cell length in angstrom; derived from the "
                             "requested sheets when omitted")
    parser.add_argument("--write-dir", default=None,
                        help="also write each artifact as JSON into this directory")
    parser.add_argument("--json", action="store_true",
                        help="print the artifacts instead of the summary table")
    arguments = parser.parse_args()

    height = arguments.height or derived_cell_height(arguments.sheet_codes)
    out = []
    for code in arguments.sheet_codes:
        before = slab_geometry(code)
        artifact = tall_cell_artifact(code, height)
        tall = artifact["content"]["construction"]["tall_cell"]
        out.append(artifact)
        if not arguments.json:
            print(f"sheet_code {code:>5}  {before['name'][:44]:<44} "
                  f"family={before['family']:<15} atoms={before['atom_count']:>4}  "
                  f"thickness={tall['slab_thickness_A']:8.5f}  "
                  f"vacuum {tall['vacuum_before_A']:7.3f} -> {tall['vacuum_after_A']:7.3f}  "
                  f"{'PASS' if tall['vacuum_after_A'] >= MIN_VACUUM_ANGSTROM else 'FAIL'}"
                  f"  sha256={artifact['content_sha256'][:16]}")
        if arguments.write_dir:
            os.makedirs(arguments.write_dir, exist_ok=True)
            name = f"sheet_{int(code):04d}_c{height:g}A.json"
            with open(os.path.join(arguments.write_dir, name), "w", encoding="utf-8") as fh:
                fh.write(json.dumps(artifact, indent=1, sort_keys=True) + "\n")
            print(f"  wrote {os.path.join(arguments.write_dir, name)}", file=sys.stderr)
    if arguments.json:
        print(json.dumps(out, indent=1, sort_keys=True))
    else:
        print(f"\nout-of-plane cell length {height} A "
              f"({'declared' if arguments.height else 'derived'}); the engine floor is "
              f"{MIN_VACUUM_ANGSTROM} A of vacuum")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
