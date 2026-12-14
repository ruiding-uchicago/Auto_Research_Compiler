#!/usr/bin/env python3
"""Run application-specific registry validation for the selected catalyst design."""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path
from typing import Any

from config import ROOT
from io_utils import canonical_sha256, read_json, sha256_file, write_json


os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
LANE = ROOT.parents[1]
sys.path.insert(0, str(LANE / "src"))
from engines import default_request  # noqa: E402
from lane import run_one  # noqa: E402


EVIDENCE_DIR = ROOT / "outputs" / "candidate_lane_evidence"
BINDING_PATH = EVIDENCE_DIR / "application_bindings.json"
APPLICATION_VALIDATION_ENGINES = (
    "pmutt_thermo",
    "cantera_kinetics",
    "openpnm_transport",
    "pyscf_dft",
    "skfem_poisson",
)

R_GAS_J_PER_MOL_K = 8.31446261815324
FARADAY_J_PER_MOL_EV = 96485.33212331002
ENGINE_REFERENCE_TEMPERATURE_K = 300.0
ENGINE_DELTA_CP_J_PER_MOL_K = 31.0 - 29.1

# Spectroscopic constants are model inputs, not outputs of the catalyst workflow.
# They are kept here, named and exposed in application_bindings.json instead of being
# hidden in an opaque default request.
CO_SPECTROSCOPY = {
    "rotational_temperature_K": 2.766,
    "vibrational_wavenumber_cm-1": 2143.0,
    "vibrational_mode_count": 1,
    "linear_molecule": 1,
    "spin_degeneracy": 1,
    "rotational_symmetry_number": 1,
}
O2_SPECTROSCOPY = {
    "atom_a_atomic_number": 8,
    "atom_b_atomic_number": 8,
    "bond_length_angstrom": 1.2075,
    "functional_code": 1,
    "charge": 0,
    "unpaired_electrons": 2,
}
POROUS_SUPPORT_THERMAL_CONDUCTIVITY_W_PER_M_K = 1.5
OPENPNM_BASE_PORES = 61
SKFEM_BASE_REFINEMENT = 5


def _same_request(record: dict[str, Any], engine: str, params: dict[str, Any]) -> bool:
    return (
        record.get("engine", {}).get("id") == engine
        and record.get("request", {}).get("supplied") == params
        and record.get("verdict") == "supported"
    )


def _ensure_record(
    engine: str,
    params: dict[str, Any],
    filename: str,
    *,
    reuse: bool,
    timeout: float = 180.0,
) -> Path:
    path = EVIDENCE_DIR / filename
    if reuse and path.is_file():
        record = read_json(path)
        if _same_request(record, engine, params):
            return path
    record = run_one(engine, params, timeout=timeout)
    if record.get("verdict") != "supported":
        raise RuntimeError(
            f"application evidence {engine} was not supported: {record.get('verdict')}"
        )
    write_json(path, record)
    return path


def _retained(path: str, json_path: str, value: Any) -> dict[str, Any]:
    return {
        "kind": "retained_output",
        "record_path": path,
        "json_path": json_path,
        "value": value,
    }


def _constant(identifier: str, value: Any, basis: str) -> dict[str, Any]:
    return {
        "kind": "declared_model_constant",
        "identifier": identifier,
        "value": value,
        "basis": basis,
    }


def _binding(
    result_value: Any,
    derivation: str,
    *dependencies: dict[str, Any],
) -> dict[str, Any]:
    return {
        "result_value": result_value,
        "derivation": derivation,
        "dependencies": list(dependencies),
    }


def _secondary(record: dict[str, Any], name: str) -> float:
    matches = [
        item for item in record.get("secondary_observables", [])
        if item.get("name") == name
    ]
    if len(matches) != 1:
        raise RuntimeError(f"expected exactly one {name!r} secondary observable")
    return float(matches[0]["value"])


def derive_application_requests() -> dict[str, Any]:
    """Map retained Pd(111) design outputs into five registry-engine requests."""
    reactor_path = "outputs/reactor_design.json"
    thermo_path = "outputs/cantera_thermo.json"
    micro_path = "outputs/microkinetic_records/Pd111.json"
    reactor = read_json(ROOT / reactor_path)
    thermo = read_json(ROOT / thermo_path)
    micro = read_json(ROOT / micro_path)
    selected = reactor.get("selected")
    if not selected or selected.get("candidate") != "Pd":
        raise RuntimeError("application evidence requires the retained selected Pd design")
    if micro.get("energetics", {}).get("metal") != "Pd":
        raise RuntimeError("the retained microkinetic source is not the Pd record")

    temperature = float(micro["temperature_K"])
    pressure = float(thermo["pressure_Pa"])
    feed = thermo["mole_fractions"]
    particle_diameter = float(selected["particle_diameter_m"])
    target_length = float(selected["target_length_m"])
    superficial_velocity = float(selected["superficial_velocity_m_per_s"])
    target_conversion = 0.9
    superficial_residence_time = target_length / superficial_velocity

    # pMuTT: a CO ideal-gas statistical-mechanics replay at the selected reactor
    # temperature. Molecular mass comes from the retained Cantera state; the remaining
    # spectroscopic constants are explicit fixed inputs for CO.
    pmutt_params = {
        "temperature_K": temperature,
        "molecular_mass_amu": float(thermo["molecular_weight_kg_per_kmol"]["CO"]),
        **CO_SPECTROSCOPY,
    }
    pmutt_bindings = {
        "temperature_K": _binding(
            temperature,
            "identity: selected Pd microkinetic temperature",
            _retained(micro_path, "temperature_K", temperature),
        ),
        "molecular_mass_amu": _binding(
            pmutt_params["molecular_mass_amu"],
            "kg/kmol is numerically equal to amu per molecule",
            _retained(
                thermo_path,
                "molecular_weight_kg_per_kmol.CO",
                pmutt_params["molecular_mass_amu"],
            ),
        ),
    }
    for key, value in CO_SPECTROSCOPY.items():
        pmutt_bindings[key] = _binding(
            value,
            "identity: declared CO gas-phase spectroscopy input",
            _constant(
                f"CO.{key}",
                value,
                "CO X1Sigma+ rigid-rotor/harmonic-oscillator validation model",
            ),
        )

    # Cantera: replay the selected mechanism's isolated CO adsorption equilibrium as a
    # one-to-one A<=>B analogue (A=CO(g)+*, B=CO*). This is intentionally not represented
    # as the full three-step surface mechanism. The engine's h0/s0 are defined at 300 K,
    # so the selected 500 K adsorption proxy is back-transformed using its declared
    # constant heat-capacity difference before submission.
    k1_equilibrium = float(micro["rate_constants"]["K1_CO_adsorption"])
    adsorption_e_eV = float(micro["energetics"]["adsorption_CO_eV"])
    delta_h_at_selected_T = adsorption_e_eV * FARADAY_J_PER_MOL_EV
    delta_g_at_selected_T = -R_GAS_J_PER_MOL_K * temperature * math.log(k1_equilibrium)
    delta_s_at_selected_T = (
        delta_h_at_selected_T - delta_g_at_selected_T
    ) / temperature
    delta_h_at_300 = delta_h_at_selected_T - ENGINE_DELTA_CP_J_PER_MOL_K * (
        temperature - ENGINE_REFERENCE_TEMPERATURE_K
    )
    delta_s_at_300 = delta_s_at_selected_T - ENGINE_DELTA_CP_J_PER_MOL_K * math.log(
        temperature / ENGINE_REFERENCE_TEMPERATURE_K
    )
    inlet_co_fraction_among_co_co2 = float(feed["CO"]) / (
        float(feed["CO"]) + float(feed["CO2"])
    )
    k1_forward = float(micro["rate_constants"]["k1_forward_per_s"])
    cantera_params = {
        "temperature_K": temperature,
        "pressure_Pa": pressure,
        "pre_exponential_A": k1_forward,
        "temperature_exponent": 0.0,
        "activation_energy_J_per_mol": 0.0,
        "delta_h_J_per_mol": delta_h_at_300,
        "delta_s_J_per_mol_K": delta_s_at_300,
        "inlet_mole_fraction_A": inlet_co_fraction_among_co_co2,
        "residence_time_s": superficial_residence_time,
    }
    cantera_bindings = {
        "temperature_K": _binding(
            temperature,
            "identity: selected Pd microkinetic temperature",
            _retained(micro_path, "temperature_K", temperature),
        ),
        "pressure_Pa": _binding(
            pressure,
            "identity: selected reactor pressure",
            _retained(thermo_path, "pressure_Pa", pressure),
        ),
        "pre_exponential_A": _binding(
            k1_forward,
            "Ea=0 and b=0, so A reproduces the selected CO-adsorption forward rate",
            _retained(micro_path, "rate_constants.k1_forward_per_s", k1_forward),
        ),
        "temperature_exponent": _binding(
            0.0,
            "selected CO adsorption replay uses the retained temperature-point rate",
            _constant("CO_adsorption.temperature_exponent", 0.0, "local 500 K replay"),
        ),
        "activation_energy_J_per_mol": _binding(
            0.0,
            "identity: selected microkinetic CO adsorption is barrierless",
            _constant("CO_adsorption.forward_barrier_J_per_mol", 0.0, "selected mechanism"),
        ),
        "delta_h_J_per_mol": _binding(
            delta_h_at_300,
            "convert selected CO adsorption eV to J/mol, then back-transform from selected T to the engine 300 K reference using DeltaCp=1.9 J/(mol K)",
            _retained(micro_path, "energetics.adsorption_CO_eV", adsorption_e_eV),
            _constant("eV_to_J_per_mol", FARADAY_J_PER_MOL_EV, "CODATA Faraday conversion"),
            _constant("cantera_analogue.delta_cp_J_per_mol_K", ENGINE_DELTA_CP_J_PER_MOL_K, "worker constant-cp species difference"),
        ),
        "delta_s_J_per_mol_K": _binding(
            delta_s_at_300,
            "derive DeltaG=-RT ln(K1), infer DeltaS at selected T, then back-transform to 300 K",
            _retained(micro_path, "rate_constants.K1_CO_adsorption", k1_equilibrium),
            _retained(micro_path, "energetics.adsorption_CO_eV", adsorption_e_eV),
            _constant("gas_constant_J_per_mol_K", R_GAS_J_PER_MOL_K, "CODATA molar gas constant"),
            _constant("cantera_analogue.delta_cp_J_per_mol_K", ENGINE_DELTA_CP_J_PER_MOL_K, "worker constant-cp species difference"),
        ),
        "inlet_mole_fraction_A": _binding(
            inlet_co_fraction_among_co_co2,
            "CO/(CO+CO2): normalize the selected feed onto the analogue's A/B subspace",
            _retained(thermo_path, "mole_fractions.CO", float(feed["CO"])),
            _retained(thermo_path, "mole_fractions.CO2", float(feed["CO2"])),
        ),
        "residence_time_s": _binding(
            superficial_residence_time,
            "selected target bed length divided by selected superficial velocity",
            _retained(reactor_path, "selected.target_length_m", target_length),
            _retained(
                reactor_path,
                "selected.superficial_velocity_m_per_s",
                superficial_velocity,
            ),
        ),
    }

    # OpenPNM: reaction-diffusion screen across the selected pellet radius. The sink is a
    # packed-bed apparent first-order rate inferred from the selected conversion and
    # superficial space time, not a claim of a pore-scale Langmuir-Hinshelwood law.
    pellet_radius = 0.5 * particle_diameter
    pellet_area = math.pi * pellet_radius**2
    co_diffusivity = float(thermo["mix_diffusivity_m2_per_s"]["CO"])
    inlet_co_concentration = float(feed["CO"]) * pressure / (
        R_GAS_J_PER_MOL_K * temperature
    )
    outlet_co_concentration = inlet_co_concentration * (1.0 - target_conversion)
    apparent_rate_constant = -math.log(1.0 - target_conversion) / superficial_residence_time
    openpnm_params = {
        "length_m": pellet_radius,
        "area_m2": pellet_area,
        "diffusivity_m2_per_s": co_diffusivity,
        "inlet_concentration_mol_per_m3": inlet_co_concentration,
        "outlet_concentration_mol_per_m3": outlet_co_concentration,
        "rate_constant_per_s": apparent_rate_constant,
        "n_pores": OPENPNM_BASE_PORES,
    }
    openpnm_bindings = {
        "length_m": _binding(
            pellet_radius,
            "half the selected catalyst-particle diameter",
            _retained(reactor_path, "selected.particle_diameter_m", particle_diameter),
        ),
        "area_m2": _binding(
            pellet_area,
            "pi times the square of the selected particle radius",
            _retained(reactor_path, "selected.particle_diameter_m", particle_diameter),
            _constant("pi", math.pi, "circle cross-section"),
        ),
        "diffusivity_m2_per_s": _binding(
            co_diffusivity,
            "identity: Cantera CO mixture diffusivity at the selected feed state",
            _retained(thermo_path, "mix_diffusivity_m2_per_s.CO", co_diffusivity),
        ),
        "inlet_concentration_mol_per_m3": _binding(
            inlet_co_concentration,
            "ideal-gas CO concentration y_CO*P/(R*T) at the selected inlet",
            _retained(thermo_path, "mole_fractions.CO", float(feed["CO"])),
            _retained(thermo_path, "pressure_Pa", pressure),
            _retained(thermo_path, "temperature_K", temperature),
            _constant("gas_constant_J_per_mol_K", R_GAS_J_PER_MOL_K, "ideal-gas conversion"),
        ),
        "outlet_concentration_mol_per_m3": _binding(
            outlet_co_concentration,
            "selected inlet concentration multiplied by one minus target conversion",
            _retained(thermo_path, "mole_fractions.CO", float(feed["CO"])),
            _retained(reactor_path, "selected.target_design_gates.target_conversion_reached", True),
            _constant("target_CO_conversion", target_conversion, "study design target"),
        ),
        "rate_constant_per_s": _binding(
            apparent_rate_constant,
            "-ln(1-X_target)/(L_target/u_selected), an apparent packed-bed first-order scale",
            _retained(reactor_path, "selected.target_length_m", target_length),
            _retained(
                reactor_path,
                "selected.superficial_velocity_m_per_s",
                superficial_velocity,
            ),
            _constant("target_CO_conversion", target_conversion, "study design target"),
        ),
        "n_pores": _binding(
            OPENPNM_BASE_PORES,
            "declared base resolution; the engine independently refines to 121 and 241 pores",
            _constant("openpnm.base_pores", OPENPNM_BASE_PORES, "three-level mesh ladder"),
        ),
    }

    # PySCF: an explicit PBE/def2-SVP-to-TZVP triplet O2 gas-reference check for the O2
    # reactant in the selected feed. It is not periodic Pd slab calibration.
    pyscf_params = dict(O2_SPECTROSCOPY)
    pyscf_bindings = {
        key: _binding(
            value,
            "identity: O2 X3Sigma-g gas-reference input selected because O2 is a nonzero reactant in the retained feed",
            _retained(thermo_path, "mole_fractions.O2", float(feed["O2"])),
            _constant(f"O2.{key}", value, "O2 X3Sigma-g spectroscopic/electronic-state definition"),
        )
        for key, value in O2_SPECTROSCOPY.items()
    }

    # scikit-fem: local pellet heat-release screen. Heat generation is the selected
    # converted-CO productivity times the magnitude of the retained overall reaction
    # enthalpy. A support-like conductivity is explicit; this is not an adiabatic bed.
    h = thermo["standard_enthalpy_J_per_mol"]
    overall_delta_h = float(h["CO2"]) - float(h["CO"]) - 0.5 * float(h["O2"])
    productivity = float(selected["converted_CO_productivity_mol_per_m3_bed_s"])
    heat_source_density = productivity * abs(overall_delta_h)
    skfem_params = {
        "width_m": particle_diameter,
        "height_m": particle_diameter,
        "thermal_conductivity_W_per_m_K": POROUS_SUPPORT_THERMAL_CONDUCTIVITY_W_PER_M_K,
        "source_density": heat_source_density,
        "refinement_level": SKFEM_BASE_REFINEMENT,
    }
    skfem_bindings = {
        "width_m": _binding(
            particle_diameter,
            "identity: selected catalyst-particle diameter",
            _retained(reactor_path, "selected.particle_diameter_m", particle_diameter),
        ),
        "height_m": _binding(
            particle_diameter,
            "square local cross-section with side equal to selected particle diameter",
            _retained(reactor_path, "selected.particle_diameter_m", particle_diameter),
        ),
        "thermal_conductivity_W_per_m_K": _binding(
            POROUS_SUPPORT_THERMAL_CONDUCTIVITY_W_PER_M_K,
            "declared conservative support-like conductivity scenario",
            _constant(
                "porous_support.thermal_conductivity_W_per_m_K",
                POROUS_SUPPORT_THERMAL_CONDUCTIVITY_W_PER_M_K,
                "application scenario; replace with measured pellet conductivity",
            ),
        ),
        "source_density": _binding(
            heat_source_density,
            "selected converted-CO productivity times |DeltaH_CO+0.5O2_to_CO2|",
            _retained(
                reactor_path,
                "selected.converted_CO_productivity_mol_per_m3_bed_s",
                productivity,
            ),
            _retained(thermo_path, "standard_enthalpy_J_per_mol.CO", float(h["CO"])),
            _retained(thermo_path, "standard_enthalpy_J_per_mol.O2", float(h["O2"])),
            _retained(thermo_path, "standard_enthalpy_J_per_mol.CO2", float(h["CO2"])),
        ),
        "refinement_level": _binding(
            SKFEM_BASE_REFINEMENT,
            "declared base mesh; the engine independently runs levels 5, 6 and 7",
            _constant("skfem.base_refinement", SKFEM_BASE_REFINEMENT, "three-level FEM ladder"),
        ),
    }

    engines = {
        "pmutt_thermo": {
            "application_relevance": "CO ideal-gas Cp and entropy at the selected 500 K Pd(111) reactor state, cross-checked against retained Cantera CO thermochemistry.",
            "scope_boundary": "One-frequency rigid-rotor/harmonic CO model only; it does not add adsorbate free energies to the selection score.",
            "request_parameters": pmutt_params,
            "input_bindings": pmutt_bindings,
            "validation_target": {
                "quantity": "CO entropy at selected temperature",
                "reference_path": thermo_path,
                "reference_json_path": "standard_entropy_J_per_mol_K.CO",
                "reference_value": float(thermo["standard_entropy_J_per_mol_K"]["CO"]),
                "absolute_tolerance_J_per_mol_K": 1.0,
            },
        },
        "cantera_kinetics": {
            "application_relevance": "Independent Cantera replay of the selected Pd(111) mechanism's isolated reversible CO(g)+* <=> CO* step at the selected reactor state.",
            "scope_boundary": "A/B denotes only the isolated CO adsorption analogue. This single first-order reaction is not the three-step surface mechanism and is excluded from catalyst scoring.",
            "request_parameters": cantera_params,
            "input_bindings": cantera_bindings,
            "validation_target": {
                "quantity": "CO adsorption equilibrium constant",
                "reference_path": micro_path,
                "reference_json_path": "rate_constants.K1_CO_adsorption",
                "reference_value": k1_equilibrium,
                "relative_tolerance": 1.0e-9,
            },
        },
        "openpnm_transport": {
            "application_relevance": "Selected 2 mm Pd catalyst-particle reaction-diffusion stress test using the selected feed, CO diffusivity, conversion target and packed-bed space time.",
            "scope_boundary": "Straight-through one-dimensional two-Dirichlet network with an apparent first-order sink; no pellet porosity, tortuosity or coverage law is inferred.",
            "request_parameters": openpnm_params,
            "input_bindings": openpnm_bindings,
            "validation_target": {
                "quantity": "positive finite selected-pellet reaction-diffusion response",
                "expected_thiele_modulus_range": [0.0, 1.0],
            },
        },
        "pyscf_dft": {
            "application_relevance": "PBE double/triple-zeta gas-phase triplet O2 bond check for the O2 reactant used by the selected Pd(111) oxidation design.",
            "scope_boundary": "Gas-phase O2 reference only; this does not replace matched periodic Pd slab or transition-state DFT.",
            "request_parameters": pyscf_params,
            "input_bindings": pyscf_bindings,
            "validation_target": {
                "quantity": "O2 X3Sigma-g binding energy",
                "spectroscopic_De_eV": 5.2132,
                "maximum_relative_deviation": 0.25,
            },
        },
        "skfem_poisson": {
            "application_relevance": "Steady local heat-release screen across the selected Pd catalyst-particle diameter using selected reactor productivity and CO-oxidation enthalpy.",
            "scope_boundary": "Zero-temperature-rise boundaries and uniform source on a square pellet cross-section; not a full non-isothermal packed-bed model.",
            "request_parameters": skfem_params,
            "input_bindings": skfem_bindings,
            "validation_target": {
                "quantity": "local pellet temperature rise",
                "maximum_temperature_rise_K": 0.1,
            },
        },
    }
    return {
        "schema": "catalysis_v2.application_evidence_derivation.v1",
        "selected_design_snapshot": {
            "catalyst": selected["candidate"],
            "surface": "Pd(111)",
            "reaction": "CO(g) + 0.5 O2(g) -> CO2(g)",
            "temperature_K": temperature,
            "pressure_Pa": pressure,
            "feed_mole_fractions": feed,
            "particle_diameter_m": particle_diameter,
            "superficial_velocity_m_per_s": superficial_velocity,
            "target_length_m": target_length,
            "target_CO_conversion": target_conversion,
            "converted_CO_productivity_mol_per_m3_bed_s": productivity,
        },
        "upstream_records": {
            path: {"sha256": sha256_file(ROOT / path)}
            for path in (reactor_path, thermo_path, micro_path)
        },
        "mapping_policy": (
            "Every request is tied to the retained selected Pd design. Declared molecular, "
            "mesh and support constants remain explicit dependencies; no registry default "
            "request is accepted as application evidence."
        ),
        "engines": engines,
    }


def _validate_application_result(
    engine: str,
    record: dict[str, Any],
    spec: dict[str, Any],
) -> dict[str, Any]:
    if record.get("request", {}).get("supplied") != spec["request_parameters"]:
        raise RuntimeError(f"{engine} retained request differs from derived application request")
    if spec["request_parameters"] == default_request(engine):
        raise RuntimeError(f"{engine} application evidence cannot use the registry default")

    if engine == "pmutt_thermo":
        value = _secondary(record, "entropy_J_per_mol_K")
        target = float(spec["validation_target"]["reference_value"])
        passed = abs(value - target) <= float(
            spec["validation_target"]["absolute_tolerance_J_per_mol_K"]
        )
        detail = {"computed_J_per_mol_K": value, "reference_J_per_mol_K": target}
    elif engine == "cantera_kinetics":
        value = _secondary(record, "equilibrium_constant_Kc")
        target = float(spec["validation_target"]["reference_value"])
        relative_error = abs(value - target) / max(abs(target), 1.0e-300)
        passed = relative_error <= float(spec["validation_target"]["relative_tolerance"])
        detail = {"computed_Kc": value, "reference_K1": target, "relative_error": relative_error}
    elif engine == "openpnm_transport":
        value = _secondary(record, "thiele_modulus")
        low, high = spec["validation_target"]["expected_thiele_modulus_range"]
        passed = float(low) < value < float(high)
        detail = {"thiele_modulus": value, "expected_open_interval": [low, high]}
    elif engine == "pyscf_dft":
        value = float(record["observable"]["value"])
        target = float(spec["validation_target"]["spectroscopic_De_eV"])
        relative_error = abs(value - target) / target
        passed = relative_error <= float(
            spec["validation_target"]["maximum_relative_deviation"]
        )
        detail = {"computed_De_eV": value, "spectroscopic_De_eV": target, "relative_error": relative_error}
    elif engine == "skfem_poisson":
        value = float(record["observable"]["value"])
        limit = float(spec["validation_target"]["maximum_temperature_rise_K"])
        passed = 0.0 < value < limit
        detail = {"computed_temperature_rise_K": value, "maximum_temperature_rise_K": limit}
    else:  # pragma: no cover - guarded by APPLICATION_VALIDATION_ENGINES
        raise KeyError(engine)
    if not passed:
        raise RuntimeError(f"{engine} application validation target failed: {detail}")
    return {"passed": True, **detail}


def run_candidate_lane_evidence(*, reuse: bool = True) -> dict[str, dict[str, Any]]:
    """Run five selected-design validations and return hashed evidence locators."""
    os.environ.setdefault("TMPDIR", str(ROOT / "tmp"))
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    uma_path = ROOT / "outputs" / "surface_records" / "Pd111_CO.json"
    uma_record = read_json(uma_path)
    if (
        uma_record.get("engine", {}).get("id") != "uma_surface"
        or uma_record.get("verdict") != "supported"
    ):
        raise RuntimeError("the retained Pd UMA surface record is not a supported registry result")

    derivation = derive_application_requests()
    records: dict[str, Path] = {}
    for engine in APPLICATION_VALIDATION_ENGINES:
        records[engine] = _ensure_record(
            engine,
            derivation["engines"][engine]["request_parameters"],
            f"{engine}.json",
            reuse=reuse,
            timeout=600.0 if engine == "pyscf_dft" else 300.0,
        )

    binding_document = dict(derivation)
    for engine, path in records.items():
        record = read_json(path)
        default = default_request(engine)
        params = binding_document["engines"][engine]["request_parameters"]
        binding_document["engines"][engine].update({
            "default_request": default,
            "non_default_parameters": sorted(
                key for key, value in params.items() if default.get(key) != value
            ),
            "record_path": str(path.relative_to(ROOT)),
            "record_file_hash": sha256_file(path),
            "application_request_sha256": record.get("request_sha256"),
            "application_validation": _validate_application_result(
                engine, record, binding_document["engines"][engine]
            ),
        })
    binding_document["canonical_result_sha256"] = canonical_sha256(binding_document)
    write_json(BINDING_PATH, binding_document)
    binding_hash = sha256_file(BINDING_PATH)

    descriptors: dict[str, dict[str, Any]] = {
        "uma_surface": {
            "record_path": str(uma_path.relative_to(ROOT)),
            "file_hash": sha256_file(uma_path),
        }
    }
    for engine, path in records.items():
        record = read_json(path)
        spec = binding_document["engines"][engine]
        descriptors[engine] = {
            "record_path": str(path.relative_to(ROOT)),
            "file_hash": sha256_file(path),
            "application_relevance": spec["application_relevance"],
            "application_request_parameters": spec["request_parameters"],
            "application_request_sha256": record.get("request_sha256"),
            "input_binding_record_path": str(BINDING_PATH.relative_to(ROOT)),
            "input_binding_file_hash": binding_hash,
        }
    return descriptors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="rerun all five application validations even when requests are unchanged",
    )
    args = parser.parse_args()
    records = run_candidate_lane_evidence(reuse=not args.refresh)
    print(json.dumps(records, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
