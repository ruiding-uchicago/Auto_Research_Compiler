#!/usr/bin/env python3
"""GFN2-xTB ALPB-water constrained refinement of supported UMA beta-CD poses."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import math
import os
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from io_utils import (  # noqa: E402
    content_hash,
    envelope,
    read_envelope,
    require_within,
    sha256_file,
    write_json,
)
from molecular_model import (  # noqa: E402
    atoms_from_content,
    fragment_atoms,
    geometry_diagnostics,
    geometry_gates,
)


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


FMAX_EV_PER_A = _cfg("XTB_STAGE_FMAX_EV_PER_A", 0.10)  # xTB BFGS force convergence tolerance, eV/A
MAX_STEPS = _cfg("XTB_STAGE_MAX_STEPS", 120)  # xTB BFGS step ceiling
MAX_STEP_A = _cfg("XTB_STAGE_MAX_STEP_A", 0.08)  # maximum single xTB BFGS displacement, A
SEPARATED_TRANSLATION_A = _cfg("XTB_STAGE_SEPARATED_TRANSLATION_A", 35.0)  # separated-reference translation, A
SEPARATED_RESIDUAL_MAX_EV = _cfg("XTB_STAGE_SEPARATED_RESIDUAL_MAX_EV", 0.15)  # the separated reference must come back within this of zero, eV


def _runtime_environment(threads: int) -> None:
    runtime = ROOT / "runtime" / "xtb"
    for path in (runtime / "tmp", runtime / "home", runtime / "xdg_cache"):
        path.mkdir(parents=True, exist_ok=True)
    os.environ["TMPDIR"] = str(runtime / "tmp")
    os.environ["HOME"] = str(runtime / "home")
    os.environ["XDG_CACHE_HOME"] = str(runtime / "xdg_cache")
    os.environ["OMP_NUM_THREADS"] = str(threads)
    os.environ["MKL_NUM_THREADS"] = str(threads)
    os.environ["OMP_STACKSIZE"] = "2G"
    os.environ["PYTHONHASHSEED"] = "0"


def _updated_geometry(source: dict[str, Any], positions, stage: dict[str, Any]) -> dict[str, Any]:
    geometry = dict(source)
    geometry["positions_A"] = [
        [float(component) for component in row] for row in positions
    ]
    history = list(geometry.get("geometry_stage_history", []))
    if "geometry_stage" in geometry:
        history.append(geometry["geometry_stage"])
    history.append(stage)
    geometry["geometry_stage_history"] = history
    geometry["geometry_stage"] = stage
    geometry.pop("geometry_sha256", None)
    geometry["geometry_sha256"] = content_hash(geometry)
    return geometry


def _calculator(XTB):
    return XTB(
        method="GFN2-xTB",
        solvent="water",
        accuracy=0.5,
        max_iterations=1000,
        electronic_temperature=300.0,
    )


def _run_case(source_record, XTB, BFGS, FixAtoms, np, run_dir, provenance):
    source = source_record["payload"]
    case_id = source["candidate_id"]
    if source.get("status") != "supported" or "relaxed_geometry" not in source:
        return {
            "candidate_id": case_id,
            "analyte": source["analyte"],
            "pose": source["pose"],
            "status": "inconclusive",
            "reason": "upstream UMA case was not supported",
            "upstream_status": source.get("status"),
            "upstream_record_payload_sha256": source_record["payload_sha256"],
            "provenance": provenance,
        }

    geometry = source["relaxed_geometry"]
    atoms = atoms_from_content(geometry)
    atoms.set_constraint(FixAtoms(indices=geometry["fixed_atom_indices"]))
    atoms.calc = _calculator(XTB)
    optimizer = BFGS(
        atoms,
        logfile=str(run_dir / "optimizer.log"),
        trajectory=None,
        maxstep=MAX_STEP_A,
    )
    optimizer.run(fmax=FMAX_EV_PER_A, steps=MAX_STEPS)
    force_max = float(np.linalg.norm(atoms.get_forces(apply_constraint=True), axis=1).max())
    complex_energy = float(atoms.get_potential_energy())
    fragments = [fragment_atoms(geometry, atoms, index) for index in range(2)]
    fragment_energies = []
    for fragment in fragments:
        fragment.calc = _calculator(XTB)
        fragment_energies.append(float(fragment.get_potential_energy()))
    interaction = complex_energy - sum(fragment_energies)

    separated = atoms.copy()
    host_indices = geometry["fragments"][0]["atom_indices"]
    guest_indices = geometry["fragments"][1]["atom_indices"]
    shift_x = (
        float(np.max(separated.positions[host_indices, 0]))
        + SEPARATED_TRANSLATION_A
        - float(np.min(separated.positions[guest_indices, 0]))
    )
    separated.positions[guest_indices, 0] += shift_x
    separated.set_constraint()
    separated.calc = _calculator(XTB)
    separated_complex = float(separated.get_potential_energy())
    separated_residual = separated_complex - sum(fragment_energies)
    separated_diagnostics = geometry_diagnostics(geometry, separated.positions)

    diagnostics = geometry_diagnostics(geometry, atoms.positions)
    gates = geometry_gates(geometry, diagnostics)
    gates.extend(
        [
            {
                "name": "optimizer_force_threshold_reached",
                "kind": "numerical",
                "status": "pass" if force_max <= 1.05 * FMAX_EV_PER_A else "fail",
                "detail": f"free-atom maximum force {force_max:.9f} eV/A",
            },
            {
                "name": "finite_bounded_ALPB_electronic_diagnostic",
                "kind": "numerical",
                "status": (
                    "pass"
                    if math.isfinite(interaction) and -20.0 < interaction < 5.0
                    else "fail"
                ),
                "detail": f"ALPB frozen-fragment interaction {interaction:.9f} eV",
            },
            {
                "name": "separated_reference_distance",
                "kind": "numerical",
                "status": (
                    "pass"
                    if separated_diagnostics["minimum_interfragment_heavy_distance_A"]
                    >= SEPARATED_TRANSLATION_A - 1.0e-6
                    else "fail"
                ),
                "detail": (
                    "minimum separated heavy-atom distance "
                    f"{separated_diagnostics['minimum_interfragment_heavy_distance_A']:.9f} A"
                ),
            },
            {
                "name": "separated_reference_near_zero",
                "kind": "numerical",
                "status": (
                    "pass"
                    if math.isfinite(separated_residual)
                    and abs(separated_residual) <= SEPARATED_RESIDUAL_MAX_EV
                    else "fail"
                ),
                "detail": f"separated ALPB residual {separated_residual:.9f} eV",
            },
            {
                "name": "declared_charge_retained",
                "kind": "physical",
                "status": "pass" if geometry["total_charge"] == -1 else "fail",
                "detail": f"declared total charge {geometry['total_charge']}",
            },
        ]
    )
    status = "supported" if all(gate["status"] == "pass" for gate in gates) else "inconclusive"
    refined = _updated_geometry(
        geometry,
        atoms.positions,
        {
            "producer": "GFN2-xTB ALPB-water CPU ASE-BFGS",
            "upstream_geometry_sha256": source["relaxed_geometry_sha256"],
            "optimizer_steps": int(optimizer.nsteps),
            "achieved_free_atom_fmax_eV_per_A": force_max,
            "fixed_atom_indices": geometry["fixed_atom_indices"],
        },
    )
    return {
        "candidate_id": case_id,
        "analyte": source["analyte"],
        "pose": source["pose"],
        "status": status,
        "upstream_record_payload_sha256": source_record["payload_sha256"],
        "upstream_relaxed_geometry_sha256": source["relaxed_geometry_sha256"],
        "method": {
            "hamiltonian": "GFN2-xTB",
            "solvation": "ALPB water",
            "optimizer": "ASE BFGS",
            "fmax_eV_per_A": FMAX_EV_PER_A,
            "max_steps": MAX_STEPS,
            "max_step_A": MAX_STEP_A,
            "accuracy": 0.5,
            "max_scf_iterations": 1000,
            "electronic_temperature_K": 300.0,
            "fixed_core_atom_count": len(geometry["fixed_atom_indices"]),
        },
        "result": {
            "ALPB_water_electronic_frozen_fragment_interaction_eV": interaction,
            "ALPB_water_complex_electronic_energy_eV": complex_energy,
            "ALPB_water_fragment_electronic_energies_eV": fragment_energies,
            "ALPB_water_separated_electronic_residual_eV": separated_residual,
            "ALPB_water_separated_complex_electronic_energy_eV": separated_complex,
            "separated_minimum_interfragment_heavy_distance_A": separated_diagnostics[
                "minimum_interfragment_heavy_distance_A"
            ],
            "optimizer_steps": int(optimizer.nsteps),
            "achieved_free_atom_fmax_eV_per_A": force_max,
            "final_geometry_diagnostics": diagnostics,
        },
        "gates": gates,
        "refined_geometry": refined,
        "refined_geometry_sha256": refined["geometry_sha256"],
        "provenance": provenance,
        "claim_boundary": [
            "All energies are GFN2-xTB electronic diagnostics under an implicit ALPB-water model.",
            "They omit configurational entropy, explicit solvent/ions, standard state, surface immobilization, and electrode effects.",
            "They are not Delta G, Ka, occupancy, concentration, surface charge, or gate voltage and are not used by the empirical adapter.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", action="append", default=[])
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--uma-dir", type=Path, default=ROOT / "outputs" / "uma")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs" / "xtb")
    parser.add_argument("--summary-output", type=Path, default=ROOT / "outputs" / "XTB_STAGE.json")
    parser.add_argument("--run-root", type=Path, default=ROOT / "runs" / "xtb")
    args = parser.parse_args(argv)
    if not 1 <= args.threads <= 8:
        raise SystemExit("--threads must be in [1, 8]")
    uma_dir = require_within(args.uma_dir)
    output_dir = require_within(args.output_dir)
    summary_output = require_within(args.summary_output)
    run_root = require_within(args.run_root)
    _runtime_environment(args.threads)

    import numpy as np
    from ase.constraints import FixAtoms
    from ase.optimize import BFGS
    from xtb.ase.calculator import XTB

    provenance = {
        "device": "cpu",
        "python_executable": sys.executable,
        "python": sys.version.split()[0],
        "xtb_python": importlib.metadata.version("xtb"),
        "ase": importlib.metadata.version("ase"),
        "code_sha256": {
            "workers/xtb_stage.py": sha256_file(Path(__file__)),
            "molecular_model.py": sha256_file(ROOT / "molecular_model.py"),
            "io_utils.py": sha256_file(ROOT / "io_utils.py"),
        },
    }
    selected = set(args.case)
    input_paths = sorted(uma_dir.glob("*.json"))
    if selected:
        input_paths = [path for path in input_paths if path.stem in selected]
    if not input_paths:
        raise SystemExit("no matching UMA records")

    rows = []
    for index, path in enumerate(input_paths, start=1):
        source_record = read_envelope(path, "pfos_bcd.uma_result.v1")
        source = source_record["payload"]
        case_id = source["candidate_id"]
        run_dir = require_within(run_root / case_id)
        run_dir.mkdir(parents=True, exist_ok=True)
        try:
            payload = _run_case(
                source_record, XTB, BFGS, FixAtoms, np, run_dir, provenance
            )
        except Exception as error:
            payload = {
                "candidate_id": case_id,
                "analyte": source["analyte"],
                "pose": source["pose"],
                "status": "inconclusive",
                "upstream_record_payload_sha256": source_record["payload_sha256"],
                "error": {"type": type(error).__name__, "message": str(error)},
                "provenance": provenance,
                "claim_boundary": ["A failed solver attempt is retained and supplies no scientific value."],
            }
        record = envelope("pfos_bcd.xtb_result.v1", payload)
        output_path = output_dir / f"{case_id}.json"
        write_json(output_path, record)
        rows.append(
            {
                "candidate_id": case_id,
                "analyte": source["analyte"],
                "status": payload["status"],
                "record": str(output_path.relative_to(ROOT)),
                "payload_sha256": record["payload_sha256"],
            }
        )
        print(f"[{index}/{len(input_paths)}] {case_id}: {payload['status']}", file=sys.stderr, flush=True)

    counts = {
        analyte: sum(row["status"] == "supported" for row in rows if row["analyte"] == analyte)
        for analyte in sorted({row["analyte"] for row in rows})
    }
    complete = (not selected) and all(counts.get(name, 0) >= 2 for name in ("PFOS", "SDS", "TCAA"))
    summary = envelope(
        "pfos_bcd.xtb_stage.v1",
        {
            "settings": {
                "hamiltonian": "GFN2-xTB",
                "solvent": "ALPB water",
                "device": "cpu",
                "fmax_eV_per_A": FMAX_EV_PER_A,
                "max_steps": MAX_STEPS,
                "max_step_A": MAX_STEP_A,
                "separated_translation_A": SEPARATED_TRANSLATION_A,
                "separated_residual_max_eV": SEPARATED_RESIDUAL_MAX_EV,
                "threads": args.threads,
            },
            "records": rows,
            "supported_pose_counts": counts,
            "complete_matrix_gate_applicable": not selected,
            "complete_matrix_gate_pass": complete if not selected else None,
            "provenance": provenance,
        },
    )
    write_json(summary_output, summary)
    print(json.dumps(summary["payload"], indent=2, sort_keys=True))
    return 0 if (all(row["status"] == "supported" for row in rows) if selected else complete) else 2


if __name__ == "__main__":
    raise SystemExit(main())
