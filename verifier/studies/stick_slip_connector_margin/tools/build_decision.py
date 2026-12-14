#!/usr/bin/env python3
"""Assemble outputs/decision.json from the engine records and outputs/ANALYSIS.json.

Nothing here invents a number: every quantity in the decision either comes out of a record
or out of ANALYSIS.json, which `analyse_margin.py` re-derives and checks. The evidence
block's `application_input_bindings` are copied verbatim from each record's
`request.supplied`, and the file hashes are taken from the files on disk, so the decision
cannot claim an input a record did not receive.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = os.path.dirname(HERE)
LANE = os.path.dirname(os.path.dirname(STUDY))
sys.path.insert(0, os.path.join(LANE, "src"))
from contract import digest                                  # noqa: E402

with open(os.path.join(STUDY, "outputs", "ANALYSIS.json"), encoding="utf-8") as handle:
    A = json.load(handle)

LEGS = {"A": "A_friction_damping_grid", "B": "B_boundary_refinement",
        "C": "C_scale_invariance", "D": "D_drive_rate_sensitivity", "E": "E_refusals"}


def record_path(case_id):
    return os.path.join("results", LEGS[case_id[0]], case_id + ".json")


def load(case_id):
    path = os.path.join(STUDY, record_path(case_id))
    with open(path, "rb") as handle:
        raw = handle.read()
    return json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()


def evidence(case_id, role, relevance):
    record, sha = load(case_id)
    return {
        "engine_id": "stick_slip_1dof",
        "role": role,
        "record_path": record_path(case_id),
        "sha256": sha,
        "application_relevance": relevance,
        "application_input_bindings": dict(record["request"]["supplied"]),
    }


def cell(case_id):
    record, _ = load(case_id)
    obs = record["observable"]
    sec = {s["name"]: s["value"] for s in record["secondary_observables"]}
    return {
        "case_id": case_id,
        "verdict": record["verdict"],
        "value": obs["value"],
        "low": obs["uncertainty"].get("low"),
        "high": obs["uncertainty"].get("high"),
        "half_width": obs["uncertainty"].get("half_width"),
        "closed_form": sec.get("closed_form_force_drop_ratio"),
        "quasistatic_number": sec.get("quasistatic_number"),
        "force_drop_N": sec.get("force_drop_N"),
        "slip_distance_m": sec.get("slip_distance_m"),
        "stick_slip_period_s": sec.get("stick_slip_period_s"),
    }


def tier_row(case_id, ratio, zeta):
    c = cell(case_id)
    return {"mu_k_over_mu_s": ratio, "damping_ratio": zeta,
            "conservative_force_drop_ratio": c["high"],
            "integrated_force_drop_ratio": c["value"],
            "interval_half_width": c["half_width"],
            "record": record_path(case_id)}


def tag(x):
    return ("%g" % x).replace(".", "p").replace("-", "m")


def gid(ratio, zeta):
    return "A_r%s_z%s" % (tag(ratio), tag(zeta))


ZETAS = [0.01, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5]
tier_a = sorted((tuple(p) for p in A["tier_A_admissible_cells"]))
tier_b = sorted((tuple(p) for p in A["tier_B_admissible_cells"]))
tier_a_ranked = sorted((tier_row(gid(r, z), r, z) for r, z in tier_a),
                       key=lambda row: row["conservative_force_drop_ratio"])
ref = cell("A_r0p95_z0p05")
top = cell("A_r0p98_z0p5")
loosest_a = cell("A_r0p98_z0p01")
flip = A["one_sidedness_flips"][0]
resolving = A["solver_resolving_power_in_friction_ratio"]

# The boundary in mu_k/mu_s at each damping target, from the grid's own `high` values.
# `high` IS the engine's closed form, which is exactly linear in mu_k/mu_s at fixed zeta,
# so this bracket-and-interpolate is exact rather than a fit -- and leg B confirms it by
# integrating four ratios either side of it instead of interpolating.
def boundary(tier):
    out = {}
    for zeta in ZETAS:
        pts = []
        for ratio, _ in sorted({(r, 0) for r in
                                (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.92, 0.93,
                                 0.94, 0.945, 0.95, 0.96, 0.98)}):
            c = cell(gid(ratio, zeta))
            if c["verdict"] == "supported":
                pts.append((ratio, c["high"]))
        for (r0, h0), (r1, h1) in zip(pts, pts[1:]):
            if h0 > tier >= h1:
                out["zeta_%g" % zeta] = round(r0 + (r1 - r0) * (h0 - tier) / (h0 - h1), 6)
                break
    return out


boundary_a, boundary_b = boundary(0.05), boundary(0.10)

decision = {
 "schema": "physroute.application_decision.v1",
 "study_id": "stick_slip_connector_margin",
 "decision_status": "design_selected",
 "validation_status": "in_silico_candidate_for_wet_lab",

 "selection_objective": {
  "direction": (
   "Choose the friction pair and the damping target of a dry-friction clamp or connector "
   "so that the fractional clamping-force drop per stick-slip event stays below a declared "
   "judder tolerance. Two knobs a mechanical designer actually sets -- the interface "
   "materials, which fix mu_k/mu_s, and the mount, which fixes the damping ratio zeta of "
   "the clamp's first mode. Ranked on the CONSERVATIVE end of the engine's own published "
   "interval, ascending: least judder first."),
  "hard_constraints": [
   "tier A: conservative fractional force drop per slip <= 0.05. tier B: <= 0.10. Both are "
   "DECLARED design bars, fixed before the first job ran, and both are choices rather than "
   "measurements",
   "admissibility is tested on the interval's `high` end, never on value +/- half_width: "
   "the engine's interval is one-sided and `high` is the quasi-static closed form, which is "
   "the worst case the record supports",
   "only a `supported` record can admit a cell. A refused cell is unanswered, not admissible "
   "and not excluded on physical grounds",
   "the engine's default quasi-static ceiling Q <= 0.02 is never raised, so no cell in this "
   "study sits in the regime where no gate bounds the distance to the closed form",
   "every gate tolerance left at the engine's declared default"],
  "explicitly_not_the_objective": (
   "a material, a coating, a lubricant or a measured friction coefficient. mu_k/mu_s is the "
   "design AXIS here and the engine measures no friction coefficient, so this study names a "
   "required ratio and cannot name a substance that has it. Also not the objective: squeal, "
   "chatter or any structural frictional instability, which need at least two coupled modes; "
   "the fatigue or loosening consequence of a force drop; and the absolute preload, which is "
   "a rig scale choice and which leg C shows the answer does not depend on.")},

 "selected_design": {
  "what_is_selected": (
   "a friction-pair specification and a damping specification for a 1-DOF dry-friction "
   "clamp, at two declared judder tiers, plus the admissible frontier for a designer who "
   "cannot reach the friction ratio and wants to trade damping for it"),
  "tier_A_specification": {
   "judder_tolerance": A["tier_A_tolerance"],
   "require": "mu_k/mu_s >= 0.98",
   "damping_requirement": "NONE. Every damping target in zeta = 0.01 .. 0.50 clears tier A "
                          "at this friction ratio, so the mount does not have to be "
                          "specified, inspected or held",
   "conservative_force_drop_at_the_specification": {
    "worst_case_over_the_damping_range": loosest_a["high"],
    "at_zeta_0.01": loosest_a["high"],
    "at_zeta_0.50": top["high"]},
   "margin_to_the_bar": round(A["tier_A_tolerance"] - loosest_a["high"], 9),
   "why_a_one_knob_specification_is_the_selection": (
    "at mu_k/mu_s = 0.96 only zeta >= 0.50 clears tier A, so the alternative is a "
    "two-knob build in which a damping target has to be held. At 0.98 the friction pair "
    "carries the whole budget on its own.")},
  "tier_B_specification": {
   "judder_tolerance": A["tier_B_tolerance"],
   "require": "mu_k/mu_s >= 0.95",
   "damping_requirement": "NONE, same reasoning: all seven damping targets clear tier B at "
                          "0.95",
   "conservative_force_drop_at_the_specification": {
    "at_zeta_0.01": cell(gid(0.95, 0.01))["high"],
    "at_zeta_0.50": cell(gid(0.95, 0.5))["high"]},
   "margin_to_the_bar": round(A["tier_B_tolerance"] - cell(gid(0.95, 0.01))["high"], 9)},
  "tier_A_admissible_frontier_ranked": tier_a_ranked,
  "tier_B_admissible_frontier": [{"mu_k_over_mu_s": r, "damping_ratio": z,
                                  "conservative_force_drop_ratio":
                                      cell(gid(r, z))["high"]}
                                 for r, z in tier_b],
  "the_admissible_boundary_in_mu_k_over_mu_s": {
   "tier_A": boundary_a,
   "tier_B": boundary_b,
   "read_it_as": (
    "the smallest mu_k/mu_s that keeps the conservative force drop at or below the tier bar, "
    "at that damping ratio. `high` is the engine's closed form 2(1 - mu_k/mu_s) D(zeta) to "
    "the last bit on every supported record, and that is exactly linear in mu_k/mu_s at "
    "fixed zeta, so bracketing and interpolating the grid is exact rather than a fit. Leg B "
    "confirms three of these boundaries by integrating four ratios either side of each "
    "instead of interpolating, and reproduces them to 6 decimals.")},
  "the_trade_between_the_two_knobs_is_weak_and_that_is_the_finding": {
   "whole_damping_lever_on_the_force_drop": A["whole_damping_lever_on_the_drop"],
   "over_what": "zeta from 0.01 to 0.50, a 50-fold change and the whole of the engine's "
                "recommended damping range",
   # Both tiers over the SAME span as `over_what` above: zeta 0.01 -> 0.50, the 50-fold
   # change. The tier-B figure was previously A["required_ratio_relaxation_from_50x_damping"],
   # which analyse_margin.py computes as b05_adm - b50_adm, i.e. zeta 0.05 -> 0.50, a TEN-fold
   # change -- 0.0319 -- while the tier-A sibling beside it was already the 0.01 -> 0.50 span.
   # Two spans under one label. The 10x tier-B figure is still published, under its own name.
   "friction_ratio_this_buys_at_tier_B": round(boundary_b["zeta_0.01"]
                                              - boundary_b["zeta_0.5"], 6),
   "friction_ratio_this_buys_at_tier_A": round(boundary_a["zeta_0.01"]
                                              - boundary_a["zeta_0.5"], 6),
   "and_over_the_narrower_10x_span_zeta_0p05_to_0p50_at_tier_B":
       A["required_ratio_relaxation_tier_B_zeta_0p05_to_0p50_10x"],
   "the_hard_ceiling_on_damping": (
    "the engine's own damping factor is D(zeta) = (1 + exp(-pi zeta / sqrt(1 - zeta^2)))/2, "
    "published as the secondary `quasistatic_damping_factor` on every record, and it is "
    "bounded below by 1/2 as zeta -> 1. So no damping whatever can reduce the force drop by "
    "more than a factor 2, and inside the admissible underdamped range the factor measured "
    "here is %s. Damping cannot substitute for the friction pair: a juddering 1-DOF clamp is "
    "an interface-materials problem, not a mounting problem."
    % A["whole_damping_lever_on_the_drop"])},
  "what_is_excluded": {
   "grid_cells": A["grid_cells"],
   "supported_but_excluded_at_tier_A": A["grid_supported"] - len(tier_a),
   "supported_but_excluded_at_tier_B": A["grid_supported"] - len(tier_b),
   "tier_A_excludes_everything_at": "mu_k/mu_s <= 0.95, at every damping target in range",
   "tier_B_excludes_everything_at": "mu_k/mu_s <= 0.92, except mu_k/mu_s = 0.92 at "
                                    "zeta = 0.50, which clears it at "
                                    "%.5f" % cell(gid(0.92, 0.5))["high"],
   "worked_examples_of_exclusion": [
    {"mu_k_over_mu_s": 0.8, "damping_ratio": 0.05,
     "conservative_force_drop_ratio": cell(gid(0.8, 0.05))["high"],
     "comment": "a 37 percent force drop per slip event: %.1f x the tier B bar"
                % (cell(gid(0.8, 0.05))["high"] / A["tier_B_tolerance"])},
    {"mu_k_over_mu_s": 0.9, "damping_ratio": 0.5,
     "conservative_force_drop_ratio": cell(gid(0.9, 0.5))["high"],
     "comment": "the maximum admissible damping cannot rescue mu_k/mu_s = 0.90 at either "
                "tier"}]},
  "refused_rather_than_excluded": {
   "count": A["grid_refused_out_of_scope"],
   "which": "all seven at mu_k/mu_s <= 0.40 with zeta <= 0.20",
   "gate": "the_spring_stays_in_tension_until_the_mass_re_sticks",
   "meaning": (
    "the engine declines these cells because its tension-only spring would go slack before "
    "the mass re-sticks, so the closed form it scores against no longer applies. They are "
    "UNANSWERED. The statement that a low friction ratio judders rests on the trend across "
    "the answered cells and on the closed form, not on a record for these seven.")},
  "one_cell_returned_inconclusive": {
   "cell": "mu_k/mu_s = 0.60, zeta = 0.05",
   "record": record_path("A_r0p6_z0p05"),
   "gate": "the_tolerance_ladder_converged",
   "what_happened": (
    "the solve_ivp tolerance ladder stopped shrinking at round-off -- the ratio moved "
    "7.1e-11 from rtol 1e-6 to 1e-9 and then 1.92e-10 from 1e-9 to 1e-12 -- and the gate's "
    "monotone clause failed, correctly: a ladder that has bottomed out is not a converged "
    "ladder. The answer itself, 0.741784066 against a closed form 0.741787157, is 4.2e-06 "
    "relative and far outside both tiers, so this touches no admission decision. Anyone "
    "tightening solver_rtol further will hit the same floor.")},
  "dimensional_numbers_at_the_selected_tier_A_point": {
   "note": "the rig is a scale choice, not part of the selection -- leg C measures that the "
           "force-drop RATIO is invariant to it -- but a designer reading this wants the "
           "newtons and the seconds, so here they are at mass 1 kg, spring 100 N/m, normal "
           "load 1 N, mu_s 0.6, mu_k/mu_s 0.98, zeta 0.50, drive 1e-6 m/s",
   "force_drop_per_slip_N": top["force_drop_N"],
   "slip_distance_m": top["slip_distance_m"],
   "stick_slip_period_s": top["stick_slip_period_s"],
   "quasistatic_number": top["quasistatic_number"]}},

 "selection_margin": {
  "the_interval_is_the_engine_own": (
   "the solve_ivp tolerance ladder at rtol 1e-6 / 1e-9 / 1e-12, whose two finest rungs are "
   "published, widened onto the engine's own computed quasi-static closed form. It is a "
   "`discretization_interval` on every supported record. No bar in this study is assumed, "
   "read off a paper, or a percentage."),
  "reference_cell": "mu_k/mu_s = 0.95, zeta = 0.05, drive 1e-6 m/s",
  "reference_half_width_on_the_force_drop_ratio": ref["half_width"],
  "reference_relative_half_width": round(ref["half_width"] / ref["value"], 12),
  "the_same_interval_expressed_on_the_design_axis": {
   "value": resolving,
   "how": ("d(force drop)/d(mu_k/mu_s) = -2 D(zeta), read off the engine's own "
           "`quasistatic_damping_factor` secondary, so the half-width above is worth this "
           "much in mu_k/mu_s. That is the solver's entire contribution to where the "
           "admissible boundary sits."),
   "for_contrast": ("a 1e-04 step in mu_k/mu_s moves the force drop by %.0f half-widths, "
                    "measured on the two leg-B records that bracket the tier B boundary at "
                    "zeta = 0.05, so the engine separates candidates four decimal orders "
                    "finer than this grid spaces them"
                    % (abs(cell("B_r0p946_z0p05")["high"]
                           - cell("B_r0p9461_z0p05")["high"]) / ref["half_width"]))},
  "margin_of_the_selection_in_half_widths": round(
   (A["tier_A_tolerance"] - loosest_a["high"]) / loosest_a["half_width"], 1),
  "is_the_RANKING_a_tie": (
   "no. Adjacent rungs of the ranked tier A frontier differ by 1.8e-03 to 7.1e-03 in the "
   "conservative force drop against half-widths of about 1e-05, so every pair is separated "
   "by hundreds of interval widths. The ranking is not a coin toss on this engine's "
   "numbers."),
  "where_it_IS_effectively_a_tie_and_the_tie_is_published": (
   "at the boundary itself, and for a reason that is not the solver's. The engine locates "
   "the tier bar to %.2e in mu_k/mu_s. No real dry-friction pair's ratio is known to "
   "anything within four orders of magnitude of that, and this study measures no friction "
   "coefficient at all, so ANY candidate whose nominal ratio sits within ordinary "
   "coefficient scatter of the boundary is a tie in practice and must not be separated on "
   "these numbers. The engine's interval is not the binding uncertainty on this selection; "
   "the input is, and the input is outside this engine." % resolving),
  "the_one_record_the_interval_shape_decides": {
   "cell": "mu_k/mu_s = 0.91400, zeta = 0.50, against tier B",
   "record": record_path("B_r0p914_z0p5"),
   "integrated_value": flip[2],
   "value_minus_half_width": flip[3],
   "interval_low": flip[4],
   "read_it_as": (
    "this is the single record in the study whose distance to a tier bar (1.49e-06) is "
    "smaller than its own interval half-width (9.70e-06). Read as value +/- half_width it "
    "would be ADMITTED; read as low/high, which is how the engine's interval must be read "
    "and what this study pre-registered, it is EXCLUDED, because `low` itself is above the "
    "bar. The one-sidedness is therefore worth exactly one cell here, in the conservative "
    "direction, and it is named rather than absorbed."),
   "and_nobody_should_build_to_it": (
    "a 1.49e-06 margin on an observable whose input is a friction ratio nobody knows to six "
    "decimals is not a design margin. The exclusion is correct bookkeeping on these "
    "records; it is not a physical claim that 0.91400 judders and 0.91420 does not.")},
  "drive_rate_sensitivity_measured": {
   "half_width_per_metre_per_second": A["drive_rate_half_width_per_metre_per_second"],
   "what_it_shows": (
    "the published half-width is first order in the drive velocity to 1 % over 300x of it, "
    "which is the quasi-static residual and not solver error. The number the selection is "
    "made on -- `high`, the closed form -- does not move at all across those four runs, so "
    "the selection is invariant to drive rate inside the engine's quasi-static ceiling. "
    "That invariance is a property of the conservative rule, not a claim that drive rate "
    "does not matter: at the fastest admissible drive here, Q = 1.70e-02, the integrated "
    "answer sits 1.0086e-03 relative BELOW the closed form (measured from "
    "results/D_drive_rate_sensitivity/D_v3em05.json: 0.09262987711497077 against the closed "
    "form 0.09272339465033791). An earlier version of this sentence said 5.05e-04, which is "
    "that record's relative HALF-WIDTH and is exactly half the gap, because the interval is "
    "one-sided with low == value.")},
  "scale_invariance_measured": {
   "what_was_varied": "mu_static 0.15 / 0.30 / 0.60 / 1.20 at fixed mu_k/mu_s = 0.95 and "
                      "zeta = 0.05",
   "closed_form_spread": 0.0,
   "integrated_spread": round(max(cell(c)["value"] for c in
                                  ("C_mus0p15", "C_mus0p3", "C_mus0p6", "C_mus1p2"))
                              - min(cell(c)["value"] for c in
                                    ("C_mus0p15", "C_mus0p3", "C_mus0p6", "C_mus1p2")), 12),
   "what_it_shows": (
    "the design number is identical to the last bit across a factor 8 in mu_static, and the "
    "integrated value differs only through the quasi-static number, which scales exactly as "
    "1/mu_static. So mu_k/mu_s really is the design axis and the absolute coefficients, the "
    "mass, the stiffness and the preload are a scale choice. Measured with the engine, not "
    "asserted from the algebra.")}},

 "risk_flags": [
  {"flag": "the engine's published interval is ONE-SIDED, and this study's whole "
           "selection rule is built on that",
   "detail": (
    "Named as Problem 2 by the engine's reviewer and confirmed on every record here: `high` "
    "is the quasi-static closed form to the last bit and `low` is the lower of the two "
    "published integrator rungs, so the entire width sits ABOVE the reported value. "
    "Measured across the 97 supported grid cells, the width above the value is at least "
    "%s times the width below it. `value +/- half_width` describes a band that is half "
    "outside the interval and stops exactly at the closed form. This study pre-registered "
    "`high <= tolerance` for that reason, and the measured consequence is one cell: "
    "mu_k/mu_s = 0.91400 at zeta = 0.50 flips between admitted and excluded depending on "
    "which reading is used. The convention is `_wire.widen_to`'s, shared with other engines "
    "in this lane, so any study that widens onto an analytic limit inherits it."
    % A["least_asymmetric_record"][0])},
  {"flag": "the selection number IS the closed form, and the integrator's contribution "
           "must not be overstated",
   "detail": (
    "`high` equals 2(1 - mu_k/mu_s) D(zeta) exactly on every supported record, so the "
    "ranking and the boundary are algebra in the closed form. What the numerical "
    "integration contributes is three things, none of which is the ranking itself: it "
    "measures the SIGN and SIZE of the finite-drive correction -- always negative, at most "
    "1.0086e-03 relative at the fastest admissible drive here (D_v3em05: 0.09262987711497077 "
    "against a closed form of 0.09272339465033791; the 5.05e-04 an earlier version of this "
    "flag quoted is that record's relative half-width, half the gap, because the interval is "
    "one-sided) -- which is what makes the "
    "closed form conservative rather than merely convenient; its envelope gates decide which "
    "cells can be answered at all, and they refuse seven; and its drive-rate ladder measures "
    "a convergence order of 1 and Richardson-extrapolates to the closed form, which is what "
    "establishes that the closed form is the q -> 0 limit rather than a nearby formula. "
    "Anyone reading this study as 'the integrator picked these cells' has it wrong.")},
  {"flag": "`quasistatic_number_max` has a hard maximum of 1.0 against a recommended 0.05, "
           "and the only bound the engine's gates put on the absolute distance to the closed "
           "form is `quasistatic_residual_coefficient_max` x Q, which grows with the ceiling",
   "detail": (
    "The engine's reviewer measured it (Problem 3) and the engine's third fix round narrowed "
    "it rather than closing it. At Q = 0.283 the engine returns an answer 1.927e-02 from the "
    "closed form with fifteen of the sixteen gates it emits passing and the sixteenth "
    "abstaining by design, because both closed-form bars' measured term comes from the "
    "drive-rate ladder and those bars scale with Q. Since that round the bars are also CAPPED "
    "at `quasistatic_residual_coefficient_max` x Q -- default 5, so 1.413 at Q = 0.283, which "
    "is no constraint at all out there, and 2.827e-03 at the engine's reference drive rate. "
    "This study never raises the ceiling above the engine's default 0.02: the largest Q "
    "anywhere in it is 1.70e-02, in leg D, and the largest on the grid is 2.60e-03, so the cap "
    "on the tightest cell here is 5 x 2.60e-03 = 1.30e-02 against half-widths of order 1e-06. "
    "A reader who re-runs this grid with the ceiling raised will get numbers whose only gate "
    "bound is 5 Q, and must read the published interval and the closed-form secondary "
    "instead of the gate list.")},
  {"flag": "the engine can still pass an error PROPORTIONAL TO the drive rate, up to about "
           "4.7 Q, and for the peak-speed secondary nothing in the record brackets it",
   "detail": (
    "The engine's own third-round measurement, reproduced in its docstring: an error "
    "proportional to q is a perfectly first-order sequence, so no convergence-order check, no "
    "Richardson check and no ladder-step check can see it, and before the "
    "`quasistatic_residual_coefficient_max` cap such an error inflated the bar by exactly the "
    "factor it inflated the answer. With the cap at its default 5 the surviving window is "
    "measured: up to coefficient 8 on the force drop (2.633e-03 relative, 4.66 Q) and up to "
    "coefficient 7 on the peak speed (2.661e-03, 4.71 Q). For the PRIMARY observable -- which "
    "is the only quantity this study selects on -- the published interval brackets what the "
    "gate admits, because `widen_to` puts the closed form at one end of it, and this study's "
    "selection rule reads `high`, which IS the closed form. For the peak-speed SECONDARY it "
    "does not: a secondary carries no interval in this contract. This study uses no secondary "
    "in its selection, so the hole does not reach the answer here, but a study that selected "
    "on `peak_slip_speed_m_per_s` would inherit it unbracketed.")},
  {"flag": "the reviewer's pre-merge fixes are load-bearing for this study and every one of "
           "them is untested by this study's own data",
   "detail": (
    "Three review rounds added safeguards this study's records exercise on the healthy path "
    "only. (1) `agrees_with_the_quasistatic_closed_form` and "
    "`the_drive_rate_extrapolation_recovers_the_closed_form` report `not_applicable` -- which "
    "promotes escalation_required to True -- when the drive-rate ladder's measured convergence "
    "order is non-finite or outside tolerance, because their bar comes from that ladder; "
    "before that, reinstated by mutation and re-measured, a corrupted reported value inflates "
    "its own bar 27-fold. (2) Both bars' solver floors are taken from each ladder's coarser "
    "pair and capped at `tolerance_ladder_tolerance`. (3) The peak speed's tolerance ladder and "
    "its drive-rate ladder are gated at all -- `the_peak_speed_tolerance_ladder_converged`, "
    "`the_peak_speed_residual_is_first_order_in_the_drive_rate`, "
    "`the_peak_speed_drive_rate_extrapolation_recovers_the_closed_form`. (4) Both bars are "
    "capped at `quasistatic_residual_coefficient_max` x Q. NO cell in this study trips any of "
    "them: all 97 supported grid cells came back with escalation_required False and every one "
    "of those gates `passed`. So 97 clean cells are NOT evidence that any of the fixes works, "
    "and this study cannot be cited as their regression test; the mutation battery in the "
    "engine's own record is.")},
  {"flag": "one grid cell returned `inconclusive` and is published rather than dropped",
   "detail": (
    "mu_k/mu_s = 0.60 at zeta = 0.05 failed `the_tolerance_ladder_converged` on its "
    "monotone clause: the ladder's last step (1.92e-10) was larger than the one before it "
    "(7.1e-11) because at rtol 1e-12 it has reached round-off. The engine is right to "
    "refuse it. Its answer is 4.2e-06 relative from the closed form and is far outside both "
    "tiers, so the selection is untouched, but the grid is 97 answered cells and not 105.")},
  {"flag": "seven cells were REFUSED, and they are in the worst-juddering corner",
   "detail": (
    "All seven -- mu_k/mu_s of 0.30 and 0.40 at low damping -- failed "
    "`the_spring_stays_in_tension_until_the_mass_re_sticks`, an envelope gate: the "
    "tension-only spring would go slack before the mass re-sticks, so the bilateral-spring "
    "closed form no longer applies and the run is declined rather than extrapolated. That "
    "is the engine behaving correctly, and it means the design space is not uniformly "
    "covered: exactly the cells a designer would most want ruled out are the ones with no "
    "record. They are reported as unanswered, not as excluded.")},
  {"flag": "the judder tolerances are DECLARED, not derived",
   "detail": (
    "0.05 and 0.10 are design bars this study chose and fixed before the first job ran. "
    "Nothing in the engine and nothing here establishes that either is the right bar for "
    "any particular clamp, bolt or stage. Moving the bar moves the whole answer, and "
    "outputs/admissible_region.csv carries the conservative force drop for all 105 cells so "
    "a reader can move it. The 0.05 / 0.10 tiering is also why there are two "
    "specifications and not one.")},
  {"flag": "mu_k/mu_s is an input axis and no material is selected",
   "detail": (
    "This study measures no friction coefficient, looks none up, and defends none. It names "
    "a REQUIRED ratio -- 0.98 for tier A, 0.95 for tier B -- and stops. Hitting that ratio "
    "is a tribology and surface-finish problem outside this engine, and a required ratio of "
    "0.98 is a demanding specification: it says static and kinetic friction must be within "
    "2 percent of each other, which is a much stronger requirement than any of the individual "
    "coefficients being large or small. The engine's resolving power on the boundary, %.2e "
    "in the ratio, is four orders finer than anyone's knowledge of the input, so the "
    "boundary's location is input-limited, not solver-limited." % resolving)},
  {"flag": "a 1-DOF judder margin is not a connector",
   "detail": (
    "Every exclusion the engine declares applies to this selection in full: one degree of "
    "freedom and one contact; a two-coefficient Coulomb law with no rate-and-state branch, "
    "no velocity weakening, no Stribeck curve, no dwell-time dependence of mu_s and no "
    "contact compliance; a linear spring and linear viscous damping; quasi-static drive "
    "only; underdamped only; dry friction at constant normal load with no wear, no "
    "lubrication and no thermal softening; and a single deterministic slip event rather than "
    "a distribution over a rough interface. A real bolted joint has many modes and a rough, "
    "evolving interface, and the frictional instabilities engineers actually chase -- squeal, "
    "chatter, mode coupling -- need at least two coupled modes, which this engine does not "
    "have. What is selected is a judder margin for the lumped model, to be confronted with a "
    "real clamp on a bench before it means anything about hardware.")}],

 "claim_boundary": (
  "A FRICTION-PAIR AND DAMPING SPECIFICATION for a single-degree-of-freedom dry-friction "
  "clamp at two declared judder tiers, plus the admissible frontier, the excluded region, "
  "the refused region and the measured trade between the two knobs. The selected numbers "
  "are the conservative end of the engine's own one-sided interval, which is the "
  "quasi-static closed form; the integration establishes that the finite-drive answer lies "
  "below it, by at most 1.0086e-03 relative at the fastest drive tested here (the relative "
  "HALF-WIDTH there is 5.05e-04, half of that, because the interval is one-sided). NO "
  "MATERIAL IS "
  "SELECTED and no friction coefficient is measured, looked up or defended -- mu_k/mu_s is "
  "the design axis, and a required ratio of 0.98 or 0.95 is a specification handed back to "
  "tribology, not an answer from it. NO JUDDER TOLERANCE IS DERIVED: 0.05 and 0.10 are "
  "declared design bars. The model is one degree of freedom and one contact with a "
  "two-coefficient Coulomb law, a linear spring, linear viscous damping and a quasi-static "
  "drive: no rate-and-state friction, no velocity weakening, no contact compliance, no "
  "wear, no lubrication, no thermal softening, no normal-load modulation, no out-of-plane "
  "motion, no distribution over a rough interface, and NO STRUCTURAL FRICTIONAL "
  "INSTABILITY -- squeal, chatter and mode coupling need at least two coupled modes and "
  "this engine has one coordinate. Nothing here speaks to loosening, fatigue or wear life "
  "under repeated slip, and nothing here is validated against a measurement: the engine's "
  "own model_validity block says experimental validation not performed, and the only "
  "confrontation any record contains is against a closed form the same engine derives. "
  "Seven of the 105 grid cells -- the lowest friction ratios at low damping, which is where "
  "the judder is worst -- are UNANSWERED rather than excluded, because the engine refuses "
  "them; one more is inconclusive. At the admissible boundary the selection is limited by "
  "knowledge of the friction ratio, which is four orders of magnitude coarser than the "
  "engine's interval, so candidates within ordinary coefficient scatter of the boundary are "
  "a tie and this study publishes them as one."),

 "engine_evidence": [
  evidence("A_r0p98_z0p01", "decision_path",
           "the selected tier A specification at the LEAST damped end of the admissible "
           "range, mu_k/mu_s = 0.98 and zeta = 0.01: conservative force drop %.6f against "
           "the 0.05 bar. This is the worst case of the selected specification over damping, "
           "which is what makes the damping requirement 'none'"
           % loosest_a["high"]),
  evidence("A_r0p98_z0p5", "decision_path",
           "the same specification at the most damped end, zeta = 0.50: conservative force "
           "drop %.6f, the best cell in the study and the top of the ranked tier A frontier"
           % top["high"]),
  evidence("A_r0p96_z0p5", "decision_path",
           "the damping-relaxed tier A alternative: mu_k/mu_s = 0.96 clears tier A at %.6f "
           "but ONLY at zeta = 0.50, which is why the selection prefers the one-knob "
           "specification at 0.98 over a two-knob build at 0.96"
           % cell("A_r0p96_z0p5")["high"]),
  evidence("A_r0p95_z0p05", "decision_path",
           "the selected tier B specification and this study's reference cell: conservative "
           "force drop %.6f against the 0.10 bar, interval half-width %.4e, which is the "
           "%.2e in mu_k/mu_s that the whole selection margin is quoted against"
           % (ref["high"], ref["half_width"], resolving)),
  evidence("B_r0p973_z0p05", "decision_path",
           "the tier A boundary, excluded side: mu_k/mu_s = 0.97300 at zeta = 0.05 gives "
           "%.7f, above the 0.05 bar. Integrated, not interpolated"
           % cell("B_r0p973_z0p05")["high"]),
  evidence("B_r0p9732_z0p05", "decision_path",
           "the tier A boundary, admitted side: mu_k/mu_s = 0.97320 gives %.7f. The two "
           "together bracket the boundary at 0.973038 and separate it by %.0f interval "
           "half-widths"
           % (cell("B_r0p9732_z0p05")["high"],
              abs(cell("B_r0p973_z0p05")["high"] - cell("B_r0p9732_z0p05")["high"])
              / ref["half_width"])),
  evidence("B_r0p946_z0p05", "decision_path",
           "the tier B boundary, excluded side: mu_k/mu_s = 0.94600 at zeta = 0.05 gives "
           "%.7f, just above the 0.10 bar" % cell("B_r0p946_z0p05")["high"]),
  evidence("B_r0p9461_z0p05", "decision_path",
           "the tier B boundary, admitted side: mu_k/mu_s = 0.94610 gives %.7f, bracketing "
           "the boundary at 0.946076" % cell("B_r0p9461_z0p05")["high"]),
  evidence("B_r0p914_z0p5", "decision_path",
           "the one record in this study whose distance to a tier bar is smaller than its "
           "own interval half-width: integrated %.10f, `low` %.10f, both above the 0.10 "
           "bar, while value - half_width = %.10f is below it. Excluded, and the "
           "one-sidedness of the interval is what decides it"
           % (flip[2], flip[4], flip[3])),
  evidence("C_mus0p15", "independent_validation",
           "mu_static 0.15 at the same mu_k/mu_s = 0.95 and zeta = 0.05: closed form "
           "identical to the reference cell's to the last bit, integrated value different, "
           "quasi-static number 4x larger. Half of the measurement that mu_k/mu_s is the "
           "design axis and the absolute coefficients are a scale choice"),
  evidence("C_mus1p2", "independent_validation",
           "mu_static 1.20, the other end of a factor 8: same closed form to the last bit, "
           "quasi-static number 8x smaller than at 0.15 and the published half-width 8x "
           "narrower with it"),
  evidence("D_v1em07", "independent_validation",
           "drive velocity 1e-7 m/s at the reference cell: half-width %.4e, a tenth of the "
           "reference cell's. The interval is first order in the drive rate, so it is the "
           "quasi-static residual and not solver error"
           % cell("D_v1em07")["half_width"]),
  evidence("D_v3em05", "independent_validation",
           "drive velocity 3e-5 m/s, the fastest drive that stays inside the engine's "
           "default quasi-static ceiling at Q = %.3e: half-width %.4e, which is 5.05e-04 of "
           "the value, and the closed form the selection is made on is unchanged. This is the "
           "largest finite-drive correction anywhere in this study, and the CORRECTION is "
           "%.4e relative (%.17g against a closed form of %.17g) -- twice the half-width, "
           "because the interval is one-sided with low == value"
           % (cell("D_v3em05")["quasistatic_number"], cell("D_v3em05")["half_width"],
              abs(cell("D_v3em05")["value"]
                  - cell("D_v3em05")["closed_form"])
              / cell("D_v3em05")["closed_form"],
              cell("D_v3em05")["value"],
              cell("D_v3em05")["closed_form"])),
  evidence("A_r0p3_z0p05", "negative_control",
           "mu_k/mu_s = 0.30 at zeta = 0.05 is REFUSED out_of_scope on "
           "`the_spring_stays_in_tension_until_the_mass_re_sticks`, with no observable. One "
           "of the seven cells this study reports as unanswered rather than excluded"),
  evidence("A_r0p6_z0p05", "negative_control",
           "mu_k/mu_s = 0.60 at zeta = 0.05 is `inconclusive`: its tolerance ladder stopped "
           "shrinking at round-off and `the_tolerance_ladder_converged` failed. The engine "
           "declines to certify a converged answer it cannot demonstrate is converged"),
  evidence("E_overdamped_z1p20", "negative_control",
           "zeta = 1.20 is refused on `the_oscillator_is_underdamped`: at zeta >= 1 there is "
           "no slip EVENT, so the observable does not exist rather than being inaccurate. "
           "Run on purpose, to show the damping axis has a hard end and the engine names it"),
  evidence("E_no_stick_slip_r1p00", "negative_control",
           "mu_k = mu_s is refused on `kinetic_friction_is_below_static`: the far end of the "
           "design axis, where the ideal friction pair would sit, is where stick-slip "
           "ceases to exist at all and the engine has nothing to measure"),
  evidence("E_too_fast_v1em3", "negative_control",
           "drive velocity 1e-3 m/s is refused on `the_drive_is_quasi_static`: Q above the "
           "declared ceiling, so the engine declines rather than extrapolating into the "
           "continuous-sliding branch it does not model")],
}

decision["decision_sha256"] = digest(decision)
out = os.path.join(STUDY, "outputs", "decision.json")
with open(out, "w", encoding="utf-8") as handle:
    json.dump(decision, handle, indent=1, sort_keys=False)
    handle.write("\n")
print("wrote", out)
