#!/usr/bin/env python3
"""GFN2-xTB ALPB-water review of the frozen UMA-relaxed GC5A-6C poses.

This stage deliberately does not optimize geometry.  It evaluates every UMA pose
with the same aqueous, gas-phase, and 30 A separated-reference protocol so that
the large pentacationic host is not allowed to collapse around an anion in an
implicit-solvent-only optimization.
"""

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


# --- GFN2-xTB settings and gates, lifted 2026-08-18 for config.json --------------------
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


ACCURACY = _cfg("XTB_STAGE_ACCURACY", 0.5)                        # xtb accuracy setting
MAX_SCF_ITERATIONS = _cfg("XTB_STAGE_MAX_SCF_ITERATIONS", 1000)  # xTB SCF iteration ceiling
ELECTRONIC_TEMPERATURE_K = _cfg("XTB_STAGE_ELECTRONIC_TEMPERATURE_K", 1000.0)     # note: the pfos study uses 300.0 for the same knob
SEPARATED_TRANSLATION_A = _cfg("XTB_STAGE_SEPARATED_TRANSLATION_A", 30.0)        # separated-reference translation along x, A
SEPARATED_RESIDUAL_MAX_EV = _cfg("XTB_STAGE_SEPARATED_RESIDUAL_MAX_EV", 0.10)      # gate: the separated reference must be near zero
AQUEOUS_INTERACTION_MIN_EV = _cfg("XTB_STAGE_AQUEOUS_INTERACTION_MIN_EV", -20.0)    # gate: bounded aqueous interaction
AQUEOUS_INTERACTION_MAX_EV = _cfg("XTB_STAGE_AQUEOUS_INTERACTION_MAX_EV", 5.0)  # upper bound of the aqueous interaction gate, eV
ABSOLUTE_GAS_INTERACTION_BOUND_EV = _cfg("XTB_STAGE_ABSOLUTE_GAS_INTERACTION_BOUND_EV", 100.0)  # gate: |gas-phase interaction| must stay under this, eV
MIN_INTERFRAGMENT_HEAVY_DISTANCE_A = _cfg("XTB_STAGE_MIN_INTERFRAGMENT_HEAVY_DISTANCE_A", 0.75)  # gate: no interfragment heavy-atom collapse, A
MAXIMUM_RETAINED_CONTACT_DISTANCE_A = _cfg("XTB_STAGE_MAXIMUM_RETAINED_CONTACT_DISTANCE_A", 3.2)   # declared headgroup contact retained
PROTON_DONOR_N_H_MAX_A = _cfg("XTB_STAGE_PROTON_DONOR_N_H_MAX_A", 1.30)               # amendment 3: proton integrity
PROTON_H_TO_O_MIN_A = _cfg("XTB_STAGE_PROTON_H_TO_O_MIN_A", 1.20)  # amendment 3: the transferred proton must stay at least this far from O, A


def _atoms_from_geometry(Atoms, geometry: dict[str, Any]):
    atoms = Atoms(symbols=geometry["symbols"], positions=geometry["positions_A"])
    charges = [0.0] * len(atoms)
    charges[0] = float(geometry["total_charge"])
    atoms.set_initial_charges(charges)
    atoms.set_initial_magnetic_moments(
        [float(geometry["spin_multiplicity"] - 1)] + [0.0] * (len(atoms) - 1)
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
    return fragment


def _heavy_indices(geometry: dict[str, Any], fragment_index: int) -> list[int]:
    return [
        index
        for index in geometry["fragments"][fragment_index]["atom_indices"]
        if geometry["symbols"][index] != "H"
    ]


def _minimum_interfragment_heavy_distance(geometry: dict[str, Any], positions, np) -> float:
    first = _heavy_indices(geometry, 0)
    second = _heavy_indices(geometry, 1)
    array = np.asarray(positions, dtype=float)
    return float(
        np.linalg.norm(array[first, None, :] - array[None, second, :], axis=2).min()
    )


def _bridge_plane_diagnostics(geometry: dict[str, Any], positions, np) -> dict[str, float | bool]:
    """Measure retention of the declared contact and threading geometry."""
    from pfas_model import build_gc5a_graph

    _graph, receptor_indices = build_gc5a_graph()
    array = np.asarray(positions, dtype=float)
    bridge = array[list(receptor_indices.bridge_carbons)]
    center = bridge.mean(axis=0)
    _u, _singular, right = np.linalg.svd(bridge - center, full_matrices=False)
    normal = right[-1]
    upper = array[list(receptor_indices.upper_aromatic_carbons)]
    lower = array[list(receptor_indices.lower_oxygens)]
    if float(np.sum((upper - lower) @ normal)) < 0.0:
        normal = -normal

    construction = geometry["construction"]
    pose = construction["pose_model"]
    analyte_offset = geometry["fragments"][1]["atom_indices"][0]
    oxygen_indices = [
        index
        for index in geometry["fragments"][1]["atom_indices"]
        if geometry["symbols"][index] == "O"
    ]
    declared_oxygen_index = (
        analyte_offset + int(pose["analyte_anchor_indices"]["negative_o"])
    )
    tail_index = analyte_offset + int(pose["analyte_anchor_indices"]["tail_c"])
    donor_h_index = int(pose["target_donor_h_index"])
    donor_n_index = int(pose["target_donor_n_index"])
    donor_n_h_distance = float(
        np.linalg.norm(array[donor_n_index] - array[donor_h_index])
    )
    declared_h_o_distance = float(
        np.linalg.norm(array[donor_h_index] - array[declared_oxygen_index])
    )
    h_o_distance = float(
        min(np.linalg.norm(array[donor_h_index] - array[index]) for index in oxygen_indices)
    )
    tail_depth = float(np.dot(array[tail_index] - center, normal))
    head_depth = float(
        min(np.dot(array[index] - center, normal) for index in oxygen_indices)
    )
    return {
        "declared_donor_H_to_declared_O_distance_A": declared_h_o_distance,
        "declared_donor_H_to_nearest_carboxylate_O_distance_A": h_o_distance,
        "declared_donor_N_to_H_distance_A": donor_n_h_distance,
        "terminal_tail_height_from_bridge_plane_A": tail_depth,
        "carboxylate_O_height_from_bridge_plane_A": head_depth,
        "contact_retained_at_3p2_A": h_o_distance <= MAXIMUM_RETAINED_CONTACT_DISTANCE_A,
        "proton_assignment_retained": (
            donor_n_h_distance <= PROTON_DONOR_N_H_MAX_A
            and h_o_distance >= PROTON_H_TO_O_MIN_A
        ),
        "terminal_tail_below_bridge_plane": tail_depth < 0.0,
    }


def _interaction(calculator_factory, geometry, atoms, fragment_atoms, solvent):
    atoms.calc = calculator_factory(solvent)
    complex_energy = float(atoms.get_potential_energy())
    fragment_energies = []
    for fragment in fragment_atoms:
        fragment.calc = calculator_factory(solvent)
        fragment_energies.append(float(fragment.get_potential_energy()))
    return complex_energy - sum(fragment_energies), complex_energy, fragment_energies


def _run_case(source_record, Atoms, XTB, np, provenance):
    source = source_record["payload"]
    case_id = source["case_id"]
    if source.get("status") != "supported" or "relaxed_geometry" not in source:
        return {
            "case_id": case_id,
            "status": "inconclusive",
            "reason": "upstream UMA case was not supported",
            "upstream_status": source.get("status"),
            "upstream_record_sha256": source_record["payload_sha256"],
            "provenance": provenance,
        }

    geometry = source["relaxed_geometry"]
    atoms = _atoms_from_geometry(Atoms, geometry)
    fragments = [
        _fragment_atoms(Atoms, geometry, atoms, fragment_index)
        for fragment_index in range(2)
    ]

    def calculator(solvent):
        return XTB(
            method="GFN2-xTB",
            solvent=solvent,
            accuracy=ACCURACY,
            max_iterations=MAX_SCF_ITERATIONS,
            electronic_temperature=ELECTRONIC_TEMPERATURE_K,
        )

    aqueous, aqueous_complex, aqueous_fragments = _interaction(
        calculator, geometry, atoms, fragments, "water"
    )
    gas, gas_complex, gas_fragments = _interaction(
        calculator, geometry, atoms, fragments, "None"
    )

    # Translate the analyte so every receptor/analyte x separation is at least
    # 30 A. Fragment energies are translation invariant and are reused here.
    separated = atoms.copy()
    receptor_indices = geometry["fragments"][0]["atom_indices"]
    analyte_indices = geometry["fragments"][1]["atom_indices"]
    shift_x = (
        float(np.max(separated.positions[receptor_indices, 0]))
        + SEPARATED_TRANSLATION_A
        - float(np.min(separated.positions[analyte_indices, 0]))
    )
    separated.positions[analyte_indices, 0] += shift_x
    separated.calc = calculator("water")
    separated_complex = float(separated.get_potential_energy())
    separated_interaction = separated_complex - sum(aqueous_fragments)
    separated_distance = _minimum_interfragment_heavy_distance(
        geometry, separated.positions, np
    )

    minimum_distance = _minimum_interfragment_heavy_distance(
        geometry, atoms.positions, np
    )
    motif = _bridge_plane_diagnostics(geometry, atoms.positions, np)
    gates = {
        "finite_bounded_aqueous_interaction": (
            math.isfinite(aqueous)
            and AQUEOUS_INTERACTION_MIN_EV < aqueous < AQUEOUS_INTERACTION_MAX_EV
        ),
        "finite_bounded_gas_interaction": math.isfinite(gas) and abs(gas) < ABSOLUTE_GAS_INTERACTION_BOUND_EV,
        "no_interfragment_heavy_atom_collapse": minimum_distance >= MIN_INTERFRAGMENT_HEAVY_DISTANCE_A,
        "declared_headgroup_contact_retained": motif["contact_retained_at_3p2_A"],
        "guanidinium_proton_assignment_retained": motif["proton_assignment_retained"],
        "separated_reference_at_least_30_A": separated_distance >= SEPARATED_TRANSLATION_A - 1e-6,
        "separated_reference_near_zero": abs(separated_interaction) <= SEPARATED_RESIDUAL_MAX_EV,
        "cpu_execution_declared": provenance["device"] == "cpu",
    }
    status = "supported" if all(gates.values()) else "inconclusive"
    return {
        "case_id": case_id,
        "status": status,
        "upstream_record_sha256": source_record["payload_sha256"],
        "upstream_relaxed_geometry_sha256": source["relaxed_geometry_sha256"],
        "method": {
            "hamiltonian": "GFN2-xTB",
            "aqueous_model": "ALPB water",
            "geometry_policy": "frozen UMA-relaxed geometry; no xTB optimization",
            "accuracy": 0.5,
            "max_scf_iterations": 1000,
            "electronic_temperature_K": 1000.0,
            "separated_reference_policy": (
                "translate analyte along +x until minimum x-axis separation is 30 A"
            ),
        },
        "result": {
            "aqueous_frozen_fragment_interaction_eV": aqueous,
            "gas_frozen_fragment_interaction_eV": gas,
            "modelled_solvent_screening_shift_eV": aqueous - gas,
            "aqueous_complex_energy_eV": aqueous_complex,
            "aqueous_fragment_energies_eV": aqueous_fragments,
            "gas_complex_energy_eV": gas_complex,
            "gas_fragment_energies_eV": gas_fragments,
            "separated_aqueous_interaction_eV": separated_interaction,
            "separated_aqueous_complex_energy_eV": separated_complex,
            "separated_minimum_interfragment_heavy_distance_A": separated_distance,
            "minimum_interfragment_heavy_distance_A": minimum_distance,
            "motif_diagnostics": motif,
        },
        "gates": gates,
        "reviewed_geometry": geometry,
        "reviewed_geometry_sha256": content_hash(geometry),
        "provenance": provenance,
        "claim_boundary": [
            "The reported values are electronic frozen-fragment interaction energies, not delta-G.",
            "ALPB water is an implicit continuum; no explicit ions, water, entropy, or standard-state term is included.",
            "The separated calculation is a numerical supermolecule baseline, not a dissociation free-energy calculation.",
            "No experimental association constant is used to fit or shift this xTB result.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uma-dir", type=Path, default=ROOT / "outputs" / "uma")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs" / "xtb")
    parser.add_argument("--case", action="append", default=[])
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args(argv)
    if not (1 <= args.threads <= 8):
        raise SystemExit("--threads must be in [1, 8]")
    args.uma_dir = args.uma_dir.resolve()
    args.output_dir = args.output_dir.resolve()

    os.environ.setdefault("OMP_NUM_THREADS", str(args.threads))
    os.environ.setdefault("MKL_NUM_THREADS", str(args.threads))
    os.environ.setdefault("OMP_STACKSIZE", "2G")
    os.environ.setdefault("PYTHONHASHSEED", "0")

    import numpy as np
    from ase import Atoms
    from xtb.ase.calculator import XTB

    provenance = {
        "device": "cpu",
        "python_executable": sys.executable,
        "python": sys.version.split()[0],
        "xtb_python": importlib.metadata.version("xtb"),
        "ase": importlib.metadata.version("ase"),
        "code_sha256": {
            str(path.relative_to(ROOT)): sha256_file(path)
            for path in [Path(__file__), ROOT / "pfas_model.py", ROOT / "io_utils.py"]
        },
    }
    selected = set(args.case)
    input_paths = sorted(args.uma_dir.glob("gc5a6c__*.json"))
    if selected:
        input_paths = [path for path in input_paths if path.stem in selected]
    if not input_paths:
        raise SystemExit("no matching UMA records")

    rows = []
    for index, path in enumerate(input_paths, start=1):
        source_record = json.loads(path.read_text())
        if not verify_envelope(source_record):
            raise ValueError(f"UMA envelope hash mismatch: {path}")
        case_id = source_record["payload"]["case_id"]
        try:
            payload = _run_case(source_record, Atoms, XTB, np, provenance)
        except Exception as error:
            payload = {
                "case_id": case_id,
                "status": "inconclusive",
                "upstream_record_sha256": source_record["payload_sha256"],
                "error": {"type": type(error).__name__, "message": str(error)},
                "provenance": provenance,
            }
        record = envelope("pfas_realistic.xtb_result.v1", payload)
        output_path = args.output_dir / f"{case_id}.json"
        write_json(output_path, record)
        try:
            recorded_path = str(output_path.relative_to(ROOT))
        except ValueError:
            recorded_path = str(output_path)
        rows.append(
            {
                "case_id": case_id,
                "status": payload["status"],
                "record": recorded_path,
                "record_sha256": record["payload_sha256"],
            }
        )
        print(
            f"[{index}/{len(input_paths)}] {case_id}: {payload['status']}",
            file=sys.stderr,
            flush=True,
        )

    summary = envelope(
        "pfas_realistic.xtb_stage.v1",
        {
            "settings": {
                "hamiltonian": "GFN2-xTB",
                "solvent": "ALPB water",
                "geometry_policy": "frozen UMA-relaxed geometry",
                "threads": args.threads,
                "device": "cpu",
            },
            "records": rows,
            "all_supported": all(row["status"] == "supported" for row in rows),
            "provenance": provenance,
        },
    )
    summary_name = "XTB_STAGE.json" if not selected else "XTB_STAGE_PARTIAL.json"
    write_json(args.output_dir.parent / summary_name, summary)
    print(json.dumps(summary["payload"], indent=2, sort_keys=True))
    return 0 if summary["payload"]["all_supported"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
