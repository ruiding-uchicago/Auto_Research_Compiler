#!/usr/bin/env python3
"""Record the pre-production no-delta final-report semantics correction."""

from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from io_utils import envelope, sha256_file, verify_envelope, write_json  # noqa: E402


def main() -> int:
    base = json.loads((ROOT / "outputs" / "PROTOCOL.json").read_text())
    third = json.loads(
        (ROOT / "outputs" / "PROTOCOL_AMENDMENT_3.json").read_text()
    )
    if not verify_envelope(base) or not verify_envelope(third):
        raise ValueError("base protocol/amendment envelope hash mismatch")
    if sorted((ROOT / "outputs" / "xtb").glob("gc5a6c__*.json")):
        raise RuntimeError("amendment 4 must precede all official full-host xTB records")
    old_hash = base["payload"]["code_sha256"]["finalize_screen.py"]
    new_hash = sha256_file(ROOT / "finalize_screen.py")
    payload = {
        "base_protocol_payload_sha256": base["payload_sha256"],
        "prior_amendment_payload_sha256": third["payload_sha256"],
        "amendment_scope": "final report wording for an unavailable local delta",
        "reason": (
            "The final result must say that no delta was applied when upstream gates "
            "prevent creation of a complete supported local calibration set, rather "
            "than unconditionally describing a delta as applied."
        ),
        "timing_attestation": (
            "No outputs/xtb/gc5a6c__*.json record existed when this amendment was written."
        ),
        "unchanged": [
            "all inputs, energies, methods, gates, uncertainty formulas, and decisions",
            "the local-delta formula when a supported calibration set exists",
        ],
        "finalize_screen.py_sha256": {"base": old_hash, "amended": new_hash},
    }
    record = envelope("pfas_realistic.protocol_amendment.v4", payload)
    write_json(ROOT / "outputs" / "PROTOCOL_AMENDMENT_4.json", record)
    print(json.dumps(record, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
