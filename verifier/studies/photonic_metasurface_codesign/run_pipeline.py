#!/usr/bin/env python3
"""Real grcwa -> Meep mapped periodic-metasurface co-design."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
LANE = HERE.parents[1]
OUTPUT = HERE / "outputs"
RECORDS = OUTPUT / "records"
sys.path.insert(0, str(LANE / "src"))

from contract import digest, stable_bytes, verify  # noqa: E402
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


STUDY_ID = _cfg("STUDY_ID", "photonic_metasurface_codesign")
FIXED = _cfg("FIXED", {
    "ridge_refractive_index": 3.5,
    "ridge_extinction_coefficient": 0.0,
    "wavelength_um": 0.75,
    "incidence_angle_deg": 0.0,
    "fourier_orders": 101,
})
GRATING_GRID = [
    {"period_um": period, "grating_thickness_um": thickness, "fill_factor": fill}
    for period in (0.70, 0.85, 1.00)
    for thickness in (0.12, 0.14)
    for fill in (0.35, 0.55)
]
MEEP_RESOLUTION = _cfg("MEEP_RESOLUTION", 240)
TOP_K_FOR_MEEP = _cfg("TOP_K_FOR_MEEP", 3)
MAPPING_ADAPTER_ID = _cfg("MAPPING_ADAPTER_ID", "volume_average_epsilon_to_homogeneous_slab_v1")
MAPPING_FORMULA = (
    _cfg("MAPPING_FORMULA", "epsilon_eff = fill_factor * real((ridge_refractive_index + i * "
    "ridge_extinction_coefficient)^2) + (1-fill_factor) * 1; "
    "slab_refractive_index = sqrt(epsilon_eff)")
)


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(stable_bytes(value))


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def observable(record: dict[str, Any], name: str) -> float:
    candidates = [record.get("observable", {})]
    candidates.extend(record.get("secondary_observables", []))
    matches = [item for item in candidates if item.get("name") == name]
    if len(matches) != 1 or matches[0].get("value") is None:
        raise RuntimeError(f"missing finite observable {name!r}")
    value = float(matches[0]["value"])
    if not math.isfinite(value):
        raise RuntimeError(f"non-finite observable {name!r}")
    return value


def safe_candidate_id(candidate_id: str) -> str:
    return candidate_id.replace("/", "_").replace(" ", "_")


def record_file(engine: str, candidate_id: str, result_sha256: str) -> Path:
    safe_id = safe_candidate_id(candidate_id)
    return RECORDS / f"{engine}__{safe_id}__{result_sha256}.json"


def candidate_record_files(engine: str, candidate_id: str) -> list[Path]:
    safe_id = safe_candidate_id(candidate_id)
    return sorted(RECORDS.glob(f"{engine}__{safe_id}__*.json"))


def reusable(engine: str, candidate_id: str, expected_supplied: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], Path] | None:
    for path in candidate_record_files(engine, candidate_id):
        try:
            envelope = read_json(path)
            record = envelope["record"]
            if record.get("request", {}).get("supplied") != expected_supplied:
                continue
            if record.get("verdict") != "supported" or not verify(record):
                continue
            if envelope.get("record_sha256") != record.get("result_sha256"):
                continue
            if record["result_sha256"] not in path.name:
                continue
            return envelope, record, path
        except (KeyError, TypeError, ValueError, OSError):
            continue
    return None


def execute_record(
    engine: str,
    candidate_id: str,
    supplied_params: dict[str, Any],
    *,
    reuse: bool,
) -> tuple[dict[str, Any], Path, bool]:
    if reuse:
        cached = reusable(engine, candidate_id, supplied_params)
        if cached is not None:
            return cached[1], cached[2], True
    record = run_one(engine, supplied_params, timeout=1200.0)
    if record.get("verdict") != "supported":
        raise RuntimeError(
            f"{engine}/{candidate_id} did not produce a supported result: "
            f"{record.get('verdict')} ({record.get('verdict_reason')})"
        )
    record.pop("duration_seconds", None)
    path = record_file(engine, candidate_id, record["result_sha256"])
    envelope = {
        "schema": "physroute.photonic_metasurface_codesign.record.v1",
        "study_id": STUDY_ID,
        "candidate_id": candidate_id,
        "engine": engine,
        "record": record,
        "record_sha256": record["result_sha256"],
        "request_sha256": record["request_sha256"],
    }
    write_json(path, envelope)
    return record, path, False


def evidence_row(candidate_id: str, engine: str, path: Path, record: dict[str, Any], selected: bool) -> dict[str, Any]:
    return {
        "candidate_id": candidate_id,
        "engine": engine,
        "selected": selected,
        "record_path": str(path.relative_to(HERE)),
        "record_sha256": record["result_sha256"],
        "record_file_sha256": file_sha256(path),
        "solver_version": record["engine"]["version"],
        "verdict": record["verdict"],
    }


def effective_index(params: dict[str, Any]) -> float:
    """Volume-average epsilon mapping used only to compare the two model meanings."""
    fill = float(params["fill_factor"])
    ridge_n = float(params["ridge_refractive_index"])
    ridge_k = float(params["ridge_extinction_coefficient"])
    epsilon_ridge = (complex(ridge_n, ridge_k) ** 2).real
    epsilon_eff = fill * epsilon_ridge + (1.0 - fill) * 1.0
    if epsilon_eff <= 0.0:
        raise RuntimeError("effective medium mapping produced non-positive epsilon")
    return math.sqrt(epsilon_eff)


def derive_meep_request(grcwa_record: dict[str, Any]) -> dict[str, Any]:
    """Derive the registered Meep request from one retained GRCWA request."""
    source = grcwa_record.get("request", {}).get("supplied", {})
    required = {
        "fill_factor",
        "ridge_refractive_index",
        "ridge_extinction_coefficient",
        "grating_thickness_um",
        "wavelength_um",
    }
    missing = sorted(required - set(source))
    if missing:
        raise RuntimeError(f"GRCWA record is missing mapped geometry fields: {missing}")
    return {
        "slab_refractive_index": effective_index(source),
        "slab_extinction_coefficient": source["ridge_extinction_coefficient"],
        "slab_thickness_um": source["grating_thickness_um"],
        "wavelength_um": source["wavelength_um"],
        "resolution_pixels_per_um": MEEP_RESOLUTION,
    }


def mapped_geometry(grcwa_record: dict[str, Any]) -> dict[str, Any]:
    """Return the exact periodic geometry used by the mapping adapter."""
    source = grcwa_record["request"]["supplied"]
    return {
        "period_um": source["period_um"],
        "ridge_width_um": source["period_um"] * source["fill_factor"],
        "fill_factor": source["fill_factor"],
        "grating_thickness_um": source["grating_thickness_um"],
        "ridge_refractive_index": source["ridge_refractive_index"],
        "ridge_extinction_coefficient": source["ridge_extinction_coefficient"],
        "wavelength_um": source["wavelength_um"],
        "incidence_angle_deg": source["incidence_angle_deg"],
    }


def build_manifest() -> None:
    files = []
    for path in sorted(HERE.rglob("*")):
        if not path.is_file() or path.name == "MANIFEST.json" or "__pycache__" in path.parts:
            continue
        files.append({
            "path": str(path.relative_to(HERE)),
            "bytes": path.stat().st_size,
            "sha256": file_sha256(path),
        })
    write_json(OUTPUT / "MANIFEST.json", {
        "schema": "physroute.study_manifest.v1",
        "study_id": STUDY_ID,
        "files": files,
    })


def run(reuse: bool) -> dict[str, Any]:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    grating_rows = []
    grating_records: dict[str, tuple[dict[str, Any], Path]] = {}
    for index, variable in enumerate(GRATING_GRID, start=1):
        candidate_id = f"grating_{index:02d}"
        params = dict(FIXED)
        params.update(variable)
        record, path, reused = execute_record(
            "grcwa_grating", candidate_id, params, reuse=reuse
        )
        t0 = observable(record, "zeroth_order_transmittance")
        total_t = observable(record, "total_transmittance_all_orders")
        total_r = observable(record, "total_reflectance_all_orders")
        row = {
            "candidate_id": candidate_id,
            "parameters": params,
            "zeroth_order_transmittance": t0,
            "total_transmittance_all_orders": total_t,
            "total_reflectance_all_orders": total_r,
            "record_path": str(path.relative_to(HERE)),
            "record_sha256": record["result_sha256"],
            "reused": reused,
        }
        grating_rows.append(row)
        grating_records[candidate_id] = (record, path)

    # The first-stage design objective is high specular transmission subject to a
    # genuinely patterned grid (all candidates have 0 < fill < 1).
    grating_rows.sort(key=lambda item: (-item["zeroth_order_transmittance"], item["candidate_id"]))
    meep_rows = []
    meep_records: dict[str, tuple[dict[str, Any], Path]] = {}
    for rank, row in enumerate(grating_rows[:TOP_K_FOR_MEEP], start=1):
        candidate_id = row["candidate_id"]
        mapped_id = f"mapped_{rank:02d}_{candidate_id}"
        grcwa_record = grating_records[candidate_id][0]
        meep_params = derive_meep_request(grcwa_record)
        mapped_n = meep_params["slab_refractive_index"]
        record, path, reused = execute_record(
            "meep_fdtd", mapped_id, meep_params, reuse=reuse
        )
        meep_t = observable(record, "transmission")
        t0 = row["zeroth_order_transmittance"]
        total_t = row["total_transmittance_all_orders"]
        model_delta_t0 = meep_t - t0
        model_delta_total = meep_t - total_t
        meep_rows.append({
            "candidate_id": candidate_id,
            "mapped_candidate_id": mapped_id,
            "grating_parameters": row["parameters"],
            "effective_medium_refractive_index": mapped_n,
            "grcwa_zeroth_order_transmittance": t0,
            "grcwa_total_transmittance": total_t,
            "meep_homogeneous_slab_transmission": meep_t,
            "model_form_delta_meep_minus_grcwa_specular": model_delta_t0,
            "model_form_delta_meep_minus_grcwa_total": model_delta_total,
            "model_form_relative_difference_vs_grcwa_specular": abs(model_delta_t0) / max(abs(t0), 1e-12),
            "validation_comparison_metric": 0.5 * t0 + 0.5 * meep_t - 0.1 * abs(model_delta_t0),
            "record_path": str(path.relative_to(HERE)),
            "record_sha256": record["result_sha256"],
            "reused": reused,
            "application_relevance": (
                "Mapped homogeneous-slab Maxwell validation for the periodic grating "
                f"candidate {candidate_id}; the request preserves its thickness and "
                "wavelength while replacing lateral fill geometry with the declared "
                "effective-index adapter."
            ),
            "application_input_bindings": meep_params,
            "application_request_parameters": meep_params,
        })
        meep_records[mapped_id] = (record, path)

    # Selection is completed by the periodic solver alone. Meep is deliberately
    # validation-only: its homogeneous effective-slab output cannot choose among
    # periodic geometries without changing the physical question.
    selected_grating_row = grating_rows[0]
    selected_grating = selected_grating_row["candidate_id"]
    selected = next(item for item in meep_rows if item["candidate_id"] == selected_grating)
    selected_mapped = selected["mapped_candidate_id"]
    selected_grating_record, selected_grating_path = grating_records[selected_grating]
    selected_meep_record, selected_meep_path = meep_records[selected_mapped]

    binding_candidates = []
    for row in meep_rows:
        source_record, source_path = grating_records[row["candidate_id"]]
        mapped_record, mapped_path = meep_records[row["mapped_candidate_id"]]
        binding_candidates.append({
            "mapped_candidate_id": row["mapped_candidate_id"],
            "source_candidate_id": row["candidate_id"],
            "source_engine": "grcwa_grating",
            "source_record_path": str(source_path.relative_to(HERE)),
            "source_record_sha256": source_record["result_sha256"],
            "source_record_file_sha256": file_sha256(source_path),
            "source_request_parameters": source_record["request"]["supplied"],
            "mapped_geometry": mapped_geometry(source_record),
            "application_relevance": row["application_relevance"],
            "application_input_bindings": row["application_input_bindings"],
            "application_request_parameters": row["application_request_parameters"],
            "application_request_sha256": mapped_record["request_sha256"],
            "mapped_record_path": str(mapped_path.relative_to(HERE)),
            "mapped_record_sha256": mapped_record["result_sha256"],
            "mapped_record_file_sha256": file_sha256(mapped_path),
        })
    binding_document = {
        "schema": "physroute.photonic_metasurface_codesign.application_bindings.v1",
        "study_id": STUDY_ID,
        "adapter_id": MAPPING_ADAPTER_ID,
        "formula": MAPPING_FORMULA,
        "source_geometry": (
            "The source is the retained GRCWA periodic binary-grating request. "
            "The adapter maps its fill-weighted complex permittivity to a laterally "
            "homogeneous Meep slab; it does not claim identical lateral geometry."
        ),
        "candidates": binding_candidates,
    }
    binding_path = OUTPUT / "application_bindings.json"
    write_json(binding_path, binding_document)
    binding_file_hash = file_sha256(binding_path)
    binding_by_mapped_id = {
        row["mapped_candidate_id"]: {
            "application_relevance": row["application_relevance"],
            "application_input_bindings": row["application_input_bindings"],
            "application_request_parameters": row["application_request_parameters"],
            "application_request_sha256": row["application_request_sha256"],
            "input_binding_record_path": str(binding_path.relative_to(HERE)),
            "input_binding_file_sha256": binding_file_hash,
            "application_binding_provenance": {
                "adapter_id": MAPPING_ADAPTER_ID,
                "source_engine": row["source_engine"],
                "source_candidate_id": row["source_candidate_id"],
                "source_record_path": row["source_record_path"],
                "source_record_sha256": row["source_record_sha256"],
                "source_record_file_sha256": row["source_record_file_sha256"],
                "mapped_geometry": row["mapped_geometry"],
                "formula": MAPPING_FORMULA,
            },
        }
        for row in binding_candidates
    }

    grating_evidence = [
        evidence_row(row["candidate_id"], "grcwa_grating", grating_records[row["candidate_id"]][1],
                     grating_records[row["candidate_id"]][0], row["candidate_id"] == selected_grating)
        for row in grating_rows
    ]
    meep_evidence = [
        {
            **evidence_row(
                row["mapped_candidate_id"],
                "meep_fdtd",
                meep_records[row["mapped_candidate_id"]][1],
                meep_records[row["mapped_candidate_id"]][0],
                row["mapped_candidate_id"] == selected_mapped,
            ),
            **binding_by_mapped_id[row["mapped_candidate_id"]],
        }
        for row in meep_rows
    ]
    candidate_record_inventory = {
        "grcwa_grating": grating_evidence,
        "meep_fdtd": meep_evidence,
    }
    selected_engine_evidence = [
        {
            **next(item for item in candidate_record_inventory["grcwa_grating"] if item["selected"]),
            "role": "decision_path",
            "description": "selected periodic binary metasurface design candidate",
        },
        {
            **next(item for item in candidate_record_inventory["meep_fdtd"] if item["selected"]),
            "role": "independent_validation",
            "description": "selected homogeneous-effective-slab Maxwell validation candidate",
        },
    ]
    selected_design = {
        "periodic_grating": {
            "period_um": selected["grating_parameters"]["period_um"],
            "ridge_width_um": selected["grating_parameters"]["period_um"] * selected["grating_parameters"]["fill_factor"],
            "fill_factor": selected["grating_parameters"]["fill_factor"],
            "grating_thickness_um": selected["grating_parameters"]["grating_thickness_um"],
            "ridge_refractive_index": selected["grating_parameters"]["ridge_refractive_index"],
            "wavelength_um": selected["grating_parameters"]["wavelength_um"],
            "incidence_angle_deg": selected["grating_parameters"]["incidence_angle_deg"],
        },
        "grcwa_prediction": {
            "zeroth_order_transmittance": selected["grcwa_zeroth_order_transmittance"],
            "total_transmittance_all_orders": selected["grcwa_total_transmittance"],
        },
        "meep_validation_mapping": {
            "adapter_id": MAPPING_ADAPTER_ID,
            "source_candidate_id": selected_grating,
            "source_record_path": str(selected_grating_path.relative_to(HERE)),
            "source_record_sha256": selected_grating_record["result_sha256"],
            "mapped_homogeneous_slab_refractive_index": selected["effective_medium_refractive_index"],
            "meep_transmission": selected["meep_homogeneous_slab_transmission"],
            "absolute_model_form_delta_vs_grcwa_specular": abs(selected["model_form_delta_meep_minus_grcwa_specular"]),
            "relative_model_form_delta_vs_grcwa_specular": selected["model_form_relative_difference_vs_grcwa_specular"],
        },
        "selection_rule": "select the maximum-grcwa-specular periodic candidate; use mapped Meep only as independent validation and model-form quantification",
    }
    selection_objective = {
        "rule": (
            "select the periodic candidate with maximum GRCWA zeroth-order specular "
            "transmission; mapped Meep evidence is excluded from scoring"
        ),
        "stages": [
            {
                "order": 1,
                "engine": "grcwa_grating",
                "metric": "zeroth_order_transmittance",
                "direction": "maximize",
                "selected_candidate_id": selected_grating,
                "selected_value": selected["grcwa_zeroth_order_transmittance"],
            },
        ],
        "tie_breaker": "candidate_id ascending",
        "used_candidates": [selected_grating],
        "used_evidence_roles": ["decision_path"],
        "excluded_evidence_roles": ["independent_validation"],
        "validation_only_candidates": [selected_mapped],
    }
    relative_discrepancy_percent = (
        100.0 * selected["model_form_relative_difference_vs_grcwa_specular"]
    )
    risk_flags = [
        (
            "GRCWA uses one patterned layer in vacuum with constant ridge "
            f"n={FIXED['ridge_refractive_index']} and "
            f"k={FIXED['ridge_extinction_coefficient']}; substrate and material dispersion "
            "are not modeled"
        ),
        (
            "the retained Meep mapped-model discrepancy is "
            f"{relative_discrepancy_percent:.1f}% relative to the selected GRCWA "
            "specular transmission"
        ),
        (
            "Meep mapping is validation-only and is not used to select the design; its "
            "homogeneous effective slab is not geometry-identical to the selected "
            "periodic grating and does not reproduce diffraction-order redistribution"
        ),
    ]
    decision = {
        "schema": "physroute.photonic_metasurface_codesign.decision.v1",
        "study_id": STUDY_ID,
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "selection_objective": selection_objective,
        "risk_flags": risk_flags,
        "selection_engine": "grcwa_grating",
        "validation_engines": ["meep_fdtd"],
        "selected_design": selected_design,
        "engine_evidence": selected_engine_evidence,
        "candidate_record_inventory": candidate_record_inventory,
        "model_form_mapping": {
            "adapter_id": MAPPING_ADAPTER_ID,
            "application_bindings_file": str(binding_path.relative_to(HERE)),
            "application_bindings_file_sha256": binding_file_hash,
            "formula": MAPPING_FORMULA,
            "mapping": "epsilon_eff = fill * epsilon_ridge + (1-fill) * epsilon_gap; n_eff = sqrt(real(epsilon_eff))",
            "grcwa_meaning": "zeroth-order/specular and all-order transmission of a one-dimensional periodic binary grating",
            "meep_meaning": "normal-incidence transmission through a laterally homogeneous slab with the mapped n_eff and identical thickness/wavelength",
            "what_is_not_claimed": "Meep is not a periodic-grating calculation and does not reproduce diffraction-order redistribution; the measured difference is retained as model-form mapping evidence.",
        },
        "model_boundary": [
            "grcwa has one patterned layer, vacuum on both sides, constant refractive index and no substrate dispersion",
            "Meep validation uses a homogeneous effective slab and therefore tests the mapped optical thickness, not the exact lateral grating field",
            "the selected structure is an in-silico candidate for later full-wave, material-dispersion and fabrication validation",
        ],
    }
    summary = {
        "schema": "physroute.photonic_metasurface_codesign.summary.v1",
        "study_id": STUDY_ID,
        "decision_status": decision["decision_status"],
        "validation_status": decision["validation_status"],
        "selected_design": selected_design,
        "grating_sweep": grating_rows,
        "meep_validation_sweep": meep_rows,
        "engine_execution_counts": {"grcwa_grating": len(grating_rows), "meep_fdtd": len(meep_rows)},
    }
    write_json(OUTPUT / "summary.json", summary)
    write_json(OUTPUT / "decision.json", decision)
    build_manifest()
    return decision


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reuse", action="store_true", help="reuse verified retained records")
    args = parser.parse_args()
    decision = run(args.reuse)
    print(json.dumps({
        "study_id": STUDY_ID,
        "decision_status": decision["decision_status"],
        "selected_design": decision["selected_design"],
        "decision_file": str((OUTPUT / "decision.json").relative_to(HERE)),
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
