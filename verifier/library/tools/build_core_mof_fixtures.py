#!/usr/bin/env python3
"""Turn the CoRE MOF selection into ONE shared RASPA fixture and one entry each.

RUN THIS WITH A RICHER INTERPRETER THAN THE ENGINE'S
----------------------------------------------------
    $PHYSROUTE_UMA_PYTHON library/tools/build_core_mof_fixtures.py

Same shape as `library/tools/build_zeolite_fixture.py` and the same reason: the CIFs are
expanded to P1 here, once, offline, and the worker only reads the result.

SAME TRICK AS THE ZEOLITES, FOR A DIFFERENT REASON
--------------------------------------------------
`tools/raspa_framework_entry.py` keys the force field on the CIF's own `_atom_site_label`
strings, because RASPA types framework atoms by label and 'Zn1' and 'Zn' are different
types. That matters when a framework brings its own per-site parameters. It buys nothing
when the parameters are generic UFF by element -- every label of the same element gets
identical numbers -- and it costs a separate force field, and therefore a separate fixture
directory, for every structure. So the CIFs are rewritten with `<element>_f` as the label
and all N structures share one fixture directory and one force field covering every
element in the selection. Adding a structure is dropping in a CIF and an entry.

Use `tools/raspa_framework_entry.py` instead for a one-off framework, or for one whose
host-guest chemistry deserves per-site parameters. That tool is unchanged.

THE GENERIC FORCE FIELD IS THE DOMINANT ERROR
---------------------------------------------
Framework Lennard-Jones parameters here are generic UFF by element, and the framework
charges are dropped because `raspa3_gcmc` runs ChargeMethod=None. For a MOF with real
partial charges -- which is most of them, and certainly every open-metal-site structure --
that makes a loading a SCREENING number, not a prediction: measured against IRMOF-1's own
force field it is a factor of 9.5. It is the same approximation the engine's own exclusions
describe. The all-silica zeolite half of this library is the half where it is not an
approximation.

WHAT COMES IN IS EVERYTHING ELIGIBLE
------------------------------------
`library/tools/select_core_mof.py --all` writes the selection this reads, and at 1.3 ms and
25 kB per structure the whole of CoRE MOF that admits any molecule at all is 13 s and
223 MB. Growing the shelf is incremental: an entry is reused when its SOURCE file still
hashes to what the manifest recorded, so the previous thousand cost nothing to carry
forward and only the 9,689 new ones were expanded.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import shutil
import sys
import time
from pathlib import Path

LANE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(LANE / "tools"))

import raspa_framework_entry as generator  # noqa: E402

KCAL_PER_MOL_IN_K = generator.KCAL_PER_MOL_IN_K
SIGMA_FROM_X = generator.SIGMA_FROM_X
UFF_SOURCE = generator.UFF_SOURCE

CIF_TEMPLATE = """data_{name}

# CoRE MOF 2019 ASR (all-solvent-removed) structure {refcode}
# Chung et al., J. Chem. Eng. Data 2019, 64, 5985-5998
# {doi}
#
# Expanded to P1 by library/tools/build_core_mof_fixtures.py: every site label is the
# element symbol with an `_f` suffix, so one shared generic-UFF force field covers the
# whole selection without colliding with a guest pseudo-atom of the same name, and the
# charges are zero because raspa3_gcmc runs ChargeMethod=None.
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

ATOM_KEYS = ("name", "framework", "print_to_output", "element", "print_as", "mass",
             "charge", "source")
INTERACTION_KEYS = ("name", "type", "parameters", "source")

# A framework atom type and a guest atom type are the same namespace in RASPA, and four
# of the guest pseudo-atoms this library ships ARE element symbols: `C` is the TraPPE
# united-atom quaternary carbon that 22- and 23-dimethylbutane are built from, and Ar, Kr
# and Xe are the noble gases. A MOF fixture labelling its carbons `C` would silently
# redefine that guest atom -- the framework's UFF carbon (52.8 K, 3.43 A) would replace
# TraPPE's quaternary carbon (0.8 K, 6.38 A) for every isomer run against it. So every
# framework label carries a `_f` suffix. It is a dictionary key, not chemistry: with
# generic UFF by element, all labels of one element get identical parameters anyway.
FRAMEWORK_SUFFIX = "_f"

# raspa3_gcmc's declared ceiling on `unit_cells_per_side`, and twice its 12 A cutoff.
MAX_CELLS = 5
MINIMUM_IMAGE_A = 24.0


def framework_label(element: str) -> str:
    return f"{element}{FRAMEWORK_SUFFIX}"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def strip(items, keys):
    return [{k: item[k] for k in keys if k in item} for item in items]


def read_p1_cif(path: Path):
    """(elements, fractional coordinates, cellpar, min occupancy) for a P1 CIF, no ase.

    WHY THIS EXISTS
    ---------------
    Every CoRE MOF ASR file is already P1 -- `_symmetry_int_tables_number 1`, one
    `x, y, z` operation -- so there is nothing to expand, and ase is being asked to do
    symmetry work that has already been done. It is not free: measured on this dataset
    ase costs 0.57 s for a 252-atom cell and superlinearly more above that, and one
    3,536-atom structure took about eight minutes. Roughly one structure in sixty is in
    that tail, which would turn a fifteen-second build of the whole database into a
    multi-day one -- the direct reader is what makes shelving all 10,689 possible at all.

    Reading the loop directly is O(N) and the whole selection then costs seconds. ase is
    still used as the fallback for anything that declares real symmetry, so a non-P1 CIF
    is expanded correctly rather than read wrong.
    """
    text = path.read_text(encoding="utf-8", errors="replace")
    cell = {}
    for key in ("a", "b", "c"):
        found = re.search(rf"_cell_length_{key}\s+([-\d.eE()]+)", text)
        if not found:
            raise ValueError(f"no _cell_length_{key}")
        cell[key] = float(found.group(1).split("(")[0])
    for key in ("alpha", "beta", "gamma"):
        found = re.search(rf"_cell_angle_{key}\s+([-\d.eE()]+)", text)
        if not found:
            raise ValueError(f"no _cell_angle_{key}")
        cell[key] = float(found.group(1).split("(")[0])

    operations = re.findall(r"_symmetry_equiv_pos_as_xyz(.*?)(?=\nloop_|\n_[a-z]|\Z)",
                            text, re.S | re.I)
    if operations:
        listed = re.findall(r"['\"]([^'\"]+)['\"]", operations[0])
        cleaned = {"".join(op.split()).lower() for op in listed}
        if cleaned and cleaned != {"x,y,z"}:
            raise ValueError(f"not P1: {len(cleaned)} symmetry operations")

    tags: list[str] = []
    rows: list[dict] = []
    in_loop = False
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.lower() == "loop_":
            tags, in_loop = [], True
            continue
        if line.startswith("_"):
            if in_loop:
                tags.append(line.split()[0].lower())
            continue
        if in_loop and "_atom_site_fract_x" in tags:
            fields = line.split()
            if len(fields) >= len(tags):
                rows.append(dict(zip(tags, fields)))
        elif in_loop and tags and "_symmetry_equiv_pos_as_xyz" not in tags:
            in_loop = False
    if not rows:
        raise ValueError("no _atom_site_fract loop")

    elements, coordinates = [], []
    occupancy = 1.0
    for row in rows:
        token = row.get("_atom_site_type_symbol") or row["_atom_site_label"]
        elements.append(generator.normalise_element(token))
        coordinates.append([float(row[f"_atom_site_fract_{axis}"].split("(")[0]) % 1.0
                            for axis in ("x", "y", "z")])
        if "_atom_site_occupancy" in row:
            occupancy = min(occupancy, float(row["_atom_site_occupancy"]))
    return (elements, coordinates,
            (cell["a"], cell["b"], cell["c"],
             cell["alpha"], cell["beta"], cell["gamma"]),
            occupancy)


def cell_geometry(cellpar):
    """(volume, three perpendicular widths) from a, b, c, alpha, beta, gamma."""
    a, b, c, alpha, beta, gamma = cellpar
    ca, cb, cg = (math.cos(math.radians(v)) for v in (alpha, beta, gamma))
    sa, sb, sg = (math.sin(math.radians(v)) for v in (alpha, beta, gamma))
    inner = 1.0 - ca * ca - cb * cb - cg * cg + 2.0 * ca * cb * cg
    if inner <= 0.0:
        raise ValueError("degenerate cell angles")
    volume = a * b * c * math.sqrt(inner)
    # The perpendicular width across the pair of faces spanned by the other two axes is
    # the volume divided by the area of that face.
    widths = [volume / (b * c * sa), volume / (a * c * sb), volume / (a * b * sg)]
    return volume, widths


def formula_elements(formula: str) -> set[str]:
    """'Al2C48H24O16' -> {'Al','C','H','O'}, so a reused entry still contributes its
    elements to the shared force field."""
    import re
    return set(re.findall(r"([A-Z][a-z]?)\d+", formula))


def main() -> None:                                                     # noqa: C901
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--selection", default=str(LANE / "library/core_mof/selection.json"))
    parser.add_argument("--fixture", default=str(LANE / "library/core_mof/fixture"))
    parser.add_argument("--adsorbates", default=str(LANE / "library/adsorbates"))
    parser.add_argument("--manifest", default=str(LANE / "library/core_mof/manifest.json"))
    arguments = parser.parse_args()

    from ase.io import read

    selection = json.loads(Path(arguments.selection).read_text(encoding="utf-8"))
    structures = Path(selection["structure_directory"])
    fixture = Path(arguments.fixture)
    fixture.mkdir(parents=True, exist_ok=True)

    # Expanding a MOF CIF is seconds, and a selection is a superset of the smaller one it
    # extends, so growing 600 -> 1000 must cost 400 structures and not 1000. An entry is
    # reused only when its SOURCE file still hashes to what the manifest recorded, so a
    # changed dataset is never silently carried forward.
    previous = {}
    manifest_path = Path(arguments.manifest)
    if manifest_path.is_file():
        previous = json.loads(manifest_path.read_text(encoding="utf-8")).get("frameworks", {})

    entries, skipped, elements_seen = {}, {}, set()
    costs, reused, routes = [], 0, {}
    for record in selection["entries"]:
        stem = record["filename"]
        cif = structures / f"{stem}.cif"
        name = f"CoREMOF_{stem}"
        cached = previous.get(stem)
        if (cached and (fixture / f"{name}.cif").is_file()
                and cached.get("source_cif_sha256") == sha256(cif)
                and cached.get("fixture_cif_sha256") == sha256(fixture / f"{name}.cif")):
            entries[stem] = cached
            elements_seen.update(formula_elements(cached["entry"]["formula"]))
            reused += 1
            continue
        started = time.perf_counter()
        route = "p1_direct"
        try:
            symbols, fractional, lengths, occupancy = read_p1_cif(cif)
        except Exception:                                                # noqa: BLE001
            # Anything that is not a clean P1 file goes through ase, which expands the
            # symmetry properly. On CoRE MOF ASR this branch is essentially never taken.
            route = "ase_fallback"
            try:
                atoms = read(str(cif))
            except Exception as error:                                   # noqa: BLE001
                skipped[stem] = (f"neither the direct P1 reader nor ase could read the "
                                 f"CIF: {type(error).__name__}: {error}")
                continue
            symbols = [generator.normalise_element(s)
                       for s in atoms.get_chemical_symbols()]
            fractional = [[float(v) for v in row]
                          for row in atoms.get_scaled_positions(wrap=True)]
            lengths = tuple(float(v) for v in atoms.cell.cellpar())
            occupancy = 1.0
        if occupancy < 0.99:
            skipped[stem] = (f"a site has occupancy {occupancy:.3f}: partial occupancy "
                             f"means the file lists alternative positions that would be "
                             f"loaded as overlapping atoms")
            continue
        unknown = sorted(set(symbols) - set(generator.ELEMENTS))
        if unknown:
            skipped[stem] = f"elements outside the UFF table: {unknown}"
            continue
        try:
            volume, widths = cell_geometry(lengths)
        except ValueError as error:
            skipped[stem] = f"cell geometry: {error}"
            continue
        if volume <= 1.0:
            skipped[stem] = f"degenerate cell, volume {volume:.4g} A^3"
            continue
        counts: dict[str, int] = {}
        for symbol in symbols:
            counts[symbol] = counts.get(symbol, 0) + 1
        elements_seen.update(counts)
        mass = sum(generator.ELEMENTS[element][0] * number
                   for element, number in counts.items())
        rows = "".join(
            f"{framework_label(symbol):<6s} {symbol:<4s} {point[0]:12.8f} "
            f"{point[1]:12.8f} {point[2]:12.8f}   0.0\n"
            for symbol, point in zip(symbols, fractional))
        target = fixture / f"{name}.cif"
        target.write_text(CIF_TEMPLATE.format(
            name=name, refcode=record.get("csd_refcode") or stem,
            doi=record.get("doi") or "no DOI in the CoRE MOF metadata",
            source_sha256=sha256(cif),
            a=lengths[0], b=lengths[1], c=lengths[2],
            alpha=lengths[3], beta=lengths[4], gamma=lengths[5], sites=rows),
            encoding="utf-8")
        costs.append((len(symbols), time.perf_counter() - started))
        routes[route] = routes.get(route, 0) + 1

        # Formula in a stable element order rather than dict order, so the same structure
        # always produces the same string.
        formula = "".join(f"{element}{counts[element]}" for element in sorted(counts))
        shortest = min(widths)
        entries[stem] = {
            "entry": {
                "name": name,
                "cif": f"{name}.cif",
                "fixture": "library/core_mof/fixture",
                "shortest_cell_A": round(shortest, 4),
                "unit_cell_g_per_mol": round(mass, 6),
                "formula": formula,
                "charge_method": "None",
                "note": (
                    f"CoRE MOF 2019 ASR {record.get('csd_refcode') or stem}, "
                    f"PLD {record['PLD']:.2f} A, LCD {record['LCD']:.2f} A, "
                    f"accessible surface area {record['surface_area_m2_g']:.0f} m^2/g, "
                    f"metals {','.join(record['metals']) or 'none'}, "
                    f"open metal sites {'yes' if record['has_oms'] else 'no'}, "
                    f"{len(symbols)} atoms in the unit cell. "
                    f"Framework Lennard-Jones parameters are generic UFF by element and "
                    f"the charges are zero, so a loading here is a screening number"),
            },
            "source_cif": str(cif),
            "source_cif_sha256": sha256(cif),
            "fixture_cif_sha256": sha256(target),
            "atom_count": len(symbols),
            "volume_A3": round(volume, 4),
            "cell_widths_A": [round(w, 4) for w in widths],
            "PLD": record["PLD"], "LCD": record["LCD"],
            "surface_area_m2_g": record["surface_area_m2_g"],
            "pore_volume_cm3_g": record["pore_volume_cm3_g"],
            "metals": record["metals"], "has_oms": record["has_oms"],
            "stratum": record["stratum"], "doi": record.get("doi"),
            "csd_refcode": record.get("csd_refcode"),
            "runnable_within_declared_box": shortest * MAX_CELLS >= MINIMUM_IMAGE_A,
            "min_cells_for_minimum_image": int(-(-MINIMUM_IMAGE_A // shortest)),
        }

    # One force field for the whole selection: every element that actually appears, plus
    # the shared guest blocks.
    guest = json.loads(
        (Path(arguments.adsorbates) / "guest_force_field.json").read_text(encoding="utf-8"))
    pseudo_atoms, interactions = [], []
    for element in sorted(elements_seen):
        mass, well_depth, minimum_distance = generator.ELEMENTS[element]
        pseudo_atoms.append({"name": framework_label(element), "framework": True,
                             "print_to_output": True, "element": element,
                             "print_as": element, "mass": mass, "charge": 0.0,
                             "source": UFF_SOURCE})
        interactions.append({"name": framework_label(element), "type": "lennard-jones",
                             "parameters": [round(well_depth * KCAL_PER_MOL_IN_K, 4),
                                            round(minimum_distance * SIGMA_FROM_X, 4)],
                             "source": UFF_SOURCE})
    guest_names = {atom["name"] for atom in guest["PseudoAtoms"]}
    clash = guest_names & {framework_label(e) for e in elements_seen}
    if clash:
        raise SystemExit(f"framework atom types collide with guest pseudo-atoms even "
                         f"after the {FRAMEWORK_SUFFIX!r} suffix: {sorted(clash)}")
    (fixture / "force_field.json").write_text(json.dumps({
        "MixingRule": "Lorentz-Berthelot",
        "TruncationMethod": "shifted",
        "TailCorrections": False,
        "PseudoAtoms": pseudo_atoms + strip(guest["PseudoAtoms"], ATOM_KEYS),
        "SelfInteractions": interactions + strip(guest["SelfInteractions"],
                                                 INTERACTION_KEYS),
    }, indent=2) + "\n", encoding="utf-8")

    for definition in sorted((Path(arguments.adsorbates) / "definitions").glob("*.json")):
        shutil.copy(definition, fixture / definition.name)
    builtin = LANE / "studies/co2_ch4_separation/fixtures/MFI"
    for name in ("methane.json", "CO2.json"):
        shutil.copy(builtin / name, fixture / name)

    total = sum(cost for _, cost in costs)
    Path(arguments.manifest).write_text(json.dumps({
        "source": selection["source"],
        "selection": "library/core_mof/selection.json",
        "fixture": "library/core_mof/fixture",
        "force_field_sha256": sha256(fixture / "force_field.json"),
        "framework_model": f"generic UFF by element, zero charge. {UFF_SOURCE}",
        "elements_in_force_field": sorted(elements_seen),
        "count": len(entries),
        "skipped": skipped,
        "generation_cost": {
            "structures_expanded_this_run": len(costs),
            "structures_reused_from_previous_manifest": reused,
            "total_seconds": round(total, 3),
            "seconds_per_structure_mean": round(total / max(len(costs), 1), 4),
            "largest_cell_atoms": max((n for n, _ in costs), default=0),
            "slowest_seconds": round(max((c for _, c in costs), default=0.0), 4),
            "reader_routes": routes,
        },
        "frameworks": entries,
    }, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    runnable = sum(1 for e in entries.values() if e["runnable_within_declared_box"])
    print(f"{len(entries)} CoRE MOF frameworks -> {fixture} "
          f"({len(skipped)} skipped, {reused} reused from the previous manifest)")
    print(f"  {len(elements_seen)} elements in the shared force field")
    print(f"  {runnable}/{len(entries)} satisfy minimum image at "
          f"unit_cells_per_side <= {MAX_CELLS}")
    print(f"  generation {total:.1f} s total, "
          f"{total / max(len(costs), 1) * 1000:.0f} ms per structure")


if __name__ == "__main__":
    main()
