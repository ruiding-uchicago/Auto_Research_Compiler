#!/usr/bin/env python3
"""UMA/OMol pre-relaxation and gas-phase interaction energy for PFAS receptor poses."""

from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from _complex_library import (  # noqa: E402
    atoms_from_content,
    build_complex_content,
    content_with_positions,
    fragment_atoms,
    minimum_interfragment_distance,
)
from _wire import emit, gate, guard_main, read_params  # noqa: E402
from artifacts import GEOMETRY_KIND, make_artifact  # noqa: E402


def body() -> None:
    os.environ.setdefault("TORCHDYNAMO_DISABLE", "1")
    os.environ.setdefault("PYTHONHASHSEED", "0")
    os.environ.setdefault("MPLCONFIGDIR", "/tmp/physroute-matplotlib")
    p = read_params()

    import numpy as np
    from ase.optimize import BFGS
    from fairchem.core import FAIRChemCalculator, pretrained_mlip

    receptor_code = int(round(p["receptor_code"]))
    analyte_code = int(round(p["analyte_code"]))
    pose_code = int(round(p["pose_code"]))
    fmax_target = float(p["fmax_eV_per_A"])
    max_steps = int(round(p["max_steps"]))
    content = build_complex_content(receptor_code, analyte_code, pose_code)
    atoms = atoms_from_content(content)

    predictor = pretrained_mlip.get_predict_unit("uma-s-1p1", device="cpu")
    calculator = FAIRChemCalculator(predictor, task_name="omol")
    atoms.info.update({
        "charge": content["total_charge"], "spin": content["spin_multiplicity"],
    })
    atoms.calc = calculator
    optimizer = BFGS(atoms, logfile=None)
    optimizer.run(fmax=fmax_target, steps=max_steps)
    force_max = float(np.linalg.norm(atoms.get_forces(), axis=1).max())

    def energy(candidate, charge, spin):
        candidate.info.update({"charge": charge, "spin": spin})
        candidate.calc = calculator
        return float(candidate.get_potential_energy())

    e_complex = energy(atoms, content["total_charge"], content["spin_multiplicity"])
    fragments = []
    fragment_energies = []
    for index, fragment in enumerate(content["fragments"]):
        candidate = fragment_atoms(content, atoms, index)
        fragments.append(candidate)
        fragment_energies.append(
            energy(candidate, fragment["charge"], fragment["spin_multiplicity"])
        )
    value = e_complex - sum(fragment_energies)

    # Translate only the analyte along the contact axis. This is a local geometry
    # sensitivity, not a numerical-convergence interval.
    contact_a, contact_b = content["contact_atom_indices"]
    direction = atoms.positions[contact_b] - atoms.positions[contact_a]
    direction /= np.linalg.norm(direction)
    second = content["fragments"][1]["atom_indices"]
    ladder = []
    for shift in (-0.10, 0.0, 0.10):
        shifted = atoms.copy()
        shifted.positions[second] += shift * direction
        e_shifted = energy(
            shifted, content["total_charge"], content["spin_multiplicity"]
        )
        ladder.append(e_shifted - sum(fragment_energies))
    low, high = min(ladder), max(ladder)
    uncertainty = {
        "kind": "sensitivity_interval",
        "low": low,
        "high": high,
        "half_width": 0.5 * (high - low),
        "relative_half_width": 0.5 * (high - low) / max(abs(value), 1e-300),
        "ladder": [
            {"level": f"analyte contact-axis shift {shift:+.2f} A", "value": result}
            for shift, result in zip((-0.10, 0.0, 0.10), ladder)
        ],
        "basis": (
            "Frozen-fragment interaction energy after UMA relaxation, with the analyte "
            "translated by -0.10, 0 and +0.10 A along the donor-acceptor axis. This is "
            "pose sensitivity, not a confidence interval or discretization error."
        ),
    }

    relaxed_content = content_with_positions(content, atoms.positions)
    relaxed_content["geometry_provenance"] = {
        "producer": "UMA-S-1p1 omol CPU BFGS",
        "optimizer_steps": optimizer.nsteps,
        "force_threshold_eV_per_A": fmax_target,
        "achieved_fmax_eV_per_A": force_max,
    }
    artifact = make_artifact(
        GEOMETRY_KIND, relaxed_content, role="uma_relaxed_complex_geometry"
    )
    minimum_distance = minimum_interfragment_distance(relaxed_content, atoms.positions)
    gates = [
        gate(
            "uma_relaxation_reached_force_threshold", "numerical",
            force_max <= 1.05 * fmax_target,
            f"steps={optimizer.nsteps}/{max_steps}, fmax={force_max:.6f} eV/A against "
            f"target {fmax_target:.6f} eV/A",
        ),
        gate(
            "relaxed_pose_has_no_interfragment_atomic_collapse", "physical",
            minimum_distance >= 0.75,
            f"minimum interfragment distance {minimum_distance:.6f} A",
        ),
        gate(
            "interaction_energy_is_finite_and_bounded", "physical",
            math.isfinite(value) and -20.0 < value < 5.0,
            f"gas-phase frozen-fragment interaction {value:.6f} eV",
        ),
        gate(
            "local_pose_sensitivity_is_finite", "numerical",
            all(math.isfinite(result) for result in ladder),
            f"+-0.10 A ladder: {[round(result, 6) for result in ladder]} eV",
        ),
    ]
    emit({
        "ok": True,
        "engine_version": "fairchem UMA-S-1p1 (omol task, CPU)",
        "observable": {
            "name": "gas_phase_frozen_fragment_interaction_energy_eV",
            "value": value,
            "unit": "eV",
            "uncertainty": uncertainty,
        },
        "artifacts": [artifact],
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "complex_total_energy_eV", "value": e_complex, "unit": "eV"},
                {"name": "receptor_frozen_energy_eV", "value": fragment_energies[0], "unit": "eV"},
                {"name": "analyte_frozen_energy_eV", "value": fragment_energies[1], "unit": "eV"},
                {"name": "achieved_fmax_eV_per_A", "value": force_max, "unit": "eV/A"},
                {"name": "minimum_interfragment_distance_A", "value": minimum_distance, "unit": "A"},
            ],
            "candidate": content["construction"],
            "solver": "UMA-S-1p1 omol machine-learned potential on Apple CPU",
        },
    })


if __name__ == "__main__":
    guard_main(body)
