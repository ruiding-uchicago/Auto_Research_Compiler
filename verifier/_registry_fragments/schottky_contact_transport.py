#!/usr/bin/env python3
"""Registry fragment for the `schottky_contact_transport` engine.

`ENTRY` is the dict that belongs in `ENGINES` in src/engines.py under the key
"schottky_contact_transport". This file is standalone on purpose: five agents adding
engines in parallel cannot all edit a 2536-line registry, so the entry lands here and is
merged by whoever holds the file.

Nothing in this fragment imports the worker, so it is safe to import from the lane
interpreter or from a bare python3 -- `LANE` is resolved the same way src/engines.py
resolves it, from this file's location.
"""

from __future__ import annotations

from pathlib import Path

# src/engines.py computes LANE as Path(__file__).resolve().parents[1] from inside src/.
# This fragment lives in _registry_fragments/, which is at the same depth, so the same
# expression gives the same directory.
LANE = Path(__file__).resolve().parents[1]
WORKERS = LANE / "workers"

# The shelf the worker carries, repeated here only to bound `semiconductor_code`. Keeping
# the number rather than importing the worker means the fragment imports under any
# interpreter, including one with no numpy.
MATERIAL_CODE_MAX = 4

ENTRY = {
    "title": "Metal/n-semiconductor Schottky contact: specific contact resistivity from "
             "the Tsu-Esaki tunnelling integral over a WKB depletion barrier",
    "domain": "semiconductor_device",
    "interpreter": str(LANE / ".venv-lane" / "bin" / "python"),
    "worker": str(WORKERS / "schottky_contact_transport.py"),
    "library": "none; from-scratch WKB and Tsu-Esaki quadrature on numpy and scipy",
    "scope": (
        "A one-dimensional metal/n-type-semiconductor Schottky contact at zero bias, with "
        "the bulk Fermi level solved self-consistently from the normalised Fermi-Dirac "
        "integral F_{1/2} against incomplete donor ionisation, the barrier taken as the "
        "depletion-approximation parabola U(x) = -q xi + q(V_bi - V)(1 - x/W)^2, the "
        "transmission taken as the closed-form WKB action through that parabola "
        "-ln T = (q V_bi/E_00) h(a) with h(a) = sqrt(1-a^2) - a^2 arccosh(1/a), and the "
        "current taken as the transverse-momentum-integrated Tsu-Esaki integral. The "
        "published observable is 1/(dJ/dV) at zero bias in ohm cm^2, checked against the "
        "exact Richardson thermionic-emission closed form in the low-doping high-temperature "
        "limit and against the Padovani-Stratton field-emission asymptote in the degenerate "
        "limit, with E_00 itself cross-checked against a second derivation of it from the "
        "depletion field."
    ),
    "exclusions": [
        "The barrier height is an INPUT and is not predicted. There is no Schottky-Mott "
        "relation and no charge-neutrality-level pinning branch in this version, because "
        "pinning needs a metal work function and a pinning factor S together -- a "
        "two-parameter relation whose cross-parameter gate belongs in "
        "cross_parameter_gates() in src/lane.py. See DEFERRED_SHARED_FILE_EDITS below.",
        "One carrier. The semiconductor is n-type throughout, there is no hole current, no "
        "minority-carrier injection and no recombination in the depletion region, so a "
        "barrier approaching the band gap is refused rather than approximated.",
        "The depletion approximation, which means an abrupt edge at x = W and no free "
        "carriers inside it. There is no self-consistent Poisson solution, no quantum "
        "confinement of the accumulated electrons at the interface, and no Debye tail; "
        "`devsim_moscap` is the engine that solves Poisson, in a different geometry.",
        "The WKB action is the standard one-dimensional Gamow exponent with no prefactor "
        "and no transverse-momentum-dependent barrier: transverse energy is integrated out "
        "of the supply function but the transmission is evaluated at the longitudinal "
        "energy alone, and there is no quantum reflection above the barrier top, where T is "
        "taken as exactly one.",
        "Both the Richardson mass that sets A* and the tunnelling mass that sets E_00 are "
        "tabulated constants read from a shelf, not computed from a band structure. They "
        "are different masses in different places and the engine publishes A* and E_00 "
        "separately so a caller can see how much of the answer is theirs. The 4H-SiC "
        "tunnelling mass is the least certain entry in that table.",
        "No interface states, no interfacial oxide, no barrier-height inhomogeneity and no "
        "series spreading resistance. A measured contact whose rho_c is dominated by a "
        "patchy barrier or by an unintentional interlayer is outside what this can be asked.",
        "Zero-bias resistivity, not a full I-V fit. The rectification ratio is published as "
        "a secondary at one caller-named bias, clamped to 0.8 V_bi because at flat band the "
        "depletion barrier this integrates has no width left, and no ideality factor is "
        "extracted.",
        "No band-gap narrowing and no impurity-band conduction, so the heavy-degeneracy "
        "ceiling is a refusal and not a correction. The depletion charge and E_00 both use "
        "the IONISED donor density, which under freeze-out is lower in the bulk than inside "
        "the depletion region; that approximation is why freeze-out is gated rather than "
        "modelled.",
        "Donor ionisation uses the Pearson-Bardeen narrowing E_ion(N) = E_ion(0)[1 - "
        "(N/N_Mott)^(1/3)] with full ionisation asserted above N_Mott, and that assertion "
        "puts a STEP in N_d^+/N_d at N_Mott: 0.83 just below it, 1.00 just above, for "
        "silicon. The step is a real discontinuity in the model and is not smoothed. It is "
        "there because the alternative -- a fixed donor level -- is not a smoother "
        "approximation but a wrong one: it reports a degenerate 1e19 cm^-3 silicon contact "
        "as two thirds frozen out at 300 K, which took the field-emission probes out of the "
        "degenerate regime and failed two of the four reference gates.",
        "The Richardson gate is the only gate that sees the absolute prefactor "
        "4 pi q^3 m*/h^3 at all -- the Padovani-Stratton gates share that prefactor with "
        "the engine, so it cancels out of them -- but it does NOT test the shelf number "
        "behind it. Its closed form takes A* from the same shelf entry m_richardson = 0.93 "
        "that the engine's prefactor uses, so what it confronts is the reduction of the "
        "Tsu-Esaki quadrature to the Boltzmann closed form plus the consistency of two "
        "spellings of one prefactor. A mutation substituting the density-of-states mass for "
        "the Richardson mass inside the engine moves rho_c by 17 % and is caught by this "
        "gate and by nothing else; a WRONG SHELF VALUE of m_richardson would be caught by "
        "nothing. An earlier version of this line said 'only the Richardson gate tests the "
        "absolute prefactor', which overstated what it does, and is corrected here.",
        "NO GATE CONSTRAINS THE ABSOLUTE SCALE OF E_00, i.e. of the tunnelling mass. The "
        "two Padovani-Stratton gates build their reference out of the engine's own E_00 -- "
        "it appears both in T_F = exp(-(V_bi/E_00) h(a_F)) and in E_t = E_00/arccosh(1/a_F) "
        "-- so a scale error propagates into both sides and cancels: they confront the "
        "SHAPE of T(E), not the SCALE of the tunnelling energy. The gate "
        "`the_tunnelling_energy_scale_agrees_with_the_depletion_field` was added to close "
        "the part of this that is a code error: it re-derives E_00 from the depletion field "
        "as (hbar/2) E_max sqrt(q/(2 m_t V_bi)), which is algebraically identical but shares "
        "no line with the engine's (q hbar/2) sqrt(N_d^+/(m_t eps)), and it fires on a 1.3x "
        "mutation of E_00 (worth a factor 8.37 in rho_c: 6.184817e-05 instead of "
        "5.175893e-04 ohm cm^2; before this gate existed that mutation passed 16 of 16 "
        "applicable gates with the verdict `supported`, and it now returns `inconclusive` "
        "with escalation_required = True). What remains ungated, and cannot be gated "
        "from inside this engine, is the tunnelling MASS: m_tunnel enters both spellings "
        "from the same shelf entry, so a wrong value -- or the caller's "
        "tunnelling_mass_override -- moves reference and value together. MEASURED: "
        "m_tunnel = 5.0 m0 takes the reference case from 5.175893e-04 to 3.5561 ohm cm^2, "
        "four orders of magnitude, with every applicable gate passing; a 30 % error in "
        "m_tunnel (published silicon values disagree by about that much) is worth roughly a "
        "factor 8 in rho_c. No independent route exists -- E_00 is DEFINED by that mass and "
        "this lane holds no measured rho_c to confront -- so this is a documented hole and "
        "not a gated quantity. The override exists precisely so the reader owns it.",
        "The gate `the_supply_function_quadrature_matches_its_closed_form` is routed "
        "through `_wire.reference_gate`, whose `below_reference_precision` branch passes any "
        "disagreement at or below 1e-4 relative without asking the refinement ladder "
        "anything. An independent reviewer injected a 1e-5 relative error into the T = 1 "
        "quadrature and the gate passed; a 50 % error fails it. Read that gate as a check "
        "at the 1e-4 level, not at the 1e-12 level the quadrature actually reaches. The fix "
        "belongs in a shared file this engine may not touch; see SHARED_FILE_EDITS.",
        "The published interval is the discretization spread of the sub-barrier energy "
        "quadrature and is therefore very small -- eight to nine orders below the value. It "
        "is NOT an accuracy claim about rho_c. The sensitivity to the input barrier height, "
        "which on a typical silicon case is a factor of two for +/- 20 meV, is published as "
        "the secondary `rho_c_sensitivity_to_barrier_height_factor` and is what a device "
        "engineer should read as the real bar.",
    ],
    "params": {
        "semiconductor_code":        ("-",     0,      0, MATERIAL_CODE_MAX, 0, MATERIAL_CODE_MAX, "shelf semiconductor: 0=n-Si, 1=n-GaAs, 2=n-Ge, 3=n-In0.53Ga0.47As, 4=n-4H-SiC. Each carries a permittivity, a density-of-states mass for N_c, a tunnelling mass for E_00, the effective mass that reproduces the accepted Richardson constant, the band gap and a donor ionisation energy"),
        "barrier_height_eV":         ("eV",    0.60,   0.02,  3.0,    0.15,  1.2,   "zero-field barrier height measured from the metal Fermi level to the semiconductor conduction band edge at the interface. An input, not a prediction; the hard ceiling is the widest gap on the shelf and the engine separately refuses a barrier at or above the chosen material's own gap"),
        "donor_density_cm3":         ("1/cm^3", 1.0e19, 1.0e13, 5.0e21, 1.0e15, 1.0e21, "nominal donor density. The engine ionises it against the donor level and uses N_d^+ for both the depletion charge and E_00"),
        "temperature_K":             ("K",     300.0,  20.0,  800.0,  150.0, 600.0, "contact temperature. The lower hard bound is where the Fermi-integral inverter and the freeze-out solve still bracket; the soft floor is where silicon donor freeze-out starts to dominate the answer"),
        "statistics_code":           ("-",     0,      0,      1,      0,     1,    "bulk carrier statistics: 0=full Fermi-Dirac F_{1/2} (the default and the only one honest at high doping), 1=Boltzmann. Setting 1 in a degenerate bulk is refused by an envelope gate rather than silently accepted"),
        "image_force_code":          ("-",     0,      0,      1,      0,     1,    "0=no Schottky-effect lowering (the reference conventions are defined without it), 1=lower the barrier by sqrt(q E_max/4 pi eps) self-consistently with the field. The lowering is computed and gated either way"),
        "tunnelling_mass_override":  ("-",     0.0,    0.0,    5.0,    0.0,   2.0,  "tunnelling effective mass in units of m0, overriding the shelf value in E_00 only; 0 means use the shelf. It is the single largest lever on the tunnelling exponent and no source agrees on it, so it is exposed rather than buried"),
        "energy_grid_points":        ("-",     1201,   101,   200001, 401,   40001, "finest rung of the sub-barrier energy ladder; the two coarser rungs are this divided by two and by four, so the ladder measures the convergence of the grid actually used rather than of a grid nobody chose"),
        "rectification_test_voltage_V": ("V",  0.5,    0.01,   5.0,    0.05,  2.0,  "bias at which the forward/reverse rectification ratio is reported. Clamped internally to 0.8 V_bi, and the clamp is stated in the gate detail"),
        "finite_difference_voltage_V": ("V",   1.0e-3, 1.0e-9, 0.1,    1.0e-5, 1.0e-2, "half-step of the central difference of the full bias-dependent current that the analytic zero-bias conductance is checked against. Too small and it is floating-point noise, too large and it measures curvature"),
        "epilayer_thickness_um":     ("um",    2.0,    0.01,  1000.0, 0.1,   500.0, "thickness of the doped layer the depletion region has to fit inside; a fully depleted layer has no neutral bulk for the barrier's boundary condition to terminate on"),
        "barrier_sensitivity_eV":    ("eV",    0.02,   1.0e-4, 0.5,    0.005, 0.1,  "half-width of the barrier-height perturbation behind the monotonicity gate and the published sensitivity secondary. 20 meV is the scale on which reported barrier heights for one metal/semiconductor pair disagree"),
        "min_ionised_donor_fraction": ("-",    0.5,    0.0,    1.0,    0.2,   1.0,  "floor on N_d^+/N_d below which the run is refused as frozen out. Judgement: at 0.5 the ionised doping is within a factor two of the nominal one"),
        "max_reduced_fermi_level":   ("-",     4.0,   -20.0,  30.0,    0.0,  10.0,  "ceiling on eta = (E_F - E_c)/kT above which the run is refused as too degenerate for a rigid parabolic single band. 4 is roughly 4e20 cm^-3 in silicon at 300 K, above which band-gap narrowing this engine does not have becomes the leading term"),
        "grid_convergence_tolerance": ("-",    1.0e-3, 1.0e-12, 1.0,   1.0e-8, 1.0e-2, "relative move of rho_c across the last ladder step above which the energy grid is declared unconverged"),
        "conductance_consistency_tolerance": ("-", 1.0e-3, 1.0e-12, 1.0, 1.0e-8, 1.0e-2, "relative agreement demanded between the analytic zero-bias conductance and a central difference of the full Tsu-Esaki current; the two share no code path"),
        "wkb_closed_form_tolerance": ("-",     1.0e-10, 1.0e-16, 1.0,  1.0e-14, 1.0e-6, "relative agreement demanded between the closed-form WKB action h(a) and an independent 64-node quadrature of the same integral; the from-scratch pair reaches 7.1e-16, worst over eleven values of a"),
        "thermionic_limit_tolerance": ("-",    0.20,   1.0e-3, 10.0,   0.05,  1.0,  "fractional agreement demanded against the exact Richardson closed form on the low-doping high-temperature probe, where the measured deviation is 7.19 % and matches, to the digit, the 7.19 % of the conductance that is sub-barrier there"),
        "field_emission_tolerance_factor": ("-", 2.0,  1.0,   100.0,   1.2,  10.0,  "multiplicative agreement demanded against the Padovani-Stratton field-emission asymptote on the degenerate probe (N_d = 1e20 cm^-3, T = 150 K, E_00/kT = 9.63), where the measured factor is 1.426"),
        "yu_tolerance_factor":       ("-",     3.0,    1.0,   100.0,   1.5,  20.0,  "multiplicative agreement demanded against the Padovani-Stratton tunnelling closed form at three doping points (6e19, 1e20, 2e20 cm^-3 at 300 K), where the measured factors are 2.066, 1.085 and 1.338. The gate it controls was renamed after review from yu_1970_tunnelling_law_at_three_doping_points to padovani_stratton_tunnelling_law_at_three_doping_points, because the reference is that closed form and not Yu's published figure; this KEY keeps its historical spelling so that stored requests do not change meaning"),
    "e00_field_consistency_tolerance": ("-", 1.0e-12, 1.0e-16, 1.0, 1.0e-14, 1.0e-6, "relative agreement demanded between E_00 = (q hbar/2) sqrt(N_d^+/(m_t eps)) as the engine computes it and E_00 = (hbar/2) E_max sqrt(q/(2 m_t V_bi)) re-derived from the depletion field, which is the same number by an identity but shares no line of code. Added after review: it is the only gate that can see a SCALE error in the tunnelling energy, since the Padovani-Stratton references contain E_00 on both sides and cancel it. Measured agreement is 0.0 on the reference case and 4.1e-16 worst over 540 material/doping/temperature/barrier/image-force combinations; a 1.3x error in E_00 shows up as 2.308e-01, and at N_d = 6e18 cm^-3 the residual 2.27e-16 fails a tolerance of 1e-16, so the knob bites"),
        "boltzmann_limit_tolerance_eV": ("eV", 1.0e-3, 1.0e-9, 1.0,    1.0e-6, 1.0e-2, "agreement demanded between the inverted Fermi-Dirac xi and its analytic Boltzmann limit at n/N_c = 1e-4, where the measured deviation is 9.14e-07 eV; the same inverter at n/N_c = 1 deviates by 9.0e-03 eV, which is what makes the gate failable"),
    },
    "observable": ("specific_contact_resistivity_ohm_cm2", "ohm*cm^2"),
}

# No shared file needs to change for this engine to work. In particular: no gate of this
# engine reports `not_applicable` as its normal healthy outcome with kind `physical` or
# `numerical`, so nothing needs adding to INAPPLICABLE_BY_DESIGN in src/contract.py -- the
# one gate that can be inapplicable (`boltzmann_statistics_are_not_assumed_in_a_degenerate_
# bulk`, inapplicable whenever the default Fermi-Dirac branch is taken) is kind `envelope`,
# which build_result() already excludes from escalation_required.
SHARED_FILE_EDITS = [
    "workers/_wire.py: `reference_gate`, the line `below_reference_precision = rel <= 1e-4` "
    "(and its use in `ok = brackets or below_reference_precision or step_predicts`). The "
    "escape passes any reported value within one part in ten thousand of the reference "
    "without asking the refinement ladder anything, on the stated grounds that the closed "
    "form's own precision is no better than that. For this engine's use of it -- "
    "`the_supply_function_quadrature_matches_its_closed_form`, whose reference "
    "kT[ln(1+e^(-E_cb/kT)) - ln(1+e^(-E_top/kT))] is evaluated in double precision and is "
    "exact to ~1e-16 -- the grounds do not hold, and an independent reviewer confirmed that "
    "a 1e-5 relative error injected into the T = 1 quadrature passes (a 50 % error fails). "
    "The edit: let the caller pass the reference's own precision, e.g. "
    "`reference_gate(..., reference_precision=1e-14)`, defaulting to the present 1e-4 so no "
    "existing caller changes. NOT APPLIED -- _wire.py is shared and nine agents are running "
    "in parallel; the hole is documented in this engine's exclusions and docstring instead.",
]

# What was deliberately NOT built, and the edit it would need if someone builds it. This is
# documentation, not a pending task list: the pinning branch is absent from ENTRY and from
# the worker, so the lane is consistent without any of this.
DEFERRED_SHARED_FILE_EDITS = [
    "src/lane.py: cross_parameter_gates() would need a `schottky_contact_transport` branch "
    "if a Schottky-Mott / charge-neutrality-level pinning branch is ever added, because "
    "pinning is a relation between TWO new parameters -- metal_work_function_eV and "
    "pinning_factor_S -- and the objective statement is that the pinned barrier "
    "phi_b = S(phi_m - chi) + (1-S) phi_CNL must land inside (0, E_g) for the pair the "
    "caller supplied, which no single-parameter bound can express. Left out of this version "
    "rather than half-wired behind a disabled default.",
]
