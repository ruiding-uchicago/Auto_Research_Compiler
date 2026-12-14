# slab_waveguide_thickness_window — run report

The application study for the engine `slab_mode_eigengate`. It selects a film thickness and
a grating period for the l = 0 TM volume-confined branch of a hBN-like hyperbolic slab at
12.5 µm, and it publishes the window that thickness had to be chosen from.

## What was actually run

29 records under `results/`, every one of them a real `lane.run_one` call on
`slab_mode_eigengate` with a pinned request, saved as the full
`physroute.candidate_result.v2` contract record. Nothing in `outputs/decision.json` is
interpolated, fitted or hand-entered: every numeric field that is not a declared input is
computed from those records by the assembler, and `tools/verify_window.py` recomputes all of
them from the same records and exits non-zero if any disagrees.

The engine was not yet in `src/engines.py` when these were produced — it cannot be until
this study exists — so the runs went through the real `src/lane.py` driver with the engine's
own `_registry_fragments/slab_mode_eigengate.py` ENTRY inserted into `engines.ENGINES`
*before* `lane` was imported, so that every module-level table the lane derives from the
registry (`ENGINE_PARAM_UNITS`, the PhysLite unit map) was built with this engine present,
exactly as it will be after the merge. No shared lane file was edited.

| group | records | what they establish |
|---|---|---|
| the selection | W01 (175 nm, selected), W02/W03 (±10 % tolerance ends), W04 (runner-up) | the operating point, its grating period, and the band the coupler must cover |
| the ranked ladder | W15–W22 (225–725 nm) | the ranking, resolved by the engine's own half-widths to ≥ 6.2e+05 |
| the lower edge | W05 (144 nm), W23 (148 nm), W24 (150 nm) | the declared 500 nm grating floor crossed in both directions |
| the upper edge | W06 (730 nm), W27 (731 nm), W07 (733 nm), W26 (730 nm at 20000 scan points) | one root inside, two roots 1 nm out, interval 1.2e-07 → 3.4e-01 relative, and the edge unmoved by scan refinement |
| the tie | W09 (1000 nm), W25 (1100 nm), W08 (1148 nm) | overlapping published intervals in the fold-pair band |
| independent validation | W10 (765.687 nm), W26 | the exact closed-form inversion recovered to 1.5e-13, and the volume-confined member of the pair taken rather than the back-bent one |
| negative controls | W11 (1149 nm), W12 (1200 nm), W13 (600 nm at default steps), W14 (1148 nm, scan pinned only) | the fold refusal, and the two runs that show the pinned numerics are load-bearing |
| material sweep | W28 (ε_z = −2.85), W29 (ε_z = −3.15) | the dominant uncertainty is the permittivity, measured at 5.5e+06 published half-widths |

## The two things this study found that it did not set out to find

1. **The usable window's upper edge is 418 nm below the fold.** The first pass took the
   window to 1148 nm, the last thickness the engine answers. Above the closed-form pair
   onset at 730.028209291055 nm the engine's *published interval* jumps from 1.22e-07 to
   3.4e-01 relative while its root-tolerance ladder stays at 1e-07: the widening is onto the
   second, back-bent root of the same branch with the same node count, which the independent
   tangent-form enumerator finds and which nothing but the continuation path separates from
   the first. That is the engine stating that the value it returns there is fixed by the
   tracker and not by the physics, and it is the reason H2 closes the window at 730 nm.

2. **The engine's default continuation is not enough for this design at all.** At
   `continuation_steps = 48` the step guard fails for every thickness from 600 nm up, so the
   first sweep produced no usable number above 600 nm — and the number it *would* have
   printed is the same one the pinned run publishes (W13 against W20, identical to 1e-12).
   The near-fold case needs `continuation_steps = 400` **and** `branch_scan_points = 6000`,
   which is the independent reviewer's measurement; W14 keeps the half-pinned failure on
   file.

## Reproducing it

```
lane_python -B tools/verify_window.py            # 74 checks, no engine run, ~3 s
lane_python -B tools/verify_window.py --rerun    # also re-runs the selected design
lane_python -B tools/assemble_decision.py        # rebuilds outputs/decision.json
lane_python -B tools/produce_records.py          # re-runs all 29 cases, one engine version
lane_python -B tools/premerge_check.py           # dry-runs the portfolio merge
```

`tools/premerge_check.py` is the check the serial merge step should want: it injects the
engine's ENTRY into `engines.ENGINES`, appends this study to `portfolio.POSITIVE_STUDIES`,
writes a merged `index.json` **to a temp directory rather than to the lane**, and runs both
`studies/verify.py`'s index schema check and `studies/portfolio.py`'s `validate()` against
it. Result today: the index is accepted, `validate()` passes, 41 of 41 registered engines
carry application evidence, and `slab_mode_eigengate` has 25 supported coverage rows from
this study.

`outputs/decision.json` is generated, not typed. `outputs/decision.body.json` holds the
prose, the declared inputs (wavelength, permittivities, the 500 nm grating floor, the ±10 %
tolerance) and the role-and-relevance sentence for each record; `tools/assemble_decision.py`
fills in every number from the records — the selected index and interval, the tolerance-band
indices, the periods, the whole ranked shortlist, the measured ratios, the evidence hashes,
the engine provenance and the document hash. `tools/verify_window.py` then recomputes all of
it independently, which is the only reason the generator is allowed to exist.

The tool was reviewed by mutation rather than by reading. Six tampered decisions, each
re-stamped with a recomputed `decision_sha256` so the hash check alone would not catch them:

| mutation | caught by |
|---|---|
| the published index nudged to 21.12 | `published index is the record's observable` |
| the window's upper edge moved to the fold at 1148 nm | `the closed-form pair onset is the published upper edge` |
| a fold-band thickness promoted into the ranked shortlist | six checks, including `every shortlist candidate satisfies H2` and `no fold-band thickness appears in the ranked shortlist` |
| a record file edited and its own `result_sha256` recomputed | `every evidence sha256 matches the file bytes`, plus five downstream |
| the window's lower edge widened from 164.46 nm to 100 nm | `the published lower edge is that thickness divided by 0.9` |
| the selected design swapped for the thinner, inadmissible 144 nm run | eight checks, including `the selected thickness is inside the published window` |

## Concurrent engine edits during this session — read this before re-running

`workers/slab_mode_eigengate.py` was being edited by another agent while this study was
being produced: **four different versions of that file were seen inside one hour**. One of
them was a partially applied refactor of the finite-difference box sizing that left
`NameError: name 'fd_box_cells' is not defined`, which made `--rerun` fail for reasons that
had nothing to do with this study.

The records here were produced against the worker whose sha256 is in
`outputs/PRODUCTION_PROVENANCE.json`, written by the production run's own guard and copied
into `outputs/decision.json` under `engine_provenance`. That sidecar exists because the first
version of the assembler hashed the worker *at assembly time*, which on this lane is a
different moment and was a different version — the first decision document recorded
`959dda9b…`, the bytes present when the document was built, not the bytes that produced the
records. `tools/verify_window.py` checks that the decision's hash is the sidecar's, prints
whether the file on disk still matches, and does **not** fail if it does not, because pinning
a study to an engine's bytes would turn a hash into a prohibition on improving the engine.

What was checked across those versions: the selected design's published index,
21.116132134763248, came back identical to all sixteen digits under three different worker
versions, and `--rerun` reproduced it again against a fourth (`b58de859…`). Every other index
in the study was identical across versions too. The refactor touched the
finite-difference reference leg — a gate, not the published observable — and what did move
was the eighth significant figure of a few published half-widths (the widening target comes
from the independent enumerator) plus the gate count on a clean run, 48 → 49. No
statement in this study is made to finer than four significant figures, so nothing in it
moved; the two places the gate count appears were corrected to 49.

**All 29 records in this directory were regenerated in one pass against a single worker
version**, `8494ce8a3ea44a3adf03456b3697229b836e50758db0a236d1c16990c56a8466`, by a driver
that re-hashed the worker file after every case and would have aborted without writing
anything had it changed mid-run. That hash is recorded in `outputs/decision.json` under
`engine_provenance` and `verify_window.py` reports on it. An earlier attempt at the same
regeneration is worth recording as a warning: it ran while the worker was mid-edit and
overwrote nine good records with `inconclusive` ones carrying no value at all. They were
re-run. If the engine's dispersion relation itself is ever touched, `--rerun` is the check
that matters and the records must be regenerated — against a worker that imports.

## The third-round regeneration, and why it was necessary even though no number moved

These records were previously produced against worker
`23e338779b454686b340ed0ddb1eff05663b89348714a97fb7a65a9481e97473`. The engine's third fix
round changed no physics, but it changed two things that `src/contract.py` HASHES: the detail
text of the gate `the_independent_enumeration_reproduces_the_branch_ladder`, and
`ENTRY['scope']` / `ENTRY['exclusions']`, which every record embeds under `model_validity`.
`HASH_EXCLUDES` covers only `duration_seconds`, `result_sha256`, `hash_excludes`, `case_id`,
`case_title`, `case_scenario`, `case_source`, `case_expectation` and `worker_stderr_tail`, so
both of those necessarily move `result_sha256`. The previous round's registry fragment told a
merger that "none of its hashes is disturbed and nothing under studies/ needs regenerating";
that conclusion was false and this section records what was actually measured instead.

MEASURED, by replaying each stored record through `src/lane.py run_one` with its own
`request['supplied']` before the regeneration:

* **verdict, value and half_width: identical on all 29.** No number in this study moved and
  no verdict changed, so `outputs/decision.body.json` needed no edit.
* **`result_sha256`: changed on all 29.** `W21_ladder_700nm` went
  `0e947ac328babaf9dc7ab9cdfb9b9939eb46948a27b1683ad7ce7871c67c5a45` to
  `ee414b8e6b0e12c5a…`, and `W01_selected_175nm` went
  `722cbd3001df61d9a15855f120c44eb879d273abfb599902965a8812351cabc2` to
  `dce7400217283ceab…`; the full old-to-new table is in the engine's own report. The stored
  records all passed `contract.verify()` beforehand and the regenerated ones all pass it now,
  so the comparison is between two self-consistent sets.
* **Exactly which hashed fields differed:** `gates`, `diagnostics` and `model_validity` on 27
  records, and `model_validity` alone on the two `out_of_scope` records (W11, W12), which
  never reach the enumeration gate or publish those secondaries. `request` was byte-identical
  on all 29, and these records carry no `request_sha256` field at all.
* **The substantive reason to regenerate rather than leave them:** all 29 old records carried
  the sentence *"1148 nm needs continuation_steps = 400 as well as branch_scan_points =
  6000"* as a live assertion inside `model_validity.exclusions`, and the engine's own earlier
  measurement had already withdrawn the second half of it. Measured by grep: 29 of 29 old
  records carried the live claim and 0 carried a withdrawal; 29 of 29 new records carry the
  withdrawal and 0 carry the live claim.

After the regeneration, `tools/verify_window.py` exits 0 on every check (it had been failing
`every evidence sha256 matches the file bytes` on all 29 and the provenance-hash check), and
`tools/premerge_check.py` still accepts the merged index -- 35 studies, 46 engines covered,
46 registered -- written to a temp dir and never to the lane's `studies/index.json`.
