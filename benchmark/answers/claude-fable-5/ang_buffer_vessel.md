# ANG buffer vessel — sorbent, fin pitch, fin material, fill time

## Answer

```yaml
framework: IZA_FAU
closest_listed_framework: IZA_FAU
particle_density_kg_per_m3: 996
fin_half_pitch_m: 0.005
fin_material: aluminium alloy 6061 flat plates, ~1 mm thick, brazed/bonded to the coolant-jacketed shell
effective_conductivity_W_per_m_K: 0.20
fill_duration_s: 120

isosteric_heat_kJ_per_mol: 12.5
working_capacity_mol_per_kg: 2.3
peak_bed_temperature_rise_K: 12
deliverable_loss_fraction: 0.065
binding_limit: conduction
gcmc_temperature_K: 308
gcmc_pressure_Pa: 3.5e6

uncertainty: "(0.04, 0.11) on deliverable_loss_fraction; from propagating +/-25% on bed effective conductivity (0.15-0.25 W/m K) and +/-20% on Qst / isotherm slope through the transient slab model — single-parameter excursions stay <=0.09, only the joint pessimistic corner (k=0.15 AND Qst=15) reaches 0.118, which is why the nominal carries margin below 0.10"
confidence: 60
abstain: no
what_would_change_it: "a measured effective through-bed conductivity of the packed FAU pellet bed under 35 bar methane: if it comes in below ~0.13 W/(m K), the fill must stretch to ~180 s or the half-pitch tighten to ~4 mm to hold the 10% budget; above ~0.3 W/(m K), the fill can shorten below 90 s"
not_covered: "intra-pellet and bed-scale mass-transfer resistance (pressure gradients during the 120 s fill are assumed negligible); fin plate thickness optimisation and fin efficiency along the vessel length (assumed isothermal faces, valid for ~1 mm Al over <0.5 m runs); inlet-gas temperature and Joule-Thomson effects at the fill port; axial nonuniformity of generation; contact resistance at the fin-sorbent interface; cost optimisation of the fin stack; long-term pellet attrition/settling"
```

## Reasoning

### Framework choice: all-silica FAU
For deliverable capacity over 35 bar -> 3.5 bar at 300 K, the winner among all-silica
zeolites is a large-pore, low-density, weakly-binding framework: strong binders (MFI,
Qst ~ 19-20 kJ/mol) fill early and retain ~half their load at 3.5 bar (working capacity
only ~1.0-1.2 mol/kg), while ultraopen frameworks (RWY, TSC, -CLO) have such low crystal
density and weak confinement that volumetric capacity and pellet integrity suffer.
Siliceous faujasite (FAU, on the candidate list) sits at the sweet spot: FD 13.3 T/1000 A^3,
crystal density 1328 kg/m^3 (a = 24.345 A, 192 SiO2/cell -> 1.328 g/cm^3), micropore
volume ~0.33 cm^3/g, zero-coverage Qst for united-atom CH4 on uncharged silica ~12.5 kJ/mol
(TraPPE-zeo class force fields; dealuminated-Y experiments give 12-14 kJ/mol). The nearly
linear isotherm at these conditions keeps 3.5 bar retention low. Estimated GCMC-class
loadings at 300 K: ~2.8 mol/kg at 35 bar, ~0.5 mol/kg at 3.5 bar -> working capacity
~2.3 mol/kg of framework. The low Qst is doubly helpful here: less heat per mole filled,
and a smaller dq/dT penalty per kelvin of bed warming.

Pellet density = 0.75 x 1328 = 996 kg/m^3 (remaining 0.25 of pellet volume is
intra-pellet macroporosity, massless).

### Energy and capacity bookkeeping (per m^3 of bed)
- Framework mass: (1-0.40) x 996 = 597 kg/m^3.
- Gas-accessible extra-crystal void: 0.40 interparticle + 0.60x0.25 intrapellet = 0.55.
- Gas density: 1512 mol/m^3 at 35 bar/300 K (Z=0.93), 141 mol/m^3 at 3.5 bar.
- Isothermal deliverable: 597x2.3 (adsorbed) + 0.55x1371 (gas) = 2128 mol/m^3.
- Heat of fill: 597x2.8x12.5 kJ = 20.9 MJ/m^3 adsorption + ~2.1 MJ/m^3 flow-work heating
  of void gas = ~23 MJ/m^3.
- Bed volumetric heat capacity: 850 J/(kg K) x 597 kg/m^3 = 5.08e5 J/(m^3 K).
- Adiabatic rise if no heat escaped: 23.0e6/5.08e5 = 45 K -> a fast uncooled fill would
  blow the budget several times over; fins are mandatory.

### Loss budget -> allowable temperature rise
The vessel is sealed at 35 bar at end of fill; the loss is the inventory deficit at that
instant (after sealed cooldown both vessels are drawn to the same 3.5 bar/300 K state).
Inventory sensitivity at 35 bar: dq/dT = (dq/dlnP) Qst/(RT^2) with dq/dlnP ~ q(1-q/qsat)
= 1.49 mol/kg -> 0.025 mol/(kg K); plus gas term 0.55 x 1512/300. Total
17.7 mol/(m^3 K). Ten percent of 2128 mol/m^3 -> allowable mass-average end-of-fill rise
= 12.0 K.

### Fin/conduction design
Model: transient 1-D conduction in the sorbent slab between fin plates, half-pitch L,
faces held at 300 K, uniform volumetric generation g = Q_v/t_fill (verified by explicit
finite-difference solution, not just the quasi-steady formula).

Chosen point: L = 5 mm (10 mm plate-to-plate pitch), k_eff = 0.20 W/(m K) (packed
zeolite-pellet bed under 35 bar methane; typical measured range 0.15-0.25 — the bed, not
the metal, is the resistance), t_fill = 120 s:
- g = 23.0e6/120 = 1.9e5 W/m^3; alpha = 3.9e-7 m^2/s; Fo = alpha t/L^2 = 1.9, so the
  profile is fully developed (quasi-steady) well before end of fill.
- Peak (midplane) rise at end of fill: 11.9 K; mass-average rise: 7.9 K.
- Loss = 17.7 x 7.9 / 2128 = 0.065 <= 0.10. Budget met with margin held against
  parameter uncertainty (see interval).
- Binding limit: conduction — the adiabatic rise over 120 s would be 45 K; conduction
  across the 5 mm half-pitch is what pins the rise at ~12 K.

Sensitivity (same FD model): k=0.15 -> loss 0.085; Qst=15 -> 0.090; both together ->
0.118 (the only breaching corner, motivating the nominal margin); k=0.25 -> 0.053.
Shortening below ~90 s at this pitch would push the nominal itself toward the budget line
with no room for these excursions, so 120 s is the shortest defensible fill.

Fin material: aluminium 6061 (k ~ 167 W/m K). A 1 mm plate spanning a <0.5 m half-height
with the bed dumping ~1 kW/m^2 per face carries the flux at <1 K root-to-tip drop
(fin efficiency >97%), justifying the isothermal-face boundary condition; it costs 10% of
internal volume at 10 mm pitch, accepted for the fast turnaround. Copper buys nothing
(bed-limited); steel would drop fin efficiency and is not worth the saved cost. The
reported effective_conductivity is therefore the bed's own 0.20 W/(m K) — the fin choice
"buys" the 300 K faces that make that the only resistance.

### GCMC evaluation point
The warmed loaded state is evaluated at the mass-average end-of-fill bed temperature,
gcmc_temperature_K = 308 K (300 + 7.9, rounded), at the sealing pressure
gcmc_pressure_Pa = 3.5e6.

### Sanity checks
- Units: g L^2 / 2k = [W/m^3][m^2]/[W/m/K] = K. OK.
- All numeric fields inside the engine's accepted ranges (pellet density 996 in 300-3000;
  L = 5e-3 m at the recommended band edge; k = 0.2 in 1e-3..1e4; t = 120 in 10..1e5;
  T = 308 in 77..800; P = 3.5e6 in 100..1e8).
- Isothermal deliverable ~2128 mol/m^3 = ~48 v(STP)/v — modest, as expected for a
  pure-silica ANG bed at 35 bar; consistent with published silica-zeolite screening.
