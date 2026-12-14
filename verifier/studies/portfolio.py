#!/usr/bin/env python3
"""Validate the registered positive application designs and their solver evidence."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any


STUDIES = Path(__file__).resolve().parent
LANE = STUDIES.parent
sys.path.insert(0, str(LANE / "src"))

from contract import digest, verify as verify_candidate_record  # noqa: E402
from engines import ENGINES  # noqa: E402


POSITIVE_STUDIES = (
    "ang_buffer_vessel",
    "sky_window_shield",
    "cathodic_protection_setpoint",
    "hydrogen_electrode_catalyst",
    "sweat_chloride_sensor",
    "sic_companion_die",
    "rgo_fet_channel_selection",
    "li_metal_sei_coating",
    "co2_ch4_separation",
    "co_oxidation_catalyst",
    "pfos_bcd_rgfet_audit",
    "pfas_water_treatment_codesign",
    "solar_cell_codesign",
    "battery_cell_eis_codesign",
    "photonic_metasurface_codesign",
    "lspr_index_sensor",
    "voltammetric_readout_protocol",
    "mems_pressure_diaphragm",
    "pem_mea_cathode_gdl",
    "chemiresistive_humidity_selectivity",
    "pemwe_mea_membrane_ptl",
    "pem_membrane_hydration_floor",
    "saw_layer_thickness_selection",
    "migration_barrier_potential_agreement",
    "slab_waveguide_thickness_window",
    "stick_slip_connector_margin",
    "solvent_selection_for_dissolution",
    "alloy_phase_competition_margin",
    "oxide_layer_impedance_discrimination",
    "core_shell_plasmon_tuning",
    "schottky_contact_metallisation",
    "ecp_monomer_space_expansion",
    "degradable_ester_placement",
    "conjugated_monomer_descriptor_coverage",
    "electrochromic_colour_reachability",
)
# `electrochemical_sensor_codesign` used to be a positive study. It withdrew its selection
# when the common non-electronic correction was calibrated against Springs & Haake
# (JACS 99 (1977) 3135) rather than declared: a monovalent guanidinium does not bind PFOA
# at 500 nM, so no target spectrum can be derived and the study now publishes a receptor
# specification instead of a device. It is neither a positive design nor a negative
# control, so it is registered here as its own kind and checked for the abstention it
# claims. Every engine it used to cover -- competitive_binding, chemfet_transduction,
# devsim_moscap, pyimpspec_eis, binding_delta, the three molecular engines and
# solution_chemistry -- is still covered by at least one positive study, so the engine
# coverage assertion below is unaffected.
CONDITIONAL_ABSTENTIONS = ("electrochemical_sensor_codesign", "orr_oh_screening_tier")

NEGATIVE_CONTROLS = ("pfas_gc5a_receptor_screen",)
EVIDENCE_ROLES = {"decision_path", "independent_validation", "negative_control"}


class PortfolioError(ValueError):
    """The application portfolio is incomplete or has unverifiable evidence."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _owned_path(study_root: Path, relative: str) -> Path:
    path = (study_root / relative).resolve()
    if path != study_root and study_root not in path.parents:
        raise PortfolioError(f"evidence path escapes {study_root.name}: {relative!r}")
    return path


def _candidate_record(payload: dict[str, Any]) -> dict[str, Any] | None:
    if payload.get("contract") == "physroute.candidate_result.v2":
        return payload
    nested = payload.get("record")
    if isinstance(nested, dict) and nested.get("contract") == "physroute.candidate_result.v2":
        return nested
    return None


def _binding_matches(actual: Any, expected: Any) -> bool:
    if isinstance(actual, (int, float)) and isinstance(expected, (int, float)):
        scale = max(1.0, abs(float(actual)), abs(float(expected)))
        return abs(float(actual) - float(expected)) <= 1.0e-12 * scale
    return actual == expected


def _validate_application_envelope(
    payload: dict[str, Any],
    study_root: Path,
    declared_engine: str,
    declared_role: str,
) -> str:
    if payload.get("schema") != "physroute.application_engine_evidence.v1":
        raise PortfolioError("not an application evidence envelope")
    embedded = payload.get("engine")
    if not isinstance(embedded, dict) or embedded.get("id") != declared_engine:
        raise PortfolioError(
            f"{study_root.name} application envelope engine mismatch for {declared_engine}"
        )
    if payload.get("study_id") != study_root.name:
        raise PortfolioError(
            f"{study_root.name} application envelope carries the wrong study identity"
        )
    if payload.get("role") != declared_role:
        raise PortfolioError(
            f"{study_root.name} application envelope role mismatch for {declared_engine}"
        )
    if payload.get("status") != "supported":
        raise PortfolioError(
            f"{study_root.name} application envelope is not supported for {declared_engine}"
        )
    relevance = payload.get("application_relevance")
    if not isinstance(relevance, str) or not relevance.strip():
        raise PortfolioError(
            f"{study_root.name} application envelope lacks relevance for {declared_engine}"
        )
    bindings = payload.get("application_input_bindings")
    if not isinstance(bindings, dict) or not bindings:
        raise PortfolioError(
            f"{study_root.name} application envelope lacks input bindings for {declared_engine}"
        )
    sources = payload.get("source_records")
    if not isinstance(sources, list) or not sources:
        raise PortfolioError(
            f"{study_root.name} application envelope lacks source records for {declared_engine}"
        )
    for source in sources:
        if not isinstance(source, dict):
            raise PortfolioError(f"{study_root.name} has malformed source-record evidence")
        source_path = _owned_path(study_root, source.get("record_path", ""))
        if not source_path.is_file():
            raise PortfolioError(f"{study_root.name} source record is missing: {source_path}")
        if sha256_file(source_path) != source.get("record_file_sha256"):
            raise PortfolioError(
                f"{study_root.name} source record hash mismatch: {source_path.name}"
            )
    return relevance


def _validate_registered_evidence(
    payload: dict[str, Any],
    item: dict[str, Any],
    study_root: Path,
    engine_id: str,
    role: str,
) -> tuple[bool, str, str]:
    """Return whether a registered-engine record is strong enough for coverage."""
    if payload.get("schema") == "physroute.application_engine_evidence.v1":
        relevance = _validate_application_envelope(payload, study_root, engine_id, role)
        return True, "application_evidence_envelope", relevance

    record = _candidate_record(payload)
    if record is None:
        return False, "study_specific_record", ""
    if not verify_candidate_record(record):
        raise PortfolioError(
            f"{study_root.name} candidate record failed its internal hash for {engine_id}"
        )
    embedded = record.get("engine")
    if not isinstance(embedded, dict) or embedded.get("id") != engine_id:
        raise PortfolioError(
            f"{study_root.name} embedded engine identity mismatch for {engine_id}"
        )
    if record.get("verdict") != "supported":
        return False, "candidate_result_non_supported", ""

    relevance = item.get("application_relevance")
    bindings = item.get(
        "application_input_bindings", item.get("application_request_parameters")
    )
    if relevance is not None:
        if not isinstance(relevance, str) or not relevance.strip():
            raise PortfolioError(
                f"{study_root.name} has empty application relevance for {engine_id}"
            )
        if isinstance(bindings, dict) and bindings:
            supplied = record.get("request", {}).get("supplied", {})
            for name, expected in bindings.items():
                if name not in supplied or not _binding_matches(supplied[name], expected):
                    raise PortfolioError(
                        f"{study_root.name} application binding mismatch for "
                        f"{engine_id}.{name}"
                    )
            return True, "candidate_result_with_application_bindings", relevance
        if role == "decision_path":
            return True, "candidate_result_on_decision_path", relevance
        return False, "candidate_result_relevance_without_bindings", relevance

    if role == "decision_path":
        return True, "candidate_result_on_decision_path", "used by the selected design path"

    retained = item.get("retained_records")
    if isinstance(retained, list) and any(
        isinstance(row, dict) and isinstance(row.get("analyte"), str)
        and row["analyte"].strip()
        for row in retained
    ):
        return True, "candidate_result_with_retained_application_context", (
            "retained application-specific analyte context"
        )
    return False, "candidate_result_without_application_binding", ""


def validate(index_path: Path = STUDIES / "index.json") -> dict[str, Any]:
    index = json.loads(index_path.read_text(encoding="utf-8"))
    by_id = {study["id"]: study for study in index["studies"]}
    missing = sorted(set(POSITIVE_STUDIES + NEGATIVE_CONTROLS) - set(by_id))
    if missing:
        raise PortfolioError(f"registered studies are missing: {missing}")

    covered: dict[str, list[dict[str, str]]] = {}
    designs: dict[str, dict[str, Any]] = {}
    for study_id in POSITIVE_STUDIES:
        registration = by_id[study_id]
        if registration.get("decision_status") != "design_selected":
            raise PortfolioError(f"{study_id} is not registered as design_selected")
        study_root = STUDIES / study_id
        decision_path = _owned_path(study_root, registration["primary_output"])
        if not decision_path.is_file():
            raise PortfolioError(f"{study_id} decision output is missing")
        decision = json.loads(decision_path.read_text(encoding="utf-8"))
        if decision.get("decision_status") != "design_selected":
            raise PortfolioError(f"{study_id} decision does not select a design")
        if decision.get("validation_status") != "in_silico_candidate_for_wet_lab":
            raise PortfolioError(f"{study_id} has no in-silico-to-wet-lab status")
        selected = decision.get("selected_design")
        if not isinstance(selected, dict) or not selected:
            raise PortfolioError(f"{study_id} selected_design is empty")
        objective = decision.get("selection_objective")
        if not isinstance(objective, dict) or not objective:
            raise PortfolioError(f"{study_id} selection_objective is empty")
        risk_flags = decision.get("risk_flags")
        if not isinstance(risk_flags, list) or not risk_flags:
            raise PortfolioError(f"{study_id} risk_flags are empty")
        evidence = decision.get("engine_evidence")
        if not isinstance(evidence, list) or not evidence:
            raise PortfolioError(f"{study_id} engine_evidence is empty")
        decision_path_engines: set[str] = set()
        for item in evidence:
            if not isinstance(item, dict):
                raise PortfolioError(f"{study_id} has malformed engine evidence")
            engine_id = item.get("engine_id", item.get("engine"))
            if not isinstance(engine_id, str) or not engine_id:
                raise PortfolioError(f"{study_id} has missing engine identity")
            role = item.get("role")
            if role not in EVIDENCE_ROLES:
                raise PortfolioError(f"{study_id} has invalid evidence role {role!r}")
            if role == "decision_path":
                decision_path_engines.add(engine_id)
            record = _owned_path(study_root, item.get("record_path", ""))
            if not record.is_file():
                raise PortfolioError(f"{study_id} evidence is missing: {record}")
            expected_hash = item.get(
                "sha256", item.get("record_file_sha256", item.get("file_hash"))
            )
            actual_hash = sha256_file(record)
            if expected_hash != actual_hash:
                raise PortfolioError(
                    f"{study_id} evidence hash mismatch for {record.name}: "
                    f"{expected_hash!r} != {actual_hash}"
                )
            if engine_id in ENGINES:
                strong, verification_kind, relevance = _validate_registered_evidence(
                    json.loads(record.read_text(encoding="utf-8")),
                    item,
                    study_root,
                    engine_id,
                    role,
                )
                if not strong:
                    continue
                covered.setdefault(engine_id, []).append(
                    {
                        "study_id": study_id,
                        "record_path": str(record.relative_to(LANE)),
                        "role": role,
                        "verification_kind": verification_kind,
                        "application_relevance": relevance,
                    }
                )
        if not decision_path_engines:
            raise PortfolioError(f"{study_id} has no decision-path solver evidence")
        designs[study_id] = selected

    uncovered = sorted(set(ENGINES) - set(covered))
    if uncovered:
        raise PortfolioError(f"registered engines lack application evidence: {uncovered}")

    negative_evidence: dict[str, dict[str, str]] = {}
    for study_id in NEGATIVE_CONTROLS:
        registration = by_id[study_id]
        if registration.get("decision_status") != "scientific_abstention":
            raise PortfolioError(f"negative control {study_id} changed role")
        study_root = STUDIES / study_id
        primary = _owned_path(study_root, registration.get("primary_output", ""))
        if not primary.is_file():
            raise PortfolioError(f"negative control {study_id} primary output is missing")
        payload = json.loads(primary.read_text(encoding="utf-8"))
        body = payload.get("payload")
        if not isinstance(body, dict) or payload.get("payload_sha256") != digest(body):
            raise PortfolioError(f"negative control {study_id} payload hash is invalid")
        screen = body.get("computational_screen_decision", {})
        if screen.get("status") != "abstain":
            raise PortfolioError(f"negative control {study_id} no longer abstains")
        if body.get("thermodynamic_claim_status") != "abstain":
            raise PortfolioError(
                f"negative control {study_id} no longer abstains from thermodynamic claims"
            )
        negative_evidence[study_id] = {
            "primary_output": str(primary.relative_to(LANE)),
            "file_sha256": sha256_file(primary),
            "computational_status": "abstain",
            "thermodynamic_claim_status": "abstain",
        }

    # A conditional abstention is checked, not merely excluded. Dropping a study from
    # POSITIVE_STUDIES without checking anything about it would let a study that quietly
    # stopped abstaining sit in the portfolio unexamined.
    conditional_evidence: dict[str, dict[str, Any]] = {}
    for study_id in CONDITIONAL_ABSTENTIONS:
        registration = by_id[study_id]
        if registration.get("decision_status") != "scientific_abstention_with_conditional_design":
            raise PortfolioError(f"conditional abstention {study_id} changed role")
        study_root = STUDIES / study_id
        primary = _owned_path(study_root, registration.get("primary_output", ""))
        if not primary.is_file():
            raise PortfolioError(f"conditional abstention {study_id} primary output is missing")
        decision = json.loads(primary.read_text(encoding="utf-8"))
        if decision.get("decision_status") != "scientific_abstention_with_conditional_design":
            raise PortfolioError(f"conditional abstention {study_id} no longer abstains")
        if not isinstance(decision.get("abstention"), dict) or not decision["abstention"]:
            raise PortfolioError(f"conditional abstention {study_id} states no withheld claim")
        conditional = decision.get("conditional_design")
        if not isinstance(conditional, dict) or not conditional:
            raise PortfolioError(f"conditional abstention {study_id} has no conditional design")
        if decision.get("decision_sha256") != digest(
                {k: v for k, v in decision.items() if k != "decision_sha256"}):
            raise PortfolioError(f"conditional abstention {study_id} decision hash is invalid")
        conditional_evidence[study_id] = {
            "primary_output": str(primary.relative_to(LANE)),
            "file_sha256": sha256_file(primary),
            "withheld_claim": decision["abstention"].get("withheld_claim", ""),
            "conditional_design": conditional.get("label", ""),
        }

    return {
        "schema": "physroute.application_portfolio.v1",
        "positive_study_count": len(POSITIVE_STUDIES),
        "negative_control_count": len(NEGATIVE_CONTROLS),
        "conditional_abstentions": list(CONDITIONAL_ABSTENTIONS),
        "conditional_abstention_evidence": conditional_evidence,
        "registered_engine_count": len(ENGINES),
        "covered_engine_count": len(covered),
        "positive_studies": list(POSITIVE_STUDIES),
        "negative_controls": list(NEGATIVE_CONTROLS),
        "negative_control_evidence": negative_evidence,
        "selected_designs": designs,
        "engine_coverage": {key: covered[key] for key in sorted(covered)},
    }


def main() -> int:
    print(json.dumps(validate(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
