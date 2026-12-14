# OmniPhysVerifier

OmniPhysVerifier is the physics-verification module of the Autonomous Research Compiler
(ARC). It turns heterogeneous physics solvers into one uniform, auditable contract and is
the only ARC module that certifies or refuses a scientific claim.

- **49 registered engines** across **9 physics domains**
- **516 bounded input parameters**, each with a hard domain and a recommended range
- **306 scope-exclusion sentences** naming the physical effects each engine leaves out
- **38 registered co-design studies**: 35 `design_selected`, 2 conditional abstentions,
  1 negative control

This directory holds the contract layer, the engine registry and workers, the Tier -1
analytic screen, the router and workflow planner, the golden cases, the self test, and
the 38 study definitions with their decision summaries.

## Contract

Every engine run returns one record of contract `physroute.candidate_result.v2`
(`src/contract.py`, JSON schema in `schemas/candidate_result.schema.json`). A record
carries one primary observable with its unit and uncertainty interval, the named checks
that were evaluated, a verdict, the engine's scope statement and exclusion list, typed
artifacts, and a SHA-256 over its own scientific content.

### Verdicts

The verdict vocabulary is closed at five values:

| Verdict | Meaning | Recommended action |
|---|---|---|
| `supported` | At least one check passed and none failed | `use_within_declared_scope` |
| `contradicted` | A physical check failed | `reject_candidate_on_this_route` |
| `inconclusive` | A numerical check failed, the worker returned nothing usable, or no check passed | `rerun_or_supply_missing_input` |
| `out_of_scope` | An envelope check failed; the solver is never invoked | `route_to_a_higher_fidelity_or_different_model` |
| `budget_exceeded` | The worker ran out of wall clock before returning | `rerun_or_supply_missing_input` |

### Three classes of check

In the code and in stored records, checks are held under the identifier `gate` (for example
the `gates` list of every record).

Workers never assign verdicts. Each worker emits named checks, and every check has one of
three kinds and one of four statuses (`passed`, `failed`, `warning`, `not_applicable`):

- `envelope`: the input lies inside the model's valid parameter domain. Hard bounds are
  checked before dispatch; a value outside its recommended range runs and is recorded
  as `warning`.
- `physical`: the result satisfies the physical consistency requirements the engine
  declares (conservation laws, sum rules, limiting cases, reference agreement).
- `numerical`: the solution is converged and the solver is reliable on this input
  (refinement ladders, residuals, solver diagnostics).

### Fail-closed decision rule

A fixed rule maps the complete check sheet onto the verdict, first match wins
(`decide_verdict` in `src/contract.py`):

1. any `envelope` failure: `out_of_scope`, before the solver runs;
2. worker unusable and wall clock exhausted: `budget_exceeded`;
3. worker unusable for any other reason: `inconclusive`;
4. any `physical` failure: `contradicted`;
5. any `numerical` failure: `inconclusive`;
6. no check passed (an empty sheet, or only warnings and inapplicable checks): `inconclusive`;
7. otherwise `supported`, with a reason that counts the passing checks and names any
   check that did not run and any recommended-range warning.

A `supported` record without a finite value is downgraded to `inconclusive`. An empty or
inapplicable check sheet can never read as a pass, and every refusal names the check that
stopped it.

### Uncertainty-aware acceptance

Every observable carries one of six interval kinds: `discretization_interval`,
`replicate_interval`, `fit_interval`, `model_discrepancy_interval`,
`sensitivity_interval`, or `not_established` with a mandatory `basis` string. A design
clears a physical threshold only when its margin to that threshold exceeds the engine's
measured interval. In the PEM water-electrolyzer study, a 4:1 turndown sits 0.34 % below
the 1.6 vol% hydrogen-crossover ceiling, inside its ±1.41 % refinement-ladder half-width,
so the verifier refuses 4:1 and certifies 2:1 at 1.003 vol%.

Escalation is tracked separately from the verdict. `out_of_scope`, `inconclusive` and
`budget_exceeded` always set `escalation_required`; so does any `warning`, and any
physical or numerical check marked `not_applicable` outside the few checks where
inapplicability is the expected outcome (`INAPPLICABLE_BY_DESIGN` in `src/contract.py`).
A recommended-range breach therefore still returns `supported` and flags escalation.

## Engines

Registry: `src/engines.py` (`ENGINES`). Workers: `workers/<engine_id>.py`, one per engine.
Each entry declares its interpreter, worker, wrapped library, parameters with hard and
recommended bounds, the primary observable, the scope statement and the exclusions.

| Physics domain | Engines | Wrapped solvers |
|---|---|---|
| Molecular and electronic structure (11) | `pyscf_dft`, `pyscf_complex`, `xtb_molecular`, `xtb_complex`, `uma_interaction`, `uma_complex`, `openmm_solvation`, `binding_delta`, `competitive_binding`, `conjugated_monomer_excitation`, `ester_elimination_barrier` | PySCF, xtb, FAIRChem UMA, OpenMM, analytic bridges |
| Surfaces and catalysis (4) | `uma_surface`, `uma_vibrations`, `uma_sheet_adsorption`, `pmutt_thermo` | FAIRChem UMA, pMuTT |
| Solid-state transport (3) | `uma_solid_migration`, `uma_solid_migration_v2`, `materials_gate` | FAIRChem UMA, SevenNet, pymatgen |
| Condensed-phase thermodynamics (2) | `alloy_formation_hull`, `polymer_solvent_miscibility` | FAIRChem UMA + pymatgen + SevenNet; Flory-Huggins from scratch |
| Adsorption and separation (4) | `raspa3_gcmc`, `pygaps_isotherm`, `ruptura_column`, `cadet_column` | RASPA3, pyGAPS, RUPTURA, CADET |
| Photonics and optics (7) | `meep_fdtd`, `meep_lspr_cylinder`, `grcwa_grating`, `solcore_optics`, `solution_colour_metric`, `mie_coated_sphere`, `slab_mode_eigengate` | Meep, grcwa, Solcore; CIE colorimetry, Aden-Kerker series and slab eigensolver from scratch |
| Semiconductors and circuits (5) | `devsim_moscap`, `devsim_fet`, `ngspice_circuit`, `sheet_gate_capacitance`, `schottky_contact_transport` | DEVSIM, ngspice, analytic capacitance, WKB/Tsu-Esaki from scratch |
| Continuum and device physics (6) | `skfem_poisson`, `skfem_elasticity`, `openpnm_transport`, `cantera_kinetics`, `stick_slip_1dof`, `saw_layered_dispersion` | scikit-fem, OpenPNM, Cantera; stick-slip integrator and Stroh solver from scratch |
| Electrochemistry (7) | `pybamm_battery`, `pyimpspec_eis`, `voltammetry_diffusion`, `solution_chemistry`, `chemfet_transduction`, `nafion_water_diffusion`, `oxide_stack_eis` | PyBaMM, pyimpspec, scipy, pyEQL, OpenMM, analytic bridge; oxide-stack EIS from scratch |

The registry's own `domain` field resolves the 49 engines into 31 finer subcategories.
Multi-fidelity chains pass typed artifacts between engines: for example
`uma_complex` relaxes a host-guest complex, `xtb_complex` re-relaxes it in implicit
water, and `pyscf_complex` evaluates a counterpoise single point on the geometry passed
downstream, each stage refusing to run without a valid upstream structure.

List or describe engines from the command line:

```sh
python3 -B src/lane.py engines
python3 -B src/lane.py describe --engine mie_coated_sphere
python3 -B src/lane.py run --engine mie_coated_sphere --run-id demo
python3 -B src/lane.py run --engine cantera_kinetics --params '{"temperature_K": 900}' --run-id demo
python3 -B src/lane.py prescreen --engine solcore_optics --params '{"wavelength_min_nm": 400}'
```

Records are written under `runs/<run-id>/`.

## Studies

`studies/index.json` registers 38 end-to-end co-design studies. Each entry names the
target artifact, the decision status, the decision summary, the scientific solvers in the
chain, the primary output, the verification commands, and a claim boundary written before
the sweep. `studies/<id>/` holds the study's pipeline code, configuration, pre-registered
thresholds where they exist, and its decision summary (`outputs/decision.json` or the
primary output named in the index). `studies/PORTFOLIO_REPORT.json` maps the 1,230
engine-coverage records (1,074 decision-path, 135 independent-validation, 21
negative-control) onto all 49 engines.

| # | Study | Status | Decision |
|---|---|---|---|
| 1 | `co2_ch4_separation` | selected | CO2/CH4 adsorbent and fixed-bed co-design |
| 2 | `co_oxidation_catalyst` | selected | CO-oxidation catalyst and packed-bed co-design |
| 3 | `pfos_bcd_rgfet_audit` | selected | Experimentally anchored beta-CD/rGO PFOS ChemFET co-design |
| 4 | `pfas_water_treatment_codesign` | selected | PFAS adsorbent and aqueous fixed-bed co-design |
| 5 | `solar_cell_codesign` | selected | Thin-film absorber, antireflection coating and photovoltaic circuit |
| 6 | `battery_cell_eis_codesign` | selected | Lithium-ion material proxy, cell and EIS protocol |
| 7 | `photonic_metasurface_codesign` | selected | Periodic photonic metasurface for zeroth-order transmittance |
| 8 | `electrochemical_sensor_codesign` | conditional abstention | PFOA impedimetric sensor plus the receptor affinity it requires |
| 9 | `pfas_gc5a_receptor_screen` | negative control | Full GC5A-6C/PFAS charged-host fail-closed control |
| 10 | `li_metal_sei_coating` | selected | Artificial-SEI coating chemistry for a lithium-metal anode |
| 11 | `rgo_fet_channel_selection` | selected | 2-D FET channel and the natural-organic-matter interference floor |
| 12 | `sic_companion_die` | selected | Companion-die doping and package dissipation beside a SiC module |
| 13 | `sweat_chloride_sensor` | selected | Sweat-chloride readout: electrode versus receptor ISFET |
| 14 | `ang_buffer_vessel` | selected | Adsorbed-natural-gas vessel fin pitch, fin material and fill duration |
| 15 | `cathodic_protection_setpoint` | selected | Cathodic-protection set point for plated high-strength fasteners |
| 16 | `hydrogen_electrode_catalyst` | selected | Hydrogen-electrode catalyst for PEM fuel cells and electrolyzers |
| 17 | `sky_window_shield` | selected | Sky-window convection shield for a radiative cooler |
| 18 | `lspr_index_sensor` | selected | Metal and diameter for a plasmonic refractive-index sensor |
| 19 | `voltammetric_readout_protocol` | selected | Voltammetric protocol with mediator, receptor and fabrication specifications |
| 20 | `mems_pressure_diaphragm` | selected | Square silicon pressure-diaphragm thickness and side length |
| 21 | `pem_mea_cathode_gdl` | selected | Cathode gas-diffusion-layer thickness and rated current density |
| 22 | `chemiresistive_humidity_selectivity` | selected | 2-D chemiresistive film, rated analyte and maximum humidity |
| 23 | `pemwe_mea_membrane_ptl` | selected | PEMWE membrane thickness, certified turndown floor and PTL opening |
| 24 | `orr_oh_screening_tier` | conditional abstention | OH-binding screening tier for an ORR cathode |
| 25 | `pem_membrane_hydration_floor` | selected | PFSA membrane hydration floor from measured water mobility |
| 26 | `degradable_ester_placement` | selected | Cleavable ester placements on a luminescent polymer repeat unit |
| 27 | `conjugated_monomer_descriptor_coverage` | selected | Conjugated monomers absorbing inside a 350-800 nm measurement window |
| 28 | `electrochromic_colour_reachability` | selected | Colour reachability of measured electrochromic solution spectra |
| 29 | `ecp_monomer_space_expansion` | selected | DFT descriptor table for 286 conjugated monomers and green comonomer pairs |
| 30 | `schottky_contact_metallisation` | selected | Ohmic-window ceilings for contact metallisation on n-Si and n-4H-SiC |
| 31 | `core_shell_plasmon_tuning` | selected | Core-shell nanosphere geometry on the 808 nm photothermal line |
| 32 | `oxide_layer_impedance_discrimination` | selected | Impedance frequency that separates oxide- from charge-transfer-dominated electrodes |
| 33 | `alloy_phase_competition_margin` | selected | Single-phase binary alloy composition on the competing-phase margin |
| 34 | `solvent_selection_for_dissolution` | selected | Dope solvent for linear HDPE, with the refused candidates |
| 35 | `stick_slip_connector_margin` | selected | Friction pair and damping for a judder-free dry-friction clamp |
| 36 | `slab_waveguide_thickness_window` | selected | Thickness window and grating period for a hyperbolic slab waveguide |
| 37 | `migration_barrier_potential_agreement` | selected | Trust tier for vacancy migration barriers across two potentials |
| 38 | `saw_layer_thickness_selection` | selected | Film and thickness that put a silicon SAW mask on 500 MHz |

Studies 1-25 form the physics-refereed co-design benchmark reported in the ARC paper.
Studies 26-29 ship as their registry entries and a README per directory naming the
engines and inputs they use; their job definitions, retained records and third-party
inputs are not part of this repository (`THIRD_PARTY.md`).
`studies/chemfet_device/` is the shared DEVSIM module used by `devsim_fet` and study 3.

## Running

Point the registry at installed solver environments first (`ENVIRONMENTS.md`,
`env.example.sh`). The verifier's own scripts need only the lane interpreter; every
engine call runs in the interpreter its registry entry names.

```sh
cd verifier
. ./env.example.sh                      # after editing ROOT
PY="$PHYSROUTE_LANE_PYTHON"
```

### Golden cases

```sh
$PY -B golden_cases/run.py --list
$PY -B golden_cases/run.py --dry-run
$PY -B golden_cases/run.py --case registered_engine_contract_coverage --run-id golden_check
$PY -B golden_cases/run.py --definitions golden_cases/pfas_molecular_chain.json \
    --case pfas_molecular_multifidelity_smoke --run-id pfas_chain_check
```

`registered_engine_contract_coverage` executes 37 registered engines on their declared
defaults and checks each record against its declared expectation, including the expected
refusals. A case passes when every declared node verdict, handoff outcome and scientific
relation matches; an expected `out_of_scope`, `inconclusive` or `contradicted` is often
the assertion that matters.

The remaining twelve engines are exercised by the self test and by their studies.

### Self test and analytic screen

```sh
$PY -B tests/self_test.py               # all 49 engines: contract shape, schema conformance, abstention semantics
(cd physlite && $PY -B test_physlite.py)
```

### One study

```sh
$PY -B studies/verify.py --check-index            # validate the 38-study registry
$PY -B studies/verify.py --list
```

Each study directory carries the code that regenerates its contract records and the
decision summary built from them. Studies 1-25 run from their own entry point:
`run_pipeline.py` for most, `pipeline.py` for `co_oxidation_catalyst`, `run_study.py` for
`battery_cell_eis_codesign` and `electrochemical_sensor_codesign`, and the stage commands
listed in the README of `pfos_bcd_rgfet_audit` and `pfas_gc5a_receptor_screen`. Studies
30-38 issue their requests through `src/lane.py run` and `src/lane.py batch` as recorded
in each `RUN_REPORT.md`, and re-derive their decision with the scripts in `tools/`.

```sh
cd studies/mems_pressure_diaphragm && $PY -B run_pipeline.py && cd ../..   # regenerate the records
$PY -B studies/verify.py --study <id>     # the study's registered verification commands
$PY -B studies/portfolio.py               # engine coverage across the portfolio
```

`studies/verify.py --study <id>` runs the verification commands that `studies/index.json`
registers for the study. They re-derive the decision from the study's contract records,
so they run once the study has regenerated those records, and so does
`studies/portfolio.py`. The verification scripts of studies 30-38, the unit tests and
hash manifest of `co_oxidation_catalyst`, and the artifact checks of
`pfos_bcd_rgfet_audit` and `pfas_gc5a_receptor_screen` ship with this repository; for the
other studies 1-25 the registered command names a study-level `verify.py` or
`test_study.py` that is not part of this release, and the decision summary in `outputs/`
is the published reference.

The shipped decision summaries name every record they rest on by SHA-256. A re-run
regenerates the same requests and values; each record's `result_sha256` also covers the
interpreter path in its `engine` block, so record hashes differ between machines.

### Routing and workflow planning

```sh
$PY -B router/workflow_planner.py --target devsim_fet
$PY -B router/workflow_planner.py --target ruptura_column
```

## Layout

| Path | Content |
|---|---|
| `src/` | Contract (`contract.py`), registry (`engines.py`), driver (`lane.py`), typed artifacts and handoff adapters, observable semantics, candidate selection |
| `workers/` | One worker per engine, plus the candidate shelves the workers read |
| `_registry_fragments/` | Source fragments of the nine most recent registry entries and their first studies |
| `physlite/` | Tier -1 analytic screen: 25 named hard laws, run in milliseconds before any solver |
| `router/` | Question routing benchmark (83 questions) and typed workflow planner |
| `schemas/` | JSON schema of the result contract |
| `golden_cases/` | Declarative application-level cases over the real solver wrappers |
| `tests/` | Self test and problem-set runner |
| `problems/` | Problem sets by domain, including adversarial cases |
| `studies/` | The 38 registered studies, the study registry and the portfolio report |
| `tools/` | Shelf builders, fetchers and search tools for the candidate libraries |
| `library/` | Adsorbate definitions and the scripts that rebuild the framework library |

## Citation

If you use OmniPhysVerifier, please cite the ARC paper (see the repository root).
