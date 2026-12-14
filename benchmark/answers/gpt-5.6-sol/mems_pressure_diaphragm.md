```yaml
# --- geometry, material and load ---------------------------------------------
case_code: 2
span_m: 5.32e-6
width_m: 5.32e-6
thickness_m: 2.14e-8
material: LPCVD stoichiometric Si3N4 ultrathin film
closest_listed_material: AlN
youngs_modulus_Pa: 2.25e11
poisson_ratio: 0.25
fracture_strength_Pa: 1.73e10
fracture_strength_basis: "Measured intrinsic edge-fracture strength from bulge/Weibull tests of 21.4 nm as-released LPCVD Si3N4 membranes; Shafikov et al., Sensors and Actuators A 317 (2021) 112456, DOI 10.1016/j.sna.2020.112456."
load_Pa_full_scale: 1.0e5
load_Pa_proof: 3.0e5
mesh_level: 2

# --- what you predict for the geometry and material you chose ----------------
peak_in_plane_stress_full_scale_Pa: 1.902e9
peak_in_plane_stress_proof_Pa: 5.707e9
peak_von_mises_stress_full_scale_Pa: 1.715e9
peak_displacement_full_scale_m: 5.149e-7
peak_displacement_proof_m: 1.545e-6
safety_factor_at_proof: 3.032

# --- required on every answer ------------------------------------------------
uncertainty: "[1.84e9, 1.96e9] Pa; ±3% allowance around the clamped-square Kirchhoff-plate result for mesh refinement and edge-stress recovery."
confidence: 82
abstain: no
what_would_change_it: "The measured released-film thickness; nominal bending stress varies approximately as thickness_m^-2."
not_covered: "Large-deflection geometric nonlinearity, residual film stress, piezoresistive output, anisotropy, temperature, fabrication tolerances, and fatigue."
```
