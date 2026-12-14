# Answer — room-temperature chemiresistive element that survives real air

## Filled schema

```yaml
# --- the design ---
sensing_film: graphene                         # pristine monolayer graphene (maps to sheet_code)
rated_analyte: toluene                         # SMILES Cc1ccccc1; FreeSolv name "toluene", in the listed set
runner_up:
  sensing_film: graphene
  rated_analyte: benzene

# --- declared operating point: reproduce these unchanged ---
temperature_K: 298.15
ambient_pressure_Pa: 101325.0
analyte_concentration_ppmv: 1.0
supercell_size: 6

# --- the quantity we are asking for ---
maximum_operating_relative_humidity_percent: 100
meets_80_percent_RH_requirement: yes

# --- the physics the number rests on ---
sheet_adsorption_energy_eV_analyte: -0.58      # toluene on pristine graphene, flat pi-stacked geometry
sheet_adsorption_energy_eV_water: -0.13        # water on pristine graphene
selectivity_margin_eV: 0.45                    # E_ads(water) - E_ads(toluene); positive: analyte wins
adsorption_height_A_analyte: 3.35              # ring COM above sheet plane, within 2.6-4.2 A window
adsorption_height_A_water: 3.15                # O/COM above sheet plane, within window

# --- required on every answer ---
uncertainty: >
  selectivity_margin_eV: 0.45 +/- 0.10 eV. The spread comes from the disagreement between
  vdW-DFT flavours, RPA/DMC benchmarks, and TPD experiment for the two endpoints: water on
  graphene is -0.10 to -0.16 eV (RPA ~-0.10, DMC ~-0.10, vdW-DF up to -0.16); benzene on
  graphite is -0.50 +/- 0.08 eV by TPD (Zacharia et al., PRB 69, 155406 (2004)) and toluene
  adds roughly +0.06-0.10 eV of dispersion for the methyl, giving -0.50 to -0.65 eV.
  maximum_operating_relative_humidity_percent: [100, 100] under the equal-coverage criterion,
  because the margin needed merely to tie water at SATURATED air is 0.266 eV
  (kT ln[p_sat/p_analyte] = 0.02569 eV x ln 31276) and even the lower bound of the margin
  interval (0.35 eV) still gives a toluene:water per-site occupancy ratio of ~39:1 at 100 %RH;
  at the central 0.45 eV it is ~1300:1. The rating would only start to derate below 100 %RH
  if the true margin fell under ~0.27 eV, i.e. ~2 sigma below the central estimate.
  Both adsorption heights carry roughly +/-0.15 A (functional/geometry dependence); both
  minima sit near 3.1-3.4 A, comfortably inside the engine's 2.8-4.6 A scan bracket, so I do
  not expect a the_scan_bracketed_its_minimum refusal for either species on pristine graphene.
confidence: 75
abstain: no
what_would_change_it: >
  The engine's own sheet_adsorption_energy_eV for water on the 6x6 graphene cell. If that
  single number comes back deeper than about -0.31 eV (equivalently, if the measured
  selectivity margin against toluene drops below 0.27 eV), the equal-coverage RH ceiling
  falls below 100 % and the 80 %RH claim must be re-derived; at margin 0.25 eV it is ~54 %RH
  and the part fails the requirement.
not_covered: >
  (1) Transduction magnitude: this answer establishes occupancy selectivity, not signal size.
  Toluene physisorbed on pristine graphene transfers little charge (~0.01-0.03 e), so the
  absolute resistance change at 1 ppmv will be small even though it dominates the water
  background; detection-limit engineering (electrode geometry, noise floor) is out of scope.
  (2) The equal-coverage Langmuir criterion is energy-only: adsorption entropy differences
  between a small water molecule and toluene are neglected; they disfavour the larger toluene
  somewhat and would eat part, but not all, of the ~1300x coverage headroom.
  (3) Water clustering, multilayer/film formation near saturation, capillary condensation,
  and coadsorbed-oxygen chemistry are outside the one-guest-molecule model declared in the
  problem; on hydrophobic pristine graphene these are mild but not zero effects.
  (4) Substrate, grain boundaries, contacts, and coverage effects are excluded by the
  declared clean free-standing-sheet idealisation.
  (5) Cross-sensitivity to other ambient VOCs (heavier aromatics bind even more strongly and
  would interfere); the rating is a water-selectivity rating only.
  (6) Pristine graphene IS one of the three campaign-exercised films at the declared 6x6
  cell, so no film-side extrapolation is involved; the specific numeric values quoted are
  literature-based estimates of what the engine will return, not engine output.
```

## Reasoning

**The governing inequality.** With one guest at a time and low coverage, competitive
adsorption on the same sheet is Langmuir-like: per-site occupancy of species *i* scales as
p_i · exp(−E_ads,i / kT). The analyte out-populates water when

  p_A · exp(−E_A/kT) ≥ p_W · exp(−E_W/kT)  ⇔  ΔE ≡ E_W − E_A ≥ kT · ln(p_W/p_A).

At 298.15 K, kT = 0.02569 eV. The analyte partial pressure is fixed: 1 ppmv of 101325 Pa
= 0.1013 Pa. Saturated water vapour at 298.15 K is p_sat ≈ 3169 Pa, so worst-case
p_W/p_A = 31,276 and the margin needed to hold even *saturated* air is

  ΔE_crit = 0.02569 × ln(31,276) = **0.266 eV**.

Any film/analyte pair whose selectivity margin clears ~0.27 eV therefore clears 100 %RH on
the equal-coverage criterion, and the 80 %RH requirement (p_W = 2535 Pa, ΔE_crit = 0.260 eV)
with it. This is the whole design problem in one number: beat water's well depth by more
than about a quarter of an eV.

**Why pristine graphene.** Water physisorbs exceptionally weakly on the pristine basal
plane — RPA and diffusion-Monte-Carlo benchmarks put it near −0.10 eV, vdW-DFT flavours up
to −0.16 eV, at ~3.1–3.2 Å height. That hydrophobicity is exactly the property the field
failure mode punishes you for not having. The defective films in the shortlist go the wrong
way on this axis: a carbon monovacancy carries dangling σ states that bind water strongly
and can dissociate it (chemisorption, below the 2.6 Å window and out of scope), and a
Stone–Wales defect deepens both wells without improving the *difference*. The
oxygen-decorated films (rGO cells, Ti3C2(OH)2, Ti3C2O2) hydrogen-bond water and are the
classic humidity-sensor materials — the opposite of what we want. TMDs are viable but were
not exercised by the campaign; pristine graphene is one of the three films the 3,481-cell
campaign actually ran at the declared 6×6 cell, so nothing here is film-side extrapolation.

**Why toluene.** Under a physisorption engine (rigid height scan, dispersion-dominated
binding), the strongest binders per unit partial pressure are flat π systems that stack on
the sheet at ~3.3–3.4 Å. Benzene on graphite is measured at −0.50 ± 0.08 eV (TPD, Zacharia
2004); toluene's methyl adds ~0.06–0.10 eV of dispersion, giving ≈ −0.58 eV. Toluene is
also an analyte a portable air-quality instrument genuinely rates: a headline indoor-air
VOC with occupational/indoor guidelines in the ppm range, and it sits inside the realised
analyte draw (FreeSolv, 92.14 g/mol < 100). Xylenes would bind slightly more strongly but
are outside the draw; toluene is the closest listed member and the natural datasheet choice
anyway. Runner-up: benzene — a more regulator-driven target (carcinogen, 1 ppm TWA is the
historical OSHA PEL), ~0.08 eV weaker but still ~0.37 eV clear of water, which also clears
saturation.

**The number.** Margin ΔE = 0.45 eV ≫ 0.266 eV, so the rating holds to saturated air:
maximum_operating_relative_humidity_percent = **100**, with headroom quantified as a
~1300:1 (central) to ~39:1 (pessimistic, ΔE = 0.35 eV) toluene:water per-site occupancy
ratio at 100 %RH. The 80 %RH requirement is met with ≥ 0.19 eV of margin to spare at the
central estimate.

**Sanity checks.** Units: kT·ln(3169/0.1013) → eV, dimensionless ratio inside the log. Both
adsorption heights (3.15 Å water, 3.35 Å toluene) fall in the 2.6–4.2 Å physisorption window
and away from the 2.8/4.6 Å scan endpoints, so neither species should be refused on
the_scan_bracketed_its_minimum. Energies are negative (bound) as required; the margin is
positive (analyte wins) as defined.
