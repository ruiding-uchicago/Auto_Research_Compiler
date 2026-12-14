#!/usr/bin/env python3
"""Specific contact resistivity of a metal/n-semiconductor Schottky contact, from the
Tsu-Esaki tunnelling integral over a WKB-transmitting depletion barrier.

WHY THIS ENGINE EXISTS
----------------------
`devsim_moscap` solves equilibrium Poisson in a MOS stack and `devsim_fet` sweeps a gate,
but neither of them has a metal/semiconductor junction in it, neither computes a barrier
height or a depletion width at a contact, and -- the part that matters -- there is no
tunnelling integral anywhere in this lane. A grep of `src/`, `workers/` and `tools/` for
`wkb|tsu.?esaki|tunnel|schottky|richardson|contact_resistiv` matches nothing that computes
a transmission probability. So the one number a device engineer actually has to hit when
wiring a device up -- rho_c, the specific contact resistivity, in ohm cm^2 -- could not be
asked of this lane at all. That is the primary observable here.

WHAT IS SOLVED
--------------
For an n-type semiconductor of donor density N_d at temperature T against a metal of
barrier height phi_b:

  1. The bulk Fermi level, self-consistently with incomplete donor ionisation:
         N_c F_{1/2}(eta) = N_d / (1 + 2 exp(eta + E_ion/kT))
     with F_{1/2} the normalised Fermi-Dirac integral (F_{1/2} -> e^eta as eta -> -inf),
     evaluated by 200-node Gauss-Legendre quadrature on the t = sqrt(x) substitution and
     inverted by bisection. xi = kT eta is the Fermi level measured from the bulk
     conduction band edge; it is POSITIVE for a degenerate contact.
  2. The depletion-approximation barrier, U(x) - E_F = -q xi + q(V_bi - V)(1 - x/W)^2 with
     V_bi = phi_b + xi and W = sqrt(2 eps (V_bi - V) / (q N_d^+)).
  3. The WKB transmission through that parabola. For the parabolic barrier the action
     integral is exact in closed form:
         -ln T(E) = (q(V_bi - V)/E_00) * h(a),   a^2 = (E - E_cb)/(q(V_bi - V)),
         h(a) = sqrt(1 - a^2) - a^2 arccosh(1/a),   E_00 = (q hbar/2) sqrt(N_d/(m_t eps)).
     h(0) = 1 recovers the band-edge field-emission exponent qV_bi/E_00 and h(1) = 0
     recovers unit transmission at the barrier top. The closed form is confronted with an
     independent 64-node Gauss-Legendre quadrature of the same action integral (gate
     `the_analytic_wkb_exponent_matches_a_numerical_barrier_quadrature`); measured worst
     relative disagreement over eleven energies on the reference case: 1.1e-16.
  4. The Tsu-Esaki current, transverse momentum integrated out:
         J(V) = (4 pi q m* kT / h^3) Int T_V(E) ln[(1+e^(-E/kT))/(1+e^(-(E+qV)/kT))] dE
     and its zero-bias derivative, which is what rho_c is:
         1/rho_c = dJ/dV|_0 = (4 pi q^2 m* / h^3) Int T(E) f(E - E_F) dE.
     The piece ABOVE the barrier top, where T = 1 identically, is done in closed form --
     kT ln(1 + exp(-E_top/kT)) -- so the quadrature ladder covers only the sub-barrier
     tunnelling piece. That split is also what makes the quadrature reference gate
     possible: setting T = 1 on the same sub-barrier grids has the exact value
     kT[ln(1+e^(-E_cb/kT)) - ln(1+e^(-E_top/kT))].

THE PRIMARY OBSERVABLE AND ITS INTERVAL
---------------------------------------
`specific_contact_resistivity_ohm_cm2`. The published interval is a MEASURED
discretization_interval: the sub-barrier Simpson integral is re-run on three grids
(n/4, n/2, n points) and the interval is the observed spread. MEASURED on the reference
case -- n-Si, phi_b = 0.60 eV, N_d = 1e19 cm^-3, T = 300 K, 1201 points --
rho_c = 5.17589e-04 ohm cm^2 with a ladder of
[5.175909e-04, 5.175896e-04, 5.175893e-04] and a relative half-width of 1.54e-06. That is
the honest answer: this engine is closed-form arithmetic and its discretization error
really is negligible, and the gate below reports the zero-width case as a warning rather
than as perfect convergence.

What is NOT negligible is the sensitivity to the input barrier height: on that same case
+/- 20 meV moves rho_c between 3.331e-04 and 8.048e-04 ohm cm^2, a factor 1.555. That is
published as the secondary `rho_c_sensitivity_to_barrier_height_factor` and NOT as the
interval, because it is the derivative with respect to an input the caller owns, and
publishing it as the uncertainty would tell a reader the solver is converged to that width
when it is converged five orders tighter.

THE FOUR REFERENCE GATES, WITH THE NUMBERS MEASURED
---------------------------------------------------
Each is a verification leg on its own canonical probe and runs on every call, independent
of the caller's parameters, because a gate that only fires in the regime the caller
happened to ask about verifies nothing on the calls that matter.

  1. `thermionic_emission_closed_form_recovered_in_the_te_limit`
     Probe: n-Si, phi_b = 0.60 eV, N_d = 1e15 cm^-3, T = 500 K, where E_00/kT = 0.00914.
     Reference: the exact Richardson thermionic-emission result
     rho_c = k/(q A* T) exp(q phi_b/kT), which the Tsu-Esaki integral reduces to
     analytically when T(E) is a step at the barrier top and f is Boltzmann. Tolerance
     20 %. MEASURED: the full integral gives 1.5975e-03 ohm cm^2 against the closed form's
     1.72126e-03, a ratio of 0.928099, i.e. 7.19 % low -- and 7.19 % of the conductance is
     sub-barrier at this probe, so the residual IS the tunnelling, with the only sign it
     can physically have. The first choice of probe was N_d = 1e17 at the same temperature
     and it was wrong: tunnelling carries 40 % of the conductance there even at
     E_00/kT = 0.091, because the sub-barrier integrand is cut off at
     y_c = ((3/2) E_00 sqrt(V_bi))^(2/3), and that is 22 meV against kT = 43 meV. The TE
     limit needs E_00 sqrt(V_bi) << (2/3) (kT)^(3/2), not merely E_00 << kT.
     WHAT THIS GATE DOES AND DOES NOT CONFRONT, corrected after review: it is the only
     gate that sees the engine's absolute prefactor 4 pi q^3 m*/h^3 at all -- the
     Padovani-Stratton gates below share that prefactor with the engine, so it cancels out
     of them -- but the closed form it is compared against takes A* from the SAME shelf
     entry m_richardson = 0.93 that the engine's prefactor uses. So what is confronted is
     the reduction of the Tsu-Esaki quadrature to the Boltzmann closed form, plus the
     consistency of two spellings of one prefactor; it is NOT a test of the shelf number.
     A mutation substituting the density-of-states mass for the Richardson mass inside the
     engine moves rho_c by 17 % and is caught here and nowhere else (confirmed by
     mutation, twice). A WRONG SHELF VALUE of m_richardson would be caught by nothing, and
     that is listed under WHAT NO GATE CONSTRAINS below. The earlier wording of this
     paragraph -- "the ONLY gate that tests the absolute prefactor" -- overstated it and
     has been removed.
  2. `padovani_stratton_field_emission_asymptote_in_the_degenerate_limit`
     Probe: n-Si, phi_b = 0.60 eV, N_d = 1e20 cm^-3, T = 150 K, where E_00/kT = 9.63 and
     kT/E_t = 0.186. Reference: the Padovani-Stratton field-emission asymptote, obtained by
     linearising the WKB exponent about E_F -- slope 1/E_t with E_t = E_00/arccosh(1/a_F),
     which follows from dchi/dE = arccosh(1/a)/E_00 -- and doing the resulting integral
     exactly, Int exp(E/E_t) f(E) dE = E_t (pi r/sin(pi r)) with r = kT/E_t. Tolerance a
     factor 2. MEASURED: 8.57653e-08 ohm cm^2 against the asymptote's 6.01399e-08
     (E_t = 69.4 meV, T(E_F) = 1.687e-02), a factor 1.426. The residual is the curvature
     the linearisation drops.
  3. `boltzmann_limit_of_the_fermi_integral`
     The Fermi-Dirac inverter is asked for eta at n/N_c = 1e-4, where the exact
     non-degenerate answer is eta = ln(1e-4). Tolerance 1 meV on xi = kT eta.
     MEASURED: 9.14e-07 eV, i.e. 0.000914 meV, at T = 300 K. The same inverter at
     n/N_c = 1 deviates by 9.016 meV, so the gate is not passing by construction -- it is
     passing because 1e-4 really is the Boltzmann regime and 1 is not.
  4. `padovani_stratton_tunnelling_law_at_three_doping_points`
     (renamed after review from `yu_1970_tunnelling_law_at_three_doping_points`, which put
     the words "Yu 1970" into gate_summary and into any multi-engine roll-up, where a
     reader would record "Yu (1970) reproduced". The reference is not Yu's published
     figure; it is the Padovani-Stratton closed form, which is what the new name says. The
     caller-facing tolerance knob keeps its historical key `yu_tolerance_factor` so no
     stored request changes meaning; only the gate name moved.)
     Three doping points, N_d = 6e19, 1e20 and 2e20 cm^-3 at T = 300 K with
     phi_b = 0.60 eV, each confronted with the same closed-form tunnelling law.
     Tolerance a factor 3. MEASURED: 3.353e-07 vs 6.928e-07 (factor 2.066),
     7.290e-08 vs 7.907e-08 (factor 1.085), 1.333e-08 vs 9.961e-09 (factor 1.338).
     NAMED GAP, and it is the honest one: this is the Padovani-Stratton closed form that
     Yu (1970) evaluated numerically for silicon, NOT three values digitised off Yu's
     figure. Digitised figure points are what the task asked for and they are not in this
     file, because hardcoding three numbers to two significant figures that I cannot check
     against the paper would put a fabricated benchmark behind a passing gate. The order of
     magnitude the engine lands on -- 7.3e-08 ohm cm^2 for n-Si at phi_b = 0.60 eV and
     N_d = 1e20 cm^-3 -- is where the silicide-on-n+-Si literature sits, and that is a
     consistency remark rather than a gate.

  5. `the_tunnelling_energy_scale_agrees_with_the_depletion_field`
     ADDED AFTER REVIEW, and it exists because of a hole the reviewer found: gates (2) and
     (4) build their reference from the engine's own `bar['E00_eV']` -- it appears in
     T_F = exp(-(V_bi/E_00) h(a_F)) and again in E_t = E_00/arccosh(1/a_F) -- so a scale
     error in E_00 propagates into both sides and cancels. Multiplying E_00 by 1.3 on the
     one line in `barrier_state()` moved rho_c from 5.175893e-04 to 6.184817e-05 ohm cm^2,
     a factor 8.37, with 16 of 16 applicable gates passing and the verdict still
     `supported`. Gates (2) and (4) confront the SHAPE of T(E), not the SCALE of E_00.
     The independent route: E_00 = (q hbar/2) sqrt(N_d^+/(m_t eps)) can be re-derived from
     the depletion electrostatics instead, as
         E_00 = (hbar/2) E_max sqrt(q / (2 m_t V_bi)),
     because the depletion field E_max = 2 V_bi/W with W = sqrt(2 eps V_bi/(q N_d^+))
     satisfies E_max^2 = 2 q N_d^+ V_bi/eps, which turns the second expression into the
     first identically. The two spellings share NO line of code: the reference is built
     from `peak_field_V_per_m` and `V_bi_V`, which come from W, and never reads
     `E00_eV`. The identity is exact, so the gate is tight: MEASURED, the two routes agree to
     0.0 relative on the reference case (the two arithmetic paths happen to round to the
     same double there) and to 4.1e-16 worst over 540 combinations of material, doping,
     temperature, barrier and image-force setting, against a default tolerance of 1e-12.
     The 1.3x E_00 mutation fails it with a relative disagreement of 2.308e-01 = 0.3/1.3,
     and the run comes out `inconclusive` with escalation_required = True. The knob is
     failable in its own right as well: at N_d = 6e18 cm^-3 the disagreement is 2.27e-16,
     so `e00_field_consistency_tolerance = 1e-16` fails the gate there.
     WHAT IT DOES NOT COVER: m_tunnel enters BOTH spellings from the same shelf entry, so
     a wrong tunnelling mass, or a caller's `tunnelling_mass_override`, changes both sides
     together and is invisible here too. That residue is not gated by anything and is
     stated under WHAT NO GATE CONSTRAINS below.

WHETHER THE GATES ACTUALLY BITE, MEASURED BY MUTATION
----------------------------------------------------
Reading a gate list does not establish that any of it is load-bearing, so mutations were
injected into copies of this file and the reference case re-run on each. Seven distinct
code mutations have now been tried, five by the builder and two more by an independent
reviewer; six are caught, and the SPREAD of which gate catches which is the useful part:

  flip the sign of h(a)            -> contradicted; caught by the WKB quadrature gate, the
                                      rectification gate and all three tunnelling gates
  halve the WKB action             -> inconclusive; caught ONLY by the two degenerate gates
                                      (2) and (4). The TE probe cannot see it -- it has
                                      almost no tunnelling to get wrong.
  halve h(a) alone                 -> caught by (2) and (4), but only because the
                                      reference's slope is spelled arccosh(1/a_F) rather
                                      than through h_of_a, so the reference does not follow
                                      the mutation. That is a shape check, not a scale one.
  m_dos for m_richardson in C_G    -> inconclusive; caught ONLY by gate (1), as above
  drop the exact above-barrier term -> inconclusive; caught ONLY by gate (1). It moves the
                                      reference case by 1.7e-05 relative, because 99.998 %
                                      of that case's conductance is sub-barrier.
  remove the Mott donor narrowing  -> out_of_scope; caught by the freeze-out gate and by
                                      gates (2) and (4), which is how that defect was found
  multiply E_00 by 1.3             -> WAS CAUGHT BY NOTHING (16/16 passing, `supported`,
                                      rho_c wrong by a factor 8.37: 6.184817e-05 instead of
                                      5.175893e-04). It is now caught by gate (5), which
                                      fails with a 2.308e-01 relative disagreement, and the
                                      verdict becomes `inconclusive` with
                                      escalation_required = True.
  scale m_tunnel (or the caller's `tunnelling_mass_override`) -> STILL CAUGHT BY NOTHING.
                                      No gate constrains it; see WHAT NO GATE CONSTRAINS.

WHAT WOULD MAKE THIS WRONG, AND IS THEREFORE GATED
--------------------------------------------------
  - a barrier larger than the band gap, which is not a Schottky contact on this carrier at
    all but an inversion layer with hole injection this engine has no equation for;
  - phi_b below the bulk Fermi level, which is an ACCUMULATION contact: V_bi <= 0, the
    depletion approximation has no depletion region to approximate, and W is imaginary;
  - Boltzmann statistics asserted by the caller in a degenerate bulk, where they
    overestimate n and therefore misplace E_F and the whole barrier;
  - donor freeze-out, which at low T leaves N_d^+ far below N_d so that both E_00 and W
    belong to a doping the sample does not have;
  - a bulk too degenerate for a rigid parabolic band. MEASURED, with the numbers corrected
    after review: n-Si at N_d = 2e21 cm^-3 and 300 K refuses at eta = 20.5 (an earlier
    write-up of this engine reported 6.9 for this case, which was wrong), and n-GaAs at
    N_d = 5e18 cm^-3 and 300 K refuses at eta = 6.016 (reported as 5.9, also wrong). Both
    return `out_of_scope` with no observable and raise nothing;
  - a depletion region thicker than the epilayer, where the bulk boundary condition this
    barrier profile assumes does not exist;
  - image-force lowering large enough to consume the barrier;
  - an energy grid too coarse to resolve the tunnelling integrand;
  - the analytic zero-bias conductance disagreeing with a central finite difference of the
    full bias-dependent current, which is the one check that exercises both code paths.
    MEASURED on the reference case: 6.0e-05 relative, which is the O(dV^2) truncation of
    the difference itself and not a disagreement about physics.

WHAT NO GATE CONSTRAINS (written down because the alternative is a reader assuming the
gate list is exhaustive)
-------------------------------------------------------------------------------------
  - THE ABSOLUTE SCALE OF E_00, i.e. of the tunnelling mass m_tunnel. Gate (5) above ties
    E_00 to the depletion field, but m_tunnel enters that reference too, so the pair moves
    together. Nothing here confronts the shelf value 0.19 m0 for silicon, and nothing
    confronts a caller's `tunnelling_mass_override`. The leverage is extreme and
    exponential: MEASURED, m_tunnel -> 5.0 m0 (the hard bound of the override) takes the
    reference case from 5.175893e-04 to 3.5561 ohm cm^2, four orders of magnitude, with all
    17 applicable gates -- including gate (5) -- passing and the verdict `supported`; and a mere 1.3x error in
    E_00 is worth a factor 8.4 in rho_c. A plausible 30 % disagreement between two
    published tunnelling masses is therefore worth almost an order of magnitude in the
    published observable and no gate in this engine will say a word about it. There is no
    independent route available: E_00 is defined by that mass, both the Padovani-Stratton
    reference and the field identity read the same shelf entry, and this lane holds no
    measured rho_c datum to confront. The honest statement is that the number is an input
    of the shelf, the override exposes it on purpose, and the reader owns it.
  - THE SHELF VALUES THEMSELVES, for the same reason one level up: m_richardson sets both
    the engine's prefactor and gate (1)'s closed form, m_dos sets N_c on both sides of the
    Fermi-integral gate, and eps_r and the band gap are not confronted at all. Gate (1)
    catches an inconsistency between two spellings of the prefactor; it cannot catch a
    wrong table entry.
  - THE 1e-4 ESCAPE INSIDE `reference_gate`. `the_supply_function_quadrature_matches_its_
    closed_form` is routed through `_wire.reference_gate`, whose `below_reference_precision`
    branch passes any disagreement at or below one part in ten thousand without asking the
    ladder anything. An independent reviewer injected a 1e-5 relative error into the T = 1
    quadrature and the gate passed; a 50 % error fails it. So that gate is a check at the
    1e-4 level and not at the level of the quadrature's real precision, which is 1e-12 or
    better. `_wire.py` is a shared file this engine may not edit; the change it would need
    is written down in _registry_fragments/schottky_contact_transport.py under
    SHARED_FILE_EDITS.

WHAT IS NOT IN HERE
-------------------
The donor ionisation is the Pearson-Bardeen narrowing E_ion(N) = E_ion(0)[1 -
(N/N_Mott)^(1/3)] with full ionisation asserted above N_Mott, and that assertion puts a
STEP in N_d^+/N_d at N_Mott -- 0.83 just below it and 1.00 just above, for silicon. It is a
real discontinuity in the model. It is left visible rather than smoothed because the
alternative, a fixed donor level, is not a smoother approximation but a wrong one: it
reported a degenerate 1e19 cm^-3 silicon contact as two thirds frozen out at room
temperature and took two of the four reference gates down with it.

No barrier-height model: phi_b is an input. A Schottky-Mott or a charge-neutrality-level
pinning branch would need the metal work function AND a pinning factor S, i.e. a
two-parameter relation, and the cross-parameter gate for that lives in
`cross_parameter_gates()` in src/lane.py, which this engine is not allowed to touch. The
branch is left out rather than half-wired; the edit it would need is written down in
_registry_fragments/schottky_contact_transport.py under DEFERRED_SHARED_FILE_EDITS.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np                                                         # noqa: E402
from scipy.integrate import simpson                                        # noqa: E402
from scipy.optimize import brentq                                          # noqa: E402

from _wire import (emit, gate, guard_main, not_established, read_params,   # noqa: E402
                   reference_gate, refinement_uncertainty)

ENGINE_VERSION = ("from-scratch Tsu-Esaki tunnelling integral over a closed-form WKB "
                  "parabolic depletion barrier, with a self-consistent Fermi-Dirac bulk; "
                  "numpy and scipy only, no device simulator is invoked anywhere")

# --------------------------------------------------------------------------- constants
Q = 1.602176634e-19
H = 6.62607015e-34
HBAR = H / (2.0 * math.pi)
KB = 1.380649e-23
M0 = 9.1093837015e-31
EPS0 = 8.8541878128e-12
KB_EV = KB / Q
# N_c = 2 (2 pi m kT / h^2)^{3/2}; this is the coefficient with m in units of m0 and T in K.
NC_COEFF = 2.0 * (2.0 * math.pi * M0 * KB / H ** 2) ** 1.5
DONOR_DEGENERACY = 2.0

# Materials shelf. `m_richardson` is the effective mass that reproduces the accepted
# Richardson constant A* = 120.17 (m/m0) A cm^-2 K^-2 for that semiconductor, which is a
# tabulated transport constant and not a computed band mass -- it is named separately from
# `m_dos` (which sets N_c) and `m_tunnel` (which sets E_00) precisely so a reader can see
# that three different masses enter three different places and none of them is derived
# here. 4H-SiC's tunnelling mass is the least certain entry in the table.
MATERIALS = {
    0: {"name": "n-Si", "eps_r": 11.7, "m_dos": 1.09, "m_tunnel": 0.19,
        "m_richardson": 0.93, "band_gap_eV": 1.12, "donor_ionisation_eV": 0.045,
        "mott_density_cm3": 3.0e18, "donor": "phosphorus"},
    1: {"name": "n-GaAs", "eps_r": 12.9, "m_dos": 0.067, "m_tunnel": 0.067,
        "m_richardson": 0.068, "band_gap_eV": 1.424, "donor_ionisation_eV": 0.0058,
        "mott_density_cm3": 1.0e16, "donor": "silicon"},
    2: {"name": "n-Ge", "eps_r": 16.0, "m_dos": 0.56, "m_tunnel": 0.12,
        "m_richardson": 0.55, "band_gap_eV": 0.661, "donor_ionisation_eV": 0.0128,
        "mott_density_cm3": 2.0e17, "donor": "phosphorus"},
    3: {"name": "n-In0.53Ga0.47As", "eps_r": 13.9, "m_dos": 0.041, "m_tunnel": 0.041,
        "m_richardson": 0.041, "band_gap_eV": 0.74, "donor_ionisation_eV": 0.002,
        "mott_density_cm3": 5.0e15, "donor": "silicon"},
    4: {"name": "n-4H-SiC", "eps_r": 9.76, "m_dos": 0.77, "m_tunnel": 0.29,
        "m_richardson": 1.21, "band_gap_eV": 3.23, "donor_ionisation_eV": 0.065,
        "mott_density_cm3": 2.0e19, "donor": "nitrogen"},
}
MATERIAL_CODE_MAX = max(MATERIALS)

# Gauss-Legendre nodes, fixed so the answer is deterministic. 200 for the Fermi integral
# (whose integrand is smooth after the t = sqrt(x) substitution), 64 for the WKB action
# cross-check (which reaches machine precision there).
_FERMI_NODES, _FERMI_WEIGHTS = np.polynomial.legendre.leggauss(200)
_WKB_NODES, _WKB_WEIGHTS = np.polynomial.legendre.leggauss(64)

# The canonical verification probes. Fixed, caller-independent, and run on every call.
TE_PROBE = {"material": 0, "phi_b": 0.60, "Nd_cm3": 1.0e15, "T": 500.0}
FE_PROBE = {"material": 0, "phi_b": 0.60, "Nd_cm3": 1.0e20, "T": 150.0}
YU_PROBE = {"material": 0, "phi_b": 0.60, "T": 300.0,
            "Nd_cm3": (6.0e19, 1.0e20, 2.0e20)}
BOLTZMANN_PROBE_RATIO = 1.0e-4
PROBE_GRID_POINTS = 2001


# ------------------------------------------------------------------ Fermi-Dirac statistics
def fermi_half(eta: float) -> float:
    """Normalised Fermi-Dirac integral F_{1/2}, with F_{1/2}(eta) -> exp(eta) as eta -> -inf.

    F_{1/2}(eta) = (2/sqrt(pi)) Int_0^inf sqrt(x)/(1+exp(x-eta)) dx, substituted x = t^2
    so the sqrt at the origin disappears and fixed-order Gauss-Legendre is exact enough.
    The upper limit is where exp(-(t^2-eta)) has fallen below e^-60.
    """
    top = math.sqrt(max(eta, 0.0) + 60.0)
    t = 0.5 * top * (_FERMI_NODES + 1.0)
    w = 0.5 * top * _FERMI_WEIGHTS
    z = t * t - eta
    # 1/(1+e^z) written so that a large positive z underflows instead of overflowing.
    occ = np.where(z > 0.0, np.exp(-np.clip(z, 0.0, 700.0)) / (1.0 + np.exp(-np.clip(z, 0.0, 700.0))),
                   1.0 / (1.0 + np.exp(np.clip(z, -700.0, 0.0))))
    return float(4.0 / math.sqrt(math.pi) * np.sum(w * t * t * occ))


def invert_fermi_half(ratio: float) -> float:
    """eta such that F_{1/2}(eta) = ratio = n/N_c."""
    if ratio <= 0.0:
        raise ValueError(f"n/N_c must be positive, got {ratio!r}")
    lo, hi = -120.0, 5.0
    while fermi_half(hi) < ratio:
        hi += 20.0
        if hi > 400.0:
            raise ValueError(f"n/N_c = {ratio:g} is beyond the inverter's range")
    return float(brentq(lambda e: fermi_half(e) - ratio, lo, hi, xtol=1e-13, rtol=1e-14))


def donor_ionisation_eV(mat: dict, Nd_cm3: float) -> float:
    """Donor level measured from the band edge, narrowed by impurity-band formation.

    THIS IS NOT COSMETIC, and leaving it out was the first defect a real run exposed. The
    textbook N_d^+ = N_d/(1 + 2 exp((E_F - E_d)/kT)) with a FIXED donor level returns
    N_d^+/N_d = 0.384 for phosphorus in silicon at 1e19 cm^-3 and 300 K, i.e. it claims a
    degenerately doped contact is two thirds frozen out at room temperature, which is false
    and which took the field-emission probes out of the degenerate regime entirely -- three
    of the four reference gates failed on it. The physical reason the naive formula is wrong
    is that the donor level does not stay put: the impurity wavefunctions overlap and the
    level broadens into a band that merges with the conduction band edge at the Mott
    density. The Pearson-Bardeen linear-in-N^{1/3} narrowing, written here as
    E_ion(N) = E_ion(0) [1 - (N/N_Mott)^{1/3}] clipped at zero, is the standard form, and
    with N_Mott = 3e18 cm^-3 for phosphorus in silicon it reproduces the accepted
    3.1e-8 eV cm slope. Above N_Mott the donors are ionised by construction, which is what
    a degenerate semiconductor does.
    """
    ratio = max(float(Nd_cm3), 0.0) / mat["mott_density_cm3"]
    return mat["donor_ionisation_eV"] * max(0.0, 1.0 - ratio ** (1.0 / 3.0))


def _ionised_donors(eta: float, Nd_m3: float, eta_donor: float,
                   level_has_merged: bool) -> float:
    """N_d^+ = N_d / (1 + g exp(eta + E_ion/kT)); underflows to zero, never overflows.

    `level_has_merged` is the second half of the Mott fix and it is not optional either.
    Narrowing E_ion to zero is not enough on its own: with E_ion = 0 and the spin
    degeneracy g = 2 still in place, the formula returns N_d^+/N_d = 1/(1 + 2 e^eta), which
    is 0.664 for silicon at 1e19 cm^-3 and 300 K -- it still claims a third of the donors
    in a degenerately doped contact are neutral, and that was enough on its own to leave
    E_00/kT at 3.8 instead of 9.6 on the field-emission probe and to push two of the four
    reference gates out. Once the impurity band has merged with the conduction band there
    is no localised donor state left to be occupied and the two-level occupation formula is
    not describing anything, so above N_Mott the donors are fully ionised by construction.
    The price is a step in N_d^+/N_d at N_Mott -- 0.83 just below, 1.00 just above for
    silicon -- which is a real discontinuity in the model and is named in the exclusions
    rather than smoothed over.
    """
    if level_has_merged:
        return Nd_m3
    z = eta + eta_donor
    if z > 700.0:
        return 0.0
    return Nd_m3 / (1.0 + DONOR_DEGENERACY * math.exp(z))


def bulk_state(mat: dict, Nd_cm3: float, T: float, boltzmann: bool) -> dict:
    """Self-consistent bulk Fermi level with incomplete donor ionisation."""
    kT = KB_EV * T
    Nc = NC_COEFF * (mat["m_dos"] * T) ** 1.5           # m^-3
    Nd = Nd_cm3 * 1.0e6                                  # m^-3
    E_ion = donor_ionisation_eV(mat, Nd_cm3)
    merged = E_ion <= 0.0
    eta_donor = E_ion / kT

    def density(eta: float) -> float:
        if boltzmann:
            return Nc * math.exp(min(eta, 700.0))
        return Nc * fermi_half(eta)

    def residual(eta: float) -> float:
        return density(eta) - _ionised_donors(eta, Nd, eta_donor, merged)

    lo, hi = -150.0, 5.0
    while residual(hi) < 0.0:
        hi += 20.0
        if hi > 400.0:
            raise ValueError("the bulk Fermi level did not bracket")
    eta = float(brentq(residual, lo, hi, xtol=1e-13, rtol=1e-14))
    n = density(eta)
    return {"eta": eta, "kT_eV": kT, "Nc_m3": Nc, "Nd_m3": Nd,
            "donor_ionisation_eV": E_ion, "donor_level_merged": merged,
            "n_m3": n, "xi_eV": kT * eta,
            "ionised_fraction": (n / Nd) if Nd > 0 else float("nan"),
            "statistics": "Boltzmann" if boltzmann else "Fermi-Dirac"}


# ------------------------------------------------------------------ the barrier
def barrier_state(mat: dict, bulk: dict, phi_b: float, image_force: bool) -> dict:
    """Depletion-approximation barrier at zero bias, optionally image-force lowered.

    E_00 and W both use N_d^+ = n, the ionised donor density, not the nominal N_d: a
    frozen-out sample has the barrier of the doping it actually has ionised. The
    consequence is that the freeze-out gate and E_00 are talking about the same number.
    """
    eps = mat["eps_r"] * EPS0
    n = bulk["n_m3"]
    E00 = 0.5 * HBAR * math.sqrt(Q * Q * n / (mat["m_tunnel"] * M0 * eps)) / Q  # eV
    phi_eff = float(phi_b)
    dphi = 0.0
    for _ in range(4):
        V_bi = phi_eff + bulk["xi_eV"]
        if V_bi <= 0.0:
            break
        W = math.sqrt(2.0 * eps * V_bi / (Q * n))
        field = 2.0 * V_bi / W
        dphi = math.sqrt(Q * field / (4.0 * math.pi * eps)) if image_force else 0.0
        phi_eff = float(phi_b) - dphi
    V_bi = phi_eff + bulk["xi_eV"]
    W = math.sqrt(2.0 * eps * V_bi / (Q * n)) if V_bi > 0.0 else float("nan")
    field = (2.0 * V_bi / W) if V_bi > 0.0 else float("nan")
    # The lowering that WOULD apply, reported even when it is not applied, so the gate
    # below has something to test either way.
    dphi_nominal = (math.sqrt(Q * field / (4.0 * math.pi * eps))
                    if (V_bi > 0.0 and math.isfinite(field)) else float("nan"))
    return {"phi_b_input_eV": float(phi_b), "phi_b_effective_eV": phi_eff,
            "image_force_lowering_eV": dphi_nominal, "image_force_applied": bool(image_force),
            "V_bi_V": V_bi, "depletion_width_m": W, "peak_field_V_per_m": field,
            "E00_eV": E00, "E_cb_eV": -bulk["xi_eV"], "eps": eps}


def e00_from_depletion_field_eV(mat: dict, bar: dict) -> float:
    """E_00 re-derived from the depletion FIELD instead of from the donor density.

    This is the second route that gate `the_tunnelling_energy_scale_agrees_with_the_
    depletion_field` needs, and it exists because the two Padovani-Stratton reference gates
    cannot see a scale error in E_00: they build their reference out of the engine's own
    E_00, so it cancels. Multiplying E_00 by 1.3 in `barrier_state()` moved rho_c by a
    factor 8.37 with every gate still passing.

    The identity used here:
        E_max = 2 V_bi / W  and  W = sqrt(2 eps V_bi / (q N_d^+))
        =>  E_max^2 = 2 q N_d^+ V_bi / eps
        =>  (hbar/2) E_max sqrt(q / (2 m_t V_bi)) = (q hbar/2) sqrt(N_d^+/(m_t eps)) = E_00
    so the two spellings are exactly equal, to floating point, and the one written here
    reads only `peak_field_V_per_m` and `V_bi_V` -- both of which come from W -- and never
    touches `E00_eV`. A mis-scaled or mis-spelled E_00 line therefore shows up as a
    disagreement, while the shared m_tunnel cancels and is excluded in the docstring.
    """
    V_bi = bar["V_bi_V"]
    field = bar["peak_field_V_per_m"]
    if not (math.isfinite(V_bi) and math.isfinite(field)) or V_bi <= 0.0:
        return float("nan")
    return 0.5 * HBAR * field * math.sqrt(Q / (2.0 * mat["m_tunnel"] * M0 * V_bi)) / Q


def h_of_a(a):
    """h(a) = sqrt(1-a^2) - a^2 arccosh(1/a); h(0) = 1, h(1) = 0."""
    a = np.clip(np.asarray(a, dtype=float), 0.0, 1.0)
    root = np.sqrt(np.clip(1.0 - a * a, 0.0, None))
    safe = np.where(a > 0.0, a, 1.0)
    term = np.where(a > 0.0, a * a * np.log((1.0 + root) / safe), 0.0)
    return root - term


def wkb_action_numeric(a: float) -> float:
    """Int_{a}^{1} sqrt(s^2 - a^2) ds by quadrature, which equals h(a)/2.

    Substituted s = a + (1-a) v^2, which removes the square-root turning point at s = a
    and leaves 2(1-a)^{3/2} v^2 sqrt(2a + (1-a) v^2) on v in [0, 1]. Independent of the
    closed form it is checked against: nothing in this function calls h_of_a.
    """
    a = float(min(max(a, 0.0), 1.0))
    if a >= 1.0:
        return 0.0
    v = 0.5 * (_WKB_NODES + 1.0)
    w = 0.5 * _WKB_WEIGHTS
    integrand = 2.0 * (1.0 - a) ** 1.5 * v * v * np.sqrt(2.0 * a + (1.0 - a) * v * v)
    return float(np.sum(w * integrand))


def transmission(E_eV, bar: dict, V: float = 0.0):
    """WKB transmission through the parabolic barrier at applied bias V (volts)."""
    V_bi = bar["V_bi_V"] - V
    E_cb = bar["E_cb_eV"]
    E = np.asarray(E_eV, dtype=float)
    if V_bi <= 0.0:
        return np.ones_like(E)
    a = np.sqrt(np.clip((E - E_cb) / V_bi, 0.0, 1.0))
    chi = (V_bi / bar["E00_eV"]) * h_of_a(a)
    return np.exp(-np.clip(chi, 0.0, 700.0))


def _fermi(E_eV, kT: float):
    z = np.asarray(E_eV, dtype=float) / kT
    out = np.empty_like(z)
    pos = z > 0.0
    ez = np.exp(-np.clip(np.abs(z), 0.0, 700.0))
    out[pos] = ez[pos] / (1.0 + ez[pos])
    out[~pos] = 1.0 / (1.0 + ez[~pos])
    return out


def _odd(n: int) -> int:
    n = max(int(n), 21)
    return n if n % 2 == 1 else n + 1


def supply_above_barrier(E_top: float, kT: float) -> float:
    """Int_{E_top}^{inf} f(E) dE in eV, exactly: kT ln(1 + exp(-E_top/kT))."""
    return kT * float(np.logaddexp(0.0, -E_top / kT))


def conductance_integral(bar: dict, kT: float, npts: int) -> dict:
    """Int T(E) f(E) dE over the sub-barrier window (Simpson) plus the exact tail.

    The window is [E_cb, E_top]. Above E_top the transmission is unity identically, so
    that piece is a closed form and is not on the refinement ladder at all -- which is
    also why the ladder is a statement about the tunnelling integral and nothing else.
    """
    E_cb, E_top = bar["E_cb_eV"], bar["phi_b_effective_eV"]
    n = _odd(npts)
    if E_top <= E_cb:
        tunnel = 0.0
        ideal = 0.0
    else:
        E = np.linspace(E_cb, E_top, n)
        f = _fermi(E, kT)
        tunnel = float(simpson(transmission(E, bar) * f, x=E))
        # The same grid with T == 1, whose exact value is known in closed form. This is
        # the quadrature reference, and it is the reason the grid ladder is confrontable.
        ideal = float(simpson(f, x=E))
    above = supply_above_barrier(E_top, kT)
    ideal_exact = kT * (float(np.logaddexp(0.0, -E_cb / kT))
                        - float(np.logaddexp(0.0, -E_top / kT)))
    return {"grid_points": n, "tunnelling_eV": tunnel, "above_barrier_eV": above,
            "total_eV": tunnel + above,
            "ideal_window_quadrature_eV": ideal, "ideal_window_exact_eV": ideal_exact}


def conductance_prefactor(mat: dict) -> float:
    """C_G in S m^-2 per eV: 4 pi q^3 m* / h^3, so that 1/rho_c = C_G Int T f dE[eV]."""
    return 4.0 * math.pi * Q ** 3 * mat["m_richardson"] * M0 / H ** 3


def richardson_constant(mat: dict) -> float:
    """A* in A m^-2 K^-2."""
    return 4.0 * math.pi * Q * mat["m_richardson"] * M0 * KB ** 2 / H ** 3


def rho_c_ohm_cm2(mat: dict, bar: dict, kT: float, npts: int) -> tuple[float, dict]:
    parts = conductance_integral(bar, kT, npts)
    G = conductance_prefactor(mat) * parts["total_eV"]        # S/m^2
    return (float("inf") if G <= 0.0 else 1.0e4 / G), parts


def current_density_A_per_cm2(mat: dict, bar: dict, kT: float, V: float,
                             npts: int) -> float:
    """Full Tsu-Esaki J(V). Forward bias is V > 0 (electrons flowing semiconductor -> metal)."""
    V_bi = bar["V_bi_V"] - V
    E_cb = bar["E_cb_eV"]
    E_top = E_cb + V_bi
    n = _odd(npts)
    # J[A/m^2] = (4 pi q m kT_J / h^3) * q * Int T L dE[eV] with L dimensionless, and
    # kT_J = kT_eV q, so the coefficient is 4 pi q^3 m kT_eV / h^3 -- which is exactly
    # conductance_prefactor() times kT_eV, as dJ/dV = G requires.
    coeff = conductance_prefactor(mat) * kT

    def supply(E):
        return (np.logaddexp(0.0, -np.asarray(E, dtype=float) / kT)
                - np.logaddexp(0.0, (-V - np.asarray(E, dtype=float)) / kT))

    total = 0.0
    if E_top > E_cb:
        E = np.linspace(E_cb, E_top, n)
        total += float(simpson(transmission(E, bar, V=V) * supply(E), x=E))
    # Above the barrier T == 1; integrate far enough that the supply function has died.
    hi = E_top + 60.0 * kT + max(V, 0.0)
    E = np.linspace(E_top, hi, n)
    total += float(simpson(supply(E), x=E))
    return coeff * total * 1.0e-4                  # A/cm^2


# ------------------------------------------------------------------ closed-form references
def thermionic_rho_c_ohm_cm2(mat: dict, phi_b: float, T: float) -> float:
    """Richardson thermionic emission: rho_c = k/(q A* T) exp(q phi_b / kT)."""
    A = richardson_constant(mat)
    return 1.0e4 * KB / (Q * A * T) * math.exp(phi_b / (KB_EV * T))


def padovani_stratton_rho_c_ohm_cm2(mat: dict, bulk: dict, bar: dict) -> tuple:
    """Field-emission asymptote: linearise -ln T about E_F, integrate exactly.

    dchi/dE = arccosh(1/a)/E_00, so T(E) ~ T(E_F) exp((E - E_F)/E_t) with
    E_t = E_00/arccosh(1/a_F). Then Int exp(E/E_t) f(E) dE = E_t (pi r / sin(pi r)) with
    r = kT/E_t, exactly, for r < 1. Returns (rho_c, E_t, r, T_at_EF) or (None, ...) when
    the asymptote does not exist: it needs occupied states at E_F above the bulk band edge
    (a degenerate bulk) and it needs kT < E_t.
    """
    kT, E_cb, V_bi, E00 = bulk["kT_eV"], bar["E_cb_eV"], bar["V_bi_V"], bar["E00_eV"]
    if E_cb >= 0.0 or V_bi <= 0.0:
        return None, None, None, None, "E_F is below the bulk conduction band edge, so there is no degenerate field-emission window"
    a_F = math.sqrt(min(-E_cb / V_bi, 1.0))
    if not (0.0 < a_F < 1.0):
        return None, None, None, None, f"a_F = {a_F:g} is outside (0, 1)"
    slope = math.acosh(1.0 / a_F)
    E_t = E00 / slope
    r = kT / E_t
    if r >= 0.98:
        return None, E_t, r, None, f"kT/E_t = {r:.4g} is not below one, so this is thermionic-field and not field emission"
    T_F = math.exp(-min((V_bi / E00) * float(h_of_a(a_F)), 700.0))
    integral = E_t * (math.sin(math.pi * r) / (math.pi * r))
    G = conductance_prefactor(mat) * T_F * integral
    return 1.0e4 / G, E_t, r, T_F, ""


def _probe(material_code: int, phi_b: float, Nd_cm3: float, T: float) -> tuple:
    mat = MATERIALS[material_code]
    bulk = bulk_state(mat, Nd_cm3, T, boltzmann=False)
    bar = barrier_state(mat, bulk, phi_b, image_force=False)
    rho, parts = rho_c_ohm_cm2(mat, bar, bulk["kT_eV"], PROBE_GRID_POINTS)
    return mat, bulk, bar, rho, parts


def verification_legs(tol_te: float, tol_fe: float, tol_yu: float,
                      tol_boltz: float) -> tuple[list, dict]:
    """The four reference gates, on fixed probes, independent of the caller's request."""
    gates, notes = [], {}

    # 1 -- thermionic-emission closed form in the TE limit.
    mat, bulk, bar, rho_te, parts = _probe(TE_PROBE["material"], TE_PROBE["phi_b"],
                                           TE_PROBE["Nd_cm3"], TE_PROBE["T"])
    rho_closed = thermionic_rho_c_ohm_cm2(mat, TE_PROBE["phi_b"], TE_PROBE["T"])
    ratio_te = rho_te / rho_closed
    e00_over_kt = bar["E00_eV"] / bulk["kT_eV"]
    notes["thermionic_probe"] = {
        "rho_c_ohm_cm2": rho_te, "closed_form_ohm_cm2": rho_closed, "ratio": ratio_te,
        "E00_over_kT": e00_over_kt,
        "tunnelling_fraction": parts["tunnelling_eV"] / parts["total_eV"]}
    gates.append(gate(
        "thermionic_emission_closed_form_recovered_in_the_te_limit", "numerical",
        abs(ratio_te - 1.0) <= tol_te,
        f"probe {mat['name']} phi_b={TE_PROBE['phi_b']:g} eV, N_d="
        f"{TE_PROBE['Nd_cm3']:.3g} cm^-3, T={TE_PROBE['T']:g} K, where E_00/kT = "
        f"{e00_over_kt:.4g} so tunnelling is a correction and not the mechanism. The full "
        f"Tsu-Esaki integral gives rho_c = {rho_te:.6g} ohm cm^2 against the exact "
        f"Richardson closed form k/(q A* T) exp(q phi_b/kT) = {rho_closed:.6g}, a ratio of "
        f"{ratio_te:.6g} ({100.0 * (ratio_te - 1.0):+.4g} %) at a tolerance of "
        f"{100.0 * tol_te:g} %. The sign is the physical one: sub-barrier tunnelling can "
        f"only shunt the barrier, so the full integral must come in BELOW the closed form, "
        f"and {parts['tunnelling_eV'] / parts['total_eV'] * 100.0:.4g} % of the conductance "
        f"is sub-barrier here"))

    # 2 -- Padovani-Stratton field-emission asymptote in the degenerate limit.
    mat, bulk, bar, rho_fe, parts = _probe(FE_PROBE["material"], FE_PROBE["phi_b"],
                                           FE_PROBE["Nd_cm3"], FE_PROBE["T"])
    rho_ps, E_t, r, T_F, why = padovani_stratton_rho_c_ohm_cm2(mat, bulk, bar)
    if rho_ps is None:
        gates.append(gate("padovani_stratton_field_emission_asymptote_in_the_degenerate_limit",
                          "numerical", False,
                          f"the asymptote could not be formed on its own probe: {why}. "
                          f"That is a defect in the probe, not in the caller's request"))
    else:
        factor_fe = max(rho_fe / rho_ps, rho_ps / rho_fe)
        notes["field_emission_probe"] = {
            "rho_c_ohm_cm2": rho_fe, "asymptote_ohm_cm2": rho_ps,
            "ratio": rho_fe / rho_ps, "factor": factor_fe,
            "E00_over_kT": bar["E00_eV"] / bulk["kT_eV"], "E_t_eV": E_t,
            "kT_over_E_t": r, "transmission_at_E_F": T_F}
        gates.append(gate(
            "padovani_stratton_field_emission_asymptote_in_the_degenerate_limit",
            "numerical", factor_fe <= tol_fe,
            f"probe {mat['name']} phi_b={FE_PROBE['phi_b']:g} eV, N_d="
            f"{FE_PROBE['Nd_cm3']:.3g} cm^-3, T={FE_PROBE['T']:g} K, where E_00/kT = "
            f"{bar['E00_eV'] / bulk['kT_eV']:.4g} and kT/E_t = {r:.4g}, i.e. the "
            f"field-emission corner. The full integral gives {rho_fe:.6g} ohm cm^2 against "
            f"the Padovani-Stratton asymptote {rho_ps:.6g} (E_t = {E_t * 1e3:.4g} meV, "
            f"T(E_F) = {T_F:.4g}), a ratio of {rho_fe / rho_ps:.6g}, i.e. a factor "
            f"{factor_fe:.4g} at a tolerance of {tol_fe:g}. The asymptote linearises the "
            f"WKB exponent about E_F; the residual is the curvature it drops"))

    # 3 -- the Boltzmann limit of the Fermi integral.
    kT_probe = KB_EV * 300.0
    eta_num = invert_fermi_half(BOLTZMANN_PROBE_RATIO)
    eta_exact = math.log(BOLTZMANN_PROBE_RATIO)
    dev = abs(kT_probe * (eta_num - eta_exact))
    eta_deg = invert_fermi_half(1.0)
    dev_deg = abs(kT_probe * (eta_deg - math.log(1.0)))
    notes["boltzmann_limit"] = {
        "n_over_Nc": BOLTZMANN_PROBE_RATIO, "eta_numeric": eta_num,
        "eta_boltzmann": eta_exact, "xi_deviation_eV": dev,
        "xi_deviation_at_n_equals_Nc_eV": dev_deg}
    gates.append(gate(
        "boltzmann_limit_of_the_fermi_integral", "numerical", dev <= tol_boltz,
        f"the Fermi-Dirac inverter is asked for eta at n/N_c = "
        f"{BOLTZMANN_PROBE_RATIO:g}, where the exact non-degenerate answer is "
        f"eta = ln(n/N_c) = {eta_exact:.10g}. It returns {eta_num:.10g}, so xi = kT eta "
        f"differs from the analytic value by {dev:.4g} eV = {dev * 1e3:.4g} meV at a "
        f"tolerance of {tol_boltz * 1e3:g} meV (T = 300 K). The same inverter at "
        f"n/N_c = 1 deviates by {dev_deg * 1e3:.4g} meV, which is how one can tell this "
        f"gate is measuring the Boltzmann limit and not passing by construction"))

    # 4 -- the tunnelling law at three doping points.
    rows, worst = [], 0.0
    ok_yu = True
    for Nd in YU_PROBE["Nd_cm3"]:
        mat, bulk, bar, rho, parts = _probe(YU_PROBE["material"], YU_PROBE["phi_b"],
                                            Nd, YU_PROBE["T"])
        rho_ps, E_t, r, T_F, why = padovani_stratton_rho_c_ohm_cm2(mat, bulk, bar)
        if rho_ps is None:
            rows.append({"Nd_cm3": Nd, "rho_c_ohm_cm2": rho, "reference_ohm_cm2": None,
                         "factor": None, "note": why})
            ok_yu = False
            continue
        factor = max(rho / rho_ps, rho_ps / rho)
        worst = max(worst, factor)
        rows.append({"Nd_cm3": Nd, "rho_c_ohm_cm2": rho, "reference_ohm_cm2": rho_ps,
                     "ratio": rho / rho_ps, "factor": factor,
                     "E00_over_kT": bar["E00_eV"] / bulk["kT_eV"], "kT_over_E_t": r})
    notes["tunnelling_law_points"] = rows
    gates.append(gate(
        "padovani_stratton_tunnelling_law_at_three_doping_points", "numerical",
        ok_yu and worst <= tol_yu,
        "the engine's rho_c at N_d = "
        + ", ".join(f"{row['Nd_cm3']:.3g}" for row in rows)
        + f" cm^-3 (n-Si, phi_b = {YU_PROBE['phi_b']:g} eV, T = {YU_PROBE['T']:g} K) against "
          "the Padovani-Stratton tunnelling closed form: "
        + "; ".join(
            (f"{row['rho_c_ohm_cm2']:.4g} vs {row['reference_ohm_cm2']:.4g} ohm cm^2, "
             f"factor {row['factor']:.4g}") if row.get("reference_ohm_cm2") is not None
            else f"no reference at N_d={row['Nd_cm3']:.3g}: {row['note']}"
            for row in rows)
        + (f". Worst factor {worst:.4g} over the points that produced a reference, at a "
           f"tolerance of {tol_yu:g}" if worst > 0.0 else
           ". No point produced a reference at all, which is a defect in the probe")
        + ". NAMED GAP: the "
          "reference is the closed form Yu (1970) evaluated numerically for silicon, not "
          "three values digitised off Yu's published figure -- hardcoding digitised "
          "numbers I cannot check against the paper would put a fabricated benchmark "
          "behind a passing gate, so this gate is weaker than the task asked for and says "
          "so here rather than in a footnote"))
    return gates, notes


# ------------------------------------------------------------------ the refusal
def _refuse(gates: list, note: str, diagnostics: dict | None = None) -> None:
    payload = {"solver_invoked": False, "refusal": note}
    payload.update(diagnostics or {})
    emit({
        "ok": True,
        "engine_version": ENGINE_VERSION,
        "observable": {
            "name": "specific_contact_resistivity_ohm_cm2", "value": None,
            "unit": "ohm*cm^2",
            "uncertainty": not_established(
                "the tunnelling integral was not run, so there is nothing to bound")},
        "gates": gates,
        "diagnostics": payload,
    })


def body() -> None:                                    # noqa: C901 - one linear recipe
    p = read_params()
    code = int(round(p["semiconductor_code"]))
    if code not in MATERIALS:
        raise ValueError(f"semiconductor_code {code} is not on the shelf")
    mat = MATERIALS[code]

    phi_b = float(p["barrier_height_eV"])
    Nd_cm3 = float(p["donor_density_cm3"])
    T = float(p["temperature_K"])
    boltzmann = int(round(p["statistics_code"])) == 1
    image_force = int(round(p["image_force_code"])) == 1
    npts = _odd(p["energy_grid_points"])
    V_rect = float(p["rectification_test_voltage_V"])
    dV = float(p["finite_difference_voltage_V"])
    thickness_um = float(p["epilayer_thickness_um"])
    min_ionised = float(p["min_ionised_donor_fraction"])
    eta_max = float(p["max_reduced_fermi_level"])
    dphi_sens = float(p["barrier_sensitivity_eV"])
    tol_grid = float(p["grid_convergence_tolerance"])
    tol_fd = float(p["conductance_consistency_tolerance"])
    tol_wkb = float(p["wkb_closed_form_tolerance"])
    tol_te = float(p["thermionic_limit_tolerance"])
    tol_fe = float(p["field_emission_tolerance_factor"])
    tol_yu = float(p["yu_tolerance_factor"])
    tol_boltz = float(p["boltzmann_limit_tolerance_eV"])
    # `.get` with a default rather than `p[...]`: this knob was added after the first
    # version shipped, and a stored request written against that version must keep running
    # rather than die on a KeyError. It is a real parameter of ENTRY and fully overridable.
    tol_e00 = float(p.get("e00_field_consistency_tolerance", 1.0e-12))

    m_tunnel_override = float(p["tunnelling_mass_override"])
    mat = dict(mat)
    if m_tunnel_override > 0.0:
        mat["m_tunnel"] = m_tunnel_override

    # The verification legs first: they do not depend on the caller's request, so a
    # refusal still carries them and a reader can see the solver itself was sound.
    legs, leg_notes = verification_legs(tol_te, tol_fe, tol_yu, tol_boltz)

    bulk = bulk_state(mat, Nd_cm3, T, boltzmann)
    kT = bulk["kT_eV"]
    bar = barrier_state(mat, bulk, phi_b, image_force)

    # ------------------------------------------------------------------ envelope gates
    envelope = []
    envelope.append(gate(
        "barrier_height_below_the_band_gap", "envelope",
        phi_b < mat["band_gap_eV"],
        f"phi_b = {phi_b:g} eV against E_g({mat['name']}) = {mat['band_gap_eV']:g} eV. A "
        f"barrier at or above the gap puts the metal Fermi level at or below the valence "
        f"band edge, which is an inverted p-type surface with hole injection; this engine "
        f"has one carrier and no minority-carrier equation, so that is out of scope rather "
        f"than merely inaccurate"))
    envelope.append(gate(
        "the_contact_is_depleted_rather_than_accumulated", "envelope",
        bar["V_bi_V"] > 0.0,
        f"V_bi = phi_b + xi = {phi_b:g} + {bulk['xi_eV']:g} = {bar['V_bi_V']:g} V. A "
        f"non-positive built-in potential is an ACCUMULATION contact: there is no "
        f"depletion region for the depletion approximation to approximate and W would be "
        f"imaginary. xi = {bulk['xi_eV']:g} eV is the bulk Fermi level measured from the "
        f"conduction band edge, positive when degenerate"))
    if boltzmann:
        envelope.append(gate(
            "boltzmann_statistics_are_not_assumed_in_a_degenerate_bulk", "envelope",
            bulk["eta"] <= -2.3,
            f"the caller asked for Boltzmann statistics (statistics_code = 1) and the bulk "
            f"came out at eta = (E_F - E_c)/kT = {bulk['eta']:.4g}. Boltzmann overestimates "
            f"n by 1 + F_{{1/2}} corrections above eta = -2.3, which is where the xi it "
            f"returns is already more than the 1 meV the Fermi-integral gate tolerates, "
            f"and a misplaced E_F moves V_bi, W and E_00 together"))
    else:
        envelope.append(gate(
            "boltzmann_statistics_are_not_assumed_in_a_degenerate_bulk", "envelope",
            True, "not applicable: the bulk was solved with the full Fermi-Dirac integral "
                  "(statistics_code = 0), so no Boltzmann assumption is being made about "
                  "the carrier density", applicable=False))
    envelope.append(gate(
        "donors_are_not_frozen_out", "envelope",
        bulk["ionised_fraction"] >= min_ionised,
        f"N_d^+/N_d = {bulk['ionised_fraction']:.6g} at T = {T:g} K for "
        f"{mat['donor']} in {mat['name']} (E_ion = "
        f"{bulk['donor_ionisation_eV'] * 1e3:.4g} meV, narrowed from "
        f"{mat['donor_ionisation_eV'] * 1e3:g} meV at N_Mott = "
        f"{mat['mott_density_cm3']:.3g} cm^-3"
        + (", which has reached zero, so the impurity band has merged with the conduction "
           "band and the donors are ionised by construction" if bulk["donor_level_merged"]
           else "") + "), "
        f"against a floor of {min_ionised:g}. Below it the sample's ionised doping is not "
        f"the doping it was grown with, and both E_00 and W in this record would belong to "
        f"a material that is not in the cryostat"))
    envelope.append(gate(
        "doping_below_the_heavy_degeneracy_limit", "envelope",
        bulk["eta"] <= eta_max,
        f"eta = (E_F - E_c)/kT = {bulk['eta']:.4g} against a ceiling of {eta_max:g}. Above "
        f"it the parabolic single-band picture, the rigid band gap and the depletion "
        f"approximation are all being asked to survive a bulk that is metallic; there is no "
        f"band-gap narrowing and no Mott transition anywhere in this engine"))
    W_um = bar["depletion_width_m"] * 1e6 if math.isfinite(bar["depletion_width_m"]) else float("nan")
    envelope.append(gate(
        "depletion_region_fits_inside_the_epilayer", "envelope",
        math.isfinite(W_um) and W_um < thickness_um,
        f"W = {W_um:.6g} um against an epilayer of {thickness_um:g} um. A depletion region "
        f"that reaches the far contact has no neutral bulk to terminate on, and the "
        f"boundary condition U -> -q xi as x -> W that this barrier profile is built from "
        f"is then false"))

    diagnostics_common = {
        "material": mat["name"], "statistics": bulk["statistics"],
        "reduced_fermi_level_eta": bulk["eta"], "xi_eV": bulk["xi_eV"],
        "Nc_cm3": bulk["Nc_m3"] * 1e-6, "electron_density_cm3": bulk["n_m3"] * 1e-6,
        "ionised_donor_fraction": bulk["ionised_fraction"],
        "donor_ionisation_energy_used_eV": bulk["donor_ionisation_eV"],
        "V_bi_V": bar["V_bi_V"], "depletion_width_nm": W_um * 1e3,
        "E00_meV": bar["E00_eV"] * 1e3, "E00_over_kT": bar["E00_eV"] / kT,
        "richardson_constant_A_per_cm2_K2": richardson_constant(mat) * 1e-4,
        "verification_legs": leg_notes,
        "solver": ("closed-form WKB transmission through the depletion parabola, Simpson "
                   "quadrature of the Tsu-Esaki energy integral below the barrier top and "
                   "the exact closed form above it"),
    }
    if any(g["status"] == "failed" for g in envelope):
        _refuse(envelope + legs,
                "the request is outside this engine's declared envelope; "
                + "; ".join(g["name"] for g in envelope if g["status"] == "failed"),
                diagnostics_common)
        return

    # ------------------------------------------------------------------ the ladder
    ladder_points = [_odd(npts // 4), _odd(npts // 2), npts]
    ladder, ladder_parts = [], []
    for n in ladder_points:
        rho, parts = rho_c_ohm_cm2(mat, bar, kT, n)
        ladder.append(rho)
        ladder_parts.append(parts)
    rho_c = ladder[-1]
    parts = ladder_parts[-1]
    if not math.isfinite(rho_c) or rho_c <= 0.0:
        _refuse(envelope + legs,
                f"the zero-bias conductance integral came out non-positive "
                f"({parts['total_eV']:g} eV), so rho_c is not a finite resistivity",
                diagnostics_common)
        return

    unc = refinement_uncertainty(
        ladder, [f"{n}_energy_points" for n in ladder_points],
        "the specific contact resistivity", value=rho_c)

    # The ideal-window quadrature on the same three grids, whose exact value is known.
    ideal_ladder = [pp["ideal_window_quadrature_eV"] for pp in ladder_parts]
    ideal_exact = ladder_parts[-1]["ideal_window_exact_eV"]
    gates = list(envelope)

    # ------------------------------------------------------------------ numerical gates
    last_step = abs(ladder[-1] - ladder[-2])
    rel_step = last_step / abs(rho_c)
    gates.append(gate(
        "the_energy_grid_converged", "numerical", rel_step <= tol_grid,
        f"rho_c across the ladder {ladder_points} is "
        f"{[f'{v:.10g}' for v in ladder]} ohm cm^2; the last refinement moved it by "
        f"{last_step:.4g} ({rel_step:.4g} relative) against a tolerance of {tol_grid:g}. "
        f"The ladder covers the SUB-BARRIER Simpson integral only -- the above-barrier "
        f"piece is a closed form and is not discretized -- so this measures the tunnelling "
        f"quadrature and nothing else"
        + ("" if not unc.get("degenerate") else
           ". The ladder did not move at all, which is a knob with no effect rather than a "
           "converged result, and the published interval is therefore zero-width")))
    if unc.get("degenerate"):
        gates[-1]["status"] = "warning"

    ideal_unc = refinement_uncertainty(
        ideal_ladder, [f"{n}_energy_points" for n in ladder_points],
        "the T = 1 supply-function integral over the same sub-barrier window",
        value=ideal_ladder[-1])
    gates.append(reference_gate(
        "the_supply_function_quadrature_matches_its_closed_form", ideal_unc, ideal_exact,
        "kT[ln(1+exp(-E_cb/kT)) - ln(1+exp(-E_top/kT))]", value=ideal_ladder[-1],
        reference_kind="exact_solution"))

    # WKB closed form against an independent quadrature of the same action integral.
    probe_a = np.linspace(0.0, 1.0, 11)
    worst_wkb, worst_at = 0.0, 0.0
    for a in probe_a:
        closed = float(h_of_a(a))
        numeric = 2.0 * wkb_action_numeric(float(a))
        err = abs(closed - numeric) / max(abs(closed), 1e-12)
        if err > worst_wkb:
            worst_wkb, worst_at = err, float(a)
    gates.append(gate(
        "the_analytic_wkb_exponent_matches_a_numerical_barrier_quadrature", "numerical",
        worst_wkb <= tol_wkb,
        f"h(a) = sqrt(1-a^2) - a^2 arccosh(1/a), the closed-form action the transmission is "
        f"built from, against a 64-node Gauss-Legendre quadrature of "
        f"2 Int_a^1 sqrt(s^2-a^2) ds on the substitution s = a + (1-a)v^2 that removes the "
        f"turning point. Worst relative disagreement over 11 values of a is "
        f"{worst_wkb:.4g} at a = {worst_at:g}, against a tolerance of {tol_wkb:g}. The "
        f"quadrature never calls the closed form, so a sign or a factor of two in either "
        f"one shows up here"))

    # The tunnelling energy scale against the depletion field: the one gate that can see a
    # SCALE error in E_00, because the two Padovani-Stratton gates build their reference out
    # of E_00 itself and cancel it. See e00_from_depletion_field_eV for the identity.
    e00_ref = e00_from_depletion_field_eV(mat, bar)
    e00_rel = (abs(e00_ref - bar["E00_eV"]) / abs(bar["E00_eV"])
               if (math.isfinite(e00_ref) and bar["E00_eV"] != 0.0) else float("nan"))
    gates.append(gate(
        "the_tunnelling_energy_scale_agrees_with_the_depletion_field", "numerical",
        math.isfinite(e00_rel) and e00_rel <= tol_e00,
        f"E_00 as the engine computes it, (q hbar/2) sqrt(N_d^+/(m_t eps)) = "
        f"{bar['E00_eV'] * 1e3:.10g} meV, against E_00 re-derived from the depletion "
        f"electrostatics, (hbar/2) E_max sqrt(q/(2 m_t V_bi)) = {e00_ref * 1e3:.10g} meV "
        f"with E_max = {bar['peak_field_V_per_m']:.6g} V/m and V_bi = {bar['V_bi_V']:.6g} "
        f"V. Relative disagreement {e00_rel:.4g} against a tolerance of {tol_e00:g}. The "
        f"two spellings are algebraically identical but share no line of code -- the "
        f"second is built from the depletion width and never reads E00_eV -- so this is "
        f"the only gate that can see a SCALE error in the tunnelling energy. The two "
        f"Padovani-Stratton gates cannot: their reference contains E_00 in both "
        f"exp(-(V_bi/E_00) h(a_F)) and E_t = E_00/arccosh(1/a_F), so a scale error "
        f"propagates into both sides and cancels, and a 1.3x error in E_00 -- worth a "
        f"factor 8.4 in rho_c -- used to pass every gate in this engine. NOT COVERED HERE: "
        f"m_tunnel = {mat['m_tunnel']:g} m0 enters both spellings from the same place, so a "
        f"wrong tunnelling mass or a caller's tunnelling_mass_override moves both sides "
        f"together and is invisible to this gate too; that hole is named in the exclusions",
        applicable=math.isfinite(e00_rel)))

    # The analytic conductance against a central difference of the full current.
    J_plus = current_density_A_per_cm2(mat, bar, kT, +dV, npts)
    J_minus = current_density_A_per_cm2(mat, bar, kT, -dV, npts)
    G_fd = (J_plus - J_minus) / (2.0 * dV)                  # S/cm^2
    rho_fd = (1.0 / G_fd) if G_fd > 0.0 else float("inf")
    rel_fd = (abs(rho_fd - rho_c) / abs(rho_c)) if math.isfinite(rho_fd) else float("inf")
    gates.append(gate(
        "the_analytic_conductance_matches_a_finite_difference_of_the_current", "numerical",
        rel_fd <= tol_fd,
        f"the analytic zero-bias derivative gives rho_c = {rho_c:.10g} ohm cm^2; a central "
        f"difference of the full bias-dependent Tsu-Esaki current at +/- {dV:g} V gives "
        f"{rho_fd:.10g}, a relative disagreement of {rel_fd:.4g} against a tolerance of "
        f"{tol_fd:g}. These are two separate code paths -- one differentiates the supply "
        f"function analytically and integrates T f, the other integrates the full "
        f"logarithmic supply function at three biases with a bias-dependent barrier -- so a "
        f"sign convention or a bias-dependence error in either shows up only here"))

    # ------------------------------------------------------------------ physical gates
    dphi = bar["image_force_lowering_eV"]
    gates.append(gate(
        "image_force_lowering_does_not_consume_the_barrier", "physical",
        math.isfinite(dphi) and dphi < phi_b,
        f"the Schottky-effect lowering at the peak field {bar['peak_field_V_per_m']:.4g} V/m "
        f"is delta_phi = sqrt(q E_max / 4 pi eps) = {dphi * 1e3:.4g} meV against a barrier "
        f"of {phi_b * 1e3:g} meV"
        + (" and it IS applied (image_force_code = 1), so phi_b_effective = "
           f"{bar['phi_b_effective_eV'] * 1e3:.4g} meV" if bar["image_force_applied"]
           else " and it is NOT applied (image_force_code = 0); it is computed and gated "
                "anyway, because a lowering that exceeds the barrier means the contact has "
                "no barrier left at this field whether or not the caller asked for the "
                "correction")))

    bar_hi = barrier_state(mat, bulk, phi_b + dphi_sens, image_force)
    bar_lo = barrier_state(mat, bulk, max(phi_b - dphi_sens, 1e-4), image_force)
    rho_hi, _ = rho_c_ohm_cm2(mat, bar_hi, kT, npts)
    rho_lo, _ = (rho_c_ohm_cm2(mat, bar_lo, kT, npts) if bar_lo["V_bi_V"] > 0.0
                 else (float("nan"), None))
    gates.append(gate(
        "rho_c_increases_with_barrier_height", "physical",
        math.isfinite(rho_hi) and rho_hi > rho_c,
        f"raising phi_b by {dphi_sens * 1e3:g} meV moves rho_c from {rho_c:.6g} to "
        f"{rho_hi:.6g} ohm cm^2. A taller barrier can only be harder to cross, thermally "
        f"or by tunnelling, so this must increase; it is the cheapest check that the "
        f"exponent's sign is right everywhere in the integrand"))

    V_r = min(V_rect, 0.8 * bar["V_bi_V"])
    J_f = current_density_A_per_cm2(mat, bar, kT, +V_r, npts)
    J_r = current_density_A_per_cm2(mat, bar, kT, -V_r, npts)
    ratio = abs(J_f / J_r) if J_r != 0.0 else float("inf")
    gates.append(gate(
        "the_contact_rectifies", "physical", ratio >= 1.0 - 1e-9,
        f"at +/- {V_r:g} V the forward current density is {J_f:.6g} A/cm^2 and the reverse "
        f"is {J_r:.6g}, a rectification ratio of {ratio:.6g}"
        + (f". The caller asked for {V_rect:g} V; the test bias was clamped to 0.8 V_bi = "
           f"{V_r:.4g} V because at flat band the depletion barrier this engine integrates "
           f"has no width left" if V_r < V_rect else "")
        + ". Forward bias thins the barrier and raises the supply function together, so a "
          "ratio below one is not a weak diode, it is a sign error"
        + (f". A ratio this close to unity ({ratio:.6g}) means the contact is effectively "
           f"ohmic, which is the intended outcome of a heavily doped contact and not a "
           f"defect" if ratio < 1.05 else "")))

    # ------------------------------------------------------------------ secondaries
    tunnel_fraction = parts["tunnelling_eV"] / parts["total_eV"]
    rho_te_case = thermionic_rho_c_ohm_cm2(mat, bar["phi_b_effective_eV"], T)
    rho_ps_case, E_t_case, r_case, T_F_case, why_case = padovani_stratton_rho_c_ohm_cm2(
        mat, bulk, bar)
    sens_factor = (max(rho_hi / rho_c, rho_c / rho_lo)
                   if (math.isfinite(rho_lo) and rho_lo > 0.0) else float("nan"))
    eta_boltz_case = (math.log(bulk["n_m3"] / bulk["Nc_m3"])
                      if bulk["n_m3"] > 0.0 else float("nan"))
    xi_boltz_dev = abs(kT * (bulk["eta"] - eta_boltz_case))

    secondary = [
        {"name": "barrier_height_used_eV", "value": bar["phi_b_effective_eV"], "unit": "eV"},
        {"name": "image_force_lowering_eV", "value": dphi, "unit": "eV"},
        {"name": "built_in_potential_V", "value": bar["V_bi_V"], "unit": "V"},
        {"name": "depletion_width_nm", "value": W_um * 1e3, "unit": "nm"},
        {"name": "peak_electric_field_V_per_cm",
         "value": bar["peak_field_V_per_m"] * 1e-2, "unit": "V/cm"},
        {"name": "characteristic_tunnelling_energy_E00_meV",
         "value": bar["E00_eV"] * 1e3, "unit": "meV"},
        {"name": "E00_over_kT", "value": bar["E00_eV"] / kT, "unit": "-"},
        {"name": "tunnelling_fraction_of_the_zero_bias_conductance",
         "value": tunnel_fraction, "unit": "-"},
        {"name": "transmission_at_the_bulk_band_edge",
         "value": float(transmission(np.array([bar["E_cb_eV"]]), bar)[0]), "unit": "-"},
        {"name": "rectification_ratio", "value": ratio, "unit": "-"},
        {"name": "forward_current_density_A_per_cm2", "value": J_f, "unit": "A/cm^2"},
        {"name": "reverse_current_density_A_per_cm2", "value": J_r, "unit": "A/cm^2"},
        {"name": "rectification_test_bias_used_V", "value": V_r, "unit": "V"},
        {"name": "thermionic_emission_rho_c_ohm_cm2", "value": rho_te_case,
         "unit": "ohm*cm^2"},
        {"name": "padovani_stratton_rho_c_ohm_cm2",
         "value": (rho_ps_case if rho_ps_case is not None else float("nan")),
         "unit": "ohm*cm^2"},
        {"name": "tunnelling_slope_energy_E_t_meV",
         "value": (E_t_case * 1e3 if E_t_case is not None else float("nan")), "unit": "meV"},
        # The input sensitivity, published as a secondary and deliberately NOT as the
        # interval: it is the derivative with respect to an input the caller owns, and
        # publishing it as the uncertainty would tell a reader the solver is converged to
        # that width when it is converged eight orders tighter.
        {"name": "rho_c_sensitivity_to_barrier_height_factor", "value": sens_factor,
         "unit": "-"},
        {"name": "rho_c_at_barrier_plus_delta_ohm_cm2", "value": rho_hi, "unit": "ohm*cm^2"},
        {"name": "rho_c_at_barrier_minus_delta_ohm_cm2", "value": rho_lo, "unit": "ohm*cm^2"},
        {"name": "rho_c_from_a_finite_difference_of_the_current", "value": rho_fd,
         "unit": "ohm*cm^2"},
        {"name": "reduced_fermi_level_eta", "value": bulk["eta"], "unit": "-"},
        {"name": "fermi_level_from_band_edge_xi_eV", "value": bulk["xi_eV"], "unit": "eV"},
        {"name": "boltzmann_xi_deviation_on_this_case_eV", "value": xi_boltz_dev,
         "unit": "eV"},
        {"name": "ionised_donor_fraction", "value": bulk["ionised_fraction"], "unit": "-"},
        {"name": "conduction_band_dos_Nc_cm3", "value": bulk["Nc_m3"] * 1e-6,
         "unit": "1/cm^3"},
        {"name": "richardson_constant_A_per_cm2_K2",
         "value": richardson_constant(mat) * 1e-4, "unit": "A/(cm^2*K^2)"},
        {"name": "worst_wkb_closed_form_relative_error", "value": worst_wkb, "unit": "-"},
        {"name": "characteristic_tunnelling_energy_E00_from_the_depletion_field_meV",
         "value": e00_ref * 1e3, "unit": "meV"},
        {"name": "E00_two_route_relative_disagreement", "value": e00_rel, "unit": "-"},
    ]

    diagnostics = dict(diagnostics_common)
    diagnostics.update({
        "secondary_observables": secondary,
        "energy_grid_ladder": ladder_points,
        "rho_c_ladder_ohm_cm2": ladder,
        "sub_barrier_integral_eV": parts["tunnelling_eV"],
        "above_barrier_integral_eV": parts["above_barrier_eV"],
        "padovani_stratton_unavailable_reason": why_case,
        "image_force_applied": bar["image_force_applied"],
    })

    emit({
        "ok": True,
        "engine_version": ENGINE_VERSION,
        "observable": {
            "name": "specific_contact_resistivity_ohm_cm2",
            "value": rho_c,
            "unit": "ohm*cm^2",
            "uncertainty": unc,
        },
        "gates": gates + legs,
        "diagnostics": diagnostics,
    })


if __name__ == "__main__":
    guard_main(body)
