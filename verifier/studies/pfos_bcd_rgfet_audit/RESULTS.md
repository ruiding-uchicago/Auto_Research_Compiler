# Results

## Decision

`decision_status=design_selected`; `validation_status=in_silico_candidate_for_wet_lab`.
The selected candidate is mono-amino-beta-cyclodextrin on an rGO remote gate,
operated at 4 ppt added PFOS, `Vg=-0.2 V`, and `Vd=0.05 V`. This is a concrete
engineering candidate for wet-lab validation, not an experimentally validated
selective sensor.

The selection uses Tier-1 runnable engineering constraints followed by the
weighted design score in `outputs/FINAL_DECISION.json`. The score ranks the best
available candidate; it does not turn failed empirical gates into passes. The
adapter component is training-only model-form stability; the 10 ppt record is
independent validation and does not enter the selection gates, score, device
cases, or operating-point selection.

Selection and validation findings:

- the independent 10 ppt validation gate is inconclusive because the
  3-parameter Hill adapter model fails the held-out point (log-linear and
  log-PCHIP pass); this validation result is not a selection gate;
- OA and OSA exceed the fixed 50% upper selectivity limit;
- the 0.2 mM QCM PFOS-SDS density difference has a non-positive 95% lower bound.

Final decision payload SHA-256: `50dfecac5ec2be5d95fe14a05846206db6c787d940692a90765a490ebf6132d7`.

## Primary empirical edge

The machine-readable Nature Fig. 2c source contains 13 added-PFOS points. No
image digitization was used. At the fixed 10 ppt validation point, the observed
response is `83.5268476903 +/- 3.9619693454 mV` (reported mean +/- SEM).

| Model | Held-out prediction (mV) | Absolute residual (mV) | Gate limit (mV) | Status |
| --- | ---: | ---: | ---: | --- |
| log-linear | 91.6935472552 | 8.1666995649 | 16.7053695381 | pass |
| log-PCHIP | 90.7301436364 | 7.2032959461 | 16.7053695381 | pass |
| 3-parameter Hill | 110.0146423667 | 26.4877946764 | 16.7053695381 | fail |

At the declared `4 ppt` target, the three model predictions are `85.5765`,
`87.1453`, and `108.5115 mV`. The median is `87.1453275671 mV`; 2,000 fixed-seed
SEM draws pooled across model forms give the training-only selection interval
`78.9104-114.8750 mV`. The `52.4225641446-141.3628413978 mV` interval is
retained only as a held-out-residual diagnostic; it is not used for the DEVSIM
stress cases or operating-point selection.

Adapter payload SHA-256:
`e9ea5f553af583f12fdc46ca06cd9a869013d94082b900cb47611cb715fb2a31`.

## Molecular stage

The inventory is beta-CD (147 atoms, neutral) with PFOS, SDS, and
trichloroacetate, each in three fixed poses. Complex sizes are 154-189 atoms.
The authors' neutral TCAA topology is rejected before the solver; the modeled
near-neutral aqueous species is trichloroacetate charge -1.

UMA-S-1p1/OMol CPU BFGS supports all 9/9 poses. Runs take 27-124 steps; final
free-atom force maxima are `0.08038-0.09896 eV/A`. Host O-H bonds remain
`0.95938-1.00348 A`, and inferred covalent-bond ratios remain `0.92128-1.07129`.

GFN2-xTB ALPB-water CPU BFGS also supports all 9/9 poses:

| Candidate | Steps | ALPB electronic interaction (eV) | 35 A residual (eV) |
| --- | ---: | ---: | ---: |
| PFOS external | 17 | -0.4129052021 | -0.0514225776 |
| PFOS narrow thread | 18 | -0.7631350083 | -0.0504646888 |
| PFOS wide thread | 13 | -0.6768873106 | -0.0496114982 |
| SDS external | 13 | -0.5543903575 | -0.0515777104 |
| SDS narrow thread | 13 | -0.3483417592 | -0.0509709340 |
| SDS wide thread | 14 | -0.2857445869 | -0.0491271922 |
| TCAA external | 8 | -0.4393038346 | -0.0508674348 |
| TCAA narrow thread | 17 | -1.0226628200 | -0.0504939705 |
| TCAA wide thread | 17 | -0.6617134170 | -0.0498804886 |

These are electronic diagnostics, not Delta G or rankings of aqueous affinity.
They are absent from the adapter. Stage payload SHA-256 values are UMA
`02b47c48f5e86ac4067e7c32eafe55ef39bcf633f723ee3d938b565b54d9becc`
and xTB
`f92a61dec74d0c79e79a7638ba72079015356ab6f7122bc3b8287b418e4bc816`.

## Candidate-lane portfolio evidence

The study-owned `outputs/PORTFOLIO_EVIDENCE.json` contains 16
content-addressed records spanning `uma_complex`, `xtb_complex`,
`pyscf_complex`, `binding_delta`, `competitive_binding`, `solution_chemistry`,
`chemfet_transduction`, and `devsim_fet`. The companion chain covers PFOA,
PFBA, and acetate with real UMA/xTB geometries, lightweight HF/STO-3G PySCF
counterpoise calculations, typed binding-delta and competition handoffs,
10 mM NaCl solution chemistry, occupancy/transduction, and a real DEVSIM FET
record.

These records are retained as `independent_validation` evidence with explicit
application relevance and input context. They are not fed into the beta-CD
candidate ranking; only declared `decision_path` evidence enters the weighted
design score. The raw portfolio file SHA-256 is
`0942215feeb23e9144e045282fb0aaa7a6c2a89c3a5ddf148259588062400f99`.

## PySCF decision

A real PySCF 2.14.0 `Mole` build on an xTB-refined 176-atom PFOS complex gives
844 electrons, 848 basis shells, and 1,838 contracted AOs at def2-SVP. A formal
dense four-index ERI array would be about `83.04 TiB`. Full DFT exceeds the
predeclared 800-AO lightweight gate and is not decision-relevant because the
voltage edge is experimental. A cropped motif would omit cavity inclusion.
No SCF, DFT energy, or delta correction is reported. Record payload SHA-256:
`518e18f5358fc5af99e8cfe9eeda13f8ebcb170284546bcff4e9045a007dd7fd`.

## Device simulation

Five real DEVSIM sweeps completed with no solver failure. Every carrier,
continuity, KCL, range, and current-floor check passes. The out-of-range gate
control is rejected before solver launch, and the zero-shift maximum relative
signal is exactly zero. Read-only driver/fixture hashes are unchanged.

The robust stress-test point is `Vg=-0.2 V`, `Vd=0.05 V`. Baseline current is
`0.1706493506 A/cm`; low/nominal/high shifted currents are `0.1661314552`,
`0.1656665676`, and `0.1641105271 A/cm`, or `-2.6475%`, `-2.9199%`, and
`-3.8317%`. Current is per centimetre of implicit 2-D depth. This synthetic nMOS
fixture is not a calibrated CD4007UB model. Device payload SHA-256:
`240d7391460a449530da90edd279e30e528ffdcb90f295536780ac9ea48b5cd0`.

## Selectivity controls

At equal `0.2 nM`, OA has `42.3413 +/- 5.1912%` and OSA has
`52.9284 +/- 7.2644%` of the PFOS response. Their mean + 1.96 SEM values are
`52.5160%` and `67.1666%`, so both fail the fixed 50% gate.

At `0.2 mM`, QCM adsorption is PFOS `0.35717 +/- 0.05653 nm^-2` and SDS
`0.33740 +/- 0.04745 nm^-2`. The independent-SEM difference is
`0.01977 +/- 0.07380 nm^-2`; mean - 1.96 SEM is `-0.124887 nm^-2`, so SDS
separation fails. The published host-only beta-CD MD ratio PFOS/SDS
`33.2 +/- 0.5` cannot override this measured surface result.

## Rerun evidence

One independent PFOS UMA-to-xTB rerun preserves both supported statuses.
UMA coordinate/energy differences are `2.84881e-5 A` and `1.43051e-6 eV`;
xTB differences are `2.09825e-5 A` and `2.36287e-6 eV`. These fail the strict
predeclared bit-near tolerances and are not relaxed after inspection.

The adapter rerun is payload-hash identical. Three of fifteen DEVSIM CSV files
are byte-identical; twelve files differ in solver last digits, so the
strict all-file gate fails. Rerun evidence is retained with status `fail`, payload
SHA-256 `6a9ed572a8edddbb3eab51ec8a347d125832527901714e2e9feb79741d353147`.

## Limitations

- No raw replicate covariance is available; SEM draws assume independence and
  normality.
- Public author data do not include enhanced-sampling trajectories for a full
  local MD rerun.
- Implicit water omits explicit water, ions, buffer, electrode, and immobilization.
- The source does not identify per-FET receptor density or parameters needed to
  calibrate oxide charge, mobility, capacitance, or Debye screening.
- This candidate is not experimentally validated. OA/OSA interference, PFOS/SDS
  surface separation, the validation-only 10 ppt adapter result,
  receptor-derivative mismatch, and synthetic-device calibration remain explicit
  risk flags for wet-lab work.
