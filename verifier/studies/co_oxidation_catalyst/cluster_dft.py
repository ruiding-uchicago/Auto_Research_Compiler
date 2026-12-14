#!/usr/bin/env python3
"""PySCF PBE frozen-height M4 cluster checks for selected surface candidates.

The finite cluster is deliberately not promoted to a periodic (111) calibration.
It checks whether a small, independently solved local motif gives a chemically
bound state and whether a far-separated negative control returns toward zero.
"""

from __future__ import annotations

import argparse
import math
import os
from pathlib import Path
from typing import Iterable

os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")

from pyscf import dft, gto, lib, scf  # noqa: E402

from config import CLUSTER_DFT, ROOT
from io_utils import canonical_sha256, read_json, write_json


HARTREE_TO_EV = 27.211386245988


class SCFConvergenceError(RuntimeError):
    def __init__(self, label: str, attempts: list[dict]) -> None:
        self.label = label
        self.attempts = attempts
        super().__init__(f"no converged PySCF state for {label}: {attempts}")


def cluster_geometry(symbol: str, lattice_constant_angstrom: float) -> list[tuple[str, tuple[float, float, float]]]:
    nearest = lattice_constant_angstrom / math.sqrt(2.0)
    return [
        (symbol, (0.0, nearest / math.sqrt(3.0), 0.0)),
        (symbol, (-0.5 * nearest, -nearest / (2.0 * math.sqrt(3.0)), 0.0)),
        (symbol, (0.5 * nearest, -nearest / (2.0 * math.sqrt(3.0)), 0.0)),
        (symbol, (0.0, 0.0, -math.sqrt(2.0 / 3.0) * nearest)),
    ]


def adsorbate_geometry(
    cluster: list[tuple[str, tuple[float, float, float]]],
    adsorbate: str,
    height_angstrom: float,
) -> list[tuple[str, tuple[float, float, float]]]:
    if adsorbate == "CO":
        x, y, z = cluster[0][1]
        return cluster + [
            ("C", (x, y, z + height_angstrom)),
            ("O", (x, y, z + height_angstrom + 1.14)),
        ]
    if adsorbate == "O":
        return cluster + [("O", (0.0, 0.0, height_angstrom))]
    raise ValueError(f"unknown adsorbate {adsorbate}")


def gas_geometry(adsorbate: str) -> tuple[list[tuple[str, tuple[float, float, float]]], list[int]]:
    if adsorbate == "CO":
        return [("C", (0.0, 0.0, 0.0)), ("O", (0.0, 0.0, 1.128))], [0]
    if adsorbate == "O":
        return [("O", (0.0, 0.0, 0.0)), ("O", (0.0, 0.0, 1.208))], [2]
    raise ValueError(f"unknown adsorbate {adsorbate}")


def _ecp_for_atoms(
    atoms: Iterable[tuple[str, tuple[float, float, float]]], basis: str
) -> dict[str, str]:
    output = {}
    for symbol in sorted({atom[0] for atom in atoms}):
        if gto.basis.load_ecp(basis, symbol):
            output[symbol] = basis
    return output


def single_point(
    label: str,
    atoms: list[tuple[str, tuple[float, float, float]]],
    spin_candidates: Iterable[int],
) -> dict:
    attempts = []
    basis = str(CLUSTER_DFT["basis"])

    def run_attempt(spin: int, strategy: str) -> dict | None:
        molecule = gto.M(
            atom=atoms,
            basis=basis,
            ecp=_ecp_for_atoms(atoms, basis),
            charge=0,
            spin=int(spin),
            unit="Angstrom",
            verbose=0,
        )
        if (molecule.nelectron - int(spin)) % 2:
            return None
        mean_field = dft.RKS(molecule) if spin == 0 else dft.UKS(molecule)
        mean_field.xc = str(CLUSTER_DFT["functional"])
        mean_field.grids.level = int(CLUSTER_DFT["grid_level"])
        mean_field.conv_tol = float(CLUSTER_DFT["conv_tol"])
        mean_field.max_cycle = int(CLUSTER_DFT["max_cycle"])
        mean_field.chkfile = None
        mean_field = mean_field.density_fit()
        if strategy == "fermi_smearing_fallback":
            mean_field.level_shift = float(
                CLUSTER_DFT["fallback_level_shift_hartree"]
            )
            mean_field = scf.addons.smearing_(
                mean_field,
                sigma=float(CLUSTER_DFT["fallback_smearing_sigma_hartree"]),
                method="fermi",
            )
        kernel_energy = float(mean_field.kernel())
        extrapolated = getattr(mean_field, "e_zero", None)
        energy = (
            float(extrapolated)
            if strategy == "fermi_smearing_fallback" and extrapolated is not None
            else kernel_energy
        )
        return {
            "spin_2S": int(spin),
            "strategy": strategy,
            "energy_hartree": energy,
            "kernel_energy_hartree": kernel_energy,
            "converged": bool(mean_field.converged),
            "electron_count": int(molecule.nelectron),
            "smearing_sigma_hartree": (
                float(CLUSTER_DFT["fallback_smearing_sigma_hartree"])
                if strategy == "fermi_smearing_fallback"
                else 0.0
            ),
        }

    spins = [int(spin) for spin in spin_candidates]
    for spin in spins:
        attempt = run_attempt(spin, "plain_SCF")
        if attempt is not None:
            attempts.append(attempt)
    converged = [item for item in attempts if item["converged"]]
    if not converged:
        for spin in spins:
            attempt = run_attempt(spin, "fermi_smearing_fallback")
            if attempt is not None:
                attempts.append(attempt)
        converged = [item for item in attempts if item["converged"]]
    if not converged:
        raise SCFConvergenceError(label, attempts)
    selected = min(converged, key=lambda item: item["energy_hartree"])
    return {
        "label": label,
        "atoms": [
            {"element": symbol, "xyz_angstrom": list(coordinates)}
            for symbol, coordinates in atoms
        ],
        "attempts": attempts,
        "selected": selected,
    }


def _run_candidate(
    candidate: dict,
    lattice_constant_angstrom: float,
    output_path: Path,
    *,
    reuse: bool,
    scope: str = "M4",
) -> dict:
    if reuse and output_path.exists():
        return read_json(output_path)
    lib.num_threads(max(1, min(4, os.cpu_count() or 1)))
    if scope == "M4":
        cluster = cluster_geometry(candidate["symbol"], lattice_constant_angstrom)
        spin_candidates = CLUSTER_DFT["spin_candidates"]
        model = "frozen fcc-local M4 tetrahedral cluster with adsorbate height scan"
    elif scope == "M1":
        cluster = [(candidate["symbol"], (0.0, 0.0, 0.0))]
        spin_candidates = [0, 2, 4]
        model = "single metal atom M1 with adsorbate height scan"
    else:
        raise ValueError(f"unknown cluster scope {scope}")
    effective_method = dict(CLUSTER_DFT)
    effective_method["effective_cluster_size"] = len(cluster)
    effective_method["effective_spin_candidates"] = list(spin_candidates)
    calculations = {
        "clean_cluster": single_point("clean_cluster", cluster, spin_candidates)
    }
    write_json(output_path, {"status": "running", "calculations": calculations})
    adsorption = {}
    for adsorbate in ("CO", "O"):
        gas_atoms, gas_spins = gas_geometry(adsorbate)
        gas = single_point(f"gas_{adsorbate}", gas_atoms, gas_spins)
        calculations[f"gas_{adsorbate}"] = gas
        if adsorbate == "O":
            free_fragment = single_point(
                "gas_O_atom", [("O", (0.0, 0.0, 0.0))], [2]
            )
            calculations["gas_O_atom"] = free_fragment
        else:
            free_fragment = gas
        scan = []
        for height in CLUSTER_DFT["height_scan_angstrom"]:
            point = single_point(
                f"{adsorbate}_height_{height:.2f}",
                adsorbate_geometry(cluster, adsorbate, float(height)),
                spin_candidates,
            )
            point["height_angstrom"] = float(height)
            scan.append(point)
            calculations[point["label"]] = point
            write_json(output_path, {"status": "running", "calculations": calculations})
        far = single_point(
            f"{adsorbate}_far_control",
            adsorbate_geometry(cluster, adsorbate, float(CLUSTER_DFT["far_height_angstrom"])),
            spin_candidates,
        )
        calculations[far["label"]] = far
        cluster_energy = calculations["clean_cluster"]["selected"]["energy_hartree"]
        gas_factor = 1.0 if adsorbate == "CO" else 0.5
        gas_energy = gas["selected"]["energy_hartree"] * gas_factor
        free_fragment_energy = free_fragment["selected"]["energy_hartree"]
        scan_energies = [
            (
                point["selected"]["energy_hartree"] - cluster_energy - gas_energy
            )
            * HARTREE_TO_EV
            for point in scan
        ]
        far_interaction = (
            far["selected"]["energy_hartree"]
            - cluster_energy
            - free_fragment_energy
        ) * HARTREE_TO_EV
        minimum_index = int(min(range(len(scan_energies)), key=scan_energies.__getitem__))
        adsorption[adsorbate] = {
            "height_scan_angstrom": [point["height_angstrom"] for point in scan],
            "uncorrected_adsorption_energy_eV": scan_energies,
            "minimum_height_angstrom": scan[minimum_index]["height_angstrom"],
            "minimum_uncorrected_adsorption_energy_eV": scan_energies[minimum_index],
            "far_separation_control_eV": far_interaction,
            "far_control_passed": abs(far_interaction) < 0.25,
            "reference": "CO molecule" if adsorbate == "CO" else "0.5 O2 molecule",
            "far_control_reference": "same isolated adsorbate fragment",
        }
    result = {
        "schema": "catalysis_v2.pyscf_cluster_check.v1",
        "status": "completed",
        "scope": scope,
        "candidate": candidate,
        "lattice_constant_angstrom": float(lattice_constant_angstrom),
        "method": effective_method,
        "model": model,
        "calculations": calculations,
        "adsorption": adsorption,
        "gates": {
            "all_scf_converged": all(
                calculation["selected"]["converged"]
                for calculation in calculations.values()
            ),
            "far_controls_near_zero": all(
                item["far_control_passed"] for item in adsorption.values()
            ),
            "periodic_surface_equivalence": False,
        },
        "bridge_decision": "reject_cluster_as_quantitative_periodic_slab_calibration",
        "limitations": [
            f"{scope} has discrete molecular orbitals, edges on every atom, and no periodic metal band.",
            "Metal atoms are frozen and only four adsorption heights are sampled.",
            "No counterpoise correction, vibrational correction, coverage, or transition state.",
            "The calculation is an independent local consistency check, not a slab replacement.",
        ],
    }
    result["canonical_result_sha256"] = canonical_sha256(result)
    write_json(output_path, result)
    return result


def run_candidate(
    candidate: dict,
    lattice_constant_angstrom: float,
    output_path: Path,
    *,
    reuse: bool,
) -> dict:
    if reuse and output_path.exists():
        existing = read_json(output_path)
        if existing.get("status") in {"completed", "failed"}:
            if existing.get("status") == "failed" and existing.get("scope") is None:
                existing["scope"] = "M4"
                existing.pop("canonical_result_sha256", None)
                existing["canonical_result_sha256"] = canonical_sha256(existing)
                write_json(output_path, existing)
            return existing
    try:
        return _run_candidate(
            candidate,
            lattice_constant_angstrom,
            output_path,
            reuse=False,
            scope="M4",
        )
    except Exception as error:
        partial = read_json(output_path) if output_path.exists() else {}
        result = {
            "schema": "catalysis_v2.pyscf_cluster_check.v1",
            "status": "failed",
            "scope": "M4",
            "candidate": candidate,
            "lattice_constant_angstrom": float(lattice_constant_angstrom),
            "method": CLUSTER_DFT,
            "model": "frozen fcc-local M4 tetrahedral cluster with adsorbate height scan",
            "calculations": partial.get("calculations", {}),
            "adsorption": {},
            "error": {
                "type": type(error).__name__,
                "message": str(error),
                "failed_label": getattr(error, "label", None),
                "attempts": getattr(error, "attempts", None),
            },
            "gates": {
                "all_scf_converged": False,
                "far_controls_near_zero": False,
                "periodic_surface_equivalence": False,
            },
            "bridge_decision": "reject_cluster_as_quantitative_periodic_slab_calibration",
            "limitations": [
                "The M4 clean-cluster SCF did not converge, so no near/far energy difference was formed.",
                "Unconverged energies supply no periodic-slab calibration or delta correction.",
            ],
        }
        result["canonical_result_sha256"] = canonical_sha256(result)
        write_json(output_path, result)
        return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate-json", required=True)
    parser.add_argument("--lattice-constant-angstrom", required=True, type=float)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--reuse", action="store_true")
    args = parser.parse_args()
    import json

    candidate = json.loads(args.candidate_json)
    run_candidate(
        candidate,
        args.lattice_constant_angstrom,
        args.output,
        reuse=args.reuse,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
