#!/usr/bin/env python3
"""Registration fragment for the study `saw_layer_thickness_selection`.

The serial merge step appends `INDEX_ENTRY` to `studies/index.json`'s `studies` list and
adds `POSITIVE_STUDY` to `POSITIVE_STUDIES` in `studies/portfolio.py`. Nothing else in the
shared tree is touched by this study; the engine it applies,
`_registry_fragments/saw_layered_dispersion.py`, carries its own ENTRY and its own list of
shared-file edits.

This study is the application evidence for `saw_layered_dispersion`: 39 records under
`results/`, of which `outputs/decision.json` cites 16 -- eleven supported decision-path
records, one independent-validation record and four negative controls -- all produced by the
worker through the fragment's own ENTRY. All 39 were regenerated against the engine's round-3
build and pass `contract.verify()`; the per-record hash accounting is in
`outputs/decision.json::provenance.cross_build_check`.
"""

POSITIVE_STUDY = "saw_layer_thickness_selection"

INDEX_ENTRY = {
    "id": "saw_layer_thickness_selection",
    "title": (
        "Which film and how thick, to land an existing silicon (001)/[100] SAW mask on "
        "500.0 MHz: three (layer, thickness) pairs on the declared 4000 m/s target, ranked "
        "by the thickness tolerance each one demands, with zinc oxide excluded and "
        "poly(methyl methacrylate) refused at its own operating point"
    ),
    "decision_status": "design_selected",
    "decision_summary": (
        "ONE FILM AND ONE THICKNESS ARE SELECTED, out of a shortlist of three that all reach "
        "the target, and the reason the selected one is not the one the pre-registered "
        "criterion ranks first is published rather than smoothed over. THE DESIGN PROBLEM: a "
        "Rayleigh-mode delay line is already committed to a silicon (001) wafer, [100] "
        "propagation and one mask with an 8.000 um interdigital period, so the only free "
        "parameters left are which film to deposit and how thick. The bare surface wave "
        "there is 4918.913175 m/s, which would put that mask near 615 MHz; the declared "
        "target is 4000.000 m/s exactly -- the same period times 500.0 MHz -- so the film "
        "has to slow the surface by 18.7 percent. THE FRONTIER, solved by secant on the "
        "engine's f*h to within 0.006 m/s of the target in every case: FUSED SILICA at f*h = "
        "1301.32 m/s, a 2602.640 nm film, 4000.001453 m/s; GOLD at f*h = 61.543 m/s, a "
        "123.086 nm film, 4000.005529 m/s; ALUMINIUM at f*h = 1002.99 m/s, a 2005.980 nm "
        "film, 4000.002365 m/s. Every one is a `supported` run with the engine's own "
        "measured two-solver interval attached, 0.0125 to 0.0380 m/s wide (3.1e-06 to "
        "9.5e-06 relative). THE RANKING IS A MEASURED THICKNESS TOLERANCE, NOT A TASTE: each "
        "film's logarithmic thickness sensitivity S = |d ln v / d ln(f*h)| is measured from "
        "three independent supported runs on a pre-registered 0.9 / 1.1 stencil, giving gold "
        "0.224002, fused silica 0.274264, aluminium 0.399067, each with an interval "
        "propagated from the engine's own published widths (9.5e-05, 4.0e-05, 1.2e-04). IT "
        "IS NOT A TIE AND THE ENGINE'S OWN INTERVAL SAYS SO: the closest pair is separated by "
        "374 times the combined interval and the next by 791 times. THE TWO TOLERANCE MODELS "
        "DISAGREE, AND THAT IS THE DECISION. On the pre-registered proportional criterion "
        "gold wins by a factor 1.22. But the candidates' thicknesses differ by 21x, and for "
        "the same 0.1 percent frequency error (500 kHz at 500 MHz) the ABSOLUTE thickness "
        "budget is 0.548 nm of gold against 9.453 nm of fused silica and 5.028 nm of "
        "aluminium -- a factor of 17 the other way. Writing a deposition error as an "
        "absolute nm floor a plus a fraction p of the target thickness, gold is preferred "
        "only while a < 29.3 * p nm, i.e. a floor below 0.29 nm at p = 1 percent, which no "
        "deposition and metrology chain has. So FUSED SILICA AT 2602.640 nm IS SELECTED, the "
        "criterion change is declared with both rankings and the crossover published, and a "
        "reader whose process error really is proportional with no floor has every number "
        "needed to select gold instead. TWO CANDIDATES ARE REMOVED FOR TWO DIFFERENT "
        "REASONS, and both removals are records. Diamond is the SIGN CONTROL: it raises the "
        "velocity to 5608.255772 m/s, above the bare substrate, so no thickness of it reaches "
        "a target below the substrate's own value. Poly(methyl methacrylate) REACHES the "
        "target region -- 4078.615521 m/s at f*h = 355 m/s, supported -- and then the engine "
        "REFUSES the run at the target: at f*h = 363 m/s the_wavenumber_fixed_point_converged "
        "fails and the iterate, 4002.157686 m/s, is suppressed. The pre-registered rule is "
        "that a suppressed iterate is never used, so PMMA is not on the shortlist. THE "
        "FAILING GATE'S OWN EXPLANATION USED TO BE WRONG ON THAT REQUEST, and this study is "
        "what measured it: it blamed two branches inside one scan cell, while the same record "
        "reports a 296.36 m/s root gap against a "
        "1.751 m/s scan spacing -- 169 cells, with the root-separation gate PASSING -- and a "
        "probe at 6000 scan points and 24 tracking rungs -- "
        "double and 2.4x the study settings -- reproduced the same refusal and the same "
        "suppressed value to 1.2e-08. The engine's round-3 revision withdrew that sentence: "
        "the gate now names both candidate causes and prints the root gap, the scan spacing "
        "and their ratio on every run. Re-verified on the same request after the change: same "
        "`inconclusive`, same suppressed 4002.1576859349507 m/s, and the detail now reads "
        "'296.3566356361671 m/s against a scan spacing of 1.750822264081753 m/s, i.e. 169 "
        "cells'. See FINDINGS/F1 and its round-3 addendum. ZINC OXIDE, the film a SAW engineer reaches for first, "
        "IS EXCLUDED BEFORE THE FIRST JOB RAN and no record in this study uses it: its "
        "hexagonal branch of the Voigt map was wrong-silent when the engine was reviewed (a "
        "3 percent error in c13 returned `supported` with zero failed gates and the velocity "
        "wrong by 3.96e-04, 26x that run's own half-width), the reference leg added in "
        "response reads the same shelf constants it is checking, and ZnO's device value is "
        "the piezoelectric coupling this purely elastic engine does not model at all. THE "
        "INTERVAL IS THE ENGINE'S OWN AND IT WAS TESTED, NOT ASSUMED: re-running the selected "
        "point with the SAFE half-space truncated at 12 wavelengths instead of 6, 24 elements "
        "per wavelength instead of 16 and 4 mesh levels moved the velocity by -5.7e-05 m/s, "
        "0.005 of its published half-width, and NARROWED the interval 3.59x -- the width is "
        "dominated by the truncation depth exactly as the engine's own documentation claims, "
        "so it is conservative. WHAT THE INTERVAL DOES NOT COVER is stated in the same "
        "breath: both solvers share the Voigt-to-tensor map, so the spread is blind to a "
        "wrong elastic constant, and the engine's own cubic benchmark leg deviates from the "
        "tabulated silicon surface-wave velocity by 4.24e-04 -- 136x the published "
        "half-width, 1.70 m/s at the target, 212 kHz of absolute centre-frequency placement, "
        "or 4.0 nm of equivalent silica thickness, which is 42 percent of the selected film's "
        "own 0.1 percent budget. That term is common-mode across the three candidates, which "
        "is why the RANKING rests on the 3e-06 spread while the ABSOLUTE frequency placement "
        "does not. THE DIRECTION IS PINNED TO [100] because the engine declares that no "
        "reference leg covers the in-plane rotation of the stiffness tensor, and this study's "
        "own records show why that matters: azimuth 30 is refused outright on the "
        "mirror-plane gate, and the azimuth-45 ([110]) request is `supported` at "
        "4038.374858429629 m/s -- 0.96 percent away from the 4000.0014534910497 m/s the same "
        "film and thickness give at azimuth 0, with no reference leg confronting either -- "
        "while its verdict rests entirely on the bookkeeping of a check that cannot run: "
        "reverting one clause of the engine's zero-thickness-limit gate on a scratch copy "
        "turns a sibling azimuth-45 request from `inconclusive` into `contradicted` without "
        "moving the velocity a digit. That record is retained as the boundary of the claim and "
        "is not on the decision path. NOTHING HERE IS A DEVICE PREDICTION: no transducer, no "
        "metallisation, no piezoelectricity, no loss, no Q, no temperature coefficient, no "
        "film stress, and 86.6 percent of the mode energy sits inside a film whose deposited "
        "density will not be the shelf's bulk value. 500.0 MHz is v divided by the period, "
        "and gold -- the pre-registered criterion's winner -- is also the most acoustically "
        "lossy of the three in a way this engine cannot see, which is one more reason the "
        "selection did not follow it."
    ),
    "scientific_solvers": [
        "saw_layered_dispersion: a from-scratch Stroh 6x6 partial-wave solver (sorted "
        "complex Schur invariant subspace for the radiation condition, QR-stabilised matrix "
        "exponential across the layer) cross-checked on every call against a from-scratch "
        "1-D semi-analytical finite-element eigensolver, with the published interval being "
        "the spread between the two widened over the SAFE depth-mesh ladder",
        "the engine's four pinned reference legs, which run on materials the caller cannot "
        "choose and fired on all 39 records of this study -- median relative errors "
        "re-measured after the round-3 regeneration: the isotropic Rayleigh secular "
        "root on fused silica (3.32e-09, range 1.78e-09 to 3.68e-09), the Love closed form "
        "for gold over fused "
        "silica (2.17e-09, range 2.17e-09 to 4.03e-09, graded at a round-3 "
        "love_limit_tolerance of 1e-06 where round 2 used 1e-04), the tabulated silicon "
        "(001)/[100] surface-wave velocity "
        "(4.241e-04 on every record, the number that bounds absolute frequency placement) and "
        "the exact "
        "transversely-isotropic secular equation on the shelf's hexagonal row (3.35e-09, "
        "range 2.51e-09 to 5.65e-09)",
        "a secant solve on the engine's frequency-thickness product, three to four supported "
        "runs per candidate, landing every candidate within 0.006 m/s of the declared "
        "4000.000 m/s target",
        "a three-point 0.9 / 1.1 stencil in f*h per candidate, which is what makes the "
        "thickness sensitivity a measured quantity with an interval rather than a slope read "
        "off the engine's interval-free group-velocity secondary",
        "the engine's own gates as the accept/reject rule: the_wavenumber_fixed_point_"
        "converged is what removed poly(methyl methacrylate), and "
        "the_sagittal_plane_is_a_mirror_plane_of_both_media is what closed the azimuth sweep",
    ],
    "primary_output": "outputs/decision.json",
    "verification": [
        {
            "runtime": "lane_python",
            "args": ["-B", "tools/verify_saw_selection.py"],
            "timeout_seconds": 300,
        }
    ],
    "claim_boundary": (
        "THREE (film, thickness) PAIRS THAT PUT AN EXISTING SILICON (001)/[100] MASK ON 500.0 "
        "MHz, one of them selected, with the thickness tolerance each demands. Fused silica "
        "2602.640 nm is the selection; gold 123.086 nm and aluminium 2005.980 nm are the "
        "alternatives. What is claimed is a PHASE VELOCITY of the fundamental sagittal branch "
        "of a flat, bare, lossless, stress-free, perfectly welded single layer on a "
        "half-space at one frequency-thickness product, plus the measured thickness "
        "sensitivity of that velocity. NOT A DEVICE PREDICTION: no interdigital transducer, "
        "no metallisation, no piezoelectric coupling and no K^2, no loss, no Q, no "
        "temperature coefficient, no film stress, no leaky or pseudo-surface branch -- so "
        "500.0 MHz is v divided by the period, not a predicted centre frequency, and loss and "
        "K^2, which usually decide a real film choice, are outside the engine. The direction "
        "is pinned to [100] because the rotated stiffness tensor is covered by no reference "
        "leg; [110] is not offered, and the azimuth-45 record is retained only as a boundary. "
        "Zinc oxide is EXCLUDED, for the hexagonal-coverage and piezoelectricity reasons in "
        "the risk flags. PMMA reaches the target region but the engine refuses the run at the "
        "target, so it is not on the shortlist and its suppressed velocity is not used. "
        "Diamond cannot reach the target at any thickness and is the sign control. The "
        "ranking rests on a two-solver spread of about 3e-06 relative, 136x narrower than "
        "the engine's own 4.24e-04 deviation from the tabulated silicon velocity: the "
        "ORDERING of the films is solid, the ABSOLUTE frequency placement is only as good as "
        "the elastic-constant table, and the candidate set is four slow rows of a seven-row "
        "shelf and not a survey of deposit-able films."
    ),
}
