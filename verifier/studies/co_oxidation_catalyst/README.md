# Catalysis co-design v2: named CO oxidation

This directory is a CPU-only, auditable co-design case for

`CO(g) + 0.5 O2(g) -> CO2(g)`

over Ni(111), Cu(111), Rh(111), Pd(111), Pt(111), and Au(111). The final
decision selects Pd(111) with a concrete packed-bed operating point as an
in-silico candidate for subsequent wet-lab/high-fidelity validation. Pd is the
nominal periodic-DFT/BEP front-runner, while Pt leads 75.0% of the declared
descriptor/BEP scenario ensemble; the decision preserves that disagreement in
an explicit risk-aware multi-objective score rather than treating it as a veto.

## What actually ran

1. A read-only audit hashes the vendored legacy-prototype snapshot under
   `provenance/legacy_prototype` and rejects its uncalibrated bridge, synthetic
   `A<=>B` kinetics, and synthetic transport as scientific evidence. The
   accepted case is therefore self-contained and does not depend on an agent
   workspace.
2. UMA-S-1p1/OC20 ran 12 CPU surface jobs (CO and O on six fcc(111) slabs) plus
   an intentionally invalid O2-reference negative control. These are
   electronic adsorption descriptors only, never adsorption free energies.
3. Nominal kinetics use the pinned CatMAP periodic-DFT adsorption/transition
   state table. Two BEP relations are refit with saved residuals and
   leave-one-metal-out errors.
4. A reversible, atom/site-balanced three-step CO-oxidation worker imposes
   detailed balance from Cantera gas thermochemistry. Its scalar bounded root
   solver resolves poisoned coverage limits without subtracting huge gross
   fluxes.
5. A packed-bed worker couples the intrinsic rate to Wakao-Funazkri external
   film transfer and Ergun pressure drop. Pressure drop is enforced at the
   derived 90%-conversion bed length, not only at the nominal 0.10 m bed.
6. A deterministic design sweep evaluates all 96 combinations of six metals,
   four particle diameters, and four superficial velocities. The selection is
   then checked at all four independent +/-10% diameter/velocity corners.
7. Lightweight PySCF PBE/def2-SVP M4 checks were genuinely attempted for Pd
   and Pt. Plain SCF and the declared finite-smearing fallback both failed on
   the clean clusters for `2S=0/2`; all unconverged energies remain provenance
   only. No near/far difference, adsorption delta, or free energy was formed.
8. A fixed-seed, 256-sample scenario propagation carries the union of UMA vs
   periodic-DFT descriptor discrepancy and paired-bootstrap BEP variation into
   TOFs and rank frequencies. It is an envelope, not a confidence interval.
9. The decision layer scores candidates with 0.35 risk-adjusted intrinsic
   activity, 0.30 reactor productivity, 0.20 pressure-drop headroom, and 0.15
   passed local robustness. It selects the highest score among candidates with
   a feasible reactor point, with deterministic scenario-fraction/name
   tie-breaks.
10. Five registry engines then independently replay quantities derived from the
    selected design: CO ideal-gas thermochemistry, the isolated reversible CO
    adsorption step, selected-particle reaction-diffusion, triplet O2 gas-phase
    binding, and local particle heat release. Their complete request mappings,
    upstream record hashes, declared constants, and scope boundaries are retained
    in `outputs/candidate_lane_evidence/application_bindings.json`. They validate
    the application context but remain excluded from the selection score.

## Key results

- Production feed: `yCO=0.010`, `yO2=0.006`, `yCO2=1e-12`, balance N2 at 500 K
  and 1 atm. O2 is 20% above the amount required for complete CO conversion;
  total reactant fraction is 0.016, below the declared dilute-film limit 0.05.
- Fail-closed stoichiometric control: the CatMAP-ratio diluted feed
  (`yO2=0.003333333333`) has a CO-conversion ceiling of 2/3 and correctly fails
  the 90% target preflight.
- Nominal intrinsic TOF order: `Pd > Pt > Rh > Ni > Au > Cu`; Pd and Pt give
  9.4094 and 1.9801 CO2/site/s, respectively, under the production feed.
- Scenario leaders: Pt 192/256, Pd 56/256, Rh 8/256. The 0.80 ranking-stability
  gate fails because Pt's fraction is 0.750.
- Selected reactor operating point: Pd, dp=2.0 mm, u=0.50 m/s,
  `L90=1.040731 m`, target-length pressure drop 0.043519, particle Re 26.14,
  and minimum external-film effectiveness 0.99525. All four +/-10% corners
  pass every target-design gate; their pressure drops span 0.03157-0.05923.
- The faster-ranked `dp=2.0 mm, u=0.30 m/s` point is rejected because its
  low-diameter/low-velocity corner has Re 12.70, outside the source domain.
- PySCF selection: attempted `[Pd, Pt]`, completed `[]`, failed `[Pd, Pt]`.
- Selected-design validation results: pMuTT gives CO entropy 212.82 J/(mol K)
  versus Cantera 212.85 J/(mol K); the reduced Cantera CO-adsorption replay
  reproduces `K1=7.53351`; the selected-particle OpenPNM screen gives a Thiele
  modulus of 0.1486; PBE/def2-TZVP gives 6.242 eV for triplet O2 versus the
  5.213 eV spectroscopic well depth; and the uniform-source FEM scenario gives
  a 0.00587 K local particle temperature rise.
- Decision: selected_conditional_catalyst_for_wet_lab_validation.
- Primary decision contract: outputs/decision.json, with
  decision_status=design_selected,
  validation_status=in_silico_candidate_for_wet_lab, the exact selected
  catalyst/reactor design, candidate scores, and flat engine evidence entries.
  The registry-wrapper portfolio records `uma_surface`, `pmutt_thermo`,
  `cantera_kinetics`, `openpnm_transport`, `pyscf_dft`, and `skfem_poisson` are
  study-owned and hashed. The five validation records other than UMA use
  non-default requests derived from the retained Pd(111) design and carry
  application relevance, exact request, and input-binding provenance in the
  decision contract. They remain independent validation only and are excluded
  from the selection score. The failed PySCF M4 bridge remains recorded as a
  validation limitation, not as a reason to discard the in-silico candidate.

## Run

The expensive UMA jobs, 96-point reactor sweep, and failed PySCF attempts are
already recorded. Rebuild all downstream deterministic outputs with:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD" TMPDIR="$PWD/tmp" \
  ../../.venv-lane/bin/python -B pipeline.py \
  --reuse-surface --reuse-dft --reuse-reactor-design
```

Run tests and verify the manifest:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD" \
  ../../.venv-lane/bin/python -B -m unittest discover -s tests -v
../../.venv-lane/bin/python -B hash_manifest.py --verify
```

Force a real rerun of all five selected-design validation engines with:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD" TMPDIR="$PWD/tmp" \
  ../../.venv-lane/bin/python -B candidate_lane_evidence.py --refresh
```

See SCIENTIFIC_BOUNDARY.md for the claim boundary, INTEGRATION.md for
the decision/evidence contract, and ACCEPTANCE.md for machine-checkable
acceptance criteria. Primary sources are the
[Falsig et al. CO-oxidation study](https://doi.org/10.1002/anie.200801479),
[CatMAP paper](https://doi.org/10.1007/s10562-015-1495-6),
[exact CatMAP tutorial energy table](https://github.com/SUNCAT-Center/catmap/blob/master/tutorials/2-creating_microkinetic_model/energies.txt),
[exact tutorial mechanism](https://github.com/SUNCAT-Center/catmap/blob/master/tutorials/2-creating_microkinetic_model/CO_oxidation.mkm),
[UMA paper](https://arxiv.org/abs/2506.23971), and
[Wakao-Funazkri correlation](https://doi.org/10.1016/0009-2509(78)85120-3).
