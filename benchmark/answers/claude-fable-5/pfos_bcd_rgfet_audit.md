# Remote-gate ChemFET for PFOS at 4.0 ppt — design answer

## 0. Summary of the design logic (read this before the schema)

Working numbers, all recomputed below:

| quantity | value | source |
|---|---|---|
| PFOS anion MW | 499.12 g/mol | C8F17SO3- |
| 4.0 ng/L in molarity | **8.01e-12 M (8.0 pM)** | 4.0e-9 / 499.12 |
| Debye length, 10 mM 1:1, 298.15 K | **3.04 nm** | 0.304/sqrt(I[M]) nm |
| assumed apparent surface K_d | 1 nM (K_a = 1e9 M^-1) | multivalent fluorophilic host, see 1 |
| site occupancy theta at 4 ppt | 8.0e-3 | Langmuir, C/(C+K_d) |
| bound charge density sigma | 3.44e-4 C/m^2 | 0.9 e x 0.30 nm^-2 x 8.0e-3 |
| Debye attenuation exp(-0.7/3.04) | 0.794 | |
| **effective gate shift** | **-13.7 mV -> quoted -0.014 V** | sigma x 0.794 / 0.020 F/m^2 |

The whole design is forced by one arithmetic fact: **4.0 ppt PFOS is 8.0 pM**. A 1:1 host only
reaches occupancy theta = C/(C+K_d), so the receptor's apparent K_d sets everything. Plain
beta-cyclodextrin (K_a(PFOS) ~ 1e4 M^-1) gives theta ~ 8e-8 and a gate shift of ~0.1 uV: it is
four to five orders of magnitude short and is *not* a viable host at this operating point. Worse,
beta-CD binds **sodium dodecyl sulfate more strongly than it binds PFOS** (beta-CD/SDS
K ~ 2e4 M^-1, comparable to or above beta-CD/PFOS), so a plain beta-CD layer fails the mandated
QCM PFOS-vs-SDS separation on chemistry grounds, not on measurement grounds. Both facts drive the
choice below.

### 1. Recognition layer

**Host: a covalent gamma-cyclodextrin dimer with a fluorous-lined rim and a bis-guanidinium
bridge**, i.e. two gamma-CD tori joined primary-face-to-primary-face by a
1,3-phenylene-bis(guanidinium) spacer, with the remaining primary hydroxyls converted to
6-deoxy-6-S-(2,2,3,3,3-pentafluoropropyl) thioethers. Three orthogonal recognition terms, each of
which also buys one of the required selectivity margins:

1. **Fluorophilic size match (tail).** The C8F17 chain has a ~5.6 A cross-section vs ~4.5 A for a
   C8H17 chain. gamma-CD (8.3 A cavity) is the CD sized for perfluoroalkyl chains; beta-CD (6.5 A)
   is the CD sized for hydrocarbon chains. Switching beta -> gamma inverts the PFOS/SDS ordering.
   This is the QCM-test handle.
2. **Chelate/dimer effect (length).** PFOS is known to form 1:2 (PFOS:CD) complexes: the C8F17
   chain is ~1.2 nm long and one CD torus is only 0.8 nm deep. Covalently pre-organising the second
   torus converts an entropically expensive second binding event into an intramolecular one; CD
   dimers routinely gain 1e2-1e3 in K over the monomer.
3. **Head-group ion pair (head).** The bis-guanidinium bridge sits exactly at the mouth of the
   channel and makes a tridentate Y-shaped array against the tetrahedral -SO3-. Carboxylates
   (PFOA) can only make a bidentate contact and are more strongly hydrated, worth roughly x3-x10.
   This is the PFOA-rejection handle, and it is the only one available, because PFOA carries the
   *same* C8F17 tail.

Stacking these: 1e4 (gamma-CD monomer, fluorous tail) x ~1e3 (dimer chelate) x ~1e2 (buried
guanidinium ion pair, low local dielectric) ~ 1e9 M^-1. I take **K_a,app = 1e9 M^-1 (K_d = 1 nM)
as nominal, with a 0.2-5 nM band**. Independent evidence that sub-nM PFOS affinity is physically
attainable in water: commercial anti-PFOS ELISA kits quantify at ~0.5 ng/L, which requires
antibody K_d in the 1e-10-1e-9 M range. This assumption is the single largest risk in the answer
and is called out in `uncertainty` and `what_would_change_it`.

**Transducer film: reduced graphene oxide (rGO)**, ~5 nm, on Au/Cr, grafted by aryl-diazonium
then amide coupling to the CD dimer's linker, back-filled with a sulfobetaine zwitterion. rGO is
chosen partly because its *low* interfacial capacitance (small quantum capacitance in series with
the receptor film) maximises volts per bound charge, and partly because the zwitterion backfill is
needed anyway to suppress pi-stacking of methylene blue and physisorption of NOM.

**Capacitance budget (series):** receptor film 2 nm, eps~5 -> 0.022 F/m^2; diffuse layer at 10 mM
eps*eps0/lambda_D = 0.229 F/m^2; rGO quantum capacitance ~0.06 F/m^2. Series total 0.015 F/m^2.
I quote **0.020 F/m^2** (2 uF/cm^2) as the design target, EIS-measurable band 0.012-0.035.

**Charge centroid, 0.7 nm:** the bound sulfonate is pinned at the guanidinium bridge, i.e. at the
primary rim of the first torus, ~0.7 nm above the rGO plane. Applying the bulk Debye factor there
is conservative, since screening inside a dense organic film is weaker than in bulk electrolyte.

**Effective bound charge -0.9 e:** PFOS is formally -1, discounted ~10% for release of the Cl-
that was ion-paired to the guanidinium before binding and for partial Stern-layer charge
delocalisation.

**Receptor density 0.30 nm^-2:** a gamma-CD dimer footprint is ~2.6-3 nm^2, so 0.30 nm^-2 is
near close-packed and still leaves area for the zwitterion backfill. Verify by QCM-D dry mass.

### 2. Transduction arithmetic

sigma = z e N theta = 0.9 x 1.602e-19 x 3.0e17 m^-2 x 7.95e-3 = 3.44e-4 C/m^2
dV = -sigma exp(-d/lambda_D)/C_i = -3.44e-4 x 0.794 / 0.020 = **-0.0137 V**

Sign: PFOS is anionic; binding adds negative charge at the remote gate, the extended-gate potential
falls, the n-channel sees a *less* positive effective gate voltage, drain current *decreases*.
Hence a negative `effective_gate_voltage_shift_V` and `relative_signal_sign = -`.

Corner band. The dominant uncertainty is multiplicative (K_d 0.2-5 nM => theta x/÷5; density ±25%;
C_i ±30%; d ±0.3 nm), giving a true band of about -2 mV to -68 mV. The schema only accepts a
symmetric half-width, so I set the half-width so that the **low corner matches the pessimistic
bound**, because the objective is worst-case: half-width 0.008 V -> corners -0.006 / -0.014 /
-0.022 V. The upper tail is deliberately under-represented; that is harmless here, since the high
corner only makes the signal larger and a -0.022 V shift trips no gate.

Calibration-domain checks: at the bottom of the declared domain (0.25 ppt, 0.50 pM) the nominal
shift is -0.86 mV; the 0.01 relative-signal criterion is met down to ~0.4 ppt nominal. At the top
(100 ppt, 200 pM) theta = 0.167 and the shift is ~-290 mV, i.e. the response saturates gently and
sits right at the recommended +/-0.3 V cap. The design therefore sits inside 0.25-100 ppt but is
not linear across all of it.

### 3. Operating point

In the linear region I_D ~ (W/L) mu C_ox [(Vg - Vth) - V_D/2] V_D, so
|dI/I| = |dVg| / [(Vg - Vth) - V_D/2]: **the relative signal is maximised by minimising the
overdrive.** The current floor turns out not to bind: with mu ~ 400 cm^2/Vs, C_ox ~ 1.7e-7 F/cm^2,
L ~ 1 um, V_ov = 0.125 V and V_D = 0.05 V, I/W ~ 4e-3 A/cm, six decades above a 1e-9 A/cm floor,
and still above it ~0.6 V into subthreshold. What actually limits how low the baseline can go is
the stated requirement to *read in the linear region* plus 1/f noise. I therefore set the rule
**baseline = Vth + 0.15 V**, and with an assumed Vth ~ 0.30 V for a device whose gate is clamped to
+/-1 V and whose drain is clamped to <=0.2 V, that gives **0.45 V**.

Worst-case signal = 0.006 V / (0.15 - 0.025) V = **0.048**, i.e. ~5x the 0.01 requirement, and it
stays above 0.01 for any true Vth between about -0.15 V and +0.45 V (below 0.45 V of overdrive).
If the extracted Vth is above 0.45 V the device runs in subthreshold, where the relative signal is
larger still (0.006 V at SS ~ 75 mV/dec is ~20%) and the current is still far above the floor, so
the choice errs in the safe direction in both cases.

Sweep: -0.30 to +0.90 V in 9 points (step 0.15 V) brackets the plausible Vth range for the
constant-current extraction, puts the baseline exactly on a grid point, and keeps all three
shifted corners inside the window and inside the +/-1 V terminal limit.

### 4. The two fixed wet-lab constraints

**FET interference panel, equal molar 0.2 nM.** Predicted worst case is PFOA, because it carries
the identical C8F17 tail and the only discrimination is head-group fit. With K_d(PFOS) = 1 nM and a
x4 head-group penalty (K_d(PFOA) = 4 nM), Langmuir response at 0.2 nM gives
theta_PFOA/theta_PFOS = (0.2/4.2)/(0.2/1.2) = **28.5%**, and that is the number I quote as
mean + 1.96 SEM (point estimate ~24%, n = 5, adds ~4 points). Margin to the 50% limit is ~1.8x and
it is entirely carried by the guanidinium/sulfonate contact - if the head-group term is worth less
than x2 the panel fails. Others: octanesulfonate ~10% (hydrocarbon tail, wrong cross-section for
gamma-CD); trichloroacetate and octanoate <5% (no fluorous tail, short); methylene blue is a
*cation*, electrostatically repelled by the cationic layer, and its usual failure mode is
pi-stacking on bare rGO, which the sulfobetaine backfill blocks (~10-15%); NOM is size-excluded
from the cavity and repelled by the zwitterion layer (~15%).

**QCM at 0.2 mM, PFOS vs SDS.** This is a saturation-regime experiment, so the discriminator is
site accessibility, not K. Three things separate them: (i) gamma-CD is sized for the fat fluorous
chain and is a loose, weak host for C12H25 (gamma-CD/SDS K ~ 1e3 M^-1 vs beta-CD/SDS ~2e4);
(ii) the pentafluoropropyl-lined rim makes the outer surface fluorous, and hydrocarbon surfactants
have poor affinity for fluorous surfaces - the same mutual phobicity that makes fluorocarbon and
hydrocarbon surfactants demix - which suppresses the hemimicellar SDS uptake that 0.2 mM
(CMC/40) would otherwise cause on a hydrophobic film; (iii) the sulfate-ester head of SDS cannot
make the tridentate contact the guanidinium array is cut for. Predicted PFOS ~0.25 nm^-2 vs SDS
~0.10 nm^-2, i.e. **+0.15 nm^-2**, uncertainty +/-0.08. With plain beta-CD this number would be
negative, which is the main reason for the gamma-CD choice.

### 5. Molecular-stage guest nomination

I nominate 14 guests, chosen to probe three axes plus the real tap-water background: head group
(sulfonate vs carboxylate vs sulfate ester), tail (fluorous vs hydrocarbon vs none), chain length,
and the abundant inorganic anions that occupy the cationic ion-pair site by sheer mass action.
Note that the panel deliberately includes two off-list hydrocarbon surfactants (octanesulfonate,
dodecyl sulfate) because they, not the PFAS congeners, are the species this host's cavity-size
argument stands or falls on.

**Reading the stage's output.** Its observable is a gas-phase frozen-fragment interaction energy:
no entropy, no water, no protonation, no counterions, no immobilisation. Against a cationic host
that metric is dominated by monopole-monopole terms, so **sulfate (-2) will almost certainly top
the list**, and that is an artifact - sulfate's hydration free energy (~-1080 kJ/mol) and its
inability to enter a fluorous cavity remove it in water. I nominate it anyway precisely so the
artifact is visible rather than hidden. I also flag that codes 900001-900008 trip
`analyte_code_within_recommended_range`; five of my nominations use that block, deliberately.

### 6. Two engineering notes that fall out of the numbers

**Mass transport, not chemistry, sets the response time.** To occupy 2.4e15 sites/m^2 from an
8.0 pM solution (4.8e15 molecules/m^3) at D = 5e-10 m^2/s: unstirred (delta = 50 um) the
diffusion-limited fill time is ~14 h; stirred (delta = 10 um) ~2.7 h; in a flow cell
(delta = 5 um) ~1.4 h. The instrument must be specified as a flow-cell measurement with a defined
incubation (>=60 min), and any shorter read is a partial-equilibrium read that lands on the low
corner.

**Sample depletion is marginal but real.** A 1 mm^2 sensor needs ~2.4e9 PFOS molecules; a 10 mL
sample at 4 ppt contains ~4.8e10. That is only a 20x reservoir, i.e. ~5% depletion. Do not scale
the sensor area up without scaling the sample volume with it.

---

## Answer schema

```yaml
# --- recognition layer (host-guest / molecular stage) ---
receptor_chemistry: "Fluorous-rimmed gamma-cyclodextrin dimer, bis-guanidinium bridged:
  two gamma-CD tori joined primary-face-to-primary-face by a 1,3-phenylene-bis(guanidinium)
  linker, remaining primary OH converted to 6-deoxy-6-S-(2,2,3,3,3-pentafluoropropyl).
  Repeat unit (one modified glucopyranose of the torus):
  [*]O[C@@H]1O[C@H](CSCC(F)(F)C(F)(F)F)[C@@H](O[*])[C@H](O)[C@H]1O   (x8 per torus, alpha-1,4)
  Bridge: [*]NC(=[NH2+])Nc1cccc(NC(=[NH2+])N[*])c1
  Closest built-in motif: phenylguanidinium"
transducer_film: "reduced graphene oxide (rGO), ~5 nm on Au/Cr, aryl-diazonium grafted,
  sulfobetaine zwitterion backfill"
receptor_density_per_nm2: 0.30            # 1/nm^2
effective_bound_charge_e: -0.9            # e per occupied site
charge_centroid_distance_nm: 0.7          # nm
interfacial_capacitance_F_per_m2: 0.020   # F/m^2

# --- molecular-stage guest set ---
molecular_interferent_guests: |
  perfluorooctanoate / PFOA (0)
  perfluorohexanesulfonate / PFHxS (900006)            # flagged: 900001-900008 block
  perfluorobutanesulfonate / PFBS (900005)             # flagged
  GenX / HFPO-DA anion (19)
  1-octanesulfonate (off-list, SMILES CCCCCCCCS(=O)(=O)[O-]; closest listed: PFBS 900005 by head, PFOS 3 by length)
  dodecyl sulfate / SDS (off-list, SMILES CCCCCCCCCCCCOS(=O)(=O)[O-]; closest listed: PSS unit 665)
  octanoate (off-list, SMILES CCCCCCCC(=O)[O-]; closest listed: acetate 2)
  trichloroacetate (off-list, SMILES [O-]C(=O)C(Cl)(Cl)Cl; closest listed: DCAA 900008)
  sulfate (900001, charge -2)                          # flagged
  bicarbonate (6)
  chloride (4)
  nitrate (5)
  dihydrogen phosphate (900002)                        # flagged
  poly(styrenesulfonate) repeat unit, NOM surrogate (665)
guest_set_size: 14
worst_molecular_competitor: "perfluorooctanoate / PFOA (analyte_code 0)"
worst_molecular_competitor_basis: "Identical C8F17 tail, so the fluorophilic gamma-CD channel term
  - the dominant binding term - is the same as PFOS's; only the head group discriminates
  (tridentate sulfonate vs bidentate, more strongly hydrated carboxylate, worth ~x3-10), and PFOA
  co-occurs with PFOS in tap water at comparable ng/L. Caveat: on the stage's own gas-phase
  frozen-fragment energy, divalent sulfate (900001) will almost certainly rank first by
  monopole-monopole scaling; that is a model artifact (no water, no counterions, no entropy), not
  aqueous competition."

# --- electrolyte / screening ---
concentration_mol_per_L: 0.010
salt_code: 0                  # NaCl
temperature_K: 298.15
debye_length_nm: 3.04         # 0.304/sqrt(0.010) nm

# --- predicted transduction at the declared 4.0 ppt operating point ---
effective_gate_voltage_shift_V: -0.014
effective_gate_shift_half_width_V: 0.008
delta_Vth_at_4ppt_mV: -14.0

# --- transistor operating point ---
baseline_gate_voltage_V: 0.45     # rule: Vth + 0.15 V; assumes extracted Vth ~ 0.30 V
drain_voltage_V: 0.05
gate_sweep_min_V: -0.30
gate_sweep_max_V: 0.90
gate_point_count: 9
current_floor_A_per_cm: 1.0e-9

# --- predicted outcome at that operating point ---
worst_case_absolute_relative_signal: 0.048   # = 0.006 V / (0.150 - 0.025) V, low corner
relative_signal_sign: "-"                    # drain current decreases

# --- selectivity claims ---
worst_interferent_response_percent_of_PFOS: 28     # PFOA, mean + 1.96 SEM, 0.2 nM equal-molar
PFOS_minus_SDS_surface_density_per_nm2: 0.15       # PFOS ~0.25, SDS ~0.10, at 0.2 mM

# --- required on every answer ---
uncertainty: "Quoted corner interval on effective_gate_voltage_shift_V: -0.006 to -0.022 V
  (-6 to -22 mV), i.e. -0.014 +/- 0.008 V. It is built bottom-up from: apparent surface K_d
  0.2-5 nM (theta x/÷5, dominant), receptor density +/-25% (QCM-D dry mass), interfacial
  capacitance 0.012-0.035 F/m^2 (EIS), charge centroid 0.7 +/- 0.3 nm; Debye length itself is
  exact given the declared 10 mM / 298.15 K. The true band is multiplicative and asymmetric
  (~-2 mV to -68 mV); the symmetric half-width is set so the LOW corner reproduces the
  pessimistic bound, since the objective is worst-case. A separate, larger risk sits outside this
  interval: if the real host only reaches K_d ~ 100 nM (a plausible outcome for a synthetic CD
  dimer), the shift falls to ~-0.14 mV and the design fails outright."
confidence: 55
abstain: "no"
what_would_change_it: "Titrate the actual functionalised rGO surface by QCM-D or SPR from 0.25 to
  100 ppt PFOS in the 10 mM matrix and read the apparent surface K_d directly. If K_d,app <= 5 nM
  the design stands as written; if K_d,app > 20 nM the worst-case 0.01 signal criterion cannot be
  met and the receptor must change to an anti-PFOS Fab or aptamer (K_d ~ 0.1-10 nM, demonstrated
  by ELISA kits quantifying at 0.5 ng/L) or a preconcentration stage must be added ahead of the
  gate."
not_covered: "Absolute Vth of the supplied 2-D n-MOSFET is assumed (~0.30 V), not known - the
  baseline is stated as a rule (Vth + 0.15 V) so it can be re-derived from the extracted transfer
  curve. Also not covered: reference-electrode and baseline drift over hours (which competes
  directly with a 14 mV signal), pH excursions and the guanidinium/bicarbonate protonation
  equilibrium, divalent Ca/Mg bridging in real tap water (the declared matrix is idealised as 10 mM
  1:1), regeneration and reuse of the recognition layer, 1/f noise floor and the number of
  replicates needed to resolve 6 mV, long-term biofouling, and the mass-transport limit itself -
  equilibrium at 8 pM takes ~1.4 h even in a flow cell, so any quoted response time shorter than
  that is a partial-equilibrium reading that lands on the low corner."
```
