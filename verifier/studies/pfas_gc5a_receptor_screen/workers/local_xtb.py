#!/usr/bin/env python3
"""Gas-phase GFN2-xTB single points for the capped local DFT motifs."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import math
import os
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from io_utils import envelope, sha256_file, verify_envelope, write_json  # noqa: E402


# --- gas-phase GFN2-xTB settings for the capped local motif, lifted 2026-08-18 ---------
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


ACCURACY = _cfg("LOCAL_XTB_ACCURACY", 0.5)
MAX_SCF_ITERATIONS = _cfg("LOCAL_XTB_MAX_SCF_ITERATIONS", 1000)  # xTB SCF iteration ceiling
ELECTRONIC_TEMPERATURE_K = _cfg("LOCAL_XTB_ELECTRONIC_TEMPERATURE_K", 1000.0)  # xTB electronic temperature, K
SOLVENT = _cfg("LOCAL_XTB_SOLVENT", "None")                      # gas phase; the aqueous leg is workers/xtb_stage.py
ABSOLUTE_INTERACTION_BOUND_EV = _cfg("LOCAL_XTB_ABSOLUTE_INTERACTION_BOUND_EV", 30.0)  # gate: |interaction| must stay under this


def _atoms(Atoms, symbols, positions, charge, multiplicity):
    atoms = Atoms(symbols=symbols, positions=positions)
    charges = [0.0] * len(atoms)
    charges[0] = float(charge)
    atoms.set_initial_charges(charges)
    atoms.set_initial_magnetic_moments(
        [float(multiplicity - 1)] + [0.0] * (len(atoms) - 1)
    )
    return atoms


def _run(source_record, Atoms, XTB, provenance):
    payload = source_record["payload"]
    geometry = payload["geometry"]

    def calculator():
        return XTB(
            method="GFN2-xTB",
            solvent=SOLVENT,
            accuracy=ACCURACY,
            max_iterations=MAX_SCF_ITERATIONS,
            electronic_temperature=ELECTRONIC_TEMPERATURE_K,
        )

    complex_atoms = _atoms(
        Atoms,
        geometry["symbols"],
        geometry["positions_A"],
        geometry["total_charge"],
        geometry["spin_multiplicity"],
    )
    complex_atoms.calc = calculator()
    complex_energy = float(complex_atoms.get_potential_energy())
    fragment_energies = []
    for fragment in geometry["fragments"]:
        indices = fragment["atom_indices"]
        atoms = _atoms(
            Atoms,
            [geometry["symbols"][index] for index in indices],
            [geometry["positions_A"][index] for index in indices],
            fragment["charge"],
            fragment["spin_multiplicity"],
        )
        atoms.calc = calculator()
        fragment_energies.append(float(atoms.get_potential_energy()))
    interaction = complex_energy - sum(fragment_energies)
    gates = {
        "finite_bounded_interaction": math.isfinite(interaction) and abs(interaction) < ABSOLUTE_INTERACTION_BOUND_EV,
        "neutral_complex_and_oppositely_charged_fragments": (
            geometry["total_charge"] == 0
            and [fragment["charge"] for fragment in geometry["fragments"]] == [1, -1]
        ),
        "cpu_execution_declared": provenance["device"] == "cpu",
    }
    return {
        "motif_id": payload["motif_id"],
        "analyte_key": payload["analyte_key"],
        "status": "supported" if all(gates.values()) else "inconclusive",
        "source_dft_input_sha256": source_record["payload_sha256"],
        "geometry_sha256": geometry["geometry_sha256"],
        "method": {
            "hamiltonian": "GFN2-xTB",
            "phase": "gas",
            "geometry_policy": "frozen capped local motif; no optimization",
            "accuracy": 0.5,
            "max_scf_iterations": 1000,
            "electronic_temperature_K": 1000.0,
        },
        "result": {
            "gas_frozen_fragment_interaction_eV": interaction,
            "complex_energy_eV": complex_energy,
            "fragment_energies_eV": fragment_energies,
        },
        "gates": gates,
        "provenance": provenance,
        "claim_boundary": (
            "This non-counterpoise xTB electronic interaction is only the local-method "
            "reference for a DFT-minus-xTB delta; it is not a binding free energy."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=ROOT / "outputs" / "dft_inputs")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs" / "local_xtb")
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args(argv)
    if not (1 <= args.threads <= 8):
        raise SystemExit("--threads must be in [1, 8]")
    args.input_dir = args.input_dir.resolve()
    args.output_dir = args.output_dir.resolve()
    os.environ.setdefault("OMP_NUM_THREADS", str(args.threads))
    os.environ.setdefault("MKL_NUM_THREADS", str(args.threads))
    os.environ.setdefault("OMP_STACKSIZE", "2G")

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
            for path in [Path(__file__), ROOT / "io_utils.py"]
        },
    }
    paths = sorted(args.input_dir.glob("local_guanidinium__*.json"))
    if not paths:
        raise SystemExit("no local DFT input records")
    rows = []
    for index, path in enumerate(paths, start=1):
        source_record = json.loads(path.read_text())
        if not verify_envelope(source_record):
            raise ValueError(f"input envelope hash mismatch: {path}")
        try:
            payload = _run(source_record, Atoms, XTB, provenance)
        except Exception as error:
            payload = {
                "motif_id": source_record["payload"]["motif_id"],
                "analyte_key": source_record["payload"]["analyte_key"],
                "status": "inconclusive",
                "source_dft_input_sha256": source_record["payload_sha256"],
                "error": {"type": type(error).__name__, "message": str(error)},
                "provenance": provenance,
            }
        record = envelope("pfas_realistic.local_xtb_result.v1", payload)
        output_path = args.output_dir / f"{payload['motif_id']}.json"
        write_json(output_path, record)
        rows.append(
            {
                "analyte_key": payload["analyte_key"],
                "status": payload["status"],
                "record": str(output_path.relative_to(ROOT)),
                "record_sha256": record["payload_sha256"],
            }
        )
        print(
            f"[{index}/{len(paths)}] {payload['motif_id']}: {payload['status']}",
            file=sys.stderr,
            flush=True,
        )
    summary = envelope(
        "pfas_realistic.local_xtb_stage.v1",
        {
            "records": rows,
            "all_supported": len(rows) == 3
            and all(row["status"] == "supported" for row in rows),
            "provenance": provenance,
        },
    )
    write_json(ROOT / "outputs" / "LOCAL_XTB_STAGE.json", summary)
    print(json.dumps(summary["payload"], indent=2, sort_keys=True))
    return 0 if summary["payload"]["all_supported"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
