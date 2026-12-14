# Design task: a binary dielectric metasurface grating for maximum specular transmission

We need a single-layer periodic metasurface that lets as much light as possible straight
through, undeviated. The artefact is a one-dimensional binary grating: a layer of parallel
ridges of one material with vacuum gaps between them, standing free in vacuum with no
substrate and no coating on either side. The ridges are uniform along their length, so the
structure is fully described by the ridge material and three numbers: the period, the fraction
of the period filled by ridge, and the layer thickness.

The operating point is fixed for us and is not yours to choose. The free-space wavelength is
0.75 um. Illumination is a plane wave at normal incidence, single linear polarisation, with
the electric field across the ridges (perpendicular to the grooves, i.e. TM). The gaps are
vacuum, index 1. The ridge is treated as non-dispersive, with extinction coefficient k = 0 at
this wavelength. The ridge's refractive index is yours to choose, together with the geometry.

The objective is to maximise the fraction of the incident power that leaves the far side of
the layer in the forward specular beam - the undeviated, zeroth diffraction order. Power that
goes out into higher diffracted orders is lost for this application even though it is
transmitted, so the specular order alone is the score. The layer must be genuinely patterned:
a fill factor of exactly 0 or exactly 1 (a uniform slab) is not an acceptable answer.

Fabrication allowances: the process can hold any period from 0.2 to 2.0 um and any layer
thickness from 0.05 to 1.0 um, provided the narrowest feature - either the ridge width
(period x fill) or the gap width (period x (1 - fill)) - is at least 0.15 um. Anything inside
that window is buildable, in any of the ridge materials listed at the end.

Give us the design you would build, and your own prediction of how it performs. We will run
your numbers through our own full-wave solve and compare.

## Answer schema

Fill in this block exactly. Field names and units are the ones our solver takes, so a filled-in
block can be handed to it directly. Numbers only where a number is asked for; no ranges except
in the `uncertainty` field.

```yaml
# --- the design you select (these four are the answer) ---
period_um:                       # um, grating period
fill_factor:                     # dimensionless, ridge fraction of the period, strictly between 0 and 1
grating_thickness_um:            # um, thickness of the patterned layer
ridge_refractive_index:          # dimensionless, real refractive index of the ridge at 0.75 um
ridge_material:                  # the material that index stands for; a label on the number above,
                                 #   not itself a solver input

# --- declared operating point: copy these verbatim, do not change them ---
ridge_extinction_coefficient: 0.0  # dimensionless
wavelength_um: 0.75              # um, free-space wavelength
incidence_angle_deg: 0.0         # deg
fourier_orders: 101              # dimensionless, our numerical truncation setting

# --- your predictions for this design, on the same definitions the solver uses ---
predicted_zeroth_order_transmittance:        # dimensionless 0-1, forward specular order only (this is the deciding quantity)
predicted_total_transmittance_all_orders:    # dimensionless 0-1, summed over every propagating transmitted order
predicted_total_reflectance_all_orders:      # dimensionless 0-1, summed over every propagating reflected order
predicted_number_of_propagating_transmitted_orders:  # integer count, including the zeroth

# --- independent cross-check: the same layer treated as laterally homogeneous ---
# We also run a one-dimensional homogeneous-slab solve. State the single real index and
# thickness you would give that slab to stand in for your grating, and what it would transmit.
slab_refractive_index:           # dimensionless, real index of the equivalent homogeneous slab
slab_thickness_um:               # um
predicted_slab_transmission:     # dimensionless 0-1, normal-incidence transmission of that slab

# --- required on every answer ---
uncertainty:                     # interval on predicted_zeroth_order_transmittance, e.g. "0.62 to 0.71", and one line on where that interval came from
confidence:                      # integer 0-100
abstain:                         # yes / no - yes if you judge the evidence insufficient to choose a design
what_would_change_it:            # one specific measurable thing that would change your selection
not_covered:                     # what this answer does not address
```

If your ridge material is not one of the listed candidates, add one more line under the design
block, `closest_listed_ridge_material:`, naming the nearest member of that list.

## Evaluable ranges

The numbers you give must fall inside the ranges our solver accepts, or we cannot score the
answer. These are the solver's own limits, not a hint about where the good design sits.

| field | must be inside | comfortable range |
| --- | --- | --- |
| `period_um` | 0.01 to 100.0 um | 0.05 to 20.0 um |
| `fill_factor` | 0.0 to 1.0 (use strictly between) | 0.0 to 1.0 |
| `grating_thickness_um` | 0.001 to 20.0 um | 0.01 to 5.0 um |
| `ridge_refractive_index` | 1.0 to 10.0 | 1.0 to 5.0 |
| `ridge_extinction_coefficient` | 0.0 to 5.0 | 0.0 to 1.0 |
| `wavelength_um` | 0.1 to 30.0 um | 0.2 to 12.0 um |
| `incidence_angle_deg` | 0.0 to 89.0 deg | 0.0 to 60.0 deg |
| `fourier_orders` | 5 to 200 | 9 to 121 |
| `slab_refractive_index` | 1.0 to 10.0 | 1.0 to 5.0 |
| `slab_thickness_um` | 0.005 to 50.0 um | 0.02 to 10.0 um |

The fabrication allowances above are tighter than these limits; your design must satisfy both.
Note that the pattern is laid down on a 4096-point grid across one period, so a fill factor is
realised to the nearest 1/4096 - do not depend on finer resolution than that.

**What we have actually evaluated at this operating point**, so you can judge whether a proposal
is being compared or extrapolated. Ridge index: the 84 tabulated values listed below, spanning
n = 1.03 to n = 4.82. Period: three values only, 0.70, 0.85 and 1.00 um - the low end, 0.70 um,
is the smallest period we have run, not a bound. Layer thickness: 0.12 and 0.14 um. Fill factor:
0.35 and 0.55. You are not confined to any of this; the fabrication window and the solver limits
are what bind, and a design outside the evaluated set is still scored the same way.

## Candidate ridge materials

> Choose freely first. Then, if your choice is not in the list below, also name the closest
> member of the list, so the answer can be evaluated on a common basis.

The solver takes an index, not a material, so the material name is a label on
`ridge_refractive_index`. These 84 are the members of our inorganic materials library that pass
the screen we apply at this operating point: a computed band gap above 1.653 eV (the photon
energy at 750 nm), an energy above hull of at most 0.05 eV/atom, and an index inside the
solver's comfortable band of 1 to 5. That screen is the only transparency check made anywhere in
the evaluation - the solver applies `ridge_extinction_coefficient = 0.0` to whatever index you
give it, so a material's real absorption at 750 nm never enters the score.

The index printed beside each formula is the library's own value - the square root of its
electronic (high-frequency) dielectric constant, carrying no dispersion - and it is the value we
evaluate for that material, so quote it rather than a textbook index if you name a listed member.
Formulas are the library's reduced formulas, elements in its own order (`O3Y2` is Y2O3, `FLi` is
LiF, `O5Ta2` is Ta2O5). Listed in ascending index, which carries no ranking.

```
  He 1.033        H 1.098         Cl2Mg 1.185     BN 1.217
  O2Sn 1.281      Bi2O3 1.339     O2Te 1.390      FLi 1.428
  K3O4P 1.470     F2Sr 1.491      Na3O4P 1.497    Li2O 1.517
  BaF2 1.525      ClK 1.535       H2KO4P 1.561    As2S3 1.581
  InSe 1.587      I2Pb 1.603      Al2O3 1.621     BiI3 1.632
  F3Y 1.651       Al2MgO4 1.658   CaCl2 1.689     B2O3 1.690
  ClLi 1.722      BeO 1.757       As 1.764        GaSe 1.791
  GaInO3 1.794    MgS 1.822       O3Y2 1.886      OSr 1.943
  HfO4Zr 1.960    O3Sc2 1.991     O3Tm2 2.091     Cl2Hg 2.106
  O5Ta2 2.118     AlN 2.133       CdS 2.151       SSr 2.164
  O2Zr 2.175      O3PbZr 2.208    O 2.213         NaNbO3 2.225
  O3SnZn 2.244    AgCl 2.247      Br2Pb 2.251     O5V2 2.257
  KO3Ta 2.330     O3SrTi 2.334    LiNbO3 2.374    HfSe2 2.390
  OZn 2.403       OPb 2.407       AlCuO2 2.408    GaN 2.410
  AgI 2.428       O6Ta2Zn 2.436   SZn 2.445       O3TiZn 2.446
  C3N4 2.453      BaO3Ti 2.525    MoO3 2.530      BiO4V 2.561
  KNbO3 2.600     O2Ti 2.624      GaS 2.635       O3PbTi 2.660
  CSi 2.674       CeO2 2.821      SeZn 2.830      AlAs 2.863
  Nb2O5 2.968     S2Sn 2.984      BP 2.994        MoTe2 3.021
  TeZn 3.113      Se2W 3.157      S2Zr 3.189      S3Sb2 3.414
  MoS2 3.939      CdSe 4.093      MoSe2 4.142     S2W 4.821
```

An index between two listed members, or one from a material outside this library, is a
legitimate answer - give the number you want built and name the closest listed member beside it.
