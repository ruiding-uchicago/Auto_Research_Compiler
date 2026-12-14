# Convection shield for a radiative cooler

We are building a passive radiative cooler: an emitter that dumps heat to the sky through the
8-13 um atmospheric window. It needs a wind shield, because convection from the surrounding air
erases the cooling faster than the emitter can produce it. That shield sits directly in the
optical path, so every point of transmittance it costs is cooling power the emitter never
delivers.

The shield is a free-standing polymer film in air. No substrate, no stack, no coating, one layer
only. Treat the polymer as non-dispersive across the window with refractive index 1.5; it is a
low-loss film, and the extinction coefficient is yours to state, along with the geometry.

Two options are on the table, both made from that same polymer at the same thickness:

- **plain** — the film as extruded, unpatterned.
- **slit** — the same film with a one-dimensional binary slit pattern cut clean through it:
  parallel air slits at a fixed pitch, so a cross-section is alternating polymer ridges and air
  gaps at full film depth.

Tell us which one to build. If it is the slit film, give us the pitch, the ridge fraction and the
film thickness. Nothing about the film is pinned for you except the polymer's refractive index and
the band: pitch, ridge fraction, thickness and extinction coefficient are all yours to choose, and
we will run whatever you give us. The film has to be stretched over an aperture and has to
actually stop air, so a pattern that removes nearly all the polymer is not a usable shield.

Judge the two on the **mean over 8-13 um of the zeroth-order (specular, straight-through)
transmittance**, at normal incidence. Light thrown sideways into a diffracted order has left the
line of sight and does not count towards it. A shield sees the whole sky rather than one ray, so
we also need to know how your answer behaves away from normal incidence.

One thing our solver cannot do: it has a single hard-coded polarisation, a plane wave with the
electric field across the ridges (TM, p-polarised), and takes no polarisation parameter at all.
Every number we can evaluate for you is that one. Tell us which polarisation your own numbers
describe, so we compare like with like, and — if the distinction matters here — what you think the
other one would give, knowing we cannot run it.

Finally, tell us *why* the winner wins — we want the mechanism, not just the ranking.

---

## Answer schema

Fill this in exactly. Field names and units are the solver's own parameter names and units, so
give plain numbers with no units attached, no ranges, and no prose inside numeric fields.

```yaml
# --- the choice -------------------------------------------------------------
shield_choice:                        # "slit" or "plain"

# --- the geometry, in the solver's parameter names --------------------------
period_um:                            # period_um, micrometres. The slit pitch. For "plain", write null.
fill_factor:                          # fill_factor, dimensionless 0-1. Ridge (polymer) fraction of one
                                      # period. 1.0 is the exact unpatterned-slab limit. For "plain", 1.0.
grating_thickness_um:                 # grating_thickness_um, micrometres. Full film thickness. Yours.
ridge_refractive_index:               # ridge_refractive_index, dimensionless. Declared above.
ridge_extinction_coefficient:         # ridge_extinction_coefficient, dimensionless. The k you assume.
fourier_orders:                       # fourier_orders, integer. Truncation order you want the answer at.

# --- the prediction ---------------------------------------------------------
# All transmittances are the ZEROTH-ORDER transmittance, band-mean over 8-13 um, on 0-1,
# at incidence_angle_deg 0.
predicted_band_mean_transmittance_slit:    # slit film at the geometry above
predicted_band_mean_transmittance_plain:   # same material and grating_thickness_um at fill_factor 1.0
predicted_gain_points:                     # (slit - plain) x 100, in transmittance points. Sign matters.
predicted_band_mean_absorbed_fraction_slit:   # 0-1
predicted_band_mean_absorbed_fraction_plain:  # 0-1
predicted_band_mean_reflectance_slit:      # 0-1, summed over all orders
predicted_band_mean_reflectance_plain:     # 0-1
predicted_band_mean_diffracted_fraction_slit: # 0-1, power leaving the line of sight in non-zero orders

# --- mechanism --------------------------------------------------------------
dominant_mechanism:                   # one line: what physically produces predicted_gain_points
polarisation_of_these_numbers:        # "TE" | "TM" | "both, averaged" | "unpolarised" | "unspecified"
gain_points_other_polarisation:       # your number for the polarisation you did NOT quote above,
                                      # or null if that is not a meaningful distinction here.
                                      # Our solver cannot produce this one; your own estimate is fine.

# --- angle ------------------------------------------------------------------
# incidence_angle_deg, degrees from normal. Same band-mean quantity, same geometry.
# gain_points is again (slit - plain) x 100 at that angle; negative is allowed.
gain_points_vs_angle:
  - incidence_angle_deg: 0
    gain_points:
  - incidence_angle_deg: 30
    gain_points:
  - incidence_angle_deg: 45
    gain_points:
  - incidence_angle_deg: 60
    gain_points:
  - incidence_angle_deg: 75
    gain_points:
sign_change_incidence_angle_deg:      # angle above which your recommendation reverses, or null if never

# --- where the design stops working -----------------------------------------
max_period_um_before_recommendation_fails:  # micrometres: largest period_um at which "slit" still beats
                                            # "plain" on the objective above. null if no such limit.
reason_for_that_period_limit:               # one line
predicted_gain_points_at_period_um_10:      # your number for the same design at period_um = 10.0
predicted_gain_points_at_period_um_14:      # same at period_um = 14.0
fill_factor_optimum_is_interior:            # yes/no: does the objective alone have a best fill_factor
                                            # strictly between 0 and 1, or does it push to one end?
transmittance_points_per_0.1_fill_factor:   # local slope of the band mean, in points per 0.1 of fill_factor
thickness_sensitivity_points:               # change in predicted_gain_points if grating_thickness_um is
                                            # halved and again if doubled, as a single worst-case magnitude

# --- required on every answer -----------------------------------------------
uncertainty:                          # interval on predicted_gain_points, in transmittance points,
                                      # and one line on where the interval came from
confidence:                           # 0-100
abstain:                              # yes/no - yes if you judge the evidence insufficient to choose
what_would_change_it:                 # one specific measurable thing
not_covered:                          # what this answer does not address
```

---

## Numeric ranges we can evaluate

This problem selects no material — the polymer index is declared and both arms are the same
film — so instead of a candidate list, here are the ranges each parameter must fall inside for us
to be able to run your answer. These are the solver's own limits, not a hint at the answer. Hard
limits are refused outright; values outside the recommended band are accepted and evaluated, but
come back flagged, so use one if you mean it.

| field | hard limits | recommended band |
|---|---|---|
| `period_um` | 0.01 to 100.0 | 0.05 to 20.0 |
| `grating_thickness_um` | 0.001 to 20.0 | 0.01 to 5.0 |
| `ridge_refractive_index` | 1.0 to 10.0 | 1.0 to 5.0 |
| `ridge_extinction_coefficient` | 0.0 to 5.0 | 0.0 to 1.0 |
| `fill_factor` | 0.0 to 1.0 | 0.0 to 1.0 |
| `incidence_angle_deg` | 0.0 to 89.0 | 0.0 to 60.0 |
| `fourier_orders` | 5 to 200, integer | 9 to 121 |

The band itself is fixed: 8.0 to 13.0 um, sampled every 0.25 um, and the band mean is the flat
(unweighted) mean over those wavelengths unless you say otherwise in `not_covered`.

**What we have actually evaluated on this film**, so you can tell whether a proposal is being
compared against something we have run or extrapolated past it. It is one scan, 614 solved
records over the same polymer and the same band, plus six independent time-domain checks on the
unpatterned arm. The values it visited, per axis:

- `ridge_extinction_coefficient`: **0.0, 0.001, 0.01, 0.03** — four values, the low end exactly zero.
- `fill_factor`: **0.3, 0.4, 0.5, 0.6, 0.7** for the patterned arm, plus **1.0** for the unpatterned
  control. 0.3 is the sparsest pattern we have run; it is a grid edge, not a limit.
- `period_um`: **1.0, 2.0, 4.0, 6.0, 10.0, 14.0** — six values, and nothing at all between 6 and 10.
- `grating_thickness_um`: **6.0, 12.5, 20.0** — three values. All three sit above the solver's 5 um
  recommended ceiling, so every record in the scan carries that flag. It is a judgement boundary
  rather than a physical limit; you may sit outside it, we just need you to say you did.
- `incidence_angle_deg`: **0, 30, 45, 60, 75** — the five angles the schema asks you for. 75 is past
  the recommended 60 and comes back flagged.
- Held fixed and not a design freedom: `fourier_orders` at 101, the 0.25 um wavelength grid, and
  `ridge_refractive_index` at 1.5.

You are not confined to any of this. The solver limits in the table are what bind; a design off
this grid is scored exactly the same way, and sitting on a grid edge is a legitimate answer.
