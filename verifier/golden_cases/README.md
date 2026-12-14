# Golden cases

These are reproducible application-level checks over the verifier's solver wrappers. Every
node is executed, every expected refusal is tested, and every cross-engine parameter
transfer goes through `src/adapters.py`.

```sh
python3 -B golden_cases/run.py --dry-run
python3 -B golden_cases/run.py --list
python3 -B golden_cases/run.py --case registered_engine_contract_coverage --run-id registry_check
python3 -B golden_cases/run.py --definitions golden_cases/pfas_molecular_chain.json \
  --case pfas_molecular_multifidelity_smoke --run-id pfas_chain_check
python3 -B golden_cases/run.py --run-id golden_full_YYYYMMDD
```

A case passes when the declared node verdicts, handoff outcomes, and scientific
relations all match. An expected `out_of_scope`, `inconclusive`, `contradicted`, or
rejected handoff is often the most important assertion in a case.

The full suite covers 37 of the 49 registered engines; the twelve engines registered
after it (`conjugated_monomer_excitation`, `ester_elimination_barrier`,
`solution_colour_metric`, `mie_coated_sphere`, `slab_mode_eigengate`,
`schottky_contact_transport`, `oxide_stack_eis`, `alloy_formation_hull`,
`polymer_solvent_miscibility`, `uma_solid_migration_v2`, `stick_slip_1dof`,
`saw_layered_dispersion`) are exercised by `tests/self_test.py` and by their studies.
Two handoffs are executable:

- Solcore short-circuit current density to ngspice photocurrent density, with common
  illumination, collection, and sign conventions attested.
- pyGAPS finite-operating-state secant to RUPTURA's linear isotherm coefficient, through
  an explicit local-linearization adapter.

Two transfers are refused because no valid physical handoff exists: an electronic
adsorption energy as a reaction enthalpy, and an equilibrium conversion as a porous-domain
rate constant.

The registry-wide suite tests contract coverage on the 37 engines' declared defaults. The
separate PFAS file executes a content-addressed MLIP -> xTB -> counterpoise-DFT molecular
chain. Solver-backed material, receptor and process co-design cases live under `studies/`; they add
named chemistry, candidate comparison, uncertainty propagation, negative controls, and a
study-level selection or explicit abstention.
