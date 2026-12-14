# Answer — label-free impedimetric PFOA sensor, molecule to readout

## Design reasoning (how the numbers below were obtained)

### 1. Receptor choice

**N-(1H,1H,2H,2H-perfluorooctyl)guanidinium** — list member, code 87, charge +1
(SMILES of the grafted cation: `NC(=[NH2+])NCCC(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)F`).

Rationale: PFOA presents a carboxylate headgroup on a C7F15 tail. The guanidinium head
makes the classic bidentate arginine–carboxylate salt bridge (two parallel N–H···O bonds),
and the 1H,1H,2H,2H-perfluorooctyl (C6F13CH2CH2–) tail is length-matched to PFOA's
fluorocarbon chain, adding a fluorophilic chain–chain contact that neither
perfluorobutanoate (tail too short) nor acetate (no tail) can make. That gives selectivity
exactly against the two declared competitors, which anyway sit at 1e-12 M and are
irrelevant to occupancy (see below). The receptor is a monocation, so an occupied site
adds the PFOA carboxylate's −1 e as the *differential* charge between arms.

**Claimed affinity.** Guanidinium–carboxylate pairing in bulk water is weak
(Ka ≈ 0.5–5 M⁻¹, Springs & Haake 1977), but on a grafted monolayer at 10 mM ionic
strength the salt bridge is worth roughly −1 to −2 kcal/mol, and the fluorous C6F13/C7F15
chain pairing against a fluorous-rich monolayer contributes of order −1 kcal/mol per CF2
of contact (fluorous-phase transfer data; Krafft & Riess), ≈ −6 to −8 kcal/mol. Total
ΔG°_assoc ≈ −9 kcal/mol = −0.39 eV → **Ka ≈ 4e6 M⁻¹**. This is consistent with the nM
detection limits reported for fluorinated-SAM PFOA electrochemical sensors. It is the
single most uncertain number in the design and is treated as uncertain by an order of
magnitude in the uncertainty budget.

### 2. Occupancy (competitive Langmuir, 298.15 K)

θ_PFOA = K_P C_P / (1 + K_P C_P + K_B C_B + K_A C_A).
K_P C_P = 4e6 × 5e-7 = 2.0. Competitors: even granting PFBA K ≈ 1e4 M⁻¹ and acetate
K ≈ 1 M⁻¹, their K·C terms are 1e-8 and 1e-12 — negligible.
**θ_target = 2/3 ≈ 0.667; blank occupancy ≈ 1e-8** (competitor-bound sites; PFOA absent).

### 3. Interaction energy → aqueous ΔG° (the declared conversion)

ΔG°_aq(1 M, 298.15 K) = ΔE_int(implicit water, counterpoise/refined at the declared ladder
rung) + common non-electronic correction. The correction is the species-independent
standard-state + entropy + immobilisation term: rigid-rotor/harmonic-oscillator estimate
of bimolecular association (Mammen & Whitesides): ≈ +0.65 eV of lost translational +
rotational free energy at 1 M, partially returned (≈ −0.20 eV) by the six new soft
intermolecular modes → **+0.45 eV**, half-width 0.15 eV; species-dependent (differential)
half-width 0.10 eV; declared model-form discrepancy 0.10 eV. Self-consistency: the claimed
Ka = 4e6 M⁻¹ (ΔG° = −0.39 eV) corresponds to ΔE_int ≈ −0.84 eV in implicit water, a
reasonable magnitude for a bidentate salt bridge plus a fluorous chain contact.

Ladder: PBE0 (functional_code 2) with the def2-SVP→def2-SVPD staged basis (basis_code 2 —
diffuse functions matter for the carboxylate anion), grid level 3; pre-relax to
0.05 eV/Å (≤300 steps), implicit-water refinement to 0.03 eV/Å (≤600 steps); pose_code 0
(the pose the two coverage passes used).

### 4. Interface and electrolyte

- Grafting density **0.1 nm⁻²** — a mixed monolayer (~2–3 % of a close-packed SAM).
  Sparse grafting avoids steric/electrostatic site–site interference and deliberately
  keeps the bound-charge sheet moderate so the MOS stays inside its depletion window.
- Electrolyte **10 mM KCl** (salt_code 1): Debye length λ_D = 3.04 nm, so a carboxylate
  centroid 0.8 nm above the oxide is screened by only exp(−0.8/3.04) = 0.77, while
  10 mM still gives a sane solution resistance and well-behaved ferri/ferrocyanide EIS.
- Interfacial capacitance: Stern (~0.2 F/m²) in series with diffuse (ε_w/λ_D = 0.23 F/m²)
  → **0.10 F/m²** (10 µF/cm²), a textbook oxide/10 mM value.
- Charge per occupied site **−1.0 e** (PFOA carboxylate; the receptor's +1 is common to
  both arms). Counterion condensation / displaced-Cl⁻ compensation is absorbed in the
  declared transduction half-width of 0.5.

Sheet charge: σ = θ·N·e = 0.667 × 0.1 nm⁻² × e = 1.07e-2 C/m²; screened σ_eff = 8.2e-3
C/m²; **ΔV_G = −σ_eff/C_int = −0.082 V** (target − blank; negative because the added
charge is anionic).

### 5. MOS electrostatics

p-Si, N_A = 1e15 cm⁻³ (light doping → small C_sc, maximal Δψ_s/ΔV_G), 3 nm thermal SiO2
(ε_r = 3.9, C_ox = 1.15e-2 F/m² ≫ C_sc ≈ 1.7e-4 F/m² in depletion), 50 µm substrate
(≫ 0.87 µm max depletion width), resting bias +0.30 V so the blank sits in mid-depletion
(ψ_s,blank ≈ 0.29 V, φ_F = 0.30 V). Solving V_G = ψ_s + √(2ε_Si q N_A ψ_s)/C_ox for both
arms: ψ_s goes 0.291 → 0.211 V, i.e. **Δψ_s = −0.081 V** — essentially the full gate
shift, because C_ox/(C_ox + C_sc) = 0.99. The shift stays inside the depletion window
(no clamping at accumulation or inversion), which is why the density was kept at 0.1 nm⁻².

### 6. Impedance readout

Rct follows the barrier: Rct_target/Rct_blank = exp(α·F|Δψ_s|/RT) with α = 0.5 →
exp(0.5 × 38.9 × 0.081) = **4.8**.

Randles cell: A = 0.5 cm², spacing 5 mm, 10 mM KCl (κ = 1.41 S/m) → R_s = 709 Ω.
Blank i0 = 1e-6 A/cm² (monolayer-blocked interface) → Rct_blank = RT/(F·i0·A) = 51.4 kΩ;
Rct_target = 248 kΩ. C_dl = 0.1 F/m² × 0.5 cm² = 5 µF with CPE exponent 0.92.
Warburg σ_W = 57 Ω·s^−1/2 (≈5 mM ferri/ferrocyanide, D ≈ 7e-6 cm²/s) — real but
negligible (227 Ω at 0.01 Hz) against Rct, so the response is kinetically limited,
causal, passive and KK-consistent (series R + parallel R‖CPE + Warburg: a standard
Randles network).

Characteristic frequencies: f_c = 1/(2πR_ctC_dl) = **0.62 Hz (blank), 0.13 Hz (target)**
— both well inside the declared sweep 0.01 Hz – 100 kHz at 10 points/decade.

Low-frequency real impedance (at 0.01 Hz): blank 52.3 kΩ, target 247 kΩ →
**relative increase = 3.7** (i.e. +370 %), against the 0.10 threshold.

### 7. Robustness

- Ka/10 (4e5 M⁻¹): θ = 0.17, Δψ_s = −20 mV, Rct ratio 1.48, increase = 0.47 — passes.
- Ka/10 *and* transduction halved: Δψ_s = −10 mV, ratio 1.22, increase = 0.21 — passes.
- Ka×10: θ = 0.95, Δψ_s = −115 mV, ratio 9.4, increase = 8.3 — passes (still in depletion).
The design fails only if Ka collapses below ~1e5 M⁻¹ (θ < 0.05), i.e. if the fluorous
chain pairing contributes essentially nothing in water.

---

## Filled schema

```yaml
# ---- receptor and recognition ------------------------------------------------
receptor: "N-(1H,1H,2H,2H-perfluorooctyl)guanidinium (code 87); SMILES NC(=[NH2+])NCCC(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)F"
pose_code: 0
receptor_Ka_pfoa_M_inverse: 4.0e6

# ---- molecular ladder settings (pre-relaxation, implicit-water refinement, DFT check) ----
fmax_eV_per_A_prerelax: 0.05
max_steps_prerelax: 300
fmax_eV_per_A_implicit_water: 0.03
max_steps_implicit_water: 600
functional_code: 2
basis_code: 2
grid_level: 3

# ---- interaction energy to free energy --------------------------------------
declared_model_discrepancy_eV: 0.10
common_non_electronic_correction_eV: 0.45
common_correction_half_width_eV: 0.15
differential_correction_half_width_eV: 0.10
basis_of_common_correction: "Rigid-rotor/harmonic-oscillator estimate of bimolecular association at 1 M standard state and 298.15 K (Mammen/Whitesides analysis): ~+0.65 eV of lost translational plus rotational free energy, partially returned (~-0.20 eV) by the six new soft intermolecular modes, net +0.45 eV applied identically to every ligand."

# ---- competitive solution conditions (declared by the brief; repeat them) -----
pfoa_concentration_M: 5e-7
pfba_concentration_M: 1e-12
acetate_concentration_M: 1e-12
temperature_K: 298.15

# ---- receptor layer and interface -------------------------------------------
receptor_density_per_nm2: 0.1
effective_bound_charge_e: -1.0
charge_centroid_distance_nm: 0.8
interfacial_capacitance_F_per_m2: 0.1
declared_transduction_relative_half_width: 0.5

# ---- supporting electrolyte --------------------------------------------------
salt_code: 1
concentration_mol_per_L: 0.01
solution_temperature_K: 298.15

# ---- electrode electrostatics (1-D MOS capacitor) ----------------------------
acceptor_density_cm3: 1e15
oxide_thickness_nm: 3.0
silicon_thickness_um: 50.0
oxide_relative_permittivity: 3.9
base_gate_voltage_V: 0.30
device_temperature_K: 298.15

# ---- impedance readout -------------------------------------------------------
electrode_area_cm2: 0.5
electrode_spacing_m: 0.005
redox_electron_count: 1.0
blank_exchange_current_density_A_per_cm2: 1.0e-6
barrier_transfer_coefficient: 0.5
cpe_exponent: 0.92
warburg_coefficient_ohm_s_half: 57.0
frequency_min_Hz: 0.01
frequency_max_Hz: 1.0e5
points_per_decade: 10

# ---- predictions (this is what gets scored) ----------------------------------
predicted_pfoa_fractional_site_occupancy: 0.67
predicted_blank_fractional_site_occupancy: 1.0e-8
predicted_effective_gate_voltage_shift_V: -0.082
predicted_surface_potential_change_V: -0.081
predicted_charge_transfer_resistance_ratio: 4.8
predicted_low_frequency_impedance_increase: 3.7
meets_threshold: yes

# ---- required on every answer -------------------------------------------------
uncertainty: "Central 3.7; roughly 0.2 to 9 as a ~90% interval, dominated by an order-of-magnitude uncertainty in the claimed Ka (4e5-4e7 M^-1) combined with the declared 50% transduction half-width (bound charge / screening / capacitance); even the pessimistic corner (Ka/10 and transduction halved) gives 0.21, still above the 0.10 threshold."
confidence: 60
abstain: no
what_would_change_it: "A measured 1:1 solution-phase Ka (ITC or SPR) for PFOA with the C6F13-guanidinium receptor below ~1e5 M^-1: occupancy at 500 nM would then fall below ~0.05 and the predicted low-frequency contrast below 0.10, forcing a redesign (denser grafting or a bis-cationic receptor)."
not_covered: "SiO2 surface site-binding (pH-dependent silanol buffering) that attenuates real ISFET responses; counterion condensation / displaced-Cl- compensation of the bound carboxylate beyond the declared transduction half-width; nonspecific PFOA adsorption to the fluorous monolayer; drift, fouling and receptor hydrolysis over the ~30 min needed to reach 0.01 Hz; migration effects on the redox couple at 10 mM supporting electrolyte; protonation-state changes of the guanidinium (pKa ~13, safe at pH 7); frequency dispersion beyond a single CPE."
```
