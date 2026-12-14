#!/usr/bin/env python3
"""Build study-owned candidate-lane records for the ChemFET evidence portfolio.

The PFOS/beta-CD study has its own empirical molecular and device stages.  This
small companion chain exercises the reusable candidate-lane interfaces on a
content-addressed PFAS geometry set that was already run and verified in the
lane.  Its records are retained as independent validation evidence; they are
not silently substituted for the beta-CD selection objective.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
LANE = ROOT.parents[1]
SOURCE_RUN = LANE / "runs" / "p1_pfas_screen_20260811"
EVIDENCE_ROOT = ROOT / "outputs" / "engine_evidence"

sys.path.insert(0, str(LANE / "src"))

from adapters import HandoffError, prepare_handoff  # noqa: E402
from contract import stable_bytes, verify  # noqa: E402
from lane import run_one  # noqa: E402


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


ANALYTES = _cfg("COMPANION_ANALYTES", {0: "PFOA", 1: "PFBA", 2: "acetate"})  # the three companion analytes scored against the beta-CD host
RECEPTOR_CODE = _cfg("COMPANION_RECEPTOR_CODE", 0)  # receptor index in the shared companion library
POSE_CODE = _cfg("COMPANION_POSE_CODE", 0)  # pose index in the shared companion library

# --- companion-chain inputs, lifted to module level 2026-08-18 for config.json ----------
# This file re-runs the reusable candidate-lane engines on the retained beta-CD companion
# complexes. These are that chain's inputs; the study's OWN UMA/xTB/DEVSIM stages are
# configured in workers/uma_stage.py, workers/xtb_stage.py and run_device.py.
XTB_PARAMS = _cfg("COMPANION_XTB_PARAMS", {"fmax_eV_per_A": 0.08, "max_steps": 240})
# Deliberately light, but a real CP-HF cross-check on the small companion complexes.
PYSCF_PARAMS = _cfg("COMPANION_PYSCF_PARAMS", {"functional_code": 0, "basis_code": 0, "grid_level": 1})
# The caller-declared model discrepancy added on top of the measured pose and basis widths.
DECLARED_MODEL_DISCREPANCY_EV = _cfg("COMPANION_DECLARED_MODEL_DISCREPANCY_EV", 0.20)
# The assay matrix for the competitive_binding leg.
COMPETITIVE_MATRIX = _cfg("COMPANION_COMPETITIVE_MATRIX", {
    "pfoa_concentration_M": 1.0e-8,
    "pfba_concentration_M": 1.0e-7,
    "acetate_concentration_M": 1.0e-3,
    "temperature_K": 298.15,
    "common_non_electronic_correction_eV": 0.35,
    "common_correction_half_width_eV": 0.35,
    "differential_correction_half_width_eV": 0.15,
})
# The supporting electrolyte for the companion chain, 10 mM NaCl.
SOLUTION_PARAMS = _cfg("COMPANION_SOLUTION_PARAMS", {"concentration_mol_per_L": 0.01,
                             "temperature_K": 298.15, "salt_code": 0})
# Receptor layer and interface for the companion chemfet_transduction leg.
TRANSDUCTION_CONSTANTS = _cfg("COMPANION_TRANSDUCTION_CONSTANTS", {
    "receptor_density_per_nm2": 0.05,
    "effective_bound_charge_e": -1.0,
    "charge_centroid_distance_nm": 1.0,
    "interfacial_capacitance_F_per_m2": 0.2,
    "declared_transduction_relative_half_width": 0.5,
})
# The devsim_fet sweep for the companion chain.
FET_CONSTANTS = _cfg("COMPANION_FET_CONSTANTS", {
    "drain_voltage_V": 0.05,
    "gate_sweep_min_V": -0.8,
    "gate_sweep_max_V": 0.8,
    "gate_point_count": 5,
    "current_floor_A_per_cm": 1.0e-6,
})
# Per-engine wall-clock ceilings for the companion chain, seconds.
TIMEOUTS_S = _cfg("COMPANION_TIMEOUTS_S", {"xtb_complex": 300.0, "pyscf_complex": 900.0,
                        "binding_delta": 120.0, "competitive_binding": 120.0,
                        "solution_chemistry": 120.0, "chemfet_transduction": 120.0,
                        "devsim_fet": 300.0})
# The attestations every typed handoff in the companion chain carries.
HANDOFF_CONTEXT = _cfg("COMPANION_HANDOFF_CONTEXT", {
    "attestations": [
        "same geometry",
        "same fragments",
        "same charge and spin",
        "same solvent model",
        "same receptor",
        "declared analyte identity",
        "same free-energy correction protocol",
        "same solution composition",
        "same receptor surface",
        "same electrolyte",
        "same temperature",
        "same charge convention",
        "same device",
        "same drain bias",
        "same effective gate-shift convention",
    ]
})


def application_metadata(
    engine: str,
    analyte: str | None,
    candidate_record: dict[str, Any],
) -> dict[str, Any]:
    """Attach study meaning and the exact candidate request bindings."""
    common = {
        "study": "PFOS beta-CD/rGO remote-gate FET co-design",
        "receptor": "beta-CD host-guest proxy for a mono-amino-beta-CD/rGO remote gate",
        "matrix": "tap-water PFOS sensor case",
    }
    contexts = {
        "uma_complex": (
            "host-guest pose feasibility for PFOS/interferent selectivity",
            {"role": "independent_validation", "quantity": "molecular pose/electronic diagnostic"},
        ),
        "xtb_complex": (
            "implicit-water constrained host-guest refinement for PFOS/interferent selectivity",
            {"role": "independent_validation", "solvent": "GFN2-xTB ALPB water"},
        ),
        "pyscf_complex": (
            "lightweight counterpoise cross-check for the PFAS/receptor proxy",
            {"role": "independent_validation", "quantity": "gas-phase interaction diagnostic"},
        ),
        "binding_delta": (
            "solvation/model-form sensitivity of PFAS carboxylate/receptor proxy interactions",
            {"role": "independent_validation", "quantity": "interaction correction diagnostic"},
        ),
        "competitive_binding": (
            "PFOA/PFBA/acetate competition proxy for sensor occupancy",
            {
                "role": "independent_validation",
                "concentrations_M": {"PFOA": 1.0e-8, "PFBA": 1.0e-7, "acetate": 1.0e-3},
                "temperature_K": 298.15,
            },
        ),
        "solution_chemistry": (
            "Debye screening diagnostic for the remote-gate electrolyte",
            {"role": "independent_validation", "electrolyte": "10 mM NaCl", "temperature_K": 298.15},
        ),
        "chemfet_transduction": (
            "occupancy-to-screened-charge diagnostic for the PFAS remote-gate transducer",
            {"role": "independent_validation", "electrolyte": "10 mM NaCl", "receptor_density_per_nm2": 0.05},
        ),
        "devsim_fet": (
            "companion transfer-curve response for the PFAS remote-gate FET",
            {"role": "independent_validation", "drain_voltage_V": 0.05, "device": "2-D nMOS reference fixture"},
        ),
    }
    relevance, input_context = contexts[engine]
    input_context = {**common, **input_context}
    if analyte:
        input_context["analyte"] = analyte
    supplied = (candidate_record.get("request") or {}).get("supplied")
    if not isinstance(supplied, dict):
        raise RuntimeError(
            f"{engine} candidate record lacks request.supplied bindings"
        )
    return {
        "application_relevance": relevance,
        "application_input_context": input_context,
        "application_input_bindings": supplied,
    }


def read_candidate_record(path: Path) -> dict[str, Any]:
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"candidate record is unreadable: {path}") from exc
    if not verify(record):
        raise RuntimeError(f"candidate record failed hash verification: {path}")
    return record


def candidate_record_for_row(row: dict[str, Any]) -> dict[str, Any]:
    return read_candidate_record(ROOT / row["record_path"])


def write_record(path: Path, record: dict[str, Any]) -> Path:
    if not verify(record):
        raise RuntimeError(f"candidate-lane record failed hash verification: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(stable_bytes(record))
    return path


def digest_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def observable(record: dict[str, Any], name: str) -> float:
    values = [record.get("observable", {})]
    values.extend(record.get("secondary_observables", []))
    matches = [item for item in values if item.get("name") == name]
    if len(matches) != 1 or matches[0].get("value") is None:
        raise RuntimeError(f"{record.get('engine', {}).get('id')} lacks {name}")
    return float(matches[0]["value"])


def source_records() -> dict[int, dict[str, dict[str, Any]]]:
    if not SOURCE_RUN.is_dir():
        raise RuntimeError(f"verified source run is missing: {SOURCE_RUN}")
    found: dict[int, dict[str, dict[str, Any]]] = {code: {} for code in ANALYTES}
    for path in sorted(SOURCE_RUN.glob("*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not verify(record) or record.get("verdict") != "supported":
            continue
        engine = (record.get("engine") or {}).get("id")
        if engine not in {"uma_complex", "xtb_complex"}:
            continue
        params = (record.get("request") or {}).get("params") or {}
        construction = {}
        artifacts = (record.get("request") or {}).get("artifacts") or []
        if artifacts and isinstance(artifacts[0], dict):
            construction = (artifacts[0].get("content") or {}).get("construction") or {}
        receptor = int(round(float(params.get("receptor_code", construction.get("receptor_code", -1)))))
        analyte = int(round(float(params.get("analyte_code", construction.get("analyte_code", -1)))))
        pose = int(round(float(params.get("pose_code", construction.get("pose_code", -1)))))
        if receptor == RECEPTOR_CODE and pose == POSE_CODE and analyte in ANALYTES:
            found[analyte][engine] = {"record": record, "path": path}
    missing = [
        f"{ANALYTES[code]}:{engine}"
        for code in ANALYTES
        for engine in ("uma_complex", "xtb_complex")
        if engine not in found[code]
    ]
    if missing:
        raise RuntimeError("verified source records missing: " + ", ".join(missing))
    return found


def copy_source_records(sources: dict[int, dict[str, dict[str, Any]]]) -> list[dict[str, Any]]:
    rows = []
    destination = EVIDENCE_ROOT / "source_records"
    destination.mkdir(parents=True, exist_ok=True)
    for code, engine_rows in sources.items():
        for engine, item in engine_rows.items():
            if engine != "uma_complex":
                continue
            source_path = item["path"]
            target = destination / f"{engine}__{ANALYTES[code].lower()}__r0_p0.json"
            shutil.copyfile(source_path, target)
            copied = json.loads(target.read_text(encoding="utf-8"))
            if not verify(copied):
                raise RuntimeError(f"copied source record failed hash verification: {target}")
            rows.append({
                "engine": engine,
                "analyte": ANALYTES[code],
                "role": "independent_validation",
                "record_path": str(target.relative_to(ROOT)),
                "record_payload_sha256": copied["result_sha256"],
                "copied_file_sha256": digest_file(target),
                "source_lane_record": str(source_path.relative_to(LANE)),
                "source_lane_record_sha256": item["record"]["result_sha256"],
                "status": copied["verdict"],
            })
    return rows


def handoff(source: dict[str, Any], source_observable: str, target: str,
            parameter: str, target_params: dict[str, Any]) -> dict[str, Any]:
    try:
        return prepare_handoff(
            source,
            source_observable,
            target,
            parameter,
            context=HANDOFF_CONTEXT,
            target_params=target_params,
        )
    except HandoffError as exc:
        raise RuntimeError(
            f"typed handoff {source.get('engine', {}).get('id')} -> {target}.{parameter} failed: {exc}"
        ) from exc


def run_portfolio() -> list[dict[str, Any]]:
    sources = source_records()
    rows = copy_source_records(sources)
    records: dict[str, dict[str, Any]] = {}

    # Reuse the verified geometry source records, but run the lightweight PySCF
    # counterpoise and every downstream bridge in this study's own evidence tree.
    for code, label in ANALYTES.items():
        # Older retained xTB records are useful provenance snapshots, but their
        # semantic payload predates the current handoff registry. Re-execute the
        # current xTB worker on the same retained UMA geometry before any typed
        # downstream handoff.
        uma_source = sources[code]["uma_complex"]["record"]
        xtb = run_one(
            "xtb_complex",
            dict(XTB_PARAMS),
            timeout=TIMEOUTS_S["xtb_complex"],
            artifacts=uma_source.get("artifacts", []),
        )
        if xtb.get("verdict") != "supported":
            raise RuntimeError(f"xTB {label} candidate did not support: {xtb.get('verdict')}")
        xtb_path = write_record(
            EVIDENCE_ROOT / f"xtb_complex__{label.lower()}__r0_p0.json", xtb
        )
        sources[code]["xtb_complex"] = {"record": xtb, "path": xtb_path}
        rows.append({
            "engine": "xtb_complex",
            "analyte": label,
            "role": "independent_validation",
            "record_path": str(xtb_path.relative_to(ROOT)),
            "record_payload_sha256": xtb["result_sha256"],
            "copied_file_sha256": digest_file(xtb_path),
            "source_uma_record": str(
                sources[code]["uma_complex"]["path"].relative_to(LANE)
            ),
            "source_uma_record_sha256": uma_source["result_sha256"],
            "status": xtb["verdict"],
        })
        dft = run_one(
            "pyscf_complex",
            # This is a deliberately light, real CP-HF cross-check on the
            # small companion complexes; the beta-CD full-system feasibility
            # gate remains separately recorded as abstain_from_DFT.
            dict(PYSCF_PARAMS),
            timeout=TIMEOUTS_S["pyscf_complex"],
            artifacts=xtb.get("artifacts", []),
        )
        if dft.get("verdict") != "supported":
            raise RuntimeError(f"PySCF {label} candidate did not support: {dft.get('verdict')}")
        dft_path = write_record(
            EVIDENCE_ROOT / f"pyscf_complex__{label.lower()}__r0_p0.json", dft
        )
        rows.append({
            "engine": "pyscf_complex",
            "analyte": label,
            "role": "independent_validation",
            "record_path": str(dft_path.relative_to(ROOT)),
            "record_payload_sha256": dft["result_sha256"],
            "copied_file_sha256": digest_file(dft_path),
            "status": dft["verdict"],
        })

        xtb_params = {
            "xtb_aqueous_interaction_eV": observable(
                xtb, "aqueous_frozen_fragment_interaction_energy_eV"
            ),
            "xtb_gas_interaction_eV": observable(
                xtb, "gas_phase_frozen_fragment_interaction_energy_eV"
            ),
            "dft_gas_interaction_eV": observable(
                dft, "gas_phase_counterpoise_interaction_energy_eV"
            ),
            "xtb_aqueous_pose_half_width_eV": observable(
                xtb, "aqueous_pose_sensitivity_half_width_eV"
            ),
            "dft_basis_half_width_eV": observable(dft, "basis_refinement_half_width_eV"),
            "declared_model_discrepancy_eV": DECLARED_MODEL_DISCREPANCY_EV,
        }
        provenance = [
            handoff(xtb, "aqueous_frozen_fragment_interaction_energy_eV", "binding_delta", "xtb_aqueous_interaction_eV", xtb_params),
            handoff(xtb, "gas_phase_frozen_fragment_interaction_energy_eV", "binding_delta", "xtb_gas_interaction_eV", xtb_params),
            handoff(dft, "gas_phase_counterpoise_interaction_energy_eV", "binding_delta", "dft_gas_interaction_eV", xtb_params),
            handoff(xtb, "aqueous_pose_sensitivity_half_width_eV", "binding_delta", "xtb_aqueous_pose_half_width_eV", xtb_params),
            handoff(dft, "basis_refinement_half_width_eV", "binding_delta", "dft_basis_half_width_eV", xtb_params),
        ]
        delta = run_one("binding_delta", xtb_params, timeout=TIMEOUTS_S["binding_delta"], handoff_provenance=provenance)
        if delta.get("verdict") != "supported":
            raise RuntimeError(f"binding_delta {label} did not support: {delta.get('verdict')}")
        delta_path = write_record(
            EVIDENCE_ROOT / f"binding_delta__{label.lower()}__r0_p0.json", delta
        )
        records[f"delta_{code}"] = delta
        rows.append({
            "engine": "binding_delta",
            "analyte": label,
            "role": "independent_validation",
            "record_path": str(delta_path.relative_to(ROOT)),
            "record_payload_sha256": delta["result_sha256"],
            "copied_file_sha256": digest_file(delta_path),
            "status": delta["verdict"],
        })

    competitive_params = {
        "pfoa_interaction_eV": observable(records["delta_0"], "delta_corrected_implicit_water_interaction_energy_eV"),
        "pfba_interaction_eV": observable(records["delta_1"], "delta_corrected_implicit_water_interaction_energy_eV"),
        "acetate_interaction_eV": observable(records["delta_2"], "delta_corrected_implicit_water_interaction_energy_eV"),
        "pfoa_interaction_half_width_eV": observable(records["delta_0"], "total_conservative_half_width_eV"),
        "pfba_interaction_half_width_eV": observable(records["delta_1"], "total_conservative_half_width_eV"),
        "acetate_interaction_half_width_eV": observable(records["delta_2"], "total_conservative_half_width_eV"),
        **COMPETITIVE_MATRIX,
    }
    competitive_provenance = []
    for code, prefix in ((0, "pfoa"), (1, "pfba"), (2, "acetate")):
        delta = records[f"delta_{code}"]
        competitive_provenance.extend([
            handoff(delta, "delta_corrected_implicit_water_interaction_energy_eV", "competitive_binding", f"{prefix}_interaction_eV", competitive_params),
            handoff(delta, "total_conservative_half_width_eV", "competitive_binding", f"{prefix}_interaction_half_width_eV", competitive_params),
        ])
    competitive = run_one(
        "competitive_binding", competitive_params, timeout=TIMEOUTS_S["competitive_binding"],
        handoff_provenance=competitive_provenance,
    )
    if competitive.get("verdict") != "supported":
        raise RuntimeError(f"competitive_binding did not support: {competitive.get('verdict')}")
    competitive_path = write_record(EVIDENCE_ROOT / "competitive_binding__pfos_panel.json", competitive)
    records["competitive"] = competitive
    rows.append({
        "engine": "competitive_binding",
        "analyte": "PFOA/PFBA/acetate",
        "role": "independent_validation",
        "record_path": str(competitive_path.relative_to(ROOT)),
        "record_payload_sha256": competitive["result_sha256"],
        "copied_file_sha256": digest_file(competitive_path),
        "status": competitive["verdict"],
    })

    solution = run_one(
        "solution_chemistry",
        dict(SOLUTION_PARAMS),
        timeout=TIMEOUTS_S["solution_chemistry"],
    )
    if solution.get("verdict") != "supported":
        raise RuntimeError(f"solution_chemistry did not support: {solution.get('verdict')}")
    solution_path = write_record(EVIDENCE_ROOT / "solution_chemistry__10mM_nacl.json", solution)
    records["solution"] = solution
    rows.append({
        "engine": "solution_chemistry",
        "analyte": "10 mM NaCl",
        "role": "independent_validation",
        "record_path": str(solution_path.relative_to(ROOT)),
        "record_payload_sha256": solution["result_sha256"],
        "copied_file_sha256": digest_file(solution_path),
        "status": solution["verdict"],
    })

    transduction_params = {
        "pfoa_fractional_site_occupancy": observable(competitive, "pfoa_fractional_site_occupancy"),
        "occupancy_half_width": observable(competitive, "pfoa_occupancy_half_width"),
        "debye_length_nm": observable(solution, "debye_length_nm"),
        **TRANSDUCTION_CONSTANTS,
    }
    transduction_provenance = [
        handoff(competitive, "pfoa_fractional_site_occupancy", "chemfet_transduction", "pfoa_fractional_site_occupancy", transduction_params),
        handoff(competitive, "pfoa_occupancy_half_width", "chemfet_transduction", "occupancy_half_width", transduction_params),
        handoff(solution, "debye_length_nm", "chemfet_transduction", "debye_length_nm", transduction_params),
    ]
    transduction = run_one(
        "chemfet_transduction", transduction_params, timeout=TIMEOUTS_S["chemfet_transduction"],
        handoff_provenance=transduction_provenance,
    )
    if transduction.get("verdict") != "supported":
        raise RuntimeError(f"chemfet_transduction did not support: {transduction.get('verdict')}")
    transduction_path = write_record(EVIDENCE_ROOT / "chemfet_transduction__pfos_panel.json", transduction)
    records["transduction"] = transduction
    rows.append({
        "engine": "chemfet_transduction",
        "analyte": "PFOA occupancy at 10 mM NaCl",
        "role": "independent_validation",
        "record_path": str(transduction_path.relative_to(ROOT)),
        "record_payload_sha256": transduction["result_sha256"],
        "copied_file_sha256": digest_file(transduction_path),
        "status": transduction["verdict"],
    })

    fet_params = {
        "effective_gate_voltage_shift_V": observable(transduction, "effective_gate_voltage_shift_V"),
        "effective_gate_shift_half_width_V": observable(transduction, "effective_gate_shift_half_width_V"),
        **FET_CONSTANTS,
    }
    fet_provenance = [
        handoff(transduction, "effective_gate_voltage_shift_V", "devsim_fet", "effective_gate_voltage_shift_V", fet_params),
        handoff(transduction, "effective_gate_shift_half_width_V", "devsim_fet", "effective_gate_shift_half_width_V", fet_params),
    ]
    fet_path = EVIDENCE_ROOT / "devsim_fet__pfos_panel.json"
    if fet_path.is_file():
        # The registered device candidate is already a verified result. Reuse it
        # when its exact request still matches this builder's current handoff.
        fet = read_candidate_record(fet_path)
        if (fet.get("engine") or {}).get("id") != "devsim_fet":
            raise RuntimeError(f"registered device record has the wrong engine: {fet_path}")
        if fet.get("verdict") != "supported":
            raise RuntimeError(f"registered devsim_fet did not support: {fet.get('verdict')}")
        if (fet.get("request") or {}).get("supplied") != fet_params:
            raise RuntimeError("registered devsim_fet request.supplied does not match current handoff")
    else:
        fet = run_one("devsim_fet", fet_params, timeout=TIMEOUTS_S["devsim_fet"], handoff_provenance=fet_provenance)
        if fet.get("verdict") != "supported":
            raise RuntimeError(f"devsim_fet did not support: {fet.get('verdict')}")
        fet_path = write_record(fet_path, fet)
    rows.append({
        "engine": "devsim_fet",
        "analyte": "PFOA-transduced companion device",
        "role": "independent_validation",
        "record_path": str(fet_path.relative_to(ROOT)),
        "record_payload_sha256": fet["result_sha256"],
        "copied_file_sha256": digest_file(fet_path),
        "status": fet["verdict"],
    })
    return [
        {
            **row,
            **application_metadata(
                row["engine"],
                row.get("analyte"),
                candidate_record_for_row(row),
            ),
        }
        for row in rows
    ]


def main() -> int:
    rows = run_portfolio()
    observed = {row["engine"] for row in rows}
    required = {
        "uma_complex", "xtb_complex", "pyscf_complex", "binding_delta",
        "competitive_binding", "solution_chemistry", "chemfet_transduction", "devsim_fet",
    }
    missing = sorted(required - observed)
    if missing:
        raise RuntimeError("portfolio evidence is incomplete: " + ", ".join(missing))
    payload = {
        "schema": "pfos_bcd.portfolio_engine_evidence.v1",
        "selection_objective_engine_roles": ["decision_path"],
        "validation_only_engines_excluded_from_selection": sorted(required - {"uma_complex", "xtb_complex", "devsim_fet"}),
        "records": rows,
        "claim_boundary": "The companion records exercise reusable candidate-lane contracts and are independent validation for the beta-CD PFOS design; they are not a derivative-specific calibrated affinity or device prediction.",
    }
    out = ROOT / "outputs" / "PORTFOLIO_EVIDENCE.json"
    out.write_bytes(stable_bytes(payload))
    print(json.dumps({"record_count": len(rows), "engines": sorted(observed), "output": str(out)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
