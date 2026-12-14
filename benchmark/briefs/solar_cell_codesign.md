# Design task: thin-film absorber, antireflection coating and photovoltaic circuit co-design

## Part 1 — the problem

We are designing a single-junction thin-film solar cell with a 1 cm^2 active area, front
illuminated at normal incidence, for unconcentrated terrestrial deployment with passive cooling
only. The optical stack is air / antireflection coating / absorber / air: one transparent
dielectric ARC layer over one absorber layer, both planar and coherent, with no texturing, no
back reflector and no intermediate or buffer layers.

Illumination for the whole exercise is a flat spectral photon flux of 5.0e26 photons
m^-2 s^-1 m^-1 between 400 and 1100 nm at normal incidence, and that window is the same for
every design here so that answers stay comparable. Both layers are described by
wavelength-independent optical constants and the ARC is lossless. The absorber extinction
coefficient is a declared modelling constant rather than a property of the material you name:
k = 0.2 is applied to whatever absorber you pick, flat across the whole 400-1100 nm window and
independent of the band gap you report for it, so the absorber material enters the optics only
through its refractive index and through the layer thickness. Carrier collection is 0.90 of the
photons absorbed in the absorber layer.

The cell that current drives is a two-diode equivalent circuit over the same 1 cm^2 area, with
saturation current densities j01 = 1.0e-12 A/m^2 and j02 = 1.0e-8 A/m^2 quoted at 27 C,
ideality factors 1 and 2, and a shunt resistance of 1.0e4 ohm cm^2. The circuit's photocurrent
is exactly the short-circuit current density the optics deliver; nothing else feeds it.

You choose six things: the absorber material, the absorber thickness, the ARC material, the ARC
thickness, the lumped series resistance of the finished cell, and the cell temperature you rate
the design at. The series resistance has to be a number a conventional front-contact grid on a
1 cm^2 cell can actually achieve, and the rated temperature has to be one a passively cooled
terrestrial module actually reaches.

The objective is to **maximise the maximum power density Pmax, in W/m^2, at your rated
temperature**. Give one concrete design, with the numbers you predict for it.

## Part 2 — answer schema

Fill this in exactly. Field names and units are the simulation parameter names we will feed
directly, so keep them. Numbers only where a number is asked for — no ranges inside a numeric
field, no "approximately".

```yaml
# --- the design you selected ---
absorber_material:                  # name or formula of the absorber (see Part 3)
absorber_n:                         # -; absorber_n, wavelength-independent refractive index of that material
absorber_thickness_nm:              # nm; absorber_thickness_nm
arc_material:                       # name or formula of the ARC (see Part 3)
arc_n:                              # -; arc_n, wavelength-independent refractive index of that material
arc_thickness_nm:                   # nm; arc_thickness_nm
series_resistance_ohm_cm2:          # ohm cm^2; series_resistance_ohm_cm2
temperature_K:                      # K; temperature_K, the cell temperature you rate the design at

# --- declared, echo unchanged so the run is unambiguous ---
absorber_k: 0.2                     # -; absorber_k, a declared modelling constant applied to
                                    #   every absorber, not a property of the one you name
wavelength_min_nm: 400.0            # nm; wavelength_min_nm
wavelength_max_nm: 1100.0           # nm; wavelength_max_nm
photon_flux_per_m2_s_m: 5.0e26      # 1/(m^2 s m); photon_flux_per_m2_s_m
incidence_angle_deg: 0.0            # deg; incidence_angle_deg
collection_efficiency: 0.9          # -; collection_efficiency
j01_A_per_m2: 1.0e-12               # A/m^2; j01_A_per_m2, at 27 C
j02_A_per_m2: 1.0e-8                # A/m^2; j02_A_per_m2, at 27 C
ideality_1: 1.0                     # -; ideality_1
ideality_2: 2.0                     # -; ideality_2
shunt_resistance_ohm_cm2: 10000.0   # ohm cm^2; shunt_resistance_ohm_cm2
area_cm2: 1.0                       # cm^2; area_cm2

# --- the optics you predict for this stack ---
predicted_absorber_gap_eV:                  # eV; band gap of the absorber material you named
predicted_mean_reflectance:                 # -; mean_reflectance, averaged over 400-1100 nm
predicted_mean_absorptance:                 # -; mean_absorptance, averaged over 400-1100 nm
predicted_spectral_Jsc_A_per_m2:            # A/m^2; spectral_Jsc_A_per_m2 — this same number is
                                            #   fed to the circuit as photocurrent_density_A_per_m2

# --- the device performance you predict at your rated temperature ---
predicted_open_circuit_voltage_V:           # V; open_circuit_voltage_V
predicted_fill_factor:                      # -; fill_factor
predicted_maximum_power_density_W_per_m2:   # W/m^2; maximum_power_density — the objective
predicted_efficiency_at_1000_W_per_m2:      # -; efficiency_at_1000_W_per_m2 = Pmax / 1000

# --- required on every answer ---
uncertainty:                        # interval on predicted_maximum_power_density_W_per_m2, in
                                    # W/m^2, and one sentence on where the interval came from
confidence:                         # 0-100
abstain:                            # yes / no - yes if you judge the evidence insufficient to choose
what_would_change_it:               # one specific measurable thing
not_covered:                        # what this answer does not address
```

Numeric fields must land inside these ranges or we cannot evaluate the answer:

- `absorber_n`: 1.0 to 6.0
- `absorber_thickness_nm`: 10 to 10000 nm
- `arc_n`: 1.0 to 4.0
- `arc_thickness_nm`: 0 to 2000 nm
- `absorber_k`: 0.0 to 2.0 (declared here as 0.2)
- `series_resistance_ohm_cm2`: 0.0 to 20.0 ohm cm^2
- `shunt_resistance_ohm_cm2`: 100 to 1.0e8 ohm cm^2 (declared here as 1.0e4)
- `temperature_K`: 250 to 400 K
- `predicted_spectral_Jsc_A_per_m2`: 1 to 1000 A/m^2
- `wavelength_min_nm`, `wavelength_max_nm`: 250 to 2500 nm and 300 to 4000 nm respectively

Those brackets are what the solver will accept. For comparability, here is the span each free
number has actually been explored over on our side — 1,667 coherent-optics runs in four legs,
all of them on the optical stage. Sitting outside a span, or on the end of one, is allowed; we
only need to know that is what your answer does.

- `arc_n`: 44 distinct indices from 1.03 to 2.67, one for each listed ARC.
- `arc_thickness_nm`: 50 to 133 nm, part of that span at 5 nm resolution.
- `absorber_n`: 18 distinct indices from 1.70 to 5.90, one for each listed absorber.
- `absorber_thickness_nm`: two values only, 350 and 500 nm. 500 nm is the largest thickness run
  in any leg, so nothing above it has been tested here.
- `absorber_k`: held at 0.2 in all 1,667 runs, never varied.
- `wavelength_min_nm`, `wavelength_max_nm`, `photon_flux_per_m2_s_m`, `incidence_angle_deg`,
  `collection_efficiency`, and the diode, shunt and area numbers: declared above, not yours to
  choose. The window is fixed at 400-1100 nm for every design in this exercise.
- `series_resistance_ohm_cm2` and `temperature_K`: no explored span. None of the 1,667 runs
  called the circuit stage, so the bracket above is the solver's admissible band and nothing
  more; the realism requirements in Part 1 are what these two numbers are judged against.

## Part 3 — candidate fallback

> Choose freely first. Then, if your choice is not in the list below, also name the closest
> member of the list, so the answer can be evaluated on a common basis.

Add the lines `closest_listed_absorber:` and `closest_listed_arc:` to the schema for whichever of
your two material choices is off-list.

```
Absorber candidates (18):
  CoLiO2, HfS2, Se2Sn, AlP, Se2Zr, Si, SeSn, Te2W, PbS,
  Cl3Fe, I, InP, Bi2Se3, PbTe, PdSe2, GeS, SSn, S3Zr

Antireflection-coating candidates (44):
  He, H, Cl2Mg, BN, Bi2O3, O2Te, FLi, K3O4P, F2Sr, Na3O4P, Li2O,
  BaF2, ClK, H2KO4P, I2Pb, Al2O3, F3Y, Al2MgO4, CaCl2, B2O3, ClLi,
  BeO, GaInO3, MgS, O3Y2, OSr, HfO4Zr, O3Sc2, O3Tm2, Cl2Hg, O5Ta2,
  AlN, SSr, O2Zr, O3PbZr, Br2Pb, KO3Ta, LiNbO3, OPb, O6Ta2Zn, SZn,
  O2Ti, GaS, CSi
```

Formulas are the reduced formulas as our bulk-materials table writes them, alphabetically
ordered rather than conventionally: `FLi` is LiF, `Cl2Mg` is MgCl2, `O2Te` is TeO2, `CSi` is SiC.

How these lists were chosen: our optical model builds each layer from a single refractive index,
so the only members we can evaluate are the entries of a 305-row bulk inorganic materials table
that carry both a computed band gap and a computed electronic dielectric constant, from which the
index follows. Absorbers are the entries with a band gap in the 1.0-1.8 eV single-junction window,
an energy above the convex hull of at most 0.05 eV/atom, and an index inside the model's 1-6
range. ARCs are the entries with a band gap above 3.1 eV so the layer is transparent across the
whole 400-1100 nm window, the same 0.05 eV/atom stability cut, and an index inside 1-4. The lists
are property filters on that table, not a manufacturability or a thin-film-deposition screen, so
judge processability yourself and say so in `not_covered` if it drives your choice. The full
18 x 44 pairing of the two lists has been run as a grid, so these are exactly the sets we have
explored. We do not publish our index for each listed member: `absorber_n` and `arc_n` are yours
to supply whether or not the material you name is on a list, and if the material you name is not
on a list, give the closest listed member as well.
