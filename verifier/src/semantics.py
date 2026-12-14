#!/usr/bin/env python3
"""Machine-readable physical semantics for engine inputs and outputs.

Names and dimensions are not sufficient to connect two solvers.  A Henry-limit
slope and a finite-pressure secant coefficient have the same dimensions, as do
an electronic adsorption energy and an adsorption enthalpy, but neither pair is
interchangeable.  This module gives every quantity a fail-closed identity and
curates the small set of cross-engine handoffs that are actually justified.

Uncurated quantities receive an engine-local identity.  They remain visible to
the router but cannot be connected automatically merely because their units
match.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Any


_TOKEN = re.compile(r"[^a-z0-9]+")


def _slug(value: str) -> str:
    return _TOKEN.sub("_", value.lower()).strip("_") or "unnamed"


def _record(
    quantity_id: str,
    definition: str,
    *,
    basis: str,
    normalization: str = "not_applicable",
    thermodynamic_level: str = "not_applicable",
    state_variables: tuple[str, ...] = (),
    context_requirements: tuple[str, ...] = (),
) -> dict[str, Any]:
    return {
        "quantity_id": quantity_id,
        "definition": definition,
        "basis": basis,
        "normalization": normalization,
        "thermodynamic_level": thermodynamic_level,
        "state_variables": list(state_variables),
        "context_requirements": list(context_requirements),
    }


# Only entries that have a scientifically useful cross-engine interpretation belong
# here.  Everything else is intentionally engine-local.
OUTPUT_SEMANTICS: dict[tuple[str, str], dict[str, Any]] = {
    ("solcore_optics", "spectral_Jsc_A_per_m2"): _record(
        "photovoltaic.short_circuit_current_density",
        "Short-circuit current density obtained by integrating the declared optical absorption and photon flux.",
        basis="generated current density at short circuit",
        normalization="per_device_area",
        state_variables=("wavelength_min_nm", "wavelength_max_nm", "collection_efficiency"),
        context_requirements=("same illumination spectrum", "same collection convention"),
    ),
    ("ngspice_circuit", "short_circuit_current_density"): _record(
        "photovoltaic.short_circuit_current_density",
        "Short-circuit current density of the solved two-diode circuit.",
        basis="terminal current density at zero voltage",
        normalization="per_device_area",
        state_variables=("temperature_K",),
        context_requirements=("same sign convention",),
    ),
    ("pygaps_isotherm", "henry_constant_A"): _record(
        "adsorption.zero_pressure_henry_slope.component_a",
        "The P->0 derivative dq_A/dp of the declared pure-component Langmuir isotherm.",
        basis="zero_pressure_tangent",
        normalization="per_kg_adsorbent",
        thermodynamic_level="equilibrium_isotherm",
        state_variables=("temperature_K",),
        context_requirements=("same adsorbent", "same component"),
    ),
    ("pygaps_isotherm", "henry_constant_B"): _record(
        "adsorption.zero_pressure_henry_slope.component_b",
        "The P->0 derivative dq_B/dp of the declared pure-component Langmuir isotherm.",
        basis="zero_pressure_tangent",
        normalization="per_kg_adsorbent",
        thermodynamic_level="equilibrium_isotherm",
        state_variables=("temperature_K",),
        context_requirements=("same adsorbent", "same component"),
    ),
    ("pygaps_isotherm", "operating_secant_coefficient_A"): _record(
        "adsorption.operating_secant_coefficient.component_a",
        "Finite-state mixture loading q_A divided by the component partial pressure y_A P.",
        basis="finite_pressure_secant",
        normalization="per_kg_adsorbent",
        thermodynamic_level="equilibrium_isotherm",
        state_variables=("temperature_K", "total_pressure_bar", "bulk_fraction_A"),
        context_requirements=("same adsorbent", "same component", "same operating state"),
    ),
    ("pygaps_isotherm", "operating_secant_coefficient_B"): _record(
        "adsorption.operating_secant_coefficient.component_b",
        "Finite-state mixture loading q_B divided by the component partial pressure y_B P.",
        basis="finite_pressure_secant",
        normalization="per_kg_adsorbent",
        thermodynamic_level="equilibrium_isotherm",
        state_variables=("temperature_K", "total_pressure_bar", "bulk_fraction_A"),
        context_requirements=("same adsorbent", "same component", "same operating state"),
    ),
    ("pygaps_isotherm", "iast_loading_A"): _record(
        "adsorption.equilibrium_loading.component_a",
        "IAST mixture loading of component A at the declared bulk state.",
        basis="finite_pressure_mixture_equilibrium",
        normalization="per_kg_adsorbent",
        thermodynamic_level="equilibrium_isotherm",
        state_variables=("temperature_K", "total_pressure_bar", "bulk_fraction_A"),
        context_requirements=("same adsorbent", "same component", "same operating state"),
    ),
    ("pygaps_isotherm", "iast_loading_B"): _record(
        "adsorption.equilibrium_loading.component_b",
        "IAST mixture loading of component B at the declared bulk state.",
        basis="finite_pressure_mixture_equilibrium",
        normalization="per_kg_adsorbent",
        thermodynamic_level="equilibrium_isotherm",
        state_variables=("temperature_K", "total_pressure_bar", "bulk_fraction_A"),
        context_requirements=("same adsorbent", "same component", "same operating state"),
    ),
    ("pygaps_isotherm", "total_mixture_loading_at_state"): _record(
        "adsorption.total_equilibrium_loading",
        "Sum of the two IAST component loadings at the declared bulk state.",
        basis="finite_pressure_mixture_equilibrium",
        normalization="per_kg_adsorbent",
        thermodynamic_level="equilibrium_isotherm",
        state_variables=("temperature_K", "total_pressure_bar", "bulk_fraction_A"),
        context_requirements=("same adsorbent", "same mixture", "same operating state"),
    ),
    ("raspa3_gcmc", "loading_mol_per_kg_framework"): _record(
        "adsorption.equilibrium_loading.component_a",
        "Grand-canonical equilibrium loading converted to moles per kilogram of framework.",
        basis="finite_pressure_single_component_equilibrium",
        normalization="per_kg_framework",
        thermodynamic_level="statistical_mechanical_equilibrium",
        state_variables=("temperature_K", "pressure_Pa"),
        context_requirements=("same framework", "same adsorbate", "same operating state"),
    ),
    ("uma_surface", "adsorption_energy_eV"): _record(
        "surface.adsorption_electronic_energy",
        "Electronic energy E(slab+adsorbate)-E(slab)-E(gas reference) from the UMA OC20 surface.",
        basis="fixed_reference_electronic_energy_difference",
        normalization="per_adsorbate",
        thermodynamic_level="electronic_energy_0K",
        context_requirements=("same surface", "same adsorbate", "same gas reference"),
    ),
    ("uma_surface", "adsorption_energy_kJ_per_mol"): _record(
        "surface.adsorption_electronic_energy",
        "Molar conversion of the UMA electronic adsorption energy; no ZPE, thermal, or entropic correction is included.",
        basis="fixed_reference_electronic_energy_difference",
        normalization="per_mole_adsorbate",
        thermodynamic_level="electronic_energy_0K",
        context_requirements=("same surface", "same adsorbate", "same gas reference"),
    ),
    ("uma_interaction", "interaction_energy_kcal_per_mol"): _record(
        "molecular.interaction_electronic_energy",
        "Supermolecular electronic interaction energy of the declared rigid fragments.",
        basis="dimer_minus_isolated_fragments",
        normalization="per_mole_complex",
        thermodynamic_level="electronic_energy_0K",
        context_requirements=("same geometry", "same fragments", "same charge and spin"),
    ),
    ("xtb_molecular", "interaction_energy_kcal_per_mol"): _record(
        "molecular.interaction_electronic_energy",
        "GFN-xTB supermolecular interaction energy of the declared rigid fragments.",
        basis="dimer_minus_isolated_fragments",
        normalization="per_mole_complex",
        thermodynamic_level="electronic_energy_0K",
        context_requirements=("same geometry", "same fragments", "same charge and spin"),
    ),
    ("uma_complex", "gas_phase_frozen_fragment_interaction_energy_eV"): _record(
        "molecular.uma_frozen_fragment_interaction_electronic_energy",
        "UMA gas-phase frozen-fragment electronic interaction energy of the declared complex.",
        basis="dimer_minus_frozen_isolated_fragments",
        normalization="per_complex",
        thermodynamic_level="electronic_energy_0K",
        context_requirements=("same geometry", "same fragments", "same charge and spin"),
    ),
    ("xtb_complex", "gas_phase_frozen_fragment_interaction_energy_eV"): _record(
        "molecular.gfn2_xtb_frozen_fragment_interaction_electronic_energy",
        "GFN2-xTB gas-phase frozen-fragment electronic interaction energy at the aqueous-refined geometry.",
        basis="dimer_minus_frozen_isolated_fragments",
        normalization="per_complex",
        thermodynamic_level="electronic_energy_0K",
        context_requirements=("same geometry", "same fragments", "same charge and spin"),
    ),
    ("xtb_complex", "aqueous_frozen_fragment_interaction_energy_eV"): _record(
        "molecular.implicit_solvent_interaction_energy",
        "GFN2-xTB/ALPB-water frozen-fragment interaction energy at the aqueous-refined geometry.",
        basis="dimer_minus_frozen_isolated_fragments_with_implicit_solvation",
        normalization="per_complex",
        thermodynamic_level="electronic_plus_implicit_solvation_model",
        context_requirements=("same geometry", "same fragments", "same solvent model"),
    ),
    ("xtb_complex", "aqueous_pose_sensitivity_half_width_eV"): _record(
        "uncertainty.molecular_implicit_solvent_interaction.pose_half_width",
        "Half of the observed interaction-energy spread under the declared contact-axis pose perturbation.",
        basis="pose_sensitivity_half_width",
        normalization="per_complex",
        thermodynamic_level="electronic_plus_implicit_solvation_model",
        context_requirements=("same geometry", "same fragments", "same solvent model"),
    ),
    ("pyscf_complex", "gas_phase_counterpoise_interaction_energy_eV"): _record(
        "molecular.counterpoise_dft_frozen_fragment_interaction_electronic_energy",
        "Gas-phase Boys-Bernardi counterpoise electronic interaction energy at the supplied frozen geometry.",
        basis="counterpoise_dimer_minus_frozen_isolated_fragments",
        normalization="per_complex",
        thermodynamic_level="electronic_energy_0K",
        context_requirements=("same geometry", "same fragments", "same charge and spin"),
    ),
    ("pyscf_complex", "basis_refinement_half_width_eV"): _record(
        "uncertainty.molecular_electronic_interaction.basis_half_width",
        "Half of the observed counterpoise interaction-energy spread across the basis ladder.",
        basis="basis_refinement_half_width",
        normalization="per_complex",
        thermodynamic_level="electronic_energy_0K",
        context_requirements=("same geometry", "same fragments", "same charge and spin"),
    ),
    ("binding_delta", "delta_corrected_implicit_water_interaction_energy_eV"): _record(
        "molecular.delta_corrected_implicit_solvent_interaction_energy",
        "Implicit-water interaction energy corrected by a same-geometry DFT-minus-xTB gas-phase electronic delta.",
        basis="xtb_implicit_solvent_plus_same_geometry_electronic_delta",
        normalization="per_complex",
        thermodynamic_level="electronic_plus_implicit_solvation_model",
        context_requirements=("same geometry", "same fragments", "same solvent model"),
    ),
    ("binding_delta", "total_conservative_half_width_eV"): _record(
        "uncertainty.molecular_delta_corrected_interaction.total_half_width",
        "Conservative total half-width of the delta-corrected implicit-solvent interaction.",
        basis="linear_sum_model_discrepancy_half_width",
        normalization="per_complex",
        thermodynamic_level="electronic_plus_implicit_solvation_model",
        context_requirements=("same geometry", "same fragments", "same solvent model"),
    ),
    ("competitive_binding", "pfoa_fractional_site_occupancy"): _record(
        "binding.competitive_fractional_occupancy.pfoa",
        "Equilibrium fraction of declared receptor sites occupied by PFOA in the three-ligand model.",
        basis="competitive_langmuir_site_balance",
        normalization="per_receptor_site",
        thermodynamic_level="conditional_binding_equilibrium",
        state_variables=("temperature_K", "pfoa_concentration_M", "pfba_concentration_M", "acetate_concentration_M"),
        context_requirements=("same receptor", "same solution composition", "same free-energy correction protocol"),
    ),
    ("competitive_binding", "pfoa_occupancy_half_width"): _record(
        "uncertainty.binding_pfoa_occupancy.total_half_width",
        "Half-width of the adverse-corner PFOA occupancy model envelope.",
        basis="competitive_binding_corner_interval_half_width",
        normalization="per_receptor_site",
        thermodynamic_level="conditional_binding_equilibrium",
        context_requirements=("same receptor", "same solution composition", "same free-energy correction protocol"),
    ),
    # The two corners, separately identified, because a corner interval on a bounded
    # exponential is asymmetric and a single half-width cannot carry it.
    ("competitive_binding", "pfoa_occupancy_interval_low"): _record(
        "uncertainty.binding_pfoa_occupancy.corner_interval_low",
        "Lower corner of the adverse-corner PFOA occupancy model envelope.",
        basis="competitive_binding_corner_interval_endpoint",
        normalization="per_receptor_site",
        thermodynamic_level="conditional_binding_equilibrium",
        context_requirements=("same receptor", "same solution composition", "same free-energy correction protocol"),
    ),
    ("competitive_binding", "pfoa_occupancy_interval_high"): _record(
        "uncertainty.binding_pfoa_occupancy.corner_interval_high",
        "Upper corner of the adverse-corner PFOA occupancy model envelope.",
        basis="competitive_binding_corner_interval_endpoint",
        normalization="per_receptor_site",
        thermodynamic_level="conditional_binding_equilibrium",
        context_requirements=("same receptor", "same solution composition", "same free-energy correction protocol"),
    ),
    ("solution_chemistry", "debye_length_nm"): _record(
        "electrolyte.debye_screening_length",
        "Primitive-model Debye screening length at the declared electrolyte state.",
        basis="gouy_chapman_primitive_model",
        normalization="not_applicable",
        thermodynamic_level="electrolyte_equilibrium",
        state_variables=("temperature_K", "concentration_mol_per_L", "salt_code"),
        context_requirements=("same electrolyte", "same temperature"),
    ),
    ("chemfet_transduction", "effective_gate_voltage_shift_V"): _record(
        "chemfet.effective_gate_voltage_shift",
        "Effective gate shift from Debye-screened bound analyte charge in the declared capacitor model.",
        basis="screened_surface_charge_over_interfacial_capacitance",
        normalization="per_device_area",
        thermodynamic_level="equilibrium_electrostatic_transduction",
        context_requirements=("same receptor surface", "same electrolyte", "same charge convention"),
    ),
    ("chemfet_transduction", "effective_gate_shift_half_width_V"): _record(
        "uncertainty.chemfet_effective_gate_shift.total_half_width",
        "Half-width of the propagated ChemFET effective-gate-shift model envelope.",
        basis="binding_interval_plus_transduction_model_discrepancy",
        normalization="per_device_area",
        thermodynamic_level="equilibrium_electrostatic_transduction",
        context_requirements=("same receptor surface", "same electrolyte", "same charge convention"),
    ),
    ("devsim_fet", "recommended_relative_drain_current_signal"): _record(
        "chemfet.relative_drain_current_signal",
        "Relative change in DEVSIM drain-current magnitude at the selected baseline gate bias.",
        basis="shifted_vs_baseline_real_2d_devsim_transfer",
        normalization="per_baseline_drain_current",
        thermodynamic_level="steady_semiconductor_transport",
        context_requirements=("same device", "same drain bias", "same effective gate-shift convention"),
    ),
    ("ruptura_column", "breakthrough_time_s"): _record(
        "separation.fixed_bed_half_breakthrough_time",
        "Time at which the target outlet mole fraction reaches 50 percent of its feed value.",
        basis="dynamic_fixed_bed_solution",
        normalization="single_column_run",
        thermodynamic_level="transport_with_equilibrium_linear_isotherm",
        state_variables=("temperature_K", "total_pressure_Pa", "target_mole_fraction"),
        context_requirements=("same column", "same feed state", "same breakthrough threshold"),
    ),
    ("openpnm_transport", "two_dirichlet_boundary_reaction_effectiveness_ratio"): _record(
        "transport.two_dirichlet_boundary_reaction_effectiveness_ratio",
        "Volumetric first-order consumption divided by k*c_in*V for the slab with both endpoint concentrations fixed.",
        basis="two_dirichlet_boundary_value_problem",
        normalization="ideal_uniform_rate_at_inlet_concentration",
        thermodynamic_level="steady_reaction_diffusion",
        state_variables=("inlet_concentration_mol_per_m3", "outlet_concentration_mol_per_m3"),
        context_requirements=("same slab geometry", "same two Dirichlet boundary conditions"),
    ),
}


INPUT_SEMANTICS: dict[tuple[str, str], dict[str, Any]] = {
    **{
        ("competitive_binding", name): _record(
            "molecular.delta_corrected_implicit_solvent_interaction_energy",
            f"Delta-corrected implicit-water interaction supplied for {name.split('_')[0].upper()}.",
            basis="xtb_implicit_solvent_plus_same_geometry_electronic_delta",
            normalization="per_complex",
            thermodynamic_level="electronic_plus_implicit_solvation_model",
            context_requirements=("same receptor", "declared analyte identity", "same solvent model", "same free-energy correction protocol"),
        )
        for name in ("pfoa_interaction_eV", "pfba_interaction_eV", "acetate_interaction_eV")
    },
    **{
        ("competitive_binding", name): _record(
            "uncertainty.molecular_delta_corrected_interaction.total_half_width",
            f"Total conservative interaction half-width supplied for {name.split('_')[0].upper()}.",
            basis="linear_sum_model_discrepancy_half_width",
            normalization="per_complex",
            thermodynamic_level="electronic_plus_implicit_solvation_model",
            context_requirements=("same receptor", "declared analyte identity", "same solvent model", "same free-energy correction protocol"),
        )
        for name in (
            "pfoa_interaction_half_width_eV",
            "pfba_interaction_half_width_eV",
            "acetate_interaction_half_width_eV",
        )
    },
    ("chemfet_transduction", "pfoa_fractional_site_occupancy"): _record(
        "binding.competitive_fractional_occupancy.pfoa",
        "Competitive PFOA site occupancy supplied to the transduction model.",
        basis="competitive_langmuir_site_balance",
        normalization="per_receptor_site",
        thermodynamic_level="conditional_binding_equilibrium",
        context_requirements=("same receptor", "same solution composition", "same free-energy correction protocol"),
    ),
    ("chemfet_transduction", "occupancy_half_width"): _record(
        "uncertainty.binding_pfoa_occupancy.total_half_width",
        "PFOA occupancy model-envelope half-width supplied to transduction.",
        basis="competitive_binding_corner_interval_half_width",
        normalization="per_receptor_site",
        thermodynamic_level="conditional_binding_equilibrium",
        context_requirements=("same receptor", "same solution composition", "same free-energy correction protocol"),
    ),
    ("chemfet_transduction", "occupancy_interval_low"): _record(
        "uncertainty.binding_pfoa_occupancy.corner_interval_low",
        "Lower corner of the upstream occupancy envelope supplied to transduction.",
        basis="competitive_binding_corner_interval_endpoint",
        normalization="per_receptor_site",
        thermodynamic_level="conditional_binding_equilibrium",
        context_requirements=("same receptor", "same solution composition", "same free-energy correction protocol"),
    ),
    ("chemfet_transduction", "occupancy_interval_high"): _record(
        "uncertainty.binding_pfoa_occupancy.corner_interval_high",
        "Upper corner of the upstream occupancy envelope supplied to transduction.",
        basis="competitive_binding_corner_interval_endpoint",
        normalization="per_receptor_site",
        thermodynamic_level="conditional_binding_equilibrium",
        context_requirements=("same receptor", "same solution composition", "same free-energy correction protocol"),
    ),
    ("chemfet_transduction", "debye_length_nm"): _record(
        "electrolyte.debye_screening_length",
        "Electrolyte screening length supplied to the ChemFET transduction model.",
        basis="gouy_chapman_primitive_model",
        normalization="not_applicable",
        thermodynamic_level="electrolyte_equilibrium",
        context_requirements=("same electrolyte", "same temperature"),
    ),
    ("devsim_fet", "effective_gate_voltage_shift_V"): _record(
        "chemfet.effective_gate_voltage_shift",
        "Effective ChemFET gate shift supplied to the DEVSIM transfer calculation.",
        basis="screened_surface_charge_over_interfacial_capacitance",
        normalization="per_device_area",
        thermodynamic_level="equilibrium_electrostatic_transduction",
        context_requirements=("same receptor surface", "same electrolyte", "same charge convention"),
    ),
    ("devsim_fet", "effective_gate_shift_half_width_V"): _record(
        "uncertainty.chemfet_effective_gate_shift.total_half_width",
        "Effective-gate-shift model-envelope half-width supplied to DEVSIM.",
        basis="binding_interval_plus_transduction_model_discrepancy",
        normalization="per_device_area",
        thermodynamic_level="equilibrium_electrostatic_transduction",
        context_requirements=("same receptor surface", "same electrolyte", "same charge convention"),
    ),
    ("binding_delta", "xtb_aqueous_interaction_eV"): _record(
        "molecular.implicit_solvent_interaction_energy",
        "GFN2-xTB/ALPB-water frozen-fragment interaction supplied to the delta bridge.",
        basis="dimer_minus_frozen_isolated_fragments_with_implicit_solvation",
        normalization="per_complex",
        thermodynamic_level="electronic_plus_implicit_solvation_model",
        context_requirements=("same geometry", "same fragments", "same solvent model"),
    ),
    ("binding_delta", "xtb_gas_interaction_eV"): _record(
        "molecular.gfn2_xtb_frozen_fragment_interaction_electronic_energy",
        "GFN2-xTB gas-phase frozen-fragment interaction supplied to the delta bridge.",
        basis="dimer_minus_frozen_isolated_fragments",
        normalization="per_complex",
        thermodynamic_level="electronic_energy_0K",
        context_requirements=("same geometry", "same fragments", "same charge and spin"),
    ),
    ("binding_delta", "dft_gas_interaction_eV"): _record(
        "molecular.counterpoise_dft_frozen_fragment_interaction_electronic_energy",
        "Counterpoise DFT gas-phase frozen-fragment interaction supplied to the delta bridge.",
        basis="counterpoise_dimer_minus_frozen_isolated_fragments",
        normalization="per_complex",
        thermodynamic_level="electronic_energy_0K",
        context_requirements=("same geometry", "same fragments", "same charge and spin"),
    ),
    ("binding_delta", "xtb_aqueous_pose_half_width_eV"): _record(
        "uncertainty.molecular_implicit_solvent_interaction.pose_half_width",
        "Pose-sensitivity half-width supplied to the delta bridge.",
        basis="pose_sensitivity_half_width",
        normalization="per_complex",
        thermodynamic_level="electronic_plus_implicit_solvation_model",
        context_requirements=("same geometry", "same fragments", "same solvent model"),
    ),
    ("binding_delta", "dft_basis_half_width_eV"): _record(
        "uncertainty.molecular_electronic_interaction.basis_half_width",
        "Basis-refinement half-width supplied to the delta bridge.",
        basis="basis_refinement_half_width",
        normalization="per_complex",
        thermodynamic_level="electronic_energy_0K",
        context_requirements=("same geometry", "same fragments", "same charge and spin"),
    ),
    ("ngspice_circuit", "photocurrent_density_A_per_m2"): _record(
        "photovoltaic.short_circuit_current_density",
        "Photogenerated current density supplied to the two-diode device model.",
        basis="generated current density at short circuit",
        normalization="per_device_area",
        state_variables=("wavelength_min_nm", "wavelength_max_nm", "collection_efficiency"),
        context_requirements=("same sign convention", "same illumination spectrum"),
    ),
    ("ruptura_column", "henry_coefficient_mol_per_kg_Pa"): _record(
        "adsorption.linear_isotherm_coefficient.component_a",
        "Constant coefficient K in the column model q=Kp over the simulated pressure range.",
        basis="constant_linear_isotherm_coefficient",
        normalization="per_kg_adsorbent",
        thermodynamic_level="equilibrium_isotherm",
        state_variables=("temperature_K", "total_pressure_Pa"),
        context_requirements=("same adsorbent", "same component"),
    ),
    ("cantera_kinetics", "delta_h_J_per_mol"): _record(
        "reaction.enthalpy_change",
        "Reaction enthalpy at the declared thermochemical reference temperature.",
        basis="products_minus_reactants",
        normalization="per_mole_reaction",
        thermodynamic_level="enthalpy",
        context_requirements=("same reaction stoichiometry", "same reference state"),
    ),
    ("cantera_kinetics", "activation_energy_J_per_mol"): _record(
        "reaction.arrhenius_activation_energy",
        "Forward Arrhenius activation energy used by the kinetic model.",
        basis="forward_reaction_barrier",
        normalization="per_mole_reaction",
        thermodynamic_level="arrhenius_parameter",
        context_requirements=("same reaction", "same kinetic convention"),
    ),
}


def output_semantic(engine_id: str, name: str, unit: str, request: dict[str, Any]) -> dict[str, Any]:
    params = (request or {}).get("params") or {}
    generic = _record(
        f"physroute.engine.{_slug(engine_id)}.{_slug(name)}",
        f"Engine-native observable {name!r}; no cross-engine equivalence has been curated.",
        basis="engine_native",
        normalization="declared_by_unit",
        state_variables=tuple(sorted(params)),
    )
    record = dict(OUTPUT_SEMANTICS.get((engine_id, name), generic))
    record["unit"] = unit
    record["provenance"] = {
        "engine_id": engine_id,
        "source": "worker_output",
    }
    return record


def input_semantic(engine_id: str, name: str, unit: str) -> dict[str, Any]:
    generic = _record(
        f"physroute.input.{_slug(engine_id)}.{_slug(name)}",
        f"Engine-local input parameter {name!r}; no cross-engine producer has been curated.",
        basis="engine_native_input",
        normalization="declared_by_unit",
    )
    record = dict(INPUT_SEMANTICS.get((engine_id, name), generic))
    record["unit"] = unit
    return record


def annotate_observable(
    engine_id: str,
    observable: dict[str, Any],
    request: dict[str, Any],
) -> dict[str, Any]:
    out = dict(observable)
    expected = output_semantic(engine_id, str(out.get("name", "not produced")),
                               str(out.get("unit", "none")), request)
    supplied = out.get("semantic")
    if supplied is not None and supplied != expected:
        raise ValueError(
            f"worker-supplied semantics for {engine_id}:{out.get('name')} do not match "
            "the pinned semantic registry"
        )
    out["semantic"] = expected
    return out


def semantics_compatible(output: dict[str, Any], target: dict[str, Any]) -> tuple[bool, list[str]]:
    """Fail-closed compatibility check for a proposed solver handoff.

    Context requirements are obligations for the caller, not facts this function can
    infer.  A quantity identity mismatch is an immediate refusal.  Matching identities
    still return the obligations so a golden-case manifest can prove them explicitly.
    """
    reasons: list[str] = []
    if output.get("quantity_id") != target.get("quantity_id"):
        reasons.append(
            f"quantity_id differs: {output.get('quantity_id')} != {target.get('quantity_id')}"
        )
    if output.get("basis") != target.get("basis"):
        reasons.append(
            f"basis differs: {output.get('basis')} != {target.get('basis')}"
        )
    out_level = output.get("thermodynamic_level", "not_applicable")
    target_level = target.get("thermodynamic_level", "not_applicable")
    if out_level != target_level:
        reasons.append(f"thermodynamic level differs: {out_level} != {target_level}")
    if output.get("normalization") != target.get("normalization"):
        reasons.append(
            f"normalization differs: {output.get('normalization')} != {target.get('normalization')}"
        )
    return not reasons, reasons


def discover_worker_observables(worker: str | Path) -> list[tuple[str, str]]:
    """Read literal name/unit observable declarations from a worker with Python's AST."""
    path = Path(worker)
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: set[tuple[str, str]] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Dict):
            continue
        literals: dict[str, str] = {}
        for key, value in zip(node.keys, node.values):
            if (isinstance(key, ast.Constant) and isinstance(key.value, str)
                    and isinstance(value, ast.Constant) and isinstance(value.value, str)):
                literals[key.value] = value.value
        if literals.get("name") and literals.get("unit"):
            found.add((literals["name"], literals["unit"]))
    return sorted(found)
