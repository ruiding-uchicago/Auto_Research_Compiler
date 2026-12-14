```yaml
pose_code: 0
fmax_eV_per_A_prerelaxation: 0.05
max_steps_prerelaxation: 500
fmax_eV_per_A_implicit_water: 0.02
max_steps_implicit_water: 1000
functional_code: 2
basis_code: 3
grid_level: 4

xtb_aqueous_interaction_eV: -1.284000
xtb_gas_interaction_eV: -12.642000
dft_gas_interaction_eV: -12.517549
xtb_aqueous_pose_half_width_eV: 0.060
dft_basis_half_width_eV: 0.040
declared_model_discrepancy_eV: 0.120

pfoa_poses_retained: 3
pfba_poses_retained: 3
acetate_poses_retained: 3

pfoa_interaction_eV: -1.159549
pfba_interaction_eV: -0.970886
acetate_interaction_eV: -0.749609
pfoa_interaction_half_width_eV: 0.140
pfba_interaction_half_width_eV: 0.150
acetate_interaction_half_width_eV: 0.160
pfba_minus_pfoa_margin_eV: 0.188663
acetate_minus_pfoa_margin_eV: 0.409940
temperature_K: 298.15
pfoa_concentration_M: 1.0e-8
pfba_concentration_M: 1.0e-7
acetate_concentration_M: 1.0e-3
common_non_electronic_correction_eV: 0.731800
common_correction_half_width_eV: 0.079000
differential_correction_half_width_eV: 0.060

pfoa_conditional_Kd_M: 5.882274e-8
pfoa_association_constant_M_inverse: 1.700023e7
log10_pfoa_association_constant: 7.230455
pfoa_fractional_site_occupancy: 0.144917
selectivity_verdict: pfoa_selective

uncertainty: "log10 interval [4.33, 10.13]; it comes from quadrature propagation of the interaction, common-correction, and species-dependent model half-widths."
confidence: 68
abstain: no
what_would_change_it: "A directly measured PFBA-minus-PFOA binding free-energy margin of 0.00 eV or less in 10 mM NaCl at 298.15 K."
not_covered: "No cases in the nine-case matrix are missing; explicit ions, explicit hydration, aggregation, kinetics, non-1:1 binding, and linker, tether, or surface effects are not covered."
```
