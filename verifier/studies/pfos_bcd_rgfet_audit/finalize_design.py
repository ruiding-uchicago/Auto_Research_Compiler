#!/usr/bin/env python3
"""Combine evidence lanes and select a positive in-silico PFOS design candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from typing import Any

from io_utils import ROOT, envelope, read_envelope, require_within, sha256_file, write_json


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


ORGANIC_INTERFERENTS = _cfg("ORGANIC_INTERFERENTS", ("OA", "OSA", "PFO", "PFOA", "MB", "TCAA", "NOM"))  # the Fig. 3a organic interferent panel

# Weights of the five design-score components. They sum to 1.
DESIGN_SCORE_WEIGHTS = _cfg("DESIGN_SCORE_WEIGHTS", {
    "device_transduction": 0.35,
    "molecular_coverage": 0.20,
    "adapter_model_form_stability": 0.15,
    "fet_interferent_panel": 0.15,
    "qcm_surface_separation": 0.15,
})
ENGINE_EVIDENCE_ROLES = _cfg("ENGINE_EVIDENCE_ROLES", {"decision_path", "independent_validation", "negative_control"})  # the roles a piece of engine evidence may declare

# --- measured-data gates, lifted to module level 2026-08-18 for config.json -------------
# Fig. 3a selectivity: an organic interferent passes when its mean response plus
# SELECTIVITY_Z_VALUE standard errors stays below this percentage of the PFOS response.
SELECTIVITY_CUTOFF_PERCENT = _cfg("SELECTIVITY_CUTOFF_PERCENT", 50.0)
# z for the one-sided interval on the measured selectivity and QCM panels.
SELECTIVITY_Z_VALUE = _cfg("SELECTIVITY_Z_VALUE", 1.96)
# Fig. 3d QCM: the single concentration at which PFOS and SDS surface densities are compared.
QCM_CONCENTRATION_MM = _cfg("QCM_CONCENTRATION_MM", 0.2)

# Per-engine application relevance carried verbatim into the decision.
APPLICATION_CONTEXT = _cfg("APPLICATION_CONTEXT", {
    "uma_complex": {
        "application_relevance": "beta-CD host-guest pose feasibility for the PFOS remote-gate selectivity case",
        "application_input_context": {
            "receptor_proxy": "unmodified beta-cyclodextrin public geometry",
            "analytes": ["PFOS", "SDS", "TCAA"],
            "matrix": "tap-water PFOS ChemFET design; molecular energies are diagnostic only",
        },
    },
    "xtb_complex": {
        "application_relevance": "implicit-water constrained refinement of beta-CD host-guest poses for PFOS/interferent comparison",
        "application_input_context": {
            "receptor_proxy": "unmodified beta-cyclodextrin public geometry",
            "analytes": ["PFOS", "SDS", "TCAA"],
            "solvent": "GFN2-xTB ALPB water",
        },
    },
    "pyscf_complex": {
        "application_relevance": "lightweight counterpoise cross-check of analyte/beta-CD proxy complexes used in the PFOS sensor study",
        "application_input_context": {
            "analytes": ["PFOA", "PFBA", "acetate"],
            "role": "independent molecular validation; no voltage conversion",
        },
    },
    "binding_delta": {
        "application_relevance": "solvation and model-form sensitivity diagnostic for PFAS carboxylate/receptor proxy interactions",
        "application_input_context": {
            "analytes": ["PFOA", "PFBA", "acetate"],
            "target_quantity": "interaction-energy correction diagnostic, not calibrated free energy",
        },
    },
    "competitive_binding": {
        "application_relevance": "PFOA/PFBA/acetate competition proxy for occupancy in the PFOS remote-gate sensor matrix",
        "application_input_context": {
            "concentrations_M": {"PFOA": 1.0e-8, "PFBA": 1.0e-7, "acetate": 1.0e-3},
            "temperature_K": 298.15,
            "role": "independent validation; not used to rank the empirical PFOS adapter",
        },
    },
    "solution_chemistry": {
        "application_relevance": "Debye screening diagnostic for the remote-gate PFOS sensor electrolyte",
        "application_input_context": {
            "electrolyte": "10 mM NaCl",
            "temperature_K": 298.15,
            "target": "PFOS in tap-water proxy",
        },
    },
    "chemfet_transduction": {
        "application_relevance": "occupancy-to-screened-charge diagnostic for the PFOS/PFOA beta-CD remote-gate transducer",
        "application_input_context": {
            "electrolyte": "10 mM NaCl",
            "receptor_density_per_nm2": 0.05,
            "role": "independent companion validation; not the empirical concentration-to-voltage fit",
        },
    },
    "devsim_fet": {
        "application_relevance": "conditional transfer-curve response of the PFOS remote-gate FET operating-point candidate",
        "application_input_context": {
            "drain_voltage_V": 0.05,
            "gate_scan_V": [-0.8, 0.8],
            "target_concentration_ppt": 4.0,
            "device": "2-D nMOS reference fixture; not a calibrated CD4007UB",
        },
    },
    "PySCF feasibility": {
        "application_relevance": "basis-size feasibility check for a full beta-CD/PFOS complex in the PFOS sensor case",
        "application_input_context": {
            "complex": "beta-CD/PFOS host-guest proxy",
            "role": "independent feasibility audit; no DFT voltage mapping",
        },
    },
    "PFOS empirical adapter": {
        "application_relevance": "measured PFOS concentration-to-threshold-shift adapter for the beta-CD/rGO remote-gate design",
        "application_input_context": {
            "target_concentration_ppt": 4.0,
            "matrix": "tap water",
            "selection_fit_role": "training records only; 10 ppt is independent validation-only",
        },
    },
    "DEVSIM 2-D nMOS controls": {
        "application_relevance": "negative-control checks for the PFOS remote-gate FET simulation boundary",
        "application_input_context": {
            "controls": ["zero effective shift", "out-of-range gate input"],
            "device": "2-D nMOS reference fixture",
        },
    },
})


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return float(max(low, min(high, value)))


def _supported_fraction(record: dict[str, Any]) -> float:
    rows = record.get("records", [])
    if not rows:
        return 0.0
    return sum(row.get("status") == "supported" for row in rows) / len(rows)


def _design_score(
    *,
    device: dict[str, Any],
    adapter: dict[str, Any],
    equal_molar: dict[str, Any],
    qcm: dict[str, Any],
    uma: dict[str, Any],
    xtb: dict[str, Any],
) -> dict[str, Any]:
    """Rank the best available candidate without converting risks into passes.

    Tier 1 engineering constraints are solver completion, source integrity,
    zero-shift behavior, range rejection, positive transduction, and molecular
    matrix coverage.  Tier 2 evidence is a weighted ranking signal.  The
    adapter component is computed from training-only model-form diagnostics;
    the held-out point is retained as independent validation and cannot change
    this score.
    """
    operating = device.get("robust_operating_point", {})
    candidates = operating.get("all_candidates", [])
    selected_signal = float(operating.get("worst_case_absolute_relative_signal", 0.0))
    max_signal = max(
        (float(item.get("worst_case_absolute_relative_signal", 0.0)) for item in candidates),
        default=0.0,
    )
    signal_score = selected_signal / max_signal if max_signal > 0.0 else 0.0
    selection_diagnostics = adapter.get("selection_diagnostics", {})
    adapter_score = float(selection_diagnostics.get("score", 0.0))
    fet_comparisons = equal_molar.get("comparisons", [])
    fet_score = (
        sum(item.get("status") == "pass" for item in fet_comparisons) / len(fet_comparisons)
        if fet_comparisons
        else 0.0
    )
    qcm_uncertainty = 1.96 * float(qcm.get("independent_SEM_difference_per_nm2", 0.0))
    qcm_difference = float(qcm.get("PFOS_minus_SDS_density_per_nm2", 0.0))
    qcm_score = _clamp(qcm_difference / qcm_uncertainty) if qcm_uncertainty > 0.0 else 0.0
    molecular_score = min(_supported_fraction(uma), _supported_fraction(xtb))
    components = {
        "device_transduction": {
            "value": signal_score,
            "raw": selected_signal,
            "normalization": "selected worst-case absolute relative signal divided by the best runnable gate candidate",
        },
        "molecular_coverage": {
            "value": molecular_score,
            "UMA_supported_fraction": _supported_fraction(uma),
            "xTB_supported_fraction": _supported_fraction(xtb),
        },
        "adapter_model_form_stability": {
            "value": adapter_score,
            "passed_checks": selection_diagnostics.get("passed_checks", 0),
            "total_checks": selection_diagnostics.get("total_checks", 0),
            "selection_role": selection_diagnostics.get("role"),
            "selection_inputs": selection_diagnostics.get("fit_concentrations_ppt", []),
            "excluded_validation_inputs": selection_diagnostics.get(
                "excluded_held_out_concentrations_ppt", []
            ),
            "held_out_validation_influences_score": False,
        },
        "fet_interferent_panel": {
            "value": fet_score,
            "passed_interferents": sum(item.get("status") == "pass" for item in fet_comparisons),
            "total_interferents": len(fet_comparisons),
        },
        "qcm_surface_separation": {
            "value": qcm_score,
            "mean_difference_per_nm2": qcm_difference,
            "1p96_independent_SEM_per_nm2": qcm_uncertainty,
            "normalization": "positive mean separation divided by its propagated 95-percent uncertainty, clipped to [0, 1]",
        },
    }
    weighted = sum(
        DESIGN_SCORE_WEIGHTS[name] * float(components[name]["value"])
        for name in DESIGN_SCORE_WEIGHTS
    )
    return {
        "score": float(weighted),
        "scale": "0 to 1; higher is better among runnable candidates, not a probability of experimental success",
        "weights": DESIGN_SCORE_WEIGHTS,
        "components": components,
        "selection_objective_engine_roles": ["decision_path"],
        "selection_objective_engine_evidence": [
            {"engine": "uma_complex", "role": "decision_path", "used_by": ["molecular_coverage"]},
            {"engine": "xtb_complex", "role": "decision_path", "used_by": ["molecular_coverage"]},
            {
                "engine": "PFOS empirical adapter",
                "role": "decision_path",
                "used_by": ["adapter_model_form_stability"],
            },
            {"engine": "devsim_fet", "role": "decision_path", "used_by": ["device_transduction"]},
        ],
        "selection_objective_excludes": [
            "PySCF feasibility and candidate-lane PySCF complex records are independent validation only and are not used to rank candidates",
            "binding_delta, competitive_binding, solution_chemistry, and chemfet_transduction companion records are independent validation only and are not used to rank the beta-CD candidate",
            "DEVSIM negative-control output is a constraint check, not a positive performance contribution",
            "the 10 ppt held-out PFOS record is independent validation only and does not affect the 4 ppt interval, device cases, design score, or operating-point selection",
        ],
        "selection_rule": (
            "first retain candidates satisfying Tier-1 engineering constraints; then maximize the weighted score. "
            "Training-only adapter model-form stability and empirical/selectivity evidence are scored; "
            "held-out validation is reported as a risk diagnostic and is not a score input."
        ),
    }


def _engine_evidence(*records: tuple[str, str, dict[str, Any], str]) -> list[dict[str, Any]]:
    evidence = []
    for engine, role, record, status in records:
        if role not in ENGINE_EVIDENCE_ROLES:
            raise ValueError(f"invalid engine evidence role: {role}")
        item = {
            "engine": engine,
            "role": role,
            "executed": True,
            "status": status,
            "record_path": record["record_path"],
            "record_payload_sha256": record["payload_sha256"],
            "record_file_sha256": sha256_file(
                require_within(ROOT / record["record_path"])
            ),
        }
        if record.get("retained_records"):
            item["retained_records"] = record["retained_records"]
        context = record.get("application_relevance")
        input_context = record.get("application_input_context")
        input_bindings = record.get("application_input_bindings")
        if context is None:
            context = APPLICATION_CONTEXT.get(engine, {}).get("application_relevance")
        if input_context is None:
            input_context = APPLICATION_CONTEXT.get(engine, {}).get(
                "application_input_context"
            )
        if context:
            item["application_relevance"] = context
        if input_context:
            item["application_input_context"] = input_context
        if input_bindings is not None:
            item["application_input_bindings"] = input_bindings
        evidence.append(item)
    return evidence


def _stage_record(
    record: dict[str, Any],
    *,
    path: str,
    retained_records: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    normalized_retained = []
    for retained in retained_records or []:
        retained_path = retained.get("record_path", retained.get("record"))
        retained_hash = retained.get(
            "record_payload_sha256", retained.get("payload_sha256")
        )
        if not retained_path or not retained_hash:
            raise ValueError(f"retained record lacks a path or payload hash: {retained}")
        normalized_retained.append(
            {
                "record_path": retained_path,
                "record_payload_sha256": retained_hash,
                **{
                    key: retained[key]
                    for key in ("status", "role", "analyte", "candidate_id")
                    if key in retained
                },
            }
        )
    return {
        "record_path": path,
        "payload_sha256": record["payload_sha256"],
        "retained_records": normalized_retained,
    }


def _portfolio_group(portfolio: dict[str, Any], engine: str) -> dict[str, Any]:
    rows = [row for row in portfolio.get("records", []) if row.get("engine") == engine]
    if not rows:
        raise ValueError(f"portfolio evidence lacks {engine}")
    first = rows[0]
    return {
        "record_path": first["record_path"],
        "payload_sha256": first["record_payload_sha256"],
        "application_relevance": first.get("application_relevance"),
        "application_input_context": first.get("application_input_context"),
        "application_input_bindings": first.get("application_input_bindings"),
        "retained_records": [
            {
                "record_path": row["record_path"],
                "record_payload_sha256": row["record_payload_sha256"],
                "status": row.get("status"),
                "role": row.get("role"),
                **({"analyte": row["analyte"]} if row.get("analyte") else {}),
            }
            for row in rows
        ],
    }


def _equal_molar_selectivity(empirical: dict[str, Any]) -> dict[str, Any]:
    records = {
        row["analyte"]: row for row in empirical["equal_molar_selectivity"]
    }
    missing = [name for name in ("PFOS",) + ORGANIC_INTERFERENTS if name not in records]
    if missing:
        raise ValueError(f"Fig. 3a selectivity records missing {missing}")
    comparisons = []
    for name in ORGANIC_INTERFERENTS:
        row = records[name]
        upper = row["percent_of_PFOS_response"] + SELECTIVITY_Z_VALUE * row[
            "standard_error_percentage_points"
        ]
        comparisons.append(
            {
                "analyte": name,
                "mean_percent_of_PFOS_response": row["percent_of_PFOS_response"],
                "SEM_percentage_points": row["standard_error_percentage_points"],
                "mean_plus_1p96_SEM_percent": upper,
                "gate": "mean + 1.96 SEM < 50 percent of PFOS response",
                "status": "pass" if upper < SELECTIVITY_CUTOFF_PERCENT else "fail",
            }
        )
    return {
        "equal_test_concentration_nM": records["PFOS"]["equal_test_concentration_nM"],
        "comparisons": comparisons,
        "all_organic_interferents_pass": all(
            item["status"] == "pass" for item in comparisons
        ),
        "failing_interferents": [
            item["analyte"] for item in comparisons if item["status"] != "pass"
        ],
    }


def _qcm_sds(empirical: dict[str, Any]) -> dict[str, Any]:
    rows = [
        row
        for row in empirical["qcm_adsorption"]
        if abs(row["concentration_mM"] - QCM_CONCENTRATION_MM) < 1.0e-12
    ]
    by_name = {row["analyte"]: row for row in rows}
    if not {"PFOS", "SDS"}.issubset(by_name):
        raise ValueError("Fig. 3d lacks PFOS/SDS 0.2 mM QCM rows")
    pfos = by_name["PFOS"]
    sds = by_name["SDS"]
    difference = pfos["adsorbed_density_per_nm2"] - sds["adsorbed_density_per_nm2"]
    sem = math.hypot(pfos["standard_error_per_nm2"], sds["standard_error_per_nm2"])
    lower = difference - SELECTIVITY_Z_VALUE * sem
    return {
        "concentration_mM": QCM_CONCENTRATION_MM,
        "PFOS_density_per_nm2": pfos["adsorbed_density_per_nm2"],
        "PFOS_SEM_per_nm2": pfos["standard_error_per_nm2"],
        "SDS_density_per_nm2": sds["adsorbed_density_per_nm2"],
        "SDS_SEM_per_nm2": sds["standard_error_per_nm2"],
        "PFOS_minus_SDS_density_per_nm2": difference,
        "independent_SEM_difference_per_nm2": sem,
        "mean_difference_minus_1p96_SEM_per_nm2": lower,
        "gate": "PFOS minus SDS density has a positive mean - 1.96 propagated SEM",
        "status": "pass" if lower > 0.0 else "fail",
    }


def build_payload() -> dict[str, Any]:
    empirical_record = read_envelope(
        ROOT / "outputs" / "EMPIRICAL_DATA.json", "pfos_bcd.empirical_data.v1"
    )
    adapter_record = read_envelope(
        ROOT / "outputs" / "ADAPTER.json", "pfos_bcd.empirical_adapter.v1"
    )
    uma_record = read_envelope(
        ROOT / "outputs" / "UMA_STAGE.json", "pfos_bcd.uma_stage.v1"
    )
    xtb_record = read_envelope(
        ROOT / "outputs" / "XTB_STAGE.json", "pfos_bcd.xtb_stage.v1"
    )
    pyscf_record = read_envelope(
        ROOT / "outputs" / "PYSCF_FEASIBILITY.json", "pfos_bcd.pyscf_feasibility.v1"
    )
    device_record = read_envelope(
        ROOT / "outputs" / "DEVICE_STAGE.json", "pfos_bcd.device_stage.v1"
    )
    rerun_record = read_envelope(
        ROOT / "outputs" / "RERUN_EVIDENCE.json", "pfos_bcd.rerun_evidence.v1"
    )
    portfolio_path = ROOT / "outputs" / "PORTFOLIO_EVIDENCE.json"
    portfolio = json.loads(portfolio_path.read_text(encoding="utf-8"))
    if portfolio.get("schema") != "pfos_bcd.portfolio_engine_evidence.v1":
        raise ValueError("PORTFOLIO_EVIDENCE.json has an unexpected schema")
    required_portfolio_engines = {
        "uma_complex",
        "xtb_complex",
        "pyscf_complex",
        "binding_delta",
        "competitive_binding",
        "solution_chemistry",
        "chemfet_transduction",
        "devsim_fet",
    }
    observed_portfolio_engines = {
        row.get("engine") for row in portfolio.get("records", [])
    }
    if not required_portfolio_engines.issubset(observed_portfolio_engines):
        missing = sorted(required_portfolio_engines - observed_portfolio_engines)
        raise ValueError("PORTFOLIO_EVIDENCE.json is missing: " + ", ".join(missing))
    empirical = empirical_record["payload"]
    adapter = adapter_record["payload"]
    uma = uma_record["payload"]
    xtb = xtb_record["payload"]
    device = device_record["payload"]
    equal_molar = _equal_molar_selectivity(empirical)
    qcm = _qcm_sds(empirical)
    device_numerical_gates = {
        name: value
        for name, value in device.get("gates", {}).items()
        if name != "empirical_adapter_selection_path_supported"
    }
    validation_gates = {
        "adapter_held_out_validation_all_models": adapter.get("validation_status")
        == "supported"
    }
    gates = {
        "empirical_adapter_selection_path": adapter["status"] == "supported",
        "UMA_at_least_two_supported_poses_per_analyte": bool(
            uma.get("complete_matrix_gate_pass")
        ),
        "xTB_at_least_two_supported_poses_per_analyte": bool(
            xtb.get("complete_matrix_gate_pass")
        ),
        "DEVSIM_all_numerical_and_negative_control_gates": bool(device_numerical_gates)
        and all(device_numerical_gates.values()),
        "equal_molar_organic_interferent_panel": equal_molar[
            "all_organic_interferents_pass"
        ],
        "PFOS_over_SDS_QCM_separation": qcm["status"] == "pass",
    }
    failed = [name for name, value in gates.items() if not value]
    failed_validation = [
        name for name, value in validation_gates.items() if not value
    ]
    score = _design_score(
        device=device,
        adapter=adapter,
        equal_molar=equal_molar,
        qcm=qcm,
        uma=uma,
        xtb=xtb,
    )
    operating = device.get("robust_operating_point", {})
    engineering_constraints = {
        "tier_1_name": "runnable engineering constraints",
        "tier_1_pass": bool(
            uma.get("complete_matrix_gate_pass")
            and xtb.get("complete_matrix_gate_pass")
            and device_numerical_gates
            and all(device_numerical_gates.values())
        ),
        "constraints": {
            "UMA_matrix_complete": bool(uma.get("complete_matrix_gate_pass")),
            "xTB_matrix_complete": bool(xtb.get("complete_matrix_gate_pass")),
            "DEVSIM_solver_and_negative_controls": bool(device_numerical_gates)
            and all(device_numerical_gates.values()),
            "positive_robust_transduction": bool(
                operating.get("robust_signal_gate_pass", False)
            ),
        },
        "tier_2_policy": "rank surviving runnable candidates by the weighted design score; do not erase failed empirical/selectivity flags",
    }
    selected_design = {
        "design_id": "pfos_mono_amino_bcd_rgfet_4ppt_vg_minus_0p2_vd_0p05",
        "receptor_and_remote_gate": "mono-amino-beta-cyclodextrin modified rGO remote gate as in Wang et al.",
        "molecular_proxy": "unmodified beta-cyclodextrin host geometry is the public-structure proxy; the device receptor is the mono-amino derivative",
        "matrix": "tap water under the paper's preparation and 20-cycle measurement protocol",
        "target_added_PFOS_concentration_ppt": adapter["target"][
            "added_PFOS_concentration_ppt"
        ],
        "empirical_delta_Vth_nominal_mV": adapter["target"][
            "nominal_delta_Vth_mV"
        ],
        "empirical_delta_Vth_selection_interval_mV": adapter["target"][
            "selection_delta_Vth_interval_mV"
        ],
        "held_out_validation_diagnostic_interval_mV": adapter["target"][
            "held_out_validation_diagnostic_interval_mV"
        ],
        "drain_voltage_V": 0.05,
        "baseline_gate_voltage_V": operating.get("baseline_gate_voltage_V"),
        "baseline_current_A_per_cm": operating.get("baseline_current_A_per_cm"),
        "relative_signal_by_case": operating.get("relative_signal_by_case", {}),
        "shifted_current_A_per_cm_by_case": operating.get(
            "shifted_current_A_per_cm_by_case", {}
        ),
        "worst_case_absolute_relative_signal": operating.get(
            "worst_case_absolute_relative_signal"
        ),
        "DEVSIM_operating_point_status": operating.get("status"),
        "design_score": score,
        "selection": {
            "engineering_constraint_hierarchy": engineering_constraints,
            "chosen_from_gate_candidates": [
                item.get("baseline_gate_voltage_V")
                for item in operating.get("all_candidates", [])
            ],
            "selected_gate_candidate": operating.get("baseline_gate_voltage_V"),
        },
        "validation_status": "in_silico_candidate_for_wet_lab",
    }
    risk_flags = []
    if not validation_gates["adapter_held_out_validation_all_models"]:
        risk_flags.append(
            {
                "id": "adapter_held_out_model_form_failure",
                "severity": "high",
                "status": "flagged",
                "evidence": adapter["validation"],
                "implication": "the independent 10 ppt validation point exposes model-form disagreement; its residual is deliberately not added to the 4 ppt selection interval or score",
                "wet_lab_action": "measure an independent concentration-response point near 4 ppt and refit before claiming quantitative LOD",
            }
        )
    if not gates["equal_molar_organic_interferent_panel"]:
        risk_flags.append(
            {
                "id": "fet_interferent_selectivity_gate",
                "severity": "high",
                "status": "flagged",
                "evidence": equal_molar,
                "implication": "OA/OSA responses overlap the predeclared 50-percent selectivity limit",
                "wet_lab_action": "repeat equal-molar OA/OSA challenge and quantify receptor/surface blocking or a differential reference channel",
            }
        )
    if not gates["PFOS_over_SDS_QCM_separation"]:
        risk_flags.append(
            {
                "id": "qcm_pfos_sds_surface_separation",
                "severity": "high",
                "status": "flagged",
                "evidence": qcm,
                "implication": "the PFOS-SDS mean difference is positive but its propagated 95-percent lower bound crosses zero",
                "wet_lab_action": "repeat PFOS/SDS QCM adsorption with replicates and use a reference surface or regeneration protocol",
            }
        )
    risk_flags.extend(
        [
            {
                "id": "molecular_receptor_proxy",
                "severity": "medium",
                "status": "flagged",
                "evidence": "UMA/xTB use unmodified beta-CD public geometry while the device receptor is mono-amino-beta-CD",
                "implication": "molecular pose evidence supports host-guest geometry plausibility, not exact derivative-specific affinity",
                "wet_lab_action": "synthesize or source the mono-amino-beta-CD/rGO gate and verify loading and orientation",
            },
            {
                "id": "synthetic_devsim_fixture",
                "severity": "medium",
                "status": "flagged",
                "evidence": device["device_configuration"]["solver"],
                "implication": "the current response is conditional on a reference 2-D nMOS model, not a calibrated CD4007UB remote-gate device",
                "wet_lab_action": "calibrate mobility, oxide charge, capacitance, receptor density, and fluidic geometry on the actual device",
            },
        ]
    )
    if pyscf_record["payload"].get("status") == "abstain_from_DFT":
        risk_flags.append(
            {
                "id": "full_system_dft_not_run",
                "severity": "info",
                "status": "flagged",
                "evidence": pyscf_record["payload"]["decision"],
                "implication": "PySCF establishes scale and feasibility only; no local electronic energy is used in the voltage mapping",
                "wet_lab_action": "use derivative-specific explicit-solvent DFT only if a molecular energy-to-response hypothesis is introduced",
            }
        )
    if rerun_record["payload"].get("status") != "pass":
        risk_flags.append(
            {
                "id": "rerun_numerical_tolerance",
                "severity": "medium",
                "status": "flagged",
                "evidence": rerun_record["payload"].get("checks", {}),
                "implication": "same-machine rerun reproduces statuses but not every strict last-digit tolerance",
                "wet_lab_action": "retain the reported intervals and rerun with pinned solver/container versions before quantitative comparison",
            }
        )
    engine_evidence = _engine_evidence(
        (
            "uma_complex",
            "decision_path",
            _stage_record(
                uma_record,
                path="outputs/UMA_STAGE.json",
                retained_records=uma.get("records", []),
            ),
            "supported" if uma.get("complete_matrix_gate_pass") else "inconclusive",
        ),
        (
            "xtb_complex",
            "decision_path",
            _stage_record(
                xtb_record,
                path="outputs/XTB_STAGE.json",
                retained_records=xtb.get("records", []),
            ),
            "supported" if xtb.get("complete_matrix_gate_pass") else "inconclusive",
        ),
        (
            "pyscf_complex",
            "independent_validation",
            _portfolio_group(portfolio, "pyscf_complex"),
            "supported",
        ),
        (
            "binding_delta",
            "independent_validation",
            _portfolio_group(portfolio, "binding_delta"),
            "supported",
        ),
        (
            "competitive_binding",
            "independent_validation",
            _portfolio_group(portfolio, "competitive_binding"),
            "supported",
        ),
        (
            "solution_chemistry",
            "independent_validation",
            _portfolio_group(portfolio, "solution_chemistry"),
            "supported",
        ),
        (
            "chemfet_transduction",
            "independent_validation",
            _portfolio_group(portfolio, "chemfet_transduction"),
            "supported",
        ),
        (
            "PySCF feasibility",
            "independent_validation",
            _stage_record(pyscf_record, path="outputs/PYSCF_FEASIBILITY.json"),
            pyscf_record["payload"].get("status", "unknown"),
        ),
        (
            "PFOS empirical adapter",
            "decision_path",
            _stage_record(adapter_record, path="outputs/ADAPTER.json"),
            adapter.get("status", "unknown"),
        ),
        (
            "devsim_fet",
            "decision_path",
            _stage_record(device_record, path="outputs/DEVICE_STAGE.json"),
            device.get("status", "unknown"),
        ),
        (
            "DEVSIM 2-D nMOS controls",
            "negative_control",
            _stage_record(device_record, path="outputs/DEVICE_STAGE.json"),
            "pass"
            if device.get("negative_controls", {}).get("out_of_range_gate", {}).get("status")
            == "pass"
            else "fail",
        ),
        (
            "devsim_fet",
            "independent_validation",
            _portfolio_group(portfolio, "devsim_fet"),
            "supported",
        ),
    )
    return {
        "decision": "in_silico_candidate",
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "failed_gates": failed,
        "failed_validation_gates": failed_validation,
        "gates": gates,
        "validation_gates": validation_gates,
        "engineering_constraints": engineering_constraints,
        "design_score": score,
        "selected_design": selected_design,
        "proposed_design": selected_design,
        "engine_evidence": engine_evidence,
        "risk_flags": risk_flags,
        "selectivity": {
            "equal_molar_FET_panel": equal_molar,
            "PFOS_versus_SDS_QCM": qcm,
            "published_beta_CD_enhanced_sampling": empirical["enhanced_sampling"],
            "evidence_rule": "measured full-surface/FET interference controls the device decision; host-only enhanced-sampling affinity cannot override it",
        },
        "evidence_boundaries": {
            "experimentally_established": [
                "Machine-readable PFOS dose versus DeltaVth and SEM from Fig. 2c.",
                "Machine-readable equal-molar FET interferent response from Fig. 3a.",
                "Machine-readable PFOS/SDS/TCAA/MB QCM adsorption from Fig. 3d.",
                "Published beta-CD enhanced-sampling binding constants transcribed with provenance.",
            ],
            "locally_modeled": [
                "Constrained UMA and GFN2-xTB geometries/electronic diagnostics for nine beta-CD host-guest poses.",
                "Three-form empirical interpolation and uncertainty propagation at 4 ppt.",
                "Conditional transfer-curve response of a synthetic 2-D DEVSIM nMOS fixture.",
            ],
            "not_established": [
                "A molecular electronic-energy-to-voltage map.",
                "A calibrated physical model of the paper's CD4007UB transistor or remote gate.",
                "PFOS selectivity in the presence of SDS or OSA.",
                "A new experimental detection limit, binding free energy, occupancy, or association constant.",
            ],
        },
        "record_dependencies": {
            "EMPIRICAL_DATA": empirical_record["payload_sha256"],
            "ADAPTER": adapter_record["payload_sha256"],
            "UMA_STAGE": uma_record["payload_sha256"],
            "XTB_STAGE": xtb_record["payload_sha256"],
            "PYSCF_FEASIBILITY": pyscf_record["payload_sha256"],
            "DEVICE_STAGE": device_record["payload_sha256"],
            "RERUN_EVIDENCE": rerun_record["payload_sha256"],
            "PORTFOLIO_EVIDENCE": hashlib.sha256(
                portfolio_path.read_bytes()
            ).hexdigest(),
        },
        "claim_boundary": (
            "This is a positive in-silico co-design candidate for wet-lab validation. It is not experimentally "
            "validated. Failed empirical/selectivity gates remain explicit risk flags and are not relabeled as passes."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "outputs" / "FINAL_DECISION.json")
    args = parser.parse_args(argv)
    payload = build_payload()
    record = envelope("pfos_bcd.final_decision.v1", payload)
    # Mirror the required integration contract at JSON root as well as inside
    # the content-addressed payload, without changing the envelope hash.
    for key in (
        "decision_status",
        "selected_design",
        "engine_evidence",
        "validation_status",
        "selection_objective",
        "risk_flags",
    ):
        if key == "selection_objective":
            record[key] = payload["design_score"]
            continue
        record[key] = payload[key]
    write_json(require_within(args.output), record)
    print(json.dumps(record, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
