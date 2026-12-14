#!/usr/bin/env python3
"""GFN2-xTB implicit-water refinement of a content-addressed molecular complex."""

from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from _complex_library import (  # noqa: E402
    atoms_from_content,
    content_with_positions,
    fragment_atoms,
    minimum_interfragment_distance,
)
from _wire import emit, gate, guard_main, read_params  # noqa: E402
from artifacts import GEOMETRY_KIND, artifact_by_role, make_artifact  # noqa: E402


def body() -> None:
    p = read_params()
    artifacts = p.pop("__artifacts__", [])
    source = artifact_by_role(artifacts, "uma_relaxed_complex_geometry")
    content = source["content"]

    import numpy as np
    from ase.optimize import BFGS
    from xtb.ase.calculator import XTB

    atoms = atoms_from_content(content)
    fmax_target = float(p["fmax_eV_per_A"])
    max_steps = int(round(p["max_steps"]))

    def calculator(solvent):
        return XTB(
            method="GFN2-xTB", solvent=solvent, accuracy=0.5,
            max_iterations=1000, electronic_temperature=1000.0,
        )

    atoms.calc = calculator("water")
    optimizer = BFGS(atoms, logfile=None)
    optimizer.run(fmax=fmax_target, steps=max_steps)
    force_max = float(np.linalg.norm(atoms.get_forces(), axis=1).max())

    def interaction(solvent):
        atoms.calc = calculator(solvent)
        e_complex = float(atoms.get_potential_energy())
        fragment_energies = []
        for index in range(len(content["fragments"])):
            fragment = fragment_atoms(content, atoms, index)
            fragment.calc = calculator(solvent)
            fragment_energies.append(float(fragment.get_potential_energy()))
        return e_complex - sum(fragment_energies), e_complex, fragment_energies

    aqueous_value, aqueous_complex, aqueous_fragments = interaction("water")
    gas_value, gas_complex, gas_fragments = interaction("None")

    contact_a, contact_b = content["contact_atom_indices"]
    direction = atoms.positions[contact_b] - atoms.positions[contact_a]
    direction /= np.linalg.norm(direction)
    second = content["fragments"][1]["atom_indices"]
    ladder = []
    for shift in (-0.10, 0.0, 0.10):
        shifted = atoms.copy()
        shifted.positions[second] += shift * direction
        shifted.calc = calculator("water")
        e_complex = float(shifted.get_potential_energy())
        ladder.append(e_complex - sum(aqueous_fragments))
    low, high = min(ladder), max(ladder)
    uncertainty = {
        "kind": "sensitivity_interval",
        "low": low,
        "high": high,
        "half_width": 0.5 * (high - low),
        "relative_half_width": 0.5 * (high - low) / max(abs(aqueous_value), 1e-300),
        "ladder": [
            {"level": f"analyte contact-axis shift {shift:+.2f} A", "value": result}
            for shift, result in zip((-0.10, 0.0, 0.10), ladder)
        ],
        "basis": (
            "Implicit-water GFN2-xTB frozen-fragment interaction after aqueous geometry "
            "refinement, perturbed by +-0.10 A along the contact axis. The spread is "
            "pose sensitivity, not statistical or numerical uncertainty."
        ),
    }

    refined_content = content_with_positions(content, atoms.positions)
    refined_content["geometry_provenance"] = {
        "producer": "GFN2-xTB ALPB water BFGS",
        "source_content_sha256": source["content_sha256"],
        "optimizer_steps": optimizer.nsteps,
        "force_threshold_eV_per_A": fmax_target,
        "achieved_fmax_eV_per_A": force_max,
    }
    artifact = make_artifact(
        GEOMETRY_KIND, refined_content, role="xtb_water_relaxed_complex_geometry"
    )
    minimum_distance = minimum_interfragment_distance(refined_content, atoms.positions)
    gates = [
        gate(
            "xtb_water_relaxation_reached_force_threshold", "numerical",
            force_max <= 1.05 * fmax_target,
            f"steps={optimizer.nsteps}/{max_steps}, fmax={force_max:.6f} eV/A against "
            f"target {fmax_target:.6f} eV/A",
        ),
        gate(
            "aqueous_pose_has_no_interfragment_atomic_collapse", "physical",
            minimum_distance >= 0.75,
            f"minimum interfragment distance {minimum_distance:.6f} A",
        ),
        gate(
            "aqueous_interaction_is_finite_and_bounded", "physical",
            math.isfinite(aqueous_value) and -10.0 < aqueous_value < 5.0,
            f"ALPB-water interaction {aqueous_value:.6f} eV",
        ),
        gate(
            "solvent_screening_is_resolved", "physical",
            math.isfinite(gas_value) and math.isfinite(aqueous_value),
            f"same-geometry GFN2-xTB gas {gas_value:.6f} eV and ALPB-water "
            f"{aqueous_value:.6f} eV; their difference is a modelled solvation effect, "
            "not an experimental hydration free energy",
        ),
    ]
    emit({
        "ok": True,
        "engine_version": "xtb GFN2-xTB with ALPB water",
        "observable": {
            "name": "aqueous_frozen_fragment_interaction_energy_eV",
            "value": aqueous_value,
            "unit": "eV",
            "uncertainty": uncertainty,
        },
        "artifacts": [artifact],
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "gas_phase_frozen_fragment_interaction_energy_eV", "value": gas_value, "unit": "eV"},
                {"name": "aqueous_pose_sensitivity_half_width_eV", "value": 0.5 * (high - low), "unit": "eV"},
                {"name": "aqueous_complex_total_energy_eV", "value": aqueous_complex, "unit": "eV"},
                {"name": "gas_complex_total_energy_eV", "value": gas_complex, "unit": "eV"},
                {"name": "achieved_fmax_eV_per_A", "value": force_max, "unit": "eV/A"},
                {"name": "minimum_interfragment_distance_A", "value": minimum_distance, "unit": "A"},
            ],
            "candidate": content["construction"],
            "source_artifact_sha256": source["content_sha256"],
            "solver": "GFN2-xTB with ALPB implicit water",
        },
    })


if __name__ == "__main__":
    guard_main(body)
