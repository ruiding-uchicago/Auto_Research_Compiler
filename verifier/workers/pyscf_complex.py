#!/usr/bin/env python3
"""Frozen-geometry counterpoise DFT validation of an xTB-refined complex."""

from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from _wire import emit, gate, guard_main, read_params, refinement_uncertainty  # noqa: E402
from artifacts import artifact_by_role  # noqa: E402


FUNCTIONALS = {0: "hf", 1: "pbe", 2: "pbe0"}
BASES = {
    0: "sto-3g",
    1: "def2-svp",
    2: "def2-svpd",
    3: "def2-tzvpd",
}
HARTREE_EV = 27.211386245988


def body() -> None:
    p = read_params()
    artifacts = p.pop("__artifacts__", [])
    source = artifact_by_role(artifacts, "xtb_water_relaxed_complex_geometry")
    content = source["content"]

    from pyscf import dft, gto, scf

    functional = FUNCTIONALS[int(round(p["functional_code"]))]
    finest_basis_code = int(round(p["basis_code"]))
    grid_level = int(round(p["grid_level"]))
    basis_codes = {
        0: [0],
        1: [0, 1],
        2: [1, 2],
        3: [2, 3],
    }[finest_basis_code]
    symbols = content["symbols"]
    positions = content["positions_A"]
    all_indices = set(range(len(symbols)))

    def atom_spec(real_indices):
        return [
            ((symbol if index in real_indices else f"ghost-{symbol}"), position)
            for index, (symbol, position) in enumerate(zip(symbols, positions))
        ]

    def energy(real_indices, charge, spin_multiplicity, basis):
        mol = gto.M(
            atom=atom_spec(set(real_indices)), basis=basis, charge=int(charge),
            spin=int(spin_multiplicity) - 1, unit="Angstrom", verbose=0,
            max_memory=16000,
        )
        if functional == "hf":
            mean_field = scf.RHF(mol) if mol.spin == 0 else scf.UHF(mol)
        else:
            mean_field = dft.RKS(mol) if mol.spin == 0 else dft.UKS(mol)
            mean_field.xc = functional
            mean_field.grids.level = grid_level
        mean_field = mean_field.density_fit()
        mean_field.conv_tol = 1e-7
        mean_field.max_cycle = 150
        value = mean_field.kernel()
        converged = bool(mean_field.converged)
        if not mean_field.converged:
            newton = mean_field.newton()
            value = newton.kernel()
            converged = bool(newton.converged)
        return float(value), converged

    ladder = []
    convergence = []
    decomposition = []
    for basis_code in basis_codes:
        basis = BASES[basis_code]
        e_complex, c_complex = energy(
            all_indices, content["total_charge"], content["spin_multiplicity"], basis
        )
        fragment_energies = []
        fragment_convergence = []
        for fragment in content["fragments"]:
            energy_value, converged = energy(
                fragment["atom_indices"], fragment["charge"],
                fragment["spin_multiplicity"], basis,
            )
            fragment_energies.append(energy_value)
            fragment_convergence.append(converged)
        interaction = (e_complex - sum(fragment_energies)) * HARTREE_EV
        ladder.append(interaction)
        convergence.append(c_complex and all(fragment_convergence))
        decomposition.append({
            "basis": basis,
            "complex_energy_Ha": e_complex,
            "fragment_energies_Ha": fragment_energies,
            "interaction_eV": interaction,
            "converged": convergence[-1],
        })

    value = ladder[-1]
    if len(ladder) == 1:
        uncertainty = {
            "kind": "not_established",
            "basis": "Only STO-3G was requested; no basis refinement was performed.",
        }
    else:
        uncertainty = refinement_uncertainty(
            ladder, [BASES[code] for code in basis_codes],
            "counterpoise-corrected gas-phase interaction energy",
        )
    basis_shift = ladder[-1] - ladder[0] if len(ladder) > 1 else 0.0
    gates = [
        gate(
            "all_counterpoise_scf_calculations_converged", "numerical",
            all(convergence), f"convergence by basis: {convergence}",
        ),
        gate(
            "counterpoise_interaction_is_finite_and_bounded", "physical",
            math.isfinite(value) and -20.0 < value < 5.0,
            f"{functional}/{BASES[finest_basis_code]} CP interaction {value:.6f} eV",
        ),
        gate(
            "basis_refinement_is_stable_enough_for_delta_correction", "numerical",
            len(ladder) == 1 or abs(basis_shift) <= max(0.25, 0.20 * abs(value)),
            f"basis ladder {ladder} eV; shift {basis_shift:+.6f} eV. This validates a "
            "gas-phase electronic delta only; it does not supply solvation or entropy.",
        ),
    ]
    emit({
        "ok": True,
        "engine_version": f"pyscf {__import__('pyscf').__version__}",
        "observable": {
            "name": "gas_phase_counterpoise_interaction_energy_eV",
            "value": value,
            "unit": "eV",
            "uncertainty": uncertainty,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "basis_set_shift_eV", "value": basis_shift, "unit": "eV"},
                {"name": "basis_refinement_half_width_eV", "value": 0.5 * abs(basis_shift), "unit": "eV"},
                {"name": "small_basis_counterpoise_interaction_eV", "value": ladder[0], "unit": "eV"},
            ],
            "candidate": content["construction"],
            "source_artifact_sha256": source["content_sha256"],
            "method": functional,
            "basis_ladder": decomposition,
            "solver": "PySCF density-fitted SCF with Boys-Bernardi counterpoise",
        },
    })


if __name__ == "__main__":
    guard_main(body)
