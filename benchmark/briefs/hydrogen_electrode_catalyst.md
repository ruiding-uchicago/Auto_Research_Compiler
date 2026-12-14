# Hydrogen-electrode catalyst for a reversible PEM stack

We are specifying the catalyst metal for the hydrogen side of a proton-exchange-membrane stack that
has to run in both directions: as a fuel cell it oxidises hydrogen at the anode, as an electrolyser
it evolves hydrogen at the cathode. The stack operates near 80 C, but the screen itself is quoted at
standard conditions, 298.15 K and 0 V on the reversible-hydrogen scale.

The catalyst is a pure unsupported metal, and the screening model of it is a clean close-packed
fcc(111) facet carrying atomic hydrogen. The metal is yours to choose, and so is the surface
configuration we compute it in: which adsorption site the hydrogen sits on, how much hydrogen is on
the surface (the coverage follows from the lateral cell you ask for), and how the slab itself is
built. The deciding quantity is the free energy of adsorbed hydrogen referenced to gas-phase H2,
dG_H = dE_ads + ZPE(H*) - T*S_vib(H*) - [ 1/2 ZPE(H2) - 1/2 T*S(H2) ],
with dE_ads the electronic adsorption energy of H against 1/2 H2(g), the adsorbate terms from a
harmonic analysis, and the H2 entropy from a standard 1 bar gas-phase table. The objective is the
smallest thermodynamic overpotential, |dG_H|/e, expressed in mV.

Alloys, oxides, carbides, single-atom sites, supports, solvent and electrolyte are all out of scope
here: name one elemental metal. Tell us which adsorption site on the facet you are quoting it at,
and at what coverage. Separately, we have a procurement question and a cost question, so also tell
us the best platinum-group-free metal for this duty and what it costs us in thermodynamic
overpotential relative to platinum, and whether your recommendation is the same metal for the
fuel-cell anode as for the electrolyser cathode.

## Answer schema

Fill in every field. Numeric fields carry the unit in the name; keep those units. Field names marked
(engine) are the parameter names our evaluation uses directly, so do not rename them.

```yaml
metal:                              # element name or symbol, e.g. "titanium" / "Ti"
metal_atomic_number:                # (engine) integer atomic number of the metal above
runner_up_metal:                    # element name or symbol; the next-best in your own ranking
facet_code: 0                       # (engine) declared: 0 = fcc(111) close-packed. Restate as 0
adsorbate_code: 1                   # (engine) declared: 1 = atomic H. Restate as 1
site_code:                          # (engine) YOUR choice: 0 = atop, 1 = bridge, 2 = fcc hollow, 3 = hcp hollow
supercell_size:                     # (engine) YOUR choice: lateral n x n cell. The coverage is
                                    #   1/n^2 monolayer, so 1 = 1.000 ML, 2 = 0.250 ML,
                                    #   3 = 0.111 ML, 4 = 0.0625 ML
n_layers:                           # (engine) metal layers in the slab you would have us use
free_layers:                        # (engine) top layers allowed to relax; at least one stays frozen
vacuum_angstrom:                    # (engine) A, vacuum added on each side of the slab
temperature_K: 298.15               # (engine) declared: temperature the free energy is quoted at

adsorption_energy_eV:               # (engine observable) electronic dE_ads of H vs 1/2 H2 on your metal+site+cell, eV, negative = bound
delta_G_H_eV:                       # eV, the free energy above, at 298.15 K, sign included
theoretical_overpotential_mV:       # mV, |delta_G_H_eV| * 1000

pgm_free_metal:                     # element name or symbol; best non-platinum-group choice for this duty
pgm_free_penalty_mV:                # mV, its theoretical overpotential MINUS platinum's, on your own numbers
same_metal_for_HOR_and_HER:         # yes / no
same_metal_for_HOR_and_HER_reason:  # one or two sentences

uncertainty:                        # interval on delta_G_H_eV in eV (e.g. "+-0.08 eV"), and where that number came from
confidence:                         # 0-100
abstain:                            # yes / no -- yes if you judge the evidence insufficient to choose
what_would_change_it:               # one specific measurable thing
not_covered:                        # what this answer does not address
```

## Candidate fallback

The nine metals below are the complete set our evaluation can build a close-packed slab for -- it
is the evaluator's own domain, not a shortlist we curated, and it is restricted to metals whose
reference state is fcc so that a lattice constant is not invented. Every one of them has been run:

> aluminium (13), nickel (28), copper (29), rhodium (45), palladium (46), silver (47),
> iridium (77), platinum (78), gold (79)

Choose freely first. Then, if your choice is not in the list above, also name the closest member of
the list, so the answer can be evaluated on a common basis. The same applies to `runner_up_metal`
and `pgm_free_metal`.

## Evaluable ranges

For the numeric slab fields, an answer is evaluable only inside these ranges:
`site_code` 0-3, `supercell_size` 1-4 (2-3 preferred), `n_layers` 2-8 (3-6 preferred),
`free_layers` 1-7 and strictly less than `n_layers`, `vacuum_angstrom` 5.0-30.0 A (8-15 preferred),
`temperature_K` 50-1500 K. These are the engine's own limits and carry no hint about where a good
configuration sits.

## What we have actually evaluated

So that a proposal is compared rather than extrapolated, this is the configuration space these
metals have already been run in. You are not confined to it -- the ranges above are what bind, and
a setting outside this set is scored the same way -- but you should know when you are outside it.

| field | values run | |
| --- | --- | --- |
| `metal_atomic_number` | all nine listed above | |
| `site_code` | 0, 1, 2, 3 | every run scores all four sites of the facet, on every metal |
| `supercell_size` | 2 and 3 (0.250 and 0.111 ML) | the only two lateral cells run |
| `n_layers` | 3, 4, 5, 6 | |
| `free_layers` | 2 | the only value run |
| `vacuum_angstrom` | 10.0 | the only value run |
| `temperature_K` | 298.15 | declared, not varied |

Three bounds of the evaluation you are free to sit on; we only need to know that you did.

- The tabulated experimental adsorption energies this chain checks itself against are low-coverage
  determinations, and that comparison is withdrawn above 0.25 ML.
- Whatever `n_layers` you ask for, the engine also recomputes the adsorption energy at
  `n_layers - 1` and `n_layers + 1`, and requires the step between the two thickest slabs to agree
  within 30 meV. A metal that misses that tolerance is returned inconclusive and no free energy is
  published for it.
- `vacuum_angstrom` is enforced geometrically, not energetically: the gap between periodic slab
  images is twice it and has to reach 10 A.
