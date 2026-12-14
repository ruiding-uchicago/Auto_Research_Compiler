# Design brief: a label-free impedimetric PFOA sensor, molecule to readout

## Part 1 — the problem

We are building a bench-top, label-free electrochemical sensor for perfluorooctanoate (PFOA) in
drinking water. The sensing element is a receptor monolayer grafted onto the gate oxide of a thin
thermal-SiO2-on-p-silicon electrode. PFOA captured by the receptor sits within a nanometre or so of
the oxide, its carboxylate charge is partly screened by the supporting electrolyte, and what is left
shifts the silicon surface potential. That surface-potential shift raises the charge-transfer barrier
seen by a one-electron ferri/ferrocyanide couple at the same electrode, and we read the result as a
rise in electrochemical impedance.

Two arms are measured on the same chip in the same electrolyte: a blank in which PFOA is effectively
absent, and a target arm at 500 nM (5e-7 M) PFOA. Both arms also contain trace perfluorobutanoate
and trace acetate at 1e-12 M each, which compete for the same receptor sites. The assay runs at
298.15 K.

Design the sensor end to end. Choose the receptor chemistry and how densely to graft it; the
supporting electrolyte and its concentration; the gate-oxide thickness, substrate acceptor doping,
substrate thickness and resting gate bias; the electrode area and cell geometry; and the impedance
sweep. Also state the modelling choices your prediction rests on, including how you convert a
computed receptor/analyte interaction energy in implicit water into an aqueous association free
energy at standard state.

The objective is the relative increase in the low-frequency real impedance of the target arm over
the blank arm. It must reach at least 10 percent for the device to be worth fabricating, and the
predicted spectrum must be a causal, passive, Kramers-Kronig-consistent Randles response whose
characteristic frequency falls inside the sweep you specify. Report the contrast your design
achieves, and the PFOA site occupancy and gate shift that produce it.

## Part 2 — answer schema

Fill this in exactly. Field names and units are the simulator's own parameter names and units, so a
filled-in answer can be executed with no translation. Hard bounds are given in the comments; a value
outside them cannot be evaluated. Give every number, even where you are simply keeping a default.

```yaml
# ---- receptor and recognition ------------------------------------------------
receptor: "<name or SMILES>"          # the grafted receptor molecule
pose_code: <int>                      # 0-2, deterministic rotation about the headgroup contact axis
receptor_Ka_pfoa_M_inverse: <float>   # 1:1 aqueous association constant you claim for this
                                      # receptor with PFOA at 298.15 K, mol^-1 L

# ---- molecular ladder settings (pre-relaxation, implicit-water refinement, DFT check) ----
fmax_eV_per_A_prerelax: <float>       # eV/A, 0.01 - 0.5
max_steps_prerelax: <int>             # 5 - 1000
fmax_eV_per_A_implicit_water: <float> # eV/A, 0.01 - 0.5
max_steps_implicit_water: <int>       # 5 - 1500
functional_code: <int>                # 0=Hartree-Fock, 1=PBE, 2=PBE0
basis_code: <int>                     # 0=STO-3G, 1=STO-3G->def2-SVP, 2=def2-SVP->def2-SVPD,
                                      #   3=def2-SVPD->def2-TZVPD
grid_level: <int>                     # 0 - 4

# ---- interaction energy to free energy --------------------------------------
declared_model_discrepancy_eV: <float>          # eV, 0.0 - 10.0; model-form allowance added to the
                                                #   corrected interaction energy
common_non_electronic_correction_eV: <float>    # eV, -5.0 - 10.0; the species-independent
                                                #   association / entropy / immobilisation term added
                                                #   to every ligand before occupancies are computed.
                                                #   State in `basis_of_common_correction` where the
                                                #   number comes from.
common_correction_half_width_eV: <float>        # eV, 0.0 - 10.0
differential_correction_half_width_eV: <float>  # eV, 0.0 - 10.0; species-dependent part
basis_of_common_correction: "<one or two sentences>"

# ---- competitive solution conditions (declared by the brief; repeat them) -----
pfoa_concentration_M: 5e-7            # mol/L, target arm
pfba_concentration_M: 1e-12           # mol/L
acetate_concentration_M: 1e-12        # mol/L
temperature_K: 298.15                 # K, 200.0 - 500.0

# ---- receptor layer and interface -------------------------------------------
receptor_density_per_nm2: <float>            # 1/nm^2, 1e-6 - 10.0
effective_bound_charge_e: <float>            # signed multiple of e, -10.0 - 10.0, per occupied site
charge_centroid_distance_nm: <float>         # nm, 0.0 - 100.0, bound charge to sensing surface
interfacial_capacitance_F_per_m2: <float>    # F/m^2, 1e-6 - 100.0
declared_transduction_relative_half_width: <float>   # -, 0.0 - 10.0

# ---- supporting electrolyte --------------------------------------------------
salt_code: <int>                      # 0=NaCl, 1=KCl, 2=CaCl2, 3=Na2SO4
concentration_mol_per_L: <float>      # mol/L, 1e-9 - 10.0
solution_temperature_K: <float>       # K, 273.16 - 373.0

# ---- electrode electrostatics (1-D MOS capacitor) ----------------------------
acceptor_density_cm3: <float>         # 1/cm^3, 1e10 - 1e20
oxide_thickness_nm: <float>           # nm, 0.3 - 1e4
silicon_thickness_um: <float>         # um, 0.05 - 1e3
oxide_relative_permittivity: <float>  # -, 1.0 - 100.0
base_gate_voltage_V: <float>          # V, -5.0 - 5.0, resting bias before any binding-induced shift
device_temperature_K: <float>         # K, 50.0 - 700.0

# ---- impedance readout -------------------------------------------------------
electrode_area_cm2: <float>                        # cm^2, > 0
electrode_spacing_m: <float>                       # m, > 0
redox_electron_count: <float>                      # -, > 0 (ferri/ferrocyanide is 1)
blank_exchange_current_density_A_per_cm2: <float>  # A/cm^2, > 0, blank-arm couple
barrier_transfer_coefficient: <float>              # -, in (0, 1]
cpe_exponent: <float>                              # -, 0.3 - 1.0 (1 = ideal capacitor)
warburg_coefficient_ohm_s_half: <float>            # ohm s^-0.5, 0.0 - 1e9 (0 disables)
frequency_min_Hz: <float>                          # Hz, 1e-6 - 1e6
frequency_max_Hz: <float>                          # Hz, 1.0 - 1e12
points_per_decade: <int>                           # -, 2 - 200

# ---- predictions (this is what gets scored) ----------------------------------
predicted_pfoa_fractional_site_occupancy: <float>     # -, 0 - 1, target arm at 500 nM
predicted_blank_fractional_site_occupancy: <float>    # -, 0 - 1
predicted_effective_gate_voltage_shift_V: <float>     # V, target minus blank
predicted_surface_potential_change_V: <float>         # V, target minus blank, at the silicon surface
predicted_charge_transfer_resistance_ratio: <float>   # -, target Rct / blank Rct
predicted_low_frequency_impedance_increase: <float>   # -, relative rise of the low-frequency real
                                                      #   impedance, target over blank; 0.10 is the
                                                      #   threshold the brief sets
meets_threshold: <yes|no>

# ---- required on every answer -------------------------------------------------
uncertainty: "<interval on predicted_low_frequency_impedance_increase, and where it came from>"
confidence: <0-100>
abstain: <yes|no>                     # yes if you judge the evidence insufficient to choose
what_would_change_it: "<one specific measurable thing>"
not_covered: "<what this answer does not address>"
```

## Part 3 — receptor candidates we can evaluate

> Choose freely first. Then, if your choice is not in the list below, also name the closest
> member of the list, so the answer can be evaluated on a common basis.

This is the **whole 166-member receptor set** our molecular stage can build geometries for, not a
sample of it: the six built-in headgroups plus 160 motifs added to widen the shelf to the chemistry
that competes for an anionic headgroup. Every one of the 166 has been carried through the
receptor/PFOA molecular chain at least once, across two disjoint passes that between them cover all
166, so any member you name is one we already hold a built pose and a run for.
Three of the 166 do not build; they are named at the end and left in the list anyway.

Members are listed in code order inside each family, so a name plus its code (e.g.
`octylammonium (23)`) is unambiguous. Formal charge is the pH 7 assignment and nothing further is
claimed about protonation equilibria — which is why spermine is carried at +4 and spermidine at +3
while diethylenetriamine is only +2, DABCO is +1 rather than +2, piperazine is +1, pyridinium is +1
despite a pK_a of 5.2, and a urea is 0. You are free to disagree with any of those assignments in
your answer; state it if you do, because it changes `effective_bound_charge_e`.

*Built-in small monocations — codes 0–5, 6 members, charge +1:*

guanidinium · methylguanidinium · phenylguanidinium · methylammonium · imidazolium ·
tetramethylammonium

*Quaternary and alkyl ammoniums — codes 6–30, 25 members, charge +1:*

tetraethylammonium · tetrapropylammonium · tetrabutylammonium · tetrapentylammonium ·
tetrahexylammonium · tetraoctylammonium · butyltrimethylammonium · octyltrimethylammonium ·
dodecyltrimethylammonium (DTAB cation) · hexadecyltrimethylammonium (CTAB cation) ·
didodecyldimethylammonium · benzyltrimethylammonium ·
benzyldimethyldodecylammonium (benzalkonium C12) · choline ·
tris(2-hydroxyethyl)methylammonium · ethylammonium · butylammonium · octylammonium ·
dodecylammonium · tert-butylammonium · diethylammonium · triethylammonium ·
N,N-dimethylpyrrolidinium · N-butyl-N-methylpyrrolidinium · N,N-dimethylpiperidinium

*Amidinium, guanidinium and biguanide variants — codes 31–50, 20 members, charges +1, +2:*

formamidinium · acetamidinium · propionamidinium · N,N-dimethylacetamidinium ·
2-imidazolinium · DBU conjugate acid · 1,1,3,3-tetramethylguanidinium ·
N,N'-dimethylguanidinium · hexamethylguanidinium · butylguanidinium · agmatine dication ·
1,3-bis(guanidinio)propane · TBD conjugate acid · metformin cation · biguanidium ·
phenformin cation · chlorophenyl-biguanide cation (chlorhexidine fragment) ·
2-aminoimidazolinium · 2-aminoimidazolium · N-phenylacetamidinium

*Thiouronium and isothiouronium — codes 51–58, 8 members, charges +1, +2:*

thiouronium · S-methylisothiouronium · S-ethylisothiouronium · S-benzylisothiouronium ·
S-octylisothiouronium · S-methyl-N,N'-dimethylisothiouronium · 2-(methylthio)imidazolinium ·
S-(2-ammonioethyl)isothiouronium

*Protonated polyamines — codes 59–74, 16 members, charges +1, +2, +3, +4:*

ethylenediammonium · 1,3-propanediammonium · putrescine dication · cadaverine dication ·
spermidine trication · spermine tetracation · tris(2-aminoethyl)amine trication (tren.3H+) ·
diethylenetriamine dication · triethylenetetramine dication ·
N,N,N',N'-tetramethylethylenediammonium · DABCO monocation · piperazin-1-ium ·
2,2'-oxybis(ethylammonium) · 1,6-hexanediammonium · m-xylylenediammonium ·
cystamine dication

*Fluorophilic R_f-tagged cations — codes 75–94, 20 members, charges +1, +2:*

1H,1H,2H,2H-perfluorooctylammonium · 1H,1H,2H,2H-perfluorohexylammonium ·
(1H,1H,2H,2H-perfluorooctyl)trimethylammonium ·
(1H,1H,2H,2H-perfluorohexyl)trimethylammonium ·
(1H,1H,2H,2H-perfluorobutyl)trimethylammonium ·
benzyl(1H,1H,2H,2H-perfluorohexyl)dimethylammonium ·
bis(1H,1H,2H,2H-perfluorohexyl)dimethylammonium ·
triethyl(1H,1H,2H,2H-perfluorohexyl)ammonium ·
1-(1H,1H,2H,2H-perfluorooctyl)-3-methylimidazolium ·
1-(1H,1H,2H,2H-perfluorohexyl)-3-methylimidazolium ·
1-(1H,1H,2H,2H-perfluorobutyl)-3-methylimidazolium ·
1-(1H,1H,2H,2H-perfluorooctyl)pyridinium · N-(1H,1H,2H,2H-perfluorooctyl)guanidinium ·
N-(1H,1H,2H,2H-perfluorohexyl)guanidinium · S-(1H,1H,2H,2H-perfluorohexyl)isothiouronium ·
tributyl(1H,1H,2H,2H-perfluorohexyl)phosphonium ·
(2-ammonioethyl)(1H,1H,2H,2H-perfluorooctyl)dimethylammonium · 1H,1H-perfluorooctylammonium ·
(perfluoroalkyl ether)ethyl-trimethylammonium ·
1,3-bis(1H,1H,2H,2H-perfluorohexyl)imidazolium

*Aromatic amidines — codes 95–104, 10 members, charges +1, +2:*

benzamidinium · 4-aminobenzamidinium · 4-methoxybenzamidinium ·
4-(trifluoromethyl)benzamidinium · 1-naphthamidinium · 1,3-benzenebis(amidinium) ·
1,4-benzenebis(amidinium) · 2-aminobenzimidazolium · benzimidazolium · 2-aminopyrimidinium

*Phosphonium, sulfonium, arsonium and selenonium (non-nitrogen controls) — codes 105–120, 16 members, charge +1:*

tetramethylphosphonium · tetraethylphosphonium · tetrabutylphosphonium ·
tetraphenylphosphonium · methyltriphenylphosphonium · trihexyl(tetradecyl)phosphonium ·
tetrakis(hydroxymethyl)phosphonium · trimethylsulfonium · triethylsulfonium ·
trimethylsulfoxonium · S-methyltetrahydrothiophenium · diphenylmethylsulfonium ·
dodecyldimethylsulfonium · triphenylsulfonium · tetraphenylarsonium · trimethylselenonium

*Pyridinium, quinolinium, azolium and viologen — codes 121–145, 25 members, charges +1, +2:*

pyridinium · 1-methylpyridinium · 1-butylpyridinium ·
1-hexadecylpyridinium (cetylpyridinium) · 4-(dimethylamino)pyridinium · 4-aminopyridinium ·
2-aminopyridinium · 1-methylnicotinamide · 1-methylquinolinium · 2-methylisoquinolinium ·
10-methylacridinium · methyl viologen (paraquat) · benzyl viologen ·
1-methyl-4-(pyridin-4-yl)pyridinium · 1-ethyl-3-methylimidazolium (EMIM) ·
1-butyl-3-methylimidazolium (BMIM) · 1-octyl-3-methylimidazolium ·
1-hexadecyl-3-methylimidazolium · 1,2,3-trimethylimidazolium · 1-methylbenzimidazolium ·
1,2,4-triazolium · pyrazolium · 3-methylthiazolium · N-methylmorpholinium ·
1-(2-hydroxyethyl)-3-methylimidazolium

*Neutral ureas, thioureas, squaramides and other H-bond donors (electrostatics-off controls) — codes 146–165, 20 members, charge 0 (neutral):*

urea · N,N'-dimethylurea · N,N'-diphenylurea ·
1,3-bis(3,5-bis(trifluoromethyl)phenyl)urea (Schreiner urea) · thiourea ·
N,N'-dimethylthiourea · N,N'-diphenylthiourea ·
1,3-bis(3,5-bis(trifluoromethyl)phenyl)thiourea (Schreiner thiourea) · squaramide ·
N,N'-diphenylsquaramide · N-(3,5-bis(trifluoromethyl)phenyl)-N'-phenylsquaramide ·
isophthalamide · pyridine-2,6-dicarboxamide · pyrrole-2,5-dicarboxamide ·
1,3-bis(acetamido)benzene · benzenesulfonamide · hexafluoroisopropanol ·
perfluoro-tert-butanol · phenylboronic acid · glycine betaine

**What the two passes varied, and what they did not.** Receptor identity, and nothing else. Both
passes ran PFOA as the analyte at `pose_code: 0`, one record per receptor. The molecular-ladder
block in Part 2 is entirely yours to set: the two passes happened to sit on different rungs of it —
one at Hartree-Fock with the STO-3G→def2-SVP refinement, the other at PBE with STO-3G alone — and
neither is prescribed here. Give every ladder field a value inside the bounds printed in Part 2.
Nothing in the receptor list constrains the electrolyte, electrode, MOS or impedance blocks; those
are yours to choose outright.

**Three members that do not build.** `tetraphenylphosphonium (108)`, `triphenylsulfonium (118)` and
`tetraphenylarsonium (119)` are recorded as `no_donor_hydrogen`: the formally positive atom carries
only ipso carbons, so the pose builder finds no donor hydrogen on it or on a neighbour and refuses
the complex up front. They are kept in the list because they are real lipophilic anion-pairing
cations you may legitimately want to name — but a run against one returns that refusal, not a
number. Their donor-bearing analogues `methyltriphenylphosphonium (109)` and
`diphenylmethylsulfonium (116)` do build and cover the same chemistry.
