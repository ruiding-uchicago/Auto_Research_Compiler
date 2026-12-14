#!/usr/bin/env python3
"""Record the pre-xTB static correction to the raw pose-envelope aggregator."""

from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from io_utils import envelope, sha256_file, verify_envelope, write_json  # noqa: E402


def main() -> int:
    base_path = ROOT / "outputs" / "PROTOCOL.json"
    base = json.loads(base_path.read_text())
    if not verify_envelope(base):
        raise ValueError("base protocol envelope hash mismatch")
    xtb_records = sorted((ROOT / "outputs" / "xtb").glob("gc5a6c__*.json"))
    if xtb_records:
        raise RuntimeError("amendment must be frozen before any full-host xTB result exists")
    old_hash = base["payload"]["code_sha256"]["prepare_dft.py"]
    new_hash = sha256_file(ROOT / "prepare_dft.py")
    if old_hash == new_hash:
        raise RuntimeError("prepare_dft.py has not changed; no amendment is needed")
    payload = {
        "base_protocol_payload_sha256": base["payload_sha256"],
        "amendment_scope": "raw xTB deterministic pose-envelope aggregation only",
        "reason": (
            "Static review found that the optimistic global bound selected the weaker "
            "competitor (max of competitor maxima), and raw failure used only a median. "
            "The corrected bound uses min of competitor maxima and declares failure only "
            "when an interferent remains favored through its complete pose envelope."
        ),
        "timing_attestation": (
            "No outputs/xtb/gc5a6c__*.json record existed when this amendment was written."
        ),
        "unchanged": [
            "all molecular inputs and poses",
            "UMA model, optimization, and gates",
            "xTB method, solvent, single-point policy, and gates",
            "DFT motif selection, method, basis ladder, and gates",
            "final corrected-decision formula",
        ],
        "prepare_dft_sha256": {"base": old_hash, "amended": new_hash},
        "authoritative_raw_rule": {
            "lower_bound": (
                "min(interferent pose energies) - max(PFOA pose energies)"
            ),
            "upper_bound": (
                "min over interferents of max(that interferent pose energies) "
                "- min(PFOA pose energies)"
            ),
            "screening_supported": "lower bound > 0",
            "failed": "upper bound <= 0",
            "otherwise": "abstain",
        },
    }
    record = envelope("pfas_realistic.protocol_amendment.v1", payload)
    write_json(ROOT / "outputs" / "PROTOCOL_AMENDMENT_1.json", record)
    print(json.dumps(record, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
