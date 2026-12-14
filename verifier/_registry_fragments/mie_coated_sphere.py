#!/usr/bin/env python3
"""Registry fragment for the `mie_coated_sphere` engine.

`ENTRY` is the dict that belongs in `ENGINES` in `src/engines.py` under the key
`"mie_coated_sphere"`. This file is standalone and imports only the stdlib, so it can be
read, diffed and imported without the lane's own modules on the path.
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
    "title": "Exact Aden-Kerker series for a coated (core-shell) sphere: extinction "
             "resonance position against four closed-form limits",
    "domain": "electromagnetics",
    "interpreter": str(LANE / ".venv-lane" / "bin" / "python"),
    "worker": str(WORKERS / "mie_coated_sphere.py"),
    "library": "none; from-scratch Aden-Kerker series on scipy Bessel functions, with the "
               "Rakic Drude-Lorentz permittivity on the shelf",
    "scope": (
        "Scattering, absorption and extinction efficiencies of ONE concentric two-layer "
        "sphere -- core radius a of one material, shell out to radius b of another -- in an "
        "unbounded non-absorbing host, from the exact Aden-Kerker coated-sphere "
        "coefficients as written in Bohren & Huffman eq. 8.2, evaluated on scipy Bessel "
        "functions through psi_n(z) = z j_n(z) and chi_n(z) = -z y_n(z) over a wavelength "
        "grid. The published observable is the wavelength of the extinction maximum, which "
        "is what a UV-vis extinction spectrum of a colloid reads; the linewidth is a "
        "secondary. Gold and silver are the Rakic Drude-Lorentz fits shelved in "
        "workers/_mie_coated_permittivity_rakic.csv, copied out of the lane's own "
        "meep/materials.py and checked back against it to 8.6e-16 (gold) and 1.5e-15 "
        "(silver) relative over 250-2000 nm, so this engine and `meep_lspr_cylinder` "
        "cannot disagree about the material. There is no discretized solver here: the "
        "engine IS the exact solution, so its references are statements the closed form "
        "must satisfy about itself. All four are measured on the run itself, and these are "
        "the values the default silica-core gold-shell geometry actually returns: collapse "
        "of the two-layer recursion onto an independently coded one-layer Mie series, "
        "1.144e-16; Q_sca recomputed as the Gauss-Legendre angular integral of "
        "|S1|^2 + |S2|^2, 3.763e-16 relative; the lossless optical theorem Q_ext = Q_sca, "
        "1.420e-13; and convergence onto the coated-sphere dipole closed form of Bohren & "
        "Huffman eq. 5.34 in the small-size limit, a peak gap of 0.0231 nm at 2 nm outer "
        "diameter (0.0183 nm on solid gold at 40 nm, 0.0446 nm on solid silver) with the "
        "on-resonance spectra agreeing to 8.1e-4 relative. The published observable is "
        "680.3584306219055 nm at that geometry, with a half-width of "
        "0.00066158388040094 nm. The published interval is the joint multipole-order and "
        "wavelength-grid truncation ladder (161 -> 321 points, order 1x -> 2x; the grid "
        "term is 0.00051 nm and the multipole term is exactly 0 at the default margin of "
        "12), widened onto a grid-free Brent maximum of the same analytic series at "
        "680.3592482080488 nm. The `*_at_peak` secondaries -- Q_ext, Q_sca, Q_abs, the "
        "albedo and the cross section -- are the exact series RE-EVALUATED at the published "
        "peak wavelength, which is the parabolic interpolant of the grid maximum and lies "
        "0.67 nm from the nearest grid point at the default geometry; an earlier version of "
        "this engine published the grid-point values under those names and was wrong by "
        "2.1e-04 relative on Q_ext, 2.3e-03 on Q_sca and 2.1e-03 on the albedo. Both "
        "columns are now in `diagnostics.peak_evaluation`. No secondary carries an interval "
        "and no gate constrains one: only the peak WAVELENGTH has a refinement ladder."
    ),
    "exclusions": [
        "A SPHERE, not a cylinder and not a rod. The quasi-static resonance condition here "
        "is Re(eps) = -2 n_host^2, while `meep_lspr_cylinder` solves an infinite cylinder "
        "whose condition is Re(eps) = -n_host^2 and whose resonance therefore sits BLUE of "
        "this one. Measured on the same shelved permittivity in water, the sphere root is "
        "512.68 nm for gold and 405.85 nm for silver, and that engine's own docstring puts "
        "its cylinder root 43 nm to the blue of each. No number here may be read as a "
        "prediction for a cylinder, and none there for a sphere. There is also no "
        "aspect-ratio or shape tuning of any kind: the only geometric freedoms are the core "
        "diameter and the shell thickness.",
        "TWO CONCENTRIC LAYERS EXACTLY. Not three, not a graded index, not an "
        "eccentric core, not a rough or incomplete shell. A real nanoshell synthesised by "
        "seeded growth is none of these things, and the offset of an eccentric core splits "
        "the resonance in a way this engine cannot represent at all.",
        "ONE PARTICLE in an unbounded host. No dimer, no gap, no array, no substrate and no "
        "concentration: nothing here carries the gap-plasmon hot spot a SERS substrate "
        "lives on, the image dipole of a particle on glass, or the near-field coupling that "
        "shifts an aggregated colloid's spectrum by hundreds of nanometres.",
        "THE PUBLISHED INTERVAL IS A DISCRETIZATION INTERVAL AND IT IS SUB-PICOMETRE. It is "
        "the truncation error of the series evaluation and it is not the accuracy of the "
        "answer. The model error is three to four orders of magnitude larger and is not "
        "measured anywhere in this engine: the Rakic fit is BULK gold and silver, and a "
        "shell thinner than the electron mean free path has additional surface-scattering "
        "damping that broadens and shifts a real resonance by tens of nanometres. A reader "
        "who takes the interval as the error bar on a nanoshell prediction has read the "
        "wrong field.",
        "No quantum size effects, no spill-out, no nonlocal or hydrodynamic response, and no "
        "chemical interface damping. Below roughly 5 nm of metal a local bulk permittivity "
        "is the wrong model and this engine will still return a confident number.",
        "The host is non-absorbing and non-dispersive, and its index is a single real "
        "constant. A real aqueous analyte with its own absorption band inside the scan "
        "window is outside this.",
        "Far-field cross sections only. There is no near field, no |E|^2 and no |E|^4 SERS "
        "surrogate here; `meep_lspr_cylinder` publishes those for its own geometry and "
        "publishes them as not converged.",
        "THE psi/chi FORMULATION HAS A MEASURED NUMERICAL CEILING and the hard diameter "
        "bounds deliberately reach past it so the guard is exercisable. On solid gold in "
        "water at 500 nm the homogeneous-collapse residual runs 1.3e-16 at outer diameter "
        "500 nm, 3.3e-16 at 3000 nm, NaN at 3500 nm and 9.8e-01 at 4000 nm -- exact to "
        "round-off out to outer size parameter y ~ 25, then failing outright. A lossless "
        "dielectric of the same size is still exact at y = 84, so this is the absorbing "
        "shell and not the size. Both failures return `inconclusive` with a named gate "
        "rather than a number.",
        "Unpolarised, single-scattering, plane-wave illumination at one wavelength at a "
        "time. There is no angular distribution published beyond the internal quadrature "
        "check, no polarisation dependence (a sphere has none) and no multiple scattering, "
        "so nothing here is a turbid-medium or a radiative-transfer answer.",
        "C_ext = C_sca + C_abs IS NOT CHECKED AND CANNOT BE. Q_abs is defined as "
        "Q_ext - Q_sca, there is no independent absorption series in this formulation, and "
        "a gate asserting the identity would be arithmetic reporting itself as physics. "
        "`absorption_efficiency_is_non_negative` was written as the failable half of that "
        "statement and then removed for the same reason, with the measurement on record: "
        "probed on solid gold in water at outer diameters 3000 to 6000 nm, the recursion's "
        "breakdown produces NaN and the minimum Q_abs at the finite points stayed between "
        "+0.42 and +0.55, so no input in this parameter space makes it fail. What is gated "
        "instead is the lossless optical theorem (the sign convention), the recursion's "
        "finiteness (the failure the breakdown really produces), and Im(eps) >= 0 over the "
        "window -- whose named failing input is the shelf itself, verified by mutation.",
        "THE PUBLISHED PEAK IS THE COARSER OF THE TWO NUMBERS THIS ENGINE HOLDS. The "
        "observable is the parabolic interpolant of the grid maximum, because the published "
        "interval has to be a refinement ladder of the published quantity and a grid-free "
        "root has no ladder of its own. The engine ALSO computes a bounded Brent maximum of "
        "the same analytic series on every interior run, grid-free to 1e-10 um, and uses it "
        "only to widen the interval. The two differ by 0.00082 nm at the default geometry "
        "(3.23 pre-widening ladder half-widths) and by 0.0088 nm on a solid 40 nm gold "
        "sphere (5.93 half-widths). Nothing here is unsound -- the published half-width is "
        "the widened one and covers the Brent value in both cases -- but the ladder alone "
        "understates the distance to the grid-free answer by a factor of three to six, and "
        "a reader who wants this engine's best estimate of the extinction maximum should "
        "read the secondary `grid_free_peak_wavelength_nm` rather than the observable. "
        "`refinement_ladder_is_a_usable_error_estimate` passes at the default geometry only "
        "on its reference-precision clause (1.2e-06 relative), not because the ladder "
        "brackets the Brent value, which it does not; it is failable and fails at "
        "`wavelength_grid_points` = 41 with `wavelength_max_nm` = 1200.",
        "THE SHELVED PERMITTIVITY IS NOT CONSTRAINED BY ANY RUN-TIME GATE, AND IT IS THE "
        "LARGEST UNGATED LEVER ON THE OBSERVABLE. Exactly one physical-kind gate exists "
        "here, `both_layer_permittivities_are_passive`, and its only failing input is the "
        "data file rather than a parameter: no setting of the eighteen parameters can make "
        "it fail. It catches the errors that drive Im(eps) negative -- flipping the sign of "
        "gold's Drude damping in `_mie_coated_permittivity_rakic.csv` gives Im(eps) = "
        "-0.0540555 at 900 nm and `contradicted` -- and it catches nothing else. Measured: "
        "a 1 % error in gold's Drude oscillator strength (0.760 -> 0.7676) moves the "
        "published peak by 2.75 nm, a 1 % error in the plasma frequency (9.03 -> 9.1203 eV) "
        "by 3.95 nm, and a 1 % error in a Lorentz strength by 0.045 nm, and ALL THREE come "
        "back `supported` with every gate passing, because each keeps Im(eps) >= 0. Those "
        "shifts are 4000 to 6000 times the published interval. The transcription of the "
        "six Rakic terms per metal was checked against the lane's own meep/materials.py to "
        "8.6e-16 (gold) and 1.5e-15 (silver) by hand at build time, and that check is NOT "
        "re-run by any gate, so the provenance of those twelve numbers is the whole "
        "defence. No gate in this engine constrains them.",
        "A sphere past the dipolar size range grows a quadrupole shoulder and 'the' "
        "resonance stops being one number. The engine counts the local maxima that reach a "
        "quarter of the global maximum and refuses the run as out of envelope when there is "
        "more than one, rather than publishing the taller of two peaks as the resonance.",
    ],
    "params": {
        "core_material_code": ("-", 2, 0, 2, 0, 2,
                              "0 = gold, 1 = silver, both the Rakic Drude-Lorentz fits "
                              "shelved in workers/_mie_coated_permittivity_rakic.csv and "
                              "checked back against meep.materials to 1.5e-15 relative. "
                              "2 = a lossless non-dispersive core of index `core_index`, "
                              "which is the silica core of the default nanoshell and also "
                              "the way the optical-theorem and angular-integral gates get "
                              "exercised on a material that contributes no loss of its own"),
        "shell_material_code": ("-", 0, 0, 2, 0, 2,
                               "the same encoding for the shell, read only when "
                               "`shell_thickness_nm` is above zero. A zero-thickness shell "
                               "is the same sphere as its core, so the shell material is "
                               "then ignored and the record says so in "
                               "`geometry_is_effectively_homogeneous`"),
        "core_index": ("-", 1.45, 1.0, 6.0, 1.0, 4.0,
                       "refractive index of the core when `core_material_code` = 2; 1.45 is "
                       "fused silica, which is the classic nanoshell core. Ignored for the "
                       "metals"),
        "shell_index": ("-", 1.45, 1.0, 6.0, 1.0, 4.0,
                        "refractive index of the shell when `shell_material_code` = 2; "
                        "1.45 is the silica coating of a silica-shelled gold colloid. "
                        "Ignored for the metals"),
        "core_diameter_nm": ("nm", 60.0, 0.5, 5000.0, 5.0, 300.0,
                             "diameter of the core. The hard ceiling of 5000 nm is ON "
                             "PURPOSE: the psi/chi recursion breaks down for an absorbing "
                             "shell past outer size parameter y ~ 25, which for gold in "
                             "water at 500 nm is an outer diameter near 3500 nm, and a hard "
                             "bound set below that would make "
                             "`the_layered_recursion_is_numerically_stable` and "
                             "`the_coated_recursion_collapses_to_the_homogeneous_sphere_"
                             "series` unfailable. The soft ceiling of 300 nm is where a "
                             "single resonance position stops being a meaningful summary of "
                             "the spectrum"),
        "shell_thickness_nm": ("nm", 10.0, 0.0, 2000.0, 0.0, 100.0,
                               "thickness of the shell, so the outer diameter is "
                               "`core_diameter_nm` + 2 x this. Zero is allowed and means a "
                               "homogeneous sphere of the core material, which is the "
                               "configuration in which the Frohlich gate applies. Below "
                               "about 2 nm the bulk permittivity of a metal shell is the "
                               "wrong model and nothing here says so -- see the exclusions "
                               "-- which is why the soft floor is at zero rather than "
                               "pretending a thin shell is refused"),
        "host_refractive_index": ("-", 1.333, 1.0, 2.0, 1.0, 1.8,
                                  "refractive index of the surrounding medium; 1.0 vacuum, "
                                  "1.333 water, 1.45 fused silica or a concentrated sugar "
                                  "solution. This is the sensing variable, and it enters "
                                  "the resonance condition as -2 n_host^2"),
        "wavelength_min_nm": ("nm", 400.0, 200.0, 3000.0, 300.0, 1500.0,
                              "short-wavelength edge of the scan. The hard floor is 200 nm "
                              "and not 248 nm ON PURPOSE: the shelved Rakic fits start at "
                              "247.97 nm, so this is what lets "
                              "`dispersion_model_covers_the_shelved_fit_support` be made to "
                              "fail on demand. A hard floor at the fit's own edge would "
                              "have made that gate unfailable, and an unfailable gate "
                              "inflates the passed count without testing anything"),
        "wavelength_max_nm": ("nm", 900.0, 300.0, 6000.0, 400.0, 2500.0,
                              "long-wavelength edge of the scan. The window has to contain "
                              "the resonance AND its long-wavelength half width or no "
                              "linewidth can be measured; both are gated. The ceiling stops "
                              "short of the red edge of the shelved gold fit (6199.2 nm) so "
                              "the coverage gate is reachable from the blue side only"),
        "wavelength_grid_points": ("-", 161, 41, 4001, 81, 801,
                                   "points in the base wavelength grid, uniform in "
                                   "wavelength. The ladder recomputes at 2 N - 1 points and "
                                   "then again at doubled multipole order, so this is the "
                                   "coarsest of three rungs and the grid term is the one "
                                   "that dominates the published interval"),
        "multipole_order_margin": ("-", 12, 0, 60, 6, 30,
                                   "terms added to Wiscombe's sphere criterion "
                                   "y + 4 y^(1/3). The hard floor is 0 so that "
                                   "`the_series_is_converged_in_multipole_order` can be "
                                   "made to fail: measured on a 400 nm gold sphere in water "
                                   "the doubled-order drift is 2.1e-08 at margin 0, 1.3e-11 "
                                   "at margin 2 and 0 at margin 12, against a default "
                                   "tolerance of 1e-10"),
        "quasistatic_reference_diameter_nm": ("nm", 2.0, 0.05, 20.0, 0.5, 6.0,
                                             "outer diameter at which the dipole-limit gate "
                                             "is evaluated, at the run's own core volume "
                                             "fraction and materials. It is not the particle "
                                             "being reported on: it is the size at which the "
                                             "exact series must agree with the closed-form "
                                             "asymptote, and at 20 nm it no longer has to"),
        "dipole_limit_tolerance_nm": ("nm", 1.0, 0.0, 100.0, 0.05, 5.0,
                                      "agreement demanded between the shrunken series peak "
                                      "and the coated-sphere dipole closed form at 2 nm "
                                      "outer diameter. Measured 0.0231 nm at the default "
                                      "silica-core gold-shell geometry, 0.0183 nm on a "
                                      "solid 40 nm gold sphere in water and 0.0446 nm on "
                                      "solid silver -- not zero, as an earlier version of "
                                      "this entry said. Against the default of 1 nm that "
                                      "is roughly forty-fold headroom, so 0.02 nm fails "
                                      "the gate at the default geometry and 0.01 nm fails "
                                      "it on all three, which is how it is exercised"),
        "frohlich_tolerance_nm": ("nm", 10.0, 0.0, 200.0, 1.0, 30.0,
                                  "agreement demanded between the dipole peak and the root "
                                  "of Re(eps) = -2 n_host^2. Ten nanometres and not one: "
                                  "the gap is interband loss sloping Im(eps) under the "
                                  "pole, measured on a solid 40 nm sphere in water at "
                                  "5.0305 nm for gold (517.7058 against 512.6752) and "
                                  "0.3612 nm for silver (405.4879 against 405.8491). This "
                                  "gate is not_applicable on any genuinely two-layer "
                                  "geometry, including the default one -- see "
                                  "SHARED_FILE_EDITS"),
        "homogeneous_collapse_tolerance": ("-", 1e-10, 0.0, 1.0, 1e-14, 1e-6,
                                           "largest coefficient residual allowed when the "
                                           "two-layer recursion is asked to reproduce the "
                                           "independently coded one-layer series. The "
                                           "residual is 1.144e-16 at the default geometry "
                                           "(2.5e-17 on solid gold at 40 nm, 3.0e-16 on "
                                           "solid silver) and 9.8e-01 at 4000 nm outer "
                                           "diameter, so this is the run's numerical "
                                           "health check; a tolerance of 1e-18 fails it"),
        "optical_theorem_tolerance": ("-", 1e-9, 0.0, 1.0, 1e-13, 1e-6,
                                      "largest relative Q_ext - Q_sca allowed once both "
                                      "imaginary parts are removed and the particle is "
                                      "lossless; measured 1.420e-13 at the default geometry "
                                      "(1.081e-13 on solid gold at 40 nm, 3.373e-14 on "
                                      "solid silver), so the soft floor of 1e-13 is already "
                                      "below the default residual and 1e-14 fails the gate. "
                                      "This is the only test of the sign convention of the "
                                      "extinction sum"),
        "multipole_convergence_tolerance": ("-", 1e-10, 0.0, 1.0, 1e-14, 1e-6,
                                            "largest relative spectrum drift allowed when "
                                            "the multipole order is doubled"),
        "ladder_convergence_tolerance_nm": ("nm", 1.0, 0.0, 100.0, 0.01, 5.0,
                                            "spread of the extinction peak across the three "
                                            "ladder rungs above which the numerics are not "
                                            "trusted; measured 0.00051 nm at the default "
                                            "geometry and grid, all of it the grid term, "
                                            "and 0.0001 nm fails the gate"),
    },
    "observable": ("extinction_peak_wavelength_nm", "nm"),
}


SHARED_FILE_EDITS = [
    "REQUIRED, not optional. src/contract.py: add "
    "\"the_dipole_pole_sits_at_the_sphere_frohlich_condition\" to the "
    "INAPPLICABLE_BY_DESIGN frozenset (currently eight names, neither of the two below "
    "among them), because Re(eps) = -2 n_host^2 is the pole of a HOMOGENEOUS "
    "sphere and a genuinely two-layer particle has two hybridised modes at neither root. "
    "The gate therefore reports not_applicable as its normal healthy outcome on every "
    "core-shell run -- including the engine's own default silica-core gold-shell geometry "
    "-- and a triage flag that fires on most clean runs trains its reader to dismiss it. "
    "The gate still decides the verdict on the homogeneous configurations, where it is the "
    "reference check against the root of Re(eps) = -2 n_host^2, 512.6752 nm for gold in "
    "water and 405.8491 nm for silver, which the shrunken series meets to 5.0305 nm and "
    "0.3612 nm respectively. Verified: the default reference geometry emits 15 engine gates "
    "of which this one is the only not_applicable, and WITHOUT this edit the reference run "
    "-- verdict `supported`, peak 680.3584306219055 nm, every other gate passed -- comes "
    "back with `recommended_next_action.escalation_required` true and a verdict reason "
    "naming a check that 'did not run and therefore verified nothing'. A triage flag that "
    "fires on the cleanest run the engine has trains its reader to dismiss it. The edit "
    "affects contract.py's escalation flag and the reason text, not the verdict.",
    "REQUIRED, not optional. src/contract.py: add "
    "\"dispersion_model_covers_the_shelved_fit_support\" to INAPPLICABLE_BY_DESIGN for "
    "the same reason, one step weaker: it reports "
    "not_applicable whenever neither layer uses the shelved Rakic table, which is every "
    "all-dielectric run, and there is then no fit support to fall outside of. It fails "
    "normally whenever a metal is present and the window leaves [247.97, 6199.2] nm.",
    "OPTIONAL, and only if a study wants the handoff: src/semantics.py: add "
    "\"mie_coated_sphere\" to OUTPUT_SEMANTICS if another engine should consume "
    "extinction_peak_wavelength_nm. Without an entry it gets an engine-local identity and "
    "cannot be connected automatically, which is the correct default and is what this "
    "engine ships with.",
    "OPTIONAL: golden_cases/cases.json: three cases, every field below re-run through "
    "src/lane.run_one and copied out of the record rather than out of prose. (1) SUPPORTED "
    "at the default silica-core gold-shell nanoshell: extinction_peak_wavelength_nm = "
    "680.3584306219055 nm, uncertainty half_width = 0.00066158388040094 nm "
    "(ladder_half_width 0.00025279080875861837), secondary "
    "extinction_efficiency_at_peak = 9.298175104308896. An earlier version of this list "
    "gave the peak as 680.3590 nm and the half-width as 0.0005 nm: 680.3592482080488 is "
    "the grid-free Brent value and is NOT the observable, and 9.296192 was the grid-point "
    "efficiency, which is no longer what that secondary reports. (2) OUT_OF_SCOPE at "
    "wavelength_min_nm = 200 / wavelength_max_nm = 300, naming "
    "dispersion_model_covers_the_shelved_fit_support (shelved fit support "
    "[247.97, 6199.20] nm). An earlier version of this list said 220 / 260, which never "
    "reaches that gate: wavelength_max_nm = 260 is below the lane's own hard domain floor "
    "of 300 nm, so the run is refused by wavelength_max_nm_within_physical_domain and the "
    "worker is never invoked. (3) INCONCLUSIVE at core_diameter_nm = 2000 / "
    "shell_thickness_nm = 1000 with a gold shell, naming "
    "the_layered_recursion_is_numerically_stable -- the recursion returns a non-finite "
    "efficiency at 64 of 161 wavelengths and the run abstains before the collapse check is "
    "ever reached. An earlier version of this list named "
    "the_coated_recursion_collapses_to_the_homogeneous_sphere_series as that case's failing "
    "gate; it was wrong, and the wrong name was the one that shipped.",
]
