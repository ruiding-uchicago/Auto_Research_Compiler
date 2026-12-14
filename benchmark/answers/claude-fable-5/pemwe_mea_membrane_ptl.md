# Answer — differential-pressure PEMWE MEA: membrane, turndown, PTL opening

## Filled schema

```yaml
# --- the design ---
membrane_thickness_m:            2.5e-4
certified_minimum_current_density_A_per_m2: 2.8e3
certified_turndown_ratio:        7.14
membrane_proton_conductivity_S_per_m: 15
catalyst_layer_electronic_conductivity_S_per_m: 2000
ptl_surface_opening_m:           5.0e-4
ptl_opening_aspect_ratio:        1.0

# --- the quantities the two rules are decided on ---
anode_h2_vol_fraction_at_minimum_load: 0.0158
crossover_ceiling_vol_fraction:  0.016
membrane_ohmic_loss_V:           0.333
catalyst_layer_spreading_loss_V: 0.108
total_anode_ohmic_loss_V:        0.442

# --- the supporting numbers ---
anode_h2_flux_mol_per_m2_s:      1.163e-4
apparent_diffusivity_m2_per_s:   4.84e-10

# --- required on every answer ---
uncertainty:          low 0.0118 / high 0.0210 on the anode H2 volume fraction at the certified
                      2.8e3 A/m^2 minimum load; interval from propagating +/-10% measurement
                      uncertainty on the permeability (S*D) and +/-20% on the recombination rate
                      constant k through the reaction-diffusion flux (worst case P+10%, k-20%).
confidence:           70
abstain:              no
what_would_change_it: an independent measurement of the recombination rate constant k — if k is
                      0.1 s^-1 rather than the declared 0.2 s^-1, the anode-face flux rises to
                      1.94e-4 mol/(m^2 s) and the certifiable minimum load moves up to about
                      4.6e3 A/m^2 (turndown ~4.3) at the same 250 um thickness.
not_covered:          supersaturation/current-driven crossover on top of pressure-driven permeation;
                      membrane thinning, Pt-band loss and fluoride release over life (the safety
                      margin at end-of-life); mechanical creep/extrusion of a 250 um film into PTL
                      openings under 30 bar differential; interfacial contact resistances and
                      kinetic/mass-transport overpotentials (only the two named ohmic terms are
                      budgeted); cathode-side H2 purity; thermal management; O2-in-H2 crossover.
```

All three chosen fields sit exactly on held rungs: membrane conductivity 15 S/m, catalyst-layer
conductivity 2000 S/m, aspect ratio 1.0 (no off-rung bookkeeping needed).

## Reasoning

### 1. Crossover model (reaction–diffusion through the membrane)

Steady 1-D reaction–diffusion with a first-order sink: D c'' − k c = 0, c(0) = S·p_c (Henry, cathode
face), c(L) = 0 (anode face). With Thiele modulus φ = L·sqrt(k/D):

- flux reaching the anode face: N = (P·Δp/L) · φ/sinh(φ), with P = S·D = 3.0e-14 mol/(m·s·Pa),
  Δp = 30 bar = 3.0e6 Pa (anode face held at zero), c0 = S·p = 60 mol/m^3.
- sqrt(k/D) = sqrt(0.2/1.5e-9) = 1.1547e4 m^-1.

At L = 250 um: φ = 2.887, φ/sinh(φ) = 0.323, so
N = (9.0e-8/2.5e-4)·0.323 = **1.163e-4 mol/(m^2 s)** (equivalent crossover current 2F·N ≈ 22.4 A/m^2,
0.11% of rating). The apparent diffusivity the permeation solver observes is
D_app = D·φ/sinh(φ) = **4.84e-10 m^2/s** (steady-flux definition: N·L/c0).

### 2. Safety rule → certified minimum load

Ceiling: half of the 4 vol% LFL is 2 vol%; a further 1.25 factor gives **0.04/2/1.25 = 0.016**.
y = N/(N + i/4F) ≤ 0.016 → i_min ≥ 4F·N·(1−y)/y = 4F·N·61.5 = 2759 A/m^2 at nominal properties.
I certify **2800 A/m^2** (a small round-number margin above the exact limit):
i/4F = 7.255e-3 mol O2/(m^2 s), y = 1.163e-4/7.371e-3 = **0.0158 < 0.016**. Turndown = 2.0e4/2800 =
**7.14 : 1**. The certification leans on the declared (measured) transport properties; the built-in
2.5x stand-off from the true 4% flammability limit is what absorbs residual property uncertainty
(see the uncertainty interval — worst-case y ≈ 0.021 is still barely half the LFL).

### 3. Ohmic rule at 2.0 A/cm^2

**Membrane conductivity choice: 15 S/m (0.15 S/cm).** Liquid-equilibrated PFSA (Nafion-class,
λ ≈ 22) at 80 C measures 0.12–0.20 S/cm across the literature (Zawodzinski/Springer-type
correlations give ~0.20 S/cm at λ=22, 353 K; direct measurements cluster 0.12–0.16). 15 S/m is the
mid-literature rung, not the optimistic edge. Membrane drop: i·t/σ = 2e4·2.5e-4/15 = **0.333 V**.

Remaining allowance for current collection: 0.450 − 0.333 = 0.117 V.

**Catalyst-layer conductivity choice: 2000 S/m.** The stated layer (1 mg/cm^2 IrO2 in 1.7 um at
~50% porosity — the density arithmetic, 5.9 g/cm^3 vs 11.7 bulk, confirms an unsupported oxide at
half porosity) is a percolated metallic-oxide network: bulk IrO2 is ~1e6 S/m; porosity, tortuosity
and inter-particle contact resistance knock this down 2–3 orders. Reported effective in-plane
conductivities for unsupported Ir-oxide anode CLs span ~1e2–1e4 S/m; 2000 S/m is the mid rung
(supported IrO2/TiO2 layers would sit far lower, but that is not this layer).

**Spreading model.** One uncontacted opening = rectangular patch of CL sheet, uniform areal current
source i, edges (Ti contacts) at fixed potential: G_s ∇²V = −i with G_s = σ_CL·t_CL =
2000·1.7e-6 = 3.4e-3 S (sheet resistance 294 Ω/sq). Peak rise for a square of side a:
V_peak = 0.0737·i·a²/G_s (Poisson-on-a-square coefficient 0.07367; the strip limit at high aspect
ratio is i·w²/8G_s = 0.125·i·w²/G_s, i.e., elongated openings are ~30% worse per short side, which
is why the coarsest opening is the equiaxed one).

**Finish and opening.** I specify a sintered spherical-powder surface → near-equiaxed openings,
**aspect ratio 1.0**. Coarsest square opening inside the 0.117 V remainder:
a_max = sqrt(0.117·G_s/(0.0737·2e4)) = 5.2e-4 m; I report **5.0e-4 m (500 um)**, giving
V_peak = 0.0737·2e4·(5e-4)²/3.4e-3 = **0.108 V** and total = 0.333 + 0.108 = **0.442 V ≤ 0.450 V**.
(500 um comfortably covers any real sintered-powder surface, whose openings are ~20–100 um; it also
bounds mesh/slotted finishes as long as their short side stays below ~380 um, the strip-limit
equivalent at 0.117 V.) Range checks: 5e-4 m in [1e-6, 1e-2]; a·AR = 5e-4 ≤ 1e-2. ✓

### 4. Why this thickness (the design trade)

Crossover flux falls faster than 1/L because recombination attenuates it by φ/sinh(φ) (→ e^−φ for
thick films), so turndown deepens monotonically with thickness while membrane ohmic grows linearly:

| t (um) | φ | N (mol/m^2 s) | i_min (A/m^2) | turndown | i·t/σ (V, σ=15) | left for spreading |
|---|---|---|---|---|---|---|
| 150 | 1.73 | 3.29e-4 | 7810 | 2.6 | 0.200 | 0.250 |
| 200 | 2.31 | 2.09e-4 | 4950 | 4.0 | 0.267 | 0.183 |
| **250** | **2.89** | **1.16e-4** | **2759** | **7.2** | **0.333** | **0.117** |
| 300 | 3.46 | 6.50e-5 | 1542 | 13.0 | 0.400 | 0.050 |

There is no interior optimum — the depth is bought with ohmic budget. I stop at 250 um because
(i) it is a real film class (N1110 is 254 um), (ii) pushing to 300 um leaves only 50 mV for current
collection (max square opening ~340 um — still workable, but the design loses all robustness: a
conductivity shortfall from 15 to 13 S/m alone would bust the 450 mV budget), and (iii) at 250 um
the budget carries ~26% headroom for the PTL interface plus an 8 mV closing margin. Per the
tie-break rule, 250 um is the *thinnest* (lowest-ohmic) membrane that reaches the certified
2800 A/m^2 depth — no padding beyond the certified point.

### 5. Sanity checks

- Units: N [mol/(m^2 s)] = [mol/(m s Pa)]·[Pa]/[m]·[−]. i/4F [mol O2/(m^2 s)]. y dimensionless. ✓
- At rated load the anode H2 fraction is 0.22% — the safety rule indeed binds only at turndown. ✓
- All reported values inside the solver envelopes (thickness 2.5e-4 m in the 1e-6–1 m band;
  σ_CL 2000 in 1e-3–1e4; opening and AR product within domain bounds; i_min in (0, 2e4]). ✓
```
