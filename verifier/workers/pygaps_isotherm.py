#!/usr/bin/env python3
"""Adsorption engine: Langmuir isotherms, Henry constants, IAST binary selectivity.

Runs inside the pyGAPS environment.  Isotherm points are generated from the
caller's Langmuir parameters, fitted back by pyGAPS, and combined by IAST, so any
candidate adsorbent/adsorbate pair described by (n_sat, K) can be submitted.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import emit, gate, guard_main, not_established, read_params  # noqa: E402


def langmuir(p_bar, n_sat, k):
    return n_sat * k * p_bar / (1.0 + k * p_bar)


def make_points(pygaps, n_sat, k, temperature, adsorbate, p_max, n_points):
    # Span the component's own knee (p ~ 1/K) as well as the operating pressure, so a
    # very weak or very strong adsorbent is still fitted from a conditioned data set
    # rather than from a single straight line.
    knee = 1.0 / k if k > 0 else p_max
    lo = math.log10(max(min(p_max, knee) * 1e-4, 1e-30))
    hi = math.log10(max(max(p_max, knee) * 1e2, 1e-29))
    pressure = [10.0 ** (lo + (hi - lo) * i / (n_points - 1)) for i in range(n_points)]
    loading = [langmuir(p, n_sat, k) for p in pressure]
    iso = pygaps.PointIsotherm(
        pressure=pressure,
        loading=loading,
        material="candidate adsorbent",
        adsorbate=adsorbate,
        temperature=float(temperature),
        pressure_mode="absolute",
        pressure_unit="bar",
        loading_basis="molar",
        loading_unit="mol",
        material_basis="mass",
        material_unit="kg",
        temperature_unit="K",
    )
    return pressure, loading, iso


def spreading_pressure(n_sat, k, p_star):
    """Reduced spreading pressure of a Langmuir isotherm at hypothetical pressure p_star."""
    return n_sat * math.log1p(k * max(p_star, 0.0))


def solve_iast(pgi, models, yA, yB, P):
    loadings = pgi.iast_point_fraction(
        [models["A"], models["B"]],
        gas_mole_fraction=[max(yA, 1e-12), max(yB, 1e-12)],
        total_pressure=P,
        verbose=False,
    )
    return float(loadings[0]), float(loadings[1])


def body() -> None:
    p = read_params()
    import pygaps
    from pygaps.prediction import iast as pgi

    T = float(p["temperature_K"])
    nsA, kA = float(p["saturation_A_mol_per_kg"]), float(p["affinity_A_per_bar"])
    nsB, kB = float(p["saturation_B_mol_per_kg"]), float(p["affinity_B_per_bar"])
    P = float(p["total_pressure_bar"])
    yA = float(p["bulk_fraction_A"])
    yB = 1.0 - yA

    models, fits, point_counts = {}, {}, {}
    # The numerical model is parameterised as abstract components A and B.  Earlier
    # versions labelled them N2 and CH4 regardless of what the caller's Langmuir
    # parameters represented.  pyGAPS accepts an explicit Adsorbate object, so retain
    # honest generic identities instead of publishing fabricated chemistry metadata.
    # PointIsotherm compares its arguments to None before normalising them; the pyGAPS
    # Adsorbate.__eq__ implementation cannot compare an Adsorbate object to None.  Store
    # these two process-local aliases and pass their strings, which preserves the honest
    # generic labels without triggering that upstream comparison bug.
    pygaps.Adsorbate(name="component_A", store=True)
    pygaps.Adsorbate(name="component_B", store=True)
    component_adsorbates = {"A": "component_A", "B": "component_B"}
    for tag, (ns, k) in {"A": (nsA, kA), "B": (nsB, kB)}.items():
        ads = component_adsorbates[tag]
        pressure, loading, iso = make_points(pygaps, ns, k, T, ads, P, 25)
        model = pygaps.ModelIsotherm.from_pointisotherm(iso, model="Langmuir", verbose=False)
        params = {key: float(model.model.params[key]) for key in sorted(model.model.params)}
        predicted = [float(model.loading_at(v)) for v in pressure]
        resid = [a - b for a, b in zip(predicted, loading)]
        models[tag] = model
        point_counts[tag] = len(pressure)
        fits[tag] = {
            "params": params,
            "rmse": float(model.model.rmse),
            "max_abs_residual": max(abs(v) for v in resid),
            "declared_n_sat": ns,
            "declared_K": k,
        }

    # Henry constant is the P -> 0 slope of the Langmuir form: n_sat * K
    henry_A_declared = nsA * kA
    henry_B_declared = nsB * kB
    henry_A_fit = fits["A"]["params"].get("n_m", nsA) * fits["A"]["params"].get("K", kA)
    henry_B_fit = fits["B"]["params"].get("n_m", nsB) * fits["B"]["params"].get("K", kB)

    # pyGAPS numerical slope near zero pressure, as an independent path
    p_small = max(P * 1e-6, 1e-12)
    henry_A_numeric = float(models["A"].loading_at(p_small)) / p_small
    henry_B_numeric = float(models["B"].loading_at(p_small)) / p_small

    # ---- IAST ---------------------------------------------------------------
    iast_ok, iast_note = True, ""
    qA = qB = float("nan")
    try:
        loadings = pgi.iast_point_fraction(
            [models["A"], models["B"]],
            gas_mole_fraction=[max(yA, 1e-12), max(yB, 1e-12)],
            total_pressure=P,
            verbose=False,
        )
        qA, qB = float(loadings[0]), float(loadings[1])
    except Exception as exc:  # noqa: BLE001
        iast_ok, iast_note = False, f"{type(exc).__name__}: {exc}"

    if iast_ok and qB > 0 and yB > 0 and qA >= 0:
        selectivity = (qA / qB) / (yA / yB)
    else:
        selectivity = float("nan")

    # A finite-pressure Langmuir/IAST state cannot be handed to a linear Henry column
    # by reusing the P->0 tangent.  Publish the operating-state secants separately.  A
    # downstream adapter may deliberately approximate q=Kp with these coefficients, but
    # it can no longer make that approximation accidentally because the names and
    # quantity identities differ.
    partial_A_Pa = yA * P * 1.0e5
    partial_B_Pa = yB * P * 1.0e5
    operating_secant_A = (qA / partial_A_Pa
                           if iast_ok and qA >= 0.0 and partial_A_Pa > 0.0
                           else float("nan"))
    operating_secant_B = (qB / partial_B_Pa
                           if iast_ok and qB >= 0.0 and partial_B_Pa > 0.0
                           else float("nan"))

    # ideal-Henry-limit selectivity, an independent low-pressure reference
    henry_selectivity = (henry_A_declared / henry_B_declared) if henry_B_declared > 0 else float("nan")

    # single-component loadings at the partial pressures, for a consistency bound
    qA_pure = langmuir(P * yA, nsA, kA)
    qB_pure = langmuir(P * yB, nsB, kB)

    # The defining IAST condition is equality of the reduced spreading pressures at the
    # hypothetical pure-component pressures. pyGAPS only reports whether its root finder
    # raised; nothing checked whether the answer it returned actually satisfies IAST.
    pi_A = pi_B = float("nan")
    pi_consistent = False
    if iast_ok and qA > 0 and qB > 0:
        q_tot = qA + qB
        xA_ads, xB_ads = qA / q_tot, qB / q_tot
        if xA_ads > 0 and xB_ads > 0:
            pi_A = spreading_pressure(nsA, kA, P * yA / xA_ads)
            pi_B = spreading_pressure(nsB, kB, P * yB / xB_ads)
            scale = max(abs(pi_A), abs(pi_B), 1e-300)
            pi_consistent = abs(pi_A - pi_B) / scale < 1e-4

    gates = [

        gate("iast_spreading_pressures_equal", "numerical",
             (not iast_ok) or pi_consistent,
             f"reduced spreading pressures must be equal at the IAST solution: "
             f"pi_A={pi_A:.9g}, pi_B={pi_B:.9g}, relative difference "
             f"{abs(pi_A - pi_B) / max(abs(pi_A), abs(pi_B), 1e-300):.3e}"),
        gate("langmuir_fit_recovers_declared_parameters", "numerical",
             abs(henry_A_fit - henry_A_declared) / max(henry_A_declared, 1e-300) < 1e-3
             and abs(henry_B_fit - henry_B_declared) / max(henry_B_declared, 1e-300) < 1e-3,
             f"Henry A fit={henry_A_fit:.6g} vs declared={henry_A_declared:.6g}; "
             f"B fit={henry_B_fit:.6g} vs declared={henry_B_declared:.6g}"),
        gate("fit_residuals_small", "numerical",
             fits["A"]["max_abs_residual"] < 1e-6 * max(nsA, 1e-9)
             and fits["B"]["max_abs_residual"] < 1e-6 * max(nsB, 1e-9),
             f"max|residual| A={fits['A']['max_abs_residual']:.3e}, B={fits['B']['max_abs_residual']:.3e} mol/kg"),
        gate("numeric_henry_matches_analytic", "numerical",
             abs(henry_A_numeric - henry_A_declared) / max(henry_A_declared, 1e-300) < 1e-3,
             f"numeric slope={henry_A_numeric:.6g}, analytic n_sat*K={henry_A_declared:.6g} mol/kg/bar"),
        gate("iast_converged", "numerical", iast_ok, iast_note or "IAST solved"),
        gate("iast_loadings_non_negative", "physical",
             (not iast_ok) or (qA >= -1e-12 and qB >= -1e-12),
             f"q_A={qA:.6g}, q_B={qB:.6g} mol/kg"),
        gate("iast_loadings_below_saturation", "physical",
             (not iast_ok) or (qA <= nsA * (1 + 1e-9) and qB <= nsB * (1 + 1e-9)),
             f"q_A={qA:.6g}<=n_satA={nsA:g}; q_B={qB:.6g}<=n_satB={nsB:g}"),
        gate("mixture_loading_below_pure_component", "physical",
             (not iast_ok) or (qA <= qA_pure * (1 + 1e-6) and qB <= qB_pure * (1 + 1e-6)),
             f"competition must reduce loading: q_A={qA:.6g}<=q_A^pure={qA_pure:.6g}, "
             f"q_B={qB:.6g}<=q_B^pure={qB_pure:.6g}"),
    ]

    # Uncertainty must be an interval on the quantity actually reported. Refit BOTH
    # isotherms at three sampling densities and re-solve IAST each time.
    sel_ladder, sel_labels = [], []
    for n_pts in (9, 15, 25):
        try:
            _, _, isoA = make_points(
                pygaps, nsA, kA, T, component_adsorbates["A"], P, n_pts)
            _, _, isoB = make_points(
                pygaps, nsB, kB, T, component_adsorbates["B"], P, n_pts)
            mA = pygaps.ModelIsotherm.from_pointisotherm(isoA, model="Langmuir", verbose=False)
            mB = pygaps.ModelIsotherm.from_pointisotherm(isoB, model="Langmuir", verbose=False)
            a, b = solve_iast(pgi, {"A": mA, "B": mB}, yA, yB, P)
            if b > 0 and yB > 0:
                sel_ladder.append((a / b) / (yA / yB))
                sel_labels.append(f"{n_pts} isotherm points")
        except Exception:  # noqa: BLE001
            continue

    # A knob that cannot move the answer is not an uncertainty. The isotherm points come

    # from the exact Langmuir model with no noise, so a refit at any sampling density

    # recovers the same parameters to machine precision and this ladder can collapse to

    # zero width -- which then reads as a perfectly converged fit.

    _span = (max(sel_ladder) - min(sel_ladder)) if len(sel_ladder) >= 2 else float("nan")

    gates.append({

        "name": "selectivity_interval_measures_something", "kind": "numerical",

        "status": ("warning" if (len(sel_ladder) >= 2

                                 and _span <= 1e-9 * max(abs(selectivity), 1e-30))

                   else "passed"),

        "detail": (f"the sampling-density ladder spans {_span:.3g} in selectivity. The "

                   f"points are generated from a noiseless analytic isotherm, so a refit "

                   f"recovers the same n_sat and K exactly and the interval can collapse "

                   f"to zero; read the `degenerate` flag before taking it as convergence")})


    emit({
        "ok": True,
        "engine_version": f"pygaps {pygaps.__version__}",
        "observable": {
            "name": "iast_selectivity_A_over_B",
            "value": selectivity,
            "unit": "-",
            "uncertainty": (
                {
                    "kind": "fit_interval",
                    "low": min(sel_ladder),
                    "high": max(sel_ladder),
                    "half_width": 0.5 * (max(sel_ladder) - min(sel_ladder)),
                    "ladder": [{"level": l, "value": v}
                               for l, v in zip(sel_labels, sel_ladder)],
                    # A knob that cannot move the answer is not an uncertainty. The
                    # isotherm points are generated from the exact Langmuir model with no
                    # noise, so refitting at any sampling density recovers the declared
                    # n_sat and K to machine precision and the spread is ~4e-14 relative.
                    # The flag makes that visible instead of letting a zero-width interval
                    # read as a perfectly converged fit.
                    "degenerate": (max(sel_ladder) - min(sel_ladder))
                                  <= 1e-9 * max(abs(selectivity), 1e-30),
                    "basis": "the IAST selectivity itself, re-solved from isotherms refitted "
                             "at 9, 15 and 25 sampling points. This is fit sensitivity to "
                             "sampling density, not an experimental error bar -- and when "
                             "the points come from a noiseless analytic isotherm the refit "
                             "recovers the same parameters exactly, so the interval "
                             "collapses to zero and measures nothing. Check the "
                             "`degenerate` flag before reading it as a convergence result",
                }
                if len(sel_ladder) >= 2 and math.isfinite(selectivity)
                else not_established(
                    "IAST could not be re-solved on the refit ladder, so no interval is claimed"
                )
            ),
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "henry_constant_A", "value": henry_A_declared, "unit": "mol/kg/bar"},
                {"name": "henry_constant_B", "value": henry_B_declared, "unit": "mol/kg/bar"},
                {"name": "operating_secant_coefficient_A", "value": operating_secant_A,
                 "unit": "mol/(kg Pa)"},
                {"name": "operating_secant_coefficient_B", "value": operating_secant_B,
                 "unit": "mol/(kg Pa)"},
                {"name": "henry_limit_selectivity", "value": henry_selectivity, "unit": "-"},
                {"name": "iast_loading_A", "value": qA, "unit": "mol/kg"},
                {"name": "iast_loading_B", "value": qB, "unit": "mol/kg"},
                {"name": "pure_component_loading_A", "value": qA_pure, "unit": "mol/kg"},
                {"name": "pure_component_loading_B", "value": qB_pure, "unit": "mol/kg"},
                {"name": "total_mixture_loading_at_state",
                 "value": (qA + qB) if iast_ok else float("nan"), "unit": "mol/kg"},
                {"name": "spreading_pressure_A", "value": pi_A, "unit": "mol/kg"},
                {"name": "spreading_pressure_B", "value": pi_B, "unit": "mol/kg"},
            ],
            "fits": fits,
            "solver": "pygaps ModelIsotherm(Langmuir) + prediction.iast.iast_point_fraction",
            "component_labels": {"A": "component_A", "B": "component_B"},
            "isotherm_points_per_component": point_counts,
        },
    })


if __name__ == "__main__":
    guard_main(body)
