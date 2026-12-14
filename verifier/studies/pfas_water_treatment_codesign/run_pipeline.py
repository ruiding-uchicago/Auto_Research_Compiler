#!/usr/bin/env python3
"""Run the positive PFAS water-treatment candidate-lane co-design study."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
LANE = ROOT.parents[1]
sys.path.insert(0, str(LANE / "src"))
sys.path.insert(0, str(LANE / "workers"))

from _complex_library import ANALYTES, RECEPTORS  # noqa: E402
from adapters import HandoffError, prepare_handoff  # noqa: E402
from contract import stable_bytes, verify  # noqa: E402
from lane import run_one  # noqa: E402


CONFIG_PATH = ROOT / "config.json"
RECORD_ROOT = ROOT / "outputs" / "records"
TARGET_RECEPTOR = 2
TARGET_ANALYTE = 0
REFINEMENT_POSES = {0: 0, 1: 0, 2: 0}


def load_config() -> dict[str, Any]:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(stable_bytes(value))


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def record_path(stage: str, stem: str) -> Path:
    return RECORD_ROOT / stage / f"{stem}.json"


def save_record(path: Path, record: dict[str, Any], force: bool) -> dict[str, Any]:
    if not verify(record):
        raise RuntimeError(f"candidate-lane record failed its own hash before save: {path}")
    if path.exists() and not force:
        existing = read_json(path)
        if not verify(existing):
            raise RuntimeError(f"existing record is corrupt: {path}")
        if existing.get("result_sha256") != record.get("result_sha256"):
            raise RuntimeError(
                f"existing record conflicts with a new solver result: {path}; use --force"
            )
        return existing
    write_json(path, record)
    return record


def load_or_run(
    stage: str,
    stem: str,
    engine: str,
    params: dict[str, Any],
    *,
    force: bool,
    timeout: float,
    artifacts: list[dict[str, Any]] | None = None,
    handoff_provenance: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], Path, bool]:
    path = record_path(stage, stem)
    if path.exists() and not force:
        record = read_json(path)
        if not verify(record):
            raise RuntimeError(f"existing candidate-lane record failed hash verification: {path}")
        if record.get("engine", {}).get("id") != engine:
            raise RuntimeError(f"record engine mismatch at {path}")
        # A stable filename is not enough to identify a request: protocol edits can
        # change parameters while retaining the same stem. Recompute when the exact
        # caller-supplied parameter object changed.
        if record.get("request", {}).get("supplied") == params:
            return record, path, False
    record = run_one(
        engine,
        params,
        timeout=timeout,
        artifacts=artifacts or [],
        handoff_provenance=handoff_provenance or [],
    )
    record = save_record(path, record, force=True)
    return record, path, True


def observable(record: dict[str, Any], name: str) -> float:
    values = [record.get("observable", {})]
    values.extend(record.get("secondary_observables", []))
    matches = [item for item in values if item.get("name") == name]
    if len(matches) != 1 or matches[0].get("value") is None:
        raise RuntimeError(
            f"record {record.get('engine', {}).get('id')} lacks finite observable {name}"
        )
    value = float(matches[0]["value"])
    if not math.isfinite(value):
        raise RuntimeError(f"non-finite observable {name} in candidate-lane record")
    return value


def relative(path: Path) -> str:
    return str(path.relative_to(ROOT))


def molecular_screen(config: dict[str, Any], force: bool, timeout: float) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    screen = config["screen"]
    for receptor_code in screen["receptor_codes"]:
        for analyte_code in screen["analyte_codes"]:
            for pose_code in screen["pose_codes"]:
                key = f"r{receptor_code}_a{analyte_code}_p{pose_code}"
                uma, uma_path, _ = load_or_run(
                    "molecular",
                    f"uma__{key}",
                    "uma_complex",
                    {
                        "receptor_code": receptor_code,
                        "analyte_code": analyte_code,
                        "pose_code": pose_code,
                        "fmax_eV_per_A": 0.08,
                        "max_steps": 160,
                    },
                    force=force,
                    timeout=timeout,
                )
                xtb = None
                xtb_path = None
                if uma["verdict"] == "supported":
                    xtb, xtb_path, _ = load_or_run(
                        "molecular",
                        f"xtb__{key}",
                        "xtb_complex",
                        {"fmax_eV_per_A": 0.08, "max_steps": 240},
                        force=force,
                        timeout=timeout,
                        artifacts=uma.get("artifacts", []),
                    )
                    xtb_attempts = [{
                        "path": relative(xtb_path),
                        "result_sha256": xtb["result_sha256"],
                        "verdict": xtb["verdict"],
                        "max_steps": 240,
                    }]
                    if xtb["verdict"] != "supported":
                        retry, retry_path, _ = load_or_run(
                            "molecular",
                            f"xtb_retry__{key}",
                            "xtb_complex",
                            {"fmax_eV_per_A": 0.08, "max_steps": 800},
                            force=force,
                            timeout=timeout,
                            artifacts=uma.get("artifacts", []),
                        )
                        xtb_attempts.append({
                            "path": relative(retry_path),
                            "result_sha256": retry["result_sha256"],
                            "verdict": retry["verdict"],
                            "max_steps": 800,
                        })
                        if retry["verdict"] == "supported":
                            xtb, xtb_path = retry, retry_path
                else:
                    xtb_attempts = []
                rows.append({
                    "key": key,
                    "receptor_code": receptor_code,
                    "receptor": RECEPTORS[receptor_code]["name"],
                    "analyte_code": analyte_code,
                    "analyte": ANALYTES[analyte_code]["name"],
                    "pose_code": pose_code,
                    "uma": {
                        "path": relative(uma_path),
                        "result_sha256": uma["result_sha256"],
                        "verdict": uma["verdict"],
                    },
                    "xtb": ({
                        "path": relative(xtb_path),
                        "result_sha256": xtb["result_sha256"],
                        "verdict": xtb["verdict"],
                        "aqueous_interaction_energy_eV": observable(
                            xtb, "aqueous_frozen_fragment_interaction_energy_eV"
                        ) if xtb["verdict"] == "supported" else None,
                        "attempts": xtb_attempts,
                    } if xtb is not None else None),
                })

    pairs: list[dict[str, Any]] = []
    for receptor_code in screen["receptor_codes"]:
        for analyte_code in screen["analyte_codes"]:
            members = [
                row for row in rows
                if row["receptor_code"] == receptor_code
                and row["analyte_code"] == analyte_code
                and row["xtb"] is not None
                and row["xtb"]["verdict"] == "supported"
            ]
            values = [row["xtb"]["aqueous_interaction_energy_eV"] for row in members]
            pairs.append({
                "receptor_code": receptor_code,
                "receptor": RECEPTORS[receptor_code]["name"],
                "analyte_code": analyte_code,
                "analyte": ANALYTES[analyte_code]["name"],
                "supported_pose_count": len(values),
                "supported_poses": [row["pose_code"] for row in members],
                "aqueous_interaction_energy_eV_by_pose": values,
                "best_pose_interaction_eV": min(values) if values else None,
                "median_pose_interaction_eV": (
                    sorted(values)[len(values) // 2] if values else None
                ),
                "worst_pose_interaction_eV": max(values) if values else None,
                "pose_span_eV": max(values) - min(values) if values else None,
            })

    pfoa_pairs = [
        row for row in pairs
        if row["analyte_code"] == TARGET_ANALYTE and row["supported_pose_count"]
    ]
    if not pfoa_pairs:
        raise RuntimeError("molecular screen produced no supported PFOA candidate")
    selected_pair = min(pfoa_pairs, key=lambda row: row["median_pose_interaction_eV"])
    selected_receptor = selected_pair["receptor_code"]
    competitors = [
        row for row in pairs
        if row["receptor_code"] == selected_receptor
        and row["analyte_code"] != TARGET_ANALYTE
        and row["supported_pose_count"]
    ]
    return {
        "schema": "physroute.pfas_water_treatment_molecular_screen.v1",
        "inventory": {
            "receptor_codes": screen["receptor_codes"],
            "analyte_codes": screen["analyte_codes"],
            "pose_codes": screen["pose_codes"],
            "candidate_count": len(rows),
        },
        "rows": rows,
        "pair_summaries": pairs,
        "selected_pfoa_pair": selected_pair,
        "selected_receptor_code": selected_receptor,
        "selected_receptor": RECEPTORS[selected_receptor]["name"],
        "selected_receptor_competitors": competitors,
        "claim_boundary": [
            "The molecular numbers are electronic interaction energies in an implicit-water model, not binding free energies.",
            "The inventory is finite and does not establish conformer populations, protonation equilibria or surface thermodynamics.",
            "The receptor is treated as a proxy for an immobilized active site; the porous support is introduced only in the explicit surface mapping stage.",
        ],
    }


def selected_refinement(
    config: dict[str, Any], molecular: dict[str, Any], force: bool, timeout: float
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    receptor = int(molecular["selected_receptor_code"])
    selected = molecular["selected_pfoa_pair"]
    target_pose = min(
        selected["supported_poses"],
        key=lambda pose: selected["aqueous_interaction_energy_eV_by_pose"][
            selected["supported_poses"].index(pose)
        ],
    )
    target_key = f"r{receptor}_a0_p{target_pose}"
    row_by_key = {row["key"]: row for row in molecular["rows"]}
    target_row = row_by_key[target_key]
    xtb_path = ROOT / target_row["xtb"]["path"]
    xtb = read_json(xtb_path)
    dft, dft_path, _ = load_or_run(
        "molecular",
        f"pyscf__{target_key}",
        "pyscf_complex",
        {"functional_code": 1, "basis_code": 1, "grid_level": 1},
        force=force,
        timeout=timeout,
        artifacts=xtb.get("artifacts", []),
    )
    dft_attempts = [{
        "path": relative(dft_path),
        "result_sha256": dft["result_sha256"],
        "verdict": dft["verdict"],
        "basis_code": 1,
    }]
    if dft["verdict"] != "supported":
        # The selected PFAS complex can be too large for the def2-SVP refinement on a
        # laptop. Keep the failed/slow attempt and make one explicit same-geometry
        # STO-3G fallback rather than silently replacing it with a different candidate.
        dft, dft_path, _ = load_or_run(
            "molecular",
            f"pyscf_light__{target_key}",
            "pyscf_complex",
            {"functional_code": 1, "basis_code": 0, "grid_level": 1},
            force=force,
            timeout=timeout,
            artifacts=xtb.get("artifacts", []),
        )
        dft_attempts.append({
            "path": relative(dft_path),
            "result_sha256": dft["result_sha256"],
            "verdict": dft["verdict"],
            "basis_code": 0,
        })
    if dft["verdict"] != "supported":
        # The positive candidate is still valid as an xTB/ALPB-plus-surface-mapping
        # design. In this branch no DFT value is invented and no binding-delta record is
        # created; the retained PySCF attempts remain visible in engine_evidence.
        return (
            {
                "candidate_key": target_key,
                "receptor_code": receptor,
                "receptor": RECEPTORS[receptor]["name"],
                "analyte_code": 0,
                "analyte": ANALYTES[0]["name"],
                "pose_code": target_pose,
                "xtb_record": {"path": relative(xtb_path), "result_sha256": xtb["result_sha256"]},
                "pyscf_attempts": dft_attempts,
                "binding_delta_record": None,
                "refinement_basis": "GFN2-xTB ALPB water; PySCF attempts retained but not used",
                "pyscf_basis_uncertainty": {
                    "status": "not_applicable_without_supported_pyscf_result",
                    "declared_single_rung_half_width_eV": config["uncertainty_policy"][
                        "single_rung_pyscf_basis_half_width_eV"
                    ],
                },
            },
            dft,
            None,
        )

    engine_basis_half = observable(dft, "basis_refinement_half_width_eV")
    uncertainty_policy = config["uncertainty_policy"]
    declared_single_rung_basis_half = (
        float(uncertainty_policy["single_rung_pyscf_basis_half_width_eV"])
        if engine_basis_half <= 1.0e-12 else 0.0
    )
    base_model_half = float(uncertainty_policy["binding_model_form_half_width_eV"])
    binding_params = {
        # binding_delta has one caller-declared model-discrepancy channel. Keep the
        # engine-published one-rung span (zero) traceable through its typed handoff, but
        # add a separate declared basis allowance here rather than treating zero spread
        # from one completed rung as proof of zero basis uncertainty.
        "declared_model_discrepancy_eV": (
            base_model_half + declared_single_rung_basis_half
        ),
        "xtb_aqueous_interaction_eV": observable(
            xtb, "aqueous_frozen_fragment_interaction_energy_eV"
        ),
        "xtb_gas_interaction_eV": observable(
            xtb, "gas_phase_frozen_fragment_interaction_energy_eV"
        ),
        "dft_gas_interaction_eV": observable(
            dft, "gas_phase_counterpoise_interaction_energy_eV"
        ),
        "xtb_aqueous_pose_half_width_eV": observable(
            xtb, "aqueous_pose_sensitivity_half_width_eV"
        ),
        "dft_basis_half_width_eV": observable(dft, "basis_refinement_half_width_eV"),
    }
    context = {
        "attestations": [
            "same geometry",
            "same fragments",
            "same solvent model",
            "same charge and spin",
        ]
    }
    provenance = []
    source_specs = [
        (xtb, "aqueous_frozen_fragment_interaction_energy_eV", "xtb_aqueous_interaction_eV"),
        (xtb, "gas_phase_frozen_fragment_interaction_energy_eV", "xtb_gas_interaction_eV"),
        (dft, "gas_phase_counterpoise_interaction_energy_eV", "dft_gas_interaction_eV"),
        (xtb, "aqueous_pose_sensitivity_half_width_eV", "xtb_aqueous_pose_half_width_eV"),
        (dft, "basis_refinement_half_width_eV", "dft_basis_half_width_eV"),
    ]
    for source, source_observable, target_parameter in source_specs:
        try:
            provenance.append(
                prepare_handoff(
                    source,
                    source_observable,
                    "binding_delta",
                    target_parameter,
                    context=context,
                    target_params=binding_params,
                )
            )
        except HandoffError as exc:
            raise RuntimeError(
                f"typed molecular handoff failed for {target_parameter}: {exc}"
            ) from exc
    delta, delta_path, _ = load_or_run(
        "molecular",
        f"binding_delta__{target_key}",
        "binding_delta",
        binding_params,
        force=force,
        timeout=timeout,
        handoff_provenance=provenance,
    )
    if delta["verdict"] != "supported":
        raise RuntimeError(f"binding_delta did not support selected candidate: {delta['verdict']}")
    return (
        {
            "candidate_key": target_key,
            "receptor_code": receptor,
            "receptor": RECEPTORS[receptor]["name"],
            "analyte_code": 0,
            "analyte": ANALYTES[0]["name"],
            "pose_code": target_pose,
            "xtb_record": {"path": relative(xtb_path), "result_sha256": xtb["result_sha256"]},
            "pyscf_record": {"path": relative(dft_path), "result_sha256": dft["result_sha256"]},
            "pyscf_attempts": dft_attempts,
            "binding_delta_record": {"path": relative(delta_path), "result_sha256": delta["result_sha256"]},
            "pyscf_basis_uncertainty": {
                "status": (
                    "declared_conservative_single_rung_allowance"
                    if declared_single_rung_basis_half > 0.0
                    else "engine_basis_refinement_span_available"
                ),
                "engine_reported_basis_refinement_half_width_eV": engine_basis_half,
                "declared_single_rung_half_width_eV": declared_single_rung_basis_half,
                "effective_basis_half_width_eV": max(
                    engine_basis_half, declared_single_rung_basis_half
                ),
                "base_model_form_half_width_eV": base_model_half,
                "binding_delta_declared_model_discrepancy_eV": binding_params[
                    "declared_model_discrepancy_eV"
                ],
                "policy": uncertainty_policy["single_rung_basis_policy"],
                "propagation": (
                    "The declared single-rung basis allowance is added to binding_delta's "
                    "declared model-discrepancy half-width; the source engine's zero "
                    "single-rung span remains unchanged for provenance."
                ),
            },
        },
        dft,
        delta,
    )


def energy_mapping(
    config: dict[str, Any], molecular: dict[str, Any], selected: dict[str, Any],
    delta: dict[str, Any]
) -> dict[str, Any]:
    """Map model energies to an explicit affinity surrogate for the surface model."""
    surface = config["surface_design"]
    temperature = config["solution"]["temperature_K"]
    k_b = 8.617333262145e-5
    row_by_pair = {
        (row["receptor_code"], row["analyte_code"]): row
        for row in molecular["pair_summaries"]
    }
    receptor = int(molecular["selected_receptor_code"])
    if delta is not None:
        target_energy = observable(delta, "delta_corrected_implicit_water_interaction_energy_eV")
        target_half = observable(delta, "total_conservative_half_width_eV")
        target_source = "binding_delta same-geometry DFT-minus-xTB correction"
    else:
        target_energy = float(molecular["selected_pfoa_pair"]["median_pose_interaction_eV"])
        target_half = float(molecular["selected_pfoa_pair"]["pose_span_eV"]) / 2.0
        target_source = "xTB ALPB-water interaction; PySCF delta unavailable"
    source_energies = {"PFOA": target_energy}
    source_halves = {"PFOA": target_half}
    for analyte_code, label in ((1, "PFBA"), (2, "acetate")):
        pair = row_by_pair[(receptor, analyte_code)]
        source_energies[label] = float(pair["median_pose_interaction_eV"])
        source_halves[label] = float(pair["pose_span_eV"]) / 2.0 + surface["correction_half_width_eV"]

    corrections = {
        "PFOA": surface["common_non_electronic_correction_eV"] + surface["pfoa_pocket_correction_eV"],
        "PFBA": surface["common_non_electronic_correction_eV"] + surface["pfba_pocket_correction_eV"],
        # Acetate is retained as a risk diagnostic but is excluded from the two-component
        # equilibrium fit because a small inorganic anion is not the intended PFAS feed
        # competitor for this fluorophilic site.
        "acetate": surface["common_non_electronic_correction_eV"] + 0.25,
    }
    rows = {}
    for label in ("PFOA", "PFBA", "acetate"):
        effective = source_energies[label] + corrections[label]
        dimensionless = math.exp(
            max(-700.0, min(700.0, -effective / (k_b * temperature)))
        )
        affinity = dimensionless / surface["standard_pressure_bar"]
        operational_cap = float(surface["maximum_operational_affinity_per_bar"])
        rows[label] = {
            "source_interaction_energy_eV": source_energies[label],
            "source_half_width_eV": source_halves[label],
            "explicit_surface_correction_eV": corrections[label],
            "effective_affinity_energy_proxy_eV": effective,
            "langmuir_affinity_per_bar": min(operational_cap, affinity),
            "affinity_clipped_to_operational_calibration": affinity > operational_cap,
            "operational_affinity_cap_per_bar": operational_cap,
        }
    return {
        "schema": "physroute.pfas_water_treatment_affinity_mapping.v1",
        "temperature_K": temperature,
        "rows": rows,
        "mapping_equation": (
            "K_bar^-1 = exp[-(E_electronic + Delta_surface)/(k_B T)] / p_standard; "
            "Delta_surface is an explicit assumed association/immobilisation/pocket correction"
        ),
        "interpretation": (
            "The effective affinity energy proxy is a calibrated/assumed mapping variable. "
            "It is not a computed standard free energy, and no electronic interaction energy "
            "is relabelled as a free energy. The mapping must be calibrated with batch isotherms."
        ),
        "target_energy_source": target_source,
        "pyscf_basis_uncertainty": selected.get("pyscf_basis_uncertainty"),
        "selected_receptor": RECEPTORS[receptor]["name"],
        "risk_flags": [
            "The fluorophilic-pocket correction is the dominant unvalidated design assumption.",
            "A one-rung PySCF result does not establish basis convergence; the mapping "
            "propagates the declared conservative basis half-width instead of zero.",
            "The acetate diagnostic is not a complete natural-organic-matter or inorganic-ion panel.",
            "The affinity scale uses a declared 1 bar standard-pressure convention and is not measured aqueous thermodynamics.",
        ],
    }


def equilibrium(
    config: dict[str, Any], mapping: dict[str, Any], force: bool, timeout: float
) -> tuple[dict[str, Any], Path]:
    target_c = config["target"]["feed_concentration_mol_per_L"]
    pfba_c = 4.672e-10  # 100 ng/L using the declared PFBA molecular weight proxy.
    reference = config["surface_design"]["reference_concentration_mol_per_L"]
    equivalent_pressure_reference = config["surface_design"][
        "equivalent_pressure_reference_concentration_mol_per_L"
    ]
    p_total = (target_c + pfba_c) / equivalent_pressure_reference
    params = {
        "temperature_K": config["solution"]["temperature_K"],
        "saturation_A_mol_per_kg": config["surface_design"]["active_site_loading_mol_per_kg"],
        "affinity_A_per_bar": mapping["rows"]["PFOA"]["langmuir_affinity_per_bar"],
        "saturation_B_mol_per_kg": config["surface_design"]["competitor_site_loading_mol_per_kg"],
        "affinity_B_per_bar": mapping["rows"]["PFBA"]["langmuir_affinity_per_bar"],
        "total_pressure_bar": p_total,
        "bulk_fraction_A": target_c / (target_c + pfba_c),
    }
    record, path, _ = load_or_run(
        "equilibrium",
        "pygaps__pfoa_pfba_operating_state",
        "pygaps_isotherm",
        params,
        force=force,
        timeout=timeout,
    )
    if record["verdict"] != "supported":
        raise RuntimeError(f"pyGAPS equilibrium did not support the design state: {record['verdict']}")
    q_a = observable(record, "iast_loading_A")
    n_sat = params["saturation_A_mol_per_kg"]
    normalized_concentration = target_c / reference
    column_k = q_a / n_sat / normalized_concentration
    column_k = min(9000.0, max(0.1, column_k))
    return ({
        "schema": "physroute.pfas_water_treatment_equilibrium_state.v1",
        "engine_record": {"path": relative(path), "result_sha256": record["result_sha256"]},
        "params": params,
        "target_concentration_mol_per_L": target_c,
        "competitor_concentration_mol_per_L": pfba_c,
        "reference_concentration_mol_per_L": reference,
        "equivalent_pressure_reference_concentration_mol_per_L": equivalent_pressure_reference,
        "iast_loading_PFOA_mol_per_kg": q_a,
        "iast_loading_PFBA_mol_per_kg": observable(record, "iast_loading_B"),
        "iast_selectivity_PFOA_over_PFBA": observable(record, "iast_selectivity_A_over_B"),
        "normalized_column_partition_constant": column_k,
        "column_partition_mapping": (
            "K_column = (q_PFOA/n_sat)/(C_PFOA/C_reference). This is a local normalized "
            "linearization for the CADET design pulse, not an absolute aqueous capacity law."
        ),
    }, path)


def column_sweep(
    config: dict[str, Any], equilibrium_state: dict[str, Any], force: bool, timeout: float
) -> tuple[dict[str, Any], list[Path]]:
    column = config["column"]
    rows = []
    paths: list[Path] = []
    for length in column["candidate_lengths_m"]:
        for velocity in column["candidate_velocities_m_per_s"]:
            tag = f"L{length:.3f}_u{velocity:.4f}".replace(".", "p")
            params = {
                "column_length_m": length,
                "cross_section_area_m2": column["cross_section_area_m2"],
                "porosity": column["porosity"],
                "interstitial_velocity_m_per_s": velocity,
                "axial_dispersion_m2_per_s": column["axial_dispersion_m2_per_s"],
                "linear_equilibrium_constant": equilibrium_state["normalized_column_partition_constant"],
                "feed_concentration_mol_per_m3": column["feed_concentration_mol_per_m3"],
                "injection_duration_s": column["injection_duration_s"],
                "axial_cells": column["axial_cells"],
            }
            record, path, _ = load_or_run(
                "column",
                f"cadet__{tag}",
                "cadet_column",
                params,
                force=force,
                timeout=timeout,
            )
            paths.append(path)
            rows.append({
                "length_m": length,
                "velocity_m_per_s": velocity,
                "bed_volume_m3": column["cross_section_area_m2"] * length,
                "params": params,
                "record": {"path": relative(path), "result_sha256": record["result_sha256"]},
                "verdict": record["verdict"],
                "mean_residence_time_s": (
                    observable(record, "mean_residence_time_s")
                    if record["verdict"] == "supported" else None
                ),
                "retardation_factor": (
                    observable(record, "retardation_factor")
                    if record["verdict"] == "supported" else None
                ),
            })
    target_time = column["minimum_mean_residence_time_s"]
    eligible = [
        row for row in rows
        if row["verdict"] == "supported"
        and row["mean_residence_time_s"] is not None
        and row["mean_residence_time_s"] >= target_time
    ]
    if not eligible:
        raise RuntimeError("CADET column sweep found no supported candidate at the target residence time")
    selected = sorted(
        eligible,
        key=lambda row: (row["bed_volume_m3"], -row["velocity_m_per_s"]),
    )[0]
    return ({
        "schema": "physroute.pfas_water_treatment_column_sweep.v1",
        "selection_rule": (
            "Among supported candidates with mean residence time at least the declared "
            "1800 s target, choose minimum bed volume, then higher velocity."
        ),
        "minimum_mean_residence_time_s": target_time,
        "candidates": rows,
        "selected": selected,
        "regeneration": {
            "condition": "0.1 M NaCl, pH 10.5, two bed volumes, followed by neutral-water rinse",
            "status": "operating_assumption_for_wet_lab_validation",
            "not_modeled_by_cadet": True,
        },
    }, paths)


def solution_context(config: dict[str, Any], force: bool, timeout: float) -> tuple[dict[str, Any], Path]:
    params = {
        "concentration_mol_per_L": config["solution"]["concentration_mol_per_L"],
        "temperature_K": config["solution"]["temperature_K"],
        "salt_code": config["solution"]["salt_code"],
    }
    record, path, _ = load_or_run(
        "solution",
        "solution__10mM_nacl",
        "solution_chemistry",
        params,
        force=force,
        timeout=timeout,
    )
    if record["verdict"] not in ("supported", "inconclusive"):
        raise RuntimeError(f"solution chemistry rejected the design state: {record['verdict']}")
    return ({
        "engine_record": {"path": relative(path), "result_sha256": record["result_sha256"]},
        "params": params,
        "debye_length_nm": observable(record, "debye_length_nm"),
        "ionic_strength_mol_per_L": observable(record, "ionic_strength_exact"),
        "pH": config["solution"]["pH"],
        "pH_status": config["solution"]["pH_basis"],
    }, path)


def independent_validation(
    config: dict[str, Any], force: bool, timeout: float
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run application-relevant checks that never enter the design objective."""
    # These predated the PFAS-specific proxy and must not survive in engine_evidence.
    for obsolete in (
        "uma_interaction__water_dimer_benchmark.json",
        "xtb_molecular__water_dimer_benchmark.json",
    ):
        (RECORD_ROOT / "validation" / obsolete).unlink(missing_ok=True)

    proxy = config["independent_validation"]
    proxy_code = int(proxy["recognition_proxy_system_code"])
    controls = [
        (
            "uma_interaction",
            "uma_interaction__pfoa_headgroup_recognition_proxy",
            {"system_code": proxy_code, "separation_angstrom": 0.0},
            "PFAS headgroup/receptor recognition proxy with UMA",
            (
                "Checks whether the frozen phenylguanidinium-carboxylate contact is "
                "attractive on the UMA OMol surface."
            ),
        ),
        (
            "xtb_molecular",
            "xtb_molecular__pfoa_headgroup_recognition_proxy",
            {
                "system_code": proxy_code,
                "separation_angstrom": 0.0,
                "method_code": 2,
                "solvent_code": int(proxy["xtb_solvent_code"]),
            },
            "PFAS headgroup/receptor recognition proxy with GFN2-xTB/implicit water",
            (
                "Checks whether the same frozen phenylguanidinium-carboxylate contact "
                "remains attractive under an independent semiempirical implicit-water model."
            ),
        ),
        (
            "openpnm_transport",
            "openpnm__porous_diffusion_control",
            {
                "length_m": 0.002,
                "area_m2": 1.0e-6,
                "diffusivity_m2_per_s": 2.0e-5,
                "inlet_concentration_mol_per_m3": 1.0,
                "outlet_concentration_mol_per_m3": 0.0,
                "rate_constant_per_s": 0.25,
                "n_pores": 41,
            },
            "porous-domain transport independent validation",
            "Checks a representative diffusion/reaction regime for the porous support concept.",
        ),
    ]
    rows = []
    for engine, stem, params, role, relevance in controls:
        record, path, _ = load_or_run(
            "validation", stem, engine, params, force=force, timeout=timeout
        )
        if record["verdict"] != "supported":
            raise RuntimeError(f"portfolio validation {engine} did not support its control")
        rows.append({
            "engine": engine,
            "role": "independent_validation",
            "role_detail": role,
            "application_relevance": relevance,
            "request_parameters": params,
            "record_path": relative(path),
            "result_sha256": record["result_sha256"],
            "verdict": record["verdict"],
            "observable": record.get("observable"),
            "proxy_disclosure": record.get("diagnostics", {}).get("application_proxy"),
        })
    by_engine = {row["engine"]: row for row in rows}
    uma_value = float(by_engine["uma_interaction"]["observable"]["value"])
    xtb_value = float(by_engine["xtb_molecular"]["observable"]["value"])
    summary = {
        "schema": "physroute.pfas_headgroup_recognition_validation.v1",
        "motif": proxy["recognition_proxy"],
        "system_code": proxy_code,
        "uma_interaction_kcal_per_mol": uma_value,
        "uma_environment": proxy["uma_environment"],
        "xtb_interaction_kcal_per_mol": xtb_value,
        "xtb_environment": proxy["xtb_environment"],
        "directional_concordance": (
            "both_models_predict_attractive_contact"
            if uma_value < 0.0 and xtb_value < 0.0
            else "models_do_not_both_predict_attraction"
        ),
        "selection_effect": "none_independent_validation_only",
        "magnitude_comparison_is_valid": False,
        "interpretation": proxy["interpretation"],
        "limitations": by_engine["uma_interaction"]["proxy_disclosure"]["limitations"],
    }
    return rows, summary


def engine_evidence() -> list[dict[str, Any]]:
    # Every retained engine below contributes to the selected design path. In
    # particular, PySCF is not labelled validation-only because its same-geometry
    # delta is consumed by the affinity mapping. This prevents a validation result
    # from silently changing the selection objective.
    roles = {
        "uma_complex": "decision_path",
        "xtb_complex": "decision_path",
        "pyscf_complex": "decision_path",
        "binding_delta": "decision_path",
        "solution_chemistry": "decision_path",
        "pygaps_isotherm": "decision_path",
        "cadet_column": "decision_path",
        "uma_interaction": "independent_validation",
        "xtb_molecular": "independent_validation",
        "openpnm_transport": "independent_validation",
    }
    purposes = {
        "uma_complex": "PFAS active-site molecular screening",
        "xtb_complex": "implicit-water molecular refinement",
        "pyscf_complex": "same-geometry lightweight DFT refinement",
        "binding_delta": "explicit electronic delta correction",
        "solution_chemistry": "ionic screening context",
        "pygaps_isotherm": "PFOA/PFBA adsorption equilibrium surrogate",
        "cadet_column": "aqueous fixed-bed operating-point sweep",
        "uma_interaction": "PFAS carboxylate/phenylguanidinium recognition proxy on UMA",
        "xtb_molecular": "PFAS carboxylate/phenylguanidinium recognition proxy in implicit-water xTB",
        "openpnm_transport": "independent porous-transport control",
    }
    by_engine: dict[str, list[dict[str, Any]]] = {}
    for path in sorted(RECORD_ROOT.rglob("*.json")):
        record = read_json(path)
        if not isinstance(record.get("engine"), dict):
            continue
        engine = record["engine"]["id"]
        by_engine.setdefault(engine, []).append({
            "record_path": relative(path),
            "result_sha256": record.get("result_sha256"),
            "record_file_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "verdict": record.get("verdict"),
            "request_parameters": record.get("request", {}).get("supplied", {}),
        })
    flattened = []
    for engine, entries in sorted(by_engine.items()):
        for entry in entries:
            flattened.append({
                "engine": engine,
                "role": roles.get(engine, "independent_validation"),
                "purpose": purposes.get(engine, "retained candidate-lane record"),
                "application_relevance": purposes.get(
                    engine, "retained application candidate-lane record"
                ),
                "application_input_bindings": entry["request_parameters"],
                "record_path": entry["record_path"],
                "result_sha256": entry["result_sha256"],
                "record_file_sha256": entry["record_file_sha256"],
                "verdict": entry["verdict"],
            })
    return flattened


def selection_objective(evidence: list[dict[str, Any]]) -> dict[str, Any]:
    """Describe and pin the evidence subset eligible for design selection."""
    scored = [
        {
            "engine": row["engine"],
            "record_path": row["record_path"],
            "result_sha256": row["result_sha256"],
            "record_file_sha256": row["record_file_sha256"],
        }
        for row in evidence
        if row["role"] == "decision_path" and row["verdict"] == "supported"
    ]
    return {
        "schema": "physroute.pfas_water_treatment_selection_objective.v1",
        "scored_roles": ["decision_path"],
        "excluded_roles": ["independent_validation", "negative_control"],
        "validation_evidence_used_for_selection": False,
        "scored_record_count": len(scored),
        "scored_engine_evidence": scored,
        "objective_definition": [
            "Screen the declared receptor/analyte/pose inventory by supported UMA eligibility and the median supported xTB ALPB-water PFOA interaction energy.",
            "Refine the selected same-geometry pose with the retained lightweight PySCF/binding-delta path, then apply only the declared surface-association mapping.",
            "Require a supported PFOA-over-PFBA equilibrium state and select the smallest supported CADET bed meeting the declared residence-time threshold, breaking ties by higher velocity.",
        ],
        "selection_boundary": (
            "Only retained records labelled decision_path and supported are eligible for this objective. "
            "The UMA/xTB PFAS headgroup-recognition proxy and OpenPNM records are "
            "independent validation and are not scored."
        ),
    }


def write_manifest() -> dict[str, Any]:
    files = {}
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or path.name == "MANIFEST.json":
            continue
        if "__pycache__" in path.parts or "tmp" in path.parts:
            continue
        relative_path = relative(path)
        files[relative_path] = {
            "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    manifest = {
        "schema": "physroute.pfas_water_treatment_manifest.v1",
        "root": ROOT.name,
        "file_count": len(files),
        "files": files,
    }
    write_json(ROOT / "MANIFEST.json", manifest)
    return manifest


def run(force: bool = False) -> dict[str, Any]:
    config = load_config()
    timeout = float(config["runtime"]["solver_timeout_s"])
    RECORD_ROOT.mkdir(parents=True, exist_ok=True)
    molecular = molecular_screen(config, force, timeout)
    selected, _dft, delta = selected_refinement(config, molecular, force, timeout)
    mapping = energy_mapping(config, molecular, selected, delta)
    solution, _ = solution_context(config, force, timeout)
    equilibrium_state, _ = equilibrium(config, mapping, force, timeout)
    columns, _ = column_sweep(config, equilibrium_state, force, timeout)
    validation, recognition_validation = independent_validation(config, force, timeout)
    evidence = engine_evidence()

    selected_column = columns["selected"]
    selected_design = {
        "adsorbent": config["surface_design"]["adsorbent"],
        "active_site": "immobilized phenylguanidinium ion-pair site with a fluorophilic pocket",
        "target": "PFOA",
        "target_feed_ng_per_L": config["target"]["feed_concentration_ng_per_L"],
        "pH": config["solution"]["pH"],
        "ionic_environment": "10 mM NaCl, 298.15 K",
        "debye_length_nm": solution["debye_length_nm"],
        "bed_length_m": selected_column["length_m"],
        "bed_cross_section_area_m2": config["column"]["cross_section_area_m2"],
        "interstitial_velocity_m_per_s": selected_column["velocity_m_per_s"],
        "mean_residence_time_s": selected_column["mean_residence_time_s"],
        "normalized_column_partition_constant": equilibrium_state[
            "normalized_column_partition_constant"
        ],
        "regeneration": columns["regeneration"],
        "wet_lab_sequence": [
            "batch PFOA/PFBA isotherms at pH 6.5, 7.0 and 7.5",
            "10 mM NaCl and DOC challenge-water selectivity test",
            "15 cm x 11.3 mm packed-bed breakthrough at 1 mm/s",
            "0.1 M NaCl / pH 10.5 regeneration for two bed volumes",
        ],
    }
    decision = {
        "schema": "physroute.pfas_water_treatment_codesign.v1",
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "selected_design": selected_design,
        "selection_objective": selection_objective(evidence),
        "engine_evidence": evidence,
        "independent_validation": validation,
        "headgroup_recognition_validation": recognition_validation,
        "molecular_screen": molecular,
        "selected_molecular_refinement": selected,
        "surface_affinity_mapping": mapping,
        "solution_context": solution,
        "adsorption_equilibrium": equilibrium_state,
        "column_design_sweep": columns,
        "assumptions": [
            "The phenylguanidinium active site remains protonated near pH 7.",
            "A fluorophilic pocket correction captures immobilized-surface interactions absent from the isolated receptor complex.",
            "The two-component pyGAPS IAST calculation is an aqueous-equivalent Langmuir surrogate and requires measured isotherm calibration.",
            "CADET uses a normalized unit pulse and a local linear partition coefficient around the selected equilibrium state.",
            "The phenylguanidinium-acetate rigid ion pair is a local PFOA-carboxylate "
            "recognition proxy and is deliberately excluded from design scoring.",
        ],
        "risk_flags": [
            "No explicit water, counterions, protonation equilibrium, polymer morphology or natural-organic-matter competition is simulated.",
            "The positive design depends on the explicit surface correction; its magnitude is the first wet-lab calibration target.",
            "The column stage does not model nonlinear saturation, intraparticle diffusion, pressure drop or regeneration chemistry.",
            "PFOA is the demonstrated target; transfer to PFOS or other PFAS requires a new molecular and isotherm screen.",
            (
                "The headgroup proxy is attractive in both models, but its magnitudes are "
                f"not comparable (UMA gas {recognition_validation['uma_interaction_kcal_per_mol']:.2f} "
                "kcal/mol versus GFN2-xTB implicit water "
                f"{recognition_validation['xtb_interaction_kcal_per_mol']:.2f} kcal/mol); "
                "the proxy omits the PFOA tail and polymer/solvent free-energy terms."
            ),
            "The supported one-rung PySCF refinement carries a declared conservative "
            "basis half-width; its engine-reported zero refinement span is not interpreted "
            "as zero basis uncertainty.",
        ],
        "claim_boundary": (
            "This record selects a concrete, positive computational candidate for wet-lab validation. "
            "It does not claim a measured binding free energy, a regulatory removal guarantee, or "
            "an experimentally validated breakthrough curve."
        ),
    }
    write_json(ROOT / "outputs" / "FINAL_DECISION.json", decision)
    write_json(ROOT / "outputs" / "PROTOCOL.json", config)
    write_manifest()
    return decision


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="recompute owned solver records")
    args = parser.parse_args(argv)
    decision = run(force=args.force)
    print(json.dumps({
        "decision_status": decision["decision_status"],
        "validation_status": decision["validation_status"],
        "selected_design": decision["selected_design"],
        "engine_count": len(decision["engine_evidence"]),
        "record_count": len(decision["engine_evidence"]),
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
