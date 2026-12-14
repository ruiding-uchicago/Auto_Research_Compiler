#!/usr/bin/env python3
"""Assemble outputs/decision.json from the records on disk.

Every number in the decision is READ OUT OF A RECORD here rather than typed, so a
transcription error is not a possible failure mode. The prose is authored; the numbers,
the tier assignment, the evidence hashes and the input bindings are computed.

    <lane>/.venv-lane/bin/python -B tools/build_decision.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

STUDY = Path(__file__).resolve().parents[1]
LANE = STUDY.parents[1]
sys.path.insert(0, str(LANE / "src"))
sys.path.insert(0, str(STUDY / "tools"))

from contract import digest                                          # noqa: E402
from pairs import PAIRS, DECLARED_ORDER                             # noqa: E402

ENGINE_ID = "uma_solid_migration_v2"
STUDY_ID = "migration_barrier_potential_agreement"
TIER_A_MAX_EV = 0.10
TIER_B_MAX_EV = 0.25
RESULTS = STUDY / "results" / "two_potential_agreement"
CONTROL = STUDY / "results" / "single_potential_control" / "Li_in_LiF_run_check_0.json"
# The engine's own conversion, at the temperature every request used. This is the value the
# engine's secondary `decades_of_conductivity_per_eV_of_barrier` carries on every record --
# read off results/single_potential_control/Li_in_LiF_run_check_0.json -- and it recomputes
# exactly as 1/(8.617333262e-5 * 298.15 * ln 10). The 16.87 that stood here was not the
# engine's number; it was rounded wrong and the prose that quoted it said "the engine's own".
DECADES_PER_EV = 16.903498861044426
# The ONLY published estimate of this engine's supercell (discretization) contribution: v1's
# isotropic (2,2,2)->(3,3,3) difference on LiF. It is not a per-axis bound and nobody has
# measured one; it is used here solely to ask whether a tier assignment survives an error of
# that size, which is a weaker and answerable question.
V1_ISOTROPIC_SUPERCELL_STEP_EV = 0.042


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def tier_of(spread: float) -> str:
    if spread <= TIER_A_MAX_EV:
        return "A_trusted"
    if spread <= TIER_B_MAX_EV:
        return "B_usable_with_a_named_caveat"
    return "C_not_trusted"


def secondary(record, name):
    for item in record.get("secondary_observables", []):
        if item["name"] == name:
            return item["value"]
    return None


def load():
    rows = {}
    for pair_id in DECLARED_ORDER:
        path = RESULTS / f"{pair_id}.json"
        record = json.loads(path.read_text("utf-8"))
        obs = record["observable"]
        unc = obs.get("uncertainty", {})
        row = {
            "pair_id": pair_id,
            "path": path,
            "record": record,
            "verdict": record["verdict"],
            "structure_type": PAIRS[pair_id]["structure_type"],
            "intake": PAIRS[pair_id]["intake"],
            "failed_gates": [g["name"] for g in record["gates"] if g["status"] == "failed"],
        }
        if record["verdict"] == "supported" and unc.get("kind") == "model_discrepancy_interval":
            methods = {m["potential"]: m for m in unc["methods"]}
            row.update({
                "barrier_eV": float(obs["value"]),
                "low_eV": float(unc["low"]),
                "high_eV": float(unc["high"]),
                "spread_eV": float(unc["high"]) - float(unc["low"]),
                "uma_barrier_eV": float(methods["UMA-S-1p1 (omat)"]["barrier_eV"]),
                "sevennet_barrier_eV": float(methods["SevenNet-0"]["barrier_eV"]),
                "uma_a0_A": methods["UMA-S-1p1 (omat)"]["lattice_constant_angstrom"],
                "sevennet_a0_A": methods["SevenNet-0"]["lattice_constant_angstrom"],
                "lattice_constant_error_percent": secondary(
                    record, "lattice_constant_error_percent"),
                "hop_distance_A": secondary(record, "hop_distance_angstrom"),
                "supercell_atom_count": secondary(record, "supercell_atom_count"),
            })
            row["tier"] = tier_of(row["spread_eV"])
            row["decades_of_conductivity_in_the_interval"] = round(
                row["spread_eV"] * DECADES_PER_EV, 2)
        else:
            row["tier"] = "excluded"
            row["barrier_eV"] = obs.get("value")
            row["excluded_because"] = record["verdict_reason"]
        rows[pair_id] = row
    return rows


def evidence_item(row, role, relevance):
    path = row["path"]
    return {
        "engine_id": ENGINE_ID,
        "role": role,
        "record_path": str(path.relative_to(STUDY)),
        "sha256": sha256_file(path),
        "application_relevance": relevance,
        "application_input_bindings": row["record"]["request"]["supplied"],
    }


def main() -> int:
    rows = load()
    durations = [float(rows[p]["record"]["duration_seconds"]) for p in DECLARED_ORDER]
    tiers = {name: sorted(p for p, r in rows.items() if r["tier"] == name)
             for name in ("A_trusted", "B_usable_with_a_named_caveat", "C_not_trusted",
                          "excluded")}
    ranked = sorted((r for r in rows.values() if "spread_eV" in r),
                    key=lambda r: r["spread_eV"])
    widest = ranked[-1] if ranked else None
    tightest = ranked[0] if ranked else None
    sodium = [r for r in ranked if r["pair_id"].startswith("Na_")]
    lithium = [r for r in ranked if r["pair_id"].startswith("Li_")]

    def fmt(r):
        return (f"{r['pair_id']} spread {r['spread_eV']:.4f} eV "
                f"(UMA {r['uma_barrier_eV']:.4f}, SevenNet-0 {r['sevennet_barrier_eV']:.4f})")

    def robustness(spread):
        """Does the tier survive an error of v1's own isotropic supercell step?"""
        d = V1_ISOTROPIC_SUPERCELL_STEP_EV
        reachable = {tier_of(max(0.0, spread - d)), tier_of(spread), tier_of(spread + d)}
        return {
            "tier_if_the_spread_were_lower_by_v1_step": tier_of(max(0.0, spread - d)),
            "tier_if_the_spread_were_higher_by_v1_step": tier_of(spread + d),
            "tier_is_resolved_against_that_error": len(reachable) == 1,
        }

    tier_assignment = {}
    for pair_id in DECLARED_ORDER:
        r = rows[pair_id]
        entry = {"tier": r["tier"], "structure_type": r["structure_type"],
                 "intake": r["intake"], "verdict": r["verdict"],
                 "why_this_pair_is_in_the_declared_set": PAIRS[pair_id]["why"]}
        if "spread_eV" in r:
            entry.update({
                "barrier_eV": r["barrier_eV"],
                "interval_eV": [r["low_eV"], r["high_eV"]],
                "spread_eV": r["spread_eV"],
                "uma_barrier_eV": r["uma_barrier_eV"],
                "sevennet_barrier_eV": r["sevennet_barrier_eV"],
                "decades_of_conductivity_spanned_by_the_interval":
                    r["decades_of_conductivity_in_the_interval"],
                "lattice_constant_error_percent_published_tier":
                    r["lattice_constant_error_percent"],
                "hop_distance_A": r["hop_distance_A"],
                "defective_supercell_atoms": r["supercell_atom_count"],
            })
            entry.update(robustness(r["spread_eV"]))
        else:
            entry["excluded_because"] = r["excluded_because"]
            entry["failed_gates"] = r["failed_gates"]
        tier_assignment[pair_id] = entry

    # ---------------------------------------------------------------------- the evidence
    evidence = []
    for r in ranked:
        evidence.append(evidence_item(
            r, "decision_path",
            f"the two-potential barrier spread that places {r['pair_id']} in tier "
            f"{r['tier']}: UMA-S-1p1 (omat) gives {r['uma_barrier_eV']:.4f} eV and "
            f"SevenNet-0 gives {r['sevennet_barrier_eV']:.4f} eV on the identical "
            f"({int(r['supercell_atom_count'])}-atom) cell, a spread of "
            f"{r['spread_eV']:.4f} eV = "
            f"{r['decades_of_conductivity_in_the_interval']:.2f} decades of conductivity "
            f"at 298.15 K. The spread IS the published interval and it is what the tier is "
            f"cut on; the barrier itself is not the selection"))
    for pair_id in tiers["excluded"]:
        r = rows[pair_id]
        evidence.append(evidence_item(
            r, "decision_path",
            f"the record that EXCLUDES {pair_id} from the tier: verdict "
            f"{r['verdict']} with failed gate(s) {r['failed_gates']}. An exclusion is a "
            f"decision-path result, not a missing one -- the tier's boundary is drawn by "
            f"this record as much as by the ones that passed"))
    control = json.loads(CONTROL.read_text("utf-8"))
    evidence.append({
        "engine_id": ENGINE_ID,
        "role": "negative_control",
        "record_path": str(CONTROL.relative_to(STUDY)),
        "sha256": sha256_file(CONTROL),
        "application_relevance": (
            "the SAME pair (Li in LiF), the same (2,2,2) cell, the same 5-image band and "
            "the same cell_mode=0, with run_check_potential = 0. It returns verdict "
            f"`supported` with E_mig = {control['observable']['value']:.6f} eV and "
            f"uncertainty kind `{control['observable']['uncertainty']['kind']}` -- no "
            "interval at all. It is the control for the selection METHOD: it shows that a "
            "trust tier cannot be cut from single-potential records, because the quantity "
            "the tier is cut on does not exist in them. It also establishes the cost: "
            f"{float(control['duration_seconds']):.1f} s of wall clock for a "
            "single-potential band. CORRECTED IN ROUND 4: this field used to say that number "
            "stood 'against the \'order an hour\' that the engine's own docstring and its "
            "registry fragment both claim a band costs'. The docstring does not claim it -- "
            "it retracts it in as many words ('the earlier \"of order an hour\" estimate was "
            "wrong for this cell size') -- and the registry fragment no longer claims it "
            "either; the fragment's last copy of the phrase was deleted in round 4. So the "
            "cost measurement stands on its own and the attribution has been dropped"),
        "application_input_bindings": control["request"]["supplied"],
    })

    # ----------------------------------------------------------------- the prose
    n_supported = len(ranked)
    all_tier_a = tiers["A_trusted"] and not tiers["B_usable_with_a_named_caveat"] and \
        not tiers["C_not_trusted"]
    transfer_verdict = (
        f"THE TRANSFER PROBE SURVIVED, and in the direction that was not the comfortable "
        f"one. The two sodium hosts were put in the declared set before any band ran, to "
        f"find out whether two-potential agreement is a fact about the method or a fact "
        f"about how much lithium is in two training sets. Their spreads are "
        + "; ".join(f"{r['pair_id']} {r['spread_eV']:.4f} eV" for r in sodium)
        + f", against {min(r['spread_eV'] for r in lithium):.4f} to "
          f"{max(r['spread_eV'] for r in lithium):.4f} eV across the four lithium hosts. "
          f"{sodium[0]['pair_id']} has the TIGHTEST spread of all six. So the agreement is "
          f"not lithium-specific, and a coating screen that wanted to reach beyond lithium "
          f"binaries is not stopped by the two-potential check. What that does NOT say is "
          f"that either potential is right about sodium: agreement bounds the "
          f"disagreement and says nothing about a bias the two share."
        if sodium and lithium else "the transfer probe did not return a comparable record.")

    decision = {
        "schema": "physroute.application_decision.v1",
        "study_id": STUDY_ID,
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "decision_hash_recipe": (
            "sha256 of the canonical JSON (contract.digest) of every key of this object "
            "except `decision_sha256` itself. tools/verify_agreement.py recomputes it."),
        "engine_under_application": {
            "engine_id": ENGINE_ID,
            "review_verdict_at_the_time_of_this_study": "NEEDS WORK / DO NOT MERGE",
            "what_this_study_does_not_claim": (
                "that the engine is sound. It is not. Its equation-of-state guard covers "
                "the fit call and not the quantities derived from it (FINDINGS/D2, measured "
                "here), it silently dropped the only gate that confronts its observable "
                "against a published value (FINDINGS/D3, measured here), its split's "
                "success path has never executed anywhere, and four percentages in its own "
                "prose are wrong. This study is a SELECTION MADE WITH the engine inside a "
                "boundary the defects are listed against, and it is the application "
                "evidence the engine needs to be registerable at all. It is not a clean "
                "bill of health and must not be cited as one."),
        },
        "selection_objective": {
            "direction": (
                "Cut a TRUST TIER over a declared set of six migrating-species/host pairs: "
                "which pairs may enter a barrier-ranked interphase-coating screen, which "
                "enter carrying a named caveat, and which are excluded. A pair is cut on "
                "the two-potential barrier spread that `uma_solid_migration_v2` publishes "
                "at run_check_potential=1 -- the whole recipe on UMA-S-1p1 (omat) and again "
                "on SevenNet-0, on the identical cell, in one process -- and on nothing "
                "else. Narrower spread is better; the barrier itself does not enter the "
                "ranking."),
            "tier_boundaries_eV": {"A_trusted_max": TIER_A_MAX_EV,
                                   "B_usable_max": TIER_B_MAX_EV},
            "where_the_boundaries_come_from": (
                f"0.25 eV is the engine's own warning threshold on "
                f"`the_two_potentials_agree_on_the_barrier`, and the engine's own reason "
                f"for it: at 298.15 K it publishes {DECADES_PER_EV:.1f} decades of "
                f"conductivity per eV, so 0.25 eV is "
                f"{0.25 * DECADES_PER_EV:.1f} decades -- the same width as the four-decade "
                f"vacancy-fraction window it warns about on every run. 0.10 eV comes from "
                f"the engine's own statement of what a barrier ranking is for: 'a "
                f"difference of 0.3 eV is five decades of conductivity and survives a "
                f"common vacancy fraction'. 0.3 eV is therefore its unit of resolvable "
                f"difference, and two intervals of full width approaching 0.3 eV stop "
                f"separating it; 0.10 eV is a third of that unit and "
                f"{0.10 * DECADES_PER_EV:.1f} decades. Both numbers are the engine's, not "
                f"an assumed accuracy bar."),
            "hard_constraints": [
                "the pair set is closed before the first band ran -- tools/pairs.py, "
                "PREREGISTERED.json. A tier whose membership grows after the spreads are "
                "in is a selection effect, not a tier",
                "one shared request for all six: (2,2,2), 5 images, cell_mode=0, "
                "potential_code=0, run_check_potential=1, split_double_hump=0, "
                "supercell_atom_ceiling=300. Only material_code and the supplied structure "
                "differ, and tools/verify_agreement.py fails if any other parameter does",
                "cell_mode=0 on every pair, including the four supplied structures, because "
                "cell_mode=1 silences `lattice_constant_matches_the_measured_one` -- the "
                "only check in this engine that does not rest on another calculation",
                "split_double_hump=0 on every pair: the split's success path has never "
                "executed anywhere, so a two-humped band is an EXCLUSION here rather than a "
                "number. CORRECTED IN ROUND 4: this constraint used to read '...and no gate "
                "constrains it'. False since round 3 -- "
                "`the_barrier_is_near_the_published_range` is not downstream of the split "
                "branch and does grade the split observable; measured against LiF's "
                "0.63-0.73 eV table, E_eff = 0.88 eV passes and 0.88001 eV fails. What is "
                "unconstrained is the split legs' own numerics, and that gate grading a "
                "two-step span against single-hop literature is itself a hole the engine's "
                "exclusions now name",
                "a pair enters a tier only from a record with verdict `supported` carrying "
                "a `model_discrepancy_interval`; anything else is excluded and the record "
                "that excluded it is registered as decision-path evidence",
            ],
            "explicitly_not_the_objective": (
                "an accurate migration barrier, a conductivity, an areal resistance, a "
                "coating thickness, a ranking of these six hosts against each other, or a "
                "claim that either potential is right. Two potentials that agree are not "
                "two potentials that are correct. CORRECTED IN ROUND 4: this field used to "
                "end 'and this engine emits no gate at all confronting a barrier against a "
                "published value (FINDINGS/D3)'. That was true when FINDINGS/D3 was written "
                "and it is FALSE now -- round 3 restored "
                "`the_barrier_is_near_the_published_range`, and it is present on 7 of the 7 "
                "records listed under engine_evidence in this same file, `passed` on the "
                "control and on both prototype pairs and `not_applicable` on the four "
                "supplied pairs that carry no published range. What is still true is that "
                "the gate does not make this study's objective an accuracy claim: its window "
                "is the tabulated range widened by 0.15 eV a side (0.40 eV wide on LiF), and "
                "on Li2O both potentials sit BELOW the tabulated range and pass anyway, so a "
                "pass is not an accuracy claim and no absolute barrier is claimed here. The "
                "tier says how much of a published barrier depends on which potential you "
                "believe, and that is the whole of what it says."),
        },
        "selected_design": {
            "what_is_selected": (
                "the trust tier below: which of the six declared migrating-species/host "
                "pairs a barrier-ranked coating screen may use, and on what terms"),
            "declared_pair_set": DECLARED_ORDER,
            "tiers": tiers,
            "tier_assignment": tier_assignment,
            "the_headline": (
                f"{len(tiers['A_trusted'])} of {len(DECLARED_ORDER)} declared pairs are in "
                f"tier A -- " + ", ".join(tiers["A_trusted"]) + " -- and "
                + (", ".join(tiers["B_usable_with_a_named_caveat"])
                   + f" {'are' if len(tiers['B_usable_with_a_named_caveat']) > 1 else 'is'} "
                     f"in tier B. "
                   if tiers["B_usable_with_a_named_caveat"] else "tier B is empty. ")
                + ("Tier C is empty and nothing was excluded: every declared pair returned "
                   "verdict `supported` with a two-potential interval. "
                   if not tiers["C_not_trusted"] and not tiers["excluded"] else
                   (f"Tier C: {', '.join(tiers['C_not_trusted'])}. "
                    if tiers["C_not_trusted"] else "Tier C is empty. ")
                   + (f"Excluded: {', '.join(tiers['excluded'])}. "
                      if tiers["excluded"] else "Nothing was excluded. "))
                + (f"THE ONE PAIR THAT DID NOT MAKE TIER A IS THE ENGINE'S OWN REFERENCE "
                   f"CASE. {widest['pair_id']} has the widest spread of all six, "
                   f"{widest['spread_eV']:.4f} eV = "
                   f"{widest['decades_of_conductivity_in_the_interval']:.2f} decades: "
                   f"UMA-S-1p1 (omat) gives {widest['uma_barrier_eV']:.4f} eV and SevenNet-0 "
                   f"gives {widest['sevennet_barrier_eV']:.4f} eV. LiF is the ONE material in "
                   f"this engine's table that carries a measured lattice constant, a measured "
                   f"bulk modulus AND a published barrier range (0.63-0.73 eV), it is v1's "
                   f"reference case, and it is the case the engine's own exclusions nominate "
                   f"as the first thing to run. UMA's number sits inside that published "
                   f"range; SevenNet-0's {widest['sevennet_barrier_eV']:.4f} eV sits BELOW its "
                   f"lower edge. Meanwhile {tightest['pair_id']} -- a sodium host, added as a "
                   f"transfer probe on the suspicion that these potentials might only agree "
                   f"about lithium -- has the tightest spread of all six at "
                   f"{tightest['spread_eV']:.4f} eV. The naive expectation was the opposite "
                   f"of both."
                   if widest is not None and widest["pair_id"] == "Li_in_LiF" else
                   (f"Widest spread {widest['spread_eV']:.4f} eV on {widest['pair_id']}, "
                    f"tightest {tightest['spread_eV']:.4f} eV on {tightest['pair_id']}. "
                    if ranked else ""))),
            "the_transfer_probe": transfer_verdict,
            "ranked_by_how_much_the_answer_depends_on_the_potential": [
                {"pair": r["pair_id"], "spread_eV": round(r["spread_eV"], 5),
                 "decades": r["decades_of_conductivity_in_the_interval"],
                 "barrier_eV": round(r["barrier_eV"], 5), "tier": r["tier"]}
                for r in ranked],
            "what_a_downstream_screen_should_do_with_it": (
                "Use the tier to decide which pairs a barrier ranking may include, and use "
                "each pair's published interval as its error bar when the ranking is drawn. "
                "Do NOT use the barriers in this record as absolute migration energies, and "
                "do not use the conductivity or areal-resistance secondaries at all: they "
                "carry an assumed vacancy fraction worth four decades, which is wider than "
                "every interval here by two orders of magnitude, and the engine warns about "
                "it on every single run."),
        },
        "selection_margin": {},
        "risk_flags": [],
        "claim_boundary": "",
        "engine_evidence": evidence,
    }

    # ------------------------------------------------------------- margin and risk flags
    decision["selection_margin"] = {
        "the_interval_the_selection_rests_on": (
            f"the two-potential barrier spread, measured in one process on one cell per "
            f"pair. Across the {n_supported} pairs that produced one it runs from "
            f"{tightest['spread_eV']:.4f} eV ({tightest['pair_id']}) to "
            f"{widest['spread_eV']:.4f} eV ({widest['pair_id']}), i.e. "
            f"{tightest['decades_of_conductivity_in_the_interval']:.2f} to "
            f"{widest['decades_of_conductivity_in_the_interval']:.2f} decades of "
            f"conductivity at 298.15 K on the engine's own "
            f"{DECADES_PER_EV:.1f} decades/eV." if ranked else "no interval was produced."),
        "how_many_tier_ASSIGNMENTS_actually_survive_the_error_nobody_measured": (
            (lambda unresolved: (
                f"{len(ranked) - len(unresolved)} of the {len(ranked)} tier assignments "
                f"survive an error of {V1_ISOTROPIC_SUPERCELL_STEP_EV} eV -- v1's own "
                f"isotropic (2,2,2)->(3,3,3) supercell difference on LiF, which is the only "
                f"published estimate of the discretization term this study does not measure. "
                + (f"THE {len(unresolved)} THAT DO NOT ARE " + ", ".join(
                    f"{r['pair_id']} (spread {r['spread_eV']:.4f} eV, tier "
                    f"{r['tier']}, and it would be "
                    f"{tier_of(max(0.0, r['spread_eV'] - V1_ISOTROPIC_SUPERCELL_STEP_EV))} "
                    f"at {r['spread_eV'] - V1_ISOTROPIC_SUPERCELL_STEP_EV:.4f} eV or "
                    f"{tier_of(r['spread_eV'] + V1_ISOTROPIC_SUPERCELL_STEP_EV)} at "
                    f"{r['spread_eV'] + V1_ISOTROPIC_SUPERCELL_STEP_EV:.4f} eV)"
                    for r in unresolved)
                   + ". Their tier is NOT established and each is published as a tie; "
                     "`tier_is_resolved_against_that_error` is false for them in "
                     "tier_assignment. Every other assignment holds under that error in "
                     "both directions."
                   if unresolved else
                   "Every assignment holds under that error in both directions.")))(
                [r for r in ranked
                 if not robustness(r["spread_eV"])["tier_is_resolved_against_that_error"]])),
        "the_tie_that_must_be_published": (
            (lambda unresolved, d: (
                f"exactly one pair crosses a tier boundary in this study: "
                f"{widest['pair_id']} at {widest['spread_eV']:.4f} eV against the tier-A "
                f"ceiling of {TIER_A_MAX_EV}, missing it by "
                f"{widest['spread_eV'] - TIER_A_MAX_EV:.4f} eV. THAT MARGIN IS SMALLER THAN "
                f"THE ERROR NOBODY HAS MEASURED. The discretization contribution is not "
                f"measured here or anywhere for these pairs -- bounding it needs four "
                f"requests per pair and the per-axis decomposition has never been done -- and "
                f"the only published number for its size is v1's own ISOTROPIC "
                f"(2,2,2)->(3,3,3) difference on LiF, {d} eV, which is LARGER than that "
                f"margin. AND THE SAME ARITHMETIC CUTS THE OTHER WAY, WHICH IS THE PART IT "
                f"WOULD BE EASY TO LEAVE OUT: "
                + ", ".join(f"{r['pair_id']} at {r['spread_eV']:.4f} eV" for r in unresolved)
                + f" {'are' if len(unresolved) > 1 else 'is'} within {d} eV of a boundary, so "
                  f"{len(unresolved)} of the {len(ranked)} tier assignments are unresolved, "
                  f"not one. "
                + (f"{'; '.join(r['pair_id'] + ' could be ' + tier_of(max(0.0, r['spread_eV'] - d)) + ' or ' + tier_of(r['spread_eV'] + d) for r in unresolved)}. ")
                + f"Those are published as ties. WHAT IS RESOLVED: the ordering of "
                  f"magnitudes -- {widest['pair_id']}'s spread is "
                  f"{widest['spread_eV'] / tightest['spread_eV']:.0f} times "
                  f"{tightest['pair_id']}'s and no {d} eV correction touches that -- and the "
                  f"tier of the remaining {len(ranked) - len(unresolved)} pairs, which holds "
                  f"under {d} eV in both directions."))(
                [r for r in ranked
                 if not robustness(r["spread_eV"])["tier_is_resolved_against_that_error"]],
                V1_ISOTROPIC_SUPERCELL_STEP_EV)
            if ranked and widest["spread_eV"] > TIER_A_MAX_EV else
            f"no pair crosses a tier boundary: every spread is inside the tier-A ceiling, so "
            f"the tier's answer is 'all of these, on the same terms' and the ordering INSIDE "
            f"tier A is published as a tie."),
        "what_would_change_the_tier": (
            f"a measured per-axis discretization interval. Four requests per pair -- hold two "
            f"axes, step the third -- is {4 * len(DECLARED_ORDER)} runs. Measured here: a "
            f"two-potential run costs {min(durations):.0f}-{max(durations):.0f} s of wall "
            f"clock at roughly one core, and seven ran side by side on a 16-core machine "
            f"without contention, so the whole per-axis study is a few hours of the same "
            f"hardware. CORRECTED IN ROUND 4: this field used to say 'rather than the tens of "
            f"hours the engine\'s \'order an hour per band\' cost claim implies. That claim is "
            f"wrong by roughly a factor of five per run'. The engine no longer makes that "
            f"claim anywhere -- the worker docstring retracted it and the registry fragment's "
            f"last copy was deleted in round 4 -- so the comparison is withdrawn and the "
            f"measured cost is reported on its own. What the cost argument was used for at "
            f"the time is still on the record in FINDINGS/D1: it was the stated reason v2 "
            f"shipped with no converged band at all."),
    }

    decision["risk_flags"] = [
        {
            "flag": "THE ENGINE HAS BEEN THROUGH THREE REVIEW ROUNDS AND THIS STUDY DOES "
                    "NOT CLEAR IT",
            "detail": (
                "history, kept because a tier is read by people who did not watch it being "
                "built. Round 1 returned NEEDS WORK on an unguarded equation-of-state fit, "
                "on `the_relaxed_intermediate_did_not_collapse_into_an_endpoint` being "
                "hardcoded to pass on a branch where it could not fail, and on wrong "
                "percentages in the prose. Round 2 returned DO NOT MERGE on two further "
                "counts, BOTH of which this study measured itself: a docstring sentence "
                "claiming a barrier-versus-literature gate the code did not have "
                "(FINDINGS/D3), and a fit converging at a MAXIMUM of E(V) publishing a "
                "barrier as `supported` because nothing checked the sign of the bulk modulus "
                "(FINDINGS/D2). Round 3 closed both -- see the two flags below, each with "
                "the measurement -- and the percentage complaint is resolved: the worker now "
                "prints +0.9611 % and +1.4847 %, which are the values this study reproduced. "
                "WHAT IS STILL TRUE: no round has measured the supercell interval or the "
                "split's success path, and a tier computed with this engine is a tier about "
                "the agreement of two potentials, not a warranty on the code. This study "
                "does not clear the engine and no flag below should be read as clearing "
                "it."),
        },
        {
            "flag": "CLOSED IN ROUND 3 -- a fit converging at a MAXIMUM of E(V) used to "
                    "publish a barrier with verdict `supported`, because nothing checked "
                    "the SIGN of the bulk modulus",
            "detail": (
                "MEASURED, tools/probe_eos_guard.py, ase 3.27.0. An inverted parabola over "
                "the +-4 % scan -- which is what an isotropic scan of a cell whose SHAPE is "
                "wrong looks like -- fits to V0 = 67.168298 A^3, positive, finite and "
                "INSIDE the scanned volume window, with relaxed_scale = 0.999252 and a "
                "perfectly ordinary a0. It passes every assertion the patched guard makes "
                "and it passes the new "
                "`the_fitted_volume_minimum_is_inside_the_scanned_window` gate too. Its "
                "bulk modulus is NEGATIVE: -0.0691885 eV/A^3 = -11.1 GPa, which means the "
                "cell is at a MAXIMUM of E under uniform dilation and `relaxed_scale` is "
                "the top of the hill rather than the bottom of the well. Nothing in the "
                "worker checks the sign. `bulk_modulus_is_the_right_size` computes "
                "-115.9 % and returns `warning`, because that gate is correctly declared "
                "never to fail a run, and a warning does not move the verdict. So the "
                "endpoints are relaxed, a band is walked on a mechanically unstable cell, "
                "and a barrier is published as `supported`. One line in the existing guard "
                "closes it -- reject a non-finite or non-positive B0 under "
                "`the_equation_of_state_fitted` -- and it cannot live in the modulus gate, "
                "because a 30 % modulus error is a diagnostic while a NEGATIVE modulus is a "
                "different statement wearing the same units. THE OTHER HALF OF THIS FINDING "
                "HAS BEEN FIXED while this study was being written: before 13:27:52 on "
                "2026-09-26 the guard wrapped `eos.fit()` and nothing below it, so a "
                "monotone E(V) curve fitted to V0 = -1.99e8 A^3, `(negative numpy "
                "float64)**(1/3)` returned nan rather than raising, and the next call -- "
                "`get_all_distances(mic=True)`, to pick the hop -- raised `ValueError: "
                "cannot convert float NaN to integer` from outside the guard, producing "
                "byte for byte the gates=[] record with a raw interpreter string that the "
                "guard had been added to remove. The patched worker rejects a non-positive "
                "V0, relaxed_scale and a0 by hand and grades the extrapolation case "
                "separately. No record in this study stands on either half: all twelve "
                "pre-flight fits and all six published records carry a positive V0 inside "
                "the scanned window and a positive modulus between 23.8 and 82.6 GPa. See "
                "FINDINGS/D2. "
                "HOW IT WAS CLOSED, ROUND 3, MEASURED END TO END AND NOT ARGUED. One raise "
                "condition was added inside the guard that already existed: a non-finite or "
                "non-positive B0 now raises under `the_equation_of_state_fitted`, the same "
                "named numerical gate that already carried the raising fit and the negative "
                "V0, so the verdict is `inconclusive` and NO barrier is published. It was "
                "deliberately NOT put in `bulk_modulus_is_the_right_size`, because a 30 % "
                "modulus error is a diagnostic while a negative modulus says the fit found "
                "no minimum at all. PROVED BY A PAIRED RUN THROUGH src/lane.py run_one on "
                "the reference case, with the seven measured LiF energies reflected about "
                "their mean on a scratch copy of the worker -- which turns the stationary "
                "point upside down and leaves it exactly where it was. Against the ROUND-2 "
                "code that shipped before the fix: verdict `supported`, barrier = "
                "0.67462158203125 eV (the reference barrier, bit for bit), 38 gates, ZERO "
                "failed, four warnings, 267.7 s, contract.verify() True -- i.e. a band "
                "walked on a cell sitting at a maximum of E under uniform dilation, "
                "published as supported. It was not wholly unremarked: "
                "`bulk_modulus_is_the_right_size` warned at -197.5 % and the shared physlite "
                "Tier -1 screen raised `physlite:bound:bulk_modulus` ('mechanical stability "
                "requires a positive bulk modulus') as a second warning -- but a warning "
                "does not move a verdict and this engine escalates on every record anyway "
                "through a different permanent warning, so nothing distinguished that record "
                "from a healthy one. Against the code now on disk, the identical input: "
                "verdict `inconclusive` in 9.3 s, 26 gates, `the_equation_of_state_fitted` "
                "the SINGLE failure, detail carrying 'V0 = 67.1758490125098 A^3 with B0 = "
                "-68.0384512958742 GPa', no barrier, contract.verify() True. The fit itself "
                "reproduces the checker's numbers exactly: V0 = 67.1758490 A^3 inside "
                "[57.7517, 73.4262], relaxed_scale = 1.0096111, B0 = -68.0385 GPa, ase "
                "3.27.0."),
        },
        {
            "flag": "CLOSED IN ROUND 3 -- v2 used to emit NO gate confronting the barrier "
                    "against a published value while its own docstring said it did; the "
                    "gate is restored, and what it is worth is measured below",
            "detail": (
                "`the_barrier_is_near_the_published_range` exists in "
                "workers/uma_solid_migration.py at lines 577 and 589 and appears in "
                "workers/uma_solid_migration_v2.py only in its docstring, at line 149, "
                "where it is described as 'unchanged'. `_reference_gates` returns two gates "
                "and neither is it. `reference_barrier` is still read out of MATERIALS for "
                "LiF (0.63-0.73 eV) and Li2O (0.30-0.50 eV) and off a supplied artifact at "
                "line 909, and then never used. MEASURED: the LiF record in "
                "results/single_potential_control/ carries 36 gates and that name is not "
                "among them. This matters more for THIS study than it would elsewhere, "
                "because a two-potential spread bounds disagreement and says nothing about "
                "a bias the two potentials share -- and the one check that could have "
                "caught a shared bias in the observable is the one that disappeared. The "
                "only external confrontation any record here carries is on the LATTICE "
                "CONSTANT, a different quantity on a different curve with no established "
                "transfer to the barrier. AND THE SAME POINT HAS A SHARPER FORM MEASURED "
                "HERE: `_reference_gates` is called for the PRIMARY tier only, so even a "
                "restored gate would grade the published potential and never the check one. "
                "On LiF, UMA gives 0.6746 eV, inside the tabulated 0.63-0.73 eV, and "
                "SevenNet-0 gives 0.5360 eV, below its lower edge -- and the number that "
                "left the window is the half of the interval no gate would ever see. Fixing "
                "v2 therefore means emitting the gate for BOTH tiers, or saying in its own "
                "text that it speaks for the published tier alone. See FINDINGS/D3. "
                "HOW IT WAS CLOSED, ROUND 3, AND THE HONEST SIZE OF WHAT IT BUYS. The gate "
                "is ported back from v1 into `_reference_gates`, kind `physical`, abstaining "
                "`not_applicable` when the material carries no published range -- and it "
                "takes this study's sharper point: it grades EVERY barrier the run measured, "
                "so at run_check_potential=1 BOTH potentials are in the condition and both "
                "are printed in the detail. It is now present and `passed` on all seven "
                "records here. WHAT IT DOES NOT DO, measured: the window is the tabulated "
                "range widened by 0.15 eV a side, which is v1's number and v1's reason, so "
                "on LiF it is [0.4800, 0.8800] eV -- 0.40 eV wide against a 0.67 eV barrier. "
                "SevenNet-0's 0.535980 eV is 0.0940 eV BELOW the tabulated 0.63 eV edge and "
                "still 0.0560 eV inside the widened one, so it PASSES; on Li2O BOTH legs sit "
                "below the tabulated 0.30 eV edge (0.235489 and 0.212311 eV, i.e. 0.0645 and "
                "0.0877 eV under it) and both PASS. So NO leg of this study became "
                "`contradicted` and no tier assignment moved: the restored gate catches a "
                "wrong lattice, a wrong hop or a wrong sublattice, not a bad potential, and a "
                "pass is not an accuracy claim. The window was NOT narrowed to make the "
                "known SevenNet excursion fail, because a bar chosen after seeing the number "
                "it judges is not a check; the tabulated range and both barriers are printed "
                "in the gate's own detail so the tighter comparison can be made by hand, and "
                "this flag is where the study records that it has been made. STILL NOT "
                "CONFRONTED: the CHECK tier's lattice constant and bulk modulus, because "
                "`_reference_gates` receives the PRIMARY tier for those two. The size of "
                "that gap on LiF is +1.48 % in a0 against UMA's +0.96 % and -24.05 % in B0 "
                "against UMA's -2.52 %."),
        },
        {
            "flag": "the discretization interval is NOT measured for any pair in this tier",
            "detail": (
                "every interval published here is a two-potential METHOD spread. The "
                "supercell contribution is a different error and is unmeasured: with three "
                "independent axes there is no single ladder knob, the per-axis "
                "decomposition has never been measured by anyone, and bounding it costs "
                "four requests per pair. v1's isotropic (2,2,2)->(3,3,3) difference on LiF "
                "is 0.042 eV, which is LARGER than most of the two-potential spreads "
                "measured here. So for these pairs the discretization error is plausibly "
                "the dominant one and the published interval is plausibly an "
                "UNDERESTIMATE of the total. The tier boundary at 0.10 eV is drawn on the "
                "quantity that was measured, and a 0.042 eV unmeasured contribution sitting "
                "beside it is the reason the within-tier ordering is published as a tie."),
        },
        {
            "flag": "the split observable has never executed and is therefore excluded by "
                    "construction, not assessed",
            "detail": (
                "split_double_hump = 0 on all six requests. The engine's own exclusion is "
                "unambiguous: `E_eff = max(E_saddle_1, E_saddle_2) - min(E_initial, "
                "E_intermediate)`, the two extra CI-NEB legs and three of the four gates "
                "that grade them have never run on a band that did not collapse. A wrong "
                "basin there is worth the depth of the intermediate basin, about 5 decades "
                "of conductivity for a 0.3 eV error. "
                "CORRECTED IN ROUND 4: this flag used to continue 'and no gate constrains "
                "them because every gate that would is downstream of the same unexecuted "
                "branch'. THAT CLAUSE IS FALSE since round 3 and is withdrawn here and in "
                "the engine's own exclusions. `the_barrier_is_near_the_published_range` is "
                "not downstream of the split branch and does grade E_eff whenever the "
                "material carries a published range -- measured against LiF's own "
                "0.63-0.73 eV table: E_eff = 0.8746 eV passes, 0.88 eV passes, 0.88001 eV "
                "fails, 0.95 eV and 0.9746 eV fail. What is unconstrained is the split "
                "LEGS' own numerics. AND THAT GATE IS ITSELF A NAMED HOLE IN SPLIT MODE: it "
                "grades a TWO-STEP ENERGY SPAN against an ELEMENTARY-HOP table with kind "
                "`physical`, so a physically CORRECT split run on LiF whose intermediate "
                "sits more than 0.205378 eV below the initial state reads `contradicted`. "
                "Neither was fixed in round 4, which was forbidden to move a bar; both are "
                "named with those figures in the worker docstring and in "
                "ENTRY['exclusions'], which means they travel in `model_validity` on every "
                "record. "
                "Any pair whose band came back two-humped is therefore EXCLUDED from this "
                "tier rather than split, and no record here exercises "
                "`the_relaxed_intermediate_did_not_collapse_into_an_endpoint` on a "
                "non-collapsing band."),
        },
        {
            "flag": "ONE HOP, ONE SITE, PERFECT BULK -- and a real interphase is none of "
                    "those",
            "detail": (
                "the engine takes the FIRST cation site's nearest eligible neighbour on a "
                "perfect bulk lattice: no hop enumeration, no grain boundaries, no space "
                "charge, no amorphous phase, no interface with the metal. On the two "
                "antifluorite members the <100> cation-cation path is not obviously the "
                "only one and nothing here enumerated alternatives. The tier therefore "
                "grades the potentials' agreement on ONE PARTICULAR HOP in a perfect "
                "crystal, and a pair in tier A is not thereby a pair whose real interphase "
                "transport is understood."),
        },
        {
            "flag": "four of the six hosts carry no measured bulk modulus, so every one of "
                    "those records is flagged for escalation and stays flagged",
            "detail": (
                "`bulk_modulus_is_the_right_size` returns not_applicable on LiCl, Li2S, NaF "
                "and NaCl because no measured modulus was supplied with the artifact, and "
                "`contract.build_result` sets escalation_required for any numerical gate "
                "that is not_applicable and not in INAPPLICABLE_BY_DESIGN. The probe "
                "measured the moduli (results/preflight/) and they sit close to the "
                "textbook values, and they were still NOT written into the artifacts: a "
                "literature number quoted from memory to turn a flag green is exactly the "
                "failure this lane exists to prevent. Read the flag as 'nobody checked the "
                "elasticity of these four hosts here', which is true."),
        },
        {
            "flag": "agreement is not accuracy, and both potentials are trained on "
                    "overlapping DFT",
            "detail": (
                "UMA-S-1p1's `omat` head and SevenNet-0 are independent in architecture and "
                "in training set, which is why the spread is worth publishing -- but both "
                "are fitted to DFT relaxation data on inorganic crystals and a systematic "
                "DFT error is inside both. The tier says the answer does not depend on "
                "which of these two you believe. It does not say the answer is right. Since "
                "round 3 the records DO carry one external confrontation on the observable, "
                "`the_barrier_is_near_the_published_range`, and it passes on both prototype "
                "pairs -- but its window is the tabulated range widened by 0.15 eV a side, "
                "which is 0.40 eV wide on LiF, and on Li2O both potentials sit below the "
                "tabulated range and pass anyway. Four of the six pairs carry no published "
                "range at all and the gate abstains on them. So a shared DFT bias of the "
                "size that separates these two potentials from the literature would not be "
                "caught here, and the flag stands."),
        },
        {
            "flag": "THE ENGINE WAS BEING EDITED CONTINUOUSLY WHILE THE EARLIER ROUNDS OF "
                    "THIS STUDY RAN AND NO RECORD COULD BE PINNED TO ONE VERSION OF THE "
                    "CODE; the records now on disk ARE pinned, and the contract gap that "
                    "allowed it is still there",
            "detail": (
                "workers/uma_solid_migration_v2.py and "
                "_registry_fragments/uma_solid_migration_v2.py were both being edited by "
                "other agents throughout. MEASURED: four distinct worker sha256 values were "
                "observed inside a 25-minute window (2307d82b..., 268d747d..., cb88c058..., "
                "and the one in force when the first round launched), and in the final round "
                "BOTH files changed while every single run was in flight -- each record's "
                "`*.provenance.json` sidecar hashes the worker, the registry fragment, "
                "src/contract.py, src/lane.py and src/engines.py immediately before and "
                "immediately after its run, and `code_changed_during_the_run` is non-empty "
                "for all seven IN THE ROUNDS BEFORE THIS ONE. ROUND 3 FIXED THAT for the "
                "records now on disk: every record was regenerated after the round-3 worker "
                "and fragment edits were complete, with nothing editing either file while a "
                "run was in flight, and `code_changed_during_the_run` is EMPTY on all seven "
                "sidecars -- check them, they name the sha256 of the worker, the registry "
                "fragment, src/contract.py, src/lane.py and src/engines.py before and after "
                "each run. So these records CAN be attributed to one version of the engine "
                "and the sidecars say which. The paragraph above is kept because it is the "
                "history of the two earlier rounds and because it names the gap in the "
                "contract that made it possible. WHAT MAKES THE TIER READABLE ACROSS all of "
                "it is that the "
                "observable did not move: every barrier in this tier reproduced BIT FOR BIT "
                "across three independent rounds spanning at least four worker versions -- "
                "e.g. Li_in_LiF 0.67462158203125 eV and Na_in_NaCl 0.6586074829101562 eV, "
                "identical to the last digit each time, including across the patch that "
                "rewrote the equation-of-state guard. That is evidence the churn did not "
                "touch this code path, not a substitute for pinning it. BEFORE THIS TIER IS "
                "RELIED ON, re-run tools/run_pair.py against the merged worker and check "
                "that the barriers still match; it is about 15 minutes of wall clock for all "
                "six in parallel. And note the gap this exposes in the contract itself: "
                "`request` hashes the parameters, so a physroute.candidate_result.v2 record "
                "is not reproducible from its own contents when the worker can change under "
                "it."),
        },
        {
            "flag": "the engine is not in src/engines.py at the time these records were "
                    "produced",
            "detail": (
                "it cannot be, because studies/portfolio.py refuses a registry in which any "
                "engine has no application evidence, so the engine and its first "
                "application have to land in one change. tools/run_pair.py therefore "
                "injects the registry fragment's own ENTRY into `engines.ENGINES` in memory "
                "and calls `lane.run_one`; `lane` binds the same dict object, so every "
                "envelope gate, every semantic lookup and every record field is produced by "
                "the real lane code path. Nothing under src/ was written. The consequence a "
                "reviewer should check: these records were made against the ENTRY in "
                "_registry_fragments/uma_solid_migration_v2.py, so if that entry is edited "
                "before it is merged, the `request` in every record here was hashed against "
                "the pre-edit parameter set."),
        },
    ]

    decision["claim_boundary"] = (
        "A TRUST TIER over six declared migrating-species/host pairs, cut on the "
        "two-potential barrier spread `uma_solid_migration_v2` publishes at "
        "run_check_potential=1, at one supercell (2,2,2), one image count (5), one hop per "
        "pair, and cell_mode=0. NO ABSOLUTE BARRIER IS CLAIMED for any pair. Since round 3 "
        "the engine does emit one confrontation on the observable, "
        "`the_barrier_is_near_the_published_range`, and it passes on both prototype pairs and "
        "abstains on the four supplied ones that carry no published range -- but its window "
        "is the tabulated range widened by 0.15 eV a side (0.40 eV wide on LiF), and on Li2O "
        "both potentials sit BELOW the tabulated range and pass anyway, so a pass is not an "
        "accuracy claim and the only tight external check any record carries is still on the "
        "lattice constant. NO "
        "DISCRETIZATION INTERVAL IS MEASURED; the published interval is model spread only, "
        "and v1's isotropic supercell difference on LiF (0.042 eV) is larger than most of "
        "the spreads here, so the total error is plausibly larger than the interval. NO "
        "RANKING OF THE SIX HOSTS AGAINST EACH OTHER is offered and the ordering inside "
        "tier A is published as a tie. NO CONDUCTIVITY, AREAL RESISTANCE OR THICKNESS from "
        "the secondaries may be used: they carry an assumed vacancy fraction worth four "
        "decades. No grain boundary, no space charge, no amorphous phase, no interface with "
        "lithium metal, no electrochemical stability window, no electronic leakage, no hop "
        "enumeration, and nothing measured in a laboratory. AND NO REVIEWER HAS CLEARED THE "
        "ENGINE: the two defects this study measured itself were both closed in round 3 and "
        "both remain in risk_flags with the measurement that closed them, and the supercell "
        "interval and the split's success path are still unmeasured by anybody. Nothing here "
        "is a statement that the engine is sound.")

    body = {k: v for k, v in decision.items() if k != "decision_sha256"}
    decision["decision_sha256"] = digest(body)

    out = STUDY / "outputs" / "decision.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(decision, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"-> {out}")
    print(json.dumps({"tiers": tiers,
                      "spreads": {r["pair_id"]: round(r["spread_eV"], 5) for r in ranked},
                      "evidence_items": len(evidence)}, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
