#!/usr/bin/env python3
"""Re-derive this study's selection from its own records. No network, no engine re-run.

Registered as this study's `verification` command, so it has to resolve and it has to be
able to FAIL. It is written to fail on a tampered decision, not only on a corrupt file:
every headline number in outputs/decision.json is recomputed from the records, the
declared exclusion of material code 5 is enforced by searching every record for it, and
the ranking claim is re-derived and compared with what the decision says.

    python3 -B tools/verify_saw_selection.py
"""
from __future__ import annotations

import glob
import hashlib
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = os.path.dirname(HERE)
LANE = os.path.dirname(os.path.dirname(STUDY))
sys.path.insert(0, os.path.join(LANE, "src"))
from contract import digest, verify as verify_record          # noqa: E402

ENGINE = "saw_layered_dispersion"
TARGET = 4000.0
IDT_PERIOD_M = 8.0e-6
DESIGN_F = 5.0e8
STENCIL_RATIO = 1.1 / 0.9
EXCLUDED_MATERIAL_CODE = 5
REL_TOL = 1.0e-9

fails: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> bool:
    print("  %-66s %s%s" % (label, "PASS" if ok else "FAIL",
                            "" if ok else "  -- " + detail))
    if not ok:
        fails.append(label)
    return ok


def close(a, b, tol=REL_TOL) -> bool:
    if a is None or b is None:
        return False
    scale = max(1.0, abs(float(a)), abs(float(b)))
    return abs(float(a) - float(b)) <= tol * scale


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def records() -> dict[str, dict]:
    out = {}
    for path in sorted(glob.glob(os.path.join(STUDY, "results", "*", "*.json"))):
        rec = json.load(open(path, encoding="utf-8"))
        if rec.get("contract") == "physroute.candidate_result.v2":
            out[os.path.relpath(path, os.path.join(STUDY, "results"))] = rec
    return out


def main() -> int:
    recs = records()
    decision = json.load(open(os.path.join(STUDY, "outputs", "decision.json"),
                              encoding="utf-8"))
    frontier = json.load(open(os.path.join(STUDY, "outputs",
                                           "layer_thickness_frontier.json"),
                              encoding="utf-8"))

    print("1. record integrity")
    check("at least 12 candidate records present (%d)" % len(recs), len(recs) >= 12)
    bad = [k for k, r in recs.items() if not verify_record(r)]
    check("every record passes contract.verify", not bad, str(bad[:3]))
    wrong = [k for k, r in recs.items() if r["engine"]["id"] != ENGINE]
    check("every record is a %s record" % ENGINE, not wrong, str(wrong[:3]))

    print("2. the declared exclusion of material code 5 is enforced, not just stated")
    # Read the RESOLVED request, not `supplied`: a record that reached code 5 through a
    # registry default would not appear in `supplied` at all.
    used = sorted({int(float(r["request"]["params"][key]))
                   for r in recs.values() for key in ("substrate_code", "layer_code")})
    check("no record uses material code %d anywhere (codes used: %s)"
          % (EXCLUDED_MATERIAL_CODE, used), EXCLUDED_MATERIAL_CODE not in used)
    blob = json.dumps(decision, sort_keys=True)
    check("the decision says WHY code 5 is excluded",
          "hexagonal" in blob and "piezoelectric" in blob)

    print("3. the design frame is the same one in every evidence record")
    frame_bad = []
    for key, rec in recs.items():
        sup = rec["request"]["supplied"]
        if int(sup.get("substrate_code", -1)) != 2 or int(sup.get("branch_code", 0)) != 0:
            frame_bad.append(key)
    check("every record is silicon substrate, sagittal branch", not frame_bad,
          str(frame_bad[:3]))
    azimuths = {key: float(rec["request"]["supplied"].get("propagation_azimuth_deg", 0.0))
                for key, rec in recs.items()}
    off_axis = sorted(k for k, v in azimuths.items() if v != 0.0)
    check("only the boundary leg leaves azimuth 0 (%d record(s))" % len(off_axis),
          all(k.startswith("E_boundary/") for k in off_axis), str(off_axis))

    print("4. the uncertainty on every published velocity is the engine's own measurement")
    kinds = {key: rec["observable"]["uncertainty"]["kind"] for key, rec in recs.items()
             if rec["verdict"] == "supported"}
    check("every supported record carries a measured interval, none not_established",
          all(v != "not_established" for v in kinds.values()),
          str(sorted(k for k, v in kinds.items() if v == "not_established")))
    check("the interval kind is the two-solver model_discrepancy_interval",
          set(kinds.values()) == {"model_discrepancy_interval"}, str(set(kinds.values())))

    print("5. the shortlist is re-derived from the stencil records")
    on_frontier = [c for c in frontier["candidates"] if c["status"] == "on_frontier"]
    check("three candidates on the frontier", len(on_frontier) == 3,
          str(len(on_frontier)))
    for cand in on_frontier:
        name = cand["layer_name"]
        op = recs[cand["operating_point"]["record"]]
        lo = recs[cand["stencil"][0]["record"]]
        hi = recs[cand["stencil"][1]["record"]]
        check("%s: operating point is supported" % name, op["verdict"] == "supported",
              op["verdict"])
        check("%s: both stencil rungs are supported" % name,
              lo["verdict"] == "supported" and hi["verdict"] == "supported")
        v_op = op["observable"]["value"]
        check("%s: velocity is on the %g m/s target to 0.05 m/s (%.6f)"
              % (name, TARGET, v_op), abs(v_op - TARGET) < 0.05, "%.6f" % v_op)
        # The frontier is a DERIVED file. Both of its operating-point numbers are compared
        # against the record they claim to come from, because until round 4 nothing did:
        # multiplying the selected record's own observable.uncertainty.half_width by 100 and
        # re-stamping result_sha256, the evidence sha256 and decision_sha256 left this tool
        # exiting 0, since the only half-width check in section 10 compared the decision
        # against this frontier and never against the record.
        check("%s: the frontier's operating-point velocity IS the record's" % name,
              close(cand["operating_point"]["velocity_m_per_s"], v_op),
              "frontier %r record %r"
              % (cand["operating_point"]["velocity_m_per_s"], v_op))
        hw_op = op["observable"]["uncertainty"]["half_width"]
        check("%s: the frontier's operating-point half width IS the record's (%.6e)"
              % (name, hw_op),
              close(cand["operating_point"]["half_width_m_per_s"], hw_op),
              "frontier %r record %r"
              % (cand["operating_point"]["half_width_m_per_s"], hw_op))
        fh = float(op["request"]["supplied"]["frequency_thickness_product_m_per_s"])
        check("%s: film thickness is f*h / f (%.4f nm)"
              % (name, cand["operating_point"]["film_thickness_nm"]),
              close(cand["operating_point"]["film_thickness_nm"], 1e9 * fh / DESIGN_F))
        v_lo, v_hi = lo["observable"]["value"], hi["observable"]["value"]
        fh_lo = float(lo["request"]["supplied"]["frequency_thickness_product_m_per_s"])
        fh_hi = float(hi["request"]["supplied"]["frequency_thickness_product_m_per_s"])
        check("%s: the stencil is the pre-registered 0.9 / 1.1 of f*h" % name,
              close(fh_lo / fh, 0.9, 1e-6) and close(fh_hi / fh, 1.1, 1e-6),
              "%.6f %.6f" % (fh_lo / fh, fh_hi / fh))
        s = abs(math.log(v_hi / v_lo) / math.log(STENCIL_RATIO))
        check("%s: log thickness sensitivity recomputes (%.6f)" % (name, s),
              close(s, cand["log_thickness_sensitivity"]),
              "frontier says %r" % cand["log_thickness_sensitivity"])
        ds = ((hi["observable"]["uncertainty"]["half_width"] / v_hi
               + lo["observable"]["uncertainty"]["half_width"] / v_lo)
              / math.log(STENCIL_RATIO))
        check("%s: its interval comes from the engine's own half widths (%.3e)" % (name, ds),
              close(ds, cand["log_thickness_sensitivity_interval"]))
        dv_dh = ((v_hi - v_lo) / (fh_hi - fh_lo)) * DESIGN_F * 1e-9
        check("%s: dv/dh recomputes (%.6f (m/s)/nm)" % (name, dv_dh),
              close(dv_dh, cand["dv_dh_m_per_s_per_nm"]))
        check("%s: absolute 0.1 %% frequency budget recomputes (%.4f nm)"
              % (name, cand["absolute_thickness_budget_for_0p1pct_frequency_error_nm"]),
              close(cand["absolute_thickness_budget_for_0p1pct_frequency_error_nm"],
                    0.001 * TARGET / abs(dv_dh)))

    print("6. the ranking claim is re-derived, including whether it is a tie")
    order = sorted(on_frontier, key=lambda c: c["log_thickness_sensitivity"])
    declared = [row["layer_name"] for row in
                frontier["ranking_on_the_preregistered_criterion"]]
    check("the declared pre-registered ranking is the computed one",
          declared == [c["layer_name"] for c in order], str(declared))
    separated_all = True
    for a, b in zip(order, order[1:]):
        gap = b["log_thickness_sensitivity"] - a["log_thickness_sensitivity"]
        combined = (a["log_thickness_sensitivity_interval"]
                    + b["log_thickness_sensitivity_interval"])
        separated_all &= gap > combined
        check("%s vs %s: gap %.6f is %.0fx the combined interval %.2e"
              % (a["layer_name"], b["layer_name"], gap, gap / combined, combined),
              gap > combined)
    claims_tie = bool(decision["selection_margin"].get("is_a_tie"))
    check("the decision does not claim a tie the numbers do not support",
          claims_tie == (not separated_all),
          "decision says is_a_tie=%r, records say separated=%r"
          % (claims_tie, separated_all))
    check("the decision's winner on the pre-registered criterion is the computed one",
          decision["selection_margin"]["preregistered_criterion_winner"]
          == order[0]["layer_name"],
          decision["selection_margin"]["preregistered_criterion_winner"])
    by_abs = sorted(on_frontier,
                    key=lambda c: -c["absolute_thickness_budget_for_0p1pct_frequency_error_nm"])
    check("the SELECTED film is the one with the largest absolute thickness budget",
          decision["selected_design"]["layer_name"] == by_abs[0]["layer_name"],
          "%s vs %s" % (decision["selected_design"]["layer_name"], by_abs[0]["layer_name"]))
    check("the two criteria really do disagree, which is why both are published",
          order[0]["layer_name"] != by_abs[0]["layer_name"])

    print("7. the controls behave as the decision says")
    dia = next(c for c in frontier["candidates"] if c["layer_code"] == 3)
    dia_rec = recs[dia["operating_point"]["record"]]
    bare = dia_rec["diagnostics"]["bare_substrate_rayleigh_velocity_m_per_s"]
    check("the stiffener control is supported and RAISES the velocity (%.3f > %.3f)"
          % (dia_rec["observable"]["value"], bare),
          dia_rec["verdict"] == "supported" and dia_rec["observable"]["value"] > bare)
    check("the stiffener therefore cannot reach the target",
          dia_rec["observable"]["value"] > TARGET and bare > TARGET)
    pmma = next(c for c in frontier["candidates"] if c["layer_code"] == 6)
    ok_rec = recs[pmma["last_supported_point"]["record"]]
    bad_rec = recs[pmma["refused_point"]["record"]]
    check("the PMMA leg brackets the target: supported above, refused at it",
          ok_rec["verdict"] == "supported" and ok_rec["observable"]["value"] > TARGET
          and bad_rec["verdict"] != "supported")
    check("the refused PMMA run names the wavenumber fixed point",
          any(g["name"] == "the_wavenumber_fixed_point_converged"
              and g["status"] == "failed" for g in bad_rec["gates"]))
    check("its refusal is NOT the scan resolution (the round-2 gate text blamed it; round 3 withdrew that) "
          "(root gap %.1f m/s vs spacing %.3f m/s)"
          % (bad_rec["diagnostics"]["min_root_gap_m_per_s"],
             bad_rec["diagnostics"]["scan_spacing_m_per_s"]),
          bad_rec["diagnostics"]["min_root_gap_m_per_s"]
          > 10.0 * bad_rec["diagnostics"]["scan_spacing_m_per_s"])
    boundary = {k: r for k, r in recs.items()
                if float(r["request"]["supplied"].get("propagation_azimuth_deg", 0)) != 0}
    check("both off-axis boundary records are present and in the E leg (%d)"
          % len(boundary),
          len(boundary) == 2 and all(k.startswith("E_boundary/") for k in boundary),
          str(sorted(boundary)))
    az30 = recs["E_boundary/BOUND_azimuth30.json"]
    check("azimuth 30 is out_of_scope on the mirror-plane gate",
          az30["verdict"] == "out_of_scope"
          and any(g["name"] == "the_sagittal_plane_is_a_mirror_plane_of_both_media"
                  and g["status"] == "failed" for g in az30["gates"]), az30["verdict"])
    # Azimuth 45 comes back `supported` on the current engine build. The point of the
    # check is NOT that the engine refuses it -- it does not -- but that this study never
    # leans on a request no reference leg covers.
    off_axis_on_path = [item["record_path"] for item in decision["engine_evidence"]
                        if item["role"] == "decision_path"
                        and float(recs[item["record_path"].replace("results/", "", 1)]
                                  ["request"]["supplied"]
                                  .get("propagation_azimuth_deg", 0)) != 0]
    check("no off-axis record is on the decision path, however its verdict came out",
          not off_axis_on_path, str(off_axis_on_path))
    az45 = recs["E_boundary/BOUND_azimuth45.json"]
    check("the decision states the azimuth-45 number is refused rather than used "
          "(engine said %s at %.6f m/s)"
          % (az45["verdict"], az45["observable"]["value"] or float("nan")),
          "REFUSES" in json.dumps(decision["engine_evidence"])
          and "4038.374858" in json.dumps(decision))

    print("8. the independent-validation leg")
    val = frontier["independent_validation"]
    val_rec = recs[val["record"]]
    op_silica = next(c for c in on_frontier if c["layer_code"] == 0)["operating_point"]
    shift = val_rec["observable"]["value"] - op_silica["velocity_m_per_s"]
    check("it is supported and deepens the SAFE truncation",
          val_rec["verdict"] == "supported"
          and float(val_rec["request"]["supplied"]["safe_substrate_depth_wavelengths"])
          > float(recs[op_silica["record"]]["request"]["params"][
              "safe_substrate_depth_wavelengths"]))
    check("the selected velocity moves by less than its published half width "
          "(%.2e vs %.2e m/s)" % (abs(shift), op_silica["half_width_m_per_s"]),
          abs(shift) < op_silica["half_width_m_per_s"])
    check("and the interval narrows, which is what a truncation-dominated width predicts "
          "(%.2e -> %.2e)" % (op_silica["half_width_m_per_s"],
                              val_rec["observable"]["uncertainty"]["half_width"]),
          val_rec["observable"]["uncertainty"]["half_width"]
          < op_silica["half_width_m_per_s"])

    print("9. the decision's engine evidence is what the portfolio will check")
    ev = decision["engine_evidence"]
    check("engine_evidence is non-empty", bool(ev))
    check("at least one decision_path item",
          any(item["role"] == "decision_path" for item in ev))
    for item in ev:
        rel = item["record_path"]
        path = os.path.realpath(os.path.join(STUDY, rel))
        inside = path.startswith(os.path.realpath(STUDY) + os.sep)
        if not check("%s resolves inside the study" % rel, inside):
            continue
        if not check("%s exists" % rel, os.path.isfile(path)):
            continue
        check("%s file hash matches the decision" % rel,
              sha256_file(path) == item["sha256"])
        rec = json.load(open(path, encoding="utf-8"))
        check("%s passes contract.verify" % rel, verify_record(rec))
        check("%s is the declared engine" % rel, rec["engine"]["id"] == item["engine_id"])
        check("%s role is a legal role" % rel,
              item["role"] in ("decision_path", "independent_validation",
                              "negative_control"))
        check("%s has a non-empty application relevance" % rel,
              isinstance(item.get("application_relevance"), str)
              and bool(item["application_relevance"].strip()))
        check("%s bindings equal request.supplied EXACTLY" % rel,
              item.get("application_input_bindings") == rec["request"]["supplied"],
              "declared %d keys, record supplied %d"
              % (len(item.get("application_input_bindings") or {}),
                 len(rec["request"]["supplied"])))
        if item["role"] == "decision_path":
            check("%s (decision_path) is supported" % rel, rec["verdict"] == "supported",
                  rec["verdict"])

    print("10. the decision document is internally consistent")
    body = {k: v for k, v in decision.items() if k != "decision_sha256"}
    check("decision_sha256 recomputes", decision.get("decision_sha256") == digest(body))
    check("decision_status is design_selected",
          decision["decision_status"] == "design_selected")
    check("validation_status is in_silico_candidate_for_wet_lab",
          decision["validation_status"] == "in_silico_candidate_for_wet_lab")
    check("risk_flags is a non-empty list", isinstance(decision["risk_flags"], list)
          and bool(decision["risk_flags"]))
    flag_text = json.dumps(decision["risk_flags"])
    for needle, why in (("hexagonal", "the ZnO hexagonal blind spot"),
                        ("Voigt", "the shared Voigt map behind both solvers"),
                        ("piezoelectric", "the missing electromechanical coupling"),
                        ("azimuth", "the uncovered in-plane rotation")):
        check("risk_flags name %s" % why, needle in flag_text)
    sel = decision["selected_design"]
    picked = next(c for c in on_frontier if c["layer_name"] == sel["layer_name"])
    check("the selected film thickness matches its record (%.4f nm)"
          % picked["operating_point"]["film_thickness_nm"],
          close(sel["film_thickness_nm"], picked["operating_point"]["film_thickness_nm"]))
    check("the selected velocity matches its record",
          close(sel["phase_velocity_m_per_s"], picked["operating_point"]["velocity_m_per_s"]))
    # Read the RECORD, not the frontier. `picked` is a row of a derived file; the record is
    # the thing a tamper has to get past, and its half_width is the width the whole ranking
    # and every propagated interval in this study rest on.
    sel_rec = recs[picked["operating_point"]["record"]]
    sel_rec_hw = sel_rec["observable"]["uncertainty"]["half_width"]
    sel_rec_v = sel_rec["observable"]["value"]
    check("the selected half width matches ITS RECORD, not just the frontier (%.6e)"
          % sel_rec_hw,
          close(sel["published_half_width_m_per_s"], sel_rec_hw)
          and close(picked["operating_point"]["half_width_m_per_s"], sel_rec_hw),
          "decision %r frontier %r record %r"
          % (sel["published_half_width_m_per_s"],
             picked["operating_point"]["half_width_m_per_s"], sel_rec_hw))
    check("the selected velocity matches ITS RECORD, not just the frontier (%.9f)"
          % sel_rec_v,
          close(sel["phase_velocity_m_per_s"], sel_rec_v)
          and close(picked["operating_point"]["velocity_m_per_s"], sel_rec_v))
    check("the selected record's relative half width recomputes from its own two fields "
          "(%.6e)" % (sel_rec_hw / sel_rec_v),
          close(sel_rec["observable"]["uncertainty"].get("relative_half_width"),
                sel_rec_hw / sel_rec_v, 1e-12),
          "record says %r"
          % sel_rec["observable"]["uncertainty"].get("relative_half_width"))
    # The operating-point half width is what every propagated S interval is built from, so
    # it is re-derived from the two records that carry it as well.
    for cand in on_frontier:
        r_lo = recs[cand["stencil"][0]["record"]]
        r_hi = recs[cand["stencil"][1]["record"]]
        check("%s: both stencil half widths in the frontier ARE the records'"
              % cand["layer_name"],
              close(cand["stencil"][0].get("half_width_m_per_s"),
                    r_lo["observable"]["uncertainty"]["half_width"])
              and close(cand["stencil"][1].get("half_width_m_per_s"),
                        r_hi["observable"]["uncertainty"]["half_width"]),
              "frontier %r %r records %r %r"
              % (cand["stencil"][0].get("half_width_m_per_s"),
                 cand["stencil"][1].get("half_width_m_per_s"),
                 r_lo["observable"]["uncertainty"]["half_width"],
                 r_hi["observable"]["uncertainty"]["half_width"]))
    check("the IDT period times the design frequency IS the target velocity",
          close(IDT_PERIOD_M * DESIGN_F, TARGET))

    print("11. every record in results/ is from ONE engine build, and it is the round-3 one")
    # Round 3 tightened love_limit_tolerance from 1e-04 to 1e-06 and declared two bars that
    # had been bare literals. Those three resolved parameters are a fingerprint of the build,
    # so a record produced against any earlier worker is visible here rather than inferred.
    # This replaces an earlier check that only asked whether own_case_closed_form_tolerance
    # existed: after the round-3 regeneration every record carried it, which made that check
    # vacuous instead of informative.
    ROUND3 = {"love_limit_tolerance": 1e-06,
              "scan_density_shift_tolerance": 1e-07,
              "zero_thickness_limit_tolerance": 1e-03,
              "own_case_closed_form_tolerance": 1e-06}
    stale = sorted(k for k, r in recs.items()
                   if any(r["request"]["params"].get(n) != v for n, v in ROUND3.items()))
    check("all %d records carry the round-3 resolved bars" % len(recs),
          not stale, str(stale[:4]))
    evidence_paths = {item["record_path"].replace("results/", "", 1) for item in ev}
    check("every cited evidence record is one of them",
          all(p not in stale for p in evidence_paths),
          str(sorted(p for p in evidence_paths if p in stale)))

    print()
    if fails:
        print("FAILED %d check(s):" % len(fails))
        for f in fails:
            print("  -", f)
        return 1
    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
