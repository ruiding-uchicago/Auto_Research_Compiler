```yaml
framework: MFI
closest_listed_framework: MFI
particle_density_kg_per_m3: 1378.5
fin_half_pitch_m: 0.004
fin_material: bonded 6061-T6 aluminum plate fins
effective_conductivity_W_per_m_K: 1.0
fill_duration_s: 10

isosteric_heat_kJ_per_mol: 20.5
working_capacity_mol_per_kg: 1.09
peak_bed_temperature_rise_K: 14.8
deliverable_loss_fraction: 0.090
binding_limit: conduction
gcmc_temperature_K: 314.8
gcmc_pressure_Pa: 3500000

uncertainty:
  deliverable_loss_fraction: [0.070, 0.100]
  basis: spread from the MFI isotherm fit, adsorption-heat data, and installed-conductivity tolerance
confidence: 72
abstain: no
what_would_change_it: a measured installed transverse conductivity below the specified effective conductivity would require closer fins or a longer fill
not_covered: pressure drop, adsorption kinetics, fin thickness and displaced volume, vessel mechanics, impurities, and cyclic degradation
```
