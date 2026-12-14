#!/usr/bin/env python3
"""Periodic-optics engine: rigorous coupled-wave analysis of a binary grating.

Runs inside the grcwa environment.

RCWA has an exact limit that costs nothing to check: set the grating fill factor to
0 or 1 and the structure becomes a uniform slab, whose reflectance and transmittance
follow the closed-form Airy expressions. The engine evaluates that limit on every
call, so a broken Fourier truncation cannot hide behind a plausible-looking spectrum.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import (emit, gate, guard_main, read_params, reference_gate,  # noqa: E402
                   refinement_uncertainty, widen_to)


def airy_rt(n, k, thickness_um, wavelength_um, angle_deg=0.0):
    """Exact reflectance and transmittance of a uniform slab in vacuum, p-polarised.

    The angle was previously absent, so an oblique-incidence RCWA solution was compared
    against the normal-incidence formula. At 45 degrees the solver was exact to six
    decimals and the engine reported `contradicted`, and `widen_to` then stretched the
    published interval to 19 % of the value to cover a reference that was simply the wrong
    quantity. grcwa is excited p-polarised, so the Fresnel coefficients are the p ones.
    """
    nc = complex(n, k)
    theta = math.radians(angle_deg)
    sin_i = math.sin(theta)
    cos_i = math.cos(theta)
    cos_t = (1.0 - (sin_i / nc) ** 2) ** 0.5
    # p-polarisation (TM): r = (n2 cos_i - n1 cos_t)/(n2 cos_i + n1 cos_t)
    r01 = (nc * cos_i - cos_t) / (nc * cos_i + cos_t)
    t01 = 2.0 * cos_i / (nc * cos_i + cos_t)
    t10 = 2.0 * nc * cos_t / (cos_t + nc * cos_i)
    beta = 2.0 * math.pi * nc * cos_t * thickness_um / wavelength_um
    e = complex(math.cos(beta.real), math.sin(beta.real)) * math.exp(-beta.imag)
    den = 1.0 - (r01 ** 2) * (e ** 2)
    r = (r01 - r01 * (e ** 2)) / den
    amp = t01 * t10 * e / den
    # Transmittance carries the impedance ratio; in vacuum on both sides it is one.
    return float(abs(r) ** 2), float(abs(amp) ** 2)


def body() -> None:
    p = read_params()
    import grcwa
    import numpy as np
    grcwa.set_backend("numpy")

    period = float(p["period_um"])
    thickness = float(p["grating_thickness_um"])
    n_ridge = float(p["ridge_refractive_index"])
    k_ridge = float(p["ridge_extinction_coefficient"])
    fill = float(p["fill_factor"])
    lam = float(p["wavelength_um"])
    theta = float(p["incidence_angle_deg"])
    base_orders = int(round(p["fourier_orders"]))

    freq = 1.0 / lam
    # grcwa truncates a TWO-dimensional reciprocal lattice. With a square cell the
    # requested nG is spent mostly on Gy orders that cannot couple to a y-uniform grating,
    # so raising it buys almost no in-plane resolution: requesting 12, 19 and 29 orders
    # gave 3, 5 and 5 usable x-orders, and the last two rungs then solved the IDENTICAL
    # discrete problem. `fourier_truncation_converged` duly reported a change of exactly
    # zero on an answer that was wrong by a factor of 12.7. A short y-period is physically
    # identical for a structure uniform in y and puts the whole truncation budget into x.
    L1, L2 = [period, 0.0], [0.0, period / 64.0]
    # The pattern is sampled on a grid, so the fill factor is quantised to 1/nx. At the
    # old nx = 96 a fill of 0.500 and 0.505 gave bit-identical answers, and 0.9959 rounded
    # to a solid slab while the engine still told the caller it was a genuine grating.
    nx, ny = 4096, 8

    def solve(nG):
        obj = grcwa.obj(nG, L1, L2, freq, theta * math.pi / 180.0, 0.0, verbose=0)
        obj.Add_LayerUniform(1.0, 1.0)                 # incident vacuum
        obj.Add_LayerGrid(thickness, nx, ny)           # patterned layer
        obj.Add_LayerUniform(1.0, 1.0)                 # exit vacuum
        obj.Init_Setup()
        eps_ridge = complex(n_ridge, k_ridge) ** 2
        pattern = np.ones((nx, ny), dtype=complex)
        n_fill = int(round(fill * nx))
        pattern[:n_fill, :] = eps_ridge
        obj.GridLayer_geteps(pattern.flatten())
        obj.MakeExcitationPlanewave(1.0, 0.0, 0.0, 0.0, order=0)
        # byorder=1 gives the per-order efficiencies. Without it grcwa returns the SUM
        # over every propagating order, which the engine published under the name
        # `zeroth_order_transmittance` while its own scope line said diffracted orders
        # were not resolved. At the declared defaults the two differ by 8.6 %.
        Rb, Tb = obj.RT_Solve(normalize=1, byorder=1)
        G = np.asarray(obj.G)
        zero = np.where((G[:, 0] == 0) & (G[:, 1] == 0))[0]
        i0 = int(zero[0]) if zero.size else int(np.argmax(np.abs(np.asarray(Tb))))
        in_plane = int(np.sum(G[:, 1] == 0))
        return (float(np.real(np.asarray(Rb)[i0])), float(np.real(np.asarray(Tb)[i0])),
                float(np.real(np.sum(Rb))), float(np.real(np.sum(Tb))),
                int(obj.nG), in_plane, int(round(fill * nx)) / nx)

    ladder, labels, meta = [], [], []
    for mult in (1.0, 1.6, 2.4):
        nG = max(int(round(base_orders * mult)), 5)
        R0, T0, Rtot, Ttot, used, in_plane, fill_used = solve(nG)
        ladder.append(T0)
        labels.append(f"{in_plane} in-plane orders ({used} total)")
        meta.append({"requested_orders": nG, "used_orders": used,
                     "in_plane_orders": in_plane, "R": R0, "T": T0,
                     "R_total": Rtot, "T_total": Ttot})

    R, T = meta[-1]["R"], meta[-1]["T"]
    R_total, T_total = meta[-1]["R_total"], meta[-1]["T_total"]
    fill_used = int(round(fill * nx)) / nx
    orders_grew = meta[-1]["in_plane_orders"] > meta[-2]["in_plane_orders"]

    # Exact uniform-slab limit, evaluated on the same solver at the same settings.
    # Key the uniform-limit branch on the REALISED fill, not the requested one. At the
    # old nx a requested 0.9959 became a solid slab and the engine still declined to run
    # the exact check, calling it "a genuine grating".
    is_uniform_ridge = fill_used >= 1.0 - 1e-12
    is_uniform_gap = fill_used <= 1e-12
    n_eff = n_ridge if is_uniform_ridge else (1.0 if is_uniform_gap else None)
    reference_T = None
    if n_eff is not None:
        _, reference_T = airy_rt(n_eff, k_ridge if is_uniform_ridge else 0.0, thickness,
                                 lam, theta)

    # grcwa factorises the permittivity by the Laurent rule (it inverts the Toeplitz
    # matrix of eps), not by Li's inverse rule. For TM at high index contrast that makes
    # convergence O(1/N) instead of exponential, and -- this is the part no ladder can see
    # -- every rung carries the SAME bias, so three self-consistent rungs can sit 4.6 %
    # below the converged answer while agreeing with each other to 0.05 %. An independent
    # Li-rule calculation at 1025 orders gives 0.5427848 for this engine's defaults against
    # the 0.5393 the ladder reports.
    #
    # Extrapolating in 1/N is the correct order for this error and recovers most of the
    # gap. It is NOT a substitute for Li's rule; it is a measurement of how far the ladder
    # still is from its own limit, published so a reader can see it.
    inv_orders = [1.0 / max(m["in_plane_orders"], 1) for m in meta]
    richardson = float("nan")
    if len(ladder) >= 2 and inv_orders[-1] != inv_orders[-2]:
        slope = ((ladder[-1] - ladder[-2]) / (inv_orders[-1] - inv_orders[-2]))
        richardson = ladder[-1] - slope * inv_orders[-1]

    unc = refinement_uncertainty(ladder, labels, "zeroth-order transmittance", value=T)
    if math.isfinite(richardson):
        widen_to(unc, richardson)
    if reference_T is not None:
        widen_to(unc, reference_T)

    absorbed = 1.0 - R_total - T_total
    lossless = k_ridge <= 0.0

    gates = [
        gate("solver_returned_finite_efficiencies", "numerical",
             all(math.isfinite(m["R"]) and math.isfinite(m["T"]) for m in meta),
             f"R={R:.6f}, T={T:.6f}"),
        gate("efficiencies_in_unit_interval", "physical",
             -1e-6 <= R_total <= 1 + 1e-6 and -1e-6 <= T_total <= 1 + 1e-6,
             f"summed R={R_total:.6f}, T={T_total:.6f}; zeroth order R0={R:.6f}, "
             f"T0={T:.6f}"),
        # RCWA's S-matrix conserves power by construction for a lossless stack at ANY
        # truncation, so this cannot fail and is recorded rather than asserted. It held to
        # 1e-13 on a run that was wrong by a factor of 12.7.
        {"name": "energy_conserved_for_a_lossless_grating", "kind": "physical",
         "status": "not_applicable" if lossless else
                   ("passed" if absorbed >= -5e-3 else "failed"),
         "detail": (f"R+T-1 = {R_total + T_total - 1.0:.3e} with k={k_ridge:g}. "
                    + ("For a lossless stack RCWA's scattering matrix conserves power "
                       "identically at every truncation, so this carries no information "
                       "about whether the truncation is adequate and is reported rather "
                       "than asserted." if lossless else
                       f"With loss present the absorbed fraction 1-R-T = {absorbed:.6f} "
                       f"must be non-negative."))},
        gate("fourier_truncation_converged", "numerical",
             orders_grew
             and abs(ladder[-1] - ladder[-2]) <= 0.01 * abs(ladder[-1]),
             f"zeroth-order transmittance across the ladder: "
             f"{[f'{v:.6f}' for v in ladder]} at "
             f"{[m['in_plane_orders'] for m in meta]} in-plane orders"
             + ("" if orders_grew else
                ". The last two rungs realised the SAME number of in-plane orders, so "
                "they solved an identical discrete problem and their agreement is not "
                "evidence of convergence")),
        gate("truncation_extrapolation_is_close_to_the_reported_value", "numerical",
             (not math.isfinite(richardson))
             or abs(richardson - T) <= max(0.02 * abs(T), 1e-6),
             f"extrapolating the order ladder in 1/N to infinite truncation gives "
             f"{richardson:.6f} against the reported {T:.6f}, a gap of "
             f"{abs(richardson - T) / max(abs(T), 1e-30) * 100:.2f} %. grcwa's Laurent "
             f"factorisation converges as 1/N for TM at high contrast, so the three rungs "
             f"can agree with each other far more closely than any of them agrees with "
             f"the limit; this gate measures that, and the published interval is widened "
             f"to cover the extrapolated value"),
        gate("requested_fill_factor_was_realised", "envelope",
             abs(fill_used - fill) <= 0.5 / nx + 1e-12,
             f"the pattern is sampled on {nx} points, so the fill factor is realised as "
             f"{fill_used:.6f} against the requested {fill:g} (quantum 1/{nx} = "
             f"{1.0 / nx:.3g})"),
    ]

    if reference_T is not None:
        gates.append(gate("uniform_limit_matches_exact_airy", "physical",
                          abs(T - reference_T) < max(1e-2, 0.03 * reference_T),
                          f"the realised fill factor {fill_used:g} makes this a uniform "
                          f"slab, whose exact Airy transmittance is {reference_T:.6f}; "
                          f"RCWA gives {T:.6f}. Note what this does NOT establish: at a "
                          f"uniform fill the Fourier expansion of the permittivity is "
                          f"diagonal, so three orders reproduce the exact answer to nine "
                          f"digits and any truncation passes. It confirms the geometry, "
                          f"the normalisation and the Airy formula, not the truncation"))
        gates.append(reference_gate("refinement_ladder_is_a_usable_error_estimate",
                                    unc,
                                    reference_T,
                                    "exact Airy transmittance of the uniform limit", value=T))
    else:
        gates.append({"name": "uniform_limit_matches_exact_airy", "kind": "physical",
                      "status": "not_applicable",
                      "detail": f"fill factor {fill:g} is a genuine grating, so no "
                                f"closed-form slab limit applies; set it to 0 or 1 to "
                                f"exercise the exact check"})

    emit({
        "ok": True,
        "engine_version": f"grcwa {grcwa.__version__}",
        "observable": {
            "name": "zeroth_order_transmittance",
            "value": T,
            "unit": "-",
            "uncertainty": unc,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "zeroth_order_reflectance", "value": R, "unit": "-"},
                {"name": "total_transmittance_all_orders", "value": T_total, "unit": "-"},
                {"name": "total_reflectance_all_orders", "value": R_total, "unit": "-"},
                {"name": "realised_fill_factor", "value": fill_used, "unit": "-"},
                {"name": "truncation_extrapolated_zeroth_order",
                 "value": richardson, "unit": "-"},
                {"name": "in_plane_fourier_orders",
                 "value": float(meta[-1]["in_plane_orders"]), "unit": "-"},
                {"name": "absorbed_fraction", "value": absorbed, "unit": "-"},
                {"name": "exact_uniform_limit_transmittance",
                 "value": reference_T if reference_T is not None else float("nan"), "unit": "-"},
                {"name": "period_in_wavelengths", "value": period / lam, "unit": "-"},
                {"name": "fourier_orders_used", "value": float(meta[-1]["used_orders"]), "unit": "-"},
                {"name": "grating_optical_thickness_in_wavelengths",
                 "value": n_ridge * thickness / lam, "unit": "-"},
            ],
            "order_ladder": meta,
            "solver": "grcwa rigorous coupled-wave analysis, one patterned layer in vacuum",
        },
    })


if __name__ == "__main__":
    guard_main(body)
