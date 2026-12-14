#!/usr/bin/env python3
"""Record the conservative pre-production guanidinium proton-integrity gate."""

from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from io_utils import envelope, sha256_file, verify_envelope, write_json  # noqa: E402


def main() -> int:
    base = json.loads((ROOT / "outputs" / "PROTOCOL.json").read_text())
    second = json.loads(
        (ROOT / "outputs" / "PROTOCOL_AMENDMENT_2.json").read_text()
    )
    smoke = json.loads(
        (ROOT / "tmp" / "xtb_smoke_v2" / "gc5a6c__acetate__rim_shallow.json").read_text()
    )
    if not all(verify_envelope(record) for record in (base, second, smoke)):
        raise ValueError("base/amendment/smoke envelope hash mismatch")
    official_xtb = sorted((ROOT / "outputs" / "xtb").glob("gc5a6c__*.json"))
    if official_xtb:
        raise RuntimeError("amendment 3 must precede all official full-host xTB records")
    old_hash = second["payload"]["code_sha256"]["workers/xtb_stage.py"]["amended"]
    new_hash = sha256_file(ROOT / "workers" / "xtb_stage.py")
    payload = {
        "base_protocol_payload_sha256": base["payload_sha256"],
        "prior_amendment_payload_sha256": second["payload_sha256"],
        "amendment_scope": "conservative proton-assignment physical gate",
        "reason": (
            "The corrected one-case tmp smoke calculation revealed that gas-phase UMA "
            "had elongated the declared guanidinium N-H bond to 1.8287 A while reducing "
            "H...O to 0.9939 A, incompatible with the fixed +5-host/-1-analyte proton "
            "assignment. A supported xTB review must retain N-H <= 1.30 A and H...O >= "
            "1.20 A as well as the existing H...O <= 3.20 A contact gate."
        ),
        "directionality_attestation": (
            "This new gate can only convert a case from supported to inconclusive. It "
            "does not alter an energy, pose, method, or threshold to obtain a positive result."
        ),
        "timing_attestation": (
            "No outputs/xtb/gc5a6c__*.json record existed when this amendment was written."
        ),
        "evidence": {
            "temporary_smoke_record_payload_sha256": smoke["payload_sha256"],
            "declared_donor_N_to_H_distance_A": 1.8287122234993187,
            "nearest_carboxylate_H_to_O_distance_A": 0.9938636200720552,
            "separated_aqueous_interaction_eV": -0.12959928789859987,
            "existing_separated_gate_remains_eV": 0.10,
        },
        "unchanged": [
            "all input geometries and computed energies",
            "UMA/xTB/PySCF methods and settings",
            "the 30 A separated-reference gate",
            "all selectivity and delta-correction formulas",
        ],
        "workers/xtb_stage.py_sha256": {"prior": old_hash, "amended": new_hash},
    }
    record = envelope("pfas_realistic.protocol_amendment.v3", payload)
    write_json(ROOT / "outputs" / "PROTOCOL_AMENDMENT_3.json", record)
    print(json.dumps(record, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
