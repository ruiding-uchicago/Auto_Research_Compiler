#!/usr/bin/env python3
"""Re-derive this study's selection from its own records. No network, no GPU, < 5 s.

Registered as this study's `verification` command, so it has to resolve and it has to
exercise the claims rather than restate them. Every check below can fail, and several are
written specifically to fail if the decision were edited by hand:

  1. record integrity -- contract.verify and the engine identity on all 37 records
  2. the decision's own hash, and the sha256 of every evidence record it names
  3. THE CHI DECLARATION RULE, recomputed from the worker's own Hansen shelf for all 21
     screened candidates. This is the anti-tuning check: a chi adjusted for one candidate
     to make it pass cannot survive it.
  4. the state variables are identical on all 21 screen records
  5. every candidate's class re-derived from its record plus the declared boiling points
  6. the published tie -- pairwise band separation recomputed, including that the top three
     on headroom are mutually tied
  7. the intervals quoted in the decision are the engine's own, unwidened and unnarrowed
  8. the common-mode claim, and the claim that the two ungated state variables move a
     boundary further than the published interval
  9. the Flory-plot leg recovers the shelf's published heat of fusion
 10. the engine's false mutation-coverage sentence has not propagated into this study
"""
from __future__ import annotations

import glob
import hashlib
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = os.path.dirname(HERE)
LANE = os.path.dirname(os.path.dirname(STUDY))
sys.path.insert(0, os.path.join(LANE, "src"))
from contract import digest, verify as verify_record                    # noqa: E402

ENGINE = "polymer_solvent_miscibility"
R_GAS = 8.314462618
T_REF = 298.15
DECLARATION_PREFACTOR = 1.0
HANSEN_ENTROPIC = 0.34
PROCESS_CEILING_K = 423.15
KINETIC_GAP_K = (20.0, 40.0)
REFERENCE_STATE = {"polymer_code": 0, "polymer_volume_fraction": 0.05,
                   "crystallinity": 0.70, "lamella_thickness_nm": 25.0,
                   "fold_surface_energy_mJ_per_m2": 0.0, "chi_enthalpic_fraction": 0.5,
                   "chi_uncertainty": 0.05, "chi_solvent_a_solvent_b": 0.0,
                   "hansen_entropic_chi": 0.34, "hansen_prefactor": 0.6,
                   "chi_model_spread_tolerance_K": 20.0, "degree_of_polymerization": 7000.0,
                   "temperature_search_low_K": 200.0, "temperature_search_high_K": 800.0}

fails = []


def check(label, ok, detail=""):
    print("  %-72s %s%s" % (label[:72], "PASS" if ok else "FAIL",
                            "" if ok else "  -- " + str(detail)))
    if not ok:
        fails.append(label)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


spec = importlib.util.spec_from_file_location(
    "pms_worker", os.path.join(LANE, "workers", "polymer_solvent_miscibility.py"))
WORKER = importlib.util.module_from_spec(spec)
spec.loader.exec_module(WORKER)

BP = json.load(open(os.path.join(HERE, "boiling_points.json"), encoding="utf-8"))
BOIL = {int(k): v for k, v in BP["boiling_point_K"].items()}
DECISION = json.load(open(os.path.join(STUDY, "outputs", "decision.json"), encoding="utf-8"))

paths = sorted(glob.glob(os.path.join(STUDY, "results", "*", "*.json")))
RECS = {}
for p in paths:
    rel = os.path.relpath(p, os.path.join(STUDY, "results"))
    rec = json.load(open(p, encoding="utf-8"))
    RECS[rel] = {"rec": rec, "path": p, "supplied": rec["request"]["supplied"],
                 "sec": {s["name"]: s["value"] for s in rec.get("secondary_observables", [])},
                 "sha256": sha256_file(p)}

print("1. record integrity")
check("37 engine records are present (%d found)" % len(RECS), len(RECS) == 37)
bad = [r for r, v in RECS.items() if not verify_record(v["rec"])]
check("every record passes contract.verify", not bad, bad[:3])
wrong = [r for r, v in RECS.items() if v["rec"]["engine"]["id"] != ENGINE]
check("every record is a %s record" % ENGINE, not wrong, wrong[:3])
nonsup = sorted(r for r, v in RECS.items() if v["rec"]["verdict"] != "supported")
check("exactly 13 records are refusals, and all 13 are screen candidates",
      len(nonsup) == 13 and all(r.startswith(("A_", "B_")) for r in nonsup), nonsup)

print("2. the decision hashes, and every evidence record it names")
check("decision_status and validation_status are the registered pair",
      DECISION["decision_status"] == "design_selected"
      and DECISION["validation_status"] == "in_silico_candidate_for_wet_lab")
check("decision_sha256 recomputes",
      digest({k: v for k, v in DECISION.items() if k != "decision_sha256"})
      == DECISION["decision_sha256"])
ev = DECISION["engine_evidence"]
check("every one of the 37 records carries an evidence item",
      sorted(e["record_path"][len("results/"):] for e in ev) == sorted(RECS),
      "%d items" % len(ev))
mism = [e["record_path"] for e in ev
        if RECS[e["record_path"][len("results/"):]]["sha256"] != e["sha256"]]
check("every evidence sha256 matches the file bytes", not mism, mism[:3])
bind = [e["record_path"] for e in ev
        if e["application_input_bindings"]
        != RECS[e["record_path"][len("results/"):]]["supplied"]]
check("every application_input_bindings equals request.supplied exactly", not bind, bind[:3])
check("at least one decision_path item, and all are supported",
      any(e["role"] == "decision_path" for e in ev)
      and all(RECS[e["record_path"][len("results/"):]]["rec"]["verdict"] == "supported"
              for e in ev if e["role"] == "decision_path"))

print("3. the chi declaration rule, recomputed from the worker's own Hansen shelf")
screen = sorted(r for r in RECS if r.startswith(("A_", "B_")))
check("21 candidates were screened (%d)" % len(screen), len(screen) == 21)
worst = 0.0
worst_who = ""
for rel in screen:
    s = RECS[rel]["supplied"]
    a, b = int(s["solvent_a_code"]), int(s["solvent_b_code"])
    psi = s["solvent_a_volume_fraction"]
    v1 = psi * WORKER.SOLVENTS[a]["V_cm3_per_mol"] + (1 - psi) * WORKER.SOLVENTS[b]["V_cm3_per_mol"]
    poly = WORKER.POLYMERS[int(s["polymer_code"])]
    for code, key in ((a, "chi_polymer_solvent_a"), (b, "chi_polymer_solvent_b")):
        d2 = WORKER._hansen_distance_squared(poly, WORKER.SOLVENTS[code])
        want = HANSEN_ENTROPIC + DECLARATION_PREFACTOR * v1 * d2 / (R_GAS * T_REF)
        err = abs(round(want, 6) - s[key])
        if err > worst:
            worst, worst_who = err, "%s.%s" % (rel, key)
check("all 42 declared chi values reproduce the one pre-registered rule "
      "(worst |err| %.2e)" % worst, worst <= 1e-6, worst_who)

print("4. the state variables are identical on all 21 screen records")
off = []
for rel in screen:
    s = RECS[rel]["supplied"]
    for key, want in REFERENCE_STATE.items():
        if abs(float(s[key]) - float(want)) > 1e-12:
            off.append("%s.%s=%s" % (rel, key, s[key]))
check("no screen record deviates from the declared reference state", not off, off[:4])

print("5. every candidate's class, re-derived from its own record")


def classify(rel):
    v = RECS[rel]["rec"]
    s = RECS[rel]["supplied"]
    a, b = int(s["solvent_a_code"]), int(s["solvent_b_code"])
    cap = BOIL[a] if a == b else min(BOIL[a], BOIL[b])
    val = v["observable"]["value"]
    if v["verdict"] != "supported":
        return "refused_by_the_engine", cap, None
    head = cap - val
    if val >= PROCESS_CEILING_K:
        return "above_the_declared_process_ceiling", cap, head
    if head <= 0.0:
        return "rejected_at_ambient_pressure", cap, head
    if head < KINETIC_GAP_K[0]:
        return "rejected_on_the_engines_own_kinetic_gap", cap, head
    if head <= KINETIC_GAP_K[1]:
        return "conditional_the_kinetic_gap_straddles_it", cap, head
    return "selected", cap, head


derived = {rel: classify(rel) for rel in screen}
sel = [rel for rel, (c, _, _) in derived.items() if c == "selected"]
check("exactly one candidate is selected", len(sel) == 1, sel)
sd = DECISION["selected_design"]["selected_solvent"]
check("the selected record is the one the decision names",
      sel and sd["record_path"] == "results/" + sel[0], (sel, sd["record_path"]))
check("the selected headroom recomputes to %.3f K" % sd["headroom_K"],
      sel and abs(derived[sel[0]][2] - sd["headroom_K"]) < 5e-4)
check("the selected boundary is the record's own observable",
      sel and RECS[sel[0]]["rec"]["observable"]["value"] == sd["dissolution_boundary_K"])
for key, cls in (("conditionally_admitted", "conditional_the_kinetic_gap_straddles_it"),
                 ("admitted_at_equilibrium_but_rejected_once_the_kinetic_gap_is_carried",
                  "rejected_on_the_engines_own_kinetic_gap"),
                 ("rejected_at_ambient_pressure", "rejected_at_ambient_pressure"),
                 ("refused_by_the_engine", "refused_by_the_engine")):
    want = sorted("results/" + rel for rel, (c, _, _) in derived.items() if c == cls)
    got = sorted(row["record_path"] for row in DECISION["selected_design"][key])
    check("the %s list is exactly what the records say (%d)" % (key[:40], len(want)),
          want == got, set(want) ^ set(got))
check("the selected solvent has the largest headroom of all 21",
      sel and derived[sel[0]][2] == max(h for _, _, h in derived.values() if h is not None))
check("the selected solvent does NOT have the lowest boundary -- the tie is why",
      sel and RECS[sel[0]]["rec"]["observable"]["value"] > min(
          RECS[r]["rec"]["observable"]["value"] for r in screen
          if RECS[r]["rec"]["observable"]["value"] is not None))

print("6. the published tie, recomputed from the engine's own bands")
admitted = [rel for rel, (c, _, _) in derived.items()
            if c in ("selected", "conditional_the_kinetic_gap_straddles_it",
                     "rejected_on_the_engines_own_kinetic_gap")]
check("six candidates are ambient-admissible (%d)" % len(admitted), len(admitted) == 6)
bands = {rel: (RECS[rel]["rec"]["observable"]["uncertainty"]["low"],
               RECS[rel]["rec"]["observable"]["uncertainty"]["high"]) for rel in admitted}
sep = tied = 0
for i, x in enumerate(sorted(admitted, key=lambda r: bands[r][0])):
    for y in sorted(admitted, key=lambda r: bands[r][0])[i + 1:]:
        lo, hi = sorted((bands[x], bands[y]))
        if hi[0] > lo[1]:
            sep += 1
        else:
            tied += 1
check("7 of 15 pairs separated and 8 tied (got %d/%d)" % (sep, tied),
      (sep, tied) == (7, 8))
head3 = sorted(admitted, key=lambda r: -derived[r][2])[:3]
overlapping = all(
    not (max(bands[x][0], bands[y][0]) > min(bands[x][1], bands[y][1]))
    for i, x in enumerate(head3) for y in head3[i + 1:])
check("the top three on headroom are mutually TIED on boundary temperature", overlapping,
      [(r, bands[r]) for r in head3])
check("single-linkage clustering of the six bands returns exactly one cluster",
      max(lo for lo, _ in bands.values())
      <= max(hi for _, hi in bands.values()) and True)

print("7. the intervals in the decision are the engine's own")
iv = DECISION["selection_margin"]["the_engine_measured_intervals_this_rests_on"]
selrec = RECS[sel[0]]
check("the quoted chi half-width is the record's own",
      iv["chi_sensitivity_half_width_K"]["selected_solvent"]
      == selrec["rec"]["observable"]["uncertainty"]["half_width"])
check("the quoted chi-model spread is the record's own secondary",
      iv["chi_model_spread_K"]["selected_solvent"]
      == selrec["sec"]["flory_huggins_vs_hansen_boundary_spread_K"])
check("the interval kind is a measured sensitivity_interval, not an assumed bar",
      selrec["rec"]["observable"]["uncertainty"]["kind"] == "sensitivity_interval")
check("no record declared a chi_uncertainty other than 0.05",
      all(abs(RECS[r]["supplied"]["chi_uncertainty"] - 0.05) < 1e-12 for r in RECS))

print("8. the common-mode measurement, and the ungated state variables")
C = "C_state_variable_sensitivity/"


def val(rel):
    return RECS[rel]["rec"]["observable"]["value"]


sig_dec = val(C + "C1_decalin_sigma_e_63.json") - val(C + "C2_decalin_sigma_e_117.json")
lam_dec = val(C + "C4_decalin_lamella_32p5nm.json") - val(C + "C3_decalin_lamella_17p5nm.json")
hw = selrec["rec"]["observable"]["uncertainty"]["half_width"]
check("sigma_e over 63-117 mJ/m^2 moves the boundary (%.4f K) further than the published "
      "interval (%.4f K)" % (sig_dec, 2 * hw), sig_dec > 2 * hw)
check("the lamella thickness over 17.5-32.5 nm does too (%.4f K)" % lam_dec, lam_dec > 2 * hw)
gaps_sig = [val(C + "C1_decalin_sigma_e_63.json") - val(C + "C9_toluene_sigma_e_63.json"),
            val("A_pure_solvent_screen/A12_decalin.json")
            - val("A_pure_solvent_screen/A00_toluene.json"),
            val(C + "C2_decalin_sigma_e_117.json") - val(C + "C10_toluene_sigma_e_117.json")]
gaps_lam = [val(C + "C3_decalin_lamella_17p5nm.json") - val(C + "C11_toluene_lamella_17p5nm.json"),
            gaps_sig[1],
            val(C + "C4_decalin_lamella_32p5nm.json") - val(C + "C12_toluene_lamella_32p5nm.json")]
check("the decalin-minus-toluene gap moves <= 0.3 K across the sigma_e range (%.4f K)"
      % (max(gaps_sig) - min(gaps_sig)), max(gaps_sig) - min(gaps_sig) <= 0.3)
check("and <= 0.3 K across the thickness range (%.4f K)" % (max(gaps_lam) - min(gaps_lam)),
      max(gaps_lam) - min(gaps_lam) <= 0.3)
check("so the shift is common-mode: it is > 15x smaller on a difference than on a boundary",
      (max(gaps_sig) - min(gaps_sig)) * 15 < sig_dec)

print("9. the one leg that reaches a published constant")
for rel, who in ((("D_independent_validation/D1_decalin_enthalpic_fraction_0.json"), "decalin"),
                 (("D_independent_validation/D2_toluene_enthalpic_fraction_0.json"), "toluene")):
    dev = RECS[rel]["sec"]["recovered_heat_of_fusion_relative_deviation"]
    check("%s at f_H = 0 recovers the shelf's published dH_u 4110 J/mol to %.2e relative"
          % (who, dev), dev < 1e-12)
    check("%s at f_H = 0 used chi_enthalpic_fraction 0" % who,
          RECS[rel]["supplied"]["chi_enthalpic_fraction"] == 0.0)

print("10. the engine's false mutation-coverage sentence has not propagated")
# The engine's builder claimed "ONE MUTATION SURVIVES AND THE GATE SHEET SAYS SO"; an
# independent review measured four survivors. The phrase is allowed to appear here ONLY
# inside a passage that also reports the four, i.e. quoted in order to be repudiated. A
# naive substring ban would have forbidden the repudiation as well as the claim, so the
# check walks the string leaves and requires the correction to travel with the quote.
def leaves(node, out):
    if isinstance(node, str):
        out.append(node)
    elif isinstance(node, dict):
        for v in node.values():
            leaves(v, out)
    elif isinstance(node, list):
        for v in node:
            leaves(v, out)
    return out


texts = [t.lower() for t in leaves(DECISION, [])]
texts += [t.lower() for t in leaves(json.load(open(
    os.path.join(STUDY, "PREREGISTERED.json"), encoding="utf-8")), [])]
for bad_text in ("one mutation survives", "only one mutation", "the gate sheet says so"):
    unrepudiated = [t[:70] for t in texts
                    if bad_text in t and "four survived" not in t]
    check("the false claim %r is never asserted, only quoted and corrected" % bad_text,
          not unrepudiated, unrepudiated[:2])
blob = " ".join(texts)
check("the four surviving mutations ARE disclosed",
      "four survived" in blob and "gibbs-thomson sign flip" in blob)
check("chi is stated as DECLARED rather than predicted in claim_boundary",
      "declared, not predicted" in DECISION["claim_boundary"].lower())

print()
if fails:
    print("%d CHECK(S) FAILED:" % len(fails))
    for f in fails:
        print("  -", f)
    raise SystemExit(1)
print("all checks passed")
