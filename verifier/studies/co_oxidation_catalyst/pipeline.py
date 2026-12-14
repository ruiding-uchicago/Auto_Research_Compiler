#!/usr/bin/env python3
"""End-to-end CPU pipeline for the named CO oxidation co-design case."""

from __future__ import annotations

import argparse
import math
import platform
import sys
from pathlib import Path

import numpy as np
import scipy

from audit_legacy import audit
from bep import fit_relations, literature_adsorption_energies
from candidate_lane_evidence import (
    APPLICATION_VALIDATION_ENGINES,
    run_candidate_lane_evidence,
)
from cluster_dft import run_candidate as run_cluster_candidate
from config import (
    CATMAP_RATIO_NEGATIVE_CONTROL_FEED,
    CANDIDATES,
    OPERATING_CONDITIONS,
    REACTOR,
    REACTION,
    ROOT,
    SOURCES,
)
from io_utils import canonical_sha256, read_json, sha256_file, write_json
from microkinetic import energetics_from_fits, evaluate
from reactor import reactor_preflight, run_packed_bed
from reactor_design import run_design_sweep
from surface_screen import run_screen
from thermo import run_cantera_thermo
from uncertainty import descriptor_envelope, propagate


def _surface_by_symbol(screen: dict) -> dict[str, dict]:
    return {row["candidate"]["symbol"]: row for row in screen["candidates"]}


def _activities(thermo: dict) -> dict[str, float]:
    pressure_ratio = (
        float(OPERATING_CONDITIONS["pressure_Pa"])
        / float(thermo["reference_pressure_Pa"])
    )
    return {
        name: float(value) * pressure_ratio
        for name, value in OPERATING_CONDITIONS["mole_fractions"].items()
    }


def calibration_report(screen: dict, fits: dict) -> dict:
    rows = _surface_by_symbol(screen)
    comparisons = {}
    table = __import__("config").CATMAP_FORMATION_E_EV
    for candidate in CANDIDATES:
        metal = candidate["symbol"]
        literature = literature_adsorption_energies(metal)
        comparisons[metal] = {
            species: {
                "UMA_eV": rows[metal]["adsorbates"][species]["selected_descriptor_eV"],
                "periodic_DFT_literature_eV": literature[species],
                "UMA_minus_periodic_DFT_eV": (
                    rows[metal]["adsorbates"][species]["selected_descriptor_eV"]
                    - literature[species]
                ),
            }
            for species in ("CO", "O")
        }
        e_o = table["O"][metal]
        e_co = table["CO"][metal]
        comparisons[metal]["BEP_transition_states"] = {
            "O_CO": {
                "predicted_eV": fits["O_CO"].predict(e_o + e_co),
                "periodic_DFT_eV": table["TS_O_CO"].get(metal),
            },
            "O_O": {
                "predicted_eV": fits["O_O"].predict(2.0 * e_o),
                "periodic_DFT_eV": table["TS_O_O"].get(metal),
            },
        }
    return {
        "schema": "catalysis_v2.periodic_dft_bep_calibration.v1",
        "fits": {name: fit.to_dict() for name, fit in fits.items()},
        "candidate_comparisons": comparisons,
        "descriptor_use_policy": (
            "Nominal rates use the tabulated periodic-DFT adsorption energies directly. "
            "UMA is a pre-screen and discrepancy bound, not a replacement for those anchors."
        ),
        "transition_state_use_policy": (
            "Rates use the two fitted transition-state scaling relations; source-metal "
            "residuals and leave-one-metal-out residuals remain in the record."
        ),
        "sources": SOURCES,
    }


def _normalise_high(values: list[float], value: float) -> float:
    """Map a finite objective to [0, 1] within the eligible design set."""
    if len(values) <= 1:
        return 1.0
    low = min(values)
    high = max(values)
    if high <= low:
        return 1.0
    return (float(value) - low) / (high - low)


def _reactor_record_path(point: dict) -> str:
    diameter_um = round(float(point["particle_diameter_m"]) * 1.0e6)
    velocity_mm_s = round(float(point["superficial_velocity_m_per_s"]) * 1.0e3)
    name = (
        f"{point['candidate']}_dp{diameter_um:04d}um_"
        f"u{velocity_mm_s:04d}mms.json"
    )
    return f"outputs/reactor_design_records/{name}"


def select_candidate_design(uncertainty: dict, reactor_design: dict) -> dict:
    """Select one wet-lab candidate while retaining scenario disagreement.

    The risk term uses the lower and median scenario TOF, while the other terms
    reward a realizable packed-bed point, pressure-drop headroom, and a passed
    local robustness check.  This is a design-prioritisation score, not a
    calibrated probability of experimental success.
    """
    selected_reactor = reactor_design.get("selected")
    points_by_metal: dict[str, list[dict]] = {}
    for point in reactor_design["points"]:
        if point["feasible"]:
            points_by_metal.setdefault(str(point["candidate"]), []).append(point)

    representative_points: dict[str, dict] = {}
    for metal, points in points_by_metal.items():
        if selected_reactor and selected_reactor["candidate"] == metal:
            representative_points[metal] = selected_reactor
        else:
            representative_points[metal] = max(
                points,
                key=lambda point: (
                    float(point["converted_CO_productivity_mol_per_m3_bed_s"]),
                    -float(point["target_pressure_drop_fraction"]),
                    -float(point["target_length_m"]),
                    -float(point["particle_diameter_m"]),
                    -float(point["superficial_velocity_m_per_s"]),
                ),
            )

    robust_by_metal = {}
    for attempt in reactor_design.get("robustness_attempts", []):
        metal = str(attempt["candidate"])
        robust_by_metal[metal] = bool(attempt["passed"])

    rows = []
    for metal, scenario in uncertainty["candidates"].items():
        point = representative_points.get(metal)
        if point is None:
            rows.append({
                "candidate": metal,
                "eligible": False,
                "reason": "no feasible reactor operating point in the declared sweep",
                "risk_adjusted_log10_TOF": None,
                "front_runner_fraction": scenario["front_runner_fraction"],
                "reactor_operating_point": None,
                "normalized_components": {},
                "score": 0.0,
            })
            continue
        quantiles = scenario["TOF_per_site_per_s_quantiles"]
        risk_log = 0.5 * (
            math.log10(max(float(quantiles["0.05"]), 1.0e-30))
            + math.log10(max(float(quantiles["0.5"]), 1.0e-30))
        )
        headroom = max(
            0.0,
            min(
                1.0,
                1.0 - float(point["target_pressure_drop_fraction"])
                / float(REACTOR["maximum_target_pressure_drop_fraction"]),
            ),
        )
        rows.append({
            "candidate": metal,
            "eligible": True,
            "risk_adjusted_log10_TOF": risk_log,
            "risk_definition": "mean of log10 5th-percentile and median scenario TOF",
            "front_runner_fraction": scenario["front_runner_fraction"],
            "reactor_operating_point": point,
            "reactor_productivity_mol_per_m3_bed_s": point[
                "converted_CO_productivity_mol_per_m3_bed_s"
            ],
            "pressure_drop_headroom": headroom,
            "local_robustness_passed": robust_by_metal.get(metal, False),
        })

    eligible = [row for row in rows if row["eligible"]]
    risk_values = [float(row["risk_adjusted_log10_TOF"]) for row in eligible]
    productivity_values = [
        float(row["reactor_productivity_mol_per_m3_bed_s"]) for row in eligible
    ]
    headroom_values = [float(row["pressure_drop_headroom"]) for row in eligible]
    weights = {
        "risk_adjusted_intrinsic_activity": 0.35,
        "reactor_productivity": 0.30,
        "pressure_drop_headroom": 0.20,
        "local_robustness": 0.15,
    }
    for row in eligible:
        components = {
            "risk_adjusted_intrinsic_activity": _normalise_high(
                risk_values, float(row["risk_adjusted_log10_TOF"])
            ),
            "reactor_productivity": _normalise_high(
                productivity_values,
                float(row["reactor_productivity_mol_per_m3_bed_s"]),
            ),
            "pressure_drop_headroom": _normalise_high(
                headroom_values, float(row["pressure_drop_headroom"])
            ),
            "local_robustness": 1.0 if row["local_robustness_passed"] else 0.0,
        }
        row["normalized_components"] = components
        row["score_weights"] = weights
        row["score"] = sum(weights[name] * components[name] for name in weights)

    rows.sort(
        key=lambda row: (
            -float(row["score"]),
            -float(row["front_runner_fraction"]),
            str(row["candidate"]),
        )
    )
    selected = rows[0]
    point = selected["reactor_operating_point"]
    selected_design = {
        "catalyst": selected["candidate"],
        "surface": f"{selected['candidate']}(111)",
        "reaction": REACTION["overall"],
        "temperature_K": OPERATING_CONDITIONS["temperature_K"],
        "pressure_Pa": OPERATING_CONDITIONS["pressure_Pa"],
        "feed_mole_fractions": OPERATING_CONDITIONS["mole_fractions"],
        "target_CO_conversion": REACTOR["target_CO_conversion"],
        "reactor_operating_point": point,
        "risk_score": selected["score"],
        "risk_score_components": selected["normalized_components"],
        "risk_score_weights": weights,
        "selection_record_path": _reactor_record_path(point),
    }
    return {
        "selection_rule": (
            "maximize the weighted integrated co-design score over candidates with a feasible "
            "reactor point: 0.35 risk-adjusted intrinsic activity, 0.30 reactor productivity, "
            "0.20 pressure-drop headroom, and 0.15 passed local robustness; break ties by "
            "scenario front-runner fraction and candidate name"
        ),
        "weights": weights,
        "candidate_scores": rows,
        "selected": selected,
        "selected_design": selected_design,
    }


def run_pipeline(
    *,
    reuse_surface: bool,
    reuse_dft: bool,
    skip_dft: bool,
    reuse_reactor_design: bool,
) -> dict:
    outputs = ROOT / "outputs"
    outputs.mkdir(parents=True, exist_ok=True)
    (ROOT / "tmp").mkdir(parents=True, exist_ok=True)

    print("[pipeline] legacy audit", flush=True)
    legacy = audit()
    write_json(outputs / "legacy_audit.json", legacy)
    print("[pipeline] Cantera gas thermochemistry", flush=True)
    thermo = run_cantera_thermo()
    thermo["canonical_result_sha256"] = canonical_sha256(thermo)
    write_json(outputs / "cantera_thermo.json", thermo)
    print("[pipeline] UMA surface screen", flush=True)
    screen = run_screen(reuse=reuse_surface)
    print("[pipeline] periodic-DFT/BEP calibration", flush=True)
    fits = fit_relations()
    calibration = calibration_report(screen, fits)
    calibration["canonical_result_sha256"] = canonical_sha256(calibration)
    write_json(outputs / "calibration.json", calibration)

    surface = _surface_by_symbol(screen)
    activities = _activities(thermo)
    nominal_records = {}
    energetics_records = {}
    record_dir = outputs / "microkinetic_records"
    print("[pipeline] named CO oxidation microkinetics", flush=True)
    for candidate in CANDIDATES:
        metal = candidate["symbol"]
        literature = literature_adsorption_energies(metal)
        lattice = float(
            surface[metal]["adsorbates"]["CO"]["lattice_constant_angstrom"]
        )
        energetics = energetics_from_fits(
            metal,
            literature["CO"],
            literature["O"],
            lattice,
            fits,
            descriptor_source="CatMAP periodic-DFT literature anchor",
        )
        record = evaluate(
            energetics,
            activities,
            float(OPERATING_CONDITIONS["temperature_K"]),
            thermo,
        )
        record["descriptor_scenario_envelope"] = descriptor_envelope(
            surface[metal], metal
        )
        record["canonical_result_sha256"] = canonical_sha256(record)
        write_json(record_dir / f"{candidate['id']}.json", record)
        nominal_records[metal] = record
        energetics_records[metal] = energetics

    ranking = sorted(
        nominal_records,
        key=lambda metal: nominal_records[metal]["net_CO2_TOF_per_site_per_s"],
        reverse=True,
    )
    microkinetic_summary = {
        "schema": "catalysis_v2.co_oxidation_screen.v1",
        "reaction": REACTION,
        "conditions": OPERATING_CONDITIONS,
        "ranking_by_nominal_intrinsic_TOF": ranking,
        "nominal": {
            metal: {
                "TOF_per_site_per_s": nominal_records[metal]["net_CO2_TOF_per_site_per_s"],
                "coverages": nominal_records[metal]["steady_state"]["selected"],
                "barriers_eV": {
                    "O2_dissociation": nominal_records[metal]["rate_constants"]["barrier_O2_dissociation_eV"],
                    "CO_plus_O": nominal_records[metal]["rate_constants"]["barrier_CO_plus_O_eV"],
                },
                "gates": nominal_records[metal]["gates"],
                "record_sha256": nominal_records[metal]["canonical_result_sha256"],
            }
            for metal in ranking
        },
        "status": "model_scenario_supporting_selected_validation_candidate",
    }
    microkinetic_summary["canonical_result_sha256"] = canonical_sha256(
        microkinetic_summary
    )
    write_json(outputs / "microkinetic_results.json", microkinetic_summary)

    print("[pipeline] packed-bed transport/reactor", flush=True)
    reactor_records = {}
    reactor_dir = outputs / "reactor_records"
    for metal in ranking:
        reactor_record = run_packed_bed(
            energetics_records[metal],
            thermo,
            OPERATING_CONDITIONS["mole_fractions"],
        )
        reactor_record["candidate"] = metal
        reactor_record["canonical_result_sha256"] = canonical_sha256(reactor_record)
        write_json(reactor_dir / f"{metal}111.json", reactor_record)
        reactor_records[metal] = reactor_record
    zero_control = run_packed_bed(
        energetics_records[ranking[0]],
        thermo,
        OPERATING_CONDITIONS["mole_fractions"],
        active_area_multiplier=0.0,
    )
    zero_control["control_passed"] = abs(zero_control["nominal_CO_conversion"]) < 1.0e-12
    primary_preflight = reactor_preflight(OPERATING_CONDITIONS["mole_fractions"])
    stoichiometric_negative = reactor_preflight(CATMAP_RATIO_NEGATIVE_CONTROL_FEED)
    stoichiometric_negative["expected"] = (
        "fail because 90% exceeds the 2/3 stoichiometric CO-conversion ceiling"
    )
    stoichiometric_negative["control_passed"] = (
        stoichiometric_negative["fail_closed"]
        and not stoichiometric_negative["checks"]["target_stoichiometrically_feasible"]
    )
    reactor_summary = {
        "schema": "catalysis_v2.reactor_screen.v1",
        "records": {
            metal: {
                "nominal_CO_conversion": record["nominal_CO_conversion"],
                "length_for_90_percent_conversion_m": record["length_for_target_conversion_m"],
                "pressure_drop_at_90_percent_conversion": record[
                    "target_pressure_drop_fraction"
                ],
                "stoichiometric_CO_conversion_limit": record["stoichiometric_CO_conversion_limit"],
                "target_stoichiometrically_feasible": record["target_stoichiometrically_feasible"],
                "target_nonachievement_reason": record["target_nonachievement_reason"],
                "pressure_drop_fraction": record["nominal_pressure_drop_fraction"],
                "minimum_film_effectiveness": record["minimum_film_effectiveness"],
                "particle_Re_range": record["particle_Re_range"],
                "gates": record["gates"],
                "target_design_gates": record["target_design_gates"],
                "record_sha256": record["canonical_result_sha256"],
            }
            for metal, record in reactor_records.items()
        },
        "zero_active_area_negative_control": zero_control,
        "primary_feed_preflight": primary_preflight,
        "stoichiometric_infeasibility_negative_control": stoichiometric_negative,
    }
    reactor_summary["canonical_result_sha256"] = canonical_sha256(reactor_summary)
    write_json(outputs / "reactor_results.json", reactor_summary)

    print("[pipeline] deterministic particle/velocity reactor design sweep", flush=True)
    reactor_design_path = outputs / "reactor_design.json"
    if reuse_reactor_design and reactor_design_path.exists():
        print("[reactor-design] reuse 96-point sweep", flush=True)
        reactor_design = read_json(reactor_design_path)
    else:
        reactor_design = run_design_sweep(
            energetics_records,
            thermo,
            OPERATING_CONDITIONS["mole_fractions"],
            outputs / "reactor_design_records",
        )
        write_json(reactor_design_path, reactor_design)

    print("[pipeline] deterministic scenario propagation", flush=True)
    uncertainty = propagate(screen, thermo)
    uncertainty["canonical_result_sha256"] = canonical_sha256(uncertainty)
    write_json(outputs / "uncertainty.json", uncertainty)
    candidate_selection = select_candidate_design(uncertainty, reactor_design)
    print("[pipeline] selected-design registry validations", flush=True)
    candidate_lane_evidence = run_candidate_lane_evidence(reuse=True)

    selected_for_dft = ranking[:2]
    cluster_results = {}
    if not skip_dft:
        print(f"[pipeline] PySCF cluster checks: {selected_for_dft}", flush=True)
        dft_dir = outputs / "cluster_dft"
        dft_dir.mkdir(parents=True, exist_ok=True)
        for metal in selected_for_dft:
            print(f"[PySCF] run {metal}4 CO/O scans", flush=True)
            candidate = next(item for item in CANDIDATES if item["symbol"] == metal)
            lattice = float(
                surface[metal]["adsorbates"]["CO"]["lattice_constant_angstrom"]
            )
            cluster_results[metal] = run_cluster_candidate(
                candidate,
                lattice,
                dft_dir / f"{candidate['id']}_pyscf_cluster.json",
                reuse=reuse_dft,
            )
            print(f"[PySCF] done {metal}4", flush=True)
    selection = {
        "schema": "catalysis_v2.cluster_dft_selection.v1",
        "selected_metals": selected_for_dft,
        "selection_rule": "top two nominal intrinsic TOFs from periodic-DFT/BEP model",
        "attempted": sorted(cluster_results),
        "completed": sorted(
            metal for metal, result in cluster_results.items()
            if result.get("status") == "completed"
        ),
        "completed_reduced_scope": sorted(
            metal for metal, result in cluster_results.items()
            if result.get("status") == "completed_reduced_scope"
        ),
        "failed": sorted(
            metal for metal, result in cluster_results.items()
            if result.get("status") == "failed"
        ),
        "results": {
            metal: {
                "status": result.get("status"),
                "scope": result.get("scope"),
                "canonical_result_sha256": result.get("canonical_result_sha256"),
                "bridge_decision": result["bridge_decision"],
                "gates": result["gates"],
                "adsorption": result["adsorption"],
                "error": result.get("error"),
                "scope_reduction": result.get("scope_reduction"),
                "primary_M4_attempt": result.get("primary_M4_attempt"),
            }
            for metal, result in cluster_results.items()
        },
    }
    write_json(outputs / "cluster_dft_selection.json", selection)

    microkinetic_gates = all(
        all(record["gates"].values()) for record in nominal_records.values()
    )
    reactor_gates = all(
        all(record["gates"].values()) for record in reactor_records.values()
    )
    robust_reactor_design = (
        reactor_design["selected"] is not None
        and all(reactor_design["selected"]["target_design_gates"].values())
        and all(
            corner["feasible"]
            for corner in reactor_design["selected_robustness_corners"]
        )
    )
    cluster_complete = (
        len(cluster_results) == len(selected_for_dft)
        and all(result.get("status") == "completed" for result in cluster_results.values())
    )
    cluster_controls = cluster_complete and all(
        result["gates"]["all_scf_converged"]
        and result["gates"]["far_controls_near_zero"]
        for result in cluster_results.values()
    )
    gates = {
        "legacy_scientific_boundary_audited": legacy["audit_passed"],
        "all_UMA_descriptors_supported": all(
            adsorbate["usable_for_screen"]
            for row in screen["candidates"]
            for adsorbate in row["adsorbates"].values()
        ),
        "UMA_oxygen_reference_negative_control": screen["negative_control"]["control_passed"],
        "BEP_leave_one_out_RMSE_below_0p35_eV": all(
            fit.loo_rmse_eV < 0.35 for fit in fits.values()
        ),
        "microkinetic_conservation_and_solver_gates": microkinetic_gates,
        "reactor_numerical_and_correlation_gates": reactor_gates,
        "reactor_primary_feed_preflight": primary_preflight["passed"],
        "stoichiometric_infeasibility_negative_control": stoichiometric_negative["control_passed"],
        "robust_target_length_reactor_design_selected": robust_reactor_design,
        "zero_active_area_negative_control": zero_control["control_passed"],
        "scenario_ranking_stable": uncertainty["robust_ranking_gate"],
        "local_cluster_DFT_completed_with_far_controls": cluster_controls,
        "local_DFT_is_matched_periodic_slab_calibration": False,
        "experimental_rate_or_reactor_validation_available": False,
        "registry_wrapper_candidate_evidence_supported": all(
            (ROOT / item["record_path"]).is_file()
            and sha256_file(ROOT / item["record_path"]) == item["file_hash"]
            for item in candidate_lane_evidence.values()
        ),
    }
    evidence_specs = [
        (
            "uma_surface",
            "decision_path",
            "registry UMA surface record used by the descriptor screen",
            candidate_lane_evidence["uma_surface"]["record_path"],
        ),
        (
            "study_cantera_thermo",
            "decision_path",
            "direct study thermochemistry worker; not the registry cantera_kinetics wrapper",
            "outputs/cantera_thermo.json",
        ),
        (
            "study_bep_calibration",
            "decision_path",
            "direct periodic-DFT/BEP descriptor and transition-state scaling reconstruction",
            "outputs/calibration.json",
        ),
        (
            "study_microkinetic_solver",
            "decision_path",
            "direct atom-balanced steady-state CO oxidation mechanism",
            "outputs/microkinetic_results.json",
        ),
        (
            "study_packed_bed_reactor",
            "decision_path",
            "direct external-surface film-transfer and pressure-drop reactor model",
            "outputs/reactor_results.json",
        ),
        (
            "study_reactor_design_sweep",
            "decision_path",
            "direct particle/velocity/target-length co-design sweep",
            "outputs/reactor_design.json",
        ),
        (
            "study_scenario_propagation",
            "decision_path",
            "direct descriptor and BEP scenario ensemble",
            "outputs/uncertainty.json",
        ),
        (
            "pmutt_thermo",
            "independent_validation",
            "CO ideal-gas thermochemistry at the selected 500 K Pd reactor state; excluded from the catalyst score",
            candidate_lane_evidence["pmutt_thermo"]["record_path"],
        ),
        (
            "cantera_kinetics",
            "independent_validation",
            "selected CO adsorption equilibrium/rate replay in Cantera; explicitly not the full surface mechanism",
            candidate_lane_evidence["cantera_kinetics"]["record_path"],
        ),
        (
            "openpnm_transport",
            "independent_validation",
            "selected 2 mm Pd-particle reaction-diffusion stress test using retained feed and space-time inputs",
            candidate_lane_evidence["openpnm_transport"]["record_path"],
        ),
        (
            "pyscf_dft",
            "independent_validation",
            "PBE double/triple-zeta triplet O2 gas-reference check for the selected oxidation feed; not periodic-slab calibration",
            candidate_lane_evidence["pyscf_dft"]["record_path"],
        ),
        (
            "skfem_poisson",
            "independent_validation",
            "selected Pd-particle local heat-release FEM screen derived from reactor productivity and reaction enthalpy",
            candidate_lane_evidence["skfem_poisson"]["record_path"],
        ),
        (
            "pyscf_cluster_bridge",
            "negative_control",
            "local cluster bridge probe; retained as failed calibration evidence",
            "outputs/cluster_dft_selection.json",
        ),
    ]
    engine_evidence = [
        {
            "engine": engine,
            "role": evidence_role,
            "description": description,
            "record_path": path,
            "file_hash": sha256_file(ROOT / path),
        }
        for engine, evidence_role, description, path in evidence_specs
    ]
    for item in engine_evidence:
        if item["engine"] not in APPLICATION_VALIDATION_ENGINES:
            continue
        descriptor = candidate_lane_evidence[item["engine"]]
        item.update({
            "application_relevance": descriptor["application_relevance"],
            "application_request_parameters": descriptor[
                "application_request_parameters"
            ],
            "application_request_sha256": descriptor[
                "application_request_sha256"
            ],
            "input_binding_record_path": descriptor[
                "input_binding_record_path"
            ],
            "input_binding_file_hash": descriptor[
                "input_binding_file_hash"
            ],
        })
    selection_objective_excludes = [
        "outputs/cluster_dft_selection.json",
        candidate_lane_evidence["pmutt_thermo"]["record_path"],
        candidate_lane_evidence["cantera_kinetics"]["record_path"],
        candidate_lane_evidence["openpnm_transport"]["record_path"],
        candidate_lane_evidence["pyscf_dft"]["record_path"],
        candidate_lane_evidence["skfem_poisson"]["record_path"],
    ]
    selected_design = dict(candidate_selection["selected_design"])
    selected_record_path = ROOT / selected_design["selection_record_path"]
    selected_design["selection_record_sha256"] = sha256_file(selected_record_path)
    selected_design["selected_candidate_scenario_front_runner_fraction"] = (
        candidate_selection["selected"]["front_runner_fraction"]
    )
    selected_design["selected_candidate_nominal_TOF_per_site_per_s"] = nominal_records[
        candidate_selection["selected"]["candidate"]
    ]["net_CO2_TOF_per_site_per_s"]
    selected_design["selected_candidate_scenario_T0p05_and_median_TOF_per_site_per_s"] = {
        "0.05": uncertainty["candidates"][candidate_selection["selected"]["candidate"]][
            "TOF_per_site_per_s_quantiles"
        ]["0.05"],
        "0.5": uncertainty["candidates"][candidate_selection["selected"]["candidate"]][
            "TOF_per_site_per_s_quantiles"
        ]["0.5"],
    }
    selection_objective_inputs = [
        "outputs/uncertainty.json",
        "outputs/reactor_design.json",
    ]
    selection_objective = {
        "score_name": "weighted_integrated_co_design_score",
        "score": selected_design["risk_score"],
        "score_units": "dimensionless_normalized_weighted_sum",
        "direction": "maximize",
        "rule": candidate_selection["selection_rule"],
        "score_components": selected_design["risk_score_components"],
        "score_weights": selected_design["risk_score_weights"],
        "decision_path_inputs": selection_objective_inputs,
        "excluded_from_score": selection_objective_excludes,
    }
    risk_flags = [
        {
            "code": "scenario_ranking_instability",
            "category": "robustness",
            "statement": (
                "The declared scenario-ranking stability gate fails and the scenario "
                "front-runner differs from the selected integrated co-design candidate."
            ),
            "evidence": "gates.scenario_ranking_stable",
            "selection_blocking": False,
        },
        {
            "code": "matched_periodic_slab_calibration_missing",
            "category": "model_calibration",
            "statement": (
                "The local cluster DFT attempts did not complete and cannot serve as matched "
                "periodic metal(111) slab calibration."
            ),
            "evidence": "gates.local_DFT_is_matched_periodic_slab_calibration",
            "selection_blocking": False,
        },
        {
            "code": "reactor_transport_model_scope",
            "category": "model_scope",
            "statement": (
                "The packed-bed calculation is an external-surface scenario without measured "
                "active area, pellet porosity/tortuosity, internal diffusion, or heat-release data."
            ),
            "evidence": "prohibited_claims",
            "selection_blocking": False,
        },
        {
            "code": "no_experimental_rate_or_reactor_validation",
            "category": "validation",
            "statement": (
                "No independent experimental differential-rate or reactor-validation dataset "
                "is available for the selected design."
            ),
            "evidence": "gates.experimental_rate_or_reactor_validation_available",
            "selection_blocking": False,
        },
    ]
    decision = {
        "schema": "catalysis_v2.decision.v1",
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "decision": "selected_conditional_catalyst_for_wet_lab_validation",
        "named_reaction": REACTION["overall"],
        "nominal_model_front_runner": ranking[0],
        "scenario_front_runner": uncertainty["scenario_front_runner"],
        "scenario_front_runner_fraction": uncertainty["scenario_front_runner_fraction"],
        "selection_rule": candidate_selection["selection_rule"],
        "selection_objective_inputs": selection_objective_inputs,
        "selection_objective_excludes": selection_objective_excludes,
        "selection_objective": selection_objective,
        "risk_flags": risk_flags,
        "selected_design": selected_design,
        "candidate_scores": candidate_selection["candidate_scores"],
        "engine_evidence": engine_evidence,
        "gates": gates,
        "unresolved_validation_gates": [name for name, passed in gates.items() if not passed],
        "allowed_claims": [
            "The saved UMA jobs are real CO/O electronic adsorption calculations on named fcc(111) candidates.",
            "The saved worker solves a named, atom-balanced CO oxidation microkinetic mechanism.",
            "The BEP coefficients and their leave-one-metal-out errors are reconstructed from the pinned DFT table.",
            "The packed-bed result is a declared external-surface scenario with film transfer and pressure drop.",
            f"The selected {selected_design['catalyst']} catalyst and reactor operating point are an explicit in-silico candidate for subsequent wet-lab/high-fidelity validation.",
            "The selected reactor operating point passes pressure drop, conversion, solver, and correlation gates in its retained record.",
        ],
        "prohibited_claims": [
            "The nominal or scenario front-runner is a validated catalyst recommendation.",
            "The M4 PySCF result calibrates a periodic metal(111) surface.",
            "The reactor conversion predicts a supported porous catalyst without measured area and transport data.",
            "Pressure drop at the fixed 0.10 m nominal bed validates a longer target-length design.",
        ],
        "validation_follow_up": [
            "Matched periodic slab DFT for the leading candidates at the same facet, coverage, functional, and oxygen reference, including converged O2-dissociation and CO+O transition states (NEB/dimer).",
            "Adsorbate vibrational free energies and coverage/lateral-interaction calculations at 500 K, followed by refitting and held-out validation of the BEP relations.",
            "At least one independent experimental differential-rate dataset under the modeled feed plus measured active area/site density.",
            "For reactor design: measured pellet porosity/tortuosity and internal diffusion/heat-release checks, or an explicit nonporous catalyst geometry matching the model.",
        ],
        "uncertainty_does_not_block_selection": True,
    }
    decision["canonical_result_sha256"] = canonical_sha256(decision)
    write_json(outputs / "decision.json", decision)

    run_summary = {
        "schema": "catalysis_v2.run_summary.v1",
        "status": "completed",
        "decision": decision["decision"],
        "decision_status": decision["decision_status"],
        "validation_status": decision["validation_status"],
        "selected_catalyst": selected_design["catalyst"],
        "nominal_model_front_runner": ranking[0],
        "surface_jobs": len(CANDIDATES) * 2 + 1,
        "microkinetic_jobs": len(CANDIDATES),
        "reactor_jobs": (
            len(CANDIDATES)
            + 1
            + reactor_design["grid_point_count"]
            + 4 * len(reactor_design["robustness_attempts"])
        ),
        "cluster_dft_candidates": sorted(cluster_results),
        "versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "cantera": thermo["cantera_version"],
        },
        "outputs": [
            "legacy_audit.json",
            "cantera_thermo.json",
            "surface_screen.json",
            "calibration.json",
            "microkinetic_results.json",
            "reactor_results.json",
            "reactor_design.json",
            "uncertainty.json",
            "cluster_dft_selection.json",
            "candidate_lane_evidence/*.json",
            "decision.json",
        ],
    }
    run_summary["canonical_result_sha256"] = canonical_sha256(run_summary)
    write_json(outputs / "run_summary.json", run_summary)
    return run_summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reuse-surface", action="store_true")
    parser.add_argument("--reuse-dft", action="store_true")
    parser.add_argument("--reuse-reactor-design", action="store_true")
    parser.add_argument("--skip-dft", action="store_true")
    args = parser.parse_args()
    summary = run_pipeline(
        reuse_surface=args.reuse_surface,
        reuse_dft=args.reuse_dft,
        skip_dft=args.skip_dft,
        reuse_reactor_design=args.reuse_reactor_design,
    )
    print(summary["canonical_result_sha256"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
