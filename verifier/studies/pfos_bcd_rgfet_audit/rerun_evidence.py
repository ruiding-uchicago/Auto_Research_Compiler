#!/usr/bin/env python3
"""Compare independent rerun artifacts against primary solver and analysis records."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from io_utils import ROOT, envelope, read_envelope, require_within, sha256_file, write_json


CASE = "pfos__wide_thread_head_out"


def _record(relative: str, schema: str):
    return read_envelope(ROOT / relative, schema)


def build_payload() -> dict:
    primary_uma = _record(f"outputs/uma/{CASE}.json", "pfos_bcd.uma_result.v1")
    rerun_uma = _record(f"outputs/rerun/uma/{CASE}.json", "pfos_bcd.uma_result.v1")
    primary_xtb = _record(f"outputs/xtb/{CASE}.json", "pfos_bcd.xtb_result.v1")
    rerun_xtb = _record(f"outputs/rerun/xtb/{CASE}.json", "pfos_bcd.xtb_result.v1")
    primary_adapter = _record("outputs/ADAPTER.json", "pfos_bcd.empirical_adapter.v1")
    rerun_adapter = _record("outputs/rerun/ADAPTER.json", "pfos_bcd.empirical_adapter.v1")

    uma_coordinate_difference = float(
        np.max(
            np.abs(
                np.asarray(primary_uma["payload"]["relaxed_geometry"]["positions_A"])
                - np.asarray(rerun_uma["payload"]["relaxed_geometry"]["positions_A"])
            )
        )
    )
    uma_energy_difference = abs(
        primary_uma["payload"]["result"]["gas_electronic_frozen_fragment_interaction_eV"]
        - rerun_uma["payload"]["result"]["gas_electronic_frozen_fragment_interaction_eV"]
    )
    xtb_coordinate_difference = float(
        np.max(
            np.abs(
                np.asarray(primary_xtb["payload"]["refined_geometry"]["positions_A"])
                - np.asarray(rerun_xtb["payload"]["refined_geometry"]["positions_A"])
            )
        )
    )
    xtb_energy_difference = abs(
        primary_xtb["payload"]["result"]["ALPB_water_electronic_frozen_fragment_interaction_eV"]
        - rerun_xtb["payload"]["result"]["ALPB_water_electronic_frozen_fragment_interaction_eV"]
    )
    csv_checks = []
    for label in ("baseline", "low_response", "nominal", "high_response", "zero_control"):
        for filename in ("transfer.csv", "carrier_minima.csv", "current_continuity.csv"):
            primary = ROOT / "runs" / "devsim" / "runs" / label / filename
            rerun = ROOT / "runs" / "devsim_rerun" / "runs" / label / filename
            csv_checks.append(
                {
                    "case": label,
                    "file": filename,
                    "primary_sha256": sha256_file(primary),
                    "rerun_sha256": sha256_file(rerun),
                    "byte_identical": primary.read_bytes() == rerun.read_bytes(),
                }
            )
    checks = {
        "UMA_status_matches": primary_uma["payload"]["status"] == rerun_uma["payload"]["status"],
        "UMA_max_coordinate_difference_le_1e_minus_8_A": uma_coordinate_difference <= 1.0e-8,
        "UMA_electronic_energy_difference_le_1e_minus_8_eV": uma_energy_difference <= 1.0e-8,
        "xTB_status_matches": primary_xtb["payload"]["status"] == rerun_xtb["payload"]["status"],
        "xTB_max_coordinate_difference_le_1e_minus_7_A": xtb_coordinate_difference <= 1.0e-7,
        "xTB_electronic_energy_difference_le_1e_minus_7_eV": xtb_energy_difference <= 1.0e-7,
        "adapter_payload_byte_deterministic": primary_adapter["payload_sha256"]
        == rerun_adapter["payload_sha256"],
        "DEVSIM_CSVs_byte_identical": all(item["byte_identical"] for item in csv_checks),
    }
    return {
        "status": "pass" if all(checks.values()) else "fail",
        "rerun_case": CASE,
        "checks": checks,
        "differences": {
            "UMA_max_coordinate_A": uma_coordinate_difference,
            "UMA_electronic_energy_eV": uma_energy_difference,
            "xTB_max_coordinate_A": xtb_coordinate_difference,
            "xTB_electronic_energy_eV": xtb_energy_difference,
        },
        "DEVSIM_file_checks": csv_checks,
        "record_payload_sha256": {
            "primary_UMA": primary_uma["payload_sha256"],
            "rerun_UMA": rerun_uma["payload_sha256"],
            "primary_xTB": primary_xtb["payload_sha256"],
            "rerun_xTB": rerun_xtb["payload_sha256"],
            "primary_adapter": primary_adapter["payload_sha256"],
            "rerun_adapter": rerun_adapter["payload_sha256"],
        },
        "claim_boundary": "This checks deterministic rerun agreement on the same Mac/software stack; it is not independent experimental or method validation.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "outputs" / "RERUN_EVIDENCE.json")
    args = parser.parse_args(argv)
    record = envelope("pfos_bcd.rerun_evidence.v1", build_payload())
    write_json(require_within(args.output), record)
    print(json.dumps(record, indent=2, sort_keys=True))
    return 0 if record["payload"]["status"] == "pass" else 2


if __name__ == "__main__":
    raise SystemExit(main())
