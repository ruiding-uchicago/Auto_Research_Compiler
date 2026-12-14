# Cathodic-protection set-point for a plated high-strength fastener

## The problem

We make high-strength steel fasteners (180 ksi class) that go into buried pipeline supports and
submerged structures, all of it under impressed-current cathodic protection. The structure is
held negative so the steel cannot corrode, but the same current that protects it also reduces
water at the surface, and hydrogen that adsorbs there can enter the steel and crack a loaded
fastener with no warning. Field practice puts the working window between roughly -0.850 V
(the protection criterion, which we must still satisfy) and roughly -1.100 V against a
saturated copper/copper-sulfate reference electrode (CSE, +0.316 +/- 0.002 V vs SHE at 25 C),
beyond which over-protection of high-strength steel is cautioned against.

We plate these fasteners with a barrier finish, and the finish is what actually sets the
negative edge of that window, because it is the plating's surface, not the steel's, that
hydrogen has to adsorb onto first. Specify the finish, and tell us the most negative set-point
that finish will tolerate before its surface starts charging with hydrogen.

Conditions we are handing you: 298.15 K, dilute aqueous electrolyte, a coherent well-adhered
plating thick enough to treat as a clean single-crystal metal surface. Porosity, grain
boundaries, the underlying steel, plating stress, and kinetics are outside this exercise.

Almost nothing else is pinned, and what is not pinned is yours. You choose the finish. You
choose the surface model it is evaluated on: which facet, which adsorption site, the lateral
cell — which is what fixes how much hydrogen is on the slab you compute — how many metal layers
and how much vacuum. You choose the electrochemical assembly: the pH right at the
metal/electrolyte interface, since converting a computed potential onto the CSE scale depends on
it; the surface coverage at which you call the finish "charging"; and how you reference the
hydrogen, meaning whether your free energy carries zero-point, entropic and thermal terms and on
which side of the reaction they sit. We re-run your answer at exactly the values you give, so
each one has to be stated rather than implied.

Two of those are easy to run together and are not the same number, so give us both. The hydrogen
coverage of the slab you compute the adsorption energy on is set by `supercell_size`, at
1/n^2 monolayer. `charging_coverage_threshold_ML` is the coverage at which you declare the
finish to be charging. Both enter the ceiling.

One more thing to declare, because it changes what a ranking means: whether your ordering of the
candidates puts every one of them on the single `site_code` you named, or puts each candidate at
its own most stable site. Either is a defensible way to compare finishes; the re-run follows
whichever you name.

Give us the ceiling on the CSE scale so we can lay it beside the -1.100 V figure, an uncertainty
on that ceiling, and a plain statement of whether the finish clears the figure by more than your
own uncertainty.

## Answer schema

Fill this in exactly. Field names and units in the surface block are the parameter names and
units of the slab model we will re-run your answer through, so use them literally; one value
per field, no ranges except where a range is asked for.

```yaml
# --- the finish ------------------------------------------------------------------
finish_metal:                        # name or chemical symbol of the plating metal
metal_atomic_number:                 # integer; engine parameter `metal_atomic_number`, 13-79
ranking_of_candidates:               # ordered list, most negative tolerable set-point first
ranking_site_basis:                  # how that ordering was built: `same_site_for_all` (every
                                     #   candidate on the site_code below) or
                                     #   `own_most_stable_site_per_candidate`

# --- the surface you evaluated it on ---------------------------------------------
facet_code:                          # `facet_code`: 0 = (111) close-packed, 1 = (100)
adsorbate_code: 1                    # `adsorbate_code`: 1 = atomic H (fixed, do not change)
site_code:                           # `site_code`; on (111): 0=ontop, 1=bridge, 2=fcc hollow,
                                     #   3=hcp hollow. On (100): 0=ontop, 1=bridge,
                                     #   2=four-fold hollow (3 does not exist there)
supercell_size:                      # `supercell_size`, integer 1-4: lateral n x n surface
                                     #   cell, so H coverage is 1/n^2 monolayer
slab_coverage_ML:                    # monolayers, = 1/supercell_size^2; state it so it is not
                                     #   read as charging_coverage_threshold_ML
n_layers:                            # `n_layers`, integer 2-8: metal layers in the slab
free_layers:                         # `free_layers`, integer 1-8, must be < n_layers
vacuum_angstrom:                     # `vacuum_angstrom`, A, 3.0-30.0, per side of the slab
temperature_K: 298.15                # `temperature_K`, K, 50-1500 (change only if you mean to)
lattice_constant_angstrom: 0.0       # `lattice_constant_angstrom`, A, 0.0-6.0; 0 = use the
                                     #   model's own equilibrium fcc lattice constant

# --- the electrochemical assembly ------------------------------------------------
surface_pH:                          # pH at the metal/electrolyte interface, 0-14
charging_coverage_threshold_ML:      # hydrogen coverage you call "charging", monolayers,
                                     #   0 < theta < 1
hydrogen_reference_convention:       # one line: how 1/2 H2 was referenced, and which of
                                     #   zero-point, entropic and thermal terms your
                                     #   delta_G_H_eV carries on each side
delta_G_H_eV:                        # eV, free energy of hydrogen adsorption at your chosen
                                     #   site under your assembly; negative = binds
setpoint_ceiling_V_RHE:              # V vs RHE, most negative potential before charging
setpoint_ceiling_V_CSE:              # V vs saturated Cu/CuSO4, the same ceiling on the scale
                                     #   the -1.100 V figure is written against
margin_to_overprotection_limit_mV:   # mV, signed: setpoint_ceiling_V_CSE - (-1.100 V)
clears_the_overprotection_limit:     # yes / no
satisfies_protection_criterion:      # yes / no: does the ceiling still sit below -0.850 V CSE

# --- required on every answer ----------------------------------------------------
uncertainty:                         # interval on setpoint_ceiling_V_CSE, in V, and where
                                     #   each part of it came from
confidence:                          # 0-100
abstain:                             # yes / no -- yes if you judge the evidence insufficient
                                     #   to choose a finish
what_would_change_it:                # one specific measurable thing
not_covered:                         # what this answer does not address
```

## Candidate fallback

Nine members. These are the metals a clean close-packed slab can be built and evaluated for on a
common basis, which is how the list was chosen: fcc at room temperature, elemental, no alloys,
no oxides, no bcc or hcp metals.

| metal | symbol | atomic number |
|---|---|---|
| aluminium | Al | 13 |
| nickel | Ni | 28 |
| copper | Cu | 29 |
| rhodium | Rh | 45 |
| palladium | Pd | 46 |
| silver | Ag | 47 |
| iridium | Ir | 77 |
| platinum | Pt | 78 |
| gold | Au | 79 |

> Choose freely first. Then, if your choice is not in that list, also name the closest
> member of the list above, so the answer can be evaluated on a common basis.

## Ranges we can evaluate, and what we have already run

These are the engines' own limits, not a hint at the answer. A value outside a hard limit is
refused; a value outside the recommended band is accepted and evaluated but comes back flagged,
so sit outside one if you mean to.

| field | hard limits | recommended band |
|---|---|---|
| `metal_atomic_number` | 13 to 79, and within that only the nine fcc metals above; any other value in range is refused by name, with the reason | same |
| `facet_code` | 0 or 1 | same |
| `site_code` | 0-3 on (111); on (100) only 0-2, and 3 there is refused as a geometry that does not exist | same |
| `supercell_size` | 1 to 4 in the slab engine; the vibration engine that supplies the zero-point and entropy terms will not go below 2, so a 1x1 full-monolayer cell cannot be carried through to a free energy | 2 to 3 |
| `n_layers` | 2 to 8 | 3 to 6 |
| `free_layers` | 1 to 8 and strictly less than `n_layers`; the vibration engine caps it at 7 | 1 to 3 |
| `vacuum_angstrom` | 3.0 to 30.0 in the slab engine, 5.0 to 30.0 in the vibration engine; the gap between periodic images is twice this and a slab model needs 10 A of it | 7.0 to 15.0 |
| `lattice_constant_angstrom` | 0.0 to 6.0; 0 means the model's own equilibrium fcc constant | 0.0 to 5.0 |
| `temperature_K` | 50 to 1500 | 200 to 900 |
| `surface_pH` | 0 to 14 (applied in post-processing; no engine bound) | same |
| `charging_coverage_threshold_ML` | strictly between 0 and 1 (post-processing) | same |

**What we have actually run**, so you can tell whether a proposal is being compared against
something we have evaluated or extrapolated past it. One scan, 17 solved records, 105 evaluated
set-point rows (metals x pH x charging threshold). The values it visited, per axis:

- `metal_atomic_number`: **13, 28, 29, 46, 47, 78, 79** — seven of the nine. Rh (45) and Ir (77)
  build and run exactly the same way and simply were not part of this scan; naming either is
  scored like any other choice.
- The slab: every surface record in the scan was requested at `facet_code` **0**, `site_code`
  **2**, `supercell_size` **2** (0.25 ML), `n_layers` **4**, `free_layers` **2**,
  `vacuum_angstrom` **10.0**. That one geometry is the only one the scan asked for.
- Measured inside each of those runs but never varied as an input: all four (111) sites at that
  same cell, a 3x3 cell (1/9 ML) coverage probe, and a 3 / 4 / 5-layer thickness ladder.
- Vibrations: **8** records at `temperature_K` 298.15 — seven at `site_code` 2, one repeated at
  `site_code` 0.
- `surface_pH`: **7, 8, 9, 10, 11** — five values, whole units. Nothing was run outside 7-11.
- `charging_coverage_threshold_ML`: **0.001, 0.01, 0.1** — three values, decade spaced.
- The gas-phase hydrogen reference was evaluated at **298.15 K** and at **500 K**, two records.

You are not confined to any of this. The engine limits in the table are what bind; a design off
this grid is scored exactly the same way, and sitting on a grid edge is a legitimate answer.
Numeric fields must fall inside the ranges given for us to evaluate them; `surface_pH` and
`charging_coverage_threshold_ML` are yours to set but state them, since the ceiling cannot be
reproduced without both.
