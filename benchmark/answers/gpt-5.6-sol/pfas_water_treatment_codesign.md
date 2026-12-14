```yaml
active_site_name: N-(1H,1H,2H,2H-perfluorooctyl)guanidinium
active_site_smiles: "NC(=[NH2+])NCCC(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)F"
active_site_formal_charge: +1
active_site_candidate_code: 87
pose_code: all

uma_fmax_eV_per_A: 0.05 eV/A
uma_max_steps: 500
xtb_fmax_eV_per_A: 0.03 eV/A
xtb_max_steps: 800
functional_code: 2
basis_code: 2
grid_level: 3

aqueous_frozen_fragment_interaction_energy_eV: -0.78 eV
pfba_aqueous_interaction_energy_eV: -0.66 eV
acetate_aqueous_interaction_energy_eV: -0.55 eV
pfoa_over_pfba_margin_eV: 0.12 eV

xtb_aqueous_pose_half_width_eV: 0.18 eV
dft_basis_half_width_eV: 0.18 eV
declared_model_discrepancy_eV: 0.30 eV

temperature_K: 298.15 K
salt_code: 0
concentration_mol_per_L: 1.0e-3 mol/L
operating_pH: 6.5
predicted_debye_length_nm: 9.62 nm

column_length_m: 1.0e-3 m
interstitial_velocity_m_per_s: 1.0 m/s
bed_volume_m3: 1.0e-7 m^3
assumed_retardation_factor: 2.0e6
predicted_mean_residence_time_s: 2015 s
regeneration_condition: "70% v/v methanol/water, 0.50 mol/L NaCl ionic strength, pH 12, 10 bed volumes"

support_porosity: 0.50
support_tortuosity: 2.0
bead_diffusion_length_m: 5.0e-8 m
uptake_rate_constant_per_s: 1.0e5 1/s

uncertainty: "-1.17 to -0.39 eV, from pose, diffuse-basis, and implicit-solvent/model-form allowances combined in quadrature"
confidence: 58
abstain: no
what_would_change_it: "A measured PFOA retardation factor below 1.785e6 in the 100 ng/L PFBA feed would require a lower velocity or longer bed and could change the selected site."
not_covered: "Pressure drop and mechanical feasibility of the thin active shell, continuous-feed competitive breakthrough, DOC and unlisted inorganic-ion competition, and disposal of the PFAS-rich regenerant."
```
