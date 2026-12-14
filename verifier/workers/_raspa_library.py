"""Framework and adsorbate tables shared by the RASPA3 adsorption worker.

THE LIBRARY IS DATA, NOT CODE
-----------------------------
The two frameworks and two adsorbates below are the built-in set: they are what the
accepted fixtures and study 1 were built on and their loadings are hash-pinned into
retained records, so nothing here may be reordered or edited. New entries go in the
side-file `workers/_raspa_library_extra.json` instead, which is merged on import:

    {"frameworks": {"2": {"name": "UiO-66", "cif": "UiO-66.cif",
                          "fixture": "fixtures/UiO-66",
                          "shortest_cell_A": 20.7, "unit_cell_g_per_mol": 9204.6,
                          "formula": "Zr24O120C192H96"}},
     "adsorbates":  {"2": {"name": "N2", "definition": "N2.json"}}}

A framework entry needs a fixture directory holding the CIF, a `force_field.json` and a
molecule definition for every adsorbate it will be run with -- a CIF alone is not runnable.
`tools/raspa_framework_entry.py` generates both the entry and the force field from a CIF.
A relative `fixture` is resolved against the lane root; an absolute one is taken as given.

Codes must not collide with the built-ins, and a colliding code is refused loudly rather
than silently shadowing a pinned entry. A malformed side-file raises here, at import,
rather than halfway through a forty-minute Monte Carlo batch. This is what lets a screening
campaign carry a hundred frameworks without a code change: generate the entry, drop the
fixture next to it, run the batch -- `src/engines.py` derives the declared code bounds from
these tables, so widening the data widens the contract with it.

THE BULK SHELF
--------------
The side file is for entries a person writes by hand and annotates -- the nineteen
adsorbates are exactly that. Eleven thousand machine-generated frameworks are not, so they
live in `_raspa_library_bulk.tsv`, a tab-separated shelf with one framework per line:

    code  name  cif  fixture  shortest_cell_A  unit_cell_g_per_mol  formula
          charge_method  note

It is merged after the side file with the same collision rule, extended to the side file
itself: a shelf code already taken, by a built-in or by the side file, is refused loudly
rather than shadowing an annotated entry with an imported one. TSV rather than JSON because
this module is parsed on every import by every worker and by the engine registry: at 10,959
frameworks the same data costs 24 ms as a TSV and 44 ms as a JSON object, and a framework
entry is eight flat scalars that JSON's nesting buys nothing for. Same finding, same fix,
and the same file shape as `_complex_library_bulk.tsv`.

WHAT IS ON THE SHELF
--------------------
Every IZA zeolite framework type and every CoRE MOF 2019 ASR structure that admits any
molecule at all -- pore-limiting diameter at or above helium's 2.6 A -- rather than a
sample of them. The PLD floor used to be methane's 3.8 A, which is a fact about methane;
it kept 4,047 frameworks a water or CO2 screen wants off a shelf that has no artifact
intake to get them back from. Each entry's `note` carries its PLD, LCD, surface area,
metals and open-metal-site flag, and `library/code_index.json` carries them as fields, so
a study applies its own adsorbate's floor at selection time.

Framework Lennard-Jones parameters for the CoRE MOF half are generic UFF by element with
zero charges, which is a screening model and not a prediction: measured against IRMOF-1's
own force field it is a factor of 9.5 in loading. The all-silica zeolite half is the half
where it is not an approximation.

Top-level imports are stdlib only, deliberately: `src/engines.py` executes this file under
the lane interpreter to read those bounds, and that interpreter has neither RASPA nor a
crystallography library.
"""

from __future__ import annotations

import json
import os


LANE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ------------------------------------------------------------------------ frameworks
#
# This engine used to be one framework and one adsorbate, both spelled out in six places.
# That single limitation capped every adsorption study in the lane -- it is why a CO2 heat
# of adsorption was not derivable, why a MOF could not be screened, and why a guard-bed
# case could only ever be methane.
#
# The table is lifted from `studies/co2_ch4_separation/raspa_runner.py`, which study 1 ran
# roughly forty GCMC jobs through, so `shortest_cell_A` and the unit-cell molar mass are
# values that have already been used against real RASPA output rather than fresh
# arithmetic. They are tabulated rather than computed from the CIF because this engine's
# interpreter has no crystallography library; the CIF's own content hash is published on
# every record so a drift between the file and this table is detectable.
#
# `shortest_cell_A` is the smallest perpendicular width of the conventional cell, which is
# what the minimum-image gate needs -- not a lattice parameter, and not the same thing for
# a non-orthogonal cell.
FRAMEWORKS = {
    0: {
        "name": "MFI_SI",
        "cif": "MFI_SI.cif",
        "fixture": os.path.join(LANE, "studies", "co2_ch4_separation", "fixtures", "MFI"),
        "shortest_cell_A": 13.383,
        # Si96O192: 96*28.0855 + 192*15.9994
        "unit_cell_g_per_mol": 96 * 28.0855 + 192 * 15.9994,
        "formula": "Si96O192",
        "charge_method": "None",
        "note": "all-silica MFI (silicalite-1), the accepted fixture this engine was "
                "validated on; uncharged framework so ChargeMethod=None is exact",
    },
    1: {
        "name": "IRMOF-1",
        "cif": "IRMOF-1.cif",
        "fixture": os.path.join(LANE, "studies", "co2_ch4_separation", "fixtures",
                                "IRMOF-1"),
        "shortest_cell_A": 25.832,
        # Zn32O104C192H96
        "unit_cell_g_per_mol": (32 * 65.38 + 104 * 15.9994 + 192 * 12.0107
                                + 96 * 1.00794),
        "formula": "Zn32O104C192H96",
        "charge_method": "None",
        "note": "MOF-5 (Eddaoudi, Science 2002), the framework study 1 already ran about "
                "forty GCMC jobs on. Its own CIF carries no partial charges, so "
                "ChargeMethod=None is the same approximation study 1 made",
    },
}

ADSORBATES = {
    0: {"name": "methane", "definition": "methane.json",
        "note": "united-atom methane, the molecule this engine was validated on"},
    1: {"name": "CO2", "definition": "CO2.json",
        "note": "three-site CO2. Its quadrupole is carried by the site charges in the "
                "definition file, but ChargeMethod=None means the framework-guest "
                "electrostatics are NOT summed -- read this as a dispersion-dominated "
                "loading, which is why it is gated separately below"},
}

BUILTIN_FRAMEWORK_CODES = frozenset(FRAMEWORKS)
BUILTIN_ADSORBATE_CODES = frozenset(ADSORBATES)
_HERE = os.path.dirname(os.path.abspath(__file__))
EXTRA_LIBRARY = os.path.join(_HERE, "_raspa_library_extra.json")
BULK_SHELF = os.path.join(_HERE, "_raspa_library_bulk.tsv")

# code, name, cif, fixture, shortest_cell_A, unit_cell_g_per_mol, formula, charge_method,
# note -- the framework entry flattened, in that order.
SHELF_FIELDS = 9

# Fields a side-file entry must carry, because the worker reads every one of them: the
# fixture and file names to stage the run, the shortest perpendicular width for the
# minimum-image gate, and the unit-cell mass without which the per-unit-cell loading
# cannot be converted to mol/kg by anyone downstream.
FRAMEWORK_REQUIRED = ("name", "cif", "fixture", "shortest_cell_A", "unit_cell_g_per_mol",
                      "formula")
ADSORBATE_REQUIRED = ("name", "definition")


def _positive_float(value, where):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RuntimeError(f"{where} must be a number")
    number = float(value)
    if not (number > 0.0) or number != number:
        raise RuntimeError(f"{where} must be a positive finite number, got {value!r}")
    return number


def _merge_side_file() -> dict:
    """Fold `_raspa_library_extra.json` into the built-in tables.

    Absent file, absent extension -- that is the normal case and the accepted fixtures
    depend on it. A malformed one raises here, at import, rather than producing a run whose
    framework is not what the caller wrote.
    """
    if not os.path.exists(EXTRA_LIBRARY):
        return {"frameworks": 0, "adsorbates": 0, "source": None}
    with open(EXTRA_LIBRARY, "r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        raise RuntimeError(f"{EXTRA_LIBRARY} must contain a JSON object")
    counts = {}
    for key, table, builtin, required in (
            ("frameworks", FRAMEWORKS, BUILTIN_FRAMEWORK_CODES, FRAMEWORK_REQUIRED),
            ("adsorbates", ADSORBATES, BUILTIN_ADSORBATE_CODES, ADSORBATE_REQUIRED)):
        entries = payload.get(key) or {}
        if not isinstance(entries, dict):
            raise RuntimeError(f"{EXTRA_LIBRARY}: {key!r} must be an object keyed by code")
        for raw_code, entry in entries.items():
            try:
                code = int(raw_code)
            except (TypeError, ValueError):
                raise RuntimeError(
                    f"{EXTRA_LIBRARY}: {key} key {raw_code!r} is not an integer code")
            # Shadowing a built-in would silently change a loading that retained records
            # have hash-pinned, so it is refused rather than merged.
            if code in builtin:
                raise RuntimeError(
                    f"{EXTRA_LIBRARY}: {key} code {code} collides with a built-in entry "
                    f"({table[code]['name']!r}). Built-in codes are pinned into retained "
                    f"study records and cannot be redefined; use a code above "
                    f"{max(builtin)}")
            if not isinstance(entry, dict):
                raise RuntimeError(f"{EXTRA_LIBRARY}: {key} entry {code} must be an object")
            missing = [field for field in required if field not in entry]
            if missing:
                raise RuntimeError(
                    f"{EXTRA_LIBRARY}: {key} entry {code} is missing {missing}")
            name = str(entry["name"]).strip()
            if not name:
                raise RuntimeError(f"{EXTRA_LIBRARY}: {key} entry {code} has an empty name")
            note = str(entry.get("note")
                       or f"added through {os.path.basename(EXTRA_LIBRARY)}")
            if key == "frameworks":
                fixture = str(entry["fixture"])
                merged = {
                    "name": name,
                    "cif": str(entry["cif"]),
                    # A relative fixture is resolved against the lane, so an entry written
                    # on one checkout is portable to another; an absolute one is taken as
                    # given.
                    "fixture": (fixture if os.path.isabs(fixture)
                                else os.path.join(LANE, fixture)),
                    "shortest_cell_A": _positive_float(
                        entry["shortest_cell_A"],
                        f"{EXTRA_LIBRARY}: frameworks entry {code} shortest_cell_A"),
                    "unit_cell_g_per_mol": _positive_float(
                        entry["unit_cell_g_per_mol"],
                        f"{EXTRA_LIBRARY}: frameworks entry {code} unit_cell_g_per_mol"),
                    "formula": str(entry["formula"]),
                    "charge_method": str(entry.get("charge_method", "None")),
                    "note": note,
                    "source": "side_file",
                }
            else:
                merged = {"name": name, "definition": str(entry["definition"]),
                          "note": note, "source": "side_file"}
            table[code] = merged
        counts[key] = len(entries)
    return {"frameworks": counts.get("frameworks", 0),
            "adsorbates": counts.get("adsorbates", 0),
            "source": EXTRA_LIBRARY}


LIBRARY_EXTENSION = _merge_side_file()


def _merge_bulk_shelf() -> dict:
    """Fold `_raspa_library_bulk.tsv` into FRAMEWORKS, after the side file.

    Absent file, absent shelf -- that is the normal case for a checkout that has not built
    the library, and the accepted fixtures depend on it. Same collision rule as the side
    file, extended to the side file itself: a shelf code that is already taken is refused
    rather than shadowing a hand-written entry with an imported one.
    """
    if not os.path.exists(BULK_SHELF):
        return {"frameworks": 0, "source": None}
    added = 0
    with open(BULK_SHELF, "r", encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            if not line.strip() or line.startswith("#"):
                continue
            fields = line.rstrip("\n").split("\t")
            if len(fields) != SHELF_FIELDS:
                raise RuntimeError(
                    f"{BULK_SHELF}:{number}: expected {SHELF_FIELDS} tab-separated fields "
                    f"(code, name, cif, fixture, shortest_cell_A, unit_cell_g_per_mol, "
                    f"formula, charge_method, note), found {len(fields)}")
            try:
                code = int(fields[0])
            except ValueError as exc:
                raise RuntimeError(f"{BULK_SHELF}:{number}: code must be an integer ({exc})")
            if code in BUILTIN_FRAMEWORK_CODES:
                raise RuntimeError(
                    f"{BULK_SHELF}:{number}: framework code {code} collides with the "
                    f"built-in entry {FRAMEWORKS[code]['name']!r}. Built-in codes are "
                    f"pinned into retained study records and cannot be redefined")
            if code in FRAMEWORKS:
                raise RuntimeError(
                    f"{BULK_SHELF}:{number}: framework code {code} is already defined by "
                    f"{EXTRA_LIBRARY} as {FRAMEWORKS[code]['name']!r}; the shelf may not "
                    f"shadow a hand-written entry")
            name = fields[1].strip()
            if not name:
                raise RuntimeError(f"{BULK_SHELF}:{number}: empty name")
            if not fields[2].strip() or not fields[3].strip():
                raise RuntimeError(f"{BULK_SHELF}:{number}: empty cif or fixture")
            try:
                shortest = float(fields[4])
                mass = float(fields[5])
            except ValueError as exc:
                raise RuntimeError(
                    f"{BULK_SHELF}:{number}: shortest_cell_A and unit_cell_g_per_mol must "
                    f"be numbers ({exc})")
            for value, label in ((shortest, "shortest_cell_A"),
                                 (mass, "unit_cell_g_per_mol")):
                if not (value > 0.0) or value != value:
                    raise RuntimeError(
                        f"{BULK_SHELF}:{number}: {label} must be a positive finite number, "
                        f"got {value!r}")
            fixture = fields[3]
            FRAMEWORKS[code] = {
                "name": name,
                "cif": fields[2],
                "fixture": (fixture if os.path.isabs(fixture)
                            else os.path.join(LANE, fixture)),
                "shortest_cell_A": shortest,
                "unit_cell_g_per_mol": mass,
                "formula": fields[6],
                "charge_method": fields[7] or "None",
                "note": fields[8] or f"added through {os.path.basename(BULK_SHELF)}",
                "source": "bulk_shelf",
            }
            added += 1
    return {"frameworks": added, "source": BULK_SHELF}


LIBRARY_SHELF = _merge_bulk_shelf()
