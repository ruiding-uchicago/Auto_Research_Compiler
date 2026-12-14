#!/usr/bin/env python3
"""Amperometric / voltammetric engine: semi-infinite planar diffusion to an electrode.

WHY THIS ENGINE EXISTS
----------------------
This lane covers electrochemical sensing in two of the five sub-branches a sensor
designer actually chooses between.  Potentiometric is done: `studies/sweat_chloride_sensor`
puts a 59.159 mV/decade Nernst slope on pyEQL activities.  Impedimetric is done twice --
but `pyimpspec_eis` never SOLVES for a charge-transfer resistance, it accepts one as an
input and returns the spectrum of the circuit you declared.

AMPEROMETRIC and VOLTAMMETRIC were empty.  Before this file, grepping
`butler|volmer|randles|cottrell|tafel|voltammet|scan.rate` over `workers/` and `src/`
returned four hits, every one of them the Randles *circuit* in the impedance engine.  No
engine in the lane took a scan rate or a potential, and none reported a current.  A study
choosing how to interrogate an electrode -- step it and sample, or sweep it and find the
peak -- had nothing to compute the choice on.

WHAT IS SOLVED
--------------
One diffusing electroactive species, one-dimensional planar semi-infinite diffusion,

    dC/dt = D d2C/dx2,   C(x, 0) = C*,   C(x_max, t) = C*

integrated by Crank-Nicolson on a uniform mesh with `scipy.linalg.solve_banded`, and the
faradaic current read off the surface gradient, i = n F A D (dC/dx)|_0.

Four electrode boundary conditions, which between them span the whole amperometric /
voltammetric family:

  0  POTENTIAL STEP, fully driving.  C(0, t) = 0.  The exact answer is Cottrell,
     i(t) = n F A C* sqrt(D / (pi t)).  This is chronoamperometry.

  1  LINEAR SWEEP, NERNSTIAN.  E(t) = E_start - v t, and the surface obeys equilibrium,
     C_O(0,t) = C* theta/(1 + theta) with theta = exp(nF(E - E0')/RT).  The exact peak is
     Randles-Sevcik, ip = 0.4463 n F A C* sqrt(n F v D / R T), and the peak sits at
     E0' - 1.109 RT/nF.  This is reversible linear-sweep voltammetry.

  2  LINEAR SWEEP, BUTLER-VOLMER.  The surface flux is set by finite heterogeneous
     kinetics, D dC/dx|_0 = k0[ C_O(0) e^{-alpha f eta} - C_R(0) e^{(1-alpha) f eta} ] with
     eta = E - E0', imposed as an implicit Robin row in the same banded solve as the
     interior.  There is no closed form.  What it must reproduce is the
     reversible-to-irreversible transition: at large k0 it must collapse onto mode 1, and
     as k0 falls the peak must move away from E0' and the peak current must fall below the
     reversible value.

  3  POTENTIAL STEP, BUTLER-VOLMER.  The same kinetics held at a fixed step potential
     instead of ramped.  Mode 0 ASSUMES the step is fully driving and imposes C(0,t) = 0,
     so it cannot tell you whether the step you chose actually is; this one can.  It must
     collapse onto Cottrell when the dimensionless step kinetics k_f sqrt(t/D) are large,
     and must fall below Cottrell when they are not.  It exists because
     `studies/voltammetric_readout_protocol` needs the SAME kinetic-robustness question
     asked of the step arm and the sweep arm -- otherwise the step arm's diffusion control
     would be a constant nobody varied, which is the failure this lane has shipped three
     times.

WHAT IS MEASURED AND WHAT IS DECLARED
-------------------------------------
Measured: the current, on a three-level mesh-and-timestep refinement ladder.  The published
uncertainty is the observed spread across that ladder, widened to cover the closed-form
limit and the Richardson zero-spacing extrapolation.  Nothing here asserts an interval.

Declared: D, C*, A, n, T, the potential programme, k0 and alpha.  All caller-supplied.
This engine predicts no rate constant and no diffusion coefficient; it turns the ones you
name into a current.

THE GATE THAT CAN FAIL, AND THE TRAP INSIDE IT
----------------------------------------------
`domain_is_semi_infinite_over_the_experiment` is the gate that decides whether any of this
is worth anything, and it is gated on the PHYSICAL SPAN of the domain, not on the number of
nodes in it.

Measured here: shrinking x_max to 0.5 sqrt(D t_total) at a FIXED 2400 nodes inflates the
Randles-Sevcik coefficient from 0.4463 to 0.482088, +8.0 %, because the far-field Dirichlet
wall sits inside the diffusion layer and keeps resupplying the electrode.  Refining the
mesh at that fixed x_max makes the refinement ladder TIGHTER while the 8 % bias does not
move at all: the ladder converges beautifully onto the wrong number, and an engine that
gated on node count would report a converged mesh and a small interval on an answer that
is wrong by eighty times its own error bar.

That is the same trap `workers/cadet_column.py` documents at its `total_time` window: a
fixed 6-tau exit-age window truncated the first moment by a -1.5 % floor that no mesh
refinement could remove, so the ladder shrank while the bias stayed and the engine pointed
the user at mesh refinement for a problem mesh refinement cannot touch.  The fix is the
same both times -- size the domain from the physics.

So the gate asks two things, both about the physics:
  * x_max >= 6 sqrt(D t_total), the span the diffusion layer needs; and
  * the concentration at the node adjacent to the far wall is within 1e-3 of bulk, which
    is the direct measurement of whether the wall is feeding the electrode.
`domain_span_in_diffusion_lengths` is deliberately allowed down to 0.1 so that the gate can
be made to fail on demand, and `studies/voltammetric_readout_protocol` retains a record in
which it does.

WHAT THIS IS NOT
----------------
Not a real electrode.  No double-layer charging current (that is a separate, additive
term, and the study that uses this engine gets it from `sheet_gate_capacitance`), no
uncompensated solution resistance, no adsorption, no coupled homogeneous chemistry, no
convection, no migration, no cylindrical or hemispherical geometry, and no second sweep
segment -- this is the forward sweep only, so it reports a peak current and not a peak
separation.  Equal diffusion coefficients are assumed for the oxidised and reduced forms.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _wire import (emit, gate, guard_main, read_params, reference_gate,  # noqa: E402
                   refinement_uncertainty, widen_to)

# CODATA 2018, the same values the rest of the lane uses.
FARADAY_C_PER_MOL = 96485.33212
GAS_CONSTANT_J_PER_MOL_K = 8.31446261815324

# The textbook Randles-Sevcik coefficient for a reversible one-electron linear sweep. It is
# the maximum of the dimensionless current function chi(sigma t) of the Nernstian
# semi-infinite diffusion problem; there is no elementary closed form for it, and 0.4463 is
# the value tabulated everywhere from Nicholson & Shain onward. It is EXTERNAL to this
# solver -- nothing in this file can produce it except by solving the same equations -- so
# it is what the reference gate confronts.
RANDLES_SEVCIK_COEFFICIENT = 0.4463

# For a reversible sweep the peak sits 1.109 RT/nF past the formal potential and the
# half-peak potential is a further 1.09 RT/nF back, so the wave's own width is
# |E_p - E_p/2| = 2.20 RT/nF = 56.5/n mV at 25 C. Both are external numbers, both are
# independent of D, C*, A and v, and the second one BROADENS the moment the kinetics stop
# being fast -- which is why it is a gate in mode 1 and only a diagnostic in mode 2.
REVERSIBLE_PEAK_OFFSET_IN_RT_OVER_NF = 1.109
REVERSIBLE_PEAK_WIDTH_IN_RT_OVER_NF = 2.20

# Matsuda-Ayabe: Lambda = k0 / sqrt(D f v) with f = nF/RT. Lambda >= 15 is the reversible
# limit, Lambda <= 10^-2(1+alpha) the totally irreversible one, between them
# quasi-reversible. It is EXTERNAL to this repository and appears nowhere else in it. The
# engine reports Lambda so a caller can see which regime the answer is in, and it does NOT
# use 15 to switch any gate -- see REVERSIBLE_REFERENCE_LAMBDA immediately below for why not.
MATSUDA_AYABE_REVERSIBLE_LAMBDA = 15.0

# Where this engine is willing to ASSERT the reversible closed form, which is not the same
# question and does not have the same answer. Matsuda-Ayabe's 15 is a statement about the wave
# LOOKING reversible; it is not a promise that the peak current equals Randles-Sevcik to
# within a refinement ladder's width. Measured here at D = 7e-10 m^2/s, v = 0.05 V/s, alpha =
# 0.5, on the shipped three-rung ladder, as the peak current divided by the reversible value
# the Nernstian mode gives on the SAME mesh:
#
#     Lambda            15      30      100     300     1000    3000    1e4     Nernst
#     coefficient       0.44126 0.44301 0.44425 0.44462 0.44474 0.44478 0.44479 0.444795
#     kinetic shortfall 0.80 %  0.40 %  0.12 %  0.041 % 0.012 % 0.004 % 0.001 % 0
#
# At Lambda = 15 the peak is 1.13 % below the exact 0.4463 and the reference gate FAILED, so
# a correct quasi-reversible answer came back `inconclusive` on a gate the caller could not
# have satisfied at that rate constant. The shortfall only drops under this scheme's own
# O(h) discretisation error (0.34 % on the finest rung) around Lambda = 100, so that is where
# the closed-form gate switches on and where the reversible wave-shape gates switch on with
# it. Below it exactly one gate still applies -- the transition-direction gate -- so there is
# no band in which nothing is checked.
#
# The 15 is still reported, and the STUDY confronts it: the measured Lambda at which the peak
# current is within 1 % of reversible lands between 15 and 30, which agrees with the textbook
# criterion to about a factor of 1.2. That is a result, not a discrepancy to be papered over,
# and it is why the two numbers are kept as two constants instead of one.
REVERSIBLE_REFERENCE_LAMBDA = 100.0

# The step-mode analogue: the dimensionless heterogeneous rate for a potentiostatic step is
# k_f sqrt(t/D) with k_f = k0 exp(-alpha f eta). When it is large the surface is stripped fast
# compared with diffusive resupply and the response IS Cottrell; when it is not the current is
# kinetically limited and falls short. Unlike Matsuda-Ayabe's 15 there is no canonical value,
# so this one is DECLARED -- and it is declared from measurement rather than from taste,
# because the first value tried (10) was wrong in the direction that matters.
#
# Measured here at D = 1e-9 m^2/s, t = 1 s, on the shipped three-rung ladder with the implicit
# Robin surface condition, as the ratio of the sampled current to the exact Cottrell current:
#
#     k_f sqrt(t/D)   0.109   1.09    10.9     32.6     109      326      1085     1.1e7
#     i / i_Cottrell  0.1709  0.7793  0.99567  0.99949  0.99995  1.000002 1.000010 1.000012
#
# The last three are indistinguishable from mode 0's own 1.000020, which is this scheme's
# O(h) discretisation error and not physics. At 10.9 the response is 0.43 % SHORT, thirty-five
# times that error -- a real kinetic shortfall. Asserting the Cottrell reference there made
# a correct quasi-reversible answer come back `inconclusive` on a gate the caller could not
# have satisfied at that rate constant. 100 is the first decade at which the shortfall
# (5e-5) is within a small multiple of the discretisation floor (1.2e-5), so that is where the
# reference gate switches on; below it the engine reports no closed-form check and says so
# instead of inventing one.
COTTRELL_LIMIT_DIMENSIONLESS_RATE = 100.0

# How much of the domain must be quiet for it to count as semi-infinite. Both numbers are
# the gate's whole content and are stated here rather than buried in the condition.
REQUIRED_DOMAIN_SPAN_IN_DIFFUSION_LENGTHS = 6.0
MAX_FAR_FIELD_DEPLETION = 1.0e-3

# Timesteps per space node on every rung. Fixing the ratio is what makes the ladder refine
# dx and dt together, so the single reported order is the order of the whole scheme rather
# than of one of its two discretisations.
TIMESTEPS_PER_NODE = 5

MODE_NAMES = {0: "potential_step_cottrell",
              1: "linear_sweep_nernstian",
              2: "linear_sweep_butler_volmer",
              3: "potential_step_butler_volmer"}


def engine_version() -> str:
    return ("Crank-Nicolson 1-D semi-infinite diffusion with potential-step, Nernstian and "
            "implicit-Robin Butler-Volmer electrode boundary conditions")


def diffuse(*, D, C_star, t_total, nx, nt, x_max, boundary, k0=None, alpha=0.5,
            E_of_t=None, E0=0.0, T=298.15, n=1):
    """Crank-Nicolson on [0, x_max].

    Returns (times, surface flux in mol/(m^2 s) positive into the electrode, surface
    concentration, the concentration at the node adjacent to the far wall).

    The far field is Dirichlet at C*. That is the only tractable statement of "semi-infinite"
    on a finite mesh, and it is also the whole reason
    `domain_is_semi_infinite_over_the_experiment` has to exist: the wall does not merely
    fail to be infinitely far away, it actively holds the concentration up at bulk and
    resupplies the electrode across the last few nodes.
    """
    import numpy as np
    from scipy.linalg import solve_banded

    dx = x_max / nx
    dt = t_total / nt
    lam = D * dt / (2.0 * dx * dx)
    C = np.full(nx + 1, C_star, dtype=float)

    ab = np.zeros((3, nx + 1))
    ab[0, 1:] = -lam                # super-diagonal
    ab[1, :] = 1.0 + 2.0 * lam      # main diagonal
    ab[2, :-1] = -lam               # sub-diagonal
    ab[1, 0] = 1.0                  # row 0: the electrode surface, set below
    ab[0, 1] = 0.0
    ab[1, -1] = 1.0                 # row nx: far-field Dirichlet at bulk
    ab[2, -2] = 0.0

    fluxes = np.zeros(nt + 1)
    surface = np.full(nt + 1, C_star)
    ts = np.linspace(0.0, t_total, nt + 1)
    f = n * FARADAY_C_PER_MOL / (GAS_CONSTANT_J_PER_MOL_K * T)

    for step in range(1, nt + 1):
        t = ts[step]
        rhs = np.empty_like(C)
        rhs[1:-1] = C[1:-1] + lam * (C[2:] - 2.0 * C[1:-1] + C[:-2])
        rhs[-1] = C_star
        if boundary == "potential_step":
            rhs[0] = 0.0
        elif boundary == "nernst":
            eta = E_of_t(t) - E0
            # exp overflows for a sweep that starts far positive of E0'; there theta -> inf
            # and the surface concentration is simply bulk, which is what the limit says.
            arg = f * eta
            if arg > 700.0:
                rhs[0] = C_star
            elif arg < -700.0:
                rhs[0] = 0.0
            else:
                theta = math.exp(arg)
                rhs[0] = C_star * theta / (1.0 + theta)
        elif boundary == "butler_volmer":
            # The kinetic surface condition, D (C1 - C0)/dx = kf C0 - kb (C* - C0), enters as
            # an IMPLICIT Robin row solved simultaneously with the interior:
            #
            #     C0 (D/dx + kf + kb) - C1 (D/dx) = kb C*
            #
            # An earlier version instead evaluated C1 at the OLD time level, solved that
            # algebraically for C0, and imposed it as a Dirichlet row. That version was wrong
            # in a way the refinement ladder could not see, and the reference gate is what
            # found it. Its lag error is of order (dt/dx)(dC/dt)/(dC/dx); with the ladder's
            # fixed nt = 5 nx, dt/dx = t_total/(5 x_max) does not contain nx AT ALL, so the
            # error was invariant along the whole ladder -- it showed up as a dependence of
            # the answer on the DOMAIN SPAN, +1.7e-4 at 4 diffusion lengths falling to -1.5e-5
            # at 20, while the published interval shrank by a factor of four across the same
            # ladder and said nothing about it. A ladder that refines dt and dx together
            # cannot measure an error that depends only on their ratio.
            #
            # The Robin row costs nothing -- it is the same single banded solve -- and removes
            # the term entirely, which is why it is the fix rather than Picard-iterating the
            # old boundary.
            eta = E_of_t(t) - E0
            kf = k0 * math.exp(max(min(-alpha * f * eta, 700.0), -700.0))
            kb = k0 * math.exp(max(min((1.0 - alpha) * f * eta, 700.0), -700.0))
            a = D / dx
            ab[1, 0] = a + kf + kb
            ab[0, 1] = -a
            rhs[0] = kb * C_star
        else:
            raise ValueError(f"unknown boundary {boundary!r}")
        C = solve_banded((1, 1), ab, rhs)
        surface[step] = C[0]
        fluxes[step] = D * (C[1] - C[0]) / dx

    return ts, fluxes, surface, float(C[-2])


def _potential(E_start, v, t):
    return E_start - v * t


def body() -> None:
    p = read_params()
    import numpy as np

    mode = int(round(float(p["boundary_condition_code"])))
    D = float(p["diffusion_coefficient_m2_per_s"])
    C_star = float(p["bulk_concentration_mol_per_m3"])
    area = float(p["electrode_area_m2"])
    n = int(round(float(p["electrons_transferred"])))
    T = float(p["temperature_K"])
    v = float(p["scan_rate_V_per_s"])
    E_start = float(p["initial_potential_V"])
    E_final = float(p["final_potential_V"])
    E0 = float(p["formal_potential_V"])
    k0 = float(p["standard_rate_constant_m_per_s"])
    alpha = float(p["transfer_coefficient"])
    sampling_time = float(p["sampling_time_s"])
    step_potential = float(p["step_potential_V"])
    span = float(p["domain_span_in_diffusion_lengths"])
    n0 = max(int(round(float(p["space_nodes"]))), 50)

    is_sweep = mode in (1, 2)
    boundary = {0: "potential_step", 1: "nernst", 2: "butler_volmer",
                3: "butler_volmer"}[mode]
    thermal_V = GAS_CONSTANT_J_PER_MOL_K * T / (n * FARADAY_C_PER_MOL)

    # ------------------------------------------------------------ pre-solver abstention
    # A sweep that runs the wrong way is not a physics contradiction, it is a request this
    # engine cannot answer: the boundary condition above describes the OXIDISED species
    # being consumed as the potential falls, so an anodic programme would drive the flux
    # negative and every physical gate downstream would report a violation for a reason
    # that has nothing to do with physics. Refuse before spending the solve.
    if is_sweep and not (E_start > E_final):
        emit({
            "ok": True,
            "engine_version": engine_version(),
            "observable": {"name": "peak_faradaic_current_A", "value": None, "unit": "A",
                           "uncertainty": {"kind": "not_established",
                                           "basis": "the solver was not invoked"}},
            "gates": [gate("the_sweep_is_cathodic", "envelope", False,
                           f"initial_potential_V = {E_start:.6g} must be POSITIVE of "
                           f"final_potential_V = {E_final:.6g}. This engine solves the "
                           f"reduction of a single oxidised species initially at bulk "
                           f"concentration everywhere, so the potential programme has to "
                           f"sweep downward through E0'. An anodic sweep of the reduced "
                           f"form is the mirror problem and needs the mirror boundary "
                           f"condition, which is not implemented")],
            "diagnostics": {"solver_invoked": False, "mode": MODE_NAMES[mode]},
        })
        return

    t_total = (abs(E_start - E_final) / v) if is_sweep else sampling_time
    diffusion_length = math.sqrt(D * t_total)
    x_max = span * diffusion_length

    # ------------------------------------------------------------------- refinement ladder
    levels = [n0, 2 * n0, 4 * n0]
    currents, coefficients, labels, rungs = [], [], [], []
    peak_potential = float("nan")
    half_peak_potential = float("nan")
    surface_at_peak = float("nan")
    far_field = float("nan")
    peak_index = -1
    steps_total = 0
    charge = float("nan")

    if is_sweep:
        # Randles-Sevcik normalisation: the coefficient is then the 0.4463 of the textbook.
        norm = (n * FARADAY_C_PER_MOL * area * C_star
                * math.sqrt(n * FARADAY_C_PER_MOL * v * D / (GAS_CONSTANT_J_PER_MOL_K * T)))
    else:
        # Cottrell normalisation, evaluated at the sampling time, so the coefficient is the
        # ratio to the exact answer and its reference value is 1 exactly.
        norm = (n * FARADAY_C_PER_MOL * area * C_star
                * math.sqrt(D / (math.pi * t_total)))

    for nx in levels:
        nt = TIMESTEPS_PER_NODE * nx
        if is_sweep:
            programme = lambda t: _potential(E_start, v, t)      # noqa: E731
        elif mode == 3:
            programme = lambda t: step_potential                 # noqa: E731
        else:
            programme = None
        ts, flux, surface, wall = diffuse(
            D=D, C_star=C_star, t_total=t_total, nx=nx, nt=nt, x_max=x_max,
            boundary=boundary, k0=k0, alpha=alpha, E0=E0, T=T, n=n,
            E_of_t=programme)
        if is_sweep:
            j = int(np.argmax(flux))
            current = n * FARADAY_C_PER_MOL * area * float(flux[j])
        else:
            j = len(flux) - 1
            current = n * FARADAY_C_PER_MOL * area * float(flux[-1])
        currents.append(current)
        coefficients.append(current / norm if norm != 0 else float("nan"))
        labels.append(f"space_nodes={nx}, timesteps={nt}")
        rungs.append({"space_nodes": nx, "timesteps": nt,
                      "current_A": current,
                      "dimensionless_coefficient": current / norm if norm else None,
                      "far_field_depletion_fraction":
                          (C_star - wall) / C_star if C_star else None})
        # Everything below is read off the FINEST rung.
        peak_index, steps_total, far_field = j, nt, wall
        surface_at_peak = float(surface[j])
        charge = float(np.trapezoid(flux[:j + 1], ts[:j + 1])) * n * FARADAY_C_PER_MOL * area
        if is_sweep:
            peak_potential = _potential(E_start, v, float(ts[j]))
            half = 0.5 * float(flux[j])
            rising = np.nonzero(flux[:j + 1] >= half)[0]
            half_peak_potential = (_potential(E_start, v, float(ts[int(rising[0])]))
                                   if rising.size else float("nan"))

    best_current = currents[-1]
    best_coefficient = coefficients[-1]
    far_field_depletion = (C_star - far_field) / C_star if C_star else float("nan")

    # -------------------------------------------------------------- Richardson on the ladder
    richardson_coefficient, observed_order = float("nan"), float("nan")
    d1 = coefficients[1] - coefficients[0]
    d2 = coefficients[2] - coefficients[1]
    if d1 != 0.0 and d2 != 0.0 and (d1 / d2) > 1.0:
        observed_order = math.log(d1 / d2) / math.log(2.0)
        richardson_coefficient = coefficients[2] + d2 / (2.0 ** observed_order - 1.0)
    richardson_current = (richardson_coefficient * norm
                          if math.isfinite(richardson_coefficient) else float("nan"))

    # ------------------------------------------------------------------- closed-form limits
    # The step mode's dimensionless heterogeneous rate, k_f sqrt(t/D). Mode 0 imposes a fully
    # driving step, so it is infinite there by construction; mode 3 computes it from the step
    # potential the caller actually chose, which is the whole reason mode 3 exists.
    if mode == 3:
        forward_rate = k0 * math.exp(max(min(-alpha * (step_potential - E0)
                                             * n * FARADAY_C_PER_MOL
                                             / (GAS_CONSTANT_J_PER_MOL_K * T), 700.0), -700.0))
        step_dimensionless_rate = forward_rate * math.sqrt(t_total / D)
    elif mode == 0:
        forward_rate = float("inf")
        step_dimensionless_rate = float("inf")
    else:
        forward_rate = float("nan")
        step_dimensionless_rate = float("nan")

    if mode == 0:
        reference_coefficient = 1.0
        reference_name = ("ratio to the Cottrell current n F A C* sqrt(D/(pi t)), which is "
                          "1 exactly")
    elif mode == 3:
        reference_coefficient = (1.0 if step_dimensionless_rate
                                 >= COTTRELL_LIMIT_DIMENSIONLESS_RATE else None)
        reference_name = ("ratio to the Cottrell current n F A C* sqrt(D/(pi t)), which a "
                          "Butler-Volmer step must reproduce once its own dimensionless rate "
                          "k_f sqrt(t/D) is large")
    elif mode == 1:
        reference_coefficient = RANDLES_SEVCIK_COEFFICIENT
        reference_name = "Randles-Sevcik coefficient 0.4463"
    else:
        lam_ma = k0 / math.sqrt(D * v * n * FARADAY_C_PER_MOL
                                / (GAS_CONSTANT_J_PER_MOL_K * T))
        reference_coefficient = (RANDLES_SEVCIK_COEFFICIENT
                                 if lam_ma >= REVERSIBLE_REFERENCE_LAMBDA else None)
        reference_name = ("Randles-Sevcik coefficient 0.4463, which the Butler-Volmer "
                          "boundary must reproduce in its reversible limit")
    reference_current = (reference_coefficient * norm
                         if reference_coefficient is not None else None)
    matsuda_ayabe_lambda = (k0 / math.sqrt(D * v * n * FARADAY_C_PER_MOL
                                           / (GAS_CONSTANT_J_PER_MOL_K * T))
                            if is_sweep else float("nan"))

    observable_name = ("peak_faradaic_current_A" if is_sweep
                       else "sampled_faradaic_current_A")
    uncert = refinement_uncertainty(currents, labels, observable_name, value=best_current)
    widen_to(uncert, reference_current, richardson_current)

    coefficient_uncert = refinement_uncertainty(
        coefficients, labels, "dimensionless current coefficient",
        value=best_coefficient)

    # -------------------------------------------------------------------------- the gates
    #
    # Only the gates that can actually decide something in THIS mode are emitted. A gate
    # reported `not_applicable` still counts in "all N gates passed" prose and in
    # `escalation_required`; a wave-shape check on a potential step is not a check that
    # abstained, it is a check that does not exist, and the honest way to say so is not to
    # emit it.
    gates = []

    # 1. THE ONE THAT CAN FAIL. Physical span, not node count -- see the module docstring.
    span_ok = span >= REQUIRED_DOMAIN_SPAN_IN_DIFFUSION_LENGTHS
    quiet_ok = (math.isfinite(far_field_depletion)
                and abs(far_field_depletion) <= MAX_FAR_FIELD_DEPLETION)
    ladder_relative = uncert.get("relative_half_width")
    gates.append(gate(
        "domain_is_semi_infinite_over_the_experiment", "numerical",
        span_ok and quiet_ok,
        f"x_max = {x_max:.6g} m is {span:.4g} diffusion lengths sqrt(D t_total) = "
        f"{diffusion_length:.6g} m over the {t_total:.6g} s experiment, and the node next "
        f"to the far wall is depleted by {far_field_depletion:.3e} of bulk. The requirement "
        f"is >= {REQUIRED_DOMAIN_SPAN_IN_DIFFUSION_LENGTHS:g} diffusion lengths AND "
        f"<= {MAX_FAR_FIELD_DEPLETION:g} depletion. Both conditions are about the PHYSICAL "
        f"span of the domain and neither is about the mesh: at a fixed x_max of 0.5 "
        f"diffusion lengths this engine returns a Randles-Sevcik coefficient of 0.482088 "
        f"instead of 0.4463, +8.0 %, and refining the mesh there shrinks the refinement "
        f"ladder (published relative half-width here: "
        f"{ladder_relative if ladder_relative is None else f'{ladder_relative:.3e}'}) "
        f"without moving the bias at all. The wall is a Dirichlet condition holding the "
        f"concentration at bulk, so when it sits inside the diffusion layer it resupplies "
        f"the electrode and the current is biased HIGH"))

    # A wave-shape check is a statement about the COUPLE only if the numerics are sound. On a
    # truncated domain the peak also shifts (8.16 mV at 0.5 diffusion lengths) and the wave
    # also broadens (62.5 mV against 56.5), so the two physical gates below fail -- and
    # `physical` outranks `numerical` in `decide_verdict`, which made a domain-truncation
    # artefact come back as `contradicted`: "reject_candidate_on_this_route", about a couple
    # the run never actually tested. The verdict has to be `inconclusive`, i.e. fix the
    # domain and run it again. So when the semi-infinite gate has failed, every downstream
    # wave-shape check is reported as NUMERICAL. This is the same downgrade
    # `workers/openpnm_transport.py` applies to its closed-form gate when its mesh ladder has
    # not converged, and for the same reason.
    domain_ok = span_ok and quiet_ok
    shape_kind = "physical" if domain_ok else "numerical"
    shape_caveat = ("" if domain_ok else
                    " NOTE: the semi-infinite domain gate FAILED, so this check is recorded "
                    "as `numerical` rather than `physical`. On a truncated domain the peak "
                    "shifts and the wave broadens for a reason that has nothing to do with "
                    "the couple, and calling that a physical contradiction would tell the "
                    "caller to reject a candidate the run never tested. Fix the domain and "
                    "run it again.")

    # 2. The peak has to be a peak, not the end of the window.
    if is_sweep:
        interior = 0 < peak_index < steps_total
        margin_steps = max(2, int(0.02 * steps_total))
        away_from_edges = margin_steps <= peak_index <= steps_total - margin_steps
        gates.append(gate(
            "the_peak_falls_strictly_inside_the_swept_window", "envelope",
            interior and away_from_edges,
            f"the maximum current occurs at step {peak_index} of {steps_total}, "
            f"E_p = {peak_potential:.6g} V, inside the window "
            f"[{E_final:.6g}, {E_start:.6g}] V with E0' = {E0:.6g} V. The margin required "
            f"is {margin_steps} steps ({100 * margin_steps / steps_total:.1f} %) from each "
            f"end. A maximum sitting on an endpoint is not a peak current: it is the last "
            f"value the sweep happened to reach, it carries no wave shape, and reading a "
            f"Randles-Sevcik current or a peak potential off it would be reporting the "
            f"window rather than the couple. The window must open at least "
            f"{6 * thermal_V:.4g} V (6 RT/nF) positive of E0' and close at least "
            f"{4 * thermal_V:.4g} V below it for the wave to be complete"))

    # 3. External confrontation: does the ladder reach the closed form.
    gates.append(reference_gate(
        "the_closed_form_limit_is_reproduced",
        coefficient_uncert,
        reference_coefficient,
        reference_name,
        value=best_coefficient))

    # 4. The wave's own position, against an external number that contains no D, C*, A or v.
    if is_sweep and (mode == 1 or matsuda_ayabe_lambda >= REVERSIBLE_REFERENCE_LAMBDA):
        expected_peak = E0 - REVERSIBLE_PEAK_OFFSET_IN_RT_OVER_NF * thermal_V
        # The sweep resolves the potential to v*dt per step, and the peak's own O(h)
        # discretisation error is larger than that; 3 mV or ten steps, whichever is bigger,
        # is what the measured ladder supports (finest rung: 0.2 mV from the exact value).
        tolerance = max(3.0e-3, 10.0 * v * t_total / steps_total)
        gates.append(gate(
            "the_peak_sits_at_the_reversible_potential", shape_kind,
            abs(peak_potential - expected_peak) <= tolerance,
            f"E_p = {peak_potential:.6g} V against the exact reversible "
            f"E0' - 1.109 RT/nF = {expected_peak:.6g} V, gap "
            f"{1e3 * abs(peak_potential - expected_peak):.3g} mV against a tolerance of "
            f"{1e3 * tolerance:.3g} mV. 1.109 RT/nF is an external number: it depends on "
            f"nothing this caller supplied except n and T, so it cannot be tuned into "
            f"agreement by choosing D, C*, A or v" + shape_caveat))
        width = abs(peak_potential - half_peak_potential)
        expected_width = REVERSIBLE_PEAK_WIDTH_IN_RT_OVER_NF * thermal_V
        gates.append(gate(
            "the_wave_is_as_wide_as_a_reversible_wave", shape_kind,
            math.isfinite(width) and abs(width - expected_width) <= max(4.0e-3,
                                                                       0.08 * expected_width),
            f"|E_p - E_p/2| = {1e3 * width:.4g} mV against the reversible "
            f"2.20 RT/nF = {1e3 * expected_width:.4g} mV. This is a second external number "
            f"independent of the first, and it is the one that moves first when the "
            f"kinetics stop being fast: a quasi-reversible wave broadens. It is a gate only "
            f"in the reversible modes and a diagnostic in the quasi-reversible one, because "
            f"there the broadening is the physics and not an error" + shape_caveat))

    # 4b. Mode 2 below the reversible limit: no closed form exists, so what is testable is
    #     the DIRECTION of the transition, which is still a falsifiable statement.
    if mode == 2 and matsuda_ayabe_lambda < REVERSIBLE_REFERENCE_LAMBDA:
        reversible_current = RANDLES_SEVCIK_COEFFICIENT * norm
        expected_peak = E0 - REVERSIBLE_PEAK_OFFSET_IN_RT_OVER_NF * thermal_V
        moved_negative = peak_potential <= expected_peak + 1.0e-3
        flattened = best_current <= reversible_current * (1.0 + 1.0e-3)
        gates.append(gate(
            "sluggish_kinetics_shift_the_peak_negative_and_lower_it", shape_kind,
            moved_negative and flattened,
            f"Matsuda-Ayabe Lambda = k0/sqrt(D f v) = {matsuda_ayabe_lambda:.4g}, below the "
            f"threshold {REVERSIBLE_REFERENCE_LAMBDA:g} at which this engine is willing to "
            f"assert the reversible closed form (the textbook Matsuda-Ayabe reversibility "
            f"criterion is {MATSUDA_AYABE_REVERSIBLE_LAMBDA:g}, and the measured kinetic "
            f"shortfall at 15 is 0.78 %, well above this scheme's discretisation error), so no closed form "
            f"exists and the testable statement is the direction of the transition. "
            f"E_p = {peak_potential:.6g} V must be at or below the reversible "
            f"{expected_peak:.6g} V, and ip = {best_current:.6g} A must be at or below the "
            f"reversible {reversible_current:.6g} A "
            f"(ratio {best_current / reversible_current:.5f}). Finite interfacial kinetics "
            f"cost overpotential and cannot manufacture current; a solver that returned a "
            f"peak positive of E0' - 1.109 RT/nF, or above the Nernstian peak, would be "
            f"violating the second law of the interface rather than approximating it"
            + shape_caveat))

    # 4c. Mode 3 below the Cottrell limit: same shape of argument as 4b, on the step arm.
    if mode == 3 and step_dimensionless_rate < COTTRELL_LIMIT_DIMENSIONLESS_RATE:
        cottrell_current = norm
        gates.append(gate(
            "sluggish_kinetics_hold_the_sampled_current_below_cottrell", shape_kind,
            best_current <= cottrell_current * (1.0 + 1.0e-3),
            f"the step's own dimensionless rate k_f sqrt(t/D) = "
            f"{step_dimensionless_rate:.4g} (k_f = {forward_rate:.4g} m/s at an overpotential "
            f"of {step_potential - E0:.4g} V) is below the declared Cottrell threshold "
            f"{COTTRELL_LIMIT_DIMENSIONLESS_RATE:g}, so the sampled current is kinetically "
            f"limited and no closed form applies. The testable statement is that "
            f"{best_current:.6g} A must be at or below the diffusion-limited Cottrell "
            f"{cottrell_current:.6g} A (ratio "
            f"{best_current / cottrell_current:.5f}). Finite interfacial kinetics can only "
            f"withhold current, never create it, and a step that fails this is not "
            f"approximating the physics badly, it is inverting it. Note the threshold 10 is "
            f"DECLARED here and not canonical the way Matsuda-Ayabe's 15 is; the number "
            f"itself is published so a reader can re-decide it" + shape_caveat))

    # 5. The concentration field itself.
    concentration_ok = (-1e-9 * max(C_star, 1.0) <= surface_at_peak
                        <= C_star * (1.0 + 1e-9))
    gates.append(gate(
        "the_surface_concentration_stays_between_zero_and_bulk", "physical",
        concentration_ok and best_current >= 0.0,
        f"the surface concentration at the reported point is {surface_at_peak:.6g} mol/m^3 "
        f"in [0, {C_star:.6g}], and the current {best_current:.6g} A is non-negative. A "
        f"single species diffusing to a consuming electrode can neither go negative nor "
        f"exceed bulk anywhere, and a Crank-Nicolson scheme run at too large a Courant-like "
        f"ratio produces exactly that oscillation, so this is where an unstable mesh shows "
        f"up as physics rather than as noise"))

    # 6. Did the ladder measure anything at all.
    informative = bool(ladder_relative is not None and ladder_relative > 1e-9)
    gates.append({
        "name": "the_refinement_ladder_measured_something",
        "kind": "numerical",
        "status": "passed" if informative else "warning",
        "detail": (
            f"relative half-width {ladder_relative if ladder_relative is None else f'{ladder_relative:.3e}'} "
            f"across {len(levels)} rungs, observed order {observed_order:.4g}. "
            + ("The mesh genuinely changes the answer, so the interval is a discretisation "
               "error and the order is measured rather than assumed."
               if informative else
               "That is round-off, not a discretisation error, and a zero-width interval "
               "reads as perfect convergence when what it means is that the knob had no "
               "effect. Do not read this interval as an accuracy claim.")),
    })

    # --------------------------------------------------------------------- diagnostics only
    #
    # The sqrt(v) law is NOT a gate, on purpose. x_max here is specified as a multiple of
    # sqrt(D t_total) and t_total is deltaE/v, so the whole discretisation is scale-invariant
    # in v: the dimensionless coefficient came out 0.444795 at 0.02, 0.1 and 0.5 V/s, to six
    # figures, whatever else is wrong with it. A gate on that identity could not fail, and a
    # gate that cannot fail inflates the "all N gates passed" count while verifying nothing.
    # It is reported as a number instead, where a reader can see it is an identity.
    quadruple_ratio = None
    if mode == 1:
        nt_probe = TIMESTEPS_PER_NODE * n0
        v4 = 4.0 * v
        t4 = abs(E_start - E_final) / v4
        _, flux4, _, _ = diffuse(D=D, C_star=C_star, t_total=t4, nx=n0, nt=nt_probe,
                                 x_max=span * math.sqrt(D * t4), boundary="nernst",
                                 E_of_t=lambda t: _potential(E_start, v4, t),
                                 E0=E0, T=T, n=n)
        _, flux1, _, _ = diffuse(D=D, C_star=C_star, t_total=t_total, nx=n0, nt=nt_probe,
                                 x_max=x_max, boundary="nernst",
                                 E_of_t=lambda t: _potential(E_start, v, t),
                                 E0=E0, T=T, n=n)
        peak4, peak1 = float(np.max(flux4)), float(np.max(flux1))
        quadruple_ratio = peak4 / peak1 if peak1 else None

    secondary = [
        {"name": "dimensionless_current_coefficient", "value": best_coefficient, "unit": "-"},
        {"name": "richardson_extrapolated_coefficient",
         "value": richardson_coefficient, "unit": "-"},
        {"name": "observed_convergence_order", "value": observed_order, "unit": "-"},
        {"name": "closed_form_reference_current_A", "value": reference_current, "unit": "A"},
        {"name": "current_density_A_per_m2",
         "value": best_current / area if area else None, "unit": "A/m^2"},
        {"name": "faradaic_charge_to_the_reported_point_C", "value": charge, "unit": "C"},
        {"name": "experiment_duration_s", "value": t_total, "unit": "s"},
        {"name": "diffusion_layer_thickness_m", "value": diffusion_length, "unit": "m"},
        {"name": "domain_span_m", "value": x_max, "unit": "m"},
        {"name": "far_field_depletion_fraction", "value": far_field_depletion, "unit": "-"},
        # In the SWEEP modes this is a solved quantity. In the potential-step mode it is not:
        # the boundary condition IS C(0, t) = 0, so the published number is that imposed
        # zero and the solver's own return value (order 1e-19 on a bulk of 1, of either
        # sign, from the floating-point arithmetic in solve_banded) is recorded in
        # `diagnostics.potential_step_surface_concentration_returned_by_the_solver`
        # instead. Publishing that last digit as an observable is what the Tier -1 screen
        # then reads as a negative concentration, and a run whose Cottrell ratio is
        # 1.00002 would come back `contradicted` on the sign of a rounding error.
        {"name": "surface_concentration_at_the_reported_point_mol_per_m3",
         "value": (0.0 if mode == 0 else surface_at_peak), "unit": "mol/m^3"},
        {"name": "thermal_potential_RT_over_nF_V", "value": thermal_V, "unit": "V"},
    ]
    if is_sweep:
        secondary.extend([
            {"name": "peak_potential_V", "value": peak_potential, "unit": "V"},
            {"name": "peak_potential_minus_formal_V",
             "value": peak_potential - E0, "unit": "V"},
            {"name": "reversible_peak_potential_V",
             "value": E0 - REVERSIBLE_PEAK_OFFSET_IN_RT_OVER_NF * thermal_V, "unit": "V"},
            {"name": "half_peak_potential_V", "value": half_peak_potential, "unit": "V"},
            {"name": "peak_to_half_peak_separation_V",
             "value": abs(peak_potential - half_peak_potential), "unit": "V"},
            {"name": "reversible_peak_to_half_peak_separation_V",
             "value": REVERSIBLE_PEAK_WIDTH_IN_RT_OVER_NF * thermal_V, "unit": "V"},
            {"name": "matsuda_ayabe_lambda", "value": matsuda_ayabe_lambda, "unit": "-"},
            {"name": "peak_current_ratio_to_reversible_limit",
             "value": (best_current / (RANDLES_SEVCIK_COEFFICIENT * norm)
                       if norm else None), "unit": "-"},
            {"name": "reversible_peak_current_A",
             "value": RANDLES_SEVCIK_COEFFICIENT * norm, "unit": "A"},
        ])
    if quadruple_ratio is not None:
        secondary.append({"name": "peak_current_ratio_at_quadruple_scan_rate",
                          "value": quadruple_ratio, "unit": "-"})
    if not is_sweep:
        cottrell_current = norm
        secondary.extend([
            {"name": "cottrell_ratio",
             "value": best_current / cottrell_current if cottrell_current else None,
             "unit": "-"},
            {"name": "cottrell_current_A", "value": cottrell_current, "unit": "A"},
            {"name": "step_dimensionless_heterogeneous_rate",
             "value": (None if math.isinf(step_dimensionless_rate)
                       else step_dimensionless_rate), "unit": "-"},
            {"name": "step_overpotential_V",
             "value": (step_potential - E0) if mode == 3 else None, "unit": "V"},
            {"name": "forward_rate_constant_at_the_step_potential_m_per_s",
             "value": (None if math.isinf(forward_rate) else forward_rate), "unit": "m/s"},
        ])

    emit({
        "ok": True,
        "engine_version": engine_version(),
        "observable": {
            "name": observable_name,
            "value": best_current,
            "unit": "A",
            "uncertainty": uncert,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": secondary,
            "solver_invoked": True,
            "solver": engine_version(),
            "mode": MODE_NAMES[mode],
            "boundary_condition": boundary,
            "refinement_ladder": rungs,
            "timesteps_per_node": TIMESTEPS_PER_NODE,
            "potential_step_surface_concentration_returned_by_the_solver": (
                None if is_sweep else surface_at_peak),
            "why_the_square_root_law_is_not_a_gate": (
                "x_max is specified as a multiple of sqrt(D t_total) and t_total is "
                "deltaE/v, so the discretisation is scale-invariant in the scan rate and "
                "ip/sqrt(v) is an identity of this scheme rather than a testable claim. "
                "Measured: the dimensionless coefficient is 0.444795 to six figures at "
                "0.02, 0.1 and 0.5 V/s on the same mesh. The ratio at quadrupled scan rate "
                "is published as a number so that a reader can see it is 2 by construction; "
                "a gate on it could not fail, and a gate that cannot fail inflates the "
                "passed count while verifying nothing."),
            "far_field_boundary": (
                "Dirichlet at bulk concentration. This is what makes domain truncation bias "
                "the current HIGH rather than merely blur it, and it is why the semi-infinite "
                "gate is written on the physical span and the measured far-field depletion "
                "instead of on the node count."),
        },
    })


if __name__ == "__main__":
    guard_main(body)
