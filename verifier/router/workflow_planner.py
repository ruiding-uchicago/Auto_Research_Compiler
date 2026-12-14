#!/usr/bin/env python3
"""Build fail-closed cross-engine dependency plans from the live registry.

This module does not invent parameters or choose among scientifically ambiguous
providers.  It exposes the numeric and content-addressed artifact edges that are already
legal under the lane contract, and names every unresolved dependency.  Application
workflows can therefore distinguish "the solver exists" from "the complete evidence
chain exists" before spending compute.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


LANE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LANE / "src"))
sys.path.insert(0, str(LANE / "router"))

from adapters import ADAPTERS  # noqa: E402
from engines import ENGINES  # noqa: E402
from semantics import input_semantic, semantics_compatible  # noqa: E402

import capability  # noqa: E402


def numeric_providers(target_engine: str, target_parameter: str) -> list[dict[str, Any]]:
    """Return only providers whose value can legally enter one target parameter."""
    spec = ENGINES[target_engine]
    if target_parameter not in spec["params"]:
        raise KeyError(f"{target_engine!r} has no parameter {target_parameter!r}")
    target_unit = str(spec["params"][target_parameter][0])
    target_semantic = input_semantic(target_engine, target_parameter, target_unit)
    providers: list[dict[str, Any]] = []
    for source_engine, entry in capability.index().items():
        if source_engine == target_engine:
            continue
        for output in entry["outputs"]:
            source_semantic = output["semantic"]
            direct, _reasons = semantics_compatible(source_semantic, target_semantic)
            if direct and output["unit"] == target_unit:
                requirements = sorted(set(
                    source_semantic.get("context_requirements", [])
                ) | set(target_semantic.get("context_requirements", [])))
                providers.append({
                    "source_engine": source_engine,
                    "source_observable": output["name"],
                    "source_role": output["role"],
                    "target_engine": target_engine,
                    "target_parameter": target_parameter,
                    "mode": "direct_semantic_identity",
                    "adapter_id": None,
                    "unit": target_unit,
                    "quantity_id": target_semantic["quantity_id"],
                    "required_attestations": requirements,
                })
                continue
            for adapter_id, adapter in ADAPTERS.items():
                if (
                    source_semantic.get("quantity_id") == adapter["source_quantity_id"]
                    and target_semantic.get("quantity_id") == adapter["target_quantity_id"]
                    and output["unit"] == adapter["source_unit"]
                    and target_unit == adapter["target_unit"]
                ):
                    providers.append({
                        "source_engine": source_engine,
                        "source_observable": output["name"],
                        "source_role": output["role"],
                        "target_engine": target_engine,
                        "target_parameter": target_parameter,
                        "mode": "declared_model_form_adapter",
                        "adapter_id": adapter_id,
                        "unit": target_unit,
                        "quantity_id": target_semantic["quantity_id"],
                        "required_attestations": list(adapter["required_attestations"]),
                        "approximation": adapter["approximation"],
                    })
    unique = {
        (
            row["source_engine"], row["source_observable"], row["target_parameter"],
            row["mode"], row["adapter_id"],
        ): row
        for row in providers
    }
    return [unique[key] for key in sorted(unique)]


def artifact_providers(target_engine: str, required_role: str) -> list[dict[str, Any]]:
    required = ENGINES[target_engine].get("required_input_artifacts", {})
    if required_role not in required:
        raise KeyError(
            f"{target_engine!r} does not require an artifact role {required_role!r}"
        )
    kind = required[required_role]
    rows = []
    for source_engine, source_spec in ENGINES.items():
        produced = source_spec.get("output_artifacts", {})
        if produced.get(required_role) == kind:
            rows.append({
                "source_engine": source_engine,
                "source_role": required_role,
                "target_engine": target_engine,
                "target_role": required_role,
                "kind": kind,
                "mode": "content_addressed_artifact",
            })
    return sorted(rows, key=lambda row: row["source_engine"])


def build_plan(target_engine: str) -> dict[str, Any]:
    if target_engine not in ENGINES:
        raise KeyError(f"unknown engine {target_engine!r}")
    nodes: set[str] = set()
    edges: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    ambiguous: list[dict[str, Any]] = []
    cycles: list[list[str]] = []
    visited: set[str] = set()

    def visit(engine_id: str, stack: tuple[str, ...]) -> None:
        nodes.add(engine_id)
        if engine_id in stack:
            cycles.append([*stack, engine_id])
            return
        if engine_id in visited:
            return
        visited.add(engine_id)
        spec = ENGINES[engine_id]
        next_stack = (*stack, engine_id)

        for parameter in spec.get("required_handoff_parameters", []):
            candidates = numeric_providers(engine_id, parameter)
            if not candidates:
                unresolved.append({
                    "target_engine": engine_id,
                    "dependency_kind": "numeric_handoff",
                    "target_parameter": parameter,
                })
                continue
            if len(candidates) > 1:
                ambiguous.append({
                    "target_engine": engine_id,
                    "dependency_kind": "numeric_handoff",
                    "target_parameter": parameter,
                    "candidates": candidates,
                })
                continue
            edge = candidates[0]
            edges.append(edge)
            visit(edge["source_engine"], next_stack)

        for role in spec.get("required_input_artifacts", {}):
            candidates = artifact_providers(engine_id, role)
            if not candidates:
                unresolved.append({
                    "target_engine": engine_id,
                    "dependency_kind": "content_addressed_artifact",
                    "target_role": role,
                    "kind": spec["required_input_artifacts"][role],
                })
                continue
            if len(candidates) > 1:
                ambiguous.append({
                    "target_engine": engine_id,
                    "dependency_kind": "content_addressed_artifact",
                    "target_role": role,
                    "candidates": candidates,
                })
                continue
            edge = candidates[0]
            edges.append(edge)
            visit(edge["source_engine"], next_stack)

    visit(target_engine, ())
    edge_counts: dict[tuple[str, str], int] = {}
    for edge in edges:
        key = (edge["source_engine"], edge["target_engine"])
        edge_counts[key] = edge_counts.get(key, 0) + 1
    repeated_sources = [
        {
            "source_engine": source,
            "target_engine": target,
            "required_edge_count": count,
            "meaning": (
                "The application may need distinct source instances for different target "
                "parameters; the planner does not collapse analyte, state or geometry context."
            ),
        }
        for (source, target), count in sorted(edge_counts.items()) if count > 1
    ]
    return {
        "schema": "physroute.workflow_plan.v1",
        "target_engine": target_engine,
        "status": (
            "structurally_resolved"
            if not unresolved and not ambiguous and not cycles
            else "requires_resolution"
        ),
        "status_meaning": (
            "Every declared dependency has exactly one legal provider. Parameter values, "
            "context attestations and distinct scientific instances still belong to the "
            "application workflow; this is not an executable plan."
        ),
        "nodes": sorted(nodes),
        "edges": sorted(
            edges,
            key=lambda row: (
                row["target_engine"],
                row.get("target_parameter", row.get("target_role", "")),
                row["source_engine"],
            ),
        ),
        "repeated_provider_requirements": repeated_sources,
        "unresolved": unresolved,
        "ambiguous": ambiguous,
        "cycles": cycles,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, choices=sorted(ENGINES))
    args = parser.parse_args()
    print(json.dumps(build_plan(args.target), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
