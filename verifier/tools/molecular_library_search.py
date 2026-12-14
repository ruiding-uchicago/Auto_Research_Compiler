#!/usr/bin/env python3
"""Search the shared molecular library by text, descriptor range, substructure or similarity.

A twenty-entry library was readable. A forty-four-thousand-entry one is not, and a shelf an
agent cannot search is a shelf it will not use -- it will instead write a new side-file
entry for a molecule that is already there, at a new code, and the two will disagree.

Substring matching alone does not make it searchable either. "aromatic sulfonate" matches
nothing, because no name in the shelf contains the word "aromatic"; `--smiles
"c1ccccc1S(=O)(=O)"` finds 32 of the several hundred phenylsulfonates and misses every one
written sulfonyl-first. Those are questions about STRUCTURE, and the answers come from the
descriptor columns and the fingerprints that `tools/molecular_library_descriptors.py`
computed once, offline:

    python tools/molecular_library_search.py pfoa
    python tools/molecular_library_search.py --source freesolv --has-hydration
    python tools/molecular_library_search.py --mw-max 300 --aromatic-rings-min 1 \
                                             --smarts "S(=O)(=O)[O-,OX2H1]"
    python tools/molecular_library_search.py --similar-to 0 --similarity-min 0.5
    python tools/molecular_library_search.py --similar-to "OC(=O)C(F)(F)F" --buildable
    python tools/molecular_library_search.py --logp-min 4 --sort mw --reverse
    python tools/molecular_library_search.py --code 4213

WHAT NEEDS WHAT
---------------
Text, source, charge, hydration and every descriptor range are stdlib-only: they read the
shelf's own columns and run under the lane interpreter in a few hundred milliseconds.
Similarity reads the packed fingerprints, which is also stdlib -- numpy makes it 4 ms
instead of 23, and is used when it is importable. Only `--smarts` needs RDKit, because
only a substructure match needs a molecule. Anything unavailable is refused with a message
saying what to run it under, never with a traceback.

Output is JSON on stdout. `--buildable` drops the codes the build manifest records as
unconstructable, which is what a planner should pass before committing compute.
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

RDKIT_INTERPRETER = os.environ.get("PHYSROUTE_RDKIT_PYTHON", "python3")
DEFAULT_SIMILARITY = 0.35
# Short spellings for the two descriptor flags nobody wants to type in full.
FLAG_ALIASES = {"rotatable_bonds": "rotb", "aromatic_rings": "arom"}
TOKENS = re.compile(r"[^0-9a-z]+")


def _popcount(value, _native=getattr(int, "bit_count", None)):
    """Set bits in an int: the builtin on 3.10 and up, a string count on anything older."""
    return _native(value) if _native is not None else bin(value).count("1")


def _optional(name):
    """Import a module if this interpreter has it, else None. No traceback either way."""
    try:
        return __import__(name)
    except ImportError:
        return None


def _refuse(message, **extra):
    """Say what is missing and what would provide it, on stdout, as JSON."""
    print(json.dumps({"error": message, **extra}, indent=1))
    return 2


def _add_range_arguments(parser, columns):
    """--mw-min/--mw-max and so on, generated from the library's own column list."""
    group = parser.add_argument_group("descriptor ranges (inclusive, stdlib only)")
    for column in columns:
        flag = column.replace("_", "-")
        alias = FLAG_ALIASES.get(column)
        for bound in ("min", "max"):
            names = [f"--{flag}-{bound}"]
            if alias:
                names.append(f"--{alias}-{bound}")
            group.add_argument(*names, type=float, default=None, dest=f"{column}_{bound}",
                               help=f"{column} at {'least' if bound == 'min' else 'most'}")


def _descriptor_table(lib, role):
    """`{code: tuple}` for one table: the shelf's columns plus the inline block.

    The built-ins, the side file and the receptors have no shelf row, and they are exactly
    the entries a person searches for by name, so their descriptors ride in the header of
    the fingerprint file and are read from there -- two lines, not seventeen megabytes.
    """
    values = lib.load_shelf_descriptors() if role == "analytes" else {}
    try:
        header = lib.read_fingerprint_shelf(header_only=True)["header"]
    except (OSError, ValueError, RuntimeError):
        return values
    inline = (header.get("inline_descriptors") or {}).get(role) or {}
    for code, row in inline.items():
        values[int(code)] = tuple(cast(item)
                                  for cast, item in zip(lib.DESCRIPTOR_TYPES, row))
    return values


def _similarities(shelf, query_bits, query_popcount, numpy):
    """Tanimoto of the query against every row of the fingerprint file."""
    width = shelf["bytes_per_entry"]
    count = len(shelf["codes"])
    popcounts = shelf["popcounts"]
    if numpy is not None:
        fingerprints = numpy.frombuffer(shelf["bits"],
                                        dtype=numpy.uint8).reshape(count, width)
        query = numpy.frombuffer(query_bits, dtype=numpy.uint8)
        overlap = fingerprints & query
        if hasattr(numpy, "bitwise_count"):
            intersection = numpy.bitwise_count(overlap).sum(axis=1, dtype=numpy.int64)
        else:
            table = numpy.array([bin(value).count("1") for value in range(256)],
                                dtype=numpy.uint8)
            intersection = table[overlap].sum(axis=1, dtype=numpy.int64)
        union = query_popcount + numpy.asarray(popcounts, dtype=numpy.int64) - intersection
        return intersection / numpy.maximum(union, 1)
    # Stdlib: one big int per candidate and int.bit_count. 23 ms over the whole shelf,
    # which is slower than numpy and still faster than anyone can read the answer.
    query = int.from_bytes(query_bits, "little")
    bits = shelf["bits"]
    out = []
    for row in range(count):
        start = row * width
        intersection = _popcount(
            int.from_bytes(bits[start:start + width], "little") & query)
        union = query_popcount + popcounts[row] - intersection
        out.append(intersection / union if union else 0.0)
    return out


def _screen(shelf, query_bits, numpy):
    """Which rows COULD contain the query substructure, from the pattern fingerprints.

    Conservative: every bit the query sets must be set in the candidate, so a row that
    fails cannot match and never has to be parsed. This is the whole reason a SMARTS query
    answers in a fifth of a second rather than in three seconds.
    """
    width = shelf["pattern_bytes_per_entry"]
    count = len(shelf["codes"])
    if numpy is not None:
        patterns = numpy.frombuffer(shelf["pattern_bits"],
                                    dtype=numpy.uint8).reshape(count, width)
        query = numpy.frombuffer(query_bits, dtype=numpy.uint8)
        return ((patterns & query) == query).all(axis=1)
    query = int.from_bytes(query_bits, "little")
    bits = shelf["pattern_bits"]
    return [(int.from_bytes(bits[row * width:(row + 1) * width], "little") & query)
            == query for row in range(count)]


def _relevance(entry, needles):
    """How well a hit answers the words that were typed.

    Sorting by name length ranked the shelf by how briefly a molecule happened to be
    named, which is not a ranking, it is an accident: `sulfonate` answered with "Butyl
    benzenesulfonate" ahead of every entry actually called a sulfonate. Every needle has
    already matched somewhere or the entry would have been dropped; this asks WHERE it
    matched. An exact name beats the word standing on its own in the name, which beats a
    prefix of a longer word, which beats a substring, which beats a hit in the provenance
    or in the SMILES. Name length survives only as the last tie-break, where it usefully
    prefers the parent compound over a decorated salt of it.
    """
    if not needles:
        return 0
    name = entry["name"].casefold()
    words = set(TOKENS.split(name))
    elsewhere = " ".join((str(entry.get("provenance", "")),
                          str(entry.get("shelf_source", "")))).casefold()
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
            score += 5                                   # it matched inside the SMILES
    return score


def _sort_key(name, columns, index_of):
    """(key function, whether bigger is better) for one --sort choice."""
    if name == "similarity":
        return (lambda hit: (-hit.get("similarity", 0.0), hit["code"]), True)
    if name == "relevance":
        return (lambda hit: (-hit["_relevance"], hit.get("_failed", 0),
                             len(hit["name"]), hit["code"]), True)
    if name == "code":
        return (lambda hit: hit["code"], False)
    if name == "name":
        return (lambda hit: (hit["name"].casefold(), hit["code"]), False)
    position = index_of[name]
    # An entry with no descriptors sorts last whichever way the sort runs, rather than
    # sorting as if it were zero.
    return (lambda hit: (hit["_values"] is None,
                         hit["_values"][position] if hit["_values"] else 0.0,
                         hit["code"]), False)


def main(argv=None) -> int:
    started = time.perf_counter()
    sys.path.insert(0, WORKERS)
    import _complex_library as lib

    columns = lib.DESCRIPTOR_COLUMNS
    index_of = dict(lib.DESCRIPTOR_INDEX)

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("query", nargs="*", help="substring(s); all must match")
    parser.add_argument("--smiles", default=None,
                        help="substring of the SMILES string (not a substructure search; "
                             "for that use --smarts)")
    parser.add_argument("--source", default=None,
                        help="shelf source: freesolv, pfas, contaminant, "
                             "polymer_repeat_unit, side_file, builtin")
    parser.add_argument("--code", type=int, default=None, help="show one code exactly")
    parser.add_argument("--charge", type=int, default=None, help="formal charge filter")
    parser.add_argument("--has-hydration", action="store_true",
                        help="only entries carrying a measured hydration free energy")
    parser.add_argument("--buildable", action="store_true",
                        help="drop codes the build manifest records as unbuildable")
    parser.add_argument("--limit", type=int, default=25, help="0 shows everything")
    parser.add_argument("--receptors", action="store_true",
                        help="search the receptor table instead of the analyte table")
    _add_range_arguments(parser, columns)
    structure = parser.add_argument_group("structure (--smarts needs RDKit)")
    structure.add_argument("--smarts", default=None,
                           help="SMARTS substructure the candidate must contain")
    structure.add_argument("--similar-to", default=None, metavar="CODE|SMILES",
                           help="Tanimoto over Morgan-2048; a library code needs no "
                                "RDKit, a SMILES does")
    structure.add_argument("--similarity-min", type=float, default=None,
                           help=f"Tanimoto threshold (default {DEFAULT_SIMILARITY})")
    ranking = parser.add_argument_group("ranking")
    ranking.add_argument("--sort", default=None,
                         choices=["relevance", "similarity", "code", "name", *columns],
                         help="default: similarity when --similar-to is given, else "
                              "relevance")
    ranking.add_argument("--reverse", action="store_true", help="flip the sort")
    args = parser.parse_args(argv)

    role = "receptors" if args.receptors else "analytes"
    table = lib.RECEPTORS if args.receptors else lib.ANALYTES
    failures = lib.BUILD_MANIFEST_DATA[role]
    values = _descriptor_table(lib, role)
    notes = []

    def described(code):
        row = values.get(code)
        return None if row is None else dict(zip(columns, row))

    if args.code is not None:
        entry = table.get(args.code)
        if entry is None:
            print(json.dumps({"code": args.code, "found": False,
                              "code_range": [min(table), max(table)]}, indent=1))
            return 1
        record = dict(entry)
        record["code"] = args.code
        record["descriptors"] = described(args.code)
        record["build"] = failures.get(args.code) or {"category": "builds"}
        print(json.dumps(record, indent=1))
        return 0

    ranges = [(index_of[column], getattr(args, f"{column}_min"),
               getattr(args, f"{column}_max"))
              for column in columns
              if getattr(args, f"{column}_min") is not None
              or getattr(args, f"{column}_max") is not None]
    if ranges and not values:
        return _refuse(
            "the shelf carries no descriptor columns, so a range filter has nothing to "
            "read. Run tools/molecular_library_descriptors.py under "
            f"{RDKIT_INTERPRETER} first",
            requested=[columns[position] for position, _, _ in ranges])

    numpy = _optional("numpy")
    shelf = None
    if args.similar_to or args.smarts:
        try:
            shelf = lib.read_fingerprint_shelf()
        except (OSError, ValueError, RuntimeError) as error:
            if args.similar_to:
                return _refuse(
                    f"--similar-to needs the packed fingerprints and they are not "
                    f"readable ({error}). Run tools/molecular_library_descriptors.py "
                    f"under {RDKIT_INTERPRETER}")
            notes.append("no fingerprint file, so every candidate has to be parsed; "
                         "run tools/molecular_library_descriptors.py to make --smarts "
                         "twenty times faster")

    # Similarity: one vector over the whole file, computed before the loop, looked up per
    # candidate. 4 ms with numpy over 44k, so there is nothing to be gained by deferring
    # it behind the cheaper filters.
    similarity = None
    rows = {}
    if args.similar_to:
        rows = shelf["row_of"][role]
        threshold = (DEFAULT_SIMILARITY if args.similarity_min is None
                     else args.similarity_min)
        query_bits = None
        if args.similar_to.lstrip("-").isdigit():
            row = shelf["row_of"][role].get(int(args.similar_to))
            if row is None:
                return _refuse(f"--similar-to {args.similar_to} is not a code in the "
                               f"{role} block of the fingerprint file")
            width = shelf["bytes_per_entry"]
            query_bits = shelf["bits"][row * width:(row + 1) * width]
            query_popcount = shelf["popcounts"][row]
            reference = {"code": int(args.similar_to),
                         "name": table[int(args.similar_to)]["name"]}
        else:
            rdkit_chem = _optional("rdkit")
            if rdkit_chem is None:
                return _refuse(
                    "--similar-to with a SMILES needs RDKit to fingerprint the query. "
                    f"Run it under {RDKIT_INTERPRETER}, or pass a library code instead, "
                    "which needs nothing")
            from rdkit import Chem, DataStructs
            from rdkit.Chem import rdFingerprintGenerator
            molecule = Chem.MolFromSmiles(args.similar_to)
            if molecule is None:
                return _refuse(f"RDKit could not parse the query SMILES "
                               f"{args.similar_to!r}")
            generator = rdFingerprintGenerator.GetMorganGenerator(
                radius=int(shelf["header"]["radius"]),
                fpSize=int(shelf["header"]["bits"]))
            fingerprint = generator.GetFingerprint(molecule)
            query_bits = DataStructs.BitVectToBinaryText(fingerprint)
            query_popcount = fingerprint.GetNumOnBits()
            reference = {"smiles": args.similar_to}
        similarity = _similarities(shelf, query_bits, query_popcount, numpy)
        if numpy is None:
            notes.append("numpy is absent, so Tanimoto ran on stdlib big integers")
    elif args.similarity_min is not None:
        return _refuse("--similarity-min means nothing without --similar-to")

    needles = [q.casefold() for q in args.query]
    smiles_needle = args.smiles.casefold() if args.smiles else None
    hits = []
    for code, entry in table.items():
        if args.buildable and code in failures:
            continue
        if args.charge is not None and int(entry["charge"]) != args.charge:
            continue
        if args.has_hydration and entry.get("freesolv_hydration_kJ_per_mol") is None:
            continue
        if args.source:
            tag = entry.get("shelf_source") or entry.get("source") or "builtin"
            if args.source.casefold() not in tag.casefold():
                continue
        if smiles_needle and smiles_needle not in entry["smiles"].casefold():
            continue
        if needles:
            haystack = " ".join((entry["name"], entry["smiles"],
                                 str(entry.get("provenance", "")),
                                 str(entry.get("shelf_source", "")))).casefold()
            if not all(needle in haystack for needle in needles):
                continue
        row = values.get(code)
        if ranges:
            # No descriptors means unknown, and unknown does not satisfy a range.
            if row is None:
                continue
            if any((low is not None and row[position] < low)
                   or (high is not None and row[position] > high)
                   for position, low, high in ranges):
                continue
        score = 0.0
        if similarity is not None:
            index = rows.get(code)
            if index is None:
                continue
            score = float(similarity[index])
            if score < threshold:
                continue
        hits.append({"code": code, "name": entry["name"], "smiles": entry["smiles"],
                     "charge": entry["charge"],
                     "source": (entry.get("shelf_source") or entry.get("source")
                                or "builtin"),
                     "_values": row, "_relevance": _relevance(entry, needles),
                     "_failed": 1 if code in failures else 0,
                     "_similarity": score})

    substructure = None
    if args.smarts:
        rdkit_root = _optional("rdkit")
        if rdkit_root is None:
            return _refuse(
                f"--smarts needs RDKit, which this interpreter does not have. Run it "
                f"under {RDKIT_INTERPRETER}. Everything else in this tool -- text, "
                f"ranges, similarity -- works here",
                matches_before_substructure=len(hits))
        from rdkit import Chem, DataStructs, RDLogger
        RDLogger.DisableLog("rdApp.*")
        pattern = Chem.MolFromSmarts(args.smarts)
        if pattern is None:
            return _refuse(f"RDKit could not parse the SMARTS {args.smarts!r}")
        keep = None
        if shelf is not None and shelf["pattern_bytes_per_entry"]:
            query = DataStructs.BitVectToBinaryText(
                Chem.PatternFingerprint(pattern,
                                        fpSize=int(shelf["header"]["pattern_bits"])))
            keep = _screen(shelf, query, numpy)
            pattern_rows = shelf["row_of"][role]
        screened = []
        parsed = 0
        for hit in hits:
            if keep is not None:
                index = pattern_rows.get(hit["code"])
                if index is not None and not keep[index]:
                    continue
            molecule = Chem.MolFromSmiles(hit["smiles"])
            parsed += 1
            if molecule is not None and molecule.HasSubstructMatch(pattern):
                screened.append(hit)
        substructure = {"smarts": args.smarts, "candidates": len(hits),
                        "parsed": parsed, "matched": len(screened)}
        hits = screened

    default_sort = "similarity" if similarity is not None else "relevance"
    key, descending = _sort_key(args.sort or default_sort, columns, index_of)
    hits.sort(key=key)
    if args.reverse:
        hits.reverse()

    shown = hits if args.limit <= 0 else hits[:args.limit]
    results = []
    for hit in shown:
        record = {"code": hit["code"], "name": hit["name"], "smiles": hit["smiles"],
                  "charge": hit["charge"], "source": hit["source"]}
        entry = table[hit["code"]]
        if entry.get("provenance"):
            record["provenance"] = entry["provenance"]
        if entry.get("freesolv_hydration_kJ_per_mol") is not None:
            record["hydration_kJ_per_mol"] = entry["freesolv_hydration_kJ_per_mol"]
        if similarity is not None:
            record["similarity"] = round(hit["_similarity"], 4)
        record["descriptors"] = (None if hit["_values"] is None
                                 else dict(zip(columns, hit["_values"])))
        if hit["_failed"]:
            record["build_failure"] = failures[hit["code"]]["category"]
        results.append(record)

    payload = {"matches": len(hits), "shown": len(results),
               "library_size": len(table),
               "sort": args.sort or default_sort,
               "elapsed_ms": round((time.perf_counter() - started) * 1000, 1)}
    if similarity is not None:
        payload["similar_to"] = {**reference, "threshold": threshold}
    if substructure is not None:
        payload["substructure"] = substructure
    if notes:
        payload["notes"] = notes
    payload["results"] = results
    print(json.dumps(payload, indent=1))
    return 0 if hits else 1


if __name__ == "__main__":
    raise SystemExit(main())
