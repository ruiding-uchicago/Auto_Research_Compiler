#!/usr/bin/env python3
"""Electromagnetics engine: 2-D FDTD localized surface plasmon resonance of a metal nanocylinder.

WHY THIS IS A SEPARATE ENGINE AND NOT A WIDER `meep_fdtd`
--------------------------------------------------------
`workers/meep_fdtd.py` is a one-dimensional slab fixture. It runs a single
`mp.Simulation(dimensions=1)`, publishes `transmission`, and every gate it carries is a
statement about a slab: the exact Airy formula, the Fabry-Perot round-trip budget, and a
`real_permittivity_is_positive` guard that refuses metals because its loss model is a Drude
CONDUCTIVITY chosen to make eps = (n + i k)^2, which needs n > k. Its registry entry gives
`slab_refractive_index` a hard floor of 1.0, and the Rakic gold this engine uses is
n = 0.362 + 2.849i at 600 nm -- measured from `meep.materials.Au`, not remembered; the
`meep_fdtd` entry quotes 0.25 from some other tabulation and the conclusion is the same
either way. A metal cannot be spelled in that engine's parameter space at all.

Widening it would have meant (a) a second observable with a different unit behind the same
registry key, (b) making the Airy gate, the round-trip gate and the metallic gate all
`not_applicable` in 2-D mode -- which is precisely the "gate that cannot fail" pathology
this lane exists to avoid, since half of an engine's gates would abstain in each mode --
and (c) dropping the n >= 1 floor, which is the hard-domain check that currently catches
"a metal was entered as a slab" BEFORE dispatch. `studies/photonic_metasurface_codesign`
and `studies/sky_window_shield` also hold retained `meep_fdtd` records that must keep
verifying. So: a new engine. The installed MEEP is the general library; only the old worker
was one-dimensional.

WHAT IS SOLVED
--------------
A single infinite circular cylinder of radius a, illuminated at normal incidence by a
broadband Gaussian plane wave in a homogeneous non-absorbing host. Two flux boxes surround
the particle: one loaded with the empty-cell flux subtracted, whose outward net is the
SCATTERED power, and one with the signs reversed and nothing subtracted, whose net is the
ABSORBED power. Dividing by the incident intensity and by the geometric width 2a gives
Q_sca and Q_abs; Q_ext = Q_sca + Q_abs. The published observable is the wavelength of the
extinction maximum -- the LSPR position, which is what a UV-vis or dark-field sensing
experiment reads.

THE POLARISATION CONVENTION, STATED RATHER THAN LEFT TO BE DISCOVERED
---------------------------------------------------------------------
`grcwa_grating` in this lane hard-codes one polarisation and a study built on it reported a
gain that changed sign above 45 degrees before anyone noticed. So, explicitly:

  polarisation_code = 0  ->  source component Hz. H lies ALONG the cylinder axis and E lies
                            IN THE PLANE. This is the only polarisation that has a plasmon:
                            the quasi-static cylinder polarisability is
                            alpha ~ (eps - eps_h)/(eps + eps_h), whose pole is the Frohlich
                            condition Re(eps) = -eps_h. Exact reference: the b_n series.
  polarisation_code = 1  ->  source component Ez. E lies ALONG the axis. There is no
                            dipolar pole at all; the extinction rises monotonically toward
                            one edge of any visible window and the interior-resonance gate
                            refuses the run. Exact reference: the a_n series.

Using the a_n series against an Hz simulation reports the FDTD as 94 % wrong. That is not a
hypothetical: it is what happened during development, and it is why the reference series is
selected by the same parameter that selects the source component.

THE EXACT REFERENCE
-------------------
The 2-D analogue of `airy_transmission`. For an infinite circular cylinder at normal
incidence the scattering problem separates in cylindrical harmonics and has a closed form in
Bessel and Hankel functions -- not a benchmark, not a fit, the exact solution of the same
Maxwell equations the FDTD discretizes, evaluated at the SAME Rakic Drude-Lorentz
permittivity that MEEP is integrating. Measured against it, with a lossless n = 2 cylinder
where the material introduces no error of its own, this FDTD arrangement is +0.47 % at
resolution 200, +0.02 % at 400 and -0.02 % at 800: a monotone ladder whose last step is
0.02 %. The dispersive metals are far coarser -- see `agrees_with_the_exact_2d_mie_series`.

WHAT CONVERGES AND WHAT DOES NOT
--------------------------------
Measured on this engine, silver, 60 nm, in water, over resolutions 150/300/600:

  extinction PEAK POSITION      377.7 -> 379.7 -> 377.5 nm     (spread 2.2 nm, 0.6 %)
  extinction AMPLITUDE at peak  -14.9 % -> -4.9 % -> -6.3 % against the exact series
  near-field |E|^2 maximum      18.4x -> 16.4x -> 24.7x        (not converged at all)

The position converges and the near-field maximum does not, which is the same shape of
result `studies/sky_window_shield` found for its own engine. Any study built on this engine
must therefore take its decision from the resonance POSITION (and quantities derived from
it, such as an index sensitivity), not from |E|^2. The near-field numbers are published
because they are what a SERS argument would want, and they are published with the ladder
attached so that nobody can quote one without seeing that it moved by 50 % across it.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import (emit, gate, guard_main, not_established,  # noqa: E402
                   read_params, reference_gate,
                   refinement_uncertainty, widen_to)

# The resolution ladder. Two-dimensional FDTD costs about resolution^3, so 1 : 1.5 : 2
# already spans a factor of eight in wall time; this is the same ladder `meep_fdtd` uses.
LADDER = ((1.0, "base"), (1.5, "1.5x"), (2.0, "2x"))
NFREQ = 121                 # DFT points across the scan window, uniform in FREQUENCY
NFREQ_NEAR = 41             # near-field DFT points; coarser, because it is only a diagnostic
NEAR_HALO_UM = 0.020        # how far outside the particle the near field is sampled


def engine_version() -> str:
    try:
        import meep as _mp
        return f"meep {_mp.__version__}"
    except Exception:                                    # noqa: BLE001
        return "meep (version unavailable)"


# --------------------------------------------------------------------- the exact solution
def cylinder_series(m, x, in_plane_E, nmax):
    """Exact Q_sca and Q_ext of an infinite circular cylinder at normal incidence.

    m  = n_cylinder / n_host, complex, with Im > 0 for a lossy cylinder in the exp(-i w t)
         convention MEEP uses.
    x  = 2 pi n_host a / lambda_vacuum.

    in_plane_E -> the b_n coefficients (H along the axis, E in the plane); this is the
    plasmonic case. Otherwise the a_n coefficients (E along the axis).
    """
    import numpy as np
    from scipy.special import h1vp, hankel1, jv, jvp

    n = np.arange(-nmax, nmax + 1)
    mx = m * x
    if in_plane_E:
        num = jvp(n, mx) * jv(n, x) - m * jv(n, mx) * jvp(n, x)
        den = jvp(n, mx) * hankel1(n, x) - m * jv(n, mx) * h1vp(n, x)
    else:
        num = m * jvp(n, mx) * jv(n, x) - jv(n, mx) * jvp(n, x)
        den = m * jvp(n, mx) * hankel1(n, x) - jv(n, mx) * h1vp(n, x)
    c = num / den
    return (2.0 / x) * float(np.sum(np.abs(c) ** 2)), (2.0 / x) * float(np.real(np.sum(c)))


def series_order(x: float) -> int:
    """Wiscombe's cylinder criterion plus a margin. Checked, not assumed: the engine
    recomputes the whole spectrum at 2 * nmax and gates on the difference."""
    return int(x + 4.0 * x ** (1.0 / 3.0) + 12.0)


def mie_spectrum(epsilon_of_lambda, a_um, n_host, lam_um, in_plane_E, order_scale=1.0):
    """The exact series over a wavelength grid, at the caller's own permittivity model."""
    import numpy as np

    qs, qe = [], []
    for lam in lam_um:
        eps = complex(epsilon_of_lambda(lam))
        m = np.sqrt(eps) / n_host
        x = 2.0 * math.pi * n_host * a_um / lam
        s, e = cylinder_series(m, x, in_plane_E,
                              max(4, int(round(series_order(x) * order_scale))))
        qs.append(s)
        qe.append(e)
    return np.array(qs), np.array(qe)


# ------------------------------------------------------------------------ small utilities
def parabolic_peak(xs, ys):
    """Interpolated maximum of a sampled curve. Returns (x_peak, y_peak, index)."""
    import numpy as np

    i = int(np.argmax(ys))
    if i == 0 or i == len(ys) - 1:
        return float(xs[i]), float(ys[i]), i
    x0, x1, x2 = float(xs[i - 1]), float(xs[i]), float(xs[i + 1])
    y0, y1, y2 = float(ys[i - 1]), float(ys[i]), float(ys[i + 1])
    d = (x0 - x1) * (x0 - x2) * (x1 - x2)
    if d == 0.0:
        return x1, y1, i
    a = (x2 * (y1 - y0) + x1 * (y0 - y2) + x0 * (y2 - y1)) / d
    b = (x2 * x2 * (y0 - y1) + x1 * x1 * (y2 - y0) + x0 * x0 * (y1 - y2)) / d
    if a >= 0.0:
        return x1, y1, i
    xv = -b / (2.0 * a)
    if not (min(x0, x2) <= xv <= max(x0, x2)):
        return x1, y1, i
    return float(xv), float(y1), i


def half_widths(lam_nm, y):
    """(blue_half_max_nm, red_half_max_nm) of the peak, by linear interpolation.

    Either side is None when the curve does not fall to half its maximum before the edge of
    the scan window. For gold that is the normal state of the BLUE side: the interband
    absorption edge holds the extinction up all the way into the ultraviolet, so a
    two-sided FWHM simply does not exist for a gold particle in a visible window, and an
    engine that reported one would be reporting the window and not the resonance.
    """
    import numpy as np

    i = int(np.argmax(y))
    half = 0.5 * float(y[i])
    blue = red = None
    for j in range(i, 0, -1):
        if y[j - 1] <= half <= y[j]:
            blue = float(np.interp(half, [y[j - 1], y[j]], [lam_nm[j - 1], lam_nm[j]]))
            break
    for j in range(i, len(y) - 1):
        if y[j + 1] <= half <= y[j]:
            # np.interp needs an INCREASING xp, so the ordinate pair is [y[j+1], y[j]] and
            # the abscissa pair must be matched to it element by element. Writing
            # [lam[j], lam[j+1]] here instead ran the interpolation backwards inside the
            # bin -- an error of up to one DFT bin, 2 to 5 nm, on a linewidth that decides
            # the study's figure of merit.
            red = float(np.interp(half, [y[j + 1], y[j]], [lam_nm[j + 1], lam_nm[j]]))
            break
    return blue, red


def frohlich_wavelength(epsilon_of_lambda, n_host, lam_um, shape_factor=1.0):
    """Quasi-static resonance pole: the lambda where Re(eps) = -shape_factor * n_host^2.

    shape_factor = 1 is the 2-D CYLINDER this engine actually solves, and it is the d -> 0
    limit of everything below. It is not where the extinction of a real gold particle peaks
    -- interband absorption moves the maximum of Im(alpha) well to the red of the pole --
    and publishing both is the point.

    shape_factor = 2 is the SPHERE, published beside it for one reason: it is the only way
    a reader can tell how much of this engine's blue shift is geometry rather than error.
    With the same Rakic permittivity the sphere condition lands at 512.7 nm for gold in
    water and 405.9 nm for silver, which are the textbook colloid resonances; the cylinder
    condition lands 43 nm to the blue of each. Nothing in this engine is a prediction for a
    sphere, and this number is how that statement is made quantitative rather than
    apologetic.
    """
    target = -(shape_factor * n_host ** 2)
    prev_lam = prev = None
    for lam in lam_um:
        value = complex(epsilon_of_lambda(lam)).real - target
        if prev is not None and prev * value < 0.0:
            return 1000.0 * (prev_lam + (lam - prev_lam) * (-prev) / (value - prev))
        prev_lam, prev = lam, value
    return None


def body() -> None:                                       # noqa: C901 - one linear recipe
    p = read_params()
    import numpy as np

    import meep as mp
    from meep.materials import Ag, Au

    material_code = int(round(p["material_code"]))
    diameter_nm = float(p["diameter_nm"])
    n_host = float(p["host_refractive_index"])
    in_plane_E = int(round(p["polarisation_code"])) == 0
    lam_min_nm = float(p["wavelength_min_nm"])
    lam_max_nm = float(p["wavelength_max_nm"])
    base_res = int(round(p["resolution_pixels_per_um"]))
    dpml = float(p["pml_thickness_um"])
    pad = float(p["monitor_padding_um"])
    dielectric_index = float(p["dielectric_index"])

    a_um = 0.5 * diameter_nm / 1000.0
    polarisation = ("E in the plane, H along the cylinder axis (MEEP source component Hz)"
                    if in_plane_E else
                    "E along the cylinder axis (MEEP source component Ez)")

    def abstain(gates, note, diagnostics=None):
        emit({
            "ok": True,
            "engine_version": engine_version(),
            "observable": {"name": "lspr_extinction_peak_wavelength_nm", "value": None,
                           "unit": "nm", "uncertainty": not_established(note)},
            "gates": gates,
            "diagnostics": dict({"solver_invoked": False, "polarisation": polarisation,
                                 "solver": "meep 2-D FDTD (not invoked)"},
                                **(diagnostics or {})),
        })

    # ---------------------------------------------------------------- envelope, before any FDTD
    if lam_max_nm <= lam_min_nm * 1.05:
        abstain([{
            "name": "scan_window_is_ordered_and_broad_enough", "kind": "envelope",
            "status": "failed",
            "detail": (f"the window is [{lam_min_nm:g}, {lam_max_nm:g}] nm. A resonance "
                       f"position and a linewidth cannot be read off a window narrower "
                       f"than 5 % of its own centre: the peak would be within one DFT bin "
                       f"of an edge whatever the physics is."),
        }], "the solver was not invoked, so there is nothing to bound")
        return

    if material_code == 0:
        material, material_name = Au, "gold (Rakic Drude-Lorentz, meep.materials.Au)"
    elif material_code == 1:
        material, material_name = Ag, "silver (Rakic Drude-Lorentz, meep.materials.Ag)"
    else:
        material = mp.Medium(index=dielectric_index)
        material_name = (f"lossless non-dispersive cylinder, index {dielectric_index:g} "
                         f"(no plasmon; this is the machinery control)")
    dispersive = material_code in (0, 1)

    def eps_of_lambda(lam_um_value):
        return complex(material.epsilon(1.0 / lam_um_value)[0, 0])

    # The Rakic fits are only defined over a stated frequency range. Asking for gold at
    # 200 nm returns a number, and it is the fit extrapolated outside its own support.
    if dispersive:
        rng = material.valid_freq_range
        f_lo, f_hi = 1000.0 / lam_max_nm, 1000.0 / lam_min_nm
        if f_lo < rng.min or f_hi > rng.max:
            abstain([{
                "name": "dispersion_model_covers_the_scan_window", "kind": "envelope",
                "status": "failed",
                "detail": (f"{material_name} is fitted over "
                           f"[{1000.0 / rng.max:.1f}, {1000.0 / rng.min:.1f}] nm and the "
                           f"requested window is [{lam_min_nm:g}, {lam_max_nm:g}] nm. "
                           f"Outside the fit the model still returns a permittivity -- it "
                           f"is an extrapolation of a Drude-Lorentz sum, and both the FDTD "
                           f"and the exact series would use it and agree with each other "
                           f"about a material that does not exist."),
            }], "the solver was not invoked, so there is nothing to bound",
                {"valid_window_nm": [1000.0 / rng.max, 1000.0 / rng.min]})
            return

    # --------------------------------------------------------------------------- the solve
    fmin, fmax = 1000.0 / lam_max_nm, 1000.0 / lam_min_nm
    fcen, df = 0.5 * (fmin + fmax), (fmax - fmin)
    box = a_um + 0.5 * pad
    sxy = 2.0 * (box + 0.5 * pad + dpml)
    near_half = a_um + NEAR_HALO_UM
    component = mp.Hz if in_plane_E else mp.Ez
    near_components = [mp.Ex, mp.Ey] if in_plane_E else [mp.Ez]

    def simulation(resolution, with_particle):
        return mp.Simulation(
            cell_size=mp.Vector3(sxy, sxy),
            resolution=resolution,
            boundary_layers=[mp.PML(dpml)],
            default_material=mp.Medium(index=n_host),
            # Hz is odd about the y = 0 plane for a wave travelling in +x, Ez is even.
            symmetries=[mp.Mirror(mp.Y, phase=-1 if in_plane_E else +1)],
            geometry=([mp.Cylinder(radius=a_um, material=material, height=mp.inf)]
                      if with_particle else []),
            sources=[mp.Source(mp.GaussianSource(fcen, fwidth=df, is_integrated=True),
                               component=component,
                               center=mp.Vector3(-0.5 * sxy + dpml + 0.03),
                               size=mp.Vector3(0, sxy))])

    def faces(sim, sign):
        """The four sides of the measurement box, outward-positive for sign = +1."""
        return [sim.add_flux(fcen, df, NFREQ, mp.FluxRegion(
                    center=mp.Vector3(+box), size=mp.Vector3(0, 2 * box), weight=+sign)),
                sim.add_flux(fcen, df, NFREQ, mp.FluxRegion(
                    center=mp.Vector3(-box), size=mp.Vector3(0, 2 * box), weight=-sign)),
                sim.add_flux(fcen, df, NFREQ, mp.FluxRegion(
                    center=mp.Vector3(0, +box), size=mp.Vector3(2 * box, 0), weight=+sign)),
                sim.add_flux(fcen, df, NFREQ, mp.FluxRegion(
                    center=mp.Vector3(0, -box), size=mp.Vector3(2 * box, 0), weight=-sign))]

    def near_intensity(sim, handle):
        stack = None
        for comp in near_components:
            block = np.array([sim.get_dft_array(handle, comp, i)
                              for i in range(NFREQ_NEAR)])
            stack = np.abs(block) ** 2 if stack is None else stack + np.abs(block) ** 2
        return stack

    def solve(resolution):
        # normalisation run: identical cell, no particle
        sim = simulation(resolution, False)
        out = faces(sim, +1)
        incident = sim.add_flux(fcen, df, NFREQ, mp.FluxRegion(
            center=mp.Vector3(-box), size=mp.Vector3(0, 2 * box)))
        near0 = sim.add_dft_fields(near_components, fcen, df, NFREQ_NEAR,
                                   center=mp.Vector3(),
                                   size=mp.Vector3(2 * near_half, 2 * near_half))
        sim.run(until_after_sources=mp.stop_when_fields_decayed(
            20, component, mp.Vector3(box, 0), 1e-7))
        stored = [sim.get_flux_data(f) for f in out]
        incident_flux = np.array(mp.get_fluxes(incident))
        freqs = np.array(mp.get_flux_freqs(incident))
        # With no scatterer the net outward flux through a closed box is zero by energy
        # conservation. Whatever it is instead is PML reflection plus grid dispersion, and
        # it is the floor on everything measured downstream.
        empty_net = sum(np.array(mp.get_fluxes(f)) for f in out)
        incident_e2 = near_intensity(sim, near0).reshape(NFREQ_NEAR, -1).mean(axis=1)
        sim.reset_meep()

        # particle run: one box with the incident field subtracted (scattering) and one
        # with the signs reversed and nothing subtracted (absorption)
        sim = simulation(resolution, True)
        scattered = faces(sim, +1)
        absorbed = faces(sim, -1)
        for handle, data in zip(scattered, stored):
            sim.load_minus_flux_data(handle, data)
        near1 = sim.add_dft_fields(near_components, fcen, df, NFREQ_NEAR,
                                   center=mp.Vector3(),
                                   size=mp.Vector3(2 * near_half, 2 * near_half))
        sim.run(until_after_sources=mp.stop_when_fields_decayed(
            20, component, mp.Vector3(box, 0), 1e-7))
        p_sca = sum(np.array(mp.get_fluxes(f)) for f in scattered)
        p_abs = sum(np.array(mp.get_fluxes(f)) for f in absorbed)
        intensity = incident_flux / (2.0 * box)
        stack = near_intensity(sim, near1)
        sim.reset_meep()

        ny, nx = stack.shape[1], stack.shape[2]
        yy, xx = np.meshgrid(np.linspace(-near_half, near_half, ny),
                             np.linspace(-near_half, near_half, nx), indexing="ij")
        # Outside the metal only: the field inside a plasmonic particle is large and is not
        # where a reporter molecule sits.
        outside = (xx ** 2 + yy ** 2) > (1.02 * a_um) ** 2
        near_freqs = np.linspace(fcen - 0.5 * df, fcen + 0.5 * df, NFREQ_NEAR)
        enhancement = np.array([stack[i][outside].max() / incident_e2[i]
                                if incident_e2[i] > 0 else float("nan")
                                for i in range(NFREQ_NEAR)])

        order = np.argsort(1000.0 / freqs)
        return {
            "lambda_nm": (1000.0 / freqs)[order],
            "q_sca": (p_sca / intensity / (2.0 * a_um))[order],
            "q_abs": (p_abs / intensity / (2.0 * a_um))[order],
            "empty_box_leak": float(np.max(np.abs(empty_net / incident_flux))),
            "near_lambda_nm": 1000.0 / near_freqs,
            "near_enhancement": enhancement,
            "pixels_across_diameter": 2.0 * a_um * resolution,
        }

    rungs, ladder, labels = [], [], []
    for multiplier, tag in LADDER:
        resolution = max(int(round(base_res * multiplier)), 20)
        r = solve(resolution)
        lam = r["lambda_nm"]
        q_ext = r["q_sca"] + r["q_abs"]
        peak_nm, peak_q, index = parabolic_peak(lam, q_ext)
        blue, red = half_widths(lam, q_ext)
        j = int(np.argmin(np.abs(r["near_lambda_nm"] - peak_nm)))
        rungs.append({
            "resolution": resolution,
            "pixels_across_diameter": r["pixels_across_diameter"],
            "extinction_peak_wavelength_nm": peak_nm,
            "extinction_efficiency_at_peak": float(q_ext[index]),
            "scattering_efficiency_at_peak": float(r["q_sca"][index]),
            "absorption_efficiency_at_peak": float(r["q_abs"][index]),
            "red_half_width_nm": (red - peak_nm) if red is not None else None,
            "blue_half_width_nm": (peak_nm - blue) if blue is not None else None,
            "near_field_intensity_enhancement": float(r["near_enhancement"][j]),
            "empty_box_energy_leak": r["empty_box_leak"],
            "peak_is_at_a_window_edge": index in (0, len(lam) - 1),
            "minimum_absorption_efficiency": float(np.min(r["q_abs"])),
        })
        ladder.append(peak_nm)
        labels.append(f"resolution {resolution} px/um")
        finest = r

    lam = finest["lambda_nm"]
    q_sca, q_abs = finest["q_sca"], finest["q_abs"]
    q_ext = q_sca + q_abs
    peak_nm, _, peak_index = parabolic_peak(lam, q_ext)
    blue, red = half_widths(lam, q_ext)

    # ------------------------------------------------- the exact solution on the same grid
    mie_sca, mie_ext = mie_spectrum(eps_of_lambda, a_um, n_host, lam / 1000.0, in_plane_E)
    mie_sca2, mie_ext2 = mie_spectrum(eps_of_lambda, a_um, n_host, lam / 1000.0,
                                      in_plane_E, order_scale=2.0)
    mie_peak_nm, mie_peak_q, mie_index = parabolic_peak(lam, mie_ext)
    mie_blue, mie_red = half_widths(lam, mie_ext)
    # The series' own convergence in multipole order, measured rather than trusted.
    series_order_drift = float(np.max(np.abs(mie_ext2 - mie_ext)
                                      / np.maximum(np.abs(mie_ext), 1e-12)))
    # The series' own sign convention, tested where the answer is known exactly: with the
    # imaginary part of the index removed the scatterer is lossless and the optical theorem
    # forces Q_ext == Q_sca. A sign error in the Re(sum c_n) term would show up here and
    # nowhere else, because a lossy metal has no independent check on Q_abs.
    lossless_sca, lossless_ext = mie_spectrum(
        lambda l: complex(abs(eps_of_lambda(l).real), 0.0), a_um, n_host,
        lam[:: max(1, len(lam) // 12)] / 1000.0, in_plane_E)
    optical_theorem_residual = float(np.max(np.abs(lossless_ext - lossless_sca)
                                            / np.maximum(np.abs(lossless_sca), 1e-12)))

    # Relative agreement is only meaningful ON the resonance. In the wings Q_ext falls
    # toward zero and a relative difference there measures the wing, not the method -- the
    # same reasoning that made `meep_fdtd` drop the absolute floor from its Airy gate.
    on_resonance = mie_ext >= 0.5 * mie_ext[mie_index]
    relative = np.abs(q_ext - mie_ext) / np.maximum(np.abs(mie_ext), 1e-12)
    agreement = float(np.max(relative[on_resonance])) if on_resonance.any() else float("inf")
    agreement_median = (float(np.median(relative[on_resonance]))
                        if on_resonance.any() else float("inf"))
    sca_relative = np.abs(q_sca - mie_sca) / np.maximum(np.abs(mie_sca), 1e-12)
    sca_agreement = (float(np.max(sca_relative[on_resonance]))
                     if on_resonance.any() else float("inf"))

    interior = not (peak_index in (0, len(lam) - 1) or mie_index in (0, len(lam) - 1))
    edge_margin_nm = min(peak_nm - lam[0], lam[-1] - peak_nm)

    if not interior:
        abstain([
            gate("scan_window_is_ordered_and_broad_enough", "envelope", True,
                 f"window [{lam_min_nm:g}, {lam_max_nm:g}] nm"),
            {"name": "resonance_is_interior_to_the_scan_window", "kind": "envelope",
             "status": "failed",
             "detail": (f"the extinction maximum sits at the {'FDTD' if peak_index in (0, len(lam) - 1) else 'exact-series'} "
                        f"window edge ({peak_nm:.2f} nm from FDTD, {mie_peak_nm:.2f} nm "
                        f"from the exact series, window [{lam[0]:.2f}, {lam[-1]:.2f}] nm). "
                        f"An extremum at an edge is a property of the window, not of the "
                        f"particle. This is the normal outcome for gold below about 60 nm "
                        f"in a low-index host: interband absorption damps the dipolar pole "
                        f"so hard that the exact series has no interior maximum in the "
                        f"visible at all, and it is also what the axial-E polarisation "
                        f"does at every size, because that polarisation has no plasmon."),
             },
        ], "the extinction maximum is at a window edge, so there is no resonance position "
           "to attach an interval to",
            {"solver_invoked": True,
             "fdtd_edge_peak_wavelength_nm": peak_nm,
             "exact_series_edge_peak_wavelength_nm": mie_peak_nm,
             "resolution_ladder": rungs,
             "material": material_name})
        return

    value = peak_nm
    uncertainty = refinement_uncertainty(ladder, labels, "extinction peak wavelength",
                                         value=value)
    widen_to(uncertainty, mie_peak_nm)

    coarsest = rungs[0]
    red_half = (red - peak_nm) if red is not None else None
    mie_red_half = (mie_red - mie_peak_nm) if mie_red is not None else None
    linewidth_nm = (2.0 * red_half) if red_half is not None else None
    bin_nm = float(np.min(np.abs(np.diff(lam))[max(0, peak_index - 1):peak_index + 1])) \
        if len(lam) > 2 else float("inf")

    gates = [
        gate("scan_window_is_ordered_and_broad_enough", "envelope", True,
             f"window [{lam_min_nm:g}, {lam_max_nm:g}] nm, {NFREQ} DFT points uniform in "
             f"frequency"),
        gate("dispersion_model_covers_the_scan_window", "envelope", True,
             f"{material_name} over [{lam_min_nm:g}, {lam_max_nm:g}] nm"),
        gate("resonance_is_interior_to_the_scan_window", "envelope",
             edge_margin_nm >= 2.0 * bin_nm,
             f"the extinction maximum is at {peak_nm:.2f} nm, {edge_margin_nm:.2f} nm from "
             f"the nearer edge of [{lam[0]:.2f}, {lam[-1]:.2f}] nm, against a DFT bin of "
             f"{bin_nm:.2f} nm there. A maximum within a bin or two of an edge is a "
             f"property of the window"),
        {"name": "extinction_linewidth_is_contained_in_the_scan_window",
         "kind": "envelope",
         "status": "passed" if red_half is not None else "failed",
         "detail": (
             (f"the long-wavelength side falls to half the peak at {red:.2f} nm, "
              f"{red_half:.2f} nm from the maximum" if red_half is not None else
              "the long-wavelength side of the resonance never falls to half the peak "
              "inside the window, so no linewidth can be measured and any figure of merit "
              "built on one would be measuring the window edge")
             + (f"; the short-wavelength side falls to half at {blue:.2f} nm "
                f"({peak_nm - blue:.2f} nm from the maximum), so a two-sided FWHM exists"
                if blue is not None else
                "; the short-wavelength side does NOT fall to half inside the window, "
                "which for gold is the interband absorption edge rather than a truncation "
                "error, so the published linewidth is twice the long-wavelength half "
                "width and is labelled as such"))},
        gate("absorbed_power_is_non_negative", "physical",
             float(np.min(q_abs)) >= -0.02 * max(float(np.max(q_ext)), 1e-12),
             f"minimum absorption efficiency across the window "
             f"{float(np.min(q_abs)):+.6f} against a peak extinction of "
             f"{float(np.max(q_ext)):.4f}. The absorption box is measured independently of "
             f"the scattering box -- reversed signs, no incident field subtracted -- so a "
             f"negative absorbed power is a passivity violation and not a definition"),
        gate("empty_cell_box_conserves_energy", "numerical",
             coarsest["empty_box_energy_leak"] <= 5.0e-3,
             f"with no particle present the net outward flux through the closed box is "
             f"{coarsest['empty_box_energy_leak'] * 100:.4f} % of the incident power at "
             f"the coarsest rung, which is the rung that limits the ladder. This is PML "
             f"reflection plus grid dispersion and it is the noise floor under every "
             f"efficiency below"),
        gate("agrees_with_the_exact_2d_mie_series", "numerical",
             agreement <= 0.20,
             f"largest relative difference between the FDTD extinction efficiency and the "
             f"exact cylinder series, taken over the {int(on_resonance.sum())} DFT points "
             f"where the exact series is at least half its peak: {agreement * 100:.2f} % "
             f"(median {agreement_median * 100:.2f} %; scattering alone "
             f"{sca_agreement * 100:.2f} %). Both use the SAME permittivity, so this is "
             f"discretization and nothing else. The threshold is 20 %: measured on this "
             f"engine a lossless n = 2 cylinder agrees to 0.02 % at resolution 400, but a "
             f"dispersive metal is staircased -- MEEP does not subpixel-smooth a "
             f"susceptibility -- and silver at 60 nm runs 11.5 %, 4.9 %, 1.4 % at "
             f"150/300/600 px/um. 20 % admits an under-resolved metal while still failing "
             f"the 94 % that the WRONG POLARISATION reference produces"),
        gate("peak_position_matches_the_exact_2d_mie_series", "numerical",
             abs(peak_nm - mie_peak_nm) <= 0.02 * mie_peak_nm,
             f"FDTD extinction peak {peak_nm:.2f} nm against the exact series "
             f"{mie_peak_nm:.2f} nm, a difference of {peak_nm - mie_peak_nm:+.2f} nm "
             f"({abs(peak_nm - mie_peak_nm) / mie_peak_nm * 100:.2f} %). This is the "
             f"quantity the engine publishes and it is ten times better converged than the "
             f"amplitude above, which is why the tolerance here is 2 % and not 20 %"),
        gate("resolution_refinement_converged", "numerical",
             (max(ladder) - min(ladder)) <= 0.02 * abs(ladder[-1]),
             f"extinction peak wavelength across the ladder: "
             f"{[f'{v:.2f}' for v in ladder]} nm at "
             f"{[r['resolution'] for r in rungs]} px/um. The spread is taken over all "
             f"three rungs and not the last two, because this ladder is not monotone: the "
             f"middle rung can sit outside the interval its neighbours span"),
        gate("grid_resolves_the_particle", "numerical",
             coarsest["pixels_across_diameter"] >= 12.0,
             f"{coarsest['pixels_across_diameter']:.1f} pixels across the diameter at the "
             f"COARSEST rung ({coarsest['resolution']} px/um), which is the rung that "
             f"limits the ladder. The threshold is 12: a circular metal boundary is "
             f"staircased, and at 9 pixels across silver came out 15 % low in amplitude "
             f"against the exact series, which is where the error becomes visible"),
        gate("the_exact_series_is_converged_in_multipole_order", "numerical",
             series_order_drift <= 1.0e-6,
             f"recomputing the whole reference spectrum at twice the multipole order moves "
             f"it by at most {series_order_drift:.3g} relative. The order is Wiscombe's "
             f"cylinder criterion plus 12; this checks it rather than assuming it, because "
             f"a truncated reference would make the FDTD look wrong at large size "
             f"parameter"),
        gate("the_exact_series_satisfies_the_optical_theorem", "numerical",
             optical_theorem_residual <= 1.0e-9,
             f"with the imaginary part of the permittivity removed the cylinder is "
             f"lossless and Q_ext must equal Q_sca exactly; the largest relative residual "
             f"over the window is {optical_theorem_residual:.3g}. This tests the SIGN "
             f"convention of the Re(sum c_n) extinction term, which nothing else here can "
             f"see, because a lossy metal offers no independent handle on Q_abs"),
        reference_gate("refinement_ladder_is_a_usable_error_estimate",
                       uncertainty, mie_peak_nm,
                       "exact 2-D cylinder series extinction peak wavelength", value=value),
    ]

    # The FULL spectrum is retained, not a decimated one. A study's verifier has to be able
    # to re-derive the peak wavelength and the linewidth from the record instead of reading
    # the engine's own scalars back -- three verify.py files in this lane once passed on
    # tampered decisions because every check compared one published field against another --
    # and a decimated spectrum makes the linewidth re-derivable only to within one skipped
    # bin, which is several nanometres on a quantity that decides the answer.
    step = 1
    emit({
        "ok": True,
        "engine_version": engine_version(),
        "observable": {
            "name": "lspr_extinction_peak_wavelength_nm",
            "value": value,
            "unit": "nm",
            "uncertainty": uncertainty,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "exact_series_extinction_peak_wavelength_nm",
                 "value": mie_peak_nm, "unit": "nm"},
                {"name": "q_extinction_at_peak",
                 "value": float(q_ext[peak_index]), "unit": "-"},
                {"name": "q_scattering_at_peak",
                 "value": float(q_sca[peak_index]), "unit": "-"},
                {"name": "q_absorption_at_peak",
                 "value": float(q_abs[peak_index]), "unit": "-"},
                {"name": "extinction_linewidth_nm", "value": linewidth_nm, "unit": "nm"},
                {"name": "extinction_red_half_width_nm", "value": red_half, "unit": "nm"},
                {"name": "extinction_blue_half_width_nm",
                 "value": (peak_nm - blue) if blue is not None else None, "unit": "nm"},
                {"name": "exact_series_red_half_width_nm",
                 "value": mie_red_half, "unit": "nm"},
                {"name": "quasistatic_frohlich_wavelength_nm",
                 "value": frohlich_wavelength(eps_of_lambda, n_host, lam / 1000.0),
                 "unit": "nm"},
                # The SPHERE pole at the same permittivity. Not what this engine solves; it
                # is here so that "a cylinder is not a sphere" can be a number instead of a
                # caveat, and so that the material model can be checked against the two
                # best-known published colloid resonances (about 520 nm for gold and about
                # 400 nm for silver, both in water).
                {"name": "quasistatic_sphere_frohlich_wavelength_nm",
                 "value": frohlich_wavelength(eps_of_lambda, n_host, lam / 1000.0,
                                              shape_factor=2.0),
                 "unit": "nm"},
                # A PROXY. |E|^4 is the standard electromagnetic surrogate for a SERS
                # enhancement factor, and it is not one: it omits the chemical enhancement,
                # the orientation and the surface coverage, it is evaluated at one point
                # rather than averaged over a molecular layer, and -- see the ladder -- it
                # is the one quantity here that has not converged.
                {"name": "near_field_intensity_enhancement_at_peak",
                 "value": rungs[-1]["near_field_intensity_enhancement"], "unit": "-"},
                {"name": "sers_proxy_e4_enhancement_at_peak",
                 "value": rungs[-1]["near_field_intensity_enhancement"] ** 2, "unit": "-"},
                {"name": "size_parameter_at_peak",
                 "value": 2.0 * math.pi * n_host * a_um / (peak_nm / 1000.0), "unit": "-"},
                {"name": "pixels_across_diameter_at_finest_rung",
                 "value": rungs[-1]["pixels_across_diameter"], "unit": "-"},
            ],
            "resolution_ladder": rungs,
            "material": material_name,
            "polarisation": polarisation,
            "polarisation_reference_series": ("b_n (E in the plane)" if in_plane_E
                                              else "a_n (E along the axis)"),
            "exact_series_agreement_on_resonance": {
                "max_relative": agreement, "median_relative": agreement_median,
                "scattering_max_relative": sca_agreement,
                "points_on_resonance": int(on_resonance.sum()),
            },
            "cell": {"cell_size_um": sxy, "flux_box_half_width_um": box,
                     "pml_thickness_um": dpml, "monitor_padding_um": pad,
                     "near_field_half_width_um": near_half},
            # The spectrum itself, so that a study's verifier can re-derive the peak and the
            # linewidth from the retained record instead of taking the engine's word for
            # them. The full 121-point spectrum is retained; the peak neighbourhood is also
            # carried explicitly for convenient local inspection.
            "spectrum": {
                "wavelength_nm": [float(v) for v in lam[::step]],
                "q_ext": [float(v) for v in q_ext[::step]],
                "q_sca": [float(v) for v in q_sca[::step]],
                "q_abs": [float(v) for v in q_abs[::step]],
                "exact_series_q_ext": [float(v) for v in mie_ext[::step]],
                "exact_series_q_sca": [float(v) for v in mie_sca[::step]],
                "peak_neighbourhood_wavelength_nm": [
                    float(v) for v in lam[max(0, peak_index - 3):peak_index + 4]],
                "peak_neighbourhood_q_ext": [
                    float(v) for v in q_ext[max(0, peak_index - 3):peak_index + 4]],
                "decimation": step,
            },
            "near_field": {
                "wavelength_nm": [float(v) for v in finest["near_lambda_nm"]],
                "intensity_enhancement": [float(v) for v in finest["near_enhancement"]],
                "sampled_outside_radius_factor": 1.02,
                "caveat": ("maximum of |E|^2 / |E_incident|^2 over the grid points OUTSIDE "
                           "the particle. It moved 18.4 -> 16.4 -> 24.7 across a "
                           "150/300/600 resolution ladder for silver at 60 nm and is not "
                           "converged; it is a diagnostic and must not carry a decision"),
            },
            "solver_invoked": True,
            "solver": ("meep 2-D finite-difference time domain, PML terminated, one flux "
                       "box with the empty-cell field subtracted for scattering and a "
                       "second reversed box for absorption, confronted with the exact "
                       "cylindrical-harmonic series"),
        },
    })


if __name__ == "__main__":
    guard_main(body)
