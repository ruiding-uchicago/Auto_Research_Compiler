#!/usr/bin/env python3
"""Build the batch request files for stick_slip_connector_margin.

Every parameter is supplied EXPLICITLY (never left to the engine default) so that
`request.supplied` in each record is the complete input binding the study registers.
"""
from __future__ import annotations
import json
import pathlib
import sys

OUT = pathlib.Path(sys.argv[1])

RIG = {
    "mass_kg": 1.0,
    "spring_stiffness_N_per_m": 100.0,
    "normal_load_N": 1.0,
    "drive_velocity_m_per_s": 1.0e-6,
    "slip_events": 3,
    "solver_rtol": 1.0e-6,
    "quasistatic_number_max": 0.02,
    "closed_form_tolerance_in_predicted_residuals": 2.0,
    "peak_speed_tolerance_in_predicted_residuals": 2.0,
    "energy_balance_tolerance": 1.0e-6,
    "tolerance_ladder_tolerance": 1.0e-6,
    "convergence_order_tolerance": 0.2,
    "extrapolation_tolerance_in_predicted_residuals": 2.0,
}

RATIOS = [0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.85, 0.90,
          0.92, 0.93, 0.94, 0.945, 0.95, 0.96, 0.98]
ZETAS = [0.01, 0.05, 0.10, 0.20, 0.30, 0.40, 0.50]
MU_S = 0.6


def cell(mu_s, ratio, zeta, extra=None):
    params = dict(RIG)
    params["mu_static"] = mu_s
    params["mu_kinetic"] = round(mu_s * ratio, 12)
    params["damping_ratio"] = zeta
    if extra:
        params.update(extra)
    return params


def tag(x):
    return ("%g" % x).replace(".", "p").replace("-", "m")


problems = []

# --- leg A: the friction-ratio x damping grid -------------------------------------
for ratio in RATIOS:
    for zeta in ZETAS:
        problems.append({
            "id": "A_r%s_z%s" % (tag(ratio), tag(zeta)),
            "engine": "stick_slip_1dof",
            "title": "friction ratio %.3f, damping ratio %.2f" % (ratio, zeta),
            "scenario": "leg A: admissible-region grid",
            "params": cell(MU_S, ratio, zeta),
        })

# --- leg B: refinement of the admissible boundary at two damping targets ----------
for zeta, ratios in ((0.05, [0.9455, 0.9460, 0.9461, 0.9462, 0.9465]),
                     (0.50, [0.9135, 0.9140, 0.9142, 0.9145]),
                     (0.05, [0.9727, 0.9730, 0.9732, 0.9735])):
    for ratio in ratios:
        problems.append({
            "id": "B_r%s_z%s" % (tag(ratio), tag(zeta)),
            "engine": "stick_slip_1dof",
            "title": "boundary refinement at ratio %.4f, damping %.2f" % (ratio, zeta),
            "scenario": "leg B: locate the admissible boundary",
            "params": cell(MU_S, ratio, zeta),
        })

# --- leg C: does the answer really depend on the RATIO only? ----------------------
for mu_s in (0.15, 0.30, 0.60, 1.20):
    problems.append({
        "id": "C_mus%s" % tag(mu_s),
        "engine": "stick_slip_1dof",
        "title": "same ratio 0.95 and damping 0.05 at mu_s = %.2f" % mu_s,
        "scenario": "leg C: scale invariance of the force-drop ratio",
        "params": cell(mu_s, 0.95, 0.05),
    })

# --- leg D: what a faster drive costs, inside the engine's own ceiling ------------
for v in (1.0e-7, 1.0e-6, 1.0e-5, 3.0e-5):
    problems.append({
        "id": "D_v%s" % tag(v),
        "engine": "stick_slip_1dof",
        "title": "ratio 0.95, damping 0.05, drive velocity %g m/s" % v,
        "scenario": "leg D: drive-rate sensitivity of the published interval",
        "params": cell(MU_S, 0.95, 0.05, {"drive_velocity_m_per_s": v}),
    })

# --- leg E: the refusals, run on purpose ------------------------------------------
# NOTE on E_slack_r0p30_z0p05, which is in this list and has no record in results/:
# its parameters are identical to leg A's A_r0p3_z0p05, so the lane produced a record whose
# every scientific field -- request, observable, gates, result_sha256 -- was byte-identical
# to that cell's, differing only in the batch-metadata `case_id`. It was dropped rather than
# stored twice; the refusal it was meant to document is documented by A_r0p3_z0p05, which
# the decision registers as a negative_control for exactly that reason. The entry is left in
# this list so that the list is the one that was actually submitted.
REFUSALS = [
    ("E_slack_r0p30_z0p05", cell(MU_S, 0.30, 0.05),
     "the spring would go slack before the mass re-sticks"),
    ("E_overdamped_z1p20", cell(MU_S, 0.95, 1.20), "zeta >= 1: no slip event exists"),
    ("E_no_stick_slip_r1p00", cell(MU_S, 1.00, 0.05), "mu_k >= mu_s: no stick-slip"),
    ("E_too_fast_v1em3", cell(MU_S, 0.95, 0.05, {"drive_velocity_m_per_s": 1.0e-3}),
     "Q above the declared quasi-static ceiling"),
]
for label, params, why in REFUSALS:
    problems.append({
        "id": label,
        "engine": "stick_slip_1dof",
        "title": why,
        "scenario": "leg E: refusals the engine must decline rather than extrapolate",
        "params": params,
    })

OUT.write_text(json.dumps({"problems": problems}, indent=1), encoding="utf-8")
print("%d problems -> %s" % (len(problems), OUT))
