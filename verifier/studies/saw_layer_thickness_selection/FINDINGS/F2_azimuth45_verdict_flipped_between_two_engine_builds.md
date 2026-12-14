# F2. The same azimuth-45 request changed verdict between two builds of the engine while
# its velocity did not move a digit

WHAT HAPPENED. The selected film and thickness (fused silica, f*h = 1301.32 m/s) was run at
`propagation_azimuth_deg = 45`, i.e. silicon (001) along [110], as a boundary probe. It was
run twice, a few hours apart, because the engine's author edited the worker and the registry
fragment during this study.

| build                              | verdict        | velocity (m/s)      |
|------------------------------------|----------------|---------------------|
| worker as of the morning           | `contradicted` | 4038.374858429629   |
| worker as of the afternoon         | `supported`    | 4038.374858429629   |

Identical to all sixteen printed digits. The entire difference is one gate:

* `the_zero_thickness_limit_recovers_the_bare_substrate_rayleigh_velocity`
  went from `failed` to `not_applicable`.

The new build's own detail text explains why, and the explanation is correct: at azimuth 45
the UNLOADED half-space has no guided sagittal root at all (the bare-substrate scan over
(1128.000, 4674.920) m/s finds none, because the familiar Si [110] surface wave near 5085
m/s is above the limiting velocity and is a pseudo-SAW), so the quantity the gate compares
against does not exist and the old build was grading a comparison it could not make. The fix
is right. The afternoon build also added `own_case_closed_form_tolerance` and stopped
emitting `the_closed_form_for_this_request_is_reproduced` on requests that have no closed
form.

WHY IT MATTERS FOR THIS STUDY. The engine's own exclusions state that NO reference leg
covers the in-plane rotation of the stiffness tensor: all four pinned legs run at azimuth 0.
So on a rotated request there is no independent number confronting the answer, and what
decides the verdict is gate bookkeeping. This study watched that happen: a number nothing
confronts had its verdict flipped by an edit that never touched the number. That is a
concrete illustration of the engine's declared hole, and it is the reason the whole design
frame here is pinned to azimuth 0 and the [110] direction is not offered as an alternative
mask orientation. The record is retained at `results/E_boundary/BOUND_azimuth45.json` with
role `negative_control`, and the verification tool asserts that no off-axis record is on the
decision path.

ALSO WORTH RECORDING. Every one of the sixteen evidence records was re-run against the
post-edit build and each reproduced its pre-edit velocity to all printed digits, so the edit
moved no physics. (Superseded in scope by the round-3 addendum below, which re-ran all 39.)

## ROUND-3 ADDENDUM: THE FLIP IS NOW A CONTROLLED MUTATION, AND THE BUILD SPLIT IS GONE

Two things in this finding were measurements of builds that no longer exist, so round 3
replaced them with measurements of the build that ships.

1. THE FLIP, RE-MEASURED BY MUTATION INSTEAD OF BY HISTORY. On a scratch copy of the shipped
   worker, revert exactly one clause of the gate in question --
   `applicable=(branch_code == 0 and bare_rayleigh is not None)` back to
   `applicable=(branch_code == 0)` -- and change nothing else. The sibling azimuth-45 request
   (gold on silicon (001), f*h = 800) then goes from `inconclusive` (51 gates, 47 passed / 1
   failed / 3 not_applicable, escalation_required True) to `contradicted` (47 passed / 2
   failed, escalation_required False), with that gate FAILED on a comparison it never made.
   The published velocity, 1191.6145879217759 m/s, is identical either way. That is the same
   phenomenon this finding recorded, reproduced on demand rather than remembered: on a
   rotated request nothing confronts the number, so the verdict lives entirely in the
   bookkeeping of a check that cannot run.

2. THERE IS NO LONGER A PRE-EDIT AND A POST-EDIT HALF OF `results/`. Round 3 re-ran all 39
   records from scratch against one build (the worker and fragment sha256 named in
   `outputs/decision.json::provenance.engine_build_the_records_were_produced_against`). The
   paragraph above about "the 23 coarse reachability records ... are the pre-edit build" no
   longer describes this directory, and the verification tool's check changed with it: it now
   asserts that every record carries the round-3 resolved bars (`love_limit_tolerance` 1e-06,
   `scan_density_shift_tolerance` 1e-07, `zero_thickness_limit_tolerance` 1e-03,
   `own_case_closed_form_tolerance` 1e-06), which no earlier build of this engine produces.

The conclusion of this finding is unchanged and is the reason the design frame is pinned to
azimuth 0: `propagation_azimuth_deg != 0` is covered by no reference leg.
