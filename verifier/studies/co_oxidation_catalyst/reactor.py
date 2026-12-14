"""Packed-bed film transfer, Ergun pressure drop, and PFR material balances."""

from __future__ import annotations

import math
from typing import Mapping

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

from config import REACTOR
from microkinetic import Energetics, R_J_MOL_K, evaluate


SPECIES = ("CO", "O2", "CO2", "N2")


def reactor_preflight(
    inlet_mole_fractions: Mapping[str, float],
    target_conversion: float | None = None,
) -> dict:
    target = (
        float(REACTOR["target_CO_conversion"])
        if target_conversion is None
        else float(target_conversion)
    )
    fractions = {name: float(inlet_mole_fractions.get(name, 0.0)) for name in SPECIES}
    total = sum(fractions.values())
    nonnegative = all(value >= 0.0 for value in fractions.values())
    normalized = abs(total - 1.0) < 1.0e-9
    co = fractions["CO"]
    o2 = fractions["O2"]
    stoichiometric_limit = min(1.0, 2.0 * o2 / max(co, 1.0e-300))
    target_feasible = co > 0.0 and target <= stoichiometric_limit + 1.0e-12
    dilute = co + o2 <= 0.05
    checks = {
        "nonnegative_mole_fractions": nonnegative,
        "mole_fractions_sum_to_one": normalized,
        "CO_present": co > 0.0,
        "dilute_reactant_film_closure": dilute,
        "target_stoichiometrically_feasible": target_feasible,
    }
    return {
        "schema": "catalysis_v2.reactor_preflight.v1",
        "feed_mole_fractions": fractions,
        "target_CO_conversion": target,
        "stoichiometric_CO_conversion_limit": stoichiometric_limit,
        "minimum_O2_mole_fraction_for_target_at_fixed_CO": 0.5 * target * co,
        "checks": checks,
        "passed": all(checks.values()),
        "fail_closed": not all(checks.values()),
    }


def wakao_funazkri_coefficients(
    superficial_velocity_m_per_s: float,
    pressure_Pa: float,
    composition: Mapping[str, float],
    thermo: Mapping,
    *,
    particle_diameter_m: float | None = None,
) -> dict:
    temperature = float(thermo["temperature_K"])
    molecular_weights = thermo["molecular_weight_kg_per_kmol"]
    mean_mw_kg_per_mol = sum(
        float(composition.get(name, 0.0)) * float(molecular_weights[name]) / 1000.0
        for name in SPECIES
    )
    density = pressure_Pa * mean_mw_kg_per_mol / (R_J_MOL_K * temperature)
    viscosity = float(thermo["mixture_viscosity_Pa_s"])
    diameter = (
        float(REACTOR["particle_diameter_m"])
        if particle_diameter_m is None
        else float(particle_diameter_m)
    )
    reynolds = density * superficial_velocity_m_per_s * diameter / viscosity
    pressure_scale = float(thermo["pressure_Pa"]) / pressure_Pa
    coefficients = {}
    sherwood = {}
    schmidt = {}
    for name in ("CO", "O2", "CO2"):
        diffusivity = float(thermo["mix_diffusivity_m2_per_s"][name]) * pressure_scale
        sc = viscosity / (density * diffusivity)
        sh = 2.0 + 1.1 * reynolds**0.6 * sc ** (1.0 / 3.0)
        coefficients[name] = sh * diffusivity / diameter
        sherwood[name] = sh
        schmidt[name] = sc
    return {
        "reynolds_particle": reynolds,
        "schmidt": schmidt,
        "sherwood": sherwood,
        "mass_transfer_coefficient_m_per_s": coefficients,
        "correlation_in_reported_Re_domain": 15.0 <= reynolds <= 8500.0,
        "density_kg_per_m3": density,
        "viscosity_Pa_s": viscosity,
    }


def solve_external_film(
    bulk_activities: Mapping[str, float],
    superficial_velocity_m_per_s: float,
    pressure_Pa: float,
    energetics: Energetics,
    thermo: Mapping,
    *,
    particle_diameter_m: float | None = None,
) -> dict:
    temperature = float(thermo["temperature_K"])
    reference_pressure = float(thermo["reference_pressure_Pa"])
    mole_fractions = {
        name: max(float(bulk_activities.get(name, 0.0)) * reference_pressure / pressure_Pa, 0.0)
        for name in SPECIES
    }
    transfer = wakao_funazkri_coefficients(
        superficial_velocity_m_per_s,
        pressure_Pa,
        mole_fractions,
        thermo,
        particle_diameter_m=particle_diameter_m,
    )
    km = transfer["mass_transfer_coefficient_m_per_s"]
    concentration_factor = pressure_Pa / (R_J_MOL_K * temperature)
    bulk_c = {name: mole_fractions[name] * concentration_factor for name in SPECIES}
    q_limit = min(km["CO"] * bulk_c["CO"], 2.0 * km["O2"] * bulk_c["O2"])

    def state_at_flux(flux: float) -> tuple[dict[str, float], dict]:
        surface_c = {
            "CO": max(bulk_c["CO"] - flux / km["CO"], 0.0),
            "O2": max(bulk_c["O2"] - 0.5 * flux / km["O2"], 0.0),
            "CO2": max(bulk_c["CO2"] + flux / km["CO2"], 0.0),
            "N2": bulk_c["N2"],
        }
        surface_activities = {
            name: surface_c[name] * R_J_MOL_K * temperature / reference_pressure
            for name in SPECIES
        }
        kinetic = evaluate(
            energetics, surface_activities, temperature, thermo
        )
        intrinsic_flux = (
            kinetic["net_CO2_TOF_per_site_per_s"]
            * kinetic["rate_constants"]["sites_mol_per_m2"]
        )
        return surface_activities, {"kinetic": kinetic, "intrinsic_flux": intrinsic_flux}

    bulk_state, bulk_evaluation = state_at_flux(0.0)
    intrinsic_bulk = max(float(bulk_evaluation["intrinsic_flux"]), 0.0)
    if q_limit <= 0.0 or intrinsic_bulk <= 0.0:
        flux = 0.0
        surface_state = bulk_state
        evaluation = bulk_evaluation
        bracketed = True
    else:
        def objective(flux: float) -> float:
            _, evaluated = state_at_flux(flux)
            return flux - float(evaluated["intrinsic_flux"])

        lower = objective(0.0)
        upper_flux = q_limit * (1.0 - 1.0e-10)
        upper = objective(upper_flux)
        bracketed = lower <= 0.0 <= upper
        if not bracketed:
            grid = np.linspace(0.0, upper_flux, 33)
            values = [objective(float(point)) for point in grid]
            intervals = [
                (float(grid[index]), float(grid[index + 1]))
                for index in range(len(grid) - 1)
                if values[index] <= 0.0 <= values[index + 1]
            ]
            if not intervals:
                raise RuntimeError("external-film flux equation has no forward root")
            low, high = intervals[0]
        else:
            low, high = 0.0, upper_flux
        flux = float(brentq(objective, low, high, xtol=1.0e-14, rtol=1.0e-10))
        surface_state, evaluation = state_at_flux(flux)
    return {
        "net_CO_flux_mol_per_m2_s": flux,
        "intrinsic_bulk_flux_mol_per_m2_s": intrinsic_bulk,
        "film_effectiveness": flux / intrinsic_bulk if intrinsic_bulk > 0.0 else 1.0,
        "surface_activities": surface_state,
        "surface_microkinetic": evaluation["kinetic"],
        "maximum_reactant_supply_flux_mol_per_m2_s": q_limit,
        "root_bracketed": bracketed,
        "transport": transfer,
    }


def _ergun_pressure_gradient(
    superficial_velocity: float,
    density: float,
    viscosity: float,
    *,
    particle_diameter_m: float | None = None,
) -> float:
    void = float(REACTOR["bed_void_fraction"])
    diameter = (
        float(REACTOR["particle_diameter_m"])
        if particle_diameter_m is None
        else float(particle_diameter_m)
    )
    viscous = (
        150.0
        * viscosity
        * (1.0 - void) ** 2
        * superficial_velocity
        / (void**3 * diameter**2)
    )
    inertial = (
        1.75
        * density
        * (1.0 - void)
        * superficial_velocity**2
        / (void**3 * diameter)
    )
    return -(viscous + inertial)


def run_packed_bed(
    energetics: Energetics,
    thermo: Mapping,
    inlet_mole_fractions: Mapping[str, float],
    *,
    active_area_multiplier: float = 1.0,
    particle_diameter_m: float | None = None,
    superficial_velocity_m_per_s: float | None = None,
    max_design_length_m: float | None = None,
    maximum_target_pressure_drop_fraction: float | None = None,
) -> dict:
    preflight = reactor_preflight(inlet_mole_fractions)
    temperature = float(thermo["temperature_K"])
    pressure_in = float(thermo["pressure_Pa"])
    area = float(REACTOR["cross_section_m2"])
    velocity_in = (
        float(REACTOR["inlet_superficial_velocity_m_per_s"])
        if superficial_velocity_m_per_s is None
        else float(superficial_velocity_m_per_s)
    )
    particle_diameter = (
        float(REACTOR["particle_diameter_m"])
        if particle_diameter_m is None
        else float(particle_diameter_m)
    )
    max_length = (
        float(REACTOR["max_design_length_m"])
        if max_design_length_m is None
        else float(max_design_length_m)
    )
    pressure_drop_limit = (
        float(REACTOR["maximum_target_pressure_drop_fraction"])
        if maximum_target_pressure_drop_fraction is None
        else float(maximum_target_pressure_drop_fraction)
    )
    total_flow = velocity_in * area * pressure_in / (R_J_MOL_K * temperature)
    initial_flows = np.asarray(
        [total_flow * float(inlet_mole_fractions[name]) for name in SPECIES],
        dtype=float,
    )
    initial = np.concatenate([initial_flows, np.asarray([pressure_in])])
    external_area_per_bed_volume = (
        6.0
        * (1.0 - float(REACTOR["bed_void_fraction"]))
        / particle_diameter
        * float(active_area_multiplier)
    )
    min_reynolds = float("inf")
    max_reynolds = 0.0
    min_effectiveness = 1.0
    all_film_roots_bracketed = True
    film_effectiveness_physical = True

    def derivative(_z: float, state: np.ndarray) -> np.ndarray:
        nonlocal min_reynolds, max_reynolds, min_effectiveness
        nonlocal all_film_roots_bracketed, film_effectiveness_physical
        flows = np.maximum(state[:4], 1.0e-30)
        pressure = max(float(state[4]), 0.2 * pressure_in)
        flow_total = float(flows.sum())
        fractions = {name: float(flows[index] / flow_total) for index, name in enumerate(SPECIES)}
        velocity = flow_total * R_J_MOL_K * temperature / (pressure * area)
        if external_area_per_bed_volume == 0.0:
            flux = 0.0
            transfer = wakao_funazkri_coefficients(
                velocity,
                pressure,
                fractions,
                thermo,
                particle_diameter_m=particle_diameter,
            )
            effectiveness = 1.0
            root_bracketed = True
        else:
            activities = {
                name: fractions[name] * pressure / float(thermo["reference_pressure_Pa"])
                for name in SPECIES
            }
            film = solve_external_film(
                activities,
                velocity,
                pressure,
                energetics,
                thermo,
                particle_diameter_m=particle_diameter,
            )
            flux = max(float(film["net_CO_flux_mol_per_m2_s"]), 0.0)
            transfer = film["transport"]
            effectiveness = float(film["film_effectiveness"])
            root_bracketed = bool(film["root_bracketed"])
        min_reynolds = min(min_reynolds, float(transfer["reynolds_particle"]))
        max_reynolds = max(max_reynolds, float(transfer["reynolds_particle"]))
        min_effectiveness = min(min_effectiveness, effectiveness)
        all_film_roots_bracketed = all_film_roots_bracketed and root_bracketed
        film_effectiveness_physical = (
            film_effectiveness_physical
            and math.isfinite(effectiveness)
            and -1.0e-12 <= effectiveness <= 1.0 + 1.0e-8
        )
        rate_per_length = flux * external_area_per_bed_volume * area
        dflows = np.asarray(
            [-rate_per_length, -0.5 * rate_per_length, rate_per_length, 0.0]
        )
        pressure_gradient = _ergun_pressure_gradient(
            velocity,
            float(transfer["density_kg_per_m3"]),
            float(transfer["viscosity_Pa_s"]),
            particle_diameter_m=particle_diameter,
        )
        return np.concatenate([dflows, np.asarray([pressure_gradient])])

    target = float(REACTOR["target_CO_conversion"])
    inlet_co = float(initial_flows[0])

    def target_conversion(_z: float, state: np.ndarray) -> float:
        return float(1.0 - state[0] / inlet_co - target)

    target_conversion.terminal = True
    target_conversion.direction = 1

    def pressure_drop_limit_reached(_z: float, state: np.ndarray) -> float:
        return float(state[4] - (1.0 - pressure_drop_limit) * pressure_in)

    pressure_drop_limit_reached.terminal = True
    pressure_drop_limit_reached.direction = -1

    depletion_fraction = 1.0e-10

    def co_depleted(_z: float, state: np.ndarray) -> float:
        return float(state[0] - depletion_fraction * initial_flows[0])

    co_depleted.terminal = True
    co_depleted.direction = -1

    def o2_depleted(_z: float, state: np.ndarray) -> float:
        return float(state[1] - depletion_fraction * initial_flows[1])

    o2_depleted.terminal = True
    o2_depleted.direction = -1

    solution = solve_ivp(
        derivative,
        (0.0, max_length),
        initial,
        method="RK23",
        rtol=2.0e-5,
        atol=np.asarray([1.0e-12, 1.0e-12, 1.0e-12, 1.0e-12, 1.0]),
        max_step=max_length / 160.0,
        dense_output=True,
        events=[
            target_conversion,
            pressure_drop_limit_reached,
            co_depleted,
            o2_depleted,
        ],
    )
    if not solution.success:
        raise RuntimeError(f"packed-bed integration failed: {solution.message}")
    achieved_length = float(solution.t[-1])
    nominal_length = min(float(REACTOR["bed_length_m"]), achieved_length)
    nominal_state = solution.sol(nominal_length)
    nominal_conversion = 1.0 - max(float(nominal_state[0]), 0.0) / inlet_co
    stoichiometric_conversion_limit = min(
        1.0, 2.0 * float(initial_flows[1]) / max(inlet_co, 1.0e-300)
    )
    target_stoichiometrically_feasible = (
        target <= stoichiometric_conversion_limit + 1.0e-12
    )

    target_reached = bool(len(solution.t_events[0]))
    target_length = (
        float(solution.t_events[0][0])
        if target_stoichiometrically_feasible and target_reached
        else None
    )
    event_names = (
        "target_conversion_reached",
        "pressure_drop_limit_reached",
        "CO_depleted",
        "O2_depleted",
    )
    stop_reason = "max_design_length_reached"
    for name, event_times in zip(event_names, solution.t_events):
        if len(event_times):
            stop_reason = name
            break
    if target_length is not None:
        target_state = solution.sol(target_length)
        target_conversion_achieved = 1.0 - max(float(target_state[0]), 0.0) / inlet_co
        target_pressure_drop = 1.0 - float(target_state[4]) / pressure_in
        productivity = (
            inlet_co * target_conversion_achieved / (area * target_length)
        )
    else:
        target_conversion_achieved = None
        target_pressure_drop = None
        productivity = None
    target_design_gates = {
        "feed_preflight": preflight["passed"],
        "solver_converged": solution.success,
        "target_conversion_reached": target_length is not None,
        "pressure_drop_at_target_below_declared_limit": (
            target_pressure_drop is not None
            and target_pressure_drop <= pressure_drop_limit + 1.0e-9
        ),
        "target_length_within_declared_maximum": (
            target_length is not None and target_length <= max_length + 1.0e-12
        ),
        "wakao_reported_Re_domain": min_reynolds >= 15.0 and max_reynolds <= 8500.0,
        "all_external_film_roots_bracketed": all_film_roots_bracketed,
        "film_effectiveness_numerically_physical": film_effectiveness_physical,
    }
    outlet_flows = np.maximum(nominal_state[:4], 0.0)
    outlet_total = float(outlet_flows.sum())
    effective_bed_inputs = dict(REACTOR)
    effective_bed_inputs.update(
        {
            "particle_diameter_m": particle_diameter,
            "inlet_superficial_velocity_m_per_s": velocity_in,
            "max_design_length_m": max_length,
            "maximum_target_pressure_drop_fraction": pressure_drop_limit,
        }
    )
    return {
        "schema": "catalysis_v2.packed_bed.v1",
        "model": "isothermal PFR + Wakao-Funazkri film + Ergun pressure drop",
        "preflight": preflight,
        "bed_inputs": effective_bed_inputs,
        "active_external_area_per_bed_volume_m2_per_m3": external_area_per_bed_volume,
        "nominal_length_m": nominal_length,
        "nominal_CO_conversion": nominal_conversion,
        "nominal_pressure_drop_fraction": 1.0 - float(nominal_state[4]) / pressure_in,
        "nominal_outlet_mole_fractions": {
            name: float(outlet_flows[index] / outlet_total)
            for index, name in enumerate(SPECIES)
        },
        "length_for_target_conversion_m": target_length,
        "target_conversion": target,
        "target_conversion_achieved": target_conversion_achieved,
        "target_pressure_drop_fraction": target_pressure_drop,
        "maximum_target_pressure_drop_fraction": pressure_drop_limit,
        "converted_CO_productivity_mol_per_m3_bed_s": productivity,
        "stoichiometric_CO_conversion_limit": stoichiometric_conversion_limit,
        "target_stoichiometrically_feasible": target_stoichiometrically_feasible,
        "minimum_inlet_O2_mole_fraction_for_target_at_fixed_CO": (
            0.5 * target * float(inlet_mole_fractions["CO"])
        ),
        "target_nonachievement_reason": (
            None
            if target_length is not None
            else (
                "insufficient inlet O2 by reaction stoichiometry"
                if not target_stoichiometrically_feasible
                else f"{stop_reason} before target conversion"
            )
        ),
        "integration_end_m": achieved_length,
        "integration_stop_reason": stop_reason,
        "integration_stopped_by_pressure_gate": stop_reason == "pressure_drop_limit_reached",
        "particle_Re_range": [min_reynolds, max_reynolds],
        "minimum_film_effectiveness": min_effectiveness,
        "gates": {
            "solver_converged": solution.success,
            "wakao_reported_Re_domain": min_reynolds >= 15.0 and max_reynolds <= 8500.0,
            "dilute_reactant_film_closure": (
                float(inlet_mole_fractions["CO"])
                + float(inlet_mole_fractions["O2"])
                <= 0.05
            ),
            "nominal_pressure_drop_below_10_percent": (
                1.0 - float(nominal_state[4]) / pressure_in < pressure_drop_limit
            ),
            "target_stoichiometrically_feasible": target_stoichiometrically_feasible,
            "preflight_passed": preflight["passed"],
            "all_external_film_roots_bracketed": all_film_roots_bracketed,
            "film_effectiveness_numerically_physical": film_effectiveness_physical,
        },
        "target_design_gates": target_design_gates,
        "scope": (
            "Nonporous spherical particles with external metal(111) sites only. "
            "No internal pore diffusion, heat release, axial dispersion, support, "
            "deactivation, or measured surface area is represented."
        ),
    }
