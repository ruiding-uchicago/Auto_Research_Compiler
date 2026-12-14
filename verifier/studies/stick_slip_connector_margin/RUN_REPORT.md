# stick_slip_connector_margin -- run report

## What this study is

A design selection made with `stick_slip_1dof`. The engine computes the fractional drop in
spring tension across one Coulomb stick-slip event and confronts it with the quasi-static
closed form `r = 2 (1 - mu_k/mu_s) D(zeta)` that it derives itself. The choice a person
makes with that number is a **friction pair and a damping target**: which
`(mu_k/mu_s, zeta)` combinations keep a dry-friction clamp's force drop per slip below a
declared judder tolerance, and which have to be excluded.

The answer, in one line: **specify `mu_k/mu_s >= 0.98` and do not specify damping at all.**
The friction ratio carries the whole judder budget; the entire damping lever, across the
50-fold range zeta = 0.01 to 0.50, is a factor 1.693 on the drop and buys only 0.0176 of
friction ratio at the tight tier. No damping whatever can do better than a factor 2,
because the engine's own `quasistatic_damping_factor` secondary is bounded below by 1/2.

## How the records were produced, and why that needed a shim

`stick_slip_1dof` is **not yet in `src/engines.py`** -- it cannot be, because
`studies/portfolio.py` refuses a registry entry with no study that applies it, and this is
that study. So the records here were produced by running the REAL `src/lane.py` against a
scratch copy of `src/` in which the only difference is three lines appended to
`engines.py`:

```python
ENGINES["stick_slip_1dof"] = <ENTRY loaded from _registry_fragments/stick_slip_1dof.py>
```

Nothing else was copied, patched or stubbed:

* the worker is the real `workers/stick_slip_1dof.py`, by absolute path out of the fragment;
* the interpreter is the real `.venv-lane/bin/python`;
* `contract.py`, `semantics.py`, `lane.py`, `artifacts.py`, `physlite/` and `workers/_wire.py`
  were copied or symlinked byte-for-byte, so `result_sha256` is computed by the same
  `contract.build_result` that will compute it after the merge;
* **no file under the lane was edited.** `src/engines.py` and the other shared files are
  untouched; eight other agents were working beside this one.

After the merge the identical batch is reproducible with the real lane:

```
export PHYSROUTE_WORKSPACES_ROOT=.../workspaces
python3 -B src/lane.py batch --requests <this study's problem list> --run-id ... --workers 8
```

`tools/analyse_margin.py` re-verifies every record against the REAL `src/contract.py` and
is registered as this study's verification command, so the shim leaves no trace in what is
checked.

## The legs

| leg | cases | what it is for |
|---|---|---|
| A | 105 | the `mu_k/mu_s` x `zeta` grid: 15 friction ratios from 0.30 to 0.98, 7 damping targets from 0.01 to 0.50 |
| B | 13 | direct integration of four ratios either side of three tier boundaries, so the boundary is bracketed rather than interpolated |
| C | 4 | `mu_static` 0.15 / 0.30 / 0.60 / 1.20 at fixed ratio: does the design number really depend on the ratio alone? |
| D | 4 | drive velocity 1e-7 to 3e-5 m/s: is the published interval first order in the drive rate? |
| E | 3 | deliberate refusals, one per envelope gate the design axes can hit |

130 cases were submitted and **129 records are stored**. The list is in
`tools/problems.json` exactly as it was submitted. The one case with no record,
`E_slack_r0p30_z0p05`, had parameters identical to leg A's `A_r0p3_z0p05`, so the lane
returned a record whose request, observable, gates and `result_sha256` were byte-identical
to that cell's and which differed only in the batch-metadata `case_id`; it was dropped
rather than stored twice, and the refusal it was meant to document is registered as a
negative control against `A_r0p3_z0p05` instead.

Of the 129: 118 `supported`, 10 `out_of_scope`, 1 `inconclusive`, 0 `contradicted`,
0 lane errors. Every supported record came back with `escalation_required` False; every
`out_of_scope` and the one `inconclusive` came back with it True. Gate summaries, as stored:
118 x (36 passed / 0 failed / 2 not_applicable), 1 x (35 / 1 / 2), 8 x (24 / 1 / 1),
1 x (22 / 1 / 1), 1 x (20 / 1 / 1).

Total wall clock: 25 s at 8 workers for the original batch; 167 s, 46 s and 49 s
single-process for the three third-fix-round regeneration passes described below.

## The numbers, as this run measured them

* reference cell (`mu_k/mu_s` 0.95, `zeta` 0.05, drive 1e-6 m/s): integrated
  0.09272030299, closed form 0.09272339465, interval half-width 1.5458e-06
  (1.667e-05 relative), one-sided with `high` = the closed form.
* the engine's default case reproduces the number its own docstring and its reviewer report:
  0.9272030299301086 against 0.9272339465033783.
* the interval expressed on the design axis: **8.34e-07 in `mu_k/mu_s`**. A 1e-04 step in
  the ratio moves the drop by 120 half-widths, so the engine separates candidates four
  decimal orders finer than this grid spaces them.
* tier A boundary (drop <= 0.05): required ratio 0.974607 at zeta = 0.01 falling to
  0.957009 at zeta = 0.50.
* tier B boundary (drop <= 0.10): 0.949215 at zeta = 0.01 falling to 0.914018 at
  zeta = 0.50.
* leg C: the closed form is identical **to the last bit** across a factor 8 in `mu_static`,
  while the integrated value moves by 1.08e-05 and the quasi-static number scales exactly
  as 1/`mu_static`.
* leg D: half-width / drive velocity is constant to 1 % over 300x of drive velocity, and
  the closed form does not move at all.

## What went wrong, and what it changed

Nothing in the engine. Three things in this study:

1. The first grid was planned at the engine's default drive velocity 1e-5 m/s. At the
   tight end of the design axis the slip length scale `Delta = (mu_s - mu_k) N / k` is
   small, so the quasi-static number `Q` is large, and `mu_k/mu_s = 0.98` at `zeta = 0.50`
   would have been **refused** at Q = 0.026 against the default ceiling 0.02. The drive was
   moved to 1e-6 m/s rather than raising the ceiling, because the engine's reviewer measured
   that the only gate bound on the distance to the closed form is
   `quasistatic_residual_coefficient_max` x Q, which grows with the ceiling and is no
   constraint at all by Q = 0.28. Leg D exists to say what the drive rate costs inside the
   ceiling.
2. Two of the study's own expected counts were wrong on the first verification pass -- tier
   B admits 34 grid cells, not the 30 first written down -- and the one-sidedness check was
   written as `low == value`, which fails on 3 of 118 records where the coarser published
   integrator rung sits a few parts in 1e12 below the reported value. Both were corrected
   against what the records say. The claim now checked is the precise one: `high` is the
   closed form to the last bit and the whole width sits above the reported value, by at
   least 210591x the width below it.
3. One grid cell, `mu_k/mu_s = 0.60` at `zeta = 0.05`, comes back `inconclusive`: its
   `solve_ivp` tolerance ladder stopped shrinking at round-off and
   `the_tolerance_ladder_converged` failed on its monotone clause. It is published, not
   dropped. It is far outside both tiers and touches no admission decision.

## One pre-registered sentence the engine has since superseded

`PREREGISTERED.json` is left byte-identical, because a pre-registration that is edited after
the fact is not one. One of its `known_engine_defects_this_study_must_carry` entries no longer
describes the engine on disk, and it is named here rather than quietly rewritten:

> "`quasistatic_number_max` has a hard maximum of 1.0 against a recommended 0.05, and NO gate
> in the engine constrains the absolute distance to the closed form once it is raised: at
> Q = 0.283 the engine returns an answer 1.93e-02 from the closed form with all twelve of its
> own gates passing."

As of the engine's third fix round both closed-form bars are capped at
`quasistatic_residual_coefficient_max` x Q, so the distance IS constrained -- to 5 Q by
default, which is 2.827e-03 at the engine's reference drive rate and 1.413 at Q = 0.283, i.e.
narrowed at the drive rates this study uses and still no real constraint out at the raised
ceiling. Re-measured at Q = 0.2827: the answer is 1.927e-02 from the closed form, the peak
slip speed is 17.71 % high, and fifteen of the sixteen gates the worker now emits pass while
the sixteenth (`refinement_ladder_is_a_usable_error_estimate`) abstains by design. The
substance of the pre-registered risk -- that this study must not raise the ceiling, and does
not -- is unchanged; the current statement of it is `outputs/decision.json::risk_flags`, which
is regenerated from the records.

## Third fix round: what moved in these records, measured per record

The engine's third fix round changed `workers/stick_slip_1dof.py` (two new gates, a new
declared parameter `quasistatic_residual_coefficient_max`, a tightened floor cap, new
diagnostics, corrected gate detail text) and `_registry_fragments/stick_slip_1dof.py`
(`params`, `exclusions`). Every record here was therefore regenerated by re-running
`src/lane.py`'s `run_one` against each record's own `request.supplied`, unchanged, and
re-serialising with the same `contract.stable_bytes` the lane's `save()` uses. Measured per
record, comparing what is on disk now against the records as they stood at the start of this
round, all 129:

| what | count |
|---|---|
| `result_sha256` moved | 129 of 129 |
| `contract.verify()` True after regeneration | 129 of 129 |
| `observable.value` moved | 0 |
| `observable.uncertainty.half_width` moved | 0 |
| `verdict` moved | 0 |
| `escalation_required` moved | 0 |
| `gate_summary` moved | 129 of 129 |

The hash moved on every record and the physics moved on none. (The regeneration ran three times, as
later passes over the gate detail text and over `ENTRY['exclusions']` followed the first:
pass 1 moved 129 hashes and every gate summary, pass 2 moved 119 -- every answered record,
leaving the 10 `out_of_scope` refusals byte-identical, since a refusal never reaches the detail
lines that changed -- and pass 3 moved all 129 again, because `ENTRY['exclusions']` is carried
in every record's `model_validity`. Value, half-width, verdict and escalation moved on none in
any pass, and the gate summary moved only in pass 1.) The two reasons are both
mechanical and both outside `contract.HASH_EXCLUDES`: every gate's `detail` text is hashed,
and several detail lines were rewritten; and the gate COUNT changed, by +3 on a `supported`
record (the two new peak-speed drive-rate gates, plus one more
`*_within_recommended_range` envelope gate that `lane.py` emits because the engine now
declares a seventeenth parameter) and by +1 on a refusal, where the worker returns before
the new gates are emitted and only the new envelope gate is added. `outputs/decision.json`
was rebuilt because it pins 18 records' `result_sha256`; `outputs/ANALYSIS.json` and
`outputs/admissible_region.csv` were re-derived and are byte-identical, which is the direct
consequence of no value and no half-width having moved. `analyse_margin.py` passes all of
its checks against the regenerated set.

## Fourth round: two published numbers corrected, and what that moved

This round changed no gate, no bar, no floor, no ceiling, no tolerance and no default in the
engine, and no verdict, value or interval anywhere in this study. It corrected prose and two
published figures.

**The finite-drive correction was published at half its size, in three places.**
`decision.json`'s `claim_boundary`, `risk_flags[1].detail` and
`selection_margin.drive_rate_sensitivity_measured.what_it_shows` all said the integrated answer
sits **5.05e-04** relative below the closed form at the fastest admissible drive. Measured from
`results/D_drive_rate_sensitivity/D_v3em05.json`: value 0.09262987711497077 against the
secondary `closed_form_force_drop_ratio` 0.09272339465033791, which is **1.0086e-03** relative.
5.05e-04 is that record's `relative_half_width`, and it is exactly HALF the gap, because the
interval is one-sided with `low == value`: `half_width = (high - low)/2 = gap/2`. All three
sentences now carry 1.0086e-03 with the two numbers it came from, and each says what the
5.05e-04 was. The same figure was corrected in the study's registry fragment
(`decision_summary` and `claim_boundary`). One occurrence of 5.05e-04 remains in
`engine_evidence` for `D_v3em05` and it is correct there: it is labelled as the half-width's
share of the value, and that line now also prints the correction itself.

**Two numbers computed over different spans sat under one label.**
`selected_design.the_trade_between_the_two_knobs_is_weak_and_that_is_the_finding` publishes
`over_what` = "zeta from 0.01 to 0.50, a 50-fold change", and under it
`friction_ratio_this_buys_at_tier_A` = 0.017598, which IS that span (0.974607 - 0.957009), and
`friction_ratio_this_buys_at_tier_B` = 0.0319, which is NOT: `analyse_margin.py` computed it as
`b05_adm - b50_adm`, the tier-B boundary at zeta = 0.05 against zeta = 0.50, a **TEN**-fold
change. The true tier-B relaxation over the labelled 50-fold span is
0.949215 - 0.914018 = **0.035197**, and that is what `friction_ratio_this_buys_at_tier_B` now
publishes, from the same interpolated required-ratio table the tier-A figure uses. The 10x
figure is still published, as
`and_over_the_narrower_10x_span_zeta_0p05_to_0p50_at_tier_B` = 0.0319, and
`ANALYSIS.json`'s key was renamed from `required_ratio_relaxation_from_50x_damping` to
`required_ratio_relaxation_tier_B_zeta_0p05_to_0p50_10x` so the name states the span. The
study's own `decision_summary` said 0.032 beside the 0.949215 -> 0.914018 numbers; it now says
0.035197 and quotes the withdrawal.

**Record-hash accounting for this round, measured per record, all 129.** Every record was
regenerated by re-running `src/lane.py`'s `run_one` against its own `request.supplied`,
unchanged, and re-serialising with `contract.stable_bytes`.

| what | count |
|---|---|
| `result_sha256` moved | 129 of 129 |
| `request_sha256` moved | 0 |
| `contract.verify()` True after regeneration | 129 of 129 |
| `observable.value` moved | 0 |
| `observable.uncertainty.half_width` moved | 0 |
| `verdict` moved | 0 |
| `escalation_required` moved | 0 |
| `gate_summary` moved | 0 |
| gate NAME SET changed | 0 |
| at least one gate `detail` moved | 119 of 129 |
| `model_validity` moved | 129 of 129 |

Two causes, both text and both outside `contract.HASH_EXCLUDES`. `model_validity` carries
`ENTRY['exclusions']`, and exclusion items 5 and 6 were rewritten, which is why all 129 hashes
moved. The only gate whose `detail` moved is `agrees_with_the_quasistatic_closed_form`, on the
119 records that reach it -- its detail quoted a residual coefficient of "0.359 at the largest
value measured over the swept envelope", which is measurably false (0.3729 at zeta = 0.75,
mu_k/mu_s = 0.98) -- and the 10 `out_of_scope` refusals never reach that gate, which is exactly
the 129 - 119 = 10 difference. Unlike the previous round the gate COUNT moved nowhere: no gate
was added or removed, and the one declared-range change this round (the recommended maximum of
`quasistatic_residual_coefficient_max`, 20.0 -> 5.0) moved no gate status either, because all
129 records resolve that knob to the unchanged default 5.0, none supplies it, and
`lane.envelope_gates` prints only `name=value unit` on a `passed` recommended-range gate.

`outputs/decision.json` was rebuilt, because it pins 18 records' `result_sha256` and because of
the two corrections above; `decision_sha256` is re-stamped and `analyse_margin.py` re-derives
it. `outputs/ANALYSIS.json` changed only in the renamed relaxation key.
`outputs/admissible_region.csv` is byte-identical (md5 926ec525cb4cd0782689736d44ee1197 before
and after), which is the direct consequence of no value and no half-width having moved.
`analyse_margin.py` passes every check in all ten groups against the regenerated set, and
`build_decision.py` run twice in a row reproduces `decision.json` byte-identically.

## Verification

```
python3 -B studies/stick_slip_connector_margin/tools/analyse_margin.py
```

Forty-odd checks over ten groups, all of which re-derive rather than restate. Mutation
tested before registration -- each of these was injected and each was caught:

| mutation | caught by |
|---|---|
| flip one `admissible_tier_*` flag in the CSV | `admissible_region.csv matches the records` |
| change the selected tier A requirement and one published number | the decision hash, and `every conservative number ... is the record's high` |
| widen the tier A frontier by a cell **and re-stamp the decision hash** | `tier A frontier is the admissible set` |
| edit one record's `observable.value` | `contract.verify`, the one-sidedness check, the CSV check and the evidence hash |
| delete a refused record so the grid looks fully covered | the grid count, the refusal count, both output checks and the decision's refusal count |

`--write` regenerates `outputs/admissible_region.csv` and `outputs/ANALYSIS.json`;
`tools/build_decision.py` regenerates `outputs/decision.json` from those and from the
records, copying every `application_input_bindings` verbatim out of each record's
`request.supplied`.

## What this is not

Read `claim_boundary` and the ten `risk_flags` in `outputs/decision.json` before quoting
anything from here. The short version: no material is selected, no friction coefficient is
measured, the judder tolerances are declared rather than derived, the selection number is
the closed form and the integration's job is to bound the finite-drive correction's sign
and size, seven cells in the worst-juddering corner are unanswered rather than excluded,
and a one-degree-of-freedom lumped oscillator is not a bolted joint.
