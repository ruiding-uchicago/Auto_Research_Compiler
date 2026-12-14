# F3 -- The best-looking electrode condition is the engine's own interval machinery

Ranked on S alone, the six electrode conditions come out:

| bare-area fraction | best S on the decade grid | at | film half-width |
|---|---|---|---|
| **0** | **26202.6** | 316 Hz | **0.335 ohm** |
| 0.005 | 184.5 | 1 Hz | 175.7 ohm |
| 0.02 | 53.7 | 1 Hz | 446.1 ohm |
| 0.05 | 26.8 | 1 Hz | 540.9 ohm |
| 0.1 | 15.9 | 1 Hz | 463.9 ohm |
| 0.2 | 7.5 | 1 Hz | 319.2 ohm |

The first row is three orders above everything else and it is not a measurement claim. With
the bare branch absent, `bare_area_fraction` has an exactly zero Jacobian column,
`np.linalg.pinv` gives it variance exactly 0, it is ranked the **most** identifiable of the
seven elements, and it therefore never enters the perturbed set that the interval is built
from. The denominator collapses; the numerator does not grow.

This is the same coupling an independent review of the engine found while looking for a case
that would make `the_sensitivity_interval_is_not_degenerate` bite: `half_width > 0` is not
merely a weak condition, it is unfalsifiable, because a perturbation that is a no-op belongs
to an element the pseudo-inverse has just declared perfectly determined. The engine now
emits that gate `not_applicable` and carries a real one. The artefact it exposed is still
reachable from the outside, as this row shows, and the only defence is to exclude f = 0
before ranking -- which `PREREGISTERED.json` does.

The record is kept (`results/F_frequency_scan/F_ox_fb0p0_f316p228.json`) and cited in the
decision as evidence of the artefact. Anyone who re-ranks these records without the
exclusion will select a pristine film and a frequency 316x too high.
