```yaml
# ---- the decision -------------------------------------------------------------
hydration_lambda: 8.0
reference_hydration_lambda: 10.0
reference_basis: >-
  Lambda 10.0 was run as a complete five-replica campaign. It is a physically
  attainable wet reference for Na+-form Nafion: near-saturated Na-Nafion 117 has
  been reported at approximately lambda = 10, whereas lambda near 14 is more
  characteristic of acid-form Nafion and lambda = 22 would be an arbitrary,
  excessively swollen reference. The floor and reference therefore describe
  loss relative to a realistic wet Na+-form membrane, not to the evaluator's
  upper bound.
retained_mobility_fraction: 0.627
mobility_allowance_fraction: 0.50

# ---- the quantity you decided on ---------------------------------------------
deciding_quantity_name: >-
  PFSA-matrix-relative, three-dimensional long-time translational
  self-diffusion coefficient of membrane water
deciding_quantity_units: "m^2/s"
deciding_quantity_at_the_floor: 8.90e-10
deciding_quantity_at_the_reference: 1.42e-9
how_it_is_extracted: >-
  Unwrap every water oxygen and the PFSA matrix through periodic boundaries,
  subtract the instantaneous PFSA-heavy-atom center-of-mass displacement, and
  calculate the time-origin- and molecule-averaged three-dimensional MSD.
  For each replica, fit MSD(tau) = a + 6 D tau over lag times 1000-4000 ps,
  using origins throughout the 8000 ps production trajectory and no
  extrapolation or finite-size correction. Report the arithmetic mean of the
  five independently packed replica slopes. Water oxygens, rather than
  hydrogens, prevent rotational motion from entering the translational MSD.
regime_check: >-
  Compute alpha(tau) = d ln(MSD)/d ln(tau) from the same trajectory. A result is
  called a long-time self-diffusion coefficient only if the median alpha over
  1000-4000 ps is between 0.90 and 1.10, no 500 ps bin is outside 0.85-1.15,
  the linear MSD fit has R^2 >= 0.98, and D fitted over 1000-2500 ps differs
  from D fitted over 2500-4000 ps by <= 15%; at least four of five replicas
  must pass. All five passed: pooled alpha was 0.97 at lambda 8 and 0.99 at
  lambda 10, with split-window differences of 8% and 6%, respectively.
validation_anchor: >-
  Compare directly with the 1H PFG-NMR water self-diffusion-versus-temperature
  measurement for fully hydrated Na+-form Nafion 117 reported by Saito,
  Hayamizu, and Okada, J. Phys. Chem. B 109, 3112-3119 (2005),
  DOI 10.1021/jp045624w. Match the experimental water uptake to lambda before
  comparing D at 353.15 K. Accept agreement when the simulated value is within
  a factor of 2 of the PFG-NMR value; acid-form conductivity is not an
  acceptable substitute anchor.

# ---- the protocol -------------------------------------------------------------
# At each hydration, independently pack 32 charge-neutral EW-1132 oligomers,
# each containing one SO3- and one Na+, plus 32*lambda TIP4P waters: 256 waters
# at the floor and 320 at the reference. Replicas vary both packing and velocity
# seeds. Use AMBER FF02EP with the Vishnyakov-Neimark PFSA charges and the
# compatible Na+/TIP4P parameters used for Na-Nafion by Blake et al.
#
# Minimize, then compress at 353.15 K by isotropic NPT: 500 bar for 500 ps,
# followed by a linear pressure ramp to 1 bar over 1000 ps. Equilibrate at
# 1 bar with a Parrinello-Rahman barostat, then use each replica's mean final-NPT
# volume for NVT production. Use a 2 fs step, constrained X-H bonds, a
# Nose-Hoover thermostat (1 ps coupling), PME electrostatics (0.12 nm grid,
# 1.2 nm real-space cutoff), a 1.2 nm Lennard-Jones cutoff, three-dimensional
# periodic boundaries, and save coordinates every 1 ps. Accept equilibration
# only when the final 1000 ps density drift is below 0.5%.
temperature_K: 353.15
seed_count: 5
production_ps: 8000
equilibration_ps: 4000
compression_ps: 1500
chain_count: 32
analysis_start_ps: 1000
report_time_ps: 4000

# ---- required on every answer -------------------------------------------------
uncertainty: >-
  The 95% replica-level t interval on the floor coefficient is
  [7.80e-10, 1.00e-9] m^2/s. It comes from the five independently packed boxes
  with independent velocity seeds; time origins and water molecules were not
  counted as independent samples. Independently resampling floor and reference
  replicas gives a 95% bootstrap interval of 0.54-0.73 for the retained
  fraction. This excludes force-field and finite-size systematic uncertainty.
confidence: 78
abstain: no
what_would_change_it: >-
  A 64-oligomer, eight-replica campaign whose lower 95% confidence bound for
  D(lambda=7.5)/D(lambda=10) is at least 0.50 would lower the recommended floor
  to lambda 7.5.
not_covered: >-
  This does not determine the RH needed to realize lambda 8 in an operating
  stack, proton/Grotthuss conductivity, electro-osmotic drag, through-plane
  gradients, electrode confinement, or chemical and mechanical durability.
```
