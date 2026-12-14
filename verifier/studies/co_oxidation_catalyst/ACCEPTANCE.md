# Acceptance contract

## Required final outputs

`tests/test_acceptance.py` requires the legacy audit, UMA screen, periodic
DFT/BEP calibration, six-metal microkinetics, baseline reactor records,
96-point reactor design sweep, uncertainty propagation, Pd/Pt cluster attempt
selection, selected candidate decision, engine-evidence contract, and SHA-256
manifest.

## Fail-closed checks

- No `A<=>B` appears in the v2 microkinetic result.
- The invalid UMA O2-reference control fails its physical gate.
- Zero active area produces zero conversion.
- The old 3:1 CO:O2 feed reports a 2/3 ceiling and fails the 90% preflight.
- The production O2-excess feed passes stoichiometry and dilute-film preflight.
- The original Pd `1 mm / 0.8 m s-1` case is rejected even though pressure drop
  at 0.10 m is below 10%, because it reaches the 10% pressure event before 90%.
- A selected reactor design must pass every target-length gate and every local
  robustness corner; all 96 nominal records remain saved.
- Pd/Pt PySCF entries must be attempted and terminal. In this run both are
  failed M4 clean-cluster SCFs, with explicit spin/strategy attempts and no
  accepted adsorption values.
- The final decision selects one concrete catalyst and reactor operating point
  using the declared multi-objective/risk score, while naming the missing
  periodic/experimental data as validation follow-up.
- The primary decision exposes top-level decision_status=design_selected,
  validation_status=in_silico_candidate_for_wet_lab, a nonempty
  selected_design, and flat `engine`/`role`/`record_path`/`file_hash` entries
  for every executed candidate-lane engine. The registry-wrapper portfolio
  includes `uma_surface`, `pmutt_thermo`, `cantera_kinetics`,
  `openpnm_transport`, `pyscf_dft`, and `skfem_poisson`; validation-only
  wrapper outputs are explicitly excluded from the selection objective.
- The five validation-only wrapper requests are not registry defaults. Every
  parameter has an explicit mapping record, every engine has at least one
  dependency on a retained selected-design output, source hashes are current,
  and the final decision carries application relevance plus request/binding
  provenance.
- Application checks require: pMuTT CO entropy agrees with the retained Cantera
  value within 1 J/(mol K); Cantera reproduces the selected CO-adsorption `K1`;
  the selected-particle OpenPNM Thiele modulus is finite and between zero and
  one; PBE triplet O2 is within 25% of spectroscopic `De`; and the selected
  productivity-derived local particle heat rise is positive and below 0.1 K.
- Every manifest entry exists with the recorded byte count and SHA-256.

## Commands

From this directory:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD" TMPDIR="$PWD/tmp" \
  ../../.venv-lane/bin/python -B pipeline.py \
  --reuse-surface --reuse-dft --reuse-reactor-design

PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD" TMPDIR="$PWD/tmp" \
  ../../.venv-lane/bin/python -B reproducibility_check.py

PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD" \
  ../../.venv-lane/bin/python -B -m unittest discover -s tests -v

../../.venv-lane/bin/python -B hash_manifest.py
../../.venv-lane/bin/python -B hash_manifest.py --verify

PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD" TMPDIR="$PWD/tmp" \
  ../../.venv-lane/bin/python -B candidate_lane_evidence.py --refresh
```

The full first-principles attempts can be repeated by omitting `--reuse-dft`;
they are expected to remain scientific failures unless the SCF setup is
materially changed and revalidated.
