#!/usr/bin/env python3
"""The impedance a two-electrode cell with an oxide layer actually reads at one frequency,
and which of the circuit elements behind it a spectrum could have determined.

WHY THIS ENGINE EXISTS
----------------------
`pyimpspec_eis` is the lane's only impedance engine and it is a single Randles arc:
Rs + Rct||CPE with an optional Warburg tail, evaluated once, screened, returned. Its own
registry exclusion says what it is -- "Synthetic spectrum from a declared circuit; no
measured electrode" -- and it has no second time constant, no coverage parameter and no
statement about which of its five elements a measurement could have recovered. Its declared
interpreter (`pyimpspec` environment) no longer exists on this
machine and `pyimpspec` is importable in no interpreter here, so its Kramers-Kronig leg
cannot be run at all.

A passivated electrode is not a single arc. An oxide film contributes its own R||C at
kilohertz, the faradaic interface contributes R_ct||CPE at hertz, and the two are nested in
series behind the electrolyte resistance. If the film is broken over a fraction of the area,
the bare fraction shorts the film locally and a second, parallel, faster path opens. That is
three time constants and a coverage fraction, and it is the standard defective-coating
topology. None of it is `pyimpspec_eis`.

Everything here is complex arithmetic over a logarithmic frequency sweep, written from
scratch on numpy. That is a provenance improvement over the library it replaces, not a
compromise: the Kramers-Kronig screen below is a linear least-squares fit to a basis of
RC elements whose poles are all in the left half plane by construction, which is the
Boukamp linear test, and it is forty lines of numpy that can be read.

WHAT THE CIRCUIT IS
-------------------
    Z(w) = R_s + [ Y_bare(w) + Y_covered(w) ]^-1

    y_far(w)  = 1/R_ct + Q (jw)^alpha            faradaic interface, full-area elements
    y_ox(w)   = 1/R_ox + jw C_ox                 oxide film, full-area elements
    Y_bare    = f * y_far                        the bare fraction: no film in its way
    Y_covered = (1 - f) * y_ox y_far / (y_ox + y_far)   film in series with the interface

Resistances scale as 1/area and capacitances as area, which is why the area fraction enters
as a multiplier on the admittances and nowhere else. At f = 1 the covered branch is open and
the whole thing collapses to R_s + R_ct/(1 + R_ct Q (jw)^alpha), a single Randles arc with a
CPE -- which is the first reference gate, and it is a test of the general algebra's limit
rather than a restatement of it, because the two expressions are coded independently.
Measured on the default sweep, 106 points from 0.01 Hz to 100 kHz, the worst relative
deviation between them is 3.3926e-16.

THE PRIMARY IS WHAT A MEASUREMENT READS, NOT A FITTED ELEMENT
------------------------------------------------------------
`real_impedance_at_declared_frequency_ohm` is Re Z at one caller-declared frequency. That is
deliberately the least interesting-sounding choice available and it is the only defensible
one: it is a single number a lock-in amplifier returns, it is analytic in the inputs, and it
is invariant to every convention in this file.

An element value would not be, and the identifiability analysis in this engine exists to say
so with numbers rather than as a caveat. Measured on the default parameter set at a declared
1 % relative noise, from the Jacobian of the spectrum with respect to the seven
log-parameters, the relative standard errors are

    cpe_exponent            0.00524      series_resistance_ohm          0.00859
    oxide_resistance_ohm    0.0846       charge_transfer_resistance     0.364
    bare_area_fraction      0.633        double_layer_cpe_magnitude     0.636
    oxide_capacitance_F     1.33

so three elements are determined -- R_s, the oxide resistance and the CPE exponent alpha --
and four are not: R_ct, Q, f and the film capacitance, the last of them not even to within
its own value. The reason is structural and the correlation matrix shows it: Q and f
correlate at -1.0000 to four decimals, because the bare branch's admittance is f*Q*(jw)^alpha
and no spectrum can separate a product; R_ct against Q and R_ct against f follow at -0.9844
and +0.9839. The Jacobian's condition number is 8224 across singular values spanning 56.5
down to 0.00687.

Publishing a fitted R_ct as this engine's observable would therefore put the least defensible
quantity in the record in its headline. The standard errors and the full correlation matrix
are published as diagnostics, one named secondary per element, so a reader can check the
ranking instead of believing this paragraph.

WHERE THE INTERVAL COMES FROM, AND WHY IT IS NOT A DISCRETIZATION LADDER
------------------------------------------------------------------------
The primary is evaluated in closed form AT the declared frequency. Sweep density cannot move
it: a points-per-decade ladder on it is constant to the last bit by construction, and
publishing that as a discretization interval would report a converged-to-machine-precision
solver as though it had an error bar, which is a fabrication in the flattering direction.
`pyimpspec_eis` reached the same conclusion and answered it with `not_established`.

What is actually uncertain about Re Z at that frequency is the ELEMENT VALUES it was computed
from, and the identifiability analysis says which of them a spectrum could not have pinned
down. So the published interval is a `sensitivity_interval`: every element the analysis
measures as NOT identifiable at the declared noise level is perturbed, one at a time, by the
caller's declared relative tolerance, the whole spectrum is recomputed, and the interval is
the envelope of Re Z at the declared frequency across those recomputations. The set is
chosen by the measurement (the SVD), not by hand; the width is a measured derivative times a
declared input tolerance; and the element that dominates it is named in the basis. Measured
on the defaults: Re Z(1 Hz) = 29516.1508 ohm, the interval is [29076.29, 29968.54] ohm, a
half-width of 446.12 ohm or 1.511 % of the value, and the dominant element is the bare-area
fraction f, whose 5 % tolerance alone moves the 1 Hz real impedance by 452.38 ohm.

That the published interval IS that envelope and not a number chosen to look like one is itself
gated, by `the_published_interval_is_the_measured_excursion_envelope`: the envelope is
recomputed from the recorded excursions, and the dominant element's two excursions are
re-evaluated through `declared_point_closed_form`, which shares no code with the numpy loop that
produced them. Before that gate existed, a flat `primary +/- 1.5 %` band substituted for the
measured envelope passed every gate in this engine.

A discretization ladder IS run and IS published, but on a different quantity: the DC real
impedance, approached along a ladder of frequencies stepping down from f_min, which has an
exact closed form to confront -- R_s + [f/R_ct + (1-f)/(R_ox + R_ct)]^-1 -- and is reported
as a secondary carrying that ladder's own interval.

WHAT WOULD MAKE THIS WRONG, AND IS THEREFORE GATED
---------------------------------------------------
  - a sign or factor error in the nested admittance algebra, which would look like a
    perfectly ordinary spectrum: caught by the f = 1 collapse against the independently
    coded single-Randles closed form, and by the DC limit against the parallel-conductance
    closed form;
  - AN ERROR IN THE THREE LINES THAT EXTRACT THE PUBLISHED NUMBER, which is a separate failure
    from an error in the algebra and was ungated until an independent review found it: caught by
    `declared_point_closed_form`, a scalar-cmath evaluation at the declared frequency that takes
    hertz in and applies its own 2*pi, and that adds the covered branch as the series impedance
    Z_ox + Z_far rather than as the admittance product y_ox*y_far/(y_ox+y_far), so it shares no
    code path with `impedance`. Measured agreement on the defaults: 1.23e-16 relative, the same
    1.2e-16 the reviewer's own independent cmath re-derivation reached. A second, weaker gate
    asks that the published number lie on the SWEPT spectrum at the declared frequency, because
    every screen in this engine is evaluated on that spectrum;
  - a non-causal or non-passive parameter set dressed up as a circuit. A negative resistance
    in parallel with a capacitance puts a pole in the RIGHT half plane, so no sum of decaying
    exponentials reproduces it and the Kramers-Kronig screen must reject it. That is not a
    claim taken on trust here: `non_passive_control = 1` flips the sign of R_ct and the
    screen's worst residual goes from 0.000516 % to 3.983 % on the otherwise identical
    default sweep, against a 1 % tolerance. The 3.983 % does not fall with a bigger basis --
    18.81 % at 8 RC elements, 4.59 % at 16, 3.98 % at 20 and back to 4.09 % at 60, and
    unchanged at 40 points per decade -- so it is a causality violation and not a shortage of
    basis functions. WORTH KNOWING, AND THE REASON THIS SCREEN IS HERE AT ALL: on that same
    control the passivity gate and the non-inductive gate both PASS. A 2 % bare-area fraction
    hides the negative resistance well enough that min Re Z stays positive and Im Z stays
    non-positive across the whole window, so Kramers-Kronig is the only screen in this engine
    that catches it. THE 1 % TOLERANCE'S OWN SENSITIVITY FLOOR IS NOW MAPPED, and an earlier
    version of this file caveated that it was not: across every reachable non-causal
    configuration -- non_passive_control = 1 crossed with bare_area_fraction 0, 0.005, 0.01,
    0.02, 0.05, 0.1, 0.2, 0.5 and |R_ct| 20, 100, 500, 2200, 1e4, 1e5, 1e6 ohm -- the MINIMUM
    worst residual is 3.11 % and all 15 fail at >= 3.1x the tolerance, while passive spectra at
    4, 5, 6, 7, 8, 10, 15, 60 and 300 points per decade never exceed 0.0015 %, 1900x under. No
    milder non-passivity is reachable through any exposed knob and there is no false-failure
    region, so the 1 % default sits in a real gap rather than at a guess;
  - a CODING error in the electrolyte block. The Bazant-Thornton-Ajdari characteristic RC time
    tau_c = lambda_D L / D is recovered from the two-electrode series combination R_bulk * C_dl
    with the conductivity taken from Nernst-Einstein. Measured agreement on the defaults: 0.0
    relative (tau_c = 3.002365e-04 s both ways), tolerance 1e-6. AN EARLIER VERSION OF THIS
    DOCSTRING CLAIMED THAT THREE MUTATIONS FAILING THIS GATE WAS "HOW IT IS KNOWN NOT TO BE AN
    IDENTITY", AND THAT WAS WRONG. It IS an identity: Nernst-Einstein
    sigma = 2 n z^2 e^2 D/(k_B T) and Debye-Huckel lambda_D^2 = eps k_B T/(2 z^2 e^2 n)
    together give sigma = eps D/lambda_D^2 exactly, so R_bulk*C_dl = L eps/(sigma lambda_D)
    collapses to lambda_D L / D algebraically, and an independent review measured <= 3.3e-16
    over six randomised electrolytes with concentration, permittivity, diffusivity,
    temperature, valence, area and gap all varied. What the three mutations -- dropping the 2
    inside the Debye length, replacing tau_c by the Debye time, dropping the two-electrode
    series-capacitance factor -- actually demonstrate is that the gate is a working
    CODE-MUTATION SENTINEL, which is why it is kept, not that it constrains any physical
    constant. It constrains none, and the registry fragment now carries an exclusion naming
    what a plausible error in the electrolyte block is worth in the published observable:
    exactly zero, because no electrolyte quantity enters the spectrum at all;
  - a frequency window in which the declared circuit has nothing to resolve, so the spectrum
    is a flat line that would fit almost any element values: refused, with the fraction of
    the DC-to-high-frequency real span the window actually covers reported as the number;
  - a double layer as thick as the cell, where a lumped R_s in series with a lumped C_dl is
    not a description of anything. At 1 uM and a 10 nm gap the measured lambda_D/L is 30.4
    and the Bazant-Thornton-Ajdari ordering is inverted outright -- tau_D = 5.77e-05 s,
    tau_c = 1.90e-06 s, tau_L = 6.25e-08 s -- so there is no separation of scales left for a
    circuit to lump.

WHAT THE MUTATION BATTERY ACTUALLY COVERS, AND WHAT IT DID NOT
--------------------------------------------------------------
An earlier version of this docstring opened this section with "EVERY GATE HERE WAS CONFIRMED TO
BITE BY MUTATION, NOT BY READING." THAT SENTENCE WAS FALSE AND IS REMOVED. An independent
review found two gaps the battery had never probed, and a claim of complete coverage is worse
than no claim, because it is what a later reader trusts instead of re-running the mutations.

Confirmed to bite, each injected into a copy of this file and caught by a named gate on the
otherwise unchanged reference case: putting the bare-area weight on the wrong branch, wiring
the oxide in parallel instead of in series, applying the CPE exponent to omega instead of to
(j omega), offsetting the DC closed form by 1 %, moving the Kramers-Kronig basis poles into the
right half plane, and the three electrolyte mutations named above. The Jacobian normalisation
bug recorded in `normalised_spectrum` was found the same way. An independent reviewer
reproduced seven independent gate failures with no exceptions and correct verdict mapping.

NOT covered until this revision, both found by that review:
  - THE EXTRACTION OF THE PUBLISHED NUMBER. Every reference gate confronted the spectrum or the
    electrolyte block; none confronted the number in the observable field. Reading the spectrum
    at f_declared instead of at 2*pi*f_declared published 30766.212117717223 ohm, and
    multiplying the extracted real part by 1.05 published 30991.958 ohm, each with all 17
    worker gates and all 51 lane gates green and verdict `supported`. Closed by
    `declared_point_closed_form` and the two gates
    `the_published_primary_matches_the_independent_point_closed_form` and
    `the_published_primary_lies_on_the_screened_spectrum`.
  - THE PUBLISHED INTERVAL. Replacing the measured envelope with a flat
    `primary +/- 1.5 %` band was caught by nothing, because
    `the_sensitivity_interval_is_not_degenerate` only ever asked whether the width was
    positive, so no mutation of the interval could make it bite. Looking for a case that would
    make it bite turned up something worse: `half_width > 0` is not merely weak, it is
    UNFALSIFIABLE, through a coupling nobody designed. A perturbation that is a no-op belongs to
    an element with an exactly zero Jacobian column, so `np.linalg.pinv` gives that element
    variance exactly 0 and ranks it the MOST identifiable of the seven, which keeps it out of
    the perturbed set -- measured, relative standard error exactly 0.0 for bare_area_fraction at
    f = 0 and for oxide_capacitance_F at f = 1. NO GATE IS DELETED HERE. That gate keeps its
    name and its number and is now emitted `not_applicable` instead of `passed`, because a
    predicate no input can break must not be counted as evidence; its half_width > 0 condition
    survives as one of the three conjuncts of the new
    `the_published_interval_is_the_measured_excursion_envelope`, which recomputes the envelope
    from the recorded excursions, re-evaluates the dominant one through the independent scalar
    route, and was demonstrated failing on the fabricated 1.5 % band.

ONE MORE THING A READER SHOULD NOT BE MISLED ABOUT: the lane's own generic per-parameter
envelope gates (`bare_area_fraction_within_physical_domain`,
`charge_transfer_resistance_ohm_within_physical_domain`, and one per declared parameter) fire
BEFORE this worker is invoked, so an out-of-domain value is refused by the lane with no worker
call at all. The worker's own `bare_area_fraction_is_a_fraction` and
`element_values_are_physically_signed` do fire correctly, and were verified to, but only on a
direct call to this file or for parameter COMBINATIONS the lane's per-parameter bounds admit.
An earlier report credited the worker's gates with refusals the lane had already made.

WHAT THIS IS NOT
----------------
FORWARD ONLY. This engine does not fit a measured or digitised spectrum, and the reason is
structural rather than a shortage of arithmetic: intake of a measured spectrum needs an
`impedance_spectrum` artifact kind with a real content schema in `src/artifacts.py`
(strictly decreasing frequencies, no duplicates, a declared noise model, and the
sign convention of the imaginary part, which is the field that silently ruins an impedance
import), and the fitted result would carry a `fit_interval` rather than the
`sensitivity_interval` published here. That edit is recorded as the follow-on in the registry
fragment's SHARED_FILE_EDITS and is not made here.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np                                                         # noqa: E402

from _wire import (emit, gate, guard_main, not_established, read_params,    # noqa: E402
                   reference_gate, refinement_uncertainty, widen_to)

ENGINE_VERSION = ("from-scratch nested-equivalent-circuit EIS (numpy complex arithmetic) "
                  "with a Boukamp linear Kramers-Kronig screen and an SVD identifiability "
                  "analysis; no impedance library is imported anywhere in this engine")

# CODATA 2018. Written out rather than imported from scipy.constants so that the
# Bazant-Thornton-Ajdari identity below is a check on this file and not on a package.
ELEMENTARY_CHARGE_C = 1.602176634e-19
BOLTZMANN_J_PER_K = 1.380649e-23
VACUUM_PERMITTIVITY_F_PER_M = 8.8541878128e-12
AVOGADRO_PER_MOL = 6.02214076e23

# The Kramers-Kronig basis sizes tried. The screen asks whether ANY Kramers-Kronig-compliant
# model reproduces the spectrum, so a single basis size is the wrong question: too few RC
# elements and a perfectly causal CPE-depressed arc fails for want of basis functions. The
# best fit over the ladder is what decides, exactly as the pyimpspec-based engine did.
KK_BASIS_SIZES = (8, 12, 16, 20, 25, 30, 40, 50, 60)

# Rungs of the DC-limit ladder, stepping DOWN in frequency from f_min.
DC_LADDER_RUNGS = 4

# Central-difference step for the identifiability Jacobian, multiplicative on every
# parameter so that every column is a derivative with respect to a LOG parameter and the
# resulting standard errors are relative. 1e-4 sits well above the 1e-8 where cancellation
# starts to show in double precision and well below where the third derivative matters.
JACOBIAN_RELATIVE_STEP = 1e-4

# The element names the identifiability analysis ranks, in the order their columns appear.
ELEMENT_NAMES = ("series_resistance_ohm", "oxide_resistance_ohm", "oxide_capacitance_F",
                 "charge_transfer_resistance_ohm", "double_layer_cpe_magnitude_S_s_alpha",
                 "cpe_exponent", "bare_area_fraction")


def impedance(omega, rs, rox, cox, rct, q, alpha, frac):
    """The nested stack's impedance at each angular frequency in `omega`.

    Admittances, not impedances, because the area fraction enters as a multiplier on an
    admittance and because the f -> 0 and f -> 1 limits are then finite instead of being
    divisions by zero. `frac` = 1 opens the covered branch and leaves the single Randles
    arc; `frac` = 0 opens the bare branch and leaves the full nested stack.

    R_ox = 0 AND R_ct = 0 ARE REFUSED, by `element_values_are_physically_signed` below and
    by a hard lower bound of 1e-9 ohm in the registry fragment, and this admittance form is
    the reason. A zero resistance is a SHORT, that is an infinite admittance. The earlier
    version of this function mapped 1/R to 0.0 when R == 0, which is an OPEN -- the exact
    opposite -- on an input the fragment declared admissible with a hard lower bound of 0.0.
    Measured: at R_ox = 0 the nested ladder returned 110011.999 ohm against
    `dc_closed_form`'s correct 2212 ohm, a factor of 50, and the run was rescued only
    because the DC reference gate then failed. The fallback is deleted rather than corrected
    because the product-over-sum covered branch below evaluates inf * z / inf = nan for a
    genuine short, so there is no honest value to return here; refusing the input in an
    envelope gate is the correct place to handle it, and a bare ZeroDivisionError from a
    direct call (which `guard_main` turns into an inconclusive record) is still better than
    a number wrong by 50x. The short limits this circuit really has are reached through
    `frac`, not through a zero resistance: frac = 1 opens the covered branch, frac = 0 the
    bare one.
    """
    omega = np.asarray(omega, dtype=float)
    y_far = 1.0 / rct + q * (1j * omega) ** alpha
    y_ox = 1.0 / rox + 1j * omega * cox
    y_bare = frac * y_far
    denom = y_ox + y_far
    with np.errstate(divide="ignore", invalid="ignore"):
        y_cov = np.where(np.abs(denom) > 0.0, (1.0 - frac) * y_ox * y_far / denom, 0.0)
        total = y_bare + y_cov
        return rs + np.where(np.abs(total) > 0.0, 1.0 / total, np.inf)


def single_randles_closed_form(omega, rs, rct, q, alpha):
    """R_s + R_ct/(1 + R_ct Q (jw)^alpha): the f = 1 limit, coded independently.

    This is not `impedance` with an argument changed. It is the textbook expression for one
    charge-transfer resistance in parallel with one constant-phase element, written out, so
    that comparing the two confronts the nested algebra with something rather than with
    itself.
    """
    omega = np.asarray(omega, dtype=float)
    return rs + rct / (1.0 + rct * q * (1j * omega) ** alpha)


def declared_point_closed_form(f_hz, rs, rox, cox, rct, q, alpha, frac):
    """Z at ONE frequency in Hz, by scalar `cmath`, written in the IMPEDANCE form.

    This is the independent route for the published headline number, and it is independent in
    three ways that matter, because the defect it exists to catch is in the EXTRACTION of that
    number rather than in the circuit algebra:

      - it takes the frequency in HERTZ and does its own 2*pi conversion, so reading the
        spectrum at f instead of at omega = 2*pi*f cannot cancel between the two sides;
      - it adds the covered branch as a SERIES OF IMPEDANCES, Z_ox + Z_far, where `impedance`
        multiplies admittances and divides by their sum, y_ox*y_far/(y_ox+y_far). Same
        topology, different algebra;
      - it is `cmath` on python scalars with no numpy array, no `np.where` and no `errstate`,
        so it shares no code path with `impedance` at all.

    Measured against `impedance` on the default parameter set at 1 Hz: 1.23e-16 relative,
    which is double-precision rounding, and it is the same 1.2e-16 an independent reviewer's
    own pure-cmath re-derivation reached.
    """
    jw = 1j * (2.0 * math.pi * float(f_hz))
    z_far = 1.0 / (1.0 / rct + q * jw ** alpha)
    z_ox = 1.0 / (1.0 / rox + jw * cox)
    admittance = frac / z_far + (1.0 - frac) / (z_ox + z_far)
    return rs + 1.0 / admittance


def dc_closed_form(rs, rox, rct, frac):
    """Re Z(w -> 0) in closed form: the capacitors are open, the resistors are a network.

    The bare fraction sees R_ct/f; the covered fraction sees (R_ox + R_ct)/(1 - f); the two
    are in parallel behind R_s.
    """
    conductance = 0.0
    if frac > 0.0 and rct != 0.0:
        conductance += frac / rct
    if frac < 1.0 and (rox + rct) != 0.0:
        conductance += (1.0 - frac) / (rox + rct)
    if conductance == 0.0:
        return float("inf")
    return rs + 1.0 / conductance


def kramers_kronig_screen(freqs, z, basis_sizes=KK_BASIS_SIZES):
    """Boukamp's linear Kramers-Kronig test, written out.

    A spectrum is Kramers-Kronig consistent when SOME causal model reproduces it. Fit

        Z_fit(w) = R_0 + jwL - j/(wC) + sum_k R_k / (1 + jw tau_k)

    with tau_k fixed and log-spaced across the measured range, so every unknown enters
    linearly and one least-squares solve gives the best fit. Every basis function has its
    pole at s = -1/tau_k, in the LEFT half plane, for any real R_k of either sign -- so the
    whole model family is causal by construction and a large residual is a statement about
    the data, not about the optimiser. That is the entire content of the test and it is why
    a negative resistance in parallel with a capacitance, whose pole is in the RIGHT half
    plane, cannot be fitted however many basis functions are allowed.

    Modulus weighting: each equation is divided by |Z| at that frequency, so a 1 % error at
    100 ohm and a 1 % error at 100 kohm count the same. Residuals are returned in percent of
    |Z|.
    """
    freqs = np.asarray(freqs, dtype=float)
    z = np.asarray(z, dtype=complex)
    omega = 2.0 * math.pi * freqs
    modulus = np.abs(z)
    if not np.all(np.isfinite(modulus)) or np.any(modulus <= 0.0):
        return float("inf"), None, {}
    best = (float("inf"), None, None)
    tried = {}
    for m in basis_sizes:
        # Three linear unknowns (R_0, L, 1/C) plus m RC elements; the fit needs more
        # equations than unknowns, and there are two equations (real, imaginary) per point.
        if m + 3 > 2 * len(freqs) - 2:
            continue
        tau = np.geomspace(1.0 / omega[-1], 1.0 / omega[0], m)
        basis = 1.0 / (1.0 + 1j * np.outer(omega, tau))          # (n, m)
        design = np.zeros((2 * len(freqs), m + 3))
        design[0::2, 0] = 1.0                                     # R_0, real part
        design[1::2, 1] = omega                                   # jwL, imaginary part
        design[1::2, 2] = -1.0 / omega                            # -j/(wC), imaginary part
        design[0::2, 3:] = basis.real
        design[1::2, 3:] = basis.imag
        rhs = np.empty(2 * len(freqs))
        rhs[0::2] = z.real
        rhs[1::2] = z.imag
        weight = np.repeat(1.0 / modulus, 2)
        solution, *_ = np.linalg.lstsq(design * weight[:, None], rhs * weight, rcond=None)
        residual = (design @ solution - rhs) / np.repeat(modulus, 2)
        worst = float(np.max(np.abs(residual)) * 100.0)
        tried[m] = worst
        if worst < best[0]:
            best = (worst, m, residual)
    worst, m, residual = best
    return worst, m, {"basis_sizes_tried": tried, "best_basis_size": m,
                      "worst_real_residual_percent":
                          (float(np.max(np.abs(residual[0::2])) * 100.0)
                           if residual is not None else None),
                      "worst_imaginary_residual_percent":
                          (float(np.max(np.abs(residual[1::2])) * 100.0)
                           if residual is not None else None)}


def normalised_spectrum(theta, omega, modulus):
    """[Re Z, Im Z] divided by the NOMINAL |Z| at each frequency.

    `modulus` is fixed at the unperturbed parameters on purpose, and this is the one place
    in the file where getting it wrong is silent. Dividing the perturbed real and imaginary
    parts by their OWN modulus leaves the unit vector (cos phi, sin phi), which contains the
    phase and nothing else -- every derivative of |Z| disappears from the Jacobian. Measured,
    that version produced a smallest singular value of 3.97e-10 against a largest of 16.4, a
    condition number of 4.1e10 that is an artefact of the normalisation and not a property of
    the circuit, and it declared six of the seven elements unidentifiable. Normalising by the
    fixed nominal modulus is what "a relative measurement error at each frequency" means.
    """
    z = impedance(omega, *theta)
    return np.concatenate([z.real / modulus, z.imag / modulus])


def identifiability(theta, omega, noise):
    """Relative standard errors and correlations of the seven elements, from the Jacobian.

    Every column is a derivative with respect to log(parameter), taken by central
    differences with a multiplicative step, so `standard_errors` are RELATIVE and directly
    comparable between a resistance in ohms and a dimensionless exponent. The covariance is
    noise^2 (J^T J)^-1 with the pseudo-inverse, because a parameter with no effect on the
    spectrum -- R_ox at f = 1, for instance -- gives an exactly singular normal matrix and
    the honest answer for it is "not determined at all", not an exception.
    """
    h = JACOBIAN_RELATIVE_STEP
    dlog = math.log((1.0 + h) / (1.0 - h))
    modulus = np.abs(impedance(omega, *theta))
    columns = []
    for i in range(len(theta)):
        up = list(theta)
        down = list(theta)
        up[i] = theta[i] * (1.0 + h)
        down[i] = theta[i] * (1.0 - h)
        columns.append((normalised_spectrum(up, omega, modulus)
                        - normalised_spectrum(down, omega, modulus)) / dlog)
    jac = np.column_stack(columns)
    normal = jac.T @ jac
    singular = np.linalg.svd(jac, compute_uv=False)
    covariance = (noise ** 2) * np.linalg.pinv(normal)
    variances = np.clip(np.diag(covariance), 0.0, None)
    errors = np.sqrt(variances)
    with np.errstate(divide="ignore", invalid="ignore"):
        scale = np.where(errors > 0.0, errors, np.nan)
        correlation = covariance / np.outer(scale, scale)
    condition = (float(singular[0] / singular[-1]) if singular[-1] > 0.0
                 else float("inf"))
    return errors, correlation, singular, condition


def _refuse(gates, note, diagnostics=None):
    """A refusal is an ordinary successful answer carrying a named gate, not an exception."""
    payload = {"solver_invoked": False, "refusal": note}
    payload.update(diagnostics or {})
    emit({
        "ok": True,
        "engine_version": ENGINE_VERSION,
        "observable": {
            "name": "real_impedance_at_declared_frequency_ohm",
            "value": None,
            "unit": "ohm",
            "uncertainty": not_established(
                "the spectrum was not evaluated, so there is nothing to bound"),
        },
        "gates": gates,
        "diagnostics": payload,
    })


def body() -> None:                                    # noqa: C901 - one linear recipe
    p = read_params()

    rs = float(p["series_resistance_ohm"])
    rox = float(p["oxide_resistance_ohm"])
    cox = float(p["oxide_capacitance_F"])
    rct = float(p["charge_transfer_resistance_ohm"])
    q = float(p["double_layer_cpe_magnitude_S_s_alpha"])
    alpha = float(p["cpe_exponent"])
    frac = float(p["bare_area_fraction"])
    fmin = float(p["frequency_min_Hz"])
    fmax = float(p["frequency_max_Hz"])
    ppd = float(p["points_per_decade"])
    f_declared = float(p["declared_frequency_Hz"])
    kk_tolerance = float(p["kramers_kronig_residual_tolerance_percent"])
    collapse_tolerance = float(p["single_randles_collapse_tolerance_relative"])
    declared_point_tolerance = float(p["declared_point_agreement_tolerance_relative"])
    rc_tolerance = float(p["rc_time_identity_tolerance_relative"])
    concentration = float(p["electrolyte_concentration_mol_per_L"])
    valence = float(p["ion_valence"])
    eps_r = float(p["relative_permittivity"])
    diffusivity = float(p["ion_diffusivity_m2_per_s"])
    half_gap = float(p["cell_half_gap_m"])
    area_cm2 = float(p["electrode_area_cm2"])
    temperature = float(p["temperature_K"])
    noise = float(p["assumed_relative_noise"])
    id_threshold = float(p["identifiability_threshold_relative"])
    element_tolerance = float(p["element_tolerance_relative"])
    min_dispersion = float(p["minimum_resolved_dispersion_fraction"])
    debye_ratio_max = float(p["debye_length_to_gap_ratio_max"])
    rc_agreement_factor = float(p["series_resistance_agreement_factor"])
    control = float(p.get("non_passive_control", 0.0)) >= 0.5
    ladder_decades = float(p["dc_ladder_decades_per_rung"])

    # ---------------------------------------------------------- envelope, before any algebra
    envelope = []
    declared = {"series_resistance_ohm": rs, "oxide_resistance_ohm": rox,
                "oxide_capacitance_F": cox, "charge_transfer_resistance_ohm": rct,
                "double_layer_cpe_magnitude_S_s_alpha": q}
    negative = {k: v for k, v in declared.items() if v < 0.0}
    alpha_ok = 0.0 < alpha <= 1.0
    # R_ox = 0 and R_ct = 0 are SHORTS, and the admittance form in `impedance` cannot carry
    # a short: see that function's docstring for the factor of 50 the old `1/R -> 0.0`
    # fallback published on exactly these two inputs, which the fragment's old hard lower
    # bound of 0.0 declared admissible. They are refused here rather than clamped, because a
    # shorted film and a shorted interface are different circuits from the one this engine
    # models and the f -> 1 limit is how a short is reached in this topology.
    shorted = {k: declared[k] for k in ("oxide_resistance_ohm",
                                        "charge_transfer_resistance_ohm")
               if declared[k] == 0.0}
    signs_ok = (not negative) and alpha_ok and (not shorted)
    envelope.append(gate(
        "element_values_are_physically_signed", "envelope",
        signs_ok,
        (f"R_s = {rs:g} ohm, R_ox = {rox:g} ohm, C_ox = {cox:g} F, R_ct = {rct:g} ohm, "
         f"Q = {q:g} S s^alpha, alpha = {alpha:g}")
        + ("" if signs_ok else
           f"; a passive element cannot be negative, a CPE exponent must lie in (0, 1], and "
           f"R_ox and R_ct must be strictly positive because zero is a short and this "
           f"engine's admittance form represents only finite leakage and finite charge "
           f"transfer. Offending: {sorted(negative) if negative else []}"
           f"{'' if alpha_ok else ' plus cpe_exponent'}"
           f"{(' plus shorted ' + str(sorted(shorted))) if shorted else ''}. "
           f"A negative resistance is not a "
           f"parameter error to be clamped away: it moves a pole into the right half plane "
           f"and makes the spectrum non-causal, which is a different object from the one "
           f"this engine models. Use non_passive_control = 1 if a non-causal control is "
           f"what you wanted; it is declared, it is reported, and the Kramers-Kronig gate "
           f"then rejects it on purpose")))
    envelope.append(gate(
        "bare_area_fraction_is_a_fraction", "envelope", 0.0 <= frac <= 1.0,
        f"bare_area_fraction = {frac:g}"
        + ("" if 0.0 <= frac <= 1.0 else
           "; it is the fraction of the electrode area where the oxide film is absent, so "
           "values outside [0, 1] describe no electrode. Outside that range the covered "
           "branch carries a negative area weight and the algebra returns a finite complex "
           "number that is not an impedance, which is exactly the failure mode a clamp "
           "would hide")))
    envelope.append(gate(
        "the_declared_frequency_is_inside_the_swept_window", "envelope",
        fmin <= f_declared <= fmax and fmax > fmin,
        f"declared_frequency_Hz = {f_declared:g} against the swept window "
        f"[{fmin:g}, {fmax:g}] Hz"
        + ("" if (fmin <= f_declared <= fmax and fmax > fmin) else
           "; the primary observable is read at the declared frequency and every screen in "
           "this engine -- passivity, Kramers-Kronig, dispersion -- is evaluated on the "
           "swept window. A declared frequency outside it would be published with no "
           "screening behind it")))
    if any(g["status"] == "failed" for g in envelope):
        _refuse(envelope, "the declared circuit or window is outside what this engine models",
                {"declared_elements": declared, "bare_area_fraction": frac})
        return

    # ------------------------------------------------------------------ the electrolyte block
    #
    # Two independent routes to the same characteristic time. The conductivity comes from
    # Nernst-Einstein and never from eps*D/lambda_D^2, so a wrong factor inside the Debye
    # length does not cancel out of the identity below.
    number_density = concentration * 1.0e3 * AVOGADRO_PER_MOL
    debye_length_m = math.sqrt(
        eps_r * VACUUM_PERMITTIVITY_F_PER_M * BOLTZMANN_J_PER_K * temperature
        / (2.0 * valence ** 2 * ELEMENTARY_CHARGE_C ** 2 * number_density))
    debye_capacitance_F_per_m2 = eps_r * VACUUM_PERMITTIVITY_F_PER_M / debye_length_m
    conductivity_S_per_m = (2.0 * number_density * valence ** 2 * ELEMENTARY_CHARGE_C ** 2
                            * diffusivity / (BOLTZMANN_J_PER_K * temperature))
    area_m2 = area_cm2 * 1.0e-4
    # Two electrodes: the bulk spans 2L, and the two identical double layers are in series.
    bulk_resistance_ohm = 2.0 * half_gap / (conductivity_S_per_m * area_m2)
    cell_double_layer_F = debye_capacitance_F_per_m2 * area_m2 / 2.0
    tau_rc_s = bulk_resistance_ohm * cell_double_layer_F
    tau_bta_s = debye_length_m * half_gap / diffusivity
    tau_debye_s = debye_length_m ** 2 / diffusivity
    tau_diffusion_s = half_gap ** 2 / diffusivity
    rc_identity_error = abs(tau_rc_s / tau_bta_s - 1.0) if tau_bta_s > 0 else float("inf")

    debye_ratio = debye_length_m / half_gap
    envelope.append(gate(
        "the_double_layer_is_thin_compared_to_the_cell", "envelope",
        debye_ratio <= debye_ratio_max,
        f"lambda_D = {debye_length_m:.6g} m over a half gap of {half_gap:g} m is a ratio of "
        f"{debye_ratio:.6g}, against a declared ceiling of {debye_ratio_max:g}"
        + ("" if debye_ratio <= debye_ratio_max else
           ". A lumped series resistance in series with a lumped double-layer capacitance "
           "is the thin-double-layer limit of the Poisson-Nernst-Planck problem. When the "
           "screening length approaches the electrode spacing the bulk is never "
           "electroneutral, there is no separation between the RC time and the diffusion "
           "time, and no equivalent circuit of lumped elements describes the cell. "
           "Bazant-Thornton-Ajdari's own ordering tau_D << tau_c << tau_L is what fails "
           "first, and it is reported beside this")))
    if any(g["status"] == "failed" for g in envelope):
        _refuse(envelope, "the cell is outside the thin-double-layer limit this circuit assumes",
                {"debye_length_m": debye_length_m, "debye_length_over_half_gap": debye_ratio,
                 "bazant_thornton_ajdari_rc_time_s": tau_bta_s,
                 "debye_time_s": tau_debye_s, "diffusion_time_s": tau_diffusion_s})
        return

    # ------------------------------------------------------------------------- the spectrum
    decades = math.log10(fmax / fmin)
    n_points = max(int(round(decades * ppd)) + 1, 8)
    freqs = np.logspace(math.log10(fmin), math.log10(fmax), n_points)
    omega = 2.0 * math.pi * freqs

    rct_effective = -rct if control else rct
    theta = (rs, rox, cox, rct_effective, q, alpha, frac)
    z = impedance(omega, *theta)

    finite_spectrum = bool(np.all(np.isfinite(z.real)) and np.all(np.isfinite(z.imag)))
    if not finite_spectrum:
        envelope.append(gate("all_impedances_finite", "numerical", False,
                             f"{int(np.sum(~np.isfinite(z)))} of {len(z)} points are not "
                             f"finite, so nothing downstream can be evaluated"))
        _refuse(envelope, "the declared circuit produced non-finite impedances")
        return

    z_declared = complex(impedance([2.0 * math.pi * f_declared], *theta)[0])
    primary = float(z_declared.real)

    # ------------------------------ reference 3: the PUBLISHED NUMBER against a second route
    #
    # Added after an independent review found the headline number ungated: two mutations that
    # touch only these three lines -- reading the spectrum at f_declared instead of at
    # 2*pi*f_declared, and multiplying the extracted real part by 1.05 -- published
    # 30766.212117717223 ohm and 30991.958 ohm in place of 29516.150793974437 ohm with all 17
    # worker gates and all 51 lane gates green and verdict `supported`. Every reference gate
    # in this engine confronted the SPECTRUM or the electrolyte block; none of them confronted
    # the number in the observable field. `declared_point_closed_form` is the independent
    # route: hertz in, its own 2*pi, impedances in series instead of admittances over their
    # sum, scalar cmath instead of numpy.
    z_point_reference = declared_point_closed_form(f_declared, *theta)
    point_reference_scale = abs(z_point_reference)
    primary_gap_relative = (abs(primary - z_point_reference.real)
                            / max(abs(z_point_reference.real), 1e-300))
    complex_gap_relative = (abs(z_declared - z_point_reference)
                            / max(point_reference_scale, 1e-300))

    # The second, weaker statement the same review asked for: the published number is a point
    # of the SAME spectrum the passivity, Kramers-Kronig and dispersion screens were run on,
    # not a number computed beside it. Exact when the declared frequency lands on the sweep
    # grid, which the default 106-point grid does at 1 Hz; a bracketing test otherwise.
    grid_index = int(np.argmin(np.abs(np.log(freqs) - math.log(f_declared))))
    grid_offset_relative = abs(freqs[grid_index] / f_declared - 1.0)
    declared_is_on_grid = grid_offset_relative <= 1e-12
    upper = min(max(grid_index, 1), len(freqs) - 1)
    lower = upper - 1
    if freqs[grid_index] > f_declared and grid_index > 0:
        upper, lower = grid_index, grid_index - 1
    elif freqs[grid_index] <= f_declared and grid_index < len(freqs) - 1:
        upper, lower = grid_index + 1, grid_index
    bracket_lo = float(min(z.real[lower], z.real[upper]))
    bracket_hi = float(max(z.real[lower], z.real[upper]))
    # A quarter of the bracketing interval's own Re Z step, which is this grid's resolution at
    # the declared frequency. Re Z is monotone in frequency for every admissible parameter set
    # of this topology, so the allowance is for nothing but the grid spacing.
    bracket_pad = 0.25 * (bracket_hi - bracket_lo) + 1e-9 * abs(primary)
    if declared_is_on_grid:
        grid_gap = abs(primary - float(z.real[grid_index]))
        on_spectrum = grid_gap <= 1e-12 * max(abs(primary), 1e-300)
        grid_detail = (
            f"the declared {f_declared:g} Hz is grid point {grid_index} of {len(freqs)} "
            f"exactly, and the swept spectrum reads {float(z.real[grid_index]):.12g} ohm "
            f"there against the published {primary:.12g} ohm, a gap of {grid_gap:.3g} ohm")
    else:
        on_spectrum = (bracket_lo - bracket_pad) <= primary <= (bracket_hi + bracket_pad)
        grid_detail = (
            f"the declared {f_declared:g} Hz falls between grid points {lower} and {upper} "
            f"({freqs[lower]:.6g} and {freqs[upper]:.6g} Hz, {grid_offset_relative:.3g} off "
            f"the nearest), where the swept spectrum spans [{bracket_lo:.9g}, "
            f"{bracket_hi:.9g}] ohm; the published {primary:.9g} ohm must lie inside that "
            f"interval widened by a quarter of its own {bracket_hi - bracket_lo:.4g} ohm "
            f"step, that is [{bracket_lo - bracket_pad:.9g}, {bracket_hi + bracket_pad:.9g}]")

    # ------------------------------------------------- reference 1: the f = 1 Randles collapse
    z_collapse = impedance(omega, rs, rox, cox, rct_effective, q, alpha, 1.0)
    z_randles = single_randles_closed_form(omega, rs, rct_effective, q, alpha)
    collapse_deviation = float(np.max(np.abs(z_collapse - z_randles)
                                     / np.abs(z_randles)))

    characteristic_oxide_Hz = (1.0 / (2.0 * math.pi * rox * cox)
                              if rox > 0 and cox > 0 else float("nan"))
    characteristic_faradaic_Hz = (
        1.0 / (2.0 * math.pi * (abs(rct_effective) * q) ** (1.0 / alpha))
        if rct_effective != 0 and q > 0 and alpha > 0 else float("nan"))

    # ------------------------------------------- reference 2: the DC limit, along a ladder
    #
    # The ladder is anchored to the CIRCUIT's slowest characteristic frequency and not to the
    # caller's f_min. The DC real impedance is a property of the resistor network, so a ladder
    # that starts wherever the caller happened to stop sweeping answers a question about the
    # window instead: measured, a 30 kHz-100 kHz window left the four rungs spanning down to
    # only 0.03 Hz, two decades above the 2.5 Hz faradaic corner's settling, and the gate
    # failed on a spectrum whose algebra was perfectly correct.
    slowest_corner_Hz = min([f for f in (characteristic_oxide_Hz, characteristic_faradaic_Hz)
                             if math.isfinite(f) and f > 0.0] or [fmin])
    ladder_start_Hz = min(fmin, 1.0e-2 * slowest_corner_Hz)
    dc_reference = dc_closed_form(rs, rox, rct_effective, frac)
    ladder_freqs = [ladder_start_Hz / 10.0 ** (k * ladder_decades)
                    for k in range(DC_LADDER_RUNGS)]
    ladder_values = [float(impedance([2.0 * math.pi * f], *theta)[0].real)
                     for f in ladder_freqs]
    dc_uncertainty = refinement_uncertainty(
        ladder_values,
        [f"{f:.4g} Hz" for f in ladder_freqs],
        "the DC real impedance approached from below f_min",
        value=ladder_values[-1])
    dc_gate = reference_gate(
        "the_low_frequency_ladder_bounds_the_closed_form_dc_impedance",
        dc_uncertainty, dc_reference, "the DC real impedance",
        value=ladder_values[-1], reference_kind="exact_solution")
    dc_uncertainty = widen_to(dc_uncertainty, dc_reference)

    # ----------------------------------------------------- the Kramers-Kronig consistency screen
    kk_worst, kk_basis, kk_detail = kramers_kronig_screen(freqs, z)

    # ------------------------------------------------------------ identifiability and the interval
    errors, correlation, singular, condition = identifiability(theta, omega, noise)
    ranked = sorted(zip(ELEMENT_NAMES, errors), key=lambda pair: -pair[1])
    least_identifiable = ranked[0][0]
    not_identifiable = [name for name, err in zip(ELEMENT_NAMES, errors)
                        if not (err <= id_threshold)]
    identifiable = [name for name, err in zip(ELEMENT_NAMES, errors)
                    if err <= id_threshold]
    # The least identifiable element is always in the perturbed set even when every element
    # clears the threshold, so the interval is never empty by construction.
    perturbed = list(dict.fromkeys(not_identifiable + [least_identifiable]))

    excursions = {}
    excursion_theta = {}
    lo, hi = primary, primary
    for name in perturbed:
        index = ELEMENT_NAMES.index(name)
        for sign in (-1.0, +1.0):
            perturbed_theta = list(theta)
            perturbed_theta[index] = theta[index] * (1.0 + sign * element_tolerance)
            if name == "bare_area_fraction":
                perturbed_theta[index] = min(max(perturbed_theta[index], 0.0), 1.0)
            if name == "cpe_exponent":
                perturbed_theta[index] = min(max(perturbed_theta[index], 1e-6), 1.0)
            value = float(impedance([2.0 * math.pi * f_declared],
                                    *perturbed_theta)[0].real)
            key = f"{name}{'+' if sign > 0 else '-'}"
            excursions[key] = value
            # Kept so the interval gate below can re-run the dominant excursion through the
            # independent scalar route instead of taking this loop's word for it.
            excursion_theta[key] = tuple(perturbed_theta)
            lo, hi = min(lo, value), max(hi, value)
    half_width = 0.5 * (hi - lo)
    dominant = max(
        perturbed,
        key=lambda name: max(abs(excursions[f"{name}+"] - primary),
                             abs(excursions[f"{name}-"] - primary)))
    dominant_shift = max(abs(excursions[f"{dominant}+"] - primary),
                         abs(excursions[f"{dominant}-"] - primary))

    # ---------------------------------------- is the published interval the MEASURED envelope?
    #
    # The same review found that replacing these four lines with
    # `half_width = 0.015 * abs(primary); lo, hi = primary -/+ half_width` was caught by
    # nothing: `the_sensitivity_interval_is_not_degenerate` only ever asked half_width > 0, so
    # an invented 1.5 % band passed it, and a reader who reads gates rather than code could not
    # tell a measured envelope from a fabricated one. Two things are checked here. First the
    # published [low, high] must BE min/max over the primary and the recorded excursions, which
    # catches any interval that is not the envelope of the numbers this engine actually
    # recomputed. Second -- and this is what stops the two sides sharing a mutation -- the
    # dominant element's two excursions are re-evaluated through `declared_point_closed_form`,
    # the independent scalar route, so a fabricated width would have to be fabricated
    # consistently in two unrelated pieces of arithmetic.
    envelope_values = [primary] + list(excursions.values())
    recomputed_lo, recomputed_hi = min(envelope_values), max(envelope_values)
    envelope_scale = max(abs(recomputed_hi), abs(recomputed_lo), 1e-300)
    envelope_identity_gap = max(abs(lo - recomputed_lo),
                                abs(hi - recomputed_hi)) / envelope_scale
    dominant_recheck = {k: declared_point_closed_form(f_declared, *excursion_theta[k]).real
                        for k in (f"{dominant}-", f"{dominant}+")}
    dominant_recheck_gap = max(
        abs(dominant_recheck[k] - excursions[k]) / max(abs(dominant_recheck[k]), 1e-300)
        for k in dominant_recheck)
    interval_is_measured = (envelope_identity_gap <= declared_point_tolerance
                            and dominant_recheck_gap <= declared_point_tolerance
                            and half_width > 0.0)

    uncertainty_record = {
        "kind": "sensitivity_interval",
        "low": lo,
        "high": hi,
        "half_width": half_width,
        "relative_half_width": (half_width / abs(primary) if primary != 0.0 else None),
        "perturbed_elements": perturbed,
        "identifiable_elements": identifiable,
        "least_identifiable_element": least_identifiable,
        "dominant_element": dominant,
        "dominant_element_shift_ohm": dominant_shift,
        "relative_tolerance_applied": element_tolerance,
        "excursions_ohm": excursions,
        "value_hint": primary,
        "basis": (
            f"Re Z at {f_declared:g} Hz is evaluated in closed form, so sweep density cannot "
            f"move it and a discretization ladder on it would be identically zero. What is "
            f"uncertain is the element values behind it. The modulus-weighted Jacobian of "
            f"the normalised spectrum with respect to the seven log-elements was formed by "
            f"central differences over {len(freqs)} frequencies and inverted; at the "
            f"declared relative noise of {noise:g} the measured relative standard errors "
            f"rank {least_identifiable} least identifiable, and "
            f"{len(not_identifiable)} of 7 elements fail the declared identifiability "
            f"threshold of {id_threshold:g}. Each of those was then perturbed by "
            f"{element_tolerance * 100:g} % one at a time and the whole spectrum recomputed; "
            f"this interval is the envelope of Re Z at {f_declared:g} Hz over those "
            f"recomputations, dominated by {dominant} at {dominant_shift:.6g} ohm. It is a "
            f"measured sensitivity to an INPUT tolerance, not a statistical confidence "
            f"interval and not a discretization error"),
    }

    # ----------------------------------------------------------------- dispersion in the window
    swept_span = float(z.real[0] - z.real[-1])
    full_span = (dc_reference - rs) if math.isfinite(dc_reference) else float("inf")
    dispersion_fraction = (swept_span / full_span if full_span not in (0.0,)
                           and math.isfinite(full_span) else 0.0)

    gates = list(envelope)
    gates.append(gate(
        "the_swept_window_resolves_the_circuit_dispersion", "envelope",
        dispersion_fraction >= min_dispersion,
        f"Re Z falls from {z.real[0]:.6g} to {z.real[-1]:.6g} ohm across "
        f"[{fmin:g}, {fmax:g}] Hz, which is {dispersion_fraction * 100:.4g} % of the "
        f"{full_span:.6g} ohm between the closed-form DC real impedance and R_s, against a "
        f"declared floor of {min_dispersion * 100:g} %"
        + ("" if dispersion_fraction >= min_dispersion else
           ". The circuit's own characteristic frequencies are reported as secondaries; a "
           "window that straddles none of them returns a nearly flat |Z| from which no "
           "element is recoverable and on which the Kramers-Kronig screen is vacuous, "
           "because a constant is trivially causal. The number this engine would publish "
           "is still correct arithmetic and is still worthless as a measurement of this "
           "circuit, which is what out_of_scope means")))
    gates.append(gate("all_impedances_finite", "numerical", finite_spectrum,
                      f"{len(z)} points, all finite, from {freqs[0]:g} to {freqs[-1]:g} Hz"))
    gates.append(gate(
        "the_frequency_grid_is_strictly_increasing", "numerical",
        bool(np.all(np.diff(freqs) > 0.0)),
        f"{len(freqs)} points at {ppd:g} per decade over {decades:.4g} decades"))
    gates.append(gate(
        "passivity_real_part_non_negative", "physical",
        float(np.min(z.real)) >= -1e-12,
        f"min Re Z = {float(np.min(z.real)):.6g} ohm over the swept window"
        + ("" if float(np.min(z.real)) >= -1e-12 else
           "; a passive two-terminal network dissipates, so its real part cannot be "
           "negative at any frequency. This is what the declared non-passive control is "
           "for and it is the cheapest of the two screens that catch it")))
    gates.append(gate(
        "no_inductive_branch_in_a_passive_oxide_stack", "physical",
        float(np.max(z.imag)) <= 1e-9 * max(abs(primary), 1.0),
        f"max Im Z = {float(np.max(z.imag)):.6g} ohm; every branch of this stack is a "
        f"resistance in parallel with a capacitance or a CPE with alpha <= 1, so Im Z is "
        f"non-positive at every frequency"
        + ("" if float(np.max(z.imag)) <= 1e-9 * max(abs(primary), 1.0) else
           ". A positive Im Z here is not adsorption pseudo-inductance -- there is no "
           "adsorbed intermediate in this circuit -- it is a sign error or a non-passive "
           "element")))
    # ENVELOPE and not physical, which took a run to get right. Both capacitive branches of
    # this circuit short as w -> infinity for ANY admissible element values, so this gate
    # cannot fail because the physics is wrong; it fails only because the sweep stopped
    # before the film capacitance shorted. Graded `physical` it returned `contradicted` --
    # "reject candidate on this route" -- for a 0.01 Hz to 100 Hz window on a perfectly
    # ordinary circuit whose every other gate passed, when what the caller needed to hear was
    # "widen the sweep". No mutation of the circuit algebra tripped it; the collapse and DC
    # reference gates are what catch those.
    gates.append(gate(
        "the_high_frequency_limit_is_the_series_resistance", "envelope",
        abs(float(z.real[-1]) - rs) <= 0.02 * max(abs(full_span), 1e-12) + 1e-9,
        f"Re Z at {freqs[-1]:g} Hz is {float(z.real[-1]):.6g} ohm against R_s = {rs:g} ohm, "
        f"a gap of {abs(float(z.real[-1]) - rs):.4g} ohm on a total dispersion of "
        f"{full_span:.6g} ohm. Both capacitive branches short at high frequency, so the only "
        f"element left is the electrolyte resistance"
        + ("" if abs(float(z.real[-1]) - rs) <= 0.02 * max(abs(full_span), 1e-12) + 1e-9
           else ". The sweep stops before the film capacitance has shorted, so the "
                "high-frequency intercept a reader would take for R_s is a truncation "
                "artefact of this window and not an element of this circuit")))
    kk_ok = math.isfinite(kk_worst) and kk_worst <= kk_tolerance
    gates.append(gate(
        "kramers_kronig_consistent", "physical", kk_ok,
        f"the best linear Kramers-Kronig fit over basis sizes {list(kk_detail.get('basis_sizes_tried', {}))} "
        f"is {kk_basis} RC elements with a worst residual of {kk_worst:.4g} % of |Z| "
        f"(real {kk_detail.get('worst_real_residual_percent')}, imaginary "
        f"{kk_detail.get('worst_imaginary_residual_percent')}), against a declared tolerance "
        f"of {kk_tolerance:g} %. Every basis function has its pole in the left half plane for "
        f"either sign of its coefficient, so this family is causal by construction and the "
        f"residual measures the data"
        + ("" if kk_ok else
           ". This spectrum is not reproducible by ANY causal model of this form. The "
           "declared non-passive control reaches 3.983 % here on the default sweep against "
           "0.000516 % for the same circuit with a positive charge-transfer resistance, and "
           "its residual does not fall below 3.98 % for any basis size from 16 to 60, so the "
           "failure is causality and not a shortage of basis functions. Note that passivity "
           "and the non-inductive screen both PASS on that control: this gate is the only "
           "one that catches it")
        + (f". non_passive_control is ON: R_ct was used as {rct_effective:g} ohm, which puts "
           f"a pole in the right half plane, and this gate is expected to fail"
           if control else "")))
    gates.append(gate(
        "the_single_randles_collapse_reproduces_the_closed_form", "numerical",
        collapse_deviation <= collapse_tolerance,
        f"setting the bare-area fraction to 1 opens the covered branch; over {len(freqs)} "
        f"frequencies the nested admittance algebra and the independently coded closed form "
        f"R_s + R_ct/(1 + R_ct Q (jw)^alpha) differ by at most {collapse_deviation:.6g} "
        f"relative, against a declared tolerance of {collapse_tolerance:g}, which at this "
        f"magnitude is double-precision rounding; the two expressions share no code path"))
    gates.append(dc_gate)
    # ------------------------------------------- the two gates that confront the PUBLISHED number
    gates.append(gate(
        "the_published_primary_matches_the_independent_point_closed_form", "numerical",
        (primary_gap_relative <= declared_point_tolerance
         and complex_gap_relative <= declared_point_tolerance),
        f"the published real_impedance_at_declared_frequency_ohm = {primary:.12g} ohm against "
        f"{z_point_reference.real:.12g} ohm from `declared_point_closed_form`, a scalar cmath "
        f"evaluation that takes {f_declared:g} in HERTZ, applies its own 2*pi, and adds the "
        f"covered branch as the series impedance Z_ox + Z_far instead of the admittance "
        f"product y_ox*y_far/(y_ox+y_far): a relative gap of {primary_gap_relative:.3g} "
        f"against a declared tolerance of {declared_point_tolerance:g}. The full complex value "
        f"{z_declared.real:.9g}{z_declared.imag:+.9g}j ohm, which the imaginary, magnitude and "
        f"phase secondaries are read from, agrees to {complex_gap_relative:.3g}. This gate "
        f"exists because the three reference gates above confront the SPECTRUM and the "
        f"electrolyte block, and an independent review showed that reading the spectrum at "
        f"f instead of at 2*pi*f (+4.2 %) or scaling the extracted real part by 1.05 published "
        f"a wrong headline number with every other gate green"
        + ("" if (primary_gap_relative <= declared_point_tolerance
                  and complex_gap_relative <= declared_point_tolerance) else
           ". The two routes disagree, so the number in the observable field is not Re Z of "
           "the declared circuit at the declared frequency. Nothing downstream of this is "
           "usable: the interval, the secondaries and the screens all describe a different "
           "quantity from the one being published")))
    gates.append(gate(
        "the_published_primary_lies_on_the_screened_spectrum", "numerical", on_spectrum,
        grid_detail
        + f", against a declared tolerance of {declared_point_tolerance:g} on grid and a "
          f"quarter-step bracket off it. The passivity, Kramers-Kronig, dispersion and "
          f"high-frequency-intercept screens are all evaluated on the swept spectrum, so a "
          f"headline number that is not a point of that spectrum is a number with no screening "
          f"behind it, whatever the screens reported"
        + ("" if on_spectrum else
           ". The published value does not sit on the swept spectrum at the declared "
           "frequency. Either the extraction reads the wrong frequency or the spectrum and "
           "the published point were computed from different parameters")))
    gates.append(gate(
        "the_bazant_thornton_ajdari_rc_time_is_recovered", "numerical",
        rc_identity_error <= rc_tolerance,
        f"the two-electrode series combination R_bulk * C_dl = {bulk_resistance_ohm:.6g} ohm "
        f"* {cell_double_layer_F:.6g} F = {tau_rc_s:.9g} s against the "
        f"Bazant-Thornton-Ajdari characteristic time lambda_D L / D = {tau_bta_s:.9g} s, a "
        f"relative difference of {rc_identity_error:.3g} at a declared tolerance of "
        f"{rc_tolerance:g}. The conductivity is Nernst-Einstein, "
        f"2 n z^2 e^2 D / (k_B T) = {conductivity_S_per_m:.6g} S/m, and never "
        f"eps D / lambda_D^2. THIS IS AN INTERNAL-CONSISTENCY SENTINEL AND NOT A REFERENCE "
        f"CONFRONTATION, and an earlier version of this engine described it as a third "
        f"reference, which was wrong: Nernst-Einstein sigma = 2 n z^2 e^2 D/(k_B T) and "
        f"Debye-Huckel lambda_D^2 = eps k_B T/(2 z^2 e^2 n) together imply "
        f"sigma = eps D / lambda_D^2 identically, so R_bulk*C_dl = "
        f"(2L/(sigma A)) * (eps A/(2 lambda_D)) = L eps/(sigma lambda_D) collapses to "
        f"lambda_D L / D as ALGEBRA, not as agreement. Machine precision is therefore "
        f"guaranteed and an independent review measured <= 3.3e-16 over six randomised "
        f"electrolytes with concentration, permittivity, diffusivity, temperature, valence, "
        f"area and gap all varied. What this gate can still catch is a coding error in the "
        f"block -- dropping the 2 inside the Debye length, using the Debye time for tau_c, or "
        f"dropping the two-electrode series-capacitance factor each trip it, and three of the "
        f"reviewer's own code mutations did -- so it is kept as a mutation sentinel. It "
        f"constrains no physical constant: see the registry fragment's exclusion for what an "
        f"error in the electrolyte block is worth in the published observable, which is zero. "
        f"The ordering tau_D = {tau_debye_s:.4g} s << tau_c = {tau_bta_s:.4g} s << tau_L = "
        f"{tau_diffusion_s:.4g} s is what makes the lumped circuit meaningful at all"))
    # The like-for-like comparison is the ELECTROLYTE RESISTANCE, which both halves of this
    # engine describe: the caller declares it as R_s and the electrolyte block derives it as
    # 2L/(sigma A). Comparing R_s*C_ox against R_bulk*C_dl instead, as an earlier version
    # did, compares a film time constant with a diffuse-layer one: measured, those differ by
    # a factor of 3.1e3 on the defaults, which warned on the engine's own reference case and
    # said nothing, because an oxide film capacitance is not a Debye capacitance and is not
    # supposed to match one.
    rs_ratio = (max(rs, bulk_resistance_ohm) / min(rs, bulk_resistance_ohm)
                if rs > 0 and bulk_resistance_ohm > 0 else float("inf"))
    gates.append({
        "name": "the_declared_series_resistance_matches_the_electrolyte_block",
        "kind": "numerical",
        "status": "passed" if rs_ratio <= rc_agreement_factor else "warning",
        "detail": (
            f"the declared R_s = {rs:g} ohm against the electrolyte block's own "
            f"2L/(sigma A) = {bulk_resistance_ohm:.6g} ohm, a ratio of {rs_ratio:.4g} at a "
            f"declared tolerance factor of {rc_agreement_factor:g}. These are the same "
            f"physical quantity reached two ways -- one declared as a circuit element, one "
            f"derived from the concentration, the diffusivity, the gap and the area -- so "
            f"unlike every other pairing in this record they are entitled to agree. A "
            f"mismatch is graded a warning and not a failure because R_s legitimately "
            f"absorbs contact and lead resistance that the electrolyte block knows nothing "
            f"about, and because a two-electrode cell's current path is not exactly 2L. A "
            f"ratio of orders of magnitude means the electrolyte parameters and the circuit "
            f"elements were taken from different cells, and then the "
            f"Bazant-Thornton-Ajdari gate above is checking arithmetic with no connection to "
            f"the spectrum below it"
            + ("" if rs_ratio <= rc_agreement_factor else ". That is the case here"))})
    gates.append({
        "name": "the_identifiability_analysis_is_conditioned", "kind": "numerical",
        "status": "passed" if (math.isfinite(condition) and condition <= 1e10) else "warning",
        "detail": (
            f"the modulus-weighted Jacobian over {len(freqs)} frequencies has singular values "
            f"{[float(f'{v:.4g}') for v in singular]}, a condition number of "
            f"{condition:.4g}. Relative standard errors at {noise:g} noise: "
            + ", ".join(f"{name} {err:.4g}" for name, err in ranked)
            + f". Identifiable at the declared threshold {id_threshold:g}: "
              f"{identifiable or 'none'}; not identifiable: {not_identifiable or 'none'}"
            + ("" if (math.isfinite(condition) and condition <= 1e10) else
               ". Above 1e10 at least one element has no resolvable effect on the spectrum "
               "in this window, so its standard error is set by the pseudo-inverse cutoff "
               "rather than by the data. The published interval is still the measured "
               "excursion of the observable and is unaffected; what is not supported is any "
               "statement about that element's value"))})
    gates.append(gate(
        "the_published_interval_is_the_measured_excursion_envelope", "numerical",
        interval_is_measured,
        f"the published [low, high] = [{lo:.9g}, {hi:.9g}] ohm is confronted with min/max over "
        f"the primary and the {len(excursions)} recorded excursions, [{recomputed_lo:.9g}, "
        f"{recomputed_hi:.9g}] ohm, a relative gap of {envelope_identity_gap:.3g}; and the "
        f"dominant element {dominant}'s two excursions "
        f"({excursions[f'{dominant}-']:.9g} and {excursions[f'{dominant}+']:.9g} ohm) are "
        f"re-evaluated through `declared_point_closed_form`, the independent scalar route, "
        f"giving {dominant_recheck[f'{dominant}-']:.9g} and "
        f"{dominant_recheck[f'{dominant}+']:.9g} ohm, worst relative gap "
        f"{dominant_recheck_gap:.3g}; both against a declared tolerance of "
        f"{declared_point_tolerance:g}, with half_width = {half_width:.6g} > 0. An independent "
        f"review showed that replacing the measured envelope with a flat "
        f"primary +/- 1.5 % band was caught by nothing in this engine, because the only gate "
        f"on the interval asked whether its width was positive. A fabricated width now has to "
        f"be fabricated consistently in the numpy excursion loop and in a cmath series-"
        f"impedance evaluation that shares no code with it"
        + ("" if interval_is_measured else
           ". The published interval is NOT the envelope of the recomputations this engine "
           "recorded, or the dominant excursion does not survive re-evaluation. Whatever the "
           "interval is, it is not a measured sensitivity and must not be read as one")))
    # KEPT UNDER ITS ORIGINAL NAME, BUT IT CANNOT FAIL, SO IT NO LONGER CLAIMS TO PASS.
    # `half_width > 0` is unfalsifiable on this engine and the mechanism is a coupling nobody
    # designed. A perturbation that is a no-op is a multiplicative step on an element whose
    # value is 0 (frac = 0) or whose step is clamped back (frac = 1), and any such element has
    # an exactly zero Jacobian column, so `np.linalg.pinv` gives it variance exactly 0 and it
    # is ranked the MOST identifiable of the seven -- measured: bare_area_fraction has relative
    # standard error exactly 0.0 at frac = 0, and oxide_capacitance_F exactly 0.0 at frac = 1.
    # An element that cannot move the observable therefore never enters `perturbed`, and no
    # reachable input leaves the envelope with zero width. Emitting `passed` on a predicate
    # that no input can break is how a tautology gets read as evidence, which is the failure
    # `gate(applicable=False)` exists for. The half_width > 0 condition has not been dropped:
    # it is one of the three conjuncts of
    # `the_published_interval_is_the_measured_excursion_envelope` above, which IS failable and
    # was demonstrated failing on a fabricated 1.5 % band.
    gates.append(gate(
        "the_sensitivity_interval_is_not_degenerate", "numerical", True,
        f"perturbing {perturbed} by {element_tolerance * 100:g} % moves Re Z at "
        f"{f_declared:g} Hz over [{lo:.6g}, {hi:.6g}] ohm, half-width {half_width:.6g}. "
        f"REPORTED AS not_applicable RATHER THAN passed BECAUSE THIS GATE CANNOT FAIL. A "
        f"zero-width interval would mean the elements the identifiability analysis flagged as "
        f"undetermined have no effect on the published observable either, and that combination "
        f"is unreachable: an element whose multiplicative perturbation is a no-op has an "
        f"exactly zero Jacobian column, so the pseudo-inverse assigns it variance exactly zero "
        f"and it is ranked the most identifiable element of the seven, which keeps it out of "
        f"the perturbed set. Measured: relative standard error exactly 0.0 for "
        f"bare_area_fraction at f = 0 and for oxide_capacitance_F at f = 1. The width is still "
        f"published, here and as the sensitivity_half_width_ohm secondary, and the failable "
        f"test on the interval is "
        f"`the_published_interval_is_the_measured_excursion_envelope`, which carries "
        f"half_width > 0 as one of its three conditions",
        applicable=False))

    emit({
        "ok": True,
        "engine_version": ENGINE_VERSION,
        "observable": {
            "name": "real_impedance_at_declared_frequency_ohm",
            "value": primary,
            "unit": "ohm",
            "uncertainty": uncertainty_record,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "imaginary_impedance_at_declared_frequency_ohm",
                 "value": float(z_declared.imag), "unit": "ohm"},
                {"name": "impedance_magnitude_at_declared_frequency_ohm",
                 "value": float(abs(z_declared)), "unit": "ohm"},
                {"name": "phase_at_declared_frequency_deg",
                 "value": float(math.degrees(math.atan2(z_declared.imag, z_declared.real))),
                 "unit": "deg"},
                {"name": "dc_real_impedance_ohm", "value": ladder_values[-1], "unit": "ohm",
                 "uncertainty": dc_uncertainty},
                {"name": "dc_real_impedance_closed_form_ohm", "value": dc_reference,
                 "unit": "ohm"},
                {"name": "high_frequency_real_impedance_ohm", "value": float(z.real[-1]),
                 "unit": "ohm"},
                {"name": "max_negative_imaginary_ohm", "value": float(-np.min(z.imag)),
                 "unit": "ohm"},
                {"name": "swept_dispersion_fraction", "value": dispersion_fraction,
                 "unit": "-"},
                {"name": "oxide_characteristic_frequency_Hz",
                 "value": characteristic_oxide_Hz, "unit": "Hz"},
                {"name": "faradaic_characteristic_frequency_Hz",
                 "value": characteristic_faradaic_Hz, "unit": "Hz"},
                {"name": "kramers_kronig_worst_residual_percent", "value": kk_worst,
                 "unit": "%"},
                {"name": "kramers_kronig_best_basis_size",
                 "value": (float(kk_basis) if kk_basis else float("nan")), "unit": "-"},
                {"name": "single_randles_collapse_worst_relative_deviation",
                 "value": collapse_deviation, "unit": "-"},
                {"name": "real_impedance_at_declared_frequency_independent_route_ohm",
                 "value": float(z_point_reference.real), "unit": "ohm"},
                {"name": "declared_point_independent_route_relative_gap",
                 "value": primary_gap_relative, "unit": "-"},
                {"name": "declared_point_independent_route_complex_relative_gap",
                 "value": complex_gap_relative, "unit": "-"},
                {"name": "declared_frequency_grid_offset_relative",
                 "value": grid_offset_relative, "unit": "-"},
                {"name": "sensitivity_envelope_identity_relative_gap",
                 "value": envelope_identity_gap, "unit": "-"},
                {"name": "dominant_excursion_independent_route_relative_gap",
                 "value": dominant_recheck_gap, "unit": "-"},
                {"name": "bazant_thornton_ajdari_rc_time_s", "value": tau_bta_s, "unit": "s"},
                {"name": "series_rc_time_from_the_electrolyte_block_s", "value": tau_rc_s,
                 "unit": "s"},
                {"name": "rc_time_identity_relative_error", "value": rc_identity_error,
                 "unit": "-"},
                {"name": "debye_length_m", "value": debye_length_m, "unit": "m"},
                {"name": "debye_length_over_half_gap", "value": debye_ratio, "unit": "-"},
                {"name": "debye_time_s", "value": tau_debye_s, "unit": "s"},
                {"name": "bulk_diffusion_time_s", "value": tau_diffusion_s, "unit": "s"},
                {"name": "electrolyte_conductivity_S_per_m", "value": conductivity_S_per_m,
                 "unit": "S/m"},
                {"name": "diffuse_layer_capacitance_F_per_cm2",
                 "value": debye_capacitance_F_per_m2 * 1.0e-4, "unit": "F/cm^2"},
                {"name": "bulk_resistance_ohm", "value": bulk_resistance_ohm, "unit": "ohm"},
                {"name": "jacobian_condition_number", "value": condition, "unit": "-"},
                # One named standard error per element, so a study can rebuild the
                # identifiability ranking without re-running the engine.
                *[{"name": f"relative_standard_error_{name}", "value": float(err),
                   "unit": "-"}
                  for name, err in zip(ELEMENT_NAMES, errors)],
                {"name": "number_of_non_identifiable_elements",
                 "value": float(len(not_identifiable)), "unit": "-"},
                {"name": "sensitivity_half_width_ohm", "value": half_width, "unit": "ohm"},
                {"name": "non_passive_control_applied",
                 "value": (1.0 if control else 0.0), "unit": "-"},
                {"name": "spectrum_points", "value": float(len(freqs)), "unit": "-"},
            ],
            "kramers_kronig": kk_detail,
            "identifiability": {
                "element_names": list(ELEMENT_NAMES),
                "relative_standard_errors": [float(v) for v in errors],
                "singular_values": [float(v) for v in singular],
                "correlation_matrix": [[float(v) for v in row] for row in correlation],
                "identifiable": identifiable,
                "not_identifiable": not_identifiable,
                "least_identifiable": least_identifiable,
                "assumed_relative_noise": noise,
                "threshold": id_threshold,
            },
            "dc_ladder": {"anchor_Hz": ladder_start_Hz,
                          "slowest_corner_Hz": slowest_corner_Hz,
                          "frequencies_Hz": ladder_freqs, "values_ohm": ladder_values,
                          "closed_form_ohm": dc_reference},
            "declared_point_reference": {
                "route": ("scalar cmath, hertz in with its own 2*pi, covered branch as the "
                          "series impedance Z_ox + Z_far rather than the admittance product "
                          "y_ox*y_far/(y_ox+y_far); shares no code path with `impedance`"),
                "real_ohm": float(z_point_reference.real),
                "imaginary_ohm": float(z_point_reference.imag),
                "published_real_ohm": primary,
                "real_relative_gap": primary_gap_relative,
                "complex_relative_gap": complex_gap_relative,
                "declared_frequency_is_a_grid_point": bool(declared_is_on_grid),
                "grid_index": grid_index,
                "grid_bracket_ohm": [bracket_lo, bracket_hi],
                "tolerance": declared_point_tolerance,
            },
            "sensitivity_envelope_audit": {
                "published_low_high_ohm": [lo, hi],
                "recomputed_from_excursions_ohm": [recomputed_lo, recomputed_hi],
                "envelope_identity_relative_gap": envelope_identity_gap,
                "dominant_element": dominant,
                "dominant_excursions_ohm": {k: excursions[k] for k in dominant_recheck},
                "dominant_excursions_independent_route_ohm": dominant_recheck,
                "dominant_recheck_relative_gap": dominant_recheck_gap,
            },
            "charge_transfer_resistance_used_ohm": rct_effective,
            "solver": ("from-scratch nested equivalent-circuit algebra in numpy complex "
                       "arithmetic, with a Boukamp linear Kramers-Kronig least-squares "
                       "screen and an SVD parameter-identifiability analysis"),
        },
    })


if __name__ == "__main__":
    guard_main(body)
