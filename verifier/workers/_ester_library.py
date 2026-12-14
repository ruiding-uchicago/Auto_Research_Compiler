"""Ester placements for the Ei (retro-ene) elimination engine, and the measured anchor.

THE LIBRARY IS DATA, NOT CODE
-----------------------------
`ester_elimination_barrier` orders PLACEMENTS -- where a cleavable tert-alkyl ester sits
relative to a conjugated backbone -- by the barrier of the concerted six-centre
elimination that releases isobutylene and the free acid. The placements are the candidate
set, so they live here rather than in the worker, on the same arrangement
`_complex_library` and `_sheet_library` already use. New ones go in the side file
`workers/_ester_library_extra.json`, merged on import:

    {"esters": {"11": {"name": "tert-butyl 4-cyanobenzoate",
                       "smiles": "O=C(OC(C)(C)C)c1ccc(cc1)C#N",
                       "placement": "acyl directly on the ring, para-CN",
                       "spacer_carbons": 0}}}

A colliding code is refused loudly rather than shadowing a built-in. Nothing in the
worker is keyed to the built-in set: the six-centre ring is found by substructure match
on whatever SMILES arrives, and the envelope gate refuses anything that has no tertiary
alkyl ester with a beta hydrogen -- ethyl acetate, for instance, which has no such ring
and eliminates by a different route.

WHAT `spacer_carbons` MEANS, AND WHY IT IS THE ORDERING AXIS
-----------------------------------------------------------
The number of saturated carbons between the ester carbonyl and the nearest conjugated
system. 0 is an acyl group hung straight off the ring or vinyl, so the carbonyl is part
of the conjugation; 1 and 2 insulate it by one and two sp3 carbons; `None` is a fragment
with no conjugated system at all, which is where the measurement was made. That is the
axis S-1 asks about -- whether the labile placements are also the ones that leave the
emitting backbone alone -- and it is published as a scalar secondary so a study can order
on it without reading this file.

THE MEASURED ANCHOR
-------------------
Gas-phase pyrolysis of tert-butyl esters is unimolecular, homogeneous and first order
between 240 and 290 C, and the Arrhenius activation energy has been measured:

    tert-butyl butyrate             163.9 +- 3.8 kJ/mol = 1.699 eV
    tert-butyl isovalerate          170.5 +- 4.1 kJ/mol = 1.767 eV
    tert-butyl tert-butylacetate    174.3 +- 4.1 kJ/mol = 1.807 eV

Chuchani et al., *Elimination kinetics of tert-butyl alpha-alkylacetates in the gas
phase*, React. Kinet. Catal. Lett. 25, 143 (1984), doi:10.1007/BF02093435; log A
12.77-13.77 s^-1, static reactor, 47-178 Torr. The band is narrow because the same paper
family records that alpha-alkyl bulk has very little influence on the pyrolysis rate.
The parent, tert-butyl acetate itself -- J. Phys. Chem. 52, 357 (1948),
doi:10.1021/j150458a008 -- is paywalled and was not retrieved, so it carries the band
rather than a number of its own.

**The plan's §2.2 anchor of "27-30 kcal/mol = 1.17-1.30 eV" is wrong and is not used
here.** It is roughly the barrier of a different reaction; every method the step-0a probe
ran would have missed it by half an electronvolt and the engine would have been killed
for the wrong reason. The band below is what was measured.

`anchored` is the flag that decides whether the agreement gate fires at all. It is True
only for a saturated aliphatic acyl group, because that is what was measured. A conjugated
or heteroaromatic acyl group changes the carbonyl's basicity, which is one of the two
bonds the ring makes, and nobody has measured its pyrolysis E_a -- so the gate returns
`not_applicable`, the engine says so, and `escalation_required` comes back True. That is
the honest report for a placement outside the table, not a defect.
"""

from __future__ import annotations

import json
import os

# eV per kJ/mol, CODATA 2018.
EV_PER_KJ_PER_MOL = 0.010364269656262175

# The measured band, in eV. Both edges are real measurements, not a tolerance.
MEASURED_BAND_EV = (163.9 * EV_PER_KJ_PER_MOL, 174.3 * EV_PER_KJ_PER_MOL)
MEASURED_BAND_SOURCE = (
    "Chuchani et al., React. Kinet. Catal. Lett. 25, 143 (1984), "
    "doi:10.1007/BF02093435 -- tert-butyl butyrate 163.9 +- 3.8, isovalerate 170.5 +- 4.1 "
    "and tert-butylacetate 174.3 +- 4.1 kJ/mol, gas phase, homogeneous, first order, "
    "240-290 C, log A 12.77-13.77 s^-1")
# The mid-band temperature the Arrhenius E_a was measured at. The thermal correction from
# the electronic barrier is evaluated here by default so that the computed number and the
# measured one are the same quantity at the same temperature.
MEASURED_BAND_TEMPERATURE_K = 538.15

# The three-tier spread measured on the anchor by the step-0a probe: UMA-S-1p1 `omol`
# 1.790 eV, GFN2-xTB 6.7.1 1.820 eV, B3LYP/6-31G(d) 1.706 eV, each with its own
# finite-difference Hessian. This is the floor on what any placement ordering can resolve,
# and it is published per record so a study does not have to know where it came from.
ANCHOR_THREE_TIER_SPREAD_EV = 0.112
# The functional spread at converged basis on the same fixed saddle -- B3LYP 1.678, PBE0
# 1.804, M06-2X 2.073 eV at def2-TZVP, converted with the same -0.147 eV correction. It is
# 3.6x the width of the measured band, which is why DFT is not treated here as the accurate
# tier the cheap ones approximate.
ANCHOR_FUNCTIONAL_SPREAD_EV = 0.394

# code -> entry. `measured_activation_energy_eV` is a per-compound measurement where one
# exists; `None` means the compound carries the band instead.
ESTERS: dict[int, dict] = {
    0: {"name": "tert-butyl acetate",
        "smiles": "CC(=O)OC(C)(C)C",
        "placement": "no conjugated system; the fragment the anchor was measured on",
        "spacer_carbons": None, "anchored": True,
        "measured_activation_energy_eV": None,
        "source": "parent compound, J. Phys. Chem. 52, 357 (1948), "
                  "doi:10.1021/j150458a008 -- paywalled, not retrieved; carries the band"},
    1: {"name": "tert-butyl butyrate",
        "smiles": "CCCC(=O)OC(C)(C)C",
        "placement": "no conjugated system; n-propyl acyl",
        "spacer_carbons": None, "anchored": True,
        "measured_activation_energy_eV": 163.9 * EV_PER_KJ_PER_MOL,
        "source": "Chuchani 1984, 163.9 +- 3.8 kJ/mol"},
    2: {"name": "tert-butyl isovalerate",
        "smiles": "CC(C)CC(=O)OC(C)(C)C",
        "placement": "no conjugated system; isobutyl acyl",
        "spacer_carbons": None, "anchored": True,
        "measured_activation_energy_eV": 170.5 * EV_PER_KJ_PER_MOL,
        "source": "Chuchani 1984, 170.5 +- 4.1 kJ/mol"},
    3: {"name": "tert-butyl tert-butylacetate",
        "smiles": "CC(C)(C)CC(=O)OC(C)(C)C",
        "placement": "no conjugated system; neopentyl acyl, the bulkiest measured",
        "spacer_carbons": None, "anchored": True,
        "measured_activation_energy_eV": 174.3 * EV_PER_KJ_PER_MOL,
        "source": "Chuchani 1984, 174.3 +- 4.1 kJ/mol"},
    4: {"name": "tert-butyl propanoate",
        "smiles": "CCC(=O)OC(C)(C)C",
        "placement": "no conjugated system; ethyl acyl",
        "spacer_carbons": None, "anchored": True,
        "measured_activation_energy_eV": None,
        "source": "inside the alpha-alkylacetate family; carries the band"},
    5: {"name": "tert-butyl benzoate",
        "smiles": "O=C(OC(C)(C)C)c1ccccc1",
        "placement": "acyl directly on the ring -- the carbonyl is part of the conjugation",
        "spacer_carbons": 0, "anchored": False,
        "measured_activation_energy_eV": None,
        "source": "no gas-phase pyrolysis E_a on file for a conjugated acyl group"},
    6: {"name": "tert-butyl phenylacetate",
        "smiles": "O=C(OC(C)(C)C)Cc1ccccc1",
        "placement": "one sp3 carbon between the ester and the ring",
        "spacer_carbons": 1, "anchored": False,
        "measured_activation_energy_eV": None,
        "source": "no gas-phase pyrolysis E_a on file"},
    7: {"name": "tert-butyl 3-phenylpropanoate",
        "smiles": "O=C(OC(C)(C)C)CCc1ccccc1",
        "placement": "two sp3 carbons between the ester and the ring",
        "spacer_carbons": 2, "anchored": False,
        "measured_activation_energy_eV": None,
        "source": "no gas-phase pyrolysis E_a on file"},
    8: {"name": "tert-butyl thiophene-2-carboxylate",
        "smiles": "O=C(OC(C)(C)C)c1cccs1",
        "placement": "acyl directly on a thiophene -- the backbone this group actually uses",
        "spacer_carbons": 0, "anchored": False,
        "measured_activation_energy_eV": None,
        "source": "no gas-phase pyrolysis E_a on file"},
    9: {"name": "tert-butyl 2-thiopheneacetate",
        "smiles": "O=C(OC(C)(C)C)Cc1cccs1",
        "placement": "one sp3 carbon between the ester and a thiophene",
        "spacer_carbons": 1, "anchored": False,
        "measured_activation_energy_eV": None,
        "source": "no gas-phase pyrolysis E_a on file"},
    10: {"name": "tert-butyl acrylate",
         "smiles": "C=CC(=O)OC(C)(C)C",
         "placement": "acyl directly on a vinyl -- conjugated, and the smallest such case",
         "spacer_carbons": 0, "anchored": False,
         "measured_activation_energy_eV": None,
         "source": "no gas-phase pyrolysis E_a on file"},
}

BUILTIN_ESTER_CODES = frozenset(ESTERS)
_HERE = os.path.dirname(os.path.abspath(__file__))
EXTRA_LIBRARY = os.path.join(_HERE, "_ester_library_extra.json")

REQUIRED_FIELDS = ("name", "smiles", "placement")


def _merge_side_file() -> dict:
    """Fold `_ester_library_extra.json` into the built-in table.

    Absent file is the normal case. A malformed one raises here, at import, rather than
    producing a run whose chemistry is not what the caller wrote.
    """
    if not os.path.exists(EXTRA_LIBRARY):
        return {"esters": 0, "source": None}
    with open(EXTRA_LIBRARY, "r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        raise RuntimeError(f"{EXTRA_LIBRARY} must contain a JSON object")
    entries = payload.get("esters") or {}
    if not isinstance(entries, dict):
        raise RuntimeError(f"{EXTRA_LIBRARY}: 'esters' must be an object keyed by code")
    added = 0
    for raw_code, entry in entries.items():
        try:
            code = int(raw_code)
        except (TypeError, ValueError):
            raise RuntimeError(f"{EXTRA_LIBRARY}: key {raw_code!r} is not an integer code")
        if code in BUILTIN_ESTER_CODES:
            raise RuntimeError(
                f"{EXTRA_LIBRARY}: code {code} collides with the built-in entry "
                f"{ESTERS[code]['name']!r}. Built-in codes are what the anchor and the "
                f"step-0a probe were measured on; use a code above "
                f"{max(BUILTIN_ESTER_CODES)}")
        if not isinstance(entry, dict):
            raise RuntimeError(f"{EXTRA_LIBRARY}: entry {code} must be an object")
        missing = [field for field in REQUIRED_FIELDS if field not in entry]
        if missing:
            raise RuntimeError(f"{EXTRA_LIBRARY}: entry {code} is missing {missing}")
        if not isinstance(entry["smiles"], str) or not entry["smiles"].strip():
            raise RuntimeError(f"{EXTRA_LIBRARY}: entry {code} has an empty smiles")
        # Everything the author wrote is carried through, not only the required fields --
        # a side-file entry that arrives with its own measured E_a should be able to be
        # gated against it, which means the field has to survive the merge.
        merged = dict(entry)
        merged.setdefault("spacer_carbons", None)
        # A side-file entry is NOT anchored unless its author says so and says against
        # what. Defaulting it True would compare a molecule nobody measured against a band
        # measured on something else and print the word `passed`.
        merged["anchored"] = bool(entry.get("anchored", False))
        merged.setdefault("measured_activation_energy_eV", None)
        merged.setdefault("source", "supplied in _ester_library_extra.json")
        merged["name"] = str(entry["name"])
        if merged["anchored"] and merged["measured_activation_energy_eV"] is None:
            # Anchoring means "the measured band applies to this compound". Saying so
            # without a source is how a guess becomes a validation target.
            merged.setdefault("source", "")
            if not str(merged["source"]).strip():
                raise RuntimeError(
                    f"{EXTRA_LIBRARY}: entry {code} declares anchored=true with neither a "
                    f"measured_activation_energy_eV nor a source saying why the measured "
                    f"band applies to it")
        ESTERS[code] = merged
        added += 1
    return {"esters": added, "source": EXTRA_LIBRARY}


SIDE_FILE_MERGE = _merge_side_file()


def find(text: str) -> list[tuple[int, str]]:
    """Codes whose name, SMILES or placement mentions `text`. Case-insensitive."""
    needle = str(text).strip().lower()
    return [(code, entry["name"]) for code, entry in sorted(ESTERS.items())
            if needle in entry["name"].lower() or needle in entry["smiles"].lower()
            or needle in str(entry.get("placement", "")).lower()]


if __name__ == "__main__":
    for code, entry in sorted(ESTERS.items()):
        print(f"{code:3d}  {entry['name']:38s}  {entry['smiles']:28s}  "
              f"spacer={entry['spacer_carbons']}  anchored={entry['anchored']}")
    print(f"\nmeasured band {MEASURED_BAND_EV[0]:.4f}-{MEASURED_BAND_EV[1]:.4f} eV at "
          f"{MEASURED_BAND_TEMPERATURE_K:.2f} K\n{MEASURED_BAND_SOURCE}")
