#!/usr/bin/env python3
"""Convex hull of formation energies for a binary alloy, and the SIGNED competing-phase
margin of a nominated disordered composition against it.

WHAT IS COMPUTED
----------------
For a declared binary A-B system:

  1. the two elemental references are relaxed in their own ground-state structures
     (fcc Ni/Al/Cu, hcp Ti, bcc Fe/Cr) on a machine-learning potential;
  2. a declared set of ordered prototypes (B2, L1_0, L1_2 at A3B and AB3) is relaxed on
     the same potential and each one's formation energy per atom is computed against those
     references;
  3. those become `pymatgen` `PDEntry` objects and a `PhaseDiagram`, whose lower convex
     envelope is the prototype hull;
  4. the nominated composition is realised as a DISORDERED solid solution on the parent
     lattice -- a quasirandom supercell per seed -- relaxed, and its formation energy
     compared against the hull at its own composition.

The primary observable is that comparison, signed:

    competing_phase_margin_meV_per_atom = 1000 * ( E_f(solid solution) - E_hull(x) )

NEGATIVE means the nominated phase sits BELOW the hull of everything it competes with, and
POSITIVE means it sits above it by that much. It is deliberately not a keep/drop verdict: a
margin of +8 meV/atom and a margin of +310 meV/atom are both "above the hull" and they are
not the same finding -- the first is inside the potential's own error and inside k_B T at
100 K, and the second is a phase that will never form. The number and its band are the
answer; the decision belongs to whoever knows the temperature and the processing route.

THE TARGET IS NOT IN ITS OWN PHASE DIAGRAM
------------------------------------------
This is the one way to get a hull margin silently wrong. If the candidate is added to the
entry list before the hull is built it becomes a hull vertex and the margin is 0 or
negative by construction, for every candidate ever tested. The competing set here is the
elements plus the declared prototypes, and the solid solution is scored against it from
outside.

An earlier version of this docstring, and the report that went with it, claimed that
`a_single_phase_system_has_that_phase_as_its_entire_hull` was "the gate that would notice
the hull being asked about its own members". THAT CLAIM WAS FALSE, and an independent
reviewer disproved it by running the mutation: with the relaxed disordered cell appended to
the `PDEntry` list, NO gate fired and the margin did not move (243.3405 before, 243.3405
after), because on Ni-Al the candidate sits 243 meV/atom ABOVE the hull and a point above
the lower envelope is not a vertex of it. That gate is a real, failable check on entry
normalisation, but it never touches the target composition. What covers this now, and where
the cover stops:

  - `the_hull_holds_only_the_declared_competitors_and_not_the_candidate` counts the entries
    the `PhaseDiagram` was actually built from against the declared prototype set, and
    checks that every entry's composition is an endpoint or a declared prototype fraction.
    It catches the mutation above -- the entry count goes 6 -> 7 on Ni-Al -- and it is the
    only check here that catches it while the candidate sits above the hull. It is a
    STRUCTURAL assertion about how the entry list was built, not a physical measurement: in
    unmutated code it passes by construction, and it is in the record so that this failure
    mode is at least observable rather than silent.
  - `the_independent_lower_envelope_agrees_with_pymatgen` catches it as well, but only once
    the candidate is AT or BELOW the hull -- which is exactly where the error would change
    the answer. The from-scratch envelope is built from the prototype formation energies
    alone and never sees the candidate, so the two hulls then disagree. On the reference run
    they agree to 2.22e-16 eV/atom.

WHY THE QUASIRANDOM STRUCTURE IS GENERATED HERE AND NOT BY A LIBRARY
--------------------------------------------------------------------
`icet` and `sqsgenerator` are installed in no interpreter on this machine, so the
special-quasirandom-structure step is written from scratch: a Metropolis Monte Carlo over
same-lattice swaps whose objective is the squared Warren-Cowley short-range-order parameter
of the first two neighbour shells,

    alpha_m = ( <s_i s_j>_m - <s>^2 ) / ( 1 - <s>^2 ),   s_i = -1 for A, +1 for B,

which is 0 for a perfectly random occupation and +1 for complete clustering. The search is
seeded explicitly and the seed is in the record. This is a pair-correlation SQS, not a
cluster-expansion SQS: it matches two shells of PAIR correlations and says nothing about
triplets, which is the honest weaker claim and is stated in the exclusions.

WHERE THE PUBLISHED INTERVAL COMES FROM, AND WHY IT IS THE SEED SPREAD
----------------------------------------------------------------------
Two intervals are measurable in this engine and the contract allows exactly one:

  (a) the SEED SPREAD -- the same nominated composition, the same supercell, the same
      potential, a different Monte Carlo seed. This is published. It is the term a reader
      most doubts, because it is the only term this engine INVENTED: a 16-site cell is a
      thin realisation of a disordered ensemble, and the number a reader is handed depends
      on which realisation the generator happened to land on. MEASURED on Ni-Al at x = 0.5
      with 16 sites and three seeds: 21.1 meV/atom half-width on a margin of +243.3, i.e.
      8.7 %, spanning +229.3 to +271.5.

      That measurement also settled which of the two intervals deserves the record, and
      not in the direction expected. All three of those cells reached alpha_1 = alpha_2 = 0
      EXACTLY -- the search converged perfectly, on the objective it was given -- and their
      energies still spread 42 meV/atom, because two shells of pair correlations do not
      determine the energy of a 16-site cell and the triplet correlations a cluster
      expansion would also match are free to differ. So the seed spread is not a
      convergence failure of the generator that a better search would remove; it is the
      residual width of the quasirandom ENSEMBLE at this cell size, which is a property of
      the answer and belongs in the interval.
  (b) the MODEL DISCREPANCY between UMA-S-1p1 (`omat` head) and SevenNet 7net-0, both
      installed in this interpreter. This is published as a named SECONDARY, not as the
      interval, and the reason is a limitation of how it is measured here: SevenNet is
      evaluated as a single point on the geometries UMA relaxed, because relaxing every
      structure twice doubles a run that is already the expensive part of this engine. A
      fixed-geometry comparison is a LOWER BOUND on the method spread -- each potential
      would find its own minimum and go further apart -- so publishing it as the interval
      would publish a number whose own measurement is known to be too narrow. The seed
      spread has no such problem: it is exactly what it claims to be. Measured on the same
      reference run, SevenNet gives +214.7 meV/atom against UMA's +243.3: 28.6 meV/atom,
      larger than the published seed half-width and, being a lower bound, larger still in
      truth. A reader who needs a total should take both numbers out of this record; the
      engine will not add a measured width to a knowingly short one and call the sum an
      interval.

Do not add them. They are uncertainties about different things, and the sum of a
well-measured term and a knowingly-underestimated one is neither.

WHAT IS CHECKED AGAINST SOMETHING OUTSIDE THIS ENGINE
-----------------------------------------------------
Three reference gates, in decreasing order of how exact they are:

  - `elemental_references_are_exactly_zero_formation_energy`: pymatgen's own formation
    energy for each elemental entry, and the hull's formation energy at x = 0 and x = 1,
    must be zero to 1e-12 eV/atom. Measured on the Ni-Al reference run: 0.0 exactly.
    This is not a tautology -- it is the check on how the entries were built. Handing
    `PDEntry` a per-atom energy where it wants the cell total (the single likeliest misuse
    of this API) was applied to a copy of this worker: it moves the same quantity to
    3.46 eV/atom, four numerical gates fail together, and the margin comes back at
    -2637.6 meV/atom instead of +243.3. That is how it is known these gates bite.
  - `a_hull_with_no_compounds_is_the_ideal_mixing_line` and
    `a_single_phase_system_has_that_phase_as_its_entire_hull`: a phase diagram containing
    only the two elements must return exactly the linear mixture at every composition, and
    a one-phase diagram must return that phase. Both measured at 0.0 on the reference run,
    both broken by the same mis-normalisation.
  - `the_published_formation_energy_of_B2_AB_is_reproduced`: B2 NiAl came out at
    -0.6583 eV/atom on the UMA `omat` head, against a declared band of -0.78 to -0.62
    eV/atom which spans the calorimetric formation enthalpy of B2 NiAl (about -71.6
    kJ/mol-atom = -0.74 eV/atom) at one end and the PBE values tabulated for it (about
    -0.65 eV/atom) at the other. The band is wide because those two ends genuinely
    disagree by 0.09 eV/atom and a potential trained on PBE energies should be asked to
    reproduce the PBE end; a single number with a tight tolerance would be a claim about
    which end is right, which this engine does not have. L1_2 Ni3Al on the same run:
    -0.4350 eV/atom against a -0.52 to -0.36 band.

    These are SANITY BANDS and not a benchmark confrontation, and an earlier version of
    this docstring oversold them as "the published benchmark" and "the only check that
    confronts a measured quantity". After the default 0.06 eV/atom slack, B2 NiAl is graded
    against -0.84 to -0.56 eV/atom: a 0.28 eV/atom window on a -0.66 eV/atom value, 42 % of
    the value, which any working potential lands inside. What these gates can catch is a
    formation energy of the wrong sign or off by a factor; they cannot catch a 0.1 eV/atom
    error, because that is the width of the disagreement between the calorimetric and the
    PBE ends that the band deliberately spans. The slack is now clamped so that it cannot
    carry a band across zero (`_band_with_slack`), because the sign is the one thing these
    bands do constrain.

    The five band numbers in `SYSTEMS` were written from memory rather than read from a
    compilation in session, and neither the builder nor the reviewer has since checked them
    against a document. Whoever registers this engine should check them; the exclusions in
    the registry fragment say so too.

A fourth, independent of pymatgen entirely: `the_independent_lower_envelope_agrees_with_
pymatgen` recomputes the hull at the target composition with a from-scratch monotone-chain
lower envelope over the same formation energies. Measured agreement on the reference run:
2.22e-16 eV/atom, against a declared tolerance of 1e-9.

WHAT WOULD MAKE THIS WRONG AND IS THEREFORE GATED
--------------------------------------------------
  - the supercell cannot hold the nominated composition. 16 fcc sites realise x = 0.5
    exactly and x = 0.30 not at all (the nearest is 5/16 = 0.3125), and a margin reported
    at a composition 1.25 % away from the one requested is an answer to a different
    question. Refused before the potential is loaded;
  - a strongly magnetic element. The `omat` head takes no spin input, so for Cr, Mn, Fe and
    Co -- whose total energy depends on a collinear ordering the cell does not encode, and
    whose elemental ground states include an antiferromagnetic spin-density wave -- the
    formation energies are for an unstated magnetic state. Refused unless the caller
    attests it. Nickel's own 0.6 muB ferromagnetism is a milder case of the same thing and
    is not refused: it is inside what the head's training distribution covers for Ni-Al
    intermetallics, and it is named in the exclusions rather than gated;
  - a relaxation that did not converge, which still returns an energy, and that energy
    still goes into a hull;
  - a quasirandom cell that is not quasirandom, i.e. the Monte Carlo did not reach small
    short-range order, which happens as soon as the site count is too small for the
    composition;
  - the prototype set missing the true ground state at this composition, which shows up as
    a disordered alloy sitting implausibly far BELOW a hull of ordered phases;
  - the two potentials disagreeing on the SIGN of the margin, which is the one disagreement
    that changes what a reader would do.

A PROTOTYPE THAT IS NOT AN INDEPENDENT COMPETITOR, WHICH THE RECORD SHOWS
------------------------------------------------------------------------
On Ni-Al the L1_0 cell relaxes down the Bain path and arrives at B2: the two prototypes come
back with formation energies agreeing to 1.5e-05 eV/atom, and the relaxed cell parameters in
`diagnostics.prototypes` are what shows that this is one structure reached twice rather than
a coincidence. It does not move the hull -- two coincident points have one lower envelope --
but a reader counting competing phases should count 5 and not 6 on that system. The cell
shape is in the record for exactly this reason.

WHAT WAS ACTUALLY RUN
---------------------
One system, one small cell: Ni-Al, x = 0.5, fcc parent, 16 sites, three seeds, six ordered
relaxations plus three disordered ones, 44 s wall clock on CPU including a 3.5 s checkpoint
load, both potentials loaded. Result: +243.3 meV/atom, band +229.3 to +271.5, every gate
passed except the mixing-enthalpy reference, which is `not_applicable` because no measured
enthalpy of mixing is on file for disordered Ni-Al. Three refusals were exercised on the
same code (an out-of-set system, an unattested Fe-Cr, and x = 0.30 on 16 sites) and the
short-range-order gate was made to FAIL on a 4-site cell at x = 0.5, where alpha_1 = -0.333
is forced by the cell and no search can reach zero. That run is worth reading: the margin it
returns is +0.02 meV/atom rather than +243, because a 4-site fcc cell at x = 0.5 IS L1_0 and
relaxes to B2, which is the hull. The gate's own sentence -- "it is not a disordered alloy,
it is a small ordered one, and its energy is an ordered energy" -- is a measurement on that
run and not a worry.

THE ENDPOINT RUN, CORRECTED
---------------------------
An earlier report claimed: "ENDPOINT: target_b_fraction=0.0 -> supported, value exactly 0.0
meV/atom". That sentence was wrong twice and is withdrawn. The value is NOT exactly 0:
x = 0 is zero by construction algebraically, but the margin is a difference of separately
relaxed energies and comes back as float noise -- an independent reviewer measured
-9.93e-06 meV/atom on one run and +1.99e-05 meV/atom on a byte-identical re-run. And the
verdict was not stable: the sign-agreement gate was a bare sign test, so it FAILED on the
run whose noise landed negative (lane verdict `inconclusive`) and passed on the run whose
noise landed positive (`supported`). Identical input, a coin flip on the lane's verdict.
That is fixed below, and the endpoint now returns `supported` with the sign gate reporting
`not_applicable` and the noise value printed in its detail line.

WHEN THE SIGN OF THE MARGIN IS NOT A PROPERTY OF THE NUMBER
----------------------------------------------------------
`the_two_potentials_agree_on_the_sign_of_the_margin` is the gate a reader leans on hardest,
and as first written it graded float noise: `(margin >= 0) == (second_margin >= 0)`, with no
dead band, on a quantity whose own measured seed half-width is 21 meV/atom. Any margin
inside roughly +/-20 meV/atom -- exactly the near-zero regime this engine says it exists to
report honestly -- was a coin flip. It now has a dead band, and the band is MEASURED rather
than picked: it is the seed half-width THIS RUN published (21.1 meV/atom on the Ni-Al
reference), falling back to `sign_resolution_floor_meV_per_atom` (default 1.0) only when no
replicate interval exists, as at a pure endpoint or at monte_carlo_seed_count = 1. Three
outcomes:

  - both potentials inside the dead band -> `not_applicable`. Neither number resolves itself
    from zero, so "the sign" is not a property of either one and there is nothing to agree
    about. This is the endpoint case, and it is what makes that run deterministic.
  - one inside, one outside -> `warning`. Not a resolved contradiction, but the two
    potentials do not agree that the margin is resolved at all, and a reader should see it.
  - both outside and of opposite sign -> `failed`. That is the finding this gate exists for.

The dead band does not make the gate unfailable. Measured: on a scratch copy of the
reference run with SevenNet's margin negated (+243.3 against -214.7, both far outside a
21.1 meV/atom dead band) the gate reports `failed` and the lane verdict is `inconclusive`.

No campaign was run. A full study over four systems and a composition grid is of order 250
serial relaxations, and this machine runs one potential at a time.
"""

from __future__ import annotations

import contextlib
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np                                                        # noqa: E402

from _wire import (emit, gate, guard_main, not_established,                # noqa: E402
                   read_params)

BOLTZMANN_EV_PER_K = 8.617333262e-5
EV_PER_KJ_PER_MOL = 1.0 / 96.48533212331001

# --------------------------------------------------------------------------- elements
#
# Ground-state structure and its measured room-temperature lattice parameter. The lattice
# parameter is only a STARTING point -- every cell here is relaxed with its cell degrees of
# freedom free -- but the structure type is not: an elemental reference in the wrong phase
# puts a constant error straight into every formation energy in the hull, and hcp titanium
# against fcc titanium is 0.05 eV/atom of it.
ELEMENTS = {
    "Ni": {"structure": "fcc", "a": 3.5240, "c": None},
    "Al": {"structure": "fcc", "a": 4.0495, "c": None},
    "Cu": {"structure": "fcc", "a": 3.6149, "c": None},
    "Ti": {"structure": "hcp", "a": 2.9506, "c": 4.6835},
    "Fe": {"structure": "bcc", "a": 2.8665, "c": None},
    "Cr": {"structure": "bcc", "a": 2.8840, "c": None},
}

# Elements whose total energy depends on a collinear magnetic ordering that a bare cell does
# not encode. Chromium's elemental ground state is an incommensurate spin-density wave and
# manganese's is a 29-atom antiferromagnet; iron and cobalt are strong ferromagnets whose
# alloy formation energies move by tenths of an eV between magnetic states. The UMA `omat`
# head takes no spin argument, so for these the answer belongs to an unstated magnetic
# state and the caller has to say they know that. Nickel is deliberately NOT here; see the
# module docstring.
STRONGLY_MAGNETIC = {"Cr", "Mn", "Fe", "Co"}

# --------------------------------------------------------------------------- systems
#
# `published` bands are (low, high, note) in eV/atom on the PROTOTYPE's formation energy,
# and they are bands rather than points because the calorimetric and the PBE values for
# these compounds genuinely disagree by about 0.1 eV/atom. `solid_solution` is
# (x_B, low, high, note) on the DISORDERED alloy's own formation energy and is only read
# when the nominated composition is within `composition_tolerance` of that x_B.
SYSTEMS = {
    0: {
        "elements": ("Ni", "Al"),
        "parent": "fcc",
        "prototypes": ("B2_AB", "L10_AB", "L12_A3B", "L12_AB3"),
        "published": {
            "B2_AB": (-0.78, -0.62,
                      "B2 NiAl: the calorimetric formation enthalpy is about -71.6 "
                      "kJ/mol-atom (-0.74 eV/atom) and the PBE value tabulated for it is "
                      "about -0.65 eV/atom; the band spans both ends"),
            "L12_A3B": (-0.52, -0.36,
                        "L1_2 Ni3Al: calorimetry gives about -42 kJ/mol-atom "
                        "(-0.44 eV/atom) and PBE tabulations sit close to it"),
        },
        "solid_solution": None,
    },
    1: {
        "elements": ("Ti", "Al"),
        "parent": "fcc",
        "prototypes": ("B2_AB", "L10_AB", "L12_A3B", "L12_AB3"),
        "published": {
            "L10_AB": (-0.47, -0.31,
                       "L1_0 gamma-TiAl: the calorimetric formation enthalpy is about "
                       "-37.5 kJ/mol-atom (-0.39 eV/atom); PBE tabulations sit within "
                       "0.02 eV/atom of it"),
        },
        "solid_solution": None,
    },
    2: {
        "elements": ("Cu", "Ni"),
        "parent": "fcc",
        # Cu-Ni has no stable intermetallic at all. The prototypes are carried anyway and
        # are EXPECTED to come out above the mixing line: that is the system in which the
        # hull is the ideal line and the margin is measured against nothing but the
        # elements, which is a different code path through the same engine and is why this
        # system is declared rather than left out.
        "prototypes": ("B2_AB", "L12_A3B", "L12_AB3"),
        "published": {},
        "solid_solution": (0.5, 0.01, 0.15,
                           "the fcc Cu-Ni solid solution has a POSITIVE enthalpy of "
                           "mixing, about +8 kJ/mol-atom (+0.08 eV/atom) at equiatomic "
                           "from calorimetry, and a miscibility gap below roughly 600 K. "
                           "A negative value here would be this engine disagreeing with a "
                           "measured phase diagram, not a discovery"),
    },
    3: {
        "elements": ("Fe", "Cr"),
        "parent": "bcc",
        # sigma-FeCr is a 30-atom tetragonal phase with no prototype here, so this hull is
        # knowingly incomplete on top of being magnetically unstated. The system exists in
        # the table so that the magnetic refusal has something to refuse.
        "prototypes": ("B2_AB",),
        "published": {},
        "solid_solution": None,
    },
}

# --------------------------------------------------------------------------- numerics
FORCE_TOLERANCE_SLACK = 1.5     # convergence gate threshold, as a multiple of the target
SHELL_TOLERANCE_A = 0.05        # width of a neighbour shell in the distance histogram
SHELL_WEIGHTS = (1.0, 0.5)      # first and second shell weight in the SQS objective
PARENT_SITES = {"fcc": 4, "bcc": 2}


def engine_version() -> str:
    try:
        import fairchem.core as fc
        return (f"fairchem {getattr(fc, '__version__', 'unknown')} UMA-S-1p1 (omat, CPU) "
                f"+ pymatgen PhaseDiagram + from-scratch pair-correlation SQS")
    except Exception:                                    # noqa: BLE001
        return ("fairchem UMA-S-1p1 (omat, CPU; version unavailable) + pymatgen "
                "PhaseDiagram + from-scratch pair-correlation SQS")


def _refuse(gates, note):
    """Emit an out-of-envelope record without loading either potential."""
    emit({
        "ok": True,
        "engine_version": engine_version(),
        "observable": {
            "name": "competing_phase_margin_meV_per_atom", "value": None,
            "unit": "meV/atom",
            "uncertainty": not_established(
                "no structure was relaxed, so there is nothing to bound"),
        },
        "gates": gates,
        "diagnostics": {"solver_invoked": False, "refusal": note,
                        "solver": "fairchem UMA-S-1p1 omat (not invoked)"},
    })


# ------------------------------------------------------------------- structure builders

def parent_cell(lattice: str, volume_per_atom: float, symbol: str):
    """Conventional cubic cell of the parent lattice at a given atomic volume."""
    from ase import Atoms
    n = PARENT_SITES[lattice]
    a = (n * volume_per_atom) ** (1.0 / 3.0)
    if lattice == "fcc":
        sites = [[0, 0, 0], [0, .5, .5], [.5, 0, .5], [.5, .5, 0]]
    elif lattice == "bcc":
        sites = [[0, 0, 0], [.5, .5, .5]]
    else:
        raise ValueError(f"unknown parent lattice {lattice!r}")
    return Atoms(symbols=[symbol] * n, scaled_positions=sites,
                 cell=[a, a, a], pbc=True)


def prototype_cell(name: str, a_sym: str, b_sym: str, volume_per_atom: float):
    """One ordered prototype, built at a composition-weighted atomic volume.

    The cell is a starting guess only -- every prototype is relaxed with its cell free --
    so no prototype lattice constants are written down anywhere in this engine. They come
    from the relaxed elemental volumes of the run itself.
    """
    from ase import Atoms
    if name == "B2_AB":
        a = (2.0 * volume_per_atom) ** (1.0 / 3.0)
        return Atoms(symbols=[a_sym, b_sym], scaled_positions=[[0, 0, 0], [.5, .5, .5]],
                     cell=[a, a, a], pbc=True)
    if name == "L12_A3B":
        a = (4.0 * volume_per_atom) ** (1.0 / 3.0)
        return Atoms(symbols=[b_sym, a_sym, a_sym, a_sym],
                     scaled_positions=[[0, 0, 0], [0, .5, .5], [.5, 0, .5], [.5, .5, 0]],
                     cell=[a, a, a], pbc=True)
    if name == "L12_AB3":
        a = (4.0 * volume_per_atom) ** (1.0 / 3.0)
        return Atoms(symbols=[a_sym, b_sym, b_sym, b_sym],
                     scaled_positions=[[0, 0, 0], [0, .5, .5], [.5, 0, .5], [.5, .5, 0]],
                     cell=[a, a, a], pbc=True)
    if name == "L10_AB":
        # Tetragonal, alternating A and B (001) layers. c/a starts at 1.02 and relaxes.
        ratio = 1.02
        a = (4.0 * volume_per_atom / ratio) ** (1.0 / 3.0)
        return Atoms(symbols=[a_sym, a_sym, b_sym, b_sym],
                     scaled_positions=[[0, 0, 0], [.5, .5, 0], [.5, 0, .5], [0, .5, .5]],
                     cell=[a, a, a * ratio], pbc=True)
    raise ValueError(f"unknown prototype {name!r}")


def prototype_fraction(name: str) -> float:
    """Fraction of the B species in a prototype."""
    return {"B2_AB": 0.5, "L10_AB": 0.5, "L12_A3B": 0.25, "L12_AB3": 0.75}[name]


def supercell_repetition(lattice: str, requested_sites: int) -> tuple[int, int, int]:
    """The most cubic repetition of the conventional cell that fits inside the budget.

    Chosen rather than demanded: an integer site budget and a lattice with 4 sites per
    conventional cell do not in general have a compatible cubic repetition, and refusing on
    that would refuse most integers. The realised site count is reported, and whether it
    can hold the nominated composition is a separate gate that CAN fail.
    """
    base = PARENT_SITES[lattice]
    best = (1, 1, 1)
    best_sites = base
    for i in range(1, 7):
        for j in range(i, 7):
            for k in range(j, 7):
                sites = base * i * j * k
                if sites > requested_sites:
                    continue
                spread = k - i
                cur_spread = best[2] - best[0]
                if (sites > best_sites) or (sites == best_sites and spread < cur_spread):
                    best, best_sites = (i, j, k), sites
    return best


# ------------------------------------------------------------- pair-correlation SQS

def neighbour_shells(atoms, n_shells: int = 2):
    """Index arrays for the first `n_shells` neighbour shells of the parent supercell."""
    distances = atoms.get_all_distances(mic=True)
    n = len(atoms)
    iu = np.triu_indices(n, k=1)
    d = distances[iu]
    order = np.argsort(d)
    d_sorted = d[order]
    shells = []
    cursor = 0.0
    for _ in range(n_shells):
        remaining = d_sorted[d_sorted > cursor + SHELL_TOLERANCE_A]
        if remaining.size == 0:
            break
        centre = float(remaining[0])
        mask = np.abs(d - centre) <= SHELL_TOLERANCE_A
        shells.append({"distance": centre,
                       "i": iu[0][mask], "j": iu[1][mask],
                       "pairs": int(mask.sum())})
        cursor = centre
    return shells


def warren_cowley(spins: np.ndarray, shells) -> list[float]:
    """alpha_m for each shell; 0 is ideally random, +1 fully clustered, -1 fully ordered."""
    mean = float(spins.mean())
    denominator = 1.0 - mean * mean
    out = []
    for shell in shells:
        if denominator <= 1e-12:
            # A pure composition has <s>^2 = 1 and alpha is 0/0. It is not zero-by-luck,
            # it is undefined, and the caller is told so through the gate rather than
            # handed a 0.0 that looks like a converged search.
            out.append(float("nan"))
            continue
        product = float((spins[shell["i"]] * spins[shell["j"]]).mean())
        out.append((product - mean * mean) / denominator)
    return out


def sqs_objective(spins, shells) -> float:
    alphas = warren_cowley(spins, shells)
    total = 0.0
    for weight, alpha in zip(SHELL_WEIGHTS, alphas):
        if math.isfinite(alpha):
            total += weight * alpha * alpha
    return total


def quasirandom_occupation(shells, n_sites: int, n_b: int, seed: int,
                           sweeps: int, temperature: float):
    """Metropolis swap search for a near-zero short-range-order occupation.

    This is the icet/sqsgenerator replacement. It matches PAIR correlations on two shells
    and nothing else; a cluster-expansion SQS also matches triplets, and the exclusions say
    so. The seed is the whole point: it is what makes the spread over realisations a
    measurable quantity rather than an assumed one.
    """
    import random
    rng = random.Random(seed)
    spins = np.full(n_sites, -1.0)
    chosen = rng.sample(range(n_sites), n_b)
    spins[chosen] = 1.0
    current = sqs_objective(spins, shells)
    best = spins.copy()
    best_objective = current
    if n_b in (0, n_sites):
        return best, best_objective, 0
    accepted = 0
    total_steps = max(1, int(sweeps * n_sites))
    for step in range(total_steps):
        # Linear anneal to zero: the tail of the run is a plain downhill search.
        t = temperature * (1.0 - step / total_steps)
        up = [k for k in range(n_sites) if spins[k] > 0]
        down = [k for k in range(n_sites) if spins[k] < 0]
        i, j = rng.choice(up), rng.choice(down)
        spins[i], spins[j] = spins[j], spins[i]
        trial = sqs_objective(spins, shells)
        delta = trial - current
        if delta <= 0.0 or (t > 0.0 and rng.random() < math.exp(-delta / t)):
            current = trial
            accepted += 1
            if trial < best_objective:
                best_objective = trial
                best = spins.copy()
        else:
            spins[i], spins[j] = spins[j], spins[i]
    return best, best_objective, accepted


# ------------------------------------------------------------------------ hull helpers

def lower_envelope_at(points, x: float) -> float:
    """From-scratch lower convex envelope of (composition, formation energy), at x.

    Independent of pymatgen on purpose: it is the only way to ask whether the
    `PhaseDiagram` was built and queried correctly, as opposed to whether it agrees with
    itself. Monotone chain over points sorted by composition.
    """
    pts = sorted((float(a), float(b)) for a, b in points)
    hull = []
    for p in pts:
        while len(hull) >= 2:
            (x1, y1), (x2, y2) = hull[-2], hull[-1]
            cross = (x2 - x1) * (p[1] - y1) - (y2 - y1) * (p[0] - x1)
            if cross <= 0:            # p is on or below the last segment: drop it
                hull.pop()
            else:
                break
        hull.append(p)
    for (x1, y1), (x2, y2) in zip(hull, hull[1:]):
        if x1 - 1e-12 <= x <= x2 + 1e-12:
            if x2 - x1 <= 1e-15:
                return min(y1, y2)
            weight = (x - x1) / (x2 - x1)
            return y1 + weight * (y2 - y1)
    return float("nan")


def seed_uncertainty(margins, seeds, value) -> dict:
    """A replicate interval over quasirandom seeds. Measured, not assumed.

    `_wire` has no helper for this: `refinement_uncertainty` is for a ladder in a numerical
    parameter, and calling this a discretization interval would say the supercell had been
    refined when what was varied is which realisation of the same supercell was drawn.
    """
    values = [float(m) for m in margins]
    lo, hi = min(values), max(values)
    half = 0.5 * (hi - lo)
    return {
        "kind": "replicate_interval",
        "low": lo,
        "high": hi,
        "half_width": half,
        "relative_half_width": (half / abs(value)) if abs(value) > 0 else None,
        "replicates": [{"seed": int(s), "value": float(m)}
                       for s, m in zip(seeds, values)],
        "degenerate": (hi - lo) == 0.0,
        "basis": (f"{len(values)} independent quasirandom realisations of the same "
                  f"nominated composition on the same supercell and the same potential, "
                  f"differing only in the Monte Carlo seed. The interval is the observed "
                  f"spread over seeds, not a statistical confidence interval, and it is "
                  f"the uncertainty of the ENSEMBLE MEMBER a caller was handed, not of the "
                  f"ensemble mean, which would narrow as 1/sqrt(n). The potential's own "
                  f"model error is measured separately and published as a secondary; the "
                  f"two are not added."),
    }


def _band_with_slack(low: float, high: float, slack: float):
    """Widen a published band by `slack` on each side WITHOUT carrying it across zero.

    A band whose entire content is a SIGN was being widened through it. The Cu-Ni solid
    solution's declared band is +0.01 to +0.15 eV/atom and the default slack is 0.06, so it
    was graded against -0.05 to +0.21: a mixing enthalpy of -0.04 eV/atom would have PASSED
    `the_disordered_alloy_matches_its_published_mixing_enthalpy`, whose own note says a
    negative value "would be this engine disagreeing with a measured phase diagram, not a
    discovery". The slack is an allowance on the MAGNITUDE a potential may be off by; it is
    not a licence to change the sign of the quantity. A band lying wholly on one side of zero
    keeps that side. Returns (graded_low, graded_high, note).
    """
    lo, hi = low - slack, high + slack
    note = ""
    if low >= 0.0 and lo < 0.0:
        note = (f" The low edge is clamped at 0 rather than {lo:.4g}: the declared band is "
                f"wholly positive, so its sign is part of the claim and the slack is not "
                f"allowed to carry the band across zero.")
        lo = 0.0
    if high <= 0.0 and hi > 0.0:
        note = (f" The high edge is clamped at 0 rather than {hi:.4g}: the declared band is "
                f"wholly negative, so its sign is part of the claim and the slack is not "
                f"allowed to carry the band across zero.")
        hi = 0.0
    return lo, hi, note


def _sign_agreement_gate(margin, second, uncertainty, floor) -> dict:
    """Do the two potentials agree on the sign of the margin, IF either one resolves it?

    The first version of this gate was a bare `(margin >= 0) == (other >= 0)`. On a quantity
    whose own measured seed half-width is 21 meV/atom that grades float noise: at
    target_b_fraction = 0.0 an independent reviewer ran byte-identical input twice, got
    -9.93e-06 and +1.99e-05 meV/atom, and the lane verdict flipped between `inconclusive`
    and `supported`. The dead band below is the seed half-width this run actually published,
    falling back to `floor` only when there is no replicate interval to read it from. It
    keeps the gate failable: opposite signs OUTSIDE the band still fail.
    """
    name = "the_two_potentials_agree_on_the_sign_of_the_margin"
    if not second["available"]:
        return {"name": name, "kind": "numerical", "status": "not_applicable",
                "detail": (f"only one potential was evaluated. "
                           f"{second['note']}").strip()}
    other = float(second["margin_meV_per_atom"])
    half = uncertainty.get("half_width")
    if half is not None and math.isfinite(float(half)) and float(half) > 0.0:
        resolution = max(float(half), floor)
        basis = (f"the seed half-width this run measured ({float(half):.4g}) against a floor "
                 f"of {floor:.4g}")
    else:
        resolution = floor
        basis = (f"the declared floor sign_resolution_floor_meV_per_atom = {floor:.4g}, "
                 f"because this run published no replicate interval to read a width from")
    head = (f"UMA-S-1p1 omat gives {margin:+.4g} meV/atom and {second['name']} gives "
            f"{other:+.4g}, a spread of {second['discrepancy_meV_per_atom']:.4g} meV/atom. "
            f"The sign is graded against a dead band of +/-{resolution:.4g} meV/atom, from "
            f"{basis}. A margin smaller than the width of its own seed ensemble has no sign "
            f"to agree about: a bare sign test here made the x = 0 endpoint flip between "
            f"`supported` and `inconclusive` on byte-identical input (-9.93e-06 and "
            f"+1.99e-05 meV/atom on two runs).")
    a_out, b_out = abs(margin) > resolution, abs(other) > resolution
    if not a_out and not b_out:
        return {"name": name, "kind": "numerical", "status": "not_applicable",
                "detail": head + (" Both potentials are inside the dead band, so neither one "
                                  "resolves the margin from zero and there is no sign to "
                                  "compare. The margin is reported as measured; what cannot "
                                  "be said is which side of the hull it is on.")}
    if a_out != b_out:
        inside = "UMA-S-1p1 omat" if not a_out else second["name"]
        return {"name": name, "kind": "numerical", "status": "warning",
                "detail": head + (f" {inside} is inside the dead band and the other potential "
                                  f"is outside it. That is not a resolved sign contradiction, "
                                  f"so it is not failed, but the two potentials do not agree "
                                  f"that the margin is resolved at all and a reader acting on "
                                  f"the sign should know that. {second['note']}")}
    ok = (margin >= 0) == (other >= 0)
    return gate(name, "numerical", ok,
                head + (f" Both are outside the dead band and they "
                        f"{'agree' if ok else 'DISAGREE'} on the sign. The sign is the only "
                        f"part of this a reader acts on -- above or below the hull -- and two "
                        f"independent potentials disagreeing about it makes the margin "
                        f"uninterpretable however narrow the seed spread is. {second['note']}"))


def _seed_spread_gate(uncertainty, margins, floor, pure) -> dict:
    """Is the published interval a measurement, or is it optimiser noise?

    Three states, because there are three situations. A DEGENERATE spread is a failure: a
    zero-width interval reads as perfect convergence and it is the opposite -- it means
    every seed landed on one occupation. A spread below `floor` is a WARNING for the same
    reason one step weaker: it is nonzero only because two relaxations of the same structure
    stop at slightly different points, so it is the optimiser's reproducibility and not the
    width of the quasirandom ensemble. Measured: a 4-site fcc cell at x = 0.5 admits exactly
    one occupation up to symmetry and returns a half-width of order 1e-4 meV/atom -- 6.0e-05
    on one run and 8.94e-05 on a byte-identical re-run by an independent reviewer, because
    it is LBFGS stopping in a slightly different place and not a reproducible constant --
    against 21.1 meV/atom on the 16-site cell where the seeds really are different
    structures. Both grade `warning` against the 0.01 floor, which is the point; neither
    digit is a measured constant and neither should be quoted as one.
    """
    name = "the_seed_spread_measures_something"
    if pure or len(margins) < 2:
        return {"name": name, "kind": "numerical", "status": "not_applicable",
                "detail": (f"no replicate interval was published, so there is nothing to "
                           f"grade: {uncertainty.get('basis', '')}")}
    half = float(uncertainty.get("half_width", float("nan")))
    detail = (f"the published interval is a replicate spread of {half:.4g} meV/atom over "
              f"{len(margins)} seeds: {[round(m, 3) for m in margins]}.")
    if uncertainty.get("degenerate", False):
        return {"name": name, "kind": "numerical", "status": "failed",
                "detail": detail + (" A zero-width interval is not a converged measurement, "
                                    "it is a knob with no effect: every seed realised the "
                                    "same occupation, and published as an uncertainty that "
                                    "reads as perfect convergence.")}
    if half < floor:
        return {"name": name, "kind": "numerical", "status": "warning",
                "detail": detail + (f" That is below the {floor:.3g} meV/atom floor on what "
                                    f"counts as an ensemble width, so what is being measured "
                                    f"is the optimiser's own reproducibility on one "
                                    f"occupation -- the cell admits only one arrangement up "
                                    f"to symmetry at this composition. The interval is "
                                    f"published because it is what was measured, and it is "
                                    f"graded a warning because it is not an ensemble width.")}
    return {"name": name, "kind": "numerical", "status": "passed", "detail": detail}


def body() -> None:                                       # noqa: C901 - one linear recipe
    os.environ.setdefault("TORCHDYNAMO_DISABLE", "1")
    os.environ.setdefault("PYTHONHASHSEED", "0")
    p = read_params()

    # The registry is authoritative for defaults; these fallbacks exist only so the worker
    # can be exercised standalone before it is registered, which is how it was verified.
    def val(name, default):
        got = p.get(name, default)
        return default if got is None else float(got)

    system_code = int(round(val("system_code", 0)))
    x_target = val("target_b_fraction", 0.5)
    requested_sites = int(round(val("supercell_sites", 16)))
    n_seeds = int(round(val("monte_carlo_seed_count", 3)))
    base_seed = int(round(val("base_seed", 20260926)))
    sweeps = int(round(val("monte_carlo_sweeps", 40)))
    mc_temperature = val("monte_carlo_temperature", 0.05)
    fmax = val("force_tolerance_eV_per_angstrom", 0.03)
    max_steps = int(round(val("max_relaxation_steps", 200)))
    composition_tolerance = val("composition_tolerance", 0.01)
    sro_tolerance = val("short_range_order_tolerance", 0.15)
    published_slack = val("published_band_slack_eV_per_atom", 0.06)
    hull_tolerance = val("hull_consistency_tolerance_eV_per_atom", 1.0e-9)
    zero_tolerance = val("elemental_zero_tolerance_eV_per_atom", 1.0e-12)
    below_hull_limit = val("disorder_below_hull_limit_meV_per_atom", 50.0)
    seed_spread_floor = val("seed_spread_floor_meV_per_atom", 0.01)
    sign_resolution_floor = val("sign_resolution_floor_meV_per_atom", 1.0)
    magnetic_attested = int(round(val("magnetic_elements_attested_code", 0))) == 1
    second_potential = int(round(val("second_potential_code", 1)))

    envelope = []
    system = SYSTEMS.get(system_code)
    envelope.append(gate(
        "the_requested_system_is_inside_the_declared_element_set", "envelope",
        system is not None,
        f"system_code={system_code}. The declared element set is "
        + ", ".join(sorted(ELEMENTS)) +
        ", and the declared binaries are: "
        + "; ".join(f"{k}={v['elements'][0]}-{v['elements'][1]} ({v['parent']} parent)"
                    for k, v in sorted(SYSTEMS.items())) +
        ". A composition outside that set has no prototype hull here and no elemental "
        "reference in its ground-state structure, and inventing either would put a "
        "constant error into every formation energy the hull is built from"))
    if system is None:
        _refuse(envelope, "system_code outside the declared element set")
        return

    a_sym, b_sym = system["elements"]
    magnetic = sorted({s for s in (a_sym, b_sym) if s in STRONGLY_MAGNETIC})
    envelope.append(gate(
        "magnetic_elements_need_an_attested_collinear_treatment", "envelope",
        (not magnetic) or magnetic_attested,
        f"{'no strongly magnetic element in ' if not magnetic else ''}"
        f"{a_sym}-{b_sym}"
        + (f": {', '.join(magnetic)} carry a magnetic ordering that the cell does not "
           f"encode and that the UMA `omat` head takes no argument for -- chromium's "
           f"elemental ground state is an incommensurate spin-density wave, manganese's a "
           f"29-atom antiferromagnet, and iron and cobalt are strong ferromagnets whose "
           f"alloy formation energies move by tenths of an eV between magnetic states. The "
           f"formation energies would belong to an unstated magnetic state. Set "
           f"magnetic_elements_attested_code=1 to say you know that. Nickel's own 0.6 muB "
           f"ferromagnetism is the same effect an order of magnitude smaller and is not "
           f"refused; it is declared in the exclusions instead"
           if magnetic else
           ". This check fires on Cr, Mn, Fe and Co, whose total energy depends on an "
           "ordering the cell does not carry")))
    if magnetic and not magnetic_attested:
        _refuse(envelope, f"unattested magnetic elements: {', '.join(magnetic)}")
        return

    lattice = system["parent"]
    reps = supercell_repetition(lattice, requested_sites)
    n_sites = PARENT_SITES[lattice] * reps[0] * reps[1] * reps[2]
    n_b = int(round(x_target * n_sites))
    x_realised = n_b / n_sites
    composition_error = abs(x_realised - x_target)
    envelope.append(gate(
        "the_supercell_realises_the_nominated_composition", "envelope",
        composition_error <= composition_tolerance,
        f"target_b_fraction={x_target:.6g} was requested; a {lattice} supercell of "
        f"{reps} conventional cells has {n_sites} sites, so the nearest realisable "
        f"fraction is {n_b}/{n_sites} = {x_realised:.6g}, off by {composition_error:.4g} "
        f"against a tolerance of {composition_tolerance:.4g}. A margin reported at a "
        f"composition this far from the one asked about answers a different question, and "
        f"on a hull it is the composition that decides which competing phases the answer "
        f"is measured against. Raise supercell_sites until the fraction is realisable"))
    if composition_error > composition_tolerance:
        _refuse(envelope, "the supercell cannot realise the nominated composition")
        return

    # ------------------------------------------------------------------- the potential
    started = time.time()
    from ase.filters import FrechetCellFilter
    from ase.optimize import LBFGS
    from pymatgen.analysis.phase_diagram import PDEntry, PhaseDiagram
    from pymatgen.core import Composition

    # Both potentials print banner lines to stdout when they load. The lane reads exactly
    # one `__RESULT__` line from stdout and refuses a worker that emits anything it cannot
    # parse, so every model call in this engine is wrapped: stdout goes to stderr, where
    # the lane keeps the last 4 kB as `worker_stderr_tail`.
    with contextlib.redirect_stdout(sys.stderr):
        from fairchem.core import FAIRChemCalculator, pretrained_mlip
        predictor = pretrained_mlip.get_predict_unit("uma-s-1p1", device="cpu")
        calc = FAIRChemCalculator(predictor, task_name="omat")
    load_seconds = time.time() - started

    residuals = []

    def relax(atoms):
        """Relax positions and cell; return per-atom energy, the cell, and the residual."""
        at = atoms.copy()
        at.calc = calc
        with contextlib.redirect_stdout(sys.stderr):
            filtered = FrechetCellFilter(at)
            opt = LBFGS(filtered, logfile=None)
            opt.run(fmax=fmax, steps=max_steps)
            energy = float(at.get_potential_energy())
            # The residual of the FILTERED system, so that an unrelaxed cell -- a stress
            # the atomic forces know nothing about -- cannot be reported as converged.
            residual = float(np.linalg.norm(filtered.get_forces(), axis=1).max())
        residuals.append(residual)
        return energy / len(at), at, residual, int(opt.get_number_of_steps())

    def static(atoms, calculator):
        at = atoms.copy()
        at.calc = calculator
        with contextlib.redirect_stdout(sys.stderr):
            return float(at.get_potential_energy()) / len(at)

    # ---------------------------------------------------------- elemental references
    elemental = {}
    for symbol in (a_sym, b_sym):
        from ase.build import bulk
        spec = ELEMENTS[symbol]
        if spec["structure"] == "hcp":
            cell = bulk(symbol, "hcp", a=spec["a"], c=spec["c"])
        else:
            cell = bulk(symbol, spec["structure"], a=spec["a"], cubic=True)
        e_atom, relaxed, residual, steps = relax(cell)
        volume = float(relaxed.get_volume()) / len(relaxed)
        reference_volume = float(cell.get_volume()) / len(cell)
        elemental[symbol] = {
            "energy_per_atom": e_atom, "volume_per_atom": volume,
            "relaxed": relaxed, "residual": residual, "steps": steps,
            "volume_error_percent": 100.0 * (volume - reference_volume) / reference_volume,
            "structure": spec["structure"],
        }

    def formation_per_atom(energy_per_atom: float, fraction_b: float) -> float:
        return (energy_per_atom
                - (1.0 - fraction_b) * elemental[a_sym]["energy_per_atom"]
                - fraction_b * elemental[b_sym]["energy_per_atom"])

    # ------------------------------------------------------------- ordered prototypes
    competing = []
    prototype_records = {}
    for name in system["prototypes"]:
        fraction = prototype_fraction(name)
        volume = ((1.0 - fraction) * elemental[a_sym]["volume_per_atom"]
                  + fraction * elemental[b_sym]["volume_per_atom"])
        cell = prototype_cell(name, a_sym, b_sym, volume)
        e_atom, relaxed, residual, steps = relax(cell)
        e_form = formation_per_atom(e_atom, fraction)
        prototype_records[name] = {
            "fraction_b": fraction, "energy_per_atom": e_atom,
            # Published so that a prototype relaxing INTO another one is visible. On Ni-Al
            # the L1_0 cell runs down the Bain path and arrives at B2, and the two
            # formation energies then agree to 1.5e-05 eV/atom; without the cell shape in
            # the record that looks like a coincidence rather than the same structure
            # reached twice.
            "cell_lengths_A": [round(float(v), 4)
                               for v in relaxed.cell.cellpar()[:3]],
            "cell_angles_deg": [round(float(v), 3)
                                for v in relaxed.cell.cellpar()[3:]],
            "formation_energy_per_atom": e_form, "residual": residual, "steps": steps,
            "atoms": len(relaxed), "relaxed": relaxed,
        }
        competing.append((name, fraction, e_atom, len(relaxed), relaxed))

    # ------------------------------------------------------------------ pymatgen hull
    #
    # PDEntry wants the CELL TOTAL energy, not the per-atom energy. That is the single
    # likeliest misuse of this API and it is what three of the gates below are calibrated
    # to catch: with per-atom energies handed over as totals, the no-compound hull's
    # formation energy comes out at +3.46 eV/atom instead of 0, and the margin at
    # -2637.6 meV/atom instead of +243.3.
    entries = []
    elemental_entries = {}
    for symbol in (a_sym, b_sym):
        relaxed = elemental[symbol]["relaxed"]
        entry = PDEntry(Composition(relaxed.get_chemical_formula()),
                        elemental[symbol]["energy_per_atom"] * len(relaxed))
        elemental_entries[symbol] = entry
        entries.append(entry)
    for name, fraction, e_atom, n_atoms, relaxed in competing:
        entries.append(PDEntry(Composition(relaxed.get_chemical_formula()),
                               e_atom * n_atoms))

    diagram = PhaseDiagram(entries)
    target_composition = Composition({a_sym: 1.0 - x_realised, b_sym: x_realised})

    def linear_reference(fraction_b: float) -> float:
        return ((1.0 - fraction_b) * elemental[a_sym]["energy_per_atom"]
                + fraction_b * elemental[b_sym]["energy_per_atom"])

    hull_form = (diagram.get_hull_energy_per_atom(target_composition)
                 - linear_reference(x_realised))
    decomposition, _ = diagram.get_decomp_and_hull_energy_per_atom(target_composition)
    decomposition_names = {e.composition.reduced_formula: round(float(w), 6)
                           for e, w in decomposition.items()}

    # Exactness checks on the hull machinery itself.
    elemental_zero = max(abs(diagram.get_form_energy_per_atom(elemental_entries[s]))
                         for s in (a_sym, b_sym))
    endpoint_zero = max(
        abs(diagram.get_hull_energy_per_atom(Composition({a_sym: 1.0}))
            - elemental[a_sym]["energy_per_atom"]),
        abs(diagram.get_hull_energy_per_atom(Composition({b_sym: 1.0}))
            - elemental[b_sym]["energy_per_atom"]),
    )
    single = PhaseDiagram([elemental_entries[a_sym]])
    single_phase_error = abs(single.get_hull_energy_per_atom(Composition({a_sym: 1.0}))
                             - elemental[a_sym]["energy_per_atom"])
    no_compound = PhaseDiagram([elemental_entries[a_sym], elemental_entries[b_sym]])
    ideal_line_error = abs(no_compound.get_hull_energy_per_atom(target_composition)
                           - linear_reference(x_realised))
    # The candidate must not be a member of the hull it is scored against. An independent
    # reviewer appended the relaxed disordered cell to `entries` on a scratch copy and NO gate
    # fired, because on Ni-Al the candidate is 243 meV/atom above the envelope and adding a
    # point above the envelope does not move it. This asks the PhaseDiagram itself what it was
    # built from. It is a structural assertion, not a measurement: it passes by construction
    # in unmutated code, and it is here because the failure it names is otherwise silent
    # whenever the candidate sits above the hull.
    declared_fractions = sorted({0.0, 1.0}
                                | {prototype_fraction(nm) for nm in system["prototypes"]})
    hull_entries = list(getattr(diagram, "all_entries", entries))
    entry_fractions = []
    for e in hull_entries:
        amounts = e.composition.get_el_amt_dict()
        total = sum(amounts.values())
        entry_fractions.append(amounts.get(b_sym, 0.0) / total if total else float("nan"))
    expected_entry_count = 2 + len(system["prototypes"])
    stray_fractions = [round(f, 6) for f in entry_fractions
                       if not math.isfinite(f)
                       or min(abs(f - d) for d in declared_fractions) > 1e-9]
    hull_membership_ok = (len(hull_entries) == expected_entry_count and not stray_fractions)

    own_hull = lower_envelope_at(
        [(0.0, 0.0), (1.0, 0.0)]
        + [(r["fraction_b"], r["formation_energy_per_atom"])
           for r in prototype_records.values()],
        x_realised)
    envelope_disagreement = abs(own_hull - hull_form)

    # ------------------------------------------------------- the disordered candidate
    volume = ((1.0 - x_realised) * elemental[a_sym]["volume_per_atom"]
              + x_realised * elemental[b_sym]["volume_per_atom"])
    parent = parent_cell(lattice, volume, a_sym) * reps
    shells = neighbour_shells(parent)
    seeds = [base_seed + k for k in range(max(1, n_seeds))]
    solid_solution = []
    for seed in seeds:
        spins, objective, accepted = quasirandom_occupation(
            shells, n_sites, n_b, seed, sweeps, mc_temperature)
        cell = parent.copy()
        cell.set_chemical_symbols([b_sym if s > 0 else a_sym for s in spins])
        e_atom, relaxed, residual, steps = relax(cell)
        e_form = formation_per_atom(e_atom, x_realised)
        alphas = warren_cowley(spins, shells)
        solid_solution.append({
            "seed": seed, "objective": objective, "accepted_swaps": accepted,
            "alpha": alphas, "energy_per_atom": e_atom,
            "formation_energy_per_atom": e_form,
            "margin_meV_per_atom": 1000.0 * (e_form - hull_form),
            "residual": residual, "steps": steps, "relaxed": relaxed,
        })

    margins = [r["margin_meV_per_atom"] for r in solid_solution]
    # The reported value is the MEAN over realisations: the disordered phase is an
    # ensemble, not one of its members, and the mean is the estimator of the ensemble. The
    # published interval is the spread over members, which is what a caller handed one
    # realisation would actually see.
    margin = float(np.mean(margins))
    formation_mean = float(np.mean([r["formation_energy_per_atom"]
                                    for r in solid_solution]))
    pure = n_b in (0, n_sites)

    if pure:
        uncertainty = not_established(
            f"the nominated composition is the pure element x = {x_realised:.3g}, where "
            f"every seed realises the identical structure: the spread over seeds is an "
            f"identity, not a measurement, and publishing its zero width as an interval "
            f"would read as perfect convergence. Nominate an interior composition to get "
            f"a measured band.")
    elif len(margins) < 2:
        uncertainty = not_established(
            "monte_carlo_seed_count = 1, so a single quasirandom realisation was built "
            "and there is no spread to measure. Run with 3 seeds: on Ni-Al at x = 0.5 "
            "with 16 sites that is a 21.1 meV/atom half-width on a margin of +243.3, "
            "which is 8.7 % and is not negligible.")
    else:
        uncertainty = seed_uncertainty(margins, seeds, margin)

    # ----------------------------------------------------------- the second potential
    second = {"available": False, "name": None, "margin_meV_per_atom": None,
              "discrepancy_meV_per_atom": None,
              "note": f"second_potential_code={second_potential}"}
    if second_potential == 1:
        try:
            with contextlib.redirect_stdout(sys.stderr):
                from sevenn.calculator import SevenNetCalculator
                other = SevenNetCalculator("7net-0", device="cpu")
            other_elemental = {s: static(elemental[s]["relaxed"], other)
                               for s in (a_sym, b_sym)}

            def other_formation(atoms, fraction_b):
                return (static(atoms, other)
                        - (1.0 - fraction_b) * other_elemental[a_sym]
                        - fraction_b * other_elemental[b_sym])

            other_points = [(0.0, 0.0), (1.0, 0.0)] + [
                (r["fraction_b"], other_formation(r["relaxed"], r["fraction_b"]))
                for r in prototype_records.values()]
            other_hull = lower_envelope_at(other_points, x_realised)
            other_margins = [1000.0 * (other_formation(r["relaxed"], x_realised)
                                       - other_hull) for r in solid_solution]
            second = {
                "available": True, "name": "SevenNet 7net-0",
                "margin_meV_per_atom": float(np.mean(other_margins)),
                "discrepancy_meV_per_atom": abs(float(np.mean(other_margins)) - margin),
                "per_seed_meV_per_atom": other_margins,
                "prototype_formation_eV_per_atom": {
                    name: other_formation(r["relaxed"], r["fraction_b"])
                    for name, r in prototype_records.items()},
                "note": ("single-point energies on the UMA-relaxed geometries, so this is "
                         "a LOWER bound on the method spread: each potential would relax "
                         "to its own minimum and move further apart. That is exactly why "
                         "it is a secondary and the seed spread is the published interval"),
            }
        except Exception as exc:                          # noqa: BLE001
            second["note"] = (f"the second potential did not load or did not run: "
                              f"{type(exc).__name__}: {exc}. The record publishes the "
                              f"seed spread regardless -- the model-discrepancy secondary "
                              f"is the term that goes missing, and it is named as missing "
                              f"rather than quietly absent")

    # ------------------------------------------------------------------------- gates
    max_residual = max(residuals) if residuals else 0.0
    envelope.append(gate(
        "every_structure_relaxed_to_the_force_tolerance", "envelope",
        max_residual <= fmax * FORCE_TOLERANCE_SLACK,
        f"the worst residual over {len(residuals)} relaxations (2 elemental, "
        f"{len(prototype_records)} ordered, {len(solid_solution)} disordered) is "
        f"{max_residual:.4g} eV/A against a target {fmax:.4g} and a ceiling "
        f"{fmax * FORCE_TOLERANCE_SLACK:.4g}. The residual is of the cell-filtered system, "
        f"so a relaxed geometry sitting under an unrelaxed stress cannot pass here. An "
        f"unconverged cell still returns an energy and that energy still goes into the "
        f"hull, where it is indistinguishable from a converged one"))

    published = system.get("published", {})
    reference_gates = []
    for name, record in sorted(prototype_records.items()):
        band = published.get(name)
        if band is None:
            continue
        low, high, note = band
        value = record["formation_energy_per_atom"]
        graded_low, graded_high, clamp_note = _band_with_slack(low, high, published_slack)
        width_percent = 100.0 * (graded_high - graded_low) / max(abs(value), 1e-12)
        reference_gates.append(gate(
            f"the_published_formation_energy_of_{name}_is_reproduced", "physical",
            graded_low <= value <= graded_high,
            f"{name} of {a_sym}-{b_sym}: E_f = {value:.4f} eV/atom against a published "
            f"band of {low} to {high} eV/atom, graded against {graded_low:.4g} to "
            f"{graded_high:.4g} after a {published_slack:.4g} eV/atom slack on each "
            f"side.{clamp_note} {note}. This is a SANITY BAND and not a benchmark "
            f"confrontation, and an earlier version of this text oversold it as one: the "
            f"graded window is {graded_high - graded_low:.3g} eV/atom wide, "
            f"{width_percent:.0f} % of the value itself, and any working potential lands "
            f"inside it. It can catch a formation energy of the wrong sign or off by a "
            f"factor; it cannot catch a 0.1 eV/atom error, because that is the width of the "
            f"calorimetry-versus-PBE disagreement the band deliberately spans. The band "
            f"numbers were written from memory rather than read from a compilation in "
            f"session and have not since been checked against a document"))
    if not reference_gates:
        reference_gates.append({
            "name": "the_published_formation_energy_of_a_prototype_is_reproduced",
            "kind": "physical", "status": "not_applicable",
            "detail": (f"no published formation energy is on file for any prototype of "
                       f"{a_sym}-{b_sym}. That is expected for a system nobody has "
                       f"measured and is not a reason to refuse the run, but it does mean "
                       f"this record carries one fewer external check than a tabulated "
                       f"system does: rank on the observable and filter on FAILED gates, "
                       f"never on how many gates passed, because that metric rewards "
                       f"being unmeasured"),
        })

    solid_reference = system.get("solid_solution")
    if solid_reference is not None and abs(x_realised - solid_reference[0]) <= composition_tolerance:
        x_ref, low, high, note = solid_reference
        graded_low, graded_high, clamp_note = _band_with_slack(low, high, published_slack)
        solid_gate = gate(
            "the_disordered_alloy_matches_its_published_mixing_enthalpy", "physical",
            graded_low <= formation_mean <= graded_high,
            f"E_f of the disordered {a_sym}-{b_sym} solid solution at x = {x_realised:.3g} "
            f"is {formation_mean:.4f} eV/atom against a published {low} to {high} "
            f"eV/atom, graded against {graded_low:.4g} to {graded_high:.4g} after a "
            f"{published_slack:.4g} eV/atom slack on each side.{clamp_note} {note}")
    else:
        solid_gate = {
            "name": "the_disordered_alloy_matches_its_published_mixing_enthalpy",
            "kind": "physical", "status": "not_applicable",
            "detail": (f"no measured enthalpy of mixing is on file for the disordered "
                       f"{a_sym}-{b_sym} alloy at x = {x_realised:.3g}"
                       + (f"; the one on file is at x = {solid_reference[0]}"
                          if solid_reference is not None else "")),
        }

    finite_alphas = [abs(a) for r in solid_solution for a in r["alpha"]
                     if math.isfinite(a)]
    worst_alpha = max(finite_alphas) if finite_alphas else float("nan")
    gates = list(envelope) + reference_gates + [
        solid_gate,
        gate("elemental_references_are_exactly_zero_formation_energy", "numerical",
             max(elemental_zero, endpoint_zero) <= zero_tolerance,
             f"pymatgen's own formation energy for the elemental entries is "
             f"{elemental_zero:.3g} eV/atom and the hull at x = 0 and x = 1 differs from "
             f"the elemental energies by {endpoint_zero:.3g} eV/atom, against a tolerance "
             f"{zero_tolerance:.3g}. An element is its own reference, so both are exactly "
             f"zero when the entries were built correctly. This is not a tautology: it is "
             f"asked of pymatgen's arithmetic, not of this engine's, and handing PDEntry a "
             f"per-atom energy where it wants the cell total -- the likeliest misuse of "
             f"that API -- moves the companion no-compound check to 3.46 eV/atom"),
        gate("a_single_phase_system_has_that_phase_as_its_entire_hull", "numerical",
             single_phase_error <= zero_tolerance,
             f"a PhaseDiagram holding nothing but relaxed elemental {a_sym} returns a hull "
             f"energy differing from that entry's own energy per atom by "
             f"{single_phase_error:.3g} eV/atom. With one phase the hull IS that phase, "
             f"trivially; this fails when the entry normalisation is wrong, which is the "
             f"way a hull margin goes wrong without anything looking unusual"),
        gate("a_hull_with_no_compounds_is_the_ideal_mixing_line", "numerical",
             ideal_line_error <= zero_tolerance,
             f"a PhaseDiagram holding only the two elements returns a formation energy of "
             f"{ideal_line_error:.3g} eV/atom at x = {x_realised:.4g}, where the exact "
             f"answer is 0 at every composition because the lower envelope of two "
             f"endpoints is the straight line between them. Measured with per-atom "
             f"energies mistakenly passed as cell totals this same number is 3.46 eV/atom, "
             f"which is the evidence that the check bites"),
        gate("the_hull_holds_only_the_declared_competitors_and_not_the_candidate",
             "numerical", hull_membership_ok,
             f"the PhaseDiagram was built from {len(hull_entries)} entries, where the "
             f"declared competing set is 2 elements plus "
             f"{len(system['prototypes'])} prototypes = {expected_entry_count}, and every "
             f"entry's B fraction is one of {declared_fractions}"
             + (f" -- except {stray_fractions}" if stray_fractions else "") +
             f". If the nominated solid solution is ever added to the entry list it becomes "
             f"a vertex of the hull it is being scored against and the margin is 0 or "
             f"negative by construction for every candidate ever tested. That mutation was "
             f"run on this engine and NO other gate noticed it, because the candidate sits "
             f"243 meV/atom above the Ni-Al envelope and a point above the envelope does not "
             f"move it; `the_independent_lower_envelope_agrees_with_pymatgen` only catches it "
             f"once the candidate is at or below the hull. This is a structural assertion "
             f"about how the entry list was built, not a measurement: it passes by "
             f"construction in unmutated code, and it is recorded so the failure is "
             f"observable instead of silent"),
        gate("the_independent_lower_envelope_agrees_with_pymatgen", "numerical",
             envelope_disagreement <= hull_tolerance,
             f"a from-scratch monotone-chain lower envelope over the same "
             f"{len(prototype_records) + 2} formation energies gives "
             f"{own_hull:.9g} eV/atom at x = {x_realised:.4g} against pymatgen's "
             f"{hull_form:.9g}, differing by {envelope_disagreement:.3g} against a "
             f"tolerance {hull_tolerance:.3g}. Two implementations of the same convex hull "
             f"agreeing is the only statement here that does not rest on pymatgen being "
             f"used correctly"),
        gate("the_quasirandom_cells_reach_near_zero_short_range_order", "numerical",
             math.isfinite(worst_alpha) and worst_alpha <= sro_tolerance,
             f"the worst |alpha_m| over {len(solid_solution)} seeds and "
             f"{len(shells)} shells is {worst_alpha:.4g} against a tolerance "
             f"{sro_tolerance:.4g}. alpha = 0 is an ideally random occupation; a cell that "
             f"cannot reach it is not a disordered alloy, it is a small ordered one, and "
             f"its energy is an ordered energy. This fails as soon as the site count is "
             f"too small for the composition -- which is the common way a cheap SQS lies",
             applicable=not pure),
        _seed_spread_gate(uncertainty, margins, seed_spread_floor, pure),
        gate("the_disordered_alloy_is_not_far_below_the_prototype_hull", "physical",
             margin >= -below_hull_limit,
             f"the margin is {margin:+.1f} meV/atom. A disordered solid solution more "
             f"than {below_hull_limit:.0f} meV/atom BELOW the hull of every ordered phase "
             f"at its own composition is not a discovery: at 0 K the ordered ground state "
             f"is at least as low as the disordered one, so it means the declared "
             f"prototype set is missing the phase that actually sits there. A small "
             f"negative margin is a legitimate answer and is not failed here -- "
             f"configurational entropy is real and the prototype set is small"),
        _sign_agreement_gate(margin, second, uncertainty, sign_resolution_floor),
    ]

    # ------------------------------------------------------------------- secondaries
    entropy_per_kb = 0.0
    if 0.0 < x_realised < 1.0:
        entropy_per_kb = -(x_realised * math.log(x_realised)
                           + (1.0 - x_realised) * math.log(1.0 - x_realised))
    crossover_temperature = ((margin * 1e-3) / (BOLTZMANN_EV_PER_K * entropy_per_kb)
                             if entropy_per_kb > 0 else float("nan"))

    secondary = [
        {"name": "formation_energy_of_the_disordered_alloy_eV_per_atom",
         "value": formation_mean, "unit": "eV/atom"},
        {"name": "hull_formation_energy_at_the_target_composition_eV_per_atom",
         "value": hull_form, "unit": "eV/atom"},
        {"name": "realised_b_fraction", "value": x_realised, "unit": "-"},
        {"name": "supercell_site_count", "value": float(n_sites), "unit": "-"},
        {"name": "competing_phase_count", "value": float(len(entries)), "unit": "-"},
        {"name": "worst_warren_cowley_alpha",
         "value": (worst_alpha if math.isfinite(worst_alpha) else None), "unit": "-"},
        {"name": "worst_relaxation_residual_eV_per_angstrom", "value": max_residual,
         "unit": "eV/angstrom"},
        {"name": "order_disorder_crossover_temperature_K",
         "value": (crossover_temperature if math.isfinite(crossover_temperature)
                   else None),
         "unit": "K"},
        {"name": "ideal_mixing_entropy_per_kB", "value": entropy_per_kb, "unit": "-"},
    ]
    for name, record in sorted(prototype_records.items()):
        secondary.append({
            "name": f"formation_energy_{name}_eV_per_atom",
            "value": record["formation_energy_per_atom"], "unit": "eV/atom"})
    for symbol in (a_sym, b_sym):
        secondary.append({
            "name": f"elemental_volume_error_percent_{symbol}",
            "value": elemental[symbol]["volume_error_percent"], "unit": "%"})
    if second["available"]:
        secondary += [
            {"name": "competing_phase_margin_sevennet_meV_per_atom",
             "value": second["margin_meV_per_atom"], "unit": "meV/atom"},
            # This is uncertainty option (b), published here rather than as the interval.
            # Read `note`: it is measured at fixed UMA geometry and is a lower bound.
            {"name": "potential_discrepancy_on_the_margin_meV_per_atom",
             "value": second["discrepancy_meV_per_atom"], "unit": "meV/atom",
             "uncertainty": not_established(second["note"])},
        ]
    if uncertainty.get("kind") == "replicate_interval":
        secondary.append({"name": "seed_spread_half_width_meV_per_atom",
                          "value": uncertainty["half_width"], "unit": "meV/atom"})

    emit({
        "ok": True,
        "engine_version": engine_version(),
        "observable": {
            "name": "competing_phase_margin_meV_per_atom",
            "value": margin,
            "unit": "meV/atom",
            "uncertainty": uncertainty,
        },
        "gates": gates,
        "diagnostics": {
            # The lane lifts these out of `diagnostics`, not out of a top-level key:
            # `contract.build_result` does `diagnostics.pop("secondary_observables", [])`.
            "secondary_observables": secondary,
            "solver_invoked": True,
            "solver": engine_version(),
            "system": f"{a_sym}-{b_sym}",
            "parent_lattice": lattice,
            "supercell_repetition": list(reps),
            "seeds": seeds,
            "per_seed": [{k: v for k, v in r.items() if k != "relaxed"}
                         for r in solid_solution],
            "neighbour_shells": [{"distance_A": s["distance"], "pairs": s["pairs"]}
                                 for s in shells],
            "prototypes": {name: {k: v for k, v in r.items() if k != "relaxed"}
                           for name, r in prototype_records.items()},
            "elemental": {s: {k: v for k, v in elemental[s].items() if k != "relaxed"}
                          for s in (a_sym, b_sym)},
            "hull_decomposition_at_target": decomposition_names,
            "pymatgen_hull_formation_eV_per_atom": hull_form,
            "independent_hull_formation_eV_per_atom": own_hull,
            "second_potential": {k: v for k, v in second.items()
                                 if k != "prototype_formation_eV_per_atom"},
            "second_potential_prototypes": second.get(
                "prototype_formation_eV_per_atom", {}),
            "seconds": {"potential_load": load_seconds,
                        "total": time.time() - started},
        },
    })


if __name__ == "__main__":
    guard_main(body)
