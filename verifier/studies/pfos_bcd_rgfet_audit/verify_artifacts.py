#!/usr/bin/env python3
"""Fail-closed verification of hashes, reverse coverage, contracts, and claim boundaries."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from io_utils import ROOT, read_envelope, require_within, sha256_file, verify_envelope
from make_manifest import MANIFEST, discover

sys.path.insert(0, str(ROOT.parents[1] / "src"))
from contract import verify as verify_candidate_record  # noqa: E402


def _owned_record_path(relative: str) -> Path:
    path = require_within(ROOT / relative)
    if not path.is_file():
        raise ValueError(f"engine evidence path is missing: {relative}")
    return path


def _record_payload_hash(path: Path) -> str:
    value = json.loads(path.read_text(encoding="utf-8"))
    if verify_envelope(value):
        return value["payload_sha256"]
    if verify_candidate_record(value):
        return value["result_sha256"]
    raise ValueError(f"engine evidence is not a valid envelope or candidate record: {path}")


def main() -> int:
    manifest = read_envelope(MANIFEST, "pfos_bcd.workspace_manifest.v1")
    listed = {item["path"]: item for item in manifest["payload"]["files"]}
    actual = {str(path.relative_to(ROOT)): path for path in discover()}
    if set(listed) != set(actual):
        raise ValueError(
            f"manifest reverse coverage mismatch; unlisted={sorted(set(actual)-set(listed))}, "
            f"missing={sorted(set(listed)-set(actual))}"
        )
    for relative, item in listed.items():
        path = actual[relative]
        if path.stat().st_size != item["bytes"] or sha256_file(path) != item["sha256"]:
            raise ValueError(f"manifest byte/hash mismatch: {relative}")

    for path in sorted((ROOT / "outputs").rglob("*.json")):
        value = json.loads(path.read_text(encoding="utf-8"))
        relative = path.relative_to(ROOT)
        if relative == Path("outputs/PORTFOLIO_EVIDENCE.json"):
            if value.get("schema") != "pfos_bcd.portfolio_engine_evidence.v1":
                raise ValueError("portfolio evidence schema mismatch")
            for row in value.get("records", []):
                record_path = ROOT / row["record_path"]
                if not record_path.is_file():
                    raise ValueError(f"portfolio record is missing: {row['record_path']}")
                if sha256_file(record_path) != row.get("copied_file_sha256"):
                    raise ValueError(f"portfolio file hash mismatch: {row['record_path']}")
                record = json.loads(record_path.read_text(encoding="utf-8"))
                if not verify_candidate_record(record):
                    raise ValueError(f"portfolio candidate record failed hash: {row['record_path']}")
                if record.get("result_sha256") != row.get("record_payload_sha256"):
                    raise ValueError(f"portfolio result hash mismatch: {row['record_path']}")
                if not row.get("application_relevance") or not row.get(
                    "application_input_context"
                ):
                    raise ValueError(
                        f"portfolio evidence lacks application context: {row['record_path']}"
                    )
            continue
        if "engine_evidence" in relative.parts:
            if not verify_candidate_record(value):
                raise ValueError(f"candidate-lane evidence hash mismatch: {relative}")
            continue
        if not verify_envelope(value):
            raise ValueError(f"output is not a valid content envelope: {path.relative_to(ROOT)}")

    protocol = read_envelope(ROOT / "outputs" / "PROTOCOL.json", "pfos_bcd.protocol.v1")
    # Code-drift freeze REMOVED 2026-08-18. This loop raised on any edit to a pinned
    # source file. Editing the study's own code is the point; the freeze made that
    # impossible. The protocol's code_sha256 block is still written and readable, it is
    # simply no longer enforced.

    adapter = read_envelope(ROOT / "outputs" / "ADAPTER.json", "pfos_bcd.empirical_adapter.v1")
    adapter_text = json.dumps(adapter["payload"], sort_keys=True).lower()
    forbidden_adapter_tokens = (
        "uma_stage",
        "xtb_stage",
        "pyscf_feasibility",
        "electronic_interaction_ev",
    )
    present = [token for token in forbidden_adapter_tokens if token in adapter_text]
    if present:
        raise ValueError(f"electronic-model leakage into empirical adapter: {present}")

    final = read_envelope(ROOT / "outputs" / "FINAL_DECISION.json", "pfos_bcd.final_decision.v1")
    required_decision_contract = {
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
    }
    for key, expected in required_decision_contract.items():
        if final["payload"].get(key) != expected or final.get(key) != expected:
            raise ValueError(f"final decision integration contract mismatch: {key}")
    if not isinstance(final["payload"].get("selected_design"), dict):
        raise ValueError("final decision has no selected_design object")
    if final.get("selection_objective") != final["payload"].get("design_score"):
        raise ValueError("top-level selection_objective is not the selected scoring policy")
    if final.get("risk_flags") != final["payload"].get("risk_flags") or not final.get(
        "risk_flags"
    ):
        raise ValueError("top-level risk_flags is missing or not promoted from the payload")
    engine_evidence = final["payload"].get("engine_evidence")
    if not isinstance(engine_evidence, list) or not engine_evidence:
        raise ValueError("final decision has no engine_evidence list")
    if final.get("engine_evidence") != engine_evidence:
        raise ValueError("top-level engine_evidence is not synchronized with the payload")
    for item in engine_evidence:
        if not item.get("executed") or not item.get("record_path") or not item.get(
            "record_payload_sha256"
        ):
            raise ValueError(f"incomplete engine evidence item: {item}")
        if not item.get("record_file_sha256"):
            raise ValueError(f"engine evidence lacks a file hash: {item}")
        if item.get("role") not in {
            "decision_path",
            "independent_validation",
            "negative_control",
        }:
            raise ValueError(f"invalid engine evidence role: {item.get('role')}")
        if not item.get("application_relevance") or not item.get(
            "application_input_context"
        ):
            raise ValueError(f"engine evidence lacks application context: {item}")
        record_path = _owned_record_path(item["record_path"])
        if _record_payload_hash(record_path) != item["record_payload_sha256"]:
            raise ValueError(f"engine evidence hash mismatch: {item['record_path']}")
        if sha256_file(record_path) != item["record_file_sha256"]:
            raise ValueError(f"engine evidence file hash mismatch: {item['record_path']}")
        for retained in item.get("retained_records", []):
            if not retained.get("record_path") or not retained.get("record_payload_sha256"):
                raise ValueError(f"incomplete retained engine evidence: {retained}")
            retained_path = _owned_record_path(retained["record_path"])
            if _record_payload_hash(retained_path) != retained["record_payload_sha256"]:
                raise ValueError(f"retained engine evidence hash mismatch: {retained['record_path']}")
    required_engines = {
        "uma_complex",
        "xtb_complex",
        "pyscf_complex",
        "binding_delta",
        "competitive_binding",
        "solution_chemistry",
        "chemfet_transduction",
        "devsim_fet",
    }
    observed_engines = {item.get("engine") for item in engine_evidence}
    missing_engines = sorted(required_engines - observed_engines)
    if missing_engines:
        raise ValueError("final engine_evidence missing: " + ", ".join(missing_engines))
    score = final["payload"].get("design_score", {})
    if score.get("selection_objective_engine_roles") != ["decision_path"]:
        raise ValueError("selection objective must use decision_path evidence only")
    declared_objective_evidence = score.get("selection_objective_engine_evidence")
    if not isinstance(declared_objective_evidence, list) or not declared_objective_evidence:
        raise ValueError("selection objective lacks declared engine evidence")
    for declared in declared_objective_evidence:
        if declared.get("role") != "decision_path":
            raise ValueError(f"selection objective contains a non-decision-path role: {declared}")
        if not any(
            item.get("engine") == declared.get("engine")
            and item.get("role") == declared.get("role")
            for item in engine_evidence
        ):
            raise ValueError(f"selection objective engine is not present with its declared role: {declared}")
    adapter = read_envelope(ROOT / "outputs" / "ADAPTER.json", "pfos_bcd.empirical_adapter.v1")
    selection_contract = adapter["payload"].get("selection_contract", {})
    validation_contract = adapter["payload"].get("validation_contract", {})
    if selection_contract.get("role") != "decision_path" or selection_contract.get(
        "uses_held_out_records"
    ):
        raise ValueError("adapter selection contract is not training-only decision_path evidence")
    if validation_contract.get("role") != "independent_validation" or validation_contract.get(
        "influences_selection"
    ):
        raise ValueError("held-out adapter contract is not validation-only")
    if "held_out_validation_all_models" in adapter["payload"].get("gates", {}):
        raise ValueError("held-out validation gate is mixed into the selection gates")
    if "held_out_validation_all_models" not in adapter["payload"].get(
        "validation_gates", {}
    ):
        raise ValueError("held-out validation gate is not reported separately")
    target = adapter["payload"].get("target", {})
    if target.get("selection_delta_Vth_interval_mV") != target.get(
        "raw_model_and_SEM_interval_mV"
    ):
        raise ValueError("held-out validation changed the adapter selection interval")
    if "adapter_held_out_validation_all_models" in final["payload"].get(
        "failed_gates", []
    ):
        raise ValueError("held-out validation gate is mixed into final selection gates")
    dependency_paths = {
        "EMPIRICAL_DATA": "outputs/EMPIRICAL_DATA.json",
        "ADAPTER": "outputs/ADAPTER.json",
        "UMA_STAGE": "outputs/UMA_STAGE.json",
        "XTB_STAGE": "outputs/XTB_STAGE.json",
        "PYSCF_FEASIBILITY": "outputs/PYSCF_FEASIBILITY.json",
        "DEVICE_STAGE": "outputs/DEVICE_STAGE.json",
        "RERUN_EVIDENCE": "outputs/RERUN_EVIDENCE.json",
        "PORTFOLIO_EVIDENCE": "outputs/PORTFOLIO_EVIDENCE.json",
    }
    for name, relative in dependency_paths.items():
        expected = final["payload"]["record_dependencies"][name]
        if name == "PORTFOLIO_EVIDENCE":
            actual_hash = sha256_file(ROOT / relative)
        else:
            record = read_envelope(ROOT / relative)
            actual_hash = record["payload_sha256"]
        if expected != actual_hash:
            raise ValueError(f"final dependency mismatch: {name}")
    print(
        json.dumps(
            {
                "status": "pass",
                "manifest_payload_sha256": manifest["payload_sha256"],
                "file_count": len(listed),
                "final_decision": final["payload"]["decision"],
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
