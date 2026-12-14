# Assumptions

- Added PFOS concentrations use the paper's `ng/L = ppt` convention. The blank
  tap water reportedly already contains about 2 ppt PFOS; no subtraction beyond
  the published differential threshold shift is invented.
- Fig. 2c SEM values are treated as one-standard-deviation independent Gaussian
  uncertainties because raw replicate covariance is unavailable. This is an
  explicit approximation, not a claim about the original sampling distribution.
- The 10 ppt source point is held out as independent validation. Its residual
  is reported as a diagnostic/risk flag only; it is excluded from the 4 ppt
  selection interval, DEVSIM stress cases, and design score.
- The empirical adapter domain is 0.25-100 ppt. Values outside it are rejected;
  post-saturation 1000 and 10000 ppt points are not used for extrapolation.
- The author TCAA topology is neutral trichloroacetic acid. Near-neutral aqueous
  modeling instead removes its acidic hydrogen and declares trichloroacetate
  charge -1. The source-neutral graph is a rejected negative control.
- UMA is used only as an OMol CPU gas-phase pre-relaxer. The composition and
  charge are accepted by the model interface, but beta-CD-scale accuracy is not
  independently validated.
- GFN2-xTB uses ALPB water, constrained beta-CD core atoms, and no explicit
  electrode, counterions, buffer, or water molecules. Its electronic values do
  not estimate thermodynamic binding.
- The published enhanced-sampling constants are independent literature results.
  Public author data do not include trajectories needed for a full local rerun.
- DEVSIM's 2-D reference nMOS current is A/cm. It tests transfer sensitivity to
  an empirical shift and is not a calibrated CD4007UB or remote-gate model.
- FET and QCM interference evidence controls the selectivity risk score. A
  favorable host-only MD ratio cannot erase nonspecific rGO/surface response;
  failed selectivity gates remain visible and trigger wet-lab follow-up rather
  than deleting the runnable candidate.
