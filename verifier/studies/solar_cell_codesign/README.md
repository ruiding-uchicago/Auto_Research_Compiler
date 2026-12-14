# Solar-cell absorber/ARC and circuit co-design

This is a positive, CPU-local candidate-lane study. It searches a deterministic
grid of constant-`n,k` absorber thicknesses and dielectric antireflection coatings
with the real `solcore_optics` engine, then transfers the selected short-circuit
current through the typed candidate-lane handoff into real native `ngspice_circuit`
operating-point sweeps.

## Workflow

```text
absorber thickness + ARC n/thickness
        -> solcore coherent TMM and spectral Jsc
        -> typed same-illumination/current handoff
        -> ngspice two-diode circuit sweep over temperature and series resistance
        -> selected Jsc, Voc, FF, Pmax operating design
```

The optical grid has 12 candidates. The circuit grid has 3 candidates after the
maximum-Jsc optical candidate is selected. Every retained record is a complete
candidate-lane result with its request hash and result hash; no output observable
is inserted by this study.

## Reproduce

From this directory:

```sh
sh run.sh
sh run.sh --reuse
python3 -B -m unittest discover -s tests -v
```

`run.sh` invokes the lane's installed `.venv-lane` Python, which dispatches to
the pinned Solcore and ngspice environments. `--reuse` only reuses a record when
its supplied request, result digest, and candidate-lane record hash all verify.

## Decision boundary

The primary decision is deliberately a concrete in-silico candidate:
`outputs/decision.json` has `decision_status: design_selected` and
`validation_status: in_silico_candidate_for_wet_lab`. The result is not a measured
solar-cell efficiency. Solcore uses constant optical constants and a flat photon
flux; ngspice uses caller-declared lumped diode parameters and an isothermal
two-diode circuit. Wet-lab optical constants, carrier collection, recombination,
and device validation remain the next step.
