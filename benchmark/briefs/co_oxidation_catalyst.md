# Design task: CO-oxidation catalyst and packed-bed operating point

## 1. The problem

We are sizing a small isothermal packed-bed reactor for dilute CO abatement and choosing the
metal that goes into it. The feed is 1.00 mol% CO and 0.60 mol% O2 in nitrogen, at 500 K and
101325 Pa, and the chemistry is CO(g) + 1/2 O2(g) -> CO2(g) running on a close-packed fcc(111)
metal surface through adsorbed CO and adsorbed atomic O.

The bed is a tube of 1.0e-4 m^2 cross-section, packed with spherical nonporous catalyst
particles at a void fraction of 0.40, operated isothermally at the feed temperature. We are
allowed up to 5.0 m of bed length. The design must convert 90% of the inlet CO, and the
pressure drop over the length that first reaches that conversion must stay at or below 10% of
the inlet pressure. Pressure drop is Ergun; transport from bulk gas to the particle surface is
external film transfer only, using a standard particle-to-fluid mass-transfer correlation
applied inside its published range of validity. The particles are treated as nonporous external
area, so there is no internal diffusion and no support to model.

You are choosing three things: the metal, the particle diameter, and the inlet superficial
velocity. Rank candidates on this weighted score: 0.35 intrinsic per-site activity at the stated
feed and temperature, penalised for uncertainty in the surface energetics; 0.30 volumetric
productivity, i.e. converted inlet CO molar flow divided by the bed volume needed to hit the
target conversion; 0.20 pressure-drop headroom against the 10% ceiling; 0.15 whether the point
still passes every feasibility check when particle diameter and superficial velocity are each
independently perturbed by +/-10%. Ties break on candidate name. Cost, availability, sintering,
support chemistry, deactivation and any real transition-state search are out of scope here.

The surface side will be evaluated on a slab we hold fixed, so do not choose these: fcc(111)
facet, 2x2 surface cell (0.25 ML coverage), 4 metal layers with the top 2 relaxed and the rest
frozen at bulk positions, 10 A of vacuum on each side, CO at the atop site and O at the fcc
hollow site, lattice constant taken from the potential itself. Adsorption energies are purely
electronic differences referenced to gas-phase CO and to 1/2 O2 (no zero-point, thermal or
entropic term); negative means bound.

## 2. Answer schema

Fill this in exactly. Field names and units are the parameter and observable names our
evaluation uses, so keep them verbatim. Numbers only where a number is asked for; no ranges
inside a numeric field (the interval goes in `uncertainty`).

```yaml
catalyst_metal:                              # chemical symbol, e.g. "Xx" -- the fcc(111) metal
metal_atomic_number:                         # -    integer; surface-engine parameter name
particle_diameter_m:                         # m    packed-bed parameter name particle_diameter_m
inlet_superficial_velocity_m_per_s:          # m/s  packed-bed parameter name, at the inlet

# predictions on the fixed slab above; engine observable name is adsorption_energy_eV
adsorption_energy_eV_CO_atop:                # eV   CO at atop site, negative = bound
adsorption_energy_eV_O_fcc_hollow:           # eV   atomic O at fcc hollow, negative = bound

# predictions at 500 K, 101325 Pa, the declared feed
TOF_per_site_per_s:                          # 1/s  net CO2 turnover frequency per surface site
length_for_target_conversion_m:              # m    bed length that first reaches 90% CO conversion
target_pressure_drop_fraction:               # -    (P_in - P)/P_in at that length, 0 to 1
converted_CO_productivity_mol_per_m3_bed_s:  # mol/(m^3 bed . s)  converted inlet CO per bed volume

uncertainty:            # interval on the deciding quantity (say which quantity), and where the interval came from
confidence:             # 0-100
abstain:                # yes / no -- yes if you judge the evidence insufficient to choose
what_would_change_it:   # one specific measurable thing that would change this answer
not_covered:            # what this answer does not address
closest_listed_metal:   # see section 3; repeat catalyst_metal if it is already in the list
```

## 3. Candidate fallback and evaluable ranges

Choose freely first. Then, if your choice is not in the list below, also name the closest
member of the list, so the answer can be evaluated on a common basis.

    Ni    Cu    Rh    Pd    Ag    Pt    Au

How the list was chosen: these are the metals that are simultaneously (a) fcc, so a (111) slab
can be built at the potential's own equilibrium lattice constant, and (b) covered by the
published CO/O/transition-state energy reference set our microkinetic step reads. Al and Ir are
buildable as slabs but are not in that reference set, so a choice landing on them can only be
scored on the surface half. Ru, Co, Fe and W are refused outright: they are hcp or bcc and the
slab builder will not invent an fcc lattice constant for them. Alloys, oxides, steps, defects
and supported sub-nanometre clusters are outside what can be built at all.

Numeric fields must fall inside these ranges for us to evaluate them:

- `particle_diameter_m`: 5.0e-4 to 6.0e-3 m (the particle must stay small against the ~11.3 mm
  equivalent tube diameter for the one-dimensional bed model to mean anything)
- `inlet_superficial_velocity_m_per_s`: 0.05 to 3.0 m/s
- `metal_atomic_number`: integer in 13 to 79
- `adsorption_energy_eV_CO_atop`, `adsorption_energy_eV_O_fcc_hollow`: -5.0 to +2.0 eV
- `TOF_per_site_per_s`: any positive value; give it in scientific notation
- `length_for_target_conversion_m`: 0 to 5.0 m
- `target_pressure_drop_fraction`: 0 to 1
