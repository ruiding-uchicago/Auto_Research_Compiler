#!/usr/bin/env python3
"""Assemble outputs/decision.json for slab_waveguide_thickness_window from its own records.

This is the generator, kept in the study so the decision document can be rebuilt rather
than trusted. It reads outputs/decision.body.json -- the prose, the declared inputs and the
role-and-relevance text for each record -- and fills in every numeric field from the record
files themselves: the selected index and its interval, the tolerance-band indices, the
grating periods, the whole ranked shortlist, the measured ratios, the evidence table with
its file hashes, the engine provenance, and finally the document's own hash.

    lane_python -B tools/assemble_decision.py

Nothing here computes physics. Every number it writes is either a declared input from the
body file, a field of a record, or a ratio of two of those -- and tools/verify_window.py
recomputes all of them independently and exits non-zero on any disagreement.
"""
import hashlib, json, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
LANE = STUDY.parent.parent
sys.path.insert(0, str(LANE / "src"))
from contract import digest, verify as verify_record        # noqa: E402

RES = STUDY / "results"

ROLE_AND_WHY = {
 "W01_selected_175nm": ("decision_path",
  "THE SELECTED DESIGN. 175 nm is the thinnest 25 nm ladder point whose whole +/- 10 % "
  "thickness band stays launchable by a 500 nm grating, so it is the maximum-compression "
  "admissible point: tm_mode_effective_index = 21.116132134763248 +/- 1.2483e-07 "
  "(5.91e-09 relative), first-order grating period lambda0/N = 591.9645 nm, 49 gates "
  "passed and no escalation. The independent finite-difference eigensolve, which shares no "
  "code path with the transcendental form, Richardson-extrapolates to 21.116132134000683, "
  "3.61e-11 relative away, at a measured refinement ratio of 3.99997 against the 4 "
  "an aligned second-order scheme predicts."),
 "W02_tolerance_thin_157p5nm": ("decision_path",
  "THE BINDING END OF THE FABRICATION TOLERANCE. 0.9 x 175 nm, where N is largest and "
  "therefore the grating period smallest: N = 23.484015528077585 gives 532.2769 nm, still "
  "above the declared 500 nm floor. This run, not an argument about derivatives, is what "
  "makes the selected thickness survive a +/- 10 % film-thickness error."),
 "W03_tolerance_thick_192p5nm": ("decision_path",
  "the thick end of the same tolerance band: N = 19.176867197087574, period 651.8270 nm. "
  "It sets the period range the coupler must cover, 532.3-651.8 nm, which is what a mask "
  "for this design has to be drawn against."),
 "W04_runner_up_200nm": ("decision_path",
  "the runner-up on the ranked ladder: N = 18.449078303589943 +/- 3.1470e-06, period "
  "677.5406 nm. Its index is 2.667054 below the selected point's, which is 8.5e+05 times "
  "the larger of the two published half-widths, so the top of the ranking is resolved by "
  "the engine's own interval and not by a preference."),
 "W05_below_coupler_floor_144nm": ("decision_path",
  "THE LOWER EDGE, FROM OUTSIDE. 144 nm is inside the +/- 10 % band of a 160 nm design and "
  "the engine returns N = 25.70217520873505, i.e. a first-order period of 486.3402 nm, "
  "below the declared 500 nm process floor. This is the run that excludes every ladder "
  "point below 175 nm; the edge is a declared coupler constraint evaluated on engine "
  "output, and this study says so rather than dressing it as a refusal."),
 "W23_coupler_floor_crossing_148nm": ("decision_path",
  "the coupler floor crossed from below: N = 25.00290797324837 is a period of 499.9418 nm, "
  "59 pm short of the 500 nm floor, against the engine's own closed-form inversion of "
  "equation (5) which puts N = 25 exactly at 148.0170968 nm. The two agree to better than "
  "20 pm of thickness and the crossing is therefore located by algebra, not by the grid."),
 "W24_coupler_floor_crossing_150nm": ("decision_path",
  "the same crossing from above: N = 24.667212226276035, period 506.7455 nm, admissible at "
  "nominal thickness and inadmissible once the -10 % tolerance is applied. The pair "
  "148/150 nm brackets the closed-form floor and the tolerance rule is what lifts the "
  "published floor from 148.0 nm to 164.4634 nm."),
 "W06_determinacy_edge_inside_730nm": ("decision_path",
  "THE UPPER EDGE OF THE DESIGN WINDOW, FROM INSIDE. At 730 nm equation (5) has exactly ONE "
  "root for l = 0 and the published interval is the root-tolerance ladder itself: N = "
  "4.614384693989817 +/- 5.6510e-07, 1.22e-07 relative. Compare the record 3 nm further "
  "out."),
 "W27_determinacy_edge_outside_731nm": ("decision_path",
  "THE SAME EDGE, FROM OUTSIDE, 1 nm AWAY. At 731 nm a second root of the SAME branch with "
  "the SAME node count has left the substrate light line at N = 1.449138723659815 (n_sub = "
  "1.449137674618944), the independent tangent-form enumerator finds it, and the published "
  "interval widens onto it: half-width 1.5787, 34.3 % relative, while the root-tolerance "
  "ladder underneath is still 1.43e-07 wide. The engine is stating that above this "
  "thickness the value it returns is fixed by the continuation path and not by the "
  "equation, which is why the design window closes here and not at the fold."),
 "W07_determinacy_edge_outside_733nm": ("decision_path",
  "3 nm outside the edge: N = 4.591105492460894 with a published half-width of 1.5710, "
  "34.2 % relative, against a ladder half-width of 5.11e-07. Two records 3 nm apart with "
  "intervals six orders of magnitude apart is the sharpest statement of the edge in this "
  "study."),
 "W08_near_fold_1148nm_both_pinned": ("decision_path",
  "THE LAST ANSWERED THICKNESS BELOW THE FOLD, WITH BOTH NUMERICS PINNED. N = "
  "2.0163783108094337 +/- 0.050703 (2.51 % relative) with continuation_steps = 400 AND "
  "branch_scan_points = 6000; the two roots of l = 0 sit 5.03e-02 apart relatively, just "
  "above the 5e-02 step guard, so the engine passes its multiplicity gate by a hair. The "
  "independent finite-difference leg's gap here, 1.08e-07, is the worst it shows on any "
  "case in this study and is the reason the fold band is published as a tie."),
 "W09_fold_band_tie_1000nm": ("decision_path",
  "THE TIE, MEASURED. N = 2.956834129244406 with a published half-width of 0.70701 -- 1.32 "
  "times the entire index difference between this thickness and 1100 nm (0.534468). Two "
  "candidate thicknesses 100 nm apart cannot be ranked against each other here, and the "
  "number that says so is the engine's own interval, not a bar chosen for this study."),
 "W25_fold_band_tie_1100nm": ("decision_path",
  "the other half of the tie: N = 2.4222994146405314 +/- 0.37185. Its interval overlaps "
  "the 1000 nm record's ([2.2498, 3.6638] against [2.0504, 2.7941]) and reaches 0.92 of "
  "the way to the 1148 nm record's value, so the whole fold band is one tied group."),
 "W15_ladder_225nm": ("decision_path",
  "ranked ladder point: N = 16.371342559867852 +/- 1.3183e-06, period 763.5293 nm."),
 "W16_ladder_250nm": ("decision_path",
  "ranked ladder point: N = 14.706095411915733 +/- 4.1958e-07, period 849.9877 nm."),
 "W17_ladder_300nm": ("decision_path",
  "ranked ladder point: N = 12.200444243154163 +/- 5.5278e-07, period 1024.5529 nm."),
 "W18_ladder_400nm": ("decision_path",
  "ranked ladder point: N = 9.044139650911383 +/- 8.9184e-07, period 1382.1105 nm."),
 "W19_ladder_500nm": ("decision_path",
  "ranked ladder point: N = 7.122628603820418 +/- 1.0457e-06, period 1754.9701 nm."),
 "W20_ladder_600nm": ("decision_path",
  "ranked ladder point: N = 5.815778648657261 +/- 9.7772e-07, period 2149.3253 nm, and the "
  "same request that comes back inconclusive at the default continuation_steps (see the "
  "negative control at this thickness)."),
 "W21_ladder_700nm": ("decision_path",
  "ranked ladder point: N = 4.856511795925625 +/- 3.0957e-07, period 2573.8638 nm."),
 "W22_ladder_725nm": ("decision_path",
  "the last ranked ladder point inside the window, 5 nm below the closed-form pair onset: "
  "N = 4.653546160070242 +/- 3.2674e-07. Its index is 0.202966 below the 700 nm point's, "
  "6.2e+05 times the larger half-width of the pair, so even the closest-spaced rungs of "
  "the ranking are resolved."),
 "W10_exact_inversion_765p687nm": ("independent_validation",
  "THE ONE EXACT CONFRONTATION AVAILABLE INSIDE THIS STUDY'S THICKNESS RANGE. Equation (5) "
  "inverted in closed form for the thickness that supports N = 3 n_sub = 4.347413023856832 "
  "on l = 0 gives 765.686970459 nm; the full tracker re-run at that thickness returns "
  "4.347413023857484, a relative gap of 1.5e-13. This is also the thickness at which the "
  "engine's own history records a wrong answer -- the first version returned the back-bent "
  "root 1.4505438 here -- so it is the study's check that the continuation is picking the "
  "volume-confined member of the pair and not the other one."),
 "W26_determinacy_edge_inside_730nm_scan20000": ("independent_validation",
  "THE UPPER EDGE DOES NOT MOVE WITH SCAN RESOLUTION. The same 730 nm request at "
  "branch_scan_points = 20000 instead of 6000 still finds exactly one root and publishes "
  "4.614384693989791 +/- 2.7099e-07 -- the same index to 13 digits and the same interval "
  "scale. The single root at 730 nm is therefore a property of the equation and not a root "
  "the scan missed, which is what the closed-form onset at 730.028209291055 nm predicts."),
 "W11_above_fold_refused_1149nm": ("negative_control",
  "THE EXISTENCE CEILING, DRAWN BY REFUSAL. 1 nm above the answered 1148 nm case the "
  "engine refuses: verdict out_of_scope on a_bound_tm_branch_exists_at_this_thickness, no "
  "value and no interval, because the two roots of l = 0 have annihilated at their fold. "
  "The refusal is the edge; nothing in this study extrapolates past it."),
 "W12_above_fold_refused_1200nm": ("negative_control",
  "the same refusal 52 nm further out, with both numerics still pinned at their near-fold "
  "values: raising continuation_steps and branch_scan_points does not buy a root that does "
  "not exist."),
 "W13_step_guard_fires_600nm_default_steps": ("negative_control",
  "THE NUMERICS PINNED IN EVERY OTHER RECORD ARE NOT DECORATION. The identical 600 nm "
  "request at the DEFAULT continuation_steps = 48 comes back inconclusive: the engine's "
  "step guard measures a largest fractional step of 0.0528 against its declared 0.05. The "
  "value it would have printed is the same one the supported 200-step record carries, "
  "which is exactly why the gate and not the number is what decides."),
 "W28_material_sensitivity_epsz_minus5pct": ("decision_path",
  "MATERIAL SENSITIVITY, MEASURED RATHER THAN ASSUMED. The selected thickness with "
  "eps_out_of_plane at -2.85 instead of -3.0 (-5 %): N = 20.430153980325116, which moves "
  "the required grating period from 591.9645 to 611.8407 nm. That shift is 5.5e+06 times "
  "the published half-width on the index, which is how this study knows the permittivity "
  "and not the solver is the design's limiting uncertainty. The selected point stays "
  "admissible: the closed-form floor for this material is 159.1629 nm and 175 nm is above "
  "it."),
 "W29_material_sensitivity_epsz_plus5pct": ("decision_path",
  "the other side of the same sweep, eps_out_of_plane = -3.15 (+5 %): N = "
  "21.786350038094234, period 573.7537 nm, and the closed-form floor rises to 169.6408 nm "
  "-- still below the selected 175 nm, which is the reason the selection sits a ladder "
  "point above the nominal floor instead of on it."),
 "W14_near_fold_1148nm_scan_only_pinned": ("negative_control",
  "PINNING ONE OF THE TWO IS NOT ENOUGH, AND THIS IS THE REVIEWER'S MEASUREMENT KEPT ON "
  "FILE. 1148 nm with branch_scan_points = 6000 but continuation_steps left at 48 is "
  "inconclusive on the step guard at 0.1790 against 0.05. The near-fold case needs BOTH "
  "parameters pinned, and a golden case that pinned only the scan points would have "
  "recorded the wrong expectation."),
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


evidence = []
order = (["W01_selected_175nm", "W02_tolerance_thin_157p5nm", "W03_tolerance_thick_192p5nm",
          "W04_runner_up_200nm", "W05_below_coupler_floor_144nm",
          "W23_coupler_floor_crossing_148nm", "W24_coupler_floor_crossing_150nm",
          "W15_ladder_225nm", "W16_ladder_250nm", "W17_ladder_300nm", "W18_ladder_400nm",
          "W19_ladder_500nm", "W20_ladder_600nm", "W21_ladder_700nm", "W22_ladder_725nm",
          "W06_determinacy_edge_inside_730nm", "W27_determinacy_edge_outside_731nm",
          "W07_determinacy_edge_outside_733nm", "W09_fold_band_tie_1000nm",
          "W25_fold_band_tie_1100nm", "W08_near_fold_1148nm_both_pinned",
          "W10_exact_inversion_765p687nm",
          "W26_determinacy_edge_inside_730nm_scan20000",
          "W11_above_fold_refused_1149nm", "W12_above_fold_refused_1200nm",
          "W28_material_sensitivity_epsz_minus5pct",
          "W29_material_sensitivity_epsz_plus5pct",
          "W13_step_guard_fires_600nm_default_steps",
          "W14_near_fold_1148nm_scan_only_pinned"])
assert set(order) == set(ROLE_AND_WHY) == {p.stem for p in RES.glob("*.json")}, (
    "case set mismatch: order/ROLE_AND_WHY/results disagree")

for case in order:
    path = RES / (case + ".json")
    rec = json.loads(path.read_text(encoding="utf-8"))
    assert verify_record(rec), case
    assert rec["engine"]["id"] == "slab_mode_eigengate", case
    role, why = ROLE_AND_WHY[case]
    evidence.append({
        "engine_id": "slab_mode_eigengate",
        "role": role,
        "record_path": "results/" + case + ".json",
        "sha256": sha256_file(path),
        "record_verdict": rec["verdict"],
        "application_relevance": why,
        "application_input_bindings": dict(rec["request"]["supplied"]),
    })

# ---------------------------------------------------------------- derived numbers
# Every number in `selected_design` that is not a declared input is computed HERE from the
# records, so a transcription error is impossible rather than merely unlikely, and
# tools/verify_window.py recomputes all of them from the same records.
LAMBDA0_NM = 12500.0


def load(case):
    return json.loads((RES / (case + ".json")).read_text(encoding="utf-8"))


def index_of(case):
    return load(case)["observable"]["value"]


def halfwidth_of(case):
    return load(case)["observable"]["uncertainty"]["half_width"]


def period(n):
    return LAMBDA0_NM / n


LADDER = [("W01_selected_175nm", 175.0), ("W04_runner_up_200nm", 200.0),
          ("W15_ladder_225nm", 225.0), ("W16_ladder_250nm", 250.0),
          ("W17_ladder_300nm", 300.0), ("W18_ladder_400nm", 400.0),
          ("W19_ladder_500nm", 500.0), ("W20_ladder_600nm", 600.0),
          ("W21_ladder_700nm", 700.0), ("W22_ladder_725nm", 725.0)]

decision = json.loads((STUDY / "outputs" / "decision.body.json").read_text(encoding="utf-8"))
sel = decision["selected_design"]
n_sel, hw_sel = index_of("W01_selected_175nm"), halfwidth_of("W01_selected_175nm")
sel["tm_mode_effective_index"] = n_sel
sel["published_half_width"] = hw_sel
sel["published_relative_half_width"] = hw_sel / n_sel
sel["first_order_grating_period_nm"] = period(n_sel)

tol = sel["fabrication_tolerance_band"]
n_thin, n_thick = index_of("W02_tolerance_thin_157p5nm"), index_of("W03_tolerance_thick_192p5nm")
tol["thin_end_index"] = n_thin
tol["thin_end_grating_period_nm"] = period(n_thin)
tol["thick_end_index"] = n_thick
tol["thick_end_grating_period_nm"] = period(n_thick)
tol["period_range_the_coupler_must_cover_nm"] = [period(n_thin), period(n_thick)]
tol["margin_on_the_declared_500_nm_process_floor_nm"] = period(n_thin) - 500.0

shortlist = []
for rank, (case, d_nm) in enumerate(LADDER, start=1):
    rec = load(case)
    sec = {s["name"]: s["value"] for s in rec["secondary_observables"]}
    n = rec["observable"]["value"]
    row = {"rank": rank, "thickness_nm": d_nm, "record": "results/" + case + ".json",
           "index": n, "half_width": rec["observable"]["uncertainty"]["half_width"],
           "grating_period_nm": period(n),
           "confinement_fraction": sec["modal_confinement_fraction"],
           "ray_angle_deg": sec["hyperbolic_ray_angle_deg"],
           "substrate_decay_length_nm": sec["substrate_decay_length_nm"]}
    if rank == 1:
        row["note"] = ("SELECTED: the thinnest ladder point whose whole +/- 10 % tolerance "
                       "band clears the declared 500 nm grating floor")
    if d_nm == 725.0:
        row["note"] = ("the last ladder point inside the window, 5.03 nm below the "
                       "closed-form pair onset at 730.028209291055 nm")
    shortlist.append(row)
sel["ranked_shortlist"] = shortlist

n1000, hw1000 = index_of("W09_fold_band_tie_1000nm"), halfwidth_of("W09_fold_band_tie_1000nm")
n1100, hw1100 = index_of("W25_fold_band_tie_1100nm"), halfwidth_of("W25_fold_band_tie_1100nm")
n1148 = index_of("W08_near_fold_1148nm_both_pinned")
n_minus, n_plus = (index_of("W28_material_sensitivity_epsz_minus5pct"),
                   index_of("W29_material_sensitivity_epsz_plus5pct"))
decision["selection_margin"]["measured_ratios"] = {
 "note": ("recomputed from the records by tools/verify_window.py; every entry here is a "
          "ratio of engine output to engine output, with no declared bar in it"),
 "selected_minus_runner_up_in_index": n_sel - index_of("W04_runner_up_200nm"),
 "that_gap_in_units_of_the_larger_published_half_width":
     (n_sel - index_of("W04_runner_up_200nm")) / max(hw_sel,
                                                     halfwidth_of("W04_runner_up_200nm")),
 "closest_spaced_admissible_pair_nm": [700.0, 725.0],
 "closest_spaced_pair_gap_in_index": index_of("W21_ladder_700nm") - index_of("W22_ladder_725nm"),
 "closest_spaced_pair_gap_in_half_widths":
     (index_of("W21_ladder_700nm") - index_of("W22_ladder_725nm"))
     / max(halfwidth_of("W21_ladder_700nm"), halfwidth_of("W22_ladder_725nm")),
 "fold_band_1000nm_half_width_over_the_1000_to_1100nm_index_gap": hw1000 / (n1000 - n1100),
 "fold_band_1100nm_half_width_over_the_1100_to_1148nm_index_gap": hw1100 / (n1100 - n1148),
 "fold_band_1000nm_interval": [n1000 - hw1000, n1000 + hw1000],
 "fold_band_1100nm_interval": [n1100 - hw1100, n1100 + hw1100],
 "material_sweep_relative_index_shift": [(n_minus - n_sel) / n_sel, (n_plus - n_sel) / n_sel],
 "material_sweep_grating_periods_nm": [period(n_minus), period(n_plus)],
 "material_sweep_shift_in_units_of_the_published_half_width":
     abs(n_minus - n_sel) / hw_sel,
 "independent_finite_difference_relative_gap_on_the_selected_design":
     load("W01_selected_175nm")["diagnostics"]["independent_fd_eigensolve"]["gap_richardson"],
 "independent_finite_difference_refinement_ratio_on_the_selected_design":
     load("W01_selected_175nm")["diagnostics"]["independent_fd_eigensolve"]["rate"],
}
versions = {rec["engine"]["version"] for rec in (load(c) for c in order)}
assert len(versions) == 1, "records disagree about the engine version: %r" % versions
# The hash comes from the PRODUCTION run's own guard (results/PRODUCTION_PROVENANCE.json),
# not from hashing the worker now: this assembler runs minutes to days after the records
# were produced, and on this lane the engine changed three times inside one hour, so the
# live hash names the wrong moment. The first version of this file made exactly that
# mistake.
side = json.loads((STUDY / "outputs" / "PRODUCTION_PROVENANCE.json")
                  .read_text(encoding="utf-8"))
assert side["engine_id"] == "slab_mode_eigengate" and len(side["worker_sha256"]) == 64
decision["engine_provenance"] = {
 "worker": "workers/slab_mode_eigengate.py",
 "worker_sha256_when_these_records_were_produced": side["worker_sha256"],
 "worker_sha256_when_this_document_was_assembled":
     sha256_file(LANE / "workers" / "slab_mode_eigengate.py"),
 "production_provenance_record": "outputs/PRODUCTION_PROVENANCE.json",
 "engine_version_string_carried_by_every_record": versions.pop(),
 "note": ("The worker was being edited by another agent while this study was produced -- it "
          "changed three times inside one hour, once leaving a NameError from a partially "
          "applied refactor of the finite-difference box sizing. Every record here was "
          "produced against the single version whose hash is above, and the selected "
          "design's index, 21.116132134763248, was reproduced to better than 1e-12 relative "
          "by two further worker versions seen during the session. "
          "tools/verify_window.py REPORTS whether this hash still matches and does not fail "
          "if it does not: pinning a study to an engine's bytes would turn a hash into a "
          "prohibition on improving the engine. If the dispersion relation itself is ever "
          "touched, `verify_window.py --rerun` is the check that matters."),
}
decision["engine_evidence"] = evidence
decision.pop("decision_sha256", None)
decision["decision_sha256"] = digest(decision)
(STUDY / "outputs" / "decision.json").write_text(
    json.dumps(decision, indent=1, sort_keys=False) + "\n", encoding="utf-8")
print("wrote", STUDY / "outputs" / "decision.json", len(evidence), "evidence items")
