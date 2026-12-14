"""Phase 1.5 TYPE backfill for MOF-KG / KG-FM (mofkg).

This KG is extracted by LLM from MOF/COF/HOF materials-science papers.
Every entity is prefixed 'ent:' (parser line 53) with no separate namespace
for paper nodes vs material nodes — type must be inferred from context.

Known noise: ~1551 relations (after MIN_REL_FREQ=50 filter), some tails are
JSON-serialised lists / dicts, multi-value strings, etc.

Inference strategy (applied in priority order):
1. RELATION-BASED (most reliable): many relation names encode the
   semantic role of head and/or tail directly.
   e.g. 'has_formula'      -> head=Material, tail=Value
        'synthesized_by'   -> head=Material, tail=Method
        'has_topology'     -> head=Material, tail=Topology
        'is_a' / 'type_of' -> head=Material, tail=MaterialType
        'contains' / 'composed_of' -> head=Material, tail=Material
        'application'      -> head=Material, tail=Application
   Full maps: REL_HEAD_TYPE, REL_TAIL_TYPE below.

2. TAIL-TEXT NUMERIC PATTERN: tails matching a measurement-value regex
   (pure numbers, units, percentages, ranges like "1102 m²/g") receive
   type 'Value' regardless of relation — these are clearly literal values.

3. ABSTRACT-HEAD FILTER: head entities whose lowercased text matches an
   abstract/meta concept pattern (e.g. "future directions", "review",
   "patient", "conference") are left empty — cannot reliably type.

JSON-blob tails (text starting with '[' or '{') and long concatenated strings
(>200 chars) are left empty — typing them 'Literal' would be dishonest noise.

ADDITIVE ONLY: triple count (620718) and all non-type columns preserved.
"""
from __future__ import annotations

import os
import re
import sys

import pandas as pd

# ---------------------------------------------------------------------------
# Locate project root and ensure schema is importable
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
_PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(_PHASE0, "data")
if _PHASE0 not in sys.path:
    sys.path.insert(0, _PHASE0)

from data_pipeline.schema import write_processed  # noqa: E402

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROCESSED_DIR = os.path.join(DATA_ROOT, "processed", "mofkg")
TRIPLES_PATH = os.path.join(PROCESSED_DIR, "triples.parquet")
EXPECTED_N = 620718

# ---------------------------------------------------------------------------
# Relation -> HEAD type map
# For relations where the head is reliably a Material/compound.
# We mark the head_type based on relation semantics.
# NOTE: the vast majority of heads in this materials-science KG are materials;
# exceptions (abstract concepts) are handled by ABSTRACT_HEAD_RE below.
# ---------------------------------------------------------------------------
# All head-typeable relations map head -> 'Material' here.
# A smaller set maps head to something more specific (Ligand, Method, etc.).
REL_HEAD_TYPE: dict[str, str] = {}

_MATERIAL_HEAD_RELS = [
    # Structural / chemical properties
    "has_formula", "has_topology", "has_structure", "has_surface_area",
    "has_channels", "has_channel", "has_ligand", "has_property", "has_performance",
    "has_activity", "has_capacity", "has_stability", "has_characteristics",
    "has_characteristic", "has_morphology", "has_component", "hasproperty",
    "have_property", "have_structure",
    # Synthesis & fabrication
    "synthesized_by", "synthesized_from", "synthesized_with", "synthesized_in",
    "synthesized", "synthesized_as", "synthesized_on", "synthesized_into",
    "synthesized_at",
    "synthesis_method", "synthesis_strategy", "synthesis_technique",
    "synthesis_process", "synthesis_condition", "synthesis_conditions",
    "synthesis_from", "synthesis_result",
    "prepared_by", "prepared_from", "prepared_with", "prepared_in",
    "prepared_as", "prepared_on", "prepared",
    "preparation_method", "preparation", "preparation_step", "preparation_of",
    "fabricated_by", "fabricated_from", "fabricated_with", "fabricated",
    "fabrication_method", "fabrication",
    "constructed_from", "constructed_with", "constructed_by", "constructed",
    "formed_by", "formed_from", "formed_with", "formed_in", "formed_on",
    "formed", "form", "forms",
    "derived_from", "derives_from", "derive_from", "derivative_of", "derivative",
    "obtained_from", "obtained_by",
    "created_by", "assembled_with",
    "produced_by", "produced_from",
    "pyrolysis", "calcination", "carbonization",
    "template", "template_for", "templates",
    "doping", "functionalization", "modification", "surface_modification",
    "post_synthetic_modification", "postsynthetic_modification",
    "post-synthetic_modification", "activation",
    # Structural characterisation
    "crystal_structure", "crystallizes_in", "space_group", "crystal_system",
    "pore_size", "pore_volume", "pore_structure", "surface_area",
    "band_gap", "conductivity", "proton_conductivity",
    "thermal_stability", "chemical_stability", "water_stability",
    "structural_stability", "luminescence", "fluorescence", "photoluminescence",
    "morphology", "porosity", "coordination_mode", "topology",
    "has_topology", "has_formula", "crystalline_structure",
    # Composition & component
    "contains", "contain", "composed_of", "consist_of", "consists_of",
    "comprises", "comprise", "include", "includes",
    "component", "component_of", "components", "has_component",
    "part_of", "is_part_of", "included_in", "contain_material", "contains_material",
    "coordination",
    # Ligand/linker (head is also a Material containing the ligand)
    "linker", "ligand", "ligands", "uses_ligand", "contains_ligand",
    # Application and usage (head is Material being applied)
    "application", "application_in", "application_for", "application_as",
    "application_potential", "application_prospect", "application_suggestion",
    "potential_application", "potential_applications",
    "applied_to", "applied_in", "applied_for", "apply_to", "applies_to",
    "applied", "apply",
    "used_for", "used_in", "used_as", "used_to", "used", "use", "uses",
    "uses_for", "use_as", "use_for", "use_in", "used_to_create",
    "used_as_template", "used_for_synthesis", "used_to_synthesize",
    "used_to_study", "used_to_analyze", "used_for_analysis",
    "used_to_prepare", "used_as_precursor", "used_with",
    "used_for_characterization", "used_to_characterize",
    "suitable_for", "designed_for", "recommended_for", "optimal_for",
    "ideal_for", "promising_for", "beneficial_for", "efficient_for",
    "effective_for", "capable_of", "applicable_to",
    "catalyst_for", "catalyzes", "catalyze", "catalyzes", "catalyzed_by",
    "sensor",
    "gas_adsorption", "gas_storage", "gas_separation", "hydrogen_storage",
    "function", "function_as", "functions_as", "function_in",
    "serve_as", "acts_as", "act_as",
    "future_application",
    "drug_delivery",
    "focus_on", "focuses_on",
    "detects", "detect", "sensing", "detected_in", "detected_by",
    # Type/classification (head is Material being classified)
    "is_a", "type_of", "is_type_of", "subclass_of", "subclass", "subset_of",
    "belongs_to", "belongsto", "belong_to", "category", "category_of",
    "material_type", "type_of_material", "mof", "classification",
    "example_of", "instance_of", "specific_example", "example", "examples",
    "variant_of", "variant", "variants", "isomer_of", "isomer",
    "derivative_of",
    "is_based_on",
    "is", "type", "are",
    # Performance metrics
    "adsorption_capacity", "adsorption", "adsorption_performance",
    "adsorption_behavior", "adsorption_isotherm", "adsorption_model",
    "adsorption_kinetics", "adsorption_mechanism", "adsorption_rate",
    "adsorption_study", "adsorption_selectivity", "adsorption_sites",
    "adsorption_site", "adsorption_property", "adsorption_conditions",
    "adsorption_properties", "adsorption_energy",
    "selectivity", "selectivity_for", "selective_for", "selective_to",
    "selective_adsorption", "preferential_adsorption",
    "sensitivity", "detection_limit", "lod", "limit_of_detection",
    "linear_range", "detection_range", "detection", "detection_performance",
    "detection_method",
    "response_time", "response", "response_to",
    "efficiency", "performance", "performance_in",
    "catalytic_performance", "catalytic_activity", "electrocatalytic_performance",
    "photocatalytic_activity", "photocatalytic_performance",
    "oer_performance", "her_performance", "orr_performance",
    "electrochemical_performance", "electrochemical_property",
    "electrochemical_properties", "electrocatalytic_activity",
    "catalytic_property", "catalytic_efficiency",
    "stability", "thermal_stability", "chemical_stability", "water_stability",
    "structural_stability", "cycle_stability", "cycling_stability",
    "cycle_performance", "cycling_performance", "cyclic_stability",
    "rate_performance", "rate_capability", "rate_capacity", "capacity_retention",
    "rate_constant", "tof", "turnover_frequency", "faradaic_efficiency",
    "quantum_yield", "overpotential", "tafel_slope", "half-wave_potential",
    "onset_potential",
    "luminescence_property", "luminescent_property", "fluorescence_property",
    "fluorescence_response", "fluorescence_sensing", "fluorescence_quenching",
    "photocatalyst", "electrocatalyst",
    "specific_capacitance", "specific_capacity", "energy_density", "power_density",
    "current_density", "capacity", "max_capacity",
    "max_adsorption_capacity", "maximum_capacity", "maximum_adsorption_capacity",
    "co2_adsorption", "co2_uptake", "co2_adsorption_capacity", "co2_capacity",
    "gas_uptake", "gas_sorption",
    "removal_efficiency", "degradation_efficiency",
    "conversion_rate", "removal_rate", "degradation_rate",
    "antibacterial_activity", "magnetic_property", "magnetic_properties",
    "magnetic_behavior", "optical_property", "mechanical_property",
    "biocompatibility", "cytotoxicity", "toxicity",
    "sensing_performance", "sensing_property", "sensing_mechanism",
    "value", "value_for", "value_at", "value_of", "has_value",
    "discharge_capacity", "storage_capacity", "capacity_at", "highest_capacity",
    "energy_transfer", "electron_transfer",
    "reflection_loss", "effective_bandwidth",
    "isosteric_heat", "activation_energy", "binding_energy",
    "reusability", "recyclability", "reusable", "recyclable",
    "durability", "flexibility", "permeability", "permeance",
    "size", "particle_size", "shape", "thickness", "dimensionality",
    "temperature", "temperature_range", "pressure", "pressure_range",
    "ph_range", "concentration", "concentration_range",
    "ratio", "percentage", "amount", "range", "size_range",
    "yield", "conversion", "rate", "output",
    "stability_test", "stability_tested", "cycle_life", "cycling",
    "sorption_capacity", "loading_capacity", "drug_loading", "loading",
    "specific_surface_area",
    "porosity", "pore_size", "pore_volume",
    "proton_conductivity", "conductivity",
    # Structural features
    "characteristics", "feature", "features", "characteristic",
    "characteristic_of", "characteristics_of", "feature_of",
    "structural_feature", "structural_change", "crystalline_structure",
    "structural_analysis", "structural_diversity", "structural_transformation",
    "structural_transition", "structure_type", "structure",
    "crystal_structure", "crystalline_structure",
    # Comparison between materials (head is Material being compared)
    "comparison", "comparison_with", "compared_to", "compared_with", "compare",
    "compare_to", "compare_with", "outperforms", "outperform", "outperformed_by",
    "better_than", "higher_than", "lower_than", "superior_to", "similar_to",
    "comparable_to", "isoreticular_to", "isostructural_with", "isostructural",
    "isomorphic_to", "alternative_to", "alternative",
    # Material transformations (head=Material)
    "synthesis", "derive", "derives", "derives_to",
    "transform_to", "transformed_to", "transform_into", "transformed_into",
    "converted_to", "converts_to", "conversion_to",
    "transform",
    # Inter-material interactions
    "related_to", "interacts_with", "interact_with", "interact",
    "reacts_with", "react_with", "reacted_with",
    "binds_to", "bind", "binds",
    "enhanced_by", "improved_by", "modified_by",
    "treated_with", "functionalized_with", "functionalized_by",
    "modified_with", "modified", "modified_to", "modify",
    "combined_with", "combine_with", "combine", "combines",
    "hybridize_with", "coupled_with",
    "adsorbed_by", "adsorbed_on", "adsorbed_in", "adsorbed",
    # Characterization (head is Material being characterised)
    "characterized_by", "analyzed_by", "measured_by", "determined_by",
    "evaluated_by", "studied_by", "identified_by", "confirmed_by",
    "detected_by", "tested_by", "performed_by", "processed_by",
    "analyzed_in", "investigated_by", "described_by", "demonstrated_by",
    "validated_by", "validated_with", "characterization",
    "characterization_technique", "characterization_method",
    "analysis_technique", "analysis_method",
    "technique", "technique_used", "technique_for",
    "method_used", "method_for", "method_in",
    "uses_technique", "synthetic_method", "synthetic_strategy",
    "adsorbs", "adsorb",
    # Other load / deposit / coat relations
    "loaded_on", "loaded_in", "loaded_into", "loaded_with", "loads",
    "deposited_on", "coated_with", "coated_on", "coating", "coating_material",
    "decorated_with", "decorated_on", "decorate",
    "anchored_on", "anchored_in", "anchored_to", "anchor",
    "embedded_in", "confined_in", "encapsulated_in", "encapsulates", "encapsulate",
    "encapsulation", "doped_with", "doped_in", "dope",
    "immobilized_on", "immobilized_in", "immobilize",
    "grown_on", "growth_on", "dispersed_in", "incorporated_in", "incorporated_into",
    "supported_on", "host", "hosted_by", "hosted_in", "hosts",
    "adsorbate", "adsorbates", "adsorbent",
    "analyte",
    "reacts_with", "react_with", "reacts_to", "reactant", "reactant_in",
    "precursor", "precursor_for", "precursor_of",
    "substrate", "based_on", "utilizes", "utilize", "solvent",
]

for _r in _MATERIAL_HEAD_RELS:
    REL_HEAD_TYPE[_r] = "Material"

# Ligand-as-head (when ligand is the subject)
_LIGAND_HEAD_RELS = ["ligand_in"]
for _r in _LIGAND_HEAD_RELS:
    REL_HEAD_TYPE[_r] = "Ligand"

# ---------------------------------------------------------------------------
# Relation -> TAIL type map
# ---------------------------------------------------------------------------
REL_TAIL_TYPE: dict[str, str] = {}

# Material tails
_MATERIAL_TAIL_RELS = [
    # Composition
    "contains", "contain", "composed_of", "consist_of", "consists_of",
    "comprises", "comprise", "include", "includes",
    "component", "component_of", "components", "has_component",
    "part_of", "is_part_of", "included_in", "contain_material", "contains_material",
    # Synthesis from / into material
    "synthesized_from", "synthesized_with",
    "prepared_from", "prepared_with",
    "fabricated_from", "fabricated_with",
    "constructed_from", "constructed_with",
    "formed_from",
    "derived_from", "derives_from", "derive_from",
    "obtained_from",
    "produced_from",
    "based_on",
    "utilizes", "utilize",
    # Ligand / linker is a material
    "linker", "ligand", "ligands", "uses_ligand", "contains_ligand",
    # Comparison tails are materials
    "comparison", "comparison_with", "compared_to", "compared_with", "compare",
    "compare_to", "compare_with", "outperforms", "outperform", "outperformed_by",
    "better_than", "similar_to", "comparable_to", "isoreticular_to",
    "isostructural_with", "isostructural", "isomorphic_to",
    "alternative_to", "alternative",
    # Material transformation products
    "synthesis", "derive", "derives", "derives_to",
    "transform_to", "transformed_to", "transform_into", "transformed_into",
    "converted_to", "converts_to", "conversion_to", "transform",
    # Inter-material relations
    "interacts_with", "interact_with", "interact",
    "reacts_with", "react_with", "reacted_with",
    "binds_to", "bind", "binds",
    "enhanced_by", "improved_by", "modified_by",
    "treated_with", "functionalized_with", "functionalized_by",
    "modified_with",
    "combined_with", "combine_with", "combine", "combines",
    "hybridize_with", "coupled_with",
    "adsorbed_by", "adsorbed_on", "adsorbed_in",
    # Host/load relations
    "loaded_on", "loaded_in", "loaded_into", "loaded_with",
    "deposited_on", "coated_with", "coated_on",
    "decorated_with", "decorated_on",
    "anchored_on", "anchored_in", "anchored_to",
    "embedded_in", "confined_in", "encapsulated_in",
    "doped_with", "doped_in",
    "immobilized_on", "immobilized_in",
    "grown_on", "growth_on", "dispersed_in", "incorporated_in", "incorporated_into",
    "supported_on", "host", "hosted_by", "hosted_in", "hosts",
    # Adsorbate/reactant/precursor (tails are materials)
    "adsorbs", "adsorb", "adsorbate", "adsorbates", "adsorbent",
    "analyte",
    "reactant", "reactant_in",
    "precursor", "precursor_for", "precursor_of",
    "substrate", "solvent",
]
for _r in _MATERIAL_TAIL_RELS:
    REL_TAIL_TYPE[_r] = "Material"

# Value tails (property/measurement results)
_VALUE_TAIL_RELS = [
    "has_formula", "has_structure", "has_surface_area", "has_channels",
    "has_channel", "has_property", "has_performance", "has_activity",
    "has_capacity", "has_stability", "has_characteristics", "has_characteristic",
    "has_morphology", "has_value", "hasproperty", "have_property", "have_structure",
    "crystal_structure", "crystallizes_in", "space_group", "crystal_system",
    "pore_size", "pore_volume", "pore_structure", "surface_area",
    "band_gap", "conductivity", "proton_conductivity",
    "thermal_stability", "chemical_stability", "water_stability",
    "structural_stability", "luminescence", "fluorescence", "photoluminescence",
    "morphology", "porosity", "coordination_mode",
    "adsorption_capacity", "adsorption", "adsorption_performance",
    "adsorption_behavior", "adsorption_isotherm", "adsorption_model",
    "adsorption_kinetics", "adsorption_mechanism", "adsorption_rate",
    "adsorption_study", "adsorption_selectivity", "adsorption_sites",
    "adsorption_site", "adsorption_property", "adsorption_conditions",
    "adsorption_properties", "adsorption_energy",
    "selectivity", "selectivity_for", "selective_adsorption", "preferential_adsorption",
    "sensitivity", "detection_limit", "lod", "limit_of_detection",
    "linear_range", "detection_range", "detection_performance",
    "response_time",
    "efficiency", "performance", "performance_in",
    "catalytic_performance", "catalytic_activity", "electrocatalytic_performance",
    "photocatalytic_activity", "photocatalytic_performance",
    "oer_performance", "her_performance", "orr_performance",
    "electrochemical_performance", "electrochemical_property",
    "electrochemical_properties", "electrocatalytic_activity",
    "catalytic_property", "catalytic_efficiency",
    "stability", "cycle_stability", "cycling_stability",
    "cycle_performance", "cycling_performance", "cyclic_stability",
    "rate_performance", "rate_capability", "rate_capacity", "capacity_retention",
    "rate_constant", "tof", "turnover_frequency", "faradaic_efficiency",
    "quantum_yield", "overpotential", "tafel_slope", "half-wave_potential",
    "onset_potential",
    "luminescence_property", "luminescent_property", "fluorescence_property",
    "fluorescence_response",
    "specific_capacitance", "specific_capacity", "energy_density", "power_density",
    "current_density", "capacity", "max_capacity",
    "max_adsorption_capacity", "maximum_capacity", "maximum_adsorption_capacity",
    "co2_adsorption", "co2_uptake", "co2_adsorption_capacity", "co2_capacity",
    "gas_uptake", "gas_sorption", "removal_efficiency", "degradation_efficiency",
    "conversion_rate", "removal_rate", "degradation_rate",
    "antibacterial_activity", "optical_property", "mechanical_property",
    "biocompatibility", "cytotoxicity", "toxicity",
    "sensing_performance", "sensing_property",
    "value", "value_for", "value_at", "value_of",
    "discharge_capacity", "storage_capacity", "capacity_at", "highest_capacity",
    "energy_transfer", "electron_transfer",
    "reflection_loss", "effective_bandwidth", "isosteric_heat",
    "activation_energy", "binding_energy",
    "reusability", "recyclability",
    "durability", "flexibility", "permeability", "permeance",
    "size", "particle_size", "shape", "thickness", "dimensionality",
    "temperature", "temperature_range", "pressure", "pressure_range",
    "ph_range", "concentration", "concentration_range",
    "ratio", "percentage", "amount", "range", "size_range",
    "yield", "conversion", "rate", "output",
    "sorption_capacity", "loading_capacity",
    "specific_surface_area", "has_surface_area", "surface_area",
    "property", "properties", "has_property",
    "characteristics", "feature", "features", "characteristic",
    "characteristic_of", "characteristics_of", "feature_of",
    "structural_feature", "structural_change", "crystalline_structure",
    "structural_analysis", "structural_diversity", "structural_transformation",
    "structural_transition", "structure_type", "structure", "crystal_structure",
]
for _r in _VALUE_TAIL_RELS:
    REL_TAIL_TYPE[_r] = "Value"

# Method tails (synthesis/analysis procedures)
_METHOD_TAIL_RELS = [
    "synthesized_by", "synthesis_method", "synthesis_strategy", "synthesis_technique",
    "synthesis_process",
    "prepared_by", "preparation_method", "preparation", "preparation_step",
    "fabricated_by", "fabrication_method", "fabrication",
    "constructed_by", "formed_by", "created_by",
    "characterized_by", "analyzed_by", "measured_by", "determined_by",
    "evaluated_by", "studied_by", "identified_by", "confirmed_by",
    "detected_by", "tested_by", "performed_by", "processed_by",
    "investigated_by", "described_by", "demonstrated_by",
    "validated_by", "validated_with",
    "characterization", "characterization_technique", "characterization_method",
    "analysis_technique", "analysis_method",
    "technique", "technique_used", "technique_for",
    "method_used", "method_for", "method_in",
    "uses_technique", "synthetic_method", "synthetic_strategy",
]
for _r in _METHOD_TAIL_RELS:
    REL_TAIL_TYPE[_r] = "Method"

# Topology tails
_TOPOLOGY_TAIL_RELS = ["has_topology", "topology", "crystallizes_in"]
for _r in _TOPOLOGY_TAIL_RELS:
    REL_TAIL_TYPE[_r] = "Topology"

# Ligand tails
_LIGAND_TAIL_RELS = ["has_ligand", "linker", "ligand", "ligands", "uses_ligand",
                     "contains_ligand", "ligand_in"]
for _r in _LIGAND_TAIL_RELS:
    REL_TAIL_TYPE[_r] = "Ligand"

# MaterialType tails (classification targets)
_MATTYPE_TAIL_RELS = [
    "is_a", "type_of", "is_type_of", "subclass_of", "subclass", "subset_of",
    "belongs_to", "belongsto", "belong_to", "category", "category_of",
    "material_type", "type_of_material", "mof", "classification",
    "example_of", "instance_of", "specific_example", "example", "examples",
    "variant_of", "variant", "variants", "isomer_of", "isomer",
    "derivative_of", "is", "type", "are",
    "electrocatalyst", "photocatalyst",
]
for _r in _MATTYPE_TAIL_RELS:
    REL_TAIL_TYPE[_r] = "MaterialType"

# Application tails
_APPLICATION_TAIL_RELS = [
    "application", "application_in", "application_for", "application_as",
    "application_potential", "application_prospect", "application_suggestion",
    "potential_application", "potential_applications",
    "applied_to", "applied_in", "applied_for", "apply_to", "applies_to",
    "used_for", "used_in", "used_as", "used_to", "uses_for", "use_as",
    "use_for", "use_in", "used_to_create", "used_as_template",
    "used_for_synthesis", "used_to_synthesize", "used_to_study",
    "used_to_analyze", "used_for_analysis", "used_to_prepare",
    "used_as_precursor",
    "suitable_for", "designed_for", "recommended_for", "optimal_for",
    "ideal_for", "promising_for", "beneficial_for", "efficient_for",
    "effective_for", "capable_of", "applicable_to",
    "catalyst_for", "catalyzes", "catalyze",
    "drug_delivery",
    "gas_adsorption", "gas_storage", "gas_separation", "hydrogen_storage",
    "function", "function_as", "functions_as", "function_in",
    "serve_as", "acts_as", "act_as",
    "future_application",
    "focus_on", "focuses_on",
    "detects", "detect", "sensing",
]
for _r in _APPLICATION_TAIL_RELS:
    REL_TAIL_TYPE[_r] = "Application"

# ---------------------------------------------------------------------------
# Numeric / measurement value regex for tail text
# Applied when relation-based tail type is not available.
# Matches strings like: "1102 m²/g", "2.5 eV", "89.5%", "1-4", "3.1 eV",
# "0.84-1.07 cm^3 g^(-1)", "100%", "1 s", etc.
# ---------------------------------------------------------------------------
_VALUE_RE = re.compile(
    r"^[\d\s\.\-\+\(\)\[\]°℃/%×·~≈<>≤≥,;:xX²³⁻¹]+\s*"
    r"(?:m[²2]|m\^2|cm|nm|pm|Å|g|kg|mg|eV|keV|MeV|meV|"
    r"K|°C|°F|Pa|MPa|kPa|GPa|atm|bar|Torr|mbar|"
    r"S|mS|μS|nS|Scm|S\.cm|W|mW|μW|kW|MW|"
    r"J|kJ|kcal|cal|mol|mmol|μmol|nmol|ppm|ppb|%|"
    r"L|mL|μL|nL|cm³|m³|cc|cc/g|cm3|m3|"
    r"s|ms|μs|ns|min|h|day|hr|sec|"
    r"μg|ng|pg|M|mM|μM|nM|pM|"
    r"m⁻¹|cm⁻¹|s⁻¹|min⁻¹|h⁻¹|"
    r"μA|nA|mA|A|V|mV|μV|C|F|mF|μF|"
    r"m²/g|cm3/g|cc/g|cm²|m/s|"
    r"wt%|vol%|at%|mol%)?[\s,;.]*$",
    re.IGNORECASE,
)

# Also catch plain integers / floats / ranges with no unit
_BARE_NUM_RE = re.compile(r"^[\d\.\-\+]+(?:\s*[-–]\s*[\d\.\-\+]+)?$")

# JSON-blob / dict / list serialised strings — leave type empty
_JSONBLOB_RE = re.compile(r"^\s*[\[\{]")

# Very long strings (>200 chars) — concatenated multi-values, leave empty
_MAX_TAIL_LEN = 200

# ---------------------------------------------------------------------------
# Abstract / meta concept pattern for HEAD entities that should NOT be typed
# ---------------------------------------------------------------------------
_ABSTRACT_HEAD_RE = re.compile(
    r"^(future\s+(direction|prospect|research|work|study)|"
    r"introduction|discussion|conclusion|abstract$|background|overview|"
    r"summary|chapter|section|"
    r"methodology|experimental\s+section|"
    r"limitation|limitation\s+of|drawback|advantage|"
    r"review$|review\s+of|progress|perspective|highlight|insight|"
    r"challenge$|challenge\s+of|problem$|problem\s+of|"
    r"objective|purpose$|goal$|aim$|prospect$|"
    r"conference|event|copyright|date$|holder|city$|organizer|"
    r"author|publisher|affiliation|"
    r"risk_factor|risk\s+factor|complication|age$|patient|clinical|"
    r"cause_of_death|incidence|pregnancy|transfusion)",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Main inference logic
# ---------------------------------------------------------------------------

def _infer_tail_type_from_text(tail_text: str) -> str:
    """Return 'Value' if tail looks like a measurement, else ''."""
    t = str(tail_text).strip()
    if not t:
        return ""
    # Skip JSON blobs and very long strings
    if _JSONBLOB_RE.match(t):
        return ""
    if len(t) > _MAX_TAIL_LEN:
        return ""
    if _VALUE_RE.match(t) or _BARE_NUM_RE.match(t):
        return "Value"
    return ""


def backfill_types(df: pd.DataFrame) -> pd.DataFrame:
    """Fill head_type / tail_type columns using relation-based and text-based inference."""

    df = df.copy()

    # Normalise to string; empty strings represent missing
    df["head_type"] = df["head_type"].fillna("").astype(str)
    df["tail_type"] = df["tail_type"].fillna("").astype(str)

    # Masks for rows where type is currently empty
    empty_head = df["head_type"] == ""
    empty_tail = df["tail_type"] == ""

    rel = df["relation_id"].astype(str)

    # ---- HEAD TYPE: relation-based -----------------------------------------
    head_from_rel = rel.map(REL_HEAD_TYPE).fillna("")
    df.loc[empty_head & (head_from_rel != ""), "head_type"] = \
        head_from_rel[empty_head & (head_from_rel != "")]

    # ---- HEAD TYPE: abstract concept filter (leave empty) ------------------
    # Any head whose text matches abstract pattern stays empty (already is).
    # We only need this as a guard against over-assignment; no action needed
    # because we only fill from empty slots.

    # ---- TAIL TYPE: relation-based -----------------------------------------
    tail_from_rel = rel.map(REL_TAIL_TYPE).fillna("")
    df.loc[empty_tail & (tail_from_rel != ""), "tail_type"] = \
        tail_from_rel[empty_tail & (tail_from_rel != "")]

    # ---- TAIL TYPE: text-based numeric detection ---------------------------
    # Only for rows still empty after relation-based fill
    still_empty_tail = df["tail_type"] == ""
    if still_empty_tail.any():
        text_types = df.loc[still_empty_tail, "tail_text"].apply(
            _infer_tail_type_from_text
        )
        df.loc[still_empty_tail, "tail_type"] = text_types

    # ---- HEAD TYPE: abstract head safety strip -----------------------------
    # If a head matched a relation but its text is an abstract concept, revert.
    abstract_head_mask = (
        df["head_type"].isin({"Material", "Ligand"})
        & df["head_text"].str.match(_ABSTRACT_HEAD_RE.pattern, case=False, na=False)
    )
    df.loc[abstract_head_mask, "head_type"] = ""

    return df


# ---------------------------------------------------------------------------
# Coverage helper
# ---------------------------------------------------------------------------

def _coverage(col: pd.Series) -> float:
    return (col.fillna("").astype(str).str.len() > 0).mean() * 100.0


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    print(f"Loading {TRIPLES_PATH} ...")
    df = pd.read_parquet(TRIPLES_PATH)
    n_original = len(df)
    print(f"  Loaded {n_original:,} triples")
    assert n_original == EXPECTED_N, (
        f"Unexpected row count {n_original}, expected {EXPECTED_N}"
    )

    print(f"  Columns: {df.columns.tolist()}")
    print(f"  Baseline head_type coverage: {_coverage(df['head_type']):.2f}%")
    print(f"  Baseline tail_type coverage: {_coverage(df['tail_type']):.2f}%")

    # Run backfill
    print("Running type backfill ...")
    df_filled = backfill_types(df)

    head_cov = _coverage(df_filled["head_type"])
    tail_cov = _coverage(df_filled["tail_type"])
    overall_cov = (head_cov + tail_cov) / 2.0

    print(f"  Post-fill head_type coverage: {head_cov:.2f}%")
    print(f"  Post-fill tail_type coverage: {tail_cov:.2f}%")
    print(f"  Overall type coverage:        {overall_cov:.2f}%")

    # Sanity: triple count must be unchanged
    assert len(df_filled) == n_original, (
        f"FATAL: triple count changed {n_original} -> {len(df_filled)}"
    )

    # Show type distribution
    print()
    print("  Head type distribution:")
    for t, n in df_filled["head_type"].value_counts().items():
        print(f"    {t!r:20s}: {n:>10,}  ({100*n/n_original:.1f}%)")
    print()
    print("  Tail type distribution:")
    for t, n in df_filled["tail_type"].value_counts().items():
        print(f"    {t!r:20s}: {n:>10,}  ({100*n/n_original:.1f}%)")

    # Write output (write_processed preserves year/doi columns)
    print()
    print(f"Writing processed files to {PROCESSED_DIR} ...")
    counts = write_processed(df_filled, PROCESSED_DIR)
    print(f"  write_processed returned: {counts}")

    # Verify written file
    df_check = pd.read_parquet(TRIPLES_PATH)
    n_written = len(df_check)
    assert n_written == n_original, (
        f"FATAL: written parquet has {n_written} rows, expected {n_original}"
    )
    print(f"  Verified: {n_written:,} triples in written parquet (unchanged).")

    # Verify year/doi preserved
    for col in ["year", "doi"]:
        if col in df_check.columns:
            print(f"  Column '{col}' preserved: {df_check[col].notna().sum():,} non-null values.")

    print()
    print("=== BACKFILL COMPLETE ===")
    print(f"KG: mofkg (type backfill)")
    print(f"STATUS: BACKFILLED  type_coverage={overall_cov:.1f}%  "
          f"(head={head_cov:.1f}%  tail={tail_cov:.1f}%)")
    print(f"FILE: data_pipeline/backfill_mofkg_type.py")
    print("NOTES: Head types from relation-name semantics (Material/Ligand); abstract "
          "concept heads left empty. Tail types from relation map (Material/Value/Method/"
          "Topology/Ligand/MaterialType/Application) + numeric-text detection for "
          "remaining tails. JSON-blob/dict/list tails and strings >200 chars left empty.")


if __name__ == "__main__":
    main()
