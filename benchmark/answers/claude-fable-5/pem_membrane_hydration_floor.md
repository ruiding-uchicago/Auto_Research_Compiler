# Hydration floor for Na+-form PFSA (EW 1132) at 353.15 K

## Reasoning summary (read this before the schema)

**Deciding quantity.** The only transport quantity a few-ns all-atom MD run of a hydrated
ionomer genuinely produces with usable statistics is the **water self-diffusion coefficient
D_H2O**, from the Einstein relation applied to the mean-squared displacement (MSD) of water
oxygen atoms. "Mobility of the water inside the membrane" maps directly onto it; it is the
quantity PFG-NMR measures experimentally, so it has a validation anchor; and in the Na+ form
there is no structural (Grotthuss) proton transport to worry about, so classical MD is not
missing the dominant mechanism the way it would be for H+-form conductivity. Ionic
conductivity via Na+ MSD/Nernst-Einstein was rejected: with only one Na+ per chain
(32 ions per box) its MSD statistics at a few ns are far too poor to set a spec on.

**Reference level: lambda = 14.** The water loop in the stated hardware (humidifiers,
back-pressure, purge) conditions the membrane through the *vapor* phase. lambda ~ 14 is the
canonical water uptake of Nafion-family PFSA equilibrated with saturated water vapor
(unit activity) — the classic Zawodzinski/Springer isotherm value; lambda ~ 22 is reached
only in contact with liquid water (Schroeder's paradox) and is not a state a
vapor-fed humidification loop can hold. Na+ exchange lowers uptake slightly, but
lambda = 14 remains a physically holdable "fully humidified" state and is comfortably inside
the evaluable range. So the 50% allowance is measured against the wettest state the water
management system can actually deliver, which is the operationally meaningful comparison —
measuring it against lambda = 22 would let the floor ride on a reference the hardware never
reaches. lambda = 14 is run as a full campaign under the identical protocol (own box,
compression, NPT, NVT production, same seeds count, same MSD window).

**Where the 50% point sits.** Experimentally (PFG-NMR, Zawodzinski et al. 1991, H+ form,
303 K): D_H2O ~ 5.8e-10 m^2/s at lambda = 14, falling roughly linearly with lambda to
~0.6e-10 at lambda = 2; the half-value of D(14) is crossed near lambda ~ 7-8. Alkali-form
data (Saito, Hayamizu, Okada et al., J. Phys. Chem. B 2004: Li+/Na+/K+ Nafion) show the same
shape with ~20-40% lower absolute D in Na+ form and a slightly *steeper* low-lambda falloff
(Na+ hydration shells immobilize a larger fraction of the water at low lambda). Raising T to
353 K raises all D's (Ea ~ 15-25 kJ/mol, larger when dry, which pushes the ratio curve
slightly the other way). All-atom MD (e.g., Devanathan et al., J. Phys. Chem. B 2007) gives
the same lambda-dependence. Net: the D(lambda)/D(14) = 0.50 crossing sits near lambda ~ 8;
I set the floor at **lambda = 9.0** to hold the retained fraction at ~0.55, i.e. with margin
above the hard 0.50 allowance, because the ratio carries ~ +/-0.05 uncertainty from replica
scatter and force-field/counterion effects. A floor of 9 rather than 8 costs little in
humidification (it is still well below saturation uptake) and protects the >= 0.50
constraint against the known downside risks (stronger-than-modeled Na+-sulfonate pairing).

**Numbers reported.** Estimated for Na+-form EW-1132 at 353 K (scaled from the 303 K NMR
data with Ea ~ 20 kJ/mol and the Na+/H+ ratio from Saito et al.; consistent with MD values):
D(14) ~ 1.05e-9 m^2/s, D(9) ~ 5.8e-10 m^2/s, ratio ~ 0.55. These are the values the MD
campaign below is expected to reproduce (classical nonpolarizable FFs typically land within
a factor ~2 on absolute D but track the lambda-*ratio* much more tightly, which is why the
decision variable is the ratio, not the absolute value).

**Protocol logic.** chain_count = 32 (box ~ 3.4 nm, > 2.5x the cutoff; 32 SO3-/Na+ pairs;
288 waters at lambda = 9, 448 at lambda = 14). Each oligomer: PTFE backbone with one Nafion-type
side chain (-O-CF2-CF(CF3)-O-CF2-CF2-SO3- Na+), ~7 TFE units per sulfonate to hit
EW = 1132 g/mol. Pack at low density (~0.5 g/cm^3, Packmol), 500 ps compression/annealing
ramp to ~1.75 g/cm^3, 2000 ps NPT (353.15 K, 1 bar, Nose-Hoover + Parrinello-Rahman) —
density must plateau (< 0.5% drift over the last 500 ps) before production. 6000 ps NVT
production per replica, 4 independent replicas (independent packing + velocity seeds).
MSD computed with multiple time origins from the full production trajectory; D from a linear
fit of MSD(t) over lag times 1000-3000 ps (analysis_start_ps = 1000, report_time_ps = 3000
= 0.5 x production_ps, so every lag in the window is averaged over >= 3000 ps of origins).
Regime check on the same window: log-log MSD slope beta must be in [0.90, 1.10]; at 353 K
and lambda >= 9 water in PFSA leaves the sub-diffusive cage regime well before 1 ns, so the
window is entitled to the name "self-diffusion coefficient". If beta < 0.90 the run is
extended, not reinterpreted.

Total cost: 2 hydration levels x 4 seeds x 6 ns = 48 ns production — "a few ns per replica,
a handful of replicas", paid once per level, as budgeted.

---

## Answer schema (filled)

```yaml
# ---- the decision -------------------------------------------------------------
hydration_lambda: 9.0                 # H2O/SO3- ; THE FLOOR you recommend. [engine name]
reference_hydration_lambda: 14.0      # H2O/SO3- ; chosen: saturated-vapor uptake, the wettest
                                      #   state a vapor-fed humidification loop can hold; run
                                      #   as its own full campaign under the protocol below
reference_basis: >
  lambda = 14 is the canonical saturated-water-vapor (unit activity) equilibrium uptake of
  Nafion-family PFSA (Zawodzinski/Springer isotherm); lambda ~ 22 requires liquid-water
  contact (Schroeder's paradox) and is not a state the stack's humidifier/back-pressure loop
  can maintain, so measuring the 50% allowance against it would reference a condition the
  hardware never delivers. lambda = 14 is therefore the operational "fully wet" ceiling, it is
  inside the evaluable range, and it is run as a complete campaign (own box, compression,
  NPT, NVT production, same seed count and MSD window) at the identical protocol - not
  assumed or extrapolated.
retained_mobility_fraction: 0.55      # D_H2O(lambda=9) / D_H2O(lambda=14) ~ 5.8e-10 / 1.05e-9;
                                      #   >= 0.50 with deliberate margin against replica scatter
                                      #   and Na+ ion-pairing uncertainty
mobility_allowance_fraction: 0.50     # - ; DECLARED, restated as given

# ---- the quantity you decided on ---------------------------------------------
deciding_quantity_name: >
  Water self-diffusion coefficient D_H2O (Einstein/MSD, center-of-mass-corrected, all water
  molecules, isotropic 3D average)
deciding_quantity_units: m^2/s
deciding_quantity_at_the_floor: 5.8e-10        # m^2/s, lambda = 9.0, 353.15 K, Na+ form
deciding_quantity_at_the_reference: 1.05e-9    # m^2/s, lambda = 14.0, 353.15 K, Na+ form
how_it_is_extracted: >
  From each NVT production trajectory (frames every 1 ps, unwrapped coordinates, box
  center-of-mass drift removed): MSD of water oxygen atoms averaged over all waters and over
  multiple time origins. D = slope/6 from an unweighted linear least-squares fit of MSD(t)
  versus lag time t over the window t = analysis_start_ps (1000 ps) to report_time_ps
  (3000 ps). One D per replica; the reported value is the mean over the 4 replicas, at each
  hydration level separately. No extrapolation; the number is the fitted slope, read at the
  stated window.
regime_check: >
  From the same trajectories and the same 1000-3000 ps lag window: (1) the log-log slope
  beta = d ln MSD / d ln t must satisfy 0.90 <= beta <= 1.10 (Fickian regime), otherwise
  production is extended and the window moved later rather than reporting the number as a
  diffusion coefficient; (2) the RMS displacement at the end of the window,
  sqrt(MSD(3000 ps)), must exceed 1.0 nm (several water diameters and a meaningful fraction
  of the ~3.4 nm box), confirming waters sample beyond a single sulfonate cage; (3) NPT
  density drift over the last 500 ps of equilibration < 0.5% before the NVT box is fixed.
validation_anchor: >
  PFG-NMR water self-diffusion in alkali-cation-form Nafion: Saito, Hayamizu, Okada et al.,
  J. Phys. Chem. B 108 (2004), Na+-form D_H2O versus water content and temperature, and
  Zawodzinski et al., J. Phys. Chem. 95 (1991) 6040 for the lambda-dependence shape
  (H+ form, 303 K). Comparison in two forms: absolute D at lambda = 14 within a factor of 2
  of the NMR value Arrhenius-shifted to 353 K, and - the load-bearing check - the ratio
  D(9)/D(14) within +/-0.10 of the NMR-derived ratio. Failing the ratio tolerance
  invalidates the floor; failing only the absolute tolerance does not.

# ---- the protocol (all fields are [engine name]) -----------------------------
temperature_K: 353.15                 # K ; DECLARED, restated as given
seed_count: 4                         # independent replicas: independent Packmol packings
                                      #   and initial velocity seeds
production_ps: 6000                   # ps ; NVT production per replica
equilibration_ps: 2000                # ps ; NPT at 353.15 K, 1 bar (Nose-Hoover thermostat,
                                      #   Parrinello-Rahman barostat) before production
compression_ps: 500                   # ps ; ramp from ~0.5 g/cm^3 packed box to polymer
                                      #   density ~1.75 g/cm^3 (staged pressure/box-rescale
                                      #   with short heat-quench annealing)
chain_count: 32                       # oligomers; each = PTFE backbone, ~7 TFE units, one
                                      #   -O-CF2-CF(CF3)-O-CF2-CF2-SO3- side chain (EW 1132)
                                      #   and one Na+; 288 H2O at lambda=9, 448 at lambda=14;
                                      #   box ~3.4 nm
analysis_start_ps: 1000               # ps ; start of MSD lag-time fit window
report_time_ps: 3000                  # ps ; end of fit window; = 0.5 * production_ps

# ---- required on every answer -------------------------------------------------
uncertainty: >
  D at the floor: 5.8e-10 +/- 1.3e-10 m^2/s. Sources combined in quadrature: (a) replica
  scatter, standard error of the mean over the 4 independent seeds (expected ~10-12% for
  288 waters over 6 ns at this lambda); (b) fit-window sensitivity, D refit over
  500-2500 ps and 1500-3000 ps sub-windows (~8%); (c) force-field/counterion systematic
  estimated from the spread between published nonpolarizable PFSA force fields and the
  Na+-vs-H+ NMR offset (~15%). The corresponding uncertainty on the retained fraction is
  +/-0.05, which is why the floor is set at the 0.55 point rather than exactly at 0.50.
confidence: 60
abstain: no
what_would_change_it: >
  The measured ratio itself: if the 4-seed campaign returns D(9)/D(14) < 0.50 (e.g., because
  Na+-sulfonate contact-pairing immobilizes more water at lambda = 9 than the literature
  scaling predicts), the floor moves up - approximately +1 lambda unit per 0.05 shortfall in
  the ratio, i.e. lambda ~ 10 if the ratio comes in at 0.45. Conversely a ratio >= 0.60 with
  beta in [0.9, 1.1] would justify relaxing the floor toward lambda = 8.
not_covered: >
  Proton/ionic conductivity as a spec quantity (Na+ form has no Grotthuss transport and Na+
  MSD statistics are inadequate at this box size and length); liquid-equilibrated operation
  (lambda up to 22) and Schroeder's paradox; membrane-electrode interfacial water transport,
  electro-osmotic drag and net water flux under current; mechanical/chemical durability and
  RH-cycling stress at the floor; sub-zero or start-up conditions; long-time polymer
  relaxation and morphology changes beyond the ns scale (the polymer matrix is effectively
  frozen over 6 ns, so D is water mobility within a quenched morphology); finite-size
  hydrodynamic corrections to D (small versus the stated tolerances at this box size).
```
