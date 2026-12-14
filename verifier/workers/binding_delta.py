#!/usr/bin/env python3
"""Explicit electronic delta correction for an implicit-water interaction energy."""

from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from _wire import emit, gate, guard_main, read_params  # noqa: E402


def body() -> None:
    p = read_params()
    xtb_aqueous = float(p["xtb_aqueous_interaction_eV"])
    xtb_gas = float(p["xtb_gas_interaction_eV"])
    dft_gas = float(p["dft_gas_interaction_eV"])
    pose_half = float(p["xtb_aqueous_pose_half_width_eV"])
    basis_half = float(p["dft_basis_half_width_eV"])
    model_half = float(p["declared_model_discrepancy_eV"])

    electronic_delta = dft_gas - xtb_gas
    value = xtb_aqueous + electronic_delta
    half_width = pose_half + basis_half + model_half
    low = value - half_width
    high = value + half_width
    uncertainty = {
        "kind": "model_discrepancy_interval",
        "low": low,
        "high": high,
        "half_width": half_width,
        "relative_half_width": half_width / max(abs(value), 1e-300),
        "components": [
            {
                "name": "xTB aqueous pose sensitivity",
                "half_width_eV": pose_half,
                "combination": "conservative linear sum",
            },
            {
                "name": "DFT basis refinement sensitivity",
                "half_width_eV": basis_half,
                "combination": "conservative linear sum",
            },
            {
                "name": "declared cross-method model discrepancy",
                "half_width_eV": model_half,
                "combination": "conservative linear sum",
            },
        ],
        "basis": (
            "E_aq,corr = E_xTB,aq + (E_DFT,gas - E_xTB,gas), with all gas terms "
            "evaluated on the identical xTB-refined geometry. The interval linearly sums "
            "the measured pose and basis sensitivities with a caller-declared model-form "
            "allowance. It is deliberately conservative and is not a confidence interval."
        ),
    }
    finite = all(
        math.isfinite(number)
        for number in (
            xtb_aqueous, xtb_gas, dft_gas, pose_half, basis_half, model_half, value
        )
    )
    gates = [
        gate(
            "all_delta_correction_inputs_are_finite", "numerical", finite,
            f"xTB(aq)={xtb_aqueous:.6f}, xTB(gas)={xtb_gas:.6f}, "
            f"DFT(gas)={dft_gas:.6f} eV",
        ),
        gate(
            "uncertainty_components_are_nonnegative", "physical",
            pose_half >= 0.0 and basis_half >= 0.0 and model_half >= 0.0,
            f"half-width components: pose={pose_half:.6f}, basis={basis_half:.6f}, "
            f"model={model_half:.6f} eV",
        ),
        gate(
            "delta_corrected_interaction_is_bounded", "physical",
            -20.0 < value < 5.0,
            f"delta-corrected implicit-water interaction {value:.6f} eV",
        ),
        {
            "name": "same_geometry_and_fragments_for_gas_delta",
            "kind": "physical",
            "status": "not_applicable",
            "detail": (
                "This scalar worker cannot inspect geometry. The workflow layer must prove "
                "that xTB(gas) and DFT(gas) descend from the same content-addressed xTB "
                "geometry; absent that provenance this result cannot support a design."
            ),
        },
    ]
    emit({
        "ok": True,
        "engine_version": "physroute analytic delta bridge v1",
        "observable": {
            "name": "delta_corrected_implicit_water_interaction_energy_eV",
            "value": value,
            "unit": "eV",
            "uncertainty": uncertainty,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "gas_phase_electronic_delta_eV", "value": electronic_delta, "unit": "eV"},
                {"name": "total_conservative_half_width_eV", "value": half_width, "unit": "eV"},
            ],
            "equation": "E_xTB_aq + E_DFT_gas - E_xTB_gas",
            "interpretation": (
                "Electronic delta-corrected implicit-solvent interaction. This is not a "
                "standard binding free energy and cannot be exponentiated into Kd without "
                "an explicit thermodynamic model."
            ),
        },
    })


if __name__ == "__main__":
    guard_main(body)
