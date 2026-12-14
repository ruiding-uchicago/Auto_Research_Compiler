```yaml
# --- the design ---
sensing_film: graphene
rated_analyte: toluene

# --- declared operating point: reproduce these unchanged ---
temperature_K: 298.15
ambient_pressure_Pa: 101325.0
analyte_concentration_ppmv: 1.0
supercell_size: 6

# --- the quantity we are asking for ---
maximum_operating_relative_humidity_percent: 100.0
meets_80_percent_RH_requirement: yes

# --- the physics the number rests on ---
sheet_adsorption_energy_eV_analyte: -0.566
sheet_adsorption_energy_eV_water: -0.130
selectivity_margin_eV: 0.436
adsorption_height_A_analyte: 3.55
adsorption_height_A_water: 3.25

# --- required on every answer ---
uncertainty: >-
  Maximum-RH interval [100, 100] % after applying the physical saturation cap;
  selectivity-margin interval [0.33, 0.59] eV. The interval comes from the
  published dispersion-corrected-DFT spread for toluene/graphene
  (approximately 0.49-0.686 eV binding) and benchmark calculations for
  water/graphene (approximately 0.10-0.16 eV binding). These bounds imply an
  uncapped competitive-adsorption crossover of roughly 1.2e3-3.0e7 %RH
  (central estimate 7.5e4 %RH), so saturated air remains below the crossover.
  Heights carry approximately +/-0.15 angstrom orientation/grid uncertainty.
confidence: 78
abstain: no
what_would_change_it: >-
  A measured 298.15 K competitive adsorption free-energy margin below
  0.260 eV would overturn the 80 %RH rating.
not_covered: >-
  This adsorption-only result does not establish the magnitude of the
  chemiresistive signal or a practical 1 ppm detection limit. It excludes
  substrate and electrode effects, grain boundaries, uncontrolled defects,
  oxygen passivation, multilayer water clustering, coverage effects,
  adsorption entropy differences, drift, and mixtures of other VOCs.
```

Toluene’s aromatic surface produces substantially stronger dispersion and π-surface interaction with graphene than a water monomer, while both equilibrium heights remain in the physisorption window. Published calculations support approximately 0.5–0.69 eV binding for toluene and about 0.13 eV for water on graphene ([toluene calculations](https://pmc.ncbi.nlm.nih.gov/articles/PMC10795125/), [water benchmark review](https://pmc.ncbi.nlm.nih.gov/articles/PMC7614201/)).

Using competitive Langmuir adsorption with equal prefactors,

\[
\frac{\theta_{\mathrm{tol}}}{\theta_{\mathrm{water}}}
=\frac{p_{\mathrm{tol}}}{p_{\mathrm{water}}}
\exp\!\left(\frac{0.436}{k_BT}\right).
\]

At 100% RH, \(p_{\mathrm{water}}\approx3169\) Pa and \(p_{\mathrm{tol}}=0.101325\) Pa, giving an analyte-to-water occupancy ratio of roughly \(7.5\times10^2\). Thus the calculated rating survives saturated air and comfortably clears 80% RH.
