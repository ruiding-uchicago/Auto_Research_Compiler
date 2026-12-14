#!/usr/bin/env python3
"""Fit actual RASPA points and solve CO2/CH4 IAST with pyGAPS."""

from __future__ import annotations

import json
import math
import sys


def main() -> int:
    request = json.loads(sys.stdin.read())
    import pygaps
    from pygaps.prediction import iast as pygaps_iast

    material = str(request["material"])
    temperature = float(request["temperature_K"])
    models = {}
    fits = {}
    for component in ("CO2", "methane"):
        points = request["isotherms"][component]
        requested_model = request["models"][component]
        audit_guess = request["initial_guesses"][component]
        pressure_bar = [float(value) / 1.0e5 for value in points["pressure_Pa"]]
        loading = [float(value) for value in points["loading_mol_per_kg"]]
        alias = f"{material}_{component}_co_design_v2".replace("-", "_")
        try:
            pygaps.Adsorbate(name=alias, store=True)
        except Exception:
            pass
        point_iso = pygaps.PointIsotherm(
            pressure=pressure_bar,
            loading=loading,
            material=material,
            adsorbate=alias,
            temperature=temperature,
            pressure_mode="absolute",
            pressure_unit="bar",
            loading_basis="molar",
            loading_unit="mol",
            material_basis="mass",
            material_unit="kg",
            temperature_unit="K",
        )
        if requested_model == "Langmuir":
            param_guess = {
                "n_m": float(audit_guess["q_sat_mol_per_kg"]),
                "K": float(audit_guess["affinity_per_Pa"]) * 1.0e5,
            }
            param_bounds = {"n_m": (0.0, math.inf), "K": (0.0, math.inf)}
        elif requested_model == "Quadratic":
            param_guess = {
                "n_m": float(audit_guess["n_m_mol_per_kg"]),
                "Ka": float(audit_guess["Ka_per_Pa"]) * 1.0e5,
                "Kb": float(audit_guess["Kb_per_Pa2"]) * 1.0e10,
            }
            param_bounds = {
                "n_m": (0.0, math.inf),
                "Ka": (0.0, math.inf),
                "Kb": (0.0, math.inf),
            }
        else:
            raise ValueError(f"unsupported requested model {requested_model!r}")
        model = pygaps.ModelIsotherm.from_pointisotherm(
            point_iso, model=requested_model, param_guess=param_guess,
            param_bounds=param_bounds, optimization_params={"max_nfev": 100000},
            verbose=False)
        raw_params = {name: float(value) for name, value in model.model.params.items()}
        predicted = [float(model.loading_at(value)) for value in pressure_bar]
        residuals = [observed - estimate for observed, estimate in zip(loading, predicted)]
        common = {
            "model": requested_model,
            "pressure_Pa": [value * 1.0e5 for value in pressure_bar],
            "observed_mol_per_kg": loading,
            "predicted_mol_per_kg": predicted,
            "residuals_mol_per_kg": residuals,
            "rmse_mol_per_kg": math.sqrt(sum(value * value for value in residuals)
                                             / len(residuals)),
            "pygaps_raw_parameters": raw_params,
            "source": "actual RASPA3 seed means supplied on stdin",
            "zero_pressure_slope_is_analytic_derivative_not_operating_secant": True,
        }
        if requested_model == "Langmuir":
            q_sat = raw_params["n_m"]
            affinity_bar = raw_params["K"]
            common.update({
                "q_sat_mol_per_kg": q_sat,
                "affinity_per_bar": affinity_bar,
                "affinity_per_Pa": affinity_bar / 1.0e5,
                "zero_pressure_henry_slope_mol_per_kg_Pa": q_sat * affinity_bar / 1.0e5,
            })
        else:
            n_m = raw_params["n_m"]
            ka_bar = raw_params["Ka"]
            kb_bar2 = raw_params["Kb"]
            common.update({
                "n_m_mol_per_kg": n_m,
                "asymptotic_loading_mol_per_kg": 2.0 * n_m,
                "Ka_per_bar": ka_bar,
                "Kb_per_bar2": kb_bar2,
                "Ka_per_Pa": ka_bar / 1.0e5,
                "Kb_per_Pa2": kb_bar2 / 1.0e10,
                "zero_pressure_henry_slope_mol_per_kg_Pa": n_m * ka_bar / 1.0e5,
            })
        fits[component] = common
        models[component] = model

    states = []
    y_co2 = float(request["bulk_fraction_CO2"])
    fractions = [y_co2, 1.0 - y_co2]
    for pressure_pa in request["state_pressures_Pa"]:
        pressure_bar = float(pressure_pa) / 1.0e5
        loading = pygaps_iast.iast_point_fraction(
            [models["CO2"], models["methane"]],
            gas_mole_fraction=fractions,
            total_pressure=pressure_bar,
            verbose=False,
        )
        q_co2, q_ch4 = float(loading[0]), float(loading[1])
        selectivity = (q_co2 / q_ch4) / (fractions[0] / fractions[1])
        states.append({
            "total_pressure_Pa": float(pressure_pa),
            "gas_fraction": {"CO2": fractions[0], "methane": fractions[1]},
            "component_loading_mol_per_kg": {"CO2": q_co2, "methane": q_ch4},
            "total_loading_mol_per_kg": q_co2 + q_ch4,
            "selectivity_CO2_over_methane": selectivity,
        })

    result = {
        "ok": True,
        "engine": "pyGAPS",
        "engine_version": pygaps.__version__,
        "material": material,
        "temperature_K": temperature,
        "fits": fits,
        "iast_states": states,
        "method": "pyGAPS selected analytic fit to actual RASPA points followed by IAST",
        "assumption": "ideal adsorbed solution at the same temperature and adsorbent",
    }
    print("__RESULT__" + json.dumps(result, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
