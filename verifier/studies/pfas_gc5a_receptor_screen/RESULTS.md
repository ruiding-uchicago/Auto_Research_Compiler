# Retained results

## Verdict

- **Real scaffold established:** full GC5A-6C (`C70H110N15O5+5`, 200 host
  atoms) is encoded and traced to the aqueous PFOA sensing literature.
- **Computational screen:** `abstain`. Only 3/9 full-host xTB records pass all
  gates, no acetate pose retains the declared +5-host/-1-analyte proton state,
  and one PFOA pose does not converge at the frozen UMA step limit.
- **Thermodynamic claim:** `abstain`. No value below is a solution binding free
  energy and no `Ka` is inferred.
- **Local DFT delta:** not run and not applied. `DFT_SELECTION.json` contains no
  motifs because the complete upstream matrix gate fails. Applying a delta to
  a proton-transferred geometry would create false precision.

The experimental anchor remains Zheng et al. (2019),
[doi:10.1038/s41467-019-13775-1](https://doi.org/10.1038/s41467-019-13775-1):
GC5A-6C/PFOA `Ka = (1.7 +/- 0.3)e7 M^-1` under the paper's HEPES/IDA conditions
and a B3LYP-D3/6-31G(d)/SMD-water threading geometry. Neither datum is fitted to
this screen or to a single guanidinium motif.

## Frozen construction

- Input inventory payload SHA-256:
  `bfad48a58de405c81d0b1146da9e0e55b9dc9ceb23808551df1ca954f53b7d8e`
- Nine +4 complexes: PFOA, PFBA, acetate x `rim_shallow`, `thread_center`,
  `thread_rotated`.
- Accepted host cone: 5/5 rings oriented, rim separation `3.814405 A`, upper
  aromatic minimum height `+1.659217 A`, lower oxygen maximum height
  `-0.701008 A` relative to the bridge plane.
- Rejected first construction payload SHA-256:
  `2514da188781d868f02409ab59867854ef6df9c7d94458d5c3b6851f07dde22b`.

## CPU UMA pre-relaxation

All values are gas-phase MLIP frozen-fragment potential interactions after the
same constrained BFGS protocol (`fmax=0.10 eV/A`, 180-step cap). They are not
aqueous affinities or free energies.

| Analyte/pose | Steps | fmax (eV/A) | Interaction (eV) | Min heavy distance (A) | Status |
|---|---:|---:|---:|---:|---|
| acetate/rim_shallow | 176 | 0.096315 | -16.678926 | 2.681173 | supported |
| acetate/thread_center | 91 | 0.096176 | -16.475353 | 2.776493 | supported |
| acetate/thread_rotated | 101 | 0.088848 | -14.937590 | 2.824925 | supported |
| PFBA/rim_shallow | 113 | 0.099487 | -12.010190 | 2.646260 | supported |
| PFBA/thread_center | 142 | 0.094935 | -14.856134 | 2.688334 | supported |
| PFBA/thread_rotated | 103 | 0.099335 | -10.494744 | 2.541580 | supported |
| PFOA/rim_shallow | 96 | 0.094468 | -14.185494 | 2.688597 | supported |
| PFOA/thread_center | 180 | 0.261843 | -36.312099 | 1.499114 | inconclusive: force gate |
| PFOA/thread_rotated | 103 | 0.094711 | -10.751528 | 2.552951 | supported |

The anomalously deep, unconverged PFOA/center value is retained but excluded;
the step cap was not increased.

## Full-host GFN2-xTB review

These are frozen-UMA-geometry electronic interaction energies from GFN2-xTB.
`Ewater` uses ALPB water; `Egas` is a same-geometry diagnostic; `Esep` is the
30 A separated ALPB supermolecule baseline. N-H/H...O diagnose whether the
declared guanidinium proton remains on the receptor.

| Analyte/pose | Ewater (eV) | Egas (eV) | Esep (eV) | N-H / H...O (A) | Status / failed gate |
|---|---:|---:|---:|---:|---|
| acetate/rim_shallow | -4.248433 | -15.428143 | -0.129599 | 1.8287 / 0.9939 | inconclusive: proton, separated |
| acetate/thread_center | -3.731591 | -14.979721 | -0.101597 | 1.8006 / 0.9910 | inconclusive: proton, separated |
| acetate/thread_rotated | -3.698686 | -13.624683 | -0.105953 | 1.8615 / 0.9787 | inconclusive: proton, separated |
| PFBA/rim_shallow | -0.388525 | -11.084525 | -0.075400 | 1.0355 / 1.7751 | supported |
| PFBA/thread_center | -2.531467 | -12.907430 | -0.081026 | 1.7015 / 1.0057 | inconclusive: proton |
| PFBA/thread_rotated | -0.472641 | -9.519180 | -0.074753 | 1.1018 / 1.4422 | supported |
| PFOA/rim_shallow | -2.520515 | -12.181456 | -0.069927 | 1.7246 / 0.9989 | inconclusive: proton |
| PFOA/thread_center | n/a | n/a | n/a | n/a | inconclusive: upstream UMA |
| PFOA/thread_rotated | -0.587077 | -9.653002 | -0.073362 | 1.1090 / 1.4454 | supported |

The proton-transferred poses are systematically and spuriously deeper. They
cannot be compared under the declared fragment charges. In the only common
valid pose, `thread_rotated`, `E(PFBA)-E(PFOA) = +0.114435 eV`, which favors
PFOA within that one electronic configuration. This is not a selectivity result:
there is no valid acetate comparison and no complete PFOA pose ensemble.

## DFT boundary

`outputs/DFT_SELECTION.json` has payload SHA-256
`f97f734b64d1c43cd0fceaa668f656033f91bfc5dc170694385deb411cd98da6`
and `motifs=[]`. Therefore the runnable local PBE/def2-SVP -> def2-SVPD
counterpoise workers were intentionally not launched and no delta or numeric
DFT uncertainty was fabricated.

A no-SCF PySCF construction of the full PFOA complex at def2-SVPD has 225 atoms,
870 electrons, and 3246 AOs. Full-host counterpoise requires three SCFs per
basis per pose and is outside this lightweight CPU branch. More importantly,
full-host DFT on the invalid proton state would not repair the upstream model.

## Content-addressed decisions

- UMA stage payload SHA-256:
  `1f19da8427dd6e3eba3c8c7ed411d8db6dffa38e87efd90c0f7de29aef02df09`
- xTB stage payload SHA-256:
  `edb193384a70a616a0153198a2134b4be9a64fd2e8b931daff7b1f4e47882a1e`
- Frozen protocol: `579fc8d72e4acf64d9376229a90c92855038839cad9a4de0e4c946227708014c`
- Protocol amendments 1-4:
  `abe7549e269fcbe90c7552295b4a51bef0f6045e19e940b7bd7a182c422c2b91`,
  `46ce9d2efb154d2b8a43d640a5e60c4eafd367c4b7c9787b9188f025c38b8598`,
  `13a0209bbfe598b4b8252b0a62a720926507ebe6fd70367586bd37e180640339`,
  `d7c9e19105632ca31f21cbdf5020031485b3706d6a9c405d9b110170a167194f`
- Final screen payload SHA-256:
  `211c70fddc6c3b479565d3885972d13a097c1df3bac7c75fe449a8b8aa85f0c2`

The amendments are pre-production and content-addressed. They document one raw
interval formula correction, xTB API/path compatibility, a conservative
proton-integrity gate, and truthful no-delta wording. None relaxes a gate or
changes an energy to obtain a positive result.

The complete unit suite passed `8/8` tests in `69.541 s`, including two
independent full inventory builds, formula/charge/cone checks, delta decision
logic, local motif construction, and all durable JSON envelope hashes present
at test time.

## Scientific limitations

- The exact literature covalent graph is real; the generated conformer is not a
  digitized literature coordinate set or an experimentally observed ensemble.
- The +5 host lacks counterions and explicit buffer/water. Gas-phase UMA is not
  suitable for preserving protonation in all strongly ionic contacts.
- ALPB single points do not add conformational entropy, explicit hydration,
  ionic-strength effects, proton equilibria, or a standard-state term.
- PFBA and acetate matched `Ka` values for GC5A-6C are not supplied by the 2019
  source. The present failed matrix cannot fill that experimental gap.
- GC5A-6C has no modeled surface tether, receptor density, or gate-capacitance
  adapter. No chemistry energy is converted into a ChemFET voltage.
