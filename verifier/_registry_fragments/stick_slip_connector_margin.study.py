#!/usr/bin/env python3
"""Registry fragment for the study `stick_slip_connector_margin`.

`INDEX_ENTRY` is the dict that belongs in `studies/index.json`'s `studies` list.
`POSITIVE_STUDY` is the id that belongs in `studies/portfolio.py`'s `POSITIVE_STUDIES`.

This study is the application evidence for the engine `stick_slip_1dof`, whose own fragment
is `_registry_fragments/stick_slip_1dof.py`. The two must be merged in the SAME change:
`portfolio.validate()` refuses a registry in which a registered engine has no study that
applies it, which is why the engine cannot be registered on its own.

Verified before registration, against the real `studies/portfolio.py` and the real
`src/contract.py`, with this entry spliced into a scratch copy of `studies/index.json` and
this id appended to a scratch copy of `POSITIVE_STUDIES`: the study passes every
design_selected requirement and contributes `stick_slip_1dof` to `engine_coverage` with
nine `decision_path` records.
"""

from __future__ import annotations


POSITIVE_STUDY = "stick_slip_connector_margin"

INDEX_ENTRY = {
    "id": "stick_slip_connector_margin",
    "title": (
        "Which friction pair and which damping target keep a dry-friction clamp from "
        "juddering: the admissible (mu_k/mu_s, zeta) region for a declared force-drop-per-"
        "slip tolerance, the excluded and refused remainder, and the measured trade between "
        "the two knobs"
    ),
    "decision_status": "design_selected",
    "decision_summary": (
        "ONE FRICTION-PAIR SPECIFICATION IS SELECTED AND NO DAMPING SPECIFICATION IS "
        "NEEDED, and the reason the second knob is not needed is the finding. A clamp, a "
        "bolted connector or a preload screw closed by a drive against dry friction does not "
        "let go smoothly: it sticks, releases, and each release drops the held force by a "
        "fraction of itself. `stick_slip_1dof` computes that fraction and confronts it with "
        "the quasi-static closed form r = 2 (1 - mu_k/mu_s) D(zeta) it derives itself. Run "
        "over a 15 x 7 grid -- friction ratio mu_k/mu_s from 0.30 to 0.98 against damping "
        "ratio zeta from 0.01 to 0.50, 105 cells, plus 24 more records in four supporting "
        "legs -- the admissible region for a declared judder tolerance of 0.05 per slip is "
        "MU_K/MU_S >= 0.98 AT EVERY DAMPING TARGET IN RANGE, worst case 0.039381 against the "
        "0.05 bar, and for a tolerance of 0.10 it is MU_K/MU_S >= 0.95, worst case 0.098454. "
        "Both are ONE-KNOB specifications: the mount does not have to be held, specified or "
        "inspected, and that is worth more to a builder than the cell the damping-relaxed "
        "frontier would allow. THE TRADE BETWEEN THE TWO KNOBS IS WEAK AND THAT IS THE "
        "DECISION-RELEVANT RESULT. The whole damping lever -- zeta from 0.01 to 0.50, a "
        "50-fold change and the entire recommended range -- is a factor 1.693 on the force "
        "drop, measured from the engine's own quasistatic_damping_factor secondary, and buys "
        "only 0.017598 of friction ratio at the tight tier (required ratio 0.974607 at "
        "zeta = 0.01 falling to 0.957009 at zeta = 0.50) and 0.035197 at the loose one "
        "(0.949215 to 0.914018, over the same zeta 0.01 -> 0.50 span). An earlier version of "
        "this sentence gave the loose-tier figure as 0.032; that is 0.0319, which is the tier-B "
        "relaxation over zeta 0.05 -> 0.50, a TEN-fold change, and it sat under a 50-fold "
        "label beside a tier-A sibling computed over the 50-fold span. It is withdrawn. "
        "decision.json now publishes both, under names that say which span each is. "
        "No damping WHATEVER can do better than a factor 2, because D(zeta) = "
        "(1 + exp(-pi zeta / sqrt(1 - zeta^2)))/2 is bounded below by one half. A juddering "
        "one-degree-of-freedom clamp is an interface-materials problem, not a mounting "
        "problem, and 89 of the 97 answered grid cells are excluded at the tight tier -- "
        "everything at mu_k/mu_s <= 0.95, including mu_k/mu_s = 0.90 at maximum damping. "
        "THE UNCERTAINTY IS THE ENGINE'S OWN AND IT IS TINY, WHICH IS WHY THE HONEST LIMIT "
        "IS NOT THE SOLVER. The published interval is the solve_ivp tolerance ladder at rtol "
        "1e-6/1e-9/1e-12, two finest rungs, widened onto the computed closed form: half-width "
        "1.5458e-06 on the ratio at the reference cell (1.667e-05 relative), which is 8.34e-07 "
        "in mu_k/mu_s, so a 1e-04 step in the friction ratio moves the answer by 120 "
        "half-widths and the selected specification clears its bar by 32,335 of them. No real "
        "dry-friction pair's ratio is known within four orders of magnitude of 8.34e-07, and "
        "this study measures no friction coefficient at all, so ANY candidate within ordinary "
        "coefficient scatter of the boundary is a tie in practice and is published as one: the "
        "binding uncertainty on this selection is the input, and the input is outside this "
        "engine. THE INTERVAL IS ONE-SIDED AND THE SELECTION RULE WAS PRE-REGISTERED AROUND "
        "IT. `high` is the closed form to the last bit and `low` is the lower integrator "
        "rung, so the whole width lies above the reported value -- by at least 210,591 times "
        "the width below it, measured across all 97 supported grid cells -- and "
        "`value +/- half_width` is a band that is half outside the interval. That is the "
        "engine reviewer's Problem 2, it is checked here rather than trusted, and it is worth "
        "EXACTLY ONE CELL: mu_k/mu_s = 0.91400 at zeta = 0.50 sits 1.49e-06 above the 0.10 "
        "bar with a half-width of 9.70e-06, so the symmetric reading would admit it and the "
        "correct low/high reading excludes it. Nobody should build to a 1.49e-06 margin and "
        "the study says so. WHAT THE INTEGRATOR CONTRIBUTED, STATED PLAINLY RATHER THAN "
        "OVERSTATED: the selection number IS the closed form, so the ranking and the boundary "
        "are algebra in it. The integration measures the SIGN and SIZE of the finite-drive "
        "correction -- always negative, at most 1.0086e-03 relative at the fastest admissible "
        "drive, Q = 1.70e-02 (record D_v3em05: 0.09262987711497077 against a closed form of "
        "0.09272339465033791). An earlier version of this sentence said 5.05e-04, which is "
        "that record's relative HALF-WIDTH, exactly half the gap, because the interval is "
        "one-sided with low == value; it is withdrawn. That correction is what makes the "
        "closed form conservative rather than "
        "merely convenient; its envelope gates decide which cells can be answered at all, and "
        "they REFUSE SEVEN, all at mu_k/mu_s <= 0.40 with low damping, on "
        "`the_spring_stays_in_tension_until_the_mass_re_sticks`, so exactly the worst-juddering "
        "corner is unanswered rather than excluded; and its drive-rate ladder measures a "
        "convergence order of 1 and Richardson-extrapolates to the closed form, which is what "
        "establishes that the closed form is the q -> 0 limit and not a nearby formula. TWO "
        "CLAIMS WERE MEASURED INSTEAD OF ASSERTED. Leg C varies mu_static over a factor 8 at "
        "fixed ratio: the closed form is identical TO THE LAST BIT while the integrated value "
        "moves by 1.08e-05 and the quasi-static number scales exactly as 1/mu_static, so "
        "mu_k/mu_s really is the design axis and the absolute coefficients, the mass, the "
        "stiffness and the preload are a scale choice. Leg D varies the drive velocity over "
        "300x: half-width / velocity is constant to 1 percent, so the interval is the "
        "quasi-static residual and not solver error, and the closed form does not move, so the "
        "selection is invariant to drive rate inside the engine's ceiling. ONE CELL CAME BACK "
        "INCONCLUSIVE AND IS PUBLISHED RATHER THAN DROPPED: mu_k/mu_s = 0.60 at zeta = 0.05 "
        "failed `the_tolerance_ladder_converged` on its monotone clause because at rtol 1e-12 "
        "the ladder has reached round-off (steps 7.1e-11 then 1.92e-10). The engine is right "
        "to refuse it; it is far outside both tiers and touches no admission decision. FINALLY, "
        "THE JUDDER TOLERANCES ARE DECLARED AND NOT DERIVED -- 0.05 and 0.10 were fixed before "
        "the first job ran and are choices -- and NO MATERIAL IS SELECTED. What is handed back "
        "is a required ratio, and a required mu_k/mu_s of 0.98 is a demanding specification: it "
        "says static and kinetic friction must agree within 2 percent, which is a far stronger "
        "requirement than either coefficient being large or small. Hitting it is tribology, "
        "outside this engine."
    ),
    "scientific_solvers": [
        "stick_slip_1dof: a hybrid stick-slip integrator -- analytic stick phase, "
        "scipy.integrate.solve_ivp DOP853 slip phase with a terminal zero-velocity event, "
        "work integrals carried as ODE states -- on the nondimensional equation "
        "X'' = max(0, D - X) - mu_k/(mu_s - mu_k) - 2 zeta X', with a tension-only spring; "
        "129 records, 118 supported, 10 out_of_scope, 1 inconclusive, 0 contradicted",
        "the engine's own quasi-static closed form r = 2 (1 - mu_k/mu_s) D(zeta), derived in "
        "the worker's docstring from the damped-oscillator solution rather than quoted, and "
        "published on every record as the secondary closed_form_force_drop_ratio -- which is "
        "also the conservative end of every published interval and therefore the number this "
        "selection is made on",
        "the engine's solve_ivp tolerance ladder at rtol 1e-6 / 1e-9 / 1e-12, two finest "
        "rungs published and widened onto that closed form: the only uncertainty statement in "
        "this study, and the one whose 8.34e-07 in mu_k/mu_s is shown to be four orders "
        "finer than knowledge of the input",
        "the engine's second ladder, which halves the drive rate twice at the finest "
        "tolerance, measures the convergence order in the drive rate and Richardson-"
        "extrapolates to q = 0 -- the leg that licenses treating the closed form as the limit "
        "rather than as a plausible neighbour",
        "the engine's four envelope gates, exercised on purpose: underdamped, mu_k < mu_s, "
        "spring-stays-in-tension and quasi-static-drive. Seven grid cells and three "
        "deliberate leg-E cases are refused by them, and those refusals are registered as "
        "negative controls rather than read as exclusions",
    ],
    "primary_output": "outputs/decision.json",
    "verification": [
        {
            "runtime": "lane_python",
            "args": ["-B", "tools/analyse_margin.py"],
            "timeout_seconds": 300,
        }
    ],
    "claim_boundary": (
        "A FRICTION-PAIR AND DAMPING SPECIFICATION for a single-degree-of-freedom "
        "dry-friction clamp at two declared judder tiers, plus the admissible frontier, the "
        "excluded region, the refused region and the measured trade between the two knobs. "
        "The selected numbers are the conservative end of the engine's own one-sided "
        "interval, which is the quasi-static closed form; the integration establishes that "
        "the finite-drive answer lies below it, by at most 1.0086e-03 relative at the fastest "
        "drive tested (the relative HALF-WIDTH there is 5.05e-04, half of that, because the "
        "interval is one-sided; an earlier version of this boundary quoted the half-width as "
        "the correction). NO MATERIAL IS SELECTED and no friction coefficient is measured, "
        "looked up or defended -- mu_k/mu_s is the design axis, and a required ratio of 0.98 "
        "or 0.95 is a specification handed back to tribology, not an answer from it. NO "
        "JUDDER TOLERANCE IS DERIVED: 0.05 and 0.10 are declared design bars, fixed before "
        "the first job ran. The model is one degree of freedom and one contact with a "
        "two-coefficient Coulomb law, a linear spring, linear viscous damping and a "
        "quasi-static drive: no rate-and-state friction, no velocity weakening, no Stribeck "
        "curve, no dwell-time dependence of mu_s, no contact compliance, no wear, no "
        "lubrication, no thermal softening, no normal-load modulation, no out-of-plane "
        "motion, no distribution over a rough interface, and NO STRUCTURAL FRICTIONAL "
        "INSTABILITY -- squeal, chatter and mode coupling need at least two coupled modes and "
        "this engine has one coordinate. Nothing here speaks to loosening, fatigue or wear "
        "life under repeated slip, and nothing here is validated against a measurement: the "
        "engine's model_validity block says experimental validation not performed, and the "
        "only confrontation any record contains is against a closed form the same engine "
        "derives. Seven of the 105 grid cells -- the lowest friction ratios at low damping, "
        "which is where the judder is worst -- are UNANSWERED rather than excluded, because "
        "the engine refuses them, and one more is inconclusive. At the admissible boundary "
        "the selection is limited by knowledge of the friction ratio, which is four orders "
        "of magnitude coarser than the engine's interval, so candidates within ordinary "
        "coefficient scatter of the boundary are a tie and are published as one."
    ),
}
