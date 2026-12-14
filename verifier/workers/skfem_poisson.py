#!/usr/bin/env python3
"""Continuum-PDE engine: finite-element Poisson solution against its exact series.

Runs inside the lane's own .venv-lane (scikit-fem).  This is the honest small
version of a general PDE capability: a real assembled stiffness matrix and a real
linear solve, on a problem whose exact solution is a convergent Fourier series, so
the engine can always confront its answer with the truth.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import (emit, gate, guard_main, read_params, reference_gate,  # noqa: E402
                   refinement_uncertainty, widen_to)


def exact_peak(width, height, k, q, terms=200):
    """Exact centre value of -k laplacian(u) = q on a rectangle, u = 0 on the boundary.

    Single series, summed over one index only:

        u(0,0) = (q/k) * ( a^2/8 - sum_{odd m} 4 a^2 (-1)^((m-1)/2)
                                   / (pi^3 m^3 cosh(m pi b / 2a)) )

    with `a` the SHORTER side, so the cosh argument is large and the sum converges
    geometrically. The previous double series over both indices converged as the
    conditionally convergent Leibniz sum and was only good to 1.6e-3 relative at large
    aspect ratio -- worse than the FEM answer it was supposed to be the truth for, so a
    correct solution was refused because the reference, not the solver, was inaccurate.
    """
    a, b = (width, height) if width <= height else (height, width)
    total = 0.0
    for m in range(1, terms, 2):
        arg = m * math.pi * b / (2.0 * a)
        if arg > 700.0:
            break
        total += (4.0 * a * a * ((-1) ** ((m - 1) // 2))
                  / (math.pi ** 3 * m ** 3 * math.cosh(arg)))
    return (q / k) * (a * a / 8.0 - total)


def body() -> None:
    p = read_params()
    import numpy as np
    import skfem
    from skfem import Basis, ElementTriP1, MeshTri, asm, condense, solve
    from skfem.models.poisson import laplace, unit_load

    a = float(p["width_m"])
    b = float(p["height_m"])
    k = float(p["thermal_conductivity_W_per_m_K"])
    q = float(p["source_density"])
    level = int(round(p["refinement_level"]))

    ladder, labels, meta = [], [], []
    for lv in (level, level + 1, level + 2):
        mesh = MeshTri().refined(lv)
        # scale the unit square to the requested rectangle
        mesh = mesh.scaled(np.array([a, b]))
        basis = Basis(mesh, ElementTriP1())
        A = k * asm(laplace, basis)
        f = q * asm(unit_load, basis)
        boundary_dofs = basis.get_dofs()
        u = solve(*condense(A, f, D=boundary_dofs))
        # The SIGNED extremum. `np.max` returned the Dirichlet zeros whenever the source
        # was a sink and the whole solution was negative, publishing 0.0 -- a boundary
        # node -- as the peak field, 100 % wrong, while three gates certified it.
        peak = float(u[int(np.argmax(np.abs(u)))])
        interior = np.setdiff1d(np.arange(u.size), np.asarray(boundary_dofs.flatten()))
        interior_min = float(np.min(u[interior])) if interior.size else 0.0
        interior_max = float(np.max(u[interior])) if interior.size else 0.0
        ladder.append(peak)
        labels.append(f"refinement level {lv} ({basis.N} dofs)")
        meta.append({"level": lv, "dofs": int(basis.N), "elements": int(mesh.t.shape[1]),
                     "peak": peak, "interior_min": interior_min,
                     "interior_max": interior_max})

    peak = ladder[-1]
    reference = exact_peak(a, b, k, q)
    unc = refinement_uncertainty(ladder, labels, "extreme field value", value=peak)
    widen_to(unc, reference)

    # Two-sided. A sink produces a negative field everywhere, which is correct.
    if q > 0:
        sign_ok = peak >= 0.0
        boundary_ok = meta[-1]["interior_min"] > -1e-12 * max(abs(peak), 1.0)
        boundary_detail = (f"minimum interior value {meta[-1]['interior_min']:.3e}; a "
                           f"positive source with zero Dirichlet data cannot pull the "
                           f"field negative anywhere inside")
    elif q < 0:
        sign_ok = peak <= 0.0
        boundary_ok = meta[-1]["interior_max"] < 1e-12 * max(abs(peak), 1.0)
        boundary_detail = (f"maximum interior value {meta[-1]['interior_max']:.3e}; a "
                           f"sink with zero Dirichlet data cannot push the field positive "
                           f"anywhere inside")
    else:
        sign_ok = abs(peak) < 1e-30
        boundary_ok = True
        boundary_detail = (f"the source is exactly zero, so the only solution is u = 0 "
                           f"everywhere and the extremum is {peak:.3e}")

    gates = [
        gate("linear_system_solved", "numerical", all(math.isfinite(v) for v in ladder),
             f"peak across the mesh ladder: {[f'{v:.9g}' for v in ladder]}"),
        gate("dirichlet_boundary_respected", "physical", boundary_ok, boundary_detail),
        gate("solution_sign_follows_source", "physical", sign_ok,
             f"source {q:g} gives an extremum of {peak:.6g}; the sign of the solution "
             f"follows the sign of the source for a zero-Dirichlet Poisson problem"),
        gate("mesh_refinement_converged", "numerical",
             abs(ladder[-1] - ladder[-2]) <= max(1e-3 * abs(ladder[-1]), 1e-14),
             f"last refinement step changed the peak by "
             f"{abs(ladder[-1] - ladder[-2]):.3e}"),
        gate("agrees_with_exact_fourier_series", "physical",
             abs(peak - reference) <= max(2e-2 * abs(reference), 1e-14),
             f"FEM peak {peak:.9g} vs exact series {reference:.9g} "
             f"(relative {abs(peak - reference) / max(abs(reference), 1e-300):.3e}); "
             f"linear elements converge as h^2 so a percent-level gap at this level "
             f"is expected, not a modelling error"),
        reference_gate("refinement_ladder_is_a_usable_error_estimate",
                       unc,
                       reference,
                       "exact Fourier-series peak", value=peak),
    ]

    emit({
        "ok": True,
        "engine_version": f"scikit-fem {skfem.__version__}",
        "observable": {
            "name": "extreme_field_value",
            "value": peak,
            "unit": "K",
            "uncertainty": unc,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "exact_series_extremum", "value": reference, "unit": "K"},
                {"name": "degrees_of_freedom", "value": float(meta[-1]["dofs"]), "unit": "-"},
                {"name": "elements", "value": float(meta[-1]["elements"]), "unit": "-"},
                {"name": "aspect_ratio", "value": a / b, "unit": "-"},
                # NOT a time. L^2/k with k a thermal conductivity has units m^3 K/W; a
                # diffusive time needs a volumetric heat capacity, which this engine does
                # not carry. It was published as seconds and handed to the Tier -1 screen
                # as a duration.
                {"name": "length_squared_over_conductivity",
                 "value": (min(a, b) ** 2) / max(k, 1e-300), "unit": "m^3 K/W"},
            ],
            "mesh_ladder": meta,
            "solver": "scikit-fem linear triangular elements, direct sparse solve",
        },
    })


if __name__ == "__main__":
    guard_main(body)
