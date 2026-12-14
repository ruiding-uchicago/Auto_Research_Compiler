"""Thermodynamically closed mean-field CO oxidation microkinetic worker."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math
from typing import Mapping

import numpy as np
from scipy.optimize import brentq

from bep import LinearFit
from config import CATMAP_FORMATION_E_EV


AVOGADRO = 6.02214076e23
BOLTZMANN_J_K = 1.380649e-23
BOLTZMANN_EV_K = 8.617333262145e-5
PLANCK_EV_S = 4.135667696e-15
R_J_MOL_K = 8.31446261815324
EV_J_MOL = 96485.33212331001


@dataclass(frozen=True)
class Energetics:
    metal: str
    adsorption_CO_eV: float
    adsorption_O_eV: float
    lattice_constant_angstrom: float
    bep_O_CO_slope: float
    bep_O_CO_intercept_eV: float
    bep_O_O_slope: float
    bep_O_O_intercept_eV: float
    descriptor_source: str = "CatMAP periodic-DFT literature table"


def fcc111_site_density(lattice_constant_angstrom: float) -> tuple[float, float]:
    lattice_m = float(lattice_constant_angstrom) * 1.0e-10
    sites_per_m2 = 4.0 / (math.sqrt(3.0) * lattice_m * lattice_m)
    return sites_per_m2, sites_per_m2 / AVOGADRO


def _safe_exp(value: float) -> float:
    return math.exp(max(-700.0, min(700.0, float(value))))


def build_rate_constants(
    energetics: Energetics,
    temperature_K: float,
    thermo: Mapping,
) -> dict:
    table = CATMAP_FORMATION_E_EV
    gas = table["gas"]
    e_o = energetics.adsorption_O_eV + 0.5 * gas["O2"]
    e_co = energetics.adsorption_CO_eV + gas["CO"]
    e_ts_oo = (
        energetics.bep_O_O_slope * (2.0 * e_o)
        + energetics.bep_O_O_intercept_eV
    )
    e_ts_oco = (
        energetics.bep_O_CO_slope * (e_o + e_co)
        + energetics.bep_O_CO_intercept_eV
    )
    barrier_oxygen_eV = max(0.0, e_ts_oo - gas["O2"])
    barrier_surface_eV = max(0.0, e_ts_oco - e_o - e_co)

    entropy = thermo["standard_entropy_J_per_mol_K"]
    # CatMAP's tutorial freezes adsorbates. With that declared convention, the
    # gas entropy lost on adsorption is retained while adsorbate H/S corrections
    # are zero. This is a model boundary, not a measured adsorption free energy.
    delta_g_ads_co_eV = (
        energetics.adsorption_CO_eV
        + temperature_K * float(entropy["CO"]) / EV_J_MOL
    )
    delta_g_ads_o_eV = (
        energetics.adsorption_O_eV
        + 0.5 * temperature_K * float(entropy["O2"]) / EV_J_MOL
    )
    k_eq_co = _safe_exp(-delta_g_ads_co_eV / (BOLTZMANN_EV_K * temperature_K))
    k_eq_o2 = _safe_exp(-2.0 * delta_g_ads_o_eV / (BOLTZMANN_EV_K * temperature_K))
    delta_g_overall = float(thermo["overall_reaction_delta_g_J_per_mol"])
    k_eq_overall = _safe_exp(-delta_g_overall / (R_J_MOL_K * temperature_K))
    k_eq_surface = k_eq_overall / max(k_eq_co * math.sqrt(k_eq_o2), 1.0e-300)

    sites_per_m2, sites_mol_per_m2 = fcc111_site_density(
        energetics.lattice_constant_angstrom
    )
    pressure_standard = float(thermo["reference_pressure_Pa"])
    molecular_weights = thermo["molecular_weight_kg_per_kmol"]

    def collision_frequency(species: str) -> float:
        molecular_mass_kg = (
            float(molecular_weights[species]) / (1000.0 * AVOGADRO)
        )
        flux_at_standard_pressure = pressure_standard / math.sqrt(
            2.0 * math.pi * molecular_mass_kg * BOLTZMANN_J_K * temperature_K
        )
        return flux_at_standard_pressure / sites_per_m2

    k1_forward = collision_frequency("CO")
    k2_forward = collision_frequency("O2") * _safe_exp(
        -barrier_oxygen_eV / (BOLTZMANN_EV_K * temperature_K)
    )
    eyring = BOLTZMANN_EV_K * temperature_K / PLANCK_EV_S
    k3_forward = eyring * _safe_exp(
        -barrier_surface_eV / (BOLTZMANN_EV_K * temperature_K)
    )
    constants = {
        "k1_forward_per_s": k1_forward,
        "k1_reverse_per_s": k1_forward / max(k_eq_co, 1.0e-300),
        "k2_forward_per_s": k2_forward,
        "k2_reverse_per_s": k2_forward / max(k_eq_o2, 1.0e-300),
        "k3_forward_per_s": k3_forward,
        "k3_reverse_per_s": k3_forward / max(k_eq_surface, 1.0e-300),
        "K1_CO_adsorption": k_eq_co,
        "K2_O2_dissociative_adsorption": k_eq_o2,
        "K3_surface_reaction": k_eq_surface,
        "K_overall_gas_reaction": k_eq_overall,
        "delta_g_adsorption_CO_eV": delta_g_ads_co_eV,
        "delta_g_adsorption_O_eV": delta_g_ads_o_eV,
        "BEP_TS_O_O_formation_eV": e_ts_oo,
        "BEP_TS_O_CO_formation_eV": e_ts_oco,
        "barrier_O2_dissociation_eV": barrier_oxygen_eV,
        "barrier_CO_plus_O_eV": barrier_surface_eV,
        "sites_per_m2": sites_per_m2,
        "sites_mol_per_m2": sites_mol_per_m2,
    }
    product = k_eq_co * math.sqrt(k_eq_o2) * k_eq_surface
    constants["detailed_balance_relative_error"] = abs(product - k_eq_overall) / max(
        k_eq_overall, 1.0e-300
    )
    return constants


def elementary_rates(
    theta_co: float,
    theta_o: float,
    activities: Mapping[str, float],
    constants: Mapping[str, float],
) -> tuple[float, float, float]:
    theta_star = 1.0 - theta_co - theta_o
    r1 = math.fsum(
        [
            constants["k1_forward_per_s"] * activities.get("CO", 0.0) * theta_star,
            -constants["k1_reverse_per_s"] * theta_co,
        ]
    )
    r2 = math.fsum(
        [
            constants["k2_forward_per_s"]
            * activities.get("O2", 0.0)
            * theta_star**2,
            -constants["k2_reverse_per_s"] * theta_o**2,
        ]
    )
    r3 = math.fsum(
        [
            constants["k3_forward_per_s"] * theta_co * theta_o,
            -constants["k3_reverse_per_s"]
            * activities.get("CO2", 0.0)
            * theta_star**2,
        ]
    )
    return float(r1), float(r2), float(r3)


def solve_steady_state(
    activities: Mapping[str, float],
    constants: Mapping[str, float],
) -> dict:
    a_co = max(float(activities.get("CO", 0.0)), 0.0)
    a_o2 = max(float(activities.get("O2", 0.0)), 0.0)
    a_co2 = max(float(activities.get("CO2", 0.0)), 0.0)
    a1 = constants["k1_forward_per_s"] * a_co
    b1 = max(constants["k1_reverse_per_s"], 1.0e-300)
    a2 = constants["k2_forward_per_s"] * a_o2
    b2 = max(constants["k2_reverse_per_s"], 1.0e-300)
    a3 = constants["k3_forward_per_s"]
    b3 = constants["k3_reverse_per_s"] * a_co2

    # Eliminate theta_CO with its exact steady-state balance and impose the
    # site balance analytically. The remaining scalar variable is the O/free
    # log-ratio. This formulation resolves coverages close to zero or one
    # without subtracting gross adsorption/desorption fluxes.
    def reduced_state(log_o_over_non_o: float) -> tuple[float, float, float, float]:
        x = float(log_o_over_non_o)
        if x >= 0.0:
            ratio = math.exp(-min(x, 700.0))
            theta_non_o = ratio / (1.0 + ratio)
            theta_o = 1.0 / (1.0 + ratio)
        else:
            ratio = math.exp(max(x, -700.0))
            theta_o = ratio / (1.0 + ratio)
            theta_non_o = 1.0 / (1.0 + ratio)

        denominator = b1 + a3 * theta_o
        linear = a1 + denominator
        constant = denominator * theta_non_o
        discriminant = linear * linear + 4.0 * b3 * constant
        theta_star = 2.0 * constant / (linear + math.sqrt(discriminant))
        theta_co = (a1 * theta_star + b3 * theta_star**2) / denominator
        site_residual = theta_co + theta_star - theta_non_o
        return theta_co, theta_o, theta_star, site_residual

    def oxygen_residual(log_o_over_non_o: float) -> float:
        theta_co, theta_o, theta_star, _ = reduced_state(log_o_over_non_o)
        terms = (
            2.0 * a2 * theta_star**2,
            -2.0 * b2 * theta_o**2,
            -a3 * theta_co * theta_o,
            b3 * theta_star**2,
        )
        return math.fsum(terms) / max(sum(abs(value) for value in terms), 1.0e-300)

    scan = np.linspace(-80.0, 80.0, 801)
    values = [oxygen_residual(value) for value in scan]
    root_positions: list[float] = []
    for left, right, f_left, f_right in zip(scan[:-1], scan[1:], values[:-1], values[1:]):
        if abs(f_left) < 1.0e-12:
            root_positions.append(float(left))
        if f_left * f_right < 0.0:
            root_positions.append(
                float(
                    brentq(
                        oxygen_residual,
                        float(left),
                        float(right),
                        xtol=1.0e-13,
                        rtol=1.0e-14,
                        maxiter=200,
                    )
                )
            )
    if abs(values[-1]) < 1.0e-12:
        root_positions.append(float(scan[-1]))

    roots = []
    for position in root_positions:
        theta_co, theta_o, theta_star, site_residual = reduced_state(position)
        oxygen_normalized_residual = abs(oxygen_residual(position))
        if oxygen_normalized_residual > 1.0e-8:
            continue
        if any(abs(position - root["log_theta_O_over_non_O"]) < 1.0e-7 for root in roots):
            continue

        r1_direct = math.fsum((a1 * theta_star, -b1 * theta_co))
        r2_direct = math.fsum((a2 * theta_star**2, -b2 * theta_o**2))
        r3 = math.fsum((a3 * theta_co * theta_o, -b3 * theta_star**2))
        co_terms = (
            (b1 + a3 * theta_o) * theta_co,
            -(a1 * theta_star + b3 * theta_star**2),
        )
        co_elimination_residual = abs(math.fsum(co_terms)) / max(
            sum(abs(value) for value in co_terms), 1.0e-300
        )
        normalized_residual = max(
            abs(site_residual), oxygen_normalized_residual, co_elimination_residual
        )

        # Analytic Jacobian in independent coordinates (theta_CO, theta_O).
        # It remains valid at poisoned boundary layers where a finite-difference
        # perturbation would leave the site-balance simplex.
        dr1_dc = -a1 - b1
        dr1_do = -a1
        dr2_dc = -2.0 * a2 * theta_star
        dr2_do = -2.0 * a2 * theta_star - 2.0 * b2 * theta_o
        dr3_dc = a3 * theta_o + 2.0 * b3 * theta_star
        dr3_do = a3 * theta_co + 2.0 * b3 * theta_star
        jacobian = np.asarray(
            [
                [dr1_dc - dr3_dc, dr1_do - dr3_do],
                [2.0 * dr2_dc - dr3_dc, 2.0 * dr2_do - dr3_do],
            ]
        )
        eigenvalues = np.linalg.eigvals(jacobian)
        roots.append(
            {
                "theta_CO": theta_co,
                "theta_O": theta_o,
                "theta_free": theta_star,
                "log_theta_O_over_non_O": position,
                "site_balance_error": abs(site_residual),
                "normalized_residual": normalized_residual,
                "relative_rate_balance": {
                    "CO_balance_algebraic": co_elimination_residual,
                    "O_balance_algebraic": oxygen_normalized_residual,
                },
                "rates_per_site_per_s": {
                    "CO_adsorption": r3,
                    "O2_dissociation": 0.5 * r3,
                    "CO_oxidation": r3,
                },
                "direct_flux_subtraction_diagnostic_per_site_per_s": {
                    "CO_adsorption": r1_direct,
                    "O2_dissociation": r2_direct,
                    "CO_oxidation": r3,
                    "note": (
                        "Direct forward-minus-reverse values are diagnostic only; "
                        "the algebraically constrained net rates above avoid loss of "
                        "significance at poisoned boundaries."
                    ),
                },
                "jacobian_eigenvalues_real_per_s": [float(value.real) for value in eigenvalues],
                "stable": bool(np.max(eigenvalues.real) < 0.0),
            }
        )
    stable_roots = [root for root in roots if root["stable"]]
    if not stable_roots:
        raise RuntimeError("no stable, converged microkinetic steady state")
    stable_roots.sort(key=lambda item: (item["normalized_residual"], -item["theta_free"]))
    selected = stable_roots[0]
    return {
        "selected": selected,
        "all_roots": roots,
        "stable_root_count": len(stable_roots),
        "multiple_stable_states": len(stable_roots) > 1,
    }


def evaluate(
    energetics: Energetics,
    activities: Mapping[str, float],
    temperature_K: float,
    thermo: Mapping,
) -> dict:
    constants = build_rate_constants(energetics, temperature_K, thermo)
    steady = solve_steady_state(activities, constants)
    selected = steady["selected"]
    tof = selected["rates_per_site_per_s"]["CO_oxidation"]
    return {
        "schema": "catalysis_v2.co_oxidation_microkinetic.v1",
        "reaction": "CO(g) + 0.5 O2(g) -> CO2(g)",
        "elementary_steps": [
            "CO(g) + * <-> CO*",
            "O2(g) + 2* <-> 2O*",
            "CO* + O* <-> CO2(g) + 2*",
        ],
        "energetics": asdict(energetics),
        "activities": {key: float(value) for key, value in activities.items()},
        "temperature_K": float(temperature_K),
        "rate_constants": constants,
        "steady_state": steady,
        "net_CO2_TOF_per_site_per_s": float(tof),
        "gates": {
            "atom_balance": True,
            "site_balance": selected["site_balance_error"] < 1.0e-12,
            "steady_state_residual": (
                selected["normalized_residual"] < 1.0e-8
                and max(selected["relative_rate_balance"].values()) < 1.0e-8
            ),
            "detailed_balance": constants["detailed_balance_relative_error"] < 1.0e-12,
            "unique_stable_state": not steady["multiple_stable_states"],
        },
        "scope": (
            "Mean-field single-site CatMAP-style mechanism with unit-sticking collision "
            "upper bounds, BEP transition-state scaling, frozen adsorbates, and reverse "
            "rates imposed from equilibrium constants. No lateral interactions."
        ),
    }


def energetics_from_fits(
    metal: str,
    adsorption_CO_eV: float,
    adsorption_O_eV: float,
    lattice_constant_angstrom: float,
    fits: Mapping[str, LinearFit],
    *,
    descriptor_source: str,
) -> Energetics:
    return Energetics(
        metal=metal,
        adsorption_CO_eV=float(adsorption_CO_eV),
        adsorption_O_eV=float(adsorption_O_eV),
        lattice_constant_angstrom=float(lattice_constant_angstrom),
        bep_O_CO_slope=fits["O_CO"].slope,
        bep_O_CO_intercept_eV=fits["O_CO"].intercept_eV,
        bep_O_O_slope=fits["O_O"].slope,
        bep_O_O_intercept_eV=fits["O_O"].intercept_eV,
        descriptor_source=descriptor_source,
    )
