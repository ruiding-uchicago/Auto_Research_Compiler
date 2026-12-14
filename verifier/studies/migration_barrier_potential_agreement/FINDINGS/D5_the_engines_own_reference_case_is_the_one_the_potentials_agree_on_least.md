# D5. The engine's reference case is the pair the two potentials agree on LEAST

The tier, ordered by the quantity it is cut on -- the two-potential barrier spread, one
process, one cell, `run_check_potential = 1`, (2,2,2), 5 images, `cell_mode = 0`:

    pair          UMA E_mig   7net E_mig    spread   decades   tier
    Na_in_NaCl      0.6586      0.6521      0.0065      0.11   A
    Li_in_Li2O      0.2355      0.2123      0.0232      0.39   A
    Li_in_Li2S      0.3181      0.2893      0.0287      0.49   A
    Na_in_NaF       0.7793      0.7431      0.0362      0.61   A
    Li_in_LiCl      0.4949      0.5794      0.0845      1.43   A
    Li_in_LiF       0.6746      0.5360      0.1386      2.34   B

`decades` is the spread on the engine's own 16.9035 decades of conductivity per eV at
298.15 K. CORRECTED IN ROUND 4: this line said 16.87 and called it "the engine's own"; the
engine's own value is the secondary `decades_of_conductivity_per_eV_of_barrier` =
16.903498861044426, which recomputes as 1/(8.617333262e-5 * 298.15 * ln 10). Only one
`decades` entry moved (Li_in_LiCl, 1.42 -> 1.43). Li_in_Li2S's spread is also corrected from
0.0288 to 0.0287 -- 0.02874755859375 eV read off the record, which rounds down at four
decimals; no tier moved on either correction. Tier A is spread <= 0.10 eV, tier B <= 0.25 eV; both boundaries are the engine's
own arithmetic (see PREREGISTERED.json).

## The result is the reverse of the expectation on both axes

LiF is the last pair anyone would have predicted at the bottom of that table. It is v1's
reference case. It is the one material in the engine's `MATERIALS` table carrying a measured
lattice constant, a measured bulk modulus AND a published barrier range. It is the case the
engine's own exclusions nominate as the first thing to run: "The first real run should be a
single potential at cell_mode 0 on LiF (2,2,2), which is v1's reference case." It is the
simplest cell in the set -- a two-ion rocksalt basis with the hardest, least polarisable
anion. And its two-potential spread is 21 times NaCl's and the only one in the set above the
tier-A ceiling.

And NaCl, a sodium host put into the declared set as a TRANSFER PROBE -- on the explicit
suspicion, written down before any band ran, that two potentials trained mostly on
lithium-containing inorganic data might agree with each other only about lithium -- has the
tightest spread of all six.

So: the agreement is not lithium-specific, and the pair the engine knows best is the pair
its two potentials know least alike. Neither of those was the comfortable answer, and neither
could have been reached by running the reference case alone, which is what the engine's
exclusions ask for and what a study built only to demonstrate that the engine works would
have done.

## What is NOT concluded from it

THE A/B SPLIT ON LiF IS NOT RESOLVED. It misses the tier-A ceiling by 0.0386 eV, and the
discretization error -- which nobody has measured for any of these pairs, and whose only
existing estimate is v1's own ISOTROPIC (2,2,2)->(3,3,3) difference on LiF, 0.042 eV -- is
LARGER than that margin. So LiF's tier-B assignment is published as a tie: "the widest
spread in the set, at or about the boundary", not "demonstrably worse than tier A".

AND IT IS NOT THE ONLY UNRESOLVED ONE. The first draft of this finding said the other five
pairs "sit inside tier A even if 0.042 eV is added to every one of them", and that was
WRONG -- it was written from the shape of the table rather than from the arithmetic.
Li_in_LiCl sits at 0.0845 eV, and 0.0845 + 0.042 = 0.1265 eV, which is tier B. So TWO of the
six tier assignments fail to survive the only published estimate of the error this study does
not measure:

    pair          spread    tier at spread-0.042   tier at spread+0.042   resolved
    Na_in_NaCl    0.0065    A                      A                      yes
    Li_in_Li2O    0.0232    A                      A                      yes
    Li_in_Li2S    0.0287    A                      A                      yes
    Na_in_NaF     0.0362    A                      A                      yes
    Li_in_LiCl    0.0845    A                      B                      NO
    Li_in_LiF     0.1386    A                      B                      NO

`tier_is_resolved_against_that_error` is false for those two in
outputs/decision.json::selected_design.tier_assignment, and both are published as ties. The
error cuts in the direction that costs the study a claim, and saying so is cheaper than
having a reviewer find it.

WHAT SURVIVES 0.042 eV: the ordering of magnitudes -- LiF's spread is 21x NaCl's -- and the
tier of the four pairs above.

NOTHING HERE SAYS EITHER POTENTIAL IS WRONG ABOUT LiF -- but the reason this finding gave
for that was FALSE and is retracted below.

## RETRACTION, 2026-09-26 (round 4)

This finding was written before round 3 restored `the_barrier_is_near_the_published_range`
and it was not revisited when the gate landed. THREE SENTENCES ARE RETRACTED. They are
quoted here rather than quietly overwritten, because the whole point of a dated finding is
that a reader can see what it used to say.

RETRACTED (1): "`the_barrier_is_near_the_published_range` does not exist in v2
(FINDINGS/D3), so no gate confronted 0.6746 or 0.5360 against the tabulated 0.63-0.73 eV."
KILLED BY the record this finding is about. `results/two_potential_agreement/Li_in_LiF.json`
carries that gate with status `passed`, kind `physical`, and this in its detail:

    E_mig = UMA-S-1p1 (omat) 0.6746 eV, SevenNet-0 0.5360 eV, against a published
    0.63-0.73 eV for LiF

So BOTH numbers were confronted against the tabulated range, by a gate, on this record.

RETRACTED (2): "a restored gate would have graded only the first of them, because
`_reference_gates` is called for the published tier alone." KILLED BY the same detail
string, which prints and grades both legs. `_reference_gates` is indeed still called with the
primary tier for the lattice constant and the bulk modulus, but the barrier gate is handed
both barriers explicitly and its condition covers every barrier the run measured. Grading
both legs was the sharper half of FINDINGS/D3 and it was taken; this finding predicted it
would not be.

RETRACTED (3): "no external confrontation on the barrier exists in any record here." KILLED
BY the gate being present on 7 of 7 records under `results/`: `passed` on the control and on
both prototype pairs, `not_applicable` on the four supplied pairs, which carry no published
range because `tools/pairs.py` does not supply one (see that file's own round-4 correction --
supplying one WOULD now grade).

## What survives the retraction, and it is the conclusion, not the reason

WHAT THE GATE ACTUALLY BUYS HERE, MEASURED, is far less than "the engine can now say a
potential is wrong about LiF". Its window is the tabulated range widened by 0.15 eV a side,
so on LiF it is [0.4800, 0.8800] eV -- 0.40 eV wide against a 0.67 eV barrier. UMA's
0.674622 eV passes. SevenNet-0's 0.535980 eV is 0.0940 eV BELOW the tabulated 0.63 eV edge
and still 0.0560 eV inside the widened one, so IT PASSES TOO. On Li2O both legs sit below
the tabulated 0.30 eV edge (0.235489 and 0.212311 eV) and both pass. So NO leg of this study
is contradicted, NO tier assignment moved when the gate was restored, and the selection in
`outputs/decision.json` is the same selection it was. A human reading the detail can still
see that UMA's LiF barrier is inside the tabulated range and SevenNet-0's is below it; the
gate prints both so that reading needs no re-run. What the gate is worth at this width is a
wrong lattice, a wrong hop or a wrong sublattice -- not a 20 % error in a potential -- and a
pass is not an accuracy claim.

AND IT IS STILL NOT A RANKING OF THE SIX HOSTS. The barriers in that table are not comparable
as absolute migration energies: the only external confrontation on the barrier that any
record here carries is that 0.40 eV-wide window, which is coarser than the differences
between the six barriers, four of the six records have no published range at all so the gate
abstains on them, and the interval each pair carries is model spread with no discretization
term. That conclusion is unchanged; the sentence that used to support it ("no external
confrontation on the barrier exists in any record here") was false and is retracted above.
