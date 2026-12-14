#!/usr/bin/env python3
"""Apply the local DFT-minus-xTB delta and propagate pose/basis intervals."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from io_utils import envelope, sha256_file, verify_envelope, write_json  # noqa: E402
from pfas_model import ANALYTES  # noqa: E402


def corrected_decision(
    screen: dict[str, Any], corrections: dict[str, dict[str, float]]
) -> dict[str, Any]:
    required = set(ANALYTES)
    if not screen.get("complete") or set(corrections) != required:
        return {
            "status": "abstain",
            "reason": "complete xTB matrix and supported local corrections are required",
            "comparisons": {},
        }

    summaries = screen["analytes"]
    pfoa = summaries["pfoa"]
    comparisons = {}
    for competitor in ("pfba", "acetate"):
        raw_nominal = summaries[competitor]["median_eV"] - pfoa["median_eV"]
        raw_pose_low = summaries[competitor]["minimum_eV"] - pfoa["maximum_eV"]
        raw_pose_high = summaries[competitor]["maximum_eV"] - pfoa["minimum_eV"]
        delta_difference = (
            corrections[competitor]["delta_eV"] - corrections["pfoa"]["delta_eV"]
        )
        # A conservative sum is used because the two basis sensitivities are not
        # independent statistical errors.
        basis_bound = (
            corrections[competitor]["basis_half_width_eV"]
            + corrections["pfoa"]["basis_half_width_eV"]
        )
        corrected_nominal = raw_nominal + delta_difference
        comparisons[competitor] = {
            "raw_xtb_nominal_margin_eV": raw_nominal,
            "local_delta_difference_eV": delta_difference,
            "corrected_nominal_margin_eV": corrected_nominal,
            "corrected_nominal_basis_interval_eV": [
                corrected_nominal - basis_bound,
                corrected_nominal + basis_bound,
            ],
            "raw_pose_envelope_eV": [raw_pose_low, raw_pose_high],
            "corrected_pose_plus_basis_envelope_eV": [
                raw_pose_low + delta_difference - basis_bound,
                raw_pose_high + delta_difference + basis_bound,
            ],
            "sign_convention": "competitor minus PFOA; positive favors PFOA",
        }

    worst_low = min(
        comparison["corrected_pose_plus_basis_envelope_eV"][0]
        for comparison in comparisons.values()
    )
    worst_high = min(
        comparison["corrected_pose_plus_basis_envelope_eV"][1]
        for comparison in comparisons.values()
    )
    strongest = min(
        comparisons,
        key=lambda key: (comparisons[key]["corrected_nominal_margin_eV"], key),
    )
    if worst_low > 0.0:
        status = "screening_supported"
        reason = "both corrected deterministic pose-plus-basis intervals favor PFOA"
    elif worst_high <= 0.0:
        status = "failed"
        reason = "at least one interferent remains favored across its corrected interval"
    else:
        status = "abstain"
        reason = "at least one corrected pose-plus-basis interval crosses zero"
    return {
        "status": status,
        "reason": reason,
        "strongest_interferent_after_local_delta": strongest,
        "comparisons": comparisons,
        "global_lower_margin_eV": worst_low,
        "global_upper_margin_eV": worst_high,
        "unquantified_uncertainty": (
            "transfer of a capped gas-phase guanidinium delta to the full GC5A ALPB-water "
            "interaction; this is outside the numeric interval"
        ),
    }


def _load_records(directory: Path, pattern: str) -> dict[str, dict[str, Any]]:
    records = {}
    for path in sorted(directory.glob(pattern)):
        record = json.loads(path.read_text())
        if not verify_envelope(record):
            raise ValueError(f"envelope hash mismatch: {path}")
        records[record["payload"]["analyte_key"]] = record
    return records


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--selection", type=Path, default=ROOT / "outputs" / "DFT_SELECTION.json"
    )
    parser.add_argument(
        "--local-xtb-dir", type=Path, default=ROOT / "outputs" / "local_xtb"
    )
    parser.add_argument(
        "--local-pyscf-dir", type=Path, default=ROOT / "outputs" / "local_pyscf"
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / "outputs" / "FINAL_SCREEN.json"
    )
    args = parser.parse_args(argv)

    selection = json.loads(args.selection.read_text())
    if not verify_envelope(selection):
        raise ValueError(f"selection envelope hash mismatch: {args.selection}")
    local_xtb = _load_records(args.local_xtb_dir, "local_guanidinium__*.json")
    local_pyscf = _load_records(args.local_pyscf_dir, "local_guanidinium__*.json")

    corrections = {}
    correction_records = []
    for analyte in ANALYTES:
        xtb_record = local_xtb.get(analyte)
        dft_record = local_pyscf.get(analyte)
        if not xtb_record or not dft_record:
            continue
        xtb = xtb_record["payload"]
        dft = dft_record["payload"]
        if xtb.get("status") != "supported" or dft.get("status") != "supported":
            continue
        if xtb["geometry_sha256"] != dft["geometry_sha256"]:
            raise ValueError(f"local xTB/DFT geometry hash mismatch for {analyte}")
        xtb_value = float(xtb["result"]["gas_frozen_fragment_interaction_eV"])
        dft_value = float(dft["result"]["gas_counterpoise_interaction_eV"])
        correction = {
            "local_xtb_gas_interaction_eV": xtb_value,
            "local_pbe_def2_svpd_cp_interaction_eV": dft_value,
            "delta_eV": dft_value - xtb_value,
            "basis_half_width_eV": float(
                dft["result"]["basis_sensitivity_half_width_eV"]
            ),
        }
        corrections[analyte] = correction
        correction_records.append(
            {
                "analyte_key": analyte,
                **correction,
                "local_xtb_record_sha256": xtb_record["payload_sha256"],
                "local_pyscf_record_sha256": dft_record["payload_sha256"],
            }
        )

    screen = selection["payload"]["screen"]
    decision = corrected_decision(screen, corrections)
    if correction_records:
        delta_boundary = (
            "The applied delta is gas-phase PBE/def2-SVPD counterpoise minus "
            "gas-phase GFN2-xTB for a capped local motif."
        )
    else:
        delta_boundary = (
            "No local DFT-minus-xTB delta was applied because no complete supported "
            "local calibration set was available."
        )
    payload = {
        "receptor": (
            "5,11,17,23,29-pentaguanidinium-31,32,33,34,35-"
            "penta(4-methylpentyloxy)calix[5]arene (GC5A-6C)"
        ),
        "raw_xtb_screen": screen,
        "local_method_corrections": correction_records,
        "computational_screen_decision": decision,
        "thermodynamic_claim_status": "abstain",
        "thermodynamic_claim_reason": (
            "No sampled quantity is a solution binding free energy: explicit hydration, "
            "ions/counterions, protonation equilibria, receptor/analyte conformer ensembles, "
            "entropy, and standard-state corrections are absent."
        ),
        "experimental_anchor_policy": (
            "The literature GC5A-6C PFOA association constant is provenance for choosing "
            "a realistic scaffold only; it is not fitted to any computed energy or local motif."
        ),
        "quantity_boundary": [
            "UMA values are gas-phase MLIP frozen-fragment electronic interactions after constrained pre-relaxation.",
            "Full-host xTB values are ALPB-water frozen-fragment electronic interactions on UMA geometries.",
            delta_boundary,
            "Pose envelopes and basis sensitivities are deterministic sensitivity bounds, not confidence intervals.",
        ],
        "input_hashes": {
            "dft_selection": selection["payload_sha256"],
        },
        "code_sha256": {
            "finalize_screen.py": sha256_file(Path(__file__)),
            "io_utils.py": sha256_file(ROOT / "io_utils.py"),
        },
    }
    result = envelope("pfas_realistic.final_screen.v1", payload)
    write_json(args.output, result)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if decision["status"] == "screening_supported" else 2


if __name__ == "__main__":
    raise SystemExit(main())
