# D4. A supplied cubic cell DOES fit at cell_mode=0 -- the unestablished case is shape

v2's exclusions are careful about this and, read closely, correct:

    A supplied `crystal_structure` artifact with arbitrary lattice vectors parses and
    builds with no schema change ... but it has only been RUN end to end at
    `cell_mode = 1`. MEASURED at `cell_mode = 0` ... an isotropic +-4 % scan of a
    hexagonal probe cell gave an E(V) curve ase's third-order Birch-Murnaghan fit could
    not follow ... A cell with two independent axes need not have an isotropic-strain
    minimum at all.

The last sentence is the real content, and it is about SHAPE, not about the intake path.
Four of this study's six pairs arrive as supplied artifacts and all four are run at
cell_mode=0, so the claim had to be tested before twelve bands were committed. The
equation-of-state leg is seven single-point energies -- seconds, against twelve minutes for
a band -- so it was run on its own first, for all six pairs on both potentials.

    tools/probe_pair_eos.py -> results/preflight/equation_of_state_all_pairs.json

    pair          potential           a0 (A)    a_exp     err       B0 (GPa)  V0 in window
    Li_in_LiF     UMA-S-1p1 (omat)    4.0651    4.0264    +0.961 %    68.04   yes
    Li_in_LiF     SevenNet-0          4.0862    4.0264    +1.485 %    53.02   yes
    Li_in_Li2O    UMA-S-1p1 (omat)    4.6271    4.6114    +0.340 %    82.59   yes
    Li_in_Li2O    SevenNet-0          4.6577    4.6114    +1.005 %    72.63   yes
    Li_in_LiCl    UMA-S-1p1 (omat)    5.1497    5.1295    +0.393 %    31.63   yes
    Li_in_LiCl    SevenNet-0          5.1374    5.1295    +0.154 %    40.51   yes
    Li_in_Li2S    UMA-S-1p1 (omat)    5.6982    5.7158    -0.307 %    40.74   yes
    Li_in_Li2S    SevenNet-0          5.7201    5.7158    +0.075 %    32.85   yes
    Na_in_NaF     UMA-S-1p1 (omat)    4.7009    4.6342    +1.439 %    45.97   yes
    Na_in_NaF     SevenNet-0          4.6948    4.6342    +1.307 %    47.60   yes
    Na_in_NaCl    UMA-S-1p1 (omat)    5.6920    5.6402    +0.918 %    23.82   yes
    Na_in_NaCl    SevenNet-0          5.6901    5.6402    +0.884 %    24.56   yes

Twelve for twelve: fit converged, V0 inside the scanned volume window, a0 within 1.5 % of
the measured lattice constant. So `lattice_constant_matches_the_measured_one` is live and
passing on the supplied path too, which is the point of running these at cell_mode=0 rather
than at cell_mode=1: mode 1 silences that gate, and a trust tier built on runs that skipped
their one external confrontation would be measuring nothing.

WHAT THIS DOES AND DOES NOT ESTABLISH. It establishes that the supplied intake reaches a
converged equation of state and a rescaled cell at cell_mode=0 for a CUBIC supplied cell.
It says nothing about a cell with two independent axes, which is the engine's own stated
failure and remains unestablished; D2 shows that case is worse than the exclusion admits,
because the guard only catches the variant that raises.

TWO SIDE OBSERVATIONS, both from this table, neither load-bearing:

* The engine's LiF reference numbers reproduce exactly -- 4.0651 / 4.0862 A, 68.04 / 53.02
  GPa -- and the percentage errors are +0.961 % and +1.485 %, confirming the reviewer's
  correction.

  CORRECTED 2026-09-26 (round 4). This bullet used to continue: "The worker docstring still
  says +0.9648 % and +1.4884 %, and on a SevenNet run the reference gate's detail string
  still contains the hardcoded '+1.49 %' next to the '+1.48 %' it computes itself." BOTH
  HALVES ARE NOW FALSE and both are withdrawn. Measured by grep over
  `workers/uma_solid_migration_v2.py`: the strings `0.9648` and `1.4884` do not occur in it
  at all, the docstring reads **+0.9611 %** and **+1.4847 %**, and `1.49 %` does not occur
  either -- the file's only hardcoded percentages for these two quantities are `+0.96 %` and
  `+1.48 %`, which are correct roundings of the values this table measured. The complaint
  this bullet raised was acted on; the bullet was not revisited until round 4.

* SevenNet-0 is NOT uniformly the softer or the worse potential. On LiF its modulus is
  24 % low, which is the engine's headline example; on LiCl it is 28 % HIGHER than UMA's,
  on Li2S 19 % lower, and on NaF and NaCl the two agree within 4 %. The engine's sentence
  "the two potentials are not a good and a bad one" holds up, and in the direction that
  makes the spread worth publishing rather than replacing with a correction.

The measured moduli above are NOT written into the supplied artifacts as
`bulk_modulus_experiment`, so `bulk_modulus_is_the_right_size` abstains on the four new
hosts and their records carry `escalation_required = true`. That is left standing on
purpose: the alternative is quoting a literature modulus from memory to turn a flag green.
