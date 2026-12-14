```yaml
# ---- receptor and recognition ------------------------------------------------
receptor: "surface-propylsilane derivative of (2-ammonioethyl)(1H,1H,2H,2H-perfluorooctyl)dimethylammonium; closest evaluable member: (2-ammonioethyl)(1H,1H,2H,2H-perfluorooctyl)dimethylammonium (91)"
pose_code: 0
receptor_Ka_pfoa_M_inverse: 2.0e6

# ---- molecular ladder settings (pre-relaxation, implicit-water refinement, DFT check) ----
fmax_eV_per_A_prerelax: 0.05
max_steps_prerelax: 500
fmax_eV_per_A_implicit_water: 0.03
max_steps_implicit_water: 1000
functional_code: 2
basis_code: 3
grid_level: 4

# ---- interaction energy to free energy --------------------------------------
declared_model_discrepancy_eV: 0.10
common_non_electronic_correction_eV: 0.32
common_correction_half_width_eV: 0.05
differential_correction_half_width_eV: 0.03
basis_of_common_correction: "I use delta_G_assoc_standard = E_int_implicit_water + 0.10 + 0.32 eV and Ka = exp(-delta_G_assoc_standard/kBT)/(1 mol/L); Ka = 2.0e6 M^-1 corresponds to E_int_implicit_water = -0.793 eV. The +0.32 eV term estimates the 1 M standard-state and translational, rotational, conformational, and surface-immobilisation free-energy penalties."

# ---- competitive solution conditions (declared by the brief; repeat them) -----
pfoa_concentration_M: 5e-7
pfba_concentration_M: 1e-12
acetate_concentration_M: 1e-12
temperature_K: 298.15

# ---- receptor layer and interface -------------------------------------------
receptor_density_per_nm2: 0.05
effective_bound_charge_e: -1.0
charge_centroid_distance_nm: 0.8
interfacial_capacitance_F_per_m2: 0.05
declared_transduction_relative_half_width: 0.25

# ---- supporting electrolyte --------------------------------------------------
salt_code: 1
concentration_mol_per_L: 1.0e-3
solution_temperature_K: 298.15

# ---- electrode electrostatics (1-D MOS capacitor) ----------------------------
acceptor_density_cm3: 1.0e15
oxide_thickness_nm: 1.5
silicon_thickness_um: 500.0
oxide_relative_permittivity: 3.9
base_gate_voltage_V: 0.20
device_temperature_K: 298.15

# ---- impedance readout -------------------------------------------------------
electrode_area_cm2: 0.01
electrode_spacing_m: 1.0e-3
redox_electron_count: 1.0
blank_exchange_current_density_A_per_cm2: 1.0e-6
barrier_transfer_coefficient: 0.50
cpe_exponent: 1.0
warburg_coefficient_ohm_s_half: 0.0
frequency_min_Hz: 1.0e-3
frequency_max_Hz: 1.0e4
points_per_decade: 20

# ---- predictions (this is what gets scored) ----------------------------------
predicted_pfoa_fractional_site_occupancy: 0.49999999
predicted_blank_fractional_site_occupancy: 2.2e-8
predicted_effective_gate_voltage_shift_V: -0.07372
predicted_surface_potential_change_V: -0.07299
predicted_charge_transfer_resistance_ratio: 4.14
predicted_low_frequency_impedance_increase: 3.06
meets_threshold: yes

# ---- required on every answer -------------------------------------------------
uncertainty: "[0.22, 14.7] on the dimensionless low-frequency impedance increase, from quadrature propagation of the 0.05 eV common and 0.03 eV differential correction half-widths followed by the 25% transduction half-width. The ideal-Randles characteristic frequencies are 1.24 Hz blank and 0.299 Hz target, both inside the specified sweep."
confidence: 64
abstain: no
what_would_change_it: "Measure the apparent PFOA association constant of the surface-tethered receptor in 1.0 mM KCl at 298.15 K."
not_covered: "Nonspecific fouling, oxide pinholes, long-term drift, and the ferri/ferrocyanide contribution to ionic strength are not modelled; zero Warburg impedance assumes a stirred thin-layer cell. Positive R and C values, cpe_exponent = 1, and zero Warburg coefficient give a causal, passive, Kramers-Kronig-consistent ideal Randles response."
```
