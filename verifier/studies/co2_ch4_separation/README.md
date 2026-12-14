# CO2/CH4 adsorbent and process co-design v2

This sidecar performs a CPU-only, traceable screening chain:

```text
official RASPA3 fixtures and GCMC
  -> pure CO2 and CH4 isotherms for MFI and IRMOF-1
  -> direct binary CO2/CH4 GCMC validation
  -> pyGAPS analytic fits and IAST
  -> independent equal-spreading-pressure IAST check
  -> nonlinear two-adsorbate RUPTURA breakthrough
  -> deterministic material/pressure/geometry selection from the near-frontier
```

The actual saved run uses 1000 production cycles, 250 initialization cycles,
three independent seeds per state, and 400 seed-bootstrap draws. It contains 90
RASPA3 jobs: 78 pure-component jobs and 12 direct binary jobs. The design screen
contains 16 RUPTURA jobs over two materials, two adsorption pressures, two column
lengths, and two interstitial velocities.

## Current result

The selected in-silico candidate for subsequent wet-lab/high-fidelity validation
is `design_MFI_500000Pa_L0p5_u0p04`:

| Quantity | Actual saved value |
| --- | ---: |
| CO2 equilibrium working capacity | 0.5691 mol/kg framework |
| IAST CO2/CH4 selectivity | 5.896 |
| Direct binary GCMC selectivity | 5.706, 95% Student-t interval 5.302 to 6.111 |
| CO2 5% breakthrough, 36-point screen | 680.3 s |
| CH4 recovery to the CO2 5% cut | 0.7760 |
| CH4 raffinate purity on CO2/CH4 basis | 0.99986 |
| Dynamic CO2 capacity | 0.8092 mol/kg bed framework |
| Bed framework mass | 0.7936 kg |
| Ergun pressure drop | 29.57 Pa |
| Efficiency-adjusted compression energy | 37.19 kJ/mol CO2 captured |

The 36/48/60-point RUPTURA ladder gives CO2 5% breakthrough times of 680.3,
713.0, and 726.6 s. Seed-bootstrap parameter scenarios give 659.9 to 690.8 s.
These are screening uncertainty indicators, not experimental confidence bounds.
The largest refinement shift in the compression objective is 50.46 J/mol, while
the declared near-frontier tolerance is 100.92 J/mol. The declared
tie-break selects the lowest objective design, then framework mass, equilibrium
working capacity, and finally lexical material/pressure/geometry order. Thus
one concrete candidate is selected without pretending that its physical
length/velocity optimum is uniquely established; the other three remain
near-frontier alternates for follow-up validation.

The primary decision contract is in `outputs/decision.json` and is mirrored in
the detailed `outputs/selected_design.json`. Both expose
`decision_status=design_selected`, `validation_status=in_silico_candidate_for_wet_lab`,
the exact selected design, and the retained custom direct-solver evidence. The
seven `engine_evidence` entries preserve two distinct roles: four study-specific
direct-solver or analytic records are `decision_path`, while actual registered
candidate-lane executions for `raspa3_gcmc`, `pygaps_isotherm`, and
`ruptura_column` are `independent_validation`. The duplicate
`custom_application_evidence` inventory marks all four custom records with
`registered_engine_execution=false`. Registered records remain excluded from
the numeric selection objective. Uncertainty is retained as metadata and does
not block candidate selection.

## Registered-wrapper validation

Run the lightweight registered stage after the saved study outputs exist:

```bash
sh run_registered_validation.sh
```

Use `--reuse` to verify and reuse the immutable targeted records:

```bash
sh run_registered_validation.sh --reuse
```

The stage dispatches `src/lane.py:run_one`, which calls the registered worker
for each engine. It binds the selected MFI/5-bar/1-bar/0.5-m/0.04-m/s design
explicitly, while applying these declared reduced-order adapters:

- `raspa3_gcmc`: pure methane in registered MFI at the selected methane
  partial pressure, using the minimum three-seed 100/50-cycle validation run;
- `pygaps_isotherm`: retained selected-MFI CO2 and methane Langmuir fits mapped
  to generic A/B inputs at 5 bar and 15/85 feed composition;
- `ruptura_column`: retained selected-MFI methane zero-pressure Henry slope,
  selected geometry, and methane feed fraction in the registered single-
  adsorbate-plus-inert model; the selected 0.04 m/s superficial velocity is
  explicitly converted to 0.10 m/s interstitial velocity using the selected
  0.40 void fraction.

These calls do not produce the final binary breakthrough, recovery, purity, or
compression objective. Their immutable v2 envelopes expose the exact candidate
result under both `record` and `registered_result`, and decision descriptors
copy `application_input_bindings` exactly from `record.request.supplied`.
Source hashes, commands, and adapter limitations are in
`outputs/registered_wrapper_validation/`. The original v1 execution envelopes
are retained under `compatibility_predecessors`; the first inconclusive
CO2-Henry RUPTURA attempt remains under `superseded_attempts`.

## Run

Reproduce the saved CPU run:

```bash
bash run_actual.sh
```

Pass `--reuse` to validate and reuse matching RASPA and worker records:

```bash
bash run_actual.sh --reuse
```

The Python driver's deeper defaults are 1000 production and 250 initialization
cycles. Reusing a result with different cycles, seed, pressure, fixture hash,
binary hash, or simulation request is refused.

Verify the saved outputs without rewriting them:

```bash
bash verify.sh
```

After an intentional source or documentation edit, refresh the self-excluding
manifest explicitly with `python3 -B run_pipeline.py --manifest-only`, then rerun
the read-only verifier.

## Claim boundary

The reported `zero_pressure_henry_slope_mol_per_kg_Pa` is the analytic derivative
of the fitted isotherm at zero pressure. RUPTURA horizon sizing uses only named
operating secants, `q(p*)/p*`; those values are not Henry constants and are not
used for material ranking.

This is a rigid-framework, short-GCMC, isothermal adsorption-step design screen. It is
initialized as an inert-purged bed with zero adsorbed loading. It is not a cyclic
PSA result, an experimental validation, a heat-balance calculation, or a
prediction using measured pellet kinetics. See `outputs/abstention.json` and
`INTEGRATION.md` for retained limitations before integrating any claim.
