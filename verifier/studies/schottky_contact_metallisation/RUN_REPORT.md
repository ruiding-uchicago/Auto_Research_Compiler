# schottky_contact_metallisation -- run report

**Engine:** `schottky_contact_transport` (this study is its application evidence; the
engine cannot be registered in `src/engines.py` until this study exists, which is what
`studies/portfolio.py` enforces).

**Question:** a contact metallisation is a design choice. Given a semiconductor, an
activated donor density and a temperature, which zero-field barrier height still delivers
an ohmic contact, and where does the ohmic window close?

**Declared target, fixed before the first run:** rho_c <= 1.0e-6 ohm cm^2 at 300 K.

---

## 1. What was selected

| | primary | secondary |
|---|---|---|
| semiconductor | n-Si | n-4H-SiC |
| activated N_d | 8e19 cm^-3 | 1e20 cm^-3 |
| temperature | 300 K | 300 K |
| **selected barrier ceiling** | **phi_b <= 0.70 eV** | **phi_b <= 0.80 eV** |
| rho_c at the ceiling, shelf mass | 3.224777e-07 ohm cm^2 | 3.553096e-07 |
| rho_c at the ceiling, mass +30 % | 6.759948e-07 ohm cm^2 | 8.366916e-07 |
| window closes at, shelf mass | 0.8320 eV | 0.9206 eV |
| window closes at, mass +30 % | 0.7403 eV | 0.8183 eV |
| window closes at, mass -30 % | refused, see FINDINGS/S1 | 1.0836 eV |

Tier-1 ceilings on n-Si at 300 K (clear the target at the shelf mass **and** at +30 %):
0.25 eV at 1e19, 0.35 eV at 2e19, 0.55 eV at 5e19, 0.70 eV at 8e19 cm^-3. The shelf-mass
window edge moves 0.521 eV between 1e19 and 8e19 cm^-3, about **0.57 eV per decade** of
activated doping.

**Five metallisations are published as TIES rather than selected**, because they clear the
target at the shelf tunnelling mass and miss it at the shelf mass raised 30 %. The most
important is phi_b = 0.60 eV on 5e19 cm^-3 n-Si: 6.154957e-07 ohm cm^2 at the shelf mass,
1.313232e-06 at +30 %, both `supported`, both with every applicable gate passing and
`escalation_required = False`.

## 2. What was run

329 records, in five batch legs, all through `src/lane.py batch`.

| leg | records | what |
|---|---|---|
| A | 55 | the pre-registered n-Si surface: 11 barriers x 5 dopings at 300 K |
| B + I | 44 | 10 meV steps across each window edge, and the 0.83-0.90 eV extension |
| C + J | 12 | 220-450 K at the selected point and at the tie point |
| D + F | 119 | the +/-30 % tunnelling-mass band over the whole silicon surface |
| E + G + H + K | 62 | n-4H-SiC with its own mass band; the III-V envelope probes |
| L + M | 11 | image-force lowering on/off; the energy-grid knob from 401 to 4801 points |
| N | 7 | one deliberate run per refusal that bounds the claim |

Verdicts: **274 supported, 30 contradicted, 25 out_of_scope.** Nothing timed out, nothing
came back `inconclusive`, and nothing raised.

`tools/run_matrix.py` regenerates all five batch request files. Checked: the regenerated
329 case ids and their parameter dicts match the stored records exactly.

### How the engine was run before it was registered

The engine is not in `src/engines.py` -- it cannot be until this study exists. It was run
from a **scratch copy** of the lane: a directory of symlinks to every lane entry except
`src/`, with `src/` copied as real files and its `engines.py` extended to exec
`_registry_fragments/schottky_contact_transport.py` and register its `ENTRY`. The fragment
resolves `LANE` from its own location, so the worker path and interpreter still point at
the real lane. **No shared file was modified.** The full recipe is in the docstring of
`tools/run_matrix.py`, and after the merge the same batch files must reproduce
byte-identical records -- every `request_sha256` and `result_sha256` is already in
`results/`, so that is checkable rather than hoped for.

## 3. The interval, and why it is not the bar

The published interval is the engine's own three-rung sub-barrier energy-grid ladder, as it
appears in `observable.uncertainty` on every record. At the selected point:

    ladder  [3.2248086e-07, 3.2247834e-07, 3.2247770e-07] ohm cm^2
    relative_half_width  4.8903e-06   monotone: true   degenerate: false

It is a real measurement and it responds to its own knob. MEASURED at the selected point:

| energy_grid_points | relative_half_width | rho_c |
|---|---|---|
| 401 | 4.0912e-05 | 3.2247940e-07 |
| 801 | 1.0803e-05 | 3.2247797e-07 |
| 1201 (default) | 4.8903e-06 | 3.2247770e-07 |
| 2401 | 1.2463e-06 | 3.2247754e-07 |
| 4801 | 3.1484e-07 | 3.2247750e-07 |

Two decades of response with the value unchanged to six figures. Over the 274 supported
runs the relative half-width ranges from 9.5e-07 to 6.6e-06.

**It resolves everything the grid is ordered by**: adjacent grid cells differ by a factor
1.4 to 2.9 against a 5e-06 interval, so the ranking of all 274 supported runs is
numerically decided, and so is each window edge -- the 0.830 / 0.840 eV bracket at the
selected doping differs by 9 % in rho_c against a 0.0005 % interval.

**It does not resolve the decision.** The quantity that decides this selection is the
tunnelling mass that sets E_00, and the engine's own exclusions state that **no gate
constrains its absolute scale**. Measured here: a +30 % move is a factor 2.096 at the
selected point and a factor 5.27 across the full band at the tie point -- five orders wider
than the published interval. The engine's own barrier-height sensitivity secondary says the
same on the other input axis: `rho_c_sensitivity_to_barrier_height_factor` is 1.18638 per
+/-20 meV at the selected point, 1.23901 at the tie, 1.50585 at 1e19 cm^-3 / 0.25 eV.

That is why the selection is defined to survive the mass band and why the ties are
published instead of broken. See `FINDINGS/S2`.

## 4. What the runs found that was not expected

- **`the_contact_rectifies` refuses the design target.** 30 of 329 runs come back
  `contradicted` on a physical gate that demands a forward/reverse ratio >= 1, and all 30
  are in the low-barrier heavily-doped corner -- i.e. the better the contact, the more
  likely the engine refuses it. The caller's `rectification_test_voltage_V` knob cannot
  rescue it: the ratio approaches 1 from below as the bias falls, and the threshold is not
  a caller parameter. Consequence: the minus-30 % mass branch at the selected doping is
  entirely refused and is reported as **not certifiable** rather than interpolated.
  `FINDINGS/S1`.
- **Both III-V entries on the shelf are out of envelope at every useful doping** --
  n-GaAs above 2e18 cm^-3, n-In0.53Ga0.47As above 1e18 cm^-3 -- because a 0.04-0.07 m0
  density-of-states mass makes the bulk degenerate two decades below silicon. That half of
  the question is **withdrawn**. `FINDINGS/S3`.
- **The image-force convention is worth a factor 6.** Turning the Schottky lowering on at
  the selected point drops the effective barrier from 0.700 to 0.48798 eV and rho_c by a
  factor 6.029. The whole study's barrier axis is therefore the **zero-field** barrier and
  is not the quantity a measured I-V returns. `FINDINGS/S4`.
- **The donor-ionisation model is switched off across the entire design space.**
  `ionised_donor_fraction` is exactly 1.0 on 327 of 329 records, because every grid doping
  is above the Mott density where the engine asserts full ionisation by construction. The
  engine's `donors_are_not_frozen_out` gate therefore verified nothing on any selected row.
  The two exceptions are the deliberate 1e17 cm^-3 controls.
- **26 requests were run twice across different legs and returned identical
  `result_sha256`.** The redundancy was accidental; the determinism check it provides is
  real and is check 10 in the verifier.

## 5. Corrections and re-runs, declared

- The pre-registered grid intended to reach 2e20 and 4e20 cm^-3. It stops at 1e20 because
  the engine refuses above that (eta = 4.2217 at 2e20 against a ceiling of 4).
- The pass rule was **tightened after the first pass**, before anything was selected, to
  require clearing the target at the shelf mass *and* at +30 %. Five candidates moved from
  the shortlist to the published ties as a result. This is recorded in
  `PREREGISTERED.json` under `added_after_the_first_pass_and_declared_rather_than_hidden`.
- n-4H-SiC was added in place of the withdrawn III-V leg.
- The window edge at the selected doping needed a 0.83-0.90 eV extension (leg I) that the
  original 0.25-0.75 eV grid did not cover.

## 6. Verification

`tools/verify_metallisation.py` runs 45 checks in ten sections and exits non-zero on any
failure. It re-derives the selection from the records rather than restating the decision:
every window edge is re-bracketed and re-interpolated, every tie is re-tested for
straddling the target, every evidence binding is compared field-for-field against
`request.supplied`, and the grid CSV is compared row-for-row against the records.

    $ .venv-lane/bin/python -B studies/schottky_contact_metallisation/tools/verify_metallisation.py
    ... 45 checks ...
    all checks passed

**It was tested by mutation, not by reading.** Five tampered copies, each in an isolated
directory, each re-run:

| mutation | result |
|---|---|
| raise `barrier_height_ceiling_eV` to 0.90 and re-stamp `decision_sha256` | exit 1 -- "the declared design ceiling is the one that was run" |
| edit a decision-path record's observable to 1e-9 | exit 1 -- 4 checks fail, starting with `contract.verify` |
| add one key to an `application_input_bindings` dict and re-stamp the hash | exit 1 -- "every application_input_bindings EQUALS request.supplied exactly" |
| move a published window edge by 20 meV | exit 1 -- the re-interpolated edge does not match |
| delete the record a published tie rests on | exit 1 -- 5 checks fail |

The fifth mutation initially produced a `KeyError` traceback rather than a named failure.
That was a defect in the verifier, not in the study -- a traceback tells a reader the
verifier is broken rather than the study -- and it was fixed: named records now go through
a `need()` helper that records a FAIL and continues.

## 7. What is NOT claimed

No named metal (the engine has no barrier-height model, so a metallisation here is a
barrier height and nothing else). No measured rho_c anywhere -- the engine's own reference
gates confront the Richardson closed form, the Padovani-Stratton asymptote and analytic
limits of its own quadratures, and its tunnelling-law gate was renamed after review from
`yu_1970_...` precisely so no reader records a measurement that was never made. No III-V
contact. Nothing above 1e20 cm^-3 in silicon. No interface states, interfacial oxide,
barrier patchiness or spreading resistance. No full I-V, ideality factor or anneal recipe.
Full statement in `outputs/decision.json` -> `claim_boundary`.

## 8. The portfolio gate was mutation-tested too

Registering a study is only meaningful if `studies/portfolio.py` would refuse a bad one.
The merge was dry-run against the REAL `studies/portfolio.py` and the REAL studies
directory, with the engine's `ENTRY` and this study's `INDEX_ENTRY` / `POSITIVE_STUDY`
added in memory only. Baseline: `positive_study_count 27`, `registered_engine_count 41`,
`covered_engine_count 41`, 17 coverage rows for `schottky_contact_transport` (13
`decision_path`, 4 `independent_validation`; the 5 `negative_control` items are correctly
NOT counted, because their verdicts are `contradicted` or `out_of_scope`).

Then seven mutations of this study's own `outputs/decision.json`, each re-run and each
restored:

| mutation | portfolio's refusal |
|---|---|
| `validation_status` -> "validated" | `has no in-silico-to-wet-lab status` |
| `risk_flags` emptied | `risk_flags are empty` |
| `selection_objective` emptied | `selection_objective is empty` |
| every `decision_path` role downgraded | `has no decision-path solver evidence` |
| one evidence `sha256` corrupted | `evidence hash mismatch for A_Si_nd8e19_phi070.json` |
| one `application_input_bindings` value moved 0.70 -> 0.69 | `application binding mismatch for schottky_contact_transport.barrier_height_eV` |
| a `record_path` pointed at another study | `evidence path escapes schottky_contact_metallisation` |

All seven exit 1. `decision.json` was then compared byte-for-byte against its backup and is
identical.
