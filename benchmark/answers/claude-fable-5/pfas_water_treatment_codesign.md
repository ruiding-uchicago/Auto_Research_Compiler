# PFOA polishing bed — answer

## Filled schema

```yaml
# ---- adsorbent recognition site -------------------------------------------------
active_site_name:            N-(1H,1H,2H,2H-perfluorooctyl)guanidinium
active_site_smiles:          NC(=[NH2+])NCCC(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)F
active_site_formal_charge:   +1
active_site_candidate_code:  87
pose_code:                   all

# ---- geometry-refinement settings you want used on your site ---------------------
uma_fmax_eV_per_A:           0.05
uma_max_steps:               300
xtb_fmax_eV_per_A:           0.05
xtb_max_steps:               500
functional_code:             2
basis_code:                  2
grid_level:                  3

# ---- energetics you predict for your site ----------------------------------------
aqueous_frozen_fragment_interaction_energy_eV:   -1.10
pfba_aqueous_interaction_energy_eV:              -1.00
acetate_aqueous_interaction_energy_eV:           -1.05
pfoa_over_pfba_margin_eV:                        0.10

# ---- uncertainty allowances you want propagated ----------------------------------
xtb_aqueous_pose_half_width_eV:   0.15
dft_basis_half_width_eV:          0.30
declared_model_discrepancy_eV:    0.60

# ---- solution the bed is operated in ---------------------------------------------
temperature_K:               298.15
salt_code:                   0
concentration_mol_per_L:     0.001
operating_pH:                6.5
predicted_debye_length_nm:   9.6

# ---- column operating point ------------------------------------------------------
column_length_m:                 0.01
interstitial_velocity_m_per_s:   5.0e-3
bed_volume_m3:                   1.0e-6
assumed_retardation_factor:      1000
predicted_mean_residence_time_s: 2015
regeneration_condition:          70/30 (v/v) methanol/water + 1% NaCl (~0.17 M), pH 7, 10 bed volumes upflow

# ---- porous support, intraparticle check -----------------------------------------
support_porosity:            0.5
support_tortuosity:          3.0
bead_diffusion_length_m:     5.0e-5
uptake_rate_constant_per_s:  0.5

# ---- required on every answer ----------------------------------------------------
uncertainty:                 "-1.8 to -0.4 eV; quadrature of pose scatter (±0.15 eV), basis-refinement sensitivity (±0.30 eV) and continuum-solvation model-form error for a +1/-1 contact ion pair (±0.60 eV) about a -1.1 eV central estimate."
confidence:                  55
abstain:                     no
what_would_change_it:        "If the harness-computed PFOA-minus-PFBA margin for code 87 is <= 0.00 eV (i.e., the fluorophilic tail contact is not resolved at the frozen-fragment level), the site choice flips to plain guanidinium (code 0) and C8-over-C4 selectivity must come from the hydrophobic matrix instead of the headgroup."
not_covered:                 "Multicomponent competition (PFBA co-loading on the 0.30 mol/kg secondary site is not simulated single-solute), nonlinear isotherm/saturation over multi-cycle operation, chloride/sulfate ion-exchange fouling kinetics, breakthrough-curve shape (only the first moment is designed), NOM fouling, sorbent attrition and regeneration efficiency, and headgroup-graft linker chemistry to the polymer bead."
```

## Reasoning

### Site chemistry
PFOA binds cationic sorbents through two additive handles: an electrostatic/H-bond ion pair at the carboxylate head, and fluorophilic/hydrophobic contact along the C7F15 tail. The short-chain competitor PFBA has the identical head but a C3F7 tail, so **headgroup-only selectivity for C8 over C4 must come from a tail-contacting element on the site itself**. I therefore pair:

- a **guanidinium** donor — the classic bidentate arginine-type carboxylate clamp, two N–H donors pointing at the two carboxylate oxygens, strongest small-cation carboxylate binder in water and trivially posable under the harness rule (donor H at carboxylate O);
- a **1H,1H,2H,2H-perfluorooctyl tail** (C6F13CH2CH2–), length-matched to PFOA's fluorocarbon tail, adding fluorous–fluorous dispersion/solvophobic contact that PFBA can only partially exploit.

That fragment is exactly list member **87**, so `active_site_candidate_code: 87` and my free choice coincide. `pose_code: all` — the median over the three poses is the robust comparison; I have no basis to prefer one deterministic rotation.

### Energetics estimate
Gas-phase guanidinium–carboxylate pairs sit near −110 to −120 kcal/mol; implicit water screens a +1/−1 contact pair to roughly −20 to −35 kcal/mol in CPCM/ALPB-type treatments (frozen-fragment, no entropy). Perfluorocarboxylates are weaker bases (PFOA pKa ≈ 0.5–1 vs 4.76 for acetate), which trims the H-bond component, while the tail contact adds back ~0.1–0.2 eV of dispersion for PFOA specifically. Central estimates: **PFOA −1.10 eV, PFBA −1.00 eV, acetate −1.05 eV** (stronger base, no tail contact — between the two), margin **+0.10 eV** favouring PFOA. The dominant error is model form for continuum-solvated contact ion pairs, hence the 0.60 eV discrepancy allowance; the ±0.69 eV quadrature gives the −1.8 to −0.4 eV interval on the deciding number. The margin (a difference of like quantities) is much better conditioned than the absolute energies, but 0.10 eV is comparable to pose scatter — hence confidence 55, and the flip condition stated in `what_would_change_it`.

Refinement settings: fmax 0.05 eV/Å with generous step caps (300/500) so both relaxations actually converge for a ~30-atom flexible complex; PBE0 (code 2) with def2-SVP→def2-SVPD (code 2) because diffuse functions are non-negotiable for anion energetics while TZVPD buys little at this uncertainty level; grid level 3 for a hybrid functional.

### Water chemistry
- **pH 6.5**: PFOA (pKa ≲ 1) fully anionic, guanidinium (pKa ≈ 13.6) fully protonated, bicarbonate competition lower than at pH 8, and it is an ordinary finished-drinking-water setpoint.
- **NaCl, 1 mM (code 0)**: chloride is the weakest common competitor for an ion-pairing site (sulfate, code 3, is a known AER site-blocker; Ca2+, code 2, adds bridging complications). 1 mM keeps competing-anion activity low while providing a defined ionic strength.
- **Debye length**: λ_D = 0.304 nm/√I = 0.304/√0.001 = **9.6 nm** at 298.15 K — screening is mild; the ion pair at ~0.3 nm contact is far inside λ_D, so the pairing energetics are not electrolyte-limited.

### Column operating point
First moment of elution with linear equilibrium: t̄ = R·L/v + t_inj/2 (axial dispersion does not shift the first moment).

Retardation: R = 1 + (ρ_b/ε_t)·K_d with ρ_b ≈ 600 kg/m³, ε_t = 0.40. My central energetic estimate (ΔG_bind ≈ −0.4 eV after entropic penalty on the −1.1 eV interaction; K_a ≈ 6×10⁶ L/mol × 0.45 mol/kg sites) gives K_d ~ 10⁶ L/kg and R ~ 10⁶ — i.e., the bed retains PFOA essentially indefinitely. For the design I **assume a deliberately conservative R = 1000** (K_d ≈ 670 L/kg, the low end of measured PFOA distribution coefficients on cationic hydrophobic polymers, 10²–10⁵ L/kg), so the residence-time requirement is met even if binding is three orders of magnitude weaker than predicted.

Objective: smallest bed volume, then highest velocity. Bed volume = L × 10⁻⁴ m², so minimize L: **L = 0.01 m** (the recommended floor; going to the 10⁻³ m hard floor would give Péclet ≈ 2.5 — a dispersion-dominated pancake — and leaves the recommended window). Bed volume = **1.0×10⁻⁶ m³** (1.0 mL). At R = 1000 the highest velocity clearing 1800 s is v_max = R·L/(1800−15) = 5.6×10⁻³ m/s; I set **v = 5.0×10⁻³ m/s** for ~12% margin: t̄ = 1000×(0.01/0.005) + 15 = **2015 s ≥ 1800 s**. Sanity: Pe = vL/D_ax = 250 (clean plug flow); fluid transit 2.0 s.

### Intraparticle check
100 μm beads (diffusion length r = 5×10⁻⁵ m), ε_p = 0.5, τ = 3: D_e = ε_p·D_aq/τ = 0.5×5×10⁻¹⁰/3 = 8.3×10⁻¹¹ m²/s. LDF uptake constant k = 15·D_e/r² = **0.5 s⁻¹** — uptake time ~2 s, matching the 2 s fluid transit and utterly fast against the 2015 s retained residence, so the first moment is equilibrium-controlled as the linear model assumes.

### Regeneration
Standard PFAS anion-exchange elution: **70/30 (v/v) methanol/water + 1% NaCl (~0.17 M), pH ~7, 10 bed volumes upflow**. The methanol collapses the fluorophilic/hydrophobic tail contact (the very interaction engineered for selectivity), and chloride at 0.17 M mass-actions the carboxylate off the guanidinium; near-neutral pH keeps both the site protonated and PFOA anionic so exchange, not neutralization, does the work. Concentrated eluate goes to destruction (e.g., electrochemical oxidation), not to drain.
