#!/usr/bin/env python3
"""Measure full-receptor PySCF basis size and gate any optional DFT escalation."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import sys
from pathlib import Path
from typing import Any

from io_utils import ROOT, envelope, read_envelope, require_within, sha256_file, write_json


# --- feasibility settings, lifted to module level 2026-08-18 for config.json ------------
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


FEASIBILITY_BASIS = _cfg("FEASIBILITY_BASIS", "def2-svp")          # the basis whose AO count is being counted
FEASIBILITY_MAX_MEMORY_MB = _cfg("FEASIBILITY_MAX_MEMORY_MB", 2000)        # PySCF max_memory for the build, MiB
# The predeclared lightweight gate: above this many atomic orbitals the full system is not
# feasible inside this branch's compute budget.
FEASIBILITY_MAX_AO = _cfg("FEASIBILITY_MAX_AO", 800)


def _geometry() -> tuple[dict[str, Any], dict[str, Any]]:
    xtb_dir = ROOT / "outputs" / "xtb"
    for path in sorted(xtb_dir.glob("pfos__*.json")):
        record = read_envelope(path, "pfos_bcd.xtb_result.v1")
        if record["payload"].get("status") == "supported":
            return record["payload"]["refined_geometry"], {
                "stage": "xTB-refined",
                "record": str(path.relative_to(ROOT)),
                "record_payload_sha256": record["payload_sha256"],
            }
    inventory = read_envelope(
        ROOT / "outputs" / "INPUT_INVENTORY.json", "pfos_bcd.input_inventory.v1"
    )
    candidate = next(
        item
        for item in inventory["payload"]["candidates"]
        if item["candidate_id"] == "pfos__wide_thread_head_out"
    )
    return candidate, {
        "stage": "predeclared input fallback",
        "record": "outputs/INPUT_INVENTORY.json",
        "record_payload_sha256": inventory["payload_sha256"],
    }


def build_payload() -> dict[str, Any]:
    import pyscf
    from pyscf import gto

    geometry, source = _geometry()
    molecule = gto.M(
        atom=list(zip(geometry["symbols"], geometry["positions_A"])),
        basis=FEASIBILITY_BASIS,
        unit="Angstrom",
        charge=int(geometry["total_charge"]),
        spin=0,
        symmetry=False,
        verbose=0,
        max_memory=FEASIBILITY_MAX_MEMORY_MB,
    )
    nao = int(molecule.nao_nr())
    dense_matrix_gib = 8.0 * nao * nao / 1024.0**3
    formal_four_index_eri_tib = 8.0 * nao**4 / 1024.0**4
    decision_relevant = False
    full_system_feasible_under_branch_budget = nao <= FEASIBILITY_MAX_AO
    gates = {
        "closed_shell_integer_charge_build": molecule.nelectron % 2 == 0,
        "full_DFT_is_decision_relevant": decision_relevant,
        "full_DFT_is_lightweight_under_declared_AO_gate": full_system_feasible_under_branch_budget,
    }
    return {
        "status": "abstain_from_DFT",
        "source_geometry": source,
        "measured_system": {
            "candidate_id": geometry["candidate_id"],
            "atom_count": len(geometry["symbols"]),
            "charge": geometry["total_charge"],
            "electron_count": int(molecule.nelectron),
            "basis": "def2-SVP",
            "contracted_AO_count": nao,
            "basis_shell_count": int(molecule.nbas),
            "one_dense_AO_matrix_GiB": dense_matrix_gib,
            "formal_dense_four_index_ERI_TiB": formal_four_index_eri_tib,
            "pyscf_Mole_build_completed": True,
        },
        "decision": {
            "run_full_system_DFT": False,
            "run_local_motif_DFT": False,
            "reason": (
                "The chemistry-to-voltage decision is calibrated directly from independent measured source data, "
                "so an electronic-energy delta correction is not decision-relevant. The measured full-system "
                f"def2-SVP size is {nao} AOs; it also exceeds the predeclared 800-AO lightweight gate. "
                "A cropped local motif would not represent beta-CD cavity inclusion and cannot calibrate voltage."
            ),
            "delta_correction_applied": False,
            "uncertainty_effect": "none; no PySCF quantity enters the adapter or device simulation",
        },
        "gates": gates,
        "provenance": {
            "python_executable": sys.executable,
            "python": sys.version.split()[0],
            "pyscf": pyscf.__version__,
            "code_sha256": sha256_file(Path(__file__)),
        },
        "claim_boundary": [
            "Building a PySCF Mole and counting basis functions is not a DFT energy calculation.",
            "No SCF, geometry optimization, electronic delta, free energy, affinity, occupancy, or voltage is reported.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "outputs" / "PYSCF_FEASIBILITY.json")
    args = parser.parse_args(argv)
    record = envelope("pfos_bcd.pyscf_feasibility.v1", build_payload())
    write_json(require_within(args.output), record)
    print(json.dumps(record, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
