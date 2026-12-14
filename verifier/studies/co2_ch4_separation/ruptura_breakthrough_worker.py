#!/usr/bin/env python3
"""Run a nonlinear multicomponent CO2/CH4 fixed-bed solve with RUPTURA."""

from __future__ import annotations

import csv
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

from core import (R_GAS, assert_within, integrate_until, interpolated_crossing,
                  isotherm_loading, sha256_file)


HERE = Path(__file__).resolve().parent


def finite_list(values: np.ndarray) -> list[float]:
    return [float(value) for value in values]


def ruptura_isotherm(fit: dict) -> list[list[float | str]]:
    if fit.get("model", "Langmuir") == "Langmuir":
        return [["Langmuir", float(fit["q_sat_mol_per_kg"]),
                 float(fit["affinity_per_Pa"])]]
    if fit["model"] == "Quadratic":
        return [["Quadratic", float(fit["n_m_mol_per_kg"]),
                 float(fit["Ka_per_Pa"]), float(fit["Kb_per_Pa2"])]]
    raise ValueError(f"unsupported RUPTURA isotherm {fit.get('model')!r}")


def main() -> int:
    request = json.loads(sys.stdin.read())
    cache = HERE / "outputs" / "cache" / "matplotlib"
    cache.mkdir(parents=True, exist_ok=True)
    os.environ["MPLCONFIGDIR"] = str(cache)
    import ruptura

    temperature = float(request["temperature_K"])
    pressure = float(request["total_pressure_Pa"])
    y_co2_binary = float(request["bulk_fraction_CO2"])
    trace_inert = float(request.get("trace_inert_fraction", 1.0e-8))
    y_co2 = y_co2_binary * (1.0 - trace_inert)
    y_ch4 = (1.0 - y_co2_binary) * (1.0 - trace_inert)
    geometry = request["geometry"]
    length = float(geometry["column_length_m"])
    diameter = float(geometry["column_diameter_m"])
    velocity = float(geometry["entrance_velocity_m_per_s"])
    void_fraction = float(geometry["bed_void_fraction"])
    particle_density = float(geometry["particle_density_kg_per_m3"])
    mass_transfer = float(request["mass_transfer_coefficient_per_s"])
    dispersion = float(request["axial_dispersion_m2_per_s"])
    grid = int(request["grid_points"])
    dt_divisor = float(request.get("transit_time_steps", 160.0))
    fits = request["fits"]

    if not (0.0 < y_co2_binary < 1.0 and 0.0 < trace_inert < 1.0e-4):
        raise ValueError("feed fractions are outside the declared binary-plus-trace-carrier envelope")
    for component in ("CO2", "methane"):
        probe = isotherm_loading(pressure, fits[component])
        if not math.isfinite(probe) or probe <= 0.0:
            raise ValueError("isotherm must predict a finite positive loading")

    components = ruptura.Components([
        {
            "MoleculeName": "CO2",
            "GasPhaseMolFraction": y_co2,
            "isotherms": ruptura_isotherm(fits["CO2"]),
            "MassTransferCoefficient": mass_transfer,
            "AxialDispersionCoefficient": dispersion,
            "CarrierGas": False,
        },
        {
            "MoleculeName": "methane",
            "GasPhaseMolFraction": y_ch4,
            "isotherms": ruptura_isotherm(fits["methane"]),
            "MassTransferCoefficient": mass_transfer,
            "AxialDispersionCoefficient": dispersion,
            "CarrierGas": False,
        },
        {
            "MoleculeName": "trace_inert_numerical_carrier",
            "GasPhaseMolFraction": trace_inert,
            "isotherms": [],
            "MassTransferCoefficient": mass_transfer,
            "AxialDispersionCoefficient": dispersion,
            "CarrierGas": True,
        },
    ])

    transit = length / velocity
    operating_secants = []
    for component, fraction in (("CO2", y_co2), ("methane", y_ch4)):
        partial = fraction * pressure
        loading = isotherm_loading(partial, fits[component])
        operating_secants.append(loading / partial)
    sizing_retardation = 1.0 + ((1.0 - void_fraction) / void_fraction
                                * particle_density * R_GAS * temperature
                                * max(operating_secants))
    horizon = max(8.0 * transit, 1.8 * transit * sizing_retardation)
    dt = transit / dt_divisor
    steps = max(int(math.ceil(horizon / dt)), 1000)
    if steps > 200000:
        raise RuntimeError(
            f"requested refinement needs {steps} time steps, above the declared CPU budget"
        )
    write_every = max(steps // 3000, 1)
    model = ruptura.Breakthrough(
        components=components,
        DisplayName=str(request["label"]),
        Temperature=temperature,
        NumberOfTimeSteps=steps,
        NumberOfGridPoints=grid,
        PrintEvery=10 ** 9,
        WriteEvery=write_every,
        TotalPressure=pressure,
        ColumnVoidFraction=void_fraction,
        PressureGradient=0.0,
        ParticleDensity=particle_density,
        ColumnEntranceVelocity=velocity,
        ColumnLength=length,
        TimeStep=dt,
        PulseTime=None,
        MixturePredictionMethod="IAST",
    )
    data = np.asarray(model.compute(), dtype=float)
    if data.ndim != 3 or data.shape[2] != 23:
        raise RuntimeError(f"unexpected RUPTURA output shape {data.shape}")
    outlet = data[:, -1, :]
    times = finite_list(outlet[:, 1] * 60.0)
    velocity_out = finite_list(outlet[:, 3])
    total_pressure_out = finite_list(outlet[:, 4])
    ratio_co2 = finite_list(outlet[:, 8])
    ratio_ch4 = finite_list(outlet[:, 14])
    ratio_inert = finite_list(outlet[:, 20])
    y_co2_out = [max(value * y_co2, 0.0) for value in ratio_co2]
    y_ch4_out = [max(value * y_ch4, 0.0) for value in ratio_ch4]
    y_inert_out = [max(value * trace_inert, 0.0) for value in ratio_inert]

    crossings = {
        "CO2_t01_s": interpolated_crossing(times, ratio_co2, 0.01),
        "CO2_t05_s": interpolated_crossing(times, ratio_co2, 0.05),
        "CO2_t50_s": interpolated_crossing(times, ratio_co2, 0.50),
        "methane_t50_s": interpolated_crossing(times, ratio_ch4, 0.50),
    }
    cutoff = crossings["CO2_t05_s"]
    area = math.pi * (diameter / 2.0) ** 2
    # The lane contract and the RUPTURA retardation check interpret the supplied
    # entrance velocity as interstitial velocity.  Volumetric flow is therefore
    # epsilon*A*u, not A*u.
    inlet_molar_flow = area * void_fraction * velocity * pressure / (R_GAS * temperature)
    bed_mass = (1.0 - void_fraction) * particle_density * area * length
    process_metrics = None
    if cutoff is not None:
        inlet_co2 = inlet_molar_flow * y_co2 * cutoff
        inlet_ch4 = inlet_molar_flow * y_ch4 * cutoff
        outlet_co2_rate = [area * void_fraction * max(v, 0.0) * max(p, 0.0) * y /
                           (R_GAS * temperature)
                           for v, p, y in zip(velocity_out, total_pressure_out, y_co2_out)]
        outlet_ch4_rate = [area * void_fraction * max(v, 0.0) * max(p, 0.0) * y /
                           (R_GAS * temperature)
                           for v, p, y in zip(velocity_out, total_pressure_out, y_ch4_out)]
        outlet_co2 = integrate_until(times, outlet_co2_rate, cutoff)
        outlet_ch4 = integrate_until(times, outlet_ch4_rate, cutoff)
        captured_co2 = inlet_co2 - outlet_co2
        process_metrics = {
            "cutoff_definition": "stop when outlet CO2 reaches 5 percent of its feed mole fraction",
            "feed_mol_to_cutoff": inlet_molar_flow * cutoff,
            "CO2_fed_mol": inlet_co2,
            "CO2_out_mol": outlet_co2,
            "CO2_captured_mol": captured_co2,
            "dynamic_CO2_capacity_mol_per_kg_bed": captured_co2 / bed_mass,
            "methane_fed_mol": inlet_ch4,
            "methane_product_mol": outlet_ch4,
            "methane_recovery": outlet_ch4 / inlet_ch4 if inlet_ch4 > 0.0 else None,
            "methane_raffinate_purity_CO2_CH4_basis": (
                outlet_ch4 / (outlet_ch4 + outlet_co2)
                if outlet_ch4 + outlet_co2 > 0.0 else None),
            "bed_framework_mass_kg": bed_mass,
            "inlet_molar_flow_mol_per_s": inlet_molar_flow,
        }

    curve_path = assert_within(Path(request["curve_path"]), HERE)
    curve_path.parent.mkdir(parents=True, exist_ok=True)
    with curve_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow([
            "time_s", "outlet_velocity_m_per_s", "outlet_total_pressure_Pa",
            "CO2_outlet_over_feed", "methane_outlet_over_feed",
            "CO2_outlet_mole_fraction", "methane_outlet_mole_fraction",
            "trace_inert_outlet_mole_fraction",
        ])
        writer.writerows(zip(
            times, velocity_out, total_pressure_out, ratio_co2, ratio_ch4,
            y_co2_out, y_ch4_out, y_inert_out,
        ))

    fraction_sums = [a + b + c for a, b, c in zip(y_co2_out, y_ch4_out, y_inert_out)]
    result = {
        "ok": True,
        "engine": "RUPTURA",
        "engine_version": "1.0.4 (official iRASPA PyPI source build)",
        "solver": (
            "ruptura.Breakthrough.compute with two nonlinear adsorbates "
            f"({fits['CO2']['model']}, {fits['methane']['model']}) and IAST"
        ),
        "label": request["label"],
        "material": request["material"],
        "temperature_K": temperature,
        "total_pressure_Pa": pressure,
        "feed": {
            "requested_binary_fraction": {"CO2": y_co2_binary, "methane": 1.0 - y_co2_binary},
            "solver_fraction": {"CO2": y_co2, "methane": y_ch4,
                                "trace_inert_numerical_carrier": trace_inert},
            "trace_carrier_reason": (
                "RUPTURA Breakthrough requires exactly one carrier component; 1e-8 inert "
                "regularises that API while changing each binary fraction by less than 1e-8"
            ),
        },
        "initial_condition": {
            "gas_phase": (
                "RUPTURA initializes every interior grid point with pure "
                "trace_inert_numerical_carrier at the declared total pressure"
            ),
            "adsorbed_phase": "zero loading for every component",
            "boundary_switch": "the inlet is fixed to solver_fraction from time zero",
            "source": "RUPTURA Breakthrough::initialize",
            "interpretation": (
                "single adsorption-step breakthrough after an inert startup purge; "
                "not a cyclic steady-state bed"
            ),
        },
        "geometry": geometry,
        "isotherm_source": request["isotherm_source"],
        "fits": fits,
        "numerics": {
            "grid_points": grid,
            "time_step_s": dt,
            "time_steps": steps,
            "write_every": write_every,
            "saved_frames": int(data.shape[0]),
            "horizon_s": steps * dt,
            "transit_time_s": transit,
            "sizing_only_operating_secants_mol_per_kg_Pa": operating_secants,
            "sizing_only_retardation_estimate": sizing_retardation,
            "operating_secants_are_not_henry_constants": True,
        },
        "crossings": crossings,
        "process_metrics": process_metrics,
        "diagnostics": {
            "minimum_outlet_component_fraction": min(
                min(y_co2_out), min(y_ch4_out), min(y_inert_out)),
            "maximum_outlet_fraction_sum_deviation": max(
                abs(value - 1.0) for value in fraction_sums),
            "maximum_CO2_outlet_over_feed": max(ratio_co2),
            "maximum_methane_outlet_over_feed": max(ratio_ch4),
        },
        "curve_csv": str(curve_path.relative_to(HERE)),
        "curve_csv_sha256": sha256_file(curve_path),
    }
    print("__RESULT__" + json.dumps(result, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
