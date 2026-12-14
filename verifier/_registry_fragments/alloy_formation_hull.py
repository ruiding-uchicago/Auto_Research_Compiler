#!/usr/bin/env python3
"""Registry fragment for `alloy_formation_hull`.

`ENTRY` is the dict that belongs in `src/engines.py`'s `ENGINES` under the key
"alloy_formation_hull". Nothing else in the lane has to change; `SHARED_FILE_EDITS` lists
the one edit that is the registration itself, plus two optional ones and why they are
optional.
"""

from __future__ import annotations

import os
from pathlib import Path

# The same anchors src/engines.py uses, so this fragment resolves identically whether it is
# imported on its own or pasted into that file.
LANE = Path(__file__).resolve().parents[1]
WORKSPACES = Path(
    os.environ.get("PHYSROUTE_WORKSPACES_ROOT", str(LANE.parent))
).expanduser().resolve()
WORKERS = LANE / "workers"
UMA_PYTHON = os.environ.get("PHYSROUTE_UMA_PYTHON", str(WORKSPACES / "uma" / "bin" / "python"))


ENTRY = {
    "title": "Formation-energy convex hull of a binary alloy, and the signed "
             "competing-phase margin of a nominated disordered composition",
    "domain": "alloy_thermodynamics",
    "interpreter": UMA_PYTHON,
    "worker": str(WORKERS / "alloy_formation_hull.py"),
    "library": "fairchem + pymatgen (PhaseDiagram/PDEntry) + sevenn; the quasirandom "
               "structure generator is from scratch, because icet and sqsgenerator are "
               "installed in no interpreter on this machine",
    "scope": (
        "The zero-temperature formation-energy convex hull of a declared binary A-B system, "
        "built from the two elemental references in their own ground-state structures (fcc "
        "Ni/Al/Cu, hcp Ti, bcc Fe/Cr) and a declared set of ordered prototypes (B2, L1_0, "
        "L1_2 at A3B and AB3), every cell relaxed in positions and cell degrees of freedom "
        "on the UMA-S-1p1 `omat` head; the hull itself is pymatgen's `PhaseDiagram` over "
        "`PDEntry` cell totals. The nominated composition is realised as a DISORDERED solid "
        "solution on the parent lattice by a from-scratch Metropolis search over same-"
        "lattice swaps whose objective is the squared Warren-Cowley short-range-order "
        "parameter of the first two neighbour shells, one realisation per seed, and the "
        "primary observable is that solid solution's formation energy minus the hull's at "
        "its own composition, signed, in meV/atom -- negative below the hull, positive "
        "above it. The target is scored from OUTSIDE the phase diagram it is compared "
        "against. The published interval is the spread over Monte Carlo seeds; the spread "
        "between UMA and SevenNet 7net-0 is a secondary. Reference gates: pymatgen's own "
        "formation energy for an elemental entry and the hull at x = 0 and x = 1 must be "
        "zero to 1e-12 eV/atom (measured 0.0 exactly on Ni-Al); a two-element phase diagram "
        "must return the ideal mixing line exactly (0.0); a one-phase diagram must return "
        "that phase (0.0); a from-scratch monotone-chain lower envelope must agree with "
        "pymatgen (2.22e-16 eV/atom); the PhaseDiagram must hold exactly the declared "
        "competing set and not the candidate itself; and the ordered prototypes must land "
        "inside declared formation-energy bands -- B2 NiAl measured -0.6583 against -0.78 to "
        "-0.62, L1_2 Ni3Al -0.4350 against -0.52 to -0.36. Those last ones are SANITY BANDS "
        "and not a benchmark confrontation: after the default 0.06 eV/atom slack the B2 "
        "window is 0.28 eV/atom wide on a -0.66 eV/atom value, 42 % of the value, and any "
        "working potential lands inside it; the slack is clamped so it cannot carry a band "
        "across zero, because the sign is the one thing such a band does constrain. The "
        "sign-agreement gate between the two potentials is graded against a dead band equal "
        "to the seed half-width this run measured, and reports not_applicable when neither "
        "potential resolves the margin from zero."
    ),
    "exclusions": [
        "The hull is a PROTOTYPE hull, not the experimental hull. It contains exactly the "
        "prototypes declared for the system -- B2, L1_0 and the two L1_2 orderings -- and "
        "real Ni-Al also has D0_11 Al3Ni and D5_13 Al3Ni2, real Ti-Al has D0_19 Ti3Al and "
        "D0_22 TiAl3, and Fe-Cr has the 30-atom tetragonal sigma phase. A hull missing a "
        "phase sits too HIGH, which makes every margin measured against it too LOW, i.e. "
        "flatteringly stable. The gate on a disordered alloy sitting far below the hull is "
        "the only automatic warning that this has happened.",
        "A pair-correlation quasirandom structure is not a cluster-expansion SQS. Two "
        "shells of PAIR correlations are matched and nothing else: triplet and higher "
        "correlations are free, and on the reference run three 16-site cells all reached "
        "alpha_1 = alpha_2 = 0 exactly and still spread 42 meV/atom in energy because of "
        "it. That spread is measured and published as the interval rather than being "
        "removed, because at this cell size it is a real width of the ensemble.",
        "Zero temperature, and no entropy of any kind is in the observable. The margin is "
        "an enthalpy difference at 0 K: no configurational entropy, no vibrational entropy, "
        "no thermal expansion, no short-range order at finite temperature. The ideal "
        "configurational term is published as a secondary crossover temperature -- the T at "
        "which -T*S_ideal of the disordered phase would pay for the margin, 4074 K on the "
        "Ni-Al reference run -- and that number is an upper bound on the effect of the term "
        "it describes, not a transition temperature.",
        "Collinear magnetism is never specified, because the UMA `omat` head takes no spin "
        "argument. Cr, Mn, Fe and Co are refused unless the caller attests it, since their "
        "energies depend on an ordering the cell does not encode. Nickel is NOT refused: its "
        "0.62 muB ferromagnetism is the same effect an order of magnitude smaller and is "
        "inside what the head's training distribution covers for Ni-Al intermetallics, but "
        "a Ni-rich margin still carries it as an unstated assumption.",
        "The second potential is evaluated as a single point on the geometries the first "
        "one relaxed. That makes the published model-discrepancy secondary a LOWER BOUND on "
        "the true method spread, and it is the reason that number is not the record's "
        "interval. Do not add it to the seed spread: one is a measured width, the other is "
        "knowingly short, and their sum is neither.",
        "Binaries only, and one composition per run. There is no ternary hull, no "
        "composition sweep, and no temperature axis. A four-system composition grid is of "
        "order 250 serial relaxations, which this machine runs one at a time.",
        "No experimental phase boundary is computed or compared. A positive margin does not "
        "say the solid solution is absent from the real phase diagram at any temperature, "
        "and a negative one does not say it forms; both are statements about a 0 K hull of "
        "a declared prototype set on one machine-learning potential.",
        "The declared formation-energy bands were written from MEMORY, not read from a "
        "compilation in session, and nobody has since checked them against a document -- not "
        "the builder, not the independent reviewer. Five numbers are affected (B2 NiAl, L1_2 "
        "Ni3Al, L1_0 TiAl, and the two edges of the Cu-Ni solid-solution band). Whoever "
        "registers this engine should check them. A wrong band is not a wrong observable: it "
        "would make one physical gate grade against the wrong window, and at the default 0.06 "
        "eV/atom slack that window is already 42 % of the value wide, so only a band wrong by "
        "more than about 0.2 eV/atom would change any verdict.",
        "NO GATE CAN DETECT THE CANDIDATE BEING ADDED TO ITS OWN HULL WHILE IT SITS ABOVE "
        "THAT HULL, and this is the one way to get a hull margin silently wrong. An "
        "independent reviewer ran exactly that mutation -- the relaxed disordered cell "
        "appended to the PDEntry list -- and the margin did not move (243.3405 before and "
        "after) because a point above the lower envelope is not a vertex of it. Two things "
        "now bear on it and neither is a physical measurement of the candidate: "
        "`the_hull_holds_only_the_declared_competitors_and_not_the_candidate` counts what the "
        "PhaseDiagram was built from and catches that mutation (6 entries -> 7), but it is a "
        "structural assertion that passes by construction in unmutated code; and "
        "`the_independent_lower_envelope_agrees_with_pymatgen` catches it only once the "
        "candidate is at or below the hull. A plausible error here is worth the whole margin "
        "-- it would drive any candidate to 0 or negative -- so read "
        "`competing_phase_count` in the secondaries, which is 6 on Ni-Al, and not a gate "
        "count.",
        "On Ni-Al the L1_0 prototype relaxes down the Bain path into B2 (relaxed c/a = "
        "0.707, formation energies agreeing to 1.5e-05 eV/atom), so the declared prototype "
        "count overstates the number of independent competing phases by one on that system. "
        "The relaxed cell parameters are in the record so a reader can see it.",
    ],
    "params": {
        # name: (unit, default, hard_lo, hard_hi, soft_lo, soft_hi, description)
        "system_code": ("-", 0, 0, 3, 0, 3,
                        "0=Ni-Al (fcc parent), 1=Ti-Al (fcc parent), 2=Cu-Ni (fcc parent, a "
                        "system with NO stable intermetallic, which is the code path where "
                        "the hull is the ideal mixing line), 3=Fe-Cr (bcc parent, refused "
                        "by default as magnetically unstated). The declared element set is "
                        "Al, Cr, Cu, Fe, Ni, Ti"),
        "target_b_fraction": ("-", 0.5, 0.0, 1.0, 0.05, 0.95,
                              "atomic fraction of the SECOND element of the system pair, "
                              "which is the composition the margin is reported at. The hard "
                              "bounds are the composition simplex itself; the soft bounds "
                              "are where a 16-site cell can still realise the fraction "
                              "exactly. At 0 or 1 the answer is 0 ALGEBRAICALLY and the seed "
                              "interval is honestly not_established, because every seed then "
                              "builds the identical structure. It is not 0 numerically: the "
                              "margin is a difference of separately relaxed energies and "
                              "comes back as float noise, measured -9.93e-06 and +1.99e-05 "
                              "meV/atom on two byte-identical runs, so do not read the sign "
                              "of an endpoint margin. The sign-agreement gate reports "
                              "not_applicable there for that reason; an earlier report "
                              "claiming the endpoint returns `supported` with a value of "
                              "`exactly 0.0` was wrong on both counts and the verdict used "
                              "to flip with the noise"),
        "supercell_sites": ("-", 16, 4, 64, 8, 32,
                            "site budget for the disordered cell. The realised count is "
                            "the largest most-cubic repetition of the conventional cell "
                            "that fits: 16 for the default on an fcc parent (2x2x1 of a "
                            "4-site cell). The floor is one conventional cell; the ceiling "
                            "is where the serial relaxations stop fitting inside the lane's "
                            "wall-clock budget and the run returns budget_exceeded instead "
                            "of an answer -- 16 sites and three seeds is 44 s, and cost "
                            "grows faster than linearly"),
        "monte_carlo_seed_count": ("-", 3, 1, 8, 2, 5,
                                   "independent quasirandom realisations. THIS IS THE "
                                   "INTERVAL: at 1 there is no spread to measure and the "
                                   "uncertainty is declared not_established rather than "
                                   "invented"),
        "base_seed": ("-", 20260926, 0, 2147483647, 0, 2147483647,
                      "first Monte Carlo seed; the run uses base_seed + k for k in "
                      "range(monte_carlo_seed_count) and every seed is in the record, so "
                      "the interval is reproducible rather than merely quoted"),
        "monte_carlo_sweeps": ("-", 40, 1, 400, 10, 200,
                               "swap attempts per site in the short-range-order search, "
                               "annealed linearly to zero temperature"),
        "monte_carlo_temperature": ("-", 0.05, 0.0, 10.0, 0.0, 0.5,
                                    "starting Metropolis temperature on the "
                                    "short-range-order objective, which is dimensionless "
                                    "(a sum of squared Warren-Cowley parameters). 0 makes "
                                    "the search a plain downhill one"),
        "force_tolerance_eV_per_angstrom": ("eV/angstrom", 0.03, 1.0e-3, 1.0, 0.01, 0.05,
                                            "relaxation target for every cell, measured on "
                                            "the cell-filtered system so that an unrelaxed "
                                            "stress cannot pass as converged. The gate "
                                            "ceiling is 1.5x this"),
        "max_relaxation_steps": ("-", 200, 10, 2000, 50, 500,
                                 "LBFGS step ceiling per structure; hitting it is what the "
                                 "convergence envelope gate catches"),
        "composition_tolerance": ("-", 0.01, 0.0, 0.5, 0.0, 0.05,
                                  "how far the realisable supercell fraction may sit from "
                                  "the nominated one before the run is refused. 16 fcc "
                                  "sites realise 0.5 exactly and 0.30 not at all (nearest "
                                  "5/16 = 0.3125), and a margin at the wrong composition is "
                                  "measured against the wrong competing phases. Also the "
                                  "window inside which a system's published "
                                  "solid-solution enthalpy is read"),
        "short_range_order_tolerance": ("-", 0.15, 0.0, 2.0, 0.05, 0.3,
                                        "largest |alpha_m| still called quasirandom. A "
                                        "4-site fcc cell at x = 0.5 is forced to "
                                        "alpha_1 = -0.333 and fails here, correctly: that "
                                        "cell is L1_0, and it returns an ordered energy"),
        "published_band_slack_eV_per_atom": ("eV/atom", 0.06, 0.0, 1.0, 0.0, 0.15,
                                             "widening applied to each side of a published "
                                             "formation-energy band before it is graded. "
                                             "The bands are already wide because "
                                             "calorimetry and PBE disagree by about 0.1 "
                                             "eV/atom on these compounds; this is the "
                                             "allowance for the potential on top of that. It "
                                             "is clamped at zero: a band lying wholly on one "
                                             "side of zero keeps that side however large the "
                                             "slack, because widening +0.01..+0.15 into "
                                             "-0.05..+0.21 would let a Cu-Ni mixing enthalpy "
                                             "of the wrong SIGN pass a gate whose whole "
                                             "content is the sign"),
        "hull_consistency_tolerance_eV_per_atom": ("eV/atom", 1.0e-9, 0.0, 1.0,
                                                   1.0e-12, 1.0e-6,
                                                   "agreement required between pymatgen's "
                                                   "hull and the from-scratch lower "
                                                   "envelope; measured 2.22e-16 on the "
                                                   "reference run"),
        "elemental_zero_tolerance_eV_per_atom": ("eV/atom", 1.0e-12, 0.0, 1.0e-3,
                                                 0.0, 1.0e-9,
                                                 "how far from exactly zero an elemental "
                                                 "formation energy and the hull at x = 0 "
                                                 "and x = 1 may sit. Measured 0.0 exactly; "
                                                 "handing PDEntry a per-atom energy where "
                                                 "it wants a cell total moves the companion "
                                                 "check to 3.46 eV/atom, and four "
                                                 "numerical gates then fail together"),
        "disorder_below_hull_limit_meV_per_atom": ("meV/atom", 50.0, 0.0, 1.0e4,
                                                   10.0, 200.0,
                                                   "how far below the prototype hull a "
                                                   "disordered alloy may sit before the run "
                                                   "is graded contradicted. A small "
                                                   "negative margin is a legitimate answer; "
                                                   "a large one means the declared "
                                                   "prototype set is missing the phase that "
                                                   "actually sits there"),
        "seed_spread_floor_meV_per_atom": ("meV/atom", 0.01, 0.0, 100.0, 1.0e-3, 1.0,
                                           "below this half-width the published seed spread "
                                           "is graded a warning rather than a pass, because "
                                           "what it measures is then the optimiser's own "
                                           "reproducibility on a single occupation and not "
                                           "the width of the ensemble. On a 4-site cell the "
                                           "half-width is of order 1e-4 meV/atom -- 6.0e-05 "
                                           "and 8.94e-05 on two byte-identical runs, because "
                                           "it is LBFGS stopping in a slightly different "
                                           "place and not a reproducible constant -- against "
                                           "21.1 on a 16-site one. Both grade a warning, "
                                           "which is the point; neither digit is a measured "
                                           "constant"),
        "sign_resolution_floor_meV_per_atom": ("meV/atom", 1.0, 0.0, 1.0e3, 0.1, 50.0,
                                               "dead band below which the two potentials are "
                                               "not asked to agree on the SIGN of the margin. "
                                               "The band actually used is the larger of this "
                                               "floor and the seed half-width the run "
                                               "measured (21.1 meV/atom on the Ni-Al "
                                               "reference), so this value only bites where "
                                               "there is no replicate interval -- a pure "
                                               "endpoint, or monte_carlo_seed_count = 1. "
                                               "Without it the gate graded float noise and "
                                               "the endpoint verdict flipped between "
                                               "`supported` and `inconclusive` on identical "
                                               "input. At 0 the bare sign test is restored, "
                                               "with that nondeterminism"),
        "magnetic_elements_attested_code": ("-", 0, 0, 1, 0, 1,
                                            "0=refuse a system containing Cr, Mn, Fe or Co, "
                                            "1=the caller attests that an unstated "
                                            "collinear magnetic state is acceptable for the "
                                            "question being asked"),
        "second_potential_code": ("-", 1, 0, 1, 0, 1,
                                  "0=UMA only, 1=also evaluate SevenNet 7net-0 as a single "
                                  "point on the UMA geometries, which supplies the "
                                  "model-discrepancy secondary and the sign-agreement gate. "
                                  "At 0 that gate reports not_applicable rather than "
                                  "passing vacuously"),
    },
    "observable": ("competing_phase_margin_meV_per_atom", "meV/atom"),
}


# Two of these are optional and are written down as judgement calls rather than as work
# items, because the engine is correct and complete without them:
#
#   * `contract.INAPPLICABLE_BY_DESIGN` -- the two published-reference gates report
#     `not_applicable` as their NORMAL outcome on any system with no measured value on file
#     (3 of the 4 declared systems, and every system a caller adds), which sets
#     `escalation_required` on an otherwise clean run. That is the contract working as
#     designed -- an external confrontation did not happen -- and it is also exactly the
#     "nine dismissals train the tenth" case that set is for. Left to whoever owns that
#     file; the Ni-Al reference run is `supported` either way.
#   * `semantics.OUTPUT_SEMANTICS` -- nothing in the lane consumes a formation-energy margin
#     today, and an engine-local identity is the correct default until something does. The
#     secondary worth connecting first is `formation_energy_of_the_disordered_alloy_
#     eV_per_atom`, which is a per-atom energy in the same units as a lattice energy and
#     must NOT be silently handed to anything expecting a reaction enthalpy.
#
# Nothing else shared changes. `PHYSLITE_NAMES` needs no entry (PhysLite has no law about a
# hull margin, and every dimensional secondary already carries its own unit); no adapter is
# involved; and the interpreter is the `uma` conda environment that `uma_solid_migration`,
# `uma_surface`, `uma_vibrations` and `uma_complex` already borrow, which has pymatgen
# 2025.6.14, fairchem-core 2.4.0, sevenn 0.12.1 and ase 3.27.0 -- so `src/engines.py` needs
# no new interpreter path. icet and sqsgenerator are installed nowhere and are not required.
SHARED_FILE_EDITS = [
    "src/engines.py: add ENTRY above under the key \"alloy_formation_hull\". This is the "
    "only required edit, and it is the registration itself. It introduces a new `domain` "
    "value, \"alloy_thermodynamics\", which is a free-form string in that file and needs no "
    "declaration elsewhere.",
    "src/contract.py (OPTIONAL, judgement): consider adding "
    "\"the_published_formation_energy_of_a_prototype_is_reproduced\" and "
    "\"the_disordered_alloy_matches_its_published_mixing_enthalpy\" to "
    "INAPPLICABLE_BY_DESIGN, because both report their own inapplicability as the healthy "
    "outcome for any system with no measured value on file -- which is 3 of the 4 declared "
    "systems -- and they therefore set escalation_required on clean runs. Not doing it is "
    "also defensible: the run really does carry one fewer external check. "
    "`the_two_potentials_agree_on_the_sign_of_the_margin` is deliberately NOT proposed for "
    "that set even though it now reports not_applicable inside its dead band: at "
    "second_potential_code=0, or at a margin nothing resolves from zero, the sign really was "
    "not confronted, and a reader acting on the sign should be escalated to.",
    "src/semantics.py (OPTIONAL, only when something consumes this): add "
    "\"alloy_formation_hull\" to OUTPUT_SEMANTICS so the margin and the disordered-alloy "
    "formation energy can be handed to another engine. Without an entry they get an "
    "engine-local identity and cannot be connected automatically, which is the correct "
    "default today because nothing consumes them.",
]
