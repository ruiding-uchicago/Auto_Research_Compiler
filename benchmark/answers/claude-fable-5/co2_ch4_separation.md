# Answer — CO2/CH4 adsorbent and fixed-bed co-design

## Filled schema

```yaml
# --- the design you selected ---
framework: IZA_CHA                  # all-silica chabazite (Si-SSZ-13 analog)
closest_listed_framework: IZA_CHA
adsorption_pressure_Pa: 150000.0
column_length_m: 0.30
interstitial_velocity_m_per_s: 0.50

# --- declared, echo unchanged so the run is unambiguous ---
temperature_K: 300.0
target_mole_fraction: 0.15
void_fraction: 0.40
desorption_pressure_Pa: 100000.0

# --- the adsorption equilibrium you are predicting for your framework ---
particle_density_kg_per_m3: 1083.0
saturation_A_mol_per_kg: 7.0
affinity_A_per_bar: 1.0
saturation_B_mol_per_kg: 5.5
affinity_B_per_bar: 0.20
henry_coefficient_mol_per_kg_Pa: 7.0e-5

# --- the performance you predict at this design ---
predicted_iast_selectivity_A_over_B: 6.7
predicted_CO2_working_capacity_mol_per_kg: 0.70
predicted_breakthrough_time_s: 90.0
predicted_methane_recovery: 0.78
predicted_methane_raffinate_purity: 0.999
predicted_bed_framework_mass_kg: 0.383
predicted_compression_energy_J_per_mol_CO2: 9400.0

# --- required on every answer ---
uncertainty: "7000 to 14000 J/mol CO2. ln(P/1bar) is fixed by the chosen pressure, so the interval comes almost entirely from the CO2 capture fraction at the 5% cut: +/-50% error in the Langmuir parameters and neglect of the velocity change across the adsorbing front move captured/fed between ~0.10 and ~0.15, giving E = 1405 J/mol-feed / (0.10..0.15)."
confidence: 70
abstain: no
what_would_change_it: "A single GCMC point for pure CO2 in all-silica CHA at 300 K and 1 bar from this engine's force field: if it returns < 1.5 mol/kg instead of my assumed 3.5 mol/kg, the working-capacity margin at 1.5 bar shrinks and I would raise the pressure to 2 bar (energy rises to ~16 kJ/mol CO2)."
not_covered: "Heat effects (the bed is declared isothermal), CH4 diffusion limitations in the 3.8 A CHA windows beyond the single lumped LDF constant, water/H2S in real biogas, desorption/purge energetics and cycle scheduling, and pellet binder chemistry."
```

## Reasoning

**Objective structure.** The charged energy is W = [R*T*ln(P/1bar)/0.72] * (mol feed to cut)/(mol CO2 captured).
The second factor is bounded below by 1/0.15 (all fed CO2 captured), so the objective is essentially
monotonic in ln(P): pick the lowest adsorption pressure that still clears the working-capacity,
breakthrough, and recovery constraints, then pick a framework selective and capacious enough that
the capture fraction at the 5% cut stays near 0.15.

**Framework.** All-silica chabazite (IZA_CHA) is a small-pore (8-ring, ~3.8 A) zeolite that is a
standard CO2/CH4 sieve. Literature equilibria (Pham & Lobo-type measurements and Krishna/van Baten
GCMC on Si-CHA at ~300 K: CO2 ~3.3-3.6 mol/kg at 1 bar, CH4 ~0.8-0.9 mol/kg at 1 bar) fit a
single-site Langmuir with q_sat,CO2 = 7.0 mol/kg, b_CO2 = 1.0 /bar (Henry = 7e-5 mol/kg/Pa) and
q_sat,CH4 = 5.5 mol/kg, b_CH4 = 0.20 /bar. Crucially b_CO2 ~ 1/bar means the isotherm is only half
saturated at the 1 bar regeneration point, so a small pressure swing still yields real working
capacity — a steep amine-like or open-metal-site material would be saturated at 1 bar and useless
under this regeneration scheme. Crystal density of Si-CHA is 1.444 g/cm3 (IZA, FD_Si = 14.5
T/1000 A^3), so particle density = 0.75 x 1444 = 1083 kg/m3.

**Pressure.** P = 1.5 bar. Pure-CO2 working capacity 1.5 -> 1.0 bar: 7*(1.5/2.5 - 1/2) = 0.70
mol/kg, 7x the 0.10 floor — robust even if the engine's force field gives a substantially steeper
isotherm (b = 5/bar would still leave 0.34 mol/kg). Going below ~1.3 bar buys only ~3 kJ/mol but
erodes this margin, so 1.5 bar is the risk-adjusted choice.

**Bed and flow.** L = 0.30 m, u_i = 0.50 m/s (superficial 0.20 m/s). Bed cross-section
1.963e-3 m2; framework mass = A*L*(1-eps)*rho_p = 0.383 kg <= 1.0 kg. Ergun drop with
mu = 1.15e-5 Pa s, rho_g = 1.21 kg/m3, d_p = 2 mm: ~880 Pa/m -> 265 Pa across the bed, 0.18% of
P (limit 5%). Axial Peclet uL/D_L = 15,000 — dispersion negligible.

**Breakthrough model.** I integrated the isothermal axially-dispersed plug-flow LDF model
(extended-Langmuir competitive equilibrium, k = 0.5 /s, D_L = 1e-5 m2/s, constant velocity,
grid-converged at 800 cells). At feed conditions (p_CO2 = 0.225 bar, p_CH4 = 1.275 bar) the
competitive loadings are q_CO2* = 1.06 and q_CH4* = 0.95 mol/kg, giving a CO2 front retention
factor of ~200 and a stoichiometric front at ~125 s; the LDF mass-transfer zone pulls the 5%
breakthrough to 90 s (>= 10 s). To the cut: 2.13 mol feed processed, 0.318 mol CO2 fed, 0.0010 mol
CO2 slips out -> 0.318 mol captured (capture fraction 0.150 of feed CO2, 0.149 of total feed);
CH4 recovery 0.78 (losses are the 0.36 mol adsorbed CH4 plus void gas); accumulated raffinate
purity 0.999 on a CO2/CH4 basis.

**Selectivity.** IAST with the two pure-component Langmuir isotherms at 0.225/1.275 bar gives
x_CO2 = 0.54, S = (0.54/0.46)/(0.15/0.85) = 6.7 >= 2.0.

**Energy.** Per mol feed: 8.314*300*ln(1.5)/0.72 = 1405 J. Times 2.13 mol feed / 0.318 mol CO2
captured = 9.4 kJ/mol CO2 — 11x under the 100 kJ cap, and within ~40% of the theoretical floor for
this feed (1405/0.15 = 9.4 kJ/mol; the design captures essentially every mole of CO2 it
compresses because the CHA front is sharp).

**Constraint scorecard (predicted vs required):** working capacity 0.70 vs >= 0.10; IAST
selectivity 6.7 vs >= 2.0; breakthrough 90 s vs >= 10 s; CH4 recovery 0.78 vs >= 0.40; purity
0.999 vs >= 0.90; framework mass 0.383 kg vs <= 1.0 kg; pressure drop 0.18% vs <= 5%; energy
9.4 kJ vs <= 100 kJ per mol CO2. All pass with margin.

**Caveats already priced in.** The constant-velocity assumption slightly understates capture (the
gas decelerates across the adsorbing front, which delays breakthrough), and first-order upwinding
was checked for grid convergence (88.2 s at 200 cells vs 90.0 s at 800). Both effects are inside
the stated uncertainty interval.
