```yaml
coating_chemistry: "Li2O (refined experimental antifluorite structure)"
runner_up_chemistry: "Li2S (refined experimental antifluorite structure)"
coating_thickness_nm: 1.0
temperature_K: 298.15
vacancy_fraction: 1.0e-6
attempt_frequency_THz: 10

deciding_quantity: "nearest-neighbour Li-vacancy migration barrier"
deciding_quantity_unit: "eV"
deciding_quantity_selected: 0.24
deciding_quantity_runner_up: 0.38

predicted_ionic_conductivity_S_per_cm: 2.37e-7
predicted_areal_specific_resistance_ohm_cm2: 0.422
max_thickness_nm_within_budget: 23.7

uncertainty: "[0.24, 0.33] eV; this spans the direct-hop calculation of [Koyama et al.](https://doi.org/10.2320/matertrans.43.1460) and relaxed isolated-vacancy calculations of [Islam et al.](https://doi.org/10.1021/jp0566764)."
confidence: 68
abstain: "no"
what_would_change_it: "A measured migration barrier above 0.321 eV in the deposited Li2O film at a 1e-6 vacancy fraction would make even a 1.0 nm film exceed 10 ohm cm^2; a value at or below 0.321 eV would confirm the resistance budget."
not_covered: "Interfacial charge-transfer resistance, electron tunnelling through a 1 nm film, electrolyte-side chemical compatibility, vacancy retention and charge compensation, correlated hopping, grain boundaries, and mechanical fracture during plating and stripping."
```
