# SiC companion die — sense-MOSFET threshold drift and package dissipation allowance

## Filled schema

```yaml
# --- device design: names/units are the MOS-capacitor electrostatics parameters ---
gate_dielectric: O3Sc2 [Sc2O3]
closest_listed_dielectric: O3Sc2 [Sc2O3]
oxide_relative_permittivity: 26.99
oxide_thickness_nm: 3.0
equivalent_oxide_thickness_nm: 0.433
oxide_thickness_basis: physical — the solver is fed the physical layer and its permittivity, and gate-tunneling leakage scales with physical thickness, so I fixed the physical thickness at the explored 3.0 nm floor and let EOT fall out as the derived 0.433 nm.
acceptor_density_cm3: 1.0e18
silicon_thickness_um: 5.0
gate_voltage_V: 0.5
temperature_K_cold: 300.0
temperature_K_hot: 475.0

# --- the deciding quantity ---
threshold_voltage_cold_V: 0.543
threshold_voltage_hot_V: 0.455
threshold_drift_V: -0.088
gate_flatband_convention: metal gate with temperature-independent work function 4.61 eV (near-midgap TiN), Si electron affinity 4.05 eV, zero fixed oxide and interface charge; V_T = phi_MS(T) + 2*phi_F(T) + sqrt(4*eps_Si*q*N_A*phi_F(T))/C_ox, with phi_MS carrying the semiconductor's Eg(T)/2 + phi_F(T) temperature dependence. NOT the ideal phi_MS = 0 convention — that convention doubles the drift (see uncertainty).
within_budget: yes

# --- package / thermal leg ---
width_m: 0.030
height_m: 0.030
thermal_conductivity_W_per_m_K: 101.0
refinement_level: 5
max_dissipation_density_W_per_m3: 3.4e8
peak_junction_rise_K: 223.0
peak_junction_temperature_K: 573.0
# --- required on every answer ---
uncertainty: threshold_drift_V = -0.088 V with interval [-0.10, -0.075] V within the stated fixed-work-function convention; spread comes from swapping the intrinsic-carrier model (Nc,Nv + Varshni vs. the empirical n_i = 5.29e19 (T/300)^2.54 exp(-6726/T) fit, which gives -0.091 V) and +/-20% on N_A. The dominant risk is conventional, not parametric — if the harness computes V_T with the ideal phi_MS = 0 convention the same design returns -0.218 V and busts the budget; the sign is robust (negative) in every convention.
confidence: 60
abstain: no
what_would_change_it: a measurement (or harness disclosure) of the flatband/work-function convention actually applied — specifically dV_FB/dT of the intended gate stack; if the effective gate work function tracks the Si bands (phi_MS held at 0 vs. temperature) rather than staying fixed, the -Eg(T)/2q cancellation disappears, drift goes to -0.218 V, and the dissipation allowance collapses to zero at any junction above about 430 K.
not_covered: (1) gate leakage/tunneling and dielectric reliability at 0.433 nm EOT — outside an equilibrium electrostatics solve, defended only qualitatively by the 3.0 nm physical thickness and Sc2O3's ~2 eV conduction-band offset; (2) fixed oxide charge, interface traps, and their own temperature drift (taken as zero); (3) mobility/on-resistance drift of the sense FET and the amplifier's intrinsic offset share of the 150 mV; (4) the reported allowance puts the peak junction at 573 K, above the electrostatics solver's 450 K recommended band (inside the 700 K hard bound) and above the declared 475 K envelope — if the 475 K worst case is additionally enforced as a junction ceiling, the allowance drops to 1.90e8 W/m^3 (rise 125 K); (5) max_dissipation_density_W_per_m3 = 3.4e8 exceeds the heat solver's recommended 1e8 band (inside the 1e9 hard bound); (6) vertical (through-substrate) heat flow and the SiC module's own heat injection into the shared substrate — the solve is purely lateral with all four edges pinned at 350 K, per the declaration.
```

## Reasoning

### 1. Where the drift comes from, and which knobs shrink it

For an NMOS (p-body) sense FET,
V_T(T) = phi_MS(T) + 2 phi_F(T) + sqrt(4 eps_Si q N_A phi_F(T)) / C_ox,
phi_F = (kT/q) ln(N_A / n_i(T)).

With a fixed-work-function gate, phi_MS = phi_M − chi − Eg(T)/2q − phi_F(T), so the T-dependent part of V_T is
[ −Eg(T)/2q + phi_F(T) ] + Q_dep(T)/C_ox.
The bandgap term (+25 mV of cancellation over 300→475 K, Varshni) partially offsets the phi_F walk. Three levers, all pushed the same direction:

- **High N_A**: phi_F sits closer to the (half-gap) reference, so d(phi_F)/dT is smallest at the highest nondegenerate doping. Drift at N_A = 1e17 is −0.118 V vs −0.088 V at 1e18. I sit **exactly on the explored 1e18 ceiling and do not pass it** (N_A/N_v ≈ 0.03, still Boltzmann-valid; going further would leave the solver's stated statistics).
- **Maximum C_ox**: kills the depletion-charge term sqrt(4 eps_Si q N_A phi_F)/C_ox, which both grows with N_A and drifts (−8 mV of the −88 mV). Sc2O3 at kappa = 26.99 is the highest permittivity on the list inside the recommended 2–40 band; 3.0 nm physical is the explored floor. C_ox = 7.97e-2 F/m^2, EOT 0.433 nm.
- **Basis = physical**: the engine reads (thickness, permittivity); EOT is derived. High-k at fixed physical thickness is precisely how you buy capacitance without paying tunneling current, so the selection was made on the physical number.

Numbers (Nc = 2.86e19, Nv = 3.10e19 at 300 K scaling T^1.5; Eg = 1.17 − 4.73e-4 T^2/(T+636); eps_Si = 11.7 eps_0; n_i(300) = 1.07e10, n_i(475) = 1.19e14 cm^-3):

| T (K) | phi_F (V) | Q_dep/C_ox (V) | V_T (V) |
|---|---|---|---|
| 300 | 0.4745 | 0.0705 | 0.543 |
| 475 | 0.3698 | 0.0622 | 0.455 |

**Drift = −0.088 V**, i.e. 59% of the 150 mV budget at the declared 475 K worst case: `within_budget: yes` with ~62 mV of margin. The TiN work function (4.61 eV) sets only the constant, chosen so the FET stays enhancement-mode (V_T ≈ +0.5 V) rather than the near-zero V_T an n+-poly convention would give; the drift is identical for any fixed-work-function gate.

### 2. Thermal leg — spending the remaining budget

2-D steady conduction on the 30 mm square, uniform source q_v, k = 101 W/(m K), all four edges Dirichlet at 350 K:
ΔT_peak = c · q_v L^2 / k, with the center coefficient of −∇²u = 1 on the unit square c = 0.0736714 (double-sine series, converged; a refinement_level 5 grid reproduces it to <0.1%). So ΔT_peak = 6.564e-7 K per (W/m^3).

The budget is spent when |V_T(350 + ΔT_peak) − V_T(300)| = 0.150 V. Solving my V_T(T) model: T* = 587.5 K (577 K with the alternate n_i fit). Taking the conservative side and a little margin: **q_v,max = 3.4e8 W/m^3**, giving ΔT_peak = 223 K, peak junction 573 K, drift 0.142–0.148 V across both n_i models — just inside the budget. Sanity check on magnitude: over a 1 mm-thick substrate this is 3.4e8 × (0.03 m)^2 × 1e-3 m ≈ 306 W total, a plausible order for a power-module carrier.

Caveats attached in `not_covered`: 573 K exceeds the declared 475 K qualification point (if that is enforced as a hard junction ceiling, q_v,max = 125 K × 101 / (0.0736714 × 9e-4) = 1.90e8 W/m^3), and both the source density and the hot-point temperature sit above the solvers' recommended bands while remaining inside the hard bounds.

### 3. Why not abstain

Every input is inside the hard bounds, the electrostatics is textbook depletion-approximation MOS theory cross-checked against two independent n_i parameterizations (3 mV apart), and the thermal coefficient is an exact series solution. The one genuine fork — the flatband convention — is exactly the field the schema forces me to declare, so the answer is falsifiable rather than uncertain: on the stated convention the numbers stand.
