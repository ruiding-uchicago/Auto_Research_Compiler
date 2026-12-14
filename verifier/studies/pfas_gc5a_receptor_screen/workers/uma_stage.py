#!/usr/bin/env python3
"""CPU UMA/OMol pre-relaxation for the frozen GC5A-6C pose inventory."""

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

from io_utils import content_hash, envelope, sha256_file, verify_envelope, write_json  # noqa: E402
from pfas_model import build_gc5a_graph  # noqa: E402


# --- UMA relaxation settings and gates, lifted 2026-08-18 for config.json --------------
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


FMAX_EV_PER_A = _cfg("UMA_STAGE_FMAX_EV_PER_A", 0.10)          # BFGS force convergence tolerance, eV/A
MAX_STEPS = _cfg("UMA_STAGE_MAX_STEPS", 180)               # BFGS step ceiling
MAX_STEP_A = _cfg("UMA_STAGE_MAX_STEP_A", 0.10)             # maximum single BFGS displacement, A
FMAX_TOLERANCE_FACTOR = _cfg("UMA_STAGE_FMAX_TOLERANCE_FACTOR", 1.05)  # gate: achieved force may exceed fmax by this factor
MIN_INTERFRAGMENT_HEAVY_DISTANCE_A = _cfg("UMA_STAGE_MIN_INTERFRAGMENT_HEAVY_DISTANCE_A", 0.75)   # gate: no heavy-atom collapse
ABSOLUTE_INTERACTION_BOUND_EV = _cfg("UMA_STAGE_ABSOLUTE_INTERACTION_BOUND_EV", 100.0)       # gate: |interaction| must stay under this


def _atoms_from_geometry(Atoms, geometry: dict[str, Any]):
    atoms = Atoms(symbols=geometry["symbols"], positions=geometry["positions_A"])
    charges = [0.0] * len(atoms)
    charges[0] = float(geometry["total_charge"])
    atoms.set_initial_charges(charges)
    atoms.set_initial_magnetic_moments(
        [float(geometry["spin_multiplicity"] - 1)] + [0.0] * (len(atoms) - 1)
    )
    atoms.info.update(
        {
            "charge": int(geometry["total_charge"]),
            "spin": int(geometry["spin_multiplicity"]),
        }
    )
    return atoms


def _fragment_atoms(Atoms, geometry: dict[str, Any], full_atoms, fragment_index: int):
    fragment_spec = geometry["fragments"][fragment_index]
    fragment = Atoms(
        symbols=[geometry["symbols"][index] for index in fragment_spec["atom_indices"]],
        positions=full_atoms.positions[fragment_spec["atom_indices"]],
    )
    charges = [0.0] * len(fragment)
    charges[0] = float(fragment_spec["charge"])
    fragment.set_initial_charges(charges)
    fragment.set_initial_magnetic_moments(
        [float(fragment_spec["spin_multiplicity"] - 1)]
        + [0.0] * (len(fragment) - 1)
    )
    fragment.info.update(
        {
            "charge": int(fragment_spec["charge"]),
            "spin": int(fragment_spec["spin_multiplicity"]),
        }
    )
    return fragment


def _minimum_interfragment_heavy_distance(geometry: dict[str, Any], positions) -> float:
    import numpy as np

    symbols = geometry["symbols"]
    first = [
        index for index in geometry["fragments"][0]["atom_indices"]
        if symbols[index] != "H"
    ]
    second = [
        index for index in geometry["fragments"][1]["atom_indices"]
        if symbols[index] != "H"
    ]
    array = np.asarray(positions, dtype=float)
    return float(
        np.linalg.norm(array[first, None, :] - array[None, second, :], axis=2).min()
    )


def _run_case(
    source_record: dict[str, Any],
    calculator,
    Atoms,
    BFGS,
    FixAtoms,
    np,
    fmax: float,
    max_steps: int,
    max_step_A: float,
    provenance: dict[str, Any],
) -> dict[str, Any]:
    source_payload = source_record["payload"]
    geometry = source_payload["geometry"]
    case_id = source_payload["case_id"]
    atoms = _atoms_from_geometry(Atoms, geometry)
    _graph, receptor_indices = build_gc5a_graph()
    fixed_indices = sorted(
        set(receptor_indices.aromatic_core) | set(receptor_indices.bridge_carbons)
    )
    atoms.set_constraint(FixAtoms(indices=fixed_indices))
    atoms.calc = calculator
    optimizer = BFGS(atoms, logfile=None, maxstep=max_step_A)
    optimizer.run(fmax=fmax, steps=max_steps)
    constrained_forces = atoms.get_forces(apply_constraint=True)
    force_max = float(np.linalg.norm(constrained_forces, axis=1).max())
    complex_energy = float(atoms.get_potential_energy())

    fragment_energies = []
    for fragment_index in range(2):
        fragment = _fragment_atoms(Atoms, geometry, atoms, fragment_index)
        fragment.calc = calculator
        fragment_energies.append(float(fragment.get_potential_energy()))
    interaction = complex_energy - sum(fragment_energies)
    minimum_distance = _minimum_interfragment_heavy_distance(geometry, atoms.positions)
    gates = {
        "force_threshold_reached": force_max <= FMAX_TOLERANCE_FACTOR * fmax,
        "no_interfragment_heavy_atom_collapse": minimum_distance >= MIN_INTERFRAGMENT_HEAVY_DISTANCE_A,
        "finite_bounded_interaction": math.isfinite(interaction) and abs(interaction) < ABSOLUTE_INTERACTION_BOUND_EV,
        "cpu_execution_declared": provenance["device"] == "cpu",
    }
    status = "supported" if all(gates.values()) else "inconclusive"
    relaxed_geometry = dict(geometry)
    relaxed_geometry["positions_A"] = [
        [float(component) for component in row] for row in atoms.positions
    ]
    relaxed_geometry["geometry_stage"] = {
        "producer": "UMA-S-1p1 OMol CPU BFGS",
        "source_record_sha256": source_record["payload_sha256"],
        "fixed_receptor_atom_indices": fixed_indices,
        "fmax_target_eV_per_A": fmax,
        "max_steps": max_steps,
        "max_step_A": max_step_A,
        "optimizer_steps": int(optimizer.nsteps),
        "achieved_free_atom_fmax_eV_per_A": force_max,
    }
    return {
        "case_id": case_id,
        "status": status,
        "input_record_sha256": source_record["payload_sha256"],
        "input_geometry_sha256": content_hash(geometry),
        "method": {
            "model": "UMA-S-1p1",
            "task": "omol",
            "device": "cpu",
            "optimizer": "ASE BFGS",
            "fmax_target_eV_per_A": fmax,
            "max_steps": max_steps,
            "max_step_A": max_step_A,
            "fixed_core_policy": (
                "all 30 aromatic carbons and five methylene bridge carbons fixed; "
                "upper/lower substituents, hydrogens and analyte free"
            ),
        },
        "result": {
            "gas_frozen_fragment_interaction_eV": interaction,
            "complex_energy_eV": complex_energy,
            "fragment_energies_eV": fragment_energies,
            "optimizer_steps": int(optimizer.nsteps),
            "achieved_free_atom_fmax_eV_per_A": force_max,
            "minimum_interfragment_heavy_distance_A": minimum_distance,
        },
        "gates": gates,
        "relaxed_geometry": relaxed_geometry,
        "relaxed_geometry_sha256": content_hash(relaxed_geometry),
        "provenance": provenance,
        "claim_boundary": [
            "UMA is a gas-phase MLIP pre-relaxation/screen, not an aqueous affinity model.",
            "The pentacationic host and +4 complex are outside any PFAS-specific validation set.",
            "The fixed core preserves the literature cone motif and omits receptor-core induced fit.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=ROOT / "outputs" / "inputs")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs" / "uma")
    parser.add_argument("--case", action="append", default=[])
    parser.add_argument("--fmax", type=float, default=FMAX_EV_PER_A)
    parser.add_argument("--max-steps", type=int, default=MAX_STEPS)
    parser.add_argument("--max-step-A", type=float, default=MAX_STEP_A)
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args(argv)
    if not (0.02 <= args.fmax <= 0.30):
        raise SystemExit("--fmax must be in [0.02, 0.30] eV/A")
    if not (20 <= args.max_steps <= 500):
        raise SystemExit("--max-steps must be in [20, 500]")
    if not (1 <= args.threads <= 8):
        raise SystemExit("--threads must be in [1, 8]")

    os.environ.setdefault("TORCHDYNAMO_DISABLE", "1")
    os.environ.setdefault("PYTHONHASHSEED", "0")
    os.environ.setdefault("OMP_NUM_THREADS", str(args.threads))
    os.environ.setdefault("MKL_NUM_THREADS", str(args.threads))
    os.environ.setdefault("MPLCONFIGDIR", str(ROOT / "tmp" / "matplotlib"))

    import numpy as np
    import torch
    from ase import Atoms
    from ase.constraints import FixAtoms
    from ase.optimize import BFGS
    from fairchem.core import FAIRChemCalculator, pretrained_mlip

    torch.set_num_threads(args.threads)
    if torch.backends.mps.is_available() and "cpu" != "cpu":
        raise RuntimeError("internal device guard failed")
    predictor = pretrained_mlip.get_predict_unit("uma-s-1p1", device="cpu")
    calculator = FAIRChemCalculator(predictor, task_name="omol")

    code_paths = [Path(__file__), ROOT / "pfas_model.py", ROOT / "io_utils.py"]
    provenance = {
        "device": "cpu",
        "python": sys.version.split()[0],
        "fairchem_core": importlib.metadata.version("fairchem-core"),
        "torch": torch.__version__,
        "ase": importlib.metadata.version("ase"),
        "code_sha256": {
            str(path.relative_to(ROOT)): sha256_file(path) for path in code_paths
        },
    }
    selected = set(args.case)
    input_paths = sorted(args.input_dir.glob("gc5a6c__*.json"))
    if selected:
        input_paths = [path for path in input_paths if path.stem in selected]
    if not input_paths:
        raise SystemExit("no matching input records")

    rows = []
    for index, path in enumerate(input_paths, start=1):
        source_record = json.loads(path.read_text())
        if not verify_envelope(source_record):
            raise ValueError(f"input envelope hash mismatch: {path}")
        case_id = source_record["payload"]["case_id"]
        try:
            payload = _run_case(
                source_record,
                calculator,
                Atoms,
                BFGS,
                FixAtoms,
                np,
                args.fmax,
                args.max_steps,
                args.max_step_A,
                provenance,
            )
        except Exception as error:
            payload = {
                "case_id": case_id,
                "status": "inconclusive",
                "input_record_sha256": source_record["payload_sha256"],
                "error": {"type": type(error).__name__, "message": str(error)},
                "provenance": provenance,
            }
        record = envelope("pfas_realistic.uma_result.v1", payload)
        output_path = args.output_dir / f"{case_id}.json"
        write_json(output_path, record)
        rows.append(
            {
                "case_id": case_id,
                "status": payload["status"],
                "record": str(output_path.relative_to(ROOT)),
                "record_sha256": record["payload_sha256"],
            }
        )
        print(
            f"[{index}/{len(input_paths)}] {case_id}: {payload['status']}",
            file=sys.stderr,
            flush=True,
        )

    summary = envelope(
        "pfas_realistic.uma_stage.v1",
        {
            "settings": {
                "fmax_eV_per_A": args.fmax,
                "max_steps": args.max_steps,
                "max_step_A": args.max_step_A,
                "threads": args.threads,
                "device": "cpu",
            },
            "records": rows,
            "all_supported": all(row["status"] == "supported" for row in rows),
            "provenance": provenance,
        },
    )
    summary_name = "UMA_STAGE.json" if not selected else "UMA_STAGE_PARTIAL.json"
    write_json(args.output_dir.parent / summary_name, summary)
    print(json.dumps(summary["payload"], indent=2, sort_keys=True))
    return 0 if summary["payload"]["all_supported"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
