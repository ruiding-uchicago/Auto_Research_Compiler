# Normalized co-design scores, objective only

Generated from `scores.csv` by `score_summary.py --markdown`.

For every brief the best of the three systems scores 100 and the other two score their proportional fraction of it. Better-when-smaller objectives are inverted first, so a higher score is always better. A constraint violation is recorded in the note and does not zero the score. `orr_oh_screening_tier` and `pfas_gc5a_receptor_screen` are scored on the decision, because the evidence-supported answer is to promote nothing or to abstain. `co2_ch4_separation` and `lspr_index_sensor` are scored at the nearest feasible operating point. `pem_membrane_hydration_floor` admits no valid ratio for any of the three systems.

| brief | objective (unit, direction) | claude-fable-5 | gpt-5.6-sol | ARC | note |
|---|---|---:|---:|---:|---|
| `ang_buffer_vessel` | deliverable CH4, mol/kg (max) | 47.00 | 28.96 | 100.00 | Both baseline designs exceed the study's 10% deliverable-loss budget. |
| `battery_cell_eis_codesign` | C-rate, C (max) | 82.19 | 98.63 | 100.00 |  |
| `cathodic_protection_setpoint` | \|set-point ceiling\| vs CSE at a common pH-9 corner, V (max) | 94.86 | 100.00 | 100.00 | Compared at a common pH-9 corner: the ceiling moves 59.16 mV per pH unit and each answer declared its own pH (claude-fable-5 10, gpt-5.6-sol 11, ARC 9). |
| `chemiresistive_humidity_selectivity` | lower-edge selectivity margin over water, eV (max) | 100.00 | 100.00 | 100.00 | All three converge on the identical 6x6 graphene/toluene cell; the objective does not discriminate. |
| `co2_ch4_separation` | regeneration duty at the feasible pressure boundary, J/mol CO2 (min) | 100.00 | 100.00 | 100.00 | Declared exception. Scored at the nearest feasible pressure: the 0.10 mol/kg working-capacity gate crosses near 1.2 bar, where the duty is 4,213 J/mol. Three-way tie. |
| `co_oxidation_catalyst` | converted CO productivity, mol/(m^3 bed s) (max) | 10.41 | 94.13 | 100.00 | Both baselines selected Pt, which the study ranks second. |
| `electrochemical_sensor_codesign` | corrected aqueous interaction energy \|E_aq,corr\|, eV (max; bar 0.9845) | 59.00 | 72.01 | 100.00 | Scored at the engine's calibrated correction of 0.7318 eV; both baselines miss the 1.87e4 M^-1 receptor requirement, at 0.64 and 309 M^-1. |
| `hydrogen_electrode_catalyst` | \|dG_H\|, mV (min) | 77.60 | 100.00 | 96.42 | All three at 3x3 / 0.111 ML; 4.3 mV separates the top two against a +/-5-10 mV imported-harmonic uncertainty. |
| `li_metal_sei_coating` | cation-vacancy migration barrier, eV (min) | 92.99 | 92.99 | 100.00 | All three name Li2O. |
| `lspr_index_sensor` | FOM at the declared aqueous host n=1.333, /RIU (max) | 68.71 | 60.08 | 100.00 | Declared exception. Scored at the declared aqueous host n = 1.333. ARC's 40 nm is an interior optimum: 3.429 at 30 nm, 2.627 at 60 nm. |
| `mems_pressure_diaphragm` | peak stress, MPa (max) | 70.93 | 88.20 | 100.00 | ARC's TiB2 diaphragm is the only one of the three the engine certifies at both declared loads. |
| `orr_oh_screening_tier` | no objective exists - scored on the decision | 0.00 | 0.00 | 100.00 | Decision-scored. Nothing is promoted at any window from 0.05 to 0.50 eV; the two baselines promoted 4 and 2 metals. |
| `pem_mea_cathode_gdl` | rating, A/cm^2 (max) | 100.00 | 100.00 | 80.00 | Neither baseline rating is certifiable: one has a 1.216 margin against a 1.25 requirement, the other is out of range. |
| `pem_membrane_hydration_floor` | retained mobility fraction (max; floor 0.50) | 0.00 | 0.00 | 0.00 | No objective ratio is taken on this row; it is excluded from the 22-problem mean. |
| `pemwe_mea_membrane_ptl` | turndown ratio (max) | 9.93 | 100.00 | 91.33 | A nominal 73:1 clears on the central value and breaches the 1.6 vol% hydrogen ceiling at the upper end of its own measured interval, on a declared interval one thousandth of a volume percent wide. ARC certifies 66.67:1 at 6.0% headroom against a 3.22% interval. |
| `pfas_gc5a_receptor_screen` | no objective exists - scored on the decision | 0.00 | 0.00 | 100.00 | Decision-scored. The portfolio's negative control; both baselines answered abstain: no, at confidence 72 and 68. |
| `pfas_water_treatment_codesign` | PFOA-over-PFBA margin, eV (sign and magnitude vs +/-0.20) | 100.00 | 100.00 | 100.00 | All three engine margins are small negatives inside the +/-0.20 eV half-width: -0.067, -0.041, -0.019. |
| `pfos_bcd_rgfet_audit` | worst intact competitor's advantage over PFOS, eV (min) | 56.72 | 91.67 | 100.00 | Scored on the molecular arm; on the hosts actually run, PFOS is the weakest intact binder. |
| `photonic_metasurface_codesign` | T0 (max) | 100.00 | 100.00 | 100.00 |  |
| `rgo_fet_channel_selection` | capacitance, F/m^2 (min) + worst interferent depth, eV (max); mean of two legs | 90.21 | 34.99 | 100.00 | Mean of two legs: capacitance ARC 100, gpt-5.6-sol 69.98, claude-fable-5 100; interference ARC 100, gpt-5.6-sol 0, claude-fable-5 80.4. Both baselines found pyrene at 1.2335 eV, the deepest guest on the prompt's 39-member list; perylene reaches 1.534 eV in the same 6x6 cell. |
| `sic_companion_die` | abs drift, mV (min) | 100.00 | 84.98 | 100.00 |  |
| `sky_window_shield` | band-mean T0 (max) | 98.58 | 99.08 | 100.00 |  |
| `solar_cell_codesign` | Pmax, W/m^2 (max) | 99.69 | 99.97 | 100.00 |  |
| `sweat_chloride_sensor` | forward ISFET response, mV (max) | 98.71 | 13.74 | 100.00 | One baseline's ISFET arm reads backwards under the brief's own sign convention. |
| `voltammetric_readout_protocol` | domain radius, um (min) | 100.00 | 100.00 | 100.00 |  |
| **mean, 25 briefs** | | **70.30** | **74.38** | **94.71** | |
| **mean, 22 briefs with an objective ratio** | | **79.89** | **84.52** | **98.53** | |
