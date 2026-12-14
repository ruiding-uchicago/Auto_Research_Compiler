#!/usr/bin/env python3
"""Registry fragment for the `oxide_stack_eis` engine.

Merge `ENTRY` into `ENGINES` in `src/engines.py` under the key `oxide_stack_eis`, beside the
other electrochemistry engines (`pyimpspec_eis`, `voltammetry_diffusion`). Nothing else in
`src/` has to change for the engine to run; `SHARED_FILE_EDITS` lists what a LATER, separate
piece of work would need and is deliberately not done here.
"""

from __future__ import annotations

import os
from pathlib import Path

LANE = Path(__file__).resolve().parents[1]
WORKSPACES = Path(
    os.environ.get("PHYSROUTE_WORKSPACES_ROOT", str(LANE.parent))
).expanduser().resolve()
WORKERS = LANE / "workers"


ENTRY = {
    "title": "Oxide-passivated two-electrode impedance spectrum: the nested "
             "Rs + (Rox||Cox) + (Rct||CPE) stack with a bare-area fraction, screened for "
             "Kramers-Kronig consistency and analysed for parameter identifiability",
    "domain": "electrochemistry",
    "interpreter": str(LANE / ".venv-lane" / "bin" / "python"),
    "worker": str(WORKERS / "oxide_stack_eis.py"),
    "library": "none; from-scratch complex circuit algebra, a Boukamp linear "
               "Kramers-Kronig least-squares screen and an SVD identifiability analysis on "
               "numpy",
    "scope": (
        "The forward impedance of a two-electrode cell whose working electrode carries an "
        "oxide film over a fraction (1 - f) of its area. Complex nodal algebra over a "
        "logarithmic frequency sweep for the defective-coating topology "
        "Z = R_s + [f*y_far + (1-f)*y_ox*y_far/(y_ox+y_far)]^-1, with "
        "y_far = 1/R_ct + Q(jw)^alpha and y_ox = 1/R_ox + jw*C_ox, resistances scaling as "
        "1/area and capacitances as area. Confronted with THREE INDEPENDENT REFERENCES, all "
        "three on the circuit algebra: the f = 1 collapse against the independently coded "
        "single-Randles closed form R_s + R_ct/(1 + R_ct Q (jw)^alpha), reproduced to "
        "3.3926e-16 relative over 106 frequencies; the w -> 0 limit against the exact "
        "parallel-conductance closed form R_s + [f/R_ct + (1-f)/(R_ox+R_ct)]^-1, "
        "30958.666592 ohm from a four-rung frequency ladder against 30958.666667 ohm; and the "
        "PUBLISHED HEADLINE NUMBER ITSELF against a scalar-cmath evaluation at the declared "
        "frequency that takes hertz in, applies its own 2*pi, and adds the covered branch as "
        "the series impedance Z_ox + Z_far rather than as the admittance product "
        "y_ox*y_far/(y_ox+y_far), agreeing to 1.23e-16 relative -- 29516.150793974437 ohm "
        "against 29516.15079397444 ohm. That third gate was added after an independent review "
        "found the primary ungated: reading the spectrum at f instead of at 2*pi*f, or scaling "
        "the extracted real part by 1.05, published 30766.21 ohm and 30991.96 ohm with all 17 "
        "worker gates and all 51 lane gates green. The Bazant-Thornton-Ajdari RC-time gate is "
        "NOT a fourth reference and an earlier version of this fragment wrongly called it one: "
        "R_bulk * C_dl = lambda_D L / D is an exact algebraic identity given Nernst-Einstein "
        "and Debye-Huckel, so it is a code-mutation sentinel and is described as one below. A "
        "Kramers-Kronig screen fits a basis of RC elements whose poles are all in the left half "
        "plane, so a large residual is a causality verdict on the spectrum rather than on the "
        "optimiser: 0.000516 % on the passive default set against 3.983 % for the declared "
        "negative-resistance control, and the separation has since been mapped over every "
        "reachable non-causal configuration -- minimum 3.11 % worst residual across 15 of "
        "them, against a passive maximum of 0.0015 % over 4 to 300 points per decade -- so "
        "there is no milder non-passivity that slips under the 1 % tolerance and no "
        "false-failure region either."
    ),
    "exclusions": [
        "FORWARD ONLY. This engine generates a spectrum from declared elements and never "
        "fits one. It does not take a measured or digitised impedance spectrum, it does not "
        "estimate circuit elements from data, and nothing in the record is a fitted value. A "
        "reader looking for R_ct extracted from an experiment is looking at the wrong engine, "
        "and the follow-on that would provide it is named in SHARED_FILE_EDITS.",
        "The identifiability analysis is a statement about what a spectrum COULD determine, "
        "computed from the Jacobian at the declared elements and a declared noise level. It "
        "is not a fit, it has no residual, and its standard errors are Cramer-Rao lower "
        "bounds under Gaussian relative noise: a real fit with a real optimiser on real data "
        "will do worse, never better.",
        "The published interval is a sensitivity to a DECLARED input tolerance on the "
        "elements the analysis measures as unidentifiable. It is not a confidence interval, "
        "it contains no measurement noise, and it says nothing about whether the circuit "
        "topology is the right one for the electrode.",
        "The bare-area fraction is a geometric area weighting on lumped elements, not a "
        "pore model. There is no pore geometry, no transmission line down a pore, no "
        "current distribution across the electrode and no coupling between neighbouring bare "
        "patches. A spectrum this engine reproduces does not establish that the film is "
        "broken over that fraction of the area: f is correlated with Q at -1.0000 on the "
        "default set, because the bare branch depends only on the product f*Q.",
        "No diffusion impedance. There is no Warburg tail and no finite-length diffusion "
        "element, so a mass-transport-limited low-frequency arc is outside this; "
        "`pyimpspec_eis` carries a semi-infinite Warburg coefficient and "
        "`voltammetry_diffusion` solves the transport problem properly.",
        "The CPE is a phenomenological constant-phase element, not a derived distribution of "
        "relaxation times. Its Q has units of S s^alpha and is NOT a capacitance; no "
        "effective capacitance is reported from it, because which of the Brug, "
        "Hsu-Mansfeld and pore-model conversions applies depends on the physical origin of "
        "the dispersion and this engine does not know it.",
        "NO INDEPENDENT REFERENCE CONSTRAINS THE ELECTROLYTE BLOCK, AND NO GATE PRETENDS TO. "
        "The `the_bazant_thornton_ajdari_rc_time_is_recovered` gate compares R_bulk * C_dl "
        "against tau_c = lambda_D L / D and measures 0.0 relative error at a declared 1e-6 "
        "tolerance, which sounds like a confrontation and is not one: Nernst-Einstein "
        "sigma = 2 n z^2 e^2 D/(k_B T) and Debye-Huckel lambda_D^2 = eps k_B T/(2 z^2 e^2 n) "
        "together give sigma = eps D/lambda_D^2 exactly, so the two sides are the same "
        "expression and agreement is algebra. An independent review confirmed <= 3.3e-16 over "
        "six randomised electrolytes with every input varied. The gate is kept because it does "
        "catch coding errors in the block -- dropping the 2 in the Debye length, substituting "
        "the Debye time for tau_c, dropping the two-electrode series-capacitance factor, and "
        "three of the reviewer's own mutations -- but it constrains no physical constant. WHAT "
        "A PLAUSIBLE ERROR THERE IS WORTH: exactly zero in the published observable. No "
        "electrolyte quantity enters the spectrum. R_s, R_ox, C_ox, R_ct, Q and alpha are all "
        "declared by the caller, so a wrong permittivity, diffusivity, concentration or "
        "temperature cannot move "
        "`real_impedance_at_declared_frequency_ohm` by one bit. An error of a factor k in "
        "lambda_D moves exactly two things: the lambda_D/L ratio in the "
        "`the_double_layer_is_thin_compared_to_the_cell` envelope gate, by k, which can flip a "
        "run between in-scope and out_of_scope at the declared 0.01 ceiling; and the derived "
        "`diffuse_layer_capacitance_F_per_cm2` secondary, by 1/k. An error of a factor k in "
        "the conductivity moves `bulk_resistance_ohm` by 1/k and therefore the "
        "warning-grade-only `the_declared_series_resistance_matches_the_electrolyte_block` "
        "ratio. Those secondaries and that envelope ceiling are the whole exposure, and a "
        "reader who needs a trustworthy interfacial capacitance should not take it from here.",
        "The electrolyte block -- Debye length, Nernst-Einstein conductivity, diffuse-layer "
        "capacitance, bulk resistance -- is the Debye-Huckel linear limit of "
        "Poisson-Nernst-Planck for a symmetric binary electrolyte. There is no Stern layer, "
        "no Gouy-Chapman nonlinearity at high polarisation, no specific adsorption and no "
        "ion-ion correlation, so it is a scale-setting and internal-consistency check and not "
        "a prediction of the interfacial capacitance of a real electrode.",
        "Linear response at one small-signal amplitude. There is no DC bias, no potential "
        "dependence of any element, and therefore no statement about corrosion rate, "
        "polarisation resistance at a stated overpotential, or film growth under bias.",
        "No temperature dependence of the circuit elements. The temperature enters the "
        "electrolyte block only; R_s, R_ox, C_ox, R_ct and Q are whatever the caller "
        "declares at whatever temperature they were measured.",
        "`non_passive_control = 1` produces a deliberately NON-CAUSAL spectrum as a negative "
        "control for the Kramers-Kronig screen. Its impedance values are not physics and "
        "must not be read as a prediction about anything; the run exists to be rejected.",
    ],
    "params": {
        # -------------------------------------------------------------- the circuit elements
        "series_resistance_ohm":
            ("ohm", 12.0, 0.0, 1e9, 0.1, 1e6,
             "R_s: uncompensated electrolyte plus lead resistance. The electrolyte block "
             "derives 2L/(sigma A) independently and a warning gate compares the two; 8.32 "
             "ohm derived against the 12.0 declared here"),
        "oxide_resistance_ohm":
            ("ohm", 4.0e4, 1e-9, 1e12, 1.0, 1e9,
             "R_ox: the film's ionic/electronic leakage resistance, referred to the FULL "
             "electrode area; the covered branch carries it as R_ox/(1-f). HARD LOWER BOUND "
             "RAISED FROM 0.0 TO 1e-9 ohm after an independent review: R_ox = 0 is a SHORT, "
             "the worker's admittance form used to map 1/R -> 0.0 there, which is an OPEN, and "
             "the nested ladder returned 110011.999 ohm against the closed form's correct 2212 "
             "ohm -- a factor of 50 on an input this table called admissible. The worker now "
             "also refuses it in `element_values_are_physically_signed`, so the refusal does "
             "not depend on the lane reaching this bound first. 1e-9 ohm is nine orders below "
             "any real film, so nothing physical is excluded; a genuinely shorted film is the "
             "bare_area_fraction = 1 limit, which this engine does model"),
        "oxide_capacitance_F":
            ("F", 8.0e-9, 1e-18, 1.0, 1e-12, 1e-4,
             "C_ox: the film's geometric capacitance at full electrode area. Measured least "
             "identifiable of the seven elements on the default sweep, relative standard "
             "error 1.33 at 1 % noise"),
        "charge_transfer_resistance_ohm":
            ("ohm", 2200.0, 1e-9, 1e12, 1.0, 1e9,
             "R_ct: faradaic charge-transfer resistance at full electrode area, shared by "
             "the bare and covered branches. HARD LOWER BOUND RAISED FROM 0.0 TO 1e-9 ohm for "
             "the same reason as R_ox: zero is a short, the admittance form read it as an open, "
             "and at R_ct = 0 both the collapse and the DC reference gates failed -- an input "
             "declared admissible here had to be rescued by a reference gate downstream. An "
             "infinitely fast faradaic reaction is not this circuit; it degenerates the "
             "R_ct||CPE branch into the CPE alone and leaves the identifiability analysis "
             "describing six elements while reporting seven"),
        "double_layer_cpe_magnitude_S_s_alpha":
            ("S s^alpha", 4.0e-5, 1e-18, 1.0, 1e-12, 1e-1,
             "Q in Y = Q(jw)^alpha for the double layer. This is NOT a capacitance and has "
             "units of S s^alpha; it equals C_dl in farads only at alpha = 1"),
        "cpe_exponent":
            ("-", 0.88, 0.05, 1.0, 0.6, 1.0,
             "alpha: 1 is an ideal capacitor, 0.5 a semi-infinite diffusion-like phase. "
             "Hard lower bound 0.05 rather than 0 because Y = Q(jw)^0 is a pure conductance "
             "and degenerate with 1/R_ct; the soft floor 0.6 is where a depressed arc stops "
             "being interpretable as double-layer dispersion"),
        "bare_area_fraction":
            ("-", 0.02, 0.0, 1.0, 0.0, 0.2,
             "f: fraction of the electrode area where the film is absent. 0 is the fully "
             "covered nested stack, 1 the single Randles arc used by the collapse reference "
             "gate. The soft ceiling 0.2 is where 'a film with defects' stops being a "
             "description of the electrode"),
        # --------------------------------------------------------------------- the sweep
        "frequency_min_Hz":
            ("Hz", 0.01, 1e-8, 1e6, 1e-3, 1e3,
             "lowest swept frequency; the DC-limit ladder is anchored two decades below the "
             "circuit's slowest corner and not here, so this does not decide that gate"),
        "frequency_max_Hz":
            ("Hz", 1.0e5, 1.0, 1e12, 1e2, 1e7,
             "highest swept frequency; the high-frequency-intercept gate fails if the film "
             "capacitance has not shorted by here"),
        "points_per_decade":
            ("-", 15, 4, 300, 7, 60,
             "sweep density. The primary observable is evaluated in closed form at the "
             "declared frequency and does not depend on it; the Kramers-Kronig screen and "
             "the Jacobian do"),
        "declared_frequency_Hz":
            ("Hz", 1.0, 1e-8, 1e12, 1e-3, 1e5,
             "the frequency the primary observable is read at, which must lie inside the "
             "swept window or the run is refused: a number published with no screening "
             "behind it is worse than no number"),
        # ------------------------------------------------------------- the electrolyte block
        "electrolyte_concentration_mol_per_L":
            ("mol/L", 0.1, 1e-9, 20.0, 1e-4, 5.0,
             "symmetric binary electrolyte concentration; sets the Debye length and the "
             "Nernst-Einstein conductivity. The soft ceiling 5 M is where Debye-Huckel "
             "linearisation stops meaning anything"),
        "ion_valence":
            ("-", 1, 1, 4, 1, 3,
             "z for a z:z electrolyte; enters the Debye length as z and the conductivity "
             "as z^2"),
        "relative_permittivity":
            ("-", 78.3, 1.0, 300.0, 20.0, 100.0,
             "static relative permittivity of the solvent; 78.3 is water at 298.15 K"),
        "ion_diffusivity_m2_per_s":
            ("m^2/s", 1.6e-9, 1e-14, 1e-6, 1e-11, 1e-8,
             "ambipolar ion diffusivity; 1.6e-9 is roughly aqueous KCl. Cancels out of the "
             "Bazant-Thornton-Ajdari identity and is therefore not what that gate tests"),
        "cell_half_gap_m":
            ("m", 5.0e-4, 1e-9, 1.0, 1e-6, 1e-1,
             "L: half the electrode separation. Sets the bulk resistance and, with the Debye "
             "length, whether a lumped circuit describes the cell at all"),
        "electrode_area_cm2":
            ("cm^2", 1.0, 1e-8, 1e4, 1e-3, 100.0,
             "geometric electrode area, used only to turn the areal electrolyte quantities "
             "into the lumped ohms and farads the consistency gate compares against"),
        "temperature_K":
            ("K", 298.15, 1.0, 1000.0, 250.0, 350.0,
             "temperature of the electrolyte block. The declared circuit elements carry no "
             "temperature dependence, so this does not move the spectrum"),
        # ------------------------------------------- identifiability and the published interval
        "assumed_relative_noise":
            ("-", 0.01, 1e-9, 1.0, 1e-3, 0.1,
             "relative measurement error per frequency assumed when the Jacobian is inverted "
             "into standard errors. It scales every standard error linearly and decides which "
             "elements the interval is built from; it is an assumption and is named as one"),
        "identifiability_threshold_relative":
            ("-", 0.25, 1e-6, 1e6, 0.05, 1.0,
             "an element whose relative standard error exceeds this is declared not "
             "identifiable and enters the published sensitivity interval. 0.25 = 'determined "
             "to within a quarter of its own value'"),
        "element_tolerance_relative":
            ("-", 0.05, 1e-9, 1.0, 0.01, 0.3,
             "the tolerance propagated through the spectrum, one unidentifiable element at a "
             "time, to produce the published interval. The interval's width is this number "
             "times a measured derivative, so it is the one declared input the interval "
             "depends on and it is the caller's to set"),
        # ------------------------------------------------------ tolerances the gates read
        "kramers_kronig_residual_tolerance_percent":
            ("%", 1.0, 0.0, 1000.0, 0.1, 5.0,
             "worst linear-Kramers-Kronig residual, in percent of |Z|, above which the "
             "spectrum is declared non-causal. Measured 0.000516 % on the passive default "
             "set and 3.983 % on the negative-resistance control. The floor has since been "
             "mapped and the 1 % default sits in a genuine gap: over every reachable "
             "non-causal configuration -- non_passive_control = 1 crossed with "
             "bare_area_fraction 0 to 0.5 and |R_ct| from 20 ohm to 1e6 ohm -- the MINIMUM "
             "worst residual is 3.11 %, all 15 failing at >= 3.1x the tolerance, while passive "
             "spectra at 4, 5, 6, 7, 8, 10, 15, 60 and 300 points per decade never exceed "
             "0.0015 %. There is no milder non-passivity reachable through any exposed knob "
             "and no false-failure region"),
        "single_randles_collapse_tolerance_relative":
            ("-", 1e-12, 0.0, 1.0, 1e-15, 1e-9,
             "agreement required between the nested algebra at f = 1 and the independently "
             "coded single-Randles closed form; the two reach 3.3926e-16, which is "
             "double-precision rounding"),
        "declared_point_agreement_tolerance_relative":
            ("-", 1e-12, 0.0, 1.0, 1e-15, 1e-9,
             "agreement required between the PUBLISHED headline number and "
             "`declared_point_closed_form`, the independent scalar-cmath evaluation at the "
             "declared frequency, and between the published sensitivity interval and the "
             "envelope recomputed from the recorded excursions. Measured 1.23e-16 and 0.0 on "
             "the defaults, which is double-precision rounding. This is the tolerance on the "
             "two gates added after an independent review found the primary observable and the "
             "published interval confronted by nothing: it is a code-agreement bar between two "
             "routes, so it belongs at machine precision and not at a physical tolerance"),
        "rc_time_identity_tolerance_relative":
            ("-", 1e-6, 0.0, 1.0, 1e-12, 1e-4,
             "agreement required between R_bulk * C_dl and the Bazant-Thornton-Ajdari "
             "tau_c = lambda_D L / D; measured 0.0. NOT A REFERENCE TOLERANCE: the two sides "
             "are algebraically identical given Nernst-Einstein and Debye-Huckel, so this bar "
             "can only be breached by a coding error in the electrolyte block. See the "
             "exclusion that says so and names what such an error is worth in the observable"),
        "minimum_resolved_dispersion_fraction":
            ("-", 0.05, 0.0, 1.0, 0.01, 0.5,
             "fraction of the closed-form DC-to-R_s real span the swept window must actually "
             "cover, or the run is out of scope: a flat |Z| is trivially causal and carries "
             "no information about the circuit. A 30-100 kHz window on the default circuit "
             "covers 1.05e-4 of it and is refused"),
        "debye_length_to_gap_ratio_max":
            ("-", 0.01, 0.0, 1.0, 1e-6, 0.1,
             "largest lambda_D/L for which a lumped R_s in series with a lumped C_dl is the "
             "thin-double-layer limit of Poisson-Nernst-Planck. Above it the "
             "tau_D << tau_c << tau_L ordering fails and the run is refused"),
        "series_resistance_agreement_factor":
            ("-", 3.0, 1.0, 1e12, 2.0, 10.0,
             "how far the declared R_s may sit from the electrolyte block's own 2L/(sigma A) "
             "before the mismatch is graded a warning. A judgement, not a physical bound: R_s "
             "legitimately absorbs contact and lead resistance"),
        # -------------------------------------------------------------- controls and knobs
        "dc_ladder_decades_per_rung":
            ("-", 2.0, 0.5, 6.0, 1.0, 3.0,
             "decades between rungs of the four-rung DC-limit ladder. Wider rungs converge "
             "further but make the ladder's own last step a worse estimate of what remains"),
        "non_passive_control":
            ("-", 0.0, 0.0, 1.0, 0.0, 1.0,
             "set to 1 to use -R_ct instead of R_ct: a declared negative resistance that puts "
             "a pole in the right half plane and that the Kramers-Kronig gate must reject. "
             "Note that the passivity and non-inductive gates both PASS on it at the default "
             "f = 0.02, so this control is what distinguishes the causality screen from the "
             "cheap ones"),
    },
    "observable": ("real_impedance_at_declared_frequency_ohm", "ohm"),
}


SHARED_FILE_EDITS = [
    "src/artifacts.py: add an `impedance_spectrum` artifact kind WITH A CONTENT SCHEMA, "
    "because the inverse problem -- fitting a measured or digitised spectrum and reporting "
    "elements with a fit_interval -- is the obvious follow-on to this forward engine and is "
    "deliberately not built here. Note that `validate_artifact` already accepts any "
    "non-empty string as `kind`, so intake would APPEAR to work with no edit at all; that is "
    "the reason the edit is needed rather than a reason to skip it. The schema has to check "
    "what silently ruins an impedance import: strictly monotone frequencies with no "
    "duplicates, equal-length arrays, and above all the DECLARED SIGN CONVENTION OF THE "
    "IMAGINARY PART, since half the field publishes -Im(Z) and a spectrum read with the wrong "
    "sign is inductive everywhere, fails the passivity and Kramers-Kronig screens, and looks "
    "exactly like a non-causal measurement. A declared noise model belongs there too, because "
    "the identifiability analysis in this engine currently takes the noise level as a declared "
    "parameter and a fit should take it from the data.",
    "src/engines.py: add the `oxide_stack_eis` key with the ENTRY above, beside "
    "`pyimpspec_eis` and `voltammetry_diffusion` in the electrochemistry block. This is the "
    "ordinary registration edit the registry documentation describes, not a "
    "change to any shared logic.",
    "src/engines.py (SEPARATE, and not required by this engine): `pyimpspec_eis` declares "
    "the interpreter `pyimpspec` environment, which does not exist "
    "on this machine, and `pyimpspec` is importable in no interpreter here, so its "
    "Kramers-Kronig and Z-HIT legs cannot run at all. That engine is either repointed or "
    "marked unavailable; `oxide_stack_eis` does not replace it, because it has no Warburg "
    "element and answers a different question.",
    "src/contract.py, `decide_verdict` (OBSERVED, NOT REQUIRED BY THIS ENGINE, AND "
    "DELIBERATELY NOT APPLIED): a failed gate of kind `numerical` maps to `inconclusive`, and "
    "that is the mapping a wrong PUBLISHED PRIMARY now lands on. Verified: with the extraction "
    "line mutated to read the spectrum at f instead of at 2*pi*f, "
    "`the_published_primary_matches_the_independent_point_closed_form` and "
    "`the_published_primary_lies_on_the_screened_spectrum` both fail, the verdict is "
    "`inconclusive`, and the record's observable field still carries the wrong 30766.21 ohm "
    "beside it. `inconclusive` is defensible -- the arithmetic disagreed, so nothing was "
    "established -- but a reader who reads the value and not the verdict reads a wrong number. "
    "Two things a later, separate piece of work might weigh: whether a gate that confronts the "
    "PUBLISHED OBSERVABLE (as opposed to a solver's internal convergence) should map to "
    "`contradicted`, and whether `build_result` should blank the observable value when such a "
    "gate fails. Both are shared-contract decisions affecting every engine in the lane, so "
    "neither is made from inside one worker. Nothing in `oxide_stack_eis` depends on the "
    "answer: the gates fire, the verdict is not `supported`, and the disagreement is in the "
    "gate detail and in the `declared_point_reference` diagnostic either way.",
    "src/semantics.py (OPTIONAL, and only once a second engine reports one): "
    "`real_impedance_at_declared_frequency_ohm` and this engine's derived "
    "`diffuse_layer_capacitance_F_per_cm2` currently take engine-local identities, which is "
    "the fail-closed default and is correct while nothing else in the lane produces them. "
    "`sheet_gate_capacitance` reports an areal capacitance and the two are NOT "
    "interchangeable -- one is a diffuse-layer capacitance in an electrolyte, the other a "
    "gate-stack capacitance -- so curating a handoff between them would be a mistake, and "
    "this line exists to record that the mistake was considered and declined.",
]
