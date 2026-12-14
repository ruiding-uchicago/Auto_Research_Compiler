"""Deterministic particle/velocity co-design for the packed-bed scenario."""

from __future__ import annotations

from pathlib import Path
from typing import Mapping

from config import REACTOR_DESIGN_SWEEP
from io_utils import canonical_sha256, write_json
from microkinetic import Energetics
from reactor import run_packed_bed


def _point_name(metal: str, diameter_m: float, velocity_m_per_s: float) -> str:
    diameter_um = round(diameter_m * 1.0e6)
    velocity_mm_s = round(velocity_m_per_s * 1.0e3)
    return f"{metal}_dp{diameter_um:04d}um_u{velocity_mm_s:04d}mms"


def _summary(record: Mapping) -> dict:
    return {
        "candidate": record["candidate"],
        "particle_diameter_m": record["bed_inputs"]["particle_diameter_m"],
        "superficial_velocity_m_per_s": record["bed_inputs"][
            "inlet_superficial_velocity_m_per_s"
        ],
        "target_length_m": record["length_for_target_conversion_m"],
        "target_pressure_drop_fraction": record["target_pressure_drop_fraction"],
        "converted_CO_productivity_mol_per_m3_bed_s": record[
            "converted_CO_productivity_mol_per_m3_bed_s"
        ],
        "particle_Re_range": record["particle_Re_range"],
        "minimum_film_effectiveness": record["minimum_film_effectiveness"],
        "integration_stop_reason": record["integration_stop_reason"],
        "target_design_gates": record["target_design_gates"],
        "feasible": all(record["target_design_gates"].values()),
        "record_sha256": record["canonical_result_sha256"],
    }


def _selection_key(point: Mapping) -> tuple:
    return (
        -float(point["converted_CO_productivity_mol_per_m3_bed_s"]),
        float(point["target_pressure_drop_fraction"]),
        float(point["target_length_m"]),
        str(point["candidate"]),
        float(point["particle_diameter_m"]),
        float(point["superficial_velocity_m_per_s"]),
    )


def run_design_sweep(
    energetics_by_metal: Mapping[str, Energetics],
    thermo: Mapping,
    inlet_mole_fractions: Mapping[str, float],
    output_directory: Path,
) -> dict:
    output_directory.mkdir(parents=True, exist_ok=True)
    points = []
    for metal in sorted(energetics_by_metal):
        for diameter in REACTOR_DESIGN_SWEEP["particle_diameter_m"]:
            for velocity in REACTOR_DESIGN_SWEEP["superficial_velocity_m_per_s"]:
                record = run_packed_bed(
                    energetics_by_metal[metal],
                    thermo,
                    inlet_mole_fractions,
                    particle_diameter_m=float(diameter),
                    superficial_velocity_m_per_s=float(velocity),
                )
                record["candidate"] = metal
                record["design_point_kind"] = "declared_grid"
                record["canonical_result_sha256"] = canonical_sha256(record)
                name = _point_name(metal, float(diameter), float(velocity))
                write_json(output_directory / f"{name}.json", record)
                points.append(_summary(record))

    feasible = sorted(
        (point for point in points if point["feasible"]),
        key=_selection_key,
    )
    fraction = float(REACTOR_DESIGN_SWEEP["local_robustness_fraction"])
    robustness_attempts = []
    selected = None
    selected_corners = None
    for point in feasible:
        corners = []
        for diameter_factor in (1.0 - fraction, 1.0 + fraction):
            for velocity_factor in (1.0 - fraction, 1.0 + fraction):
                diameter = float(point["particle_diameter_m"]) * diameter_factor
                velocity = float(point["superficial_velocity_m_per_s"]) * velocity_factor
                record = run_packed_bed(
                    energetics_by_metal[str(point["candidate"])],
                    thermo,
                    inlet_mole_fractions,
                    particle_diameter_m=diameter,
                    superficial_velocity_m_per_s=velocity,
                )
                record["candidate"] = point["candidate"]
                record["design_point_kind"] = "local_robustness_corner"
                record["parent_grid_record_sha256"] = point["record_sha256"]
                record["diameter_factor"] = diameter_factor
                record["velocity_factor"] = velocity_factor
                record["canonical_result_sha256"] = canonical_sha256(record)
                name = _point_name(str(point["candidate"]), diameter, velocity)
                write_json(output_directory / f"{name}_robust.json", record)
                corners.append(_summary(record))
        passed = all(corner["feasible"] for corner in corners)
        robustness_attempts.append(
            {
                "grid_record_sha256": point["record_sha256"],
                "candidate": point["candidate"],
                "passed": passed,
                "corners": corners,
            }
        )
        if passed:
            selected = point
            selected_corners = corners
            break

    result = {
        "schema": "catalysis_v2.reactor_design_sweep.v1",
        "declared_grid": REACTOR_DESIGN_SWEEP,
        "grid_point_count": len(points),
        "points": points,
        "nominal_feasible_count": len(feasible),
        "selection_rule": REACTOR_DESIGN_SWEEP["selection_objective"],
        "local_robustness_rule": (
            f"all four independent diameter/velocity corners at +/-{fraction:.0%} "
            "must pass every target-design gate"
        ),
        "robustness_attempts": robustness_attempts,
        "selected": selected,
        "selected_robustness_corners": selected_corners,
        "decision": (
            "feasible_model_scenario_operating_point"
            if selected is not None
            else "abstain_no_robust_reactor_operating_point"
        ),
        "claim_boundary": (
            "Selection is conditional on the declared mean-field energetics and "
            "nonporous external-area reactor model; it is not a validated catalyst recommendation."
        ),
    }
    result["canonical_result_sha256"] = canonical_sha256(result)
    return result
