# solvent_selection_for_dissolution — run report

**Engine:** `polymer_solvent_miscibility` (the study that registers it).
**Records:** 37, all genuine engine output through `src/lane.py`, all passing
`contract.verify`, 24 of them `supported`.
**Wall clock:** the whole screen is about 25 s. The boundary is algebraic; nothing here is
expensive.

## What was asked

A 5 vol% linear-HDPE dope has to be made in an open, refluxing, **ambient-pressure**
vessel. Which of the engine's sixteen shelf solvents — and five hydrocarbon mixtures —
put the dissolution boundary low enough that the vessel can actually be held there?

## What was selected

**Decalin.** Boundary 381.7592 K, the engine's own measured chi-sensitivity band
[380.4242, 383.0995] K, its independent Hansen-prefactor leg 1.0053 K away, against a
462.2 K normal boiling point: **80.44 K of headroom**.

It is the only one of 21 candidates whose headroom exceeds the upper end of the engine's own
declared 20–40 K gap between a boundary at which dissolution is *allowed* and a temperature
at which a pellet actually goes into solution.

| class | candidates |
|---|---|
| selected | decalin (headroom 80.44 K) |
| conditional — the kinetic gap straddles it | p-xylene (30.85 K), 50/50 decalin/p-xylene (30.01 K) |
| admitted, then rejected on the kinetic gap | toluene (8.93 K), 70/30 toluene/p-xylene (7.08 K), 50/50 decalin/toluene (4.68 K) |
| rejected at ambient pressure | 50/50 toluene/n-hexane (−40.71 K), 50/50 decalin/n-hexane (−44.11 K) |
| refused by the engine | 13: water (out_of_scope) and twelve `contradicted` on the spinodal |

## The number the selection does NOT rest on

The three candidates at the top of the headroom ranking — decalin, p-xylene and 50/50
decalin/p-xylene — are **1.11, 0.27 and 0.84 K apart** on boundary temperature against
measured half-widths of 1.34–1.65 K. They are mutually tied. Across all six
ambient-admissible candidates, 8 of the 15 pairs are not separated and single-linkage
clustering of the bands returns **one** cluster containing all six: there is no tier
boundary to draw. The temperature ranking is published as a tie; the selection is made on
headroom, where decalin leads by 49.6 K, about 27× the largest half-width in the set.

The pre-registered ranking statistic *was* boundary temperature. It was changed to headroom
after the screen, and that is declared in `PREREGISTERED.json` rather than tidied away. On
the pre-registered statistic the answer is toluene, whose headroom is 8.93 K — inside the
kinetic gap, so it is very likely the wrong answer, and the same records say so.

## What was measured about the uncertainty

| term | how it was obtained | size on decalin |
|---|---|---|
| chi sensitivity | the engine's own `sensitivity_interval`: two more closed-form solves at chi ± 0.05 | ±1.3376 K |
| chi-model spread | declared chi vs the engine's Hansen leg at prefactor 0.6 | 1.0053 K |
| σ_e, 63–117 mJ/m² | 4 extra engine runs (C1, C2, C9, C10, C13, C14) | 5.3885 K full span |
| lamella, 17.5–32.5 nm | 4 extra engine runs (C3, C4, C11, C12) | 5.9234 K full span |
| X_c 0.60→0.80 | C5, C6 | −0.1222 K |
| φ₂ 0.02→0.10 | C7, C8 | +0.3155 K |
| enthalpic split f_H 0.5→0 | D1, D2 | +1.1674 K (decalin), +1.7894 K (toluene) |

The two ungated state variables each move a boundary **further than the interval the engine
publishes**. Both are common-mode: the decalin-minus-toluene gap moves only 0.2314 K across
the σ_e range and 0.2536 K across the thickness range, while each boundary moves ~5.5 K.
So the absolute boundary is worth about ±6 K and the *ranking* survives them. That
distinction is the reason this study can select at all.

## The one leg that reaches a published constant

At `chi_enthalpic_fraction = 0` the Flory plot is exactly linear and the engine's
Flory-plot inversion recovers the shelf's **published** heat of fusion, 4110 J/mol, as
4109.999999999946 (1.3e-14 relative) on decalin and 4109.999999999973 on toluene. That is
the tightest confrontation in this engine — and it is blind to the Gibbs-Thomson melting
point by construction, because it fits (1/Tm − 1/Tm_c)/φ₁ and an error in Tm_c divides out.
The right-hand side is the same shelf row the boundary was computed from.

## Reproducing it

```
lane_python -B studies/solvent_selection_for_dissolution/tools/screen.py --check
lane_python -B studies/solvent_selection_for_dissolution/tools/verify_selection.py
lane_python -B studies/solvent_selection_for_dissolution/tools/build_decision.py
```

`screen.py --check` re-runs all 37 cases and compares `result_sha256`; all 37 reproduce bit
for bit. `verify_selection.py` is the registered verification command and re-derives the
selection, the chi declaration rule, the tie and the common-mode claim from the records.
`build_decision.py` rewrites `outputs/decision.json` and `outputs/solvent_screen.csv` from
the records, so no number in the decision is typed twice.

### The records were produced before the engine was in the registry

They had to be: `studies/portfolio.py` refuses a registry in which an engine has no study,
so the ENTRY and this study merge together. The runs went through a scratch **copy** of
`src/engines.py` carrying the ENTRY from
`_registry_fragments/polymer_solvent_miscibility.py`, with the real worker and the real
`.venv-lane` interpreter — the records name both. `screen.py --check` through the merged
registry reproduces every one of the 37 `result_sha256` values, every field identical except
the hash-excluded `duration_seconds`. The real `src/engines.py` was not touched.

## Verifier mutation test

The verification command was checked by breaking things, not by reading it:

| mutation | caught by |
|---|---|
| p-xylene's declared chi retuned to 0.40 **in a genuine re-run**, so the record verifies internally and the decision was rebuilt around it | the chi-declaration-rule check, and the tie check (the retune un-ties the top three) |
| the decision edited to name toluene as selected | `decision_sha256`, the selected-record check, the headroom recomputation |
| the published half-width narrowed to 0.2 K | the interval-provenance check |
| a `contradicted` record's verdict flipped to `supported` | `contract.verify`, the refusal count, the file hash |
| the engine's false "one mutation survives and the gate sheet says so" sentence reinserted | the false-claim check, which allows the phrase only in a passage that also reports the four survivors |
