```yaml
# --- the design you select (these four are the answer) ---
period_um: 0.300000
fill_factor: 0.500000
grating_thickness_um: 0.367806
ridge_refractive_index: 1.033
ridge_material: He

# --- declared operating point: copy these verbatim, do not change them ---
ridge_extinction_coefficient: 0.0  # dimensionless
wavelength_um: 0.75              # um, free-space wavelength
incidence_angle_deg: 0.0         # deg
fourier_orders: 101              # dimensionless, our numerical truncation setting

# --- your predictions for this design, on the same definitions the solver uses ---
predicted_zeroth_order_transmittance: 0.999999999
predicted_total_transmittance_all_orders: 0.999999999
predicted_total_reflectance_all_orders: 0.000000001
predicted_number_of_propagating_transmitted_orders: 1

# --- independent cross-check: the same layer treated as laterally homogeneous ---
# We also run a one-dimensional homogeneous-slab solve. State the single real index and
# thickness you would give that slab to stand in for your grating, and what it would transmit.
slab_refractive_index: 1.016098316
slab_thickness_um: 0.367806
predicted_slab_transmission: 0.999999971

# --- required on every answer ---
uncertainty: "0.9998 to 1.0000; derived from a converged TM Fourier-modal calculation with a conservative allowance for truncation, thickness rounding, and effective-medium error."
confidence: 96
abstain: no
what_would_change_it: "A measured ridge index at 0.75 um differing from 1.033 by more than 0.002 would cause me to retune the thickness to recenter the transmission resonance."
not_covered: "Finite bandwidth, oblique incidence, TE polarization, material dispersion or absorption, fabrication tolerances, and the practical phase stability of helium ridges."
```
