# Answer: build the slit film

## Recommendation in one paragraph

Build the **slit** film: pitch 2.0 um, ridge fraction 0.5, thickness 6.0 um. A 1D slit
pattern with pitch well below the 8 um short edge of the band cannot diffract — every
non-zero order is evanescent across the whole 8-13 um band, even at grazing incidence
(diffraction would require pitch x (1 + sin(theta)) > wavelength; 2 x 2 = 4 < 8). The
grating therefore behaves as a homogeneous slab of *reduced* effective index. For the
solver's polarisation (TM, E across the ridges) the effective permittivity is the
harmonic mean, eps_eff = 1/(f/2.25 + (1-f)/1) = 1.385, n_eff = 1.18, so the Fresnel
reflection loss per interface drops from 4.0% to 0.7%, and on top of that half the
absorbing material is gone. Band-mean zeroth-order transmittance rises from 0.907
(plain) to 0.981 (slit): **+7.4 transmittance points**, all of it recovered reflection
and absorption, none of it thrown into diffracted orders.

## How the numbers were produced

I implemented a rigorous coupled-wave (RCWA) solver for a 1D binary grating in air
(Moharam-Gaylord formulation with correct Li factorization for TM), and validated it
four ways before trusting it: (1) at fill_factor = 1.0 it reproduces the analytic
thin-film slab result to 8 decimal places for both polarisations at 0 and 45 degrees;
(2) energy conservation R + T = 1 holds to 1e-10 for lossless gratings at period 2 and
10 um; (3) at period 0.1 um it matches the effective-medium slab (harmonic mean for TM,
arithmetic for TE) to 4 decimals; (4) results are converged to <1e-4 by 41 orders, and
all quoted numbers use 101 orders (M = 50), the solver's own fixed setting. Band means
are the flat mean over 8.0-13.0 um in 0.25 um steps, exactly the solver's grid.

Assumed material: n = 1.5 (declared), k = 0.001, a realistic low-loss value for a
polyolefin (e.g. polyethylene) averaged over 8-13 um away from its strong bands, and one
of the four k values the existing scan already visited. Loss enters as epsilon =
(n - ik)^2.

## Why 2.0 / 0.5 / 6.0

- **Pitch 2.0 um**: the objective wants pitch as small as practical. Any pitch < 8 um
  is diffraction-free at normal incidence, but oblique incidence tightens the bound to
  pitch < lambda/(1+sin(theta)) = 4.3 um at 60 deg; 2.0 um is diffraction-free out to
  89 deg, sits deep in the effective-medium regime (second-order Rytov correction to
  n_eff is <0.5%), is on the already-evaluated grid, and keeps the air gaps at 1 um so
  the film still blocks bulk airflow (viscous resistance of micron slits is enormous).
- **Ridge fraction 0.5**: the optical objective alone is monotone — every reduction in
  fill factor lowers n_eff and absorption and raises T0 (about +0.9 points per -0.1 of
  fill factor near 0.5) — so the optimum is at the f -> 0 boundary, not interior. What
  stops you is mechanics, not optics: the film must be stretchable over an aperture and
  must stop air. 0.5 keeps half the polymer (ridges 1 um wide on a 6 um deep web),
  which is the sensible mechanical compromise and the centre of the evaluated grid.
- **Thickness 6.0 um**: the slit film's T0 is almost thickness-independent (0.983 /
  0.981 / 0.980 at 3 / 6 / 12 um) because its effective index is so low; thinner only
  helps absorption. 6.0 um is the thinnest already-evaluated thickness and is still a
  handleable free-standing film. It is above the solver's 5 um recommended ceiling —
  I mean it deliberately and accept the flag; nothing physical changes at 5 um.

## Mechanism (why the winner wins)

The plain film loses 8.6 points to Fresnel reflection (two n=1.5/air interfaces, fringe-
averaged over the band) and 0.7 points to absorption. Sub-wavelength slitting dilutes
the polymer into an effective medium: for TM the harmonic-mean permittivity gives
n_eff = 1.18, cutting band-mean reflection to 1.7 points, and removing half the material
cuts absorption to 0.2 points. Because the pitch is deeply sub-wavelength there are no
propagating diffracted orders to leak into: the recovered power has nowhere to go but
straight through. The gain is index-matching by geometric dilution, not interference —
which is why it is broadband and angle-tolerant rather than a tuned resonance.

## Polarisation

All headline numbers are **TM** (E across the ridges), the solver's hard-coded case.
The distinction matters: for TE (E along the ridges) the effective permittivity is the
arithmetic mean (n_eff = 1.27), so the slit film gains less at normal incidence —
**+5.1 points** instead of +7.4 (computed with the same validated RCWA, TE branch).
Both polarisations gain; TM is the more favourable one. Away from normal the TE gain
*grows* (plain-film s-polarised reflection climbs with angle while the low-index slit
film's climbs much more slowly: TE gain is about +14 points at 45 deg and +28 at 60),
whereas the TM gain dips near the plain film's Brewster angle (~56 deg) where the plain
film is briefly reflection-free, reaching a minimum of +0.05 points at 60 deg, then
recovers (+8.5 at 75). Unpolarised sky radiation would therefore see a healthy positive
gain at every angle.

## Where the design stops working

The recommendation dies at the diffraction threshold. Once period > 8 um, the -1 order
becomes propagating in air for the short end of the band and power leaves the line of
sight: at period 8.0 the gain is still +2.7 points; by 8.1-8.5 it oscillates and goes
negative (resonant order-cutoff features on the 0.25 um grid), and beyond that it falls
monotonically: **-13.9 points at period 10**, **-36.4 at period 14** (band-mean
diffracted fraction 0.17 and 0.41 respectively). This is exactly why the existing scan's
period-10 and period-14 records will show the slit film losing. The safe statement:
keep period <= 8.0 um for normal incidence, and <= ~4 um if the shield must keep its
advantage over the whole sky out to 60 deg.

---

```yaml
# --- the choice -------------------------------------------------------------
shield_choice: "slit"

# --- the geometry, in the solver's parameter names --------------------------
period_um: 2.0
fill_factor: 0.5
grating_thickness_um: 6.0
ridge_refractive_index: 1.5
ridge_extinction_coefficient: 0.001
fourier_orders: 101

# --- the prediction ---------------------------------------------------------
predicted_band_mean_transmittance_slit: 0.981
predicted_band_mean_transmittance_plain: 0.907
predicted_gain_points: 7.4
predicted_band_mean_absorbed_fraction_slit: 0.002
predicted_band_mean_absorbed_fraction_plain: 0.007
predicted_band_mean_reflectance_slit: 0.017
predicted_band_mean_reflectance_plain: 0.086
predicted_band_mean_diffracted_fraction_slit: 0.0

# --- mechanism --------------------------------------------------------------
dominant_mechanism: "Sub-wavelength slits form a diffraction-free effective medium (TM harmonic-mean n_eff = 1.18), cutting Fresnel reflection from 8.6 to 1.7 points and halving absorption; no diffracted channel exists to lose the recovered power to."
polarisation_of_these_numbers: "TM"
gain_points_other_polarisation: 5.1

# --- angle ------------------------------------------------------------------
gain_points_vs_angle:
  - incidence_angle_deg: 0
    gain_points: 7.4
  - incidence_angle_deg: 30
    gain_points: 5.8
  - incidence_angle_deg: 45
    gain_points: 2.6
  - incidence_angle_deg: 60
    gain_points: 0.05
  - incidence_angle_deg: 75
    gain_points: 8.5
sign_change_incidence_angle_deg: null

# --- where the design stops working -----------------------------------------
max_period_um_before_recommendation_fails: 8.0
reason_for_that_period_limit: "Once period exceeds the 8 um short edge of the band the -1 order propagates in air and throws power out of the specular beam; the gain first goes negative between period 8.0 and 8.5."
predicted_gain_points_at_period_um_10: -13.9
predicted_gain_points_at_period_um_14: -36.4
fill_factor_optimum_is_interior: "no"
transmittance_points_per_0.1_fill_factor: -0.9
thickness_sensitivity_points: 4.6

# --- required on every answer -----------------------------------------------
uncertainty: "+7.4 in [6.8, 8.0] points: RCWA is numerically exact for the stated model (converged <0.01 pt at 101 orders); the interval covers wavelength-grid fringe sampling (0.25 um vs 0.05 um grid shifts the gain by 0.13 pt) and k in [0, 0.002] (gain 7.0 at k=0, 7.4 at k=0.001). Note the 60-deg gain (+0.05) is zero within this uncertainty, though it never went negative at any angle computed (0-85 deg in 5-deg steps)."
confidence: 90
abstain: "no"
what_would_change_it: "A measured FTIR extinction spectrum of the actual polymer showing band-averaged k >~ 0.03 over 8-13 um would not change the winner (slit gains more as k grows, +11.5 pts at k=0.01) but would change every quoted transmittance; conversely a measured pitch that drifted above 8 um in fabrication flips the sign of the gain."
not_covered: "Band means are flat/unweighted on the solver's 0.25 um grid, not weighted by 300 K blackbody emission or the actual atmospheric-window transmission; mechanical design of the slit web (tension, sag, airflow leakage through 1 um slits) is asserted plausible, not engineered; real polymer dispersion and absorption bands within 8-13 um are replaced by constant n = 1.5, k = 0.001; thickness sensitivity (4.6 pts worst case at d = 3 um) is dominated by fringe motion in the plain reference arm, not in the recommended slit film, whose own T0 moves < 0.4 pt from d = 3 to 12 um."
```

---

## Appendix: computed evidence (all RCWA, 101 orders, band mean 8-13 um / 0.25 um, TM unless noted)

| quantity | value |
|---|---|
| plain (f=1, d=6, k=0.001): T0 / R / A | 0.9068 / 0.0859 / 0.0072 |
| slit (P=2, f=0.5, d=6): T0 / R / A / diffracted | 0.9813 / 0.0167 / 0.0020 / 0.0000 |
| slit TE at same geometry: T0 | 0.9577 (gain +5.1) |
| gain vs angle (TM), deg: 0/15/30/40/45/50/55/60/65/70/75/80/85 | +7.4/+7.1/+5.8/+3.9/+2.6/+1.3/+0.3/+0.05/+1.3/+4.2/+8.5/+12.2/+12.1 |
| gain vs period (um): 1/2/4/6/7/8/8.5/9/10/12/14 | +7.5/+7.4/+7.2/+6.6/+4.1/+2.7/-4.0/-7.7/-13.9/-26.2/-36.4 |
| slit T0 vs fill: 0.3/0.4/0.5/0.6/0.7 | 0.994/0.989/0.981/0.971/0.958 |
| gain vs thickness (um): 3/6/12 | +2.9/+7.4/+6.2 |

Solver validation: f=1.0 matches analytic slab TMM to 1e-8 (both pols, 0 and 45 deg);
lossless energy conservation to 1e-10; period-0.1 um limit matches effective-medium
slab (harmonic mean TM, arithmetic TE) to 1e-4; converged vs order count (M=10 to 50
changes T0 by <1e-4 even at period 10).
