#!/usr/bin/env python3
"""Write results/ROUND4_HASH_ACCOUNTING.json: what the round-4 TEXT change did to every
record's `result_sha256`, measured per record rather than inferred.

WHY THIS FILE EXISTS, AND WHY ITS "BEFORE" SIDE IS NOT A DIRECTORY. Round 4 changed no gate,
no bar, no floor, no tolerance and no default. It changed PROSE: a gate's `detail` string
(`the_barrier_is_near_the_published_range`), ENTRY['scope']-adjacent text and, above all,
ENTRY['exclusions'], which `model_validity` embeds in every record. `gates[].detail` and
`model_validity` are both inside the digest and src/contract.py HASH_EXCLUDES covers
neither, so every stored `result_sha256` under results/ necessarily moved even though not one
number did. "The value did not change, so the hash did not change" is exactly the inference
this lane has refused before, so the measurement is recorded here.

The "before" side is read from results/ROUND3_HASH_ACCOUNTING.json's `after_round3` block,
which IS the pre-round-4 state of every record and is itself an audit artifact written when
those records were produced. It was independently confirmed against the files on disk before
the round-4 regeneration began. The "after" side is read from the records now on disk, which
were produced by replaying each one through src/lane.py run_one with its own
request['supplied'] (tools/run_pair.py).

    <lane>/.venv-lane/bin/python -B tools/round4_hash_accounting.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

STUDY = Path(__file__).resolve().parents[1]
LANE = STUDY.parents[1]
sys.path.insert(0, str(LANE / "src"))
import contract                                                      # noqa: E402

REL = ["single_potential_control/Li_in_LiF_run_check_0.json"] + [
    f"two_potential_agreement/{p}.json" for p in
    ("Li_in_LiF", "Li_in_Li2O", "Li_in_LiCl", "Li_in_Li2S", "Na_in_NaF", "Na_in_NaCl")]

GATE = "the_barrier_is_near_the_published_range"
# The four substrings the round-3 gate detail did NOT contain and the round-4 one does. They
# are the text edit that moved every hash, so they are checked rather than asserted.
SPLIT_MARKERS = ("split", "E_eff", "ENERGY SPAN", "TWO-STEP")


def facts(rec: dict) -> dict:
    obs = rec.get("observable") or {}
    unc = obs.get("uncertainty") or {}
    names = [g["name"] for g in rec["gates"]]
    detail = next((g["detail"] for g in rec["gates"] if g["name"] == GATE), "")
    return {
        "result_sha256": rec["result_sha256"],
        "request_sha256": rec["request_sha256"],
        "verdict": rec["verdict"],
        "value_eV": obs.get("value"),
        "uncertainty_kind": unc.get("kind"),
        "half_width_eV": unc.get("half_width"),
        "gate_count": len(names),
        "gate_summary": rec["gate_summary"],
        "contract_verify": contract.verify(rec),
        "has_the_barrier_is_near_the_published_range": GATE in names,
        "status_of_that_gate": next(
            (g["status"] for g in rec["gates"] if g["name"] == GATE), None),
        "that_gates_detail_names_the_split_interaction":
            all(m in detail for m in SPLIT_MARKERS),
        "that_gates_detail_length": len(detail),
        "model_validity_exclusion_count": len(
            (rec.get("model_validity") or {}).get("exclusions") or []),
        "escalation_required": rec["recommended_next_action"]["escalation_required"],
    }


def main() -> int:
    prior = json.loads(
        (STUDY / "results" / "ROUND3_HASH_ACCOUNTING.json").read_text("utf-8"))
    before_by_rel = {r["record"]: r["after_round3"] for r in prior["records"]}
    rows = []
    for rel in REL:
        after = json.loads((STUDY / "results" / rel).read_text("utf-8"))
        b, a = before_by_rel[rel], facts(after)
        rows.append({
            "record": rel,
            "before_round4": b,
            "after_round4": a,
            "result_sha256_moved": b["result_sha256"] != a["result_sha256"],
            "request_sha256_moved": b["request_sha256"] != a["request_sha256"],
            "verdict_moved": b["verdict"] != a["verdict"],
            "value_moved": b["value_eV"] != a["value_eV"],
            "half_width_moved": b["half_width_eV"] != a["half_width_eV"],
            "uncertainty_kind_moved": b["uncertainty_kind"] != a["uncertainty_kind"],
            "gate_count_delta": a["gate_count"] - b["gate_count"],
            "gate_summary_moved": b["gate_summary"] != a["gate_summary"],
            "escalation_moved": b["escalation_required"] != a["escalation_required"],
            "barrier_gate_status_moved":
                b["status_of_that_gate"] != a["status_of_that_gate"],
        })
    out = {
        "what": "per-record effect of the round-4 TEXT-ONLY change on result_sha256, "
                "measured by replaying every record through src/lane.py run_one with its "
                "own request['supplied'] (tools/run_pair.py) and comparing against the "
                "pre-round-4 facts recorded in results/ROUND3_HASH_ACCOUNTING.json",
        "what_round_4_changed": "prose only. No gate was added or removed, no bar, floor, "
            "ceiling, tolerance or default was touched. The text edits that reach a record "
            "are (a) the detail string of "
            "`the_barrier_is_near_the_published_range`, which now names what it compares "
            "under split_double_hump=1, and (b) ENTRY['exclusions'], which gained two "
            "named holes (the |B0| magnitude floor the guard does not have, and the two "
            "bars built out of `travelled` rather than `hop_distance`), withdrew the false "
            "sentence 'NOTHING CONSTRAINS IT' about the split observable, and deleted the "
            "0.8236923 eV bypass value the worker docstring had already deleted.",
        "why_the_hash_must_move": "src/contract.py HASH_EXCLUDES is (duration_seconds, "
            "result_sha256, hash_excludes, case_id, case_title, case_scenario, case_source, "
            "case_expectation, worker_stderr_tail). It covers neither `gates[].detail` nor "
            "`model_validity`, so a change to either moves result_sha256 on every record "
            "while every number in the record stays put.",
        "what_must_NOT_have_moved": "verdict, observable value, uncertainty kind, "
            "half_width, gate count, gate_summary, escalation_required, request_sha256 and "
            "the status of the restored barrier gate -- on all seven records. A moved one is "
            "a round-4 failure, not a round-4 result.",
        "records": rows,
        "summary": {
            "records": len(rows),
            "result_sha256_moved": sum(1 for r in rows if r["result_sha256_moved"]),
            "request_sha256_moved": sum(1 for r in rows if r["request_sha256_moved"]),
            "verdict_moved": sum(1 for r in rows if r["verdict_moved"]),
            "value_moved": sum(1 for r in rows if r["value_moved"]),
            "half_width_moved": sum(1 for r in rows if r["half_width_moved"]),
            "uncertainty_kind_moved": sum(
                1 for r in rows if r["uncertainty_kind_moved"]),
            "gate_count_delta_nonzero": sum(
                1 for r in rows if r["gate_count_delta"] != 0),
            "gate_summary_moved": sum(1 for r in rows if r["gate_summary_moved"]),
            "escalation_moved": sum(1 for r in rows if r["escalation_moved"]),
            "barrier_gate_status_moved": sum(
                1 for r in rows if r["barrier_gate_status_moved"]),
            "contract_verify_true_after": sum(
                1 for r in rows if r["after_round4"]["contract_verify"]),
            "barrier_gate_present_after": sum(
                1 for r in rows if r["after_round4"][
                    "has_the_barrier_is_near_the_published_range"]),
            "barrier_gate_detail_names_the_split_interaction_after": sum(
                1 for r in rows if r["after_round4"][
                    "that_gates_detail_names_the_split_interaction"]),
        },
    }
    dst = STUDY / "results" / "ROUND4_HASH_ACCOUNTING.json"
    dst.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"-> {dst}")
    print(json.dumps(out["summary"], indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
