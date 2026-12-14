#!/usr/bin/env python3
"""Coulomb stick-slip of a single-degree-of-freedom oscillator: the fractional force
drop per slip event, against its quasi-static closed form.

WHY THIS ENGINE EXISTS
----------------------
The registry has no dynamics of any kind. Its only elastic engine, `skfem_elasticity`,
says so in its own exclusions -- "Static: no dynamics, no modal analysis, no time
dependence, no damping" -- and it assembles no mass matrix, so there is nothing in the
lane that can be asked what happens after a structure lets go. Friction is absent for the
same reason: that engine also excludes "no contact, no friction". A stick-slip force drop
is the cheapest question that needs both, and it has an exact closed form, so the engine
can always confront its own answer with the truth instead of with a plausible neighbour.

THE MODEL, IN FULL
------------------
A mass `m` sits on a surface carrying normal load `N`. A tension-only spring of stiffness
`k` connects it to a driver at `d(t) = d0 + v t`. A dashpot `c = 2 zeta sqrt(k m)` acts
between the mass and ground. Static friction holds the mass while the spring tension is
below `mu_s N`; once it reaches `mu_s N` the mass slips under

    m x'' = max(0, k (d - x)) - mu_k N - c x'        while x' > 0

and re-sticks the instant `x'` returns to zero. `max(0, .)` is the tension-only spring: a
spring that has been overrun pushes nothing. Two phases, alternating. The stick phase is
integrated in closed form (the mass is stationary, the driver advances linearly), so only
the slip phase reaches `solve_ivp`, and the observable is measured on the LAST of
`slip_events` events.

The integration is done on the nondimensional form, which is where the three parameters
that actually matter become visible:

    X = x / Delta,  tau = omega t,  Delta = (mu_s - mu_k) N / k,  omega = sqrt(k/m)
    X'' = max(0, S) - kappa - 2 zeta X',   S = D - X,   D(tau) = D0 + q tau
    kappa = mu_k / (mu_s - mu_k)          (equilibrium stretch, in units of Delta)
    q     = v / (Delta omega)             (dimensionless drive rate)

Slip begins at stretch `S = kappa + 1` and `X' = 0`. `m`, `k` and `N` enter the answer
ONLY through `kappa` and `q`; they are still caller-supplied because every secondary this
engine publishes in seconds, metres or newtons needs them.

THE CLOSED FORM, DERIVED RATHER THAN QUOTED
-------------------------------------------
Freeze the driver (the quasi-static limit q -> 0) and measure the mass from the kinetic
equilibrium: `y = x - (d - mu_k N / k)`. Then the slip equation is the homogeneous damped
oscillator `m y'' + c y' + k y = 0`, with initial conditions taken at slip onset, where the
tension is `mu_s N` and the velocity is zero:

    y(0) = -(mu_s - mu_k) N / k = -Delta ,   y'(0) = 0

For zeta < 1 the solution with those conditions is

    y(t) = y0 e^{-zeta omega t} [ cos(omega_d t) + (zeta / s) sin(omega_d t) ],
    s = sqrt(1 - zeta^2),   omega_d = omega s

and differentiating it, the cosine terms cancel identically and what is left is

    y'(t) = -y0 (omega / s) e^{-zeta omega t} sin(omega_d t).

So the velocity is zero again at exactly `omega_d t = pi` -- half a damped period, the slip
duration -- and there

    y(t_end) = -y0 e^{-pi zeta / s} = +Delta e^{-pi zeta / s}.

The spring tension is `F = k(d - x) = mu_k N - k y`, so it starts at `mu_s N` and ends at
`mu_k N - (mu_s - mu_k) N e^{-pi zeta / s}`. The fractional drop is therefore

    r = (F_start - F_end) / F_start
      = (1 - mu_k/mu_s) (1 + e^{-pi zeta / s})
      = 2 (1 - mu_k/mu_s) D(zeta),      D(zeta) = (1 + e^{-pi zeta/sqrt(1-zeta^2)}) / 2.

That is where the factor 2 and the damping factor come from, and why `D(0) = 1`: with no
damping the tension undershoots the kinetic level by exactly as much as it overshot it,
and the drop is twice the friction difference. `D` is a MEAN of 1 and the half-period decay
ratio, not the decay ratio itself; taking `D = e^{-pi zeta/s}` on faith would understate
the drop by 7.3 % at the default zeta = 0.05.

THE NUMBER THIS ENGINE MEASURED AGAINST IT
------------------------------------------
At the defaults -- m = 1 kg, k = 100 N/m, N = 1 N, mu_s = 0.6, mu_k = 0.3, zeta = 0.05,
v = 1e-5 m/s -- the closed form is

    D = 0.9272339465,   r_closed = 0.9272339465033783

(the two coincide numerically at these frictions only because 2(1 - mu_k/mu_s) = 1), and
the integrated hybrid trajectory returns

    r_measured = 0.9272030299301086,   gap 3.0917e-05, relative 3.3343e-05.

The gap is NOT solver error: the tolerance ladder moves the answer by 2.7e-10 between its
two finest rungs. It is the residual of the quasi-static limit, and it is first order in the
drive rate. Measured over four decades of drive speed, with Q the dimensionless quasi-static
number defined below:

    v (m/s)      Q          relative gap      gap / Q
    1e-3         5.654e-02  3.4298e-03        0.0607
    1e-4         5.654e-03  3.3428e-04        0.0591
    1e-5         5.654e-04  3.3343e-05        0.0590
    1e-6         5.654e-05  3.3334e-06        0.0590

The published interval is therefore the tolerance ladder WIDENED onto the closed form: the
ladder alone would claim 10 honest digits on an answer that is 4 digits from the limit it is
being compared with.

A WRONG TURN THAT IS WORTH RECORDING, BECAUSE THE DEFAULTS CARRY ITS FIX
------------------------------------------------------------------------
The table above was measured at the default damping, and the first version of this engine
turned its 0.0590 into the closed-form gate's bar: "the relative gap may not exceed 0.2 Q".
That bar is wrong, and it was wrong in the direction that matters. The coefficient is a
function of zeta and of the friction ratio, not a constant: re-measured this round, it is
0.0590 at zeta = 0.05, 0.2928 at zeta = 0.4, 0.2504 at zeta = 0.3 with mu_k/mu_s = 5/6, and
0.3584 at zeta = 0.7 with mu_k/mu_s = 0.98, and 0.3729 -- the largest value over the
96-point (zeta, mu_k/mu_s) grid swept this round -- at zeta = 0.75 with mu_k/mu_s = 0.98 and
`quasistatic_number_max` at its recommended maximum 0.05. (An earlier version of this sentence
said "its largest value anywhere in the admissible envelope is 0.359 (zeta = 0.7,
mu_k/mu_s = 0.98)". Both halves were wrong and both are withdrawn: at that point the measured
coefficient is 0.3584432391619387, and it is not the largest -- zeta = 0.75 at the same
friction ratio gives 0.37289762798750137. Nothing here is a bound over the envelope; it is the
maximum over a grid, listed below.) A bar calibrated at the default damping therefore returned `contradicted`
-- "physical consistency check failed" -- on a zeta = 0.4 run whose answer, 0.6267460816
against a closed-form 0.6269133610, is correct to 2.67e-04 and whose only sin was a larger
quasi-static coefficient. (An earlier version of this paragraph put the zeta = 0.4
coefficient at 0.37. That number does not reproduce: 0.2928 at mu_k/mu_s = 0.5 and 0.2932 at
5/6.)

Every bar in this engine that compares against the closed form is now MEASURED on the run in
hand, from the drive-rate ladder described below, and none of them is a number carried over
from a sweep done at one operating point. That is what the `..._in_predicted_residuals`
parameters mean.

A measured bar brings its own failure mode, and a review found it here: the bar was a
difference in which the REPORTED value was one of the two terms, so an error in the reported
value propagated into the bar and cancelled. Corrupting only the reported ratio by 4.67e-04
relative -- seven times the bar -- inflated the bar itself, and
`agrees_with_the_quasistatic_closed_form` printed `passed`. (An earlier version of this
sentence put that inflation at 6.67e-05 -> 1.93e-03, a factor 29, and had the gate printing
`passed` beside the words "an order of nan". Those figures are withdrawn: neither reproduces
against any code state reachable from this file, and the paragraph below contradicted them
with a different pair. What DOES reproduce, re-measured this round by reinstating the
withdrawn 2 |r1 - r0| form on top of that same 4.67e-04 corruption of r: the bar goes from
6.66808611865579e-05 to 1.8012426563125945e-03, a factor 27.01, and the gate reports
`not_applicable` with the verdict `inconclusive` rather than `passed`, because the
ladder-health condition added since catches what the bar no longer can.) Two things were
changed:

  - the un-extrapolated bar is now formed from the drive-rate ladder's SECOND and THIRD
    rungs, 4 |r2 - r1| rather than 2 |r1 - r0|. The two are the same number on a first-order
    sequence (3.33404e-05 against 3.33475e-05 at the defaults, and both are published), but
    r0 is the reported value and r1, r2 are separate integrations at v/2 and v/4, so the
    reported value is no longer a term of its own bar. Re-measured this round: that
    corruption FAILS the gate at 13.01 predicted residuals, against a bar of
    6.66808611865579e-05 that is bit-identical to the clean run's, and the record comes out
    `contradicted` with 33 passed / 2 failed / 3 not_applicable. Reinstating the withdrawn
    2 |r1 - r0| form by mutation inflates the same bar to 1.8012426563125945e-03, a factor
    27.01, and the gate then abstains rather than failing -- `not_applicable`, verdict
    `inconclusive` -- because the ladder-health condition below now catches what the bar no
    longer can.
  - `the_drive_rate_extrapolation_recovers_the_closed_form` cannot be fixed that way: its bar
    is the difference between two Richardson estimates, and with three rungs the coarser
    estimate must use r0. That gate, and the un-extrapolated one, therefore report
    `not_applicable` -- with the reason in the detail line -- whenever the measured
    convergence order is non-finite or outside `convergence_order_tolerance`, because a
    sequence that is not first order predicts no remaining gap and a bar derived from it can
    be arbitrarily wide. They may only PASS on a healthy ladder. They may still FAIL on an
    unhealthy one, because the gap is measured against the closed form, which does not come
    from the ladder. `contract.build_result` turns either `not_applicable` into
    escalation_required = True.

THE SAME DEFECT, TWICE MORE, AND WHAT THE FIRST FIX GOT WRONG ABOUT ITSELF
--------------------------------------------------------------------------
The fix above was reported as having been applied "identically" to the peak-speed bar. That
sentence was false and has been removed: each of these bars is a `max()` of two terms, and
only the FIRST term was moved off the reported value. A second review mutated the reported
peak speed alone by +5 %, and the record came out `supported`, escalation_required False,
every evaluated gate passing, publishing a peak slip speed 5 % wrong against its own
closed form. The reason, and the two things now changed:

  - `peak_slip_speed_matches_the_closed_form` was floored at 10 x |ps_finest - ps_next| /
    |ps_finest|, and ps_finest IS the reported peak speed. That form was reinstated by
    mutation and re-measured this round: the floor goes from 2.01e-10 on a clean run to
    4.76e-01 under a 5 % error in the reported peak speed -- a factor 2.4e+09, 9.5 times the
    error it was meant to bound and 730 times the honest bar of 6.53e-04 -- and the gate
    advertised in this docstring as the one that catches "the right endpoints and the wrong
    shape in between" reports `passed` on that 5 % error. The floor is now ten times the
    tolerance ladder's COARSER step, |ps[-2] - ps[-3]|, and both terms of the bar are
    normalised on the nondimensional closed-form peak speed rather than on the reported value
    (the predicted-residual term was still normalised on the drive-rate ladder's v/4 rung
    until this round; it is not the reported value, but it is not the closed form either).

    An earlier version of this paragraph then claimed that "neither the bar nor its scale can
    move with the quantity under test". THAT SENTENCE WAS FALSE AND IS DELETED. Both terms
    are still OUTPUTS of the integration, and an error that reaches the rungs they are built
    from moves them with it. Measured on this file, this round:

      mutation                                     what it moves                 factor
      two rungs of the peak-speed rtol ladder      floor 6.34e-07 -> 1.00e-06     1.6
        + the reported peak speed, all x1.05
      the same at x1.0006 with the ladder          floor 6.34e-07 -> 1.00e-04     158
        tolerance declared at 1e-04
      the drive-rate ladder's v/2 rung x1.05       predicted residual
        and the reported peak speed x1.05            3.26e-04 -> 2.00e-01         614
      peak speed x (1 + 1000 q) at source          predicted residual
                                                     3.26e-04 -> 3.34e-01         1022

    What IS true, and is the rest of this docstring's subject, is that every one of those
    movements is now bounded above by two quantities that contain no integration output at
    all: the declared `tolerance_ladder_tolerance`, which caps the floor, and
    `quasistatic_residual_coefficient_max` x Q, which caps the predicted-residual term. The
    bar the gate uses is the smaller of what the ladders measured and that bound, so the last
    two rows above end with a bar of 2.83e-03 rather than 4.01e-01 and 6.68e-01, and both
    mutations come out `contradicted` on the named physical gate.
  - nothing in the engine constrained the peak-speed tolerance ladder at all. The force
    drop's identical self-referential floor did not leak a wrong answer under any mutation
    tried, and the reason is that `the_tolerance_ladder_converged` caps the force-drop
    ladder's last step; there was no
    counterpart for the peak speed. `the_peak_speed_tolerance_ladder_converged` is that
    counterpart. It mirrors only the first of the two clauses of its force-drop twin -- last
    step below `tolerance_ladder_tolerance` -- and deliberately NOT the "no larger than the
    step before it" clause, because that clause fires on healthy input here: at
    solver_rtol = 1e-3 the peak-speed ladder's two steps are 1.974e-08 then 6.337e-08 as
    fractions of the nondimensional closed-form peak speed (1.83e-08 then 5.87e-08 in the raw
    nondimensional units the gate's detail line prints), non-monotone because the 2001-point
    probe grid's own interpolation error does not shrink with rtol, on a run whose force-drop
    ladder is monotone and whose answer is right.

The same review found the first fix's other claim -- that the bar is "now built from rungs
that exclude the reported value" -- false for the solver floor of the force-drop bar too:
`solver_floor_rel` was 10 x the published half-width over |r|, and that half-width comes from
`refinement_uncertainty(ratios[-2:])` whose finest element is r itself. Re-measured this round
by reinstating that form: a +5 % error in the ladder's finest rung, which IS the reported
value, drives the floor from 1.441e-09 to 2.381e-01, which inflates the closed-form bar past
the 5 % gap and turns what should have been a hard `failed` into a `not_applicable` and the
verdict into `inconclusive`. That floor is now ten times the ladder's coarser step over the
closed form as well. Measured on this file, the same mutation ends `contradicted` with
`agrees_with_the_quasistatic_closed_form` FAILED and both the floor (3.248e-08) and the bar
(6.668e-05) bit-identical to the clean run's.

Moving a floor onto the coarser pair is not by itself enough, and checking it by mutation
rather than by reading is what showed that: an error that carries TWO neighbouring rungs with
it leaves the ladder step small -- so the convergence gates stay silent -- while still
inflating a floor taken from those rungs. Measured, on this engine, after the fix above:
corrupting the reported peak speed AND the rung beside it by 5 % leaves the peak-speed ladder
step at 2.107e-11 -- re-measured on this file -- drove the floor to 5.00e-01, and the record
came out `supported`, escalation_required False, all 33 gates the file then had passing,
publishing a peak slip speed 5 % wrong. The force-drop twin of that mutation drove its floor to
5.00e-01 too and ended `inconclusive` with the closed-form gate ABSTAINING. (Both figures
re-measured this round by removing the cap again: 5.002e-01 and 5.000e-01, and with the cap
removed `peak_slip_speed_matches_the_closed_form` still reports `passed` on a peak speed 5 %
wrong.) Both floors are therefore also CAPPED at the declared
`tolerance_ladder_tolerance`. That cap is sound rather than arbitrary because the two
ladder-convergence gates already require each ladder's last step to be below that tolerance,
so that tolerance IS the resolution this record admits to; a floor wider than it describes no
resolution limit and only widens a bar.

The cap was TEN times that tolerance for one round, and ten times was not a cap. The
RECOMMENDED maximum of `tolerance_ladder_tolerance` is 1e-04, so a caller who never leaves the
recommended envelope could reach a ceiling of 1e-03 on a self-inflated peak-speed floor --
above the honest peak-speed bar of 6.53e-04 -- and walk an error out through the gap with no
warning of any kind. Measured, with the old ten-times cap: the two-rung peak-speed error at
x1.0006 (6e-04 relative, added to the honest 3.26e-04 residual for a total gap of 9.26e-04) at
`tolerance_ladder_tolerance` = 1e-04 drove the floor from 6.34e-07 to 1.00e-03 and the bar from
6.53e-04 to 1.00e-03, and the record came out `supported`, escalation_required False, all 33
gates the file then had passing, with NO recommended-range warning anywhere; the escape window
was errors in 6.53e-04 .. 1e-03, i.e. up to 1.53 times the honest bar. The same error at the
default 1e-06 ended `contradicted`. Re-measured on THIS file by restoring the ten-times cap
and removing the coefficient ceiling: the floor and the bar are 1.00e-03 again and
`peak_slip_speed_matches_the_closed_form` reports `passed` again, so the window was real; what
stops the record being `supported` in that reconstruction is
`the_peak_speed_residual_is_first_order_in_the_drive_rate`, which did not exist then. With the
cap at one times the tolerance the floor is 1.00e-04, the bar stays at its honest 6.53e-04, and
the run ends `contradicted` on `peak_slip_speed_matches_the_closed_form` at both 1e-04 and the
default 1e-06 -- so the window is closed twice over. Nothing on a healthy run changed, because
ten times the coarser step is 3.25e-08 and 6.34e-07 at the defaults against a cap of 1e-06.

None of these floors constrains anything on a healthy run and all of it was checked not to:
at the defaults the force-drop floor is 3.25e-08 against a bar of 6.67e-05 and the peak-speed
floor 6.34e-07 against 6.53e-04, neither at the 1e-06 cap; at solver_rtol = 1e-3 and 1e-4,
where the coarse step is large enough for the cap to bind (measured: force-drop floor 1.00e-06
at both, peak-speed floor 1.974e-07 and 1.00e-06), the reference question still returns
`supported` with every gate of this engine passing, because the reported value is the ladder's
FINEST rung and its own gap to the closed form is the quasi-static residual 3.33e-05 against a
bar of 6.67e-05 either way. Swept from `solver_rtol` 1e-3 down to 1e-9 the verdict is
`supported` and both bars are unchanged at 6.668e-05 and 6.528e-04; 1e-11 is `supported` with
a recommended-range warning and 1e-13 is the documented conservative `inconclusive`.

A second, independent closed-form quantity is gated as well, because agreeing at the two
endpoints of the slip does not test the shape in between: the peak slip speed. Maximising
`|y'|` above gives `tan(omega_d t) = s / zeta`, i.e. `omega_d t = arccos(zeta)`, and

    v_peak = Delta omega exp(-zeta arccos(zeta) / s).

Measured against it at the defaults: 0.0278098355 m/s vs the closed-form 0.0278007606 m/s,
3.264e-04 relative. That is first order in Q too, and with a ten times larger coefficient
than the force drop -- 0.5871 Q, 0.5782 Q, 0.5773 Q and 0.5772 Q at the four drive speeds
above, in that order -- because the driver's advance during the slip feeds the mass directly
while it only reaches the force ratio through the endpoint tension. Being ten times larger is
why it cannot share the force drop's bar and is given its own predicted residual on the same
drive-rate ladder. The slip DISTANCE behaves the same way, at 0.9624 Q, 0.9432 Q, 0.9413 Q and
0.9411 Q on the same four speeds, and is published as a secondary rather than gated, because it
and the force drop are the same statement about the same two endpoints.

WHERE THE INTERVAL COMES FROM
-----------------------------
Three `solve_ivp` rungs at rtol = 1e-6, 1e-9, 1e-12 (atol = rtol/1000 on the
nondimensional state, which is O(1) by construction). The published
`discretization_interval` is built from the TWO FINEST, because the coarsest rung is
there to show that the ladder is converging rather than to widen the bar; it is published
in `diagnostics.tolerance_ladder` in full. The interval is then widened onto the
closed-form value, so its half-width is the honest total -- 1.55e-05, dominated by the
quasi-static residual and not by the integrator, whose own contribution is 1.34e-10 --
and `ladder_low`/`ladder_high` keep the integrator's own spread.

READ THAT INTERVAL AS `low`/`high`, NOT AS value +/- half_width. It is one-sided, and
deliberately so. The widening only ever moves one end: at the defaults `low` IS the reported
0.9272030299301086 and `high` IS the closed form 0.9272339465033783, so the reported value
sits AT the edge of its own interval and value +/- 1.55e-05 describes a band that is half
outside it and stops exactly at the closed form. That is the shape of the underlying error --
the quasi-static residual has a sign, and the drop came out below the frozen-driver limit on
every run measured this round, including all 118 supported records of
`studies/stick_slip_connector_margin`, where `low` is the reported value and `high` the closed
form on every one of them -- and not a centred statistical band. The asymmetry is `_wire.widen_to`'s convention,
shared with the other engines that widen onto an analytic limit, so it is documented here
rather than changed in a shared file.

WHY THERE IS A SECOND LADDER, AND WHAT THE FIRST ONE CANNOT BE ASKED
--------------------------------------------------------------------
The tolerance ladder cannot bound the distance to the closed form, and it is important not
to pretend otherwise. The closed form is the exact solution of the FROZEN-DRIVER problem;
`solve_ivp` integrates the moving-driver one, and no rtol refinement shrinks the difference
between two different problems. Handed the closed form as if it were the exact solution of
what it discretizes, the tolerance ladder reports a gap of 7.3e+06 of its own half-widths at
Q = 0.019 -- and it is right to. So it is handed the closed form as an EXTERNAL benchmark,
`_wire.reference_gate` names the category error in its own words, and a second ladder does
the job instead.

That second ladder halves the DRIVE RATE twice at the finest tolerance. Its limit genuinely
is the closed form, so two things become measurements instead of assertions:

  - the convergence order, measured at 1.0003 at Q = 5.65e-04 and 1.0101 at Q = 1.87e-02.
    A first-order sequence under step halving sits twice its last step from its limit, so
    the gap still standing at the FIRST rung is four times the step between the second and
    the third; the ladder therefore PREDICTS its own remaining gap, and that prediction --
    not a tabulated coefficient -- is the bar the closed-form gate uses. At the defaults it
    predicts 3.09e-05 and the observed gap is 3.09e-05, one predicted residual. The
    prediction is taken from the second and third rungs precisely so that the reported
    value, which is the first rung, is not a term of the bar that judges it; and because
    the whole prediction rests on the order being 1, the gates that use it abstain when the
    measured order says it is not.
  - the extrapolated limit. Richardson for a first-order sequence,
    r(0) = r_fine + (r_fine - r_coarse), gives 0.9272339476 against the closed form
    0.9272339465, 1.18e-09 relative -- four decimal orders tighter than the un-extrapolated
    comparison, because removing the first-order term leaves O(Q^2). The same ladder's
    coarser pair extrapolates to 0.9272339509, and the gap between the two Richardson
    estimates, 3.5495e-09, is the size of the O(Q^2) term neither removed and is the bar for
    that gate. It bounded the true 1.1831e-09 by a factor 3.0002 at Q = 5.654e-04 and by
    3.0188 at Q = 1.866e-02 (drive velocity 3.3e-04 m/s, where the measured order is 1.0101).

THE THIRD INSTANCE OF THE SAME DEFECT, AND THE ONE BAR THAT IS NOT AN OUTPUT
---------------------------------------------------------------------------
Two rounds of this engine's review moved bars off the quantity they judge, and both times the
fix was local: the TOLERANCE ladder's floors were moved onto the coarser pair and then capped.
A third review pointed at the ladder underneath, and it was right. The peak speed's own
DRIVE-RATE ladder -- which supplies `peak_predicted_residual`, the DOMINANT term of the
peak-speed bar on every healthy run -- was governed by nothing at all, while the force drop's
had three checks on it. And one class of error walks straight through every check either
ladder can make.

That class is an error PROPORTIONAL TO THE DRIVE RATE. Measured, on this file, by injecting
one into `_run_ladder` so that every rung of both ladders carries it:

  * `peak_speed` -> `peak_speed * (1 + 1000 q)`. Before this round: verdict `supported`,
    escalation_required False, all 33 gates passed, `result_sha256` verified, and
    `peak_slip_speed_m_per_s` published as 0.03707978064310771 against its own closed-form
    secondary 0.027800760629838574 -- 33.4 % wrong -- because the predicted residual inflated
    from 3.26e-04 to 3.34e-01 along with the answer and the bar went with it. At coefficient
    100 the same clean bill of health on an answer 3.367 % wrong.
  * `force_drop_ratio` -> `... * (1 + 30 q)`, the same shape reaching the PRIMARY observable.
    Before this round: `supported`, escalation_required False, all 33 gates passed, hash
    verified, 0.9364750602294097 against 0.9272339465033783 = 9.966e-03 relative, 299 times
    the default run's 3.334e-05, with `closed_form_bar` inflated from 6.668e-05 to 1.993e-02.

  Both were re-run against THIS file with the ceiling below removed by mutation and nothing
  else changed, so the claim is measured and not quoted: `supported`, escalation_required
  False, 36 passed / 0 failed / 2 not_applicable, both closed-form gates `passed`, bars
  6.675e-01 and 1.993e-02. With the ceiling restored both end `contradicted`.

Neither is catchable by a convergence-order check, and it is worth being explicit about why
rather than adding a gate that looks like one: an error proportional to q IS a first-order
sequence. Re-measured after the two new gates below were added, the (1 + 1000 q) peak-speed
corruption gives an observed drive-rate order of 1.00035 and a Richardson extrapolation to
q = 0 that lands 1.4e-05 from the closed form -- both PASS, because extrapolating to q = 0
removes the bug along with the residual it is hiding in. The same is true of the force-drop
corruption: order 0.999963, and its Richardson gate passes.

So the fix is not another measured bar. It is a bar that is not measured at all:

    residual_ceiling = quasistatic_residual_coefficient_max x Q

`Q` is the caller's drive velocity times the closed-form slip duration over the closed-form
slip distance. It contains no output of `solve_ivp`. `quasistatic_residual_coefficient_max` is
a declared knob. Both closed-form bars are now the SMALLER of what the drive-rate ladder
predicts and that ceiling, and the solver floor is applied afterwards because at a very slow
drive C x Q falls below what the integrator resolves.

The ceiling is a physics statement and not a calibration, and the difference matters because
this docstring already records one bar that WAS a calibration and was wrong. The quasi-static
residual is first order in Q with a coefficient that depends on zeta and mu_k/mu_s only, and
that coefficient is O(1) because Q is itself the ratio of the driver's advance to the slip
distance -- the answer is not expected to be more wrong than the perturbation itself, times a
shape factor of order one.
SWEPT, NOT BOUNDED. Over the points measured this round -- a 96-point grid of zeta in
{0, 1e-04, 0.01, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95} against
mu_k/mu_s in {0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.98} at `quasistatic_number_max` = 0.05, drive
velocity from 1e-07 to 1e-02 m/s (Q from 5.654e-06 to 0.5654), plus the 119 answered records of
`studies/stick_slip_connector_margin` -- the coefficient DID NOT EXCEED 0.3729 for the force
drop (zeta = 0.75, mu_k/mu_s = 0.98: 0.37289762798750137) or 0.674 for the peak speed. That is
a list of points and not a bound, which is exactly why the ceiling is a loose factor of 5 and
not a fitted coefficient; an earlier version of this paragraph wrote "does not exceed 0.359",
which was both a blanket claim and the wrong number, and it is withdrawn. (The 0.674 is the
Q = 0.5654 run, which is itself `inconclusive`; the largest on a `supported` run is 0.6393, at
zeta = 0 and mu_k/mu_s = 0.98.) The default ceiling of 5 is therefore 13.4 times the largest
force-drop coefficient measured and 7.4 times the largest peak-speed one, and the tightest
margin between an honest bar and its ceiling anywhere in that sweep is 3.9155x (the peak-speed
bar at zeta = 1e-04, mu_k/mu_s = 0.98, where Q = 1.3092e-02: bar 1.6718e-02 against a ceiling
of 6.5460e-02 -- an earlier version of this parenthesis labelled that ceiling "Q = 0.0655",
which is 5 Q and not Q, and is withdrawn). It binds on no run in that sweep.

With it in place, both mutations above end `contradicted` on a named physical gate: the
peak-speed bar is held at 2.827e-03 instead of 6.675e-01 and the gap is 3.34e-01; the
force-drop bar is held at 2.827e-03 instead of 1.993e-02 and the gap is 9.97e-03. The
drive-rate-rung mutation that inflated the peak-speed bar to 4.007e-01 (v/2 rung and reported
peak speed both x1.05, leaving the v/4 rung clean, which keeps every ladder step small) is held
at 2.827e-03 too and fails at a gap of 5.034e-02.

AND THE COUNTERPART THAT WAS MISSING
------------------------------------
Independently of the ceiling, the peak speed's drive-rate ladder now carries the two checks
the force drop's has had since the first round:

  * `the_peak_speed_residual_is_first_order_in_the_drive_rate` -- the measured convergence
    order of the NONDIMENSIONAL peak speed under two halvings of the drive rate, against
    1 +/- `convergence_order_tolerance`. Measured at the defaults: 1.000184. Over the points
    swept above it stayed inside 1.0000 .. 1.1489 -- the top of that range is the Q = 0.5654
    run, which is itself `inconclusive` and far outside the recommended ceiling; the widest on
    a `supported` run is 1.0836 (the Q = 0.2827 run) and the widest anywhere on the 96-point
    zeta x mu_k/mu_s grid at the default drive rate is 1.0059 (zeta = 0.75,
    mu_k/mu_s = 0.98) -- so against the declared tolerance of 0.2 it fired on nothing healthy
    in that sweep. (An earlier version of this sentence gave the range as 1.0000 .. 1.0836 and
    the grid maximum as 1.0058. Both are withdrawn: the Q = 0.5654 run, which the section above
    declares in scope, measures 1.1489411464987158, and the grid maximum measures
    1.0058668220151807, which rounds to 1.0059.) It fails
    on every corruption of the peak speed tried this round that is not proportional to q:
    order 9.2643 for a x1.05 error on the reported peak speed, alone or with the rung beside
    it; 3.2258 for the same error at x1.0006 on two rungs; -8.1911 when the drive-rate
    ladder's v/2 rung is corrupted instead.
  * `the_peak_speed_drive_rate_extrapolation_recovers_the_closed_form` -- Richardson of that
    ladder to q = 0 against the nondimensional closed form. Measured at the defaults:
    0.926692014559486 against 0.9266920209946192, 6.94e-09 relative, against a bar of
    6.337e-07 (the two Richardson estimates differ by 2.083e-08, so on this run the
    peak-speed floor is what sets the bar). Like its force-drop twin, its coarser Richardson
    estimate unavoidably contains the reported rung, so it may only PASS on a ladder whose
    measured order is 1 and otherwise
    abstains and escalates. It is what catches a CONSTANT relative bias, which no order check
    can see: a uniform `peak_speed * 1.05` at source leaves the order at 1.000184 and fails
    this gate.

The third check the force drop has, `the_drive_rate_ladder_is_a_usable_error_estimate`, is
deliberately NOT mirrored. It is asked about the ladder's finest rung and not about the
reported value -- the reason is in the holes list below -- so a second copy of it would add a
gate count and no coverage.

WHAT IS DELIBERATELY NOT A GATE
-------------------------------
Event-to-event repeatability. Every slip begins in the identical state (`X' = 0` and
stretch `kappa + 1`, by the definition of the onset), so successive events are identical
dynamics and the spread across them is zero to solver tolerance for every admissible
input. There is no input that makes it fail, so it is a diagnostic
(`event_to_event_ratio_spread`) and not a gate; an unfailable gate would inflate the
passed count without testing anything.

WHAT WOULD MAKE THIS WRONG, AND IS THEREFORE REFUSED
----------------------------------------------------
  - zeta >= 1. The critically or overdamped mass creeps onto the kinetic equilibrium and
    its velocity never returns to zero at finite time, so there is no slip EVENT and no
    force drop to measure. The formula above is not merely inaccurate there, it does not
    exist: `s = 0` and the period is infinite.
  - mu_k >= mu_s. There is no stick-slip at all; the ratio the formula returns is zero or
    negative, which is not a force drop.
  - a drive too fast to be quasi-static. The criterion is dimensionless: Q = (driver
    advance during one slip) / (slip distance) = q pi / (s (1 + e^{-pi zeta/s})). Above
    the caller's `quasistatic_number_max` the driver reloads the spring appreciably during
    the slip, the drop is not the closed-form drop, and this engine does not model the
    continuous-sliding branch that takes over.
  - a spring that goes slack before the mass re-sticks, which is `kappa <= e^{-pi zeta/s}`.
    The closed form assumes a bilateral spring; the tension-only one in the ODE would not
    follow it, so the run is refused rather than compared against a formula it does not
    obey.

WHAT NO GATE IN THIS ENGINE CONSTRAINS
--------------------------------------
The absolute accuracy of the answer, to better than `quasistatic_residual_coefficient_max`
times Q.

The gates still ask "is the answer as close to the quasi-static limit as a first-order residual
at THIS drive rate should be" and not "is the answer close to the limit", because both bars'
measured term comes from the drive-rate ladder, whose steps scale with Q. The ceiling described
above changes what that costs from unbounded to exactly C x Q: at the defaults, 5 x 5.654e-04 =
2.827e-03, i.e. the record can carry a relative error of up to 2.8e-03 on either the force drop
or the peak speed and still pass. That is 85 times the honest 3.33e-05 residual, so it is a
real hole and it is named here with what it measures:

  * an error proportional to q survives up to coefficient 8 on the force drop --
    2.633234955519721e-03 relative, 4.657 Q -- and ends `contradicted` from coefficient 9
    (2.9665571745872985e-03, 5.247 Q). Re-measured this round: coefficient 7 also survives
    (2.299912736452144e-03, 4.068 Q);
  * on the peak speed it survives to coefficient 7 -- 2.660519602411808e-03 relative, 4.706 Q
    -- and ends `contradicted` from coefficient 8 (2.993961743948841e-03, 5.295 Q).
    Coefficient 6 also survives (2.32707746087465e-03, 4.116 Q).

AND THE SIZE OF THAT HOLE IS A DECLARED KNOB, WHICH IS THE FOURTH INSTANCE OF ONE DEFECT CLASS
IN THIS ENGINE. Every window quoted above is the window at the DEFAULT
`quasistatic_residual_coefficient_max` = 5. The knob multiplies it linearly, and until this
round its RECOMMENDED range ran 2.0 .. 20.0, so a caller who never left the recommended
envelope could widen both closed-form bars by a factor 4 over the default with no warning and
no escalation -- which is verbatim the shape of the hole that `tolerance_ladder_tolerance`'s
ten-times cap was refused for one round earlier, and which that knob closed by tightening
10x -> 1x. Measured, this round, before the change: `peak_speed` -> `peak_speed * (1 + 30 q)`
inside `_run_ladder` with `quasistatic_residual_coefficient_max` = 20.0 and everything else
default, through `lane.run_one` -- verdict `supported`, escalation_required False,
36 passed / 0 failed / 0 warning / 2 not_applicable, `result_sha256` verifying, NO
recommended-range warning anywhere, `peak_speed_bar_relative` held at exactly 20 Q =
1.1307923006737261e-02 (4.0 times the default's 2.8269807516843153e-03), and
`peak_slip_speed_m_per_s` published as 0.028087933837154088 against its own closed-form
secondary 0.027800760629838574 -- 1.0329688857767815e-02 relative, 31.65 times the honest
3.264107221417673e-04 peak residual. The peak speed is a secondary and carries no interval,
so nothing in the record brackets it.

Two things were done about it, and neither moves a bar, a floor, a ceiling, a tolerance or a
default. First, the RECOMMENDED range of `quasistatic_residual_coefficient_max` was narrowed
from 2.0 .. 20.0 to 2.0 .. 5.0, so its top is now the unchanged default 5.0 and no caller
inside the recommended envelope can widen either closed-form bar at all. Measured after the
change: the same (1 + 30 q) peak-speed mutation at 20.0 comes out `contradicted`,
35 passed / 1 failed / 1 warning / 2 not_applicable, escalation_required True, with
`quasistatic_residual_coefficient_max_within_recommended_range` reporting `warning`; at 7.0 it
is `contradicted` with the bar at 3.957773052358042e-03; and at the default 5.0 it is
`contradicted` with the bar at 2.8269807516843153e-03. Every one of the 129 records of
`studies/stick_slip_connector_margin` resolves this knob to the default 5.0 and none supplies
it, and `lane.envelope_gates` prints only `name=value unit` on a `passed` recommended-range
gate, so this narrowing changed no gate status, no gate detail and no `result_sha256` anywhere
in the study -- measured, not assumed.

Second, THE HOLE IS NOT CLOSED, only moved outside the recommended envelope, and this is what
it measures. The HARD range is still 1e-03 .. 1e+09. A caller who declares
`quasistatic_residual_coefficient_max` = 20.0 still gets the 1.1307923006737261e-02 bar and
still ships the peak speed 1.0329688857767815e-02 wrong as `supported`; what they now also get
is a `warning` envelope gate and escalation_required True, which is a flag and not a refusal.
The ceiling is linear in the knob, so the admitted relative error is exactly
`quasistatic_residual_coefficient_max` x Q on either quantity, without limit, and no gate in
this engine bounds it. That is the hole, named with its magnitude at the top of what the
recommended envelope used to admit.

For the PRIMARY observable the published interval still brackets what the gate admits, because
`widen_to` puts the closed form at one end of it by construction: at the coefficient-8 force
drop above the record publishes 0.9296755713432555 with the interval
[0.9272339465033783, 0.9296755716111628], half-width 1.221e-03, which covers both the reported
value and the closed form. For the PEAK SPEED it does not, and that is the sharper half of
this hole: a secondary carries no interval in this contract, so nothing in the record brackets a peak speed
that is up to 2.8e-03 wrong. What a reader has instead is four published secondaries --
`peak_slip_speed_m_per_s`, `closed_form_peak_slip_speed_m_per_s`,
`drive_rate_extrapolated_nondimensional_peak_speed` and
`nondimensional_closed_form_peak_speed` -- and the bar itself, `peak_speed_bar_relative`,
which says what the gate actually allowed.

Raising `quasistatic_number_max` widens the ceiling along with everything else, so the hole
grows with Q. The recommended ceiling is 0.05 and the hard one is 1.0, because the physics does
not become undefined at Q = 0.1 the way it does at zeta = 1, and a hard bound in this lane is
for impossibility, not for judgement. It is NOT true -- an earlier version of this section said
it was -- that the "is it consistent" and "is it accurate" questions coincide while Q is small.
They do not coincide at the default Q = 5.654e-04: the gate there admits 2.827e-03 and the
answer is 3.334e-05 from the limit, a factor 85 apart.

Measured, at drive_velocity = 5e-3 m/s with the ceiling raised to 1.0 (Q = 0.2827): the
engine returns 0.9093648601441426 against the closed form 0.9272339465033783, which is
1.927e-02 relative -- 578 times the default run's 3.334e-05 -- and the peak slip speed comes
out 0.0327230045 m/s against 0.0278007606, 17.71 % high. Fifteen of the sixteen gates this
worker emits pass and the sixteenth (`refinement_ladder_is_a_usable_error_estimate`) abstains
by design; both closed-form gates pass, because the measured order is 1.1543, still inside
`convergence_order_tolerance`, the predicted residual is 1.854e-02, and the ceiling out there
is 1.413 -- so 1.927e-02 is one predicted residual and the gate is right by its own question.
NO GATE HERE CONSTRAINS THAT 1.927e-02 to better than 1.413. A reader who wants a bound on how
far the answer is from the closed form must read the published interval, which covers the
closed form by construction (half-width 8.935e-03, 9.825e-03 relative, against 1.546e-05 at the
defaults), or the secondary `closed_form_force_drop_ratio` itself, and not the gate list.

Two things do fire, and neither is a gate of this engine's: `src/lane.py` records the
recommended-range breach of `quasistatic_number_max` as a `warning` envelope gate, which
`contract.build_result` turns into escalation_required = True even though the verdict is
`supported` -- confirmed on that run. Invoking this worker directly on stdin bypasses
`lane.py` and therefore both, which is how the case was first found.

Four more holes, named rather than claimed closed:

  - The bar of `the_drive_rate_extrapolation_recovers_the_closed_form` still contains the
    reported value, and cannot be made not to with three rungs -- the coarser of the two
    Richardson estimates must use the first rung. So an error in the reported value alone
    still widens that one gate's bar. What stops it being read as a pass is the ladder-health
    abstention, not the bar: the same error moves the measured convergence order off 1, the
    gate reports `not_applicable`, and `contract.build_result` escalates. Measured: a +5e-02
    error in the reported ratio takes the order to a value outside the tolerance, and that
    gate abstains rather than passing. A pass from this gate on an UNHEALTHY ladder is
    impossible; a pass on a healthy ladder with a small error in the reported value alone is
    not something this gate rules out to better than the order measurement's own resolution.
  - `the_drive_rate_ladder_is_a_usable_error_estimate` (from `_wire`) is asked about the
    drive-rate ladder's FINEST rung, the v/4 integration, and not about the reported value.
    It therefore passes unchanged when the reported value alone is corrupted. That is the
    question its name asks and it is answered honestly, but a reader must not read it as a
    statement about the published number.
  - `the_peak_speed_drive_rate_extrapolation_recovers_the_closed_form`, added this round, has
    exactly the same unavoidable self-reference as its force-drop twin above, for the same
    three-rung reason, and is governed the same way -- by the ladder-health abstention rather
    than by its bar. Measured: the one-rung, two-rung and drive-rung peak-speed corruptions
    take that ladder's order to 9.2643 (x1.05 on the reported peak speed, alone or with the
    rung beside it), 3.2258 (x1.0006 on two rungs) and -8.1911 (the drive-rate ladder's v/2
    rung), and the gate abstains on all of them rather than passing. It is also blind by construction to an error proportional to q, since
    extrapolating to q = 0 removes such an error along with the residual -- measured, it
    passes at 1.4e-05 relative on a peak speed 33.4 % wrong -- which is what the coefficient
    ceiling is for.
  - `a_slip_event_terminated_in_a_re_stick` is emitted with a literal True on the success
    path. Its two failing emissions are real (a stick phase that never reaches the threshold,
    a slip that never re-sticks, a solve_ivp failure), but at the point where it is emitted
    True it verifies nothing beyond the fact that control reached there.

And TWO places where a gate of this engine's can fail on a CORRECT run, both worth a reader's
warning even though both err conservatively. An earlier version of this paragraph named only
the first.

  - at `solver_rtol` at or below about 1e-11 all three rtol rungs land inside
    double-precision noise, the force-drop ladder's last two steps stop being ordered
    (measured at solver_rtol = 1e-13: 1.33e-15 then 1.11e-14), and
    `the_tolerance_ladder_converged`'s monotonicity clause fails on an answer that is right to
    14 digits. The verdict is then `inconclusive` with escalation, so nothing wrong ships; the
    recommended minimum for that knob is 1e-9 for this reason.
  - at `drive_velocity_m_per_s` = 1e-15, the HARD minimum, all three rungs of the DRIVE-RATE
    ladder sit in round-off instead, and both order gates fail on a correct answer. Measured,
    everything else default: verdict `inconclusive`, escalation_required True,
    30 passed / 2 failed / 1 warning / 5 not_applicable, 0.66 s, with
    `the_quasistatic_residual_is_first_order_in_the_drive_rate` and
    `the_peak_speed_residual_is_first_order_in_the_drive_rate` both FAILED, the two drive-rate
    extrapolation gates and `agrees_with_the_quasistatic_closed_form` abstaining on the
    ladder-health condition, and the published value 0.9272339465035553 sitting
    1.9085749695921553e-13 relative from the closed form -- i.e. the answer is right to 12
    digits and the gates say `inconclusive`. Conservative and warned
    (`drive_velocity_m_per_s_within_recommended_range` fires; the recommended minimum is
    1e-9), so nothing wrong ships, but the new peak-speed order gate inherits the same
    documented failure mode as its force-drop twin and this is where it is documented.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _wire import (emit, gate, guard_main, not_established, read_params,   # noqa: E402
                   reference_gate, refinement_uncertainty, widen_to)

OBSERVABLE_NAME = "stick_slip_force_drop_ratio"

ENGINE_VERSION = ("from-scratch hybrid stick-slip integrator: analytic stick phase, "
                  "scipy.integrate.solve_ivp DOP853 slip phase with a terminal "
                  "zero-velocity event; no third-party dynamics or friction library")

# rtol rungs. The ladder is built DOWN from the caller's base by fixed decades so that the
# finest rung is the one the answer is reported at; atol rides at rtol/1000 because the
# nondimensional state is O(1) by construction of Delta and omega.
RTOL_LADDER_DECADES = (0.0, -3.0, -6.0)
ATOL_OVER_RTOL = 1.0e-3

# Slip window, in damped half-periods. A slip that has not ended after this many has not
# ended; 20 is 40x the exact answer of one.
SLIP_WINDOW_HALF_PERIODS = 20.0


def damping_factor(zeta: float) -> float:
    """D(zeta) = (1 + exp(-pi zeta / sqrt(1 - zeta^2))) / 2 -- see the module docstring.

    The mean of 1 and the half-period amplitude decay ratio, NOT the decay ratio: the
    tension undershoots the kinetic level by the decayed amplitude while it overshot it by
    the full one, and the drop is the sum of the two.
    """
    s = math.sqrt(1.0 - zeta * zeta)
    return 0.5 * (1.0 + math.exp(-math.pi * zeta / s))


def _refuse(gates, note, diagnostics=None):
    """A refusal is an ordinary successful answer carrying a named gate, not an error."""
    payload = {"slip_integrated": False, "refusal": note}
    payload.update(diagnostics or {})
    emit({
        "ok": True,
        "engine_version": ENGINE_VERSION,
        "observable": {
            "name": OBSERVABLE_NAME, "value": None, "unit": "-",
            "uncertainty": not_established(
                "no slip event was integrated, so there is no ladder to bound"),
        },
        "gates": gates,
        "diagnostics": payload,
    })


def _run_ladder(kappa, zeta, q, n_events, rtol, atol):
    """Integrate `n_events` stick-slip cycles on the nondimensional equation.

    Returns a dict per event. Stick is closed form; only slip is integrated.
    """
    import numpy as np
    from scipy.integrate import solve_ivp

    onset_stretch = kappa + 1.0
    s = math.sqrt(1.0 - zeta * zeta)
    t_window = SLIP_WINDOW_HALF_PERIODS * math.pi / s

    X = 0.0
    Dd = 0.0                      # driver position, in units of Delta
    tau = 0.0
    events = []

    def rhs(t, y):
        stretch = (Dd + q * t) - y[0]
        tension = stretch if stretch > 0.0 else 0.0
        accel = tension - kappa - 2.0 * zeta * y[1]
        # y[2] = work done by the spring, y[3] = viscous dissipation, both in k Delta^2.
        return [y[1], accel, tension * y[1], 2.0 * zeta * y[1] * y[1]]

    def restick(t, y):
        return y[1]

    restick.terminal = True
    restick.direction = -1.0

    for index in range(int(n_events)):
        # --- stick: the mass is fixed, the driver advances until the tension reaches mu_s N
        d_tau_stick = (onset_stretch + X - Dd) / q
        if not math.isfinite(d_tau_stick) or d_tau_stick < 0.0:
            return events, "the stick phase does not reach the static-friction threshold"
        tau += d_tau_stick
        Dd += q * d_tau_stick
        stretch_start = Dd - X
        tau_slip_start, x_slip_start = tau, X

        # --- slip
        sol = solve_ivp(rhs, [0.0, t_window], [X, 0.0, 0.0, 0.0], events=restick,
                        method="DOP853", rtol=rtol, atol=atol, dense_output=True)
        if not sol.success:
            return events, f"solve_ivp failed on slip event {index + 1}: {sol.message}"
        if len(sol.t_events[0]) == 0:
            return events, (f"slip event {index + 1} did not terminate within "
                            f"{SLIP_WINDOW_HALF_PERIODS:g} damped half-periods: the mass "
                            f"never came back to rest")
        t_end = float(sol.t_events[0][0])
        y_end = np.asarray(sol.y_events[0][0], dtype=float)
        X = float(y_end[0])
        Dd += q * t_end
        tau += t_end
        stretch_end = Dd - X

        # interior probes: peak speed and the smallest tension reached
        probe = np.linspace(0.0, t_end, 2001)
        traj = sol.sol(probe)
        speeds = np.asarray(traj[1], dtype=float)
        stretches = (Dd - q * (t_end - probe)) - np.asarray(traj[0], dtype=float)
        i_peak = int(np.argmax(speeds))
        # Parabolic refinement of the sampled maximum, so the reported peak is the
        # trajectory's and not the probe grid's.
        peak_speed = float(speeds[i_peak])
        peak_tau = float(probe[i_peak])
        if 0 < i_peak < speeds.size - 1:
            a, b, c3 = speeds[i_peak - 1], speeds[i_peak], speeds[i_peak + 1]
            denom = a - 2.0 * b + c3
            if denom != 0.0:
                shift = 0.5 * (a - c3) / denom
                if abs(shift) <= 1.0:
                    step = float(probe[1] - probe[0])
                    peak_tau = float(probe[i_peak]) + shift * step
                    refined = sol.sol(np.array([peak_tau]))
                    peak_speed = float(refined[1][0])

        work_spring = float(y_end[2])
        work_viscous = float(y_end[3])
        work_friction = kappa * (X - x_slip_start)
        kinetic_change = 0.5 * float(y_end[1]) ** 2

        events.append({
            "event": index + 1,
            "tension_at_onset": stretch_start,
            "tension_at_restick": stretch_end,
            "force_drop_ratio": (stretch_start - stretch_end) / stretch_start,
            "slip_distance": X - x_slip_start,
            "slip_duration_tau": t_end,
            "peak_speed": peak_speed,
            "peak_speed_tau": peak_tau,
            "min_tension_during_slip": float(np.min(stretches)),
            "stick_duration_tau": d_tau_stick,
            "cycle_start_tau": tau_slip_start - d_tau_stick,
            "work_spring": work_spring,
            "work_viscous": work_viscous,
            "work_friction": work_friction,
            "kinetic_change": kinetic_change,
            "energy_residual": work_spring - work_friction - work_viscous - kinetic_change,
            "solver_steps": int(sol.t.size),
        })
    return events, None


def body() -> None:                                   # noqa: C901 - one linear recipe
    p = read_params()

    m = float(p["mass_kg"])
    k = float(p["spring_stiffness_N_per_m"])
    load = float(p["normal_load_N"])
    mu_s = float(p["mu_static"])
    mu_k = float(p["mu_kinetic"])
    zeta = float(p["damping_ratio"])
    v = float(p["drive_velocity_m_per_s"])
    n_events = int(round(p["slip_events"]))
    base_rtol = float(p["solver_rtol"])
    q_max = float(p["quasistatic_number_max"])
    closed_form_tol = float(p["closed_form_tolerance_in_predicted_residuals"])
    energy_tol = float(p["energy_balance_tolerance"])
    peak_speed_tol = float(p["peak_speed_tolerance_in_predicted_residuals"])
    ladder_tol = float(p["tolerance_ladder_tolerance"])
    order_tol = float(p["convergence_order_tolerance"])
    extrapolation_tol = float(p["extrapolation_tolerance_in_predicted_residuals"])
    coefficient_max = float(p["quasistatic_residual_coefficient_max"])

    omega = math.sqrt(k / m)
    envelope = []

    # ------------------------------------------------------------------ envelope gates
    underdamped = zeta < 1.0
    envelope.append(gate(
        "the_oscillator_is_underdamped", "envelope", underdamped,
        f"damping ratio {zeta:.6g}; at zeta >= 1 the released mass creeps onto the kinetic "
        f"equilibrium and its velocity never returns to zero at finite time, so there is no "
        f"slip EVENT whose force drop could be measured and the closed form -- whose damped "
        f"period is pi/(omega sqrt(1 - zeta^2)) -- does not exist rather than merely losing "
        f"accuracy"))
    if not underdamped:
        _refuse(envelope, f"zeta = {zeta:.6g} is not underdamped, so there is no slip event",
                {"natural_frequency_rad_per_s": omega})
        return

    stick_slip_exists = mu_k < mu_s
    envelope.append(gate(
        "kinetic_friction_is_below_static", "envelope", stick_slip_exists,
        f"mu_k = {mu_k:.6g} against mu_s = {mu_s:.6g}; stick-slip requires mu_k < mu_s, and "
        f"at mu_k >= mu_s the closed-form drop 2(1 - mu_k/mu_s) D is zero or negative, which "
        f"is not a force drop -- the mass slides steadily and never re-sticks"))
    if not stick_slip_exists:
        _refuse(envelope,
                f"mu_k = {mu_k:.6g} >= mu_s = {mu_s:.6g}, so there is no stick-slip",
                {"natural_frequency_rad_per_s": omega})
        return

    s = math.sqrt(1.0 - zeta * zeta)
    decay = math.exp(-math.pi * zeta / s)           # half-period amplitude decay ratio
    D = damping_factor(zeta)
    r_closed = 2.0 * (1.0 - mu_k / mu_s) * D
    delta = (mu_s - mu_k) * load / k                # slip length scale, metres
    kappa = mu_k / (mu_s - mu_k)                    # equilibrium stretch, in Delta
    q = v / (delta * omega)                         # dimensionless drive rate
    slip_distance_closed = delta * (1.0 + decay)
    slip_duration_closed = math.pi / (omega * s)
    peak_speed_closed = delta * omega * math.exp(-zeta * math.acos(zeta) / s)
    peak_speed_closed_nd = peak_speed_closed / (delta * omega)
    # Driver advance during one slip, over the slip distance itself. Both are lengths, so
    # this is the dimensionless statement of "the driver barely moves while the mass slips".
    quasistatic_number = (v * slip_duration_closed) / slip_distance_closed

    in_tension = kappa > decay
    envelope.append(gate(
        "the_spring_stays_in_tension_until_the_mass_re_sticks", "envelope", in_tension,
        f"the closed-form tension at re-stick is (kappa - e^(-pi zeta/s)) k Delta with "
        f"kappa = mu_k/(mu_s - mu_k) = {kappa:.6g} and e^(-pi zeta/s) = {decay:.6g}, i.e. "
        f"{(kappa - decay) * k * delta:+.6g} N. The closed form assumes a bilateral spring; "
        f"this engine's spring is tension-only, so once that goes negative the integrated "
        f"trajectory stops obeying the formula it is being compared against and the run is "
        f"refused instead of scored"))

    quasi_static = quasistatic_number <= q_max
    envelope.append(gate(
        "the_drive_is_quasi_static", "envelope", quasi_static,
        f"Q = (driver advance during one slip)/(slip distance) = "
        f"{v:.6g} m/s x {slip_duration_closed:.6g} s / {slip_distance_closed:.6g} m = "
        f"{quasistatic_number:.6g}, against the declared ceiling {q_max:.6g}. Above it the "
        f"driver measurably reloads the spring while the mass is sliding, the drop is no "
        f"longer the closed-form drop, and the continuous-sliding branch that takes over is "
        f"not modelled here"))

    if not (in_tension and quasi_static):
        _refuse(envelope,
                ("the spring would go slack before re-stick" if not in_tension
                 else f"Q = {quasistatic_number:.6g} exceeds {q_max:.6g}; the drive is not "
                      f"quasi-static"),
                {"quasistatic_number": quasistatic_number,
                 "dimensionless_drive_rate": q,
                 "equilibrium_stretch_in_delta": kappa,
                 "half_period_decay_ratio": decay,
                 "closed_form_force_drop_ratio": r_closed,
                 "natural_frequency_rad_per_s": omega})
        return

    # ------------------------------------------------------------------ the tolerance ladder
    rungs, ratios, peak_speeds, labels, event_tables = [], [], [], [], []
    for decade in RTOL_LADDER_DECADES:
        rtol = base_rtol * (10.0 ** decade)
        atol = rtol * ATOL_OVER_RTOL
        events, failure = _run_ladder(kappa, zeta, q, n_events, rtol, atol)
        if failure is not None:
            gates = envelope + [gate("a_slip_event_terminated_in_a_re_stick", "numerical",
                                     False, failure)]
            _refuse(gates, failure,
                    {"quasistatic_number": quasistatic_number,
                     "closed_form_force_drop_ratio": r_closed,
                     "rtol_that_failed": rtol})
            return
        last = events[-1]
        rungs.append({"rtol": rtol, "atol": atol,
                      "force_drop_ratio": last["force_drop_ratio"],
                      "peak_speed": last["peak_speed"],
                      "solver_steps": last["solver_steps"],
                      "energy_residual": last["energy_residual"]})
        ratios.append(last["force_drop_ratio"])
        peak_speeds.append(last["peak_speed"])
        labels.append(f"solve_ivp DOP853 rtol={rtol:.3g} atol={atol:.3g}")
        event_tables.append(events)

    r = ratios[-1]
    finest_rtol = rungs[-1]["rtol"]

    # ------------------------------------------------- the drive-rate ladder toward q -> 0
    #
    # This exists because the TOLERANCE ladder cannot answer the question the reference gate
    # asks. The closed form is the exact solution of the FROZEN-DRIVER problem; the
    # integrator discretizes the moving-driver one, and no rtol refinement shrinks the
    # difference between those two problems. Confronted with the closed form, the tolerance
    # ladder therefore reports a gap of 7e+06 of its own half-widths at Q = 0.019 -- and it
    # is right to, which is why that gate is handed the closed form as an EXTERNAL benchmark
    # and the ladder below is what gets asked to bound the distance to it.
    #
    # Halving the drive rate twice at the finest tolerance gives a sequence whose limit IS
    # the closed form, so the observed convergence order is measured rather than asserted,
    # and Richardson extrapolation of it recovers the closed form to O(Q^2).
    drive_rungs, drive_ratios, drive_peak_speeds, drive_labels = [], [], [], []
    for divisor in (1.0, 2.0, 4.0):
        if divisor == 1.0:
            drive_ratios.append(r)
            drive_peak_speeds.append(event_tables[-1][-1]["peak_speed"])
            drive_rungs.append({"drive_velocity_m_per_s": v, "quasistatic_number":
                                quasistatic_number, "force_drop_ratio": r,
                                "peak_speed": event_tables[-1][-1]["peak_speed"]})
            drive_labels.append(f"drive velocity {v:.6g} m/s (Q = {quasistatic_number:.4g})")
            continue
        events, failure = _run_ladder(kappa, zeta, q / divisor, n_events,
                                      finest_rtol, finest_rtol * ATOL_OVER_RTOL)
        if failure is not None:
            gates = envelope + [gate("a_slip_event_terminated_in_a_re_stick", "numerical",
                                     False, f"at drive velocity {v / divisor:.6g} m/s: "
                                            f"{failure}")]
            _refuse(gates, failure, {"quasistatic_number": quasistatic_number,
                                     "closed_form_force_drop_ratio": r_closed})
            return
        drive_ratios.append(events[-1]["force_drop_ratio"])
        drive_peak_speeds.append(events[-1]["peak_speed"])
        drive_rungs.append({"drive_velocity_m_per_s": v / divisor,
                            "quasistatic_number": quasistatic_number / divisor,
                            "force_drop_ratio": events[-1]["force_drop_ratio"],
                            "peak_speed": events[-1]["peak_speed"]})
        drive_labels.append(f"drive velocity {v / divisor:.6g} m/s "
                            f"(Q = {quasistatic_number / divisor:.4g})")
    drive_unc = refinement_uncertainty(drive_ratios, drive_labels,
                                       "stick-slip force drop ratio at three drive rates",
                                       value=drive_ratios[-1])
    step_coarse = drive_ratios[1] - drive_ratios[0]
    step_fine = drive_ratios[2] - drive_ratios[1]
    if step_fine != 0.0 and (step_coarse / step_fine) > 0.0:
        observed_order = math.log(step_coarse / step_fine) / math.log(2.0)
    else:
        observed_order = float("nan")
    # Richardson for a first-order sequence: r(0) = r_fine + (r_fine - r_coarse)/(2^1 - 1).
    r_extrapolated = drive_ratios[2] + (drive_ratios[2] - drive_ratios[1])
    extrapolation_rel = abs(r_extrapolated - r_closed) / abs(r_closed)
    # A SECOND Richardson estimate, from the coarser pair. The two differ by the size of the
    # O(Q^2) term the extrapolation could not remove, which is the only honest bar for the
    # gate below: measured on this run, at this zeta and this friction ratio, rather than a
    # coefficient read off a sweep done at one operating point.
    r_extrapolated_coarse = drive_ratios[1] + (drive_ratios[1] - drive_ratios[0])
    extrapolation_predicted = (abs(r_extrapolated - r_extrapolated_coarse)
                               / abs(r_closed))
    # Likewise for the un-extrapolated comparison. For a first-order sequence under step
    # halving the remaining gap at rung n is C q / 2^n, so the gap at the FIRST rung -- the
    # one the engine reports -- is both 2 |r1 - r0| and 4 |r2 - r1|.
    #
    # The second form is used, and the difference is the whole point. `drive_ratios[0]` IS
    # the reported value, so the first form put the quantity under test inside its own bar:
    # an error in r alone propagated into the bar with it and cancelled. Measured, not
    # argued -- re-measured this round by reinstating the withdrawn form, corrupting only the
    # reported value by 4.67e-04 relative inflates that bar from 6.67e-05 to 1.801e-03, a
    # factor 27, and the closed-form gate abstains rather than failing.
    # `drive_ratios[1]` and `drive_ratios[2]` are separate integrations at v/2 and v/4 that
    # contain no part of the reported NUMBER, so an error injected into the reported value
    # alone cannot move this bar -- measured, it stays bit-identical at 6.668e-05 under both a
    # 4.67e-04 and a 5e-02 corruption of r. It does NOT follow that the bar cannot move with
    # the quantity under test, and an earlier version of this comment implied that it did: an
    # error injected INSIDE `_run_ladder` reaches these two rungs too, and then the bar moves
    # with the answer. Measured: force_drop_ratio x (1 + 30 q) takes this bar from 6.668e-05
    # to 9.966e-03. That is what the `residual_ceiling` below is for, and it is the only term
    # of the finished bar that no integration can move.
    predicted_residual = 4.0 * abs(drive_ratios[2] - drive_ratios[1]) / abs(r_closed)
    # The same prediction formed from the reported rung, kept as a DIAGNOSTIC only and used
    # by no gate. For a clean first-order sequence the two agree to O(q^2); a large
    # disagreement between them is the fingerprint of a reported value that is not this
    # ladder's own first rung, and that is exactly what the measured convergence order
    # reports as an order far from 1.
    predicted_residual_from_the_reported_rung = (
        2.0 * abs(drive_ratios[1] - drive_ratios[0]) / abs(r_closed))
    # Same change, same reason, for the interior quantity: drive_peak_speeds[0] is the peak
    # speed this record reports, so it is kept out of its own bar, and the normalisation is
    # the nondimensional closed-form peak speed rather than drive_peak_speeds[2] -- a rung
    # that is not the reported value but is still an output of the integration.
    peak_predicted_residual = (4.0 * abs(drive_peak_speeds[2] - drive_peak_speeds[1])
                               / peak_speed_closed_nd)
    # The peak speed's drive-rate ladder now gets the SAME two independent checks the force
    # drop's has had all along, and the asymmetry between them is why this is here. Until
    # this round nothing in the engine asked anything of this ladder, while
    # `peak_predicted_residual` -- the DOMINANT term of the peak-speed bar on every healthy
    # run -- is made of nothing else. Measured, before these two gates existed: multiplying
    # the peak speed by (1 + 1000 q) inside `_run_ladder`, which corrupts every rung of both
    # ladders by an amount first order in the drive rate, published a peak slip speed 33.4 %
    # away from its own closed-form secondary as `supported`, escalation_required False, all
    # 33 gates passing. What actually catches that is the coefficient ceiling below, not
    # these two gates -- an error proportional to q is by construction indistinguishable
    # from a first-order residual BY AN ORDER CHECK, and re-measured after they were added,
    # that mutation still passes both of them. They are here because the ladder they judge
    # is otherwise ungoverned, and they fail on the errors an order check can see: a
    # peak-speed error that is NOT first order in the drive rate, and a q -> 0 limit that is
    # not the closed form.
    peak_step_coarse = drive_peak_speeds[1] - drive_peak_speeds[0]
    peak_step_fine = drive_peak_speeds[2] - drive_peak_speeds[1]
    if peak_step_fine != 0.0 and (peak_step_coarse / peak_step_fine) > 0.0:
        peak_observed_order = math.log(peak_step_coarse / peak_step_fine) / math.log(2.0)
    else:
        peak_observed_order = float("nan")
    peak_extrapolated = drive_peak_speeds[2] + (drive_peak_speeds[2] - drive_peak_speeds[1])
    peak_extrapolation_rel = (abs(peak_extrapolated - peak_speed_closed_nd)
                              / peak_speed_closed_nd)
    peak_extrapolated_coarse = (drive_peak_speeds[1]
                                + (drive_peak_speeds[1] - drive_peak_speeds[0]))
    peak_extrapolation_predicted = (abs(peak_extrapolated - peak_extrapolated_coarse)
                                    / peak_speed_closed_nd)
    peak_ladder_order_healthy = (math.isfinite(peak_observed_order)
                                 and abs(peak_observed_order - 1.0) <= order_tol)

    finest = event_tables[-1][-1]
    all_ratios = [e["force_drop_ratio"] for e in event_tables[-1]]
    event_spread = max(all_ratios) - min(all_ratios)

    # Published from the TWO FINEST rungs; the coarsest is kept as the evidence that the
    # ladder is converging and is reported in diagnostics.tolerance_ladder.
    unc = refinement_uncertainty(ratios[-2:], labels[-2:],
                                 "stick-slip force drop ratio", value=r)
    ladder_half_width = unc["half_width"]
    widen_to(unc, r_closed)

    # ------------------------------------------------------------------ dimensional secondaries
    slip_distance = finest["slip_distance"] * delta
    slip_duration = finest["slip_duration_tau"] / omega
    peak_speed = finest["peak_speed"] * delta * omega
    stick_slip_period = ((finest["stick_duration_tau"] + finest["slip_duration_tau"])
                         / omega)
    force_drop_N = (finest["tension_at_onset"] - finest["tension_at_restick"]) * k * delta

    gap = abs(r - r_closed)
    rel_gap = gap / abs(r_closed)
    # First order in Q, measured: rel_gap / Q = 0.059 across three decades of drive speed.
    # The bar is therefore stated in units of Q and not as a fixed digit count, which would
    # either fail every honest fast run or pass every wrong slow one.
    ladder_step = abs(ratios[-1] - ratios[-2])
    coarse_step = abs(ratios[-2] - ratios[-3]) if len(ratios) >= 3 else float("inf")
    # ...but no bar may be tighter than what the integrator itself resolves, or an
    # arbitrarily slow drive would drive the bar below the solver floor and fail a correct
    # answer. The floor is MEASURED, not assumed -- and it is measured on rungs that do NOT
    # include the reported value. The first form of it, 10 x the published half-width over
    # |r|, did include it: `ladder_half_width` comes from refinement_uncertainty(ratios[-2:])
    # whose finest element IS r, so a 5e-02 error in r alone drove that floor from 1.44e-09
    # to 2.4e-01 -- wide enough to swallow the 5e-02 disagreement it was supposed to leave
    # exposed, which is how a hard failure was turned into a `not_applicable`. The floor is
    # therefore ten times the ladder's COARSER step, |r(rtol_1) - r(rtol_0)|, normalised on
    # the closed form: neither term is the reported value and neither is the value the gate
    # judges. On a converging ladder the coarser step is the larger of the two, so this floor
    # is the more conservative one -- 3.25e-08 at the defaults, against 1.44e-09 for the
    # withdrawn form and an honest bar of 6.67e-05, so it floors nothing on a healthy run.
    # And CAPPED at the declared `tolerance_ladder_tolerance`, because a floor taken from a
    # ladder rung can still be inflated by an error that carries two rungs with it.
    # Measured: corrupting the reported peak speed AND the rung beside it by 5 % leaves the
    # ladder's last step at 2.1e-11 -- so the convergence gate is silent -- while driving the
    # uncapped floor to 5.0e-01, and the record came out `supported` with a peak speed 5 %
    # wrong. Both ladder-convergence gates require their ladder's last step to be below
    # `tolerance_ladder_tolerance`, so that tolerance IS the resolution this record admits
    # to, and any floor wider than it describes no resolution limit at all -- it only widens
    # the bar.
    #
    # The cap was TEN times that tolerance until this round, and ten times was too loose to
    # be a cap: the recommended maximum of `tolerance_ladder_tolerance` is 1e-04, so a caller
    # who stays inside the recommended envelope could reach a ceiling of 1e-03 on a
    # self-inflated peak-speed floor, above the honest peak-speed bar of 6.53e-04, and walk a
    # two-rung error out through the gap. Measured, with the old ten-times cap: a two-rung
    # peak-speed error of 6e-04 relative at tolerance_ladder_tolerance = 1e-04 drove the
    # floor from 6.34e-07 to 1.0e-03, the bar from 6.53e-04 to 1.0e-03, and the record came
    # out `supported`, escalation_required False, all 33 gates passing and no
    # recommended-range warning; the same error at the default 1e-06 ends `contradicted`.
    # With the cap at one times the tolerance that escape window is closed -- re-measured
    # below in this docstring -- and nothing on a healthy run changes, because 10 x the
    # coarser step is 3.25e-08 and 6.34e-07 at the defaults against a cap of 1e-06.
    solver_floor_rel = (min(10.0 * coarse_step / abs(r_closed), ladder_tol)
                        if math.isfinite(coarse_step) else 0.0)
    # ------------------------------------------------- the one bar that is not an output
    #
    # Every bar above is measured from an integration, and three rounds of mutation have now
    # shown what that costs: an error that contaminates the ladder contaminates the bar built
    # from it, and the two move together. The two mutations that survived round 2 were both
    # of that shape -- a relative error proportional to q, injected into `_run_ladder`, which
    # is a perfectly first-order sequence and therefore invisible to every order check, every
    # Richardson check (extrapolating to q = 0 removes the bug with the residual) and every
    # ladder-step check, while inflating the predicted residual by exactly the factor it
    # inflates the answer.
    #
    # This is the ceiling that does not come from an integration at all. `quasistatic_number`
    # is built from the caller's drive velocity and two CLOSED-FORM lengths, so it contains no
    # output of `solve_ivp`; `coefficient_max` is a declared knob. The quasi-static residual
    # is first order in Q with a coefficient that is a function of zeta and mu_k/mu_s only,
    # and that coefficient is O(1) on every point measured: over the points swept this round --
    # a 96-point grid of zeta in 0 .. 0.95 against mu_k/mu_s in 0.5 .. 0.98, Q from 5.654e-06
    # to 0.5654, plus the study's 119 answered records -- it DID NOT EXCEED 0.3729 for the
    # force drop (zeta = 0.75, mu_k/mu_s = 0.98) or 0.674 for the peak speed. That is a list of
    # points and not a bound, which is why the ceiling is a loose factor and not a fit; an
    # earlier version of this comment said "does not exceed 0.359", which was both a blanket
    # claim and the wrong number. So a run whose gap to the closed form is many Q is not a slow
    # drive with a big residual; it is wrong. The two closed-form bars are therefore capped at
    # `coefficient_max` x Q, default 5, which leaves 13.4x and 7.4x headroom over the largest
    # coefficient measured and catches both surviving mutations (their coefficients measure
    # 17.63 for force_drop_ratio x (1 + 30 q) and 590.3 for peak_speed x (1 + 1000 q); an
    # earlier version of this parenthesis said "17.7 and 59", and 59.55 is the
    # coefficient-100 peak mutation, not the coefficient-1000 one named here) -- measured in
    # this docstring below. The FLOOR is applied after the cap, because at a very slow drive
    # C x Q falls below what the integrator resolves.
    residual_ceiling = coefficient_max * quasistatic_number
    closed_form_bar = max(min(closed_form_tol * predicted_residual, residual_ceiling),
                          solver_floor_rel)
    energy_scale = max(abs(finest["work_spring"]), 1e-300)
    energy_residual_rel = abs(finest["energy_residual"]) / energy_scale
    peak_speed_rel = abs(peak_speed - peak_speed_closed) / abs(peak_speed_closed)
    # The SAME defect, in the same shape, one line further down, and it survived the first
    # fix: this floor was 10 x |ps[-1] - ps[-2]| / |ps[-1]| and ps[-1] IS the reported peak
    # speed. Re-measured this round by reinstating that form: on the reported peak speed alone
    # at +5e-02 the floor goes from 2.01e-10 to 4.76e-01, a factor 2.4e+09, i.e. 9.5 times the
    # error it was bounding, and `peak_slip_speed_matches_the_closed_form` reports `passed` on
    # a peak speed 5 % wrong.
    # Both terms of the bar are now formed from rungs that are NOT the reported value: the
    # predicted residual from the drive-rate ladder's v/2 and v/4 rungs, and the floor from
    # the TOLERANCE ladder's coarser pair, ps[-2] and ps[-3]. Both are normalised on the
    # nondimensional closed-form peak speed -- which is `exp(-zeta acos(zeta)/s)`, analytic --
    # rather than on ps[-1], so the SCALE cannot move with the value. The two terms themselves
    # still can, because they are outputs of the integration; what bounds that is the
    # `ladder_tol` cap on the floor and the `residual_ceiling` cap on the predicted residual.
    peak_speed_step_on_closed = (abs(peak_speeds[-1] - peak_speeds[-2])
                                 / peak_speed_closed_nd)
    peak_speed_coarse_step_on_closed = (
        abs(peak_speeds[-2] - peak_speeds[-3]) / peak_speed_closed_nd
        if len(peak_speeds) >= 3 else 0.0)
    peak_speed_floor_rel = min(10.0 * peak_speed_coarse_step_on_closed, ladder_tol)
    peak_speed_bar = max(min(peak_speed_tol * peak_predicted_residual, residual_ceiling),
                         peak_speed_floor_rel)
    # Published as a diagnostic and used by no bar: the same last step normalised on the
    # reported peak speed, kept because a reader comparing it against the gated form above
    # sees immediately whether the reported value is the ladder's own finest rung.
    peak_speed_ladder_rel = (abs(peak_speeds[-1] - peak_speeds[-2])
                             / max(abs(peak_speeds[-1]), 1e-300))
    # And the missing gate. The force drop's tolerance ladder was gated by
    # `the_tolerance_ladder_converged`, which is what stopped the identical self-referential
    # floor on that side from leaking a wrong answer; the peak speed's ladder had no such
    # gate, so nothing anywhere in the engine constrained it. This is the two-line closure of
    # that asymmetry: the last step of the peak-speed ladder, measured against the closed
    # form, must be below the same declared `tolerance_ladder_tolerance`.
    #
    # Only that clause, deliberately. The force-drop gate also demands the last step be no
    # larger than the one before it, and that clause is NOT mirrored here because it fires on
    # healthy input: at solver_rtol = 1e-3 the peak-speed ladder's steps measure 1.97e-08
    # then 6.34e-08 -- non-monotone because the probe grid's own interpolation error does not
    # shrink with rtol -- on a run whose force-drop ladder is monotone and whose answer is
    # right. A gate that abstains or fires on a correct run is not a safeguard.
    peak_speed_ladder_converged = peak_speed_step_on_closed <= ladder_tol
    extrapolation_bar = max(extrapolation_tol * extrapolation_predicted, solver_floor_rel)
    peak_extrapolation_bar = max(extrapolation_tol * peak_extrapolation_predicted,
                                 peak_speed_floor_rel)

    # ---------------------------------------------------------- is the bar's ladder healthy?
    #
    # Both closed-form bars are measured on the drive-rate ladder, and a sequence that is not
    # converging at first order predicts nothing: the extrapolation bar in particular is the
    # difference between two Richardson estimates, one of which necessarily uses the reported
    # rung, and with three rungs there is no way to form a second estimate that does not. A
    # bar that elastic must not be allowed to print `passed` -- the run that exposed this
    # printed `passed` beside the words "an order of nan" in its own detail text.
    #
    # So these two gates may only PASS on a ladder whose measured order is 1 to within the
    # declared tolerance. On an unhealthy ladder they report `not_applicable`, which
    # `contract.build_result` turns into escalation_required = True, unless the gap exceeds
    # even the inflated bar -- in that case the disagreement is with the closed form itself,
    # which is independent of the ladder, and it is reported as the failure it is.
    ladder_order_healthy = (math.isfinite(observed_order)
                            and abs(observed_order - 1.0) <= order_tol)
    closed_form_agrees = rel_gap <= closed_form_bar
    extrapolation_agrees = extrapolation_rel <= extrapolation_bar
    # The note has to say which of the two branches actually ran, because `applicable` is
    # (healthy OR not agreeing): on an unhealthy ladder whose gap exceeds even the inflated
    # bar, the gate is emitted FAILED, not abstaining. An earlier version appended the
    # abstention text unconditionally, so a `failed` gate carried the sentence "THIS GATE DID
    # NOT RUN." Measured on the mutation that reaches that branch (r = ratios[-1] * 1.0005):
    # status `failed`, and the detail said it had not run. No shipped record of
    # `studies/stick_slip_connector_margin` ever contained that combination -- checked, 0 of
    # 129 -- but the path is reachable on a legal input at large Q.
    def ladder_health_note(agrees: bool) -> str:
        if ladder_order_healthy:
            return ""
        common = (
            f"The drive-rate ladder measured a convergence order of {observed_order:.6g} "
            f"against the expected 1 +/- {order_tol:.3g}, so it is not a first-order "
            f"sequence, it predicts no remaining gap, and a bar derived from it can be "
            f"arbitrarily wide; see "
            f"`the_quasistatic_residual_is_first_order_in_the_drive_rate`, which fails on the "
            f"same condition.")
        if agrees:
            return (f" THIS GATE DID NOT RUN. {common} No pass may be read from that bar, so "
                    f"the gate abstains. The gap above is still reported, and it is measured "
                    f"against the closed form, which does not come from the ladder.")
        return (f" THIS GATE DID RUN AND IT FAILED, on an unhealthy ladder. {common} The gate "
                f"is reported as a failure rather than an abstention because the gap above "
                f"exceeds even that inflated bar, and the gap is measured against the closed "
                f"form, which does not come from the ladder: whatever the ladder is doing, "
                f"the answer and the closed form disagree by more than the widest bar the "
                f"ladder could justify.")

    gates = envelope + [
        gate("a_slip_event_terminated_in_a_re_stick", "numerical", True,
             f"{n_events} slip event(s) each ended on a detected zero-velocity crossing; "
             f"the last took {finest['slip_duration_tau']:.6g} in units of 1/omega against "
             f"the closed-form pi/sqrt(1 - zeta^2) = {math.pi / s:.6g}, in "
             f"{finest['solver_steps']} accepted steps"),
        gate("agrees_with_the_quasistatic_closed_form", "physical",
             closed_form_agrees,
             f"measured r = {r:.10g} against the closed form "
             f"2(1 - mu_k/mu_s) D(zeta) = {r_closed:.10g} with D = {D:.10g}; gap "
             f"{gap:.4g}, relative {rel_gap:.4g}. The tolerance ladder moves the answer by "
             f"only {ladder_step:.3g}, so whatever this gap is, it is not solver error: "
             f"inside the bar below it is the residual of the quasi-static limit, and "
             f"outside it, it is a disagreement with the closed form. The bar is not a "
             f"tabulated "
             f"coefficient: the drive-rate ladder measured an order of "
             f"{observed_order:.6g} and therefore PREDICTS a remaining relative gap of "
             f"{predicted_residual:.4g} (four times the step between its two finest rungs, "
             f"which is the first-order estimate of the gap still standing at the reported "
             f"rung), so "
             f"the gate asks whether the closed form sits within "
             f"{closed_form_tol:.6g} x that, CAPPED at {coefficient_max:.6g} x Q = "
             f"{residual_ceiling:.4g} and then floored at ten times the tolerance ladder's "
             f"COARSER step over the closed form ({solver_floor_rel:.4g} -- the coarser pair "
             f"because the finest step, and the published half-width formed from it, contain "
             f"the reported value and would let an error in it widen its own floor, and that "
             f"floor itself capped at the declared ladder tolerance so that an error spanning "
             f"two rungs cannot widen it past that tolerance): bar "
             f"{closed_form_bar:.4g}. The cap is the only term here that is not an output of "
             f"an integration -- Q is the caller's drive velocity over two closed-form "
             f"lengths and {coefficient_max:.6g} is a declared knob -- so it is what bounds "
             f"how far this bar can be moved by an error that also moves the ladder it is "
             f"measured from. The observed gap is "
             f"{rel_gap / max(predicted_residual, 1e-300):.4g} predicted residuals, and "
             f"{rel_gap / quasistatic_number:.4g} Q -- on the points swept for this engine "
             f"that Q coefficient ran from 0.0590 at zeta = 0.05 to 0.2928 at zeta = 0.4, and "
             f"the largest value on the 96-point (zeta, mu_k/mu_s) grid was 0.3729 at "
             f"zeta = 0.75 with mu_k/mu_s = 0.98; that is a list of measured points and not a "
             f"bound over the envelope, which is "
             f"exactly why the bar is measured "
             f"here instead of stated in units of Q, and why the CAP above is a loose "
             f"order-of-magnitude ceiling on that coefficient and not a calibration of it. "
             f"The predicted residual is formed from "
             f"the ladder's SECOND and THIRD rungs (4 x their step), which are separate "
             f"integrations at v/2 and v/4: the reported value is deliberately not one of "
             f"the terms of its own bar." + ladder_health_note(closed_form_agrees),
             applicable=(ladder_order_healthy or not closed_form_agrees)),
        gate("peak_slip_speed_matches_the_closed_form", "physical",
             peak_speed_rel <= peak_speed_bar,
             f"peak slip speed {peak_speed:.10g} m/s against the closed-form "
             f"Delta omega exp(-zeta arccos(zeta)/sqrt(1 - zeta^2)) = "
             f"{peak_speed_closed:.10g} m/s, relative {peak_speed_rel:.4g} against a bar "
             f"of {peak_speed_tol:.6g} x the drive-rate ladder's own predicted residual for "
             f"this quantity ({peak_predicted_residual:.4g}, from that ladder's v/2 and v/4 "
             f"rungs), CAPPED at {coefficient_max:.6g} x Q = {residual_ceiling:.4g} and then "
             f"floored at ten times the TOLERANCE ladder's coarser step over the "
             f"closed form, itself capped at the declared ladder tolerance "
             f"({peak_speed_floor_rel:.4g}): bar {peak_speed_bar:.4g}. Neither "
             f"term contains the reported peak speed and both are normalised on the "
             f"nondimensional closed-form peak speed {peak_speed_closed_nd:.10g} -- the "
             f"withdrawn form, ten times the ladder's FINEST step over the reported value, "
             f"inflated 2.4e+09-fold under a 5 % error in that value and passed it. The two "
             f"terms are still OUTPUTS of the integration and an error that reaches the rungs "
             f"they are built from moves them with it; what bounds that movement is the cap, "
             f"which contains no integration output at all. Its "
             f"quasi-static residual is "
             f"about ten times the force drop's, which is why it needs its own predicted "
             f"bar and not the force drop's. This is an INTERIOR quantity: the drop ratio "
             f"only compares the two endpoints of the slip, and a trajectory with the right "
             f"endpoints and the wrong shape in between would pass that gate and fail this "
             f"one"),
        gate("the_peak_speed_tolerance_ladder_converged", "numerical",
             peak_speed_ladder_converged,
             f"the nondimensional peak slip speed moved "
             f"{abs(peak_speeds[-2] - peak_speeds[-3]):.3g} from rtol "
             f"{rungs[0]['rtol']:.3g} to {rungs[1]['rtol']:.3g} and "
             f"{abs(peak_speeds[-1] - peak_speeds[-2]):.3g} from there to "
             f"{rungs[2]['rtol']:.3g}; as a fraction of the nondimensional closed-form peak "
             f"speed {peak_speed_closed_nd:.6g} that last step is "
             f"{peak_speed_step_on_closed:.3g}, and it must be below the declared "
             f"{ladder_tol:.3g}. Without this gate NOTHING in this engine constrained the "
             f"peak-speed tolerance ladder, while the force drop's was constrained by "
             f"`the_tolerance_ladder_converged` -- and that asymmetry was what let a 5 % "
             f"error in the reported peak speed alone inflate its own bar past itself and "
             f"come out `supported`. The step is measured against the closed form and not "
             f"against the reported peak speed, so an error in the reported value cannot "
             f"scale this gate's own bar with it",
             ),
        gate("energy_balance_closes_over_one_slip_event", "physical",
             energy_residual_rel <= energy_tol,
             f"spring work {finest['work_spring']:.10g} = friction "
             f"{finest['work_friction']:.10g} + viscous {finest['work_viscous']:.10g} + "
             f"kinetic change {finest['kinetic_change']:.3g} (all in k Delta^2); residual "
             f"{finest['energy_residual']:.3g}, relative {energy_residual_rel:.3g} against "
             f"the declared {energy_tol:.3g}. Both work integrals are carried as states of "
             f"the same ODE, so this is the integrator auditing its own right-hand side"),
        gate("the_tolerance_ladder_converged", "numerical",
             ladder_step <= ladder_tol * abs(r) and ladder_step <= coarse_step,
             f"the ratio moved {coarse_step:.3g} from rtol {rungs[0]['rtol']:.3g} to "
             f"{rungs[1]['rtol']:.3g} and {ladder_step:.3g} from there to "
             f"{rungs[2]['rtol']:.3g}; the last step must be both below "
             f"{ladder_tol:.3g} x |r| = {ladder_tol * abs(r):.3g} and no larger than the "
             f"one before it, so a ladder that has stopped shrinking cannot be read as "
             f"converged"),
        reference_gate("refinement_ladder_is_a_usable_error_estimate", unc, r_closed,
                       "quasi-static stick-slip force drop ratio", value=r,
                       reference_kind="external_benchmark"),
        gate("the_quasistatic_residual_is_first_order_in_the_drive_rate", "numerical",
             math.isfinite(observed_order)
             and abs(observed_order - 1.0) <= order_tol,
             f"halving the drive rate twice moved the ratio by {step_coarse:.6g} then "
             f"{step_fine:.6g}, an observed convergence order of {observed_order:.6g} "
             f"against the expected 1 and a declared tolerance of {order_tol:.3g}. This is "
             f"what licenses every bar in this record being stated in units of Q: the order "
             f"is measured on the run in hand, not carried over from the docstring's table"),
        gate("the_drive_rate_extrapolation_recovers_the_closed_form", "physical",
             extrapolation_agrees,
             f"Richardson extrapolation of the drive-rate ladder to q = 0 gives "
             f"{r_extrapolated:.12g} against the closed form {r_closed:.12g}, relative "
             f"{extrapolation_rel:.4g}. Removing the first-order term leaves O(Q^2), so "
             f"this is a far tighter confrontation with the exact closed form than the "
             f"un-extrapolated gate above, and it is the one that would catch a closed form "
             f"right to first order and wrong beyond it. The bar is again measured: the "
             f"coarser pair of the same ladder extrapolates to "
             f"{r_extrapolated_coarse:.12g}, and the two Richardson estimates differ by "
             f"{extrapolation_predicted:.4g} relative, which on a first-order ladder is the "
             f"size of the O(Q^2) term neither removed; the gate allows {extrapolation_tol:.6g} x that, floored, so "
             f"{extrapolation_bar:.4g}. That coarser estimate unavoidably contains the "
             f"reported rung -- three rungs give no second Richardson estimate that does "
             f"not -- so this bar, unlike the un-extrapolated one, can still be inflated by "
             f"an error in the reported value alone; the ladder-health condition below is "
             f"what stops that being read as a pass."
             + ladder_health_note(extrapolation_agrees),
             applicable=(ladder_order_healthy or not extrapolation_agrees)),
        gate("the_peak_speed_residual_is_first_order_in_the_drive_rate", "numerical",
             peak_ladder_order_healthy,
             f"halving the drive rate twice moved the NONDIMENSIONAL peak slip speed by "
             f"{peak_step_coarse:.6g} then {peak_step_fine:.6g}, an observed convergence "
             f"order of {peak_observed_order:.6g} against the expected 1 and a declared "
             f"tolerance of {order_tol:.3g}. This is the counterpart the force drop has had "
             f"since the first round and the peak speed did not: `peak_predicted_residual` "
             f"({peak_predicted_residual:.4g}) is the dominant term of "
             f"`peak_slip_speed_matches_the_closed_form`'s bar on every healthy run, it is "
             f"made of this ladder and nothing else, and until this round no gate anywhere in "
             f"this engine asked whether this ladder was converging at all. Read its limits: "
             f"an order check cannot see an error that is itself first order in the drive "
             f"rate, because such an error IS a first-order sequence -- measured, a peak "
             f"speed multiplied by (1 + 1000 q) inside the integrator passes this gate with "
             f"an order of 1.000. What catches that is the {coefficient_max:.6g} x Q cap on "
             f"the bar, not this gate"),
        gate("the_peak_speed_drive_rate_extrapolation_recovers_the_closed_form", "physical",
             peak_extrapolation_rel <= peak_extrapolation_bar,
             f"Richardson extrapolation of the peak-speed drive-rate ladder to q = 0 gives "
             f"{peak_extrapolated:.12g} against the nondimensional closed form "
             f"{peak_speed_closed_nd:.12g}, relative {peak_extrapolation_rel:.4g}. The "
             f"coarser pair of the same ladder extrapolates to "
             f"{peak_extrapolated_coarse:.12g} and the two estimates differ by "
             f"{peak_extrapolation_predicted:.4g} relative, which on a first-order ladder is "
             f"the size of the O(Q^2) term neither removed; the gate allows "
             f"{extrapolation_tol:.6g} x that, floored: {peak_extrapolation_bar:.4g}. Like "
             f"its force-drop twin this bar's coarser estimate unavoidably contains the "
             f"reported rung, so an error in the reported peak speed alone widens it, and "
             f"like its twin it may only pass on a ladder whose measured order is 1: "
             f"otherwise it abstains and `contract.build_result` escalates. Read its limits "
             f"too: extrapolating to q = 0 REMOVES an error proportional to q along with the "
             f"residual, so this gate cannot see one -- measured, it passes at 1.4e-05 on a "
             f"peak speed 33.4 % wrong from a (1 + 1000 q) corruption"
             + ("" if peak_ladder_order_healthy else
                (f" THIS GATE DID NOT RUN. The peak-speed drive-rate ladder measured a "
                 f"convergence order of {peak_observed_order:.6g} against the expected "
                 f"1 +/- {order_tol:.3g}, and a sequence that is not first order predicts "
                 f"neither a remaining gap nor the size of the term the extrapolation left "
                 f"behind, so no pass may be read from a bar derived from it."
                 if peak_extrapolation_rel <= peak_extrapolation_bar else
                 f" THIS GATE DID RUN AND IT FAILED, on an unhealthy ladder. The peak-speed "
                 f"drive-rate ladder measured a convergence order of "
                 f"{peak_observed_order:.6g} against the expected 1 +/- {order_tol:.3g}, so "
                 f"the bar above is as wide as that ladder can justify and no wider; the gap "
                 f"exceeds it anyway, and the gap is measured against the analytic "
                 f"nondimensional closed-form peak speed, which does not come from the "
                 f"ladder.")),
             applicable=(peak_ladder_order_healthy
                         or not (peak_extrapolation_rel <= peak_extrapolation_bar))),
        reference_gate("the_drive_rate_ladder_is_a_usable_error_estimate", drive_unc,
                       r_closed, "quasi-static stick-slip force drop ratio",
                       value=drive_ratios[-1]),
    ]

    emit({
        "ok": True,
        "engine_version": ENGINE_VERSION,
        "observable": {
            "name": OBSERVABLE_NAME,
            "value": r,
            "unit": "-",
            "uncertainty": unc,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "closed_form_force_drop_ratio", "value": r_closed, "unit": "-"},
                {"name": "quasistatic_damping_factor", "value": D, "unit": "-"},
                {"name": "half_period_amplitude_decay_ratio", "value": decay, "unit": "-"},
                {"name": "quasistatic_number", "value": quasistatic_number, "unit": "-"},
                {"name": "dimensionless_drive_rate", "value": q, "unit": "-"},
                {"name": "force_drop_N", "value": force_drop_N, "unit": "N"},
                {"name": "slip_distance_m", "value": slip_distance, "unit": "m"},
                {"name": "closed_form_slip_distance_m", "value": slip_distance_closed,
                 "unit": "m"},
                {"name": "slip_duration_s", "value": slip_duration, "unit": "s"},
                {"name": "closed_form_slip_duration_s", "value": slip_duration_closed,
                 "unit": "s"},
                {"name": "peak_slip_speed_m_per_s", "value": peak_speed, "unit": "m/s"},
                {"name": "closed_form_peak_slip_speed_m_per_s",
                 "value": peak_speed_closed, "unit": "m/s"},
                {"name": "stick_slip_period_s", "value": stick_slip_period, "unit": "s"},
                {"name": "natural_frequency_Hz", "value": omega / (2.0 * math.pi),
                 "unit": "Hz"},
                {"name": "slip_length_scale_m", "value": delta, "unit": "m"},
                {"name": "relative_energy_balance_residual", "value": energy_residual_rel,
                 "unit": "-"},
                # Diagnostic only, normalised on the reported peak speed. The GATED form
                # is the next one, normalised on the closed form.
                {"name": "peak_speed_tolerance_ladder_step", "value": peak_speed_ladder_rel,
                 "unit": "-"},
                {"name": "peak_speed_tolerance_ladder_step_over_the_closed_form",
                 "value": peak_speed_step_on_closed, "unit": "-"},
                {"name": "peak_speed_tolerance_ladder_coarser_step_over_the_closed_form",
                 "value": peak_speed_coarse_step_on_closed, "unit": "-"},
                {"name": "closed_form_bar_solver_floor_relative",
                 "value": solver_floor_rel, "unit": "-"},
                {"name": "peak_speed_bar_solver_floor_relative",
                 "value": peak_speed_floor_rel, "unit": "-"},
                {"name": "drive_rate_extrapolated_force_drop_ratio",
                 "value": r_extrapolated, "unit": "-"},
                {"name": "observed_convergence_order_in_drive_rate",
                 "value": observed_order, "unit": "-"},
                {"name": "ladder_predicted_relative_residual",
                 "value": predicted_residual, "unit": "-"},
                # Not used by any gate. It is the same prediction formed from the reported
                # rung; it should agree with the one above to O(q^2), and a gross
                # disagreement means the reported value is not this ladder's first rung.
                {"name": "ladder_predicted_relative_residual_from_the_reported_rung",
                 "value": predicted_residual_from_the_reported_rung, "unit": "-"},
                {"name": "ladder_predicted_relative_residual_after_extrapolation",
                 "value": extrapolation_predicted, "unit": "-"},
                {"name": "peak_speed_ladder_predicted_relative_residual",
                 "value": peak_predicted_residual, "unit": "-"},
                {"name": "peak_speed_observed_convergence_order_in_drive_rate",
                 "value": peak_observed_order, "unit": "-"},
                {"name": "drive_rate_extrapolated_nondimensional_peak_speed",
                 "value": peak_extrapolated, "unit": "-"},
                {"name": "nondimensional_closed_form_peak_speed",
                 "value": peak_speed_closed_nd, "unit": "-"},
                # The ONE term of either closed-form bar that is not an output of an
                # integration: `coefficient_max` x Q, with Q built from the caller's drive
                # velocity and two closed-form lengths. It is what bounds how far an error
                # that also contaminates the ladders can widen the bar that judges it.
                {"name": "closed_form_bar_residual_coefficient_ceiling",
                 "value": residual_ceiling, "unit": "-"},
                {"name": "closed_form_bar_relative", "value": closed_form_bar, "unit": "-"},
                {"name": "peak_speed_bar_relative", "value": peak_speed_bar, "unit": "-"},
            ],
            "tolerance_ladder": rungs,
            "drive_rate_ladder": drive_rungs,
            "drive_rate_ladder_interval": drive_unc,
            "ladder_half_width_before_widening": ladder_half_width,
            "drive_rate_ladder_order_is_healthy": ladder_order_healthy,
            "peak_speed_drive_rate_ladder_order_is_healthy": peak_ladder_order_healthy,
            "slip_events_at_the_finest_tolerance": event_tables[-1],
            # NOT a gate: every slip begins at X' = 0 and stretch kappa + 1 by the
            # definition of the onset, so successive events are the identical dynamics and
            # no admissible input makes this spread nonzero beyond solver noise.
            "event_to_event_ratio_spread": event_spread,
            "equilibrium_stretch_in_delta": kappa,
            "min_tension_during_slip_in_k_delta": finest["min_tension_during_slip"],
            "solver": ("analytic stick phase; scipy.integrate.solve_ivp DOP853 slip phase "
                       "with a terminal direction=-1 zero-velocity event, work integrals "
                       "carried as ODE states"),
        },
    })


if __name__ == "__main__":
    guard_main(body)
