#!/usr/bin/env python3
"""Reader for the inorganic device shelf: `_inorganic_device_library_bulk.tsv`.

305 BULK CRYSTALS carrying device-relevant electronic and mechanical descriptors, some of
which are exfoliable parents. Every entry has `nperiodic_dimensions == 3`; not one is 2.
79 of them carry an exfoliation energy, which marks a layered bulk parent a monolayer could
be peeled from -- it does not make the entry a monolayer. The lane's 2-D shelf is
`_sheet_library_bulk.tsv` (8,953 entries from 2DMatPedia, C2DB and MC2D); this shelf is a
different thing and does not expand it.

The descriptors are the inputs a caller needs to pick an inorganic channel or gate material
by hand for `sheet_gate_capacitance` (`me_avg`, `mh_avg`, `dielectric_total`), `devsim_fet`
and `chemfet_transduction` (`band_gap`), and `skfem_elasticity` (`k_vrh`, `g_vrh`,
`poisson_ratio`). Nothing is wired: this module registers no engine and no study reads it.

    import _inorganic_device_library as lib

    lib.by_code(1)                 -> dict, or None
    lib.by_formula("GaN")          -> list of entries whose formula matches
    lib.available()                -> [(code, name), ...] every entry, code order
    lib.find("oxide", limit=10)    -> [(code, name), ...] substring over name and formula
    lib.coverage()                 -> {field: rows with a value}
    lib.entries_with("me_avg")     -> entries whose `me_avg` is not None
    print(lib.summary())

Coverage is uneven -- `dielectric_total` is on 161 of 305 rows, `exfoliation_energy_mev_a2`
on 79 -- so an absent value is None, never a zero or a guess, and a caller filtering on a
sparse field must decide for itself what a missing value means. The shelf header states
the per-field counts. Stdlib only; the whole file is ~250 kB and parses in milliseconds.

Codes are stable integers assigned once per `source_id` and preserved across rebuilds by
`tools/build_inorganic_device_shelf.py`, so a study may cite one by number.
"""

from __future__ import annotations

import os

_HERE = os.path.dirname(os.path.abspath(__file__))

BULK_SHELF = os.path.join(_HERE, "_inorganic_device_library_bulk.tsv")

# Columns parsed as numbers; everything else stays a string. A cell that is empty, or that
# refuses to parse, becomes None rather than 0.0 -- see the docstring.
FLOAT_FIELDS = (
    "formation_energy_per_atom", "energy_above_hull", "band_gap", "band_gap_direct",
    "dos_ef", "me_avg", "mh_avg", "k_vrh", "g_vrh", "poisson_ratio", "e_modulus_est",
    "epsilon_x", "epsilon_y", "epsilon_z", "eps_mean", "eps_aniso",
    "dielectric_electronic", "dielectric_ionic", "dielectric_total", "density",
    "magnetization", "exfoliation_energy_mev_a2",
    "magpie_mean_Number", "magpie_mean_MendeleevNumber", "magpie_mean_AtomicWeight",
    "magpie_mean_Electronegativity", "magpie_mean_NValence", "magpie_mean_CovalentRadius",
)
INT_FIELDS = ("code", "nelements", "nperiodic_dimensions")
LIST_FIELDS = ("elements",)

# What a filter is likely to be asked for, and what a caller should sanity-check coverage on.
DESCRIPTOR_FIELDS = (
    "band_gap", "band_gap_direct", "energy_above_hull", "formation_energy_per_atom",
    "me_avg", "mh_avg", "dielectric_total", "eps_mean", "dielectric_electronic",
    "dielectric_ionic", "k_vrh", "g_vrh", "poisson_ratio", "e_modulus_est", "density",
    "magnetization", "dos_ef", "exfoliation_energy_mev_a2", "nperiodic_dimensions",
)


def _number(text: str, cast):
    if text == "":
        return None
    try:
        return cast(text)
    except ValueError:
        try:
            return cast(float(text))
        except ValueError:
            return None


def _parse(path: str):
    """-> (entries by code, field order, the `#` header block as one string)."""
    entries: dict[int, dict] = {}
    notes: list[str] = []
    fields: tuple = ()
    if not os.path.exists(path):
        return entries, fields, ""
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.rstrip("\n")
            if line.startswith("#"):
                notes.append(line[1:].strip())
                continue
            if not line.strip():
                continue
            parts = line.split("\t")
            if not fields:
                fields = tuple(parts)
                continue
            row = dict(zip(fields, parts))
            entry = {}
            for field in fields:
                value = row.get(field, "")
                if field in INT_FIELDS:
                    entry[field] = _number(value, int)
                elif field in FLOAT_FIELDS:
                    entry[field] = _number(value, float)
                elif field in LIST_FIELDS:
                    entry[field] = [item for item in value.split(",") if item]
                else:
                    entry[field] = value
            code = entry.get("code")
            if code is None or code in entries:
                # A shelf that repeats a code is a shelf whose codes are not citable, so the
                # first one wins and the second is ignored rather than silently overwriting.
                continue
            entries[code] = entry
    return entries, fields, "\n".join(notes)


ENTRIES, FIELDS, SHELF_NOTES = _parse(BULK_SHELF)


def _key(text: str) -> str:
    return "".join(ch for ch in str(text).lower() if ch.isalnum())


_BY_FORMULA: dict[str, list[int]] = {}
for _code, _entry in ENTRIES.items():
    for _name in (_entry.get("formula"), _entry.get("reduced_formula"),
                  _entry.get("source_id")):
        if _name:
            _BY_FORMULA.setdefault(_key(_name), []).append(_code)


def by_code(code) -> dict | None:
    """One entry, or None. Returns a copy: callers mutate their own dict, not the shelf."""
    try:
        entry = ENTRIES.get(int(code))
    except (TypeError, ValueError):
        return None
    return dict(entry) if entry else None


def by_formula(text: str) -> list[dict]:
    """Every entry whose formula, reduced formula or source id matches, case/spacing free."""
    codes = _BY_FORMULA.get(_key(text), [])
    return [dict(ENTRIES[code]) for code in sorted(set(codes))]


def available() -> list[tuple[int, str]]:
    """(code, name) for every entry, in code order."""
    return [(code, ENTRIES[code].get("name", "")) for code in sorted(ENTRIES)]


def find(text: str, limit: int = 20) -> list[tuple[int, str]]:
    """Substring search over name, formula, reduced formula, elements and crystal system."""
    needle = str(text).lower()
    hits = []
    for code in sorted(ENTRIES):
        entry = ENTRIES[code]
        haystack = " ".join([
            str(entry.get("name", "")), str(entry.get("formula", "")),
            str(entry.get("reduced_formula", "")), str(entry.get("crystal_system", "")),
            ",".join(entry.get("elements", []) or []),
        ]).lower()
        if needle in haystack:
            hits.append((code, entry.get("name", "")))
        if limit and len(hits) >= limit:
            break
    return hits


def entries_with(field: str) -> list[dict]:
    """Every entry carrying a value for `field` -- the honest way to use a sparse column."""
    return [dict(ENTRIES[code]) for code in sorted(ENTRIES)
            if ENTRIES[code].get(field) not in (None, "", [])]


def coverage(fields=None) -> dict[str, int]:
    """{field: how many entries carry a value}. Defaults to the descriptor columns."""
    chosen = tuple(fields) if fields else DESCRIPTOR_FIELDS
    return {field: sum(1 for entry in ENTRIES.values()
                       if entry.get(field) not in (None, "", []))
            for field in chosen}


def exfoliable_parents() -> list[dict]:
    """The layered bulk parents: entries with an exfoliation energy. Still bulk crystals."""
    return entries_with("exfoliation_energy_mev_a2")


def summary() -> str:
    counts = coverage()
    lines = ["inorganic device shelf: %d bulk crystals (nperiodic_dimensions == 3, none 2-D)"
             % len(ENTRIES)]
    if ENTRIES:
        lines.append("  codes %d-%d, from %s"
                     % (min(ENTRIES), max(ENTRIES),
                        ENTRIES[min(ENTRIES)].get("source", "?")))
    lines.append("  %d of %d are exfoliable parents (carry an exfoliation energy)"
                 % (counts.get("exfoliation_energy_mev_a2", 0), len(ENTRIES)))
    lines.append("  coverage:")
    width = max((len(f) for f in counts), default=1)
    for field in sorted(counts):
        lines.append("    %-*s %3d/%d" % (width, field, counts[field], len(ENTRIES)))
    return "\n".join(lines)


if __name__ == "__main__":
    print(summary())
