#!/usr/bin/env python3
"""Counterpoise PBE basis ladder for the three capped local binding motifs."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import math
import os
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from io_utils import envelope, sha256_file, verify_envelope, write_json  # noqa: E402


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


HARTREE_TO_EV = _cfg("LOCAL_PYSCF_HARTREE_TO_EV", 27.211386245988)  # unit conversion, CODATA
BASES = _cfg("LOCAL_PYSCF_BASES", ("def2-svp", "def2-svpd"))  # the two-rung counterpoise basis ladder; their difference IS the basis half-width


# --- PySCF counterpoise ladder settings and gates, lifted 2026-08-18 -------------------
FUNCTIONAL = _cfg("LOCAL_PYSCF_FUNCTIONAL", "pbe")
GRID_LEVEL = _cfg("LOCAL_PYSCF_GRID_LEVEL", 1)                        # default --grid-level
# PySCF max_memory per SCF, MiB.
MAX_MEMORY_MB = _cfg("LOCAL_PYSCF_MAX_MEMORY_MB", 12000)
# SCF energy convergence tolerance, Hartree.
SCF_CONV_TOL = _cfg("LOCAL_PYSCF_SCF_CONV_TOL", 1e-7)
# SCF iteration ceiling before the Newton fallback.
SCF_MAX_CYCLE = _cfg("LOCAL_PYSCF_SCF_MAX_CYCLE", 150)
NEWTON_MAX_CYCLE = _cfg("LOCAL_PYSCF_NEWTON_MAX_CYCLE", 80)                 # second-order fallback when the first SCF stalls
INTERACTION_MIN_EV = _cfg("LOCAL_PYSCF_INTERACTION_MIN_EV", -20.0)            # gate: bounded interaction
# Upper bound of the bounded-interaction gate, eV.
INTERACTION_MAX_EV = _cfg("LOCAL_PYSCF_INTERACTION_MAX_EV", 5.0)
# Gate: the def2-svp -> def2-svpd shift must stay inside
# max(BASIS_SHIFT_ABSOLUTE_EV, BASIS_SHIFT_RELATIVE * |final|).
BASIS_SHIFT_ABSOLUTE_EV = _cfg("LOCAL_PYSCF_BASIS_SHIFT_ABSOLUTE_EV", 0.25)
# Relative arm of the basis-stability gate.
BASIS_SHIFT_RELATIVE = _cfg("LOCAL_PYSCF_BASIS_SHIFT_RELATIVE", 0.20)


def _run(source_record, dft, gto, provenance, grid_level: int):
    payload = source_record["payload"]
    geometry = payload["geometry"]
    symbols = geometry["symbols"]
    positions = geometry["positions_A"]
    all_indices = set(range(len(symbols)))

    def atom_spec(real_indices):
        real = set(real_indices)
        return [
            (symbol if index in real else f"ghost-{symbol}", position)
            for index, (symbol, position) in enumerate(zip(symbols, positions))
        ]

    def energy(real_indices, charge, multiplicity, basis):
        molecule = gto.M(
            atom=atom_spec(real_indices),
            basis=basis,
            charge=int(charge),
            spin=int(multiplicity) - 1,
            unit="Angstrom",
            verbose=0,
            max_memory=MAX_MEMORY_MB,
        )
        mean_field = dft.RKS(molecule) if molecule.spin == 0 else dft.UKS(molecule)
        mean_field.xc = FUNCTIONAL
        mean_field.grids.level = grid_level
        mean_field.conv_tol = SCF_CONV_TOL
        mean_field.max_cycle = SCF_MAX_CYCLE
        mean_field = mean_field.density_fit()
        started = time.monotonic()
        value = mean_field.kernel()
        converged = bool(mean_field.converged)
        used_newton = False
        if not converged:
            used_newton = True
            newton = mean_field.newton()
            newton.max_cycle = NEWTON_MAX_CYCLE
            value = newton.kernel()
            converged = bool(newton.converged)
        return {
            "energy_Ha": float(value),
            "converged": converged,
            "used_newton_fallback": used_newton,
            "elapsed_s": time.monotonic() - started,
            "nao": int(molecule.nao_nr()),
            "electron_count": int(molecule.nelectron),
        }

    ladder = []
    started = time.monotonic()
    for basis in BASES:
        complex_result = energy(
            all_indices,
            geometry["total_charge"],
            geometry["spin_multiplicity"],
            basis,
        )
        fragment_results = []
        for fragment in geometry["fragments"]:
            fragment_results.append(
                energy(
                    fragment["atom_indices"],
                    fragment["charge"],
                    fragment["spin_multiplicity"],
                    basis,
                )
            )
        interaction = (
            complex_result["energy_Ha"]
            - sum(result["energy_Ha"] for result in fragment_results)
        ) * HARTREE_TO_EV
        ladder.append(
            {
                "basis": basis,
                "counterpoise_interaction_eV": interaction,
                "complex": complex_result,
                "fragments": fragment_results,
                "all_scf_converged": complex_result["converged"]
                and all(result["converged"] for result in fragment_results),
            }
        )

    final_value = float(ladder[-1]["counterpoise_interaction_eV"])
    basis_shift = final_value - float(ladder[0]["counterpoise_interaction_eV"])
    gates = {
        "all_counterpoise_scf_calculations_converged": all(
            level["all_scf_converged"] for level in ladder
        ),
        "finite_bounded_interaction": math.isfinite(final_value)
        and INTERACTION_MIN_EV < final_value < INTERACTION_MAX_EV,
        "basis_refinement_stable_for_local_delta": abs(basis_shift)
        <= max(BASIS_SHIFT_ABSOLUTE_EV, BASIS_SHIFT_RELATIVE * abs(final_value)),
        "local_motif_scope_declared": (
            geometry.get("schema") == "pfas_realistic.local_motif_geometry.v1"
            and "does not represent the GC5A" in geometry["construction"]["scope"]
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
            "functional": "PBE",
            "basis_ladder": list(BASES),
            "grid_level": grid_level,
            "density_fitting": True,
            "counterpoise": "Boys-Bernardi full ghost basis",
            "phase": "gas",
            "geometry_policy": "frozen capped local motif; no optimization",
        },
        "result": {
            "gas_counterpoise_interaction_eV": final_value,
            "small_basis_counterpoise_interaction_eV": float(
                ladder[0]["counterpoise_interaction_eV"]
            ),
            "basis_shift_eV": basis_shift,
            "basis_sensitivity_half_width_eV": 0.5 * abs(basis_shift),
            "basis_ladder": ladder,
            "elapsed_s": time.monotonic() - started,
        },
        "gates": gates,
        "provenance": provenance,
        "claim_boundary": [
            "This is a gas-phase electronic interaction energy, not delta-G.",
            "The calculation contains one capped guanidinium contact and omits the GC5A cavity, alkyl rim, water, counterions, entropy, and standard-state terms.",
            "PBE has no empirical D3 term here; the calculation is a local method-delta check, not a reproduction of the literature B3LYP-D3/SMD full-host geometry.",
            "The experimental GC5A-6C association constant is not used as a calibration target.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=ROOT / "outputs" / "dft_inputs")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs" / "local_pyscf")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--grid-level", type=int, default=GRID_LEVEL)
    args = parser.parse_args(argv)
    if not (1 <= args.threads <= 8):
        raise SystemExit("--threads must be in [1, 8]")
    if not (0 <= args.grid_level <= 3):
        raise SystemExit("--grid-level must be in [0, 3]")
    os.environ.setdefault("OMP_NUM_THREADS", str(args.threads))
    os.environ.setdefault("MKL_NUM_THREADS", str(args.threads))

    import pyscf
    from pyscf import dft, gto, lib

    lib.num_threads(args.threads)
    provenance = {
        "device": "cpu",
        "python_executable": sys.executable,
        "python": sys.version.split()[0],
        "pyscf": pyscf.__version__,
        "numpy": importlib.metadata.version("numpy"),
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
            payload = _run(source_record, dft, gto, provenance, args.grid_level)
        except Exception as error:
            payload = {
                "motif_id": source_record["payload"]["motif_id"],
                "analyte_key": source_record["payload"]["analyte_key"],
                "status": "inconclusive",
                "source_dft_input_sha256": source_record["payload_sha256"],
                "error": {"type": type(error).__name__, "message": str(error)},
                "provenance": provenance,
            }
        record = envelope("pfas_realistic.local_pyscf_result.v1", payload)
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
        "pfas_realistic.local_pyscf_stage.v1",
        {
            "settings": {
                "functional": "PBE",
                "basis_ladder": list(BASES),
                "grid_level": args.grid_level,
                "threads": args.threads,
                "device": "cpu",
            },
            "records": rows,
            "all_supported": len(rows) == 3
            and all(row["status"] == "supported" for row in rows),
            "provenance": provenance,
        },
    )
    write_json(ROOT / "outputs" / "LOCAL_PYSCF_STAGE.json", summary)
    print(json.dumps(summary["payload"], indent=2, sort_keys=True))
    return 0 if summary["payload"]["all_supported"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
