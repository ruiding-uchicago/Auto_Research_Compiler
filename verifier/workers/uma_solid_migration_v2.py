#!/usr/bin/env python3
"""Solid-state ion migration v2: a vacancy hop barrier by CI-NEB on UMA/`omat` or SevenNet.

This is `uma_solid_migration` with four changes and nothing else. It is a SEPARATE FILE on
purpose, so the diff against `workers/uma_solid_migration.py` can be read before anything
is merged, and so that no record already on disk changes meaning.

WHAT CHANGED FROM v1
--------------------
(a) The potential is now a parameter. `potential_code` selects UMA-S-1p1 `omat` or
    SevenNet-0, and `run_check_potential` runs the WHOLE recipe a second time on the other
    one. When it does, the published uncertainty is the spread between the two barriers, a
    `model_discrepancy_interval`, and `ester_elimination_barrier` is this lane's worked
    precedent for exactly that: its saddle-force ladder is worth under 0.03 eV while three
    functionals at converged basis spread 0.394 eV, so the method spread is what is
    published and the ladder is published beside it as the diagnostic saying the numerics
    are not the problem. The same asymmetry is expected here and for the same reason -- see
    the reference numbers below, where the two potentials differ from the MEASURED lattice
    constant by 0.96 % and 1.48 % and from each other by 0.52 %, while the isotropic
    supercell ladder that v1 published moved the barrier by 0.042 eV out of ~0.7.

(b) `cell_mode`. v1 ALWAYS multiplied the cell -- prototype or supplied -- by
    `relaxed_scale` from a 7-point Birch-Murnaghan fit on the potential in use.
    `cell_mode = 1` (supplied_fixed) uses the supplied cell verbatim. No schema change was
    needed for the intake: `base_cell()` already builds from `crystal["lattice_vectors_A"]`
    with arbitrary vectors, so a non-cubic hexagonal cell parses and builds.

    WHAT THAT CLAIM DOES NOT COVER, measured by independent reviewers over two rounds and
    corrected here. A supplied cell was originally only ever RUN at `cell_mode = 1`. At
    `cell_mode = 0` -- the default mode, and the mode that keeps the reference gate -- the
    equation of state is the first thing a supplied cell meets and it has FOUR outcomes,
    all four now measured and all four now NAMED in the record:

      1. the fit RAISES. A supplied hexagonal Li2F2 probe cell gave `RuntimeError: Optimal
         parameters not found: maxfev = 1000`. Unguarded, that came back as an EMPTY gate
         list with the raw scipy string as the reason.
      2. the fit CONVERGES to something no cell can be built from. A supplied rocksalt LiF
         cell at a = 4.60 A -- 13 % above this potential's equilibrium, a perfectly legal
         artifact that passes the structure-sanity gate -- converges to a NEGATIVE V0. The
         cube root of a negative volume ratio is complex, and `float()` on it raises
         `TypeError: float() argument must be a string or a real number, not 'complex'`.
         THE ROUND-1 FIX DID NOT COVER THIS: it wrapped the `birch_murnaghan_fit()` call and
         not the `relaxed_scale`/`a0` lines derived from its result, so this input still
         produced gates=[], observable=None and that interpreter string as its verdict
         reason after the "fix", while this docstring claimed the case was closed. That
         claim was false and the sentence that made it has been deleted.
      3. the fit CONVERGES to a minimum outside the scanned window. Supplied rocksalt LiF
         at a = 4.30 A fits V0 = 67.211 A^3 against a scanned window of [70.343, 89.435]
         A^3 and rescales the cell by -5.45 % linear to a volume no energy in the record
         was ever computed at. That run PRODUCED A BARRIER, 0.6735 eV, verdict `supported`,
         and nothing in the record named the extrapolation.
      4. the fit CONVERGES TO A MAXIMUM of E(V). ase's third-order Birch-Murnaghan will
         return a POSITIVE V0 INSIDE the scanned window together with a NEGATIVE B0, which
         says the stationary point it found is the top of a hill and not an equilibrium
         volume. Found and closed in ROUND 3, and it was the worst of the four because
         nothing failed. MEASURED by reflecting the reference case's own seven LiF energies
         about their mean -- which is what an isotropic scan of a cell whose SHAPE is wrong
         looks like -- and injecting them on a scratch copy of this file: V0 = 67.1758490
         A^3 inside [57.7517, 73.4262], relaxed_scale = 1.0096111, a0 = 4.0650983 A,
         B0 = -68.0385 GPa, i.e. -197.5 % against the measured 69.8 GPa. Every assertion the
         round-2 guard makes passed, and so did outcome 3's window gate, because a maximum's
         stationary point IS inside the window. Run end to end on the round-2 code that
         shipped before this fix, that input published barrier = 0.67462158203125 eV -- the
         reference barrier, bit for bit, because reflecting about the mean leaves the
         stationary point where it was -- with verdict `supported`, 38 gates, ZERO failed
         and four warnings. It was not entirely unremarked: `bulk_modulus_is_the
         _right_size` returned `warning` at -197.5 % and the shared physlite Tier -1 screen
         raised `physlite:bound:bulk_modulus` ("mechanical stability requires a positive
         bulk modulus") as a second `warning`. But a warning does not move a verdict, this
         engine already escalates on every record through a different permanent warning, and
         the barrier shipped `supported`. The same input on the code in this file now ends
         `inconclusive` with `the_equation_of_state_fitted` FAILED and no barrier, in
         seconds rather than minutes because the run stops at the fit and never walks a
         band. NO WALL TIME IS QUOTED, for the reason given under WHAT WAS NOT RUN below:
         three separate measurements of this one injection have come in at three different
         numbers on three different machine loads and none of them is a property of the
         code. What DOES reproduce, and was re-run in round 4 on a scratch copy of this
         file, is everything that is: the failing gate's own detail, "V0 =
         67.1758490125098 A^3 with B0 = -68.0384512958742 GPa", and the gate counts -- 26
         gates, 24 passed, `the_equation_of_state_fitted` the SINGLE failure, 1
         not_applicable, no barrier, `contract.verify()` True.

    Outcomes 1, 2 and 4 all emit `the_equation_of_state_fitted` as a FAILED numerical gate
    beside the envelope gates that did pass (verdict `inconclusive`, gates intact, no raw
    interpreter string), because the guard now spans the fit AND every quantity derived from
    it and rejects by hand a non-positive or non-finite V0, relaxed_scale or a0 AND a
    non-positive or non-finite B0.

    WHAT THAT B0 CONDITION STILL DOES NOT CATCH, BECAUSE IT IS A SIGN TEST AND NOT A
    MAGNITUDE FLOOR. A DEGENERATE fit with a tiny POSITIVE modulus passes it and publishes.
    MEASURED THIS ROUND by re-running the study's own
    studies/migration_barrier_potential_agreement/tools/probe_eos_guard.py against ase
    3.27.0: the "flat+noise" curve -- an E(V) with no real curvature plus numerical noise --
    fits to V0 = 65.25446272001646 A^3, which is POSITIVE and INSIDE the reference case's
    scanned window [57.7517, 73.4262] A^3, with relaxed_scale = 0.98967 and
    B0 = +1.33457e-06 eV/A^3 = +2.14e-04 GPa (about 0.0002 GPa). Every assertion this guard
    makes passes on it, `the_fitted_volume_minimum_is_inside_the_scanned_window` passes on
    it, and `bulk_modulus_is_the_right_size` -- declared never to fail a run -- only warns.
    So a cell rescaled onto a stationary point that is numerical noise still gets a band
    walked on it and still publishes a barrier. What this needs is a FLOOR on |B0|, or on
    the curvature's signal-to-noise, BESIDE the sign test. It is deliberately NOT added
    here: round 4 is a text round forbidden to move a bar, and choosing that floor is a
    physics decision that belongs in a round allowed to mutate it. Named at its measured
    size instead. No record in this repository stands on it -- all six published pairs and
    the control carry a positive V0 inside the scanned window and a modulus between 23.8 and
    82.6 GPa.

    Outcome 3
    gets its own graded gate, `the_fitted_volume_minimum_is_inside_the_scanned_window`, also
    numerical, which passes on both prototype paths (LiF V0 = 67.176 in [57.752, 73.426];
    Li2O V0 = 99.064 in [86.759, 110.306]) and fails on the a = 4.30 A cell -- and outcome 4
    is why that gate is not sufficient on its own. So: a supplied
    structure at `cell_mode = 0` CAN produce a barrier -- the earlier blanket claim that it
    was "not established to produce one" was wrong in the other direction -- and on the one
    extrapolating cell anyone has run it no longer produces one SILENTLY. Re-measured in
    round 3 against the code in this file: the a = 4.30 A cell comes back `inconclusive`
    with `the_fitted_volume_minimum_is_inside_the_scanned_window` as the SOLE failed
    gate, V0 = 67.21103128847001 against a scanned [70.3427, 89.4346] A^3, relaxed_scale
    0.94554, and the barrier 0.6734848022460938 eV still in the record for a human to look
    at. That is one input, not a guarantee over all of them: the claim is that this cell is
    named, not that no extrapolation can slip past. What supplied_fixed costs is
    one thing and it is named: the equation of state does not run, so there is no computed
    a0, so
    `lattice_constant_matches_the_measured_one` -- the only external check in this engine
    that does not rest on somebody else's calculation -- cannot be evaluated. In that mode
    the gate is emitted under a distinct name,
    `lattice_constant_was_not_refined_because_the_cell_was_supplied_fixed`, with status
    `not_applicable` and kind `physical`, which sets `escalation_required` on every run
    until that name is added to `contract.INAPPLICABLE_BY_DESIGN`. contract.py is NOT
    edited here; the edit is written down in the registry fragment's `SHARED_FILE_EDITS`
    for a human to apply, together with why the name is distinct rather than the original.

(c) The supercell is anisotropic. v1 had one scalar `supercell_size` (hard max 3) and did
    `* (supercell, supercell, supercell)`. The Param tuple schema is scalar-only, so this
    is THREE parameters -- `supercell_a`, `supercell_b`, `supercell_c` -- and not a triple,
    plus `supercell_atom_ceiling` because the cost is now a product of three knobs and
    4x4x4 of a rocksalt conventional cell is 512 atoms -- 511 once the vacancy is made,
    which is the number the band is run on -- where v1's ceiling was 215.

    A thin axis stresses the in-cell-hop filter, and MEASURED on LiF at a0 = 4.0651 A it
    defeats it. That filter admits a neighbour only when its direct separation equals its
    minimum-image separation, which is what stops a band being interpolated the long way
    through the cell. At (2,2,1) the filter still finds 8 eligible neighbours and picks a
    2.8745 A hop -- because at exactly half a lattice translation the direct and
    minimum-image distances are EQUAL, so the test |raw - mic| < 1e-6 passes on a hop whose
    forward and backward images are the same length. The band then has two equally valid
    interpolation directions and the migrating ion can be dragged into its own image. v2
    therefore adds `the_hop_is_not_degenerate_with_its_own_periodic_image`, which compares
    twice the hop distance against the shortest non-zero lattice translation of the
    supercell. Measured: (2,2,2), (2,2,3) and (3,3,3) pass with translations 8.13, 8.13 and
    12.20 A against 2*hop = 5.749 A; (2,2,1), (3,3,1) and (1,1,1) fail with 4.0651 A. That
    is the gate, and the in-cell filter alone would have published all three.

(d) `split_double_hump`. v1 already DETECTED a two-humped band -- `rises`, `falls` and
    `single_hump` are computed and gated as a numerical gate -- and refused it. Only the
    split is new: relax the intermediate at the band's interior minimum, run two CI-NEBs,
    and report the effective barrier of the two-step sequence.

THE CONTRACT QUESTION THE SPLIT RAISES, ANSWERED
------------------------------------------------
With two barriers there is still EXACTLY ONE primary observable. It is

    E_eff = max(E_saddle_1, E_saddle_2) - min(E_initial, E_intermediate)

and it is primary because it is the only one of the candidates that is a property of the
PROCESS rather than of whichever half happened to be taller. v1's own exclusions warn that
a two-humped band's reported number "would be the larger of two different barriers"; that
warning is about `max(band) - band[0]`, which measures the taller saddle from whichever
endpoint the band was walked from, and which therefore changes if you walk it backwards.
E_eff does not: it is the energy span of the sequence, measured from the deepest basin the
process actually visits, and it is the barrier that appears in the Arrhenius rate for net
site-to-site transport when the intermediate is quasi-equilibrated (the energy-span
formulation, Kozuch & Shaik). Two consequences worth stating rather than discovering:

  - when the intermediate is DEEPER than the initial state, E_eff is measured from the
    intermediate, and is larger than either individual forward barrier. That is correct: a
    trapped intermediate is what limits the rate, and reporting the smaller forward
    barrier would claim a hop rate the lattice does not deliver.
  - E_eff is NOT the barrier of a single elementary step, so it is not the quantity a
    transition-state-theory prefactor for one hop belongs with. The conductivity secondary
    carries a single declared attempt frequency and that approximation gets worse, not
    better, under the split. The secondary already carried a four-decade vacancy-fraction
    warning; in split mode it carries this one too.

The two individual barriers, both saddle energies, the intermediate energy and both bands
are published as secondaries and diagnostics. They are not the observable.

THE UNCERTAINTY, REWRITTEN BECAUSE THERE IS NO LONGER ONE LADDER KNOB
--------------------------------------------------------------------
v1 published `not_established` with the basis "Run supercell_size 2 and 3 and take the
difference: on LiF that is 0.042 eV and it converges monotonically downward". That sentence
does not survive change (c). With three independent axes there is no single ladder knob,
and the three axes do not measure the same error:

  - a and b at fixed c bound the defect-image interaction in the plane the hop lies in,
    which is where the elastic and electrostatic image fields are largest;
  - c at fixed a and b bounds it along an axis the hop does not lie in. On a cubic cation
    sublattice that is the smaller contribution; on a layered structure, which is the whole
    reason (b) and (c) exist, it can be the larger one, and the same 2->3 step means a
    different physical separation along c than along a.

So the honest instruction is: hold two axes and step the third, three times --
(2,2,2)->(3,2,2), (2,2,2)->(2,3,2), (2,2,2)->(2,2,3) -- and publish the LARGEST of the
three differences, not their sum and not any one of them. That is four runs, not two.
v1's 0.042 eV is the ISOTROPIC (2,2,2)->(3,3,3) difference and it is not a substitute for
any single axis: the per-axis decomposition HAS NOT BEEN MEASURED and this docstring does
not pretend otherwise.

The cheaper and probably dominant interval is the one v2 can measure in a single request:
set `run_check_potential = 1` and the published interval becomes the UMA-vs-SevenNet
spread, a `model_discrepancy_interval`. Both remain available and they answer different
questions -- the axis ladder is discretization error, the potential spread is model error.
When neither is available the observable carries `not_established` with the text above,
which is an honest answer where a made-up half-width is not.

THE REFERENCE GATE AND THE NUMBER MEASURED AGAINST IT
-----------------------------------------------------
`lattice_constant_matches_the_measured_one` confronts the potential's Birch-Murnaghan a0
against the MEASURED room-temperature cubic lattice parameter of LiF, 4.0264 A (Wyckoff
1998). Measured on this machine with this file's own 7-point +-4 % scan:

    UMA-S-1p1 `omat`   a0 = 4.065098 A   (+0.9611 %)  B0 = 68.04 GPa  (-2.52 % vs 69.8)
    SevenNet-0         a0 = 4.086179 A   (+1.4847 %)  B0 = 53.02 GPa  (-24.05 % vs 69.8)
    two-potential spread               0.021081 A    (0.52 %)

a0 is quoted to seven significant figures and not more, because that is as far as it
reproduces between runs -- see WHAT WAS NOT RUN below for the measured digits.

Both lattice constants pass the 3 % window, and so do both bulk moduli -- SevenNet-0's by
one percentage point. So the check tier is inside every window this engine draws and is
still the potential with visibly worse elasticity. A modulus is not on the path from a
barrier to a ranking and it never fails a run; the point of quoting it is that the two
potentials are not a good one and a bad one.
THE SECOND REFERENCE GATE, RESTORED IN ROUND 3 AFTER THIS DOCSTRING SPENT TWO ROUNDS
LYING ABOUT IT. This paragraph used to say "the second reference gate,
`the_barrier_is_near_the_published_range`, is unchanged and abstains when the material
carries no published barrier". It was not unchanged: v2 never emitted it at all. There was
no emission site anywhere in this file, `_reference_gates` returned three gates and none was
it, and `reference_barrier` was read out of MATERIALS and copied off supplied artifacts into
`spec` and then read by nothing. MEASURED before the fix, not read: the clean LiF reference
record carried 37 gates and that name was not among them, although LiF carries a tabulated
0.63-0.73 eV range in this file's own MATERIALS table. So the engine's only confrontation of
THE OBSERVABLE against anything outside itself was gone, and a lattice-constant check on a
different quantity was standing in for it while this text said otherwise. Independently
found by studies/migration_barrier_potential_agreement/FINDINGS/D3.

It is now ported back from v1, kind `physical`, abstaining `not_applicable` when the
material carries no published range -- and with one deliberate difference from v1, which had
only one tier: it grades EVERY barrier the run measured, so at `run_check_potential = 1`
both potentials are in the condition. A straight port would have graded UMA and never looked
at SevenNet, which is the leg that actually leaves the tabulated range. WHAT IT IS WORTH,
MEASURED THIS ROUND: the window is the tabulated range widened by 0.15 eV a side, v1's
number and v1's reason, so on LiF it is [0.4800, 0.8800] eV -- 0.40 eV wide against a
0.67 eV barrier. UMA-S-1p1's 0.674622 eV passes. SevenNet-0's 0.535980 eV is 0.0940 eV
BELOW the tabulated 0.63 eV edge and still 0.0560 eV inside the widened one, so it passes
too. On Li2O both potentials sit below the tabulated 0.30 eV edge, at 0.235489 and
0.212311 eV, and both pass. Restoring the gate therefore flipped NO verdict in the study
that found it missing: at this width it catches a wrong lattice, a wrong hop or a wrong
sublattice, not a bad potential, and a pass is not an accuracy claim. The window was not
narrowed to make the known SevenNet excursion fail, because a bar chosen after seeing the
number it judges is not a check; the tabulated range and every measured barrier are printed
in the gate's own detail so the tighter comparison can be made by hand.

WHAT IS STILL NOT CONFRONTED, and no gate covers it: the CHECK tier's lattice constant and
bulk modulus. `_reference_gates` receives the PRIMARY tier for those two, so at
`run_check_potential = 1` the second potential's a0 and B0 are published as secondaries and
diagnostics and nothing grades them. The barrier gate is the single exception. The size of
the gap is the check tier's own equation-of-state error -- on LiF +1.48 % in a0 against
UMA's +0.96 %, and -24.05 % in B0 against UMA's -2.52 % -- and a check tier whose cell was
far wronger than that would still supply half the published interval with nothing failing.

WHAT WAS NOT RUN, AND THE ONE HOLE NO GATE COVERS
-------------------------------------------------
A CONVERGED CI-NEB HAS NOW BEEN RUN MANY TIMES, which the first two revisions of this
docstring denied. THESE NUMBERS WERE RE-RUN IN ROUND 3 against the code in this file, because
the ones that stood here before did not reproduce. The reference case -- LiF prototype,
cell_mode=0, potential_code=0, (2,2,2), run_check_potential=0, split_double_hump=0 --
has been run repeatedly across three review rounds, and the measured wall time for it has
varied by nearly a FACTOR OF TWO on identical arithmetic, depending on nothing but how many
of these were running side by side on the machine. NO WALL TIME IS QUOTED HERE ANY MORE, on
purpose: every specific figure that has stood in this slot -- "215 s" first, then a measured
band -- was overtaken by the next re-run on a differently loaded machine, and a number that
does not reproduce does not belong in a docstring. Wall time here is a machine statement, not
a code statement: read `duration_seconds` on the record in front of you, and for this exact
request read it off
studies/migration_barrier_potential_agreement/results/single_potential_control/
Li_in_LiF_run_check_0.json. What IS a code statement: it is a serial CPU job at roughly one
core, the earlier "of order an hour" estimate was wrong for this cell size,
`run_check_potential = 1` roughly doubles the work and `split_double_hump = 1` triples it.
EVERY ONE OF THOSE RUNS GIVES, IDENTICALLY, barrier =
0.67462158203125 eV, band residual 0.03504714785283428 eV/A in 27 FIRE steps against a 0.05
target, endpoints at 0.02948 eV/A in 9 steps each, hop 2.874458593627236 A, a0 = 4.065098 A,
B0 = 68.038 GPa, verdict `supported`, 38 gates of which 36 passed, 0 failed, 1 warning
(the permanent vacancy-fraction one) and 1 not_applicable (the physlite screen, which is in
`contract.INAPPLICABLE_BY_DESIGN`), and `contract.verify()` True on the record. The claim
that stood here -- "18 gates of which 17 are evaluated and all 17 pass" -- was wrong by 20
gates when it was shipped. A supplied rocksalt LiF cell at a = 4.30 A gives 0.6735 eV,
27 FIRE steps, residual 0.0350 eV/A -- also converged, and that run is the one that fails
`the_fitted_volume_minimum_is_inside_the_scanned_window`.

WHAT REPRODUCES BITWISE AND WHAT DOES NOT, MEASURED, because an earlier revision of this
paragraph said "reproduced to all printed digits" and that is not true of every quantity.
These are bitwise identical on every run of this request that has ever been recorded:
barrier 0.67462158203125 eV, hop 2.874458593627236 A, 27 FIRE steps, band residual
0.03504714785283428 eV/A, relaxed_scale 1.009611148317984. The equation-of-state secondaries
are not. TWO distinct values are on record on this machine, and both are in this repository
so the claim can be checked without rerunning anything:

    EVERY lane run of it on record            a0 = 4.065098327587531 A
                                              B0 = 68.03845629287036 GPa
    the study's stand-alone 7-point EOS probe  a0 = 4.065098195612939 A
                                              B0 = 68.03817375627774 GPa
    (studies/migration_barrier_potential_agreement/results/preflight/
     equation_of_state_all_pairs.json, row 0)

The split is between the lane runs and the stand-alone probe, not between one run and
another: the first column held on every run of this request through `src/lane.py` that has
been recorded in rounds 2 and 3, and the second column is a separate process doing the same
seven energies. Do not take this paragraph for it -- read `a0` and `bulk_modulus_gpa` out of
`diagnostics.primary_tier` in
studies/migration_barrier_potential_agreement/results/single_potential_control/
Li_in_LiF_run_check_0.json and compare the two columns yourself.

Same code, same seven volumes, different process: a0 agrees to SEVEN significant figures and
B0 to FIVE, a disagreement in the 6th figure of the modulus. That is CPU nondeterminism in
the potential's own summation order rather than a defect, but it is why a0 is quoted as
4.065098 A above and not as 4.0650982 A, and why comparing an a0 or a B0 between two runs
needs a tolerance. The barrier does not need one.

What is STILL unmeasured here is the supercell ladder and the split's success path. The
two-potential barrier spread is no longer unmeasured and the sentence that said so was
stale: studies/migration_barrier_potential_agreement measured it on six
migrating-species/host pairs, with half-widths from 0.00326 eV (Na in NaCl) to 0.0693 eV
(Li in LiF) -- the widest being this engine's own reference case.

One thing a reader must not misread: `escalation_required` is True on every record of this
engine anyone has produced -- the clean reference case, all six pairs and the control record
of studies/migration_barrier_potential_agreement, and every refusal and mutation record run
in three review rounds -- and on a healthy run that is by construction, not a symptom.
`the_conductivity_is_dominated_by_an_assumed_vacancy_fraction` is a permanent `warning` gate
-- the vacancy fraction is a deposition parameter, not a property -- and
`contract.build_result` escalates on any warning. PROVEN BY MUTATION rather than argued, in
round 2 and not re-run here because round 3 touched neither that gate nor that code path:
flip that one gate to `passed`, or delete it, and the reference record comes back
escalation_required False with the verdict unchanged. It is stated as "every record produced
so far" and not as "cannot be False", because the honest form of the claim is the one that
was measured. So escalation on a record of this engine says nothing at all; read the gate
list.

What else HAS been executed, by the builder and then independently: both potentials
construct and return energies and a converged equation of state on LiF (the numbers above;
a refit of the reference run's own stored volumes and energies through ase's
`EquationOfState` reproduces V0 = 67.17584910444627 A^3 and B0 = 68.03845629287036 GPa
exactly, which tests the arithmetic and not the potential -- the potential's own run-to-run
spread is the 7-and-5-significant-figure statement above); every new parameter parses; and
five gates were driven to a real failure
through `contract.decide_verdict` -- four envelope gates giving `out_of_scope` and
`the_hop_is_not_degenerate_with_its_own_periodic_image` giving `inconclusive`. Bands with
the optimiser truncated to zero steps have been run to exercise the split's code path.
Three further gates were driven to a real failure when this revision was made:
`the_equation_of_state_fitted`, both on a supplied hexagonal cell at cell_mode=0 where the
fit RAISES and on a supplied rocksalt LiF cell at a = 4.60 A where the fit converges to a
negative V0 -- the second of those is the case the round-1 guard missed, and both records now
carry the envelope gates plus the failed named gate instead of the zero gates and raw
interpreter string they carried before -- and a THIRD time in round 3 on the reflected-E(V)
injection described under change (b), where the fit converges at a MAXIMUM: 26 gates,
`the_equation_of_state_fitted` the single failure, verdict `inconclusive`,
`contract.verify()` True, against `supported` and zero failed gates on the round-2 code --
re-run in round 4 and reproduced, see change (b) for the measured figures;
`the_fitted_volume_minimum_is_inside_the_scanned_window`, on the supplied a = 4.30 A cell,
whose fitted minimum sits below the scanned window; and
`the_relaxed_intermediate_did_not_collapse_into_an_endpoint`, on the forced-collapse probe,
where the relaxed intermediate sat 0.695 A from its target against a 0.719 A floor. Healing
only the truncation-caused failures in that record and leaving the collapse gate as measured
moves the verdict from `supported` to `inconclusive`, so the gate decides a run on its own.

EXCLUSION -- THE SPLIT'S SUCCESS PATH HAS NEVER EXECUTED. Named plainly, because the honest
hole is worth more than a gate that pretends to cover it: the quantity is the split
observable `E_eff = max(E_saddle_1, E_saddle_2) - min(E_initial, E_intermediate)`, together
with the two extra CI-NEB legs it is built from and the three gates that grade them --
`the_intermediate_is_below_both_flanking_saddles`, `both_split_legs_are_single_humped` and
`both_split_legs_converged`. Not one of those four code paths has ever run on a band that
did NOT collapse: the only two-humped bands anyone has produced here collapsed at the
relaxed intermediate, which returns before the legs are built. What a plausible error in
that arithmetic is worth in the observable is the depth of the intermediate basin: if the
intermediate sits 0.3 eV below the initial state, `E_eff` is 0.3 eV larger than v1's
`max(band) - E_initial`, and at 298 K this engine's own secondary puts 0.3 eV at 5.1 decades
of conductivity -- 16.903498861044426 decades per eV, which is what the secondary
`decades_of_conductivity_per_eV_of_barrier` carries on every record and what
1/(8.617333262e-5 * 298.15 * ln 10) evaluates to. So a sign error or a wrong basin in that
one line is worth five decades in the transport number.

WITHDRAWN IN ROUND 4, AND THE WITHDRAWAL IS THE POINT. The sentence that stood here said
"and NO GATE CONSTRAINS IT, because every gate that would is downstream of the same
unexecuted branch". That is FALSE and is withdrawn. Round 3 restored
`the_barrier_is_near_the_published_range`, which is NOT downstream of the split branch: it
grades whatever barrier the run published, and in split mode that number IS `E_eff`.
MEASURED THIS ROUND by calling `_barrier_reference_gate` directly with LiF's own MATERIALS
entry (tabulated 0.63-0.73 eV, widened window [0.4800, 0.8800] eV): E_eff = 0.8746 eV ->
`passed`, 0.88 eV -> `passed`, 0.88001 eV -> `failed`, 0.95 eV -> `failed`, 0.9746 eV ->
`failed`. The three split gates named above ARE downstream of the branch and do not run;
that one is not and does. So the hole is narrower than the withdrawn sentence claimed, and
what is genuinely unconstrained is the split legs' own numerics -- the two extra bands, the
relaxed intermediate energy, and those three gates.

AND THE RESTORED GATE OPENS A HOLE OF ITS OWN IN SPLIT MODE, NAMED RATHER THAN CLOSED. At
`split_double_hump = 1` the quantity reaching that gate is `E_eff`, a TWO-STEP ENERGY SPAN,
while every `reference_barrier` entry in this file's MATERIALS table -- and every one anyone
would plausibly supply on an artifact -- is an ELEMENTARY-HOP barrier. The gate's kind is
`physical`, so a failure reads `contradicted`, an assertion about the lattice, and not
`inconclusive`. This docstring says a few paragraphs above that a DEEPER intermediate makes
`E_eff` legitimately LARGER than either individual forward barrier, and it uses 0.3 eV as
its worked example. Put those two together on this engine's own reference material:
0.674622 + 0.3 = 0.9746 eV, which is one of the `failed` rows measured just above. So a
physically CORRECT split run on LiF whose intermediate sits more than 0.205378 eV below the
initial state is reported as CONTRADICTING the literature, judged against a window built
from single-hop numbers. The crossing is measured and not estimated: E_eff = 0.88 eV passes
and 0.88001 eV fails. WHAT THE GATE THEREFORE DOES CONFRONT in split mode is only that the
span has not left a single-hop window, which still catches a wrong lattice, a wrong hop or a
wrong sublattice. WHAT IT DOES NOT CONFRONT is whether the span itself is right, and it
cannot: no tabulated span exists to confront it with. The gate's own detail now says this
inside the record -- MEASURED before the round-4 edit, that detail contained none of the
substrings "split", "E_eff", "energy span" or "two-step". Nothing in this repository is
exposed to it, because `split_double_hump = 0` on every record here and the split's success
path has never run; the exposure is on the advertised path, at `split_double_hump = 1` on
either prototype. It is named and not fixed because both ways of fixing it -- excluding the
gate when `barrier_definition` is the energy span, or widening its window in split mode --
change what a gate does or what a bar is, and round 4 may do neither.

Do not rank on a `split_double_hump = 1` record until one genuinely two-humped,
non-collapsing band has been run; `barrier_definition` in the diagnostics names which
formula produced the published number on every run, so such a record is identifiable.

A SECOND HOLE, SMALLER, NAMED HERE BECAUSE NO GATE CLOSES IT EITHER. When
`run_check_potential = 1` and the CHECK tier's equation of state is the thing that fails --
it raises, or it converges to an unusable V0 -- the check tier returns without a barrier and
NO GATE FAILS. `the_two_potentials_agree_on_the_barrier` is emitted `not_applicable` with
the check tier's own note in its detail, the uncertainty falls back to `not_established`,
and the verdict can still read `supported` on the primary potential alone. The record does
carry `escalation_required = True` for that abstention, and the reason is in the gate detail,
so it is not silent -- but the quantity that went missing is the entire published interval,
and what a plausible error in the check tier is worth is therefore the whole
model_discrepancy_interval -- and THAT IS NOW A MEASURED NUMBER, where an earlier revision
of this paragraph said it "has never been measured at all".
studies/migration_barrier_potential_agreement ran `run_check_potential = 1` on six
migrating-species/host pairs, and the UMA-minus-SevenNet barrier spread came out between
0.0065 eV (Na in NaCl) and 0.1386 eV (Li in LiF, this engine's own reference case). So a
check tier that dies silently costs between 0.0065 and 0.1386 eV of published interval on
the six pairs anyone has run, i.e. up to 2.3 decades of conductivity on this engine's own
16.9 decades per eV, and the LiF equation-of-state spread (0.0211 A of lattice constant,
15.0 GPa of modulus) is the diagnostic beside it rather than the magnitude itself. NO GATE
CONSTRAINS THE CHECK TIER'S OWN NUMERICAL HEALTH. Read the abstention, not the verdict, on
any `run_check_potential = 1` record.

A THIRD HOLE, NAMED IN ROUND 4 AFTER THREE ROUNDS OF GOING UNNAMED: TWO BARS ARE BUILT OUT
OF A RUN OUTPUT RATHER THAN AN INDEPENDENT QUANTITY.
`the_migrating_ion_landed_where_it_was_aimed` compares `landing_error` against
LANDING_TOLERANCE * max(out['travelled'], 1e-9), and
`the_relaxed_intermediate_did_not_collapse_into_an_endpoint` compares the relaxed
intermediate's separation from each endpoint against
INTERMEDIATE_SEPARATION_TOLERANCE * max(out['travelled'], 1e-9). Both tolerances are 0.25.
`travelled` is measured on the band the run produced, so both bars can move when the run
moves; the INTENDED hop distance, `primary['hop_distance']`, is fixed by the lattice before
any band is walked and is the invariant reference these two should have been built on.
MEASURED, which is why this is named rather than called a live defect: on the reference case
travelled == hop_distance == 2.874458593627236 A to the last bit, so on every record in this
repository the two bars are numerically identical to the invariant ones and no published
number depends on the difference. The geometry also keeps it a cone rather than a bar that
simply grows with the error, because `travelled` is the start-to-target separation and not
the error itself. It is not fixed in round 4 because moving a bar onto a different quantity
is a bar change and this round may not make one; it is the first thing a round that may
touch bars should do.

The collapse path itself IS exercised, and after this revision it is graded:
`the_relaxed_intermediate_did_not_collapse_into_an_endpoint` used to be emitted with `ok`
hardcoded True inside the branch the collapse case has already returned from -- it could
not fail, and on the collapse path it was absent from the record altogether. It is now
emitted on every run that attempted the split, graded on the measured separation, and its
kind is `numerical` rather than `physical`, because a collapsed intermediate means the
second hump was an interpolation artefact and not a refutation of the lattice: the honest
verdict is `inconclusive`, which is what a failed numerical gate gives.

THE LAST LITERAL `True` IS GONE TOO. `the_hop_is_not_degenerate_with_its_own_periodic_image`
was emitted twice: `failed` on the refusal path, and with a hardcoded `True` in the main gate
list, on the argument that the failing case has already returned early and so cannot reach it.
That argument is true today and stops being true the first time somebody reorders the
refusals, and a gate that cannot fail is not a check. The pass-side emission is now graded on
the same measured boolean (`shortest lattice translation >= 2 x hop`, both lengths taken from
the built supercell). MEASURED, on scratch copies, by bypassing BOTH degeneracy refusals --
`run_tier`'s early return and `body`'s -- and running a real band on the degenerate (2,2,1)
LiF cell: the graded file publishes a barrier with that gate FAILED in the main list and
verdict `inconclusive`, and the identical run against the literal `True` publishes the SAME
barrier with that gate PASSED and verdict `supported`. One mutation, one flipped verdict, so
the gate is load-bearing on the pass path too. That pair was run in ROUND 2 and is NOT
re-run here: it needs two bypasses on scratch copies and two full bands, and round 3 changed
nothing on that path. Two gate counts that stood in this paragraph -- "18 gates" for the
graded file and "10 gates" for the refusal path -- HAVE BEEN DELETED rather than reprinted,
because they were measured before this file had 38 gates on its reference case and neither
reproduces; the published barrier has been deleted too, because the builder's bypass gave
0.8236923217773438 eV and the round-2 reviewer's independent bypass of the same two refusals
gave 0.9861869812011719 eV, which means the number depends on how the bypass is built and it
is the verdict FLIP at an identical value within each pair, not the value, that the mutation
establishes. (Bypassing only `run_tier`'s early return is still caught: `body` refuses on the
measured flag and the record comes back with the envelope gates plus that gate failed.)
"""

from __future__ import annotations

import itertools
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np                                                       # noqa: E402

from _wire import (emit, gate, guard_main, not_established, read_params,  # noqa: E402
                   sanitize)

# --------------------------------------------------------------------------- materials
#
# ASE prototypes only. A hand-built cell is how the exploratory work that suggested this
# engine produced a "molecular crystal" with 2.08 A oxygen-oxygen contacts and a lattice
# energy that meant nothing, so this engine refuses to hand-build. Li3N is the obvious
# third candidate and is deliberately absent: it has no ASE prototype, its structure is
# P6/mmm with two inequivalent lithium sites, and its intraplanar and interplanar barriers
# differ by an order of magnitude, so "the barrier" is not even well posed for it without a
# hop enumeration this engine does not do.
MATERIALS = {
    0: {"name": "LiF", "prototype": "rocksalt", "cation": "Li",
        # Wyckoff 1998; the room-temperature cubic lattice parameter. This is the number
        # the reference gate measures against, and the docstring states what was measured.
        "a_experiment": 4.0264,
        # Briscoe & Squire, Phys. Rev. 106 (1957) 1175: polycrystalline LiF.
        "bulk_modulus_experiment": 69.8,
        "reference_barrier": (0.63, 0.73,
                              "DFT vacancy-migration barriers for LiF cluster in the "
                              "0.63-0.73 eV range across functionals and cell sizes"),
        },
    # ANTIfluorite, spelled out rather than asked for by prototype name because ase's
    # `fluorite` does not build it. Asked for "Li2O" that prototype returns Li on the fcc
    # sites AND one tetrahedral set with O on the other, which is neither fluorite nor
    # antifluorite: it puts Li-Li at 1.9968 A, shorter than lithium metal's 3.04 A and
    # equal to its own Li-O distance. Every downstream symptom followed from that one cell
    # -- a "nearest cation neighbour" hop of 1.9968 A, an interpolated band peaking at
    # 161 eV, one endpoint taking 293 optimiser steps and 6223 s to converge and the other
    # never converging at all, and finally a three-hour timeout with no answer. The
    # structure-sanity gate did not catch it because 1.9968 A is 0.92 of the Li-O radius
    # sum, which is a perfectly ordinary contact; what was wrong was the site topology, not
    # the spacing.
    #
    # Real antifluorite Li2O: O on the fcc sublattice, Li on ALL eight tetrahedral sites.
    # Li-Li nearest neighbour is then a/2 = 2.3057 A and the vacancy hop is along <100>.
    1: {"name": "Li2O", "prototype": None, "cation": "Li",
        # Farley et al., J. Appl. Cryst. 24 (1991) 483.
        "a_experiment": 4.6114,
        # Hull et al., J. Phys. C 21 (1988) 6191.
        "bulk_modulus_experiment": 88.0,
        "reference_barrier": (0.30, 0.50,
                              "DFT lithium-vacancy migration in Li2O is reported between "
                              "0.3 and 0.5 eV; the spread is genuine and functional "
                              "dependent"),
        "symbols": ["O"] * 4 + ["Li"] * 8,
        "positions_frac": [
            [0.0, 0.0, 0.0], [0.0, 0.5, 0.5], [0.5, 0.0, 0.5], [0.5, 0.5, 0.0],
            [0.25, 0.25, 0.25], [0.25, 0.25, 0.75], [0.25, 0.75, 0.25],
            [0.75, 0.25, 0.25], [0.25, 0.75, 0.75], [0.75, 0.25, 0.75],
            [0.75, 0.75, 0.25], [0.75, 0.75, 0.75],
        ],
        },
}

# ------------------------------------------------------------------------- potentials
#
# CHANGE (a). v1 hardcoded "uma-s-1p1" at the version string and again at the two
# construction sites. Two machine-learned interatomic potentials, both already installed in
# the `uma` conda environment, both with local checkpoints, neither of which is the exact
# solution of anything. Their spread is model error and is published as such.
POTENTIALS = {
    0: {"name": "UMA-S-1p1 (omat)", "backend": "fairchem", "checkpoint": "uma-s-1p1",
        "task": "omat",
        "note": "the inorganic-materials head of the checkpoint `uma_surface` and "
                "`uma_vibrations` already load on every run and never call"},
    1: {"name": "SevenNet-0", "backend": "sevennet", "checkpoint": "7net-0",
        "task": None,
        "note": "an independent E(3)-equivariant potential trained on Materials Project "
                "relaxation trajectories. Chosen as the check tier because it is "
                "INDEPENDENT of UMA's training set and architecture, not because it is "
                "cheaper or better -- on LiF it has the worse lattice constant (+1.48 % "
                "against +0.96 %) and a 24 % low bulk modulus. Two independent potentials "
                "bracket a barrier; the better one alone does not bound its own error"},
}

# Shannon ionic radii, six-coordinate, in angstrom. Used only by the pre-flight structure
# check: two ions closer than the sum of these are not a crystal, they are a mistake.
IONIC_RADIUS = {"Li": 0.76, "F": 1.33, "O": 1.40}
# How much closer than the radius sum is still allowed. Real ionic crystals sit at roughly
# the sum; 0.7 of it is generous enough to admit any real structure and tight enough to
# catch a cell built with the wrong lattice constant or the wrong prototype.
CONTACT_TOLERANCE = 0.70

# ------------------------------------------------------------------------- numerics
FMAX_EV_PER_ANGSTROM = 0.03
NEB_FMAX_EV_PER_ANGSTROM = 0.05
MAX_OPTIMISER_STEPS = 300
MAX_NEB_STEPS = 200
NEB_SPRING_CONSTANT = 0.1
# Equation-of-state scan: +-4 % in linear strain, seven points. Wide enough to fit a
# curvature, narrow enough that a Birch-Murnaghan third-order form is not being asked to
# extrapolate.
EOS_STRAIN = 0.04
EOS_POINTS = 7
# Two endpoints of a symmetric hop should come back at the same energy. Anything above
# this and the "barrier" carries a driving force and is direction dependent.
ENDPOINT_DEGENERACY_EV = 0.02
# The migrating ion must finish within this of the site it was aimed at, as a fraction of
# the hop distance. A band that slips onto a different path fails here rather than
# publishing a barrier for a hop nobody requested.
LANDING_TOLERANCE = 0.25
# A saddle this shallow is not a hop, it is numerical noise on a flat energy surface.
MINIMUM_BARRIER_EV = 0.01
# How far outside a TABULATED published barrier range `the_barrier_is_near_the_published_
# range` still accepts a computed barrier. Copied unchanged from v1, where the reason is
# that the published numbers are themselves functional and cell-size dependent over about
# that range. It is a literature-spread allowance and NOT derived from anything this engine
# computes: the range it widens comes out of MATERIALS or off the supplied artifact, both
# fixed before any energy is evaluated, so neither edge of the window can move when the
# barrier moves. Read the gate detail for what it costs -- at 0.15 eV a side the window on
# LiF is [0.48, 0.88] eV, which is 0.40 eV wide against a barrier of 0.67 eV, so this gate
# catches a wrong lattice or a wrong hop and not a 20 % error.
BARRIER_REFERENCE_WIDENING_EV = 0.15
# CHANGE (c). How many lattice translations to scan when looking for the shortest non-zero
# one. +-2 is enough for any cell whose own vectors are not wildly skewed, and the
# quantity is only used to ask whether the hop is shorter than half of it.
TRANSLATION_SCAN = 2
# CHANGE (d). A relaxed intermediate must stay at least this fraction of the hop distance
# away from both endpoint positions of the migrating ion, or it collapsed into one of them
# and there was never a two-step process.
INTERMEDIATE_SEPARATION_TOLERANCE = 0.25

# ---------------------------------------------------------------- transport constants
BOLTZMANN_EV_PER_K = 8.617333262e-5
ELEMENTARY_CHARGE_C = 1.602176634e-19
# Vineyard would want full Hessians of the initial and saddle configurations. That is a
# large extra cost for a factor that moves sigma by about one decade, against the four
# decades the vacancy fraction moves it. Declared, not computed, and the exclusions say so.
DEFAULT_ATTEMPT_FREQUENCY_HZ = 1.0e13
# Correlation factor for vacancy diffusion on an fcc cation sublattice (Compaan & Haven).
CORRELATION_FACTOR = 0.78


def backend_version(code: int) -> str:
    """Version string for one potential. CHANGE (a): v1 hardcoded UMA here."""
    spec = POTENTIALS[code]
    if spec["backend"] == "fairchem":
        try:
            import fairchem.core as fc
            return (f"fairchem {getattr(fc, '__version__', 'unknown')} "
                    f"UMA-S-1p1 ({spec['task']}, CPU)")
        except Exception:                                # noqa: BLE001
            return "fairchem UMA-S-1p1 (omat task, CPU; version unavailable)"
    try:
        import sevenn
        return f"sevenn {getattr(sevenn, '__version__', 'unknown')} SevenNet-0 (CPU)"
    except Exception:                                    # noqa: BLE001
        return "SevenNet-0 (CPU; version unavailable)"


def engine_version(primary_code: int, check_code=None) -> str:
    text = backend_version(primary_code)
    if check_code is not None:
        text += f" | check tier {backend_version(check_code)}"
    return text


def calculator_factory(code: int):
    """Return a zero-argument factory making a fresh ASE calculator for this potential.

    A factory rather than one object, because ase refuses a band whose images share one
    calculator and is right to: the images are evaluated independently and a shared
    calculator's result cache would hand one image another's energy.

    For fairchem the heavy object is the predictor and it IS shared across images; only the
    thin ase wrapper is per image, which is what v1 did. For SevenNet there is no such
    split in the public API, so each image reloads the checkpoint from disk -- measured at
    2.3 s per construction on this machine, i.e. about 12 s for a 5-image band, which is
    noise against the band itself but is the reason this is a factory and not a loop over a
    shared handle.
    """
    spec = POTENTIALS[code]
    if spec["backend"] == "fairchem":
        from fairchem.core import FAIRChemCalculator, pretrained_mlip
        predictor = pretrained_mlip.get_predict_unit(spec["checkpoint"], device="cpu")

        def make_fairchem():
            return FAIRChemCalculator(predictor, task_name=spec["task"])
        return make_fairchem

    from sevenn.calculator import SevenNetCalculator

    def make_sevennet():
        return SevenNetCalculator(model=spec["checkpoint"], device="cpu")
    return make_sevennet


def _refuse(gates, note, primary_code=0, check_code=None, diagnostics=None):
    """Emit a record carrying named gates and no observable.

    A refusal is an ordinary successful answer. `ok` stays True and the gate kinds decide
    the verdict: an envelope failure is out_of_scope, a numerical one inconclusive.
    """
    payload = {
        "ok": True,
        "engine_version": engine_version(primary_code, check_code),
        "observable": {"name": "vacancy_migration_barrier_eV", "value": None, "unit": "eV",
                       "uncertainty": not_established(
                           "no barrier was produced, so there is nothing to bound")},
        "gates": gates,
        "diagnostics": {"solver_invoked": False, "refusal": note,
                        "solver": engine_version(primary_code, check_code)},
    }
    if diagnostics:
        payload["diagnostics"].update(diagnostics)
    emit(payload)


def minimum_separation(atoms) -> tuple[float, str, float]:
    """Closest pair in the cell, and the radius sum it should be compared against.

    Runs before the potential is loaded. A structure that fails here would still relax to
    something and would still produce a barrier; that barrier would be meaningless.
    """
    distances = atoms.get_all_distances(mic=True)
    n = len(atoms)
    symbols = atoms.get_chemical_symbols()
    worst, pair = math.inf, ("", "")
    for i in range(n):
        for j in range(i + 1, n):
            if distances[i, j] < worst:
                worst = float(distances[i, j])
                pair = (symbols[i], symbols[j])
    # A missing element used to fall back to a silent 1.0 A, which made this whole check a
    # no-op for exactly the materials it exists to protect -- the new ones. ase carries a
    # covalent radius for every element, and for an ionic solid it is smaller than the
    # ionic radius sum, so using it keeps the check conservative rather than switching it
    # off.
    from ase.data import atomic_numbers, covalent_radii

    def radius(symbol: str) -> float:
        if symbol in IONIC_RADIUS:
            return IONIC_RADIUS[symbol]
        return float(covalent_radii[atomic_numbers[symbol]])

    expected = radius(pair[0]) + radius(pair[1])
    return worst, f"{pair[0]}-{pair[1]}", expected


def shortest_lattice_translation(cell) -> float:
    """Length of the shortest non-zero lattice translation of a cell. CHANGE (c).

    Not min(|a|, |b|, |c|): for a skewed cell a combination can be shorter than every
    edge, and the quantity this is used for -- is the hop shorter than half a translation
    -- is wrong if the shorter combination is missed.
    """
    vectors = np.asarray(cell, dtype=float)
    best = math.inf
    span = range(-TRANSLATION_SCAN, TRANSLATION_SCAN + 1)
    for triple in itertools.product(span, repeat=3):
        if triple == (0, 0, 0):
            continue
        length = float(np.linalg.norm(np.asarray(triple, dtype=float) @ vectors))
        if 1e-9 < length < best:
            best = length
    return best


def birch_murnaghan_fit(volumes, energies):
    """Third-order Birch-Murnaghan; returns (V0, E0, B0 in GPa, fit object)."""
    from ase.eos import EquationOfState
    eos = EquationOfState(list(volumes), list(energies), eos="birchmurnaghan")
    v0, e0, b = eos.fit()
    # ase returns the bulk modulus in eV/A^3.
    return float(v0), float(e0), float(b) * 160.21766208, eos


def band_shape(relative_band):
    """rises, falls, saddle index, single_hump. Unchanged from v1; now also used by (d)."""
    saddle_index = int(np.argmax(relative_band))
    rises = sum(1 for a, b in zip(relative_band, relative_band[1:]) if b > a + 1e-6)
    falls = sum(1 for a, b in zip(relative_band, relative_band[1:]) if b < a - 1e-6)
    single_hump = rises >= 1 and falls >= 1 and (
        all(relative_band[i] <= relative_band[i + 1] + 1e-6 for i in range(saddle_index))
        and all(relative_band[i] >= relative_band[i + 1] - 1e-6
                for i in range(saddle_index, len(relative_band) - 1)))
    return rises, falls, saddle_index, single_hump


def run_tier(code, *, spec, crystal, name, supercell_counts, cell_mode, n_images,
             split_double_hump, atom_ceiling):
    """One whole recipe on one potential: EOS, defective endpoints, band, optional split.

    CHANGE (a) is why this is a function at all. v1's body was one linear recipe against one
    hardcoded predictor; a two-potential spread needs the recipe twice, and a spread between
    two DIFFERENT recipes would not be a model discrepancy, it would be a bug.

    Returns a dict. `ok=False` with a `note` means this tier could not produce a barrier;
    for the primary tier that is a refusal, for the check tier it only means the published
    interval falls back to `not_established`.
    """
    from ase import Atoms
    from ase.build import bulk
    from ase.mep import NEB
    from ase.optimize import LBFGS, FIRE

    out = {"ok": False, "potential": POTENTIALS[code]["name"], "potential_code": code,
           "gates": [], "note": ""}
    make_calc = calculator_factory(code)
    calc = make_calc()

    def base_cell(scale=1.0):
        """The conventional cell at a linear strain, from whichever source we have.

        Both intake paths land here so that everything downstream -- the equation of state,
        the supercell, the vacancy, the band -- is written once and does not care whether
        the structure came from an ase prototype or from a database. CHANGE (b) needed
        nothing here: `lattice_vectors_A` is already an arbitrary 3x3.
        """
        if crystal is not None:
            vectors = [[value * scale for value in row]
                       for row in crystal["lattice_vectors_A"]]
            return Atoms(symbols=list(crystal["symbols"]),
                         scaled_positions=[list(point)
                                           for point in crystal["positions_frac"]],
                         cell=vectors, pbc=True)
        if spec.get("prototype") is None:
            edge = spec["a_experiment"] * scale
            return Atoms(symbols=list(spec["symbols"]),
                         scaled_positions=[list(point)
                                           for point in spec["positions_frac"]],
                         cell=[edge, edge, edge], pbc=True)
        return bulk(name, spec["prototype"], a=spec["a_experiment"] * scale, cubic=True)

    out["base_cell"] = base_cell

    def energy_of(atoms):
        at = atoms.copy()
        at.calc = make_calc()
        return float(at.get_potential_energy())

    def relax(atoms, fmax=FMAX_EV_PER_ANGSTROM):
        at = atoms.copy()
        at.calc = make_calc()
        opt = LBFGS(at, logfile=None)
        opt.run(fmax=fmax, steps=MAX_OPTIMISER_STEPS)
        forces = at.get_forces()
        residual = float(np.sqrt((forces ** 2).sum(axis=1)).max()) if len(at) else 0.0
        return float(at.get_potential_energy()), at, int(opt.get_number_of_steps()), residual

    # ---------------------------------------------------------------- equation of state
    #
    # CHANGE (b). In supplied_fixed mode this whole leg is skipped: the scale is 1.0, there
    # is no fitted a0 and therefore no reference confrontation. That is the ONE thing the
    # mode changes and the gate says so under its own name.
    if cell_mode == 0:
        strains = np.linspace(1.0 - EOS_STRAIN, 1.0 + EOS_STRAIN, EOS_POINTS)
        volumes, energies = [], []
        for s in strains:
            cell = base_cell(s)
            volumes.append(float(cell.get_volume()))
            energies.append(energy_of(cell))
        # PROBLEM 1 (independent review). `eos.fit()` is a scipy curve_fit underneath and
        # it RAISES on a cell whose E(V) curve the third-order Birch-Murnaghan form cannot
        # follow over +-4 %. Reproduced by the reviewer with a supplied hexagonal
        # crystal_structure artifact at cell_mode=0 -- the default mode and the advertised
        # general intake path -- as RuntimeError: 'Optimal parameters not found: Number of
        # calls to function has reached maxfev = 1000'. Unguarded, guard_main turned that
        # into a record with gates=[] and the raw scipy string as the verdict reason: every
        # envelope gate that had already passed was thrown away. Caught here so the tier
        # returns normally and `the_equation_of_state_fitted` is emitted as a FAILED
        # numerical gate beside the envelope gates that did pass.
        #
        # ROUND 2. That first guard covered the CALL and not the failure mode, which is the
        # same defect from the other side: a try/except around a call but not around the
        # quantities derived from its result. MEASURED after the round-1 fix, and this is
        # not hypothetical: a supplied rocksalt LiF cell at a = 4.60 A, cell_mode=0 (the
        # DEFAULT), potential 0 -- ase's fit CONVERGES, to a NEGATIVE V0 (the
        # `invalid value encountered in power` / `Covariance ... could not be estimated`
        # pair from ase.eos), and the cube root of a negative float is a complex number, so
        # the `float()` on the relaxed_scale line raised
        #   TypeError: float() argument must be a string or a real number, not 'complex'
        # from OUTSIDE the guard. guard_main swallowed it and the record came back with
        # gates=[], observable=None and that interpreter string as its verdict_reason --
        # byte for byte the pathology the guard was added to remove, on the advertised
        # intake path. The guard now spans the fit AND everything derived from it, and it
        # rejects by hand the converged-to-nonsense outcomes that do not raise on their own:
        # a non-finite or non-positive V0, and a non-finite or non-positive relaxed_scale
        # or a0. All of them come out as the same named numerical gate.
        #
        # What this guard does NOT do is reject a fit whose minimum lies outside the scanned
        # volume window. That is a converged fit and an arithmetically fine number; it is an
        # EXTRAPOLATION, and it is graded separately and by name --
        # `the_fitted_volume_minimum_is_inside_the_scanned_window` in `_reference_gates` --
        # because conflating "the fit is garbage" with "the fit is a usable extrapolation"
        # would throw away the distinction a reader needs. The window bounds are recorded
        # here for that gate to grade against.
        try:
            v0, e0, bulk_modulus_gpa, _eos = birch_murnaghan_fit(volumes, energies)
            reference_cell = base_cell()
            reference_volume = float(reference_cell.get_volume())
            if not math.isfinite(v0) or v0 <= 0.0:
                raise ValueError(
                    f"the fit converged but returned V0 = {v0!r} A^3, which is not a "
                    f"positive volume, so there is no cell to build from it (ase's "
                    f"third-order Birch-Murnaghan form will do this on an E(V) curve with "
                    f"no minimum inside the scan: the cube root of a negative volume ratio "
                    f"is complex and every quantity downstream of it is meaningless)")
            # ROUND 3. The THIRD way this fit converges to something no cell should be
            # built from, and the one the two earlier guards both let through: a stationary
            # point of E(V) that is a MAXIMUM. ase's third-order Birch-Murnaghan will
            # happily return a positive V0 INSIDE the scanned window together with a
            # NEGATIVE B0, and every assertion above passes on it -- V0 is finite and
            # positive, relaxed_scale and a0 are finite and positive, and
            # `the_fitted_volume_minimum_is_inside_the_scanned_window` passes too, because
            # the minimum IS inside the window; it is just not a minimum. MEASURED on this
            # file's own reference case: reflect the 7 measured LiF energies about their
            # mean -- which is what an isotropic scan of a cell whose SHAPE is wrong looks
            # like, the curve having its stationary point the other way up -- and ase
            # returns V0 = 67.1758490 A^3 inside [57.7517, 73.4262], relaxed_scale =
            # 1.0096111 and B0 = -68.0385 GPa. Before this line that run relaxed its
            # endpoints, walked a band on a cell sitting at a maximum of E under uniform
            # dilation, and published a barrier with verdict `supported` and NO failed gate:
            # the only gate that sees B0, `bulk_modulus_is_the_right_size`, is declared
            # never to fail and returned `warning` at -197.5 %, and a warning does not move
            # the verdict.
            #
            # WHY IT IS HERE AND NOT IN THAT GATE. A 30 % modulus error is a diagnostic
            # about a potential's elasticity; a NEGATIVE modulus is a different statement in
            # the same units -- it says the cell the band is about to be run on is
            # mechanically unstable against uniform dilation, so the fit did not locate an
            # equilibrium volume at all and `relaxed_scale` is not a relaxed scale. That is
            # the same class of failure as a negative V0 and it belongs under the same named
            # numerical gate, `the_equation_of_state_fitted`, which returns `inconclusive`
            # and publishes no barrier. Widening the modulus gate instead would have made a
            # diagnostic that never fails into the thing deciding the run, and would have
            # left the barrier published.
            if not math.isfinite(bulk_modulus_gpa) or bulk_modulus_gpa <= 0.0:
                raise ValueError(
                    f"the fit converged to V0 = {v0!r} A^3 with B0 = "
                    f"{bulk_modulus_gpa!r} GPa, which is not a positive bulk modulus, so "
                    f"the stationary point it found is a MAXIMUM of E(V) under uniform "
                    f"dilation (or a degenerate one) and not an equilibrium volume. A cell "
                    f"rescaled onto it is unstable against dilation and `relaxed_scale` is "
                    f"not a relaxed scale, so no band is run on it. This is the same class "
                    f"of failure as a non-positive V0 and not a comment on the potential's "
                    f"elasticity: the 25 % modulus window is a diagnostic that never fails "
                    f"a run, and a negative modulus is not a large error in that "
                    f"diagnostic, it is a statement that the fit did not find a minimum")
            # The relaxed linear scale is the cube root of the volume ratio, which is the
            # right statement for any cell shape. For a cubic prototype it reduces to a0.
            relaxed_scale = float((v0 / reference_volume) ** (1.0 / 3.0))
            a0 = float(v0 ** (1.0 / 3.0)) if crystal is None else (
                relaxed_scale * float(np.linalg.norm(reference_cell.get_cell()[0])))
            if not (math.isfinite(relaxed_scale) and relaxed_scale > 0.0
                    and math.isfinite(a0) and a0 > 0.0):
                raise ValueError(
                    f"the fit returned V0 = {v0!r} A^3 against a reference volume of "
                    f"{reference_volume!r} A^3, from which relaxed_scale = "
                    f"{relaxed_scale!r} and a0 = {a0!r}: not a usable linear scale")
        except Exception as exc:                                         # noqa: BLE001
            out["eos_fit_failed"] = True
            out["eos_fit_error"] = f"{type(exc).__name__}: {exc}"
            out["eos_ran"] = False
            out["volumes"], out["energies"] = volumes, energies
            out["scanned_volume_window"] = [float(min(volumes)), float(max(volumes))]
            out["relaxed_scale"] = None
            out["a0"] = None
            out["bulk_modulus_gpa"] = None
            out["note"] = (
                f"the {EOS_POINTS}-point +-{EOS_STRAIN * 100:.0f} % Birch-Murnaghan fit did "
                f"not produce a usable cell on {POTENTIALS[code]['name']}: "
                f"{out['eos_fit_error']}")
            return out
        out.update({"eos_ran": True, "volumes": volumes, "energies": energies,
                    "v0": v0, "e0": e0, "bulk_modulus_gpa": bulk_modulus_gpa,
                    "scanned_volume_window": [float(min(volumes)), float(max(volumes))],
                    "v0_inside_scanned_window":
                        bool(min(volumes) <= v0 <= max(volumes)),
                    "formula_units": len(reference_cell)})
    else:
        relaxed_scale = 1.0
        a0 = None
        bulk_modulus_gpa = None
        reference_cell = base_cell()
        out.update({"eos_ran": False, "formula_units": len(reference_cell)})
    out["relaxed_scale"] = relaxed_scale
    out["a0"] = a0
    out["bulk_modulus_gpa"] = bulk_modulus_gpa

    # ------------------------------------------------------------- defective supercells
    #
    # CHANGE (c): three counts, not one scalar repeated three times.
    na, nb, nc = supercell_counts
    perfect = base_cell(relaxed_scale) * (na, nb, nc)
    out["supercell_atom_count"] = int(len(perfect))
    if len(perfect) > atom_ceiling:
        out["note"] = (f"the requested supercell ({na},{nb},{nc}) is {len(perfect)} atoms, "
                       f"over the declared ceiling of {atom_ceiling}")
        out["atom_ceiling_exceeded"] = True
        return out

    cation_sites = [i for i, s in enumerate(perfect.get_chemical_symbols())
                    if s == spec["cation"]]
    if len(cation_sites) < 2:
        out["note"] = (f"the supercell contains {len(cation_sites)} site(s) of the "
                       f"migrating species {spec['cation']}, so there is no hop")
        return out

    # Take the vacancy at the first cation site and move its nearest cation neighbour in.
    # "Nearest" is unambiguous on both built-in sublattices: rocksalt and antifluorite
    # cation sublattices are both fcc, so the first shell is the 12 nearest neighbours.
    vacancy_site = cation_sites[0]
    mic_distance = perfect.get_distances(vacancy_site, cation_sites, mic=True)
    raw_distance = perfect.get_distances(vacancy_site, cation_sites, mic=False)
    # Only neighbours whose straight-line separation IS the true separation are eligible.
    # A neighbour reached across a periodic boundary has a short minimum-image distance and
    # a long direct one, and a band interpolated in Cartesian coordinates then drags the
    # migrating ion the long way through the cell, straight over other ions. That produced
    # a band of [0, -31.7, +3.7, -31.7, 0] eV -- intermediate images tens of eV BELOW the
    # endpoints, which is not a barrier, it is a wrecked structure.
    #
    # CHANGE (c) is where this filter stops being sufficient. At exactly half a lattice
    # translation the direct and minimum-image distances are EQUAL, so a thin axis passes
    # this test on a hop whose forward and backward images are the same length. Measured on
    # LiF at (2,2,1): 8 neighbours pass here and the chosen hop is 2.8745 A against a
    # shortest translation of 4.0651 A. The degeneracy gate below is what catches it.
    inside = [k for k in range(len(cation_sites))
              if abs(float(raw_distance[k]) - float(mic_distance[k])) < 1e-6
              and float(mic_distance[k]) > 1e-6]
    out["in_cell_neighbour_count"] = len(inside)
    if not inside:
        out["note"] = ("every cation neighbour of the vacancy is reached across a periodic "
                       "boundary, so no straight-line band stays inside the cell")
        out["no_in_cell_hop"] = True
        return out
    nearest = min(inside, key=lambda k: float(mic_distance[k]))
    hopping_site = cation_sites[nearest]
    hop_distance = float(mic_distance[nearest])
    out["hop_distance"] = hop_distance

    translation = shortest_lattice_translation(perfect.get_cell())
    out["shortest_translation"] = translation
    out["hop_is_image_degenerate"] = not (translation >= 2.0 * hop_distance)
    if out["hop_is_image_degenerate"]:
        out["note"] = (f"the chosen {hop_distance:.4f} A hop is not shorter than half the "
                       f"shortest lattice translation ({translation:.4f} A)")
        return out

    initial = perfect.copy()
    del initial[vacancy_site]
    # Index shift: removing an atom renumbers everything above it.
    hop_index = hopping_site - (1 if hopping_site > vacancy_site else 0)
    target_position = perfect.positions[vacancy_site].copy()
    start_position = perfect.positions[hopping_site].copy()

    # In the final state the vacancy sits where the hopping ion started, so the ion that
    # moved now occupies the original vacancy. Build it by moving, not by deleting a
    # different atom, so the two images share an atom ordering the NEB can interpolate.
    final_built = initial.copy()
    final_built.positions[hop_index] = target_position

    e_initial, initial_relaxed, steps_i, fmax_i = relax(initial)
    e_final, final_relaxed, steps_f, fmax_f = relax(final_built)
    out.update({"e_initial": e_initial, "e_final": e_final,
                "endpoint_gap": abs(e_final - e_initial),
                "endpoint_steps": (steps_i, steps_f),
                "endpoint_fmax": (fmax_i, fmax_f),
                "hop_index": hop_index, "vacancy_site": int(vacancy_site),
                "hopping_site": int(hopping_site),
                "target_position": target_position, "start_position": start_position,
                "perfect_volume": float(perfect.get_volume()),
                "cation_count": len(cation_sites),
                "defective_atom_count": int(len(initial))})

    # ------------------------------------------------------------------------- CI-NEB
    def neb_leg(start, end):
        images = [start.copy()]
        images += [start.copy() for _ in range(n_images - 2)]
        images += [end.copy()]
        for image in images:
            image.calc = make_calc()
        neb = NEB(images, k=NEB_SPRING_CONSTANT, climb=True)
        neb.interpolate(mic=True)
        optimiser = FIRE(neb, logfile=None)
        optimiser.run(fmax=NEB_FMAX_EV_PER_ANGSTROM, steps=MAX_NEB_STEPS)
        band = [float(image.get_potential_energy()) for image in images]
        return {"band": band, "images": images, "residual": float(neb.get_residual()),
                "steps": int(optimiser.get_number_of_steps())}

    leg = neb_leg(initial_relaxed, final_relaxed)
    band = leg["band"]
    relative_band = [value - band[0] for value in band]
    rises, falls, saddle_index, single_hump = band_shape(relative_band)
    out.update({"band": band, "relative_band": relative_band, "rises": rises,
                "falls": falls, "saddle_index": saddle_index,
                "single_hump": single_hump, "neb_residual": leg["residual"],
                "neb_steps": leg["steps"], "split_ran": False})

    # Where did the migrating ion actually finish?
    landed = leg["images"][-1].positions[hop_index]
    out["landing_error"] = float(np.linalg.norm(landed - target_position))
    out["travelled"] = float(np.linalg.norm(target_position - start_position))
    out["landed_where_aimed"] = (
        out["landing_error"] <= LANDING_TOLERANCE * max(out["travelled"], 1e-9))
    out["interior_maximum"] = 0 < saddle_index < len(band) - 1

    # ------------------------------------------------------------- CHANGE (d): the split
    #
    # Detection is v1's. Only the split is new, and it only runs when asked for AND when
    # the band actually needs it.
    if split_double_hump and not single_hump and out["interior_maximum"]:
        # The intermediate is the deepest INTERIOR local minimum of the band. Taking the
        # global interior minimum rather than "the point between the two humps" is
        # deliberate: with three humps there is more than one valley and the deepest is the
        # one that carries the basin.
        interior = list(range(1, len(band) - 1))
        valley = min(interior, key=lambda i: relative_band[i])
        e_intermediate, intermediate_relaxed, steps_m, fmax_m = relax(
            leg["images"][valley])
        moved = intermediate_relaxed.positions[hop_index]
        from_start = float(np.linalg.norm(moved - start_position))
        from_target = float(np.linalg.norm(moved - target_position))
        floor = INTERMEDIATE_SEPARATION_TOLERANCE * max(out["travelled"], 1e-9)
        collapsed = (from_start < floor) or (from_target < floor)
        out.update({"split_ran": True, "valley_index": valley,
                    "e_intermediate": e_intermediate,
                    "intermediate_steps": steps_m, "intermediate_fmax": fmax_m,
                    "intermediate_from_start": from_start,
                    "intermediate_from_target": from_target,
                    "intermediate_collapsed": bool(collapsed)})
        if collapsed:
            # There was no two-step process. Report the single-band barrier and let the
            # single-hump gate fail, which is exactly v1's behaviour.
            out["barrier"] = float(max(relative_band))
            out["barrier_definition"] = "max(band) - E_initial (the split collapsed)"
            out["ok"] = True
            return out
        leg_a = neb_leg(initial_relaxed, intermediate_relaxed)
        leg_b = neb_leg(intermediate_relaxed, final_relaxed)
        saddle_a = float(max(leg_a["band"]))
        saddle_b = float(max(leg_b["band"]))
        basin = min(e_initial, e_intermediate)
        # THE PRIMARY OBSERVABLE UNDER THE SPLIT. See the module docstring: the energy span
        # of the two-step sequence, measured from the deepest basin it visits. Not the
        # larger of two forward barriers, which is direction dependent.
        out["barrier"] = float(max(saddle_a, saddle_b) - basin)
        out["barrier_definition"] = ("max(E_saddle_1, E_saddle_2) - "
                                    "min(E_initial, E_intermediate), the energy span of "
                                    "the two-step sequence")
        rel_a = [v - leg_a["band"][0] for v in leg_a["band"]]
        rel_b = [v - leg_b["band"][0] for v in leg_b["band"]]
        _, _, _, hump_a = band_shape(rel_a)
        _, _, _, hump_b = band_shape(rel_b)
        landed_b = leg_b["images"][-1].positions[hop_index]
        out.update({
            "saddle_a": saddle_a, "saddle_b": saddle_b, "basin": basin,
            "barrier_leg_a": float(saddle_a - e_initial),
            "barrier_leg_b": float(saddle_b - e_intermediate),
            "leg_a_band": rel_a, "leg_b_band": rel_b,
            "leg_a_residual": leg_a["residual"], "leg_b_residual": leg_b["residual"],
            "leg_a_steps": leg_a["steps"], "leg_b_steps": leg_b["steps"],
            "leg_a_single_hump": hump_a, "leg_b_single_hump": hump_b,
            "intermediate_below_both_saddles": bool(
                e_intermediate + MINIMUM_BARRIER_EV <= min(saddle_a, saddle_b)),
        })
        # Under the split the landing check is the END of leg B, not of the single band.
        out["landing_error"] = float(np.linalg.norm(landed_b - target_position))
        out["landed_where_aimed"] = (
            out["landing_error"] <= LANDING_TOLERANCE * max(out["travelled"], 1e-9))
        out["ok"] = True
        return out

    out["barrier"] = float(max(relative_band))
    out["barrier_definition"] = "max(band) - E_initial (one elementary hop)"
    out["ok"] = True
    return out


def body() -> None:                                       # noqa: C901 - one linear recipe
    os.environ.setdefault("TORCHDYNAMO_DISABLE", "1")
    os.environ.setdefault("PYTHONHASHSEED", "0")
    p = read_params()

    material_code = int(round(p["material_code"]))
    # CHANGE (c): three axes replace the one scalar `supercell_size`. A request written
    # against v1 will not parse here, and that is why this is a new engine key rather than
    # an edit to the old one -- every record already on disk keeps its meaning.
    supercell_counts = (int(round(p["supercell_a"])), int(round(p["supercell_b"])),
                        int(round(p["supercell_c"])))
    atom_ceiling = int(round(p["supercell_atom_ceiling"]))
    n_images = int(round(p["neb_image_count"]))
    # CHANGE (a)
    potential_code = int(round(p["potential_code"]))
    run_check = int(round(p["run_check_potential"])) == 1
    # CHANGE (b)
    cell_mode = int(round(p["cell_mode"]))
    # CHANGE (d)
    split_double_hump = int(round(p["split_double_hump"])) == 1
    vacancy_fraction = float(p["vacancy_fraction"])
    temperature = float(p["temperature_K"])
    attempt_frequency = float(p["attempt_frequency_THz"]) * 1.0e12
    coating_thickness_nm = float(p["coating_thickness_nm"])

    # A supplied crystal_structure artifact wins over the built-in table. That is the whole
    # inorganic intake path: an agent fetches a structure from OPTIMADE or Materials
    # Project, writes it as an artifact, and this engine runs it without a code change. The
    # artifact validator has already refused a degenerate cell, overlapping atoms,
    # cartesian coordinates mistaken for fractional ones, and a structure with no
    # provenance, so what arrives here is at least a crystal.
    supplied_artifacts = p.pop("__artifacts__", []) or []
    crystal = None
    for item in supplied_artifacts:
        if item.get("kind") == "crystal_structure":
            crystal = item["content"]
            break

    envelope = []
    # ------------------------------------------------- CHANGE (a): is the potential known?
    envelope.append(gate(
        "the_requested_potential_is_installed", "envelope",
        potential_code in POTENTIALS,
        "potential_code=" + str(potential_code) + ". Installed: "
        + ", ".join(f"{k}={v['name']}" for k, v in sorted(POTENTIALS.items()))
        + ". Both checkpoints are local to the `uma` conda environment; neither is "
          "downloaded at run time"))
    if potential_code not in POTENTIALS:
        _refuse(envelope, "potential_code outside the installed set", 0)
        return
    check_code = (1 - potential_code) if run_check else None

    # ------------------------------------------------- CHANGE (b): does the mode apply?
    envelope.append(gate(
        "supplied_fixed_cell_mode_has_a_supplied_cell", "envelope",
        cell_mode == 0 or crystal is not None,
        f"cell_mode={cell_mode} and crystal_structure artifact "
        f"{'supplied' if crystal is not None else 'ABSENT'}. cell_mode=1 means 'use the "
        f"supplied cell verbatim and do not refine it', which is meaningless without a "
        f"supplied cell: applied to an ase prototype it would freeze the cell at the "
        f"tabulated EXPERIMENTAL lattice constant while computing forces with a potential "
        f"whose own minimum is elsewhere, so every ion would sit under a residual stress "
        f"nobody asked for and the barrier would absorb it"))
    if cell_mode != 0 and crystal is None:
        _refuse(envelope, "cell_mode=1 without a supplied crystal_structure",
                potential_code, check_code)
        return

    if crystal is not None:
        # `periodic` is an INSTRUCTION, not a setting to forward. FAIRChemCalculator raises
        # MixedPBCError on a mixed triple, so a sheet supplied as [true, true, false] used
        # to crash after the checkpoint had loaded. It is consumed here instead: the cell is
        # built fully periodic and the flagged direction is required to carry enough vacuum
        # that the slab does not see its own image, which is the thing the flag actually
        # means. This engine computes a bulk vacancy hop, so a sheet is out of its envelope
        # regardless -- `uma_sheet_adsorption` is the engine for those -- but it must say
        # so rather than die three functions deeper.
        periodic = crystal.get("periodic", [True, True, True])
        aperiodic = [k for k, flag in enumerate(periodic) if not flag]
        if aperiodic:
            vectors = crystal["lattice_vectors_A"]
            gaps = []
            for axis in aperiodic:
                extent = max(abs(float(row[axis])) for row in vectors)
                span = [float(point[axis]) for point in crystal["positions_frac"]]
                occupied = (max(span) - min(span)) * extent if span else 0.0
                gaps.append(extent - occupied)
            envelope.append(gate(
                "a_bulk_vacancy_hop_needs_a_fully_periodic_cell", "envelope", False,
                f"the structure declares axis/axes {aperiodic} aperiodic, with "
                f"{min(gaps):.1f} A of vacuum. This engine computes a vacancy hop in a bulk "
                f"lattice, where a hop into a surface or an image across a vacuum gap is "
                f"not the quantity it reports. A two-dimensional sheet belongs to "
                f"`uma_sheet_adsorption`. Refused here rather than forwarded, because the "
                f"potential raises MixedPBCError on a mixed periodic triple and the crash "
                f"lands after the checkpoint has loaded"))
            _refuse(envelope, "a non-periodic axis was declared on a bulk migration run",
                    potential_code, check_code)
            return
        migrating = crystal.get("migrating_species")
        envelope.append(gate(
            "the_supplied_structure_names_its_migrating_species", "envelope",
            isinstance(migrating, str) and migrating in (crystal.get("symbols") or []),
            f"migrating_species={migrating!r}. A structure alone does not say which "
            f"sublattice hops -- in a ternary there may be three candidates and they have "
            f"different barriers -- so the caller must name it, and it must actually be "
            f"present in the cell"))
        if not (isinstance(migrating, str) and migrating in (crystal.get("symbols") or [])):
            _refuse(envelope, "the supplied crystal names no valid migrating species",
                    potential_code, check_code)
            return
        spec = {
            "name": str(crystal.get("construction", {}).get("name")
                        or crystal.get("formula") or "supplied structure"),
            "prototype": None,
            "cation": migrating,
            # A structure that arrived from outside carries no lane-curated references, and
            # the reference gates abstain rather than fail on that. See the gate text.
            "a_experiment": crystal.get("a_experiment"),
            "bulk_modulus_experiment": crystal.get("bulk_modulus_experiment"),
            "reference_barrier": crystal.get("reference_barrier"),
            "artifact": crystal,
        }
    else:
        spec = MATERIALS.get(material_code)
        envelope.append(gate(
            "material_is_in_the_accepted_set", "envelope", spec is not None,
            f"material_code={material_code} and no crystal_structure artifact was "
            f"supplied. Without an artifact this engine builds only from ase prototypes: "
            + ", ".join(f"{k}={v['name']} ({v['prototype']})"
                        for k, v in sorted(MATERIALS.items())) +
            ". Supply a crystal_structure artifact to run anything else -- hand-building a "
            "cell inside a worker is refused because an unphysical one relaxes to "
            "something and that something has a barrier too"))
        if spec is None:
            _refuse(envelope, "material_code outside the accepted set", potential_code,
                    check_code)
            return
    # An odd image count keeps one image on the mirror plane of a symmetric hop, which is
    # where the saddle is; an even count straddles it and reports a lower maximum.
    envelope.append(gate("neb_image_count_is_odd", "envelope", n_images % 2 == 1,
                         f"neb_image_count={n_images}. An even count places no image on "
                         f"the mirror plane that carries the saddle of a symmetric hop, so "
                         f"the band maximum lands below the true barrier"))
    if n_images % 2 == 0:
        _refuse(envelope, "even neb_image_count", potential_code, check_code)
        return

    name = spec["name"]

    # ------------------------------------------------ pre-flight: is the cell physical?
    #
    # Still before any potential is constructed. `run_tier` builds its own cells; this uses
    # a throwaway factory-free path so the checkpoint is not loaded to answer a geometry
    # question.
    from ase import Atoms
    from ase.build import bulk as ase_bulk

    if crystal is not None:
        trial = Atoms(symbols=list(crystal["symbols"]),
                      scaled_positions=[list(q) for q in crystal["positions_frac"]],
                      cell=[list(row) for row in crystal["lattice_vectors_A"]], pbc=True)
    elif spec.get("prototype") is None:
        edge = spec["a_experiment"]
        trial = Atoms(symbols=list(spec["symbols"]),
                      scaled_positions=[list(q) for q in spec["positions_frac"]],
                      cell=[edge, edge, edge], pbc=True)
    else:
        trial = ase_bulk(name, spec["prototype"], a=spec["a_experiment"], cubic=True)
    close, which_pair, radius_sum = minimum_separation(trial)
    sane = close >= CONTACT_TOLERANCE * radius_sum
    envelope.append(gate("the_built_cell_is_a_physical_crystal", "envelope", sane,
                         f"closest contact is {which_pair} at {close:.3f} A against an "
                         f"ionic-radius sum of {radius_sum:.3f} A, i.e. "
                         f"{close / radius_sum:.2f} of it. This runs before the potential "
                         f"is loaded: a cell with overlapping ions still relaxes and still "
                         f"returns a barrier, and that barrier means nothing"))
    if not sane:
        _refuse(envelope, "the built cell is not a physical crystal", potential_code,
                check_code)
        return

    # CHANGE (c): the cost ceiling. A geometry answer, so it is checked before any
    # potential is built, on the UNRELAXED cell -- relaxed_scale changes the volume by a
    # couple of percent and never the atom count.
    trial_atoms = len(trial) * supercell_counts[0] * supercell_counts[1] * supercell_counts[2]
    envelope.append(gate(
        "the_supercell_fits_inside_the_declared_atom_ceiling", "envelope",
        trial_atoms <= atom_ceiling,
        f"supercell ({supercell_counts[0]},{supercell_counts[1]},"
        f"{supercell_counts[2]}) of a {len(trial)}-atom cell is {trial_atoms} atoms "
        f"against a ceiling of {atom_ceiling}. v1 had one scalar knob with a hard maximum "
        f"of 3, so the worst case was fixed at 215 atoms; with three independent axes the "
        f"cost is a product and 4x4x4 of a rocksalt conventional cell is 512. This is a "
        f"COST statement, which is why the ceiling is a parameter: raise it and raise the "
        f"lane's --timeout with it"))
    if trial_atoms > atom_ceiling:
        _refuse(envelope, "the requested supercell exceeds the atom ceiling",
                potential_code, check_code)
        return

    # ------------------------------------------------------------------ the primary tier
    primary = run_tier(potential_code, spec=spec, crystal=crystal, name=name,
                       supercell_counts=supercell_counts, cell_mode=cell_mode,
                       n_images=n_images, split_double_hump=split_double_hump,
                       atom_ceiling=atom_ceiling)

    # PROBLEM 1's gate. A failed equation of state is a NUMERICAL failure -- the cell is
    # inside the declared domain and the potential is installed; what did not happen is a
    # fit -- so the verdict is `inconclusive` with a reason, and the envelope gates that
    # already passed stay in the record instead of being discarded with the exception.
    if primary.get("eos_fit_failed"):
        _refuse(envelope + [gate(
            "the_equation_of_state_fitted", "numerical", False,
            f"the {EOS_POINTS}-point +-{EOS_STRAIN * 100:.0f} % linear-strain scan ran and "
            f"returned {len(primary.get('energies') or [])} energies over "
            f"[{(primary.get('scanned_volume_window') or [float('nan')])[0]:.4f}, "
            f"{(primary.get('scanned_volume_window') or [float('nan'), float('nan')])[1]:.4f}"
            f"] A^3, but the third-order Birch-Murnaghan fit did not produce a usable cell: "
            f"{primary.get('eos_fit_error')}. This gate covers ALL THREE ways that happens, "
            f"because all three end the run identically: the fit RAISING (scipy's "
            f"'Optimal parameters not found', the hexagonal probe cell); the fit "
            f"CONVERGING to something no cell can be built from -- a negative or non-finite "
            f"V0, whose cube root is complex, which is what a supplied rocksalt LiF cell at "
            f"a = 4.60 A does to this potential; and the fit converging to a stationary "
            f"point that is a MAXIMUM of E(V), which ase reports as a positive V0 inside the "
            f"scanned window together with a NEGATIVE B0. That last one passed every earlier "
            f"form of this guard and the window gate as well, and published a barrier as "
            f"`supported` with no failed gate, because the only gate that sees B0 is a "
            f"diagnostic declared never to fail. cell_mode=0 rescales the cell by the fitted "
            f"volume minimum, so without a usable minimum "
            f"there is no relaxed_scale, no a0, no supercell and no band -- the run stops "
            f"here. This is NOT an envelope failure: the cell is inside the declared "
            f"domain. It is most likely an E(V) curve the third-order form cannot follow "
            f"over this strain span -- a cell far from any minimum of THIS potential, or a "
            f"non-cubic cell whose shape is wrong so that isotropic scaling never finds a "
            f"minimum. Re-run at cell_mode=1 to use the supplied cell verbatim (which "
            f"costs the lattice-constant confrontation, under its own gate name), or supply "
            f"a cell already relaxed with this potential. The scanned volumes and energies "
            f"are in diagnostics.tier so the curve can be inspected without re-running the "
            f"potential")],
                primary.get("note") or "the equation of state did not fit",
                potential_code, check_code,
                diagnostics={"tier": _tier_diagnostics(primary)})
        return

    # Geometry refusals that only become visible once the relaxed scale is known. Both are
    # about the CELL, not the physics, so they carry named gates and no barrier.
    if primary.get("no_in_cell_hop"):
        _refuse(envelope + [gate("a_neighbour_hop_fits_inside_the_cell", "envelope", False,
                                 f"every cation neighbour of the vacancy is reached across "
                                 f"a periodic boundary, so no straight-line band stays "
                                 f"inside the cell. Enlarge whichever of supercell_a, "
                                 f"supercell_b, supercell_c is short; with three axes this "
                                 f"is no longer one knob")],
                "no in-cell neighbour hop", potential_code, check_code)
        return
    if primary.get("hop_is_image_degenerate"):
        # CHANGE (c)'s own gate. Numerical, not envelope: the cell is a legal cell and the
        # request is inside the declared domain; what is wrong is that the band cannot be
        # trusted, and `inconclusive` with "use a thicker axis" is the honest verdict.
        degeneracy = gate(
            "the_hop_is_not_degenerate_with_its_own_periodic_image", "numerical", False,
            f"the chosen hop is {primary['hop_distance']:.4f} A and the shortest non-zero "
            f"lattice translation of the supercell is "
            f"{primary['shortest_translation']:.4f} A, so 2*hop = "
            f"{2 * primary['hop_distance']:.4f} A does not fit inside it. The in-cell-hop "
            f"filter did NOT catch this -- it admitted "
            f"{primary.get('in_cell_neighbour_count', 0)} neighbours -- because at exactly "
            f"half a lattice translation the direct and minimum-image distances are EQUAL "
            f"and |raw - mic| < 1e-6 passes. The forward hop and its backward image are "
            f"then the same length, the interpolation direction is arbitrary, and the "
            f"migrating ion can be dragged into its own image. Measured on LiF: (2,2,2), "
            f"(2,2,3) and (3,3,3) pass with translations 8.13, 8.13 and 12.20 A against "
            f"2*hop = 5.749 A; (2,2,1), (3,3,1) and (1,1,1) fail at 4.0651 A")
        _refuse(envelope + _reference_gates(primary, spec, name, cell_mode) + [degeneracy],
                "the hop is degenerate with its own periodic image", potential_code,
                check_code, diagnostics={"tier": _tier_diagnostics(primary)})
        return
    if not primary.get("ok"):
        _refuse(envelope + [gate("the_primary_tier_produced_a_band", "numerical", False,
                                 f"{POTENTIALS[potential_code]['name']} did not produce a "
                                 f"barrier: {primary.get('note') or 'no reason recorded'}")],
                primary.get("note") or "the primary tier produced no barrier",
                potential_code, check_code,
                diagnostics={"tier": _tier_diagnostics(primary)})
        return

    barrier = float(primary["barrier"])

    # -------------------------------------------------------------- CHANGE (a): the check
    check = None
    if run_check:
        check = run_tier(check_code, spec=spec, crystal=crystal, name=name,
                         supercell_counts=supercell_counts, cell_mode=cell_mode,
                         n_images=n_images, split_double_hump=split_double_hump,
                         atom_ceiling=atom_ceiling)

    # ------------------------------------------------------------------- the uncertainty
    #
    # THE REWRITE. v1 published `not_established` with "Run supercell_size 2 and 3 and take
    # the difference", and change (c) deleted the knob that sentence names. See the module
    # docstring for the per-axis instruction; it is repeated here because the basis string
    # is what a consumer reads.
    axis_basis = (
        "there is no longer ONE ladder knob. supercell_a, supercell_b and supercell_c are "
        "three independent axes and they do not measure the same error: a and b at fixed c "
        "bound the defect-image interaction in the plane the hop lies in, where the elastic "
        "and electrostatic image fields are largest, while c at fixed a and b bounds it "
        "along an axis the hop does not lie in -- smaller on a cubic cation sublattice, "
        "possibly larger on a layered one, which is the case cell_mode and the anisotropic "
        "axes exist for. To bound this run: hold two axes and step the third, three times "
        "-- (2,2,2)->(3,2,2), (2,2,2)->(2,3,2), (2,2,2)->(2,2,3) -- and take the LARGEST of "
        "the three differences, not their sum and not any one of them. That is four runs. "
        "v1's published 0.042 eV is the ISOTROPIC (2,2,2)->(3,3,3) difference on LiF and is "
        "NOT a substitute for any single axis; the per-axis decomposition has not been "
        "measured. Cheaper and probably dominant: set run_check_potential=1, whose spread "
        "is a model_discrepancy_interval and needs no extra request")
    if check is not None and check.get("ok"):
        other = float(check["barrier"])
        low, high = min(barrier, other), max(barrier, other)
        uncertainty = {
            "kind": "model_discrepancy_interval",
            "low": low, "high": high,
            "half_width": 0.5 * (high - low),
            "relative_half_width": (0.5 * (high - low) / abs(barrier)
                                    if barrier else None),
            "value_hint": barrier,
            "methods": [
                {"potential": POTENTIALS[potential_code]["name"],
                 "barrier_eV": barrier,
                 "lattice_constant_angstrom": primary.get("a0"),
                 "bulk_modulus_GPa": primary.get("bulk_modulus_gpa")},
                {"potential": POTENTIALS[check_code]["name"],
                 "barrier_eV": other,
                 "lattice_constant_angstrom": check.get("a0"),
                 "bulk_modulus_GPa": check.get("bulk_modulus_gpa")},
            ],
            "basis": (
                f"the spread between two independent machine-learned potentials -- "
                f"{POTENTIALS[potential_code]['name']} and {POTENTIALS[check_code]['name']} "
                f"-- each run through its own equation of state, its own endpoint "
                f"relaxations and its own climbing-image band on the identical cell. It is "
                f"NOT a discretization interval and the supercell axes are not what bounds "
                f"it: {axis_basis}. The precedent in this lane is "
                f"`ester_elimination_barrier`, whose saddle-force ladder is worth under "
                f"0.03 eV while three functionals at converged basis spread 0.394 eV. "
                f"On the equation of state rather than the barrier, the two "
                f"potentials give LiF lattice constants 0.0211 A apart (4.06510 against "
                f"4.08618 A, i.e. +0.96 % and +1.48 % against a measured 4.0264 A) and "
                f"bulk moduli 15.0 GPa apart (68.04 against 53.02); those are "
                f"equation-of-state numbers and neither is the barrier spread. THE BARRIER "
                f"SPREAD ITSELF IS NOW MEASURED, and an earlier revision of this string said "
                f"it was not -- which was false on exactly the records that carry this "
                f"string. studies/migration_barrier_potential_agreement ran this same "
                f"run_check_potential=1 request on six migrating-species/host pairs at "
                f"(2,2,2) and 5 images, and the UMA-minus-SevenNet spread came out 0.0065 eV "
                f"(Na in NaCl), 0.0232 (Li in Li2O), 0.0287 (Li in Li2S), 0.0362 (Na in "
                f"NaF), 0.0845 (Li in LiCl) and 0.1386 eV (Li in LiF). Put THIS run's spread "
                f"beside those six before deciding whether it is small: the widest of them is "
                f"this engine's own reference case, which is the opposite of what the set was "
                f"expected to show. What is still unmeasured for any pair is the "
                f"DISCRETIZATION term -- see the module docstring's WHAT WAS NOT RUN"),
        }
    elif check is not None:
        uncertainty = not_established(
            f"the {POTENTIALS[check_code]['name']} check tier was requested and did not "
            f"produce a barrier ({check.get('note') or 'no reason recorded'}), and the "
            f"two-potential spread IS the interval this engine publishes when it has one. "
            f"Otherwise: {axis_basis}")
    else:
        uncertainty = not_established(
            f"run_check_potential=0, so only {POTENTIALS[potential_code]['name']} ran and "
            f"there is no second estimate to spread against. {axis_basis}")

    # ------------------------------------------------------------ transport, declared
    #
    # Everything from here down carries an assumed vacancy fraction. Read the gate.
    n_cations = primary["cation_count"]
    cation_site_density = n_cations / (primary["perfect_volume"] * 1e-24)   # per cm^3
    hop_distance_cm = primary["hop_distance"] * 1e-8
    prefactor = ((ELEMENTARY_CHARGE_C ** 2) * cation_site_density * vacancy_fraction
                 * CORRELATION_FACTOR * attempt_frequency * (hop_distance_cm ** 2)
                 / (6.0 * BOLTZMANN_EV_PER_K * temperature * ELEMENTARY_CHARGE_C))
    conductivity = prefactor * math.exp(-barrier / (BOLTZMANN_EV_PER_K * temperature))
    thickness_cm = coating_thickness_nm * 1e-7
    areal_resistance = thickness_cm / conductivity if conductivity > 0 else math.inf
    decades_from_vacancy_fraction = 4.0            # 1e-6 to 1e-2, a processing window
    decades_from_attempt_frequency = 1.0           # 3e12 to 3e13
    decades_per_eV = 1.0 / (BOLTZMANN_EV_PER_K * temperature * math.log(10.0))

    # ------------------------------------------------------------------------- the gates
    gates = list(envelope) + _reference_gates(
        primary, spec, name, cell_mode, barrier=barrier, check_tier=check) + [
        gate("both_endpoints_relaxed", "numerical",
             primary["endpoint_fmax"][0] <= FMAX_EV_PER_ANGSTROM * 1.5
             and primary["endpoint_fmax"][1] <= FMAX_EV_PER_ANGSTROM * 1.5,
             f"residual forces {primary['endpoint_fmax'][0]:.4f} and "
             f"{primary['endpoint_fmax'][1]:.4f} eV/A after "
             f"{primary['endpoint_steps'][0]} and {primary['endpoint_steps'][1]} steps, "
             f"against a target {FMAX_EV_PER_ANGSTROM}"),
        # Graded, not hardcoded. This gate used to be emitted with a literal `True` on the
        # pass side, because the failing case returns early at the `hop_is_image_degenerate`
        # refusal above and so could never reach here -- true today, and exactly the shape
        # that stops being true the moment somebody reorders the refusals. The condition is
        # now the measured boolean itself (`translation >= 2 * hop`, both lengths taken from
        # the built supercell), so if the early return is ever bypassed this gate fails
        # instead of passing. Driven to a real failure on the refusal path: (2,2,1) LiF,
        # hop 2.8745 A against a 4.0651 A translation -> failed, verdict inconclusive.
        gate("the_hop_is_not_degenerate_with_its_own_periodic_image", "numerical",
             not primary.get("hop_is_image_degenerate", True),
             f"the chosen hop is {primary['hop_distance']:.4f} A and the shortest non-zero "
             f"lattice translation of the supercell is "
             f"{primary['shortest_translation']:.4f} A, so 2*hop = "
             f"{2 * primary['hop_distance']:.4f} A fits inside it and the forward hop is "
             f"strictly shorter than its own backward image. CHANGE (c) added this because "
             f"the in-cell-hop filter does not catch a thin axis: at exactly half a lattice "
             f"translation the direct and minimum-image distances are equal, so "
             f"|raw - mic| < 1e-6 passes. Measured on LiF, (2,2,1), (3,3,1) and (1,1,1) "
             f"fail this while the in-cell filter admits 8, 15 and 3 neighbours"),
        gate("the_two_endpoints_are_equivalent", "physical",
             primary["endpoint_gap"] <= ENDPOINT_DEGENERACY_EV,
             f"the two endpoint energies differ by {primary['endpoint_gap']:.5f} eV. They "
             f"are the same defective cell with the vacancy on two symmetry-equivalent "
             f"sites, so a gap means one of them did not reach its own minimum -- and a "
             f"barrier measured across a gap carries a driving force and depends on which "
             f"direction it was walked"),
        gate("the_migrating_ion_landed_where_it_was_aimed", "physical",
             primary["landed_where_aimed"],
             f"the ion finished {primary['landing_error']:.3f} A from the vacancy it was "
             f"aimed at, having travelled {primary['travelled']:.3f} A"
             + (" (measured at the end of split leg B, not of the single band)"
                if primary.get("split_ran") else "")
             + f". A band is very willing to relax onto a different path and return a "
               f"perfectly plausible barrier for a hop nobody requested; this is the check "
               f"that catches it"),
        gate("the_band_has_an_interior_maximum", "physical", primary["interior_maximum"],
             f"the maximum of the band is image {primary['saddle_index']} of "
             f"{len(primary['band']) - 1}. A maximum at an endpoint is not a barrier, it is "
             f"a downhill relaxation"),
        gate("the_band_converged", "numerical",
             primary["neb_residual"] <= NEB_FMAX_EV_PER_ANGSTROM * 1.5,
             f"residual band force {primary['neb_residual']:.4f} eV/A after "
             f"{primary['neb_steps']} FIRE steps, against a target "
             f"{NEB_FMAX_EV_PER_ANGSTROM}"),
        gate("the_barrier_is_a_real_saddle", "physical", barrier >= MINIMUM_BARRIER_EV,
             f"E_mig = {barrier:.4f} eV, defined as {primary['barrier_definition']}. Below "
             f"{MINIMUM_BARRIER_EV} eV this is noise on a flat energy surface rather than "
             f"an activated hop"),
    ]

    # --------------------------------------------------------- CHANGE (d): split gating
    if primary.get("split_ran") and not primary.get("intermediate_collapsed"):
        gates += [
            {"name": "the_band_is_a_single_elementary_hop", "kind": "numerical",
             "status": "not_applicable",
             "detail": (
                 f"the band rises {primary['rises']} times and falls {primary['falls']} "
                 f"times, so it is not one elementary hop -- and split_double_hump=1 asked "
                 f"for the split rather than the refusal. The observable is therefore the "
                 f"ENERGY SPAN of the two-step sequence, "
                 f"max(E_saddle_1, E_saddle_2) - min(E_initial, E_intermediate) = "
                 f"{barrier:.4f} eV, and not v1's max(band) - E_initial, which would be "
                 f"the larger of two different barriers measured from whichever endpoint "
                 f"the band was walked from. The two forward barriers are "
                 f"{primary['barrier_leg_a']:.4f} and {primary['barrier_leg_b']:.4f} eV "
                 f"and are published as secondaries, not as the observable")},
            gate("the_intermediate_is_below_both_flanking_saddles", "physical",
                 bool(primary["intermediate_below_both_saddles"]),
                 f"E_intermediate = {primary['e_intermediate']:.5f} eV against saddles at "
                 f"{primary['saddle_a']:.5f} and {primary['saddle_b']:.5f} eV. An "
                 f"'intermediate' that is not a minimum between two saddles is a shoulder, "
                 f"and splitting a shoulder into two legs invents a basin that the energy "
                 f"span is then measured from"),
            gate("both_split_legs_are_single_humped", "numerical",
                 bool(primary["leg_a_single_hump"]) and bool(primary["leg_b_single_hump"]),
                 f"leg A {'is' if primary['leg_a_single_hump'] else 'is NOT'} single-humped "
                 f"and leg B {'is' if primary['leg_b_single_hump'] else 'is NOT'}: "
                 f"{[round(v, 4) for v in primary['leg_a_band']]} and "
                 f"{[round(v, 4) for v in primary['leg_b_band']]}. A leg that is itself "
                 f"double-humped means a second intermediate; this engine splits once and "
                 f"says so rather than recursing"),
            gate("both_split_legs_converged", "numerical",
                 primary["leg_a_residual"] <= NEB_FMAX_EV_PER_ANGSTROM * 1.5
                 and primary["leg_b_residual"] <= NEB_FMAX_EV_PER_ANGSTROM * 1.5,
                 f"residual band forces {primary['leg_a_residual']:.4f} and "
                 f"{primary['leg_b_residual']:.4f} eV/A after {primary['leg_a_steps']} and "
                 f"{primary['leg_b_steps']} FIRE steps, against a target "
                 f"{NEB_FMAX_EV_PER_ANGSTROM}"),
        ]
    else:
        detail = (f"the band rises {primary['rises']} times and falls "
                  f"{primary['falls']} times: "
                  f"{[round(v, 4) for v in primary['relative_band']]}. More than one hump "
                  f"means an unidentified intermediate, and the reported number would be "
                  f"the larger of two different barriers rather than the barrier of one "
                  f"process. Set split_double_hump=1 to relax the intermediate, run two "
                  f"bands and publish the energy span instead of refusing")
        if primary.get("intermediate_collapsed"):
            detail += (f". split_double_hump=1 WAS set and the split was abandoned: the "
                       f"relaxed intermediate put the migrating ion "
                       f"{primary['intermediate_from_start']:.3f} A from its start and "
                       f"{primary['intermediate_from_target']:.3f} A from its target, "
                       f"inside {INTERMEDIATE_SEPARATION_TOLERANCE:.2f} of the hop, so it "
                       f"collapsed into an endpoint and the second hump was an artefact")
        gates.append(gate("the_band_is_a_single_elementary_hop", "numerical",
                          primary["single_hump"], detail))

    # PROBLEM 2 (independent review). This gate used to be emitted ONLY inside the
    # split-succeeded branch above, with ok hardcoded True, on a path the collapse case has
    # already returned from -- so it could never fail, and on the one path it exists for it
    # was absent from the record entirely, the collapse being reported only as a sentence
    # appended to `the_band_is_a_single_elementary_hop`'s detail. It is now emitted on every
    # run that ATTEMPTED the split and graded on the measured separation, so it fails when
    # the intermediate collapses.
    #
    # Its kind is `numerical`, not `physical` as before. A collapsed intermediate means the
    # interpolated second hump was an artefact of the band, not that the lattice refuted
    # anything, and `contract.decide_verdict` turns a failed physical gate into
    # `contradicted`. `inconclusive` -- "the band came back two-humped, the split was
    # abandoned, look at it" -- is the honest verdict, and that is what a failed numerical
    # gate gives.
    if primary.get("split_ran"):
        collapsed = bool(primary.get("intermediate_collapsed"))
        floor_angstrom = INTERMEDIATE_SEPARATION_TOLERANCE * max(primary["travelled"], 1e-9)
        gates.append(gate(
            "the_relaxed_intermediate_did_not_collapse_into_an_endpoint", "numerical",
            not collapsed,
            f"split_double_hump=1 relaxed the band's deepest interior minimum (image "
            f"{primary.get('valley_index')}); it left the migrating ion "
            f"{primary['intermediate_from_start']:.3f} A from its start and "
            f"{primary['intermediate_from_target']:.3f} A from its target, against a floor "
            f"of {INTERMEDIATE_SEPARATION_TOLERANCE:.2f} of the "
            f"{primary['travelled']:.3f} A hop = {floor_angstrom:.3f} A."
            + (f" It COLLAPSED into an endpoint: there was no two-step process to split, "
               f"the second hump was an artefact of the interpolation, the two extra bands "
               f"were not run, and the published number fell back to "
               f"{primary['barrier_definition']} rather than the energy span. "
               f"`the_band_is_a_single_elementary_hop` fails beside this for the same "
               f"reason. Re-run with more images, or at split_double_hump=0 to get v1's "
               f"refusal directly"
               if collapsed else
               " Both are above the floor, so the intermediate is a distinct site and the "
               "energy span of a genuine two-step sequence is what was published")))

    # -------------------------------------------------------- CHANGE (a): tier agreement
    if check is not None:
        if check.get("ok"):
            spread = abs(float(check["barrier"]) - barrier)
            gates.append({
                "name": "the_two_potentials_agree_on_the_barrier",
                "kind": "numerical",
                "status": "passed" if spread <= 0.25 else "warning",
                "detail": (
                    f"{POTENTIALS[potential_code]['name']} gives {barrier:.4f} eV and "
                    f"{POTENTIALS[check_code]['name']} gives {float(check['barrier']):.4f} "
                    f"eV, a spread of {spread:.4f} eV. This never FAILS the run: the spread "
                    f"IS the published interval, and a wide honest interval is not a "
                    f"refutation of anything. Above 0.25 eV it warns, because "
                    f"{decades_per_eV * 0.25:.1f} decades of conductivity is wider than "
                    f"most rankings this engine is asked to make and a human should look "
                    f"at which potential is misbehaving")})
        else:
            gates.append({
                "name": "the_two_potentials_agree_on_the_barrier",
                "kind": "numerical", "status": "not_applicable",
                "detail": (f"run_check_potential=1 but the "
                           f"{POTENTIALS[check_code]['name']} tier produced no barrier "
                           f"({check.get('note') or 'no reason recorded'}), so there is "
                           f"nothing to compare. The observable falls back to "
                           f"not_established rather than to a single-potential interval")})

    gates.append({
        "name": "the_conductivity_is_dominated_by_an_assumed_vacancy_fraction",
        "kind": "numerical", "status": "warning",
        "detail": (
            f"sigma, areal resistance and any thickness read off them carry "
            f"vacancy_fraction = {vacancy_fraction:.3g}, which is NOT a property of this "
            f"material: in an artificial interphase it is set by deposition. Across a "
            f"defensible 1e-6 to 1e-2 window it moves sigma by "
            f"{decades_from_vacancy_fraction:.0f} decades, against about "
            f"{decades_from_attempt_frequency:.0f} from the declared attempt frequency. "
            f"The primary observable of this engine is the BARRIER. Rank chemistries on it "
            f"-- that ranking survives a common vacancy fraction because "
            f"{decades_per_eV:.1f} decades per eV of barrier difference dwarfs anything "
            f"x_v does uniformly. Do not read an absolute thickness cap off the "
            f"secondaries without supplying an x_v you can defend"
            + (f". Under the split this is WORSE, not better: the observable is the energy "
               f"span of a two-step sequence and a single declared attempt frequency for "
               f"one elementary hop does not belong with it"
               if primary.get("split_ran") and not primary.get("intermediate_collapsed")
               else "")),
    })

    # ------------------------------------------------------------------- the secondaries
    secondary = [
        {"name": "hop_distance_angstrom", "value": primary["hop_distance"],
         "unit": "angstrom"},
        {"name": "shortest_lattice_translation_angstrom",
         "value": primary["shortest_translation"], "unit": "angstrom"},
        {"name": "supercell_atom_count", "value": float(primary["defective_atom_count"]),
         "unit": "-"},
        {"name": "cation_site_density_per_cm3", "value": cation_site_density,
         "unit": "1/cm^3"},
        {"name": "endpoint_energy_gap_eV", "value": primary["endpoint_gap"], "unit": "eV"},
        {"name": "saddle_image_index", "value": float(primary["saddle_index"]),
         "unit": "-"},
        {"name": "neb_residual_force_eV_per_angstrom",
         "value": float(primary["neb_residual"]), "unit": "eV/angstrom"},
        {"name": "neb_optimiser_steps", "value": float(primary["neb_steps"]), "unit": "-"},
        {"name": "ionic_conductivity_S_per_cm", "value": conductivity, "unit": "S/cm"},
        {"name": "areal_specific_resistance_ohm_cm2", "value": areal_resistance,
         "unit": "ohm cm^2"},
        {"name": "assumed_vacancy_fraction", "value": vacancy_fraction, "unit": "-"},
        {"name": "decades_of_conductivity_per_eV_of_barrier", "value": decades_per_eV,
         "unit": "1/eV"},
    ]
    if primary.get("eos_ran"):
        # Only present at cell_mode=0. CHANGE (b) does not fit a0 or B0, so publishing them
        # as null secondaries would put two named quantities in the record that no run in
        # that mode ever fills; a consumer reading `lattice_constant_angstrom` would have to
        # know which mode produced the record to know whether null means "not measured" or
        # "measured as nothing".
        a_ref = spec.get("a_experiment")
        secondary = [
            {"name": "lattice_constant_angstrom", "value": primary["a0"],
             "unit": "angstrom"},
            {"name": "lattice_constant_error_percent",
             "value": (100.0 * (primary["a0"] - a_ref) / a_ref if a_ref
                       else float("nan")), "unit": "%"},
            {"name": "bulk_modulus_GPa", "value": primary["bulk_modulus_gpa"],
             "unit": "GPa"},
        ] + secondary
    if primary.get("split_ran") and not primary.get("intermediate_collapsed"):
        secondary += [
            {"name": "split_leg_a_forward_barrier_eV",
             "value": primary["barrier_leg_a"], "unit": "eV"},
            {"name": "split_leg_b_forward_barrier_eV",
             "value": primary["barrier_leg_b"], "unit": "eV"},
            {"name": "intermediate_energy_relative_to_initial_eV",
             "value": float(primary["e_intermediate"] - primary["e_initial"]),
             "unit": "eV"},
        ]
    if check is not None and check.get("ok"):
        secondary += [
            {"name": "check_potential_barrier_eV", "value": float(check["barrier"]),
             "unit": "eV"},
            {"name": "two_potential_barrier_spread_eV",
             "value": abs(float(check["barrier"]) - barrier), "unit": "eV"},
        ]
        if check.get("a0") is not None:
            secondary.append({"name": "check_potential_lattice_constant_angstrom",
                              "value": float(check["a0"]), "unit": "angstrom"})

    emit({
        "ok": True,
        "engine_version": engine_version(potential_code, check_code),
        "observable": {
            "name": "vacancy_migration_barrier_eV",
            "value": barrier,
            "unit": "eV",
            "uncertainty": uncertainty,
        },
        "gates": gates,
        "diagnostics": {
            # The lane lifts these out of `diagnostics`, not out of a top-level key --
            # `contract.build_result` does `diagnostics.pop("secondary_observables", [])`.
            # Emitted at the top level they are silently dropped and the record publishes a
            # barrier and nothing else, which is how the conductivity, the areal resistance
            # and the lattice constant went missing from every run of v1 until a consumer
            # asked for one by name.
            "secondary_observables": secondary,
            "solver_invoked": True,
            "solver": engine_version(potential_code, check_code),
            "material": name,
            "cell_mode": ("relaxed_scale" if cell_mode == 0 else "supplied_fixed"),
            "supercell_counts": list(supercell_counts),
            "barrier_definition": primary["barrier_definition"],
            "primary_tier": _tier_diagnostics(primary),
            "check_tier": (_tier_diagnostics(check) if check is not None else None),
        },
    })


def _barrier_reference_gate(spec, name, barrier, tier, check_tier):
    """`the_barrier_is_near_the_published_range`, RESTORED IN ROUND 3. Read this.

    v1 emits this gate at workers/uma_solid_migration.py:577 and :589. v2 DROPPED IT and
    said in its own docstring that it was "unchanged" -- for two review rounds, while
    `reference_barrier` was still being read out of MATERIALS and copied off supplied
    artifacts into `spec` and then read by nothing. MEASURED before this round's fix: the
    clean LiF reference record carried 37 gates and this name was not among them, although
    LiF carries a tabulated 0.63-0.73 eV range in this file's own MATERIALS table. That left
    the engine's ONLY external confrontation on the OBSERVABLE ITSELF absent, with a
    lattice-constant check on a different quantity standing in for it. Ported back here.

    WHAT IT IS WORTH, AND THE HONEST SIZE OF IT, MEASURED THIS ROUND. The window is the
    tabulated range widened by BARRIER_REFERENCE_WIDENING_EV = 0.15 eV a side, v1's number
    and v1's reason. On LiF that is [0.48, 0.88] eV. UMA-S-1p1 gives 0.674622 eV and PASSES
    at 0.2054 eV of margin below the top edge. SevenNet-0 gives 0.5359802 eV, which is
    0.0940 eV BELOW the tabulated 0.63 eV lower edge and still 0.0560 eV INSIDE the widened
    one, so it PASSES TOO. This gate therefore does NOT contradict the SevenNet leg and no
    leg of the study flipped when it was restored; what it catches at this width is a wrong
    lattice, a wrong hop or a wrong sublattice, not a 20 % error in a potential. Anyone
    wanting the tighter statement should read the tabulated range in the detail and compare
    by hand -- narrowing the window to make a known excursion fail would be choosing a bar
    after seeing the number it judges.

    IT IS DECISIVE IN BOTH DIRECTIONS, PROVEN BY MUTATION rather than by reading, because a
    restored gate that cannot fail is not a check. Calling this function with the LiF range
    and a primary barrier of 1.5 eV returns `failed`; calling it with the real primary
    0.6746 eV and a CHECK-tier barrier of 0.30 eV -- 0.18 eV below the widened window --
    also returns `failed`, with "OUTSIDE the widened window: SevenNet-0 0.3000 eV" in its
    detail. So neither leg is decorative, and the second of those is what a straight port
    from v1 would have missed.

    IT GRADES EVERY BARRIER THE RUN MEASURED, not just the published one, which is the one
    thing here that is not a straight port. v1 had one tier. v2's whole pitch is the spread
    between two potentials, and `_reference_gates` is called with the PRIMARY tier only, so
    a straight port would have graded UMA and never looked at the number that actually left
    the tabulated window. At `run_check_potential = 1` both barriers are in the condition
    and both are printed. ABSTAINS (`not_applicable`, kind `physical`) when the material
    carries no published range, which is the common case on a supplied artifact and is v1's
    behaviour: a novel coating chemistry has no published barrier and must not fail for it.
    """
    if barrier is None:
        # No barrier was computed -- an early refusal. There is nothing to confront, and
        # emitting a third `not_applicable` name on a record that is already `inconclusive`
        # would add a name needing an INAPPLICABLE_BY_DESIGN entry for no gain. v1 emits
        # this gate only in the main gate list too, for the same reason.
        return []
    # A supplied artifact can carry ANYTHING under `reference_barrier` -- the
    # crystal_structure validator does not constrain it -- and v1's straight
    # `ref_lo, ref_hi, ref_note = reference_barrier` would raise on a two-element list, a
    # string or a None inside it. That exception would leave `body` through `guard_main` and
    # produce the gates=[] record with a raw interpreter string that this engine has already
    # been refused twice for. So the range is parsed defensively and a malformed one ABSTAINS
    # with the offending value printed, which is the same outcome as no range at all plus a
    # sentence telling the caller what to fix. MEASURED by calling this function directly on
    # eight shapes: (0.63, 0.73, note) and [0.63, 0.73] GRADE; (0.73, 0.63, note),
    # ("a", "b", "c"), (0.63,), (0.63, None, "n"), the bare float 4.2 and None all ABSTAIN
    # with the offending value in the detail. None of the eight raises, so none of them can
    # reach `guard_main` and turn a run into gates=[] plus an interpreter string.
    reference = spec.get("reference_barrier")
    ref_lo = ref_hi = None
    ref_note = ""
    malformed = None
    if reference is not None:
        try:
            parts = list(reference)
            ref_lo, ref_hi = float(parts[0]), float(parts[1])
            ref_note = (str(parts[2]) if len(parts) > 2
                        else "range supplied on the artifact with no note")
            if not (math.isfinite(ref_lo) and math.isfinite(ref_hi) and ref_lo <= ref_hi):
                raise ValueError("not an ordered finite range")
        except Exception as exc:                                         # noqa: BLE001
            malformed = f"{type(exc).__name__}: {exc}"
            ref_lo = ref_hi = None
    measured = [(tier.get("potential") or "the published potential", float(barrier))]
    if check_tier is not None and check_tier.get("ok") and check_tier.get("barrier") is not None:
        measured.append((check_tier.get("potential") or "the check potential",
                         float(check_tier["barrier"])))
    printed = ", ".join(f"{label} {value:.4f} eV" for label, value in measured)
    if ref_lo is None:
        reason = (f"no published barrier range is on file for {name}" if malformed is None
                  else f"the published barrier range supplied for {name} is not usable "
                       f"({reference!r} -- {malformed}); supply it as "
                       f"(low_eV, high_eV, note) with low <= high, and until then this "
                       f"confrontation has NOT been made")
        return [{
            "name": "the_barrier_is_near_the_published_range",
            "kind": "physical", "status": "not_applicable",
            "detail": (
                f"E_mig = {printed}, and {reason}. "
                f"That is expected for a candidate nobody has computed before and is not a "
                f"reason to refuse the run -- but it is the reason this record carries one "
                f"fewer external check than a tabulated material does, and the ONLY "
                f"remaining external confrontation on it is on the lattice constant, which "
                f"is a different quantity measured on a different curve. The numerical "
                f"checks still apply: the band is symmetric, single-humped, converged, and "
                f"the migrating ion landed where it was aimed. Supply `reference_barrier` "
                f"as (low_eV, high_eV, note) on the crystal_structure artifact to make this "
                f"gate live. Rank on the observable and filter on failed gates, never on "
                f"how many gates passed, because that metric rewards being novel"),
        }]
    low = ref_lo - BARRIER_REFERENCE_WIDENING_EV
    high = ref_hi + BARRIER_REFERENCE_WIDENING_EV
    outside = [f"{label} {value:.4f} eV" for label, value in measured
               if not low <= value <= high]
    below_table = [f"{label} {value:.4f} eV ({ref_lo - value:+.4f} eV below the tabulated "
                   f"{ref_lo} eV edge)"
                   for label, value in measured if value < ref_lo]
    above_table = [f"{label} {value:.4f} eV ({value - ref_hi:+.4f} eV above the tabulated "
                   f"{ref_hi} eV edge)"
                   for label, value in measured if value > ref_hi]
    return [gate(
        "the_barrier_is_near_the_published_range", "physical",
        not outside,
        f"E_mig = {printed}, against a published {ref_lo}-{ref_hi} eV for {name}. "
        f"{ref_note}. The window is widened by {BARRIER_REFERENCE_WIDENING_EV} eV on each "
        f"side, to [{low:.4f}, {high:.4f}] eV, because the published values are themselves "
        f"functional and cell-size dependent over about that range -- so this is a coarse "
        f"confrontation: it catches a wrong lattice, a wrong hop or a wrong sublattice and "
        f"NOT a 20 % error in a potential, and a barrier inside it is not thereby accurate. "
        f"It is nonetheless the only check in this engine that confronts THE OBSERVABLE "
        f"against something outside it; every other external check here is on the lattice "
        f"constant, a different quantity on a different curve with no established transfer "
        f"to the barrier. "
        + (f"EVERY barrier this run measured is inside the widened window. "
           if not outside else f"OUTSIDE the widened window: {'; '.join(outside)}. ")
        + (f"Inside the widened window but OUTSIDE the tabulated range, which this gate "
           f"does not fail on and a reader should see: {'; '.join(below_table + above_table)}. "
           if (below_table or above_table) else "")
        + f"At run_check_potential=1 this gate grades BOTH potentials, not just the "
          f"published one: the spread between them is the published interval, and a gate "
          f"that looked only at the primary would never see the leg that left the range. "
          f"MEASURED on LiF this round: UMA-S-1p1 `omat` 0.674622 eV inside the tabulated "
          f"0.63-0.73 eV, SevenNet-0 0.535980 eV which is 0.0940 eV below its lower edge "
          f"and 0.0560 eV inside the widened one, so both pass. Measured on Li2O against a "
          f"tabulated 0.30-0.50 eV, BOTH legs sit below the table -- 0.235489 and "
          f"0.212311 eV, 0.0645 and 0.0877 eV under the 0.30 eV edge -- and both are inside "
          f"the widened [0.15, 0.65] eV, so this gate passed there too. Restoring it "
          f"flipped no verdict in the study that found it missing, and that is the measured "
          f"size of what it buys at this width. "
          f"WHAT IT COMPARES UNDER `split_double_hump = 1`, WHICH IS NOT THE SAME QUANTITY "
          f"AS THE TABLE: in split mode the published barrier graded above is "
          f"E_eff = max(E_saddle_1, E_saddle_2) - min(E_initial, E_intermediate), a TWO-STEP "
          f"ENERGY SPAN, while the tabulated range is for an ELEMENTARY HOP, and this gate "
          f"is kind `physical` so a failure reads `contradicted`. A deeper intermediate "
          f"makes E_eff legitimately larger than either forward barrier, so a CORRECT split "
          f"run can fail here. MEASURED on LiF against its own 0.63-0.73 eV table: "
          f"E_eff = 0.88 eV passes and 0.88001 eV fails, i.e. an intermediate more than "
          f"0.205378 eV below the initial state on LiF's 0.674622 eV hop is reported as "
          f"contradicting the literature. This gate therefore confronts only that the span "
          f"has not left a single-hop window; it does NOT confront whether the span itself "
          f"is right, and no tabulated span exists to confront it with. Read "
          f"`barrier_definition` in the diagnostics, which names the formula that produced "
          f"the number graded here, before reading a failure of this gate on a split record "
          f"as a statement about the lattice")]


def _reference_gates(tier, spec, name, cell_mode, barrier=None, check_tier=None):
    """The lattice-constant, bulk-modulus and published-barrier confrontations.

    CHANGE (b) lives here. So does ROUND 3's restoration of
    `the_barrier_is_near_the_published_range` -- see `_barrier_reference_gate`, which is
    emitted in BOTH branches below, because it does not depend on the equation of state and
    is therefore live at cell_mode=1 as well.

    A gate that needs a literature value must ABSTAIN when there is none, never fail. v1's
    first version read both reference entries unconditionally and graded against them, which
    meant a novel coating chemistry -- the entire point of the engine -- could not pass even
    after being added to MATERIALS, because a novel material has no published barrier.
    """
    barrier_gates = _barrier_reference_gate(spec, name, barrier, tier, check_tier)
    a0 = tier.get("a0")
    b0 = tier.get("bulk_modulus_gpa")
    a_ref = spec.get("a_experiment")
    b_ref = spec.get("bulk_modulus_experiment")

    if not tier.get("eos_ran"):
        # CHANGE (b): the ONE thing supplied_fixed costs, under its own gate name so that
        # the INAPPLICABLE_BY_DESIGN entry the fragment asks for is scoped to exactly this
        # situation and does not also silence the graded gate.
        lattice = {
            "name": "lattice_constant_was_not_refined_because_the_cell_was_supplied_fixed",
            "kind": "physical", "status": "not_applicable",
            "detail": (
                "cell_mode=1 (supplied_fixed): the 7-point Birch-Murnaghan scan did not "
                "run, so there is no computed a0 and the only external check in this "
                "engine that does not rest on somebody else's calculation could not be "
                "made. That is the entire cost of the mode and it is not small -- a "
                "potential with the wrong cell size has the wrong ion-ion distances and "
                "therefore the wrong barrier, and in this mode nothing here would notice. "
                "Run the same request at cell_mode=0 to recover the confrontation, and "
                "compare the two barriers: the difference is the residual stress the "
                "supplied cell carries under this potential. Rank on the observable and "
                "filter on failed gates, never on how many gates passed"),
        }
        # No `the_fitted_volume_minimum_is_inside_the_scanned_window` here, deliberately:
        # at cell_mode=1 no scan and no fit exist, so there is no window and no minimum to
        # place inside it, and emitting the gate as `not_applicable` would add a SECOND
        # name that has to reach contract.INAPPLICABLE_BY_DESIGN before a supplied_fixed run
        # can stop escalating. The cost of this mode is already stated once, by name, in the
        # gate immediately above; saying it twice buys nothing and makes a healthy mode look
        # worse than it is. What is therefore unchecked at cell_mode=1: nothing bounds how
        # far the supplied cell sits from this potential's equilibrium. Run the same request
        # at cell_mode=0 to find out -- that is what the gate above tells the reader to do.
        return [lattice, {
            "name": "bulk_modulus_is_the_right_size", "kind": "numerical",
            "status": "not_applicable",
            "detail": ("cell_mode=1 (supplied_fixed): no equation of state was fitted, so "
                       "there is no modulus. Reported as a diagnostic only in any mode -- "
                       "a modulus is not on the path from a barrier to a ranking"),
        }] + barrier_gates

    # ROUND-2 PROBLEM 3, and it is a graded gate rather than a sentence because it decides
    # whether the cell the band ran on was ever sampled by the curve that chose it. The fit
    # can converge to a minimum OUTSIDE the +-EOS_STRAIN scan, and then `relaxed_scale`
    # rescales the cell to a volume no energy in the record was computed at. MEASURED: a
    # supplied rocksalt LiF cell at a = 4.30 A, cell_mode=0 -- ase itself printed "The
    # minimum volume of your fit is not in your volumes" -- fitted V0 = 67.211 A^3 against a
    # scanned window of [70.343, 89.435] A^3, relaxed_scale = 0.94554, i.e. -5.45 % linear
    # and -15.5 % in volume, and the record came back `supported` with NOTHING naming it:
    # both reference gates abstain on a supplied cell with no a_experiment, and the
    # structure-sanity gate ran earlier on the UNRELAXED trial cell. In that instance the
    # extrapolation happened to land on this potential's true a0 (4.0658 against 4.0651 A),
    # which is exactly why it needs a gate: nothing in the record distinguished that lucky
    # case from the a = 4.60 A wreck that raised. Numerical, so the verdict is
    # `inconclusive` and the barrier is still published to be looked at, not deleted.
    #
    # It is not built from the thing it judges: the bound is the scan grid this file chose
    # before any energy was computed (EOS_POINTS points across +-EOS_STRAIN of the SUPPLIED
    # or prototype cell), and the judged quantity is the fitted V0. Both prototype paths
    # pass it -- LiF V0 = 67.176 in [57.752, 73.426], Li2O V0 = 99.064 in [86.759, 110.306]
    # -- so it does not fire on the healthy path; it fires on a supplied cell more than
    # about EOS_STRAIN away from this potential's equilibrium, which is the case it is for.
    window = tier.get("scanned_volume_window") or [float("nan"), float("nan")]
    v0 = tier.get("v0")
    window_gate = gate(
        "the_fitted_volume_minimum_is_inside_the_scanned_window", "numerical",
        bool(tier.get("v0_inside_scanned_window")),
        f"the Birch-Murnaghan minimum is V0 = {v0:.4f} A^3 and the "
        f"{EOS_POINTS}-point scan covered [{window[0]:.4f}, {window[1]:.4f}] A^3 "
        f"(+-{EOS_STRAIN * 100:.0f} % linear strain on the cell as supplied or built). The "
        f"cell the band is actually run on is this one rescaled by "
        f"relaxed_scale = {tier.get('relaxed_scale'):.5f}. A minimum OUTSIDE that window is "
        f"an extrapolation of a third-order form past the data that constrained it, and the "
        f"cell the barrier came from was then never sampled by the E(V) curve that chose it "
        f"-- the fit converged, the arithmetic is fine, and the number is still unsupported. "
        f"If this failed: supply a cell closer to this potential's equilibrium (re-supply at "
        f"a0 = {tier.get('a0'):.4f} A and re-run, which brings the minimum inside the "
        f"window), or run at cell_mode=1 to use the supplied cell verbatim at the cost of "
        f"the lattice-constant confrontation. Measured on the prototype path, which is "
        f"inside: LiF V0 = 67.1758 in [57.7517, 73.4262]; Li2O V0 = 99.0638 in "
        f"[86.7585, 110.3058]. Measured outside: supplied LiF at a = 4.30 A gives V0 = "
        f"67.2111 against [70.3427, 89.4346], a -5.45 % rescale to a volume the scan never "
        f"touched")

    a_error = 100.0 * (a0 - a_ref) / a_ref if a_ref else float("nan")
    if a_ref is None:
        lattice = {
            "name": "lattice_constant_matches_the_measured_one",
            "kind": "physical", "status": "not_applicable",
            "detail": (
                f"a0 = {a0:.4f} A computed, but no measured lattice constant is on file "
                f"for {name}, so there is nothing to compare it against. This run "
                f"therefore carries one fewer external check than a tabulated material "
                f"does -- rank on the observable and filter on failed gates, never on how "
                f"many gates passed, because that metric rewards being novel"),
        }
    else:
        lattice = gate(
            "lattice_constant_matches_the_measured_one", "physical",
            abs(a_error) <= 3.0,
            f"a0 = {a0:.4f} A against a measured {a_ref:.4f} A, {a_error:+.2f} %, computed "
            f"with {tier['potential']}. THIS IS THE REFERENCE GATE: the only external check "
            f"here that does not rest on another calculation. Measured on LiF against "
            f"Wyckoff 1998's 4.0264 A, UMA-S-1p1 `omat` gives 4.0651 A (+0.96 %) and "
            f"SevenNet-0 gives 4.0862 A (+1.48 %); both pass the 3 % window and they differ "
            f"from each other by 0.0211 A. A potential that has the wrong cell size has the "
            f"wrong ion-ion distances and therefore the wrong barrier")

    if b_ref is None:
        modulus = {"name": "bulk_modulus_is_the_right_size", "kind": "numerical",
                   "status": "not_applicable",
                   "detail": f"B0 = {b0:.1f} GPa computed with {tier['potential']}; no "
                             f"measured modulus is on file for {name}. Reported as a "
                             f"diagnostic only"}
    else:
        b_error = 100.0 * (b0 - b_ref) / b_ref
        modulus = {
            "name": "bulk_modulus_is_the_right_size", "kind": "numerical",
            "status": "passed" if abs(b_error) <= 25.0 else "warning",
            "detail": (
                f"B0 = {b0:.1f} GPa against a measured {b_ref:.1f} GPa, {b_error:+.1f} %, "
                f"computed with {tier['potential']}. This is a diagnostic, not a decision "
                f"input: the fitted modulus depends on the strain span and the number of "
                f"points, and an independent reproduction of this scan with a different "
                f"span differed by 12 %. It never fails the run: a modulus is not on the "
                f"path from a barrier to a ranking. Measured on LiF against 69.8 GPa, "
                f"UMA-S-1p1 gives 68.04 GPa (-2.52 %) and SevenNet-0 gives 53.02 GPa "
                f"(-24.05 %). BOTH PASS: SevenNet-0 sits one percentage point inside the "
                f"window, close enough that a different strain span could move it across, "
                f"and it would still be a warning and not a failure. The potential with "
                f"the better barrier is not necessarily the one with the better "
                f"elasticity, which is why the interval is the spread between them rather "
                f"than a claim about either"),
        }
    return [lattice, modulus, window_gate] + barrier_gates


def _tier_diagnostics(tier):
    """Everything a reader needs to reproduce one tier, and nothing that is an object."""
    if tier is None:
        return None
    keep = ("ok", "note", "potential", "potential_code", "eos_ran", "eos_fit_failed",
            "eos_fit_error", "relaxed_scale", "a0",
            "scanned_volume_window", "v0_inside_scanned_window",
            "bulk_modulus_gpa", "v0", "e0", "volumes", "energies", "formula_units",
            "supercell_atom_count", "defective_atom_count", "in_cell_neighbour_count",
            "hop_distance", "shortest_translation", "hop_is_image_degenerate",
            "e_initial", "e_final", "endpoint_gap", "endpoint_steps", "endpoint_fmax",
            "vacancy_site", "hopping_site", "relative_band", "rises", "falls",
            "saddle_index", "single_hump", "neb_residual", "neb_steps", "landing_error",
            "travelled", "landed_where_aimed", "interior_maximum", "barrier",
            "barrier_definition", "split_ran", "valley_index", "e_intermediate",
            "intermediate_collapsed", "intermediate_from_start",
            "intermediate_from_target", "saddle_a", "saddle_b", "basin", "barrier_leg_a",
            "barrier_leg_b", "leg_a_band", "leg_b_band", "leg_a_residual",
            "leg_b_residual", "leg_a_steps", "leg_b_steps", "leg_a_single_hump",
            "leg_b_single_hump", "intermediate_below_both_saddles")
    out = {}
    for key in keep:
        if key in tier:
            value = tier[key]
            if isinstance(value, np.ndarray):
                value = [float(v) for v in np.ravel(value)]
            out[key] = value
    return sanitize(out)


if __name__ == "__main__":
    guard_main(body)
