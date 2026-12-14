#!/usr/bin/env python3
"""Electromagnetics engine: the exact Aden-Kerker series for a coated (core-shell) sphere.

WHAT IS SOLVED
--------------
One concentric two-layer sphere -- core radius a of one material, shell out to radius b of
another -- in an unbounded non-absorbing host, illuminated by a plane wave. Maxwell's
equations separate in spherical vector harmonics and the scattering coefficients have a
CLOSED FORM: the Aden-Kerker coated-sphere coefficients as written in Bohren & Huffman
eq. 8.2, evaluated here on scipy's Bessel functions through

    psi_n(z) = z j_n(z) = sqrt(pi z / 2) J_{n+1/2}(z)
    chi_n(z) = -z y_n(z)
    xi_n(z)  = psi_n(z) - i chi_n(z)

with the inner-boundary constants A_n, B_n built from the core, and then

    Q_sca = (2/y^2) sum (2n+1) (|a_n|^2 + |b_n|^2)
    Q_ext = (2/y^2) Re sum (2n+1) (a_n + b_n)
    Q_abs = Q_ext - Q_sca

over a wavelength grid, where y = 2 pi n_host b / lambda. The published observable is the
wavelength of the extinction maximum, which is what a UV-vis extinction spectrum of a
colloid reads. The linewidth is published beside it as a secondary.

THIS IS A SPHERE AND `meep_lspr_cylinder` IS NOT
-------------------------------------------------
That engine solves an INFINITE CYLINDER, and its own registry entry says why it cannot be
stretched to this: the quasi-static resonance condition for a cylinder is Re(eps) =
-n_host^2, for a sphere it is Re(eps) = -2 n_host^2, so the cylinder resonance sits BLUE of
the sphere's. Measured here on the shelved Rakic permittivity in water (n = 1.333), the
sphere condition Re(eps) = -2 n_host^2 lands at 512.68 nm for gold and 405.85 nm for silver
-- the textbook colloid resonances -- and the cylinder engine's own docstring reports its
condition landing 43 nm to the blue of each. Different equation, different geometry,
different number. Nothing here is a prediction for a cylinder and nothing there is a
prediction for a sphere.

There is also no FDTD here. This engine IS the exact solution; it does not discretize
Maxwell's equations and then check itself against a series. So the reference gates cannot
be "does the solver match the closed form" -- they have to be statements the closed form
must satisfy about itself, and there are four of them, all exact:

  1. COLLAPSE TO THE HOMOGENEOUS SPHERE. With the shell material set equal to the core
     material the two-layer coefficients must reduce, term by term, to the ordinary
     one-layer Mie coefficients -- which are coded separately in `homogeneous_coeffs` and
     share no line with `coated_coeffs`. Measured on the run's own material and size at
     every wavelength of its own grid. At the default silica-core/gold-shell geometry the
     largest coefficient residual is 1.144e-16 (2.5e-17 on solid gold at 40 nm, 3.0e-16 on
     solid silver); the gate threshold is 1e-10, and it is not decoration -- see NUMERICAL
     BREAKDOWN below, where the same number reaches 0.98.
  2. THE ANGULAR INTEGRAL. Q_sca is also the integral of the phase function,
     Q_sca = (1/y^2) integral (|S1|^2 + |S2|^2) d(cos theta), with S1 and S2 summed from
     the SAME a_n, b_n through the pi_n / tau_n recursion. Gauss-Legendre with 2 n_max + 8
     nodes is exact for that integrand, so the two routes must agree to round-off; measured
     at the grid point nearest the default geometry's own peak, 3.763e-16 relative
     (2.5e-15 on solid gold at 40 nm).
  3. THE OPTICAL THEOREM. With both imaginary parts removed the particle is lossless and
     Q_ext must equal Q_sca exactly. This is the only thing that tests the SIGN convention
     of the Re sum (2n+1)(a_n + b_n) extinction term; measured 1.420e-13 over the default
     window (1.081e-13 on solid gold at 40 nm, 3.373e-14 on solid silver).
  4. THE QUASI-STATIC DIPOLE LIMIT. As the sphere shrinks the series must converge to the
     coated-sphere dipole polarisability (Bohren & Huffman eq. 5.34),

        A = [ (e2-em)(e1+2e2) + f (e1-e2)(em+2e2) ]
            / [ (e2+2em)(e1+2e2) + f (2e2-2em)(e1-e2) ],   f = (a/b)^3

     through Q_abs -> 4 y Im(A) and Q_sca -> (8/3) y^4 |A|^2. Evaluated at 2 nm diameter,
     the series peak and the dipole peak agree to 0.0231 nm at the default silica-core
     gold-shell geometry, 0.0183 nm on solid gold in water and 0.0446 nm on solid silver,
     and on resonance the whole spectrum agrees to 8.1e-4 relative at the default geometry
     (7.5e-4 on solid gold, 3.4e-3 on solid silver). Those gaps are small but they are NOT
     zero, and an earlier version of this docstring and of the registry entry said 0.000 nm
     -- against a default tolerance of 1 nm the gate has about forty-fold headroom, which
     is why a tolerance of 0.05 nm is the way to fail it on demand. When f = 0 or e1 = e2
     that A collapses to (e - em)/(e + 2em), whose pole IS the sphere Frohlich condition
     Re(eps) = -2 n_host^2, and the fifth gate checks the dipole peak against that root:
     5.0305 nm for gold in water (517.7058 against 512.6752) and 0.3612 nm for silver
     (405.4879 against 405.8491). The gold gap is not an error -- it is interband
     absorption sloping Im(eps) under the pole -- and it is why the tolerance on that gate
     is 10 nm and not 1 nm.

WHY C_ext = C_sca + C_abs IS NOT A GATE HERE, AND WHAT REPLACED IT
------------------------------------------------------------------
Because in this formulation it is an identity: Q_abs is DEFINED as Q_ext - Q_sca, there is
no independent absorption series, and a gate asserting it would be arithmetic reporting
itself as physics -- the unfailable-gate pathology this lane exists to avoid.

`absorption_efficiency_is_non_negative` was written as the failable half of it and then
REMOVED, because it turned out to be unfailable too and the measurement is on record.
Q_abs >= 0 is the Mie circle constraint Re(a_n) >= |a_n|^2; no input in this engine's
declared parameter space can express a gain medium, and the hope that a broken-down
recursion would produce a negative absorption is simply wrong -- probed on solid gold in
water at outer diameters 3000, 3400, 3600, 3800, 4000, 4400, 5000 and 6000 nm, the
breakdown produces NaN, and the minimum Q_abs at the finite points stayed between +0.42 and
+0.55 at every diameter tried. The number is published as a diagnostic and carries no
verdict.

Three gates do the work instead, and each has a named input that fails it:

  `the_series_satisfies_the_optical_theorem_when_lossless` -- the sign convention of the
      extinction sum, which nothing else can see.
  `the_layered_recursion_is_numerically_stable` -- the NaN the breakdown actually produces,
      reachable from inside the declared diameter bounds.
  `both_layer_permittivities_are_passive` -- Im(eps) >= 0 over the window. This is the one
      form of the energy statement here that is not arithmetic, and the input that fails it
      is the shelf: flipping the sign of gold's Drude damping constant in the one row of
      `_mie_coated_permittivity_rakic.csv` that carries it drives Im(eps) to -0.0541 at
      900 nm (Im(eps) = -0.0540555, on the shell, at the red end of the default window
      where the Drude term dominates) and the run comes back `contradicted` on this gate
      with the other THIRTEEN gates this engine emits on that geometry -- five envelope
      and eight numerical -- still passing, the fifteenth being
      `the_dipole_pole_sits_at_the_sphere_frohlich_condition`, which is not_applicable on
      any core-shell geometry. An earlier version of this docstring said `twelve`; the
      count above was taken from the run and not from the sentence. A gain medium is a
      perfectly well-conditioned scattering problem, so nothing numerical notices: the
      published peak moved only from 680.3584 to 680.6208 nm, 0.2624 nm, which is the
      other half of the point -- the number stayed plausible. That mutation was run on a
      scratch copy of this worker and of the shelf, never on the shipped files.

NUMERICAL BREAKDOWN, MEASURED RATHER THAN ASSUMED
-------------------------------------------------
The psi/chi formulation is not unconditionally stable: chi_n of a complex argument grows
with the imaginary part of the index times the size parameter, and the coated coefficients
subtract two such quantities. Measured on solid gold in water at 500 nm, sweeping the
outer diameter, the homogeneous-collapse residual runs

    outer diameter    500 nm   1000   1500   2000   2500   3000   3500    4000 nm
    collapse residual 1.3e-16  1.2e-16 1.6e-16 1.8e-16 2.5e-16 3.3e-16  NaN   9.8e-01

so it is exact to round-off out to size parameter y ~ 25 and then fails outright. A
lossless dielectric of the same size is still exact at y = 84, so this is the absorbing
shell and not the size. Both the NaN and the 0.98 are caught: the recursion's finiteness is
its own numerical gate, and the collapse residual is the reference gate above. The engine
returns `inconclusive` with a named gate in that regime rather than a number, and the hard
diameter bounds deliberately reach into it so the gate is exercisable.

WHERE THE INTERVAL COMES FROM
-----------------------------
The truncation ladder, as the task of a closed-form engine demands: the spectrum is
recomputed with the multipole order doubled, and the wavelength grid doubled, and the
published interval is the spread of the extinction peak across the three rungs. Both terms
are measured on the run itself and both are published:

    multipole order n_max -> 2 n_max    moves the whole spectrum by 0 at the default
                                        margin of 12, and by 2.1e-08 relative at margin 0
    wavelength grid 161 -> 321 points   moves the peak by 0.00051 nm

so the grid dominates and the ladder is the JOINT refinement rather than the multipole
term alone, which at margin 12 is identically zero and would publish a zero-width interval
as perfect convergence. The multipole term is published beside it as its own gate, with the
threshold 1e-10 that a margin of 0 fails.

The interval is then widened onto an independent determination of the same peak: a bounded
Brent maximisation of Q_ext(lambda) on the analytic series, grid-free, to 1e-10 um. At the
default geometry that reads 680.3592482 nm against the published 680.3584306, a gap of
0.00082 nm. Read honestly that gap is 3.23 times the pre-widening ladder half-width
(0.000253 nm) and the ladder does NOT bracket it; the gate
`refinement_ladder_is_a_usable_error_estimate` passes only on its other clause, that
1.2e-06 relative is below the precision the reference itself is quoted to. On a solid
40 nm gold sphere the same comparison is 526.5027561 against 526.4939217, 0.0088 nm and
5.93 ladder half-widths, again passing only on the 1.68e-05 relative clause. The gate is
failable and was made to fail, from inside the declared bounds and with nothing else
failing: `wavelength_grid_points = 41` with `wavelength_max_nm = 1200` puts the parabolic
peak at 680.2892 against the Brent 680.3592, a gap of 0.0701 nm -- 1.03e-04 relative, just
past the 1e-4 clause -- which the ladder neither brackets nor predicts from its last step,
and the run comes back `inconclusive` naming this gate alone. Coarsening the grid on the
default 400-900 nm window is NOT enough to fail it (at 41 points the gap is only 0.0052 nm,
7.6e-06 relative, and it still passes), so the failing input is the two together.
Two consequences, both stated rather than smoothed over:

  - THE PUBLISHED NUMBER IS THE COARSER OF THE TWO THIS ENGINE HOLDS. The observable is
    the parabolic interpolant of the grid maximum; the grid-free Brent maximum of the same
    analytic series is computed on every interior run and used ONLY to widen the interval.
    That is deliberate -- the ladder has to be a ladder of the thing that is published, and
    a Brent maximum has no refinement ladder of its own -- but a reader who wants the best
    estimate of the extinction maximum this engine can make should read the secondary
    `grid_free_peak_wavelength_nm`, not the observable. The widened interval covers it in
    both cases above.
  - THE LADDER UNDERSTATES THE DISTANCE TO THE GRID-FREE ANSWER BY A FACTOR OF 3 TO 6.
    The published `half_width` is the widened one and does cover it, which is why the
    interval is sound; `ladder_half_width` is retained beside it and is the number that
    does not.

WHAT THAT INTERVAL IS NOT
-------------------------
It is a DISCRETIZATION interval and it is sub-picometre. It is not the accuracy of the
answer. The model error is larger by three or four orders of magnitude and is not measured
here at all: the Rakic fit is bulk gold, and a 10 nm shell has an electron mean free path
comparable to its own thickness, so surface scattering broadens and shifts a real nanoshell
resonance by tens of nanometres. The exclusions say this in full sentences. A reader who
takes the published half-width -- 0.00066 nm at the default geometry -- as the error bar on
a nanoshell prediction has read the wrong field, and
the secondary observables are there so the right comparison can be made instead: the
dipole-limit peak, the Frohlich root, and the full spectrum are all retained.

THE SECONDARIES ARE AT THE PUBLISHED PEAK AND CARRY NO INTERVAL
---------------------------------------------------------------
`extinction_efficiency_at_peak` and its four companions are the exact series RE-EVALUATED at
the published peak wavelength, which is the parabolic interpolant of the grid maximum and
therefore lies between grid points -- 0.67 nm from the nearest one at the default geometry.
An earlier version of this engine read them out of the sampled arrays at `argmax` and
published the grid-point values under the `_at_peak` names: 9.296192 instead of 9.298175 for
Q_ext (2.1e-04 relative), 3.540093 instead of 3.548264 for Q_sca (2.3e-03) and 0.380811
instead of 0.381609 for the albedo (2.1e-03). Both columns are now in the record under
`diagnostics.peak_evaluation`, because no secondary here carries an interval and none is
gated: only the peak WAVELENGTH has a refinement ladder. A reader who needs an error bar on
Q_ext has to make one, and the two columns are the honest starting point for it.

PERMITTIVITY
------------
Shelved in `workers/_mie_coated_permittivity_rakic.csv`, the Rakic Drude-Lorentz set copied
out of the lane's own `meep/materials.py` and checked back against it to 8.6e-16 (gold) and
1.5e-15 (silver) relative over 250-2000 nm. The comment block at the top of that file
carries the source, the model and the check. `meep_lspr_cylinder` integrates the same
table, so the two engines cannot disagree about the material.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np                                                         # noqa: E402

from _wire import (emit, gate, guard_main, not_established, read_params,    # noqa: E402
                   reference_gate, refinement_uncertainty, widen_to)

ENGINE_VERSION = ("from-scratch Aden-Kerker coated-sphere series (Bohren & Huffman eq. 8.2) "
                  "on scipy Bessel functions, with the Rakic Drude-Lorentz permittivity on "
                  "the shelf; no Mie package is imported anywhere in this engine")

SHELF = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                     "_mie_coated_permittivity_rakic.csv")

# 1 eV expressed in inverse micrometres, = 1/(h c). The same constant meep's materials
# library uses, and it has to be the same one or the two tables are different materials.
EV_PER_INVERSE_UM = 1.0 / 1.23984193

MATERIAL_NAMES = {0: "gold", 1: "silver"}


# ------------------------------------------------------------------------------ the shelf
def load_shelf(path: str = SHELF) -> dict:
    """Read the Drude-Lorentz table. Plain CSV with '#' comments, so it can be diffed."""
    table: dict = {}
    with open(path, "r", encoding="utf-8") as handle:
        header = None
        for raw in handle:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            fields = line.split(",")
            if header is None:
                header = fields
                continue
            row = dict(zip(header, fields))
            name = row["material"]
            entry = table.setdefault(name, {
                "plasma_frequency_eV": float(row["plasma_frequency_eV"]),
                "valid_lambda_min_um": float(row["valid_lambda_min_um"]),
                "valid_lambda_max_um": float(row["valid_lambda_max_um"]),
                "terms": [],
            })
            entry["terms"].append((row["term_type"],
                                   float(row["strength"]),
                                   float(row["resonance_eV"]),
                                   float(row["damping_eV"])))
    if not table:
        raise ValueError(f"the permittivity shelf {path} carries no rows")
    return table


def eps_drude_lorentz(entry: dict, lam_um: float) -> complex:
    """eps(lambda) from one shelf entry, in the exp(-i omega t) convention (Im eps > 0)."""
    f = 1.0 / float(lam_um)
    fp = entry["plasma_frequency_eV"] * EV_PER_INVERSE_UM
    eps = 1.0 + 0.0j
    for kind, strength, resonance_eV, damping_eV in entry["terms"]:
        gamma = damping_eV * EV_PER_INVERSE_UM
        if kind == "drude":
            eps += -strength * fp * fp / (f * f + 1j * f * gamma)
        else:
            fr = resonance_eV * EV_PER_INVERSE_UM
            sigma = strength * fp * fp / (fr * fr)
            eps += sigma * fr * fr / (fr * fr - f * f - 1j * f * gamma)
    return eps


# -------------------------------------------------------------------- the exact solution
def _riccati(z: complex, nmax: int):
    """psi_n, psi_n', chi_n, chi_n' for n = 1..nmax at complex argument z.

    psi_n(z) = z j_n(z) = sqrt(pi z / 2) J_{n+1/2}(z) and chi_n(z) = -z y_n(z); the
    derivatives come from d/dz [z j_n(z)] = psi_{n-1}(z) - (n/z) psi_n(z), which is why
    orders 0..nmax are evaluated and then sliced rather than nmax alone.
    """
    from scipy.special import jv, yv

    z = complex(z)
    n = np.arange(1, nmax + 1)
    order = np.arange(0, nmax + 1) + 0.5
    prefactor = np.sqrt(np.pi * z / 2.0)
    psi_all = jv(order, z) * prefactor
    chi_all = -yv(order, z) * prefactor
    psi, chi = psi_all[1:], chi_all[1:]
    return psi, psi_all[:-1] - n / z * psi, chi, chi_all[:-1] - n / z * chi


def coated_coeffs(m1: complex, m2: complex, x: float, y: float, nmax: int):
    """Aden-Kerker a_n, b_n of a concentric two-layer sphere (Bohren & Huffman eq. 8.2).

    m1 = n_core / n_host, m2 = n_shell / n_host, x = 2 pi n_host a / lambda (core),
    y = 2 pi n_host b / lambda (outer). Both m with Im >= 0.
    """
    psi1, dpsi1, _, _ = _riccati(m1 * x, nmax)
    psi2x, dpsi2x, chi2x, dchi2x = _riccati(m2 * x, nmax)
    psi2y, dpsi2y, chi2y, dchi2y = _riccati(m2 * y, nmax)
    psiy, dpsiy, chiy, dchiy = _riccati(y, nmax)
    xiy, dxiy = psiy - 1j * chiy, dpsiy - 1j * dchiy

    an_inner = ((m2 * psi2x * dpsi1 - m1 * dpsi2x * psi1)
                / (m2 * chi2x * dpsi1 - m1 * dchi2x * psi1))
    bn_inner = ((m2 * psi1 * dpsi2x - m1 * psi2x * dpsi1)
                / (m2 * dchi2x * psi1 - m1 * dpsi1 * chi2x))

    a = ((psiy * (dpsi2y - an_inner * dchi2y) - m2 * dpsiy * (psi2y - an_inner * chi2y))
         / (xiy * (dpsi2y - an_inner * dchi2y) - m2 * dxiy * (psi2y - an_inner * chi2y)))
    b = ((m2 * psiy * (dpsi2y - bn_inner * dchi2y) - dpsiy * (psi2y - bn_inner * chi2y))
         / (m2 * xiy * (dpsi2y - bn_inner * dchi2y) - dxiy * (psi2y - bn_inner * chi2y)))
    return a, b


def homogeneous_coeffs(m: complex, y: float, nmax: int):
    """The ordinary one-layer Mie a_n, b_n. Written independently of `coated_coeffs` on
    purpose: it is the reference the coated recursion has to collapse onto, and a reference
    that shares its algebra with the thing it checks is not one."""
    psim, dpsim, _, _ = _riccati(m * y, nmax)
    psiy, dpsiy, chiy, dchiy = _riccati(y, nmax)
    xiy, dxiy = psiy - 1j * chiy, dpsiy - 1j * dchiy
    a = (m * psim * dpsiy - psiy * dpsim) / (m * psim * dxiy - xiy * dpsim)
    b = (psim * dpsiy - m * psiy * dpsim) / (psim * dxiy - m * xiy * dpsim)
    return a, b


def efficiencies(a, b, y: float):
    """(Q_sca, Q_ext) from the coefficient set. Q_abs is their difference, by definition."""
    weight = 2.0 * np.arange(1, len(a) + 1) + 1.0
    q_sca = (2.0 / y ** 2) * float(np.sum(weight * (np.abs(a) ** 2 + np.abs(b) ** 2)))
    q_ext = (2.0 / y ** 2) * float(np.real(np.sum(weight * (a + b))))
    return q_sca, q_ext


def q_sca_angular(a, b, y: float) -> float:
    """Q_sca as the angular integral of the phase function, an independent route.

    Q_sca = (1/y^2) integral_{-1}^{+1} (|S1|^2 + |S2|^2) d(cos theta), with S1 and S2 the
    usual amplitude functions summed from the SAME a_n, b_n through the pi_n / tau_n
    recursion. The integrand is a polynomial of degree 2 nmax in cos theta, so
    Gauss-Legendre with 2 nmax + 8 nodes is exact and the residual against the coefficient
    sum is pure round-off.
    """
    nmax = len(a)
    mu, weights = np.polynomial.legendre.leggauss(2 * nmax + 8)
    pi_prev = np.zeros_like(mu)
    pi_n = np.ones_like(mu)
    s1 = np.zeros_like(mu, dtype=complex)
    s2 = np.zeros_like(mu, dtype=complex)
    for n in range(1, nmax + 1):
        tau_n = n * mu * pi_n - (n + 1) * pi_prev
        c = (2 * n + 1) / (n * (n + 1))
        s1 += c * (a[n - 1] * pi_n + b[n - 1] * tau_n)
        s2 += c * (a[n - 1] * tau_n + b[n - 1] * pi_n)
        pi_next = ((2 * n + 1) * mu * pi_n - (n + 1) * pi_prev) / n
        pi_prev, pi_n = pi_n, pi_next
    return float(np.sum(weights * (np.abs(s1) ** 2 + np.abs(s2) ** 2)) / y ** 2)


def at_wavelength(eps_core, eps_shell, n_host, a_um, b_um, lam_um, margin):
    """(Q_sca, Q_ext, Q_abs, nmax) of the exact series at ONE wavelength, on or off grid.

    The published peak is the parabolic interpolant of the grid maximum, so it lands
    BETWEEN grid points -- 0.66 nm from the nearest one at the default geometry. Reading the
    efficiencies out of the sampled arrays at `argmax` and publishing them as
    `*_at_peak` was wrong by 2.1e-04 relative on Q_ext, 2.3e-03 on Q_sca and 2.1e-03 on the
    albedo, and unlike the peak wavelength those secondaries carry no interval, so nothing
    in the record flagged it. The series is closed form, so the honest fix is to evaluate it
    at the wavelength that is actually published rather than to rename the fields.
    """
    q_sca, q_ext, orders = spectrum(eps_core, eps_shell, n_host, a_um, b_um,
                                    [lam_um], margin)
    return float(q_sca[0]), float(q_ext[0]), float(q_ext[0] - q_sca[0]), orders[0]


def series_order(y: float, margin: float) -> int:
    """Wiscombe's sphere criterion plus a margin. Checked, not assumed: the engine
    recomputes the whole spectrum at 2 * nmax and gates on the difference."""
    return max(1, int(round(y + 4.0 * y ** (1.0 / 3.0) + margin)))


def spectrum(eps_core, eps_shell, n_host, a_um, b_um, lam_um, margin,
             order_scale=1.0):
    """The exact coated series over a wavelength grid, at the caller's own permittivities."""
    q_sca, q_ext, orders = [], [], []
    for lam in lam_um:
        y = 2.0 * math.pi * n_host * b_um / lam
        x = 2.0 * math.pi * n_host * a_um / lam
        m1 = np.sqrt(complex(eps_core(lam))) / n_host
        m2 = np.sqrt(complex(eps_shell(lam))) / n_host
        nmax = max(1, int(round(series_order(y, margin) * order_scale)))
        a, b = coated_coeffs(m1, m2, x, y, nmax)
        s, e = efficiencies(a, b, y)
        q_sca.append(s)
        q_ext.append(e)
        orders.append(nmax)
    return np.array(q_sca), np.array(q_ext), orders


# ------------------------------------------------------------------ the quasi-static limit
def dipole_factor(eps_core, eps_shell, eps_host, volume_fraction) -> complex:
    """The coated-sphere dipole factor A = alpha / (4 pi b^3), Bohren & Huffman eq. 5.34.

    `volume_fraction` is f = (a/b)^3. At f = 0, or with eps_core == eps_shell, this reduces
    to (eps - eps_host)/(eps + 2 eps_host), whose pole is the sphere Frohlich condition
    Re(eps) = -2 eps_host -- which is -2 n_host^2 and NOT the -n_host^2 of an infinite
    cylinder.
    """
    e1, e2, em, f = eps_core, eps_shell, eps_host, volume_fraction
    numerator = (e2 - em) * (e1 + 2.0 * e2) + f * (e1 - e2) * (em + 2.0 * e2)
    denominator = (e2 + 2.0 * em) * (e1 + 2.0 * e2) + f * (2.0 * e2 - 2.0 * em) * (e1 - e2)
    return numerator / denominator


def dipole_efficiencies(factor: complex, y: float):
    """(Q_sca, Q_ext) of a dipolar sphere: Q_sca = (8/3) y^4 |A|^2, Q_abs = 4 y Im(A)."""
    q_sca = (8.0 / 3.0) * y ** 4 * abs(factor) ** 2
    return q_sca, 4.0 * y * factor.imag + q_sca


def frohlich_wavelength(eps_of_lambda, n_host, lam_um):
    """Root of Re(eps) = -2 n_host^2: the quasi-static SPHERE pole.

    Two n_host^2, not one. An infinite cylinder's condition is Re(eps) = -n_host^2 and sits
    to the blue of this; `meep_lspr_cylinder` publishes both for exactly that reason.
    """
    target = -2.0 * n_host ** 2
    previous_lam = previous = None
    for lam in lam_um:
        value = complex(eps_of_lambda(lam)).real - target
        if previous is not None and previous * value < 0.0:
            return 1000.0 * (previous_lam
                             + (lam - previous_lam) * (-previous) / (value - previous))
        previous_lam, previous = lam, value
    return None


# ------------------------------------------------------------------------ small utilities
def parabolic_peak(xs, ys):
    """Interpolated maximum of a sampled curve. Returns (x_peak, y_peak, index)."""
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
    vertex = -b / (2.0 * a)
    if not (min(x0, x2) <= vertex <= max(x0, x2)):
        return x1, y1, i
    return float(vertex), float(y1), i


def half_widths(lam_nm, y):
    """(blue_half_max_nm, red_half_max_nm) of the peak, by linear interpolation.

    Either side is None when the curve does not fall to half its maximum before the edge of
    the scan window. For gold the BLUE side is normally absent: the interband absorption
    edge holds the extinction up all the way into the ultraviolet, so a two-sided FWHM does
    not exist for a gold particle in a visible window and an engine reporting one would be
    reporting the window.
    """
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
            # the abscissa pair must be matched to it element by element; writing
            # [lam[j], lam[j+1]] here runs the interpolation backwards inside the bin.
            red = float(np.interp(half, [y[j + 1], y[j]], [lam_nm[j + 1], lam_nm[j]]))
            break
    return blue, red


def count_interior_maxima(y, floor_fraction=0.25) -> int:
    """Local maxima of a sampled curve that reach `floor_fraction` of the global maximum.

    More than one means "the" resonance is not a single number: a sphere past the dipolar
    size range shows a quadrupole shoulder, and publishing the taller of two peaks as the
    resonance position hides the other one.
    """
    peak = float(np.max(y))
    if not math.isfinite(peak) or peak <= 0.0:
        return 0
    count = 0
    for i in range(1, len(y) - 1):
        if y[i] > y[i - 1] and y[i] >= y[i + 1] and y[i] >= floor_fraction * peak:
            count += 1
    return count


def body() -> None:                                       # noqa: C901 - one linear recipe
    from scipy.optimize import minimize_scalar

    p = read_params()
    shelf = load_shelf()

    core_code = int(round(p["core_material_code"]))
    shell_code = int(round(p["shell_material_code"]))
    core_index = float(p["core_index"])
    shell_index = float(p["shell_index"])
    core_diameter_nm = float(p["core_diameter_nm"])
    shell_thickness_nm = float(p["shell_thickness_nm"])
    n_host = float(p["host_refractive_index"])
    lam_min_nm = float(p["wavelength_min_nm"])
    lam_max_nm = float(p["wavelength_max_nm"])
    grid_points = int(round(p["wavelength_grid_points"]))
    margin = float(p["multipole_order_margin"])
    qs_diameter_nm = float(p["quasistatic_reference_diameter_nm"])
    dipole_tol_nm = float(p["dipole_limit_tolerance_nm"])
    frohlich_tol_nm = float(p["frohlich_tolerance_nm"])
    collapse_tol = float(p["homogeneous_collapse_tolerance"])
    optical_theorem_tol = float(p["optical_theorem_tolerance"])
    multipole_tol = float(p["multipole_convergence_tolerance"])
    ladder_tol_nm = float(p["ladder_convergence_tolerance_nm"])

    a_um = 0.5 * core_diameter_nm / 1000.0
    b_um = a_um + shell_thickness_nm / 1000.0
    homogeneous = (shell_thickness_nm <= 0.0) or (
        core_code == shell_code
        and (core_code in MATERIAL_NAMES or abs(core_index - shell_index) == 0.0))

    def material(code, index):
        if code in MATERIAL_NAMES:
            entry = shelf[MATERIAL_NAMES[code]]
            name = (f"{MATERIAL_NAMES[code]} (Rakic Drude-Lorentz, "
                    f"workers/_mie_coated_permittivity_rakic.csv)")
            return (lambda lam, e=entry: eps_drude_lorentz(e, lam)), name, entry
        value = complex(index * index, 0.0)
        return ((lambda lam, v=value: v),
                f"lossless non-dispersive medium, index {index:g}", None)

    eps_core, core_name, core_entry = material(core_code, core_index)
    if shell_thickness_nm <= 0.0:
        # A zero-thickness shell is the same sphere as its core; carrying the shell
        # material into the recursion at x == y would evaluate a boundary that is not there.
        eps_shell, shell_name, shell_entry = eps_core, f"{core_name} (no shell)", core_entry
    else:
        eps_shell, shell_name, shell_entry = material(shell_code, shell_index)

    geometry = (f"core diameter {core_diameter_nm:g} nm of {core_name}, shell "
                f"{shell_thickness_nm:g} nm of {shell_name}, outer diameter "
                f"{2000.0 * b_um:g} nm, host index {n_host:g}")

    def abstain(gates, note, diagnostics=None):
        emit({
            "ok": True,
            "engine_version": ENGINE_VERSION,
            "observable": {"name": "extinction_peak_wavelength_nm", "value": None,
                           "unit": "nm", "uncertainty": not_established(note)},
            "gates": gates,
            "diagnostics": dict({"solver_invoked": False, "geometry": geometry,
                                 "solver": "exact Aden-Kerker series (not evaluated)"},
                                **(diagnostics or {})),
        })

    # ------------------------------------------------------- envelope, before any series
    window_gate = gate(
        "scan_window_is_ordered_and_broad_enough", "envelope",
        lam_max_nm > lam_min_nm * 1.05,
        f"the window is [{lam_min_nm:g}, {lam_max_nm:g}] nm across {grid_points} points. A "
        f"resonance position and a linewidth cannot be read off a window narrower than 5 % "
        f"of its own centre: the maximum would be within a grid step of an edge whatever "
        f"the physics is")
    if window_gate["status"] != "passed":
        abstain([window_gate],
                "the series was not evaluated, so there is nothing to bound")
        return

    used_entries = [e for e in (core_entry, shell_entry) if e is not None]
    if used_entries:
        lo_um = max(e["valid_lambda_min_um"] for e in used_entries)
        hi_um = min(e["valid_lambda_max_um"] for e in used_entries)
        covered = (lam_min_nm >= 1000.0 * lo_um - 1e-9
                   and lam_max_nm <= 1000.0 * hi_um + 1e-9)
        dispersion_gate = gate(
            "dispersion_model_covers_the_shelved_fit_support", "envelope", covered,
            f"the shelved Drude-Lorentz fits in use are supported over "
            f"[{1000.0 * lo_um:.2f}, {1000.0 * hi_um:.2f}] nm and the requested window is "
            f"[{lam_min_nm:g}, {lam_max_nm:g}] nm. Outside the fit the six-term sum still "
            f"returns a permittivity, and it is an extrapolation: the series would be the "
            f"exact solution for a material that does not exist")
    else:
        dispersion_gate = gate(
            "dispersion_model_covers_the_shelved_fit_support", "envelope", True,
            "neither layer uses the shelved Drude-Lorentz table -- both are lossless "
            "non-dispersive media whose permittivity is a caller-supplied constant -- so "
            "there is no fit support to fall outside of", applicable=False)
    if dispersion_gate["status"] == "failed":
        abstain([window_gate, dispersion_gate],
                "the series was not evaluated, so there is nothing to bound",
                {"shelved_fit_support_nm": [1000.0 * lo_um, 1000.0 * hi_um]})
        return

    # ----------------------------------------------------------------- the ladder rungs
    # Rung 0 is the caller's grid at the caller's multipole order; rung 1 doubles the
    # wavelength grid, rung 2 also doubles the multipole order. The two refinements are
    # separated so each term can be reported on its own, and joined in one ladder because
    # the multipole term alone is identically zero at the default margin and a zero-width
    # interval reads as perfect convergence.
    rungs = []
    ladder, labels = [], []
    finest = None
    for n_grid, order_scale in ((grid_points, 1.0),
                                (2 * grid_points - 1, 1.0),
                                (2 * grid_points - 1, 2.0)):
        lam_um = np.linspace(lam_min_nm / 1000.0, lam_max_nm / 1000.0, n_grid)
        q_sca, q_ext, orders = spectrum(eps_core, eps_shell, n_host, a_um, b_um, lam_um,
                                        margin, order_scale=order_scale)
        if not (np.all(np.isfinite(q_ext)) and np.all(np.isfinite(q_sca))):
            abstain([
                window_gate, dispersion_gate,
                gate("the_layered_recursion_is_numerically_stable", "numerical", False,
                     f"the Aden-Kerker recursion returned a non-finite efficiency at "
                     f"{int(np.sum(~np.isfinite(q_ext)))} of {n_grid} wavelengths at "
                     f"multipole order scale {order_scale:g}. chi_n of a complex argument "
                     f"grows with Im(m) times the size parameter and the coated "
                     f"coefficients subtract two such quantities; measured on solid gold "
                     f"in water this formulation is exact to 3e-16 out to size parameter "
                     f"y = 25 and fails outright by y = 29. The outer size parameter here "
                     f"reaches "
                     f"{2.0 * math.pi * n_host * b_um / (lam_min_nm / 1000.0):.2f}. This "
                     f"is a numerical limit of the formulation, not a statement about the "
                     f"particle"),
            ], "the series did not evaluate to finite numbers on this geometry",
                {"solver_invoked": True, "geometry": geometry,
                 "outer_size_parameter_max":
                     2.0 * math.pi * n_host * b_um / (lam_min_nm / 1000.0)})
            return
        peak_nm, _, index = parabolic_peak(1000.0 * lam_um, q_ext)
        rungs.append({
            "wavelength_grid_points": n_grid,
            "multipole_order_scale": order_scale,
            "multipole_order_at_short_edge": orders[0],
            "multipole_order_at_long_edge": orders[-1],
            "extinction_peak_wavelength_nm": peak_nm,
            "extinction_efficiency_at_peak": float(q_ext[index]),
            "peak_is_at_a_window_edge": index in (0, len(lam_um) - 1),
            "minimum_absorption_efficiency": float(np.min(q_ext - q_sca)),
        })
        ladder.append(peak_nm)
        labels.append(f"grid {n_grid} points, multipole order {order_scale:g}x")
        finest = {"lam_um": lam_um, "q_sca": q_sca, "q_ext": q_ext, "orders": orders}

    # The multipole term on its own, at the same grid: rung 2 against rung 1.
    lam_um = np.linspace(lam_min_nm / 1000.0, lam_max_nm / 1000.0, 2 * grid_points - 1)
    q_sca_1x, q_ext_1x, orders_1x = spectrum(eps_core, eps_shell, n_host, a_um, b_um,
                                             lam_um, margin, order_scale=1.0)
    q_sca_2x, q_ext_2x, _ = spectrum(eps_core, eps_shell, n_host, a_um, b_um, lam_um,
                                     margin, order_scale=2.0)
    multipole_drift = float(np.max(np.abs(q_ext_2x - q_ext_1x)
                                   / np.maximum(np.abs(q_ext_1x), 1e-300)))
    grid_drift_nm = abs(ladder[1] - ladder[0])

    lam_nm = 1000.0 * finest["lam_um"]
    q_sca, q_ext = finest["q_sca"], finest["q_ext"]
    q_abs = q_ext - q_sca
    peak_nm, _, peak_index = parabolic_peak(lam_nm, q_ext)
    blue, red = half_widths(lam_nm, q_ext)
    step_nm = float(np.min(np.diff(lam_nm)))
    interior = peak_index not in (0, len(lam_nm) - 1)
    edge_margin_nm = min(peak_nm - lam_nm[0], lam_nm[-1] - peak_nm)

    # ----------------------------------------------- reference 1: the homogeneous collapse
    # On the run's own material, size and wavelength grid, so this is a live numerical
    # health check and not a fixture.
    collapse = 0.0
    for lam in finest["lam_um"][:: max(1, len(finest["lam_um"]) // 24)]:
        y = 2.0 * math.pi * n_host * b_um / lam
        m2 = np.sqrt(complex(eps_shell(lam))) / n_host
        nmax = series_order(y, margin)
        ac, bc = coated_coeffs(m2, m2, 0.5 * y, y, nmax)
        ah, bh = homogeneous_coeffs(m2, y, nmax)
        residual = max(float(np.max(np.abs(ac - ah))), float(np.max(np.abs(bc - bh))))
        # A NaN residual is a total breakdown, not a small one, and max() against NaN is
        # order dependent -- every comparison with NaN is False -- so it is promoted to
        # infinity rather than allowed to vanish from the maximum.
        if not math.isfinite(residual):
            residual = float("inf")
        collapse = max(collapse, residual)

    # ---------------------------------------- reference 2: Q_sca as an angular integral
    lam_peak_um = float(finest["lam_um"][peak_index])
    y_peak = 2.0 * math.pi * n_host * b_um / lam_peak_um
    x_peak = 2.0 * math.pi * n_host * a_um / lam_peak_um
    nmax_peak = series_order(y_peak, margin)
    a_peak, b_peak = coated_coeffs(np.sqrt(complex(eps_core(lam_peak_um))) / n_host,
                                   np.sqrt(complex(eps_shell(lam_peak_um))) / n_host,
                                   x_peak, y_peak, nmax_peak)
    q_sca_series = efficiencies(a_peak, b_peak, y_peak)[0]
    q_sca_integral = q_sca_angular(a_peak, b_peak, y_peak)
    angular_residual = abs(q_sca_integral - q_sca_series) / max(abs(q_sca_series), 1e-300)

    # -------------------------------------- reference 3: the lossless optical theorem
    coarse = finest["lam_um"][:: max(1, len(finest["lam_um"]) // 12)]
    lossless_sca, lossless_ext, _ = spectrum(
        lambda lam: complex(abs(complex(eps_core(lam)).real), 0.0),
        lambda lam: complex(abs(complex(eps_shell(lam)).real), 0.0),
        n_host, a_um, b_um, coarse, margin)
    optical_theorem_residual = float(np.max(np.abs(lossless_ext - lossless_sca)
                                            / np.maximum(np.abs(lossless_sca), 1e-300)))

    # ------------------------------------------ reference 4: the quasi-static dipole limit
    scale = (qs_diameter_nm / (2000.0 * b_um)) if b_um > 0 else 1.0
    a_small, b_small = a_um * scale, b_um * scale
    fraction = (a_um / b_um) ** 3 if b_um > 0 else 0.0
    eps_host = complex(n_host * n_host, 0.0)
    qs_series_sca, qs_series_ext, _ = spectrum(eps_core, eps_shell, n_host,
                                               a_small, b_small, finest["lam_um"], margin)
    qs_dipole = []
    for lam in finest["lam_um"]:
        y_small = 2.0 * math.pi * n_host * b_small / lam
        factor = dipole_factor(complex(eps_core(lam)), complex(eps_shell(lam)),
                               eps_host, fraction)
        qs_dipole.append(dipole_efficiencies(factor, y_small)[1])
    qs_dipole = np.array(qs_dipole)
    qs_series_peak, _, _ = parabolic_peak(lam_nm, qs_series_ext)
    qs_dipole_peak, _, qs_dipole_index = parabolic_peak(lam_nm, qs_dipole)
    dipole_peak_gap_nm = abs(qs_series_peak - qs_dipole_peak)
    on_dipole = qs_dipole >= 0.5 * float(np.max(qs_dipole))
    dipole_shape_residual = (float(np.max(np.abs(qs_series_ext[on_dipole]
                                                 - qs_dipole[on_dipole])
                                          / np.maximum(qs_dipole[on_dipole], 1e-300)))
                             if on_dipole.any() else float("inf"))

    # ---------------------------- reference 5: the Frohlich root of the same dipole factor
    frohlich_nm = frohlich_wavelength(eps_shell, n_host, finest["lam_um"])
    frohlich_gap_nm = (abs(qs_dipole_peak - frohlich_nm)
                       if frohlich_nm is not None else None)

    # --------------------------------- the grid-free peak: the interval's outside estimate
    root_peak_nm = None
    if interior:
        def negative_q_ext(lam):
            y = 2.0 * math.pi * n_host * b_um / lam
            x = 2.0 * math.pi * n_host * a_um / lam
            a, b = coated_coeffs(np.sqrt(complex(eps_core(lam))) / n_host,
                                 np.sqrt(complex(eps_shell(lam))) / n_host,
                                 x, y, series_order(y, margin))
            return -efficiencies(a, b, y)[1]

        bracket = (float(finest["lam_um"][peak_index - 1]),
                   float(finest["lam_um"][peak_index + 1]))
        found = minimize_scalar(negative_q_ext, bounds=bracket, method="bounded",
                                options={"xatol": 1e-10})
        if found.success and math.isfinite(found.x):
            root_peak_nm = 1000.0 * float(found.x)

    if not interior:
        abstain([
            window_gate, dispersion_gate,
            gate("the_layered_recursion_is_numerically_stable", "numerical", True,
                 f"every efficiency on every rung is finite; the largest outer size "
                 f"parameter reached is "
                 f"{2.0 * math.pi * n_host * b_um / (lam_min_nm / 1000.0):.2f}"),
            {"name": "resonance_is_interior_to_the_scan_window", "kind": "envelope",
             "status": "failed",
             "detail": (f"the extinction maximum of the exact series sits at the window "
                        f"edge, {peak_nm:.2f} nm in [{lam_nm[0]:.2f}, {lam_nm[-1]:.2f}] "
                        f"nm. An extremum at an edge is a property of the window, not of "
                        f"the particle. For a small gold sphere in a low-index host this "
                        f"is the normal outcome: interband absorption damps the dipolar "
                        f"pole and the extinction rises monotonically into the "
                        f"ultraviolet. The quasi-static sphere Frohlich root of the shell "
                        f"material is "
                        + (f"{frohlich_nm:.2f} nm" if frohlich_nm is not None
                           else "outside this window") + ", which is where to look")},
        ], "the extinction maximum is at a window edge, so there is no resonance position "
           "to attach an interval to",
            {"solver_invoked": True, "geometry": geometry,
             "edge_peak_wavelength_nm": peak_nm,
             "quasistatic_sphere_frohlich_wavelength_nm": frohlich_nm,
             "ladder": rungs})
        return

    value = peak_nm
    uncertainty = refinement_uncertainty(ladder, labels,
                                         "extinction peak wavelength", value=value)
    widen_to(uncertainty, root_peak_nm)

    # Passivity of the MATERIAL, which is the one form of the energy-conservation statement
    # that is not arithmetic here. See `energy_conservation_note` in the diagnostics.
    min_imaginary_eps = float("inf")
    min_imaginary_eps_where = ""
    for label, eps_of in (("core", eps_core), ("shell", eps_shell)):
        values = np.array([complex(eps_of(lam)).imag for lam in finest["lam_um"]])
        worst = float(np.min(values))
        if worst < min_imaginary_eps:
            min_imaginary_eps = worst
            min_imaginary_eps_where = (
                f"the {label} reaches Im(eps) = {worst:+.6g} at "
                f"{lam_nm[int(np.argmin(values))]:.2f} nm")

    # The efficiencies AT THE PUBLISHED PEAK, evaluated there instead of read off the
    # nearest grid point. See `at_wavelength`.
    peak_um = peak_nm / 1000.0
    peak_sca, peak_ext, peak_abs, peak_order = at_wavelength(
        eps_core, eps_shell, n_host, a_um, b_um, peak_um, margin)
    peak_albedo = (peak_sca / peak_ext) if peak_ext != 0 else None
    y_at_peak = 2.0 * math.pi * n_host * b_um / peak_um

    maxima = count_interior_maxima(q_ext)
    red_half = (red - peak_nm) if red is not None else None
    blue_half = (peak_nm - blue) if blue is not None else None
    linewidth_nm = (2.0 * red_half) if red_half is not None else None

    gates = [
        window_gate,
        dispersion_gate,
        gate("the_layered_recursion_is_numerically_stable", "numerical", True,
             f"every efficiency on all three rungs is finite. The largest outer size "
             f"parameter reached is "
             f"{2.0 * math.pi * n_host * b_um / (lam_min_nm / 1000.0):.2f}; measured on "
             f"solid gold in water this formulation is exact to 3e-16 out to y = 25 and "
             f"returns NaN by y = 29, so this gate is the guard on that and is reachable "
             f"from inside the declared diameter bounds"),
        gate("resonance_is_interior_to_the_scan_window", "envelope",
             edge_margin_nm >= 2.0 * step_nm,
             f"the extinction maximum is at {peak_nm:.4f} nm, {edge_margin_nm:.2f} nm from "
             f"the nearer edge of [{lam_nm[0]:.2f}, {lam_nm[-1]:.2f}] nm, against a grid "
             f"step of {step_nm:.3f} nm. A maximum within a step or two of an edge is a "
             f"property of the window"),
        {"name": "extinction_linewidth_is_contained_in_the_scan_window",
         "kind": "envelope",
         "status": "passed" if red_half is not None else "failed",
         "detail": (
             (f"the long-wavelength side falls to half the peak at {red:.2f} nm, "
              f"{red_half:.2f} nm from the maximum" if red_half is not None else
              "the long-wavelength side never falls to half the peak inside the window, so "
              "no linewidth can be measured and any figure of merit built on one would be "
              "measuring the window edge")
             + (f"; the short-wavelength side falls to half at {blue:.2f} nm "
                f"({blue_half:.2f} nm from the maximum), so a two-sided FWHM exists"
                if blue is not None else
                "; the short-wavelength side does NOT fall to half inside the window, "
                "which for gold is the interband absorption edge rather than a truncation "
                "error, so the published linewidth is twice the long-wavelength half "
                "width and is labelled as such"))},
        gate("the_published_maximum_is_the_only_one_in_the_window", "envelope",
             maxima <= 1,
             f"{maxima} local maxima of Q_ext reach a quarter of the global maximum inside "
             f"[{lam_nm[0]:.2f}, {lam_nm[-1]:.2f}] nm. Past the dipolar size range a "
             f"sphere grows a quadrupole shoulder and 'the' resonance stops being one "
             f"number; the outer size parameter at the peak is "
             f"{2.0 * math.pi * n_host * b_um / lam_peak_um:.3f}"),
        gate("both_layer_permittivities_are_passive", "physical",
             min_imaginary_eps >= 0.0,
             f"the smallest Im(eps) over the window is {min_imaginary_eps:+.6g}: "
             f"{min_imaginary_eps_where}. In the exp(-i omega t) convention a passive "
             f"material has Im(eps) >= 0 and a negative value is a GAIN medium, for which "
             f"every cross section here is meaningless and Q_abs = Q_ext - Q_sca goes "
             f"negative. The failure this guards is a sign error or a replaced row in "
             f"`_mie_coated_permittivity_rakic.csv`, which a shelf is meant to invite: "
             f"flipping the sign of gold's Drude damping constant in that file drives "
             f"Im(eps) to -0.0541 at 900 nm and returns `contradicted` here while every "
             f"numerical and envelope gate in this list still passes, because a gain "
             f"medium is a perfectly well-conditioned scattering problem and the peak it "
             f"reports (680.6208 nm against 680.3584) stays plausible"),
        gate("the_coated_recursion_collapses_to_the_homogeneous_sphere_series",
             "numerical", collapse <= collapse_tol,
             f"with the shell material also filling the core, the two-layer coefficients "
             f"must reduce term by term to the one-layer Mie coefficients, which are coded "
             f"separately in `homogeneous_coeffs`. Largest |a_n| or |b_n| residual over 24 "
             f"wavelengths of this run's own grid at this run's own material and size: "
             f"{collapse:.3g}, against a tolerance of {collapse_tol:.3g}. Measured on "
             f"solid gold in water at 500 nm this residual is 1.3e-16 at outer diameter "
             f"500 nm and 9.8e-01 at 4000 nm, so the gate is a live numerical health "
             f"check and not a fixture"),
        gate("the_scattering_sum_agrees_with_the_angular_integral", "numerical",
             angular_residual <= 1e-9,
             f"Q_sca from the coefficient sum {q_sca_series:.12g} against Q_sca from "
             f"Gauss-Legendre integration of |S1|^2 + |S2|^2 over cos theta with "
             f"{2 * nmax_peak + 8} nodes, {q_sca_integral:.12g}: relative residual "
             f"{angular_residual:.3g}. The integrand is a polynomial of degree 2 n_max in "
             f"cos theta so the quadrature is exact, which makes this a check on the "
             f"pi_n / tau_n recursion and the (2n+1)/(n(n+1)) weights rather than on the "
             f"quadrature"),
        gate("the_series_satisfies_the_optical_theorem_when_lossless", "numerical",
             optical_theorem_residual <= optical_theorem_tol,
             f"with both imaginary parts removed the particle is lossless and Q_ext must "
             f"equal Q_sca exactly; the largest relative residual over the window is "
             f"{optical_theorem_residual:.3g} against a tolerance of "
             f"{optical_theorem_tol:.3g}. This is the only test of the SIGN convention of "
             f"the Re sum (2n+1)(a_n + b_n) extinction term, because a lossy particle "
             f"offers no independent handle on Q_abs"),
        gate("the_series_is_converged_in_multipole_order", "numerical",
             multipole_drift <= multipole_tol,
             f"recomputing the whole spectrum at twice the multipole order moves it by at "
             f"most {multipole_drift:.3g} relative, against a tolerance of "
             f"{multipole_tol:.3g}. The order is Wiscombe's sphere criterion "
             f"y + 4 y^(1/3) plus a margin of {margin:g}, running "
             f"{finest['orders'][0]}-{finest['orders'][-1]} terms across this window. "
             f"Measured on a 400 nm gold sphere in water the drift is 2.1e-08 at margin 0, "
             f"1.3e-11 at margin 2 and 0 at margin 12, so a margin of 0 fails this gate"),
        gate("the_small_sphere_limit_reproduces_the_dipole_closed_form", "numerical",
             dipole_peak_gap_nm <= dipole_tol_nm,
             f"shrinking this geometry to {qs_diameter_nm:g} nm outer diameter at fixed "
             f"core fraction {fraction:.6g}, the exact series peaks at "
             f"{qs_series_peak:.4f} nm and the coated-sphere dipole closed form "
             f"(Bohren & Huffman eq. 5.34, Q_abs = 4 y Im A, Q_sca = (8/3) y^4 |A|^2) "
             f"peaks at {qs_dipole_peak:.4f} nm, a gap of {dipole_peak_gap_nm:.4f} nm "
             f"against a tolerance of {dipole_tol_nm:g} nm. On resonance the two spectra "
             f"agree to {dipole_shape_residual:.3g} relative. This is the exact asymptote "
             f"of the series, not a fit. The gap is small but it is not zero: measured "
             f"0.0231 nm at the default silica-core gold-shell geometry, 0.0183 nm on "
             f"solid gold and 0.0446 nm on solid silver, so a tolerance of 0.02 nm fails "
             f"this gate at the default geometry and one of 0.01 nm fails it on all "
             f"three"),
        gate("the_dipole_pole_sits_at_the_sphere_frohlich_condition", "numerical",
             (frohlich_gap_nm is not None) and frohlich_gap_nm <= frohlich_tol_nm,
             (f"the dipole peak {qs_dipole_peak:.4f} nm against the root of "
              f"Re(eps) = -2 n_host^2 = {-2.0 * n_host ** 2:.4f} at "
              + (f"{frohlich_nm:.4f} nm, a gap of {frohlich_gap_nm:.4f} nm against a "
                 f"tolerance of {frohlich_tol_nm:g} nm" if frohlich_nm is not None else
                 "no root inside this window")
              + ". TWO n_host^2: an infinite cylinder's condition is Re(eps) = -n_host^2 "
                "and sits to the blue of this. The gap is not an error but interband loss "
                "sloping Im(eps) under the pole, and it is why the tolerance is 10 nm: "
                "measured on the shelved table in water on a solid 40 nm sphere it is "
                "5.0305 nm for gold (517.7058 against 512.6752) and 0.3612 nm for silver "
                "(405.4879 against 405.8491)"),
             applicable=homogeneous and frohlich_nm is not None),
        gate("the_grid_and_order_ladder_converged", "numerical",
             (max(ladder) - min(ladder)) <= ladder_tol_nm,
             f"extinction peak wavelength across the ladder: "
             f"{[f'{v:.5f}' for v in ladder]} nm at {labels}. The grid term alone is "
             f"{grid_drift_nm:.5f} nm and the multipole term alone is "
             f"{abs(ladder[2] - ladder[1]):.5f} nm, against a tolerance of "
             f"{ladder_tol_nm:g} nm"),
        reference_gate("refinement_ladder_is_a_usable_error_estimate",
                       uncertainty, root_peak_nm,
                       "grid-free Brent maximum of the same analytic series", value=value),
    ]

    emit({
        "ok": True,
        "engine_version": ENGINE_VERSION,
        "observable": {
            "name": "extinction_peak_wavelength_nm",
            "value": value,
            "unit": "nm",
            "uncertainty": uncertainty,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                # All five are the exact series evaluated AT the published peak
                # wavelength, not the sampled array read at `argmax`; the grid-maximum
                # values are kept beside them in `peak_evaluation` below.
                {"name": "extinction_efficiency_at_peak",
                 "value": peak_ext, "unit": "-"},
                {"name": "scattering_efficiency_at_peak",
                 "value": peak_sca, "unit": "-"},
                {"name": "absorption_efficiency_at_peak",
                 "value": peak_abs, "unit": "-"},
                {"name": "scattering_albedo_at_peak",
                 "value": peak_albedo, "unit": "-"},
                {"name": "extinction_cross_section_at_peak_nm2",
                 "value": peak_ext * math.pi * (1000.0 * b_um) ** 2,
                 "unit": "nm^2"},
                {"name": "extinction_linewidth_nm", "value": linewidth_nm, "unit": "nm"},
                {"name": "extinction_red_half_width_nm", "value": red_half, "unit": "nm"},
                {"name": "extinction_blue_half_width_nm", "value": blue_half, "unit": "nm"},
                # Not what this engine solves, and published so that "a sphere is not a
                # cylinder" and "a nanoshell is not a solid sphere" are numbers rather than
                # caveats. The Frohlich root is the -2 n_host^2 sphere condition.
                {"name": "quasistatic_sphere_frohlich_wavelength_nm",
                 "value": frohlich_nm, "unit": "nm"},
                {"name": "dipole_limit_peak_wavelength_nm",
                 "value": qs_dipole_peak, "unit": "nm"},
                {"name": "grid_free_peak_wavelength_nm",
                 "value": root_peak_nm, "unit": "nm"},
                {"name": "outer_size_parameter_at_peak",
                 "value": y_at_peak, "unit": "-"},
                {"name": "shell_thickness_to_outer_radius_ratio",
                 "value": (1.0 - a_um / b_um) if b_um > 0 else None, "unit": "-"},
                {"name": "core_volume_fraction", "value": fraction, "unit": "-"},
                {"name": "multipole_order_at_peak",
                 "value": float(peak_order), "unit": "-"},
            ],
            # The two evaluations of the same quantities, so a reader can see the size of
            # the difference rather than take it on trust. The `*_at_peak` secondaries are
            # the first column; an earlier version of this engine published the second
            # column under those names.
            "peak_evaluation": {
                "published_peak_wavelength_nm": peak_nm,
                "nearest_grid_wavelength_nm": 1000.0 * lam_peak_um,
                "distance_from_the_nearest_grid_point_nm":
                    abs(peak_nm - 1000.0 * lam_peak_um),
                "at_the_published_peak": {
                    "q_ext": peak_ext, "q_sca": peak_sca, "q_abs": peak_abs,
                    "albedo": peak_albedo,
                },
                "at_the_grid_maximum": {
                    "q_ext": float(q_ext[peak_index]), "q_sca": float(q_sca[peak_index]),
                    "q_abs": float(q_abs[peak_index]),
                    "albedo": (float(q_sca[peak_index] / q_ext[peak_index])
                               if q_ext[peak_index] != 0 else None),
                },
                "relative_difference": {
                    "q_ext": abs(peak_ext - float(q_ext[peak_index]))
                             / max(abs(peak_ext), 1e-300),
                    "q_sca": abs(peak_sca - float(q_sca[peak_index]))
                             / max(abs(peak_sca), 1e-300),
                    "q_abs": abs(peak_abs - float(q_abs[peak_index]))
                             / max(abs(peak_abs), 1e-300),
                },
                "note": ("the published peak is the parabolic interpolant of the grid "
                         "maximum, so it lies between grid points and the efficiencies "
                         "there are NOT the sampled values at argmax. The `*_at_peak` "
                         "secondaries are the exact series re-evaluated at the published "
                         "wavelength; no gate constrains them and none is published with "
                         "an interval, so the two columns are given side by side"),
            },
            "ladder": rungs,
            "ladder_terms": {
                "wavelength_grid_shift_nm": grid_drift_nm,
                "multipole_order_shift_nm": abs(ladder[2] - ladder[1]),
                "multipole_relative_spectrum_drift": multipole_drift,
                "note": ("the published interval is the JOINT grid-and-order refinement. "
                         "The multipole term alone is zero at the default margin, and a "
                         "zero-width interval reads as perfect convergence rather than as "
                         "a knob that had no effect"),
            },
            "reference_checks": {
                "homogeneous_collapse_max_coefficient_residual": collapse,
                "angular_integral_relative_residual": angular_residual,
                "lossless_optical_theorem_relative_residual": optical_theorem_residual,
                "dipole_limit_peak_gap_nm": dipole_peak_gap_nm,
                "dipole_limit_on_resonance_relative_residual": dipole_shape_residual,
                "frohlich_gap_nm": frohlich_gap_nm,
                "minimum_absorption_efficiency": float(np.min(q_abs)),
                "energy_conservation_note": (
                    "C_ext = C_sca + C_abs holds to exactly zero here because Q_abs is "
                    "DEFINED as Q_ext - Q_sca; there is no independent absorption series, "
                    "so a gate asserting the identity would be arithmetic reporting itself "
                    "as physics. `minimum_absorption_efficiency` above is published as a "
                    "diagnostic and NOT as a gate for the same reason, and the reason is "
                    "measured rather than argued: Q_abs >= 0 is the Mie circle constraint "
                    "Re(a_n) >= |a_n|^2, no input in this engine's declared parameter space "
                    "can express a gain medium, and in the regime where the recursion does "
                    "break down it was probed at outer diameters 3000-6000 nm and returned "
                    "NaN rather than a negative absorption -- minimum Q_abs stayed between "
                    "+0.42 and +0.55 at every diameter tried. An unfailable gate inflates "
                    "the passed count without testing anything. What does the work instead "
                    "is `the_series_satisfies_the_optical_theorem_when_lossless` for the "
                    "sign convention, `both_layer_permittivities_are_passive` for the "
                    "material, and `the_layered_recursion_is_numerically_stable` for the "
                    "NaN that the breakdown actually produces"),
                "minimum_imaginary_permittivity": min_imaginary_eps,
            },
            "geometry": geometry,
            "geometry_is_effectively_homogeneous": homogeneous,
            "permittivity_shelf": os.path.basename(SHELF),
            "permittivity_at_peak": {
                "wavelength_nm": peak_nm,
                "core": [complex(eps_core(peak_um)).real,
                         complex(eps_core(peak_um)).imag],
                "shell": [complex(eps_shell(peak_um)).real,
                          complex(eps_shell(peak_um)).imag],
                "host": [eps_host.real, eps_host.imag],
            },
            # The FULL spectrum, not a decimated one: a study's verifier has to be able to
            # re-derive the peak and the linewidth from the record instead of reading the
            # engine's own scalars back.
            "spectrum": {
                "wavelength_nm": [float(v) for v in lam_nm],
                "q_ext": [float(v) for v in q_ext],
                "q_sca": [float(v) for v in q_sca],
                "q_abs": [float(v) for v in q_abs],
                "dipole_limit_q_ext_at_reference_diameter":
                    [float(v) for v in qs_dipole],
                "series_q_ext_at_reference_diameter":
                    [float(v) for v in qs_series_ext],
                "reference_diameter_nm": qs_diameter_nm,
                "decimation": 1,
            },
            "solver_invoked": True,
            "solver": ("exact Aden-Kerker coated-sphere series on scipy Bessel functions, "
                       "with an independently coded homogeneous-sphere series, an angular "
                       "integral of the phase function, a lossless optical-theorem check "
                       "and the quasi-static dipole closed form as its references"),
        },
    })


if __name__ == "__main__":
    guard_main(body)
