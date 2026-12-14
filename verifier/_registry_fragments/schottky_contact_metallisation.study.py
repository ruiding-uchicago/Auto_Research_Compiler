#!/usr/bin/env python3
"""Registration fragment for the `schottky_contact_metallisation` study.

`INDEX_ENTRY` is the dict that belongs in the `studies` list of studies/index.json, and
`POSITIVE_STUDY` is the id that belongs in `POSITIVE_STUDIES` in studies/portfolio.py.
This file is standalone because nine agents are adding studies in parallel and cannot all
edit one index; a serial merge step applies it.

This study is the application evidence for the `schottky_contact_transport` engine, whose
own registration fragment is _registry_fragments/schottky_contact_transport.py. Neither
can be merged without the other: portfolio.validate() refuses a registry in which an
engine has no study, and it refuses a study whose decision-path evidence names an engine
that is not registered (such evidence is skipped, and with no other engine on the decision
path the study would then cover nothing).

Nothing here imports the worker or the lane, so it loads under any interpreter.
"""

from __future__ import annotations

POSITIVE_STUDY = "schottky_contact_metallisation"

INDEX_ENTRY = {
    "id": "schottky_contact_metallisation",
    "title": (
        "Which contact metallisation still gives an ohmic contact, and where the ohmic "
        "window closes: a barrier-height x doping surface for n-Si and n-4H-SiC against a "
        "declared 1e-6 ohm cm^2 target, with the window edge banded by the one shelf "
        "constant no gate in the engine constrains"
    ),
    "decision_status": "design_selected",
    "decision_summary": (
        "TWO METALLISATION WINDOWS ARE SELECTED AND FIVE METALLISATIONS ARE PUBLISHED AS "
        "TIES, and which of those two things a candidate lands in is decided by a shelf "
        "constant the engine itself says no gate constrains. A contact metallisation is a "
        "design choice: given a semiconductor, an activated donor density and a "
        "temperature, which zero-field barrier height still delivers an ohmic contact? "
        "329 runs of `schottky_contact_transport` -- 274 supported, 30 contradicted, 25 "
        "out_of_scope -- map rho_c over a barrier x doping surface against a target of "
        "rho_c <= 1.0e-6 ohm cm^2 at 300 K declared before the first run. SELECTED: n-Si "
        "at N_d = 8e19 cm^-3 with any metallisation of phi_b <= 0.70 eV "
        "(rho_c = 3.224777e-07 ohm cm^2), and n-4H-SiC at 1e20 cm^-3 with phi_b <= 0.80 eV "
        "(3.553096e-07). THE WINDOW CLOSES at 0.8320 eV on the selected silicon line and "
        "at 0.9206 eV on the SiC line, each located to a ten-meV step. The silicon window "
        "edge moves 0.521 eV between 1e19 and 8e19 cm^-3, about 0.57 eV per decade of "
        "activated doping, so the tier-1 ceiling is 0.25 eV at 1e19, 0.35 at 2e19, 0.55 at "
        "5e19 and 0.70 at 8e19 cm^-3. WHAT DECIDES THE SELECTION IS NOT THE PUBLISHED "
        "INTERVAL. The engine's interval is a genuine three-rung energy-grid ladder -- "
        "[3.2248086e-07, 3.2247834e-07, 3.2247770e-07] ohm cm^2 at the selected point, a "
        "relative half-width of 4.8903e-06, monotone, non-degenerate, and responsive to "
        "its own knob over two decades (4.0912e-05 at 401 energy points to 3.1484e-07 at "
        "4801, with rho_c unchanged to six figures). IT IS FIVE ORDERS OF MAGNITUDE "
        "NARROWER THAN THE DECISION. The engine's own exclusions state that NO GATE "
        "CONSTRAINS THE ABSOLUTE SCALE OF E_00, i.e. of the tunnelling mass, and that a "
        "30 % error there is worth roughly a factor 8 in rho_c; its reviewer confirmed a "
        "1.3x mutation of E_00 passing 16 of 16 applicable gates with the verdict "
        "`supported`. MEASURED HERE ON THE DESIGN SURFACE rather than asserted: a +30 % "
        "move in the silicon tunnelling mass is a factor 2.096 at the selected point and a "
        "factor 5.27 across the full band at the tie point, and it moves the window edge "
        "from 0.8320 to 0.7403 eV at 8e19 cm^-3 and from 0.6452 to 0.5775 eV at 5e19 -- a "
        "band 0.06 to 0.18 eV wide, comparable to the spread between the silicide barrier "
        "heights a process engineer chooses between, and 0.27 eV wide on 4H-SiC, whose "
        "tunnelling mass the engine calls the least certain entry in its shelf. THE PASS "
        "RULE WAS THEREFORE TIGHTENED BEFORE ANYTHING WAS SELECTED: a metallisation is "
        "selected only if it clears the target at the shelf mass AND at the shelf mass "
        "raised 30 %. Five candidates that clear only at the shelf mass are PUBLISHED AS "
        "TIES, not as passes. The most important is phi_b = 0.60 eV on 5e19 cm^-3 n-Si, "
        "the pairing most likely to be asked about: 6.154957e-07 ohm cm^2 at the shelf "
        "mass, 1.313232e-06 at +30 %, both `supported`, both with every applicable gate "
        "passing and escalation_required = False, and the engine offers the reader no "
        "warning that the narrow interval it publishes is a statement about a quadrature "
        "and not about the answer. TWO THINGS THE RUNS FOUND THAT WERE NOT EXPECTED. "
        "FIRST, THE ENGINE REFUSES THE DEEPEST-OHMIC CORNER OF ITS OWN DESIGN SPACE: the "
        "physical gate `the_contact_rectifies` demands a forward/reverse current ratio at "
        "or above one, and a genuinely ohmic contact does not rectify -- n-Si at 1e20 "
        "cm^-3 and phi_b = 0.30 eV gives rho_c = 7.809491e-09 ohm cm^2, the best contact "
        "anywhere in the grid, with a ratio of 0.709491 and the verdict `contradicted`. 30 "
        "of 329 runs are refused this way and all 30 are in the low-barrier heavily-doped "
        "corner, so the region the engine will certify shrinks exactly as the contact gets "
        "better; the caller's rectification_test_voltage_V knob cannot rescue them, "
        "because the ratio approaches one FROM BELOW as the bias falls (0.9192 at the "
        "clamped 0.370 V down to 0.9529 at 0.01 V) and the threshold itself is not a "
        "caller parameter. The consequence is carried honestly: the minus-30 % mass branch "
        "at the selected doping is entirely refused, so the lower edge of the selected "
        "window's mass band is reported as NOT CERTIFIABLE rather than interpolated from "
        "records the engine declined to stand behind. SECOND, THE III-V HALF OF THE "
        "QUESTION IS WITHDRAWN: n-GaAs above 2e18 cm^-3 and n-In0.53Ga0.47As above 1e18 "
        "cm^-3 are refused out_of_scope on the heavy-degeneracy ceiling, because a "
        "0.041-0.067 m0 density-of-states mass makes the bulk degenerate two decades below "
        "silicon, and every III-V doping a real low-barrier contact uses is outside the "
        "envelope -- n-4H-SiC was added in its place. ALSO MEASURED AND CARRIED INTO THE "
        "RISK FLAGS: the image-force convention is worth a factor 6.029 in rho_c and "
        "0.212 eV of effective barrier at the selected point, so the study's barrier axis "
        "is the ZERO-FIELD barrier and not the quantity a measured I-V returns; "
        "ionised_donor_fraction is exactly 1.0 on 327 of 329 records, so the engine's "
        "donor-ionisation model is asserted rather than solved everywhere in the design "
        "space and its freeze-out gate verified nothing on any selected row; "
        "tunnelling_fraction_of_the_zero_bias_conductance is 1.000000 at every selected "
        "point, so the Richardson gate -- the only gate that sees the absolute prefactor, "
        "and which the engine's corrected exclusions say tests two spellings of that "
        "prefactor rather than the shelf number behind it -- runs on a probe with no "
        "physics in common with the design space; and the supply-function gate inherits "
        "the 1e-4 escape in _wire.reference_gate on all 274 supported records. NOTHING "
        "HERE IS COMPARED WITH A MEASUREMENT. The engine's reference gates confront the "
        "Richardson closed form, the Padovani-Stratton asymptote and analytic limits of "
        "its own quadratures -- its tunnelling-law gate was renamed after review from "
        "`yu_1970_...` to `padovani_stratton_...` precisely so that no reader of a "
        "roll-up records a measurement that was never made -- and this lane holds no "
        "measured rho_c to confront. The ties cannot be broken from inside this engine: "
        "E_00 is DEFINED by the tunnelling mass, both Padovani-Stratton references and the "
        "depletion-field identity read the same shelf entry, and a measurement is what "
        "breaks them. As an unplanned bonus, 26 requests were run twice across different "
        "legs and every one returned an identical result_sha256."
    ),
    "scientific_solvers": [
        "schottky_contact_transport: the bulk Fermi level from the normalised Fermi-Dirac "
        "integral F_{1/2} against Pearson-Bardeen-narrowed donor ionisation, the "
        "depletion-approximation parabolic barrier, the closed-form WKB action through it, "
        "and the transverse-momentum-integrated Tsu-Esaki integral, reported as "
        "1/(dJ/dV) at zero bias in ohm cm^2. 329 runs: the design axes supplied on the "
        "primary grid are barrier_height_eV, donor_density_cm3 and temperature_K and "
        "nothing else, so request.supplied has exactly three keys there and that is what "
        "each evidence item's application_input_bindings records",
        "the same engine's `tunnelling_mass_override` parameter, used as the study's second "
        "axis rather than left at its default. It is the caller-facing form of the hole the "
        "engine's own exclusions name -- 'The override exists precisely so the reader owns "
        "it' -- and moving it +/-30 % over the whole design surface is what separates the "
        "selected metallisations from the published ties",
        "the same engine's `energy_grid_points` knob, swept 401 to 4801 at the selected "
        "point to establish that the published three-rung ladder is a real convergence "
        "measurement (two decades of response) and not a declared bar",
        "the same engine's `image_force_code` branch, run on and off at the selected point "
        "to price the barrier-height convention at a factor 6.029",
        "the engine's own published secondaries, read rather than re-derived: "
        "rho_c_sensitivity_to_barrier_height_factor, "
        "tunnelling_fraction_of_the_zero_bias_conductance, E00_over_kT, "
        "rectification_ratio, depletion_width_nm, peak_electric_field_V_per_cm and "
        "barrier_height_used_eV, which is what makes the image-force and mass levers "
        "measurable without touching the worker",
        "no second engine. `devsim_moscap` and `devsim_fet` have no metal/semiconductor "
        "junction and no tunnelling integral, so there is no independent solver in this "
        "lane that computes rho_c; the independent_validation evidence is therefore a "
        "different REGIME of the same engine (temperature, grid, convention) and is "
        "labelled as such rather than presented as a second opinion",
    ],
    "primary_output": "outputs/decision.json",
    "verification": [
        {"runtime": "lane_python",
         "args": ["-B", "tools/verify_metallisation.py"],
         "timeout_seconds": 600},
    ],
    "claim_boundary": (
        "TWO OHMIC-WINDOW CEILINGS and a located window edge, both in silico, both at "
        "300 K, both on the engine's own shelf constants, and neither compared with any "
        "measurement. SELECTED: n-Si at 8e19 cm^-3 activated donors with a zero-field "
        "barrier at or below 0.70 eV (rho_c = 3.22e-07 ohm cm^2 at the shelf tunnelling "
        "mass, 6.76e-07 at the shelf mass raised 30 %, against a declared 1.0e-6 target), "
        "and n-4H-SiC at 1e20 cm^-3 with a barrier at or below 0.80 eV. The silicon window "
        "closes at 0.8320 eV at the shelf mass and at 0.7403 eV if the tunnelling mass is "
        "30 % heavier. NOT CLAIMED: any named metal -- there is no barrier-height model in "
        "this engine, so a metallisation here is a barrier height and nothing else; any "
        "measured rho_c -- no experimental datum enters this study at any point and the "
        "engine's own reference gates confront closed forms and analytic limits of itself; "
        "any III-V contact -- both shelf III-Vs are refused out_of_scope at every useful "
        "doping and that half of the question is withdrawn; anything above 1e20 cm^-3 in "
        "silicon; anything about interface states, an interfacial oxide, barrier patchiness "
        "or spreading resistance; and any full I-V, ideality factor or anneal recipe. FIVE "
        "METALLISATIONS ARE PUBLISHED AS TIES rather than selected, including the 0.60 eV "
        "on 5e19 cm^-3 pairing that is the most likely thing to be asked, because a 30 % "
        "move in a shelf constant that NO GATE IN THIS ENGINE CONSTRAINS flips them from "
        "pass to fail. The published interval is the energy-grid discretization ladder and "
        "is five orders narrower than that decision; it is reported as the interval "
        "because it is the interval the engine measures, not because it is the bar."
    ),
}

# The study touches no shared file. It creates only files under
# studies/schottky_contact_metallisation/ and this fragment. The merge that registers it
# has to do three things, in one change:
#   1. append INDEX_ENTRY to the `studies` list in studies/index.json;
#   2. append POSITIVE_STUDY to POSITIVE_STUDIES in studies/portfolio.py;
#   3. add ENTRY from _registry_fragments/schottky_contact_transport.py to ENGINES in
#      src/engines.py under the key "schottky_contact_transport".
# Steps 2 and 3 must land together: portfolio.validate() refuses a registry in which an
# engine has no application evidence, and it skips evidence naming an engine that is not
# in ENGINES -- so either alone leaves the portfolio failing.
MERGE_STEPS = (
    "studies/index.json: append INDEX_ENTRY",
    "studies/portfolio.py: append POSITIVE_STUDY to POSITIVE_STUDIES",
    "src/engines.py: add ENTRY from _registry_fragments/schottky_contact_transport.py "
    "under the key 'schottky_contact_transport'",
)
