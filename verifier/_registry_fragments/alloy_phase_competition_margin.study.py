#!/usr/bin/env python3
"""Registry fragment for the application study `alloy_phase_competition_margin`.

`INDEX_ENTRY` is the dict that belongs in `studies/index.json` under `studies`, and
`POSITIVE_STUDY` is the id that belongs in `studies/portfolio.py`'s `POSITIVE_STUDIES`.
This study is the application evidence that lets `alloy_formation_hull` be registered at
all: `portfolio.validate()` refuses a registry in which any engine has no study using it.

Merge order matters only in that both edits belong in the SAME change as the engine's own
registration -- an engine with a study and no ENTRY covers nothing, and an ENTRY with no
study fails `registered engines lack application evidence`.
"""

from __future__ import annotations

POSITIVE_STUDY = "alloy_phase_competition_margin"

INDEX_ENTRY = {
    "id": "alloy_phase_competition_margin",
    "title": "Which binary composition to cast as a single-phase disordered solid solution, "
             "chosen on the signed 0 K competing-phase margin of eleven nominated "
             "compositions against the convex hull of everything each one competes with",
    "decision_status": "design_selected",
    "decision_summary": (
        "ONE COMPOSITION IS SELECTED: Cu-25 at.% Ni, as a disordered fcc substitutional "
        "solid solution, at a competing-phase margin of +7.322 meV/atom above the convex "
        "hull of its own competing phases. Eleven compositions were nominated across the "
        "three fcc-parent systems the engine declares and both elements were required at 25 "
        "at.% or more -- a solid-solution alloy, not a dilute doping. The ranking is the "
        "engine's signed margin, lowest first, because that margin IS the 0 K driving force "
        "toward decomposing or ordering into something else. NOTHING IN THE CANDIDATE SET "
        "SITS BELOW ITS HULL: every margin is positive, which is the expected answer at 0 K "
        "and is why the selection is the least-penalised composition and not a discovery of "
        "a stable random alloy. THE SELECTION IS RESOLVED BY THE ENGINE'S OWN MEASURED "
        "INTERVAL AND BY NOTHING ELSE: the separation to the runner-up (Cu-37.5 at.% Ni, "
        "+16.603) is 9.281 meV/atom against a combined seed half-width of 1.028 meV/atom, "
        "9.0x. THE THREE-SEED INTERVAL WAS THEN SHOWN TO BE A FLOOR RATHER THAN A MEASURE: "
        "an independent triple of Monte Carlo seeds on the selected composition returned "
        "+8.475 meV/atom, 1.153 away from the first triple and 9x its own published "
        "half-width of 0.124, so this study publishes the SIX-SEED envelope 7.157..10.138 "
        "and the selection survives it -- the envelope's high edge still sits 5.86 meV/atom "
        "below the runner-up's own interval. DOUBLING THE CELL from 16 to 32 sites moves the "
        "selected margin by 0.98 meV/atom (13 %), 9x smaller than the separation. WHAT IS "
        "PUBLISHED AS A TIE IS PUBLISHED AS A TIE: Ni-75 at.% Al and Ti-25 at.% Al differ by "
        "3.26 meV/atom against a combined half-width of 12.07 and are not ordered against "
        "each other, and the one adjacent pair the second potential REVERSES (Cu-50 at.% Ni "
        "against Cu-75 at.% Ni, separated by only 1.18x their combined interval) is "
        "published as unresolved rather than ranked. THE AGREEMENT THAT MATTERS IS AT THE "
        "TOP AND IT HOLDS: SevenNet 7net-0, evaluated as a single point on the UMA "
        "geometries, also places Cu-25 at.% Ni lowest (+15.682 against +18.225 for the "
        "runner-up), even though its absolute discrepancy on that candidate is 8.36 "
        "meV/atom -- comparable to the separation, which is why the ranking and not the "
        "absolute value is what this study claims. THE ALUMINIDES ARE REJECTED BY AN ORDER "
        "OF MAGNITUDE, correctly and without being told: equiatomic Ni-Al as a random solid "
        "solution sits +243.340 meV/atom above its hull because B2 NiAl is what that "
        "composition forms, and that number is the engine's reference case, reproduced here "
        "to 1.2e-04 meV/atom of the value its independent reviewer recomputed from a "
        "from-scratch convex envelope. BEFORE ANY CANDIDATE WAS RANKED, THE DEFECT THAT "
        "WOULD HAVE MADE THE RANKING MEANINGLESS WAS CHECKED: the engine's reviewer found "
        "that its sign-agreement gate had no dead band and flipped the lane verdict between "
        "`supported` and `inconclusive` on byte-identical input. It is fixed, and this study "
        "re-ran that exact case twice -- both runs return `supported` with "
        "+5.9604645663569045e-05 meV/atom, identical to every digit, with the sign gate "
        "reporting not_applicable inside its dead band instead of grading float noise. Both "
        "records are kept and the pair is re-checked by this study's verification, so a "
        "regression in that gate fails the study rather than silently reordering its "
        "candidates. WHAT THE SELECTED NUMBER IS NOT CONFRONTED WITH IS ANY MEASUREMENT: "
        "Cu-Ni has no published prototype band in the engine's table, its calorimetric "
        "solid-solution band is only read within composition_tolerance of equiatomic, and at "
        "x_Ni = 0.25 that gate reports not_applicable. The nearest external check in the "
        "study is the equiatomic run, +0.0260 eV/atom inside a band of +0.01..+0.15 -- a "
        "different composition. AND THE WINDOW DOES SOME OF THE WORK: the Cu-Ni margin falls "
        "monotonically toward the Cu-rich end over the sampled grid, so the 25 at.% floor is "
        "what stops the selection running to a dilute alloy. What the records decide, and a "
        "window cannot fake, is the choice between the two edges: Cu-rich beats Ni-rich by "
        "19.7 meV/atom against a combined half-width of 0.39."),
    "scientific_solvers": [
        "alloy_formation_hull: elemental references and declared ordered prototypes (B2, "
        "L1_0, L1_2 at A3B and AB3) relaxed in positions and cell on the UMA-S-1p1 `omat` "
        "head, a pymatgen PhaseDiagram over PDEntry cell totals as the prototype hull, and "
        "the nominated composition realised as a quasirandom solid solution by a "
        "from-scratch Metropolis search on the squared Warren-Cowley short-range-order "
        "parameters of the first two neighbour shells -- scored against that hull from "
        "OUTSIDE it. 15 records, all `supported`",
        "SevenNet 7net-0 inside the same engine, as a single-point second opinion on the "
        "geometries UMA relaxed: it supplies the sign-agreement gate and the "
        "model-discrepancy secondary, and it is what makes the ranking's stability under a "
        "change of potential a measurement rather than a hope",
        "the engine's own replicate ladder over Monte Carlo seeds, which is the only "
        "interval this study quotes, plus an independent second triple of seeds and a "
        "32-site cell run by this study to test what that interval covers",
        "a from-scratch brute-force convex lower envelope written in "
        "tools/verify_alloy_margin.py -- no pymatgen, no shared code with the engine -- "
        "which rebuilds the hull every published margin is measured against from the "
        "prototype energies in the same record",
    ],
    "primary_output": "outputs/decision.json",
    "verification": [
        {
            "runtime": "lane_python",
            "args": ["-B", "tools/verify_alloy_margin.py"],
            "timeout_seconds": 600,
        }
    ],
    "claim_boundary": (
        "ONE COMPOSITION, chosen among eleven on the signed 0 K competing-phase margin of a "
        "quasirandom fcc solid solution against a PROTOTYPE hull, on the UMA-S-1p1 `omat` "
        "head with SevenNet 7net-0 as a single-point second opinion. No temperature, no "
        "entropy in the observable, no solvus, no miscibility-gap boundary, no kinetics, no "
        "processing route, no defect or grain structure, no mechanical or corrosion "
        "property. The hull is the declared prototype set only and is knowingly missing real "
        "phases in both aluminide systems, which makes those margins FLOORS. Magnetism is "
        "nowhere: Fe-Cr was refused by the engine as magnetically unstated and nickel's own "
        "ferromagnetism is unrepresented in the selected composition. No experimental value "
        "is reproduced anywhere in this study except the equiatomic Cu-Ni mixing enthalpy, "
        "and the selected composition is not that one."),
}
