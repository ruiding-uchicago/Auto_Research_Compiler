# Answer: sweat-chloride triage readout

## Reasoning summary

**The step being resolved.** Both decision points contain chloride at a fixed 2:1 ratio
(60/30 mM). The electrode arm is Nernstian in chloride *activity*, so its response is capped
near S·log10(2) ≈ 17.8 mV and is actually *smaller* than that, because activity coefficients
fall with ionic strength and compress the step. The ISFET arm is not logarithmic: it converts
an occupancy change of a surface-tethered receptor into charge, and its ceiling is set by
qN/C, which for the declared process is (1.602e-19 C)(0.5e18 m^-2)/(0.2 F/m^2) = 400 mV per
unit occupancy. That headroom is what decides the architecture.

**Electrolyte background.** Sweat chloride rides on an essentially NaCl background, and NaCl
is on the solver's list, so `electrolyte_background = NaCl` (code 0). KCl would be numerically
equivalent for both arms; CaCl2 triples the ionic strength (I = 0.09/0.18 M), which (i) trips
the solver's I > 0.1 envelope check at the high point, (ii) compresses the electrode's activity
step further, and (iii) halves-ish the Debye length and screens the ISFET charge harder.
Na2SO4 contains no chloride at all — neither arm would see the analyte. NaCl keeps both runs
clean (I = 0.030 and 0.060 M, both under the 0.1 mol/L envelope).

**Electrode arm (NaCl).** Nernst slope at 298.15 K: RT·ln10/F = 59.16 mV/decade; for an anion
the indicator electrode moves as E = E0 − S·log10(a_Cl). Davies-equation single-ion/mean
activity coefficients: γ(I=0.03) = 0.850, γ(I=0.06) = 0.811 (matches tabulated NaCl γ± 0.85/0.81).
ΔE = −59.16·log10[(60·0.811)/(30·0.850)] = −16.6 mV across the step (potential falls as
chloride rises). Magnitude 16.6 mV — below the ideal 17.8 mV because of activity compression.

**ISFET arm.**
- *Kd:* the occupancy step θ(c2) − θ(c1) with θ = c/(c+Kd) is maximised at the geometric mean,
  Kd = √(30·60) = 42.4 mM, giving θ: 0.414 → 0.586, Δθ = 0.172. (Folding in Debye screening
  shifts the optimum only to ~52 mM and buys ~0.6 mV; folding in activity instead of
  concentration shifts it to ~35 mM and the surface is flat — 42.4 mM is the robust choice.)
- *Centroid:* the bound charge sits in the electrolyte and is screened by the double layer,
  roughly as exp(−x/λ_D) with λ_D = 1.76 nm at 30 mM and 1.24 nm at 60 mM. Screening only
  hurts (and hurts the high point more, since λ_D shrinks with concentration), so the centroid
  goes to the closest position the tether chemistry allows: 0.3 nm. (At the far end, x = 3 nm,
  differential screening actually inverts the sign and leaves only ~9 mV — the short tether is
  not a marginal preference, it is decisive.)
- *Response:* unscreened ceiling qNΔθ/C = 68.7 mV; with exp(−x/λ_D) screening at x = 0.3 nm,
  Δψ = (qN/C)·[θ2·e^(−0.3/1.24) − θ1·e^(−0.3/1.76)] = −44.4 mV (negative because each bound
  chloride delivers −1 e). Using chloride activity rather than concentration in the binding
  isotherm gives −41.3 mV. I quote −44 mV as the point estimate; the plausible model band is
  −(35–69) mV depending on how the solver treats screening.

**Decision.** Both arms are negative-going. On magnitude the ISFET wins ~44 mV vs ~16.6 mV, a
margin of ~28 mV, and even the most pessimistic screening treatment leaves it comfortably ahead
of the electrode's hard Nernstian cap. Choose the receptor ISFET.

**Sign bookkeeping for `margin_mV`.** The objective is the size of the differential response;
since both signed responses are negative-going under the schema's "positive = rises with
chloride" convention, `margin_mV` is reported as |selected| − |rejected| = 44.4 − 16.6 = 27.8 mV.
(A literal signed subtraction of the two negative numbers would be −27.8 mV and would misstate
which arm is bigger.)

## Filled schema

```yaml
readout: receptor_isfet

# --- electrolyte, as passed to the aqueous-electrolyte solver -------------------
electrolyte_background: NaCl
closest_listed_salt: NaCl
salt_code: 0
concentration_low_mol_per_L: 0.030
concentration_high_mol_per_L: 0.060
temperature_K: 298.15

# --- receptor / ISFET arm ------------------------------------------------------
charge_centroid_nm: 0.3
kd_mM: 42.4
receptor_density_per_nm2: 0.5
interfacial_capacitance_F_per_m2: 0.2
bound_charge_e: -1

# --- predicted responses across the 30 -> 60 mmol/L step -----------------------
isfet_response_mV: -44.4
electrode_response_mV: -16.6
nernst_slope_mV_per_decade: -59.16
selected_response_mV: -44.4
margin_mV: 27.8

# --- required on every answer --------------------------------------------------
uncertainty: "margin_mV in [13, 52] mV: the electrode arm is tight (16.6 +/- 1 mV, activity-model
  choice only), while the ISFET arm spans ~30-69 mV depending on the double-layer screening
  treatment (unscreened sheet-charge 68.7 mV; exponential Debye screening at 0.3 nm gives 44.4 mV;
  activity-based binding 41.3 mV; stronger nonlinear-PB/site-binding screening could take
  another ~25%). Both runs sit at I <= 0.06 M, below the solver's ~0.1 mol/L ionic-strength
  envelope, so no warned runs."
confidence: 78
abstain: no
what_would_change_it: "A measured ISFET differential response below ~17 mV across the 30->60 mM
  NaCl step on a prototype with the declared 0.5 nm^-2 / 0.2 F/m^2 stack (i.e. double-layer
  screening plus counter-ion condensation eating >75% of the 68.7 mV sheet-charge ceiling)
  would flip the choice to the ion-selective electrode."
not_covered: "Drift, biofouling, reference-electrode stability, pH/temperature cross-sensitivity,
  receptor selectivity against bicarbonate/lactate, real multi-ion sweat matrix (only the binary
  NaCl idealisation is evaluated), and any nonlinear Poisson-Boltzmann or Stern-layer correction
  beyond the exponential Debye screening factor used for the centroid at 0.3 nm."
```
