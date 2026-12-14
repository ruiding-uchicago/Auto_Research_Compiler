# D2. The equation-of-state guard stopped at the fit call -- half of it has since been fixed, half has not

## What was measured, and when

At 13:17-13:21 on 2026-09-26, with `workers/uma_solid_migration_v2.py` as it stood before
13:27:52, the guard added for the review's Problem 1 wrapped `birch_murnaghan_fit(...)` and
nothing below it. So `the_equation_of_state_fitted` -- the gate whose own detail text says
the failure is "most likely an E(V) curve the third-order form cannot follow over this
strain span" -- fired only for the variant of that condition that RAISES.

MEASURED, ase 3.27.0, `$PHYSROUTE_UMA_PYTHON`, tools/probe_eos_guard.py, on
FIVE E(V) curves a +-4 % isotropic scan can genuinely produce (the word "four" stood here
until round 3 and the table below has always had five rows; every one of the five values
re-ran identically in round 3):

    curve            eos.fit()   V0 (A^3)        B0 (eV/A^3)   relaxed_scale
    healthy well     ok          67.168298       +0.0691885    0.999252
    monotone down    ok          -199385637.67   +0.01         nan
    monotone up      ok          -133905247.10   -0.00999999   nan
    a MAXIMUM        ok          67.168298       -0.0691885    0.999252
    flat + noise     ok          65.254463       +1.33e-06     0.989670

Not one of the four raises.

And the downstream consequence, measured separately with ase alone
(scratchpad probe, not through the worker, because reaching it needs a potential):
a cell built at `scale = nan` constructs, and `len(supercell)` is 64, and then
`Atoms.get_all_distances(mic=True)` -- which is the very next thing `run_tier` calls, to
pick the hop -- raises

    ValueError: cannot convert float NaN to integer

from OUTSIDE the guard. `guard_main` catches it and emits `gates=[]`, `observable=None` and
that interpreter string as `verdict_reason`. That is byte for byte the pathology the guard
was added to remove, reached by a different door.

## What has since been fixed, and what has not

The worker was patched at 13:27:52, after these runs started and while this study was being
written (sha256 2307d82be1e696b54ca68215583b3a732b7fcb66eeab771a17205a523c93b79a, 1699
lines). The patch moves the derived quantities INSIDE the guard and rejects by hand the
converged-to-nonsense outcomes that do not raise: a non-finite or non-positive V0, and a
non-finite or non-positive `relaxed_scale` or `a0`. It also adds a separate graded gate,
`the_fitted_volume_minimum_is_inside_the_scanned_window`, for the case where the fit is
arithmetically fine but is an extrapolation. Both of the `monotone` rows above are closed
by it. That is the right fix and it is a better fix than the three assertions this finding
originally proposed, because it keeps "the fit is garbage" and "the fit is a usable
extrapolation" apart instead of collapsing them.

HALF OF THE FINDING SURVIVES THE PATCH, and it is the half that publishes a number:

    the `maximum` row. V0 = 67.168298 A^3 -- positive, finite, INSIDE the scanned window --
    relaxed_scale = 0.999252, a0 fine. Every one of the new assertions passes and the new
    window gate passes too. The bulk modulus is NEGATIVE: -0.0691885 eV/A^3 = -11.1 GPa.

A negative B0 from a +-4 % isotropic scan means the cell sits at a MAXIMUM of E under
isotropic strain, not at a minimum: it is mechanically unstable against uniform dilation
under this potential, and `relaxed_scale` is the top of the hill. Nothing in the worker
checks the sign of B0. `bulk_modulus_is_the_right_size` computes
`b_error = 100*(-11.1 - 69.8)/69.8 = -115.9 %`, and because that gate is declared never to
fail a run -- "a modulus is not on the path from a barrier to a ranking" -- the status is
`warning`. Warnings do not change the verdict. So the run proceeds, relaxes the endpoints,
walks a band on a cell at the top of its own energy hill, and publishes a barrier with
verdict `supported`.

One line closes it, and it belongs in the same guard, not in the modulus gate:

    if not math.isfinite(bulk_modulus_gpa) or bulk_modulus_gpa <= 0.0:
        raise ValueError("the fit converged at a MAXIMUM of E(V) ...")

`the_equation_of_state_fitted` is the right name for it: a fit that found a maximum did not
find an equation of state. Leaving it in the modulus gate cannot work, because that gate is
correctly forbidden from failing a run -- a 30 % modulus error is a diagnostic, and a
NEGATIVE modulus is a different kind of statement wearing the same units.

## What it means for this study

Nothing here is standing on either half. All twelve pre-flight fits returned a positive V0
inside the scanned window with a POSITIVE B0 between 23.8 and 82.6 GPa and an a0 within
1.5 % of measurement (results/preflight/equation_of_state_all_pairs.json), and all six
published records carry a positive modulus. That is a fact about six cubic cells, not about
the guard. The surviving half is in outputs/decision.json risk_flags because the next
person to point this engine at a layered or lower-symmetry host is the one it will catch --
and a cell whose shape is wrong is exactly the case that produces a maximum under isotropic
strain.

## Provenance note

The records in results/ were re-run against the patched worker after the patch landed, and
each carries a `*.provenance.json` sidecar with the sha256 and mtime of the worker, the
registry fragment, src/contract.py and src/lane.py at the moment it was produced. The
record itself cannot say this: `request` hashes the parameters, not the code.

---

# ROUND 3 ADDENDUM: CLOSED, and the end-to-end paired run that proves it

Written 2026-09-26 after round 3. The body above is left exactly as it was, including where
it has since gone stale, because it is what was measured before the fix.

## The fix

One raise condition was added inside the guard that already existed in
`workers/uma_solid_migration_v2.py`, immediately after the V0 check:

    if not math.isfinite(bulk_modulus_gpa) or bulk_modulus_gpa <= 0.0:
        raise ValueError("the fit converged to V0 = ... with B0 = ... GPa, which is not a
                          positive bulk modulus, so the stationary point it found is a
                          MAXIMUM of E(V) under uniform dilation ...")

It comes out as the SAME named numerical gate, `the_equation_of_state_fitted`, that already
carried the raising fit and the negative V0 -- so the verdict is `inconclusive` and no
barrier is published. It was deliberately NOT put in `bulk_modulus_is_the_right_size`, for
the reason this finding gave.

## The measurement, which is a paired run and not a fit probe

The probe in the body above used a synthetic inverted parabola. Round 3 used the engine's own
reference case instead, so the comparison is against a record everyone has seen: take the
seven measured LiF energies from
`results/single_potential_control/Li_in_LiF_run_check_0.json`'s own diagnostics and reflect
them about their mean. That leaves the stationary point exactly where it was and turns it
upside down, which is what an isotropic scan of a cell whose SHAPE is wrong looks like. The
reflection was injected on SCRATCH COPIES of the worker, one built from the round-2 file and
one from the round-3 file, and both were run through `src/lane.py` `run_one` with the
reference request.

    ase 3.27.0, the fit alone:   V0 = 67.1758490 A^3   INSIDE the scanned [57.7517, 73.4262]
                                 relaxed_scale = 1.0096111
                                 B0 = -68.0385 GPa  (-197.5 % against the measured 69.8)

    ROUND-2 code, full run:      verdict `supported`
                                 barrier = 0.67462158203125 eV
                                 -- the reference barrier, BIT FOR BIT, because reflecting
                                    about the mean does not move the stationary point
                                 38 gates: 34 passed, 0 FAILED, 4 warning, 0 not_applicable
                                 267.7 s, contract.verify() True

    ROUND-3 code, same input:    verdict `inconclusive`
                                 no barrier
                                 26 gates: 24 passed, 1 FAILED, 0 warning, 1 not_applicable
                                 the single failure is `the_equation_of_state_fitted`, whose
                                 detail carries "V0 = 67.1758490125098 A^3 with B0 =
                                 -68.0384512958742 GPa"
                                 9.3 s, contract.verify() True

So the gate is decisive alone on this input, and the hole was real end to end and not only at
the fit call.

## One correction to the body above, in the honest direction

The body says a band on a mechanically unstable cell is published "with one warning". It is
two, and one of them names the problem. Measured on the round-2 run above:
`bulk_modulus_is_the_right_size` returned `warning` at -197.5 %, AND the shared physlite
Tier -1 screen raised `physlite:bound:bulk_modulus` -- "mechanical stability requires a
positive bulk modulus ... This bound has documented exceptions and is therefore not a
refutation". So something in the lane did notice. It did not matter: a `warning` does not move
a verdict, `escalation_required` was already True on that record through the permanent
vacancy-fraction warning that fires on EVERY record of this engine, and the barrier shipped
`supported` with zero failed gates. A flag that is already on cannot be a signal, which is the
same argument `contract.INAPPLICABLE_BY_DESIGN` exists for.

## What it means for this study, restated

Unchanged: nothing here ever stood on either half. All twelve pre-flight fits and all seven
regenerated records carry a positive V0 inside the scanned window and a positive modulus
between 23.8 and 82.6 GPa. The flag stays in `outputs/decision.json` `risk_flags`, marked
CLOSED IN ROUND 3 with the paired run above, because the next person to point this engine at a
layered or lower-symmetry host is the one the fix protects.
