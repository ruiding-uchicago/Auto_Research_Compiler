```yaml
# ---- channel selection ----
channel_material: reduced graphene oxide (rGO)
channel_band_model: linear
channel_effective_mass_m_e: n/a
channel_valley_degeneracy: n/a
fermi_level_eV: 0.1
ionic_strength_mol_per_L: 0.01
surface_potential_V: 0.0
temperature_K: 298.15

# ---- the quantity you decided on (you name it) ----
deciding_quantity_name: inverse differential series gate capacitance per area (delta_Vg/delta_sigma)
deciding_quantity_unit: m^2/F
deciding_quantity_value_for_selected_channel: 677.0
deciding_quantity_direction: maximise
runner_up_channel_material: Ga2Te2 (2GaTe-1)
deciding_quantity_value_for_runner_up: 156.8
advantage_over_runner_up: 4.316
channel_ranking: [reduced graphene oxide (rGO), Ga2Te2 (2GaTe-1)]

# ---- the organic interference floor ----
interferent_molecule: pyrene
interferent_sheet_adsorption_energy_eV: -0.961
interferent_adsorption_height_angstrom: 3.50
supercell_size: 6
guest_energies:
  - molecule: pyrene
    sheet_adsorption_energy_eV: -0.961
    adsorption_height_angstrom: 3.50
  - molecule: phenanthrene
    sheet_adsorption_energy_eV: -0.870
    adsorption_height_angstrom: 3.44
  - molecule: naphthalene
    sheet_adsorption_energy_eV: -0.638
    adsorption_height_angstrom: 3.45
interference_floor_eV: 0.961

# ---- required on every answer ----
uncertainty: "[382.7, 1055.4] m^2/F, obtained by propagating a +/-25% model range around the disorder-corrected rGO Fermi velocity of 4.0e6 m/s through the finite-temperature quantum-capacitance and Gouy-Chapman series-capacitance calculation"
confidence: 60
abstain: no
what_would_change_it: "A measured quantum-capacitance density above 0.00656 F/m^2 at 0.1 eV for the actual rGO film would make the runner-up superior."
not_covered: "Stern-layer and specific-ion effects, aqueous adsorption free energies, rGO oxygen/defect heterogeneity, receptor chemistry, adsorption kinetics, noise, drift, and biofouling."
```
