# ARC device schema (v5.0.2)

ARC fixes this schema before it reads any paper. The schema defines **13 device families**, **93 device architectures**, **231 component roles** (16 coarse parents over 215 fine roles) and **22 shared relation types**, and it constrains every device graph through **7,716 domain–range rules**: 7,304 executable rules and 412 forbidden rules. The compiler emits only schema-admissible graphs. A relation, role or architecture that the schema does not define cannot appear in a compiled graph, and a graph whose required topology cannot be realized from evidence is quarantined (fail-closed).

Device families are cut on physical invariants rather than application labels. One `electrochemical_cell` family covers batteries, supercapacitors, electrocatalysis, electrochemical sensors, fuel cells, flow cells, electrodeposition and corrosion cells, because all of them are electronically conducting electrodes coupled through an ionic medium. Every family draws its topology from the same 22 relations, while the 215 fine roles keep local component occurrences distinct.

`verify_counts.py` recomputes the schema counts reported in the paper (Section 3.2 and Appendix A.17) from the files in this directory.

## Contents

```
schema/
  spec/global_build_spec_v5_0_2.public.json   the schema as one JSON document
  contract/                                    machine-readable views of the schema (25 files)
  templates/all.json                           the 93 expanded architecture templates
  templates/README.md                          the same templates, rendered for reading
  verify_counts.py                             recomputes the paper's schema counts (standard library only)
  DATA_SOURCES.md                              origin of every file and the cited sample DOIs
  SHA256SUMS                                   checksums of every file in this directory
```

The spec is a public view of frozen specification v5.0.2. It carries the vocabularies, routing, unit conventions, build rules, architecture constraints and the compiled contract; sections that define model inputs and supervision targets, and the authoring records of the specification, are outside this release. `contract/` holds the same content split by section:

| File | Content |
|---|---|
| `contract/core.json` | The vocabularies, routing, unit conventions, build rules and architecture constraints of the specification, as one JSON object. |
| `contract/cue_registry.json` | Definitions of the 67 named evidence cues used as predicate operands. |
| `contract/dictionary_connectability_registry.json` | For each device family, architecture and fine role, whether the role can connect in that architecture, with the rules that connect it. |
| `contract/edge_deduplication_policy_v5.json` | Canonical edge keys and how duplicate supporting rules merge. |
| `contract/edge_semantics_matrix.json` | One row per relation × device family (286 rows): declared use, rule count, resolved coarse endpoint pairs and boundary examples. |
| `contract/evidence_clause_registry.json` | Definitions of the 1,590 evidence tokens referenced by rule predicates. |
| `contract/execution_pipeline.json` | The ordered compiler stages and the quarantine code each stage raises on failure. |
| `contract/forbid_reconciliation_v5.json` | Prohibitions that are policies rather than edges (for example, no physical self-loops). |
| `contract/manifest.json` | Counts and section lists for this contract directory. |
| `contract/material_dictionary.json` | Context-conditioned material-to-role priors (1,202 entries) with override conditions, sample DOIs and rationale. |
| `contract/normalized_rule_index.json` | The 7,716 domain–range rules, each with its device family, architecture, phase, relation, endpoint roles and predicate AST. |
| `contract/optional_edge_scope_policy_v5.json` | Scope of optional, required and any-of relations per architecture. |
| `contract/orphan_node_policy.json` | When a node without a physical path is legal. |
| `contract/override_execution_registry.json` | The rules that execute each scoped endpoint override. |
| `contract/predicate_contract_v5.json` | The closed predicate language: executable fields, logical operators and atomic predicates. |
| `contract/quarantine_alias_map.json` | Free-text failure descriptions mapped to canonical quarantine codes. |
| `contract/quarantine_registry.json` | The canonical quarantine codes. |
| `contract/rule_fingerprints.json` | A content hash for every rule, keyed by `rule_uid`. |
| `contract/same_slot_occurrence_policy.json` | Edges between two occurrences of the same role. |
| `contract/shared_rule_layer.json` | Rules shared across a device family, including same-pair precedence between relations. |
| `contract/specificity_and_competing_edge_policy_v5.json` | How a more specific relation suppresses a weaker one on the same pair. |
| `contract/topology_mode_selection_policy.json` | Selection among alternative topology modes inside one architecture. |
| `contract/validation_suite.json` | Static checks on the compiled contract (reference closure, endpoint legality, minimal fixtures). |
| `contract/variant_constraints.json` | Required relations, any-of relation groups, forbidden relations and minimum role/edge counts for each of the 93 architectures. |
| `contract/variant_realizer_registry.json` | For each architecture, the rules that realize its required relations and a minimal instance that satisfies all constraints at once. |

## The 13 device families

| Device family | Architectures | Domain–range rules | Forbidden | Physical scope |
|---|---:|---:|---:|---|
| `intrinsic_material_system` | 5 | 60 | 19 | Pure DFT/MD/theory or material characterization with no recoverable device wiring; Composite/interface material systems with intrinsic or pair metrics |
| `field_effect_device` | 6 | 481 | 92 | FET sensors and electronic FETs including ISFET/EGFET/GFET/BioFET/OFET/MOSFET/HEMT/TFT/phototransistor |
| `junction_stack_device` | 7 | 90 | 25 | Solar cells, LEDs/OLEDs/QLEDs, photodiodes, rectifiers, p-n/Schottky/heterojunction devices |
| `resistive_switching_transducer` | 8 | 155 | 15 | Chemiresistive sensors, photoconductors, piezoresistive/thermoresistive/magnetoresistive sensors, memristors and resistive memories |
| `electrochemical_cell` | 11 | 564 | 28 | Batteries, supercapacitors, electrocatalysis, electrochemical sensors, fuel cells/electrolyzers, flow cells, electrodeposition and corrosion cells |
| `selective_transport_module` | 10 | 235 | 51 | Membrane separation, adsorption/ion exchange, DAC, chromatography, solid-phase extraction, solvent extraction, leaching, crystallization capture and nonbiological controlled release |
| `catalytic_reactor` | 7 | 111 | 0 | Thermal, photo, homogeneous, heterogeneous, enzymatic and environmental catalysis without an electrochemical electrode circuit |
| `optical_assay` | 6 | 2,085 | 43 | SERS, Raman assays, fluorescence, SPR/LSPR, colorimetric and related optical probe systems with optical readout |
| `interfacial_functional_surface` | 6 | 2,650 | 16 | Protective/functional coatings, passivation, antifouling, adsorption surfaces, corrosion barriers and surface-engineered interfaces not better represented by a full cell/module |
| `electromechanical_transducer` | 8 | 115 | 39 | Piezoelectric/capacitive/acoustic sensors and actuators, QCM/SAW, MEMS/NEMS, soft actuators and resonators |
| `structural_load_path` | 7 | 209 | 24 | Fiber/particle composites, laminates, adhesives, fracture/fatigue systems, tribology/wear and scaffold mechanics |
| `thermal_management_system` | 5 | 288 | 32 | Thermal interface materials, heat spreaders/sinks, package thermal paths, phase-change thermal control and thermoelectric modules |
| `biointerface_delivery_scaffold` | 7 | 673 | 28 | Drug/gene delivery, tissue scaffolds, implants, antimicrobial/antibiofilm surfaces and cell–material interfaces |
| **13 device families** | **93** | **7,716** | **412** | |

Domain–range rules count every rule assigned to a family, including the shared layer that applies to all of its architectures.

## The 93 device architectures

| Device family | Architectures |
|---|---|
| `intrinsic_material_system` | `single_material`, `composite`, `heterostructure`, `surface_adsorption_pair`, `process_conditioned_material` |
| `field_effect_device` | `standard`, `remote_electrolyte_gated`, `floating_gate`, `dual_gate`, `phototransistor`, `biofet` |
| `junction_stack_device` | `pn_diode`, `schottky`, `pin_stack`, `solar_cell`, `light_emitter`, `photodetector`, `tandem` |
| `resistive_switching_transducer` | `chemiresistive_gas_sensor`, `piezoresistive_sensor`, `thermoresistive`, `magnetoresistive`, `photoconductive`, `memristor`, `phase_change_memory`, `simple_two_terminal` |
| `electrochemical_cell` | `battery_half_cell`, `battery_full_cell`, `supercapacitor`, `three_electrode`, `electrocatalysis`, `electrochemical_sensor`, `flow_cell`, `membrane_electrode_assembly`, `photoelectrochemical`, `corrosion_cell`, `coupled_recycling_electrolysis` |
| `selective_transport_module` | `pressure_driven_membrane`, `membrane_distillation`, `ion_exchange`, `sorption_contactor`, `chromatographic_separation`, `solid_phase_extraction`, `liquid_liquid_extraction`, `leaching_extraction`, `crystallization_capture`, `nonbio_release` |
| `catalytic_reactor` | `thermocatalytic`, `photocatalytic`, `homogeneous`, `heterogeneous`, `advanced_oxidation`, `biocatalytic`, `antimicrobial_ros` |
| `optical_assay` | `sers_microfluidic`, `raman`, `fluorescence`, `plasmonic_resonance`, `colorimetric`, `photoluminescence` |
| `interfacial_functional_surface` | `protective_coating`, `passivation`, `antifouling`, `adsorptive_surface`, `corrosion_barrier`, `functionalized_surface` |
| `electromechanical_transducer` | `piezoelectric_sensor`, `piezoelectric_actuator`, `capacitive_pressure`, `qcm`, `saw`, `mems_actuator`, `soft_actuator`, `resonator` |
| `structural_load_path` | `fiber_reinforced`, `particle_filled`, `laminate`, `adhesive_joint`, `fracture_fatigue`, `tribology`, `scaffold_mechanics` |
| `thermal_management_system` | `thermal_interface`, `heat_spreader_sink`, `package_thermal`, `phase_change_thermal`, `thermoelectric_module` |
| `biointerface_delivery_scaffold` | `drug_delivery`, `gene_delivery`, `tissue_scaffold`, `implant_interface`, `antimicrobial_surface`, `antibiofilm`, `cell_interface` |

`templates/README.md` lists, for each architecture, its roles, its rule-emitted edges, its required relations and its minimum counts.

## Component roles: 16 coarse parents over 215 fine roles

Each role has a tier (`coarse` or `fine`), a parent, a node category (`material`, `analyte`, `condition`, `process` or `mechanism`) and the list of device families that admit it (`allowed_skeletons`). Fine roles keep component occurrences distinct, for example `gate_dielectric_top` and `gate_dielectric_bottom` under the coarse parent `dielectric`.

| Coarse parent | Node category | Device families admitting it | Fine roles |
|---|---|---:|---|
| `electrode` | material | 7 | 17: `anode`, `bottom_contact`, `cathode`, `counter_electrode`, `current_collector`, `current_path_heater_contact`, `drain`, `floating_gate`, `gate`, `gate_bottom`, `gate_top`, `lower_external_contact`, `metal_substrate`, `reference_electrode`, `source`, `top_contact`, `working_electrode` |
| `active_layer` | material | 13 | 19: `absorber`, `actuating_layer`, `adsorbent_phase`, `anode_active_material`, `antimicrobial_active`, `bioactive_phase`, `carrier_vehicle`, `catalyst_layer`, `cathode_active_material`, `channel`, `emissive_layer`, `photocatalyst`, `qcm_sensing_film`, `resonator`, `semiconductor_barrier`, `sensing_layer`, `stationary_phase`, `switching_layer`, `thermoelectric_active` |
| `transport_layer` | material | 7 | 9: `blocking_layer`, `buffer_layer`, `diffusion_layer`, `electron_transport_layer`, `gas_diffusion_layer`, `hole_transport_layer`, `interphase_sei`, `ion_transport_layer`, `salt_bridge` |
| `dielectric` | material | 4 | 5: `capacitor_dielectric`, `gate_dielectric_bottom`, `gate_dielectric_top`, `insulating_layer`, `tunnel_barrier` |
| `barrier_membrane` | material | 7 | 7: `encapsulation_layer`, `ion_exchange_membrane`, `passivation_layer`, `proton_exchange_membrane`, `selective_layer`, `separator`, `size_exclusion_layer` |
| `electrolyte` | material | 6 | 8: `gating_electrolyte`, `gel_electrolyte`, `ionic_liquid`, `liquid_electrolyte`, `polymer_electrolyte`, `redox_electrolyte`, `solid_electrolyte`, `supporting_electrolyte` |
| `support` | material | 13 | 11: `catalyst_support`, `column_body`, `flexible_substrate`, `flow_cell_body`, `foam_template`, `implant_substrate`, `membrane_support_layer`, `microfluidic_channel`, `package_substrate`, `structural_scaffold`, `substrate` |
| `recognition_interface` | material | 9 | 13: `antibody`, `aptamer`, `binding_site`, `biointerface_layer`, `chelator`, `corrosion_inhibitor`, `enzyme`, `host_cavity`, `imprinted_site`, `ligand`, `probe`, `receptor`, `surface_functionalization` |
| `additive` | material | 13 | 7: `binder`, `co_catalyst`, `conductive_additive`, `crosslinker`, `defect_site`, `dopant`, `surfactant` |
| `medium` | material | 13 | 13: `atmosphere`, `biological_medium`, `carrier_gas`, `coolant_medium`, `eluent_stripping_solution`, `feed_solution`, `lubricant_medium`, `mobile_phase`, `permeate`, `reaction_medium`, `release_medium`, `retentate`, `test_medium` |
| `species` | analyte | 13 | 13: `adsorbate`, `cargo`, `co_reactant`, `contaminant`, `corrosive_species`, `detect_target`, `guest_species`, `interferent`, `permeating_species`, `product`, `reactant`, `rejected_species`, `target_organism` |
| `mechanism` | mechanism | 13 | 27: `biological_response`, `bond_cleavage`, `carrier_modulation`, `charge_transfer`, `chemisorption`, `coordination`, `electrostatic`, `energy_transfer_quenching`, `friction_wear`, `hydrogen_bonding`, `hydrophobic`, `intercalation`, `interfacial_debonding`, `ion_exchange`, `mass_transport_limited`, `membrane_disruption`, `other_mechanism`, `partitioning`, `passivation_filming`, `percolation_contact`, `phase_transformation`, `phonon_transport`, `physisorption`, `pi_interaction`, `redox`, `ros_generation`, `size_shape_exclusion` |
| `condition` | condition | 13 | 22: `acceleration`, `bias_voltage`, `c_rate`, `concentration`, `current_density`, `cycle_number`, `exposure_duration`, `flow_rate`, `frequency`, `humidity`, `illumination`, `ionic_strength`, `magnetic_field`, `mechanical_strain`, `mechanical_stress`, `ph`, `pressure`, `scan_rate`, `shear_rate`, `specific_current`, `temperature`, `thermal_gradient` |
| `process` | process | 13 | 21: `ald`, `annealing`, `calcination`, `curing`, `cvd`, `drop_casting`, `electrodeposition`, `etching`, `exfoliation`, `extraction_leaching`, `formation_activation`, `hydrothermal`, `lamination`, `plasma_treatment`, `printing`, `pvd_sputtering`, `regeneration`, `solvothermal`, `spin_coating`, `surface_pretreatment`, `uv_ozone_treatment` |
| `structural_phase` | material | 7 | 15: `adhesive_layer`, `cantilever`, `counterface`, `diaphragm`, `filler_phase`, `interfacial_layer`, `load_bearing_member`, `matrix_phase`, `moving_element`, `proof_mass`, `protective_coating`, `qcm_resonator_body`, `reinforcement_phase`, `scaffold_matrix`, `spring_element` |
| `thermal_path` | material | 6 | 8: `heat_sink`, `heat_source`, `heat_spreader`, `heater_element`, `phase_change_material`, `thermal_barrier`, `thermal_interface_material`, `thermoelectric_element` |

## The 22 shared relations

Twelve relations are directed and serialize as one forward edge; ten are symmetric and serialize as two reverse edges of the same type. Each relation in `edge_types` also carries its admitted device families, licensing evidence, allowed coarse endpoint pairs, scoped endpoint overrides (41 in total) and the boundary that separates it from easily confused relations.

| Relation | Direction | Families declaring it | Families with rules | Domain–range rules | Physics the relation asserts |
|---|---|---:|---:|---:|---|
| `constituent_of` | directed | 13 | 13 | 1,178 | A constituent, dopant, binder, additive or phase belongs to a composite or higher-level functional material. |
| `mechanical_support` | directed | 12 | 12 | 1,046 | A substrate, scaffold or backing mechanically supports and constrains another component. |
| `phase_contact` | symmetric | 11 | 12 | 928 | A fluid, ambient or dispersed phase physically contacts/wets a component when no more specific transport, binding, heat-transfer or release relation is supported. |
| `surface_binding` | symmetric | 10 | 11 | 553 | A molecule, ion, biomolecule or organism binds/adsorbs at a material or recognition interface. |
| `ionic_transport` | symmetric | 7 | 7 | 545 | Ions migrate through an ionic conductor or across an ion-conducting contact. |
| `mass_transport` | symmetric | 6 | 6 | 521 | Species move by diffusion, advection or release through a medium or nonselective porous path. |
| `interfacial_charge_transfer` | symmetric | 6 | 6 | 514 | Net electronic charge crosses a material-material or material-species interface during injection, redox, photogating or directed carrier transfer. |
| `protective_barrier` | directed | 7 | 6 | 488 | A coating, passivation or encapsulation layer blocks corrosive, fouling, moisture, gas or ionic species from a protected component. |
| `electronic_contact` | symmetric | 8 | 7 | 337 | Electronic carriers pass across a physically contacting conductive solid-solid interface; this edge encodes carrier-passage, not merely geometric adjacency. |
| `mechanical_load_transfer` | symmetric | 5 | 5 | 333 | Stress/strain is transmitted between solid phases or structural elements across an interface. |
| `energy_transfer` | directed | 4 | 4 | 221 | Excitation energy transfers from a donor/excited/plasmonic component to an acceptor without net electronic charge crossing the interface. |
| `thermal_transport` | symmetric | 7 | 6 | 196 | Heat is conducted across a material path or interface, including interfacial thermal resistance. |
| `operating_condition` | directed | 13 | 9 | 170 | An external testing or operating condition is applied to a component, medium or species. |
| `capacitive_coupling` | symmetric | 3 | 3 | 119 | Electrostatic control occurs across an insulating gap without DC carrier passage. |
| `selective_permeation` | directed | 3 | 3 | 105 | A species crosses a selective barrier under a chemical-potential, pressure or electrical driving force. |
| `optical_excitation` | directed | 7 | 7 | 96 | Incident photons excite an absorber, emitter, plasmonic component or photocatalyst. |
| `reaction_conversion` | directed | 5 | 5 | 88 | A reactant or precursor is converted into a product or transformed species. |
| `process_treatment` | directed | 13 | 8 | 72 | A fabrication or post-treatment step changes a material/component state. |
| `catalytic_activation` | directed | 4 | 4 | 71 | An active material lowers the barrier or activates a reactant/species at an active site. |
| `space_charge_junction` | symmetric | 5 | 5 | 56 | A p-n, Schottky, heterojunction or related interface creates band bending, depletion and a built-in field. |
| `field_transduction` | directed | 3 | 3 | 46 | A mechanical, acoustic, thermal or magnetic stimulus changes the electrical/optical state of a functional material, or vice versa. |
| `mechanism_effect` | directed | 13 | 5 | 33 | A closed mechanism category explains the behavior of a component, interface, species or system. |

When two relations could apply to the same pair, `shared_rule_layer.same_pair_precedence` decides: `space_charge_junction` supersedes ordinary `electronic_contact` unless a separately evidenced ohmic path exists; the specific transport and binding relations supersede `phase_contact`; net carrier transfer takes `interfacial_charge_transfer` and `energy_transfer` applies only without net injection; `constituent_of` never substitutes for a physical interface.

## Domain–range rules

`contract/normalized_rule_index.json` holds all 7,716 rules. Each rule names a device family (`skeleton`), an architecture (`variant`; `null` marks the shared layer of the family), a relation (`edge`) and the two roles it may join (`source_ref`, `target_ref`, with their admissible coarse parents in `source_coarse_candidates` and `target_coarse_candidates`). The `phase` field gives the rule's place in compilation:

| Phase | Rules | Meaning |
|---|---:|---|
| `required` | 150 | realizes a relation the architecture requires |
| `any_of` | 9 | realizes one member of a required any-of relation group |
| `template` | 139 | part of the fixed template topology of a topology mode |
| `conditional` | 6,876 | emits an edge when its evidence predicate holds |
| `shared` | 130 | family-wide rule for processes, conditions, mechanisms and targets |
| `forbidden` | 412 | blocks an edge a fluent reader might otherwise infer; never emits an edge |

Every rule carries a `predicate_ast` in the closed predicate language of `contract/predicate_contract_v5.json`. Its operands are evidence tokens (`contract/evidence_clause_registry.json`) and named cues (`contract/cue_registry.json`), combined with `all`, `any`, `not` and `xor`. `rule_uid` is a stable identifier and `predicate_ast_sha256` hashes the predicate. A forbidden rule from `field_effect_device | standard`:

```json
{
  "skeleton": "field_effect_device",
  "variant": "standard",
  "phase": "forbidden",
  "edge": "electronic_contact",
  "source_ref": "source",
  "target_ref": "drain",
  "source_coarse_candidates": [
    "electrode"
  ],
  "target_coarse_candidates": [
    "electrode"
  ],
  "reason": "This edge bypasses the channel and amounts to a source–drain short; source and drain can each contact only the channel.",
  "predicate_ast": {
    "all": [
      {
        "evidence_any": [
          "explicit_carrier_passage",
          "fixed_conductive_contact_topology",
          "independent_transport_evidence"
        ]
      },
      {
        "evidence_none": [
          "explicit_insulator_between_endpoints",
          "gas_gap_between_endpoints"
        ]
      }
    ]
  },
  "rule_uid": "RULE-10458cb9ec96e4afe8014051a6a06d8969a1028a25eeef829fabea1643ceb360"
}
```

A source–drain electronic contact would bypass the channel and short the device. The predicate matches the evidence that would otherwise license an electronic contact between the two electrodes (carrier passage, with no insulator or gas gap between them). When that evidence is present, the rule blocks the edge instead of emitting it, so source and drain each connect only through the channel.

## Reading a template

`templates/all.json` maps each architecture key `<device family>|<architecture>` to its expanded template. A template lists every role and edge the schema admits for that architecture; a compiled device graph instantiates only the roles and edges evidenced in its source paper. Template sizes range from 4 to 74 roles (median 21) and from 3 to 1,129 rule-emitted edges (median 52).

| Field | Meaning |
|---|---|
| `skeleton`, `variant` | device family and architecture |
| `nodes` | admitted roles: the required coarse roles plus every endpoint referenced by the architecture's rules |
| `node_categories` | node category of each admitted role |
| `edges` | rule-emitted edges: `s` (source role), `e` (relation), `t` (target role), `rule`/`rules` (the rule ids that emit it), `phase`/`phases`, `emit_mode`, `source_candidates`/`target_candidates` (the roles a compound selector may bind) and `selector_alternative` (true when the edge is one alternative of a compound selector) |
| `required_edges` | relations every graph of this architecture must contain |
| `any_of_edge_groups` | groups of relations of which at least one must be realized |
| `optional_edges`, `forbidden_edges` | relations the architecture admits when evidenced, and relations it forbids |
| `required_coarse_families`, `fine_any_of_groups` | coarse roles that must be present, and groups of fine roles of which one must be present |
| `minimum_total_nodes`, `minimum_material_nodes`, `minimum_physical_edges` | minimum graph size |
| `conditional_constraint_profiles`, `topology_profiles_v5` | alternative topology modes inside one architecture, with their own required edges and guards |
| `variant_constraints` | the authoritative constraint block from the schema, from which the fields above are expanded |

Example: `field_effect_device|standard` admits 39 roles and 79 rule-emitted edges. It requires `electronic_contact` and `capacitive_coupling`, needs one role from each of the fine groups {source}, {drain}, {channel}, {gate, gate_top, gate_bottom}, and needs at least 1 physical edge. Among its edges:

```
source                     --electronic_contact    --> channel
drain                      --electronic_contact    --> channel
gate                       --capacitive_coupling   --> gate_dielectric_top
channel                    --capacitive_coupling   --> gate_dielectric_bottom
gate                       --capacitive_coupling   --> channel
```
The gate couples to the channel capacitively, directly or through an explicit gate dielectric, and the source and drain each contact only the channel.

## Verifying the paper's counts

```
python3 schema/verify_counts.py            # full report
python3 schema/verify_counts.py --failures # failing checks only
```
The script uses the Python standard library only. It recomputes the headline counts of Section 3.2 and Appendix A.17 and every row of Tables A19–A23 that is defined by the schema: per family, architectures, domain–range rules, forbidden rules and template role ranges; per architecture, required relations, any-of groups, roles, rule-emitted edges, executable and forbidden rules and minimum counts; per relation, physics text, direction, declaring families, families with rules, rule count, scoped overrides and template edge instances; the full relation × family incidence matrix; and per coarse parent, node category, admitting families, fine roles and the relations it may terminate. Each check prints PASS or FAIL with both values, and the script lists the paper counts it does not recompute.

## Provenance

All files derive from frozen specification v5.0.2 (SHA-256 of the frozen source: `d085c19f07c31f1e6e9976eb7c47276f6252790364dc3ce99656bf8bde685bcf`), recorded in `spec.public_view` and `contract/manifest.json`. Fields such as `origin_path`, `source_rule_id`, `origin_cr_ids`, `revision_source` and `source_path` are stable provenance identifiers from the authoring of the schema. The material dictionary cites sample papers by DOI; its `rationale` and `sample_evidence` fields are written by the authors and contain no source text. `SHA256SUMS` lists a checksum for every file in this directory:

```
cd schema && shasum -a 256 -c SHA256SUMS
```
