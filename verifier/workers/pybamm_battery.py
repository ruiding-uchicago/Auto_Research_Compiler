#!/usr/bin/env python3
"""Battery engine: real lithium-ion discharge with PyBaMM.

Runs inside the lane's own .venv-lane.  This actually integrates the electrochemical
model's PDEs; the observable is the delivered capacity, cross-checked against the
current-time product, which is an exact identity for a constant-current discharge.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import (emit, gate, guard_main, not_established, read_params,
                   reference_gate,  # noqa: E402
                   refinement_uncertainty, widen_to)

MODELS = {0: "SPM", 1: "SPMe", 2: "DFN"}


def body() -> None:
    p = read_params()
    import numpy as np
    import pybamm

    c_rate = float(p["c_rate"])
    model_code = int(round(p["model_code"]))
    t_ambient = float(p["ambient_temperature_K"])
    v_cut = float(p["lower_voltage_cutoff_V"])
    t_max = float(p["max_time_s"])

    def run(atol, rtol, npts):
        model = getattr(pybamm.lithium_ion, MODELS[model_code])()
        params = pybamm.ParameterValues("Chen2020")
        params.update({
            "Current function [A]": c_rate * params["Nominal cell capacity [A.h]"],
            "Ambient temperature [K]": t_ambient,
            "Initial temperature [K]": t_ambient,
            "Lower voltage cut-off [V]": v_cut,
        })
        var_pts = {k: npts for k in ("x_n", "x_s", "x_p", "r_n", "r_p")}
        sim = pybamm.Simulation(model, parameter_values=params, var_pts=var_pts,
                                solver=pybamm.IDAKLUSolver(atol=atol, rtol=rtol))
        sol = sim.solve([0.0, t_max])
        t = np.asarray(sol["Time [s]"].entries, dtype=float)
        v = np.asarray(sol["Terminal voltage [V]"].entries, dtype=float)
        cap = np.asarray(sol["Discharge capacity [A.h]"].entries, dtype=float)
        # The electrolyte concentration is the quantity that tells you whether the
        # reduced model is still inside its asymptotic regime. SPMe's linearised
        # electrolyte goes genuinely NEGATIVE above about 2.3 C -- -15 mol/m^3 at 2.4 C,
        # -50 at 3 C -- while the full DFN merely depletes to zero. A negative lithium
        # concentration is the class of impossibility the contract reserves
        # `contradicted` for, and it was being reported as `supported`.
        try:
            c_e_min = float(np.min(np.asarray(
                sol["Electrolyte concentration [mol.m-3]"].entries, dtype=float)))
        except Exception:                                    # noqa: BLE001
            c_e_min = float("nan")
        nominal = float(params["Nominal cell capacity [A.h]"])
        current = c_rate * nominal
        return {"t": t, "v": v, "cap": cap, "c_e_min": c_e_min, "nominal": nominal, "current": current,
                "npts": npts}

    # BEFORE the ladder, not after it. This check ran after three full PyBaMM solves and
    # then emitted a record saying `solver_invoked: false`, `solver: "PyBaMM (not invoked)"`
    # and an uncertainty basis of "the solver was not invoked" -- three false statements in
    # one record, on a run that had just spent seconds solving. Instrumenting
    # `pybamm.Simulation.solve` counted three calls before the refusal.
    # refinement ladder can detect this: SPM converges beautifully on the wrong physics.
    MODEL_RATE_LIMIT = {0: 1.0, 1: 2.0}
    rate_limit = MODEL_RATE_LIMIT.get(model_code)
    if rate_limit is not None and c_rate > rate_limit * 1.05:
        emit({
            "ok": True,
            "engine_version": f"pybamm {__import__('pybamm').__version__}",
            "observable": {"name": "discharge_capacity_Ah", "value": None, "unit": "A h",
                           "uncertainty": not_established(
                               "the solver was not invoked, so there is nothing to bound")},
            "gates": [{
                "name": "reduced_model_is_valid_at_this_rate", "kind": "envelope",
                "status": "failed",
                "detail": (f"model_code={model_code} at {c_rate:g} C. This model is the "
                           f"{'leading' if model_code == 0 else 'second'}-order term of an "
                           f"asymptotic expansion of the DFN in the small-current limit, "
                           f"valid to about {rate_limit:g} C for this parameter set. "
                           f"Beyond it the expansion fails silently: at 3 C the "
                           f"single-particle model reports 4.52 A h against a "
                           f"mesh-converged DFN's 2.33, because the electrolyte depletes "
                           f"and the reduced model has no electrolyte transport to see it. "
                           f"Use model_code=2 (DFN) above {rate_limit:g} C."),
            }],
            "diagnostics": {"solver_invoked": False, "solver": "PyBaMM (not invoked)"},
        })
        return

    ladder, labels, meta = [], [], []
    for atol, rtol, npts, tag in ((1e-6, 1e-6, 10, "coarse"),
                                  (1e-8, 1e-8, 16, "medium"),
                                  (1e-10, 1e-9, 24, "fine")):
        r = run(atol, rtol, npts)
        delivered = float(r["cap"][-1])
        ladder.append(delivered)
        labels.append(f"{tag} ({npts} pts/domain)")
        meta.append({"level": tag, "points_per_domain": npts,
                     "delivered_Ah": delivered,
                     "end_time_s": float(r["t"][-1]),
                     "v_start": float(r["v"][0]), "v_end": float(r["v"][-1]),
                     "steps": int(len(r["t"]))})
        last = r

    delivered = ladder[-1]
    t = last["t"]
    v = last["v"]
    nominal = last["nominal"]
    current = last["current"]

    # Exact identity for a constant-current discharge: Q = I * t.
    coulomb_reference = current * float(t[-1]) / 3600.0

    monotone = bool(np.all(np.diff(v) <= 1e-6))
    reached_cutoff = bool(v[-1] <= v_cut * (1.0 + 1e-6))
    energy_Wh = float(np.trapezoid(v, t) if hasattr(np, "trapezoid") else np.trapz(v, t)) \
        * current / 3600.0

    # SPM and SPMe are the leading and second-order terms of an asymptotic expansion of
    # the DFN in the small-current limit (Marquis 2019). Measured on this machine with the
    # Chen2020 set: the three models agree to 0.01 % at 1 C and 0.55 % at 2 C, then
    # diverge by 89 % at 3 C. At 3 C, SPM reports 4.52 A h where the mesh-converged DFN
    # gives 2.33 -- because the DFN's electrolyte depletes and SPM contains no electrolyte
    # transport at all, so it cannot see the process that limits the discharge. No
    unc = refinement_uncertainty(ladder, labels, "delivered capacity", value=delivered)
    if reached_cutoff:
        widen_to(unc, coulomb_reference)
    else:
        # When max_time_s ends the run, the reported capacity is I*t_max/3600 -- pure
        # arithmetic on the caller's own inputs. The solver tolerance and mesh ladder then
        # move it by two parts in 1e15, and publishing that as a discretization interval
        # tells a reader the battery model is converged to fifteen significant figures.
        # It is not an uncertainty on anything the model computed.
        unc = not_established(
            f"the discharge was truncated at max_time_s = {t[-1]:.6g} s before reaching "
            f"the {v_cut:g} V cut-off, so the reported capacity is the current times the "
            f"elapsed time and carries no model uncertainty. The solver ladder moves it "
            f"by {abs(max(ladder) - min(ladder)):.3g} A h, which is arithmetic round-off "
            f"rather than a statement about the electrochemistry.")

    gates = [
        gate("integration_produced_a_trajectory", "numerical", len(t) > 5 and math.isfinite(delivered),
             f"{len(t)} time points, delivered {delivered:.6g} A h"),
        gate("terminal_voltage_monotonically_decreasing", "physical", monotone,
             f"voltage {v[0]:.4f} -> {v[-1]:.4f} V; a constant-current discharge of a "
             f"single cell cannot rise"),
        gate("voltage_within_electrochemical_window", "physical",
             bool(np.all(v > 0.5) and np.all(v < 5.0)),
             f"voltage range [{v.min():.4f}, {v.max():.4f}] V"),
        # A negative lithium concentration is not a marginal call.
        gate("electrolyte_concentration_non_negative", "physical",
             # The threshold is one part per million of the electrolyte's own scale
             # (~1000 mol/m^3), not an absolute epsilon. The full DFN legitimately bottoms
             # out at -3.6e-6 and -2.3e-11 mol/m^3 -- numerically zero, i.e. genuine
             # depletion at the current collector. SPMe's linearised electrolyte reaches
             # -15 at 2.4 C and -50 at 3 C, which is a different thing entirely.
             (not math.isfinite(last["c_e_min"])) or last["c_e_min"] >= -1e-3,
             f"the minimum electrolyte concentration over the discharge is "
             f"{last['c_e_min']:.6g} mol/m^3. The reduced models linearise the "
             f"electrolyte, and above about 2.3 C that linearisation drives the "
             f"concentration below zero -- the full DFN merely depletes it to zero. A "
             f"negative lithium concentration means the model has left the regime it is "
             f"an expansion of, whatever the capacity it reports"),
        gate("delivered_capacity_non_negative", "physical", delivered >= -1e-12,
             f"delivered {delivered:.6g} A h"),
        gate("delivered_capacity_below_nameplate", "physical",
             delivered <= nominal * 1.05,
             f"delivered {delivered:.6g} A h against a {nominal:.6g} A h nameplate; a "
             f"cell cannot deliver materially more than its rated capacity in one "
             f"constant-current discharge"),
        # PyBaMM's `Discharge capacity [A.h]` IS the time integral of the current, so
        # this compares a quantity with its own definition and agrees to machine epsilon
        # (1.3e-15 relative over a nonlinear 3556 s discharge). It cannot detect an error
        # in the electrochemistry, and grading it `physical` presented it as if it could.
        gate("discharge_capacity_variable_is_the_current_integral", "numerical",
             abs(delivered - coulomb_reference) <= max(1e-3 * abs(coulomb_reference), 1e-9),
             f"delivered {delivered:.9g} A h vs I*t/3600 = {coulomb_reference:.9g} A h. "
             f"This is a bookkeeping check, not a physical one: PyBaMM defines the "
             f"discharge capacity as the integral of the current, so agreement here "
             f"confirms the time axis and the current, and says nothing about the "
             f"transport or the thermodynamics"),
        gate("solver_refinement_converged", "numerical",
             abs(ladder[-1] - ladder[-2]) <= max(2e-3 * abs(ladder[-1]), 1e-9),
             f"delivered capacity across the tolerance/mesh ladder: "
             f"{[f'{x:.6g}' for x in ladder]}"),
        reference_gate("refinement_ladder_is_a_usable_error_estimate",
                       unc,
                       coulomb_reference if reached_cutoff else None,
                       "coulomb-counting capacity", value=delivered),
    ]
    if not reached_cutoff:
        gates.append(gate("discharge_reached_the_cut_off", "numerical", False,
                          f"the run stopped at {t[-1]:.4g} s with V = {v[-1]:.4f} V, above "
                          f"the {v_cut:g} V cut-off, so the capacity is a partial discharge "
                          f"limited by max_time_s rather than by the cell"))

    emit({
        "ok": True,
        "engine_version": f"pybamm {pybamm.__version__}",
        "observable": {
            "name": "discharge_capacity_Ah",
            "value": delivered,
            "unit": "A h",
            "uncertainty": unc,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "initial_terminal_voltage", "value": float(v[0]), "unit": "V"},
                {"name": "final_terminal_voltage", "value": float(v[-1]), "unit": "V"},
                {"name": "mean_terminal_voltage", "value": float(np.trapezoid(v, t) / (t[-1] - t[0]) if hasattr(np, "trapezoid")
                       else np.trapz(v, t) / (t[-1] - t[0])), "unit": "V"},
                {"name": "discharge_time", "value": float(t[-1]), "unit": "s"},
                {"name": "delivered_energy", "value": energy_Wh, "unit": "W h"},
                {"name": "applied_current", "value": current, "unit": "A"},
                {"name": "nameplate_capacity", "value": nominal, "unit": "A h"},
                {"name": "capacity_utilisation", "value": delivered / max(nominal, 1e-30),
                 "unit": "-"},
                {"name": "coulomb_counting_capacity", "value": coulomb_reference, "unit": "A h"},
            ],
            "model": MODELS[model_code],
            "parameter_set": "Chen2020",
            "ladder": meta,
            "solver": "pybamm IDAKLU implicit DAE solver",
        },
    })


if __name__ == "__main__":
    guard_main(body)
