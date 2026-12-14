#!/usr/bin/env python3
"""Re-derive this study's selection from its own engine records, and check it.

Registered as this study's `verification` command, so it has to resolve and it has to
exercise the claims rather than restate them. Run with `--write` it regenerates
`outputs/admissible_region.csv` and `outputs/ANALYSIS.json`; run with no argument -- which
is how it is registered -- it recomputes everything and compares against what is on disk,
so a hand-edited output or a tampered decision fails.

Ten checks, every one of which can fail:

  1.  every record passes `contract.verify`, carries this engine's identity and this
      engine's observable
  2.  THE PUBLISHED INTERVAL IS ONE-SIDED on every supported record: `low` is the reported
      value and `high` is the engine's own closed-form secondary. This is the engine
      reviewer's Problem 2, and it is checked here rather than trusted, because this
      study's whole selection rule is built on it
  3.  the admissible sets at both declared tiers reproduce from the records, and match
      outputs/admissible_region.csv and the counts in outputs/decision.json
  4.  the excluded and refused cells reproduce, and the refusals failed the gate the
      decision says they failed
  5.  the boundary friction ratios reproduce from the leg-B refinement records
  6.  leg C: the closed form is EXACTLY invariant to mu_static at fixed mu_k/mu_s while the
      integrated value is not, and the quasi-static number scales as 1/mu_static -- which
      is what makes mu_k/mu_s the design axis rather than an assumption
  7.  leg D: the published half-width is first order in the drive velocity
  8.  the engine's own resolving power in mu_k/mu_s, derived from the published interval,
      is what the decision claims
  9.  the ONE cell where reading the interval symmetrically instead of as low/high would
      flip an admission decision is the cell the decision names
  10. outputs/decision.json's `decision_sha256` is its own digest
"""
from __future__ import annotations

import csv
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = os.path.dirname(HERE)
LANE = os.path.dirname(os.path.dirname(STUDY))
sys.path.insert(0, os.path.join(LANE, "src"))
from contract import digest, verify as verify_record        # noqa: E402

ENGINE = "stick_slip_1dof"
OBSERVABLE = "stick_slip_force_drop_ratio"
TIER_A = 0.05
TIER_B = 0.10
WRITE = "--write" in sys.argv[1:]

fails = []


def check(label, ok, detail=""):
    print("  %-64s %s%s" % (label, "PASS" if ok else "FAIL",
                            "" if ok else "  -- " + detail))
    if not ok:
        fails.append(label)


def load(leg):
    out = []
    for path in sorted(glob.glob(os.path.join(STUDY, "results", leg, "*.json"))):
        with open(path, encoding="utf-8") as handle:
            out.append((path, json.load(handle)))
    return out


def cell_of(record):
    supplied = record["request"]["supplied"]
    return {
        "case_id": record.get("case_id", ""),
        "mu_static": supplied["mu_static"],
        "mu_kinetic": supplied["mu_kinetic"],
        "friction_ratio": supplied["mu_kinetic"] / supplied["mu_static"],
        "damping_ratio": supplied["damping_ratio"],
        "drive_velocity_m_per_s": supplied["drive_velocity_m_per_s"],
        "verdict": record["verdict"],
        "value": record["observable"]["value"],
        "low": record["observable"]["uncertainty"].get("low"),
        "high": record["observable"]["uncertainty"].get("high"),
        "half_width": record["observable"]["uncertainty"].get("half_width"),
        "ladder_span": abs(record["observable"]["uncertainty"].get("ladder_high", 0.0)
                           - record["observable"]["uncertainty"].get("ladder_low", 0.0)),
        "uncertainty_kind": record["observable"]["uncertainty"]["kind"],
        "secondary": {s["name"]: s["value"] for s in record["secondary_observables"]},
        "failed_gates": [g["name"] for g in record["gates"] if g["status"] == "failed"],
        "escalation_required": record["recommended_next_action"]["escalation_required"],
    }


legs = {name: load(name) for name in (
    "A_friction_damping_grid", "B_boundary_refinement", "C_scale_invariance",
    "D_drive_rate_sensitivity", "E_refusals")}
records = [(p, r) for rows in legs.values() for (p, r) in rows]

print("1. record integrity and identity")
bad_hash = [os.path.basename(p) for p, r in records if not verify_record(r)]
check("every record passes contract.verify (%d records)" % len(records),
      not bad_hash and len(records) >= 125, "%d failed: %s" % (len(bad_hash), bad_hash[:3]))
wrong_engine = [os.path.basename(p) for p, r in records
                if r.get("engine", {}).get("id") != ENGINE]
check("every record is a %s record" % ENGINE, not wrong_engine, str(wrong_engine[:3]))
wrong_obs = [os.path.basename(p) for p, r in records
             if r["observable"]["name"] != OBSERVABLE]
check("every record carries the %s observable" % OBSERVABLE, not wrong_obs,
      str(wrong_obs[:3]))

cells = [cell_of(r) for _, r in records]
by_case = {c["case_id"]: c for c in cells}
grid = [cell_of(r) for _, r in legs["A_friction_damping_grid"]]
supported = [c for c in cells if c["verdict"] == "supported"]

print("2. the published interval is ONE-SIDED, on every supported record")
# What one-sided means here, precisely, measured rather than assumed: `high` IS the
# engine's own closed form, to the last bit; `low` is the lower of the two published
# integrator rungs, which sits within one ladder step of the reported value. So the whole
# width lies ABOVE the reported value and essentially none of it below, and
# `value +/- half_width` is a band that is half outside the interval.
not_one_sided, wrong_kind, asymmetry = [], [], []
for c in supported:
    if c["uncertainty_kind"] != "discretization_interval":
        wrong_kind.append(c["case_id"])
    closed = c["secondary"]["closed_form_force_drop_ratio"]
    below = c["value"] - c["low"]
    above = c["high"] - c["value"]
    if abs(c["high"] - closed) > 1e-15 * abs(closed) + 1e-18:
        not_one_sided.append(c["case_id"] + ":high!=closed_form")
    elif below < 0.0 or below > c["ladder_span"] * 1.000001 + 1e-18:
        # `low` is the lower of the two published integrator rungs, so the reported value
        # can sit at most one full ladder span above it -- and that span is the
        # integrator's own error, 1e-12-ish, not the interval's width.
        not_one_sided.append(c["case_id"] + ":low is not an integrator rung")
    elif not above > 0.0:
        not_one_sided.append(c["case_id"] + ":degenerate")
    else:
        asymmetry.append((above / max(below, 1e-300), c["case_id"]))
check("interval is the engine's measured discretization ladder", not wrong_kind,
      str(wrong_kind[:3]))
check("high == the closed form and the whole width sits above the reported value, "
      "on all %d supported records" % len(supported), not not_one_sided,
      str(not_one_sided[:3]))
worst = min(asymmetry) if asymmetry else (0.0, "")
check("even on the least asymmetric record the width above the value is >= 1000x the "
      "width below it (measured minimum %.4g, at %s)" % worst, worst[0] >= 1000.0)
# The integrated answer is ALWAYS below the quasi-static limit: that sign is why `high` is
# the conservative design number, and it is measured here rather than argued.
below = [c["case_id"] for c in supported
         if c["value"] > c["secondary"]["closed_form_force_drop_ratio"]]
check("the integrated drop is below the closed form on every supported record", not below,
      str(below[:3]))

print("3. the admissible region reproduces")


def admissible(rows, tier):
    return sorted(
        (round(c["friction_ratio"], 6), round(c["damping_ratio"], 6)) for c in rows
        if c["verdict"] == "supported" and c["high"] <= tier)


grid_supported = [c for c in grid if c["verdict"] == "supported"]
adm_a = admissible(grid, TIER_A)
adm_b = admissible(grid, TIER_B)
check("grid is 105 cells", len(grid) == 105, "%d" % len(grid))
check("tier A (drop <= %.2f) admits 8 grid cells" % TIER_A, len(adm_a) == 8,
      "%d: %s" % (len(adm_a), adm_a))
check("tier B (drop <= %.2f) admits 34 grid cells" % TIER_B, len(adm_b) == 34,
      "%d: %s" % (len(adm_b), adm_b))
check("tier A admits mu_k/mu_s = 0.98 at every damping target, plus 0.96 at zeta = 0.50",
      adm_a == sorted([(0.98, z) for z in (0.01, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5)]
                      + [(0.96, 0.5)]), str(adm_a))
check("tier A admits nothing at mu_k/mu_s <= 0.95",
      not [p for p in adm_a if p[0] <= 0.95], str(adm_a))
check("tier B admits nothing at mu_k/mu_s <= 0.92 except zeta = 0.50",
      not [p for p in adm_b if p[0] <= 0.92 and p[1] < 0.5], str(adm_b))

print("4. the excluded and the refused are separate, and named")
refused = [c for c in grid if c["verdict"] == "out_of_scope"]
inconclusive = [c for c in grid if c["verdict"] == "inconclusive"]
check("7 grid cells are refused as out_of_scope", len(refused) == 7,
      "%d" % len(refused))
check("every refused grid cell failed the tension-only-spring gate",
      all(c["failed_gates"] == ["the_spring_stays_in_tension_until_the_mass_re_sticks"]
          for c in refused), str([c["failed_gates"] for c in refused][:2]))
check("every refused grid cell is at mu_k/mu_s <= 0.40",
      all(c["friction_ratio"] <= 0.4000001 for c in refused),
      str(sorted({round(c["friction_ratio"], 4) for c in refused})))
check("exactly 1 grid cell is inconclusive, and it is mu_k/mu_s = 0.60, zeta = 0.05",
      len(inconclusive) == 1
      and abs(inconclusive[0]["friction_ratio"] - 0.6) < 1e-9
      and inconclusive[0]["damping_ratio"] == 0.05,
      str([(c["friction_ratio"], c["damping_ratio"]) for c in inconclusive]))
check("that cell's failure is its tolerance ladder, not its physics",
      inconclusive and inconclusive[0]["failed_gates"] == ["the_tolerance_ladder_converged"],
      str(inconclusive[0]["failed_gates"] if inconclusive else None))
check("no grid cell was contradicted",
      not [c for c in grid if c["verdict"] == "contradicted"])
check("every supported grid cell came back with escalation_required False",
      not [c for c in grid_supported if c["escalation_required"]])
# The three deliberate refusals in leg E.
leg_e = {c["case_id"]: c for c in cells if c["case_id"].startswith("E_")}
for case, gate_name in (("E_overdamped_z1p20", "the_oscillator_is_underdamped"),
                        ("E_no_stick_slip_r1p00", "kinetic_friction_is_below_static"),
                        ("E_too_fast_v1em3", "the_drive_is_quasi_static")):
    c = leg_e.get(case)
    check("%s is refused by %s" % (case, gate_name),
          c is not None and c["verdict"] == "out_of_scope"
          and gate_name in c["failed_gates"], str(c and c["failed_gates"]))

print("5. the boundary friction ratios reproduce from the refinement leg")
refine = [cell_of(r) for _, r in legs["B_boundary_refinement"]]


def boundary(rows, zeta, tier):
    """Largest ratio still excluded and smallest ratio admitted, at this damping."""
    here = sorted((round(c["friction_ratio"], 6), c["high"]) for c in rows
                  if abs(c["damping_ratio"] - zeta) < 1e-12
                  and c["verdict"] == "supported"
                  and abs(c["high"] - tier) / tier < 0.02)
    out, adm = None, None
    for ratio, high in here:
        if high > tier:
            out = ratio
        elif adm is None:
            adm = ratio
    return out, adm


b05_out, b05_adm = boundary(refine, 0.05, TIER_B)
b50_out, b50_adm = boundary(refine, 0.50, TIER_B)
a05_out, a05_adm = boundary(refine, 0.05, TIER_A)
check("tier B boundary at zeta = 0.05 is bracketed by 0.94600 / 0.94610",
      (b05_out, b05_adm) == (0.946, 0.9461), "%s / %s" % (b05_out, b05_adm))
check("tier B boundary at zeta = 0.50 is bracketed by 0.91400 / 0.91420",
      (b50_out, b50_adm) == (0.914, 0.9142), "%s / %s" % (b50_out, b50_adm))
check("tier A boundary at zeta = 0.05 is bracketed by 0.97300 / 0.97320",
      (a05_out, a05_adm) == (0.973, 0.9732), "%s / %s" % (a05_out, a05_adm))
# The trade between the two knobs, over the span the REFINEMENT leg actually brackets:
# zeta 0.05 -> 0.50, which is a TEN-fold change in damping, not fifty. An earlier version of
# this block computed exactly this difference and `build_decision.py` published it under the
# label `required_ratio_relaxation_from_50x_damping`, beside a tier-A sibling computed over
# zeta 0.01 -> 0.50 -- two spans under one label. The 50x span is now published from the
# interpolated required-ratio table in build_decision.py, where both tiers use the same span.
relax_10x = b05_adm - b50_adm
check("raising zeta from 0.05 to 0.50, a TEN-fold change, relaxes the tier-B required ratio "
      "by 0.0319, not more",
      0.031 < relax_10x < 0.033, "%.5f" % relax_10x)
d_lo = [c for c in grid if abs(c["damping_ratio"] - 0.01) < 1e-12
        and abs(c["friction_ratio"] - 0.5) < 1e-9][0]
d_hi = [c for c in grid if abs(c["damping_ratio"] - 0.5) < 1e-12
        and abs(c["friction_ratio"] - 0.5) < 1e-9][0]
damping_lever = (d_lo["secondary"]["quasistatic_damping_factor"]
                 / d_hi["secondary"]["quasistatic_damping_factor"])
check("the whole damping lever, zeta 0.01 -> 0.50, is a factor 1.693 on the drop",
      abs(damping_lever - 1.6931) < 5e-4, "%.5f" % damping_lever)

print("6. leg C: the design number depends on the RATIO and nothing else")
scale = sorted(((c["mu_static"], c) for c in
                (cell_of(r) for _, r in legs["C_scale_invariance"])))
closed_forms = [c["secondary"]["closed_form_force_drop_ratio"] for _, c in scale]
spread_closed = max(closed_forms) - min(closed_forms)
integrated = [c["value"] for _, c in scale]
spread_int = max(integrated) - min(integrated)
check("4 runs at mu_static 0.15 / 0.30 / 0.60 / 1.20, same ratio and damping",
      [mu for mu, _ in scale] == [0.15, 0.3, 0.6, 1.2], str([mu for mu, _ in scale]))
check("the closed form is identical across them to the last bit", spread_closed == 0.0,
      "spread %.3e" % spread_closed)
check("the integrated value is NOT identical, and moves by ~1e-5",
      5e-6 < spread_int < 5e-5, "spread %.3e" % spread_int)
qs = [c["secondary"]["quasistatic_number"] for _, c in scale]
ok_scaling = all(abs(qs[i] * scale[i][0] / (qs[-1] * scale[-1][0]) - 1.0) < 1e-9
                 for i in range(len(qs)))
check("the quasi-static number scales exactly as 1/mu_static", ok_scaling,
      str(["%.4e" % q for q in qs]))
hw_scaling = all(abs(c["half_width"] * mu / (scale[-1][1]["half_width"] * 1.2) - 1.0) < 2e-3
                 for mu, c in scale)
check("so does the published half-width", hw_scaling,
      str(["%.4e" % c["half_width"] for _, c in scale]))

print("7. leg D: the published half-width is first order in the drive velocity")
drive = sorted(((c["drive_velocity_m_per_s"], c) for c in
                (cell_of(r) for _, r in legs["D_drive_rate_sensitivity"])))
coeff = [c["half_width"] / v for v, c in drive]
check("4 drive velocities from 1e-7 to 3e-5 m/s, all supported",
      len(drive) == 4 and all(c["verdict"] == "supported" for _, c in drive))
check("half_width / v is constant to 1 %% over 300x of drive velocity",
      (max(coeff) - min(coeff)) / min(coeff) < 0.011,
      "%.4f spread, %s" % ((max(coeff) - min(coeff)) / min(coeff),
                           ["%.4g" % x for x in coeff]))
closed_drive = {c["secondary"]["closed_form_force_drop_ratio"] for _, c in drive}
check("and the closed form -- the number the selection is made on -- does not move at all",
      len(closed_drive) == 1, str(closed_drive))

print("8. what the engine's own interval is worth, in mu_k/mu_s")
ref = by_case["A_r0p95_z0p05"]
# dr/d(mu_k/mu_s) = -2 D(zeta), read off the engine's own damping-factor secondary.
slope = 2.0 * ref["secondary"]["quasistatic_damping_factor"]
resolving = ref["half_width"] / slope
check("at the reference cell the interval half-width is 1.546e-06 on the drop",
      abs(ref["half_width"] - 1.5459e-06) < 1e-9, "%.6e" % ref["half_width"])
check("which is 8.3e-07 in mu_k/mu_s -- the solver's whole contribution to the boundary",
      8.0e-7 < resolving < 8.6e-7, "%.3e" % resolving)
step = abs(by_case["B_r0p946_z0p05"]["high"] - by_case["B_r0p9461_z0p05"]["high"])
check("a 1e-04 step in mu_k/mu_s moves the drop by 120x that half-width",
      110 < step / ref["half_width"] < 130, "%.1f" % (step / ref["half_width"]))

print("9. the ONE cell the one-sidedness decides")
flips = []
for c in supported:
    for tier in (TIER_A, TIER_B):
        symmetric = c["value"] - c["half_width"]
        if symmetric <= tier < c["low"]:
            flips.append((c["case_id"], tier, c["value"], symmetric, c["low"]))
check("exactly one record in this study would be admitted by reading the interval as "
      "value +/- half_width and is excluded by reading it as low/high", len(flips) == 1,
      str(flips))
check("and it is mu_k/mu_s = 0.91400 at zeta = 0.50, against tier B",
      len(flips) == 1 and flips[0][0] == "B_r0p914_z0p5" and flips[0][1] == TIER_B,
      str(flips))

print("10. the outputs on disk are the ones these records imply")
csv_path = os.path.join(STUDY, "outputs", "admissible_region.csv")
analysis_path = os.path.join(STUDY, "outputs", "ANALYSIS.json")
FIELDS = ["case_id", "friction_ratio", "damping_ratio", "verdict",
          "integrated_force_drop_ratio", "interval_low", "interval_high",
          "interval_half_width", "closed_form_force_drop_ratio", "quasistatic_number",
          "admissible_tier_A", "admissible_tier_B", "failed_gates"]


def csv_rows():
    rows = []
    for c in sorted(grid, key=lambda c: (c["friction_ratio"], c["damping_ratio"])):
        sup = c["verdict"] == "supported"
        rows.append({
            "case_id": c["case_id"],
            "friction_ratio": "%.6g" % c["friction_ratio"],
            "damping_ratio": "%.6g" % c["damping_ratio"],
            "verdict": c["verdict"],
            "integrated_force_drop_ratio": "" if c["value"] is None else "%.12g" % c["value"],
            "interval_low": "" if c["low"] is None else "%.12g" % c["low"],
            "interval_high": "" if c["high"] is None else "%.12g" % c["high"],
            "interval_half_width": ("" if c["half_width"] is None
                                    else "%.6g" % c["half_width"]),
            "closed_form_force_drop_ratio": (
                "%.12g" % c["secondary"]["closed_form_force_drop_ratio"]
                if "closed_form_force_drop_ratio" in c["secondary"] else ""),
            "quasistatic_number": ("%.6g" % c["secondary"]["quasistatic_number"]
                                   if c["secondary"].get("quasistatic_number") else ""),
            "admissible_tier_A": str(bool(sup and c["high"] <= TIER_A)).lower(),
            "admissible_tier_B": str(bool(sup and c["high"] <= TIER_B)).lower(),
            "failed_gates": ";".join(c["failed_gates"]),
        })
    return rows


analysis = {
    "schema": "physroute.stick_slip_connector_margin_analysis.v1",
    "records": len(records),
    "grid_cells": len(grid),
    "grid_supported": len(grid_supported),
    "grid_refused_out_of_scope": len(refused),
    "grid_inconclusive": len(inconclusive),
    "tier_A_tolerance": TIER_A,
    "tier_B_tolerance": TIER_B,
    "tier_A_admissible_cells": [list(p) for p in adm_a],
    "tier_B_admissible_cells": [list(p) for p in adm_b],
    "boundary_ratio_brackets": {
        "tier_B_zeta_0.05": [b05_out, b05_adm],
        "tier_B_zeta_0.50": [b50_out, b50_adm],
        "tier_A_zeta_0.05": [a05_out, a05_adm],
    },
    "required_ratio_relaxation_tier_B_zeta_0p05_to_0p50_10x": round(relax_10x, 6),
    "whole_damping_lever_on_the_drop": round(damping_lever, 6),
    "reference_cell_half_width": ref["half_width"],
    "solver_resolving_power_in_friction_ratio": resolving,
    "drive_rate_half_width_per_metre_per_second": [round(x, 6) for x in coeff],
    "one_sidedness_flips": [list(f) for f in flips],
    "least_asymmetric_record": [round(worst[0], 1), worst[1]],
}
if WRITE:
    os.makedirs(os.path.join(STUDY, "outputs"), exist_ok=True)
    with open(csv_path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(csv_rows())
    with open(analysis_path, "w", encoding="utf-8") as handle:
        json.dump(analysis, handle, indent=1, sort_keys=True)
        handle.write("\n")
    print("  wrote %s and %s" % (csv_path, analysis_path))
else:
    on_disk = list(csv.DictReader(open(csv_path, encoding="utf-8")))
    check("admissible_region.csv matches the records", on_disk == csv_rows(),
          "%d rows on disk" % len(on_disk))
    with open(analysis_path, encoding="utf-8") as handle:
        stored = json.load(handle)
    check("ANALYSIS.json matches the records",
          json.loads(json.dumps(stored, sort_keys=True))
          == json.loads(json.dumps(analysis, sort_keys=True)),
          "differs at: %s" % sorted(k for k in set(stored) | set(analysis)
                                    if stored.get(k) != analysis.get(k)))

decision_path = os.path.join(STUDY, "outputs", "decision.json")
if os.path.exists(decision_path):
    with open(decision_path, encoding="utf-8") as handle:
        decision = json.load(handle)
    body = {k: v for k, v in decision.items() if k != "decision_sha256"}
    check("decision.json's decision_sha256 is its own digest",
          decision.get("decision_sha256") == digest(body))
    sel = decision.get("selected_design", {})
    # The published frontiers must BE the admissible sets these records imply -- same cells,
    # same conservative numbers, and the tier A one in the ranked order it claims.
    pub_a = [(round(row["mu_k_over_mu_s"], 6), round(row["damping_ratio"], 6))
             for row in sel.get("tier_A_admissible_frontier_ranked", [])]
    pub_b = [(round(row["mu_k_over_mu_s"], 6), round(row["damping_ratio"], 6))
             for row in sel.get("tier_B_admissible_frontier", [])]
    check("decision.json's tier A frontier is the admissible set, and is ranked",
          sorted(pub_a) == adm_a
          and [row["conservative_force_drop_ratio"]
               for row in sel["tier_A_admissible_frontier_ranked"]]
          == sorted(row["conservative_force_drop_ratio"]
                    for row in sel["tier_A_admissible_frontier_ranked"]),
          "%d published vs %d derived" % (len(pub_a), len(adm_a)))
    check("decision.json's tier B frontier is the admissible set",
          sorted(pub_b) == adm_b,
          "%d published vs %d derived" % (len(pub_b), len(adm_b)))
    by_cell = {(round(c["friction_ratio"], 6), round(c["damping_ratio"], 6)): c
               for c in grid}
    wrong = [p for row, p in
             [(row, (round(row["mu_k_over_mu_s"], 6), round(row["damping_ratio"], 6)))
              for row in sel.get("tier_A_admissible_frontier_ranked", [])
              + sel.get("tier_B_admissible_frontier", [])]
             if row["conservative_force_drop_ratio"] != by_cell[p]["high"]]
    check("every conservative number the decision publishes is the record's `high`",
          not wrong, str(wrong[:3]))
    check("the decision's excluded counts match the records",
          sel["what_is_excluded"]["supported_but_excluded_at_tier_A"]
          == len(grid_supported) - len(adm_a)
          and sel["what_is_excluded"]["supported_but_excluded_at_tier_B"]
          == len(grid_supported) - len(adm_b))
    check("the decision's refusal and inconclusive counts match the records",
          sel["refused_rather_than_excluded"]["count"] == len(refused)
          and sel["one_cell_returned_inconclusive"]["record"].endswith(
              "A_r0p6_z0p05.json"))
    check("the decision's boundary table is the one the records imply",
          all(abs(sel["the_admissible_boundary_in_mu_k_over_mu_s"]["tier_B"]["zeta_0.05"]
                  - 0.946076) < 5e-7 for _ in (0,))
          and abs(sel["the_admissible_boundary_in_mu_k_over_mu_s"]["tier_A"]["zeta_0.05"]
                  - 0.973038) < 5e-7,
          str(sel["the_admissible_boundary_in_mu_k_over_mu_s"]))
    margin = decision["selection_margin"]
    check("the decision quotes the reference cell's own half-width",
          margin["reference_half_width_on_the_force_drop_ratio"] == ref["half_width"])
    check("and the resolving power this script re-derives",
          abs(margin["the_same_interval_expressed_on_the_design_axis"]["value"]
              - resolving) < 1e-18)
    check("the decision names the same one-sidedness cell",
          margin["the_one_record_the_interval_shape_decides"]["record"].endswith(
              "B_r0p914_z0p5.json") and len(flips) == 1)
    check("risk_flags is a non-empty list naming the reviewer's one-sided interval and the "
          "raised-ceiling hole",
          isinstance(decision.get("risk_flags"), list)
          and len(decision["risk_flags"]) >= 5
          and any("ONE-SIDED" in f["flag"] for f in decision["risk_flags"])
          and any("quasistatic_number_max" in f["flag"] for f in decision["risk_flags"]))
    # Every registered evidence record must exist, hash, and be one of ours.
    ev = decision.get("engine_evidence", [])
    import hashlib
    bad_ev = []
    for item in ev:
        p = os.path.join(STUDY, item.get("record_path", ""))
        if not os.path.isfile(p):
            bad_ev.append(item.get("record_path"))
            continue
        with open(p, "rb") as handle:
            if hashlib.sha256(handle.read()).hexdigest() != item.get("sha256"):
                bad_ev.append(item.get("record_path") + ":hash")
    check("every engine_evidence record resolves and hashes (%d items)" % len(ev),
          not bad_ev and len(ev) >= 8, str(bad_ev[:3]))
elif not WRITE:
    check("outputs/decision.json exists", False)

print()
if fails:
    print("FAILED %d of the checks: %s" % (len(fails), fails))
    raise SystemExit(1)
print("all checks passed")
