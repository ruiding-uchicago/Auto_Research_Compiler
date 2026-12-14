"""The lane's conjugated-monomer shelf: a published 31-monomer reference table, by code.

WHAT THIS IS FOR
----------------
`conjugated_monomer_excitation` needs two things a numeric parameter channel cannot
carry: a SMILES string, and the Gaussian-16 number that SMILES is to be confronted with.
Both live here, so a run is addressed by an integer and the reference travels with the
candidate rather than being re-typed into the worker.

WHERE THE DATA CAME FROM
------------------------
A published monomer descriptor table, supplied by the user (see THIRD_PARTY.md): 31
monomers, 46 columns, computed by the Auto-QChem workflow in **Gaussian 16** at
B3LYP/6-31G(d,p) geometry and TD-DFT B3LYP/6-31+G(d,p) for ten states. The bulk shelf is
a tab-separated file with the columns of `SHELF_FIELDS` below; its own `#` header records
the retrieval date and the sha256 of the file it was built from.

Every `ref_*` column is a reference value. Nothing in this shelf was computed by this lane, and the
shelf is never the answer -- it is the thing the answer is measured against. That is why
`ref_brightest_nm` is not offered as a fallback when a run fails: an engine that can
return the reference when it cannot compute is not confronting anything.

CODES ARE STABLE
----------------
`code` is the CSV's row index, allocated once. Codes 0-30 are the released 31. A monomer
with no Gaussian-16 reference -- anything outside the reference table -- goes in
`_monomer_library_extra.json` with a code above the shelf maximum and empty `ref_*`
fields; the engine then reports a number with no confrontation, which is the correct state
for a monomer outside the reference table and is graded as such.

READING IT
----------
    import _monomer_library as lib

    lib.MONOMERS[8]              # the entry, a plain dict
    lib.entry(8)                 # the same, with "code" folded in, KeyError if absent
    lib.codes()                  # every code, sorted
    lib.with_reference()         # codes carrying a Gaussian-16 brightest transition
    lib.find("nsn")              # substring search over SMILES -> [(code, smiles), ...]
    lib.summary()                # what is on the shelf and how full each column is

Missing values are `None`, never zero and never a string.

`PHYSROUTE_MONOMER_SHELF=off` loads an empty table, the same escape hatch the other
shelves give, so a rebuild does not read back the file it is about to overwrite.
"""

from __future__ import annotations

import json
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
BULK_SHELF = os.path.join(_HERE, "_monomer_library_bulk.tsv")
EXTRA_SHELF = os.path.join(_HERE, "_monomer_library_extra.json")

#: Columns the shelf declares, in order. The reader refuses a file with any other header.
SHELF_FIELDS = (
    "code", "smiles", "stoichiometry", "atom_count", "heavy_atom_count", "elements",
    "formal_charge", "multiplicity",
    "ref_brightest_nm", "ref_brightest_osc", "ref_brightest_state",
    "ref_homo_eV", "ref_lumo_eV", "ref_gap_eV", "ref_molar_volume_cm3_per_mol",
    "ref_transitions_nm", "ref_osc_strengths",
)

#: Columns stored as numbers.
NUMERIC_FIELDS = (
    "atom_count", "heavy_atom_count", "formal_charge", "multiplicity",
    "ref_brightest_nm", "ref_brightest_osc", "ref_brightest_state",
    "ref_homo_eV", "ref_lumo_eV", "ref_gap_eV", "ref_molar_volume_cm3_per_mol",
)

#: Columns whose values are whole numbers, kept as ints so JSON reads cleanly.
INTEGER_FIELDS = frozenset({
    "atom_count", "heavy_atom_count", "formal_charge", "multiplicity",
    "ref_brightest_state",
})

#: Columns holding a ';'-separated list of numbers, expanded into a list of floats.
LIST_FIELDS = ("ref_transitions_nm", "ref_osc_strengths")

#: code -> entry. Populated at import.
MONOMERS: dict[int, dict] = {}

#: Filled in by `_merge_shelf()`: how the shelf loaded and how full each column is.
SHELF: dict = {"monomers": 0, "source": None, "fill": {}}


def _shelves_disabled() -> bool:
    """`PHYSROUTE_MONOMER_SHELF=off` loads nothing, for rebuilds and for tests."""
    return os.environ.get("PHYSROUTE_MONOMER_SHELF", "").lower() in ("off", "0", "false")


def _number(text: str, field: str, path: str, number: int):
    """One numeric cell. Empty is unknown, which is None -- never zero."""
    if text in ("", None):
        return None
    try:
        value = float(text)
    except (TypeError, ValueError):
        raise RuntimeError(f"{path}:{number}: {field} is {text!r}, which is not a number")
    if field in INTEGER_FIELDS and value == int(value):
        return int(value)
    return value


def _list(text: str):
    """One ';'-separated numeric cell. Empty is unknown, which is None -- never []."""
    if text in ("", None):
        return None
    if isinstance(text, (list, tuple)):
        return [float(v) for v in text]
    return [float(part) for part in text.split(";") if part != ""]


def _merge_shelf() -> dict:
    """Fold `_monomer_library_bulk.tsv`, then `_monomer_library_extra.json`, into MONOMERS.

    `#` lines are the provenance header and are skipped; the first non-comment line is the
    field row and must match `SHELF_FIELDS` exactly. The extra file is a list of objects
    with the same field names; every field but `code` and `smiles` may be omitted, and an
    omitted `ref_*` means no reference exists for that monomer, not that it is zero.
    """
    empty = {"monomers": 0, "source": None, "fill": {}}
    if _shelves_disabled():
        return empty
    fill = {field: 0 for field in SHELF_FIELDS if field != "code"}
    added, sources = 0, []

    if os.path.exists(BULK_SHELF):
        width = len(SHELF_FIELDS)
        with open(BULK_SHELF, "r", encoding="utf-8") as handle:
            header = None
            for number, line in enumerate(handle, 1):
                if line.startswith("#") or not line.strip():
                    continue
                values = line.rstrip("\n").split("\t")
                if header is None:
                    header = tuple(values)
                    if header != SHELF_FIELDS:
                        raise RuntimeError(
                            f"{BULK_SHELF}: header is {list(header)}, expected "
                            f"{list(SHELF_FIELDS)}")
                    continue
                if len(values) != width:
                    raise RuntimeError(f"{BULK_SHELF}:{number}: expected {width} "
                                       f"tab-separated fields, found {len(values)}")
                try:
                    code = int(values[0])
                except ValueError:
                    raise RuntimeError(f"{BULK_SHELF}:{number}: monomer code "
                                       f"{values[0]!r} is not an integer")
                if code in MONOMERS:
                    raise RuntimeError(
                        f"{BULK_SHELF}:{number}: monomer code {code} is already defined "
                        f"as {MONOMERS[code]['smiles']!r}. Codes are pinned into retained "
                        f"study records and may not be reused")
                MONOMERS[code] = _entry_from(dict(zip(SHELF_FIELDS[1:], values[1:])),
                                             fill, BULK_SHELF, number, "bulk_shelf")
                added += 1
        sources.append(BULK_SHELF)

    if os.path.exists(EXTRA_SHELF):
        with open(EXTRA_SHELF, "r", encoding="utf-8") as handle:
            extra = json.load(handle)
        for number, item in enumerate(extra, 1):
            code = int(item["code"])
            if code in MONOMERS:
                raise RuntimeError(f"{EXTRA_SHELF}: monomer code {code} is already "
                                   f"defined as {MONOMERS[code]['smiles']!r}")
            record = {field: item.get(field, "") for field in SHELF_FIELDS[1:]}
            MONOMERS[code] = _entry_from(record, fill, EXTRA_SHELF, number, "extra_shelf")
            added += 1
        sources.append(EXTRA_SHELF)

    return {"monomers": added, "source": " + ".join(sources) or None, "fill": fill}


def _entry_from(record: dict, fill: dict, path: str, number: int, source: str) -> dict:
    entry = {}
    for field, text in record.items():
        if text not in ("", None):
            fill[field] += 1
        if field in NUMERIC_FIELDS:
            entry[field] = _number(text, field, path, number)
        elif field in LIST_FIELDS:
            entry[field] = _list(text)
        else:
            entry[field] = (text or None)
    if not entry["smiles"]:
        raise RuntimeError(f"{path}:{number}: monomer has no SMILES")
    if entry["elements"]:
        entry["elements"] = [part for part in str(entry["elements"]).split(",") if part]
    entry["source"] = source
    entry["has_gaussian16_reference"] = entry["ref_brightest_nm"] is not None
    return entry


SHELF = _merge_shelf()


# --------------------------------------------------------------------------- lookups

def codes() -> list[int]:
    """Every monomer code on the shelf, ascending."""
    return sorted(MONOMERS)


def entry(code: int) -> dict:
    """One monomer by code, with `code` folded in. KeyError if it is not on the shelf."""
    record = MONOMERS[int(code)]
    return {"code": int(code), **record}


def get(code: int, default=None):
    """`entry()` that returns `default` instead of raising."""
    try:
        return entry(code)
    except (KeyError, TypeError, ValueError):
        return default


def with_reference() -> list[int]:
    """Codes carrying a Gaussian-16 brightest transition -- the validation set."""
    return [code for code in codes() if MONOMERS[code]["has_gaussian16_reference"]]


def find(fragment: str) -> list[tuple[int, str]]:
    """Substring search over SMILES, case-sensitive because SMILES case is meaningful."""
    return [(code, MONOMERS[code]["smiles"]) for code in codes()
            if fragment in MONOMERS[code]["smiles"]]


def elements_present(code: int) -> list[str]:
    """The elements of one monomer, hydrogen included."""
    return list(entry(code)["elements"] or [])


def summary() -> dict:
    """What is on the shelf and how full each column is."""
    return {
        "monomers": len(MONOMERS),
        "codes": (min(MONOMERS), max(MONOMERS)) if MONOMERS else None,
        "with_gaussian16_reference": len(with_reference()),
        "source": SHELF["source"],
        "fill": dict(SHELF["fill"]),
    }


if __name__ == "__main__":
    print(json.dumps(summary(), indent=2))
