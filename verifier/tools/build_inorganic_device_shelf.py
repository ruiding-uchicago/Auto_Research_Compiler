#!/usr/bin/env python3
"""Turn the FET descriptor JSON collection into `workers/_inorganic_device_library_bulk.tsv`.

    $PHYSROUTE_INORGANIC_DESCRIPTOR_DIR (query_inorganic/FET_descriptor_filtered/)
        309 JSON, one per material  ->  workers/_inorganic_device_library_bulk.tsv

WHAT THIS SHELF IS
------------------
BULK crystals (`nperiodic_dimensions == 3` for every row) carrying device-relevant
electronic and mechanical descriptors. Some of them are exfoliable parents -- a subset has
an exfoliation energy -- but NONE of them is a 2-D material. The lane's 2-D shelf is
`workers/_sheet_library_bulk.tsv` and is a different thing entirely.

CODES ARE STABLE
----------------
Rows are keyed by `source_id`, the source JSON's filename stem, which is what the upstream
collection uses as a material's identity. On a rebuild this tool reads the codes already in
the shelf and keeps every one of them; only unseen `source_id`s get a code, allocated above
the current maximum. So a study may cite a code by number. A first build over an empty
shelf numbers 1..N in sorted `source_id` order.

WHAT IS DROPPED
---------------
  * a record whose descriptors are all null (an upstream query that returned nothing),
  * a record that duplicates another record's descriptors under a mangled material name
    (the upstream name parser turned the query strings "F-" and "P-3" into the elements F
    and P, so those files repeat `f.json` and `p.json`).
Counts land in the shelf header. Nothing here is verified against literature and nothing is
recomputed; the source is taken as given.

NOT PULLED IN
-------------
`batch_results/` and `raw_data_pulled/` hold ~20 and ~17 materials the descriptor set does
not have, but each of those files is a raw OPTIMADE `{"structures": ...}` query envelope
with no extracted descriptors (several are HTTP-500 error bodies), so they would add names
without properties. `inorganic_crystals_detailed.csv` and `inorganic_collection.csv` are
name/frequency lists with no properties either. All skipped deliberately.

    python3 tools/build_inorganic_device_shelf.py [--source DIR] [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LANE = os.path.dirname(HERE)
WORKERS = os.path.join(LANE, "workers")
SHELF = os.path.join(WORKERS, "_inorganic_device_library_bulk.tsv")

DEFAULT_SOURCE = os.environ.get("PHYSROUTE_INORGANIC_DESCRIPTOR_DIR",
                                "query_inorganic/FET_descriptor_filtered")

SOURCE_NAME = "query_inorganic/FET_descriptor_filtered"

# (shelf column, source key). `elements` is joined with commas; everything else is copied
# through as it stands, with null and "" both written as an empty cell.
COLUMNS = (
    ("code", None),
    ("name", None),
    ("formula", "material_formula"),
    ("reduced_formula", "chemical_formula_reduced"),
    ("elements", "elements"),
    ("nelements", "nelements"),
    ("space_group", "space_group"),
    ("crystal_system", "crystal_system"),
    ("nperiodic_dimensions", "nperiodic_dimensions"),
    ("formation_energy_per_atom", "formation_energy_per_atom"),
    ("energy_above_hull", "energy_above_hull"),
    ("band_gap", "band_gap"),
    ("band_gap_direct", "band_gap_direct"),
    ("dos_ef", "dos_ef"),
    ("me_avg", "me_avg"),
    ("mh_avg", "mh_avg"),
    ("k_vrh", "k_vrh"),
    ("g_vrh", "g_vrh"),
    ("poisson_ratio", "poisson_ratio"),
    ("e_modulus_est", "e_modulus_est"),
    ("epsilon_x", "epsilon_x"),
    ("epsilon_y", "epsilon_y"),
    ("epsilon_z", "epsilon_z"),
    ("eps_mean", "eps_mean"),
    ("eps_aniso", "eps_aniso"),
    ("dielectric_electronic", "dielectric_electronic"),
    ("dielectric_ionic", "dielectric_ionic"),
    ("dielectric_total", "dielectric_total"),
    ("density", "density"),
    ("magnetization", "magnetization"),
    ("exfoliation_energy_mev_a2", "exfoliation_energy_mev_a2"),
    ("eg_class", "eg_class"),
    ("thermo_stable", "thermo_stable"),
    ("vdw_ready", "vdw_ready"),
    ("magpie_mean_Number", "magpie_mean_Number"),
    ("magpie_mean_MendeleevNumber", "magpie_mean_MendeleevNumber"),
    ("magpie_mean_AtomicWeight", "magpie_mean_AtomicWeight"),
    ("magpie_mean_Electronegativity", "magpie_mean_Electronegativity"),
    ("magpie_mean_NValence", "magpie_mean_NValence"),
    ("magpie_mean_CovalentRadius", "magpie_mean_CovalentRadius"),
    ("source", None),
    ("source_id", None),
)

FIELDS = tuple(name for name, _ in COLUMNS)

# Fields a caller most often filters on; the header block reports coverage for these.
REPORTED = tuple(name for name, key in COLUMNS if key is not None)


def _cell(value) -> str:
    """One TSV cell. None and "" both become empty; nothing may contain a tab or newline."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        text = repr(round(value, 6))
        if text.endswith(".0"):
            text = text[:-2]
    elif isinstance(value, (list, tuple)):
        text = ",".join(str(item) for item in value)
    else:
        text = str(value)
    return text.replace("\t", " ").replace("\n", " ").strip()


# The computed properties. A record with none of them is a composition and nothing else --
# the magpie features are derived from the formula alone and are there even when the
# upstream query came back empty, so they cannot stand in for a successful query.
PROPERTIES = ("formation_energy_per_atom", "energy_above_hull", "band_gap",
              "band_gap_direct", "dos_ef", "me_avg", "mh_avg", "k_vrh", "g_vrh",
              "poisson_ratio", "epsilon_x", "epsilon_y", "epsilon_z",
              "dielectric_electronic", "dielectric_ionic", "dielectric_total",
              "density", "magnetization", "exfoliation_energy_mev_a2")

# Enough to say "this is the same crystal": the composition, the cell and a handful of
# properties no two distinct materials share to six figures.
IDENTITY = ("chemical_formula_reduced", "space_group", "crystal_system", "elements",
            "energy_above_hull", "band_gap", "density", "k_vrh", "epsilon_x")


def _filled(record: dict) -> int:
    return sum(1 for key in PROPERTIES if record.get(key) not in (None, "", [], {}))


def _all_null(record: dict) -> bool:
    """True when the upstream query returned no computed property at all."""
    return _filled(record) == 0


def _fingerprint(record: dict) -> tuple:
    """Identity of the crystal, ignoring the name the upstream parser gave it."""
    return tuple(_cell(record.get(key)) for key in IDENTITY)


def read_source(directory: str):
    """-> (kept records by source_id, drop counts). Sorted, so the build is deterministic."""
    names = sorted(f for f in os.listdir(directory) if f.endswith(".json"))
    kept: dict[str, dict] = {}
    seen: dict[tuple, str] = {}
    drops = {"unreadable": 0, "empty": 0, "duplicate": 0}
    for filename in names:
        path = os.path.join(directory, filename)
        try:
            with open(path, encoding="utf-8") as handle:
                record = json.load(handle)
        except (OSError, ValueError):
            drops["unreadable"] += 1
            continue
        if not isinstance(record, dict):
            drops["unreadable"] += 1
            continue
        if _all_null(record):
            drops["empty"] += 1
            continue
        source_id = filename[:-5]
        mark = _fingerprint(record)
        if mark in seen:
            drops["duplicate"] += 1
            # Keep whichever copy the upstream query filled in further; ties go to the
            # name seen first, so the choice does not depend on directory order.
            incumbent = seen[mark]
            if _filled(record) > _filled(kept[incumbent]):
                del kept[incumbent]
                seen[mark] = source_id
                kept[source_id] = record
            continue
        seen[mark] = source_id
        kept[source_id] = record
    return kept, drops


def existing_codes(path: str) -> dict[str, int]:
    """source_id -> code, from a shelf already on disk. Empty when there is no shelf yet."""
    codes: dict[str, int] = {}
    if not os.path.exists(path):
        return codes
    header = None
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("#"):
                continue
            parts = line.rstrip("\n").split("\t")
            if header is None:
                header = parts
                continue
            row = dict(zip(header, parts))
            try:
                codes[row["source_id"]] = int(row["code"])
            except (KeyError, ValueError):
                continue
    return codes


def assign_codes(kept: dict, path: str) -> dict[str, int]:
    codes = {sid: code for sid, code in existing_codes(path).items() if sid in kept}
    following = max(codes.values(), default=0) + 1
    for source_id in sorted(kept):
        if source_id not in codes:
            codes[source_id] = following
            following += 1
    return codes


def header_block(rows: list[dict], drops: dict, source: str) -> str:
    filled = {field: sum(1 for row in rows if row[field] != "") for field in REPORTED}
    total = len(rows)
    exfoliable = filled.get("exfoliation_energy_mev_a2", 0)
    lines = [
        "# physroute inorganic device shelf -- %d BULK CRYSTALS carrying device-relevant"
        % total,
        "# electronic and mechanical descriptors, some of which are exfoliable parents.",
        "#",
        "# THIS IS NOT A 2-D SHELF. Every row here has nperiodic_dimensions == 3; not one is",
        "# 2. %d of %d rows carry an exfoliation energy, which marks a layered bulk parent a"
        % (exfoliable, total),
        "# monolayer could be peeled from -- it does not make the row a monolayer. The lane's",
        "# real 2-D shelf is workers/_sheet_library_bulk.tsv (8,953 entries from 2DMatPedia,",
        "# C2DB and MC2D) and nothing here belongs in it or expands it.",
        "#",
        "# WHAT FEEDS ON THESE DESCRIPTORS. Consumers already in the lane whose inputs these",
        "# columns supply, for a caller choosing a material by hand:",
        "#   sheet_gate_capacitance   me_avg, mh_avg, dielectric_total / eps_mean",
        "#   devsim_fet               band_gap",
        "#   chemfet_transduction     band_gap",
        "#   skfem_elasticity         k_vrh, g_vrh, poisson_ratio",
        "# This shelf is a lookup table only. It registers no engine and wires into no study;",
        "# nothing reads it unless a person or a tool asks it a question.",
        "#",
        "# FIELDS, tab separated, in the header row below. An empty cell means the source had",
        "# no value -- coverage is uneven and a caller must check before filtering:",
    ]
    width = max(len(field) for field in REPORTED)
    for field in REPORTED:
        lines.append("#   %-*s  %3d/%d" % (width, field, filled[field], total))
    lines += [
        "#",
        "#   code       stable integer, cited by number. Assigned once per source_id and kept",
        "#              across rebuilds by tools/build_inorganic_device_shelf.py.",
        "#   name        \"<formula> (<source_id>)\", human-readable only.",
        "#   source_id  the source JSON's filename stem, the upstream identity.",
        "#   elements   comma separated, and `nelements` is its length. This is the source's",
        "#              own species list, which for a multi-site entry repeats an element once",
        "#              per site -- it is NOT a count of distinct elements.",
        "#   eg_class / thermo_stable / vdw_ready are the upstream collection's own coarse",
        "#              labels, carried through unchanged and not recomputed here.",
        "#   magpie_mean_*  six composition averages out of the 132 magpie features the source",
        "#              carries; the rest were not brought across.",
        "#",
        "# UNITS as published by the source: band_gap, band_gap_direct in eV;",
        "# formation_energy_per_atom, energy_above_hull in eV/atom; me_avg, mh_avg in electron",
        "# masses; k_vrh, g_vrh, e_modulus_est in GPa; poisson_ratio dimensionless; epsilon_*",
        "# and dielectric_* relative permittivity; density in g/cm^3; magnetization in mu_B;",
        "# exfoliation_energy_mev_a2 in meV/Angstrom^2.",
        "#",
        "# PROVENANCE: %s, one JSON per material, harvested from" % source,
        "# OPTIMADE providers (Materials Project, JARVIS, OQMD, Alexandria) by that",
        "# collection's own get_fet_descriptor.py. Values are taken as given -- nothing here",
        "# was verified against literature and nothing was recomputed.",
        "# DROPPED at build: %d unreadable, %d with every descriptor null, %d duplicating"
        % (drops["unreadable"], drops["empty"], drops["duplicate"]),
        "# another row's descriptors under a mangled name. Not investigated further.",
        "# NOT PULLED IN: the ~20 and ~17 extra materials in the collection's batch_results/",
        "# and raw_data_pulled/ are raw OPTIMADE query envelopes with no extracted",
        "# descriptors, and its two CSVs are name/frequency lists. Deliberately skipped.",
        "#",
        "# Read this shelf with workers/_inorganic_device_library.py, search it with",
        "# tools/inorganic_device_search.py. Rebuild with",
        "# tools/build_inorganic_device_shelf.py (codes survive).",
    ]
    return "\n".join(lines)


def build(source: str, path: str) -> tuple[str, int, dict]:
    kept, drops = read_source(source)
    codes = assign_codes(kept, path)
    rows = []
    for source_id in sorted(kept, key=lambda sid: codes[sid]):
        record = kept[source_id]
        row = {}
        for field, key in COLUMNS:
            if field == "code":
                row[field] = str(codes[source_id])
            elif field == "name":
                row[field] = _cell("%s (%s)" % (record.get("material_formula") or
                                                record.get("chemical_formula_reduced") or
                                                source_id, source_id))
            elif field == "source":
                row[field] = SOURCE_NAME
            elif field == "source_id":
                row[field] = source_id
            else:
                row[field] = _cell(record.get(key))
        rows.append(row)
    text = header_block(rows, drops, source) + "\n"
    text += "\t".join(FIELDS) + "\n"
    for row in rows:
        text += "\t".join(row[field] for field in FIELDS) + "\n"
    return text, len(rows), drops


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", default=DEFAULT_SOURCE,
                        help="directory of per-material JSON (default: the collection)")
    parser.add_argument("--out", default=SHELF, help="shelf to write")
    parser.add_argument("--dry-run", action="store_true", help="report, write nothing")
    args = parser.parse_args(argv)

    if not os.path.isdir(args.source):
        print("no such source directory: %s" % args.source, file=sys.stderr)
        return 2
    text, count, drops = build(args.source, args.out)
    if args.dry_run:
        print("%d rows, drops=%s (dry run, %s not written)" % (count, drops, args.out))
        return 0
    with open(args.out, "w", encoding="utf-8") as handle:
        handle.write(text)
    print("%d rows -> %s  drops=%s" % (count, args.out, drops))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
