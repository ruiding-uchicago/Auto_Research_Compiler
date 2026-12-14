#!/usr/bin/env python3
"""Assemble the RASPA library intake from the shipped library manifests.

    python3 library/tools/build_library_side_file.py

Two files come out of this, and the split is the same one `_complex_library` settled:

  * `workers/_raspa_library_bulk.tsv` -- the machine-generated frameworks, one per line,
    tab separated. At 10,959 frameworks a JSON object of the same data costs 44 ms to parse
    and the TSV costs 24 ms, measured; this module is imported by every worker and by the
    engine registry, so that is 20 ms off every single lane invocation.
  * `workers/_raspa_library_extra.json` -- the hand-annotated entries, which today is the
    nineteen adsorbates. A framework somebody writes by hand belongs here too, and this
    script leaves any framework code in it that it did not generate itself alone.

CODES ARE PINNED, NOT DERIVED FROM THE CURRENT CONTENTS
--------------------------------------------------------
This is the one place codes are allocated. It used to number frameworks positionally --
zeolites by IZA code, then the CoRE MOF working set by filename -- which is deterministic
only while the set does not grow. Growing the shelf from a 1,000-structure sample to every
eligible structure inserts thousands of filenames alphabetically among the old ones, and
positional numbering would have silently renumbered every framework a retained record
points at.

So `library/code_pins.json` is an append-only ledger of name -> code. Everything already
shipped keeps its code; a new framework takes the first code above the highest pinned one,
in the same fixed order as before (IZA zeolites by framework type code, then CoRE MOF by
filename); an attempt to move a pinned code is refused loudly. Re-running on the same
manifests reproduces both files byte for byte.

Built-in codes (framework 0 MFI_SI, 1 IRMOF-1; adsorbate 0 methane, 1 CO2) are never
emitted: `workers/_raspa_library.py` refuses a collision loudly, and this script starts
above the built-in maximum for exactly that reason.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

LANE = Path(__file__).resolve().parents[2]
BUILTIN_FRAMEWORKS = 2      # codes 0 and 1
BUILTIN_ADSORBATES = 2      # codes 0 and 1
PINS = LANE / "library/code_pins.json"

# The framework entry flattened, in the shelf's column order after the code.
SHELF_COLUMNS = ("name", "cif", "fixture", "shortest_cell_A", "unit_cell_g_per_mol",
                 "formula", "charge_method", "note")


def load(path: Path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def shelf_row(code: int, entry: dict) -> str:
    """One TSV line. A tab or a newline in a value would silently reshape the shelf, so it
    is refused here rather than producing a file that parses into the wrong framework."""
    values = [str(code)]
    for column in SHELF_COLUMNS:
        value = entry.get(column, "")
        text = ("" if value is None else
                (f"{value!r}" if isinstance(value, float) and value != value else str(value)))
        if "\t" in text or "\n" in text or "\r" in text:
            raise SystemExit(f"framework code {code} field {column!r} contains a tab or a "
                             f"newline, which the bulk shelf cannot carry: {text[:80]!r}")
        values.append(text)
    return "\t".join(values)


def main() -> None:                                                     # noqa: C901
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", default=str(LANE / "workers/_raspa_library_extra.json"))
    parser.add_argument("--shelf", default=str(LANE / "workers/_raspa_library_bulk.tsv"))
    parser.add_argument("--bootstrap-ledger", action="store_true",
                        help="allocate codes with no existing ledger. Only correct the very "
                             "first time; on any later run it renumbers everything.")
    arguments = parser.parse_args()

    # An absent ledger is NOT an empty ledger. With no pins every framework is handed a
    # fresh code in current alphabetical order and the ledger is then overwritten with that
    # numbering -- so every retained record's framework_code would silently name a different
    # material. The collision guard below cannot catch this: with no pins there is nothing
    # to collide with. The only safe response to a missing ledger is to stop.
    if not PINS.exists() and not arguments.bootstrap_ledger:
        raise SystemExit(
            f"{PINS} is missing. Refusing to allocate codes: with no ledger this tool would "
            f"renumber every framework in current alphabetical order and then write that "
            f"numbering back, and every retained record pointing at a framework_code would "
            f"change meaning. Restore the ledger, or pass --bootstrap-ledger if you really "
            f"are creating one for the first time.")
    pins = load(PINS) or {"frameworks": {}, "adsorbates": {}}
    framework_pins: dict[str, int] = dict(pins.get("frameworks") or {})
    pinned_codes = set(framework_pins.values())
    next_code = max([BUILTIN_FRAMEWORKS - 1, *pinned_codes]) + 1

    # Fixed order, unchanged: IZA zeolites by framework type code, then the CoRE MOF set by
    # filename. It no longer decides the code -- the pins do -- but it decides which NEW
    # framework gets the next free one, so it still has to be deterministic.
    ordered: list[tuple[str, str, dict]] = []
    zeolites = load(LANE / "library/zeolites/manifest.json")
    if zeolites:
        for iza_code in sorted(zeolites["frameworks"]):
            ordered.append(("iza_zeolite", iza_code, zeolites["frameworks"][iza_code]))
    mofs = load(LANE / "library/core_mof/manifest.json")
    if mofs:
        for key in sorted(mofs["frameworks"]):
            ordered.append(("core_mof_2019", key, mofs["frameworks"][key]))

    rows: list[tuple[int, dict]] = []
    index: list[dict] = []
    seen_names: dict[str, str] = {}
    used: dict[int, str] = {}
    fresh = 0
    for source, key, record in ordered:
        entry = record["entry"]
        name = entry["name"]
        if name in seen_names:
            raise SystemExit(f"two shelf entries are both called {name!r} "
                             f"({seen_names[name]} and {key}); the code ledger is keyed by "
                             f"name, so a duplicate would make a code ambiguous")
        seen_names[name] = key
        code = framework_pins.get(name)
        if code is None:
            code = next_code
            next_code += 1
            framework_pins[name] = code
            fresh += 1
        if code in used:
            raise SystemExit(f"framework code {code} is claimed by both {used[code]!r} and "
                             f"{name!r}; {PINS.name} is corrupt and a retained record "
                             f"pointing at {code} would be ambiguous")
        if code < BUILTIN_FRAMEWORKS:
            raise SystemExit(f"framework code {code} for {name!r} collides with a built-in")
        used[code] = name
        rows.append((code, entry))
        trace = {"code": code, "source": source, "key": key, "name": name,
                 "runnable_within_declared_box": record["runnable_within_declared_box"]}
        if source == "iza_zeolite":
            trace.update({"max_ring": record["max_ring"],
                          "sphere_diffuse_A": record["sphere_diffuse_A"]})
        else:
            # PLD is the field a study filters on now that the shelf no longer filters on
            # it: methane needs 3.8 A, CO2 3.3 A, water 2.65 A.
            trace.update({"PLD": record.get("PLD"), "LCD": record.get("LCD"),
                          "surface_area_m2_g": record.get("surface_area_m2_g"),
                          "metals": record.get("metals"),
                          "has_oms": record.get("has_oms")})
        index.append(trace)

    # A pinned name that is no longer produced is kept in the ledger and NOT reissued: the
    # code stays retired so a record that names it is never silently rebound.
    retired = sorted(set(framework_pins) - seen_names.keys())

    adsorbates: dict[str, dict] = {}

    adsorbate_used: dict[int, str] = {}
    catalogue = load(LANE / "library/adsorbates/manifest.json")
    if catalogue:
        for raw_code, record in sorted(catalogue["adsorbates"].items(),
                                       key=lambda kv: int(kv[0])):
            if int(raw_code) < BUILTIN_ADSORBATES:
                raise SystemExit(f"adsorbate code {raw_code} collides with a built-in")
            pinned = (pins.get("adsorbates") or {}).get(record["name"])
            if pinned is not None and pinned != int(raw_code):
                raise SystemExit(
                    f"adsorbate {record['name']!r} is pinned at code {pinned} but the "
                    f"catalogue now gives it {raw_code}; a retained record pointing at "
                    f"{pinned} would change meaning")
            # The reverse map frameworks have had all along. Without it a RENAMED adsorbate
            # finds no pin under its new name, no refusal fires, and the code is rebound to
            # a different species.
            if raw_code in adsorbate_used and adsorbate_used[raw_code] != record["name"]:
                raise SystemExit(
                    f"adsorbate code {raw_code} is claimed by both "
                    f"{adsorbate_used[raw_code]!r} and {record['name']!r}; a retained record "
                    f"pointing at {raw_code} would be ambiguous")
            adsorbate_used[raw_code] = record["name"]
            adsorbates[raw_code] = {"name": record["name"],
                                    "definition": record["definition"],
                                    "note": record["note"]}

    # Anything already in the JSON side file that this script did not generate is a
    # hand-written entry and is carried through untouched.
    previous = load(Path(arguments.out)) or {}
    carried = {code: entry
               for code, entry in (previous.get("frameworks") or {}).items()
               if int(code) not in used}
    if carried:
        print(f"carrying {len(carried)} hand-written framework entries through the side "
              f"file: {sorted(carried)}")

    Path(arguments.out).write_text(
        json.dumps({"frameworks": carried, "adsorbates": adsorbates},
                   indent=1, sort_keys=True) + "\n", encoding="utf-8")
    Path(arguments.shelf).write_text(
        "".join(shelf_row(code, entry) + "\n" for code, entry in sorted(rows)),
        encoding="utf-8")

    PINS.write_text(json.dumps({
        "note": ((pins.get("note") if isinstance(pins.get("note"), str) else None)
                 or ("Append-only ledger of framework_code / adsorbate_code assignments "
                     "that have already been shipped. Codes recorded here are reused, new "
                     "ones are appended above the highest, and none is ever moved.")),
        "pinned_at": pins.get("pinned_at"),
        "frameworks": framework_pins,
        "adsorbates": {**(pins.get("adsorbates") or {}),
                       **{v["name"]: int(k) for k, v in adsorbates.items()}},
        "retired_frameworks": retired,
    }, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    (LANE / "library/code_index.json").write_text(
        json.dumps({
            "note": "framework_code -> what it is. The shelf and the side file are keyed by "
                    "code and nothing else; this is how a code is traced back to its source "
                    "database entry, and it is where a study reads PLD to apply its own "
                    "adsorbate's kinetic-diameter floor at SELECTION time -- the shelf no "
                    "longer applies one at shelving time.",
            "code_ledger": "library/code_pins.json",
            "framework_codes": index,
            "adsorbate_codes": [{"code": int(k), "name": v["name"]}
                                for k, v in sorted(adsorbates.items(),
                                                   key=lambda kv: int(kv[0]))],
        }, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    span = f"{min(used)}..{max(used)}" if used else "none"
    print(f"{len(rows)} frameworks (codes {span}, {fresh} newly allocated, "
          f"{len(rows) - fresh} reused from {PINS.name}), {len(adsorbates)} adsorbates")
    print(f"  shelf {arguments.shelf} "
          f"({Path(arguments.shelf).stat().st_size / 1e6:.2f} MB)")
    print(f"  side file {arguments.out} "
          f"({Path(arguments.out).stat().st_size / 1e6:.2f} MB)")
    if retired:
        print(f"  {len(retired)} retired codes held back from reissue")

    # Re-read the way the worker will: a bad entry has to fail here, not at dispatch.
    import importlib.util
    import time
    spec = importlib.util.spec_from_file_location(
        "_check_library", str(LANE / "workers/_raspa_library.py"))
    module = importlib.util.module_from_spec(spec)
    started = time.perf_counter()
    spec.loader.exec_module(module)
    elapsed = (time.perf_counter() - started) * 1000.0
    print(f"merged back: framework codes 0..{max(module.FRAMEWORKS)}, "
          f"adsorbate codes 0..{max(module.ADSORBATES)}, "
          f"{elapsed:.1f} ms to import")
    for name, table in (("framework", module.FRAMEWORKS), ("adsorbate", module.ADSORBATES)):
        gaps = sorted(set(range(max(table) + 1)) - set(table))
        if gaps:
            raise SystemExit(f"{name} codes are not contiguous; the declared hard domain "
                             f"is [0, max] so a gap is a code the contract admits and the "
                             f"worker cannot serve: {gaps[:20]}")


if __name__ == "__main__":
    main()
