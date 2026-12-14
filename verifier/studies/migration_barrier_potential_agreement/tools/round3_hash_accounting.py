#!/usr/bin/env python3
"""Write results/ROUND3_HASH_ACCOUNTING.json: what the round-3 worker change did to every
record's `result_sha256`, measured per record rather than inferred.

WHY THIS FILE EXISTS. Round 3 added a gate (`the_barrier_is_near_the_published_range`) and
rewrote ENTRY['scope'] and ENTRY['exclusions']. `gates` and `model_validity` are both inside
the digest and src/contract.py HASH_EXCLUDES covers neither, so every stored `result_sha256`
under results/ necessarily moved. "The value did not change, so the hash did not change" is
the inference that has been refused in this lane before; this tool records the measurement
instead.

    <lane>/.venv-lane/bin/python -B tools/round3_hash_accounting.py <dir-of-round-2-records>

The second argument is a copy of results/ taken before the regeneration. The output JSON is
the audit trail and is what RUN_REPORT.md prints; re-running this tool without the round-2
copy would lose it, so the JSON is the record and not this script.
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


def facts(rec: dict) -> dict:
    obs = rec.get("observable") or {}
    unc = obs.get("uncertainty") or {}
    names = [g["name"] for g in rec["gates"]]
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
        "has_the_barrier_is_near_the_published_range":
            "the_barrier_is_near_the_published_range" in names,
        "status_of_that_gate": next(
            (g["status"] for g in rec["gates"]
             if g["name"] == "the_barrier_is_near_the_published_range"), None),
        "escalation_required": rec["recommended_next_action"]["escalation_required"],
    }


def main() -> int:
    before_root = Path(sys.argv[1])
    rows = []
    for rel in REL:
        after = json.loads((STUDY / "results" / rel).read_text("utf-8"))
        before = json.loads((before_root / rel).read_text("utf-8"))
        b, a = facts(before), facts(after)
        rows.append({
            "record": rel,
            "before_round3": b,
            "after_round3": a,
            "result_sha256_moved": b["result_sha256"] != a["result_sha256"],
            "request_sha256_moved": b["request_sha256"] != a["request_sha256"],
            "verdict_moved": b["verdict"] != a["verdict"],
            "value_moved": b["value_eV"] != a["value_eV"],
            "half_width_moved": b["half_width_eV"] != a["half_width_eV"],
            "gate_count_delta": a["gate_count"] - b["gate_count"],
        })
    out = {
        "what": "per-record effect of the round-3 worker/fragment change on result_sha256, "
                "measured by replaying each record through src/lane.py run_one with its own "
                "request['supplied'] and comparing against a copy of the round-2 record",
        "why_the_hash_must_move": "round 3 adds the gate "
            "`the_barrier_is_near_the_published_range` to `gates` and rewrites "
            "ENTRY['scope'] and ENTRY['exclusions'], which `model_validity` embeds. "
            "src/contract.py HASH_EXCLUDES is (duration_seconds, result_sha256, "
            "hash_excludes, case_id, case_title, case_scenario, case_source, "
            "case_expectation, worker_stderr_tail) and covers neither field.",
        "records": rows,
        "summary": {
            "records": len(rows),
            "result_sha256_moved": sum(1 for r in rows if r["result_sha256_moved"]),
            "request_sha256_moved": sum(1 for r in rows if r["request_sha256_moved"]),
            "verdict_moved": sum(1 for r in rows if r["verdict_moved"]),
            "value_moved": sum(1 for r in rows if r["value_moved"]),
            "half_width_moved": sum(1 for r in rows if r["half_width_moved"]),
            "contract_verify_true_after": sum(
                1 for r in rows if r["after_round3"]["contract_verify"]),
            "barrier_gate_present_after": sum(
                1 for r in rows if r["after_round3"][
                    "has_the_barrier_is_near_the_published_range"]),
        },
    }
    dst = STUDY / "results" / "ROUND3_HASH_ACCOUNTING.json"
    dst.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"-> {dst}")
    print(json.dumps(out["summary"], indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
