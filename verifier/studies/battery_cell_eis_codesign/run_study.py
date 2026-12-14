#!/usr/bin/env python3
"""Run the fully coupled battery material -> DFN -> EIS co-design study."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
LANE = ROOT.parents[1]
OUTPUTS = ROOT / "outputs"
RECORDS = OUTPUTS / "records"
HANDOFFS = OUTPUTS / "handoffs"
CONTROLS = OUTPUTS / "controls"
sys.path.insert(0, str(LANE / "src"))
sys.path.insert(0, str(ROOT))

from contract import digest, stable_bytes, verify  # noqa: E402
from coupling import (CouplingError, build_handoff, file_sha256,  # noqa: E402
                      load_verified_handoff, material_to_pybamm_request,
                      pybamm_to_eis_request, retain_handoff)
from lane import run_one  # noqa: E402
from make_manifest import write_manifest  # noqa: E402


# --------------------------------------------------------------------- study inputs
# Lifted to module level 2026-08-18 so `config.json` can reach them. Values unchanged.

# The three compositions handed to `materials_gate`. The first two are lithium binaries on
# the decision path; NaCl is the non-lithium specificity control that MUST be rejected by
# the coupling adapter before PyBaMM is ever invoked.
# --- config hook: module-level inputs read from config.json ---
# Every module-level input below reads its value from `config.json` beside this file and
# falls back to the literal that was already here. Delete config.json and nothing changes.
import json as _json
import os as _os

# A multi-script study may keep some of its inputs in a subdirectory (studies/<id>/workers/).
# There is still ONE config.json, in the study root, so look in this file's own directory
# first and then one level up -- and no further, so a file can never reach another study's.
_STUDIO_CONFIG_DIR = _os.path.dirname(_os.path.abspath(__file__))
_STUDIO_CONFIG_PATH = _os.path.join(_STUDIO_CONFIG_DIR, "config.json")
if not _os.path.isfile(_STUDIO_CONFIG_PATH):
    _STUDIO_CONFIG_PATH = _os.path.join(
        _os.path.dirname(_STUDIO_CONFIG_DIR), "config.json")
try:
    with open(_STUDIO_CONFIG_PATH, encoding="utf-8") as _fh:
        _STUDIO_DOC = _json.load(_fh)
    _STUDIO_CONFIG = _STUDIO_DOC.get("values", {}) if isinstance(_STUDIO_DOC, dict) else {}
except Exception:
    _STUDIO_CONFIG = {}


def _coerce(value, default):
    """Restore the container types JSON cannot carry, using the in-source default as shape."""
    if isinstance(default, tuple):
        if isinstance(value, (list, tuple)):
            if len(value) == len(default):
                return tuple(_coerce(v, d) for v, d in zip(value, default))
            proto = default[0] if default else None
            return tuple(_coerce(v, proto) for v in value)
        return value
    if isinstance(default, set):
        return set(value) if isinstance(value, (list, tuple, set)) else value
    if isinstance(default, list) and isinstance(value, (list, tuple)):
        if len(value) == len(default):
            return [_coerce(v, d) for v, d in zip(value, default)]
        proto = default[0] if default else None
        return [_coerce(v, proto) for v in value]
    if isinstance(default, dict) and isinstance(value, dict):
        keymap = {str(k): k for k in default}
        out = {}
        for k, v in value.items():
            rk = keymap.get(k, k)
            out[rk] = _coerce(v, default.get(rk))
        return out
    return value


def _cfg(name, default):
    if name in _STUDIO_CONFIG:
        return _coerce(_STUDIO_CONFIG[name], default)
    return default


MATERIAL_CASES = _cfg("MATERIAL_CASES", {
    "LiF_interphase": {
        "cation_atomic_number": 3,
        "anion_atomic_number": 9,
        "cation_count": 1,
        "anion_count": 1,
        "cation_oxidation_state": 1,
        "anion_oxidation_state": -1,
    },
    "Li2O_interphase_alternative": {
        "cation_atomic_number": 3,
        "anion_atomic_number": 8,
        "cation_count": 2,
        "anion_count": 1,
        "cation_oxidation_state": 1,
        "anion_oxidation_state": -2,
    },
    "NaCl_non_lithium_control": {
        "cation_atomic_number": 11,
        "anion_atomic_number": 17,
        "cation_count": 1,
        "anion_count": 1,
        "cation_oxidation_state": 1,
        "anion_oxidation_state": -1,
    },
})
# Which entry of MATERIAL_CASES is the non-lithium control, and so scored as
# `independent_validation` rather than `decision_path`.
NON_LITHIUM_CONTROL = _cfg("NON_LITHIUM_CONTROL", "NaCl_non_lithium_control")
# The material labels carried all the way through DFN and EIS.
COUPLED_CANDIDATES = _cfg("COUPLED_CANDIDATES", ("LiF_interphase", "Li2O_interphase_alternative"))
# The chain the decision names as the selected design.
SELECTED_CHAIN = _cfg("SELECTED_CHAIN", "LiF_interphase")

# The reduced-order negative control: a 3 C SPM discharge that MUST refuse its own regime.
SPM_CONTROL_PARAMS = _cfg("SPM_CONTROL_PARAMS", {
    "c_rate": 3.0,
    "model_code": 0,
    "ambient_temperature_K": 298.15,
    "lower_voltage_cutoff_V": 2.5,
    "max_time_s": 2400.0,
})
# Causality-breaking control on the selected EIS protocol; 1 permutes the phase and the
# record MUST come back `contradicted`.
EIS_PHASE_PERMUTATION_CONTROL = _cfg("EIS_PHASE_PERMUTATION_CONTROL", 1)

# The declared selection rule. A coupled chain is eligible only if it reaches all three.
ACCEPT_C_RATE_MIN = _cfg("ACCEPT_C_RATE_MIN", 0.95)                      # adapter-recommended C rate, 1C throughput target
ACCEPT_CAPACITY_UTILISATION_MIN = _cfg("ACCEPT_CAPACITY_UTILISATION_MIN", 0.95)        # fraction of nameplate capacity delivered
ACCEPT_DELIVERED_ENERGY_WH_MIN = _cfg("ACCEPT_DELIVERED_ENERGY_WH_MIN", 16.0)         # Wh delivered over the discharge
ACCEPT_EIS_VERDICT = _cfg("ACCEPT_EIS_VERDICT", "supported")              # the coupled EIS protocol's required verdict

DEFAULT_TIMEOUT_S = _cfg("DEFAULT_TIMEOUT_S", 1800.0)                    # per-solver wall clock ceiling, seconds


def _slug(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("_")


def _secondary(record: dict[str, Any], name: str) -> float:
    matches = [item for item in record.get("secondary_observables", [])
               if item.get("name") == name]
    if len(matches) != 1 or matches[0].get("value") is None:
        raise ValueError(f"expected one finite secondary observable {name!r}")
    return float(matches[0]["value"])


def _optional_secondary(record: dict[str, Any], name: str) -> float | None:
    matches = [item for item in record.get("secondary_observables", [])
               if item.get("name") == name]
    if len(matches) != 1 or matches[0].get("value") is None:
        return None
    return float(matches[0]["value"])


def _reset_generated_outputs() -> None:
    """Remove only this study's generated JSON before rebuilding it."""
    for directory in (RECORDS, HANDOFFS, CONTROLS):
        directory.mkdir(parents=True, exist_ok=True)
        for path in directory.glob("*.json"):
            path.unlink()
    for path in (OUTPUTS / "decision.json", OUTPUTS / "MANIFEST.json"):
        if path.exists():
            path.unlink()


def run_and_retain(
    label: str,
    engine: str,
    params: dict[str, Any],
    *,
    role: str,
    application_relevance: str,
    timeout: float = 1800.0,
) -> tuple[dict[str, Any], dict[str, Any]]:
    record = run_one(engine, params, timeout=timeout)
    if not verify(record):
        raise RuntimeError(f"candidate-lane record failed its own hash verification: {label}")
    record.pop("duration_seconds", None)
    result_hash = record["result_sha256"]
    path = RECORDS / f"{_slug(label)}__{result_hash[:16]}.json"
    path.write_bytes(stable_bytes(record))
    evidence = {
        "candidate": label,
        "engine": engine,
        "role": role,
        "application_relevance": application_relevance,
        "verdict": record["verdict"],
        "record_path": str(path.relative_to(ROOT)),
        "result_sha256": result_hash,
        "record_file_sha256": file_sha256(path),
        "request_sha256": record["request_sha256"],
    }
    return record, evidence


def run_and_retain_from_handoff(
    label: str,
    handoff_path: Path,
    *,
    role: str,
    application_relevance: str,
    timeout: float,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Fail closed before invoking the target solver if the handoff is absent or stale."""
    handoff = load_verified_handoff(handoff_path)
    target = handoff["target"]
    record, evidence = run_and_retain(
        label,
        target["engine"],
        target["params"],
        role=role,
        application_relevance=application_relevance,
        timeout=timeout,
    )
    if record["request"]["supplied"] != target["params"]:
        raise RuntimeError("target solver did not execute the request pinned by the handoff")
    evidence["input_handoff"] = {
        "path": str(handoff_path.relative_to(ROOT)),
        "handoff_sha256": handoff["handoff_sha256"],
        "file_sha256": file_sha256(handoff_path),
    }
    return record, evidence


def _retain_handoff(
    label: str,
    source_record: dict[str, Any],
    source_evidence: dict[str, Any],
    target_engine: str,
    target_params: dict[str, Any],
    adapter_trace: dict[str, Any],
) -> tuple[Path, dict[str, Any]]:
    handoff = build_handoff(
        source_record, source_evidence, target_engine, target_params, adapter_trace
    )
    return retain_handoff(handoff, _slug(label))


def _retain_control(label: str, payload: dict[str, Any]) -> dict[str, Any]:
    record = {
        "schema": "physroute.battery_route_control.v1",
        "label": label,
        **payload,
    }
    record["control_sha256"] = digest(record)
    path = CONTROLS / f"{_slug(label)}__{record['control_sha256'][:16]}.json"
    path.write_bytes(stable_bytes(record))
    return {
        "label": label,
        "path": str(path.relative_to(ROOT)),
        "control_sha256": record["control_sha256"],
        "file_sha256": file_sha256(path),
    }


def _material_summary(record: dict[str, Any]) -> dict[str, Any]:
    return {
        "verdict": record["verdict"],
        "radius_ratio": record["observable"]["value"],
        "electronegativity_difference": _secondary(record, "electronegativity_difference"),
        "formula": record["diagnostics"].get("formula"),
        "geometry": record["diagnostics"].get("predicted_geometry"),
        "gate_summary": record["gate_summary"],
    }


def _battery_summary(record: dict[str, Any]) -> dict[str, Any]:
    observable = record.get("observable") or {}
    diagnostics = record.get("diagnostics") or {}
    return {
        "verdict": record["verdict"],
        "model": diagnostics.get("model"),
        "parameter_set": diagnostics.get("parameter_set"),
        "capacity_Ah": observable.get("value"),
        "capacity_uncertainty": observable.get("uncertainty"),
        "initial_voltage_V": _optional_secondary(record, "initial_terminal_voltage"),
        "final_voltage_V": _optional_secondary(record, "final_terminal_voltage"),
        "mean_voltage_V": _optional_secondary(record, "mean_terminal_voltage"),
        "delivered_energy_Wh": _optional_secondary(record, "delivered_energy"),
        "capacity_utilisation": _optional_secondary(record, "capacity_utilisation"),
        "discharge_time_s": _optional_secondary(record, "discharge_time"),
        "gate_summary": record["gate_summary"],
    }


def _eis_summary(record: dict[str, Any]) -> dict[str, Any]:
    wanted = {
        "dc_resistance_Rs_plus_Rct",
        "characteristic_frequency",
        "high_frequency_real_impedance",
        "kk_worst_relative_residual",
        "spectrum_points",
    }
    return {
        "verdict": record["verdict"],
        "low_frequency_real_impedance_ohm": record["observable"]["value"],
        "secondary": {
            item["name"]: item["value"]
            for item in record["secondary_observables"]
            if item["name"] in wanted
        },
        "gate_summary": record["gate_summary"],
    }


def build_study(timeout: float) -> dict[str, Any]:
    _reset_generated_outputs()
    evidence: list[dict[str, Any]] = []
    control_evidence: list[dict[str, Any]] = []

    material_cases = MATERIAL_CASES
    material_records: dict[str, dict[str, Any]] = {}
    material_evidence: dict[str, dict[str, Any]] = {}
    material_results: dict[str, Any] = {}
    for label, params in material_cases.items():
        record, item = run_and_retain(
            f"materials_{label}",
            "materials_gate",
            params,
            role="decision_path" if label != NON_LITHIUM_CONTROL else "independent_validation",
            application_relevance=(
                "composition-level screen for a lithium-binary interphase candidate"
                if label != NON_LITHIUM_CONTROL
                else "non-lithium specificity control for the battery-route adapter"
            ),
            timeout=timeout,
        )
        evidence.append(item)
        material_records[label] = record
        material_evidence[label] = item
        material_results[label] = _material_summary(record)

    try:
        material_to_pybamm_request(material_records[NON_LITHIUM_CONTROL])
    except CouplingError as exc:
        control_evidence.append(_retain_control(
            "NaCl_route_rejection",
            {
                "status": "route_rejected",
                "source_result_sha256": material_records[NON_LITHIUM_CONTROL]["result_sha256"],
                "reason": str(exc),
                "downstream_solver_invoked": False,
            },
        ))
    else:
        raise RuntimeError("non-lithium control unexpectedly entered the PyBaMM route")

    coupled: dict[str, dict[str, Any]] = {}
    for material_label in COUPLED_CANDIDATES:
        material_record = material_records[material_label]
        source_evidence = material_evidence[material_label]
        battery_params, material_adapter = material_to_pybamm_request(material_record)
        material_handoff_path, material_handoff_ref = _retain_handoff(
            f"{material_label}_to_DFN",
            material_record,
            source_evidence,
            "pybamm_battery",
            battery_params,
            material_adapter,
        )
        battery_record, battery_item = run_and_retain_from_handoff(
            f"battery_{material_label}_coupled_DFN",
            material_handoff_path,
            role="decision_path",
            application_relevance=(
                f"DFN discharge requested from the {material_label} composition-to-rate handoff"
            ),
            timeout=timeout,
        )
        evidence.append(battery_item)
        if battery_record["verdict"] != "supported":
            raise RuntimeError(f"coupled DFN candidate {material_label} was not supported")

        eis_params, eis_adapter = pybamm_to_eis_request(battery_record)
        eis_handoff_path, eis_handoff_ref = _retain_handoff(
            f"{material_label}_DFN_to_EIS",
            battery_record,
            battery_item,
            "pyimpspec_eis",
            eis_params,
            eis_adapter,
        )
        eis_record, eis_item = run_and_retain_from_handoff(
            f"battery_{material_label}_coupled_EIS",
            eis_handoff_path,
            role="decision_path",
            application_relevance=(
                f"passive whole-cell EIS protocol derived from the real {material_label} DFN trajectory"
            ),
            timeout=timeout,
        )
        evidence.append(eis_item)
        if eis_record["verdict"] != "supported":
            raise RuntimeError(f"coupled EIS candidate {material_label} was not supported")

        coupled[material_label] = {
            "material": material_record,
            "material_evidence": source_evidence,
            "material_adapter": material_adapter,
            "material_handoff": material_handoff_ref,
            "battery": battery_record,
            "battery_evidence": battery_item,
            "eis_adapter": eis_adapter,
            "eis_handoff": eis_handoff_ref,
            "eis": eis_record,
            "eis_evidence": eis_item,
        }

    reduced_control, reduced_item = run_and_retain(
        "battery_SPM_3C_reduced_model_control",
        "pybamm_battery",
        dict(SPM_CONTROL_PARAMS),
        role="negative_control",
        application_relevance="reduced-order high-rate control that must refuse outside its valid regime",
        timeout=timeout,
    )
    evidence.append(reduced_item)
    if reduced_control["verdict"] not in {"out_of_scope", "contradicted", "inconclusive"}:
        raise RuntimeError("SPM 3C negative control failed to refuse")

    selected_key = SELECTED_CHAIN
    selected = coupled[selected_key]
    noncausal_params = dict(selected["eis"]["request"]["supplied"])
    noncausal_params["phase_permutation"] = EIS_PHASE_PERMUTATION_CONTROL
    noncausal_record, noncausal_item = run_and_retain(
        "battery_EIS_phase_permutation_control",
        "pyimpspec_eis",
        noncausal_params,
        role="negative_control",
        application_relevance="causality-breaking control for the selected EIS protocol",
        timeout=timeout,
    )
    evidence.append(noncausal_item)
    if noncausal_record["verdict"] != "contradicted":
        raise RuntimeError("phase-permuted EIS negative control was not contradicted")

    candidate_scores: dict[str, Any] = {}
    for label, chain in coupled.items():
        c_rate = float(chain["battery"]["request"]["supplied"]["c_rate"])
        capacity_utilisation = _secondary(chain["battery"], "capacity_utilisation")
        delivered_energy = _secondary(chain["battery"], "delivered_energy")
        eligible = (
            c_rate >= ACCEPT_C_RATE_MIN
            and capacity_utilisation >= ACCEPT_CAPACITY_UTILISATION_MIN
            and delivered_energy >= ACCEPT_DELIVERED_ENERGY_WH_MIN
            and chain["eis"]["verdict"] == ACCEPT_EIS_VERDICT
        )
        candidate_scores[label] = {
            "recommended_c_rate": c_rate,
            "capacity_utilisation": capacity_utilisation,
            "delivered_energy_Wh": delivered_energy,
            "eis_verdict": chain["eis"]["verdict"],
            "meets_1C_throughput_target": c_rate >= ACCEPT_C_RATE_MIN,
            "eligible": eligible,
        }
    eligible = [name for name, score in candidate_scores.items() if score["eligible"]]
    if selected_key not in eligible:
        raise RuntimeError(f"LiF coupled design failed the declared selection rule: {candidate_scores}")

    battery = selected["battery"]
    eis = selected["eis"]
    eis_params = eis["request"]["supplied"]
    decision = {
        "schema": "physroute.battery_cell_eis_codesign.v2",
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "selected_design": {
            "label": "LiF-rich interphase proxy / Chen2020 DFN / 1.0 C / 298.15 K / coupled EIS",
            "interphase_candidate": {
                "composition_proxy": "LiF",
                "screened_geometry": selected["material"]["diagnostics"].get("predicted_geometry"),
                "radius_ratio": selected["material"]["observable"]["value"],
                "electronegativity_difference": _secondary(
                    selected["material"], "electronegativity_difference"
                ),
                "adapter_recommended_c_rate": battery["request"]["supplied"]["c_rate"],
                "selection_basis": (
                    "LiF is lithium-containing, charge balanced, passes the composition gates, "
                    "and its explicit screening adapter reaches the >=0.95 C throughput target; "
                    "Li2O remains a retained coupled alternative and NaCl is rejected before DFN."
                ),
            },
            "cell_chemistry": "Chen2020 graphite/NMC-family reference cell with a LiF-rich interphase design hypothesis",
            "cell_model": "PyBaMM DFN",
            "c_rate": battery["request"]["supplied"]["c_rate"],
            "ambient_temperature_K": battery["request"]["supplied"]["ambient_temperature_K"],
            "lower_voltage_cutoff_V": battery["request"]["supplied"]["lower_voltage_cutoff_V"],
            "predicted_capacity_Ah": battery["observable"]["value"],
            "predicted_energy_Wh": _secondary(battery, "delivered_energy"),
            "capacity_utilisation": _secondary(battery, "capacity_utilisation"),
            "eis_design": {
                "state_basis": (
                    "whole-discharge DFN trajectory; initial-to-mean loaded voltage drop "
                    "sets the polarization-resistance protocol prior"
                ),
                **eis_params,
                "characteristic_frequency_Hz": _secondary(eis, "characteristic_frequency"),
                "predicted_low_frequency_impedance_ohm": eis["observable"]["value"],
                "kk_worst_relative_residual_percent": _secondary(
                    eis, "kk_worst_relative_residual"
                ),
                "selection_basis": (
                    "the frequency window is generated from the DFN-derived Rct/Cdl prior and "
                    "the retained spectrum is passive, KK-consistent, and Z-HIT reconstructable"
                ),
            },
        },
        "selection_objective": {
            "used_evidence_roles": ["decision_path"],
            "excluded_evidence_roles": ["independent_validation", "negative_control"],
            "constraints": {
                "adapter_recommended_c_rate_min": ACCEPT_C_RATE_MIN,
                "capacity_utilisation_min": ACCEPT_CAPACITY_UTILISATION_MIN,
                "delivered_energy_Wh_min": ACCEPT_DELIVERED_ENERGY_WH_MIN,
                "eis_verdict": ACCEPT_EIS_VERDICT,
            },
            "candidate_scores": candidate_scores,
            "used_candidates": [
                selected["material_evidence"]["candidate"],
                selected["battery_evidence"]["candidate"],
                selected["eis_evidence"]["candidate"],
            ],
            "rule": (
                "select a lithium-binary interphase route that meets the 0.95 C throughput, "
                "95% capacity-utilisation and 16 Wh energy constraints and yields a supported "
                "coupled EIS protocol; controls and validation-only evidence are not scored"
            ),
        },
        "coupling_chains": {
            label: {
                "material_record": chain["material_evidence"]["record_path"],
                "material_to_pybamm_handoff": chain["material_handoff"],
                "battery_record": chain["battery_evidence"]["record_path"],
                "pybamm_to_eis_handoff": chain["eis_handoff"],
                "eis_record": chain["eis_evidence"]["record_path"],
                "material_adapter_uncertainty": chain["material_adapter"]["model_form_uncertainty"],
                "eis_adapter_uncertainty": chain["eis_adapter"]["model_form_uncertainty"],
            }
            for label, chain in coupled.items()
        },
        "selected_chain": selected_key,
        "engine_evidence": evidence,
        "control_evidence": control_evidence,
        "candidate_results": {
            "materials_gate": material_results,
            "coupled_candidates": {
                label: {
                    "battery": _battery_summary(chain["battery"]),
                    "eis": _eis_summary(chain["eis"]),
                }
                for label, chain in coupled.items()
            },
            "negative_controls": {
                "SPM_3C": _battery_summary(reduced_control),
                "EIS_phase_permutation": _eis_summary(noncausal_record),
                "NaCl_route": "rejected before PyBaMM invocation",
            },
        },
        "uncertainty_policy": (
            "Both adapters retain explicit model-form uncertainty. Moderate uncertainty "
            "flags experimental priorities but does not cause automatic abstention; the "
            "positive design proceeds to wet-lab validation unless a hard envelope or "
            "physical gate fails."
        ),
        "risk_flags": [
            "materials_gate is composition-level only and does not prove LiF phase stability, SEI morphology, conductivity, or compatibility",
            "the composition-to-rate adapter is a transparent screening derating with a retained +/-20% model-form interval, not a fitted transport law",
            "Chen2020 is a published reference parameter set rather than a fitted cell-specific model",
            "the cell model is isothermal and omits ageing, plating, swelling, calendar life, and thermal runaway",
            "the DFN-to-EIS adapter partitions an operating polarization proxy into Rs and Rct; that split is non-identifiable until measured EIS is fitted",
            "the EIS spectrum is a causal circuit prior for protocol design, not measured electrode data",
        ],
        "wet_lab_validation": [
            "fabricate otherwise matched graphite/NMC cells with LiF-rich and Li2O-rich interphase treatments",
            "measure 0.8-1.2 C discharge at 298.15 K to test the retained material-to-rate uncertainty interval",
            "measure EIS over the generated frequency window after a standardized formation cycle and at a declared SOC",
            "fit Rs, Rct, CPE and Warburg terms and compare them against the model-form interval",
            "repeat cycling and post-mortem interphase characterization before any performance claim",
        ],
    }
    decision["decision_sha256"] = digest({
        k: v for k, v in decision.items() if k != "decision_sha256"
    })
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    (OUTPUTS / "decision.json").write_bytes(stable_bytes(decision))
    write_manifest()
    return decision


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_S)
    args = parser.parse_args()
    decision = build_study(args.timeout)
    print(json.dumps({
        "study": decision["schema"],
        "decision_status": decision["decision_status"],
        "selected_design": decision["selected_design"],
        "engines": sorted({item["engine"] for item in decision["engine_evidence"]}),
        "record_count": len(decision["engine_evidence"]),
        "handoff_count": 2 * len(decision["coupling_chains"]),
        "decision_sha256": decision["decision_sha256"],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
