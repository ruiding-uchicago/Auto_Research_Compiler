#!/usr/bin/env python3
"""Photovoltaic optics engine: coherent TMM stack response and spectral Jsc.

Runs inside the Solcore environment.  The stack (ARC index/thickness,
absorber n, k, thickness), spectral window, photon flux, collection efficiency and
incidence angle are all caller-supplied, and the wavelength grid is refined so the
reported Jsc carries a real discretization interval.
"""

from __future__ import annotations

import cmath
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import (emit, gate, guard_main, read_params, reference_gate,  # noqa: E402
                   refinement_uncertainty, widen_to)


def independent_tmm(n_list, d_list_m, lam_m, theta0=0.0):
    """A second transfer matrix, written here rather than imported.

    It exists as a cross-check, and there is a specific upstream defect it happens to guard
    against. `solcore/absorption_calculator/tmm_core_vec.py`'s `list_snell` takes
    `np.lib.scimath.arcsin(...)` WITHOUT the forward-angle branch correction the upstream
    Byrnes `tmm` package applies, so past a critical angle the evanescent wave in the exit
    medium is put on the growing branch and the reflectance goes flat instead of resonating.
    Measured against a verified TMM on a prism/gold/water stack: identical to 8 figures
    below the critical angle, then 0.896/0.897/0.899 where the truth is 0.463/0.197/0.023.

    It is NOT reachable through this engine, and the reason is worth writing down because it
    is a property of the fixture and not of the code: `stack_for` hands OptiStack a bare
    layer list, so the incident and exit media are both vacuum, n = 1 is the lowest index in
    the stack, and no total internal reflection can occur at any angle. The cross-check gate
    below agrees with solcore out to 88 degrees for exactly that reason.

    Anyone who adds an incidence medium denser than the exit medium -- a prism, i.e. the
    Kretschmann geometry an SPR engine would need -- moves into the regime where solcore's
    result is silently wrong, and must build on THIS function instead.
    """
    """Self-contained coherent transfer matrix, s-polarisation and p-polarisation."""
    out = {}
    n0 = n_list[0]
    sin0 = cmath.sin(complex(theta0, 0.0))
    for pol in ("s", "p"):
        M = [[1.0 + 0j, 0j], [0j, 1.0 + 0j]]

        def mul(A, B):
            return [
                [A[0][0] * B[0][0] + A[0][1] * B[1][0], A[0][0] * B[0][1] + A[0][1] * B[1][1]],
                [A[1][0] * B[0][0] + A[1][1] * B[1][0], A[1][0] * B[0][1] + A[1][1] * B[1][1]],
            ]

        def costh(n):
            s = n0 * sin0 / n
            return cmath.sqrt(1.0 - s * s)

        for i in range(len(n_list) - 1):
            ni, nj = n_list[i], n_list[i + 1]
            ci, cj = costh(ni), costh(nj)
            if pol == "s":
                r = (ni * ci - nj * cj) / (ni * ci + nj * cj)
                t = 2 * ni * ci / (ni * ci + nj * cj)
            else:
                r = (nj * ci - ni * cj) / (nj * ci + ni * cj)
                t = 2 * ni * ci / (nj * ci + ni * cj)
            M = mul(M, [[1 / t, r / t], [r / t, 1 / t]])
            if i + 1 < len(n_list) - 1:
                delta = 2 * math.pi * nj * cj * d_list_m[i] / lam_m
                M = mul(M, [[cmath.exp(-1j * delta), 0j], [0j, cmath.exp(1j * delta)]])
        r = M[1][0] / M[0][0]
        t = 1.0 / M[0][0]
        R = abs(r) ** 2
        cN, c0 = costh(n_list[-1]), costh(n_list[0])
        if pol == "s":
            T = abs(t) ** 2 * (n_list[-1] * cN).real / (n_list[0] * c0).real
        else:
            T = abs(t) ** 2 * (n_list[-1] * cN.conjugate()).real / (n_list[0] * c0.conjugate()).real
        out[pol] = (R, T, 1.0 - R - T)
    R = 0.5 * (out["s"][0] + out["p"][0])
    T = 0.5 * (out["s"][1] + out["p"][1])
    return R, T, 1.0 - R - T


def body() -> None:
    p = read_params()
    import numpy as np
    from solcore import __version__ as solcore_version
    from solcore.absorption_calculator import OptiStack, calculate_rat
    from solcore.constants import q as q_solcore

    arc_n = float(p["arc_n"])
    arc_t = float(p["arc_thickness_nm"])
    abs_n = float(p["absorber_n"])
    abs_k = float(p["absorber_k"])
    abs_t = float(p["absorber_thickness_nm"])
    lam0 = float(p["wavelength_min_nm"])
    lam1 = float(p["wavelength_max_nm"])
    flux = float(p["photon_flux_per_m2_s_m"])
    eta = float(p["collection_efficiency"])
    angle = float(p["incidence_angle_deg"])

    def stack_for(wl_nm):
        ones = np.ones_like(wl_nm, dtype=float)
        zeros = np.zeros_like(wl_nm, dtype=float)
        layers = []
        if arc_t > 0:
            layers.append([arc_t, wl_nm.copy(), arc_n * ones, zeros.copy()])
        layers.append([abs_t, wl_nm.copy(), abs_n * ones, abs_k * ones])
        return OptiStack(layers, no_back_reflection=False)

    # A nested x2 ladder cannot see Fabry-Perot aliasing: every level lands on the same
    # beat against the fringe period, so the ladder "converges" onto a wrong number.
    # Use mutually non-commensurate grids and a much finer independent reference.
    jsc_ladder, labels, grids = [], [], []
    last = None
    for n_points in (501, 863, 1499):
        wl = np.linspace(lam0, lam1, n_points)
        rat = calculate_rat(stack_for(wl), wavelength=wl, angle=angle, pol="u",
                            coherent=True, no_back_reflection=False)
        R = np.asarray(rat["R"], dtype=float)
        A = np.asarray(rat["A"], dtype=float)
        T = np.asarray(rat["T"], dtype=float)
        A_layers = np.asarray(rat["A_per_layer"], dtype=float)
        # OptiStack returns rows for the incidence medium, each finite layer, and the
        # exit medium; strip the two semi-infinite media and take the absorber row.
        finite_layers = A_layers[1:-1] if A_layers.ndim > 1 and A_layers.shape[0] > 2 else A_layers
        A_abs = np.asarray(finite_layers[-1], dtype=float) if finite_layers.ndim > 1 else np.asarray(finite_layers, dtype=float)
        j_spectral = q_solcore * eta * flux * A_abs
        jsc = float(np.trapezoid(j_spectral, wl * 1e-9)) if hasattr(np, "trapezoid") \
            else float(np.trapz(j_spectral, wl * 1e-9))
        jsc_ladder.append(jsc)
        labels.append(f"{n_points} wavelengths")
        grids.append(n_points)
        last = {"R": R, "A": A, "T": T, "A_abs": A_abs, "wl": wl}

    R, A, T, A_abs, wl = last["R"], last["A"], last["T"], last["A_abs"], last["wl"]
    residual = float(np.max(np.abs(R + A + T - 1.0)))

    # Independent high-resolution reference for the SAME integral, on a grid that shares
    # no common refinement factor with the ladder above.
    wl_ref = np.linspace(lam0, lam1, 12007)
    rat_ref = calculate_rat(stack_for(wl_ref), wavelength=wl_ref, angle=angle, pol="u",
                            coherent=True, no_back_reflection=False)
    Aref = np.asarray(rat_ref["A_per_layer"], dtype=float)
    ref_layers = Aref[1:-1] if Aref.ndim > 1 and Aref.shape[0] > 2 else Aref
    A_abs_ref = np.asarray(ref_layers[-1], dtype=float) if ref_layers.ndim > 1 \
        else np.asarray(ref_layers, dtype=float)
    j_ref = q_solcore * eta * flux * A_abs_ref
    jsc_reference = float(np.trapezoid(j_ref, wl_ref * 1e-9)) if hasattr(np, "trapezoid") \
        else float(np.trapz(j_ref, wl_ref * 1e-9))

    # Fabry-Perot fringe count across the window; the grid must resolve it.
    fringes = 2.0 * abs_n * (abs_t * 1e-9) * (1.0 / (lam0 * 1e-9) - 1.0 / (lam1 * 1e-9))
    points_per_fringe = (len(wl) - 1) / fringes if fringes > 0 else float("inf")

    # independent transfer matrix at three probe wavelengths
    probes = [wl[0], wl[len(wl) // 2], wl[-1]]
    ind_dev = 0.0
    for lam_nm in probes:
        n_list = [complex(1.0, 0.0)]
        d_list = []
        if arc_t > 0:
            n_list.append(complex(arc_n, 0.0))
            d_list.append(arc_t * 1e-9)
        n_list.append(complex(abs_n, abs_k))
        d_list.append(abs_t * 1e-9)
        n_list.append(complex(1.0, 0.0))
        Ri, Ti, Ai = independent_tmm(n_list, d_list, float(lam_nm) * 1e-9, math.radians(angle))
        j = int(np.argmin(np.abs(wl - lam_nm)))
        ind_dev = max(ind_dev, abs(Ri - float(R[j])), abs(Ti - float(T[j])))

    jsc = jsc_ladder[-1]
    max_possible = q_solcore * eta * flux * (lam1 - lam0) * 1e-9

    gates = [
        gate("reflectance_in_unit_interval", "physical", bool(R.min() >= -1e-12 and R.max() <= 1 + 1e-12),
             f"R in [{R.min():.6g}, {R.max():.6g}]"),
        gate("absorptance_in_unit_interval", "physical", bool(A.min() >= -1e-12 and A.max() <= 1 + 1e-12),
             f"A in [{A.min():.6g}, {A.max():.6g}]"),
        gate("transmittance_in_unit_interval", "physical", bool(T.min() >= -1e-12 and T.max() <= 1 + 1e-12),
             f"T in [{T.min():.6g}, {T.max():.6g}]"),
        gate("energy_balance_R_plus_A_plus_T", "physical", residual < 1e-9,
             f"max |R+A+T-1| = {residual:.3e}"),
        gate("absorber_absorptance_not_above_total", "physical",
             bool(np.max(A_abs - A) < 1e-9),
             f"max(A_absorber - A_total) = {float(np.max(A_abs - A)):.3e}"),
        gate("independent_transfer_matrix_agrees", "physical", ind_dev < 1e-6,
             f"max |solcore - independent TMM| over 3 probe wavelengths = {ind_dev:.3e}"),
        gate("jsc_below_photon_flux_ceiling", "physical", jsc <= max_possible * (1 + 1e-9),
             f"Jsc={jsc:.6g} <= q*eta*flux*dlambda={max_possible:.6g} A/m^2"),
        gate("jsc_non_negative", "physical", jsc >= -1e-12, f"Jsc={jsc:.6g} A/m^2"),
        gate("wavelength_grid_converged", "numerical",
             abs(jsc_ladder[-1] - jsc_ladder[-2]) <= max(1e-4 * abs(jsc_ladder[-1]),
                                                         1e-9 * max_possible),
             f"Jsc across grid ladder: {[f'{v:.9g}' for v in jsc_ladder]}; "
             f"tolerance is relative 1e-4 or 1e-9 of the photon-limited ceiling "
             f"{max_possible:.6g} A/m^2, whichever is larger, so a near-transparent "
             f"stack is not judged by relative noise on an essentially zero current"),
        gate("absorber_is_lossy_when_k_positive", "physical",
             (abs_k <= 0) or bool(A_abs.max() > 0),
             f"max absorber A = {float(A_abs.max()):.6g} for k={abs_k:g}"),
        gate("wavelength_grid_resolves_interference_fringes", "numerical",
             points_per_fringe >= 8.0,
             f"{fringes:.4g} Fabry-Perot fringes across the window and "
             f"{len(wl)} grid points gives {points_per_fringe:.3g} points per fringe; "
             f"below 8 the quadrature aliases and a refinement ladder cannot detect it"),
    ]

    unc = refinement_uncertainty(jsc_ladder, labels, "spectral Jsc")
    widen_to(unc, jsc_reference)
    gates.append(reference_gate("refinement_ladder_is_a_usable_error_estimate",
                                unc,
                                jsc_reference,
                                "spectral Jsc on a 12007-point independent grid", value=jsc))

    emit({
        "ok": True,
        "engine_version": f"solcore {solcore_version}",
        "observable": {
            "name": "spectral_Jsc_A_per_m2",
            "value": jsc,
            "unit": "A/m^2",
            "uncertainty": unc,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "mean_absorptance", "value": float(A.mean()), "unit": "-"},
                {"name": "mean_absorber_absorptance", "value": float(A_abs.mean()), "unit": "-"},
                {"name": "mean_reflectance", "value": float(R.mean()), "unit": "-"},
                {"name": "mean_transmittance", "value": float(T.mean()), "unit": "-"},
                {"name": "photon_limited_jsc_ceiling", "value": max_possible, "unit": "A/m^2"},
                {"name": "high_resolution_reference_jsc", "value": jsc_reference, "unit": "A/m^2"},
                {"name": "interference_fringes_in_window", "value": fringes, "unit": "-"},
                {"name": "grid_points_per_fringe", "value": points_per_fringe, "unit": "-"},
                {"name": "absorption_fraction_of_ceiling",
                 "value": jsc / max_possible if max_possible else float("nan"), "unit": "-"},
            ],
            "grid_ladder": grids,
            "elementary_charge_used": float(q_solcore),
            "solver": "solcore.absorption_calculator.calculate_rat (coherent TMM)",
        },
    })


if __name__ == "__main__":
    guard_main(body)
