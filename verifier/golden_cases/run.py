#!/usr/bin/env python3
"""Execute declarative, application-level PhysRoute golden cases.

The runner distinguishes three statements that must never be collapsed:

* a solver record is ``supported`` within its own declared scope;
* an expected refusal or contradiction demonstrates a guard;
* a golden case ``passes`` when the actual records match its declared expectations.

Only handoffs accepted by ``src/adapters.py`` may alter a downstream request.  A case can
also require an invalid handoff to be rejected; that is first-class evidence that a
plausible-looking but physically invalid chain remains closed.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

LANE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LANE / "src"))

from adapters import HandoffError, prepare_handoff  # noqa: E402
from artifacts import ArtifactError, artifact_by_role, validate_artifact  # noqa: E402
from contract import stable_bytes  # noqa: E402
from engines import ENGINES  # noqa: E402
from lane import refresh_run_manifest, run_one, save  # noqa: E402

CASES_FILE = Path(__file__).with_name("cases.json")
REPORT_SCHEMA = "physroute.golden_report.v1"
CASE_SCHEMA = "physroute.golden_cases.v1"


class GoldenDefinitionError(ValueError):
    """A golden-case declaration is malformed or internally inconsistent."""


def load_suite(path: Path = CASES_FILE) -> dict[str, Any]:
    doc = json.loads(path.read_text(encoding="utf-8"))
    validate_suite(doc)
    return doc


def validate_suite(doc: dict[str, Any]) -> None:
    if doc.get("schema") != CASE_SCHEMA:
        raise GoldenDefinitionError(f"expected schema {CASE_SCHEMA!r}")
    cases = doc.get("cases")
    if not isinstance(cases, list) or not cases:
        raise GoldenDefinitionError("cases must be a non-empty list")

    case_ids: set[str] = set()
    for case in cases:
        case_id = case.get("id")
        if not isinstance(case_id, str) or not case_id:
            raise GoldenDefinitionError("every case needs a non-empty id")
        if case_id in case_ids:
            raise GoldenDefinitionError(f"duplicate case id {case_id!r}")
        case_ids.add(case_id)

        nodes = case.get("nodes")
        if not isinstance(nodes, list) or not nodes:
            raise GoldenDefinitionError(f"case {case_id!r} has no nodes")
        node_ids: set[str] = set()
        node_index: dict[str, int] = {}
        for index, node in enumerate(nodes):
            node_id = node.get("id")
            engine = node.get("engine")
            if not isinstance(node_id, str) or not node_id:
                raise GoldenDefinitionError(f"case {case_id!r} has a node without an id")
            if node_id in node_ids:
                raise GoldenDefinitionError(
                    f"case {case_id!r} has duplicate node id {node_id!r}"
                )
            if engine not in ENGINES:
                raise GoldenDefinitionError(
                    f"case {case_id!r} node {node_id!r} names unknown engine {engine!r}"
                )
            if not isinstance(node.get("params", {}), dict):
                raise GoldenDefinitionError(
                    f"case {case_id!r} node {node_id!r} params must be an object"
                )
            node_ids.add(node_id)
            node_index[node_id] = index

        handoff_ids: set[str] = set()
        for handoff in case.get("handoffs", []):
            handoff_id = handoff.get("id")
            source = handoff.get("source_node")
            target = handoff.get("target_node")
            expected = handoff.get("expect")
            if not isinstance(handoff_id, str) or not handoff_id:
                raise GoldenDefinitionError(f"case {case_id!r} has a handoff without id")
            if handoff_id in handoff_ids:
                raise GoldenDefinitionError(
                    f"case {case_id!r} has duplicate handoff id {handoff_id!r}"
                )
            if source not in node_ids or target not in node_ids:
                raise GoldenDefinitionError(
                    f"case {case_id!r} handoff {handoff_id!r} names an unknown node"
                )
            if node_index[source] >= node_index[target]:
                raise GoldenDefinitionError(
                    f"case {case_id!r} handoff {handoff_id!r} source must precede target"
                )
            if expected not in ("accepted", "rejected"):
                raise GoldenDefinitionError(
                    f"case {case_id!r} handoff {handoff_id!r} has invalid expectation"
                )
            if handoff.get("apply", False) and expected != "accepted":
                raise GoldenDefinitionError(
                    f"case {case_id!r} cannot apply a handoff expected to be rejected"
                )
            handoff_ids.add(handoff_id)

        for handoff in case.get("artifact_handoffs", []):
            handoff_id = handoff.get("id")
            source = handoff.get("source_node")
            target = handoff.get("target_node")
            expected = handoff.get("expect")
            source_role = handoff.get("source_role")
            if not isinstance(handoff_id, str) or not handoff_id:
                raise GoldenDefinitionError(
                    f"case {case_id!r} has an artifact handoff without id"
                )
            if handoff_id in handoff_ids:
                raise GoldenDefinitionError(
                    f"case {case_id!r} has duplicate handoff id {handoff_id!r}"
                )
            if source not in node_ids or target not in node_ids:
                raise GoldenDefinitionError(
                    f"case {case_id!r} artifact handoff {handoff_id!r} names an unknown node"
                )
            if node_index[source] >= node_index[target]:
                raise GoldenDefinitionError(
                    f"case {case_id!r} artifact handoff {handoff_id!r} source must precede target"
                )
            if not isinstance(source_role, str) or not source_role:
                raise GoldenDefinitionError(
                    f"case {case_id!r} artifact handoff {handoff_id!r} lacks source_role"
                )
            if expected not in ("accepted", "rejected"):
                raise GoldenDefinitionError(
                    f"case {case_id!r} artifact handoff {handoff_id!r} has invalid expectation"
                )
            if handoff.get("apply", True) and expected != "accepted":
                raise GoldenDefinitionError(
                    f"case {case_id!r} cannot apply an artifact handoff expected to be rejected"
                )
            handoff_ids.add(handoff_id)

        relation_ids: set[str] = set()
        for relation in case.get("relations", []):
            relation_id = relation.get("id")
            if not isinstance(relation_id, str) or not relation_id:
                raise GoldenDefinitionError(f"case {case_id!r} has a relation without id")
            if relation_id in relation_ids:
                raise GoldenDefinitionError(
                    f"case {case_id!r} has duplicate relation id {relation_id!r}"
                )
            for side in ("left", "right"):
                operand = relation.get(side)
                if not isinstance(operand, dict):
                    raise GoldenDefinitionError(
                        f"case {case_id!r} relation {relation_id!r} lacks {side} operand"
                    )
                if "node" in operand and operand["node"] not in node_ids:
                    raise GoldenDefinitionError(
                        f"case {case_id!r} relation {relation_id!r} names unknown node"
                    )
            relation_ids.add(relation_id)


def _observables(record: dict[str, Any]) -> list[dict[str, Any]]:
    values = [record["observable"]]
    values.extend(record.get("secondary_observables", []))
    return values


def observable(record: dict[str, Any], name: str) -> dict[str, Any]:
    matches = [item for item in _observables(record) if item.get("name") == name]
    if len(matches) != 1:
        raise GoldenDefinitionError(
            f"expected one observable {name!r} in {record['engine']['id']}, found {len(matches)}"
        )
    return matches[0]


def _operand(spec: dict[str, Any], records: dict[str, dict[str, Any]]) -> float:
    if "constant" in spec:
        value = spec["constant"]
    else:
        value = observable(records[spec["node"]], spec["observable"])["value"]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise GoldenDefinitionError(f"relation operand is not numeric: {value!r}")
    value = float(value)
    if not math.isfinite(value):
        raise GoldenDefinitionError(f"relation operand is not finite: {value!r}")
    return value


def evaluate_relation(
    relation: dict[str, Any], records: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    left = _operand(relation["left"], records)
    right = _operand(relation["right"], records)
    op = relation["operator"]
    tolerance = float(relation.get("tolerance", 0.0))
    if op == "lt":
        passed = left < right
    elif op == "le":
        passed = left <= right
    elif op == "gt":
        passed = left > right
    elif op == "ge":
        passed = left >= right
    elif op == "abs_difference_le":
        passed = abs(left - right) <= tolerance
    elif op == "relative_difference_le":
        passed = abs(left - right) / max(abs(right), 1e-300) <= tolerance
    else:
        raise GoldenDefinitionError(f"unknown relation operator {op!r}")
    return {
        "id": relation["id"],
        "kind": "scientific_relation",
        "passed": passed,
        "detail": relation.get("description", ""),
        "left": left,
        "operator": op,
        "right": right,
        "tolerance": tolerance,
    }


def _expected_verdicts(node: dict[str, Any]) -> list[str]:
    expected = (node.get("expect") or {}).get("verdict", "supported")
    return [expected] if isinstance(expected, str) else list(expected)


def _node_checks(node: dict[str, Any], record: dict[str, Any]) -> list[dict[str, Any]]:
    expect = node.get("expect") or {}
    verdicts = _expected_verdicts(node)
    checks = [{
        "id": f"{node['id']}:verdict",
        "kind": "node_expectation",
        "passed": record["verdict"] in verdicts,
        "detail": f"actual {record['verdict']}; expected one of {verdicts}",
    }]
    if "observable" in expect:
        actual = record["observable"]["name"]
        checks.append({
            "id": f"{node['id']}:observable",
            "kind": "node_expectation",
            "passed": actual == expect["observable"],
            "detail": f"actual {actual!r}; expected {expect['observable']!r}",
        })
    if "quantity_id" in expect:
        actual = (record["observable"].get("semantic") or {}).get("quantity_id")
        checks.append({
            "id": f"{node['id']}:semantic",
            "kind": "node_expectation",
            "passed": actual == expect["quantity_id"],
            "detail": f"actual {actual!r}; expected {expect['quantity_id']!r}",
        })
    return checks


def execute_case(
    case: dict[str, Any], run_id: str, start_index: int, timeout: float
) -> tuple[dict[str, Any], int]:
    records: dict[str, dict[str, Any]] = {}
    node_rows: list[dict[str, Any]] = []
    checks: list[dict[str, Any]] = []
    handoff_rows: list[dict[str, Any]] = []
    processed_handoffs: set[str] = set()
    processed_artifact_handoffs: set[str] = set()
    sequence = start_index

    incoming: dict[str, list[dict[str, Any]]] = {}
    for handoff in case.get("handoffs", []):
        incoming.setdefault(handoff["target_node"], []).append(handoff)
    incoming_artifacts: dict[str, list[dict[str, Any]]] = {}
    for handoff in case.get("artifact_handoffs", []):
        incoming_artifacts.setdefault(handoff["target_node"], []).append(handoff)

    for node in case["nodes"]:
        params = dict(node.get("params", {}))
        node_artifacts: list[dict[str, Any]] = []
        node_handoff_provenance: list[dict[str, Any]] = []
        for handoff in incoming_artifacts.get(node["id"], []):
            source_record = records[handoff["source_node"]]
            accepted = False
            artifact = None
            error = None
            try:
                artifact = artifact_by_role(
                    source_record.get("artifacts", []), handoff["source_role"]
                )
                validate_artifact(artifact)
                expected_kind = handoff.get("kind")
                if expected_kind and artifact["kind"] != expected_kind:
                    raise ArtifactError(
                        f"artifact kind {artifact['kind']!r} does not match declared "
                        f"handoff kind {expected_kind!r}"
                    )
                accepted = True
                if handoff.get("apply", True):
                    node_artifacts.append(artifact)
            except ArtifactError as exc:
                error = str(exc)

            expected_acceptance = handoff["expect"] == "accepted"
            passed = accepted == expected_acceptance
            checks.append({
                "id": handoff["id"],
                "kind": "artifact_handoff_expectation",
                "passed": passed,
                "detail": (
                    f"artifact handoff {'accepted' if accepted else 'rejected'}; expected "
                    f"{handoff['expect']}" + (f": {error}" if error else "")
                ),
            })
            handoff_rows.append({
                "id": handoff["id"],
                "kind": "content_addressed_artifact",
                "source_node": handoff["source_node"],
                "target_node": handoff["target_node"],
                "source_result_sha256": source_record["result_sha256"],
                "source_role": handoff["source_role"],
                "artifact_kind": artifact.get("kind") if artifact else None,
                "content_sha256": artifact.get("content_sha256") if artifact else None,
                "expected": handoff["expect"],
                "accepted": accepted,
                "applied": bool(accepted and handoff.get("apply", True)),
                "error": error,
                "scientific_reason": handoff.get("scientific_reason", ""),
            })
            processed_artifact_handoffs.add(handoff["id"])

        for handoff in incoming.get(node["id"], []):
            source_record = records[handoff["source_node"]]
            accepted = False
            handoff_record = None
            error = None
            try:
                handoff_record = prepare_handoff(
                    source_record,
                    handoff["source_observable"],
                    node["engine"],
                    handoff["target_parameter"],
                    context=handoff.get("context", {}),
                    adapter_id=handoff.get("adapter_id"),
                    target_params=params,
                )
                accepted = True
                if handoff.get("apply", False):
                    params.update(handoff_record["request_patch"])
                    node_handoff_provenance.append(handoff_record)
            except HandoffError as exc:
                error = str(exc)

            expected_acceptance = handoff["expect"] == "accepted"
            passed = accepted == expected_acceptance
            checks.append({
                "id": handoff["id"],
                "kind": "handoff_expectation",
                "passed": passed,
                "detail": (
                    f"handoff {'accepted' if accepted else 'rejected'}; expected "
                    f"{handoff['expect']}" + (f": {error}" if error else "")
                ),
            })
            handoff_rows.append({
                "id": handoff["id"],
                "source_node": handoff["source_node"],
                "target_node": handoff["target_node"],
                "expected": handoff["expect"],
                "accepted": accepted,
                "applied": bool(accepted and handoff.get("apply", False)),
                "record": handoff_record,
                "error": error,
                "scientific_reason": handoff.get("scientific_reason", ""),
            })
            processed_handoffs.add(handoff["id"])

        record = run_one(
            node["engine"],
            params,
            timeout=timeout,
            artifacts=node_artifacts,
            handoff_provenance=node_handoff_provenance,
        )
        path = save(record, run_id, index=sequence)
        sequence += 1
        records[node["id"]] = record
        checks.extend(_node_checks(node, record))
        node_rows.append({
            "id": node["id"],
            "engine": node["engine"],
            "request": record["request"],
            "request_sha256": record["request_sha256"],
            "result_sha256": record["result_sha256"],
            "record_file": path.name,
            "verdict": record["verdict"],
            "observable": record["observable"],
            "expected_verdicts": _expected_verdicts(node),
            "role": node.get("role", ""),
        })

    unprocessed = sorted(
        handoff["id"] for handoff in case.get("handoffs", [])
        if handoff["id"] not in processed_handoffs
    )
    if unprocessed:
        raise GoldenDefinitionError(
            f"case {case['id']!r} left handoffs unprocessed: {unprocessed}"
        )
    unprocessed_artifacts = sorted(
        handoff["id"] for handoff in case.get("artifact_handoffs", [])
        if handoff["id"] not in processed_artifact_handoffs
    )
    if unprocessed_artifacts:
        raise GoldenDefinitionError(
            f"case {case['id']!r} left artifact handoffs unprocessed: "
            f"{unprocessed_artifacts}"
        )

    for relation in case.get("relations", []):
        checks.append(evaluate_relation(relation, records))

    passed = all(check["passed"] for check in checks)
    return ({
        "id": case["id"],
        "title": case["title"],
        "scientific_question": case["scientific_question"],
        "replay_status": "passed" if passed else "failed",
        "replay_status_meaning": (
            "The declared node, handoff, and relation expectations matched. This is not "
            "a claim that every node was scientifically supported."
        ),
        "nodes": node_rows,
        "handoffs": handoff_rows,
        "checks": checks,
        "claim_boundary": case.get("claim_boundary", []),
    }, sequence)


def coverage(cases: list[dict[str, Any]]) -> dict[str, Any]:
    counts = {engine: 0 for engine in ENGINES}
    for case in cases:
        for node in case["nodes"]:
            counts[node["engine"]] += 1
    missing = sorted(engine for engine, count in counts.items() if count == 0)
    return {
        "registered_engines": len(ENGINES),
        "covered_engines": sum(count > 0 for count in counts.values()),
        "missing_engines": missing,
        "node_count_by_engine": counts,
        "all_registered_engines_covered": not missing,
    }


def select_cases(suite: dict[str, Any], names: list[str]) -> list[dict[str, Any]]:
    cases = suite["cases"]
    if not names:
        return cases
    wanted = set(names)
    selected = [case for case in cases if case["id"] in wanted]
    missing = sorted(wanted - {case["id"] for case in selected})
    if missing:
        raise GoldenDefinitionError(f"unknown case ids: {missing}")
    return selected


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--definitions", type=Path, default=CASES_FILE)
    parser.add_argument("--case", action="append", default=[], help="case id; repeatable")
    parser.add_argument("--run-id", default="golden_cases")
    parser.add_argument("--timeout", type=float, default=900.0)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args(argv)

    suite = load_suite(args.definitions)
    selected = select_cases(suite, args.case)
    if args.list:
        for case in selected:
            print(f"{case['id']}: {case['title']}")
        return 0

    full_coverage = coverage(suite["cases"])
    if args.dry_run:
        print(json.dumps({
            "schema": suite["schema"],
            "case_count": len(suite["cases"]),
            "selected_case_count": len(selected),
            "coverage": full_coverage,
        }, indent=2, sort_keys=True))
        return 0 if full_coverage["all_registered_engines_covered"] else 2

    reports: list[dict[str, Any]] = []
    sequence = 0
    for index, case in enumerate(selected, start=1):
        print(
            f"[{index}/{len(selected)}] {case['id']}: {case['title']}",
            file=sys.stderr,
            flush=True,
        )
        report, sequence = execute_case(case, args.run_id, sequence, args.timeout)
        reports.append(report)
        print(
            f"  -> {report['replay_status']} ({len(report['nodes'])} real solver runs)",
            file=sys.stderr,
            flush=True,
        )

    report = {
        "schema": REPORT_SCHEMA,
        "definition_schema": suite["schema"],
        "run_id": args.run_id,
        "selected_cases": [case["id"] for case in selected],
        "case_count": len(reports),
        "real_solver_run_count": sum(len(case["nodes"]) for case in reports),
        "replay_status_counts": {
            status: sum(case["replay_status"] == status for case in reports)
            for status in ("passed", "failed")
        },
        "full_suite_coverage": full_coverage,
        "cases": reports,
    }
    folder = LANE / "runs" / args.run_id
    folder.mkdir(parents=True, exist_ok=True)
    report_path = folder / "GOLDEN_REPORT.json"
    report_path.write_bytes(stable_bytes(report))
    refresh_run_manifest(folder)
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
    print(f"golden report: {report_path}", file=sys.stderr)
    return 0 if report["replay_status_counts"]["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
