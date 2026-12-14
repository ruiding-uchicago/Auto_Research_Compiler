# RUN REPORT -- migration_barrier_potential_agreement

Engine under application: `uma_solid_migration_v2`, which is NOT in `src/engines.py` and
cannot be until this study exists, because `studies/portfolio.py` refuses a registry in
which any engine has no application evidence.

Code that produced every record here:

    Li_in_LiF    worker 75502f4a9aba -> 75502f4a9aba   changed during the run: nothing
    Li_in_Li2O   worker 75502f4a9aba -> 75502f4a9aba   changed during the run: nothing
    Li_in_LiCl   worker 75502f4a9aba -> 75502f4a9aba   changed during the run: nothing
    Li_in_Li2S   worker 75502f4a9aba -> 75502f4a9aba   changed during the run: nothing
    Na_in_NaF    worker 75502f4a9aba -> 75502f4a9aba   changed during the run: nothing
    Na_in_NaCl   worker 75502f4a9aba -> 75502f4a9aba   changed during the run: nothing

THE CODE IS PINNED FOR THE RECORDS ON DISK, AND IT WAS NOT IN THE TWO EARLIER ROUNDS. In
rounds 1 and 2 `workers/uma_solid_migration_v2.py` and
`_registry_fragments/uma_solid_migration_v2.py` were being edited by other agents throughout,
and in round 2 BOTH changed while EVERY run was in flight, so `code_changed_during_the_run`
was non-empty on all seven sidecars and no record could be attributed to one version of the
engine. The round-3 regeneration was launched only after every edit to both files was
complete -- one earlier round-3 batch was KILLED mid-flight for exactly this reason when a
docstring edit landed under it -- and `code_changed_during_the_run` is EMPTY on all seven
sidecars above. Count the distinct worker sha256 values in the table: 1,
where round 2 had several. Each sidecar hashes the worker, the registry fragment,
src/contract.py, src/lane.py and src/engines.py immediately before and immediately after its
run; read them, do not take this paragraph for it.

## What the round-3 change did to every hash, measured per record

Round 3 ADDED a gate (`the_barrier_is_near_the_published_range`) and REWROTE the engine
ENTRY's `scope` and `exclusions`. `gates` and `model_validity` are both inside the digest and
`src/contract.py` `HASH_EXCLUDES` covers neither, so every stored `result_sha256` had to move.
That is an argument; below is the measurement, one row per record, from
`results/ROUND3_HASH_ACCOUNTING.json` (written by `tools/round3_hash_accounting.py` against a
copy of the round-2 records):

    Li_in_LiF_run_check_0      7118107a30c3 -> dcce6dc4d681   gates 37 -> 38   verdict supported -> supported   value moved: false   half-width moved: false
    Li_in_LiF                  91c16e0464fd -> fa02fad808e4   gates 38 -> 39   verdict supported -> supported   value moved: false   half-width moved: false
    Li_in_Li2O                 a67fb9bdbc3b -> d507e344c0fc   gates 38 -> 39   verdict supported -> supported   value moved: false   half-width moved: false
    Li_in_LiCl                 0a63b9c9ae20 -> e81fdf60e375   gates 38 -> 39   verdict supported -> supported   value moved: false   half-width moved: false
    Li_in_Li2S                 a1a5fe01da45 -> 1d16ab75d738   gates 38 -> 39   verdict supported -> supported   value moved: false   half-width moved: false
    Na_in_NaF                  84f1ecf30bbd -> 70a9d14b8ab3   gates 38 -> 39   verdict supported -> supported   value moved: false   half-width moved: false
    Na_in_NaCl                 d1eaabeda35c -> 46820d8c5d83   gates 38 -> 39   verdict supported -> supported   value moved: false   half-width moved: false

All 7 `result_sha256` moved. 0 `request_sha256` moved, which is the control: every record was replayed with its own `request['supplied']`, so an unchanged request hash is what says the comparison is between two runs of the SAME question. 0 verdicts moved, 0 values moved and 0 half-widths moved -- so the selection is the same selection, and it is the gate list and the model-validity text that changed. `contract.verify()` is True on 7/7 of the regenerated records, and `the_barrier_is_near_the_published_range` is present on 7/7 where before it was on none.

WHAT MAKES THE TIER STILL READABLE is that the observable did not move. Every barrier
reproduced BIT FOR BIT across three independent rounds spanning at least four worker
versions, including across the patch that rewrote the equation-of-state guard --
Li_in_LiF 0.67462158203125 eV and Na_in_NaCl 0.6586074829101562 eV identical to the last
digit each time. That is evidence the churn did not touch this code path; it is not a
substitute for pinning it. Before the tier is relied on, re-run `tools/run_pair.py` against
the merged worker and check the barriers still match -- about 15 minutes for all six in
parallel. The gap is in the contract, not in this study: `request` hashes the parameters, so
a `physroute.candidate_result.v2` record is not reproducible from its own contents when the
worker can change under it.

## What was asked

One request per declared pair, identical apart from `material_code` and the supplied
structure:

    run_check_potential 1     the point of the study: the whole recipe on UMA-S-1p1 (omat)
                             and again on SevenNet-0, one process, one cell, and the spread
                             between the two barriers as the published interval
    cell_mode           0     keeps `lattice_constant_matches_the_measured_one` alive, which
                             cell_mode=1 silences
    supercell           2,2,2  v1's reference cell, so LiF can be diffed against v1
    neb_image_count     5     the declared floor; odd, so one image sits on the mirror plane
    split_double_hump   0     its success path has never executed anywhere
    supercell_atom_ceiling 300
    potential_code      0     UMA published, SevenNet-0 as the check tier

`tools/verify_agreement.py` FAILS if any parameter other than `material_code` differs
between records, because a tier that compares pairs is meaningless if the pairs were not
asked the same question.

## Pre-flight: the equation-of-state leg alone, all six pairs, both potentials

Seven single-point energies per combination, run before any band was committed, because the
engine's own exclusions said a SUPPLIED structure at cell_mode=0 was not established to
produce anything. `tools/probe_pair_eos.py`:

    Li_in_LiF    UMA-S-1p1 (omat)   a0 4.0651  err +0.961 %  B0   68.04 GPa  V0 in window true
    Li_in_LiF    SevenNet-0         a0 4.0862  err +1.485 %  B0   53.02 GPa  V0 in window true
    Li_in_Li2O   UMA-S-1p1 (omat)   a0 4.6271  err +0.340 %  B0   82.59 GPa  V0 in window true
    Li_in_Li2O   SevenNet-0         a0 4.6577  err +1.005 %  B0   72.63 GPa  V0 in window true
    Li_in_LiCl   UMA-S-1p1 (omat)   a0 5.1497  err +0.393 %  B0   31.63 GPa  V0 in window true
    Li_in_LiCl   SevenNet-0         a0 5.1374  err +0.154 %  B0   40.51 GPa  V0 in window true
    Li_in_Li2S   UMA-S-1p1 (omat)   a0 5.6982  err -0.307 %  B0   40.74 GPa  V0 in window true
    Li_in_Li2S   SevenNet-0         a0 5.7201  err +0.075 %  B0   32.85 GPa  V0 in window true
    Na_in_NaF    UMA-S-1p1 (omat)   a0 4.7009  err +1.439 %  B0   45.97 GPa  V0 in window true
    Na_in_NaF    SevenNet-0         a0 4.6948  err +1.307 %  B0   47.60 GPa  V0 in window true
    Na_in_NaCl   UMA-S-1p1 (omat)   a0 5.6920  err +0.918 %  B0   23.82 GPa  V0 in window true
    Na_in_NaCl   SevenNet-0         a0 5.6901  err +0.884 %  B0   24.56 GPa  V0 in window true

Twelve for twelve converged, with V0 inside the scanned window and a0 within 1.5 % of the
measured lattice constant. See FINDINGS/D4.

## The measured tier

    pair          UMA E_mig  7net E_mig    spread  decades     hop  atoms      a0    err %      B0   wall s
    Na_in_NaCl     0.6586    0.6521    0.0065    0.11  4.0248    63   5.6920  +0.918   23.82   249.1
    Li_in_Li2O     0.2355    0.2123    0.0232    0.39  2.3135    95   4.6271  +0.340   82.59   693.1
    Li_in_Li2S     0.3181    0.2893    0.0287    0.48  2.8491    95   5.6982  -0.307   40.74   389.0
    Na_in_NaF      0.7793    0.7431    0.0362    0.61  3.3240    63   4.7009  +1.439   45.97   433.5
    Li_in_LiCl     0.4949    0.5794    0.0845    1.42  3.6414    63   5.1497  +0.393   31.63   355.9
    Li_in_LiF      0.6746    0.5360    0.1386    2.34  2.8745    63   4.0651  +0.961   68.04   500.7

`decades` is the spread times the engine's own 16.87 decades of conductivity per eV at
298.15 K. `atoms` is the defective supercell the band was run on. `a0`, `err %` and `B0` are
the PUBLISHED tier's (UMA's).

Tier boundaries, both taken from the engine's own arithmetic and not from an assumed
accuracy bar: A if spread <= 0.10 eV, B if <= 0.25 eV, C above. 0.25 eV is where the engine
itself warns; 0.10 eV is a third of the 0.3 eV difference the engine names as the unit a
barrier ranking must resolve.

RESULT: Li_in_Li2O, Li_in_Li2S, Li_in_LiCl, Na_in_NaCl, Na_in_NaF in tier A;
Li_in_LiF in
tier B; tier C empty; nothing excluded. Every declared pair returned `supported` with a
two-potential interval.

THE ONE PAIR THAT MISSED TIER A IS THE ENGINE'S OWN REFERENCE CASE, and the sodium transfer
probe has the tightest spread of all six -- the reverse of the expectation on both axes. See
FINDINGS/D5.

AND TWO OF THE SIX TIER ASSIGNMENTS ARE PUBLISHED AS TIES, not one. The discretization
contribution is unmeasured here and everywhere for these pairs, and the only published number
for its size is v1's own ISOTROPIC (2,2,2)->(3,3,3) difference on LiF, 0.042 eV. Li_in_LiF
misses the 0.10 eV ceiling by 0.0386 eV, which is smaller than that; and Li_in_LiCl at
0.0845 eV would be tier B at 0.0845 + 0.042 = 0.1265 eV. Both carry
`tier_is_resolved_against_that_error = false`. The other four hold under 0.042 eV in both
directions.

## Gates

    Na_in_NaCl   passed 35  failed 0  warning 1  not_applicable 3   escalation_required true
    Li_in_Li2O   passed 37  failed 0  warning 1  not_applicable 1   escalation_required true
    Li_in_Li2S   passed 35  failed 0  warning 1  not_applicable 3   escalation_required true
    Na_in_NaF    passed 35  failed 0  warning 1  not_applicable 3   escalation_required true
    Li_in_LiCl   passed 35  failed 0  warning 1  not_applicable 3   escalation_required true
    Li_in_LiF    passed 37  failed 0  warning 1  not_applicable 1   escalation_required true

Every record carries `escalation_required = true`, and every one of them should. Three causes
since round 3, all honest. `the_conductivity_is_dominated_by_an_assumed_vacancy_fraction` is a
`warning` on every run of this engine by design. On the four supplied hosts
`bulk_modulus_is_the_right_size` is `not_applicable` because no measured modulus was supplied
with the artifact -- the moduli were MEASURED by the pre-flight and deliberately not written
into the artifacts, because quoting a literature modulus from memory to turn a flag green is
the failure this lane exists to prevent. And on those same four hosts the gate restored in
round 3, `the_barrier_is_near_the_published_range`, is `not_applicable` too, because
`reference_barrier` was not supplied either. That third abstention adds NOTHING to the flag,
measured: rebuilding the same gate list through `contract.build_result` with and without that
name in `contract.INAPPLICABLE_BY_DESIGN` gives `escalation_required = true` either way, so no
shared-file edit is requested for it. On the two prototype pairs the gate is live and PASSES --
which is the one thing no record in the earlier rounds of this study could say.

## Bands

    Na_in_NaCl   [0.0, 0.309, 0.6586, 0.309, 0.0]   NEB  32 steps, residual 0.0301 eV/A, endpoint gap 0.00002 eV
    Li_in_Li2O   [0.0, 0.1286, 0.2355, 0.1286, 0.0]   NEB  25 steps, residual 0.0380 eV/A, endpoint gap 0.00000 eV
    Li_in_Li2S   [0.0, 0.1725, 0.3181, 0.1725, 0.0]   NEB  15 steps, residual 0.0489 eV/A, endpoint gap 0.00002 eV
    Na_in_NaF    [0.0, 0.3794, 0.7793, 0.3795, 0.0]   NEB  28 steps, residual 0.0331 eV/A, endpoint gap 0.00003 eV
    Li_in_LiCl   [0.0, 0.2103, 0.4949, 0.2103, 0.0]   NEB  30 steps, residual 0.0471 eV/A, endpoint gap 0.00001 eV
    Li_in_LiF    [0.0, 0.2997, 0.6746, 0.2997, 0.0]   NEB  27 steps, residual 0.0350 eV/A, endpoint gap 0.00000 eV

All six are single-humped with the saddle on the mirror image, so `split_double_hump` never
had to be considered and no record here exercises the split's unexecuted success path.

## The single-potential control

Same pair, same cell, same band, `run_check_potential = 0`:

    E_mig = 0.674622 eV
    uncertainty kind = not_established
    verdict = supported
    wall clock = 412.8 s
    worker sha256 = 75502f4a9aba6adc... before,
                    75502f4a9aba6adc... after

It is registered as the study's NEGATIVE CONTROL because it is the counterfactual for the
selection method: the quantity the tier is cut on does not exist in a single-potential
record, so no tier can be cut from one. The engine says this itself -- "a barrier with no
interval cannot be compared to another barrier with no interval" -- and this record is that
sentence measured.

## The cost claim, measured

The engine's docstring and its registry fragment both say a band is "a serial CPU job of
order an hour", that `run_check_potential = 1` doubles it, and that "the lane cannot run two
of these at once". Measured on a 16-core machine: a single-potential band is
413 s, a two-potential run is
249-693 s, each process sits at
roughly one core, and seven ran side by side with no contention. The cost claim is wrong by
about a factor of five per run and a factor of thirty in aggregate, and it is the argument
that justified shipping v2 with the sentence "NO CONVERGED BAND HAS BEEN RUN FOR THIS
VERSION" in its own exclusions. This study ran the first ones.

## Tools

    tools/pairs.py                   the declared pair set and its citations; closed before
                                     the first band ran
    tools/run_pair.py                injects the registry fragment's ENTRY into
                                     engines.ENGINES in memory and calls lane.run_one;
                                     writes the record and its provenance sidecar. Nothing
                                     under src/ is written
    tools/probe_pair_eos.py          the pre-flight equation-of-state leg
    tools/probe_eos_guard.py         the five E(V) curves of FINDINGS/D2, re-run in round 3
    tools/build_decision.py          assembles outputs/decision.json from the records
    tools/build_registry_fragment.py emits _registry_fragments/<study>.study.py
    tools/build_run_report.py        emits this file
    tools/verify_agreement.py        re-derives the tier from the records and fails on any
                                     disagreement with the decision -- the registered
                                     verification command
    tools/mutate_and_recheck.py      mutation-tests the verifier against copies of the study
    tools/check_portfolio_contract.py runs the REAL portfolio.validate() against this study
                                     alone, with the engine injected, before the merge

## Findings

    FINDINGS/D1  the engine's first converged band, and the cost claim
    FINDINGS/D2  the equation-of-state guard stopped at the fit call: half fixed upstream
                 while this study ran, and the surviving half -- a fit converging at a
                 MAXIMUM of E(V) publishing a barrier because nothing checked the sign of
                 B0 -- was CLOSED in round 3. The round-3 addendum in that file carries the
                 end-to-end paired run that proves it
    FINDINGS/D3  `the_barrier_is_near_the_published_range` existed in v1, did not exist in
                 v2, and v2's docstring said it was unchanged. RESTORED in round 3, grading
                 both potentials as this finding asked; the round-3 addendum carries what
                 the restored gate is and is not worth, measured
    FINDINGS/D4  a supplied CUBIC cell does fit at cell_mode=0; the unestablished case is
                 cell SHAPE
    FINDINGS/D5  the engine's own reference case, LiF, is the pair the two potentials agree
                 on LEAST, and the sodium transfer probe is the pair they agree on most --
                 the reverse of the expectation on both axes, and the one tier-boundary
                 crossing in the study is inside an unmeasured error
