"""The lane's polymer shelf: 250 polymers, looked up by code or by name.

WHAT THIS IS FOR
----------------
Every other class of material in this lane has a shelf -- 44,338 molecules, 8,953 2-D
sheets, 10,689 MOFs, 270 zeolites, 400 inorganic crystals -- and polymers had none. A
polymer could only enter a run as a hand-declared parameter of one specific system: the
Nafion water-uptake engine knows Nafion and nothing else knows anything. That is not a
screen, it is an example, the same complaint `_sheet_library` opens with.

This module is the shelf. It is a LOOKUP TABLE and nothing more: no engine reads it yet,
nothing is computed here, and no property in it has been checked against literature by this
lane. The numbers are what the source collected; treat them as a screening prior.

WHERE THE DATA CAME FROM
------------------------
`query_polymers/cache/` (`PHYSROUTE_POLYMER_RECORD_DIR`, see THIRD_PARTY.md), 296 per-polymer
JSON records written by that project's fetch agents in 2025-10/11 to the schema in its own
`POLYMER_DATA_REFERENCE.md` v1.1, with monomer descriptors per `KEY_DESCRIPTOR_25.md` v1.0.
`tools/build_polymer_shelf.py` flattened them into `_polymer_library_bulk.tsv`; the shelf's
own `#` header records the import date, the drop counts and how many rows carry each field.
Nothing here touches the network -- `materials_gate` promises this lane runs offline and a
`polymer_code` has to mean the same thing on two different days.

CODES ARE STABLE
----------------
`code` is pinned to the source record's `slug` (its cache file stem), allocated once in
sorted slug order. A rebuild reuses every existing code and allocates new ones above the
maximum, so a code always means the same polymer -- studies cite them by number.

READING IT
----------
    import _polymer_library as lib

    lib.POLYMERS[7]                  # the entry, a plain dict
    lib.entry(7)                     # the same, with "code" folded in, KeyError if absent
    lib.by_name("polystyrene")       # exact name / abbreviation / slug, case-insensitive
    lib.find("thiophene")            # ranked substring search -> [(code, name), ...]
    lib.available("Tg_C")            # codes carrying a glass transition
    lib.codes()                      # every code, sorted
    lib.summary()                    # what is on the shelf and how full each column is

Missing values are `None`, never zero and never a string. Numeric columns are floats (or
ints where the source is a count); everything else is a string.

`PHYSROUTE_POLYMER_SHELF=off` loads an empty table, the same escape hatch
`_sheet_library` gives its shelves, so a rebuild does not read back the file it is about to
overwrite.
"""

from __future__ import annotations

import os

_HERE = os.path.dirname(os.path.abspath(__file__))
BULK_SHELF = os.path.join(_HERE, "_polymer_library_bulk.tsv")

#: Columns the shelf declares, in order. The reader refuses a file with any other header.
SHELF_FIELDS = (
    "code", "name", "slug", "repeat_unit_smiles", "iupac_name", "cas_number",
    "abbreviations", "polymerization_method",
    "Tg_C", "Tm_C", "Td_C",
    "density_g_cm3", "molar_mass_repeat_g_mol", "refractive_index",
    "youngs_modulus_GPa", "tensile_strength_MPa",
    "dielectric_constant", "dielectric_loss",
    "delta_total_MPa", "delta_d_MPa", "delta_p_MPa", "delta_h_MPa",
    "Mn", "Mw", "PDI",
    "monomer_smiles", "monomer_MolecularWeight", "monomer_HeavyAtomCount",
    "monomer_TPSA", "monomer_XLogP", "monomer_Charge", "monomer_HBondDonorCount",
    "monomer_HBondAcceptorCount", "monomer_RotatableBondCount", "monomer_Complexity",
    "monomer_aromatic_rings", "monomer_Volume3D",
    "data_completeness", "last_updated", "n_sources",
)

#: Columns a range filter may be applied to -- everything stored as a number.
NUMERIC_FIELDS = (
    "Tg_C", "Tm_C", "Td_C", "density_g_cm3", "molar_mass_repeat_g_mol",
    "refractive_index", "youngs_modulus_GPa", "tensile_strength_MPa",
    "dielectric_constant", "dielectric_loss",
    "delta_total_MPa", "delta_d_MPa", "delta_p_MPa", "delta_h_MPa",
    "Mn", "Mw", "PDI",
    "monomer_MolecularWeight", "monomer_HeavyAtomCount", "monomer_TPSA",
    "monomer_XLogP", "monomer_Charge", "monomer_HBondDonorCount",
    "monomer_HBondAcceptorCount", "monomer_RotatableBondCount", "monomer_Complexity",
    "monomer_aromatic_rings", "monomer_Volume3D", "data_completeness", "n_sources",
)

#: Columns whose source values are whole numbers, kept as ints so JSON reads cleanly.
INTEGER_FIELDS = frozenset({
    "monomer_HeavyAtomCount", "monomer_Charge", "monomer_HBondDonorCount",
    "monomer_HBondAcceptorCount", "monomer_RotatableBondCount",
    "monomer_aromatic_rings", "n_sources",
})

#: code -> entry. Populated at import.
POLYMERS: dict[int, dict] = {}

#: Filled in by `_merge_shelf()`: how the shelf loaded and how full each column is.
SHELF: dict = {"polymers": 0, "source": None, "fill": {}}


def _shelves_disabled() -> bool:
    """`PHYSROUTE_POLYMER_SHELF=off` loads nothing, for rebuilds and for tests."""
    return os.environ.get("PHYSROUTE_POLYMER_SHELF", "").lower() in ("off", "0", "false")


def _number(text: str, field: str, path: str, number: int):
    """One numeric cell. Empty is unknown, which is None -- never zero."""
    if not text:
        return None
    try:
        value = float(text)
    except ValueError:
        raise RuntimeError(f"{path}:{number}: {field} is {text!r}, which is not a number. "
                           f"Rebuild with tools/build_polymer_shelf.py rather than "
                           f"editing this file by hand")
    if field in INTEGER_FIELDS and value == int(value):
        return int(value)
    return value


def _merge_shelf() -> dict:
    """Fold `_polymer_library_bulk.tsv` into POLYMERS.

    `#` lines are the provenance header and are skipped; the first non-comment line is the
    field row and must match `SHELF_FIELDS` exactly.
    """
    empty = {"polymers": 0, "source": None, "fill": {}}
    if _shelves_disabled() or not os.path.exists(BULK_SHELF):
        return empty
    width = len(SHELF_FIELDS)
    fill = {field: 0 for field in SHELF_FIELDS if field != "code"}
    added = 0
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
                        f"{list(SHELF_FIELDS)}. Rebuild it with "
                        f"tools/build_polymer_shelf.py rather than editing it by hand")
                continue
            if len(values) != width:
                raise RuntimeError(f"{BULK_SHELF}:{number}: expected {width} "
                                   f"tab-separated fields, found {len(values)}")
            try:
                code = int(values[0])
            except ValueError:
                raise RuntimeError(f"{BULK_SHELF}:{number}: polymer code {values[0]!r} "
                                   f"is not an integer")
            if code in POLYMERS:
                raise RuntimeError(
                    f"{BULK_SHELF}:{number}: polymer code {code} is already defined as "
                    f"{POLYMERS[code]['name']!r}. Codes are pinned into retained study "
                    f"records and may not be reused")
            entry = {}
            for field, text in zip(SHELF_FIELDS[1:], values[1:]):
                if text:
                    fill[field] += 1
                entry[field] = (_number(text, field, BULK_SHELF, number)
                                if field in NUMERIC_FIELDS else (text or None))
            if not entry["name"]:
                raise RuntimeError(f"{BULK_SHELF}:{number}: polymer {code} has no name")
            entry["source"] = "bulk_shelf"
            entry["shelf_source"] = "query_polymers"
            POLYMERS[code] = entry
            added += 1
    return {"polymers": added, "source": BULK_SHELF, "fill": fill}


SHELF = _merge_shelf()


# --------------------------------------------------------------------------- lookups

def codes() -> list[int]:
    """Every polymer code on the shelf, ascending."""
    return sorted(POLYMERS)


def entry(code: int) -> dict:
    """One polymer by code, with `code` folded in. KeyError if it is not on the shelf."""
    record = POLYMERS[int(code)]
    return {"code": int(code), **record}


def get(code: int, default=None):
    """`entry()` that returns `default` instead of raising."""
    try:
        return entry(code)
    except (KeyError, TypeError, ValueError):
        return default


def _keys_of(record: dict) -> list[str]:
    """The strings a person might type meaning this polymer, case-folded."""
    keys = [record["name"], record.get("slug") or "", record.get("iupac_name") or ""]
    for part in (record.get("abbreviations") or "").split(";"):
        keys.append(part)
    return [key.strip().casefold() for key in keys if key and key.strip()]


_BY_NAME: dict[str, int] = {}
for _code in sorted(POLYMERS):
    for _key in _keys_of(POLYMERS[_code]):
        _BY_NAME.setdefault(_key, _code)          # first code wins, so lookups are stable
        _BY_NAME.setdefault(_key.replace("_", " "), _code)


def by_name(text: str, default=None):
    """Exact lookup by name, IUPAC name, abbreviation or slug, case-insensitive.

    Returns the entry, or `default` (None) when nothing matches exactly -- for a fuzzy
    answer use `find()`.
    """
    if not text:
        return default
    needle = " ".join(str(text).split()).casefold()
    code = _BY_NAME.get(needle)
    if code is None:
        code = _BY_NAME.get(needle.replace("_", " "))
    if code is None:
        code = _BY_NAME.get(needle.replace(" ", "_"))
    return default if code is None else entry(code)


def find(text: str, limit: int = 20) -> list[tuple[int, str]]:
    """Polymer codes matching `text` by name, abbreviation, slug, CAS or SMILES.

    Ranked so that an exact name beats the word standing alone in a name, which beats a
    prefix, which beats a substring, which beats a hit in the SMILES -- the same ordering
    `tools/molecular_library_search.py` uses, and for the same reason: `thiophene` should
    answer with polythiophene before it answers with a decorated copolymer of it.
    """
    needle = " ".join(str(text).split()).casefold()
    if not needle:
        return []
    hits = []
    for code in sorted(POLYMERS):
        record = POLYMERS[code]
        name = record["name"].casefold()
        keys = _keys_of(record)
        if needle in keys:
            score = 100
        elif needle in name.replace("(", " ").replace(")", " ").split():
            score = 60
        elif name.startswith(needle):
            score = 45
        elif needle in name:
            score = 25
        elif any(needle in (str(record.get(field) or "")).casefold()
                 for field in ("slug", "iupac_name", "abbreviations", "cas_number")):
            score = 15
        elif needle in (str(record.get("repeat_unit_smiles") or "")).casefold():
            score = 5
        else:
            continue
        hits.append((-score, len(record["name"]), code, record["name"]))
    hits.sort()
    return [(code, name) for _, _, code, name in hits[:limit]]


def available(field: str) -> list[int]:
    """Codes carrying a value for `field`. Raises on a field the shelf does not have."""
    if field not in SHELF_FIELDS:
        raise KeyError(f"{field!r} is not a polymer shelf field; have "
                       f"{list(SHELF_FIELDS)}")
    if field == "code":
        return codes()
    return [code for code in sorted(POLYMERS) if POLYMERS[code].get(field) is not None]


def fill_counts() -> dict[str, int]:
    """How many rows carry each field, as counted at import."""
    return dict(SHELF["fill"])


def summary() -> str:
    lines = [f"{len(POLYMERS)} polymers"]
    if SHELF["source"]:
        lines.append(f"  shelf {SHELF['polymers']} rows from "
                     f"{os.path.basename(SHELF['source'])} (source: query_polymers)")
        for field in SHELF_FIELDS:
            if field == "code":
                continue
            count = SHELF["fill"].get(field, 0)
            lines.append(f"    {field:28s} {count:4d}")
    else:
        lines.append("  shelf not loaded (PHYSROUTE_POLYMER_SHELF=off, or file absent)")
    return "\n".join(lines)


if __name__ == "__main__":
    print(summary())
