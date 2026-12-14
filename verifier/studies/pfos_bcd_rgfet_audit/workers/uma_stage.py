#!/usr/bin/env python3
"""CPU UMA/OMol constrained pre-relaxation of the frozen beta-CD pose matrix."""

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


FMAX_EV_PER_A = _cfg("UMA_STAGE_FMAX_EV_PER_A", 0.10)  # UMA BFGS force convergence tolerance, eV/A
MAX_STEPS = _cfg("UMA_STAGE_MAX_STEPS", 160)  # UMA BFGS step ceiling
MAX_STEP_A = _cfg("UMA_STAGE_MAX_STEP_A", 0.08)  # maximum single UMA BFGS displacement, A


def _runtime_environment(threads: int) -> None:
    runtime = ROOT / "runtime" / "uma"
    for path in (
        runtime / "tmp",
        runtime / "xdg_cache",
        runtime / "torch",
        runtime / "matplotlib",
    ):
        path.mkdir(parents=True, exist_ok=True)
    values = {
        "TMPDIR": runtime / "tmp",
        "XDG_CACHE_HOME": runtime / "xdg_cache",
        "TORCH_HOME": runtime / "torch",
        "TORCHINDUCTOR_CACHE_DIR": runtime / "torch" / "inductor",
        "MPLCONFIGDIR": runtime / "matplotlib",
    }
    for name, value in values.items():
        os.environ[name] = str(value)
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["TORCHDYNAMO_DISABLE"] = "1"
    os.environ["PYTHONHASHSEED"] = "0"
    os.environ["OMP_NUM_THREADS"] = str(threads)
    os.environ["MKL_NUM_THREADS"] = str(threads)


def _geometry_with_positions(
    source: dict[str, Any], positions, stage: dict[str, Any]
) -> dict[str, Any]:
    geometry = dict(source)
    geometry["positions_A"] = [
        [float(component) for component in row] for row in positions
    ]
    geometry["geometry_stage"] = stage
    geometry.pop("geometry_sha256", None)
    geometry["geometry_sha256"] = content_hash(geometry)
    return geometry


def _run_case(
    candidate: dict[str, Any],
    calculator,
    BFGS,
    FixAtoms,
    np,
    run_dir: Path,
    provenance: dict[str, Any],
) -> dict[str, Any]:
    initial_diagnostics = geometry_diagnostics(
        candidate, np.asarray(candidate["positions_A"], dtype=float)
    )
    initial_gates = geometry_gates(candidate, initial_diagnostics)
    if any(gate["status"] != "pass" for gate in initial_gates):
        return {
            "candidate_id": candidate["candidate_id"],
            "analyte": candidate["analyte"],
            "pose": candidate["pose"],
            "status": "rejected_before_solver",
            "input_geometry_sha256": candidate["geometry_sha256"],
            "initial_diagnostics": initial_diagnostics,
            "gates": initial_gates,
            "reason": "initial molecular geometry failed a predeclared physical gate",
            "provenance": provenance,
        }

    atoms = atoms_from_content(candidate)
    atoms.set_constraint(FixAtoms(indices=candidate["fixed_atom_indices"]))
    atoms.calc = calculator
    optimizer = BFGS(
        atoms,
        logfile=str(run_dir / "optimizer.log"),
        trajectory=None,
        maxstep=MAX_STEP_A,
    )
    optimizer.run(fmax=FMAX_EV_PER_A, steps=MAX_STEPS)
    force_max = float(
        np.linalg.norm(atoms.get_forces(apply_constraint=True), axis=1).max()
    )
    complex_energy = float(atoms.get_potential_energy())
    fragment_energies = []
    for fragment_index in range(2):
        fragment = fragment_atoms(candidate, atoms, fragment_index)
        fragment.calc = calculator
        fragment_energies.append(float(fragment.get_potential_energy()))
    interaction = complex_energy - sum(fragment_energies)
    diagnostics = geometry_diagnostics(candidate, atoms.positions)
    gates = geometry_gates(candidate, diagnostics)
    gates.extend(
        [
            {
                "name": "optimizer_force_threshold_reached",
                "kind": "numerical",
                "status": "pass" if force_max <= 1.05 * FMAX_EV_PER_A else "fail",
                "detail": f"free-atom maximum force {force_max:.9f} eV/A",
            },
            {
                "name": "finite_bounded_electronic_diagnostic",
                "kind": "numerical",
                "status": (
                    "pass"
                    if math.isfinite(interaction) and abs(interaction) < 100.0
                    else "fail"
                ),
                "detail": f"frozen-fragment interaction {interaction:.9f} eV",
            },
            {
                "name": "cpu_execution",
                "kind": "provenance",
                "status": "pass" if provenance["device"] == "cpu" else "fail",
                "detail": provenance["device"],
            },
        ]
    )
    status = "supported" if all(gate["status"] == "pass" for gate in gates) else "inconclusive"
    relaxed = _geometry_with_positions(
        candidate,
        atoms.positions,
        {
            "producer": "UMA-S-1p1 OMol CPU ASE-BFGS",
            "input_geometry_sha256": candidate["geometry_sha256"],
            "optimizer_steps": int(optimizer.nsteps),
            "achieved_free_atom_fmax_eV_per_A": force_max,
            "fixed_atom_indices": candidate["fixed_atom_indices"],
        },
    )
    return {
        "candidate_id": candidate["candidate_id"],
        "analyte": candidate["analyte"],
        "pose": candidate["pose"],
        "status": status,
        "input_geometry_sha256": candidate["geometry_sha256"],
        "method": {
            "model": "UMA-S-1p1",
            "task": "omol",
            "device": "cpu",
            "environment": "gas phase",
            "optimizer": "ASE BFGS",
            "fmax_eV_per_A": FMAX_EV_PER_A,
            "max_steps": MAX_STEPS,
            "max_step_A": MAX_STEP_A,
            "fixed_core_atom_count": len(candidate["fixed_atom_indices"]),
            "domain_statement": (
                "The OMol interface accepts this closed-shell organic/organofluorine "
                "composition and integer charge. Beta-CD system-size accuracy is not "
                "independently validated here, so UMA is restricted to pre-relaxation."
            ),
        },
        "result": {
            "gas_electronic_frozen_fragment_interaction_eV": interaction,
            "complex_electronic_energy_eV": complex_energy,
            "fragment_electronic_energies_eV": fragment_energies,
            "optimizer_steps": int(optimizer.nsteps),
            "achieved_free_atom_fmax_eV_per_A": force_max,
            "initial_geometry_diagnostics": initial_diagnostics,
            "final_geometry_diagnostics": diagnostics,
        },
        "gates": gates,
        "relaxed_geometry": relaxed,
        "relaxed_geometry_sha256": relaxed["geometry_sha256"],
        "provenance": provenance,
        "claim_boundary": [
            "Every energy in this record is a gas-phase MLIP electronic diagnostic.",
            "No energy is interpreted as free energy, affinity, occupancy, concentration, surface charge, or voltage.",
            "The host core is constrained; explicit water, counterions, buffer, and electrode are absent.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", action="append", default=[])
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs" / "uma")
    parser.add_argument("--summary-output", type=Path, default=ROOT / "outputs" / "UMA_STAGE.json")
    parser.add_argument("--run-root", type=Path, default=ROOT / "runs" / "uma")
    args = parser.parse_args(argv)
    if not 1 <= args.threads <= 8:
        raise SystemExit("--threads must be in [1, 8]")
    output_dir = require_within(args.output_dir)
    summary_output = require_within(args.summary_output)
    run_root = require_within(args.run_root)
    _runtime_environment(args.threads)

    import numpy as np
    import torch
    from ase.constraints import FixAtoms
    from ase.optimize import BFGS
    from fairchem.core import FAIRChemCalculator, pretrained_mlip

    torch.set_num_threads(args.threads)
    predictor = pretrained_mlip.get_predict_unit("uma-s-1p1", device="cpu")
    calculator = FAIRChemCalculator(predictor, task_name="omol")
    model_cache = Path.home() / ".cache" / "fairchem" / "models--facebook--UMA"
    model_blobs = sorted((model_cache / "blobs").glob("*"))
    provenance = {
        "device": "cpu",
        "python_executable": sys.executable,
        "python": sys.version.split()[0],
        "fairchem_core": importlib.metadata.version("fairchem-core"),
        "torch": torch.__version__,
        "ase": importlib.metadata.version("ase"),
        "model_cache_mode": "offline read-only pre-existing cache",
        "model_blob_sha256": {
            path.name: sha256_file(path) for path in model_blobs if path.is_file()
        },
        "code_sha256": {
            "workers/uma_stage.py": sha256_file(Path(__file__)),
            "molecular_model.py": sha256_file(ROOT / "molecular_model.py"),
            "io_utils.py": sha256_file(ROOT / "io_utils.py"),
        },
    }

    inventory_record = read_envelope(
        ROOT / "outputs" / "INPUT_INVENTORY.json", "pfos_bcd.input_inventory.v1"
    )
    selected = set(args.case)
    candidates = [
        item
        for item in inventory_record["payload"]["candidates"]
        if not selected or item["candidate_id"] in selected
    ]
    if not candidates:
        raise SystemExit("no matching candidate")
    rows = []
    for index, candidate in enumerate(candidates, start=1):
        case_id = candidate["candidate_id"]
        run_dir = require_within(run_root / case_id)
        run_dir.mkdir(parents=True, exist_ok=True)
        try:
            payload = _run_case(
                candidate, calculator, BFGS, FixAtoms, np, run_dir, provenance
            )
        except Exception as error:
            payload = {
                "candidate_id": case_id,
                "analyte": candidate["analyte"],
                "pose": candidate["pose"],
                "status": "inconclusive",
                "input_geometry_sha256": candidate["geometry_sha256"],
                "error": {"type": type(error).__name__, "message": str(error)},
                "provenance": provenance,
                "claim_boundary": ["A failed solver attempt is retained and supplies no scientific value."],
            }
        record = envelope("pfos_bcd.uma_result.v1", payload)
        output_path = output_dir / f"{case_id}.json"
        write_json(output_path, record)
        rows.append(
            {
                "candidate_id": case_id,
                "analyte": candidate["analyte"],
                "status": payload["status"],
                "record": str(output_path.relative_to(ROOT)),
                "payload_sha256": record["payload_sha256"],
            }
        )
        print(f"[{index}/{len(candidates)}] {case_id}: {payload['status']}", file=sys.stderr, flush=True)

    counts = {
        analyte: sum(row["status"] == "supported" for row in rows if row["analyte"] == analyte)
        for analyte in sorted({row["analyte"] for row in rows})
    }
    complete = (not selected) and all(counts.get(name, 0) >= 2 for name in ("PFOS", "SDS", "TCAA"))
    summary = envelope(
        "pfos_bcd.uma_stage.v1",
        {
            "input_inventory_payload_sha256": inventory_record["payload_sha256"],
            "settings": {
                "model": "UMA-S-1p1 OMol",
                "device": "cpu",
                "fmax_eV_per_A": FMAX_EV_PER_A,
                "max_steps": MAX_STEPS,
                "max_step_A": MAX_STEP_A,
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
