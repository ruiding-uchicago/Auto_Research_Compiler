# Sizing the membrane, the certified turndown and the anode PTL surface opening for a differential-pressure PEM electrolyser MEA

## The problem

We are specifying the membrane-electrode assembly for a differential-pressure PEM water-electrolyser stack. The cell runs at 80 C (353.15 K) and is **rated at 2.0 A/cm^2**; the cathode delivers hydrogen at **30 bar** while the anode side stays near ambient, so the pressure difference across the membrane is what drives hydrogen crossover.

Take the membrane as a hydrated PFSA film carrying a distributed platinum recombination catalyst, with these declared measured transport properties: hydrogen permeability **3.0e-14 mol/(m s Pa)**, written as solubility **2.0e-5 mol/(m^3 Pa)** times diffusivity **1.5e-9 m^2/s**; and recombination as a **first-order volumetric sink on dissolved hydrogen, rate constant 0.2 s^-1**, uniform through the film. The dissolved-hydrogen concentration at the cathode face follows Henry's law from the cathode pressure; the anode face is held at zero. The film's **through-plane proton conductivity is yours to choose and report** — on this chemistry it is set by hydration and equivalent weight, and we hold no single measured value for it.

The anode catalyst layer is **1.7 um** of iridium oxide, roughly 1 mg/cm^2 at about half porosity. Its **effective in-plane electronic conductivity is also yours to choose and report**: it is fixed by how the layer is made — loading, porosity, binder and ionomer fraction, sintering — not by the oxide alone.

The anode porous transport layer is sintered titanium. Wherever the titanium does not touch the catalyst layer, the current generated under that uncontacted opening has to travel **in-plane** through the catalyst layer to the nearest titanium contact, and that costs voltage. Treat one opening as a rectangular patch of catalyst layer with the surrounding titanium held at the contact potential. **Both the patch's short side and its aspect ratio are yours to choose and report.** A PTL surface can be finished several ways and they present different opening shapes — a sintered powder or spherical-particle surface gives near-equiaxed openings, an expanded mesh, a woven or a slotted/machined surface gives elongated ones — and we are not fixing which finish you specify.

Two rules bound the design.
**Safety.** The hydrogen content of the dry anode gas — crossover flux divided by (crossover flux + oxygen evolved at i/(4F)) — must stay below half the standard 4 vol% hydrogen-in-oxygen lower flammability limit, with a further factor-of-1.25 margin required on top of that. This rule has to hold at the *lowest* load the stack is certified to operate at, not merely at rating, because the evolved oxygen that dilutes the crossover falls with current while the crossover does not.
**Ohmic.** Evaluated at the rated 2.0 A/cm^2, the membrane's through-plane proton drop plus the in-plane current-collection loss across one uncontacted PTL opening must together fit inside a **450 mV** anode-side ohmic allowance.

Give us three numbers: the membrane thickness, the deepest turndown you would certify (i.e. the lowest minimum current density), and the coarsest uncontacted PTL surface opening the remaining allowance still permits. The objective is to certify the deepest turndown you can defend; among thicknesses that reach the same depth, prefer the one with the lower membrane ohmic loss. Report the quantities the two rules are decided on, so the design can be checked.

## Answer schema

Fill this in. Numbers only where a number is asked for, each with the unit shown. Field names and units are the ones our evaluation harness feeds straight to its solvers.

```yaml
# --- the design ---
membrane_thickness_m:            <number>   # m; the permeation solver's `length_m`
certified_minimum_current_density_A_per_m2: <number>   # A/m^2 (multiply A/cm^2 by 1e4)
certified_turndown_ratio:        <number>   # -; 2.0e4 A/m^2 rating divided by the line above
membrane_proton_conductivity_S_per_m: <number>   # S/m; through-plane, at the operating point;
                                            #    enters the ohmic arithmetic as i*t/sigma
catalyst_layer_electronic_conductivity_S_per_m: <number>   # S/m; the anode catalyst layer's
                                            #    effective in-plane electronic conductivity; the
                                            #    field solver's isotropic conductivity input,
                                            #    `thermal_conductivity_W_per_m_K`
ptl_surface_opening_m:           <number>   # m; the SHORT side of the uncontacted opening,
                                            #    the field solver's `width_m`
ptl_opening_aspect_ratio:        <number>   # -; long side / short side, i.e. `height_m` / `width_m`;
                                            #    1.0 is an equiaxed (square) opening

# --- the quantities the two rules are decided on ---
anode_h2_vol_fraction_at_minimum_load: <number>   # -, fraction not percent; H2 in dry anode gas
                                                  #   at the certified minimum load
crossover_ceiling_vol_fraction:  <number>   # -; the ceiling you applied, from the safety rule
membrane_ohmic_loss_V:           <number>   # V, through-plane, at the rated 2.0e4 A/m^2
catalyst_layer_spreading_loss_V: <number>   # V, peak in-plane rise across one opening,
                                            #   at the rated 2.0e4 A/m^2
total_anode_ohmic_loss_V:        <number>   # V; the two lines above summed, against 0.450 V

# --- the supporting numbers (optional but scored if present) ---
anode_h2_flux_mol_per_m2_s:      <number>   # mol/(m^2 s) reaching the anode face at the
                                            #   certified minimum load
apparent_diffusivity_m2_per_s:   <number>   # m^2/s; the permeation solver's observable
                                            #   `effective_diffusivity_m2_per_s`

# --- required on every answer ---
uncertainty:          <interval on the deciding quantity — the anode H2 volume fraction at the
                       certified minimum load — as low/high in the same units, plus one line
                       saying where the interval came from>
confidence:           <0-100>
abstain:              <yes | no>            # yes if you judge the evidence insufficient to choose
what_would_change_it: <one specific measurable thing>
not_covered:          <what this answer does not address>
```

## The rungs we hold runs on

> Choose freely first. Then, if your choice is not one of the rungs below, also name the closest
> rung, so the answer can be evaluated on a common basis.

No material is being selected here — the three fields below are numbers, not names, so the list
restricts nothing you can run. It is the set of rungs we have solves at, and naming one is what
lets us put your number next to ours. **13 rungs across three axes.** The two conductivity ladders
and the aspect-ratio ladder come from a 112-solve `skfem_poisson` field study over openings x
aspect ratios x catalyst conductivities, plus an arithmetic membrane-conductivity ladder run
beside it; they are the rungs actually visited, not the whole admissible band.

| field | rungs visited | grid edges |
|---|---|---|
| `ptl_opening_aspect_ratio` | 1.0 · 2.0 · 4.0 · 10.0 (4) | 1.0 is the lower edge — an equiaxed opening; below 1.0 is the same rectangle relabelled. 10.0 is the highest we ran. |
| `catalyst_layer_electronic_conductivity_S_per_m` | 500 · 1000 · 2000 · 5000 (4) | 500 and 5000 S/m are both grid edges; the solver itself goes further (see below). |
| `membrane_proton_conductivity_S_per_m` | 2 · 5 · 10 · 15 · 20 (5) | 2 and 20 S/m are both grid edges. This one reaches no solver — the through-plane drop is the arithmetic i*t/sigma — so it carries no envelope bound of its own. |

You may sit on an edge; we just need to know that you did. If you hold a better value for the
layer you are specifying than a rung — a measured in-plane sheet conductance, a measured
through-plane conductivity at a stated hydration — use yours and say so. The numbers are what get
run; the rung is only for bookkeeping.

## Ranges we can evaluate

For us to run your answer through our solvers, each number must fall inside the range its solver
accepts. These are the solvers' own bounds, not a hint about where the answer sits. The first
range is the hard limit; the second, where given, is the band the solver is intended to be used in
and where we can compare most cleanly.

- `membrane_thickness_m` — hard bounds 1e-9 to 1e3 m; the permeation solver's recommended band is 1e-6 to 1 m. Anything from 1 um to 1 mm is comfortably evaluable.
- `ptl_surface_opening_m` — 1e-6 to 1e-2 m (1 um to 10 mm). Set by the field solver's domain-side bounds after the problem is restated at a convenient length scale.
- `ptl_opening_aspect_ratio` — the *same* domain bounds apply to the long side as to the short one, so the constraint is `ptl_surface_opening_m` x `ptl_opening_aspect_ratio` <= 1e-2 m as well as `ptl_surface_opening_m` >= 1e-6 m. Report an aspect ratio >= 1.0.
- `catalyst_layer_electronic_conductivity_S_per_m` — hard bounds 1e-9 to 1e6 S/m as the field solver's `thermal_conductivity_W_per_m_K`; recommended band 1e-3 to 1e4.
- `certified_minimum_current_density_A_per_m2` — greater than 0 and not above the declared rating, 2.0e4 A/m^2. This one is bounded by the problem statement, not by a solver.
- `anode_h2_vol_fraction_at_minimum_load` — a fraction in [0, 1].
- `membrane_proton_conductivity_S_per_m` — positive; no solver bound, since it enters arithmetically.
- Voltages in V, positive.

Values outside these ranges are reported back as out-of-envelope rather than scored, so keep the design inside them.
