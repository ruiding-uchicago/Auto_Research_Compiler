#!/usr/bin/env python3
"""Search the polymer shelf by text, by SMILES substring or by descriptor range.

The shelf is 250 polymers wide and half its columns are sparse, so the question a planner
actually asks is not "what is polymer 226" but "which of these carry a glass transition
below 0 C and a dielectric constant I can charge". This answers that, on stdout, as JSON.

    python3 tools/polymer_library_search.py --limit 3
    python3 tools/polymer_library_search.py polystyrene
    python3 tools/polymer_library_search.py --code 226
    python3 tools/polymer_library_search.py --name "PDMS"
    python3 tools/polymer_library_search.py --tg-max 0 --has density_g_cm3
    python3 tools/polymer_library_search.py --smiles c1ccccc1 --sort tg --reverse
    python3 tools/polymer_library_search.py --fields          # the columns and their fill

Stdlib only, and it never touches the network: it reads `workers/_polymer_library.py`,
which reads `workers/_polymer_library_bulk.tsv`. A range filter drops rows whose value is
missing, because unknown does not satisfy a range -- so `--tg-min -50` answers out of the
118 rows that carry a Tg, not out of all 250, and the payload says so.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LANE = os.path.dirname(HERE)
WORKERS = os.path.join(LANE, "workers")

TOKENS = re.compile(r"[^0-9a-z]+")
# Short spellings for the flags nobody wants to type in full.
FLAG_ALIASES = {
    "Tg_C": "tg", "Tm_C": "tm", "Td_C": "td",
    "density_g_cm3": "density", "molar_mass_repeat_g_mol": "repeat-mw",
    "youngs_modulus_GPa": "modulus", "tensile_strength_MPa": "tensile",
    "dielectric_constant": "eps", "refractive_index": "ri",
    "monomer_MolecularWeight": "monomer-mw", "monomer_TPSA": "tpsa",
    "monomer_XLogP": "logp", "monomer_aromatic_rings": "arom",
    "data_completeness": "completeness",
}
# Fields a text query is matched against.
TEXT_FIELDS = ("name", "slug", "iupac_name", "abbreviations", "cas_number",
               "polymerization_method", "repeat_unit_smiles")


def _add_range_arguments(parser, columns):
    """--tg-min/--tg-max and so on, generated from the shelf's own numeric columns."""
    group = parser.add_argument_group("descriptor ranges (inclusive; missing never matches)")
    for column in columns:
        names = ["--" + column.replace("_", "-").lower()]
        alias = FLAG_ALIASES.get(column)
        for bound in ("min", "max"):
            flags = [f"{names[0]}-{bound}"]
            if alias:
                flags.append(f"--{alias}-{bound}")
            group.add_argument(*flags, type=float, default=None,
                               dest=f"{column}__{bound}",
                               help=f"{column} at {'least' if bound == 'min' else 'most'}")


def _relevance(record, needles):
    """How well a hit answers the words that were typed. Same ordering as `lib.find`."""
    if not needles:
        return 0
    name = record["name"].casefold()
    words = set(TOKENS.split(name))
    elsewhere = " ".join(str(record.get(field) or "") for field in TEXT_FIELDS[1:]).casefold()
    score = 0
    for needle in needles:
        if name == needle:
            score += 100
        elif needle in words:
            score += 60
        elif name.startswith(needle):
            score += 45
        elif needle in name:
            score += 25
        elif needle in elsewhere:
            score += 10
        else:
            score += 5
    return score


def _sort_key(name, numeric):
    if name == "relevance":
        return lambda hit: (-hit["_relevance"], len(hit["record"]["name"]), hit["code"])
    if name == "code":
        return lambda hit: hit["code"]
    if name == "name":
        return lambda hit: (hit["record"]["name"].casefold(), hit["code"])
    # A row with no value sorts last whichever way the sort runs, not as if it were zero.
    return lambda hit: (hit["record"].get(name) is None,
                        hit["record"].get(name) if hit["record"].get(name) is not None
                        else 0.0,
                        hit["code"])


def _shown(record, code, fields):
    """One result. `--full` gives every column; the default gives the useful ones plus
    whatever the query filtered or sorted on, so a range query always shows its own
    column."""
    if fields is None:
        return {"code": code, **{key: value for key, value in record.items()
                                 if key not in ("source",)}}
    out = {"code": code, "name": record["name"], "slug": record["slug"],
           "repeat_unit_smiles": record["repeat_unit_smiles"]}
    for field in fields:
        out[field] = record.get(field)
    return out


def main(argv=None) -> int:
    started = time.perf_counter()
    sys.path.insert(0, WORKERS)
    import _polymer_library as lib

    numeric = list(lib.NUMERIC_FIELDS)

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("query", nargs="*", help="substring(s); all must match")
    parser.add_argument("--code", type=int, default=None, help="show one code exactly")
    parser.add_argument("--name", default=None,
                        help="exact lookup by name, IUPAC name, abbreviation or slug")
    parser.add_argument("--smiles", default=None,
                        help="substring of the repeat-unit SMILES (not a substructure "
                             "search; this shelf carries no fingerprints)")
    parser.add_argument("--method", default=None,
                        help="substring of polymerization_method")
    parser.add_argument("--has", action="append", default=[], metavar="FIELD",
                        help="only rows carrying this field; repeatable")
    parser.add_argument("--fields", action="store_true",
                        help="list the shelf's columns and how many rows carry each, "
                             "then exit")
    parser.add_argument("--full", action="store_true",
                        help="every column of every hit, not the summary view")
    parser.add_argument("--limit", type=int, default=25, help="0 shows everything")
    parser.add_argument("--sort", default=None,
                        choices=["relevance", "code", "name", *numeric],
                        help="default: relevance")
    parser.add_argument("--reverse", action="store_true", help="flip the sort")
    _add_range_arguments(parser, numeric)
    args = parser.parse_args(argv)

    if args.fields:
        print(json.dumps({"library_size": len(lib.POLYMERS),
                          "shelf": lib.SHELF["source"],
                          "numeric_fields": numeric,
                          "fill": lib.fill_counts()}, indent=1))
        return 0

    if not lib.POLYMERS:
        print(json.dumps({"error": "the polymer shelf is empty. Is "
                                   "PHYSROUTE_POLYMER_SHELF=off, or is "
                                   "workers/_polymer_library_bulk.tsv missing?"}, indent=1))
        return 2

    for field in args.has:
        if field not in lib.SHELF_FIELDS:
            print(json.dumps({"error": f"--has {field!r} is not a shelf field",
                              "fields": list(lib.SHELF_FIELDS)}, indent=1))
            return 2

    if args.code is not None:
        record = lib.get(args.code)
        if record is None:
            print(json.dumps({"code": args.code, "found": False,
                              "code_range": [min(lib.POLYMERS), max(lib.POLYMERS)]},
                             indent=1))
            return 1
        print(json.dumps(record, indent=1))
        return 0

    if args.name is not None:
        record = lib.by_name(args.name)
        if record is None:
            print(json.dumps({"name": args.name, "found": False,
                              "did_you_mean": [{"code": code, "name": name}
                                               for code, name in lib.find(args.name, 5)]},
                             indent=1))
            return 1
        print(json.dumps(record, indent=1))
        return 0

    ranges = [(column, getattr(args, f"{column}__min"), getattr(args, f"{column}__max"))
              for column in numeric
              if getattr(args, f"{column}__min") is not None
              or getattr(args, f"{column}__max") is not None]

    needles = [q.casefold() for q in args.query]
    smiles_needle = args.smiles.casefold() if args.smiles else None
    method_needle = args.method.casefold() if args.method else None
    hits = []
    for code in lib.codes():
        record = lib.POLYMERS[code]
        if any(record.get(field) is None for field in args.has):
            continue
        if smiles_needle and smiles_needle not in (record["repeat_unit_smiles"] or "").casefold():
            continue
        if method_needle and method_needle not in (record.get("polymerization_method")
                                                   or "").casefold():
            continue
        if needles:
            haystack = " ".join(str(record.get(field) or "")
                                for field in TEXT_FIELDS).casefold()
            if not all(needle in haystack for needle in needles):
                continue
        if ranges:
            value_missing = False
            for column, low, high in ranges:
                value = record.get(column)
                if value is None:                 # unknown does not satisfy a range
                    value_missing = True
                    break
                if (low is not None and value < low) or (high is not None and value > high):
                    value_missing = True
                    break
            if value_missing:
                continue
        hits.append({"code": code, "record": record,
                     "_relevance": _relevance(record, needles)})

    sort = args.sort or "relevance"
    hits.sort(key=_sort_key(sort, numeric))
    if args.reverse:
        # Rows with no value for the sort column stay at the bottom either way -- flipping
        # them to the top would answer "highest Tg" with the rows that have no Tg at all.
        def _absent(hit):
            return sort in numeric and hit["record"].get(sort) is None

        present = [hit for hit in hits if not _absent(hit)]
        missing = [hit for hit in hits if _absent(hit)]
        present.reverse()
        hits = present + missing

    shown = hits if args.limit <= 0 else hits[:args.limit]
    extra = None
    if not args.full:
        extra = []
        for field in [column for column, _, _ in ranges] + list(args.has):
            if field not in extra:
                extra.append(field)
        if sort in numeric and sort not in extra:
            extra.append(sort)
        if not extra:
            extra = ["Tg_C", "density_g_cm3", "molar_mass_repeat_g_mol"]
    results = [_shown(hit["record"], hit["code"], None if args.full else extra)
               for hit in shown]

    payload = {"matches": len(hits), "shown": len(results),
               "library_size": len(lib.POLYMERS),
               "sort": sort,
               "elapsed_ms": round((time.perf_counter() - started) * 1000, 1)}
    if ranges:
        payload["ranges"] = [{"field": column, "min": low, "max": high,
                              "rows_carrying_field": len(lib.available(column))}
                             for column, low, high in ranges]
    payload["results"] = results
    print(json.dumps(payload, indent=1))
    return 0 if hits else 1


if __name__ == "__main__":
    raise SystemExit(main())
