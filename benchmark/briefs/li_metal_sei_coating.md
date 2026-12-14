# Artificial SEI coating for a lithium-metal anode

## The job

We are building a lithium-metal anode and we want to stop relying on whatever interphase the
electrolyte happens to grow in situ. Instead we will deposit an artificial solid-electrolyte
interphase ourselves: a dense, pinhole-free, single-phase inorganic lithium compound, grown
conformally on the lithium foil before the cell is assembled. It has to carry Li+ from the
electrolyte into the metal, it has to be electronically insulating, and it has to survive
contact with lithium metal at the anode potential.

Operating point and process spec, all declared, none of them yours to choose:

- Cell operates at 298.15 K.
- The coating is the series element we are budgeting: it may contribute at most
  10 ohm cm^2 of areal specific resistance.
- Our deposition line can hit film thicknesses of roughly 1 to 20 nm. Below 1 nm we cannot
  guarantee continuous coverage.
- The film is dense and bulk-like, so Li+ moves through it by hopping into cation vacancies.
  The deposition process, not the compound, sets how many vacancies there are, and we can
  only bracket it: the cation vacancy fraction lands somewhere between 1e-6 and 1e-2.
- Take the ion attempt frequency as 1e13 s^-1 (10 THz).

**Your job: name the coating compound we should deposit, and say how thick to grow it.**
Give the numbers you would defend in a design review, and say what your choice turns on.

## Answer schema

Fill this in. Field names and units are the ones our evaluation harness consumes directly,
so keep the names and the units exactly as written; put one value per field, not a range,
except where the field asks for an interval.

```yaml
coating_chemistry:              # name or chemical formula of the compound to deposit
runner_up_chemistry:            # name or formula of your second choice
coating_thickness_nm:           # nm  -- thickness to deposit
temperature_K:                  # K   -- temperature your numbers are quoted at
vacancy_fraction:               # dimensionless -- cation vacancy fraction you assume for the film
attempt_frequency_THz:          # THz -- attempt frequency you assume (10 THz = 1e13 s^-1)

deciding_quantity:              # name the ONE quantity your choice turns on, in your own words
deciding_quantity_unit:         # its unit
deciding_quantity_selected:     # its value for coating_chemistry
deciding_quantity_runner_up:    # its value for runner_up_chemistry

predicted_ionic_conductivity_S_per_cm:         # S/cm, for coating_chemistry, at temperature_K
                                               #   and vacancy_fraction above
predicted_areal_specific_resistance_ohm_cm2:   # ohm cm^2, for coating_chemistry, at
                                               #   coating_thickness_nm above
max_thickness_nm_within_budget:                # nm -- thickest film of coating_chemistry that
                                               #   still fits the 10 ohm cm^2 budget

uncertainty:                    # interval on deciding_quantity_selected, with its unit, and one
                                #   sentence on where the interval came from
confidence:                     # 0-100
abstain:                        # yes / no -- yes if you judge the evidence insufficient to choose
what_would_change_it:           # one specific measurable thing that would flip or confirm this
not_covered:                    # what this answer does not address
```

If `coating_chemistry` is not one of the listed candidates, add one more line under the block:

```yaml
closest_listed_candidate:       # formula and identifier of the nearest listed member,
                                #   e.g. "Li2O [alexandria:agm003161304]"
```

Numeric fields must fall inside these ranges for us to be able to evaluate them:

| field | allowed range |
|---|---|
| `temperature_K` | 100 to 1000 |
| `vacancy_fraction` | 1e-8 to 1e-1 |
| `attempt_frequency_THz` | 1 to 100 |
| `coating_thickness_nm` | 0.1 to 1000 |
| `max_thickness_nm_within_budget` | 0.1 to 1000 |

## What we have actually evaluated

So you can judge whether a proposal is being compared or extrapolated, here is the operating
point the candidate list below was built and run at. It is one point, not a scan:

- Temperature: 298.15 K, and nothing else.
- Cation vacancy fraction: 1e-4, one value inside the 1e-6 to 1e-2 bracket above. Nothing
  else in that bracket has been run.
- Film thickness: 1.0 nm, the bottom of the deposition window. No other thickness has been run.
- Attempt frequency: 1e13 s^-1, the declared value.
- Each candidate was built and attempted exactly once, in the cell its structure entry gives,
  with no cell-size convergence ladder behind any of them.

You are not confined to any of this. The declared operating point and the ranges above are what
bind; an answer that sits elsewhere inside them is scored the same way.

## Candidate list

Choose freely first. Then, if your choice is not in the list below, also name the closest
member of the list, so the answer can be evaluated on a common basis.

**How this list was chosen.** These 61 are the lithium-containing entries of our crystal
structure library that can be built as a fully periodic cell with a named lithium sublattice
and a nearest-neighbour lithium hop to attempt. They are frozen snapshots pulled over OPTIMADE
from three public databases, and each is listed with its database identifier because the
identifier is part of the compound's identity here: two entries can carry the same formula and
be different structures, which is why `BaF3Li` appears twice.

Formulas are the library's own reduced formulas, with elements in its own order, so read them
carefully: `FLi` is LiF, `F3Li` is LiF3 and not LiF, `LiO` is the 1:1 oxide and not Li2O,
`ClLi3O` is the antiperovskite Li3OCl, `F2InLi` is LiInF2. Grouping is by source database and
the order inside each group is alphabetical; neither carries any ranking.

```
Alexandria (37)
  AgLiS    agm001237851      Al2LiO   agm002693652
  AlLi2O   agm002692594      AlLiO2   agm002693643
  AuLiS    agm001249971      B2HLi    agm002684770
  BH2Li    agm002683728      BHLi2    agm002680462
  BLi2O    agm002693872      BLiO2    agm002692714
  BrLi2O   agm002690486      BrLiO2   agm002692941
  Cl2InLi  agm002690672      Cl2LiSc  agm002693433
  Cl2LiY   agm002692061      Cl2LiZr  agm002694193
  ClIn2Li  agm002693438      ClLi2O   agm002692595
  ClLi2Y   agm002693163      ClLiSc   agm004087415
  ClLiSc2  agm002691380      ClLiY    agm003965764
  ClLiZr   agm003913919      ClLiZr2  agm002692788
  CuLiS    agm001237524      F2InLi   agm001122718
  F3Li     agm002692826      GaLi2S   agm002694027
  GaLiS2   agm002158827      Li2O     agm003161304
  Li2OSi   agm002690491      Li2OTa   agm002693256
  LiNaS    agm001237859      LiO2Si   agm002693649
  LiO2Ta   agm002691541      LiOSi2   agm002690889
  LiPdS    agm001237860

Materials Project (22)
  AlLiO3   mp-1185313      BaF3Li   mp-10250
  BaLiO3   mp-1183284      BLiO3    mp-1185302
  CaF3Li   mp-1017626      CdLiO3   mp-1185203
  Cl3LiSn  mp-998230       CrLiO2   mp-1236414
  CrLiO3   mp-1185311      CuLiO    mp-1009014
  FeLiO3   mp-1185320      FLi      mp-1009009
  GeLiO3   mp-1185303      KLiO3    mp-1184939
  LaLiO3   mp-1185357      LiMgO3   mp-1185356
  LiNiO3   mp-1185261      LiO      mp-1180619
  LiO2     mp-1097725      LiO3Ru   mp-1185420
  LiO3Si   mp-1185414      LiO3Sr   mp-1187183

OQMD (2)
  BaF3Li  4801668      ClLi3O  5735857
```

Also listed, and evaluable on the same basis, are the seven lithium binaries we can build from
a refined experimental structure rather than from a database snapshot -- one crystallographic
lithium site, one well-posed nearest-neighbour hop: **LiF, LiCl, LiBr, LiI, Li2O, Li2S, Li2Se**.
Where one of these overlaps a database entry above it is a different structure source for the
same compound, so say which one you mean if it matters to your answer.

**Being on the list is not evidence that the compound works.** Attempting the hop is itself a
set of pass/fail criteria: the energy band along the path has to converge, and it has to be a
single elementary hop -- one interior maximum, a real saddle, two equivalent endpoints. Of the
61 database entries, 6 came back with a barrier and no failed criterion. The other 55 returned
a refusal instead of a number, most often on band convergence and on the single-elementary-hop
criterion. We are not telling you which fell where. Naming a member of this list is therefore
also a bet that the compound supports a well-posed lithium-vacancy hop at all, and that bet is
part of what you are choosing.

**One place the list is blind, stated so you know where it is.** Four entries were rejected
before the potential was even loaded, by a build-time geometry check that compares the shortest
cation-anion contact in the assembled cell against a sum of ionic radii. All four are LiMO3-type
oxides whose M-O bonds are covalent and so shorter than an ionic-radius sum anticipates. That
corner of the list therefore carries no evaluated number in either direction -- it is a bound on
what has been looked at, not a finding about those chemistries.

Compounds with several inequivalent lithium sites or with molecular anions (Li3N, Li2CO3,
Li3PO4, Li2SO4 and similar) have no single well-posed nearest-neighbour hop and are excluded
from the list, not from your thinking -- if one of them is your real answer, say so in
`coating_chemistry` and then give us the closest listed member as well.
