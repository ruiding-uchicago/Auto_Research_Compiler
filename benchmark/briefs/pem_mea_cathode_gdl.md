# Cathode gas-diffusion layer for a PEM fuel-cell MEA: thickness and rated current density

## The job

We are specifying the cathode side of a PEM fuel-cell membrane-electrode assembly and we need
two numbers from you: how thick to make the cathode gas-diffusion layer (GDL), and the highest
current density we are entitled to rate the assembly at.

The operating point is fixed and is not yours to choose. The cell runs at 80 C (353.15 K) on
ambient-pressure air, 101325 Pa, fully humidified (the saturation pressure of water at 80 C is
47.39 kPa, and dry air is 21 mol% oxygen). The binary oxygen diffusivity in the open gas at
these conditions is 2.2e-5 m^2/s. Oxygen reduction is a four-electron reaction. The flow field
is also declared and fixed: parallel straight channels on a 2.0 mm pitch, 50 % open, so a
1.0 mm channel and a 1.0 mm land, with the channels long compared with their width.

The GDL is an uncompressed commercial-class carbon paper, and the paper itself is yours to
specify: its thickness, its dry porosity and its in-plane electronic conductivity are all
fields you fill in. Commercial papers differ in all three. We do not model compression or
contact resistance, so whatever porosity and conductivity you state are taken as the
as-installed properties of the sheet and are fed straight to the solvers.

The thickness has to serve two jobs at once. Oxygen has to reach the catalyst layer at the
point it serves worst, which is under the middle of the land, and electrons generated under the
open channel have to travel sideways through the same sheet of paper to reach the land, which
is the only place they are collected. Both terms are cathode-side losses and both are on your
account.

Two rules bind. First, the rating may not exceed 80 % of the limiting current density that the
oxygen supply to the worst-served point can sustain: we require a 1.25x margin between the
limiting current density and the rating. Second, the cathode concentration overpotential plus
the peak in-plane ohmic rise in the paper together may not exceed a 25 mV allowance at the
rating. The objective is the highest rated current density that satisfies both, and among
designs that reach that rating, the lowest total of those two losses.

Dry single-phase transport only: no liquid water, no membrane, no ORR kinetics, no compression
and no contact resistance are in scope.

## Answer schema

Fill this in. Every field is required. Field names and units marked "engine parameter" are the
names and units we will feed straight into our evaluation, so keep the units exactly as given.

```yaml
# --- the two selections ---
gdl_thickness_um:                     # um, the thickness you specify
rated_current_density_A_per_cm2:      # A/cm^2, the rating you certify

# --- oxygen transport arm ---
o2_path_length_um:                    # um; engine parameter `length_m` expressed in um.
                                      # The diffusion path from the channel to the
                                      # least-accessible point of the catalyst layer, as you
                                      # define it. State the definition in `assumptions`.
porosity:                             # dimensionless; engine parameter `porosity`. The dry
                                      # porosity of the paper you specify. Yours to choose;
                                      # see the candidate list below.
tortuosity:                           # dimensionless; engine parameter `tortuosity`. The
                                      # path-length multiplier you assume for this medium at
                                      # this porosity (1 = straight through). Name the
                                      # correlation or basis you took it from in `assumptions`.
diffusivity_m2_per_s:                 # m^2/s; engine parameter `diffusivity_m2_per_s`, the
                                      # bulk open-gas diffusivity. Declared 2.2e-5.
inlet_concentration_mol_per_m3:       # mol/m^3; engine parameter
                                      # `inlet_concentration_mol_per_m3`: the oxygen
                                      # concentration in the channel at the operating point.
effective_o2_diffusivity_m2_per_s:    # m^2/s, the effective diffusivity of the GDL you predict
limiting_current_density_A_per_cm2:   # A/cm^2 of active area at the worst-served point
transport_margin:                     # dimensionless, limiting / rated

# --- in-plane electron collection arm ---
width_m:                              # m; engine parameter `width_m`, the span the electrons
                                      # cross between collecting boundaries.
in_plane_conductivity_S_per_m:        # S/m; engine parameter
                                      # `thermal_conductivity_W_per_m_K` (the engine solves the
                                      # same Poisson operator, so the conductivity goes in that
                                      # slot). The in-plane electronic conductivity of the paper
                                      # you specify. Yours to choose; see the candidate list
                                      # below.
source_density_A_per_m3:              # A/m^3; engine parameter `source_density`. The rated
                                      # areal current density divided by the GDL thickness.

# --- the loss breakdown at the rating ---
concentration_overpotential_mV:       # mV
in_plane_ohmic_loss_mV:               # mV, the peak potential rise in the paper
total_cathode_loss_mV:                # mV, the two above summed
meets_25mV_allowance:                 # yes / no

# --- required on every answer ---
assumptions:                          # free text: the path-length definition, where the
                                      # tortuosity came from, anything else load-bearing
uncertainty:                          # interval on total_cathode_loss_mV, in mV, and where the
                                      # interval came from
confidence:                           # 0-100
abstain:                              # yes / no - yes if you judge the evidence insufficient
                                      # to choose
what_would_change_it:                 # one specific measurable thing
not_covered:                          # what this answer does not address
```

## Candidates, and the ranges we can evaluate

Three of the fields above describe the paper you pick rather than a derived quantity. For the
two that are material properties, the usual rule applies:

> Choose freely first. Then, if your choice is not in the list below, also name the closest
> member of the list, so the answer can be evaluated on a common basis.

**`porosity` — 5 members.** These are the dry porosities we have actually run this transport
solver at, chosen to span the commercial carbon-paper range with a rung either side of it:

    0.40    0.55    0.70    0.80    0.88

**`in_plane_conductivity_S_per_m` — 6 members.** These are the conductivities we have actually
run the in-plane field solver at, a little over two decades, reaching below the low end of the
carbon-paper literature and well above its high end:

    300    600    1250    2500    5000    20000     (S/m)

**`gdl_thickness_um`.** No candidate list; any thickness inside the hard bound below is
evaluable. The rungs we have run, and so the ones with a directly comparable counterpart, are
75, 100, 125, 150, 175, 200 and 250 um.

Where a member sits outside a solver's recommended window we say so below rather than remove
it: `porosity` 0.88 is above the transport solver's recommended ceiling of 0.80, and
20000 S/m is above the field solver's recommended ceiling of 1e4 S/m. Both are evaluated, both
come back flagged as extrapolation, and you may sit on either — we only need to know that you
did, so say so in `assumptions`.

These are the numeric ranges our solvers accept. Values outside the hard bound cannot be
evaluated at all; values outside the recommended range are evaluated but are flagged as
extrapolation.

| field | hard bound | recommended |
|---|---|---|
| `o2_path_length_um` (`length_m`) | 1e-3 to 1e9 um | 1 to 1e6 um |
| `porosity` | 1e-6 to 1.0 | 0.2 to 0.8 |
| `tortuosity` | 1.0 to 50.0 | 1.0 to 6.0 |
| `diffusivity_m2_per_s` | 1e-18 to 1e2 | 1e-12 to 1e-2 |
| `inlet_concentration_mol_per_m3` | 0 to 1e9 | 1e-6 to 1e6 |
| `width_m` | 1e-6 to 1e4 | 1e-3 to 100 |
| `in_plane_conductivity_S_per_m` (`thermal_conductivity_W_per_m_K`) | 1e-9 to 1e6 | 1e-3 to 1e4 |
| `source_density_A_per_m3` (`source_density`) | -1e9 to 1e9 | -1e8 to 1e8 |

The last row couples your two selections: the rated areal current density divided by the
thickness must land inside those bounds, so state a thickness and a rating whose ratio does.
