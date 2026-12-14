```yaml
# --- the design (these are the choices being scored) ---
material: silver
diameter_nm: 23.1
host_refractive_index_low: 1.883
host_refractive_index_high: 2.000
host_medium: "custom high-index nanocomposite; closest listed medium is PVK (n=1.75)"

# --- the run configuration you want it evaluated at ---
wavelength_min_nm: 300
wavelength_max_nm: 550
resolution_pixels_per_um: 1200
pml_thickness_um: 0.50
monitor_padding_um: 0.30
polarisation_code: 0

# --- your quantitative predictions for that design ---
predicted_peak_wavelength_nm: 420.1
predicted_sensitivity_nm_per_RIU: 112.9
predicted_extinction_linewidth_nm: 58.9
predicted_q_scattering_at_peak: 3.49
predicted_fom_RIU_inverse: 6.69

# --- required on every answer ---
uncertainty: "[5.4, 8.0] RIU^-1; derived from estimated linewidth, peak-position, scattering-efficiency, grid-discretisation, and joint diameter/host extrapolation errors."
confidence: 76
abstain: no
what_would_change_it: "If ellipsometry finds Ag Drude damping above 0.048 eV, the optimum diameter would move upward."
not_covered: "Finite wire length, substrates, host absorption or dispersion, surface/interface damping, oxidation, roughness, fabrication tolerances, and temperature drift."
```
