#!/usr/bin/env python3
"""Catalysis engine: reversible A<=>B kinetics, batch equilibrium and CSTR conversion.

Runs inside the Cantera environment.  The mechanism is written from the
caller's thermodynamic and Arrhenius parameters, so any candidate reaction can be
submitted; nothing here is hash-pinned to a fixture.
"""

from __future__ import annotations

import math
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import emit, gate, guard_main, read_params, refinement_uncertainty  # noqa: E402

R_GAS = 8.31446261815324
T0 = 300.0
CP_A = 29.1
CP_B = 31.0

MECH = """description: candidate-lane generated reversible mechanism
generator: physroute-candidate-lane
cantera-version: 3.2.0
units: {{length: m, time: s, quantity: mol, activation-energy: J/mol}}

phases:
- name: gas
  thermo: ideal-gas
  elements: [C]
  species: [A, B]
  kinetics: gas
  reactions: all
  state: {{T: {T} K, P: {P} Pa, X: {{A: {xa}, B: {xb}}}}}

species:
- name: A
  composition: {{C: 1}}
  thermo: {{model: constant-cp, T0: 300 K, h0: 0 J/mol, s0: 0 J/mol/K, cp0: {cpa} J/mol/K}}
- name: B
  composition: {{C: 1}}
  thermo: {{model: constant-cp, T0: 300 K, h0: {dh} J/mol, s0: {ds} J/mol/K, cp0: {cpb} J/mol/K}}

reactions:
- equation: A <=> B
  rate-constant: {{A: {pre}, b: {bexp}, Ea: {ea} J/mol}}
"""


def analytic_kc(T: float, dh: float, ds: float) -> float:
    """Closed-form equilibrium constant from the declared constant-cp thermodynamics."""
    dh_t = dh + (CP_B - CP_A) * (T - T0)
    ds_t = ds + (CP_B - CP_A) * math.log(T / T0)
    return math.exp(-(dh_t - T * ds_t) / (R_GAS * T))


def body() -> None:
    p = read_params()
    import cantera as ct

    T = float(p["temperature_K"])
    P = float(p["pressure_Pa"])
    xa_raw = float(p["inlet_mole_fraction_A"])
    xa = min(max(xa_raw, 1e-30), 1.0)
    xb = max(1.0 - xa, 1e-30)
    tau = float(p["residence_time_s"])
    dh = float(p["delta_h_J_per_mol"])
    ds = float(p["delta_s_J_per_mol_K"])

    text = MECH.format(
        T=T, P=P, xa=xa, xb=xb, cpa=CP_A, cpb=CP_B, dh=dh, ds=ds,
        pre=float(p["pre_exponential_A"]),
        bexp=float(p["temperature_exponent"]),
        ea=float(p["activation_energy_J_per_mol"]),
    )
    if xa_raw <= 0.0:
        emit({
            "ok": False,
            "note": ("the feed contains no A, so a conversion of A is not defined (0/0); "
                     "this is a well-posed degenerate input, not a physics violation - "
                     "ask for the equilibrium composition instead"),
            "engine_version": "cantera",
            "observable": None,
            "gates": [gate("feed_contains_the_reactant", "numerical", False,
                           f"inlet_mole_fraction_A = {xa_raw:g}")],
            "diagnostics": {"degenerate_input": "pure-B feed"},
        })
        return

    tmp = tempfile.mkdtemp(prefix="lane-cantera-")
    try:
        path = os.path.join(tmp, "candidate.yaml")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

        def fresh():
            g = ct.Solution(path)
            g.TPX = T, P, {"A": xa, "B": xb}
            return g

        gas = fresh()
        iA, iB = gas.species_index("A"), gas.species_index("B")
        total0 = gas.density_mole
        kf = float(gas.forward_rate_constants[0])
        kr = float(gas.reverse_rate_constants[0])
        kc_cantera = kf / kr if kr > 0 else float("inf")
        kc_analytic = analytic_kc(T, dh, ds)

        # ---- closed batch reactor to equilibrium, on a real tolerance ladder -----
        conversions, ratios, labels = [], [], []
        reactor = None
        for rtol, atol, label in ((1e-8, 1e-18, "loose"), (1e-11, 1e-22, "medium"), (1e-14, 1e-24, "tight")):
            g = fresh()
            reactor = ct.IdealGasConstPressureReactor(g, energy="off")
            net = ct.ReactorNet([reactor])
            net.rtol, net.atol = rtol, atol
            horizon = 200.0 / max(kf + kr, 1e-300)
            net.advance(min(horizon, 1.0e6))
            X = reactor.thermo.X
            xA, xB = float(X[iA]), float(X[iB])
            ratios.append(xB / xA if xA > 0 else float("inf"))
            conversions.append(1.0 - xA / xa)
            labels.append(label)

        eq_ratio = ratios[-1]
        eq_conv = conversions[-1]
        Xf = reactor.thermo.X
        xA_f, xB_f = float(Xf[iA]), float(Xf[iB])
        total1 = reactor.thermo.density_mole

        # ---- CSTR at the requested residence time --------------------------------
        upstream = ct.Reservoir(fresh())
        cstr_gas = fresh()
        cstr = ct.IdealGasReactor(cstr_gas, energy="off")
        cstr.volume = 1.0
        downstream = ct.Reservoir(fresh())
        mdot = cstr.mass / tau if tau > 0 else 0.0
        inlet = ct.MassFlowController(upstream, cstr, mdot=mdot)
        ct.PressureController(cstr, downstream, primary=inlet, K=1.0e-5)
        netc = ct.ReactorNet([cstr])
        netc.rtol, netc.atol = 1.0e-12, 1.0e-22
        netc.advance(60.0 * tau if tau > 0 else 1.0)
        Xc = cstr.thermo.X
        xA_c = float(Xc[iA])
        cstr_conv = 1.0 - xA_c / xa
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # The batch leg integrates for min(200/(kf+kr), 1e6) s. For a slow reaction that cap
    # truncates the trajectory, and the truncated composition is NOT an equilibrium
    # conversion. Publishing it and then failing the Kc check accused the physics of
    # being wrong when the integration simply had not finished.
    characteristic = 1.0 / max(kf + kr, 1e-300)
    horizon_used = min(200.0 * characteristic, 1.0e6)
    reached = (math.isfinite(kc_cantera)
               and abs(eq_ratio - kc_cantera) / max(abs(kc_cantera), 1e-300) < 1e-4)
    if not reached:
        emit({
            "ok": False,
            "note": (f"the batch reactor did not reach equilibrium within the integration "
                     f"budget: characteristic time {characteristic:.4g} s against a horizon "
                     f"of {horizon_used:.4g} s, leaving B/A = {eq_ratio:.6g} against "
                     f"Kc = {kc_cantera:.6g}. The truncated composition is not an "
                     f"equilibrium conversion and is not published"),
            "engine_version": f"cantera {ct.__version__}",
            "observable": None,
            "gates": [gate("batch_reactor_reached_equilibrium", "numerical", False,
                           f"B/A={eq_ratio:.9g} vs Kc={kc_cantera:.9g}; characteristic time "
                           f"{characteristic:.4g} s, horizon {horizon_used:.4g} s"),
                      gate("cantera_Kc_matches_independent_thermodynamics", "physical",
                           abs(kc_cantera - kc_analytic) / max(abs(kc_analytic), 1e-300) < 1e-6,
                           f"Cantera Kc={kc_cantera:.12g}, closed-form Kc={kc_analytic:.12g}")],
            "diagnostics": {"secondary_observables": [
                {"name": "equilibrium_constant_Kc", "value": kc_cantera, "unit": "-"},
                {"name": "characteristic_time", "value": characteristic, "unit": "s"},
                {"name": "integration_horizon", "value": horizon_used, "unit": "s"},
            ]},
        })
        return

    # analytic CSTR conversion for a first-order reversible reaction, as a cross-check
    da = tau * (kf + kr)
    cstr_analytic = (tau * (kf * xa - kr * xb)) / (1.0 + da) / xa if xa > 0 else float("nan")

    # A negative conversion is not an error: it means the feed composition already lies

    # past equilibrium, so the reaction runs backward and the species is produced rather

    # than consumed. Saying so explicitly matters, because a reader who sees a negative

    # conversion with no explanation reasonably concludes the engine is broken -- and an

    # independent reviewer did.

    feed_ratio = ((1.0 - xa_raw) / xa_raw) if xa_raw > 0 else float("inf")

    runs_in_reverse = feed_ratio > kc_cantera


    gates = [

        {"name": "reaction_direction_is_stated", "kind": "numerical", "status": "passed",

         "detail": (f"the feed has B/A = {feed_ratio:.6g} against an equilibrium constant "

                    f"Kc = {kc_cantera:.6g}, so the reaction runs "

                    + ("BACKWARD: the feed is already past equilibrium, the species is "

                       "produced rather than consumed, and the conversion is correctly "

                       "NEGATIVE" if runs_in_reverse else

                       "forward and the conversion is positive"))},
        gate("solver_produced_finite_state", "numerical",
             all(math.isfinite(v) for v in (xA_f, xB_f, eq_ratio, cstr_conv)),
             f"x_A={xA_f:.6g}, x_B={xB_f:.6g}, CSTR conversion={cstr_conv:.6g}"),
        gate("mole_fractions_sum_to_one", "physical", abs(xA_f + xB_f - 1.0) < 1e-9,
             f"sum = {xA_f + xB_f:.12f}"),
        gate("mole_fractions_non_negative", "physical", xA_f >= -1e-12 and xB_f >= -1e-12,
             f"min = {min(xA_f, xB_f):.3e}"),
        gate("total_moles_conserved", "physical",
             abs(total1 - total0) / max(abs(total0), 1e-300) < 1e-6,
             f"n0={total0:.9g}, n1={total1:.9g} mol/m^3"),
        gate("equilibrium_ratio_equals_Kc", "physical",
             math.isfinite(kc_cantera) and abs(eq_ratio - kc_cantera) / max(abs(kc_cantera), 1e-300) < 1e-4,
             f"B/A={eq_ratio:.9g} vs Kc={kc_cantera:.9g}"),
        gate("cantera_Kc_matches_independent_thermodynamics", "physical",
             abs(kc_cantera - kc_analytic) / max(abs(kc_analytic), 1e-300) < 1e-6,
             f"Cantera Kc={kc_cantera:.12g}, closed-form Kc={kc_analytic:.12g}"),
        gate("cstr_state_between_inlet_and_equilibrium", "physical",
             min(0.0, eq_conv) - 1e-6 <= cstr_conv <= max(0.0, eq_conv) + 1e-6,
             f"CSTR conversion {cstr_conv:.6g} lies between the inlet (0) and equilibrium "
             f"({eq_conv:.6g}); the reaction may run in either direction"),
        gate("tolerance_refinement_converged", "numerical",
             abs(conversions[-1] - conversions[0]) <= max(1e-4 * abs(conversions[-1]), 1e-12),
             f"conversion across tolerance ladder: {[f'{v:.9g}' for v in conversions]}"),
    ]

    emit({
        "ok": True,
        "engine_version": f"cantera {ct.__version__}",
        "observable": {
            "name": "equilibrium_conversion_of_A",
            "value": eq_conv,
            "unit": "-",
            "uncertainty": refinement_uncertainty(conversions, labels, "equilibrium conversion"),
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "equilibrium_constant_Kc", "value": kc_cantera, "unit": "-"},
                {"name": "forward_rate_constant", "value": kf, "unit": "1/s"},
                {"name": "reverse_rate_constant", "value": kr, "unit": "1/s"},
                {"name": "cstr_conversion_of_A", "value": cstr_conv, "unit": "-"},
                {"name": "cstr_conversion_first_order_estimate", "value": cstr_analytic, "unit": "-"},
                {"name": "equilibrium_mole_fraction_B", "value": xB_f, "unit": "-"},
                {"name": "characteristic_time", "value": 1.0 / max(kf + kr, 1e-300), "unit": "s"},
                {"name": "damkohler_number", "value": da, "unit": "-"},
            ],
            "independent_closed_form_Kc": kc_analytic,
            "temperature_K": T,
            "solver": "cantera IdealGasConstPressureReactor (batch) + IdealGasReactor (CSTR)",
        },
    })


if __name__ == "__main__":
    guard_main(body)
