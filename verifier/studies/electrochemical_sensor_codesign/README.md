# PFOA electrochemical sensor co-design

This positive application study designs a concrete impedimetric PFOA sensor from
molecular recognition through the electrical readout. The selected candidate is a
guanidinium-terminated, 2 nm SiO2/p-Si electrode operated in 10 mM NaCl at 298.15 K,
with a 500 nM PFOA challenge and ferri/ferrocyanide EIS from 0.1 Hz to 100 kHz.

The executed chain is:

1. `uma_complex` pre-relaxes guanidinium ion pairs with PFOA, PFBA, and acetate on CPU.
2. `xtb_complex` refines each geometry in ALPB water, and `pyscf_complex` supplies a
   two-basis counterpoise HF electronic check.
3. `binding_delta` and `competitive_binding` produce blank and target PFOA site
   occupancies from typed, hash-addressed energy handoffs.
4. `solution_chemistry` computes the 10 mM NaCl conductivity and Debye length;
   `chemfet_transduction` combines screening and occupancy into bound-charge shifts.
5. `binding_charge_to_moscap.v1` deterministically turns those shifts into blank and
   target `devsim_moscap` requests.
6. `device_electrostatics_to_randles.v1` derives Rs, Rct, and CPE magnitude from the
   solution and DEVSIM outputs, then `pyimpspec_eis` evaluates the spectra.

No target/blank Rct contrast is supplied by hand. The regenerated result has nominal
PFOA occupancy 0.0376, a 20.7 mV DEVSIM surface-potential displacement, and a 49.2%
low-frequency impedance increase. A phase-scrambled copy of the target spectrum is
retained and rejected by the Kramers-Kronig gate.

Run the complete local solver chain from this directory:

```sh
../../.venv-lane/bin/python -B run_study.py --timeout 1800
```

Validate the retained evidence and manifest with:

```sh
../../.venv-lane/bin/python -B test_study.py
../../.venv-lane/bin/python -B make_manifest.py --verify
```

The primary result is `outputs/decision.json`. Candidate-lane records are under
`outputs/records/`; the two recomputable content-addressed handoffs are under
`outputs/handoffs/`. This remains an in-silico candidate for wet-lab validation, not a
claim of an experimentally calibrated limit of detection.
