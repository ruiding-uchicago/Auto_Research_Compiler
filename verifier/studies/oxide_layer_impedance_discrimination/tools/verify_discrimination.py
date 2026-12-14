#!/usr/bin/env python3
"""Re-derive this study's selection from its own records. No engine re-run, no network.

Registered as this study's `verification` command, so it has to resolve and it has to be
able to FAIL. Eight checks, each of which bites on a different kind of tampering:

  1. every archived record passes `contract.verify` and names this engine
  2. the ranking statistic S(f) is recomputed from the records and the published argmax,
     maximum and 0.9-of-optimum band are reproduced from it -- edit the published
     frequency, the published separation or a record's observable and this fails
  3. the comparator pair really is DC-matched, against each record's own
     `dc_real_impedance_closed_form_ohm`, so the selection cannot be a resistance reading
  4. the published TIE is a tie: at 31.6 kHz S < 1 and the two sensitivity intervals
     overlap
  5. every S in the published tier and every S in the two interval-knob ladders is
     recomputed from the records
  6. the coverage-confound crossing is reproduced from its bracketing records
  7. the negative control is NOT supported, its Kramers-Kronig residual exceeds the
     declared tolerance, and it is the causality gate that failed
  8. every evidence item resolves, its sha256 matches the file bytes, its
     `application_input_bindings` equals the record's `request.supplied` EXACTLY, and the
     decision's own payload hash verifies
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
from contract import digest, verify as verify_record             # noqa: E402

ENGINE = "oxide_stack_eis"
TOL = 1e-9
fails: list[str] = []


def check(label, ok, detail=""):
    print("  %-62s %s%s" % (label, "PASS" if ok else "FAIL",
                            "" if ok else "  -- " + detail))
    if not ok:
        fails.append(label)


def close(a, b, rel=1e-9):
    if a is None or b is None:
        return False
    scale = max(1.0, abs(a), abs(b))
    return abs(a - b) <= rel * scale


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


MAP = json.load(open(os.path.join(STUDY, "results", "RECORD_MAP.json"), encoding="utf-8"))
DECISION = json.load(open(os.path.join(STUDY, "outputs", "decision.json"), encoding="utf-8"))
CACHE: dict[str, dict] = {}


def rel_path(tag):
    sub, name = MAP[tag]
    return os.path.join("results", sub, name)


def rec(tag):
    if tag not in CACHE:
        CACHE[tag] = json.load(open(os.path.join(STUDY, rel_path(tag)), encoding="utf-8"))
    return CACHE[tag]


def val(tag):
    r = rec(tag)
    u = r["observable"]["uncertainty"]
    return (r["observable"]["value"], u.get("half_width"), u.get("low"), u.get("high"))


def S(tag_a, tag_b):
    va, ha, _, _ = val(tag_a)
    vb, hb, _, _ = val(tag_b)
    return abs(va - vb) / (ha + hb)


FB = {0.0: "fb0p0", 0.005: "fb0p005", 0.02: "fb0p02", 0.05: "fb0p05", 0.1: "fb0p1",
      0.2: "fb0p2"}
COARSE = ["0p01", "0p0316228", "0p1", "0p316228", "1", "3p16228", "10", "31p6228", "100",
          "316p228", "1000", "3162p28", "10000", "31622p8", "100000"]
COARSE_HZ = [0.01, 0.0316227766, 0.1, 0.316227766, 1.0, 3.16227766, 10.0, 31.6227766,
             100.0, 316.227766, 1000.0, 3162.27766, 10000.0, 31622.7766, 100000.0]
FINE = [("0p4", 0.4), ("0p5", 0.5), ("0p63095734", 0.63095734), ("0p79432823", 0.79432823),
        ("1", 1.0), ("1p25892541", 1.25892541), ("1p58489319", 1.58489319), ("2", 2.0),
        ("2p51188643", 2.51188643)]

print("1. record integrity")
bad, wrong_engine, n = [], [], 0
for tag in sorted(MAP):
    p = os.path.join(STUDY, rel_path(tag))
    if not os.path.isfile(p):
        bad.append(tag + " (missing)")
        continue
    r = rec(tag)
    if r.get("contract") != "physroute.candidate_result.v2":
        bad.append(tag + " (not a candidate record)")
        continue
    n += 1
    if not verify_record(r):
        bad.append(tag)
    if r.get("engine", {}).get("id") != ENGINE:
        wrong_engine.append(tag)
check("every archived record passes contract.verify (%d records)" % n,
      not bad and n >= 230, "%d bad: %s" % (len(bad), bad[:3]))
check("every record was produced by %s" % ENGINE, not wrong_engine,
      str(wrong_engine[:3]))

print("2. the ranking is recomputed from the records, not read from the decision")
sel = DECISION["selected_design"]
sep = sel["separation_at_the_selected_setting"]
s_coarse = {hz: S("ox_fb0p02_f" + t, "ct_fb0p02_f" + t)
            for t, hz in zip(COARSE, COARSE_HZ)}
s_fine = {hz: S("ox_fb0p02_f" + t, "ct_fb0p02_f" + t) for t, hz in FINE}
argmax_hz = max(s_coarse, key=lambda k: s_coarse[k])
check("the decade-grid argmax is the selected frequency",
      close(argmax_hz, sel["declared_frequency_Hz"]),
      "argmax %r, selected %r" % (argmax_hz, sel["declared_frequency_Hz"]))
check("the fine-grid argmax is the selected frequency too",
      close(max(s_fine, key=lambda k: s_fine[k]), sel["declared_frequency_Hz"]),
      "argmax %r" % max(s_fine, key=lambda k: s_fine[k]))
best = s_coarse[argmax_hz]
check("the published separation in half-widths is reproduced",
      close(best, sep["separation_in_engine_half_widths"]),
      "recomputed %r, published %r" % (best, sep["separation_in_engine_half_widths"]))
v_ox, h_ox, lo_ox, hi_ox = val("ox_fb0p02_f1")
v_ct, h_ct, lo_ct, hi_ct = val("ct_fb0p02_f1")
check("the published separation in ohm is reproduced",
      close(abs(v_ox - v_ct), sep["separation_ohm"]))
check("the published worst-case interval-to-interval gap is reproduced",
      close(lo_ox - hi_ct, sep["worst_case_interval_to_interval_gap_ohm"]))
band = sel["usable_frequency_band_Hz"]["within_10_percent_of_the_optimum"]
in_band = [hz for hz, s in s_fine.items() if s >= 0.9 * best]
check("the 0.9-of-optimum band is exactly the fine-grid points that reach it",
      close(min(in_band), band[0]) and close(max(in_band), band[1]),
      "recomputed [%r, %r], published %r" % (min(in_band), max(in_band), band))
check("no frequency on either grid beats the selected one",
      best >= max(list(s_coarse.values()) + list(s_fine.values())) - 1e-12)

print("3. the comparator pair is DC-matched, so the selection is not a resistance reading")


def dc(tag):
    return {s["name"]: s["value"]
            for s in rec(tag)["secondary_observables"]}["dc_real_impedance_closed_form_ohm"]


gap = abs(dc("ox_fb0p02_f1") - dc("ct_fb0p02_f1")) / dc("ox_fb0p02_f1")
check("the two electrodes' closed-form dc real impedances agree to < 1e-8", gap < 1e-8,
      "relative gap %.3e" % gap)
check("that dc gap is orders below the interval the selection rests on",
      abs(dc("ox_fb0p02_f1") - dc("ct_fb0p02_f1")) < 1e-3 * h_ox,
      "%.3e ohm against a half-width of %.3f ohm"
      % (abs(dc("ox_fb0p02_f1") - dc("ct_fb0p02_f1")), h_ox))

print("4. the published tie is a tie")
tie = DECISION["selection_margin"]["the_published_tie"]
s_tie = S("ox_fb0p02_f31622p8", "ct_fb0p02_f31622p8")
check("S at 31.6 kHz is reproduced and is below the S >= 1 bar",
      close(s_tie, tie["at_31_6_kHz"]["separation_half_widths"]) and s_tie < 1.0,
      "recomputed %r" % s_tie)
_, _, tlo_ox, thi_ox = val("ox_fb0p02_f31622p8")
_, _, tlo_ct, thi_ct = val("ct_fb0p02_f31622p8")
check("the two sensitivity intervals really overlap at 31.6 kHz",
      not (tlo_ox > thi_ct or tlo_ct > thi_ox),
      "[%r,%r] vs [%r,%r]" % (tlo_ox, thi_ox, tlo_ct, thi_ct))
check("S crosses 1 between the two archived edge records",
      S("ox_edge16000", "ct_edge16000") >= 1.0 > S("ox_edge20000", "ct_edge20000"),
      "16 kHz %.4f, 20 kHz %.4f" % (S("ox_edge16000", "ct_edge16000"),
                                    S("ox_edge20000", "ct_edge20000")))

print("5. the tier and both interval-knob ladders are recomputed")
tier = DECISION["selection_margin"]["the_electrode_condition_tier"]
bad_tier = []
for fb, tag in FB.items():
    got = S("ox_%s_f1" % tag, "ct_%s_f1" % tag)
    want = tier[str(fb)]["separation_half_widths_at_1Hz"]
    if not close(got, want):
        bad_tier.append((fb, got, want))
check("every published tier S is the records' own", not bad_tier, str(bad_tier[:2]))
usable = [fb for fb in FB if fb > 0.0]
check("S falls monotonically with bare area over the usable tier",
      all(S("ox_%s_f1" % FB[a], "ct_%s_f1" % FB[a])
          > S("ox_%s_f1" % FB[b], "ct_%s_f1" % FB[b])
          for a, b in zip(sorted(usable), sorted(usable)[1:])))
check("the excluded f = 0 row really does have the collapsed interval the flag names",
      val("ox_fb0p0_f316p228")[1] < 1.0 and tier["0.0"]["usable"] is False,
      "half-width %r" % val("ox_fb0p0_f316p228")[1])
knobs = DECISION["selection_margin"]["robustness_over_the_engines_own_interval_knobs"]
bad_knob = []
for name, prefix in (("element_tolerance_relative", "tol"),
                     ("assumed_relative_noise", "nz")):
    for key, row in knobs[name].items():
        t = ("%s%s" % (prefix, key)).replace(".", "p")
        got = S("ox_" + t, "ct_" + t)
        if not close(got, row["separation_half_widths"]):
            bad_knob.append((name, key, got, row["separation_half_widths"]))
check("every published knob-ladder S is the records' own", not bad_knob,
      str(bad_knob[:2]))
worst = min(row["separation_half_widths"] for name in knobs
            if isinstance(knobs[name], dict) and name != "read_it_as"
            for row in knobs[name].values())
check("the margin stays above the S >= 1 bar at every declared knob setting", worst > 1.0,
      "worst %r" % worst)

print("6. the coverage confound crossing is reproduced from its bracketing records")
lo_v = val("ox_conf_fb0p28")[0]
hi_v = val("ox_conf_fb0p29")[0]
crossing = 0.28 + (lo_v - v_ct) * 0.01 / (lo_v - hi_v)
flag = [f for f in DECISION["risk_flags"] if "COVERAGE CONFOUND" in f["flag"]]
check("a risk flag names the coverage confound", len(flag) == 1)
check("the two bracketing records really bracket the faradaic electrode's reading",
      hi_v < v_ct < lo_v, "%r < %r < %r" % (hi_v, v_ct, lo_v))
check("the crossing quoted in that flag is the records' own",
      flag and ("%.3f" % crossing) in flag[0]["detail"], "recomputed %.4f" % crossing)
check("the crossing lies above the engine's own soft ceiling of 0.2", crossing > 0.2,
      "%.4f" % crossing)

print("7. the negative control is rejected, by the gate that is supposed to reject it")
nc = rec("negctl_nonpassive_fb0p02_f1")
failed = [g["name"] for g in nc["gates"] if g["status"] == "failed"]
kk = {s["name"]: s["value"] for s in nc["secondary_observables"]}
check("the control is not supported", nc["verdict"] != "supported", nc["verdict"])
check("`kramers_kronig_consistent` is the gate that failed",
      failed == ["kramers_kronig_consistent"], str(failed))
check("its worst Kramers-Kronig residual exceeds the declared tolerance",
      kk["kramers_kronig_worst_residual_percent"]
      > nc["request"]["params"]["kramers_kronig_residual_tolerance_percent"],
      "%r %%" % kk["kramers_kronig_worst_residual_percent"])
ok_kk = {s["name"]: s["value"]
         for s in rec("ox_fb0p02_f1")["secondary_observables"]}
check("the selected passive run is 1000x under the same tolerance",
      ok_kk["kramers_kronig_worst_residual_percent"] * 1000
      < nc["request"]["params"]["kramers_kronig_residual_tolerance_percent"],
      "%r %%" % ok_kk["kramers_kronig_worst_residual_percent"])
check("the control declared the non-passive knob",
      nc["request"]["supplied"].get("non_passive_control") == 1.0)

print("8. the decision's own evidence resolves, hashes and binds")
roles = set()
bad_ev = []
for item in DECISION["engine_evidence"]:
    p = os.path.join(STUDY, item["record_path"])
    roles.add(item["role"])
    if not os.path.isfile(p):
        bad_ev.append((item["record_path"], "missing"))
        continue
    if sha256_file(p) != item["sha256"]:
        bad_ev.append((item["record_path"], "hash"))
        continue
    r = json.load(open(p, encoding="utf-8"))
    if not verify_record(r):
        bad_ev.append((item["record_path"], "contract"))
    if item["application_input_bindings"] != r["request"]["supplied"]:
        bad_ev.append((item["record_path"], "bindings"))
    if item["engine_id"] != r["engine"]["id"]:
        bad_ev.append((item["record_path"], "engine"))
check("every evidence record resolves, hashes and binds exactly (%d items)"
      % len(DECISION["engine_evidence"]), not bad_ev, str(bad_ev[:3]))
check("at least one decision_path item", "decision_path" in roles)
check("a negative control is carried", "negative_control" in roles)
supported = [item["record_path"] for item in DECISION["engine_evidence"]
             if item["role"] != "negative_control"
             and json.load(open(os.path.join(STUDY, item["record_path"]),
                                encoding="utf-8"))["verdict"] != "supported"]
check("every non-control evidence record is `supported`", not supported,
      str(supported[:3]))
body = {k: v for k, v in DECISION.items() if k != "payload_sha256"}
check("the decision's payload hash verifies",
      digest(body) == DECISION.get("payload_sha256"))
check("the decision selects a design and declares the wet-lab status",
      DECISION["decision_status"] == "design_selected"
      and DECISION["validation_status"] == "in_silico_candidate_for_wet_lab")

print()
if fails:
    print("FAILED %d check(s): %s" % (len(fails), "; ".join(fails)))
    raise SystemExit(1)
print("all checks passed")
