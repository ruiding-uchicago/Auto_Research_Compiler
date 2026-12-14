#!/usr/bin/env python3
"""Solution-chemistry engine: ionic strength, activity and Debye screening length.

Runs inside the pyEQL environment.
The Debye length has an exact closed form for a fully dissociated strong electrolyte,
so the engine confronts pyEQL's ionic strength with the analytic value and reports the
screening length that every electrolyte-gated device model needs.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import (emit, gate, guard_main, read_params, reference_gate,  # noqa: E402
                   refinement_uncertainty, widen_to)

NA = 6.02214076e23
E_CHARGE = 1.602176634e-19
K_B = 1.380649e-23
EPS_0 = 8.8541878128e-12

SALTS = {
    0: {"name": "NaCl", "cation": "Na[+1]", "anion": "Cl[-1]", "nu_c": 1, "nu_a": 1,
        "z_c": 1, "z_a": -1, "M_g_per_mol": 58.44277},
    1: {"name": "KCl", "cation": "K[+1]", "anion": "Cl[-1]", "nu_c": 1, "nu_a": 1,
        "z_c": 1, "z_a": -1, "M_g_per_mol": 74.5513},
    2: {"name": "CaCl2", "cation": "Ca[+2]", "anion": "Cl[-1]", "nu_c": 1, "nu_a": 2,
        "z_c": 2, "z_a": -1, "M_g_per_mol": 110.984},
    3: {"name": "Na2SO4", "cation": "Na[+1]", "anion": "SO4[-2]", "nu_c": 2, "nu_a": 1,
        "z_c": 1, "z_a": -2, "M_g_per_mol": 142.0421},
}


def water_density(T):
    """Density of liquid water in kg/L, Kell equation, valid 0-150 C."""
    t = T - 273.15
    num = (999.83952 + 16.945176 * t - 7.9870401e-3 * t ** 2
           - 46.170461e-6 * t ** 3 + 105.56302e-9 * t ** 4 - 280.54253e-12 * t ** 5)
    return num / (1.0 + 16.879850e-3 * t) / 1000.0


def water_permittivity(T):
    """Relative permittivity of liquid water, Malmberg-Maryott correlation (0-100 C)."""
    t = T - 273.15
    return 87.740 - 0.40008 * t + 9.398e-4 * t * t - 1.410e-6 * t ** 3


def body() -> None:
    p = read_params()

    c = float(p["concentration_mol_per_L"])
    T = float(p["temperature_K"])
    salt = SALTS[int(round(p["salt_code"]))]

    # Exact ionic strength for a fully dissociated strong electrolyte, mol/L.
    nu_c, nu_a, z_c, z_a = salt["nu_c"], salt["nu_a"], salt["z_c"], salt["z_a"]
    ionic_strength_exact = 0.5 * (nu_c * c * z_c ** 2 + nu_a * c * z_a ** 2)

    eps_r = water_permittivity(T)

    def debye(I_mol_per_L):
        """Gouy-Chapman screening length in nm from ionic strength in mol/L."""
        I_si = I_mol_per_L * 1000.0 * NA            # ions per m^3 scale
        if I_si <= 0:
            return float("inf")
        kappa2 = 2.0 * I_si * E_CHARGE ** 2 / (eps_r * EPS_0 * K_B * T)
        return 1e9 / math.sqrt(kappa2)

    # pyEQL is the engine under test; it must agree with the exact ionic strength.
    pyeql_I = float("nan")
    pyeql_note = ""
    conductivity = float("nan")
    activity = float("nan")
    solution_density = float("nan")
    try:
        from pyEQL import Solution
        sol = Solution(
            {salt["cation"]: f"{nu_c * c} mol/L", salt["anion"]: f"{nu_a * c} mol/L"},
            temperature=f"{T} K",
        )
        try:
            pyeql_I = float(sol.ionic_strength.magnitude)
        except Exception:  # noqa: BLE001
            pyeql_I = float(sol.ionic_strength)
        try:
            conductivity = float(sol.conductivity.to("S/m").magnitude)
        except Exception:  # noqa: BLE001
            pass
        try:
            activity = float(sol.get_activity_coefficient(salt["cation"]))
        except Exception:  # noqa: BLE001
            pass
        try:
            solution_density = float(sol.density.to("kg/L").magnitude)
        except Exception:  # noqa: BLE001
            pass
    except Exception as exc:  # noqa: BLE001
        pyeql_note = f"{type(exc).__name__}: {exc}"

    # Debye-Huckel limiting-law activity coefficient, an independent reference.
    A_dh = 1.8246e6 / (eps_r * T) ** 1.5
    log_gamma = -A_dh * (z_c ** 2) * math.sqrt(max(ionic_strength_exact, 0.0))
    gamma_dh = 10.0 ** log_gamma

    lam = debye(ionic_strength_exact)
    ladder, labels = [], []
    for scale, tag in ((0.999, "-0.1 %"), (1.0, "nominal"), (1.001, "+0.1 %")):
        ladder.append(debye(ionic_strength_exact * scale))
        labels.append(f"ionic strength {tag}")
    unc = refinement_uncertainty(ladder, labels, "Debye length", value=lam)
    # Nothing here is refined. The Debye length is a closed-form evaluation and the
    # "ladder" is a +-0.1 % perturbation of the ionic strength, so the published width is
    # exactly half of a constant this file chose; changing 0.999/1.001 to 0.9/1.1 would
    # make the "uncertainty" 5 %. Labelling it as discretization told a reader it was a
    # convergence result.
    unc["kind"] = "sensitivity_interval"
    unc["basis"] = ("Debye length recomputed with the ionic strength moved by +-0.1 %. "
                    "This is the sensitivity of a closed-form expression to its input, "
                    "not a discretization error and not a confidence interval. The "
                    "dominant real uncertainty here is the primitive-model assumption "
                    "itself, which is not represented by any number in this record.")

    # pyEQL reports ionic strength on a MOLAL basis (mol per kg of SOLVENT) while the
    # closed form above is MOLAR (mol per litre of SOLUTION). The conversion divides by
    # the mass of solvent in one litre of solution, which is the solution density minus
    # the dissolved salt -- not the density of pure water. Using pure water made the
    # engine declare pyEQL physically contradicted from about 0.3 mol/L upward, inside
    # its own recommended range: at 1 mol/L NaCl the solution is 1.0371 kg/L and the
    # solvent is 0.9787 kg/L, while Kell gives 0.9970 for pure water. With the correct
    # denominator the closed form reproduces pyEQL to the last digit at every
    # concentration tested, up to 5 mol/L.
    molar_mass_kg = salt["M_g_per_mol"] / 1000.0
    if math.isfinite(solution_density) and solution_density > 0:
        solvent_kg_per_L = solution_density - c * molar_mass_kg
        density_basis = (f"the solution density pyEQL computed, {solution_density:.6f} "
                         f"kg/L, minus {c:g} mol/L x {molar_mass_kg * 1000:g} g/mol of "
                         f"dissolved {salt['name']}")
    else:
        solvent_kg_per_L = water_density(T)
        density_basis = (f"the Kell pure-water density {solvent_kg_per_L:.6f} kg/L, used "
                         f"only because pyEQL reported no solution density; this is exact "
                         f"only in the infinite-dilution limit")
    ionic_strength_molal = (ionic_strength_exact / solvent_kg_per_L
                            if solvent_kg_per_L > 0 else float("nan"))
    # The pure-water fallback IS the original defect: without a solution density the
    # conversion neglects the dissolved salt's own mass, which crosses this gate's
    # tolerance at about 0.3 mol/L. If that branch is taken above the dilute limit, say
    # so rather than compare two bases and blame the electrolyte.
    fallback_is_valid = (math.isfinite(solution_density) and solution_density > 0) \
        or ionic_strength_exact <= 0.3
    pyeql_ok = math.isfinite(pyeql_I)
    agree = pyeql_ok and fallback_is_valid and math.isfinite(ionic_strength_molal) and (
        abs(pyeql_I - ionic_strength_molal) / max(ionic_strength_molal, 1e-30) < 5e-3)

    gates = [
        gate("pyeql_constructed_the_solution", "numerical", pyeql_ok,
             pyeql_note or f"pyEQL ionic strength = {pyeql_I:.9g} mol/kg, which is pyEQL's molal basis"),
        # A disagreement between two unit conventions is a numerical statement about this
        # comparison, not a claim that the electrolyte's physics is impossible.
        ({"name": "ionic_strength_matches_closed_form", "kind": "numerical",
          "status": "passed" if agree else "failed",
          "detail": (f"pyEQL {pyeql_I:.9g} mol/kg vs the closed form 0.5*sum(c_i z_i^2) = "
                     f"{ionic_strength_exact:.9g} mol/L converted to "
                     f"{ionic_strength_molal:.9g} mol/kg using {density_basis}")}
         if (pyeql_ok and fallback_is_valid) else
         {"name": "ionic_strength_matches_closed_form", "kind": "numerical",
          "status": "not_applicable",
          "detail": (f"pyEQL reported no solution density, so the molar-to-molal "
                     f"conversion would divide by the density of PURE water. That "
                     f"neglects the dissolved salt's own mass, "
                     f"{c * molar_mass_kg / max(water_density(T), 1e-30) * 100:.2f} % "
                     f"here, and crosses this gate's tolerance above about 0.3 mol/L. "
                     f"Comparing on that basis would blame the electrolyte for a unit "
                     f"conversion, which is the defect this branch exists to avoid.")}
         if pyeql_ok else
         {"name": "ionic_strength_matches_closed_form", "kind": "numerical",
          "status": "not_applicable",
          "detail": ("pyEQL produced no ionic strength, so no comparison was made. "
                     "Reporting this as passed would make 'checked and fine' and 'could "
                     "not check' indistinguishable in the gate summary.")}),
        gate("debye_length_positive_and_finite", "physical",
             math.isfinite(lam) and lam > 0, f"Debye length {lam:.6g} nm"),
        gate("closed_form_implementation_is_self_consistent", "numerical",
             abs(debye(ionic_strength_exact * 4.0) * 2.0 - lam) / max(lam, 1e-30) < 1e-9,
             "quadrupling the ionic strength halves the screening length. This is an "
             "algebraic identity of this file's own debye() -- 1/sqrt(4x) is exactly "
             "half of 1/sqrt(x) in IEEE-754 -- so it is a unit test of the "
             "implementation, not a check on pyEQL. It was previously graded physical, "
             "where it would have produced `contradicted` for an arithmetic slip and "
             "could never fail in any case"),
        ({"name": "activity_coefficient_below_unity", "kind": "physical",
          "status": ("passed" if (0.0 < activity <= 1.0 + 1e-9) else "failed"),
          "detail": (f"pyEQL mean activity coefficient {activity:.6g} at an ionic "
                     f"strength of {ionic_strength_exact:.4g} mol/L. Below 0.1 mol/L the "
                     f"Debye-Huckel limiting law requires it to be under one")}
         if (math.isfinite(activity) and ionic_strength_exact <= 0.1) else
         {"name": "activity_coefficient_below_unity", "kind": "physical",
          "status": "not_applicable",
          "detail": (f"pyEQL activity coefficient {activity:.6g} at an ionic strength of "
                     f"{ionic_strength_exact:.4g} mol/L. Above about 0.1 mol/L a mean "
                     f"activity coefficient legitimately exceeds one -- CaCl2, LiBr and "
                     f"HCl all do -- so the dilute bound is not applicable and asserting "
                     f"it would contradict a correct answer"
                     if math.isfinite(activity) else
                     "pyEQL produced no activity coefficient, so nothing was checked")}),
        # `gate(..., True, ...)` with WARNING in the detail cannot fail, and
        # gate_summary -- which is what a router reads -- showed `warning: 0` for a
        # 0.5 mol/L solution whose reported screening length, 0.43 nm, is shorter than a
        # chloride ion. The boolean is now the status.
        {"name": "within_dilute_debye_huckel_envelope", "kind": "numerical",
         "status": "passed" if ionic_strength_exact <= 0.1 else "warning",
         "detail":
             ((f"ionic strength {ionic_strength_exact:.4g} mol/L is inside the dilute "
               f"regime where the linearised theory holds")
              if ionic_strength_exact <= 0.1 else
              (f"ionic strength {ionic_strength_exact:.4g} mol/L exceeds roughly "
               f"0.1 mol/L, where the linearised Poisson-Boltzmann "
               f"treatment and the Debye-Huckel limiting law both lose quantitative "
               f"meaning; the number is reported but it is an extrapolation"))},
    ]

    emit({
        "ok": True,
        "engine_version": "pyEQL + closed-form Gouy-Chapman",
        "observable": {
            "name": "debye_length_nm",
            "value": lam,
            "unit": "nm",
            "uncertainty": unc,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "ionic_strength_exact", "value": ionic_strength_exact, "unit": "mol/L"},
                {"name": "ionic_strength_exact_molal", "value": ionic_strength_molal, "unit": "mol/kg"},
                {"name": "solvent_mass_per_litre_of_solution",
                 "value": solvent_kg_per_L, "unit": "kg/L"},
                {"name": "solution_density", "value": solution_density, "unit": "kg/L"},
                {"name": "pure_water_density_kell", "value": water_density(T), "unit": "kg/L"},
                {"name": "ionic_strength_pyeql_molal", "value": pyeql_I, "unit": "mol/kg"},
                {"name": "water_relative_permittivity", "value": eps_r, "unit": "-"},
                {"name": "debye_huckel_activity_coefficient", "value": gamma_dh, "unit": "-"},
                {"name": "pyeql_activity_coefficient", "value": activity, "unit": "-"},
                {"name": "conductivity", "value": conductivity, "unit": "S/m"},
                {"name": "bjerrum_length",
                 "value": 1e9 * E_CHARGE ** 2 / (4 * math.pi * eps_r * EPS_0 * K_B * T),
                 "unit": "nm"},
            ],
            "salt": salt["name"],
            "solver": "pyEQL solution model with an analytic Gouy-Chapman screening length",
        },
    })


if __name__ == "__main__":
    guard_main(body)
