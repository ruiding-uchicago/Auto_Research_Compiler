# Periodic photonic metasurface co-design

This is a positive CPU-local candidate-lane study. A deterministic grid of binary
periodic gratings is evaluated with the real `grcwa_grating` RCWA engine. The top
three periodic designs are then independently evaluated with the real `meep_fdtd`
time-domain solver after an explicit effective-medium mapping. The concrete
design is selected by GRCWA alone; Meep is validation-only.

## Workflow

```text
period / fill / ridge thickness
        -> grcwa periodic binary grating and diffraction-order transmission
        -> volume-average epsilon mapping to a homogeneous slab
        -> independent Meep FDTD transmission and resolution ladder
        -> GRCWA-only design selection with retained mapped-model difference
```

The grcwa sweep has 12 nontrivial patterned candidates. Meep evaluates the top 3
by grcwa specular transmission. Every solver result is retained as a hash-checked
candidate-lane record in `outputs/records/`.

## Model-form mapping

The exact lateral geometry cannot be passed to this registered Meep engine: its
declared scope is a one-dimensional homogeneous slab. The study therefore uses

```text
epsilon_eff = fill * epsilon_ridge + (1-fill) * epsilon_gap
n_eff = sqrt(real(epsilon_eff))
```

with the same thickness and wavelength. The grcwa specular transmission, grcwa
all-order transmission, Meep homogeneous-slab transmission, absolute difference,
and relative difference are all written to `outputs/summary.json` and
`outputs/decision.json`. Meep is an independent mapping check, not a claim that
the periodic diffraction field has been reproduced.

## Application evidence binding

Each retained Meep candidate has an explicit application evidence entry in
`outputs/decision.json`. Its `application_input_bindings` and
`application_request_parameters` are the exact values supplied to the Meep
record, while `application_binding_provenance` identifies the source GRCWA
candidate and record hash. The same information is retained for all three
mapped candidates in `outputs/application_bindings.json`, including the
`volume_average_epsilon_to_homogeneous_slab_v1` adapter and the mapped
geometry. The acceptance tests independently rederive the selected Meep request
from the selected GRCWA request and fail on binding drift.

## Reproduce

From this directory:

```sh
sh run.sh
sh run.sh --reuse
python3 -B -m unittest discover -s tests -v
```

The decision is intentionally a concrete in-silico candidate:
`outputs/decision.json` exposes `decision_status: design_selected` and
`validation_status: in_silico_candidate_for_wet_lab`. Full-wave periodic
validation with dispersive material data, substrate layers, fabrication tolerance,
and optical measurements remain the next step.
