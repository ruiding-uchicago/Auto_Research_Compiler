#!/usr/bin/env python3
"""Merge every problem file under problems/ and run the whole set through the lane.

Produces runs/<run-id>/ with one result per case plus a consolidated report that a
reviewer can read without re-running anything.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

LANE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LANE / "src"))

from contract import stable_bytes  # noqa: E402
from lane import run_one  # noqa: E402


def main() -> int:
    run_id = sys.argv[1] if len(sys.argv) > 1 else "problem_sets"
    problem_dir = LANE / "problems"
    files = sorted(problem_dir.glob("*.json"))
    if not files:
        print("no problem files found", file=sys.stderr)
        return 2

    problems = []
    for path in files:
        doc = json.loads(path.read_text(encoding="utf-8"))
        items = doc["problems"] if isinstance(doc, dict) else doc
        for item in items:
            item["_source"] = path.name
            problems.append(item)

    out_dir = LANE / "runs" / run_id
    out_dir.mkdir(parents=True, exist_ok=True)

    summary = []
    started = time.monotonic()
    for i, prob in enumerate(problems):
        label = prob.get("id", f"case{i:03d}")
        t0 = time.monotonic()
        try:
            rec = run_one(prob["engine"], prob.get("params", {}), timeout=480.0)
            crashed = False
        except Exception as exc:  # a lane-level crash is itself a finding
            crashed = True
            rec = {
                "contract": "physroute.candidate_result.v1",
                "engine": {"id": prob.get("engine", "?"), "version": "?", "interpreter": "?"},
                "request": {"engine": prob.get("engine"), "params": prob.get("params", {})},
                "verdict": "inconclusive",
                "verdict_reason": f"LANE CRASH {type(exc).__name__}: {exc}",
                "observable": {"name": "not produced", "value": None, "unit": "none",
                               "uncertainty": {"kind": "not_established", "basis": "lane crash"}},
                "secondary_observables": [], "gates": [], "gate_summary": {},
                "model_validity": {}, "diagnostics": {"lane_exception": repr(exc)},
                "recommended_next_action": {"action": "fix_the_lane",
                                            "escalation_required": True, "reason": "lane crash"},
            }
        elapsed = time.monotonic() - t0
        rec["case_id"] = label
        rec["case_title"] = prob.get("title", "")
        rec["case_scenario"] = prob.get("scenario", "")
        rec["case_source"] = prob.get("_source", "")
        if "expectation" in prob:
            rec["case_expectation"] = prob["expectation"]
        (out_dir / f"{i:03d}_{label}.json").write_bytes(stable_bytes(rec))

        obs = rec["observable"]
        failed = [g["name"] for g in rec.get("gates", []) if g["status"] == "failed"]
        warned = [g["name"] for g in rec["gates"]
                              if g["status"] == "warning"]
        summary.append({
            "case_id": label,
            "source": prob.get("_source", ""),
            "engine": prob.get("engine", "?"),
            "title": prob.get("title", ""),
            "expectation": prob.get("expectation"),
            "verdict": rec["verdict"],
            "verdict_reason": rec["verdict_reason"],
            "observable": obs["name"],
            "value": obs["value"],
            "unit": obs["unit"],
            "uncertainty_kind": obs["uncertainty"]["kind"],
            "uncertainty_low": obs["uncertainty"].get("low"),
            "uncertainty_high": obs["uncertainty"].get("high"),
            "secondary": {s["name"]: s["value"] for s in rec.get("secondary_observables", [])},
            "failed_gates": failed,
            "extrapolation_warnings": warned,
            "seconds": round(elapsed, 2),
            "lane_crash": crashed,
        })
        print(f"[{i + 1:3d}/{len(problems)}] {label:<38} {prob.get('engine','?'):<19} "
              f"{rec['verdict']:<13} {obs['value']} {obs['unit']}  ({elapsed:.1f}s)",
              file=sys.stderr, flush=True)

    verdicts = {v: sum(1 for s in summary if s["verdict"] == v)
                for v in ("supported", "contradicted", "inconclusive", "out_of_scope")}
    by_engine = {}
    for s in summary:
        row = by_engine.setdefault(s["engine"], {"total": 0, "produced_number": 0,
                                                 "supported": 0, "contradicted": 0,
                                                 "inconclusive": 0, "out_of_scope": 0,
                                                 "seconds": 0.0})
        row["total"] += 1
        row["seconds"] = round(row["seconds"] + s["seconds"], 2)
        row[s["verdict"]] += 1
        if s["value"] is not None:
            row["produced_number"] += 1

    expectation_rows = [s for s in summary if s.get("expectation")]
    expectation_match = sum(
        1 for s in expectation_rows
        if s["verdict"] == s["expectation"]
        or (s["expectation"] == "supported_or_out_of_scope"
            and s["verdict"] in ("supported", "out_of_scope"))
    )

    report = {
        "run_id": run_id,
        "problem_files": [f.name for f in files],
        "total_cases": len(summary),
        "wall_clock_seconds": round(time.monotonic() - started, 1),
        "verdicts": verdicts,
        "produced_a_number": sum(1 for s in summary if s["value"] is not None),
        "lane_crashes": sum(1 for s in summary if s["lane_crash"]),
        "cases_with_extrapolation_warning": sum(1 for s in summary if s["extrapolation_warnings"]),
        "by_engine": by_engine,
        "adversarial_expectations": {
            "cases_with_declared_expectation": len(expectation_rows),
            "matched": expectation_match,
        },
        "cases": summary,
    }
    (out_dir / "REPORT.json").write_bytes(stable_bytes(report))
    print(json.dumps({k: v for k, v in report.items() if k != "cases"}, indent=1, sort_keys=True))
    print(f"\nfull report: {out_dir / 'REPORT.json'}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
