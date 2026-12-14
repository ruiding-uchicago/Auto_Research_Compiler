#!/usr/bin/env python3
"""Registry fragment for `slab_mode_eigengate`.

ENTRY is the dict that belongs in `ENGINES` in src/engines.py under the key
"slab_mode_eigengate". SHARED_FILE_EDITS lists the changes to shared files that the merge
needs, with the reason for each.

PROCESS NOTE, not a property of the engine: the independent review of this engine lost one
round of eleven probes because the session scratchpad is shared between the parallel
verifier agents and another agent overwrote the shared defaults.json with its own engine's
parameters -- every probe came back `KeyError: 'wavelength_um'`. The review re-ran under a
private subdirectory. Anyone running these agents in parallel should give each one its own
scratchpad subdirectory; nothing in the lane or in this engine needs changing for it.
"""

from __future__ import annotations

import os
from pathlib import Path

LANE = Path(__file__).resolve().parents[1]
WORKSPACES = Path(
    os.environ.get("PHYSROUTE_WORKSPACES_ROOT", str(LANE.parent))
).expanduser().resolve()
WORKERS = LANE / "workers"


ENTRY = {
    "title": "Guided TM modes of a uniaxial slab on a substrate as a 1-D transcendental "
             "eigenproblem, confronted with the exact closed-form inversion, the isotropic "
             "retarded limit, the non-retarded asymptote and an independent "
             "finite-difference eigensolve of the same differential equation",
    "domain": "electromagnetics",
    "interpreter": str(LANE / ".venv-lane" / "bin" / "python"),
    "worker": str(WORKERS / "slab_mode_eigengate.py"),
    "library": "none; from-scratch 1-D eigensolver on hand-rolled bisection, plus a "
               "hand-rolled finite-difference eigensolve (LDL^T inertia count for the "
               "eigenvalues, inverse iteration by the Thomas algorithm for the "
               "eigenvectors), with numpy used only for array assembly and the "
               "depth-profile quadrature",
    "scope": (
        "The TM (p-polarised) guided-mode dispersion of one uniaxial slab of thickness d "
        "with in-plane permittivity eps_t and out-of-plane eps_z, on an isotropic substrate "
        "under an isotropic cover, at one real frequency. The anisotropic wave equation "
        "gives k_z^2 = k0^2 eps_t (1 - N^2/eps_z) inside the slab and a_j = k0 sqrt(N^2 - "
        "eps_j) outside, and the two TM boundary conditions -- H_y and (1/eps) dH_y/dz "
        "continuous -- give tan(k_z d)(p^2 - q_c q_s) = p(q_c + q_s) with p = k_z/eps_t, "
        "q_j = a_j/eps_j, which for a vacuum cover is tan(k_z d)(p^2 - a1 a3/eps_s) = "
        "p(a1 + a3/eps_s). That form is solved in its pole-free equivalent k_z d = l pi + "
        "atan2(q_c, p) + atan2(q_s, p) by bisection on a bracket derived from the window, "
        "continued in thickness from a limit where the root is known analytically -- the "
        "closed-form cutoff thickness for eps_z > 0, the non-retarded closed form for "
        "eps_z < 0. The published branch is classified from its depth profile's node count "
        "and never from the root index. FOUR references, and they are not equally "
        "independent: the exact closed-form inversion of the dispersion relation for the "
        "thickness that supports a chosen index, and the exact retarded three-layer "
        "dispersion in the isotropic limit on a fixed internal leg (eps 4.0 on eps 2.25 at "
        "1.55 um, N = 1.8 recovered to 3.5e-13 relative), BOTH of which invert the same "
        "equation through the same k_z and phase-deficit code as the answer and so test the "
        "root finder rather than the equation; the non-retarded beta ~ 1/d ladder of a "
        "hyperbolic slab, which does not share k_z but exists only for eps_out_of_plane < "
        "0; and a finite-difference eigensolve of the differential equation itself, "
        "-d/dz((1/eps_t) dH/dz) - k0^2 H = -(beta^2/eps_z) H, on a flux-conservative "
        "interface-aligned grid with beta^2 taken as an eigenvalue by inertia counting, "
        "which shares no line with the transcendental form and is the only one of the four "
        "that a systematic error in the dispersion relation cannot cancel out of "
        "(Richardson-extrapolated from 200 and 400 cells across the slab it reproduces the "
        "reference case to 3.7e-11 relative). That fourth leg is COST-CAPPED and therefore "
        "not universal: its box must hold the mode's evanescent tail, whose length diverges "
        "as a slab approaches its cutoff, so above fd_max_total_cells the leg is refused "
        "before it is built and its gate reports not_applicable with the required cell count. "
        "The band in which that happens, and what is unconstrained inside it, is named in the "
        "exclusions rather than left to be inferred."
    ),
    "exclusions": [
        "REAL PERMITTIVITIES ONLY. There is no loss anywhere in this engine, so there is no "
        "linewidth, no propagation length, no quality factor and no leaky or quasi-bound "
        "root. A polariton whose damping matters is outside this, and the guided indices "
        "here are the lossless limit of the real ones rather than an approximation to them.",
        "ONE SLAB AND ONE SUBSTRATE. No multilayer stack, no buffer or spacer layer, no "
        "metallic back reflector and no second anisotropic film. A supported-film "
        "measurement with an oxide underlayer is three interfaces, not two.",
        "TM ONLY. TE modes of a uniaxial slab with the axis along z see only eps_t and obey "
        "a different, simpler dispersion relation; nothing here is a statement about them, "
        "and a measurement that mixes polarisations is not one run of this engine.",
        "ONE FREQUENCY, NON-DISPERSIVE. The permittivities are numbers the caller supplies, "
        "not functions of frequency, so a polariton BAND or a group velocity is many runs "
        "of this engine and a finite difference between them, never one record. Nothing "
        "here differentiates the dispersion relation.",
        "eps_in_plane MUST BE POSITIVE, and this is a refusal rather than a limit. With "
        "eps_t < 0 the quantity p = k_z/eps_t changes sign, both branch phases move from "
        "(0, pi/2) into (pi/2, pi), the node count stops being the branch label, and the "
        "surface-polariton pair appears alongside the volume branches. That is a different "
        "engine and this one refuses the request instead of mislabelling its roots.",
        "A HYPERBOLIC SLAB (eps_z < 0) HAS A BACK-BENT SECOND ROOT PER BRANCH once it is "
        "thick enough that k_z(n_sub) d already exceeds the phase deficit at the substrate "
        "light line, and the two roots have the SAME node count, so the field does not "
        "separate them either. Only the continuation from the analytic limit decides which "
        "one is meant. Measured on the shipped defaults: branch l = 0 has one root up to "
        "about 730 nm, two between 730 nm and about 1148 nm, and none above -- the pair "
        "annihilates at a fold and the mode ceases to exist as a bound state. Above the "
        "fold the engine refuses the run as out of envelope rather than reporting one of a "
        "merging pair. An earlier version of this entry claimed the refusal band widens as "
        "branch_scan_points falls; that was never measured and it is not true. Measured at "
        "600 and at 6000 scan points the boundary does not move at all -- 1148 nm is "
        "answered and 1149 nm refused at both -- and a direct 400001-point scan of the "
        "branch function puts the fold between 1148.7 and 1149 nm (its minimum is at scan noise, "
        "6.4e-08 at 1148.0 nm and 2.3e-08 at 1148.7 nm, and jumps to 2.8e-05 at 1149.0 nm), "
        "so the refusals at 1149 nm and above are physically correct rather than "
        "conservative and no false refusal has been constructed. What a caller near the "
        "fold does need is CONTINUATION STEPS, and ONLY those: an earlier version of this "
        "entry said 1148 nm 'needs continuation_steps = 400 as well as branch_scan_points = "
        "6000', and the second half of that is not true. Measured all four ways: "
        "continuation_steps = 400 at the DEFAULT 600 scan points is supported at "
        "2.0163783108094346 +/- 0.050702637448453935; branch_scan_points = 6000 at the "
        "default 48 steps is inconclusive on the step guard; the defaults alone are "
        "inconclusive on the step guard; and both together are supported at "
        "2.0163783108094337 +/- 0.05070258590567678. The scan points change the answer only "
        "in its sixteenth digit and the half-width in its eighth, and they change no verdict. "
        "A golden case should still pin both, so that the recorded digits are reproducible, "
        "but the step count is the one that is load-bearing.",
        "THE NON-RETARDED ASYMPTOTE DOES NOT EXIST FOR eps_out_of_plane > 0. For an "
        "ordinary anisotropic dielectric slab k_z is imaginary in the k0 -> 0 limit and "
        "there is no electrostatic guided branch to be an asymptote of, so that reference "
        "gate reports itself not_applicable on every such run. One of the four reference "
        "confrontations is therefore absent for a dielectric slab and present for a "
        "hyperbolic one, and it happens to be the one of the first three that does NOT "
        "share the k_z implementation -- which is why the finite-difference leg matters most "
        "on exactly the dielectric case. See the next exclusion.",

        "A SYSTEMATIC ERROR IN THE DISPERSION RELATION SMALLER THAN ABOUT ONE PART IN 10^6 "
        "IS NOT CONSTRAINED BY ANY GATE HERE, and this is a hole rather than a limit, so it "
        "is named. The closed-form inversion and the isotropic-limit legs both compute their "
        "reference THROUGH the same Slab.kz and Slab.phase_deficit that produce the answer, "
        "so an error in either cancels between the two sides exactly; the electrostatic leg "
        "does not, but it is not_applicable for eps_out_of_plane > 0; the two field-level "
        "physical gates bite only at their own 1e-5 and 1e-6 tolerances; and the "
        "finite-difference eigensolve, which is the sharp one, is limited by its own O(h^2) "
        "convergence to the 1e-6 declared in fd_check_tolerance (worst legitimate gap "
        "observed on any case: 1.077e-07, at 1148 nm). WHERE EXACTLY IT ESCAPES, LOCATED BY "
        "MUTATION THIS ROUND: scaling Slab.kz by 1 + 1e-6 is CAUGHT -- the reference case "
        "publishes 37.07372315011136, 1.28e-06 relative and 20.1 published half-widths out, "
        "and the FD gate FAILS at 1.283e-06 with its refinement ratio still 5.745, verdict "
        "inconclusive. The escape sits just under that bar: 1 + 7e-7 on Slab.kz publishes "
        "37.0737374249761, which is 8.984e-07 relative and 14.1 published half-widths from "
        "the true 37.07377073297515, with verdict `supported`, escalation_required FALSE, "
        "ZERO failed gates, and the FD gate PASSING at a gap of 8.984e-07 against its own "
        "1e-6 bar (ratio 5.04). THIS HOLE IS OPEN AND IS NOT CLOSED IN THIS ROUND, and it is "
        "not closable by tightening fd_check_tolerance alone, because that bar already sits "
        "at the FD leg's own O(h^2) error on the default grid -- it needs a sharper "
        "independent reference. For the historical record: before the finite-difference leg "
        "existed, 1 + 1e-6 came back `supported` on all sixteen gates, and 1 + 1e-5 on the "
        "900 nm dielectric case came back `supported` on fifteen with the answer fifty "
        "half-widths out (re-run this round on the current code, 1 + 1e-5 there is now "
        "inconclusive with the FD gate failing at 1.718e-06). A "
        "caller who needs better than a part in 10^6 must raise fd_reference_cells and lower "
        "fd_check_tolerance together, re-run, and read the refinement ratio in that gate's "
        "detail rather than its status. Note also what the finite-difference leg does NOT "
        "decide: it confronts the equation, not the branch choice. Both roots of a fold pair "
        "are genuine eigenvalues of the same operator with the same node count, and that was "
        "RE-MEASURED this round because the cost cap invalidated the thickness an earlier "
        "version of this exclusion quoted. With the selection in track() (the inline "
        "min(roots, key=lambda r: abs(r - n_prev))) mutated to roots[0]: at d = 900 nm the "
        "engine publishes the low root 1.4823990061802812 and the FD gate PASSES it at "
        "2.475e-11 relative with a refinement ratio of 4.00, and at d = 1000 nm it publishes "
        "1.542808907251613 and the gate passes at 1.082e-10 -- in both cases while the step "
        "guard, the naive-tracker gate and both inversion gates FAIL and the verdict is "
        "inconclusive. WITHDRAWN AND CORRECTED: this exclusion used to say the same mutation "
        "at d* = 765.687 nm made that gate pass 'at 2.71e-11 on the wrong root 1.4505438'. "
        "On the code as shipped it does not pass there -- it is NOT_APPLICABLE, because the "
        "low root 1.4505438248244011 sits a hair above the substrate light line "
        "sqrt(eps_s) = 1.4491377, the three boxes come to [103792, 207583, 16466] cells and "
        "the largest is over fd_max_total_cells = 100000. The hop is still caught there "
        "(same four gates failed, inconclusive, published 1.4505438248244011); only the "
        "sentence was stale. Root-hopping and a wrong "
        "dispersion relation are different errors and each has its own gates. What that "
        "leg no longer does is abstain on a LARGE error: its scan window runs from the "
        "substrate light line to 1.3 x the published index for eps_out_of_plane < 0, so a "
        "published index more than about 30 % below the true eigenvalue used to leave the "
        "scan empty, which the leg reported as 'box not built' and the gate as "
        "not_applicable -- the gate switching itself off on exactly the errors it exists "
        "for. Measured at Slab.kz x 1.5 (published 21.4819469478 against a true "
        "37.0737707) and x 2.0. An empty scan is now re-run over a tight window around the "
        "published root at eight times the density, and if that finds nothing the gate "
        "FAILS: both mutations now come back contradicted.",

        "FOR A BARELY BOUND SLAB THE FINITE-DIFFERENCE LEG DOES NOT RUN, AND FOR "
        "eps_out_of_plane > 0 THAT LEAVES NO GATE AT ALL ON THE DISPERSION RELATION. This "
        "is a hole, not a limit, and it is the price of bounding the leg's cost. The box has "
        "to hold the mode's evanescent tail: each padding side needs "
        "fd_padding_decay_lengths/(a_j h) cells with h = d/fd_reference_cells and a_j = k0 "
        "sqrt(N^2 - eps_j), and a_j GOES TO ZERO as a mode approaches its cutoff and stops "
        "being bound, so the cell count diverges on an ordinary thin dielectric slab while "
        "the answer itself stays a millisecond of bisection. RE-MEASURED THIS ROUND on this "
        "machine, because an earlier version of this exclusion quoted wall times from "
        "another one and one verdict wrongly. Uncapped on the eps_t = 4.0 / eps_z = 6.25 / "
        "1.55 um leg (default eps_substrate = 2.1, closed-form cutoff printed as 181.684 nm), "
        "coarse-grid cells and the whole request's wall time: 885 cells / 0.40 s at 900 nm, "
        "5,115 / 0.72 s at 300 nm, 70,321 / 5.12 s at 190 nm, 439,095 / 28.4 s at 183 nm, and "
        "3,262,015 / 757.7 s at 181.6845 nm. THAT LAST NUMBER CORRECTS A CLAIM: 757.7 s is "
        "84 % of the lane's 900 s worker budget and the request FINISHED, so `budget_exceeded` "
        "was not observed on this machine and is no longer claimed -- a slower machine or a "
        "thinner slab would go over, which is still why the cap exists. A SECOND CORRECTION: "
        "181.6845 nm is INCONCLUSIVE, not supported, because the step guard reports an "
        "infinite fractional step at step 1 and the tangent residual is 3.629e-08 against "
        "1e-10; there the cap buys back 757 s of runtime, not a verdict. 190 nm and 183 nm ARE "
        "supported with escalation_required = true. fd_max_total_cells now refuses the box "
        "before it is built (183 nm: 28.4 s -> 0.31 s; 181.6845 nm: 757.7 s -> 0.31 s), the "
        "gate reports not_applicable with the required cell count, and the run raises "
        "escalation_required. THE PRICE, NAMED: on that dielectric leg the cap bites at and "
        "below 193.4 nm -- boundary located by scanning, 100,338 cells at 193.4 nm refused "
        "against 99,503 at 193.5 nm built, i.e. within 6.45 % of cutoff, correcting an "
        "earlier \"below about 194 nm ... about 7 %\" -- and in that band NOTHING in this "
        "engine constrains a systematic error in Slab.kz or Slab.phase_deficit -- the two "
        "inversion legs cancel it exactly, the electrostatic leg is not_applicable because "
        "eps_out_of_plane > 0, and only the two field-level gates at their own 1e-5 and "
        "1e-6 bars remain. A factor 1 + 1e-6 on Slab.kz is worth 1.28e-06 relative in the "
        "published index, 20.1 published half-widths. The gate is deliberately NOT "
        "added to the lane's INAPPLICABLE_BY_DESIGN set, because a barely-bound slab is an "
        "unusual request rather than the healthy default path and the flag should fire. Both "
        "escapes are caller parameters and both were RE-RUN this round at 190 nm: "
        "fd_max_total_cells = 2e6 restores the gate (supported, FD gate passed, 5.12 s) and "
        "so does fd_reference_cells = 100 (supported, FD gate passed, 2.91 s), on the "
        "identical value 1.4498804576571662. The worst bounded cost found anywhere at the "
        "default cap is 3.76 s, at 193.5 nm on a 99,503-cell box, against 0.59 s for the "
        "reference case on its 5,555-cell box; an earlier version said 6.6 s at 195 nm, and "
        "195 nm measures 3.34 s. "
        "FOR eps_out_of_plane < 0 THE BAND IS NARROWER BUT NOT ABSENT, AND IT IS THE FOLD "
        "PAIR. An earlier version of this exclusion said 'no hyperbolic case run so far has "
        "hit the cap, the widest being the 1148 nm fold case at 11,084 cells'. The 11,084 is "
        "correct for the PUBLISHED root and the rest understated the cap, so the interaction "
        "was measured with fd_box_cells on the hyperbolic defaults (eps_t = 4.9, "
        "eps_z = -3.0, eps_s = 2.1, vacuum, 12.5 um, l = 0, fd_reference_cells = 200, "
        "fd_padding_decay_lengths = 12, all three boxes priced as fd_reference prices them). "
        "(i) ON THE PUBLISHED (HIGH) ROOT THE CAP NEVER BITES in the range this engine "
        "answers: 400 thicknesses scanned from 1 nm to 1148.7 nm give a largest box from "
        "5,547 cells (50 nm) to 11,312 cells (1148.7 nm; 11,084 at 1148 nm), against the "
        "100000 cap -- about a factor 8.8 in hand at the worst point. (ii) ON THE LOW MEMBER "
        "OF THE FOLD PAIR IT BITES OVER ROUGHLY 730-805 nm, which contains the engine's own "
        "reference-1 thickness d* = 765.687 nm. Above the pair onset at 730.03 nm that root "
        "sits a hair over the substrate light line sqrt(eps_s) = 1.4491377 (1.4491377 at "
        "730.03 nm, 1.4505438 at 765.687 nm, 1.4545586 at 800 nm), so a_substrate is nearly "
        "zero and the box diverges for the same reason it does at a dielectric cutoff, inside "
        "a slab that has no cutoff: 13,093,563 cells at 730.03 nm, 7,504,686 at 731, "
        "2,456,504 at 733, 207,583 at 765.687, 106,843 at 800, and 99,823 at 805 nm, which is "
        "the first one under the cap -- boundary between 804 nm (101,152, refused) and 805 nm "
        "(99,823, built); 44,076 by 900 nm and 12,139 by 1148 nm. (iii) WHAT IT COSTS: the "
        "low root is only reached by a root HOP, so 730-805 nm is exactly where the FD leg "
        "cannot confirm-or-deny a hopped answer -- but it does not leave the hop unopposed "
        "(measured at d* = 765.687 nm with track() mutated to roots[0]: four gates fail and "
        "the verdict is inconclusive), and unlike the eps_out_of_plane > 0 case the "
        "electrostatic leg IS applicable there and passes its rate test. What is lost in that "
        "band is the one reference sharing no line with the transcendental form, so a "
        "systematic error in Slab.kz is again constrained only at the field-level gates' 1e-5 "
        "and 1e-6 bars, worth 1.28e-06 relative (20.1 published half-widths) on the reference "
        "case. The same two escapes apply.",

        "THE INDEPENDENT ENUMERATOR'S SCAN WINDOW USED TO BE READ OFF THE TRACKER IT "
        "CHECKS. It was n_max_enum = max(branch_roots) * 1.05, i.e. a completeness check "
        "searching a range set by the very output whose completeness it certifies, which "
        "cannot see a branch the tracker missed entirely. The upper end is now the LARGER of "
        "that and a bound that never touches the tracker: sqrt(eps_out_of_plane) for a "
        "dielectric slab (the hard top of the bound window, with nothing above it) and 1.1 x "
        "the non-retarded closed form of the highest branch asked for, for a hyperbolic one. "
        "Taking the larger means the window can only grow, so no request loses a root it "
        "used to find, and the gate's detail prints both candidates and which one won. The "
        "condition was also only half a completeness test -- it asked the enumerator to find "
        "AT LEAST as many roots as the tracker produced, which a tracker returning three of "
        "four branches satisfies -- so the gate now also requires every node-count LABEL the "
        "enumerator finds below the number of branches REQUESTED to be matched by a tracked "
        "root. Labels rather than positions, so the fold pair (two genuine roots with the "
        "same node count, owned by the multiplicity gate) does not trip it, measured passing "
        "at 1148 nm and 1135 nm; and requested rather than delivered, so branches_to_enumerate "
        "= 1 on a dielectric slab whose window holds two does not trip it either, measured "
        "passing at 1, 4 and 8. Mutation-tested: with the branch loop cut short so the "
        "tracker silently returns three of the four branches asked for, the gate FAILS and "
        "names label 3 at 183.83443 -- while the same mutation under the OLD tracker-set "
        "window comes back `supported` with no failed gate, which is the measurement that "
        "makes the window change load-bearing rather than cosmetic. ONE "
        "PUBLISHED NUMBER MOVED: the same enumeration_grid_points now span a slightly wider "
        "window, so the enumerator's own root shifts at its bisection tolerance and the "
        "interval that is widened onto it shifts with it. The reference-case half-width goes "
        "from 2.3634364474389713e-06 to 2.3634264252336834e-06, a change of 1.0e-11 in N and "
        "seven orders below the half-width itself, measured by reverting that one line; the "
        "published value 37.07377073297515 and every other case's value and verdict are "
        "unchanged. What this does NOT fix: the enumerator still shares Slab.kz and "
        "Slab.f_tan_cleared with the tracker, so it confronts the root finder and not the "
        "equation. Only the finite-difference leg does the latter.",

        "THREE REACHABLE INPUTS MAKE GATES FAIL ON PHYSICS THAT IS FINE, all of them in "
        "the conservative direction -- a correct answer comes back inconclusive, never the "
        "reverse -- and all three RE-RUN this round with their FULL failed-gate lists, "
        "because an earlier version of this exclusion named only the finite-difference gate "
        "and two of the three runs are dirtier than that. (1) fd_padding_decay_lengths = "
        "2.0, its declared hard floor, on the reference case: gap 9.693e-03, ratio 0.9945 "
        "(the box is too SHORT, and because both grids are truncated at the same physical "
        "width, refining cells cannot shrink that error, so the ratio collapses to 1 and "
        "looks exactly like a wrong root). FAILED: exactly one gate, the FD gate. "
        "(2) mode_order_index = 40 at slab_thickness_nm = 20: gap 7.772e-03, ratio 1.334, "
        "node count 40 correct (200 cells is about five per half-period of a 40-node mode, "
        "so it is the slab grid that has not converged). FAILED: TWO gates -- the FD gate "
        "AND the_local_tan_form_tracker_stays_on_the_same_branch, on a published root of "
        "9966.41935191608. (3) eps_out_of_plane = -10000: gap 2.056e-06 against the 1e-6 bar "
        "with a ratio of 3.914, i.e. cleanly second order and simply not yet inside the bar. "
        "FAILED: THREE gates -- the FD gate AND "
        "the_tolerance_ladder_bounds_the_distance_to_the_exactly_inverted_root AND "
        "the_exactly_inverted_root_is_recovered_to_the_declared_tolerance, on a published "
        "root of 2809.0889008316417. The FD gate's failure text names all three causes and "
        "prints the ratio, the padding and the measured padding sensitivity, but a reader "
        "who goes by the status alone will read any of them as a wrong answer -- and a "
        "reader told only about the FD gate will be surprised by the other two names.",
        "THREE 1e-6 BARS ARE WRITTEN INTO THE SOURCE RATHER THAN EXPOSED AS PARAMETERS, and "
        "an earlier accounting of this engine named only one of them. They are: "
        "the_root_tolerance_ladder_is_converged (last_step <= 1e-6 * abs(value)); "
        "the_local_tan_form_tracker_stays_on_the_same_branch (naive_gap <= 1e-6, already a "
        "relative difference); and the_independent_enumeration_reproduces_the_branch_ladder "
        "(enum_match <= 1e-6 for the published branch, plus abs(t - r) <= 1e-6 * abs(t) for "
        "the node-count LABEL match). None is computed from the array it judges -- each "
        "compares two numbers made by different code paths against a constant -- but a "
        "caller who needs a different bar on any of the three has to edit the worker, not "
        "pass a parameter. Every other tolerance in this engine is in `params` above with a "
        "declared hard range.",
        "THE PUBLISHED ANGLES ARE PROJECTIONS OF THE EIGENVALUE, NOT INDEPENDENT ANSWERS. "
        "`hyperbolic_ray_angle_deg` is atan(beta eps_t / (k_z |eps_z|)), the direction of "
        "time-averaged S_x/S_z, and `wavevector_zenith_angle_deg` is atan(beta/k_z); they "
        "are the same number twice, seen through two conventions, and neither is a "
        "far-field pattern computed by this engine. A far-field null also involves the "
        "source, the aperture and the substrate, none of which are here.",
        "THE TOTAL POWER FLUX CAN COME OUT NEGATIVE and is published as a diagnostic "
        "secondary rather than gated. S_x goes as beta/eps_z(z) |H_y|^2, so a slab with "
        "eps_z < 0 contributes backward flux while both evanescent tails contribute "
        "forward; on the shipped defaults the total is -0.0719 in the engine's arbitrary "
        "units, meaning the confined part wins. Which sign convention makes that a physical "
        "statement about the group velocity is the caller's to declare, so this engine "
        "reports the number and refuses to rule on it.",
        "NO SOURCE, NO COUPLING EFFICIENCY, NO GRATING. `prism_phase_match_angle_deg` is "
        "asin(N/n_prism) and is published only when the prism index exceeds N; it says the "
        "angle at which momentum matches and says nothing about how much light couples.",
    ],
    "params": {
        # name: (unit, default, hard_lo, hard_hi, soft_lo, soft_hi, description)
        "wavelength_um": ("um", 12.5, 1e-3, 1000.0, 0.2, 100.0,
                          "free-space wavelength; 12.5 um is the hBN lower hyperbolic band"),
        "slab_thickness_nm": ("nm", 100.0, 1e-3, 1e6, 1.0, 5000.0,
                              "slab thickness"),
        "eps_in_plane": ("-", 4.9, -1e4, 1e4, 0.5, 60.0,
                         "eps_t, the in-plane permittivity; must be positive for this "
                         "engine and the envelope gate refuses it otherwise"),
        "eps_out_of_plane": ("-", -3.0, -1e4, 1e4, -60.0, 60.0,
                             "eps_z, the out-of-plane permittivity; negative means a "
                             "hyperbolic slab with no upper cutoff on the index"),
        "eps_substrate": ("-", 2.1, 1e-6, 1e4, 1.0, 20.0,
                          "isotropic substrate permittivity below the slab"),
        "eps_cover": ("-", 1.0, 1e-6, 1e4, 1.0, 10.0,
                      "isotropic cover permittivity above the slab; 1.0 is vacuum, which "
                      "is the case the proposal's stated form of the dispersion relation "
                      "assumes"),
        "mode_order_index": ("-", 0, 0, 40, 0, 6,
                             "TM branch l whose effective index is the published "
                             "observable; the depth profile must carry exactly l nodes"),
        "branches_to_enumerate": ("-", 4, 1, 16, 2, 8,
                                  "how many branches l = 0.. are solved for the ordering, "
                                  "spacing and orthogonality checks"),
        "continuation_steps": ("-", 48, 2, 4000, 16, 512,
                               "geometric thickness steps from the analytic anchor to the "
                               "requested thickness; 2 is reachable on purpose so the step "
                               "guard can be made to fail"),
        "continuation_start_offset": ("-", 1e-3, 1e-12, 0.5, 1e-6, 0.05,
                                      "fractional thickness above the closed-form cutoff "
                                      "where continuation starts, for eps_out_of_plane > 0"),
        "root_tolerance_exponent": ("-", 12, 7, 15, 9, 14,
                                    "finest bisection tolerance 10^-x in effective-index "
                                    "units; the published interval is the spread over "
                                    "10^-(x-6), 10^-(x-3) and 10^-x, and 15 is the floor "
                                    "double precision can bisect to"),
        "branch_hop_tolerance": ("-", 0.05, 1e-4, 1.0, 0.01, 0.2,
                                 "largest fractional change in N allowed between adjacent "
                                 "continuation steps, and the separation demanded of two "
                                 "roots of the same branch before the choice between them "
                                 "is called meaningful"),
        "isotropic_check_tolerance": ("-", 1e-8, 1e-15, 1e-2, 1e-12, 1e-6,
                                      "relative agreement demanded on the fixed isotropic "
                                      "leg, both against the closed-form inversion and "
                                      "against the independent tangent-form enumerator"),
        "inversion_check_tolerance": ("-", 1e-9, 1e-15, 1e-2, 1e-12, 1e-6,
                                      "relative agreement demanded between the tracker and "
                                      "the exactly inverted root on the caller's own "
                                      "permittivities"),
        "electrostatic_tolerance": ("-", 0.02, 1e-9, 1.0, 1e-3, 0.1,
                                    "relative agreement demanded with the non-retarded "
                                    "closed form at the finer thin-slab probe; the rate of "
                                    "approach is checked as well as the value"),
        "electrostatic_probe_factor": ("-", 0.1, 1e-6, 0.9, 0.01, 0.5,
                                       "thickness multiple at which the non-retarded "
                                       "asymptote is probed, and the continuation anchor "
                                       "for a hyperbolic slab"),
        "orthogonality_tolerance": ("-", 1e-6, 1e-15, 1.0, 1e-12, 1e-4,
                                    "largest normalised Sturm-Liouville overlap allowed "
                                    "between two distinct branches. No physical parameter "
                                    "set has been found that makes this gate fail, but the "
                                    "tolerance itself reaches it: 1e-15 is inside this hard "
                                    "range, is below what Simpson on a double-precision "
                                    "profile can deliver (the reference case measures "
                                    "1.9e-12), and earns the lane's harshest verdict, "
                                    "contradicted, for what is really a bar set too tight"),
        "residual_tolerance": ("-", 1e-10, 1e-16, 1.0, 1e-14, 1e-8,
                               "largest normalised residual allowed when the root is "
                               "substituted back into the original tangent form"),
        "interface_continuity_tolerance": ("-", 1e-5, 1e-15, 1.0, 1e-9, 1e-3,
                                           "largest relative jump allowed in E_x across "
                                           "either interface, measured by finite "
                                           "differences of the computed H_y(z); displacing "
                                           "the root by one part in a million already "
                                           "raises it to 9.7e-6. As with "
                                           "orthogonality_tolerance, no physical input has "
                                           "been found that fails this gate, but 1e-15 is "
                                           "inside the hard range and does fail it -- the "
                                           "measured jump at the true root is 5.4e-09, the "
                                           "finite-difference truncation -- and that run "
                                           "comes back contradicted"),
        "profile_points": ("-", 2001, 101, 200001, 501, 20001,
                           "grid across the slab for the node count, the Simpson overlap "
                           "integrals and the confinement fraction"),
        "enumeration_grid_points": ("-", 20000, 200, 500000, 2000, 100000,
                                    "sign-scan grid for the independent tangent-form "
                                    "branch enumerator, which carries no branch label"),
        "branch_scan_points": ("-", 600, 60, 100000, 200, 20000,
                               "sign-scan grid, geometric in a_s/k0, used to find every "
                               "root of one branch at one thickness; too few and a "
                               "back-bent root near the substrate light line is missed and "
                               "the run is refused rather than answered"),
        "fd_reference_cells": ("-", 200, 20, 2000, 100, 800,
                              "cells across the slab in the INDEPENDENT finite-difference "
                              "eigensolve of the differential equation; the leg runs at this "
                              "count and at twice it and Richardson-extrapolates the two. "
                              "THE PADDING, NOT THIS NUMBER, IS WHAT DOMINATES THE COST, and "
                              "an earlier version of this entry said only 'about 3x this "
                              "many cells in the slab plus the evanescent padding', which is "
                              "true and useless: the padding is "
                              "fd_padding_decay_lengths/(a_j h) cells per side, so the box "
                              "is -- counting the largest of the three boxes fd_reference "
                              "prices, which is what the cap compares against -- 5,555 cells "
                              "on the reference case, 1,769 on the 900 nm dielectric case "
                              "(885 on its coarse grid) and 140,640 at 190 nm on the same "
                              "dielectric leg, which the engine reports as 4.577 % above its "
                              "cutoff. See fd_max_total_cells, which "
                              "bounds it. LOWERING this number is one of the two ways to buy "
                              "a capped box back, because h = d/fd_reference_cells and every "
                              "padding side scales with 1/h. Raise it for a thick slab or a "
                              "high branch: at the default 200/400 the reference case "
                              "extrapolates to 3.7e-11 of the published root and the worst "
                              "case run so far (1148 nm) to 1.08e-07"),
        "fd_padding_decay_lengths": ("-", 12.0, 2.0, 60.0, 6.0, 24.0,
                                     "how many 1/e decay lengths of the mode the "
                                     "finite-difference box extends beyond each interface "
                                     "before the Dirichlet end; 12 puts the truncation error "
                                     "near exp(-24) and well under the h^2 term, and the "
                                     "measured sensitivity to widening it by half is 2e-11 "
                                     "relative on the reference case. REACHABLE FALSE "
                                     "FAILURE, and it is the declared hard floor: at 2.0 the "
                                     "finite-difference gate FAILS on the clean reference "
                                     "case with a gap of 9.693e-03 and a refinement ratio of "
                                     "0.9945, and the answer is fine. A short box is "
                                     "truncated at the same physical width on both grids, so "
                                     "refining the cells cannot shrink that error and the "
                                     "ratio collapses towards 1 -- which is also what a "
                                     "wrong published root looks like. The gate's failure "
                                     "text names this third cause and prints both the "
                                     "padding and the measured padding sensitivity, but a "
                                     "reader who goes by the status alone will misread it"),
        "fd_max_total_cells": ("-", 100000, 2000, 20000000, 20000, 400000,
                               "HARD CEILING on the number of cells in any one of the three "
                               "finite-difference boxes this leg builds, checked BEFORE any "
                               "of them is built. It exists because the box width is not "
                               "bounded by anything physical: the padding needs "
                               "fd_padding_decay_lengths / (a_j h) cells per side with a_j "
                               "= k0 sqrt(N^2 - eps_j), and a_j goes to ZERO as a mode "
                               "approaches its cutoff and stops being bound, so the cell "
                               "count diverges on an ordinary thin dielectric slab while "
                               "the answer itself stays a millisecond of bisection. "
                               "Uncapped measurements on the eps_t = 4.0 / eps_z = 6.25 / "
                               "1.55 um leg, whose closed-form cutoff is printed as "
                               "181.684 nm, re-measured this round -- coarse-grid cells and "
                               "the whole request's wall time: 885 cells / 0.40 s at 900 nm, "
                               "5,115 / 0.72 s at 300 nm, 70,321 / 5.12 s at 190 nm, "
                               "439,095 / 28.4 s at 183 nm, and 3,262,015 / 757.7 s at "
                               "181.6845 nm (84 % of the lane's 900 s worker budget, and it "
                               "finishes -- `budget_exceeded` was not observed and is not "
                               "claimed). At the default the whole run is bounded at 3.76 s "
                               "(measured worst case, 193.5 nm on that leg, 99,503 cells in "
                               "the largest of the three boxes) against 0.59 s for the "
                               "reference case at 5,555. When the cap is hit the "
                               "finite-difference gate "
                               "reports not_applicable with the required cell count in its "
                               "detail and the run raises escalation_required, because the "
                               "check genuinely did not happen; see the exclusion that "
                               "names what is then unconstrained. Both directions are "
                               "reachable and were run: raising this to 2e6 restores the "
                               "gate at 190 nm, and lowering fd_reference_cells to 100 "
                               "restores it as well because h doubles and every padding "
                               "side halves (re-measured this round: supported with the FD "
                               "gate passed, 5.12 s and 2.91 s respectively, same value "
                               "1.4498804576571662)"),
        "fd_scan_points": ("-", 200, 16, 20000, 60, 2000,
                           "geometric scan of the index window used to bracket the "
                           "finite-difference eigenvalues by inertia count; a cell that "
                           "contains more than one eigenvalue is subdivided recursively "
                           "rather than reported as one"),
        "fd_check_tolerance": ("-", 1e-6, 1e-12, 1.0, 1e-8, 1e-4,
                               "relative agreement demanded between the published root and "
                               "the Richardson extrapolation of the two finite-difference "
                               "grids. This is the bar of the only reference in the run that "
                               "a systematic error in the dispersion relation cannot cancel "
                               "out of, and it is reachably failable in both directions: "
                               "1e-12 fails on the reference case at 3.7e-11"),
        "coupling_prism_index": ("-", 4.0, 1.0, 12.0, 1.0, 5.0,
                                 "prism index for the phase-match angle secondary, which "
                                 "is published only when it exceeds the mode index"),
    },
    "observable": ("tm_mode_effective_index", "-"),
}


SHARED_FILE_EDITS = [
    "NOT AN EDIT. THE STUDY UNDER studies/slab_waveguide_thickness_window/ HAS BEEN "
    "REGENERATED AND ITS 29 result_sha256 VALUES HAVE ALL CHANGED. This entry replaces a "
    "previous version of itself which told a merger that 'none of its hashes is disturbed and "
    "nothing under studies/ needs regenerating'. That conclusion was FALSE and it was reached "
    "by measuring three fields and asserting a fourth. Here is what was actually measured, "
    "per record, by replaying each stored record through src/lane.py run_one with its own "
    "request['supplied'] BEFORE regenerating anything, and then diffing the stored record "
    "against the replay field by field against src/contract.py HASH_EXCLUDES.\n"
    "  (1) verdict, value and half_width: IDENTICAL on all 29. That part of the old claim was "
    "true and it is still true, which is why outputs/decision.body.json needed no numeric "
    "edit and why every verdict, index, interval, grating period and ratio in "
    "outputs/decision.json is unchanged.\n"
    "  (2) result_sha256: CHANGED ON ALL 29. Not one survived. Sample, full digits: "
    "W21_ladder_700nm went "
    "0e947ac328babaf9dc7ab9cdfb9b9939eb46948a27b1683ad7ce7871c67c5a45 -> "
    "ee414b8e6b0e12c5... and W01_selected_175nm went "
    "722cbd3001df61d9a15855f120c44eb879d273abfb599902965a8812351cabc2 -> "
    "dce7400217283cea.... contract.verify() returned True on all 29 stored records before the "
    "replay and returns True on all 29 regenerated records now, so the comparison is between "
    "two self-consistent sets and there is no ambiguity in it.\n"
    "  (3) WHICH HASHED FIELDS MOVED, measured not inferred: on 27 records exactly three -- "
    "`gates`, `diagnostics` and `model_validity`; on the two out_of_scope records "
    "(W11_above_fold_refused_1149nm, W12_above_fold_refused_1200nm) exactly one, "
    "`model_validity`, because those runs never reach a gate that this round's text edits "
    "touched. `request` is BYTE-IDENTICAL on all 29 (these records carry no request_sha256 "
    "field at all), which is what makes each pair the same physics run twice. The causes are "
    "this round's edits to gate detail text (the enumeration gate's label-match sentence, the "
    "orthogonality gate's O(1) sentence, the capped FD gate's cost figures and its now "
    "conditional electrostatic sentence), to the fd_box_cost_note secondary, and to "
    "ENTRY['scope'] / ENTRY['exclusions'], which every record embeds under model_validity. "
    "HASH_EXCLUDES covers only duration_seconds, result_sha256, hash_excludes, case_id, "
    "case_title, case_scenario, case_source, case_expectation and worker_stderr_tail, so a "
    "gate-detail or exclusions edit NECESSARILY moves result_sha256 and no amount of value "
    "stability changes that.\n"
    "  (4) WHY IT HAD TO BE REGENERATED AND NOT MERELY DISCLOSED: all 29 of the old records "
    "carried, as a LIVE assertion inside model_validity.exclusions, the sentence '1148 nm "
    "needs continuation_steps = 400 as well as branch_scan_points = 6000' -- which this "
    "engine's own measurement had already withdrawn (continuation_steps = 400 at the DEFAULT "
    "600 scan points is also supported, at 2.0163783108094346 +/- 0.050702637448453935, "
    "re-measured this round all four ways). Measured by grep: 29 of 29 old records carried the "
    "live claim and 0 carried a withdrawal; 29 of 29 new records carry the withdrawal and 0 "
    "carry the live claim.\n"
    "  (5) WHAT WAS RE-RUN AFTER THE REGENERATION, all from inside the study: "
    "tools/produce_records.py wrote all 29 in one pass against a single worker "
    "(8494ce8a3ea44a3adf03456b3697229b836e50758db0a236d1c16990c56a8466, re-hashed after every "
    "case, would have aborted on any change); tools/assemble_decision.py rebuilt "
    "outputs/decision.json; tools/verify_window.py exits 0 on every check (it had been "
    "FAILING two of them before this -- 'every evidence sha256 matches the file bytes' on all "
    "29, and the provenance-hash check); tools/premerge_check.py exits 0 (35 studies, 46 "
    "engines registered and 46 covered, merged index written to a temp dir and never to the "
    "lane's studies/index.json). RUN_REPORT.md carries the same accounting for a reader who "
    "opens the study rather than the engine. THE ONLY OTHER PUBLISHED NUMBER THIS ROUND MOVED "
    "remains the reference case's interval half-width (2.3634364474389713e-06 -> "
    "2.3634264252336834e-06, 1.0e-11 in N, from the enumerator's widened scan window), and "
    "that is an engine number, not a study one.",

    "src/engines.py: add ENTRY above under the key \"slab_mode_eigengate\". This is the "
    "merge itself and is the only edit the engine cannot run without.",

    "src/contract.py: add \"the_non_retarded_electrostatic_asymptote_is_approached_at_the_"
    "right_rate\" to INAPPLICABLE_BY_DESIGN, because for eps_out_of_plane > 0 there is no "
    "non-retarded guided branch in the k0 -> 0 limit at all, so not_applicable is that "
    "gate's normal healthy outcome on every ordinary anisotropic dielectric slab. Without "
    "the entry a clean dielectric run comes back supported with escalation_required = true "
    "and a flag that fires on a whole class of correct answers, which is the nine "
    "dismissals that train the tenth. Measured: the eps_t = 4.0 / eps_z = 6.25 / 900 nm / "
    "1.55 um case passes 15 gates and raises exactly this flag.",

    "src/contract.py: do NOT add \"distinct_branches_are_sturm_liouville_orthogonal\" to "
    "INAPPLICABLE_BY_DESIGN, even though it reports not_applicable when only one bound "
    "branch exists. That is the uncommon case, not the healthy one -- every case run so far "
    "except a slab within a hair of its cutoff has at least two branches -- and a run in "
    "which the only cross-branch physical check did not happen should raise the flag.",

    "src/lane.py: no PHYSLITE_NAMES entry is needed. The observable is a dimensionless "
    "guided-mode effective index and PhysLite has no law under any name for it; the "
    "parameters that PhysLite could recognise (wavelength_um, slab_thickness_nm) already "
    "carry their own units in the params table.",

    "src/semantics.py: OPTIONAL. Adding \"tm_mode_effective_index\" to OUTPUT_SEMANTICS "
    "would let another engine consume this index -- a grating or prism coupler engine is the "
    "obvious consumer. Leaving it out is the correct default until such a consumer exists, "
    "because an engine-local identity cannot be connected to the wrong quantity by accident.",

    "golden_cases/cases.json: add the cases that were actually run, including the three "
    "that must be REFUSED. slab_thickness_nm = 40 with eps_out_of_plane = 6.25 at 1.55 um "
    "must be out_of_scope against the closed-form cutoff of 181.684 nm; eps_in_plane = -2.0 "
    "must be out_of_scope; slab_thickness_nm = 1200 on the hyperbolic defaults must be "
    "out_of_scope because the branch has annihilated at its fold. continuation_steps = 2 "
    "must be inconclusive on the step guard, and root_tolerance_exponent = 7 must be "
    "inconclusive on the ladder, the residual, the inversion and the isotropic limit "
    "together. The defaults must be supported at "
    "tm_mode_effective_index = 37.073770732975 +/- 2.4e-06 (half-width, to full precision as "
    "the engine now publishes it, 2.3634264252336834e-06; an earlier round recorded "
    "2.3634364474389713e-06 and the 1.0e-11 difference is the enumerator's widened scan "
    "window, see the exclusion that names it -- the VALUE is unchanged to all sixteen "
    "digits).",

    "golden_cases/cases.json: add the CAPPED case, because it is the one place a healthy run "
    "loses its sharpest reference and the record should say so out loud. "
    "slab_thickness_nm = 190 with eps_in_plane = 4.0, eps_out_of_plane = 6.25 at "
    "wavelength_um = 1.55 is supported at tm_mode_effective_index = 1.4498804576571662 with "
    "escalation_required = true, no failed gate, and "
    "the_independent_finite_difference_eigensolve_reproduces_the_published_index "
    "not_applicable because the largest of the three boxes it would build (140,640 cells) "
    "exceeds fd_max_total_cells. Wall time 0.29 s, re-measured this round; uncapped the same "
    "request takes 5.12 s, and 183 nm takes 28.4 s. Pin the "
    "companion too if there is room: the SAME request with fd_reference_cells = 100 is "
    "supported on the identical value with that gate PASSED, which is what makes the cap a "
    "knob rather than a wall.",

    "golden_cases/cases.json: add the near-fold case as well, and PIN BOTH of its "
    "parameters -- but for reproducibility of the digits, not because both are needed. "
    "slab_thickness_nm = 1148 on the hyperbolic defaults is supported at "
    "tm_mode_effective_index = 2.0163783108094 with branch_scan_points = 6000 AND "
    "continuation_steps = 400; at 6000 scan points with the default 48 steps it comes back "
    "inconclusive on the step guard, so a case that pins only the scan points records the "
    "wrong expectation. CORRECTION to what this entry used to say: continuation_steps = 400 "
    "at the DEFAULT 600 scan points is ALSO supported, at 2.0163783108094346 +/- "
    "0.050702637448453935, so the scan points are not required for the verdict -- they move "
    "the value's sixteenth digit and the half-width's eighth. The step count is the "
    "load-bearing one. The interval on this case is wide by design (half-width 0.0507, "
    "because the tolerance ladder's coarsest rung lands on the other root of the pair at "
    "1.9150) and the independent finite-difference leg reproduces 2.0163783 to 1.08e-07, "
    "which is the worst gap that leg shows on any case run so far and the reason "
    "fd_check_tolerance is 1e-6 and not tighter.",

    "golden_cases/cases.json: two more that are worth pinning because they are the only "
    "reachable inputs found that make a PHYSICAL gate fail, and the verdict they earn is "
    "the lane's harshest: orthogonality_tolerance = 1e-15 and, separately, "
    "interface_continuity_tolerance = 1e-15, both inside the declared hard range, both "
    "contradicted on the reference case. Nothing physical is wrong in either run -- the bar "
    "was set below double precision -- and a golden case that records `contradicted` for "
    "them is the honest way to keep that fact in front of a reader.",
]
