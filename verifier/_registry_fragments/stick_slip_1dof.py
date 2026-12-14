#!/usr/bin/env python3
"""Registry fragment for `stick_slip_1dof`.

`ENTRY` is the dict that belongs in `src/engines.py`'s `ENGINES` under the key
"stick_slip_1dof". Nothing else in the lane changes; see `SHARED_FILE_EDITS`.
"""

from __future__ import annotations

import os
from pathlib import Path

# Same two anchors src/engines.py uses, so this fragment resolves identically whether it is
# imported on its own or pasted into that file.
LANE = Path(__file__).resolve().parents[1]
WORKSPACES = Path(
    os.environ.get("PHYSROUTE_WORKSPACES_ROOT", str(LANE.parent))
).expanduser().resolve()
WORKERS = LANE / "workers"


ENTRY = {
    "title": "Coulomb stick-slip of a 1-DOF oscillator: the fractional force drop per slip "
             "event against its quasi-static closed form",
    "domain": "contact_dynamics",
    "interpreter": str(LANE / ".venv-lane" / "bin" / "python"),
    "worker": str(WORKERS / "stick_slip_1dof.py"),
    "library": "none; from-scratch hybrid stick-slip integrator on scipy.integrate.solve_ivp",
    "scope": (
        "A single mass on a tension-only linear spring, driven at constant velocity against "
        "a surface with a Coulomb friction law of two constant coefficients, with linear "
        "viscous damping to ground. The alternating stick and slip phases are integrated as "
        "a hybrid system -- the stick phase in closed form, the slip phase with DOP853 and a "
        "terminal zero-velocity event -- on the nondimensional equation "
        "X'' = max(0, D - X) - mu_k/(mu_s - mu_k) - 2 zeta X', and the fractional tension "
        "drop across one slip is compared against the quasi-static closed form "
        "r = 2 (1 - mu_k/mu_s) D(zeta) with D(zeta) = (1 + exp(-pi zeta/sqrt(1 - zeta^2)))/2, "
        "which the worker's docstring derives from the damped-oscillator solution rather "
        "than quoting. Measured against that closed form at the defaults: 0.9272030299 "
        "against 0.9272339465, 3.33e-05 relative, the whole of which is the residual of the "
        "quasi-static limit and not solver error. A second ladder in the drive rate itself "
        "measures that residual's convergence order at 1.0003 and Richardson-extrapolates to "
        "q = 0, recovering the closed form to 1.18e-09 relative. The published interval is "
        "that ladder widened onto the closed form and is therefore ONE-SIDED: low is the "
        "integrated value, high is the closed form, so it must be read as low/high and not "
        "as value +/- half_width."
    ),
    "exclusions": [
        "One degree of freedom and one contact. A reader looking for the frictional "
        "instability of a structure -- squeal, mode coupling, flutter of a brake or a bowed "
        "string -- will not find it here: those need at least two coupled modes and this "
        "engine has one coordinate.",
        "A two-coefficient Coulomb law only. There is no rate-and-state friction, no "
        "velocity-weakening branch, no Stribeck curve, no dwell-time dependence of mu_s and "
        "no contact compliance. Stick-slip in this engine comes from mu_s > mu_k alone, so "
        "it cannot be asked whether an experiment's instability is instead rate-dependent.",
        "Linear spring and linear viscous damping. The spring is tension-only, which is the "
        "one nonlinearity present, and a run in which it would go slack before the mass "
        "re-sticks is refused rather than answered, because the closed form it is scored "
        "against assumes a bilateral spring.",
        "Quasi-static drive only. The continuous-sliding branch that takes over at high "
        "drive velocity, and the Hopf-like transition into it, are outside this engine; a "
        "drive fast enough to matter is refused against a dimensionless criterion and not "
        "silently extrapolated.",
        "No gate in this engine constrains the absolute distance between the answer and the "
        "closed form to better than quasistatic_residual_coefficient_max x Q, which is "
        "2.827e-03 at the defaults -- 85 times the honest 3.334e-05 residual. That ceiling is "
        "new this round and it replaces an unbounded hole: every closed-form bar's measured "
        "term comes from the drive-rate ladder, whose steps scale with Q, so before the "
        "ceiling an error PROPORTIONAL TO q inflated the bar by exactly the factor it inflated "
        "the answer and nothing caught it. Measured, on the current file with the ceiling "
        "removed: force_drop_ratio x (1 + 30 q) publishes 0.9364750602 against 0.9272339465, "
        "9.966e-03 relative, `supported`, escalation_required False, 36 passed / 0 failed, "
        "hash verifying, bar self-inflated 6.668e-05 -> 1.993e-02. With the ceiling it ends "
        "`contradicted`. What the ceiling still admits, re-measured this round: an error "
        "proportional to q survives to coefficient 8 on the force drop "
        "(2.633234955519721e-03 relative, 4.657 Q; coefficient 7 also survives at "
        "2.299912736452144e-03, 4.068 Q) and to coefficient 7 on the peak speed "
        "(2.660519602411808e-03, 4.706 Q; coefficient 6 also survives at 2.32707746087465e-03, "
        "4.116 Q), and ends `contradicted` from 9 (2.9665571745872985e-03, 5.247 Q) and 8 "
        "(2.993961743948841e-03, 5.295 Q) respectively. AND THAT WINDOW IS LINEAR IN A DECLARED "
        "KNOB, which is this engine's fourth instance of one defect class and is named here "
        "rather than claimed closed. Every figure above is the window at the DEFAULT "
        "quasistatic_residual_coefficient_max = 5. Until this round its RECOMMENDED range ran "
        "2.0 .. 20.0, so a caller who never left the recommended envelope could widen both "
        "closed-form bars by a factor 4 over the default with no warning and no escalation. "
        "Measured before the change: peak_speed -> peak_speed * (1 + 30 q) inside the "
        "integrator with quasistatic_residual_coefficient_max = 20.0 and everything else "
        "default, through lane.run_one -- verdict `supported`, escalation_required False, "
        "36 passed / 0 failed / 0 warning / 2 not_applicable, result_sha256 verifying, NO "
        "recommended-range warning anywhere, peak_speed_bar_relative held at exactly 20 Q = "
        "1.1307923006737261e-02 (4.0 times the default's 2.8269807516843153e-03), and "
        "peak_slip_speed_m_per_s published as 0.028087933837154088 against its own closed-form "
        "secondary 0.027800760629838574 -- 1.0329688857767815e-02 relative, 31.65 times the "
        "honest 3.264107221417673e-04 peak residual. The RECOMMENDED maximum is therefore now "
        "5.0, the unchanged default, so no caller inside the recommended envelope can widen "
        "either bar at all: measured after the change, that same mutation at 20.0 is "
        "`contradicted`, 35 passed / 1 failed / 1 warning / 2 not_applicable, "
        "escalation_required True, with "
        "quasistatic_residual_coefficient_max_within_recommended_range reporting `warning`; at "
        "7.0 `contradicted` with the bar at 3.957773052358042e-03; at 5.0 `contradicted` with "
        "the bar at 2.8269807516843153e-03. THE HOLE IS NOT CLOSED, ONLY MOVED OUTSIDE THE "
        "RECOMMENDED ENVELOPE: the hard range is still 1e-03 .. 1e+09, a caller who declares "
        "20.0 still gets the 1.1308e-02 bar and still ships that peak speed 1.0330e-02 wrong "
        "as `supported`, and what they now get instead of silence is a `warning` gate and "
        "escalation_required True -- a flag, not a refusal. The admitted relative error is "
        "exactly quasistatic_residual_coefficient_max x Q on either quantity, without limit, "
        "and no gate in this engine bounds it. "
        "For the PRIMARY observable the published interval brackets what "
        "the gate admits, because widen_to puts the closed form at one end of it: at the "
        "surviving coefficient-8 force drop the record publishes 0.9296755713432555 with "
        "interval [0.9272339465033783, 0.9296755716111628], half-width "
        "1.2208125538922254e-03. For the PEAK "
        "SPEED it does not -- a secondary carries no interval in this contract, so nothing in "
        "the record brackets a peak speed up to 2.8e-03 wrong at the default and up to "
        "quasistatic_residual_coefficient_max x Q above it; what a reader has instead is the "
        "secondaries peak_slip_speed_m_per_s, closed_form_peak_slip_speed_m_per_s, "
        "drive_rate_extrapolated_nondimensional_peak_speed and "
        "nondimensional_closed_form_peak_speed, plus peak_speed_bar_relative, which says what "
        "the gate actually allowed. Raising quasistatic_number_max widens the ceiling with "
        "everything else: measured at drive_velocity = 5e-3 m/s with quasistatic_number_max "
        "raised to 1.0 (Q = 0.2827) the answer is 0.9093648601441426 against 0.9272339465033783, "
        "1.927e-02 relative -- 578 times the default run's 3.334e-05 -- the peak slip speed is "
        "17.71 % high, the ceiling out there is 1.413, and fifteen of the sixteen gates this "
        "worker emits pass while the sixteenth "
        "(refinement_ladder_is_a_usable_error_estimate) abstains by design: the measured order "
        "is 1.1543 and the predicted residual 1.854e-02, so the gap really is one predicted "
        "residual. It is NOT true, and an earlier version of this text said it was, that the "
        "consistency question and the accuracy question coincide while Q is small; at the "
        "default Q = 5.654e-04 the gate admits 2.827e-03 and the answer is 3.334e-05 from the "
        "limit. What bounds that 1.927e-02 in the record is the published interval, which "
        "covers the closed form by construction (half-width 9.825e-03 relative there against "
        "1.546e-05 at the defaults), plus lane.py's recommended-range `warning` on "
        "quasistatic_number_max, which promotes escalation_required to True while the verdict "
        "stays `supported`. A reader who needs an absolute accuracy claim at large Q must read "
        "the interval and the closed-form secondary, not the gate list.",
        "Four further things no gate here constrains, named rather than implied. (1) The bar "
        "of `the_drive_rate_extrapolation_recovers_the_closed_form` still contains the "
        "reported value and cannot be made not to with three rungs -- the coarser Richardson "
        "estimate must use the first rung -- so an error in the reported value alone still "
        "widens that one bar. What stops that being read as a pass is not the bar but the "
        "ladder-health abstention: the same error moves the measured convergence order off 1 "
        "and the gate reports `not_applicable`, which escalates. Measured: a 5e-02 error in "
        "the reported ratio takes the order to non-finite and the gate abstains. (2) "
        "`the_drive_rate_ladder_is_a_usable_error_estimate` is asked about the drive-rate "
        "ladder's v/4 rung, not about the published value, and passes unchanged when the "
        "published value alone is corrupted; it answers the question its name asks and is "
        "not a statement about the reported number. (3) "
        "`the_peak_speed_drive_rate_extrapolation_recovers_the_closed_form`, added this round, "
        "has the same unavoidable self-reference as (1) for the same three-rung reason and is "
        "governed the same way, by the ladder-health abstention and not by its bar -- measured, "
        "the one-rung, two-rung and drive-rung peak-speed corruptions take that ladder's order "
        "to 9.2643 (a x1.05 error on the reported peak speed, alone or with the rung beside "
        "it), 3.2258 (the same at x1.0006 on two rungs) and -8.1911 (the drive-rate ladder's "
        "v/2 rung) and the gate abstains on all of them. It is also blind by "
        "construction to an error proportional to q, since extrapolating to q = 0 removes such "
        "an error with the residual: measured, it passes at 1.4e-05 relative on a peak speed "
        "33.4 % wrong, which is what quasistatic_residual_coefficient_max is for. (4) "
        "`a_slip_event_terminated_in_a_re_stick` is emitted with a literal True on the "
        "success path -- its three failing emissions are real, but where it is emitted True "
        "it records only that control reached there. And two places where a gate here CAN "
        "fail on a CORRECT run, both conservative and both warned: solver_rtol at or below "
        "about 1e-11, where all three rtol rungs land in double-precision noise and "
        "the_tolerance_ladder_converged's monotonicity clause fails on an answer right to 14 "
        "digits (measured at 1e-13: steps 1.33e-15 then 1.11e-14, verdict `inconclusive` with "
        "escalation); and drive_velocity_m_per_s at the hard minimum 1e-15, where all three "
        "rungs of the DRIVE-RATE ladder sit in round-off and BOTH order gates fail on a "
        "correct answer (measured, everything else default: verdict `inconclusive`, "
        "escalation_required True, 30 passed / 2 failed / 1 warning / 5 not_applicable, value "
        "0.9272339465035553, which is 1.9086e-13 relative from the closed form). The second "
        "was not named until this round, and the new peak-speed order gate inherits it.",
        "Underdamped only. At zeta >= 1 there is no slip EVENT -- the released mass creeps "
        "onto the kinetic equilibrium and its velocity never returns to zero at finite time "
        "-- so the observable does not exist rather than being inaccurate.",
        "Dry friction with constant normal load. No lubrication, no wear, no thermal "
        "softening of the interface, no normal-load modulation and no out-of-plane motion.",
        "Deterministic and single-event. The observable is one slip's force drop, not a "
        "distribution over a heterogeneous interface, and nothing here is stochastic: there "
        "is no asperity statistics and no Gutenberg-Richter-style event-size spread.",
        "This engine carries no elasticity field. It is a lumped oscillator; "
        "`skfem_elasticity` holds the continuum side and has no mass matrix, so neither of "
        "them answers a frictional-contact continuum question.",
    ],
    "params": {
        "mass_kg": ("kg", 1.0, 1e-12, 1e9, 1e-6, 1e4, "sliding mass; enters the answer only through the dimensionless drive rate v/(Delta omega) with omega = sqrt(k/m)"),
        "spring_stiffness_N_per_m": ("N/m", 100.0, 1e-9, 1e15, 1e-2, 1e9, "drive-spring stiffness, tension-only"),
        "normal_load_N": ("N", 1.0, 1e-12, 1e12, 1e-6, 1e6, "constant normal load pressing the mass onto the surface"),
        "mu_static": ("-", 0.6, 1e-9, 10.0, 0.05, 2.0, "static friction coefficient; the tension at slip onset is mu_s times the normal load"),
        "mu_kinetic": ("-", 0.3, 0.0, 10.0, 0.0, 2.0, "kinetic friction coefficient; mu_k >= mu_s is admitted by the hard bounds on purpose so the run reaches the envelope gate that names the refusal rather than being rejected as a bad number"),
        "damping_ratio": ("-", 0.05, 0.0, 10.0, 1e-4, 0.5, "viscous damping ratio zeta, so c = 2 zeta sqrt(k m); zeta >= 1 is admitted by the hard bounds so the overdamped refusal is a named envelope gate and not a bounds rejection"),
        "drive_velocity_m_per_s": ("m/s", 1.0e-5, 1e-15, 1e3, 1e-9, 1e-2, "constant driver velocity; the quasi-static limit is v -> 0 and the residual is first order in it, measured at 0.0590 Q over four decades (0.0607, 0.0591, 0.0590, 0.0590 at v = 1e-3, 1e-4, 1e-5, 1e-6). At the HARD minimum 1e-15 all three rungs of the drive-rate ladder sit in round-off and BOTH order gates fail on a correct answer: measured, everything else default, verdict `inconclusive`, escalation_required True, 30 passed / 2 failed / 1 warning / 5 not_applicable, 0.66 s, value 0.9272339465035553, which is 1.9086e-13 relative from the closed form -- right to 12 digits and reported as inconclusive. Conservative and warned, not a leak, and the reason the recommended minimum is 1e-9"),
        "slip_events": ("-", 3, 1, 200, 1, 20, "stick-slip cycles to integrate; the observable is the LAST one's drop and the spread across them is published as a diagnostic, because every onset state is identical by construction and no input makes that spread nonzero"),
        "solver_rtol": ("-", 1.0e-6, 1e-13, 1e-3, 1e-9, 1e-4, "coarsest rung of the solve_ivp tolerance ladder; the other two are this divided by 1e3 and 1e6, and the published interval is built from the two finest"),
        "quasistatic_number_max": ("-", 0.02, 1e-9, 1.0, 1e-4, 0.05, "ceiling on Q = (driver advance during one slip)/(slip distance); above it the driver reloads the spring appreciably mid-slip and the run is refused as not quasi-static. The hard max is 1.0 and the recommended max 0.05 on purpose: nothing becomes undefined at Q = 0.1, the answer merely stops being the quasi-static one, and every closed-form bar in this engine scales with Q, so raising this knob widens the bars along with the error it admits -- at Q = 0.283 the answer is 1.93e-02 from the closed form with all gates passing. See the matching exclusion; that is a documented hole, not a guarded one"),
        "closed_form_tolerance_in_predicted_residuals": ("-", 2.0, 1.01, 1e4, 1.2, 10.0, "admissible gap to the closed form, in units of the remaining residual the drive-rate ladder itself PREDICTS at the reported rung (four times the step between its SECOND and THIRD rungs, for the first-order convergence it measures -- the algebraically equal form 2 x its first step was withdrawn because the reported value is one of that difference's two terms, so an error in it inflated its own bar 29-fold and the gate still passed), floored at ten times the tolerance ladder's COARSER step over the closed form. That floor was itself ten times the published half-width over |r| until a second review measured it: the half-width comes from the ladder's two FINEST rungs, one of which is the reported value, and a 5e-02 error in that value alone drove the floor from 1.44e-09 to 2.4e-01 and turned a hard failure into a `not_applicable`. Measured after the change: the same mutation fails the gate, bar 6.668e-05 against a gap of 4.996e-02. Stating it in units of Q instead was wrong and is the defect this default records: the Q coefficient runs 0.0590 at zeta = 0.05 to 0.2928 at zeta = 0.4 (0.2928083443201779 at mu_k/mu_s = 0.5 and 0.2931682575700128 at 5/6), so a 0.2 Q bar calibrated at the default damping reported `contradicted` on a correct zeta = 0.4 run whose answer, 0.6267460816031151 against a closed form 0.6269133609900543, is right to 2.668e-04. An earlier version of this text put that zeta = 0.4 coefficient at 0.37; it does not reproduce and is withdrawn -- the worker docstring has carried the correction since the previous round and this entry did not, so the two shipped files contradicted each other"),
        "peak_speed_tolerance_in_predicted_residuals": ("-", 2.0, 1.01, 1e4, 1.2, 10.0, "same, for the interior peak-slip-speed check, against that quantity's OWN predicted residual on the same ladder (its v/2 and v/4 rungs); its quasi-static residual is about ten times the force drop's, so it cannot share the force drop's bar. Its floor was the defect a second review blocked on: 10 x the tolerance ladder's FINEST step over the REPORTED peak speed, which a 5 % error in that reported peak speed inflated from 2.01e-11 to 4.76e-01 -- 9.5x the error itself, 730x the honest bar -- so the record came out `supported`, escalation False, all 32 gates passing, publishing a peak speed 5 % wrong. The floor is now 10 x the ladder's COARSER step, capped at the declared tolerance_ladder_tolerance, and both terms are normalised on the nondimensional closed-form peak speed (the predicted-residual term was still normalised on the drive-rate ladder's v/4 rung until this round). At the defaults the floor is 6.34e-07 against a bar of 6.53e-04, and the same mutation FAILS the gate. What must NOT be read into that: an earlier version of this text claimed that neither the bar nor its scale could then move with the quantity under test. That was false and is withdrawn. Both terms are outputs of the integration and an error reaching the rungs they are built from moves them -- measured on the current file, the two-rung tolerance-ladder error moves the floor 6.34e-07 -> 1.00e-06, the same error at tolerance_ladder_tolerance = 1e-04 moves it to 1.00e-04, and a v/2-rung drive-rate error moves the predicted-residual term 3.26e-04 -> 2.00e-01 (x614). What is true is that both movements are now bounded above by two quantities containing no integration output: tolerance_ladder_tolerance, which caps the floor, and quasistatic_residual_coefficient_max x Q, which caps the predicted-residual term. Every one of those mutations ends `contradicted`. The peak speed's own drive-rate ladder is also gated now, by the_peak_speed_residual_is_first_order_in_the_drive_rate and the_peak_speed_drive_rate_extrapolation_recovers_the_closed_form; before this round nothing in the engine asked anything of it"),
        "energy_balance_tolerance": ("-", 1.0e-6, 1e-14, 1.0, 1e-10, 1e-3, "admissible relative residual of spring work minus friction minus viscous dissipation minus kinetic-energy change over one slip; reached 2.07e-14 at the default finest rung"),
        "tolerance_ladder_tolerance": ("-", 1.0e-6, 1e-14, 1.0, 1e-10, 1e-4, "the ladder's last relative step must be below this AND no larger than the step before it, so a ladder that has stopped shrinking cannot be read as converged. It now also gates the PEAK-SPEED tolerance ladder, which nothing constrained before -- `the_peak_speed_tolerance_ladder_converged`, the closure of the asymmetry that let the peak-speed bar be inflated by the peak speed. That gate carries the below-this clause ONLY: the no-larger-than-before clause is not mirrored because it fires on healthy input there (at solver_rtol = 1e-3 the peak-speed steps are 1.97e-08 then 6.34e-08, non-monotone because the probe grid's interpolation error does not shrink with rtol, on a run that is right and whose force-drop ladder IS monotone). Note also that at solver_rtol at or below about 1e-11 all three rungs sit in double-precision noise and the force-drop gate's monotonicity clause can fail on a correct answer: measured at 1e-13, steps 1.33e-15 then 1.11e-14, verdict `inconclusive` with escalation. Conservative, not a leak, and the reason the recommended minimum is 1e-9. Finally, THIS tolerance (one times it, not ten times it) is the CAP on both closed-form bars' solver floors: a floor taken from ladder rungs can still be inflated by an error that carries two neighbouring rungs with it (measured on the current file with the cap removed: the reported peak speed and the rung beside it both +5 % leave the ladder step at 2.107e-11, drive the floor to 5.002e-01 and `peak_slip_speed_matches_the_closed_form` reports `passed` on a peak speed 5 % wrong), and since these two gates already require each ladder's last step to be below this tolerance, no wider floor describes a resolution this record admits to. The cap was TEN times this tolerance for one round, and ten times was not a cap: the RECOMMENDED maximum here is 1e-04, so a caller who never left the recommended envelope could reach a ceiling of 1e-03 on a self-inflated peak-speed floor, above the honest peak-speed bar of 6.53e-04, and walk an error out through the gap with no warning of any kind. Measured by restoring the ten-times cap on the current file: a two-rung peak-speed error of 6e-04 relative at tolerance_ladder_tolerance = 1e-04 gives floor and bar 1.00e-03 and the peak-speed gate reports `passed` (that run came out `supported`, escalation False, all 33 gates passing and no recommended-range warning on the round-2 file; on the current one the new order gate fires). With the cap at one times the tolerance the floor is 1.00e-04, the bar stays at 6.53e-04 and the run ends `contradicted` at both 1e-04 and the default 1e-06. At the defaults the cap does not bind (floors 3.25e-08 and 6.34e-07 against a cap of 1e-06)"),
        "convergence_order_tolerance": ("-", 0.2, 1e-3, 2.0, 0.02, 0.5, "admissible deviation of the MEASURED convergence order in the drive rate from the expected 1; halving the drive twice at the finest tolerance measures it on the run in hand, which is what licenses stating the other bars in units of Q"),
        "quasistatic_residual_coefficient_max": ("-", 5.0, 1e-3, 1e9, 2.0, 5.0, "ceiling on the residual coefficient (relative gap to the closed form, divided by Q), and the ONLY term of either closed-form bar that is not an output of an integration: Q is the caller's drive velocity times the closed-form slip duration over the closed-form slip distance, and this is a declared knob, so together they bound how far a bar can be widened by an error that also contaminates the ladder the bar is measured from. It exists because both surviving mutations of the round-2 file were errors PROPORTIONAL TO q injected into the integrator, which is a perfectly first-order sequence and therefore invisible to every order check, every Richardson check (extrapolating to q = 0 removes the bug with the residual) and every ladder-step check, while inflating the predicted residual by exactly the factor it inflates the answer: measured on the current file with this ceiling removed, peak_speed x (1 + 1000 q) publishes a peak slip speed 33.4 % from its own closed-form secondary and force_drop_ratio x (1 + 30 q) publishes a primary 9.966e-03 from the closed form, both `supported`, escalation_required False, 36 passed / 0 failed, hash verifying, with the bars self-inflated to 6.675e-01 and 1.993e-02. With the ceiling in place both end `contradicted`. The default 5 is a loose order-of-magnitude bound and not a calibration: the honest coefficient is a function of zeta and mu_k/mu_s only and is O(1) because Q is itself the driver's advance over the slip distance, and over the points measured -- a 96-point grid of zeta in 0 .. 0.95 against mu_k/mu_s in 0.5 .. 0.98, drive velocity 1e-07 to 1e-02 m/s (Q from 5.654e-06 to 0.5654) and the study's 119 answered records -- it DID NOT EXCEED 0.3729 for the force drop (zeta = 0.75, mu_k/mu_s = 0.98: 0.37289762798750137) or 0.674 for the peak speed, so 5 leaves 13.4x and 7.4x headroom and bound on no healthy run in that sweep (tightest margin 3.9155x: the peak-speed bar 1.6718e-02 against a ceiling of 6.5460e-02 at zeta = 1e-04, mu_k/mu_s = 0.98, where Q = 1.3092e-02). An earlier version of this text said the coefficient `never exceeds 0.359` and that 5 leaves `13.9x`; the blanket claim and both numbers are withdrawn -- 0.359 is exceeded at zeta = 0.75 inside the range that sentence declared, and what is stated here is a maximum over listed points, not a bound. THE RECOMMENDED MAXIMUM OF THIS KNOB WAS 20.0 AND IS NOW 5.0, which is the default, so no caller inside the recommended envelope can widen either closed-form bar at all. That is the fourth instance in this engine of one defect class -- a cap that can be walked outward inside the recommended envelope -- and it is the same closure tolerance_ladder_tolerance got when its 10x cap became 1x. Measured before the narrowing: peak_speed x (1 + 30 q) inside the integrator with this knob at 20.0 and everything else default came out `supported`, escalation_required False, 36 passed / 0 failed / 0 warning / 2 not_applicable, hash verifying, NO recommended-range warning anywhere, with the peak-speed bar held at exactly 20 Q = 1.1307923006737261e-02 (4.0x the default's 2.8269807516843153e-03) and peak_slip_speed_m_per_s published as 0.028087933837154088 against its own closed-form secondary 0.027800760629838574, 1.0329688857767815e-02 relative, 31.65 times the honest 3.264107221417673e-04 peak residual, on a secondary that carries no interval. Measured after it: the same mutation at 20.0 is `contradicted`, 35/1/1w/2, escalation_required True, with quasistatic_residual_coefficient_max_within_recommended_range reporting `warning`; at 7.0 `contradicted` with the bar at 3.957773052358042e-03; at the default 5.0 `contradicted` with the bar at 2.8269807516843153e-03. THE HOLE IS NOT CLOSED, ONLY MOVED OUTSIDE THE RECOMMENDED ENVELOPE: the hard range is still 1e-03 .. 1e+09, a caller who declares 20.0 still gets the 1.1308e-02 bar and still ships that peak speed 1.0330e-02 wrong as `supported`, and what they now get instead of silence is a `warning` gate and escalation_required True -- a flag, not a refusal. The admitted relative error is exactly this knob x Q on either quantity, without limit, and no gate here bounds it. All 129 records of studies/stick_slip_connector_margin resolve this knob to the unchanged default 5.0 and none supplies it, and lane.envelope_gates prints only `name=value unit` on a `passed` recommended-range gate, so the narrowing moved no gate status, no gate detail and no result_sha256 in the study -- measured record by record, not assumed. The bar is min(tolerance x predicted residual, this x Q), THEN floored, because at a very slow drive this x Q falls below what the integrator resolves"),
        "extrapolation_tolerance_in_predicted_residuals": ("-", 2.0, 1.01, 1e4, 1.2, 10.0, "admissible gap between the q -> 0 Richardson extrapolation of the drive-rate ladder and the closed form, in units of the difference between that extrapolation and the one from the ladder's coarser pair -- the size of the O(Q^2) term neither removed, measured on the run in hand"),
    },
    "observable": ("stick_slip_force_drop_ratio", "-"),
}

# Nothing shared changes. In particular:
#   * `contract.INAPPLICABLE_BY_DESIGN` already carries
#     "refinement_ladder_is_a_usable_error_estimate", which is the only gate this engine
#     borrows from `_wire` that reports its own inapplicability as a healthy outcome, so no
#     entry needs adding there;
#   * two of this engine's OWN gates -- `agrees_with_the_quasistatic_closed_form` and
#     `the_drive_rate_extrapolation_recovers_the_closed_form` -- now report `not_applicable`
#     when the drive-rate ladder's measured convergence order is non-finite or outside
#     `convergence_order_tolerance`, because their bar is that ladder's own prediction. They
#     must NOT be added to `INAPPLICABLE_BY_DESIGN`: that set exists to stop a healthy
#     abstention raising escalation_required, and an abstention here is the opposite of
#     healthy -- it means the only confrontation with the closed form did not happen, and a
#     human should look. Escalating is the point;
#   * `semantics.annotate_observable` needs no rule: `stick_slip_force_drop_ratio` is a
#     dimensionless fraction in [0, 1] and every dimensional quantity is a secondary that
#     already carries its own unit;
#   * `the_peak_speed_tolerance_ladder_converged` and, added this round,
#     `the_peak_speed_residual_is_first_order_in_the_drive_rate` are ALWAYS applicable -- each
#     is a plain inequality with no abstention branch -- and must NOT be added to
#     `INAPPLICABLE_BY_DESIGN`. `the_peak_speed_drive_rate_extrapolation_recovers_the_closed_form`
#     DOES abstain, on the same ladder-health condition as its force-drop twin, and must NOT be
#     added either, for the same reason the twin is not: an abstention there means the only
#     confrontation of the peak speed with its closed form did not happen, and escalating is the
#     point. Confirmed on the reference case: all three report `passed`, the verdict is
#     `supported` and escalation_required is False (0.40 s wall through `lane.run_one`, three
#     36 passed / 0 failed / 2 not_applicable, `contract.verify` True);
#   * the interpreter is the lane's own `.venv-lane`, which has scipy 1.17.1 and numpy
#     2.5.2, so `src/engines.py`'s interpreter discovery needs no new path.
SHARED_FILE_EDITS = [
    "src/engines.py: add ENTRY above under the key \"stick_slip_1dof\". This is the only "
    "edit, and it is the registration itself.",
    # ---- fourth fix round: TEXT ONLY, and what that did to the hashes -------------------
    "NO SHARED FILE WAS EDITED THIS ROUND EITHER. Measured at the end of the round: md5 of "
    "src/adapters.py 1791dfed50832d3eb0f79c5b72c35b2e, src/artifacts.py "
    "6c29568e8e45355743350d1473f693a8, src/contract.py 8f74c9697bb230c0ef232ccc6f6973de, "
    "src/design.py 28d6953bb632d8b7a8d93a2643ea0ed2, src/engines.py "
    "8480da7aec9500c37c87e90a7395e5ae, src/lane.py e5f51d6451632732a0e691a0af9352e8, "
    "src/selection.py 87301b09af4cf8b6492189e049212cda, src/semantics.py "
    "5af776123c714c89371def85971c33df, workers/_wire.py fda4a778f11f163fbe00e01b97519b5b, "
    "studies/index.json 33b551a03f7d2e3ea4b51b0821fe24d4, studies/portfolio.py "
    "9e11fc044d0251ce238484f9b861693a -- every one byte-identical to the snapshot taken before "
    "this round's first edit, and every one identical to the round-3 reviewer's own list. "
    "Their mtimes (latest: src/engines.py, studies/index.json and studies/portfolio.py at "
    "Sep 26 14:00) all PRECEDE this round's first edit at Sep 26 18:21. `grep -rn stick_slip` "
    "over src/, workers/_wire.py, studies/index.json, studies/portfolio.py, tests/, tools/ and "
    "golden_cases/ returns nothing. Still flagged rather than hidden, unchanged from round 3: "
    "src/engines.py does not match its own src/engines.py.bak "
    "(0af7388ad401d24f0782d1cf62633fbf), and that drift is 53 lines registering a DIFFERENT "
    "engine, polymer_solvent_miscibility, from an agent working beside this one. Nothing in it "
    "is stick_slip.",
    "WHAT THIS ROUND CHANGED, AND WHAT IT DELIBERATELY DID NOT. No gate was added or removed; "
    "no bar, floor, ceiling, tolerance or default moved. The reference run is bit-identical to "
    "the round-3 reviewer's measurement: `supported`, escalation_required False, 36 passed / 0 "
    "failed / 0 warning / 2 not_applicable, contract.verify() True, value 0.9272030299301086, "
    "half_width 1.5458286634850715e-05, closed_form_bar_relative 6.66808611865579e-05, "
    "peak_speed_bar_relative 6.528214442835346e-04, "
    "closed_form_bar_residual_coefficient_ceiling 2.8269807516843153e-03, floors "
    "3.248252832074958e-08 and 6.3374304259568e-07, orders 1.0003071560323824 and "
    "1.0001841530724025. Nine false sentences were corrected or deleted, all quoted with the "
    "measurement that killed them in the docstring and in ENTRY['params'] beside their "
    "replacements. Three things changed in code and none of them is a physics change: (1) the "
    "RECOMMENDED maximum of quasistatic_residual_coefficient_max, 20.0 -> 5.0, which is the "
    "unchanged default -- the hard range 1e-03 .. 1e+09 is untouched, so this is a judgement "
    "boundary and not a limit; (2) the ladder-health note appended to "
    "agrees_with_the_quasistatic_closed_form and the two extrapolation gates is now "
    "CONDITIONAL on which branch ran, because `applicable` is (healthy OR not agreeing) and on "
    "an unhealthy ladder whose gap exceeds even the inflated bar the gate is emitted `failed` "
    "while the old text said `THIS GATE DID NOT RUN`. Measured on the mutation that reaches "
    "that branch (r = ratios[-1] * 1.0005): the gate is `failed` and its detail now says `THIS "
    "GATE DID RUN AND IT FAILED, on an unhealthy ladder`, while the extrapolation gate beside "
    "it, which abstains on the same run, still says `THIS GATE DID NOT RUN`. 0 of the 129 "
    "shipped records ever carried the wrong combination -- checked -- and no reference run "
    "contains either sentence.",
    "studies/stick_slip_connector_margin/results/: all 129 records were REGENERATED again, by "
    "re-running src/lane.py's run_one against each record's own request['supplied'] unchanged "
    "and re-serialising with contract.stable_bytes. Measured per record, against the records as "
    "they stood at the start of this round: result_sha256 moved on 129 of 129; request_sha256 "
    "moved on 0; contract.verify() is True on 129 of 129; observable.value moved on 0; "
    "observable.uncertainty.half_width moved on 0; verdict moved on 0; escalation_required "
    "moved on 0; gate_summary moved on 0; the gate NAME SET changed on 0; at least one gate "
    "detail moved on 119 of 129; model_validity moved on 129 of 129. Two causes, both text and "
    "both outside contract.HASH_EXCLUDES: model_validity carries ENTRY['exclusions'], and "
    "items 5 and 6 were rewritten, which is why all 129 moved; and the only gate whose detail "
    "moved is agrees_with_the_quasistatic_closed_form, whose f-string quoted a residual "
    "coefficient of `0.359 at the largest value measured over the swept envelope` when the "
    "measured maximum is 0.37289762798750137 at zeta = 0.75, mu_k/mu_s = 0.98. The 10 "
    "out_of_scope refusals never reach that gate, which is exactly the 129 - 119 = 10 "
    "difference. Unlike round 3, the gate COUNT moved nowhere: stored gate summaries are still "
    "118 x (36 passed / 0 failed / 2 not_applicable), 1 x (35/1/2), 8 x (24/1/1), 1 x (22/1/1), "
    "1 x (20/1/1), and verdicts still 118 supported / 10 out_of_scope / 1 inconclusive / 0 "
    "contradicted. The recommended-range narrowing moved no gate status anywhere, because all "
    "129 records resolve quasistatic_residual_coefficient_max to the unchanged default 5.0, "
    "none supplies it, and lane.envelope_gates prints only `name=value unit` on a `passed` "
    "recommended-range gate -- measured record by record, not inferred.",
    "studies/stick_slip_connector_margin/outputs/: decision.json was rebuilt with "
    "tools/build_decision.py, because it pins 18 records' result_sha256 and because two "
    "published numbers in it were wrong, both flattering. (a) claim_boundary, "
    "risk_flags[1].detail and "
    "selection_margin.drive_rate_sensitivity_measured.what_it_shows said the integrated answer "
    "sits 5.05e-04 relative BELOW the closed form at the fastest admissible drive; measured "
    "from results/D_drive_rate_sensitivity/D_v3em05.json, 0.09262987711497077 against the "
    "closed form 0.09272339465033791 is 1.0086e-03 relative, and 5.05e-04 is that record's "
    "relative HALF-WIDTH, exactly half the gap because the interval is one-sided with low == "
    "value. All three now carry 1.0086e-03 and say what the 5.05e-04 was; the one surviving "
    "5.05e-04 in engine_evidence is correct, labelled as the half-width's share of the value, "
    "and that line now prints the correction too. (b) "
    "selected_design.the_trade_between_the_two_knobs_is_weak_and_that_is_the_finding"
    ".friction_ratio_this_buys_at_tier_B was 0.0319 under over_what = `zeta from 0.01 to 0.50, "
    "a 50-fold change`, but analyse_margin.py computed it as b05_adm - b50_adm, i.e. zeta 0.05 "
    "-> 0.50, a TEN-fold change, while the tier-A sibling 0.017598 beside it WAS the 50-fold "
    "span. It is now 0.035197 = 0.949215 - 0.914018, from the same interpolated required-ratio "
    "table tier A uses, with the 10x figure still published as "
    "and_over_the_narrower_10x_span_zeta_0p05_to_0p50_at_tier_B = 0.0319 and ANALYSIS.json's "
    "key renamed to required_ratio_relaxation_tier_B_zeta_0p05_to_0p50_10x so the name states "
    "the span. decision_sha256 is re-stamped and analyse_margin.py re-derives it. ANALYSIS.json "
    "changed only in that renamed key; admissible_region.csv is byte-identical (md5 "
    "926ec525cb4cd0782689736d44ee1197 before and after), which follows directly from no value "
    "and no half-width having moved. tools/analyse_margin.py passes every check in all ten "
    "groups against the regenerated set, and tools/build_decision.py run twice in a row "
    "reproduces decision.json byte-identically. PREREGISTERED.json is left byte-identical on "
    "purpose; RUN_REPORT.md carries a new section with this round's per-record hash accounting "
    "and both corrections.",
    # ---- third fix round: what happened to the study's hashes, measured per record -------
    "NO SHARED FILE WAS EDITED THIS ROUND. Measured: an md5 of all 19086 files under src/, "
    "workers/, studies/, tests/, tools/, golden_cases/, library/, problems/, router/, gui/, "
    "physlite/, data/, schemas/ and _registry_fragments/ (excluding this engine's "
    "three files and studies/stick_slip_connector_margin/) was taken before the first edit and "
    "again after the last. 65 files differ at the final check and none of them is in src/, "
    "workers/_wire.py, studies/index.json, studies/portfolio.py, tests/, golden_cases/ or "
    "tools/: all 65 belong to three other candidate engines (saw_layered_dispersion, "
    "slab_mode_eigengate, uma_solid_migration_v2) and five other studies, i.e. the agents "
    "working beside this one, so that count is a moving target and the invariant actually "
    "checked is that the forbidden set is empty -- it was 58 an hour earlier and 0 of either "
    "figure is in the forbidden set. "
    "src/*.py, workers/_wire.py, studies/index.json and studies/portfolio.py are md5-identical "
    "before and after, and `grep -rn stick_slip` over src/, workers/_wire.py, studies/index.json, "
    "studies/portfolio.py, tests/, tools/ and golden_cases/ returns nothing. One thing to flag "
    "rather than hide: src/engines.py is byte-identical before and after THIS round's work "
    "(md5 8480da7aec9500c37c87e90a7395e5ae) but no longer matches its own src/engines.py.bak "
    "(0af7388ad401d24f0782d1cf62633fbf), and its mtime (Sep 26 14:00) precedes this round's "
    "first edit; round 2 recorded it as matching the .bak, so something outside this engine's "
    "work changed it between the rounds.",
    "studies/stick_slip_connector_margin/results/: all 129 records were REGENERATED, by "
    "re-running src/lane.py's run_one against each record's own request['supplied'] unchanged "
    "and re-serialising with the same contract.stable_bytes the lane's save() uses. Measured, "
    "per record: result_sha256 moved on 129 of 129; contract.verify() is True on 129 of 129; "
    "observable.value moved on 0; observable.uncertainty.half_width moved on 0; verdict moved "
    "on 0; escalation_required moved on 0; gate_summary moved on 129 of 129. The hash moved "
    "everywhere and the physics nowhere, for two mechanical reasons both outside "
    "contract.HASH_EXCLUDES: gate detail text is hashed and several detail lines were "
    "rewritten, and the gate COUNT changed -- by +3 on a supported record (the two new "
    "peak-speed drive-rate gates plus one more *_within_recommended_range envelope gate that "
    "lane.py emits because ENTRY now declares a seventeenth parameter) and by +1 on a refusal, "
    "where the worker returns before the new gates are emitted. Stored gate summaries: 118 x "
    "(36 passed / 0 failed / 2 not_applicable), 1 x (35/1/2), 8 x (24/1/1), 1 x (22/1/1), "
    "1 x (20/1/1); verdicts 118 supported / 10 out_of_scope / 1 inconclusive / 0 contradicted.",
    "studies/stick_slip_connector_margin/outputs/: decision.json was rebuilt with "
    "tools/build_decision.py because it pins 18 records' result_sha256 and because two of its "
    "risk_flags had gone stale (one new flag added for the residual-coefficient hole). "
    "ANALYSIS.json and admissible_region.csv were re-derived by tools/analyse_margin.py "
    "--write and came out MD5-IDENTICAL to their previous contents, which is the direct "
    "consequence of no value and no half-width having moved. PREREGISTERED.json is left "
    "byte-identical on purpose and the one sentence in it the engine has since superseded is "
    "quoted and corrected in RUN_REPORT.md. tools/analyse_margin.py passes all of its checks "
    "against the regenerated set.",
]
