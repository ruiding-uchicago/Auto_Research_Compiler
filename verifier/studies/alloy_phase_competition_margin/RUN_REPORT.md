# ALLOY_PHASE_COMPETITION_20260926 — run report

Engine: `alloy_formation_hull`, the ENTRY in `_registry_fragments/alloy_formation_hull.py`.
It is **not yet in `src/engines.py`** — this study is the application evidence that lets it
be registered, because `studies/portfolio.py` refuses a registry in which any engine lacks
a study that uses it. Every run therefore went through a **scratch copy** of
`src/engines.py` with that ENTRY injected, pointing at the real
`workers/alloy_formation_hull.py`. The real `src/engines.py`, `src/contract.py`,
`src/lane.py`, `studies/index.json` and `studies/portfolio.py` were not modified.

Interpreter: `$PHYSROUTE_UMA_PYTHON` (fairchem-core 2.4.0, pymatgen
2025.6.14, sevenn 0.12.1, ase 3.27.0), CPU, one relaxation at a time. **15 runs, 15
`supported`, 0 failures**, 1000.6 s of solver time in total as the records' own
`duration_seconds` report it — 19.5 s for an endpoint, 35–48 s for a Cu-Ni composition,
98 s for the 32-site cell and up to 158 s for an aluminide.

`contract.verify`: **15 / 15 pass.**

## 1. What was run

| leg | runs | what it is |
|---|---|---|
| `results/B_determinism_pair/` | 2 | the reviewer's nondeterminism case, twice, **before any candidate** |
| `results/A_composition_grid/` | 11 | the candidate set: Cu-Ni at x_Ni = 0.25/0.375/0.5/0.625/0.75, Ni-Al and Ti-Al at x_B = 0.25/0.5/0.75 |
| `results/C_independent_reseed/` | 2 | the selected composition again, once with three unused Monte Carlo seeds and once on a 32-site cell |

Fe-Cr was never run: the engine refuses it as magnetically unstated at
`magnetic_elements_attested_code = 0`, and this study does not attest what it cannot check.

## 2. The determinism check came first, and it passed

The engine's independent reviewer found that `the_two_potentials_agree_on_the_sign_of_the_margin`
had no dead band and **flipped the lane verdict between `supported` and `inconclusive` on
byte-identical input** at `target_b_fraction = 0.0`. A ranking built on verdicts is
meaningless if the verdict is a coin flip, so that case was the first thing run.

Two byte-identical requests (`system_code = 0`, `target_b_fraction = 0.0`):

```
B1  supported  +5.9604645663569045e-05 meV/atom
B2  supported  +5.9604645663569045e-05 meV/atom
```

Identical to every digit, same `request_sha256`, and the sign gate reports
`not_applicable` inside a dead band of ±1 meV/atom (`sign_resolution_floor_meV_per_atom`)
rather than grading float noise. **The defect is fixed.** The pair is kept in the study and
re-checked by `tools/verify_alloy_margin.py`, so a regression in that gate fails this
study's verification instead of silently reordering its candidates.

Note the endpoint value is **not** a reproducible constant across code paths: the reviewer
measured −9.93e-06 and +1.99e-05 meV/atom, this study measures +5.96e-05 twice. All three
are float noise around an algebraic zero, which is exactly why the dead band is the fix and
why the endpoint is used here as a determinism check and not as a number.

The engine's Ni-Al reference run also reproduced: **+243.34037303924524 meV/atom** here
against the reviewer's independently recomputed **+243.3404922485348**, i.e. to 1.2e-04
meV/atom — the LBFGS stopping noise the reviewer also measured, not a discrepancy in the
physics.

## 3. The candidate set, as measured

Margin is the signed competing-phase margin in meV/atom (positive = above the hull of its
own competing phases). `half` is the engine's own three-seed half-width; `7net` is SevenNet
7net-0 as a single point on the UMA geometries; `T_x` is the ideal-configurational-entropy
crossover temperature, an **upper bound** on the effect of that term and not a solvus.

| rank | candidate | margin | half | 7net | T_x (K) |
|---|---|---|---|---|---|
| 1 | **Cu-25 at.% Ni** | **+7.322** | 0.124 | +15.68 | 151 |
| 2 | Cu-37.5 at.% Ni | +16.603 | 0.904 | +18.23 | 291 |
| 3 | Cu-50 at.% Ni | +26.031 | 0.577 | +27.88 | 436 |
| 4 | Cu-75 at.% Ni | +27.020 | 0.264 | +21.65 | 558 |
| 5 | Cu-62.5 at.% Ni | +31.281 | 2.338 | +28.62 | 549 |
| 6 | Ni-75 at.% Al | +72.531 | 8.020 | +31.49 | 1497 |
| 7 | Ti-25 at.% Al | +75.791 | 4.048 | +76.84 | 1564 |
| 8 | Ni-25 at.% Al | +111.367 | 7.455 | +99.97 | 2298 |
| 9 | Ti-50 at.% Al | +137.004 | 5.733 | +121.07 | 2294 |
| 10 | Ti-75 at.% Al | +156.657 | 1.393 | +192.35 | 3233 |
| 11 | Ni-50 at.% Al *(negative control)* | +243.340 | 21.133 | +214.71 | 4074 |

**Nothing sits below its hull.** Every margin is positive, which is the expected 0 K answer
and is why the selection is the least-penalised composition rather than a discovery of a
stable random alloy.

**Selected: Cu-25 at.% Ni**, separation to the runner-up 9.281 meV/atom against a combined
seed half-width of 1.028 — **9.0×**, resolved by the engine's own measured interval and by
no assumed bar.

**Published as unresolved rather than ranked:**

* Ni-75 at.% Al vs Ti-25 at.% Al — gap 3.26 meV/atom against a combined half-width of
  12.07. The interval cannot order them, so they are not ordered.
* Cu-50 at.% Ni vs Cu-75 at.% Ni — UMA separates them by only 1.18× their combined
  half-width (0.989 against 0.841) and **SevenNet reverses the pair** (+27.88 vs +21.65).
  No preference is claimed.

## 4. Two things that did NOT come out the way the engine's defaults suggest

**(a) The three-seed interval understates the ensemble width by about an order of
magnitude.** The selected composition's published half-width is 0.124 meV/atom over seeds
20260926–20260928 (7.157, 7.404, 7.404). An independent triple, base_seed 41000037,
returned 7.404, 7.882 and 10.138 — half-width 1.367, central value **1.153 meV/atom away,
9× the first triple's half-width**. Three quasirandom realisations of a 16-site cell do not
sample the ensemble. Everything in the decision that rests on a width therefore quotes the
**six-seed envelope 7.157…10.138**, and every three-seed half-width in the ranked table
should be read as a floor. The selection survives: the six-seed high edge (10.138) still
sits 5.86 meV/atom below the runner-up's own interval low edge (16.000).

**(b) The lower-bound method spread is as large as the separation.** SevenNet differs from
UMA by 8.36 meV/atom on the selected candidate at 16 sites and by 12.43 at 32 sites,
against a 9.28 meV/atom separation. The engine's exclusions forbid adding that number to
the seed spread — one is a measured width, the other is knowingly short — so it is reported
beside the selection. The reason the selection stands is not that this number is small; it
is that **SevenNet's own ranking puts the same composition lowest**. Where the two
potentials disagree about an ordering, this study publishes no preference.

The cell-size check is the reassuring one: 16 → 32 sites moves the selected margin from
+7.322 to +6.338 meV/atom (0.98, 13 %), 9.4× smaller than the separation. That is one cell
size, not a convergence study; 64 sites was not run.

## 5. Defects carried from the engine's review into `risk_flags`

All six findings of the independent review are carried, with what this study did about each:

1. **Nondeterministic sign gate** — fixed upstream, re-checked here twice, and the
   consequence of the fix (inside the dead band the sign is *not* confronted) is flagged.
2. **The endpoint line that was "the lucky half of a coin flip"** — this study does not
   quote an endpoint value as a number at all; it uses the pair as a determinism check.
3. **Band slack that could carry a band across zero** — fixed upstream (`_band_with_slack`
   clamps a wholly-positive band at 0). Flagged, together with the fact that the five band
   numbers themselves were written from memory and **remain unverified against any
   document**: this study has no compilation either and will not launder a remembered
   number by restating it.
4. **The published bands are sanity bands, not benchmarks** — and Cu-Ni has none at all, so
   the selected number is confronted with **no measured value**: at x_Ni = 0.25 the one live
   external reference gate reports `not_applicable`. The nearest external check in the study
   is the equiatomic run (+0.0260 eV/atom inside +0.01…+0.15).
5. **The 6.0e-05 4-site half-width that does not reproduce** — consistent with what this
   study measured at the endpoint; treated as evidence that sub-floor half-widths are not
   constants.
6. **No gate can see the candidate being added to its own hull while it sits above it** —
   `competing_phase_count` is checked on every record (5 for Cu-Ni, 6 for the aluminides),
   and `tools/verify_alloy_margin.py` rebuilds the hull with a **from-scratch brute-force
   lower envelope that never sees the candidate**. Both are structural checks; neither is a
   physical measurement of the candidate.

Also flagged: every record here carries `escalation_required = True` on a clean run,
because two published-reference gates report `not_applicable` and the contract counts a
skipped physical check as a reason to escalate. The engine's fragment names adding them to
`contract.INAPPLICABLE_BY_DESIGN` as an optional judgement call for whoever registers it;
this study may not edit `src/contract.py` and did not, so the flag is live on all 15 records
and carries no triage information here.

## 6. Verification

```
lane_python -B tools/verify_alloy_margin.py     → all checks passed
```

Eight groups of checks, each able to fail: record integrity; the margin re-derived
closed-form from each record's own two energy secondaries (worst error 2.8e-14 meV/atom);
the hull rebuilt from scratch by a brute-force lower envelope over every competing pair, no
pymatgen (agrees on all 15 records); the competing-phase count; the **selection, tie set,
rejected set, unresolved pairs and potential reversals all recomputed from the records**;
the determinism pair; the evidence hashes and input bindings; and the decision's own hash.

Mutation-tested rather than read (four mutations, all caught by a substantive check and not
only by the hash):

| mutation | caught by |
|---|---|
| claim the runner-up as the selection | *the selected set is exactly the candidates the seed interval cannot separate from the leader* |
| inflate the published separation to 90 meV/atom | *the published separation … is the measured gap* |
| delete the potential reversal from the decision | *the adjacent pairs the second potential reverses are published, all of them* |
| edit a record's margin 16.60 → 60.0 **and** re-stamp `result_sha256`, the evidence file hash and `decision_sha256` | *margin = 1000·(E_f − E_hull) on every record* (43.4 meV/atom off), plus three ranking checks |

That last one is the forgery `contract.verify` cannot catch on its own, and the physics
check catches it.

## 7. Files

* `PREREGISTERED.json` — the design choice, the candidate set, the selection and tie rules,
  and what was fixed before the first job ran.
* `outputs/decision.json` — the decision. Built by `tools/build_decision.py`; **no number
  in it is typed by hand**.
* `results/` — 15 `physroute.candidate_result.v2` records, the genuine engine output.
* `tools/build_decision.py` — reads the records, computes the ranking and writes the
  decision.
* `tools/verify_alloy_margin.py` — re-derives all of it by an independent path.
