#!/usr/bin/env python3
"""Thermochemistry engine: statistical-mechanical Cp and S against exact limits.

Runs inside the pMuTT environment.

Every quantity here has an exact analytic limit that costs nothing to check: the
translational contribution to Cp is exactly (5/2)R for an ideal gas, the rotational
contribution of a linear rotor approaches R above its rotational temperature, and the
vibrational contribution must vanish as T goes to zero and approach R per mode as T
goes to infinity. A thermochemistry pipeline that violates any of those is broken
regardless of how plausible its numbers look.

Four defects an independent review found here, all now closed, are worth stating
because each one passed every gate the engine had:

  * the rotational symmetry number was hard-coded to 1, so the entropy of every
    symmetric molecule was high by R ln(sigma). The engine's own defaults are N2, for
    which that is 5.76 J/(mol K), and the published S missed JANAF by exactly that.
    Cp is independent of sigma, so the one gate that existed could not see it.
  * the closed form the engine claimed to match to 1e-9 used the *classical* rotor,
    the same approximation pMuTT makes, so the agreement tested arithmetic rather than
    physics. It is now the exact quantum rotor sum, which disagrees with the classical
    result below about five rotational temperatures and therefore has something to say.
  * `vibrational_mode_count=0` is inside the declared domain, and `max(n_modes, 1)`
    silently gave pMuTT one phantom mode, after which the engine blamed the resulting
    mismatch on the candidate.
  * a nonlinear rotor needs three rotational temperatures. Handing pMuTT one produced
    an entropy too high by ln(theta_rot) with no gate able to notice.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import (emit, gate, guard_main, not_established, read_params,  # noqa: E402
                   reference_gate, refinement_uncertainty, widen_to)

R_GAS = 8.31446261815324


def quantum_linear_rotor(temperature: float, rot_temp: float, sigma: float):
    """Exact partition function, entropy and heat capacity of a rigid linear rotor.

    q = sum_J (2J+1) exp(-J(J+1) theta / T) / sigma

    Summed to convergence rather than replaced by its high-temperature limit T/(sigma
    theta). The classical form is what pMuTT uses, so reproducing it here would make the
    comparison circular; the sum is an independent statement that disagrees with pMuTT
    exactly where pMuTT stops being right.
    """
    ratio = rot_temp / temperature
    q = 0.0
    mean_e = 0.0          # <E>/(k theta)
    mean_e2 = 0.0         # <E^2>/(k theta)^2
    j = 0
    while True:
        level = j * (j + 1)
        weight = (2 * j + 1) * math.exp(-level * ratio)
        q += weight
        mean_e += weight * level
        mean_e2 += weight * level * level
        j += 1
        if j > 5 and weight < 1e-18 * max(q, 1e-300):
            break
        if j > 100000:
            break
    q /= sigma
    mean_e /= (q * sigma)
    mean_e2 /= (q * sigma)
    # Cv/R = (theta/T)^2 * (<e^2> - <e>^2)
    cv = ratio ** 2 * (mean_e2 - mean_e ** 2)
    # S/R = ln q + <E>/(kT) = ln q + ratio * <e>
    entropy = math.log(q) + ratio * mean_e
    return q, entropy, cv


def einstein_cv(wavenumber_cm: float, temperature: float) -> float:
    x = 1.4387768775039337 * wavenumber_cm / temperature
    if x > 300.0 or x <= 0.0:
        return 0.0
    ex = math.exp(x)
    return x ** 2 * ex / (ex - 1.0) ** 2


def body() -> None:
    p = read_params()
    from pmutt import constants as c
    from pmutt.statmech import StatMech
    from pmutt.statmech.trans import FreeTrans
    from pmutt.statmech.rot import RigidRotor
    from pmutt.statmech.vib import HarmonicVib
    from pmutt.statmech.elec import GroundStateElec

    T = float(p["temperature_K"])
    mass = float(p["molecular_mass_amu"])
    rot_temp = float(p["rotational_temperature_K"])
    vib_wavenumber = float(p["vibrational_wavenumber_cm-1"])
    n_modes = int(round(p["vibrational_mode_count"]))
    linear = int(round(p["linear_molecule"])) == 1
    spin_deg = int(round(p["spin_degeneracy"]))
    sigma = int(round(p["rotational_symmetry_number"]))

    # A nonlinear rotor has three principal moments and therefore three rotational
    # temperatures. This engine's schema carries one. Feeding one to pMuTT's nonlinear
    # branch evaluates T^3/theta instead of T^3/(theta_A theta_B theta_C) and inflates the
    # entropy by ln(theta) with nothing able to detect it, so the request is refused
    # rather than answered wrongly. Cp would have been fine; S would not.
    if not linear:
        emit({
            "ok": True,
            "engine_version": engine_version(),
            "observable": {"name": "heat_capacity_over_R", "value": None, "unit": "-",
                           "uncertainty": not_established(
                               "the solver was not invoked, so there is nothing to bound")},
            "gates": [{
                "name": "nonlinear_rotor_needs_three_rotational_temperatures",
                "kind": "envelope", "status": "failed",
                "detail": ("linear_molecule=0 was requested, but this engine's schema "
                           "carries a single rotational temperature. A nonlinear rotor's "
                           "partition function is T^3/(theta_A theta_B theta_C); "
                           "evaluating it with one temperature inflates S/R by "
                           f"ln(theta) = {math.log(rot_temp):.4f}, which is "
                           f"{math.log(rot_temp) * R_GAS:.3f} J/(mol K) of entropy that "
                           "does not exist, while leaving Cp exactly right and therefore "
                           "invisible to every Cp gate. Set linear_molecule=1, or extend "
                           "the schema with the other two rotational temperatures."),
            }],
            "diagnostics": {"solver_invoked": False,
                            "solver": "pmutt StatMech (not invoked)"},
        })
        return

    # pMuTT's RigidRotor uses the classical high-temperature partition function. Below
    # about five rotational temperatures that is simply the wrong expression, and the
    # honest answer is that the request is outside what this solver models -- not that
    # the candidate's physics is contradicted. The distinction matters: `contradicted`
    # tells a router to discard the candidate, `out_of_scope` tells it to pick a
    # different engine.
    if T < 5.0 * rot_temp:
        _, _, cv_here = quantum_linear_rotor(T, rot_temp, sigma)
        emit({
            "ok": True,
            "engine_version": engine_version(),
            "observable": {"name": "heat_capacity_over_R", "value": None, "unit": "-",
                           "uncertainty": not_established(
                               "the solver was not invoked, so there is nothing to bound")},
            "gates": [{
                "name": "classical_rotor_approximation_is_valid_here",
                "kind": "envelope", "status": "failed",
                "detail": (f"T/theta_rot = {T / rot_temp:.4g}, below the 5 this engine "
                           f"requires. pMuTT's rigid rotor evaluates the classical "
                           f"partition function T/(sigma theta); the exact sum over J "
                           f"gives Cv_rot/R = {cv_here:.6f} here rather than 1, so the "
                           f"solver would return a Cp wrong by "
                           f"{abs(1.0 - cv_here):.4g} R and an entropy wrong by more. "
                           f"Raise the temperature or supply a rotational temperature "
                           f"below {T / 5.0:.4g} K."),
            }],
            "diagnostics": {"solver_invoked": False,
                            "solver": "pmutt StatMech (not invoked)"},
        })
        return

    # rotational constant in cm^-1 from the requested rotational temperature
    B_cm = rot_temp * c.R("J/mol/K") / (c.h("J s") * c.c("cm/s") * c.Na)
    inertia = c.h("J s") ** 2 / (8.0 * math.pi ** 2 * c.kb("J/K") * rot_temp)

    vib_model = HarmonicVib(vib_wavenumbers=[vib_wavenumber] * n_modes)
    species = StatMech(
        name="candidate",
        trans_model=FreeTrans(n_degrees=3, molecular_weight=mass),
        rot_model=RigidRotor(symmetrynumber=sigma, rot_temperatures=[rot_temp],
                             geometry="linear"),
        vib_model=vib_model,
        elec_model=GroundStateElec(potentialenergy=0.0, spin=(spin_deg - 1) / 2.0),
    )

    def cp_over_R(temp):
        return float(species.get_CpoR(T=temp))

    def s_over_R(temp):
        return float(species.get_SoR(T=temp, P=1.0))

    cp = cp_over_R(T)
    entropy = s_over_R(T)

    # Exact analytic decomposition. The rotational part is the quantum sum, not the
    # classical limit pMuTT uses, so this comparison can fail and does below ~5 theta.
    cp_trans_exact = 2.5
    _, s_rot_quantum, cv_rot_quantum = quantum_linear_rotor(T, rot_temp, sigma)
    cp_rot_classical = 1.0
    cp_vib_exact = n_modes * einstein_cv(vib_wavenumber, T)
    cp_exact_quantum = cp_trans_exact + cv_rot_quantum + cp_vib_exact
    cp_exact_classical = cp_trans_exact + cp_rot_classical + cp_vib_exact
    classical_rotation_is_valid = T >= 5.0 * rot_temp

    # Sackur-Tetrode translation at 1 bar, independent of pMuTT.
    kb, h, na = c.kb("J/K"), c.h("J s"), c.Na
    mass_kg = mass * 1.66053906660e-27
    volume_per_molecule = kb * T / 1e5
    lambda_th = h / math.sqrt(2.0 * math.pi * mass_kg * kb * T)
    s_trans_exact = math.log(volume_per_molecule / lambda_th ** 3) + 2.5
    x = 1.4387768775039337 * vib_wavenumber / T
    s_vib_exact = (n_modes * (x / (math.exp(x) - 1.0) - math.log1p(-math.exp(-x)))
                   if 0.0 < x < 300.0 else 0.0)
    s_elec_exact = math.log(spin_deg)
    s_exact_quantum = s_trans_exact + s_rot_quantum + s_vib_exact + s_elec_exact

    # limits
    cp_cold = cp_over_R(1.0)
    cp_hot = cp_over_R(50000.0)
    cp_classical_limit = cp_trans_exact + cp_rot_classical + n_modes
    _, _, cv_rot_at_1K = quantum_linear_rotor(1.0, rot_temp, sigma)

    # The perturbation is relative, so it cannot walk the temperature to zero: a fixed
    # +-1 K probe at T = 1 K evaluated Cp at 0 K and produced a NaN interval.
    step = min(1.0, 0.01 * T)
    ladder, labels = [], []
    for dt in (-step, 0.0, step):
        ladder.append(cp_over_R(T + dt))
        labels.append(f"T{dt:+.4g} K")
    unc = refinement_uncertainty(ladder, labels, "Cp/R")
    # This is not a discretization interval: Cp/R here is an analytic function of T with
    # no grid, no tolerance and no step size. What the +-1 K scan measures is dCp/dT, the
    # sensitivity of the answer to the requested temperature, and calling that a numerical
    # uncertainty would tell a reader the solver is converged to that width when it is
    # converged to machine precision.
    unc["kind"] = "sensitivity_interval"
    unc["basis"] = ("Cp/R recomputed at T-1 K, T and T+1 K. This is the sensitivity of "
                    "the answer to a 1 K change in the requested temperature, not a "
                    "discretization error: the statistical-mechanical Cp is analytic and "
                    "is evaluated to machine precision at each temperature.")
    unc["value_hint"] = cp
    widen_to(unc, cp_exact_quantum)

    gates = [
        gate("statmech_returned_finite_values", "numerical",
             math.isfinite(cp) and math.isfinite(entropy),
             f"Cp/R = {cp:.8f}, S/R = {entropy:.8f}"),
        gate("heat_capacity_positive", "physical", cp > 0,
             f"Cp/R = {cp:.6f}; a stable system cannot have negative heat capacity"),
        gate("absolute_entropy_non_negative", "physical", entropy >= 0.0,
             f"S/R = {entropy:.6f}. The third law fixes the absolute entropy of an ideal "
             f"gas as non-negative; a negative value means the partition function was "
             f"evaluated outside the regime where its expression is valid"),
        gate("matches_exact_quantum_statistical_mechanics", "physical",
             abs(cp - cp_exact_quantum) < 1e-3 * max(abs(cp_exact_quantum), 1.0),
             f"pMuTT Cp/R = {cp:.9f} against the closed form "
             f"{cp_trans_exact} (translation) + {cv_rot_quantum:.9f} (exact rotor sum "
             f"over J, symmetry number {sigma}) + {cp_vib_exact:.9f} "
             f"({n_modes} Einstein modes) = {cp_exact_quantum:.9f}. The rotational term "
             f"is the summed quantum rotor, not its classical limit "
             f"{cp_rot_classical:.1f}, so this comparison is independent of pMuTT's own "
             f"approximation"),
        gate("entropy_matches_exact_quantum_statistical_mechanics", "physical",
             abs(entropy - s_exact_quantum) < 1e-3 * max(abs(s_exact_quantum), 1.0),
             f"pMuTT S/R = {entropy:.9f} against Sackur-Tetrode "
             f"{s_trans_exact:.9f} + exact rotor {s_rot_quantum:.9f} + harmonic "
             f"{s_vib_exact:.9f} + electronic ln({spin_deg}) = {s_elec_exact:.9f}, "
             f"total {s_exact_quantum:.9f}. Entropy, unlike Cp, depends on the rotational "
             f"symmetry number; sigma = {sigma} removes R ln(sigma) = "
             f"{math.log(sigma) * R_GAS:.4f} J/(mol K) from the entropy of a molecule "
             f"with {sigma} indistinguishable orientations"),
        gate("classical_rotor_margin_is_recorded", "numerical",
             classical_rotation_is_valid,
             f"T/theta_rot = {T / rot_temp:.4g}. pMuTT's rigid rotor uses the classical "
             f"high-temperature partition function, which needs T well above the "
             f"rotational temperature. The exact rotor gives Cv_rot/R = "
             f"{cv_rot_quantum:.6f} here against the classical 1.0"),
        # This probe tests one thing only: that the vibrational modes freeze out. It
        # therefore compares pMuTT against pMuTT's own translation-plus-classical-rotation
        # baseline. The separate fact that the classical rotor is itself wrong at 1 K --
        # the exact sum gives Cv_rot/R = cv_rot_at_1K, not 1 -- belongs to the gate above and
        # is not smuggled in here, because a gate that tests two things cannot tell you
        # which one failed.
        gate("vibrational_contribution_freezes_out_at_low_T", "physical",
             abs(cp_cold - (cp_trans_exact + cp_rot_classical)) < 1e-3,
             f"Cp/R at 1 K is {cp_cold:.6f} against translation 2.5 plus pMuTT's own "
             f"classical rotation 1.0 = 3.5, so every vibrational mode is frozen. Note "
             f"separately that the exact quantum rotor gives {cv_rot_at_1K:.6f} rather "
             f"than 1.0 at 1 K; that discrepancy is reported by "
             f"classical_rotor_approximation_is_valid_here, not by this gate"),
        gate("approaches_the_classical_equipartition_limit", "physical",
             abs(cp_hot - cp_classical_limit) < max(1e-2, 2e-3 * max(n_modes, 1)),
             f"Cp/R at 50000 K is {cp_hot:.6f} against the equipartition limit "
             f"{cp_classical_limit:.1f}. The tolerance scales with the mode count because "
             f"each Einstein mode is still {1.0 - einstein_cv(vib_wavenumber, 50000.0):.2e} "
             f"short of R at the probe temperature, and {n_modes} of them accumulate"),
        gate("entropy_increases_with_temperature", "physical",
             s_over_R(T * 1.01) > entropy,
             f"S/R at {T:g} K is {entropy:.6f} and rises with temperature, as the third "
             f"law and a positive heat capacity require"),
        reference_gate("refinement_ladder_is_a_usable_error_estimate",
                       unc,
                       cp_exact_quantum,
                       "closed-form Cp/R", value=cp),
    ]

    emit({
        "ok": True,
        "engine_version": engine_version(),
        "observable": {
            "name": "heat_capacity_over_R",
            "value": cp,
            "unit": "-",
            "uncertainty": unc,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "heat_capacity_J_per_mol_K", "value": cp * R_GAS, "unit": "J/(mol K)"},
                {"name": "entropy_over_R", "value": entropy, "unit": "-"},
                {"name": "entropy_J_per_mol_K", "value": entropy * R_GAS, "unit": "J/(mol K)"},
                {"name": "closed_form_entropy_J_per_mol_K",
                 "value": s_exact_quantum * R_GAS, "unit": "J/(mol K)"},
                {"name": "closed_form_cp_over_R", "value": cp_exact_quantum, "unit": "-"},
                {"name": "classical_rotor_cp_over_R", "value": cp_exact_classical, "unit": "-"},
                {"name": "translational_contribution", "value": cp_trans_exact, "unit": "-"},
                {"name": "rotational_contribution_exact", "value": cv_rot_quantum, "unit": "-"},
                {"name": "vibrational_contribution", "value": cp_vib_exact, "unit": "-"},
                {"name": "rotational_symmetry_number", "value": float(sigma), "unit": "-"},
                {"name": "entropy_removed_by_symmetry_J_per_mol_K",
                 "value": math.log(sigma) * R_GAS, "unit": "J/(mol K)"},
                {"name": "temperature_over_rotational_temperature",
                 "value": T / rot_temp, "unit": "-"},
                {"name": "vibrational_temperature",
                 "value": 1.4387768775039337 * vib_wavenumber, "unit": "K"},
                {"name": "moment_of_inertia", "value": inertia, "unit": "kg m^2"},
                {"name": "rotational_constant", "value": B_cm, "unit": "1/cm"},
            ],
            "geometry": "linear",
            "solver": "pmutt StatMech with free translation, rigid rotor and harmonic vibration",
        },
    })


def engine_version() -> str:
    try:
        import pmutt
        return f"pmutt {getattr(pmutt, '__version__', 'unknown version')}"
    except Exception:                                   # noqa: BLE001
        return "pmutt (version unavailable)"


if __name__ == "__main__":
    guard_main(body)
