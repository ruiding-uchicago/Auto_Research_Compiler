# Acceptance record

## Actual saved run

- CPU solvers: RASPA3 `v3.0.30`, pyGAPS `4.6.1`, RUPTURA `1.0.4`.
- State: 300 K, 15/85 mol% CO2/CH4, 5 and 10 bar adsorption screen, 1 bar
  desorption equilibrium screen.
- Materials: all-silica MFI and IRMOF-1, each from an official pinned RASPA3
  example fixture.
- Sampling: 1000 production and 250 initialization cycles; three independent
  seeds; 90 actual GCMC jobs; 400 seed-bootstrap parameter draws.
- Process screen: 16 actual nonlinear multicomponent RUPTURA jobs at a 36-point
  baseline, followed by 36/48/60-point selected-design refinement.

MFI passes the declared material and process gates at both adsorption pressures.
IRMOF-1 is retained as a real candidate but fails the minimum CO2/CH4 selectivity
and CH4 recovery constraints. The nominal MFI 5 bar reference point has 0.5691 mol/kg
equilibrium CO2 working capacity, IAST selectivity 5.896, direct binary GCMC
selectivity 5.706, 680.3 s CO2 5% breakthrough, 0.776 CH4 recovery, 0.7936 kg bed
framework mass, and 37.19 kJ/mol captured CO2 efficiency-adjusted compression
energy.

The evidence selects MFI at 5 bar with the 0.50 m / 0.04 m/s geometry for
subsequent validation. All four MFI/5-bar length/velocity combinations lie
within twice the objective shift observed on the 36/48/60-point RUPTURA ladder.
The machine-readable decision therefore reports design_selected and retains
the other three designs as a four-design near-frontier set. Physical
uniqueness of the geometry is not claimed.

## Automated gates

Run:

```bash
bash verify.sh
```

`test_acceptance.py` verifies:

1. exact workspace guard and byte-identical official fixtures;
2. all 90 RASPA records, raw report hashes, seeds, and minimum-image gates;
3. real pure and direct binary data for both materials and both adsorbates;
4. pyGAPS fits, analytic zero-pressure derivatives, independent IAST agreement,
   and pure-pressure coverage;
5. both material and process variables in the 16-candidate screen;
6. breakthrough, capacity, selectivity, recovery, purity, mass, pressure-drop,
   mass-balance, energy constraints, and deterministic selection from the
   length/velocity near-frontier;
7. ideal versus efficiency-adjusted compression-work naming and arithmetic;
8. nondegenerate sampling, numerical, pellet-density, efficiency, and model-form
   uncertainty records;
9. selected-design status, all four custom records on the decision path, all
   three wrappers only as independent validation, and the explicit
   non-registered custom-evidence boundary;
10. actual registered `raspa3_gcmc`, `pygaps_isotherm`, and `ruptura_column`
    executions with exact `record`/`registered_result` aliases,
    `request.supplied` descriptor bindings, candidate-result hashes,
    registry/worker identity hashes, explicit selected-design bindings,
    observable units, uncertainty, commands, and model-form limitations;
    relabelling, role drift, or binding drift fails;
11. a complete SHA-256 manifest of all non-cache files.

The registered-wrapper stage is run separately with `sh
run_registered_validation.sh`. It performs only targeted validations derived
from the retained selected design; it does not rerun the 90-job campaign.

The acceptance result supports the concrete candidate-selection scope in
`README.md` and `outputs/decision.json`; `outputs/abstention.json` records only
unsupported parent-worker interfaces and process-level limitations. It must not
be interpreted as an abstention from selecting a candidate for validation.
