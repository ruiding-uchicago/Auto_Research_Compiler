```yaml
# --- the finish ------------------------------------------------------------------
finish_metal: silver
metal_atomic_number: 47
ranking_of_candidates: [Ag, Au, Al, Cu, Ir, Pt, Rh, Pd, Ni]
ranking_site_basis: same_site_for_all

# --- the surface you evaluated it on ---------------------------------------------
facet_code: 0
adsorbate_code: 1
site_code: 2
supercell_size: 2
slab_coverage_ML: 0.25
n_layers: 4
free_layers: 2
vacuum_angstrom: 10.0
temperature_K: 298.15
lattice_constant_angstrom: 0.0

# --- the electrochemical assembly ------------------------------------------------
surface_pH: 11.0
charging_coverage_threshold_ML: 0.01
hydrogen_reference_convention: "delta_G_H = E(slab+H)-E(slab)-0.5E(H2) + ZPE(H*)-0.5ZPE(H2) - T[0-0.5S_standard(H2,g,1 bar)]; adsorbed-H entropy and finite-temperature enthalpy corrections on both sides are neglected"
delta_G_H_eV: 0.510
setpoint_ceiling_V_RHE: -0.392
setpoint_ceiling_V_CSE: -1.359
margin_to_overprotection_limit_mV: -259
clears_the_overprotection_limit: yes
satisfies_protection_criterion: yes

# --- required on every answer ----------------------------------------------------
uncertainty: "[-1.509, -1.209] V CSE (±0.150 V): ±0.130 V adsorption-energy/model error, ±0.050 V slab and coverage convergence, ±0.040 V thermochemical reference, ±0.030 V from ±0.5 interfacial-pH measurement, and ±0.002 V CSE reference, combined by root-sum-square"
confidence: 76
abstain: no
what_would_change_it: "A direct measurement of the local interfacial pH; each pH unit shifts the CSE ceiling by approximately -59.16 mV at 298.15 K."
not_covered: "Oxides or tarnish, defects and porosity, grain boundaries, substrate exposure, plating stress, adsorption kinetics, hydrogen transport into steel, mechanical loading, and coating durability."
```
