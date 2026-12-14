#!/usr/bin/env python3
"""The DECLARED migrating-species / host pair set of this study, fixed before any band ran.

Six pairs. Two are `uma_solid_migration_v2`'s own ase prototypes and four are supplied
`crystal_structure` artifacts, which is the engine's advertised general intake path. The
set is declared here and not extended afterwards: a trust tier whose membership can grow
after the numbers are in is not a tier, it is a selection effect.

WHY THESE SIX
-------------
Four lithium hosts, because the engine's stated application is an artificial interphase on
a lithium-metal anode and LiF / Li2O / LiCl / Li2S are the four binary phases that
electrolyte decomposition actually deposits there. Two sodium hosts, NaF and NaCl, because
the engine's scope sentence says "an ionic crystal" and not "a lithium compound": if the
two potentials only agree on lithium, the agreement is a fact about their training sets and
not about the method, and the only way to find that out is to put a non-lithium host in the
declared set BEFORE looking.

Two structure types, rocksalt and antifluorite, because the hop is different in each: a
<110> cation-cation hop across a shared anion edge in rocksalt, a <100> hop through the
octahedral interstitial in antifluorite. A tier measured on one structure type would not
be known to transfer to the other.

MEASURED LATTICE CONSTANTS. Each supplied structure carries `a_experiment` so that
`lattice_constant_matches_the_measured_one` -- the only check in this engine that does not
rest on another calculation -- stays live on the supplied path too. Room-temperature cubic
lattice parameters:

    LiF   4.0264 A   Wyckoff 1998, via the engine's own MATERIALS table
    Li2O  4.6114 A   Farley et al., J. Appl. Cryst. 24 (1991) 483, via MATERIALS
    LiCl  5.1295 A   Wyckoff, Crystal Structures vol. 1
    Li2S  5.7158 A   Buehrer, Altorfer et al.; the standard antifluorite value
    NaF   4.6342 A   Wyckoff, Crystal Structures vol. 1
    NaCl  5.6402 A   Wyckoff, Crystal Structures vol. 1

`bulk_modulus_experiment` is deliberately NOT supplied for the four new hosts. The
modulus gate is a diagnostic that never fails a run, and the honest consequence of leaving
it out is that it returns `not_applicable` and the record carries
`escalation_required = true`. A number quoted from memory to turn a flag green is the
failure this lane exists to prevent; an abstention that says "nobody checked the elasticity
of this host here" is the truth.

`reference_barrier` is not supplied for the four new hosts either, and THE REASON THIS FILE
GAVE FOR THAT IS WITHDRAWN AS OF ROUND 4. It used to read: "and for a reason that turned out
to matter: see FINDINGS/D3 -- v2 never emits `the_barrier_is_near_the_published_range` at
all, so supplying one would have had no effect on any gate." That was true of the code when
the pair set was closed and it is FALSE of the code now. Round 3 restored the gate, and
MEASURED by calling the shipped `_barrier_reference_gate` directly, a range supplied as
(0.63, 0.73, note) or as [0.63, 0.73] GRADES. So supplying a range on the four artifacts
WOULD have an effect: it would move that gate off `not_applicable`, which is its status on
all four records today, onto a graded pass or fail.

THE HONEST REASON THE FOUR CARRY NO RANGE, which is the one that survives: the pair set and
its artifact contents were frozen before the first band ran, and nobody in this study has a
literature vacancy-migration range for LiCl, Li2S, NaF or NaCl that they measured rather than
recalled. Quoting a range from memory to light up a gate is the same failure as quoting a
bulk modulus from memory to turn a flag green, which the paragraph above refuses to do. The
consequence is stated rather than hidden: four of the six pairs carry NO external
confrontation on the observable, the gate abstains on them, and that abstention is visible in
every one of those four records and in outputs/decision.json. Supplying curated ranges is the
cheapest single improvement available to a follow-up study, and it needs no code change.
"""

from __future__ import annotations

ROCKSALT_FRAC = [
    [0.0, 0.0, 0.0], [0.0, 0.5, 0.5], [0.5, 0.0, 0.5], [0.5, 0.5, 0.0],
    [0.5, 0.5, 0.5], [0.5, 0.0, 0.0], [0.0, 0.5, 0.0], [0.0, 0.0, 0.5],
]
ANTIFLUORITE_FRAC = [
    [0.0, 0.0, 0.0], [0.0, 0.5, 0.5], [0.5, 0.0, 0.5], [0.5, 0.5, 0.0],
    [0.25, 0.25, 0.25], [0.25, 0.25, 0.75], [0.25, 0.75, 0.25],
    [0.75, 0.25, 0.25], [0.25, 0.75, 0.75], [0.75, 0.25, 0.75],
    [0.75, 0.75, 0.25], [0.75, 0.75, 0.75],
]


def rocksalt(cation: str, anion: str, a: float) -> dict:
    return {
        "formula": f"{cation}{anion}",
        "lattice_vectors_A": [[a, 0.0, 0.0], [0.0, a, 0.0], [0.0, 0.0, a]],
        "symbols": [cation] * 4 + [anion] * 4,
        "positions_frac": [list(q) for q in ROCKSALT_FRAC],
        "periodic": [True, True, True],
        "migrating_species": cation,
        "a_experiment": a,
        "construction": {
            "name": f"{cation}{anion}",
            "prototype": "rocksalt",
            "conventional_cubic_cell": True,
            "lattice_constant_A": a,
            "source": "measured room-temperature cubic lattice parameter; see "
                      "tools/pairs.py docstring for the citation",
            "built_by": "studies/migration_barrier_potential_agreement/tools/pairs.py",
        },
    }


def antifluorite(cation: str, anion: str, a: float) -> dict:
    return {
        "formula": f"{cation}2{anion}",
        "lattice_vectors_A": [[a, 0.0, 0.0], [0.0, a, 0.0], [0.0, 0.0, a]],
        "symbols": [anion] * 4 + [cation] * 8,
        "positions_frac": [list(q) for q in ANTIFLUORITE_FRAC],
        "periodic": [True, True, True],
        "migrating_species": cation,
        "a_experiment": a,
        "construction": {
            "name": f"{cation}2{anion}",
            "prototype": "antifluorite",
            "conventional_cubic_cell": True,
            "lattice_constant_A": a,
            "note": "anion on the fcc sublattice, cation on ALL EIGHT tetrahedral sites. "
                    "ase's `fluorite` prototype does not build this and the engine's own "
                    "MATERIALS comment records what happens when it is asked to.",
            "source": "measured room-temperature cubic lattice parameter; see "
                      "tools/pairs.py docstring for the citation",
            "built_by": "studies/migration_barrier_potential_agreement/tools/pairs.py",
        },
    }


# pair_id -> how to ask the engine for it.
#   `params` are the engine parameters this study varies; everything else is the engine
#   default and is written out explicitly by the runner so that `request.supplied` is the
#   whole request and not a diff against a default table.
#   `crystal` None means "use the engine's own ase prototype at this material_code".
PAIRS = {
    "Li_in_LiF": {
        "title": "Li vacancy in LiF (rocksalt) -- the engine's own reference case",
        "material_code": 0,
        "crystal": None,
        "structure_type": "rocksalt",
        "intake": "ase_prototype",
        "why": "v1's reference case and the one cell in this engine with a measured "
               "lattice constant, a measured bulk modulus AND a published barrier range "
               "in the engine's own table. If the two potentials disagree here they "
               "disagree everywhere.",
    },
    "Li_in_Li2O": {
        "title": "Li vacancy in Li2O (antifluorite) -- the engine's second prototype",
        "material_code": 1,
        "crystal": None,
        "structure_type": "antifluorite",
        "intake": "ase_prototype",
        "why": "the other structure type, and the one whose <100> Li-Li hop passes close "
               "to the octahedral interstitial, so the band shape is the interesting "
               "question here rather than the number.",
    },
    "Li_in_LiCl": {
        "title": "Li vacancy in LiCl (rocksalt), supplied structure",
        "material_code": 0,
        "crystal": rocksalt("Li", "Cl", 5.1295),
        "structure_type": "rocksalt",
        "intake": "supplied_crystal_structure",
        "why": "the same hop topology as LiF with a 27 % larger lattice and a much softer "
               "anion. Isolates the effect of lattice size on the two-potential spread at "
               "fixed structure type and fixed migrating species.",
    },
    "Li_in_Li2S": {
        "title": "Li vacancy in Li2S (antifluorite), supplied structure",
        "material_code": 1,
        "crystal": antifluorite("Li", "S", 5.7158),
        "structure_type": "antifluorite",
        "intake": "supplied_crystal_structure",
        "why": "antifluorite with a soft polarisable anion. The Li2O/Li2S pair is the "
               "antifluorite analogue of the LiF/LiCl pair, so the two structure types "
               "each get a hard-anion and a soft-anion member.",
    },
    "Na_in_NaF": {
        "title": "Na vacancy in NaF (rocksalt), supplied structure -- transfer probe",
        "material_code": 0,
        "crystal": rocksalt("Na", "F", 4.6342),
        "structure_type": "rocksalt",
        "intake": "supplied_crystal_structure",
        "why": "same anion as LiF, different migrating species. Declared BEFORE any band "
               "ran, because it is the only member that can tell a fact about the method "
               "from a fact about how much lithium is in the two training sets.",
    },
    "Na_in_NaCl": {
        "title": "Na vacancy in NaCl (rocksalt), supplied structure -- transfer probe",
        "material_code": 0,
        "crystal": rocksalt("Na", "Cl", 5.6402),
        "structure_type": "rocksalt",
        "intake": "supplied_crystal_structure",
        "why": "the second non-lithium host, and the most measured ionic crystal there is. "
               "Same role as NaF.",
    },
}

DECLARED_ORDER = ["Li_in_LiF", "Li_in_Li2O", "Li_in_LiCl", "Li_in_Li2S",
                  "Na_in_NaF", "Na_in_NaCl"]
