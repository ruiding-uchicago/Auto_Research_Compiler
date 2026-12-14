#!/usr/bin/env python3
"""Real solcore -> ngspice photovoltaic absorber/ARC and circuit co-design."""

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

from adapters import prepare_handoff  # noqa: E402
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


STUDY_ID = _cfg("STUDY_ID", "solar_cell_codesign")
ILLUMINATION = _cfg("ILLUMINATION", {
    "wavelength_min_nm": 400.0,
    "wavelength_max_nm": 1100.0,
    "photon_flux_per_m2_s_m": 5.0e26,
    "incidence_angle_deg": 0.0,
})
OPTICAL_GRID = [
    {"arc_n": arc_n, "arc_thickness_nm": arc_t,
     "absorber_thickness_nm": absorber_t}
    for arc_n in (1.7, 2.0, 2.3)
    for arc_t in (70.0, 110.0)
    for absorber_t in (350.0, 500.0)
]
CIRCUIT_GRID = [
    {"temperature_K": 300.0, "series_resistance_ohm_cm2": series_r}
    for series_r in (0.4, 0.8, 1.2)
]
OPTICAL_FIXED = _cfg("OPTICAL_FIXED", {
    "absorber_n": 3.5,
    "absorber_k": 0.2,
    "collection_efficiency": 0.9,
})
CIRCUIT_FIXED = _cfg("CIRCUIT_FIXED", {
    "j01_A_per_m2": 1.0e-12,
    "j02_A_per_m2": 1.0e-8,
    "ideality_1": 1.0,
    "ideality_2": 2.0,
    "shunt_resistance_ohm_cm2": 1.0e4,
    "area_cm2": 1.0,
})
HANDOFF_ATTESTATIONS = _cfg("HANDOFF_ATTESTATIONS", [
    "same illumination spectrum",
    "same collection convention",
    "same sign convention",
])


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
    handoff: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], Path, bool]:
    if reuse:
        cached = reusable(engine, candidate_id, supplied_params)
        if cached is not None:
            return cached[1], cached[2], True

    kwargs: dict[str, Any] = {"timeout": 900.0}
    if handoff is not None:
        kwargs["handoff_provenance"] = [handoff]
    record = run_one(engine, supplied_params, **kwargs)
    if record.get("verdict") != "supported":
        raise RuntimeError(
            f"{engine}/{candidate_id} did not produce a supported result: "
            f"{record.get('verdict')} ({record.get('verdict_reason')})"
        )
    record.pop("duration_seconds", None)
    path = record_file(engine, candidate_id, record["result_sha256"])
    envelope = {
        "schema": "physroute.solar_cell_codesign.record.v1",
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
    optical_rows = []
    optical_records: dict[str, tuple[dict[str, Any], Path]] = {}
    for index, variable in enumerate(OPTICAL_GRID, start=1):
        candidate_id = f"optical_{index:02d}"
        params = dict(ILLUMINATION)
        params.update(OPTICAL_FIXED)
        params.update(variable)
        record, path, reused = execute_record(
            "solcore_optics", candidate_id, params, reuse=reuse
        )
        jsc = observable(record, "spectral_Jsc_A_per_m2")
        row = {
            "candidate_id": candidate_id,
            "parameters": params,
            "jsc_A_per_m2": jsc,
            "mean_absorptance": observable(record, "mean_absorptance"),
            "mean_reflectance": observable(record, "mean_reflectance"),
            "record_path": str(path.relative_to(HERE)),
            "record_sha256": record["result_sha256"],
            "reused": reused,
        }
        optical_rows.append(row)
        optical_records[candidate_id] = (record, path)

    optical_rows.sort(key=lambda item: (-item["jsc_A_per_m2"], item["candidate_id"]))
    best_optical = optical_rows[0]
    optical_record, optical_path = optical_records[best_optical["candidate_id"]]

    circuit_rows = []
    circuit_records: dict[str, tuple[dict[str, Any], Path]] = {}
    for index, variable in enumerate(CIRCUIT_GRID, start=1):
        candidate_id = f"circuit_{index:02d}"
        base_params = dict(CIRCUIT_FIXED)
        base_params.update(variable)
        handoff = prepare_handoff(
            optical_record,
            "spectral_Jsc_A_per_m2",
            "ngspice_circuit",
            "photocurrent_density_A_per_m2",
            context={"attestations": HANDOFF_ATTESTATIONS},
            target_params=base_params,
        )
        params = dict(base_params)
        params.update(handoff["request_patch"])
        record, path, reused = execute_record(
            "ngspice_circuit", candidate_id, params, reuse=reuse, handoff=handoff
        )
        circuit_rows.append({
            "candidate_id": candidate_id,
            "parameters": params,
            "voc_V": observable(record, "open_circuit_voltage_V"),
            "jsc_A_per_m2": observable(record, "short_circuit_current_density"),
            "fill_factor": observable(record, "fill_factor"),
            "maximum_power_density_W_per_m2": observable(record, "maximum_power_density"),
            "efficiency": observable(record, "efficiency_at_1000_W_per_m2"),
            "record_path": str(path.relative_to(HERE)),
            "record_sha256": record["result_sha256"],
            "reused": reused,
        })
        circuit_records[candidate_id] = (record, path)

    circuit_rows.sort(key=lambda item: (-item["maximum_power_density_W_per_m2"], item["candidate_id"]))
    best_circuit = circuit_rows[0]
    circuit_record, circuit_path = circuit_records[best_circuit["candidate_id"]]

    all_evidence = [
        evidence_row(row["candidate_id"], "solcore_optics", optical_records[row["candidate_id"]][1],
                     optical_records[row["candidate_id"]][0], row["candidate_id"] == best_optical["candidate_id"])
        for row in optical_rows
    ]
    all_evidence.extend(
        evidence_row(row["candidate_id"], "ngspice_circuit", circuit_records[row["candidate_id"]][1],
                     circuit_records[row["candidate_id"]][0], row["candidate_id"] == best_circuit["candidate_id"])
        for row in circuit_rows
    )
    candidate_record_inventory = {
        "solcore_optics": [item for item in all_evidence if item["engine"] == "solcore_optics"],
        "ngspice_circuit": [item for item in all_evidence if item["engine"] == "ngspice_circuit"],
    }
    selected_engine_evidence = [
        {
            **next(item for item in candidate_record_inventory["solcore_optics"] if item["selected"]),
            "role": "decision_path",
            "description": "selected absorber/ARC coherent optical candidate",
        },
        {
            **next(item for item in candidate_record_inventory["ngspice_circuit"] if item["selected"]),
            "role": "decision_path",
            "description": "selected two-diode PV operating-point candidate",
        },
    ]
    selected_design = {
        "absorber": {
            "material_model": "caller-supplied constant-n,k absorber in solcore coherent TMM",
            "n": best_optical["parameters"]["absorber_n"],
            "k": best_optical["parameters"]["absorber_k"],
            "thickness_nm": best_optical["parameters"]["absorber_thickness_nm"],
        },
        "antireflection_coating": {
            "refractive_index": best_optical["parameters"]["arc_n"],
            "thickness_nm": best_optical["parameters"]["arc_thickness_nm"],
        },
        "illumination": dict(ILLUMINATION),
        "circuit_operating_point": {
            "temperature_K": best_circuit["parameters"]["temperature_K"],
            "series_resistance_ohm_cm2": best_circuit["parameters"]["series_resistance_ohm_cm2"],
            "shunt_resistance_ohm_cm2": CIRCUIT_FIXED["shunt_resistance_ohm_cm2"],
            "Jsc_A_per_m2": best_circuit["jsc_A_per_m2"],
            "Voc_V": best_circuit["voc_V"],
            "FF": best_circuit["fill_factor"],
            "Pmax_W_per_m2": best_circuit["maximum_power_density_W_per_m2"],
            "efficiency_at_1000_W_per_m2": best_circuit["efficiency"],
        },
        "selection_rule": "maximize ngspice maximum power density after selecting the maximum-Jsc optical candidate",
    }
    selection_objective = {
        "rule": (
            "first select the optical candidate with maximum Solcore spectral Jsc, "
            "then select the ngspice circuit candidate with maximum power density "
            "for that optical handoff"
        ),
        "stages": [
            {
                "order": 1,
                "engine": "solcore_optics",
                "metric": "spectral_Jsc_A_per_m2",
                "direction": "maximize",
                "selected_candidate_id": best_optical["candidate_id"],
                "selected_value": best_optical["jsc_A_per_m2"],
            },
            {
                "order": 2,
                "engine": "ngspice_circuit",
                "metric": "maximum_power_density",
                "direction": "maximize",
                "selected_candidate_id": best_circuit["candidate_id"],
                "selected_value": best_circuit["maximum_power_density_W_per_m2"],
            },
        ],
        "tie_breaker": "candidate_id ascending within each stage",
        "used_candidates": [best_optical["candidate_id"], best_circuit["candidate_id"]],
        "used_evidence_roles": ["decision_path"],
        "excluded_evidence_roles": [],
    }
    risk_flags = [
        (
            "Solcore optical selection uses wavelength-independent absorber "
            f"n={OPTICAL_FIXED['absorber_n']} and k={OPTICAL_FIXED['absorber_k']}; "
            "measured or dispersive optical constants are not modeled"
        ),
        (
            "illumination uses a flat photon flux of "
            f"{ILLUMINATION['photon_flux_per_m2_s_m']:.1e} photons m^-2 s^-1 m^-1 "
            f"from {ILLUMINATION['wavelength_min_nm']:g} to "
            f"{ILLUMINATION['wavelength_max_nm']:g} nm; it is not AM1.5G or a measured spectrum"
        ),
        (
            "ngspice maximum power is predicted by a lumped isothermal two-diode circuit "
            "with caller-declared diode and resistance parameters; the model is not "
            "calibrated to a measured cell"
        ),
    ]
    decision = {
        "schema": "physroute.solar_cell_codesign.decision.v1",
        "study_id": STUDY_ID,
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "selection_objective": selection_objective,
        "risk_flags": risk_flags,
        "selected_design": selected_design,
        "engine_evidence": selected_engine_evidence,
        "candidate_record_inventory": candidate_record_inventory,
        "model_boundary": [
            "solcore uses constant n,k and a flat photon flux, not AM1.5G or measured optical constants",
            "ngspice is a lumped isothermal two-diode circuit with caller-declared diode parameters",
            "the selected result is an in-silico candidate for later optical/material and device experiments",
        ],
    }
    summary = {
        "schema": "physroute.solar_cell_codesign.summary.v1",
        "study_id": STUDY_ID,
        "decision_status": decision["decision_status"],
        "validation_status": decision["validation_status"],
        "selected_design": selected_design,
        "optical_sweep": optical_rows,
        "circuit_sweep": circuit_rows,
        "engine_execution_counts": {"solcore_optics": len(optical_rows), "ngspice_circuit": len(circuit_rows)},
        "handoff": {
            "source_engine": "solcore_optics",
            "source_observable": "spectral_Jsc_A_per_m2",
            "target_engine": "ngspice_circuit",
            "target_parameter": "photocurrent_density_A_per_m2",
            "accepted_context_attestations": HANDOFF_ATTESTATIONS,
            "source_record_sha256": optical_record["result_sha256"],
            "target_record_sha256": circuit_record["result_sha256"],
        },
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
