#!/usr/bin/env python3
"""Freeze the predeclared scientific and decision protocol before solver runs."""

from __future__ import annotations

import json

from io_utils import ROOT, envelope, read_envelope, sha256_file, write_json


def main() -> int:
    inventory = read_envelope(
        ROOT / "outputs" / "INPUT_INVENTORY.json", "pfos_bcd.input_inventory.v1"
    )
    sources = read_envelope(
        ROOT / "outputs" / "SOURCE_INVENTORY.json", "pfos_bcd.source_inventory.v1"
    )
    code_paths = [
        "io_utils.py",
        "xlsx_minimal.py",
        "source_data.py",
        "molecular_model.py",
        "build_inputs.py",
        "workers/uma_stage.py",
        "workers/xtb_stage.py",
        "pyscf_feasibility.py",
        "fit_adapter.py",
        "run_device.py",
        "finalize_design.py",
    ]
    missing = [relative for relative in code_paths if not (ROOT / relative).is_file()]
    if missing:
        raise FileNotFoundError(f"cannot freeze protocol before code exists: {missing}")
    payload = {
        "input_inventory_payload_sha256": inventory["payload_sha256"],
        "source_inventory_payload_sha256": sources["payload_sha256"],
        "code_sha256": {
            relative: sha256_file(ROOT / relative) for relative in code_paths
        },
        "molecular": {
            "inventory": "beta-CD x PFOS/SDS/trichloroacetate x three fixed poses = 9",
            "source_neutral_TCAA": "negative control rejected before solver",
            "uma": {
                "model": "UMA-S-1p1",
                "task": "omol",
                "device": "cpu",
                "optimizer": "ASE BFGS",
                "fmax_eV_per_A": 0.10,
                "max_steps": 160,
                "max_step_A": 0.08,
                "fixed_atoms": "beta-CD C1-C5/O4/O5 core; rim hydroxyls and guest mobile",
                "role": "gas-phase pre-relaxation and frozen-fragment electronic diagnostic",
            },
            "xtb": {
                "method": "GFN2-xTB",
                "solvent": "ALPB water",
                "optimizer": "ASE BFGS",
                "fmax_eV_per_A": 0.10,
                "max_steps": 120,
                "max_step_A": 0.08,
                "separated_translation_A": 35.0,
                "role": "implicit-water constrained refinement and frozen-fragment electronic diagnostic",
            },
            "physical_gates": {
                "minimum_interfragment_heavy_distance_A": 0.75,
                "host_OH_range_A": [0.75, 1.25],
                "covalent_bond_length_ratio_range": [0.70, 1.35],
                "inclusion_hydrophobic_center_max_radial_A": 3.5,
                "maximum_absolute_separated_residual_eV": 0.15,
                "complete_matrix_requirement": "at least two supported xTB poses per analyte",
            },
            "energy_claim_boundary": (
                "UMA/xTB/PySCF values are electronic model energies only. They never become "
                "Delta G, K, occupancy, concentration, surface charge, or voltage."
            ),
        },
        "empirical_adapter": {
            "source": "Nature source-data Fig. 2c added-PFOS concentration versus DeltaVth",
            "calibration_domain_ppt": [0.25, 100.0],
            "training_concentrations_ppt": [0.25, 0.4, 0.5, 1.0, 50.0, 100.0],
            "held_out_concentrations_ppt": [10.0],
            "target_concentration_ppt": 4.0,
            "model_forms": [
                "linear interpolation in log10 concentration",
                "PCHIP interpolation in log10 concentration",
                "weighted three-parameter Hill saturation curve",
            ],
            "uncertainty": {
                "sem_draws": 2000,
                "seed": 20250814,
                "assumption": "independent Gaussian draws using reported SEM as one standard deviation",
                "selection_interval": "2.5/97.5 percentiles across model forms and SEM draws fitted on training records only",
                "held_out_validation": "10 ppt is independent validation-only; its residual and validation gate are reported diagnostically and excluded from the target interval, device cases, score, and operating-point selection",
            },
            "validation_gate": "reported separately from selection gates: absolute held-out residual <= max(3 SEM, 20 percent of held-out response)",
            "model_form_gate_mV": 25.0,
            "mapping": "positive measured threshold shift maps to negative DEVSIM effective gate shift",
        },
        "device": {
            "solver": "real 2-D DEVSIM through read-only studies/chemfet_device functions",
            "all_generated_files": "inside this branch/runs/devsim",
            "drain_voltage_V": 0.05,
            "baseline_gate_values_V": [-0.8, -0.6, -0.4, -0.2, 0.0, 0.2, 0.4, 0.6, 0.8],
            "current_floor_A_per_cm": 1.0e-6,
            "selection_rule": "maximize worst-case absolute relative current signal across low/nominal/high shift",
            "minimum_robust_relative_signal": 0.01,
            "negative_controls": [
                "zero effective shift must produce <=1e-10 absolute relative signal",
                "out-of-range shifted gate must fail before DEVSIM starts",
            ],
        },
        "selectivity": {
            "equal_molar_panel_gate": "each organic interferent mean + 1.96 SEM < 50 percent of PFOS response",
            "SDS_gate": "PFOS QCM density minus SDS QCM density at 0.2 mM has positive 95 percent lower bound",
            "MD_context_only": "published beta-CD Kb ratios cannot override measured rGO-surface or FET interference",
        },
        "decision": {
            "conditional_detection": "training-only adapter selection gates and DEVSIM gates pass at 4 ppt; the independent 10 ppt validation gate is reported separately",
            "selective_golden_case": "molecular completeness, adapter, DEVSIM, and all selectivity gates pass",
            "positive_candidate": "select the best runnable receptor/device/operating point with a transparent weighted score",
            "risk_policy": "failed selection or selectivity gates remain visible risk flags; training-only adapter stability and selectivity evidence score the candidate, while the separate 10 ppt held-out validation result does not change the score, gates, or operating-point selection",
            "validation_status": "in_silico_candidate_for_wet_lab",
        },
    }
    record = envelope("pfos_bcd.protocol.v1", payload)
    write_json(ROOT / "outputs" / "PROTOCOL.json", record)
    print(json.dumps(record, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
