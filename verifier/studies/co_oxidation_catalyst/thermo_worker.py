#!/usr/bin/env python3
"""Cantera worker for gas thermochemistry and mixture transport properties."""

from __future__ import annotations

import argparse
import json

import cantera as ct


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--temperature-K", type=float, required=True)
    parser.add_argument("--pressure-Pa", type=float, required=True)
    parser.add_argument("--composition-json", required=True)
    args = parser.parse_args()
    composition = json.loads(args.composition_json)
    gas = ct.Solution("gri30.yaml")
    gas.TPX = args.temperature_K, args.pressure_Pa, composition
    species = ["CO", "O2", "CO2", "N2"]
    g0 = {}
    h0 = {}
    s0 = {}
    diffusivity = {}
    molecular_weights = {}
    for name in species:
        index = gas.species_index(name)
        g0[name] = float(gas.standard_gibbs_RT[index] * ct.gas_constant * gas.T / 1000.0)
        h0[name] = float(gas.standard_enthalpies_RT[index] * ct.gas_constant * gas.T / 1000.0)
        s0[name] = float(gas.standard_entropies_R[index] * ct.gas_constant / 1000.0)
        diffusivity[name] = float(gas.mix_diff_coeffs[index])
        molecular_weights[name] = float(gas.molecular_weights[index])
    delta_g = g0["CO2"] - g0["CO"] - 0.5 * g0["O2"]
    result = {
        "schema": "catalysis_v2.cantera_thermo.v1",
        "cantera_version": ct.__version__,
        "mechanism": "gri30.yaml",
        "temperature_K": gas.T,
        "pressure_Pa": gas.P,
        "reference_pressure_Pa": float(ct.one_atm),
        "mole_fractions": {name: float(gas[name].X[0]) for name in species},
        "standard_gibbs_J_per_mol": g0,
        "standard_enthalpy_J_per_mol": h0,
        "standard_entropy_J_per_mol_K": s0,
        "mix_diffusivity_m2_per_s": diffusivity,
        "molecular_weight_kg_per_kmol": molecular_weights,
        "mixture_density_kg_per_m3": float(gas.density),
        "mixture_viscosity_Pa_s": float(gas.viscosity),
        "overall_reaction_delta_g_J_per_mol": float(delta_g),
        "scope": (
            "Gas standard-state thermochemistry and dilute mixture transport from "
            "Cantera GRI-Mech 3.0; no adsorbate thermochemistry is supplied."
        ),
    }
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

