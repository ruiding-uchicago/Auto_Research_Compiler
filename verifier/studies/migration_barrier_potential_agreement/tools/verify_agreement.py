#!/usr/bin/env python3
"""Re-derive this study's trust tier from the records on disk and compare it to what
outputs/decision.json claims.

This script is built to FAIL on a tampered decision, which is the only property of a
verifier that matters. It does not ask whether the decision is internally consistent; it
recomputes every number in the selection from the contract records and compares. Tamper
with any of these and it exits non-zero:

  * a barrier, a spread, a tier assignment or a tier boundary in decision.json
  * the membership of the declared pair set
  * an engine_evidence record_path, sha256 or application_input_bindings
  * the bytes of any record (contract.verify plus the file hash)
  * the request inside a record -- the tier is only meaningful if every pair got the
    SAME request apart from material_code and the supplied structure
  * a DELETED engine_evidence row. Added in round 4 after a mutation showed this verifier
    passed when a whole row was removed and decision_sha256 re-stamped: every declared pair
    must register exactly one decision_path row and the control must register one
    negative_control row. See section 4b.

Run:
    <lane>/.venv-lane/bin/python -B tools/verify_agreement.py
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

STUDY = Path(__file__).resolve().parents[1]
# The lane root is normally the study's grandparent. It is overridable so that
# tools/mutate_and_recheck.py can run this verifier against a COPY of the study in a temp
# directory: a verifier that can only run where it was written cannot be mutation tested.
LANE = Path(os.environ.get("PHYSROUTE_LANE_ROOT", str(STUDY.parents[1]))).resolve()
sys.path.insert(0, str(LANE / "src"))
sys.path.insert(0, str(STUDY / "tools"))

from contract import digest, verify as verify_record                 # noqa: E402
from pairs import PAIRS, DECLARED_ORDER                             # noqa: E402

ENGINE_ID = "uma_solid_migration_v2"
TIER_A_MAX_EV = 0.10
TIER_B_MAX_EV = 0.25
# Every pair must have been asked the same question apart from which crystal it is.
SHARED_REQUEST = {
    "neb_image_count": 5.0, "vacancy_fraction": 1.0e-4, "temperature_K": 298.15,
    "attempt_frequency_THz": 10.0, "coating_thickness_nm": 1.0, "potential_code": 0.0,
    "run_check_potential": 1.0, "cell_mode": 0.0, "supercell_a": 2.0,
    "supercell_b": 2.0, "supercell_c": 2.0, "supercell_atom_ceiling": 300.0,
    "split_double_hump": 0.0,
}

failures: list[str] = []


def check(ok: bool, message: str) -> bool:
    if not ok:
        failures.append(message)
    return ok


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def tier_of(spread: float) -> str:
    if spread <= TIER_A_MAX_EV:
        return "A_trusted"
    if spread <= TIER_B_MAX_EV:
        return "B_usable_with_a_named_caveat"
    return "C_not_trusted"


def main() -> int:
    decision = json.loads((STUDY / "outputs" / "decision.json").read_text("utf-8"))

    # ---------------------------------------------------------------- 0. the hash recipe
    # The lane's convention for a decision hash, the same one `studies/portfolio.py`
    # enforces on a conditional abstention: sha256 of the canonical JSON of every key
    # except the hash field itself.
    body = {k: v for k, v in decision.items() if k != "decision_sha256"}
    check(decision.get("decision_sha256") == digest(body),
          "decision.json decision_sha256 does not match its own body")

    # ---------------------------------------------------------- 1. the declared pair set
    declared = decision["selected_design"]["declared_pair_set"]
    check(declared == DECLARED_ORDER,
          f"decision declares pair set {declared} but tools/pairs.py declares "
          f"{DECLARED_ORDER}")
    check(decision["selection_objective"]["tier_boundaries_eV"]
          == {"A_trusted_max": TIER_A_MAX_EV, "B_usable_max": TIER_B_MAX_EV},
          "the tier boundaries in decision.json are not the ones this verifier enforces")

    # ------------------------------------------------- 2. every record, re-derived
    measured: dict[str, dict] = {}
    for pair_id in DECLARED_ORDER:
        path = STUDY / "results" / "two_potential_agreement" / f"{pair_id}.json"
        if not check(path.is_file(), f"missing record for {pair_id}: {path}"):
            continue
        record = json.loads(path.read_text("utf-8"))
        check(verify_record(record), f"{pair_id}: contract.verify failed")
        check(record.get("engine", {}).get("id") == ENGINE_ID,
              f"{pair_id}: record is not a {ENGINE_ID} record")

        supplied = record["request"]["supplied"]
        for name, value in SHARED_REQUEST.items():
            check(float(supplied.get(name, float("nan"))) == value,
                  f"{pair_id}: request.supplied[{name}]={supplied.get(name)!r}, expected "
                  f"{value!r} -- the tier compares pairs, so the request must be shared")
        check(float(supplied["material_code"]) == float(PAIRS[pair_id]["material_code"]),
              f"{pair_id}: material_code does not match tools/pairs.py")

        arts = record["request"]["artifacts"]
        want_crystal = PAIRS[pair_id]["crystal"] is not None
        check(bool(arts) == want_crystal,
              f"{pair_id}: artifact presence does not match tools/pairs.py")
        if want_crystal:
            content = arts[0]["content"]
            check(content.get("migrating_species")
                  == PAIRS[pair_id]["crystal"]["migrating_species"],
                  f"{pair_id}: the record's migrating_species is not the declared one")
            check(content.get("lattice_vectors_A")
                  == PAIRS[pair_id]["crystal"]["lattice_vectors_A"],
                  f"{pair_id}: the record's lattice vectors are not the declared ones")

        row: dict = {"verdict": record["verdict"]}
        obs = record["observable"]
        unc = obs.get("uncertainty", {})
        row["barrier_eV"] = obs.get("value")
        row["uncertainty_kind"] = unc.get("kind")
        if row["verdict"] == "supported" and unc.get("kind") == "model_discrepancy_interval":
            row["low"], row["high"] = float(unc["low"]), float(unc["high"])
            row["spread_eV"] = row["high"] - row["low"]
            # The spread must equal the difference between the two published tier barriers,
            # not merely be some number in the uncertainty block.
            methods = {m["potential"]: float(m["barrier_eV"]) for m in unc["methods"]}
            check(len(methods) == 2, f"{pair_id}: the interval does not carry two methods")
            check(abs(abs(list(methods.values())[0] - list(methods.values())[1])
                      - row["spread_eV"]) < 1e-9,
                  f"{pair_id}: the published interval width is not the difference between "
                  f"the two potentials' own barriers")
            row["potential_barriers_eV"] = methods
            row["tier"] = tier_of(row["spread_eV"])
        else:
            row["tier"] = "excluded"
            row["excluded_because"] = record.get("verdict_reason", "")
        row["failed_gates"] = [g["name"] for g in record["gates"] if g["status"] == "failed"]
        measured[pair_id] = row

    # ------------------------------------------------ 3. does the decision say the same?
    claimed = decision["selected_design"]["tier_assignment"]
    for pair_id in DECLARED_ORDER:
        if pair_id not in measured:
            continue
        got, want = measured[pair_id], claimed.get(pair_id)
        if not check(isinstance(want, dict), f"{pair_id}: no tier_assignment in decision"):
            continue
        check(want.get("tier") == got["tier"],
              f"{pair_id}: decision says tier {want.get('tier')!r}, the records give "
              f"{got['tier']!r}")
        for field in ("barrier_eV", "spread_eV"):
            if field in got and got[field] is not None:
                claimed_value = want.get(field)
                check(claimed_value is not None
                      and abs(float(claimed_value) - float(got[field])) <= 5.0e-7,
                      f"{pair_id}: decision says {field}={claimed_value!r}, the records "
                      f"give {got[field]!r}")

    for tier_name in ("A_trusted", "B_usable_with_a_named_caveat", "C_not_trusted",
                      "excluded"):
        want = sorted(decision["selected_design"]["tiers"].get(tier_name, []))
        got = sorted(p for p, row in measured.items() if row["tier"] == tier_name)
        check(want == got, f"tier {tier_name}: decision lists {want}, records give {got}")

    # ------------------------------------------------------- 4. the registered evidence
    for item in decision["engine_evidence"]:
        path = (STUDY / item["record_path"]).resolve()
        check(STUDY in path.parents, f"evidence path escapes the study: {item['record_path']}")
        if not check(path.is_file(), f"evidence file missing: {item['record_path']}"):
            continue
        check(sha256_file(path) == item["sha256"],
              f"evidence hash mismatch: {item['record_path']}")
        record = json.loads(path.read_text("utf-8"))
        check(verify_record(record), f"evidence failed contract.verify: {item['record_path']}")
        check(record["verdict"] == "supported",
              f"evidence is not supported: {item['record_path']}")
        check(record["request"]["supplied"] == item["application_input_bindings"],
              f"application_input_bindings are not EXACTLY request.supplied for "
              f"{item['record_path']}")
        check(item["role"] in ("decision_path", "independent_validation", "negative_control"),
              f"bad evidence role for {item['record_path']}")
    check(any(i["role"] == "decision_path" for i in decision["engine_evidence"]),
          "no decision_path evidence is registered")

    # ------------------------------- 4b. EVERY DECLARED PAIR MUST CARRY AN EVIDENCE ROW
    # ROUND-4 ADDITION, FOUND BY MUTATION AND IT IS THE ONLY CODE THIS ROUND ADDED.
    # Section 4 above validated every evidence row that was PRESENT, and nothing tied
    # `selected_design.tier_assignment` -- or the declared pair set -- to the evidence list.
    # So DELETING an entire engine_evidence row passed. MEASURED before this check existed:
    # the Na_in_NaF row was removed from a copy of outputs/decision.json, decision_sha256
    # was re-stamped over the shortened body, and this verifier printed
    # "PASS: the tier in outputs/decision.json is the tier the records give", after which
    # studies/portfolio.py counted 6 coverage rows instead of 7 without complaint. A tier
    # whose evidence list can lose a member silently is not an auditable tier.
    evidence_by_path: dict[str, list[dict]] = {}
    for item in decision["engine_evidence"]:
        evidence_by_path.setdefault(item["record_path"], []).append(item)
    for path_key, rows in evidence_by_path.items():
        check(len(rows) == 1,
              f"engine_evidence registers {path_key} {len(rows)} times; one row per record")
    for pair_id in DECLARED_ORDER:
        want = f"results/two_potential_agreement/{pair_id}.json"
        if not check(want in evidence_by_path,
                     f"{pair_id}: NO engine_evidence row registers {want}. Every declared "
                     f"pair must carry its own evidence row -- a deleted row silently "
                     f"shrinks the coverage the portfolio counts"):
            continue
        check(evidence_by_path[want][0]["role"] == "decision_path",
              f"{pair_id}: its evidence row's role is "
              f"{evidence_by_path[want][0]['role']!r}, not 'decision_path'")
    for pair_id in sorted(claimed):
        want = f"results/two_potential_agreement/{pair_id}.json"
        check(want in evidence_by_path,
              f"selected_design.tier_assignment names {pair_id} but no engine_evidence row "
              f"registers {want}")
    check("results/single_potential_control/Li_in_LiF_run_check_0.json"
          in evidence_by_path,
          "the single-potential negative control is not registered in engine_evidence")
    check(len(decision["engine_evidence"]) == len(DECLARED_ORDER) + 1,
          f"engine_evidence has {len(decision['engine_evidence'])} rows; this study "
          f"registers exactly one per declared pair plus the negative control, i.e. "
          f"{len(DECLARED_ORDER) + 1}")

    # ------------------------------------------- 5. the defects must still be carried
    flags = json.dumps(decision["risk_flags"])
    for needle in ("the_equation_of_state_fitted",
                   "the_barrier_is_near_the_published_range",
                   "the_relaxed_intermediate_did_not_collapse_into_an_endpoint",
                   "split_double_hump"):
        check(needle in flags,
              f"risk_flags no longer name {needle} -- the review's defects must travel "
              f"with the selection")
    check("DO NOT MERGE" in json.dumps(decision).upper()
          or "do_not_merge" in json.dumps(decision),
          "the decision no longer records that the engine is under a DO NOT MERGE verdict")

    print(json.dumps({"measured_tier": measured, "failures": failures}, indent=1,
                     sort_keys=True))
    if failures:
        print(f"\nFAIL: {len(failures)} check(s) failed", file=sys.stderr)
        return 1
    print("\nPASS: the tier in outputs/decision.json is the tier the records give")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
