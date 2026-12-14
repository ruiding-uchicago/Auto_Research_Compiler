# Run report

## How the engine was run

`oxide_stack_eis` is not in `src/engines.py` yet -- it cannot be until this study exists,
because `portfolio.validate` refuses a registry in which an engine has no application. The
real `src/engines.py` was **not edited**: eight other studies were being built beside this
one. Instead the lane's `src/` was copied into a scratch directory, the fragment's `ENTRY`
was appended to that copy's `ENGINES` under the key `oxide_stack_eis`, and every run went
through the ordinary `src/lane.py run --engine oxide_stack_eis` path of the copy, with
`workers/` and `physlite/` symlinked back to the real lane so the worker and the interpreter
are the real ones. Records are therefore ordinary lane records: they carry the lane's
per-parameter envelope gates, the worker's own gates, the contract verdict mapping and a
`result_sha256` that verifies.

    PHYSROUTE_WORKSPACES_ROOT=<solver environments root>
    interpreter: $PHYSROUTE_LANE_PYTHON   (the fragment's declared interpreter)
    worker:      <lane>/workers/oxide_stack_eis.py

**236 records, all archived under `results/`, all passing `contract.verify`.** 235 are
`supported`; the 236th is the declared non-causal control and is `contradicted` on purpose.
Nothing was hand-written: `tools/verify_discrimination.py` re-derives every published number
from the record files.

## What was run

| leg | records | what it decides |
|---|---|---|
| `F_frequency_scan` | 196 | the decade grid 0.01 Hz - 100 kHz at 0.5-decade steps, both electrodes, at each of six bare-area conditions (0, 0.005, 0.02, 0.05, 0.1, 0.2), plus a 0.1-decade refinement over 0.4 - 2.51 Hz at the selected condition. This is the selection. |
| `T_interval_ladders` | 18 | `element_tolerance_relative` 0.01 - 0.30 and `assumed_relative_noise` 0.001 - 0.1, both electrodes, at the selected setting. The interval is the one declared input the margin depends on, so it was swept rather than defaulted. |
| `E_window_edge` | 8 | 13, 16, 20, 25 kHz, both electrodes: where S crosses 1 and the tie begins. |
| `C_coverage_confound` | 13 | the film electrode alone at 1 Hz against its own bare-area fraction, 0 to 0.4, to find where it imitates the faradaic candidate. |
| `N_negative_control` | 1 | `non_passive_control = 1` at the selected setting. |

Each run takes about 1.5 s wall clock on this machine: the whole study is a few minutes of
CPU. The primary is evaluated in closed form at the declared frequency, so nothing here is
a convergence study -- the frequency grid is a scan over the **design variable**.

## What was NOT run, and why

* **No measured or digitised spectrum.** The engine is forward-only and this lane has no
  `impedance_spectrum` artifact kind with a content schema. That is the engine's own named
  follow-on, and its critical field is the declared sign convention of the imaginary part.
* **No comparison against `pyimpspec_eis`.** It is the lane's other impedance engine and
  carries a semi-infinite Warburg coefficient this circuit lacks, which would have been the
  interesting comparison. Its declared interpreter does not exist on this machine and
  `pyimpspec` is importable in no interpreter here, so the comparison could not be made and
  is not claimed.
* **No sweep of `Q` or `alpha`.** The optimum at 1 Hz is set by the faradaic corner of this
  comparator pair, which is a function of the double-layer CPE. Holding `Q` and `alpha`
  fixed across both candidates is what makes the pair a *mechanism* pair; it also means the
  selected frequency does not transfer to an electrode with a different double layer, and
  that is said in the risk flags rather than glossed.
* **No electrolyte sweep.** Not an omission: no electrolyte quantity enters the observable
  at all. A wrong permittivity, diffusivity, concentration or temperature cannot move
  `real_impedance_at_declared_frequency_ohm` by one bit. It moves the lambda_D/L envelope
  gate and two secondaries, and the engine's exclusions say so.

## The two corrections, declared rather than left in the diff

1. **The first comparator pair was not a mechanism pair.** It differed only in oxide
   resistance, 40 kohm against 40 ohm, and its separation peaked at the *lowest* frequency
   at 0.87 of the dc value. Correct arithmetic, wrong question: the two electrodes had dc
   resistances differing more than tenfold, so the "discrimination" was a resistance reading
   any multimeter would have made. The pair was rebuilt DC-matched and the DC-matching rule
   was written into `PREREGISTERED.json`.
2. **The electrode-condition axis was first ranked on S alone**, which put
   `bare_area_fraction = 0` first at 26,203 half-widths. The record showed a 0.335 ohm
   half-width, i.e. the engine's documented zero-Jacobian coupling. The f = 0 exclusion was
   pre-registered and the row is published marked unusable.

## The verification command bites

`tools/verify_discrimination.py` was demonstrated failing on six mutations, not read:

| mutation | caught by |
|---|---|
| published selected frequency changed to 0.316 Hz, payload hash re-stamped | both argmax checks |
| published separation inflated 5 %, hash re-stamped | the separation recomputation |
| one evidence binding value altered, hash re-stamped | the binding equality check |
| the confound crossing edited from 0.288 to 0.150, hash re-stamped | the crossing recomputation |
| one word changed in `claim_boundary`, hash left stale | the payload hash |
| the selected record's own observable inflated 5 %, **its own `result_sha256` and its evidence `sha256` both re-stamped** | four checks: the separation in half-widths, the separation in ohm, the 0.9-of-optimum band and the tier |

The last one matters most: a tampered record that verifies internally and hashes correctly
in the decision is still caught, because the published numbers are recomputed from the
records rather than compared against themselves.
