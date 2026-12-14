#!/usr/bin/env python3
"""Gas-column engine: fixed-bed breakthrough with RUPTURA.

Runs inside the RUPTURA environment.

A linear (Henry) isotherm has an exact retention time: the concentration front moves
at the interstitial velocity divided by the retardation factor. That closed form is
the reference this engine confronts, so a column simulation cannot report a
breakthrough at the wrong time and still look converged.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import (emit, gate, guard_main, read_params, reference_gate,  # noqa: E402
                   refinement_uncertainty, widen_to)


def body() -> None:
    p = read_params()
    os.environ.setdefault("MPLCONFIGDIR", "/tmp/lane-mpl-cache")
    os.makedirs(os.environ["MPLCONFIGDIR"], exist_ok=True)
    import numpy as np
    import ruptura

    henry = float(p["henry_coefficient_mol_per_kg_Pa"])
    L = float(p["column_length_m"])
    u = float(p["interstitial_velocity_m_per_s"])
    eps = float(p["void_fraction"])
    rho_p = float(p["particle_density_kg_per_m3"])
    T = float(p["temperature_K"])
    P = float(p["total_pressure_Pa"])
    y_target = float(p["target_mole_fraction"])
    kldf = float(p["mass_transfer_coefficient_per_s"])
    disp = float(p["axial_dispersion_m2_per_s"])
    base_grid = int(round(p["grid_points"]))

    # RUPTURA's native extension segfaults inside MixturePrediction::computeFastIAST
    # when an adsorbing component is given an empty isotherm list, which is what a zero
    # Henry coefficient produces. Refuse before invoking the solver rather than letting
    # a C++ crash become the answer.
    if henry <= 0.0:
        emit({
            "ok": False,
            "note": ("a zero Henry coefficient leaves the adsorbing component with an "
                     "empty isotherm, which crashes RUPTURA's native mixture-prediction "
                     "routine; with no adsorption the breakthrough time is just the "
                     "column transit time and no column simulation is needed"),
            "engine_version": "ruptura 1.0.4 (iRASPA)",
            "observable": None,
            "gates": [gate("henry_coefficient_is_positive", "numerical", False,
                           f"henry_coefficient = {henry:g} mol/(kg Pa)")],
            "diagnostics": {"degenerate_input": "zero Henry coefficient",
                            "native_crash_avoided": True},
        })
        return

    # Exact linear-isotherm retardation: the front velocity is u / (1 + (1-e)/e * rho_p * K * R T)
    R_GAS = 8.31446261815324
    # Henry constant in mol/(kg Pa) converted to a dimensionless partition on concentration
    K_dimensionless = henry * rho_p * R_GAS * T
    retardation = 1.0 + (1.0 - eps) / eps * K_dimensionless
    t_break_exact = L / u * retardation
    # How many mass-transfer time constants the front actually experiences. Below about 5
    # the breakthrough front is strongly right-skewed and its 50 % crossing is not an
    # estimator of the mean residence time.
    #
    # The clean k_LDF*L/u is the Stanton number of the CARRIER, which crosses the bed in one
    # transit time. The adsorbing front does not: it arrives at L/u*retardation, so it sits
    # in the column `retardation` times longer and equilibrates that many more times. Using
    # the carrier's number here understates the transfer units by the retardation factor and
    # switches off checks that would have passed -- measured on a 13X design point at
    # R = 150.9, the carrier number is 0.205 while the front's is 31.0, and the absolute
    # retardation reference it withdrew was inside its own 10 % tolerance at 4.47 %.
    carrier_stanton = kldf * L / u
    stanton = carrier_stanton * retardation

    def run(grid, steps, dt):
        # WriteEvery controls how many time snapshots come back. Leaving it huge returns
        # only the initial state, which looks like a column that never breaks through.
        # Every frame is now recorded: `steps // 400` held the output stride at
        # horizon/400 no matter how fine dt became, so all three "refinement levels"
        # landed on the SAME 0.09 s lattice and the published half-width was exactly half
        # of one recorded frame -- a write-stride artefact presented as a discretization
        # interval on a quantity the stride could not resolve.
        write_every = 1
        components = ruptura.Components([
            {"MoleculeName": "target", "GasPhaseMolFraction": y_target,
             "isotherms": [["Henry", henry]],
             "MassTransferCoefficient": kldf,
             "AxialDispersionCoefficient": disp,
             "CarrierGas": False},
            {"MoleculeName": "carrier", "GasPhaseMolFraction": max(1.0 - y_target, 1e-9),
             "isotherms": [], "CarrierGas": True},
        ])
        model = ruptura.Breakthrough(
            components=components, DisplayName="candidate",
            Temperature=T, NumberOfTimeSteps=steps, NumberOfGridPoints=grid,
            PrintEvery=10 ** 9, WriteEvery=write_every,
            TotalPressure=P, ColumnVoidFraction=eps, PressureGradient=0.0,
            ParticleDensity=rho_p, ColumnEntranceVelocity=u, ColumnLength=L,
            TimeStep=dt, PulseTime=None, MixturePredictionMethod="IAST",
        )
        return np.asarray(model.compute(), dtype=float)

    # The horizon cannot be sized from the textbook retardation, because the solver's
    # own retardation constant differs from it. Probe first, then extend until the
    # front actually arrives, exactly as the circuit engine widens its voltage sweep.
    # RUPTURA's breakthrough time is strongly sensitive to the time step in this
    # regime, so dt is pinned to a fraction of the column transit time rather than
    # being derived from the horizon. Otherwise extending the horizon silently
    # coarsens the resolution and moves the answer.
    dt_target = (L / u) / 200.0

    def measure(grid, horizon, dt=None):
        dt = dt if dt is not None else dt_target
        steps = int(min(max(round(horizon / dt), 500), 200000))
        data = run(grid, steps, dt)
        outlet = data[:, -1, :]
        # RUPTURA writes column 0 as the DIMENSIONLESS time t*v_in/L and column 1 as the
        # time in MINUTES (breakthrough.cpp:1354-1355). Reading column 0 and labelling it
        # seconds made every published breakthrough time wrong by the factor L/u -- 1.0 s
        # instead of 3.0 s for a column with no adsorption at all, where the answer must
        # be exactly the transit time. The error is unbounded: it is L/u.
        times = outlet[:, 1] * 60.0
        norm = outlet[:, 8]
        idx = int(np.argmax(norm >= 0.5)) if np.any(norm >= 0.5) else -1
        return ((float(times[idx]) if idx >= 0 else float("nan")),
                float(np.nanmax(norm)), steps, dt)

    horizon = 4.0 * L / u
    attempts = []
    for _ in range(7):
        tb, peak, steps, dt = measure(base_grid, horizon)
        attempts.append({"horizon": horizon, "peak": peak, "broke_through": peak >= 0.5})
        if peak >= 0.5:
            break
        horizon *= 3.0

    ladder, labels, meta = [], [], []
    for gmult, dmult, tag in ((1.0, 1.0, "base"), (1.5, 0.5, "finer"), (2.0, 0.25, "finest")):
        grid = max(int(round(base_grid * gmult)), 20)
        tb, peak, steps, dt = measure(grid, horizon, dt_target * dmult)
        ladder.append(tb)
        labels.append(f"{grid} grid points, dt={dt:.4g} s")
        meta.append({"grid": grid, "steps": steps, "dt": dt, "horizon": horizon,
                     "t_breakthrough": tb, "max_normalised_outlet": peak,
                     "final_normalised_outlet": peak})

    t_break = ladder[-1]
    unc = refinement_uncertainty(ladder, labels, "breakthrough time")
    reached = meta[-1]["max_normalised_outlet"] >= 0.5

    # RUPTURA's internal density and velocity conventions are not documented well
    # enough to pin the ABSOLUTE retardation constant from outside. What IS
    # convention-free is linearity: for a Henry isotherm the breakthrough time must be
    # an exactly affine function of the Henry coefficient. Three points at the SAME
    # time discretisation must therefore be collinear, whatever the solver's internal
    # density basis or velocity definition happens to be.
    t_transit = L / u
    fitted_transit = float("nan")
    linearity_ok, linearity_detail = False, "not evaluated"
    linearity_probe_attempted = False
    linearity_probe_completed = False
    linearity_probe_detail = "not required"
    linearity_probe_meta = {}
    multi = []
    negligible = reached and (t_break - t_transit) < 5.0 * meta[-1]["dt"]
    # The 50 % crossing is a useful retardation diagnostic only once mass transfer is
    # fast enough that the front is not strongly shape dominated.  Skipping the three
    # extra solves below that regime also avoids presenting an inapplicable probe as
    # evidence about the solver's physics.
    should_probe_linearity = reached and not negligible and stanton >= 5.0
    if should_probe_linearity:
        linearity_probe_attempted = True
        grid = meta[-1]["grid"]
        try:
            # All three Henry values share ONE horizon, sized for the slowest of them,
            # so every run has an identical time discretisation and the collinearity
            # test is not confounded by resolution.
            # Three equally spaced coefficients at and below the requested state test
            # the same affine Henry law without manufacturing a 3K extrapolation.  The
            # latter can be substantially stiffer than the candidate the caller asked us
            # to verify and therefore tests a different numerical envelope.
            probe_factors = (0.5, 0.75, 1.0)
            predicted_nominal_exact = t_break_exact
            predicted_nominal_observed = t_break
            # Do not inherit the coarse-grid search horizon here.  A coarse profile can
            # fail to cross even when both refined profiles do, making that horizon tens
            # of times longer than the physical event and silently consuming the fixed
            # step budget.  Size from the exact and observed refined estimates instead.
            shared_horizon = 1.25 * max(
                predicted_nominal_exact, predicted_nominal_observed, t_break
            )
            max_probe_steps = 200000
            # Preserve the finest main-run dt exactly.  Coarsening it to fit a budget made
            # high-retardation fronts disappear numerically, even though the requested K
            # case had converged at this dt.  If the exact budget cannot cover the shared
            # horizon, the numerical probe must abstain rather than change its equation.
            shared_dt = meta[-1]["dt"]
            shared_steps = max(500, int(math.ceil(shared_horizon / shared_dt)))
            if shared_steps > max_probe_steps:
                raise RuntimeError(
                    f"scaled-Henry probe needs {shared_steps} steps, above the "
                    f"declared budget {max_probe_steps}"
                )
            # About four thousand output frames keep the interpolated 50 % crossing
            # well resolved without retaining every internal step in memory.
            shared_write_every = max(shared_steps // 4000, 1)

            def interpolated_crossing_seconds(outlet):
                times = outlet[:, 1] * 60.0
                norm = outlet[:, 8]
                hits = np.flatnonzero(norm >= 0.5)
                if hits.size == 0:
                    return float("nan")
                hi = int(hits[0])
                if hi == 0:
                    return float(times[0])
                lo = hi - 1
                y0, y1 = float(norm[lo]), float(norm[hi])
                if not (math.isfinite(y0) and math.isfinite(y1)) or abs(y1 - y0) < 1e-15:
                    return float(times[hi])
                fraction = (0.5 - y0) / (y1 - y0)
                return float(times[lo] + fraction * (times[hi] - times[lo]))

            def at(factor):
                comp = ruptura.Components([
                    {"MoleculeName": "target", "GasPhaseMolFraction": y_target,
                     "isotherms": [["Henry", henry * factor]],
                     "MassTransferCoefficient": kldf,
                     "AxialDispersionCoefficient": disp, "CarrierGas": False},
                    {"MoleculeName": "carrier", "GasPhaseMolFraction": max(1.0 - y_target, 1e-9),
                     "isotherms": [], "CarrierGas": True},
                ])
                m = ruptura.Breakthrough(
                    components=comp, DisplayName=f"candidate_{factor:g}K", Temperature=T,
                    NumberOfTimeSteps=shared_steps, NumberOfGridPoints=grid,
                    PrintEvery=10 ** 9, WriteEvery=shared_write_every,
                    TotalPressure=P, ColumnVoidFraction=eps, PressureGradient=0.0,
                    ParticleDensity=rho_p, ColumnEntranceVelocity=u, ColumnLength=L,
                    TimeStep=shared_dt, PulseTime=None,
                    MixturePredictionMethod="IAST")
                dd = np.asarray(m.compute(), dtype=float)
                oo = dd[:, -1, :]
                return interpolated_crossing_seconds(oo)

            trio = [at(factor) for factor in probe_factors]
            multi = trio
            linearity_probe_meta = {
                "factors": list(probe_factors),
                "predicted_nominal_exact_s": predicted_nominal_exact,
                "predicted_nominal_observed_s": predicted_nominal_observed,
                "horizon_s": shared_horizon,
                "dt_s": shared_dt,
                "steps": shared_steps,
                "write_every": shared_write_every,
                "crossings_s": trio,
            }
            if all(math.isfinite(v) for v in trio):
                linearity_probe_completed = True
                d1 = trio[1] - trio[0]
                d2 = trio[2] - trio[1]
                factor_step = probe_factors[1] - probe_factors[0]
                fitted_transit = trio[0] - d1 * probe_factors[0] / factor_step
                ratio = d2 / d1 if abs(d1) > 1e-12 else float("inf")
                linearity_ok = abs(ratio - 1.0) < 0.12
                linearity_detail = (
                    f"breakthrough at 0.5K, 0.75K and K on one shared time grid is "
                    f"{trio[0]:.5g}, {trio[1]:.5g}, {trio[2]:.5g} s. Equal Henry "
                    f"increments must give equal time increments: {d1:.5g} s then "
                    f"{d2:.5g} s, ratio {ratio:.4f} against the exact value 1. This is "
                    f"convention free: it does not depend on how the solver defines its "
                    f"particle density or velocity basis")
                linearity_probe_detail = (
                    f"all 0.5K, 0.75K and K fronts crossed within {shared_horizon:.5g} s "
                    f"using {shared_steps} shared steps at dt={shared_dt:.5g} s"
                )
            else:
                linearity_detail = f"a scaled-coefficient run did not break through: {trio}"
                linearity_probe_detail = linearity_detail
        except Exception as exc:  # noqa: BLE001
            linearity_detail = f"{type(exc).__name__}: {exc}"
            linearity_probe_detail = linearity_detail

    finite_ladder = [math.isfinite(m["t_breakthrough"]) for m in meta]
    finest_two_finite = all(finite_ladder[-2:])
    if math.isfinite(fitted_transit):
        transit_gate = gate(
            "breakthrough_after_the_solver_transit_time", "physical",
            t_break >= fitted_transit - 1e-9,
            f"breakthrough at {t_break:.5g} s against the solver's own zero-adsorption "
            f"transit time {fitted_transit:.5g} s, obtained by extrapolating the affine "
            "Henry fit to K=0. Adsorption can only delay the front",
        )
    else:
        transit_gate = {
            "name": "breakthrough_after_the_solver_transit_time",
            "kind": "physical",
            "status": "not_applicable",
            "detail": ("the scaled-Henry probe did not establish a finite intercept, so "
                       "the solver's transit time was not independently measured"),
        }

    if negligible:
        linearity_gate = {
            "name": "retardation_is_linear_in_the_henry_coefficient",
            "kind": "physical",
            "status": "not_applicable",
            "detail": (f"the retarded part {t_break - t_transit:.4g} s is smaller than "
                       f"a few time steps ({meta[-1]['dt']:.4g} s), so the slope cannot "
                       "be resolved"),
        }
    elif not reached:
        linearity_gate = {
            "name": "retardation_is_linear_in_the_henry_coefficient",
            "kind": "physical",
            "status": "not_applicable",
            "detail": "the base front did not reach the outlet, so no linearity probe exists",
        }
    elif stanton < 5.0:
        linearity_gate = {
            "name": "retardation_is_linear_in_the_henry_coefficient",
            "kind": "physical",
            "status": "not_applicable",
            "detail": (f"transfer units k_LDF*L*retardation/u={stanton:.4g} is below 5; "
                       "the 50 percent crossing is "
                       "shape-dominated and is not a valid retardation-linearity test"),
        }
    elif not linearity_probe_completed:
        linearity_gate = {
            "name": "retardation_is_linear_in_the_henry_coefficient",
            "kind": "physical",
            "status": "not_applicable",
            "detail": ("the numerical scaled-Henry probe did not complete; no physical "
                       "linearity claim is graded from missing solver output"),
        }
    else:
        linearity_gate = gate(
            "retardation_is_linear_in_the_henry_coefficient", "physical",
            linearity_ok, linearity_detail,
        )

    gates = [
        gate("two_finest_profiles_reach_breakthrough", "numerical",
             finest_two_finite,
             "breakthrough times per grid: "
             + str([float(f"{m['t_breakthrough']:.4g}") for m in meta]) + " s"),
        ({"name": "coarse_refinement_profile_available", "kind": "numerical",
          "status": "passed" if finite_ladder[0] else "warning",
          "detail": ("the coarse level reached breakthrough"
                     if finite_ladder[0] else
                     "the coarse level did not reach breakthrough; the uncertainty "
                     "therefore uses the two finite refined levels and records the "
                     "dropped level explicitly")}),
        gate("front_reached_the_outlet", "numerical", reached,
             f"maximum normalised outlet composition {meta[-1]['max_normalised_outlet']:.4f}; "
             f"below 0.5 the breakthrough time is not defined on this horizon"),
        ({"name": "scaled_henry_probe_completed", "kind": "numerical",
          "status": "not_applicable",
          "detail": ("the scaled-Henry probe is only required for a resolved, "
                     "high-Stanton breakthrough front")}
         if not linearity_probe_attempted else
         gate("scaled_henry_probe_completed", "numerical",
              linearity_probe_completed, linearity_probe_detail)),
        gate("outlet_composition_bounded", "physical",
             0.0 <= meta[-1]["max_normalised_outlet"] <= 1.0 + 2e-2,
             f"normalised outlet composition peaks at "
             f"{meta[-1]['max_normalised_outlet']:.6f}; a column cannot enrich above feed "
             f"for a single adsorbing species with a favourable linear isotherm"),
        transit_gate,
        linearity_gate,
        gate("grid_refinement_converged", "numerical",
             all(math.isfinite(v) for v in ladder[-2:])
             and abs(ladder[-1] - ladder[-2]) <= max(0.02 * abs(ladder[-1]), 1e-9),
             f"breakthrough time across the grid ladder: {[f'{v:.5g}' for v in ladder]} s"),
        # Now enforced. The claim that RUPTURA's conventions were "not established from
        # outside" was wrong -- its equations are in breakthrough.cpp:149,481-483 and
        # reduce to exactly the retardation this file computes, with v_in declared as the
        # interstitial velocity. Switching this check off on that false premise is what
        # let the L/u unit error above survive: the 3.25x gap it was reporting as an
        # unexplained convention difference WAS the bug.
        #
        # It is enforced only where the 50 % crossing is a fair estimator of the mean
        # residence time. At low Stanton number the response is strongly right-skewed and
        # the median sits well below the mean, which is a property of the measurement, not
        # of the column.
        ({"name": "absolute_retardation_reference", "kind": "physical",
          "status": ("passed" if (math.isfinite(t_break) and math.isfinite(t_break_exact)
                                  and abs(t_break - t_break_exact)
                                  <= 0.10 * abs(t_break_exact)) else "failed"),
          "detail": (f"the textbook retardation L/u*(1+(1-e)/e*rho*K*R*T) gives "
                     f"{t_break_exact:.5g} s against the solver's {t_break:.5g} s, a "
                     f"relative difference of "
                     f"{abs(t_break - t_break_exact) / max(abs(t_break_exact), 1e-30):.3g}. "
                     f"The front's transfer-unit count k_LDF*L*retardation/u is {stanton:.4g}, "
                     f"above the 5 needed for the 50 % crossing to track the mean "
                     f"residence time")}
         if stanton >= 5.0 else
         {"name": "absolute_retardation_reference", "kind": "numerical",
          "status": "not_applicable",
          "detail": (f"the textbook retardation gives {t_break_exact:.5g} s against the "
                     f"solver's {t_break:.5g} s, but the front's transfer-unit count "
                     f"k_LDF*L*retardation/u is {stanton:.4g}, below 5. At that "
                     f"mass-transfer rate the "
                     f"breakthrough curve is strongly right-skewed and its 50 % crossing "
                     f"is far below the mean residence time, so the comparison would "
                     f"fail on the shape of the front rather than on the retardation")}),
    ]

    emit({
        "ok": True,
        "engine_version": "ruptura 1.0.4 (iRASPA)",
        "observable": {
            "name": "breakthrough_time_s",
            "value": t_break if reached else None,
            "unit": "s",
            "uncertainty": unc,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "textbook_retardation_breakthrough_time", "value": t_break_exact, "unit": "s"},
                {"name": "breakthrough_time_at_half_henry",
                 "value": multi[0] if len(multi) > 0 else float("nan"), "unit": "s"},
                {"name": "breakthrough_time_at_three_quarter_henry",
                 "value": multi[1] if len(multi) > 1 else float("nan"), "unit": "s"},
                {"name": "breakthrough_time_at_nominal_henry_probe",
                 "value": multi[2] if len(multi) > 2 else float("nan"), "unit": "s"},
                {"name": "retardation_factor", "value": retardation, "unit": "-"},
                {"name": "nominal_transit_time_L_over_u", "value": t_transit, "unit": "s"},
                {"name": "solver_fitted_transit_time", "value": fitted_transit, "unit": "s"},
                {"name": "dimensionless_partition", "value": K_dimensionless, "unit": "-"},
                {"name": "peclet_number", "value": u * L / max(disp, 1e-30), "unit": "-"},
                {"name": "mass_transfer_stanton_number", "value": carrier_stanton, "unit": "-"},
                {"name": "front_transfer_units", "value": stanton, "unit": "-"},
            ],
            "grid_ladder": meta,
            "horizon_attempts": attempts,
            "scaled_henry_probe": linearity_probe_meta,
            "solver": "ruptura.Breakthrough.compute, single adsorbing species plus inert carrier",
        },
    })


if __name__ == "__main__":
    guard_main(body)
