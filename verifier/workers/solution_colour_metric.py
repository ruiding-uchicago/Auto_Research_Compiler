#!/usr/bin/env python3
"""The best colour a solution's absorbance spectrum can reach, and what the pinned
optical-density axis costs.

WHY THIS ENGINE EXISTS
----------------------
A closed-loop colour campaign measures UV-Vis absorbance of a polymer solution in a 96-well
plate, turns it into CIE L*a*b*, and scores it as a CIEDE2000 distance to a target colour.
That whole chain -- Beer-Lambert, the CIE tables, CIEDE2000 -- is closed-form arithmetic
with an exact published reference, and there was none of it anywhere in this lane: a grep
for `cie1931|cielab|ciede2000|colorimet` over `src/`, `workers/` and `tools/` matched zero
files, and `colour`, `colour-science` and `colormath` are absent from every interpreter the
lane borrows. The optics engines are per-wavelength and non-dispersive and cannot answer a
broadband colour question at all.

THE ONE FREE AXIS, WHICH IS WHAT THIS ENGINE IS ACTUALLY FOR
-------------------------------------------------------------
The scalar published here is not the dE the loop reports. It is the dE MINIMISED over the
optical-density scale -- concentration times path length -- which is the one axis the
measurement erases and nobody has priced.

Measured, on the 36 released spectra of the campaign this engine was built against: their
own conversion min-max scales every well's absorbance to [0, 1] before computing Lab, and
every released row confirms it, absorbance min exactly 0 and max exactly 1. So their dE is
already invariant to concentration and path length -- which is the invariance this engine is
designed around -- but the axis is not free, it is PINNED at baseline 0 and peak optical
density exactly 1.0. That is one arbitrary point on it, and not a point their own instrument
gate singles out: their re-dilution check admits peak absorbance anywhere in [0.3, 2.5].

Putting the axis back, inside their own window, on the 13 rows whose released spectrum is
the spectrum their released Lab came from:

    cost of the pin, dE00   min 0.0096   median 2.1467   max 5.2586

The minimum sits on the window edge on only 2 of those 13, so it is an interior optimum on
most candidates rather than a boundary artifact. A median of 2.15 dE00 is comparable to the
entire width of the 3-6 band that campaign calls commercially acceptable, and larger than
the precision anybody has been quoting. Two consequences the engine states rather than
absorbs: their reported dE is not the colour of the solution in the well, it is the colour a
solution of that spectral SHAPE would have at peak OD exactly 1.0 with a zero baseline; and
a real well has a nonzero baseline and a peak OD their own gate places between 0.3 and 2.5.

WHAT THIS PUBLISHES IS AN ORDERING
-----------------------------------
`min_achievable_delta_e` is comparable between candidate spectra and is not a calibrated
absolute colour difference for any one of them. It is invariant to the absolute
concentration and the path length by construction, because the minimisation is over exactly
that product. It is NOT invariant to the observer convention, and that non-invariance is
half of where the published interval comes from.

WHERE THE INTERVAL COMES FROM, AND WHY IT HAS TWO TERMS
--------------------------------------------------------
Both terms are measured on the candidate in the same run, and both are published as their
own named secondaries so a study can rebuild the bar without another engine call:

  1. THE OBSERVER CONVENTION. The pipeline this checks uses CIE 1931 2 deg in its in-loop
     code and CIE 2015 2 deg in its methods and its database. That is a disagreement inside
     their own release, not one this engine invented. Measured over their 36 spectra it runs
     0.4345 to 2.5333 dE00, median 1.1647 at the pinned operating point -- larger, at the
     top, than the 2.3 the same group calls barely discernible, and 84 % of the way to the
     3.0 where their acceptance band starts. After the minimisation on the same 36 it is
     0.1247 to 1.7536, median 0.6521: the search absorbs part of the convention shift by
     moving the optical-density scale, which is itself worth knowing and is the number the
     gate reads. A dE published without either is published narrower than the spread already
     sitting in their code.
  2. THE REFERENCE-WHITE CONVENTION. `colour.XYZ_to_Lab` defaults to the CIE published
     chromaticity rather than a white integrated through the same tables the sample went
     through, and which one a pipeline used is stated nowhere. Measured on the 13 released
     spectra whose Lab pairing holds, it is the difference between reproducing their Lab to
     a median 4.6e-09 dE00 and reproducing it to 2.5e-03: six orders of magnitude in the
     fidelity of the reproduction, and the reason the reproduction is a proof rather than a
     plausible agreement. The colour difference it moves is itself small -- under 0.01 dE00
     on the published minimum across all 36 -- so it is the smallest of the interval's
     terms and the largest of its provenance ones. It is a named parameter here and not a
     default buried in a table, because a default is how it went unstated in the first
     place.

The ladder underneath both is the resolution of the optical-density search itself, which is
the only genuinely numerical term and is the smallest of the three. The published interval
is that ladder widened onto the two convention alternatives and onto the dE at the caller's
declared operating point, so its upper end is the cost of the pin; `ladder_low`/`ladder_high`
keep the pre-widening numbers.

WHAT WOULD MAKE THIS WRONG, AND IS THEREFORE GATED
---------------------------------------------------
  - a wrong CIEDE2000 or a wrong CIE table, which would look like a perfectly ordinary run:
    caught by the 34-pair Sharma/Wu/Dalal verification set at machine precision, and the
    mutation evidence that the check bites is in the gate's own detail;
  - MIN-MAX NORMALISED absorbance arriving unannounced, on which the peak-absorbance
    envelope gate passes vacuously because the peak is 1.0 by construction. That is the
    common case, not a corner: every one of the 36 released spectra is normalised. It gets
    its own envelope gate and an out_of_scope refusal unless the caller declares what the
    peak optical density actually was;
  - a target colour no absorption spectrum reaches at any dilution, refused against the
    exact object-colour solid rather than against a Gaussian family -- see the gate;
  - a spectrum that does not cover the wavelengths the eye is sensitive to, so the colour is
    being computed from an extrapolation rather than a measurement;
  - a transmittance convention whose blank puts T above one, which is a sample emitting more
    light than was shone at it.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np                                                        # noqa: E402

from _wire import (emit, gate, guard_main, not_established, read_params,   # noqa: E402
                   refinement_uncertainty, widen_to)
import _colorimetry as col                                                 # noqa: E402

ENGINE_VERSION = ("from-scratch CIE colorimetry (CIE 1931 2 deg / CIE 2015 2 deg, D65) "
                  "with CIEDE2000 in the Sharma/Wu/Dalal 2005 formulation; no colour "
                  "library is imported anywhere in this engine")

# The optical-density search ladder is built DOWN from the caller's
# `optical_density_grid_points` by successive factors of four, not up from two fixed coarse
# rungs. With fixed rungs the last step of the ladder never shrinks as the caller refines --
# it stays the gap to a 129-point grid whatever the finest grid is -- so the convergence
# gate below would answer a question about a resolution nobody used and would be stuck on a
# warning that no refinement could clear.
OD_LADDER_COARSENING = 4
OD_LADDER_LEVELS = 3

# The single-Gaussian band sweep behind the `nearest_single_gaussian_band_*` secondaries.
# Bands are A(l) = h exp(-4 ln2 ((l - l0)/fwhm)^2), which is the shape a single vibronic
# envelope has, and the sweep is over all three of its parameters.
BAND_CENTRES_NM = np.arange(380.0, 781.0, 10.0)
BAND_FWHM_NM = np.arange(40.0, 201.0, 20.0)
BAND_PEAK_ABSORBANCE = np.geomspace(0.05, 3.0, 24)

# Band-edge resolution of the optimal-colour sweep that traces the object-colour solid's
# boundary. 5 nm; the boundary is smooth on that scale and the distance it reports is an
# upper bound on the true one, which is the safe direction for a refusal.
OPTIMAL_COLOUR_EDGE_STEP_NM = 5.0


def _lab_to_xyz(lab, whitepoint_xyz):
    """Inverse of the CIE L*a*b* transform, on the whitepoint the caller declared."""
    L, a, b = (float(v) for v in lab)
    fy = (L + 16.0) / 116.0
    fx = fy + a / 500.0
    fz = fy - b / 200.0

    def inv(f):
        return f ** 3 if f ** 3 > col.LAB_EPS else (116.0 * f - 16.0) / col.LAB_KAPPA

    return np.array([inv(fx), inv(fy), inv(fz)]) * np.asarray(whitepoint_xyz, dtype=float)


def _refuse(gates, note, diagnostics=None):
    """A refusal is an ordinary successful answer carrying a named gate, not an error."""
    payload = {"solver_invoked": False, "refusal": note}
    payload.update(diagnostics or {})
    emit({
        "ok": True,
        "engine_version": ENGINE_VERSION,
        "observable": {"name": "min_achievable_delta_e", "value": None, "unit": "-",
                       "uncertainty": not_established(
                           "the minimisation was not run, so there is nothing to bound")},
        "gates": gates,
        "diagnostics": payload,
    })


def body() -> None:                                    # noqa: C901 - one linear recipe
    p = read_params()

    target = (float(p["target_L"]), float(p["target_a"]), float(p["target_b"]))
    observer = col.OBSERVER_CODES[int(round(p["observer_code"]))]
    other_observer = col.OBSERVER_CODES[1 - int(round(p["observer_code"]))]
    wp_convention = col.WHITEPOINT_CODES[int(round(p["whitepoint_convention_code"]))]
    other_wp = col.WHITEPOINT_CODES[1 - int(round(p["whitepoint_convention_code"]))]
    out_of_band = col.OUT_OF_BAND_CODES[int(round(p["out_of_band_rule_code"]))]
    blank = float(p["blank_absorbance"])
    win_lo = float(p["instrument_window_low_absorbance"])
    win_hi = float(p["instrument_window_high_absorbance"])
    declared_peak = float(p["declared_peak_absorbance"])
    baseline = float(p["declared_baseline_absorbance"])
    n_od = int(round(p["optical_density_grid_points"]))

    # ------------------------------------------------------------------ the spectrum
    #
    # An `absorption_spectrum` artifact wins over the shelf code when one is supplied.
    # `src/artifacts.py` validates `kind` as any non-empty string and only schema-checks
    # geometry and crystal, so this kind needs no schema change -- but that also means
    # nothing upstream has checked the CONTENT, and the checks below are the only ones.
    artifacts = p.pop("__artifacts__", []) or []
    supplied = None
    for item in artifacts:
        if item.get("kind") == "absorption_spectrum":
            supplied = item.get("content") or {}
            break

    envelope = []
    if supplied is not None:
        try:
            wavelength = np.asarray([float(v) for v in supplied["wavelength_nm"]], float)
            absorbance = np.asarray([float(v) for v in supplied["absorbance"]], float)
        except Exception as exc:                                          # noqa: BLE001
            envelope.append(gate(
                "the_supplied_spectrum_is_readable", "envelope", False,
                f"the absorption_spectrum artifact does not carry two equal-length numeric "
                f"lists `wavelength_nm` and `absorbance`: {type(exc).__name__}: {exc}"))
            _refuse(envelope, "the supplied absorption_spectrum artifact is unreadable")
            return
        normalisation = str(supplied.get("absorbance_normalisation", "undeclared"))
        source_name = str(supplied.get("name", "supplied spectrum"))
        reference_lab = supplied.get("reference_lab")
        reference_pairing = str(supplied.get("reference_lab_pairing", "undeclared"))
        envelope.append(gate(
            "the_supplied_spectrum_is_readable", "envelope",
            len(wavelength) == len(absorbance) and len(wavelength) >= 2
            and bool(np.all(np.diff(wavelength) > 0)),
            f"{len(wavelength)} points on a strictly increasing grid from "
            f"{wavelength[0]:g} to {wavelength[-1]:g} nm"))
        if not (len(wavelength) == len(absorbance) and len(wavelength) >= 2
                and bool(np.all(np.diff(wavelength) > 0))):
            _refuse(envelope, "the supplied spectrum is not a monotone sampled trace")
            return
    else:
        code = int(round(p["spectrum_code"]))
        if code not in col.SPECTRA:
            envelope.append(gate(
                "the_spectrum_is_on_the_shelf", "envelope", False,
                f"spectrum_code {code} is not on the shelf, which carries "
                f"{len(col.SPECTRA)} spectra "
                f"({col.spectrum_codes()[:1]}..{col.spectrum_codes()[-1:]}). Supply an "
                f"absorption_spectrum artifact instead, or widen "
                f"`_colorimetry_spectra_bulk.tsv`"))
            _refuse(envelope, f"no shelf spectrum with code {code}")
            return
        entry = col.spectrum(code)
        wavelength = entry["wavelength_nm"]
        absorbance = entry["absorbance"]
        normalisation = entry["absorbance_normalisation"]
        source_name = entry["name"]
        reference_lab = [entry["reference_L"], entry["reference_a"], entry["reference_b"]]
        reference_pairing = entry["reference_lab_pairing"]
        envelope.append(gate(
            "the_spectrum_is_on_the_shelf", "envelope", True,
            f"shelf spectrum {code} ({source_name}), {len(wavelength)} points from "
            f"{wavelength[0]:g} to {wavelength[-1]:g} nm, absorbance declared "
            f"{normalisation!r}"))

    peak_in = float(np.max(absorbance))
    grid, weights = col.weights(observer, "d65")
    whitepoint = col.whitepoint(observer, "d65", 1.0, wp_convention)

    # ------------------------------------------------------------------ envelope gates
    #
    # (1) The instrument window has to be a window. Nothing in `src/lane.py`'s
    # cross-parameter table covers this engine, so the ordering is checked here.
    ordered = win_hi > win_lo >= 0.0
    envelope.append(gate(
        "the_instrument_window_is_ordered", "envelope", ordered,
        f"peak-absorbance window [{win_lo:g}, {win_hi:g}]. The optical-density axis is "
        f"searched inside it, so an empty or inverted window is not a domain this engine "
        f"can minimise over"))
    if not ordered:
        _refuse(envelope, "the declared instrument window is empty or inverted")
        return

    # (2) Does the measurement cover the wavelengths the eye is actually sensitive to?
    # A nm window is the wrong test: 351-799 nm misses 350 and 800, where D65 x ybar is
    # numerically zero, and refusing that would refuse every real trace. The physical
    # question is what fraction of the photopic weight is being extrapolated rather than
    # measured, and that is what is gated.
    photopic = weights[:, 1]
    inside = (grid >= wavelength[0]) & (grid <= wavelength[-1])
    uncovered = float(np.sum(photopic[~inside]) / np.sum(photopic))
    coverage_tolerance = float(p["window_coverage_tolerance"])
    covers = uncovered <= coverage_tolerance
    envelope.append(gate(
        "the_spectrum_covers_the_declared_window", "envelope", covers,
        f"the measured support {wavelength[0]:g}-{wavelength[-1]:g} nm leaves "
        f"{100 * uncovered:.4g} % of the D65-weighted photopic response outside it, "
        f"against a declared tolerance of {100 * coverage_tolerance:g} %. Outside the "
        f"support the trace is continued by the {out_of_band!r} rule, so that fraction of "
        f"the colour is an extrapolation and not a measurement"))
    if not covers:
        _refuse(envelope, "the spectrum does not cover the photopic response")
        return

    # (3) The gate the probe forced into existence. `the_peak_absorbance_is_inside_the_
    # instrument_window` below passes VACUOUSLY on min-max scaled input, because the peak
    # is 1.0 by construction -- true of all 36 released spectra, so this is the common
    # case. Normalised input has lost the scale AND had its baseline forced to zero, and
    # no rescaling undoes the second; the caller has to say what both were.
    looks_normalised = (normalisation == "min_max_scaled_to_unit_peak"
                        or (abs(float(np.min(absorbance))) < 1e-9
                            and abs(peak_in - 1.0) < 1e-9))
    axis_declared = declared_peak > 0.0
    scale_is_usable = (not looks_normalised) or axis_declared
    envelope.append(gate(
        "the_absorbance_scale_is_absolute_not_normalised", "envelope", scale_is_usable,
        (f"the trace is declared {normalisation!r} and runs "
         f"[{float(np.min(absorbance)):g}, {peak_in:g}]. "
         + ("It is min-max scaled, so its optical-density axis and its baseline were "
            "destroyed before it was written. "
            + (f"The caller declared peak absorbance {declared_peak:g} and baseline "
               f"{baseline:g}, so the axis is restored BY DECLARATION and every absolute "
               f"number below belongs to that declaration rather than to the measurement; "
               f"the ordering does not, because it is a function of the shape alone."
               if axis_declared else
               "No `declared_peak_absorbance` was supplied, so there is no optical-density "
               "axis to minimise over -- the peak absorbance would be 1.0 by construction "
               "and the peak-window gate below would pass on every candidate without "
               "testing anything. Supply the peak optical density the well actually had, "
               "or an absolute trace.")
            ) if looks_normalised else
           "It is an absolute absorbance, so the optical-density axis is the one the "
           "instrument occupied.")))
    if not scale_is_usable:
        _refuse(envelope, "the absorbance is min-max normalised and no peak optical "
                          "density was declared", {"absorbance_normalisation": normalisation})
        return

    # The optical-density scale variable. A(s) = baseline + s * gain * A_in, with the
    # as-operated point at s = 1 by construction, so `gain` is 1 for an absolute trace and
    # is what the caller's declaration buys for a normalised one.
    gain = ((declared_peak - baseline) / peak_in) if looks_normalised else 1.0
    if not (math.isfinite(gain) and gain > 0.0):
        envelope.append(gate(
            "the_declared_optical_density_axis_is_positive", "envelope", False,
            f"declared peak absorbance {declared_peak:g} is not above the declared "
            f"baseline {baseline:g}, so the restored trace would be flat or inverted"))
        _refuse(envelope, "the declared optical-density axis is degenerate")
        return

    def peak_at(s):
        return baseline + s * gain * peak_in

    # (4) The as-operated point has to be a point the instrument can occupy. Their own
    # re-dilution gate moves a well whose peak absorbance leaves [0.3, 2.5], so an
    # operating point outside it is not an operating point -- it is a well that would have
    # been diluted before anybody read it.
    operating_peak = peak_at(1.0)
    in_window = win_lo <= operating_peak <= win_hi
    envelope.append(gate(
        "the_peak_absorbance_is_inside_the_instrument_window", "envelope", in_window,
        f"the as-operated peak absorbance is {operating_peak:g}, against the declared "
        f"re-dilution window [{win_lo:g}, {win_hi:g}]"
        + ("" if in_window else
           ". Outside that window the instrument re-dilutes, so this is not an operating "
           "point the measurement can sit at and the dE at it is not a dE anybody would "
           "have recorded")
        + (". Note that on min-max scaled input this gate is vacuous on its own -- the "
           "peak is 1.0 by construction -- which is why it sits behind "
           "`the_absorbance_scale_is_absolute_not_normalised`"
           if looks_normalised else "")))
    if not in_window:
        _refuse(envelope, "the as-operated peak absorbance is outside the instrument window",
                {"as_operated_peak_absorbance": operating_peak})
        return

    # (5) The transmittance convention, declared and then checked against the data. With
    # blank = 2.0 their `10**(2-A)/100` is plain Beer-Lambert T = 10^-A; any other blank is
    # not, and the consequence is measurable: T above one is a sample that emits.
    s_lo = (win_lo - baseline) / (gain * peak_in)
    s_hi = (win_hi - baseline) / (gain * peak_in)
    s_lo = max(s_lo, 0.0)
    a_min_over_window = baseline + min(s_lo, s_hi) * gain * float(np.min(absorbance))
    t_max = float(10.0 ** (blank - a_min_over_window) / 100.0)
    convention_ok = t_max <= 1.0 + 1e-9
    envelope.append(gate(
        "the_transmittance_convention_is_declared", "envelope", convention_ok,
        f"T = 10^({blank:g} - A) / 100, which is Beer-Lambert T = 10^-A exactly when the "
        f"blank is 2. The lowest absorbance reached anywhere inside the optical-density "
        f"search is {a_min_over_window:g}, giving a maximum transmittance of {t_max:.6g}"
        + ("" if convention_ok else
           ". A transmittance above one is a sample emitting more light than was shone at "
           "it, so this blank and this trace do not describe the same measurement")))
    if not convention_ok:
        _refuse(envelope, "the declared blank puts the transmittance above one")
        return

    # ------------------------------------------------------- the optical-density search
    #
    # A_in is resampled to the integration grid ONCE. Everything downstream is linear in
    # it, so a scale sweep is a broadcast rather than a resample per point.
    a_grid = col.resample_absorbance(wavelength, absorbance, grid, out_of_band)

    basis_cache = {}

    def basis(obs, wp_name):
        """Grid, weights, whitepoint and the resampled trace for one convention pair.

        Cached because `_colorimetry` reads its tables off disk on every call and this
        engine asks for four different convention pairs on the same spectrum.
        """
        if (obs, wp_name) not in basis_cache:
            g, w = col.weights(obs, "d65")
            a_g = (a_grid if obs == observer
                   else col.resample_absorbance(wavelength, absorbance, g, out_of_band))
            basis_cache[(obs, wp_name)] = (
                g, w, col.whitepoint(obs, "d65", 1.0, wp_name), a_g)
        return basis_cache[(obs, wp_name)]

    def sweep(s_values, obs, wp_name):
        g, w, wp, a_g = basis(obs, wp_name)
        A = baseline + np.asarray(s_values, float)[:, None] * gain * a_g[None, :]
        labs = col.labs_from_transmittance(col.absorbance_to_transmittance(A, blank), w, wp)
        return np.array([col.ciede2000(lab, target) for lab in labs]), labs

    ladder, ladder_labels = [], []
    finest = None
    # NESTED rungs: (n-1)//4^k + 1 keeps every coarse grid a subset of the fine one when
    # n-1 is a multiple of 16, so the minimum can only fall as the ladder refines and the
    # interval it produces is one-sided rather than a sampling accident.
    rungs = sorted({max(9, (n_od - 1) // OD_LADDER_COARSENING ** k + 1)
                    for k in range(OD_LADDER_LEVELS)})
    for n in rungs:
        # The as-operated scale is forced into every rung. It is a point inside the window
        # and therefore a legitimate candidate for the minimum, and without it the grid can
        # miss it by a fraction of a step and report an axis cost that is very slightly
        # NEGATIVE -- an artifact that reads as the pin being better than the best.
        s_values = np.union1d(np.linspace(min(s_lo, s_hi), max(s_lo, s_hi), int(n)), [1.0])
        d, labs = sweep(s_values, observer, wp_convention)
        ladder.append(float(np.min(d)))
        ladder_labels.append(f"{int(n)} optical-density samples")
        finest = (s_values, d, labs)

    s_values, d_values, labs_values = finest
    best = int(np.argmin(d_values))
    min_delta_e = float(d_values[best])
    s_best = float(s_values[best])
    peak_best = peak_at(s_best)
    lab_best = labs_values[best]

    # The as-operated point, which is the number their own loop reports, and the cost of
    # pinning the axis there.
    d_op, labs_op = sweep([1.0], observer, wp_convention)
    delta_e_operating = float(d_op[0])
    lab_operating = labs_op[0]
    od_axis_cost = delta_e_operating - min_delta_e

    # The two convention alternatives, each a full re-minimisation rather than a
    # re-evaluation at the same scale, because the minimising scale moves with the basis.
    d_obs, _ = sweep(s_values, other_observer, wp_convention)
    min_other_observer = float(np.min(d_obs))
    d_wp, _ = sweep(s_values, observer, other_wp)
    min_other_whitepoint = float(np.min(d_wp))
    cmf_spread = abs(min_other_observer - min_delta_e)
    whitepoint_spread = abs(min_other_whitepoint - min_delta_e)

    unc = refinement_uncertainty(ladder, ladder_labels,
                                 "the minimum CIEDE2000 over the optical-density axis",
                                 value=min_delta_e)
    widen_to(unc, min_other_observer, min_other_whitepoint, delta_e_operating)
    unc["basis"] = (
        f"The ladder is the optical-density search itself, recomputed on "
        f"{len(ladder)} grid resolutions ({', '.join(ladder_labels)}); a minimum over a "
        f"finer grid can only fall, so that part of the interval is one-sided and is the "
        f"smallest of the three terms in it. It is then widened onto three measured "
        f"alternatives, none of them assumed: the same minimisation under the "
        f"{other_observer} observer ({min_other_observer:.4f}), under the {other_wp!r} "
        f"reference-white convention ({min_other_whitepoint:.4f}), and the dE at the "
        f"caller's declared operating point ({delta_e_operating:.4f}). The upper end is "
        f"therefore the cost of pinning the optical-density axis, and the interval is "
        f"asymmetric on purpose and is not a confidence interval. Both convention terms "
        f"and the axis term are published separately as their own secondary observables, "
        f"so a study can rebuild any bar it wants without another engine call. "
        f"ladder_low/ladder_high keep the pre-widening numbers.")

    # ------------------------------------------------------- is the target reachable at all
    #
    # The plan proposed testing this against a single Gaussian band family. Measured, that
    # family is NOT the reachability envelope and using it would have refused work that
    # succeeded: their green target (65, -10, 30) is 21.3 dE00 from every single Gaussian
    # band at every dilution, and their green campaign reached 3.33 dE00 against it with a
    # real copolymer spectrum. Green needs two absorption bands; one Gaussian cannot make
    # it. So the refusal is tested against the exact thing instead.
    #
    # Any absorbance A >= 0 gives a transmittance in (0, 1], so the set of tristimulus
    # values an absorption spectrum can reach is exactly {T @ w : T in [0,1]^n} -- the
    # object-colour solid, the classical MacAdam limits. Membership is a linear
    # feasibility problem in 3 equalities and n box-bounded unknowns, and it is exact in
    # both directions. Where a target is outside, the nearest reachable colour lies on the
    # boundary, and the boundary is exactly the optimal (Schrodinger two-transition)
    # colours, so that family gives the distance and the band edges it would take.
    target_xyz = _lab_to_xyz(target, whitepoint)
    reachable, reach_note = _target_is_reachable(weights, target_xyz)
    if reachable:
        nearest_delta_e = 0.0
        nearest_edges = (None, None, "")
    else:
        nearest_delta_e, nearest_edges = _nearest_optimal_colour(grid, weights, whitepoint,
                                                                 target)
    reach_tolerance = float(p["reachability_tolerance_delta_e"])
    target_ok = nearest_delta_e <= reach_tolerance

    # The single-band number, published as a diagnostic rather than as a gate, for the
    # reason above. It is the honest measure of how hard a target is for a one-band dye.
    single_band_delta_e, single_band = _nearest_single_gaussian_band(grid, weights,
                                                                    whitepoint, target, blank)

    # ------------------------------------------------------------------ the exact check
    worst_sharma = max(abs(col.ciede2000(a, b) - ref) for a, b, ref in col.sharma_pairs())
    sharma_tolerance = float(p["sharma_tolerance_delta_e"])
    sharma_span = [ref for _, _, ref in col.sharma_pairs()]

    # ------------------------------------------------------------------ the source's own Lab
    #
    # Confronted at the as-operated point, which is the point the source's own Lab was
    # computed at; the minimum sits somewhere else on the axis by construction.
    if reference_lab is not None and all(v is not None for v in reference_lab):
        reference_delta_e = float(col.ciede2000(lab_operating,
                                                [float(v) for v in reference_lab]))
    else:
        reference_delta_e = None

    gates = list(envelope)
    gates.append(gate(
        "the_colorimetry_reproduces_the_sharma_reference_pairs", "numerical",
        worst_sharma <= sharma_tolerance,
        f"worst absolute error {worst_sharma:.4g} dE00 over the 34 verification pairs of "
        f"Sharma, Wu & Dalal, Color Res. Appl. 30(1) 21-30 (2005), against the "
        f"full-precision values in their own accompanying spreadsheet rather than the "
        f"paper's four-decimal print, at a declared tolerance of {sharma_tolerance:g}. "
        f"This is exact arithmetic, not a model comparison: every value sits at the double "
        f"rounding floor and 23 of the 34 are bit-exact. Read the deviation, which is "
        f"published as its own secondary, rather than the pass"))
    gates.append({
        "name": "the_sharma_check_can_discriminate_a_wrong_formula", "kind": "numerical",
        "status": ("passed" if sharma_tolerance <= 1e-3 * min(abs(v) for v in sharma_span)
                   else "warning"),
        "detail": (
            f"the agreement window is {sharma_tolerance:g} dE00 against reference values "
            f"spanning {min(sharma_span):.4g} to {max(sharma_span):.4g}, i.e. "
            f"{100 * sharma_tolerance / min(abs(v) for v in sharma_span):.3g} % of the "
            f"smallest quantity being measured. A window covering more than half the "
            f"quantity cannot distinguish a working formula from a badly wrong one, and "
            f"this one is measured rather than argued: mutating the 0.24 cos(2 hbar') "
            f"coefficient of the T term to 0.23 moves the worst error to 4.2e-02, and "
            f"flipping the sign of the R_T rotation term moves it to 1.1e+01, both of them "
            f"seven or more orders of magnitude outside this window. Two branch conditions "
            f"are NOT discriminated by the set and the gate does not claim them: with "
            f"C1'C2' = 0 the hue term drops out identically, so deleting either C1'C2' "
            f"branch leaves the check passing at 3.6e-15")})
    gates.append({
        "name": "the_two_cmf_conventions_agree_within_tolerance", "kind": "numerical",
        "status": ("failed" if cmf_spread > max(min_delta_e, 1e-12)
                   else "passed" if cmf_spread <= float(p["cmf_agreement_tolerance_delta_e"])
                   else "warning"),
        "detail": (
            f"the same spectrum, minimised over the same optical-density window, gives "
            f"{min_delta_e:.4f} dE00 under {observer} and {min_other_observer:.4f} under "
            f"{other_observer}: a spread of {cmf_spread:.4f} against a declared tolerance "
            f"of {float(p['cmf_agreement_tolerance_delta_e']):g}. This is not an "
            f"uncertainty this engine invented -- the pipeline being checked uses CIE 1931 "
            f"2 deg in its loop code and CIE 2015 2 deg in its methods and database. Over "
            f"their 36 released spectra it runs 0.4345 to 2.5333, median 1.1647, at the "
            f"pinned operating point, and 0.1247 to 1.7536, median 0.6521, after the "
            f"minimisation -- the search absorbs part of the convention shift by moving "
            f"the optical-density scale, which is the number this gate reads. "
            f"A spread above {float(p['cmf_agreement_tolerance_delta_e']):g} is graded a "
            f"warning because that is the difference the same group calls barely "
            f"discernible; a spread larger than the published value itself is graded a "
            f"failure, because then which observer you picked decides the answer")})
    gates.append({
        "name": "the_target_is_reachable_by_an_absorption_spectrum", "kind": "physical",
        "status": "passed" if target_ok else "failed",
        "detail": (
            f"target L*a*b* ({target[0]:g}, {target[1]:g}, {target[2]:g}) on the "
            f"{wp_convention!r} white for {observer}: {reach_note}. Nearest reachable "
            f"colour {nearest_delta_e:.4f} dE00 away, against a declared tolerance of "
            f"{reach_tolerance:g}"
            + ("" if target_ok else
               f", reached by a {nearest_edges[2]} between {nearest_edges[0]:g} and "
               f"{nearest_edges[1]:g} nm. No absorbing solution reaches this target at any "
               f"concentration or path length, so it is not a target a dilution axis or a "
               f"better copolymer can be steered to")
            + ". The reachable set is exactly {T @ w : T in [0,1]} -- the object-colour "
              "solid -- because any absorbance A >= 0 maps to a transmittance in (0, 1]. "
              "It is NOT the single-Gaussian-band family: their green target is 21.3 dE00 "
              "from every single band and their green campaign reached 3.33 dE00 against "
              "it, so testing reachability against one band would refuse work that "
              "succeeded. The single-band distance is published as a secondary instead")})
    gates.append({
        "name": "the_optical_density_minimum_is_interior_to_the_window", "kind": "numerical",
        "status": ("passed"
                   if min(abs(peak_best - win_lo), abs(peak_best - win_hi))
                   > 1.5 * (win_hi - win_lo) / max(len(s_values) - 1, 1) else "warning"),
        "detail": (
            f"the minimum sits at peak absorbance {peak_best:.4f} inside the window "
            f"[{win_lo:g}, {win_hi:g}]"
            + (". An optimum on the window edge is a boundary value, not a minimum: the "
               "spectrum would do better at a dilution the instrument gate refuses, and "
               "the published number is the best the instrument can occupy rather than "
               "the best the spectrum can do"
               if min(abs(peak_best - win_lo), abs(peak_best - win_hi))
               <= 1.5 * (win_hi - win_lo) / max(len(s_values) - 1, 1) else
               ". Over the 13 released spectra whose pairing is verified this is interior "
               "on 10, with two sitting at the top of the window and one at the bottom, so "
               "a boundary optimum is the exception and is worth reporting"))})
    # The floor is absolute as well as relative on purpose. A candidate that lands almost
    # on the target has a minimum near zero, and a purely relative criterion then demands
    # the grid resolve a quantity that has no meaning: 0.01 dE00 is over two orders below
    # the 2.3 the source group calls barely discernible, so a step under it has converged
    # whatever the value is -- and two orders below the print precision anybody quotes a dE
    # to. Graded a warning and never a failure, because a coarse grid
    # is a resolution the caller chose and `optical_density_grid_points` is theirs to move.
    od_converged_floor = max(1e-3 * min_delta_e, 0.01)
    gates.append({
        "name": "the_optical_density_search_converged", "kind": "numerical",
        "status": ("passed" if abs(ladder[-1] - ladder[-2]) <= od_converged_floor
                   else "warning"),
        "detail": (
            f"the minimum across the search ladder is {[f'{v:.6f}' for v in ladder]} dE00; "
            f"the last refinement moved it by {abs(ladder[-1] - ladder[-2]):.3g}, against a "
            f"tolerance of {od_converged_floor:.3g}. The minimisation is a scan over one "
            f"bounded axis of a smooth function, so this measures the grid and nothing "
            f"else; it is the smallest of the three terms in the published interval and is "
            f"not what makes that interval wide")})
    if reference_delta_e is None:
        gates.append({
            "name": "the_spectrum_reproduces_its_declared_reference_lab", "kind": "numerical",
            "status": "not_applicable",
            "detail": ("this spectrum carries no reference L*a*b*, so the chain from "
                       "absorbance to Lab was not confronted with an independently "
                       "published value on this candidate. The Sharma gate still checks "
                       "the colour-difference arithmetic; it does not check the tables, "
                       "the illuminant or the conventions, and only this gate does")})
    else:
        ref_tolerance = float(p["reference_lab_tolerance_delta_e"])
        gates.append({
            "name": "the_spectrum_reproduces_its_declared_reference_lab", "kind": "numerical",
            "status": "passed" if reference_delta_e <= ref_tolerance else "warning",
            "detail": (
                f"running this spectrum through the declared chain at the as-operated "
                f"point gives L*a*b* ({lab_operating[0]:.6f}, {lab_operating[1]:.6f}, "
                f"{lab_operating[2]:.6f}) against the declared "
                f"({float(reference_lab[0]):.6f}, {float(reference_lab[1]):.6f}, "
                f"{float(reference_lab[2]):.6f}), a difference of {reference_delta_e:.4g} "
                f"dE00 at a declared tolerance of {ref_tolerance:g}. The shelf marks this "
                f"row's pairing {reference_pairing!r}"
                + ("" if reference_delta_e <= ref_tolerance else
                   ". A mismatch here is graded a warning and not a failure because it is "
                   "a provenance defect in the input table rather than an arithmetic "
                   "disagreement: on the released source, 13 of 36 rows reproduce to "
                   "1.35e-08 dE00 and the other 23 each reproduce some OTHER row's Lab "
                   "exactly, with two byte-identical duplicate spectra. The spectrum is "
                   "still a real spectrum from that campaign and the minimum published "
                   "above belongs to it; what does not hold is the file's claim about "
                   "which Lab came from it"))})

    emit({
        "ok": True,
        "engine_version": ENGINE_VERSION,
        "observable": {
            "name": "min_achievable_delta_e",
            "value": min_delta_e,
            "unit": "-",
            "uncertainty": unc,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                # The two convention terms and the axis term, separately named, because a
                # study that has to invent its own bar from a point value will invent the
                # wrong one.
                {"name": "cmf_convention_spread_delta_e", "value": cmf_spread, "unit": "-"},
                {"name": "whitepoint_convention_spread_delta_e",
                 "value": whitepoint_spread, "unit": "-"},
                {"name": "optical_density_axis_cost_delta_e", "value": od_axis_cost,
                 "unit": "-"},
                {"name": "delta_e_at_the_declared_operating_point",
                 "value": delta_e_operating, "unit": "-"},
                {"name": "min_achievable_delta_e_other_observer",
                 "value": min_other_observer, "unit": "-"},
                {"name": "min_achievable_delta_e_other_whitepoint",
                 "value": min_other_whitepoint, "unit": "-"},
                # Where on the erased axis the minimum sits -- the operating point the
                # measurement would have to move to in order to collect it.
                {"name": "peak_absorbance_at_the_minimum", "value": peak_best, "unit": "-"},
                {"name": "optical_density_scale_at_the_minimum", "value": s_best, "unit": "-"},
                {"name": "as_operated_peak_absorbance", "value": operating_peak, "unit": "-"},
                {"name": "L_at_the_minimum", "value": float(lab_best[0]), "unit": "-"},
                {"name": "a_at_the_minimum", "value": float(lab_best[1]), "unit": "-"},
                {"name": "b_at_the_minimum", "value": float(lab_best[2]), "unit": "-"},
                {"name": "L_at_the_operating_point", "value": float(lab_operating[0]),
                 "unit": "-"},
                {"name": "a_at_the_operating_point", "value": float(lab_operating[1]),
                 "unit": "-"},
                {"name": "b_at_the_operating_point", "value": float(lab_operating[2]),
                 "unit": "-"},
                # The refusal's own number, and the single-band number the refusal is
                # deliberately NOT built on.
                {"name": "nearest_reachable_delta_e", "value": nearest_delta_e, "unit": "-"},
                {"name": "nearest_single_gaussian_band_delta_e",
                 "value": single_band_delta_e, "unit": "-"},
                {"name": "nearest_single_gaussian_band_centre",
                 "value": single_band[0], "unit": "nm"},
                {"name": "nearest_single_gaussian_band_fwhm",
                 "value": single_band[1], "unit": "nm"},
                {"name": "nearest_single_gaussian_band_peak_absorbance",
                 "value": single_band[2], "unit": "-"},
                # The exact check's own deviation, published so it can be read instead of
                # the pass.
                {"name": "sharma_worst_absolute_error", "value": worst_sharma, "unit": "-"},
                {"name": "reference_lab_reproduction_delta_e",
                 "value": (reference_delta_e if reference_delta_e is not None
                           else float("nan")), "unit": "-"},
                {"name": "uncovered_photopic_fraction", "value": uncovered, "unit": "-"},
            ],
            "spectrum": source_name,
            "absorbance_normalisation": normalisation,
            "reference_lab_pairing": reference_pairing,
            "observer": observer,
            "whitepoint_convention": wp_convention,
            "out_of_band_rule": out_of_band,
            "target_lab": list(target),
            "optical_density_search": {
                "scale_low": float(min(s_lo, s_hi)),
                "scale_high": float(max(s_lo, s_hi)),
                "ladder": ladder,
                "gain_applied_to_the_input_trace": gain,
            },
            "solver": ("closed-form CIE colorimetry with a one-dimensional scan over the "
                       "optical-density axis and an exact object-colour-solid reachability "
                       "test"),
        },
    })


def _target_is_reachable(weights, target_xyz):
    """Is `target_xyz` inside the object-colour solid for these integration weights?

    Exact in both directions where scipy is present: a feasible T in [0,1]^n with
    T @ w = XYZ is an absorption spectrum that produces exactly this colour, and
    infeasibility is a proof that none exists. Without scipy the engine falls back on the
    zonotope's support function, which is a one-sided certificate -- it can prove a target
    OUTSIDE but cannot prove one inside -- and says so rather than pretending.
    """
    try:
        from scipy.optimize import linprog
    except ImportError:
        u = _sphere_directions(2000)
        support = np.sum(np.maximum(weights @ u.T, 0.0), axis=0)
        margin = float(np.max(u @ target_xyz - support))
        return (margin <= 1e-9,
                f"tested by the zonotope support function over 2000 directions because "
                f"scipy is not importable here; worst violation {margin:.4g} in XYZ units. "
                f"This direction sampling can prove a target outside the solid but not "
                f"inside it")
    n = weights.shape[0]
    result = linprog(np.zeros(n), A_eq=weights.T, b_eq=np.asarray(target_xyz, float),
                     bounds=[(0.0, 1.0)] * n, method="highs")
    return (bool(result.success),
            f"exact linear feasibility over {n} transmittance unknowns in [0, 1] "
            f"({'feasible' if result.success else 'infeasible'}: {result.message.strip()})")


def _optimal_colour_family(grid, step_nm):
    """Two-transition rectangular transmittances -- the object-colour solid's boundary.

    Schrodinger's optimal colours: every point of the boundary is a transmittance that is
    0 or 1 with at most two transitions, in both polarities (a pass band and a notch). The
    edges are sampled at `step_nm`, so the distance this family reports is an upper bound
    on the true distance to the solid, which is the safe direction for a refusal.
    """
    edges = np.arange(0, len(grid), max(int(round(step_nm / (grid[1] - grid[0]))), 1))
    rows, meta = [], []
    for i in range(len(edges)):
        for j in range(i + 1, len(edges)):
            band = np.zeros(len(grid))
            band[edges[i]:edges[j]] = 1.0
            rows.append(band)
            meta.append((float(grid[edges[i]]), float(grid[edges[j]]), "pass band"))
            rows.append(1.0 - band)
            meta.append((float(grid[edges[i]]), float(grid[edges[j]]), "notch"))
    return np.asarray(rows), meta


def _nearest_optimal_colour(grid, weights, whitepoint, target):
    """Minimum dE00 from `target` to the boundary of the object-colour solid.

    The nearest point of a closed set to an exterior point lies on its boundary, so for an
    unreachable target this is the distance to the reachable set itself.
    """
    T, meta = _optimal_colour_family(grid, OPTIMAL_COLOUR_EDGE_STEP_NM)
    labs = col.labs_from_transmittance(T, weights, whitepoint)
    d = [col.ciede2000(lab, target) for lab in labs]
    i = int(np.argmin(d))
    return float(d[i]), meta[i]


def _nearest_single_gaussian_band(grid, weights, whitepoint, target, blank):
    """Minimum dE00 from `target` to any single Gaussian absorption band, at any height.

    A diagnostic and deliberately NOT a gate: measured, this family is far inside the
    reachable set, and a target 21 dE00 away from all of it is routinely reached by a real
    two-band copolymer spectrum. What it measures honestly is how hard a target is for a
    dye with ONE absorption envelope, which is a real design statement about the target.
    """
    rows, meta = [], []
    for centre in BAND_CENTRES_NM:
        for fwhm in BAND_FWHM_NM:
            shape = np.exp(-4.0 * math.log(2.0) * ((grid - centre) / fwhm) ** 2)
            for peak in BAND_PEAK_ABSORBANCE:
                rows.append(peak * shape)
                meta.append((float(centre), float(fwhm), float(peak)))
    A = np.asarray(rows)
    labs = col.labs_from_transmittance(col.absorbance_to_transmittance(A, blank),
                                       weights, whitepoint)
    d = [col.ciede2000(lab, target) for lab in labs]
    i = int(np.argmin(d))
    return float(d[i]), meta[i]


def _sphere_directions(n):
    """`n` roughly uniform directions on the unit sphere, by the Fibonacci construction."""
    k = np.arange(n) + 0.5
    phi = np.arccos(1.0 - 2.0 * k / n)
    theta = math.pi * (1.0 + 5.0 ** 0.5) * k
    return np.column_stack([np.cos(theta) * np.sin(phi),
                            np.sin(theta) * np.sin(phi),
                            np.cos(phi)])


if __name__ == "__main__":
    guard_main(body)
