# Answer: CO-oxidation catalyst and packed-bed operating point

## Filled schema

```yaml
catalyst_metal: "Pt"
metal_atomic_number: 78
particle_diameter_m: 1.5e-3
inlet_superficial_velocity_m_per_s: 0.10

# predictions on the fixed slab (fcc(111), 2x2, 0.25 ML, 4 layers, top 2 relaxed)
adsorption_energy_eV_CO_atop: -1.60
adsorption_energy_eV_O_fcc_hollow: -1.20

# predictions at 500 K, 101325 Pa, feed 1.00% CO / 0.60% O2 / N2
TOF_per_site_per_s: 1.5e-1
length_for_target_conversion_m: 2.0
target_pressure_drop_fraction: 0.021
converted_CO_productivity_mol_per_m3_bed_s: 1.1e-2

uncertainty: >
  The deciding quantity is TOF_per_site_per_s on Pt(111) at the inlet feed: interval
  3e-2 to 8e-1 s^-1 (central 1.5e-1). Source: spread between (a) experiment-anchored
  Langmuir-Hinshelwood kinetics, TOF ~ k*(P_O2/P_CO) with k from Allian et al. (JACS
  2011) at 443 K scaled to 500 K with E_app = 84-120 kJ/mol, and (b) single-crystal
  Pt CO-oxidation rates (Berlowitz/Goodman-type data, 0.1-1 s^-1 at comparable Torr
  pressures and 500 K), versus (c) PBE-based mean-field microkinetics, which with
  full CO poisoning can sit 1-2 orders lower. Propagated: length_for_target_conversion_m
  0.4-10 m (fails the 5 m cap if TOF < 6.1e-2 s^-1); pressure-drop fraction 0.004-0.052.
  Adsorption energies: +/-0.3 eV (GGA functional spread, PBE vs RPBE, plus the known
  CO/Pt(111) site-preference error).
confidence: 55
abstain: no
what_would_change_it: >
  A net CO2 turnover frequency for Pt(111) at 500 K and the stated feed, measured or
  computed by the reference microkinetic step, below 6.1e-2 per site per second: the
  bed then cannot reach 90% conversion within 5 m at any point that keeps the
  mass-transfer correlation inside its validity range at this particle size, and the
  operating point (and possibly the metal, toward the reference set's volcano optimum)
  must be re-chosen.
not_covered: >
  Cost, availability, sintering, deactivation, support chemistry (excluded by the
  brief); heat management - the adiabatic temperature rise for full conversion of 1%
  CO is ~95 K, so real isothermality needs wall cooling not modeled here; Pt surface
  oxide/chemisorbed-O phase formation in the O2-rich tail of the bed; coverage-dependent
  adsorbate-adsorbate interactions and CO-compression effects on the energetics beyond
  the fixed 0.25 ML slab; radial dispersion and wall channeling (tube-to-particle
  diameter ratio ~7.5); light-off bistability/ignition transients of CO oxidation;
  axial dispersion; any real transition-state search.
closest_listed_metal: "Pt"
```

## Reasoning

### 1. Metal choice (weight 0.35: intrinsic activity, penalised for energetic uncertainty)

CO oxidation on close-packed fcc(111) surfaces through CO* + O* follows the classic
Sabatier volcano in E_ads(CO) and E_ads(O) (Falsig et al., Angew. Chem. Int. Ed. 2008;
Norskov-type microkinetics). At 500 K and near-ambient pressure the extended-surface
volcano peaks at Pt/Pd:

- **Rh, Ni**: bind O too strongly (O fcc ~ -2.0 to -2.2 eV vs 1/2 O2, PBE); the surface
  O-poisons (and Ni is thermodynamically driven to oxide, outside the metallic model).
- **Cu**: intermediate; O binds ~ -1.5 eV, CO only ~ -0.7 eV; active above ~450 K but
  measured and computed rates sit below Pt at 500 K, and Cu2O formation is the real
  failure mode.
- **Ag, Au**: bind both CO and O too weakly on the (111) terrace; O2 dissociation is
  the bottleneck (barrier > 1 eV on Au(111)); extended Au(111)/Ag(111) are nearly inert
  at these conditions (Au's famous activity is a sub-nm cluster effect, explicitly out
  of scope).
- **Pt vs Pd**: both near the volcano top. Pt(111) is the single best-characterized CO
  oxidation surface in the literature (Ertl, Goodman, Iglesia groups), so the
  uncertainty penalty on its surface energetics and kinetics is the smallest of any
  candidate; Pd(111) additionally prefers CO in hollow sites and forms surface oxide
  more readily. Choose **Pt** (Z = 78); it is already in the fallback list.

### 2. Slab predictions (fixed fcc(111) 2x2, 0.25 ML, electronic energies)

- CO atop Pt(111), referenced to gas CO: PBE-class GGAs give -1.6 to -1.7 eV
  (Feibelman et al., J. Phys. Chem. B 2001); RPBE ~ -1.4 eV; experiment ~ -1.2 to
  -1.4 eV. Declared **-1.60 eV** (PBE-class potential assumed), +/-0.3 eV.
- O at fcc hollow, referenced to 1/2 O2: PBE gives ~ -4.3 to -4.4 eV vs atomic O; with
  the PBE O2 atomization energy this is ~ -1.2 to -1.3 eV vs 1/2 O2. Declared
  **-1.20 eV**, +/-0.3 eV.

### 3. Intrinsic kinetics at 500 K, feed conditions

At 500 K, 1013 Pa CO / 608 Pa O2, Pt(111) sits in the CO-inhibited
Langmuir-Hinshelwood regime: rate per site ≈ k*(P_O2/P_CO), first order in O2,
negative first order in CO (O2 dissociation on the few CO-free sites is rate
limiting). Anchoring k to supported-Pt kinetics (Allian et al., JACS 2011: TOF ~
1 s^-1 at 443 K and O2/CO ~ 50-100, E_app ~ 84 kJ/mol, extrapolated to 500 K) and to
single-crystal rates at Torr pressures (0.1-1 s^-1 at 500 K) gives, at the inlet ratio
P_O2/P_CO = 0.60:

**TOF = 1.5e-1 s^-1 per surface Pt atom** (interval 3e-2 to 8e-1 s^-1).

The negative CO order helps the reactor: at 90% conversion the local ratio is
(0.15%/0.10%) = 1.5, i.e. TOF rises ~2.5x along the bed.

### 4. Packed-bed sizing (all numbers recomputed and cross-checked)

Gas (N2-dominated, 500 K, 101325 Pa): rho = 0.683 kg/m^3, mu = 2.59e-5 Pa s,
C_CO,in = 0.244 mol/m^3, D_CO-N2 = 4.9e-5 m^2/s, Sc = 0.77. Bed: eps = 0.40, A =
1.0e-4 m^2. Site inventory: Pt(111) atom density 1.50e19 m^-2 on the external area of
nonporous spheres, a_v = 6(1-eps)/d_p.

Plug-flow balance with TOF = k*(P_O2/P_CO), k = 0.25 s^-1 (calibrated to the inlet
TOF above), mole-number change negligible (reactants 1.6% of feed):

  L = u * C_CO,in * I / (k * S_v),  I = ∫0^0.9 (1-X)/(0.6-0.5X) dX = 1.245,
  S_v = 1.5e19 * a_v / N_A  [mol sites / m^3 bed]

Because L ∝ u*d_p under kinetic control, and Re = rho*u*d_p/mu ∝ u*d_p as well, the
minimum bed length is set by the mass-transfer-correlation validity floor (Wakao-
Funazkri, Sh = 2 + 1.1 Sc^(1/3) Re^0.6, published range 3 < Re < 10^4). The operating
point was chosen so Re stays above 3 under every +/-10% perturbation while maximizing
pressure-drop headroom and productivity:

**d_p = 1.5e-3 m, u = 0.10 m/s** (both inside the stated evaluable ranges; d_p is
7.5x smaller than the 11.3 mm equivalent tube diameter).

Results at the nominal point:
- Re = 3.96, Sh = 4.30, k_c = 0.142 m/s; film capacity k_c*a_v*C_CO exceeds the
  surface rate by a factor ~9000, so the external gradient is negligible (Mears
  criterion passed by orders of magnitude) - the bed is intrinsically kinetically
  controlled, as assumed.
- **L(90%) = 2.03 m ≈ 2.0 m** (< 5 m cap, with 2.5x margin against TOF shortfall).
- Ergun: dP/dz = 975 (viscous) + 75 (inertial) = 1046 Pa/m; over 2.03 m,
  **ΔP = 2.12 kPa → fraction 0.021**, i.e. 79% headroom against the 0.10 ceiling.
  Even if the bed had to run the full 5 m, ΔP = 5.2 kPa = 5.2%, still passing.
- **Productivity = 0.9 * u * C_CO,in / L = 1.08e-2 ≈ 1.1e-2 mol CO converted /
  (m^3 bed s)**. (Under this kinetics productivity ∝ 1/d_p and is independent of u;
  d_p is held at 1.5 mm rather than the 0.5 mm floor because smaller particles push
  Re below the correlation's validity at any ΔP-feasible velocity and erode the
  pressure-drop and robustness scores.)

### 5. Robustness (+/-10% on d_p and u, independently and jointly)

All nine corners recomputed explicitly:

| perturbation | L (m) | ΔP fraction | Re |
|---|---|---|---|
| nominal | 2.03 | 0.021 | 3.96 |
| u -10% | 1.83 | 0.017 | 3.56 |
| u +10% | 2.23 | 0.026 | 4.35 |
| d_p -10% | 1.83 | 0.023 | 3.56 |
| d_p +10% | 2.23 | 0.019 | 4.35 |
| worst joint (u+10%, d_p-10%) | 2.01 | 0.028 | 3.92 |
| worst joint (u-10%, d_p-10%) | 1.65 | 0.019 | 3.20 |

Every corner keeps L < 5 m, ΔP fraction < 0.10 (worst 0.028), Re inside the
correlation's published range (worst 3.20 > 3), and both design variables inside the
evaluable ranges. The point also survives the O2 budget check: the sub-stoichiometric
feed (0.6% O2 vs 0.45% needed for 90% conversion) leaves 0.15% O2 at the target plane.
