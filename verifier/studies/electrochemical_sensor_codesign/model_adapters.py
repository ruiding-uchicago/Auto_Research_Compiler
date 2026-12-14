#!/usr/bin/env python3
"""Content-addressed model-form adapters for the PFOA EIS sensor study."""

from __future__ import annotations

import hashlib
import math
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
LANE = ROOT.parents[1]
sys.path.insert(0, str(LANE / "src"))

from contract import digest, stable_bytes, verify  # noqa: E402


class AdapterError(ValueError):
    """A model-form handoff is incomplete, inconsistent, or has been changed."""


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def observable(record: dict[str, Any], name: str, unit: str | None = None) -> float:
    values = [record.get("observable", {})]
    values.extend(record.get("secondary_observables", []))
    matches = [item for item in values if item.get("name") == name]
    if len(matches) != 1 or matches[0].get("value") is None:
        raise AdapterError(f"expected exactly one finite observable {name!r}")
    if unit is not None and matches[0].get("unit") != unit:
        raise AdapterError(
            f"observable {name!r} has unit {matches[0].get('unit')!r}, expected {unit!r}"
        )
    value = float(matches[0]["value"])
    if not math.isfinite(value):
        raise AdapterError(f"observable {name!r} is not finite")
    return value


def _candidate(record: dict[str, Any], engine: str, *, allow_contradicted: bool = False) -> None:
    if not verify(record):
        raise AdapterError(f"{engine} source record failed candidate-result hash verification")
    if (record.get("engine") or {}).get("id") != engine:
        raise AdapterError(f"expected engine {engine!r}")
    allowed = {"supported", "contradicted"} if allow_contradicted else {"supported"}
    if record.get("verdict") not in allowed:
        raise AdapterError(f"{engine} record has unusable verdict {record.get('verdict')!r}")


def derive_moscap_requests(
    blank_transduction: dict[str, Any],
    target_transduction: dict[str, Any],
    constants: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """Convert computed bound-charge shifts into blank/target MOS-capacitor requests."""
    _candidate(blank_transduction, "chemfet_transduction")
    _candidate(target_transduction, "chemfet_transduction")
    blank_shift = observable(blank_transduction, "effective_gate_voltage_shift_V", "V")
    target_shift = observable(target_transduction, "effective_gate_voltage_shift_V", "V")
    if not target_shift > blank_shift:
        raise AdapterError(
            "the target must produce a larger nominal bound-charge gate shift than the blank"
        )
    base = float(constants["base_gate_voltage_V"])
    common = {
        "acceptor_density_cm3": float(constants["acceptor_density_cm3"]),
        "oxide_thickness_nm": float(constants["oxide_thickness_nm"]),
        "silicon_thickness_um": float(constants["silicon_thickness_um"]),
        "temperature_K": float(constants["temperature_K"]),
        "oxide_relative_permittivity": float(constants["oxide_relative_permittivity"]),
    }
    requests = {
        "blank_moscap": dict(common, gate_voltage_V=base + blank_shift),
        "target_moscap": dict(common, gate_voltage_V=base + target_shift),
    }
    for label, params in requests.items():
        if not all(math.isfinite(float(value)) for value in params.values()):
            raise AdapterError(f"{label} contains a non-finite parameter")
        if not -2.0 <= params["gate_voltage_V"] <= 2.0:
            raise AdapterError(f"{label} gate voltage leaves the recommended DEVSIM range")
    return requests


def derive_eis_requests(
    solution: dict[str, Any],
    blank_moscap: dict[str, Any],
    target_moscap: dict[str, Any],
    constants: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """Map real electrolyte/device outputs into blank/target Randles requests.

    Rs follows the measured-geometry cell resistance L/(kappa*A).  Blank Rct follows
    the small-signal Butler-Volmer result V_T/(n*j0*A).  The target barrier is the
    DEVSIM surface-potential displacement, giving
    Rct_target = Rct_blank*exp(alpha*abs(delta_psi)/V_T).  The CPE magnitude is the
    DEVSIM apparent areal capacitance multiplied by the electrode area.
    """
    _candidate(solution, "solution_chemistry")
    _candidate(blank_moscap, "devsim_moscap")
    _candidate(target_moscap, "devsim_moscap")
    conductivity = observable(solution, "conductivity", "S/m")
    blank_psi = observable(blank_moscap, "surface_potential", "V")
    target_psi = observable(target_moscap, "surface_potential", "V")
    blank_cap = observable(blank_moscap, "apparent_capacitance", "F/cm^2")
    target_cap = observable(target_moscap, "apparent_capacitance", "F/cm^2")
    blank_vt = observable(blank_moscap, "thermal_voltage", "V")
    target_vt = observable(target_moscap, "thermal_voltage", "V")
    if not math.isclose(blank_vt, target_vt, rel_tol=0.0, abs_tol=1e-15):
        raise AdapterError("blank and target device records do not share a temperature")

    area_cm2 = float(constants["electrode_area_cm2"])
    area_m2 = area_cm2 * 1.0e-4
    spacing_m = float(constants["electrode_spacing_m"])
    electron_count = float(constants["redox_electron_count"])
    exchange_current_density = float(constants["blank_exchange_current_density_A_per_cm2"])
    alpha = float(constants["barrier_transfer_coefficient"])
    if min(conductivity, area_cm2, spacing_m, electron_count, exchange_current_density) <= 0.0:
        raise AdapterError("electrolyte and electrode geometry constants must be positive")
    if not 0.0 < alpha <= 1.0:
        raise AdapterError("barrier transfer coefficient must lie in (0, 1]")

    series_resistance = spacing_m / (conductivity * area_m2)
    blank_rct = blank_vt / (electron_count * exchange_current_density * area_cm2)
    delta_surface_potential = abs(target_psi - blank_psi)
    barrier_factor = math.exp(alpha * delta_surface_potential / blank_vt)
    target_rct = blank_rct * barrier_factor
    blank_cdl = blank_cap * area_cm2
    target_cdl = target_cap * area_cm2
    if target_rct <= blank_rct * 1.01:
        raise AdapterError("computed target Rct contrast is too small to define a positive design")

    common = {
        "series_resistance_ohm": series_resistance,
        "cpe_exponent": float(constants["cpe_exponent"]),
        "warburg_coefficient_ohm_s_half": float(
            constants["warburg_coefficient_ohm_s_half"]
        ),
        "frequency_min_Hz": float(constants["frequency_min_Hz"]),
        "frequency_max_Hz": float(constants["frequency_max_Hz"]),
        "points_per_decade": int(constants["points_per_decade"]),
    }
    blank = dict(
        common,
        charge_transfer_resistance_ohm=blank_rct,
        double_layer_capacitance_F=blank_cdl,
        phase_permutation=0,
    )
    target = dict(
        common,
        charge_transfer_resistance_ohm=target_rct,
        double_layer_capacitance_F=target_cdl,
        phase_permutation=0,
    )
    negative = dict(target, phase_permutation=1)
    for label, params in {
        "blank_eis": blank,
        "target_eis": target,
        "phase_scrambled_negative": negative,
    }.items():
        if not all(math.isfinite(float(value)) for value in params.values()):
            raise AdapterError(f"{label} contains a non-finite parameter")
    return {
        "blank_eis": blank,
        "target_eis": target,
        "phase_scrambled_negative": negative,
    }


def _owned_path(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    root = root.resolve()
    if path != root and root not in path.parents:
        raise AdapterError(f"record path escapes the study: {relative!r}")
    return path


def record_reference(root: Path, path: Path, record: dict[str, Any]) -> dict[str, Any]:
    path = path.resolve()
    root = root.resolve()
    if root not in path.parents:
        raise AdapterError(f"record path is outside the study: {path}")
    _candidate(record, (record.get("engine") or {}).get("id", ""),
               allow_contradicted=True)
    return {
        "path": path.relative_to(root).as_posix(),
        "engine": record["engine"]["id"],
        "verdict": record["verdict"],
        "request_sha256": record["request_sha256"],
        "result_sha256": record["result_sha256"],
        "file_sha256": file_sha256(path),
    }


def _load_reference(root: Path, ref: dict[str, Any], *, target: bool = False) -> dict[str, Any]:
    path = _owned_path(root, str(ref.get("path", "")))
    if not path.is_file():
        raise AdapterError(f"referenced record is missing: {path}")
    import json

    record = json.loads(path.read_text(encoding="utf-8"))
    _candidate(record, str(ref.get("engine", "")), allow_contradicted=target)
    checks = {
        "verdict": record.get("verdict"),
        "request_sha256": record.get("request_sha256"),
        "result_sha256": record.get("result_sha256"),
        "file_sha256": file_sha256(path),
    }
    for key, actual in checks.items():
        if ref.get(key) != actual:
            raise AdapterError(f"referenced record {path.name} changed at {key}")
    return record


def build_adapter_record(
    *,
    root: Path,
    adapter_id: str,
    source_records: dict[str, tuple[Path, dict[str, Any]]],
    target_records: dict[str, tuple[Path, dict[str, Any]]],
    constants: dict[str, Any],
    equations: list[str],
    assumptions: list[str],
) -> dict[str, Any]:
    sources = {key: record_reference(root, *value) for key, value in source_records.items()}
    targets = {key: record_reference(root, *value) for key, value in target_records.items()}
    source_payload = {key: value[1] for key, value in source_records.items()}
    if adapter_id == "binding_charge_to_moscap.v1":
        derived = derive_moscap_requests(
            source_payload["blank_transduction"], source_payload["target_transduction"],
            constants,
        )
    elif adapter_id == "device_electrostatics_to_randles.v1":
        derived = derive_eis_requests(
            source_payload["solution"], source_payload["blank_moscap"],
            source_payload["target_moscap"], constants,
        )
    else:
        raise AdapterError(f"unknown adapter {adapter_id!r}")
    expected_verdicts = {
        label: ("contradicted" if label == "phase_scrambled_negative" else "supported")
        for label in derived
    }
    for label, (_, record) in target_records.items():
        if label not in derived:
            raise AdapterError(f"target {label!r} is not produced by {adapter_id}")
        if record.get("request", {}).get("params") != derived[label]:
            raise AdapterError(f"target request {label!r} does not equal the derived request")
        if record.get("verdict") != expected_verdicts[label]:
            raise AdapterError(
                f"target {label!r} has verdict {record.get('verdict')!r}, expected "
                f"{expected_verdicts[label]!r}"
            )
    payload = {
        "schema": "physroute.content_addressed_model_adapter.v1",
        "adapter_id": adapter_id,
        "source_records": sources,
        "constants": constants,
        "equations": equations,
        "assumptions": assumptions,
        "derived_requests": derived,
        "target_records": targets,
    }
    return dict(payload, adapter_sha256=digest(payload))


def verify_adapter_record(record: dict[str, Any], root: Path = ROOT) -> None:
    payload = {key: value for key, value in record.items() if key != "adapter_sha256"}
    if digest(payload) != record.get("adapter_sha256"):
        raise AdapterError("adapter payload hash mismatch")
    if record.get("schema") != "physroute.content_addressed_model_adapter.v1":
        raise AdapterError("unknown adapter schema")
    sources = {
        key: _load_reference(root, ref)
        for key, ref in record.get("source_records", {}).items()
    }
    targets = {
        key: _load_reference(root, ref, target=True)
        for key, ref in record.get("target_records", {}).items()
    }
    adapter_id = record.get("adapter_id")
    constants = record.get("constants", {})
    if adapter_id == "binding_charge_to_moscap.v1":
        expected = derive_moscap_requests(
            sources["blank_transduction"], sources["target_transduction"], constants
        )
    elif adapter_id == "device_electrostatics_to_randles.v1":
        expected = derive_eis_requests(
            sources["solution"], sources["blank_moscap"], sources["target_moscap"],
            constants,
        )
    else:
        raise AdapterError(f"unknown adapter {adapter_id!r}")
    if stable_bytes(expected) != stable_bytes(record.get("derived_requests")):
        raise AdapterError("stored derived requests do not reproduce from the pinned sources")
    if set(targets) != set(expected):
        raise AdapterError("adapter target inventory does not match its derived requests")
    for label, target in targets.items():
        expected_verdict = (
            "contradicted" if label == "phase_scrambled_negative" else "supported"
        )
        if target.get("verdict") != expected_verdict:
            raise AdapterError(
                f"target record {label!r} has verdict {target.get('verdict')!r}, "
                f"expected {expected_verdict!r}"
            )
        if target.get("request", {}).get("params") != expected[label]:
            raise AdapterError(f"target record {label!r} is not the derived request")
