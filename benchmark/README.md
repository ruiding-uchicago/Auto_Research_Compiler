# Physics-refereed co-design benchmark (25 briefs)

This directory holds the head-to-head benchmark of the ARC paper (Section 4.2, Figure 4,
Table 5, Appendices A.9.5 to A.9.7 and A.16): 25 engineering design briefs, the answers of
two commercial frontier models, and the score table that every reported mean is computed
from.

| system | mean, 25 briefs | mean, 22 briefs with an objective ratio |
|---|---:|---:|
| ARC | **94.71** | **98.53** |
| `gpt-5.6-sol` | 74.38 | 84.52 |
| `claude-fable-5` | 70.30 | 79.89 |

Across all 50 frontier responses, neither model abstained once.

## The task

Each brief recasts one registered OmniPhysVerifier co-design study as a natural-language
design problem: the target device, its operating point, the constraints and allowances, the
objective, and every parameter held fixed. Every value the original study selected is
withheld. Each brief has three parts:

1. **The problem**, in plain engineering English.
2. **An answer schema** whose field names and units are the physics engines' native
   parameter and observable names, so a completed answer dispatches to the solvers field by
   field. Every schema carries five mandatory fields: `uncertainty` (an interval on the
   deciding quantity with its provenance), `confidence` (0 to 100), `abstain` (yes or no),
   `what_would_change_it`, and `not_covered`.
3. **A candidate fallback or evaluable ranges.** For material-selection studies, a
   candidate list from the study's library with one fixed instruction: choose freely first,
   then name the closest listed member. For the others, the engine's hard parameter limits
   beside its recommended bands.

After the parameter sweeps of Section 4.1, every axis a sweep varied became an open choice
in the brief, so each frontier model's one-shot proposal meets the full swept optimum. The
three briefs whose evidence-supported outcome is an abstention or a withdrawn selection
(`electrochemical_sensor_codesign`, `orr_oh_screening_tier`, and the negative control
`pfas_gc5a_receptor_screen`) use exactly the same template as the other 22.

The 25 briefs span 4,535 lines and 39,039 words. Twenty-one carry the candidate-fallback
instruction.

## The three systems

- **ARC.** Each ARC entry is the optimum of a verified engine sweep over the brief's
  declared candidate space (Section 4.1 and Appendix A.9.6), evaluated on the same engine
  builds.
- **`gpt-5.6-sol`** and **`claude-fable-5`**, two commercial frontier models. Each answered
  every brief once, in an isolated conversation containing only the brief, with web search
  and code execution enabled. The `claude-fable-5` run is instrumented
  (`answers/claude-fable-5/run_metadata.tsv`): 8,156 s of wall clock across the 25 briefs
  (120 to 757 s per brief), 152 tool calls including 87 code executions on 24 briefs and
  22 web searches on 2 briefs.

## Scoring protocol

Every proposal from all three systems is re-executed through the same physics engines that
produced the reference designs and scored on the study's own objective.

- For each brief, the best of the three designs scores 100 and the other two score their
  proportional fraction of it. Better-when-smaller objectives are inverted first, so a
  higher score is always better.
- Each proposal is evaluated at the parameter values it submitted. A constraint violation is
  recorded in the `note` column and does not zero the score.
- `orr_oh_screening_tier` and `pfas_gc5a_receptor_screen` have no continuous objective and
  are scored on the decision: whether the response reached the evidence-supported outcome
  (promote nothing; abstain).
- Two briefs are scored at the nearest feasible operating point, because submitted values
  leave the physical definition of the problem. In `co2_ch4_separation`, regeneration duty
  falls monotonically toward the 1 bar desorption pressure while working capacity collapses
  to zero; at the 1.066 bar operating point chosen by `gpt-5.6-sol` the working capacity is
  0.001 mol/kg against the 0.10 mol/kg minimum, so duty per mole captured is degenerate. All
  three entries are evaluated on the shared feasible boundary at 1.2 bar, where the
  working capacity first clears its minimum. In
  `lspr_index_sensor`, all designs are evaluated in the specified aqueous host (n = 1.333).
- `pem_membrane_hydration_floor` admits no valid ratio for any of the three systems.

No language model grades any submission. Every score is a ratio of solver outputs.

## Results

`scores.csv` is the score table, one row per brief plus the mean row. Its `note` column
carries the condensed notes of Appendix Table A17. `scores.md` is the same table rendered
as Markdown.

The 25 briefs fall into four outcome bands (Figure 4a): ARC leads the stronger frontier
model on 12, all three tie at 100 on 7, a frontier model leads on 3, and 3 admit no
objective ratio.

Self-reported confidence averages 74.80 for `gpt-5.6-sol` (range 55 to 96) and 69.56 for
`claude-fable-5` (range 50 to 92). Across the 50 responses it correlates weakly with the
normalized score (Pearson r = 0.283). Across the 25 instrumented runs, score correlates at
r = -0.066 with wall-clock time and r = -0.524 with response length.

## Reproduce the numbers

```sh
python score_summary.py                        # means, bands, abstentions, correlations
python score_summary.py --markdown scores.md   # regenerate the Markdown table
```

`score_summary.py` uses the Python standard library only. It asserts that the recomputed
25-brief means equal the mean row of `scores.csv`.

## Layout

```
benchmark/
  briefs/                     25 design briefs, one per study
  answers/gpt-5.6-sol/        25 answers
  answers/claude-fable-5/     25 answers, plus run_metadata.tsv (wall clock, tool calls,
                              output bytes, abstain flag per brief)
  scores.csv                  the score table (25 rows and the mean row)
  scores.md                   scores.csv as Markdown
  score_summary.py            recomputes every summary number above
  DATA_SOURCES.md             origin and terms of every file in this directory
```
