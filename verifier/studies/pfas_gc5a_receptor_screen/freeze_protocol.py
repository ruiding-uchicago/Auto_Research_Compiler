#!/usr/bin/env python3
"""Write the immutable, content-addressed screening protocol declaration."""

from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from io_utils import envelope, sha256_file, verify_envelope, write_json  # noqa: E402


def main() -> int:
    inventory_path = ROOT / "outputs" / "INPUT_INVENTORY.json"
    inventory = json.loads(inventory_path.read_text())
    if not verify_envelope(inventory):
        raise ValueError("input inventory envelope hash mismatch")
    code_paths = [
        ROOT / "pfas_model.py",
        ROOT / "workers" / "uma_stage.py",
        ROOT / "workers" / "xtb_stage.py",
        ROOT / "prepare_dft.py",
        ROOT / "workers" / "local_xtb.py",
        ROOT / "workers" / "local_pyscf.py",
        ROOT / "finalize_screen.py",
    ]
    payload = {
        "input_inventory_payload_sha256": inventory["payload_sha256"],
        "receptor": "full pentacationic GC5A-6C, C70H110N15O5+5",
        "analytes": ["PFOA anion", "PFBA anion", "acetate"],
        "pose_policy": "three predeclared common-rule poses per analyte",
        "uma": {
            "model": "UMA-S-1p1 OMol",
            "device": "cpu",
            "optimizer": "ASE BFGS",
            "fmax_eV_per_A": 0.10,
            "max_steps": 180,
            "max_step_A": 0.10,
            "fixed_atoms": "30 aromatic carbons plus five methylene bridges",
            "gates": {
                "fmax_tolerance_factor": 1.05,
                "minimum_interfragment_heavy_distance_A": 0.75,
                "absolute_interaction_bound_eV": 100.0,
            },
        },
        "xtb": {
            "method": "GFN2-xTB",
            "solvent": "ALPB water",
            "geometry": "frozen UMA-relaxed",
            "accuracy": 0.5,
            "max_scf_iterations": 1000,
            "electronic_temperature_K": 1000.0,
            "separated_minimum_x_distance_A": 30.0,
            "gates": {
                "minimum_interfragment_heavy_distance_A": 0.75,
                "maximum_retained_contact_distance_A": 3.2,
                "maximum_absolute_separated_interaction_eV": 0.10,
                "aqueous_interaction_range_eV": [-20.0, 5.0],
            },
        },
        "local_calibration": {
            "selection": (
                "one capped guanidinium motif per analyte from the pose nearest "
                "that analyte's xTB median"
            ),
            "local_xtb": "gas-phase frozen-geometry GFN2-xTB",
            "local_dft": {
                "engine": "PySCF CPU",
                "functional": "PBE",
                "basis_ladder": ["def2-svp", "def2-svpd"],
                "grid_level": 1,
                "counterpoise": "Boys-Bernardi full ghost basis",
                "geometry": "frozen capped motif",
                "basis_stability_gate": "abs(shift) <= max(0.25 eV, 20% of final magnitude)",
            },
            "delta": "PBE/def2-SVPD CP local interaction minus local gas xTB interaction",
        },
        "decision": {
            "margin": "interferent minus PFOA; positive favors PFOA",
            "screening_supported": (
                "both corrected deterministic pose-plus-basis lower bounds > 0"
            ),
            "failed": (
                "at least one interferent favored across its corrected full interval"
            ),
            "otherwise": "abstain",
            "thermodynamic_claim": "always abstain because no Delta G is calculated",
        },
        "anti_tuning_attestation": (
            "No experimental Ka, predecessor simple-guanidinium result, or emerging "
            "UMA/xTB/DFT energy is used to change a pose, method, threshold, or correction."
        ),
        "code_sha256": {
            str(path.relative_to(ROOT)): sha256_file(path) for path in code_paths
        },
    }
    record = envelope("pfas_realistic.protocol.v1", payload)
    write_json(ROOT / "outputs" / "PROTOCOL.json", record)
    print(json.dumps(record, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
