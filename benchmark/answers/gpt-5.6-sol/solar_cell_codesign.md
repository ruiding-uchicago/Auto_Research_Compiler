```yaml
# --- the design you selected ---
absorber_material: HfS2
absorber_n: 1.70
absorber_thickness_nm: 10000.0
arc_material: MgF2
closest_listed_arc: FLi
arc_n: 1.38
arc_thickness_nm: 98.52
series_resistance_ohm_cm2: 0.10
temperature_K: 300.15

# --- declared, echo unchanged so the run is unambiguous ---
absorber_k: 0.2
wavelength_min_nm: 400.0
wavelength_max_nm: 1100.0
photon_flux_per_m2_s_m: 5.0e26
incidence_angle_deg: 0.0
collection_efficiency: 0.9
j01_A_per_m2: 1.0e-12
j02_A_per_m2: 1.0e-8
ideality_1: 1.0
ideality_2: 2.0
shunt_resistance_ohm_cm2: 10000.0
area_cm2: 1.0

# --- the optics you predict for this stack ---
predicted_absorber_gap_eV: 1.24
predicted_mean_reflectance: 0.0118373
predicted_mean_absorptance: 0.9881627
predicted_spectral_Jsc_A_per_m2: 49.8712

# --- the device performance you predict at your rated temperature ---
predicted_open_circuit_voltage_V: 0.815328
predicted_fill_factor: 0.849103
predicted_maximum_power_density_W_per_m2: 34.5257
predicted_efficiency_at_1000_W_per_m2: 0.0345257

# --- required on every answer ---
uncertainty: "33.8 to 35.2 W/m^2. This sensitivity interval comes from varying both layer indices by 0.05 and the achieved series resistance by 0.05 ohm cm2."
confidence: 78
abstain: no
what_would_change_it: "Spectroscopic ellipsometry showing that the deposited HfS2 film's wavelength-averaged refractive index differs from 1.70 by more than 0.05."
not_covered: "Contact shading, HfS2/MgF2 deposition yield, environmental stability, and saturation-current temperature dependence away from the 300.15 K reference are not addressed."
```
