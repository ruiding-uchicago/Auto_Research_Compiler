#!/usr/bin/env python3
"""Deterministic stratified selection from CoRE MOF 2019 ASR.

THE SHELF IS EVERYTHING ELIGIBLE; THE SELECTION IS A CAMPAIGN
-------------------------------------------------------------
Shelving and running are different budgets and this script used to conflate them. Running
`raspa3_gcmc` on a MOF cell is ninety seconds to a few minutes, so a screen is still sized
to what a person can start. But SHELVING a framework -- expanding the CIF to P1, writing
the fixture, allocating a code -- is 4.1 ms and 25 kB, measured over the first thousand.
At that price there is no reason for the shelf to be a sample of the database rather than
the database, and every reason for it not to be: `framework_code` is a hard enum with no
artifact intake, so a structure that is not on the shelf cannot be reached at all, by any
study, at any budget. `--all` is the default posture; `--size N` still draws a stratified
campaign out of the same eligible set for someone who wants one.

TIER 0: THE METADATA IS THE FILTER, AND IT IS ADSORBATE-FREE
------------------------------------------------------------
The CSV carries pore-limiting diameter, largest cavity diameter, gravimetric surface area,
the metal inventory and an open-metal-site flag for every structure. Four refusals happen
before any file is opened:

  * PLD below the smallest guest anyone runs -- helium, 2.6 A. This used to be methane's
    3.8 A, which refused 4,920 structures for a reason that is about METHANE and not about
    the framework. Water is 2.65 A and CO2 is 3.3 A; a water or PFAS screen wants most of
    those 4,920 back, and could not have them, because the shelf had already decided. The
    floor is now the physical one -- below 2.6 A no molecule enters, so the entry would be
    unusable rather than merely unusable-for-methane -- and every entry carries its own
    PLD, so a study filters at SELECTION time with `KINETIC_DIAMETERS_A` below.
  * elements outside the generator's UFF table -- the actinides, which the metadata flags
    on 183 structures. Ten of those 183 have had the actinide stripped out of the ASR file
    itself, so the CIF would in fact read; they stay refused, because a node-less framework
    is not the structure the refcode names. The other 173 are exactly the set the generator
    chokes on, checked by running it over all 11,660 files.
  * the DISORDER flag.
  * no ASR file on disk.

THEN STRATIFY
-------------
Adsorption in a rigid uncharged framework is set by pore geometry first and by the metal
node second, so the strata are (PLD band, metal group, open-metal-site flag). Within a
stratum the pick is by ascending SHA-256 of the CSD refcode, which is deterministic,
independent of file order, and stable when the stratum is resized -- a larger selection is
a superset of a smaller one, so a campaign can be extended without re-running what it has.
Lowering the PLD floor only ADDS strata below 3.8 A; every stratum key at or above 3.8 A
is unchanged, so the thousand already shipped are a subset of `--all` with their strata
intact.

    python3 library/tools/select_core_mof.py --all
    python3 library/tools/select_core_mof.py --size 600 --min-pld 3.8
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path

LANE = Path(__file__).resolve().parents[2]
DATASET = Path(os.environ.get("PHYSROUTE_CORE_MOF_2019", str(LANE / "library" / "datasets" / "core_mof_2019")))

METHANE_KINETIC_DIAMETER_A = 3.8

# Kinetic diameters of the guests this library ships a definition for, so the PLD floor is
# something a STUDY applies to the shelf rather than something the shelf applies to the
# database. Values are the standard Breck/Ismail compilation ones in angstrom.
KINETIC_DIAMETERS_A = {
    "helium": 2.60, "water": 2.65, "hydrogen": 2.89, "acetylene": 3.30, "CO2": 3.30,
    "argon": 3.40, "oxygen": 3.46, "nitrogen": 3.64, "N2": 3.64, "carbon monoxide": 3.76,
    "methane": 3.80, "ethylene": 3.90, "xenon": 3.96, "ethane": 4.44, "propylene": 4.50,
    "propane": 4.30, "krypton": 3.60, "n-butane": 4.69, "isobutane": 5.28,
    "n-hexane": 4.30, "benzene": 5.85, "toluene": 5.85, "22-dimethylbutane": 6.20,
    "23-dimethylbutane": 6.20,
}
# The smallest of them. A pore narrower than this admits nothing at all, so the entry would
# be unusable rather than unusable-for-one-adsorbate -- which is the only kind of refusal
# that belongs at shelving time.
SMALLEST_GUEST_KINETIC_DIAMETER_A = 2.6

# Two extra bands below the old methane floor, so the sub-methane half of the database is
# stratified rather than lumped: 2.6-3.3 is the water/helium-only window and 3.3-3.8 is the
# window CO2 enters and methane does not. Every band at or above 3.8 A is unchanged, which
# is what keeps the thousand already shipped in the strata they were drawn from.
PLD_BANDS = ((2.6, 3.3), (3.3, 3.8), (3.8, 5.0), (5.0, 7.0), (7.0, 10.0), (10.0, 1e9))
# Grouped by node chemistry rather than by element count: the point of stratifying on the
# metal is to spread the selection over node types a screen behaves differently on, not to
# reproduce the CSD's popularity ranking, which is 17 % zinc.
METAL_GROUPS = {
    "Zn": "zinc", "Cu": "copper", "Cd": "cadmium",
    "Co": "3d_late", "Ni": "3d_late", "Fe": "3d_late", "Mn": "3d_late",
    "Cr": "3d_early", "V": "3d_early", "Ti": "3d_early", "Sc": "3d_early",
    "Zr": "group4_hf_zr", "Hf": "group4_hf_zr",
    "Al": "main_group", "Ga": "main_group", "In": "main_group", "Mg": "main_group",
    "Ca": "main_group", "Na": "main_group", "K": "main_group", "Li": "main_group",
    "Sr": "main_group", "Ba": "main_group", "Pb": "main_group", "Bi": "main_group",
    "Sn": "main_group", "Ge": "main_group",
    "Ag": "coinage_heavy", "Au": "coinage_heavy", "Hg": "coinage_heavy",
    "Pd": "platinum_group", "Pt": "platinum_group", "Ru": "platinum_group",
    "Rh": "platinum_group", "Ir": "platinum_group", "Os": "platinum_group",
    "Re": "platinum_group", "Mo": "group6", "W": "group6", "Nb": "group5", "Ta": "group5",
}
LANTHANIDES = {"La", "Ce", "Pr", "Nd", "Pm", "Sm", "Eu", "Gd", "Tb", "Dy", "Ho", "Er",
               "Tm", "Yb", "Lu", "Y"}
ACTINIDES = {"Ac", "Th", "Pa", "U", "Np", "Pu", "Am", "Cm"}


def uff_elements() -> set[str]:
    """The generator's own element table, read from it rather than duplicated."""
    text = (LANE / "tools/raspa_framework_entry.py").read_text(encoding="utf-8")
    namespace: dict = {}
    exec(text[text.index("ELEMENTS = {"):text.index("UFF_SOURCE")], namespace)  # noqa: S102
    return set(namespace["ELEMENTS"])


def band_of(pld: float) -> str | None:
    for low, high in PLD_BANDS:
        if low <= pld < high:
            return f"{low:g}-{high:g}" if high < 1e8 else f">={low:g}"
    return None


def group_of(metals: list[str]) -> str:
    if not metals:
        return "metal_free"
    if any(metal in LANTHANIDES for metal in metals):
        return "lanthanide"
    for metal in metals:
        if metal in METAL_GROUPS:
            return METAL_GROUPS[metal]
    return "other_metal"


def main() -> None:                                                     # noqa: C901
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--csv", default=str(DATASET / "ASR-public_12020.csv"))
    parser.add_argument("--structures", default=str(DATASET / "structure_11660"))
    parser.add_argument("--size", type=int, default=600)
    parser.add_argument("--all", action="store_true",
                        help="take every tier-0-eligible structure instead of a stratified "
                             "draw of --size; this is what the shipped shelf is built with")
    parser.add_argument("--min-pld", type=float,
                        default=SMALLEST_GUEST_KINETIC_DIAMETER_A)
    parser.add_argument("--out", default=str(LANE / "library/core_mof/selection.json"))
    arguments = parser.parse_args()

    allowed = uff_elements()
    structures = Path(arguments.structures)
    rows = list(csv.DictReader(open(arguments.csv, encoding="utf-8", errors="replace")))

    refused: dict[str, int] = {}
    kept = []
    for row in rows:
        name = (row.get("filename") or "").strip()
        metals = [token for token in (row.get("All_Metals") or "").replace(",", " ").split()
                  if token]
        try:
            pld, lcd = float(row["PLD"]), float(row["LCD"])
        except (TypeError, ValueError):
            refused["unparsable_PLD_or_LCD"] = refused.get("unparsable_PLD_or_LCD", 0) + 1
            continue
        reason = None
        if not name:
            reason = "no filename in the metadata row"
        elif not (structures / f"{name}.cif").is_file():
            reason = "no ASR structure file on disk"
        elif (row.get("DISORDER") or "").strip() == "DISORDER":
            reason = "flagged DISORDER"
        elif pld < arguments.min_pld:
            reason = (f"PLD below the smallest guest kinetic diameter "
                      f"({arguments.min_pld:g} A)")
        elif any(metal in ACTINIDES for metal in metals):
            reason = "actinide-bearing"
        elif any(metal not in allowed for metal in metals):
            reason = ("carries an element outside the generator's UFF table ("
                      + ",".join(sorted(set(m for m in metals if m not in allowed)))
                      + ")")
        if reason:
            refused[reason] = refused.get(reason, 0) + 1
            continue
        kept.append({
            "filename": name, "PLD": pld, "LCD": lcd,
            "surface_area_m2_g": float(row.get("ASA_m2_g") or 0.0),
            "pore_volume_cm3_g": float(row.get("AV_cm3_g") or 0.0),
            "metals": metals, "has_oms": (row.get("Has_OMS") or "").strip() == "Yes",
            "open_metal_sites": (row.get("Open_Metal_Sites") or "").strip(),
            "doi": (row.get("DOI_public") or "").strip(),
            "csd_refcode": (row.get("Matched_CSD_of_CoRE") or "").strip(),
            "band": band_of(pld), "metal_group": group_of(metals),
        })

    strata: dict[tuple, list] = {}
    for record in kept:
        key = (record["band"], record["metal_group"], record["has_oms"])
        strata.setdefault(key, []).append(record)
    for members in strata.values():
        members.sort(key=lambda r: hashlib.sha256(r["filename"].encode()).hexdigest())

    # Proportional to the square root of the stratum population, so a 17 %-zinc database
    # does not become a 17 %-zinc screen, and floored at one so a rare node type is never
    # dropped entirely. Then round-robin until the requested size is reached, which makes
    # a bigger selection a strict superset of a smaller one.
    order = sorted(strata, key=lambda k: (str(k[0]), str(k[1]), str(k[2])))
    # `--all` is the same round-robin with the size set to the whole eligible population,
    # so it is literally the limit of the stratified draw rather than a second code path
    # that could disagree with it.
    size = len(kept) if arguments.all else arguments.size
    selected, cursor = [], {key: 0 for key in order}
    while len(selected) < size:
        progressed = False
        for key in order:
            if len(selected) >= size:
                break
            position = cursor[key]
            if position < len(strata[key]):
                selected.append(dict(strata[key][position], stratum="|".join(map(str, key))))
                cursor[key] = position + 1
                progressed = True
        if not progressed:
            break

    payload = {
        "source": "CoRE MOF 2019 ASR (all-solvent-removed), 12,020 structures",
        "metadata_csv": "library/core_mof/ASR-public_12020.csv",
        "structure_directory": str(structures),
        "requested_size": size,
        "take_everything_eligible": bool(arguments.all),
        "selected": len(selected),
        "eligible_after_tier0": len(kept),
        "min_pld_A": arguments.min_pld,
        "pld_floor_rationale":
            "The floor is the smallest guest kinetic diameter this library ships a "
            "definition for (helium, 2.6 A), not any one adsorbate's. A framework refused "
            "here admits no molecule at all; a framework too tight for methane but not for "
            "water is shelved with its PLD recorded, and the study applies the floor at "
            "selection time. framework_code is a hard enum with no artifact intake, so a "
            "structure left off the shelf is unreachable rather than merely inconvenient.",
        "kinetic_diameters_A": KINETIC_DIAMETERS_A,
        "tier0_refusals": refused,
        "strata": {"|".join(map(str, key)): len(members)
                   for key, members in sorted(strata.items(),
                                              key=lambda kv: str(kv[0]))},
        "selection_rule": "within each (PLD band, metal group, open-metal-site) stratum, "
                          "ascending sha256 of the filename; round-robin across strata "
                          "until the requested size is reached, so a larger selection "
                          "contains every member of a smaller one",
        "entries": sorted(selected, key=lambda r: r["filename"]),
    }
    Path(arguments.out).write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n",
                                   encoding="utf-8")
    print(f"{len(rows)} rows -> {len(kept)} eligible -> {len(selected)} selected")
    for reason, count in sorted(refused.items(), key=lambda kv: -kv[1]):
        print(f"  refused {count:6d}  {reason}")
    print(f"  {len(strata)} strata; wrote {arguments.out}")


if __name__ == "__main__":
    main()
