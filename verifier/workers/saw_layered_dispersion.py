#!/usr/bin/env python3
"""Surface acoustic wave phase velocity on a layered anisotropic half-space, from a Stroh
partial-wave solution cross-checked against an independent 1-D SAFE eigensolver.

WHY THIS ENGINE EXISTS
----------------------
The registry had no acoustics and no elastodynamics of any kind. Its only elastic engine,
`skfem_elasticity`, says so in its own exclusions -- "Static: no dynamics, no modal
analysis, no time dependence, no damping" and "Isotropic constitutive law only" -- and it
assembles no mass matrix anywhere, so nothing in this lane could be asked what velocity a
wave travels at, let alone how a deposited film changes it. A grep for
`rayleigh|sezawa|stroh|dispersion_curve|phase_velocity` over `src/` and `workers/` matched
nothing, and none of `disperse`, `elastodynamicsx`, `pyalfe` or any SAFE package is
installed in any interpreter this lane borrows. Both solvers here are written from
scratch on numpy/scipy/scikit-fem.

WHAT IT PUBLISHES
-----------------
`rayleigh_phase_velocity_m_per_s`: the phase velocity of the FUNDAMENTAL guided branch of
a requested polarisation class -- sagittal (Rayleigh/Sezawa) or shear-horizontal (Love) --
on a single layer over a half-space, at a declared frequency-thickness product f*h. The
scalar is a phase velocity and not a group velocity; the group velocity is published
beside it as a two-point finite difference along the tracking ladder and is the weaker
number of the two.

The dispersion relation depends on f and h only through their product, because the
equations have no other length in them. That is structural here rather than checked: no
layer thickness is a parameter of this engine and none appears in either solver -- the
Stroh leg is written in k*h throughout and the SAFE leg meshes depth in units of the layer
thickness -- so no input could make such a check fail, and the contract calls that a
diagnostic and not a gate. It is stated in the diagnostics under
`frequency_thickness_scaling`.

THE TWO SOLVERS, AND WHY BOTH EXIST BEFORE EITHER IS PUBLISHABLE
-----------------------------------------------------------------
PRIMARY -- Stroh partial waves. For u_i = a_i exp(i k (x1 + p x3) - i w t) the equations
of motion give the sextic

    (Q - rho v^2 I + p (R + R^T) + p^2 T) a = 0,
    Q_ik = C_i1k1,   R_ik = C_i1k3,   T_ik = C_i3k3,

which is linearised in the standard Stroh 6x6 with the state vector (a, b),
b = (R^T + p T) a being the traction amplitude on a plane of constant depth:

    N = [[ -T^-1 R^T,                  T^-1     ],
         [  R T^-1 R^T - (Q - rho v^2 I), -R T^-1 ]],      dxi/dx3 = i k N xi.

The half-space condition is that the surface state vector lie in the substrate's decaying
invariant subspace with zero traction. The layer is crossed with the exact propagator
expm(-i k delta N) applied to that subspace, re-orthonormalised by a QR at every sublayer,
and the dispersion function is the smallest singular value of the traction block of the
resulting 6x3 orthonormal basis.

Two choices there are the whole numerical substance of this engine, and both were forced
by measurement rather than taste. First, NOTHING IS EVER EXPANDED IN INDIVIDUAL PARTIAL
WAVES. An isotropic medium has a DOUBLE Stroh root -- the two shear partial waves share
p = i*beta -- so its eigenvectors are not defined and `numpy.linalg.eig` returns an
arbitrary basis of that plane. An earlier eigenvector-based version of this same solver,
run on fused silica, reported over 120 local minima of its own dispersion function between
1500 and 3700 m/s, of which exactly ONE (3405.331, residual 4.8e-09) was the Rayleigh root
and the rest were eigenvector jitter at residuals 2e-03 to 9e-02. The invariant subspace,
taken from a sorted complex Schur factorisation, is unique whether or not the roots are
degenerate; on the same material it returns exactly one minimum, which is what the
`root_count` reported by the first verification leg asserts on every run. Second, THE
PROPAGATOR IS RE-ORTHONORMALISED, because expm(-i k h N) grows like exp(k h |Im p|) and
at the declared k*h ceiling of 60 that is a factor 1e26 -- the Thomson-Haskell loss of
precision, which would put the true zero of the determinant below the round-off floor of
its own largest entry.

CHECK -- 1-D SAFE (semi-analytical finite element, scikit-fem 12.0.2). The same domain is
discretised in DEPTH ONLY with quadratic line elements carrying three displacement
components, and the along-surface dependence is carried analytically by the phase factor
exp(i k x1). The weak form becomes the Hermitian pencil

    ( k^2 K_Q + i k (K_R^T - K_R) + K_T ) U = w^2 M U,
    K_Q from C_i1k1, K_R from C_i1k3, K_T from C_i3k3,

solved with `scipy.linalg.eigh`, with the substrate truncated at
`safe_substrate_depth_wavelengths` wavelengths and clamped. Because SAFE returns w(k) and
the request fixes f*h, the wavenumber is found by a fixed point on k*h = 2*pi*f*h/v(k*h).

They share NO code: different unknowns (a partial-wave state vector against nodal
displacements), different algebra (a Schur subspace and a matrix exponential against a
sparse Hermitian generalised eigenproblem), different boundary treatment (an exact
radiation condition against a clamped truncation). That is the point of having both.

WHERE THE INTERVAL COMES FROM
-----------------------------
The published interval is the SPREAD BETWEEN THE TWO SOLVERS, a
`model_discrepancy_interval`, which is the `ester_elimination_barrier` convention in this
lane and is used here for the same reason: it is not the numerics of either solver that
bounds the answer. Measured on SiO2 on Si(001)[100] at f*h = 500 m/s:

    Stroh   4596.263924 m/s   boundary-determinant residual 6.4e-09, 1 propagator sublayer
    SAFE    4596.265933 m/s   1179 complex dof, substrate clamped at 6 wavelengths
    spread  0.002008 m/s      4.37e-07 relative, half-width 2.18e-07 relative
    PUBLISHED half-width 0.013860 m/s, 3.02e-06 relative, after widening (see below)

The SAFE depth-mesh ladder over the same run -- 597, 885 and 1179 complex degrees of
freedom at 16, 24 and 32 elements per wavelength -- comes out at 2.80e-06 relative
half-width, an ORDER WIDER than that gap, and the Stroh root residual is nine orders below
the value. That ordering is the reason the published interval is the two-method spread
WIDENED ONTO EVERY SAFE RUNG: the finest SAFE mesh happens to land very close to Stroh, and
publishing 2.18e-07 as the total uncertainty on the strength of that coincidence would be
flattering by an order of magnitude when the SAFE leg's own ladder says it is still moving.
`ladder_low`/`ladder_high` keep the pre-widening two-method numbers, which are what the
reference gate reads and what the `two_solver_relative_spread` secondary reports. The
diagnostic still says which solver the spread belongs to, which is the SAFE side and its
clamped truncation. If the
SAFE leg does not find a branch of the requested polarisation class, the interval is
`not_established` with that reason and the run is inconclusive; it is NOT silently
narrowed to the Stroh ladder, because the Stroh ladder measures the propagator
subdivision and not the answer.

THE FOUR VERIFICATION LEGS, WHICH RUN ON EVERY CALL
---------------------------------------------------
None of them uses the caller's material, so an error in the machinery every request shares
-- the Voigt-to-tensor mapping, the Christoffel matrix, the sign in the traction
definition, the Schur radiation condition, the layer propagator -- shows up on every request
rather than on the one request somebody happens to check.

Read that claim NARROWLY, in TWO ways, because earlier versions of this file stated it
broadly and independent reviews measured the broad version to be false both times.
(i) `voigt_matrix` has one branch per symmetry, and a leg only covers the branch it walks
through. The legs below walk through all three that exist on the shelf -- isotropic
(legs 1, 2), cubic (leg 3), hexagonal (leg 4) -- and leg 4 was added because before it existed a 3 % error injected
into the hexagonal c13 returned `supported` with ZERO failed gates on
{substrate_code: 5, layer_code: 0, f*h: 500}: 2717.4896 m/s against the correct
2718.5668, an error of 3.96e-04 relative, twenty-six times that run's own published
relative half-width. The two-solver cross-check cannot cover for that, because the SAFE
leg is handed the same `Medium` objects and therefore shares `voigt_matrix`,
`voigt_to_tensor` and `rotate_about_x3` with the Stroh leg; the only thing that catches a
material-tensor error is a reference that reads the c_ij off the shelf itself.
(ii) Only ONE of the four legs crosses the LAYER PROPAGATOR at all -- leg 2, the Love leg,
at k*h = 3; legs 1, 3 and 4 call the dispersion function with k*h = 0 and zero sublayers, so
there is no propagator in them. And leg 2's media are both ISOTROPIC. A propagator error that
bites only for an anisotropic layer therefore shows up in NO leg, which was measured by
mutation and is priced in the second bullet below.

TWO THINGS THE LEGS STILL DO NOT COVER, stated here because a documented hole beats a gate
that pretends to cover it:

  - `rotate_about_x3` AT A NONZERO AZIMUTH. All four legs run at azimuth 0, where the
    rotation is the identity, so no leg confronts the rotated tensor with a reference. What
    constrains it on a request with `propagation_azimuth_deg != 0` is only the
    mirror-defect gate, which is a symmetry test and not a value test: it would notice a
    rotation that destroyed the mirror symmetry of a cubic crystal at 0 or 45 degrees, and
    it would NOT notice a rotation by the wrong angle or in the wrong sense, because the
    cubic (001) surface has the same mirror symmetry at +45 and -45 degrees. A sign error
    in the rotation is worth nothing at 0 degrees and up to the full [100]-to-[110]
    anisotropy of the velocity -- about 5 % on silicon -- in between. No gate in this
    engine constrains it. HOW MUCH OF THAT IS REACHABLE ON THE SHIPPED SHELF, re-measured
    this round -- and an earlier version of this paragraph got this wrong, claiming that no
    request on this shelf returns a `supported` value depending on the rotation, which is
    FALSE and is withdrawn. It does. {layer_code 0, substrate_code 2,
    propagation_azimuth_deg 45, f*h 1301.32, velocity_scan_points 3000, tracking_steps 10}
    -- fused silica on silicon (001) along [110], which is this engine's own coverage study's
    boundary record -- returns `supported` at 4038.374858429629 m/s, 48 passed / 0 failed / 3
    not_applicable. THAT IS THE MAGNITUDE OF THE HOLE, concretely: the same film and thickness
    at azimuth 0 publishes 4000.0014534910497 m/s, so the rotation is worth 0.96 % of the
    answer at that operating point and NO REFERENCE CHECKS IT. What does travel with such a
    run is escalation_required True, because
    `the_zero_thickness_limit_recovers_the_bare_substrate_rayleigh_velocity` abstains there --
    the bare [110] substrate has no guided sagittal root to compare against -- so a physical
    check that did not run raises the flag. That is a warning, not a reference. Narrower true
    statements about the rest of the shelf, each re-measured: the cubic rows are refused as
    out_of_scope by the mirror gate at 15, 30 and 60 degrees (37 passed / 1 failed, 0.75 s
    each); at azimuth 45 with the DEFAULT f*h of 500 the same pair is refused out_of_scope by
    `a_guided_branch_of_the_requested_polarisation_exists`, which is why the reachable case
    above needs a thick film; and the isotropic rows used as both layer and substrate, plus
    the single hexagonal row (c-axis along the surface normal), are azimuth-invariant by
    symmetry -- zinc oxide returns 2718.5668282912543 m/s identically at 15 and at 30
    degrees. The exposure widens further the moment a lower-symmetry row is added to
    MATERIALS, which is when a reference leg at a nonzero azimuth has to be added with it.
  - THE CALLER'S OWN LAYERED ANISOTROPIC CASE has no closed form at all, which is the
    ordinary case and the default one, and on such a request NO GATE CONSTRAINS THE
    PUBLISHED VELOCITY AGAINST AN INDEPENDENT REFERENCE. Say it that way round because the
    alternative is a sentence claiming coverage: `the_closed_form_for_this_request_is_repro-
    duced` is emitted ONLY where a closed form exists (an isotropic Love request, or a
    homogeneous isotropic half-space). On every other request it is absent from the gate
    list entirely -- round 1 emitted it as `not_applicable`, which was honest but set
    `escalation_required` on every clean run including the reference case, and the fix for
    that was to stop emitting a check that cannot be evaluated rather than to pretend it
    was evaluated. What is therefore unchecked, named and priced: the published
    `rayleigh_phase_velocity_m_per_s` itself. The four pinned legs constrain the machinery
    every request shares, but they run on their own materials; the two-solver spread is an
    agreement between two of this engine's own solvers, which is not a reference.

    WHAT ROUND 3 CLOSED HERE, AND HOW IT WAS MEASURED. Round 2 graded the pinned Love leg
    at `love_limit_tolerance` = 1e-04 while that leg achieves 1.09e-08, and that slack was
    reachable THROUGH THIS DEFAULT REQUEST: a factor 1.0003 on k*h inside the layer
    propagator published 4596.176643 m/s -- 1.90e-05 relative, 6.3 times that run's own
    published half-width -- as `supported` with zero failed gates, and 1.0009 published
    4596.002022 m/s, 5.70e-05 relative, 18.9 half-widths, with the Love leg still passing at
    9.76e-05 against 1e-04. The bar is now 1e-06. It is a declared parameter and not a
    number read off the run it judges, it sits 92x above the 1.09e-08 the pinned leg
    measures on a healthy run, and it is the same 1e-06 on the clean run and on every
    mutant. Re-measured this round on fresh copies of this file driven through
    src/lane.py run_one ON THE DEFAULT REQUEST: 1.0003 returns `inconclusive`, 48 passed /
    1 failed, naming `love_wave_limit_matches_the_closed_form` at 3.26e-05 against 1e-06;
    1.0009 returns `inconclusive` at 9.76e-05 against the same 1e-06; 1.01 returns
    `inconclusive` at 1.07e-03 with the two-solver gate failing beside it.

    WHAT IS STILL UNCONSTRAINED AFTER THAT, WITH ITS MEASURED MAGNITUDE, because the
    propagator hole narrowed rather than vanishing. All four pinned legs cross the
    propagator with ISOTROPIC media (gold on fused silica at k*h = 3), and the two legs that
    carry an anisotropic tensor -- cubic silicon, hexagonal zinc oxide -- are BARE
    half-spaces at k*h = 0, where there is no propagator to cross. So the combination
    `anisotropic layer x layer propagator` is walked by no pinned leg. Measured rather than
    reasoned: a copy of this file applying the same factor 1.0003 to k*h ONLY when the layer
    is not isotropic leaves the default request BIT-IDENTICAL at 4596.263924484844 m/s --
    so it is a different code path and not a restatement of the hole above -- and publishes
    {'substrate_code': 0, 'layer_code': 2}, silicon on fused silica, at 3636.342234 m/s
    where 3636.282932 is right: 1.63e-05 relative, 15.8 times that run's own published
    relative half-width of 1.03e-06, verdict `supported`, 49 passed / 0 FAILED,
    escalation_required False. That number is the honest size of this hole today. It shares
    a closure with the azimuth bullet above: one reference leg that crosses a propagator
    built from an anisotropic medium at a nonzero azimuth closes both. The statement travels
    with the record in the `own_case_closed_form_gate` diagnostic and in a named exclusion
    in the registry fragment.

  1. THE ISOTROPIC RAYLEIGH SECULAR EQUATION. (2 - x^2)^2 = 4 sqrt(1 - x^2)
     sqrt(1 - kappa^2 x^2) with x = v/c_T, kappa = c_T/c_L, solved by `brentq` to machine
     precision, against the bare-half-space Stroh solver on fused silica
     (c_L 5960, c_T 3760, rho 2203). Closed form 3405.3310104988 m/s; this engine's
     subspace solver returns 3405.3309929519 from exactly one local minimum in the
     subsonic window, a relative error of 5.15e-09, against a declared tolerance of
     1e-06. (The 4.53e-09 an earlier version of this docstring quoted was from a build
     before the tracker changes and no longer reproduces; every number in this section was
     re-measured on the current file.)
  2. THE LOVE-WAVE CLOSED FORM for a slow layer on a fast substrate,
     tan(k h sqrt(v^2/c1^2 - 1)) = mu2 sqrt(1 - v^2/c2^2) / (mu1 sqrt(v^2/c1^2 - 1)),
     on gold (c_T 1200, rho 19300) over fused silica at k*h = 3. Closed form
     1293.3182906278 m/s; the 6x6 Stroh layered solver returns 1293.3182764992 from a
     branch whose shear-horizontal energy fraction is 1.000000, a relative error of
     1.09e-08, against a declared tolerance of 1e-06 -- ROUND 3 TIGHTENED THAT BAR from
     1e-04, which was four decades above what the leg delivers and was reachable through
     the default request; see the `love_limit_tolerance` entry in the gate ledger below for
     the mutation numbers and the measured headroom. This leg is why the
     formulation is the full 6x6 and not a 4x4 sagittal reduction: the Love branch is a
     shear-horizontal solution of the SAME global matrix, so reproducing it tests the
     machinery the primary answer comes out of rather than a second code path.
  3. A CUBIC CRYSTAL against published velocity. Silicon (001) propagating along [100],
     c11 165.7, c12 63.9, c44 79.6 GPa, rho 2329: this engine returns 4918.913190 m/s
     against the 4921 m/s tabulated for that cut and direction, a relative deviation of
     4.241e-04. The bulk velocities along [100] from the same constants come out
     5846.175 (shear, doubly degenerate -- which is why leg 1's subspace treatment
     matters here too) and 8434.833 m/s. This is an EXTERNAL BENCHMARK and it is graded
     against a 1 % tolerance, not against the 1e-06 of leg 1, because the reference is
     a published number carrying its own elastic-constant set and temperature, and the
     deviation is dominated by which c_ij table is used and not by this solver.
  4. A HEXAGONAL CRYSTAL against an independent secular equation of its own. Zinc oxide,
     c-axis along the surface normal, propagating in the basal plane: the sagittal partial
     waves reduce to the quadratic
     c44 c33 X^2 + [c11 c33 + c44^2 - rho v^2 (c44 + c33) - (c13 + c44)^2] X
     + (c11 - rho v^2)(c44 - rho v^2) = 0 in X = p^2, and the traction-free condition on
     the two decaying roots is a 2x2 determinant solved by `brentq`. That route shares NO
     code with the Stroh leg and, more to the point, NO DATA PATH: it reads c11, c13, c33,
     c44 and rho off the shelf entry as scalars and never calls `voigt_matrix`,
     `voigt_to_tensor`, `rotate_about_x3`, `Medium.N`, the Schur subspace or the
     propagator. Closed form 2617.3297240939 m/s; this engine's 6x6 subspace solver
     returns 2617.3297188324, a relative error of 2.01e-09, against a declared tolerance
     of 1e-06. It is graded at 1e-06 and not at 1 % because it is an exact solution of the
     same equations and not a published datum. Measured discriminating power, which is the
     only reason to keep a gate: the 3 % c13 error above moves the Stroh root to
     2611.7145 against the unmoved reference, 2.1e-03 relative, two thousand times the
     tolerance; swapping ZnO's c11 and c33 -- which the review noted is nearly a no-op
     numerically, 209.7 against 210.9 GPa -- moves it 9.4e-05 relative, ninety-four times
     the tolerance. Both now fail this gate.

TWO FURTHER HOLES, NAMED IN ROUND 4 WITH THEIR MEASURED MAGNITUDES RATHER THAN CLOSED
-------------------------------------------------------------------------------------
Neither of these is a physics hole and neither gets a gate, because closing the last hole
with code is what opened the first of these. Both were measured this round, not reasoned.

  - `result_sha256` ON A RECORD OF THIS ENGINE DEPENDS ON WHETHER THE ENTRY IS IN
    `src/engines.py` WHEN `src/lane.py` IS IMPORTED. Until this engine is merged that is a
    property of the harness that produced the record and not of the answer, and no gate can
    see it. `src/lane.py` builds `ENGINE_PARAM_UNITS` over `ENGINES` at import time
    (src/lane.py:288-297), so an ENTRY assigned into `engines.ENGINES` AFTER `import lane`
    contributes NONE of its parameters to that map, while one assigned BEFORE contributes 25
    of them. MEASURED ON THE DEFAULT REQUEST BOTH WAYS THIS ROUND: verdict `supported`,
    escalation_required False, 51 gates at 49 passed / 0 failed / 2 not_applicable, value
    4596.263924484844 m/s, half_width 0.013860328037935687 m/s and `request_sha256`
    2a15ca87c464617c9326f421c0f39ce2cd3d02b2d849e5419cc3d72d00964bd8 are IDENTICAL either
    way and `contract.verify()` passes either way -- but `diagnostics.physlite.checks_run`,
    and the one clause of `physlite_tier_minus_one_screen`'s detail that quotes it, go
    12 -> 14, because `polarisation_purity` then reaches the PhysLite claim, and that detail
    is inside the digest. NOTHING PHYSICAL MOVES: no verdict, no value, no interval, no gate
    count, and the field that does move lives in a gate that is `not_applicable` by design
    and says in its own text that it supports nothing. It is provenance bookkeeping, and the
    response is to say which configuration a stored record came from rather than to gate it:
    this engine's own coverage study regenerates every record with the ENTRY assigned BEFORE
    `src/lane.py` is imported, which is the configuration merging produces, and its
    RUN_REPORT says so and prints the 12 -> 14 consequence. A reader who replays a record the
    other way round will reproduce every number in it and not its `result_sha256`.

  - WHAT A PATHOLOGICAL BUT LEGAL REQUEST COSTS, which is bounded by a REFUSAL and not by an
    answer. The declared box carries no cost ceiling: `tracking_steps` to 400,
    `velocity_scan_points` to 40000 (plus the 2x dense re-scan at every rung),
    `safe_elements_per_wavelength` to 400, `safe_substrate_depth_wavelengths` to 500 and
    `safe_mesh_levels` to 8 are all inside the hard bounds, and extrapolating from the 10.5 s
    the DEFAULT request takes here that is hours of Stroh work and a dense Hermitian
    eigenproblem that does not fit. What makes that a refusal rather than a wrong answer is
    `src/lane.py`'s WORKER_TIMEOUT_DEFAULT = 900.0 s -- a shared file this engine may not
    edit -- together with the fact that this worker contains NO try/except of its own outside
    `_wire.guard_main`, checked by grep this round, so nothing here swallows a failure and
    publishes a derived quantity in its place. NO GATE BOUNDS THE COST and none is offered: a
    cost bar built from the run's own cost is the bar-from-the-quantity-it-judges defect this
    file is otherwise careful about. The soft bounds (`velocity_scan_points` 400 to 6000,
    `tracking_steps` 4 to 40, `safe_mesh_levels` 2 to 4) are the only signal a caller gets
    before the timeout, and they warn rather than refuse.

ROOT TRACKING IS THE RISK, AND THE ENGINE SAYS SO
-------------------------------------------------
A dispersion branch is a curve, and reporting "the fundamental" from an eigenvalue index
or from the lowest root of a determinant is how branch hops enter published dispersion
curves. Nothing here is classified by index. At every rung of an f*h tracking ladder the
whole guided window (v_lo, v_limiting) is scanned, every local minimum of the dispersion
function is refined, every refined root is accepted only if its residual is below
`root_residual_tolerance`, and each accepted root is then classified by
POLARISATION and DEPTH PROFILE: the mode shape is reconstructed from the null vector of
the traction block, propagated through the layer with the same exponential, continued into
the substrate inside the decaying subspace (exactly, via the 3x3 restriction of N to that
subspace, so no growing solution can contaminate it), and integrated to give the energy
fraction in each displacement component and the penetration depth in wavelengths. On a
material whose sagittal plane is a mirror plane the separation is exact: measured on gold
over fused silica at k*h = 3, the Love root comes out (u1, u2, u3) = (0.0000, 1.0000,
0.0000) and the sagittal fundamental (0.0881, 0.0000, 0.9119).

The tracker's own step is then gated. `max_tracking_step_fraction` is a DECLARED bound on
the fractional change of the fundamental between neighbouring rungs, and exceeding it is a
numerical FAILURE, not something to smooth: a branch hop and a genuinely steep piece of a
branch look identical to a curve-fitter and only the caller's declared bound separates
them. Three further gates cover the same risk from other sides, and all four were written
against one measured failure rather than out of caution.

THE MEASURED FAILURE, because it is the most useful thing in this file. Gold over fused
silica at f*h = 155 m/s: the sagittal fundamental and the fundamental Love mode sit 3.6
m/s apart inside a 3.4 km/s guided window. With `velocity_scan_points = 200` (spacing 17
m/s) the two present as ONE local minimum, the deeper of them -- the Love root -- is the
one that survives, the requested sagittal branch is therefore absent from the classified
set at some wavenumbers and present at others, and the k*h fixed point
k*h = 2*pi*f*h/v(k*h) enters a period-6 limit cycle it never leaves. An earlier version of
this worker returned the last iterate of that cycle: 2944.51 m/s, with a
boundary-determinant residual of 1e-09, a polarisation fraction of 1.000000, and a k*h
that belonged to a different velocity. Every check it had passed. What caught it was the
two-solver gate -- SAFE said 1959.00 and the spread was 33.5 % -- and that is the whole
argument for building both legs before publishing either. Re-run at 3000 scan points
(measured this round: spacing 1.13371 m/s, root gap 3.5652 m/s) the Stroh leg converges in
33 iterations to 1958.9972683773897 m/s against SAFE's 1959.001189 m/s, a relative spread
of 2.00e-06, verdict `supported`, so the pathology was resolution and SAFE was right. (The
"29 iterations" and "1.98e-06" an earlier version of this paragraph quoted were from a
build before the tracker changes and do not reproduce; 33 and 2.00e-06 are what the current
file gives at `tracking_steps` = 6. At `tracking_steps` = 4 even 3000 points does not
settle -- 2874.4130 m/s, four failed gates -- so the rung count matters here as much as the
scan does, and neither number should be read without the other.) Four gates cover this risk
independently: `the_wavenumber_fixed_point_converged` (the iteration is no longer allowed to
return a non-converged iterate), `the_velocity_scan_resolves_every_guided_branch` (re-scan
at twice the density, same root count and the fundamental moving by less than
`scan_density_shift_tolerance`), `the_branch_tracker_never_hopped` (fractional change per
rung against `max_tracking_step_fraction`) and the two-solver gate itself. MEASURED on the
200-point request AS THIS PARAGRAPH DEFINES IT -- {layer_code 4, substrate_code 0, f*h 155,
velocity_scan_points 200} and NOTHING ELSE, so `tracking_steps` is the registry default of 6
-- re-run in round 4 through src/lane.py run_one: the verdict is `inconclusive` with exactly
those four FAILED, and the figures are re-scan 0.0202 relative at 2 roots against 2, the
fixed point not converged in 60 steps, a 0.44 tracker step over 5 steps against the declared
0.25, and a two-solver spread of 0.348 (Stroh 3005.157775 m/s against SAFE 1959.001189 m/s).
A warning gate rides along, because 200 points is below the recommended floor of 400. THE
FIVE FIGURES AN EARLIER REVISION OF THIS PARAGRAPH QUOTED HERE -- 0.307 relative at 3 roots
against 2, a 0.3621 tracker step, a 0.335 spread and 923.849 m/s of root separation -- ARE
WITHDRAWN FROM THIS REQUEST: they do reproduce, but only with `tracking_steps` = 4 added,
which is golden case 4 and a different request, and this paragraph treats the rung count as a
separate variable two sentences above. The gate identity was right on both. A FIFTH gate,
`neighbouring_guided_roots_are_separated_by_more_than_the_scan_spacing`, is what an even
earlier version named in place of the tracker gate, and on the request as defined here it
PASSES (940.064 m/s apart against a 51.2563 m/s requirement, i.e. 3 cells of a 17.0854 m/s
spacing) because the coarse scan has already lost the near-degenerate pair it would have
complained about; it is a real check and it fires elsewhere, but it is not one of the four
that catch this case.

WHAT WOULD MAKE THIS WRONG, AND IS THEREFORE GATED
--------------------------------------------------
  - a stiffness tensor that is not positive definite, which is not a material and whose
    Stroh roots are meaningless rather than merely inaccurate;
  - a propagation direction whose sagittal plane is NOT a mirror plane of both media. The
    polarisation classification this engine relies on is only exact when the
    shear-horizontal motion decouples, which for a cubic crystal holds along [100] and
    [110] on (001) and fails in between. `propagation_azimuth_deg = 30` on silicon is
    refused as out of scope rather than answered with a mixed mode called "the Love
    branch";
  - a layer/substrate pair with no guided branch of the requested class at the requested
    f*h, refused rather than answered with whichever local minimum of the determinant
    happened to be lowest. That refusal fires on an ordinary and important case and not
    only on a pathological one: `propagation_azimuth_deg = 45` on silicon passes the mirror
    gate -- [110] on (001) IS a mirror-plane direction -- and is then refused because the
    limiting velocity along [110] is 4674.920 m/s and the well-known Si [110] surface wave
    near 5085 m/s lies above it and is a pseudo-SAW with a complex velocity. Leaky branches
    are outside this engine, and saying so in a refusal is the point;
  - k*h beyond `max_kh`, where the propagator's dynamic range eats the root.

WHAT THE GATES CATCH, AND WHAT CHANGED AFTER AN INDEPENDENT REVIEW MEASURED THEM
--------------------------------------------------------------------------------
Every claim in this section was measured by mutating a COPY of this worker and re-running,
which is the only way a claim about gate coverage is worth anything.

  - `refinement_ladder_is_a_usable_error_estimate` is NO LONGER computed by
    `_wire.reference_gate`; this worker emits it itself with `applicable=False` on every
    run. The helper asks whether a refinement ladder bounds its own distance to a closed
    form, and it reads `ladder_low`/`ladder_high` -- which here are the two SOLVERS'
    velocities, not the rungs of any ladder. "Do those two brackets contain the closed
    form" is then true by construction whenever either solver is right, so the gate could
    not fail. RE-MEASURED THIS ROUND against the helper as it stands on disk, by handing it
    the uncertainty dict of an actual run rather than by reading the code: on the Love
    request with the propagator's k*h inflated by 1 %, published 1296.326525 m/s against a
    closed form of 1297.770061 m/s at that run's own settled k*h -- a relative gap of
    1.11e-03 -- the helper returns `passed` and prints "the gap is 1.775 ladder half-widths
    and the ladder does bracket the reference", because `ladder_low`/`ladder_high` there are
    the two solvers' own velocities, 1296.326525 and 1297.953321. This engine's own gates DO
    refuse that run (`inconclusive`, three failed), but this one does not. The gate is emitted rather than deleted so that its
    inapplicability is on the record; `_wire.reference_gate` already does exactly this for
    a `sensitivity_interval`, and extending it to `model_discrepancy_interval` is in
    SHARED_FILE_EDITS rather than applied, because that file is shared.
  - `the_closed_form_for_this_request_is_reproduced` confronts the answer with a closed
    form for the CALLER'S case when one exists -- an isotropic Love request, or a
    homogeneous isotropic half-space. TWO THINGS ABOUT IT CHANGED AFTER A SECOND ROUND OF
    MEASUREMENT, and both were defects the first version of it introduced.
    (a) IT USED TO BE EMITTED ON EVERY RUN, with `not_applicable` wherever no closed form
    exists. That is the ordinary case here, so `escalation_required` came back True on
    EVERY clean run -- the reference case, ZnO, the Love branch, all of them -- because
    src/contract.py raises the flag for any `not_applicable` numerical gate that is not
    listed in its INAPPLICABLE_BY_DESIGN set. A gate that fires on healthy input is a
    defect and not a safeguard, and whitelisting the name would have meant editing a shared
    file this engine may not touch, so the gate is now emitted only where it can be
    evaluated. The cost is real and is not hidden: the record no longer carries a GATE
    saying the confrontation did not happen, so it carries the `own_case_closed_form_gate`
    diagnostic saying so in plain words instead, and the fragment carries an exclusion
    naming it. RE-MEASURED THIS ROUND on the reference case through src/lane.py run_one, and
    the counts are not what an earlier version of this paragraph said (17 / 0 / 1 -- a build
    with fewer declared parameters, and it does not reproduce): 51 gates, 49 passed, 0
    failed, 2 not_applicable (`refinement_ladder_is_a_usable_error_estimate` and
    `physlite_tier_minus_one_screen`, both of which ARE in
    src/contract.INAPPLICABLE_BY_DESIGN), escalation_required False, value unchanged at
    4596.263924484844, 9.47 s.
    (b) ITS TOLERANCE USED TO BE BORROWED from the corresponding pinned leg, which put the
    Love own-case bar at `love_limit_tolerance` = 1e-04 while the gap it actually measures on
    a healthy run is 1.87e-09. Three and a half decades of slack, and reachable. That claim
    is re-measured rather than remembered, and the way to re-measure a withdrawn default is
    to ASK for it, since both bars are declared parameters: on a copy of this file carrying a
    0.03 % error in the propagator thickness, the Love request {layer_code 4, substrate_code
    0, branch_code 1, f*h 600, tracking_steps 20} with `love_limit_tolerance` = 1e-04,
    `own_case_closed_form_tolerance` = 1e-04 and `method_agreement_tolerance` = 5e-03 -- the
    three round-1 defaults -- returns `supported` with 49 passed and ZERO FAILED, publishing
    1297.9038734500273 m/s where 1297.95328352872 is right: 3.81e-05 relative against that
    run's own 1.93e-05 relative half-width, so the interval did not cover the truth. The gate
    now has its own parameter, `own_case_closed_form_tolerance`, defaulting to 1e-06.
    Measured gaps on healthy runs, which is what sets it: 1.87e-09 on the Au/SiO2 Love branch
    and 1.67e-09 (fused silica), 2.32e-09 (aluminium at f*h = 50), 5.95e-09 (gold) on a
    homogeneous isotropic half-space, each of them re-measured on this file this round.
    Measured discriminating power at the shipped bars, on fresh copies of THIS file driven
    through src/lane.py: the same 0.03 % error now returns `inconclusive` with TWO failed
    gates, this one at 3.38e-05 against 1e-06 and `love_wave_limit_matches_the_closed_form`
    at 3.26e-05 against 1e-06; the 1 % error returns `inconclusive` with three, this one at
    1.11e-03 in the company of `the_two_solvers_agree_within_the_declared_tolerance` and
    `love_wave_limit_matches_the_closed_form`. The residual undetectable window on the
    shear-horizontal branch is therefore bounded by this gate at a few times 1e-06 rather
    than by the 1e-04 it used to borrow.
  - `love_limit_tolerance`, THE ROUND-3 CHANGE, and the one that closes a wrong-silent path
    on the ORDINARY case rather than on a corner. It defaulted to 1e-04 while the pinned Love
    leg achieves 1.09e-08, and because that leg crosses the same layer propagator every
    request crosses, those four decades of slack were reachable THROUGH ANY REQUEST -- the
    default layered anisotropic one included, where no own-case closed form exists and this
    leg is the only thing standing over the propagator. Measured by asking for the withdrawn
    default on the DEFAULT request, on copies of this worker: with `love_limit_tolerance` =
    1e-04, a factor 1.0003 on k*h inside the propagator returns `supported`,
    escalation_required False, 49 passed / 0 FAILED, publishing 4596.176642527243 m/s, and a
    factor 1.0009 likewise at 4596.002021544765 m/s. The default is now 1e-06. Headroom,
    because a bar tightened past what the method delivers is a false-failure machine: the leg
    delivers 1.09e-08 at the shipped `love_reference_kh` = 3.0, and sweeping the whole
    declared parameter box -- `velocity_scan_points` 400 to 40000, `root_residual_tolerance`
    1e-06 to 1e-02, `polarisation_purity` 0.5 to 1.0, `sublayer_wavenumber_thickness` 1e-03
    to 20, `love_reference_kh` 0.05 to 20 -- the worst value the leg returns anywhere it
    finds the right root is that same 1.09e-08, so 1e-06 is 92x of measured headroom. The two
    corners where it does NOT find the right root (`velocity_scan_points` = 40, and
    `love_reference_kh` = 50, which is past the declared soft ceiling of 10) return 0.495 and
    0.665, and those failed at the old bar too; `root_residual_tolerance` = 1e-09 makes the
    leg pick 1933.99 m/s and 1e-12 makes it find no root, both of which fail at either bar
    and are honest failures of the leg rather than of the bar. AT THE NEW BAR, on the DEFAULT
    request: 1.0003 -> `inconclusive`, 48 passed / 1 failed, this gate at 3.26e-05 against
    1e-06; 1.0009 -> `inconclusive` at 9.76e-05; 1.01 -> `inconclusive` at 1.07e-03 with the
    two-solver gate failing beside it. The bar printed on the mutant records is the same
    1e-06 the clean record prints, and every clean shape re-run this round -- the reference
    case, ZnO, ZnO at 15 and 30 degrees, silicon on fused silica, three homogeneous
    half-spaces, the Love branch, the five study legs -- passes it. Because it is a declared
    parameter, a caller CAN put it back to 1e-04 and re-open the window; that is deliberate,
    and the two G-runs above are exactly what that looks like.
  - `method_agreement_tolerance` defaulted to 5e-3, four decades above the 4.368892e-07
    spread the engine achieves on the reference case, and that slack was reachable:
    on a copy of this worker carrying the
    1 %-thickness error, the Love request with `method_agreement_tolerance` = 5e-03 asked for
    explicitly returns Stroh 1296.326525 against SAFE 1297.953321 m/s, a spread of 1.6268 m/s
    and 1.25e-03 relative, with this gate PASSING; the published velocity was wrong by
    1.11e-03. The default is now 5e-4. It is still a backstop and not a
    statement of achievable agreement: the spread measured over the shelf pairs runs from
    2.919953e-08 (gold on fused silica, Love branch) through 4.368892e-07 (the reference
    case) to 4.007466e-05 (fused silica on ZnO), all three re-measured this round; it is
    dominated by the SAFE leg's clamped truncation depth, and 5e-4 leaves the worst of them
    about a decade of headroom while still failing the mutant.
  - `the_zero_thickness_limit_recovers_the_bare_substrate_rayleigh_velocity` previously
    asserted in its own detail text that "swapping the two media in the global matrix
    breaks exactly this and nothing else". That was false, and printed beside the word
    `passed`: the media swap was measured to leave this gate reporting the loaded and bare
    velocities identical to every digit, because at k*h ~ 1e-4 the propagator is the
    identity whatever medium builds it. The text now says what the gate tests -- the h -> 0
    continuity of the SUBSTRATE side -- and credits the media-swap catch to the two-solver
    gate and the Love leg, which are where it was measured.
  - `the_zero_thickness_limit_recovers_the_bare_substrate_rayleigh_velocity` ALSO ABSTAINS
    NOW WHEN THE UNLOADED HALF-SPACE HAS NO GUIDED SAGITTAL ROOT, which is a reachable
    request and not a hypothetical: gold on silicon (001) at `propagation_azimuth_deg` = 45
    passes the mirror gate and does have a loaded guided branch, but the BARE substrate
    along [110] has none -- the familiar 5085 m/s branch is a pseudo-SAW above the 4674.920
    m/s limiting velocity, which this file's own exclusions already said. The gate's
    condition was evaluated there anyway, came out False because the bare root is None, and
    a failing `physical` gate routes to `contradicted`: the engine asserted a physical
    inconsistency on the strength of a comparison it had never made. MEASURED THIS ROUND,
    by mutation on a copy of the SHIPPED file rather than by quoting a build that no longer
    exists -- revert this one gate's `applicable=(branch_code == 0 and bare_rayleigh is not
    None)` to `applicable=(branch_code == 0)`, change nothing else, and re-run
    {substrate_code 2, layer_code 4, azimuth 45, f*h 800} through src/lane.py run_one:
    `contradicted`, 51 gates, 47 passed / 2 failed, escalation_required False, the second
    failure being this gate. The shipped file on the same request: `not_applicable` with a
    detail naming the missing bare root and printing the window it searched (360.000 to
    4674.920 m/s), 47 passed / 1 failed / 3 not_applicable, and the verdict is `inconclusive`
    -- the OTHER failing gate there,
    neighbouring_guided_roots_are_separated_by_more_than_the_scan_spacing, is numerical and
    still refuses to publish, which is the right outcome. (An earlier revision of this
    paragraph also quoted the pre-fix gate detail as reading "None m/s against None m/s".
    That was a round-1 observation of a build with a different detail selector, it is not
    what the minimal revert above prints, and it is therefore withdrawn rather than
    re-printed.) Escalating rather than
    contradicted is correct: a physical check that did not run has verified nothing, and it
    has certainly not refuted anything.
  - `the_wavenumber_fixed_point_converged` used to end its detail with "the measured cause
    when it fails is two branches closer together than the scan can separate -- see the
    root-separation gate", and that was a gate asserting a cause it had not established, in
    the same class as the zero-thickness sentence two bullets down. The counter-example is
    measured and is in this engine's own coverage study:
    studies/saw_layer_thickness_selection/FINDINGS/F1, PMMA on silicon (001)[100] at
    f*h = 363 m/s with 3000 scan points, fails this gate while the closest guided pair sits
    296.3566 m/s apart against a scan spacing of 1.7508 m/s -- 169 cells -- with
    `neighbouring_guided_roots_are_separated_by_more_than_the_scan_spacing` PASSING, and 6000
    scan points reproduce the same suppressed 4002.1577 m/s to 1.2e-08. The string now names
    BOTH candidate causes and prints the root gap, the scan spacing and their ratio on every
    run, so a reader can tell which one they are in instead of being sent to the wrong knob.
    Re-measured on that exact request this round: `inconclusive`, 48 passed / 1 failed,
    velocity 4002.1576859349507 m/s suppressed, 63.8 s.
  - TWO BARS THAT WERE BARE LITERALS ARE NOW DECLARED PARAMETERS, so that a reader can see
    what they are worth and a caller can move them. Neither default changed, so no verdict
    moved. `scan_density_shift_tolerance` (was `dense_shift <= 1e-7`) is the tightest bar in
    the engine relative to what the method delivers: MEASURED on the reference case this
    round, the re-scan at twice the density moves the fundamental by 1.5338709455724355e-08,
    only 6.5x below the bar, which makes it the one place a legitimate request is most likely
    to fail for no physical reason -- the honest thing is to say so and let it be raised, not
    to leave it unmeasured. `zero_thickness_limit_tolerance` (was `<= 1e-3`) is the opposite
    case: MEASURED on the reference case the h -> 0 gap is 7.66e-06 against 1e-03, about 130x
    of slack, so the default is a loose backstop and the gate is not currently discriminating
    at anything like its resolution. Both numbers are now printed in the gates' own details
    on every run, beside the bar, so neither is a number a reader has to take on trust.
  - No gate was removed. One gate,
    `the_closed_form_for_this_request_is_reproduced`, is no longer EMITTED on requests where
    it cannot be evaluated; see the ledger entry above for what that costs and where the
    missing statement went.

WHAT IS NOT IN HERE
-------------------
No piezoelectric coupling: ZnO is on the shelf with its purely elastic constants and the
velocity returned for it is the elastic one, which for a real ZnO SAW device is the wrong
number by the electromechanical coupling. No attenuation, no viscoelasticity, no leaky or
pseudo-surface branches, no metallisation or grating, one layer only, and no temperature
dependence of any elastic constant.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np                                                          # noqa: E402
import scipy.linalg as sla                                                  # noqa: E402
from scipy.optimize import brentq, minimize_scalar                          # noqa: E402

from _wire import (emit, gate, guard_main, not_established, read_params,     # noqa: E402
                   refinement_uncertainty, widen_to)
# `reference_gate` is deliberately NOT imported any more: see the
# `refinement_ladder_is_a_usable_error_estimate` gate below, which this worker now emits
# itself with applicable=False because that helper cannot fail on a two-solver
# model-discrepancy interval.

ENGINE_VERSION = ("from-scratch Stroh 6x6 partial-wave surface-wave solver (sorted complex "
                  "Schur invariant subspace + QR-stabilised exponential layer propagator) "
                  "cross-checked against a from-scratch 1-D SAFE eigensolver on "
                  "scikit-fem; no acoustics or guided-wave library is imported anywhere")

# ---------------------------------------------------------------------------------------
# THE MATERIAL SHELF. Literal-only on purpose: the registry fragment reads the ceiling of
# this dict with `ast.literal_eval` and never imports this module, because this module's
# top-level imports are numpy and scipy and the registry has to be importable on a box
# that has neither. Adding a row here widens the declared parameter domain with it.
#
# `published_surface_wave_m_per_s` is a free-surface fundamental Rayleigh velocity for the
# cut and direction named in `published_cut`, 0.0 meaning none is shelved -- which is the
# honest state for most of these and turns the benchmark comparison for that material into
# a `not_applicable`, never into a silent pass.
# ---------------------------------------------------------------------------------------
MATERIALS = {
    0: {
        "name": "fused silica",
        "symmetry": "isotropic",
        "density_kg_per_m3": 2203.0,
        "longitudinal_velocity_m_per_s": 5960.0,
        "shear_velocity_m_per_s": 3760.0,
        "published_surface_wave_m_per_s": 0.0,
        "published_cut": "",
    },
    1: {
        "name": "aluminium",
        "symmetry": "isotropic",
        "density_kg_per_m3": 2700.0,
        "longitudinal_velocity_m_per_s": 6420.0,
        "shear_velocity_m_per_s": 3040.0,
        "published_surface_wave_m_per_s": 0.0,
        "published_cut": "",
    },
    2: {
        "name": "silicon",
        "symmetry": "cubic",
        "density_kg_per_m3": 2329.0,
        "c11_GPa": 165.7,
        "c12_GPa": 63.9,
        "c44_GPa": 79.6,
        "published_surface_wave_m_per_s": 4921.0,
        "published_cut": "(001) surface, [100] propagation",
    },
    3: {
        "name": "diamond",
        "symmetry": "cubic",
        "density_kg_per_m3": 3515.0,
        "c11_GPa": 1076.0,
        "c12_GPa": 125.0,
        "c44_GPa": 577.0,
        "published_surface_wave_m_per_s": 0.0,
        "published_cut": "",
    },
    4: {
        "name": "gold",
        "symmetry": "isotropic",
        "density_kg_per_m3": 19300.0,
        "longitudinal_velocity_m_per_s": 3240.0,
        "shear_velocity_m_per_s": 1200.0,
        "published_surface_wave_m_per_s": 0.0,
        "published_cut": "",
    },
    5: {
        "name": "zinc oxide, c-axis along the surface normal, elastic constants only",
        "symmetry": "hexagonal_c_along_x3",
        "density_kg_per_m3": 5665.0,
        "c11_GPa": 209.7,
        "c12_GPa": 121.1,
        "c13_GPa": 105.1,
        "c33_GPa": 210.9,
        "c44_GPa": 42.5,
        "published_surface_wave_m_per_s": 0.0,
        "published_cut": "",
    },
    6: {
        "name": "poly(methyl methacrylate)",
        "symmetry": "isotropic",
        "density_kg_per_m3": 1190.0,
        "longitudinal_velocity_m_per_s": 2700.0,
        "shear_velocity_m_per_s": 1330.0,
        "published_surface_wave_m_per_s": 0.0,
        "published_cut": "",
    },
}

VOIGT_PAIRS = ((0, 0), (1, 1), (2, 2), (1, 2), (0, 2), (0, 1))

# The four verification legs are pinned here and not taken from the request, so that a
# caller cannot make them easier by choosing a friendlier material.
ISOTROPIC_LEG_MATERIAL = 0     # fused silica
LOVE_LEG_LAYER = 4             # gold, the slow layer
LOVE_LEG_SUBSTRATE = 0         # fused silica, the fast substrate
CUBIC_LEG_MATERIAL = 2         # silicon, (001)/[100]
HEX_LEG_MATERIAL = 5           # zinc oxide, the only hexagonal row on the shelf


# ======================================================================================
# elastic tensors
# ======================================================================================

def voigt_matrix(entry: dict, c12_override_GPa: float | None = None) -> np.ndarray:
    """The 6x6 Voigt stiffness in Pa, in the crystal frame."""
    sym = entry["symmetry"]
    C = np.zeros((6, 6))
    if sym == "isotropic":
        rho = entry["density_kg_per_m3"]
        mu = rho * entry["shear_velocity_m_per_s"] ** 2
        lam = rho * entry["longitudinal_velocity_m_per_s"] ** 2 - 2.0 * mu
        if c12_override_GPa is not None:
            lam = c12_override_GPa * 1e9
        for i in range(3):
            for j in range(3):
                C[i, j] = lam
            C[i, i] = lam + 2.0 * mu
        for i in range(3, 6):
            C[i, i] = mu
    elif sym == "cubic":
        c11 = entry["c11_GPa"] * 1e9
        c12 = (entry["c12_GPa"] if c12_override_GPa is None else c12_override_GPa) * 1e9
        c44 = entry["c44_GPa"] * 1e9
        for i in range(3):
            for j in range(3):
                C[i, j] = c12
            C[i, i] = c11
        for i in range(3, 6):
            C[i, i] = c44
    elif sym == "hexagonal_c_along_x3":
        c11 = entry["c11_GPa"] * 1e9
        c12 = (entry["c12_GPa"] if c12_override_GPa is None else c12_override_GPa) * 1e9
        c13 = entry["c13_GPa"] * 1e9
        c33 = entry["c33_GPa"] * 1e9
        c44 = entry["c44_GPa"] * 1e9
        C[0, 0] = C[1, 1] = c11
        C[2, 2] = c33
        C[0, 1] = C[1, 0] = c12
        C[0, 2] = C[2, 0] = C[1, 2] = C[2, 1] = c13
        C[3, 3] = C[4, 4] = c44
        C[5, 5] = 0.5 * (c11 - c12)
    else:                                                     # pragma: no cover
        raise ValueError(f"unknown symmetry {sym!r}")
    return C


def voigt_to_tensor(C6: np.ndarray) -> np.ndarray:
    C = np.zeros((3, 3, 3, 3))
    for I, (i, j) in enumerate(VOIGT_PAIRS):
        for J, (k, l) in enumerate(VOIGT_PAIRS):
            v = C6[I, J]
            for (a, b) in ((i, j), (j, i)):
                for (c, d) in ((k, l), (l, k)):
                    C[a, b, c, d] = v
    return C


def rotate_about_x3(C: np.ndarray, angle_deg: float) -> np.ndarray:
    """Rotate the stiffness tensor about the surface normal x3 by `angle_deg`.

    This is how the propagation direction inside the surface plane is chosen: the crystal
    is turned under a fixed (x1 = propagation, x3 = depth) frame.
    """
    t = math.radians(angle_deg)
    c, s = math.cos(t), math.sin(t)
    R = np.array([[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]])
    return np.einsum("ip,jq,kr,ls,pqrs->ijkl", R, R, R, R, C, optimize=True)


def sagittal_mirror_defect(C: np.ndarray) -> float:
    """Largest |C_ijkl| over index sets with an ODD number of 2s, relative to max |C|.

    The sagittal plane x1-x3 is a mirror plane exactly when every such component
    vanishes; those are the components that couple u2 to (u1, u3). Zero means the
    shear-horizontal motion decouples and the polarisation classification is exact.
    """
    scale = float(np.abs(C).max())
    worst = 0.0
    for i in range(3):
        for j in range(3):
            for k in range(3):
                for l in range(3):
                    if ((i == 1) + (j == 1) + (k == 1) + (l == 1)) % 2 == 1:
                        worst = max(worst, abs(float(C[i, j, k, l])))
    return worst / scale if scale > 0 else 0.0


def bulk_velocities_along_x1(C: np.ndarray, rho: float) -> np.ndarray:
    """The three bulk phase velocities for propagation along x1 (Christoffel of Q)."""
    Q = C[:, 0, :, 0]
    ev = np.linalg.eigvalsh(0.5 * (Q + Q.T)) / rho
    return np.sqrt(np.maximum(ev, 0.0))


# ======================================================================================
# the Stroh solver
# ======================================================================================

class Medium:
    """One elastic medium, non-dimensionalised by a shared stiffness scale."""

    def __init__(self, entry: dict, azimuth_deg: float, c12_override_GPa, cref: float):
        self.entry = entry
        self.name = entry["name"]
        self.rho = float(entry["density_kg_per_m3"])
        self.C6 = voigt_matrix(entry, c12_override_GPa)
        self.C = rotate_about_x3(voigt_to_tensor(self.C6), azimuth_deg)
        self.cref = cref
        self.Q = self.C[:, 0, :, 0] / cref
        self.R = self.C[:, 0, :, 2] / cref
        self.T = self.C[:, 2, :, 2] / cref
        self.Tinv = np.linalg.inv(self.T)
        self.rho_over_cref = self.rho / cref
        self.voigt_eigenvalues = np.linalg.eigvalsh(0.5 * (self.C6 + self.C6.T))
        self.mirror_defect = sagittal_mirror_defect(self.C)

    def N(self, v: float) -> np.ndarray:
        """The Stroh matrix at phase velocity v, with dxi/dx3 = i k N xi."""
        rv = self.rho_over_cref * v * v
        N = np.empty((6, 6))
        N[:3, :3] = -self.Tinv @ self.R.T
        N[:3, 3:] = self.Tinv
        N[3:, :3] = self.R @ self.Tinv @ self.R.T - (self.Q - rv * np.eye(3))
        N[3:, 3:] = -self.R @ self.Tinv
        return N

    def decaying_subspace(self, v: float):
        """An ORTHONORMAL basis of the subspace of waves decaying as x3 -> +infinity.

        Taken from a sorted complex Schur factorisation, not from eigenvectors: an
        isotropic medium has a double Stroh root and its eigenvectors are undefined, while
        the invariant subspace is unique. See the module docstring for what the
        eigenvector version did on fused silica.
        """
        N = self.N(v)
        T_, Z, sdim = sla.schur(N, output="complex", sort=lambda x: x.imag > 1e-12)
        return Z[:, :sdim], int(sdim), np.diag(T_)[:sdim]

    def partial_wave_slownesses(self, v: float) -> np.ndarray:
        return np.linalg.eigvals(self.N(v))


def limiting_velocity(sub: Medium, v_lo: float, v_hi: float, decay_floor: float) -> float:
    """The largest v for which every substrate partial wave still decays with depth.

    Bisection on the predicate rather than a formula, because for an anisotropic substrate
    the transonic state is not in general the bulk wave travelling along x1. Measured on
    silicon (001): along [100] the limiting velocity is 5649.720 m/s while the slow bulk
    shear wave travelling along [100] is 5846.175 m/s, so the formula an isotropic
    derivation suggests overstates the window by 3.5 % and would put spurious roots in it.
    Along [110] the two coincide at 4674.920 m/s, which is why the Si [110] surface wave
    near 5085 m/s is a pseudo-SAW and not a guided branch at all.
    """
    def guided(v):
        p = sub.partial_wave_slownesses(v)
        return bool(np.min(np.abs(p.imag)) > decay_floor)

    if not guided(v_lo):
        return float("nan")
    lo, hi = v_lo, v_hi
    if guided(hi):
        return hi
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if guided(mid):
            lo = mid
        else:
            hi = mid
    return lo


def dispersion_function(layer: Medium, sub: Medium, v: float, kh: float, nsub: int):
    """Smallest singular value of the traction block of the surface state subspace.

    Zero exactly on a guided mode. The 6x3 basis is carried up from the substrate with the
    exact propagator expm(-i k delta N_layer) and re-orthonormalised by a QR at every
    sublayer, which is what keeps the true zero above the round-off floor at large k*h.
    Returns (sigma_min, Y) with Y the 6x3 orthonormal basis at the free surface.
    """
    Vs, sdim, _ = sub.decaying_subspace(v)
    if sdim != 3:
        return 1.0, None
    Y = Vs.astype(complex)
    if kh > 0.0 and nsub > 0:
        W = sla.expm(-1j * (kh / nsub) * layer.N(v))
        for _ in range(nsub):
            Y = W @ Y
            Y, _ = sla.qr(Y, mode="economic")
    s = np.linalg.svd(Y[3:, :], compute_uv=False)
    return float(s[-1]), Y


def scan_roots(fn, v_lo: float, v_hi: float, npoints: int, residual_tol: float):
    """Every local minimum of `fn` on (v_lo, v_hi), refined, kept if it is a true zero."""
    vs = np.linspace(v_lo, v_hi, int(npoints))
    ys = np.array([fn(v) for v in vs])
    roots = []
    for j in range(1, len(vs) - 1):
        if ys[j] < ys[j - 1] and ys[j] <= ys[j + 1]:
            r = minimize_scalar(fn, bounds=(vs[j - 1], vs[j + 1]), method="bounded",
                                options={"xatol": 1e-11 * abs(vs[j]), "maxiter": 300})
            if r.fun < residual_tol:
                roots.append((float(r.x), float(r.fun)))
    roots.sort()
    deduped = []
    for v, res in roots:
        if deduped and abs(v - deduped[-1][0]) <= 1e-7 * abs(v):
            if res < deduped[-1][1]:
                deduped[-1] = (v, res)
            continue
        deduped.append((v, res))
    return deduped, int(np.sum(ys < residual_tol))


def mode_profile(layer: Medium, sub: Medium, v: float, kh: float, nsub: int,
                 Y: np.ndarray, tail_wavelengths: float = 4.0, nsamp: int = 33):
    """Polarisation fractions, layer energy fraction and penetration depth of a mode.

    The layer part is the same exponential propagator. The substrate part is evaluated
    INSIDE the decaying subspace, by exponentiating the 3x3 restriction Vs^H N Vs, so a
    growing partial wave cannot be excited by round-off however deep the tail is sampled.
    """
    Vs, sdim, ps = sub.decaying_subspace(v)
    Bq = Y[3:, :]
    _, _, Vh = np.linalg.svd(Bq)
    q = Vh[-1].conj()
    xi0 = Y @ q
    scale = np.linalg.norm(xi0[:3])
    if scale <= 0:
        return None
    xi0 = xi0 / scale

    NL = layer.N(v)
    if kh > 0.0:
        zs = np.linspace(0.0, kh, nsamp)
        us = np.array([(sla.expm(1j * z * NL) @ xi0)[:3] for z in zs])
        w_layer = np.trapezoid(np.abs(us) ** 2, zs, axis=0)
        xih = sla.expm(1j * kh * NL) @ xi0
    else:
        w_layer = np.zeros(3)
        xih = xi0

    Nres = Vs.conj().T @ sub.N(v) @ Vs
    c0 = Vs.conj().T @ xih
    ss = np.linspace(0.0, 2.0 * math.pi * tail_wavelengths, 2 * nsamp)
    ut = np.array([(Vs @ (sla.expm(1j * s * Nres) @ c0))[:3] for s in ss])
    w_tail = np.trapezoid(np.abs(ut) ** 2, ss, axis=0)

    total = w_layer + w_tail
    tot = float(total.sum())
    if tot <= 0:
        return None
    frac = total / tot
    min_imag = float(np.min(np.array([p.imag for p in ps])))
    penetration = (1.0 / (2.0 * math.pi * min_imag)) if min_imag > 0 else float("inf")
    return {
        "polarisation_fractions": [float(x) for x in frac],
        "sagittal_fraction": float(frac[0] + frac[2]),
        "shear_horizontal_fraction": float(frac[1]),
        "layer_energy_fraction": float(w_layer.sum() / tot) if kh > 0 else 0.0,
        "penetration_depth_wavelengths": penetration,
        "surface_displacement": [complex(x) for x in xi0[:3]],
    }


def classify(layer: Medium, sub: Medium, kh: float, nsub: int, roots, purity: float):
    """Attach a polarisation class to every root. Never by index -- always by profile."""
    out = []
    for v, res in roots:
        _, Y = dispersion_function(layer, sub, v, kh, nsub)
        if Y is None:
            continue
        prof = mode_profile(layer, sub, v, kh, nsub, Y)
        if prof is None:
            continue
        if prof["sagittal_fraction"] >= purity:
            cls = "sagittal"
        elif prof["shear_horizontal_fraction"] >= purity:
            cls = "shear_horizontal"
        else:
            cls = "mixed"
        out.append({"velocity_m_per_s": v, "residual": res, "class": cls, **prof})
    return out


def solve_at_fh(layer: Medium, sub: Medium, fh: float, v_guess: float, v_lo: float,
                v_hi: float, npoints: int, residual_tol: float, purity: float,
                sublayer_kh: float, want: str = "sagittal", tol: float = 1e-12,
                max_iter: int = 60, damp_after: int = 12):
    """The whole classified guided-root set at a frequency-thickness product f*h.

    Both solvers naturally answer "what is v at this k*h"; the request declares f*h, so the
    wavenumber is a fixed point of k*h = 2*pi*f*h/v(k*h) on the REQUESTED branch.

    The iteration is undamped for `damp_after` steps and then square-root damped, and
    whether it converged is REPORTED rather than assumed. That is not defensive
    programming, it is the one place this engine was measured to go wrong: on gold over
    fused silica at f*h = 155 m/s the sagittal fundamental and the Love fundamental sit
    within 10 m/s of each other, an 800-point scan of the 3.4 km/s guided window cannot
    separate them, the iteration therefore alternates between two branches forever, and an
    earlier version of this function returned the 40th iterate with a perfect residual and
    a k*h that did not belong to it. `converged` is now a gate, and the root separation
    against the scan spacing is a second one.
    """
    kh = 2.0 * math.pi * fh / max(v_guess, 1e-9)
    iters = 0
    modes = []
    converged = False
    spacing = (v_hi - v_lo) / max(npoints - 1, 1)
    for iters in range(1, max_iter + 1):
        nsub = max(1, int(math.ceil(kh / sublayer_kh)))
        fn = lambda v: dispersion_function(layer, sub, v, kh, nsub)[0]      # noqa: E731
        roots, _ = scan_roots(fn, v_lo, v_hi, npoints, residual_tol)
        if not roots:
            return {"ok": False, "reason": "no root of the boundary determinant was found",
                    "kh": kh, "modes": [], "iterations": iters, "converged": False,
                    "scan_spacing_m_per_s": spacing, "min_root_gap_m_per_s": None}
        modes = classify(layer, sub, kh, nsub, roots, purity)
        # The fixed point must be driven by the branch that was ASKED FOR. Driving it from
        # the lowest root of any class silently solves for a k*h belonging to a different
        # branch, and then reports the requested branch at the wrong frequency-thickness
        # product -- an error that leaves every residual perfect.
        target = fundamental(modes, want)
        v0 = target["velocity_m_per_s"] if target else roots[0][0]
        kh_new = 2.0 * math.pi * fh / v0
        converged = abs(kh_new / kh - 1.0) < tol
        if converged:
            kh = kh_new
            break
        ratio = kh_new / kh
        kh = kh * (ratio if iters < damp_after else math.sqrt(ratio))
    vs = sorted(m["velocity_m_per_s"] for m in modes)
    gap = min((b - a for a, b in zip(vs, vs[1:])), default=float("inf"))
    return {"ok": True, "kh": kh, "modes": modes, "iterations": iters,
            "converged": bool(converged), "scan_spacing_m_per_s": spacing,
            "min_root_gap_m_per_s": gap,
            "sublayers": max(1, int(math.ceil(kh / sublayer_kh)))}


def fundamental(modes, want: str):
    """The lowest-velocity mode of the requested polarisation class, or None."""
    same = [m for m in modes if m["class"] == want]
    return same[0] if same else None


# ======================================================================================
# closed forms -- the references
# ======================================================================================

def isotropic_rayleigh_velocity(cL: float, cT: float) -> float:
    """Root of (2 - x^2)^2 = 4 sqrt(1 - x^2) sqrt(1 - kappa^2 x^2), x = v/cT."""
    kap = cT / cL
    f = lambda x: (2.0 - x * x) ** 2 - 4.0 * math.sqrt(max(1.0 - x * x, 0.0)) * \
        math.sqrt(max(1.0 - kap * kap * x * x, 0.0))                        # noqa: E731
    x = brentq(f, 0.05, 1.0 - 1e-13, xtol=1e-15, rtol=8.9e-16, maxiter=300)
    return x * cT


def love_velocity(mu1: float, c1: float, mu2: float, c2: float, kh: float) -> float:
    """Fundamental Love root of tan(kh b1) mu1 b1 = mu2 g2, b1=sqrt(v^2/c1^2-1)."""
    if not (c1 < c2):
        return float("nan")

    def f(v):
        b1 = math.sqrt(max(v * v / (c1 * c1) - 1.0, 0.0))
        g2 = math.sqrt(max(1.0 - v * v / (c2 * c2), 0.0))
        return math.tan(kh * b1) * mu1 * b1 - mu2 * g2

    v_pole = c1 * math.sqrt(1.0 + (math.pi / (2.0 * kh)) ** 2)
    hi = min(v_pole * (1.0 - 1e-12), c2 * (1.0 - 1e-14))
    lo = c1 * (1.0 + 1e-12)
    if not (f(lo) < 0.0 < f(hi)):
        return float("nan")
    return brentq(f, lo, hi, xtol=1e-12, rtol=8.9e-16, maxiter=300)


def transversely_isotropic_rayleigh_velocity(c11: float, c13: float, c33: float,
                                             c44: float, rho: float,
                                             npoints: int = 2001) -> float:
    """Rayleigh root of a transversely isotropic half-space, symmetry axis along depth x3.

    This is an INDEPENDENT ROUTE to the number the Stroh leg computes for a hexagonal
    crystal, and independent in the way that matters here: it takes c11, c13, c33, c44 and
    rho as plain scalars and never touches `voigt_matrix`, `voigt_to_tensor`,
    `rotate_about_x3`, `Medium`, the Stroh 6x6, the sorted Schur subspace or the
    exponential propagator. A reference that went through any of those would share the
    suspect code path with the quantity it checks, and an error injected into the shared
    part would move both sides and cancel -- which is exactly what happened to the
    hexagonal branch of `voigt_matrix` while the only cross-check was the SAFE leg, which
    is handed the same `Medium` objects.

    For u = (u1, 0, u3) exp(i k (x1 + p x3) - i w t) the two sagittal equations of motion
    are

        (c11 + c44 p^2 - rho v^2) A + (c13 + c44) p B = 0,
        (c13 + c44) p A + (c44 + c33 p^2 - rho v^2) B = 0,

    whose determinant is a quadratic in X = p^2,

        c44 c33 X^2 + [c11 c33 + c44^2 - rho v^2 (c44 + c33) - (c13 + c44)^2] X
        + (c11 - rho v^2)(c44 - rho v^2) = 0.

    A subsonic surface wave needs both roots negative, i.e. p = i q with q > 0 and both
    partial waves decaying; the traction-free conditions sigma_33 = sigma_13 = 0 on their
    superposition then give a 2x2 determinant whose zero is the Rayleigh velocity. With
    p purely imaginary that determinant is purely imaginary, so it is assembled here in
    real arithmetic from q directly -- taking the real part of the complex expression
    leaves round-off oscillating about zero and manufactures hundreds of sign changes.

    Returns nan when no root is bracketed, which is the honest answer for a constant set
    that is not a transversely isotropic solid rather than a reason to widen a window.
    """

    def secular(v: float):
        rv = rho * v * v
        A = c44 * c33
        B = c11 * c33 + c44 * c44 - rv * (c44 + c33) - (c13 + c44) ** 2
        C = (c11 - rv) * (c44 - rv)
        disc = B * B - 4.0 * A * C
        if A == 0.0 or disc <= 0.0:
            return None
        Xs = ((-B + math.sqrt(disc)) / (2.0 * A), (-B - math.sqrt(disc)) / (2.0 * A))
        rows = []
        for X in Xs:
            if X >= 0.0:
                return None                    # a propagating partial wave, not guided
            q = math.sqrt(-X)
            b = rv - c11 + c44 * q * q         # amplitude ratio B/A, up to (c13+c44) q
            rows.append((q * (c13 * (c13 + c44) + c33 * b),
                         c44 * (b - q * q * (c13 + c44))))
        return rows[0][0] * rows[1][1] - rows[1][0] * rows[0][1]

    v_ceiling = math.sqrt(min(c44, c11) / rho)
    vs = [v_ceiling * (i + 1) / (npoints + 1) for i in range(npoints)]
    pts = [(v, secular(v)) for v in vs]
    pts = [(v, y) for v, y in pts if y is not None]
    for (v1, y1), (v2, y2) in zip(pts, pts[1:]):
        if y1 == 0.0:
            return v1
        if y1 * y2 < 0.0:
            return brentq(lambda v: secular(v), v1, v2,
                          xtol=1e-13, rtol=8.9e-16, maxiter=300)
    return float("nan")


# ======================================================================================
# the SAFE cross-check
# ======================================================================================

def safe_velocities(layer: Medium, sub: Medium, kh: float, elements_per_wavelength: float,
                    depth_wavelengths: float, nmodes: int = 24):
    """1-D SAFE: depth-discretised elastodynamics with the exp(i k x1) phase carried
    analytically. Returns (velocities, profiles, n_dof).

    Shares nothing with the Stroh leg: nodal displacements, a Hermitian generalised
    eigenproblem, and a clamped truncation in place of an exact radiation condition.
    """
    from skfem import Basis, BilinearForm, ElementLineP2, MeshLine, asm
    from skfem.helpers import grad

    @BilinearForm
    def f_mass(u, v, w):
        return u * v

    @BilinearForm
    def f_stiff(u, v, w):
        return grad(u)[0] * grad(v)[0]

    @BilinearForm
    def f_mix(u, v, w):
        return u * grad(v)[0]

    h = 1.0                                     # depth in units of the layer thickness
    k = kh / h
    lam = 2.0 * math.pi / k                     # wavelength in the same units
    D = depth_wavelengths * lam
    n1 = max(3, int(math.ceil(elements_per_wavelength * h / lam)))
    n2 = max(8, int(math.ceil(elements_per_wavelength * depth_wavelengths)))
    xs = np.concatenate([np.linspace(0.0, h, n1 + 1),
                         np.linspace(h, h + D, n2 + 1)[1:]])
    mesh = MeshLine(np.array([xs]))
    elem = ElementLineP2()
    xdof = Basis(mesh, elem).doflocs[0]
    mid = mesh.p[0][mesh.t].mean(axis=0)

    A = M = None
    n = None
    for idx, med in ((np.nonzero(mid < h)[0], layer), (np.nonzero(mid >= h)[0], sub)):
        if len(idx) == 0:
            continue
        basis = Basis(mesh, elem, elements=idx)
        Ma = asm(f_mass, basis).toarray()
        S = asm(f_stiff, basis).toarray()
        G = asm(f_mix, basis).toarray()
        if n is None:
            n = Ma.shape[0]
            A = np.zeros((3 * n, 3 * n), dtype=complex)
            M = np.zeros((3 * n, 3 * n))
        for i in range(3):
            for j in range(3):
                A[i * n:(i + 1) * n, j * n:(j + 1) * n] += (
                    k * k * med.Q[i, j] * Ma + med.T[i, j] * S
                    + 1j * k * (med.R[j, i] * G - med.R[i, j] * G.T))
            M[i * n:(i + 1) * n, i * n:(i + 1) * n] += med.rho_over_cref * Ma

    ibot = int(np.argmax(xdof))
    drop = {i * n + ibot for i in range(3)}
    keep = np.array([i for i in range(3 * n) if i not in drop])
    A = A[np.ix_(keep, keep)]
    M = M[np.ix_(keep, keep)]
    A = 0.5 * (A + A.conj().T)
    w, V = sla.eigh(A, M, subset_by_index=(0, min(nmodes, A.shape[0] - 1)))
    omega = np.sqrt(np.maximum(w, 0.0))
    vel = omega / k

    out = []
    for col in range(V.shape[1]):
        full = np.zeros(3 * n, dtype=complex)
        full[keep] = V[:, col]
        comp = np.array([full[i * n:(i + 1) * n] for i in range(3)])
        e = np.abs(comp) ** 2
        tot = e.sum(axis=1)
        s = float(tot.sum())
        if s <= 0:
            continue
        frac = tot / s
        near = xdof <= lam
        out.append({
            "velocity_m_per_s": float(vel[col]),
            "sagittal_fraction": float(frac[0] + frac[2]),
            "shear_horizontal_fraction": float(frac[1]),
            "energy_within_one_wavelength": float(e[:, near].sum() / e.sum()),
        })
    return out, int(3 * n)


def safe_fundamental(layer: Medium, sub: Medium, fh: float, v_guess: float, v_lo: float,
                     v_hi: float, want: str, purity: float, epw: float,
                     depth_wavelengths: float, tol: float = 1e-11, max_iter: int = 40):
    """SAFE phase velocity of the fundamental branch of class `want` at this f*h."""
    kh = 2.0 * math.pi * fh / max(v_guess, 1e-9)
    ndof = 0
    for iters in range(1, max_iter + 1):
        modes, ndof = safe_velocities(layer, sub, kh, epw, depth_wavelengths)
        guided = [m for m in modes
                  if v_lo < m["velocity_m_per_s"] < v_hi
                  and m["energy_within_one_wavelength"] > 0.5]
        if want == "sagittal":
            same = [m for m in guided if m["sagittal_fraction"] >= purity]
        else:
            same = [m for m in guided if m["shear_horizontal_fraction"] >= purity]
        if not same:
            return {"ok": False,
                    "reason": (f"the SAFE leg found no {want} branch inside the guided "
                               f"window at k*h = {kh:.6g}"),
                    "n_dof": ndof, "iterations": iters}
        v = min(m["velocity_m_per_s"] for m in same)
        kh_new = 2.0 * math.pi * fh / v
        converged = abs(kh_new / kh - 1.0) < tol
        kh = kh_new
        if converged:
            return {"ok": True, "velocity_m_per_s": v, "kh": kh, "n_dof": ndof,
                    "iterations": iters, "guided_count": len(guided)}
    return {"ok": False, "reason": "the SAFE wavenumber fixed point did not converge",
            "n_dof": ndof, "iterations": max_iter}


# ======================================================================================
# the verification legs
# ======================================================================================

def leg_isotropic_rayleigh(scan_points: int, residual_tol: float):
    entry = MATERIALS[ISOTROPIC_LEG_MATERIAL]
    cref = float(np.abs(voigt_matrix(entry)).max())
    med = Medium(entry, 0.0, None, cref)
    cT = entry["shear_velocity_m_per_s"]
    exact = isotropic_rayleigh_velocity(entry["longitudinal_velocity_m_per_s"], cT)
    fn = lambda v: dispersion_function(med, med, v, 0.0, 0)[0]              # noqa: E731
    roots, _ = scan_roots(fn, 0.40 * cT, 0.999999 * cT, scan_points, residual_tol)
    if not roots:
        return {"ok": False, "exact": exact, "found": None, "relative_error": None,
                "root_count": 0}
    v = roots[0][0]
    return {"ok": True, "exact": exact, "found": v,
            "relative_error": abs(v - exact) / exact, "root_count": len(roots),
            "residual": roots[0][1], "material": entry["name"]}


def leg_love(kh: float, scan_points: int, residual_tol: float, purity: float,
             sublayer_kh: float):
    lay_e, sub_e = MATERIALS[LOVE_LEG_LAYER], MATERIALS[LOVE_LEG_SUBSTRATE]
    cref = float(max(np.abs(voigt_matrix(lay_e)).max(), np.abs(voigt_matrix(sub_e)).max()))
    lay = Medium(lay_e, 0.0, None, cref)
    sub = Medium(sub_e, 0.0, None, cref)
    c1, c2 = lay_e["shear_velocity_m_per_s"], sub_e["shear_velocity_m_per_s"]
    mu1 = lay_e["density_kg_per_m3"] * c1 ** 2
    mu2 = sub_e["density_kg_per_m3"] * c2 ** 2
    exact = love_velocity(mu1, c1, mu2, c2, kh)
    nsub = max(1, int(math.ceil(kh / sublayer_kh)))
    fn = lambda v: dispersion_function(lay, sub, v, kh, nsub)[0]            # noqa: E731
    roots, _ = scan_roots(fn, 0.5 * c1, 0.999999 * c2, scan_points, residual_tol)
    modes = classify(lay, sub, kh, nsub, roots, purity)
    sh = fundamental(modes, "shear_horizontal")
    if sh is None or not math.isfinite(exact):
        return {"ok": False, "exact": exact, "found": None, "relative_error": None,
                "root_count": len(roots)}
    v = sh["velocity_m_per_s"]
    return {"ok": True, "exact": exact, "found": v,
            "relative_error": abs(v - exact) / exact, "root_count": len(roots),
            "shear_horizontal_fraction": sh["shear_horizontal_fraction"],
            "kh": kh, "pair": f"{lay_e['name']} on {sub_e['name']}"}


def leg_cubic_benchmark(scan_points: int, residual_tol: float):
    entry = MATERIALS[CUBIC_LEG_MATERIAL]
    cref = float(np.abs(voigt_matrix(entry)).max())
    med = Medium(entry, 0.0, None, cref)
    published = float(entry["published_surface_wave_m_per_s"])
    v_bulk = bulk_velocities_along_x1(med.C, med.rho)
    fn = lambda v: dispersion_function(med, med, v, 0.0, 0)[0]              # noqa: E731
    roots, _ = scan_roots(fn, 0.35 * float(v_bulk.min()), 0.999999 * float(v_bulk.min()),
                          scan_points, residual_tol)
    if not roots or published <= 0:
        return {"ok": False, "published": published or None, "found": None,
                "relative_deviation": None}
    v = roots[0][0]
    return {"ok": True, "published": published, "found": v,
            "relative_deviation": abs(v - published) / published,
            "cut": entry["published_cut"], "material": entry["name"],
            "bulk_velocities_along_x1_m_per_s": [float(x) for x in v_bulk]}


def leg_hexagonal_rayleigh(scan_points: int, residual_tol: float):
    """The hexagonal branch of `voigt_matrix` against its own exact secular equation.

    Pinned to the shelf's hexagonal row, so the caller cannot choose a friendlier material
    and cannot skip it. `applicable` is False only if that row is gone from the shelf
    altogether, in which case no request can reach the hexagonal branch either and there is
    nothing for this leg to check -- it is not a way for a failing leg to fall silent.
    """
    entry = MATERIALS.get(HEX_LEG_MATERIAL)
    if entry is None or entry.get("symmetry") != "hexagonal_c_along_x3":
        return {"ok": False, "applicable": False,
                "reason": (f"material code {HEX_LEG_MATERIAL} is not a hexagonal row on "
                           f"this shelf, so no request can reach the hexagonal branch of "
                           f"voigt_matrix and there is nothing to confront"),
                "exact": None, "found": None, "relative_error": None}
    exact = transversely_isotropic_rayleigh_velocity(
        entry["c11_GPa"] * 1e9, entry["c13_GPa"] * 1e9, entry["c33_GPa"] * 1e9,
        entry["c44_GPa"] * 1e9, float(entry["density_kg_per_m3"]))
    cref = float(np.abs(voigt_matrix(entry)).max())
    med = Medium(entry, 0.0, None, cref)
    v_bulk = bulk_velocities_along_x1(med.C, med.rho)
    fn = lambda v: dispersion_function(med, med, v, 0.0, 0)[0]              # noqa: E731
    roots, _ = scan_roots(fn, 0.35 * float(v_bulk.min()), 0.999999 * float(v_bulk.min()),
                          scan_points, residual_tol)
    if not roots or not math.isfinite(exact):
        return {"ok": False, "applicable": True,
                "exact": (exact if math.isfinite(exact) else None), "found": None,
                "relative_error": None, "root_count": len(roots),
                "material": entry["name"]}
    v = roots[0][0]
    return {"ok": True, "applicable": True, "exact": exact, "found": v,
            "relative_error": abs(v - exact) / exact, "root_count": len(roots),
            "residual": roots[0][1], "material": entry["name"],
            "bulk_velocities_along_x1_m_per_s": [float(x) for x in v_bulk]}


# ======================================================================================
# the worker body
# ======================================================================================

def body():
    p = read_params()

    sub_code = int(round(float(p.get("substrate_code", 2))))
    lay_code = int(round(float(p.get("layer_code", 0))))
    fh = float(p.get("frequency_thickness_product_m_per_s", 500.0))
    azimuth = float(p.get("propagation_azimuth_deg", 0.0))
    branch_code = int(round(float(p.get("branch_code", 0))))
    tracking_steps = int(round(float(p.get("tracking_steps", 6))))
    max_step_frac = float(p.get("max_tracking_step_fraction", 0.25))
    scan_points = int(round(float(p.get("velocity_scan_points", 1200))))
    residual_tol = float(p.get("root_residual_tolerance", 1.0e-6))
    max_kh = float(p.get("max_kh", 60.0))
    sublayer_kh = float(p.get("sublayer_wavenumber_thickness", 1.0))
    safe_epw = float(p.get("safe_elements_per_wavelength", 16.0))
    safe_depth = float(p.get("safe_substrate_depth_wavelengths", 6.0))
    safe_levels = int(round(float(p.get("safe_mesh_levels", 3))))
    method_tol = float(p.get("method_agreement_tolerance", 5.0e-4))
    iso_tol = float(p.get("isotropic_limit_tolerance", 1.0e-6))
    love_tol = float(p.get("love_limit_tolerance", 1.0e-6))
    published_tol = float(p.get("published_velocity_tolerance", 1.0e-2))
    loc_depth = float(p.get("localisation_depth_wavelengths", 6.0))
    purity = float(p.get("polarisation_purity", 0.9))
    min_sep_cells = float(p.get("min_root_separation_scan_cells", 3.0))
    c12_over = float(p.get("substrate_c12_override_GPa", 0.0))
    mirror_tol = float(p.get("mirror_symmetry_tolerance", 1.0e-9))
    love_ref_kh = float(p.get("love_reference_kh", 3.0))
    hex_tol = float(p.get("hexagonal_limit_tolerance", 1.0e-6))
    own_tol = float(p.get("own_case_closed_form_tolerance", 1.0e-6))
    dense_tol = float(p.get("scan_density_shift_tolerance", 1.0e-7))
    zero_h_tol = float(p.get("zero_thickness_limit_tolerance", 1.0e-3))

    sub_entry = MATERIALS.get(sub_code)
    lay_entry = MATERIALS.get(lay_code)
    if sub_entry is None or lay_entry is None:
        emit({"ok": False,
              "note": f"material code out of the shelf: substrate {sub_code}, layer {lay_code}",
              "engine_version": ENGINE_VERSION, "observable": None, "gates": [],
              "diagnostics": {"shelf_codes": sorted(MATERIALS)}})
        return

    override = c12_over if c12_over != 0.0 else None
    cref = float(max(np.abs(voigt_matrix(lay_entry)).max(),
                     np.abs(voigt_matrix(sub_entry, override)).max()))
    layer = Medium(lay_entry, azimuth, None, cref)
    substrate = Medium(sub_entry, azimuth, override, cref)

    want = "sagittal" if branch_code == 0 else "shear_horizontal"
    branch_label = ("fundamental sagittal (Rayleigh/Sezawa)" if branch_code == 0
                    else "fundamental shear-horizontal (Love)")

    # ---- the four verification legs, always -------------------------------------------
    iso_leg = leg_isotropic_rayleigh(scan_points, residual_tol)
    love_leg = leg_love(love_ref_kh, scan_points, residual_tol, purity, sublayer_kh)
    cubic_leg = leg_cubic_benchmark(scan_points, residual_tol)
    hex_leg = leg_hexagonal_rayleigh(scan_points, residual_tol)

    verification = [
        gate("isotropic_limit_matches_the_rayleigh_secular_equation", "numerical",
             bool(iso_leg["ok"] and iso_leg["relative_error"] is not None
                  and iso_leg["relative_error"] <= iso_tol),
             (f"the bare-half-space Stroh solver on {iso_leg.get('material', 'fused silica')} "
              f"returns {iso_leg['found']!r} m/s against the exact secular root "
              f"{iso_leg['exact']:.10f} m/s, a relative error of "
              f"{iso_leg['relative_error']:.3g} against the declared {iso_tol:.3g}; the "
              f"scan found {iso_leg['root_count']} root(s) in the subsonic window, and on "
              f"this material the invariant-subspace formulation must find exactly one "
              f"because the double shear root makes every eigenvector-based dispersion "
              f"function report about 130")
             if iso_leg["ok"] else
             "the bare-half-space Stroh solver found no Rayleigh root on fused silica"),
        gate("love_wave_limit_matches_the_closed_form", "numerical",
             bool(love_leg["ok"] and love_leg["relative_error"] is not None
                  and love_leg["relative_error"] <= love_tol),
             (f"the 6x6 layered Stroh solver on {love_leg.get('pair', '')} at "
              f"k*h = {love_ref_kh:g} returns a shear-horizontal fundamental at "
              f"{love_leg['found']!r} m/s (SH energy fraction "
              f"{love_leg.get('shear_horizontal_fraction', float('nan')):.6f}) against the "
              f"closed-form Love root {love_leg['exact']:.7f} m/s, a relative error of "
              f"{love_leg['relative_error']:.3g} against the declared {love_tol:.3g}")
             if love_leg["ok"] else
             (f"no shear-horizontal fundamental was recovered for the Love reference pair "
              f"at k*h = {love_ref_kh:g}; {love_leg['root_count']} root(s) were found")),
        gate("silicon_001_100_matches_the_published_surface_wave_velocity", "numerical",
             bool(cubic_leg["ok"] and cubic_leg["relative_deviation"] is not None
                  and cubic_leg["relative_deviation"] <= published_tol),
             (f"{cubic_leg.get('material', 'silicon')}, {cubic_leg.get('cut', '')}: this "
              f"engine returns {cubic_leg['found']!r} m/s against the published "
              f"{cubic_leg['published']:.1f} m/s, a relative deviation of "
              f"{cubic_leg['relative_deviation']:.3g} against the declared "
              f"{published_tol:.3g}. This is an EXTERNAL BENCHMARK: the reference carries "
              f"its own c_ij table and temperature, and at this level the deviation is "
              f"dominated by which elastic-constant set is used and not by the solver. "
              f"Bulk velocities along [100] from the shelf constants: "
              f"{cubic_leg['bulk_velocities_along_x1_m_per_s']}")
             if cubic_leg["ok"] else
             "no Rayleigh root was recovered for the cubic benchmark case"),
        gate("hexagonal_half_space_matches_the_transversely_isotropic_secular_equation",
             "numerical",
             bool(hex_leg["ok"] and hex_leg["relative_error"] is not None
                  and hex_leg["relative_error"] <= hex_tol),
             (f"the bare-half-space Stroh solver on {hex_leg.get('material', 'zinc oxide')} "
              f"(c-axis along the surface normal, basal-plane propagation) returns "
              f"{hex_leg['found']!r} m/s against the exact transversely-isotropic secular "
              f"root {hex_leg['exact']:.10f} m/s, a relative error of "
              f"{hex_leg['relative_error']:.3g} against the declared {hex_tol:.3g}. The "
              f"reference takes c11, c13, c33, c44 and rho off the shelf as scalars and "
              f"goes through none of voigt_matrix, voigt_to_tensor, rotate_about_x3, "
              f"Medium.N, the Schur subspace or the propagator, so an error in the "
              f"hexagonal branch of the Voigt map moves this engine's side of the "
              f"comparison and not the reference's. That is why the leg exists: the SAFE "
              f"cross-check is handed the same Medium objects and is structurally blind to "
              f"a material-tensor error, and before this leg a 3 % error injected into the "
              f"hexagonal c13 returned `supported` with zero failed gates and the velocity "
              f"wrong by 3.96e-04 relative -- twenty-six times that run's own published "
              f"relative half-width. Measured discriminating power now: that c13 error "
              f"fails here at 2.1e-03, and swapping ZnO's c11 and c33 fails at 9.4e-05.")
             if hex_leg["ok"] else
             (hex_leg.get("reason")
              or (f"no Rayleigh root was recovered for the hexagonal leg on "
                  f"{hex_leg.get('material', 'zinc oxide')}: "
                  f"{hex_leg.get('root_count')} root(s) found against a closed form of "
                  f"{hex_leg.get('exact')!r} m/s")),
             applicable=bool(hex_leg.get("applicable", True))),
    ]

    # ---- envelope: is this a material, and is the classification meaningful? ----------
    lay_pd = float(layer.voigt_eigenvalues.min())
    sub_pd = float(substrate.voigt_eigenvalues.min())
    pd_ok = lay_pd > 0.0 and sub_pd > 0.0
    mirror_defect = max(layer.mirror_defect, substrate.mirror_defect)

    envelope = [
        gate("both_stiffness_tensors_are_positive_definite", "envelope", pd_ok,
             (f"smallest Voigt eigenvalue: layer {lay_pd:.6g} Pa ({layer.name}), substrate "
              f"{sub_pd:.6g} Pa ({substrate.name})"
              + (f"; substrate c12 was overridden to {c12_over:g} GPa" if override is not None
                 else "")
              + (". A tensor with a non-positive eigenvalue is not an elastic material and "
                 "its Stroh roots are meaningless rather than inaccurate, so no velocity "
                 "is reported." if not pd_ok else ""))),
        gate("the_sagittal_plane_is_a_mirror_plane_of_both_media", "envelope",
             mirror_defect <= mirror_tol,
             (f"largest stiffness component coupling u2 to the sagittal motion, relative to "
              f"max|C|: {mirror_defect:.3g} against the declared {mirror_tol:.3g}, at "
              f"azimuth {azimuth:g} deg (layer {layer.mirror_defect:.3g}, substrate "
              f"{substrate.mirror_defect:.3g}). This engine classifies branches by "
              f"polarisation, which is only exact when the shear-horizontal motion "
              f"decouples; off a mirror plane the branches mix and 'the Love branch' stops "
              f"being a well-defined object. For a cubic crystal on (001) this holds along "
              f"[100] and [110] and fails in between.")),
    ]

    v_bulk_layer = bulk_velocities_along_x1(layer.C, layer.rho)
    v_bulk_sub = bulk_velocities_along_x1(substrate.C, substrate.rho)
    v_floor = 0.30 * float(min(v_bulk_layer.min(), v_bulk_sub.min()))
    v_ceiling_probe = 1.05 * float(v_bulk_sub.max())
    v_limit = limiting_velocity(substrate, v_floor, v_ceiling_probe, 1.0e-8)

    diagnostics_base = {
        "layer": layer.name,
        "substrate": substrate.name,
        "propagation_azimuth_deg": azimuth,
        "requested_branch": branch_label,
        "layer_bulk_velocities_along_x1_m_per_s": [float(x) for x in v_bulk_layer],
        "substrate_bulk_velocities_along_x1_m_per_s": [float(x) for x in v_bulk_sub],
        "substrate_limiting_velocity_m_per_s": v_limit,
        "velocity_scan_window_m_per_s": [v_floor, v_limit],
        "isotropic_reference_leg": iso_leg,
        "love_reference_leg": love_leg,
        "cubic_benchmark_leg": cubic_leg,
        "hexagonal_reference_leg": hex_leg,
        "solver_invoked": True,
    }

    if not pd_ok or mirror_defect > mirror_tol or not math.isfinite(v_limit):
        if not math.isfinite(v_limit):
            envelope.append(gate("the_substrate_admits_a_subsonic_guided_window",
                                 "envelope", False,
                                 "no phase velocity in the probed window leaves all three "
                                 "substrate partial waves decaying, so there is no "
                                 "subsonic window to search"))
        emit({"ok": True, "engine_version": ENGINE_VERSION,
              "observable": {"name": "rayleigh_phase_velocity_m_per_s", "value": None,
                             "unit": "m/s",
                             "uncertainty": not_established(
                                 "the request was refused by an envelope gate before any "
                                 "dispersion root was sought")},
              "gates": envelope + verification,
              "diagnostics": {**diagnostics_base, "secondary_observables": []}})
        return

    v_hi = v_limit * (1.0 - 1.0e-9)

    # ---- the tracking ladder: fh from a small seed up to the request ------------------
    v_seed_modes = solve_at_fh(layer, substrate, fh * 1.0e-4, 0.95 * v_limit, v_floor,
                               v_hi, scan_points, residual_tol, purity, sublayer_kh,
                               want="sagittal")
    bare_fn = lambda v: dispersion_function(substrate, substrate, v, 0.0, 0)[0]  # noqa: E731
    bare_roots, _ = scan_roots(bare_fn, v_floor, v_hi, scan_points, residual_tol)
    bare_rayleigh = bare_roots[0][0] if bare_roots else None

    ladder_fh = [fh * (i + 1) / tracking_steps for i in range(tracking_steps)]
    track = []
    v_guess = bare_rayleigh if (branch_code == 0 and bare_rayleigh) else 0.95 * v_limit
    last = None
    for s in ladder_fh:
        res = solve_at_fh(layer, substrate, s, v_guess, v_floor, v_hi, scan_points,
                          residual_tol, purity, sublayer_kh, want=want)
        fund = fundamental(res["modes"], want) if res["ok"] else None
        if fund is None:
            track.append({"frequency_thickness_m_per_s": s, "velocity_m_per_s": None,
                          "kh": res.get("kh"), "class_counts": _counts(res.get("modes", []))})
            last = None
            continue
        v_guess = fund["velocity_m_per_s"]
        last = (s, res, fund)
        track.append({"frequency_thickness_m_per_s": s,
                      "velocity_m_per_s": fund["velocity_m_per_s"],
                      "kh": res["kh"], "residual": fund["residual"],
                      "sagittal_fraction": fund["sagittal_fraction"],
                      "shear_horizontal_fraction": fund["shear_horizontal_fraction"],
                      "penetration_depth_wavelengths": fund["penetration_depth_wavelengths"],
                      "class_counts": _counts(res["modes"])})

    have = [t for t in track if t["velocity_m_per_s"] is not None]
    exists = last is not None and track[-1]["velocity_m_per_s"] is not None
    envelope.append(gate("a_guided_branch_of_the_requested_polarisation_exists", "envelope",
                         exists,
                         (f"{len(have)} of {len(track)} tracking rungs carry a "
                          f"{want} fundamental; the requested rung f*h = {fh:g} m/s "
                          + ("does" if exists else "does NOT")
                          + f" carry one. Class counts at the requested rung: "
                          f"{track[-1]['class_counts'] if track else '{}'}. The searched "
                          f"window is (v_lo, v_limiting) = "
                          f"({v_floor:.3f}, {v_limit:.3f}) m/s, and there are two ways for it "
                          f"to be empty, both of them physics and neither of them a solver "
                          f"failure: the branch never existed in this geometry, or it exists "
                          f"ABOVE the limiting velocity and is therefore leaky. The second "
                          f"is the ordinary case on silicon (001) along [110], where the "
                          f"limiting velocity is 4674.920 m/s and the well-known surface "
                          f"wave near 5085 m/s is a pseudo-SAW with a complex velocity; this "
                          f"engine's exclusions put leaky branches outside it, so the honest "
                          f"answer is a refusal and not whichever local minimum of the "
                          f"determinant happened to be lowest.")))

    if not exists:
        emit({"ok": True, "engine_version": ENGINE_VERSION,
              "observable": {"name": "rayleigh_phase_velocity_m_per_s", "value": None,
                             "unit": "m/s",
                             "uncertainty": not_established(
                                 f"no guided {want} branch exists at f*h = {fh:g} m/s for "
                                 f"{layer.name} on {substrate.name}")},
              "gates": envelope + verification,
              "diagnostics": {**diagnostics_base, "tracking_ladder": track,
                              "bare_substrate_rayleigh_velocity_m_per_s": bare_rayleigh,
                              "secondary_observables": []}})
        return

    fh_final, res_final, fund_final = last
    v_stroh = fund_final["velocity_m_per_s"]
    kh_final = res_final["kh"]

    envelope.append(gate("the_wavenumber_thickness_product_is_inside_the_declared_range",
                         "envelope", kh_final <= max_kh,
                         (f"k*h = {kh_final:.6g} at f*h = {fh:g} m/s against the declared "
                          f"ceiling {max_kh:g}. Above it the layer propagator's dynamic "
                          f"range, exp(k h |Im p|), grows past what a double can carry "
                          f"beside a determinant zero: at k*h = 60 that factor is already "
                          f"about 1e26.")))

    # ---- tracker step -----------------------------------------------------------------
    steps = []
    for a, b in zip(have, have[1:]):
        steps.append(abs(b["velocity_m_per_s"] - a["velocity_m_per_s"])
                     / abs(a["velocity_m_per_s"]))
    max_step = max(steps) if steps else 0.0

    # ---- scan-resolution check --------------------------------------------------------
    res_dense = solve_at_fh(layer, substrate, fh, v_stroh, v_floor, v_hi,
                            2 * scan_points, residual_tol, purity, sublayer_kh, want=want)
    fund_dense = fundamental(res_dense["modes"], want) if res_dense["ok"] else None
    dense_same_count = (len(res_dense.get("modes", [])) == len(res_final["modes"]))
    dense_shift = (abs(fund_dense["velocity_m_per_s"] - v_stroh) / v_stroh
                   if fund_dense else float("inf"))

    # ---- SAFE cross-check, plus its own depth-mesh ladder -----------------------------
    safe_ladder, safe_labels = [], []
    safe_res = None
    for level in range(safe_levels):
        epw = safe_epw * (1.0 + 0.5 * level)
        r = safe_fundamental(layer, substrate, fh, v_stroh, v_floor, v_hi, want, purity,
                             epw, safe_depth)
        if r["ok"]:
            safe_ladder.append(r["velocity_m_per_s"])
            safe_labels.append(f"{epw:.0f} elements per wavelength, {r['n_dof']} dof")
            safe_res = r
        else:
            safe_labels.append(f"{epw:.0f} elements per wavelength: {r['reason']}")

    safe_ok = safe_res is not None
    v_safe = safe_res["velocity_m_per_s"] if safe_ok else None
    spread = abs(v_stroh - v_safe) if safe_ok else None
    rel_spread = (spread / abs(v_stroh)) if safe_ok else None

    safe_mesh_unc = None
    if len(safe_ladder) >= 2:
        safe_mesh_unc = refinement_uncertainty(
            safe_ladder, safe_labels[:len(safe_ladder)],
            "the SAFE phase velocity", value=v_safe)

    # ---- THE PUBLISHED INTERVAL: the two-solver spread -------------------------------
    if safe_ok:
        low, high = sorted((v_stroh, v_safe))
        uncertainty = {
            "kind": "model_discrepancy_interval",
            "low": low, "high": high,
            "half_width": 0.5 * (high - low),
            "relative_half_width": (0.5 * (high - low) / abs(v_stroh)) if v_stroh else None,
            "value_hint": v_stroh,
            "methods": [
                {"method": "Stroh 6x6 partial waves, exact radiation condition",
                 "velocity_m_per_s": v_stroh,
                 "boundary_determinant_residual": fund_final["residual"],
                 "propagator_sublayers": res_final.get("sublayers"),
                 "wavenumber_fixed_point_iterations": res_final.get("iterations")},
                {"method": "1-D SAFE on scikit-fem, clamped truncation",
                 "velocity_m_per_s": v_safe,
                 "degrees_of_freedom": safe_res["n_dof"],
                 "substrate_depth_wavelengths": safe_depth,
                 "wavenumber_fixed_point_iterations": safe_res.get("iterations")},
            ],
            "basis": (
                f"the spread between two independent solvers of the same boundary-value "
                f"problem, sharing no code: a Stroh partial-wave solution with an exact "
                f"radiation condition, and a 1-D semi-analytical finite-element "
                f"eigensolver with the half-space truncated at {safe_depth:g} wavelengths "
                f"and clamped. It is NOT a discretization interval for either of them: the "
                f"Stroh root's own boundary-determinant residual on this run is "
                f"{fund_final['residual']:.3g}, and the SAFE depth-mesh ladder over "
                f"{len(safe_ladder)} refinement levels spans "
                f"{(max(safe_ladder) - min(safe_ladder)) if len(safe_ladder) >= 2 else 0.0:.6g} "
                f"m/s, published beside this as a diagnostic AND folded into the "
                f"published width, because on the reference case that ladder is an order "
                f"wider than the two-method gap and the narrower of the two is not the "
                f"honest total. The two-method spread itself is {spread:.6g} m/s, "
                f"{rel_spread:.3g} relative, and it belongs to the SAFE side's truncation "
                f"rather than to the discretisation of either"),
        }
    else:
        uncertainty = not_established(
            f"the SAFE cross-check did not produce a matching {want} branch "
            f"({safe_labels[-1] if safe_labels else 'no level ran'}), and the published "
            f"interval for this engine IS the spread between the two solvers. The Stroh "
            f"root residual on this run is {fund_final['residual']:.3g} and the propagator "
            f"was subdivided into {res_final.get('sublayers')} sublayers, but those measure "
            f"one solver's own numerics and not how far the answer is from the truth. "
            f"Nothing measured on this run bounds this value")

    # ---- a closed form for the caller's OWN case, when one exists ---------------------
    own_reference = None
    own_reference_tol = None
    own_reference_note = ""
    both_iso = (lay_entry["symmetry"] == "isotropic" and sub_entry["symmetry"] == "isotropic")
    if both_iso and branch_code == 1 and override is None:
        c1 = lay_entry["shear_velocity_m_per_s"]
        c2 = sub_entry["shear_velocity_m_per_s"]
        mu1 = lay_entry["density_kg_per_m3"] * c1 ** 2
        mu2 = sub_entry["density_kg_per_m3"] * c2 ** 2
        cand = love_velocity(mu1, c1, mu2, c2, kh_final)
        if math.isfinite(cand):
            own_reference = cand
            own_reference_tol = own_tol
            own_reference_note = ("the Love closed form applies exactly to this request: "
                                  "both media are isotropic and the requested branch is "
                                  "shear-horizontal")
    elif both_iso and branch_code == 0 and lay_code == sub_code and override is None:
        own_reference = isotropic_rayleigh_velocity(
            sub_entry["longitudinal_velocity_m_per_s"], sub_entry["shear_velocity_m_per_s"])
        own_reference_tol = own_tol
        own_reference_note = ("layer and substrate are the same isotropic material, so the "
                             "isotropic Rayleigh secular equation is the exact answer to "
                             "this request")
    else:
        own_reference_note = (
            "no closed form exists for THIS request -- a layered, anisotropic, or "
            "sagittally-polarised case -- so no gate on this run confronts "
            "rayleigh_phase_velocity_m_per_s itself with an independent reference. The four "
            "verification legs do run, and they run on pinned materials of their own, not on "
            "this request's. See the `own_case_closed_form_gate` diagnostic, which says in "
            "plain words what is therefore unchecked and what it is worth")

    # The two-method spread is the interval's BASIS, but on the reference case it is
    # narrower than the SAFE leg's own depth-mesh ladder. Half-width against half-width,
    # which is the only comparison that is apples to apples: the two-method HALF-WIDTH is
    # 2.18e-07 relative (the full spread, which is what `uncertainty.basis` and the
    # `two_solver_relative_spread` secondary report, is 4.37e-07) while the SAFE ladder's
    # relative half-width is 2.80e-06 -- an order WIDER. An earlier version of this comment
    # quoted the half-width beside the docstring's spread without saying which was which,
    # and a reviewer reasonably read the two numbers as one of them being stale.
    # Publishing the narrower of the two as the total
    # uncertainty would be flattering by exactly that order: the finest SAFE mesh happens
    # to agree with Stroh closely, and the ladder is the honest statement that the SAFE
    # side has not finished converging at 16 elements per wavelength. So the published
    # interval is widened onto every SAFE rung, and onto the closed form when one exists.
    # `ladder_low`/`ladder_high` keep the pre-widening two-method spread, which is what
    # `reference_gate` reads.
    uncertainty = widen_to(uncertainty, own_reference,
                           *(min(safe_ladder), max(safe_ladder)) if safe_ladder else ())

    # ---- group velocity, from the tracker's last interval ----------------------------
    group_velocity = None
    if len(have) >= 2:
        a, b = have[-2], have[-1]
        dv = (b["velocity_m_per_s"] - a["velocity_m_per_s"]) / (
            b["frequency_thickness_m_per_s"] - a["frequency_thickness_m_per_s"])
        denom = v_stroh - fh * dv
        if abs(denom) > 1e-12:
            group_velocity = v_stroh * v_stroh / denom

    own_gap = (abs(v_stroh - own_reference) / abs(own_reference)
               if (own_reference is not None and math.isfinite(own_reference)
                   and own_reference != 0.0) else None)

    higher = [m for m in res_final["modes"]
              if m["class"] == want and m["velocity_m_per_s"] > v_stroh * (1 + 1e-9)]
    other_class = fundamental(res_final["modes"],
                              "shear_horizontal" if want == "sagittal" else "sagittal")

    # The own-case closed-form gate is EMITTED ONLY WHEN A CLOSED FORM EXISTS. Round 1
    # emitted it on every run with `applicable=(own_gap is not None)`, which was honest about
    # what it had measured and still wrong: `not_applicable` is the ordinary outcome on this
    # engine -- every layered or anisotropic request, including the default one -- and a
    # not_applicable numerical gate sets `escalation_required` unless it is whitelisted in
    # src/contract.INAPPLICABLE_BY_DESIGN. So every clean run came back `supported` with the
    # flag raised, which is flag fatigue and not triage: nine dismissals train the tenth.
    # Whitelisting the name would have meant editing a SHARED file, which this engine may
    # not do, so the gate is simply not emitted where it cannot be evaluated. That LOSES the
    # on-the-record statement that the confrontation did not happen, so the statement moved
    # to the `own_case_closed_form_gate` diagnostic below, to `closed_form_note`, and to a
    # named exclusion in the registry fragment. It is a documented hole, not a closed one.
    own_case_gates = [
        gate("the_closed_form_for_this_request_is_reproduced", "numerical",
             bool(own_reference_tol is not None and own_gap <= own_reference_tol),
             (f"a closed form exists for THIS request, not only for the pinned legs: "
              f"{own_reference_note}. It gives {own_reference:.9f} m/s at the "
              f"self-consistent k*h = {kh_final:.9g}, against the published "
              f"{v_stroh:.9f} m/s -- a relative gap of {own_gap:.3g} against the declared "
              f"{own_reference_tol:.3g}. The closed form is evaluated at the k*h the "
              f"solver settled on, which is not circular: k*h = 2*pi*f*h/v is an exact "
              f"kinematic identity, so the pair (v, k*h) still has to satisfy a dispersion "
              f"relation this gate computes independently. The bar is this gate's OWN "
              f"declared parameter, `own_case_closed_form_tolerance` = "
              f"{own_reference_tol:.3g}, and NOT the pinned Love leg's "
              f"`love_limit_tolerance`, which is what round 1 borrowed and which resolves "
              f"on THIS run to {love_tol:.3g}. Both bars are printed from the resolved "
              f"request rather than written into this string, because an earlier revision "
              f"of it asserted a fixed 1e-04 for the pinned leg and round 3 moved that "
              f"default to 1e-06, so the two gate details on one record disagreed about "
              f"the bar. They are separate parameters on purpose: a fixed benchmark and "
              f"the caller's own case do not need the same bar. What this gate measures on "
              f"a HEALTHY run, re-measured in round 4 through src/lane.py run_one: "
              f"1.87e-09 on the Au/SiO2 Love branch, 1.67e-09 on homogeneous fused silica "
              f"and 5.95e-09 on homogeneous gold. What it CATCHES, measured on fresh "
              f"copies of this worker rather than argued: a 0.03 % error in the propagator "
              f"thickness fails this gate at 3.38e-05 and the run returns `inconclusive` "
              f"naming it beside `love_wave_limit_matches_the_closed_form` at 3.26e-05, "
              f"and a 1 % error fails it at 1.11e-03 while publishing 1296.3265 m/s where "
              f"1297.9533 is right.")),
    ] if own_gap is not None else []

    gates = envelope + [
        gate("the_published_root_is_a_true_zero_of_the_boundary_condition_determinant",
             "numerical", fund_final["residual"] <= residual_tol,
             (f"smallest singular value of the traction block at the published root: "
              f"{fund_final['residual']:.3g} against the declared {residual_tol:.3g}. The "
              f"6x3 basis is orthonormal, so this number is already relative")),
        gate("the_velocity_scan_resolves_every_guided_branch", "numerical",
             bool(fund_dense is not None and dense_same_count
                  and dense_shift <= dense_tol),
             (f"re-scanning at {2 * scan_points} points in place of {scan_points} finds "
              f"{len(res_dense.get('modes', []))} root(s) against {len(res_final['modes'])} "
              f"and moves the fundamental by {dense_shift:.3g} relative, against the "
              f"declared `scan_density_shift_tolerance` = {dense_tol:.3g}. This check exists "
              f"because on gold over fused silica at k*h = 0.5 a 500-point scan of a 3 km/s "
              f"window missed the Love root outright: it sits 4 m/s from the sagittal one, "
              f"and a scan that cannot separate them reports the wrong branch with a "
              f"perfect residual")),
        gate("the_wavenumber_fixed_point_converged", "numerical",
             bool(res_final.get("converged")),
             (f"k*h = 2*pi*f*h/v is solved self-consistently on the requested branch; the "
              f"iteration "
              + ("converged in " if res_final.get("converged") else "did NOT converge in ")
              + f"{res_final.get('iterations')} step(s) at f*h = {fh:g} m/s. A "
              f"non-converged iterate carries a velocity and a k*h that do not belong to "
              f"each other, and every residual and polarisation check still passes on it, "
              f"which is why this is a gate and not a log line. THERE ARE TWO CAUSES AND "
              f"THIS GATE DOES NOT KNOW WHICH ONE YOU ARE IN, so it prints the numbers that "
              f"separate them instead of asserting one: (a) two branches closer together "
              f"than the scan can resolve, in which case the closest guided pair is of order "
              f"the scan spacing and the root-separation gate fails beside this one -- on "
              f"this run the closest pair is "
              f"{res_final.get('min_root_gap_m_per_s')!r} m/s against a scan spacing of "
              f"{res_final.get('scan_spacing_m_per_s')!r} m/s, i.e. "
              f"{(res_final['min_root_gap_m_per_s'] / res_final['scan_spacing_m_per_s']) if (res_final.get('min_root_gap_m_per_s') and res_final.get('scan_spacing_m_per_s')) else float('nan'):.3g} "
              f"cells -- or (b) a branch steep enough in f*h that the undamped-then-damped "
              f"fixed point oscillates although every root is cleanly resolved, in which "
              f"case a denser scan changes nothing and the knob is `tracking_steps`. An "
              f"earlier version of this string named cause (a) alone as `the measured "
              f"cause`; studies/saw_layer_thickness_selection/FINDINGS/F1 measured a real "
              f"request where it is (b) -- PMMA on silicon (001)[100] at f*h = 363, roots "
              f"169 cells apart, the root-separation gate PASSING, and 6000 scan points "
              f"reproducing the same suppressed 4002.1577 m/s to 1.2e-08 -- so that sentence "
              f"was wrong on the record and is withdrawn")),
        gate("neighbouring_guided_roots_are_separated_by_more_than_the_scan_spacing",
             "numerical",
             bool(res_final.get("min_root_gap_m_per_s") is not None
                  and res_final["min_root_gap_m_per_s"]
                  >= min_sep_cells * res_final["scan_spacing_m_per_s"]),
             (f"closest pair of guided roots at the request: "
              f"{res_final.get('min_root_gap_m_per_s'):.6g} m/s apart, against a scan "
              f"spacing of {res_final.get('scan_spacing_m_per_s'):.6g} m/s and the declared "
              f"minimum of {min_sep_cells:g} cells "
              f"({min_sep_cells * res_final['scan_spacing_m_per_s']:.6g} m/s). Two roots "
              f"inside one cell present as a single local minimum, and the one that "
              f"survives is whichever is deeper -- on gold over fused silica at low k*h "
              f"that is the Love root standing in for the sagittal fundamental")),
        gate("the_branch_tracker_never_hopped", "numerical", max_step <= max_step_frac,
             (f"largest fractional change of the {want} fundamental between neighbouring "
              f"f*h rungs: {max_step:.4g} over {len(steps)} step(s), against the declared "
              f"bound {max_step_frac:g}. Rungs carrying a fundamental: {len(have)} of "
              f"{len(track)}. A branch hop and a steep piece of a branch are "
              f"indistinguishable to the tracker, so the bound is the caller's and "
              f"exceeding it FAILS rather than being smoothed")),
        gate("the_published_branch_has_the_requested_polarisation", "numerical",
             ((fund_final["sagittal_fraction"] if want == "sagittal"
               else fund_final["shear_horizontal_fraction"]) >= purity),
             (f"energy fractions (u1, u2, u3) = "
              f"{[round(x, 6) for x in fund_final['polarisation_fractions']]}, so the "
              f"{want} fraction is "
              f"{(fund_final['sagittal_fraction'] if want == 'sagittal' else fund_final['shear_horizontal_fraction']):.6f} "
              f"against the required {purity:g}. Classified from the reconstructed mode "
              f"shape, never from an eigenvalue index")),
        gate("the_published_mode_decays_into_the_substrate", "physical",
             (math.isfinite(fund_final["penetration_depth_wavelengths"])
              and fund_final["penetration_depth_wavelengths"] <= loc_depth),
             (f"slowest substrate partial-wave decay length "
              f"{fund_final['penetration_depth_wavelengths']:.4g} wavelengths against the "
              f"declared {loc_depth:g}; {fund_final['layer_energy_fraction'] * 100:.2f} % "
              f"of the mode energy is inside the layer. A branch approaching the limiting "
              f"velocity delocalises and stops being a surface wave before it stops being "
              f"a root")),
        gate("the_zero_thickness_limit_recovers_the_bare_substrate_rayleigh_velocity",
             "physical",
             bool(bare_rayleigh and v_seed_modes.get("ok")
                  and fundamental(v_seed_modes["modes"], "sagittal") is not None
                  and abs(fundamental(v_seed_modes["modes"], "sagittal")["velocity_m_per_s"]
                          - bare_rayleigh) / bare_rayleigh <= zero_h_tol),
             (f"at f*h = {fh * 1e-4:.4g} m/s the sagittal fundamental of the LOADED "
              f"half-space is "
              f"{(fundamental(v_seed_modes.get('modes', []), 'sagittal') or {}).get('velocity_m_per_s')!r} "
              f"m/s against the bare-substrate Rayleigh root {bare_rayleigh!r} m/s, a "
              f"relative gap of "
              f"{abs((fundamental(v_seed_modes.get('modes', []), 'sagittal') or {}).get('velocity_m_per_s', float('nan')) - bare_rayleigh) / bare_rayleigh:.3g} "
              f"against the declared `zero_thickness_limit_tolerance` = {zero_h_tol:.3g}. What "
              f"this tests is the h -> 0 CONTINUITY OF THE SUBSTRATE SIDE: the loaded "
              f"assembly at a layer thickness four decades below the request must return "
              f"the substrate's own Rayleigh root, which confronts the Schur radiation "
              f"condition, the traction block and the root tracker with a limit they have "
              f"to hit. It says NOTHING about the layer propagator, and an earlier version "
              f"of this sentence claimed it did. It is structurally blind there, because at "
              f"k*h of order 1e-4 the propagator is the identity to round-off whatever "
              f"medium it is built from: replacing the layer's Stroh matrix with the "
              f"SUBSTRATE's -- a media swap in the assembly -- was measured to leave this "
              f"gate reporting loaded 4918.913153668253 against bare 4918.913153668253, "
              f"identical to every digit. That mutation was caught, but by "
              f"the_two_solvers_agree_within_the_declared_tolerance (spread 0.0656) and by "
              f"love_wave_limit_matches_the_closed_form, which is where the credit belongs.")
             if (branch_code == 0 and bare_rayleigh is not None) else
             (f"NOT EVALUATED, because the quantity this gate compares against DOES NOT "
              f"EXIST for this request: the UNLOADED half-space has no guided sagittal root "
              f"in the requested direction. The bare-substrate scan of "
              f"(v_lo, v_limiting) = ({v_floor:.3f}, {v_limit:.3f}) m/s found no root of "
              f"the traction-free determinant at all, which is the "
              f"pseudo-SAW situation the exclusions describe for silicon (001) along [110], "
              f"reached with propagation_azimuth_deg = 45: the limiting velocity there is "
              f"4674.920 m/s and the familiar Si [110] surface wave near 5085 m/s lies above "
              f"it with a complex velocity. Evaluating the condition anyway on this request "
              f"-- which is what this gate did before round 2, and what a one-line revert of "
              f"its `applicable` clause was re-measured to do again this round -- reports "
              f"`failed` and routes the request to `contradicted`, the strongest negative "
              f"verdict, on a comparison that was never made. A check that did "
              f"not run cannot contradict anything, so this gate abstains; because a "
              f"physical gate that abstained has verified nothing, the run still carries "
              f"escalation_required. What is unchecked on such a request: nothing confirms "
              f"the h -> 0 continuity of the substrate side, which is worth the full "
              f"difference between the loaded branch and a substrate root that does not "
              f"exist -- there is no number to put on it, which is exactly why the gate "
              f"cannot be evaluated.")
             if branch_code == 0 else
             ("not evaluated for the shear-horizontal branch: the fundamental Love mode "
              "has no cutoff and approaches the substrate LIMITING velocity as the layer "
              "vanishes, where the determinant zero merges with the branch point and no "
              "scan can separate them. Reporting a pass or a fail from that region would "
              "be reporting the scan's resolution, not the physics."),
             applicable=(branch_code == 0 and bare_rayleigh is not None)),
        gate("the_two_solvers_agree_within_the_declared_tolerance", "numerical",
             bool(safe_ok and rel_spread is not None and rel_spread <= method_tol),
             (f"Stroh {v_stroh:.6f} m/s against SAFE {v_safe:.6f} m/s "
              f"({safe_res['n_dof']} complex dof, substrate truncated at {safe_depth:g} "
              f"wavelengths and clamped): spread {spread:.6g} m/s, {rel_spread:.3g} "
              f"relative, against the declared {method_tol:.3g}. This spread IS the "
              f"published interval, so a failure here is not a narrower error bar, it is "
              f"the statement that the interval cannot be trusted")
             if safe_ok else
             (f"the SAFE cross-check produced no matching {want} branch, so the two-solver "
              f"spread that this engine publishes as its interval does not exist: "
              f"{safe_labels[-1] if safe_labels else 'no level ran'}")),
        gate("refinement_ladder_is_a_usable_error_estimate", "numerical", False,
             (f"CANNOT BE EVALUATED ON THIS ENGINE, and it is emitted rather than dropped "
              f"so that its absence is on the record. The gate asks whether a refinement "
              f"ladder's own spread bounds the distance to a closed form. What this engine "
              f"publishes is not a refinement ladder: it is a "
              f"{uncertainty.get('kind', 'not_established')} between two independent "
              f"solvers, and _wire.reference_gate reads its ladder_low/ladder_high, which "
              f"are the two solvers' velocities. Asking whether that pair brackets the "
              f"closed form is then satisfied by construction whenever EITHER solver is "
              f"right, so the gate cannot fail here. Measured this round by handing the "
              f"helper on disk a real run's uncertainty dict, not argued: on the Love "
              f"request with the layer propagator's k*h inflated by 1 %, published "
              f"1296.326525 m/s against a closed form of 1297.770061 at that run's own "
              f"settled k*h -- 1.11e-03 relative, and 1.25e-03 away from the clean "
              f"1297.953284 -- the helper returns `passed` and prints 'the gap is 1.775 "
              f"ladder half-widths and the ladder does bracket the reference', because the "
              f"endpoints were the wrong Stroh root (1296.326525) and the correct SAFE one "
              f"(1297.953321) with the closed form between them. The confrontation it "
              f"appeared to be doing is now done by "
              f"the_closed_form_for_this_request_is_reproduced, which is failable and did "
              f"fail that mutation. _wire.reference_gate already returns not_applicable for "
              f"a sensitivity_interval on exactly this reasoning; extending that to "
              f"model_discrepancy_interval is listed in SHARED_FILE_EDITS and not applied "
              f"here, and the name is kept because src/contract.INAPPLICABLE_BY_DESIGN "
              f"lists it."),
             applicable=False),
    ] + own_case_gates + verification

    secondaries = [
        {"name": "safe_cross_check_phase_velocity_m_per_s", "value": v_safe, "unit": "m/s",
         "note": "the independent SAFE solver's answer; the interval is the gap to it"},
        {"name": "two_solver_relative_spread", "value": rel_spread, "unit": "-",
         "note": "what the published interval is, as a fraction of the reported velocity"},
        {"name": "bare_substrate_rayleigh_velocity_m_per_s", "value": bare_rayleigh,
         "unit": "m/s", "note": "the unloaded half-space, the zero-thickness limit"},
        {"name": "substrate_limiting_velocity_m_per_s", "value": v_limit, "unit": "m/s",
         "note": "above this no substrate partial wave decays and no branch is guided"},
        {"name": "wavenumber_thickness_product", "value": kh_final, "unit": "-"},
        {"name": "first_higher_branch_velocity_m_per_s",
         "value": (higher[0]["velocity_m_per_s"] if higher else None), "unit": "m/s",
         "note": ("the Sezawa branch when the requested class is sagittal, the first "
                  "higher Love mode when it is shear-horizontal; None when the window "
                  "carries only the fundamental")},
        {"name": "other_polarisation_fundamental_m_per_s",
         "value": (other_class["velocity_m_per_s"] if other_class else None), "unit": "m/s",
         "note": "the fundamental of the class that was NOT requested, at the same f*h"},
        {"name": "group_velocity_m_per_s", "value": group_velocity, "unit": "m/s",
         "note": ("two-point finite difference of v along the last tracking interval; "
                  "much weaker than the phase velocity and not the published scalar")},
        {"name": "penetration_depth_wavelengths",
         "value": fund_final["penetration_depth_wavelengths"], "unit": "-"},
        {"name": "layer_energy_fraction", "value": fund_final["layer_energy_fraction"],
         "unit": "-"},
        {"name": "sagittal_energy_fraction", "value": fund_final["sagittal_fraction"],
         "unit": "-"},
        {"name": "boundary_determinant_residual", "value": fund_final["residual"],
         "unit": "-"},
        {"name": "guided_root_count", "value": float(len(res_final["modes"])), "unit": "-"},
        {"name": "max_tracker_step_fraction", "value": max_step, "unit": "-"},
        {"name": "safe_mesh_ladder_relative_half_width",
         "value": (safe_mesh_unc.get("relative_half_width") if safe_mesh_unc else None),
         "unit": "-",
         "note": ("the SAFE leg's OWN discretization interval, published as a diagnostic: "
                  "it says which solver the two-method spread belongs to, and it is not "
                  "the published uncertainty")},
        {"name": "isotropic_rayleigh_leg_relative_error",
         "value": iso_leg.get("relative_error"), "unit": "-"},
        {"name": "love_closed_form_leg_relative_error",
         "value": love_leg.get("relative_error"), "unit": "-"},
        {"name": "silicon_benchmark_relative_deviation",
         "value": cubic_leg.get("relative_deviation"), "unit": "-"},
        {"name": "hexagonal_rayleigh_leg_relative_error",
         "value": hex_leg.get("relative_error"), "unit": "-",
         "note": ("the hexagonal branch of the Voigt map against a secular equation that "
                  "reads the c_ij off the shelf directly; None means the leg did not run")},
        {"name": "silicon_benchmark_velocity_m_per_s", "value": cubic_leg.get("found"),
         "unit": "m/s", "note": "this engine's own answer for Si(001)[100], every run"},
    ]

    emit({
        "ok": True,
        "engine_version": ENGINE_VERSION,
        "observable": {"name": "rayleigh_phase_velocity_m_per_s", "value": v_stroh,
                       "unit": "m/s", "uncertainty": uncertainty},
        "gates": gates,
        "diagnostics": {
            **diagnostics_base,
            "bare_substrate_rayleigh_velocity_m_per_s": bare_rayleigh,
            "tracking_ladder": track,
            "guided_modes_at_the_request": [
                {k: v for k, v in m.items() if k != "surface_displacement"}
                for m in res_final["modes"]],
            "safe_mesh_ladder": safe_mesh_unc,
            "safe_mesh_levels_attempted": safe_labels,
            "closed_form_for_this_request": own_reference,
            "closed_form_note": own_reference_note,
            "own_case_closed_form_gate": (
                ("emitted and failable on this request: the closed form above is an exact "
                 "solution of the same problem the engine solved, graded at "
                 "own_case_closed_form_tolerance")
                if own_gap is not None else
                ("NOT EMITTED ON THIS RUN, AND NOTHING REPLACES IT. There is no closed form "
                 "for a layered anisotropic request, which is the ordinary case and the "
                 "default one, so NO GATE ON THIS RUN CONSTRAINS "
                 "rayleigh_phase_velocity_m_per_s AGAINST AN INDEPENDENT REFERENCE. The four "
                 "pinned verification legs do run, and they do catch an error in the shared "
                 "machinery -- the Voigt map, the Christoffel matrix, the traction sign, the "
                 "radiation condition, the propagator -- but they are references on their "
                 "own materials, not on this request's. The only statement this run makes "
                 "about its own answer is the two-solver spread, and two of this engine's "
                 "solvers agreeing is not a reference. WHAT IS AND IS NOT COVERED HERE, "
                 "measured by mutating copies of this worker and re-running THIS request "
                 "shape through src/lane.py, not argued: the LAYER PROPAGATOR is covered, "
                 "because the pinned Love leg crosses it and is graded on THIS run at "
                 f"love_limit_tolerance = {love_tol:.3g} against the 1.09e-08 it achieves "
                 "-- the bar is printed from the resolved request and not written into this "
                 "string, because a caller can move it -- and a factor "
                 "1.0003 on k*h inside the propagator fails that leg at 3.26e-05 and a "
                 "factor 1.0009 at 9.76e-05, and both end this request `inconclusive` where "
                 "at the round-2 bar of 1e-04 both published `supported` with no failed "
                 "gate. What is NOT covered, and its measured size: every pinned leg crosses "
                 "the propagator with ISOTROPIC media, and the two legs carrying an "
                 "anisotropic tensor are bare half-spaces with no propagator at all, so an "
                 "error that bites only when the LAYER is anisotropic is walked by no leg. "
                 "Re-measured in round 4: applying that same 1.0003 factor only for a "
                 "non-isotropic layer leaves this default request BIT-IDENTICAL at "
                 "4596.263924484844 m/s and publishes silicon on fused silica "
                 "at 3636.3422343885736 m/s where 3636.28293196976 is right -- 1.63e-05 "
                 "relative, 15.8 times that run's own published RELATIVE half-width of "
                 "1.0287635049592777e-06 -- as `supported` with 49 passed and zero "
                 "failed gates. Reduce your exposure by "
                 "asking for a request that does have a closed form (an isotropic Love case, "
                 "or layer_code equal to substrate_code on an isotropic row), which turns "
                 "the gate on")),
            "frequency_thickness_scaling": (
                "no separate layer thickness is a parameter of this engine and none appears "
                "anywhere in either solver: the Stroh leg is written in k*h and the SAFE "
                "leg meshes depth in units of the layer thickness. f and h therefore enter "
                "only through their product BY CONSTRUCTION, which is why this is stated as "
                "a property of the formulation and not offered as a gate -- no input could "
                "make such a gate fail, and the contract calls that a diagnostic"),
            "dense_scan_relative_shift": dense_shift,
            "wavenumber_fixed_point_converged": res_final.get("converged"),
            "scan_spacing_m_per_s": res_final.get("scan_spacing_m_per_s"),
            "min_root_gap_m_per_s": res_final.get("min_root_gap_m_per_s"),
            "secondary_observables": secondaries,
        },
    })


def _counts(modes) -> dict:
    out = {"sagittal": 0, "shear_horizontal": 0, "mixed": 0}
    for m in modes:
        out[m["class"]] = out.get(m["class"], 0) + 1
    return out


if __name__ == "__main__":
    guard_main(body)
