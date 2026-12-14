# F1. The engine correctly refuses PMMA at the target, and the failing gate's own
# explanation of why is wrong on that request

WHAT HAPPENED. Poly(methyl methacrylate) on silicon (001)/[100] passes through the
declared 4000.000 m/s target between f*h = 355 m/s and f*h = 363 m/s:

| f*h (m/s) | verdict        | velocity (m/s) | record |
|-----------|----------------|----------------|--------|
| 355       | `supported`    | 4078.615521    | `results/B_target_solve/PMMA_last_supported.json` |
| 363       | `inconclusive` | 4002.157686 (SUPPRESSED) | `results/E_boundary/PMMA_target_refused.json` |
| 375       | `inconclusive` | 3882.114625 (SUPPRESSED) | pre-registration scan, not published as evidence |

The failing gate is `the_wavenumber_fixed_point_converged`: k*h = 2*pi*f*h/v is solved
self-consistently on the requested branch and the iteration did not converge in 60 steps.
The refusal is the RIGHT outcome and it is why PMMA is not on the shortlist -- the
pre-registered rule is that a suppressed iterate is never used, however plausible 4002.16
m/s looks sitting 2.2 m/s from the target.

THE DEFECT. That gate's `detail` string says:

> The measured cause when it fails is two branches closer together than the scan can
> separate -- see the root-separation gate

On this request that is not the cause, and the same record says so:

* `diagnostics.min_root_gap_m_per_s` = 296.357
* `diagnostics.scan_spacing_m_per_s` = 1.751

The roots are 169 scan cells apart, and `neighbouring_guided_roots_are_separated_by_more_
than_the_scan_spacing` PASSES on the same record. A denser scan was tried: 6000 scan points
and 24 tracking rungs -- double the points and 2.4x the rungs of the study setting --
reproduced the refusal with the same suppressed value, 4002.157734 m/s against
4002.157686 m/s, a relative difference of 1.2e-08. Whatever is failing is in the fixed-point
iteration itself, not in the scan resolution.

WHY IT MATTERS. Nothing wrong was published; a reader's TIME is what this costs. The gate
sends them to raise `velocity_scan_points` and `min_root_separation_scan_cells`, which is
measurably the wrong knob here. The honest reword is to say that the iteration did not
converge, name the two candidate causes (a near-degenerate pair, or a steep branch on which
the fixed point oscillates) and print the root gap and the scan spacing beside them so the
reader can tell which one they are in. This is the same class as the defect the engine's
review already recorded for `the_zero_thickness_limit_recovers_the_bare_substrate_rayleigh_
velocity`: a gate asserting a cause it has not established.

WHAT THIS STUDY DID INSTEAD. Published PMMA as `refused_at_target` with both records, the
root gap, the scan spacing and the dense probe, and left it off the frontier.

## ROUND-3 ADDENDUM: THE SENTENCE IS GONE, THE REFUSAL IS NOT

The engine's third fix round withdrew the sentence this finding is about. The gate now names
BOTH candidate causes and prints the numbers that separate them, instead of asserting one.
Re-run of the identical request (`layer_code` 6, `substrate_code` 2, f*h = 363,
`velocity_scan_points` 3000, `tracking_steps` 10) through `src/lane.py run_one` against the
shipped worker, 63.8 s:

* verdict `inconclusive`, 51 gates, 48 passed / 1 failed / 2 not_applicable
* the single failure is still `the_wavenumber_fixed_point_converged`
* suppressed iterate still 4002.1576859349507 m/s, so nothing about the physics moved
* the gate's detail now reads, in part: *"THERE ARE TWO CAUSES AND THIS GATE DOES NOT KNOW
  WHICH ONE YOU ARE IN, so it prints the numbers that separate them instead of asserting
  one: (a) two branches closer together than the scan can resolve ... on this run the
  closest pair is 296.3566356361671 m/s against a scan spacing of 1.750822264081753 m/s,
  i.e. 169 cells -- or (b) a branch steep enough in f*h that the undamped-then-damped fixed
  point oscillates although every root is cleanly resolved, in which case a denser scan
  changes nothing and the knob is `tracking_steps`."*

WHAT DID NOT CHANGE, and is the part that matters to the selection: PMMA is still refused at
its target point, the iterate is still suppressed, and PMMA is still off the frontier. The
defect was in a gate's explanation, never in its decision.
