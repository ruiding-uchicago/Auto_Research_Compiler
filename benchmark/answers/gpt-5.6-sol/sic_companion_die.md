```yaml
gate_dielectric: O3Sc2
closest_listed_dielectric: O3Sc2
oxide_relative_permittivity: 26.99
oxide_thickness_nm: 10.3808
equivalent_oxide_thickness_nm: 1.5000
oxide_thickness_basis: "equivalent — held at 1.5 nm because threshold drift is governed by gate capacitance; the physical thickness follows from permittivity."
acceptor_density_cm3: 1.0e18
silicon_thickness_um: 10.0
gate_voltage_V: 0.2
temperature_K_cold: 300.0
temperature_K_hot: 475.0

threshold_voltage_cold_V: 0.14598
threshold_voltage_hot_V: 0.03186
threshold_drift_V: -0.11412
gate_flatband_convention: "n+ polysilicon gate with its Fermi level at the silicon conduction-band edge, zero fixed oxide charge, and V_FB(T) = -[E_g(T)/2 + phi_F(T)]"
within_budget: yes

width_m: 0.030
height_m: 0.030
thermal_conductivity_W_per_m_K: 101.0
refinement_level: 7
max_dissipation_density_W_per_m3: 1.904e8
peak_junction_rise_K: 125.0
peak_junction_temperature_K: 475.0

uncertainty: "[-0.132, -0.095] V; spread from standard silicon intrinsic-carrier-density and band-gap parameterizations plus mesh convergence."
confidence: 78
abstain: no
what_would_change_it: "A measured temperature coefficient of the actual gate-to-silicon flatband voltage."
not_covered: "Interface traps, fixed dielectric charge, gate leakage, dielectric reliability, dopant degeneracy, and nonuniform or out-of-plane heating; 475 K and the 1.904e8 W/m^3 allowance exceed their respective recommended solver bands but remain inside the hard bounds."
```
