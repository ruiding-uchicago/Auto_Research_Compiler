#!/usr/bin/env python3
"""Record pre-production xTB API and custom-output path compatibility fixes."""

from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from io_utils import envelope, sha256_file, verify_envelope, write_json  # noqa: E402


def main() -> int:
    base = json.loads((ROOT / "outputs" / "PROTOCOL.json").read_text())
    first = json.loads(
        (ROOT / "outputs" / "PROTOCOL_AMENDMENT_1.json").read_text()
    )
    if not verify_envelope(base) or not verify_envelope(first):
        raise ValueError("base protocol/amendment envelope hash mismatch")
    official_xtb = sorted((ROOT / "outputs" / "xtb").glob("gc5a6c__*.json"))
    if official_xtb:
        raise RuntimeError("amendment 2 must precede all official full-host xTB records")

    changes = {}
    for relative in ("workers/xtb_stage.py", "workers/local_xtb.py"):
        changes[relative] = {
            "base": base["payload"]["code_sha256"][relative],
            "amended": sha256_file(ROOT / relative),
        }
        if changes[relative]["base"] == changes[relative]["amended"]:
            raise RuntimeError(f"{relative} has not changed")
    payload = {
        "base_protocol_payload_sha256": base["payload_sha256"],
        "prior_amendment_payload_sha256": first["payload_sha256"],
        "amendment_scope": "xTB Python API compatibility and CLI path normalization",
        "reason": (
            "A one-case run under tmp/ failed before producing an energy because "
            "xtb-python 20.2 calls lower() on the solvent argument and therefore "
            "requires the gas sentinel string 'None', matching the parent-lane worker. "
            "The same smoke run also showed that a relative custom output directory "
            "must be resolved before recording a root-relative path."
        ),
        "timing_attestation": (
            "No outputs/xtb/gc5a6c__*.json record existed when this amendment was written; "
            "the failed tmp record contains status=inconclusive and no result field."
        ),
        "failed_smoke_record": {
            "path": "tmp/xtb_smoke/gc5a6c__acetate__rim_shallow.json",
            "payload_sha256": "7a2834133b26cd553b86847598e70cecce3d4e1510924d517af455e69333fe2e",
            "error": "AttributeError: 'NoneType' object has no attribute 'lower'",
        },
        "unchanged": [
            "molecular inputs, poses, and selected receptor",
            "GFN2-xTB Hamiltonian, ALPB-water model, and frozen geometries",
            "accuracy, SCF iteration limit, electronic temperature, and threads policy",
            "all physical/numerical gates and decision rules",
            "all UMA and PySCF methods and parameters",
        ],
        "code_sha256": changes,
    }
    record = envelope("pfas_realistic.protocol_amendment.v2", payload)
    write_json(ROOT / "outputs" / "PROTOCOL_AMENDMENT_2.json", record)
    print(json.dumps(record, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
