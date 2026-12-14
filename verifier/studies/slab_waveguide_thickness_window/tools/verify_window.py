#!/usr/bin/env python3
"""Re-derive this study's window, its ranking and its tie from its own records.

Registered as this study's `verification` command, so it has to resolve and it has to be
able to FAIL. It does not re-run the engine (that is `--rerun`, off by default because the
near-fold records take minutes); what it does is refuse to take the decision document's
word for anything. Every number in outputs/decision.json that is not a declared input is
recomputed from the record files, and the two closed-form window edges are recomputed from
the engine's own Slab algebra rather than read back.

The checks, each of which fails on a tampered decision:

  1. record integrity: contract.verify, engine identity, file sha256 against the decision's
     own evidence table, and application_input_bindings equal to request.supplied BOTH ways
  2. role discipline: every decision-path and independent-validation record is `supported`;
     every negative control is a refusal or an inconclusive with a named failed gate
  3. the selected design: index, half-width and grating period against the record
  4. the ranking: order, and the separation in units of the engine's own half-widths
  5. H2 at the upper edge: one root inside, two roots 1 nm outside, and the closed-form pair
     onset between the two thicknesses
  6. H3/H4 at the lower edge: the closed-form N = 25 inversion, the tolerance rule, and the
     measured 144 nm run that excludes every thinner ladder point
  7. H1 at the ceiling: 1148 nm answered, 1149 nm and 1200 nm refused on the envelope gate
  8. the numerics are load-bearing: the two default-steps runs are inconclusive on the step
     guard and their measured steps exceed the declared 0.05
  9. the published tie: the fold-band intervals overlap as the decision says they do
 10. the material sweep: the two eps_out_of_plane records, and the selected thickness above
     the closed-form floor of all three materials
 11. decision_sha256
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = os.path.dirname(HERE)
LANE = os.path.dirname(os.path.dirname(STUDY))
sys.path.insert(0, os.path.join(LANE, "src"))
from contract import digest, verify as verify_record                      # noqa: E402

LAMBDA0_NM = 12500.0
GRATING_FLOOR_NM = 500.0            # declared process floor, H3
TOLERANCE = 0.10                    # declared thickness tolerance, H4
H2_RELATIVE_BAR = 1e-6              # H2, and the two sides of the edge sit 6 decades apart
EPS_T, EPS_Z, EPS_S, EPS_C = 4.9, -3.0, 2.1, 1.0
WAVELENGTH_UM = 12.5

fails: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> bool:
    print("  %-62s %s%s" % (label, "PASS" if ok else "FAIL",
                            "" if ok else "  -- " + detail))
    if not ok:
        fails.append(label)
    return bool(ok)


def close(a, b, rel=1e-12) -> bool:
    if a is None or b is None:
        return False
    return abs(float(a) - float(b)) <= rel * max(1.0, abs(float(a)), abs(float(b)))


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_slab():
    """The engine's own Slab class, for the two closed-form edges. Read-only import."""
    path = os.path.join(LANE, "workers", "slab_mode_eigengate.py")
    spec = importlib.util.spec_from_file_location("_slab_engine_for_verify", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Slab(WAVELENGTH_UM, EPS_T, EPS_Z, EPS_S, EPS_C), module


decision = json.load(open(os.path.join(STUDY, "outputs", "decision.json"),
                          encoding="utf-8"))
records: dict[str, dict] = {}
by_case: dict[str, dict] = {}

print("1. record integrity, and the evidence table is not taken on trust")
check("decision_status is design_selected",
      decision.get("decision_status") == "design_selected", str(decision.get("decision_status")))
check("validation_status is in_silico_candidate_for_wet_lab",
      decision.get("validation_status") == "in_silico_candidate_for_wet_lab")
check("risk_flags is a non-empty list",
      isinstance(decision.get("risk_flags"), list) and len(decision["risk_flags"]) > 0)
evidence = decision.get("engine_evidence") or []
check("engine_evidence is non-empty", bool(evidence))
on_disk = sorted(name[:-5] for name in os.listdir(os.path.join(STUDY, "results"))
                 if name.endswith(".json"))
listed = sorted(item["record_path"].split("/")[-1][:-5] for item in evidence)
check("every record file on disk is listed as evidence, and vice versa", on_disk == listed,
      "on disk only: %s; listed only: %s" % (sorted(set(on_disk) - set(listed)),
                                             sorted(set(listed) - set(on_disk))))
bad_hash, bad_verify, bad_bind, bad_engine = [], [], [], []
for item in evidence:
    rel = item["record_path"]
    path = os.path.join(STUDY, *rel.split("/"))
    case = os.path.basename(rel)[:-5]
    record = json.load(open(path, encoding="utf-8"))
    records[rel], by_case[case] = record, record
    if sha256_file(path) != item.get("sha256"):
        bad_hash.append(case)
    if not verify_record(record):
        bad_verify.append(case)
    if record.get("engine", {}).get("id") != "slab_mode_eigengate":
        bad_engine.append(case)
    if item.get("application_input_bindings") != record["request"]["supplied"]:
        bad_bind.append(case)
    if item.get("record_verdict") != record.get("verdict"):
        bad_verify.append(case + " (verdict claim)")
check("every evidence sha256 matches the file bytes", not bad_hash, str(bad_hash))
check("every record passes contract.verify and its claimed verdict",
      not bad_verify, str(bad_verify))
check("every record was produced by slab_mode_eigengate", not bad_engine, str(bad_engine))
check("application_input_bindings equals request.supplied exactly, both ways",
      not bad_bind, str(bad_bind))

print("2. role discipline")
roles = {item["record_path"].split("/")[-1][:-5]: item["role"] for item in evidence}
wrong = [c for c, r in roles.items()
         if r in ("decision_path", "independent_validation")
         and by_case[c]["verdict"] != "supported"]
check("every decision-path and independent-validation record is supported",
      not wrong, str(wrong))
controls = [c for c, r in roles.items() if r == "negative_control"]
check("there is at least one decision_path record",
      any(r == "decision_path" for r in roles.values()))
bad_control = []
for case in controls:
    rec = by_case[case]
    failed = [g["name"] for g in rec["gates"] if g["status"] == "failed"]
    if rec["verdict"] not in ("out_of_scope", "inconclusive") or not failed:
        bad_control.append(case)
check("every negative control refuses or abstains with a named failed gate",
      not bad_control, str(bad_control))


def index_of(case):
    return by_case[case]["observable"]["value"]


def halfwidth_of(case):
    return by_case[case]["observable"]["uncertainty"]["half_width"]


def relative_of(case):
    return by_case[case]["observable"]["uncertainty"].get("relative_half_width")


def roots_of(case):
    return by_case[case]["diagnostics"].get("branch_roots_at_the_requested_thickness") or []


def thickness_of(case):
    return by_case[case]["request"]["params"]["slab_thickness_nm"]


print("3. the selected design is the record's own answer")
sel = decision["selected_design"]
n_sel, hw_sel = index_of("W01_selected_175nm"), halfwidth_of("W01_selected_175nm")
check("operating thickness is the thickness that was run",
      close(sel["operating_thickness_nm"], thickness_of("W01_selected_175nm")))
check("published index is the record's observable", close(sel["tm_mode_effective_index"], n_sel),
      "%r vs %r" % (sel["tm_mode_effective_index"], n_sel))
check("published half-width is the record's own interval",
      close(sel["published_half_width"], hw_sel))
check("published relative half-width is that interval over that index",
      close(sel["published_relative_half_width"], hw_sel / n_sel))
check("grating period is lambda0/N",
      close(sel["first_order_grating_period_nm"], LAMBDA0_NM / n_sel))
check("the selected record passed every gate it evaluated",
      by_case["W01_selected_175nm"]["gate_summary"]["failed"] == 0
      and by_case["W01_selected_175nm"]["gate_summary"]["passed"] > 20,
      str(by_case["W01_selected_175nm"]["gate_summary"]))
check("the selected record raises no escalation",
      by_case["W01_selected_175nm"]["recommended_next_action"]["escalation_required"] is False)
tol = sel["fabrication_tolerance_band"]
n_thin, n_thick = index_of("W02_tolerance_thin_157p5nm"), index_of("W03_tolerance_thick_192p5nm")
check("the tolerance ends are the thicknesses that were run",
      close(tol["thin_end_nm"], (1.0 - TOLERANCE) * sel["operating_thickness_nm"])
      and close(tol["thick_end_nm"], (1.0 + TOLERANCE) * sel["operating_thickness_nm"])
      and close(tol["thin_end_nm"], thickness_of("W02_tolerance_thin_157p5nm"))
      and close(tol["thick_end_nm"], thickness_of("W03_tolerance_thick_192p5nm")))
check("the tolerance-end indices and periods are the records'",
      close(tol["thin_end_index"], n_thin) and close(tol["thick_end_index"], n_thick)
      and close(tol["thin_end_grating_period_nm"], LAMBDA0_NM / n_thin)
      and close(tol["thick_end_grating_period_nm"], LAMBDA0_NM / n_thick))
check("H3 holds at the binding thin end of the tolerance band",
      LAMBDA0_NM / n_thin >= GRATING_FLOOR_NM,
      "period %.4f nm < floor %.1f nm" % (LAMBDA0_NM / n_thin, GRATING_FLOOR_NM))
check("the published floor margin is that period minus the declared floor",
      close(tol["margin_on_the_declared_500_nm_process_floor_nm"],
            LAMBDA0_NM / n_thin - GRATING_FLOOR_NM))

print("4. the ranking, in units of the engine's own half-widths")
shortlist = sel["ranked_shortlist"]
check("the shortlist has at least three candidates", len(shortlist) >= 3)
ok_rows = True
for row in shortlist:
    case = row["record"].split("/")[-1][:-5]
    n = index_of(case)
    if not (close(row["index"], n) and close(row["half_width"], halfwidth_of(case))
            and close(row["grating_period_nm"], LAMBDA0_NM / n)
            and close(row["thickness_nm"], thickness_of(case))):
        ok_rows = False
        print("      row disagrees with its record: %s" % case)
check("every shortlist row is its own record's numbers", ok_rows)
check("the shortlist is ordered by index descending",
      all(a["index"] > b["index"] for a, b in zip(shortlist, shortlist[1:])))
check("and therefore by thickness ascending",
      all(a["thickness_nm"] < b["thickness_nm"] for a, b in zip(shortlist, shortlist[1:])))
check("every shortlist candidate satisfies H3 at nominal thickness",
      all(row["grating_period_nm"] >= GRATING_FLOOR_NM for row in shortlist))
check("every shortlist candidate satisfies H2: exactly one root, interval at solver scale",
      all(len(roots_of(row["record"].split("/")[-1][:-5])) == 1
          and relative_of(row["record"].split("/")[-1][:-5]) <= H2_RELATIVE_BAR
          for row in shortlist))
gaps = []
for a, b in zip(shortlist, shortlist[1:]):
    gaps.append((a["index"] - b["index"]) / max(a["half_width"], b["half_width"]))
check("the closest-spaced adjacent pair is still >= 1e4 half-widths apart",
      min(gaps) >= 1e4, "smallest separation %.4g half-widths" % min(gaps))
ratios = decision["selection_margin"]["measured_ratios"]
check("the published rank-1-to-rank-2 separation is that ratio",
      close(ratios["that_gap_in_units_of_the_larger_published_half_width"],
            (shortlist[0]["index"] - shortlist[1]["index"])
            / max(shortlist[0]["half_width"], shortlist[1]["half_width"]), 1e-9))
check("the published closest-pair separation is that ratio",
      close(ratios["closest_spaced_pair_gap_in_half_widths"], min(gaps), 1e-9))

print("5. the upper edge: H2, and the closed form that predicts it")
slab, engine_module = load_slab()
onset_nm = slab.thickness_for_index(slab.n_sub, 0) * 1e3
check("the closed-form pair onset is the published upper edge",
      close(sel["the_window"]["upper_edge_nm"], onset_nm, 1e-9),
      "closed form %.9f nm vs published %r" % (onset_nm, sel["the_window"]["upper_edge_nm"]))
check("730 nm has exactly one root and an interval at solver scale",
      len(roots_of("W06_determinacy_edge_inside_730nm")) == 1
      and relative_of("W06_determinacy_edge_inside_730nm") <= H2_RELATIVE_BAR,
      "%d root(s), relative %.3g" % (len(roots_of("W06_determinacy_edge_inside_730nm")),
                                     relative_of("W06_determinacy_edge_inside_730nm")))
check("731 nm has two roots and an interval four decades wider",
      len(roots_of("W27_determinacy_edge_outside_731nm")) == 2
      and relative_of("W27_determinacy_edge_outside_731nm") > 1e-2,
      "%d root(s), relative %.3g" % (len(roots_of("W27_determinacy_edge_outside_731nm")),
                                     relative_of("W27_determinacy_edge_outside_731nm")))
check("the closed-form onset lies between those two thicknesses",
      thickness_of("W06_determinacy_edge_inside_730nm") < onset_nm
      < thickness_of("W27_determinacy_edge_outside_731nm"), "%.6f nm" % onset_nm)
check("the second root at 731 nm sits just above the substrate light line",
      abs(min(roots_of("W27_determinacy_edge_outside_731nm")) - slab.n_sub)
      < 1e-5 * slab.n_sub,
      "root %r vs n_sub %r" % (min(roots_of("W27_determinacy_edge_outside_731nm")),
                               slab.n_sub))
check("the 731 nm interval was widened beyond its own tolerance ladder, not measured by it",
      by_case["W27_determinacy_edge_outside_731nm"]["observable"]["uncertainty"]
      .get("widened_beyond_the_ladder") is True
      and (by_case["W27_determinacy_edge_outside_731nm"]["observable"]["uncertainty"]
           ["ladder_half_width"] < 1e-5))
check("the edge does not move when the scan is refined from 6000 to 20000 points",
      len(roots_of("W26_determinacy_edge_inside_730nm_scan20000")) == 1
      and close(index_of("W26_determinacy_edge_inside_730nm_scan20000"),
                index_of("W06_determinacy_edge_inside_730nm"), 1e-10))

print("6. the lower edge: the closed form, the tolerance rule and the 144 nm run")
n_max = LAMBDA0_NM / GRATING_FLOOR_NM
floor_nm = slab.thickness_for_index(n_max, 0) * 1e3
check("the closed-form thickness that phase-matches a 500 nm period is 148.017 nm",
      close(floor_nm, 148.0170968260, 1e-9), "%.9f nm" % floor_nm)
check("the published lower edge is that thickness divided by 0.9",
      close(sel["the_window"]["lower_edge_nm"], floor_nm / (1.0 - TOLERANCE), 1e-9),
      "%.9f vs %r" % (floor_nm / (1.0 - TOLERANCE), sel["the_window"]["lower_edge_nm"]))
check("the engine's 148 nm run brackets that crossing from the inadmissible side",
      LAMBDA0_NM / index_of("W23_coupler_floor_crossing_148nm") < GRATING_FLOOR_NM
      < LAMBDA0_NM / index_of("W24_coupler_floor_crossing_150nm"),
      "%.6f and %.6f nm" % (LAMBDA0_NM / index_of("W23_coupler_floor_crossing_148nm"),
                            LAMBDA0_NM / index_of("W24_coupler_floor_crossing_150nm")))
check("inverting the engine's own 148 nm index returns 148 nm",
      close(slab.thickness_for_index(index_of("W23_coupler_floor_crossing_148nm"), 0) * 1e3,
            148.0, 1e-9))
check("the 144 nm run is inadmissible under H3, which is what excludes the 150 nm ladder point",
      LAMBDA0_NM / index_of("W05_below_coupler_floor_144nm") < GRATING_FLOOR_NM,
      "period %.4f nm" % (LAMBDA0_NM / index_of("W05_below_coupler_floor_144nm")))
monotone = sorted(((thickness_of(c), index_of(c)) for c, r in roles.items()
                   if by_case[c]["verdict"] == "supported"
                   and by_case[c]["request"]["params"]["eps_out_of_plane"] == EPS_Z),
                  key=lambda row: row[0])
check("the index falls monotonically with thickness across every supported record, which is "
      "what carries H3 from 144 nm down to every thinner ladder point",
      all(a[1] > b[1] for a, b in zip(monotone, monotone[1:])
          if not close(a[0], b[0])),
      str([(d, round(n, 6)) for d, n in monotone]))
check("the selected thickness is inside the published window",
      sel["the_window"]["lower_edge_nm"] <= sel["operating_thickness_nm"]
      <= sel["the_window"]["upper_edge_nm"])
check("no shortlist candidate sits outside the published window",
      all(sel["the_window"]["lower_edge_nm"] <= row["thickness_nm"]
          <= sel["the_window"]["upper_edge_nm"] for row in shortlist))

print("7. the existence ceiling is drawn by the engine's refusal")
check("1148 nm is answered with both numerics pinned",
      by_case["W08_near_fold_1148nm_both_pinned"]["verdict"] == "supported"
      and by_case["W08_near_fold_1148nm_both_pinned"]["request"]["params"]
      ["continuation_steps"] == 400
      and by_case["W08_near_fold_1148nm_both_pinned"]["request"]["params"]
      ["branch_scan_points"] == 6000)
for case in ("W11_above_fold_refused_1149nm", "W12_above_fold_refused_1200nm"):
    rec = by_case[case]
    failed = [g["name"] for g in rec["gates"] if g["status"] == "failed"]
    check("%s is out_of_scope on the branch-existence envelope gate" % case,
          rec["verdict"] == "out_of_scope"
          and failed == ["a_bound_tm_branch_exists_at_this_thickness"]
          and rec["observable"]["value"] is None
          and rec["observable"]["uncertainty"]["kind"] == "not_established",
          "%s %s" % (rec["verdict"], failed))
check("the refusal is 1 nm above the answered thickness, so the ceiling is bracketed",
      thickness_of("W11_above_fold_refused_1149nm")
      - thickness_of("W08_near_fold_1148nm_both_pinned") == 1.0)

print("8. the pinned numerics are load-bearing")
STEP_GUARD = "continuation_step_does_not_jump_the_root_by_more_than_the_declared_fraction"
for case, expected_steps in (("W13_step_guard_fires_600nm_default_steps", 48),
                             ("W14_near_fold_1148nm_scan_only_pinned", 48)):
    rec = by_case[case]
    failed = [g["name"] for g in rec["gates"] if g["status"] == "failed"]
    worst = rec["diagnostics"].get("continuation_worst_relative_step")
    declared = rec["request"]["params"]["branch_hop_tolerance"]
    check("%s is inconclusive on the step guard" % case,
          rec["verdict"] == "inconclusive" and STEP_GUARD in failed
          and rec["request"]["params"]["continuation_steps"] == expected_steps
          and worst is not None and worst > declared,
          "%s %s worst=%r declared=%r" % (rec["verdict"], failed, worst, declared))
check("the 600 nm default-steps run reports the same index its supported twin publishes, so "
      "it is the gate and not the number that refuses",
      close(index_of("W13_step_guard_fires_600nm_default_steps"),
            index_of("W20_ladder_600nm"), 1e-12))
check("every admissible record pins continuation_steps above the default 48",
      all(by_case[row["record"].split("/")[-1][:-5]]["request"]["params"]
          ["continuation_steps"] >= 200 for row in shortlist))

print("9. the published tie inside the fold band")
n1000, hw1000 = index_of("W09_fold_band_tie_1000nm"), halfwidth_of("W09_fold_band_tie_1000nm")
n1100, hw1100 = index_of("W25_fold_band_tie_1100nm"), halfwidth_of("W25_fold_band_tie_1100nm")
check("the 1000 nm half-width exceeds the whole 1000-to-1100 nm index difference",
      hw1000 > (n1000 - n1100), "%.6f vs %.6f" % (hw1000, n1000 - n1100))
check("and the two published intervals overlap",
      (n1000 - hw1000) <= (n1100 + hw1100), "[%.5f,%.5f] vs [%.5f,%.5f]"
      % (n1000 - hw1000, n1000 + hw1000, n1100 - hw1100, n1100 + hw1100))
check("the published tie ratios are those numbers",
      close(ratios["fold_band_1000nm_half_width_over_the_1000_to_1100nm_index_gap"],
            hw1000 / (n1000 - n1100), 1e-9)
      and close(ratios["fold_band_1100nm_half_width_over_the_1100_to_1148nm_index_gap"],
                hw1100 / (n1100 - index_of("W08_near_fold_1148nm_both_pinned")), 1e-9))
check("every fold-band record fails H2 by at least four decades",
      all(len(roots_of(c)) == 2 and relative_of(c) > 1e-2
          for c in ("W07_determinacy_edge_outside_733nm",
                    "W27_determinacy_edge_outside_731nm",
                    "W10_exact_inversion_765p687nm",
                    "W09_fold_band_tie_1000nm", "W25_fold_band_tie_1100nm",
                    "W08_near_fold_1148nm_both_pinned")))
check("no fold-band thickness appears in the ranked shortlist",
      all(row["thickness_nm"] < onset_nm for row in shortlist))

print("10. the exact inversion, and the material sweep")
n_star = 3.0 * slab.n_sub
d_star_nm = slab.thickness_for_index(n_star, 0) * 1e3
check("the closed-form inversion thickness is the one that was run",
      close(d_star_nm, thickness_of("W10_exact_inversion_765p687nm"), 1e-9),
      "%.9f vs %r" % (d_star_nm, thickness_of("W10_exact_inversion_765p687nm")))
gap = abs(index_of("W10_exact_inversion_765p687nm") - n_star) / n_star
check("the tracker recovers the exactly inverted index to better than 1e-11 relative",
      gap <= 1e-11, "%.4g" % gap)
check("and it is the volume-confined member of the pair, not the back-bent one",
      abs(index_of("W10_exact_inversion_765p687nm")
          - max(roots_of("W10_exact_inversion_765p687nm"))) < 1e-9)
sweep = {}
for case, eps in (("W28_material_sensitivity_epsz_minus5pct", -2.85),
                  ("W29_material_sensitivity_epsz_plus5pct", -3.15)):
    rec = by_case[case]
    ok = (close(rec["request"]["params"]["eps_out_of_plane"], eps)
          and close(rec["request"]["params"]["slab_thickness_nm"],
                    sel["operating_thickness_nm"])
          and rec["verdict"] == "supported")
    check("%s is the selected thickness at eps_out_of_plane = %s" % (case, eps), ok)
    sweep[eps] = index_of(case)
check("the published material shifts are those records' own",
      close(ratios["material_sweep_relative_index_shift"][0],
            (sweep[-2.85] - n_sel) / n_sel, 1e-9)
      and close(ratios["material_sweep_relative_index_shift"][1],
                (sweep[-3.15] - n_sel) / n_sel, 1e-9)
      and close(ratios["material_sweep_grating_periods_nm"][0], LAMBDA0_NM / sweep[-2.85], 1e-9)
      and close(ratios["material_sweep_grating_periods_nm"][1], LAMBDA0_NM / sweep[-3.15], 1e-9))
check("that material shift dwarfs the published half-width by at least 1e5",
      abs(sweep[-2.85] - n_sel) / hw_sel >= 1e5,
      "%.4g half-widths" % (abs(sweep[-2.85] - n_sel) / hw_sel))
survives = True
for eps in (-2.85, -3.0, -3.15):
    other = engine_module.Slab(WAVELENGTH_UM, EPS_T, eps, EPS_S, EPS_C)
    floor_eps = other.thickness_for_index(n_max, 0) * 1e3 / (1.0 - TOLERANCE)
    onset_eps = other.thickness_for_index(other.n_sub, 0) * 1e3
    inside = floor_eps <= sel["operating_thickness_nm"] <= onset_eps
    print("      eps_out_of_plane = %6.2f: window [%.4f, %.4f] nm, selected %s"
          % (eps, floor_eps, onset_eps, "inside" if inside else "OUTSIDE"))
    survives = survives and inside
check("the selected thickness stays inside the window for all three materials", survives)
for case in ("W28_material_sensitivity_epsz_minus5pct",
             "W29_material_sensitivity_epsz_plus5pct"):
    period_nm = LAMBDA0_NM / index_of(case)
    check("H3 still holds at %s (period %.4f nm)" % (case, period_nm),
          period_nm >= GRATING_FLOOR_NM)

print("11. engine provenance -- reported, never a prohibition")
prov = decision.get("engine_provenance") or {}
worker_path = os.path.join(LANE, "workers", "slab_mode_eigengate.py")
recorded = prov.get("worker_sha256_when_these_records_were_produced")
check("the decision records which worker bytes produced these records",
      isinstance(recorded, str) and len(recorded) == 64)
side_path = os.path.join(STUDY, "outputs", "PRODUCTION_PROVENANCE.json")
side = json.load(open(side_path, encoding="utf-8")) if os.path.exists(side_path) else {}
check("that hash is the one the production run's own guard recorded, not one taken at "
      "assembly time",
      side.get("worker_sha256") == recorded and side.get("engine_id") == "slab_mode_eigengate"
      and side.get("records_produced") == len(records),
      "sidecar %r vs decision %r, %r records" % (side.get("worker_sha256"), recorded,
                                                 side.get("records_produced")))
declared_version = prov.get("engine_version_string_carried_by_every_record")
check("every record carries that one engine version string",
      {rec["engine"]["version"] for rec in records.values()} == {declared_version},
      str({rec["engine"]["version"] for rec in records.values()} - {declared_version})[:200])
current = sha256_file(worker_path) if os.path.exists(worker_path) else "missing"
if current != recorded:
    print("      NOTE: the worker on disk is now %s, not %s. That is allowed -- the engine "
          "is expected to keep improving -- but these records were produced against the "
          "recorded version, so `--rerun` is what says whether the published index still "
          "holds." % (current[:16], str(recorded)[:16]))
else:
    print("      the worker on disk is still the version these records were produced "
          "against (%s)" % current[:16])

print("12. the decision document hashes itself")
body = {k: v for k, v in decision.items() if k != "decision_sha256"}
check("decision_sha256 recomputes", digest(body) == decision.get("decision_sha256"),
      "%r != %r" % (digest(body), decision.get("decision_sha256")))

if "--rerun" in sys.argv:
    print("13. re-running the selected design through the engine (optional, slow)")
    sys.path.insert(0, os.path.join(LANE, "src"))
    import engines as engines_module
    frag_path = os.path.join(LANE, "_registry_fragments", "slab_mode_eigengate.py")
    if "slab_mode_eigengate" not in engines_module.ENGINES and os.path.exists(frag_path):
        spec = importlib.util.spec_from_file_location("_slab_fragment", frag_path)
        frag = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(frag)
        engines_module.ENGINES["slab_mode_eigengate"] = frag.ENTRY
    import lane as lane_module
    fresh = lane_module.run_one("slab_mode_eigengate",
                                dict(records["results/W01_selected_175nm.json"]
                                     ["request"]["supplied"]), timeout=900.0)
    check("a fresh run reproduces the selected index to 1e-12 relative",
          fresh["verdict"] == "supported"
          and close(fresh["observable"]["value"], n_sel, 1e-12),
          "%s %r" % (fresh["verdict"], fresh["observable"]["value"]))

print()
if fails:
    print("FAILED %d check(s): %s" % (len(fails), fails))
    raise SystemExit(1)
print("all checks passed: %d records, %d shortlist candidates, window [%.4f, %.4f] nm, "
      "selected %g nm at N = %.12g +/- %.4g"
      % (len(records), len(shortlist), sel["the_window"]["lower_edge_nm"],
         sel["the_window"]["upper_edge_nm"], sel["operating_thickness_nm"], n_sel, hw_sel))
raise SystemExit(0)
