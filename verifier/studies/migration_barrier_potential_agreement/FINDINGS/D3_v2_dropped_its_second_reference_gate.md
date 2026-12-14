# D3. `the_barrier_is_near_the_published_range` does not exist in v2

> **STATUS, 2026-09-26 (round 4).** The title and the body down to the `---` describe
> the code as it stood BEFORE round 3 and are kept unedited as the record of what was
> found. THE GATE WAS RESTORED IN ROUND 3 and is present on 7 of 7 records under
> `results/`. Read the ROUND 3 ADDENDUM below for what it is worth. Any other file in
> this study that cites "FINDINGS/D3" for the claim that the gate does not exist is
> citing the pre-round-3 body and is wrong; round 4 corrected those citations in
> `tools/pairs.py`, `tools/build_decision.py` and `FINDINGS/D5`.

The worker docstring, line 149:

    The second reference gate, `the_barrier_is_near_the_published_range`, is unchanged and
    abstains when the material carries no published barrier.

It is not unchanged. It is gone.

    $ grep -n the_barrier_is_near_the_published_range workers/uma_solid_migration.py
    577:            "name": "the_barrier_is_near_the_published_range",
    589:            "the_barrier_is_near_the_published_range", "physical",
    $ grep -n the_barrier_is_near_the_published_range workers/uma_solid_migration_v2.py
    149:The second reference gate, `the_barrier_is_near_the_published_range`, is unchanged

Line 149 is the docstring. There is no emission site anywhere in v2. `_reference_gates()`
(line 1441) returns exactly two gates, the lattice constant and the bulk modulus, and the
main gate list at line 1159 adds nothing else that reads a reference barrier. The data is
still plumbed all the way through -- `reference_barrier` is in MATERIALS for LiF (0.63-0.73
eV) and Li2O (0.30-0.50 eV) at lines 231 and 254, and line 909 copies
`crystal.get("reference_barrier")` off a supplied artifact into `spec` -- and then nothing
ever reads `spec["reference_barrier"]` again.

MEASURED, not read: results/single_potential_control/Li_in_LiF_run_check_0.json is a
`supported` LiF record with 36 gates. The list of gate names does not contain
`the_barrier_is_near_the_published_range`. LiF is the one material in this engine that
carries a published barrier range in its own table, and the record does not confront it.

WHY IT MATTERS MORE HERE THAN IT WOULD ELSEWHERE. v2's whole pitch is that the published
interval is the two-potential spread. A spread is a statement about agreement, and two
potentials trained on overlapping DFT datasets can agree closely and be wrong together:
the spread bounds the disagreement and says nothing at all about the bias. The ONE check
in the engine that could have caught a shared bias in the observable itself is the one that
disappeared. What is left is a confrontation on the LATTICE CONSTANT, which is a different
quantity, measured on a different curve, with no established transfer to the barrier.

So this study reports its barriers with no external confrontation on the barrier at all,
and says so in claim_boundary. LiF's 0.6746 eV does land inside the engine's own tabulated
0.63-0.73 eV window and Li2O's does land inside 0.30-0.50 -- but a human read those, not a
gate, and a reader who filters on `gate_summary` will never see that anything was checked.

Restoring it is a copy of v1's lines 575-593 into `_reference_gates`, which needs the
barrier passed in. It is not in this study's scope to make that edit.

## A sharper version of the same point, from this study's own numbers

`_reference_gates(primary, ...)` is called with the PRIMARY tier only. The check tier's
equation of state, lattice constant and modulus are computed and reported as diagnostics and
secondaries, and no gate is ever emitted for them. So even if
`the_barrier_is_near_the_published_range` were restored exactly as v1 has it, it would grade
the published potential and never the check one.

That is not hypothetical here. On LiF, the one material in this engine's table with a
published barrier range:

    UMA-S-1p1 (omat)  0.6746 eV   inside the tabulated 0.63-0.73 eV
    SevenNet-0        0.5360 eV   BELOW its lower edge

A restored gate would have looked only at 0.6746 and passed. The number that left the
window is the one no gate would ever have seen -- and it is half of the interval the study
publishes. (v1's gate widens the window by 0.15 eV on each side, so 0.5360 would clear the
widened form too; the point stands about which tier is graded, not about this particular
excursion's size.)

So the engine's reference confrontation, as designed AND as it would be if restored, grades
one of the two potentials whose disagreement is the whole output of a
`run_check_potential = 1` run. The fix for v2 is not just to restore the gate: it is to emit
it for both tiers, or to say in the gate's own text that it speaks for the published tier
only.

---

# ROUND 3 ADDENDUM: RESTORED, and it grades both potentials -- but read what it is worth

Written 2026-09-26 after round 3. The body above is left exactly as it was.

## What was done

`the_barrier_is_near_the_published_range` is ported back into `_reference_gates` in
`workers/uma_solid_migration_v2.py`, kind `physical`, abstaining `not_applicable` when the
material carries no published range -- v1's behaviour, because a novel coating chemistry
genuinely has no published barrier and must not fail for it. The false docstring sentence was
NOT deleted in place of the gate; the sentence is replaced by a paragraph that says the gate
was missing for two rounds, what that cost, and what the restored gate is worth.

The sharper half of this finding was taken as well. `_reference_gates` is still called with
the PRIMARY tier, so the restored gate is given the barriers explicitly and its condition
covers EVERY barrier the run measured: at `run_check_potential = 1` both potentials are in the
condition and both are printed in the detail. A straight port from v1 would have graded UMA
and never looked at SevenNet, which is the leg this finding showed leaves the tabulated range.

## What it is worth, measured -- and the answer is "less than it sounds"

The window is the tabulated range widened by `BARRIER_REFERENCE_WIDENING_EV = 0.15` eV a side.
That is v1's number and v1's stated reason (published barriers are themselves functional and
cell-size dependent over about that range), and it was NOT changed: narrowing it so that the
known SevenNet excursion fails would be choosing a bar after seeing the number it judges,
which is the defect class this whole review batch has been failing on.

    LiF   tabulated 0.63-0.73 eV, widened [0.4800, 0.8800] eV -- 0.40 eV wide, against a
          0.67 eV barrier, so a 30 % error in the barrier passes
          UMA-S-1p1 (omat)  0.674622 eV   inside the tabulated range        PASS
          SevenNet-0        0.535980 eV   0.0940 eV BELOW the tabulated 0.63 eV edge,
                                          0.0560 eV inside the widened one  PASS

    Li2O  tabulated 0.30-0.50 eV, widened [0.1500, 0.6500] eV
          UMA-S-1p1 (omat)  0.235489 eV   0.0645 eV BELOW the tabulated edge  PASS
          SevenNet-0        0.212311 eV   0.0877 eV BELOW the tabulated edge  PASS

    LiCl, Li2S, NaF, NaCl: no published range on the artifact, so the gate abstains
          (`not_applicable`, kind `physical`) on four of the six pairs.

So: NO leg of this study became `contradicted`, no tier assignment moved, and the selection in
`outputs/decision.json` is the same selection. The prediction inside this finding's own body --
"v1's gate widens the window by 0.15 eV on each side, so 0.5360 would clear the widened form
too" -- is confirmed. The restored gate catches a wrong lattice, a wrong hop or a wrong
sublattice; it does not catch a potential that is 0.09-0.14 eV off the literature, and a pass
is not an accuracy claim. The gate's own detail prints the tabulated range and every measured
barrier so the tighter comparison can be made by hand, which is the most this width can
honestly support.

## Does the abstention need `contract.INAPPLICABLE_BY_DESIGN`? Measured: no

The gate abstains on four of the six pairs, so the question is fair, and the round-3 change
request asked for it to be checked rather than assumed. Measured through
`contract.build_result` on the exact gate shape those four pairs produce -- cell_mode=0, no
curated modulus, no curated barrier, the permanent vacancy-fraction warning present:

    escalation_required WITHOUT the name in the frozenset : True
    escalation_required WITH    the name in the frozenset : True

It changes nothing, because `bulk_modulus_is_the_right_size` abstains on the same record and
the permanent `warning` gate escalates it anyway. Removing the permanent warning from the same
gate list: still True with the entry, and False only once BOTH reference-gate names are in the
frozenset -- which would be wrong, because it would silence the honest report that a novel
material was never checked against anything. So no `src/contract.py` edit is requested for
this name, and v1 has emitted the same gate with the same abstention without one.

## What is still not confronted

`_reference_gates` receives the PRIMARY tier for the lattice constant and the bulk modulus, so
at `run_check_potential = 1` the CHECK potential's a0 and B0 are published as secondaries and
diagnostics and no gate grades them. The barrier gate is the one exception now. The size of
that gap, on LiF: the check tier is +1.48 % in a0 against UMA's +0.96 %, and -24.05 % in B0
against UMA's -2.52 %. A check tier whose cell was far wronger than that would still supply
half of every published interval in this study with nothing failing. That is in
`outputs/decision.json` `risk_flags` and in the engine's own exclusions.
