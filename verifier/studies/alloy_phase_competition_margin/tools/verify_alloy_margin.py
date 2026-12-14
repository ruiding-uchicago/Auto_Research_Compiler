#!/usr/bin/env python3
"""Re-derive this study's selection from its own records. No GPU, no network, no potential.

Registered as this study's `verification` command, so every check here has to be able to
fail on a tampered decision rather than restate what the decision already says.

  1. every record passes `contract.verify`, names `alloy_formation_hull`, and is `supported`
  2. every record's margin is re-derived CLOSED FORM from its own two energy secondaries:
     margin = 1000 * (E_f(solid solution) - E_hull(x)). The primary observable is never
     trusted as the source of itself.
  3. the hull each margin is measured against is rebuilt FROM SCRATCH -- a brute-force
     lower envelope over every pair of competing points, no pymatgen, written here -- from
     the prototype formation energies in the same record, and must agree with the record's
     own hull value. This is the one number a wrong hull would move, and it is the number
     the whole selection is a comparison of.
  4. the hull holds the competitors and NOT the candidate: `competing_phase_count` equals
     2 elements + the declared prototype count for that system, and the structural gate
     that counts them passed. The engine's own exclusions say this is the one way to get a
     hull margin silently wrong and that no physical gate can see it.
  5. the SELECTION is recomputed from the records: the ranking, the tie set (candidates
     whose measured seed intervals cannot be separated), and the rejected set are derived
     here from the record margins and half-widths and must equal what decision.json
     publishes. A decision that reorders or re-ties its own candidates fails here.
  6. the DETERMINISM PAIR reproduces: two byte-identical requests must give the same
     verdict and the same value, and the sign-agreement gate must NOT be `failed` inside
     its dead band. This is the regression guard for the defect the engine's independent
     reviewer found -- a bare sign test on float noise flipped the lane verdict between
     `supported` and `inconclusive` on identical input.
  7. every engine_evidence item in decision.json resolves, hashes, and its
     application_input_bindings equal the record's own request.supplied EXACTLY.
  8. decision.json's own `decision_sha256` recomputes.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = os.path.dirname(HERE)
LANE = os.path.dirname(os.path.dirname(STUDY))
sys.path.insert(0, os.path.join(LANE, "src"))
from contract import digest, verify as verify_record      # noqa: E402

ENGINE = "alloy_formation_hull"

# The competing set each system declares, as the engine's own SYSTEMS table declares it.
# Written here independently so that a change to that table does not silently change what
# this check believes it is checking.
PROTOTYPE_FRACTIONS = {"B2_AB": 0.5, "L10_AB": 0.5, "L12_A3B": 0.25, "L12_AB3": 0.75}
SYSTEM_PROTOTYPES = {
    0: ("B2_AB", "L10_AB", "L12_A3B", "L12_AB3"),      # Ni-Al
    1: ("B2_AB", "L10_AB", "L12_A3B", "L12_AB3"),      # Ti-Al
    2: ("B2_AB", "L12_A3B", "L12_AB3"),                # Cu-Ni, no stable intermetallic
    3: ("B2_AB",),                                     # Fe-Cr, refused by default
}
SYSTEM_ELEMENTS = {0: ("Ni", "Al"), 1: ("Ti", "Al"), 2: ("Cu", "Ni"), 3: ("Fe", "Cr")}

fails: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> bool:
    print("  %-72s %s%s" % (label[:72], "PASS" if ok else "FAIL",
                            "" if ok else "  -- " + detail))
    if not ok:
        fails.append(label)
    return ok


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def secondary(record: dict, name: str):
    hits = [s for s in record.get("secondary_observables", []) if s.get("name") == name]
    if len(hits) != 1:
        return None
    return hits[0].get("value")


def gate_status(record: dict, name: str):
    for g in record.get("gates", []):
        if g.get("name") == name:
            return g.get("status")
    return None


def lower_envelope_from_scratch(points, x):
    """Lowest value at `x` on the lower convex envelope of `points` = [(x_i, y_i), ...].

    Brute force on purpose: every segment between every pair of points is tested, the
    segment is kept only if no point lies below it, and the answer is the lowest such
    segment evaluated at `x`. No pymatgen, no monotone chain, no shared code with the
    engine -- an independent arithmetic path to the one number the selection compares.
    """
    best = None
    for i in range(len(points)):
        for j in range(len(points)):
            x1, y1 = points[i]
            x2, y2 = points[j]
            if not (x1 <= x <= x2) or x2 <= x1:
                continue
            t = (x - x1) / (x2 - x1)
            y = y1 + t * (y2 - y1)
            below = False
            for xk, yk in points:
                if x1 - 1e-12 <= xk <= x2 + 1e-12:
                    tk = (xk - x1) / (x2 - x1)
                    if yk < y1 + tk * (y2 - y1) - 1e-12:
                        below = True
                        break
            if below:
                continue
            if best is None or y < best:
                best = y
    return best


def load_records():
    out = {}
    for path in sorted(glob.glob(os.path.join(STUDY, "results", "*", "*.json"))):
        try:
            rec = json.load(open(path, encoding="utf-8"))
        except ValueError:
            continue
        if isinstance(rec, dict) and rec.get("contract") == "physroute.candidate_result.v2":
            out[os.path.relpath(path, STUDY)] = rec
    return out


records = load_records()
decision = json.load(open(os.path.join(STUDY, "outputs", "decision.json"),
                          encoding="utf-8"))

print("1. record integrity")
check("at least 14 candidate records are present", len(records) >= 14,
      "found %d" % len(records))
bad_hash = [k for k, r in records.items() if not verify_record(r)]
check("every record passes contract.verify (%d records)" % len(records), not bad_hash,
      "%s" % bad_hash[:3])
wrong_engine = [k for k, r in records.items() if r["engine"]["id"] != ENGINE]
check("every record was produced by %s" % ENGINE, not wrong_engine, "%s" % wrong_engine[:3])
unsupported = [k for k, r in records.items() if r["verdict"] != "supported"]
check("every record carries verdict supported", not unsupported, "%s" % unsupported[:3])

print("2. the margin is a closed-form consequence of the record's own energies")
worst = 0.0
for key, rec in sorted(records.items()):
    e_ss = secondary(rec, "formation_energy_of_the_disordered_alloy_eV_per_atom")
    e_hull = secondary(rec, "hull_formation_energy_at_the_target_composition_eV_per_atom")
    if e_ss is None or e_hull is None:
        check("%s carries both energy secondaries" % key, False, "missing")
        continue
    closed = 1000.0 * (float(e_ss) - float(e_hull))
    worst = max(worst, abs(closed - float(rec["observable"]["value"])))
check("margin = 1000*(E_f(SS) - E_hull) on every record, worst |err| %.3g meV/atom" % worst,
      worst < 1.0e-6, "worst %g" % worst)

print("3. the hull is rebuilt from scratch and agrees")
worst_hull, checked_hulls = 0.0, 0
for key, rec in sorted(records.items()):
    code = int(round(float(rec["request"]["params"]["system_code"])))
    protos = SYSTEM_PROTOTYPES[code]
    pts = [(0.0, 0.0), (1.0, 0.0)]
    ok = True
    for name in protos:
        value = secondary(rec, "formation_energy_%s_eV_per_atom" % name)
        if value is None:
            ok = False
            break
        pts.append((PROTOTYPE_FRACTIONS[name], float(value)))
    x = float(secondary(rec, "realised_b_fraction"))
    if not ok or x is None:
        check("%s carries every prototype formation energy" % key, False, "missing")
        continue
    mine = lower_envelope_from_scratch(pts, x)
    theirs = float(secondary(rec,
                             "hull_formation_energy_at_the_target_composition_eV_per_atom"))
    if mine is None:
        check("%s independent envelope is defined at x=%.4f" % (key, x), False, "")
        continue
    worst_hull = max(worst_hull, abs(mine - theirs))
    checked_hulls += 1
check("from-scratch lower envelope reproduces the record's hull on %d records, "
      "worst %.3g eV/atom" % (checked_hulls, worst_hull),
      checked_hulls >= 14 and worst_hull < 1.0e-9, "worst %g" % worst_hull)

print("4. the hull holds the competitors and not the candidate")
bad_count = []
for key, rec in sorted(records.items()):
    code = int(round(float(rec["request"]["params"]["system_code"])))
    expected = 2 + len(SYSTEM_PROTOTYPES[code])
    got = secondary(rec, "competing_phase_count")
    status = gate_status(rec,
                         "the_hull_holds_only_the_declared_competitors_and_not_the_candidate")
    if got != expected or status != "passed":
        bad_count.append("%s (count %s != %d, gate %s)" % (key, got, expected, status))
check("competing_phase_count is 2 elements + declared prototypes on every record",
      not bad_count, "; ".join(bad_count[:3]))

print("5. the selection is recomputed from the records")
grid = decision["selected_design"]["ranked_candidates"]
by_path = {}
for row in grid:
    path = os.path.join(STUDY, row["record_path"])
    rel = os.path.relpath(path, STUDY)
    rec = records.get(rel)
    if rec is None:
        check("ranked candidate %s resolves to a record" % row["record_path"], False, "")
        continue
    by_path[rel] = (row, rec)
check("every ranked candidate resolves to a record in this study",
      len(by_path) == len(grid), "%d of %d" % (len(by_path), len(grid)))

mismatch = []
for rel, (row, rec) in by_path.items():
    value = float(rec["observable"]["value"])
    unc = rec["observable"]["uncertainty"]
    half = unc.get("half_width")
    half = float(half) if isinstance(half, (int, float)) else None
    if abs(value - float(row["margin_meV_per_atom"])) > 1e-6:
        mismatch.append("%s margin %.6f != %.6f" % (rel, value, row["margin_meV_per_atom"]))
    if half is None:
        if row.get("seed_half_width_meV_per_atom") is not None:
            mismatch.append("%s publishes no interval but the row quotes one" % rel)
    elif abs(half - float(row["seed_half_width_meV_per_atom"])) > 1e-6:
        mismatch.append("%s half-width %.6f != %.6f"
                        % (rel, half, row["seed_half_width_meV_per_atom"]))
    if (row.get("system_code") != int(round(float(rec["request"]["params"]["system_code"])))
            or abs(float(row["target_b_fraction"])
                   - float(rec["request"]["params"]["target_b_fraction"])) > 1e-12):
        mismatch.append("%s composition row does not match the record's request" % rel)
check("every published margin, interval and composition comes from its record",
      not mismatch, "; ".join(mismatch[:3]))

# The ranking and the tie set, derived here rather than read.
ordered = sorted(grid, key=lambda r: float(r["margin_meV_per_atom"]))
check("ranked_candidates is published in increasing margin order",
      [r["label"] for r in ordered] == [r["label"] for r in grid],
      "published order is not the margin order")

leader = ordered[0]


def separated(a, b):
    """Are two candidates separated by more than the sum of their own measured half-widths?"""
    ha = a.get("seed_half_width_meV_per_atom") or 0.0
    hb = b.get("seed_half_width_meV_per_atom") or 0.0
    return abs(float(a["margin_meV_per_atom"]) - float(b["margin_meV_per_atom"])) > ha + hb


derived_tie = sorted(r["label"] for r in ordered if not separated(r, leader))
published_tie = sorted(decision["selected_design"]["selected_tie_set"])
check("the selected set is exactly the candidates the seed interval cannot separate "
      "from the leader", derived_tie == published_tie,
      "derived %s vs published %s" % (derived_tie, published_tie))

derived_rejected = sorted(r["label"] for r in ordered if separated(r, leader))
published_rejected = sorted(decision["selected_design"]["not_selected"])
check("the not-selected set is exactly the rest", derived_rejected == published_rejected,
      "derived %s vs published %s" % (derived_rejected, published_rejected))

# Where the ranking is NOT resolved, and where the second potential contradicts it. Both
# lists are derived here; a decision that hides either one fails.
derived_unresolved = sorted(
    [ordered[i]["label"], ordered[i + 1]["label"]]
    for i in range(len(ordered) - 1)
    if not separated(ordered[i], ordered[i + 1]))
published_unresolved = sorted(
    sorted(pair) for pair in
    decision["selected_design"]["adjacent_pairs_the_seed_interval_does_not_separate"])
check("the adjacent pairs the seed interval does not separate are published, all of them",
      derived_unresolved == published_unresolved,
      "derived %s vs published %s" % (derived_unresolved, published_unresolved))

derived_reversed = sorted(
    [ordered[i]["label"], ordered[i + 1]["label"]]
    for i in range(len(ordered) - 1)
    if (ordered[i].get("sevennet_margin_meV_per_atom") is not None
        and ordered[i + 1].get("sevennet_margin_meV_per_atom") is not None
        and float(ordered[i]["sevennet_margin_meV_per_atom"])
        > float(ordered[i + 1]["sevennet_margin_meV_per_atom"])))
published_reversed = sorted(
    sorted(pair) for pair in
    decision["selected_design"]["adjacent_pairs_the_second_potential_reverses"])
check("the adjacent pairs the second potential reverses are published, all of them",
      derived_reversed == published_reversed,
      "derived %s vs published %s" % (derived_reversed, published_reversed))

# The second potential's own margins live in the records, so its agreement with the
# selection is a measurement and not a claim.
seven = [(float(r["sevennet_margin_meV_per_atom"]), r["label"]) for r in ordered
         if r.get("sevennet_margin_meV_per_atom") is not None]
check("the second potential also puts the selected composition lowest",
      bool(seven) and min(seven)[1] == leader["label"],
      "second potential's lowest is %s" % (min(seven)[1] if seven else "n/a"))

for row in ordered:
    rec = by_path.get(os.path.relpath(os.path.join(STUDY, row["record_path"]), STUDY))
    if rec is None:
        continue
    value = secondary(rec[1], "competing_phase_margin_sevennet_meV_per_atom")
    if row.get("sevennet_margin_meV_per_atom") is None:
        continue
    if abs(float(value) - float(row["sevennet_margin_meV_per_atom"])) > 1e-6:
        check("%s second-potential margin comes from its record" % row["label"], False,
              "%r vs %r" % (value, row["sevennet_margin_meV_per_atom"]))

check("no candidate sits below its own hull, exactly as the decision states",
      all(float(r["margin_meV_per_atom"]) > 0.0 for r in ordered)
      == bool(decision["selected_design"]["nothing_in_the_candidate_set_is_below_its_hull"]),
      "a candidate's sign contradicts the decision's own statement")

margin_claim = float(decision["selection_margin"]["separation_to_the_best_rejected_"
                                                  "candidate_meV_per_atom"])
rejected_rows = [r for r in ordered if r["label"] in published_rejected]
if rejected_rows:
    gap = float(rejected_rows[0]["margin_meV_per_atom"]) - float(
        leader["margin_meV_per_atom"])
    check("the published separation to the best rejected candidate is the measured gap "
          "(%.3f meV/atom)" % gap, abs(gap - margin_claim) < 1e-6,
          "published %.6f" % margin_claim)
else:
    check("something was rejected, so the selection excluded something", False, "")

combined = float(decision["selection_margin"]["combined_seed_half_width_of_that_pair_"
                                              "meV_per_atom"])
if rejected_rows:
    derived_combined = ((leader.get("seed_half_width_meV_per_atom") or 0.0)
                        + (rejected_rows[0].get("seed_half_width_meV_per_atom") or 0.0))
    check("the published combined half-width of that pair is the measured one "
          "(%.4f meV/atom)" % derived_combined, abs(derived_combined - combined) < 1e-6,
          "published %.6f" % combined)
    check("the selection is separated by more than the interval it rests on",
          gap > derived_combined, "gap %.4f vs interval %.4f" % (gap, derived_combined))

print("6. the determinism pair reproduces")
pair = sorted(k for k in records if k.startswith(os.path.join("results",
                                                             "B_determinism_pair")))
check("the determinism pair holds exactly two records", len(pair) == 2,
      "%d found" % len(pair))
if len(pair) == 2:
    a, b = records[pair[0]], records[pair[1]]
    check("both requests are byte-identical",
          a["request_sha256"] == b["request_sha256"],
          "%s != %s" % (a["request_sha256"][:12], b["request_sha256"][:12]))
    check("both runs return the same verdict", a["verdict"] == b["verdict"],
          "%s vs %s" % (a["verdict"], b["verdict"]))
    va, vb = float(a["observable"]["value"]), float(b["observable"]["value"])
    check("both runs return the same value (%.6g and %.6g meV/atom)" % (va, vb),
          va == vb, "%r != %r" % (va, vb))
    for key, rec in ((pair[0], a), (pair[1], b)):
        status = gate_status(rec, "the_two_potentials_agree_on_the_sign_of_the_margin")
        check("%s: the sign gate is not `failed` on a margin inside its dead band"
              % os.path.basename(key), status != "failed", "status %s" % status)

print("7. the decision's engine evidence resolves, hashes and binds")
for item in decision["engine_evidence"]:
    rel = item["record_path"]
    path = os.path.join(STUDY, rel)
    if not os.path.isfile(path):
        check("%s exists" % rel, False, "missing")
        continue
    if not check("%s hashes to its declared sha256" % rel,
                 sha256_file(path) == item["sha256"], "file hash differs"):
        continue
    rec = json.load(open(path, encoding="utf-8"))
    supplied = rec.get("request", {}).get("supplied", {})
    check("%s bindings equal request.supplied exactly" % rel,
          item["application_input_bindings"] == supplied,
          "%r vs %r" % (item["application_input_bindings"], supplied))
    check("%s is supported and is this engine" % rel,
          rec["verdict"] == "supported" and rec["engine"]["id"] == item["engine_id"], "")
roles = [i["role"] for i in decision["engine_evidence"]]
check("the evidence carries a decision path, an independent validation and a negative "
      "control", {"decision_path", "independent_validation", "negative_control"} <= set(roles),
      "roles %s" % sorted(set(roles)))

print("8. the decision hashes itself")
check("decision_sha256 recomputes",
      decision.get("decision_sha256") == digest(
          {k: v for k, v in decision.items() if k != "decision_sha256"}),
      "stated %s" % str(decision.get("decision_sha256"))[:16])

print()
if fails:
    print("FAILED %d of the checks: %s" % (len(fails), fails))
    raise SystemExit(1)
print("all checks passed")
