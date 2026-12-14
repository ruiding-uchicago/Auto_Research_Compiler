# F4. The engine's interval is narrow enough to rank the films and 136x too narrow to
# place the centre frequency

THE PUBLISHED INTERVAL. Every velocity in this study carries the engine's own
`model_discrepancy_interval`: the spread between its Stroh partial-wave solver and its SAFE
finite-element eigensolver, widened over the SAFE depth-mesh ladder it actually computed. On
the selected point that is 0.012473 m/s, 3.118e-06 relative. Nothing in this study assumes
an error bar.

IT IS CONSERVATIVE, AND THAT WAS TESTED. Re-running the selected point with the SAFE
half-space truncated at 12 wavelengths instead of 6, 24 elements per wavelength instead of
16, 4 mesh levels instead of 3, 4000 scan points and 14 tracking rungs
(`results/D_independent_validation/VAL_deep_truncation.json`):

* velocity 4000.001396 m/s, a shift of -5.7e-05 m/s = 0.005 of the published half-width
* half-width 0.003478 m/s, i.e. 3.59x NARROWER

Both are what a width dominated by the SAFE truncation depth predicts, which is what the
engine's own parameter documentation says the width is made of. The published interval
overstates rather than understates.

WHAT IT IS BLIND TO. Both solvers consume the same `Medium` objects, so `voigt_matrix`,
`voigt_to_tensor` and `rotate_about_x3` are common to both legs: the spread cannot detect a
wrong elastic constant or a wrong symmetry branch. The number that speaks to the constants
is the engine's own cubic benchmark leg, which on this substrate deviates from the tabulated
Si(001)/[100] surface-wave velocity by 4.2406e-04 relative -- 136x the published half-width.
At the target that is

* 1.696 m/s of velocity,
* 212 kHz of absolute centre-frequency placement at 500.0 MHz,
* 4.01 nm of equivalent fused-silica thickness, which is 42 % of the selected film's entire
  9.453 nm budget for a 0.1 % frequency error.

SO THE TWO USES OF THE INTERVAL ARE DIFFERENT. Ranking three films on one substrate with one
solver and one constant table is a comparison in which the table error is common-mode, and
there the 3e-06 spread is the right width -- which is why the ordering survives by two to
three orders of magnitude. Placing an absolute centre frequency is not: there the honest
width is the 4.24e-04 benchmark deviation, before any of the device physics this engine
excludes (electrode loading, film stress, piezoelectric stiffening) is even considered. A
reader who takes 4000.001453 m/s as a frequency prediction to six digits has read the wrong
number off this study.
