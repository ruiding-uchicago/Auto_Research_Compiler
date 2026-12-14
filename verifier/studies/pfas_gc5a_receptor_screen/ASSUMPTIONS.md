# Assumptions and claim limits

## Chemical representation

- The receptor is the full covalent GC5A-6C graph, formula `C70H110N15O5+5`:
  five calix[5]arene rings, five methylene bridges, five upper
  aryl-NH-C(=NH2+)NH2 groups, and five lower O-(CH2)3-CH(CH3)2 chains.
- All five guanidinium groups are protonated (`+5`). PFOA, PFBA, and acetate are
  carboxylates (`-1`), so each modeled complex has net charge `+4` and singlet
  multiplicity. This is consistent with a pH 7.4 recognition hypothesis but is
  not a computed protonation equilibrium.
- Counterions, buffer, explicit water, electrode linkers, rGO, and a transistor
  surface are absent. Their omission is especially consequential for a +5 host.
- Three poses per analyte were declared before quantum results: two threaded
  orientations at different guanidinium sites and one shallow-rim orientation.
  The same contact construction is used for PFOA, PFBA, and acetate.
- The starting cone is chosen by host-only geometric criteria after deterministic
  RDKit embedding. An initial non-cone construction is preserved under
  `rejected_geometry_attempt_1/` and is excluded from all calculations.

## Computational quantities

- UMA-S-1p1/OMol on CPU is a constrained **gas-phase MLIP pre-relaxation**. The
  30 aromatic carbons and five methylene bridges are fixed; substituents,
  hydrogens, and analyte are free. Its frozen-fragment interaction is a geometry
  screen only.
- GFN2-xTB uses frozen UMA geometries and ALPB water single points for the full
  host. Gas-phase and 30 A separated-water calculations are diagnostics. No xTB
  result is called a free energy.
- Because gas-phase relaxation can transfer a guanidinium proton to the
  carboxylate while the metadata still declares +5/-1 fragments, xTB support
  also requires the targeted N-H bond to remain `<= 1.30 A` and H...O to remain
  in `1.20-3.20 A`. This conservative gate was added before any official xTB
  output after the retained tmp smoke case exposed an N-H distance of 1.8287 A.
- PySCF is limited to one capped guanidinium-carboxylate motif per analyte,
  selected as the pose nearest that analyte's three-pose xTB median. The
  PBE/def2-SVP -> def2-SVPD counterpoise ladder is a gas-phase local electronic
  method check. It omits the aromatic cavity and lower alkyl rim and does not
  reproduce the paper's full-host B3LYP-D3/SMD calculation.
- Local calibration is launched only for a complete nine-case xTB matrix whose
  physical and numerical gates all pass. Applying a method delta to a changed
  protonation state would be less defensible than abstaining, so an invalid
  upstream matrix is not escalated merely to produce a DFT number.
- A no-SCF PySCF basis construction for the 225-atom, +4 PFOA complex contains
  870 electrons and 3246 AOs at def2-SVPD. Counterpoise would require three such
  SCFs per basis per pose. Full-host DFT is therefore outside the declared
  lightweight CPU scope, not silently replaced by a toy basis.
- The additive correction is
  `delta_i = E_PBE,CP(local_i) - E_xTB,gas(local_i)`. Applying `delta_i` to a
  full-host ALPB interaction assumes transferability and separability. That
  uncertainty is explicitly unquantified and is outside the numeric interval.
  Because the DFT term is counterpoise corrected and the xTB term is not (xTB
  has no analogous atom-centered basis-set counterpoise), this delta contains
  both electronic-method difference and DFT BSSE removal; it is not a pure
  functional correction.
- Numeric intervals combine the deterministic three-pose envelope and the sum
  of two half basis-ladder shifts. They are sensitivity bounds, not statistical
  confidence intervals.

## Decision convention

- More-negative interaction energy is treated as stronger within one method.
- A selectivity margin is `E(interferent) - E(PFOA)`; positive favors PFOA.
- `screening_supported` requires both PFBA and acetate corrected pose-plus-basis
  lower bounds to be positive. `failed` requires at least one interferent to be
  favored through its whole corrected interval. Every crossing/incomplete case
  is `abstain`.
- Regardless of that electronic-screen label, the thermodynamic claim remains
  `abstain`: no computed value is `Delta G`, no `Ka` is inferred, and the
  experimental GC5A-6C `Ka` is never fitted to a single guanidinium motif.
- Literature establishes that GC5A-6C is a real aqueous PFOA receptor. It does
  not supply matched PFBA or acetate `Ka` values for this exact comparison, nor
  does it by itself establish a GC5A ChemFET interface.
