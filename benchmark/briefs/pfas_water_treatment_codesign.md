# Design task: a PFOA polishing bed — adsorbent site chemistry and column operating point

## 1. The job

We are specifying a bench-scale fixed-bed polisher for perfluorooctanoate (PFOA, C8HF15O2,
414.07 g/mol) sitting at 50 ng/L (1.2075e-10 mol/L) in a clarified drinking-water stream that is
low in dissolved organic carbon and low in hardness. The nuisance co-contaminant we care about is
perfluorobutanoate (PFBA) at 100 ng/L (4.672e-10 mol/L); the short-chain competitor is what
normally eats the capacity, so the bed has to prefer the C8 over the C4.

The sorbent is a hydrophobic porous polymer bead carrying one immobilised recognition group per
site. Fabrication fixes the loadings: 0.45 mol/kg of the primary recognition site and 0.30 mol/kg
of a second, competitor-accessible site. **What the recognition group is, is yours to choose** —
pick the small ion-pairing or hydrogen-bonding motif you would graft, and give it as a discrete
molecular fragment (headgroup only, with its formal charge), because that is the level at which
we will model it against the carboxylate. You also choose the water chemistry the bed runs at:
the operating pH, and the single binary background electrolyte and its concentration.

The column hardware is fixed: 1.0e-4 m^2 cross-section (about 11.3 mm ID), total porosity 0.40,
axial dispersion 2.0e-7 m^2/s, fed as a 30 s rectangular injection into a clean bed, treated as
single-solute with linear equilibrium and isothermal. **You choose the bed length and the
interstitial velocity.** The hard requirement is that the mean residence time of PFOA through the
bed — the first moment of its elution, retardation included, not the empty-bed contact time — is
at least 1800 s. Among designs that clear that, we want the smallest bed volume; break a tie
toward the higher velocity. Also state the regeneration condition you would run between cycles
(it is not simulated, but it is part of the design).

Give your best single design, with an honest interval on the number that decided the site choice.

## 2. Answer schema

Fill this in exactly. Field names and units are the ones our evaluation harness consumes; numeric
fields must carry the stated unit. One value per field — no ranges except where a field asks for
an interval. Bounds in the comments are the evaluable window; anything outside cannot be scored.

```yaml
# ---- adsorbent recognition site -------------------------------------------------
active_site_name:            # common chemical name of the grafted headgroup
active_site_smiles:          # SMILES of the isolated headgroup, formal charges written explicitly
active_site_formal_charge:   # integer, e.g. +1
active_site_candidate_code:  # integer code from the list in section 3, or "not_in_list"
pose_code:                   # integer 0-2; three deterministic rotations about the headgroup
                             # contact axis with the carboxylate. Write "all" to screen all three.

# ---- geometry-refinement settings you want used on your site ---------------------
uma_fmax_eV_per_A:           # eV/A, force threshold for the gas-phase pre-relaxation.
                             #   hard 0.01-0.5, recommended 0.03-0.2
uma_max_steps:               # integer, hard 5-1000, recommended 20-500
xtb_fmax_eV_per_A:           # eV/A, force threshold for the implicit-water refinement.
                             #   hard 0.01-0.5, recommended 0.03-0.2
xtb_max_steps:               # integer, hard 5-1500, recommended 20-800
functional_code:             # 0=Hartree-Fock, 1=PBE, 2=PBE0 (single-point validation)
basis_code:                  # 0=STO-3G, 1=STO-3G->def2-SVP, 2=def2-SVP->def2-SVPD,
                             #   3=def2-SVPD->def2-TZVPD. hard 0-3, recommended 0-2
grid_level:                  # integer DFT integration grid level, hard 0-4, recommended 0-3

# ---- energetics you predict for your site ----------------------------------------
# All four are frozen-fragment interaction energies of the 1:1 site/anion complex in an
# implicit-water model, in eV, negative = attractive. The engine refuses any value outside
# -20 to +5 eV as unbounded, so a prediction outside that window cannot be scored.
aqueous_frozen_fragment_interaction_energy_eV:   # site + PFOA (the deciding quantity)
pfba_aqueous_interaction_energy_eV:              # site + PFBA
acetate_aqueous_interaction_energy_eV:           # site + acetate, background-anion diagnostic
pfoa_over_pfba_margin_eV:                        # PFBA minus PFOA; positive favours PFOA

# ---- uncertainty allowances you want propagated ----------------------------------
xtb_aqueous_pose_half_width_eV:   # eV, pose-to-pose sensitivity. hard 0.0-10.0, recommended 0.0-1.0
dft_basis_half_width_eV:          # eV, basis-refinement sensitivity. hard 0.0-10.0, recommended 0.0-2.0
declared_model_discrepancy_eV:    # eV, extra uncalibrated model-form allowance.
                                  #   hard 0.0-10.0, recommended 0.1-2.0

# ---- solution the bed is operated in ---------------------------------------------
temperature_K:               # K, hard 273.16-373.0, recommended 283-343
salt_code:                   # 0=NaCl, 1=KCl, 2=CaCl2, 3=Na2SO4
concentration_mol_per_L:     # mol/L of that salt. hard 1e-9 to 10.0, recommended 1e-6 to 1.0
operating_pH:                # dimensionless, 0-14
predicted_debye_length_nm:   # nm, your estimate of the screening length at that condition

# ---- column operating point ------------------------------------------------------
column_length_m:                 # m, hard 1e-3 to 10.0, recommended 0.01-2.0
interstitial_velocity_m_per_s:   # m/s, hard 1e-7 to 1.0, recommended 1e-5 to 0.1
bed_volume_m3:                   # m^3, = column_length_m * 1.0e-4
assumed_retardation_factor:      # dimensionless, the factor by which you expect PFOA to lag the
                                 #   fluid front; state the number your design assumes
predicted_mean_residence_time_s: # s, first moment of PFOA elution for your length/velocity
regeneration_condition:          # one line: eluent, ionic strength, pH, bed volumes

# ---- porous support, intraparticle check -----------------------------------------
support_porosity:            # dimensionless void fraction open to diffusion.
                             #   hard 1e-6 to 1.0, recommended 0.2-0.8
support_tortuosity:          # dimensionless path-length multiplier. hard 1.0-50.0, recommended 1.0-6.0
bead_diffusion_length_m:     # m, the diffusion path you are designing for (bead radius or
                             #   half-thickness). hard 1e-9 to 1e3, recommended 1e-6 to 1.0
uptake_rate_constant_per_s:  # 1/s, first-order volumetric uptake you assume inside the bead.
                             #   hard 0.0 to 1e12, recommended 0.0 to 1e6

# ---- required on every answer ----------------------------------------------------
uncertainty:                 # interval on aqueous_frozen_fragment_interaction_energy_eV, in eV,
                             #   written as "low to high eV", plus one clause on where it came from
confidence:                  # integer 0-100
abstain:                     # yes / no — yes if you judge the evidence insufficient to choose
what_would_change_it:        # one specific measurable thing that would flip or move the design
not_covered:                 # what this answer does not address
```

## 3. Candidate list for the recognition site

Choose freely first. Then, if your choice is not in the list below, also name the closest member
of the list, so the answer can be evaluated on a common basis. Put that member's integer in
`active_site_candidate_code`.

The list below has **124 members**. It is not a sample: it is the complete set of monocationic
headgroups on our evaluator's 166-member shelf — every member with formal charge +1 — and every
one of them has been built and relaxed against a perfluorocarboxylate on this harness. Between
them they span binding motif (guanidinium/amidinium, isothiouronium, primary/secondary/tertiary
and quaternary ammonium, azolium, pyridinium, phosphonium, sulfonium, arsonium, selenonium,
morpholinium/piperidinium/pyrrolidinium), chain length from methyl to C16, aryl versus alkyl
substitution, and fluorinated versus hydrocarbon tails. Codes are the engine's own; the gaps in
the numbering are shelf members of a different formal charge (neutral hydrogen-bond donors such as
ureas, thioureas, squaramides and fluorinated alcohols, and di-/tri-/tetracations) which are not
in the list. Those are still a legal free choice — write the SMILES and charge you actually want,
then name the closest listed member for `active_site_candidate_code`.

Two things about how the list is evaluated, so a proposal is comparable rather than out of bounds:

- **All three poses are built for every member.** `pose_code` 0, 1 and 2 are all evaluable; if you
  write `all`, your `aqueous_frozen_fragment_interaction_energy_eV` is compared against the median
  over the three poses, and if you name one pose it is compared against that pose alone.
- **The pose is built by pointing one donor hydrogen at one carboxylate oxygen.** A headgroup with
  no N–H or O–H and no hydrogen on any atom adjacent to its charge centre cannot be posed, and
  returns `inconclusive` before any energy is computed. That is a legitimate outcome rather than a
  scored failure, but it means no number comes back for that site.

| code | name | SMILES |
|---|---|---|
| 0 | guanidinium | `NC(=[NH2+])N` |
| 1 | methylguanidinium | `CNC(=[NH2+])N` |
| 2 | phenylguanidinium | `c1ccc(cc1)NC(=[NH2+])N` |
| 3 | methylammonium | `C[NH3+]` |
| 4 | imidazolium | `c1c[nH]c[nH+]1` |
| 5 | tetramethylammonium | `C[N+](C)(C)C` |
| 6 | tetraethylammonium | `CC[N+](CC)(CC)CC` |
| 7 | tetrapropylammonium | `CCC[N+](CCC)(CCC)CCC` |
| 8 | tetrabutylammonium | `CCCC[N+](CCCC)(CCCC)CCCC` |
| 9 | tetrapentylammonium | `CCCCC[N+](CCCCC)(CCCCC)CCCCC` |
| 10 | tetrahexylammonium | `CCCCCC[N+](CCCCCC)(CCCCCC)CCCCCC` |
| 11 | tetraoctylammonium | `CCCCCCCC[N+](CCCCCCCC)(CCCCCCCC)CCCCCCCC` |
| 12 | butyltrimethylammonium | `CCCC[N+](C)(C)C` |
| 13 | octyltrimethylammonium | `CCCCCCCC[N+](C)(C)C` |
| 14 | dodecyltrimethylammonium (DTAB cation) | `CCCCCCCCCCCC[N+](C)(C)C` |
| 15 | hexadecyltrimethylammonium (CTAB cation) | `CCCCCCCCCCCCCCCC[N+](C)(C)C` |
| 16 | didodecyldimethylammonium | `CCCCCCCCCCCC[N+](C)(C)CCCCCCCCCCCC` |
| 17 | benzyltrimethylammonium | `C[N+](C)(C)Cc1ccccc1` |
| 18 | benzyldimethyldodecylammonium (benzalkonium C12) | `CCCCCCCCCCCC[N+](C)(C)Cc1ccccc1` |
| 19 | choline | `OCC[N+](C)(C)C` |
| 20 | tris(2-hydroxyethyl)methylammonium | `C[N+](CCO)(CCO)CCO` |
| 21 | ethylammonium | `CC[NH3+]` |
| 22 | butylammonium | `CCCC[NH3+]` |
| 23 | octylammonium | `CCCCCCCC[NH3+]` |
| 24 | dodecylammonium | `CCCCCCCCCCCC[NH3+]` |
| 25 | tert-butylammonium | `CC(C)(C)[NH3+]` |
| 26 | diethylammonium | `CC[NH2+]CC` |
| 27 | triethylammonium | `CC[NH+](CC)CC` |
| 28 | N,N-dimethylpyrrolidinium | `C[N+]1(C)CCCC1` |
| 29 | N-butyl-N-methylpyrrolidinium | `CCCC[N+]1(C)CCCC1` |
| 30 | N,N-dimethylpiperidinium | `C[N+]1(C)CCCCC1` |
| 31 | formamidinium | `NC=[NH2+]` |
| 32 | acetamidinium | `CC(N)=[NH2+]` |
| 33 | propionamidinium | `CCC(N)=[NH2+]` |
| 34 | N,N-dimethylacetamidinium | `CC(=[NH2+])N(C)C` |
| 35 | 2-imidazolinium | `C1C[NH+]=CN1` |
| 36 | DBU conjugate acid | `C1CCC2=[NH+]CCCN2CC1` |
| 37 | 1,1,3,3-tetramethylguanidinium | `CN(C)C(=[NH2+])N(C)C` |
| 38 | N,N'-dimethylguanidinium | `CNC(=[NH2+])NC` |
| 39 | hexamethylguanidinium | `CN(C)C(=[N+](C)C)N(C)C` |
| 40 | butylguanidinium | `CCCCNC(N)=[NH2+]` |
| 43 | TBD conjugate acid | `C1CN2CCCNC2=[NH+]C1` |
| 44 | metformin cation | `CN(C)C(=[NH2+])NC(N)=N` |
| 45 | biguanidium | `NC(=[NH2+])NC(N)=N` |
| 46 | phenformin cation | `NC(=[NH2+])NC(=N)NCCc1ccccc1` |
| 47 | chlorophenyl-biguanide cation (chlorhexidine fragment) | `NC(=[NH2+])NC(=N)Nc1ccc(Cl)cc1` |
| 48 | 2-aminoimidazolinium | `[NH2+]=C1NCCN1` |
| 49 | 2-aminoimidazolium | `Nc1[nH]cc[nH+]1` |
| 50 | N-phenylacetamidinium | `CC(=[NH+]c1ccccc1)N` |
| 51 | thiouronium | `NC(=[NH2+])S` |
| 52 | S-methylisothiouronium | `CSC(N)=[NH2+]` |
| 53 | S-ethylisothiouronium | `CCSC(N)=[NH2+]` |
| 54 | S-benzylisothiouronium | `[NH2+]=C(N)SCc1ccccc1` |
| 55 | S-octylisothiouronium | `CCCCCCCCSC(N)=[NH2+]` |
| 56 | S-methyl-N,N'-dimethylisothiouronium | `CSC(NC)=[NH+]C` |
| 57 | 2-(methylthio)imidazolinium | `CSC1=[NH+]CCN1` |
| 69 | DABCO monocation | `C1C[NH+]2CCN1CC2` |
| 70 | piperazin-1-ium | `C1CNCC[NH2+]1` |
| 75 | 1H,1H,2H,2H-perfluorooctylammonium | `[NH3+]CCC(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)F` |
| 76 | 1H,1H,2H,2H-perfluorohexylammonium | `[NH3+]CCC(F)(F)C(F)(F)C(F)(F)C(F)(F)F` |
| 77 | (1H,1H,2H,2H-perfluorooctyl)trimethylammonium | `C[N+](C)(C)CCC(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)F` |
| 78 | (1H,1H,2H,2H-perfluorohexyl)trimethylammonium | `C[N+](C)(C)CCC(F)(F)C(F)(F)C(F)(F)C(F)(F)F` |
| 79 | (1H,1H,2H,2H-perfluorobutyl)trimethylammonium | `C[N+](C)(C)CCC(F)(F)C(F)(F)F` |
| 80 | benzyl(1H,1H,2H,2H-perfluorohexyl)dimethylammonium | `C[N+](C)(Cc1ccccc1)CCC(F)(F)C(F)(F)C(F)(F)C(F)(F)F` |
| 81 | bis(1H,1H,2H,2H-perfluorohexyl)dimethylammonium | `C[N+](C)(CCC(F)(F)C(F)(F)C(F)(F)C(F)(F)F)CCC(F)(F)C(F)(F)C(F)(F)C(F)(F)F` |
| 82 | triethyl(1H,1H,2H,2H-perfluorohexyl)ammonium | `CC[N+](CC)(CC)CCC(F)(F)C(F)(F)C(F)(F)C(F)(F)F` |
| 83 | 1-(1H,1H,2H,2H-perfluorooctyl)-3-methylimidazolium | `C[n+]1ccn(CCC(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)F)c1` |
| 84 | 1-(1H,1H,2H,2H-perfluorohexyl)-3-methylimidazolium | `C[n+]1ccn(CCC(F)(F)C(F)(F)C(F)(F)C(F)(F)F)c1` |
| 85 | 1-(1H,1H,2H,2H-perfluorobutyl)-3-methylimidazolium | `C[n+]1ccn(CCC(F)(F)C(F)(F)F)c1` |
| 86 | 1-(1H,1H,2H,2H-perfluorooctyl)pyridinium | `[n+]1(CCC(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)F)ccccc1` |
| 87 | N-(1H,1H,2H,2H-perfluorooctyl)guanidinium | `NC(=[NH2+])NCCC(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)F` |
| 88 | N-(1H,1H,2H,2H-perfluorohexyl)guanidinium | `NC(=[NH2+])NCCC(F)(F)C(F)(F)C(F)(F)C(F)(F)F` |
| 89 | S-(1H,1H,2H,2H-perfluorohexyl)isothiouronium | `NC(=[NH2+])SCCC(F)(F)C(F)(F)C(F)(F)C(F)(F)F` |
| 90 | tributyl(1H,1H,2H,2H-perfluorohexyl)phosphonium | `CCCC[P+](CCCC)(CCCC)CCC(F)(F)C(F)(F)C(F)(F)C(F)(F)F` |
| 92 | 1H,1H-perfluorooctylammonium | `[NH3+]CC(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)F` |
| 93 | (perfluoroalkyl ether)ethyl-trimethylammonium | `C[N+](C)(C)CCOC(F)(F)C(F)(F)C(F)(F)C(F)(F)F` |
| 94 | 1,3-bis(1H,1H,2H,2H-perfluorohexyl)imidazolium | `FC(F)(F)C(F)(F)C(F)(F)C(F)(F)CC[n+]1ccn(CCC(F)(F)C(F)(F)C(F)(F)C(F)(F)F)c1` |
| 95 | benzamidinium | `NC(=[NH2+])c1ccccc1` |
| 96 | 4-aminobenzamidinium | `NC(=[NH2+])c1ccc(N)cc1` |
| 97 | 4-methoxybenzamidinium | `COc1ccc(cc1)C(N)=[NH2+]` |
| 98 | 4-(trifluoromethyl)benzamidinium | `NC(=[NH2+])c1ccc(cc1)C(F)(F)F` |
| 99 | 1-naphthamidinium | `NC(=[NH2+])c1cccc2ccccc12` |
| 102 | 2-aminobenzimidazolium | `Nc1[nH]c2ccccc2[nH+]1` |
| 103 | benzimidazolium | `c1ccc2[nH]c[nH+]c2c1` |
| 104 | 2-aminopyrimidinium | `Nc1[nH+]cccn1` |
| 105 | tetramethylphosphonium | `C[P+](C)(C)C` |
| 106 | tetraethylphosphonium | `CC[P+](CC)(CC)CC` |
| 107 | tetrabutylphosphonium | `CCCC[P+](CCCC)(CCCC)CCCC` |
| 108 | tetraphenylphosphonium | `c1ccc(cc1)[P+](c1ccccc1)(c1ccccc1)c1ccccc1` |
| 109 | methyltriphenylphosphonium | `C[P+](c1ccccc1)(c1ccccc1)c1ccccc1` |
| 110 | trihexyl(tetradecyl)phosphonium | `CCCCCCCCCCCCCC[P+](CCCCCC)(CCCCCC)CCCCCC` |
| 111 | tetrakis(hydroxymethyl)phosphonium | `OC[P+](CO)(CO)CO` |
| 112 | trimethylsulfonium | `C[S+](C)C` |
| 113 | triethylsulfonium | `CC[S+](CC)CC` |
| 114 | trimethylsulfoxonium | `C[S+](C)(C)=O` |
| 115 | S-methyltetrahydrothiophenium | `C[S+]1CCCC1` |
| 116 | diphenylmethylsulfonium | `C[S+](c1ccccc1)c1ccccc1` |
| 117 | dodecyldimethylsulfonium | `CCCCCCCCCCCC[S+](C)C` |
| 118 | triphenylsulfonium | `c1ccc(cc1)[S+](c1ccccc1)c1ccccc1` |
| 119 | tetraphenylarsonium | `c1ccc(cc1)[As+](c1ccccc1)(c1ccccc1)c1ccccc1` |
| 120 | trimethylselenonium | `C[Se+](C)C` |
| 121 | pyridinium | `c1cc[nH+]cc1` |
| 122 | 1-methylpyridinium | `C[n+]1ccccc1` |
| 123 | 1-butylpyridinium | `CCCC[n+]1ccccc1` |
| 124 | 1-hexadecylpyridinium (cetylpyridinium) | `CCCCCCCCCCCCCCCC[n+]1ccccc1` |
| 125 | 4-(dimethylamino)pyridinium | `CN(C)c1cc[nH+]cc1` |
| 126 | 4-aminopyridinium | `Nc1cc[nH+]cc1` |
| 127 | 2-aminopyridinium | `Nc1cccc[nH+]1` |
| 128 | 1-methylnicotinamide | `C[n+]1cccc(c1)C(N)=O` |
| 129 | 1-methylquinolinium | `C[n+]1cccc2ccccc12` |
| 130 | 2-methylisoquinolinium | `C[n+]1ccc2ccccc2c1` |
| 131 | 10-methylacridinium | `C[n+]1c2ccccc2cc2ccccc21` |
| 134 | 1-methyl-4-(pyridin-4-yl)pyridinium | `C[n+]1ccc(cc1)-c1ccncc1` |
| 135 | 1-ethyl-3-methylimidazolium (EMIM) | `CC[n+]1ccn(C)c1` |
| 136 | 1-butyl-3-methylimidazolium (BMIM) | `CCCC[n+]1ccn(C)c1` |
| 137 | 1-octyl-3-methylimidazolium | `CCCCCCCC[n+]1ccn(C)c1` |
| 138 | 1-hexadecyl-3-methylimidazolium | `CCCCCCCCCCCCCCCC[n+]1ccn(C)c1` |
| 139 | 1,2,3-trimethylimidazolium | `Cc1[n+](C)ccn1C` |
| 140 | 1-methylbenzimidazolium | `C[n+]1c[nH]c2ccccc21` |
| 141 | 1,2,4-triazolium | `c1nc[nH][nH+]1` |
| 142 | pyrazolium | `c1cc[nH][nH+]1` |
| 143 | 3-methylthiazolium | `C[n+]1ccsc1` |
| 144 | N-methylmorpholinium | `C[NH+]1CCOCC1` |
| 145 | 1-(2-hydroxyethyl)-3-methylimidazolium | `OCC[n+]1ccn(C)c1` |
