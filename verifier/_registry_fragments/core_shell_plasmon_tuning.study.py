#!/usr/bin/env python3
"""Registry fragment for the `core_shell_plasmon_tuning` application study.

`INDEX_ENTRY` is the dict that belongs in the `studies` list of `studies/index.json`, and
`POSITIVE_STUDY` is the id that belongs in `POSITIVE_STUDIES` in `studies/portfolio.py`.
This file is standalone and imports nothing, so it can be read and diffed without the
lane's own modules on the path.

Every number quoted below was read out of a record in
studies/core_shell_plasmon_tuning/results/ by
studies/core_shell_plasmon_tuning/tools/verify_plasmon_tuning.py, never out of the engine's
registry prose -- the engine's reviewer found that prose quoting stale values its own run
contradicts, and this study inherits none of them.
"""

from __future__ import annotations

POSITIVE_STUDY = "core_shell_plasmon_tuning"

INDEX_ENTRY = {
    "id": "core_shell_plasmon_tuning",
    "title": "Which core radius, shell thickness and material pair put a core-shell "
             "nanosphere's extinction maximum on the 808 nm photothermal laser line in "
             "water, and how far each material pair can be tuned at all",
    "decision_status": "design_selected",
    "decision_summary": (
        "THREE GEOMETRIES ARE SELECTED, and the choice that makes them a design is core "
        "radius against shell thickness. A photothermal colloid has to put its extinction "
        "maximum on the laser line it will be driven with; the 808 nm CW diode line was "
        "declared as the target BEFORE any candidate was ranked, and the shell thickness "
        "that lands on it was then solved by bisection against the engine's OWN published "
        "interval -- |peak - 808.0| <= that run's half_width, the joint wavelength-grid and "
        "multipole-order truncation ladder widened onto the engine's grid-free Brent "
        "maximum. Fourteen on-target geometries were solved and published in "
        "outputs/target_locus.csv; seven clear the 5 nm shell floor the engine's own "
        "exclusions demand (below roughly 5 nm of metal a local bulk permittivity is the "
        "wrong model and the engine will still return a confident number); and the "
        "non-dominated frontier of absorbed fraction against absorption cross section is "
        "THREE: silica core 70 nm with a 5.9904 nm gold shell (peak 807.9999033 nm, "
        "absorbed fraction 0.6471, C_abs 39899 nm^2), silica core 80 nm with a 7.1674 nm "
        "gold shell (807.9999967 nm, 0.5408, 43359 nm^2), and silica core 80 nm with a "
        "5.5602 nm SILVER shell (807.9999464 nm, 0.4795, 43726 nm^2 -- the largest "
        "absorption cross section anywhere on the locus). Photothermal heating is the "
        "ABSORBED power, so the ranking is 1 - scattering_albedo_at_peak with the "
        "absorption cross section beside it, and the two run in opposite directions with "
        "size, which is why the answer is a frontier and not a winner. THE ARCHITECTURE "
        "ITSELF IS A RESULT: all six two-material pairs buildable from the engine's three "
        "material codes were mapped over a declared 17 x 11 geometry grid, 1122 runs, and "
        "only the two dielectric-core/metal-shell pairs reach 808 nm at all -- silica/gold "
        "spans 529.39 to 1295.35 nm and silica/silver 425.19 to 1314.86 nm, while "
        "gold/silica tops out at 697.33 nm (110.67 nm short), silver/gold at 632.17 nm "
        "(175.83 short), gold/silver at 583.18 nm (224.82 short) and silver/silica at "
        "489.20 nm (318.80 short). Those four shortfalls are 56214, 80006, 110108 and "
        "431674 times the red-edge runs' own published half-widths, so the metal-core "
        "exclusion is not a close call. "
        "THE INTERVAL IS NOT WHAT LIMITS THIS DESIGN AND THE STUDY SAYS SO IN THE SAME "
        "BREATH AS THE SELECTION: every selected candidate sits on 808.0 nm to better than "
        "1.3e-03 nm, and the geometry sensitivity measured on this study's own records is "
        "four to five orders of magnitude larger -- +1 nm of shell moves the maximum by "
        "-26.95 to -42.72 nm and -1 nm by +34.87 to +58.45 nm, which is 26000 to 86000 "
        "half-widths, while +2 nm of core diameter moves it 7.6 to 9.2 nm. No synthesis "
        "controls a shell to the 0.00005 nm that would make the numerical interval binding, "
        "so THE PRODUCT IS THE LOCUS AND ITS SLOPE, to be re-tuned against a UV-vis "
        "measurement; neighbouring cores on the locus are a published TIE in wavelength and "
        "are separated only by the ranking quantity, which doubling the wavelength grid "
        "moves by under 1e-3 relative against a 0.106 gap. WHAT THE ENGINE DOES NOT MEASURE "
        "IS STATED RATHER THAN SMOOTHED OVER: the Rakic permittivity is bulk metal, the "
        "selected shells are thinner than the electron mean free path, and surface "
        "scattering shifts and broadens a real nanoshell by tens of nanometres -- three to "
        "four orders above the published interval, and no gate in the engine constrains the "
        "twelve shelved Drude-Lorentz coefficients. THE LOCUS ENDS AT A 100 nm CORE FOR A "
        "REASON THAT IS THE ENGINE WORKING: the bisection also converges at 120, 140, 160, "
        "180 and 200 nm cores, and those runs come back out_of_scope on "
        "`the_published_maximum_is_the_only_one_in_the_window` because a second local "
        "maximum of Q_ext reaches a quarter of the global maximum and 'the resonance' stops "
        "being one number. They are kept in results/F_boundary/ rather than deleted. AND "
        "ONE FINDING IS ABOUT THE LANE, NOT THE PARTICLE: every record here carries three "
        "physlite warnings and escalation_required = true, because the Tier -1 screen reads "
        "a Mie EFFICIENCY (a cross section over the geometric cross section, 11.68 on the "
        "selected gold candidate) as a thermodynamic efficiency bounded by one. That is a "
        "naming collision, it fires on the engine's own reference geometry too, and it is "
        "reported here rather than silenced because a flag that fires on every clean run "
        "trains its reader to dismiss it."),
    "scientific_solvers": [
        "mie_coated_sphere: the exact Aden-Kerker coated-sphere series (Bohren & Huffman "
        "eq. 8.2) on scipy Bessel functions with the Rakic Drude-Lorentz permittivity on "
        "the shelf. 50 records in results/, every one verified against contract.verify; "
        "the published observable is the extinction peak wavelength and the ranking reads "
        "its `*_at_peak` secondaries, which in the shipped build are the series "
        "re-evaluated at the published peak rather than the grid-maximum column its "
        "reviewer found mislabelled in an earlier build",
        "the engine's own four closed-form self-checks, re-run inside this study on its "
        "registered reference geometries: homogeneous collapse onto an independently coded "
        "one-layer Mie series (1.144e-16), Q_sca recomputed as the Gauss-Legendre angular "
        "integral of |S1|^2 + |S2|^2 (3.763e-16), the lossless optical theorem (1.420e-13) "
        "and convergence onto the coated-sphere dipole closed form (0.0231 nm peak gap). "
        "This leg is labelled independent_validation and is NOT the design",
        "a bisection on shell thickness that solves the engine's published observable onto "
        "the declared 808.0 nm target to inside each run's own half_width -- the study's "
        "only numerical machinery of its own, and it adds no physics",
        "the engine's own envelope gates as the boundary of the answer rather than as "
        "decoration: `the_published_maximum_is_the_only_one_in_the_window` is what ends the "
        "on-target locus at a 100 nm core, and `resonance_is_interior_to_the_scan_window` "
        "and `extinction_linewidth_is_contained_in_the_scan_window` are what bound the "
        "tuning ranges",
    ],
    "primary_output": "outputs/decision.json",
    "verification": [
        {
            "runtime": "lane_python",
            "args": ["-B", "tools/verify_plasmon_tuning.py"],
            "timeout_seconds": 600,
        }
    ],
    "claim_boundary": (
        "A GEOMETRY-TO-PEAK MAP of the exact Aden-Kerker coated-sphere series, and a "
        "three-member frontier of (core diameter, shell thickness, material pair) that the "
        "series puts on 808.0 nm in water. No measured spectrum is predicted: the published "
        "interval is the series' truncation error, sub-picometre, while the engine's own "
        "exclusions put its model error three to four orders of magnitude higher because "
        "the permittivity is bulk metal and the selected shells are thinner than the "
        "electron mean free path. The geometry sensitivity measured here -- 27 to 58 nm of "
        "peak per nanometre of shell -- is what a synthesis will meet, so the deliverable is "
        "the locus and its slope, to be re-tuned against UV-vis. One particle in an "
        "unbounded non-absorbing host: no ensemble, no aggregation, no substrate, no "
        "concentration, no eccentric or incomplete shell, no roughness, no quantum size "
        "effect. No photothermal conversion efficiency, no temperature rise, no dose, no "
        "synthesis route and no stability claim."),
}
