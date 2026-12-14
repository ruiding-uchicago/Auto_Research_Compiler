#!/usr/bin/env python3
"""CPU-only device-side ChemFET transduction sidecar.

This wrapper accepts an externally supplied effective gate-voltage shift.  It
does not infer the shift from chemistry and does not claim a binding model.  It
runs the read-only DEVSIM transfer driver once for the baseline gate sweep and
once for the shifted sweep, then joins the two curves point by point.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import subprocess
import sys
from pathlib import Path
from typing import Any


SCHEMA = "physroute.chemfet_device_sidecar.v1"
CURRENT_FLOOR_A_PER_CM = 1.0e-6
DEFAULT_GATE_VALUES = (-0.8, -0.4, 0.0, 0.4, 0.8)
DEFAULT_GATE_MIN_V = -1.0
DEFAULT_GATE_MAX_V = 1.0
DEFAULT_DRAIN_V = 0.05
TRANSFER_SCRIPT_NAME = "verifier/transfer_case.py"
FIXTURE_FILES = ("gmsh_mos2d.msh", "gmsh_mos2d_create.py")


class SidecarError(RuntimeError):
    """A fail-closed input, subprocess, or output validation error."""


def lane_root() -> Path:
    # chemfet_device/ -> studies/ -> verifier/
    return Path(__file__).resolve().parents[2]


def workspaces_root() -> Path:
    return Path(os.environ.get("PHYSROUTE_WORKSPACES_ROOT", str(lane_root().parent)))


def default_device_root() -> Path:
    return Path(os.environ.get("PHYSROUTE_DEVSIM_FET_ROOT", str(workspaces_root() / "devsim_fet")))


def default_python() -> Path:
    return Path(os.environ.get("PHYSROUTE_PYTHON_DEVSIM",
                               str(workspaces_root() / "devsim" / ".venv" / "bin" / "python")))


def parse_gate_values(value: str) -> list[float]:
    try:
        values = [float(item.strip()) for item in value.split(",") if item.strip()]
    except ValueError as exc:
        raise SidecarError(f"invalid gate sweep: {value!r}") from exc
    if not values:
        raise SidecarError("gate sweep is empty")
    if any(not math.isfinite(item) for item in values):
        raise SidecarError("gate sweep contains a non-finite value")
    if any(left >= right for left, right in zip(values, values[1:])):
        raise SidecarError("gate sweep must be strictly increasing")
    return values


def parse_bool(value: str, field: str) -> bool:
    normalized = str(value).strip().lower()
    if normalized not in {"true", "false"}:
        raise SidecarError(f"{field} is not boolean: {value!r}")
    return normalized == "true"


def finite_float(row: dict[str, str], field: str, source: Path) -> float:
    try:
        value = float(row[field])
    except (KeyError, TypeError, ValueError) as exc:
        raise SidecarError(f"{source}: {field} is not numeric in row {row}") from exc
    if not math.isfinite(value):
        raise SidecarError(f"{source}: {field} is not finite")
    return value


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        raise SidecarError(f"expected DEVSIM output is missing: {path}")
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise SidecarError(f"DEVSIM output is empty: {path}")
    return rows


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def relative_path(path: Path, root: Path) -> str:
    return str(path.resolve().relative_to(root.resolve()))


def ensure_within(path: Path, root: Path, label: str) -> Path:
    resolved = path.resolve()
    try:
        resolved.relative_to(root.resolve())
    except ValueError as exc:
        raise SidecarError(f"{label} must remain inside {root}: {resolved}") from exc
    return resolved


def source_hash_manifest(device_root: Path, fixture_dir: Path) -> dict[str, str]:
    driver = device_root / TRANSFER_SCRIPT_NAME
    return {
        TRANSFER_SCRIPT_NAME: sha256_file(driver),
        **{f"fixture_inputs/{name}": sha256_file(fixture_dir / name) for name in FIXTURE_FILES},
    }


def validate_roots(sidecar_root: Path, device_root: Path, fixture_dir: Path, python: Path) -> None:
    if not device_root.is_dir():
        raise SidecarError(f"device workspace is missing: {device_root}")
    if not fixture_dir.is_dir():
        raise SidecarError(f"device fixture directory is missing: {fixture_dir}")
    if not python.is_file() or not os.access(python, os.X_OK):
        raise SidecarError(f"DEVSIM Python interpreter is missing or not executable: {python}")
    script = device_root / TRANSFER_SCRIPT_NAME
    if not script.is_file():
        raise SidecarError(f"read-only DEVSIM transfer driver is missing: {script}")
    for name in FIXTURE_FILES:
        if not (fixture_dir / name).is_file():
            raise SidecarError(f"read-only DEVSIM fixture file is missing: {fixture_dir / name}")
    # All generated files are required to stay under the sidecar.  This catches
    # accidental use of the read-only sibling as a work directory early.
    if not sidecar_root.is_dir():
        raise SidecarError(f"sidecar root is missing: {sidecar_root}")


def validate_gate_range(values: list[float], label: str, lower: float, upper: float) -> None:
    if any(value < lower or value > upper for value in values):
        raise SidecarError(
            f"{label} gate sweep leaves the declared device-model range "
            f"[{lower:g}, {upper:g}] V: {values}"
        )


def command_for_case(
    *,
    python: Path,
    device_root: Path,
    fixture_dir: Path,
    work_dir: Path,
    output_dir: Path,
    case: str,
    drain_voltage: float,
    gate_values: list[float],
) -> list[str]:
    script = device_root / TRANSFER_SCRIPT_NAME
    gate_arg = ",".join(format(value, ".12g") for value in gate_values)
    return [
        str(python),
        str(script),
        "--fixture-dir",
        str(fixture_dir),
        "--work-dir",
        str(work_dir),
        "--output",
        str(output_dir / "transfer.csv"),
        "--carrier-output",
        str(output_dir / "carrier_minima.csv"),
        "--continuity-output",
        str(output_dir / "current_continuity.csv"),
        "--case",
        case,
        "--drain-voltage",
        format(drain_voltage, ".12g"),
        "--gate-values=" + gate_arg,
    ]


def run_devsim_case(
    *,
    python: Path,
    device_root: Path,
    fixture_dir: Path,
    sidecar_root: Path,
    label: str,
    drain_voltage: float,
    gate_values: list[float],
) -> dict[str, Any]:
    output_dir = sidecar_root / "runs" / label
    work_dir = output_dir / "device_output"
    output_dir.mkdir(parents=True, exist_ok=True)
    command = command_for_case(
        python=python,
        device_root=device_root,
        fixture_dir=fixture_dir,
        work_dir=work_dir,
        output_dir=output_dir,
        case=label,
        drain_voltage=drain_voltage,
        gate_values=gate_values,
    )
    log_path = output_dir / "stdout.txt"
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.setdefault("DEVSIM_LOCATION_CHECK", "0")
    try:
        with log_path.open("w", encoding="utf-8") as log_handle:
            completed = subprocess.run(
                command,
                cwd=str(device_root),
                env=env,
                stdout=log_handle,
                stderr=subprocess.STDOUT,
                text=True,
                check=False,
                timeout=900,
            )
    except OSError as exc:
        raise SidecarError(f"could not start DEVSIM case {label}: {exc}") from exc
    log_text = log_path.read_text(encoding="utf-8")
    if completed.returncode != 0 or f"CASE_CONVERGED {label}" not in log_text:
        tail = "\n".join(log_text.splitlines()[-12:])
        raise SidecarError(
            f"DEVSIM case {label} failed with exit {completed.returncode}; log tail:\n{tail}"
        )
    return {
        "label": label,
        "command": command,
        "returncode": completed.returncode,
        "stdout": relative_path(log_path, sidecar_root),
        "transfer": read_csv(output_dir / "transfer.csv"),
        "carrier": read_csv(output_dir / "carrier_minima.csv"),
        "continuity": read_csv(output_dir / "current_continuity.csv"),
        "files": {
            "transfer": relative_path(output_dir / "transfer.csv", sidecar_root),
            "carrier": relative_path(output_dir / "carrier_minima.csv", sidecar_root),
            "continuity": relative_path(output_dir / "current_continuity.csv", sidecar_root),
        },
    }


def index_rows(rows: list[dict[str, str]], field: str, source: str) -> dict[float, dict[str, str]]:
    indexed: dict[float, dict[str, str]] = {}
    for row in rows:
        value = finite_float(row, field, Path(source))
        if value in indexed:
            raise SidecarError(f"duplicate {field}={value} in {source}")
        indexed[value] = row
    return indexed


def validate_case(case: dict[str, Any], gate_values: list[float], drain_voltage: float) -> dict[str, Any]:
    transfer_rows = case["transfer"]
    carrier_rows = case["carrier"]
    continuity_rows = case["continuity"]
    expected = {round(value, 12) for value in gate_values}
    transfer_by_gate = index_rows(transfer_rows, "gate_voltage_V", case["label"] + "/transfer.csv")
    continuity_by_gate = index_rows(
        continuity_rows, "gate_voltage_V", case["label"] + "/current_continuity.csv"
    )
    observed = {round(value, 12) for value in transfer_by_gate}
    if observed != expected:
        raise SidecarError(
            f"{case['label']}: gate points differ from request: observed {sorted(observed)}, "
            f"expected {sorted(expected)}"
        )
    if set(continuity_by_gate) != set(transfer_by_gate):
        raise SidecarError(f"{case['label']}: transfer and continuity gate rows do not align")

    carrier_by_gate: dict[float, list[dict[str, str]]] = {}
    for row in carrier_rows:
        gate = finite_float(row, "gate_voltage_V", Path(case["label"] + "/carrier_minima.csv"))
        carrier_by_gate.setdefault(gate, []).append(row)

    point_gates: list[dict[str, Any]] = []
    for requested_gate in gate_values:
        key = min(transfer_by_gate, key=lambda value: abs(value - requested_gate))
        if abs(key - requested_gate) > 1.0e-10:
            raise SidecarError(f"{case['label']}: cannot align gate point {requested_gate}")
        row = transfer_by_gate[key]
        continuity = continuity_by_gate[key]
        converged = row.get("convergence_status") == "converged"
        carrier_ok = parse_bool(
            row.get("all_carrier_values_finite_nonnegative", ""),
            f"{case['label']} carrier gate {requested_gate}",
        )
        continuity_pass = parse_bool(
            continuity.get("continuity_pass", ""),
            f"{case['label']} continuity gate {requested_gate}",
        )
        kcl_pass = parse_bool(
            continuity.get("kcl_pass", ""),
            f"{case['label']} KCL gate {requested_gate}",
        )
        source_drain_relative = finite_float(
            continuity, "source_drain_relative_error", Path(case["label"] + "/current_continuity.csv")
        )
        kcl_relative = finite_float(
            continuity, "all_terminal_kcl_relative_error", Path(case["label"] + "/current_continuity.csv")
        )
        continuity_rtol = finite_float(
            continuity, "continuity_rtol", Path(case["label"] + "/current_continuity.csv")
        )
        kcl_rtol = finite_float(continuity, "kcl_rtol", Path(case["label"] + "/current_continuity.csv"))
        current = finite_float(row, "drain_total_current_A_per_cm", Path(case["label"] + "/transfer.csv"))
        current_magnitude = abs(current)
        recomputed_continuity = source_drain_relative <= continuity_rtol
        recomputed_kcl = kcl_relative <= kcl_rtol
        point_gates.append(
            {
                "gate_voltage_V": requested_gate,
                "drain_voltage_V": finite_float(row, "drain_voltage_V", Path(case["label"] + "/transfer.csv")),
                "drain_current_A_per_cm": current,
                "drain_current_magnitude_A_per_cm": current_magnitude,
                "converged": converged,
                "carrier_values_finite_nonnegative": carrier_ok,
                "source_drain_continuity_pass": continuity_pass and recomputed_continuity,
                "all_terminal_kcl_pass": kcl_pass and recomputed_kcl,
                "source_drain_relative_error": source_drain_relative,
                "all_terminal_kcl_relative_error": kcl_relative,
                "gates_pass": all((converged, carrier_ok, continuity_pass, kcl_pass,
                                    recomputed_continuity, recomputed_kcl)),
            }
        )
        if abs(point_gates[-1]["drain_voltage_V"] - drain_voltage) > 1.0e-12:
            raise SidecarError(f"{case['label']}: drain voltage changed unexpectedly")
        if len(carrier_by_gate.get(key, [])) < 2:
            raise SidecarError(f"{case['label']}: expected carrier rows are missing at gate {requested_gate}")
    return {
        "label": case["label"],
        "points": point_gates,
        "all_solver_and_device_gates_pass": all(point["gates_pass"] for point in point_gates),
        "max_source_drain_relative_error": max(point["source_drain_relative_error"] for point in point_gates),
        "max_all_terminal_kcl_relative_error": max(point["all_terminal_kcl_relative_error"] for point in point_gates),
    }


def compare_cases(
    baseline: dict[str, Any],
    shifted: dict[str, Any],
    baseline_gates: list[float],
    shift: float,
    current_floor: float,
) -> dict[str, Any]:
    if len(baseline["points"]) != len(shifted["points"]):
        raise SidecarError("baseline and shifted point counts differ")
    points: list[dict[str, Any]] = []
    for base_point, shifted_point, base_gate in zip(
        baseline["points"], shifted["points"], baseline_gates
    ):
        expected_shifted_gate = base_gate + shift
        if abs(shifted_point["gate_voltage_V"] - expected_shifted_gate) > 1.0e-10:
            raise SidecarError("baseline/shifted gate mapping is not the requested effective shift")
        base_current = float(base_point["drain_current_A_per_cm"])
        shifted_current = float(shifted_point["drain_current_A_per_cm"])
        base_magnitude = abs(base_current)
        shifted_magnitude = abs(shifted_current)
        denominator = max(base_magnitude, current_floor)
        relative_signal = (shifted_magnitude - base_magnitude) / denominator
        current_gate = base_magnitude >= current_floor
        all_gates_pass = bool(
            base_point["gates_pass"] and shifted_point["gates_pass"] and current_gate
        )
        points.append(
            {
                "baseline_gate_voltage_V": base_gate,
                "shifted_gate_voltage_V": expected_shifted_gate,
                "effective_gate_shift_V": shift,
                "baseline_drain_current_A_per_cm": base_current,
                "shifted_drain_current_A_per_cm": shifted_current,
                "baseline_drain_current_magnitude_A_per_cm": base_magnitude,
                "shifted_drain_current_magnitude_A_per_cm": shifted_magnitude,
                "relative_signal": relative_signal,
                "baseline_current_above_floor": current_gate,
                "baseline_gates_pass": base_point["gates_pass"],
                "shifted_gates_pass": shifted_point["gates_pass"],
                "gates_pass": all_gates_pass,
            }
        )
    eligible = [point for point in points if point["gates_pass"]]
    recommendation = None
    if eligible:
        selected = max(eligible, key=lambda point: abs(point["relative_signal"]))
        recommendation = {
            "status": "recommended",
            "baseline_gate_voltage_V": selected["baseline_gate_voltage_V"],
            "shifted_gate_voltage_V": selected["shifted_gate_voltage_V"],
            "effective_gate_shift_V": shift,
            "relative_signal": selected["relative_signal"],
            "baseline_drain_current_A_per_cm": selected["baseline_drain_current_A_per_cm"],
            "shifted_drain_current_A_per_cm": selected["shifted_drain_current_A_per_cm"],
            "selection_rule": "largest absolute relative drain-current signal among points passing all gates and current floor",
        }
    else:
        recommendation = {
            "status": "no_operating_point",
            "reason": "no baseline/shifted gate point passed all solver, carrier, continuity, KCL, and current-floor gates",
        }
    return {
        "points": points,
        "eligible_point_count": len(eligible),
        "operating_point_recommendation": recommendation,
    }


def build_result(
    *,
    args: argparse.Namespace,
    sidecar_root: Path,
    device_root: Path,
    fixture_dir: Path,
    python: Path,
    baseline_case: dict[str, Any],
    shifted_case: dict[str, Any],
    baseline_summary: dict[str, Any],
    shifted_summary: dict[str, Any],
    comparison: dict[str, Any],
    source_hashes: dict[str, str],
) -> dict[str, Any]:
    all_gates_pass = (
        baseline_summary["all_solver_and_device_gates_pass"]
        and shifted_summary["all_solver_and_device_gates_pass"]
        and comparison["eligible_point_count"] > 0
    )
    return {
        "schema": SCHEMA,
        "status": "supported" if all_gates_pass else "inconclusive",
        "input": {
            "effective_gate_shift_V": args.effective_gate_shift,
            "baseline_gate_values_V": args.gate_values,
            "shifted_gate_values_V": [value + args.effective_gate_shift for value in args.gate_values],
            "drain_voltage_V": args.drain_voltage,
            "current_floor_A_per_cm": args.current_floor,
            "device_model_gate_range_V": [args.gate_min, args.gate_max],
            "shift_source": "external caller; no binding chemistry is inferred by this sidecar",
        },
        "device_model": {
            "workspace": str(device_root),
            "fixture_dir": str(fixture_dir),
            "interpreter": str(python),
            "driver": TRANSFER_SCRIPT_NAME,
            "current_unit": "A/cm",
            "current_interpretation": "2-D DEVSIM contact current per centimetre of implicit out-of-plane depth",
            "source_sha256": source_hashes,
        },
        "baseline": {
            "summary": baseline_summary,
            "files": baseline_case["files"],
        },
        "shifted": {
            "summary": shifted_summary,
            "files": shifted_case["files"],
        },
        "comparison": comparison,
        "gates": {
            "baseline_solver_and_device_gates": baseline_summary["all_solver_and_device_gates_pass"],
            "shifted_solver_and_device_gates": shifted_summary["all_solver_and_device_gates_pass"],
            "at_least_one_operating_point": comparison["eligible_point_count"] > 0,
        },
        "limitations": [
            "The effective gate shift is an externally supplied device-side input; no PFAS binding, receptor, occupancy, surface-charge, or Debye-screening model is included.",
            "The upstream DEVSIM fixture is a bounded synthetic/reference-equation 2-D four-terminal nMOS model, not a calibrated or measured ChemFET.",
            "Reported drain current is A/cm for the 2-D formulation, not a full-device current.",
            "A relative signal is a transfer-curve response to the supplied shift, not a detection limit, selectivity, affinity, or concentration calibration.",
            "The operating-point recommendation maximizes simulated relative signal subject to local gates; it is not a fabrication or bias-safety recommendation.",
        ],
    }


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--effective-gate-shift", type=float, required=True, help="external effective gate shift in V")
    result.add_argument(
        "--gate-values",
        default=",".join(format(value, ".12g") for value in DEFAULT_GATE_VALUES),
        help="strictly increasing baseline gate values in V",
    )
    result.add_argument("--drain-voltage", type=float, default=DEFAULT_DRAIN_V)
    result.add_argument("--gate-min", type=float, default=DEFAULT_GATE_MIN_V)
    result.add_argument("--gate-max", type=float, default=DEFAULT_GATE_MAX_V)
    result.add_argument("--current-floor", type=float, default=CURRENT_FLOOR_A_PER_CM)
    result.add_argument("--device-root", type=Path, default=default_device_root())
    result.add_argument("--fixture-dir", type=Path, default=None)
    result.add_argument("--python", type=Path, default=default_python())
    result.add_argument("--output", type=Path, default=None)
    return result


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    sidecar_root = Path(__file__).resolve().parent
    args.device_root = args.device_root.resolve()
    # Keep the venv symlink intact.  Resolving it points at the framework's
    # bare Python binary and drops the venv site-packages containing DEVSIM.
    args.python = args.python.absolute()
    args.fixture_dir = (args.fixture_dir or args.device_root / "fixture_inputs").resolve()
    raw_output = args.output or Path("outputs/chemfet_device_result.json")
    args.output = raw_output if raw_output.is_absolute() else sidecar_root / raw_output
    args.output = ensure_within(args.output, sidecar_root, "output")
    args.gate_values = parse_gate_values(args.gate_values)
    if not math.isfinite(args.effective_gate_shift):
        raise SidecarError("effective gate shift must be finite")
    if not math.isfinite(args.drain_voltage) or args.drain_voltage < 0.0:
        raise SidecarError("drain voltage must be finite and nonnegative")
    if not math.isfinite(args.current_floor) or args.current_floor <= 0.0:
        raise SidecarError("current floor must be finite and positive")
    if not math.isfinite(args.gate_min) or not math.isfinite(args.gate_max) or args.gate_min >= args.gate_max:
        raise SidecarError("gate range must be finite and strictly increasing")
    shifted_gate_values = [value + args.effective_gate_shift for value in args.gate_values]
    validate_gate_range(args.gate_values, "baseline", args.gate_min, args.gate_max)
    validate_gate_range(shifted_gate_values, "shifted", args.gate_min, args.gate_max)
    validate_roots(sidecar_root, args.device_root, args.fixture_dir, args.python)
    source_hashes_before = source_hash_manifest(args.device_root, args.fixture_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)

    try:
        baseline_case = run_devsim_case(
            python=args.python,
            device_root=args.device_root,
            fixture_dir=args.fixture_dir,
            sidecar_root=sidecar_root,
            label="baseline",
            drain_voltage=args.drain_voltage,
            gate_values=args.gate_values,
        )
        shifted_case = run_devsim_case(
            python=args.python,
            device_root=args.device_root,
            fixture_dir=args.fixture_dir,
            sidecar_root=sidecar_root,
            label="shifted",
            drain_voltage=args.drain_voltage,
            gate_values=shifted_gate_values,
        )
        baseline_summary = validate_case(baseline_case, args.gate_values, args.drain_voltage)
        shifted_summary = validate_case(shifted_case, shifted_gate_values, args.drain_voltage)
        source_hashes_after = source_hash_manifest(args.device_root, args.fixture_dir)
        if source_hashes_after != source_hashes_before:
            raise SidecarError(
                "read-only DEVSIM driver or fixture hash changed during the run: "
                f"before={source_hashes_before}, after={source_hashes_after}"
            )
        comparison = compare_cases(
            baseline_summary,
            shifted_summary,
            args.gate_values,
            args.effective_gate_shift,
            args.current_floor,
        )
        result = build_result(
            args=args,
            sidecar_root=sidecar_root,
            device_root=args.device_root,
            fixture_dir=args.fixture_dir,
            python=args.python,
            baseline_case=baseline_case,
            shifted_case=shifted_case,
            baseline_summary=baseline_summary,
            shifted_summary=shifted_summary,
            comparison=comparison,
            source_hashes=source_hashes_before,
        )
        result["device_model"]["read_only_source_hashes_unchanged"] = True
    except SidecarError as exc:
        result = {
            "schema": SCHEMA,
            "status": "inconclusive",
            "error": str(exc),
            "input": {
                "effective_gate_shift_V": args.effective_gate_shift,
                "baseline_gate_values_V": args.gate_values,
                "shifted_gate_values_V": shifted_gate_values,
            },
            "limitations": ["No supported device response is published after a failed or invalid solver run."],
        }
        args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"CHEMFET_DEVICE_INCONCLUSIVE {exc}", file=sys.stderr)
        return 2
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        f"CHEMFET_DEVICE_{result['status'].upper()} "
        f"output={args.output} "
        f"recommended={result['comparison']['operating_point_recommendation']['status']}"
    )
    return 0 if result["status"] == "supported" else 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SidecarError as exc:
        print(f"CHEMFET_DEVICE_INCONCLUSIVE {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
