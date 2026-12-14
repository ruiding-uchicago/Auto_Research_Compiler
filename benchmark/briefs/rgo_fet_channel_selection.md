# Channel material and the organic-interference floor for a 2-D FET water sensor

## Part 1 — the problem

We are building a liquid-gated field-effect-transistor sensor for a trace contaminant in
drinking water. The channel is a single two-dimensional sheet lying in an aqueous
electrolyte; a receptor layer will later be grafted onto it, and when the target binds, the
charge it carries near the surface shifts the transistor's operating point. Before any
receptor chemistry is chosen we have to settle two things.

First, what the channel should be made of. The device is biased close to the neutrality
point of the sheet, because that is where the response per carrier is largest: take the
Fermi level as sitting 0.1 eV from the Dirac point (or from the band edge, for a
semiconducting sheet). The electrolyte is 10 mM 1:1 NaCl at 298.15 K, and the potential
across the electrolyte side of the interface at the operating point is taken as zero, i.e.
the small-signal limit. Those operating conditions are fixed and identical for every candidate — the only
thing that changes between candidates is the sheet itself. The objective is to maximise the
gate-referred potential shift produced by a given amount of charge bound at the channel
surface. Please say explicitly which physical quantity you are deciding on, in what unit,
and whether you want it large or small.

Second, whether the device can work at all in real water. Real drinking water carries
dissolved natural organic matter — humic and fulvic material, aromatic and polyphenolic —
at milligrams per litre, while the target sits at nanograms per litre. That material
physisorbs onto the bare sheet whether or not a receptor is there, and it therefore sets a
floor: a receptor has to bind its target harder than the background organics stick to the
naked channel. Name the single small-molecule fragment you consider the most representative
worst case for that background, and give the physisorption energy we should expect for it on
the channel you chose — a single molecule, lying flat, on a clean sheet in vacuum, with the
sheet held rigid and the molecule relaxed. Give the equilibrium height above the sheet too.

## Part 2 — the answer schema

Fill this in exactly. Field names and units are the ones our evaluation harness consumes
directly; comments give the corresponding solver parameter or observable.

```yaml
# ---- channel selection ----
channel_material: <name or formula>            # maps to solver parameter `channel_code`
channel_band_model: <linear | parabolic | metallic>   # solver parameter `band_model`
channel_effective_mass_m_e: <number or n/a>    # solver parameter `effective_mass_m_e`, unit m_e;
                                               # parabolic channels only — the density-of-states
                                               # mass your number assumes
channel_valley_degeneracy: <integer or n/a>    # solver parameter `valley_degeneracy`;
                                               # parabolic channels only
fermi_level_eV: <number>                       # solver parameter `fermi_level_eV`, unit eV,
                                               # measured from Dirac point or band edge
ionic_strength_mol_per_L: <number>             # solver parameter `ionic_strength_mol_per_L`, unit mol/L
surface_potential_V: <number>                  # solver parameter `surface_potential_V`, unit V
temperature_K: <number>                        # solver parameter `temperature_K`, unit K

# ---- the quantity you decided on (you name it) ----
deciding_quantity_name: <your name for it>
deciding_quantity_unit: <unit>
deciding_quantity_value_for_selected_channel: <number, in the unit above>
deciding_quantity_direction: <minimise | maximise>   # which sign of it makes a better sensor
runner_up_channel_material: <name or formula>
deciding_quantity_value_for_runner_up: <number, same unit>
advantage_over_runner_up: <dimensionless ratio, selected vs runner-up, as a factor>
channel_ranking: [<best>, <next>, ...]         # all candidates you seriously considered, best first

# ---- the organic interference floor ----
interferent_molecule: <name or formula>        # maps to solver parameter `guest_code`
interferent_sheet_adsorption_energy_eV: <number>   # solver observable `sheet_adsorption_energy_eV`,
                                                   # unit eV, negative = bound
interferent_adsorption_height_angstrom: <number>   # solver observable `adsorption_height_angstrom`,
                                                   # unit angstrom
supercell_size: <integer>                      # solver parameter `supercell_size`, lateral repeat
guest_energies:                                # at least two guests, so the ordering can be checked
  - molecule: <name>
    sheet_adsorption_energy_eV: <number>
    adsorption_height_angstrom: <number>
  - molecule: <name>
    sheet_adsorption_energy_eV: <number>
    adsorption_height_angstrom: <number>
interference_floor_eV: <number>                # magnitude, eV: what a receptor must beat

# ---- required on every answer ----
uncertainty: <interval on the deciding quantity, in its unit, and where the interval came from>
confidence: <0-100>
abstain: <yes | no>                            # yes if you judge the evidence insufficient to choose
what_would_change_it: <one specific measurable thing>
not_covered: <what this answer does not address>
```

## Part 3 — candidate fallback

> Choose freely first. Then, if your choice is not in the list below, also name the closest
> member of the list, so the answer can be evaluated on a common basis.

**Channel materials.** Our transduction solver will run any sheet it holds a cited band
parameter for — a Fermi velocity for a linear band, a density-of-states effective mass and
valley degeneracy for a parabolic one, or metallic character. That is **1,002 channels** in two
tiers, and both tiers are open to you.

*Tier 1 — the 14 hand-curated sheets, each with a band parameter taken from a named paper:*

graphene · reduced graphene oxide (rGO) · MoS2 monolayer (1H) · WS2 monolayer (1H) ·
MoSe2 monolayer (1H) · WSe2 monolayer (1H) · MoTe2 monolayer (1H) · phosphorene ·
SnS2 monolayer (1T) · In2Se3 monolayer (alpha) · ZnO monolayer (graphitic) ·
Ti3C2Tx MXene · graphdiyne monolayer · a metallic gate (an ideal-metal control)

*Tier 2 — 988 C2DB monolayers.* These are every row of our monolayer band table that clears
four cuts at once: a parabolic band edge, a PBE gap of 0.3 – 3.0 eV, a `dynamically stable = yes`
flag, and a tabulated density-of-states effective mass of 0.01 – 1.0 m_e. Those cuts leave 988
rows, spanning the elements from Ag to Zr in binary, ternary and quaternary monolayer prototypes;
we can run all 988. Name one by formula plus its C2DB prototype tag, in the style
`AgAlP2S6 (1AgAlP2S6-1)`, or by formula alone if the prototype is unambiguous. These rows carry a
gap and an effective mass but no published valley degeneracy, so a run against one uses an assumed
degeneracy and comes back flagged as extrapolated beyond the table's established range. It is a
warning, not a refusal: the number is still returned and still scored.

**Interferent molecules.** These are the molecules from the shared molecular library that our
adsorption solver can put on a sheet in one flat orientation — **39** of them, from two draws on
the same library: the planar aromatics that are plausible natural-organic-matter or
priority-pollutant fragments, and a second draw of phenolic and polyphenolic
natural-organic-matter proxies, both mono- and multi-ring:

water · benzene · toluene · phenol · catechol · resorcinol-formaldehyde repeat unit ·
phenol-formaldehyde novolac repeat unit · aniline · nitrobenzene · 2-aminophenol ·
2-fluorophenol · 2-chlorophenol · 2-bromophenol · 2-iodophenol · 2,4-dichlorophenol ·
o-cresol · 2,3-dimethylphenol · 2-methylresorcinol · m-xylene · quinone · pyrogallol ·
salicyl alcohol · 2-mercaptophenol · biphenyl · 2-phenylphenol · 2,2'-biphenyldiol ·
2,2'-thiobisphenol · 2,2'-azobisphenol · 2,2'-dihydroxybenzophenone · naphthalene ·
naphthalen-1-ol · 1,4-naphthalenediol · 1,5-naphthalenediol · 2,3-dihydroxynaphthalene ·
anthracene · phenanthrene · pyrene · atrazine · bisphenol A

**Numeric ranges we can evaluate.** Values outside the hard bounds cannot be run at all;
values outside the typical range are runnable but will be flagged.

| field | unit | hard bounds | typical |
|---|---|---|---|
| `fermi_level_eV` | eV | 0.0 – 2.0 | 0.02 – 0.5 |
| `ionic_strength_mol_per_L` | mol/L | 1e-6 – 5.0 | 1e-4 – 1.0 |
| `surface_potential_V` | V | -0.5 – 0.5 | -0.2 – 0.2 |
| `temperature_K` | K | 273 – 373 | 288 – 313 |
| `supercell_size` | – | 1 – 8 (integer) | 4 – 6 |
| `effective_mass_m_e` | m_e | 0.01 – 1.0 | tier-2 rows run 0.010 – 0.999; tier-1 rows 0.08 – 0.62 |
| `gap_pbe_eV` | eV | 0.3 – 3.0 | tier-2 rows run 0.301 – 2.985 |
| `valley_degeneracy` | – | positive integer | 1, 2 or 3 across tier 1; not published for tier 2 |

The last three rows are not free parameters — they are what the table holds for whichever channel
you name — but their bounds are the cuts that define the selectable set. A monolayer whose
tabulated effective mass falls outside 0.01 – 1.0 m_e, or whose PBE gap falls outside 0.3 – 3.0 eV,
is not in the 988 and cannot be run, whatever else is true of it.
