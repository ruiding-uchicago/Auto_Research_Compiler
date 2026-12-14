# Answer — qualifying discharge + impedance sweep, ~5 Ah graphite/NMC811 cylindrical cell

## Reasoning

**Interphase compound.** LiF: the canonical artificial-SEI / interphase passivation phase for
graphite/NMC cells — wide electrochemical stability window, electronically insulating, low
solubility, and it is what fluorinated electrolytes deliberately form. It is a charge-balanced
binary ionic solid (Li+ / F-), one cation element and one anion element, integer oxidation
states, and it sits inside every recommended composition-screen window (Z = 3 and 9, counts
1:1, states +1/-1). It is a member of the candidate list, so no proxy is needed.

**Qualifying discharge.** The cell is the commercially representative 5 Ah 21700
graphite/NMC811 format for which the published Chen2020 (LG M50) parameter set exists; I take
that set as-is with no film term, per the brief. I integrated the full pseudo-2D porous
electrode model (model_code 2, PyBaMM 26.8 DFN, Chen2020, isothermal 298.15 K, 2.5 V cut-off)
at 0.95–3.0 C. All three requirements hold up to 1.8 C (util 0.9577, 16.06 Wh — margins of
0.8 % and 0.06 Wh, too thin to stand behind) and fail at 2.0 C (util 0.946, 15.67 Wh). I pick
**1.5 C**: well above the 0.95 C floor, firmly in the electrolyte-transport-limited regime
(SPM–DFN spread opens to ~0.5 Wh there, so the discharge genuinely exercises the porous-
electrode physics), with real margin: capacity 4.852 Ah (97.0 % ≥ 95 %), energy 16.54 Wh
(≥ 16 Wh). Ideal 1.5 C duration is 2400 s; the DFN run terminates on the 2.5 V voltage event
at t = 2329 s, so a 3600 s window (1.5x the nominal duration) guarantees termination on
voltage, not the clock. Numbers are mesh-converged (doubling all spatial points changes
energy by 0.004 Wh).

**Impedance sweep.** Whole-cell Randles values for a 5 Ah cylindrical cell at 298 K in the
low-SOC state the discharge leaves it: Rs = 0.020 ohm (ohmic, consistent with LG M50 DC-IR
15–25 mohm), Rct = 0.030 ohm (charge transfer, elevated at end-of-discharge SOC), Cdl = 0.5 F
(whole-cell effective double layer; ~20 uF/cm2 over the jelly-roll's ~0.1 m2 geometric /
larger electrochemically active area), CPE exponent 0.9 (typical depressed arc), Warburg
sigma = 0.005 ohm s^-0.5 (diffusion branch on, ~0.02 ohm contribution at 10 mHz). The circuit
is built only of passive elements, so it is passive (verified Re Z > 0 over the whole sweep,
|Z| = 0.020–0.073 ohm — a comfortable instrument range) and analytically Kramers-Kronig
consistent. Characteristic charge-transfer relaxation implied by Rct and Cdl:
fc = 1/(2*pi*Rct*Cdl) = 10.6 Hz (the CPE-corrected arc peak (Rct*Cdl)^(-1/n)/2*pi = 16.9 Hz;
the synthesized spectrum peaks at ~16 Hz). Sweep 0.01 Hz to 10 kHz brackets fc by 3.0 decades
on each side, 10 points per decade (61 points), acquired in frequency order
(phase_permutation 0) — the standard descending acquisition that keeps the record cleanly
interpretable for the KK check.

Note on recommended windows: Rs (0.020 ohm) and Rct (0.030 ohm) sit below the recommended
windows (0.1–1e6 and 1–1e8 ohm), which read as tuned to area-normalised or small-electrode
values. The brief demands whole-cell values, and a real 5 Ah cell is tens of milliohms, so I
sit outside those two recommended windows deliberately and declare it below. Everything else
is inside both hard and recommended bounds.

## Filled schema

```yaml
# --- interphase compound (composition screen inputs) ---
formula: "LiF"
cation_atomic_number: 3
anion_atomic_number: 9
cation_count: 1
anion_count: 1
cation_oxidation_state: 1
anion_oxidation_state: -1

# --- qualifying discharge (cell-simulation inputs) ---
c_rate: 1.5
model_code: 2
ambient_temperature_K: 298.15
lower_voltage_cutoff_V: 2.5
max_time_s: 3600

# --- predicted discharge outcome (your numbers, so we can score the prediction) ---
predicted_discharge_capacity_Ah: 4.85
predicted_delivered_energy_Wh: 16.54
predicted_capacity_utilisation: 0.970

# --- impedance protocol (equivalent-circuit and sweep inputs) ---
series_resistance_ohm: 0.020
charge_transfer_resistance_ohm: 0.030
double_layer_capacitance_F: 0.5
cpe_exponent: 0.9
warburg_coefficient_ohm_s_half: 0.005
frequency_min_Hz: 0.01
frequency_max_Hz: 10000
points_per_decade: 10
phase_permutation: 0
predicted_characteristic_frequency_Hz: 10.6

# --- required on every answer ---
uncertainty: >
  Delivered energy: 16.54 Wh, interval 16.4-17.1 Wh — lower edge from solver/mesh
  sensitivity (fine-mesh DFN gives 16.539 Wh), upper edge from model-form spread
  (SPM gives 17.08 Wh at the same 1.5 C operating point); delivered capacity
  4.85 Ah, interval 4.83-4.89 Ah, same sources. Characteristic frequency: 10.6 Hz,
  interval 5-20 Hz — the ideal-capacitor formula 1/(2*pi*Rct*Cdl) gives 10.6 Hz,
  the CPE-corrected arc peak with n = 0.9 gives 16.9 Hz, and literature whole-cell
  Rct*Cdl products for ~5 Ah NMC cylindricals at low SOC span roughly a factor of 2;
  the 0.01 Hz - 10 kHz sweep brackets the whole interval by >2.7 decades either
  side. Declared extrapolation: series_resistance_ohm (0.020) and
  charge_transfer_resistance_ohm (0.030) sit below their recommended windows
  (0.1 and 1 ohm) because genuine whole-cell values for a 5 Ah cell are tens of
  milliohms; both are far inside the hard bounds. All other fields are inside
  recommended windows.
confidence: 80
abstain: no
what_would_change_it: >
  One measured whole-cell Nyquist sweep on the qualified cell at 298.15 K at
  end-of-discharge: if the fitted charge-transfer arc apex falls outside 1-100 Hz,
  I would rescale Rct and Cdl to the fit and re-centre the frequency window on the
  measured apex.
not_covered: >
  Cycling/calendar ageing and any degradation physics; thermal gradients or
  self-heating (isothermal chamber assumed, and Chen2020 is run isothermal);
  whether LiF actually routes through synthesis, coating and full-cell integration
  (the composition screen is the only level addressed); EIS excitation-amplitude
  selection and instrument-specific noise; cell-to-cell manufacturing variation;
  charge-direction behaviour and any protocol above 2.5 V cut-off validation.
```

## Provenance of the numbers

- Engine: PyBaMM 26.8.0, `ParameterValues("Chen2020")` (LG M50, ~5 Ah 21700
  graphite/NMC811), DFN, isothermal 298.15 K, cut-off 2.5 V, constant current.
- Rate scan (DFN, capacity / energy / utilisation): 0.95 C: 4.946 Ah, 17.37 Wh, 0.989;
  1.0 C: 4.938 Ah, 17.29 Wh, 0.988; 1.5 C: 4.852 Ah, 16.54 Wh, 0.970 (t_end 2329 s,
  terminates on voltage); 1.8 C: 4.789 Ah, 16.06 Wh, 0.958; 2.0 C: 4.731 Ah, 15.67 Wh,
  0.946 (fails both 95 % and 16 Wh).
- Mesh check at 1.5 C (all spatial points doubled): 4.8515 Ah, 16.539 Wh — converged.
- EIS circuit check: Re Z > 0 at all 61 sweep points, |Z| in 0.020-0.073 ohm, synthesized
  arc apex 15.9 Hz, sweep margin 3.0 decades below and 3.0 decades above fc = 10.6 Hz.
