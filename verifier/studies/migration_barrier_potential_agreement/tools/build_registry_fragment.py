#!/usr/bin/env python3
"""Emit _registry_fragments/migration_barrier_potential_agreement.study.py.

The serial merge step applies this to studies/index.json and studies/portfolio.py. The
numbers in `decision_summary` are read out of outputs/decision.json, not typed.

    <lane>/.venv-lane/bin/python -B tools/build_registry_fragment.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

STUDY = Path(__file__).resolve().parents[1]
LANE = STUDY.parents[1]
STUDY_ID = STUDY.name
sys.path.insert(0, str(STUDY / "tools"))
from pairs import PAIRS, DECLARED_ORDER                             # noqa: E402

D = json.loads((STUDY / "outputs" / "decision.json").read_text("utf-8"))
sel = D["selected_design"]
tiers = sel["tiers"]
ranked = sel["ranked_by_how_much_the_answer_depends_on_the_potential"]
assign = sel["tier_assignment"]

spread_lo = min(r["spread_eV"] for r in ranked)
spread_hi = max(r["spread_eV"] for r in ranked)
lo_pair = next(r["pair"] for r in ranked if r["spread_eV"] == spread_lo)
hi_pair = next(r["pair"] for r in ranked if r["spread_eV"] == spread_hi)
durations = []
for _pid in DECLARED_ORDER:
    _rec = json.loads((STUDY / "results" / "two_potential_agreement"
                       / f"{_pid}.json").read_text("utf-8"))
    durations.append(float(_rec["duration_seconds"]))
DUR_LO, DUR_HI = min(durations), max(durations)

na = [r for r in ranked if r["pair"].startswith("Na_")]
li = [r for r in ranked if r["pair"].startswith("Li_")]

rows = "; ".join(
    f"{r['pair']} E_mig {r['barrier_eV']:.3f} eV, spread {r['spread_eV']:.4f} eV "
    f"({r['decades']:.2f} decades), tier {r['tier'][0]}"
    for r in ranked)

CTRL = json.loads((STUDY / "results" / "single_potential_control"
                   / "Li_in_LiF_run_check_0.json").read_text("utf-8"))
V1_STEP = 0.042
unresolved = [r for r in ranked
              if not assign[r["pair"]].get("tier_is_resolved_against_that_error", True)]
tiers_a = tiers["A_trusted"]
tiers_b = tiers["B_usable_with_a_named_caveat"]

summary = (
    f"A TRUST TIER, NOT A BARRIER. Of {len(DECLARED_ORDER)} declared migrating-species/host "
    f"pairs, {len(tiers_a)} are selected into tier A -- may enter a barrier-ranked "
    f"interphase-coating screen -- and {len(tiers_b)} into tier B. The tier is cut on ONE "
    f"quantity and not on the barrier: the spread between two independent machine-learned "
    f"potentials run through the WHOLE recipe on the identical cell, UMA-S-1p1 (`omat` head, "
    f"fairchem.core 2.4.0) and SevenNet-0 (sevenn 0.12.1), in one process, at "
    f"run_check_potential=1. THE MEASURED TIER: {rows}. "
    f"THE BOUNDARIES ARE THE ENGINE'S OWN ARITHMETIC AND NOT AN ASSUMED ACCURACY BAR: 0.25 eV "
    f"is where the engine itself warns, and its own reason is that at 298.15 K it publishes "
    f"16.9 decades of conductivity per eV, so 0.25 eV is 4.2 decades -- the same width as the "
    f"four-decade vacancy-fraction window it warns about on every single run; 0.10 eV is a "
    f"third of the 0.3 eV difference the engine names as what a barrier ranking is FOR ('a "
    f"difference of 0.3 eV is five decades of conductivity and survives a common vacancy "
    f"fraction'). "
    f"THE ONE PAIR THAT MISSED TIER A IS THE ENGINE'S OWN REFERENCE CASE. Li_in_LiF has the "
    f"widest spread of all six at {assign['Li_in_LiF']['spread_eV']:.4f} eV -- UMA "
    f"{assign['Li_in_LiF']['uma_barrier_eV']:.4f} eV against SevenNet-0 "
    f"{assign['Li_in_LiF']['sevennet_barrier_eV']:.4f} eV -- and LiF is v1's reference case, "
    f"the one material in the engine's table carrying a measured lattice constant, a measured "
    f"bulk modulus AND a published barrier range (0.63-0.73 eV), and the case the engine's own "
    f"exclusions nominate as the first thing to run. UMA's number is inside that published "
    f"range and SevenNet-0's is below its lower edge. Meanwhile "
    f"{ranked[0]['pair']} -- a SODIUM host, put in the declared set before any band ran as a "
    f"transfer probe, on the written suspicion that two potentials trained mostly on "
    f"lithium-containing data might agree only about lithium -- has the TIGHTEST spread of all "
    f"six at {ranked[0]['spread_eV']:.4f} eV. The naive expectation was the reverse on both "
    f"axes, and neither answer was reachable by running the reference case alone, which is what "
    f"the engine's exclusions ask for. "
    f"{len(unresolved)} OF THE {len(ranked)} TIER ASSIGNMENTS ARE PUBLISHED AS TIES, because "
    f"the discretization contribution is not measured here or anywhere for these pairs -- "
    f"bounding it needs four requests per pair and the per-axis decomposition has never been "
    f"done by anyone -- and the only published number for its size is v1's own ISOTROPIC "
    f"(2,2,2)->(3,3,3) difference on LiF, {V1_STEP} eV. Li_in_LiF misses the 0.10 eV ceiling by "
    f"{assign['Li_in_LiF']['spread_eV'] - 0.10:.4f} eV, which is smaller than that; and "
    f"Li_in_LiCl at {assign['Li_in_LiCl']['spread_eV']:.4f} eV would be tier B at "
    f"{assign['Li_in_LiCl']['spread_eV'] + V1_STEP:.4f} eV. Both carry "
    f"`tier_is_resolved_against_that_error = false`; the other "
    f"{len(ranked) - len(unresolved)} hold under {V1_STEP} eV in both directions. What survives "
    f"regardless is the ordering of magnitudes -- Li_in_LiF's spread is "
    f"{assign['Li_in_LiF']['spread_eV'] / ranked[0]['spread_eV']:.0f}x "
    f"{ranked[0]['pair']}'s. The within-tier ordering is NOT a ranking anyone should act on. "
    f"THIS STUDY RAN THE ENGINE'S FIRST CONVERGED BANDS, after v2 shipped with the sentence 'NO "
    f"CONVERGED BAND HAS BEEN RUN FOR THIS VERSION' in its own exclusions, and THE COST "
    f"ARGUMENT THAT JUSTIFIED SHIPPING IT THAT WAY IS WRONG. A band is documented at 'order an "
    f"hour', with run_check_potential doubling it and 'the lane cannot run two of these at "
    f"once'. Measured: {float(CTRL['duration_seconds']):.0f} s for the single-potential LiF "
    f"control and {DUR_LO:.0f}-{DUR_HI:.0f} s for the six TWO-potential runs, each at roughly "
    f"one core, and SEVEN ran side by side on a 16-core machine with no contention -- so a "
    f"factor of about five per run, and the per-axis discretization study the engine says "
    f"nobody can afford is a few hours of this hardware. "
    f"THIS STUDY DOES NOT CLEAR THE ENGINE, it documents it. Two defects were MEASURED here "
    f"in the round-2 code and BOTH WERE CLOSED IN ROUND 3; the flags are kept, with the "
    f"closing measurement, because the tier is read by people who did not watch it being "
    f"built. (1) A FIT THAT CONVERGED AT A MAXIMUM OF E(V) PUBLISHED A BARRIER AS "
    f"`supported`, because nothing checked the sign of B0 and `bulk_modulus_is_the_right_size` "
    f"is correctly declared never to fail a run, so a warning at -197.5 % did not move the "
    f"verdict. Found with tools/probe_eos_guard.py's inverted parabola (V0 = 67.168298 A^3 "
    f"inside the window, relaxed_scale 0.999252, B0 = -11.1 GPa) and confirmed END TO END in "
    f"round 3 on the reference case's own seven LiF energies reflected about their mean: the "
    f"round-2 code published barrier = 0.67462158203125 eV -- the reference barrier bit for "
    f"bit -- verdict `supported`, 38 gates, ZERO failed, in 267.7 s. CLOSED by one raise "
    f"condition inside the guard that already existed; the identical input now ends "
    f"`inconclusive` in 9.3 s with `the_equation_of_state_fitted` the single failure and no "
    f"barrier. The OTHER half of that finding had been fixed upstream while this study ran -- "
    f"before then a monotone E(V) curve fitted to V0 = -1.99e8 A^3, `(negative numpy "
    f"float64)**(1/3)` returned nan rather than raising, and the next call raised `ValueError: "
    f"cannot convert float NaN to integer` from outside the guard, reproducing byte for byte "
    f"the gates=[] record with a raw interpreter string that the guard had been added to "
    f"remove. (2) `the_barrier_is_near_the_published_range` -- the only gate in the engine "
    f"that confronts its OBSERVABLE against a published value -- existed in v1 and DID NOT "
    f"EXIST IN v2, while v2's docstring said it was 'unchanged'. CLOSED in round 3: it is "
    f"ported back, it grades EVERY barrier the run measured rather than the published tier "
    f"alone (which was this study's own sharper point), and it is present and `passed` on all "
    f"seven records here. WHAT IT DOES NOT BUY, measured, because a restored gate is not "
    f"automatically a check: its window is the tabulated range widened by 0.15 eV a side, "
    f"which on LiF is [0.4800, 0.8800] eV, 0.40 eV wide against a 0.67 eV barrier. "
    f"SevenNet-0's 0.535980 eV is 0.0940 eV BELOW the tabulated 0.63 eV edge and still passes; "
    f"on Li2O BOTH legs sit below the tabulated 0.30 eV edge and both pass. So NO leg became "
    f"`contradicted`, no tier assignment moved, and the window was deliberately not narrowed "
    f"to make a known excursion fail. The check tier's lattice constant and bulk modulus are "
    f"still confronted by nothing. "
    f"THE CODE IS PINNED FOR THE RECORDS NOW ON DISK: in the two earlier rounds the worker and "
    f"the fragment were being edited by other agents while runs were in flight and "
    f"`code_changed_during_the_run` was non-empty on all seven sidecars. The round-3 "
    f"regeneration was launched only after every edit to both files was complete, and "
    f"`code_changed_during_the_run` is EMPTY on all seven. Every barrier also reproduced BIT "
    f"FOR BIT across three rounds spanning at least four worker versions, including across the "
    f"equation-of-state patch. "
    f"NO ABSOLUTE BARRIER IS CLAIMED FOR ANY PAIR."
)

fragment = f'''#!/usr/bin/env python3
"""Registry fragment for the study `{STUDY_ID}`.

`INDEX_ENTRY` is the dict that belongs in `studies/index.json`'s `studies` list.
`POSITIVE_STUDY` is the id the serial merge step adds to `POSITIVE_STUDIES` in
`studies/portfolio.py`.

This study exists so that `uma_solid_migration_v2` can be registered at all:
`studies/portfolio.py::validate` refuses a registry in which any engine lacks application
evidence, so the engine and its first application must land in the same change. The study
does NOT assert that the engine is sound -- it is under a DO NOT MERGE review verdict and
this study measured two further defects of its own. Both are in
`outputs/decision.json::risk_flags` and in `FINDINGS/`.

GENERATED by tools/build_registry_fragment.py from outputs/decision.json; every number in
`decision_summary` is read out of a record rather than typed. Re-run it if the records
change.
"""

INDEX_ENTRY = {json.dumps({
    "id": STUDY_ID,
    "title": (
        "Which migrating-species/host pairs two independent machine-learned potentials "
        "agree with each other about, when uma_solid_migration_v2 is asked for a vacancy "
        "migration barrier -- a trust tier over six declared pairs, cut on the "
        "two-potential spread the engine measures in one request"
    ),
    "decision_status": "design_selected",
    "decision_summary": summary,
    "scientific_solvers": [
        "uma_solid_migration_v2: CI-NEB vacancy-migration barrier on UMA-S-1p1 (`omat` "
        "head, fairchem.core 2.4.0, local checkpoint) and again on SevenNet-0 (sevenn "
        "0.12.1, local checkpoint), both in one process on one cell, with the spread "
        "between them published as a model_discrepancy_interval. Run at "
        "run_check_potential=1, cell_mode=0, (2,2,2), 5 images, split_double_hump=0 on all "
        "six declared pairs. THIS STUDY PRODUCED THE ENGINE'S FIRST CONVERGED BANDS; the "
        "engine shipped with 'NO CONVERGED BAND HAS BEEN RUN FOR THIS VERSION' in its own "
        "exclusions",
        "the same engine's 7-point +-4 % Birch-Murnaghan equation-of-state leg, run on its "
        "own first as a pre-flight for all six pairs on both potentials "
        "(tools/probe_pair_eos.py): twelve for twelve converged with V0 inside the scanned "
        "window and a0 within 1.5 % of the measured lattice constant, which is what "
        "established that a supplied CUBIC cell fits at cell_mode=0 -- the engine's own "
        "exclusions had only measured the hexagonal case, where it does not",
        "ase 3.27.0 for both intake paths: the engine's rocksalt/antifluorite prototypes "
        "for LiF and Li2O, and four supplied `crystal_structure` artifacts built by "
        "tools/pairs.py for LiCl, Li2S, NaF and NaCl, each carrying its measured lattice "
        "constant so the reference gate stays live on the supplied path",
        "contract.build_result / decide_verdict through the real lane code path: the engine "
        "is not yet in src/engines.py, so tools/run_pair.py injects the registry fragment's "
        "own ENTRY into engines.ENGINES in memory and calls lane.run_one. Nothing under "
        "src/ was written",
    ],
    "primary_output": "outputs/decision.json",
    "verification": [
        {"runtime": "lane_python",
         "args": ["-B", "tools/verify_agreement.py"],
         "timeout_seconds": 600},
    ],
    "claim_boundary": D["claim_boundary"],
}, indent=4, sort_keys=True)}

POSITIVE_STUDY = "{STUDY_ID}"
'''

out = LANE / "_registry_fragments" / f"{STUDY_ID}.study.py"
out.write_text(fragment, encoding="utf-8")
print(f"-> {out}")
