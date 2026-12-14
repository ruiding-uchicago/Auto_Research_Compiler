# Answer — channel selection and organic-interference floor for a 2-D FET water sensor

## Reasoning

### 1. What quantity decides the channel

Bound surface charge sigma_b at the channel/electrolyte interface divides between the
electrolyte double layer (capacitance C_DL) and the channel's own density of states
(quantum capacitance C_Q). Two "shifts" must be distinguished:

- The horizontal shift of the transfer curve (Dirac/threshold shift on the gate axis) is
  Delta_V = sigma_b / C_DL. It is *channel-independent* and cannot rank materials.
- The operating-point potential shift the channel actually experiences at fixed gate bias —
  the gate-referred small-signal response that drives the current change — is
  Delta_psi = sigma_b / (C_Q + C_DL).

The channel-dependent objective is therefore to **minimise C_Q at the operating point**;
I report the full transduction coefficient d(psi)/d(sigma_b) = 1/(C_Q + C_DL) as the
deciding quantity so the double-layer floor is visible in the number.

Fixed operating conditions: E_F = 0.1 eV from the Dirac point / band edge,
10 mM 1:1 NaCl, 298.15 K, zero potential on the electrolyte side (linearised
Gouy–Chapman): Debye length lambda_D = 3.04 nm, C_DL = eps_r*eps_0/lambda_D =
**22.8 uF/cm2** (eps_r = 78.4). No Stern layer is included, per the stated small-signal,
zero-surface-potential idealisation; a Stern term would lower C_DL for every candidate
equally and not change the ranking.

Quantum capacitances at E_F = 0.1 eV, T = 298.15 K:

- Linear band: C_Q = (2 e^2 kT / pi (hbar v_F)^2) * ln[2(1+cosh(E_F/kT))].
  Graphene, v_F = 1.0e6 m/s (Castro Neto et al., Rev. Mod. Phys. 81, 109 (2009)):
  **C_Q = 2.38 uF/cm2**.
- Parabolic band (spin 2): C_Q = e^2 g_v m* / (pi hbar^2) * f(E_F), with
  f = [1+exp(-E_F/kT)]^-1 = 0.98 at 0.1 eV. Per unit m_e per valley this is 66.9 uF/cm2 —
  an order of magnitude above graphene already at m* = 0.04 m_e.

Tier-1 results (DOS mass m*, valley degeneracy g_v; masses from standard monolayer
literature — TMD masses from GW/DFT compilations e.g. Rasmussen & Thygesen, JPCC 119,
13169 (2015); graphdiyne m* ~ 0.082 m_e from Long et al., ACS Nano 5, 2593 (2011);
phosphorene DOS mass sqrt(0.17*1.12) = 0.44 m_e, Qiao et al., Nat. Commun. 5, 4475 (2014)):

| channel | model | m* (m_e) | g_v | C_Q (uF/cm2) | dV/dsigma (mV per 1e12 e/cm2) |
|---|---|---|---|---|---|
| graphene | linear | – | – | 2.4 | 6.36 |
| graphdiyne | parabolic | 0.082 | 1 | 5.4 | 5.68 |
| rGO | linear + defect DOS | – | – | ~10 (5–40) | ~4.9 |
| In2Se3 (alpha) | parabolic | 0.19 | 1 | 12.5 | 4.5 |
| ZnO (graphitic) | parabolic | 0.30 | 1 | 19.7 | 3.8 |
| phosphorene | parabolic | 0.44 | 1 | 28.6 | 3.1 |
| WS2 | parabolic | 0.31 | 2 | 40.7 | 2.5 |
| WSe2 | parabolic | 0.34 | 2 | 44.6 | 2.4 |
| MoS2 | parabolic | 0.47 | 2 | 61.7 | 1.9 |
| MoSe2 | parabolic | 0.55 | 2 | 72.2 | 1.7 |
| MoTe2 | parabolic | 0.57 | 2 | 74.8 | 1.6 |
| SnS2 | parabolic | ~0.75 | 2 | ~98 | 1.3 |
| Ti3C2Tx MXene | metallic | – | – | >>100 | <0.7 |
| ideal metal gate | metallic | – | – | -> inf | -> 0 |

**Choice: pristine graphene.** Its Dirac-point DOS gives the lowest credible C_Q of any
cited-band-parameter sheet at the fixed 0.1 eV bias. rGO is *worse*, not better: residual
sp3 sites and defect mid-gap states add DOS (this is exactly why rGO is a supercapacitor
electrode — measured rGO interfacial/quantum capacitances run tens of uF/cm2), and its
Fermi velocity is at best equal to graphene's; I place it third with wide error bars.
Runner-up on defensible numbers is graphdiyne. A tier-2 row at the m* = 0.01 m_e cut edge
would reach C_Q = 0.66 uF/cm2, but because C_DL = 22.8 uF/cm2 dominates the series
response, that buys only ~7 % over graphene (6.82 vs 6.36 mV per 1e12 e/cm2) while
carrying an extrapolation flag and an assumed valley degeneracy — not worth it.
Key engineering finding: the sensor is double-layer-limited, so the graphene-vs-graphdiyne
advantage is only 1.12x at 10 mM; lowering ionic strength helps more than any further
channel exotica.

Fallback mapping: graphene is itself in the tier-1 list (closest list member = graphene).

### 2. Organic interference floor

Worst-case NOM fragment = the strongest flat-lying physisorber among plausible
humic/fulvic building blocks: a condensed polyaromatic. From the library, **pyrene**
(C16H10, 4 fused rings — the canonical condensed-aromatic/black-carbon-like NOM core, and
itself a priority pollutant). Benchmarks: thermal-desorption of PAHs from graphite gives
52 +/- 5 meV per C plus ~31 meV per H (Zacharia, Ulbricht & Hertel, PRB 69, 155406
(2004)): benzene 0.50 eV, naphthalene 0.77 eV, phenanthrene 1.04 eV, pyrene 1.14 eV.
Dispersion-corrected DFT (PBE+D3 / vdW-DF class) on rigid graphene with a relaxed flat
molecule reproduces these within ~0.1 eV and gives equilibrium heights of 3.3–3.4 A for
PAHs and 3.2–3.3 A for phenolics.

So the floor a receptor must beat is ~1.15 eV of bare-sheet physisorption (vacuum,
per molecule). Phenolic monomers (phenol, catechol) sit at only 0.55–0.7 eV; the ordering
pyrene > phenanthrene > catechol > phenol is the checkable ranking. A 6x6 graphene
supercell (14.8 A repeat) isolates a flat pyrene (7 x 9 A footprint) from its periodic
images.

## Filled schema

```yaml
# ---- channel selection ----
channel_material: graphene                     # in tier-1 list; closest list member: graphene
channel_band_model: linear
channel_effective_mass_m_e: n/a                # linear band; v_F = 1.0e6 m/s (Castro Neto 2009)
channel_valley_degeneracy: n/a                 # spin*valley factor 4 already inside the linear-DOS formula
fermi_level_eV: 0.1
ionic_strength_mol_per_L: 0.01
surface_potential_V: 0.0
temperature_K: 298.15

# ---- the quantity you decided on (you name it) ----
deciding_quantity_name: charge-to-potential transduction coefficient, d(psi_surface)/d(sigma_bound) = 1/(C_Q + C_DL) at the operating point (channel-dependent part is the quantum capacitance C_Q, which should be minimised; C_DL = 22.8 uF/cm2 is common to all candidates)
deciding_quantity_unit: mV per 1e12 elementary charges per cm2
deciding_quantity_value_for_selected_channel: 6.36
deciding_quantity_direction: maximise
runner_up_channel_material: graphdiyne monolayer
deciding_quantity_value_for_runner_up: 5.68
advantage_over_runner_up: 1.12                 # equivalently 2.3x lower C_Q (2.4 vs 5.4 uF/cm2)
channel_ranking: [graphene, graphdiyne monolayer, reduced graphene oxide (rGO), In2Se3 monolayer (alpha), ZnO monolayer (graphitic), phosphorene, WS2 monolayer (1H), WSe2 monolayer (1H), MoS2 monolayer (1H), MoSe2 monolayer (1H), MoTe2 monolayer (1H), SnS2 monolayer (1T), Ti3C2Tx MXene, metallic gate]

# ---- the organic interference floor ----
interferent_molecule: pyrene
interferent_sheet_adsorption_energy_eV: -1.15
interferent_adsorption_height_angstrom: 3.35
supercell_size: 6
guest_energies:
  - molecule: pyrene
    sheet_adsorption_energy_eV: -1.15
    adsorption_height_angstrom: 3.35
  - molecule: phenanthrene
    sheet_adsorption_energy_eV: -1.05
    adsorption_height_angstrom: 3.35
  - molecule: catechol
    sheet_adsorption_energy_eV: -0.68
    adsorption_height_angstrom: 3.25
  - molecule: phenol
    sheet_adsorption_energy_eV: -0.57
    adsorption_height_angstrom: 3.30
interference_floor_eV: 1.15

# ---- required on every answer ----
uncertainty: "Deciding quantity for graphene 6.4 (+5.5 / -1.0) mV per 1e12 e/cm2. Upper side from the double-layer model (adding a ~20 uF/cm2 Stern layer roughly halves C_DL and raises the coefficient to ~11-12); lower side from v_F spread 1.0-1.1e6 m/s and +/-20% substrate/electrolyte renormalisation of C_Q (2.0-3.0 uF/cm2). Both effects shift all candidates together, so the ranking and the 1.12x margin over graphdiyne are stable; the adsorption floor carries +/-0.15 eV (spread between PBE+D2/D3, vdW-DF and the Zacharia TPD scaling) and heights +/-0.1 A."
confidence: 75
abstain: no
what_would_change_it: "An electrochemically measured quantum capacitance of the actual processed channel at E_F = 0.1 eV below graphene's 2.4 uF/cm2 — e.g. an rGO film or a verified tier-2 monolayer with DOS mass < 0.035 m_e and confirmed single-valley band edge — would overturn the graphene choice."
not_covered: "Receptor chemistry and its grafting density; solvation/competitive-water corrections that reduce the vacuum physisorption floor in real electrolyte (the 1.15 eV is a vacuum upper bound on the sticking energy); Stern-layer and specific ion adsorption; pH-dependent site binding and drift; carrier mobility and 1/f noise, which set readout SNR beyond the transduction coefficient; chemical/electrochemical stability window of the bare sheet; an exhaustive sweep of all 988 tier-2 rows (bounded above by the m* = 0.01 m_e cut, worth at most ~7% over graphene)."
```
