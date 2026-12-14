# Primary sources and provenance

Primary web records and publisher-hosted supplementary assets were checked on
2026-08-11. DOI links below are the durable source identifiers.

## Selected receptor: GC5A-6C

1. Z. Zheng et al., "Guanidinocalix[5]arene for sensitive fluorescence
   detection and magnetic removal of perfluorinated pollutants," *Nature
   Communications* **10**, 5762 (2019),
   [doi:10.1038/s41467-019-13775-1](https://doi.org/10.1038/s41467-019-13775-1).

   This is the direct experimental anchor for the modeled receptor. The paper
   names 5,11,17,23,29-pentaguanidinium-31,32,33,34,35-penta(4-methylpentyloxy)-
   calix[5]arene (GC5A-6C), reports PFOA `Ka = (1.7 +/- 0.3)e7 M^-1` from a 1:1
   competitive indicator-displacement model in 10 mM HEPES at pH 7.4 and 25 C,
   and reports a threaded GC5A-6C/PFOA geometry optimized at
   B3LYP-D3/6-31G(d)/SMD(water). The observed affinity is receptor provenance,
   not a calibration target for this workflow.

2. Z. Zheng et al., "Ultrasensitive and specific fluorescence detection of a
   cancer biomarker via nanomolar binding to a guanidinium-modified calixarene,"
   *Chemical Science* **9**, 2087-2091 (2018),
   [doi:10.1039/C7SC04989G](https://doi.org/10.1039/C7SC04989G).

   This is the cited synthesis/design source for GC5A: calix[5]arene size fit,
   five upper-rim guanidinium groups, and lower-rim alkylation that both
   rigidifies the cone and supplies a hydrophobic region. Its synthetic route
   proceeds through lower-rim alkylation, ipso-nitration, reduction,
   guanidinylation, and deprotection. This supports chemical constructibility;
   it does not establish ChemFET immobilization chemistry.

### Source snapshots

The two files below are not distributed with this repository. Download them from
the article (doi:10.1038/s41467-019-13775-1) into `sources/` and check them
against these hashes:

- `sources/zheng2019_gc5a_supplement.pdf`
  SHA-256 `b511a3076ed1e92c259734aaf53f8c678e319383129d391960b52407da6a2ced`
- `sources/zheng2019_gc5a_fig1.png`
  SHA-256 `3cf4f291ef31061e24af0065b1f7f993916a3001fb0ae7c87cb0435fd67138cb`

The supplement is the article's Springer Nature ESM file. It
states Gaussian 16, B3LYP/6-31G(d), D3 dispersion, SMD water, and default
optimization convergence for all reported calculations. Figure 1 was retained
only to cross-check the covalent repeat unit encoded in `pfas_model.py`.

## Independent beta-cyclodextrin baselines

3. Y. Wang et al., "Reversible parts-per-trillion-level detection of
   perfluorooctane sulfonic acid in tap water using field-effect transistor
   sensors," *Nature Water* **3**, 1187-1197 (2025),
   [doi:10.1038/s44221-025-00505-9](https://doi.org/10.1038/s44221-025-00505-9).

   This is an independent device baseline, not the molecule modeled here. It
   uses a remote-gate FET with a beta-cyclodextrin-modified reduced-graphene-
   oxide sensing membrane for **PFOS**, reports an approximately 250 ppq
   reporting limit in tap water and response under 2 min, and provides MD/free-
   energy code. Those PFOS device data are not transferred to PFOA or GC5A.

4. L. Xiao et al., "beta-Cyclodextrin Polymer Network Sequesters
   Perfluorooctanoic Acid at Environmentally Relevant Concentrations," *JACS*
   **139**, 7689-7692 (2017),
   [doi:10.1021/jacs.7b02381](https://doi.org/10.1021/jacs.7b02381).

   The DFB-cross-linked beta-CD polymer gives a PFOA Langmuir coefficient of
   `2.2e5 M^-1` and reduces 1 microgram/L PFOA to below 10 ng/L under its stated
   batch conditions. A material adsorption coefficient is not treated as a
   monomeric beta-CD association constant.

## Predecessor result that this branch does not override

The read-only main-lane screen at
`../../runs/p1_pfas_screen_20260811/MOLECULAR_SCREEN.json` found negative PFOA
selectivity margins for all simple receptors: nominal guanidinium `-0.141607
eV`, methylguanidinium `-0.158166 eV`, and phenylguanidinium `-0.268164 eV`.
The phenyl/acetate set also contains an anomalously deep pose. These data are
why this branch models the full multivalent cavity scaffold and never promotes
or experimentally calibrates a single guanidinium receptor.
