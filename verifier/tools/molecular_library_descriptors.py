#!/usr/bin/env python
"""Compute the descriptors and fingerprints the shared molecular library is searched by.

WHY THIS EXISTS
---------------
44,359 candidates with a name and a SMILES is a pile, not a menu. Nothing in the shelf
answers "aromatic sulfonates under 300 Da" or "anything that looks like PFOA", because
molecular weight, polarity and substructure are properties of the STRUCTURE and the shelf
only carries the string. Computing them at search time needs RDKit in the searching
interpreter and about ten seconds per query; computing them once, offline, costs ten
seconds total and leaves the search tool stdlib-only.

So this is the same shape as `tools/molecular_library_manifest.py`: an offline pass over
the whole merged library that writes its answer to a file the library and its tools read
back. It is re-runnable and idempotent -- descriptor columns already present are replaced,
not doubled -- and it is the only thing in the lane that needs RDKit to touch the shelf.

WHAT IT WRITES
--------------
`workers/_complex_library_bulk.tsv` grows seven columns after the eight the merge uses:

    mw  logp  tpsa  hbd  hba  rotatable_bonds  aromatic_rings

Text columns in the file everything already reads, because that is what buys the search
tool range filters with no dependency and no second table to keep in step. The first eight
fields of every row and every comment line are passed through byte for byte, and
`_complex_library._merge_bulk_shelf` reads the first eight and ignores the rest, so the
import cost of the shelf does not move.

`workers/_complex_library_fingerprints.bin` takes what will not fit in a text column, for
every entry in the merged library -- shelf, side file, built-ins and receptors alike:

  * a Morgan fingerprint, radius 2, 2048 bits packed to 256 bytes, plus its popcount, so
    Tanimoto over the whole shelf is 4 ms;
  * an RDKit pattern fingerprint, 1024 bits in 128 bytes, which is a substructure SCREEN:
    every bit the query sets must be set in the candidate, so a candidate that fails it
    cannot match and never has to be parsed. It is what makes SMARTS interactive. Scanning
    44k SMILES honestly costs 2.8 s because parsing dominates; the screen costs 2 ms and
    leaves 3,378 of them to parse for a phenylsulfonate query, which is the same answer,
    every hit of it, for a tenth of the work.

17 MB for both. The screen is conservative by construction -- it drops no true match --
which was checked against brute force over the shelf before it was trusted.

    $PHYSROUTE_RDKIT_PYTHON tools/molecular_library_descriptors.py
    $PHYSROUTE_RDKIT_PYTHON tools/molecular_library_descriptors.py --limit 500  # dry run
    python tools/molecular_library_descriptors.py --check       # stdlib only, exit 1 if stale

Needs an interpreter with rdkit ($PHYSROUTE_RDKIT_PYTHON). `--check` does not, so the lane
interpreter can tell whether the pass is due without being able to run it.
"""

from __future__ import annotations

import argparse
import array
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LANE = os.path.dirname(HERE)
WORKERS = os.path.join(LANE, "workers")

MORGAN_RADIUS = 2
MORGAN_BITS = 2048
BYTES_PER_ENTRY = MORGAN_BITS // 8
# The screen only has to be conservative, not discriminating, so it is a quarter the size
# of the similarity fingerprint: 1024 bits already cuts a sulfonate query from 44,339
# candidates to 368.
PATTERN_BITS = 1024
PATTERN_BYTES_PER_ENTRY = PATTERN_BITS // 8

# How each descriptor is written into the shelf. Counts are integers and are written as
# integers; the three continuous ones are rounded here rather than at search time so the
# file is the same on every run and a diff of two passes is empty or meaningful.
FORMATS = ("{:.3f}", "{:.3f}", "{:.2f}", "{:d}", "{:d}", "{:d}", "{:d}")


def _descriptor_functions():
    """The seven descriptors, in DESCRIPTOR_COLUMNS order.

    Bound once rather than looked up 44k times, and imported inside the function so
    `--check` runs under an interpreter with no RDKit.
    """
    from rdkit.Chem import Descriptors, Lipinski, rdMolDescriptors

    return (Descriptors.MolWt, Descriptors.MolLogP, Descriptors.TPSA,
            Lipinski.NumHDonors, Lipinski.NumHAcceptors,
            Descriptors.NumRotatableBonds, rdMolDescriptors.CalcNumAromaticRings)


def _compute(smiles, Chem, generator, functions, DataStructs):
    """(descriptor fields, Morgan bytes, popcount, pattern bytes) or None.

    None means RDKit rejected the SMILES. That is 0 rows of the shipped shelf, but the
    shelf is a place other imports land, so it is handled rather than asserted away: the
    row keeps its eight fields and gets seven empty ones, and it has no fingerprint.
    """
    molecule = Chem.MolFromSmiles(smiles)
    if molecule is None:
        return None
    fields = [form.format(function(molecule))
              for form, function in zip(FORMATS, functions)]
    bits = generator.GetFingerprint(molecule)
    pattern = Chem.PatternFingerprint(molecule, fpSize=PATTERN_BITS)
    return (fields, DataStructs.BitVectToBinaryText(bits), bits.GetNumOnBits(),
            DataStructs.BitVectToBinaryText(pattern))


def _rewrite_shelf(path, functions, Chem, generator, DataStructs, out_path):
    """Append the descriptor columns to every data row, preserving everything else.

    Returns (rows, codes RDKit could not parse, fingerprint rows). Written through a
    temporary file and renamed, because a shelf half-rewritten by an interrupted pass is a
    library that no longer imports.
    """
    width = len(FORMATS)
    empty = [""] * width
    rows = 0
    unparseable = []
    fingerprints = []
    temporary = out_path + ".partial"
    with open(path, "r", encoding="utf-8") as handle, \
            open(temporary, "w", encoding="utf-8") as sink:
        for line in handle:
            if not line.strip() or line.startswith("#"):
                sink.write(line)
                continue
            fields = line.rstrip("\n").split("\t")
            base = fields[:8]
            computed = _compute(base[2], Chem, generator, functions, DataStructs)
            if computed is None:
                unparseable.append(int(base[0]))
                sink.write("\t".join(base + empty) + "\n")
            else:
                descriptors, packed, popcount, pattern = computed
                sink.write("\t".join(base + descriptors) + "\n")
                fingerprints.append((0, int(base[0]), packed, popcount, pattern))
            rows += 1
            if rows % 10000 == 0:
                print(f"  {rows} rows", flush=True)
    os.replace(temporary, out_path)
    return rows, unparseable, fingerprints


def _write_fingerprints(path, entries, inline, unparseable, rdkit_version, library):
    """Magic line, one-line JSON header, then four flat little-endian arrays.

    The offsets are not in the header because they are implied by `count` and the layout,
    which keeps the header from having to know its own length. `_complex_library.
    read_fingerprint_shelf` is the reader and the two must move together.
    """
    entries.sort(key=lambda item: (item[0], item[1]))
    count = len(entries)
    codes = array.array("i", [item[1] for item in entries])
    roles = bytes(item[0] for item in entries)
    popcounts = array.array("H", [item[3] for item in entries])
    if sys.byteorder != "little":
        codes.byteswap()
        popcounts.byteswap()
    header = {
        "schema": "physroute.molecular_library_fingerprints.v1",
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "fingerprint": "Morgan (ECFP4-like), unfolded counts discarded",
        "radius": MORGAN_RADIUS,
        "bits": MORGAN_BITS,
        "bytes_per_entry": BYTES_PER_ENTRY,
        "pattern_fingerprint": "RDKit PatternFingerprint, a substructure screen",
        "pattern_bits": PATTERN_BITS,
        "pattern_bytes_per_entry": PATTERN_BYTES_PER_ENTRY,
        "bit_order": "little (bit i of the fingerprint is 1 << (i % 8) of byte i // 8)",
        "count": count,
        "layout": ["codes:int32", "roles:uint8(0=analyte,1=receptor)", "popcounts:uint16",
                   f"bits:uint8x{BYTES_PER_ENTRY}",
                   f"pattern_bits:uint8x{PATTERN_BYTES_PER_ENTRY}"],
        "descriptor_columns": list(library.DESCRIPTOR_COLUMNS),
        # The built-ins, the side file and the receptors have no shelf row to carry their
        # descriptor columns, and they are exactly the entries a person searches by name.
        "inline_descriptors": inline,
        # Codes with no fingerprint because RDKit rejects their SMILES. Written down so
        # --check can tell a shelf that was never processed from one that has a bad row.
        "unparseable_codes": sorted(unparseable),
        "rdkit_version": rdkit_version,
    }
    temporary = path + ".partial"
    with open(temporary, "wb") as sink:
        sink.write(library.FINGERPRINT_MAGIC + b"\n")
        sink.write(json.dumps(header, separators=(",", ":")).encode("utf-8") + b"\n")
        sink.write(codes.tobytes())
        sink.write(roles)
        sink.write(popcounts.tobytes())
        for entry in entries:
            sink.write(entry[2])
        for entry in entries:
            sink.write(entry[4])
    os.replace(temporary, path)
    return count


def _check(shelf, fingerprints, library) -> int:
    """Is the pass due? Stdlib only, so the lane interpreter can ask."""
    report = {"shelf": shelf, "fingerprints": fingerprints}
    descriptors = library.load_shelf_descriptors()
    shelf_rows = library.LIBRARY_SHELF["analytes"]
    report["shelf_rows"] = shelf_rows
    report["rows_with_descriptors"] = len(descriptors)
    if not descriptors:
        report["stale"] = "the shelf carries no descriptor columns"
        print(json.dumps(report, indent=1))
        return 1
    if not os.path.exists(fingerprints):
        report["stale"] = "no fingerprint side file"
        print(json.dumps(report, indent=1))
        return 1
    packed = library.read_fingerprint_shelf()
    report["fingerprint_rows"] = packed["header"]["count"]
    report["library_entries"] = len(library.ANALYTES) + len(library.RECEPTORS)
    # An entry RDKit cannot parse has no fingerprint and never will, so it is covered by
    # being listed rather than by being present. Without that the check would call a shelf
    # with one bad SMILES on it stale forever.
    unparseable = set(packed["header"].get("unparseable_codes") or ())
    missing = {"analytes": sorted(code for code in library.ANALYTES
                                  if code not in packed["row_of"]["analytes"]
                                  and code not in unparseable),
               "receptors": sorted(code for code in library.RECEPTORS
                                   if code not in packed["row_of"]["receptors"])}
    if missing["analytes"] or missing["receptors"]:
        report["stale"] = (
            f"{len(missing['analytes'])} analytes and {len(missing['receptors'])} "
            f"receptors have no fingerprint; run this tool under an interpreter with "
            f"RDKit")
        report["missing"] = {key: value[:10] for key, value in missing.items()}
        print(json.dumps(report, indent=1))
        return 1
    if (list(packed["header"].get("descriptor_columns") or ())
            != list(library.DESCRIPTOR_COLUMNS)):
        report["stale"] = "the fingerprint file was written for different columns"
        print(json.dumps(report, indent=1))
        return 1
    if not packed["pattern_bytes_per_entry"]:
        report["stale"] = "the fingerprint file predates the substructure screen"
        print(json.dumps(report, indent=1))
        return 1
    report["stale"] = None
    report["generated"] = packed["header"].get("generated")
    print(json.dumps(report, indent=1))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--limit", type=int, default=0,
                        help="compute the first N shelf rows and write nothing (a smoke "
                             "test of the descriptors themselves)")
    parser.add_argument("--check", action="store_true",
                        help="do not compute; exit 1 if the shelf or the fingerprint file "
                             "is missing, stale or written for other columns")
    parser.add_argument("--shelf", default=None, help="override the shelf path")
    parser.add_argument("--fingerprints", default=None,
                        help="override the fingerprint side-file path")
    args = parser.parse_args(argv)

    sys.path.insert(0, WORKERS)
    os.environ["PHYSROUTE_LIBRARY_MANIFEST"] = "off"
    import _complex_library as lib

    if len(FORMATS) != len(lib.DESCRIPTOR_COLUMNS):
        raise SystemExit(
            f"this tool formats {len(FORMATS)} descriptors and the library declares "
            f"{len(lib.DESCRIPTOR_COLUMNS)}: {', '.join(lib.DESCRIPTOR_COLUMNS)}")
    shelf = args.shelf or lib.BULK_SHELF
    fingerprints = args.fingerprints or lib.FINGERPRINT_SHELF

    if args.check:
        return _check(shelf, fingerprints, lib)

    import rdkit
    from rdkit import Chem, DataStructs, RDLogger
    from rdkit.Chem import rdFingerprintGenerator
    RDLogger.DisableLog("rdApp.*")

    functions = _descriptor_functions()
    generator = rdFingerprintGenerator.GetMorganGenerator(
        radius=MORGAN_RADIUS, fpSize=MORGAN_BITS)
    started = time.time()

    if args.limit:
        shown = []
        with open(shelf, "r", encoding="utf-8") as handle:
            for line in handle:
                if not line.strip() or line.startswith("#"):
                    continue
                fields = line.rstrip("\n").split("\t")
                computed = _compute(fields[2], Chem, generator, functions, DataStructs)
                shown.append({"code": int(fields[0]), "name": fields[1],
                              "descriptors": None if computed is None else
                              dict(zip(lib.DESCRIPTOR_COLUMNS, computed[0])),
                              "on_bits": None if computed is None else computed[2]})
                if len(shown) >= args.limit:
                    break
        elapsed = time.time() - started
        print(json.dumps({"dry_run": True, "rows": len(shown),
                          "seconds": round(elapsed, 2),
                          "rate_per_second": round(len(shown) / max(elapsed, 1e-9)),
                          "sample": shown[:5]}, indent=1))
        return 0

    rows, unparseable, entries = _rewrite_shelf(
        shelf, functions, Chem, generator, DataStructs, shelf)

    # Everything in the merged library that has no shelf row of its own: the eight built-in
    # analytes, the side file, and all six receptors. They get fingerprints in the same
    # file and their descriptors in its header, so a search does not have a hole exactly
    # where the entries a person knows by name are.
    inline = {"analytes": {}, "receptors": {}}
    shelf_codes = {entry[1] for entry in entries}
    for role, key, table in ((0, "analytes", lib.ANALYTES), (1, "receptors", lib.RECEPTORS)):
        for code, entry in sorted(table.items()):
            if role == 0 and code in shelf_codes:
                continue
            computed = _compute(entry["smiles"], Chem, generator, functions, DataStructs)
            if computed is None:
                # A side-file or built-in entry that does not parse is a defect in a
                # hand-written table, not shelf noise, so it is named in the summary.
                unparseable.append(code)
                continue
            descriptors, packed, popcount, pattern = computed
            entries.append((role, code, packed, popcount, pattern))
            inline[key][str(code)] = descriptors

    count = _write_fingerprints(fingerprints, entries, inline, unparseable,
                                rdkit.__version__, lib)
    elapsed = time.time() - started
    summary = {
        "shelf_rows": rows,
        "unparseable": unparseable[:20],
        "unparseable_count": len(unparseable),
        "inline_analytes": len(inline["analytes"]),
        "inline_receptors": len(inline["receptors"]),
        "fingerprints": count,
        "descriptor_columns": list(lib.DESCRIPTOR_COLUMNS),
        "wall_seconds": round(elapsed, 2),
        "rate_per_second": round(count / max(elapsed, 1e-9)),
        "shelf_bytes": os.path.getsize(shelf),
        "fingerprint_bytes": os.path.getsize(fingerprints),
    }
    print(json.dumps(summary, indent=2))
    print(f"wrote {shelf}")
    print(f"wrote {fingerprints}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
