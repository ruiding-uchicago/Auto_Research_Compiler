#!/usr/bin/env python3
"""Real 2-D DEVSIM FET response to a bounded effective ChemFET gate shift."""

from __future__ import annotations

import math
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
LANE = HERE.parent
SIDECAR = LANE / "studies" / "chemfet_device"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(SIDECAR))

from _wire import emit, gate, guard_main, read_params  # noqa: E402
from chemfet_device import (  # noqa: E402
    compare_cases,
    default_device_root,
    default_python,
    run_devsim_case,
    source_hash_manifest,
    validate_case,
)


def _gate_values(low: float, high: float, count: int) -> list[float]:
    if count == 1:
        return [low]
    return [low + index * (high - low) / (count - 1) for index in range(count)]


def _point_at(comparison, baseline_gate):
    matches = [
        point for point in comparison["points"]
        if abs(point["baseline_gate_voltage_V"] - baseline_gate) <= 1e-10
    ]
    if len(matches) != 1:
        raise RuntimeError(
            f"expected one DEVSIM comparison point at gate {baseline_gate}, found {len(matches)}"
        )
    return matches[0]


def body() -> None:
    p = read_params()
    shift = float(p["effective_gate_voltage_shift_V"])
    shift_half = float(p["effective_gate_shift_half_width_V"])
    drain = float(p["drain_voltage_V"])
    gate_low = float(p["gate_sweep_min_V"])
    gate_high = float(p["gate_sweep_max_V"])
    gate_count = int(round(p["gate_point_count"]))
    current_floor = float(p["current_floor_A_per_cm"])
    baseline_gates = _gate_values(gate_low, gate_high, gate_count)
    shifts = [shift - shift_half, shift, shift + shift_half]

    device_root = default_device_root().resolve()
    fixture_dir = (device_root / "fixture_inputs").resolve()
    python = default_python().absolute()
    source_hashes_before = source_hash_manifest(device_root, fixture_dir)

    with tempfile.TemporaryDirectory(prefix="physroute-devsim-fet-") as temp:
        work_root = Path(temp)
        baseline_case = run_devsim_case(
            python=python,
            device_root=device_root,
            fixture_dir=fixture_dir,
            sidecar_root=work_root,
            label="baseline",
            drain_voltage=drain,
            gate_values=baseline_gates,
        )
        baseline_summary = validate_case(baseline_case, baseline_gates, drain)
        comparisons = []
        shifted_summaries = []
        for index, candidate_shift in enumerate(shifts):
            shifted_gates = [value + candidate_shift for value in baseline_gates]
            shifted_case = run_devsim_case(
                python=python,
                device_root=device_root,
                fixture_dir=fixture_dir,
                sidecar_root=work_root,
                label=f"shift_{index}",
                drain_voltage=drain,
                gate_values=shifted_gates,
            )
            summary = validate_case(shifted_case, shifted_gates, drain)
            shifted_summaries.append(summary)
            comparisons.append(
                compare_cases(
                    baseline_summary, summary, baseline_gates, candidate_shift,
                    current_floor,
                )
            )

    source_hashes_after = source_hash_manifest(device_root, fixture_dir)
    nominal_recommendation = comparisons[1]["operating_point_recommendation"]
    if nominal_recommendation.get("status") != "recommended":
        raise RuntimeError("nominal shift produced no valid DEVSIM operating point")
    recommended_gate = float(nominal_recommendation["baseline_gate_voltage_V"])
    points = [_point_at(comparison, recommended_gate) for comparison in comparisons]
    signals = [float(point["relative_signal"]) for point in points]
    value = signals[1]
    low, high = min(signals), max(signals)
    uncertainty = {
        "kind": "sensitivity_interval",
        "low": low,
        "high": high,
        "half_width": 0.5 * (high - low),
        "relative_half_width": (
            0.5 * (high - low) / max(abs(value), 1e-300)
        ),
        "ladder": [
            {"level": f"effective gate shift {candidate_shift:+.9g} V", "value": signal}
            for candidate_shift, signal in zip(shifts, signals)
        ],
        "basis": (
            "The real 2-D DEVSIM transfer problem is rerun at the low, nominal and high "
            "effective-gate shifts from the upstream transduction interval. The resulting "
            "signal spread is input sensitivity, not numerical or statistical uncertainty."
        ),
    }
    maximum_kcl = max(
        [baseline_summary["max_all_terminal_kcl_relative_error"]]
        + [summary["max_all_terminal_kcl_relative_error"] for summary in shifted_summaries]
    )
    all_solver_gates = (
        baseline_summary["all_solver_and_device_gates_pass"]
        and all(summary["all_solver_and_device_gates_pass"] for summary in shifted_summaries)
        and all(comparison["eligible_point_count"] > 0 for comparison in comparisons)
    )
    gates = [
        gate(
            "all_baseline_and_shifted_devsim_runs_pass", "numerical",
            all_solver_gates,
            f"baseline plus {len(shifts)} shifted transfer sweeps; maximum terminal KCL "
            f"relative residual {maximum_kcl:.3e}",
        ),
        gate(
            "read_only_device_sources_remain_unchanged", "numerical",
            source_hashes_before == source_hashes_after,
            f"source hashes before/after agree: {source_hashes_before == source_hashes_after}",
        ),
        gate(
            "recommended_operating_point_has_finite_current", "physical",
            all(
                math.isfinite(float(point["baseline_drain_current_A_per_cm"]))
                and math.isfinite(float(point["shifted_drain_current_A_per_cm"]))
                for point in points
            ),
            f"recommended baseline gate {recommended_gate:+.6g} V; nominal signal "
            f"{value:+.6g}",
        ),
    ]
    nominal_point = points[1]
    emit({
        "ok": True,
        "engine_version": "DEVSIM real 2-D four-terminal nMOS transfer driver",
        "observable": {
            "name": "recommended_relative_drain_current_signal",
            "value": value,
            "unit": "-",
            "uncertainty": uncertainty,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "recommended_baseline_gate_voltage_V", "value": recommended_gate, "unit": "V"},
                {"name": "baseline_drain_current_A_per_cm", "value": nominal_point["baseline_drain_current_A_per_cm"], "unit": "A/cm"},
                {"name": "shifted_drain_current_A_per_cm", "value": nominal_point["shifted_drain_current_A_per_cm"], "unit": "A/cm"},
                {"name": "maximum_terminal_kcl_relative_error", "value": maximum_kcl, "unit": "-"},
            ],
            "effective_gate_shift_ladder_V": shifts,
            "relative_signal_ladder": signals,
            "source_sha256": source_hashes_before,
            "device_model": (
                "Synthetic/reference-equation 2-D four-terminal nMOS fixture; drain current "
                "is A/cm of implicit out-of-plane depth. This is not a calibrated fabricated "
                "ChemFET or a detection-limit measurement."
            ),
        },
    })


if __name__ == "__main__":
    guard_main(body)
