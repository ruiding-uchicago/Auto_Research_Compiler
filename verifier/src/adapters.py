#!/usr/bin/env python3
"""Fail-closed handoffs between solver outputs and downstream inputs.

Equal dimensions are not enough to connect two models.  This module accepts direct
handoffs only when the semantic identities agree, and keeps model-form approximations
in a small explicit adapter registry.  Every accepted handoff records the source hash,
the declared approximation and the context attestations supplied by the caller.
"""

from __future__ import annotations

import math
from typing import Any

from contract import HASH_EXCLUDES, digest, verify
from engines import ENGINES
from semantics import input_semantic, output_semantic, semantics_compatible


class HandoffError(ValueError):
    """A proposed cross-engine handoff is physically or operationally unsupported."""


ADAPTERS: dict[str, dict[str, Any]] = {
    "pygaps_operating_secant_to_ruptura_linear_v1": {
        "source_engine": "pygaps_isotherm",
        "source_observable": "operating_secant_coefficient_A",
        "target_engine": "ruptura_column",
        "target_parameter": "henry_coefficient_mol_per_kg_Pa",
        "source_quantity_id": "adsorption.operating_secant_coefficient.component_a",
        "target_quantity_id": "adsorption.linear_isotherm_coefficient.component_a",
        "source_unit": "mol/(kg Pa)",
        "target_unit": "mol/(kg Pa)",
        "required_attestations": ("local linearization is intentionally accepted",),
        "identity_fields": ("adsorbent", "component"),
        "required_identity_values": {"component": "A"},
        "state_bindings": (
            {
                "source_parameter": "temperature_K",
                "target_parameter": "temperature_K",
                "scale": 1.0,
                "source_unit": "K",
                "target_unit": "K",
            },
            {
                "source_parameter": "total_pressure_bar",
                "target_parameter": "total_pressure_Pa",
                "scale": 100000.0,
                "source_unit": "bar",
                "target_unit": "Pa",
            },
            {
                "source_parameter": "bulk_fraction_A",
                "target_parameter": "target_mole_fraction",
                "scale": 1.0,
                "source_unit": "-",
                "target_unit": "-",
            },
        ),
        "approximation": (
            "Freeze the finite-pressure IAST secant q_A/(y_A P) as the constant K in "
            "q=Kp over the RUPTURA column trajectory.  This is a local model-form "
            "linearization, not the zero-pressure Henry tangent and not an exact IAST "
            "to dynamic-column transformation."
        ),
    },
}


def _resolved_target_params(engine_id: str, supplied: dict[str, Any] | None) -> dict[str, Any]:
    resolved = {name: definition[1] for name, definition in ENGINES[engine_id]["params"].items()}
    resolved.update(supplied or {})
    return resolved


def source_record_evidence(source_record: dict[str, Any]) -> dict[str, Any]:
    """Return exactly the hash-covered part of a source result."""
    return {key: value for key, value in source_record.items() if key not in HASH_EXCLUDES}


def validate_source_evidence(handoff: dict[str, Any]) -> bool:
    evidence = handoff.get("source_record_evidence")
    if not isinstance(evidence, dict):
        return False
    request = evidence.get("request")
    if not isinstance(request, dict):
        return False
    return (
        digest(evidence) == handoff.get("source_result_sha256")
        and digest(request) == handoff.get("source_request_sha256")
        and evidence.get("request_sha256") == handoff.get("source_request_sha256")
        and evidence.get("verdict") == "supported"
    )


def validate_adapter_context(
    adapter: dict[str, Any],
    source_params: dict[str, Any],
    target_params: dict[str, Any],
    structured: dict[str, Any],
) -> bool:
    """Check structured identity and operating-state equality for a model-form adapter."""
    if not isinstance(structured, dict):
        return False
    identities = structured.get("identities")
    if not isinstance(identities, dict):
        return False
    source_ids = identities.get("source")
    target_ids = identities.get("target")
    if not isinstance(source_ids, dict) or not isinstance(target_ids, dict):
        return False
    for field in adapter.get("identity_fields", ()):
        source_value = source_ids.get(field)
        target_value = target_ids.get(field)
        if not isinstance(source_value, str) or not source_value or source_value != target_value:
            return False
        required = adapter.get("required_identity_values", {}).get(field)
        if required is not None and source_value != required:
            return False

    recorded_source = structured.get("source_state")
    recorded_target = structured.get("target_state")
    if not isinstance(recorded_source, dict) or not isinstance(recorded_target, dict):
        return False
    for binding in adapter.get("state_bindings", ()):
        source_name = binding["source_parameter"]
        target_name = binding["target_parameter"]
        if source_name not in source_params or target_name not in target_params:
            return False
        source_value = source_params[source_name]
        target_value = target_params[target_name]
        if (isinstance(source_value, bool) or isinstance(target_value, bool)
                or not isinstance(source_value, (int, float))
                or not isinstance(target_value, (int, float))):
            return False
        if recorded_source.get(source_name) != source_value:
            return False
        if recorded_target.get(target_name) != target_value:
            return False
        converted = float(source_value) * float(binding.get("scale", 1.0))
        if not math.isclose(converted, float(target_value), rel_tol=1.0e-12, abs_tol=1.0e-12):
            return False
    return True


def normalized_adapter_context(
    adapter: dict[str, Any],
    source_params: dict[str, Any],
    target_params: dict[str, Any],
    context: dict[str, Any],
) -> dict[str, Any]:
    structured = {
        "identities": context.get("identities"),
        "source_state": {
            binding["source_parameter"]: source_params.get(binding["source_parameter"])
            for binding in adapter.get("state_bindings", ())
        },
        "target_state": {
            binding["target_parameter"]: target_params.get(binding["target_parameter"])
            for binding in adapter.get("state_bindings", ())
        },
    }
    if not validate_adapter_context(adapter, source_params, target_params, structured):
        raise HandoffError(
            "structured adapter context does not establish the same adsorbent, component, "
            "temperature, total pressure and component mole fraction"
        )
    return structured


def _observables(record: dict[str, Any]) -> list[dict[str, Any]]:
    values = []
    primary = record.get("observable")
    if isinstance(primary, dict):
        values.append(primary)
    secondaries = record.get("secondary_observables")
    if secondaries is None:
        secondaries = (record.get("diagnostics") or {}).get("secondary_observables", [])
    values.extend(v for v in (secondaries or []) if isinstance(v, dict))
    return values


def observable_named(record: dict[str, Any], name: str) -> dict[str, Any]:
    matches = [value for value in _observables(record) if value.get("name") == name]
    if len(matches) != 1:
        raise HandoffError(
            f"expected exactly one source observable named {name!r}, found {len(matches)}"
        )
    value = matches[0]
    if value.get("value") is None:
        raise HandoffError(f"source observable {name!r} has no finite value")
    if not isinstance(value.get("semantic"), dict):
        raise HandoffError(f"source observable {name!r} has no typed semantic record")
    return value


def _required_attestations(*semantic_records: dict[str, Any]) -> set[str]:
    required: set[str] = set()
    for semantic in semantic_records:
        required.update(str(v) for v in semantic.get("context_requirements", []))
    return required


def _assert_context(required: set[str], context: dict[str, Any]) -> list[str]:
    supplied = {str(v) for v in context.get("attestations", [])}
    missing = sorted(required - supplied)
    if missing:
        raise HandoffError("missing context attestations: " + "; ".join(missing))
    return sorted(supplied)


def prepare_handoff(
    source_record: dict[str, Any],
    source_observable: str,
    target_engine: str,
    target_parameter: str,
    *,
    context: dict[str, Any],
    adapter_id: str | None = None,
    target_params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return a provenance-bearing target-parameter patch or refuse the handoff."""
    if not verify(source_record):
        raise HandoffError("source result hash does not verify")
    source_request = source_record.get("request")
    if (not isinstance(source_request, dict)
            or digest(source_request) != source_record.get("request_sha256")):
        raise HandoffError("source request hash does not verify")
    if source_record.get("verdict") != "supported":
        raise HandoffError(
            f"only a supported source may feed another solver, got "
            f"{source_record.get('verdict')!r}"
        )
    if target_engine not in ENGINES:
        raise HandoffError(f"unknown target engine {target_engine!r}")
    params = ENGINES[target_engine]["params"]
    if target_parameter not in params:
        raise HandoffError(
            f"engine {target_engine!r} has no parameter {target_parameter!r}"
        )

    source = observable_named(source_record, source_observable)
    source_engine = (source_record.get("engine") or {}).get("id")
    pinned_source_semantic = output_semantic(
        str(source_engine), source_observable, str(source.get("unit")), source_request
    )
    if source.get("semantic") != pinned_source_semantic:
        raise HandoffError("source observable semantics do not match the pinned registry")
    target_unit = str(params[target_parameter][0])
    target = input_semantic(target_engine, target_parameter, target_unit)
    source_semantic = source["semantic"]
    direct, incompatibilities = semantics_compatible(source_semantic, target)

    approximation = None
    mode = "direct_semantic_identity"
    structured_context = None
    if adapter_id is None:
        if not direct:
            raise HandoffError(
                "no direct semantic handoff: " + "; ".join(incompatibilities)
            )
        if source.get("unit") != target_unit:
            raise HandoffError(
                "a direct semantic handoff requires identical units; "
                f"source is {source.get('unit')!r} and target is {target_unit!r}. "
                "Use a named conversion adapter rather than copying the numeric value."
            )
        required = _required_attestations(source_semantic, target)
    else:
        adapter = ADAPTERS.get(adapter_id)
        if adapter is None:
            raise HandoffError(f"unknown adapter {adapter_id!r}")
        if (source_engine != adapter["source_engine"]
                or source_observable != adapter["source_observable"]
                or target_engine != adapter["target_engine"]
                or target_parameter != adapter["target_parameter"]):
            raise HandoffError(f"adapter {adapter_id!r} endpoint contract is not satisfied")
        if source_semantic.get("quantity_id") != adapter["source_quantity_id"]:
            raise HandoffError(
                f"adapter {adapter_id!r} does not accept source quantity "
                f"{source_semantic.get('quantity_id')!r}"
            )
        if target.get("quantity_id") != adapter["target_quantity_id"]:
            raise HandoffError(
                f"adapter {adapter_id!r} does not produce target quantity "
                f"{target.get('quantity_id')!r}"
            )
        if source.get("unit") != adapter["source_unit"] or target_unit != adapter["target_unit"]:
            raise HandoffError(f"adapter {adapter_id!r} unit contract is not satisfied")
        required = set(adapter["required_attestations"])
        approximation = adapter["approximation"]
        mode = "declared_model_form_adapter"
        source_params = source_request.get("params") or {}
        resolved_target = _resolved_target_params(target_engine, target_params)
        structured_context = normalized_adapter_context(
            adapter, source_params, resolved_target, context
        )

    supplied = _assert_context(required, context)
    value = source["value"]
    return {
        "target_engine": target_engine,
        "request_patch": {target_parameter: value},
        "parameter": {
            "name": target_parameter,
            "value": value,
            "unit": target_unit,
            "semantic": target,
        },
        "handoff": {
            "mode": mode,
            "adapter_id": adapter_id,
            "approximation": approximation,
            "source_engine": (source_record.get("engine") or {}).get("id"),
            "source_observable": source_observable,
            "source_semantic": source_semantic,
            "source_result_sha256": source_record.get("result_sha256"),
            "source_request_sha256": source_record.get("request_sha256"),
            "source_record_evidence": source_record_evidence(source_record),
            "context_attestations": supplied,
            "structured_context": structured_context,
        },
    }
