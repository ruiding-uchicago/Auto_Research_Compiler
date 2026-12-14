# Expanded templates for the 93 device architectures

Each template is expanded directly from the frozen schema with no added information. Nodes are the component roles that an architecture admits: its required coarse roles plus every endpoint referenced by its own domain–range rules. Edges are the rule-emitted relations from the architecture-specific rules and the shared rules of its device family in `contract/normalized_rule_index.json`. A compound selector expands into its admissible endpoint pairs, each marked `[selector alternative]`, and keeps its candidate sets. Forbidden rules act as constraints and emit no edges.

The machine-readable form is `all.json`; `../README.md` explains how to read a template.

---

## Summary

| Architecture | Roles | Rule-emitted edges | Required coarse roles | Required relations | Any-of relation groups | Min physical edges |
|---|---:|---:|---|---|---:|---:|
| `biointerface_delivery_scaffold\|antibiofilm` | 66 | 221 | active_layer species | — | 1 | 1 |
| `biointerface_delivery_scaffold\|antimicrobial_surface` | 66 | 221 | active_layer species | — | 1 | 1 |
| `biointerface_delivery_scaffold\|cell_interface` | 69 | 211 | support species | — | 1 | 1 |
| `biointerface_delivery_scaffold\|drug_delivery` | 74 | 217 | active_layer medium species | mass_transport | 1 | 1 |
| `biointerface_delivery_scaffold\|gene_delivery` | 69 | 180 | active_layer medium species | mass_transport | 1 | 1 |
| `biointerface_delivery_scaffold\|implant_interface` | 67 | 219 | support species | — | 1 | 1 |
| `biointerface_delivery_scaffold\|tissue_scaffold` | 67 | 211 | — | — | 1 | 1 |
| `catalytic_reactor\|advanced_oxidation` | 8 | 18 | active_layer species | — | 1 | 1 |
| `catalytic_reactor\|antimicrobial_ros` | 9 | 14 | active_layer species | — | 1 | 1 |
| `catalytic_reactor\|biocatalytic` | 9 | 12 | active_layer species | catalytic_activation | 0 | 1 |
| `catalytic_reactor\|heterogeneous` | 14 | 27 | active_layer species | catalytic_activation | 1 | 1 |
| `catalytic_reactor\|homogeneous` | 10 | 12 | active_layer species | catalytic_activation | 0 | 1 |
| `catalytic_reactor\|photocatalytic` | 15 | 39 | active_layer species | catalytic_activation optical_excitation | 1 | 1 |
| `catalytic_reactor\|thermocatalytic` | 15 | 30 | active_layer species | catalytic_activation | 1 | 1 |
| `electrochemical_cell\|battery_full_cell` | 26 | 102 | electrode electrolyte | electronic_contact ionic_transport | 0 | 1 |
| `electrochemical_cell\|battery_half_cell` | 28 | 128 | electrode electrolyte | electronic_contact ionic_transport | 0 | 1 |
| `electrochemical_cell\|corrosion_cell` | 32 | 79 | electrode electrolyte | ionic_transport interfacial_charge_transfer | 0 | 1 |
| `electrochemical_cell\|coupled_recycling_electrolysis` | 31 | 92 | electrode electrolyte species | electronic_contact ionic_transport interfacial_charge_transfer | 1 | 1 |
| `electrochemical_cell\|electrocatalysis` | 36 | 99 | electrode electrolyte species | electronic_contact ionic_transport interfacial_charge_transfer | 1 | 1 |
| `electrochemical_cell\|electrochemical_sensor` | 39 | 94 | electrode electrolyte species | electronic_contact ionic_transport | 1 | 1 |
| `electrochemical_cell\|flow_cell` | 33 | 93 | electrode electrolyte medium | electronic_contact ionic_transport mass_transport | 0 | 1 |
| `electrochemical_cell\|membrane_electrode_assembly` | 36 | 86 | electrode medium | electronic_contact ionic_transport mass_transport | 1 | 1 |
| `electrochemical_cell\|photoelectrochemical` | 35 | 106 | electrode electrolyte active_layer | electronic_contact ionic_transport optical_excitation | 1 | 1 |
| `electrochemical_cell\|supercapacitor` | 27 | 111 | electrode electrolyte | electronic_contact ionic_transport | 0 | 1 |
| `electrochemical_cell\|three_electrode` | 30 | 94 | electrode electrolyte | electronic_contact ionic_transport | 0 | 1 |
| `electromechanical_transducer\|capacitive_pressure` | 18 | 17 | electrode dielectric structural_phase | capacitive_coupling field_transduction mechanical_load_transfer | 0 | 1 |
| `electromechanical_transducer\|mems_actuator` | 18 | 19 | active_layer structural_phase | field_transduction mechanical_load_transfer | 0 | 1 |
| `electromechanical_transducer\|piezoelectric_actuator` | 15 | 18 | active_layer structural_phase | field_transduction mechanical_load_transfer | 0 | 1 |
| `electromechanical_transducer\|piezoelectric_sensor` | 18 | 21 | active_layer structural_phase | field_transduction mechanical_load_transfer | 0 | 1 |
| `electromechanical_transducer\|qcm` | 21 | 33 | active_layer structural_phase | field_transduction mechanical_load_transfer | 1 | 1 |
| `electromechanical_transducer\|resonator` | 18 | 21 | active_layer structural_phase | field_transduction mechanical_load_transfer | 0 | 1 |
| `electromechanical_transducer\|saw` | 16 | 19 | active_layer structural_phase | field_transduction mechanical_load_transfer | 0 | 1 |
| `electromechanical_transducer\|soft_actuator` | 21 | 25 | active_layer structural_phase | — | 0 | 1 |
| `field_effect_device\|biofet` | 52 | 220 | electrode active_layer species | electronic_contact capacitive_coupling | 1 | 1 |
| `field_effect_device\|dual_gate` | 38 | 72 | electrode active_layer | electronic_contact capacitive_coupling | 0 | 1 |
| `field_effect_device\|floating_gate` | 40 | 67 | electrode active_layer dielectric | electronic_contact capacitive_coupling | 0 | 1 |
| `field_effect_device\|phototransistor` | 39 | 78 | electrode active_layer | electronic_contact capacitive_coupling optical_excitation | 0 | 1 |
| `field_effect_device\|remote_electrolyte_gated` | 41 | 92 | electrode active_layer electrolyte | electronic_contact capacitive_coupling | 1 | 1 |
| `field_effect_device\|standard` | 39 | 79 | electrode active_layer | electronic_contact capacitive_coupling | 0 | 1 |
| `interfacial_functional_surface\|adsorptive_surface` | 30 | 415 | support recognition_interface species | mechanical_support surface_binding | 0 | 1 |
| `interfacial_functional_surface\|antifouling` | 30 | 378 | support recognition_interface species | mechanical_support | 1 | 1 |
| `interfacial_functional_surface\|corrosion_barrier` | 26 | 272 | support | mechanical_support protective_barrier | 1 | 1 |
| `interfacial_functional_surface\|functionalized_surface` | 42 | 1129 | support recognition_interface | mechanical_support | 1 | 1 |
| `interfacial_functional_surface\|passivation` | 27 | 194 | support | mechanical_support protective_barrier | 0 | 1 |
| `interfacial_functional_surface\|protective_coating` | 28 | 312 | support | mechanical_support protective_barrier | 0 | 1 |
| `intrinsic_material_system\|composite` | 8 | 11 | active_layer | constituent_of | 0 | 1 |
| `intrinsic_material_system\|heterostructure` | 6 | 7 | active_layer | — | 1 | 1 |
| `intrinsic_material_system\|process_conditioned_material` | 7 | 10 | active_layer | — | 1 | 1 |
| `intrinsic_material_system\|single_material` | 4 | 3 | active_layer | — | 0 | 0 |
| `intrinsic_material_system\|surface_adsorption_pair` | 7 | 8 | active_layer species | surface_binding | 0 | 1 |
| `junction_stack_device\|light_emitter` | 22 | 41 | electrode active_layer | electronic_contact | 0 | 1 |
| `junction_stack_device\|photodetector` | 21 | 39 | electrode active_layer | electronic_contact optical_excitation | 1 | 1 |
| `junction_stack_device\|pin_stack` | 20 | 37 | electrode active_layer transport_layer | electronic_contact space_charge_junction | 0 | 1 |
| `junction_stack_device\|pn_diode` | 21 | 36 | electrode active_layer | electronic_contact space_charge_junction | 0 | 1 |
| `junction_stack_device\|schottky` | 21 | 35 | electrode active_layer | electronic_contact space_charge_junction | 0 | 1 |
| `junction_stack_device\|solar_cell` | 21 | 44 | electrode active_layer | electronic_contact optical_excitation | 1 | 1 |
| `junction_stack_device\|tandem` | 21 | 40 | electrode active_layer transport_layer | electronic_contact optical_excitation | 1 | 1 |
| `optical_assay\|colorimetric` | 37 | 369 | active_layer species | optical_excitation | 1 | 1 |
| `optical_assay\|fluorescence` | 37 | 422 | active_layer species | optical_excitation | 1 | 1 |
| `optical_assay\|photoluminescence` | 36 | 417 | active_layer | optical_excitation | 0 | 1 |
| `optical_assay\|plasmonic_resonance` | 37 | 364 | active_layer species | optical_excitation | 1 | 1 |
| `optical_assay\|raman` | 36 | 363 | active_layer | optical_excitation | 0 | 1 |
| `optical_assay\|sers_microfluidic` | 37 | 363 | active_layer species | optical_excitation | 1 | 1 |
| `resistive_switching_transducer\|chemiresistive_gas_sensor` | 17 | 19 | electrode active_layer species | electronic_contact | 1 | 1 |
| `resistive_switching_transducer\|magnetoresistive` | 8 | 7 | electrode active_layer | electronic_contact field_transduction | 0 | 1 |
| `resistive_switching_transducer\|memristor` | 12 | 15 | electrode active_layer | electronic_contact | 1 | 1 |
| `resistive_switching_transducer\|phase_change_memory` | 11 | 11 | electrode active_layer | electronic_contact | 1 | 1 |
| `resistive_switching_transducer\|photoconductive` | 10 | 10 | electrode active_layer | electronic_contact optical_excitation | 0 | 1 |
| `resistive_switching_transducer\|piezoresistive_sensor` | 13 | 12 | electrode active_layer | electronic_contact field_transduction | 0 | 1 |
| `resistive_switching_transducer\|simple_two_terminal` | 7 | 6 | electrode active_layer | electronic_contact | 0 | 1 |
| `resistive_switching_transducer\|thermoresistive` | 9 | 7 | electrode active_layer | electronic_contact field_transduction | 0 | 1 |
| `selective_transport_module\|chromatographic_separation` | 18 | 52 | active_layer medium species | mass_transport | 1 | 1 |
| `selective_transport_module\|crystallization_capture` | 14 | 38 | medium species | mass_transport | 1 | 1 |
| `selective_transport_module\|ion_exchange` | 21 | 76 | barrier_membrane species | — | 1 | 1 |
| `selective_transport_module\|leaching_extraction` | 16 | 45 | medium species active_layer | mass_transport | 1 | 1 |
| `selective_transport_module\|liquid_liquid_extraction` | 20 | 57 | medium species | mass_transport | 0 | 1 |
| `selective_transport_module\|membrane_distillation` | 17 | 42 | barrier_membrane medium species | selective_permeation | 1 | 1 |
| `selective_transport_module\|nonbio_release` | 16 | 34 | active_layer medium species | mass_transport | 1 | 1 |
| `selective_transport_module\|pressure_driven_membrane` | 23 | 77 | barrier_membrane medium species | selective_permeation | 0 | 1 |
| `selective_transport_module\|solid_phase_extraction` | 20 | 54 | active_layer medium species | surface_binding mass_transport | 0 | 1 |
| `selective_transport_module\|sorption_contactor` | 28 | 89 | active_layer species | surface_binding | 1 | 1 |
| `structural_load_path\|adhesive_joint` | 14 | 18 | structural_phase | mechanical_load_transfer | 0 | 1 |
| `structural_load_path\|fiber_reinforced` | 14 | 15 | structural_phase | mechanical_load_transfer | 0 | 1 |
| `structural_load_path\|fracture_fatigue` | 13 | 15 | structural_phase | mechanical_load_transfer | 0 | 1 |
| `structural_load_path\|laminate` | 16 | 21 | structural_phase | mechanical_load_transfer | 0 | 1 |
| `structural_load_path\|particle_filled` | 13 | 13 | structural_phase | mechanical_load_transfer | 0 | 1 |
| `structural_load_path\|scaffold_mechanics` | 17 | 21 | structural_phase | mechanical_load_transfer | 0 | 1 |
| `structural_load_path\|tribology` | 14 | 12 | structural_phase | mechanical_load_transfer | 1 | 1 |
| `thermal_management_system\|heat_spreader_sink` | 24 | 69 | thermal_path | thermal_transport | 0 | 1 |
| `thermal_management_system\|package_thermal` | 31 | 92 | thermal_path | thermal_transport | 0 | 1 |
| `thermal_management_system\|phase_change_thermal` | 30 | 59 | thermal_path | thermal_transport | 0 | 1 |
| `thermal_management_system\|thermal_interface` | 35 | 59 | thermal_path | thermal_transport | 0 | 1 |
| `thermal_management_system\|thermoelectric_module` | 23 | 53 | thermal_path electrode | thermal_transport electronic_contact field_transduction | 0 | 1 |

## Architectures

### biointerface_delivery_scaffold

#### `antibiofilm`

Required coarse roles `['active_layer', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Any-of relation groups: {`phase_contact`, `surface_binding`}

**Roles 66**: `active_layer` · `ald` · `antimicrobial_active` · `binder` · `bioactive_phase` · `biointerface_layer` · `biological_medium` · `biological_response` · `cargo` · `carrier_vehicle` · `co_catalyst` · `co_reactant` · `concentration` · `contaminant` · `coordination` · `crosslinker` · `curing` · `diffusion_layer` · `dopant` · `drop_casting` · `electrodeposition` · `electrostatic` · `encapsulation_layer` · `exposure_duration` · `filler_phase` · `flexible_substrate` · `gel_electrolyte` · `guest_species` · `hydrogen_bonding` · `hydrophobic` · `illumination` · `implant_substrate` · `interfacial_debonding` · `interfacial_layer` · `ligand` · `liquid_electrolyte` · `mass_transport_limited` · `matrix_phase` · `mechanical_strain` · `mechanical_stress` · `membrane_disruption` · `partitioning` · `passivation_filming` · `passivation_layer` · `permeating_species` · `ph` · `plasma_treatment` · `printing` · `process` · `product` · `protective_coating` · `pvd_sputtering` · `reactant` · `release_medium` · `ros_generation` · `scaffold_matrix` · `selective_layer` · `species` · `spin_coating` · `structural_scaffold` · `substrate` · `surface_functionalization` · `surface_pretreatment` · `target_organism` · `temperature` · `uv_ozone_treatment`

**Edges 221**

```
ald                        --process_treatment     --> implant_substrate
ald                        --process_treatment     --> passivation_layer
antimicrobial_active       --catalytic_activation  --> co_reactant  [selector alternative]
antimicrobial_active       --catalytic_activation  --> reactant  [selector alternative]
antimicrobial_active       --constituent_of        --> carrier_vehicle
antimicrobial_active       --constituent_of        --> protective_coating
antimicrobial_active       --ionic_transport       --> species
antimicrobial_active       --mass_transport        --> cargo
antimicrobial_active       --mechanical_load_transfer--> protective_coating
antimicrobial_active       --phase_contact         --> target_organism
antimicrobial_active       --surface_binding       --> target_organism
binder                     --constituent_of        --> carrier_vehicle
bioactive_phase            --catalytic_activation  --> co_reactant  [selector alternative]
bioactive_phase            --catalytic_activation  --> reactant  [selector alternative]
bioactive_phase            --constituent_of        --> carrier_vehicle
bioactive_phase            --constituent_of        --> protective_coating
bioactive_phase            --ionic_transport       --> species
bioactive_phase            --mass_transport        --> cargo
bioactive_phase            --mechanical_load_transfer--> protective_coating
bioactive_phase            --phase_contact         --> target_organism
bioactive_phase            --surface_binding       --> target_organism
biointerface_layer         --phase_contact         --> target_organism
biointerface_layer         --protective_barrier    --> antimicrobial_active
biointerface_layer         --protective_barrier    --> implant_substrate
biointerface_layer         --protective_barrier    --> protective_coating
biointerface_layer         --protective_barrier    --> structural_scaffold
biointerface_layer         --surface_binding       --> target_organism
biological_medium          --mass_transport        --> cargo
biological_medium          --selective_permeation  --> selective_layer
biological_response        --mechanism_effect      --> biointerface_layer
biological_response        --mechanism_effect      --> carrier_vehicle
biological_response        --mechanism_effect      --> scaffold_matrix
biological_response        --mechanism_effect      --> species
biological_response        --mechanism_effect      --> structural_scaffold
cargo                      --selective_permeation  --> passivation_layer  [selector alternative]
carrier_vehicle            --catalytic_activation  --> co_reactant  [selector alternative]
carrier_vehicle            --catalytic_activation  --> reactant  [selector alternative]
carrier_vehicle            --mass_transport        --> cargo
carrier_vehicle            --phase_contact         --> target_organism
carrier_vehicle            --surface_binding       --> target_organism
co_catalyst                --catalytic_activation  --> co_reactant  [selector alternative]
co_catalyst                --catalytic_activation  --> reactant  [selector alternative]
co_reactant                --reaction_conversion   --> product
co_reactant                --selective_permeation  --> passivation_layer  [selector alternative]
concentration              --operating_condition   --> biological_medium
concentration              --operating_condition   --> cargo
concentration              --operating_condition   --> release_medium
concentration              --operating_condition   --> species
concentration              --operating_condition   --> target_organism
contaminant                --selective_permeation  --> passivation_layer  [selector alternative]
coordination               --mechanism_effect      --> cargo
curing                     --process_treatment     --> biointerface_layer
curing                     --process_treatment     --> carrier_vehicle
curing                     --process_treatment     --> crosslinker
curing                     --process_treatment     --> scaffold_matrix
diffusion_layer            --mass_transport        --> biological_medium
diffusion_layer            --mass_transport        --> cargo
dopant                     --constituent_of        --> protective_coating
drop_casting               --process_treatment     --> biointerface_layer
drop_casting               --process_treatment     --> implant_substrate
drop_casting               --process_treatment     --> protective_coating
electrodeposition          --process_treatment     --> implant_substrate
electrodeposition          --process_treatment     --> protective_coating
electrostatic              --mechanism_effect      --> cargo
encapsulation_layer        --ionic_transport       --> species
encapsulation_layer        --protective_barrier    --> implant_substrate
encapsulation_layer        --protective_barrier    --> structural_scaffold
exposure_duration          --operating_condition   --> biointerface_layer
exposure_duration          --operating_condition   --> biological_medium
exposure_duration          --operating_condition   --> cargo
exposure_duration          --operating_condition   --> carrier_vehicle
exposure_duration          --operating_condition   --> species
exposure_duration          --operating_condition   --> target_organism
filler_phase               --constituent_of        --> protective_coating
flexible_substrate         --mass_transport        --> cargo  [selector alternative]
flexible_substrate         --mass_transport        --> co_reactant  [selector alternative]
flexible_substrate         --mass_transport        --> permeating_species  [selector alternative]
flexible_substrate         --mass_transport        --> product  [selector alternative]
flexible_substrate         --mass_transport        --> reactant  [selector alternative]
gel_electrolyte            --ionic_transport       --> species
guest_species              --selective_permeation  --> passivation_layer  [selector alternative]
hydrogen_bonding           --mechanism_effect      --> cargo
hydrophobic                --mechanism_effect      --> cargo
illumination               --operating_condition   --> antimicrobial_active
illumination               --operating_condition   --> bioactive_phase
illumination               --operating_condition   --> cargo
illumination               --operating_condition   --> carrier_vehicle
illumination               --operating_condition   --> protective_coating
implant_substrate          --mass_transport        --> cargo  [selector alternative]
implant_substrate          --mass_transport        --> co_reactant  [selector alternative]
implant_substrate          --mass_transport        --> permeating_species  [selector alternative]
implant_substrate          --mass_transport        --> product  [selector alternative]
implant_substrate          --mass_transport        --> reactant  [selector alternative]
implant_substrate          --mechanical_load_transfer--> protective_coating
implant_substrate          --mechanical_support    --> antimicrobial_active
implant_substrate          --mechanical_support    --> bioactive_phase
implant_substrate          --mechanical_support    --> biointerface_layer
implant_substrate          --mechanical_support    --> protective_coating
implant_substrate          --phase_contact         --> target_organism
implant_substrate          --surface_binding       --> target_organism
interfacial_debonding      --mechanism_effect      --> protective_coating
interfacial_layer          --mass_transport        --> cargo  [selector alternative]
interfacial_layer          --mass_transport        --> co_reactant  [selector alternative]
interfacial_layer          --mass_transport        --> permeating_species  [selector alternative]
interfacial_layer          --mass_transport        --> product  [selector alternative]
interfacial_layer          --mass_transport        --> reactant  [selector alternative]
ligand                     --constituent_of        --> biointerface_layer
liquid_electrolyte         --ionic_transport       --> species
mass_transport_limited     --mechanism_effect      --> cargo
matrix_phase               --mass_transport        --> cargo  [selector alternative]
matrix_phase               --mass_transport        --> co_reactant  [selector alternative]
matrix_phase               --mass_transport        --> permeating_species  [selector alternative]
matrix_phase               --mass_transport        --> product  [selector alternative]
matrix_phase               --mass_transport        --> reactant  [selector alternative]
mechanical_strain          --operating_condition   --> implant_substrate
mechanical_strain          --operating_condition   --> protective_coating
mechanical_strain          --operating_condition   --> scaffold_matrix
mechanical_strain          --operating_condition   --> structural_scaffold
mechanical_stress          --operating_condition   --> implant_substrate
mechanical_stress          --operating_condition   --> protective_coating
mechanical_stress          --operating_condition   --> scaffold_matrix
mechanical_stress          --operating_condition   --> structural_scaffold
membrane_disruption        --mechanism_effect      --> target_organism
partitioning               --mechanism_effect      --> cargo
passivation_filming        --mechanism_effect      --> implant_substrate
passivation_layer          --ionic_transport       --> species
passivation_layer          --phase_contact         --> target_organism
passivation_layer          --protective_barrier    --> implant_substrate
passivation_layer          --protective_barrier    --> protective_coating
passivation_layer          --protective_barrier    --> structural_scaffold
passivation_layer          --selective_permeation  --> cargo  [selector alternative]
passivation_layer          --selective_permeation  --> co_reactant  [selector alternative]
passivation_layer          --selective_permeation  --> contaminant  [selector alternative]
passivation_layer          --selective_permeation  --> guest_species  [selector alternative]
passivation_layer          --selective_permeation  --> permeating_species  [selector alternative]
passivation_layer          --selective_permeation  --> product  [selector alternative]
passivation_layer          --selective_permeation  --> reactant  [selector alternative]
passivation_layer          --surface_binding       --> target_organism
permeating_species         --selective_permeation  --> passivation_layer  [selector alternative]
ph                         --operating_condition   --> antimicrobial_active
ph                         --operating_condition   --> biological_medium
ph                         --operating_condition   --> cargo
ph                         --operating_condition   --> carrier_vehicle
ph                         --operating_condition   --> protective_coating
ph                         --operating_condition   --> release_medium
plasma_treatment           --process_treatment     --> biointerface_layer
plasma_treatment           --process_treatment     --> implant_substrate
printing                   --process_treatment     --> carrier_vehicle
printing                   --process_treatment     --> scaffold_matrix
printing                   --process_treatment     --> structural_scaffold
process                    --process_treatment     --> biointerface_layer
process                    --process_treatment     --> carrier_vehicle
process                    --process_treatment     --> implant_substrate
process                    --process_treatment     --> protective_coating
process                    --process_treatment     --> scaffold_matrix
process                    --process_treatment     --> structural_scaffold
product                    --selective_permeation  --> passivation_layer  [selector alternative]
protective_coating         --mass_transport        --> cargo  [selector alternative]
protective_coating         --mass_transport        --> co_reactant  [selector alternative]
protective_coating         --mass_transport        --> permeating_species  [selector alternative]
protective_coating         --mass_transport        --> product  [selector alternative]
protective_coating         --mass_transport        --> reactant  [selector alternative]
protective_coating         --mechanical_support    --> antimicrobial_active
protective_coating         --mechanical_support    --> biointerface_layer
protective_coating         --phase_contact         --> target_organism
protective_coating         --surface_binding       --> target_organism
pvd_sputtering             --process_treatment     --> implant_substrate
pvd_sputtering             --process_treatment     --> protective_coating
reactant                   --reaction_conversion   --> product
reactant                   --selective_permeation  --> passivation_layer  [selector alternative]
release_medium             --mass_transport        --> cargo
ros_generation             --mechanism_effect      --> antimicrobial_active
ros_generation             --mechanism_effect      --> target_organism
scaffold_matrix            --mass_transport        --> cargo  [selector alternative]
scaffold_matrix            --mass_transport        --> co_reactant  [selector alternative]
scaffold_matrix            --mass_transport        --> permeating_species  [selector alternative]
scaffold_matrix            --mass_transport        --> product  [selector alternative]
scaffold_matrix            --mass_transport        --> reactant  [selector alternative]
selective_layer            --selective_permeation  --> biological_medium
spin_coating               --process_treatment     --> biointerface_layer
spin_coating               --process_treatment     --> implant_substrate
spin_coating               --process_treatment     --> protective_coating
structural_scaffold        --mass_transport        --> cargo  [selector alternative]
structural_scaffold        --mass_transport        --> co_reactant  [selector alternative]
structural_scaffold        --mass_transport        --> permeating_species  [selector alternative]
structural_scaffold        --mass_transport        --> product  [selector alternative]
structural_scaffold        --mass_transport        --> reactant  [selector alternative]
structural_scaffold        --mechanical_load_transfer--> protective_coating
structural_scaffold        --mechanical_support    --> antimicrobial_active
structural_scaffold        --mechanical_support    --> bioactive_phase
structural_scaffold        --mechanical_support    --> biointerface_layer
structural_scaffold        --mechanical_support    --> protective_coating
structural_scaffold        --phase_contact         --> target_organism
structural_scaffold        --surface_binding       --> target_organism
substrate                  --mass_transport        --> cargo  [selector alternative]
substrate                  --mass_transport        --> co_reactant  [selector alternative]
substrate                  --mass_transport        --> permeating_species  [selector alternative]
substrate                  --mass_transport        --> product  [selector alternative]
substrate                  --mass_transport        --> reactant  [selector alternative]
surface_functionalization  --catalytic_activation  --> co_reactant  [selector alternative]
surface_functionalization  --catalytic_activation  --> reactant  [selector alternative]
surface_functionalization  --constituent_of        --> biointerface_layer
surface_functionalization  --constituent_of        --> carrier_vehicle
surface_functionalization  --phase_contact         --> target_organism
surface_functionalization  --protective_barrier    --> antimicrobial_active
surface_functionalization  --protective_barrier    --> implant_substrate
surface_functionalization  --protective_barrier    --> protective_coating
surface_functionalization  --protective_barrier    --> structural_scaffold
surface_functionalization  --surface_binding       --> target_organism
surface_pretreatment       --process_treatment     --> biointerface_layer
surface_pretreatment       --process_treatment     --> implant_substrate
temperature                --operating_condition   --> antimicrobial_active
temperature                --operating_condition   --> biological_medium
temperature                --operating_condition   --> cargo
temperature                --operating_condition   --> carrier_vehicle
temperature                --operating_condition   --> implant_substrate
temperature                --operating_condition   --> process
temperature                --operating_condition   --> protective_coating
temperature                --operating_condition   --> release_medium
uv_ozone_treatment         --process_treatment     --> biointerface_layer
uv_ozone_treatment         --process_treatment     --> implant_substrate
```

#### `antimicrobial_surface`

Required coarse roles `['active_layer', 'species']` · required fine-role groups `[['target_organism']]` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Any-of relation groups: {`phase_contact`, `surface_binding`}

**Roles 66**: `active_layer` · `ald` · `antimicrobial_active` · `binder` · `bioactive_phase` · `biointerface_layer` · `biological_medium` · `biological_response` · `cargo` · `carrier_vehicle` · `co_catalyst` · `co_reactant` · `concentration` · `contaminant` · `coordination` · `crosslinker` · `curing` · `diffusion_layer` · `dopant` · `drop_casting` · `electrodeposition` · `electrostatic` · `encapsulation_layer` · `exposure_duration` · `filler_phase` · `flexible_substrate` · `gel_electrolyte` · `guest_species` · `hydrogen_bonding` · `hydrophobic` · `illumination` · `implant_substrate` · `interfacial_debonding` · `interfacial_layer` · `ligand` · `liquid_electrolyte` · `mass_transport_limited` · `matrix_phase` · `mechanical_strain` · `mechanical_stress` · `membrane_disruption` · `partitioning` · `passivation_filming` · `passivation_layer` · `permeating_species` · `ph` · `plasma_treatment` · `printing` · `process` · `product` · `protective_coating` · `pvd_sputtering` · `reactant` · `release_medium` · `ros_generation` · `scaffold_matrix` · `selective_layer` · `species` · `spin_coating` · `structural_scaffold` · `substrate` · `surface_functionalization` · `surface_pretreatment` · `target_organism` · `temperature` · `uv_ozone_treatment`

**Edges 221**

```
ald                        --process_treatment     --> implant_substrate
ald                        --process_treatment     --> passivation_layer
antimicrobial_active       --catalytic_activation  --> co_reactant  [selector alternative]
antimicrobial_active       --catalytic_activation  --> reactant  [selector alternative]
antimicrobial_active       --constituent_of        --> carrier_vehicle
antimicrobial_active       --constituent_of        --> protective_coating
antimicrobial_active       --ionic_transport       --> species
antimicrobial_active       --mass_transport        --> cargo
antimicrobial_active       --mechanical_load_transfer--> protective_coating
antimicrobial_active       --phase_contact         --> target_organism
antimicrobial_active       --surface_binding       --> target_organism
binder                     --constituent_of        --> carrier_vehicle
bioactive_phase            --catalytic_activation  --> co_reactant  [selector alternative]
bioactive_phase            --catalytic_activation  --> reactant  [selector alternative]
bioactive_phase            --constituent_of        --> carrier_vehicle
bioactive_phase            --constituent_of        --> protective_coating
bioactive_phase            --ionic_transport       --> species
bioactive_phase            --mass_transport        --> cargo
bioactive_phase            --mechanical_load_transfer--> protective_coating
bioactive_phase            --phase_contact         --> target_organism
bioactive_phase            --surface_binding       --> target_organism
biointerface_layer         --phase_contact         --> target_organism
biointerface_layer         --protective_barrier    --> antimicrobial_active
biointerface_layer         --protective_barrier    --> implant_substrate
biointerface_layer         --protective_barrier    --> protective_coating
biointerface_layer         --protective_barrier    --> structural_scaffold
biointerface_layer         --surface_binding       --> target_organism
biological_medium          --mass_transport        --> cargo
biological_medium          --selective_permeation  --> selective_layer
biological_response        --mechanism_effect      --> biointerface_layer
biological_response        --mechanism_effect      --> carrier_vehicle
biological_response        --mechanism_effect      --> scaffold_matrix
biological_response        --mechanism_effect      --> species
biological_response        --mechanism_effect      --> structural_scaffold
cargo                      --selective_permeation  --> passivation_layer  [selector alternative]
carrier_vehicle            --catalytic_activation  --> co_reactant  [selector alternative]
carrier_vehicle            --catalytic_activation  --> reactant  [selector alternative]
carrier_vehicle            --mass_transport        --> cargo
carrier_vehicle            --phase_contact         --> target_organism
carrier_vehicle            --surface_binding       --> target_organism
co_catalyst                --catalytic_activation  --> co_reactant  [selector alternative]
co_catalyst                --catalytic_activation  --> reactant  [selector alternative]
co_reactant                --reaction_conversion   --> product
co_reactant                --selective_permeation  --> passivation_layer  [selector alternative]
concentration              --operating_condition   --> biological_medium
concentration              --operating_condition   --> cargo
concentration              --operating_condition   --> release_medium
concentration              --operating_condition   --> species
concentration              --operating_condition   --> target_organism
contaminant                --selective_permeation  --> passivation_layer  [selector alternative]
coordination               --mechanism_effect      --> cargo
curing                     --process_treatment     --> biointerface_layer
curing                     --process_treatment     --> carrier_vehicle
curing                     --process_treatment     --> crosslinker
curing                     --process_treatment     --> scaffold_matrix
diffusion_layer            --mass_transport        --> biological_medium
diffusion_layer            --mass_transport        --> cargo
dopant                     --constituent_of        --> protective_coating
drop_casting               --process_treatment     --> biointerface_layer
drop_casting               --process_treatment     --> implant_substrate
drop_casting               --process_treatment     --> protective_coating
electrodeposition          --process_treatment     --> implant_substrate
electrodeposition          --process_treatment     --> protective_coating
electrostatic              --mechanism_effect      --> cargo
encapsulation_layer        --ionic_transport       --> species
encapsulation_layer        --protective_barrier    --> implant_substrate
encapsulation_layer        --protective_barrier    --> structural_scaffold
exposure_duration          --operating_condition   --> biointerface_layer
exposure_duration          --operating_condition   --> biological_medium
exposure_duration          --operating_condition   --> cargo
exposure_duration          --operating_condition   --> carrier_vehicle
exposure_duration          --operating_condition   --> species
exposure_duration          --operating_condition   --> target_organism
filler_phase               --constituent_of        --> protective_coating
flexible_substrate         --mass_transport        --> cargo  [selector alternative]
flexible_substrate         --mass_transport        --> co_reactant  [selector alternative]
flexible_substrate         --mass_transport        --> permeating_species  [selector alternative]
flexible_substrate         --mass_transport        --> product  [selector alternative]
flexible_substrate         --mass_transport        --> reactant  [selector alternative]
gel_electrolyte            --ionic_transport       --> species
guest_species              --selective_permeation  --> passivation_layer  [selector alternative]
hydrogen_bonding           --mechanism_effect      --> cargo
hydrophobic                --mechanism_effect      --> cargo
illumination               --operating_condition   --> antimicrobial_active
illumination               --operating_condition   --> bioactive_phase
illumination               --operating_condition   --> cargo
illumination               --operating_condition   --> carrier_vehicle
illumination               --operating_condition   --> protective_coating
implant_substrate          --mass_transport        --> cargo  [selector alternative]
implant_substrate          --mass_transport        --> co_reactant  [selector alternative]
implant_substrate          --mass_transport        --> permeating_species  [selector alternative]
implant_substrate          --mass_transport        --> product  [selector alternative]
implant_substrate          --mass_transport        --> reactant  [selector alternative]
implant_substrate          --mechanical_load_transfer--> protective_coating
implant_substrate          --mechanical_support    --> antimicrobial_active
implant_substrate          --mechanical_support    --> bioactive_phase
implant_substrate          --mechanical_support    --> biointerface_layer
implant_substrate          --mechanical_support    --> protective_coating
implant_substrate          --phase_contact         --> target_organism
implant_substrate          --surface_binding       --> target_organism
interfacial_debonding      --mechanism_effect      --> protective_coating
interfacial_layer          --mass_transport        --> cargo  [selector alternative]
interfacial_layer          --mass_transport        --> co_reactant  [selector alternative]
interfacial_layer          --mass_transport        --> permeating_species  [selector alternative]
interfacial_layer          --mass_transport        --> product  [selector alternative]
interfacial_layer          --mass_transport        --> reactant  [selector alternative]
ligand                     --constituent_of        --> biointerface_layer
liquid_electrolyte         --ionic_transport       --> species
mass_transport_limited     --mechanism_effect      --> cargo
matrix_phase               --mass_transport        --> cargo  [selector alternative]
matrix_phase               --mass_transport        --> co_reactant  [selector alternative]
matrix_phase               --mass_transport        --> permeating_species  [selector alternative]
matrix_phase               --mass_transport        --> product  [selector alternative]
matrix_phase               --mass_transport        --> reactant  [selector alternative]
mechanical_strain          --operating_condition   --> implant_substrate
mechanical_strain          --operating_condition   --> protective_coating
mechanical_strain          --operating_condition   --> scaffold_matrix
mechanical_strain          --operating_condition   --> structural_scaffold
mechanical_stress          --operating_condition   --> implant_substrate
mechanical_stress          --operating_condition   --> protective_coating
mechanical_stress          --operating_condition   --> scaffold_matrix
mechanical_stress          --operating_condition   --> structural_scaffold
membrane_disruption        --mechanism_effect      --> target_organism
partitioning               --mechanism_effect      --> cargo
passivation_filming        --mechanism_effect      --> implant_substrate
passivation_layer          --ionic_transport       --> species
passivation_layer          --phase_contact         --> target_organism
passivation_layer          --protective_barrier    --> implant_substrate
passivation_layer          --protective_barrier    --> protective_coating
passivation_layer          --protective_barrier    --> structural_scaffold
passivation_layer          --selective_permeation  --> cargo  [selector alternative]
passivation_layer          --selective_permeation  --> co_reactant  [selector alternative]
passivation_layer          --selective_permeation  --> contaminant  [selector alternative]
passivation_layer          --selective_permeation  --> guest_species  [selector alternative]
passivation_layer          --selective_permeation  --> permeating_species  [selector alternative]
passivation_layer          --selective_permeation  --> product  [selector alternative]
passivation_layer          --selective_permeation  --> reactant  [selector alternative]
passivation_layer          --surface_binding       --> target_organism
permeating_species         --selective_permeation  --> passivation_layer  [selector alternative]
ph                         --operating_condition   --> antimicrobial_active
ph                         --operating_condition   --> biological_medium
ph                         --operating_condition   --> cargo
ph                         --operating_condition   --> carrier_vehicle
ph                         --operating_condition   --> protective_coating
ph                         --operating_condition   --> release_medium
plasma_treatment           --process_treatment     --> biointerface_layer
plasma_treatment           --process_treatment     --> implant_substrate
printing                   --process_treatment     --> carrier_vehicle
printing                   --process_treatment     --> scaffold_matrix
printing                   --process_treatment     --> structural_scaffold
process                    --process_treatment     --> biointerface_layer
process                    --process_treatment     --> carrier_vehicle
process                    --process_treatment     --> implant_substrate
process                    --process_treatment     --> protective_coating
process                    --process_treatment     --> scaffold_matrix
process                    --process_treatment     --> structural_scaffold
product                    --selective_permeation  --> passivation_layer  [selector alternative]
protective_coating         --mass_transport        --> cargo  [selector alternative]
protective_coating         --mass_transport        --> co_reactant  [selector alternative]
protective_coating         --mass_transport        --> permeating_species  [selector alternative]
protective_coating         --mass_transport        --> product  [selector alternative]
protective_coating         --mass_transport        --> reactant  [selector alternative]
protective_coating         --mechanical_support    --> antimicrobial_active
protective_coating         --mechanical_support    --> biointerface_layer
protective_coating         --phase_contact         --> target_organism
protective_coating         --surface_binding       --> target_organism
pvd_sputtering             --process_treatment     --> implant_substrate
pvd_sputtering             --process_treatment     --> protective_coating
reactant                   --reaction_conversion   --> product
reactant                   --selective_permeation  --> passivation_layer  [selector alternative]
release_medium             --mass_transport        --> cargo
ros_generation             --mechanism_effect      --> antimicrobial_active
ros_generation             --mechanism_effect      --> target_organism
scaffold_matrix            --mass_transport        --> cargo  [selector alternative]
scaffold_matrix            --mass_transport        --> co_reactant  [selector alternative]
scaffold_matrix            --mass_transport        --> permeating_species  [selector alternative]
scaffold_matrix            --mass_transport        --> product  [selector alternative]
scaffold_matrix            --mass_transport        --> reactant  [selector alternative]
selective_layer            --selective_permeation  --> biological_medium
spin_coating               --process_treatment     --> biointerface_layer
spin_coating               --process_treatment     --> implant_substrate
spin_coating               --process_treatment     --> protective_coating
structural_scaffold        --mass_transport        --> cargo  [selector alternative]
structural_scaffold        --mass_transport        --> co_reactant  [selector alternative]
structural_scaffold        --mass_transport        --> permeating_species  [selector alternative]
structural_scaffold        --mass_transport        --> product  [selector alternative]
structural_scaffold        --mass_transport        --> reactant  [selector alternative]
structural_scaffold        --mechanical_load_transfer--> protective_coating
structural_scaffold        --mechanical_support    --> antimicrobial_active
structural_scaffold        --mechanical_support    --> bioactive_phase
structural_scaffold        --mechanical_support    --> biointerface_layer
structural_scaffold        --mechanical_support    --> protective_coating
structural_scaffold        --phase_contact         --> target_organism
structural_scaffold        --surface_binding       --> target_organism
substrate                  --mass_transport        --> cargo  [selector alternative]
substrate                  --mass_transport        --> co_reactant  [selector alternative]
substrate                  --mass_transport        --> permeating_species  [selector alternative]
substrate                  --mass_transport        --> product  [selector alternative]
substrate                  --mass_transport        --> reactant  [selector alternative]
surface_functionalization  --catalytic_activation  --> co_reactant  [selector alternative]
surface_functionalization  --catalytic_activation  --> reactant  [selector alternative]
surface_functionalization  --constituent_of        --> biointerface_layer
surface_functionalization  --constituent_of        --> carrier_vehicle
surface_functionalization  --phase_contact         --> target_organism
surface_functionalization  --protective_barrier    --> antimicrobial_active
surface_functionalization  --protective_barrier    --> implant_substrate
surface_functionalization  --protective_barrier    --> protective_coating
surface_functionalization  --protective_barrier    --> structural_scaffold
surface_functionalization  --surface_binding       --> target_organism
surface_pretreatment       --process_treatment     --> biointerface_layer
surface_pretreatment       --process_treatment     --> implant_substrate
temperature                --operating_condition   --> antimicrobial_active
temperature                --operating_condition   --> biological_medium
temperature                --operating_condition   --> cargo
temperature                --operating_condition   --> carrier_vehicle
temperature                --operating_condition   --> implant_substrate
temperature                --operating_condition   --> process
temperature                --operating_condition   --> protective_coating
temperature                --operating_condition   --> release_medium
uv_ozone_treatment         --process_treatment     --> biointerface_layer
uv_ozone_treatment         --process_treatment     --> implant_substrate
```

#### `cell_interface`

Required coarse roles `['support', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Any-of relation groups: {`phase_contact`, `surface_binding`, `mechanical_support`}

**Roles 69**: `ald` · `antibody` · `antimicrobial_active` · `aptamer` · `binder` · `binding_site` · `bioactive_phase` · `biointerface_layer` · `biological_medium` · `biological_response` · `cargo` · `carrier_vehicle` · `co_reactant` · `concentration` · `coordination` · `crosslinker` · `curing` · `diffusion_layer` · `drop_casting` · `electrodeposition` · `electrostatic` · `encapsulation_layer` · `enzyme` · `exposure_duration` · `filler_phase` · `flexible_substrate` · `gel_electrolyte` · `hydrogen_bonding` · `hydrophobic` · `illumination` · `implant_substrate` · `interfacial_debonding` · `interfacial_layer` · `ligand` · `liquid_electrolyte` · `mass_transport_limited` · `matrix_phase` · `mechanical_strain` · `mechanical_stress` · `membrane_disruption` · `partitioning` · `passivation_filming` · `passivation_layer` · `permeating_species` · `ph` · `plasma_treatment` · `printing` · `process` · `product` · `protective_coating` · `pvd_sputtering` · `reactant` · `receptor` · `reinforcement_phase` · `release_medium` · `ros_generation` · `scaffold_matrix` · `selective_layer` · `size_exclusion_layer` · `species` · `spin_coating` · `structural_scaffold` · `substrate` · `support` · `surface_functionalization` · `surface_pretreatment` · `target_organism` · `temperature` · `uv_ozone_treatment`

**Edges 211**

```
ald                        --process_treatment     --> implant_substrate
ald                        --process_treatment     --> passivation_layer
antibody                   --constituent_of        --> biointerface_layer
antimicrobial_active       --catalytic_activation  --> co_reactant  [selector alternative]
antimicrobial_active       --catalytic_activation  --> reactant  [selector alternative]
aptamer                    --constituent_of        --> biointerface_layer
binder                     --constituent_of        --> scaffold_matrix
binding_site               --surface_binding       --> species
bioactive_phase            --catalytic_activation  --> co_reactant  [selector alternative]
bioactive_phase            --catalytic_activation  --> reactant  [selector alternative]
bioactive_phase            --constituent_of        --> scaffold_matrix
bioactive_phase            --ionic_transport       --> species
bioactive_phase            --mass_transport        --> cargo
bioactive_phase            --phase_contact         --> species
bioactive_phase            --surface_binding       --> species
biointerface_layer         --phase_contact         --> biological_medium
biointerface_layer         --phase_contact         --> species
biointerface_layer         --protective_barrier    --> implant_substrate
biointerface_layer         --protective_barrier    --> protective_coating
biointerface_layer         --protective_barrier    --> structural_scaffold
biointerface_layer         --surface_binding       --> species
biological_medium          --mass_transport        --> cargo
biological_medium          --mass_transport        --> species
biological_medium          --selective_permeation  --> selective_layer
biological_response        --mechanism_effect      --> biointerface_layer
biological_response        --mechanism_effect      --> carrier_vehicle
biological_response        --mechanism_effect      --> scaffold_matrix
biological_response        --mechanism_effect      --> species
biological_response        --mechanism_effect      --> structural_scaffold
cargo                      --selective_permeation  --> size_exclusion_layer
carrier_vehicle            --ionic_transport       --> species
carrier_vehicle            --mass_transport        --> cargo
carrier_vehicle            --phase_contact         --> species
carrier_vehicle            --surface_binding       --> species
co_reactant                --reaction_conversion   --> product
concentration              --operating_condition   --> biological_medium
concentration              --operating_condition   --> cargo
concentration              --operating_condition   --> release_medium
concentration              --operating_condition   --> species
concentration              --operating_condition   --> target_organism
coordination               --mechanism_effect      --> cargo
crosslinker                --constituent_of        --> scaffold_matrix
curing                     --process_treatment     --> biointerface_layer
curing                     --process_treatment     --> carrier_vehicle
curing                     --process_treatment     --> crosslinker
curing                     --process_treatment     --> scaffold_matrix
diffusion_layer            --mass_transport        --> biological_medium
diffusion_layer            --mass_transport        --> cargo
drop_casting               --process_treatment     --> biointerface_layer
drop_casting               --process_treatment     --> implant_substrate
drop_casting               --process_treatment     --> protective_coating
electrodeposition          --process_treatment     --> implant_substrate
electrodeposition          --process_treatment     --> protective_coating
electrostatic              --mechanism_effect      --> cargo
encapsulation_layer        --ionic_transport       --> species
encapsulation_layer        --protective_barrier    --> implant_substrate
enzyme                     --catalytic_activation  --> co_reactant  [selector alternative]
enzyme                     --catalytic_activation  --> reactant  [selector alternative]
exposure_duration          --operating_condition   --> biointerface_layer
exposure_duration          --operating_condition   --> biological_medium
exposure_duration          --operating_condition   --> cargo
exposure_duration          --operating_condition   --> carrier_vehicle
exposure_duration          --operating_condition   --> species
exposure_duration          --operating_condition   --> target_organism
filler_phase               --constituent_of        --> scaffold_matrix
flexible_substrate         --mass_transport        --> cargo  [selector alternative]
flexible_substrate         --mass_transport        --> co_reactant  [selector alternative]
flexible_substrate         --mass_transport        --> permeating_species  [selector alternative]
flexible_substrate         --mass_transport        --> product  [selector alternative]
flexible_substrate         --mass_transport        --> reactant  [selector alternative]
gel_electrolyte            --ionic_transport       --> species
hydrogen_bonding           --mechanism_effect      --> cargo
hydrophobic                --mechanism_effect      --> cargo
illumination               --operating_condition   --> antimicrobial_active
illumination               --operating_condition   --> bioactive_phase
illumination               --operating_condition   --> cargo
illumination               --operating_condition   --> carrier_vehicle
illumination               --operating_condition   --> protective_coating
implant_substrate          --mass_transport        --> cargo  [selector alternative]
implant_substrate          --mass_transport        --> co_reactant  [selector alternative]
implant_substrate          --mass_transport        --> permeating_species  [selector alternative]
implant_substrate          --mass_transport        --> product  [selector alternative]
implant_substrate          --mass_transport        --> reactant  [selector alternative]
implant_substrate          --mechanical_load_transfer--> protective_coating
implant_substrate          --mechanical_support    --> biointerface_layer
implant_substrate          --mechanical_support    --> protective_coating
implant_substrate          --mechanical_support    --> surface_functionalization
implant_substrate          --phase_contact         --> biological_medium
implant_substrate          --phase_contact         --> species
implant_substrate          --surface_binding       --> species
interfacial_debonding      --mechanism_effect      --> protective_coating
interfacial_layer          --mass_transport        --> cargo  [selector alternative]
interfacial_layer          --mass_transport        --> co_reactant  [selector alternative]
interfacial_layer          --mass_transport        --> permeating_species  [selector alternative]
interfacial_layer          --mass_transport        --> product  [selector alternative]
interfacial_layer          --mass_transport        --> reactant  [selector alternative]
ligand                     --constituent_of        --> biointerface_layer
ligand                     --surface_binding       --> species
liquid_electrolyte         --ionic_transport       --> species
mass_transport_limited     --mechanism_effect      --> cargo
matrix_phase               --mass_transport        --> cargo  [selector alternative]
matrix_phase               --mass_transport        --> co_reactant  [selector alternative]
matrix_phase               --mass_transport        --> permeating_species  [selector alternative]
matrix_phase               --mass_transport        --> product  [selector alternative]
matrix_phase               --mass_transport        --> reactant  [selector alternative]
mechanical_strain          --operating_condition   --> implant_substrate
mechanical_strain          --operating_condition   --> protective_coating
mechanical_strain          --operating_condition   --> scaffold_matrix
mechanical_strain          --operating_condition   --> structural_scaffold
mechanical_stress          --operating_condition   --> implant_substrate
mechanical_stress          --operating_condition   --> protective_coating
mechanical_stress          --operating_condition   --> scaffold_matrix
mechanical_stress          --operating_condition   --> structural_scaffold
membrane_disruption        --mechanism_effect      --> target_organism
partitioning               --mechanism_effect      --> cargo
passivation_filming        --mechanism_effect      --> implant_substrate
passivation_layer          --ionic_transport       --> species
passivation_layer          --protective_barrier    --> implant_substrate
ph                         --operating_condition   --> antimicrobial_active
ph                         --operating_condition   --> biological_medium
ph                         --operating_condition   --> cargo
ph                         --operating_condition   --> carrier_vehicle
ph                         --operating_condition   --> protective_coating
ph                         --operating_condition   --> release_medium
plasma_treatment           --process_treatment     --> biointerface_layer
plasma_treatment           --process_treatment     --> implant_substrate
printing                   --process_treatment     --> carrier_vehicle
printing                   --process_treatment     --> scaffold_matrix
printing                   --process_treatment     --> structural_scaffold
process                    --process_treatment     --> biointerface_layer
process                    --process_treatment     --> carrier_vehicle
process                    --process_treatment     --> implant_substrate
process                    --process_treatment     --> protective_coating
process                    --process_treatment     --> scaffold_matrix
process                    --process_treatment     --> structural_scaffold
protective_coating         --mass_transport        --> cargo  [selector alternative]
protective_coating         --mass_transport        --> co_reactant  [selector alternative]
protective_coating         --mass_transport        --> permeating_species  [selector alternative]
protective_coating         --mass_transport        --> product  [selector alternative]
protective_coating         --mass_transport        --> reactant  [selector alternative]
protective_coating         --mechanical_load_transfer--> bioactive_phase
protective_coating         --mechanical_support    --> biointerface_layer
protective_coating         --mechanical_support    --> surface_functionalization
protective_coating         --phase_contact         --> biological_medium
protective_coating         --phase_contact         --> species
protective_coating         --surface_binding       --> species
pvd_sputtering             --process_treatment     --> implant_substrate
pvd_sputtering             --process_treatment     --> protective_coating
reactant                   --reaction_conversion   --> product
receptor                   --constituent_of        --> biointerface_layer
receptor                   --surface_binding       --> species
reinforcement_phase        --constituent_of        --> scaffold_matrix
ros_generation             --mechanism_effect      --> antimicrobial_active
ros_generation             --mechanism_effect      --> target_organism
scaffold_matrix            --mass_transport        --> cargo  [selector alternative]
scaffold_matrix            --mass_transport        --> co_reactant  [selector alternative]
scaffold_matrix            --mass_transport        --> permeating_species  [selector alternative]
scaffold_matrix            --mass_transport        --> product  [selector alternative]
scaffold_matrix            --mass_transport        --> reactant  [selector alternative]
scaffold_matrix            --mechanical_load_transfer--> bioactive_phase
scaffold_matrix            --mechanical_load_transfer--> filler_phase
scaffold_matrix            --mechanical_load_transfer--> reinforcement_phase
scaffold_matrix            --mechanical_support    --> biointerface_layer
scaffold_matrix            --phase_contact         --> biological_medium
scaffold_matrix            --phase_contact         --> species
scaffold_matrix            --surface_binding       --> species
selective_layer            --selective_permeation  --> biological_medium
selective_layer            --selective_permeation  --> species
size_exclusion_layer       --selective_permeation  --> cargo
species                    --selective_permeation  --> selective_layer
spin_coating               --process_treatment     --> biointerface_layer
spin_coating               --process_treatment     --> implant_substrate
spin_coating               --process_treatment     --> protective_coating
structural_scaffold        --mass_transport        --> cargo  [selector alternative]
structural_scaffold        --mass_transport        --> co_reactant  [selector alternative]
structural_scaffold        --mass_transport        --> permeating_species  [selector alternative]
structural_scaffold        --mass_transport        --> product  [selector alternative]
structural_scaffold        --mass_transport        --> reactant  [selector alternative]
structural_scaffold        --mechanical_load_transfer--> scaffold_matrix
structural_scaffold        --mechanical_support    --> biointerface_layer
structural_scaffold        --mechanical_support    --> scaffold_matrix
structural_scaffold        --mechanical_support    --> surface_functionalization
structural_scaffold        --phase_contact         --> biological_medium
structural_scaffold        --phase_contact         --> species
structural_scaffold        --surface_binding       --> species
substrate                  --mass_transport        --> cargo  [selector alternative]
substrate                  --mass_transport        --> co_reactant  [selector alternative]
substrate                  --mass_transport        --> permeating_species  [selector alternative]
substrate                  --mass_transport        --> product  [selector alternative]
substrate                  --mass_transport        --> reactant  [selector alternative]
substrate                  --phase_contact         --> species
substrate                  --surface_binding       --> species
surface_functionalization  --constituent_of        --> biointerface_layer
surface_functionalization  --phase_contact         --> biological_medium
surface_functionalization  --phase_contact         --> species
surface_functionalization  --protective_barrier    --> implant_substrate
surface_functionalization  --protective_barrier    --> protective_coating
surface_functionalization  --protective_barrier    --> structural_scaffold
surface_functionalization  --surface_binding       --> species
surface_pretreatment       --process_treatment     --> biointerface_layer
surface_pretreatment       --process_treatment     --> implant_substrate
temperature                --operating_condition   --> antimicrobial_active
temperature                --operating_condition   --> biological_medium
temperature                --operating_condition   --> cargo
temperature                --operating_condition   --> carrier_vehicle
temperature                --operating_condition   --> implant_substrate
temperature                --operating_condition   --> process
temperature                --operating_condition   --> protective_coating
temperature                --operating_condition   --> release_medium
uv_ozone_treatment         --process_treatment     --> biointerface_layer
uv_ozone_treatment         --process_treatment     --> implant_substrate
```

#### `drug_delivery`

Required coarse roles `['active_layer', 'medium', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `mass_transport`

Any-of relation groups: {`constituent_of`, `selective_permeation`}

**Roles 74**: `active_layer` · `ald` · `antibody` · `antimicrobial_active` · `aptamer` · `binder` · `binding_site` · `bioactive_phase` · `biointerface_layer` · `biological_medium` · `biological_response` · `cargo` · `carrier_vehicle` · `co_catalyst` · `co_reactant` · `concentration` · `coordination` · `crosslinker` · `curing` · `diffusion_layer` · `drop_casting` · `electrodeposition` · `electrostatic` · `encapsulation_layer` · `exposure_duration` · `filler_phase` · `flexible_substrate` · `gel_electrolyte` · `host_cavity` · `hydrogen_bonding` · `hydrophobic` · `illumination` · `implant_substrate` · `interfacial_debonding` · `interfacial_layer` · `ligand` · `liquid_electrolyte` · `mass_transport_limited` · `matrix_phase` · `mechanical_strain` · `mechanical_stress` · `medium` · `membrane_disruption` · `partitioning` · `passivation_filming` · `passivation_layer` · `permeating_species` · `ph` · `plasma_treatment` · `polymer_electrolyte` · `printing` · `process` · `product` · `protective_coating` · `pvd_sputtering` · `reactant` · `receptor` · `release_medium` · `ros_generation` · `scaffold_matrix` · `selective_layer` · `size_exclusion_layer` · `solid_electrolyte` · `species` · `spin_coating` · `structural_scaffold` · `substrate` · `surface_functionalization` · `surface_pretreatment` · `surfactant` · `target_organism` · `temperature` · `test_medium` · `uv_ozone_treatment`

**Edges 217**

```
ald                        --process_treatment     --> implant_substrate
ald                        --process_treatment     --> passivation_layer
antibody                   --constituent_of        --> carrier_vehicle
antibody                   --surface_binding       --> cargo
antibody                   --surface_binding       --> species
antimicrobial_active       --catalytic_activation  --> co_reactant  [selector alternative]
antimicrobial_active       --catalytic_activation  --> reactant  [selector alternative]
antimicrobial_active       --constituent_of        --> carrier_vehicle
aptamer                    --constituent_of        --> carrier_vehicle
aptamer                    --surface_binding       --> cargo
aptamer                    --surface_binding       --> species
binder                     --constituent_of        --> carrier_vehicle
binding_site               --surface_binding       --> cargo
bioactive_phase            --catalytic_activation  --> co_reactant  [selector alternative]
bioactive_phase            --catalytic_activation  --> reactant  [selector alternative]
bioactive_phase            --constituent_of        --> carrier_vehicle
biointerface_layer         --constituent_of        --> carrier_vehicle
biointerface_layer         --phase_contact         --> biological_medium
biointerface_layer         --phase_contact         --> species
biointerface_layer         --protective_barrier    --> carrier_vehicle
biointerface_layer         --protective_barrier    --> scaffold_matrix
biointerface_layer         --surface_binding       --> cargo
biointerface_layer         --surface_binding       --> species
biological_medium          --mass_transport        --> cargo
biological_medium          --selective_permeation  --> encapsulation_layer
biological_medium          --selective_permeation  --> selective_layer
biological_medium          --selective_permeation  --> size_exclusion_layer
biological_response        --mechanism_effect      --> biointerface_layer
biological_response        --mechanism_effect      --> carrier_vehicle
biological_response        --mechanism_effect      --> scaffold_matrix
biological_response        --mechanism_effect      --> species
biological_response        --mechanism_effect      --> structural_scaffold
cargo                      --selective_permeation  --> encapsulation_layer
cargo                      --selective_permeation  --> selective_layer
cargo                      --selective_permeation  --> size_exclusion_layer
carrier_vehicle            --constituent_of        --> carrier_vehicle
carrier_vehicle            --ionic_transport       --> cargo
carrier_vehicle            --mass_transport        --> cargo
carrier_vehicle            --mechanical_load_transfer--> interfacial_layer
carrier_vehicle            --mechanical_load_transfer--> scaffold_matrix
carrier_vehicle            --mechanical_load_transfer--> structural_scaffold
carrier_vehicle            --phase_contact         --> biological_medium
carrier_vehicle            --phase_contact         --> release_medium
carrier_vehicle            --phase_contact         --> species
carrier_vehicle            --surface_binding       --> cargo
co_catalyst                --catalytic_activation  --> co_reactant  [selector alternative]
co_catalyst                --catalytic_activation  --> reactant  [selector alternative]
co_reactant                --reaction_conversion   --> product
concentration              --operating_condition   --> biological_medium
concentration              --operating_condition   --> cargo
concentration              --operating_condition   --> release_medium
concentration              --operating_condition   --> species
concentration              --operating_condition   --> target_organism
coordination               --mechanism_effect      --> cargo
crosslinker                --constituent_of        --> carrier_vehicle
curing                     --process_treatment     --> biointerface_layer
curing                     --process_treatment     --> carrier_vehicle
curing                     --process_treatment     --> crosslinker
curing                     --process_treatment     --> scaffold_matrix
diffusion_layer            --mass_transport        --> biological_medium
diffusion_layer            --mass_transport        --> cargo
diffusion_layer            --mass_transport        --> release_medium
drop_casting               --process_treatment     --> biointerface_layer
drop_casting               --process_treatment     --> implant_substrate
drop_casting               --process_treatment     --> protective_coating
electrodeposition          --process_treatment     --> implant_substrate
electrodeposition          --process_treatment     --> protective_coating
electrostatic              --mechanism_effect      --> cargo
encapsulation_layer        --ionic_transport       --> cargo
encapsulation_layer        --protective_barrier    --> carrier_vehicle
encapsulation_layer        --protective_barrier    --> scaffold_matrix
encapsulation_layer        --selective_permeation  --> biological_medium
encapsulation_layer        --selective_permeation  --> cargo
encapsulation_layer        --selective_permeation  --> release_medium
exposure_duration          --operating_condition   --> biointerface_layer
exposure_duration          --operating_condition   --> biological_medium
exposure_duration          --operating_condition   --> cargo
exposure_duration          --operating_condition   --> carrier_vehicle
exposure_duration          --operating_condition   --> species
exposure_duration          --operating_condition   --> target_organism
filler_phase               --constituent_of        --> carrier_vehicle
flexible_substrate         --mass_transport        --> cargo  [selector alternative]
flexible_substrate         --mass_transport        --> co_reactant  [selector alternative]
flexible_substrate         --mass_transport        --> permeating_species  [selector alternative]
flexible_substrate         --mass_transport        --> product  [selector alternative]
flexible_substrate         --mass_transport        --> reactant  [selector alternative]
gel_electrolyte            --ionic_transport       --> cargo
host_cavity                --surface_binding       --> cargo
hydrogen_bonding           --mechanism_effect      --> cargo
hydrophobic                --mechanism_effect      --> cargo
illumination               --operating_condition   --> antimicrobial_active
illumination               --operating_condition   --> bioactive_phase
illumination               --operating_condition   --> cargo
illumination               --operating_condition   --> carrier_vehicle
illumination               --operating_condition   --> protective_coating
implant_substrate          --mass_transport        --> cargo  [selector alternative]
implant_substrate          --mass_transport        --> co_reactant  [selector alternative]
implant_substrate          --mass_transport        --> permeating_species  [selector alternative]
implant_substrate          --mass_transport        --> product  [selector alternative]
implant_substrate          --mass_transport        --> reactant  [selector alternative]
interfacial_debonding      --mechanism_effect      --> protective_coating
interfacial_layer          --mass_transport        --> cargo  [selector alternative]
interfacial_layer          --mass_transport        --> co_reactant  [selector alternative]
interfacial_layer          --mass_transport        --> permeating_species  [selector alternative]
interfacial_layer          --mass_transport        --> product  [selector alternative]
interfacial_layer          --mass_transport        --> reactant  [selector alternative]
ligand                     --constituent_of        --> carrier_vehicle
ligand                     --surface_binding       --> cargo
ligand                     --surface_binding       --> species
liquid_electrolyte         --ionic_transport       --> cargo
mass_transport_limited     --mechanism_effect      --> cargo
matrix_phase               --mass_transport        --> cargo  [selector alternative]
matrix_phase               --mass_transport        --> co_reactant  [selector alternative]
matrix_phase               --mass_transport        --> permeating_species  [selector alternative]
matrix_phase               --mass_transport        --> product  [selector alternative]
matrix_phase               --mass_transport        --> reactant  [selector alternative]
mechanical_strain          --operating_condition   --> implant_substrate
mechanical_strain          --operating_condition   --> protective_coating
mechanical_strain          --operating_condition   --> scaffold_matrix
mechanical_strain          --operating_condition   --> structural_scaffold
mechanical_stress          --operating_condition   --> implant_substrate
mechanical_stress          --operating_condition   --> protective_coating
mechanical_stress          --operating_condition   --> scaffold_matrix
mechanical_stress          --operating_condition   --> structural_scaffold
membrane_disruption        --mechanism_effect      --> target_organism
partitioning               --mechanism_effect      --> cargo
passivation_filming        --mechanism_effect      --> implant_substrate
passivation_layer          --protective_barrier    --> carrier_vehicle
ph                         --operating_condition   --> antimicrobial_active
ph                         --operating_condition   --> biological_medium
ph                         --operating_condition   --> cargo
ph                         --operating_condition   --> carrier_vehicle
ph                         --operating_condition   --> protective_coating
ph                         --operating_condition   --> release_medium
plasma_treatment           --process_treatment     --> biointerface_layer
plasma_treatment           --process_treatment     --> implant_substrate
polymer_electrolyte        --ionic_transport       --> cargo
printing                   --process_treatment     --> carrier_vehicle
printing                   --process_treatment     --> scaffold_matrix
printing                   --process_treatment     --> structural_scaffold
process                    --process_treatment     --> biointerface_layer
process                    --process_treatment     --> carrier_vehicle
process                    --process_treatment     --> implant_substrate
process                    --process_treatment     --> protective_coating
process                    --process_treatment     --> scaffold_matrix
process                    --process_treatment     --> structural_scaffold
protective_coating         --mass_transport        --> cargo  [selector alternative]
protective_coating         --mass_transport        --> co_reactant  [selector alternative]
protective_coating         --mass_transport        --> permeating_species  [selector alternative]
protective_coating         --mass_transport        --> product  [selector alternative]
protective_coating         --mass_transport        --> reactant  [selector alternative]
pvd_sputtering             --process_treatment     --> implant_substrate
pvd_sputtering             --process_treatment     --> protective_coating
reactant                   --reaction_conversion   --> product
receptor                   --surface_binding       --> species
release_medium             --mass_transport        --> cargo
release_medium             --selective_permeation  --> encapsulation_layer
release_medium             --selective_permeation  --> selective_layer
release_medium             --selective_permeation  --> size_exclusion_layer
ros_generation             --mechanism_effect      --> antimicrobial_active
ros_generation             --mechanism_effect      --> target_organism
scaffold_matrix            --constituent_of        --> carrier_vehicle
scaffold_matrix            --mass_transport        --> cargo  [selector alternative]
scaffold_matrix            --mass_transport        --> co_reactant  [selector alternative]
scaffold_matrix            --mass_transport        --> permeating_species  [selector alternative]
scaffold_matrix            --mass_transport        --> product  [selector alternative]
scaffold_matrix            --mass_transport        --> reactant  [selector alternative]
scaffold_matrix            --mechanical_support    --> biointerface_layer
scaffold_matrix            --mechanical_support    --> carrier_vehicle
scaffold_matrix            --mechanical_support    --> encapsulation_layer
selective_layer            --ionic_transport       --> cargo
selective_layer            --selective_permeation  --> biological_medium
selective_layer            --selective_permeation  --> cargo
selective_layer            --selective_permeation  --> release_medium
size_exclusion_layer       --selective_permeation  --> biological_medium
size_exclusion_layer       --selective_permeation  --> cargo
size_exclusion_layer       --selective_permeation  --> release_medium
solid_electrolyte          --ionic_transport       --> cargo
spin_coating               --process_treatment     --> biointerface_layer
spin_coating               --process_treatment     --> implant_substrate
spin_coating               --process_treatment     --> protective_coating
structural_scaffold        --mass_transport        --> cargo  [selector alternative]
structural_scaffold        --mass_transport        --> co_reactant  [selector alternative]
structural_scaffold        --mass_transport        --> permeating_species  [selector alternative]
structural_scaffold        --mass_transport        --> product  [selector alternative]
structural_scaffold        --mass_transport        --> reactant  [selector alternative]
structural_scaffold        --mechanical_support    --> biointerface_layer
structural_scaffold        --mechanical_support    --> carrier_vehicle
structural_scaffold        --mechanical_support    --> encapsulation_layer
structural_scaffold        --mechanical_support    --> selective_layer
substrate                  --mass_transport        --> cargo  [selector alternative]
substrate                  --mass_transport        --> co_reactant  [selector alternative]
substrate                  --mass_transport        --> permeating_species  [selector alternative]
substrate                  --mass_transport        --> product  [selector alternative]
substrate                  --mass_transport        --> reactant  [selector alternative]
surface_functionalization  --catalytic_activation  --> co_reactant  [selector alternative]
surface_functionalization  --catalytic_activation  --> reactant  [selector alternative]
surface_functionalization  --constituent_of        --> carrier_vehicle
surface_functionalization  --phase_contact         --> biological_medium
surface_functionalization  --phase_contact         --> species
surface_functionalization  --protective_barrier    --> carrier_vehicle
surface_functionalization  --surface_binding       --> cargo
surface_functionalization  --surface_binding       --> species
surface_pretreatment       --process_treatment     --> biointerface_layer
surface_pretreatment       --process_treatment     --> implant_substrate
surfactant                 --constituent_of        --> carrier_vehicle
temperature                --operating_condition   --> antimicrobial_active
temperature                --operating_condition   --> biological_medium
temperature                --operating_condition   --> cargo
temperature                --operating_condition   --> carrier_vehicle
temperature                --operating_condition   --> implant_substrate
temperature                --operating_condition   --> process
temperature                --operating_condition   --> protective_coating
temperature                --operating_condition   --> release_medium
test_medium                --mass_transport        --> cargo
uv_ozone_treatment         --process_treatment     --> biointerface_layer
uv_ozone_treatment         --process_treatment     --> implant_substrate
```

#### `gene_delivery`

Required coarse roles `['active_layer', 'medium', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `mass_transport`

Any-of relation groups: {`constituent_of`, `ionic_transport`, `surface_binding`}

**Roles 69**: `active_layer` · `ald` · `antibody` · `antimicrobial_active` · `aptamer` · `binder` · `binding_site` · `bioactive_phase` · `biointerface_layer` · `biological_medium` · `biological_response` · `cargo` · `carrier_vehicle` · `co_reactant` · `concentration` · `coordination` · `crosslinker` · `curing` · `diffusion_layer` · `drop_casting` · `electrodeposition` · `electrostatic` · `encapsulation_layer` · `exposure_duration` · `flexible_substrate` · `gel_electrolyte` · `hydrogen_bonding` · `hydrophobic` · `illumination` · `implant_substrate` · `interfacial_debonding` · `interfacial_layer` · `ligand` · `liquid_electrolyte` · `mass_transport_limited` · `matrix_phase` · `mechanical_strain` · `mechanical_stress` · `medium` · `membrane_disruption` · `partitioning` · `passivation_filming` · `passivation_layer` · `permeating_species` · `ph` · `plasma_treatment` · `polymer_electrolyte` · `printing` · `probe` · `process` · `product` · `protective_coating` · `pvd_sputtering` · `reactant` · `release_medium` · `ros_generation` · `scaffold_matrix` · `selective_layer` · `size_exclusion_layer` · `species` · `spin_coating` · `structural_scaffold` · `substrate` · `surface_functionalization` · `surface_pretreatment` · `surfactant` · `target_organism` · `temperature` · `uv_ozone_treatment`

**Edges 180**

```
ald                        --process_treatment     --> implant_substrate
ald                        --process_treatment     --> passivation_layer
antibody                   --constituent_of        --> carrier_vehicle
antibody                   --surface_binding       --> species
aptamer                    --constituent_of        --> carrier_vehicle
aptamer                    --surface_binding       --> cargo
aptamer                    --surface_binding       --> species
binder                     --constituent_of        --> carrier_vehicle
binding_site               --surface_binding       --> cargo
bioactive_phase            --catalytic_activation  --> species
bioactive_phase            --constituent_of        --> carrier_vehicle
biointerface_layer         --constituent_of        --> carrier_vehicle
biointerface_layer         --phase_contact         --> biological_medium
biointerface_layer         --phase_contact         --> species
biointerface_layer         --protective_barrier    --> carrier_vehicle
biological_medium          --mass_transport        --> cargo
biological_medium          --selective_permeation  --> selective_layer
biological_response        --mechanism_effect      --> biointerface_layer
biological_response        --mechanism_effect      --> carrier_vehicle
biological_response        --mechanism_effect      --> scaffold_matrix
biological_response        --mechanism_effect      --> species
biological_response        --mechanism_effect      --> structural_scaffold
cargo                      --selective_permeation  --> encapsulation_layer
cargo                      --selective_permeation  --> selective_layer
cargo                      --selective_permeation  --> size_exclusion_layer
carrier_vehicle            --catalytic_activation  --> species
carrier_vehicle            --constituent_of        --> carrier_vehicle
carrier_vehicle            --ionic_transport       --> cargo
carrier_vehicle            --mass_transport        --> cargo
carrier_vehicle            --phase_contact         --> biological_medium
carrier_vehicle            --phase_contact         --> species
carrier_vehicle            --surface_binding       --> cargo
co_reactant                --reaction_conversion   --> product
concentration              --operating_condition   --> biological_medium
concentration              --operating_condition   --> cargo
concentration              --operating_condition   --> release_medium
concentration              --operating_condition   --> species
concentration              --operating_condition   --> target_organism
coordination               --mechanism_effect      --> cargo
crosslinker                --constituent_of        --> carrier_vehicle
curing                     --process_treatment     --> biointerface_layer
curing                     --process_treatment     --> carrier_vehicle
curing                     --process_treatment     --> crosslinker
curing                     --process_treatment     --> scaffold_matrix
diffusion_layer            --mass_transport        --> biological_medium
diffusion_layer            --mass_transport        --> cargo
drop_casting               --process_treatment     --> biointerface_layer
drop_casting               --process_treatment     --> implant_substrate
drop_casting               --process_treatment     --> protective_coating
electrodeposition          --process_treatment     --> implant_substrate
electrodeposition          --process_treatment     --> protective_coating
electrostatic              --mechanism_effect      --> cargo
encapsulation_layer        --ionic_transport       --> cargo
encapsulation_layer        --protective_barrier    --> carrier_vehicle
encapsulation_layer        --selective_permeation  --> cargo
exposure_duration          --operating_condition   --> biointerface_layer
exposure_duration          --operating_condition   --> biological_medium
exposure_duration          --operating_condition   --> cargo
exposure_duration          --operating_condition   --> carrier_vehicle
exposure_duration          --operating_condition   --> species
exposure_duration          --operating_condition   --> target_organism
flexible_substrate         --mass_transport        --> cargo  [selector alternative]
flexible_substrate         --mass_transport        --> co_reactant  [selector alternative]
flexible_substrate         --mass_transport        --> permeating_species  [selector alternative]
flexible_substrate         --mass_transport        --> product  [selector alternative]
flexible_substrate         --mass_transport        --> reactant  [selector alternative]
gel_electrolyte            --ionic_transport       --> cargo
hydrogen_bonding           --mechanism_effect      --> cargo
hydrophobic                --mechanism_effect      --> cargo
illumination               --operating_condition   --> antimicrobial_active
illumination               --operating_condition   --> bioactive_phase
illumination               --operating_condition   --> cargo
illumination               --operating_condition   --> carrier_vehicle
illumination               --operating_condition   --> protective_coating
implant_substrate          --mass_transport        --> cargo  [selector alternative]
implant_substrate          --mass_transport        --> co_reactant  [selector alternative]
implant_substrate          --mass_transport        --> permeating_species  [selector alternative]
implant_substrate          --mass_transport        --> product  [selector alternative]
implant_substrate          --mass_transport        --> reactant  [selector alternative]
interfacial_debonding      --mechanism_effect      --> protective_coating
interfacial_layer          --mass_transport        --> cargo  [selector alternative]
interfacial_layer          --mass_transport        --> co_reactant  [selector alternative]
interfacial_layer          --mass_transport        --> permeating_species  [selector alternative]
interfacial_layer          --mass_transport        --> product  [selector alternative]
interfacial_layer          --mass_transport        --> reactant  [selector alternative]
ligand                     --constituent_of        --> carrier_vehicle
ligand                     --surface_binding       --> species
liquid_electrolyte         --ionic_transport       --> cargo
mass_transport_limited     --mechanism_effect      --> cargo
matrix_phase               --mass_transport        --> cargo  [selector alternative]
matrix_phase               --mass_transport        --> co_reactant  [selector alternative]
matrix_phase               --mass_transport        --> permeating_species  [selector alternative]
matrix_phase               --mass_transport        --> product  [selector alternative]
matrix_phase               --mass_transport        --> reactant  [selector alternative]
mechanical_strain          --operating_condition   --> implant_substrate
mechanical_strain          --operating_condition   --> protective_coating
mechanical_strain          --operating_condition   --> scaffold_matrix
mechanical_strain          --operating_condition   --> structural_scaffold
mechanical_stress          --operating_condition   --> implant_substrate
mechanical_stress          --operating_condition   --> protective_coating
mechanical_stress          --operating_condition   --> scaffold_matrix
mechanical_stress          --operating_condition   --> structural_scaffold
membrane_disruption        --mechanism_effect      --> target_organism
partitioning               --mechanism_effect      --> cargo
passivation_filming        --mechanism_effect      --> implant_substrate
passivation_layer          --protective_barrier    --> carrier_vehicle
ph                         --operating_condition   --> antimicrobial_active
ph                         --operating_condition   --> biological_medium
ph                         --operating_condition   --> cargo
ph                         --operating_condition   --> carrier_vehicle
ph                         --operating_condition   --> protective_coating
ph                         --operating_condition   --> release_medium
plasma_treatment           --process_treatment     --> biointerface_layer
plasma_treatment           --process_treatment     --> implant_substrate
polymer_electrolyte        --ionic_transport       --> cargo
printing                   --process_treatment     --> carrier_vehicle
printing                   --process_treatment     --> scaffold_matrix
printing                   --process_treatment     --> structural_scaffold
probe                      --constituent_of        --> carrier_vehicle
probe                      --surface_binding       --> cargo
process                    --process_treatment     --> biointerface_layer
process                    --process_treatment     --> carrier_vehicle
process                    --process_treatment     --> implant_substrate
process                    --process_treatment     --> protective_coating
process                    --process_treatment     --> scaffold_matrix
process                    --process_treatment     --> structural_scaffold
protective_coating         --mass_transport        --> cargo  [selector alternative]
protective_coating         --mass_transport        --> co_reactant  [selector alternative]
protective_coating         --mass_transport        --> permeating_species  [selector alternative]
protective_coating         --mass_transport        --> product  [selector alternative]
protective_coating         --mass_transport        --> reactant  [selector alternative]
pvd_sputtering             --process_treatment     --> implant_substrate
pvd_sputtering             --process_treatment     --> protective_coating
reactant                   --reaction_conversion   --> product
release_medium             --mass_transport        --> cargo
ros_generation             --mechanism_effect      --> antimicrobial_active
ros_generation             --mechanism_effect      --> target_organism
scaffold_matrix            --mass_transport        --> cargo  [selector alternative]
scaffold_matrix            --mass_transport        --> co_reactant  [selector alternative]
scaffold_matrix            --mass_transport        --> permeating_species  [selector alternative]
scaffold_matrix            --mass_transport        --> product  [selector alternative]
scaffold_matrix            --mass_transport        --> reactant  [selector alternative]
scaffold_matrix            --mechanical_support    --> biointerface_layer
scaffold_matrix            --mechanical_support    --> carrier_vehicle
selective_layer            --ionic_transport       --> cargo
selective_layer            --selective_permeation  --> biological_medium
selective_layer            --selective_permeation  --> cargo
size_exclusion_layer       --selective_permeation  --> cargo
spin_coating               --process_treatment     --> biointerface_layer
spin_coating               --process_treatment     --> implant_substrate
spin_coating               --process_treatment     --> protective_coating
structural_scaffold        --mass_transport        --> cargo  [selector alternative]
structural_scaffold        --mass_transport        --> co_reactant  [selector alternative]
structural_scaffold        --mass_transport        --> permeating_species  [selector alternative]
structural_scaffold        --mass_transport        --> product  [selector alternative]
structural_scaffold        --mass_transport        --> reactant  [selector alternative]
structural_scaffold        --mechanical_support    --> biointerface_layer
structural_scaffold        --mechanical_support    --> carrier_vehicle
substrate                  --mass_transport        --> cargo  [selector alternative]
substrate                  --mass_transport        --> co_reactant  [selector alternative]
substrate                  --mass_transport        --> permeating_species  [selector alternative]
substrate                  --mass_transport        --> product  [selector alternative]
substrate                  --mass_transport        --> reactant  [selector alternative]
surface_functionalization  --constituent_of        --> carrier_vehicle
surface_functionalization  --phase_contact         --> species
surface_functionalization  --protective_barrier    --> carrier_vehicle
surface_functionalization  --surface_binding       --> cargo
surface_pretreatment       --process_treatment     --> biointerface_layer
surface_pretreatment       --process_treatment     --> implant_substrate
surfactant                 --constituent_of        --> carrier_vehicle
temperature                --operating_condition   --> antimicrobial_active
temperature                --operating_condition   --> biological_medium
temperature                --operating_condition   --> cargo
temperature                --operating_condition   --> carrier_vehicle
temperature                --operating_condition   --> implant_substrate
temperature                --operating_condition   --> process
temperature                --operating_condition   --> protective_coating
temperature                --operating_condition   --> release_medium
uv_ozone_treatment         --process_treatment     --> biointerface_layer
uv_ozone_treatment         --process_treatment     --> implant_substrate
```

#### `implant_interface`

Required coarse roles `['support', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Any-of relation groups: {`phase_contact`, `surface_binding`}

**Roles 67**: `adhesive_layer` · `ald` · `antibody` · `antimicrobial_active` · `aptamer` · `binder` · `bioactive_phase` · `biointerface_layer` · `biological_medium` · `biological_response` · `cargo` · `carrier_vehicle` · `co_catalyst` · `co_reactant` · `concentration` · `coordination` · `crosslinker` · `curing` · `diffusion_layer` · `dopant` · `drop_casting` · `electrodeposition` · `electrostatic` · `encapsulation_layer` · `exposure_duration` · `filler_phase` · `flexible_substrate` · `gel_electrolyte` · `hydrogen_bonding` · `hydrophobic` · `illumination` · `implant_substrate` · `interfacial_debonding` · `interfacial_layer` · `ligand` · `liquid_electrolyte` · `mass_transport_limited` · `matrix_phase` · `mechanical_strain` · `mechanical_stress` · `membrane_disruption` · `partitioning` · `passivation_filming` · `passivation_layer` · `permeating_species` · `ph` · `plasma_treatment` · `printing` · `process` · `product` · `protective_coating` · `pvd_sputtering` · `reactant` · `receptor` · `release_medium` · `ros_generation` · `scaffold_matrix` · `species` · `spin_coating` · `structural_scaffold` · `substrate` · `support` · `surface_functionalization` · `surface_pretreatment` · `target_organism` · `temperature` · `uv_ozone_treatment`

**Edges 219**

```
ald                        --process_treatment     --> implant_substrate
ald                        --process_treatment     --> passivation_layer
antibody                   --constituent_of        --> biointerface_layer
antimicrobial_active       --catalytic_activation  --> co_reactant  [selector alternative]
antimicrobial_active       --catalytic_activation  --> reactant  [selector alternative]
antimicrobial_active       --constituent_of        --> protective_coating
antimicrobial_active       --ionic_transport       --> species
antimicrobial_active       --mass_transport        --> cargo
antimicrobial_active       --phase_contact         --> biological_medium
antimicrobial_active       --phase_contact         --> species
antimicrobial_active       --surface_binding       --> species
aptamer                    --constituent_of        --> biointerface_layer
binder                     --constituent_of        --> protective_coating
bioactive_phase            --catalytic_activation  --> co_reactant  [selector alternative]
bioactive_phase            --catalytic_activation  --> reactant  [selector alternative]
bioactive_phase            --constituent_of        --> protective_coating
bioactive_phase            --ionic_transport       --> species
bioactive_phase            --mass_transport        --> cargo
bioactive_phase            --phase_contact         --> biological_medium
bioactive_phase            --phase_contact         --> species
bioactive_phase            --surface_binding       --> species
biointerface_layer         --constituent_of        --> biointerface_layer
biointerface_layer         --phase_contact         --> biological_medium
biointerface_layer         --phase_contact         --> species
biointerface_layer         --protective_barrier    --> implant_substrate
biointerface_layer         --protective_barrier    --> protective_coating
biointerface_layer         --surface_binding       --> species
biological_medium          --mass_transport        --> cargo
biological_medium          --selective_permeation  --> encapsulation_layer
biological_medium          --selective_permeation  --> passivation_layer
biological_response        --mechanism_effect      --> biointerface_layer
biological_response        --mechanism_effect      --> carrier_vehicle
biological_response        --mechanism_effect      --> scaffold_matrix
biological_response        --mechanism_effect      --> species
biological_response        --mechanism_effect      --> structural_scaffold
carrier_vehicle            --mass_transport        --> cargo
co_catalyst                --catalytic_activation  --> co_reactant  [selector alternative]
co_catalyst                --catalytic_activation  --> reactant  [selector alternative]
co_reactant                --reaction_conversion   --> product
concentration              --operating_condition   --> biological_medium
concentration              --operating_condition   --> cargo
concentration              --operating_condition   --> release_medium
concentration              --operating_condition   --> species
concentration              --operating_condition   --> target_organism
coordination               --mechanism_effect      --> cargo
crosslinker                --constituent_of        --> protective_coating
curing                     --process_treatment     --> biointerface_layer
curing                     --process_treatment     --> carrier_vehicle
curing                     --process_treatment     --> crosslinker
curing                     --process_treatment     --> scaffold_matrix
diffusion_layer            --mass_transport        --> cargo
dopant                     --constituent_of        --> protective_coating
drop_casting               --process_treatment     --> biointerface_layer
drop_casting               --process_treatment     --> implant_substrate
drop_casting               --process_treatment     --> protective_coating
electrodeposition          --process_treatment     --> implant_substrate
electrodeposition          --process_treatment     --> protective_coating
electrostatic              --mechanism_effect      --> cargo
encapsulation_layer        --ionic_transport       --> species
encapsulation_layer        --protective_barrier    --> implant_substrate
encapsulation_layer        --protective_barrier    --> protective_coating
encapsulation_layer        --selective_permeation  --> biological_medium
encapsulation_layer        --selective_permeation  --> species
exposure_duration          --operating_condition   --> biointerface_layer
exposure_duration          --operating_condition   --> biological_medium
exposure_duration          --operating_condition   --> cargo
exposure_duration          --operating_condition   --> carrier_vehicle
exposure_duration          --operating_condition   --> species
exposure_duration          --operating_condition   --> target_organism
filler_phase               --constituent_of        --> protective_coating
flexible_substrate         --mass_transport        --> cargo  [selector alternative]
flexible_substrate         --mass_transport        --> co_reactant  [selector alternative]
flexible_substrate         --mass_transport        --> permeating_species  [selector alternative]
flexible_substrate         --mass_transport        --> product  [selector alternative]
flexible_substrate         --mass_transport        --> reactant  [selector alternative]
gel_electrolyte            --ionic_transport       --> species
hydrogen_bonding           --mechanism_effect      --> cargo
hydrophobic                --mechanism_effect      --> cargo
illumination               --operating_condition   --> antimicrobial_active
illumination               --operating_condition   --> bioactive_phase
illumination               --operating_condition   --> cargo
illumination               --operating_condition   --> carrier_vehicle
illumination               --operating_condition   --> protective_coating
implant_substrate          --mass_transport        --> cargo  [selector alternative]
implant_substrate          --mass_transport        --> co_reactant  [selector alternative]
implant_substrate          --mass_transport        --> permeating_species  [selector alternative]
implant_substrate          --mass_transport        --> product  [selector alternative]
implant_substrate          --mass_transport        --> reactant  [selector alternative]
implant_substrate          --mechanical_load_transfer--> adhesive_layer
implant_substrate          --mechanical_load_transfer--> interfacial_layer
implant_substrate          --mechanical_load_transfer--> protective_coating
implant_substrate          --mechanical_support    --> adhesive_layer
implant_substrate          --mechanical_support    --> antimicrobial_active
implant_substrate          --mechanical_support    --> bioactive_phase
implant_substrate          --mechanical_support    --> biointerface_layer
implant_substrate          --mechanical_support    --> encapsulation_layer
implant_substrate          --mechanical_support    --> interfacial_layer
implant_substrate          --mechanical_support    --> passivation_layer
implant_substrate          --mechanical_support    --> protective_coating
implant_substrate          --mechanical_support    --> surface_functionalization
implant_substrate          --phase_contact         --> biological_medium
implant_substrate          --phase_contact         --> species
implant_substrate          --surface_binding       --> species
interfacial_debonding      --mechanism_effect      --> protective_coating
interfacial_layer          --constituent_of        --> protective_coating
interfacial_layer          --mass_transport        --> cargo  [selector alternative]
interfacial_layer          --mass_transport        --> co_reactant  [selector alternative]
interfacial_layer          --mass_transport        --> permeating_species  [selector alternative]
interfacial_layer          --mass_transport        --> product  [selector alternative]
interfacial_layer          --mass_transport        --> reactant  [selector alternative]
ligand                     --constituent_of        --> biointerface_layer
ligand                     --surface_binding       --> species
liquid_electrolyte         --ionic_transport       --> species
mass_transport_limited     --mechanism_effect      --> cargo
matrix_phase               --mass_transport        --> cargo  [selector alternative]
matrix_phase               --mass_transport        --> co_reactant  [selector alternative]
matrix_phase               --mass_transport        --> permeating_species  [selector alternative]
matrix_phase               --mass_transport        --> product  [selector alternative]
matrix_phase               --mass_transport        --> reactant  [selector alternative]
mechanical_strain          --operating_condition   --> implant_substrate
mechanical_strain          --operating_condition   --> protective_coating
mechanical_strain          --operating_condition   --> scaffold_matrix
mechanical_strain          --operating_condition   --> structural_scaffold
mechanical_stress          --operating_condition   --> implant_substrate
mechanical_stress          --operating_condition   --> protective_coating
mechanical_stress          --operating_condition   --> scaffold_matrix
mechanical_stress          --operating_condition   --> structural_scaffold
membrane_disruption        --mechanism_effect      --> target_organism
partitioning               --mechanism_effect      --> cargo
passivation_filming        --mechanism_effect      --> implant_substrate
passivation_layer          --ionic_transport       --> species
passivation_layer          --phase_contact         --> biological_medium
passivation_layer          --phase_contact         --> species
passivation_layer          --protective_barrier    --> implant_substrate
passivation_layer          --protective_barrier    --> protective_coating
passivation_layer          --selective_permeation  --> biological_medium
passivation_layer          --selective_permeation  --> species
passivation_layer          --surface_binding       --> species
ph                         --operating_condition   --> antimicrobial_active
ph                         --operating_condition   --> biological_medium
ph                         --operating_condition   --> cargo
ph                         --operating_condition   --> carrier_vehicle
ph                         --operating_condition   --> protective_coating
ph                         --operating_condition   --> release_medium
plasma_treatment           --process_treatment     --> biointerface_layer
plasma_treatment           --process_treatment     --> implant_substrate
printing                   --process_treatment     --> carrier_vehicle
printing                   --process_treatment     --> scaffold_matrix
printing                   --process_treatment     --> structural_scaffold
process                    --process_treatment     --> biointerface_layer
process                    --process_treatment     --> carrier_vehicle
process                    --process_treatment     --> implant_substrate
process                    --process_treatment     --> protective_coating
process                    --process_treatment     --> scaffold_matrix
process                    --process_treatment     --> structural_scaffold
protective_coating         --mass_transport        --> cargo  [selector alternative]
protective_coating         --mass_transport        --> co_reactant  [selector alternative]
protective_coating         --mass_transport        --> permeating_species  [selector alternative]
protective_coating         --mass_transport        --> product  [selector alternative]
protective_coating         --mass_transport        --> reactant  [selector alternative]
protective_coating         --mechanical_load_transfer--> bioactive_phase
protective_coating         --mechanical_load_transfer--> filler_phase
protective_coating         --mechanical_load_transfer--> interfacial_layer
protective_coating         --mechanical_support    --> antimicrobial_active
protective_coating         --mechanical_support    --> bioactive_phase
protective_coating         --mechanical_support    --> biointerface_layer
protective_coating         --mechanical_support    --> passivation_layer
protective_coating         --mechanical_support    --> surface_functionalization
protective_coating         --phase_contact         --> biological_medium
protective_coating         --phase_contact         --> cargo
protective_coating         --phase_contact         --> species
protective_coating         --surface_binding       --> species
pvd_sputtering             --process_treatment     --> implant_substrate
pvd_sputtering             --process_treatment     --> protective_coating
reactant                   --reaction_conversion   --> product
receptor                   --surface_binding       --> species
release_medium             --mass_transport        --> cargo
ros_generation             --mechanism_effect      --> antimicrobial_active
ros_generation             --mechanism_effect      --> target_organism
scaffold_matrix            --mass_transport        --> cargo  [selector alternative]
scaffold_matrix            --mass_transport        --> co_reactant  [selector alternative]
scaffold_matrix            --mass_transport        --> permeating_species  [selector alternative]
scaffold_matrix            --mass_transport        --> product  [selector alternative]
scaffold_matrix            --mass_transport        --> reactant  [selector alternative]
species                    --selective_permeation  --> encapsulation_layer
species                    --selective_permeation  --> passivation_layer
spin_coating               --process_treatment     --> biointerface_layer
spin_coating               --process_treatment     --> implant_substrate
spin_coating               --process_treatment     --> protective_coating
structural_scaffold        --mass_transport        --> cargo  [selector alternative]
structural_scaffold        --mass_transport        --> co_reactant  [selector alternative]
structural_scaffold        --mass_transport        --> permeating_species  [selector alternative]
structural_scaffold        --mass_transport        --> product  [selector alternative]
structural_scaffold        --mass_transport        --> reactant  [selector alternative]
substrate                  --mass_transport        --> cargo  [selector alternative]
substrate                  --mass_transport        --> co_reactant  [selector alternative]
substrate                  --mass_transport        --> permeating_species  [selector alternative]
substrate                  --mass_transport        --> product  [selector alternative]
substrate                  --mass_transport        --> reactant  [selector alternative]
surface_functionalization  --catalytic_activation  --> co_reactant  [selector alternative]
surface_functionalization  --catalytic_activation  --> reactant  [selector alternative]
surface_functionalization  --constituent_of        --> biointerface_layer
surface_functionalization  --phase_contact         --> biological_medium
surface_functionalization  --phase_contact         --> species
surface_functionalization  --protective_barrier    --> implant_substrate
surface_functionalization  --protective_barrier    --> protective_coating
surface_functionalization  --surface_binding       --> species
surface_pretreatment       --process_treatment     --> biointerface_layer
surface_pretreatment       --process_treatment     --> implant_substrate
temperature                --operating_condition   --> antimicrobial_active
temperature                --operating_condition   --> biological_medium
temperature                --operating_condition   --> cargo
temperature                --operating_condition   --> carrier_vehicle
temperature                --operating_condition   --> implant_substrate
temperature                --operating_condition   --> process
temperature                --operating_condition   --> protective_coating
temperature                --operating_condition   --> release_medium
uv_ozone_treatment         --process_treatment     --> biointerface_layer
uv_ozone_treatment         --process_treatment     --> implant_substrate
```

#### `tissue_scaffold`

Required coarse roles `—` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Any-of relation groups: {`mechanical_support`, `mechanical_load_transfer`}

**Roles 67**: `ald` · `antimicrobial_active` · `binder` · `bioactive_phase` · `biointerface_layer` · `biological_medium` · `biological_response` · `cargo` · `carrier_vehicle` · `co_reactant` · `concentration` · `coordination` · `crosslinker` · `curing` · `diffusion_layer` · `drop_casting` · `electrodeposition` · `electrostatic` · `encapsulation_layer` · `exposure_duration` · `filler_phase` · `flexible_substrate` · `gel_electrolyte` · `hydrogen_bonding` · `hydrophobic` · `illumination` · `implant_substrate` · `interfacial_debonding` · `interfacial_layer` · `ligand` · `liquid_electrolyte` · `mass_transport_limited` · `matrix_phase` · `mechanical_strain` · `mechanical_stress` · `membrane_disruption` · `partitioning` · `passivation_filming` · `passivation_layer` · `permeating_species` · `ph` · `plasma_treatment` · `printing` · `process` · `product` · `protective_coating` · `pvd_sputtering` · `reactant` · `receptor` · `reinforcement_phase` · `release_medium` · `ros_generation` · `scaffold_matrix` · `selective_layer` · `size_exclusion_layer` · `species` · `spin_coating` · `structural_phase` · `structural_scaffold` · `substrate` · `support` · `surface_functionalization` · `surface_pretreatment` · `surfactant` · `target_organism` · `temperature` · `uv_ozone_treatment`

**Edges 211**

```
ald                        --process_treatment     --> implant_substrate
ald                        --process_treatment     --> passivation_layer
antimicrobial_active       --catalytic_activation  --> co_reactant  [selector alternative]
antimicrobial_active       --catalytic_activation  --> reactant  [selector alternative]
antimicrobial_active       --constituent_of        --> scaffold_matrix
binder                     --constituent_of        --> scaffold_matrix
bioactive_phase            --catalytic_activation  --> co_reactant  [selector alternative]
bioactive_phase            --catalytic_activation  --> reactant  [selector alternative]
bioactive_phase            --constituent_of        --> scaffold_matrix
bioactive_phase            --ionic_transport       --> cargo
bioactive_phase            --ionic_transport       --> species
bioactive_phase            --mass_transport        --> cargo
bioactive_phase            --mechanical_load_transfer--> scaffold_matrix
bioactive_phase            --phase_contact         --> biological_medium
bioactive_phase            --phase_contact         --> species
bioactive_phase            --surface_binding       --> species
biointerface_layer         --phase_contact         --> biological_medium
biointerface_layer         --phase_contact         --> species
biointerface_layer         --protective_barrier    --> scaffold_matrix
biointerface_layer         --protective_barrier    --> structural_scaffold
biointerface_layer         --surface_binding       --> species
biological_medium          --mass_transport        --> cargo
biological_medium          --selective_permeation  --> selective_layer
biological_response        --mechanism_effect      --> biointerface_layer
biological_response        --mechanism_effect      --> carrier_vehicle
biological_response        --mechanism_effect      --> scaffold_matrix
biological_response        --mechanism_effect      --> species
biological_response        --mechanism_effect      --> structural_scaffold
cargo                      --selective_permeation  --> selective_layer
cargo                      --selective_permeation  --> size_exclusion_layer
carrier_vehicle            --mass_transport        --> cargo
co_reactant                --reaction_conversion   --> product
concentration              --operating_condition   --> biological_medium
concentration              --operating_condition   --> cargo
concentration              --operating_condition   --> release_medium
concentration              --operating_condition   --> species
concentration              --operating_condition   --> target_organism
coordination               --mechanism_effect      --> cargo
crosslinker                --constituent_of        --> scaffold_matrix
curing                     --process_treatment     --> biointerface_layer
curing                     --process_treatment     --> carrier_vehicle
curing                     --process_treatment     --> crosslinker
curing                     --process_treatment     --> scaffold_matrix
diffusion_layer            --mass_transport        --> biological_medium
diffusion_layer            --mass_transport        --> cargo
drop_casting               --process_treatment     --> biointerface_layer
drop_casting               --process_treatment     --> implant_substrate
drop_casting               --process_treatment     --> protective_coating
electrodeposition          --process_treatment     --> implant_substrate
electrodeposition          --process_treatment     --> protective_coating
electrostatic              --mechanism_effect      --> cargo
encapsulation_layer        --ionic_transport       --> cargo
encapsulation_layer        --protective_barrier    --> scaffold_matrix
encapsulation_layer        --protective_barrier    --> structural_scaffold
exposure_duration          --operating_condition   --> biointerface_layer
exposure_duration          --operating_condition   --> biological_medium
exposure_duration          --operating_condition   --> cargo
exposure_duration          --operating_condition   --> carrier_vehicle
exposure_duration          --operating_condition   --> species
exposure_duration          --operating_condition   --> target_organism
filler_phase               --constituent_of        --> scaffold_matrix
flexible_substrate         --mass_transport        --> cargo  [selector alternative]
flexible_substrate         --mass_transport        --> co_reactant  [selector alternative]
flexible_substrate         --mass_transport        --> permeating_species  [selector alternative]
flexible_substrate         --mass_transport        --> product  [selector alternative]
flexible_substrate         --mass_transport        --> reactant  [selector alternative]
gel_electrolyte            --ionic_transport       --> cargo
hydrogen_bonding           --mechanism_effect      --> cargo
hydrophobic                --mechanism_effect      --> cargo
illumination               --operating_condition   --> antimicrobial_active
illumination               --operating_condition   --> bioactive_phase
illumination               --operating_condition   --> cargo
illumination               --operating_condition   --> carrier_vehicle
illumination               --operating_condition   --> protective_coating
implant_substrate          --mass_transport        --> cargo  [selector alternative]
implant_substrate          --mass_transport        --> co_reactant  [selector alternative]
implant_substrate          --mass_transport        --> permeating_species  [selector alternative]
implant_substrate          --mass_transport        --> product  [selector alternative]
implant_substrate          --mass_transport        --> reactant  [selector alternative]
interfacial_debonding      --mechanism_effect      --> protective_coating
interfacial_layer          --constituent_of        --> scaffold_matrix
interfacial_layer          --mass_transport        --> cargo  [selector alternative]
interfacial_layer          --mass_transport        --> co_reactant  [selector alternative]
interfacial_layer          --mass_transport        --> permeating_species  [selector alternative]
interfacial_layer          --mass_transport        --> product  [selector alternative]
interfacial_layer          --mass_transport        --> reactant  [selector alternative]
ligand                     --surface_binding       --> species
liquid_electrolyte         --ionic_transport       --> cargo
mass_transport_limited     --mechanism_effect      --> cargo
matrix_phase               --constituent_of        --> scaffold_matrix
matrix_phase               --mass_transport        --> cargo  [selector alternative]
matrix_phase               --mass_transport        --> co_reactant  [selector alternative]
matrix_phase               --mass_transport        --> permeating_species  [selector alternative]
matrix_phase               --mass_transport        --> product  [selector alternative]
matrix_phase               --mass_transport        --> reactant  [selector alternative]
matrix_phase               --mechanical_load_transfer--> filler_phase
matrix_phase               --mechanical_load_transfer--> interfacial_layer
matrix_phase               --mechanical_load_transfer--> reinforcement_phase
mechanical_strain          --operating_condition   --> implant_substrate
mechanical_strain          --operating_condition   --> protective_coating
mechanical_strain          --operating_condition   --> scaffold_matrix
mechanical_strain          --operating_condition   --> structural_scaffold
mechanical_stress          --operating_condition   --> implant_substrate
mechanical_stress          --operating_condition   --> protective_coating
mechanical_stress          --operating_condition   --> scaffold_matrix
mechanical_stress          --operating_condition   --> structural_scaffold
membrane_disruption        --mechanism_effect      --> target_organism
partitioning               --mechanism_effect      --> cargo
passivation_filming        --mechanism_effect      --> implant_substrate
passivation_layer          --protective_barrier    --> scaffold_matrix
passivation_layer          --protective_barrier    --> structural_scaffold
ph                         --operating_condition   --> antimicrobial_active
ph                         --operating_condition   --> biological_medium
ph                         --operating_condition   --> cargo
ph                         --operating_condition   --> carrier_vehicle
ph                         --operating_condition   --> protective_coating
ph                         --operating_condition   --> release_medium
plasma_treatment           --process_treatment     --> biointerface_layer
plasma_treatment           --process_treatment     --> implant_substrate
printing                   --process_treatment     --> carrier_vehicle
printing                   --process_treatment     --> scaffold_matrix
printing                   --process_treatment     --> structural_scaffold
process                    --process_treatment     --> biointerface_layer
process                    --process_treatment     --> carrier_vehicle
process                    --process_treatment     --> implant_substrate
process                    --process_treatment     --> protective_coating
process                    --process_treatment     --> scaffold_matrix
process                    --process_treatment     --> structural_scaffold
protective_coating         --mass_transport        --> cargo  [selector alternative]
protective_coating         --mass_transport        --> co_reactant  [selector alternative]
protective_coating         --mass_transport        --> permeating_species  [selector alternative]
protective_coating         --mass_transport        --> product  [selector alternative]
protective_coating         --mass_transport        --> reactant  [selector alternative]
pvd_sputtering             --process_treatment     --> implant_substrate
pvd_sputtering             --process_treatment     --> protective_coating
reactant                   --reaction_conversion   --> product
receptor                   --surface_binding       --> species
reinforcement_phase        --constituent_of        --> scaffold_matrix
release_medium             --mass_transport        --> cargo
ros_generation             --mechanism_effect      --> antimicrobial_active
ros_generation             --mechanism_effect      --> target_organism
scaffold_matrix            --constituent_of        --> scaffold_matrix
scaffold_matrix            --mass_transport        --> cargo  [selector alternative]
scaffold_matrix            --mass_transport        --> co_reactant  [selector alternative]
scaffold_matrix            --mass_transport        --> permeating_species  [selector alternative]
scaffold_matrix            --mass_transport        --> product  [selector alternative]
scaffold_matrix            --mass_transport        --> reactant  [selector alternative]
scaffold_matrix            --mechanical_load_transfer--> bioactive_phase
scaffold_matrix            --mechanical_load_transfer--> filler_phase
scaffold_matrix            --mechanical_load_transfer--> interfacial_layer
scaffold_matrix            --mechanical_load_transfer--> reinforcement_phase
scaffold_matrix            --mechanical_support    --> antimicrobial_active
scaffold_matrix            --mechanical_support    --> bioactive_phase
scaffold_matrix            --mechanical_support    --> biointerface_layer
scaffold_matrix            --mechanical_support    --> encapsulation_layer
scaffold_matrix            --mechanical_support    --> surface_functionalization
scaffold_matrix            --phase_contact         --> biological_medium
scaffold_matrix            --phase_contact         --> species
scaffold_matrix            --surface_binding       --> species
selective_layer            --ionic_transport       --> cargo
selective_layer            --selective_permeation  --> biological_medium
selective_layer            --selective_permeation  --> cargo
size_exclusion_layer       --selective_permeation  --> cargo
spin_coating               --process_treatment     --> biointerface_layer
spin_coating               --process_treatment     --> implant_substrate
spin_coating               --process_treatment     --> protective_coating
structural_scaffold        --mass_transport        --> cargo  [selector alternative]
structural_scaffold        --mass_transport        --> co_reactant  [selector alternative]
structural_scaffold        --mass_transport        --> permeating_species  [selector alternative]
structural_scaffold        --mass_transport        --> product  [selector alternative]
structural_scaffold        --mass_transport        --> reactant  [selector alternative]
structural_scaffold        --mechanical_load_transfer--> filler_phase
structural_scaffold        --mechanical_load_transfer--> reinforcement_phase
structural_scaffold        --mechanical_load_transfer--> scaffold_matrix
structural_scaffold        --mechanical_support    --> antimicrobial_active
structural_scaffold        --mechanical_support    --> bioactive_phase
structural_scaffold        --mechanical_support    --> biointerface_layer
structural_scaffold        --mechanical_support    --> encapsulation_layer
structural_scaffold        --mechanical_support    --> filler_phase
structural_scaffold        --mechanical_support    --> interfacial_layer
structural_scaffold        --mechanical_support    --> matrix_phase
structural_scaffold        --mechanical_support    --> protective_coating
structural_scaffold        --mechanical_support    --> reinforcement_phase
structural_scaffold        --mechanical_support    --> scaffold_matrix
structural_scaffold        --mechanical_support    --> surface_functionalization
structural_scaffold        --phase_contact         --> biological_medium
structural_scaffold        --phase_contact         --> species
structural_scaffold        --surface_binding       --> species
substrate                  --mass_transport        --> cargo  [selector alternative]
substrate                  --mass_transport        --> co_reactant  [selector alternative]
substrate                  --mass_transport        --> permeating_species  [selector alternative]
substrate                  --mass_transport        --> product  [selector alternative]
substrate                  --mass_transport        --> reactant  [selector alternative]
surface_functionalization  --phase_contact         --> biological_medium
surface_functionalization  --phase_contact         --> species
surface_functionalization  --protective_barrier    --> scaffold_matrix
surface_functionalization  --protective_barrier    --> structural_scaffold
surface_functionalization  --surface_binding       --> species
surface_pretreatment       --process_treatment     --> biointerface_layer
surface_pretreatment       --process_treatment     --> implant_substrate
surfactant                 --constituent_of        --> scaffold_matrix
temperature                --operating_condition   --> antimicrobial_active
temperature                --operating_condition   --> biological_medium
temperature                --operating_condition   --> cargo
temperature                --operating_condition   --> carrier_vehicle
temperature                --operating_condition   --> implant_substrate
temperature                --operating_condition   --> process
temperature                --operating_condition   --> protective_coating
temperature                --operating_condition   --> release_medium
uv_ozone_treatment         --process_treatment     --> biointerface_layer
uv_ozone_treatment         --process_treatment     --> implant_substrate
```

### catalytic_reactor

#### `advanced_oxidation`

Required coarse roles `['active_layer', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Any-of relation groups: {`catalytic_activation`, `reaction_conversion`}

**Roles 8**: `active_layer` · `catalyst_layer` · `co_reactant` · `contaminant` · `illumination` · `photocatalyst` · `product` · `species`

**Edges 18**

```
catalyst_layer             --catalytic_activation  --> co_reactant
catalyst_layer             --catalytic_activation  --> contaminant
catalyst_layer             --interfacial_charge_transfer--> catalyst_layer  [selector alternative]
catalyst_layer             --interfacial_charge_transfer--> contaminant
catalyst_layer             --interfacial_charge_transfer--> photocatalyst  [selector alternative]
catalyst_layer             --phase_contact         --> contaminant
catalyst_layer             --surface_binding       --> contaminant
co_reactant                --reaction_conversion   --> product
contaminant                --reaction_conversion   --> product
illumination               --optical_excitation    --> catalyst_layer
photocatalyst              --catalytic_activation  --> co_reactant
photocatalyst              --catalytic_activation  --> contaminant
photocatalyst              --interfacial_charge_transfer--> catalyst_layer  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> contaminant
photocatalyst              --interfacial_charge_transfer--> photocatalyst  [selector alternative]
photocatalyst              --phase_contact         --> contaminant
photocatalyst              --surface_binding       --> contaminant
product                    --reaction_conversion   --> product
```

#### `antimicrobial_ros`

Required coarse roles `['active_layer', 'species']` · required fine-role groups `[['target_organism']]` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Any-of relation groups: {`catalytic_activation`, `reaction_conversion`}

**Roles 9**: `active_layer` · `antimicrobial_active` · `catalyst_layer` · `co_reactant` · `illumination` · `photocatalyst` · `product` · `species` · `target_organism`

**Edges 14**

```
antimicrobial_active       --catalytic_activation  --> co_reactant
antimicrobial_active       --phase_contact         --> target_organism
antimicrobial_active       --surface_binding       --> target_organism
catalyst_layer             --catalytic_activation  --> co_reactant
catalyst_layer             --interfacial_charge_transfer--> catalyst_layer  [selector alternative]
catalyst_layer             --interfacial_charge_transfer--> photocatalyst  [selector alternative]
co_reactant                --reaction_conversion   --> product
illumination               --optical_excitation    --> antimicrobial_active
illumination               --optical_excitation    --> photocatalyst
photocatalyst              --catalytic_activation  --> co_reactant
photocatalyst              --interfacial_charge_transfer--> catalyst_layer  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> photocatalyst  [selector alternative]
photocatalyst              --phase_contact         --> target_organism
photocatalyst              --surface_binding       --> target_organism
```

#### `biocatalytic`

Required coarse roles `['active_layer', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `catalytic_activation`

**Roles 9**: `active_layer` · `catalyst_layer` · `catalyst_support` · `co_reactant` · `enzyme` · `photocatalyst` · `product` · `reactant` · `species`

**Edges 12**

```
catalyst_layer             --catalytic_activation  --> reactant
catalyst_layer             --interfacial_charge_transfer--> catalyst_layer  [selector alternative]
catalyst_layer             --interfacial_charge_transfer--> photocatalyst  [selector alternative]
catalyst_support           --mechanical_support    --> enzyme
co_reactant                --reaction_conversion   --> product
enzyme                     --catalytic_activation  --> co_reactant
enzyme                     --catalytic_activation  --> reactant
enzyme                     --constituent_of        --> catalyst_layer
enzyme                     --surface_binding       --> reactant
photocatalyst              --interfacial_charge_transfer--> catalyst_layer  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> photocatalyst  [selector alternative]
reactant                   --reaction_conversion   --> product
```

#### `heterogeneous`

Required coarse roles `['active_layer', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `catalytic_activation`

Any-of relation groups: {`surface_binding`, `reaction_conversion`}

**Roles 14**: `active_layer` · `adsorbate` · `binding_site` · `catalyst_layer` · `catalyst_support` · `co_catalyst` · `co_reactant` · `contaminant` · `defect_site` · `dopant` · `photocatalyst` · `product` · `reactant` · `species`

**Edges 27**

```
adsorbate                  --reaction_conversion   --> product
binding_site               --catalytic_activation  --> reactant
binding_site               --surface_binding       --> adsorbate
binding_site               --surface_binding       --> reactant
catalyst_layer             --catalytic_activation  --> co_reactant
catalyst_layer             --catalytic_activation  --> reactant
catalyst_layer             --interfacial_charge_transfer--> catalyst_layer  [selector alternative]
catalyst_layer             --interfacial_charge_transfer--> photocatalyst  [selector alternative]
catalyst_layer             --surface_binding       --> adsorbate
catalyst_layer             --surface_binding       --> contaminant
catalyst_layer             --surface_binding       --> reactant
catalyst_support           --mechanical_support    --> catalyst_layer  [selector alternative]
catalyst_support           --mechanical_support    --> photocatalyst  [selector alternative]
co_catalyst                --catalytic_activation  --> co_reactant
co_catalyst                --catalytic_activation  --> reactant
co_catalyst                --constituent_of        --> catalyst_layer  [selector alternative]
co_catalyst                --constituent_of        --> photocatalyst  [selector alternative]
co_reactant                --reaction_conversion   --> adsorbate
co_reactant                --reaction_conversion   --> product
defect_site                --constituent_of        --> catalyst_layer  [selector alternative]
defect_site                --constituent_of        --> photocatalyst  [selector alternative]
dopant                     --constituent_of        --> catalyst_layer  [selector alternative]
dopant                     --constituent_of        --> photocatalyst  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> catalyst_layer  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> photocatalyst  [selector alternative]
reactant                   --reaction_conversion   --> adsorbate
reactant                   --reaction_conversion   --> product
```

#### `homogeneous`

Required coarse roles `['active_layer', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `catalytic_activation`

Forbidden relations: `surface_binding`

**Roles 10**: `active_layer` · `binding_site` · `catalyst_layer` · `co_reactant` · `ligand` · `photocatalyst` · `product` · `reactant` · `reaction_medium` · `species`

**Edges 12**

```
binding_site               --catalytic_activation  --> reactant
catalyst_layer             --catalytic_activation  --> co_reactant
catalyst_layer             --catalytic_activation  --> reactant
catalyst_layer             --interfacial_charge_transfer--> catalyst_layer  [selector alternative]
catalyst_layer             --interfacial_charge_transfer--> photocatalyst  [selector alternative]
catalyst_layer             --phase_contact         --> reaction_medium
co_reactant                --reaction_conversion   --> product
ligand                     --catalytic_activation  --> reactant
photocatalyst              --interfacial_charge_transfer--> catalyst_layer  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> photocatalyst  [selector alternative]
reactant                   --reaction_conversion   --> product
reaction_medium            --mass_transport        --> reactant
```

#### `photocatalytic`

Required coarse roles `['active_layer', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `catalytic_activation`, `optical_excitation`

Any-of relation groups: {`surface_binding`, `reaction_conversion`, `space_charge_junction`}

**Roles 15**: `active_layer` · `adsorbate` · `binding_site` · `catalyst_layer` · `catalyst_support` · `co_catalyst` · `co_reactant` · `contaminant` · `defect_site` · `dopant` · `illumination` · `photocatalyst` · `product` · `reactant` · `species`

**Edges 39**

```
adsorbate                  --reaction_conversion   --> product
binding_site               --surface_binding       --> adsorbate
binding_site               --surface_binding       --> reactant
catalyst_layer             --interfacial_charge_transfer--> catalyst_layer  [selector alternative]
catalyst_layer             --interfacial_charge_transfer--> photocatalyst  [selector alternative]
catalyst_layer             --space_charge_junction --> catalyst_layer  [selector alternative]
catalyst_layer             --space_charge_junction --> photocatalyst  [selector alternative]
catalyst_support           --mechanical_support    --> catalyst_layer  [selector alternative]
catalyst_support           --mechanical_support    --> photocatalyst  [selector alternative]
co_catalyst                --catalytic_activation  --> co_reactant
co_catalyst                --catalytic_activation  --> reactant
co_catalyst                --constituent_of        --> catalyst_layer  [selector alternative]
co_catalyst                --constituent_of        --> photocatalyst  [selector alternative]
co_catalyst                --interfacial_charge_transfer--> catalyst_layer  [selector alternative]
co_catalyst                --interfacial_charge_transfer--> photocatalyst  [selector alternative]
co_reactant                --reaction_conversion   --> adsorbate
co_reactant                --reaction_conversion   --> product
contaminant                --reaction_conversion   --> product
defect_site                --constituent_of        --> catalyst_layer  [selector alternative]
defect_site                --constituent_of        --> photocatalyst  [selector alternative]
dopant                     --constituent_of        --> catalyst_layer  [selector alternative]
dopant                     --constituent_of        --> photocatalyst  [selector alternative]
illumination               --optical_excitation    --> photocatalyst
photocatalyst              --catalytic_activation  --> co_reactant
photocatalyst              --catalytic_activation  --> contaminant
photocatalyst              --catalytic_activation  --> reactant
photocatalyst              --energy_transfer       --> photocatalyst
photocatalyst              --interfacial_charge_transfer--> catalyst_layer  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> co_reactant
photocatalyst              --interfacial_charge_transfer--> contaminant
photocatalyst              --interfacial_charge_transfer--> photocatalyst  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> reactant
photocatalyst              --space_charge_junction --> catalyst_layer  [selector alternative]
photocatalyst              --space_charge_junction --> photocatalyst  [selector alternative]
photocatalyst              --surface_binding       --> adsorbate
photocatalyst              --surface_binding       --> contaminant
photocatalyst              --surface_binding       --> reactant
reactant                   --reaction_conversion   --> adsorbate
reactant                   --reaction_conversion   --> product
```

#### `thermocatalytic`

Required coarse roles `['active_layer', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `catalytic_activation`

Any-of relation groups: {`surface_binding`, `reaction_conversion`}

Forbidden relations: `optical_excitation`

**Roles 15**: `active_layer` · `adsorbate` · `binding_site` · `catalyst_layer` · `catalyst_support` · `co_catalyst` · `co_reactant` · `defect_site` · `dopant` · `photocatalyst` · `product` · `reactant` · `reaction_medium` · `species` · `temperature`

**Edges 30**

```
adsorbate                  --reaction_conversion   --> product
binding_site               --catalytic_activation  --> co_reactant
binding_site               --catalytic_activation  --> reactant
binding_site               --surface_binding       --> adsorbate
binding_site               --surface_binding       --> reactant
catalyst_layer             --catalytic_activation  --> co_reactant
catalyst_layer             --catalytic_activation  --> reactant
catalyst_layer             --interfacial_charge_transfer--> catalyst_layer  [selector alternative]
catalyst_layer             --interfacial_charge_transfer--> photocatalyst  [selector alternative]
catalyst_layer             --surface_binding       --> adsorbate
catalyst_layer             --surface_binding       --> co_reactant
catalyst_layer             --surface_binding       --> reactant
catalyst_support           --mechanical_support    --> catalyst_layer  [selector alternative]
catalyst_support           --mechanical_support    --> photocatalyst  [selector alternative]
co_catalyst                --catalytic_activation  --> co_reactant
co_catalyst                --catalytic_activation  --> reactant
co_catalyst                --constituent_of        --> catalyst_layer  [selector alternative]
co_catalyst                --constituent_of        --> photocatalyst  [selector alternative]
co_reactant                --reaction_conversion   --> adsorbate
co_reactant                --reaction_conversion   --> product
defect_site                --constituent_of        --> catalyst_layer  [selector alternative]
defect_site                --constituent_of        --> photocatalyst  [selector alternative]
dopant                     --constituent_of        --> catalyst_layer  [selector alternative]
dopant                     --constituent_of        --> photocatalyst  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> catalyst_layer  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> photocatalyst  [selector alternative]
reactant                   --reaction_conversion   --> adsorbate
reactant                   --reaction_conversion   --> product
temperature                --operating_condition   --> catalyst_layer
temperature                --operating_condition   --> reaction_medium
```

### electrochemical_cell

#### `battery_full_cell`

Required coarse roles `['electrode', 'electrolyte']` · required fine-role groups `[['anode'], ['cathode']]` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `electronic_contact`, `ionic_transport`

**Roles 26**: `anode` · `anode_active_material` · `binder` · `catalyst_layer` · `cathode` · `cathode_active_material` · `co_catalyst` · `conductive_additive` · `current_collector` · `dopant` · `electrode` · `electrolyte` · `gel_electrolyte` · `interphase_sei` · `ion_transport_layer` · `ionic_liquid` · `liquid_electrolyte` · `polymer_electrolyte` · `reactant` · `redox_electrolyte` · `sensing_layer` · `separator` · `solid_electrolyte` · `supporting_electrolyte` · `surfactant` · `working_electrode`

**Edges 102**

```
anode                      --electronic_contact    --> anode_active_material
anode                      --ionic_transport       --> gel_electrolyte
anode                      --ionic_transport       --> ionic_liquid
anode                      --ionic_transport       --> liquid_electrolyte
anode                      --ionic_transport       --> polymer_electrolyte
anode                      --ionic_transport       --> redox_electrolyte
anode                      --ionic_transport       --> solid_electrolyte
anode                      --ionic_transport       --> supporting_electrolyte
anode_active_material      --electronic_contact    --> conductive_additive
anode_active_material      --interfacial_charge_transfer--> reactant
anode_active_material      --ionic_transport       --> gel_electrolyte
anode_active_material      --ionic_transport       --> ionic_liquid
anode_active_material      --ionic_transport       --> liquid_electrolyte
anode_active_material      --ionic_transport       --> polymer_electrolyte
anode_active_material      --ionic_transport       --> redox_electrolyte
anode_active_material      --ionic_transport       --> solid_electrolyte
anode_active_material      --ionic_transport       --> supporting_electrolyte
binder                     --constituent_of        --> anode_active_material
binder                     --constituent_of        --> catalyst_layer
binder                     --constituent_of        --> cathode_active_material
binder                     --constituent_of        --> gel_electrolyte  [selector alternative]
binder                     --constituent_of        --> ionic_liquid  [selector alternative]
binder                     --constituent_of        --> liquid_electrolyte  [selector alternative]
binder                     --constituent_of        --> polymer_electrolyte  [selector alternative]
binder                     --constituent_of        --> redox_electrolyte  [selector alternative]
binder                     --constituent_of        --> solid_electrolyte  [selector alternative]
binder                     --constituent_of        --> supporting_electrolyte  [selector alternative]
cathode                    --electronic_contact    --> cathode_active_material
cathode                    --ionic_transport       --> gel_electrolyte
cathode                    --ionic_transport       --> ionic_liquid
cathode                    --ionic_transport       --> liquid_electrolyte
cathode                    --ionic_transport       --> polymer_electrolyte
cathode                    --ionic_transport       --> redox_electrolyte
cathode                    --ionic_transport       --> solid_electrolyte
cathode                    --ionic_transport       --> supporting_electrolyte
cathode_active_material    --electronic_contact    --> conductive_additive
cathode_active_material    --ionic_transport       --> gel_electrolyte
cathode_active_material    --ionic_transport       --> ionic_liquid
cathode_active_material    --ionic_transport       --> liquid_electrolyte
cathode_active_material    --ionic_transport       --> polymer_electrolyte
cathode_active_material    --ionic_transport       --> redox_electrolyte
cathode_active_material    --ionic_transport       --> solid_electrolyte
cathode_active_material    --ionic_transport       --> supporting_electrolyte
co_catalyst                --constituent_of        --> gel_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> ionic_liquid  [selector alternative]
co_catalyst                --constituent_of        --> liquid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> polymer_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> redox_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> solid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> supporting_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> anode_active_material
conductive_additive        --constituent_of        --> catalyst_layer
conductive_additive        --constituent_of        --> cathode_active_material
conductive_additive        --constituent_of        --> gel_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> ionic_liquid  [selector alternative]
conductive_additive        --constituent_of        --> liquid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> polymer_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> redox_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> solid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> supporting_electrolyte  [selector alternative]
current_collector          --electronic_contact    --> anode
current_collector          --electronic_contact    --> anode_active_material
current_collector          --electronic_contact    --> cathode
current_collector          --electronic_contact    --> cathode_active_material
dopant                     --constituent_of        --> gel_electrolyte  [selector alternative]
dopant                     --constituent_of        --> ionic_liquid  [selector alternative]
dopant                     --constituent_of        --> liquid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> polymer_electrolyte  [selector alternative]
dopant                     --constituent_of        --> redox_electrolyte  [selector alternative]
dopant                     --constituent_of        --> solid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> supporting_electrolyte  [selector alternative]
electrolyte                --constituent_of        --> electrolyte
interphase_sei             --ionic_transport       --> anode  [selector alternative]
interphase_sei             --ionic_transport       --> anode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> cathode  [selector alternative]
interphase_sei             --ionic_transport       --> cathode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> gel_electrolyte
interphase_sei             --ionic_transport       --> ionic_liquid
interphase_sei             --ionic_transport       --> liquid_electrolyte
interphase_sei             --ionic_transport       --> polymer_electrolyte
interphase_sei             --ionic_transport       --> redox_electrolyte
interphase_sei             --ionic_transport       --> solid_electrolyte
interphase_sei             --ionic_transport       --> supporting_electrolyte
interphase_sei             --ionic_transport       --> working_electrode  [selector alternative]
ion_transport_layer        --ionic_transport       --> anode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> catalyst_layer  [selector alternative]
ion_transport_layer        --ionic_transport       --> cathode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> sensing_layer  [selector alternative]
separator                  --ionic_transport       --> gel_electrolyte
separator                  --ionic_transport       --> ionic_liquid
separator                  --ionic_transport       --> liquid_electrolyte
separator                  --ionic_transport       --> polymer_electrolyte
separator                  --ionic_transport       --> redox_electrolyte
separator                  --ionic_transport       --> solid_electrolyte
separator                  --ionic_transport       --> supporting_electrolyte
surfactant                 --constituent_of        --> gel_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> ionic_liquid  [selector alternative]
surfactant                 --constituent_of        --> liquid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> polymer_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> redox_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> solid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> supporting_electrolyte  [selector alternative]
```

#### `battery_half_cell`

Required coarse roles `['electrode', 'electrolyte']` · required fine-role groups `[['working_electrode', 'anode', 'cathode'], ['liquid_electrolyte', 'solid_electrolyte', 'polymer_electrolyte', 'gel_electrolyte']]` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `electronic_contact`, `ionic_transport`

**Roles 28**: `anode` · `anode_active_material` · `binder` · `catalyst_layer` · `cathode` · `cathode_active_material` · `co_catalyst` · `conductive_additive` · `counter_electrode` · `current_collector` · `dopant` · `electrode` · `electrolyte` · `gel_electrolyte` · `interphase_sei` · `ion_transport_layer` · `ionic_liquid` · `liquid_electrolyte` · `polymer_electrolyte` · `reactant` · `redox_electrolyte` · `reference_electrode` · `sensing_layer` · `separator` · `solid_electrolyte` · `supporting_electrolyte` · `surfactant` · `working_electrode`

**Edges 128**

```
anode                      --electronic_contact    --> anode_active_material
anode                      --ionic_transport       --> gel_electrolyte
anode                      --ionic_transport       --> ionic_liquid
anode                      --ionic_transport       --> liquid_electrolyte
anode                      --ionic_transport       --> polymer_electrolyte
anode                      --ionic_transport       --> redox_electrolyte
anode                      --ionic_transport       --> solid_electrolyte
anode                      --ionic_transport       --> supporting_electrolyte
anode_active_material      --electronic_contact    --> conductive_additive
anode_active_material      --ionic_transport       --> gel_electrolyte
anode_active_material      --ionic_transport       --> ionic_liquid
anode_active_material      --ionic_transport       --> liquid_electrolyte
anode_active_material      --ionic_transport       --> polymer_electrolyte
anode_active_material      --ionic_transport       --> reactant
anode_active_material      --ionic_transport       --> redox_electrolyte
anode_active_material      --ionic_transport       --> solid_electrolyte
anode_active_material      --ionic_transport       --> supporting_electrolyte
binder                     --constituent_of        --> anode_active_material
binder                     --constituent_of        --> catalyst_layer
binder                     --constituent_of        --> cathode_active_material
binder                     --constituent_of        --> gel_electrolyte  [selector alternative]
binder                     --constituent_of        --> ionic_liquid  [selector alternative]
binder                     --constituent_of        --> liquid_electrolyte  [selector alternative]
binder                     --constituent_of        --> polymer_electrolyte  [selector alternative]
binder                     --constituent_of        --> redox_electrolyte  [selector alternative]
binder                     --constituent_of        --> solid_electrolyte  [selector alternative]
binder                     --constituent_of        --> supporting_electrolyte  [selector alternative]
cathode                    --electronic_contact    --> cathode_active_material
cathode                    --ionic_transport       --> gel_electrolyte
cathode                    --ionic_transport       --> ionic_liquid
cathode                    --ionic_transport       --> liquid_electrolyte
cathode                    --ionic_transport       --> polymer_electrolyte
cathode                    --ionic_transport       --> redox_electrolyte
cathode                    --ionic_transport       --> solid_electrolyte
cathode                    --ionic_transport       --> supporting_electrolyte
cathode_active_material    --electronic_contact    --> conductive_additive
cathode_active_material    --ionic_transport       --> gel_electrolyte
cathode_active_material    --ionic_transport       --> ionic_liquid
cathode_active_material    --ionic_transport       --> liquid_electrolyte
cathode_active_material    --ionic_transport       --> polymer_electrolyte
cathode_active_material    --ionic_transport       --> redox_electrolyte
cathode_active_material    --ionic_transport       --> solid_electrolyte
cathode_active_material    --ionic_transport       --> supporting_electrolyte
co_catalyst                --constituent_of        --> gel_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> ionic_liquid  [selector alternative]
co_catalyst                --constituent_of        --> liquid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> polymer_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> redox_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> solid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> supporting_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> anode_active_material
conductive_additive        --constituent_of        --> catalyst_layer
conductive_additive        --constituent_of        --> cathode_active_material
conductive_additive        --constituent_of        --> gel_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> ionic_liquid  [selector alternative]
conductive_additive        --constituent_of        --> liquid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> polymer_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> redox_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> solid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> supporting_electrolyte  [selector alternative]
counter_electrode          --ionic_transport       --> gel_electrolyte
counter_electrode          --ionic_transport       --> ionic_liquid
counter_electrode          --ionic_transport       --> liquid_electrolyte
counter_electrode          --ionic_transport       --> polymer_electrolyte
counter_electrode          --ionic_transport       --> redox_electrolyte
counter_electrode          --ionic_transport       --> solid_electrolyte
counter_electrode          --ionic_transport       --> supporting_electrolyte
current_collector          --electronic_contact    --> anode
current_collector          --electronic_contact    --> anode_active_material
current_collector          --electronic_contact    --> cathode
current_collector          --electronic_contact    --> cathode_active_material
current_collector          --electronic_contact    --> working_electrode
dopant                     --constituent_of        --> gel_electrolyte  [selector alternative]
dopant                     --constituent_of        --> ionic_liquid  [selector alternative]
dopant                     --constituent_of        --> liquid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> polymer_electrolyte  [selector alternative]
dopant                     --constituent_of        --> redox_electrolyte  [selector alternative]
dopant                     --constituent_of        --> solid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> supporting_electrolyte  [selector alternative]
electrolyte                --constituent_of        --> electrolyte
interphase_sei             --ionic_transport       --> anode  [selector alternative]
interphase_sei             --ionic_transport       --> anode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> cathode  [selector alternative]
interphase_sei             --ionic_transport       --> cathode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> gel_electrolyte
interphase_sei             --ionic_transport       --> ionic_liquid
interphase_sei             --ionic_transport       --> liquid_electrolyte
interphase_sei             --ionic_transport       --> polymer_electrolyte
interphase_sei             --ionic_transport       --> redox_electrolyte
interphase_sei             --ionic_transport       --> solid_electrolyte
interphase_sei             --ionic_transport       --> supporting_electrolyte
interphase_sei             --ionic_transport       --> working_electrode  [selector alternative]
ion_transport_layer        --ionic_transport       --> anode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> catalyst_layer  [selector alternative]
ion_transport_layer        --ionic_transport       --> cathode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> sensing_layer  [selector alternative]
reference_electrode        --ionic_transport       --> gel_electrolyte
reference_electrode        --ionic_transport       --> ionic_liquid
reference_electrode        --ionic_transport       --> liquid_electrolyte
reference_electrode        --ionic_transport       --> polymer_electrolyte
reference_electrode        --ionic_transport       --> redox_electrolyte
reference_electrode        --ionic_transport       --> solid_electrolyte
reference_electrode        --ionic_transport       --> supporting_electrolyte
separator                  --ionic_transport       --> gel_electrolyte
separator                  --ionic_transport       --> ionic_liquid
separator                  --ionic_transport       --> liquid_electrolyte
separator                  --ionic_transport       --> polymer_electrolyte
separator                  --ionic_transport       --> redox_electrolyte
separator                  --ionic_transport       --> solid_electrolyte
separator                  --ionic_transport       --> supporting_electrolyte
surfactant                 --constituent_of        --> gel_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> ionic_liquid  [selector alternative]
surfactant                 --constituent_of        --> liquid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> polymer_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> redox_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> solid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> supporting_electrolyte  [selector alternative]
working_electrode          --electronic_contact    --> anode_active_material
working_electrode          --electronic_contact    --> cathode_active_material
working_electrode          --interfacial_charge_transfer--> reactant
working_electrode          --ionic_transport       --> gel_electrolyte
working_electrode          --ionic_transport       --> ionic_liquid
working_electrode          --ionic_transport       --> liquid_electrolyte
working_electrode          --ionic_transport       --> polymer_electrolyte
working_electrode          --ionic_transport       --> redox_electrolyte
working_electrode          --ionic_transport       --> separator
working_electrode          --ionic_transport       --> solid_electrolyte
working_electrode          --ionic_transport       --> supporting_electrolyte
```

#### `corrosion_cell`

Required coarse roles `['electrode', 'electrolyte']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `ionic_transport`, `interfacial_charge_transfer`

**Roles 32**: `anode` · `anode_active_material` · `binder` · `catalyst_layer` · `cathode` · `cathode_active_material` · `co_catalyst` · `conductive_additive` · `corrosion_inhibitor` · `corrosive_species` · `counter_electrode` · `current_collector` · `dopant` · `electrode` · `electrolyte` · `encapsulation_layer` · `gel_electrolyte` · `interphase_sei` · `ion_transport_layer` · `ionic_liquid` · `liquid_electrolyte` · `metal_substrate` · `passivation_layer` · `polymer_electrolyte` · `redox_electrolyte` · `reference_electrode` · `sensing_layer` · `solid_electrolyte` · `supporting_electrolyte` · `surfactant` · `test_medium` · `working_electrode`

**Edges 79**

```
binder                     --constituent_of        --> anode_active_material
binder                     --constituent_of        --> catalyst_layer
binder                     --constituent_of        --> cathode_active_material
binder                     --constituent_of        --> gel_electrolyte  [selector alternative]
binder                     --constituent_of        --> ionic_liquid  [selector alternative]
binder                     --constituent_of        --> liquid_electrolyte  [selector alternative]
binder                     --constituent_of        --> polymer_electrolyte  [selector alternative]
binder                     --constituent_of        --> redox_electrolyte  [selector alternative]
binder                     --constituent_of        --> solid_electrolyte  [selector alternative]
binder                     --constituent_of        --> supporting_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> gel_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> ionic_liquid  [selector alternative]
co_catalyst                --constituent_of        --> liquid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> polymer_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> redox_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> solid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> supporting_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> anode_active_material
conductive_additive        --constituent_of        --> catalyst_layer
conductive_additive        --constituent_of        --> cathode_active_material
conductive_additive        --constituent_of        --> gel_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> ionic_liquid  [selector alternative]
conductive_additive        --constituent_of        --> liquid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> polymer_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> redox_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> solid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> supporting_electrolyte  [selector alternative]
corrosion_inhibitor        --protective_barrier    --> metal_substrate
corrosion_inhibitor        --surface_binding       --> corrosive_species
counter_electrode          --ionic_transport       --> gel_electrolyte
counter_electrode          --ionic_transport       --> liquid_electrolyte
counter_electrode          --ionic_transport       --> supporting_electrolyte
current_collector          --electronic_contact    --> metal_substrate
dopant                     --constituent_of        --> gel_electrolyte  [selector alternative]
dopant                     --constituent_of        --> ionic_liquid  [selector alternative]
dopant                     --constituent_of        --> liquid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> polymer_electrolyte  [selector alternative]
dopant                     --constituent_of        --> redox_electrolyte  [selector alternative]
dopant                     --constituent_of        --> solid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> supporting_electrolyte  [selector alternative]
electrolyte                --constituent_of        --> electrolyte
encapsulation_layer        --protective_barrier    --> metal_substrate
encapsulation_layer        --protective_barrier    --> working_electrode
interphase_sei             --ionic_transport       --> anode  [selector alternative]
interphase_sei             --ionic_transport       --> anode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> cathode  [selector alternative]
interphase_sei             --ionic_transport       --> cathode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> working_electrode  [selector alternative]
ion_transport_layer        --ionic_transport       --> anode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> catalyst_layer  [selector alternative]
ion_transport_layer        --ionic_transport       --> cathode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> sensing_layer  [selector alternative]
metal_substrate            --electronic_contact    --> passivation_layer  [selector alternative]
metal_substrate            --interfacial_charge_transfer--> corrosive_species
metal_substrate            --ionic_transport       --> gel_electrolyte
metal_substrate            --ionic_transport       --> liquid_electrolyte
metal_substrate            --ionic_transport       --> supporting_electrolyte
metal_substrate            --phase_contact         --> test_medium
passivation_layer          --ionic_transport       --> corrosive_species
passivation_layer          --ionic_transport       --> liquid_electrolyte
passivation_layer          --phase_contact         --> test_medium
passivation_layer          --protective_barrier    --> metal_substrate
passivation_layer          --protective_barrier    --> working_electrode
reference_electrode        --ionic_transport       --> gel_electrolyte
reference_electrode        --ionic_transport       --> liquid_electrolyte
reference_electrode        --ionic_transport       --> supporting_electrolyte
surfactant                 --constituent_of        --> gel_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> ionic_liquid  [selector alternative]
surfactant                 --constituent_of        --> liquid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> polymer_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> redox_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> solid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> supporting_electrolyte  [selector alternative]
test_medium                --mass_transport        --> corrosive_species
working_electrode          --electronic_contact    --> passivation_layer  [selector alternative]
working_electrode          --interfacial_charge_transfer--> corrosive_species
working_electrode          --ionic_transport       --> gel_electrolyte
working_electrode          --ionic_transport       --> liquid_electrolyte
working_electrode          --ionic_transport       --> supporting_electrolyte
```

#### `coupled_recycling_electrolysis`

Required coarse roles `['electrode', 'electrolyte', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `electronic_contact`, `ionic_transport`, `interfacial_charge_transfer`

Any-of relation groups: {`reaction_conversion`, `mass_transport`}

**Roles 31**: `anode` · `anode_active_material` · `binder` · `catalyst_layer` · `cathode` · `cathode_active_material` · `co_catalyst` · `conductive_additive` · `current_collector` · `dopant` · `electrode` · `electrolyte` · `feed_solution` · `gas_diffusion_layer` · `gel_electrolyte` · `interphase_sei` · `ion_exchange_membrane` · `ion_transport_layer` · `ionic_liquid` · `liquid_electrolyte` · `polymer_electrolyte` · `product` · `proton_exchange_membrane` · `reactant` · `redox_electrolyte` · `sensing_layer` · `solid_electrolyte` · `species` · `supporting_electrolyte` · `surfactant` · `working_electrode`

**Edges 92**

```
anode                      --electronic_contact    --> catalyst_layer
anode                      --ionic_transport       --> ionic_liquid
anode                      --ionic_transport       --> liquid_electrolyte
anode                      --ionic_transport       --> redox_electrolyte
anode                      --ionic_transport       --> supporting_electrolyte
binder                     --constituent_of        --> anode_active_material
binder                     --constituent_of        --> catalyst_layer
binder                     --constituent_of        --> cathode_active_material
binder                     --constituent_of        --> gel_electrolyte  [selector alternative]
binder                     --constituent_of        --> ionic_liquid  [selector alternative]
binder                     --constituent_of        --> liquid_electrolyte  [selector alternative]
binder                     --constituent_of        --> polymer_electrolyte  [selector alternative]
binder                     --constituent_of        --> redox_electrolyte  [selector alternative]
binder                     --constituent_of        --> solid_electrolyte  [selector alternative]
binder                     --constituent_of        --> supporting_electrolyte  [selector alternative]
catalyst_layer             --catalytic_activation  --> reactant
catalyst_layer             --interfacial_charge_transfer--> product
catalyst_layer             --interfacial_charge_transfer--> reactant
catalyst_layer             --ionic_transport       --> ionic_liquid
catalyst_layer             --ionic_transport       --> liquid_electrolyte
catalyst_layer             --ionic_transport       --> redox_electrolyte
catalyst_layer             --ionic_transport       --> supporting_electrolyte
cathode                    --electronic_contact    --> catalyst_layer
cathode                    --ionic_transport       --> ionic_liquid
cathode                    --ionic_transport       --> liquid_electrolyte
cathode                    --ionic_transport       --> redox_electrolyte
cathode                    --ionic_transport       --> supporting_electrolyte
co_catalyst                --constituent_of        --> gel_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> ionic_liquid  [selector alternative]
co_catalyst                --constituent_of        --> liquid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> polymer_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> redox_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> solid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> supporting_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> anode_active_material
conductive_additive        --constituent_of        --> catalyst_layer
conductive_additive        --constituent_of        --> cathode_active_material
conductive_additive        --constituent_of        --> gel_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> ionic_liquid  [selector alternative]
conductive_additive        --constituent_of        --> liquid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> polymer_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> redox_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> solid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> supporting_electrolyte  [selector alternative]
current_collector          --electronic_contact    --> anode
current_collector          --electronic_contact    --> catalyst_layer
current_collector          --electronic_contact    --> cathode
current_collector          --electronic_contact    --> gas_diffusion_layer
current_collector          --electronic_contact    --> working_electrode
dopant                     --constituent_of        --> gel_electrolyte  [selector alternative]
dopant                     --constituent_of        --> ionic_liquid  [selector alternative]
dopant                     --constituent_of        --> liquid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> polymer_electrolyte  [selector alternative]
dopant                     --constituent_of        --> redox_electrolyte  [selector alternative]
dopant                     --constituent_of        --> solid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> supporting_electrolyte  [selector alternative]
electrolyte                --constituent_of        --> electrolyte
feed_solution              --mass_transport        --> catalyst_layer
feed_solution              --mass_transport        --> reactant
gas_diffusion_layer        --electronic_contact    --> catalyst_layer
gas_diffusion_layer        --mass_transport        --> reactant
interphase_sei             --ionic_transport       --> anode  [selector alternative]
interphase_sei             --ionic_transport       --> anode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> cathode  [selector alternative]
interphase_sei             --ionic_transport       --> cathode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> working_electrode  [selector alternative]
ion_exchange_membrane      --ionic_transport       --> ionic_liquid
ion_exchange_membrane      --ionic_transport       --> liquid_electrolyte
ion_exchange_membrane      --ionic_transport       --> redox_electrolyte
ion_exchange_membrane      --ionic_transport       --> supporting_electrolyte
ion_transport_layer        --ionic_transport       --> anode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> catalyst_layer  [selector alternative]
ion_transport_layer        --ionic_transport       --> cathode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> sensing_layer  [selector alternative]
proton_exchange_membrane   --ionic_transport       --> ionic_liquid
proton_exchange_membrane   --ionic_transport       --> liquid_electrolyte
proton_exchange_membrane   --ionic_transport       --> redox_electrolyte
proton_exchange_membrane   --ionic_transport       --> supporting_electrolyte
reactant                   --reaction_conversion   --> product
reactant                   --selective_permeation  --> ion_exchange_membrane
surfactant                 --constituent_of        --> gel_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> ionic_liquid  [selector alternative]
surfactant                 --constituent_of        --> liquid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> polymer_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> redox_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> solid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> supporting_electrolyte  [selector alternative]
working_electrode          --interfacial_charge_transfer--> reactant
working_electrode          --ionic_transport       --> ionic_liquid
working_electrode          --ionic_transport       --> liquid_electrolyte
working_electrode          --ionic_transport       --> redox_electrolyte
working_electrode          --ionic_transport       --> supporting_electrolyte
```

#### `electrocatalysis`

Required coarse roles `['electrode', 'electrolyte', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `electronic_contact`, `ionic_transport`, `interfacial_charge_transfer`

Any-of relation groups: {`catalytic_activation`, `reaction_conversion`}

**Roles 36**: `anode` · `anode_active_material` · `binder` · `carrier_gas` · `catalyst_layer` · `catalyst_support` · `cathode` · `cathode_active_material` · `co_catalyst` · `conductive_additive` · `counter_electrode` · `current_collector` · `dopant` · `electrode` · `electrolyte` · `feed_solution` · `gas_diffusion_layer` · `gel_electrolyte` · `interphase_sei` · `ion_transport_layer` · `ionic_liquid` · `liquid_electrolyte` · `polymer_electrolyte` · `product` · `proton_exchange_membrane` · `reactant` · `reaction_medium` · `redox_electrolyte` · `reference_electrode` · `sensing_layer` · `solid_electrolyte` · `species` · `substrate` · `supporting_electrolyte` · `surfactant` · `working_electrode`

**Edges 99**

```
binder                     --constituent_of        --> anode_active_material
binder                     --constituent_of        --> catalyst_layer
binder                     --constituent_of        --> cathode_active_material
binder                     --constituent_of        --> gel_electrolyte  [selector alternative]
binder                     --constituent_of        --> ionic_liquid  [selector alternative]
binder                     --constituent_of        --> liquid_electrolyte  [selector alternative]
binder                     --constituent_of        --> polymer_electrolyte  [selector alternative]
binder                     --constituent_of        --> redox_electrolyte  [selector alternative]
binder                     --constituent_of        --> solid_electrolyte  [selector alternative]
binder                     --constituent_of        --> supporting_electrolyte  [selector alternative]
catalyst_layer             --catalytic_activation  --> reactant
catalyst_layer             --electronic_contact    --> conductive_additive
catalyst_layer             --interfacial_charge_transfer--> product
catalyst_layer             --interfacial_charge_transfer--> reactant
catalyst_layer             --ionic_transport       --> gel_electrolyte
catalyst_layer             --ionic_transport       --> ionic_liquid
catalyst_layer             --ionic_transport       --> liquid_electrolyte
catalyst_layer             --ionic_transport       --> polymer_electrolyte
catalyst_layer             --ionic_transport       --> redox_electrolyte
catalyst_layer             --ionic_transport       --> solid_electrolyte
catalyst_layer             --ionic_transport       --> supporting_electrolyte
catalyst_layer             --surface_binding       --> reactant
catalyst_support           --mechanical_support    --> catalyst_layer
co_catalyst                --catalytic_activation  --> reactant
co_catalyst                --constituent_of        --> gel_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> ionic_liquid  [selector alternative]
co_catalyst                --constituent_of        --> liquid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> polymer_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> redox_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> solid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> supporting_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> anode_active_material
conductive_additive        --constituent_of        --> catalyst_layer
conductive_additive        --constituent_of        --> cathode_active_material
conductive_additive        --constituent_of        --> gel_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> ionic_liquid  [selector alternative]
conductive_additive        --constituent_of        --> liquid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> polymer_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> redox_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> solid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> supporting_electrolyte  [selector alternative]
counter_electrode          --ionic_transport       --> gel_electrolyte
counter_electrode          --ionic_transport       --> ionic_liquid
counter_electrode          --ionic_transport       --> liquid_electrolyte
counter_electrode          --ionic_transport       --> polymer_electrolyte
counter_electrode          --ionic_transport       --> redox_electrolyte
counter_electrode          --ionic_transport       --> solid_electrolyte
counter_electrode          --ionic_transport       --> supporting_electrolyte
current_collector          --electronic_contact    --> catalyst_layer
current_collector          --electronic_contact    --> gas_diffusion_layer
current_collector          --electronic_contact    --> working_electrode
dopant                     --constituent_of        --> gel_electrolyte  [selector alternative]
dopant                     --constituent_of        --> ionic_liquid  [selector alternative]
dopant                     --constituent_of        --> liquid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> polymer_electrolyte  [selector alternative]
dopant                     --constituent_of        --> redox_electrolyte  [selector alternative]
dopant                     --constituent_of        --> solid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> supporting_electrolyte  [selector alternative]
electrolyte                --constituent_of        --> electrolyte
feed_solution              --mass_transport        --> reactant
gas_diffusion_layer        --electronic_contact    --> catalyst_layer
gas_diffusion_layer        --mass_transport        --> carrier_gas
gas_diffusion_layer        --mass_transport        --> reactant
interphase_sei             --ionic_transport       --> anode  [selector alternative]
interphase_sei             --ionic_transport       --> anode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> cathode  [selector alternative]
interphase_sei             --ionic_transport       --> cathode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> working_electrode  [selector alternative]
ion_transport_layer        --ionic_transport       --> anode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> catalyst_layer  [selector alternative]
ion_transport_layer        --ionic_transport       --> cathode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> sensing_layer  [selector alternative]
proton_exchange_membrane   --ionic_transport       --> liquid_electrolyte
reactant                   --reaction_conversion   --> product
reaction_medium            --mass_transport        --> reactant
reference_electrode        --ionic_transport       --> gel_electrolyte
reference_electrode        --ionic_transport       --> ionic_liquid
reference_electrode        --ionic_transport       --> liquid_electrolyte
reference_electrode        --ionic_transport       --> polymer_electrolyte
reference_electrode        --ionic_transport       --> redox_electrolyte
reference_electrode        --ionic_transport       --> solid_electrolyte
reference_electrode        --ionic_transport       --> supporting_electrolyte
substrate                  --mechanical_support    --> working_electrode
surfactant                 --constituent_of        --> gel_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> ionic_liquid  [selector alternative]
surfactant                 --constituent_of        --> liquid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> polymer_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> redox_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> solid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> supporting_electrolyte  [selector alternative]
working_electrode          --electronic_contact    --> catalyst_layer
working_electrode          --interfacial_charge_transfer--> reactant
working_electrode          --ionic_transport       --> gel_electrolyte
working_electrode          --ionic_transport       --> ionic_liquid
working_electrode          --ionic_transport       --> liquid_electrolyte
working_electrode          --ionic_transport       --> polymer_electrolyte
working_electrode          --ionic_transport       --> redox_electrolyte
working_electrode          --ionic_transport       --> solid_electrolyte
working_electrode          --ionic_transport       --> supporting_electrolyte
```

#### `electrochemical_sensor`

Required coarse roles `['electrode', 'electrolyte', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `electronic_contact`, `ionic_transport`

Any-of relation groups: {`interfacial_charge_transfer`, `surface_binding`, `phase_contact`}

**Roles 39**: `anode` · `anode_active_material` · `antibody` · `aptamer` · `binder` · `catalyst_layer` · `cathode` · `cathode_active_material` · `co_catalyst` · `conductive_additive` · `counter_electrode` · `current_collector` · `detect_target` · `dopant` · `electrode` · `electrolyte` · `enzyme` · `gel_electrolyte` · `imprinted_site` · `interferent` · `interphase_sei` · `ion_transport_layer` · `ionic_liquid` · `liquid_electrolyte` · `metal_substrate` · `passivation_layer` · `polymer_electrolyte` · `probe` · `redox_electrolyte` · `reference_electrode` · `selective_layer` · `sensing_layer` · `solid_electrolyte` · `species` · `supporting_electrolyte` · `surface_functionalization` · `surfactant` · `test_medium` · `working_electrode`

**Edges 94**

```
antibody                   --surface_binding       --> detect_target
aptamer                    --surface_binding       --> detect_target
binder                     --constituent_of        --> anode_active_material
binder                     --constituent_of        --> catalyst_layer
binder                     --constituent_of        --> cathode_active_material
binder                     --constituent_of        --> gel_electrolyte  [selector alternative]
binder                     --constituent_of        --> ionic_liquid  [selector alternative]
binder                     --constituent_of        --> liquid_electrolyte  [selector alternative]
binder                     --constituent_of        --> polymer_electrolyte  [selector alternative]
binder                     --constituent_of        --> redox_electrolyte  [selector alternative]
binder                     --constituent_of        --> solid_electrolyte  [selector alternative]
binder                     --constituent_of        --> supporting_electrolyte  [selector alternative]
catalyst_layer             --ionic_transport       --> gel_electrolyte
catalyst_layer             --ionic_transport       --> ionic_liquid
catalyst_layer             --ionic_transport       --> liquid_electrolyte
catalyst_layer             --ionic_transport       --> supporting_electrolyte
co_catalyst                --constituent_of        --> gel_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> ionic_liquid  [selector alternative]
co_catalyst                --constituent_of        --> liquid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> polymer_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> redox_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> solid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> supporting_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> anode_active_material
conductive_additive        --constituent_of        --> catalyst_layer
conductive_additive        --constituent_of        --> cathode_active_material
conductive_additive        --constituent_of        --> gel_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> ionic_liquid  [selector alternative]
conductive_additive        --constituent_of        --> liquid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> polymer_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> redox_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> solid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> supporting_electrolyte  [selector alternative]
counter_electrode          --ionic_transport       --> gel_electrolyte
counter_electrode          --ionic_transport       --> ionic_liquid
counter_electrode          --ionic_transport       --> liquid_electrolyte
counter_electrode          --ionic_transport       --> supporting_electrolyte
current_collector          --electronic_contact    --> catalyst_layer
current_collector          --electronic_contact    --> sensing_layer
current_collector          --electronic_contact    --> working_electrode
detect_target              --selective_permeation  --> selective_layer
dopant                     --constituent_of        --> gel_electrolyte  [selector alternative]
dopant                     --constituent_of        --> ionic_liquid  [selector alternative]
dopant                     --constituent_of        --> liquid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> polymer_electrolyte  [selector alternative]
dopant                     --constituent_of        --> redox_electrolyte  [selector alternative]
dopant                     --constituent_of        --> solid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> supporting_electrolyte  [selector alternative]
electrolyte                --constituent_of        --> electrolyte
enzyme                     --constituent_of        --> sensing_layer
enzyme                     --surface_binding       --> detect_target
imprinted_site             --surface_binding       --> detect_target
interphase_sei             --ionic_transport       --> anode  [selector alternative]
interphase_sei             --ionic_transport       --> anode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> cathode  [selector alternative]
interphase_sei             --ionic_transport       --> cathode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> working_electrode  [selector alternative]
ion_transport_layer        --ionic_transport       --> anode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> catalyst_layer  [selector alternative]
ion_transport_layer        --ionic_transport       --> cathode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> sensing_layer  [selector alternative]
metal_substrate            --electronic_contact    --> passivation_layer  [selector alternative]
probe                      --interfacial_charge_transfer--> detect_target
probe                      --surface_binding       --> detect_target
probe                      --surface_binding       --> interferent
reference_electrode        --ionic_transport       --> gel_electrolyte
reference_electrode        --ionic_transport       --> ionic_liquid
reference_electrode        --ionic_transport       --> liquid_electrolyte
reference_electrode        --ionic_transport       --> supporting_electrolyte
sensing_layer              --electronic_contact    --> conductive_additive
sensing_layer              --interfacial_charge_transfer--> detect_target
sensing_layer              --ionic_transport       --> gel_electrolyte
sensing_layer              --ionic_transport       --> ionic_liquid
sensing_layer              --ionic_transport       --> liquid_electrolyte
sensing_layer              --ionic_transport       --> supporting_electrolyte
sensing_layer              --phase_contact         --> detect_target
supporting_electrolyte     --ionic_transport       --> detect_target
surface_functionalization  --constituent_of        --> sensing_layer
surfactant                 --constituent_of        --> gel_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> ionic_liquid  [selector alternative]
surfactant                 --constituent_of        --> liquid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> polymer_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> redox_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> solid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> supporting_electrolyte  [selector alternative]
test_medium                --mass_transport        --> detect_target
working_electrode          --electronic_contact    --> catalyst_layer
working_electrode          --electronic_contact    --> passivation_layer  [selector alternative]
working_electrode          --electronic_contact    --> sensing_layer
working_electrode          --interfacial_charge_transfer--> detect_target
working_electrode          --ionic_transport       --> gel_electrolyte
working_electrode          --ionic_transport       --> ionic_liquid
working_electrode          --ionic_transport       --> liquid_electrolyte
working_electrode          --ionic_transport       --> supporting_electrolyte
```

#### `flow_cell`

Required coarse roles `['electrode', 'electrolyte', 'medium']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `electronic_contact`, `ionic_transport`, `mass_transport`

**Roles 33**: `anode` · `anode_active_material` · `binder` · `carrier_gas` · `catalyst_layer` · `cathode` · `cathode_active_material` · `co_catalyst` · `conductive_additive` · `current_collector` · `dopant` · `electrode` · `electrolyte` · `feed_solution` · `flow_cell_body` · `gas_diffusion_layer` · `gel_electrolyte` · `interphase_sei` · `ion_exchange_membrane` · `ion_transport_layer` · `ionic_liquid` · `liquid_electrolyte` · `medium` · `polymer_electrolyte` · `product` · `proton_exchange_membrane` · `reactant` · `redox_electrolyte` · `sensing_layer` · `solid_electrolyte` · `supporting_electrolyte` · `surfactant` · `working_electrode`

**Edges 93**

```
anode                      --ionic_transport       --> ionic_liquid
anode                      --ionic_transport       --> liquid_electrolyte
anode                      --ionic_transport       --> redox_electrolyte
anode                      --ionic_transport       --> supporting_electrolyte
binder                     --constituent_of        --> anode_active_material
binder                     --constituent_of        --> catalyst_layer
binder                     --constituent_of        --> cathode_active_material
binder                     --constituent_of        --> gel_electrolyte  [selector alternative]
binder                     --constituent_of        --> ionic_liquid  [selector alternative]
binder                     --constituent_of        --> liquid_electrolyte  [selector alternative]
binder                     --constituent_of        --> polymer_electrolyte  [selector alternative]
binder                     --constituent_of        --> redox_electrolyte  [selector alternative]
binder                     --constituent_of        --> solid_electrolyte  [selector alternative]
binder                     --constituent_of        --> supporting_electrolyte  [selector alternative]
catalyst_layer             --catalytic_activation  --> reactant
catalyst_layer             --interfacial_charge_transfer--> reactant
catalyst_layer             --ionic_transport       --> ionic_liquid
catalyst_layer             --ionic_transport       --> liquid_electrolyte
catalyst_layer             --ionic_transport       --> redox_electrolyte
catalyst_layer             --ionic_transport       --> supporting_electrolyte
cathode                    --ionic_transport       --> ionic_liquid
cathode                    --ionic_transport       --> liquid_electrolyte
cathode                    --ionic_transport       --> redox_electrolyte
cathode                    --ionic_transport       --> supporting_electrolyte
co_catalyst                --constituent_of        --> gel_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> ionic_liquid  [selector alternative]
co_catalyst                --constituent_of        --> liquid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> polymer_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> redox_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> solid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> supporting_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> anode_active_material
conductive_additive        --constituent_of        --> catalyst_layer
conductive_additive        --constituent_of        --> cathode_active_material
conductive_additive        --constituent_of        --> gel_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> ionic_liquid  [selector alternative]
conductive_additive        --constituent_of        --> liquid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> polymer_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> redox_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> solid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> supporting_electrolyte  [selector alternative]
current_collector          --electronic_contact    --> anode
current_collector          --electronic_contact    --> catalyst_layer
current_collector          --electronic_contact    --> cathode
current_collector          --electronic_contact    --> gas_diffusion_layer
current_collector          --electronic_contact    --> working_electrode
dopant                     --constituent_of        --> gel_electrolyte  [selector alternative]
dopant                     --constituent_of        --> ionic_liquid  [selector alternative]
dopant                     --constituent_of        --> liquid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> polymer_electrolyte  [selector alternative]
dopant                     --constituent_of        --> redox_electrolyte  [selector alternative]
dopant                     --constituent_of        --> solid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> supporting_electrolyte  [selector alternative]
electrolyte                --constituent_of        --> electrolyte
feed_solution              --mass_transport        --> catalyst_layer
feed_solution              --mass_transport        --> reactant
flow_cell_body             --mechanical_support    --> ion_exchange_membrane
flow_cell_body             --mechanical_support    --> working_electrode
gas_diffusion_layer        --electronic_contact    --> catalyst_layer
gas_diffusion_layer        --mass_transport        --> carrier_gas
gas_diffusion_layer        --mass_transport        --> reactant
interphase_sei             --ionic_transport       --> anode  [selector alternative]
interphase_sei             --ionic_transport       --> anode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> cathode  [selector alternative]
interphase_sei             --ionic_transport       --> cathode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> working_electrode  [selector alternative]
ion_exchange_membrane      --ionic_transport       --> ionic_liquid
ion_exchange_membrane      --ionic_transport       --> liquid_electrolyte
ion_exchange_membrane      --ionic_transport       --> redox_electrolyte
ion_exchange_membrane      --ionic_transport       --> supporting_electrolyte
ion_exchange_membrane      --mass_transport        --> feed_solution
ion_transport_layer        --ionic_transport       --> anode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> catalyst_layer  [selector alternative]
ion_transport_layer        --ionic_transport       --> cathode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> sensing_layer  [selector alternative]
proton_exchange_membrane   --ionic_transport       --> ionic_liquid
proton_exchange_membrane   --ionic_transport       --> liquid_electrolyte
proton_exchange_membrane   --ionic_transport       --> redox_electrolyte
proton_exchange_membrane   --ionic_transport       --> supporting_electrolyte
reactant                   --reaction_conversion   --> product
reactant                   --selective_permeation  --> ion_exchange_membrane
surfactant                 --constituent_of        --> gel_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> ionic_liquid  [selector alternative]
surfactant                 --constituent_of        --> liquid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> polymer_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> redox_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> solid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> supporting_electrolyte  [selector alternative]
working_electrode          --electronic_contact    --> catalyst_layer
working_electrode          --ionic_transport       --> ionic_liquid
working_electrode          --ionic_transport       --> liquid_electrolyte
working_electrode          --ionic_transport       --> redox_electrolyte
working_electrode          --ionic_transport       --> supporting_electrolyte
```

#### `membrane_electrode_assembly`

Required coarse roles `['electrode', 'medium']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `electronic_contact`, `ionic_transport`, `mass_transport`

Any-of relation groups: {`interfacial_charge_transfer`, `catalytic_activation`}

**Roles 36**: `anode` · `anode_active_material` · `barrier_membrane` · `binder` · `carrier_gas` · `catalyst_layer` · `cathode` · `cathode_active_material` · `co_catalyst` · `conductive_additive` · `current_collector` · `diffusion_layer` · `dopant` · `electrode` · `electrolyte` · `feed_solution` · `flow_cell_body` · `gas_diffusion_layer` · `gel_electrolyte` · `interphase_sei` · `ion_exchange_membrane` · `ion_transport_layer` · `ionic_liquid` · `liquid_electrolyte` · `medium` · `polymer_electrolyte` · `product` · `proton_exchange_membrane` · `reactant` · `redox_electrolyte` · `sensing_layer` · `solid_electrolyte` · `supporting_electrolyte` · `surfactant` · `test_medium` · `working_electrode`

**Edges 86**

```
anode                      --electronic_contact    --> diffusion_layer
anode                      --electronic_contact    --> gas_diffusion_layer
anode                      --ionic_transport       --> ion_exchange_membrane
anode                      --ionic_transport       --> proton_exchange_membrane
binder                     --constituent_of        --> anode_active_material
binder                     --constituent_of        --> catalyst_layer
binder                     --constituent_of        --> cathode_active_material
binder                     --constituent_of        --> gel_electrolyte  [selector alternative]
binder                     --constituent_of        --> ionic_liquid  [selector alternative]
binder                     --constituent_of        --> liquid_electrolyte  [selector alternative]
binder                     --constituent_of        --> polymer_electrolyte  [selector alternative]
binder                     --constituent_of        --> redox_electrolyte  [selector alternative]
binder                     --constituent_of        --> solid_electrolyte  [selector alternative]
binder                     --constituent_of        --> supporting_electrolyte  [selector alternative]
carrier_gas                --mass_transport        --> gas_diffusion_layer
catalyst_layer             --catalytic_activation  --> reactant
catalyst_layer             --electronic_contact    --> conductive_additive
catalyst_layer             --interfacial_charge_transfer--> reactant
catalyst_layer             --ionic_transport       --> ion_exchange_membrane
catalyst_layer             --ionic_transport       --> proton_exchange_membrane
cathode                    --electronic_contact    --> diffusion_layer
cathode                    --electronic_contact    --> gas_diffusion_layer
cathode                    --ionic_transport       --> ion_exchange_membrane
cathode                    --ionic_transport       --> proton_exchange_membrane
co_catalyst                --constituent_of        --> gel_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> ionic_liquid  [selector alternative]
co_catalyst                --constituent_of        --> liquid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> polymer_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> redox_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> solid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> supporting_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> anode_active_material
conductive_additive        --constituent_of        --> catalyst_layer
conductive_additive        --constituent_of        --> cathode_active_material
conductive_additive        --constituent_of        --> gel_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> ionic_liquid  [selector alternative]
conductive_additive        --constituent_of        --> liquid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> polymer_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> redox_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> solid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> supporting_electrolyte  [selector alternative]
current_collector          --electronic_contact    --> anode
current_collector          --electronic_contact    --> catalyst_layer
current_collector          --electronic_contact    --> cathode
current_collector          --electronic_contact    --> diffusion_layer
current_collector          --electronic_contact    --> gas_diffusion_layer
diffusion_layer            --electronic_contact    --> catalyst_layer
diffusion_layer            --mass_transport        --> product
diffusion_layer            --mass_transport        --> reactant
dopant                     --constituent_of        --> gel_electrolyte  [selector alternative]
dopant                     --constituent_of        --> ionic_liquid  [selector alternative]
dopant                     --constituent_of        --> liquid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> polymer_electrolyte  [selector alternative]
dopant                     --constituent_of        --> redox_electrolyte  [selector alternative]
dopant                     --constituent_of        --> solid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> supporting_electrolyte  [selector alternative]
electrolyte                --constituent_of        --> electrolyte
feed_solution              --mass_transport        --> diffusion_layer
feed_solution              --mass_transport        --> gas_diffusion_layer
flow_cell_body             --mechanical_support    --> diffusion_layer
flow_cell_body             --mechanical_support    --> gas_diffusion_layer
flow_cell_body             --mechanical_support    --> proton_exchange_membrane
gas_diffusion_layer        --electronic_contact    --> catalyst_layer
gas_diffusion_layer        --mass_transport        --> product
gas_diffusion_layer        --mass_transport        --> reactant
interphase_sei             --ionic_transport       --> anode  [selector alternative]
interphase_sei             --ionic_transport       --> anode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> cathode  [selector alternative]
interphase_sei             --ionic_transport       --> cathode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> working_electrode  [selector alternative]
ion_exchange_membrane      --ionic_transport       --> reactant
ion_transport_layer        --ionic_transport       --> anode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> catalyst_layer  [selector alternative]
ion_transport_layer        --ionic_transport       --> cathode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> sensing_layer  [selector alternative]
proton_exchange_membrane   --ionic_transport       --> reactant
proton_exchange_membrane   --mass_transport        --> test_medium
reactant                   --reaction_conversion   --> product
reactant                   --selective_permeation  --> proton_exchange_membrane
surfactant                 --constituent_of        --> gel_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> ionic_liquid  [selector alternative]
surfactant                 --constituent_of        --> liquid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> polymer_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> redox_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> solid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> supporting_electrolyte  [selector alternative]
```

#### `photoelectrochemical`

Required coarse roles `['electrode', 'electrolyte', 'active_layer']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `electronic_contact`, `ionic_transport`, `optical_excitation`

Any-of relation groups: {`interfacial_charge_transfer`, `space_charge_junction`}

**Roles 35**: `absorber` · `active_layer` · `anode` · `anode_active_material` · `binder` · `catalyst_layer` · `cathode` · `cathode_active_material` · `co_catalyst` · `conductive_additive` · `counter_electrode` · `current_collector` · `dopant` · `electrode` · `electrolyte` · `electron_transport_layer` · `gel_electrolyte` · `hole_transport_layer` · `illumination` · `interphase_sei` · `ion_transport_layer` · `ionic_liquid` · `liquid_electrolyte` · `photocatalyst` · `polymer_electrolyte` · `product` · `reactant` · `reaction_medium` · `redox_electrolyte` · `reference_electrode` · `sensing_layer` · `solid_electrolyte` · `supporting_electrolyte` · `surfactant` · `working_electrode`

**Edges 106**

```
absorber                   --electronic_contact    --> co_catalyst
absorber                   --electronic_contact    --> electron_transport_layer
absorber                   --electronic_contact    --> hole_transport_layer
absorber                   --interfacial_charge_transfer--> reactant
absorber                   --ionic_transport       --> gel_electrolyte
absorber                   --ionic_transport       --> ionic_liquid
absorber                   --ionic_transport       --> liquid_electrolyte
absorber                   --ionic_transport       --> polymer_electrolyte
absorber                   --ionic_transport       --> redox_electrolyte
absorber                   --ionic_transport       --> solid_electrolyte
absorber                   --ionic_transport       --> supporting_electrolyte
absorber                   --space_charge_junction --> electron_transport_layer
absorber                   --space_charge_junction --> hole_transport_layer
absorber                   --space_charge_junction --> photocatalyst
binder                     --constituent_of        --> anode_active_material
binder                     --constituent_of        --> catalyst_layer
binder                     --constituent_of        --> cathode_active_material
binder                     --constituent_of        --> gel_electrolyte  [selector alternative]
binder                     --constituent_of        --> ionic_liquid  [selector alternative]
binder                     --constituent_of        --> liquid_electrolyte  [selector alternative]
binder                     --constituent_of        --> polymer_electrolyte  [selector alternative]
binder                     --constituent_of        --> redox_electrolyte  [selector alternative]
binder                     --constituent_of        --> solid_electrolyte  [selector alternative]
binder                     --constituent_of        --> supporting_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> gel_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> ionic_liquid  [selector alternative]
co_catalyst                --constituent_of        --> liquid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> polymer_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> redox_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> solid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> supporting_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> anode_active_material
conductive_additive        --constituent_of        --> catalyst_layer
conductive_additive        --constituent_of        --> cathode_active_material
conductive_additive        --constituent_of        --> gel_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> ionic_liquid  [selector alternative]
conductive_additive        --constituent_of        --> liquid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> polymer_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> redox_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> solid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> supporting_electrolyte  [selector alternative]
counter_electrode          --ionic_transport       --> gel_electrolyte
counter_electrode          --ionic_transport       --> ionic_liquid
counter_electrode          --ionic_transport       --> liquid_electrolyte
counter_electrode          --ionic_transport       --> polymer_electrolyte
counter_electrode          --ionic_transport       --> redox_electrolyte
counter_electrode          --ionic_transport       --> solid_electrolyte
counter_electrode          --ionic_transport       --> supporting_electrolyte
current_collector          --electronic_contact    --> absorber
current_collector          --electronic_contact    --> electron_transport_layer
current_collector          --electronic_contact    --> hole_transport_layer
current_collector          --electronic_contact    --> photocatalyst
current_collector          --electronic_contact    --> working_electrode
dopant                     --constituent_of        --> gel_electrolyte  [selector alternative]
dopant                     --constituent_of        --> ionic_liquid  [selector alternative]
dopant                     --constituent_of        --> liquid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> polymer_electrolyte  [selector alternative]
dopant                     --constituent_of        --> redox_electrolyte  [selector alternative]
dopant                     --constituent_of        --> solid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> supporting_electrolyte  [selector alternative]
electrolyte                --constituent_of        --> electrolyte
illumination               --optical_excitation    --> absorber
illumination               --optical_excitation    --> photocatalyst
interphase_sei             --ionic_transport       --> anode  [selector alternative]
interphase_sei             --ionic_transport       --> anode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> cathode  [selector alternative]
interphase_sei             --ionic_transport       --> cathode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> working_electrode  [selector alternative]
ion_transport_layer        --ionic_transport       --> anode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> catalyst_layer  [selector alternative]
ion_transport_layer        --ionic_transport       --> cathode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> sensing_layer  [selector alternative]
photocatalyst              --catalytic_activation  --> reactant
photocatalyst              --interfacial_charge_transfer--> reactant
photocatalyst              --ionic_transport       --> gel_electrolyte
photocatalyst              --ionic_transport       --> ionic_liquid
photocatalyst              --ionic_transport       --> liquid_electrolyte
photocatalyst              --ionic_transport       --> polymer_electrolyte
photocatalyst              --ionic_transport       --> redox_electrolyte
photocatalyst              --ionic_transport       --> solid_electrolyte
photocatalyst              --ionic_transport       --> supporting_electrolyte
reactant                   --reaction_conversion   --> product
reaction_medium            --mass_transport        --> reactant
reference_electrode        --ionic_transport       --> gel_electrolyte
reference_electrode        --ionic_transport       --> ionic_liquid
reference_electrode        --ionic_transport       --> liquid_electrolyte
reference_electrode        --ionic_transport       --> polymer_electrolyte
reference_electrode        --ionic_transport       --> redox_electrolyte
reference_electrode        --ionic_transport       --> solid_electrolyte
reference_electrode        --ionic_transport       --> supporting_electrolyte
surfactant                 --constituent_of        --> gel_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> ionic_liquid  [selector alternative]
surfactant                 --constituent_of        --> liquid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> polymer_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> redox_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> solid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> supporting_electrolyte  [selector alternative]
working_electrode          --electronic_contact    --> absorber
working_electrode          --electronic_contact    --> photocatalyst
working_electrode          --ionic_transport       --> gel_electrolyte
working_electrode          --ionic_transport       --> ionic_liquid
working_electrode          --ionic_transport       --> liquid_electrolyte
working_electrode          --ionic_transport       --> polymer_electrolyte
working_electrode          --ionic_transport       --> redox_electrolyte
working_electrode          --ionic_transport       --> solid_electrolyte
working_electrode          --ionic_transport       --> supporting_electrolyte
```

#### `supercapacitor`

Required coarse roles `['electrode', 'electrolyte']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `electronic_contact`, `ionic_transport`

**Roles 27**: `anode` · `anode_active_material` · `binder` · `catalyst_layer` · `cathode` · `cathode_active_material` · `co_catalyst` · `conductive_additive` · `counter_electrode` · `current_collector` · `dopant` · `electrode` · `electrolyte` · `gel_electrolyte` · `interphase_sei` · `ion_transport_layer` · `ionic_liquid` · `liquid_electrolyte` · `polymer_electrolyte` · `reactant` · `redox_electrolyte` · `sensing_layer` · `separator` · `solid_electrolyte` · `supporting_electrolyte` · `surfactant` · `working_electrode`

**Edges 111**

```
anode                      --ionic_transport       --> gel_electrolyte
anode                      --ionic_transport       --> ionic_liquid
anode                      --ionic_transport       --> liquid_electrolyte
anode                      --ionic_transport       --> polymer_electrolyte
anode                      --ionic_transport       --> redox_electrolyte
anode                      --ionic_transport       --> solid_electrolyte
anode                      --ionic_transport       --> supporting_electrolyte
anode_active_material      --electronic_contact    --> conductive_additive
anode_active_material      --ionic_transport       --> gel_electrolyte
anode_active_material      --ionic_transport       --> ionic_liquid
anode_active_material      --ionic_transport       --> liquid_electrolyte
anode_active_material      --ionic_transport       --> polymer_electrolyte
anode_active_material      --ionic_transport       --> redox_electrolyte
anode_active_material      --ionic_transport       --> solid_electrolyte
anode_active_material      --ionic_transport       --> supporting_electrolyte
binder                     --constituent_of        --> anode_active_material
binder                     --constituent_of        --> catalyst_layer
binder                     --constituent_of        --> cathode_active_material
binder                     --constituent_of        --> gel_electrolyte  [selector alternative]
binder                     --constituent_of        --> ionic_liquid  [selector alternative]
binder                     --constituent_of        --> liquid_electrolyte  [selector alternative]
binder                     --constituent_of        --> polymer_electrolyte  [selector alternative]
binder                     --constituent_of        --> redox_electrolyte  [selector alternative]
binder                     --constituent_of        --> solid_electrolyte  [selector alternative]
binder                     --constituent_of        --> supporting_electrolyte  [selector alternative]
cathode                    --ionic_transport       --> gel_electrolyte
cathode                    --ionic_transport       --> ionic_liquid
cathode                    --ionic_transport       --> liquid_electrolyte
cathode                    --ionic_transport       --> polymer_electrolyte
cathode                    --ionic_transport       --> redox_electrolyte
cathode                    --ionic_transport       --> solid_electrolyte
cathode                    --ionic_transport       --> supporting_electrolyte
cathode_active_material    --electronic_contact    --> conductive_additive
cathode_active_material    --interfacial_charge_transfer--> reactant
cathode_active_material    --ionic_transport       --> gel_electrolyte
cathode_active_material    --ionic_transport       --> ionic_liquid
cathode_active_material    --ionic_transport       --> liquid_electrolyte
cathode_active_material    --ionic_transport       --> polymer_electrolyte
cathode_active_material    --ionic_transport       --> redox_electrolyte
cathode_active_material    --ionic_transport       --> solid_electrolyte
cathode_active_material    --ionic_transport       --> supporting_electrolyte
co_catalyst                --constituent_of        --> gel_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> ionic_liquid  [selector alternative]
co_catalyst                --constituent_of        --> liquid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> polymer_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> redox_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> solid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> supporting_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> anode_active_material
conductive_additive        --constituent_of        --> catalyst_layer
conductive_additive        --constituent_of        --> cathode_active_material
conductive_additive        --constituent_of        --> gel_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> ionic_liquid  [selector alternative]
conductive_additive        --constituent_of        --> liquid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> polymer_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> redox_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> solid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> supporting_electrolyte  [selector alternative]
counter_electrode          --electronic_contact    --> anode_active_material
counter_electrode          --ionic_transport       --> gel_electrolyte
counter_electrode          --ionic_transport       --> ionic_liquid
counter_electrode          --ionic_transport       --> liquid_electrolyte
counter_electrode          --ionic_transport       --> polymer_electrolyte
counter_electrode          --ionic_transport       --> redox_electrolyte
counter_electrode          --ionic_transport       --> solid_electrolyte
counter_electrode          --ionic_transport       --> supporting_electrolyte
current_collector          --electronic_contact    --> anode
current_collector          --electronic_contact    --> anode_active_material
current_collector          --electronic_contact    --> cathode
current_collector          --electronic_contact    --> cathode_active_material
current_collector          --electronic_contact    --> counter_electrode
current_collector          --electronic_contact    --> working_electrode
dopant                     --constituent_of        --> gel_electrolyte  [selector alternative]
dopant                     --constituent_of        --> ionic_liquid  [selector alternative]
dopant                     --constituent_of        --> liquid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> polymer_electrolyte  [selector alternative]
dopant                     --constituent_of        --> redox_electrolyte  [selector alternative]
dopant                     --constituent_of        --> solid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> supporting_electrolyte  [selector alternative]
electrolyte                --constituent_of        --> electrolyte
interphase_sei             --ionic_transport       --> anode  [selector alternative]
interphase_sei             --ionic_transport       --> anode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> cathode  [selector alternative]
interphase_sei             --ionic_transport       --> cathode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> working_electrode  [selector alternative]
ion_transport_layer        --ionic_transport       --> anode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> catalyst_layer  [selector alternative]
ion_transport_layer        --ionic_transport       --> cathode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> sensing_layer  [selector alternative]
separator                  --ionic_transport       --> gel_electrolyte
separator                  --ionic_transport       --> ionic_liquid
separator                  --ionic_transport       --> liquid_electrolyte
separator                  --ionic_transport       --> polymer_electrolyte
separator                  --ionic_transport       --> redox_electrolyte
separator                  --ionic_transport       --> solid_electrolyte
separator                  --ionic_transport       --> supporting_electrolyte
surfactant                 --constituent_of        --> gel_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> ionic_liquid  [selector alternative]
surfactant                 --constituent_of        --> liquid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> polymer_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> redox_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> solid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> supporting_electrolyte  [selector alternative]
working_electrode          --electronic_contact    --> cathode_active_material
working_electrode          --ionic_transport       --> gel_electrolyte
working_electrode          --ionic_transport       --> ionic_liquid
working_electrode          --ionic_transport       --> liquid_electrolyte
working_electrode          --ionic_transport       --> polymer_electrolyte
working_electrode          --ionic_transport       --> redox_electrolyte
working_electrode          --ionic_transport       --> solid_electrolyte
working_electrode          --ionic_transport       --> supporting_electrolyte
```

#### `three_electrode`

Required coarse roles `['electrode', 'electrolyte']` · required fine-role groups `[['working_electrode'], ['counter_electrode'], ['reference_electrode']]` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `electronic_contact`, `ionic_transport`

**Roles 30**: `anode` · `anode_active_material` · `binder` · `catalyst_layer` · `cathode` · `cathode_active_material` · `co_catalyst` · `conductive_additive` · `counter_electrode` · `current_collector` · `detect_target` · `dopant` · `electrode` · `electrolyte` · `gel_electrolyte` · `interphase_sei` · `ion_transport_layer` · `ionic_liquid` · `liquid_electrolyte` · `metal_substrate` · `passivation_layer` · `polymer_electrolyte` · `reactant` · `redox_electrolyte` · `reference_electrode` · `sensing_layer` · `solid_electrolyte` · `supporting_electrolyte` · `surfactant` · `working_electrode`

**Edges 94**

```
binder                     --constituent_of        --> anode_active_material
binder                     --constituent_of        --> catalyst_layer
binder                     --constituent_of        --> cathode_active_material
binder                     --constituent_of        --> gel_electrolyte  [selector alternative]
binder                     --constituent_of        --> ionic_liquid  [selector alternative]
binder                     --constituent_of        --> liquid_electrolyte  [selector alternative]
binder                     --constituent_of        --> polymer_electrolyte  [selector alternative]
binder                     --constituent_of        --> redox_electrolyte  [selector alternative]
binder                     --constituent_of        --> solid_electrolyte  [selector alternative]
binder                     --constituent_of        --> supporting_electrolyte  [selector alternative]
catalyst_layer             --ionic_transport       --> gel_electrolyte
catalyst_layer             --ionic_transport       --> ionic_liquid
catalyst_layer             --ionic_transport       --> liquid_electrolyte
catalyst_layer             --ionic_transport       --> polymer_electrolyte
catalyst_layer             --ionic_transport       --> redox_electrolyte
catalyst_layer             --ionic_transport       --> supporting_electrolyte
co_catalyst                --constituent_of        --> gel_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> ionic_liquid  [selector alternative]
co_catalyst                --constituent_of        --> liquid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> polymer_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> redox_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> solid_electrolyte  [selector alternative]
co_catalyst                --constituent_of        --> supporting_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> anode_active_material
conductive_additive        --constituent_of        --> catalyst_layer
conductive_additive        --constituent_of        --> cathode_active_material
conductive_additive        --constituent_of        --> gel_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> ionic_liquid  [selector alternative]
conductive_additive        --constituent_of        --> liquid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> polymer_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> redox_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> solid_electrolyte  [selector alternative]
conductive_additive        --constituent_of        --> supporting_electrolyte  [selector alternative]
counter_electrode          --ionic_transport       --> gel_electrolyte
counter_electrode          --ionic_transport       --> ionic_liquid
counter_electrode          --ionic_transport       --> liquid_electrolyte
counter_electrode          --ionic_transport       --> polymer_electrolyte
counter_electrode          --ionic_transport       --> redox_electrolyte
counter_electrode          --ionic_transport       --> supporting_electrolyte
current_collector          --electronic_contact    --> anode_active_material
current_collector          --electronic_contact    --> catalyst_layer
current_collector          --electronic_contact    --> cathode_active_material
current_collector          --electronic_contact    --> counter_electrode
current_collector          --electronic_contact    --> sensing_layer
current_collector          --electronic_contact    --> working_electrode
dopant                     --constituent_of        --> gel_electrolyte  [selector alternative]
dopant                     --constituent_of        --> ionic_liquid  [selector alternative]
dopant                     --constituent_of        --> liquid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> polymer_electrolyte  [selector alternative]
dopant                     --constituent_of        --> redox_electrolyte  [selector alternative]
dopant                     --constituent_of        --> solid_electrolyte  [selector alternative]
dopant                     --constituent_of        --> supporting_electrolyte  [selector alternative]
electrolyte                --constituent_of        --> electrolyte
interphase_sei             --ionic_transport       --> anode  [selector alternative]
interphase_sei             --ionic_transport       --> anode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> cathode  [selector alternative]
interphase_sei             --ionic_transport       --> cathode_active_material  [selector alternative]
interphase_sei             --ionic_transport       --> working_electrode  [selector alternative]
ion_transport_layer        --ionic_transport       --> anode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> catalyst_layer  [selector alternative]
ion_transport_layer        --ionic_transport       --> cathode_active_material  [selector alternative]
ion_transport_layer        --ionic_transport       --> sensing_layer  [selector alternative]
metal_substrate            --electronic_contact    --> passivation_layer  [selector alternative]
reference_electrode        --ionic_transport       --> gel_electrolyte
reference_electrode        --ionic_transport       --> ionic_liquid
reference_electrode        --ionic_transport       --> liquid_electrolyte
reference_electrode        --ionic_transport       --> polymer_electrolyte
reference_electrode        --ionic_transport       --> redox_electrolyte
reference_electrode        --ionic_transport       --> supporting_electrolyte
sensing_layer              --interfacial_charge_transfer--> detect_target
sensing_layer              --ionic_transport       --> gel_electrolyte
sensing_layer              --ionic_transport       --> ionic_liquid
sensing_layer              --ionic_transport       --> liquid_electrolyte
sensing_layer              --ionic_transport       --> polymer_electrolyte
sensing_layer              --ionic_transport       --> redox_electrolyte
sensing_layer              --ionic_transport       --> supporting_electrolyte
surfactant                 --constituent_of        --> gel_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> ionic_liquid  [selector alternative]
surfactant                 --constituent_of        --> liquid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> polymer_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> redox_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> solid_electrolyte  [selector alternative]
surfactant                 --constituent_of        --> supporting_electrolyte  [selector alternative]
working_electrode          --electronic_contact    --> catalyst_layer
working_electrode          --electronic_contact    --> cathode_active_material
working_electrode          --electronic_contact    --> passivation_layer  [selector alternative]
working_electrode          --electronic_contact    --> sensing_layer
working_electrode          --interfacial_charge_transfer--> reactant
working_electrode          --ionic_transport       --> gel_electrolyte
working_electrode          --ionic_transport       --> ionic_liquid
working_electrode          --ionic_transport       --> liquid_electrolyte
working_electrode          --ionic_transport       --> polymer_electrolyte
working_electrode          --ionic_transport       --> redox_electrolyte
working_electrode          --ionic_transport       --> supporting_electrolyte
```

### electromechanical_transducer

#### `capacitive_pressure`

Required coarse roles `['electrode', 'dielectric', 'structural_phase']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `capacitive_coupling`, `field_transduction`, `mechanical_load_transfer`

**Roles 18**: `adsorbate` · `capacitor_dielectric` · `detect_target` · `diaphragm` · `dielectric` · `drain` · `electrode` · `gate` · `pressure` · `sensing_layer` · `source` · `species` · `structural_phase` · `substrate` · `support` · `temperature` · `top_contact` · `working_electrode`

**Edges 17**

```
diaphragm                  --mechanical_load_transfer--> support
diaphragm                  --mechanical_support    --> electrode
drain                      --surface_binding       --> adsorbate  [selector alternative]
drain                      --surface_binding       --> detect_target  [selector alternative]
electrode                  --capacitive_coupling   --> capacitor_dielectric
gate                       --surface_binding       --> adsorbate  [selector alternative]
gate                       --surface_binding       --> detect_target  [selector alternative]
pressure                   --field_transduction    --> diaphragm
sensing_layer              --phase_contact         --> species
source                     --surface_binding       --> adsorbate  [selector alternative]
source                     --surface_binding       --> detect_target  [selector alternative]
substrate                  --mechanical_support    --> electrode
temperature                --operating_condition   --> diaphragm
top_contact                --surface_binding       --> adsorbate  [selector alternative]
top_contact                --surface_binding       --> detect_target  [selector alternative]
working_electrode          --surface_binding       --> adsorbate  [selector alternative]
working_electrode          --surface_binding       --> detect_target  [selector alternative]
```

#### `mems_actuator`

Required coarse roles `['active_layer', 'structural_phase']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `field_transduction`, `mechanical_load_transfer`

**Roles 18**: `active_layer` · `actuating_layer` · `adsorbate` · `condition` · `detect_target` · `drain` · `electrode` · `gate` · `heater_element` · `moving_element` · `process` · `proof_mass` · `source` · `spring_element` · `structural_phase` · `support` · `top_contact` · `working_electrode`

**Edges 19**

```
actuating_layer            --mechanical_load_transfer--> structural_phase
condition                  --field_transduction    --> actuating_layer
drain                      --surface_binding       --> adsorbate  [selector alternative]
drain                      --surface_binding       --> detect_target  [selector alternative]
electrode                  --capacitive_coupling   --> actuating_layer
electrode                  --electronic_contact    --> actuating_layer
gate                       --surface_binding       --> adsorbate  [selector alternative]
gate                       --surface_binding       --> detect_target  [selector alternative]
heater_element             --thermal_transport     --> structural_phase
process                    --process_treatment     --> active_layer
proof_mass                 --mechanical_load_transfer--> spring_element
source                     --surface_binding       --> adsorbate  [selector alternative]
source                     --surface_binding       --> detect_target  [selector alternative]
spring_element             --mechanical_load_transfer--> moving_element
support                    --mechanical_support    --> structural_phase
top_contact                --surface_binding       --> adsorbate  [selector alternative]
top_contact                --surface_binding       --> detect_target  [selector alternative]
working_electrode          --surface_binding       --> adsorbate  [selector alternative]
working_electrode          --surface_binding       --> detect_target  [selector alternative]
```

#### `piezoelectric_actuator`

Required coarse roles `['active_layer', 'structural_phase']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `field_transduction`, `mechanical_load_transfer`

**Roles 15**: `active_layer` · `actuating_layer` · `adsorbate` · `bottom_contact` · `condition` · `detect_target` · `dopant` · `drain` · `electrode` · `gate` · `source` · `structural_phase` · `support` · `top_contact` · `working_electrode`

**Edges 18**

```
actuating_layer            --mechanical_load_transfer--> structural_phase
bottom_contact             --capacitive_coupling   --> actuating_layer
condition                  --field_transduction    --> actuating_layer
dopant                     --constituent_of        --> actuating_layer
drain                      --surface_binding       --> adsorbate  [selector alternative]
drain                      --surface_binding       --> detect_target  [selector alternative]
electrode                  --capacitive_coupling   --> actuating_layer
electrode                  --electronic_contact    --> actuating_layer
gate                       --surface_binding       --> adsorbate  [selector alternative]
gate                       --surface_binding       --> detect_target  [selector alternative]
source                     --surface_binding       --> adsorbate  [selector alternative]
source                     --surface_binding       --> detect_target  [selector alternative]
support                    --mechanical_support    --> structural_phase
top_contact                --capacitive_coupling   --> actuating_layer
top_contact                --surface_binding       --> adsorbate  [selector alternative]
top_contact                --surface_binding       --> detect_target  [selector alternative]
working_electrode          --surface_binding       --> adsorbate  [selector alternative]
working_electrode          --surface_binding       --> detect_target  [selector alternative]
```

#### `piezoelectric_sensor`

Required coarse roles `['active_layer', 'structural_phase']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `field_transduction`, `mechanical_load_transfer`

**Roles 18**: `active_layer` · `adsorbate` · `bottom_contact` · `condition` · `detect_target` · `drain` · `electrode` · `frequency` · `gate` · `proof_mass` · `sensing_layer` · `source` · `species` · `spring_element` · `structural_phase` · `support` · `top_contact` · `working_electrode`

**Edges 21**

```
active_layer               --field_transduction    --> bottom_contact
active_layer               --field_transduction    --> top_contact
active_layer               --mechanical_load_transfer--> structural_phase
condition                  --field_transduction    --> structural_phase
drain                      --surface_binding       --> adsorbate  [selector alternative]
drain                      --surface_binding       --> detect_target  [selector alternative]
electrode                  --capacitive_coupling   --> active_layer
electrode                  --electronic_contact    --> active_layer
frequency                  --field_transduction    --> structural_phase
gate                       --surface_binding       --> adsorbate  [selector alternative]
gate                       --surface_binding       --> detect_target  [selector alternative]
proof_mass                 --mechanical_load_transfer--> spring_element
sensing_layer              --phase_contact         --> species
sensing_layer              --surface_binding       --> species
source                     --surface_binding       --> adsorbate  [selector alternative]
source                     --surface_binding       --> detect_target  [selector alternative]
support                    --mechanical_support    --> structural_phase
top_contact                --surface_binding       --> adsorbate  [selector alternative]
top_contact                --surface_binding       --> detect_target  [selector alternative]
working_electrode          --surface_binding       --> adsorbate  [selector alternative]
working_electrode          --surface_binding       --> detect_target  [selector alternative]
```

#### `qcm`

Required coarse roles `['active_layer', 'structural_phase']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `field_transduction`, `mechanical_load_transfer`

Any-of relation groups: {`phase_contact`, `surface_binding`}

**Roles 21**: `active_layer` · `adsorbate` · `condition` · `detect_target` · `drain` · `electrode` · `frequency` · `gate` · `protective_coating` · `qcm_resonator_body` · `qcm_sensing_film` · `resonator` · `sensing_layer` · `source` · `structural_phase` · `substrate` · `temperature` · `test_medium` · `thermal_path` · `top_contact` · `working_electrode`

**Edges 33**

```
drain                      --surface_binding       --> adsorbate  [selector alternative]
drain                      --surface_binding       --> detect_target  [selector alternative]
frequency                  --field_transduction    --> resonator
gate                       --surface_binding       --> adsorbate  [selector alternative]
gate                       --surface_binding       --> detect_target  [selector alternative]
protective_coating         --phase_contact         --> adsorbate  [selector alternative]
protective_coating         --phase_contact         --> detect_target  [selector alternative]
protective_coating         --phase_contact         --> test_medium  [selector alternative]
protective_coating         --surface_binding       --> adsorbate  [selector alternative]
qcm_sensing_film           --mechanical_load_transfer--> qcm_resonator_body
resonator                  --field_transduction    --> electrode
resonator                  --mechanical_load_transfer--> condition
resonator                  --mechanical_load_transfer--> sensing_layer
resonator                  --phase_contact         --> adsorbate  [selector alternative]
resonator                  --phase_contact         --> detect_target  [selector alternative]
resonator                  --phase_contact         --> test_medium  [selector alternative]
resonator                  --surface_binding       --> adsorbate  [selector alternative]
resonator                  --thermal_transport     --> thermal_path
sensing_layer              --phase_contact         --> adsorbate  [selector alternative]
sensing_layer              --phase_contact         --> detect_target  [selector alternative]
sensing_layer              --phase_contact         --> test_medium  [selector alternative]
sensing_layer              --surface_binding       --> adsorbate  [selector alternative]
source                     --surface_binding       --> adsorbate  [selector alternative]
source                     --surface_binding       --> detect_target  [selector alternative]
substrate                  --mechanical_support    --> resonator
temperature                --operating_condition   --> resonator
top_contact                --phase_contact         --> adsorbate  [selector alternative]
top_contact                --phase_contact         --> detect_target  [selector alternative]
top_contact                --phase_contact         --> test_medium  [selector alternative]
top_contact                --surface_binding       --> adsorbate  [selector alternative]
top_contact                --surface_binding       --> detect_target  [selector alternative]
working_electrode          --surface_binding       --> adsorbate  [selector alternative]
working_electrode          --surface_binding       --> detect_target  [selector alternative]
```

#### `resonator`

Required coarse roles `['active_layer', 'structural_phase']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `field_transduction`, `mechanical_load_transfer`

**Roles 18**: `active_layer` · `adsorbate` · `condition` · `detect_target` · `drain` · `electrode` · `frequency` · `gate` · `resonator` · `sensing_layer` · `source` · `species` · `structural_phase` · `support` · `temperature` · `thermal_path` · `top_contact` · `working_electrode`

**Edges 21**

```
active_layer               --field_transduction    --> active_layer
active_layer               --mechanical_load_transfer--> resonator
condition                  --field_transduction    --> resonator
drain                      --surface_binding       --> adsorbate  [selector alternative]
drain                      --surface_binding       --> detect_target  [selector alternative]
electrode                  --capacitive_coupling   --> resonator
frequency                  --field_transduction    --> resonator
gate                       --surface_binding       --> adsorbate  [selector alternative]
gate                       --surface_binding       --> detect_target  [selector alternative]
resonator                  --field_transduction    --> electrode
sensing_layer              --phase_contact         --> species
sensing_layer              --surface_binding       --> species
source                     --surface_binding       --> adsorbate  [selector alternative]
source                     --surface_binding       --> detect_target  [selector alternative]
support                    --mechanical_support    --> resonator
temperature                --field_transduction    --> resonator
thermal_path               --thermal_transport     --> resonator
top_contact                --surface_binding       --> adsorbate  [selector alternative]
top_contact                --surface_binding       --> detect_target  [selector alternative]
working_electrode          --surface_binding       --> adsorbate  [selector alternative]
working_electrode          --surface_binding       --> detect_target  [selector alternative]
```

#### `saw`

Required coarse roles `['active_layer', 'structural_phase']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `field_transduction`, `mechanical_load_transfer`

**Roles 16**: `active_layer` · `adsorbate` · `detect_target` · `drain` · `electrode` · `frequency` · `gate` · `resonator` · `sensing_layer` · `source` · `species` · `structural_phase` · `substrate` · `support` · `top_contact` · `working_electrode`

**Edges 19**

```
drain                      --surface_binding       --> adsorbate  [selector alternative]
drain                      --surface_binding       --> detect_target  [selector alternative]
electrode                  --capacitive_coupling   --> resonator
electrode                  --electronic_contact    --> resonator
frequency                  --field_transduction    --> resonator
gate                       --surface_binding       --> adsorbate  [selector alternative]
gate                       --surface_binding       --> detect_target  [selector alternative]
resonator                  --field_transduction    --> electrode
resonator                  --mechanical_load_transfer--> sensing_layer
resonator                  --mechanical_load_transfer--> substrate
sensing_layer              --phase_contact         --> species
sensing_layer              --surface_binding       --> species
source                     --surface_binding       --> adsorbate  [selector alternative]
source                     --surface_binding       --> detect_target  [selector alternative]
substrate                  --mechanical_support    --> support
top_contact                --surface_binding       --> adsorbate  [selector alternative]
top_contact                --surface_binding       --> detect_target  [selector alternative]
working_electrode          --surface_binding       --> adsorbate  [selector alternative]
working_electrode          --surface_binding       --> detect_target  [selector alternative]
```

#### `soft_actuator`

Required coarse roles `['active_layer', 'structural_phase']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

**Roles 21**: `active_layer` · `actuating_layer` · `adsorbate` · `biological_medium` · `condition` · `detect_target` · `drain` · `electrode` · `gate` · `guest_species` · `heater_element` · `matrix_phase` · `permeating_species` · `reaction_medium` · `release_medium` · `source` · `structural_phase` · `support` · `test_medium` · `top_contact` · `working_electrode`

**Edges 25**

```
actuating_layer            --ionic_transport       --> guest_species
actuating_layer            --mass_transport        --> biological_medium  [selector alternative]
actuating_layer            --mass_transport        --> detect_target  [selector alternative]
actuating_layer            --mass_transport        --> guest_species  [selector alternative]
actuating_layer            --mass_transport        --> permeating_species  [selector alternative]
actuating_layer            --mass_transport        --> reaction_medium  [selector alternative]
actuating_layer            --mass_transport        --> release_medium  [selector alternative]
actuating_layer            --mass_transport        --> test_medium  [selector alternative]
actuating_layer            --mechanical_load_transfer--> structural_phase
actuating_layer            --phase_contact         --> test_medium
condition                  --field_transduction    --> actuating_layer
drain                      --surface_binding       --> adsorbate  [selector alternative]
drain                      --surface_binding       --> detect_target  [selector alternative]
electrode                  --capacitive_coupling   --> actuating_layer
gate                       --surface_binding       --> adsorbate  [selector alternative]
gate                       --surface_binding       --> detect_target  [selector alternative]
heater_element             --thermal_transport     --> actuating_layer
source                     --surface_binding       --> adsorbate  [selector alternative]
source                     --surface_binding       --> detect_target  [selector alternative]
structural_phase           --constituent_of        --> matrix_phase
support                    --mechanical_support    --> actuating_layer
top_contact                --surface_binding       --> adsorbate  [selector alternative]
top_contact                --surface_binding       --> detect_target  [selector alternative]
working_electrode          --surface_binding       --> adsorbate  [selector alternative]
working_electrode          --surface_binding       --> detect_target  [selector alternative]
```

### field_effect_device

#### `biofet`

Required coarse roles `['electrode', 'active_layer', 'species']` · required fine-role groups `[['channel'], ['detect_target', 'adsorbate'], ['probe', 'receptor', 'aptamer', 'antibody', 'enzyme', 'surface_functionalization']]` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `electronic_contact`, `capacitive_coupling`

Any-of relation groups: {`surface_binding`, `phase_contact`, `interfacial_charge_transfer`}

**Roles 52**: `absorber` · `active_layer` · `adsorbate` · `antibody` · `aptamer` · `atmosphere` · `bias_voltage` · `binding_site` · `biointerface_layer` · `buffer_layer` · `capacitor_dielectric` · `carrier_gas` · `channel` · `chelator` · `co_catalyst` · `concentration` · `corrosive_species` · `defect_site` · `detect_target` · `dopant` · `drain` · `electrode` · `emissive_layer` · `enzyme` · `exposure_duration` · `flexible_substrate` · `flow_rate` · `gate` · `gate_bottom` · `gate_dielectric_bottom` · `gate_dielectric_top` · `gate_top` · `gating_electrolyte` · `host_cavity` · `humidity` · `imprinted_site` · `insulating_layer` · `ligand` · `ph` · `photocatalyst` · `probe` · `process` · `receptor` · `sensing_layer` · `source` · `species` · `substrate` · `surface_functionalization` · `surfactant` · `temperature` · `test_medium` · `tunnel_barrier`

**Edges 220**

```
absorber                   --interfacial_charge_transfer--> channel  [selector alternative]
antibody                   --constituent_of        --> channel
antibody                   --constituent_of        --> gate  [selector alternative]
antibody                   --constituent_of        --> gate_bottom  [selector alternative]
antibody                   --constituent_of        --> gate_dielectric_bottom  [selector alternative]
antibody                   --constituent_of        --> gate_dielectric_top  [selector alternative]
antibody                   --constituent_of        --> gate_top  [selector alternative]
antibody                   --constituent_of        --> surface_functionalization
antibody                   --constituent_of        --> tunnel_barrier  [selector alternative]
antibody                   --interfacial_charge_transfer--> detect_target
antibody                   --phase_contact         --> detect_target
antibody                   --surface_binding       --> detect_target
aptamer                    --constituent_of        --> channel
aptamer                    --constituent_of        --> gate  [selector alternative]
aptamer                    --constituent_of        --> gate_bottom  [selector alternative]
aptamer                    --constituent_of        --> gate_dielectric_bottom  [selector alternative]
aptamer                    --constituent_of        --> gate_dielectric_top  [selector alternative]
aptamer                    --constituent_of        --> gate_top  [selector alternative]
aptamer                    --constituent_of        --> probe
aptamer                    --constituent_of        --> surface_functionalization
aptamer                    --constituent_of        --> tunnel_barrier  [selector alternative]
aptamer                    --interfacial_charge_transfer--> detect_target
aptamer                    --phase_contact         --> detect_target
aptamer                    --surface_binding       --> detect_target
bias_voltage               --operating_condition   --> drain
bias_voltage               --operating_condition   --> gate
bias_voltage               --operating_condition   --> gate_bottom
bias_voltage               --operating_condition   --> gate_top
bias_voltage               --operating_condition   --> source
binding_site               --constituent_of        --> channel
binding_site               --constituent_of        --> gate  [selector alternative]
binding_site               --constituent_of        --> gate_bottom  [selector alternative]
binding_site               --constituent_of        --> gate_dielectric_bottom  [selector alternative]
binding_site               --constituent_of        --> gate_dielectric_top  [selector alternative]
binding_site               --constituent_of        --> gate_top  [selector alternative]
binding_site               --constituent_of        --> surface_functionalization
binding_site               --constituent_of        --> tunnel_barrier  [selector alternative]
binding_site               --interfacial_charge_transfer--> detect_target
binding_site               --phase_contact         --> detect_target
binding_site               --surface_binding       --> detect_target
biointerface_layer         --constituent_of        --> channel
biointerface_layer         --constituent_of        --> gate  [selector alternative]
biointerface_layer         --constituent_of        --> gate_bottom  [selector alternative]
biointerface_layer         --constituent_of        --> gate_dielectric_bottom  [selector alternative]
biointerface_layer         --constituent_of        --> gate_dielectric_top  [selector alternative]
biointerface_layer         --constituent_of        --> gate_top  [selector alternative]
biointerface_layer         --constituent_of        --> surface_functionalization
biointerface_layer         --constituent_of        --> tunnel_barrier  [selector alternative]
biointerface_layer         --interfacial_charge_transfer--> detect_target
biointerface_layer         --phase_contact         --> detect_target
biointerface_layer         --surface_binding       --> detect_target
buffer_layer               --electronic_contact    --> channel
capacitor_dielectric       --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> insulating_layer  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> tunnel_barrier  [selector alternative]
channel                    --capacitive_coupling   --> gate_dielectric_bottom
channel                    --capacitive_coupling   --> gate_dielectric_top
channel                    --capacitive_coupling   --> gating_electrolyte
channel                    --surface_binding       --> detect_target
chelator                   --constituent_of        --> channel
chelator                   --constituent_of        --> gate  [selector alternative]
chelator                   --constituent_of        --> gate_bottom  [selector alternative]
chelator                   --constituent_of        --> gate_dielectric_bottom  [selector alternative]
chelator                   --constituent_of        --> gate_dielectric_top  [selector alternative]
chelator                   --constituent_of        --> gate_top  [selector alternative]
chelator                   --constituent_of        --> surface_functionalization
chelator                   --constituent_of        --> tunnel_barrier  [selector alternative]
chelator                   --interfacial_charge_transfer--> detect_target
chelator                   --phase_contact         --> detect_target
chelator                   --surface_binding       --> detect_target
co_catalyst                --constituent_of        --> channel
concentration              --operating_condition   --> detect_target
defect_site                --constituent_of        --> channel
dopant                     --constituent_of        --> channel
drain                      --electronic_contact    --> channel
drain                      --space_charge_junction --> channel
emissive_layer             --interfacial_charge_transfer--> channel  [selector alternative]
enzyme                     --constituent_of        --> channel
enzyme                     --constituent_of        --> gate  [selector alternative]
enzyme                     --constituent_of        --> gate_bottom  [selector alternative]
enzyme                     --constituent_of        --> gate_dielectric_bottom  [selector alternative]
enzyme                     --constituent_of        --> gate_dielectric_top  [selector alternative]
enzyme                     --constituent_of        --> gate_top  [selector alternative]
enzyme                     --constituent_of        --> surface_functionalization
enzyme                     --constituent_of        --> tunnel_barrier  [selector alternative]
enzyme                     --interfacial_charge_transfer--> detect_target
enzyme                     --phase_contact         --> detect_target
enzyme                     --surface_binding       --> detect_target
exposure_duration          --operating_condition   --> detect_target
flexible_substrate         --mechanical_support    --> channel
flow_rate                  --operating_condition   --> carrier_gas
flow_rate                  --operating_condition   --> test_medium
gate                       --capacitive_coupling   --> channel
gate                       --capacitive_coupling   --> gate_dielectric_top
gate                       --capacitive_coupling   --> gating_electrolyte
gate                       --electronic_contact    --> gate
gate                       --ionic_transport       --> gating_electrolyte
gate_bottom                --capacitive_coupling   --> channel
gate_bottom                --capacitive_coupling   --> gate_dielectric_bottom
gate_bottom                --capacitive_coupling   --> gating_electrolyte
gate_bottom                --ionic_transport       --> gating_electrolyte
gate_dielectric_bottom     --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> insulating_layer  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> tunnel_barrier  [selector alternative]
gate_dielectric_bottom     --surface_binding       --> adsorbate  [selector alternative]
gate_dielectric_bottom     --surface_binding       --> corrosive_species  [selector alternative]
gate_dielectric_bottom     --surface_binding       --> detect_target  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> insulating_layer  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> tunnel_barrier  [selector alternative]
gate_dielectric_top        --surface_binding       --> adsorbate  [selector alternative]
gate_dielectric_top        --surface_binding       --> corrosive_species  [selector alternative]
gate_dielectric_top        --surface_binding       --> detect_target  [selector alternative]
gate_top                   --capacitive_coupling   --> channel
gate_top                   --capacitive_coupling   --> gate_dielectric_top
gate_top                   --capacitive_coupling   --> gating_electrolyte
gate_top                   --ionic_transport       --> gating_electrolyte
gating_electrolyte         --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
gating_electrolyte         --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
host_cavity                --constituent_of        --> channel
host_cavity                --constituent_of        --> gate  [selector alternative]
host_cavity                --constituent_of        --> gate_bottom  [selector alternative]
host_cavity                --constituent_of        --> gate_dielectric_bottom  [selector alternative]
host_cavity                --constituent_of        --> gate_dielectric_top  [selector alternative]
host_cavity                --constituent_of        --> gate_top  [selector alternative]
host_cavity                --constituent_of        --> surface_functionalization
host_cavity                --constituent_of        --> tunnel_barrier  [selector alternative]
host_cavity                --interfacial_charge_transfer--> detect_target
host_cavity                --phase_contact         --> detect_target
host_cavity                --surface_binding       --> detect_target
humidity                   --operating_condition   --> atmosphere
imprinted_site             --constituent_of        --> channel
imprinted_site             --constituent_of        --> gate  [selector alternative]
imprinted_site             --constituent_of        --> gate_bottom  [selector alternative]
imprinted_site             --constituent_of        --> gate_dielectric_bottom  [selector alternative]
imprinted_site             --constituent_of        --> gate_dielectric_top  [selector alternative]
imprinted_site             --constituent_of        --> gate_top  [selector alternative]
imprinted_site             --constituent_of        --> surface_functionalization
imprinted_site             --constituent_of        --> tunnel_barrier  [selector alternative]
imprinted_site             --interfacial_charge_transfer--> detect_target
imprinted_site             --phase_contact         --> detect_target
imprinted_site             --surface_binding       --> detect_target
insulating_layer           --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
insulating_layer           --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
insulating_layer           --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
insulating_layer           --capacitive_coupling   --> insulating_layer  [selector alternative]
insulating_layer           --capacitive_coupling   --> tunnel_barrier  [selector alternative]
ligand                     --constituent_of        --> channel
ligand                     --constituent_of        --> gate  [selector alternative]
ligand                     --constituent_of        --> gate_bottom  [selector alternative]
ligand                     --constituent_of        --> gate_dielectric_bottom  [selector alternative]
ligand                     --constituent_of        --> gate_dielectric_top  [selector alternative]
ligand                     --constituent_of        --> gate_top  [selector alternative]
ligand                     --constituent_of        --> surface_functionalization
ligand                     --constituent_of        --> tunnel_barrier  [selector alternative]
ligand                     --interfacial_charge_transfer--> detect_target
ligand                     --phase_contact         --> detect_target
ligand                     --surface_binding       --> detect_target
ph                         --operating_condition   --> gating_electrolyte
ph                         --operating_condition   --> test_medium
photocatalyst              --interfacial_charge_transfer--> channel  [selector alternative]
probe                      --constituent_of        --> channel
probe                      --constituent_of        --> gate  [selector alternative]
probe                      --constituent_of        --> gate_bottom  [selector alternative]
probe                      --constituent_of        --> gate_dielectric_bottom  [selector alternative]
probe                      --constituent_of        --> gate_dielectric_top  [selector alternative]
probe                      --constituent_of        --> gate_top  [selector alternative]
probe                      --constituent_of        --> surface_functionalization
probe                      --constituent_of        --> tunnel_barrier  [selector alternative]
probe                      --interfacial_charge_transfer--> detect_target
probe                      --phase_contact         --> detect_target
probe                      --surface_binding       --> detect_target
process                    --process_treatment     --> channel
receptor                   --constituent_of        --> channel
receptor                   --constituent_of        --> gate  [selector alternative]
receptor                   --constituent_of        --> gate_bottom  [selector alternative]
receptor                   --constituent_of        --> gate_dielectric_bottom  [selector alternative]
receptor                   --constituent_of        --> gate_dielectric_top  [selector alternative]
receptor                   --constituent_of        --> gate_top  [selector alternative]
receptor                   --constituent_of        --> surface_functionalization
receptor                   --constituent_of        --> tunnel_barrier  [selector alternative]
receptor                   --interfacial_charge_transfer--> detect_target
receptor                   --phase_contact         --> detect_target
receptor                   --surface_binding       --> detect_target
sensing_layer              --constituent_of        --> channel
sensing_layer              --interfacial_charge_transfer--> channel  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> detect_target
sensing_layer              --phase_contact         --> detect_target
sensing_layer              --space_charge_junction --> channel
sensing_layer              --surface_binding       --> detect_target
source                     --electronic_contact    --> channel
source                     --space_charge_junction --> channel
substrate                  --mechanical_support    --> buffer_layer
substrate                  --mechanical_support    --> channel
substrate                  --mechanical_support    --> gate_bottom
substrate                  --mechanical_support    --> gate_dielectric_bottom
substrate                  --mechanical_support    --> surface_functionalization
surface_functionalization  --constituent_of        --> channel
surface_functionalization  --constituent_of        --> gate  [selector alternative]
surface_functionalization  --constituent_of        --> gate_bottom  [selector alternative]
surface_functionalization  --constituent_of        --> gate_dielectric_bottom  [selector alternative]
surface_functionalization  --constituent_of        --> gate_dielectric_top  [selector alternative]
surface_functionalization  --constituent_of        --> gate_top  [selector alternative]
surface_functionalization  --constituent_of        --> tunnel_barrier  [selector alternative]
surface_functionalization  --interfacial_charge_transfer--> detect_target
surface_functionalization  --phase_contact         --> detect_target
surface_functionalization  --surface_binding       --> detect_target
surfactant                 --constituent_of        --> channel
temperature                --operating_condition   --> channel
tunnel_barrier             --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> insulating_layer  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> tunnel_barrier  [selector alternative]
```

#### `dual_gate`

Required coarse roles `['electrode', 'active_layer']` · required fine-role groups `[['channel'], ['gate_top'], ['gate_bottom']]` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `electronic_contact`, `capacitive_coupling`

**Roles 38**: `absorber` · `active_layer` · `atmosphere` · `bias_voltage` · `buffer_layer` · `capacitor_dielectric` · `carrier_gas` · `channel` · `co_catalyst` · `concentration` · `defect_site` · `detect_target` · `dopant` · `drain` · `electrode` · `emissive_layer` · `exposure_duration` · `flexible_substrate` · `flow_rate` · `gate` · `gate_bottom` · `gate_dielectric_bottom` · `gate_dielectric_top` · `gate_top` · `gating_electrolyte` · `humidity` · `insulating_layer` · `ph` · `photocatalyst` · `process` · `sensing_layer` · `source` · `substrate` · `surface_functionalization` · `surfactant` · `temperature` · `test_medium` · `tunnel_barrier`

**Edges 72**

```
absorber                   --interfacial_charge_transfer--> channel  [selector alternative]
bias_voltage               --operating_condition   --> drain
bias_voltage               --operating_condition   --> gate
bias_voltage               --operating_condition   --> gate_bottom
bias_voltage               --operating_condition   --> gate_top
bias_voltage               --operating_condition   --> source
buffer_layer               --electronic_contact    --> channel
capacitor_dielectric       --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> insulating_layer  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> tunnel_barrier  [selector alternative]
channel                    --capacitive_coupling   --> gate_dielectric_bottom
channel                    --capacitive_coupling   --> gate_dielectric_top
channel                    --interfacial_charge_transfer--> detect_target
channel                    --phase_contact         --> detect_target
channel                    --surface_binding       --> detect_target
co_catalyst                --constituent_of        --> channel
concentration              --operating_condition   --> detect_target
defect_site                --constituent_of        --> channel
dopant                     --constituent_of        --> channel
drain                      --electronic_contact    --> channel
drain                      --space_charge_junction --> channel
emissive_layer             --interfacial_charge_transfer--> channel  [selector alternative]
exposure_duration          --operating_condition   --> detect_target
flexible_substrate         --mechanical_support    --> channel
flow_rate                  --operating_condition   --> carrier_gas
flow_rate                  --operating_condition   --> test_medium
gate_bottom                --capacitive_coupling   --> channel
gate_bottom                --capacitive_coupling   --> gate_dielectric_bottom
gate_dielectric_bottom     --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> insulating_layer  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> tunnel_barrier  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> insulating_layer  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> tunnel_barrier  [selector alternative]
gate_top                   --capacitive_coupling   --> channel
gate_top                   --capacitive_coupling   --> gate_dielectric_top
humidity                   --operating_condition   --> atmosphere
insulating_layer           --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
insulating_layer           --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
insulating_layer           --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
insulating_layer           --capacitive_coupling   --> insulating_layer  [selector alternative]
insulating_layer           --capacitive_coupling   --> tunnel_barrier  [selector alternative]
ph                         --operating_condition   --> gating_electrolyte
ph                         --operating_condition   --> test_medium
photocatalyst              --interfacial_charge_transfer--> channel  [selector alternative]
process                    --process_treatment     --> channel
sensing_layer              --constituent_of        --> channel
sensing_layer              --interfacial_charge_transfer--> channel  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> detect_target
sensing_layer              --phase_contact         --> detect_target
sensing_layer              --space_charge_junction --> channel
sensing_layer              --surface_binding       --> detect_target
source                     --electronic_contact    --> channel
source                     --space_charge_junction --> channel
substrate                  --mechanical_support    --> buffer_layer
substrate                  --mechanical_support    --> channel
substrate                  --mechanical_support    --> gate_bottom
substrate                  --mechanical_support    --> gate_dielectric_bottom
surface_functionalization  --constituent_of        --> channel
surfactant                 --constituent_of        --> channel
temperature                --operating_condition   --> channel
tunnel_barrier             --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> insulating_layer  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> tunnel_barrier  [selector alternative]
```

#### `floating_gate`

Required coarse roles `['electrode', 'active_layer', 'dielectric']` · required fine-role groups `[['channel'], ['floating_gate'], ['gate', 'gate_top', 'gate_bottom']]` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `electronic_contact`, `capacitive_coupling`

**Roles 40**: `absorber` · `active_layer` · `atmosphere` · `bias_voltage` · `buffer_layer` · `capacitor_dielectric` · `carrier_gas` · `channel` · `co_catalyst` · `concentration` · `defect_site` · `detect_target` · `dielectric` · `dopant` · `drain` · `electrode` · `emissive_layer` · `exposure_duration` · `flexible_substrate` · `floating_gate` · `flow_rate` · `gate` · `gate_bottom` · `gate_dielectric_bottom` · `gate_dielectric_top` · `gate_top` · `gating_electrolyte` · `humidity` · `insulating_layer` · `ph` · `photocatalyst` · `process` · `sensing_layer` · `source` · `substrate` · `surface_functionalization` · `surfactant` · `temperature` · `test_medium` · `tunnel_barrier`

**Edges 67**

```
absorber                   --interfacial_charge_transfer--> channel  [selector alternative]
bias_voltage               --operating_condition   --> drain
bias_voltage               --operating_condition   --> gate
bias_voltage               --operating_condition   --> gate_bottom
bias_voltage               --operating_condition   --> gate_top
bias_voltage               --operating_condition   --> source
buffer_layer               --electronic_contact    --> channel
capacitor_dielectric       --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> insulating_layer  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> tunnel_barrier  [selector alternative]
channel                    --capacitive_coupling   --> tunnel_barrier
co_catalyst                --constituent_of        --> channel
concentration              --operating_condition   --> detect_target
defect_site                --constituent_of        --> channel
dopant                     --constituent_of        --> channel
drain                      --electronic_contact    --> channel
drain                      --space_charge_junction --> channel
emissive_layer             --interfacial_charge_transfer--> channel  [selector alternative]
exposure_duration          --operating_condition   --> detect_target
flexible_substrate         --mechanical_support    --> channel
floating_gate              --capacitive_coupling   --> channel
floating_gate              --capacitive_coupling   --> gate_dielectric_bottom
floating_gate              --capacitive_coupling   --> gate_dielectric_top
floating_gate              --capacitive_coupling   --> tunnel_barrier
floating_gate              --interfacial_charge_transfer--> channel
flow_rate                  --operating_condition   --> carrier_gas
flow_rate                  --operating_condition   --> test_medium
gate                       --capacitive_coupling   --> gate_dielectric_top
gate_bottom                --capacitive_coupling   --> gate_dielectric_bottom
gate_dielectric_bottom     --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> insulating_layer  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> tunnel_barrier  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> insulating_layer  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> tunnel_barrier  [selector alternative]
gate_top                   --capacitive_coupling   --> gate_dielectric_top
humidity                   --operating_condition   --> atmosphere
insulating_layer           --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
insulating_layer           --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
insulating_layer           --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
insulating_layer           --capacitive_coupling   --> insulating_layer  [selector alternative]
insulating_layer           --capacitive_coupling   --> tunnel_barrier  [selector alternative]
ph                         --operating_condition   --> gating_electrolyte
ph                         --operating_condition   --> test_medium
photocatalyst              --interfacial_charge_transfer--> channel  [selector alternative]
process                    --process_treatment     --> channel
sensing_layer              --interfacial_charge_transfer--> channel  [selector alternative]
source                     --electronic_contact    --> channel
source                     --space_charge_junction --> channel
substrate                  --mechanical_support    --> buffer_layer
substrate                  --mechanical_support    --> channel
substrate                  --mechanical_support    --> gate_bottom
substrate                  --mechanical_support    --> gate_dielectric_bottom
surface_functionalization  --constituent_of        --> channel
surfactant                 --constituent_of        --> channel
temperature                --operating_condition   --> channel
tunnel_barrier             --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> insulating_layer  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> tunnel_barrier  [selector alternative]
```

#### `phototransistor`

Required coarse roles `['electrode', 'active_layer']` · required fine-role groups `[['channel'], ['illumination']]` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `electronic_contact`, `capacitive_coupling`, `optical_excitation`

**Roles 39**: `absorber` · `active_layer` · `atmosphere` · `bias_voltage` · `buffer_layer` · `capacitor_dielectric` · `carrier_gas` · `channel` · `co_catalyst` · `concentration` · `defect_site` · `detect_target` · `dopant` · `drain` · `electrode` · `emissive_layer` · `exposure_duration` · `flexible_substrate` · `flow_rate` · `gate` · `gate_bottom` · `gate_dielectric_bottom` · `gate_dielectric_top` · `gate_top` · `gating_electrolyte` · `humidity` · `illumination` · `insulating_layer` · `ph` · `photocatalyst` · `process` · `sensing_layer` · `source` · `substrate` · `surface_functionalization` · `surfactant` · `temperature` · `test_medium` · `tunnel_barrier`

**Edges 78**

```
absorber                   --capacitive_coupling   --> gate_dielectric_bottom
absorber                   --capacitive_coupling   --> gate_dielectric_top
absorber                   --constituent_of        --> absorber
absorber                   --energy_transfer       --> channel
absorber                   --interfacial_charge_transfer--> channel  [selector alternative]
absorber                   --space_charge_junction --> channel
bias_voltage               --operating_condition   --> drain
bias_voltage               --operating_condition   --> gate
bias_voltage               --operating_condition   --> gate_bottom
bias_voltage               --operating_condition   --> gate_top
bias_voltage               --operating_condition   --> source
buffer_layer               --electronic_contact    --> channel
capacitor_dielectric       --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> insulating_layer  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> tunnel_barrier  [selector alternative]
channel                    --capacitive_coupling   --> gate_dielectric_bottom
channel                    --capacitive_coupling   --> gate_dielectric_top
co_catalyst                --constituent_of        --> channel
concentration              --operating_condition   --> detect_target
defect_site                --constituent_of        --> channel
dopant                     --constituent_of        --> channel
drain                      --electronic_contact    --> channel
drain                      --space_charge_junction --> channel
emissive_layer             --interfacial_charge_transfer--> channel  [selector alternative]
exposure_duration          --operating_condition   --> detect_target
flexible_substrate         --mechanical_support    --> channel
flow_rate                  --operating_condition   --> carrier_gas
flow_rate                  --operating_condition   --> test_medium
gate                       --capacitive_coupling   --> channel
gate                       --capacitive_coupling   --> gate_dielectric_top
gate_bottom                --capacitive_coupling   --> channel
gate_bottom                --capacitive_coupling   --> gate_dielectric_bottom
gate_dielectric_bottom     --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> insulating_layer  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> tunnel_barrier  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> insulating_layer  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> tunnel_barrier  [selector alternative]
gate_top                   --capacitive_coupling   --> channel
gate_top                   --capacitive_coupling   --> gate_dielectric_top
humidity                   --operating_condition   --> atmosphere
illumination               --optical_excitation    --> absorber
illumination               --optical_excitation    --> channel
insulating_layer           --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
insulating_layer           --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
insulating_layer           --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
insulating_layer           --capacitive_coupling   --> insulating_layer  [selector alternative]
insulating_layer           --capacitive_coupling   --> tunnel_barrier  [selector alternative]
ph                         --operating_condition   --> gating_electrolyte
ph                         --operating_condition   --> test_medium
photocatalyst              --interfacial_charge_transfer--> channel  [selector alternative]
process                    --process_treatment     --> channel
sensing_layer              --constituent_of        --> channel
sensing_layer              --interfacial_charge_transfer--> channel  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> detect_target
sensing_layer              --phase_contact         --> detect_target
sensing_layer              --space_charge_junction --> channel
sensing_layer              --surface_binding       --> detect_target
source                     --electronic_contact    --> channel
source                     --space_charge_junction --> channel
substrate                  --mechanical_support    --> buffer_layer
substrate                  --mechanical_support    --> channel
substrate                  --mechanical_support    --> gate_bottom
substrate                  --mechanical_support    --> gate_dielectric_bottom
surface_functionalization  --constituent_of        --> channel
surfactant                 --constituent_of        --> channel
temperature                --operating_condition   --> channel
tunnel_barrier             --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> insulating_layer  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> tunnel_barrier  [selector alternative]
```

#### `remote_electrolyte_gated`

Required coarse roles `['electrode', 'active_layer', 'electrolyte']` · required fine-role groups `[['channel'], ['gate', 'gate_top', 'gate_bottom'], ['gating_electrolyte']]` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `electronic_contact`, `capacitive_coupling`

Any-of relation groups: {`ionic_transport`, `phase_contact`}

**Roles 41**: `absorber` · `active_layer` · `adsorbate` · `atmosphere` · `bias_voltage` · `buffer_layer` · `capacitor_dielectric` · `carrier_gas` · `channel` · `co_catalyst` · `concentration` · `corrosive_species` · `defect_site` · `detect_target` · `dopant` · `drain` · `electrode` · `electrolyte` · `emissive_layer` · `exposure_duration` · `flexible_substrate` · `flow_rate` · `gate` · `gate_bottom` · `gate_dielectric_bottom` · `gate_dielectric_top` · `gate_top` · `gating_electrolyte` · `humidity` · `insulating_layer` · `ph` · `photocatalyst` · `process` · `sensing_layer` · `source` · `substrate` · `surface_functionalization` · `surfactant` · `temperature` · `test_medium` · `tunnel_barrier`

**Edges 92**

```
absorber                   --interfacial_charge_transfer--> channel  [selector alternative]
bias_voltage               --operating_condition   --> drain
bias_voltage               --operating_condition   --> gate
bias_voltage               --operating_condition   --> gate_bottom
bias_voltage               --operating_condition   --> gate_top
bias_voltage               --operating_condition   --> source
buffer_layer               --electronic_contact    --> channel
capacitor_dielectric       --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> insulating_layer  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> tunnel_barrier  [selector alternative]
channel                    --capacitive_coupling   --> gate_dielectric_bottom
channel                    --capacitive_coupling   --> gate_dielectric_top
channel                    --capacitive_coupling   --> gating_electrolyte
channel                    --interfacial_charge_transfer--> detect_target
channel                    --ionic_transport       --> gating_electrolyte
channel                    --phase_contact         --> detect_target
channel                    --phase_contact         --> test_medium
channel                    --surface_binding       --> detect_target
co_catalyst                --constituent_of        --> channel
concentration              --operating_condition   --> detect_target
defect_site                --constituent_of        --> channel
dopant                     --constituent_of        --> channel
drain                      --electronic_contact    --> channel
drain                      --space_charge_junction --> channel
emissive_layer             --interfacial_charge_transfer--> channel  [selector alternative]
exposure_duration          --operating_condition   --> detect_target
flexible_substrate         --mechanical_support    --> channel
flow_rate                  --operating_condition   --> carrier_gas
flow_rate                  --operating_condition   --> test_medium
gate                       --capacitive_coupling   --> channel
gate                       --capacitive_coupling   --> gate_dielectric_top
gate                       --capacitive_coupling   --> gating_electrolyte
gate                       --electronic_contact    --> gate
gate                       --ionic_transport       --> gating_electrolyte
gate_bottom                --capacitive_coupling   --> channel
gate_bottom                --capacitive_coupling   --> gate_dielectric_bottom
gate_bottom                --capacitive_coupling   --> gating_electrolyte
gate_bottom                --ionic_transport       --> gating_electrolyte
gate_dielectric_bottom     --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> insulating_layer  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> tunnel_barrier  [selector alternative]
gate_dielectric_bottom     --surface_binding       --> adsorbate  [selector alternative]
gate_dielectric_bottom     --surface_binding       --> corrosive_species  [selector alternative]
gate_dielectric_bottom     --surface_binding       --> detect_target  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> insulating_layer  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> tunnel_barrier  [selector alternative]
gate_dielectric_top        --surface_binding       --> adsorbate  [selector alternative]
gate_dielectric_top        --surface_binding       --> corrosive_species  [selector alternative]
gate_dielectric_top        --surface_binding       --> detect_target  [selector alternative]
gate_top                   --capacitive_coupling   --> channel
gate_top                   --capacitive_coupling   --> gate_dielectric_top
gate_top                   --capacitive_coupling   --> gating_electrolyte
gate_top                   --ionic_transport       --> gating_electrolyte
gating_electrolyte         --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
gating_electrolyte         --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
humidity                   --operating_condition   --> atmosphere
insulating_layer           --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
insulating_layer           --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
insulating_layer           --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
insulating_layer           --capacitive_coupling   --> insulating_layer  [selector alternative]
insulating_layer           --capacitive_coupling   --> tunnel_barrier  [selector alternative]
ph                         --operating_condition   --> gating_electrolyte
ph                         --operating_condition   --> test_medium
photocatalyst              --interfacial_charge_transfer--> channel  [selector alternative]
process                    --process_treatment     --> channel
sensing_layer              --constituent_of        --> channel
sensing_layer              --interfacial_charge_transfer--> channel  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> detect_target
sensing_layer              --phase_contact         --> detect_target
sensing_layer              --space_charge_junction --> channel
sensing_layer              --surface_binding       --> detect_target
source                     --electronic_contact    --> channel
source                     --space_charge_junction --> channel
substrate                  --mechanical_support    --> buffer_layer
substrate                  --mechanical_support    --> channel
substrate                  --mechanical_support    --> gate_bottom
substrate                  --mechanical_support    --> gate_dielectric_bottom
surface_functionalization  --constituent_of        --> channel
surfactant                 --constituent_of        --> channel
temperature                --operating_condition   --> channel
tunnel_barrier             --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> insulating_layer  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> tunnel_barrier  [selector alternative]
```

#### `standard`

Required coarse roles `['electrode', 'active_layer']` · required fine-role groups `[['source'], ['drain'], ['channel'], ['gate', 'gate_top', 'gate_bottom']]` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `electronic_contact`, `capacitive_coupling`

**Roles 39**: `absorber` · `active_layer` · `atmosphere` · `bias_voltage` · `buffer_layer` · `capacitor_dielectric` · `carrier_gas` · `channel` · `co_catalyst` · `concentration` · `defect_site` · `detect_target` · `dopant` · `drain` · `electrode` · `emissive_layer` · `exposure_duration` · `flexible_substrate` · `flow_rate` · `gate` · `gate_bottom` · `gate_dielectric_bottom` · `gate_dielectric_top` · `gate_top` · `gating_electrolyte` · `humidity` · `insulating_layer` · `ph` · `photocatalyst` · `process` · `semiconductor_barrier` · `sensing_layer` · `source` · `substrate` · `surface_functionalization` · `surfactant` · `temperature` · `test_medium` · `tunnel_barrier`

**Edges 79**

```
absorber                   --interfacial_charge_transfer--> channel  [selector alternative]
bias_voltage               --operating_condition   --> drain
bias_voltage               --operating_condition   --> gate
bias_voltage               --operating_condition   --> gate_bottom
bias_voltage               --operating_condition   --> gate_top
bias_voltage               --operating_condition   --> source
buffer_layer               --electronic_contact    --> channel
capacitor_dielectric       --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> insulating_layer  [selector alternative]
capacitor_dielectric       --capacitive_coupling   --> tunnel_barrier  [selector alternative]
channel                    --capacitive_coupling   --> gate_dielectric_bottom
channel                    --capacitive_coupling   --> gate_dielectric_top
channel                    --interfacial_charge_transfer--> detect_target
channel                    --phase_contact         --> detect_target
channel                    --surface_binding       --> detect_target
co_catalyst                --constituent_of        --> channel
concentration              --operating_condition   --> detect_target
defect_site                --constituent_of        --> channel
dopant                     --constituent_of        --> channel
drain                      --electronic_contact    --> channel
drain                      --space_charge_junction --> channel
emissive_layer             --interfacial_charge_transfer--> channel  [selector alternative]
exposure_duration          --operating_condition   --> detect_target
flexible_substrate         --mechanical_support    --> channel
flow_rate                  --operating_condition   --> carrier_gas
flow_rate                  --operating_condition   --> test_medium
gate                       --capacitive_coupling   --> channel
gate                       --capacitive_coupling   --> gate_dielectric_top
gate                       --space_charge_junction --> channel
gate                       --space_charge_junction --> semiconductor_barrier
gate_bottom                --capacitive_coupling   --> channel
gate_bottom                --capacitive_coupling   --> gate_dielectric_bottom
gate_dielectric_bottom     --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> insulating_layer  [selector alternative]
gate_dielectric_bottom     --capacitive_coupling   --> tunnel_barrier  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> insulating_layer  [selector alternative]
gate_dielectric_top        --capacitive_coupling   --> semiconductor_barrier
gate_dielectric_top        --capacitive_coupling   --> tunnel_barrier  [selector alternative]
gate_top                   --capacitive_coupling   --> channel
gate_top                   --capacitive_coupling   --> gate_dielectric_top
gate_top                   --space_charge_junction --> channel
humidity                   --operating_condition   --> atmosphere
insulating_layer           --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
insulating_layer           --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
insulating_layer           --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
insulating_layer           --capacitive_coupling   --> insulating_layer  [selector alternative]
insulating_layer           --capacitive_coupling   --> tunnel_barrier  [selector alternative]
ph                         --operating_condition   --> gating_electrolyte
ph                         --operating_condition   --> test_medium
photocatalyst              --interfacial_charge_transfer--> channel  [selector alternative]
process                    --process_treatment     --> channel
semiconductor_barrier      --space_charge_junction --> channel
sensing_layer              --constituent_of        --> channel
sensing_layer              --interfacial_charge_transfer--> channel  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> detect_target
sensing_layer              --phase_contact         --> detect_target
sensing_layer              --space_charge_junction --> channel
sensing_layer              --surface_binding       --> detect_target
source                     --electronic_contact    --> channel
source                     --space_charge_junction --> channel
substrate                  --mechanical_support    --> buffer_layer
substrate                  --mechanical_support    --> channel
substrate                  --mechanical_support    --> gate_bottom
substrate                  --mechanical_support    --> gate_dielectric_bottom
surface_functionalization  --constituent_of        --> channel
surfactant                 --constituent_of        --> channel
temperature                --operating_condition   --> channel
tunnel_barrier             --capacitive_coupling   --> capacitor_dielectric  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> gate_dielectric_bottom  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> gate_dielectric_top  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> insulating_layer  [selector alternative]
tunnel_barrier             --capacitive_coupling   --> tunnel_barrier  [selector alternative]
```

### interfacial_functional_surface

#### `adsorptive_surface`

Required coarse roles `['support', 'recognition_interface', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `mechanical_support`, `surface_binding`

**Roles 30**: `adsorbate` · `adsorbent_phase` · `binder` · `binding_site` · `biological_medium` · `chelator` · `contaminant` · `crosslinker` · `defect_site` · `dopant` · `filler_phase` · `flexible_substrate` · `guest_species` · `host_cavity` · `implant_substrate` · `imprinted_site` · `interfacial_layer` · `ligand` · `matrix_phase` · `package_substrate` · `protective_coating` · `receptor` · `recognition_interface` · `species` · `structural_scaffold` · `substrate` · `support` · `surface_functionalization` · `surfactant` · `test_medium`

**Edges 415**

```
adsorbent_phase            --ionic_transport       --> adsorbate
adsorbent_phase            --ionic_transport       --> contaminant
adsorbent_phase            --mass_transport        --> adsorbate
adsorbent_phase            --mass_transport        --> biological_medium
adsorbent_phase            --mass_transport        --> contaminant
adsorbent_phase            --mass_transport        --> guest_species
adsorbent_phase            --mass_transport        --> test_medium
adsorbent_phase            --mechanical_load_transfer--> flexible_substrate
adsorbent_phase            --mechanical_load_transfer--> implant_substrate
adsorbent_phase            --mechanical_load_transfer--> interfacial_layer
adsorbent_phase            --mechanical_load_transfer--> matrix_phase
adsorbent_phase            --mechanical_load_transfer--> package_substrate
adsorbent_phase            --mechanical_load_transfer--> protective_coating
adsorbent_phase            --mechanical_load_transfer--> structural_scaffold
adsorbent_phase            --mechanical_load_transfer--> substrate
adsorbent_phase            --mechanical_support    --> binding_site
adsorbent_phase            --mechanical_support    --> chelator
adsorbent_phase            --mechanical_support    --> host_cavity
adsorbent_phase            --mechanical_support    --> imprinted_site
adsorbent_phase            --mechanical_support    --> ligand
adsorbent_phase            --mechanical_support    --> receptor
adsorbent_phase            --mechanical_support    --> surface_functionalization
adsorbent_phase            --phase_contact         --> adsorbate
adsorbent_phase            --phase_contact         --> biological_medium
adsorbent_phase            --phase_contact         --> contaminant
adsorbent_phase            --phase_contact         --> guest_species
adsorbent_phase            --phase_contact         --> test_medium
adsorbent_phase            --surface_binding       --> adsorbate
adsorbent_phase            --surface_binding       --> contaminant
adsorbent_phase            --surface_binding       --> guest_species
binder                     --constituent_of        --> adsorbent_phase
binder                     --constituent_of        --> binding_site
binder                     --constituent_of        --> chelator
binder                     --constituent_of        --> host_cavity
binder                     --constituent_of        --> imprinted_site
binder                     --constituent_of        --> interfacial_layer
binder                     --constituent_of        --> ligand
binder                     --constituent_of        --> matrix_phase
binder                     --constituent_of        --> protective_coating
binder                     --constituent_of        --> receptor
binder                     --constituent_of        --> surface_functionalization
binding_site               --constituent_of        --> adsorbent_phase
binding_site               --constituent_of        --> surface_functionalization
binding_site               --ionic_transport       --> adsorbate
binding_site               --ionic_transport       --> contaminant
binding_site               --mass_transport        --> adsorbate
binding_site               --mass_transport        --> biological_medium
binding_site               --mass_transport        --> contaminant
binding_site               --mass_transport        --> guest_species
binding_site               --mass_transport        --> test_medium
binding_site               --phase_contact         --> adsorbate
binding_site               --phase_contact         --> biological_medium
binding_site               --phase_contact         --> contaminant
binding_site               --phase_contact         --> guest_species
binding_site               --phase_contact         --> test_medium
binding_site               --protective_barrier    --> adsorbent_phase
binding_site               --protective_barrier    --> flexible_substrate
binding_site               --protective_barrier    --> implant_substrate
binding_site               --protective_barrier    --> interfacial_layer
binding_site               --protective_barrier    --> matrix_phase
binding_site               --protective_barrier    --> package_substrate
binding_site               --protective_barrier    --> protective_coating
binding_site               --protective_barrier    --> structural_scaffold
binding_site               --protective_barrier    --> substrate
binding_site               --surface_binding       --> adsorbate
binding_site               --surface_binding       --> contaminant
binding_site               --surface_binding       --> guest_species
biological_medium          --mass_transport        --> adsorbate
biological_medium          --mass_transport        --> contaminant
biological_medium          --mass_transport        --> guest_species
chelator                   --constituent_of        --> adsorbent_phase
chelator                   --constituent_of        --> surface_functionalization
chelator                   --ionic_transport       --> adsorbate
chelator                   --ionic_transport       --> contaminant
chelator                   --mass_transport        --> adsorbate
chelator                   --mass_transport        --> biological_medium
chelator                   --mass_transport        --> contaminant
chelator                   --mass_transport        --> guest_species
chelator                   --mass_transport        --> test_medium
chelator                   --phase_contact         --> adsorbate
chelator                   --phase_contact         --> biological_medium
chelator                   --phase_contact         --> contaminant
chelator                   --phase_contact         --> guest_species
chelator                   --phase_contact         --> test_medium
chelator                   --protective_barrier    --> adsorbent_phase
chelator                   --protective_barrier    --> flexible_substrate
chelator                   --protective_barrier    --> implant_substrate
chelator                   --protective_barrier    --> interfacial_layer
chelator                   --protective_barrier    --> matrix_phase
chelator                   --protective_barrier    --> package_substrate
chelator                   --protective_barrier    --> protective_coating
chelator                   --protective_barrier    --> structural_scaffold
chelator                   --protective_barrier    --> substrate
chelator                   --surface_binding       --> adsorbate
chelator                   --surface_binding       --> contaminant
chelator                   --surface_binding       --> guest_species
crosslinker                --constituent_of        --> adsorbent_phase
crosslinker                --constituent_of        --> binding_site
crosslinker                --constituent_of        --> chelator
crosslinker                --constituent_of        --> host_cavity
crosslinker                --constituent_of        --> imprinted_site
crosslinker                --constituent_of        --> interfacial_layer
crosslinker                --constituent_of        --> ligand
crosslinker                --constituent_of        --> matrix_phase
crosslinker                --constituent_of        --> protective_coating
crosslinker                --constituent_of        --> receptor
crosslinker                --constituent_of        --> surface_functionalization
defect_site                --constituent_of        --> adsorbent_phase
defect_site                --constituent_of        --> binding_site
defect_site                --constituent_of        --> chelator
defect_site                --constituent_of        --> host_cavity
defect_site                --constituent_of        --> imprinted_site
defect_site                --constituent_of        --> interfacial_layer
defect_site                --constituent_of        --> ligand
defect_site                --constituent_of        --> matrix_phase
defect_site                --constituent_of        --> protective_coating
defect_site                --constituent_of        --> receptor
defect_site                --constituent_of        --> surface_functionalization
dopant                     --constituent_of        --> adsorbent_phase
dopant                     --constituent_of        --> binding_site
dopant                     --constituent_of        --> chelator
dopant                     --constituent_of        --> host_cavity
dopant                     --constituent_of        --> imprinted_site
dopant                     --constituent_of        --> interfacial_layer
dopant                     --constituent_of        --> ligand
dopant                     --constituent_of        --> matrix_phase
dopant                     --constituent_of        --> protective_coating
dopant                     --constituent_of        --> receptor
dopant                     --constituent_of        --> surface_functionalization
filler_phase               --constituent_of        --> adsorbent_phase
filler_phase               --constituent_of        --> matrix_phase
filler_phase               --constituent_of        --> protective_coating
flexible_substrate         --mechanical_load_transfer--> interfacial_layer
flexible_substrate         --mechanical_load_transfer--> matrix_phase
flexible_substrate         --mechanical_load_transfer--> protective_coating
flexible_substrate         --mechanical_support    --> adsorbent_phase
flexible_substrate         --mechanical_support    --> binding_site
flexible_substrate         --mechanical_support    --> chelator
flexible_substrate         --mechanical_support    --> host_cavity
flexible_substrate         --mechanical_support    --> imprinted_site
flexible_substrate         --mechanical_support    --> interfacial_layer
flexible_substrate         --mechanical_support    --> ligand
flexible_substrate         --mechanical_support    --> matrix_phase
flexible_substrate         --mechanical_support    --> protective_coating
flexible_substrate         --mechanical_support    --> receptor
flexible_substrate         --mechanical_support    --> recognition_interface
flexible_substrate         --mechanical_support    --> surface_functionalization
host_cavity                --constituent_of        --> adsorbent_phase
host_cavity                --constituent_of        --> surface_functionalization
host_cavity                --ionic_transport       --> adsorbate
host_cavity                --ionic_transport       --> contaminant
host_cavity                --mass_transport        --> adsorbate
host_cavity                --mass_transport        --> biological_medium
host_cavity                --mass_transport        --> contaminant
host_cavity                --mass_transport        --> guest_species
host_cavity                --mass_transport        --> test_medium
host_cavity                --phase_contact         --> adsorbate
host_cavity                --phase_contact         --> biological_medium
host_cavity                --phase_contact         --> contaminant
host_cavity                --phase_contact         --> guest_species
host_cavity                --phase_contact         --> test_medium
host_cavity                --protective_barrier    --> adsorbent_phase
host_cavity                --protective_barrier    --> flexible_substrate
host_cavity                --protective_barrier    --> implant_substrate
host_cavity                --protective_barrier    --> interfacial_layer
host_cavity                --protective_barrier    --> matrix_phase
host_cavity                --protective_barrier    --> package_substrate
host_cavity                --protective_barrier    --> protective_coating
host_cavity                --protective_barrier    --> structural_scaffold
host_cavity                --protective_barrier    --> substrate
host_cavity                --surface_binding       --> adsorbate
host_cavity                --surface_binding       --> contaminant
host_cavity                --surface_binding       --> guest_species
implant_substrate          --mechanical_load_transfer--> interfacial_layer
implant_substrate          --mechanical_load_transfer--> matrix_phase
implant_substrate          --mechanical_load_transfer--> protective_coating
implant_substrate          --mechanical_support    --> adsorbent_phase
implant_substrate          --mechanical_support    --> binding_site
implant_substrate          --mechanical_support    --> chelator
implant_substrate          --mechanical_support    --> host_cavity
implant_substrate          --mechanical_support    --> imprinted_site
implant_substrate          --mechanical_support    --> interfacial_layer
implant_substrate          --mechanical_support    --> ligand
implant_substrate          --mechanical_support    --> matrix_phase
implant_substrate          --mechanical_support    --> protective_coating
implant_substrate          --mechanical_support    --> receptor
implant_substrate          --mechanical_support    --> recognition_interface
implant_substrate          --mechanical_support    --> surface_functionalization
imprinted_site             --constituent_of        --> adsorbent_phase
imprinted_site             --constituent_of        --> surface_functionalization
imprinted_site             --ionic_transport       --> adsorbate
imprinted_site             --ionic_transport       --> contaminant
imprinted_site             --mass_transport        --> adsorbate
imprinted_site             --mass_transport        --> biological_medium
imprinted_site             --mass_transport        --> contaminant
imprinted_site             --mass_transport        --> guest_species
imprinted_site             --mass_transport        --> test_medium
imprinted_site             --phase_contact         --> adsorbate
imprinted_site             --phase_contact         --> biological_medium
imprinted_site             --phase_contact         --> contaminant
imprinted_site             --phase_contact         --> guest_species
imprinted_site             --phase_contact         --> test_medium
imprinted_site             --protective_barrier    --> adsorbent_phase
imprinted_site             --protective_barrier    --> flexible_substrate
imprinted_site             --protective_barrier    --> implant_substrate
imprinted_site             --protective_barrier    --> interfacial_layer
imprinted_site             --protective_barrier    --> matrix_phase
imprinted_site             --protective_barrier    --> package_substrate
imprinted_site             --protective_barrier    --> protective_coating
imprinted_site             --protective_barrier    --> structural_scaffold
imprinted_site             --protective_barrier    --> substrate
imprinted_site             --surface_binding       --> adsorbate
imprinted_site             --surface_binding       --> contaminant
imprinted_site             --surface_binding       --> guest_species
interfacial_layer          --constituent_of        --> adsorbent_phase
interfacial_layer          --constituent_of        --> matrix_phase
interfacial_layer          --constituent_of        --> protective_coating
interfacial_layer          --mechanical_support    --> adsorbent_phase
interfacial_layer          --mechanical_support    --> binding_site
interfacial_layer          --mechanical_support    --> chelator
interfacial_layer          --mechanical_support    --> host_cavity
interfacial_layer          --mechanical_support    --> imprinted_site
interfacial_layer          --mechanical_support    --> ligand
interfacial_layer          --mechanical_support    --> matrix_phase
interfacial_layer          --mechanical_support    --> protective_coating
interfacial_layer          --mechanical_support    --> receptor
interfacial_layer          --mechanical_support    --> recognition_interface
interfacial_layer          --mechanical_support    --> surface_functionalization
interfacial_layer          --phase_contact         --> adsorbate
interfacial_layer          --phase_contact         --> biological_medium
interfacial_layer          --phase_contact         --> contaminant
interfacial_layer          --phase_contact         --> guest_species
interfacial_layer          --phase_contact         --> test_medium
ligand                     --constituent_of        --> adsorbent_phase
ligand                     --constituent_of        --> surface_functionalization
ligand                     --ionic_transport       --> adsorbate
ligand                     --ionic_transport       --> contaminant
ligand                     --mass_transport        --> adsorbate
ligand                     --mass_transport        --> biological_medium
ligand                     --mass_transport        --> contaminant
ligand                     --mass_transport        --> guest_species
ligand                     --mass_transport        --> test_medium
ligand                     --phase_contact         --> adsorbate
ligand                     --phase_contact         --> biological_medium
ligand                     --phase_contact         --> contaminant
ligand                     --phase_contact         --> guest_species
ligand                     --phase_contact         --> test_medium
ligand                     --protective_barrier    --> adsorbent_phase
ligand                     --protective_barrier    --> flexible_substrate
ligand                     --protective_barrier    --> implant_substrate
ligand                     --protective_barrier    --> interfacial_layer
ligand                     --protective_barrier    --> matrix_phase
ligand                     --protective_barrier    --> package_substrate
ligand                     --protective_barrier    --> protective_coating
ligand                     --protective_barrier    --> structural_scaffold
ligand                     --protective_barrier    --> substrate
ligand                     --surface_binding       --> adsorbate
ligand                     --surface_binding       --> contaminant
ligand                     --surface_binding       --> guest_species
matrix_phase               --mechanical_support    --> adsorbent_phase
matrix_phase               --mechanical_support    --> binding_site
matrix_phase               --mechanical_support    --> chelator
matrix_phase               --mechanical_support    --> host_cavity
matrix_phase               --mechanical_support    --> imprinted_site
matrix_phase               --mechanical_support    --> interfacial_layer
matrix_phase               --mechanical_support    --> ligand
matrix_phase               --mechanical_support    --> protective_coating
matrix_phase               --mechanical_support    --> receptor
matrix_phase               --mechanical_support    --> recognition_interface
matrix_phase               --mechanical_support    --> surface_functionalization
matrix_phase               --phase_contact         --> adsorbate
matrix_phase               --phase_contact         --> biological_medium
matrix_phase               --phase_contact         --> contaminant
matrix_phase               --phase_contact         --> guest_species
matrix_phase               --phase_contact         --> test_medium
package_substrate          --mechanical_load_transfer--> interfacial_layer
package_substrate          --mechanical_load_transfer--> matrix_phase
package_substrate          --mechanical_load_transfer--> protective_coating
package_substrate          --mechanical_support    --> adsorbent_phase
package_substrate          --mechanical_support    --> binding_site
package_substrate          --mechanical_support    --> chelator
package_substrate          --mechanical_support    --> host_cavity
package_substrate          --mechanical_support    --> imprinted_site
package_substrate          --mechanical_support    --> interfacial_layer
package_substrate          --mechanical_support    --> ligand
package_substrate          --mechanical_support    --> matrix_phase
package_substrate          --mechanical_support    --> protective_coating
package_substrate          --mechanical_support    --> receptor
package_substrate          --mechanical_support    --> recognition_interface
package_substrate          --mechanical_support    --> surface_functionalization
protective_coating         --mechanical_support    --> adsorbent_phase
protective_coating         --mechanical_support    --> binding_site
protective_coating         --mechanical_support    --> chelator
protective_coating         --mechanical_support    --> host_cavity
protective_coating         --mechanical_support    --> imprinted_site
protective_coating         --mechanical_support    --> interfacial_layer
protective_coating         --mechanical_support    --> ligand
protective_coating         --mechanical_support    --> matrix_phase
protective_coating         --mechanical_support    --> receptor
protective_coating         --mechanical_support    --> recognition_interface
protective_coating         --mechanical_support    --> surface_functionalization
protective_coating         --phase_contact         --> adsorbate
protective_coating         --phase_contact         --> biological_medium
protective_coating         --phase_contact         --> contaminant
protective_coating         --phase_contact         --> guest_species
protective_coating         --phase_contact         --> test_medium
receptor                   --constituent_of        --> adsorbent_phase
receptor                   --constituent_of        --> surface_functionalization
receptor                   --ionic_transport       --> adsorbate
receptor                   --ionic_transport       --> contaminant
receptor                   --mass_transport        --> adsorbate
receptor                   --mass_transport        --> biological_medium
receptor                   --mass_transport        --> contaminant
receptor                   --mass_transport        --> guest_species
receptor                   --mass_transport        --> test_medium
receptor                   --phase_contact         --> adsorbate
receptor                   --phase_contact         --> biological_medium
receptor                   --phase_contact         --> contaminant
receptor                   --phase_contact         --> guest_species
receptor                   --phase_contact         --> test_medium
receptor                   --protective_barrier    --> adsorbent_phase
receptor                   --protective_barrier    --> flexible_substrate
receptor                   --protective_barrier    --> implant_substrate
receptor                   --protective_barrier    --> interfacial_layer
receptor                   --protective_barrier    --> matrix_phase
receptor                   --protective_barrier    --> package_substrate
receptor                   --protective_barrier    --> protective_coating
receptor                   --protective_barrier    --> structural_scaffold
receptor                   --protective_barrier    --> substrate
receptor                   --surface_binding       --> adsorbate
receptor                   --surface_binding       --> contaminant
receptor                   --surface_binding       --> guest_species
recognition_interface      --phase_contact         --> adsorbate
recognition_interface      --phase_contact         --> biological_medium
recognition_interface      --phase_contact         --> contaminant
recognition_interface      --phase_contact         --> guest_species
recognition_interface      --phase_contact         --> test_medium
recognition_interface      --protective_barrier    --> adsorbent_phase
recognition_interface      --protective_barrier    --> flexible_substrate
recognition_interface      --protective_barrier    --> implant_substrate
recognition_interface      --protective_barrier    --> interfacial_layer
recognition_interface      --protective_barrier    --> matrix_phase
recognition_interface      --protective_barrier    --> package_substrate
recognition_interface      --protective_barrier    --> protective_coating
recognition_interface      --protective_barrier    --> structural_scaffold
recognition_interface      --protective_barrier    --> substrate
structural_scaffold        --mechanical_load_transfer--> interfacial_layer
structural_scaffold        --mechanical_load_transfer--> matrix_phase
structural_scaffold        --mechanical_load_transfer--> protective_coating
structural_scaffold        --mechanical_support    --> adsorbent_phase
structural_scaffold        --mechanical_support    --> binding_site
structural_scaffold        --mechanical_support    --> chelator
structural_scaffold        --mechanical_support    --> host_cavity
structural_scaffold        --mechanical_support    --> imprinted_site
structural_scaffold        --mechanical_support    --> interfacial_layer
structural_scaffold        --mechanical_support    --> ligand
structural_scaffold        --mechanical_support    --> matrix_phase
structural_scaffold        --mechanical_support    --> protective_coating
structural_scaffold        --mechanical_support    --> receptor
structural_scaffold        --mechanical_support    --> recognition_interface
structural_scaffold        --mechanical_support    --> surface_functionalization
substrate                  --mechanical_load_transfer--> interfacial_layer
substrate                  --mechanical_load_transfer--> matrix_phase
substrate                  --mechanical_load_transfer--> protective_coating
substrate                  --mechanical_support    --> adsorbent_phase
substrate                  --mechanical_support    --> binding_site
substrate                  --mechanical_support    --> chelator
substrate                  --mechanical_support    --> host_cavity
substrate                  --mechanical_support    --> imprinted_site
substrate                  --mechanical_support    --> interfacial_layer
substrate                  --mechanical_support    --> ligand
substrate                  --mechanical_support    --> matrix_phase
substrate                  --mechanical_support    --> protective_coating
substrate                  --mechanical_support    --> receptor
substrate                  --mechanical_support    --> recognition_interface
substrate                  --mechanical_support    --> surface_functionalization
surface_functionalization  --constituent_of        --> adsorbent_phase
surface_functionalization  --ionic_transport       --> adsorbate
surface_functionalization  --ionic_transport       --> contaminant
surface_functionalization  --mass_transport        --> adsorbate
surface_functionalization  --mass_transport        --> biological_medium
surface_functionalization  --mass_transport        --> contaminant
surface_functionalization  --mass_transport        --> guest_species
surface_functionalization  --mass_transport        --> test_medium
surface_functionalization  --phase_contact         --> adsorbate
surface_functionalization  --phase_contact         --> biological_medium
surface_functionalization  --phase_contact         --> contaminant
surface_functionalization  --phase_contact         --> guest_species
surface_functionalization  --phase_contact         --> test_medium
surface_functionalization  --protective_barrier    --> adsorbent_phase
surface_functionalization  --protective_barrier    --> flexible_substrate
surface_functionalization  --protective_barrier    --> implant_substrate
surface_functionalization  --protective_barrier    --> interfacial_layer
surface_functionalization  --protective_barrier    --> matrix_phase
surface_functionalization  --protective_barrier    --> package_substrate
surface_functionalization  --protective_barrier    --> protective_coating
surface_functionalization  --protective_barrier    --> structural_scaffold
surface_functionalization  --protective_barrier    --> substrate
surface_functionalization  --surface_binding       --> adsorbate
surface_functionalization  --surface_binding       --> contaminant
surface_functionalization  --surface_binding       --> guest_species
surfactant                 --constituent_of        --> adsorbent_phase
surfactant                 --constituent_of        --> binding_site
surfactant                 --constituent_of        --> chelator
surfactant                 --constituent_of        --> host_cavity
surfactant                 --constituent_of        --> imprinted_site
surfactant                 --constituent_of        --> interfacial_layer
surfactant                 --constituent_of        --> ligand
surfactant                 --constituent_of        --> matrix_phase
surfactant                 --constituent_of        --> protective_coating
surfactant                 --constituent_of        --> receptor
surfactant                 --constituent_of        --> surface_functionalization
test_medium                --mass_transport        --> adsorbate
test_medium                --mass_transport        --> contaminant
test_medium                --mass_transport        --> guest_species
```

#### `antifouling`

Required coarse roles `['support', 'recognition_interface', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `mechanical_support`

Any-of relation groups: {`protective_barrier`, `phase_contact`, `surface_binding`}

**Roles 30**: `adsorbate` · `adsorbent_phase` · `antimicrobial_active` · `binder` · `biointerface_layer` · `biological_medium` · `contaminant` · `corrosive_species` · `crosslinker` · `defect_site` · `dopant` · `encapsulation_layer` · `filler_phase` · `flexible_substrate` · `implant_substrate` · `interfacial_layer` · `lubricant_medium` · `matrix_phase` · `package_substrate` · `passivation_layer` · `protective_coating` · `recognition_interface` · `species` · `structural_scaffold` · `substrate` · `support` · `surface_functionalization` · `surfactant` · `target_organism` · `test_medium`

**Edges 378**

```
adsorbent_phase            --constituent_of        --> encapsulation_layer
adsorbent_phase            --constituent_of        --> interfacial_layer
adsorbent_phase            --constituent_of        --> matrix_phase
adsorbent_phase            --constituent_of        --> passivation_layer
adsorbent_phase            --constituent_of        --> protective_coating
adsorbent_phase            --ionic_transport       --> adsorbate
adsorbent_phase            --ionic_transport       --> contaminant
adsorbent_phase            --ionic_transport       --> corrosive_species
adsorbent_phase            --mass_transport        --> adsorbate
adsorbent_phase            --mass_transport        --> biological_medium
adsorbent_phase            --mass_transport        --> contaminant
adsorbent_phase            --mass_transport        --> lubricant_medium
adsorbent_phase            --mass_transport        --> target_organism
adsorbent_phase            --mass_transport        --> test_medium
adsorbent_phase            --mechanical_load_transfer--> flexible_substrate
adsorbent_phase            --mechanical_load_transfer--> implant_substrate
adsorbent_phase            --mechanical_load_transfer--> interfacial_layer
adsorbent_phase            --mechanical_load_transfer--> matrix_phase
adsorbent_phase            --mechanical_load_transfer--> package_substrate
adsorbent_phase            --mechanical_load_transfer--> protective_coating
adsorbent_phase            --mechanical_load_transfer--> structural_scaffold
adsorbent_phase            --mechanical_load_transfer--> substrate
adsorbent_phase            --mechanical_support    --> biointerface_layer
adsorbent_phase            --mechanical_support    --> surface_functionalization
adsorbent_phase            --phase_contact         --> adsorbate
adsorbent_phase            --phase_contact         --> biological_medium
adsorbent_phase            --phase_contact         --> contaminant
adsorbent_phase            --phase_contact         --> lubricant_medium
adsorbent_phase            --phase_contact         --> target_organism
adsorbent_phase            --phase_contact         --> test_medium
adsorbent_phase            --surface_binding       --> adsorbate
adsorbent_phase            --surface_binding       --> contaminant
adsorbent_phase            --surface_binding       --> target_organism
antimicrobial_active       --constituent_of        --> encapsulation_layer
antimicrobial_active       --constituent_of        --> interfacial_layer
antimicrobial_active       --constituent_of        --> matrix_phase
antimicrobial_active       --constituent_of        --> passivation_layer
antimicrobial_active       --constituent_of        --> protective_coating
antimicrobial_active       --ionic_transport       --> adsorbate
antimicrobial_active       --ionic_transport       --> contaminant
antimicrobial_active       --ionic_transport       --> corrosive_species
antimicrobial_active       --mass_transport        --> adsorbate
antimicrobial_active       --mass_transport        --> biological_medium
antimicrobial_active       --mass_transport        --> contaminant
antimicrobial_active       --mass_transport        --> lubricant_medium
antimicrobial_active       --mass_transport        --> target_organism
antimicrobial_active       --mass_transport        --> test_medium
antimicrobial_active       --mechanical_load_transfer--> flexible_substrate
antimicrobial_active       --mechanical_load_transfer--> implant_substrate
antimicrobial_active       --mechanical_load_transfer--> interfacial_layer
antimicrobial_active       --mechanical_load_transfer--> matrix_phase
antimicrobial_active       --mechanical_load_transfer--> package_substrate
antimicrobial_active       --mechanical_load_transfer--> protective_coating
antimicrobial_active       --mechanical_load_transfer--> structural_scaffold
antimicrobial_active       --mechanical_load_transfer--> substrate
antimicrobial_active       --mechanical_support    --> biointerface_layer
antimicrobial_active       --mechanical_support    --> surface_functionalization
antimicrobial_active       --phase_contact         --> adsorbate
antimicrobial_active       --phase_contact         --> biological_medium
antimicrobial_active       --phase_contact         --> contaminant
antimicrobial_active       --phase_contact         --> lubricant_medium
antimicrobial_active       --phase_contact         --> target_organism
antimicrobial_active       --phase_contact         --> test_medium
antimicrobial_active       --surface_binding       --> adsorbate
antimicrobial_active       --surface_binding       --> contaminant
antimicrobial_active       --surface_binding       --> target_organism
binder                     --constituent_of        --> adsorbent_phase
binder                     --constituent_of        --> antimicrobial_active
binder                     --constituent_of        --> biointerface_layer
binder                     --constituent_of        --> encapsulation_layer
binder                     --constituent_of        --> interfacial_layer
binder                     --constituent_of        --> matrix_phase
binder                     --constituent_of        --> passivation_layer
binder                     --constituent_of        --> protective_coating
binder                     --constituent_of        --> surface_functionalization
biointerface_layer         --ionic_transport       --> adsorbate
biointerface_layer         --ionic_transport       --> contaminant
biointerface_layer         --ionic_transport       --> corrosive_species
biointerface_layer         --mass_transport        --> adsorbate
biointerface_layer         --mass_transport        --> biological_medium
biointerface_layer         --mass_transport        --> contaminant
biointerface_layer         --mass_transport        --> lubricant_medium
biointerface_layer         --mass_transport        --> target_organism
biointerface_layer         --mass_transport        --> test_medium
biointerface_layer         --phase_contact         --> adsorbate
biointerface_layer         --phase_contact         --> biological_medium
biointerface_layer         --phase_contact         --> contaminant
biointerface_layer         --phase_contact         --> lubricant_medium
biointerface_layer         --phase_contact         --> target_organism
biointerface_layer         --phase_contact         --> test_medium
biointerface_layer         --protective_barrier    --> adsorbent_phase
biointerface_layer         --protective_barrier    --> antimicrobial_active
biointerface_layer         --protective_barrier    --> flexible_substrate
biointerface_layer         --protective_barrier    --> implant_substrate
biointerface_layer         --protective_barrier    --> interfacial_layer
biointerface_layer         --protective_barrier    --> matrix_phase
biointerface_layer         --protective_barrier    --> package_substrate
biointerface_layer         --protective_barrier    --> protective_coating
biointerface_layer         --protective_barrier    --> structural_scaffold
biointerface_layer         --protective_barrier    --> substrate
biointerface_layer         --surface_binding       --> adsorbate
biointerface_layer         --surface_binding       --> contaminant
biointerface_layer         --surface_binding       --> target_organism
biological_medium          --mass_transport        --> adsorbate
biological_medium          --mass_transport        --> contaminant
biological_medium          --mass_transport        --> target_organism
crosslinker                --constituent_of        --> adsorbent_phase
crosslinker                --constituent_of        --> antimicrobial_active
crosslinker                --constituent_of        --> biointerface_layer
crosslinker                --constituent_of        --> encapsulation_layer
crosslinker                --constituent_of        --> interfacial_layer
crosslinker                --constituent_of        --> matrix_phase
crosslinker                --constituent_of        --> passivation_layer
crosslinker                --constituent_of        --> protective_coating
crosslinker                --constituent_of        --> surface_functionalization
defect_site                --constituent_of        --> adsorbent_phase
defect_site                --constituent_of        --> antimicrobial_active
defect_site                --constituent_of        --> biointerface_layer
defect_site                --constituent_of        --> encapsulation_layer
defect_site                --constituent_of        --> interfacial_layer
defect_site                --constituent_of        --> matrix_phase
defect_site                --constituent_of        --> passivation_layer
defect_site                --constituent_of        --> protective_coating
defect_site                --constituent_of        --> surface_functionalization
dopant                     --constituent_of        --> adsorbent_phase
dopant                     --constituent_of        --> antimicrobial_active
dopant                     --constituent_of        --> biointerface_layer
dopant                     --constituent_of        --> encapsulation_layer
dopant                     --constituent_of        --> interfacial_layer
dopant                     --constituent_of        --> matrix_phase
dopant                     --constituent_of        --> passivation_layer
dopant                     --constituent_of        --> protective_coating
dopant                     --constituent_of        --> surface_functionalization
encapsulation_layer        --ionic_transport       --> adsorbate
encapsulation_layer        --ionic_transport       --> contaminant
encapsulation_layer        --ionic_transport       --> corrosive_species
encapsulation_layer        --mass_transport        --> biological_medium
encapsulation_layer        --mass_transport        --> lubricant_medium
encapsulation_layer        --mass_transport        --> test_medium
encapsulation_layer        --mechanical_support    --> biointerface_layer
encapsulation_layer        --mechanical_support    --> interfacial_layer
encapsulation_layer        --mechanical_support    --> matrix_phase
encapsulation_layer        --mechanical_support    --> passivation_layer
encapsulation_layer        --mechanical_support    --> protective_coating
encapsulation_layer        --mechanical_support    --> surface_functionalization
encapsulation_layer        --phase_contact         --> adsorbate
encapsulation_layer        --phase_contact         --> biological_medium
encapsulation_layer        --phase_contact         --> contaminant
encapsulation_layer        --phase_contact         --> lubricant_medium
encapsulation_layer        --phase_contact         --> target_organism
encapsulation_layer        --phase_contact         --> test_medium
encapsulation_layer        --protective_barrier    --> adsorbent_phase
encapsulation_layer        --protective_barrier    --> antimicrobial_active
encapsulation_layer        --protective_barrier    --> flexible_substrate
encapsulation_layer        --protective_barrier    --> implant_substrate
encapsulation_layer        --protective_barrier    --> interfacial_layer
encapsulation_layer        --protective_barrier    --> matrix_phase
encapsulation_layer        --protective_barrier    --> package_substrate
encapsulation_layer        --protective_barrier    --> protective_coating
encapsulation_layer        --protective_barrier    --> structural_scaffold
encapsulation_layer        --protective_barrier    --> substrate
encapsulation_layer        --surface_binding       --> adsorbate
encapsulation_layer        --surface_binding       --> contaminant
encapsulation_layer        --surface_binding       --> target_organism
filler_phase               --constituent_of        --> encapsulation_layer
filler_phase               --constituent_of        --> matrix_phase
filler_phase               --constituent_of        --> passivation_layer
filler_phase               --constituent_of        --> protective_coating
flexible_substrate         --mechanical_load_transfer--> interfacial_layer
flexible_substrate         --mechanical_load_transfer--> matrix_phase
flexible_substrate         --mechanical_load_transfer--> protective_coating
flexible_substrate         --mechanical_support    --> adsorbent_phase
flexible_substrate         --mechanical_support    --> antimicrobial_active
flexible_substrate         --mechanical_support    --> biointerface_layer
flexible_substrate         --mechanical_support    --> encapsulation_layer
flexible_substrate         --mechanical_support    --> interfacial_layer
flexible_substrate         --mechanical_support    --> matrix_phase
flexible_substrate         --mechanical_support    --> passivation_layer
flexible_substrate         --mechanical_support    --> protective_coating
flexible_substrate         --mechanical_support    --> recognition_interface
flexible_substrate         --mechanical_support    --> surface_functionalization
implant_substrate          --mechanical_load_transfer--> interfacial_layer
implant_substrate          --mechanical_load_transfer--> matrix_phase
implant_substrate          --mechanical_load_transfer--> protective_coating
implant_substrate          --mechanical_support    --> adsorbent_phase
implant_substrate          --mechanical_support    --> antimicrobial_active
implant_substrate          --mechanical_support    --> biointerface_layer
implant_substrate          --mechanical_support    --> encapsulation_layer
implant_substrate          --mechanical_support    --> interfacial_layer
implant_substrate          --mechanical_support    --> matrix_phase
implant_substrate          --mechanical_support    --> passivation_layer
implant_substrate          --mechanical_support    --> protective_coating
implant_substrate          --mechanical_support    --> recognition_interface
implant_substrate          --mechanical_support    --> surface_functionalization
interfacial_layer          --constituent_of        --> encapsulation_layer
interfacial_layer          --constituent_of        --> matrix_phase
interfacial_layer          --constituent_of        --> passivation_layer
interfacial_layer          --constituent_of        --> protective_coating
interfacial_layer          --mechanical_support    --> adsorbent_phase
interfacial_layer          --mechanical_support    --> antimicrobial_active
interfacial_layer          --mechanical_support    --> biointerface_layer
interfacial_layer          --mechanical_support    --> encapsulation_layer
interfacial_layer          --mechanical_support    --> matrix_phase
interfacial_layer          --mechanical_support    --> protective_coating
interfacial_layer          --mechanical_support    --> recognition_interface
interfacial_layer          --mechanical_support    --> surface_functionalization
interfacial_layer          --phase_contact         --> adsorbate
interfacial_layer          --phase_contact         --> biological_medium
interfacial_layer          --phase_contact         --> contaminant
interfacial_layer          --phase_contact         --> lubricant_medium
interfacial_layer          --phase_contact         --> target_organism
interfacial_layer          --phase_contact         --> test_medium
interfacial_layer          --surface_binding       --> adsorbate
interfacial_layer          --surface_binding       --> contaminant
interfacial_layer          --surface_binding       --> target_organism
lubricant_medium           --mass_transport        --> adsorbate
lubricant_medium           --mass_transport        --> contaminant
lubricant_medium           --mass_transport        --> target_organism
matrix_phase               --mechanical_support    --> adsorbent_phase
matrix_phase               --mechanical_support    --> antimicrobial_active
matrix_phase               --mechanical_support    --> biointerface_layer
matrix_phase               --mechanical_support    --> encapsulation_layer
matrix_phase               --mechanical_support    --> interfacial_layer
matrix_phase               --mechanical_support    --> protective_coating
matrix_phase               --mechanical_support    --> recognition_interface
matrix_phase               --mechanical_support    --> surface_functionalization
matrix_phase               --phase_contact         --> adsorbate
matrix_phase               --phase_contact         --> biological_medium
matrix_phase               --phase_contact         --> contaminant
matrix_phase               --phase_contact         --> lubricant_medium
matrix_phase               --phase_contact         --> target_organism
matrix_phase               --phase_contact         --> test_medium
matrix_phase               --surface_binding       --> adsorbate
matrix_phase               --surface_binding       --> contaminant
matrix_phase               --surface_binding       --> target_organism
package_substrate          --mechanical_load_transfer--> interfacial_layer
package_substrate          --mechanical_load_transfer--> matrix_phase
package_substrate          --mechanical_load_transfer--> protective_coating
package_substrate          --mechanical_support    --> adsorbent_phase
package_substrate          --mechanical_support    --> antimicrobial_active
package_substrate          --mechanical_support    --> biointerface_layer
package_substrate          --mechanical_support    --> encapsulation_layer
package_substrate          --mechanical_support    --> interfacial_layer
package_substrate          --mechanical_support    --> matrix_phase
package_substrate          --mechanical_support    --> passivation_layer
package_substrate          --mechanical_support    --> protective_coating
package_substrate          --mechanical_support    --> recognition_interface
package_substrate          --mechanical_support    --> surface_functionalization
passivation_layer          --ionic_transport       --> adsorbate
passivation_layer          --ionic_transport       --> contaminant
passivation_layer          --ionic_transport       --> corrosive_species
passivation_layer          --mass_transport        --> biological_medium
passivation_layer          --mass_transport        --> lubricant_medium
passivation_layer          --mass_transport        --> test_medium
passivation_layer          --mechanical_support    --> biointerface_layer
passivation_layer          --mechanical_support    --> encapsulation_layer
passivation_layer          --mechanical_support    --> interfacial_layer
passivation_layer          --mechanical_support    --> matrix_phase
passivation_layer          --mechanical_support    --> protective_coating
passivation_layer          --mechanical_support    --> surface_functionalization
passivation_layer          --phase_contact         --> adsorbate
passivation_layer          --phase_contact         --> biological_medium
passivation_layer          --phase_contact         --> contaminant
passivation_layer          --phase_contact         --> lubricant_medium
passivation_layer          --phase_contact         --> target_organism
passivation_layer          --phase_contact         --> test_medium
passivation_layer          --protective_barrier    --> adsorbent_phase
passivation_layer          --protective_barrier    --> antimicrobial_active
passivation_layer          --protective_barrier    --> flexible_substrate
passivation_layer          --protective_barrier    --> implant_substrate
passivation_layer          --protective_barrier    --> interfacial_layer
passivation_layer          --protective_barrier    --> matrix_phase
passivation_layer          --protective_barrier    --> package_substrate
passivation_layer          --protective_barrier    --> protective_coating
passivation_layer          --protective_barrier    --> structural_scaffold
passivation_layer          --protective_barrier    --> substrate
passivation_layer          --surface_binding       --> adsorbate
passivation_layer          --surface_binding       --> contaminant
passivation_layer          --surface_binding       --> target_organism
protective_coating         --mechanical_support    --> adsorbent_phase
protective_coating         --mechanical_support    --> antimicrobial_active
protective_coating         --mechanical_support    --> biointerface_layer
protective_coating         --mechanical_support    --> encapsulation_layer
protective_coating         --mechanical_support    --> interfacial_layer
protective_coating         --mechanical_support    --> matrix_phase
protective_coating         --mechanical_support    --> recognition_interface
protective_coating         --mechanical_support    --> surface_functionalization
protective_coating         --phase_contact         --> adsorbate
protective_coating         --phase_contact         --> biological_medium
protective_coating         --phase_contact         --> contaminant
protective_coating         --phase_contact         --> lubricant_medium
protective_coating         --phase_contact         --> target_organism
protective_coating         --phase_contact         --> test_medium
protective_coating         --surface_binding       --> adsorbate
protective_coating         --surface_binding       --> contaminant
protective_coating         --surface_binding       --> target_organism
recognition_interface      --phase_contact         --> adsorbate
recognition_interface      --phase_contact         --> biological_medium
recognition_interface      --phase_contact         --> contaminant
recognition_interface      --phase_contact         --> lubricant_medium
recognition_interface      --phase_contact         --> target_organism
recognition_interface      --phase_contact         --> test_medium
recognition_interface      --protective_barrier    --> adsorbent_phase
recognition_interface      --protective_barrier    --> antimicrobial_active
recognition_interface      --protective_barrier    --> flexible_substrate
recognition_interface      --protective_barrier    --> implant_substrate
recognition_interface      --protective_barrier    --> interfacial_layer
recognition_interface      --protective_barrier    --> matrix_phase
recognition_interface      --protective_barrier    --> package_substrate
recognition_interface      --protective_barrier    --> protective_coating
recognition_interface      --protective_barrier    --> structural_scaffold
recognition_interface      --protective_barrier    --> substrate
structural_scaffold        --mechanical_load_transfer--> interfacial_layer
structural_scaffold        --mechanical_load_transfer--> matrix_phase
structural_scaffold        --mechanical_load_transfer--> protective_coating
structural_scaffold        --mechanical_support    --> adsorbent_phase
structural_scaffold        --mechanical_support    --> antimicrobial_active
structural_scaffold        --mechanical_support    --> biointerface_layer
structural_scaffold        --mechanical_support    --> encapsulation_layer
structural_scaffold        --mechanical_support    --> interfacial_layer
structural_scaffold        --mechanical_support    --> matrix_phase
structural_scaffold        --mechanical_support    --> passivation_layer
structural_scaffold        --mechanical_support    --> protective_coating
structural_scaffold        --mechanical_support    --> recognition_interface
structural_scaffold        --mechanical_support    --> surface_functionalization
substrate                  --mechanical_load_transfer--> interfacial_layer
substrate                  --mechanical_load_transfer--> matrix_phase
substrate                  --mechanical_load_transfer--> protective_coating
substrate                  --mechanical_support    --> adsorbent_phase
substrate                  --mechanical_support    --> antimicrobial_active
substrate                  --mechanical_support    --> biointerface_layer
substrate                  --mechanical_support    --> encapsulation_layer
substrate                  --mechanical_support    --> interfacial_layer
substrate                  --mechanical_support    --> matrix_phase
substrate                  --mechanical_support    --> passivation_layer
substrate                  --mechanical_support    --> protective_coating
substrate                  --mechanical_support    --> recognition_interface
substrate                  --mechanical_support    --> surface_functionalization
surface_functionalization  --ionic_transport       --> adsorbate
surface_functionalization  --ionic_transport       --> contaminant
surface_functionalization  --ionic_transport       --> corrosive_species
surface_functionalization  --mass_transport        --> adsorbate
surface_functionalization  --mass_transport        --> biological_medium
surface_functionalization  --mass_transport        --> contaminant
surface_functionalization  --mass_transport        --> lubricant_medium
surface_functionalization  --mass_transport        --> target_organism
surface_functionalization  --mass_transport        --> test_medium
surface_functionalization  --phase_contact         --> adsorbate
surface_functionalization  --phase_contact         --> biological_medium
surface_functionalization  --phase_contact         --> contaminant
surface_functionalization  --phase_contact         --> lubricant_medium
surface_functionalization  --phase_contact         --> target_organism
surface_functionalization  --phase_contact         --> test_medium
surface_functionalization  --protective_barrier    --> adsorbent_phase
surface_functionalization  --protective_barrier    --> antimicrobial_active
surface_functionalization  --protective_barrier    --> flexible_substrate
surface_functionalization  --protective_barrier    --> implant_substrate
surface_functionalization  --protective_barrier    --> interfacial_layer
surface_functionalization  --protective_barrier    --> matrix_phase
surface_functionalization  --protective_barrier    --> package_substrate
surface_functionalization  --protective_barrier    --> protective_coating
surface_functionalization  --protective_barrier    --> structural_scaffold
surface_functionalization  --protective_barrier    --> substrate
surface_functionalization  --surface_binding       --> adsorbate
surface_functionalization  --surface_binding       --> contaminant
surface_functionalization  --surface_binding       --> target_organism
surfactant                 --constituent_of        --> adsorbent_phase
surfactant                 --constituent_of        --> antimicrobial_active
surfactant                 --constituent_of        --> biointerface_layer
surfactant                 --constituent_of        --> encapsulation_layer
surfactant                 --constituent_of        --> interfacial_layer
surfactant                 --constituent_of        --> matrix_phase
surfactant                 --constituent_of        --> passivation_layer
surfactant                 --constituent_of        --> protective_coating
surfactant                 --constituent_of        --> surface_functionalization
test_medium                --mass_transport        --> adsorbate
test_medium                --mass_transport        --> contaminant
test_medium                --mass_transport        --> target_organism
```

#### `corrosion_barrier`

Required coarse roles `['support']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `mechanical_support`, `protective_barrier`

Any-of relation groups: {`phase_contact`, `ionic_transport`}

**Roles 26**: `atmosphere` · `barrier_membrane` · `binder` · `biological_medium` · `corrosion_inhibitor` · `corrosive_species` · `crosslinker` · `defect_site` · `dopant` · `encapsulation_layer` · `filler_phase` · `flexible_substrate` · `implant_substrate` · `interfacial_layer` · `matrix_phase` · `package_substrate` · `passivation_layer` · `protective_coating` · `recognition_interface` · `structural_phase` · `structural_scaffold` · `substrate` · `support` · `surface_functionalization` · `surfactant` · `test_medium`

**Edges 272**

```
atmosphere                 --mass_transport        --> corrosive_species
binder                     --constituent_of        --> corrosion_inhibitor
binder                     --constituent_of        --> encapsulation_layer
binder                     --constituent_of        --> interfacial_layer
binder                     --constituent_of        --> matrix_phase
binder                     --constituent_of        --> passivation_layer
binder                     --constituent_of        --> protective_coating
binder                     --constituent_of        --> surface_functionalization
biological_medium          --mass_transport        --> corrosive_species
corrosion_inhibitor        --constituent_of        --> surface_functionalization
corrosion_inhibitor        --ionic_transport       --> corrosive_species
corrosion_inhibitor        --mass_transport        --> atmosphere
corrosion_inhibitor        --mass_transport        --> biological_medium
corrosion_inhibitor        --mass_transport        --> corrosive_species
corrosion_inhibitor        --mass_transport        --> test_medium
corrosion_inhibitor        --phase_contact         --> atmosphere
corrosion_inhibitor        --phase_contact         --> biological_medium
corrosion_inhibitor        --phase_contact         --> corrosive_species
corrosion_inhibitor        --phase_contact         --> test_medium
corrosion_inhibitor        --protective_barrier    --> flexible_substrate
corrosion_inhibitor        --protective_barrier    --> implant_substrate
corrosion_inhibitor        --protective_barrier    --> interfacial_layer
corrosion_inhibitor        --protective_barrier    --> matrix_phase
corrosion_inhibitor        --protective_barrier    --> package_substrate
corrosion_inhibitor        --protective_barrier    --> protective_coating
corrosion_inhibitor        --protective_barrier    --> structural_scaffold
corrosion_inhibitor        --protective_barrier    --> substrate
corrosion_inhibitor        --surface_binding       --> corrosive_species
crosslinker                --constituent_of        --> corrosion_inhibitor
crosslinker                --constituent_of        --> encapsulation_layer
crosslinker                --constituent_of        --> interfacial_layer
crosslinker                --constituent_of        --> matrix_phase
crosslinker                --constituent_of        --> passivation_layer
crosslinker                --constituent_of        --> protective_coating
crosslinker                --constituent_of        --> surface_functionalization
defect_site                --constituent_of        --> corrosion_inhibitor
defect_site                --constituent_of        --> encapsulation_layer
defect_site                --constituent_of        --> interfacial_layer
defect_site                --constituent_of        --> matrix_phase
defect_site                --constituent_of        --> passivation_layer
defect_site                --constituent_of        --> protective_coating
defect_site                --constituent_of        --> surface_functionalization
dopant                     --constituent_of        --> corrosion_inhibitor
dopant                     --constituent_of        --> encapsulation_layer
dopant                     --constituent_of        --> interfacial_layer
dopant                     --constituent_of        --> matrix_phase
dopant                     --constituent_of        --> passivation_layer
dopant                     --constituent_of        --> protective_coating
dopant                     --constituent_of        --> surface_functionalization
encapsulation_layer        --ionic_transport       --> corrosive_species
encapsulation_layer        --mass_transport        --> atmosphere
encapsulation_layer        --mass_transport        --> biological_medium
encapsulation_layer        --mass_transport        --> test_medium
encapsulation_layer        --mechanical_support    --> corrosion_inhibitor
encapsulation_layer        --mechanical_support    --> interfacial_layer
encapsulation_layer        --mechanical_support    --> matrix_phase
encapsulation_layer        --mechanical_support    --> passivation_layer
encapsulation_layer        --mechanical_support    --> protective_coating
encapsulation_layer        --mechanical_support    --> surface_functionalization
encapsulation_layer        --phase_contact         --> atmosphere
encapsulation_layer        --phase_contact         --> biological_medium
encapsulation_layer        --phase_contact         --> corrosive_species
encapsulation_layer        --phase_contact         --> test_medium
encapsulation_layer        --protective_barrier    --> flexible_substrate
encapsulation_layer        --protective_barrier    --> implant_substrate
encapsulation_layer        --protective_barrier    --> interfacial_layer
encapsulation_layer        --protective_barrier    --> matrix_phase
encapsulation_layer        --protective_barrier    --> package_substrate
encapsulation_layer        --protective_barrier    --> protective_coating
encapsulation_layer        --protective_barrier    --> structural_scaffold
encapsulation_layer        --protective_barrier    --> substrate
encapsulation_layer        --surface_binding       --> corrosive_species
filler_phase               --constituent_of        --> encapsulation_layer
filler_phase               --constituent_of        --> interfacial_layer
filler_phase               --constituent_of        --> matrix_phase
filler_phase               --constituent_of        --> passivation_layer
filler_phase               --constituent_of        --> protective_coating
flexible_substrate         --mechanical_load_transfer--> interfacial_layer
flexible_substrate         --mechanical_load_transfer--> matrix_phase
flexible_substrate         --mechanical_load_transfer--> protective_coating
flexible_substrate         --mechanical_support    --> corrosion_inhibitor
flexible_substrate         --mechanical_support    --> encapsulation_layer
flexible_substrate         --mechanical_support    --> interfacial_layer
flexible_substrate         --mechanical_support    --> matrix_phase
flexible_substrate         --mechanical_support    --> passivation_layer
flexible_substrate         --mechanical_support    --> protective_coating
flexible_substrate         --mechanical_support    --> recognition_interface
flexible_substrate         --mechanical_support    --> surface_functionalization
implant_substrate          --mechanical_load_transfer--> interfacial_layer
implant_substrate          --mechanical_load_transfer--> matrix_phase
implant_substrate          --mechanical_load_transfer--> protective_coating
implant_substrate          --mechanical_support    --> corrosion_inhibitor
implant_substrate          --mechanical_support    --> encapsulation_layer
implant_substrate          --mechanical_support    --> interfacial_layer
implant_substrate          --mechanical_support    --> matrix_phase
implant_substrate          --mechanical_support    --> passivation_layer
implant_substrate          --mechanical_support    --> protective_coating
implant_substrate          --mechanical_support    --> recognition_interface
implant_substrate          --mechanical_support    --> surface_functionalization
interfacial_layer          --constituent_of        --> encapsulation_layer
interfacial_layer          --constituent_of        --> matrix_phase
interfacial_layer          --constituent_of        --> passivation_layer
interfacial_layer          --constituent_of        --> protective_coating
interfacial_layer          --ionic_transport       --> corrosive_species
interfacial_layer          --mass_transport        --> atmosphere
interfacial_layer          --mass_transport        --> biological_medium
interfacial_layer          --mass_transport        --> corrosive_species
interfacial_layer          --mass_transport        --> test_medium
interfacial_layer          --mechanical_load_transfer--> matrix_phase
interfacial_layer          --mechanical_support    --> corrosion_inhibitor
interfacial_layer          --mechanical_support    --> encapsulation_layer
interfacial_layer          --mechanical_support    --> matrix_phase
interfacial_layer          --mechanical_support    --> protective_coating
interfacial_layer          --mechanical_support    --> recognition_interface
interfacial_layer          --mechanical_support    --> surface_functionalization
interfacial_layer          --phase_contact         --> atmosphere
interfacial_layer          --phase_contact         --> biological_medium
interfacial_layer          --phase_contact         --> corrosive_species
interfacial_layer          --phase_contact         --> test_medium
interfacial_layer          --protective_barrier    --> flexible_substrate  [selector alternative]
interfacial_layer          --protective_barrier    --> implant_substrate  [selector alternative]
interfacial_layer          --protective_barrier    --> interfacial_layer  [selector alternative]
interfacial_layer          --protective_barrier    --> matrix_phase  [selector alternative]
interfacial_layer          --protective_barrier    --> package_substrate  [selector alternative]
interfacial_layer          --protective_barrier    --> protective_coating  [selector alternative]
interfacial_layer          --protective_barrier    --> structural_scaffold  [selector alternative]
interfacial_layer          --protective_barrier    --> substrate  [selector alternative]
interfacial_layer          --surface_binding       --> corrosive_species
matrix_phase               --ionic_transport       --> corrosive_species
matrix_phase               --mass_transport        --> atmosphere
matrix_phase               --mass_transport        --> biological_medium
matrix_phase               --mass_transport        --> corrosive_species
matrix_phase               --mass_transport        --> test_medium
matrix_phase               --mechanical_support    --> corrosion_inhibitor
matrix_phase               --mechanical_support    --> encapsulation_layer
matrix_phase               --mechanical_support    --> interfacial_layer
matrix_phase               --mechanical_support    --> protective_coating
matrix_phase               --mechanical_support    --> recognition_interface
matrix_phase               --mechanical_support    --> surface_functionalization
matrix_phase               --phase_contact         --> atmosphere
matrix_phase               --phase_contact         --> biological_medium
matrix_phase               --phase_contact         --> corrosive_species
matrix_phase               --phase_contact         --> test_medium
matrix_phase               --protective_barrier    --> flexible_substrate  [selector alternative]
matrix_phase               --protective_barrier    --> implant_substrate  [selector alternative]
matrix_phase               --protective_barrier    --> interfacial_layer  [selector alternative]
matrix_phase               --protective_barrier    --> matrix_phase  [selector alternative]
matrix_phase               --protective_barrier    --> package_substrate  [selector alternative]
matrix_phase               --protective_barrier    --> protective_coating  [selector alternative]
matrix_phase               --protective_barrier    --> structural_scaffold  [selector alternative]
matrix_phase               --protective_barrier    --> substrate  [selector alternative]
matrix_phase               --surface_binding       --> corrosive_species
package_substrate          --mechanical_load_transfer--> interfacial_layer
package_substrate          --mechanical_load_transfer--> matrix_phase
package_substrate          --mechanical_load_transfer--> protective_coating
package_substrate          --mechanical_support    --> corrosion_inhibitor
package_substrate          --mechanical_support    --> encapsulation_layer
package_substrate          --mechanical_support    --> interfacial_layer
package_substrate          --mechanical_support    --> matrix_phase
package_substrate          --mechanical_support    --> passivation_layer
package_substrate          --mechanical_support    --> protective_coating
package_substrate          --mechanical_support    --> recognition_interface
package_substrate          --mechanical_support    --> surface_functionalization
passivation_layer          --ionic_transport       --> corrosive_species
passivation_layer          --mass_transport        --> atmosphere
passivation_layer          --mass_transport        --> biological_medium
passivation_layer          --mass_transport        --> test_medium
passivation_layer          --mechanical_support    --> corrosion_inhibitor
passivation_layer          --mechanical_support    --> encapsulation_layer
passivation_layer          --mechanical_support    --> interfacial_layer
passivation_layer          --mechanical_support    --> matrix_phase
passivation_layer          --mechanical_support    --> protective_coating
passivation_layer          --mechanical_support    --> surface_functionalization
passivation_layer          --phase_contact         --> atmosphere
passivation_layer          --phase_contact         --> biological_medium
passivation_layer          --phase_contact         --> corrosive_species
passivation_layer          --phase_contact         --> test_medium
passivation_layer          --protective_barrier    --> flexible_substrate
passivation_layer          --protective_barrier    --> implant_substrate
passivation_layer          --protective_barrier    --> interfacial_layer
passivation_layer          --protective_barrier    --> matrix_phase
passivation_layer          --protective_barrier    --> package_substrate
passivation_layer          --protective_barrier    --> protective_coating
passivation_layer          --protective_barrier    --> structural_scaffold
passivation_layer          --protective_barrier    --> substrate
passivation_layer          --surface_binding       --> corrosive_species
protective_coating         --ionic_transport       --> corrosive_species
protective_coating         --mass_transport        --> atmosphere
protective_coating         --mass_transport        --> biological_medium
protective_coating         --mass_transport        --> corrosive_species
protective_coating         --mass_transport        --> test_medium
protective_coating         --mechanical_load_transfer--> interfacial_layer
protective_coating         --mechanical_load_transfer--> matrix_phase
protective_coating         --mechanical_support    --> corrosion_inhibitor
protective_coating         --mechanical_support    --> encapsulation_layer
protective_coating         --mechanical_support    --> interfacial_layer
protective_coating         --mechanical_support    --> matrix_phase
protective_coating         --mechanical_support    --> recognition_interface
protective_coating         --mechanical_support    --> surface_functionalization
protective_coating         --phase_contact         --> atmosphere
protective_coating         --phase_contact         --> biological_medium
protective_coating         --phase_contact         --> corrosive_species
protective_coating         --phase_contact         --> test_medium
protective_coating         --protective_barrier    --> flexible_substrate  [selector alternative]
protective_coating         --protective_barrier    --> implant_substrate  [selector alternative]
protective_coating         --protective_barrier    --> interfacial_layer  [selector alternative]
protective_coating         --protective_barrier    --> matrix_phase  [selector alternative]
protective_coating         --protective_barrier    --> package_substrate  [selector alternative]
protective_coating         --protective_barrier    --> protective_coating  [selector alternative]
protective_coating         --protective_barrier    --> structural_scaffold  [selector alternative]
protective_coating         --protective_barrier    --> substrate  [selector alternative]
protective_coating         --surface_binding       --> corrosive_species
recognition_interface      --phase_contact         --> atmosphere
recognition_interface      --phase_contact         --> biological_medium
recognition_interface      --phase_contact         --> corrosive_species
recognition_interface      --phase_contact         --> test_medium
recognition_interface      --protective_barrier    --> flexible_substrate
recognition_interface      --protective_barrier    --> implant_substrate
recognition_interface      --protective_barrier    --> interfacial_layer
recognition_interface      --protective_barrier    --> matrix_phase
recognition_interface      --protective_barrier    --> package_substrate
recognition_interface      --protective_barrier    --> protective_coating
recognition_interface      --protective_barrier    --> structural_scaffold
recognition_interface      --protective_barrier    --> substrate
structural_scaffold        --mechanical_load_transfer--> interfacial_layer
structural_scaffold        --mechanical_load_transfer--> matrix_phase
structural_scaffold        --mechanical_load_transfer--> protective_coating
structural_scaffold        --mechanical_support    --> corrosion_inhibitor
structural_scaffold        --mechanical_support    --> encapsulation_layer
structural_scaffold        --mechanical_support    --> interfacial_layer
structural_scaffold        --mechanical_support    --> matrix_phase
structural_scaffold        --mechanical_support    --> passivation_layer
structural_scaffold        --mechanical_support    --> protective_coating
structural_scaffold        --mechanical_support    --> recognition_interface
structural_scaffold        --mechanical_support    --> surface_functionalization
substrate                  --mechanical_load_transfer--> interfacial_layer
substrate                  --mechanical_load_transfer--> matrix_phase
substrate                  --mechanical_load_transfer--> protective_coating
substrate                  --mechanical_support    --> corrosion_inhibitor
substrate                  --mechanical_support    --> encapsulation_layer
substrate                  --mechanical_support    --> interfacial_layer
substrate                  --mechanical_support    --> matrix_phase
substrate                  --mechanical_support    --> passivation_layer
substrate                  --mechanical_support    --> protective_coating
substrate                  --mechanical_support    --> recognition_interface
substrate                  --mechanical_support    --> surface_functionalization
surface_functionalization  --ionic_transport       --> corrosive_species
surface_functionalization  --mass_transport        --> atmosphere
surface_functionalization  --mass_transport        --> biological_medium
surface_functionalization  --mass_transport        --> corrosive_species
surface_functionalization  --mass_transport        --> test_medium
surface_functionalization  --phase_contact         --> atmosphere
surface_functionalization  --phase_contact         --> biological_medium
surface_functionalization  --phase_contact         --> corrosive_species
surface_functionalization  --phase_contact         --> test_medium
surface_functionalization  --protective_barrier    --> flexible_substrate
surface_functionalization  --protective_barrier    --> implant_substrate
surface_functionalization  --protective_barrier    --> interfacial_layer
surface_functionalization  --protective_barrier    --> matrix_phase
surface_functionalization  --protective_barrier    --> package_substrate
surface_functionalization  --protective_barrier    --> protective_coating
surface_functionalization  --protective_barrier    --> structural_scaffold
surface_functionalization  --protective_barrier    --> substrate
surface_functionalization  --surface_binding       --> corrosive_species
surfactant                 --constituent_of        --> corrosion_inhibitor
surfactant                 --constituent_of        --> encapsulation_layer
surfactant                 --constituent_of        --> interfacial_layer
surfactant                 --constituent_of        --> matrix_phase
surfactant                 --constituent_of        --> passivation_layer
surfactant                 --constituent_of        --> protective_coating
surfactant                 --constituent_of        --> surface_functionalization
test_medium                --mass_transport        --> corrosive_species
```

#### `functionalized_surface`

Required coarse roles `['support', 'recognition_interface']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `mechanical_support`

Any-of relation groups: {`surface_binding`, `protective_barrier`, `phase_contact`}

**Roles 42**: `adsorbate` · `adsorbent_phase` · `antibody` · `antimicrobial_active` · `aptamer` · `atmosphere` · `binder` · `binding_site` · `biointerface_layer` · `biological_medium` · `chelator` · `contaminant` · `corrosive_species` · `crosslinker` · `defect_site` · `detect_target` · `dopant` · `encapsulation_layer` · `enzyme` · `filler_phase` · `flexible_substrate` · `guest_species` · `host_cavity` · `implant_substrate` · `imprinted_site` · `interfacial_layer` · `ligand` · `lubricant_medium` · `matrix_phase` · `package_substrate` · `passivation_layer` · `probe` · `protective_coating` · `receptor` · `recognition_interface` · `structural_scaffold` · `substrate` · `support` · `surface_functionalization` · `surfactant` · `target_organism` · `test_medium`

**Edges 1129**

```
adsorbent_phase            --constituent_of        --> encapsulation_layer
adsorbent_phase            --constituent_of        --> interfacial_layer
adsorbent_phase            --constituent_of        --> matrix_phase
adsorbent_phase            --constituent_of        --> passivation_layer
adsorbent_phase            --constituent_of        --> protective_coating
adsorbent_phase            --ionic_transport       --> adsorbate
adsorbent_phase            --ionic_transport       --> contaminant
adsorbent_phase            --ionic_transport       --> corrosive_species
adsorbent_phase            --ionic_transport       --> detect_target
adsorbent_phase            --mass_transport        --> adsorbate
adsorbent_phase            --mass_transport        --> atmosphere
adsorbent_phase            --mass_transport        --> biological_medium
adsorbent_phase            --mass_transport        --> contaminant
adsorbent_phase            --mass_transport        --> corrosive_species
adsorbent_phase            --mass_transport        --> detect_target
adsorbent_phase            --mass_transport        --> guest_species
adsorbent_phase            --mass_transport        --> lubricant_medium
adsorbent_phase            --mass_transport        --> target_organism
adsorbent_phase            --mass_transport        --> test_medium
adsorbent_phase            --mechanical_load_transfer--> flexible_substrate
adsorbent_phase            --mechanical_load_transfer--> implant_substrate
adsorbent_phase            --mechanical_load_transfer--> interfacial_layer
adsorbent_phase            --mechanical_load_transfer--> matrix_phase
adsorbent_phase            --mechanical_load_transfer--> package_substrate
adsorbent_phase            --mechanical_load_transfer--> protective_coating
adsorbent_phase            --mechanical_load_transfer--> structural_scaffold
adsorbent_phase            --mechanical_load_transfer--> substrate
adsorbent_phase            --mechanical_support    --> antibody
adsorbent_phase            --mechanical_support    --> aptamer
adsorbent_phase            --mechanical_support    --> binding_site
adsorbent_phase            --mechanical_support    --> biointerface_layer
adsorbent_phase            --mechanical_support    --> chelator
adsorbent_phase            --mechanical_support    --> enzyme
adsorbent_phase            --mechanical_support    --> host_cavity
adsorbent_phase            --mechanical_support    --> imprinted_site
adsorbent_phase            --mechanical_support    --> ligand
adsorbent_phase            --mechanical_support    --> probe
adsorbent_phase            --mechanical_support    --> receptor
adsorbent_phase            --mechanical_support    --> surface_functionalization
adsorbent_phase            --phase_contact         --> adsorbate
adsorbent_phase            --phase_contact         --> atmosphere
adsorbent_phase            --phase_contact         --> biological_medium
adsorbent_phase            --phase_contact         --> contaminant
adsorbent_phase            --phase_contact         --> corrosive_species
adsorbent_phase            --phase_contact         --> detect_target
adsorbent_phase            --phase_contact         --> guest_species
adsorbent_phase            --phase_contact         --> lubricant_medium
adsorbent_phase            --phase_contact         --> target_organism
adsorbent_phase            --phase_contact         --> test_medium
adsorbent_phase            --surface_binding       --> adsorbate
adsorbent_phase            --surface_binding       --> contaminant
adsorbent_phase            --surface_binding       --> corrosive_species
adsorbent_phase            --surface_binding       --> detect_target
adsorbent_phase            --surface_binding       --> guest_species
adsorbent_phase            --surface_binding       --> target_organism
antibody                   --constituent_of        --> adsorbent_phase
antibody                   --constituent_of        --> biointerface_layer
antibody                   --constituent_of        --> surface_functionalization
antibody                   --ionic_transport       --> adsorbate
antibody                   --ionic_transport       --> contaminant
antibody                   --ionic_transport       --> corrosive_species
antibody                   --ionic_transport       --> detect_target
antibody                   --mass_transport        --> adsorbate
antibody                   --mass_transport        --> atmosphere
antibody                   --mass_transport        --> biological_medium
antibody                   --mass_transport        --> contaminant
antibody                   --mass_transport        --> corrosive_species
antibody                   --mass_transport        --> detect_target
antibody                   --mass_transport        --> guest_species
antibody                   --mass_transport        --> lubricant_medium
antibody                   --mass_transport        --> target_organism
antibody                   --mass_transport        --> test_medium
antibody                   --phase_contact         --> adsorbate
antibody                   --phase_contact         --> atmosphere
antibody                   --phase_contact         --> biological_medium
antibody                   --phase_contact         --> contaminant
antibody                   --phase_contact         --> corrosive_species
antibody                   --phase_contact         --> detect_target
antibody                   --phase_contact         --> guest_species
antibody                   --phase_contact         --> lubricant_medium
antibody                   --phase_contact         --> target_organism
antibody                   --phase_contact         --> test_medium
antibody                   --protective_barrier    --> adsorbent_phase
antibody                   --protective_barrier    --> antimicrobial_active
antibody                   --protective_barrier    --> flexible_substrate
antibody                   --protective_barrier    --> implant_substrate
antibody                   --protective_barrier    --> interfacial_layer
antibody                   --protective_barrier    --> matrix_phase
antibody                   --protective_barrier    --> package_substrate
antibody                   --protective_barrier    --> protective_coating
antibody                   --protective_barrier    --> structural_scaffold
antibody                   --protective_barrier    --> substrate
antibody                   --surface_binding       --> adsorbate
antibody                   --surface_binding       --> contaminant
antibody                   --surface_binding       --> corrosive_species
antibody                   --surface_binding       --> detect_target
antibody                   --surface_binding       --> guest_species
antibody                   --surface_binding       --> target_organism
antimicrobial_active       --constituent_of        --> encapsulation_layer
antimicrobial_active       --constituent_of        --> interfacial_layer
antimicrobial_active       --constituent_of        --> matrix_phase
antimicrobial_active       --constituent_of        --> passivation_layer
antimicrobial_active       --constituent_of        --> protective_coating
antimicrobial_active       --ionic_transport       --> adsorbate
antimicrobial_active       --ionic_transport       --> contaminant
antimicrobial_active       --ionic_transport       --> corrosive_species
antimicrobial_active       --ionic_transport       --> detect_target
antimicrobial_active       --mass_transport        --> adsorbate
antimicrobial_active       --mass_transport        --> atmosphere
antimicrobial_active       --mass_transport        --> biological_medium
antimicrobial_active       --mass_transport        --> contaminant
antimicrobial_active       --mass_transport        --> corrosive_species
antimicrobial_active       --mass_transport        --> detect_target
antimicrobial_active       --mass_transport        --> guest_species
antimicrobial_active       --mass_transport        --> lubricant_medium
antimicrobial_active       --mass_transport        --> target_organism
antimicrobial_active       --mass_transport        --> test_medium
antimicrobial_active       --mechanical_load_transfer--> flexible_substrate
antimicrobial_active       --mechanical_load_transfer--> implant_substrate
antimicrobial_active       --mechanical_load_transfer--> interfacial_layer
antimicrobial_active       --mechanical_load_transfer--> matrix_phase
antimicrobial_active       --mechanical_load_transfer--> package_substrate
antimicrobial_active       --mechanical_load_transfer--> protective_coating
antimicrobial_active       --mechanical_load_transfer--> structural_scaffold
antimicrobial_active       --mechanical_load_transfer--> substrate
antimicrobial_active       --mechanical_support    --> antibody
antimicrobial_active       --mechanical_support    --> aptamer
antimicrobial_active       --mechanical_support    --> binding_site
antimicrobial_active       --mechanical_support    --> biointerface_layer
antimicrobial_active       --mechanical_support    --> chelator
antimicrobial_active       --mechanical_support    --> enzyme
antimicrobial_active       --mechanical_support    --> host_cavity
antimicrobial_active       --mechanical_support    --> imprinted_site
antimicrobial_active       --mechanical_support    --> ligand
antimicrobial_active       --mechanical_support    --> probe
antimicrobial_active       --mechanical_support    --> receptor
antimicrobial_active       --mechanical_support    --> surface_functionalization
antimicrobial_active       --phase_contact         --> adsorbate
antimicrobial_active       --phase_contact         --> atmosphere
antimicrobial_active       --phase_contact         --> biological_medium
antimicrobial_active       --phase_contact         --> contaminant
antimicrobial_active       --phase_contact         --> corrosive_species
antimicrobial_active       --phase_contact         --> detect_target
antimicrobial_active       --phase_contact         --> guest_species
antimicrobial_active       --phase_contact         --> lubricant_medium
antimicrobial_active       --phase_contact         --> target_organism
antimicrobial_active       --phase_contact         --> test_medium
antimicrobial_active       --surface_binding       --> adsorbate
antimicrobial_active       --surface_binding       --> contaminant
antimicrobial_active       --surface_binding       --> corrosive_species
antimicrobial_active       --surface_binding       --> detect_target
antimicrobial_active       --surface_binding       --> guest_species
antimicrobial_active       --surface_binding       --> target_organism
aptamer                    --constituent_of        --> adsorbent_phase
aptamer                    --constituent_of        --> biointerface_layer
aptamer                    --constituent_of        --> surface_functionalization
aptamer                    --ionic_transport       --> adsorbate
aptamer                    --ionic_transport       --> contaminant
aptamer                    --ionic_transport       --> corrosive_species
aptamer                    --ionic_transport       --> detect_target
aptamer                    --mass_transport        --> adsorbate
aptamer                    --mass_transport        --> atmosphere
aptamer                    --mass_transport        --> biological_medium
aptamer                    --mass_transport        --> contaminant
aptamer                    --mass_transport        --> corrosive_species
aptamer                    --mass_transport        --> detect_target
aptamer                    --mass_transport        --> guest_species
aptamer                    --mass_transport        --> lubricant_medium
aptamer                    --mass_transport        --> target_organism
aptamer                    --mass_transport        --> test_medium
aptamer                    --phase_contact         --> adsorbate
aptamer                    --phase_contact         --> atmosphere
aptamer                    --phase_contact         --> biological_medium
aptamer                    --phase_contact         --> contaminant
aptamer                    --phase_contact         --> corrosive_species
aptamer                    --phase_contact         --> detect_target
aptamer                    --phase_contact         --> guest_species
aptamer                    --phase_contact         --> lubricant_medium
aptamer                    --phase_contact         --> target_organism
aptamer                    --phase_contact         --> test_medium
aptamer                    --protective_barrier    --> adsorbent_phase
aptamer                    --protective_barrier    --> antimicrobial_active
aptamer                    --protective_barrier    --> flexible_substrate
aptamer                    --protective_barrier    --> implant_substrate
aptamer                    --protective_barrier    --> interfacial_layer
aptamer                    --protective_barrier    --> matrix_phase
aptamer                    --protective_barrier    --> package_substrate
aptamer                    --protective_barrier    --> protective_coating
aptamer                    --protective_barrier    --> structural_scaffold
aptamer                    --protective_barrier    --> substrate
aptamer                    --surface_binding       --> adsorbate
aptamer                    --surface_binding       --> contaminant
aptamer                    --surface_binding       --> corrosive_species
aptamer                    --surface_binding       --> detect_target
aptamer                    --surface_binding       --> guest_species
aptamer                    --surface_binding       --> target_organism
atmosphere                 --mass_transport        --> adsorbate
atmosphere                 --mass_transport        --> contaminant
atmosphere                 --mass_transport        --> corrosive_species
atmosphere                 --mass_transport        --> detect_target
atmosphere                 --mass_transport        --> guest_species
atmosphere                 --mass_transport        --> target_organism
binder                     --constituent_of        --> adsorbent_phase
binder                     --constituent_of        --> antibody
binder                     --constituent_of        --> antimicrobial_active
binder                     --constituent_of        --> aptamer
binder                     --constituent_of        --> binding_site
binder                     --constituent_of        --> biointerface_layer
binder                     --constituent_of        --> chelator
binder                     --constituent_of        --> encapsulation_layer
binder                     --constituent_of        --> enzyme
binder                     --constituent_of        --> host_cavity
binder                     --constituent_of        --> imprinted_site
binder                     --constituent_of        --> interfacial_layer
binder                     --constituent_of        --> ligand
binder                     --constituent_of        --> matrix_phase
binder                     --constituent_of        --> passivation_layer
binder                     --constituent_of        --> probe
binder                     --constituent_of        --> protective_coating
binder                     --constituent_of        --> receptor
binder                     --constituent_of        --> surface_functionalization
binding_site               --constituent_of        --> adsorbent_phase
binding_site               --constituent_of        --> biointerface_layer
binding_site               --constituent_of        --> surface_functionalization
binding_site               --ionic_transport       --> adsorbate
binding_site               --ionic_transport       --> contaminant
binding_site               --ionic_transport       --> corrosive_species
binding_site               --ionic_transport       --> detect_target
binding_site               --mass_transport        --> adsorbate
binding_site               --mass_transport        --> atmosphere
binding_site               --mass_transport        --> biological_medium
binding_site               --mass_transport        --> contaminant
binding_site               --mass_transport        --> corrosive_species
binding_site               --mass_transport        --> detect_target
binding_site               --mass_transport        --> guest_species
binding_site               --mass_transport        --> lubricant_medium
binding_site               --mass_transport        --> target_organism
binding_site               --mass_transport        --> test_medium
binding_site               --phase_contact         --> adsorbate
binding_site               --phase_contact         --> atmosphere
binding_site               --phase_contact         --> biological_medium
binding_site               --phase_contact         --> contaminant
binding_site               --phase_contact         --> corrosive_species
binding_site               --phase_contact         --> detect_target
binding_site               --phase_contact         --> guest_species
binding_site               --phase_contact         --> lubricant_medium
binding_site               --phase_contact         --> target_organism
binding_site               --phase_contact         --> test_medium
binding_site               --protective_barrier    --> adsorbent_phase
binding_site               --protective_barrier    --> antimicrobial_active
binding_site               --protective_barrier    --> flexible_substrate
binding_site               --protective_barrier    --> implant_substrate
binding_site               --protective_barrier    --> interfacial_layer
binding_site               --protective_barrier    --> matrix_phase
binding_site               --protective_barrier    --> package_substrate
binding_site               --protective_barrier    --> protective_coating
binding_site               --protective_barrier    --> structural_scaffold
binding_site               --protective_barrier    --> substrate
binding_site               --surface_binding       --> adsorbate
binding_site               --surface_binding       --> contaminant
binding_site               --surface_binding       --> corrosive_species
binding_site               --surface_binding       --> detect_target
binding_site               --surface_binding       --> guest_species
binding_site               --surface_binding       --> target_organism
biointerface_layer         --ionic_transport       --> adsorbate
biointerface_layer         --ionic_transport       --> contaminant
biointerface_layer         --ionic_transport       --> corrosive_species
biointerface_layer         --ionic_transport       --> detect_target
biointerface_layer         --mass_transport        --> adsorbate
biointerface_layer         --mass_transport        --> atmosphere
biointerface_layer         --mass_transport        --> biological_medium
biointerface_layer         --mass_transport        --> contaminant
biointerface_layer         --mass_transport        --> corrosive_species
biointerface_layer         --mass_transport        --> detect_target
biointerface_layer         --mass_transport        --> guest_species
biointerface_layer         --mass_transport        --> lubricant_medium
biointerface_layer         --mass_transport        --> target_organism
biointerface_layer         --mass_transport        --> test_medium
biointerface_layer         --phase_contact         --> adsorbate
biointerface_layer         --phase_contact         --> atmosphere
biointerface_layer         --phase_contact         --> biological_medium
biointerface_layer         --phase_contact         --> contaminant
biointerface_layer         --phase_contact         --> corrosive_species
biointerface_layer         --phase_contact         --> detect_target
biointerface_layer         --phase_contact         --> guest_species
biointerface_layer         --phase_contact         --> lubricant_medium
biointerface_layer         --phase_contact         --> target_organism
biointerface_layer         --phase_contact         --> test_medium
biointerface_layer         --protective_barrier    --> adsorbent_phase
biointerface_layer         --protective_barrier    --> antimicrobial_active
biointerface_layer         --protective_barrier    --> flexible_substrate
biointerface_layer         --protective_barrier    --> implant_substrate
biointerface_layer         --protective_barrier    --> interfacial_layer
biointerface_layer         --protective_barrier    --> matrix_phase
biointerface_layer         --protective_barrier    --> package_substrate
biointerface_layer         --protective_barrier    --> protective_coating
biointerface_layer         --protective_barrier    --> structural_scaffold
biointerface_layer         --protective_barrier    --> substrate
biointerface_layer         --surface_binding       --> adsorbate
biointerface_layer         --surface_binding       --> contaminant
biointerface_layer         --surface_binding       --> corrosive_species
biointerface_layer         --surface_binding       --> detect_target
biointerface_layer         --surface_binding       --> guest_species
biointerface_layer         --surface_binding       --> target_organism
biological_medium          --mass_transport        --> adsorbate
biological_medium          --mass_transport        --> contaminant
biological_medium          --mass_transport        --> corrosive_species
biological_medium          --mass_transport        --> detect_target
biological_medium          --mass_transport        --> guest_species
biological_medium          --mass_transport        --> target_organism
chelator                   --constituent_of        --> adsorbent_phase
chelator                   --constituent_of        --> biointerface_layer
chelator                   --constituent_of        --> surface_functionalization
chelator                   --ionic_transport       --> adsorbate
chelator                   --ionic_transport       --> contaminant
chelator                   --ionic_transport       --> corrosive_species
chelator                   --ionic_transport       --> detect_target
chelator                   --mass_transport        --> adsorbate
chelator                   --mass_transport        --> atmosphere
chelator                   --mass_transport        --> biological_medium
chelator                   --mass_transport        --> contaminant
chelator                   --mass_transport        --> corrosive_species
chelator                   --mass_transport        --> detect_target
chelator                   --mass_transport        --> guest_species
chelator                   --mass_transport        --> lubricant_medium
chelator                   --mass_transport        --> target_organism
chelator                   --mass_transport        --> test_medium
chelator                   --phase_contact         --> adsorbate
chelator                   --phase_contact         --> atmosphere
chelator                   --phase_contact         --> biological_medium
chelator                   --phase_contact         --> contaminant
chelator                   --phase_contact         --> corrosive_species
chelator                   --phase_contact         --> detect_target
chelator                   --phase_contact         --> guest_species
chelator                   --phase_contact         --> lubricant_medium
chelator                   --phase_contact         --> target_organism
chelator                   --phase_contact         --> test_medium
chelator                   --protective_barrier    --> adsorbent_phase
chelator                   --protective_barrier    --> antimicrobial_active
chelator                   --protective_barrier    --> flexible_substrate
chelator                   --protective_barrier    --> implant_substrate
chelator                   --protective_barrier    --> interfacial_layer
chelator                   --protective_barrier    --> matrix_phase
chelator                   --protective_barrier    --> package_substrate
chelator                   --protective_barrier    --> protective_coating
chelator                   --protective_barrier    --> structural_scaffold
chelator                   --protective_barrier    --> substrate
chelator                   --surface_binding       --> adsorbate
chelator                   --surface_binding       --> contaminant
chelator                   --surface_binding       --> corrosive_species
chelator                   --surface_binding       --> detect_target
chelator                   --surface_binding       --> guest_species
chelator                   --surface_binding       --> target_organism
crosslinker                --constituent_of        --> adsorbent_phase
crosslinker                --constituent_of        --> antibody
crosslinker                --constituent_of        --> antimicrobial_active
crosslinker                --constituent_of        --> aptamer
crosslinker                --constituent_of        --> binding_site
crosslinker                --constituent_of        --> biointerface_layer
crosslinker                --constituent_of        --> chelator
crosslinker                --constituent_of        --> encapsulation_layer
crosslinker                --constituent_of        --> enzyme
crosslinker                --constituent_of        --> host_cavity
crosslinker                --constituent_of        --> imprinted_site
crosslinker                --constituent_of        --> interfacial_layer
crosslinker                --constituent_of        --> ligand
crosslinker                --constituent_of        --> matrix_phase
crosslinker                --constituent_of        --> passivation_layer
crosslinker                --constituent_of        --> probe
crosslinker                --constituent_of        --> protective_coating
crosslinker                --constituent_of        --> receptor
crosslinker                --constituent_of        --> surface_functionalization
defect_site                --constituent_of        --> adsorbent_phase
defect_site                --constituent_of        --> antibody
defect_site                --constituent_of        --> antimicrobial_active
defect_site                --constituent_of        --> aptamer
defect_site                --constituent_of        --> binding_site
defect_site                --constituent_of        --> biointerface_layer
defect_site                --constituent_of        --> chelator
defect_site                --constituent_of        --> encapsulation_layer
defect_site                --constituent_of        --> enzyme
defect_site                --constituent_of        --> host_cavity
defect_site                --constituent_of        --> imprinted_site
defect_site                --constituent_of        --> interfacial_layer
defect_site                --constituent_of        --> ligand
defect_site                --constituent_of        --> matrix_phase
defect_site                --constituent_of        --> passivation_layer
defect_site                --constituent_of        --> probe
defect_site                --constituent_of        --> protective_coating
defect_site                --constituent_of        --> receptor
defect_site                --constituent_of        --> surface_functionalization
dopant                     --constituent_of        --> adsorbent_phase
dopant                     --constituent_of        --> antibody
dopant                     --constituent_of        --> antimicrobial_active
dopant                     --constituent_of        --> aptamer
dopant                     --constituent_of        --> binding_site
dopant                     --constituent_of        --> biointerface_layer
dopant                     --constituent_of        --> chelator
dopant                     --constituent_of        --> encapsulation_layer
dopant                     --constituent_of        --> enzyme
dopant                     --constituent_of        --> host_cavity
dopant                     --constituent_of        --> imprinted_site
dopant                     --constituent_of        --> interfacial_layer
dopant                     --constituent_of        --> ligand
dopant                     --constituent_of        --> matrix_phase
dopant                     --constituent_of        --> passivation_layer
dopant                     --constituent_of        --> probe
dopant                     --constituent_of        --> protective_coating
dopant                     --constituent_of        --> receptor
dopant                     --constituent_of        --> surface_functionalization
encapsulation_layer        --ionic_transport       --> adsorbate
encapsulation_layer        --ionic_transport       --> contaminant
encapsulation_layer        --ionic_transport       --> corrosive_species
encapsulation_layer        --ionic_transport       --> detect_target
encapsulation_layer        --mass_transport        --> atmosphere
encapsulation_layer        --mass_transport        --> biological_medium
encapsulation_layer        --mass_transport        --> lubricant_medium
encapsulation_layer        --mass_transport        --> test_medium
encapsulation_layer        --mechanical_support    --> antibody
encapsulation_layer        --mechanical_support    --> aptamer
encapsulation_layer        --mechanical_support    --> binding_site
encapsulation_layer        --mechanical_support    --> biointerface_layer
encapsulation_layer        --mechanical_support    --> chelator
encapsulation_layer        --mechanical_support    --> enzyme
encapsulation_layer        --mechanical_support    --> host_cavity
encapsulation_layer        --mechanical_support    --> imprinted_site
encapsulation_layer        --mechanical_support    --> interfacial_layer
encapsulation_layer        --mechanical_support    --> ligand
encapsulation_layer        --mechanical_support    --> matrix_phase
encapsulation_layer        --mechanical_support    --> passivation_layer
encapsulation_layer        --mechanical_support    --> probe
encapsulation_layer        --mechanical_support    --> protective_coating
encapsulation_layer        --mechanical_support    --> receptor
encapsulation_layer        --mechanical_support    --> surface_functionalization
encapsulation_layer        --phase_contact         --> adsorbate
encapsulation_layer        --phase_contact         --> atmosphere
encapsulation_layer        --phase_contact         --> biological_medium
encapsulation_layer        --phase_contact         --> contaminant
encapsulation_layer        --phase_contact         --> corrosive_species
encapsulation_layer        --phase_contact         --> detect_target
encapsulation_layer        --phase_contact         --> guest_species
encapsulation_layer        --phase_contact         --> lubricant_medium
encapsulation_layer        --phase_contact         --> target_organism
encapsulation_layer        --phase_contact         --> test_medium
encapsulation_layer        --protective_barrier    --> adsorbent_phase
encapsulation_layer        --protective_barrier    --> antimicrobial_active
encapsulation_layer        --protective_barrier    --> flexible_substrate
encapsulation_layer        --protective_barrier    --> implant_substrate
encapsulation_layer        --protective_barrier    --> interfacial_layer
encapsulation_layer        --protective_barrier    --> matrix_phase
encapsulation_layer        --protective_barrier    --> package_substrate
encapsulation_layer        --protective_barrier    --> protective_coating
encapsulation_layer        --protective_barrier    --> structural_scaffold
encapsulation_layer        --protective_barrier    --> substrate
encapsulation_layer        --surface_binding       --> adsorbate
encapsulation_layer        --surface_binding       --> contaminant
encapsulation_layer        --surface_binding       --> corrosive_species
encapsulation_layer        --surface_binding       --> detect_target
encapsulation_layer        --surface_binding       --> guest_species
encapsulation_layer        --surface_binding       --> target_organism
enzyme                     --constituent_of        --> adsorbent_phase
enzyme                     --constituent_of        --> biointerface_layer
enzyme                     --constituent_of        --> surface_functionalization
enzyme                     --ionic_transport       --> adsorbate
enzyme                     --ionic_transport       --> contaminant
enzyme                     --ionic_transport       --> corrosive_species
enzyme                     --ionic_transport       --> detect_target
enzyme                     --mass_transport        --> adsorbate
enzyme                     --mass_transport        --> atmosphere
enzyme                     --mass_transport        --> biological_medium
enzyme                     --mass_transport        --> contaminant
enzyme                     --mass_transport        --> corrosive_species
enzyme                     --mass_transport        --> detect_target
enzyme                     --mass_transport        --> guest_species
enzyme                     --mass_transport        --> lubricant_medium
enzyme                     --mass_transport        --> target_organism
enzyme                     --mass_transport        --> test_medium
enzyme                     --phase_contact         --> adsorbate
enzyme                     --phase_contact         --> atmosphere
enzyme                     --phase_contact         --> biological_medium
enzyme                     --phase_contact         --> contaminant
enzyme                     --phase_contact         --> corrosive_species
enzyme                     --phase_contact         --> detect_target
enzyme                     --phase_contact         --> guest_species
enzyme                     --phase_contact         --> lubricant_medium
enzyme                     --phase_contact         --> target_organism
enzyme                     --phase_contact         --> test_medium
enzyme                     --protective_barrier    --> adsorbent_phase
enzyme                     --protective_barrier    --> antimicrobial_active
enzyme                     --protective_barrier    --> flexible_substrate
enzyme                     --protective_barrier    --> implant_substrate
enzyme                     --protective_barrier    --> interfacial_layer
enzyme                     --protective_barrier    --> matrix_phase
enzyme                     --protective_barrier    --> package_substrate
enzyme                     --protective_barrier    --> protective_coating
enzyme                     --protective_barrier    --> structural_scaffold
enzyme                     --protective_barrier    --> substrate
enzyme                     --surface_binding       --> adsorbate
enzyme                     --surface_binding       --> contaminant
enzyme                     --surface_binding       --> corrosive_species
enzyme                     --surface_binding       --> detect_target
enzyme                     --surface_binding       --> guest_species
enzyme                     --surface_binding       --> target_organism
filler_phase               --constituent_of        --> encapsulation_layer
filler_phase               --constituent_of        --> matrix_phase
filler_phase               --constituent_of        --> passivation_layer
filler_phase               --constituent_of        --> protective_coating
flexible_substrate         --mechanical_load_transfer--> interfacial_layer
flexible_substrate         --mechanical_load_transfer--> matrix_phase
flexible_substrate         --mechanical_load_transfer--> protective_coating
flexible_substrate         --mechanical_support    --> adsorbent_phase
flexible_substrate         --mechanical_support    --> antibody
flexible_substrate         --mechanical_support    --> antimicrobial_active
flexible_substrate         --mechanical_support    --> aptamer
flexible_substrate         --mechanical_support    --> binding_site
flexible_substrate         --mechanical_support    --> biointerface_layer
flexible_substrate         --mechanical_support    --> chelator
flexible_substrate         --mechanical_support    --> encapsulation_layer
flexible_substrate         --mechanical_support    --> enzyme
flexible_substrate         --mechanical_support    --> host_cavity
flexible_substrate         --mechanical_support    --> imprinted_site
flexible_substrate         --mechanical_support    --> interfacial_layer
flexible_substrate         --mechanical_support    --> ligand
flexible_substrate         --mechanical_support    --> matrix_phase
flexible_substrate         --mechanical_support    --> passivation_layer
flexible_substrate         --mechanical_support    --> probe
flexible_substrate         --mechanical_support    --> protective_coating
flexible_substrate         --mechanical_support    --> receptor
flexible_substrate         --mechanical_support    --> recognition_interface
flexible_substrate         --mechanical_support    --> surface_functionalization
host_cavity                --constituent_of        --> adsorbent_phase
host_cavity                --constituent_of        --> biointerface_layer
host_cavity                --constituent_of        --> surface_functionalization
host_cavity                --ionic_transport       --> adsorbate
host_cavity                --ionic_transport       --> contaminant
host_cavity                --ionic_transport       --> corrosive_species
host_cavity                --ionic_transport       --> detect_target
host_cavity                --mass_transport        --> adsorbate
host_cavity                --mass_transport        --> atmosphere
host_cavity                --mass_transport        --> biological_medium
host_cavity                --mass_transport        --> contaminant
host_cavity                --mass_transport        --> corrosive_species
host_cavity                --mass_transport        --> detect_target
host_cavity                --mass_transport        --> guest_species
host_cavity                --mass_transport        --> lubricant_medium
host_cavity                --mass_transport        --> target_organism
host_cavity                --mass_transport        --> test_medium
host_cavity                --phase_contact         --> adsorbate
host_cavity                --phase_contact         --> atmosphere
host_cavity                --phase_contact         --> biological_medium
host_cavity                --phase_contact         --> contaminant
host_cavity                --phase_contact         --> corrosive_species
host_cavity                --phase_contact         --> detect_target
host_cavity                --phase_contact         --> guest_species
host_cavity                --phase_contact         --> lubricant_medium
host_cavity                --phase_contact         --> target_organism
host_cavity                --phase_contact         --> test_medium
host_cavity                --protective_barrier    --> adsorbent_phase
host_cavity                --protective_barrier    --> antimicrobial_active
host_cavity                --protective_barrier    --> flexible_substrate
host_cavity                --protective_barrier    --> implant_substrate
host_cavity                --protective_barrier    --> interfacial_layer
host_cavity                --protective_barrier    --> matrix_phase
host_cavity                --protective_barrier    --> package_substrate
host_cavity                --protective_barrier    --> protective_coating
host_cavity                --protective_barrier    --> structural_scaffold
host_cavity                --protective_barrier    --> substrate
host_cavity                --surface_binding       --> adsorbate
host_cavity                --surface_binding       --> contaminant
host_cavity                --surface_binding       --> corrosive_species
host_cavity                --surface_binding       --> detect_target
host_cavity                --surface_binding       --> guest_species
host_cavity                --surface_binding       --> target_organism
implant_substrate          --mechanical_load_transfer--> interfacial_layer
implant_substrate          --mechanical_load_transfer--> matrix_phase
implant_substrate          --mechanical_load_transfer--> protective_coating
implant_substrate          --mechanical_support    --> adsorbent_phase
implant_substrate          --mechanical_support    --> antibody
implant_substrate          --mechanical_support    --> antimicrobial_active
implant_substrate          --mechanical_support    --> aptamer
implant_substrate          --mechanical_support    --> binding_site
implant_substrate          --mechanical_support    --> biointerface_layer
implant_substrate          --mechanical_support    --> chelator
implant_substrate          --mechanical_support    --> encapsulation_layer
implant_substrate          --mechanical_support    --> enzyme
implant_substrate          --mechanical_support    --> host_cavity
implant_substrate          --mechanical_support    --> imprinted_site
implant_substrate          --mechanical_support    --> interfacial_layer
implant_substrate          --mechanical_support    --> ligand
implant_substrate          --mechanical_support    --> matrix_phase
implant_substrate          --mechanical_support    --> passivation_layer
implant_substrate          --mechanical_support    --> probe
implant_substrate          --mechanical_support    --> protective_coating
implant_substrate          --mechanical_support    --> receptor
implant_substrate          --mechanical_support    --> recognition_interface
implant_substrate          --mechanical_support    --> surface_functionalization
imprinted_site             --constituent_of        --> adsorbent_phase
imprinted_site             --constituent_of        --> biointerface_layer
imprinted_site             --constituent_of        --> surface_functionalization
imprinted_site             --ionic_transport       --> adsorbate
imprinted_site             --ionic_transport       --> contaminant
imprinted_site             --ionic_transport       --> corrosive_species
imprinted_site             --ionic_transport       --> detect_target
imprinted_site             --mass_transport        --> adsorbate
imprinted_site             --mass_transport        --> atmosphere
imprinted_site             --mass_transport        --> biological_medium
imprinted_site             --mass_transport        --> contaminant
imprinted_site             --mass_transport        --> corrosive_species
imprinted_site             --mass_transport        --> detect_target
imprinted_site             --mass_transport        --> guest_species
imprinted_site             --mass_transport        --> lubricant_medium
imprinted_site             --mass_transport        --> target_organism
imprinted_site             --mass_transport        --> test_medium
imprinted_site             --phase_contact         --> adsorbate
imprinted_site             --phase_contact         --> atmosphere
imprinted_site             --phase_contact         --> biological_medium
imprinted_site             --phase_contact         --> contaminant
imprinted_site             --phase_contact         --> corrosive_species
imprinted_site             --phase_contact         --> detect_target
imprinted_site             --phase_contact         --> guest_species
imprinted_site             --phase_contact         --> lubricant_medium
imprinted_site             --phase_contact         --> target_organism
imprinted_site             --phase_contact         --> test_medium
imprinted_site             --protective_barrier    --> adsorbent_phase
imprinted_site             --protective_barrier    --> antimicrobial_active
imprinted_site             --protective_barrier    --> flexible_substrate
imprinted_site             --protective_barrier    --> implant_substrate
imprinted_site             --protective_barrier    --> interfacial_layer
imprinted_site             --protective_barrier    --> matrix_phase
imprinted_site             --protective_barrier    --> package_substrate
imprinted_site             --protective_barrier    --> protective_coating
imprinted_site             --protective_barrier    --> structural_scaffold
imprinted_site             --protective_barrier    --> substrate
imprinted_site             --surface_binding       --> adsorbate
imprinted_site             --surface_binding       --> contaminant
imprinted_site             --surface_binding       --> corrosive_species
imprinted_site             --surface_binding       --> detect_target
imprinted_site             --surface_binding       --> guest_species
imprinted_site             --surface_binding       --> target_organism
interfacial_layer          --constituent_of        --> encapsulation_layer
interfacial_layer          --constituent_of        --> matrix_phase
interfacial_layer          --constituent_of        --> passivation_layer
interfacial_layer          --constituent_of        --> protective_coating
interfacial_layer          --ionic_transport       --> adsorbate
interfacial_layer          --ionic_transport       --> contaminant
interfacial_layer          --ionic_transport       --> corrosive_species
interfacial_layer          --ionic_transport       --> detect_target
interfacial_layer          --mass_transport        --> adsorbate
interfacial_layer          --mass_transport        --> atmosphere
interfacial_layer          --mass_transport        --> biological_medium
interfacial_layer          --mass_transport        --> contaminant
interfacial_layer          --mass_transport        --> corrosive_species
interfacial_layer          --mass_transport        --> detect_target
interfacial_layer          --mass_transport        --> guest_species
interfacial_layer          --mass_transport        --> lubricant_medium
interfacial_layer          --mass_transport        --> target_organism
interfacial_layer          --mass_transport        --> test_medium
interfacial_layer          --mechanical_load_transfer--> matrix_phase
interfacial_layer          --mechanical_support    --> adsorbent_phase
interfacial_layer          --mechanical_support    --> antibody
interfacial_layer          --mechanical_support    --> antimicrobial_active
interfacial_layer          --mechanical_support    --> aptamer
interfacial_layer          --mechanical_support    --> binding_site
interfacial_layer          --mechanical_support    --> biointerface_layer
interfacial_layer          --mechanical_support    --> chelator
interfacial_layer          --mechanical_support    --> encapsulation_layer
interfacial_layer          --mechanical_support    --> enzyme
interfacial_layer          --mechanical_support    --> host_cavity
interfacial_layer          --mechanical_support    --> imprinted_site
interfacial_layer          --mechanical_support    --> ligand
interfacial_layer          --mechanical_support    --> matrix_phase
interfacial_layer          --mechanical_support    --> probe
interfacial_layer          --mechanical_support    --> protective_coating
interfacial_layer          --mechanical_support    --> receptor
interfacial_layer          --mechanical_support    --> recognition_interface
interfacial_layer          --mechanical_support    --> surface_functionalization
interfacial_layer          --phase_contact         --> adsorbate
interfacial_layer          --phase_contact         --> atmosphere
interfacial_layer          --phase_contact         --> biological_medium
interfacial_layer          --phase_contact         --> contaminant
interfacial_layer          --phase_contact         --> corrosive_species
interfacial_layer          --phase_contact         --> detect_target
interfacial_layer          --phase_contact         --> guest_species
interfacial_layer          --phase_contact         --> lubricant_medium
interfacial_layer          --phase_contact         --> target_organism
interfacial_layer          --phase_contact         --> test_medium
interfacial_layer          --surface_binding       --> adsorbate
interfacial_layer          --surface_binding       --> contaminant
interfacial_layer          --surface_binding       --> corrosive_species
interfacial_layer          --surface_binding       --> detect_target
interfacial_layer          --surface_binding       --> guest_species
interfacial_layer          --surface_binding       --> target_organism
ligand                     --constituent_of        --> adsorbent_phase
ligand                     --constituent_of        --> biointerface_layer
ligand                     --constituent_of        --> surface_functionalization
ligand                     --ionic_transport       --> adsorbate
ligand                     --ionic_transport       --> contaminant
ligand                     --ionic_transport       --> corrosive_species
ligand                     --ionic_transport       --> detect_target
ligand                     --mass_transport        --> adsorbate
ligand                     --mass_transport        --> atmosphere
ligand                     --mass_transport        --> biological_medium
ligand                     --mass_transport        --> contaminant
ligand                     --mass_transport        --> corrosive_species
ligand                     --mass_transport        --> detect_target
ligand                     --mass_transport        --> guest_species
ligand                     --mass_transport        --> lubricant_medium
ligand                     --mass_transport        --> target_organism
ligand                     --mass_transport        --> test_medium
ligand                     --phase_contact         --> adsorbate
ligand                     --phase_contact         --> atmosphere
ligand                     --phase_contact         --> biological_medium
ligand                     --phase_contact         --> contaminant
ligand                     --phase_contact         --> corrosive_species
ligand                     --phase_contact         --> detect_target
ligand                     --phase_contact         --> guest_species
ligand                     --phase_contact         --> lubricant_medium
ligand                     --phase_contact         --> target_organism
ligand                     --phase_contact         --> test_medium
ligand                     --protective_barrier    --> adsorbent_phase
ligand                     --protective_barrier    --> antimicrobial_active
ligand                     --protective_barrier    --> flexible_substrate
ligand                     --protective_barrier    --> implant_substrate
ligand                     --protective_barrier    --> interfacial_layer
ligand                     --protective_barrier    --> matrix_phase
ligand                     --protective_barrier    --> package_substrate
ligand                     --protective_barrier    --> protective_coating
ligand                     --protective_barrier    --> structural_scaffold
ligand                     --protective_barrier    --> substrate
ligand                     --surface_binding       --> adsorbate
ligand                     --surface_binding       --> contaminant
ligand                     --surface_binding       --> corrosive_species
ligand                     --surface_binding       --> detect_target
ligand                     --surface_binding       --> guest_species
ligand                     --surface_binding       --> target_organism
lubricant_medium           --mass_transport        --> adsorbate
lubricant_medium           --mass_transport        --> contaminant
lubricant_medium           --mass_transport        --> corrosive_species
lubricant_medium           --mass_transport        --> detect_target
lubricant_medium           --mass_transport        --> guest_species
lubricant_medium           --mass_transport        --> target_organism
matrix_phase               --ionic_transport       --> adsorbate
matrix_phase               --ionic_transport       --> contaminant
matrix_phase               --ionic_transport       --> corrosive_species
matrix_phase               --ionic_transport       --> detect_target
matrix_phase               --mass_transport        --> adsorbate
matrix_phase               --mass_transport        --> atmosphere
matrix_phase               --mass_transport        --> biological_medium
matrix_phase               --mass_transport        --> contaminant
matrix_phase               --mass_transport        --> corrosive_species
matrix_phase               --mass_transport        --> detect_target
matrix_phase               --mass_transport        --> guest_species
matrix_phase               --mass_transport        --> lubricant_medium
matrix_phase               --mass_transport        --> target_organism
matrix_phase               --mass_transport        --> test_medium
matrix_phase               --mechanical_support    --> adsorbent_phase
matrix_phase               --mechanical_support    --> antibody
matrix_phase               --mechanical_support    --> antimicrobial_active
matrix_phase               --mechanical_support    --> aptamer
matrix_phase               --mechanical_support    --> binding_site
matrix_phase               --mechanical_support    --> biointerface_layer
matrix_phase               --mechanical_support    --> chelator
matrix_phase               --mechanical_support    --> encapsulation_layer
matrix_phase               --mechanical_support    --> enzyme
matrix_phase               --mechanical_support    --> host_cavity
matrix_phase               --mechanical_support    --> imprinted_site
matrix_phase               --mechanical_support    --> interfacial_layer
matrix_phase               --mechanical_support    --> ligand
matrix_phase               --mechanical_support    --> probe
matrix_phase               --mechanical_support    --> protective_coating
matrix_phase               --mechanical_support    --> receptor
matrix_phase               --mechanical_support    --> recognition_interface
matrix_phase               --mechanical_support    --> surface_functionalization
matrix_phase               --phase_contact         --> adsorbate
matrix_phase               --phase_contact         --> atmosphere
matrix_phase               --phase_contact         --> biological_medium
matrix_phase               --phase_contact         --> contaminant
matrix_phase               --phase_contact         --> corrosive_species
matrix_phase               --phase_contact         --> detect_target
matrix_phase               --phase_contact         --> guest_species
matrix_phase               --phase_contact         --> lubricant_medium
matrix_phase               --phase_contact         --> target_organism
matrix_phase               --phase_contact         --> test_medium
matrix_phase               --surface_binding       --> adsorbate
matrix_phase               --surface_binding       --> contaminant
matrix_phase               --surface_binding       --> corrosive_species
matrix_phase               --surface_binding       --> detect_target
matrix_phase               --surface_binding       --> guest_species
matrix_phase               --surface_binding       --> target_organism
package_substrate          --mechanical_load_transfer--> interfacial_layer
package_substrate          --mechanical_load_transfer--> matrix_phase
package_substrate          --mechanical_load_transfer--> protective_coating
package_substrate          --mechanical_support    --> adsorbent_phase
package_substrate          --mechanical_support    --> antibody
package_substrate          --mechanical_support    --> antimicrobial_active
package_substrate          --mechanical_support    --> aptamer
package_substrate          --mechanical_support    --> binding_site
package_substrate          --mechanical_support    --> biointerface_layer
package_substrate          --mechanical_support    --> chelator
package_substrate          --mechanical_support    --> encapsulation_layer
package_substrate          --mechanical_support    --> enzyme
package_substrate          --mechanical_support    --> host_cavity
package_substrate          --mechanical_support    --> imprinted_site
package_substrate          --mechanical_support    --> interfacial_layer
package_substrate          --mechanical_support    --> ligand
package_substrate          --mechanical_support    --> matrix_phase
package_substrate          --mechanical_support    --> passivation_layer
package_substrate          --mechanical_support    --> probe
package_substrate          --mechanical_support    --> protective_coating
package_substrate          --mechanical_support    --> receptor
package_substrate          --mechanical_support    --> recognition_interface
package_substrate          --mechanical_support    --> surface_functionalization
passivation_layer          --ionic_transport       --> adsorbate
passivation_layer          --ionic_transport       --> contaminant
passivation_layer          --ionic_transport       --> corrosive_species
passivation_layer          --ionic_transport       --> detect_target
passivation_layer          --mass_transport        --> atmosphere
passivation_layer          --mass_transport        --> biological_medium
passivation_layer          --mass_transport        --> lubricant_medium
passivation_layer          --mass_transport        --> test_medium
passivation_layer          --mechanical_support    --> antibody
passivation_layer          --mechanical_support    --> aptamer
passivation_layer          --mechanical_support    --> binding_site
passivation_layer          --mechanical_support    --> biointerface_layer
passivation_layer          --mechanical_support    --> chelator
passivation_layer          --mechanical_support    --> encapsulation_layer
passivation_layer          --mechanical_support    --> enzyme
passivation_layer          --mechanical_support    --> host_cavity
passivation_layer          --mechanical_support    --> imprinted_site
passivation_layer          --mechanical_support    --> interfacial_layer
passivation_layer          --mechanical_support    --> ligand
passivation_layer          --mechanical_support    --> matrix_phase
passivation_layer          --mechanical_support    --> probe
passivation_layer          --mechanical_support    --> protective_coating
passivation_layer          --mechanical_support    --> receptor
passivation_layer          --mechanical_support    --> surface_functionalization
passivation_layer          --phase_contact         --> adsorbate
passivation_layer          --phase_contact         --> atmosphere
passivation_layer          --phase_contact         --> biological_medium
passivation_layer          --phase_contact         --> contaminant
passivation_layer          --phase_contact         --> corrosive_species
passivation_layer          --phase_contact         --> detect_target
passivation_layer          --phase_contact         --> guest_species
passivation_layer          --phase_contact         --> lubricant_medium
passivation_layer          --phase_contact         --> target_organism
passivation_layer          --phase_contact         --> test_medium
passivation_layer          --protective_barrier    --> adsorbent_phase
passivation_layer          --protective_barrier    --> antimicrobial_active
passivation_layer          --protective_barrier    --> flexible_substrate
passivation_layer          --protective_barrier    --> implant_substrate
passivation_layer          --protective_barrier    --> interfacial_layer
passivation_layer          --protective_barrier    --> matrix_phase
passivation_layer          --protective_barrier    --> package_substrate
passivation_layer          --protective_barrier    --> protective_coating
passivation_layer          --protective_barrier    --> structural_scaffold
passivation_layer          --protective_barrier    --> substrate
passivation_layer          --surface_binding       --> adsorbate
passivation_layer          --surface_binding       --> contaminant
passivation_layer          --surface_binding       --> corrosive_species
passivation_layer          --surface_binding       --> detect_target
passivation_layer          --surface_binding       --> guest_species
passivation_layer          --surface_binding       --> target_organism
probe                      --constituent_of        --> adsorbent_phase
probe                      --constituent_of        --> biointerface_layer
probe                      --constituent_of        --> surface_functionalization
probe                      --ionic_transport       --> adsorbate
probe                      --ionic_transport       --> contaminant
probe                      --ionic_transport       --> corrosive_species
probe                      --ionic_transport       --> detect_target
probe                      --mass_transport        --> adsorbate
probe                      --mass_transport        --> atmosphere
probe                      --mass_transport        --> biological_medium
probe                      --mass_transport        --> contaminant
probe                      --mass_transport        --> corrosive_species
probe                      --mass_transport        --> detect_target
probe                      --mass_transport        --> guest_species
probe                      --mass_transport        --> lubricant_medium
probe                      --mass_transport        --> target_organism
probe                      --mass_transport        --> test_medium
probe                      --phase_contact         --> adsorbate
probe                      --phase_contact         --> atmosphere
probe                      --phase_contact         --> biological_medium
probe                      --phase_contact         --> contaminant
probe                      --phase_contact         --> corrosive_species
probe                      --phase_contact         --> detect_target
probe                      --phase_contact         --> guest_species
probe                      --phase_contact         --> lubricant_medium
probe                      --phase_contact         --> target_organism
probe                      --phase_contact         --> test_medium
probe                      --protective_barrier    --> adsorbent_phase
probe                      --protective_barrier    --> antimicrobial_active
probe                      --protective_barrier    --> flexible_substrate
probe                      --protective_barrier    --> implant_substrate
probe                      --protective_barrier    --> interfacial_layer
probe                      --protective_barrier    --> matrix_phase
probe                      --protective_barrier    --> package_substrate
probe                      --protective_barrier    --> protective_coating
probe                      --protective_barrier    --> structural_scaffold
probe                      --protective_barrier    --> substrate
probe                      --surface_binding       --> adsorbate
probe                      --surface_binding       --> contaminant
probe                      --surface_binding       --> corrosive_species
probe                      --surface_binding       --> detect_target
probe                      --surface_binding       --> guest_species
probe                      --surface_binding       --> target_organism
protective_coating         --ionic_transport       --> adsorbate
protective_coating         --ionic_transport       --> contaminant
protective_coating         --ionic_transport       --> corrosive_species
protective_coating         --ionic_transport       --> detect_target
protective_coating         --mass_transport        --> adsorbate
protective_coating         --mass_transport        --> atmosphere
protective_coating         --mass_transport        --> biological_medium
protective_coating         --mass_transport        --> contaminant
protective_coating         --mass_transport        --> corrosive_species
protective_coating         --mass_transport        --> detect_target
protective_coating         --mass_transport        --> guest_species
protective_coating         --mass_transport        --> lubricant_medium
protective_coating         --mass_transport        --> target_organism
protective_coating         --mass_transport        --> test_medium
protective_coating         --mechanical_load_transfer--> interfacial_layer
protective_coating         --mechanical_load_transfer--> matrix_phase
protective_coating         --mechanical_support    --> adsorbent_phase
protective_coating         --mechanical_support    --> antibody
protective_coating         --mechanical_support    --> antimicrobial_active
protective_coating         --mechanical_support    --> aptamer
protective_coating         --mechanical_support    --> binding_site
protective_coating         --mechanical_support    --> biointerface_layer
protective_coating         --mechanical_support    --> chelator
protective_coating         --mechanical_support    --> encapsulation_layer
protective_coating         --mechanical_support    --> enzyme
protective_coating         --mechanical_support    --> host_cavity
protective_coating         --mechanical_support    --> imprinted_site
protective_coating         --mechanical_support    --> interfacial_layer
protective_coating         --mechanical_support    --> ligand
protective_coating         --mechanical_support    --> matrix_phase
protective_coating         --mechanical_support    --> probe
protective_coating         --mechanical_support    --> receptor
protective_coating         --mechanical_support    --> recognition_interface
protective_coating         --mechanical_support    --> surface_functionalization
protective_coating         --phase_contact         --> adsorbate
protective_coating         --phase_contact         --> atmosphere
protective_coating         --phase_contact         --> biological_medium
protective_coating         --phase_contact         --> contaminant
protective_coating         --phase_contact         --> corrosive_species
protective_coating         --phase_contact         --> detect_target
protective_coating         --phase_contact         --> guest_species
protective_coating         --phase_contact         --> lubricant_medium
protective_coating         --phase_contact         --> target_organism
protective_coating         --phase_contact         --> test_medium
protective_coating         --surface_binding       --> adsorbate
protective_coating         --surface_binding       --> contaminant
protective_coating         --surface_binding       --> corrosive_species
protective_coating         --surface_binding       --> detect_target
protective_coating         --surface_binding       --> guest_species
protective_coating         --surface_binding       --> target_organism
receptor                   --constituent_of        --> adsorbent_phase
receptor                   --constituent_of        --> biointerface_layer
receptor                   --constituent_of        --> surface_functionalization
receptor                   --ionic_transport       --> adsorbate
receptor                   --ionic_transport       --> contaminant
receptor                   --ionic_transport       --> corrosive_species
receptor                   --ionic_transport       --> detect_target
receptor                   --mass_transport        --> adsorbate
receptor                   --mass_transport        --> atmosphere
receptor                   --mass_transport        --> biological_medium
receptor                   --mass_transport        --> contaminant
receptor                   --mass_transport        --> corrosive_species
receptor                   --mass_transport        --> detect_target
receptor                   --mass_transport        --> guest_species
receptor                   --mass_transport        --> lubricant_medium
receptor                   --mass_transport        --> target_organism
receptor                   --mass_transport        --> test_medium
receptor                   --phase_contact         --> adsorbate
receptor                   --phase_contact         --> atmosphere
receptor                   --phase_contact         --> biological_medium
receptor                   --phase_contact         --> contaminant
receptor                   --phase_contact         --> corrosive_species
receptor                   --phase_contact         --> detect_target
receptor                   --phase_contact         --> guest_species
receptor                   --phase_contact         --> lubricant_medium
receptor                   --phase_contact         --> target_organism
receptor                   --phase_contact         --> test_medium
receptor                   --protective_barrier    --> adsorbent_phase
receptor                   --protective_barrier    --> antimicrobial_active
receptor                   --protective_barrier    --> flexible_substrate
receptor                   --protective_barrier    --> implant_substrate
receptor                   --protective_barrier    --> interfacial_layer
receptor                   --protective_barrier    --> matrix_phase
receptor                   --protective_barrier    --> package_substrate
receptor                   --protective_barrier    --> protective_coating
receptor                   --protective_barrier    --> structural_scaffold
receptor                   --protective_barrier    --> substrate
receptor                   --surface_binding       --> adsorbate
receptor                   --surface_binding       --> contaminant
receptor                   --surface_binding       --> corrosive_species
receptor                   --surface_binding       --> detect_target
receptor                   --surface_binding       --> guest_species
receptor                   --surface_binding       --> target_organism
recognition_interface      --phase_contact         --> adsorbate
recognition_interface      --phase_contact         --> atmosphere
recognition_interface      --phase_contact         --> biological_medium
recognition_interface      --phase_contact         --> contaminant
recognition_interface      --phase_contact         --> corrosive_species
recognition_interface      --phase_contact         --> detect_target
recognition_interface      --phase_contact         --> guest_species
recognition_interface      --phase_contact         --> lubricant_medium
recognition_interface      --phase_contact         --> target_organism
recognition_interface      --phase_contact         --> test_medium
recognition_interface      --protective_barrier    --> adsorbent_phase
recognition_interface      --protective_barrier    --> antimicrobial_active
recognition_interface      --protective_barrier    --> flexible_substrate
recognition_interface      --protective_barrier    --> implant_substrate
recognition_interface      --protective_barrier    --> interfacial_layer
recognition_interface      --protective_barrier    --> matrix_phase
recognition_interface      --protective_barrier    --> package_substrate
recognition_interface      --protective_barrier    --> protective_coating
recognition_interface      --protective_barrier    --> structural_scaffold
recognition_interface      --protective_barrier    --> substrate
structural_scaffold        --mechanical_load_transfer--> interfacial_layer
structural_scaffold        --mechanical_load_transfer--> matrix_phase
structural_scaffold        --mechanical_load_transfer--> protective_coating
structural_scaffold        --mechanical_support    --> adsorbent_phase
structural_scaffold        --mechanical_support    --> antibody
structural_scaffold        --mechanical_support    --> antimicrobial_active
structural_scaffold        --mechanical_support    --> aptamer
structural_scaffold        --mechanical_support    --> binding_site
structural_scaffold        --mechanical_support    --> biointerface_layer
structural_scaffold        --mechanical_support    --> chelator
structural_scaffold        --mechanical_support    --> encapsulation_layer
structural_scaffold        --mechanical_support    --> enzyme
structural_scaffold        --mechanical_support    --> host_cavity
structural_scaffold        --mechanical_support    --> imprinted_site
structural_scaffold        --mechanical_support    --> interfacial_layer
structural_scaffold        --mechanical_support    --> ligand
structural_scaffold        --mechanical_support    --> matrix_phase
structural_scaffold        --mechanical_support    --> passivation_layer
structural_scaffold        --mechanical_support    --> probe
structural_scaffold        --mechanical_support    --> protective_coating
structural_scaffold        --mechanical_support    --> receptor
structural_scaffold        --mechanical_support    --> recognition_interface
structural_scaffold        --mechanical_support    --> surface_functionalization
substrate                  --mechanical_load_transfer--> interfacial_layer
substrate                  --mechanical_load_transfer--> matrix_phase
substrate                  --mechanical_load_transfer--> protective_coating
substrate                  --mechanical_support    --> adsorbent_phase
substrate                  --mechanical_support    --> antibody
substrate                  --mechanical_support    --> antimicrobial_active
substrate                  --mechanical_support    --> aptamer
substrate                  --mechanical_support    --> binding_site
substrate                  --mechanical_support    --> biointerface_layer
substrate                  --mechanical_support    --> chelator
substrate                  --mechanical_support    --> encapsulation_layer
substrate                  --mechanical_support    --> enzyme
substrate                  --mechanical_support    --> host_cavity
substrate                  --mechanical_support    --> imprinted_site
substrate                  --mechanical_support    --> interfacial_layer
substrate                  --mechanical_support    --> ligand
substrate                  --mechanical_support    --> matrix_phase
substrate                  --mechanical_support    --> passivation_layer
substrate                  --mechanical_support    --> probe
substrate                  --mechanical_support    --> protective_coating
substrate                  --mechanical_support    --> receptor
substrate                  --mechanical_support    --> recognition_interface
substrate                  --mechanical_support    --> surface_functionalization
surface_functionalization  --ionic_transport       --> adsorbate
surface_functionalization  --ionic_transport       --> contaminant
surface_functionalization  --ionic_transport       --> corrosive_species
surface_functionalization  --ionic_transport       --> detect_target
surface_functionalization  --mass_transport        --> adsorbate
surface_functionalization  --mass_transport        --> atmosphere
surface_functionalization  --mass_transport        --> biological_medium
surface_functionalization  --mass_transport        --> contaminant
surface_functionalization  --mass_transport        --> corrosive_species
surface_functionalization  --mass_transport        --> detect_target
surface_functionalization  --mass_transport        --> guest_species
surface_functionalization  --mass_transport        --> lubricant_medium
surface_functionalization  --mass_transport        --> target_organism
surface_functionalization  --mass_transport        --> test_medium
surface_functionalization  --phase_contact         --> adsorbate
surface_functionalization  --phase_contact         --> atmosphere
surface_functionalization  --phase_contact         --> biological_medium
surface_functionalization  --phase_contact         --> contaminant
surface_functionalization  --phase_contact         --> corrosive_species
surface_functionalization  --phase_contact         --> detect_target
surface_functionalization  --phase_contact         --> guest_species
surface_functionalization  --phase_contact         --> lubricant_medium
surface_functionalization  --phase_contact         --> target_organism
surface_functionalization  --phase_contact         --> test_medium
surface_functionalization  --protective_barrier    --> adsorbent_phase
surface_functionalization  --protective_barrier    --> antimicrobial_active
surface_functionalization  --protective_barrier    --> flexible_substrate
surface_functionalization  --protective_barrier    --> implant_substrate
surface_functionalization  --protective_barrier    --> interfacial_layer
surface_functionalization  --protective_barrier    --> matrix_phase
surface_functionalization  --protective_barrier    --> package_substrate
surface_functionalization  --protective_barrier    --> protective_coating
surface_functionalization  --protective_barrier    --> structural_scaffold
surface_functionalization  --protective_barrier    --> substrate
surface_functionalization  --surface_binding       --> adsorbate
surface_functionalization  --surface_binding       --> contaminant
surface_functionalization  --surface_binding       --> corrosive_species
surface_functionalization  --surface_binding       --> detect_target
surface_functionalization  --surface_binding       --> guest_species
surface_functionalization  --surface_binding       --> target_organism
surfactant                 --constituent_of        --> adsorbent_phase
surfactant                 --constituent_of        --> antibody
surfactant                 --constituent_of        --> antimicrobial_active
surfactant                 --constituent_of        --> aptamer
surfactant                 --constituent_of        --> binding_site
surfactant                 --constituent_of        --> biointerface_layer
surfactant                 --constituent_of        --> chelator
surfactant                 --constituent_of        --> encapsulation_layer
surfactant                 --constituent_of        --> enzyme
surfactant                 --constituent_of        --> host_cavity
surfactant                 --constituent_of        --> imprinted_site
surfactant                 --constituent_of        --> interfacial_layer
surfactant                 --constituent_of        --> ligand
surfactant                 --constituent_of        --> matrix_phase
surfactant                 --constituent_of        --> passivation_layer
surfactant                 --constituent_of        --> probe
surfactant                 --constituent_of        --> protective_coating
surfactant                 --constituent_of        --> receptor
surfactant                 --constituent_of        --> surface_functionalization
test_medium                --mass_transport        --> adsorbate
test_medium                --mass_transport        --> contaminant
test_medium                --mass_transport        --> corrosive_species
test_medium                --mass_transport        --> detect_target
test_medium                --mass_transport        --> guest_species
test_medium                --mass_transport        --> target_organism
```

#### `passivation`

Required coarse roles `['support']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `mechanical_support`, `protective_barrier`

**Roles 27**: `adsorbate` · `atmosphere` · `barrier_membrane` · `binder` · `biological_medium` · `corrosion_inhibitor` · `corrosive_species` · `crosslinker` · `defect_site` · `dopant` · `encapsulation_layer` · `filler_phase` · `flexible_substrate` · `implant_substrate` · `interfacial_layer` · `matrix_phase` · `package_substrate` · `passivation_layer` · `protective_coating` · `recognition_interface` · `structural_phase` · `structural_scaffold` · `substrate` · `support` · `surface_functionalization` · `surfactant` · `test_medium`

**Edges 194**

```
atmosphere                 --mass_transport        --> corrosive_species
binder                     --constituent_of        --> corrosion_inhibitor
binder                     --constituent_of        --> encapsulation_layer
binder                     --constituent_of        --> passivation_layer
binder                     --constituent_of        --> surface_functionalization
biological_medium          --mass_transport        --> corrosive_species
corrosion_inhibitor        --ionic_transport       --> corrosive_species
corrosion_inhibitor        --mass_transport        --> atmosphere
corrosion_inhibitor        --mass_transport        --> biological_medium
corrosion_inhibitor        --mass_transport        --> corrosive_species
corrosion_inhibitor        --mass_transport        --> test_medium
corrosion_inhibitor        --phase_contact         --> adsorbate
corrosion_inhibitor        --phase_contact         --> atmosphere
corrosion_inhibitor        --phase_contact         --> biological_medium
corrosion_inhibitor        --phase_contact         --> corrosive_species
corrosion_inhibitor        --phase_contact         --> test_medium
corrosion_inhibitor        --protective_barrier    --> flexible_substrate
corrosion_inhibitor        --protective_barrier    --> implant_substrate
corrosion_inhibitor        --protective_barrier    --> interfacial_layer
corrosion_inhibitor        --protective_barrier    --> matrix_phase
corrosion_inhibitor        --protective_barrier    --> package_substrate
corrosion_inhibitor        --protective_barrier    --> protective_coating
corrosion_inhibitor        --protective_barrier    --> structural_scaffold
corrosion_inhibitor        --protective_barrier    --> substrate
corrosion_inhibitor        --surface_binding       --> adsorbate
corrosion_inhibitor        --surface_binding       --> corrosive_species
crosslinker                --constituent_of        --> corrosion_inhibitor
crosslinker                --constituent_of        --> encapsulation_layer
crosslinker                --constituent_of        --> passivation_layer
crosslinker                --constituent_of        --> surface_functionalization
defect_site                --constituent_of        --> corrosion_inhibitor
defect_site                --constituent_of        --> encapsulation_layer
defect_site                --constituent_of        --> passivation_layer
defect_site                --constituent_of        --> surface_functionalization
dopant                     --constituent_of        --> corrosion_inhibitor
dopant                     --constituent_of        --> encapsulation_layer
dopant                     --constituent_of        --> passivation_layer
dopant                     --constituent_of        --> surface_functionalization
encapsulation_layer        --ionic_transport       --> corrosive_species
encapsulation_layer        --mass_transport        --> atmosphere
encapsulation_layer        --mass_transport        --> biological_medium
encapsulation_layer        --mass_transport        --> test_medium
encapsulation_layer        --mechanical_support    --> corrosion_inhibitor
encapsulation_layer        --mechanical_support    --> interfacial_layer
encapsulation_layer        --mechanical_support    --> matrix_phase
encapsulation_layer        --mechanical_support    --> passivation_layer
encapsulation_layer        --mechanical_support    --> protective_coating
encapsulation_layer        --mechanical_support    --> surface_functionalization
encapsulation_layer        --phase_contact         --> adsorbate
encapsulation_layer        --phase_contact         --> atmosphere
encapsulation_layer        --phase_contact         --> biological_medium
encapsulation_layer        --phase_contact         --> corrosive_species
encapsulation_layer        --phase_contact         --> test_medium
encapsulation_layer        --protective_barrier    --> flexible_substrate
encapsulation_layer        --protective_barrier    --> implant_substrate
encapsulation_layer        --protective_barrier    --> interfacial_layer
encapsulation_layer        --protective_barrier    --> matrix_phase
encapsulation_layer        --protective_barrier    --> package_substrate
encapsulation_layer        --protective_barrier    --> protective_coating
encapsulation_layer        --protective_barrier    --> structural_scaffold
encapsulation_layer        --protective_barrier    --> substrate
encapsulation_layer        --surface_binding       --> adsorbate
encapsulation_layer        --surface_binding       --> corrosive_species
filler_phase               --constituent_of        --> encapsulation_layer
filler_phase               --constituent_of        --> passivation_layer
flexible_substrate         --mechanical_load_transfer--> interfacial_layer
flexible_substrate         --mechanical_load_transfer--> matrix_phase
flexible_substrate         --mechanical_load_transfer--> protective_coating
flexible_substrate         --mechanical_support    --> corrosion_inhibitor
flexible_substrate         --mechanical_support    --> encapsulation_layer
flexible_substrate         --mechanical_support    --> passivation_layer
flexible_substrate         --mechanical_support    --> recognition_interface
flexible_substrate         --mechanical_support    --> surface_functionalization
implant_substrate          --mechanical_load_transfer--> interfacial_layer
implant_substrate          --mechanical_load_transfer--> matrix_phase
implant_substrate          --mechanical_load_transfer--> protective_coating
implant_substrate          --mechanical_support    --> corrosion_inhibitor
implant_substrate          --mechanical_support    --> encapsulation_layer
implant_substrate          --mechanical_support    --> passivation_layer
implant_substrate          --mechanical_support    --> recognition_interface
implant_substrate          --mechanical_support    --> surface_functionalization
interfacial_layer          --constituent_of        --> encapsulation_layer
interfacial_layer          --constituent_of        --> passivation_layer
interfacial_layer          --protective_barrier    --> flexible_substrate  [selector alternative]
interfacial_layer          --protective_barrier    --> implant_substrate  [selector alternative]
interfacial_layer          --protective_barrier    --> interfacial_layer  [selector alternative]
interfacial_layer          --protective_barrier    --> matrix_phase  [selector alternative]
interfacial_layer          --protective_barrier    --> package_substrate  [selector alternative]
interfacial_layer          --protective_barrier    --> protective_coating  [selector alternative]
interfacial_layer          --protective_barrier    --> structural_scaffold  [selector alternative]
interfacial_layer          --protective_barrier    --> substrate  [selector alternative]
matrix_phase               --protective_barrier    --> flexible_substrate  [selector alternative]
matrix_phase               --protective_barrier    --> implant_substrate  [selector alternative]
matrix_phase               --protective_barrier    --> interfacial_layer  [selector alternative]
matrix_phase               --protective_barrier    --> matrix_phase  [selector alternative]
matrix_phase               --protective_barrier    --> package_substrate  [selector alternative]
matrix_phase               --protective_barrier    --> protective_coating  [selector alternative]
matrix_phase               --protective_barrier    --> structural_scaffold  [selector alternative]
matrix_phase               --protective_barrier    --> substrate  [selector alternative]
package_substrate          --mechanical_load_transfer--> interfacial_layer
package_substrate          --mechanical_load_transfer--> matrix_phase
package_substrate          --mechanical_load_transfer--> protective_coating
package_substrate          --mechanical_support    --> corrosion_inhibitor
package_substrate          --mechanical_support    --> encapsulation_layer
package_substrate          --mechanical_support    --> passivation_layer
package_substrate          --mechanical_support    --> recognition_interface
package_substrate          --mechanical_support    --> surface_functionalization
passivation_layer          --ionic_transport       --> corrosive_species
passivation_layer          --mass_transport        --> atmosphere
passivation_layer          --mass_transport        --> biological_medium
passivation_layer          --mass_transport        --> test_medium
passivation_layer          --mechanical_support    --> corrosion_inhibitor
passivation_layer          --mechanical_support    --> encapsulation_layer
passivation_layer          --mechanical_support    --> interfacial_layer
passivation_layer          --mechanical_support    --> matrix_phase
passivation_layer          --mechanical_support    --> protective_coating
passivation_layer          --mechanical_support    --> surface_functionalization
passivation_layer          --phase_contact         --> adsorbate
passivation_layer          --phase_contact         --> atmosphere
passivation_layer          --phase_contact         --> biological_medium
passivation_layer          --phase_contact         --> corrosive_species
passivation_layer          --phase_contact         --> test_medium
passivation_layer          --protective_barrier    --> flexible_substrate
passivation_layer          --protective_barrier    --> implant_substrate
passivation_layer          --protective_barrier    --> interfacial_layer
passivation_layer          --protective_barrier    --> matrix_phase
passivation_layer          --protective_barrier    --> package_substrate
passivation_layer          --protective_barrier    --> protective_coating
passivation_layer          --protective_barrier    --> structural_scaffold
passivation_layer          --protective_barrier    --> substrate
passivation_layer          --surface_binding       --> adsorbate
passivation_layer          --surface_binding       --> corrosive_species
protective_coating         --protective_barrier    --> flexible_substrate  [selector alternative]
protective_coating         --protective_barrier    --> implant_substrate  [selector alternative]
protective_coating         --protective_barrier    --> interfacial_layer  [selector alternative]
protective_coating         --protective_barrier    --> matrix_phase  [selector alternative]
protective_coating         --protective_barrier    --> package_substrate  [selector alternative]
protective_coating         --protective_barrier    --> protective_coating  [selector alternative]
protective_coating         --protective_barrier    --> structural_scaffold  [selector alternative]
protective_coating         --protective_barrier    --> substrate  [selector alternative]
recognition_interface      --phase_contact         --> adsorbate
recognition_interface      --phase_contact         --> atmosphere
recognition_interface      --phase_contact         --> biological_medium
recognition_interface      --phase_contact         --> corrosive_species
recognition_interface      --phase_contact         --> test_medium
recognition_interface      --protective_barrier    --> flexible_substrate
recognition_interface      --protective_barrier    --> implant_substrate
recognition_interface      --protective_barrier    --> interfacial_layer
recognition_interface      --protective_barrier    --> matrix_phase
recognition_interface      --protective_barrier    --> package_substrate
recognition_interface      --protective_barrier    --> protective_coating
recognition_interface      --protective_barrier    --> structural_scaffold
recognition_interface      --protective_barrier    --> substrate
structural_scaffold        --mechanical_load_transfer--> interfacial_layer
structural_scaffold        --mechanical_load_transfer--> matrix_phase
structural_scaffold        --mechanical_load_transfer--> protective_coating
structural_scaffold        --mechanical_support    --> corrosion_inhibitor
structural_scaffold        --mechanical_support    --> encapsulation_layer
structural_scaffold        --mechanical_support    --> passivation_layer
structural_scaffold        --mechanical_support    --> recognition_interface
structural_scaffold        --mechanical_support    --> surface_functionalization
substrate                  --mechanical_load_transfer--> interfacial_layer
substrate                  --mechanical_load_transfer--> matrix_phase
substrate                  --mechanical_load_transfer--> protective_coating
substrate                  --mechanical_support    --> corrosion_inhibitor
substrate                  --mechanical_support    --> encapsulation_layer
substrate                  --mechanical_support    --> passivation_layer
substrate                  --mechanical_support    --> recognition_interface
substrate                  --mechanical_support    --> surface_functionalization
surface_functionalization  --ionic_transport       --> corrosive_species
surface_functionalization  --mass_transport        --> atmosphere
surface_functionalization  --mass_transport        --> biological_medium
surface_functionalization  --mass_transport        --> corrosive_species
surface_functionalization  --mass_transport        --> test_medium
surface_functionalization  --phase_contact         --> adsorbate
surface_functionalization  --phase_contact         --> atmosphere
surface_functionalization  --phase_contact         --> biological_medium
surface_functionalization  --phase_contact         --> corrosive_species
surface_functionalization  --phase_contact         --> test_medium
surface_functionalization  --protective_barrier    --> flexible_substrate
surface_functionalization  --protective_barrier    --> implant_substrate
surface_functionalization  --protective_barrier    --> interfacial_layer
surface_functionalization  --protective_barrier    --> matrix_phase
surface_functionalization  --protective_barrier    --> package_substrate
surface_functionalization  --protective_barrier    --> protective_coating
surface_functionalization  --protective_barrier    --> structural_scaffold
surface_functionalization  --protective_barrier    --> substrate
surface_functionalization  --surface_binding       --> adsorbate
surface_functionalization  --surface_binding       --> corrosive_species
surfactant                 --constituent_of        --> corrosion_inhibitor
surfactant                 --constituent_of        --> encapsulation_layer
surfactant                 --constituent_of        --> passivation_layer
surfactant                 --constituent_of        --> surface_functionalization
test_medium                --mass_transport        --> corrosive_species
```

#### `protective_coating`

Required coarse roles `['support']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `mechanical_support`, `protective_barrier`

**Roles 28**: `adsorbate` · `atmosphere` · `barrier_membrane` · `binder` · `biological_medium` · `contaminant` · `corrosion_inhibitor` · `corrosive_species` · `crosslinker` · `defect_site` · `dopant` · `encapsulation_layer` · `filler_phase` · `flexible_substrate` · `implant_substrate` · `interfacial_layer` · `matrix_phase` · `package_substrate` · `passivation_layer` · `protective_coating` · `recognition_interface` · `structural_phase` · `structural_scaffold` · `substrate` · `support` · `surface_functionalization` · `surfactant` · `test_medium`

**Edges 312**

```
atmosphere                 --mass_transport        --> adsorbate
atmosphere                 --mass_transport        --> contaminant
atmosphere                 --mass_transport        --> corrosive_species
binder                     --constituent_of        --> corrosion_inhibitor
binder                     --constituent_of        --> encapsulation_layer
binder                     --constituent_of        --> interfacial_layer
binder                     --constituent_of        --> matrix_phase
binder                     --constituent_of        --> passivation_layer
binder                     --constituent_of        --> protective_coating
binder                     --constituent_of        --> surface_functionalization
biological_medium          --mass_transport        --> adsorbate
biological_medium          --mass_transport        --> contaminant
biological_medium          --mass_transport        --> corrosive_species
corrosion_inhibitor        --ionic_transport       --> corrosive_species
corrosion_inhibitor        --mass_transport        --> atmosphere
corrosion_inhibitor        --mass_transport        --> biological_medium
corrosion_inhibitor        --mass_transport        --> contaminant
corrosion_inhibitor        --mass_transport        --> corrosive_species
corrosion_inhibitor        --mass_transport        --> test_medium
corrosion_inhibitor        --phase_contact         --> adsorbate
corrosion_inhibitor        --phase_contact         --> atmosphere
corrosion_inhibitor        --phase_contact         --> biological_medium
corrosion_inhibitor        --phase_contact         --> contaminant
corrosion_inhibitor        --phase_contact         --> corrosive_species
corrosion_inhibitor        --phase_contact         --> test_medium
corrosion_inhibitor        --protective_barrier    --> flexible_substrate
corrosion_inhibitor        --protective_barrier    --> implant_substrate
corrosion_inhibitor        --protective_barrier    --> interfacial_layer
corrosion_inhibitor        --protective_barrier    --> matrix_phase
corrosion_inhibitor        --protective_barrier    --> package_substrate
corrosion_inhibitor        --protective_barrier    --> protective_coating
corrosion_inhibitor        --protective_barrier    --> structural_scaffold
corrosion_inhibitor        --protective_barrier    --> substrate
corrosion_inhibitor        --surface_binding       --> adsorbate
corrosion_inhibitor        --surface_binding       --> contaminant
corrosion_inhibitor        --surface_binding       --> corrosive_species
crosslinker                --constituent_of        --> corrosion_inhibitor
crosslinker                --constituent_of        --> encapsulation_layer
crosslinker                --constituent_of        --> interfacial_layer
crosslinker                --constituent_of        --> matrix_phase
crosslinker                --constituent_of        --> passivation_layer
crosslinker                --constituent_of        --> protective_coating
crosslinker                --constituent_of        --> surface_functionalization
defect_site                --constituent_of        --> corrosion_inhibitor
defect_site                --constituent_of        --> encapsulation_layer
defect_site                --constituent_of        --> interfacial_layer
defect_site                --constituent_of        --> matrix_phase
defect_site                --constituent_of        --> passivation_layer
defect_site                --constituent_of        --> protective_coating
defect_site                --constituent_of        --> surface_functionalization
dopant                     --constituent_of        --> corrosion_inhibitor
dopant                     --constituent_of        --> encapsulation_layer
dopant                     --constituent_of        --> interfacial_layer
dopant                     --constituent_of        --> matrix_phase
dopant                     --constituent_of        --> passivation_layer
dopant                     --constituent_of        --> protective_coating
dopant                     --constituent_of        --> surface_functionalization
encapsulation_layer        --ionic_transport       --> corrosive_species
encapsulation_layer        --mass_transport        --> atmosphere
encapsulation_layer        --mass_transport        --> biological_medium
encapsulation_layer        --mass_transport        --> test_medium
encapsulation_layer        --mechanical_support    --> corrosion_inhibitor
encapsulation_layer        --mechanical_support    --> interfacial_layer
encapsulation_layer        --mechanical_support    --> matrix_phase
encapsulation_layer        --mechanical_support    --> passivation_layer
encapsulation_layer        --mechanical_support    --> protective_coating
encapsulation_layer        --mechanical_support    --> surface_functionalization
encapsulation_layer        --phase_contact         --> adsorbate
encapsulation_layer        --phase_contact         --> atmosphere
encapsulation_layer        --phase_contact         --> biological_medium
encapsulation_layer        --phase_contact         --> contaminant
encapsulation_layer        --phase_contact         --> corrosive_species
encapsulation_layer        --phase_contact         --> test_medium
encapsulation_layer        --protective_barrier    --> flexible_substrate
encapsulation_layer        --protective_barrier    --> implant_substrate
encapsulation_layer        --protective_barrier    --> interfacial_layer
encapsulation_layer        --protective_barrier    --> matrix_phase
encapsulation_layer        --protective_barrier    --> package_substrate
encapsulation_layer        --protective_barrier    --> protective_coating
encapsulation_layer        --protective_barrier    --> structural_scaffold
encapsulation_layer        --protective_barrier    --> substrate
encapsulation_layer        --surface_binding       --> adsorbate
encapsulation_layer        --surface_binding       --> contaminant
encapsulation_layer        --surface_binding       --> corrosive_species
filler_phase               --constituent_of        --> encapsulation_layer
filler_phase               --constituent_of        --> interfacial_layer
filler_phase               --constituent_of        --> matrix_phase
filler_phase               --constituent_of        --> passivation_layer
filler_phase               --constituent_of        --> protective_coating
flexible_substrate         --mechanical_load_transfer--> interfacial_layer
flexible_substrate         --mechanical_load_transfer--> matrix_phase
flexible_substrate         --mechanical_load_transfer--> protective_coating
flexible_substrate         --mechanical_support    --> corrosion_inhibitor
flexible_substrate         --mechanical_support    --> encapsulation_layer
flexible_substrate         --mechanical_support    --> interfacial_layer
flexible_substrate         --mechanical_support    --> matrix_phase
flexible_substrate         --mechanical_support    --> passivation_layer
flexible_substrate         --mechanical_support    --> protective_coating
flexible_substrate         --mechanical_support    --> recognition_interface
flexible_substrate         --mechanical_support    --> surface_functionalization
implant_substrate          --mechanical_load_transfer--> interfacial_layer
implant_substrate          --mechanical_load_transfer--> matrix_phase
implant_substrate          --mechanical_load_transfer--> protective_coating
implant_substrate          --mechanical_support    --> corrosion_inhibitor
implant_substrate          --mechanical_support    --> encapsulation_layer
implant_substrate          --mechanical_support    --> interfacial_layer
implant_substrate          --mechanical_support    --> matrix_phase
implant_substrate          --mechanical_support    --> passivation_layer
implant_substrate          --mechanical_support    --> protective_coating
implant_substrate          --mechanical_support    --> recognition_interface
implant_substrate          --mechanical_support    --> surface_functionalization
interfacial_layer          --constituent_of        --> encapsulation_layer
interfacial_layer          --constituent_of        --> matrix_phase
interfacial_layer          --constituent_of        --> passivation_layer
interfacial_layer          --constituent_of        --> protective_coating
interfacial_layer          --ionic_transport       --> corrosive_species
interfacial_layer          --mass_transport        --> atmosphere
interfacial_layer          --mass_transport        --> biological_medium
interfacial_layer          --mass_transport        --> contaminant
interfacial_layer          --mass_transport        --> corrosive_species
interfacial_layer          --mass_transport        --> test_medium
interfacial_layer          --mechanical_load_transfer--> matrix_phase
interfacial_layer          --mechanical_support    --> corrosion_inhibitor
interfacial_layer          --mechanical_support    --> encapsulation_layer
interfacial_layer          --mechanical_support    --> matrix_phase
interfacial_layer          --mechanical_support    --> protective_coating
interfacial_layer          --mechanical_support    --> recognition_interface
interfacial_layer          --mechanical_support    --> surface_functionalization
interfacial_layer          --phase_contact         --> adsorbate
interfacial_layer          --phase_contact         --> atmosphere
interfacial_layer          --phase_contact         --> biological_medium
interfacial_layer          --phase_contact         --> contaminant
interfacial_layer          --phase_contact         --> corrosive_species
interfacial_layer          --phase_contact         --> test_medium
interfacial_layer          --protective_barrier    --> flexible_substrate  [selector alternative]
interfacial_layer          --protective_barrier    --> implant_substrate  [selector alternative]
interfacial_layer          --protective_barrier    --> interfacial_layer  [selector alternative]
interfacial_layer          --protective_barrier    --> matrix_phase  [selector alternative]
interfacial_layer          --protective_barrier    --> package_substrate  [selector alternative]
interfacial_layer          --protective_barrier    --> protective_coating  [selector alternative]
interfacial_layer          --protective_barrier    --> structural_scaffold  [selector alternative]
interfacial_layer          --protective_barrier    --> substrate  [selector alternative]
interfacial_layer          --surface_binding       --> adsorbate
interfacial_layer          --surface_binding       --> contaminant
interfacial_layer          --surface_binding       --> corrosive_species
matrix_phase               --ionic_transport       --> corrosive_species
matrix_phase               --mass_transport        --> atmosphere
matrix_phase               --mass_transport        --> biological_medium
matrix_phase               --mass_transport        --> contaminant
matrix_phase               --mass_transport        --> corrosive_species
matrix_phase               --mass_transport        --> test_medium
matrix_phase               --mechanical_support    --> corrosion_inhibitor
matrix_phase               --mechanical_support    --> encapsulation_layer
matrix_phase               --mechanical_support    --> interfacial_layer
matrix_phase               --mechanical_support    --> protective_coating
matrix_phase               --mechanical_support    --> recognition_interface
matrix_phase               --mechanical_support    --> surface_functionalization
matrix_phase               --phase_contact         --> adsorbate
matrix_phase               --phase_contact         --> atmosphere
matrix_phase               --phase_contact         --> biological_medium
matrix_phase               --phase_contact         --> contaminant
matrix_phase               --phase_contact         --> corrosive_species
matrix_phase               --phase_contact         --> test_medium
matrix_phase               --protective_barrier    --> flexible_substrate  [selector alternative]
matrix_phase               --protective_barrier    --> implant_substrate  [selector alternative]
matrix_phase               --protective_barrier    --> interfacial_layer  [selector alternative]
matrix_phase               --protective_barrier    --> matrix_phase  [selector alternative]
matrix_phase               --protective_barrier    --> package_substrate  [selector alternative]
matrix_phase               --protective_barrier    --> protective_coating  [selector alternative]
matrix_phase               --protective_barrier    --> structural_scaffold  [selector alternative]
matrix_phase               --protective_barrier    --> substrate  [selector alternative]
matrix_phase               --surface_binding       --> adsorbate
matrix_phase               --surface_binding       --> contaminant
matrix_phase               --surface_binding       --> corrosive_species
package_substrate          --mechanical_load_transfer--> interfacial_layer
package_substrate          --mechanical_load_transfer--> matrix_phase
package_substrate          --mechanical_load_transfer--> protective_coating
package_substrate          --mechanical_support    --> corrosion_inhibitor
package_substrate          --mechanical_support    --> encapsulation_layer
package_substrate          --mechanical_support    --> interfacial_layer
package_substrate          --mechanical_support    --> matrix_phase
package_substrate          --mechanical_support    --> passivation_layer
package_substrate          --mechanical_support    --> protective_coating
package_substrate          --mechanical_support    --> recognition_interface
package_substrate          --mechanical_support    --> surface_functionalization
passivation_layer          --ionic_transport       --> corrosive_species
passivation_layer          --mass_transport        --> atmosphere
passivation_layer          --mass_transport        --> biological_medium
passivation_layer          --mass_transport        --> test_medium
passivation_layer          --mechanical_support    --> corrosion_inhibitor
passivation_layer          --mechanical_support    --> encapsulation_layer
passivation_layer          --mechanical_support    --> interfacial_layer
passivation_layer          --mechanical_support    --> matrix_phase
passivation_layer          --mechanical_support    --> protective_coating
passivation_layer          --mechanical_support    --> surface_functionalization
passivation_layer          --phase_contact         --> adsorbate
passivation_layer          --phase_contact         --> atmosphere
passivation_layer          --phase_contact         --> biological_medium
passivation_layer          --phase_contact         --> contaminant
passivation_layer          --phase_contact         --> corrosive_species
passivation_layer          --phase_contact         --> test_medium
passivation_layer          --protective_barrier    --> flexible_substrate
passivation_layer          --protective_barrier    --> implant_substrate
passivation_layer          --protective_barrier    --> interfacial_layer
passivation_layer          --protective_barrier    --> matrix_phase
passivation_layer          --protective_barrier    --> package_substrate
passivation_layer          --protective_barrier    --> protective_coating
passivation_layer          --protective_barrier    --> structural_scaffold
passivation_layer          --protective_barrier    --> substrate
passivation_layer          --surface_binding       --> adsorbate
passivation_layer          --surface_binding       --> contaminant
passivation_layer          --surface_binding       --> corrosive_species
protective_coating         --ionic_transport       --> corrosive_species
protective_coating         --mass_transport        --> atmosphere
protective_coating         --mass_transport        --> biological_medium
protective_coating         --mass_transport        --> contaminant
protective_coating         --mass_transport        --> corrosive_species
protective_coating         --mass_transport        --> test_medium
protective_coating         --mechanical_load_transfer--> interfacial_layer
protective_coating         --mechanical_load_transfer--> matrix_phase
protective_coating         --mechanical_support    --> corrosion_inhibitor
protective_coating         --mechanical_support    --> encapsulation_layer
protective_coating         --mechanical_support    --> interfacial_layer
protective_coating         --mechanical_support    --> matrix_phase
protective_coating         --mechanical_support    --> recognition_interface
protective_coating         --mechanical_support    --> surface_functionalization
protective_coating         --phase_contact         --> adsorbate
protective_coating         --phase_contact         --> atmosphere
protective_coating         --phase_contact         --> biological_medium
protective_coating         --phase_contact         --> contaminant
protective_coating         --phase_contact         --> corrosive_species
protective_coating         --phase_contact         --> test_medium
protective_coating         --protective_barrier    --> flexible_substrate  [selector alternative]
protective_coating         --protective_barrier    --> implant_substrate  [selector alternative]
protective_coating         --protective_barrier    --> interfacial_layer  [selector alternative]
protective_coating         --protective_barrier    --> matrix_phase  [selector alternative]
protective_coating         --protective_barrier    --> package_substrate  [selector alternative]
protective_coating         --protective_barrier    --> protective_coating  [selector alternative]
protective_coating         --protective_barrier    --> structural_scaffold  [selector alternative]
protective_coating         --protective_barrier    --> substrate  [selector alternative]
protective_coating         --surface_binding       --> adsorbate
protective_coating         --surface_binding       --> contaminant
protective_coating         --surface_binding       --> corrosive_species
recognition_interface      --phase_contact         --> adsorbate
recognition_interface      --phase_contact         --> atmosphere
recognition_interface      --phase_contact         --> biological_medium
recognition_interface      --phase_contact         --> contaminant
recognition_interface      --phase_contact         --> corrosive_species
recognition_interface      --phase_contact         --> test_medium
recognition_interface      --protective_barrier    --> flexible_substrate
recognition_interface      --protective_barrier    --> implant_substrate
recognition_interface      --protective_barrier    --> interfacial_layer
recognition_interface      --protective_barrier    --> matrix_phase
recognition_interface      --protective_barrier    --> package_substrate
recognition_interface      --protective_barrier    --> protective_coating
recognition_interface      --protective_barrier    --> structural_scaffold
recognition_interface      --protective_barrier    --> substrate
structural_scaffold        --mechanical_load_transfer--> interfacial_layer
structural_scaffold        --mechanical_load_transfer--> matrix_phase
structural_scaffold        --mechanical_load_transfer--> protective_coating
structural_scaffold        --mechanical_support    --> corrosion_inhibitor
structural_scaffold        --mechanical_support    --> encapsulation_layer
structural_scaffold        --mechanical_support    --> interfacial_layer
structural_scaffold        --mechanical_support    --> matrix_phase
structural_scaffold        --mechanical_support    --> passivation_layer
structural_scaffold        --mechanical_support    --> protective_coating
structural_scaffold        --mechanical_support    --> recognition_interface
structural_scaffold        --mechanical_support    --> surface_functionalization
substrate                  --mechanical_load_transfer--> interfacial_layer
substrate                  --mechanical_load_transfer--> matrix_phase
substrate                  --mechanical_load_transfer--> protective_coating
substrate                  --mechanical_support    --> corrosion_inhibitor
substrate                  --mechanical_support    --> encapsulation_layer
substrate                  --mechanical_support    --> interfacial_layer
substrate                  --mechanical_support    --> matrix_phase
substrate                  --mechanical_support    --> passivation_layer
substrate                  --mechanical_support    --> protective_coating
substrate                  --mechanical_support    --> recognition_interface
substrate                  --mechanical_support    --> surface_functionalization
surface_functionalization  --ionic_transport       --> corrosive_species
surface_functionalization  --mass_transport        --> atmosphere
surface_functionalization  --mass_transport        --> biological_medium
surface_functionalization  --mass_transport        --> contaminant
surface_functionalization  --mass_transport        --> corrosive_species
surface_functionalization  --mass_transport        --> test_medium
surface_functionalization  --phase_contact         --> adsorbate
surface_functionalization  --phase_contact         --> atmosphere
surface_functionalization  --phase_contact         --> biological_medium
surface_functionalization  --phase_contact         --> contaminant
surface_functionalization  --phase_contact         --> corrosive_species
surface_functionalization  --phase_contact         --> test_medium
surface_functionalization  --protective_barrier    --> flexible_substrate
surface_functionalization  --protective_barrier    --> implant_substrate
surface_functionalization  --protective_barrier    --> interfacial_layer
surface_functionalization  --protective_barrier    --> matrix_phase
surface_functionalization  --protective_barrier    --> package_substrate
surface_functionalization  --protective_barrier    --> protective_coating
surface_functionalization  --protective_barrier    --> structural_scaffold
surface_functionalization  --protective_barrier    --> substrate
surface_functionalization  --surface_binding       --> adsorbate
surface_functionalization  --surface_binding       --> contaminant
surface_functionalization  --surface_binding       --> corrosive_species
surfactant                 --constituent_of        --> corrosion_inhibitor
surfactant                 --constituent_of        --> encapsulation_layer
surfactant                 --constituent_of        --> interfacial_layer
surfactant                 --constituent_of        --> matrix_phase
surfactant                 --constituent_of        --> passivation_layer
surfactant                 --constituent_of        --> protective_coating
surfactant                 --constituent_of        --> surface_functionalization
test_medium                --mass_transport        --> adsorbate
test_medium                --mass_transport        --> contaminant
test_medium                --mass_transport        --> corrosive_species
```

### intrinsic_material_system

#### `composite`

Required coarse roles `['active_layer']` · required fine-role groups `—` · minimum nodes 2 (material 2) · minimum physical edges 1 · any-of relation groups 0

Required relations: `constituent_of`

**Roles 8**: `active_layer` · `additive` · `condition` · `mechanism` · `process` · `recognition_interface` · `species` · `structural_phase`

**Edges 11**

```
active_layer               --constituent_of        --> active_layer
active_layer               --space_charge_junction --> active_layer
active_layer               --surface_binding       --> species
additive                   --constituent_of        --> active_layer
additive                   --electronic_contact    --> active_layer
condition                  --operating_condition   --> active_layer
mechanism                  --mechanism_effect      --> active_layer
process                    --process_treatment     --> active_layer
recognition_interface      --constituent_of        --> active_layer
recognition_interface      --surface_binding       --> species
structural_phase           --constituent_of        --> active_layer
```

#### `heterostructure`

Required coarse roles `['active_layer']` · required fine-role groups `—` · minimum nodes 2 (material 2) · minimum physical edges 1 · any-of relation groups 1

Any-of relation groups: {`space_charge_junction`, `electronic_contact`, `constituent_of`}

**Roles 6**: `active_layer` · `additive` · `condition` · `mechanism` · `process` · `species`

**Edges 7**

```
active_layer               --constituent_of        --> active_layer
active_layer               --space_charge_junction --> active_layer
active_layer               --surface_binding       --> species
additive                   --electronic_contact    --> active_layer
condition                  --operating_condition   --> active_layer
mechanism                  --mechanism_effect      --> active_layer
process                    --process_treatment     --> active_layer
```

#### `process_conditioned_material`

Required coarse roles `['active_layer']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Any-of relation groups: {`process_treatment`, `operating_condition`}

**Roles 7**: `active_layer` · `additive` · `condition` · `mechanism` · `process` · `recognition_interface` · `species`

**Edges 10**

```
active_layer               --constituent_of        --> active_layer
active_layer               --space_charge_junction --> active_layer
active_layer               --surface_binding       --> species
additive                   --constituent_of        --> active_layer
additive                   --electronic_contact    --> active_layer
condition                  --operating_condition   --> active_layer
condition                  --operating_condition   --> process
mechanism                  --mechanism_effect      --> active_layer
process                    --process_treatment     --> active_layer
recognition_interface      --constituent_of        --> active_layer
```

#### `single_material`

Required coarse roles `['active_layer']` · required fine-role groups `—` · minimum nodes 1 (material 1) · minimum physical edges 0 · any-of relation groups 0

**Roles 4**: `active_layer` · `condition` · `mechanism` · `process`

**Edges 3**

```
condition                  --operating_condition   --> active_layer
mechanism                  --mechanism_effect      --> active_layer
process                    --process_treatment     --> active_layer
```

#### `surface_adsorption_pair`

Required coarse roles `['active_layer', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `surface_binding`

**Roles 7**: `active_layer` · `additive` · `condition` · `mechanism` · `process` · `recognition_interface` · `species`

**Edges 8**

```
active_layer               --constituent_of        --> active_layer
active_layer               --surface_binding       --> species
additive                   --constituent_of        --> active_layer
condition                  --operating_condition   --> active_layer
mechanism                  --mechanism_effect      --> active_layer
process                    --process_treatment     --> active_layer
recognition_interface      --constituent_of        --> active_layer
recognition_interface      --surface_binding       --> species
```

### junction_stack_device

#### `light_emitter`

Required coarse roles `['electrode', 'active_layer']` · required fine-role groups `[['emissive_layer']]` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `electronic_contact`

**Roles 22**: `absorber` · `active_layer` · `additive` · `bias_voltage` · `binder` · `buffer_layer` · `conductive_additive` · `current_collector` · `diffusion_layer` · `dopant` · `electrode` · `electron_transport_layer` · `emissive_layer` · `encapsulation_layer` · `hole_transport_layer` · `illumination` · `process` · `substrate` · `surfactant` · `temperature` · `thermal_path` · `transport_layer`

**Edges 41**

```
absorber                   --energy_transfer       --> absorber
absorber                   --space_charge_junction --> absorber
absorber                   --thermal_transport     --> thermal_path
active_layer               --constituent_of        --> absorber
additive                   --constituent_of        --> absorber
bias_voltage               --operating_condition   --> absorber
bias_voltage               --operating_condition   --> electrode
binder                     --constituent_of        --> buffer_layer  [selector alternative]
binder                     --constituent_of        --> diffusion_layer  [selector alternative]
binder                     --constituent_of        --> electron_transport_layer  [selector alternative]
binder                     --constituent_of        --> hole_transport_layer  [selector alternative]
conductive_additive        --constituent_of        --> buffer_layer  [selector alternative]
conductive_additive        --constituent_of        --> diffusion_layer  [selector alternative]
conductive_additive        --constituent_of        --> electron_transport_layer  [selector alternative]
conductive_additive        --constituent_of        --> hole_transport_layer  [selector alternative]
dopant                     --constituent_of        --> buffer_layer  [selector alternative]
dopant                     --constituent_of        --> diffusion_layer  [selector alternative]
dopant                     --constituent_of        --> electron_transport_layer  [selector alternative]
dopant                     --constituent_of        --> hole_transport_layer  [selector alternative]
electrode                  --electronic_contact    --> current_collector
electrode                  --electronic_contact    --> emissive_layer
electrode                  --electronic_contact    --> transport_layer
emissive_layer             --electronic_contact    --> transport_layer
encapsulation_layer        --protective_barrier    --> absorber
encapsulation_layer        --protective_barrier    --> electrode
illumination               --optical_excitation    --> emissive_layer
process                    --process_treatment     --> absorber
process                    --process_treatment     --> electrode
process                    --process_treatment     --> transport_layer
substrate                  --mechanical_support    --> absorber
substrate                  --mechanical_support    --> electrode
substrate                  --mechanical_support    --> transport_layer
substrate                  --thermal_transport     --> thermal_path
surfactant                 --constituent_of        --> buffer_layer  [selector alternative]
surfactant                 --constituent_of        --> diffusion_layer  [selector alternative]
surfactant                 --constituent_of        --> electron_transport_layer  [selector alternative]
surfactant                 --constituent_of        --> hole_transport_layer  [selector alternative]
temperature                --operating_condition   --> absorber
transport_layer            --electronic_contact    --> electrode
transport_layer            --electronic_contact    --> emissive_layer
transport_layer            --space_charge_junction --> emissive_layer
```

#### `photodetector`

Required coarse roles `['electrode', 'active_layer']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `electronic_contact`, `optical_excitation`

Any-of relation groups: {`space_charge_junction`, `interfacial_charge_transfer`}

**Roles 21**: `absorber` · `active_layer` · `additive` · `bias_voltage` · `binder` · `buffer_layer` · `conductive_additive` · `current_collector` · `diffusion_layer` · `dopant` · `electrode` · `electron_transport_layer` · `encapsulation_layer` · `hole_transport_layer` · `illumination` · `process` · `substrate` · `surfactant` · `temperature` · `thermal_path` · `transport_layer`

**Edges 39**

```
absorber                   --space_charge_junction --> absorber
absorber                   --thermal_transport     --> thermal_path
active_layer               --constituent_of        --> absorber
additive                   --constituent_of        --> absorber
bias_voltage               --operating_condition   --> absorber
bias_voltage               --operating_condition   --> electrode
binder                     --constituent_of        --> buffer_layer  [selector alternative]
binder                     --constituent_of        --> diffusion_layer  [selector alternative]
binder                     --constituent_of        --> electron_transport_layer  [selector alternative]
binder                     --constituent_of        --> hole_transport_layer  [selector alternative]
conductive_additive        --constituent_of        --> buffer_layer  [selector alternative]
conductive_additive        --constituent_of        --> diffusion_layer  [selector alternative]
conductive_additive        --constituent_of        --> electron_transport_layer  [selector alternative]
conductive_additive        --constituent_of        --> hole_transport_layer  [selector alternative]
dopant                     --constituent_of        --> buffer_layer  [selector alternative]
dopant                     --constituent_of        --> diffusion_layer  [selector alternative]
dopant                     --constituent_of        --> electron_transport_layer  [selector alternative]
dopant                     --constituent_of        --> hole_transport_layer  [selector alternative]
electrode                  --electronic_contact    --> absorber
electrode                  --electronic_contact    --> current_collector
electrode                  --electronic_contact    --> transport_layer
electrode                  --interfacial_charge_transfer--> absorber
electrode                  --space_charge_junction --> absorber
encapsulation_layer        --protective_barrier    --> absorber
encapsulation_layer        --protective_barrier    --> electrode
illumination               --optical_excitation    --> absorber
process                    --process_treatment     --> absorber
process                    --process_treatment     --> electrode
process                    --process_treatment     --> transport_layer
substrate                  --mechanical_support    --> absorber
substrate                  --mechanical_support    --> electrode
substrate                  --mechanical_support    --> transport_layer
substrate                  --thermal_transport     --> thermal_path
surfactant                 --constituent_of        --> buffer_layer  [selector alternative]
surfactant                 --constituent_of        --> diffusion_layer  [selector alternative]
surfactant                 --constituent_of        --> electron_transport_layer  [selector alternative]
surfactant                 --constituent_of        --> hole_transport_layer  [selector alternative]
temperature                --operating_condition   --> absorber
transport_layer            --space_charge_junction --> absorber
```

#### `pin_stack`

Required coarse roles `['electrode', 'active_layer', 'transport_layer']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `electronic_contact`, `space_charge_junction`

**Roles 20**: `absorber` · `active_layer` · `additive` · `bias_voltage` · `binder` · `buffer_layer` · `conductive_additive` · `current_collector` · `diffusion_layer` · `dopant` · `electrode` · `electron_transport_layer` · `encapsulation_layer` · `hole_transport_layer` · `process` · `substrate` · `surfactant` · `temperature` · `thermal_path` · `transport_layer`

**Edges 37**

```
absorber                   --space_charge_junction --> transport_layer
absorber                   --thermal_transport     --> thermal_path
active_layer               --constituent_of        --> absorber
additive                   --constituent_of        --> absorber
bias_voltage               --operating_condition   --> absorber
bias_voltage               --operating_condition   --> electrode
binder                     --constituent_of        --> buffer_layer  [selector alternative]
binder                     --constituent_of        --> diffusion_layer  [selector alternative]
binder                     --constituent_of        --> electron_transport_layer  [selector alternative]
binder                     --constituent_of        --> hole_transport_layer  [selector alternative]
conductive_additive        --constituent_of        --> buffer_layer  [selector alternative]
conductive_additive        --constituent_of        --> diffusion_layer  [selector alternative]
conductive_additive        --constituent_of        --> electron_transport_layer  [selector alternative]
conductive_additive        --constituent_of        --> hole_transport_layer  [selector alternative]
dopant                     --constituent_of        --> buffer_layer  [selector alternative]
dopant                     --constituent_of        --> diffusion_layer  [selector alternative]
dopant                     --constituent_of        --> electron_transport_layer  [selector alternative]
dopant                     --constituent_of        --> hole_transport_layer  [selector alternative]
electrode                  --electronic_contact    --> absorber
electrode                  --electronic_contact    --> current_collector
electrode                  --electronic_contact    --> transport_layer
encapsulation_layer        --protective_barrier    --> absorber
encapsulation_layer        --protective_barrier    --> electrode
process                    --process_treatment     --> absorber
process                    --process_treatment     --> electrode
process                    --process_treatment     --> transport_layer
substrate                  --mechanical_support    --> absorber
substrate                  --mechanical_support    --> electrode
substrate                  --mechanical_support    --> transport_layer
substrate                  --thermal_transport     --> thermal_path
surfactant                 --constituent_of        --> buffer_layer  [selector alternative]
surfactant                 --constituent_of        --> diffusion_layer  [selector alternative]
surfactant                 --constituent_of        --> electron_transport_layer  [selector alternative]
surfactant                 --constituent_of        --> hole_transport_layer  [selector alternative]
temperature                --operating_condition   --> absorber
transport_layer            --electronic_contact    --> electrode
transport_layer            --space_charge_junction --> absorber
```

#### `pn_diode`

Required coarse roles `['electrode', 'active_layer']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `electronic_contact`, `space_charge_junction`

**Roles 21**: `absorber` · `active_layer` · `additive` · `bias_voltage` · `binder` · `buffer_layer` · `conductive_additive` · `current_collector` · `diffusion_layer` · `dopant` · `electrode` · `electron_transport_layer` · `encapsulation_layer` · `hole_transport_layer` · `illumination` · `process` · `substrate` · `surfactant` · `temperature` · `thermal_path` · `transport_layer`

**Edges 36**

```
absorber                   --electronic_contact    --> electrode
absorber                   --space_charge_junction --> absorber
absorber                   --thermal_transport     --> thermal_path
active_layer               --constituent_of        --> absorber
additive                   --constituent_of        --> absorber
bias_voltage               --operating_condition   --> absorber
bias_voltage               --operating_condition   --> electrode
binder                     --constituent_of        --> buffer_layer  [selector alternative]
binder                     --constituent_of        --> diffusion_layer  [selector alternative]
binder                     --constituent_of        --> electron_transport_layer  [selector alternative]
binder                     --constituent_of        --> hole_transport_layer  [selector alternative]
conductive_additive        --constituent_of        --> buffer_layer  [selector alternative]
conductive_additive        --constituent_of        --> diffusion_layer  [selector alternative]
conductive_additive        --constituent_of        --> electron_transport_layer  [selector alternative]
conductive_additive        --constituent_of        --> hole_transport_layer  [selector alternative]
dopant                     --constituent_of        --> buffer_layer  [selector alternative]
dopant                     --constituent_of        --> diffusion_layer  [selector alternative]
dopant                     --constituent_of        --> electron_transport_layer  [selector alternative]
dopant                     --constituent_of        --> hole_transport_layer  [selector alternative]
electrode                  --electronic_contact    --> absorber
electrode                  --electronic_contact    --> current_collector
encapsulation_layer        --protective_barrier    --> absorber
encapsulation_layer        --protective_barrier    --> electrode
illumination               --optical_excitation    --> absorber
process                    --process_treatment     --> absorber
process                    --process_treatment     --> electrode
process                    --process_treatment     --> transport_layer
substrate                  --mechanical_support    --> absorber
substrate                  --mechanical_support    --> electrode
substrate                  --mechanical_support    --> transport_layer
substrate                  --thermal_transport     --> thermal_path
surfactant                 --constituent_of        --> buffer_layer  [selector alternative]
surfactant                 --constituent_of        --> diffusion_layer  [selector alternative]
surfactant                 --constituent_of        --> electron_transport_layer  [selector alternative]
surfactant                 --constituent_of        --> hole_transport_layer  [selector alternative]
temperature                --operating_condition   --> absorber
```

#### `schottky`

Required coarse roles `['electrode', 'active_layer']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `electronic_contact`, `space_charge_junction`

**Roles 21**: `absorber` · `active_layer` · `additive` · `bias_voltage` · `binder` · `buffer_layer` · `conductive_additive` · `current_collector` · `diffusion_layer` · `dopant` · `electrode` · `electron_transport_layer` · `encapsulation_layer` · `hole_transport_layer` · `illumination` · `process` · `substrate` · `surfactant` · `temperature` · `thermal_path` · `transport_layer`

**Edges 35**

```
absorber                   --thermal_transport     --> thermal_path
active_layer               --constituent_of        --> absorber
additive                   --constituent_of        --> absorber
bias_voltage               --operating_condition   --> absorber
bias_voltage               --operating_condition   --> electrode
binder                     --constituent_of        --> buffer_layer  [selector alternative]
binder                     --constituent_of        --> diffusion_layer  [selector alternative]
binder                     --constituent_of        --> electron_transport_layer  [selector alternative]
binder                     --constituent_of        --> hole_transport_layer  [selector alternative]
conductive_additive        --constituent_of        --> buffer_layer  [selector alternative]
conductive_additive        --constituent_of        --> diffusion_layer  [selector alternative]
conductive_additive        --constituent_of        --> electron_transport_layer  [selector alternative]
conductive_additive        --constituent_of        --> hole_transport_layer  [selector alternative]
dopant                     --constituent_of        --> buffer_layer  [selector alternative]
dopant                     --constituent_of        --> diffusion_layer  [selector alternative]
dopant                     --constituent_of        --> electron_transport_layer  [selector alternative]
dopant                     --constituent_of        --> hole_transport_layer  [selector alternative]
electrode                  --electronic_contact    --> absorber
electrode                  --electronic_contact    --> current_collector
electrode                  --space_charge_junction --> absorber
encapsulation_layer        --protective_barrier    --> absorber
encapsulation_layer        --protective_barrier    --> electrode
illumination               --optical_excitation    --> absorber
process                    --process_treatment     --> absorber
process                    --process_treatment     --> electrode
process                    --process_treatment     --> transport_layer
substrate                  --mechanical_support    --> absorber
substrate                  --mechanical_support    --> electrode
substrate                  --mechanical_support    --> transport_layer
substrate                  --thermal_transport     --> thermal_path
surfactant                 --constituent_of        --> buffer_layer  [selector alternative]
surfactant                 --constituent_of        --> diffusion_layer  [selector alternative]
surfactant                 --constituent_of        --> electron_transport_layer  [selector alternative]
surfactant                 --constituent_of        --> hole_transport_layer  [selector alternative]
temperature                --operating_condition   --> absorber
```

#### `solar_cell`

Required coarse roles `['electrode', 'active_layer']` · required fine-role groups `[['absorber']]` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `electronic_contact`, `optical_excitation`

Any-of relation groups: {`space_charge_junction`, `interfacial_charge_transfer`}

**Roles 21**: `absorber` · `active_layer` · `additive` · `bias_voltage` · `binder` · `buffer_layer` · `conductive_additive` · `current_collector` · `diffusion_layer` · `dopant` · `electrode` · `electron_transport_layer` · `encapsulation_layer` · `hole_transport_layer` · `illumination` · `process` · `substrate` · `surfactant` · `temperature` · `thermal_path` · `transport_layer`

**Edges 44**

```
absorber                   --electronic_contact    --> electrode
absorber                   --space_charge_junction --> absorber
absorber                   --space_charge_junction --> transport_layer
absorber                   --thermal_transport     --> thermal_path
active_layer               --constituent_of        --> absorber
additive                   --constituent_of        --> absorber
bias_voltage               --operating_condition   --> absorber
bias_voltage               --operating_condition   --> electrode
binder                     --constituent_of        --> buffer_layer  [selector alternative]
binder                     --constituent_of        --> diffusion_layer  [selector alternative]
binder                     --constituent_of        --> electron_transport_layer  [selector alternative]
binder                     --constituent_of        --> hole_transport_layer  [selector alternative]
conductive_additive        --constituent_of        --> buffer_layer  [selector alternative]
conductive_additive        --constituent_of        --> diffusion_layer  [selector alternative]
conductive_additive        --constituent_of        --> electron_transport_layer  [selector alternative]
conductive_additive        --constituent_of        --> hole_transport_layer  [selector alternative]
dopant                     --constituent_of        --> buffer_layer  [selector alternative]
dopant                     --constituent_of        --> diffusion_layer  [selector alternative]
dopant                     --constituent_of        --> electron_transport_layer  [selector alternative]
dopant                     --constituent_of        --> hole_transport_layer  [selector alternative]
electrode                  --electronic_contact    --> absorber
electrode                  --electronic_contact    --> current_collector
electrode                  --electronic_contact    --> electron_transport_layer
electrode                  --electronic_contact    --> transport_layer
electrode                  --space_charge_junction --> absorber
electron_transport_layer   --interfacial_charge_transfer--> absorber
encapsulation_layer        --protective_barrier    --> absorber
encapsulation_layer        --protective_barrier    --> electrode
illumination               --optical_excitation    --> absorber
process                    --process_treatment     --> absorber
process                    --process_treatment     --> electrode
process                    --process_treatment     --> transport_layer
substrate                  --mechanical_support    --> absorber
substrate                  --mechanical_support    --> electrode
substrate                  --mechanical_support    --> transport_layer
substrate                  --thermal_transport     --> thermal_path
surfactant                 --constituent_of        --> buffer_layer  [selector alternative]
surfactant                 --constituent_of        --> diffusion_layer  [selector alternative]
surfactant                 --constituent_of        --> electron_transport_layer  [selector alternative]
surfactant                 --constituent_of        --> hole_transport_layer  [selector alternative]
temperature                --operating_condition   --> absorber
transport_layer            --electronic_contact    --> absorber
transport_layer            --electronic_contact    --> electrode
transport_layer            --space_charge_junction --> absorber
```

#### `tandem`

Required coarse roles `['electrode', 'active_layer', 'transport_layer']` · required fine-role groups `—` · minimum nodes 2 (material 3) · minimum physical edges 1 · any-of relation groups 1

Required relations: `electronic_contact`, `optical_excitation`

Any-of relation groups: {`space_charge_junction`, `interfacial_charge_transfer`}

**Roles 21**: `absorber` · `active_layer` · `additive` · `bias_voltage` · `binder` · `buffer_layer` · `conductive_additive` · `current_collector` · `diffusion_layer` · `dopant` · `electrode` · `electron_transport_layer` · `encapsulation_layer` · `hole_transport_layer` · `illumination` · `process` · `substrate` · `surfactant` · `temperature` · `thermal_path` · `transport_layer`

**Edges 40**

```
absorber                   --space_charge_junction --> absorber
absorber                   --thermal_transport     --> thermal_path
active_layer               --constituent_of        --> absorber
additive                   --constituent_of        --> absorber
bias_voltage               --operating_condition   --> absorber
bias_voltage               --operating_condition   --> electrode
binder                     --constituent_of        --> buffer_layer  [selector alternative]
binder                     --constituent_of        --> diffusion_layer  [selector alternative]
binder                     --constituent_of        --> electron_transport_layer  [selector alternative]
binder                     --constituent_of        --> hole_transport_layer  [selector alternative]
conductive_additive        --constituent_of        --> buffer_layer  [selector alternative]
conductive_additive        --constituent_of        --> diffusion_layer  [selector alternative]
conductive_additive        --constituent_of        --> electron_transport_layer  [selector alternative]
conductive_additive        --constituent_of        --> hole_transport_layer  [selector alternative]
dopant                     --constituent_of        --> buffer_layer  [selector alternative]
dopant                     --constituent_of        --> diffusion_layer  [selector alternative]
dopant                     --constituent_of        --> electron_transport_layer  [selector alternative]
dopant                     --constituent_of        --> hole_transport_layer  [selector alternative]
electrode                  --electronic_contact    --> current_collector
electrode                  --electronic_contact    --> transport_layer
electrode                  --interfacial_charge_transfer--> absorber
encapsulation_layer        --protective_barrier    --> absorber
encapsulation_layer        --protective_barrier    --> electrode
illumination               --optical_excitation    --> absorber
process                    --process_treatment     --> absorber
process                    --process_treatment     --> electrode
process                    --process_treatment     --> transport_layer
substrate                  --mechanical_support    --> absorber
substrate                  --mechanical_support    --> electrode
substrate                  --mechanical_support    --> transport_layer
substrate                  --thermal_transport     --> thermal_path
surfactant                 --constituent_of        --> buffer_layer  [selector alternative]
surfactant                 --constituent_of        --> diffusion_layer  [selector alternative]
surfactant                 --constituent_of        --> electron_transport_layer  [selector alternative]
surfactant                 --constituent_of        --> hole_transport_layer  [selector alternative]
temperature                --operating_condition   --> absorber
transport_layer            --electronic_contact    --> electrode
transport_layer            --electronic_contact    --> transport_layer
transport_layer            --space_charge_junction --> absorber
transport_layer            --space_charge_junction --> transport_layer
```

### optical_assay

#### `colorimetric`

Required coarse roles `['active_layer', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `optical_excitation`

Any-of relation groups: {`reaction_conversion`, `surface_binding`, `phase_contact`, `catalytic_activation`}

**Roles 37**: `absorber` · `active_layer` · `antibody` · `aptamer` · `binder` · `binding_site` · `biological_medium` · `chelator` · `co_reactant` · `conductive_additive` · `contaminant` · `defect_site` · `detect_target` · `dopant` · `emissive_layer` · `enzyme` · `flexible_substrate` · `foam_template` · `guest_species` · `host_cavity` · `illumination` · `imprinted_site` · `ligand` · `microfluidic_channel` · `photocatalyst` · `probe` · `product` · `reactant` · `receptor` · `resonator` · `sensing_layer` · `species` · `substrate` · `surface_functionalization` · `surfactant` · `target_organism` · `test_medium`

**Edges 369**

```
absorber                   --constituent_of        --> absorber
absorber                   --constituent_of        --> emissive_layer
absorber                   --constituent_of        --> sensing_layer
absorber                   --energy_transfer       --> detect_target
absorber                   --energy_transfer       --> emissive_layer
absorber                   --energy_transfer       --> probe
absorber                   --energy_transfer       --> resonator
absorber                   --energy_transfer       --> sensing_layer
absorber                   --interfacial_charge_transfer--> absorber  [selector alternative]
absorber                   --interfacial_charge_transfer--> antibody
absorber                   --interfacial_charge_transfer--> aptamer
absorber                   --interfacial_charge_transfer--> chelator
absorber                   --interfacial_charge_transfer--> co_reactant
absorber                   --interfacial_charge_transfer--> detect_target
absorber                   --interfacial_charge_transfer--> emissive_layer  [selector alternative]
absorber                   --interfacial_charge_transfer--> enzyme
absorber                   --interfacial_charge_transfer--> host_cavity
absorber                   --interfacial_charge_transfer--> ligand
absorber                   --interfacial_charge_transfer--> photocatalyst  [selector alternative]
absorber                   --interfacial_charge_transfer--> probe
absorber                   --interfacial_charge_transfer--> product
absorber                   --interfacial_charge_transfer--> reactant
absorber                   --interfacial_charge_transfer--> receptor
absorber                   --interfacial_charge_transfer--> resonator  [selector alternative]
absorber                   --interfacial_charge_transfer--> sensing_layer  [selector alternative]
absorber                   --interfacial_charge_transfer--> surface_functionalization
absorber                   --phase_contact         --> biological_medium
absorber                   --phase_contact         --> detect_target
absorber                   --phase_contact         --> product
absorber                   --phase_contact         --> reactant
absorber                   --phase_contact         --> test_medium
absorber                   --surface_binding       --> detect_target
antibody                   --constituent_of        --> absorber
antibody                   --constituent_of        --> emissive_layer
antibody                   --constituent_of        --> probe
antibody                   --constituent_of        --> resonator
antibody                   --constituent_of        --> sensing_layer
antibody                   --constituent_of        --> surface_functionalization
antibody                   --phase_contact         --> biological_medium
antibody                   --phase_contact         --> detect_target
antibody                   --phase_contact         --> test_medium
antibody                   --surface_binding       --> detect_target
antibody                   --surface_binding       --> target_organism
aptamer                    --constituent_of        --> absorber
aptamer                    --constituent_of        --> emissive_layer
aptamer                    --constituent_of        --> probe
aptamer                    --constituent_of        --> resonator
aptamer                    --constituent_of        --> sensing_layer
aptamer                    --constituent_of        --> surface_functionalization
aptamer                    --phase_contact         --> biological_medium
aptamer                    --phase_contact         --> detect_target
aptamer                    --phase_contact         --> test_medium
aptamer                    --surface_binding       --> detect_target
aptamer                    --surface_binding       --> target_organism
binder                     --constituent_of        --> absorber
binder                     --constituent_of        --> emissive_layer
binder                     --constituent_of        --> resonator
binder                     --constituent_of        --> sensing_layer
binding_site               --constituent_of        --> absorber
binding_site               --constituent_of        --> emissive_layer
binding_site               --constituent_of        --> resonator
binding_site               --constituent_of        --> sensing_layer
binding_site               --constituent_of        --> surface_functionalization
binding_site               --interfacial_charge_transfer--> detect_target
binding_site               --interfacial_charge_transfer--> product
binding_site               --interfacial_charge_transfer--> reactant
binding_site               --phase_contact         --> biological_medium
binding_site               --phase_contact         --> test_medium
binding_site               --surface_binding       --> detect_target
binding_site               --surface_binding       --> target_organism
chelator                   --constituent_of        --> absorber
chelator                   --constituent_of        --> emissive_layer
chelator                   --constituent_of        --> resonator
chelator                   --constituent_of        --> sensing_layer
chelator                   --constituent_of        --> surface_functionalization
chelator                   --interfacial_charge_transfer--> detect_target
chelator                   --interfacial_charge_transfer--> product
chelator                   --interfacial_charge_transfer--> reactant
chelator                   --phase_contact         --> biological_medium
chelator                   --phase_contact         --> detect_target
chelator                   --phase_contact         --> test_medium
chelator                   --surface_binding       --> detect_target
co_reactant                --reaction_conversion   --> product
conductive_additive        --constituent_of        --> absorber
conductive_additive        --constituent_of        --> emissive_layer
conductive_additive        --constituent_of        --> resonator
conductive_additive        --constituent_of        --> sensing_layer
contaminant                --reaction_conversion   --> product
defect_site                --constituent_of        --> absorber
defect_site                --constituent_of        --> emissive_layer
defect_site                --constituent_of        --> resonator
defect_site                --constituent_of        --> sensing_layer
detect_target              --energy_transfer       --> absorber
detect_target              --energy_transfer       --> emissive_layer
detect_target              --energy_transfer       --> sensing_layer
detect_target              --reaction_conversion   --> product
dopant                     --constituent_of        --> absorber
dopant                     --constituent_of        --> emissive_layer
dopant                     --constituent_of        --> resonator
dopant                     --constituent_of        --> sensing_layer
emissive_layer             --constituent_of        --> emissive_layer
emissive_layer             --constituent_of        --> sensing_layer
emissive_layer             --energy_transfer       --> absorber
emissive_layer             --energy_transfer       --> detect_target
emissive_layer             --energy_transfer       --> emissive_layer
emissive_layer             --energy_transfer       --> probe
emissive_layer             --energy_transfer       --> product
emissive_layer             --energy_transfer       --> resonator
emissive_layer             --energy_transfer       --> sensing_layer
emissive_layer             --interfacial_charge_transfer--> absorber  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> antibody
emissive_layer             --interfacial_charge_transfer--> aptamer
emissive_layer             --interfacial_charge_transfer--> chelator
emissive_layer             --interfacial_charge_transfer--> co_reactant
emissive_layer             --interfacial_charge_transfer--> detect_target
emissive_layer             --interfacial_charge_transfer--> emissive_layer  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> enzyme
emissive_layer             --interfacial_charge_transfer--> host_cavity
emissive_layer             --interfacial_charge_transfer--> ligand
emissive_layer             --interfacial_charge_transfer--> photocatalyst  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> probe
emissive_layer             --interfacial_charge_transfer--> product
emissive_layer             --interfacial_charge_transfer--> reactant
emissive_layer             --interfacial_charge_transfer--> receptor
emissive_layer             --interfacial_charge_transfer--> resonator  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> sensing_layer  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> surface_functionalization
emissive_layer             --phase_contact         --> biological_medium
emissive_layer             --phase_contact         --> detect_target
emissive_layer             --phase_contact         --> product
emissive_layer             --phase_contact         --> reactant
emissive_layer             --phase_contact         --> test_medium
emissive_layer             --surface_binding       --> detect_target
enzyme                     --catalytic_activation  --> co_reactant  [selector alternative]
enzyme                     --catalytic_activation  --> reactant  [selector alternative]
enzyme                     --constituent_of        --> absorber
enzyme                     --constituent_of        --> emissive_layer
enzyme                     --constituent_of        --> probe
enzyme                     --constituent_of        --> resonator
enzyme                     --constituent_of        --> sensing_layer
enzyme                     --constituent_of        --> surface_functionalization
enzyme                     --interfacial_charge_transfer--> detect_target
enzyme                     --interfacial_charge_transfer--> product
enzyme                     --interfacial_charge_transfer--> reactant
enzyme                     --phase_contact         --> biological_medium
enzyme                     --phase_contact         --> co_reactant
enzyme                     --phase_contact         --> detect_target
enzyme                     --phase_contact         --> product
enzyme                     --phase_contact         --> reactant
enzyme                     --phase_contact         --> test_medium
enzyme                     --surface_binding       --> detect_target
flexible_substrate         --mechanical_support    --> absorber
flexible_substrate         --mechanical_support    --> antibody
flexible_substrate         --mechanical_support    --> aptamer
flexible_substrate         --mechanical_support    --> binding_site
flexible_substrate         --mechanical_support    --> chelator
flexible_substrate         --mechanical_support    --> emissive_layer
flexible_substrate         --mechanical_support    --> enzyme
flexible_substrate         --mechanical_support    --> host_cavity
flexible_substrate         --mechanical_support    --> imprinted_site
flexible_substrate         --mechanical_support    --> ligand
flexible_substrate         --mechanical_support    --> probe
flexible_substrate         --mechanical_support    --> receptor
flexible_substrate         --mechanical_support    --> resonator
flexible_substrate         --mechanical_support    --> sensing_layer
flexible_substrate         --mechanical_support    --> surface_functionalization
flexible_substrate         --phase_contact         --> detect_target
foam_template              --mechanical_support    --> sensing_layer
guest_species              --reaction_conversion   --> product
host_cavity                --constituent_of        --> absorber
host_cavity                --constituent_of        --> emissive_layer
host_cavity                --constituent_of        --> resonator
host_cavity                --constituent_of        --> sensing_layer
host_cavity                --constituent_of        --> surface_functionalization
host_cavity                --interfacial_charge_transfer--> detect_target
host_cavity                --interfacial_charge_transfer--> product
host_cavity                --interfacial_charge_transfer--> reactant
host_cavity                --phase_contact         --> biological_medium
host_cavity                --phase_contact         --> detect_target
host_cavity                --phase_contact         --> test_medium
host_cavity                --surface_binding       --> detect_target
host_cavity                --surface_binding       --> guest_species
illumination               --optical_excitation    --> absorber
illumination               --optical_excitation    --> active_layer
illumination               --optical_excitation    --> detect_target
illumination               --optical_excitation    --> guest_species
illumination               --optical_excitation    --> probe
illumination               --optical_excitation    --> product
illumination               --optical_excitation    --> reactant
illumination               --optical_excitation    --> sensing_layer
illumination               --optical_excitation    --> target_organism
imprinted_site             --constituent_of        --> absorber
imprinted_site             --constituent_of        --> emissive_layer
imprinted_site             --constituent_of        --> resonator
imprinted_site             --constituent_of        --> sensing_layer
imprinted_site             --constituent_of        --> surface_functionalization
imprinted_site             --phase_contact         --> biological_medium
imprinted_site             --phase_contact         --> detect_target
imprinted_site             --phase_contact         --> test_medium
imprinted_site             --surface_binding       --> detect_target
ligand                     --constituent_of        --> absorber
ligand                     --constituent_of        --> emissive_layer
ligand                     --constituent_of        --> resonator
ligand                     --constituent_of        --> sensing_layer
ligand                     --constituent_of        --> surface_functionalization
ligand                     --interfacial_charge_transfer--> detect_target
ligand                     --interfacial_charge_transfer--> product
ligand                     --interfacial_charge_transfer--> reactant
ligand                     --surface_binding       --> detect_target
microfluidic_channel       --mechanical_support    --> absorber
microfluidic_channel       --mechanical_support    --> antibody
microfluidic_channel       --mechanical_support    --> aptamer
microfluidic_channel       --mechanical_support    --> binding_site
microfluidic_channel       --mechanical_support    --> chelator
microfluidic_channel       --mechanical_support    --> emissive_layer
microfluidic_channel       --mechanical_support    --> enzyme
microfluidic_channel       --mechanical_support    --> host_cavity
microfluidic_channel       --mechanical_support    --> imprinted_site
microfluidic_channel       --mechanical_support    --> ligand
microfluidic_channel       --mechanical_support    --> probe
microfluidic_channel       --mechanical_support    --> receptor
microfluidic_channel       --mechanical_support    --> resonator
microfluidic_channel       --mechanical_support    --> sensing_layer
microfluidic_channel       --mechanical_support    --> surface_functionalization
microfluidic_channel       --phase_contact         --> detect_target
photocatalyst              --interfacial_charge_transfer--> absorber  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> emissive_layer  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> photocatalyst  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> resonator  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> sensing_layer  [selector alternative]
probe                      --catalytic_activation  --> co_reactant  [selector alternative]
probe                      --catalytic_activation  --> reactant  [selector alternative]
probe                      --constituent_of        --> absorber
probe                      --constituent_of        --> emissive_layer
probe                      --constituent_of        --> resonator
probe                      --constituent_of        --> sensing_layer
probe                      --constituent_of        --> surface_functionalization
probe                      --energy_transfer       --> absorber
probe                      --energy_transfer       --> detect_target
probe                      --energy_transfer       --> emissive_layer
probe                      --energy_transfer       --> product
probe                      --energy_transfer       --> resonator
probe                      --energy_transfer       --> sensing_layer
probe                      --interfacial_charge_transfer--> detect_target
probe                      --interfacial_charge_transfer--> product
probe                      --interfacial_charge_transfer--> reactant
probe                      --phase_contact         --> biological_medium
probe                      --phase_contact         --> detect_target
probe                      --phase_contact         --> product
probe                      --phase_contact         --> reactant
probe                      --phase_contact         --> test_medium
probe                      --surface_binding       --> detect_target
probe                      --surface_binding       --> target_organism
product                    --energy_transfer       --> emissive_layer
product                    --energy_transfer       --> sensing_layer
reactant                   --reaction_conversion   --> product
receptor                   --constituent_of        --> absorber
receptor                   --constituent_of        --> emissive_layer
receptor                   --constituent_of        --> probe
receptor                   --constituent_of        --> resonator
receptor                   --constituent_of        --> sensing_layer
receptor                   --constituent_of        --> surface_functionalization
receptor                   --interfacial_charge_transfer--> detect_target
receptor                   --interfacial_charge_transfer--> product
receptor                   --interfacial_charge_transfer--> reactant
receptor                   --phase_contact         --> biological_medium
receptor                   --phase_contact         --> detect_target
receptor                   --phase_contact         --> test_medium
receptor                   --surface_binding       --> detect_target
receptor                   --surface_binding       --> target_organism
resonator                  --constituent_of        --> emissive_layer
resonator                  --constituent_of        --> resonator
resonator                  --constituent_of        --> sensing_layer
resonator                  --energy_transfer       --> absorber
resonator                  --energy_transfer       --> emissive_layer
resonator                  --energy_transfer       --> probe
resonator                  --energy_transfer       --> sensing_layer
resonator                  --interfacial_charge_transfer--> absorber  [selector alternative]
resonator                  --interfacial_charge_transfer--> antibody
resonator                  --interfacial_charge_transfer--> aptamer
resonator                  --interfacial_charge_transfer--> chelator
resonator                  --interfacial_charge_transfer--> co_reactant
resonator                  --interfacial_charge_transfer--> detect_target
resonator                  --interfacial_charge_transfer--> emissive_layer  [selector alternative]
resonator                  --interfacial_charge_transfer--> enzyme
resonator                  --interfacial_charge_transfer--> host_cavity
resonator                  --interfacial_charge_transfer--> ligand
resonator                  --interfacial_charge_transfer--> photocatalyst  [selector alternative]
resonator                  --interfacial_charge_transfer--> probe
resonator                  --interfacial_charge_transfer--> product
resonator                  --interfacial_charge_transfer--> reactant
resonator                  --interfacial_charge_transfer--> receptor
resonator                  --interfacial_charge_transfer--> resonator  [selector alternative]
resonator                  --interfacial_charge_transfer--> sensing_layer  [selector alternative]
resonator                  --interfacial_charge_transfer--> surface_functionalization
resonator                  --phase_contact         --> biological_medium
resonator                  --phase_contact         --> detect_target
resonator                  --phase_contact         --> test_medium
resonator                  --surface_binding       --> detect_target
sensing_layer              --catalytic_activation  --> co_reactant  [selector alternative]
sensing_layer              --catalytic_activation  --> reactant  [selector alternative]
sensing_layer              --constituent_of        --> emissive_layer
sensing_layer              --constituent_of        --> sensing_layer
sensing_layer              --energy_transfer       --> absorber
sensing_layer              --energy_transfer       --> detect_target
sensing_layer              --energy_transfer       --> emissive_layer
sensing_layer              --energy_transfer       --> probe
sensing_layer              --energy_transfer       --> product
sensing_layer              --energy_transfer       --> resonator
sensing_layer              --interfacial_charge_transfer--> absorber  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> antibody
sensing_layer              --interfacial_charge_transfer--> aptamer
sensing_layer              --interfacial_charge_transfer--> chelator
sensing_layer              --interfacial_charge_transfer--> co_reactant
sensing_layer              --interfacial_charge_transfer--> detect_target
sensing_layer              --interfacial_charge_transfer--> emissive_layer  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> enzyme
sensing_layer              --interfacial_charge_transfer--> host_cavity
sensing_layer              --interfacial_charge_transfer--> ligand
sensing_layer              --interfacial_charge_transfer--> photocatalyst  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> probe
sensing_layer              --interfacial_charge_transfer--> product
sensing_layer              --interfacial_charge_transfer--> reactant
sensing_layer              --interfacial_charge_transfer--> receptor
sensing_layer              --interfacial_charge_transfer--> resonator  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> sensing_layer  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> surface_functionalization
sensing_layer              --phase_contact         --> biological_medium
sensing_layer              --phase_contact         --> co_reactant
sensing_layer              --phase_contact         --> detect_target
sensing_layer              --phase_contact         --> product
sensing_layer              --phase_contact         --> reactant
sensing_layer              --phase_contact         --> target_organism
sensing_layer              --phase_contact         --> test_medium
sensing_layer              --surface_binding       --> detect_target
sensing_layer              --surface_binding       --> target_organism
substrate                  --mechanical_support    --> absorber
substrate                  --mechanical_support    --> antibody
substrate                  --mechanical_support    --> aptamer
substrate                  --mechanical_support    --> binding_site
substrate                  --mechanical_support    --> chelator
substrate                  --mechanical_support    --> emissive_layer
substrate                  --mechanical_support    --> enzyme
substrate                  --mechanical_support    --> host_cavity
substrate                  --mechanical_support    --> imprinted_site
substrate                  --mechanical_support    --> ligand
substrate                  --mechanical_support    --> probe
substrate                  --mechanical_support    --> receptor
substrate                  --mechanical_support    --> resonator
substrate                  --mechanical_support    --> sensing_layer
substrate                  --mechanical_support    --> surface_functionalization
substrate                  --phase_contact         --> detect_target
surface_functionalization  --constituent_of        --> absorber
surface_functionalization  --constituent_of        --> emissive_layer
surface_functionalization  --constituent_of        --> resonator
surface_functionalization  --constituent_of        --> sensing_layer
surface_functionalization  --constituent_of        --> surface_functionalization
surface_functionalization  --interfacial_charge_transfer--> detect_target
surface_functionalization  --interfacial_charge_transfer--> product
surface_functionalization  --interfacial_charge_transfer--> reactant
surface_functionalization  --phase_contact         --> biological_medium
surface_functionalization  --phase_contact         --> detect_target
surface_functionalization  --phase_contact         --> test_medium
surface_functionalization  --surface_binding       --> detect_target
surface_functionalization  --surface_binding       --> target_organism
surfactant                 --constituent_of        --> absorber
surfactant                 --constituent_of        --> emissive_layer
surfactant                 --constituent_of        --> resonator
surfactant                 --constituent_of        --> sensing_layer
```

#### `fluorescence`

Required coarse roles `['active_layer', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `optical_excitation`

Any-of relation groups: {`energy_transfer`, `surface_binding`, `phase_contact`, `catalytic_activation`}

**Roles 37**: `absorber` · `active_layer` · `antibody` · `aptamer` · `binder` · `binding_site` · `biological_medium` · `chelator` · `co_reactant` · `conductive_additive` · `contaminant` · `defect_site` · `detect_target` · `dopant` · `emissive_layer` · `enzyme` · `flexible_substrate` · `foam_template` · `guest_species` · `host_cavity` · `illumination` · `imprinted_site` · `ligand` · `microfluidic_channel` · `photocatalyst` · `probe` · `product` · `reactant` · `receptor` · `resonator` · `sensing_layer` · `species` · `substrate` · `surface_functionalization` · `surfactant` · `target_organism` · `test_medium`

**Edges 422**

```
absorber                   --constituent_of        --> absorber
absorber                   --constituent_of        --> emissive_layer
absorber                   --constituent_of        --> sensing_layer
absorber                   --energy_transfer       --> detect_target
absorber                   --energy_transfer       --> emissive_layer
absorber                   --energy_transfer       --> probe
absorber                   --energy_transfer       --> resonator
absorber                   --energy_transfer       --> sensing_layer
absorber                   --interfacial_charge_transfer--> absorber  [selector alternative]
absorber                   --interfacial_charge_transfer--> antibody
absorber                   --interfacial_charge_transfer--> aptamer
absorber                   --interfacial_charge_transfer--> chelator
absorber                   --interfacial_charge_transfer--> co_reactant
absorber                   --interfacial_charge_transfer--> detect_target
absorber                   --interfacial_charge_transfer--> emissive_layer  [selector alternative]
absorber                   --interfacial_charge_transfer--> enzyme
absorber                   --interfacial_charge_transfer--> host_cavity
absorber                   --interfacial_charge_transfer--> ligand
absorber                   --interfacial_charge_transfer--> photocatalyst  [selector alternative]
absorber                   --interfacial_charge_transfer--> probe
absorber                   --interfacial_charge_transfer--> product
absorber                   --interfacial_charge_transfer--> reactant
absorber                   --interfacial_charge_transfer--> receptor
absorber                   --interfacial_charge_transfer--> resonator  [selector alternative]
absorber                   --interfacial_charge_transfer--> sensing_layer  [selector alternative]
absorber                   --interfacial_charge_transfer--> surface_functionalization
absorber                   --phase_contact         --> biological_medium
absorber                   --phase_contact         --> detect_target
absorber                   --phase_contact         --> product
absorber                   --phase_contact         --> reactant
absorber                   --phase_contact         --> test_medium
absorber                   --surface_binding       --> detect_target
antibody                   --constituent_of        --> absorber
antibody                   --constituent_of        --> emissive_layer
antibody                   --constituent_of        --> probe
antibody                   --constituent_of        --> resonator
antibody                   --constituent_of        --> sensing_layer
antibody                   --constituent_of        --> surface_functionalization
antibody                   --energy_transfer       --> antibody  [selector alternative]
antibody                   --energy_transfer       --> aptamer  [selector alternative]
antibody                   --energy_transfer       --> enzyme  [selector alternative]
antibody                   --energy_transfer       --> ligand  [selector alternative]
antibody                   --energy_transfer       --> probe  [selector alternative]
antibody                   --energy_transfer       --> receptor  [selector alternative]
antibody                   --energy_transfer       --> surface_functionalization  [selector alternative]
antibody                   --phase_contact         --> biological_medium
antibody                   --phase_contact         --> detect_target
antibody                   --phase_contact         --> test_medium
antibody                   --surface_binding       --> detect_target
antibody                   --surface_binding       --> target_organism
aptamer                    --constituent_of        --> absorber
aptamer                    --constituent_of        --> emissive_layer
aptamer                    --constituent_of        --> probe
aptamer                    --constituent_of        --> resonator
aptamer                    --constituent_of        --> sensing_layer
aptamer                    --constituent_of        --> surface_functionalization
aptamer                    --energy_transfer       --> antibody  [selector alternative]
aptamer                    --energy_transfer       --> aptamer  [selector alternative]
aptamer                    --energy_transfer       --> enzyme  [selector alternative]
aptamer                    --energy_transfer       --> ligand  [selector alternative]
aptamer                    --energy_transfer       --> probe  [selector alternative]
aptamer                    --energy_transfer       --> receptor  [selector alternative]
aptamer                    --energy_transfer       --> surface_functionalization  [selector alternative]
aptamer                    --phase_contact         --> biological_medium
aptamer                    --phase_contact         --> detect_target
aptamer                    --phase_contact         --> test_medium
aptamer                    --surface_binding       --> detect_target
aptamer                    --surface_binding       --> target_organism
binder                     --constituent_of        --> absorber
binder                     --constituent_of        --> emissive_layer
binder                     --constituent_of        --> resonator
binder                     --constituent_of        --> sensing_layer
binding_site               --constituent_of        --> absorber
binding_site               --constituent_of        --> emissive_layer
binding_site               --constituent_of        --> resonator
binding_site               --constituent_of        --> sensing_layer
binding_site               --constituent_of        --> surface_functionalization
binding_site               --interfacial_charge_transfer--> detect_target
binding_site               --interfacial_charge_transfer--> product
binding_site               --interfacial_charge_transfer--> reactant
binding_site               --phase_contact         --> biological_medium
binding_site               --phase_contact         --> test_medium
binding_site               --surface_binding       --> detect_target
binding_site               --surface_binding       --> target_organism
chelator                   --constituent_of        --> absorber
chelator                   --constituent_of        --> emissive_layer
chelator                   --constituent_of        --> resonator
chelator                   --constituent_of        --> sensing_layer
chelator                   --constituent_of        --> surface_functionalization
chelator                   --interfacial_charge_transfer--> detect_target
chelator                   --interfacial_charge_transfer--> product
chelator                   --interfacial_charge_transfer--> reactant
chelator                   --phase_contact         --> biological_medium
chelator                   --phase_contact         --> detect_target
chelator                   --phase_contact         --> test_medium
chelator                   --surface_binding       --> detect_target
co_reactant                --energy_transfer       --> probe  [selector alternative]
co_reactant                --reaction_conversion   --> product
conductive_additive        --constituent_of        --> absorber
conductive_additive        --constituent_of        --> emissive_layer
conductive_additive        --constituent_of        --> resonator
conductive_additive        --constituent_of        --> sensing_layer
contaminant                --reaction_conversion   --> product
defect_site                --constituent_of        --> absorber
defect_site                --constituent_of        --> emissive_layer
defect_site                --constituent_of        --> resonator
defect_site                --constituent_of        --> sensing_layer
detect_target              --energy_transfer       --> absorber
detect_target              --energy_transfer       --> emissive_layer
detect_target              --energy_transfer       --> probe  [selector alternative]
detect_target              --energy_transfer       --> sensing_layer
detect_target              --reaction_conversion   --> product
dopant                     --constituent_of        --> absorber
dopant                     --constituent_of        --> emissive_layer
dopant                     --constituent_of        --> resonator
dopant                     --constituent_of        --> sensing_layer
emissive_layer             --constituent_of        --> emissive_layer
emissive_layer             --constituent_of        --> sensing_layer
emissive_layer             --energy_transfer       --> absorber
emissive_layer             --energy_transfer       --> detect_target
emissive_layer             --energy_transfer       --> emissive_layer
emissive_layer             --energy_transfer       --> probe
emissive_layer             --energy_transfer       --> product
emissive_layer             --energy_transfer       --> resonator
emissive_layer             --energy_transfer       --> sensing_layer
emissive_layer             --interfacial_charge_transfer--> absorber  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> antibody
emissive_layer             --interfacial_charge_transfer--> aptamer
emissive_layer             --interfacial_charge_transfer--> chelator
emissive_layer             --interfacial_charge_transfer--> co_reactant
emissive_layer             --interfacial_charge_transfer--> detect_target
emissive_layer             --interfacial_charge_transfer--> emissive_layer  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> enzyme
emissive_layer             --interfacial_charge_transfer--> host_cavity
emissive_layer             --interfacial_charge_transfer--> ligand
emissive_layer             --interfacial_charge_transfer--> photocatalyst  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> probe
emissive_layer             --interfacial_charge_transfer--> product
emissive_layer             --interfacial_charge_transfer--> reactant
emissive_layer             --interfacial_charge_transfer--> receptor
emissive_layer             --interfacial_charge_transfer--> resonator  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> sensing_layer  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> surface_functionalization
emissive_layer             --phase_contact         --> biological_medium
emissive_layer             --phase_contact         --> detect_target
emissive_layer             --phase_contact         --> product
emissive_layer             --phase_contact         --> reactant
emissive_layer             --phase_contact         --> test_medium
emissive_layer             --surface_binding       --> detect_target
enzyme                     --catalytic_activation  --> co_reactant  [selector alternative]
enzyme                     --catalytic_activation  --> reactant  [selector alternative]
enzyme                     --constituent_of        --> absorber
enzyme                     --constituent_of        --> emissive_layer
enzyme                     --constituent_of        --> probe
enzyme                     --constituent_of        --> resonator
enzyme                     --constituent_of        --> sensing_layer
enzyme                     --constituent_of        --> surface_functionalization
enzyme                     --energy_transfer       --> antibody  [selector alternative]
enzyme                     --energy_transfer       --> aptamer  [selector alternative]
enzyme                     --energy_transfer       --> enzyme  [selector alternative]
enzyme                     --energy_transfer       --> ligand  [selector alternative]
enzyme                     --energy_transfer       --> probe  [selector alternative]
enzyme                     --energy_transfer       --> receptor  [selector alternative]
enzyme                     --energy_transfer       --> surface_functionalization  [selector alternative]
enzyme                     --interfacial_charge_transfer--> detect_target
enzyme                     --interfacial_charge_transfer--> product
enzyme                     --interfacial_charge_transfer--> reactant
enzyme                     --phase_contact         --> biological_medium
enzyme                     --phase_contact         --> co_reactant
enzyme                     --phase_contact         --> detect_target
enzyme                     --phase_contact         --> product
enzyme                     --phase_contact         --> reactant
enzyme                     --phase_contact         --> test_medium
enzyme                     --surface_binding       --> detect_target
flexible_substrate         --mechanical_support    --> absorber
flexible_substrate         --mechanical_support    --> antibody
flexible_substrate         --mechanical_support    --> aptamer
flexible_substrate         --mechanical_support    --> binding_site
flexible_substrate         --mechanical_support    --> chelator
flexible_substrate         --mechanical_support    --> emissive_layer
flexible_substrate         --mechanical_support    --> enzyme
flexible_substrate         --mechanical_support    --> host_cavity
flexible_substrate         --mechanical_support    --> imprinted_site
flexible_substrate         --mechanical_support    --> ligand
flexible_substrate         --mechanical_support    --> probe
flexible_substrate         --mechanical_support    --> receptor
flexible_substrate         --mechanical_support    --> resonator
flexible_substrate         --mechanical_support    --> sensing_layer
flexible_substrate         --mechanical_support    --> surface_functionalization
flexible_substrate         --phase_contact         --> detect_target
foam_template              --mechanical_support    --> sensing_layer
guest_species              --reaction_conversion   --> product
host_cavity                --constituent_of        --> absorber
host_cavity                --constituent_of        --> emissive_layer
host_cavity                --constituent_of        --> resonator
host_cavity                --constituent_of        --> sensing_layer
host_cavity                --constituent_of        --> surface_functionalization
host_cavity                --interfacial_charge_transfer--> detect_target
host_cavity                --interfacial_charge_transfer--> product
host_cavity                --interfacial_charge_transfer--> reactant
host_cavity                --phase_contact         --> biological_medium
host_cavity                --phase_contact         --> detect_target
host_cavity                --phase_contact         --> test_medium
host_cavity                --surface_binding       --> detect_target
host_cavity                --surface_binding       --> guest_species
illumination               --optical_excitation    --> active_layer
illumination               --optical_excitation    --> detect_target
illumination               --optical_excitation    --> emissive_layer
illumination               --optical_excitation    --> guest_species
illumination               --optical_excitation    --> probe
illumination               --optical_excitation    --> product
illumination               --optical_excitation    --> reactant
illumination               --optical_excitation    --> sensing_layer
illumination               --optical_excitation    --> target_organism
imprinted_site             --constituent_of        --> absorber
imprinted_site             --constituent_of        --> emissive_layer
imprinted_site             --constituent_of        --> resonator
imprinted_site             --constituent_of        --> sensing_layer
imprinted_site             --constituent_of        --> surface_functionalization
imprinted_site             --phase_contact         --> biological_medium
imprinted_site             --phase_contact         --> detect_target
imprinted_site             --phase_contact         --> test_medium
imprinted_site             --surface_binding       --> detect_target
ligand                     --constituent_of        --> absorber
ligand                     --constituent_of        --> emissive_layer
ligand                     --constituent_of        --> resonator
ligand                     --constituent_of        --> sensing_layer
ligand                     --constituent_of        --> surface_functionalization
ligand                     --energy_transfer       --> antibody  [selector alternative]
ligand                     --energy_transfer       --> aptamer  [selector alternative]
ligand                     --energy_transfer       --> enzyme  [selector alternative]
ligand                     --energy_transfer       --> ligand  [selector alternative]
ligand                     --energy_transfer       --> probe  [selector alternative]
ligand                     --energy_transfer       --> receptor  [selector alternative]
ligand                     --energy_transfer       --> surface_functionalization  [selector alternative]
ligand                     --interfacial_charge_transfer--> detect_target
ligand                     --interfacial_charge_transfer--> product
ligand                     --interfacial_charge_transfer--> reactant
ligand                     --surface_binding       --> detect_target
microfluidic_channel       --mechanical_support    --> absorber
microfluidic_channel       --mechanical_support    --> antibody
microfluidic_channel       --mechanical_support    --> aptamer
microfluidic_channel       --mechanical_support    --> binding_site
microfluidic_channel       --mechanical_support    --> chelator
microfluidic_channel       --mechanical_support    --> emissive_layer
microfluidic_channel       --mechanical_support    --> enzyme
microfluidic_channel       --mechanical_support    --> host_cavity
microfluidic_channel       --mechanical_support    --> imprinted_site
microfluidic_channel       --mechanical_support    --> ligand
microfluidic_channel       --mechanical_support    --> probe
microfluidic_channel       --mechanical_support    --> receptor
microfluidic_channel       --mechanical_support    --> resonator
microfluidic_channel       --mechanical_support    --> sensing_layer
microfluidic_channel       --mechanical_support    --> surface_functionalization
microfluidic_channel       --phase_contact         --> detect_target
photocatalyst              --interfacial_charge_transfer--> absorber  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> emissive_layer  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> photocatalyst  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> resonator  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> sensing_layer  [selector alternative]
probe                      --catalytic_activation  --> co_reactant  [selector alternative]
probe                      --catalytic_activation  --> reactant  [selector alternative]
probe                      --constituent_of        --> absorber
probe                      --constituent_of        --> emissive_layer
probe                      --constituent_of        --> resonator
probe                      --constituent_of        --> sensing_layer
probe                      --constituent_of        --> surface_functionalization
probe                      --energy_transfer       --> absorber
probe                      --energy_transfer       --> antibody  [selector alternative]
probe                      --energy_transfer       --> aptamer  [selector alternative]
probe                      --energy_transfer       --> detect_target
probe                      --energy_transfer       --> emissive_layer
probe                      --energy_transfer       --> enzyme  [selector alternative]
probe                      --energy_transfer       --> ligand  [selector alternative]
probe                      --energy_transfer       --> probe  [selector alternative]
probe                      --energy_transfer       --> product
probe                      --energy_transfer       --> receptor  [selector alternative]
probe                      --energy_transfer       --> resonator
probe                      --energy_transfer       --> sensing_layer
probe                      --energy_transfer       --> surface_functionalization  [selector alternative]
probe                      --interfacial_charge_transfer--> detect_target
probe                      --interfacial_charge_transfer--> product
probe                      --interfacial_charge_transfer--> reactant
probe                      --phase_contact         --> biological_medium
probe                      --phase_contact         --> detect_target
probe                      --phase_contact         --> product
probe                      --phase_contact         --> reactant
probe                      --phase_contact         --> test_medium
probe                      --surface_binding       --> detect_target
probe                      --surface_binding       --> target_organism
product                    --energy_transfer       --> emissive_layer
product                    --energy_transfer       --> probe  [selector alternative]
product                    --energy_transfer       --> sensing_layer
reactant                   --energy_transfer       --> probe  [selector alternative]
reactant                   --reaction_conversion   --> product
receptor                   --constituent_of        --> absorber
receptor                   --constituent_of        --> emissive_layer
receptor                   --constituent_of        --> probe
receptor                   --constituent_of        --> resonator
receptor                   --constituent_of        --> sensing_layer
receptor                   --constituent_of        --> surface_functionalization
receptor                   --energy_transfer       --> antibody  [selector alternative]
receptor                   --energy_transfer       --> aptamer  [selector alternative]
receptor                   --energy_transfer       --> enzyme  [selector alternative]
receptor                   --energy_transfer       --> ligand  [selector alternative]
receptor                   --energy_transfer       --> probe  [selector alternative]
receptor                   --energy_transfer       --> receptor  [selector alternative]
receptor                   --energy_transfer       --> surface_functionalization  [selector alternative]
receptor                   --interfacial_charge_transfer--> detect_target
receptor                   --interfacial_charge_transfer--> product
receptor                   --interfacial_charge_transfer--> reactant
receptor                   --phase_contact         --> biological_medium
receptor                   --phase_contact         --> detect_target
receptor                   --phase_contact         --> test_medium
receptor                   --surface_binding       --> detect_target
receptor                   --surface_binding       --> target_organism
resonator                  --constituent_of        --> emissive_layer
resonator                  --constituent_of        --> resonator
resonator                  --constituent_of        --> sensing_layer
resonator                  --energy_transfer       --> absorber
resonator                  --energy_transfer       --> emissive_layer
resonator                  --energy_transfer       --> probe
resonator                  --energy_transfer       --> sensing_layer
resonator                  --interfacial_charge_transfer--> absorber  [selector alternative]
resonator                  --interfacial_charge_transfer--> antibody
resonator                  --interfacial_charge_transfer--> aptamer
resonator                  --interfacial_charge_transfer--> chelator
resonator                  --interfacial_charge_transfer--> co_reactant
resonator                  --interfacial_charge_transfer--> detect_target
resonator                  --interfacial_charge_transfer--> emissive_layer  [selector alternative]
resonator                  --interfacial_charge_transfer--> enzyme
resonator                  --interfacial_charge_transfer--> host_cavity
resonator                  --interfacial_charge_transfer--> ligand
resonator                  --interfacial_charge_transfer--> photocatalyst  [selector alternative]
resonator                  --interfacial_charge_transfer--> probe
resonator                  --interfacial_charge_transfer--> product
resonator                  --interfacial_charge_transfer--> reactant
resonator                  --interfacial_charge_transfer--> receptor
resonator                  --interfacial_charge_transfer--> resonator  [selector alternative]
resonator                  --interfacial_charge_transfer--> sensing_layer  [selector alternative]
resonator                  --interfacial_charge_transfer--> surface_functionalization
resonator                  --phase_contact         --> biological_medium
resonator                  --phase_contact         --> detect_target
resonator                  --phase_contact         --> test_medium
resonator                  --surface_binding       --> detect_target
sensing_layer              --catalytic_activation  --> co_reactant  [selector alternative]
sensing_layer              --catalytic_activation  --> reactant  [selector alternative]
sensing_layer              --constituent_of        --> emissive_layer
sensing_layer              --constituent_of        --> sensing_layer
sensing_layer              --energy_transfer       --> absorber
sensing_layer              --energy_transfer       --> detect_target
sensing_layer              --energy_transfer       --> emissive_layer
sensing_layer              --energy_transfer       --> probe
sensing_layer              --energy_transfer       --> product
sensing_layer              --energy_transfer       --> resonator
sensing_layer              --interfacial_charge_transfer--> absorber  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> antibody
sensing_layer              --interfacial_charge_transfer--> aptamer
sensing_layer              --interfacial_charge_transfer--> chelator
sensing_layer              --interfacial_charge_transfer--> co_reactant
sensing_layer              --interfacial_charge_transfer--> detect_target
sensing_layer              --interfacial_charge_transfer--> emissive_layer  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> enzyme
sensing_layer              --interfacial_charge_transfer--> host_cavity
sensing_layer              --interfacial_charge_transfer--> ligand
sensing_layer              --interfacial_charge_transfer--> photocatalyst  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> probe
sensing_layer              --interfacial_charge_transfer--> product
sensing_layer              --interfacial_charge_transfer--> reactant
sensing_layer              --interfacial_charge_transfer--> receptor
sensing_layer              --interfacial_charge_transfer--> resonator  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> sensing_layer  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> surface_functionalization
sensing_layer              --phase_contact         --> biological_medium
sensing_layer              --phase_contact         --> co_reactant
sensing_layer              --phase_contact         --> detect_target
sensing_layer              --phase_contact         --> product
sensing_layer              --phase_contact         --> reactant
sensing_layer              --phase_contact         --> target_organism
sensing_layer              --phase_contact         --> test_medium
sensing_layer              --surface_binding       --> detect_target
sensing_layer              --surface_binding       --> target_organism
substrate                  --mechanical_support    --> absorber
substrate                  --mechanical_support    --> antibody
substrate                  --mechanical_support    --> aptamer
substrate                  --mechanical_support    --> binding_site
substrate                  --mechanical_support    --> chelator
substrate                  --mechanical_support    --> emissive_layer
substrate                  --mechanical_support    --> enzyme
substrate                  --mechanical_support    --> host_cavity
substrate                  --mechanical_support    --> imprinted_site
substrate                  --mechanical_support    --> ligand
substrate                  --mechanical_support    --> probe
substrate                  --mechanical_support    --> receptor
substrate                  --mechanical_support    --> resonator
substrate                  --mechanical_support    --> sensing_layer
substrate                  --mechanical_support    --> surface_functionalization
substrate                  --phase_contact         --> detect_target
surface_functionalization  --constituent_of        --> absorber
surface_functionalization  --constituent_of        --> emissive_layer
surface_functionalization  --constituent_of        --> resonator
surface_functionalization  --constituent_of        --> sensing_layer
surface_functionalization  --constituent_of        --> surface_functionalization
surface_functionalization  --energy_transfer       --> antibody  [selector alternative]
surface_functionalization  --energy_transfer       --> aptamer  [selector alternative]
surface_functionalization  --energy_transfer       --> enzyme  [selector alternative]
surface_functionalization  --energy_transfer       --> ligand  [selector alternative]
surface_functionalization  --energy_transfer       --> probe  [selector alternative]
surface_functionalization  --energy_transfer       --> receptor  [selector alternative]
surface_functionalization  --energy_transfer       --> surface_functionalization  [selector alternative]
surface_functionalization  --interfacial_charge_transfer--> detect_target
surface_functionalization  --interfacial_charge_transfer--> product
surface_functionalization  --interfacial_charge_transfer--> reactant
surface_functionalization  --phase_contact         --> biological_medium
surface_functionalization  --phase_contact         --> detect_target
surface_functionalization  --phase_contact         --> test_medium
surface_functionalization  --surface_binding       --> detect_target
surface_functionalization  --surface_binding       --> target_organism
surfactant                 --constituent_of        --> absorber
surfactant                 --constituent_of        --> emissive_layer
surfactant                 --constituent_of        --> resonator
surfactant                 --constituent_of        --> sensing_layer
```

#### `photoluminescence`

Required coarse roles `['active_layer']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `optical_excitation`

**Roles 36**: `absorber` · `active_layer` · `antibody` · `aptamer` · `binder` · `binding_site` · `biological_medium` · `chelator` · `co_reactant` · `conductive_additive` · `contaminant` · `defect_site` · `detect_target` · `dopant` · `emissive_layer` · `enzyme` · `flexible_substrate` · `foam_template` · `guest_species` · `host_cavity` · `illumination` · `imprinted_site` · `ligand` · `microfluidic_channel` · `photocatalyst` · `probe` · `product` · `reactant` · `receptor` · `resonator` · `sensing_layer` · `substrate` · `surface_functionalization` · `surfactant` · `target_organism` · `test_medium`

**Edges 417**

```
absorber                   --constituent_of        --> absorber
absorber                   --constituent_of        --> emissive_layer
absorber                   --constituent_of        --> sensing_layer
absorber                   --energy_transfer       --> detect_target
absorber                   --energy_transfer       --> emissive_layer
absorber                   --energy_transfer       --> probe
absorber                   --energy_transfer       --> resonator
absorber                   --energy_transfer       --> sensing_layer
absorber                   --interfacial_charge_transfer--> absorber  [selector alternative]
absorber                   --interfacial_charge_transfer--> antibody
absorber                   --interfacial_charge_transfer--> aptamer
absorber                   --interfacial_charge_transfer--> chelator
absorber                   --interfacial_charge_transfer--> co_reactant
absorber                   --interfacial_charge_transfer--> detect_target
absorber                   --interfacial_charge_transfer--> emissive_layer  [selector alternative]
absorber                   --interfacial_charge_transfer--> enzyme
absorber                   --interfacial_charge_transfer--> host_cavity
absorber                   --interfacial_charge_transfer--> ligand
absorber                   --interfacial_charge_transfer--> photocatalyst  [selector alternative]
absorber                   --interfacial_charge_transfer--> probe
absorber                   --interfacial_charge_transfer--> product
absorber                   --interfacial_charge_transfer--> reactant
absorber                   --interfacial_charge_transfer--> receptor
absorber                   --interfacial_charge_transfer--> resonator  [selector alternative]
absorber                   --interfacial_charge_transfer--> sensing_layer  [selector alternative]
absorber                   --interfacial_charge_transfer--> surface_functionalization
absorber                   --phase_contact         --> biological_medium
absorber                   --phase_contact         --> detect_target
absorber                   --phase_contact         --> product
absorber                   --phase_contact         --> reactant
absorber                   --phase_contact         --> test_medium
absorber                   --surface_binding       --> detect_target
antibody                   --constituent_of        --> absorber
antibody                   --constituent_of        --> emissive_layer
antibody                   --constituent_of        --> probe
antibody                   --constituent_of        --> resonator
antibody                   --constituent_of        --> sensing_layer
antibody                   --constituent_of        --> surface_functionalization
antibody                   --energy_transfer       --> antibody  [selector alternative]
antibody                   --energy_transfer       --> aptamer  [selector alternative]
antibody                   --energy_transfer       --> enzyme  [selector alternative]
antibody                   --energy_transfer       --> ligand  [selector alternative]
antibody                   --energy_transfer       --> probe  [selector alternative]
antibody                   --energy_transfer       --> receptor  [selector alternative]
antibody                   --energy_transfer       --> surface_functionalization  [selector alternative]
antibody                   --phase_contact         --> biological_medium
antibody                   --phase_contact         --> detect_target
antibody                   --phase_contact         --> test_medium
antibody                   --surface_binding       --> detect_target
antibody                   --surface_binding       --> target_organism
aptamer                    --constituent_of        --> absorber
aptamer                    --constituent_of        --> emissive_layer
aptamer                    --constituent_of        --> probe
aptamer                    --constituent_of        --> resonator
aptamer                    --constituent_of        --> sensing_layer
aptamer                    --constituent_of        --> surface_functionalization
aptamer                    --energy_transfer       --> antibody  [selector alternative]
aptamer                    --energy_transfer       --> aptamer  [selector alternative]
aptamer                    --energy_transfer       --> enzyme  [selector alternative]
aptamer                    --energy_transfer       --> ligand  [selector alternative]
aptamer                    --energy_transfer       --> probe  [selector alternative]
aptamer                    --energy_transfer       --> receptor  [selector alternative]
aptamer                    --energy_transfer       --> surface_functionalization  [selector alternative]
aptamer                    --phase_contact         --> biological_medium
aptamer                    --phase_contact         --> detect_target
aptamer                    --phase_contact         --> test_medium
aptamer                    --surface_binding       --> detect_target
aptamer                    --surface_binding       --> target_organism
binder                     --constituent_of        --> absorber
binder                     --constituent_of        --> emissive_layer
binder                     --constituent_of        --> resonator
binder                     --constituent_of        --> sensing_layer
binding_site               --constituent_of        --> absorber
binding_site               --constituent_of        --> emissive_layer
binding_site               --constituent_of        --> resonator
binding_site               --constituent_of        --> sensing_layer
binding_site               --constituent_of        --> surface_functionalization
binding_site               --interfacial_charge_transfer--> detect_target
binding_site               --interfacial_charge_transfer--> product
binding_site               --interfacial_charge_transfer--> reactant
binding_site               --phase_contact         --> biological_medium
binding_site               --phase_contact         --> test_medium
binding_site               --surface_binding       --> detect_target
binding_site               --surface_binding       --> target_organism
chelator                   --constituent_of        --> absorber
chelator                   --constituent_of        --> emissive_layer
chelator                   --constituent_of        --> resonator
chelator                   --constituent_of        --> sensing_layer
chelator                   --constituent_of        --> surface_functionalization
chelator                   --interfacial_charge_transfer--> detect_target
chelator                   --interfacial_charge_transfer--> product
chelator                   --interfacial_charge_transfer--> reactant
chelator                   --phase_contact         --> biological_medium
chelator                   --phase_contact         --> detect_target
chelator                   --phase_contact         --> test_medium
chelator                   --surface_binding       --> detect_target
co_reactant                --energy_transfer       --> probe  [selector alternative]
co_reactant                --reaction_conversion   --> product
conductive_additive        --constituent_of        --> absorber
conductive_additive        --constituent_of        --> emissive_layer
conductive_additive        --constituent_of        --> resonator
conductive_additive        --constituent_of        --> sensing_layer
contaminant                --reaction_conversion   --> product
defect_site                --constituent_of        --> absorber
defect_site                --constituent_of        --> emissive_layer
defect_site                --constituent_of        --> resonator
defect_site                --constituent_of        --> sensing_layer
detect_target              --energy_transfer       --> absorber
detect_target              --energy_transfer       --> emissive_layer
detect_target              --energy_transfer       --> probe  [selector alternative]
detect_target              --energy_transfer       --> sensing_layer
detect_target              --reaction_conversion   --> product
dopant                     --constituent_of        --> absorber
dopant                     --constituent_of        --> emissive_layer
dopant                     --constituent_of        --> resonator
dopant                     --constituent_of        --> sensing_layer
emissive_layer             --constituent_of        --> emissive_layer
emissive_layer             --constituent_of        --> sensing_layer
emissive_layer             --energy_transfer       --> absorber
emissive_layer             --energy_transfer       --> detect_target
emissive_layer             --energy_transfer       --> emissive_layer
emissive_layer             --energy_transfer       --> probe
emissive_layer             --energy_transfer       --> product
emissive_layer             --energy_transfer       --> resonator
emissive_layer             --energy_transfer       --> sensing_layer
emissive_layer             --interfacial_charge_transfer--> absorber  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> antibody
emissive_layer             --interfacial_charge_transfer--> aptamer
emissive_layer             --interfacial_charge_transfer--> chelator
emissive_layer             --interfacial_charge_transfer--> co_reactant
emissive_layer             --interfacial_charge_transfer--> detect_target
emissive_layer             --interfacial_charge_transfer--> emissive_layer  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> enzyme
emissive_layer             --interfacial_charge_transfer--> host_cavity
emissive_layer             --interfacial_charge_transfer--> ligand
emissive_layer             --interfacial_charge_transfer--> photocatalyst  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> probe
emissive_layer             --interfacial_charge_transfer--> product
emissive_layer             --interfacial_charge_transfer--> reactant
emissive_layer             --interfacial_charge_transfer--> receptor
emissive_layer             --interfacial_charge_transfer--> resonator  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> sensing_layer  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> surface_functionalization
emissive_layer             --phase_contact         --> biological_medium
emissive_layer             --phase_contact         --> detect_target
emissive_layer             --phase_contact         --> product
emissive_layer             --phase_contact         --> reactant
emissive_layer             --phase_contact         --> test_medium
emissive_layer             --surface_binding       --> detect_target
enzyme                     --constituent_of        --> absorber
enzyme                     --constituent_of        --> emissive_layer
enzyme                     --constituent_of        --> probe
enzyme                     --constituent_of        --> resonator
enzyme                     --constituent_of        --> sensing_layer
enzyme                     --constituent_of        --> surface_functionalization
enzyme                     --energy_transfer       --> antibody  [selector alternative]
enzyme                     --energy_transfer       --> aptamer  [selector alternative]
enzyme                     --energy_transfer       --> enzyme  [selector alternative]
enzyme                     --energy_transfer       --> ligand  [selector alternative]
enzyme                     --energy_transfer       --> probe  [selector alternative]
enzyme                     --energy_transfer       --> receptor  [selector alternative]
enzyme                     --energy_transfer       --> surface_functionalization  [selector alternative]
enzyme                     --interfacial_charge_transfer--> detect_target
enzyme                     --interfacial_charge_transfer--> product
enzyme                     --interfacial_charge_transfer--> reactant
enzyme                     --phase_contact         --> biological_medium
enzyme                     --phase_contact         --> co_reactant
enzyme                     --phase_contact         --> detect_target
enzyme                     --phase_contact         --> product
enzyme                     --phase_contact         --> reactant
enzyme                     --phase_contact         --> test_medium
enzyme                     --surface_binding       --> detect_target
flexible_substrate         --mechanical_support    --> absorber
flexible_substrate         --mechanical_support    --> antibody
flexible_substrate         --mechanical_support    --> aptamer
flexible_substrate         --mechanical_support    --> binding_site
flexible_substrate         --mechanical_support    --> chelator
flexible_substrate         --mechanical_support    --> emissive_layer
flexible_substrate         --mechanical_support    --> enzyme
flexible_substrate         --mechanical_support    --> host_cavity
flexible_substrate         --mechanical_support    --> imprinted_site
flexible_substrate         --mechanical_support    --> ligand
flexible_substrate         --mechanical_support    --> probe
flexible_substrate         --mechanical_support    --> receptor
flexible_substrate         --mechanical_support    --> resonator
flexible_substrate         --mechanical_support    --> sensing_layer
flexible_substrate         --mechanical_support    --> surface_functionalization
flexible_substrate         --phase_contact         --> detect_target
foam_template              --mechanical_support    --> sensing_layer
guest_species              --reaction_conversion   --> product
host_cavity                --constituent_of        --> absorber
host_cavity                --constituent_of        --> emissive_layer
host_cavity                --constituent_of        --> resonator
host_cavity                --constituent_of        --> sensing_layer
host_cavity                --constituent_of        --> surface_functionalization
host_cavity                --interfacial_charge_transfer--> detect_target
host_cavity                --interfacial_charge_transfer--> product
host_cavity                --interfacial_charge_transfer--> reactant
host_cavity                --phase_contact         --> biological_medium
host_cavity                --phase_contact         --> detect_target
host_cavity                --phase_contact         --> test_medium
host_cavity                --surface_binding       --> detect_target
host_cavity                --surface_binding       --> guest_species
illumination               --optical_excitation    --> absorber
illumination               --optical_excitation    --> active_layer
illumination               --optical_excitation    --> detect_target
illumination               --optical_excitation    --> emissive_layer
illumination               --optical_excitation    --> guest_species
illumination               --optical_excitation    --> probe
illumination               --optical_excitation    --> product
illumination               --optical_excitation    --> reactant
illumination               --optical_excitation    --> sensing_layer
illumination               --optical_excitation    --> target_organism
imprinted_site             --constituent_of        --> absorber
imprinted_site             --constituent_of        --> emissive_layer
imprinted_site             --constituent_of        --> resonator
imprinted_site             --constituent_of        --> sensing_layer
imprinted_site             --constituent_of        --> surface_functionalization
imprinted_site             --phase_contact         --> biological_medium
imprinted_site             --phase_contact         --> detect_target
imprinted_site             --phase_contact         --> test_medium
imprinted_site             --surface_binding       --> detect_target
ligand                     --constituent_of        --> absorber
ligand                     --constituent_of        --> emissive_layer
ligand                     --constituent_of        --> resonator
ligand                     --constituent_of        --> sensing_layer
ligand                     --constituent_of        --> surface_functionalization
ligand                     --energy_transfer       --> antibody  [selector alternative]
ligand                     --energy_transfer       --> aptamer  [selector alternative]
ligand                     --energy_transfer       --> enzyme  [selector alternative]
ligand                     --energy_transfer       --> ligand  [selector alternative]
ligand                     --energy_transfer       --> probe  [selector alternative]
ligand                     --energy_transfer       --> receptor  [selector alternative]
ligand                     --energy_transfer       --> surface_functionalization  [selector alternative]
ligand                     --interfacial_charge_transfer--> detect_target
ligand                     --interfacial_charge_transfer--> product
ligand                     --interfacial_charge_transfer--> reactant
ligand                     --surface_binding       --> detect_target
microfluidic_channel       --mechanical_support    --> absorber
microfluidic_channel       --mechanical_support    --> antibody
microfluidic_channel       --mechanical_support    --> aptamer
microfluidic_channel       --mechanical_support    --> binding_site
microfluidic_channel       --mechanical_support    --> chelator
microfluidic_channel       --mechanical_support    --> emissive_layer
microfluidic_channel       --mechanical_support    --> enzyme
microfluidic_channel       --mechanical_support    --> host_cavity
microfluidic_channel       --mechanical_support    --> imprinted_site
microfluidic_channel       --mechanical_support    --> ligand
microfluidic_channel       --mechanical_support    --> probe
microfluidic_channel       --mechanical_support    --> receptor
microfluidic_channel       --mechanical_support    --> resonator
microfluidic_channel       --mechanical_support    --> sensing_layer
microfluidic_channel       --mechanical_support    --> surface_functionalization
microfluidic_channel       --phase_contact         --> detect_target
photocatalyst              --interfacial_charge_transfer--> absorber  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> emissive_layer  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> photocatalyst  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> resonator  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> sensing_layer  [selector alternative]
probe                      --constituent_of        --> absorber
probe                      --constituent_of        --> emissive_layer
probe                      --constituent_of        --> resonator
probe                      --constituent_of        --> sensing_layer
probe                      --constituent_of        --> surface_functionalization
probe                      --energy_transfer       --> absorber
probe                      --energy_transfer       --> antibody  [selector alternative]
probe                      --energy_transfer       --> aptamer  [selector alternative]
probe                      --energy_transfer       --> detect_target
probe                      --energy_transfer       --> emissive_layer
probe                      --energy_transfer       --> enzyme  [selector alternative]
probe                      --energy_transfer       --> ligand  [selector alternative]
probe                      --energy_transfer       --> probe  [selector alternative]
probe                      --energy_transfer       --> product
probe                      --energy_transfer       --> receptor  [selector alternative]
probe                      --energy_transfer       --> resonator
probe                      --energy_transfer       --> sensing_layer
probe                      --energy_transfer       --> surface_functionalization  [selector alternative]
probe                      --interfacial_charge_transfer--> detect_target
probe                      --interfacial_charge_transfer--> product
probe                      --interfacial_charge_transfer--> reactant
probe                      --phase_contact         --> biological_medium
probe                      --phase_contact         --> detect_target
probe                      --phase_contact         --> product
probe                      --phase_contact         --> reactant
probe                      --phase_contact         --> test_medium
probe                      --surface_binding       --> detect_target
probe                      --surface_binding       --> target_organism
product                    --energy_transfer       --> emissive_layer
product                    --energy_transfer       --> probe  [selector alternative]
product                    --energy_transfer       --> sensing_layer
reactant                   --energy_transfer       --> probe  [selector alternative]
reactant                   --reaction_conversion   --> product
receptor                   --constituent_of        --> absorber
receptor                   --constituent_of        --> emissive_layer
receptor                   --constituent_of        --> probe
receptor                   --constituent_of        --> resonator
receptor                   --constituent_of        --> sensing_layer
receptor                   --constituent_of        --> surface_functionalization
receptor                   --energy_transfer       --> antibody  [selector alternative]
receptor                   --energy_transfer       --> aptamer  [selector alternative]
receptor                   --energy_transfer       --> enzyme  [selector alternative]
receptor                   --energy_transfer       --> ligand  [selector alternative]
receptor                   --energy_transfer       --> probe  [selector alternative]
receptor                   --energy_transfer       --> receptor  [selector alternative]
receptor                   --energy_transfer       --> surface_functionalization  [selector alternative]
receptor                   --interfacial_charge_transfer--> detect_target
receptor                   --interfacial_charge_transfer--> product
receptor                   --interfacial_charge_transfer--> reactant
receptor                   --phase_contact         --> biological_medium
receptor                   --phase_contact         --> detect_target
receptor                   --phase_contact         --> test_medium
receptor                   --surface_binding       --> detect_target
receptor                   --surface_binding       --> target_organism
resonator                  --constituent_of        --> emissive_layer
resonator                  --constituent_of        --> resonator
resonator                  --constituent_of        --> sensing_layer
resonator                  --energy_transfer       --> absorber
resonator                  --energy_transfer       --> emissive_layer
resonator                  --energy_transfer       --> probe
resonator                  --energy_transfer       --> sensing_layer
resonator                  --interfacial_charge_transfer--> absorber  [selector alternative]
resonator                  --interfacial_charge_transfer--> antibody
resonator                  --interfacial_charge_transfer--> aptamer
resonator                  --interfacial_charge_transfer--> chelator
resonator                  --interfacial_charge_transfer--> co_reactant
resonator                  --interfacial_charge_transfer--> detect_target
resonator                  --interfacial_charge_transfer--> emissive_layer  [selector alternative]
resonator                  --interfacial_charge_transfer--> enzyme
resonator                  --interfacial_charge_transfer--> host_cavity
resonator                  --interfacial_charge_transfer--> ligand
resonator                  --interfacial_charge_transfer--> photocatalyst  [selector alternative]
resonator                  --interfacial_charge_transfer--> probe
resonator                  --interfacial_charge_transfer--> product
resonator                  --interfacial_charge_transfer--> reactant
resonator                  --interfacial_charge_transfer--> receptor
resonator                  --interfacial_charge_transfer--> resonator  [selector alternative]
resonator                  --interfacial_charge_transfer--> sensing_layer  [selector alternative]
resonator                  --interfacial_charge_transfer--> surface_functionalization
resonator                  --phase_contact         --> biological_medium
resonator                  --phase_contact         --> detect_target
resonator                  --phase_contact         --> test_medium
resonator                  --surface_binding       --> detect_target
sensing_layer              --constituent_of        --> emissive_layer
sensing_layer              --constituent_of        --> sensing_layer
sensing_layer              --energy_transfer       --> absorber
sensing_layer              --energy_transfer       --> detect_target
sensing_layer              --energy_transfer       --> emissive_layer
sensing_layer              --energy_transfer       --> probe
sensing_layer              --energy_transfer       --> product
sensing_layer              --energy_transfer       --> resonator
sensing_layer              --interfacial_charge_transfer--> absorber  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> antibody
sensing_layer              --interfacial_charge_transfer--> aptamer
sensing_layer              --interfacial_charge_transfer--> chelator
sensing_layer              --interfacial_charge_transfer--> co_reactant
sensing_layer              --interfacial_charge_transfer--> detect_target
sensing_layer              --interfacial_charge_transfer--> emissive_layer  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> enzyme
sensing_layer              --interfacial_charge_transfer--> host_cavity
sensing_layer              --interfacial_charge_transfer--> ligand
sensing_layer              --interfacial_charge_transfer--> photocatalyst  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> probe
sensing_layer              --interfacial_charge_transfer--> product
sensing_layer              --interfacial_charge_transfer--> reactant
sensing_layer              --interfacial_charge_transfer--> receptor
sensing_layer              --interfacial_charge_transfer--> resonator  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> sensing_layer  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> surface_functionalization
sensing_layer              --phase_contact         --> biological_medium
sensing_layer              --phase_contact         --> co_reactant
sensing_layer              --phase_contact         --> detect_target
sensing_layer              --phase_contact         --> product
sensing_layer              --phase_contact         --> reactant
sensing_layer              --phase_contact         --> target_organism
sensing_layer              --phase_contact         --> test_medium
sensing_layer              --surface_binding       --> detect_target
sensing_layer              --surface_binding       --> target_organism
substrate                  --mechanical_support    --> absorber
substrate                  --mechanical_support    --> antibody
substrate                  --mechanical_support    --> aptamer
substrate                  --mechanical_support    --> binding_site
substrate                  --mechanical_support    --> chelator
substrate                  --mechanical_support    --> emissive_layer
substrate                  --mechanical_support    --> enzyme
substrate                  --mechanical_support    --> host_cavity
substrate                  --mechanical_support    --> imprinted_site
substrate                  --mechanical_support    --> ligand
substrate                  --mechanical_support    --> probe
substrate                  --mechanical_support    --> receptor
substrate                  --mechanical_support    --> resonator
substrate                  --mechanical_support    --> sensing_layer
substrate                  --mechanical_support    --> surface_functionalization
substrate                  --phase_contact         --> detect_target
surface_functionalization  --constituent_of        --> absorber
surface_functionalization  --constituent_of        --> emissive_layer
surface_functionalization  --constituent_of        --> resonator
surface_functionalization  --constituent_of        --> sensing_layer
surface_functionalization  --constituent_of        --> surface_functionalization
surface_functionalization  --energy_transfer       --> antibody  [selector alternative]
surface_functionalization  --energy_transfer       --> aptamer  [selector alternative]
surface_functionalization  --energy_transfer       --> enzyme  [selector alternative]
surface_functionalization  --energy_transfer       --> ligand  [selector alternative]
surface_functionalization  --energy_transfer       --> probe  [selector alternative]
surface_functionalization  --energy_transfer       --> receptor  [selector alternative]
surface_functionalization  --energy_transfer       --> surface_functionalization  [selector alternative]
surface_functionalization  --interfacial_charge_transfer--> detect_target
surface_functionalization  --interfacial_charge_transfer--> product
surface_functionalization  --interfacial_charge_transfer--> reactant
surface_functionalization  --phase_contact         --> biological_medium
surface_functionalization  --phase_contact         --> detect_target
surface_functionalization  --phase_contact         --> test_medium
surface_functionalization  --surface_binding       --> detect_target
surface_functionalization  --surface_binding       --> target_organism
surfactant                 --constituent_of        --> absorber
surfactant                 --constituent_of        --> emissive_layer
surfactant                 --constituent_of        --> resonator
surfactant                 --constituent_of        --> sensing_layer
```

#### `plasmonic_resonance`

Required coarse roles `['active_layer', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `optical_excitation`

Any-of relation groups: {`surface_binding`, `energy_transfer`, `phase_contact`}

**Roles 37**: `absorber` · `active_layer` · `antibody` · `aptamer` · `binder` · `binding_site` · `biological_medium` · `chelator` · `co_reactant` · `conductive_additive` · `contaminant` · `defect_site` · `detect_target` · `dopant` · `emissive_layer` · `enzyme` · `flexible_substrate` · `foam_template` · `guest_species` · `host_cavity` · `illumination` · `imprinted_site` · `ligand` · `microfluidic_channel` · `photocatalyst` · `probe` · `product` · `reactant` · `receptor` · `resonator` · `sensing_layer` · `species` · `substrate` · `surface_functionalization` · `surfactant` · `target_organism` · `test_medium`

**Edges 364**

```
absorber                   --constituent_of        --> absorber
absorber                   --constituent_of        --> emissive_layer
absorber                   --constituent_of        --> sensing_layer
absorber                   --energy_transfer       --> detect_target
absorber                   --energy_transfer       --> emissive_layer
absorber                   --energy_transfer       --> probe
absorber                   --energy_transfer       --> resonator
absorber                   --energy_transfer       --> sensing_layer
absorber                   --interfacial_charge_transfer--> absorber  [selector alternative]
absorber                   --interfacial_charge_transfer--> antibody
absorber                   --interfacial_charge_transfer--> aptamer
absorber                   --interfacial_charge_transfer--> chelator
absorber                   --interfacial_charge_transfer--> co_reactant
absorber                   --interfacial_charge_transfer--> detect_target
absorber                   --interfacial_charge_transfer--> emissive_layer  [selector alternative]
absorber                   --interfacial_charge_transfer--> enzyme
absorber                   --interfacial_charge_transfer--> host_cavity
absorber                   --interfacial_charge_transfer--> ligand
absorber                   --interfacial_charge_transfer--> photocatalyst  [selector alternative]
absorber                   --interfacial_charge_transfer--> probe
absorber                   --interfacial_charge_transfer--> product
absorber                   --interfacial_charge_transfer--> reactant
absorber                   --interfacial_charge_transfer--> receptor
absorber                   --interfacial_charge_transfer--> resonator  [selector alternative]
absorber                   --interfacial_charge_transfer--> sensing_layer  [selector alternative]
absorber                   --interfacial_charge_transfer--> surface_functionalization
absorber                   --phase_contact         --> biological_medium
absorber                   --phase_contact         --> detect_target
absorber                   --phase_contact         --> product
absorber                   --phase_contact         --> reactant
absorber                   --phase_contact         --> test_medium
absorber                   --surface_binding       --> detect_target
antibody                   --constituent_of        --> absorber
antibody                   --constituent_of        --> emissive_layer
antibody                   --constituent_of        --> probe
antibody                   --constituent_of        --> resonator
antibody                   --constituent_of        --> sensing_layer
antibody                   --constituent_of        --> surface_functionalization
antibody                   --phase_contact         --> biological_medium
antibody                   --phase_contact         --> detect_target
antibody                   --phase_contact         --> test_medium
antibody                   --surface_binding       --> detect_target
antibody                   --surface_binding       --> target_organism
aptamer                    --constituent_of        --> absorber
aptamer                    --constituent_of        --> emissive_layer
aptamer                    --constituent_of        --> probe
aptamer                    --constituent_of        --> resonator
aptamer                    --constituent_of        --> sensing_layer
aptamer                    --constituent_of        --> surface_functionalization
aptamer                    --phase_contact         --> biological_medium
aptamer                    --phase_contact         --> detect_target
aptamer                    --phase_contact         --> test_medium
aptamer                    --surface_binding       --> detect_target
aptamer                    --surface_binding       --> target_organism
binder                     --constituent_of        --> absorber
binder                     --constituent_of        --> emissive_layer
binder                     --constituent_of        --> resonator
binder                     --constituent_of        --> sensing_layer
binding_site               --constituent_of        --> absorber
binding_site               --constituent_of        --> emissive_layer
binding_site               --constituent_of        --> resonator
binding_site               --constituent_of        --> sensing_layer
binding_site               --constituent_of        --> surface_functionalization
binding_site               --interfacial_charge_transfer--> detect_target
binding_site               --interfacial_charge_transfer--> product
binding_site               --interfacial_charge_transfer--> reactant
binding_site               --phase_contact         --> biological_medium
binding_site               --phase_contact         --> test_medium
binding_site               --surface_binding       --> detect_target
binding_site               --surface_binding       --> target_organism
chelator                   --constituent_of        --> absorber
chelator                   --constituent_of        --> emissive_layer
chelator                   --constituent_of        --> resonator
chelator                   --constituent_of        --> sensing_layer
chelator                   --constituent_of        --> surface_functionalization
chelator                   --interfacial_charge_transfer--> detect_target
chelator                   --interfacial_charge_transfer--> product
chelator                   --interfacial_charge_transfer--> reactant
chelator                   --phase_contact         --> biological_medium
chelator                   --phase_contact         --> detect_target
chelator                   --phase_contact         --> test_medium
chelator                   --surface_binding       --> detect_target
co_reactant                --reaction_conversion   --> product
conductive_additive        --constituent_of        --> absorber
conductive_additive        --constituent_of        --> emissive_layer
conductive_additive        --constituent_of        --> resonator
conductive_additive        --constituent_of        --> sensing_layer
contaminant                --reaction_conversion   --> product
defect_site                --constituent_of        --> absorber
defect_site                --constituent_of        --> emissive_layer
defect_site                --constituent_of        --> resonator
defect_site                --constituent_of        --> sensing_layer
detect_target              --energy_transfer       --> absorber
detect_target              --energy_transfer       --> emissive_layer
detect_target              --energy_transfer       --> sensing_layer
detect_target              --reaction_conversion   --> product
dopant                     --constituent_of        --> absorber
dopant                     --constituent_of        --> emissive_layer
dopant                     --constituent_of        --> resonator
dopant                     --constituent_of        --> sensing_layer
emissive_layer             --constituent_of        --> emissive_layer
emissive_layer             --constituent_of        --> sensing_layer
emissive_layer             --energy_transfer       --> absorber
emissive_layer             --energy_transfer       --> detect_target
emissive_layer             --energy_transfer       --> emissive_layer
emissive_layer             --energy_transfer       --> probe
emissive_layer             --energy_transfer       --> product
emissive_layer             --energy_transfer       --> resonator
emissive_layer             --energy_transfer       --> sensing_layer
emissive_layer             --interfacial_charge_transfer--> absorber  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> antibody
emissive_layer             --interfacial_charge_transfer--> aptamer
emissive_layer             --interfacial_charge_transfer--> chelator
emissive_layer             --interfacial_charge_transfer--> co_reactant
emissive_layer             --interfacial_charge_transfer--> detect_target
emissive_layer             --interfacial_charge_transfer--> emissive_layer  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> enzyme
emissive_layer             --interfacial_charge_transfer--> host_cavity
emissive_layer             --interfacial_charge_transfer--> ligand
emissive_layer             --interfacial_charge_transfer--> photocatalyst  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> probe
emissive_layer             --interfacial_charge_transfer--> product
emissive_layer             --interfacial_charge_transfer--> reactant
emissive_layer             --interfacial_charge_transfer--> receptor
emissive_layer             --interfacial_charge_transfer--> resonator  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> sensing_layer  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> surface_functionalization
emissive_layer             --phase_contact         --> biological_medium
emissive_layer             --phase_contact         --> detect_target
emissive_layer             --phase_contact         --> product
emissive_layer             --phase_contact         --> reactant
emissive_layer             --phase_contact         --> test_medium
emissive_layer             --surface_binding       --> detect_target
enzyme                     --constituent_of        --> absorber
enzyme                     --constituent_of        --> emissive_layer
enzyme                     --constituent_of        --> probe
enzyme                     --constituent_of        --> resonator
enzyme                     --constituent_of        --> sensing_layer
enzyme                     --constituent_of        --> surface_functionalization
enzyme                     --interfacial_charge_transfer--> detect_target
enzyme                     --interfacial_charge_transfer--> product
enzyme                     --interfacial_charge_transfer--> reactant
enzyme                     --phase_contact         --> biological_medium
enzyme                     --phase_contact         --> co_reactant
enzyme                     --phase_contact         --> detect_target
enzyme                     --phase_contact         --> product
enzyme                     --phase_contact         --> reactant
enzyme                     --phase_contact         --> test_medium
enzyme                     --surface_binding       --> detect_target
flexible_substrate         --mechanical_support    --> absorber
flexible_substrate         --mechanical_support    --> antibody
flexible_substrate         --mechanical_support    --> aptamer
flexible_substrate         --mechanical_support    --> binding_site
flexible_substrate         --mechanical_support    --> chelator
flexible_substrate         --mechanical_support    --> emissive_layer
flexible_substrate         --mechanical_support    --> enzyme
flexible_substrate         --mechanical_support    --> host_cavity
flexible_substrate         --mechanical_support    --> imprinted_site
flexible_substrate         --mechanical_support    --> ligand
flexible_substrate         --mechanical_support    --> probe
flexible_substrate         --mechanical_support    --> receptor
flexible_substrate         --mechanical_support    --> resonator
flexible_substrate         --mechanical_support    --> sensing_layer
flexible_substrate         --mechanical_support    --> surface_functionalization
flexible_substrate         --phase_contact         --> detect_target
foam_template              --mechanical_support    --> sensing_layer
guest_species              --reaction_conversion   --> product
host_cavity                --constituent_of        --> absorber
host_cavity                --constituent_of        --> emissive_layer
host_cavity                --constituent_of        --> resonator
host_cavity                --constituent_of        --> sensing_layer
host_cavity                --constituent_of        --> surface_functionalization
host_cavity                --interfacial_charge_transfer--> detect_target
host_cavity                --interfacial_charge_transfer--> product
host_cavity                --interfacial_charge_transfer--> reactant
host_cavity                --phase_contact         --> biological_medium
host_cavity                --phase_contact         --> detect_target
host_cavity                --phase_contact         --> test_medium
host_cavity                --surface_binding       --> detect_target
host_cavity                --surface_binding       --> guest_species
illumination               --optical_excitation    --> absorber
illumination               --optical_excitation    --> active_layer
illumination               --optical_excitation    --> detect_target
illumination               --optical_excitation    --> guest_species
illumination               --optical_excitation    --> probe
illumination               --optical_excitation    --> product
illumination               --optical_excitation    --> reactant
illumination               --optical_excitation    --> resonator
illumination               --optical_excitation    --> sensing_layer
illumination               --optical_excitation    --> target_organism
imprinted_site             --constituent_of        --> absorber
imprinted_site             --constituent_of        --> emissive_layer
imprinted_site             --constituent_of        --> resonator
imprinted_site             --constituent_of        --> sensing_layer
imprinted_site             --constituent_of        --> surface_functionalization
imprinted_site             --phase_contact         --> biological_medium
imprinted_site             --phase_contact         --> detect_target
imprinted_site             --phase_contact         --> test_medium
imprinted_site             --surface_binding       --> detect_target
ligand                     --constituent_of        --> absorber
ligand                     --constituent_of        --> emissive_layer
ligand                     --constituent_of        --> resonator
ligand                     --constituent_of        --> sensing_layer
ligand                     --constituent_of        --> surface_functionalization
ligand                     --interfacial_charge_transfer--> detect_target
ligand                     --interfacial_charge_transfer--> product
ligand                     --interfacial_charge_transfer--> reactant
ligand                     --surface_binding       --> detect_target
microfluidic_channel       --mechanical_support    --> absorber
microfluidic_channel       --mechanical_support    --> antibody
microfluidic_channel       --mechanical_support    --> aptamer
microfluidic_channel       --mechanical_support    --> binding_site
microfluidic_channel       --mechanical_support    --> chelator
microfluidic_channel       --mechanical_support    --> emissive_layer
microfluidic_channel       --mechanical_support    --> enzyme
microfluidic_channel       --mechanical_support    --> host_cavity
microfluidic_channel       --mechanical_support    --> imprinted_site
microfluidic_channel       --mechanical_support    --> ligand
microfluidic_channel       --mechanical_support    --> probe
microfluidic_channel       --mechanical_support    --> receptor
microfluidic_channel       --mechanical_support    --> resonator
microfluidic_channel       --mechanical_support    --> sensing_layer
microfluidic_channel       --mechanical_support    --> surface_functionalization
microfluidic_channel       --phase_contact         --> detect_target
photocatalyst              --interfacial_charge_transfer--> absorber  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> emissive_layer  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> photocatalyst  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> resonator  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> sensing_layer  [selector alternative]
probe                      --constituent_of        --> absorber
probe                      --constituent_of        --> emissive_layer
probe                      --constituent_of        --> resonator
probe                      --constituent_of        --> sensing_layer
probe                      --constituent_of        --> surface_functionalization
probe                      --energy_transfer       --> absorber
probe                      --energy_transfer       --> detect_target
probe                      --energy_transfer       --> emissive_layer
probe                      --energy_transfer       --> product
probe                      --energy_transfer       --> resonator
probe                      --energy_transfer       --> sensing_layer
probe                      --interfacial_charge_transfer--> detect_target
probe                      --interfacial_charge_transfer--> product
probe                      --interfacial_charge_transfer--> reactant
probe                      --phase_contact         --> biological_medium
probe                      --phase_contact         --> detect_target
probe                      --phase_contact         --> product
probe                      --phase_contact         --> reactant
probe                      --phase_contact         --> test_medium
probe                      --surface_binding       --> detect_target
probe                      --surface_binding       --> target_organism
product                    --energy_transfer       --> emissive_layer
product                    --energy_transfer       --> sensing_layer
reactant                   --reaction_conversion   --> product
receptor                   --constituent_of        --> absorber
receptor                   --constituent_of        --> emissive_layer
receptor                   --constituent_of        --> probe
receptor                   --constituent_of        --> resonator
receptor                   --constituent_of        --> sensing_layer
receptor                   --constituent_of        --> surface_functionalization
receptor                   --interfacial_charge_transfer--> detect_target
receptor                   --interfacial_charge_transfer--> product
receptor                   --interfacial_charge_transfer--> reactant
receptor                   --phase_contact         --> biological_medium
receptor                   --phase_contact         --> detect_target
receptor                   --phase_contact         --> test_medium
receptor                   --surface_binding       --> detect_target
receptor                   --surface_binding       --> target_organism
resonator                  --constituent_of        --> emissive_layer
resonator                  --constituent_of        --> resonator
resonator                  --constituent_of        --> sensing_layer
resonator                  --energy_transfer       --> absorber
resonator                  --energy_transfer       --> emissive_layer
resonator                  --energy_transfer       --> probe
resonator                  --energy_transfer       --> sensing_layer
resonator                  --interfacial_charge_transfer--> absorber  [selector alternative]
resonator                  --interfacial_charge_transfer--> antibody
resonator                  --interfacial_charge_transfer--> aptamer
resonator                  --interfacial_charge_transfer--> chelator
resonator                  --interfacial_charge_transfer--> co_reactant
resonator                  --interfacial_charge_transfer--> detect_target
resonator                  --interfacial_charge_transfer--> emissive_layer  [selector alternative]
resonator                  --interfacial_charge_transfer--> enzyme
resonator                  --interfacial_charge_transfer--> host_cavity
resonator                  --interfacial_charge_transfer--> ligand
resonator                  --interfacial_charge_transfer--> photocatalyst  [selector alternative]
resonator                  --interfacial_charge_transfer--> probe
resonator                  --interfacial_charge_transfer--> product
resonator                  --interfacial_charge_transfer--> reactant
resonator                  --interfacial_charge_transfer--> receptor
resonator                  --interfacial_charge_transfer--> resonator  [selector alternative]
resonator                  --interfacial_charge_transfer--> sensing_layer  [selector alternative]
resonator                  --interfacial_charge_transfer--> surface_functionalization
resonator                  --phase_contact         --> biological_medium
resonator                  --phase_contact         --> detect_target
resonator                  --phase_contact         --> test_medium
resonator                  --surface_binding       --> detect_target
sensing_layer              --constituent_of        --> emissive_layer
sensing_layer              --constituent_of        --> sensing_layer
sensing_layer              --energy_transfer       --> absorber
sensing_layer              --energy_transfer       --> detect_target
sensing_layer              --energy_transfer       --> emissive_layer
sensing_layer              --energy_transfer       --> probe
sensing_layer              --energy_transfer       --> product
sensing_layer              --energy_transfer       --> resonator
sensing_layer              --interfacial_charge_transfer--> absorber  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> antibody
sensing_layer              --interfacial_charge_transfer--> aptamer
sensing_layer              --interfacial_charge_transfer--> chelator
sensing_layer              --interfacial_charge_transfer--> co_reactant
sensing_layer              --interfacial_charge_transfer--> detect_target
sensing_layer              --interfacial_charge_transfer--> emissive_layer  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> enzyme
sensing_layer              --interfacial_charge_transfer--> host_cavity
sensing_layer              --interfacial_charge_transfer--> ligand
sensing_layer              --interfacial_charge_transfer--> photocatalyst  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> probe
sensing_layer              --interfacial_charge_transfer--> product
sensing_layer              --interfacial_charge_transfer--> reactant
sensing_layer              --interfacial_charge_transfer--> receptor
sensing_layer              --interfacial_charge_transfer--> resonator  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> sensing_layer  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> surface_functionalization
sensing_layer              --phase_contact         --> biological_medium
sensing_layer              --phase_contact         --> co_reactant
sensing_layer              --phase_contact         --> detect_target
sensing_layer              --phase_contact         --> product
sensing_layer              --phase_contact         --> reactant
sensing_layer              --phase_contact         --> target_organism
sensing_layer              --phase_contact         --> test_medium
sensing_layer              --surface_binding       --> detect_target
sensing_layer              --surface_binding       --> target_organism
substrate                  --mechanical_support    --> absorber
substrate                  --mechanical_support    --> antibody
substrate                  --mechanical_support    --> aptamer
substrate                  --mechanical_support    --> binding_site
substrate                  --mechanical_support    --> chelator
substrate                  --mechanical_support    --> emissive_layer
substrate                  --mechanical_support    --> enzyme
substrate                  --mechanical_support    --> host_cavity
substrate                  --mechanical_support    --> imprinted_site
substrate                  --mechanical_support    --> ligand
substrate                  --mechanical_support    --> probe
substrate                  --mechanical_support    --> receptor
substrate                  --mechanical_support    --> resonator
substrate                  --mechanical_support    --> sensing_layer
substrate                  --mechanical_support    --> surface_functionalization
substrate                  --phase_contact         --> detect_target
surface_functionalization  --constituent_of        --> absorber
surface_functionalization  --constituent_of        --> emissive_layer
surface_functionalization  --constituent_of        --> resonator
surface_functionalization  --constituent_of        --> sensing_layer
surface_functionalization  --constituent_of        --> surface_functionalization
surface_functionalization  --interfacial_charge_transfer--> detect_target
surface_functionalization  --interfacial_charge_transfer--> product
surface_functionalization  --interfacial_charge_transfer--> reactant
surface_functionalization  --phase_contact         --> biological_medium
surface_functionalization  --phase_contact         --> detect_target
surface_functionalization  --phase_contact         --> test_medium
surface_functionalization  --surface_binding       --> detect_target
surface_functionalization  --surface_binding       --> target_organism
surfactant                 --constituent_of        --> absorber
surfactant                 --constituent_of        --> emissive_layer
surfactant                 --constituent_of        --> resonator
surfactant                 --constituent_of        --> sensing_layer
```

#### `raman`

Required coarse roles `['active_layer']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `optical_excitation`

**Roles 36**: `absorber` · `active_layer` · `antibody` · `aptamer` · `binder` · `binding_site` · `biological_medium` · `chelator` · `co_reactant` · `conductive_additive` · `contaminant` · `defect_site` · `detect_target` · `dopant` · `emissive_layer` · `enzyme` · `flexible_substrate` · `foam_template` · `guest_species` · `host_cavity` · `illumination` · `imprinted_site` · `ligand` · `microfluidic_channel` · `photocatalyst` · `probe` · `product` · `reactant` · `receptor` · `resonator` · `sensing_layer` · `substrate` · `surface_functionalization` · `surfactant` · `target_organism` · `test_medium`

**Edges 363**

```
absorber                   --constituent_of        --> absorber
absorber                   --constituent_of        --> emissive_layer
absorber                   --constituent_of        --> sensing_layer
absorber                   --energy_transfer       --> detect_target
absorber                   --energy_transfer       --> emissive_layer
absorber                   --energy_transfer       --> probe
absorber                   --energy_transfer       --> resonator
absorber                   --energy_transfer       --> sensing_layer
absorber                   --interfacial_charge_transfer--> absorber  [selector alternative]
absorber                   --interfacial_charge_transfer--> antibody
absorber                   --interfacial_charge_transfer--> aptamer
absorber                   --interfacial_charge_transfer--> chelator
absorber                   --interfacial_charge_transfer--> co_reactant
absorber                   --interfacial_charge_transfer--> detect_target
absorber                   --interfacial_charge_transfer--> emissive_layer  [selector alternative]
absorber                   --interfacial_charge_transfer--> enzyme
absorber                   --interfacial_charge_transfer--> host_cavity
absorber                   --interfacial_charge_transfer--> ligand
absorber                   --interfacial_charge_transfer--> photocatalyst  [selector alternative]
absorber                   --interfacial_charge_transfer--> probe
absorber                   --interfacial_charge_transfer--> product
absorber                   --interfacial_charge_transfer--> reactant
absorber                   --interfacial_charge_transfer--> receptor
absorber                   --interfacial_charge_transfer--> resonator  [selector alternative]
absorber                   --interfacial_charge_transfer--> sensing_layer  [selector alternative]
absorber                   --interfacial_charge_transfer--> surface_functionalization
absorber                   --phase_contact         --> biological_medium
absorber                   --phase_contact         --> detect_target
absorber                   --phase_contact         --> product
absorber                   --phase_contact         --> reactant
absorber                   --phase_contact         --> test_medium
absorber                   --surface_binding       --> detect_target
antibody                   --constituent_of        --> absorber
antibody                   --constituent_of        --> emissive_layer
antibody                   --constituent_of        --> probe
antibody                   --constituent_of        --> resonator
antibody                   --constituent_of        --> sensing_layer
antibody                   --constituent_of        --> surface_functionalization
antibody                   --phase_contact         --> biological_medium
antibody                   --phase_contact         --> detect_target
antibody                   --phase_contact         --> test_medium
antibody                   --surface_binding       --> detect_target
antibody                   --surface_binding       --> target_organism
aptamer                    --constituent_of        --> absorber
aptamer                    --constituent_of        --> emissive_layer
aptamer                    --constituent_of        --> probe
aptamer                    --constituent_of        --> resonator
aptamer                    --constituent_of        --> sensing_layer
aptamer                    --constituent_of        --> surface_functionalization
aptamer                    --phase_contact         --> biological_medium
aptamer                    --phase_contact         --> detect_target
aptamer                    --phase_contact         --> test_medium
aptamer                    --surface_binding       --> detect_target
aptamer                    --surface_binding       --> target_organism
binder                     --constituent_of        --> absorber
binder                     --constituent_of        --> emissive_layer
binder                     --constituent_of        --> resonator
binder                     --constituent_of        --> sensing_layer
binding_site               --constituent_of        --> absorber
binding_site               --constituent_of        --> emissive_layer
binding_site               --constituent_of        --> resonator
binding_site               --constituent_of        --> sensing_layer
binding_site               --constituent_of        --> surface_functionalization
binding_site               --interfacial_charge_transfer--> detect_target
binding_site               --interfacial_charge_transfer--> product
binding_site               --interfacial_charge_transfer--> reactant
binding_site               --phase_contact         --> biological_medium
binding_site               --phase_contact         --> test_medium
binding_site               --surface_binding       --> detect_target
binding_site               --surface_binding       --> target_organism
chelator                   --constituent_of        --> absorber
chelator                   --constituent_of        --> emissive_layer
chelator                   --constituent_of        --> resonator
chelator                   --constituent_of        --> sensing_layer
chelator                   --constituent_of        --> surface_functionalization
chelator                   --interfacial_charge_transfer--> detect_target
chelator                   --interfacial_charge_transfer--> product
chelator                   --interfacial_charge_transfer--> reactant
chelator                   --phase_contact         --> biological_medium
chelator                   --phase_contact         --> detect_target
chelator                   --phase_contact         --> test_medium
chelator                   --surface_binding       --> detect_target
co_reactant                --reaction_conversion   --> product
conductive_additive        --constituent_of        --> absorber
conductive_additive        --constituent_of        --> emissive_layer
conductive_additive        --constituent_of        --> resonator
conductive_additive        --constituent_of        --> sensing_layer
contaminant                --reaction_conversion   --> product
defect_site                --constituent_of        --> absorber
defect_site                --constituent_of        --> emissive_layer
defect_site                --constituent_of        --> resonator
defect_site                --constituent_of        --> sensing_layer
detect_target              --energy_transfer       --> absorber
detect_target              --energy_transfer       --> emissive_layer
detect_target              --energy_transfer       --> sensing_layer
detect_target              --reaction_conversion   --> product
dopant                     --constituent_of        --> absorber
dopant                     --constituent_of        --> emissive_layer
dopant                     --constituent_of        --> resonator
dopant                     --constituent_of        --> sensing_layer
emissive_layer             --constituent_of        --> emissive_layer
emissive_layer             --constituent_of        --> sensing_layer
emissive_layer             --energy_transfer       --> absorber
emissive_layer             --energy_transfer       --> detect_target
emissive_layer             --energy_transfer       --> emissive_layer
emissive_layer             --energy_transfer       --> probe
emissive_layer             --energy_transfer       --> product
emissive_layer             --energy_transfer       --> resonator
emissive_layer             --energy_transfer       --> sensing_layer
emissive_layer             --interfacial_charge_transfer--> absorber  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> antibody
emissive_layer             --interfacial_charge_transfer--> aptamer
emissive_layer             --interfacial_charge_transfer--> chelator
emissive_layer             --interfacial_charge_transfer--> co_reactant
emissive_layer             --interfacial_charge_transfer--> detect_target
emissive_layer             --interfacial_charge_transfer--> emissive_layer  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> enzyme
emissive_layer             --interfacial_charge_transfer--> host_cavity
emissive_layer             --interfacial_charge_transfer--> ligand
emissive_layer             --interfacial_charge_transfer--> photocatalyst  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> probe
emissive_layer             --interfacial_charge_transfer--> product
emissive_layer             --interfacial_charge_transfer--> reactant
emissive_layer             --interfacial_charge_transfer--> receptor
emissive_layer             --interfacial_charge_transfer--> resonator  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> sensing_layer  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> surface_functionalization
emissive_layer             --phase_contact         --> biological_medium
emissive_layer             --phase_contact         --> detect_target
emissive_layer             --phase_contact         --> product
emissive_layer             --phase_contact         --> reactant
emissive_layer             --phase_contact         --> test_medium
emissive_layer             --surface_binding       --> detect_target
enzyme                     --constituent_of        --> absorber
enzyme                     --constituent_of        --> emissive_layer
enzyme                     --constituent_of        --> probe
enzyme                     --constituent_of        --> resonator
enzyme                     --constituent_of        --> sensing_layer
enzyme                     --constituent_of        --> surface_functionalization
enzyme                     --interfacial_charge_transfer--> detect_target
enzyme                     --interfacial_charge_transfer--> product
enzyme                     --interfacial_charge_transfer--> reactant
enzyme                     --phase_contact         --> biological_medium
enzyme                     --phase_contact         --> co_reactant
enzyme                     --phase_contact         --> detect_target
enzyme                     --phase_contact         --> product
enzyme                     --phase_contact         --> reactant
enzyme                     --phase_contact         --> test_medium
enzyme                     --surface_binding       --> detect_target
flexible_substrate         --mechanical_support    --> absorber
flexible_substrate         --mechanical_support    --> antibody
flexible_substrate         --mechanical_support    --> aptamer
flexible_substrate         --mechanical_support    --> binding_site
flexible_substrate         --mechanical_support    --> chelator
flexible_substrate         --mechanical_support    --> emissive_layer
flexible_substrate         --mechanical_support    --> enzyme
flexible_substrate         --mechanical_support    --> host_cavity
flexible_substrate         --mechanical_support    --> imprinted_site
flexible_substrate         --mechanical_support    --> ligand
flexible_substrate         --mechanical_support    --> probe
flexible_substrate         --mechanical_support    --> receptor
flexible_substrate         --mechanical_support    --> resonator
flexible_substrate         --mechanical_support    --> sensing_layer
flexible_substrate         --mechanical_support    --> surface_functionalization
flexible_substrate         --phase_contact         --> detect_target
foam_template              --mechanical_support    --> sensing_layer
guest_species              --reaction_conversion   --> product
host_cavity                --constituent_of        --> absorber
host_cavity                --constituent_of        --> emissive_layer
host_cavity                --constituent_of        --> resonator
host_cavity                --constituent_of        --> sensing_layer
host_cavity                --constituent_of        --> surface_functionalization
host_cavity                --interfacial_charge_transfer--> detect_target
host_cavity                --interfacial_charge_transfer--> product
host_cavity                --interfacial_charge_transfer--> reactant
host_cavity                --phase_contact         --> biological_medium
host_cavity                --phase_contact         --> detect_target
host_cavity                --phase_contact         --> test_medium
host_cavity                --surface_binding       --> detect_target
host_cavity                --surface_binding       --> guest_species
illumination               --optical_excitation    --> absorber
illumination               --optical_excitation    --> active_layer
illumination               --optical_excitation    --> detect_target
illumination               --optical_excitation    --> guest_species
illumination               --optical_excitation    --> probe
illumination               --optical_excitation    --> product
illumination               --optical_excitation    --> reactant
illumination               --optical_excitation    --> sensing_layer
illumination               --optical_excitation    --> target_organism
imprinted_site             --constituent_of        --> absorber
imprinted_site             --constituent_of        --> emissive_layer
imprinted_site             --constituent_of        --> resonator
imprinted_site             --constituent_of        --> sensing_layer
imprinted_site             --constituent_of        --> surface_functionalization
imprinted_site             --phase_contact         --> biological_medium
imprinted_site             --phase_contact         --> detect_target
imprinted_site             --phase_contact         --> test_medium
imprinted_site             --surface_binding       --> detect_target
ligand                     --constituent_of        --> absorber
ligand                     --constituent_of        --> emissive_layer
ligand                     --constituent_of        --> resonator
ligand                     --constituent_of        --> sensing_layer
ligand                     --constituent_of        --> surface_functionalization
ligand                     --interfacial_charge_transfer--> detect_target
ligand                     --interfacial_charge_transfer--> product
ligand                     --interfacial_charge_transfer--> reactant
ligand                     --surface_binding       --> detect_target
microfluidic_channel       --mechanical_support    --> absorber
microfluidic_channel       --mechanical_support    --> antibody
microfluidic_channel       --mechanical_support    --> aptamer
microfluidic_channel       --mechanical_support    --> binding_site
microfluidic_channel       --mechanical_support    --> chelator
microfluidic_channel       --mechanical_support    --> emissive_layer
microfluidic_channel       --mechanical_support    --> enzyme
microfluidic_channel       --mechanical_support    --> host_cavity
microfluidic_channel       --mechanical_support    --> imprinted_site
microfluidic_channel       --mechanical_support    --> ligand
microfluidic_channel       --mechanical_support    --> probe
microfluidic_channel       --mechanical_support    --> receptor
microfluidic_channel       --mechanical_support    --> resonator
microfluidic_channel       --mechanical_support    --> sensing_layer
microfluidic_channel       --mechanical_support    --> surface_functionalization
microfluidic_channel       --phase_contact         --> detect_target
photocatalyst              --interfacial_charge_transfer--> absorber  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> emissive_layer  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> photocatalyst  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> resonator  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> sensing_layer  [selector alternative]
probe                      --constituent_of        --> absorber
probe                      --constituent_of        --> emissive_layer
probe                      --constituent_of        --> resonator
probe                      --constituent_of        --> sensing_layer
probe                      --constituent_of        --> surface_functionalization
probe                      --energy_transfer       --> absorber
probe                      --energy_transfer       --> detect_target
probe                      --energy_transfer       --> emissive_layer
probe                      --energy_transfer       --> product
probe                      --energy_transfer       --> resonator
probe                      --energy_transfer       --> sensing_layer
probe                      --interfacial_charge_transfer--> detect_target
probe                      --interfacial_charge_transfer--> product
probe                      --interfacial_charge_transfer--> reactant
probe                      --phase_contact         --> biological_medium
probe                      --phase_contact         --> detect_target
probe                      --phase_contact         --> product
probe                      --phase_contact         --> reactant
probe                      --phase_contact         --> test_medium
probe                      --surface_binding       --> detect_target
probe                      --surface_binding       --> target_organism
product                    --energy_transfer       --> emissive_layer
product                    --energy_transfer       --> sensing_layer
reactant                   --reaction_conversion   --> product
receptor                   --constituent_of        --> absorber
receptor                   --constituent_of        --> emissive_layer
receptor                   --constituent_of        --> probe
receptor                   --constituent_of        --> resonator
receptor                   --constituent_of        --> sensing_layer
receptor                   --constituent_of        --> surface_functionalization
receptor                   --interfacial_charge_transfer--> detect_target
receptor                   --interfacial_charge_transfer--> product
receptor                   --interfacial_charge_transfer--> reactant
receptor                   --phase_contact         --> biological_medium
receptor                   --phase_contact         --> detect_target
receptor                   --phase_contact         --> test_medium
receptor                   --surface_binding       --> detect_target
receptor                   --surface_binding       --> target_organism
resonator                  --constituent_of        --> emissive_layer
resonator                  --constituent_of        --> resonator
resonator                  --constituent_of        --> sensing_layer
resonator                  --energy_transfer       --> absorber
resonator                  --energy_transfer       --> emissive_layer
resonator                  --energy_transfer       --> probe
resonator                  --energy_transfer       --> sensing_layer
resonator                  --interfacial_charge_transfer--> absorber  [selector alternative]
resonator                  --interfacial_charge_transfer--> antibody
resonator                  --interfacial_charge_transfer--> aptamer
resonator                  --interfacial_charge_transfer--> chelator
resonator                  --interfacial_charge_transfer--> co_reactant
resonator                  --interfacial_charge_transfer--> detect_target
resonator                  --interfacial_charge_transfer--> emissive_layer  [selector alternative]
resonator                  --interfacial_charge_transfer--> enzyme
resonator                  --interfacial_charge_transfer--> host_cavity
resonator                  --interfacial_charge_transfer--> ligand
resonator                  --interfacial_charge_transfer--> photocatalyst  [selector alternative]
resonator                  --interfacial_charge_transfer--> probe
resonator                  --interfacial_charge_transfer--> product
resonator                  --interfacial_charge_transfer--> reactant
resonator                  --interfacial_charge_transfer--> receptor
resonator                  --interfacial_charge_transfer--> resonator  [selector alternative]
resonator                  --interfacial_charge_transfer--> sensing_layer  [selector alternative]
resonator                  --interfacial_charge_transfer--> surface_functionalization
resonator                  --phase_contact         --> biological_medium
resonator                  --phase_contact         --> detect_target
resonator                  --phase_contact         --> test_medium
resonator                  --surface_binding       --> detect_target
sensing_layer              --constituent_of        --> emissive_layer
sensing_layer              --constituent_of        --> sensing_layer
sensing_layer              --energy_transfer       --> absorber
sensing_layer              --energy_transfer       --> detect_target
sensing_layer              --energy_transfer       --> emissive_layer
sensing_layer              --energy_transfer       --> probe
sensing_layer              --energy_transfer       --> product
sensing_layer              --energy_transfer       --> resonator
sensing_layer              --interfacial_charge_transfer--> absorber  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> antibody
sensing_layer              --interfacial_charge_transfer--> aptamer
sensing_layer              --interfacial_charge_transfer--> chelator
sensing_layer              --interfacial_charge_transfer--> co_reactant
sensing_layer              --interfacial_charge_transfer--> detect_target
sensing_layer              --interfacial_charge_transfer--> emissive_layer  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> enzyme
sensing_layer              --interfacial_charge_transfer--> host_cavity
sensing_layer              --interfacial_charge_transfer--> ligand
sensing_layer              --interfacial_charge_transfer--> photocatalyst  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> probe
sensing_layer              --interfacial_charge_transfer--> product
sensing_layer              --interfacial_charge_transfer--> reactant
sensing_layer              --interfacial_charge_transfer--> receptor
sensing_layer              --interfacial_charge_transfer--> resonator  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> sensing_layer  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> surface_functionalization
sensing_layer              --phase_contact         --> biological_medium
sensing_layer              --phase_contact         --> co_reactant
sensing_layer              --phase_contact         --> detect_target
sensing_layer              --phase_contact         --> product
sensing_layer              --phase_contact         --> reactant
sensing_layer              --phase_contact         --> target_organism
sensing_layer              --phase_contact         --> test_medium
sensing_layer              --surface_binding       --> detect_target
sensing_layer              --surface_binding       --> target_organism
substrate                  --mechanical_support    --> absorber
substrate                  --mechanical_support    --> antibody
substrate                  --mechanical_support    --> aptamer
substrate                  --mechanical_support    --> binding_site
substrate                  --mechanical_support    --> chelator
substrate                  --mechanical_support    --> emissive_layer
substrate                  --mechanical_support    --> enzyme
substrate                  --mechanical_support    --> host_cavity
substrate                  --mechanical_support    --> imprinted_site
substrate                  --mechanical_support    --> ligand
substrate                  --mechanical_support    --> probe
substrate                  --mechanical_support    --> receptor
substrate                  --mechanical_support    --> resonator
substrate                  --mechanical_support    --> sensing_layer
substrate                  --mechanical_support    --> surface_functionalization
substrate                  --phase_contact         --> detect_target
surface_functionalization  --constituent_of        --> absorber
surface_functionalization  --constituent_of        --> emissive_layer
surface_functionalization  --constituent_of        --> resonator
surface_functionalization  --constituent_of        --> sensing_layer
surface_functionalization  --constituent_of        --> surface_functionalization
surface_functionalization  --interfacial_charge_transfer--> detect_target
surface_functionalization  --interfacial_charge_transfer--> product
surface_functionalization  --interfacial_charge_transfer--> reactant
surface_functionalization  --phase_contact         --> biological_medium
surface_functionalization  --phase_contact         --> detect_target
surface_functionalization  --phase_contact         --> test_medium
surface_functionalization  --surface_binding       --> detect_target
surface_functionalization  --surface_binding       --> target_organism
surfactant                 --constituent_of        --> absorber
surfactant                 --constituent_of        --> emissive_layer
surfactant                 --constituent_of        --> resonator
surfactant                 --constituent_of        --> sensing_layer
```

#### `sers_microfluidic`

Required coarse roles `['active_layer', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `optical_excitation`

Any-of relation groups: {`surface_binding`, `phase_contact`}

**Roles 37**: `absorber` · `active_layer` · `antibody` · `aptamer` · `binder` · `binding_site` · `biological_medium` · `chelator` · `co_reactant` · `conductive_additive` · `contaminant` · `defect_site` · `detect_target` · `dopant` · `emissive_layer` · `enzyme` · `flexible_substrate` · `foam_template` · `guest_species` · `host_cavity` · `illumination` · `imprinted_site` · `ligand` · `microfluidic_channel` · `photocatalyst` · `probe` · `product` · `reactant` · `receptor` · `resonator` · `sensing_layer` · `species` · `substrate` · `surface_functionalization` · `surfactant` · `target_organism` · `test_medium`

**Edges 363**

```
absorber                   --constituent_of        --> absorber
absorber                   --constituent_of        --> emissive_layer
absorber                   --constituent_of        --> sensing_layer
absorber                   --energy_transfer       --> detect_target
absorber                   --energy_transfer       --> emissive_layer
absorber                   --energy_transfer       --> probe
absorber                   --energy_transfer       --> resonator
absorber                   --energy_transfer       --> sensing_layer
absorber                   --interfacial_charge_transfer--> absorber  [selector alternative]
absorber                   --interfacial_charge_transfer--> antibody
absorber                   --interfacial_charge_transfer--> aptamer
absorber                   --interfacial_charge_transfer--> chelator
absorber                   --interfacial_charge_transfer--> co_reactant
absorber                   --interfacial_charge_transfer--> detect_target
absorber                   --interfacial_charge_transfer--> emissive_layer  [selector alternative]
absorber                   --interfacial_charge_transfer--> enzyme
absorber                   --interfacial_charge_transfer--> host_cavity
absorber                   --interfacial_charge_transfer--> ligand
absorber                   --interfacial_charge_transfer--> photocatalyst  [selector alternative]
absorber                   --interfacial_charge_transfer--> probe
absorber                   --interfacial_charge_transfer--> product
absorber                   --interfacial_charge_transfer--> reactant
absorber                   --interfacial_charge_transfer--> receptor
absorber                   --interfacial_charge_transfer--> resonator  [selector alternative]
absorber                   --interfacial_charge_transfer--> sensing_layer  [selector alternative]
absorber                   --interfacial_charge_transfer--> surface_functionalization
absorber                   --phase_contact         --> biological_medium
absorber                   --phase_contact         --> detect_target
absorber                   --phase_contact         --> product
absorber                   --phase_contact         --> reactant
absorber                   --phase_contact         --> test_medium
absorber                   --surface_binding       --> detect_target
antibody                   --constituent_of        --> absorber
antibody                   --constituent_of        --> emissive_layer
antibody                   --constituent_of        --> probe
antibody                   --constituent_of        --> resonator
antibody                   --constituent_of        --> sensing_layer
antibody                   --constituent_of        --> surface_functionalization
antibody                   --phase_contact         --> biological_medium
antibody                   --phase_contact         --> detect_target
antibody                   --phase_contact         --> test_medium
antibody                   --surface_binding       --> detect_target
antibody                   --surface_binding       --> target_organism
aptamer                    --constituent_of        --> absorber
aptamer                    --constituent_of        --> emissive_layer
aptamer                    --constituent_of        --> probe
aptamer                    --constituent_of        --> resonator
aptamer                    --constituent_of        --> sensing_layer
aptamer                    --constituent_of        --> surface_functionalization
aptamer                    --phase_contact         --> biological_medium
aptamer                    --phase_contact         --> detect_target
aptamer                    --phase_contact         --> test_medium
aptamer                    --surface_binding       --> detect_target
aptamer                    --surface_binding       --> target_organism
binder                     --constituent_of        --> absorber
binder                     --constituent_of        --> emissive_layer
binder                     --constituent_of        --> resonator
binder                     --constituent_of        --> sensing_layer
binding_site               --constituent_of        --> absorber
binding_site               --constituent_of        --> emissive_layer
binding_site               --constituent_of        --> resonator
binding_site               --constituent_of        --> sensing_layer
binding_site               --constituent_of        --> surface_functionalization
binding_site               --interfacial_charge_transfer--> detect_target
binding_site               --interfacial_charge_transfer--> product
binding_site               --interfacial_charge_transfer--> reactant
binding_site               --phase_contact         --> biological_medium
binding_site               --phase_contact         --> test_medium
binding_site               --surface_binding       --> detect_target
binding_site               --surface_binding       --> target_organism
chelator                   --constituent_of        --> absorber
chelator                   --constituent_of        --> emissive_layer
chelator                   --constituent_of        --> resonator
chelator                   --constituent_of        --> sensing_layer
chelator                   --constituent_of        --> surface_functionalization
chelator                   --interfacial_charge_transfer--> detect_target
chelator                   --interfacial_charge_transfer--> product
chelator                   --interfacial_charge_transfer--> reactant
chelator                   --phase_contact         --> biological_medium
chelator                   --phase_contact         --> detect_target
chelator                   --phase_contact         --> test_medium
chelator                   --surface_binding       --> detect_target
co_reactant                --reaction_conversion   --> product
conductive_additive        --constituent_of        --> absorber
conductive_additive        --constituent_of        --> emissive_layer
conductive_additive        --constituent_of        --> resonator
conductive_additive        --constituent_of        --> sensing_layer
contaminant                --reaction_conversion   --> product
defect_site                --constituent_of        --> absorber
defect_site                --constituent_of        --> emissive_layer
defect_site                --constituent_of        --> resonator
defect_site                --constituent_of        --> sensing_layer
detect_target              --energy_transfer       --> absorber
detect_target              --energy_transfer       --> emissive_layer
detect_target              --energy_transfer       --> sensing_layer
detect_target              --reaction_conversion   --> product
dopant                     --constituent_of        --> absorber
dopant                     --constituent_of        --> emissive_layer
dopant                     --constituent_of        --> resonator
dopant                     --constituent_of        --> sensing_layer
emissive_layer             --constituent_of        --> emissive_layer
emissive_layer             --constituent_of        --> sensing_layer
emissive_layer             --energy_transfer       --> absorber
emissive_layer             --energy_transfer       --> detect_target
emissive_layer             --energy_transfer       --> emissive_layer
emissive_layer             --energy_transfer       --> probe
emissive_layer             --energy_transfer       --> product
emissive_layer             --energy_transfer       --> resonator
emissive_layer             --energy_transfer       --> sensing_layer
emissive_layer             --interfacial_charge_transfer--> absorber  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> antibody
emissive_layer             --interfacial_charge_transfer--> aptamer
emissive_layer             --interfacial_charge_transfer--> chelator
emissive_layer             --interfacial_charge_transfer--> co_reactant
emissive_layer             --interfacial_charge_transfer--> detect_target
emissive_layer             --interfacial_charge_transfer--> emissive_layer  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> enzyme
emissive_layer             --interfacial_charge_transfer--> host_cavity
emissive_layer             --interfacial_charge_transfer--> ligand
emissive_layer             --interfacial_charge_transfer--> photocatalyst  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> probe
emissive_layer             --interfacial_charge_transfer--> product
emissive_layer             --interfacial_charge_transfer--> reactant
emissive_layer             --interfacial_charge_transfer--> receptor
emissive_layer             --interfacial_charge_transfer--> resonator  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> sensing_layer  [selector alternative]
emissive_layer             --interfacial_charge_transfer--> surface_functionalization
emissive_layer             --phase_contact         --> biological_medium
emissive_layer             --phase_contact         --> detect_target
emissive_layer             --phase_contact         --> product
emissive_layer             --phase_contact         --> reactant
emissive_layer             --phase_contact         --> test_medium
emissive_layer             --surface_binding       --> detect_target
enzyme                     --constituent_of        --> absorber
enzyme                     --constituent_of        --> emissive_layer
enzyme                     --constituent_of        --> probe
enzyme                     --constituent_of        --> resonator
enzyme                     --constituent_of        --> sensing_layer
enzyme                     --constituent_of        --> surface_functionalization
enzyme                     --interfacial_charge_transfer--> detect_target
enzyme                     --interfacial_charge_transfer--> product
enzyme                     --interfacial_charge_transfer--> reactant
enzyme                     --phase_contact         --> biological_medium
enzyme                     --phase_contact         --> co_reactant
enzyme                     --phase_contact         --> detect_target
enzyme                     --phase_contact         --> product
enzyme                     --phase_contact         --> reactant
enzyme                     --phase_contact         --> test_medium
enzyme                     --surface_binding       --> detect_target
flexible_substrate         --mechanical_support    --> absorber
flexible_substrate         --mechanical_support    --> antibody
flexible_substrate         --mechanical_support    --> aptamer
flexible_substrate         --mechanical_support    --> binding_site
flexible_substrate         --mechanical_support    --> chelator
flexible_substrate         --mechanical_support    --> emissive_layer
flexible_substrate         --mechanical_support    --> enzyme
flexible_substrate         --mechanical_support    --> host_cavity
flexible_substrate         --mechanical_support    --> imprinted_site
flexible_substrate         --mechanical_support    --> ligand
flexible_substrate         --mechanical_support    --> probe
flexible_substrate         --mechanical_support    --> receptor
flexible_substrate         --mechanical_support    --> resonator
flexible_substrate         --mechanical_support    --> sensing_layer
flexible_substrate         --mechanical_support    --> surface_functionalization
flexible_substrate         --phase_contact         --> detect_target
foam_template              --mechanical_support    --> sensing_layer
guest_species              --reaction_conversion   --> product
host_cavity                --constituent_of        --> absorber
host_cavity                --constituent_of        --> emissive_layer
host_cavity                --constituent_of        --> resonator
host_cavity                --constituent_of        --> sensing_layer
host_cavity                --constituent_of        --> surface_functionalization
host_cavity                --interfacial_charge_transfer--> detect_target
host_cavity                --interfacial_charge_transfer--> product
host_cavity                --interfacial_charge_transfer--> reactant
host_cavity                --phase_contact         --> biological_medium
host_cavity                --phase_contact         --> detect_target
host_cavity                --phase_contact         --> test_medium
host_cavity                --surface_binding       --> detect_target
host_cavity                --surface_binding       --> guest_species
illumination               --optical_excitation    --> absorber
illumination               --optical_excitation    --> active_layer
illumination               --optical_excitation    --> detect_target
illumination               --optical_excitation    --> guest_species
illumination               --optical_excitation    --> probe
illumination               --optical_excitation    --> product
illumination               --optical_excitation    --> reactant
illumination               --optical_excitation    --> sensing_layer
illumination               --optical_excitation    --> target_organism
imprinted_site             --constituent_of        --> absorber
imprinted_site             --constituent_of        --> emissive_layer
imprinted_site             --constituent_of        --> resonator
imprinted_site             --constituent_of        --> sensing_layer
imprinted_site             --constituent_of        --> surface_functionalization
imprinted_site             --phase_contact         --> biological_medium
imprinted_site             --phase_contact         --> detect_target
imprinted_site             --phase_contact         --> test_medium
imprinted_site             --surface_binding       --> detect_target
ligand                     --constituent_of        --> absorber
ligand                     --constituent_of        --> emissive_layer
ligand                     --constituent_of        --> resonator
ligand                     --constituent_of        --> sensing_layer
ligand                     --constituent_of        --> surface_functionalization
ligand                     --interfacial_charge_transfer--> detect_target
ligand                     --interfacial_charge_transfer--> product
ligand                     --interfacial_charge_transfer--> reactant
ligand                     --surface_binding       --> detect_target
microfluidic_channel       --mechanical_support    --> absorber
microfluidic_channel       --mechanical_support    --> antibody
microfluidic_channel       --mechanical_support    --> aptamer
microfluidic_channel       --mechanical_support    --> binding_site
microfluidic_channel       --mechanical_support    --> chelator
microfluidic_channel       --mechanical_support    --> emissive_layer
microfluidic_channel       --mechanical_support    --> enzyme
microfluidic_channel       --mechanical_support    --> host_cavity
microfluidic_channel       --mechanical_support    --> imprinted_site
microfluidic_channel       --mechanical_support    --> ligand
microfluidic_channel       --mechanical_support    --> probe
microfluidic_channel       --mechanical_support    --> receptor
microfluidic_channel       --mechanical_support    --> resonator
microfluidic_channel       --mechanical_support    --> sensing_layer
microfluidic_channel       --mechanical_support    --> surface_functionalization
microfluidic_channel       --phase_contact         --> detect_target
photocatalyst              --interfacial_charge_transfer--> absorber  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> emissive_layer  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> photocatalyst  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> resonator  [selector alternative]
photocatalyst              --interfacial_charge_transfer--> sensing_layer  [selector alternative]
probe                      --constituent_of        --> absorber
probe                      --constituent_of        --> emissive_layer
probe                      --constituent_of        --> resonator
probe                      --constituent_of        --> sensing_layer
probe                      --constituent_of        --> surface_functionalization
probe                      --energy_transfer       --> absorber
probe                      --energy_transfer       --> detect_target
probe                      --energy_transfer       --> emissive_layer
probe                      --energy_transfer       --> product
probe                      --energy_transfer       --> resonator
probe                      --energy_transfer       --> sensing_layer
probe                      --interfacial_charge_transfer--> detect_target
probe                      --interfacial_charge_transfer--> product
probe                      --interfacial_charge_transfer--> reactant
probe                      --phase_contact         --> biological_medium
probe                      --phase_contact         --> detect_target
probe                      --phase_contact         --> product
probe                      --phase_contact         --> reactant
probe                      --phase_contact         --> test_medium
probe                      --surface_binding       --> detect_target
probe                      --surface_binding       --> target_organism
product                    --energy_transfer       --> emissive_layer
product                    --energy_transfer       --> sensing_layer
reactant                   --reaction_conversion   --> product
receptor                   --constituent_of        --> absorber
receptor                   --constituent_of        --> emissive_layer
receptor                   --constituent_of        --> probe
receptor                   --constituent_of        --> resonator
receptor                   --constituent_of        --> sensing_layer
receptor                   --constituent_of        --> surface_functionalization
receptor                   --interfacial_charge_transfer--> detect_target
receptor                   --interfacial_charge_transfer--> product
receptor                   --interfacial_charge_transfer--> reactant
receptor                   --phase_contact         --> biological_medium
receptor                   --phase_contact         --> detect_target
receptor                   --phase_contact         --> test_medium
receptor                   --surface_binding       --> detect_target
receptor                   --surface_binding       --> target_organism
resonator                  --constituent_of        --> emissive_layer
resonator                  --constituent_of        --> resonator
resonator                  --constituent_of        --> sensing_layer
resonator                  --energy_transfer       --> absorber
resonator                  --energy_transfer       --> emissive_layer
resonator                  --energy_transfer       --> probe
resonator                  --energy_transfer       --> sensing_layer
resonator                  --interfacial_charge_transfer--> absorber  [selector alternative]
resonator                  --interfacial_charge_transfer--> antibody
resonator                  --interfacial_charge_transfer--> aptamer
resonator                  --interfacial_charge_transfer--> chelator
resonator                  --interfacial_charge_transfer--> co_reactant
resonator                  --interfacial_charge_transfer--> detect_target
resonator                  --interfacial_charge_transfer--> emissive_layer  [selector alternative]
resonator                  --interfacial_charge_transfer--> enzyme
resonator                  --interfacial_charge_transfer--> host_cavity
resonator                  --interfacial_charge_transfer--> ligand
resonator                  --interfacial_charge_transfer--> photocatalyst  [selector alternative]
resonator                  --interfacial_charge_transfer--> probe
resonator                  --interfacial_charge_transfer--> product
resonator                  --interfacial_charge_transfer--> reactant
resonator                  --interfacial_charge_transfer--> receptor
resonator                  --interfacial_charge_transfer--> resonator  [selector alternative]
resonator                  --interfacial_charge_transfer--> sensing_layer  [selector alternative]
resonator                  --interfacial_charge_transfer--> surface_functionalization
resonator                  --phase_contact         --> biological_medium
resonator                  --phase_contact         --> detect_target
resonator                  --phase_contact         --> test_medium
resonator                  --surface_binding       --> detect_target
sensing_layer              --constituent_of        --> emissive_layer
sensing_layer              --constituent_of        --> sensing_layer
sensing_layer              --energy_transfer       --> absorber
sensing_layer              --energy_transfer       --> detect_target
sensing_layer              --energy_transfer       --> emissive_layer
sensing_layer              --energy_transfer       --> probe
sensing_layer              --energy_transfer       --> product
sensing_layer              --energy_transfer       --> resonator
sensing_layer              --interfacial_charge_transfer--> absorber  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> antibody
sensing_layer              --interfacial_charge_transfer--> aptamer
sensing_layer              --interfacial_charge_transfer--> chelator
sensing_layer              --interfacial_charge_transfer--> co_reactant
sensing_layer              --interfacial_charge_transfer--> detect_target
sensing_layer              --interfacial_charge_transfer--> emissive_layer  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> enzyme
sensing_layer              --interfacial_charge_transfer--> host_cavity
sensing_layer              --interfacial_charge_transfer--> ligand
sensing_layer              --interfacial_charge_transfer--> photocatalyst  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> probe
sensing_layer              --interfacial_charge_transfer--> product
sensing_layer              --interfacial_charge_transfer--> reactant
sensing_layer              --interfacial_charge_transfer--> receptor
sensing_layer              --interfacial_charge_transfer--> resonator  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> sensing_layer  [selector alternative]
sensing_layer              --interfacial_charge_transfer--> surface_functionalization
sensing_layer              --phase_contact         --> biological_medium
sensing_layer              --phase_contact         --> co_reactant
sensing_layer              --phase_contact         --> detect_target
sensing_layer              --phase_contact         --> product
sensing_layer              --phase_contact         --> reactant
sensing_layer              --phase_contact         --> target_organism
sensing_layer              --phase_contact         --> test_medium
sensing_layer              --surface_binding       --> detect_target
sensing_layer              --surface_binding       --> target_organism
substrate                  --mechanical_support    --> absorber
substrate                  --mechanical_support    --> antibody
substrate                  --mechanical_support    --> aptamer
substrate                  --mechanical_support    --> binding_site
substrate                  --mechanical_support    --> chelator
substrate                  --mechanical_support    --> emissive_layer
substrate                  --mechanical_support    --> enzyme
substrate                  --mechanical_support    --> host_cavity
substrate                  --mechanical_support    --> imprinted_site
substrate                  --mechanical_support    --> ligand
substrate                  --mechanical_support    --> probe
substrate                  --mechanical_support    --> receptor
substrate                  --mechanical_support    --> resonator
substrate                  --mechanical_support    --> sensing_layer
substrate                  --mechanical_support    --> surface_functionalization
substrate                  --phase_contact         --> detect_target
surface_functionalization  --constituent_of        --> absorber
surface_functionalization  --constituent_of        --> emissive_layer
surface_functionalization  --constituent_of        --> resonator
surface_functionalization  --constituent_of        --> sensing_layer
surface_functionalization  --constituent_of        --> surface_functionalization
surface_functionalization  --interfacial_charge_transfer--> detect_target
surface_functionalization  --interfacial_charge_transfer--> product
surface_functionalization  --interfacial_charge_transfer--> reactant
surface_functionalization  --phase_contact         --> biological_medium
surface_functionalization  --phase_contact         --> detect_target
surface_functionalization  --phase_contact         --> test_medium
surface_functionalization  --surface_binding       --> detect_target
surface_functionalization  --surface_binding       --> target_organism
surfactant                 --constituent_of        --> absorber
surfactant                 --constituent_of        --> emissive_layer
surfactant                 --constituent_of        --> resonator
surfactant                 --constituent_of        --> sensing_layer
```

### resistive_switching_transducer

#### `chemiresistive_gas_sensor`

Required coarse roles `['electrode', 'active_layer', 'species']` · required fine-role groups `[['sensing_layer'], ['detect_target', 'adsorbate']]` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `electronic_contact`

Any-of relation groups: {`phase_contact`, `surface_binding`, `interfacial_charge_transfer`}

**Roles 17**: `active_layer` · `additive` · `adsorbate` · `atmosphere` · `bias_voltage` · `bottom_contact` · `concentration` · `detect_target` · `electrode` · `heater_element` · `illumination` · `process` · `sensing_layer` · `species` · `support` · `temperature` · `top_contact`

**Edges 19**

```
additive                   --constituent_of        --> sensing_layer
bias_voltage               --operating_condition   --> electrode
bottom_contact             --electronic_contact    --> heater_element  [selector alternative]
bottom_contact             --electronic_contact    --> sensing_layer
concentration              --operating_condition   --> detect_target
electrode                  --electronic_contact    --> heater_element  [selector alternative]
electrode                  --electronic_contact    --> sensing_layer
heater_element             --thermal_transport     --> sensing_layer
illumination               --optical_excitation    --> sensing_layer
process                    --process_treatment     --> sensing_layer
sensing_layer              --interfacial_charge_transfer--> detect_target
sensing_layer              --phase_contact         --> atmosphere
sensing_layer              --phase_contact         --> detect_target
sensing_layer              --surface_binding       --> detect_target
support                    --mechanical_support    --> electrode
support                    --mechanical_support    --> sensing_layer
temperature                --operating_condition   --> sensing_layer
top_contact                --electronic_contact    --> heater_element  [selector alternative]
top_contact                --electronic_contact    --> sensing_layer
```

#### `magnetoresistive`

Required coarse roles `['electrode', 'active_layer']` · required fine-role groups `[['magnetic_field']]` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `electronic_contact`, `field_transduction`

**Roles 8**: `active_layer` · `bias_voltage` · `bottom_contact` · `electrode` · `magnetic_field` · `support` · `switching_layer` · `top_contact`

**Edges 7**

```
active_layer               --constituent_of        --> switching_layer
bias_voltage               --operating_condition   --> electrode
bottom_contact             --electronic_contact    --> switching_layer
electrode                  --electronic_contact    --> switching_layer
magnetic_field             --field_transduction    --> switching_layer
support                    --mechanical_support    --> switching_layer
top_contact                --electronic_contact    --> switching_layer
```

#### `memristor`

Required coarse roles `['electrode', 'active_layer']` · required fine-role groups `[['switching_layer']]` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `electronic_contact`

Any-of relation groups: {`ionic_transport`, `field_transduction`, `phase_contact`}

**Roles 12**: `active_layer` · `additive` · `bias_voltage` · `bottom_contact` · `electrode` · `guest_species` · `illumination` · `insulating_layer` · `process` · `support` · `switching_layer` · `top_contact`

**Edges 15**

```
active_layer               --constituent_of        --> switching_layer
additive                   --constituent_of        --> switching_layer
bias_voltage               --field_transduction    --> switching_layer
bottom_contact             --electronic_contact    --> switching_layer
electrode                  --capacitive_coupling   --> insulating_layer
electrode                  --electronic_contact    --> switching_layer
electrode                  --interfacial_charge_transfer--> switching_layer
illumination               --optical_excitation    --> switching_layer
process                    --process_treatment     --> switching_layer
support                    --mechanical_support    --> electrode
support                    --mechanical_support    --> switching_layer
switching_layer            --capacitive_coupling   --> insulating_layer
switching_layer            --ionic_transport       --> guest_species
switching_layer            --phase_contact         --> guest_species
top_contact                --electronic_contact    --> switching_layer
```

#### `phase_change_memory`

Required coarse roles `['electrode', 'active_layer']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `electronic_contact`

Any-of relation groups: {`thermal_transport`, `field_transduction`}

**Roles 11**: `active_layer` · `bias_voltage` · `current_path_heater_contact` · `electrode` · `heater_element` · `illumination` · `lower_external_contact` · `process` · `support` · `switching_layer` · `top_contact`

**Edges 11**

```
bias_voltage               --field_transduction    --> switching_layer
current_path_heater_contact --electronic_contact    --> switching_layer
electrode                  --electronic_contact    --> heater_element
electrode                  --electronic_contact    --> switching_layer
heater_element             --thermal_transport     --> switching_layer
illumination               --optical_excitation    --> switching_layer
lower_external_contact     --electronic_contact    --> current_path_heater_contact
lower_external_contact     --electronic_contact    --> switching_layer
process                    --process_treatment     --> switching_layer
support                    --mechanical_support    --> electrode
top_contact                --electronic_contact    --> switching_layer
```

#### `photoconductive`

Required coarse roles `['electrode', 'active_layer']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `electronic_contact`, `optical_excitation`

**Roles 10**: `active_layer` · `bias_voltage` · `bottom_contact` · `detect_target` · `electrode` · `illumination` · `process` · `sensing_layer` · `support` · `top_contact`

**Edges 10**

```
bias_voltage               --operating_condition   --> electrode
bottom_contact             --electronic_contact    --> sensing_layer
electrode                  --electronic_contact    --> sensing_layer
illumination               --optical_excitation    --> sensing_layer
process                    --process_treatment     --> sensing_layer
sensing_layer              --interfacial_charge_transfer--> detect_target
sensing_layer              --phase_contact         --> detect_target
sensing_layer              --surface_binding       --> detect_target
support                    --mechanical_support    --> sensing_layer
top_contact                --electronic_contact    --> sensing_layer
```

#### `piezoresistive_sensor`

Required coarse roles `['electrode', 'active_layer']` · required fine-role groups `[['mechanical_stress', 'mechanical_strain', 'pressure']]` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `electronic_contact`, `field_transduction`

**Roles 13**: `active_layer` · `additive` · `bias_voltage` · `bottom_contact` · `cycle_number` · `electrode` · `load_bearing_member` · `mechanical_strain` · `mechanical_stress` · `pressure` · `process` · `support` · `top_contact`

**Edges 12**

```
additive                   --constituent_of        --> active_layer
bias_voltage               --operating_condition   --> electrode
bottom_contact             --electronic_contact    --> active_layer
cycle_number               --operating_condition   --> active_layer
electrode                  --electronic_contact    --> active_layer
load_bearing_member        --constituent_of        --> active_layer
load_bearing_member        --mechanical_load_transfer--> active_layer
mechanical_stress          --field_transduction    --> active_layer
process                    --process_treatment     --> active_layer
support                    --mechanical_load_transfer--> active_layer
support                    --mechanical_support    --> active_layer
top_contact                --electronic_contact    --> active_layer
```

#### `simple_two_terminal`

Required coarse roles `['electrode', 'active_layer']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `electronic_contact`

**Roles 7**: `active_layer` · `bottom_contact` · `condition` · `electrode` · `process` · `support` · `top_contact`

**Edges 6**

```
bottom_contact             --electronic_contact    --> active_layer
condition                  --operating_condition   --> active_layer
electrode                  --electronic_contact    --> active_layer
process                    --process_treatment     --> active_layer
support                    --mechanical_support    --> active_layer
top_contact                --electronic_contact    --> active_layer
```

#### `thermoresistive`

Required coarse roles `['electrode', 'active_layer']` · required fine-role groups `[['temperature', 'thermal_gradient']]` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `electronic_contact`, `field_transduction`

**Roles 9**: `active_layer` · `bias_voltage` · `electrode` · `humidity` · `support` · `switching_layer` · `temperature` · `thermal_gradient` · `thermal_path`

**Edges 7**

```
bias_voltage               --operating_condition   --> electrode
electrode                  --electronic_contact    --> switching_layer
humidity                   --operating_condition   --> switching_layer
support                    --mechanical_support    --> switching_layer
temperature                --field_transduction    --> switching_layer
thermal_gradient           --field_transduction    --> switching_layer
thermal_path               --thermal_transport     --> switching_layer
```

### selective_transport_module

#### `chromatographic_separation`

Required coarse roles `['active_layer', 'medium', 'species']` · required fine-role groups `[['stationary_phase'], ['mobile_phase']]` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `mass_transport`

Any-of relation groups: {`surface_binding`, `selective_permeation`}

**Roles 18**: `active_layer` · `adsorbate` · `column_body` · `concentration` · `contaminant` · `eluent_stripping_solution` · `flow_rate` · `guest_species` · `imprinted_site` · `ionic_strength` · `medium` · `mobile_phase` · `ph` · `pressure` · `size_exclusion_layer` · `species` · `stationary_phase` · `temperature`

**Edges 52**

```
adsorbate                  --selective_permeation  --> size_exclusion_layer
column_body                --mechanical_support    --> stationary_phase
concentration              --operating_condition   --> adsorbate  [selector alternative]
concentration              --operating_condition   --> contaminant  [selector alternative]
concentration              --operating_condition   --> guest_species  [selector alternative]
concentration              --operating_condition   --> mobile_phase  [selector alternative]
concentration              --operating_condition   --> size_exclusion_layer  [selector alternative]
concentration              --operating_condition   --> stationary_phase  [selector alternative]
contaminant                --selective_permeation  --> size_exclusion_layer
eluent_stripping_solution  --mass_transport        --> adsorbate
eluent_stripping_solution  --mass_transport        --> contaminant
flow_rate                  --operating_condition   --> adsorbate  [selector alternative]
flow_rate                  --operating_condition   --> contaminant  [selector alternative]
flow_rate                  --operating_condition   --> guest_species  [selector alternative]
flow_rate                  --operating_condition   --> mobile_phase  [selector alternative]
flow_rate                  --operating_condition   --> size_exclusion_layer  [selector alternative]
flow_rate                  --operating_condition   --> stationary_phase  [selector alternative]
guest_species              --selective_permeation  --> size_exclusion_layer
imprinted_site             --surface_binding       --> contaminant
ionic_strength             --operating_condition   --> adsorbate  [selector alternative]
ionic_strength             --operating_condition   --> contaminant  [selector alternative]
ionic_strength             --operating_condition   --> guest_species  [selector alternative]
ionic_strength             --operating_condition   --> mobile_phase  [selector alternative]
ionic_strength             --operating_condition   --> size_exclusion_layer  [selector alternative]
ionic_strength             --operating_condition   --> stationary_phase  [selector alternative]
mobile_phase               --mass_transport        --> adsorbate
mobile_phase               --mass_transport        --> contaminant
mobile_phase               --mass_transport        --> guest_species
ph                         --operating_condition   --> adsorbate  [selector alternative]
ph                         --operating_condition   --> contaminant  [selector alternative]
ph                         --operating_condition   --> guest_species  [selector alternative]
ph                         --operating_condition   --> mobile_phase  [selector alternative]
ph                         --operating_condition   --> size_exclusion_layer  [selector alternative]
ph                         --operating_condition   --> stationary_phase  [selector alternative]
pressure                   --operating_condition   --> adsorbate  [selector alternative]
pressure                   --operating_condition   --> contaminant  [selector alternative]
pressure                   --operating_condition   --> guest_species  [selector alternative]
pressure                   --operating_condition   --> mobile_phase  [selector alternative]
pressure                   --operating_condition   --> size_exclusion_layer  [selector alternative]
pressure                   --operating_condition   --> stationary_phase  [selector alternative]
stationary_phase           --mass_transport        --> adsorbate
stationary_phase           --mass_transport        --> contaminant
stationary_phase           --mass_transport        --> guest_species
stationary_phase           --surface_binding       --> adsorbate
stationary_phase           --surface_binding       --> contaminant
stationary_phase           --surface_binding       --> guest_species
temperature                --operating_condition   --> adsorbate  [selector alternative]
temperature                --operating_condition   --> contaminant  [selector alternative]
temperature                --operating_condition   --> guest_species  [selector alternative]
temperature                --operating_condition   --> mobile_phase  [selector alternative]
temperature                --operating_condition   --> size_exclusion_layer  [selector alternative]
temperature                --operating_condition   --> stationary_phase  [selector alternative]
```

#### `crystallization_capture`

Required coarse roles `['medium', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `mass_transport`

Any-of relation groups: {`reaction_conversion`, `phase_contact`, `constituent_of`}

**Roles 14**: `co_reactant` · `concentration` · `exposure_duration` · `feed_solution` · `flow_rate` · `medium` · `ph` · `product` · `reactant` · `reaction_medium` · `rejected_species` · `retentate` · `species` · `temperature`

**Edges 38**

```
co_reactant                --reaction_conversion   --> product
concentration              --operating_condition   --> co_reactant  [selector alternative]
concentration              --operating_condition   --> feed_solution  [selector alternative]
concentration              --operating_condition   --> product  [selector alternative]
concentration              --operating_condition   --> reactant  [selector alternative]
concentration              --operating_condition   --> reaction_medium
concentration              --operating_condition   --> retentate  [selector alternative]
exposure_duration          --operating_condition   --> co_reactant  [selector alternative]
exposure_duration          --operating_condition   --> feed_solution  [selector alternative]
exposure_duration          --operating_condition   --> product  [selector alternative]
exposure_duration          --operating_condition   --> reactant  [selector alternative]
exposure_duration          --operating_condition   --> reaction_medium  [selector alternative]
exposure_duration          --operating_condition   --> retentate  [selector alternative]
feed_solution              --mass_transport        --> product
feed_solution              --mass_transport        --> reactant
flow_rate                  --operating_condition   --> co_reactant  [selector alternative]
flow_rate                  --operating_condition   --> feed_solution  [selector alternative]
flow_rate                  --operating_condition   --> product  [selector alternative]
flow_rate                  --operating_condition   --> reactant  [selector alternative]
flow_rate                  --operating_condition   --> reaction_medium  [selector alternative]
flow_rate                  --operating_condition   --> retentate  [selector alternative]
ph                         --operating_condition   --> co_reactant  [selector alternative]
ph                         --operating_condition   --> feed_solution  [selector alternative]
ph                         --operating_condition   --> product  [selector alternative]
ph                         --operating_condition   --> reactant  [selector alternative]
ph                         --operating_condition   --> reaction_medium  [selector alternative]
ph                         --operating_condition   --> retentate  [selector alternative]
reactant                   --reaction_conversion   --> product
reaction_medium            --mass_transport        --> product
reaction_medium            --mass_transport        --> reactant
retentate                  --mass_transport        --> reactant
retentate                  --mass_transport        --> rejected_species
temperature                --operating_condition   --> co_reactant  [selector alternative]
temperature                --operating_condition   --> feed_solution  [selector alternative]
temperature                --operating_condition   --> product  [selector alternative]
temperature                --operating_condition   --> reactant  [selector alternative]
temperature                --operating_condition   --> reaction_medium
temperature                --operating_condition   --> retentate  [selector alternative]
```

#### `ion_exchange`

Required coarse roles `['barrier_membrane', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Any-of relation groups: {`ionic_transport`, `selective_permeation`}

**Roles 21**: `barrier_membrane` · `bias_voltage` · `chelator` · `concentration` · `dopant` · `eluent_stripping_solution` · `feed_solution` · `flow_rate` · `ion_exchange_membrane` · `ionic_strength` · `ligand` · `permeate` · `permeating_species` · `ph` · `regeneration` · `rejected_species` · `retentate` · `selective_layer` · `species` · `substrate` · `temperature`

**Edges 76**

```
bias_voltage               --operating_condition   --> chelator  [selector alternative]
bias_voltage               --operating_condition   --> feed_solution  [selector alternative]
bias_voltage               --operating_condition   --> ion_exchange_membrane  [selector alternative]
bias_voltage               --operating_condition   --> ligand  [selector alternative]
bias_voltage               --operating_condition   --> permeate  [selector alternative]
bias_voltage               --operating_condition   --> permeating_species  [selector alternative]
bias_voltage               --operating_condition   --> rejected_species  [selector alternative]
bias_voltage               --operating_condition   --> retentate  [selector alternative]
bias_voltage               --operating_condition   --> selective_layer  [selector alternative]
chelator                   --phase_contact         --> permeating_species
chelator                   --surface_binding       --> permeating_species
concentration              --operating_condition   --> chelator  [selector alternative]
concentration              --operating_condition   --> feed_solution  [selector alternative]
concentration              --operating_condition   --> ion_exchange_membrane  [selector alternative]
concentration              --operating_condition   --> ligand  [selector alternative]
concentration              --operating_condition   --> permeate  [selector alternative]
concentration              --operating_condition   --> permeating_species  [selector alternative]
concentration              --operating_condition   --> rejected_species  [selector alternative]
concentration              --operating_condition   --> retentate  [selector alternative]
concentration              --operating_condition   --> selective_layer  [selector alternative]
dopant                     --constituent_of        --> ion_exchange_membrane
dopant                     --constituent_of        --> selective_layer
eluent_stripping_solution  --mass_transport        --> permeating_species
feed_solution              --mass_transport        --> permeating_species
feed_solution              --mass_transport        --> rejected_species
feed_solution              --selective_permeation  --> ion_exchange_membrane
feed_solution              --selective_permeation  --> selective_layer
flow_rate                  --operating_condition   --> chelator  [selector alternative]
flow_rate                  --operating_condition   --> feed_solution  [selector alternative]
flow_rate                  --operating_condition   --> ion_exchange_membrane  [selector alternative]
flow_rate                  --operating_condition   --> ligand  [selector alternative]
flow_rate                  --operating_condition   --> permeate  [selector alternative]
flow_rate                  --operating_condition   --> permeating_species  [selector alternative]
flow_rate                  --operating_condition   --> rejected_species  [selector alternative]
flow_rate                  --operating_condition   --> retentate  [selector alternative]
flow_rate                  --operating_condition   --> selective_layer  [selector alternative]
ion_exchange_membrane      --ionic_transport       --> permeating_species
ion_exchange_membrane      --selective_permeation  --> permeate
ion_exchange_membrane      --selective_permeation  --> permeating_species
ion_exchange_membrane      --surface_binding       --> permeating_species
ionic_strength             --operating_condition   --> chelator  [selector alternative]
ionic_strength             --operating_condition   --> feed_solution  [selector alternative]
ionic_strength             --operating_condition   --> ion_exchange_membrane  [selector alternative]
ionic_strength             --operating_condition   --> ligand  [selector alternative]
ionic_strength             --operating_condition   --> permeate  [selector alternative]
ionic_strength             --operating_condition   --> permeating_species  [selector alternative]
ionic_strength             --operating_condition   --> rejected_species  [selector alternative]
ionic_strength             --operating_condition   --> retentate  [selector alternative]
ionic_strength             --operating_condition   --> selective_layer  [selector alternative]
ligand                     --phase_contact         --> permeating_species
permeate                   --mass_transport        --> permeating_species
permeating_species         --selective_permeation  --> ion_exchange_membrane
ph                         --operating_condition   --> chelator  [selector alternative]
ph                         --operating_condition   --> feed_solution  [selector alternative]
ph                         --operating_condition   --> ion_exchange_membrane  [selector alternative]
ph                         --operating_condition   --> ligand  [selector alternative]
ph                         --operating_condition   --> permeate  [selector alternative]
ph                         --operating_condition   --> permeating_species  [selector alternative]
ph                         --operating_condition   --> rejected_species  [selector alternative]
ph                         --operating_condition   --> retentate  [selector alternative]
ph                         --operating_condition   --> selective_layer  [selector alternative]
regeneration               --process_treatment     --> ion_exchange_membrane
retentate                  --mass_transport        --> rejected_species
selective_layer            --ionic_transport       --> permeating_species
selective_layer            --selective_permeation  --> permeate
selective_layer            --surface_binding       --> permeating_species
substrate                  --mechanical_support    --> ion_exchange_membrane
temperature                --operating_condition   --> chelator  [selector alternative]
temperature                --operating_condition   --> feed_solution  [selector alternative]
temperature                --operating_condition   --> ion_exchange_membrane  [selector alternative]
temperature                --operating_condition   --> ligand  [selector alternative]
temperature                --operating_condition   --> permeate  [selector alternative]
temperature                --operating_condition   --> permeating_species  [selector alternative]
temperature                --operating_condition   --> rejected_species  [selector alternative]
temperature                --operating_condition   --> retentate  [selector alternative]
temperature                --operating_condition   --> selective_layer  [selector alternative]
```

#### `leaching_extraction`

Required coarse roles `['medium', 'species', 'active_layer']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `mass_transport`

Any-of relation groups: {`reaction_conversion`, `surface_binding`, `phase_contact`}

**Roles 16**: `active_layer` · `concentration` · `contaminant` · `exposure_duration` · `extraction_leaching` · `feed_solution` · `flow_rate` · `medium` · `ph` · `process` · `product` · `reactant` · `reaction_medium` · `rejected_species` · `species` · `temperature`

**Edges 45**

```
active_layer               --mass_transport        --> feed_solution
active_layer               --mass_transport        --> product
active_layer               --mass_transport        --> reaction_medium
active_layer               --mass_transport        --> rejected_species
active_layer               --phase_contact         --> feed_solution
active_layer               --phase_contact         --> reaction_medium
active_layer               --surface_binding       --> contaminant
concentration              --operating_condition   --> active_layer  [selector alternative]
concentration              --operating_condition   --> contaminant  [selector alternative]
concentration              --operating_condition   --> feed_solution  [selector alternative]
concentration              --operating_condition   --> process  [selector alternative]
concentration              --operating_condition   --> product  [selector alternative]
concentration              --operating_condition   --> reactant  [selector alternative]
concentration              --operating_condition   --> reaction_medium  [selector alternative]
exposure_duration          --operating_condition   --> active_layer  [selector alternative]
exposure_duration          --operating_condition   --> contaminant  [selector alternative]
exposure_duration          --operating_condition   --> feed_solution  [selector alternative]
exposure_duration          --operating_condition   --> process  [selector alternative]
exposure_duration          --operating_condition   --> product  [selector alternative]
exposure_duration          --operating_condition   --> reactant  [selector alternative]
exposure_duration          --operating_condition   --> reaction_medium  [selector alternative]
extraction_leaching        --process_treatment     --> active_layer
flow_rate                  --operating_condition   --> active_layer  [selector alternative]
flow_rate                  --operating_condition   --> contaminant  [selector alternative]
flow_rate                  --operating_condition   --> feed_solution  [selector alternative]
flow_rate                  --operating_condition   --> process  [selector alternative]
flow_rate                  --operating_condition   --> product  [selector alternative]
flow_rate                  --operating_condition   --> reactant  [selector alternative]
flow_rate                  --operating_condition   --> reaction_medium  [selector alternative]
ph                         --operating_condition   --> active_layer  [selector alternative]
ph                         --operating_condition   --> contaminant  [selector alternative]
ph                         --operating_condition   --> feed_solution  [selector alternative]
ph                         --operating_condition   --> process  [selector alternative]
ph                         --operating_condition   --> product  [selector alternative]
ph                         --operating_condition   --> reactant  [selector alternative]
ph                         --operating_condition   --> reaction_medium  [selector alternative]
reactant                   --reaction_conversion   --> product
reaction_medium            --mass_transport        --> product
temperature                --operating_condition   --> active_layer  [selector alternative]
temperature                --operating_condition   --> contaminant  [selector alternative]
temperature                --operating_condition   --> feed_solution  [selector alternative]
temperature                --operating_condition   --> process  [selector alternative]
temperature                --operating_condition   --> product  [selector alternative]
temperature                --operating_condition   --> reactant  [selector alternative]
temperature                --operating_condition   --> reaction_medium  [selector alternative]
```

#### `liquid_liquid_extraction`

Required coarse roles `['medium', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `mass_transport`

Forbidden relations: `surface_binding`

**Roles 20**: `chelator` · `concentration` · `contaminant` · `eluent_stripping_solution` · `exposure_duration` · `extraction_leaching` · `feed_solution` · `flow_rate` · `ligand` · `medium` · `permeating_species` · `ph` · `process` · `product` · `reactant` · `reaction_medium` · `rejected_species` · `retentate` · `species` · `temperature`

**Edges 57**

```
chelator                   --phase_contact         --> contaminant
concentration              --operating_condition   --> chelator  [selector alternative]
concentration              --operating_condition   --> contaminant  [selector alternative]
concentration              --operating_condition   --> eluent_stripping_solution  [selector alternative]
concentration              --operating_condition   --> feed_solution  [selector alternative]
concentration              --operating_condition   --> ligand  [selector alternative]
concentration              --operating_condition   --> permeating_species  [selector alternative]
concentration              --operating_condition   --> process  [selector alternative]
concentration              --operating_condition   --> reaction_medium  [selector alternative]
concentration              --operating_condition   --> retentate  [selector alternative]
eluent_stripping_solution  --mass_transport        --> contaminant
eluent_stripping_solution  --mass_transport        --> permeating_species
exposure_duration          --operating_condition   --> chelator  [selector alternative]
exposure_duration          --operating_condition   --> contaminant  [selector alternative]
exposure_duration          --operating_condition   --> eluent_stripping_solution  [selector alternative]
exposure_duration          --operating_condition   --> feed_solution  [selector alternative]
exposure_duration          --operating_condition   --> ligand  [selector alternative]
exposure_duration          --operating_condition   --> permeating_species  [selector alternative]
exposure_duration          --operating_condition   --> process  [selector alternative]
exposure_duration          --operating_condition   --> reaction_medium  [selector alternative]
exposure_duration          --operating_condition   --> retentate  [selector alternative]
extraction_leaching        --process_treatment     --> feed_solution
extraction_leaching        --process_treatment     --> reaction_medium
feed_solution              --mass_transport        --> contaminant
feed_solution              --mass_transport        --> permeating_species
flow_rate                  --operating_condition   --> chelator  [selector alternative]
flow_rate                  --operating_condition   --> contaminant  [selector alternative]
flow_rate                  --operating_condition   --> eluent_stripping_solution  [selector alternative]
flow_rate                  --operating_condition   --> feed_solution  [selector alternative]
flow_rate                  --operating_condition   --> ligand  [selector alternative]
flow_rate                  --operating_condition   --> permeating_species  [selector alternative]
flow_rate                  --operating_condition   --> process  [selector alternative]
flow_rate                  --operating_condition   --> reaction_medium  [selector alternative]
flow_rate                  --operating_condition   --> retentate  [selector alternative]
ligand                     --phase_contact         --> contaminant
ph                         --operating_condition   --> chelator  [selector alternative]
ph                         --operating_condition   --> contaminant  [selector alternative]
ph                         --operating_condition   --> eluent_stripping_solution  [selector alternative]
ph                         --operating_condition   --> feed_solution  [selector alternative]
ph                         --operating_condition   --> ligand  [selector alternative]
ph                         --operating_condition   --> permeating_species  [selector alternative]
ph                         --operating_condition   --> process  [selector alternative]
ph                         --operating_condition   --> reaction_medium  [selector alternative]
ph                         --operating_condition   --> retentate  [selector alternative]
reactant                   --reaction_conversion   --> product
reaction_medium            --mass_transport        --> contaminant
reaction_medium            --mass_transport        --> permeating_species
retentate                  --mass_transport        --> rejected_species
temperature                --operating_condition   --> chelator  [selector alternative]
temperature                --operating_condition   --> contaminant  [selector alternative]
temperature                --operating_condition   --> eluent_stripping_solution  [selector alternative]
temperature                --operating_condition   --> feed_solution  [selector alternative]
temperature                --operating_condition   --> ligand  [selector alternative]
temperature                --operating_condition   --> permeating_species  [selector alternative]
temperature                --operating_condition   --> process  [selector alternative]
temperature                --operating_condition   --> reaction_medium  [selector alternative]
temperature                --operating_condition   --> retentate  [selector alternative]
```

#### `membrane_distillation`

Required coarse roles `['barrier_membrane', 'medium', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `selective_permeation`

Any-of relation groups: {`thermal_transport`, `operating_condition`}

**Roles 17**: `barrier_membrane` · `carrier_gas` · `concentration` · `feed_solution` · `flow_rate` · `medium` · `permeate` · `permeating_species` · `pressure` · `rejected_species` · `retentate` · `selective_layer` · `size_exclusion_layer` · `species` · `substrate` · `temperature` · `thermal_gradient`

**Edges 42**

```
carrier_gas                --mass_transport        --> permeating_species
concentration              --operating_condition   --> carrier_gas  [selector alternative]
concentration              --operating_condition   --> feed_solution
concentration              --operating_condition   --> permeate  [selector alternative]
concentration              --operating_condition   --> rejected_species  [selector alternative]
concentration              --operating_condition   --> retentate  [selector alternative]
concentration              --operating_condition   --> selective_layer  [selector alternative]
feed_solution              --mass_transport        --> permeating_species
feed_solution              --mass_transport        --> rejected_species
feed_solution              --selective_permeation  --> selective_layer
flow_rate                  --operating_condition   --> carrier_gas  [selector alternative]
flow_rate                  --operating_condition   --> feed_solution
flow_rate                  --operating_condition   --> permeate  [selector alternative]
flow_rate                  --operating_condition   --> rejected_species  [selector alternative]
flow_rate                  --operating_condition   --> retentate  [selector alternative]
flow_rate                  --operating_condition   --> selective_layer  [selector alternative]
permeate                   --mass_transport        --> permeating_species
pressure                   --operating_condition   --> carrier_gas  [selector alternative]
pressure                   --operating_condition   --> feed_solution  [selector alternative]
pressure                   --operating_condition   --> permeate
pressure                   --operating_condition   --> rejected_species  [selector alternative]
pressure                   --operating_condition   --> retentate  [selector alternative]
pressure                   --operating_condition   --> selective_layer  [selector alternative]
retentate                  --mass_transport        --> rejected_species
selective_layer            --selective_permeation  --> permeate
selective_layer            --thermal_transport     --> feed_solution  [selector alternative]
selective_layer            --thermal_transport     --> permeate  [selector alternative]
size_exclusion_layer       --thermal_transport     --> feed_solution  [selector alternative]
size_exclusion_layer       --thermal_transport     --> permeate  [selector alternative]
substrate                  --mechanical_support    --> selective_layer
temperature                --operating_condition   --> carrier_gas  [selector alternative]
temperature                --operating_condition   --> feed_solution
temperature                --operating_condition   --> permeate
temperature                --operating_condition   --> rejected_species  [selector alternative]
temperature                --operating_condition   --> retentate  [selector alternative]
temperature                --operating_condition   --> selective_layer  [selector alternative]
thermal_gradient           --operating_condition   --> carrier_gas  [selector alternative]
thermal_gradient           --operating_condition   --> feed_solution  [selector alternative]
thermal_gradient           --operating_condition   --> permeate  [selector alternative]
thermal_gradient           --operating_condition   --> rejected_species  [selector alternative]
thermal_gradient           --operating_condition   --> retentate  [selector alternative]
thermal_gradient           --operating_condition   --> selective_layer
```

#### `nonbio_release`

Required coarse roles `['active_layer', 'medium', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `mass_transport`

Any-of relation groups: {`selective_permeation`, `constituent_of`}

**Roles 16**: `active_layer` · `cargo` · `carrier_vehicle` · `concentration` · `crosslinker` · `diffusion_layer` · `dopant` · `exposure_duration` · `flow_rate` · `humidity` · `medium` · `ph` · `release_medium` · `species` · `substrate` · `temperature`

**Edges 34**

```
cargo                      --selective_permeation  --> diffusion_layer
carrier_vehicle            --constituent_of        --> carrier_vehicle
carrier_vehicle            --mass_transport        --> cargo
carrier_vehicle            --surface_binding       --> cargo
concentration              --operating_condition   --> cargo  [selector alternative]
concentration              --operating_condition   --> carrier_vehicle  [selector alternative]
concentration              --operating_condition   --> diffusion_layer  [selector alternative]
concentration              --operating_condition   --> release_medium  [selector alternative]
crosslinker                --constituent_of        --> carrier_vehicle
diffusion_layer            --mass_transport        --> cargo
diffusion_layer            --selective_permeation  --> cargo
dopant                     --constituent_of        --> carrier_vehicle
exposure_duration          --operating_condition   --> cargo  [selector alternative]
exposure_duration          --operating_condition   --> carrier_vehicle  [selector alternative]
exposure_duration          --operating_condition   --> diffusion_layer  [selector alternative]
exposure_duration          --operating_condition   --> release_medium  [selector alternative]
flow_rate                  --operating_condition   --> cargo  [selector alternative]
flow_rate                  --operating_condition   --> carrier_vehicle  [selector alternative]
flow_rate                  --operating_condition   --> diffusion_layer  [selector alternative]
flow_rate                  --operating_condition   --> release_medium  [selector alternative]
humidity                   --operating_condition   --> cargo  [selector alternative]
humidity                   --operating_condition   --> carrier_vehicle  [selector alternative]
humidity                   --operating_condition   --> diffusion_layer  [selector alternative]
humidity                   --operating_condition   --> release_medium  [selector alternative]
ph                         --operating_condition   --> cargo  [selector alternative]
ph                         --operating_condition   --> carrier_vehicle  [selector alternative]
ph                         --operating_condition   --> diffusion_layer  [selector alternative]
ph                         --operating_condition   --> release_medium  [selector alternative]
release_medium             --mass_transport        --> cargo
substrate                  --mechanical_support    --> carrier_vehicle
temperature                --operating_condition   --> cargo  [selector alternative]
temperature                --operating_condition   --> carrier_vehicle  [selector alternative]
temperature                --operating_condition   --> diffusion_layer  [selector alternative]
temperature                --operating_condition   --> release_medium  [selector alternative]
```

#### `pressure_driven_membrane`

Required coarse roles `['barrier_membrane', 'medium', 'species']` · required fine-role groups `[['feed_solution'], ['selective_layer', 'size_exclusion_layer'], ['permeate']]` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `selective_permeation`

**Roles 23**: `barrier_membrane` · `chelator` · `concentration` · `contaminant` · `dopant` · `feed_solution` · `flow_rate` · `ionic_strength` · `ligand` · `medium` · `permeate` · `permeating_species` · `ph` · `pressure` · `rejected_species` · `retentate` · `selective_layer` · `size_exclusion_layer` · `species` · `substrate` · `surface_functionalization` · `surfactant` · `temperature`

**Edges 77**

```
chelator                   --phase_contact         --> permeating_species
concentration              --operating_condition   --> chelator  [selector alternative]
concentration              --operating_condition   --> feed_solution  [selector alternative]
concentration              --operating_condition   --> ligand  [selector alternative]
concentration              --operating_condition   --> permeate  [selector alternative]
concentration              --operating_condition   --> permeating_species  [selector alternative]
concentration              --operating_condition   --> rejected_species  [selector alternative]
concentration              --operating_condition   --> retentate  [selector alternative]
concentration              --operating_condition   --> selective_layer  [selector alternative]
concentration              --operating_condition   --> size_exclusion_layer  [selector alternative]
dopant                     --constituent_of        --> selective_layer
feed_solution              --mass_transport        --> contaminant
feed_solution              --mass_transport        --> permeating_species
feed_solution              --mass_transport        --> rejected_species
feed_solution              --selective_permeation  --> selective_layer
feed_solution              --selective_permeation  --> size_exclusion_layer
flow_rate                  --operating_condition   --> chelator  [selector alternative]
flow_rate                  --operating_condition   --> feed_solution  [selector alternative]
flow_rate                  --operating_condition   --> ligand  [selector alternative]
flow_rate                  --operating_condition   --> permeate  [selector alternative]
flow_rate                  --operating_condition   --> permeating_species  [selector alternative]
flow_rate                  --operating_condition   --> rejected_species  [selector alternative]
flow_rate                  --operating_condition   --> retentate  [selector alternative]
flow_rate                  --operating_condition   --> selective_layer  [selector alternative]
flow_rate                  --operating_condition   --> size_exclusion_layer  [selector alternative]
ionic_strength             --operating_condition   --> chelator  [selector alternative]
ionic_strength             --operating_condition   --> feed_solution  [selector alternative]
ionic_strength             --operating_condition   --> ligand  [selector alternative]
ionic_strength             --operating_condition   --> permeate  [selector alternative]
ionic_strength             --operating_condition   --> permeating_species  [selector alternative]
ionic_strength             --operating_condition   --> rejected_species  [selector alternative]
ionic_strength             --operating_condition   --> retentate  [selector alternative]
ionic_strength             --operating_condition   --> selective_layer  [selector alternative]
ionic_strength             --operating_condition   --> size_exclusion_layer  [selector alternative]
ligand                     --phase_contact         --> permeating_species
permeate                   --mass_transport        --> permeating_species
permeate                   --selective_permeation  --> selective_layer
ph                         --operating_condition   --> chelator  [selector alternative]
ph                         --operating_condition   --> feed_solution  [selector alternative]
ph                         --operating_condition   --> ligand  [selector alternative]
ph                         --operating_condition   --> permeate  [selector alternative]
ph                         --operating_condition   --> permeating_species  [selector alternative]
ph                         --operating_condition   --> rejected_species  [selector alternative]
ph                         --operating_condition   --> retentate  [selector alternative]
ph                         --operating_condition   --> selective_layer  [selector alternative]
ph                         --operating_condition   --> size_exclusion_layer  [selector alternative]
pressure                   --operating_condition   --> chelator  [selector alternative]
pressure                   --operating_condition   --> feed_solution  [selector alternative]
pressure                   --operating_condition   --> ligand  [selector alternative]
pressure                   --operating_condition   --> permeate  [selector alternative]
pressure                   --operating_condition   --> permeating_species  [selector alternative]
pressure                   --operating_condition   --> rejected_species  [selector alternative]
pressure                   --operating_condition   --> retentate  [selector alternative]
pressure                   --operating_condition   --> selective_layer  [selector alternative]
pressure                   --operating_condition   --> size_exclusion_layer  [selector alternative]
retentate                  --mass_transport        --> contaminant
retentate                  --mass_transport        --> rejected_species
selective_layer            --ionic_transport       --> permeating_species
selective_layer            --selective_permeation  --> feed_solution
selective_layer            --selective_permeation  --> permeate
selective_layer            --surface_binding       --> contaminant
selective_layer            --surface_binding       --> permeating_species
size_exclusion_layer       --ionic_transport       --> permeating_species
size_exclusion_layer       --selective_permeation  --> permeate
substrate                  --mechanical_support    --> selective_layer
substrate                  --mechanical_support    --> size_exclusion_layer
surface_functionalization  --surface_binding       --> contaminant
surfactant                 --constituent_of        --> selective_layer
temperature                --operating_condition   --> chelator  [selector alternative]
temperature                --operating_condition   --> feed_solution  [selector alternative]
temperature                --operating_condition   --> ligand  [selector alternative]
temperature                --operating_condition   --> permeate  [selector alternative]
temperature                --operating_condition   --> permeating_species  [selector alternative]
temperature                --operating_condition   --> rejected_species  [selector alternative]
temperature                --operating_condition   --> retentate  [selector alternative]
temperature                --operating_condition   --> selective_layer  [selector alternative]
temperature                --operating_condition   --> size_exclusion_layer  [selector alternative]
```

#### `solid_phase_extraction`

Required coarse roles `['active_layer', 'medium', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 0

Required relations: `surface_binding`, `mass_transport`

**Roles 20**: `active_layer` · `adsorbate` · `adsorbent_phase` · `chelator` · `column_body` · `concentration` · `contaminant` · `eluent_stripping_solution` · `exposure_duration` · `feed_solution` · `flow_rate` · `guest_species` · `imprinted_site` · `ionic_strength` · `medium` · `ph` · `regeneration` · `species` · `substrate` · `temperature`

**Edges 54**

```
adsorbent_phase            --mass_transport        --> adsorbate
adsorbent_phase            --mass_transport        --> contaminant
adsorbent_phase            --surface_binding       --> adsorbate
adsorbent_phase            --surface_binding       --> contaminant
adsorbent_phase            --surface_binding       --> guest_species
chelator                   --surface_binding       --> adsorbate
chelator                   --surface_binding       --> contaminant
column_body                --mechanical_support    --> adsorbent_phase
concentration              --operating_condition   --> adsorbate  [selector alternative]
concentration              --operating_condition   --> adsorbent_phase  [selector alternative]
concentration              --operating_condition   --> contaminant  [selector alternative]
concentration              --operating_condition   --> eluent_stripping_solution  [selector alternative]
concentration              --operating_condition   --> feed_solution  [selector alternative]
concentration              --operating_condition   --> guest_species  [selector alternative]
eluent_stripping_solution  --mass_transport        --> adsorbate
eluent_stripping_solution  --mass_transport        --> contaminant
eluent_stripping_solution  --mass_transport        --> guest_species
exposure_duration          --operating_condition   --> adsorbate  [selector alternative]
exposure_duration          --operating_condition   --> adsorbent_phase  [selector alternative]
exposure_duration          --operating_condition   --> contaminant  [selector alternative]
exposure_duration          --operating_condition   --> eluent_stripping_solution  [selector alternative]
exposure_duration          --operating_condition   --> feed_solution  [selector alternative]
exposure_duration          --operating_condition   --> guest_species  [selector alternative]
feed_solution              --mass_transport        --> adsorbate
feed_solution              --mass_transport        --> contaminant
feed_solution              --mass_transport        --> guest_species
flow_rate                  --operating_condition   --> adsorbate  [selector alternative]
flow_rate                  --operating_condition   --> adsorbent_phase  [selector alternative]
flow_rate                  --operating_condition   --> contaminant  [selector alternative]
flow_rate                  --operating_condition   --> eluent_stripping_solution  [selector alternative]
flow_rate                  --operating_condition   --> feed_solution  [selector alternative]
flow_rate                  --operating_condition   --> guest_species  [selector alternative]
imprinted_site             --surface_binding       --> adsorbate
imprinted_site             --surface_binding       --> contaminant
ionic_strength             --operating_condition   --> adsorbate  [selector alternative]
ionic_strength             --operating_condition   --> adsorbent_phase  [selector alternative]
ionic_strength             --operating_condition   --> contaminant  [selector alternative]
ionic_strength             --operating_condition   --> eluent_stripping_solution  [selector alternative]
ionic_strength             --operating_condition   --> feed_solution  [selector alternative]
ionic_strength             --operating_condition   --> guest_species  [selector alternative]
ph                         --operating_condition   --> adsorbate  [selector alternative]
ph                         --operating_condition   --> adsorbent_phase  [selector alternative]
ph                         --operating_condition   --> contaminant  [selector alternative]
ph                         --operating_condition   --> eluent_stripping_solution  [selector alternative]
ph                         --operating_condition   --> feed_solution  [selector alternative]
ph                         --operating_condition   --> guest_species  [selector alternative]
regeneration               --process_treatment     --> adsorbent_phase
substrate                  --mechanical_support    --> adsorbent_phase
temperature                --operating_condition   --> adsorbate  [selector alternative]
temperature                --operating_condition   --> adsorbent_phase  [selector alternative]
temperature                --operating_condition   --> contaminant  [selector alternative]
temperature                --operating_condition   --> eluent_stripping_solution  [selector alternative]
temperature                --operating_condition   --> feed_solution  [selector alternative]
temperature                --operating_condition   --> guest_species  [selector alternative]
```

#### `sorption_contactor`

Required coarse roles `['active_layer', 'species']` · required fine-role groups `—` · minimum nodes 2 (material 1) · minimum physical edges 1 · any-of relation groups 1

Required relations: `surface_binding`

Any-of relation groups: {`mass_transport`, `phase_contact`}

**Roles 28**: `active_layer` · `adsorbate` · `adsorbent_phase` · `atmosphere` · `chelator` · `column_body` · `concentration` · `contaminant` · `dopant` · `eluent_stripping_solution` · `exposure_duration` · `feed_solution` · `flow_rate` · `guest_species` · `host_cavity` · `humidity` · `imprinted_site` · `interferent` · `ionic_strength` · `ph` · `pressure` · `regeneration` · `rejected_species` · `species` · `substrate` · `surface_functionalization` · `temperature` · `test_medium`

**Edges 89**

```
adsorbent_phase            --mass_transport        --> adsorbate
adsorbent_phase            --mass_transport        --> contaminant
adsorbent_phase            --mass_transport        --> interferent
adsorbent_phase            --phase_contact         --> atmosphere
adsorbent_phase            --phase_contact         --> feed_solution
adsorbent_phase            --surface_binding       --> adsorbate
adsorbent_phase            --surface_binding       --> contaminant
adsorbent_phase            --surface_binding       --> interferent
atmosphere                 --mass_transport        --> adsorbate
atmosphere                 --mass_transport        --> interferent
atmosphere                 --mass_transport        --> rejected_species
chelator                   --surface_binding       --> contaminant
column_body                --mechanical_support    --> adsorbent_phase
concentration              --operating_condition   --> adsorbate  [selector alternative]
concentration              --operating_condition   --> adsorbent_phase  [selector alternative]
concentration              --operating_condition   --> atmosphere  [selector alternative]
concentration              --operating_condition   --> contaminant  [selector alternative]
concentration              --operating_condition   --> feed_solution  [selector alternative]
concentration              --operating_condition   --> interferent  [selector alternative]
concentration              --operating_condition   --> rejected_species  [selector alternative]
concentration              --operating_condition   --> test_medium  [selector alternative]
dopant                     --constituent_of        --> adsorbent_phase
eluent_stripping_solution  --mass_transport        --> adsorbate
exposure_duration          --operating_condition   --> adsorbate  [selector alternative]
exposure_duration          --operating_condition   --> adsorbent_phase  [selector alternative]
exposure_duration          --operating_condition   --> atmosphere  [selector alternative]
exposure_duration          --operating_condition   --> contaminant  [selector alternative]
exposure_duration          --operating_condition   --> feed_solution  [selector alternative]
exposure_duration          --operating_condition   --> interferent  [selector alternative]
exposure_duration          --operating_condition   --> rejected_species  [selector alternative]
exposure_duration          --operating_condition   --> test_medium  [selector alternative]
feed_solution              --mass_transport        --> adsorbate
feed_solution              --mass_transport        --> contaminant
feed_solution              --mass_transport        --> interferent
feed_solution              --mass_transport        --> rejected_species
flow_rate                  --operating_condition   --> adsorbate  [selector alternative]
flow_rate                  --operating_condition   --> adsorbent_phase  [selector alternative]
flow_rate                  --operating_condition   --> atmosphere  [selector alternative]
flow_rate                  --operating_condition   --> contaminant  [selector alternative]
flow_rate                  --operating_condition   --> feed_solution  [selector alternative]
flow_rate                  --operating_condition   --> interferent  [selector alternative]
flow_rate                  --operating_condition   --> rejected_species  [selector alternative]
flow_rate                  --operating_condition   --> test_medium  [selector alternative]
host_cavity                --surface_binding       --> guest_species
humidity                   --operating_condition   --> adsorbate  [selector alternative]
humidity                   --operating_condition   --> adsorbent_phase  [selector alternative]
humidity                   --operating_condition   --> atmosphere  [selector alternative]
humidity                   --operating_condition   --> contaminant  [selector alternative]
humidity                   --operating_condition   --> feed_solution  [selector alternative]
humidity                   --operating_condition   --> interferent  [selector alternative]
humidity                   --operating_condition   --> rejected_species  [selector alternative]
humidity                   --operating_condition   --> test_medium  [selector alternative]
imprinted_site             --surface_binding       --> contaminant
ionic_strength             --operating_condition   --> adsorbate  [selector alternative]
ionic_strength             --operating_condition   --> adsorbent_phase  [selector alternative]
ionic_strength             --operating_condition   --> atmosphere  [selector alternative]
ionic_strength             --operating_condition   --> contaminant  [selector alternative]
ionic_strength             --operating_condition   --> feed_solution  [selector alternative]
ionic_strength             --operating_condition   --> interferent  [selector alternative]
ionic_strength             --operating_condition   --> rejected_species  [selector alternative]
ionic_strength             --operating_condition   --> test_medium  [selector alternative]
ph                         --operating_condition   --> adsorbate  [selector alternative]
ph                         --operating_condition   --> adsorbent_phase  [selector alternative]
ph                         --operating_condition   --> atmosphere  [selector alternative]
ph                         --operating_condition   --> contaminant  [selector alternative]
ph                         --operating_condition   --> feed_solution  [selector alternative]
ph                         --operating_condition   --> interferent  [selector alternative]
ph                         --operating_condition   --> rejected_species  [selector alternative]
ph                         --operating_condition   --> test_medium  [selector alternative]
pressure                   --operating_condition   --> adsorbate  [selector alternative]
pressure                   --operating_condition   --> adsorbent_phase  [selector alternative]
pressure                   --operating_condition   --> atmosphere  [selector alternative]
pressure                   --operating_condition   --> contaminant  [selector alternative]
pressure                   --operating_condition   --> feed_solution  [selector alternative]
pressure                   --operating_condition   --> interferent  [selector alternative]
pressure                   --operating_condition   --> rejected_species  [selector alternative]
pressure                   --operating_condition   --> test_medium  [selector alternative]
regeneration               --process_treatment     --> adsorbent_phase
substrate                  --mechanical_support    --> adsorbent_phase
surface_functionalization  --constituent_of        --> adsorbent_phase
temperature                --operating_condition   --> adsorbate  [selector alternative]
temperature                --operating_condition   --> adsorbent_phase  [selector alternative]
temperature                --operating_condition   --> atmosphere  [selector alternative]
temperature                --operating_condition   --> contaminant  [selector alternative]
temperature                --operating_condition   --> feed_solution  [selector alternative]
temperature                --operating_condition   --> interferent  [selector alternative]
temperature                --operating_condition   --> rejected_species  [selector alternative]
temperature                --operating_condition   --> test_medium  [selector alternative]
test_medium                --mass_transport        --> contaminant
```

### structural_load_path

#### `adhesive_joint`

Required coarse roles `['structural_phase']` · required fine-role groups `—` · minimum nodes 2 (material 2) · minimum physical edges 1 · any-of relation groups 0

Required relations: `mechanical_load_transfer`

**Roles 14**: `additive` · `adhesive_layer` · `barrier_membrane` · `condition` · `detect_target` · `interfacial_layer` · `load_bearing_member` · `matrix_phase` · `mechanism` · `medium` · `process` · `structural_phase` · `support` · `thermal_path`

**Edges 18**

```
additive                   --constituent_of        --> adhesive_layer
additive                   --constituent_of        --> matrix_phase
adhesive_layer             --mechanical_load_transfer--> interfacial_layer
adhesive_layer             --mechanical_load_transfer--> load_bearing_member
barrier_membrane           --protective_barrier    --> detect_target
condition                  --operating_condition   --> detect_target
detect_target              --thermal_transport     --> thermal_path
interfacial_layer          --mechanical_load_transfer--> adhesive_layer
interfacial_layer          --mechanical_load_transfer--> load_bearing_member
load_bearing_member        --mechanical_load_transfer--> adhesive_layer
load_bearing_member        --mechanical_load_transfer--> interfacial_layer
mechanism                  --mechanism_effect      --> detect_target
medium                     --phase_contact         --> detect_target
process                    --process_treatment     --> adhesive_layer
process                    --process_treatment     --> detect_target
process                    --process_treatment     --> load_bearing_member
structural_phase           --constituent_of        --> matrix_phase
support                    --mechanical_support    --> detect_target
```

#### `fiber_reinforced`

Required coarse roles `['structural_phase']` · required fine-role groups `—` · minimum nodes 2 (material 2) · minimum physical edges 1 · any-of relation groups 0

Required relations: `mechanical_load_transfer`

**Roles 14**: `additive` · `barrier_membrane` · `condition` · `detect_target` · `filler_phase` · `interfacial_layer` · `matrix_phase` · `mechanism` · `medium` · `process` · `reinforcement_phase` · `structural_phase` · `support` · `thermal_path`

**Edges 15**

```
additive                   --constituent_of        --> matrix_phase
barrier_membrane           --protective_barrier    --> detect_target
condition                  --operating_condition   --> detect_target
detect_target              --thermal_transport     --> thermal_path
interfacial_layer          --mechanical_load_transfer--> filler_phase
interfacial_layer          --mechanical_load_transfer--> reinforcement_phase
matrix_phase               --mechanical_load_transfer--> filler_phase
matrix_phase               --mechanical_load_transfer--> interfacial_layer
matrix_phase               --mechanical_load_transfer--> reinforcement_phase
mechanism                  --mechanism_effect      --> detect_target
medium                     --phase_contact         --> detect_target
process                    --process_treatment     --> detect_target
reinforcement_phase        --mechanical_load_transfer--> reinforcement_phase
structural_phase           --constituent_of        --> matrix_phase
support                    --mechanical_support    --> detect_target
```

#### `fracture_fatigue`

Required coarse roles `['structural_phase']` · required fine-role groups `—` · minimum nodes 2 (material 2) · minimum physical edges 1 · any-of relation groups 0

Required relations: `mechanical_load_transfer`

**Roles 13**: `additive` · `barrier_membrane` · `condition` · `detect_target` · `interfacial_layer` · `load_bearing_member` · `matrix_phase` · `mechanism` · `medium` · `process` · `structural_phase` · `support` · `thermal_path`

**Edges 15**

```
additive                   --constituent_of        --> matrix_phase
barrier_membrane           --protective_barrier    --> detect_target
condition                  --operating_condition   --> detect_target
detect_target              --thermal_transport     --> thermal_path
interfacial_layer          --mechanical_load_transfer--> load_bearing_member
interfacial_layer          --mechanical_load_transfer--> structural_phase
load_bearing_member        --mechanical_load_transfer--> interfacial_layer
load_bearing_member        --mechanical_load_transfer--> load_bearing_member
mechanism                  --mechanism_effect      --> detect_target
medium                     --phase_contact         --> detect_target
process                    --process_treatment     --> detect_target
structural_phase           --constituent_of        --> matrix_phase
structural_phase           --mechanical_load_transfer--> interfacial_layer
structural_phase           --mechanical_load_transfer--> structural_phase
support                    --mechanical_support    --> detect_target
```

#### `laminate`

Required coarse roles `['structural_phase']` · required fine-role groups `—` · minimum nodes 2 (material 2) · minimum physical edges 1 · any-of relation groups 0

Required relations: `mechanical_load_transfer`

**Roles 16**: `additive` · `adhesive_layer` · `barrier_membrane` · `condition` · `detect_target` · `interfacial_layer` · `load_bearing_member` · `matrix_phase` · `mechanism` · `medium` · `process` · `reinforcement_phase` · `structural_phase` · `structural_scaffold` · `support` · `thermal_path`

**Edges 21**

```
additive                   --constituent_of        --> matrix_phase
adhesive_layer             --mechanical_load_transfer--> load_bearing_member
barrier_membrane           --protective_barrier    --> detect_target
condition                  --operating_condition   --> detect_target
detect_target              --thermal_transport     --> thermal_path
interfacial_layer          --mechanical_load_transfer--> load_bearing_member
interfacial_layer          --mechanical_load_transfer--> structural_scaffold
load_bearing_member        --mechanical_load_transfer--> adhesive_layer
load_bearing_member        --mechanical_load_transfer--> interfacial_layer
load_bearing_member        --mechanical_load_transfer--> load_bearing_member
load_bearing_member        --mechanical_load_transfer--> structural_scaffold
matrix_phase               --constituent_of        --> load_bearing_member
matrix_phase               --mechanical_load_transfer--> reinforcement_phase
mechanism                  --mechanism_effect      --> detect_target
medium                     --phase_contact         --> detect_target
process                    --process_treatment     --> detect_target
reinforcement_phase        --constituent_of        --> load_bearing_member
structural_phase           --constituent_of        --> matrix_phase
structural_scaffold        --mechanical_load_transfer--> interfacial_layer
structural_scaffold        --mechanical_load_transfer--> load_bearing_member
support                    --mechanical_support    --> detect_target
```

#### `particle_filled`

Required coarse roles `['structural_phase']` · required fine-role groups `—` · minimum nodes 2 (material 2) · minimum physical edges 1 · any-of relation groups 0

Required relations: `mechanical_load_transfer`

**Roles 13**: `additive` · `barrier_membrane` · `condition` · `detect_target` · `filler_phase` · `interfacial_layer` · `matrix_phase` · `mechanism` · `medium` · `process` · `structural_phase` · `support` · `thermal_path`

**Edges 13**

```
additive                   --constituent_of        --> matrix_phase
barrier_membrane           --protective_barrier    --> detect_target
condition                  --operating_condition   --> detect_target
detect_target              --thermal_transport     --> thermal_path
interfacial_layer          --mechanical_load_transfer--> filler_phase
matrix_phase               --mechanical_load_transfer--> filler_phase
matrix_phase               --mechanical_load_transfer--> interfacial_layer
mechanism                  --mechanism_effect      --> detect_target
medium                     --phase_contact         --> detect_target
process                    --process_treatment     --> detect_target
structural_phase           --constituent_of        --> matrix_phase
structural_phase           --mechanical_load_transfer--> structural_phase
support                    --mechanical_support    --> detect_target
```

#### `scaffold_mechanics`

Required coarse roles `['structural_phase']` · required fine-role groups `—` · minimum nodes 2 (material 2) · minimum physical edges 1 · any-of relation groups 0

Required relations: `mechanical_load_transfer`

**Roles 17**: `additive` · `barrier_membrane` · `condition` · `detect_target` · `interfacial_layer` · `load_bearing_member` · `matrix_phase` · `mechanism` · `medium` · `process` · `protective_coating` · `reinforcement_phase` · `scaffold_matrix` · `structural_phase` · `structural_scaffold` · `support` · `thermal_path`

**Edges 21**

```
additive                   --constituent_of        --> matrix_phase
barrier_membrane           --protective_barrier    --> detect_target
condition                  --operating_condition   --> detect_target
detect_target              --thermal_transport     --> thermal_path
interfacial_layer          --mechanical_load_transfer--> load_bearing_member
interfacial_layer          --mechanical_load_transfer--> reinforcement_phase
interfacial_layer          --mechanical_load_transfer--> structural_scaffold
load_bearing_member        --mechanical_load_transfer--> interfacial_layer
load_bearing_member        --mechanical_load_transfer--> load_bearing_member
load_bearing_member        --mechanical_load_transfer--> structural_scaffold
mechanism                  --mechanism_effect      --> detect_target
medium                     --phase_contact         --> detect_target
process                    --process_treatment     --> detect_target
scaffold_matrix            --mechanical_load_transfer--> interfacial_layer
scaffold_matrix            --mechanical_load_transfer--> reinforcement_phase
structural_phase           --constituent_of        --> matrix_phase
structural_scaffold        --mechanical_load_transfer--> interfacial_layer
structural_scaffold        --mechanical_load_transfer--> load_bearing_member
structural_scaffold        --mechanical_load_transfer--> protective_coating
structural_scaffold        --mechanical_load_transfer--> scaffold_matrix
support                    --mechanical_support    --> detect_target
```

#### `tribology`

Required coarse roles `['structural_phase']` · required fine-role groups `—` · minimum nodes 2 (material 2) · minimum physical edges 1 · any-of relation groups 1

Required relations: `mechanical_load_transfer`

Any-of relation groups: {`phase_contact`, `mechanical_support`, `mechanical_load_transfer`}

**Roles 14**: `additive` · `barrier_membrane` · `condition` · `counterface` · `detect_target` · `load_bearing_member` · `lubricant_medium` · `matrix_phase` · `mechanism` · `medium` · `process` · `structural_phase` · `support` · `thermal_path`

**Edges 12**

```
additive                   --constituent_of        --> matrix_phase
barrier_membrane           --protective_barrier    --> detect_target
condition                  --operating_condition   --> detect_target
detect_target              --thermal_transport     --> thermal_path
load_bearing_member        --mechanical_load_transfer--> counterface
lubricant_medium           --phase_contact         --> counterface
lubricant_medium           --phase_contact         --> load_bearing_member
mechanism                  --mechanism_effect      --> detect_target
medium                     --phase_contact         --> detect_target
process                    --process_treatment     --> detect_target
structural_phase           --constituent_of        --> matrix_phase
support                    --mechanical_support    --> detect_target
```

### thermal_management_system

#### `heat_spreader_sink`

Required coarse roles `['thermal_path']` · required fine-role groups `—` · minimum nodes 2 (material 2) · minimum physical edges 1 · any-of relation groups 0

Required relations: `thermal_transport`

**Roles 24**: `absorber` · `actuating_layer` · `atmosphere` · `bottom_contact` · `channel` · `coolant_medium` · `current_collector` · `emissive_layer` · `encapsulation_layer` · `heat_sink` · `heat_source` · `heat_spreader` · `heater_element` · `package_substrate` · `phase_change_material` · `sensing_layer` · `substrate` · `switching_layer` · `test_medium` · `thermal_interface_material` · `thermal_path` · `thermoelectric_active` · `thermoelectric_element` · `top_contact`

**Edges 69**

```
absorber                   --phase_contact         --> atmosphere
absorber                   --thermal_transport     --> heat_sink
absorber                   --thermal_transport     --> heat_spreader
absorber                   --thermal_transport     --> thermal_interface_material
actuating_layer            --thermal_transport     --> heat_sink
actuating_layer            --thermal_transport     --> heat_spreader
actuating_layer            --thermal_transport     --> thermal_interface_material
bottom_contact             --electronic_contact    --> heat_sink
bottom_contact             --electronic_contact    --> heat_spreader
channel                    --thermal_transport     --> heat_sink
channel                    --thermal_transport     --> heat_spreader
channel                    --thermal_transport     --> thermal_interface_material
current_collector          --electronic_contact    --> heat_sink
current_collector          --electronic_contact    --> heat_spreader
emissive_layer             --thermal_transport     --> heat_sink
emissive_layer             --thermal_transport     --> heat_spreader
emissive_layer             --thermal_transport     --> thermal_interface_material
encapsulation_layer        --protective_barrier    --> heat_sink
encapsulation_layer        --protective_barrier    --> heat_spreader
heat_sink                  --phase_contact         --> atmosphere  [selector alternative]
heat_sink                  --phase_contact         --> coolant_medium  [selector alternative]
heat_sink                  --phase_contact         --> test_medium  [selector alternative]
heat_sink                  --thermal_transport     --> heat_sink
heat_source                --thermal_transport     --> heat_sink
heat_source                --thermal_transport     --> heat_spreader
heat_source                --thermal_transport     --> thermal_interface_material
heat_spreader              --constituent_of        --> heat_sink
heat_spreader              --phase_contact         --> atmosphere  [selector alternative]
heat_spreader              --phase_contact         --> coolant_medium  [selector alternative]
heat_spreader              --phase_contact         --> test_medium  [selector alternative]
heat_spreader              --thermal_transport     --> heat_sink
heat_spreader              --thermal_transport     --> heat_spreader
heater_element             --thermal_transport     --> heat_sink
heater_element             --thermal_transport     --> heat_spreader
heater_element             --thermal_transport     --> thermal_interface_material
package_substrate          --mechanical_support    --> heat_sink
package_substrate          --mechanical_support    --> heat_spreader
package_substrate          --phase_contact         --> atmosphere
package_substrate          --phase_contact         --> coolant_medium
package_substrate          --thermal_transport     --> heat_sink
package_substrate          --thermal_transport     --> heat_spreader
phase_change_material      --phase_contact         --> atmosphere  [selector alternative]
phase_change_material      --phase_contact         --> coolant_medium  [selector alternative]
phase_change_material      --phase_contact         --> test_medium  [selector alternative]
sensing_layer              --thermal_transport     --> heat_sink
sensing_layer              --thermal_transport     --> heat_spreader
sensing_layer              --thermal_transport     --> thermal_interface_material
substrate                  --mechanical_support    --> heat_sink
substrate                  --mechanical_support    --> heat_spreader
substrate                  --phase_contact         --> atmosphere
substrate                  --phase_contact         --> coolant_medium
substrate                  --thermal_transport     --> heat_sink
substrate                  --thermal_transport     --> heat_spreader
switching_layer            --thermal_transport     --> heat_sink
switching_layer            --thermal_transport     --> heat_spreader
switching_layer            --thermal_transport     --> thermal_interface_material
thermal_interface_material --phase_contact         --> atmosphere  [selector alternative]
thermal_interface_material --phase_contact         --> coolant_medium  [selector alternative]
thermal_interface_material --phase_contact         --> test_medium  [selector alternative]
thermal_interface_material --thermal_transport     --> heat_sink
thermal_interface_material --thermal_transport     --> heat_spreader
thermoelectric_active      --thermal_transport     --> heat_sink
thermoelectric_active      --thermal_transport     --> heat_spreader
thermoelectric_active      --thermal_transport     --> thermal_interface_material
thermoelectric_element     --phase_contact         --> atmosphere  [selector alternative]
thermoelectric_element     --phase_contact         --> coolant_medium  [selector alternative]
thermoelectric_element     --phase_contact         --> test_medium  [selector alternative]
top_contact                --electronic_contact    --> heat_sink
top_contact                --electronic_contact    --> heat_spreader
```

#### `package_thermal`

Required coarse roles `['thermal_path']` · required fine-role groups `—` · minimum nodes 2 (material 2) · minimum physical edges 1 · any-of relation groups 0

Required relations: `thermal_transport`

**Roles 31**: `absorber` · `actuating_layer` · `adhesive_layer` · `atmosphere` · `binder` · `bottom_contact` · `channel` · `conductive_additive` · `coolant_medium` · `crosslinker` · `current_collector` · `dopant` · `emissive_layer` · `encapsulation_layer` · `filler_phase` · `heat_sink` · `heat_source` · `heat_spreader` · `interfacial_layer` · `package_substrate` · `phase_change_material` · `sensing_layer` · `substrate` · `surfactant` · `switching_layer` · `test_medium` · `thermal_interface_material` · `thermal_path` · `thermoelectric_active` · `thermoelectric_element` · `top_contact`

**Edges 92**

```
absorber                   --thermal_transport     --> heat_sink
absorber                   --thermal_transport     --> heat_spreader
absorber                   --thermal_transport     --> package_substrate
absorber                   --thermal_transport     --> thermal_interface_material
actuating_layer            --thermal_transport     --> heat_sink
actuating_layer            --thermal_transport     --> heat_spreader
actuating_layer            --thermal_transport     --> package_substrate
actuating_layer            --thermal_transport     --> thermal_interface_material
adhesive_layer             --mechanical_support    --> heat_source
adhesive_layer             --mechanical_support    --> heat_spreader
adhesive_layer             --thermal_transport     --> heat_spreader
adhesive_layer             --thermal_transport     --> package_substrate
adhesive_layer             --thermal_transport     --> thermal_interface_material
binder                     --constituent_of        --> thermal_interface_material
bottom_contact             --electronic_contact    --> heat_source
bottom_contact             --electronic_contact    --> heat_spreader
bottom_contact             --electronic_contact    --> thermal_interface_material
channel                    --thermal_transport     --> heat_sink
channel                    --thermal_transport     --> heat_spreader
channel                    --thermal_transport     --> package_substrate
channel                    --thermal_transport     --> thermal_interface_material
conductive_additive        --constituent_of        --> thermal_interface_material
crosslinker                --constituent_of        --> thermal_interface_material
current_collector          --electronic_contact    --> heat_source
current_collector          --electronic_contact    --> heat_spreader
current_collector          --electronic_contact    --> thermal_interface_material
dopant                     --constituent_of        --> thermal_interface_material
emissive_layer             --thermal_transport     --> heat_sink
emissive_layer             --thermal_transport     --> heat_spreader
emissive_layer             --thermal_transport     --> package_substrate
emissive_layer             --thermal_transport     --> thermal_interface_material
encapsulation_layer        --protective_barrier    --> heat_sink
encapsulation_layer        --protective_barrier    --> heat_source
encapsulation_layer        --protective_barrier    --> heat_spreader
encapsulation_layer        --protective_barrier    --> thermal_interface_material
filler_phase               --thermal_transport     --> thermal_interface_material
heat_sink                  --phase_contact         --> atmosphere  [selector alternative]
heat_sink                  --phase_contact         --> coolant_medium  [selector alternative]
heat_sink                  --phase_contact         --> test_medium  [selector alternative]
heat_source                --thermal_transport     --> adhesive_layer
heat_source                --thermal_transport     --> thermal_interface_material
heat_source                --thermal_transport     --> thermal_path
heat_spreader              --phase_contact         --> atmosphere  [selector alternative]
heat_spreader              --phase_contact         --> coolant_medium  [selector alternative]
heat_spreader              --phase_contact         --> test_medium  [selector alternative]
heat_spreader              --thermal_transport     --> heat_sink
heat_spreader              --thermal_transport     --> thermal_interface_material
interfacial_layer          --mechanical_support    --> heat_source
interfacial_layer          --mechanical_support    --> heat_spreader
interfacial_layer          --thermal_transport     --> heat_spreader
interfacial_layer          --thermal_transport     --> thermal_interface_material
package_substrate          --mechanical_support    --> heat_sink
package_substrate          --mechanical_support    --> heat_source
package_substrate          --mechanical_support    --> heat_spreader
package_substrate          --mechanical_support    --> thermal_interface_material
package_substrate          --thermal_transport     --> adhesive_layer
package_substrate          --thermal_transport     --> heat_sink
package_substrate          --thermal_transport     --> heat_spreader
package_substrate          --thermal_transport     --> thermal_interface_material
package_substrate          --thermal_transport     --> thermal_path
phase_change_material      --phase_contact         --> atmosphere  [selector alternative]
phase_change_material      --phase_contact         --> coolant_medium  [selector alternative]
phase_change_material      --phase_contact         --> test_medium  [selector alternative]
sensing_layer              --thermal_transport     --> heat_sink
sensing_layer              --thermal_transport     --> heat_spreader
sensing_layer              --thermal_transport     --> package_substrate
sensing_layer              --thermal_transport     --> thermal_interface_material
substrate                  --mechanical_support    --> heat_source
substrate                  --mechanical_support    --> thermal_interface_material
substrate                  --thermal_transport     --> thermal_path
surfactant                 --constituent_of        --> thermal_interface_material
switching_layer            --thermal_transport     --> heat_sink
switching_layer            --thermal_transport     --> heat_spreader
switching_layer            --thermal_transport     --> package_substrate
switching_layer            --thermal_transport     --> thermal_interface_material
thermal_interface_material --phase_contact         --> atmosphere  [selector alternative]
thermal_interface_material --phase_contact         --> coolant_medium  [selector alternative]
thermal_interface_material --phase_contact         --> test_medium  [selector alternative]
thermal_interface_material --thermal_transport     --> heat_sink
thermal_interface_material --thermal_transport     --> heat_spreader
thermal_interface_material --thermal_transport     --> package_substrate
thermal_path               --thermal_transport     --> heat_sink
thermoelectric_active      --thermal_transport     --> heat_sink
thermoelectric_active      --thermal_transport     --> heat_spreader
thermoelectric_active      --thermal_transport     --> package_substrate
thermoelectric_active      --thermal_transport     --> thermal_interface_material
thermoelectric_element     --phase_contact         --> atmosphere  [selector alternative]
thermoelectric_element     --phase_contact         --> coolant_medium  [selector alternative]
thermoelectric_element     --phase_contact         --> test_medium  [selector alternative]
top_contact                --electronic_contact    --> heat_source
top_contact                --electronic_contact    --> heat_spreader
top_contact                --electronic_contact    --> thermal_interface_material
```

#### `phase_change_thermal`

Required coarse roles `['thermal_path']` · required fine-role groups `—` · minimum nodes 2 (material 2) · minimum physical edges 1 · any-of relation groups 0

Required relations: `thermal_transport`

**Roles 30**: `atmosphere` · `binder` · `bottom_contact` · `conductive_additive` · `coolant_medium` · `crosslinker` · `current_collector` · `encapsulation_layer` · `filler_phase` · `foam_template` · `heat_sink` · `heat_source` · `heat_spreader` · `heater_element` · `interfacial_layer` · `matrix_phase` · `other_mechanism` · `package_substrate` · `percolation_contact` · `phase_change_material` · `phase_transformation` · `phonon_transport` · `reinforcement_phase` · `substrate` · `surfactant` · `test_medium` · `thermal_interface_material` · `thermal_path` · `thermoelectric_element` · `top_contact`

**Edges 59**

```
binder                     --constituent_of        --> phase_change_material
bottom_contact             --electronic_contact    --> heater_element
conductive_additive        --constituent_of        --> phase_change_material
crosslinker                --constituent_of        --> phase_change_material
current_collector          --electronic_contact    --> heater_element
encapsulation_layer        --protective_barrier    --> heat_spreader
encapsulation_layer        --protective_barrier    --> phase_change_material
filler_phase               --constituent_of        --> phase_change_material  [selector alternative]
filler_phase               --thermal_transport     --> heat_spreader
filler_phase               --thermal_transport     --> phase_change_material
foam_template              --mechanical_support    --> phase_change_material
foam_template              --thermal_transport     --> phase_change_material
heat_sink                  --phase_contact         --> atmosphere  [selector alternative]
heat_sink                  --phase_contact         --> coolant_medium  [selector alternative]
heat_sink                  --phase_contact         --> test_medium  [selector alternative]
heat_source                --thermal_transport     --> heat_sink
heat_source                --thermal_transport     --> interfacial_layer
heat_source                --thermal_transport     --> phase_change_material
heat_spreader              --constituent_of        --> phase_change_material
heat_spreader              --phase_contact         --> atmosphere  [selector alternative]
heat_spreader              --phase_contact         --> coolant_medium  [selector alternative]
heat_spreader              --phase_contact         --> test_medium  [selector alternative]
heat_spreader              --thermal_transport     --> heat_sink
heater_element             --thermal_transport     --> interfacial_layer
heater_element             --thermal_transport     --> phase_change_material
interfacial_layer          --constituent_of        --> phase_change_material  [selector alternative]
interfacial_layer          --mechanical_support    --> phase_change_material
interfacial_layer          --thermal_transport     --> filler_phase  [selector alternative]
interfacial_layer          --thermal_transport     --> phase_change_material
interfacial_layer          --thermal_transport     --> reinforcement_phase  [selector alternative]
matrix_phase               --constituent_of        --> phase_change_material  [selector alternative]
matrix_phase               --thermal_transport     --> filler_phase  [selector alternative]
matrix_phase               --thermal_transport     --> heat_spreader
matrix_phase               --thermal_transport     --> phase_change_material
matrix_phase               --thermal_transport     --> reinforcement_phase  [selector alternative]
other_mechanism            --mechanism_effect      --> phase_change_material
package_substrate          --mechanical_support    --> phase_change_material
package_substrate          --thermal_transport     --> phase_change_material
percolation_contact        --mechanism_effect      --> heat_spreader
phase_change_material      --constituent_of        --> phase_change_material
phase_change_material      --phase_contact         --> atmosphere  [selector alternative]
phase_change_material      --phase_contact         --> coolant_medium  [selector alternative]
phase_change_material      --phase_contact         --> test_medium  [selector alternative]
phase_change_material      --thermal_transport     --> heat_sink
phase_change_material      --thermal_transport     --> heat_spreader
phase_transformation       --mechanism_effect      --> phase_change_material
phonon_transport           --mechanism_effect      --> heat_spreader
reinforcement_phase        --constituent_of        --> phase_change_material  [selector alternative]
substrate                  --mechanical_support    --> phase_change_material
substrate                  --thermal_transport     --> phase_change_material
surfactant                 --constituent_of        --> phase_change_material
thermal_interface_material --phase_contact         --> atmosphere  [selector alternative]
thermal_interface_material --phase_contact         --> coolant_medium  [selector alternative]
thermal_interface_material --phase_contact         --> test_medium  [selector alternative]
thermal_interface_material --thermal_transport     --> phase_change_material
thermoelectric_element     --phase_contact         --> atmosphere  [selector alternative]
thermoelectric_element     --phase_contact         --> coolant_medium  [selector alternative]
thermoelectric_element     --phase_contact         --> test_medium  [selector alternative]
top_contact                --electronic_contact    --> heater_element
```

#### `thermal_interface`

Required coarse roles `['thermal_path']` · required fine-role groups `—` · minimum nodes 2 (material 2) · minimum physical edges 1 · any-of relation groups 0

Required relations: `thermal_transport`

**Roles 35**: `absorber` · `actuating_layer` · `adhesive_layer` · `atmosphere` · `binder` · `bottom_contact` · `channel` · `conductive_additive` · `coolant_medium` · `crosslinker` · `current_collector` · `dopant` · `emissive_layer` · `encapsulation_layer` · `filler_phase` · `foam_template` · `heat_sink` · `heat_source` · `heat_spreader` · `heater_element` · `interfacial_layer` · `matrix_phase` · `package_substrate` · `phase_change_material` · `reinforcement_phase` · `sensing_layer` · `substrate` · `surfactant` · `switching_layer` · `test_medium` · `thermal_interface_material` · `thermal_path` · `thermoelectric_active` · `thermoelectric_element` · `top_contact`

**Edges 59**

```
absorber                   --thermal_transport     --> thermal_interface_material
actuating_layer            --thermal_transport     --> thermal_interface_material
adhesive_layer             --mechanical_support    --> thermal_interface_material
adhesive_layer             --thermal_transport     --> thermal_interface_material
binder                     --constituent_of        --> thermal_interface_material
bottom_contact             --electronic_contact    --> thermal_interface_material
channel                    --thermal_transport     --> thermal_interface_material
conductive_additive        --constituent_of        --> thermal_interface_material
crosslinker                --constituent_of        --> thermal_interface_material
current_collector          --electronic_contact    --> thermal_interface_material
dopant                     --constituent_of        --> thermal_interface_material
emissive_layer             --thermal_transport     --> thermal_interface_material
encapsulation_layer        --protective_barrier    --> heat_spreader
encapsulation_layer        --protective_barrier    --> thermal_interface_material
filler_phase               --constituent_of        --> thermal_interface_material  [selector alternative]
filler_phase               --thermal_transport     --> thermal_interface_material
foam_template              --mechanical_support    --> thermal_interface_material
heat_sink                  --phase_contact         --> atmosphere  [selector alternative]
heat_sink                  --phase_contact         --> coolant_medium  [selector alternative]
heat_sink                  --phase_contact         --> test_medium  [selector alternative]
heat_source                --thermal_transport     --> heat_sink
heat_source                --thermal_transport     --> heat_spreader
heat_source                --thermal_transport     --> thermal_interface_material
heat_spreader              --phase_contact         --> atmosphere  [selector alternative]
heat_spreader              --phase_contact         --> coolant_medium  [selector alternative]
heat_spreader              --phase_contact         --> test_medium  [selector alternative]
heater_element             --thermal_transport     --> thermal_interface_material
interfacial_layer          --constituent_of        --> thermal_interface_material  [selector alternative]
interfacial_layer          --mechanical_support    --> thermal_interface_material
interfacial_layer          --thermal_transport     --> filler_phase  [selector alternative]
interfacial_layer          --thermal_transport     --> reinforcement_phase  [selector alternative]
interfacial_layer          --thermal_transport     --> thermal_interface_material
matrix_phase               --constituent_of        --> thermal_interface_material  [selector alternative]
matrix_phase               --thermal_transport     --> filler_phase  [selector alternative]
matrix_phase               --thermal_transport     --> reinforcement_phase  [selector alternative]
package_substrate          --mechanical_support    --> thermal_interface_material
package_substrate          --thermal_transport     --> thermal_interface_material
phase_change_material      --constituent_of        --> thermal_interface_material
phase_change_material      --phase_contact         --> atmosphere  [selector alternative]
phase_change_material      --phase_contact         --> coolant_medium  [selector alternative]
phase_change_material      --phase_contact         --> test_medium  [selector alternative]
reinforcement_phase        --constituent_of        --> thermal_interface_material  [selector alternative]
sensing_layer              --thermal_transport     --> thermal_interface_material
substrate                  --mechanical_support    --> thermal_interface_material
substrate                  --thermal_transport     --> thermal_interface_material
surfactant                 --constituent_of        --> thermal_interface_material
switching_layer            --thermal_transport     --> thermal_interface_material
thermal_interface_material --constituent_of        --> thermal_interface_material
thermal_interface_material --phase_contact         --> atmosphere  [selector alternative]
thermal_interface_material --phase_contact         --> coolant_medium  [selector alternative]
thermal_interface_material --phase_contact         --> test_medium  [selector alternative]
thermal_interface_material --thermal_transport     --> heat_sink
thermal_interface_material --thermal_transport     --> heat_spreader
thermal_interface_material --thermal_transport     --> thermal_interface_material
thermoelectric_active      --thermal_transport     --> thermal_interface_material
thermoelectric_element     --phase_contact         --> atmosphere  [selector alternative]
thermoelectric_element     --phase_contact         --> coolant_medium  [selector alternative]
thermoelectric_element     --phase_contact         --> test_medium  [selector alternative]
top_contact                --electronic_contact    --> thermal_interface_material
```

#### `thermoelectric_module`

Required coarse roles `['thermal_path', 'electrode']` · required fine-role groups `—` · minimum nodes 2 (material 2) · minimum physical edges 1 · any-of relation groups 0

Required relations: `thermal_transport`, `electronic_contact`, `field_transduction`

**Roles 23**: `atmosphere` · `bias_voltage` · `bottom_contact` · `conductive_additive` · `coolant_medium` · `current_collector` · `current_density` · `dopant` · `electrode` · `encapsulation_layer` · `heat_sink` · `heat_source` · `heat_spreader` · `package_substrate` · `phase_change_material` · `substrate` · `test_medium` · `thermal_gradient` · `thermal_interface_material` · `thermal_path` · `thermoelectric_active` · `thermoelectric_element` · `top_contact`

**Edges 53**

```
bias_voltage               --field_transduction    --> thermoelectric_active
bottom_contact             --electronic_contact    --> thermoelectric_active
conductive_additive        --constituent_of        --> thermoelectric_active
current_collector          --electronic_contact    --> thermoelectric_active
current_density            --field_transduction    --> thermoelectric_active
dopant                     --constituent_of        --> thermoelectric_active
encapsulation_layer        --protective_barrier    --> heat_sink
encapsulation_layer        --protective_barrier    --> heat_spreader
encapsulation_layer        --protective_barrier    --> thermoelectric_element
heat_sink                  --phase_contact         --> atmosphere  [selector alternative]
heat_sink                  --phase_contact         --> coolant_medium  [selector alternative]
heat_sink                  --phase_contact         --> test_medium  [selector alternative]
heat_source                --thermal_transport     --> heat_spreader
heat_source                --thermal_transport     --> thermal_interface_material
heat_source                --thermal_transport     --> thermoelectric_active
heat_source                --thermal_transport     --> thermoelectric_element
heat_spreader              --phase_contact         --> atmosphere  [selector alternative]
heat_spreader              --phase_contact         --> coolant_medium  [selector alternative]
heat_spreader              --phase_contact         --> test_medium  [selector alternative]
heat_spreader              --thermal_transport     --> heat_sink
heat_spreader              --thermal_transport     --> package_substrate
heat_spreader              --thermal_transport     --> thermal_interface_material
package_substrate          --mechanical_support    --> thermoelectric_active
package_substrate          --mechanical_support    --> thermoelectric_element
package_substrate          --thermal_transport     --> heat_sink
package_substrate          --thermal_transport     --> heat_spreader
package_substrate          --thermal_transport     --> thermoelectric_active
package_substrate          --thermal_transport     --> thermoelectric_element
phase_change_material      --phase_contact         --> atmosphere  [selector alternative]
phase_change_material      --phase_contact         --> coolant_medium  [selector alternative]
phase_change_material      --phase_contact         --> test_medium  [selector alternative]
substrate                  --mechanical_support    --> thermoelectric_active
substrate                  --mechanical_support    --> thermoelectric_element
thermal_gradient           --field_transduction    --> thermoelectric_active
thermal_interface_material --phase_contact         --> atmosphere  [selector alternative]
thermal_interface_material --phase_contact         --> coolant_medium  [selector alternative]
thermal_interface_material --phase_contact         --> test_medium  [selector alternative]
thermal_interface_material --thermal_transport     --> heat_sink
thermal_interface_material --thermal_transport     --> heat_spreader
thermal_interface_material --thermal_transport     --> package_substrate
thermal_interface_material --thermal_transport     --> thermoelectric_element
thermoelectric_active      --constituent_of        --> thermoelectric_active
thermoelectric_active      --thermal_transport     --> heat_sink
thermoelectric_active      --thermal_transport     --> package_substrate
thermoelectric_active      --thermal_transport     --> thermal_interface_material
thermoelectric_active      --thermal_transport     --> thermoelectric_element
thermoelectric_element     --phase_contact         --> atmosphere  [selector alternative]
thermoelectric_element     --phase_contact         --> coolant_medium  [selector alternative]
thermoelectric_element     --phase_contact         --> test_medium  [selector alternative]
thermoelectric_element     --thermal_transport     --> heat_sink
thermoelectric_element     --thermal_transport     --> package_substrate
thermoelectric_element     --thermal_transport     --> thermal_interface_material
top_contact                --electronic_contact    --> thermoelectric_active
```

