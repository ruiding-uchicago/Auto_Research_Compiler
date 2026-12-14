#!/usr/bin/env python3
"""Registration fragment for the study that applies `oxide_stack_eis`.

The serial merge step appends INDEX_ENTRY to `studies/index.json` and adds
POSITIVE_STUDY to `POSITIVE_STUDIES` in `studies/portfolio.py`. Nothing else in the lane
has to change for this study; `oxide_stack_eis` itself is registered from
`_registry_fragments/oxide_stack_eis.py`, and the two edits belong in the SAME change
because `portfolio.validate` refuses a registry in which an engine has no application.
"""

POSITIVE_STUDY = "oxide_layer_impedance_discrimination"

INDEX_ENTRY = {
    "id": "oxide_layer_impedance_discrimination",
    "title": (
        "Which single impedance frequency, and at which declared electrode condition, tells "
        "an oxide-dominated electrode from a charge-transfer-dominated one when the two have "
        "the same dc polarisation resistance"
    ),
    "decision_status": "design_selected",
    "decision_summary": (
        "ONE MEASUREMENT SETTING IS SELECTED: read the real part of the impedance at 1.0 Hz, "
        "on an electrode whose bare-area fraction is DECLARED at or below 0.02. A cell that "
        "reads 31 kohm of polarisation resistance at an oxide-covered electrode is equally "
        "consistent with a passivating film carrying that resistance and with a sluggish "
        "faradaic reaction carrying it, and the two call for opposite interventions. The two "
        "candidates were therefore built DC-MATCHED -- an intact film (R_ox 40 kohm, R_ct 2.2 "
        "kohm) against a leaky film with a slow reaction (R_ox 4 kohm, R_ct 27.04 kohm), with "
        "R_s, C_ox, Q, alpha and the bare-area fraction held identical and the second's R_ct "
        "solved so that both closed-form dc real impedances are 30958.6666 ohm to 2.4e-9 "
        "relative. A dc or polarisation-resistance reading therefore separates them by exactly "
        "zero, and the choice of frequency is the whole content of the selection. Ranked over "
        "235 supported forward runs (of 236; the one contradicted run is named in risk_flags) on S(f) = |dRe Z| / (sum of the two half-widths), where each "
        "half-width is THE ENGINE'S OWN measured sensitivity interval -- the envelope of Re Z "
        "over the elements its SVD identifiability analysis places above a 0.25 relative "
        "standard error at 1 % assumed noise, each perturbed by the declared 5 % element "
        "tolerance -- the decade grid from 0.01 Hz to 100 kHz and a 0.1-decade refinement both "
        "put the maximum at 1.0 Hz: 23939.7 ohm of separation against a 446.12 ohm half-width "
        "on the film electrode (1.511 % of 29516.15 ohm) and 0.0012 ohm on the faradaic one, "
        "i.e. 53.66 half-widths, with the LOW end of one interval still 23499.8 ohm above the "
        "HIGH end of the other. THE DELIVERABLE IS A BAND, NOT A POINT: every frequency from "
        "0.5 to 1.585 Hz keeps at least 90 % of that margin, so a lock-in need only be set "
        "within a factor of 3.2. WHERE IT DOES NOT WORK IS PUBLISHED AS A TIE RATHER THAN AS A "
        "SMALL MARGIN: S crosses 1 between 16 kHz (1.016) and 20 kHz (0.839), and at 31.6 kHz "
        "the separation is 0.13 ohm against a combined half-width of 0.24 ohm with the two "
        "intervals overlapping outright -- above 20 kHz these two mechanisms are not separable "
        "by this measurement. The kilohertz region is the trap: the oxide corner sits at 497 Hz "
        "and looks like the obvious place to interrogate a film, but at 1 kHz both electrodes "
        "have fallen to within a few hundred ohm of R_s and the separation is 54 ohm. ACROSS "
        "THE ELECTRODE-CONDITION TIER 1 Hz is the best decade-grid frequency for every "
        "non-degenerate condition, S falling 184.5 (bare area 0.005), 53.7 (0.02), 26.8 (0.05), "
        "15.9 (0.1), 7.5 (0.2, the engine's own soft ceiling for calling the electrode a film "
        "with defects), so the test survives the whole tier. bare_area_fraction = 0 LOOKS best "
        "at 26,203 half-widths and is excluded by pre-registration as an artefact: with the bare "
        "branch absent the fraction has an exactly zero Jacobian column, the pseudo-inverse "
        "gives it variance 0, it is ranked the most identifiable of the seven elements and never "
        "enters the perturbed set, so the interval collapses to 0.335 ohm -- a vanishing "
        "denominator, not a better electrode. THE MARGIN WAS SWEPT OVER THE INTERVAL KNOBS "
        "RATHER THAN QUOTED AT THEIR DEFAULTS: element tolerance 0.01 to 0.30 gives S from 268 "
        "to 7.9 (the dominant element changing from bare_area_fraction to R_ct), assumed noise "
        "0.001 to 0.1 gives 52,497 to 24.7, so the smallest margin reachable through any "
        "declared setting is 7.9. THE SELECTION IS CONDITIONAL ON A DECLARED COVERAGE AND THE "
        "CONFOUND IS MEASURED, NOT WAVED AT: the film electrode's own 1 Hz reading runs from "
        "41760 ohm at zero bare area to 4158 ohm at 0.4 and CROSSES the faradaic candidate's "
        "5576 ohm at a bare-area fraction of 0.288, bracketed by archived records at 0.28 "
        "(5721.6 ohm) and 0.29 (5547.8 ohm) -- only 1.44x above the engine's own soft ceiling. "
        "No spectrum can close that gap, because the engine's exclusion measures f correlated "
        "with Q at -1.0000: the bare branch depends only on the product f*Q. TWO DEFECTS AN "
        "INDEPENDENT REVIEW OF THE ENGINE FOUND ARE CARRIED INTO THE RISK FLAGS BECAUSE THEY "
        "ARE THIS STUDY'S FOUNDATION, NOT FOOTNOTES. The published primary was UNGATED: reading "
        "the spectrum at f instead of 2*pi*f published 30766.21 ohm and scaling the extracted "
        "real part by 1.05 published 30991.96 ohm, each with all 17 worker and all 51 lane "
        "gates green and verdict supported. The published interval -- the denominator of every "
        "number above -- was ungated too: a flat primary +/- 1.5 % band passed everything, and "
        "the gate that was supposed to catch it was not merely weak but unfalsifiable. Both are "
        "now gated, to 1.2e-16 and 0.0 relative, and BOTH GATES ARE AGREEMENTS BETWEEN TWO "
        "ROUTES THROUGH THE SAME FILE: no measured impedance confronts either number, and since "
        "this study's observable is a DIFFERENCE of two such numbers, an extraction error common "
        "to both runs would cancel here and be invisible. What does carry the circuit algebra is "
        "the f = 1 collapse against an independently coded single-Randles closed form (3.39e-16) "
        "and the dc limit against the parallel-conductance closed form (2.4e-9), which is why "
        "the DC-matching rule is stated against the closed form. The Bazant-Thornton-Ajdari RC "
        "gate is NOT a third reference -- it is an exact algebraic identity given "
        "Nernst-Einstein and Debye-Huckel, and no electrolyte quantity enters the observable at "
        "all. AND NOTHING HERE HAS MEASURED A SPECTRUM: the engine is forward-only, both "
        "electrodes are declared circuits, and the claim has the form IF an electrode is one of "
        "these two circuits THEN 1 Hz separates them. The negative control is kept in the "
        "evidence: non_passive_control = 1 at the selected setting returns `contradicted` with "
        "`kramers_kronig_consistent` failed at 3.983 % against a 1 % tolerance, while the "
        "selected passive run measures 0.000516 % -- and on that control the passivity and "
        "non-inductive gates both PASS, so the causality screen is the only thing that catches "
        "it."
    ),
    "scientific_solvers": [
        "oxide_stack_eis: the forward impedance of the nested Rs + (Rox||Cox) + (Rct||CPE) "
        "stack with a bare-area fraction, evaluated in closed form at the declared frequency, "
        "screened for Kramers-Kronig consistency and analysed for parameter identifiability by "
        "SVD. 236 runs, every one of them archived; 235 supported and 1 the declared "
        "non-causal control, which is contradicted on purpose",
        "the engine's own `sensitivity_interval`, used as the ranking denominator rather than "
        "as a caveat: the measured excursion envelope over the elements its identifiability "
        "analysis declares unidentifiable, swept over both of the knobs that set it "
        "(assumed_relative_noise, element_tolerance_relative) instead of taken at their defaults",
        "the engine's own `dc_real_impedance_closed_form_ohm` secondary, used to construct the "
        "comparator pair: the second electrode's charge-transfer resistance was solved so that "
        "the closed-form dc real impedance is unchanged, which is what makes the selection a "
        "choice of frequency rather than a resistance reading",
        "tools/verify_discrimination.py, which recomputes the ranking, the band, the tier, both "
        "knob ladders and the confound crossing from the archived records and was demonstrated "
        "failing on six mutations, including a record whose observable was altered with both "
        "its own hash and its evidence hash re-stamped"
    ],
    "primary_output": "outputs/decision.json",
    "verification": [
        {
            "runtime": "lane_python",
            "args": ["-B", "tools/verify_discrimination.py"],
            "timeout_seconds": 300,
        }
    ],
    "claim_boundary": (
        "A MEASUREMENT SETTING -- one frequency and one declared electrode condition -- for "
        "telling an oxide-dominated electrode from a charge-transfer-dominated one when the two "
        "have the same dc polarisation resistance, ranked in units of the engine's own "
        "sensitivity interval over 235 supported forward runs (of 236; the one contradicted run is named in risk_flags). NO SPECTRUM WAS MEASURED OR "
        "FITTED: the engine is forward-only, both electrodes are declared circuits, and no "
        "element value here is an estimate of anything real. The uncertainty is a sensitivity to "
        "a declared 5 % element tolerance on the elements the engine's own SVD analysis measures "
        "as unidentifiable -- not a confidence interval, not instrument noise, and not a "
        "statement that the topology is right for any electrode. The discrimination is "
        "CONDITIONAL on a declared bare-area fraction: at 0.288 an intact film reads the same "
        "selected number as the faradaic alternative, and no spectrum can determine that "
        "fraction because it enters only as the product f*Q. Above 20 kHz the study publishes a "
        "TIE rather than a selection. No diffusion impedance, no dc bias, no temperature "
        "dependence of any element, no pore geometry, no corrosion rate, no film thickness and "
        "no coverage measurement."
    ),
}
