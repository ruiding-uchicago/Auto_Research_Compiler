#!/usr/bin/env python3
"""Registry fragment for the `polymer_solvent_miscibility` engine.

Merge `ENTRY` into `ENGINES` in `src/engines.py` under the key
`polymer_solvent_miscibility`, and put the two shelf-bound helpers beside
`_colorimetry_shelf_bounds()`. `SHARED_FILE_EDITS` is empty: this engine needs no new
artifact kind, no adapter, no semantics entry and no cross-parameter gate.
"""

from __future__ import annotations

import os
from pathlib import Path

LANE = Path(__file__).resolve().parents[1]
WORKERS = LANE / "workers"


def _polymer_solvent_shelf_bounds() -> tuple[int, int]:
    """Highest polymer and solvent code the engine's own shelf actually carries.

    Derived rather than written down, the same way `_raspa_library_bounds()` and
    `_colorimetry_shelf_bounds()` are, so that adding a row to `POLYMERS` or `SOLVENTS`
    in `workers/polymer_solvent_miscibility.py` widens the declared parameter domain with
    it instead of leaving a code that resolves but is refused.

    The ceiling is `max(...)` and not `len(...)`, because codes are pinned once and a
    future shelf may have holes in it.

    That module's top-level imports are stdlib plus numpy, which the lane interpreter has
    (`_colorimetry.py` relies on the same thing); scipy is imported inside the worker body
    so it is not touched here. If it cannot be read for any reason -- a box with no numpy,
    a missing worker -- the registry falls back to the shipped 10 polymers and 16 solvents
    rather than failing to import.
    """
    import importlib.util

    try:
        spec = importlib.util.spec_from_file_location(
            "_polymer_solvent_shelf_bounds",
            str(WORKERS / "polymer_solvent_miscibility.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return max(module.POLYMERS), max(module.SOLVENTS)
    except Exception:                                    # noqa: BLE001
        return 9, 15


POLYMER_CODE_MAX, SOLVENT_CODE_MAX = _polymer_solvent_shelf_bounds()


ENTRY: dict = {
    "title": "Dissolution boundary of a semi-crystalline polymer in a binary solvent "
             "mixture, from Flory-Huggins with a Flory melting-point-depression criterion "
             "and a declared chi",
    "domain": "polymer_solution_thermodynamics",
    "interpreter": str(LANE / ".venv-lane" / "bin" / "python"),
    "worker": str(WORKERS / "polymer_solvent_miscibility.py"),
    "library": "none; from-scratch Flory-Huggins on a shelved handbook table of crystal "
               "thermodynamics and Hansen parameters",
    "scope": (
        "Flory's melting-point-depression criterion for a crystalline polymer in "
        "equilibrium with the amorphous phase it melts into, "
        "1/T - 1/Tm_c = (R Vu / (dH_u V1)) (phi1_eff - chi_mix(T) phi1_eff^2), solved for "
        "the temperature at which dissolution first becomes thermodynamically allowed. "
        "Tm_c is the Gibbs-Thomson melting point of a lamella of declared thickness, "
        "Tm0 (1 - 2 sigma_e / (dH_v l)); phi1_eff = phi1 / (phi1 + (1 - Xc) phi2) is the "
        "diluent fraction of the amorphous phase alone, because the crystal is "
        "impenetrable to solvent; and the binary diluent enters through ideal volume "
        "additivity for V1 and the single-liquid (Scott) mixing rule "
        "chi_mix = psi_A chi_PA + psi_B chi_PB - psi_A psi_B chi_AB, with "
        "chi_i(T) = chi_ref[(1 - f_H) + f_H T_ref/T]. Every chi is DECLARED by the caller "
        "at 298.15 K and none is predicted. Crystal thermodynamics (Tm0, dH_u, Vu, rho_c, "
        "sigma_e) and Hansen parameters come from a 10-polymer, 16-solvent handbook shelf "
        "carried inside the worker; the boundary is algebraic in 1/T and the published "
        "value is the closed form, confronted in every run with an own-written bisection "
        "tolerance ladder, with scipy.optimize.brentq, with the exact zero-diluent limit, "
        "with the classical van 't Hoff cryoscopic limit, with the shelf's published heat "
        "of fusion recovered through the literature's own Flory-plot inversion (which is "
        "blind to Tm_c by construction, because it fits (1/Tm - 1/Tm_c)/phi1), with an "
        "independently written Gibbs-Thomson solve of the lamellar melting point, with the "
        "two exact crystallinity limits of phi1_eff, and with the requirement that a pure "
        "solvent declared two different ways give the identical boundary."
    ),
    "exclusions": [
        "CHI IS DECLARED, NOT PREDICTED, AND NO ACTIVITY COEFFICIENT IS COMPUTED ANYWHERE. "
        "This engine cannot tell you whether a solvent is good for a polymer; it tells you "
        "what follows from a chi you supply. The uncertainty it publishes is the size of "
        "that dependence and not the accuracy of the boundary against an experiment.",
        "There is NO confrontation with a published, measured (Tm, phi1) melting-point "
        "depression pair for a real polymer/solvent system. The reference gates confront "
        "handbook equilibrium melting points and heats of fusion, the exact cryoscopic "
        "limit, the mixing rule's endpoints, the two exact crystallinity limits, the "
        "pure-solvent invariance of the mixing rules and an independently written "
        "Gibbs-Thomson solve -- every one of which is a limit of this engine's own "
        "equations or a shelf constant it was handed. The only second OPINION in the record "
        "is the Hansen regular-solution chi, and that is a two-parameter correlation. "
        "Anyone quoting a boundary from this engine as validated against experiment is "
        "quoting something that was not done.",
        "The Flory-plot inversion leg does NOT test the Gibbs-Thomson melting point. It "
        "fits (1/Tm - 1/Tm_c)/phi1 against phi1, so an error in Tm_c divides out of it to "
        "first order -- demonstrated by execution: a flipped Gibbs-Thomson sign and a "
        "dropped rho_c both pass it. It confronts k = R Vu/(dH_u V1), the Vu/V1 ratio, the "
        "mixed molar volume and the fit, against a handbook heat of fusion. Earlier text "
        "here and in the worker called it a confrontation of the whole chain; that claim "
        "was wrong and has been removed.",
        "Every gate in this engine that can FAIL on the chi model is graded against "
        "`chi_model_spread_tolerance_K`, which is a declared bar and not a measurement. The "
        "coverage gate that asks whether the caller's declared chi band contains the Hansen "
        "estimate is graded no worse than a WARNING, because a caller can make it green by "
        "declaring a looser chi_uncertainty -- which also widens the published interval, so "
        "grading it a failure rewarded exactly the wrong move. The failable confrontation "
        "is the spread between the two chi models, which does not read chi_uncertainty at "
        "all.",
        "EQUILIBRIUM THERMODYNAMICS ONLY. Nothing here is a dissolution RATE, a swelling "
        "front velocity, an induction time or a stirring condition. A boundary temperature "
        "at which dissolution is allowed is routinely 20-40 K below the temperature at "
        "which a real pellet actually goes into solution in an hour, and this engine has "
        "no kinetics with which to close that gap.",
        "The crystal phase is PURE POLYMER and impenetrable to solvent. Solvent-induced "
        "crystallisation, solvate or clathrate crystal forms, and cocrystals with the "
        "diluent are all outside this: each of them changes which crystal is melting and "
        "therefore changes Tm0 and dH_u, which are shelf constants here.",
        "The lamella thickness is DECLARED and is not solved for. There is no crystal "
        "growth model, no Lauritzen-Hoffman kinetics, no lamellar thickness distribution "
        "and no annealing history, so the Gibbs-Thomson term is as good as the thickness "
        "the caller supplies -- and it is not a small term: it is 12.73 K of the default "
        "case, and it enters as 1/l.",
        "NO GATE CONSTRAINS sigma_e OR THE LINEARISED GIBBS-THOMSON FORM, AND HERE IS WHAT "
        "THAT IS WORTH. The lamellar melting point Tm_c = Tm0 (1 - 2 sigma_e/(dH_v l)) is "
        "now confronted with an independently written solve of the same equation -- which "
        "catches a flipped sign (21.5 K on the defaults) and a dropped rho_c (6.9 K on "
        "PVDF/NMP) and is why those two mutations no longer survive -- but that leg is a "
        "REDUNDANT IMPLEMENTATION, not an independent physical reference. The basal fold "
        "surface energy sigma_e is a shelf constant marked approximate on six of the ten "
        "rows and enters Tm_c linearly: on the defaults the whole depression is 12.73 K, so "
        "a 30 % error in sigma_e -- the honest spread of published values -- is 3.8 K in "
        "the reported boundary, TWICE the published 1.80 K half-width, and nothing in this "
        "engine would flag it. The linearised form itself is confronted with no "
        "thickness-resolved measured melting point either. A caller who needs the lamellar "
        "term to be right must bring their own sigma_e and their own thickness.",
        "Xc is a DECLARED degree of crystallinity, constant in temperature. A real "
        "semi-crystalline polymer melts over a range and its crystallinity falls as it "
        "does; this model evaluates one composition against one crystal population.",
        "NO LCST, no closed-loop miscibility, no pressure dependence and no concentration "
        "dependence of chi. chi(T) here is strictly A + B/T, which is a UCST-only form: it "
        "falls monotonically with temperature, so a system whose solubility DECREASES on "
        "heating -- poly(ethylene oxide) in water is the obvious one, and it is on the "
        "shelf -- is outside what this engine can represent and its boundary will be the "
        "wrong side of the real one.",
        "The single-liquid mixing rule collapses a ternary Flory-Huggins problem onto one "
        "effective chi, so the polymer cannot partition preferentially into one of the two "
        "solvents. Preferential adsorption and cosolvency driven by local composition are "
        "outside it, and the -psi_A psi_B chi_AB cross term is the only place where a "
        "mixture is allowed to behave unlike its components.",
        "Ideal volume additivity for the mixed solvent's molar volume, and a "
        "volume-fraction average for its Hansen parameters. Both are the standard rules "
        "and neither is exact; an excess volume of mixing is not modelled.",
        "Infinite-dilution chain statistics: the melting criterion drops the 1/N term, so "
        "no molecular weight enters it. degree_of_polymerization is used ONLY for the "
        "spinodal, where it is the leading finite-chain correction.",
        "The amorphous-phase stability check is a SPINODAL and not a binodal. A composition "
        "between the binodal and the spinodal is metastable, not stable, and this engine "
        "will call it stable. The refusal it does make -- above the spinodal -- is a "
        "refusal you can rely on; the pass is weaker than it sounds.",
        "The handbook shelf was NOT re-derived by this lane. Each row carries its own "
        "`provenance` string, and four of the ten polymers are marked approximate because "
        "their published equilibrium melting point or heat of fusion spans a real range. "
        "PVA's Tm0 is an extrapolation past its own decomposition temperature.",
        "The miscibility-gap shelf covers eight water-plus-non-polar pairs and nothing "
        "else. A pair that is not on it is treated as fully miscible and the record says so "
        "in `miscibility_shelf_hit`; a real gap this engine has not been told about will "
        "pass the composition gate and be averaged over two phases without complaint.",
    ],
    "params": {
        # name: (unit, default, hard_lo, hard_hi, soft_lo, soft_hi, description)
        "polymer_code": ("-", 0, 0, POLYMER_CODE_MAX, 0, POLYMER_CODE_MAX,
                         f"semi-crystalline polymer on the shelf inside "
                         f"workers/polymer_solvent_miscibility.py, codes "
                         f"0..{POLYMER_CODE_MAX}. Each row carries Tm0, dH_u per repeat "
                         f"unit, the amorphous repeat-unit molar volume, the crystal "
                         f"density, a fold surface energy and three Hansen parameters, "
                         f"plus a provenance string saying how firm it is"),
        "solvent_a_code": ("-", 0, 0, SOLVENT_CODE_MAX, 0, SOLVENT_CODE_MAX,
                           f"first solvent, codes 0..{SOLVENT_CODE_MAX}; molar volume at "
                           f"298 K and three Hansen parameters"),
        "solvent_b_code": ("-", 6, 0, SOLVENT_CODE_MAX, 0, SOLVENT_CODE_MAX,
                           f"second solvent, codes 0..{SOLVENT_CODE_MAX}. Setting it equal "
                           f"to solvent_a_code is the legitimate way to run a PURE solvent: "
                           f"the mixing rule then reduces to that solvent's own chi "
                           f"identically at any composition"),
        "solvent_a_volume_fraction": ("-", 0.70, 0.0, 1.0, 0.0, 1.0,
                                      "volume fraction of solvent A WITHIN THE SOLVENT "
                                      "PHASE, not within the whole system. The hard bounds "
                                      "are the objective ones for a volume fraction; the "
                                      "envelope gate that refuses a composition inside a "
                                      "known liquid-liquid miscibility gap is what narrows "
                                      "this in practice and it is shelf-driven, not a bound"),
        "polymer_volume_fraction": ("-", 0.05, 0.0, 1.0, 0.005, 0.30,
                                    "overall polymer volume fraction phi2. Hard bounds "
                                    "include 0 and 1 so the envelope gate that refuses a "
                                    "non-interior fraction is reachable and can be made to "
                                    "fail on demand; the soft ceiling is where a dilute "
                                    "Flory-Huggins treatment of a semi-crystalline polymer "
                                    "stops describing a solution and starts describing a "
                                    "plasticised gel"),
        "crystallinity": ("-", 0.60, -1.0, 2.0, 0.0, 0.95,
                          "degree of crystallinity Xc as a volume fraction of the polymer. "
                          "It enters through the amorphous-phase enrichment phi1_eff = "
                          "phi1/(phi1 + (1-Xc) phi2), because the crystal is impenetrable "
                          "to solvent. THE HARD BOUNDS ARE DELIBERATELY WIDER THAN THE "
                          "PHYSICAL RANGE: the refusal for a crystallinity outside [0, 1] "
                          "lives in a named envelope gate where a reader can see the "
                          "reasoning, not in a bound that refuses before dispatch and says "
                          "only 'outside the hard domain'. Same reason nafion_water_"
                          "diffusion allows seed_count = 1"),
        "lamella_thickness_nm": ("nm", 20.0, 0.1, 1e4, 3.0, 200.0,
                                 "crystal lamella thickness in the Gibbs-Thomson term "
                                 "Tm_c = Tm0 (1 - 2 sigma_e/(dH_v l)). NOT a small "
                                 "correction: at the default 20 nm polyethylene's melting "
                                 "point falls 12.7 K below its equilibrium 414.6 K. The "
                                 "soft floor is where linearised Gibbs-Thomson stops being "
                                 "valid at all; below it the run is warned and, once the "
                                 "term reaches unity, refused by a named envelope gate"),
        "fold_surface_energy_mJ_per_m2": ("mJ/m^2", 0.0, 0.0, 500.0, 0.0, 200.0,
                                          "basal fold surface energy sigma_e. 0 means "
                                          "UNDECLARED and the shelf's own value for the "
                                          "polymer is used, which is the row most often "
                                          "marked approximate; declaring it overrides the "
                                          "shelf and the record says which was used"),
        "chi_polymer_solvent_a": ("-", 0.40, -5.0, 50.0, -0.5, 2.0,
                                  "Flory-Huggins chi between the polymer and solvent A, AT "
                                  "298.15 K, referenced to the mixed-solvent molar volume. "
                                  "DECLARED, not predicted: this is the parameter the "
                                  "published uncertainty is a sensitivity to. The soft "
                                  "ceiling is the theta-and-a-bit region; above about 1 a "
                                  "high-molecular-weight polymer does not dissolve at any "
                                  "composition and the run will say so rather than report "
                                  "a number"),
        "chi_polymer_solvent_b": ("-", 0.40, -5.0, 50.0, -0.5, 2.0,
                                  "the same for solvent B, at 298.15 K"),
        "chi_solvent_a_solvent_b": ("-", 0.0, -5.0, 50.0, -1.0, 2.0,
                                    "solvent-solvent chi in the single-liquid rule's cross "
                                    "term -psi_A psi_B chi_AB. This is the ONLY term that "
                                    "lets a mixture behave unlike its components -- "
                                    "cosolvency, where two non-solvents dissolve what "
                                    "neither does alone, is entirely this term. At 0 the "
                                    "mixing rule is linear and the endpoint reference gate "
                                    "cannot discriminate the psi_A psi_B weighting, which "
                                    "the gate's own detail states"),
        "chi_enthalpic_fraction": ("-", 0.5, 0.0, 1.0, 0.0, 1.0,
                                   "the fraction f_H of each declared chi that scales as "
                                   "1/T, so chi(T) = chi_ref[(1-f_H) + f_H T_ref/T] with "
                                   "T_ref = 298.15 K. At 0 chi is temperature-independent, "
                                   "the Flory plot is exactly linear and the chi-recovery "
                                   "gate is machine precision; at 1 chi is purely "
                                   "enthalpic. This form is UCST-only -- chi falls "
                                   "monotonically with T -- so it cannot represent an LCST"),
        "chi_uncertainty": ("-", 0.05, 0.0, 5.0, 0.0, 0.3,
                            "the caller's declared allowance on chi, propagated through the "
                            "boundary solve by re-solving with BOTH polymer-solvent chi "
                            "values shifted coherently, which is the worst case for a mixed "
                            "solvent. THIS IS WHAT THE PUBLISHED INTERVAL IS. At 0 the "
                            "observable carries not_established with the reason and the "
                            "engine does NOT fall back on a floor -- a pre-registered "
                            "band is an assumed error bar and there is no member of "
                            "UNCERTAINTY_KINDS for one. 0.05 is the order of a chi read off "
                            "a Flory plot; it is not a measurement made by this lane"),
        "degree_of_polymerization": ("-", 1000.0, 1.0, 1e7, 50.0, 1e5,
                                     "repeat units per chain, used ONLY in the spinodal "
                                     "chi_s = 0.5(1/phi1 + 1/(m phi2)) with m = N Vu/V1. "
                                     "The melting criterion itself drops the 1/N term, so "
                                     "the boundary is molecular-weight independent here and "
                                     "this parameter cannot move it"),
        "temperature_search_low_K": ("K", 200.0, 1.0, 2000.0, 150.0, 400.0,
                                     "lower edge of the range the boundary is reported "
                                     "inside. A boundary outside the declared range is a "
                                     "named envelope refusal and is NOT extrapolated, "
                                     "because a dissolution temperature the experiment "
                                     "cannot reach is not an answer to the question asked"),
        "temperature_search_high_K": ("K", 800.0, 1.0, 2000.0, 300.0, 900.0,
                                      "upper edge of that range. The soft ceiling is above "
                                      "the equilibrium melting point of every polymer on "
                                      "the shelf (PTFE, 605 K) and well below where any of "
                                      "them survives chemically"),
        "hansen_entropic_chi": ("-", 0.34, 0.0, 2.0, 0.2, 0.6,
                                "the entropic constant in the INDEPENDENT chi estimate "
                                "chi_H = chi_s0 + a V1 (dDelta)^2/RT, whose boundary the "
                                "published interval is widened onto. 0.34 is the "
                                "conventional value for a polymer solution; the soft window "
                                "spans the range different authors use, and the point of "
                                "the second estimate is that it uses no declared chi at all"),
        "hansen_prefactor": ("-", 1.0, 0.0, 5.0, 0.5, 1.0,
                             "the coefficient a in that estimate. 1.0 is plain "
                             "regular-solution theory on Hansen's quadratic form; values "
                             "near 0.6 are what correlations fitted to polymer solutions "
                             "prefer, which is itself a statement about how firm this "
                             "second estimate is"),
        "chi_model_spread_tolerance_K": ("K", 20.0, 0.0, 1000.0, 5.0, 100.0,
                                         "boundary-temperature spread between the declared "
                                         "chi and the INDEPENDENT Hansen estimate above "
                                         "which the run is graded a FAILURE, with a warning "
                                         "band from half of it upwards, because past that "
                                         "width which chi model was used decides the answer "
                                         "rather than modifying it. THIS IS THE ONLY "
                                         "FAILABLE CONFRONTATION OF THE CHI MODEL AND IT "
                                         "DOES NOT READ chi_uncertainty: the default was "
                                         "40 K, which an independent review measured at 22x "
                                         "the 1.86 K spread of the reference case, and it "
                                         "is 20 K here -- the size of the kinetic gap the "
                                         "exclusions already name, and a bar that fails on "
                                         "measured inputs (PET/DMSO at 54.95 K, "
                                         "PLLA/1,4-dioxane at 50.28 K, PEO/water at "
                                         "297.92 K) while passing the sensible ones "
                                         "(defaults 1.86 K, PVDF/NMP 2.86 K, iPP/decalin "
                                         "4.20 K, iPS/chloroform 7.73 K)"),
        "van_t_hoff_relative_tolerance": ("-", 1e-3, 0.0, 1.0, 1e-8, 1e-2,
                                          "agreement required in the dilute limit against "
                                          "the classical cryoscopic closed form "
                                          "R Tm_c^2 x1/dH_u. Measured on the defaults: "
                                          "1.192e-06, and the residual is the "
                                          "linearisation itself, which is O(dT/Tm_c)"),
        "heat_of_fusion_recovery_relative_tolerance": ("-", 1e-3, 0.0, 1.0, 1e-8, 1e-2,
                                                       "agreement required between the "
                                                       "shelf's published dH_u and the value "
                                                       "recovered by running the "
                                                       "literature's own Flory-plot "
                                                       "inversion back through this engine's "
                                                       "boundary curve. Measured on the "
                                                       "defaults: 4109.417 against 4110 "
                                                       "J/mol, 1.418e-04"),
        "chi_recovery_tolerance": ("-", 0.02, 0.0, 10.0, 1e-6, 0.2,
                                   "agreement required between that fit's slope and "
                                   "chi_mix(Tm_c), the temperature the dilute end of the "
                                   "plot sits at. Exact at chi_enthalpic_fraction = 0; "
                                   "measured 3.58e-03 at 0.5, where a temperature-dependent "
                                   "chi puts curvature into a plot that is only linear "
                                   "without it. Graded a warning, never a failure"),
        "exact_root_agreement_K": ("K", 1e-6, 0.0, 10.0, 1e-12, 1e-3,
                                   "agreement required between the closed form and the two "
                                   "independent root finders solving the criterion it "
                                   "claims to invert. Measured 1.41e-10 K (bisection) and "
                                   "0.0 K (brentq). This is the gate that catches a sign "
                                   "slip in the chi phi1_eff^2 term of the SOLVED "
                                   "criterion, and it is the only one that does; the "
                                   "Gibbs-Thomson sign, the V1 mixing weights and the "
                                   "crystallinity direction are caught by three separate "
                                   "gates and not by this one"),
        "bisection_iterations": ("-", 40, 10, 200, 20, 80,
                                 "halvings in the finest rung of the own-written bisection "
                                 "tolerance ladder; the two coarse rungs are this over four "
                                 "and this over two, so the ladder measures the convergence "
                                 "of the rung actually used. The ladder is a DIAGNOSTIC and "
                                 "not the published interval: this engine's boundary is "
                                 "algebraic, so its numerical error is machine precision "
                                 "and publishing that as the uncertainty would be flattering "
                                 "and false"),
    },
    "observable": ("dissolution_boundary_temperature_K", "K"),
}


#: No shared file needs to change. The engine introduces no artifact kind (it takes no
#: input artifacts and writes none), so `src/artifacts.py` is untouched; its observable is
#: a temperature that `src/lane.py`'s PhysLite map already names correctly as a temperature
#: through the unit, so no `PHYSLITE_NAMES` entry is needed; and nothing downstream should
#: consume a dissolution boundary automatically, so the engine-local identity
#: `src/semantics.py` gives it by default is the correct default. The two helpers
#: `_polymer_solvent_shelf_bounds()` / `POLYMER_CODE_MAX, SOLVENT_CODE_MAX` above go into
#: `src/engines.py` beside `_colorimetry_shelf_bounds()`, which is part of adding the entry
#: rather than a separate edit.
SHARED_FILE_EDITS: list[str] = []
