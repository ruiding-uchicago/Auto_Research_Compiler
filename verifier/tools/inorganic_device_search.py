#!/usr/bin/env python3
"""Search the inorganic device shelf by text, formula, code or descriptor range.

The shelf is 305 BULK CRYSTALS carrying device-relevant electronic and mechanical
descriptors, some of which are exfoliable parents. Every row has
`nperiodic_dimensions == 3`; not one is 2. 79 rows carry an exfoliation energy, which marks
a layered bulk parent a monolayer could be peeled from -- it does not make the row a
monolayer, and this shelf is not an expansion of the lane's 2-D shelf
(`workers/_sheet_library_bulk.tsv`, 8,953 entries from 2DMatPedia / C2DB / MC2D).

    python3 tools/inorganic_device_search.py --limit 3
    python3 tools/inorganic_device_search.py gan
    python3 tools/inorganic_device_search.py --formula GaN
    python3 tools/inorganic_device_search.py --code 1
    python3 tools/inorganic_device_search.py --band-gap-min 1.0 --band-gap-max 3.0 \
                                             --energy-above-hull-max 0.05
    python3 tools/inorganic_device_search.py --me-avg-max 0.5 --dielectric-total-min 10
    python3 tools/inorganic_device_search.py --has-exfoliation --sort exfoliation_energy_mev_a2
    python3 tools/inorganic_device_search.py --k-vrh-min 100 --poisson-ratio-max 0.3
    python3 tools/inorganic_device_search.py --element Zn --element O --crystal-system cubic
    python3 tools/inorganic_device_search.py --coverage

WHAT A RANGE FILTER DOES WITH A MISSING VALUE
---------------------------------------------
It drops the row. Coverage is uneven -- `dielectric_total` is on 161 of 305 rows,
`me_avg` on 241, `exfoliation_energy_mev_a2` on 79 -- so asking for
`--dielectric-total-min 5` can only ever answer out of the 161 rows that have one, and the
result carries `searched` and `matched` counts so a caller can see how much of the shelf
the question could reach. `--has-<field>` asks for presence without a bound. `--coverage`
prints the per-field counts and nothing else.

Nothing here is verified or recomputed: the values are the upstream collection's, taken as
given. Output is JSON on stdout. Stdlib only, no interpreter required beyond python3.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LANE = os.path.dirname(HERE)
WORKERS = os.path.join(LANE, "workers")
if WORKERS not in sys.path:
    sys.path.insert(0, WORKERS)

import _inorganic_device_library as lib  # noqa: E402

# Numeric columns a caller may bound. The flag name is the column with underscores turned
# into dashes, plus -min / -max; a few get a shorter alias nobody has to type in full.
RANGE_FIELDS = (
    "band_gap", "band_gap_direct", "energy_above_hull", "formation_energy_per_atom",
    "me_avg", "mh_avg", "dielectric_total", "dielectric_electronic", "dielectric_ionic",
    "eps_mean", "eps_aniso", "k_vrh", "g_vrh", "poisson_ratio", "e_modulus_est",
    "density", "magnetization", "dos_ef", "exfoliation_energy_mev_a2", "nelements",
    "nperiodic_dimensions",
)
ALIASES = {"exfoliation_energy_mev_a2": "exfoliation", "energy_above_hull": "e-hull",
           "formation_energy_per_atom": "e-form", "dielectric_total": "eps-total"}

# Kept short so a listing stays readable; --full prints every column.
BRIEF = ("code", "name", "formula", "reduced_formula", "crystal_system", "space_group",
         "nperiodic_dimensions", "band_gap", "energy_above_hull", "me_avg", "mh_avg",
         "dielectric_total", "k_vrh", "g_vrh", "poisson_ratio",
         "exfoliation_energy_mev_a2")


def _flag(field: str) -> str:
    return field.replace("_", "-")


def _add_ranges(parser) -> None:
    group = parser.add_argument_group(
        "descriptor ranges (inclusive; a row with no value for the field is dropped)")
    for field in RANGE_FIELDS:
        for bound in ("min", "max"):
            names = ["--%s-%s" % (_flag(field), bound)]
            if field in ALIASES:
                names.append("--%s-%s" % (ALIASES[field], bound))
            group.add_argument(*names, type=float, default=None,
                               dest="%s_%s" % (field, bound),
                               help=argparse.SUPPRESS if field in ALIASES else None)
        group.add_argument("--has-%s" % _flag(field), action="store_true",
                           dest="has_%s" % field,
                           help="only rows that carry a %s" % field)


def _matches(entry: dict, args) -> bool:
    for field in RANGE_FIELDS:
        low = getattr(args, "%s_min" % field)
        high = getattr(args, "%s_max" % field)
        want = getattr(args, "has_%s" % field)
        value = entry.get(field)
        if (low is not None or high is not None or want) and value is None:
            return False
        if low is not None and value < low:
            return False
        if high is not None and value > high:
            return False
    if args.crystal_system and (entry.get("crystal_system") or "").lower() \
            != args.crystal_system.lower():
        return False
    if args.space_group and str(entry.get("space_group")) != str(args.space_group):
        return False
    if args.element:
        present = {item.lower() for item in (entry.get("elements") or [])}
        reduced = (entry.get("reduced_formula") or "").lower()
        for wanted in args.element:
            token = wanted.lower()
            if token not in present and token not in reduced:
                return False
    if args.query:
        haystack = " ".join([
            str(entry.get("name", "")), str(entry.get("formula", "")),
            str(entry.get("reduced_formula", "")), str(entry.get("crystal_system", "")),
            str(entry.get("eg_class", "")), ",".join(entry.get("elements") or []),
        ]).lower()
        for token in args.query:
            if token.lower() not in haystack:
                return False
    return True


def _shape(entry: dict, full: bool) -> dict:
    if full:
        return entry
    return {field: entry.get(field) for field in BRIEF}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("query", nargs="*", help="substring(s); all must match")
    parser.add_argument("--code", type=int, default=None, help="show one code exactly")
    parser.add_argument("--formula", default=None,
                        help="exact formula, reduced formula or source id")
    parser.add_argument("--element", action="append", default=None,
                        help="require this element; repeatable")
    parser.add_argument("--crystal-system", default=None, help="cubic, tetragonal, ...")
    parser.add_argument("--space-group", default=None, help="space group number")
    parser.add_argument("--limit", type=int, default=25, help="0 shows everything")
    parser.add_argument("--sort", default="code",
                        help="column to sort by (default: code); rows missing it go last")
    parser.add_argument("--reverse", action="store_true", help="flip the sort")
    parser.add_argument("--full", action="store_true",
                        help="every column, not the brief selection")
    parser.add_argument("--coverage", action="store_true",
                        help="per-field row counts, then exit")
    parser.add_argument("--fields", action="store_true",
                        help="list the shelf's columns, then exit")
    _add_ranges(parser)
    args = parser.parse_args(argv)

    if not lib.ENTRIES:
        print(json.dumps({"error": "shelf is empty or missing",
                          "shelf": lib.BULK_SHELF}, indent=1))
        return 1

    if args.fields:
        print(json.dumps({"shelf": lib.BULK_SHELF, "fields": list(lib.FIELDS)}, indent=1))
        return 0

    if args.coverage:
        print(json.dumps({"shelf": lib.BULK_SHELF, "entries": len(lib.ENTRIES),
                          "kind": "bulk crystals (nperiodic_dimensions == 3), not 2-D",
                          "coverage": lib.coverage(lib.FIELDS)}, indent=1))
        return 0

    if args.code is not None:
        entry = lib.by_code(args.code)
        if entry is None:
            print(json.dumps({"code": args.code, "found": False}, indent=1))
            return 1
        print(json.dumps({"code": args.code, "found": True,
                          "entry": _shape(entry, True)}, indent=1))
        return 0

    if args.formula:
        pool = lib.by_formula(args.formula)
    else:
        pool = [lib.by_code(code) for code in sorted(lib.ENTRIES)]

    matched = [entry for entry in pool if _matches(entry, args)]

    key = args.sort
    if key and key != "code":
        def _rank(entry):
            value = entry.get(key)
            return (value is None, value if value is not None else 0)
        try:
            matched.sort(key=_rank, reverse=args.reverse)
        except TypeError:
            matched.sort(key=lambda entry: str(entry.get(key) or ""),
                         reverse=args.reverse)
    else:
        matched.sort(key=lambda entry: entry["code"], reverse=args.reverse)

    shown = matched if not args.limit else matched[:args.limit]
    payload = {
        "shelf": os.path.relpath(lib.BULK_SHELF, LANE),
        "kind": "bulk crystals (nperiodic_dimensions == 3), not 2-D; "
                "some are exfoliable parents",
        "searched": len(pool),
        "matched": len(matched),
        "shown": len(shown),
        "results": [_shape(entry, args.full) for entry in shown],
    }
    print(json.dumps(payload, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
