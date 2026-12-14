#!/usr/bin/env python3
"""Run DEVSIM transfer cases using the training-derived PFOS gate-shift interval."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from io_utils import ROOT, envelope, read_envelope, require_within, sha256_file, write_json


SIDECAR_MODULE = ROOT.parent / "chemfet_device" / "chemfet_device.py"
sys.path.insert(0, str(SIDECAR_MODULE.parent))
import chemfet_device as chemfet  # noqa: E402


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


BASELINE_GATES_V = _cfg("BASELINE_GATES_V", [-0.8, -0.6, -0.4, -0.2, 0.0, 0.2, 0.4, 0.6, 0.8])  # the DEVSIM baseline gate sweep, V
DRAIN_V = _cfg("DRAIN_V", 0.05)  # drain bias held for every DEVSIM case, V
CURRENT_FLOOR = _cfg("CURRENT_FLOOR", 1.0e-6)  # current floor for the threshold read, A per cm
GATE_RANGE_V = _cfg("GATE_RANGE_V", (-1.0, 1.0))  # the sidecar's accepted gate range; outside it a case is refused, V
# The smallest worst-case absolute relative current response that still counts as a robust
# operating point. Gate `robust_signal_gate_pass`.
MIN_WORST_CASE_ABSOLUTE_RELATIVE_SIGNAL = _cfg("MIN_WORST_CASE_ABSOLUTE_RELATIVE_SIGNAL", 0.01)
# Out-of-range negative control: a gate voltage outside GATE_RANGE_V, which the sidecar
# MUST reject before any solver directory is created.
OUT_OF_RANGE_CONTROL_GATES_V = _cfg("OUT_OF_RANGE_CONTROL_GATES_V", [1.05])
# A zero empirical shift must move the current by no more than this, relatively.
ZERO_SHIFT_CONTROL_MAX = _cfg("ZERO_SHIFT_CONTROL_MAX", 1.0e-10)


def _runtime_environment(sidecar_root: Path) -> None:
    for path in (sidecar_root / "tmp", sidecar_root / "home", sidecar_root / "xdg_cache"):
        path.mkdir(parents=True, exist_ok=True)
    os.environ["TMPDIR"] = str(sidecar_root / "tmp")
    os.environ["HOME"] = str(sidecar_root / "home")
    os.environ["XDG_CACHE_HOME"] = str(sidecar_root / "xdg_cache")
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"


def _cross_operating_point(comparisons: dict[str, dict[str, Any]]) -> dict[str, Any]:
    labels = ("low_response", "nominal", "high_response")
    candidates = []
    for index, gate in enumerate(BASELINE_GATES_V):
        points = {label: comparisons[label]["points"][index] for label in labels}
        all_pass = all(point["gates_pass"] for point in points.values())
        worst = min(abs(point["relative_signal"]) for point in points.values())
        candidates.append(
            {
                "baseline_gate_voltage_V": gate,
                "all_uncertainty_cases_pass": all_pass,
                "worst_case_absolute_relative_signal": worst,
                "relative_signal_by_case": {
                    label: points[label]["relative_signal"] for label in labels
                },
                "baseline_current_A_per_cm": points["nominal"][
                    "baseline_drain_current_A_per_cm"
                ],
                "shifted_current_A_per_cm_by_case": {
                    label: points[label]["shifted_drain_current_A_per_cm"]
                    for label in labels
                },
            }
        )
    eligible = [item for item in candidates if item["all_uncertainty_cases_pass"]]
    if not eligible:
        return {"status": "no_operating_point", "candidates": candidates}
    selected = max(
        eligible,
        key=lambda item: (item["worst_case_absolute_relative_signal"], -abs(item["baseline_gate_voltage_V"])),
    )
    return {
        "status": "recommended",
        **selected,
        "minimum_required_worst_case_absolute_relative_signal": MIN_WORST_CASE_ABSOLUTE_RELATIVE_SIGNAL,
        "robust_signal_gate_pass": selected["worst_case_absolute_relative_signal"] >= MIN_WORST_CASE_ABSOLUTE_RELATIVE_SIGNAL,
        "selection_rule": "maximize the minimum absolute relative current response across low/nominal/high empirical shift cases",
        "all_candidates": candidates,
    }


def build_payload(adapter_record: dict[str, Any], sidecar_root: Path) -> dict[str, Any]:
    sidecar_root = require_within(sidecar_root)
    sidecar_root.mkdir(parents=True, exist_ok=True)
    _runtime_environment(sidecar_root)
    adapter = adapter_record["payload"]
    target = adapter["target"]
    low_mV, high_mV = target["selection_delta_Vth_interval_mV"]
    shifts = {
        "low_response": -low_mV / 1000.0,
        "nominal": target["effective_DEVSIM_gate_shift_nominal_V"],
        "high_response": -high_mV / 1000.0,
        "zero_control": 0.0,
    }
    device_root = chemfet.default_device_root()
    fixture_dir = device_root / "fixture_inputs"
    python = chemfet.default_python()
    chemfet.validate_roots(sidecar_root, device_root, fixture_dir, python)
    source_before = chemfet.source_hash_manifest(device_root, fixture_dir)
    source_before["studies/chemfet_device/chemfet_device.py"] = sha256_file(SIDECAR_MODULE)
    failures = []

    def run(label: str, gate_values: list[float]):
        try:
            chemfet.validate_gate_range(gate_values, label, *GATE_RANGE_V)
            raw = chemfet.run_devsim_case(
                python=python,
                device_root=device_root,
                fixture_dir=fixture_dir,
                sidecar_root=sidecar_root,
                label=label,
                drain_voltage=DRAIN_V,
                gate_values=gate_values,
            )
            return raw, chemfet.validate_case(raw, gate_values, DRAIN_V)
        except Exception as error:
            failure = {
                "label": label,
                "error": {"type": type(error).__name__, "message": str(error)},
            }
            failures.append(failure)
            write_json(sidecar_root / "failures" / f"{label}.json", failure)
            return None, None

    baseline_raw, baseline_summary = run("baseline", BASELINE_GATES_V)
    shifted_raw: dict[str, Any] = {}
    shifted_summaries: dict[str, Any] = {}
    comparisons: dict[str, Any] = {}
    if baseline_summary is not None:
        for label, shift in shifts.items():
            gate_values = [value + shift for value in BASELINE_GATES_V]
            raw, summary = run(label, gate_values)
            if raw is not None and summary is not None:
                shifted_raw[label] = raw
                shifted_summaries[label] = summary
                comparisons[label] = chemfet.compare_cases(
                    baseline_summary,
                    summary,
                    BASELINE_GATES_V,
                    shift,
                    CURRENT_FLOOR,
                )

    before_negative_dirs = sorted(
        str(path.relative_to(sidecar_root)) for path in sidecar_root.glob("runs/*")
    )
    try:
        chemfet.validate_gate_range(list(OUT_OF_RANGE_CONTROL_GATES_V), "out_of_range_control", *GATE_RANGE_V)
    except chemfet.SidecarError as error:
        invalid_control = {
            "status": "pass",
            "input_gate_values_V": [1.05],
            "outcome": "rejected_before_DEVSIM",
            "error": str(error),
        }
    else:
        invalid_control = {
            "status": "fail",
            "input_gate_values_V": [1.05],
            "outcome": "unexpectedly accepted",
        }
    after_negative_dirs = sorted(
        str(path.relative_to(sidecar_root)) for path in sidecar_root.glob("runs/*")
    )
    invalid_control["no_solver_directory_created"] = before_negative_dirs == after_negative_dirs

    source_after = chemfet.source_hash_manifest(device_root, fixture_dir)
    source_after["studies/chemfet_device/chemfet_device.py"] = sha256_file(SIDECAR_MODULE)
    source_unchanged = source_before == source_after
    expected = {"low_response", "nominal", "high_response", "zero_control"}
    complete = baseline_summary is not None and set(comparisons) == expected
    operating = (
        _cross_operating_point(comparisons)
        if expected.issubset(comparisons)
        else {"status": "no_operating_point", "reason": "one or more DEVSIM cases failed"}
    )
    zero_max = (
        max(abs(point["relative_signal"]) for point in comparisons["zero_control"]["points"])
        if "zero_control" in comparisons
        else None
    )
    gates = {
        "empirical_adapter_selection_path_supported": adapter["status"] == "supported",
        "all_requested_DEVSIM_cases_completed": complete,
        "all_source_hashes_unchanged": source_unchanged,
        "zero_shift_control_le_1e_minus_10": zero_max is not None and zero_max <= ZERO_SHIFT_CONTROL_MAX,
        "out_of_range_input_rejected_before_solver": (
            invalid_control["status"] == "pass" and invalid_control["no_solver_directory_created"]
        ),
        "robust_operating_point_signal_at_least_1_percent": bool(
            operating.get("robust_signal_gate_pass", False)
        ),
    }
    device_only_gates = {
        name: value
        for name, value in gates.items()
        if name != "empirical_adapter_selection_path_supported"
    }
    status = (
        "supported"
        if all(gates.values())
        else "conditional_device_simulation"
        if all(device_only_gates.values())
        else "inconclusive"
    )
    return {
        "status": status,
        "adapter_payload_sha256": adapter_record["payload_sha256"],
        "empirical_input": {
            "added_PFOS_target_ppt": target["added_PFOS_concentration_ppt"],
            "measured_response_adapter_nominal_delta_Vth_mV": target["nominal_delta_Vth_mV"],
            "measured_response_adapter_selection_interval_mV": target[
                "selection_delta_Vth_interval_mV"
            ],
            "held_out_validation_diagnostic_interval_mV": target[
                "held_out_validation_diagnostic_interval_mV"
            ],
            "held_out_validation_used_for_device_cases": False,
            "DEVSIM_effective_shifts_V": shifts,
            "sign_mapping": "positive measured threshold shift maps to negative effective gate shift in the sidecar I(Vg + shift) convention",
        },
        "device_configuration": {
            "solver": "DEVSIM 2-D nMOS reference fixture through studies/chemfet_device",
            "drain_voltage_V": DRAIN_V,
            "baseline_gate_values_V": BASELINE_GATES_V,
            "device_model_gate_range_V": list(GATE_RANGE_V),
            "current_floor_A_per_cm": CURRENT_FLOOR,
            "generated_sidecar_root": str(sidecar_root.relative_to(ROOT)),
            "device_root_read_only": str(device_root),
            "interpreter": str(python),
        },
        "published_remote_gate_context_not_used_as_DEVSIM_parameters": {
            "receptor": "mono-amino-beta-cyclodextrin on reduced graphene oxide remote gate",
            "approximate_comparable_QCM_probe_density_per_nm2": 1.8,
            "sample_matrix": "tap water",
            "paper_gate_scan_V": [0.0, 1.5],
            "paper_drain_voltage_V": 0.05,
            "identifiability_note": "The source data do not identify DEVSIM oxide charge, mobility, capacitance, or receptor coverage on each FET gate; none is fitted here.",
        },
        "baseline_summary": baseline_summary,
        "shifted_summaries": shifted_summaries,
        "comparisons": comparisons,
        "robust_operating_point": operating,
        "negative_controls": {
            "zero_shift_max_absolute_relative_signal": zero_max,
            "out_of_range_gate": invalid_control,
        },
        "solver_failures": failures,
        "read_only_source_sha256_before": source_before,
        "read_only_source_sha256_after": source_after,
        "gates": gates,
        "claim_boundary": [
            "DEVSIM receives an empirical measured-response gate shift; no molecular electronic energy is converted to voltage.",
            "The DEVSIM fixture is a synthetic/reference 2-D nMOS and is not a calibrated model of the paper's CD4007UB transistor.",
            "The simulation checks operating-point transduction conditional on the empirical shift; it does not predict PFOS binding, detection limit, or selectivity.",
            "Current is A/cm of implicit out-of-plane depth, not a measured full-device current.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sidecar-root", type=Path, default=ROOT / "runs" / "devsim")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs" / "DEVICE_STAGE.json")
    args = parser.parse_args(argv)
    adapter = read_envelope(ROOT / "outputs" / "ADAPTER.json", "pfos_bcd.empirical_adapter.v1")
    record = envelope(
        "pfos_bcd.device_stage.v1",
        build_payload(adapter, require_within(args.sidecar_root)),
    )
    write_json(require_within(args.output), record)
    print(json.dumps(record, indent=2, sort_keys=True))
    return 0 if record["payload"]["status"] == "supported" else 2


if __name__ == "__main__":
    raise SystemExit(main())
