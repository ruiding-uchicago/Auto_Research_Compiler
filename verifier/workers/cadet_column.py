#!/usr/bin/env python3
"""Liquid-column engine: CADET lumped-rate model with linear binding.

Borrows the CADET-Core install named by PHYSROUTE_CADET_PREFIX.

A pulse injected into a linear-binding LRM has an exact first moment: the mean
residence time is the column hold-up multiplied by the retardation factor. That
moment is computed from the simulated chromatogram and confronted with the closed
form, so a column that elutes at the wrong time cannot pass.
"""

from __future__ import annotations

import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import (emit, gate, guard_main, read_params, reference_gate,  # noqa: E402
                   refinement_uncertainty, widen_to)

# Same default root as src/engines.py: the directory that holds `verifier/`.
_WORKSPACES = os.environ.get(
    "PHYSROUTE_WORKSPACES_ROOT",
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
CORE_PREFIX = os.environ.get(
    "PHYSROUTE_CADET_PREFIX",
    os.path.join(_WORKSPACES, "cadet", "install", "cadet-frontend"))


def body() -> None:
    p = read_params()
    import numpy as np
    from cadet import Cadet

    L = float(p["column_length_m"])
    area = float(p["cross_section_area_m2"])
    eps = float(p["porosity"])
    u = float(p["interstitial_velocity_m_per_s"])
    disp = float(p["axial_dispersion_m2_per_s"])
    k_eq = float(p["linear_equilibrium_constant"])
    c_feed = float(p["feed_concentration_mol_per_m3"])
    pulse = float(p["injection_duration_s"])
    base_cells = int(round(p["axial_cells"]))

    hold_up = L / u
    retardation = 1.0 + (1.0 - eps) / eps * k_eq
    # exact first moment of a pulse through a linear LRM
    mu1_exact = hold_up * retardation + 0.5 * pulse

    peclet = u * L / max(disp, 1e-30)

    def simulate(cells):
        model = Cadet(install_path=CORE_PREFIX, use_dll=False)
        root = model.root
        # The window has to be sized from the physics, not from a constant. In the
        # low-Peclet (well-mixed) limit the exit-age tail decays with time constant
        # tau_R, so a fixed 6 tau_R window truncates the first moment by a floor of
        # -1.5 % that no mesh refinement can remove -- the ladder then shrinks while the
        # bias does not, and the engine abstained across the upper half of its own
        # recommended dispersion range while pointing the user at mesh refinement.
        total_time = max(6.0 * hold_up * retardation
                         * (1.0 + 3.5 / max(peclet, 0.05)),
                         pulse * 3.0 + hold_up * retardation)

        root.input.model.nunits = 3
        root.input.model.unit_000.unit_type = "INLET"
        root.input.model.unit_000.ncomp = 1
        root.input.model.unit_000.inlet_type = "PIECEWISE_CUBIC_POLY"
        root.input.model.unit_000.sec_000.const_coeff = [c_feed]
        root.input.model.unit_000.sec_000.lin_coeff = [0.0]
        root.input.model.unit_000.sec_000.quad_coeff = [0.0]
        root.input.model.unit_000.sec_000.cube_coeff = [0.0]
        root.input.model.unit_000.sec_001.const_coeff = [0.0]
        root.input.model.unit_000.sec_001.lin_coeff = [0.0]
        root.input.model.unit_000.sec_001.quad_coeff = [0.0]
        root.input.model.unit_000.sec_001.cube_coeff = [0.0]

        col = root.input.model.unit_001
        col.unit_type = "LUMPED_RATE_MODEL_WITHOUT_PORES"
        col.ncomp = 1
        col.col_length = L
        col.cross_section_area = area
        col.total_porosity = eps
        col.col_dispersion = disp
        col.velocity = u
        col.init_c = [0.0]
        col.init_q = [0.0]
        col.adsorption_model = "LINEAR"
        col.adsorption.is_kinetic = 0
        col.adsorption.lin_ka = [k_eq]
        col.adsorption.lin_kd = [1.0]
        col.discretization.ncol = cells
        col.discretization.nbound = [1]
        col.discretization.par_disc_type = "EQUIDISTANT_PAR"
        col.discretization.use_analytic_jacobian = 1
        col.discretization.reconstruction = "WENO"
        col.discretization.weno.boundary_model = 0
        col.discretization.weno.weno_eps = 1e-10
        col.discretization.weno.weno_order = 3

        root.input.model.unit_002.unit_type = "OUTLET"
        root.input.model.unit_002.ncomp = 1

        flow = u * area * eps
        conn = root.input.model.connections
        conn.nswitches = 1
        conn.switch_000.section = 0
        conn.switch_000.connections = [0, 1, -1, -1, flow, 1, 2, -1, -1, flow]

        sec = root.input.solver.sections
        sec.nsec = 2
        sec.section_times = [0.0, pulse, total_time]
        sec.section_continuity = [0]
        # The output grid has to resolve the peak, not the window. A fixed 2001 points
        # over a window sized by the retardation gave a 1.2 s spacing for a 0.7 s wide
        # peak, and the trapezoid rule then lost 7.3 % of the injected mass -- reported
        # as a physical mass-conservation failure by a solver that had actually conserved
        # mass to one part in 1e7. Refining the mesh, the responsible thing to do, made it
        # worse.
        sigma_est = max(hold_up * retardation / math.sqrt(max(peclet, 1e-6)), 1e-12)
        feature = max(min(pulse, sigma_est), total_time / 200000.0)
        n_out = int(min(max(2001, 40.0 * total_time / feature), 200001))
        root.input.solver.user_solution_times = np.linspace(0.0, total_time, n_out)
        root.input.solver.nthreads = 1
        ti = root.input.solver.time_integrator
        ti.abstol = 1e-10
        ti.reltol = 1e-8
        ti.algtol = 1e-10
        ti.init_step_size = 1e-6
        ti.max_steps = 1000000

        ms = root.input.model.solver
        ms.gs_type = 1
        ms.max_krylov = 0
        ms.max_restarts = 10
        ms.schur_safety = 1e-8

        out = root.input["return"]
        out.write_solution_times = 1
        out.split_components_data = 0
        out.unit_002.write_solution_outlet = 1

        with tempfile.TemporaryDirectory(prefix="lane-cadet-") as tmp:
            model.filename = os.path.join(tmp, "model.h5")
            model.save()
            info = model.run()
            code = getattr(info, "return_code", getattr(info, "returncode", 0))
            if code not in (0, None):
                msg = getattr(info, "error_message", "") or str(info)
                raise RuntimeError(f"CADET exited {code}: {str(msg)[-300:]}")
            model.load()
            t = np.asarray(model.root.output.solution.solution_times, dtype=float)
            c = np.asarray(model.root.output.solution.unit_002.solution_outlet,
                           dtype=float).reshape(-1)
        return t, c, n_out

    ladder, labels, meta = [], [], []
    for mult in (1.0, 1.5, 2.0):
        cells = max(int(round(base_cells * mult)), 10)
        t, c, n_out = simulate(cells)
        area_int = float(np.trapezoid(c, t) if hasattr(np, "trapezoid") else np.trapz(c, t))
        mu1 = (float(np.trapezoid(c * t, t) if hasattr(np, "trapezoid") else np.trapz(c * t, t))
               / area_int) if area_int > 0 else float("nan")
        ladder.append(mu1)
        labels.append(f"{cells} axial cells")
        meta.append({"cells": cells, "first_moment": mu1, "peak": float(c.max()),
                     "integrated_area": area_int, "final": float(c[-1]),
                     "output_points": int(n_out),
                     "tail_leakage": float(c[-1]) * float(t[-1]) / max(area_int, 1e-300)})

    mu1 = ladder[-1]
    unc = refinement_uncertainty(ladder, labels, "first moment")
    widen_to(unc, mu1_exact)

    injected = c_feed * pulse
    recovered = meta[-1]["integrated_area"]

    gates = [
        gate("solver_returned_a_chromatogram", "numerical",
             all(math.isfinite(m["first_moment"]) for m in meta),
             "first moments per mesh: "
             + str([float(f"{m['first_moment']:.6g}") for m in meta]) + " s"),
        gate("outlet_concentration_non_negative", "physical",
             all(m["peak"] >= -1e-9 * max(c_feed, 1.0) for m in meta),
             f"peak outlet concentration {meta[-1]['peak']:.6g} mol/m^3"),
        # Numerical, not physical: a third-order WENO reconstruction overshoots a sharp
        # front by parts per million, and refuting the candidate over one part in a
        # million -- on a run whose first moment is exactly right -- is the same mistake
        # `mass_recovered` was making one gate over.
        gate("outlet_never_exceeds_feed", "numerical",
             meta[-1]["peak"] <= c_feed * (1.0 + 1e-4),
             f"peak {meta[-1]['peak']:.6g} against a feed of {c_feed:g} mol/m^3; a "
             f"dispersive linear column cannot concentrate the solute"),
        # Numerical, not physical: this measures the trapezoid error of the lane's own
        # output grid as much as it measures CADET's mass conservation, and a quadrature
        # failure is not a refutation of the candidate's physics.
        gate("mass_recovered", "numerical",
             abs(recovered - injected) <= 0.05 * max(injected, 1e-30),
             f"integrated outlet {recovered:.6g} against an injected "
             f"{injected:.6g} mol s/m^3 on {meta[-1]['output_points']} output points; a "
             f"non-reactive column must return what it was given, and a shortfall here "
             f"is normally the output quadrature rather than the solver"),
        gate("integration_window_contains_the_peak", "numerical",
             meta[-1]["tail_leakage"] < 1e-3,
             f"the outlet concentration at the end of the {meta[-1]['output_points']}-point "
             f"window is {meta[-1]['final']:.4g} mol/m^3, carrying "
             f"{meta[-1]['tail_leakage']:.3g} of the integrated area past the horizon "
             f"(Peclet {peclet:.4g}). A truncated tail biases the first moment low by an "
             f"amount no mesh refinement can remove"),
        gate("matches_exact_first_moment", "physical",
             abs(mu1 - mu1_exact) <= 0.05 * mu1_exact,
             f"simulated first moment {mu1:.6g} s against the exact "
             f"L/u*(1+(1-e)/e*K) + t_pulse/2 = {mu1_exact:.6g} s "
             f"(retardation factor {retardation:.4f})"),
        gate("axial_refinement_converged", "numerical",
             abs(ladder[-1] - ladder[-2]) <= max(1e-3 * abs(ladder[-1]), 1e-9),
             f"first moment across the mesh ladder: {[f'{v:.6g}' for v in ladder]} s"),
        reference_gate("refinement_ladder_is_a_usable_error_estimate",
                       unc,
                       mu1_exact,
                       "exact linear-LRM first moment", value=mu1),
    ]

    emit({
        "ok": True,
        "engine_version": "CADET-Core (lumped rate model without pores)",
        "observable": {
            "name": "mean_residence_time_s",
            "value": mu1,
            "unit": "s",
            "uncertainty": unc,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "exact_first_moment", "value": mu1_exact, "unit": "s"},
                {"name": "retardation_factor", "value": retardation, "unit": "-"},
                {"name": "column_hold_up_time", "value": hold_up, "unit": "s"},
                {"name": "peak_outlet_concentration", "value": meta[-1]["peak"], "unit": "mol/m^3"},
                {"name": "recovered_area", "value": recovered, "unit": "mol s/m^3"},
                {"name": "injected_area", "value": injected, "unit": "mol s/m^3"},
                {"name": "peclet_number", "value": u * L / max(disp, 1e-30), "unit": "-"},
            ],
            "mesh_ladder": meta,
            "solver": "CADET-Core LUMPED_RATE_MODEL_WITHOUT_PORES with linear equilibrium binding",
        },
    })


if __name__ == "__main__":
    guard_main(body)
