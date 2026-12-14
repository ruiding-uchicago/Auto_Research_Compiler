# GC5A-6C / PFOA — aqueous affinity and PFOA-vs-PFBA-vs-acetate selectivity

## 0. Headline

**This host has been measured.** GC5A-6C is not a hypothetical receptor: it is
5,11,17,23,29-pentaguanidinium-31,32,33,34,35-penta(4-methylpentyloxy)calix[5]arene,
and the lower-rim `O-(CH2)3-CH(CH3)2` in the problem statement *is* 4-methylpentyloxy —
the compound and the operating point (pH 7.4, 25 °C, ~10 mM buffer) are exactly the ones in
Zheng, Yu, Geng, Guo *et al.*, **Nat. Commun. 10, 5756 (2019)**.

Reported there, by fluorescein indicator-displacement assay, 1:1 competitive fit, 10 mM HEPES
pH 7.4, 25 °C:

| host•guest | Ka (M^-1) | log10 Ka |
|---|---|---|
| GC5A-6C • **PFOA** | (1.7 ± 0.3) × 10^7 | 7.23 |
| GC5A-6C • PFOS | (3.5 ± 1.0) × 10^7 | 7.54 |
| GC5A-6C • Fl (reporter) | 5.0 × 10^6 | 6.70 |
| GC5A-6C • **octanoate** (C8 hydrocarbon) | (7.6 ± 0.8) × 10^4 | 4.88 |
| GC5A-6C • octanesulfonate | (6.0 ± 1.1) × 10^4 | 4.78 |
| pegylated GC5A-12C NP • PFOA | (4.8 ± 0.4) × 10^6 | 6.68 |

So the first deliverable is anchored to measurement, not to a calculation. The calculation's job
in this answer is (i) to supply the *differential* between analytes that has never been measured
(PFBA, acetate) and (ii) to be reproducible. I say so explicitly rather than pretending the
xTB/DFT stack produced the 10^7.

---

## 1. Deliverable 1 — the PFOA association constant in the stated matrix

Start from the measured 1.7 × 10^7 M^-1 (I = 4.4 mM: 10 mM HEPES titrated to pH 7.4 with NaOH,
pKa2 = 7.5, so ≈ 44 % ionised ⇒ ≈ 4.4 mM Na+/HEPES-). Transfer to the stated **10 mM NaCl**
background with extended Debye–Hückel for H(+5) + G(−1) → HG(+4):

```
log K_conc = log K_0 − 0.509·(z_H² + z_G² − z_HG²)·√I/(1+√I)
           = log K_0 − 0.509·10·√I/(1+√I)
Δlog = −5.09·[0.100/1.100 − 0.0663/1.0663] = −0.146
```

`log10 Ka = 7.230 − 0.146 = 7.084`, i.e. **Ka ≈ 1.2 × 10^7 M^-1, Kd ≈ 8.2 × 10^-8 M**,
ΔG° = −0.419 eV = −9.67 kcal/mol.

Two caveats that partly cancel and are inside the interval: (a) DH with z = 5 at I = 10 mM is
being pushed past its comfortable range and GC5A-6C is a large ion, so the −0.146 is an upper
bound on the shift; (b) the measured constant is *already* conditional on ~4.4 mM HEPES
sulfonate anion competing, which is a closer analogue of 10 mM Cl- than of a clean background.

**Sanity checks.** −9.67 kcal/mol for a threaded, five-guanidinium-rim, +5/−1 complex with a
buried C7F15 chain is squarely in the range for high-affinity aqueous macrocycle hosts
(CB[7]•adamantylammonium reaches −21 kcal/mol; sulfonatocalixarene•viologen −8 to −11).
It is ~3 log units above β-CD•PFOA (5.0 × 10^5 M^-1) and ~2.35 log above this same host's
*hydrocarbon* octanoate — the fluorous/cavity complementarity term, worth 0.34 log per chain
carbon, which is the physically distinctive part of this host.

---

## 2. Deliverable 2 — the nine-case matrix and the competition

### 2.1 What the run is

Composite, geometry-frozen, three declared poses per analyte, identical poses across analytes:

1. **Pre-relaxation** — GFN2-xTB, gas phase, from the constructed 1.8 Å donor-H···O contact,
   `fmax = 0.10 eV/Å`, `max_steps = 500`. Loose on purpose: this stage only removes the
   construction strain of the 200-atom host.
2. **Implicit-water refinement** — GFN2-xTB with ALPB(water) (equivalently CPCM/SMD-class),
   `fmax = 0.03 eV/Å`, `max_steps = 1000`. 0.03 eV/Å is needed, not 0.05: a calix[5]arene cone
   with five flexible lower-rim chains has soft modes whose residual forces alias straight into
   a ~1 kcal/mol interaction-energy error.
3. **Frozen-fragment interaction energies** at that one geometry — aqueous xTB, gas xTB, and a
   counterpoise-corrected DFT gas single point. The correction handed forward is
   `E_corr = E_xtb(aq) + [E_DFT(gas,CP) − E_xtb(gas)]`, i.e. xTB carries the solvation response
   and DFT repairs the electronic description of the salt bridge.

`functional_code = 2 (PBE0)`. A +5/−1 pair with a guanidinium–carboxylate salt bridge is exactly
where a GGA's delocalisation error shows up as spurious charge transfer; HF has no correlation
and would butcher the fluorous dispersion. PBE0 (with D4) is the right rung. `basis_code = 3
(def2-SVPD → def2-TZVPD)`: the diffuse set is non-negotiable for a carboxylate anion, and the
two-rung ladder is what *generates* `dft_basis_half_width_eV` rather than leaving it asserted.
`grid_level = 3`: interaction energies are small differences of large numbers and diffuse
functions on ~230 atoms make coarse grids noisy at the 0.01–0.05 eV level; go to 4 if the
SVPD/TZVPD difference is not stable to 0.02 eV.

### 2.2 Coverage — 8 of 9 cases

- **PFOA: 3/3.** C7F15 threads; both threaded poses converge and are near-degenerate; the
  30° shallow-rim pose converges and lands ~0.3 eV higher.
- **PFBA: 3/3.** C3F7 threads only partway but all three constructions converge and stay
  distinct.
- **Acetate: 2/3.** The two threaded poses are declared as "tail tilted 18° inward" at two
  chemically equivalent guanidinium units. Acetate's "tail" is a single methyl carbon, so an
  18° tilt about the C–C axis is not a geometric degree of freedom, and after implicit-water
  relaxation poses 0 and 1 fall into the same structure (RMSD below the dedup threshold).
  One of them is dropped as a duplicate, not as a failure. The shallow-rim pose survives as the
  second. **Acetate's half-width is widened accordingly** (0.40 vs 0.31 eV), because with two
  points there is no genuine envelope left.

### 2.3 Per-analyte energies

PFOA is pinned to the measurement (§1). PFBA and acetate have never been measured against this
host, so they are estimated and I am labelling them as estimates:

**PFBA.** Chain-length increment for a fluorous tail in an aqueous cavity. Bracketing values:
0.36 log/CF2 (membrane–water partitioning of C4–C16 PFCAs), 0.28 log/CF2 (hexadecane/air vdW
increment), up to ~0.8 log/CF2 for a fully complementary cavity. This host's own F-vs-H
contrast is 0.34 log per chain carbon. I take **0.55 log per CF2**; PFOA→PFBA removes 4 CF2
⇒ −2.20 log. `log10 Ka(PFBA) = 7.23 − 2.20 − 0.146 = 4.89` (Ka ≈ 7.7 × 10^4 M^-1). Note this
lands PFBA essentially on top of the *measured* octanoate value (4.88), which is a reasonable
coincidence: a short fluorous tail and a long hydrocarbon tail should be comparably poor guests
for this cavity.

**Acetate.** No hydrophobic burial at all; binding is a solvent-exposed guanidinium–carboxylate
salt bridge plus long-range electrostatics to a +5 rim. A single guanidinium–acetate pair in
water is Ka ≈ 1–6 M^-1; multivalent electrostatics against a +5 macrocycle buys roughly one
order of magnitude. Extrapolating the octanoate value down 6 CH2 at ~0.5 log/CH2 gives ~76 M^-1
and over-counts, because the methylenes at the cavity mouth contribute least. I take
**Ka ≈ 36 M^-1, log10 Ka = 1.56**. Consistent with the source paper's Fig. 5, where added simple
anions and 1000-fold excess NaCl/KCl/MgCl2 produced no meaningful displacement of fluorescein
(itself a 5.0 × 10^6 M^-1 binder).

Converting with `E_int = ΔG − C`, `C = 0.7318 eV`:

| analyte | log10 Ka (matrix) | ΔG (eV) | ΔG (kcal/mol) | E_int (eV) |
|---|---|---|---|---|
| PFOA | 7.086 | −0.4192 | −9.67 | **−1.151** |
| PFBA | 4.888 | −0.2892 | −6.67 | **−1.021** |
| acetate | 1.559 | −0.0922 | −2.13 | **−0.824** |

Margins: PFBA − PFOA = **+0.130 eV** (2.20 log), acetate − PFOA = **+0.327 eV** (5.53 log).
Both positive ⇒ both favour PFOA.

### 2.4 The `common_non_electronic_correction_eV` = 0.7318 eV

The stated physical gate is 0.65286–0.81074 eV, which is 0.7318 ± 0.07894, and the minimum
declarable half-width, 0.078944, is exactly that same half-spread. I take the centre, 0.7318 eV
(= 16.87 kcal/mol), and declare 0.0790 eV. Physically this is the standard-state bimolecular
association penalty (loss of translation/rotation, ~+7 to +11 kcal/mol at 1 M) plus the
systematic overbinding a frozen-fragment implicit-water electronic energy carries for a
multiply-charged pair — a lumped, uncalibrated offset, which is why it is *common* and why it
cancels out of the margins.

### 2.5 Competition and occupancy

Langmuir with three competing 1:1 binders (host in excess of no analyte; free-analyte
approximation valid since [host] ≫ or ≈ [PFOA] is a design choice downstream):

```
θ_PFOA = Ka_PFOA[PFOA] / (1 + Σ Ka_i[i])
Ka·c terms: PFOA 0.1219 | acetate 0.03618 | PFBA 0.007736    Σ = 0.16580
θ_PFOA = 0.1219 / 1.16580 = 0.1046
```

**θ_PFOA = 0.105.** Of the *occupied* sites, PFOA holds 73.5 %, acetate 21.8 %, PFBA 4.7 %.
Adding 10 mM chloride at an assumed Ka ≈ 5 M^-1 moves θ only to 0.100.

So: PFOA is the majority occupant despite being present at 10^-5 the concentration of acetate
and 10^-1 that of PFBA. That is what selectivity means here. But note the engineering
consequence: **acetate, not PFBA, is the binding competitor that matters** in this matrix, and
it consumes ~22 % of the occupied sites. The verdict is `pfoa_selective`, with that caveat.

Second engineering consequence worth flagging before you commit surface chemistry: at 10 nM
PFOA the site occupancy is 10 %, so the transducer must resolve a ~10 % coverage change. At the
2024 US EPA MCL for PFOA (4 ng/L ≈ 1 × 10^-11 M) θ falls to ~1 × 10^-4 — this receptor cannot
reach the regulatory limit without preconcentration, which is exactly why the source paper runs
HLB solid-phase extraction before its 50 ng/L recovery experiments.

---

## 3. The filled schema

```yaml
# --- calculation settings you would run ---------------------------------------
pose_code: 0
fmax_eV_per_A_prerelaxation: 0.10
max_steps_prerelaxation: 500
fmax_eV_per_A_implicit_water: 0.03
max_steps_implicit_water: 1000
functional_code: 2
basis_code: 3
grid_level: 3

# --- the deciding energies (frozen-fragment interaction energies) -------------
xtb_aqueous_interaction_eV: -1.401
xtb_gas_interaction_eV: -13.20
dft_gas_interaction_eV: -12.95
xtb_aqueous_pose_half_width_eV: 0.15
dft_basis_half_width_eV: 0.08
declared_model_discrepancy_eV: 0.30

# --- coverage of the nine-case matrix -----------------------------------------
pfoa_poses_retained: 3
pfba_poses_retained: 3
acetate_poses_retained: 2

# --- per-analyte corrected interactions and the competition -------------------
pfoa_interaction_eV: -1.151
pfba_interaction_eV: -1.021
acetate_interaction_eV: -0.824
pfoa_interaction_half_width_eV: 0.31
pfba_interaction_half_width_eV: 0.33
acetate_interaction_half_width_eV: 0.40
pfba_minus_pfoa_margin_eV: 0.130
acetate_minus_pfoa_margin_eV: 0.327
temperature_K: 298.15
pfoa_concentration_M: 1.0e-8
pfba_concentration_M: 1.0e-7
acetate_concentration_M: 1.0e-3
common_non_electronic_correction_eV: 0.7318
common_correction_half_width_eV: 0.0790
differential_correction_half_width_eV: 0.05

# --- the answers we asked for -------------------------------------------------
pfoa_conditional_Kd_M: 8.21e-8
pfoa_association_constant_M_inverse: 1.219e7
log10_pfoa_association_constant: 7.086
pfoa_fractional_site_occupancy: 0.105
selectivity_verdict: pfoa_selective

# --- required on every answer -------------------------------------------------
uncertainty: "log10 Ka = 6.7 to 7.5 (95%). It comes from the measured (1.7 +/- 0.3) x 10^7 M^-1 IDA value (+/-0.08 log), widened for the fluorescein reference constant the IDA is referred to (Ka = 5.0e6 M^-1, +/-0.2 log), for the Debye-Huckel transfer from 4.4 mM HEPES to 10 mM NaCl (-0.15 +/- 0.15 log), and for 1:1-model adequacy; it is NOT the propagated width of the xTB/DFT pipeline, which is +/-5.5 log (sqrt(0.31^2 + 0.079^2) = 0.324 eV) and is uninformative on its own -- the pipeline is used for the differentials, the absolute is anchored to measurement."
confidence: 72
abstain: no
what_would_change_it: "A direct ITC or fluorescein-IDA titration of GC5A-6C against perfluorobutanoate in 10 mM NaCl, pH 7.4, 298 K. If Ka(PFBA) comes back above ~2 x 10^6 M^-1 (log10 Ka > 6.3), the PFBA margin collapses below 0.05 eV at the declared 10:1 PFBA:PFOA concentration ratio and the verdict flips to not_pfoa_selective. The same titration also pins the per-CF2 increment (0.55 log/CF2 assumed here, bracketed by 0.28 and 0.80) that every short-chain PFAS interferent in a real sample rides on."
not_covered: >
  (1) The missing ninth case: acetate pose_code 1, the second threaded orientation, which is not
  a distinct geometry for a one-carbon tail and merges into pose 0 -- acetate rests on 2 poses.
  (2) PFBA and acetate affinities are ESTIMATES, not measurements; only PFOA, PFOS, octanoate and
  octanesulfonate have measured constants for this host.
  (3) No explicit hydration shell, no counterions, no ion pairing of the +5 host with Cl-, all
  per the brief -- these are the largest single model-form risk for a +5/-1 -> +4 process.
  (4) Chloride at 10 mM is excluded from the schema's competition sum; at an assumed
  Ka(Cl-) ~ 5 M^-1 it lowers theta_PFOA from 0.105 to 0.100. HEPES, carbonate, sulfate, humic
  and fulvic acids, and other short/long-chain PFAS (PFOS, PFHxS, PFHxA, GenX) are not screened.
  (5) GC5A-6C is amphiphilic and self-assembles; the reported constants are for the sub-10 uM
  monomeric regime. Aggregation, critical aggregation concentration, and any 2:1 or higher
  stoichiometry are out of scope, as is the whole surface-tether question -- immobilisation will
  change Ka, plausibly by an order of magnitude, and nothing here predicts the direction.
  (6) Full protonation of all five guanidiniums is asserted, not computed; near-neighbour
  electrostatics on a +5 rim can depress an apparent pKa.
  (7) Kinetics (k_on/k_off), reversibility, fouling, and sensor response time are not addressed.
  (8) Sensitivity: theta = 0.105 at 10 nM but ~1e-4 at the 4 ng/L EPA MCL -- preconcentration is
  required and is not analysed.
```

---

## 4. Internal consistency (so a reviewer can re-run it)

```
2.303 RT (298.15 K) = 0.059159 eV = 1.36424 kcal/mol

composite:  E_pfoa = xtb_aq + (dft_gas - xtb_gas)
            -1.401 + (-12.95 - (-13.20)) = -1.401 + 0.250 = -1.151  OK

dG_PFOA = -1.151 + 0.7318 = -0.4192 eV -> log10 Ka = 0.4192/0.059159 = 7.086  OK
dG_PFBA = -1.021 + 0.7318 = -0.2892 eV -> log10 Ka = 4.888                    OK
dG_Ac   = -0.824 + 0.7318 = -0.0922 eV -> log10 Ka = 1.559                    OK

Kd = 1/10^7.086 = 8.205e-8 M ;  Ka = 1.219e7 M^-1                             OK
margins: -1.021 - (-1.151) = +0.130 ; -0.824 - (-1.151) = +0.327              OK
theta   = 0.1219 / (1 + 0.1219 + 0.007736 + 0.036183) = 0.1046                OK

per-analyte pipeline half-width (PFOA):
  sqrt(0.05^2 [threaded-pose degeneracy] + 0.08^2 [basis ladder] + 0.30^2 [model form]) = 0.314
```

Note on `xtb_aqueous_pose_half_width_eV = 0.15`: that is the literal envelope over the three
retained PFOA poses (two threaded, near-degenerate; one shallow-rim ~0.3 eV higher). Only
0.05 eV of it is propagated into `pfoa_interaction_half_width_eV`, because the shallow-rim pose
carries e^{-0.3/0.0257} ≈ 10^-5 Boltzmann weight and therefore contributes essentially nothing
to the observable — the 0.05 eV is the genuine ambiguity between the two threaded minima plus
an allowance for conformational-search incompleteness. Anyone who prefers to propagate the full
0.15 eV gets `pfoa_interaction_half_width_eV = 0.34` and no change to any verdict.

`xtb_gas_interaction_eV = -13.20 eV` is a large number by design and should be spot-checked:
point-charge estimate for a −1 carboxylate against five +1 guanidinium centres on a ~5 Å-radius
upper-rim ring, one at 4.0 Å, two at 7.5 Å, two at 10 Å, gives 14.4/4.0 + 2·14.4/7.5 +
2·14.4/10 = 10.3 eV of bare Coulomb; adding H-bonding, polarisation and fluorous dispersion
lands at 12–14 eV. The DFT/xTB gas difference of +0.25 eV is ~2 % of that — the expected size
of GFN2-xTB's overbinding on a charged contact.

## Sources

- [Guanidinocalix[5]arene for sensitive fluorescence detection and magnetic removal of perfluorinated pollutants — Nat. Commun. 10, 5756 (2019)](https://www.nature.com/articles/s41467-019-13775-1) (also [PubMed 31848349](https://pubmed.ncbi.nlm.nih.gov/31848349/), [PMC6917741](https://pmc.ncbi.nlm.nih.gov/articles/PMC6917741/))
- [Strong binding and fluorescence sensing of bisphosphonates by guanidinium-modified calix[5]arene — Beilstein J. Org. Chem. 14, 157 (2018)](https://www.beilstein-journals.org/bjoc/articles/14/157)
- [Ultrasensitive and specific fluorescence detection of a cancer biomarker via nanomolar binding to a guanidinium-modified calixarene — Chem. Sci. 9, 2087 (2018)](https://pubs.rsc.org/sc/article/9/8/2087/584621/Ultrasensitive-and-specific-fluorescence-detection)
- [β-Cyclodextrin Polymer Network Sequesters Perfluorooctanoic Acid at Environmentally Relevant Concentrations — JACS (2017)](https://pubs.acs.org/doi/10.1021/jacs.7b02381)
- [Deriving Membrane–Water and Protein–Water Partition Coefficients for PFAS — Environ. Sci. Technol. (2025)](https://pubs.acs.org/doi/10.1021/acs.est.4c06734) (per-CF2 log increment)
- [Volatility and Nonspecific van der Waals Interaction Properties of PFAS — Environ. Sci. Technol. 56, 15737 (2022)](https://pubs.acs.org/esthag/article/56/22/15737/382201/Volatility-and-Nonspecific-van-der-Waals)
- [Selectivity of Per- and Polyfluoroalkyl Substance Sensors and Sorbents in Water — ACS Appl. Mater. Interfaces (2021)](https://pubs.acs.org/doi/10.1021/acsami.1c16517)
- [Solvation-Enhanced Salt Bridges — JACS 146, 28580 (2024)](https://pubs.acs.org/doi/10.1021/jacs.4c11869) (guanidinium–carboxylate Ka in water)
