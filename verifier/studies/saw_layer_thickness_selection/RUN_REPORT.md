# Run report: saw_layer_thickness_selection

Engine applied: `saw_layered_dispersion` (not yet in `src/engines.py`; see "How these runs
were made" below). Study opened and run 2026-09-26; all 39 records REGENERATED 2026-09-26
against the engine's round-3 build, all passing `contract.verify`.

## What was asked

A Rayleigh-mode SAW delay line committed to silicon (001), [100] propagation and one mask
with an 8.000 um interdigital period. Bare, that mask sits near 615 MHz
(v = 4918.913175 m/s). The declared retuning target is 4000.000 m/s = 8.000 um x 500.0 MHz.
Which film, and how thick, and how tightly must the thickness be held?

## Legs, in the order they ran

| leg | what | records | wall clock |
|-----|------|---------|-----------|
| A `results/A_reachability/` | coarse f*h map, 5 films x 3-5 points | 23 | ~14 min, 6-way |
| B `results/B_target_solve/` | secant onto the 4000.000 m/s target, 3-4 runs per film | 5 published | ~6 min |
| C `results/C_thickness_sensitivity/` | the pre-registered 0.9 / 1.1 stencil per finalist | 6 | ~4 min |
| D `results/D_independent_validation/` | selected point, deeper SAFE truncation and finer mesh | 1 | ~4 min |
| E `results/E_boundary/` | PMMA at the target, the same PMMA request at 6000 points / 24 rungs, azimuth 30, azimuth 45 | 4 | ~3 min |

The leg counts add to 39, which is the number of records in `results/`, and they were counted
from the directory in round 4 rather than carried forward: 23 + 5 + 6 + 1 + 4. The E row said
3 until round 4 and listed three cases, because `E_boundary/PMMA_dense_probe.json` was added
after that table was written; the table now counts it.

Leg A also produced three `inconclusive` and one `out_of_scope` result, all retained: gold
at f*h = 400, PMMA at 600 and 1200 (the slow-film refusals), and diamond at f*h = 2000. The
verdict census over all 39, counted in round 4: 32 `supported` (19 in A, 5 in B, 6 in C, 1 in
D, 1 in E), 5 `inconclusive` (3 in A, 2 in E) and 2 `out_of_scope` (1 in A, 1 in E). Wall
clocks in the table are the original batch.

Secant convergence onto the target (leg B, three iterations per film):

    fused silica  1308      -> 3994.291794   1301.2  -> 4000.104216   1301.32 -> 4000.001453
    aluminium     1004      -> 3998.375899   1002.5  -> 4000.790560   1002.99 -> 4000.002365
    gold            62.5    -> 3986.038809     61.56 -> 3999.757007     61.543 -> 4000.005529
    PMMA           400 (refused)  375 (refused)  363 (refused)  355 -> 4078.615521 (supported)

## Result

Selected: FUSED SILICA, 2602.640 nm at 500.0 MHz (f*h = 1301.32 m/s), phase velocity
4000.001453 m/s +/- 0.012473 m/s (the engine's own two-solver interval, 3.118e-06 relative),
0.0015 m/s from the declared target. Thickness budget for a 0.1 % frequency error: 9.453 nm.

Shortlist, pre-registered criterion order: gold (S = 0.224002, 123.086 nm), fused silica
(0.274264, 2602.640 nm), aluminium (0.399067, 2005.980 nm). Not a tie -- the closest pair is
374x the propagated interval apart. The selection does NOT follow that order; see
`FINDINGS/F3`.

Removed: diamond (raises the velocity to 5608.255772 m/s; sign control), PMMA (engine refuses
the run at the target; `FINDINGS/F1`), zinc oxide (excluded before the first job;
`FINDINGS/F5`).

## How these runs were made

`saw_layered_dispersion` cannot be in `src/engines.py` until a study uses it, and this is
that study. Every record is produced by importing the registry fragment and assigning its
`ENTRY` into `engines.ENGINES` IN-PROCESS, **before `src/lane.py` is imported** -- which is
literally the order of the four lines, and it is the whole subject of "Record ordering" below:

    frag = load("saw_frag", LANE + "/_registry_fragments/saw_layered_dispersion.py")
    import engines
    engines.ENGINES["saw_layered_dispersion"] = dict(frag.ENTRY)   # BEFORE the lane import
    import lane
    rec = lane.run_one("saw_layered_dispersion", supplied, timeout=1800)

so the resolved requests, envelope gates, scope and exclusions in every record are the
fragment's own, and `src/lane.py`, `src/contract.py` and `src/engines.py` are read and never
written. (An earlier revision of this section described a COPY of `src/engines.py` in a
scratch directory; there is no copy -- the assignment above is the whole mechanism. An earlier
revision ALSO printed `import engines, lane` under the words "before src/lane.py is imported",
i.e. a snippet that imported the lane FIRST and contradicted the sentence above it. Round 4
made the sentence true rather than softening it: every record in this directory was rebuilt
with the assignment ahead of the lane import, and the regeneration script asserts that 25 of
the engine's parameters reached `lane.ENGINE_PARAM_UNITS` before it runs a single request.)
The real `src/`, `workers/`, `golden_cases/` and `studies/index.json` were not modified by
this study. Once the engine is merged, the same requests run with
`python3 -B src/lane.py run --engine saw_layered_dispersion --params '{...}'`.

ROUND-3 REGENERATION, AND WHY EVERY HASH IN THIS DIRECTORY MOVED. The engine's third fix
round changed a default (`love_limit_tolerance` 1e-04 -> 1e-06), declared two bars that had
been bare literals (`scan_density_shift_tolerance`, `zero_thickness_limit_tolerance`), and
rewrote several gate detail strings and two `ENTRY['exclusions']` entries. `result_sha256`
covers gates and `model_validity`, and `model_validity` embeds the ENTRY's scope and
exclusions, so ALL 39 records had to be rebuilt -- not because a number moved but because the
record text did. Each one was replayed through `src/lane.py run_one` with its OWN
`request['supplied']`. Measured, per record, 2575 s of
compute in all: **0 of 39 verdicts moved, 0 of 39 observable values moved (bit-for-bit), 0 of
39 published half-widths moved; all 39 `result_sha256` moved, all 39 `request_sha256` moved,
all 39 `gate_summary` moved.** `request_sha256` moved because the RESOLVED request gained the
two newly declared parameters and `love_limit_tolerance`'s default changed; `gate_summary`
moved because each declared parameter adds one envelope gate, so the 31 clean records now read
49 passed / 0 failed / 2 not_applicable out of 51; `result_sha256` moved for both of those
plus the rewritten gate details and exclusions. `contract.verify()` passes on all 39. There is no longer a pre-edit and a
post-edit half of `results/`: `tools/verify_saw_selection.py` check 11 now asserts that every
record carries the round-3 resolved bars (`love_limit_tolerance` 1e-06,
`scan_density_shift_tolerance` 1e-07, `zero_thickness_limit_tolerance` 1e-03,
`own_case_closed_form_tolerance` 1e-06), which no earlier build of this engine produces.

Pinned across every candidate, fixed before the first job ran: `velocity_scan_points` 3000
and `tracking_steps` 10 (raised from the 1200 / 6 defaults because the engine's review
measured that a slow heavy layer near a branch crossing needs about 3000 points). Everything
else is the registry default except in leg D, where the change IS the test.

## Reproducing the analysis without the engine

    python3 -B tools/build_frontier.py      # outputs/layer_thickness_frontier.json
    python3 -B tools/build_decision.py      # outputs/decision.json
    python3 -B tools/verify_saw_selection.py   # the registered verification, exit 0

The verification was mutation-tested, not just run: tampering the selected thickness (with
and without re-stamping `decision_sha256`), sneaking a code-5 record into `results/`,
flipping `is_a_tie` to true, moving the azimuth-45 record onto the decision path, editing a
record's velocity and re-stamping its own `result_sha256`, and altering one evidence item's
`application_input_bindings` were all caught, each with a named failing check.

## Cross-build check, round 3

An earlier revision of this section reported that three requests re-emitted the IDENTICAL
`result_sha256` across two engine builds. That is no longer what happened and the claim is
withdrawn: round 3 edited gate detail text and `ENTRY['exclusions']`, both of which are inside
the hash, so EVERY `result_sha256` in this directory changed. What is preserved, and what was
measured record by record, is the physics: 0 of 39 verdicts, 0 of 39
velocities and 0 of 39 half-widths moved across the regeneration, which is the statement that
matters for this selection. The full per-record accounting is in
`outputs/decision.json::provenance.cross_build_check`. The one record whose verdict changed
under an EARLIER edit is the azimuth-45 boundary record; round 3 re-measured that flip as a
controlled one-clause mutation instead of a build comparison, and `FINDINGS/F2` carries it.

`outputs/decision.json` carries both build hashes under `provenance`: the one the records were
produced against, written down in `tools/build_decision.py`, and the one present when the
decision document was built, hashed at build time. After the round-3 regeneration those two
are the same build, which is the point of regenerating rather than annotating.

One wrinkle in that hash, stated rather than papered over: the worker's MODULE DOCSTRING was
still being corrected while the 39-record replay ran, so about the first half of the records
came out of a worker whose prose differed from the sha256 written down. That prose cannot
reach a record -- every such edit is inside the module docstring (the `ast` Constant at lines
2-529) and the file contains zero references to `__doc__` -- and it was checked by replay, not
by argument: seven records spanning the A, B, C and E legs, three of them written BEFORE those
edits, were re-run under the FINAL on-disk worker and every one re-emitted a BIT-IDENTICAL
`result_sha256`. The hash recorded is the build that reproduces every record here.
