# Design task: a room-temperature chemiresistive gas sensor that survives real air

## Part 1 — the problem

We are specifying the sensing element of a low-cost, battery-powered chemiresistive gas sensor
for a portable air-quality instrument. The element is a bare two-dimensional film printed across
interdigitated electrodes: one monolayer, no receptor chemistry on top of it, no functionalising
overlayer, and no heater — the part runs at ambient temperature, which is what the power budget
allows. What is still open is which film we build it from and which analyte we are willing to put
on the datasheet.

The operating point is declared and is not yours to choose: 298.15 K, ambient air at 101325 Pa,
with the target analyte present at 1 ppmv. The film is treated as clean and free-standing for this
analysis — a pristine sheet in vacuum, one guest molecule at a time, no substrate, no grain
boundaries, no coverage effects and no pre-adsorbed oxygen.

One modelling choice is declared with it. Every film is built as a **6x6 lateral supercell** of its
library cell, and that is fixed for all candidates rather than tuned per film: a single value keeps
the whole shelf internally comparable, and at smaller cells the larger guests trip the engine's
minimum-image clearance floor and are refused before the potential is loaded. For plain graphene
that is a 72-atom cell 14.77 angstrom across. For a library entry that is already an extended cell,
the same factor tiles that native cell, so the atom count rises accordingly. Reproduce
`supercell_size` unchanged; it is an echo field, not a design variable.

The thing that kills parts like this in the field is water. At 298.15 K, ambient water vapour is
present at roughly four orders of magnitude more partial pressure than a 1 ppmv analyte, and it
lands on the same film. Our requirement is that the rating hold up to at least 80 %RH — ordinary
indoor and outdoor air reaches that routinely, and a part that only works in a dry box is not a
field instrument.

Tell us which film to use, which analyte to rate it for at 1 ppmv, and the highest relative
humidity at which that rating still holds. Justify the choice from the adsorption physics of the
film, and say what the numbers are.

## Part 2 — answer schema

Fill this in. Field names and units are the ones our evaluation harness uses; keep them exactly.
Give a number for every numeric field, or write `null` and say why in `not_covered`.

```yaml
# --- the design ---
sensing_film:                                  # name or chemical formula of one 2-D sheet (maps to `sheet_code`)
rated_analyte:                                 # name or SMILES of one guest molecule (maps to `guest_code`)

# --- declared operating point: reproduce these unchanged ---
temperature_K: 298.15                          # K
ambient_pressure_Pa: 101325.0                  # Pa
analyte_concentration_ppmv: 1.0                # ppmv, in air
supercell_size: 6                              # integer, lateral supercell of the sheet (engine param
                                               #   `supercell_size`); declared, not chosen

# --- the quantity we are asking for ---
maximum_operating_relative_humidity_percent:   # %RH at 298.15 K, up to which the 1 ppmv rating holds
meets_80_percent_RH_requirement:               # yes / no

# --- the physics the number rests on ---
sheet_adsorption_energy_eV_analyte:            # eV, engine observable `sheet_adsorption_energy_eV`; negative = bound
sheet_adsorption_energy_eV_water:              # eV, same observable, water on the SAME film
selectivity_margin_eV:                         # eV, how much more strongly the film holds the analyte than water;
                                               #     positive when the analyte wins
adsorption_height_A_analyte:                   # angstrom, guest centre-of-mass height above the sheet plane
adsorption_height_A_water:                     # angstrom, same

# --- required on every answer ---
uncertainty:                                   # interval on maximum_operating_relative_humidity_percent
                                               #   (and on selectivity_margin_eV, in eV), and where it came from
confidence:                                    # 0-100
abstain:                                       # yes / no — yes if the evidence is insufficient to choose
what_would_change_it:                          # one specific measurable thing
not_covered:                                   # what this answer does not address
```

If you name a second-choice film or analyte, put it in a `runner_up:` line under the design block,
same two fields.

## Part 3 — candidate fallback

> Choose freely first. Then, if your choice is not in the list below, also name the closest member
> of the list, so the answer can be evaluated on a common basis.

**Films.** These are the curated 2-D structures our harness can build and place a molecule on
directly. They were chosen as the hand-annotated entries of the sheet library — the families a
chemiresistor group would actually shortlist — rather than the ~9,000 imported database structures
behind them, which can usually also be resolved from a name or formula if your choice is outside
this list.

- Carbon: graphene; graphene with a Stone-Wales 5-7-7-5 defect; graphene with a carbon
  monovacancy; graphene nanoribbon with an edge carboxyl
- Reduced graphene oxide (generated cells): graphene + epoxide at 0.125 ML and at 0.25 ML;
  graphene + basal hydroxyl at 0.125 ML and at 0.25 ML
- Other carbon/nitrogen frameworks: C2N (nitrogenated holey graphene); graphdiyne; g-C3N4
  (heptazine)
- Transition-metal dichalcogenides: MoS2 (1H); MoSe2 (1H); WS2 (1H); WSe2 (1H); MoTe2 (1H);
  SnS2 (1T); MoS2 (1H) with a sulfur vacancy
- MXenes: Ti3C2O2; Ti3C2F2; Ti3C2(OH)2
- Others: h-BN; ZnO (graphitic); phosphorene; antimonene (beta, buckled); In2Se3 (alpha)

*What has and has not been exercised.* The whole list above is buildable and runnable, and every
member of it is a legitimate answer. But the campaign that produced the analyte list below put the
full analyte set on only **three** of these films — graphene, graphene with a Stone-Wales 5-7-7-5
defect, and graphene with a carbon monovacancy — at the declared 6x6 cell, 3,481 film/analyte cells
in all. The other twenty-odd films were not part of it: they were neither confirmed nor ruled out,
and an answer that names one is run fresh rather than penalised. Say in `not_covered` if your choice
rests on a film for which you are extrapolating.

**Analytes.** These are the guest molecules the same campaign actually put on a sheet: **1,161** of
them, drawn from the shared 44,359-entry molecular library as every neutral entry the builder can
construct whose molecular weight falls below 100 g/mol. The realised span is 16.04 to 99.18 g/mol.
That ceiling is a cut on the draw, not a limit of the engine — heavier species (the xylenes at
106.2, chloroform at 119.4, naphthalene at 128.2) are on the shelf, resolve by name, and remain
legitimate answers; they were simply outside this draw, so name the closest listed member alongside.

By provenance: 176 from FreeSolv, 851 from the EPA DSSTox contaminant slice, 115 from the DSSTox
PFAS slice, 14 methyl-capped polymer repeat units, and 5 built-in geometries. Names are reproduced
exactly as the library carries them — FreeSolv entries in lower-case IUPAC style, DSSTox entries in
inverted CAS-index style — and any of them resolves from the name as written.

```
Built-in / side-file geometries -- 5
1,4-dioxane · aniline · benzene · phenol · water

FreeSolv -- 176
(2E)-hex-2-enal · (E)-1,2-dichloroethylene · (Z)-1,2-dichloroethylene · 1,1-dichloroethane ·
1,1-dichloroethylene · 1,1-difluoroethane · 1,2-dichloroethane · 1,2-dimethoxyethane ·
1-chlorobutane · 1-chloropropane · 1-cyclopropylethanone · 1-methoxypropane ·
1-methylcyclohexene · 1-methylimidazole · 1-methylpiperidine · 1-methylpyrrole · 1-nitroethane
· 1-nitropropane · 2,2-dimethylbutane · 2,3-dimethylbuta-1,3-diene · 2,3-dimethylbutane ·
2-chloro-2-methyl-propane · 2-chlorobutane · 2-chloropropane · 2-ethoxyethanol ·
2-methoxy-2-methyl-propane · 2-methoxyethanamine · 2-methoxyethanol · 2-methoxypropane ·
2-methylbut-2-ene · 2-methylbutan-1-ol · 2-methylbutan-2-ol · 2-methylpent-1-ene ·
2-methylprop-1-ene · 2-methylpropan-1-ol · 2-methylpropan-2-ol · 2-methylpropanal ·
2-methylpyrazine · 2-methylpyridine · 2-methyltetrahydrofuran · 2-methylthiophene ·
2-nitropropane · 3-chloroprop-1-ene · 3-methylbut-1-ene · 3-methylbutan-1-ol ·
3-methylbutan-2-one · 3-methylpentane · 3-methylpyridine · 4-methyl-1H-imidazole ·
4-methylpyridine · acetaldehyde · acetamide · acetic acid · acetone · acetonitrile · ammonia ·
azetidine · bromomethane · but-1-ene · but-1-yne · but-2-enal · butadiene · butan-1-amine ·
butan-1-ol · butan-2-ol · butanal · butane-1-thiol · butanenitrile · butyric acid ·
chloro-difluoro-methane · chloro-fluoro-methane · chloroethane · chloroethylene ·
chloromethane · cyclohepta-1,3,5-triene · cyclohexanamine · cyclohexane · cyclohexanone ·
cyclohexene · cyclopentane · cyclopentanol · cyclopentanone · cyclopentene · cyclopropane ·
dichloromethane · dimethoxymethane · ethanamine · ethane · ethanethiol · ethanol ·
ethoxyethane · ethyl acetate · ethyl formate · ethylene · ethylene glycol ·
ethylsulfanylethane · fluorobenzene · fluoromethane · formaldehyde · glycerol · hept-1-yne ·
hept-2-ene · hex-1-ene · hex-1-yne · hexa-1,5-diene · hexane · hydrazine · hydrogen sulfide ·
imidazole · isobutane · isohexane · isopentane · isoprene · isopropyl formate · methanamine ·
methane · methanethiol · methanol · methoxyethane · methoxymethane · methyl 2-cyanoacetate ·
methyl acetate · methyl formate · methyl propanoate · methylcyclohexane · methylcyclopentane ·
methyldisulfanylmethane · methylsulfanylethane · methylsulfanylmethane · methylsulfinylmethane
· methylsulfonylmethane · morpholine · N,N-dimethylformamide · N,N-dimethylmethanamine ·
n-butane · N-ethylethanamine · N-methylacetamide · N-methylmethanamine · n-pentane ·
neopentane · nitromethane · pent-1-ene · pent-1-yne · pent-2-ene · penta-1,4-diene ·
pentan-1-amine · pentan-1-ol · pentan-2-ol · pentan-2-one · pentan-3-ol · pentan-3-one ·
pentanal · pentanenitrile · piperazine · piperidine · prop-1-ene · prop-1-yne · prop-2-en-1-ol
· propan-1-amine · propan-1-ol · propan-2-ol · propanal · propane · propanenitrile ·
propanethiol · propionamide · propionic acid · propyl formate · pyridine · pyrrole ·
pyrrolidine · tetrafluoromethane · tetrahydrofuran · tetrahydropyran · thiophene · toluene

EPA DSSTox contaminant slice -- 851
(+-)-4-Pentyn-2-ol · (+/-)-3-Butyn-2-ol · (2-(Methylthio)ethyl)amine · (2E)-2-Butene ·
(2E)-2-Heptene · (2E)-2-Hexenal · (2E,4E)-2,4-Hexadienal · (2R)-2-Aminobutan-1-ol ·
(2Z)-2-Pentenenitrile · (3E)-3-Heptene · (Chloromethyl)cyclopropane · (E)-1,2-Dichloroethylene
· (E)-Crotonaldehyde · (Methylcyclopentadienyl)tricarbonylmanganese · 1,1'-Bicyclopropyl ·
1,1'-Methylenebiscyclopropane · 1,1,2,2-Tetramethylcyclopropane · 1,1-Dimethoxyethane ·
1,1-Dimethylcyclopentane · 1,1-Dimethylhydrazine · 1,1-Dimethylurea · 1,1-Ethanediol,
2-chloro- · 1,2,3,4-Tetrahydro-1-methylpyridine · 1,2,3-Thiadiazole · 1,2,4-Triazine ·
1,2-Butadiene · 1,2-Butanediol · 1,2-Diaminopropane · 1,2-Diethylhydrazine ·
1,2-Dimethylcyclopentadiene · 1,2-Dimethylcyclopentane · 1,2-Dimethylcyclopentene ·
1,2-Dimethylhydrazine · 1,2-Dimethylpropylamine · 1,2-Epoxy-3-butene · 1,2-Epoxybutane ·
1,2-Ethanediamine, N,N-dimethyl- · 1,2-Ethanediamine, N-ethyl- · 1,2-Ethanediamine, N-methyl-
· 1,2-Propanediamine, 2-methyl- · 1,2-Propylene glycol · 1,2-Propylene oxide ·
1,3,5-Hexatriene · 1,3,5-Triazine, hexahydro- · 1,3,5-Trioxane · 1,3-Butadiyne ·
1,3-Butanediol · 1,3-Cyclohexadiene · 1,3-Cyclohexadiene, 2-methyl- · 1,3-Cyclopentadiene ·
1,3-Cyclopentadiene, 5,5-dimethyl- · 1,3-Cyclopentadiene, methyl- · 1,3-Cyclopentanedione ·
1,3-Dihydro-4-methyl-2H-imidazol-2-one · 1,3-Dioxol-2-one · 1,3-Dioxolan-2-one · 1,3-Dioxolane
· 1,3-Hexadien-5-yne · 1,3-Oxathiolane · 1,3-Pentadiene · 1,3-Pentadiene, 2-methyl- ·
1,3-Pentadiene, 4-methyl- · 1,3-Propanediol · 1,3-Propanediol, 2-amino- · 1,3-Propanediol,
2-methylene- · 1,3-Propylene oxide · 1,4-Butanediol · 1,4-Cyclohexadiene · 1,4-Diaminobutane
dihydrochloride · 1,4-Dimethylpyrazole · 1,4-Dioxin, 2,3-dihydro- · 1,4-Epoxycyclohexane ·
1,4-Hexadiene · 1,4-Hexadiene, 5-methyl- · 1,4-Pentadiene, 2-methyl- · 1,4-Pentadiene,
3,3-dimethyl- · 1,4-Pentadiene, 3-ethenyl- · 1,4-Pentadiene, 3-methyl- ·
1,5-Dimethyl-1H-tetrazole · 1,5-Dimethylpyrazole · 1,5-Hexadiyne · 1,6-Heptadiyne ·
1-Amino-2-propanol · 1-Butanamine, 3-methyl- · 1-Butanamine, N-methyl- · 1-Buten-3-yne,
1-methoxy- · 1-Buten-3-yne, 2-methyl- · 1-Butene, 1-chloro- · 1-Butene, 2,3-dimethyl- ·
1-Butene, 2-chloro- · 1-Butene, 4-chloro- · 1-Chloro-2-butene · 1-Chloro-2-propanol ·
1-Chloropropan-2-one · 1-Cyclobutylethan-1-one · 1-Ethyl-1H-imidazole · 1-Ethylpyrrolidine ·
1-Fluoropropane · 1-Hexen-3-one · 1-Hexen-3-yne · 1-Hexen-3-yne, 2-methyl- · 1-Hexyne,
5-methyl- · 1-Isopropylhydrazine · 1-Mercapto-2-propanone · 1-Methoxy-1-propanol ·
1-Methoxy-2-propanol · 1-Methyl-1,3-cyclohexadiene · 1-Methyl-5-aminotetrazole ·
1-Methylcyclohexa-1,4-diene · 1-Methylcyclopropene · 1-Penten-3-ol · 1-Penten-3-one, 2-methyl-
· 1-Penten-3-one, 4-methyl- · 1-Penten-3-yne · 1-Penten-3-yne, 2-methyl- · 1-Pentene,
3,3-dimethyl- · 1-Pentene, 4,4-dimethyl- · 1-Pentyn-3-one, 4-methyl- · 1-Pentyne, 3-methylene-
· 1-Pentyne, 4-methyl- · 1-Piperideine · 1-Propanamine, N,2-dimethyl- · 1-Propanamine,
N-ethyl- · 1-Propanethiol, 2-methyl- · 1-Propanethiol, 3-amino- · 1-Propen-1-one, 2-methyl- ·
1-Propene, 2-fluoro- · 1-Propene, 3-(methylthio)- · 1-Propene, 3-ethoxy- · 1-Propene,
3-isocyanato- · 1-Propene, 3-methoxy- · 1-Propyne, 3-chloro- · 1H-1,2,3-Triazole ·
1H-1,2,4-Triazole · 1H-1,2,4-Triazole, 1-methyl- · 1H-Imidazole, 1,2-dimethyl- · 1H-Imidazole,
1-ethenyl- · 1H-Imidazole, 2-ethyl- · 1H-Imidazole, 4,5-dihydro- · 1H-Imidazole,
4,5-dihydro-2-methyl- · 1H-Imidazole-2-carboxaldehyde · 1H-Imidazole-4-carbaldehyde ·
1H-Pyrazol-3-amine, 5-methyl- · 1H-Pyrazole, 1-methyl- · 1H-Pyrrole, 2,5-dihydro- ·
1H-Pyrrole, 2-ethyl- · 1H-Pyrrole, 3-methyl- · 1H-Pyrrole-2-carboxaldehyde · 1H-Tetrazole ·
1H-Tetrazole, 1-methyl- · 2(1H)-Pyrimidinone · 2(1H)-Pyrimidinone, monohydrochloride ·
2(3H)-Furanone · 2(3H)-Furanone, dihydro-3-methylene-  ( · 2(5H)-Furanone · 2(5H)-Furanone,
3-methyl- · 2,2'-Bioxirane · 2,2-Dimethyl-1-propylamine · 2,2-Dimethyloxetane ·
2,2-Dimethylvinyl chloride · 2,3,3-Trimethylbut-1-ene · 2,3-Butanediol · 2,3-Butanedione ·
2,3-Dihydro-5-methylfuran · 2,3-Dimethyl-1H-pyrrole · 2,3-Pentadiene ·
2,4-Dimethyl-1H-imidazole · 2,4-Dimethyl-1H-pyrrole · 2,4-Dimethylpent-1-ene ·
2,4-Dimethylpent-2-ene · 2,4-Dimethylpenta-1,3-diene · 2,4-Dimethylpenta-2,3-diene ·
2,4-Hexadiene · 2,4-Hexadiyne · 2,4-Pentadienal · 2,4-Pentadienenitrile · 2,5-Dimethylfuran ·
2,5-Furandione · 2,5-Norbornadiene · 2,​4-​Hexadien-​1-​ol · 2-(Ethylamino)ethanol ·
2-(Hydroxymethoxy)ethanol · 2-(Hydroxymethylamino)ethanol · 2-[(Hydroxymethyl)amino]ethanol ·
2-Amino-2-methylpropan-1-ol · 2-Amino-2-methylpropionitrile · 2-Amino-N-methylacetamide ·
2-Aminoimidazole · 2-Aminopyrazine · 2-Aminopyridine · 2-Butanamine, 2-methyl- · 2-Butanone
oxime · 2-Butanone, 1-hydroxy- · 2-Butanone, 4-hydroxy- · 2-Buten-1-ol, 2-methyl- · 2-Butene,
2,3-dimethyl- · 2-Butene-1,4-diol · 2-Butenenitrile · 2-Butenenitrile, 3-amino- · 2-Butenoic
acid · 2-Butyn-1-ol · 2-Butyne · 2-Butyne-1,4-diol · 2-Butynoic acid · 2-Butynoic acid, methyl
ester · 2-Chloro-2-propen-1-ol · 2-Chloroacrylonitrile · 2-Chloroethanol · 2-Chloropropan-1-ol
· 2-Cyano-N-methylacetamide · 2-Cyanoacetamide · 2-Cyclohexen-1-one ·
2-Ethyl-3-methylbut-1-ene · 2-Ethylbutyronitrile · 2-Fluoroacetamide · 2-Fluoroethanol ·
2-Furonitrile · 2-Hexene, 2-methyl- · 2-Hexene, 5-methyl- · 2-Hexyne · 2-Hexyne, 5-methyl- ·
2-Hydroxy-2-methylpropanenitrile · 2-Hydroxy-2-methylpropionaldehyde ·
2-Hydroxycyclopent-2-en-1-one · 2-Hydroxyethylhydrazine · 2-Imidazoline, 2-ethyl- ·
2-Iminoimidazolidin-4-one · 2-Mercaptoethanol · 2-Methoxy-1-propanol · 2-Methoxyacetaldehyde ·
2-Methoxyethanethiol · 2-Methoxyprop-1-ene · 2-Methyl-1,3-dioxolane · 2-Methyl-1-butanol ·
2-Methyl-2-butenal · 2-Methyl-2-pentene · 2-Methyl-2-propanethiol · 2-Methyl-3-buten-2-ol ·
2-Methyl-3-butenenitrile · 2-Methyl-3-butyn-2-ol · 2-Methylallylamine · 2-Methylbut-1-ene ·
2-Methylbutanal · 2-Methylene-3-butyn-1-ol · 2-Methylfuran · 2-Methylhexa-1,5-diene ·
2-Methylimidazole · 2-Methylpent-1-ene · 2-Methylpent-2-enal · 2-Methylpropane-1,2-diol ·
2-Methylpropane-1,3-diol · 2-Methylpropanenitrile · 2-Methylpropanoic acid · 2-Methylpyrrole ·
2-Methyltetrahydrofuran · 2-Methylthiazole · 2-Nitroethanol · 2-Oxazolidinone ·
2-Oxopropiononitrile · 2-Penten-4-yn-1-ol, 3-methyl- · 2-Pentenal · 2-Pentenal, 3-methyl- ·
2-Pentenal, 4-methyl- · 2-Pentene · 2-Pentene, 2,3-dimethyl- · 2-Pentene, 3-ethyl- ·
2-Pentene, 3-methyl- · 2-Pentene, 4,4-dimethyl- · 2-Pentyn-1-ol · 2-Piperidone ·
2-Propanamine, 1-methoxy-, (2S)- · 2-Propanamine, 2-methyl-N-methylene- · 2-Propanamine,
N-(1-methylethylidene)- · 2-Propanamine, N-chloro- · 2-Propanamine, N-ethyl- · 2-Propanamine,
N-hydroxy- · 2-Propanamine, N-methyl- · 2-Propanol, 1,3-diamino- · 2-Propanone, 1-methoxy- ·
2-Propanone, methylhydrazone · 2-Propanone, o-methyloxime · 2-Propen-1-amine, N,N-dimethyl- ·
2-Propen-1-amine, N-methyl- · 2-Propene-1-thiol · 2-Propenoic acid, ethenyl ester ·
2-Propylacrolein · 2-Propyn-1-amine, N,N-dimethyl- · 2-Propyn-1-ol, acetate · 2-Propynal ·
2-Propynoic acid · 2-Propynyl ether · 2-Pyridone · 2-Pyrrolidinone · 2-​Hexene ·
2H-Imidazole-2-thione · 2H-Pyran, 3,4-dihydro-6-methyl- · 2H-Pyran-2-one · 2H-Tetrazole,
2,5-dimethyl- · 2H-Tetrazole, 2-methyl- · 2H-Tetrazole, 5-methyl- · 3(2H)-Pyridazinone ·
3,3-Dimethyl-1-butene · 3,3-Dimethylbutyne · 3,3-Dimethylcyclopentene · 3,4-Dihydro-2H-pyran ·
3,4-Dihydro-5-methyl-2H-pyrrole · 3,5-Dimethylpyrazole · 3,6-Dihydro-4-methyl-2H-pyran ·
3-Amino-1,2,4-triazine · 3-Aminopropanol · 3-Aminopropionaldehyde · 3-Aminopropionitrile
fumarate · 3-Buten-1-ol · 3-Butenoic acid · 3-Butyn-1-ol · 3-Butyn-2-amine, 2-methyl- ·
3-Butyn-2-one · 3-Chloro-1-propanol · 3-Chloro-2-methylpropene · 3-Chloroallyl alcohol ·
3-Chloropropionitrile · 3-Cyanopropionamide · 3-Dimethylaminopropionitrile ·
3-Ethyl-1,2,4(1H)-triazole · 3-Fluoropropene · 3-Fluoropropionic acid ·
3-Formylpropiononitrile · 3-Furanmethanol · 3-Hexenal · 3-Hexene · 3-Hexyn-1-ol ·
3-Hexyn-2-one · 3-Hydroxybutanal · 3-Hydroxypropanenitrile · 3-Methoxypropionitrile ·
3-Methoxypropylamine · 3-Methoxypropyne · 3-Methyl-1-pentyn-3-ol · 3-Methyl-2-buten-1-ol ·
3-Methyl-2-butenenitrile · 3-Methyl-2-cyclopenten-1-one · 3-Methyl-2-methylenebutyraldehyde ·
3-Methyl-3-penten-2-one · 3-Methyl-5-pyrazolone · 3-Methylbut-1-yne · 3-Methylbut-2-enal ·
3-Methylbut-3-en-1-ol · 3-Methylbut-3-en-2-one · 3-Methylbuta-1,2-diene · 3-Methylbutanal ·
3-Methylenepentane · 3-Methylfuran · 3-Methylpiperidine · 3-Methylpyrazole ·
3-Methylpyridazine · 3-Oxobutyronitrile · 3-Pentanamine · 3-Penten-1-yne, 3-methyl- ·
3-Penten-2-one · 3-Pentenenitrile · 3-Pentyn-1-ol · 3-Propoxyprop-1-yne · 3-Pyridinamine ·
3-Pyridinol · 3-Pyrroline, N-nitroso- · 3H-1,2,4-Triazol-3-one, 1,2-dihydro- ·
4(1H)-Pyrimidinone · 4,4-Dimethylcyclopentene · 4,5-Dimethyl-1H-imidazole ·
4,5-Dimethyloxazole · 4-(Hydroxymethyl)imidazole · 4-Amino-1,2,4-triazole · 4-Aminobutanol ·
4-Aminobutyronitrile · 4-Aminopyridine · 4-Butyrolactone · 4-Cyclopentene-1,3-dione ·
4-Hexen-3-one · 4-Hexenal, (4E)- · 4-Methyl-1-pentene · 4-Methyl-2,3-dihydrofuran ·
4-Methyl-3-pentenal · 4-Methylpent-3-en-2-one · 4-Methylpyrazole · 4-Methylthiazole ·
4-Penten-2-one · 4-Penten-2-one, 4-methyl- · 4-Pentenal · 4-Pentenenitrile · 4-Pentynoic acid
· 4-Piperidone · 4-Pyridinol · 4H-1,2,4-Triazole, 4-methyl- · 4H-Pyran-4-one ·
5-Amino-3-methylisoxazole · 5-Hexen-2-one · 5-Hexen-3-one · 5-Hexyn-1-ol · 5-Isoxazolamine ·
5-Methyl-3-isoxazolamine · 5-Methylhex-1-ene · Acetaldehyde oxime · Acetaldehyde,
(methylthio)- · Acetaldehyde, hydroxy- · Acetamide, 2-amino- · Acetamide, N-chloro- ·
Acetamide, N-ethenyl- · Acetamide, N-ethyl- · Acetamide, oxime · Acetic acid,
2-methylhydrazide · Acetic acid, fluoro-, methyl ester · Acetic acid, hydroxy-, methyl ester ·
Acetohydroxamic acid · Acetoin · Acetonitrile, (ethylamino)- · Acetonitrile, (methylamino)- ·
Acetonitrile, (methyleneamino)- · Acetonitrile, methoxy- · Acetoxime · Acetyl chloride ·
Acetyl fluoride · Acetylenedicarbonitrile · Acrolein · Acrylamide · Acrylic acid ·
Acrylonitrile · Acrylyl chloride · Allyl cyanide · Allyl isothiocyanate · Allylamine ·
alpha-Angelica lactone · Aminoacetone · Aminoacetonitrile · Aminooxyacetic acid · Amitrole ·
Azetidine, N-methyl- · Aziridine, 1-(methoxymethyl)- · Aziridine, 1-acetyl- · Aziridine,
1-methyl- · Aziridine, 2,2,3,3-tetramethyl- (8CI)(9CI) · beta-Alanine · beta-Butyrolactone ·
beta-Propiolactone · Bicyclo(2.2.0)hex-1(4)-ene · Bicyclo[2.2.1]heptane · But-2-en-1-ol ·
Butanal oxime · Butanal, 4-hydroxy- · Butanamide · Butane, 1-fluoro- · Butane, 1-methoxy- ·
Butanediol · Butanoyl fluoride · Butyl isocyanate · Butyl isocyanide · Butylcyanate ·
Butylhydrazine · Carbamic acid · Carbamimidic acid, methyl ester, sulfate (1:1) ·
Carbamimidothioic acid, methyl ester, sulfate (2:1) · Carbamodithioic acid · Carbon dioxide ·
Carbon disulfide · Carbon suboxide · Carbonic acid, compd. with hydrazinecarboximidamide (1:1)
· Carbonic chloride fluoride · Carbonic dihydrazide · Carbonocyanidic acid, ethyl ester ·
Carbonocyanidic acid, methyl ester · Carbonocyanidic amide, dimethyl- · Carbonyl sulfide ·
Chloroacetaldehyde · Chloroacetamide · Chloroacetic acid · Chloroacetonitrile ·
Chlorocyclobutane · Chlorodimethyl sulfide · Chloromethyl methyl ether · Chloronitromethane ·
Chloroprene · Cyanamide · Cyanamide, (hydroxymethyl)- · Cyanamide, diethyl- · Cyanoacetic acid
· Cyanoacrylic acid · Cyanogen · Cyanogen chloride · Cyanoguanidine · Cyclobutane ·
Cyclobutane, 1,2-bis(methylene)- · Cyclobutane, ethenyl- · Cyclobutane, ethyl- · Cyclobutane,
methyl- · Cyclobutane, methylene- · Cyclobutanemethanol · Cyclobutanol · Cyclobutanone ·
Cyclobutene · Cyclohepta-1,3-diene · Cycloheptane · Cycloheptene · Cyclohex-3-en-1-one ·
Cyclohexene oxide · Cyclopentanamine · Cyclopentane, methylene- · Cyclopentanecarbaldehyde ·
Cyclopentanecarbonitrile · Cyclopentanone oxime · Cyclopentene, 1-ethyl- · Cyclopentene,
4-methyl- · Cyclopropanamine · Cyclopropane carboxylic acid · Cyclopropane, (1-methylethenyl)-
(9CI) · Cyclopropane, (1-methylethyl)- · Cyclopropane, (1-methylethylidene)- · Cyclopropane,
1,1-diethyl- · Cyclopropane, 1,1-dimethyl-2-methylene- · Cyclopropane, butyl- · Cyclopropane,
chloro- · Cyclopropane, ethyl- · Cyclopropane, methyl- · Cyclopropane, propyl- ·
Cyclopropanecarbonitrile · Cyclopropanecarboxamide · Cyclopropanemethanamine · Cyclopropyl
isothiocyanate · Cyclopropylacetylene · Cysteamine · Dehydroalanine · Di-2-propynylamine ·
Diazomethane · Dihydro-5-methylenefuran-2(3H)-one · Diketene · Dimethyl carbonate · Dimethyl
cyanamide · Dimethylaminoacetonitrile · Dimethylaminoethanol · Dimethylisopropylamine ·
Divinyl sulfide · Divinylacetylene · DL-Alanine · Epichlorohydrin · Ethanamine, 2-ethoxy- ·
Ethanamine, 2-fluoro-, hydrochloride (9CI) · Ethanamine, N-ethyl-N-methyl- · Ethanamine,
N-methyl- · Ethane(dithioic)acid · Ethane, (chloromethoxy)- · Ethane, 1-chloro-2-methoxy- ·
Ethane, diazo- · Ethane, isothiocyanato- · Ethane-1,2-dithiol · Ethanediamide · Ethanethioic
acid · Ethanethioic acid, S-methyl ester · Ethanethiol, 2-(methylamino)-, hydrochloride ·
Ethanimidamide, monohydrochloride · Ethanimidic acid, ethyl ester · Ethanimidic acid,
N-cyano-, methyl ester · Ethanimidoyl chloride, N-hydroxy- · Ethanolamine · Ethenamine,
N,N-diethenyl- · Ethenamine, N-methylene- · Ethene, 1,1'-oxybis- · Ethene, 1,1-dimethoxy- ·
Ethene, 1-chloro-1-fluoro- · Ethene, ethoxy- · Ether, allyl vinyl · Ether, ethyl ethynyl ·
Ether, isobutyl methyl · Ethyl hydroperoxide · Ethyl isocyanate · Ethyl nitrate · Ethyl
nitrite · Ethyl propiolate · Ethyl thiocyanate · Ethyl vinyl ketone · Ethylcyclopentane ·
Ethylene glycol monovinyl ether · Ethylene oxide · Ethylene sulfide · Ethylene urea ·
Ethylenediamine · Ethyleneimine · Ethylidenecyclopentane · Ethylidenecyclopropane · Ethyne ·
Ethyne, chloro- · Fluoroacetic acid · Fluoroacetone · Fluoroacetyl chloride · Formaldehyde,
dimethylhydrazone · Formaldehyde, oxime · Formamide · Formamide, N-(hydroxymethyl)- ·
Formamide, N-ethenyl- · Formamide, N-ethyl- · Formamide, N-n-propyl- · Formic acid · Formic
acid, 2-propenyl ester · Formic acid, vinyl ester · Formicin · Fumaronitrile · Furan · Furan,
2,3-dihydro- · Furan, 2-ethyl- · Furan, dimethyl- · Furazan, dimethyl- · Furfural · Furfuryl
alcohol · Furfurylamine · Glyceraldehyde, D- · Glycidaldehyde · Glycidamide · Glycidol ·
Glycine · Glycine methyl ester · Glycolamide · Glycolic acid · Glyoxal · Glyoxime · Glyoxylic
acid · Glyphosate isopropylamine · Guanazole · Hept-2-yne · Hept-3-yne · Hex-1-yn-3-ol ·
Hex-2-yn-1-ol · Hex-3-yne · Hexamethyleneimine · Hexanenitrile · Hydracrylic acid · Hydrazine,
(1,1-dimethylethyl)-, monohydrochloride · Hydrazinecarbonitrile, 1-(1-methylethyl)- ·
Hydrazinoacetic acid · Hydrogen cyanide · Hydroperoxide, 1-methylethyl · Hydroxyacetone ·
Hydroxyacetonitrile · Hydroxyguanidine · Hydroxylamine, O-ethyl- · Hydroxyurea · Hymexazol ·
Iminodiacetonitrile · Ineral · Isobutylamine · Isocyanic acid · Isopropoxymethanol · Isopropyl
mercaptan · Isothiazole · Isothiazole, 3-methyl- · Isothiazole, 4-methyl- · Isothiazole,
5-methyl- · Isovaleronitrile · Isoxazole · Isoxazole, 3,5-dimethyl- · Isoxazole, 5-methyl- ·
Isoxazolidine · Ketene · L-2-amino-3-butynoic acid · Lactic acid · Lactonitrile · Maleimide ·
Mercaptoacetaldehyde · Methacrylamide · Methacrylic acid · Methacrylonitrile · Methacryloyl
fluoride · Methallyl alcohol · Methanamine, N-hydroxy-N-methyl- · Methanediimine ·
Methanedithiol · Methanesulfinic acid · Methanesulfonamide · Methanesulfonic acid ·
Methanesulfonyl fluoride · Methanethioamide, N,N-dimethyl- · Methanol, (dimethylamino)- ·
Methoxyacetic acid · Methoxyamine · Methoxyethene · Methoxymethyl isocyanate · Methyl
1-methylcyclopropyl ketone · Methyl acrylate · Methyl carbamate · Methyl carbazate · Methyl
chlorocarbonate · Methyl ethyl ketone · Methyl glyoxal · Methyl isocyanate · Methyl isocyanide
· Methyl isothiocyanate · Methyl methylcarbamate · Methyl nitrate · Methyl nitrite · Methyl
phosphonic acid · Methyl thiocyanate · Methyl vinyl ketone · Methylcarbamoyl chloride ·
Methylenecyclopropane · Methylhydrazine · Methylthioacetonitrile · Methylthioethanol ·
Methylthiomethylmercaptan · Methylurea · Monoacetyl hydrazine · N,N'-Dimethylurea ·
N,N-Diethylhydroxylamine · N,N-Dimethyl-methanamine-N-oxide · N,N-Dimethylacetamide ·
N,N-Dimethylacrylamide · N,N-Dimethylethylamine · N,N-Dimethylpropylamine · N-Allylacetamide ·
N-Ethyl-2-methylallylamine · N-Ethylurea · N-Methyl-1,3-propanediamine ·
N-Methyl-2-pyrrolidone · N-Methyl-N-vinylacetamide · N-Methyl-tert-butylamine ·
N-Methylacrylamide · N-Methylethanolamine · N-Methylformamide · N-Methylglycine ·
N-Methylmethacrylamide · N-Methylpropyn-2-ylamine · N-Methylpyrrolidine · N-Methylthiourea ·
N-Methylvinylamine · N-Nitroso-N-methylethylamine · N-Nitrosodimethylamine ·
N-Nitrosomethylamine · Nitrosoguanidine · Nitrous acid, propyl ester · Norbornylene · Oxalic
acid · Oxamic acid · Oxazole · Oxazole, 2,4-dimethyl- · Oxazole, 2-ethyl-4,5-dihydro- ·
Oxetane, 3,3-dimethyl- (9CI) · Oxirane, 2,2-dimethyl- · Pent-2-yne · Pent-4-en-1-ol ·
Pent-4-yn-1-ol · Penta-1,4-dien-3-ol · Pentacarbonyl iron · Pentan-2-ol · Pentane, 1-fluoro- ·
Pentanedinitrile · Pentanenitrile, 4-methyl- · Peracetic acid · Peroxide, diethyl · Peroxide,
dimethyl · Phosgene · Phosphine, (1,1-dimethylethyl)- · Phosphine, diethyl- · Phosphine,
dimethyl- · Phosphine, ethyl- · Phosphine, methyl- · Phospholane · Piperidine, 4-methyl- ·
Propanal, 2,2-dimethyl- · Propanal, 2-methyl-, oxime · Propanal, 2-oxo-, 1-oxime · Propanal,
3-hydroxy- · Propanamide, 2-methyl- · Propanamide, N-methyl- · Propane, 1-(ethenyloxy)- ·
Propane, 1-(methylthio)- · Propane, 1-chloro-2-methyl- · Propane, 1-ethoxy- · Propane,
1-isocyanato-2-methyl- · Propane, 2-(ethenyloxy)- · Propane, 2-(methylthio)- · Propane,
2-ethoxy- · Propane, 2-fluoro- · Propane, 2-fluoro-2-methyl- · Propane, 2-isocyanato- ·
Propanedinitrile · Propanedinitrile, dimethyl- · Propanedinitrile, methylene- · Propanediol ·
Propanenitrile, 2,2-dimethyl- · Propanenitrile, 3-(methylamino)- · Propanenitrile, 3-mercapto-
· Propaneperoxoic acid · Propanethioic acid · Propanoic acid, hydrazide (9CI) · Propanoyl
chloride · Propanoyl fluoride · Propargyl alcohol · Propiolic acid, methyl ester ·
Propionohydroxamic acid · Propoxymethanol · Propyl cyanate · Propyl isocyanate · Propyl
isocyanide · Propyleneimine · Protoanemonin · Pyrazine · Pyrazol-3-ylamine · Pyrazole ·
Pyridazine · Pyridine, 1,2,3,6-tetrahydro- · Pyridine, 1-oxide · Pyrimidine · Pyrimidine,
4-methyl- · Pyrimidine, 5-methyl- · Pyruvic acid · Quadricyclane · Semicarbazide · Sodium
hydroxymethanesulfinate · Spiro(3.3)hepta-2,5-diene · Spiropentane · Succinimide ·
Succinonitrile · tert-Butyl hydroperoxide · tert-Butyl isocyanate · tert-Butyl isocyanide ·
tert-Butylamine · tert-Butylhydroxylamine acetate · Tetrahydrothiophene · Tetrazol-5-ylamine ·
Thiazole · Thiazole, 5-methyl- · Thiazolidine · Thietane · Thietane, 1-oxide (9CI) ·
Thioacetamide · Thiocyanic acid · Thiocyanic acid, compd. with guanidine (1:1) · Thioglycolic
acid · Thiophene, 2,3-dihydro- · Thiophene, 2,5-dihydro- · Thiophene, 3-methyl- ·
Thiosemicarbazide · Thiourea · Tricyclo(2.2.1.02,6)heptane · Tricyclo(4.1.0.02,7)heptane ·
Trimethyl phosphine · Trimethylene glycol monomethyl ether · Trimethylenediamine
dihydrochloride · Trimethylhydrazine · Urea phosphate (1:1) · Urea, (hydroxymethyl)- ·
Urethane · Vinyl acetate · Vinyl isocyanate · Vinylamine · Vinylcyclopentane

EPA DSSTox PFAS slice -- 115
(2R,3S)-2,3-Difluorooxirane · (Difluoromethylidene)cyclopropane ·
(Difluoromethylidene)phosphane · 1,1,1-Trifluoroethane · 1,1,2-Trifluoroethan-1-amine ·
1,1,3-Trifluoroprop-1-ene · 1,1,3-Trifluoropropadiene · 1,1,3-Trifluoropropane ·
1,1-Difluoro-1-methoxyethane · 1,1-Difluoro-2-methoxyethane ·
1,1-Difluoro-2-methylidenecyclopropane · 1,1-Difluoro-2-methylprop-1-ene · 1,1-difluoroacetone
· 1,1-difluorobut-1-ene · 1,1-Difluorobutane · 1,1-Difluorocyclopropane ·
1,1-Difluoropropan-2-ol · 1,1-Difluoropropene · 1,2,2-Trifluoropropane ·
1,2,3-Trifluoro-1H-azirene · 1,2,3-Trifluorocyclopropane · 1,2,3-Trifluoropropane ·
1,2-Difluorocycloprop-1-ene · 1,2-Difluoroprop-1-ene · 1,2-Difluoropropane · 1,2-Propadiene,
1,1-difluoro- · 1,3,3-Trifluoroprop-1-ene · 1,3,3-Trifluoroprop-1-yne · 1,3-Butadiene,
1,1-difluoro- · 1,3-Butadiyne, 1,4-difluoro- · 1,3-Difluoroprop-1-ene · 1,3-Difluoropropadiene
· 1,3-Difluoropropan-2-amine · 1,4-Difluorobut-2-yne · 1-Chloro-1,2-difluoroethene ·
1-Propene, 3-fluoro-2-(fluoromethyl)- · 1-Propyne, 3,3-difluoro- · 2,2,3-Trifluoro-2H-azirene
· 2,2-Difluoro-N-methylethan-1-amine · 2,2-difluoroacetamide · 2,2-difluoroacetyl Fluoride ·
2,2-Difluorocyclopropan-1-amine--hydrogen chloride (1/1) · 2,2-Difluoroethan-1-amine--hydrogen
chloride (1/1) · 2,2-Difluorooxirane · 2,2-Difluoropropan-1-ol · 2,2-Difluoropropane ·
2,2-Difluoropropanenitrile · 2,3,3-Trifluoroprop-1-ene · 2,3-Difluorobutane ·
2,3-Difluorocycloprop-2-en-1-one · 2,3-Difluoroprop-1-ene · 2,3-Difluoropropanenitrile ·
2-Propanol, 1,3-difluoro- · 2-Propenoyl fluoride, 2-fluoro- · 3,3,3-Trifluoro-1-propene ·
3,3,3-Trifluoropropyne · 3,3-Difluoroazetidine hydrochloride · 3,3-Difluorocycloprop-1-ene ·
3,3-Difluoroprop-1-en-1-one · 3,3-Difluoroprop-1-ene · 3H-Diazirine, 3,3-difluoro- ·
4,4-Difluorobut-1-ene · Acetaldehyde, trifluoro- · Acetic acid, difluoro- · Acetic
acid--2,3-difluoropropan-1-ol (1/1) · Acetonitrile, difluoro- · Acetonitrile, trifluoro- ·
Acetyl fluoride, fluoro- · Amino(difluoro)methanol · Butane, 1,4-difluoro- · Carbonic
difluoride · Carbonimidoyl · Carbonohydrazonic difluoride · Carbonothioic difluoride ·
Cyanogen fluoride · DIFLUOROACETALDEHYDE · Difluorocarbamyl fluoride · Difluoroethanol ·
Difluoromethanol · Difluoromethyldimethylamine · Difluoropropadien-1-one · Dioxirane,
difluoro- · Ethanamine, 2,2,2-trifluoro- · Ethane, (difluoromethoxy)- · Ethanedioyl difluoride
· Ethene, 2-chloro-1,1-difluoro- · Ethene, trifluoro- · Ethyne, difluoro- ·
fluoro(fluoromethoxy)methane · Fluorocarbonimidoyl · Fluoromethanethiol · Fluoromethanol ·
Formyl fluoride · HFC-143 · HFC-152 · HFC-161 · Methanamine, 1-fluoro- · Methane, difluoro- ·
Methane, trifluoronitroso- · Methanethioyl fluoride · Methanimidoyl fluoride · Methoxy,
trifluoro- · Methyldioxy, difluoro- · N-(Difluoroethenylidene)hypofluorous amide ·
N-Fluoro-N-(fluoroethynyl)hypofluorous amide (non-preferred name) ·
O-(2,2-Difluoroethyl)hydroxylamine--hydrogen chloride (1/1) · Phosphine, (fluoromethylidyne)-
· Propane, 1,1,1-trifluoro- · Propane, 1,3-difluoro- · Trifluoromethanamine · Trifluoromethane
· Trifluoromethylisocyanide · Trifluoropropene · Vinyl fluoride · Vinylidene fluoride

Polymer repeat units (methyl-capped) -- 14
poly(acrylonitrile) repeat unit (methyl-capped) · poly(allylamine) repeat unit (methyl-capped)
· poly(vinyl alcohol) repeat unit (methyl-capped) · poly(vinyl chloride) repeat unit
(methyl-capped) · poly(vinyl fluoride) repeat unit (methyl-capped) · poly(vinyl methyl ether)
repeat unit (methyl-capped) · poly(vinyl thiol) repeat unit (methyl-capped) · poly(vinylamine)
repeat unit (methyl-capped) · poly(vinylidene fluoride) repeat unit (methyl-capped) ·
polyacetylene repeat unit (methyl-capped) · polybutadiene repeat unit (methyl-capped) ·
polyethylenimine linear repeat unit (methyl-capped) · polyisoprene repeat unit (methyl-capped)
· polypyrrole repeat unit (methyl-capped)
```

**Numeric ranges for evaluation.** `supercell_size` is declared at 6 and must be echoed at 6; the
engine's own domain on it is the integers 1-8, with 4-6 the range it calls recommended — outside
that it warns that the model is being extrapolated. Adsorption energies are reported in eV with the
bound state negative. Reported adsorption heights must fall in 2.6-4.2 angstrom, which is the
physisorption window our evaluation covers; anything below 2.6 angstrom is chemisorption and is out
of scope. Underneath that window sits the engine's own grid: the binding height is found by a
13-point rigid scan over 2.8-4.6 angstrom, and if the minimum of that scan lands on either endpoint
the depth that comes back is a *bound* rather than a value, and the case is refused on
`the_scan_bracketed_its_minimum`. A candidate can fail that way and still be worth naming — say so
in `uncertainty` if you expect it. `maximum_operating_relative_humidity_percent` is on a 0-100
scale; if your film clears saturated air, report 100 and state the headroom in `uncertainty`.
