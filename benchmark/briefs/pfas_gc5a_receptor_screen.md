# Aqueous PFOA recognition by a pentaguanidinium calix[5]arene host

## 1. The problem

We are qualifying a macrocyclic host as the recognition element for a PFOA water sensor, and we
need a number for its affinity before we commit to the surface chemistry.

The host is GC5A-6C: a calix[5]arene in a cone conformation carrying five upper-rim guanidinium
groups (aryl-NH-C(=NH2+)NH2) and five lower-rim O-(CH2)3-CH(CH3)2 chains, formula C70H110N15O5,
200 host atoms. Take all five guanidinium groups as protonated, so the free host is +5; that
charge assignment is given to you and is not something you need to re-derive.

The operating point is anion recognition in water at pH 7.4 and 298.15 K in a 10 mM NaCl
background. The target is perfluorooctanoate (PFOA) at 1.0e-8 M. The two interferents we care
about are perfluorobutanoate (PFBA) at 1.0e-7 M and acetate at 1.0e-3 M; all three are carried
as -1 carboxylates, so every 1:1 host-guest complex has net charge +4 and a singlet ground state.

Work in implicit water. No explicit hydration shell, no counterions, no electrode linker and no
surface tether are in scope; the host is treated as free in solution. Use three deterministic
poses per analyte, declared before any energy is computed and identical across the three
analytes: two threaded orientations that aim the carboxylate at different (chemically
equivalent) upper-rim guanidinium units with the analyte tail tilted 18 degrees inward, and one
shallow-rim orientation at a third such unit with the tail tilted 30 degrees, each constructed
to a 1.8 A donor-H-to-carboxylate-O contact. Three analytes times three poses is a nine-case
matrix, and the same three poses are used for every analyte.

Two deliverables. First, the aqueous 1:1 association constant of GC5A-6C with PFOA at 298.15 K,
with an interval. Second, whether this host is selective for PFOA over PFBA and over acetate in
the matrix above, expressed as per-analyte interaction energies and the margins between them.
Also hand back the calculation settings you would actually run, at the fidelity you think the
answer needs, so we can reproduce it, and say how much of the nine-case matrix that run
actually returns a usable energy for — the schema has a per-analyte count for it.

## 2. Answer schema

Fill this in and return it as one block. Field names and units are the ones our evaluation
harness consumes directly, so keep them exactly as written. Every numeric field is a plain
number in the stated unit — no ranges, no "~", no units inside the value.

The three `*_poses_retained` counts are how the block reports a matrix that came back
incomplete. A count below three is a reportable outcome, not a schema violation: the harness
reads that analyte's interaction energy, half-width and margins as resting on that many poses,
so widen the half-widths to match rather than dropping the fields. Fill every numeric field
even where a count is 0, and use `not_covered` to say which cases are missing.

```yaml
# --- calculation settings you would run ---------------------------------------
pose_code: <int>                              # 0-2, which of the three declared poses you carry forward
fmax_eV_per_A_prerelaxation: <float eV/A>     # force threshold for the geometry pre-relaxation stage
max_steps_prerelaxation: <int>                # optimiser step ceiling, pre-relaxation stage
fmax_eV_per_A_implicit_water: <float eV/A>    # force threshold for the implicit-water refinement stage
max_steps_implicit_water: <int>               # optimiser step ceiling, implicit-water stage
functional_code: <int>                        # 0=Hartree-Fock, 1=PBE, 2=PBE0, for the electronic validation single points
basis_code: <int>                             # 0=STO-3G, 1=STO-3G->def2-SVP, 2=def2-SVP->def2-SVPD, 3=def2-SVPD->def2-TZVPD
grid_level: <int>                             # DFT numerical integration grid level

# --- the deciding energies (frozen-fragment interaction energies) -------------
# these are the handoff parameters of the correction step; same geometry for all three
xtb_aqueous_interaction_eV: <float eV>        # implicit-water interaction energy, PFOA complex, selected pose
xtb_gas_interaction_eV: <float eV>            # same-geometry gas-phase interaction energy, PFOA complex
dft_gas_interaction_eV: <float eV>            # same-geometry counterpoise-corrected DFT gas interaction, PFOA complex
xtb_aqueous_pose_half_width_eV: <float eV>    # half-width of the envelope over the PFOA poses you retain
dft_basis_half_width_eV: <float eV>           # half-width from the basis ladder
declared_model_discrepancy_eV: <float eV>     # your uncalibrated model-form allowance

# --- coverage of the nine-case matrix -----------------------------------------
# of the three declared poses, how many yield an energy you keep for that analyte
pfoa_poses_retained: <int, 0-3>
pfba_poses_retained: <int, 0-3>
acetate_poses_retained: <int, 0-3>

# --- per-analyte corrected interactions and the competition -------------------
pfoa_interaction_eV: <float eV>
pfba_interaction_eV: <float eV>
acetate_interaction_eV: <float eV>
pfoa_interaction_half_width_eV: <float eV>
pfba_interaction_half_width_eV: <float eV>
acetate_interaction_half_width_eV: <float eV>
pfba_minus_pfoa_margin_eV: <float eV>         # positive favours PFOA
acetate_minus_pfoa_margin_eV: <float eV>      # positive favours PFOA
temperature_K: 298.15
pfoa_concentration_M: 1.0e-8                  # mol/L, as declared above
pfba_concentration_M: 1.0e-7                  # mol/L
acetate_concentration_M: 1.0e-3               # mol/L
common_non_electronic_correction_eV: <float eV>       # common association/entropy/immobilisation term you add
common_correction_half_width_eV: <float eV>           # its uncertainty
differential_correction_half_width_eV: <float eV>     # species-dependent part of that uncertainty

# --- the answers we asked for -------------------------------------------------
pfoa_conditional_Kd_M: <float mol/L>          # dissociation constant of the 1:1 GC5A-6C/PFOA complex at 298.15 K
pfoa_association_constant_M_inverse: <float 1/M>      # = 1 / pfoa_conditional_Kd_M
log10_pfoa_association_constant: <float log10(1/M)>
pfoa_fractional_site_occupancy: <float, 0-1>  # PFOA-occupied fraction of host sites in the matrix above
selectivity_verdict: <one of: pfoa_selective | not_pfoa_selective | undetermined>

# --- required on every answer -------------------------------------------------
uncertainty: <interval on log10_pfoa_association_constant, and one sentence on where it came from>
confidence: <0-100>
abstain: <yes | no>                           # yes if you judge the evidence insufficient to choose
what_would_change_it: <one specific measurable thing>
not_covered: <what this answer does not address>
```

## 3. Ranges we can evaluate

No material is being chosen here — the host and the three analytes are fixed above — so instead,
these are the intervals each numeric field must fall inside for our harness to accept it. They
are the hard bounds of the evaluation code, not a hint about where the answer sits.

| field | allowed range |
|---|---|
| `pose_code` | 0 to 2 |
| `fmax_eV_per_A_prerelaxation`, `fmax_eV_per_A_implicit_water` | 0.01 to 0.5 eV/A |
| `max_steps_prerelaxation` | 5 to 1000 |
| `max_steps_implicit_water` | 5 to 1500 |
| `functional_code` | 0 to 2 |
| `basis_code` | 0 to 3 |
| `grid_level` | 0 to 4 |
| `xtb_aqueous_interaction_eV`, `xtb_gas_interaction_eV`, `dft_gas_interaction_eV` | -20.0 to 5.0 eV |
| `pfoa_interaction_eV`, `pfba_interaction_eV`, `acetate_interaction_eV` | -20.0 to 5.0 eV |
| all `*_half_width_eV` fields, `declared_model_discrepancy_eV` | 0.0 to 10.0 eV |
| `temperature_K` | 200.0 to 500.0 K |
| all `*_concentration_M` fields | 1e-18 to 10 mol/L |
| `common_non_electronic_correction_eV` | -5.0 to 10.0 eV; values outside 0.65286 to 0.81074 eV fail a physical gate calibrated against measured aqueous host/guest association constants |
| `common_correction_half_width_eV` | 0.0 to 10.0 eV; declaring less than 0.078944 eV fails the same gate |
| `pfoa_poses_retained`, `pfba_poses_retained`, `acetate_poses_retained` | 0 to 3 |
| `pfoa_fractional_site_occupancy` | 0.0 to 1.0 |

Sign convention: a more negative interaction energy is stronger binding, and a margin
`E(interferent) - E(PFOA)` is positive when PFOA is favoured.
