#!/usr/bin/env python3
"""Registry fragment for the application study `slab_waveguide_thickness_window`.

INDEX_ENTRY is the dict that belongs in the `studies` list of studies/index.json.
POSITIVE_STUDY is the id that belongs in POSITIVE_STUDIES in studies/portfolio.py.

This study is the application evidence for the engine `slab_mode_eigengate`, so the two
merge together: the engine cannot be registered without a study that uses it, and this
study's records cannot be counted as coverage until the engine is in src/engines.py.
The engine fragment's own SHARED_FILE_EDITS list still applies unchanged; nothing in this
study needs any of them relaxed, and one of them matters to this study's records:
src/contract.py must gain
"the_non_retarded_electrostatic_asymptote_is_approached_at_the_right_rate" in
INAPPLICABLE_BY_DESIGN. Every record in THIS study is a hyperbolic slab
(eps_out_of_plane = -3.0 or +/- 5 % of it), so THAT gate's status is never the reason any of
these records escalates -- the edit is needed for the dielectric runs in the engine's own
golden cases, not for these. Measured on the 29 records as they stand: 25 carry
escalation_required = false and that gate `passed` on every one of them; the four that carry
escalation_required = true do so for reasons the edit cannot touch -- W11 and W12 are
out_of_scope on a_bound_tm_branch_exists_at_this_thickness and never reach the electrostatic
gate at all, and W13 and W14 are inconclusive on
continuation_step_does_not_jump_the_root_by_more_than_the_declared_fraction with the
electrostatic gate `passed`. An earlier version of this docstring said "these records carry
escalation_required = false either way", which is right about the edit being irrelevant here
and wrong about four of the records; the corrected form is above.
"""

from __future__ import annotations


INDEX_ENTRY = {
    "id": "slab_waveguide_thickness_window",
    "title": "Which film thicknesses support the l = 0 TM branch of a hBN-like hyperbolic "
             "slab at 12.5 um, which of them have an index that is DETERMINED rather than "
             "merely returned, and the one thickness and grating period selected inside "
             "that window",
    "decision_status": "design_selected",
    "decision_summary": (
        "ONE THICKNESS AND ONE GRATING PERIOD ARE SELECTED, and the window they sit in has "
        "both of its upper boundaries drawn by the engine rather than by a tolerance. The "
        "design variable of a hyperbolic slab waveguide is the film thickness: at 12.5 um "
        "on eps_in_plane = 4.9, eps_out_of_plane = -3.0 over eps_substrate = 2.1 the l = 0 "
        "TM volume-confined branch runs from N = 37.07 at 100 nm down to N = 2.02 at the "
        "fold, so thickness buys modal compression and costs launchability. SELECTED: "
        "175 nm, tm_mode_effective_index = 21.116132134763248 +/- 1.2483e-07 (5.91e-09 "
        "relative), first-order grating period lambda0/N = 591.9645 nm, 49 gates passed, no "
        "escalation, and the independent finite-difference eigensolve -- the one leg of the "
        "engine's four that a dispersion-relation error cannot cancel out of -- "
        "Richardson-extrapolates to 3.61e-11 relative of it with a measured refinement "
        "ratio of 3.99997. It is the thinnest 25 nm ladder point whose WHOLE +/- 10 % "
        "thickness band stays launchable by a 500 nm grating: the engine's run at its thin "
        "end, 157.5 nm, gives a period of 532.2769 nm and at its thick end 651.8270 nm, so "
        "the coupler must cover 532-652 nm and clears the declared floor by 32.3 nm. "
        "THE UPPER EDGE OF THE WINDOW IS NOT THE FOLD, AND FINDING THAT OUT IS THE RESULT. "
        "The first pass took the window to 1148 nm, the last thickness the engine answers. "
        "The engine's own published interval says otherwise: above the closed-form pair "
        "onset at 730.028209291055 nm -- where the second, back-bent root of the SAME "
        "branch leaves the substrate light line, k_z(n_sub) d = phase_deficit(n_sub) -- "
        "branch l = 0 has TWO roots with the SAME node count, so neither the equation nor "
        "the field separates them and only the continuation from the analytic limit picks "
        "one. The engine reports that by widening the published interval onto the other "
        "member of the pair: 730 nm returns one root and a half-width of 5.65e-07 (1.22e-07 "
        "relative), 731 nm returns two and a half-width of 1.579 (34.3 % relative) with the "
        "root-tolerance ladder underneath it still 1.43e-07 wide. Two runs 1 nm apart, "
        "intervals six decades apart, and the closed-form onset between them. The 418 nm "
        "from 730 to 1148 nm is thickness where the engine returns a number and simulta"
        "neously says the number is not determined, so no design is placed there. "
        "THE FOLD IS THE EXISTENCE CEILING AND IT IS DRAWN BY REFUSAL: 1148 nm is answered "
        "at N = 2.0163783108094337 with continuation_steps = 400 and branch_scan_points = "
        "6000 (CORRECTED from an earlier version of this entry, which said BOTH were "
        "required: re-measured all four ways, continuation_steps = 400 at the DEFAULT 600 "
        "scan points is ALSO supported, at 2.0163783108094346 +/- 0.050702637448453935, so "
        "only the step count is load-bearing. At 6000 scan points with the default 48 steps "
        "the request is inconclusive on the step guard, and so is the all-defaults run; the "
        "scan points move the value's sixteenth digit and the half-width's eighth and change "
        "no verdict. W08 pins both for digit reproducibility, W14 is the scan-only twin that "
        "shows the step count is the one that matters), while 1149 nm and 1200 nm come "
        "back out_of_scope on a_bound_tm_branch_exists_at_this_thickness with no value and "
        "no interval. THE TIE IN THE FOLD BAND IS PUBLISHED, NOT BROKEN: at 1000 nm the "
        "published half-width, 0.70701, is 1.32 times the entire index difference between "
        "1000 nm and 1100 nm, and the two intervals overlap ([2.2498, 3.6638] against "
        "[2.0504, 2.7941]). Two candidate thicknesses 100 nm apart cannot be ranked against "
        "each other there and this study says so instead of picking one. INSIDE the window "
        "the same interval separates candidates completely: the selected point sits "
        "8.5e+05 published half-widths above the runner-up and the closest-spaced pair on "
        "the ladder, 700 and 725 nm, is 6.2e+05 half-widths apart, so the ranking is not a "
        "preference. THE LOWER EDGE IS A DECLARED PROCESS CONSTRAINT AND IS LABELLED AS ONE: "
        "a hyperbolic slab has NO cutoff thickness -- k_z is real at every index and the "
        "branch survives to arbitrarily thin films -- so nothing in the engine refuses a "
        "thin slab. The floor is a 500 nm grating period (N <= 25), which the engine's own "
        "closed-form inversion places at 148.0170968 nm and the +/- 10 % rule lifts to "
        "164.4634 nm; the runs at 148 nm (period 499.9418 nm, 58 pm short) and 150 nm "
        "(506.7455 nm) bracket the crossing, and the run at 144 nm (486.3402 nm) is what "
        "excludes every ladder point below 175 nm. The window's floor is published as a "
        "function of that declared period so a reader with another process re-reads it. "
        "AND THE DOMINANT UNCERTAINTY IS NOT THE SOLVER, WHICH WAS MEASURED RATHER THAN "
        "ASSERTED: +/- 5 % on eps_out_of_plane moves the index by -3.25 % / +3.17 % and the "
        "required period from 591.96 to 611.84 / 573.75 nm -- 5.5e+06 times the published "
        "half-width -- and moves the window itself to [159.16, 719.11] and [169.64, 740.23] "
        "nm. The selected 175 nm stays inside all three windows with margin, which is why it "
        "is selected rather than a thinner, more compressed point sitting on the floor. The "
        "permittivity, not the eigensolver, is what this design has to be re-run against."
    ),
    "scientific_solvers": [
        "slab_mode_eigengate: the TM guided-mode dispersion of one uniaxial slab solved in "
        "its pole-free arctangent form k_z d = l pi + atan2(q_c, p) + atan2(q_s, p) by "
        "bisection on a physics-derived bracket, continued in thickness from the "
        "non-retarded analytic limit, with the branch label verified as the node count of "
        "the computed depth profile -- 29 records, every thickness in this study run "
        "through it and nothing interpolated between them",
        "the same engine's independent finite-difference eigensolve of the differential "
        "equation itself, which shares no line with the transcendental form and is the only "
        "reference a systematic error in the dispersion relation cannot cancel out of: "
        "3.61e-11 relative on the selected design at a measured refinement ratio of 3.99997",
        "the same engine's exact closed-form inversion of that dispersion relation, used "
        "twice in this study -- once as the independent-validation record at 765.686970459 "
        "nm, where the tracker recovers N = 3 n_sub to 1.5e-13 and where the engine's own "
        "first version returned the back-bent root instead, and once to place the two "
        "window edges in closed form (the pair onset at 730.028209291055 nm and the 500 nm "
        "grating crossing at 148.0170968 nm)",
        "the same engine's step guard and root-multiplicity gate, which are what force "
        "continuation_steps to be pinned per thickness (48 is not enough above 600 nm) and "
        "what make the near-fold answer conditional on pinning branch_scan_points too",
        "no other engine, no fit, no surrogate and no external table: every number in the "
        "decision is either a declared input, an engine record's own field, or a ratio of "
        "two of those recomputed by tools/verify_window.py"
    ],
    "primary_output": "outputs/decision.json",
    "verification": [
        {
            "runtime": "lane_python",
            "args": ["-B", "tools/verify_window.py"],
            "timeout_seconds": 300,
        }
    ],
    "claim_boundary": (
        "A THICKNESS WINDOW AND ONE OPERATING THICKNESS for the l = 0 TM branch of one "
        "uniaxial slab at one frequency, with a first-order grating PERIOD and not a "
        "coupler. LOSSLESS: real permittivities only, so no propagation length, no "
        "lifetime, no quality factor, no linewidth -- and the objective's preference for "
        "thin films runs OPPOSITE to loss in a real flake, so this is the geometric part of "
        "a design whose loss budget is not in it. NO COUPLING EFFICIENCY: momentum matching "
        "only. ONE FREQUENCY, NON-DISPERSIVE: nothing here says how the window moves across "
        "the Reststrahlen band. ONE SLAB AND ONE SUBSTRATE, TM ONLY: no encapsulation, no "
        "oxide underlayer, no back reflector, no TE mode. THE PERMITTIVITIES ARE DECLARED, "
        "NOT MEASURED, and a +/- 5 % error in eps_out_of_plane moves the required period by "
        "+/- 3.2 %, millions of times the published half-width. THE LOWER EDGE IS A DECLARED "
        "PROCESS CONSTRAINT, not a refusal: only the upper edge (the pair onset, through the "
        "engine's published interval) and the existence ceiling (the fold, through its "
        "out_of_scope verdict) are the engine's own. THE INDEX IS NOT CLAIMED TO BETTER THAN "
        "ONE PART IN 1e6 whatever the half-width says: the engine names that hole and this "
        "study inherits it. NO DEVICE IS CLAIMED TO WORK -- the wet-lab step this is a "
        "candidate for is a measured permittivity on a real flake plus a near-field or "
        "grating-coupled dispersion measurement of the branch this window is drawn around."
    ),
}

POSITIVE_STUDY = "slab_waveguide_thickness_window"
