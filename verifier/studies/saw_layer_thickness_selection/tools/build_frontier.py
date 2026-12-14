#!/usr/bin/env python3
"""Build outputs/layer_thickness_frontier.json from this study's own records.

Every number in the frontier comes out of a record under results/: the velocity, the
published interval, and the three-point stencil the thickness sensitivity is measured on.
Nothing is typed in here except the declared design frame (target velocity, IDT period,
design frequency), which PREREGISTERED.json fixed before the first job ran.

Run with the lane's own python from the study directory:
    python3 -B tools/build_frontier.py
"""
from __future__ import annotations

import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = os.path.dirname(HERE)
LANE = os.path.dirname(os.path.dirname(STUDY))
sys.path.insert(0, os.path.join(LANE, "src"))
from contract import verify as verify_record          # noqa: E402

TARGET_VELOCITY = 4000.0        # m/s, declared
IDT_PERIOD_M = 8.0e-6           # m, declared
DESIGN_FREQUENCY_HZ = 5.0e8     # Hz, = TARGET_VELOCITY / IDT_PERIOD_M
STENCIL_RATIO = 1.1 / 0.9       # the pre-registered f*h stencil

LAYER_NAMES = {0: "fused silica", 1: "aluminium", 3: "diamond", 4: "gold",
               6: "poly(methyl methacrylate)"}

LEG = {
    "silica": ("B_target_solve/OP_silica.json",
               "C_thickness_sensitivity/ST_silica_lo.json",
               "C_thickness_sensitivity/ST_silica_hi.json", 0),
    "aluminium": ("B_target_solve/OP_aluminium.json",
                  "C_thickness_sensitivity/ST_aluminium_lo.json",
                  "C_thickness_sensitivity/ST_aluminium_hi.json", 1),
    "gold": ("B_target_solve/OP_gold.json",
             "C_thickness_sensitivity/ST_gold_lo.json",
             "C_thickness_sensitivity/ST_gold_hi.json", 4),
}
CONTROL_DIAMOND = "B_target_solve/CTRL_diamond_stiffener.json"
PMMA_SUPPORTED = "B_target_solve/PMMA_last_supported.json"
PMMA_REFUSED = "E_boundary/PMMA_target_refused.json"
VALIDATION = "D_independent_validation/VAL_deep_truncation.json"


def load(rel: str) -> dict:
    path = os.path.join(STUDY, "results", rel)
    rec = json.load(open(path, encoding="utf-8"))
    if not verify_record(rec):
        raise SystemExit(f"{rel} fails contract.verify -- refusing to build on it")
    return rec


def point(rec: dict, rel: str) -> dict:
    obs = rec["observable"]
    unc = obs["uncertainty"]
    fh = float(rec["request"]["supplied"]["frequency_thickness_product_m_per_s"])
    return {
        "record": rel,
        "verdict": rec["verdict"],
        "frequency_thickness_product_m_per_s": fh,
        "film_thickness_nm": 1.0e9 * fh / DESIGN_FREQUENCY_HZ,
        "velocity_m_per_s": obs["value"],
        "half_width_m_per_s": unc.get("half_width"),
        "relative_half_width": unc.get("relative_half_width"),
        "uncertainty_kind": unc.get("kind"),
        "failed_gates": [g["name"] for g in rec["gates"] if g["status"] == "failed"],
    }


def main() -> int:
    candidates = []
    for name, (op_rel, lo_rel, hi_rel, code) in LEG.items():
        op, lo, hi = (point(load(r), r) for r in (op_rel, lo_rel, hi_rel))
        for p in (op, lo, hi):
            if p["verdict"] != "supported":
                raise SystemExit(f"{p['record']} is {p['verdict']}, not supported")
        # MEASURED logarithmic thickness sensitivity over the declared stencil.
        s = abs(math.log(hi["velocity_m_per_s"] / lo["velocity_m_per_s"])
                / math.log(STENCIL_RATIO))
        # Propagated from the engine's OWN published intervals on the two rungs, added
        # linearly because these are intervals and not standard deviations.
        ds = ((hi["half_width_m_per_s"] / hi["velocity_m_per_s"]
               + lo["half_width_m_per_s"] / lo["velocity_m_per_s"])
              / math.log(STENCIL_RATIO))
        dv_dfh = ((hi["velocity_m_per_s"] - lo["velocity_m_per_s"])
                  / (hi["frequency_thickness_product_m_per_s"]
                     - lo["frequency_thickness_product_m_per_s"]))
        dv_dh_per_nm = dv_dfh * DESIGN_FREQUENCY_HZ * 1.0e-9
        candidates.append({
            "layer_code": code,
            "layer_name": LAYER_NAMES[code],
            "status": "on_frontier",
            "operating_point": op,
            "stencil": [lo, hi],
            "target_residual_m_per_s": op["velocity_m_per_s"] - TARGET_VELOCITY,
            "log_thickness_sensitivity": s,
            "log_thickness_sensitivity_interval": ds,
            "dv_dh_m_per_s_per_nm": dv_dh_per_nm,
            "thickness_change_for_one_published_half_width_nm":
                abs(op["half_width_m_per_s"] / dv_dh_per_nm),
            # 0.1 % of the design frequency is 500 kHz at 500 MHz. Reported for BOTH
            # tolerance models, because that is where the two rankings disagree.
            "relative_thickness_budget_for_0p1pct_frequency_error": 0.001 / s,
            "absolute_thickness_budget_for_0p1pct_frequency_error_nm":
                0.001 * TARGET_VELOCITY / abs(dv_dh_per_nm),
        })

    diamond = load(CONTROL_DIAMOND)
    dia = point(diamond, CONTROL_DIAMOND)
    dia_bare = diamond["diagnostics"]["bare_substrate_rayleigh_velocity_m_per_s"]
    candidates.append({
        "layer_code": 3,
        "layer_name": LAYER_NAMES[3],
        "status": "cannot_reach_target",
        "operating_point": dia,
        "why": (f"a stiffener: it RAISES the velocity to {dia['velocity_m_per_s']:.6f} m/s "
                f"above the bare substrate's {dia_bare:.6f} m/s, so no thickness of it "
                f"brings the surface down to {TARGET_VELOCITY:.1f} m/s. Sign control for "
                f"the whole frontier."),
        "bare_substrate_rayleigh_velocity_m_per_s": dia_bare,
    })

    pm_ok, pm_bad = load(PMMA_SUPPORTED), load(PMMA_REFUSED)
    pm_ok_p, pm_bad_p = point(pm_ok, PMMA_SUPPORTED), point(pm_bad, PMMA_REFUSED)
    candidates.append({
        "layer_code": 6,
        "layer_name": LAYER_NAMES[6],
        "status": "refused_at_target",
        "last_supported_point": pm_ok_p,
        "refused_point": pm_bad_p,
        "why": (f"the fundamental sagittal branch passes through the target between "
                f"f*h = {pm_ok_p['frequency_thickness_product_m_per_s']:g} m/s "
                f"(supported, {pm_ok_p['velocity_m_per_s']:.4f} m/s) and "
                f"f*h = {pm_bad_p['frequency_thickness_product_m_per_s']:g} m/s, where the "
                f"engine REFUSES: {', '.join(pm_bad_p['failed_gates'])}. The suppressed "
                f"iterate is {pm_bad_p['velocity_m_per_s']:.4f} m/s and is not used."),
        "refused_point_root_gap_m_per_s": pm_bad["diagnostics"].get("min_root_gap_m_per_s"),
        "refused_point_scan_spacing_m_per_s": pm_bad["diagnostics"].get("scan_spacing_m_per_s"),
    })

    on_frontier = [c for c in candidates if c["status"] == "on_frontier"]
    by_log = sorted(on_frontier, key=lambda c: c["log_thickness_sensitivity"])
    by_abs = sorted(on_frontier,
                    key=lambda c: -c["absolute_thickness_budget_for_0p1pct_frequency_error_nm"])

    gaps = []
    for a, b in zip(by_log, by_log[1:]):
        gap = b["log_thickness_sensitivity"] - a["log_thickness_sensitivity"]
        combined = (a["log_thickness_sensitivity_interval"]
                    + b["log_thickness_sensitivity_interval"])
        gaps.append({
            "pair": [a["layer_name"], b["layer_name"]],
            "gap_in_log_sensitivity": gap,
            "combined_interval_from_the_engines_own_widths": combined,
            "gap_over_interval": gap / combined,
            "separated": gap > combined,
        })

    val = load(VALIDATION)
    val_p = point(val, VALIDATION)
    op_silica = next(c for c in on_frontier if c["layer_code"] == 0)["operating_point"]
    validation = {
        "record": VALIDATION,
        "what_was_changed": {
            "safe_substrate_depth_wavelengths": val["request"]["supplied"][
                "safe_substrate_depth_wavelengths"],
            "safe_elements_per_wavelength": val["request"]["supplied"][
                "safe_elements_per_wavelength"],
            "safe_mesh_levels": val["request"]["supplied"]["safe_mesh_levels"],
            "velocity_scan_points": val["request"]["supplied"]["velocity_scan_points"],
            "tracking_steps": val["request"]["supplied"]["tracking_steps"],
        },
        "velocity_m_per_s": val_p["velocity_m_per_s"],
        "shift_from_the_operating_point_m_per_s":
            val_p["velocity_m_per_s"] - op_silica["velocity_m_per_s"],
        "operating_point_half_width_m_per_s": op_silica["half_width_m_per_s"],
        "half_width_m_per_s": val_p["half_width_m_per_s"],
        "half_width_ratio": (op_silica["half_width_m_per_s"]
                             / val_p["half_width_m_per_s"]),
        "inside_the_published_half_width":
            abs(val_p["velocity_m_per_s"] - op_silica["velocity_m_per_s"])
            < op_silica["half_width_m_per_s"],
    }

    gold = next(c for c in on_frontier if c["layer_code"] == 4)
    silica = next(c for c in on_frontier if c["layer_code"] == 0)
    # Where the two tolerance models cross: a deposition error of (a nm floor) + (p of the
    # target thickness). Gold is preferred only while a < crossover_slope * p.
    crossover_slope = ((silica["log_thickness_sensitivity"]
                        - gold["log_thickness_sensitivity"])
                       / (gold["log_thickness_sensitivity"]
                          / gold["operating_point"]["film_thickness_nm"]
                          - silica["log_thickness_sensitivity"]
                          / silica["operating_point"]["film_thickness_nm"]))

    frontier = {
        "schema": "physroute.saw_layer_thickness_frontier.v1",
        "study_id": "saw_layer_thickness_selection",
        "engine_id": "saw_layered_dispersion",
        "design_frame": {
            "substrate": "silicon (001), [100] propagation, propagation_azimuth_deg = 0",
            "branch": "fundamental sagittal (branch_code 0)",
            "idt_period_m": IDT_PERIOD_M,
            "design_frequency_Hz": DESIGN_FREQUENCY_HZ,
            "target_velocity_m_per_s": TARGET_VELOCITY,
            "bare_substrate_rayleigh_velocity_m_per_s":
                load(LEG["silica"][0])["diagnostics"][
                    "bare_substrate_rayleigh_velocity_m_per_s"],
            "excluded_layer_code": 5,
        },
        "candidates": candidates,
        "ranking_on_the_preregistered_criterion": [
            {"layer_name": c["layer_name"],
             "log_thickness_sensitivity": c["log_thickness_sensitivity"],
             "interval": c["log_thickness_sensitivity_interval"]} for c in by_log],
        "ranking_on_the_absolute_thickness_budget": [
            {"layer_name": c["layer_name"],
             "absolute_thickness_budget_for_0p1pct_frequency_error_nm":
                 c["absolute_thickness_budget_for_0p1pct_frequency_error_nm"],
             "film_thickness_nm": c["operating_point"]["film_thickness_nm"]}
            for c in by_abs],
        "ranking_separation": gaps,
        "independent_validation": validation,
        "tolerance_model_crossover": {
            "model": ("deposition thickness error written as a + p*h, an absolute nm floor "
                      "plus a fraction of the target thickness"),
            "gold_is_preferred_only_while_a_nm_is_below": crossover_slope,
            "times_p": "a < (this number) * p, with a in nm and p as a fraction",
            "at_p_equals_1_percent_the_floor_must_be_below_nm": crossover_slope * 0.01,
            "reading": ("the pre-registered proportional criterion prefers gold, but the "
                        "same two records say gold only wins if the deposition error has "
                        "essentially no absolute floor"),
        },
    }
    out = os.path.join(STUDY, "outputs", "layer_thickness_frontier.json")
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(frontier, handle, indent=1, sort_keys=True)
        handle.write("\n")
    print("wrote", out)
    for c in by_log:
        print(f"  {c['layer_name']:<26} h={c['operating_point']['film_thickness_nm']:10.3f} nm  "
              f"S={c['log_thickness_sensitivity']:.6f} +/- {c['log_thickness_sensitivity_interval']:.2e}  "
              f"dv/dh={c['dv_dh_m_per_s_per_nm']:.4f} (m/s)/nm  "
              f"budget(0.1%)={c['absolute_thickness_budget_for_0p1pct_frequency_error_nm']:.3f} nm")
    for g in gaps:
        print(f"  gap {g['pair'][0]} -> {g['pair'][1]}: {g['gap_in_log_sensitivity']:.6f} "
              f"vs interval {g['combined_interval_from_the_engines_own_widths']:.2e} "
              f"= {g['gap_over_interval']:.1f}x  separated={g['separated']}")
    print(f"  validation shift {validation['shift_from_the_operating_point_m_per_s']:+.3e} m/s "
          f"vs half width {validation['operating_point_half_width_m_per_s']:.3e}; "
          f"width ratio {validation['half_width_ratio']:.2f}")
    print(f"  crossover: gold wins only if a_nm < {crossover_slope:.3f} * p "
          f"({crossover_slope * 0.01:.4f} nm at p = 1 %)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
