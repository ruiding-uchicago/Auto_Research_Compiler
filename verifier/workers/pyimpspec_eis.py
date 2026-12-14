#!/usr/bin/env python3
"""Electrochemistry engine: Randles impedance with passivity and Kramers-Kronig screening.

Runs inside the pyimpspec environment.  The circuit is built from the
caller's Rs, Rct, Cdl, CPE exponent and Warburg coefficient, so an arbitrary
candidate interface model can be submitted; the spectrum is then screened for
passivity and causality exactly as a measured spectrum would be.
"""

from __future__ import annotations

import cmath
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import emit, gate, guard_main, not_established, read_params  # noqa: E402


def spectrum(freqs, rs, rct, cdl, alpha, sigma):
    z = []
    for f in freqs:
        w = 2.0 * math.pi * f
        # CPE admittance: Y = Q (j w)^alpha ; Q chosen so alpha=1 reproduces Cdl
        y_cpe = cdl * (1j * w) ** alpha
        z_far = rct
        if sigma > 0:
            zw = sigma / math.sqrt(w) * (1 - 1j)   # semi-infinite Warburg
            z_far = rct + zw
        z_par = 1.0 / (y_cpe + 1.0 / z_far) if z_far != 0 else 1.0 / y_cpe
        z.append(rs + z_par)
    return z


def body() -> None:
    p = read_params()
    import numpy as np
    import pyimpspec

    rs = float(p["series_resistance_ohm"])
    rct = float(p["charge_transfer_resistance_ohm"])
    cdl = float(p["double_layer_capacitance_F"])
    alpha = float(p["cpe_exponent"])
    sigma = float(p["warburg_coefficient_ohm_s_half"])
    fmin = float(p["frequency_min_Hz"])
    fmax = float(p["frequency_max_Hz"])
    ppd = int(round(float(p["points_per_decade"])))
    permute = float(p.get("phase_permutation", 0.0)) >= 0.5

    decades = math.log10(fmax / fmin)
    n = max(int(round(decades * ppd)) + 1, 8)
    freqs = [10.0 ** (math.log10(fmin) + i * decades / (n - 1)) for i in range(n)]
    z = spectrum(freqs, rs, rct, cdl, alpha, sigma)
    if permute:
        # Keep every magnitude, scramble the phase order: a valid-looking data shape
        # that no causal system can produce. This is the deliberate negative control.
        mags = [abs(v) for v in z]
        phases = [cmath.phase(v) for v in z]
        phases = phases[::-1]
        z = [cmath.rect(m, ph) for m, ph in zip(mags, phases)]
    re = [v.real for v in z]
    im = [v.imag for v in z]

    data = pyimpspec.DataSet(
        frequencies=np.asarray(freqs, dtype=float),
        impedances=np.asarray(z, dtype=complex),
        label="candidate",
    )

    # The linear KK test cost grows sharply with point count, and a very dense sweep
    # carries no extra causality information, so screen a bounded subsample.
    KK_MAX_POINTS = 160
    if len(freqs) > KK_MAX_POINTS:
        stride = max(1, len(freqs) // KK_MAX_POINTS)
        sub_f = freqs[::stride]
        sub_z = z[::stride]
        kk_subsampled = f"subsampled {len(freqs)} -> {len(sub_f)} points for the KK screen; "
    else:
        sub_f, sub_z, kk_subsampled = freqs, z, ""
    kk_data = pyimpspec.DataSet(
        frequencies=np.asarray(sub_f, dtype=float),
        impedances=np.asarray(sub_z, dtype=complex),
        label="candidate_kk",
    )

    # --- Kramers-Kronig linear test -------------------------------------------
    # The number of RC elements must scale with the spectral width, otherwise a
    # perfectly causal but broad or CPE-depressed spectrum fails for want of basis
    # functions rather than for want of causality.
    kk_ok, kk_note, kk_pseudo_chisqr, kk_noise = True, "", float("nan"), float("nan")
    kk_residual_pct, kk_num_rc = float("nan"), None
    # Bound BEFORE the try. It used to be assigned only inside, so any failure of the
    # Kramers-Kronig machinery raised NameError downstream and collapsed the whole run to
    # `inconclusive` with an opaque note, instead of reporting the KK failure as its gate.
    kk_informative = False
    try:
        # Kramers-Kronig consistency means "there EXISTS a KK-compliant model that
        # reproduces the spectrum". A single RC count can be a bad choice for a causal
        # spectrum, so scan a ladder and keep the best fit; only if the BEST fit still
        # leaves large residuals is the spectrum genuinely non-causal.
        cap = max(6, min(len(sub_f) // 2, 60))
        candidates = sorted({n for n in (6, 9, 12, 16, 20, 25, 30, 40, 50, 60) if n <= cap})
        best = None
        for n_rc in candidates:
            try:
                res = pyimpspec.perform_kramers_kronig_test(
                    kk_data, num_RC=n_rc, num_F_ext_evaluations=0, num_procs=1)
            except Exception:  # noqa: BLE001
                continue
            try:
                parts = res.get_residuals_data()
                worst = max(max(abs(float(v)) for v in part) for part in parts[1:])
            except Exception:  # noqa: BLE001
                worst = float("inf")
            if best is None or worst < best[0]:
                best = (worst, res, n_rc)
        if best is None:
            raise RuntimeError("no Kramers-Kronig fit could be constructed")
        kk_residual_pct, result, kk_num_rc = best
        kk_pseudo_chisqr = float(getattr(result, "pseudo_chisqr", float("nan")))
        try:
            kk_noise = float(result.get_estimated_percent_noise())
        except Exception:  # noqa: BLE001
            kk_noise = float("nan")
        # A causal spectrum is reproduced by the best KK model to a few percent at
        # worst (limited by the RC budget); a non-causal one misses by hundreds of
        # percent, so 5 % separates the two by more than an order of magnitude.
        # Below roughly 5 points per decade the KK model cannot follow the arc, so a
        # large residual means "too few points", not "non-causal". Do not let a sparse
        # but perfectly causal spectrum be accused of violating causality.
        kk_informative = ppd >= 5 and len(sub_f) >= 30
        kk_ok = (not kk_informative) or (
            math.isfinite(kk_residual_pct) and kk_residual_pct < 5.0)
        kk_note = (f"{kk_subsampled}best Kramers-Kronig fit over num_RC in {candidates} is "
                   f"num_RC={kk_num_rc} with worst relative residual {kk_residual_pct:.4g} %"
                   f" (pseudo chi-squared {kk_pseudo_chisqr:.3e})")
    except Exception as exc:  # noqa: BLE001
        kk_ok, kk_note = False, f"KK test unavailable: {type(exc).__name__}: {exc}"

    # --- Z-HIT reconstruction --------------------------------------------------
    zhit_ok, zhit_note = True, ""
    try:
        pyimpspec.perform_zhit(kk_data)
        zhit_note = "Z-HIT reconstruction completed"
    except Exception as exc:  # noqa: BLE001
        zhit_ok, zhit_note = False, f"{type(exc).__name__}: {exc}"

    low_f_real = re[0]
    high_f_real = re[-1]
    dc_limit = rs + rct
    passive = min(re) >= -1e-12
    monotone_phase = all(v <= 1e-12 for v in im)   # passive RC/CPE networks are capacitive

    gates = [
        # The Kramers-Kronig screen is this engine's only causality check and its whole
        # reason for existing. Below five points per decade the linear KK model cannot
        # follow the spectrum, so the check does not run -- and a run in which it did not
        # run was still returning `supported`, including for the module's own documented
        # non-causal negative control. A sweep too sparse to carry a causality verdict is
        # outside what this engine answers.
        {"name": "sweep_is_dense_enough_for_a_causality_verdict", "kind": "envelope",
         "status": "passed" if kk_informative else "failed",
         "detail": (f"{ppd} points per decade over {len(sub_f)} usable points"
                    + ("" if kk_informative else
                       "; at least 5 points per decade and 30 points are needed before a "
                       "large Kramers-Kronig residual means a causality violation rather "
                       "than insufficient sampling. Without it this engine has no "
                       "causality check at all, so it declines rather than report "
                       "support it cannot justify"))},
        gate("all_impedances_finite", "numerical", all(math.isfinite(v.real) and math.isfinite(v.imag) for v in z),
             f"{len(z)} points"),
        gate("passivity_real_part_non_negative", "physical", passive,
             f"min Re(Z) = {min(re):.6g} ohm"),
        gate("capacitive_imaginary_part", "physical", monotone_phase,
             f"max Im(Z) = {max(im):.6g} ohm (a passive RC/CPE interface must not be inductive here)"),
        gate("high_frequency_limit_approaches_Rs", "physical",
             abs(high_f_real - rs) <= 0.05 * max(rct, 1e-12) + 1e-9,
             f"Re(Z) at {freqs[-1]:.4g} Hz = {high_f_real:.6g} ohm vs Rs = {rs:.6g} ohm"),
        gate("low_frequency_limit_below_dc_resistance", "physical",
             low_f_real <= dc_limit * (1 + 1e-6) + 1e-9 or sigma > 0,
             f"Re(Z) at {freqs[0]:.4g} Hz = {low_f_real:.6g} ohm, Rs+Rct = {dc_limit:.6g} ohm"),
        # When the sweep is too sparse the KK screen did not run. Reporting that as a
        # PASS turned the module's own documented non-causal negative control into
        # `supported` with exit code 0. `not_applicable` is what the contract has for it.
        ({"name": "kramers_kronig_consistent", "kind": "physical",
          "status": "passed" if kk_ok else "failed"} if kk_informative else
         {"name": "kramers_kronig_consistent", "kind": "physical",
          "status": "not_applicable"}) | {"detail":
             kk_note if kk_informative else
             (f"NOT EVALUATED: {ppd} points per decade over {len(sub_f)} points is too "
              f"sparse for the linear Kramers-Kronig model to follow the spectrum, so a "
              f"large residual would mean insufficient sampling rather than a causality "
              f"violation. Supply at least 5 points per decade for a causality verdict. "
              f"({kk_note})")},
        gate("zhit_reconstruction_succeeded", "numerical", zhit_ok, zhit_note),
        gate("frequency_grid_strictly_increasing", "numerical",
             all(freqs[i] < freqs[i + 1] for i in range(len(freqs) - 1)),
             f"{len(freqs)} points from {freqs[0]:.4g} to {freqs[-1]:.4g} Hz"),
    ]

    # Window adequacy: objective and computable, but a measurement-design issue rather
    # than a physics violation, so it is reported as a warning and never fails the run.
    f_char = 1.0 / (2 * math.pi * rct * cdl) if rct * cdl > 0 else float("nan")
    covered = math.isfinite(f_char) and (fmin <= f_char <= fmax)
    # A gate constructed with the literal True cannot fail, and WARNING in its detail is
    # invisible to gate_summary and to escalation_required -- the exact defect the
    # `warning` status exists to eliminate. `covered` was already computed above.
    gates.append({
        "name": "frequency_window_covers_characteristic_frequency", "kind": "numerical",
        "status": "passed" if covered else "warning",
        "detail":
        (f"characteristic frequency {f_char:.4g} Hz lies inside the swept window "
         f"[{fmin:.4g}, {fmax:.4g}] Hz")
        if covered else
        (f"the characteristic frequency {f_char:.4g} Hz lies OUTSIDE the swept window "
         f"[{fmin:.4g}, {fmax:.4g}] Hz, so the arc never closes and the low-frequency "
         f"Re(Z) is a truncation artefact, not the DC resistance; passivity and "
         f"Kramers-Kronig screening cannot detect this")})

    # The reported observable is Re(Z) evaluated in closed form at the requested
    # f_min, so it carries no discretization error at all: a sweep-density ladder is
    # constant by construction and reporting it as an interval would be a fabrication.
    # What IS uncertain is how well any causal model reproduces that point, which the
    # Kramers-Kronig residual already measures and which is reported as a gate.
    unc = not_established(
        "the low-frequency real impedance is evaluated analytically at the requested "
        "f_min, so sweep density cannot change it and no discretization interval exists; "
        "the Kramers-Kronig worst relative residual is reported separately as the "
        "model-reconstruction error"
    )

    emit({
        "ok": True,
        "engine_version": f"pyimpspec {getattr(pyimpspec, '__version__', 'unknown')}",
        "observable": {
            "name": "low_frequency_real_impedance_ohm",
            "value": low_f_real,
            "unit": "ohm",
            "uncertainty": unc,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "dc_resistance_Rs_plus_Rct", "value": dc_limit, "unit": "ohm"},
                {"name": "high_frequency_real_impedance", "value": high_f_real, "unit": "ohm"},
                {"name": "max_negative_imaginary", "value": -min(im), "unit": "ohm"},
                {"name": "characteristic_frequency", "value": 1.0 / (2 * math.pi * rct * cdl)
                    if rct * cdl > 0 else float("nan"), "unit": "Hz"},
                {"name": "kk_pseudo_chisqr", "value": kk_pseudo_chisqr, "unit": "-"},
                {"name": "spectrum_points", "value": float(len(z)), "unit": "-"},
                {"name": "kk_estimated_percent_noise", "value": kk_noise, "unit": "%"},
                {"name": "kk_worst_relative_residual", "value": kk_residual_pct, "unit": "%"},
                {"name": "causality_control_applied", "value": 1.0 if permute else 0.0, "unit": "-"},
                {"name": "kk_screen_informative", "value": 1.0 if kk_informative else 0.0, "unit": "-"},
            ],
            "solver": "analytic Randles/CPE spectrum screened by pyimpspec KK and Z-HIT",
        },
    })


if __name__ == "__main__":
    guard_main(body)
