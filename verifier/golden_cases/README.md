# Golden cases

These are reproducible application-level checks over the candidate lane's real solver
wrappers. They are not a gallery of stored output and they do not infer that a plausible
number is correct. Every node is executed, every expected refusal is tested, and every
actual cross-engine parameter transfer goes through `src/adapters.py`.

```sh
python3 -B golden_cases/run.py --dry-run
python3 -B golden_cases/run.py --list
python3 -B golden_cases/run.py --case registered_engine_contract_coverage --run-id registry_check
python3 -B golden_cases/run.py --definitions golden_cases/pfas_molecular_chain.json \
  --case pfas_molecular_multifidelity_smoke --run-id pfas_chain_check
python3 -B golden_cases/run.py --run-id golden_full_YYYYMMDD
```

A case passes when the declared node verdicts, handoff outcomes, and scientific
relations all match. A passing case does not mean every solver node returned `supported`: an expected
`out_of_scope`, `inconclusive`, `contradicted`, or rejected handoff is often the most
important assertion in a case.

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

Electronic adsorption energy is deliberately refused as a reaction enthalpy, and an
equilibrium conversion is deliberately refused as a porous-domain rate constant. These
are missing scientific joints, not unit-conversion inconveniences.

The default registry-wide suite is contract coverage, not a claim that the 37 isolated
defaults form a realistic design. The separate PFAS file executes a real content-addressed
MLIP -> xTB -> counterpoise-DFT molecular chain but is still not a sensor design.
Solver-backed material/receptor/process co-design cases live under `studies/`; they add
named chemistry, candidate comparison, uncertainty propagation, negative controls, and a
study-level selection or explicit abstention.
