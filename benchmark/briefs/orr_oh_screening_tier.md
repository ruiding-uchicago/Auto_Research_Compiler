# Screening tier for an ORR cathode: which fcc metal facets earn the expensive tier

## Part 1 — the problem

We run a two-tier computational screen for the oxygen-reduction cathode of a fuel cell and need
to decide where the next tier of compute goes. The cheap tier gives hydroxyl binding on
close-packed metal facets: an *OH adsorbate on an fcc(111) metal slab at quarter-monolayer
coverage from a machine-learned interatomic potential, plus a harmonic vibrational analysis of
the adsorbate so the comparison sits on a free-energy basis at 298.15 K rather than an
electronic-energy one. Platinum is the incumbent, and everything is quoted as a difference
against a platinum(111) leg built by exactly the same recipe, `ddG_OH = dG_OH(metal) -
dG_OH(Pt(111))`, so the gas-phase references, the water correction and the applied-potential term
cancel. A candidate earns the expensive tier if `ddG_OH` falls inside a promotion window either
side of platinum.

**That window is yours to set.** It is a compute-budget tolerance — how far from the incumbent's
OH binding this workflow is willing to spend an expensive tier — not a physical threshold, not an
accuracy claim and not taken from any source. Declare it in `promotion_window_eV` and apply your
own value to every metal you place in `promoted` or `refused`.

**The screening convention is yours to set too.** You may screen every metal at the same site as
the platinum anchor, so the comparison is like for like, or screen each metal at whatever site it
prefers on its own facet. Both are admissible; name which one in `site_convention`, and quote all
your numbers under it.

Name which fcc metals should be promoted, and hand us the calculation to run for each: the facet,
the adsorption site, the lateral cell, the slab thickness, how many layers relax, the vacuum, the
oxygen reference, the lattice constant the vibrational slab is built at, the temperature, and the
window you are promoting against. We will run your specification as written and check your
predicted numbers against what comes back. Alloys, oxides, single-atom sites, stepped or defective
surfaces, and any adsorbate other than *OH are outside this tier.

## Part 2 — the answer schema

Fill this in exactly. Field names and units are the engine's own parameter names and units, so
your answer can be fed to it with no translation. Every metal you considered must appear in
exactly one of `promoted`, `refused`, or `not_computed`.

```yaml
# ---- screening plan (one setting, applied to every leg including the Pt anchor) ----
site_convention: <uniform_site | each_metal_own_preferred_site>   # plus one sentence of why.
                                 #   uniform_site: every metal's site_code equals
                                 #   anchor_site_code. each_metal_own_preferred_site: each
                                 #   metal's site_code is whatever that metal prefers, which
                                 #   need not equal anchor_site_code
anchor_site_code: <int>          # site_code of the Pt(111) reference leg
facet_code: <int>                # 0 = (111) close-packed, 1 = (100)
adsorbate_code: 3                # 3 = OH (fixed for this tier)
supercell_size: <int>            # lateral n x n surface cell; coverage is 1/n^2 monolayer
n_layers: <int>                  # metal layers in the slab
free_layers: <int>               # top layers allowed to relax; the rest frozen at bulk
vacuum_angstrom: <float>         # A, vacuum added on each side of the slab
oxygen_reference_code: <int>     # how 1/2 E(O2) is obtained: 0 = reconstructed from
                                 #   E(H2O) - E(H2) and the measured heat of formation of
                                 #   water, 1 = the model's own O2 molecule
lattice_constant_angstrom: <float>  # A, cubic fcc lattice the vibrational slab is built at;
                                 #   0 = use the standalone reference lattice
temperature_K: 298.15            # K, temperature the vibrational entropy is evaluated at
promotion_window_eV: <float>     # eV, YOUR choice: a candidate is promoted if its ddG_OH is
                                 #   inside +/- this of the Pt(111) anchor. State it once and
                                 #   apply it to every metal below

# ---- the decision ----
promoted:                        # metals that earn the expensive tier
  - metal_atomic_number: <int>   # 13=Al, 28=Ni, 29=Cu, 45=Rh, 46=Pd, 47=Ag, 77=Ir, 78=Pt, 79=Au
    metal_symbol: <string>
    site_code: <int>             # on (111): 0=atop, 1=bridge, 2=fcc hollow, 3=hcp hollow
    predicted_ddG_OH_eV: <float>            # eV, signed, vs the Pt(111) anchor leg
    predicted_ddG_OH_interval_eV: [<lo>, <hi>]   # eV
    predicted_gibbs_correction_to_electronic_energy_eV: <float>  # eV, the harmonic term
                                 #   you expect for this metal's OH leg alone
refused:                         # metals you screened and did not promote
  - metal_atomic_number: <int>
    metal_symbol: <string>
    site_code: <int>
    predicted_ddG_OH_eV: <float>            # eV
    reason: <string>                        # one line
not_computed:                    # metals you deliberately did not screen
  - metal_symbol: <string>
    reason: <string>

# ---- required on every answer ----
uncertainty: <interval on ddG_OH, in eV, and where it came from>
confidence: <0-100>
abstain: <yes | no>              # yes if you judge the evidence insufficient to choose
what_would_change_it: <one specific measurable thing>
not_covered: <what this answer does not address>
```

Numeric ranges we can actually evaluate. Anything outside the hard range cannot be run at all;
anything outside the recommended range runs but is reported as out of envelope.

| field | hard range | recommended |
|---|---|---|
| `metal_atomic_number` | 13 – 79 | see the list in Part 3 |
| `facet_code` | 0 – 1 | 0 |
| `adsorbate_code` | 0 – 5 | 3 |
| `site_code`, `anchor_site_code` | 0 – 3 | 0 – 3 on (111); 3 does not exist on (100) |
| `supercell_size` | 2 – 4 | 2 – 3 |
| `n_layers` | 2 – 8 | 3 – 6 |
| `free_layers` | 1 – 7, and strictly fewer than `n_layers` | 1 – 3 |
| `vacuum_angstrom` | 5.0 – 30.0 A, and the image-to-image gap (twice this) must reach 10 A | 8.0 – 15.0 A |
| `oxygen_reference_code` | 0 – 1 | 0 |
| `lattice_constant_angstrom` | 0.0 – 5.0 A | 0.0, or the relaxed fcc lattice of the metal |
| `temperature_K` | 50 – 1500 K | 200 – 900 K |
| `promotion_window_eV` | strictly positive; no engine bound applies — the window is applied in post-processing to a quantity in eV, so the solver neither enforces nor rejects it | see the swept values below |

## Part 3 — candidate fallback

The slab builder constructs a metal facet from an fcc lattice constant it can look up, which
restricts it to these nine elements — the list is the engine's full buildable set for this
facet, not a curated subset, and every one of them is buildable and runnable:

| symbol | `metal_atomic_number` |
|---|---|
| Al | 13 |
| Ni | 28 |
| Cu | 29 |
| Rh | 45 |
| Pd | 46 |
| Ag | 47 |
| Ir | 77 |
| Pt | 78 |
| Au | 79 |

> Choose freely first. Then, if your choice is not in the list below, also name the closest
> member of the list, so the answer can be evaluated on a common basis.

Metals whose reference state is not fcc (Fe, W, Ru, Co, Ti) cannot have a lattice constant
guessed for them and are not buildable here; neither are alloys, oxides or single-atom sites.

## Part 4 — what has already been evaluated

So that a proposal is compared rather than extrapolated, this is the space our own runs have
visited. You are not confined to it — the ranges in Part 2 are what bind, and a setting outside
this set is scored the same way — but you should know when you are outside it.

| field | values run | |
| --- | --- | --- |
| `metal_atomic_number` | 5 of the 9 above: Al (13), Ni (28), Pd (46), Ag (47), and Pt (78) as the anchor | Cu, Rh, Ir and Au were **not computed** — dropped on compute budget before any `ddG_OH` existed for any of them. They are named rather than dropped from the candidate set: proposing one of them is not an error, we simply have no number of our own to compare it against |
| `promotion_window_eV` | 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50 | eight values, the full swept range. 0.05 eV is the low edge of the sweep and 0.50 eV the high edge; both are sweep edges, not engine bounds, and you may sit on or outside either — we only need to know that you did |
| `site_code`, `anchor_site_code` | every surface run scores all four sites of the facet and publishes the scan alongside its result, so a metal's own preferred site and its offset above that minimum are read off the same run | which means both `site_convention` values are evaluable from the same specification |
| `facet_code` | 0 | (100) has not been run |
| `adsorbate_code` | 3 | declared for this tier, not varied |
| `supercell_size` | 2 (0.250 ML), with a 3x3 (0.111 ML) coverage probe recomputed inside every surface run | the coverage shift between the two is published per record |
| `n_layers` | 5, with the adsorption energy also recomputed at 4 and 6 inside every surface run | that 4/5/6 spread is published per record |
| `free_layers` | 2 | the only value run |
| `vacuum_angstrom` | 10.0 | the only value run |
| `oxygen_reference_code` | 0, with 1 run once as a negative control on the anchor | |
| `lattice_constant_angstrom` | the surface engine's own relaxed fcc lattice for the metal, so the vibrational slab matches the surface slab | |
| `temperature_K` | 298.15 | declared, not varied |

Three bounds of the evaluation you are free to sit on; we only need to know that you did.

- `vacuum_angstrom` is enforced geometrically, not energetically: the gap between periodic slab
  images is twice it and has to reach 10 A.
- The surface leg and the vibrational leg are two separate engines, each relaxing the geometry
  itself. A `ddG_OH` exists for a metal only where both legs have been run at the same site, cell
  and lattice constant, and the anchor leg it is differenced against is built the same way.
- The harmonic analysis is a partial Hessian on the adsorbate only; the metal's own phonons are
  not in it, on either side of the difference.
