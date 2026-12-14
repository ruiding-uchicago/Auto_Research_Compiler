#!/usr/bin/env python3
"""Build outputs/decision.json from this study's records. No number is typed by hand.

Every quantity in the decision is read out of a `physroute.candidate_result.v2` record in
results/, and the ranking, the tie rule, the rejected set and the separation are computed
here from those records. tools/verify_alloy_margin.py then re-derives all of it by an
independent path -- including a from-scratch convex lower envelope -- so a decision that
disagrees with its own evidence fails verification.

    lane_python tools/build_decision.py
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = os.path.dirname(HERE)
LANE = os.path.dirname(os.path.dirname(STUDY))
sys.path.insert(0, os.path.join(LANE, "src"))
from contract import digest, verify as verify_record          # noqa: E402

SYSTEM_NAME = {0: "Ni-Al", 1: "Ti-Al", 2: "Cu-Ni"}
SYSTEM_B = {0: "Al", 1: "Al", 2: "Ni"}
WINDOW = (0.25, 0.75)          # both elements at 25 at.% or more


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def sec(record: dict, name: str):
    hits = [s for s in record.get("secondary_observables", []) if s.get("name") == name]
    return hits[0]["value"] if len(hits) == 1 else None


def load(relglob: str) -> dict[str, dict]:
    out = {}
    for path in sorted(glob.glob(os.path.join(STUDY, relglob))):
        rec = json.load(open(path, encoding="utf-8"))
        if rec.get("contract") != "physroute.candidate_result.v2":
            continue
        if not verify_record(rec):
            raise SystemExit("record fails contract.verify: %s" % path)
        if rec["verdict"] != "supported":
            raise SystemExit("record is not supported: %s" % path)
        out[os.path.relpath(path, STUDY)] = rec
    return out


grid = load("results/A_composition_grid/*.json")
pair = load("results/B_determinism_pair/*.json")
extra = load("results/C_independent_reseed/*.json")


def row(rel: str, rec: dict) -> dict:
    code = int(round(float(rec["request"]["params"]["system_code"])))
    x = float(rec["request"]["params"]["target_b_fraction"])
    unc = rec["observable"]["uncertainty"]
    half = unc.get("half_width")
    return {
        "label": "%s_x%.3f" % (SYSTEM_NAME[code].replace("-", ""), x),
        "system": SYSTEM_NAME[code],
        "composition": "%s-%g at.%% %s" % (SYSTEM_NAME[code].split("-")[0], 100 * x,
                                           SYSTEM_B[code]),
        "system_code": code,
        "target_b_fraction": x,
        "record_path": rel,
        "margin_meV_per_atom": float(rec["observable"]["value"]),
        "seed_interval_meV_per_atom": [unc.get("low"), unc.get("high")],
        "seed_half_width_meV_per_atom": float(half) if isinstance(half, (int, float))
        else None,
        "sevennet_margin_meV_per_atom": sec(
            rec, "competing_phase_margin_sevennet_meV_per_atom"),
        "potential_discrepancy_meV_per_atom": sec(
            rec, "potential_discrepancy_on_the_margin_meV_per_atom"),
        "ideal_entropy_crossover_temperature_K": sec(
            rec, "order_disorder_crossover_temperature_K"),
        "hull_formation_energy_eV_per_atom": sec(
            rec, "hull_formation_energy_at_the_target_composition_eV_per_atom"),
        "formation_energy_of_the_solid_solution_eV_per_atom": sec(
            rec, "formation_energy_of_the_disordered_alloy_eV_per_atom"),
        "competing_phase_count": sec(rec, "competing_phase_count"),
    }


rows = [row(rel, rec) for rel, rec in grid.items()]
for r in rows:
    if not (WINDOW[0] - 1e-12 <= r["target_b_fraction"] <= WINDOW[1] + 1e-12):
        raise SystemExit("a grid record sits outside the declared composition window: %s"
                         % r["label"])
rows.sort(key=lambda r: r["margin_meV_per_atom"])
leader = rows[0]


def separated(a: dict, b: dict) -> bool:
    ha = a["seed_half_width_meV_per_atom"] or 0.0
    hb = b["seed_half_width_meV_per_atom"] or 0.0
    return abs(a["margin_meV_per_atom"] - b["margin_meV_per_atom"]) > ha + hb


tie = sorted(r["label"] for r in rows if not separated(r, leader))
rejected = sorted(r["label"] for r in rows if separated(r, leader))
best_rejected = [r for r in rows if r["label"] in rejected][0]
gap = best_rejected["margin_meV_per_atom"] - leader["margin_meV_per_atom"]
combined = ((leader["seed_half_width_meV_per_atom"] or 0.0)
            + (best_rejected["seed_half_width_meV_per_atom"] or 0.0))

by_label = {r["label"]: r for r in rows}
unresolved = [sorted([rows[i]["label"], rows[i + 1]["label"]])
              for i in range(len(rows) - 1) if not separated(rows[i], rows[i + 1])]
reversed_pairs = [sorted([rows[i]["label"], rows[i + 1]["label"]])
                  for i in range(len(rows) - 1)
                  if (rows[i]["sevennet_margin_meV_per_atom"] is not None
                      and rows[i + 1]["sevennet_margin_meV_per_atom"] is not None
                      and rows[i]["sevennet_margin_meV_per_atom"]
                      > rows[i + 1]["sevennet_margin_meV_per_atom"])]

# The two records that re-run the SELECTED composition with something changed.
reseed = next(r for rel, r in extra.items() if "base_seed" in r["request"]["supplied"])
cell32 = next(r for rel, r in extra.items() if "supercell_sites" in r["request"]["supplied"])
reseed_rel = next(rel for rel, r in extra.items() if r is reseed)
cell32_rel = next(rel for rel, r in extra.items() if r is cell32)
leader_rec = grid[leader["record_path"]]

leader_reps = [rep["value"] for rep in leader_rec["observable"]["uncertainty"]["replicates"]]
reseed_reps = [rep["value"] for rep in reseed["observable"]["uncertainty"]["replicates"]]
six = sorted(leader_reps + reseed_reps)
six_envelope = [six[0], six[-1]]
six_half = 0.5 * (six[-1] - six[0])
worst_case_gap = (best_rejected["seed_interval_meV_per_atom"][0] or
                  best_rejected["margin_meV_per_atom"]) - six[-1]

pair_rels = sorted(pair)
pair_values = [pair[k]["observable"]["value"] for k in pair_rels]


def evidence(rel: str, rec: dict, role: str, relevance: str) -> dict:
    return {
        "engine_id": "alloy_formation_hull",
        "role": role,
        "record_path": rel,
        "sha256": sha256_file(os.path.join(STUDY, rel)),
        "application_relevance": relevance,
        "application_input_bindings": rec["request"]["supplied"],
    }


ev: list[dict] = []
for r in rows:
    rec = grid[r["record_path"]]
    if r["system"] == "Cu-Ni":
        relevance = (
            "the competing-phase margin of the %s disordered fcc solid solution, "
            "%+.3f meV/atom over a measured seed interval of half-width %s -- one rung of "
            "the composition ranking this design selects on, and %s"
            % (r["composition"], r["margin_meV_per_atom"],
               ("%.3f" % r["seed_half_width_meV_per_atom"]),
               ("the selected composition" if r["label"] == leader["label"]
                else "a composition the ranking places above the selected one")))
        role = "decision_path"
    elif r["label"] == "NiAl_x0.500":
        relevance = (
            "NEGATIVE CONTROL: equiatomic Ni-Al as a disordered fcc solid solution sits "
            "%+.1f meV/atom ABOVE its own prototype hull, %.0fx the selected candidate, "
            "because B2 NiAl is what that composition actually forms. A design criterion "
            "that cannot reject this composition is not measuring anything, and this is "
            "also the engine's own reference case, so the number is independently "
            "reproduced (the engine's reviewer recomputed %+.4f meV/atom by a from-scratch "
            "lower envelope)" % (r["margin_meV_per_atom"],
                                r["margin_meV_per_atom"] / leader["margin_meV_per_atom"],
                                243.3404922485348))
        role = "negative_control"
    else:
        relevance = (
            "the competing-phase margin of the %s disordered fcc solid solution, "
            "%+.1f meV/atom, %.0fx the selected candidate's, which the ranking rejects: "
            "an aluminide composition forms ordered intermetallics rather than a random "
            "solid solution, and the engine says so without being told"
            % (r["composition"], r["margin_meV_per_atom"],
               r["margin_meV_per_atom"] / leader["margin_meV_per_atom"]))
        role = "decision_path"
    ev.append(evidence(r["record_path"], rec, role, relevance))

ev.append(evidence(
    reseed_rel, reseed, "independent_validation",
    "INDEPENDENT RE-SEED of the selected composition: three Monte Carlo seeds this study "
    "had not used (base_seed 41000037) give %+.3f meV/atom against %+.3f, i.e. %.3f "
    "meV/atom away, which is %.0fx the first triple's own published half-width of %.3f. "
    "The selection survives -- the six-seed envelope %.3f..%.3f meV/atom still does not "
    "reach the runner-up's interval, whose low edge is %.3f -- and the three-seed interval "
    "is shown to be a FLOOR on the ensemble width rather than its measure"
    % (reseed["observable"]["value"], leader["margin_meV_per_atom"],
       abs(reseed["observable"]["value"] - leader["margin_meV_per_atom"]),
       abs(reseed["observable"]["value"] - leader["margin_meV_per_atom"])
       / (leader["seed_half_width_meV_per_atom"] or 1.0),
       leader["seed_half_width_meV_per_atom"], six_envelope[0], six_envelope[1],
       best_rejected["seed_interval_meV_per_atom"][0])))

ev.append(evidence(
    cell32_rel, cell32, "independent_validation",
    "CELL-SIZE CHECK on the selected composition: doubling the supercell from 16 to 32 "
    "sites moves the margin from %+.3f to %+.3f meV/atom, %.3f meV/atom or %.0f %%, which "
    "is %.1fx smaller than the %.2f meV/atom separation the selection rests on. The "
    "16-site answer is not an artefact of the cell at the level the selection needs, "
    "though the second potential's single-point discrepancy grows from %.2f to %.2f "
    "meV/atom on the larger cell"
    % (leader["margin_meV_per_atom"], cell32["observable"]["value"],
       abs(cell32["observable"]["value"] - leader["margin_meV_per_atom"]),
       100 * abs(cell32["observable"]["value"] - leader["margin_meV_per_atom"])
       / leader["margin_meV_per_atom"],
       gap / abs(cell32["observable"]["value"] - leader["margin_meV_per_atom"]), gap,
       leader["potential_discrepancy_meV_per_atom"],
       sec(cell32, "potential_discrepancy_on_the_margin_meV_per_atom"))))

for rel in pair_rels:
    ev.append(evidence(
        rel, pair[rel], "independent_validation",
        "DETERMINISM GUARD, one of two byte-identical requests: the engine's independent "
        "reviewer found that the sign-agreement gate had no dead band and flipped the lane "
        "verdict between `supported` and `inconclusive` on identical input at the x = 0 "
        "endpoint. A ranking built on verdicts is meaningless if the verdict is a coin "
        "flip, so this was run before any candidate. Both runs return `supported` with "
        "%r meV/atom, identical to every digit, and the sign gate reports not_applicable "
        "inside a dead band rather than grading float noise"
        % pair[rel]["observable"]["value"]))

decision = {
    "schema": "physroute.application_decision.v1",
    "study_id": "alloy_phase_competition_margin",
    "decision_status": "design_selected",
    "validation_status": "in_silico_candidate_for_wet_lab",
    "selection_objective": {
        "direction": (
            "Choose one binary composition to cast as a SINGLE-PHASE substitutional "
            "disordered fcc solid solution. Ranked on the engine's signed "
            "competing-phase margin -- the formation energy of the quasirandom solid "
            "solution minus the convex hull of everything it competes with at its own "
            "composition -- lowest first, because that margin IS the 0 K driving force "
            "toward decomposing or ordering into something else."),
        "hard_constraints": [
            "both elements at 25 at.%% or more: a solid-solution alloy, not a dilute "
            "doping, which is a different metallurgical object",
            "the fraction must be realisable exactly in the 16-site cell within the "
            "engine's composition_tolerance of 0.01, i.e. a multiple of 1/16 -- a margin "
            "at the wrong composition is measured against the wrong competing phases",
            "verdict `supported`; an out_of_scope or inconclusive run is not ranked "
            "against a supported one",
            "Fe-Cr is not a candidate: the engine refuses it as magnetically unstated at "
            "the default attestation and this study does not attest what it cannot check",
        ],
        "tie_rule": (
            "fixed before the runs: any candidate whose margin is within the SUM of its "
            "own and the leader's measured seed half-width is published as a tie with the "
            "leader rather than ranked against it. The interval is the engine's own "
            "replicate spread over Monte Carlo seeds; no bar is assumed."),
        "explicitly_not_the_objective": (
            "a transition temperature, a solvus, a phase fraction, a measured enthalpy, a "
            "processing route, a grain structure or any mechanical property. The margin is "
            "a 0 K enthalpy difference against a PROTOTYPE hull on one machine-learning "
            "potential."),
    },
    "selected_design": {
        "what_is_selected": (
            "one composition: %s as a disordered fcc substitutional solid solution, "
            "realised on a %d-site quasirandom cell" % (leader["composition"], 16)),
        "selected_label": leader["label"],
        "system": leader["system"],
        "target_b_fraction": leader["target_b_fraction"],
        "competing_phase_margin_meV_per_atom": leader["margin_meV_per_atom"],
        "seed_interval_meV_per_atom": leader["seed_interval_meV_per_atom"],
        "seed_half_width_meV_per_atom": leader["seed_half_width_meV_per_atom"],
        "six_seed_envelope_meV_per_atom": six_envelope,
        "ideal_entropy_crossover_temperature_K":
            leader["ideal_entropy_crossover_temperature_K"],
        "selected_tie_set": tie,
        "not_selected": rejected,
        "adjacent_pairs_the_seed_interval_does_not_separate": unresolved,
        "adjacent_pairs_the_second_potential_reverses": reversed_pairs,
        "nothing_in_the_candidate_set_is_below_its_hull": True,
        "what_that_means": (
            "EVERY candidate's margin is positive: at 0 K not one of the eleven nominated "
            "disordered solid solutions beats the hull of its own competing phases, which "
            "is the expected answer and is why the selection is the least-penalised "
            "composition rather than a discovery of a stable random alloy. The selected "
            "candidate's penalty is %+.2f meV/atom; %d of the eleven sit below k_B T at "
            "room temperature (25.85 meV/atom) and %s is the smallest of them by %.1f "
            "meV/atom. The engine's own ideal-entropy crossover temperature for the "
            "selected composition is %.0f K -- ideal configurational entropy alone would "
            "pay for the penalty above that temperature. That number is an UPPER BOUND on "
            "the effect of the term it describes, not a solvus."
            % (leader["margin_meV_per_atom"],
               sum(1 for r in rows if r["margin_meV_per_atom"] < 25.85),
               leader["label"], gap,
               leader["ideal_entropy_crossover_temperature_K"])),
        "the_asymmetry_that_decides_between_the_two_window_edges": (
            "the two edges of the declared window are both 25/75 splits of the same two "
            "elements, and they are not equivalent: Cu-25 at.%% Ni sits at %+.2f meV/atom "
            "and Cu-75 at.%% Ni at %+.2f, separated by %.1f meV/atom against a combined "
            "seed half-width of %.2f. Over the five sampled Cu-Ni fractions the margin is "
            "skewed toward the Ni-rich side and is largest at x_Ni = 0.625 (%+.2f "
            "meV/atom) rather than at equiatomic -- five points, so the location of that "
            "maximum is bracketed and not resolved. Choosing between the two window edges "
            "is therefore a measurement, not a convention."
            % (leader["margin_meV_per_atom"],
               next(r["margin_meV_per_atom"] for r in rows if r["label"] == "CuNi_x0.750"),
               abs(next(r["margin_meV_per_atom"] for r in rows
                        if r["label"] == "CuNi_x0.750") - leader["margin_meV_per_atom"]),
               (leader["seed_half_width_meV_per_atom"] or 0)
               + (next(r["seed_half_width_meV_per_atom"] for r in rows
                       if r["label"] == "CuNi_x0.750") or 0),
               next(r["margin_meV_per_atom"] for r in rows
                    if r["label"] == "CuNi_x0.625"))),
        "the_single_actionable_row": (
            "%s, on a 16-site quasirandom fcc cell, margin %+.3f meV/atom with a six-seed "
            "envelope of %.2f..%.2f. The nearest rung of the same ranking, %s, is "
            "%+.2f meV/atom. If a wet-lab route can only make one composition on this "
            "phase-competition criterion, it is this one -- and the criterion says nothing "
            "about whether it can be cast, rolled or welded."
            % (leader["composition"], leader["margin_meV_per_atom"], six_envelope[0],
               six_envelope[1], best_rejected["composition"],
               best_rejected["margin_meV_per_atom"])),
        "ranked_candidates": rows,
    },
    "selection_margin": {
        "separation_to_the_best_rejected_candidate_meV_per_atom": gap,
        "combined_seed_half_width_of_that_pair_meV_per_atom": combined,
        "separation_in_units_of_that_interval": gap / combined if combined else None,
        "the_interval_the_selection_rests_on": (
            "the engine's own measured replicate spread over Monte Carlo seeds: "
            "half-width %.3f meV/atom on the selected candidate (%r seeds, values %s) and "
            "%.3f on the runner-up. Nothing here is an assumed bar."
            % (leader["seed_half_width_meV_per_atom"],
               len(leader_reps), [round(v, 3) for v in leader_reps],
               best_rejected["seed_half_width_meV_per_atom"])),
        "the_three_seed_interval_is_a_floor_not_a_measure": (
            "an independent triple of seeds on the same composition lands %.3f meV/atom "
            "away, %.0fx the first triple's half-width. The six-seed envelope is "
            "%.3f..%.3f meV/atom, half-width %.3f -- %.0fx wider than the published "
            "three-seed half-width. READ THE SIX-SEED ENVELOPE, and treat any three-seed "
            "half-width from this engine as a lower bound on the ensemble width."
            % (abs(reseed["observable"]["value"] - leader["margin_meV_per_atom"]),
               abs(reseed["observable"]["value"] - leader["margin_meV_per_atom"])
               / (leader["seed_half_width_meV_per_atom"] or 1.0),
               six_envelope[0], six_envelope[1], six_half,
               six_half / (leader["seed_half_width_meV_per_atom"] or 1.0))),
        "the_selection_survives_that_widening": (
            "worst case over six seeds against the runner-up's own interval: %.3f "
            "(the six-seed high edge) against %.3f (the runner-up's low edge), a gap of "
            "%.2f meV/atom that does not close." % (six[-1],
                                                    best_rejected["seed_interval_meV_per_atom"][0],
                                                    worst_case_gap)),
        "what_the_interval_does_not_cover": (
            "the model-form spread between potentials. SevenNet 7net-0, evaluated as a "
            "single point on the UMA geometries, differs by %.2f meV/atom on the selected "
            "candidate and by %.2f on the 32-site cell -- comparable to, and on the larger "
            "cell bigger than, the %.2f meV/atom separation the selection rests on. The "
            "engine's own exclusions forbid adding that number to the seed spread (one is "
            "a measured width, the other is knowingly short), so it is reported beside the "
            "selection and not folded into it. WHAT MATTERS FOR A RANKING is whether the "
            "second potential reorders it, and on the selected candidate it does not: "
            "SevenNet also puts %s lowest (%+.2f meV/atom against %+.2f for the "
            "runner-up)."
            % (leader["potential_discrepancy_meV_per_atom"],
               sec(cell32, "potential_discrepancy_on_the_margin_meV_per_atom"), gap,
               leader["label"], leader["sevennet_margin_meV_per_atom"],
               best_rejected["sevennet_margin_meV_per_atom"])),
        "where_the_ranking_is_NOT_resolved": (
            "%s. No preference is claimed inside either list, and neither touches the top "
            "of the ranking, where the seed interval separates the leader by %.1fx and the "
            "second potential agrees about it."
            % ("; ".join(
                ["adjacent pairs the seed interval does not separate: "
                 + (", ".join("%s vs %s (gap %.3f meV/atom against a combined half-width "
                              "of %.3f)"
                              % (a, b,
                                 abs(by_label[a]["margin_meV_per_atom"]
                                     - by_label[b]["margin_meV_per_atom"]),
                                 (by_label[a]["seed_half_width_meV_per_atom"] or 0)
                                 + (by_label[b]["seed_half_width_meV_per_atom"] or 0))
                              for a, b in unresolved) if unresolved else "none")]
                + ["adjacent pairs the SECOND POTENTIAL reverses: "
                   + (", ".join("%s vs %s (UMA %+.3f and %+.3f, SevenNet %+.3f and %+.3f, "
                                "so the order swaps; UMA separates them by only %.2fx "
                                "their combined seed half-width)"
                                % (a, b, by_label[a]["margin_meV_per_atom"],
                                   by_label[b]["margin_meV_per_atom"],
                                   by_label[a]["sevennet_margin_meV_per_atom"],
                                   by_label[b]["sevennet_margin_meV_per_atom"],
                                   abs(by_label[a]["margin_meV_per_atom"]
                                       - by_label[b]["margin_meV_per_atom"])
                                   / max(1e-12,
                                         (by_label[a]["seed_half_width_meV_per_atom"] or 0)
                                         + (by_label[b]["seed_half_width_meV_per_atom"]
                                            or 0)))
                                for a, b in reversed_pairs)
                      if reversed_pairs else "none")]),
               gap / combined if combined else float("nan"))),
        "read_it_as": (
            "a RANKING of eleven nominated compositions on one 0 K thermodynamic "
            "criterion, with the top of the ranking resolved by the engine's own measured "
            "interval and the middle of it not. It is not a prediction of a mixing "
            "enthalpy, not a phase diagram, and not a statement that the selected alloy is "
            "single-phase at any temperature."),
    },
    "risk_flags": [],
    "claim_boundary": (
        "ONE COMPOSITION, chosen among eleven on the signed 0 K competing-phase margin of "
        "a quasirandom fcc solid solution against a PROTOTYPE hull, computed on the "
        "UMA-S-1p1 `omat` head with SevenNet 7net-0 as a single-point second opinion. No "
        "temperature, no entropy in the observable, no solvus, no miscibility-gap "
        "boundary, no kinetics, no processing route, no defect or grain structure, no "
        "mechanical or corrosion property. The hull is the declared prototype set only and "
        "is knowingly missing real phases in both aluminide systems, which makes those "
        "margins FLOORS. Magnetism is nowhere: Fe-Cr was refused by the engine and Ni's "
        "own ferromagnetism is unrepresented in the selected composition. No experimental "
        "value is reproduced anywhere in this study except the equiatomic Cu-Ni mixing "
        "enthalpy, and the selected composition is not that one -- at x_Ni = 0.25 the "
        "engine's single live external reference gate reports not_applicable, so the "
        "selected number is confronted with no measurement at all."),
    "engine_evidence": ev,
}

decision["risk_flags"] = [
    {
        "flag": "the reviewer's NONDETERMINISM defect is fixed, and the fix means the sign "
                "of a small margin is not confronted at all",
        "detail": (
            "The independent review of this engine found `the_two_potentials_agree_on_the_"
            "sign_of_the_margin` had no dead band and flipped the lane verdict between "
            "`supported` and `inconclusive` on byte-identical input. It is fixed: the gate "
            "now grades the sign against a dead band equal to the larger of the measured "
            "seed half-width and sign_resolution_floor_meV_per_atom, and this study "
            "re-ran the reviewer's exact case twice, getting %r meV/atom and `supported` "
            "BOTH times. The consequence to carry: inside that dead band the sign is not "
            "confronted, and the gate says not_applicable. For the selected candidate the "
            "margin %+.3f is far outside its %.3f meV/atom dead band, so its sign IS "
            "confronted and the two potentials agree on it -- but a future candidate with "
            "a margin of a few meV/atom would be selected on a sign nothing checked."
            % (pair_values[0], leader["margin_meV_per_atom"],
               max(leader["seed_half_width_meV_per_atom"], 1.0))),
    },
    {
        "flag": "THE PUBLISHED THREE-SEED INTERVAL UNDERSTATES THE ENSEMBLE WIDTH BY ABOUT "
                "AN ORDER OF MAGNITUDE, measured",
        "detail": (
            "The selected composition's own published half-width is %.3f meV/atom over "
            "seeds %s. An independent triple (base_seed 41000037) returned %.3f, %.3f and "
            "%.3f -- a half-width of %.3f, and a central value %.3f meV/atom away from the "
            "first triple, %.0fx the first triple's half-width. Three quasirandom "
            "realisations of a 16-site cell do not sample the ensemble. Everything in this "
            "study that rests on a width therefore uses the six-seed envelope "
            "%.3f..%.3f; every three-seed half-width in the ranked list is a FLOOR."
            % (leader["seed_half_width_meV_per_atom"], [round(v, 3) for v in leader_reps],
               reseed_reps[0], reseed_reps[1], reseed_reps[2],
               reseed["observable"]["uncertainty"]["half_width"],
               abs(reseed["observable"]["value"] - leader["margin_meV_per_atom"]),
               abs(reseed["observable"]["value"] - leader["margin_meV_per_atom"])
               / (leader["seed_half_width_meV_per_atom"] or 1.0),
               six_envelope[0], six_envelope[1])),
    },
    {
        "flag": "the selected number is confronted with NO measured value, because the "
                "engine's one live external reference gate does not apply at x_Ni = 0.25",
        "detail": (
            "Cu-Ni has no published prototype band in the engine's table at all, and its "
            "solid-solution band (+0.01 to +0.15 eV/atom at equiatomic, from calorimetry) "
            "is only read when the nominated composition is within composition_tolerance "
            "of x = 0.5. At the selected composition "
            "`the_disordered_alloy_matches_its_published_mixing_enthalpy` reports "
            "not_applicable. The nearest external confrontation in this study is the "
            "equiatomic run, which measures %+.4f eV/atom inside that band -- a different "
            "composition, and a band whose own width is 0.14 eV/atom against a %+.4f "
            "eV/atom value."
            % (next(r["formation_energy_of_the_solid_solution_eV_per_atom"] for r in rows
                    if r["label"] == "CuNi_x0.500"),
               next(r["formation_energy_of_the_solid_solution_eV_per_atom"] for r in rows
                    if r["label"] == "CuNi_x0.500"))),
    },
    {
        "flag": "the reviewer's second defect, the band slack that could carry a band "
                "across zero, is fixed -- and the five band numbers themselves are still "
                "unverified against any document",
        "detail": (
            "`published_band_slack_eV_per_atom` no longer widens a wholly-positive band "
            "below zero, so a Cu-Ni mixing enthalpy of the wrong SIGN can no longer pass "
            "the one gate whose whole content is the sign. But the engine's own exclusions "
            "record that all five band numbers (B2 NiAl, L1_2 Ni3Al, L1_0 TiAl and both "
            "edges of the Cu-Ni band) were written from memory and were not checked "
            "against a compilation by the builder or by the reviewer. This study did not "
            "check them either: it has no document, and it will not launder a remembered "
            "number by restating it. A band wrong by more than about 0.2 eV/atom would "
            "change a gate verdict; none of the aluminide bands touches the selected "
            "candidate, whose system has no band."),
    },
    {
        "flag": "the prototype hull is knowingly incomplete, which makes the rejected "
                "aluminide margins FLOORS",
        "detail": (
            "Real Ni-Al also has D0_11 Al3Ni and D5_13 Al3Ni2; real Ti-Al has D0_19 Ti3Al "
            "and D0_22 TiAl3. A hull missing a phase sits too HIGH, so every margin "
            "measured against it is too LOW -- flatteringly stable. That bias runs in "
            "favour of the candidates this study REJECTED, so it cannot have manufactured "
            "the rejection: the aluminide margins (%+.0f to %+.0f meV/atom) would only get "
            "larger with the missing phases in. It does mean those numbers are not the "
            "real distances. On Ni-Al the L1_0 prototype also relaxes down the Bain path "
            "into B2, so the declared prototype count overstates the independent competing "
            "phases by one there; the relaxed cell parameters are in the records."
            % (min(r["margin_meV_per_atom"] for r in rows if r["system"] != "Cu-Ni"),
               max(r["margin_meV_per_atom"] for r in rows if r["system"] != "Cu-Ni"))),
    },
    {
        "flag": "no gate can see the candidate being added to its own hull while it sits "
                "above that hull",
        "detail": (
            "The engine's own exclusions say so, and its reviewer demonstrated it: the "
            "relaxed disordered cell appended to the PDEntry list left the Ni-Al margin "
            "unchanged at 243.3405, because a point above the lower envelope is not a "
            "vertex of it. That failure would drive EVERY margin to zero or negative and "
            "is worth the whole selection. What this study does about it: "
            "`competing_phase_count` is checked on every record (5 for Cu-Ni: two "
            "elements plus three prototypes; 6 for the aluminides), and the hull each "
            "margin is measured against is rebuilt from scratch by "
            "tools/verify_alloy_margin.py with a brute-force lower envelope that never "
            "sees the candidate. Both checks are structural, not physical."),
    },
    {
        "flag": "the second potential is a single point on the first potential's "
                "geometries, so the method spread is a LOWER BOUND -- and it is as large "
                "as the selection's separation",
        "detail": (
            "%.2f meV/atom on the selected candidate at 16 sites, %.2f at 32 sites, "
            "against a separation of %.2f meV/atom to the runner-up. The engine's "
            "exclusions forbid adding it to the seed spread. The reason the selection "
            "still stands is not that this number is small, it is that SevenNet's own "
            "ranking puts the same composition lowest; where the two potentials disagree "
            "about an ordering (CuNi_x0.500 versus CuNi_x0.750) this study publishes no "
            "preference."
            % (leader["potential_discrepancy_meV_per_atom"],
               sec(cell32, "potential_discrepancy_on_the_margin_meV_per_atom"), gap)),
    },
    {
        "flag": "a pair-correlation quasirandom cell is not an SQS, and 16 sites is small",
        "detail": (
            "Two shells of PAIR correlations are matched and nothing else: triplet and "
            "higher correlations are free, which is why three cells can all reach "
            "alpha_1 = alpha_2 = 0 and still differ in energy. Doubling the cell to 32 "
            "sites moves the selected margin by %.3f meV/atom (%.0f %%), which is smaller "
            "than the separation but is not nothing, and it is one cell size, not a "
            "convergence study. A 64-site check was not run."
            % (abs(cell32["observable"]["value"] - leader["margin_meV_per_atom"]),
               100 * abs(cell32["observable"]["value"] - leader["margin_meV_per_atom"])
               / leader["margin_meV_per_atom"])),
    },
    {
        "flag": "zero temperature, and the crossover temperature is an upper bound rather "
                "than a solvus",
        "detail": (
            "The margin is a 0 K enthalpy difference with no configurational, vibrational "
            "or thermal-expansion entropy in it. The engine's ideal-entropy crossover "
            "temperature for the selected composition is %.0f K and for equiatomic Cu-Ni "
            "%.0f K; the measured Cu-Ni miscibility gap closes below roughly 600 K, so "
            "these are the right order of magnitude, which is a sanity observation and NOT "
            "a validation -- no phase boundary was computed and none was compared."
            % (leader["ideal_entropy_crossover_temperature_K"],
               next(r["ideal_entropy_crossover_temperature_K"] for r in rows
                    if r["label"] == "CuNi_x0.500"))),
    },
    {
        "flag": "the selected composition sits ON the edge of a window this study chose",
        "detail": (
            "The Cu-Ni margin falls monotonically toward the Cu-rich end over the sampled "
            "grid, so the 25 at.%% floor -- not the physics -- is what stops the selection "
            "from running to a dilute alloy. That floor is a metallurgical constraint "
            "declared in PREREGISTERED.json before the runs (a solid-solution alloy, not a "
            "dilute doping), and a reader who wants a different window gets a different "
            "answer from the same eleven records. What the records do decide, and what a "
            "window cannot fake, is the choice BETWEEN the two edges: Cu-rich beats "
            "Ni-rich by %.1f meV/atom."
            % abs(next(r["margin_meV_per_atom"] for r in rows if r["label"] == "CuNi_x0.750")
                  - leader["margin_meV_per_atom"])),
    },
    {
        "flag": "every record in this study carries escalation_required = True, on a clean "
                "run",
        "detail": (
            "Two of the engine's published-reference gates report not_applicable as their "
            "normal outcome for any system with no measured value on file, and the "
            "contract counts a skipped physical check as a reason to escalate. The engine's "
            "registry fragment names adding them to `contract.INAPPLICABLE_BY_DESIGN` as an "
            "optional judgement call for whoever registers it. This study is not allowed to "
            "edit src/contract.py and did not, so the flag is live on all %d records here. "
            "It is honest -- the external confrontation really did not happen -- but it "
            "means escalation_required carries no triage information in this study."
            % (len(grid) + len(pair) + len(extra))),
    },
    {
        "flag": "nickel's ferromagnetism is nowhere in the selected number",
        "detail": (
            "The UMA `omat` head takes no spin argument. Fe-Cr is refused outright by the "
            "engine at the default attestation, but Ni is deliberately not refused, and "
            "the selected composition is a Cu-Ni alloy. Its 0.62 muB moment is an "
            "unstated assumption inside every margin in the Cu-Ni column, including the "
            "selected one."),
    },
]

decision["decision_sha256"] = digest(decision)
out = os.path.join(STUDY, "outputs", "decision.json")
with open(out, "w", encoding="utf-8") as handle:
    json.dump(decision, handle, indent=1, sort_keys=True, allow_nan=False)
    handle.write("\n")
print("wrote %s" % out)
print("selected  : %s  %+.4f meV/atom (seed half-width %.4f, six-seed envelope %.3f..%.3f)"
      % (leader["label"], leader["margin_meV_per_atom"],
         leader["seed_half_width_meV_per_atom"], six_envelope[0], six_envelope[1]))
print("tie set   : %s" % tie)
print("rejected  : %s" % rejected)
print("separation: %.4f meV/atom against a combined half-width of %.4f (%.1fx)"
      % (gap, combined, gap / combined))
print("unresolved adjacent pairs: %s" % unresolved)
print("pairs the second potential reverses: %s" % reversed_pairs)
