```yaml
# --- the choice -------------------------------------------------------------
shield_choice: slit

# --- the geometry, in the solver's parameter names --------------------------
period_um: 1.0
fill_factor: 0.4
grating_thickness_um: 1.75
ridge_refractive_index: 1.5
ridge_extinction_coefficient: 0.0
fourier_orders: 101

# --- the prediction ---------------------------------------------------------
predicted_band_mean_transmittance_slit: 0.9866
predicted_band_mean_transmittance_plain: 0.8584
predicted_gain_points: 12.8
predicted_band_mean_absorbed_fraction_slit: 0.0
predicted_band_mean_absorbed_fraction_plain: 0.0
predicted_band_mean_reflectance_slit: 0.0134
predicted_band_mean_reflectance_plain: 0.1416
predicted_band_mean_diffracted_fraction_slit: 0.0

# --- mechanism --------------------------------------------------------------
dominant_mechanism: "Subwavelength form birefringence lowers the TM effective index toward air, suppressing the plain slab's quarter-wave Fabry-Perot reflection; absorption and propagating diffraction do not contribute."
polarisation_of_these_numbers: TM
gain_points_other_polarisation: 10.5

# --- angle ------------------------------------------------------------------
gain_points_vs_angle:
  - incidence_angle_deg: 0
    gain_points: 12.8
  - incidence_angle_deg: 30
    gain_points: 8.8
  - incidence_angle_deg: 45
    gain_points: 3.1
  - incidence_angle_deg: 60
    gain_points: -2.1
  - incidence_angle_deg: 75
    gain_points: 8.6
sign_change_incidence_angle_deg: 52.2

# --- where the design stops working -----------------------------------------
max_period_um_before_recommendation_fails: null
reason_for_that_period_limit: "No finite limit is predicted through period_um 100 because the thin, weak phase grating's zeroth Fourier component remains slightly more transmissive than the plain slab even after diffraction opens."
predicted_gain_points_at_period_um_10: 6.7
predicted_gain_points_at_period_um_14: 2.2
fill_factor_optimum_is_interior: no
transmittance_points_per_0.1_fill_factor: -0.8
thickness_sensitivity_points: 10.6

# --- required on every answer -----------------------------------------------
uncertainty: "[12.3, 13.3]; the interval covers finite-pitch corrections to the anisotropic effective-medium calculation and wavelength-grid quadrature."
confidence: 80
abstain: no
what_would_change_it: "A pressure-drop measurement showing that the 0.6-micrometre-wide through-slits admit enough airflow to erase a 12.8-point-equivalent cooling advantage."
not_covered: "No hemispherical or solar-weighted average, mechanical lifetime, fabrication tolerance, gas-flow validation, or thermal-emission model is included; the listed 52.2-degree value is the first TM crossing, and the gain becomes positive again near 68 degrees."
```
