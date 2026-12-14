# PFOA electrochemical sensor co-design

This study is a conditional abstention. It carries an impedimetric PFOA sensor from
molecular recognition through the electrical readout and withdraws the sensor selection:
no sensor is claimed. What it publishes is the receptor requirement, Ka >= 1.87e4 M^-1,
together with the electrode, electrolyte and blank readout that set it: a 2 nm SiO2/p-Si
electrode in 10 mM NaCl at 298.15 K, a 500 nM PFOA challenge, and ferri/ferrocyanide EIS
from 0.1 Hz to 100 kHz.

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

No target/blank Rct contrast is supplied by hand. With the non-electronic correction
calibrated against the measured guanidinium/acetate association (Springs and Haake,
Ka = 0.37 M^-1), PFOA occupancy at 500 nM is 1.38e-08 and the impedance increase is
1.5e-07, so the modelled monovalent guanidinium receptor misses the requirement by 5.8
decades. A phase-scrambled copy of the target spectrum is retained and rejected by the
Kramers-Kronig check.

Run the complete local solver chain from this directory:

```sh
$PHYSROUTE_LANE_PYTHON -B run_study.py --timeout 1800
```

Then write and verify the manifest:

```sh
$PHYSROUTE_LANE_PYTHON -B make_manifest.py
$PHYSROUTE_LANE_PYTHON -B make_manifest.py --verify
```

The primary result is `outputs/decision.json`. A run writes the contract records under
`outputs/records/` and the two recomputable content-addressed handoffs under
`outputs/handoffs/`.
