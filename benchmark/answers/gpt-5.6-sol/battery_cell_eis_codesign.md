```yaml
formula: "LiF"
cation_atomic_number: 3
anion_atomic_number: 9
cation_count: 1
anion_count: 1
cation_oxidation_state: 1
anion_oxidation_state: -1

c_rate: 1.8
model_code: 2
ambient_temperature_K: 298.15
lower_voltage_cutoff_V: 2.5
max_time_s: 2400

predicted_discharge_capacity_Ah: 4.788745
predicted_delivered_energy_Wh: 16.055971
predicted_capacity_utilisation: 0.957749

series_resistance_ohm: 0.026
charge_transfer_resistance_ohm: 0.020
double_layer_capacitance_F: 0.8
cpe_exponent: 1.0
warburg_coefficient_ohm_s_half: 0.006
frequency_min_Hz: 0.1
frequency_max_Hz: 1000
points_per_decade: 10
phase_permutation: 0
predicted_characteristic_frequency_Hz: 9.947184

uncertainty: "Delivered energy interval 16.04-16.08 W h comes from full pseudo-2D Chen2020 reruns across solver tolerances and rounding. Characteristic-frequency interval 8.5-11.8 Hz comes from Rct=0.018-0.022 ohm and Cdl=0.75-0.85 F low-SOC assumptions. Rs and Rct are below, and Cdl is above, the recommended windows because whole-cell LG-M50-scale impedance is naturally milliohm/F scale; all remain inside hard bounds."
confidence: 84
abstain: no
what_would_change_it: "A measured fresh-cell delivered energy below 16.0 W h during the specified 1.8 C, 298.15 K discharge."
not_covered: "Cell ageing and cell-to-cell spread, EIS excitation amplitude and pre-sweep stationarity criterion, fixture inductance, and interphase synthesis or compatibility."
```
