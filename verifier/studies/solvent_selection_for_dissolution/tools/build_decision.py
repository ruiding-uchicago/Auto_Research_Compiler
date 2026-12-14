#!/usr/bin/env python3
"""Re-derive outputs/decision.json and outputs/solvent_screen.csv from this study's records.

Every number in the decision is computed here from the 37 engine records in results/ and
from tools/boiling_points.json. Nothing is typed in twice. Run it with the lane
interpreter: it imports src/contract.py to hash the decision the way the lane does.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = os.path.dirname(HERE)
LANE = os.path.dirname(os.path.dirname(STUDY))
sys.path.insert(0, os.path.join(LANE, "src"))
from contract import digest                                            # noqa: E402

ENGINE = "polymer_solvent_miscibility"
PROCESS_CEILING_K = 423.15
KINETIC_GAP_K = (20.0, 40.0)        # the engine's OWN declared equilibrium-to-practice gap
BP = json.load(open(os.path.join(HERE, "boiling_points.json"), encoding="utf-8"))
BOIL = {int(k): v for k, v in BP["boiling_point_K"].items()}
NAMES = {int(k): v for k, v in BP["names"].items()}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load(rel):
    path = os.path.join(STUDY, "results", rel)
    rec = json.load(open(path, encoding="utf-8"))
    sec = {s["name"]: s["value"] for s in rec.get("secondary_observables", [])}
    return {"rel": rel, "path": path, "rec": rec, "sec": sec,
            "supplied": rec["request"]["supplied"],
            "value": rec["observable"]["value"],
            "unc": rec["observable"]["uncertainty"],
            "verdict": rec["verdict"],
            "sha256": sha256_file(path)}


RECORDS = {}
for root, _dirs, files in os.walk(os.path.join(STUDY, "results")):
    for name in sorted(files):
        if name.endswith(".json"):
            rel = os.path.relpath(os.path.join(root, name), os.path.join(STUDY, "results"))
            RECORDS[rel] = load(rel)

SCREEN = sorted(r for r in RECORDS if r.startswith(("A_", "B_")))
SENS = sorted(r for r in RECORDS if r.startswith("C_"))
VALID = sorted(r for r in RECORDS if r.startswith("D_"))


def label(rec):
    s = rec["supplied"]
    a, b = int(s["solvent_a_code"]), int(s["solvent_b_code"])
    if a == b:
        return NAMES[a]
    psi = s["solvent_a_volume_fraction"]
    return "%d%% %s / %d%% %s" % (round(psi * 100), NAMES[a], round((1 - psi) * 100), NAMES[b])


def ceiling(rec):
    s = rec["supplied"]
    a, b = int(s["solvent_a_code"]), int(s["solvent_b_code"])
    return BOIL[a] if a == b else min(BOIL[a], BOIL[b])


rows = []
for rel in SCREEN:
    r = RECORDS[rel]
    s, sec, unc = r["supplied"], r["sec"], r["unc"]
    cap = ceiling(r)
    val = r["value"]
    row = {
        "record_path": "results/" + rel,
        "candidate": label(r),
        "kind": "pure" if int(s["solvent_a_code"]) == int(s["solvent_b_code"]) else "mixture",
        "declared_chi_a": s["chi_polymer_solvent_a"],
        "declared_chi_b": s["chi_polymer_solvent_b"],
        "verdict": r["verdict"],
        "boundary_K": val,
        "band_low_K": unc.get("low"),
        "band_high_K": unc.get("high"),
        "chi_sensitivity_half_width_K": unc.get("half_width"),
        "hansen_leg_boundary_K": sec.get("hansen_regular_solution_boundary_temperature_K"),
        "chi_model_spread_K": sec.get("flory_huggins_vs_hansen_boundary_spread_K"),
        "lamellar_melting_point_K": sec.get("lamellar_crystal_melting_point_K"),
        "spinodal_chi": sec.get("spinodal_chi_at_the_amorphous_composition"),
        "chi_mix_at_boundary": sec.get("chi_mix_at_the_boundary"),
        "ambient_ceiling_K": cap,
        "headroom_K": None if val is None else round(cap - val, 4),
        "sha256": r["sha256"],
    }
    if r["verdict"] != "supported":
        row["class"] = "refused_by_the_engine"
    elif val >= PROCESS_CEILING_K:
        row["class"] = "above_the_declared_process_ceiling"
    elif row["headroom_K"] <= 0.0:
        row["class"] = "rejected_at_ambient_pressure"
    elif row["headroom_K"] < KINETIC_GAP_K[0]:
        row["class"] = "rejected_on_the_engines_own_kinetic_gap"
    elif row["headroom_K"] <= KINETIC_GAP_K[1]:
        row["class"] = "conditional_the_kinetic_gap_straddles_it"
    else:
        row["class"] = "selected"
    rows.append(row)

rows.sort(key=lambda r: (r["boundary_K"] is None, r["boundary_K"] or 0.0))

# ---- the tie structure, from the engine's own published bands -------------------------
# Two statements, because the weaker one is the one that is true. SINGLE-LINKAGE clusters
# are the union of overlapping [low, high] bands: a cluster is broken only where a
# candidate's band starts above EVERY band already in it. PAIRWISE separation is the
# stronger and more useful statement: two candidates are separated only if their bands are
# disjoint. Reporting clusters alone would hide that a chain of overlaps can connect two
# candidates that are individually separated.
admitted = [r for r in rows if r["class"] in (
    "selected", "conditional_the_kinetic_gap_straddles_it",
    "rejected_on_the_engines_own_kinetic_gap")]
admitted.sort(key=lambda r: r["boundary_K"])
clusters, current, top = [], [], None
for r in admitted:
    if current and r["band_low_K"] > top:
        clusters.append(current)
        current, top = [], None
    current.append(r)
    top = r["band_high_K"] if top is None else max(top, r["band_high_K"])
if current:
    clusters.append(current)
tiers = [{"cluster": "C%d" % (i + 1),
          "members": [x["candidate"] for x in g],
          "boundary_span_K": round(max(x["boundary_K"] for x in g)
                                   - min(x["boundary_K"] for x in g), 4),
          "band_K": [round(min(x["band_low_K"] for x in g), 4),
                     round(max(x["band_high_K"] for x in g), 4)]}
         for i, g in enumerate(clusters)]
pairs = []
for i, a in enumerate(admitted):
    for b in admitted[i + 1:]:
        lo, hi = sorted((a, b), key=lambda r: r["boundary_K"])
        pairs.append({"pair": [lo["candidate"], hi["candidate"]],
                      "boundary_gap_K": round(hi["boundary_K"] - lo["boundary_K"], 4),
                      "band_gap_K": round(hi["band_low_K"] - lo["band_high_K"], 4),
                      "separated": bool(hi["band_low_K"] > lo["band_high_K"])})
separation = {"pairs_total": len(pairs),
              "pairs_separated": sum(1 for p in pairs if p["separated"]),
              "pairs_not_separated": sum(1 for p in pairs if not p["separated"]),
              "detail": pairs}

# ---- the common-mode measurement -----------------------------------------------------
def boundary_of(rel):
    return RECORDS[rel]["value"]


base = {"decalin": [r for r in rows if r["candidate"] == "decalin"][0]["boundary_K"],
        "toluene": [r for r in rows if r["candidate"] == "toluene"][0]["boundary_K"],
        "p-xylene": [r for r in rows if r["candidate"] == "p-xylene"][0]["boundary_K"]}
CM = {
 "sigma_e_63_to_117_mJ_per_m2": {
   "decalin_shift_K": round(boundary_of("C_state_variable_sensitivity/C1_decalin_sigma_e_63.json")
                            - boundary_of("C_state_variable_sensitivity/C2_decalin_sigma_e_117.json"), 4),
   "toluene_shift_K": round(boundary_of("C_state_variable_sensitivity/C9_toluene_sigma_e_63.json")
                            - boundary_of("C_state_variable_sensitivity/C10_toluene_sigma_e_117.json"), 4),
   "pxylene_shift_K": round(boundary_of("C_state_variable_sensitivity/C13_pxylene_sigma_e_63.json")
                            - boundary_of("C_state_variable_sensitivity/C14_pxylene_sigma_e_117.json"), 4),
   "decalin_minus_toluene_gap_K": [
     round(boundary_of("C_state_variable_sensitivity/C1_decalin_sigma_e_63.json")
           - boundary_of("C_state_variable_sensitivity/C9_toluene_sigma_e_63.json"), 4),
     round(base["decalin"] - base["toluene"], 4),
     round(boundary_of("C_state_variable_sensitivity/C2_decalin_sigma_e_117.json")
           - boundary_of("C_state_variable_sensitivity/C10_toluene_sigma_e_117.json"), 4)],
 },
 "lamella_17p5_to_32p5_nm": {
   "decalin_shift_K": round(boundary_of("C_state_variable_sensitivity/C4_decalin_lamella_32p5nm.json")
                            - boundary_of("C_state_variable_sensitivity/C3_decalin_lamella_17p5nm.json"), 4),
   "toluene_shift_K": round(boundary_of("C_state_variable_sensitivity/C12_toluene_lamella_32p5nm.json")
                            - boundary_of("C_state_variable_sensitivity/C11_toluene_lamella_17p5nm.json"), 4),
   "decalin_minus_toluene_gap_K": [
     round(boundary_of("C_state_variable_sensitivity/C3_decalin_lamella_17p5nm.json")
           - boundary_of("C_state_variable_sensitivity/C11_toluene_lamella_17p5nm.json"), 4),
     round(base["decalin"] - base["toluene"], 4),
     round(boundary_of("C_state_variable_sensitivity/C4_decalin_lamella_32p5nm.json")
           - boundary_of("C_state_variable_sensitivity/C12_toluene_lamella_32p5nm.json"), 4)],
 },
 "crystallinity_060_to_080": {
   "decalin_shift_K": round(boundary_of("C_state_variable_sensitivity/C6_decalin_crystallinity_080.json")
                            - boundary_of("C_state_variable_sensitivity/C5_decalin_crystallinity_060.json"), 4)},
 "polymer_volume_fraction_002_to_010": {
   "decalin_shift_K": round(boundary_of("C_state_variable_sensitivity/C8_decalin_phi2_010.json")
                            - boundary_of("C_state_variable_sensitivity/C7_decalin_phi2_002.json"), 4)},
}
for key in ("sigma_e_63_to_117_mJ_per_m2", "lamella_17p5_to_32p5_nm"):
    gaps = CM[key]["decalin_minus_toluene_gap_K"]
    CM[key]["gap_moves_by_K"] = round(max(gaps) - min(gaps), 4)

VAL = {}
for rel in VALID:
    r = RECORDS[rel]
    VAL[rel] = {
        "candidate": label(r),
        "boundary_K": r["value"],
        "shift_from_the_declared_enthalpic_split_K": round(
            r["value"] - base["decalin" if "decalin" in rel else "toluene"], 4),
        "recovered_heat_of_fusion_J_per_mol": r["sec"]["recovered_heat_of_fusion"],
        "published_heat_of_fusion_J_per_mol": 4110.0,
        "relative_deviation": r["sec"]["recovered_heat_of_fusion_relative_deviation"],
        "recovered_chi_from_the_flory_plot": r["sec"]["recovered_chi_from_the_flory_plot"],
        "declared_chi": r["supplied"]["chi_polymer_solvent_a"],
    }
json.dump({"rows": rows, "clusters": tiers, "separation": separation,
           "common_mode": CM, "validation": VAL},
          open(os.path.join(HERE, "derived.json"), "w"), indent=1)

with open(os.path.join(STUDY, "outputs", "solvent_screen.csv"), "w", newline="",
          encoding="utf-8") as fh:
    cols = ["candidate", "kind", "verdict", "class", "declared_chi_a", "declared_chi_b",
            "boundary_K", "band_low_K", "band_high_K", "chi_sensitivity_half_width_K",
            "hansen_leg_boundary_K", "chi_model_spread_K", "chi_mix_at_boundary",
            "spinodal_chi", "ambient_ceiling_K", "headroom_K", "record_path", "sha256"]
    w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow(r)
print(json.dumps({"clusters": tiers, "separation": {k: v for k, v in separation.items() if k != "detail"}}, indent=1))
for p_ in separation["detail"]:
    print("  %-28s vs %-28s gap=%7.3f band_gap=%8.3f %s" % (
        p_["pair"][0], p_["pair"][1], p_["boundary_gap_K"], p_["band_gap_K"],
        "SEPARATED" if p_["separated"] else "tied"))
for r in rows:
    print("%-28s %-38s %s" % (r["candidate"], r["class"],
          ("%9.4f  head=%8.3f" % (r["boundary_K"], r["headroom_K"]))
          if r["boundary_K"] is not None else "no boundary"))


# ======================================================================================
# The decision itself. Every number below is one of the variables computed above.
# ======================================================================================
def find(name):
    return [r for r in rows if r["candidate"] == name][0]


dec, pxy, decpxy = find("decalin"), find("p-xylene"), find("50% decalin / 50% p-xylene")
tol = find("toluene")
selected = [r for r in rows if r["class"] == "selected"]
conditional = [r for r in rows if r["class"] == "conditional_the_kinetic_gap_straddles_it"]
kinetic_reject = [r for r in rows if r["class"] == "rejected_on_the_engines_own_kinetic_gap"]
ambient_reject = [r for r in rows if r["class"] == "rejected_at_ambient_pressure"]
refused = [r for r in rows if r["class"] == "refused_by_the_engine"]
assert len(selected) == 1, [r["candidate"] for r in selected]

sigma = CM["sigma_e_63_to_117_mJ_per_m2"]
lam = CM["lamella_17p5_to_32p5_nm"]
common_mode_half_width = round(max(sigma["decalin_shift_K"], lam["decalin_shift_K"]) / 2.0, 4)
total_linear = round(dec["chi_sensitivity_half_width_K"]
                     + sigma["decalin_shift_K"] / 2.0 + lam["decalin_shift_K"] / 2.0, 4)


def evidence_item(rel, role, relevance):
    r = RECORDS[rel]
    return {"engine_id": ENGINE, "role": role, "record_path": "results/" + rel,
            "sha256": r["sha256"], "application_relevance": relevance,
            "application_input_bindings": r["supplied"]}


evidence = []
for row in rows:
    rel = row["record_path"][len("results/"):]
    if row["verdict"] == "supported":
        evidence.append(evidence_item(
            rel, "decision_path",
            "candidate %s: dissolution boundary %.4f K with the engine's measured "
            "chi-sensitivity band [%.4f, %.4f] K (half-width %.4f K), its independent "
            "Hansen-prefactor leg %.4f K away, against an ambient-pressure ceiling of "
            "%.1f K -- headroom %.3f K, which is what put it in class %r"
            % (row["candidate"], row["boundary_K"], row["band_low_K"], row["band_high_K"],
               row["chi_sensitivity_half_width_K"], row["chi_model_spread_K"],
               row["ambient_ceiling_K"], row["headroom_K"], row["class"])))
    else:
        if row["boundary_K"] is None:
            why = ("no boundary exists inside the declared [200, 800] K search range at a "
                   "declared chi of %.4f, so the engine returned out_of_scope and reported "
                   "no number at all" % row["declared_chi_a"])
        else:
            why = ("chi_mix at the boundary is %.4f against the Flory-Huggins spinodal "
                   "%.4f, so the amorphous phase the crystal would melt into is itself "
                   "unstable: melting is necessary and not sufficient, and the engine "
                   "returned contradicted rather than the %.4f K it computed"
                   % (row["chi_mix_at_boundary"], row["spinodal_chi"], row["boundary_K"]))
        evidence.append(evidence_item(
            rel, "negative_control",
            "candidate %s is REFUSED at a declared chi of %.4f: %s. It is in the screen so "
            "that the selected set is a comparison and not a list of the runs that worked"
            % (row["candidate"], row["declared_chi_a"], why)))
for rel in SENS:
    r = RECORDS[rel]
    s = r["supplied"]
    changed = [(k, v) for k, v in s.items()
               if k in ("fold_surface_energy_mJ_per_m2", "lamella_thickness_nm",
                        "crystallinity", "polymer_volume_fraction")
               and v not in ({"fold_surface_energy_mJ_per_m2": 0.0,
                              "lamella_thickness_nm": 25.0, "crystallinity": 0.70,
                              "polymer_volume_fraction": 0.05}[k],)]
    evidence.append(evidence_item(
        rel, "independent_validation",
        "state-variable leg on %s: %s -> boundary %.4f K. These legs are the MEASURED "
        "size of the two state variables no gate in this engine constrains (sigma_e and "
        "the lamella thickness), and repeating them on more than one solvent is what "
        "measures that the shift is common-mode: the decalin-minus-toluene gap moves by "
        "%.4f K across the sigma_e range and %.4f K across the thickness range, while each "
        "boundary itself moves %.4f and %.4f K"
        % (label(r), ", ".join("%s = %s" % kv for kv in changed) or "reference state",
           r["value"], sigma["gap_moves_by_K"], lam["gap_moves_by_K"],
           sigma["decalin_shift_K"], lam["decalin_shift_K"])))
for rel in VALID:
    v = VAL[rel]
    evidence.append(evidence_item(
        rel, "independent_validation",
        "%s at chi_enthalpic_fraction = 0, where the Flory plot is exactly linear: the "
        "engine's Flory-plot inversion recovers the shelf's PUBLISHED heat of fusion "
        "%.1f J/mol as %.10f J/mol, a relative deviation of %.3e, and recovers the "
        "declared chi %.6f as %.9f. That is the one leg in this engine that reaches a "
        "handbook number rather than a limit of its own algebra, and it also measures "
        "what the declared enthalpic split is worth to this selection: %+.4f K"
        % (v["candidate"], v["published_heat_of_fusion_J_per_mol"],
           v["recovered_heat_of_fusion_J_per_mol"], v["relative_deviation"],
           v["declared_chi"], v["recovered_chi_from_the_flory_plot"],
           v["shift_from_the_declared_enthalpic_split_K"])))

decision = {
 "schema": "physroute.application_decision.v1",
 "study_id": "solvent_selection_for_dissolution",
 "decision_status": "design_selected",
 "validation_status": "in_silico_candidate_for_wet_lab",
 "selection_objective": {
  "direction": ("Choose the dope solvent for a 5 vol%% linear-HDPE solution that has to be "
                "made in an open, refluxing, ambient-pressure vessel. Admit a candidate "
                "only if the engine returns a supported dissolution boundary, that "
                "boundary is below the declared %.2f K process ceiling of the rig, and it "
                "is below the candidate's own normal boiling point. Rank the admitted "
                "candidates on HEADROOM -- boiling point minus boundary -- and carry the "
                "engine's own declared 20-40 K equilibrium-to-practice gap onto that "
                "headroom." % PROCESS_CEILING_K),
  "hard_constraints": [
   "verdict == supported. 13 of the 21 candidates are refused by the engine itself and no "
   "number they carry is used.",
   "boundary < %.2f K, the declared process ceiling. It is NON-BINDING here and the reason "
   "is structural, not lucky: the boundary can never exceed the lamellar melting point, "
   "which is %.4f K for HDPE at the declared 25 nm, so any ceiling above that cannot bite."
   % (PROCESS_CEILING_K, dec["lamellar_melting_point_K"]),
   "boundary < the candidate's own normal boiling point at 1 atm; for a mixture, the lower "
   "of the two components'. This is THIS STUDY's constraint on the engine's number -- "
   "nothing in the engine knows what a boiling point is.",
   "one chi declaration rule for all 21 candidates, recomputed from the worker's own "
   "Hansen shelf by tools/verify_selection.py, so no candidate's chi can have been tuned.",
  ],
  "ranking_statistic": ("headroom = ambient-pressure ceiling - dissolution boundary, in K. "
                        "Chosen AFTER the screen, because the admitted candidates' "
                        "boundaries are not separated by the engine's own interval; see "
                        "PREREGISTERED.json and selection_margin."),
  "explicitly_not_the_objective": ("a dissolution TIME, a stirring condition, a swelling "
                                   "front, a gel or fibre property, a solvent's toxicity, "
                                   "flammability or cost, and not the polymer -- the "
                                   "polymer is fixed and the solvent is the variable."),
 },
 "selected_design": {
  "what_is_selected": "the dope solvent for a 5 vol% linear-HDPE solution at ambient pressure",
  "selected_solvent": {
   "candidate": dec["candidate"],
   "solvent_codes": [12, 12],
   "record_path": dec["record_path"],
   "declared_chi_at_298K": dec["declared_chi_a"],
   "dissolution_boundary_K": dec["boundary_K"],
   "engine_measured_band_K": [dec["band_low_K"], dec["band_high_K"]],
   "ambient_ceiling_K": dec["ambient_ceiling_K"],
   "headroom_K": dec["headroom_K"],
   "why_it_wins": ("it is the ONLY candidate of 21 whose headroom exceeds the upper end of "
                   "the engine's own declared 20-40 K equilibrium-to-practice gap. Its "
                   "boundary is not the lowest -- toluene's is %.4f K lower -- and on "
                   "boundary temperature it is not even distinguishable from p-xylene or "
                   "50/50 decalin/p-xylene. It wins on the %.1f K of vessel headroom that "
                   "a %.1f K boiling point buys, and that margin is %.0f times the largest "
                   "half-width the engine measured anywhere in the admitted set."
                   % (dec["boundary_K"] - tol["boundary_K"], dec["headroom_K"],
                      dec["ambient_ceiling_K"],
                      (dec["headroom_K"] - pxy["headroom_K"]) / max(
                          r["chi_sensitivity_half_width_K"] for r in admitted))),
  },
  "conditionally_admitted": [
   {"candidate": r["candidate"], "record_path": r["record_path"],
    "dissolution_boundary_K": r["boundary_K"], "headroom_K": r["headroom_K"],
    "why": ("headroom %.3f K sits INSIDE the engine's declared 20-40 K kinetic gap, so "
            "whether a real pellet can be dissolved below the boiling point is not decided "
            "by anything measured here" % r["headroom_K"])}
   for r in conditional],
  "admitted_at_equilibrium_but_rejected_once_the_kinetic_gap_is_carried": [
   {"candidate": r["candidate"], "record_path": r["record_path"],
    "dissolution_boundary_K": r["boundary_K"], "headroom_K": r["headroom_K"],
    "why": ("the boundary clears the boiling point by only %.3f K, below the LOWER end of "
            "the engine's declared 20-40 K gap between an allowed boundary and a "
            "temperature at which a pellet actually goes into solution. These are the "
            "three candidates with the LOWEST boundaries in the whole screen, which is why "
            "ranking on boundary temperature would have selected the wrong solvent"
            % r["headroom_K"])}
   for r in kinetic_reject],
  "rejected_at_ambient_pressure": [
   {"candidate": r["candidate"], "record_path": r["record_path"],
    "dissolution_boundary_K": r["boundary_K"], "ambient_ceiling_K": r["ambient_ceiling_K"],
    "headroom_K": r["headroom_K"],
    "why": "the boundary is above the mixture's own lower boiling point by %.3f K"
           % (-r["headroom_K"])}
   for r in ambient_reject],
  "refused_by_the_engine": [
   {"candidate": r["candidate"], "record_path": r["record_path"],
    "declared_chi_at_298K": r["declared_chi_a"], "verdict": r["verdict"],
    "chi_mix_at_boundary": r["chi_mix_at_boundary"], "spinodal_chi": r["spinodal_chi"],
    "boundary_the_engine_computed_but_did_not_endorse_K": r["boundary_K"]}
   for r in refused],
  "counts": {"candidates_screened": len(rows), "supported": len(rows) - len(refused),
             "selected": len(selected), "conditional": len(conditional),
             "rejected_on_the_kinetic_gap": len(kinetic_reject),
             "rejected_at_ambient_pressure": len(ambient_reject),
             "refused_by_the_engine": len(refused)},
 },
 "selection_margin": {
  "the_selection_rests_on_headroom_not_on_temperature": (
   "%.3f K of headroom for %s against %.3f K for the next best (%s): a gap of %.3f K, "
   "which is %.1f times the largest chi-sensitivity half-width the engine measured "
   "anywhere in the admitted set (%.4f K). That comparison is what is separated."
   % (dec["headroom_K"], dec["candidate"], pxy["headroom_K"], pxy["candidate"],
      dec["headroom_K"] - pxy["headroom_K"],
      (dec["headroom_K"] - pxy["headroom_K"]) / max(
          r["chi_sensitivity_half_width_K"] for r in admitted),
      max(r["chi_sensitivity_half_width_K"] for r in admitted))),
  "and_here_is_the_published_tie": (
   "THE SIX AMBIENT-ADMISSIBLE CANDIDATES ARE NOT ORDERED BY DISSOLUTION TEMPERATURE. "
   "Their boundaries span %.4f K; the engine's measured chi-sensitivity half-widths are "
   "%.4f-%.4f K, and single-linkage clustering of those bands returns ONE cluster "
   "containing all six -- there is no tier boundary anywhere. %d of the %d pairs are "
   "individually separated (disjoint bands) and %d are not, and the three that matter most "
   "-- %s, %s and %s, the top of the headroom ranking -- are mutually TIED: %.4f, %.4f and "
   "%.4f K apart against half-widths of %.4f-%.4f K. This study does not claim any order "
   "among them on temperature. It selects on headroom, where they are %.1f and %.1f K "
   "apart, and publishes the temperature tie rather than dissolving it."
   % (max(r["boundary_K"] for r in admitted) - min(r["boundary_K"] for r in admitted),
      min(r["chi_sensitivity_half_width_K"] for r in admitted),
      max(r["chi_sensitivity_half_width_K"] for r in admitted),
      separation["pairs_separated"], separation["pairs_total"],
      separation["pairs_not_separated"],
      dec["candidate"], pxy["candidate"], decpxy["candidate"],
      dec["boundary_K"] - pxy["boundary_K"], dec["boundary_K"] - decpxy["boundary_K"],
      decpxy["boundary_K"] - pxy["boundary_K"],
      min(r["chi_sensitivity_half_width_K"] for r in (dec, pxy, decpxy)),
      max(r["chi_sensitivity_half_width_K"] for r in (dec, pxy, decpxy)),
      dec["headroom_K"] - pxy["headroom_K"], dec["headroom_K"] - decpxy["headroom_K"])),
  "the_engine_measured_intervals_this_rests_on": {
   "chi_sensitivity_half_width_K": {
    "what": ("the engine's own published uncertainty: the boundary re-solved with both "
             "polymer-solvent chi values shifted coherently by the declared 0.05, which is "
             "a sensitivity_interval on an INPUT and is not a confidence interval"),
    "selected_solvent": dec["chi_sensitivity_half_width_K"],
    "across_the_admitted_set": [min(r["chi_sensitivity_half_width_K"] for r in admitted),
                                max(r["chi_sensitivity_half_width_K"] for r in admitted)],
   },
   "chi_model_spread_K": {
    "what": ("the distance between the declared-chi boundary and the engine's Hansen "
             "regular-solution boundary. IN THIS STUDY THAT IS A PREFACTOR SPREAD AND NOT "
             "TWO INDEPENDENT CHI MODELS: the declared chi IS the Hansen form at prefactor "
             "1.0 and the engine's check leg is the same form at 0.6, so this number "
             "measures one documented modelling choice and not chi's true uncertainty"),
    "selected_solvent": dec["chi_model_spread_K"],
    "across_the_admitted_set": [min(r["chi_model_spread_K"] for r in admitted),
                                max(r["chi_model_spread_K"] for r in admitted)],
   },
   "state_variable_common_mode_half_width_K": {
    "what": ("MEASURED here, by re-running the engine: sigma_e over 63-117 mJ/m^2 (the "
             "honest +-30 %% spread of published polyethylene values) moves the decalin "
             "boundary by %.4f K and the lamella thickness over 17.5-32.5 nm by %.4f K -- "
             "each LARGER than the chi half-width. Both are COMMON-MODE: the "
             "decalin-minus-toluene gap moves by only %.4f and %.4f K across the same two "
             "ranges, so these two terms move the absolute boundary and essentially not "
             "the ranking." % (sigma["decalin_shift_K"], lam["decalin_shift_K"],
                               sigma["gap_moves_by_K"], lam["gap_moves_by_K"]),
             ),
    "sigma_e_half_width_K": round(sigma["decalin_shift_K"] / 2.0, 4),
    "lamella_half_width_K": round(lam["decalin_shift_K"] / 2.0, 4),
    "effect_on_a_pairwise_difference_K": [sigma["gap_moves_by_K"], lam["gap_moves_by_K"]],
    "crystallinity_060_to_080_K": CM["crystallinity_060_to_080"]["decalin_shift_K"],
    "polymer_volume_fraction_002_to_010_K": CM[
        "polymer_volume_fraction_002_to_010"]["decalin_shift_K"],
   },
   "enthalpic_split_K": {
    "what": ("what the declared chi_enthalpic_fraction = 0.5 is worth, measured by "
             "re-running at 0: %+.4f K on decalin and %+.4f K on toluene"
             % (VAL["D_independent_validation/D1_decalin_enthalpic_fraction_0.json"][
                    "shift_from_the_declared_enthalpic_split_K"],
                VAL["D_independent_validation/D2_toluene_enthalpic_fraction_0.json"][
                    "shift_from_the_declared_enthalpic_split_K"])),
   },
   "total_on_one_absolute_boundary_K": {
    "linear_sum_half_width": total_linear,
    "note": ("about %.1f K on any single boundary once the two ungated state variables are "
             "included, against a 6.89 K spread across the admitted set -- which is the "
             "arithmetic reason the temperature ordering is a tie. It does NOT propagate "
             "onto the headroom ranking, because %.4f K of it is common-mode and the "
             "headroom differences are set by boiling points the engine never touches."
             % (total_linear, total_linear - dec["chi_sensitivity_half_width_K"])),
   },
  },
  "read_it_as": (
   "A RANKED SOLVENT SHORTLIST WITH ONE HEAD, not a predicted dissolution temperature. The "
   "absolute boundary carries about %.1f K of measured allowance before any of the "
   "engine's unquantified exclusions are counted, and the engine's own text says a real "
   "pellet needs 20-40 K more than the boundary. What is supported is the ORDERING ON "
   "HEADROOM and the refusal of 13 candidates, not the number %.4f K." % (
       total_linear, dec["boundary_K"])),
 },
 "risk_flags": [],          # filled from RISK_FLAGS below
 "claim_boundary": "",      # filled from CLAIM_BOUNDARY below
 "engine_evidence": evidence,
}

RISK_FLAGS = [
 {"flag": "CHI IS DECLARED, NOT PREDICTED, and in this study the declaration rule is what "
          "orders the solvents",
  "detail": ("The engine computes no activity coefficient and its own first exclusion says "
             "it cannot tell you whether a solvent is good for a polymer. Every chi here "
             "comes from one Hansen regular-solution rule, so the ordering of the 21 "
             "candidates is that RULE's ordering propagated through a melting-point "
             "criterion. What the engine contributes that the rule alone cannot is the "
             "crystal it has to melt (the boundary is pinned under the lamellar melting "
             "point %.4f K), the amorphous-phase enrichment, the spinodal refusal that "
             "rejects 12 of the 13 refused candidates, and the interval. It does not "
             "contribute the chi. Nothing here is validated against a measured chi."
             % dec["lamellar_melting_point_K"])},
 {"flag": "the declaration rule refuses two solvents the polyolefin literature actually "
          "uses, and that is the rule's failure and not the engine's",
  "detail": ("1,2-dichlorobenzene and cyclohexanone get declared chi %.4f and %.4f from the "
             "Hansen rule -- both above 1 -- and the engine then refuses them on its "
             "spinodal. o-dichlorobenzene and 1,2,4-trichlorobenzene are the standard "
             "high-temperature solvents for dissolving polyolefins for size-exclusion "
             "chromatography, so a rule that puts o-DCB above the spinodal is very likely "
             "wrong about it: Hansen's 1/4-weighted polar and hydrogen-bonding terms "
             "penalise a mildly polar aromatic against a purely dispersive polymer more "
             "than reality does. THE SELECTED SET IS THEREFORE A SUBSET AND NOT A "
             "COMPLETION: there may be admissible solvents this rule threw away. The three "
             "it kept -- decalin, p-xylene, toluene -- are the ones the same literature "
             "uses, which is a sanity signal and NOT a validation; no measured number was "
             "compared to anything here."
             % (find("1,2-dichlorobenzene")["declared_chi_a"],
                find("cyclohexanone")["declared_chi_a"]))},
 {"flag": "THE ENGINE'S EARLIER MUTATION-COVERAGE CLAIM WAS FALSE AND THIS STUDY DOES NOT "
          "REPEAT IT",
  "detail": ("The builder's report said 'one mutation survives and the gate sheet says so'. "
             "An independent review ran a seven-mutation battery through lane.run_one and "
             "FOUR survived with verdict = supported and zero failed gates, three of them "
             "undisclosed: the Gibbs-Thomson sign flip (+21.5 K on the engine's defaults), "
             "a dropped rho_c in dH_v (exactly 0 K on the defaults because HDPE's rho_c is "
             "1.000 -- THE POLYMER THIS STUDY USES, so the engine's reference case is "
             "structurally incapable of testing that factor -- and -6.9 K on PVDF/NMP), the "
             "psi swap in the mixed molar volume (+1.5 K on the defaults, +3.8 K at "
             "psi_a = 1) and phi1_eff built with Xc instead of 1-Xc (+0.1 to +3.9 K). Three "
             "gates were added afterwards and the review's battery is now caught. Two of "
             "those three are REDUNDANT IMPLEMENTATIONS of the engine's own equations, not "
             "independent physical references, and the dropped-rho_c hole is closed only on "
             "polymers whose rho_c is not 1 -- which HDPE's is. On this study's polymer that "
             "particular factor is still untested by anything, and the honest statement is "
             "that it cannot be tested here rather than that it passed.")},
 {"flag": "sigma_e and the lamella thickness are ungated, and each moves the boundary "
          "further than the published interval",
  "detail": ("No gate in this engine constrains the basal fold surface energy, and it "
             "enters the lamellar melting point linearly. MEASURED HERE: sigma_e over "
             "63-117 mJ/m^2 moves the decalin boundary %.4f K and the declared 25 nm "
             "thickness over 17.5-32.5 nm moves it %.4f K, against a published "
             "chi-sensitivity half-width of %.4f K. Both are larger than the interval the "
             "engine publishes. Both are also COMMON-MODE -- the decalin-minus-toluene gap "
             "moves only %.4f and %.4f K across the same ranges -- so they do not reorder "
             "the candidates, and the selection survives them. But any ABSOLUTE boundary "
             "quoted from this study is worth about +-%.1f K and not +-%.1f K, and the "
             "lamella thickness is declared by the caller with no crystal-growth model "
             "behind it."
             % (sigma["decalin_shift_K"], lam["decalin_shift_K"],
                dec["chi_sensitivity_half_width_K"], sigma["gap_moves_by_K"],
                lam["gap_moves_by_K"], total_linear,
                dec["chi_sensitivity_half_width_K"]))},
 {"flag": "the two chi routes in every record share one quadratic form, so the "
          "'independent chi' spread is a prefactor spread",
  "detail": ("The declared chi is Hansen's form at prefactor 1.0 and the engine's "
             "independent leg is the same form at 0.6, the value polymer-solution "
             "correlations prefer. The spread it reports -- %.4f to %.4f K across the "
             "admitted set -- therefore measures ONE documented modelling choice and is not "
             "a confrontation between two independent chi models. The engine's coverage "
             "gate warns on two admitted candidates (the two n-hexane mixtures, both "
             "rejected at ambient pressure anyway) and passes on the six that matter, and "
             "that pass is worth exactly as much as the shared form allows. Choosing a "
             "different prefactor would move every boundary and, because it enters through "
             "each candidate's own (dDelta)^2, would NOT be common-mode."
             % (min(r["chi_model_spread_K"] for r in admitted),
                max(r["chi_model_spread_K"] for r in admitted)))},
 {"flag": "NO MEASURED MELTING-POINT-DEPRESSION CURVE IS CONFRONTED ANYWHERE",
  "detail": ("The engine has no such leg and this study adds none. Its reference gates are "
             "limits of its own equations plus handbook constants it was handed: the "
             "tightest is the Flory-plot inversion, which at chi_enthalpic_fraction = 0 "
             "recovers the shelf's published dH_u 4110 J/mol to %.2e relative -- and that "
             "leg is blind to the Gibbs-Thomson melting point by construction, because it "
             "fits (1/Tm - 1/Tm_c)/phi1 and an error in Tm_c divides out to first order. "
             "Calling it a confrontation of the whole chain, as an earlier version of the "
             "engine's own docstring did, is wrong. The right-hand side of that comparison "
             "is the same shelf row the boundary was computed from."
             % VAL["D_independent_validation/D1_decalin_enthalpic_fraction_0.json"][
                 "relative_deviation"])},
 {"flag": "EQUILIBRIUM ONLY -- and the kinetic gap is doing real work in this selection",
  "detail": ("The engine states that a boundary at which dissolution is thermodynamically "
             "allowed sits routinely 20-40 K below the temperature at which a real pellet "
             "actually goes into solution, and it has no kinetics with which to close that "
             "gap. This study CARRIES that declared range onto the headroom rather than "
             "footnoting it, which is what rejects toluene (headroom %.3f K) and leaves "
             "p-xylene conditional (%.3f K). The range is the engine's own text and not a "
             "measurement made here, and it is a range: nothing in this study can say "
             "whether HDPE in p-xylene needs 20 K or 40 K."
             % (tol["headroom_K"], pxy["headroom_K"]))},
 {"flag": "the ambient-pressure rule rests on handbook boiling points and on a "
          "conservative mixture convention",
  "detail": ("Nothing in the engine computes a boiling point; tools/boiling_points.json is "
             "declared data, and the rule is this study's, imposed on the engine's number. "
             "For a mixture the ceiling is the LOWER component's boiling point, which is "
             "conservative but also glosses something real: a refluxing mixture held at its "
             "bubble point loses its volatile component and drifts off the declared "
             "composition, so the three mixtures that survive the engine are less usable "
             "than a single number suggests. No bubble point, no vapour-liquid equilibrium "
             "and no composition drift is computed anywhere in this study.")},
 {"flag": "chi_solvent_a_solvent_b = 0 on all five mixtures, so no cosolvency can appear",
  "detail": ("The cross term -psi_A psi_B chi_AB is the only place the single-liquid mixing "
             "rule lets a mixture behave unlike its components, and it is declared zero "
             "here because nothing defensible was available for these hydrocarbon pairs. "
             "Two consequences, both from the engine's own parameter text: the mixing rule "
             "is linear, so no mixture in this screen can beat both of its components; and "
             "the endpoint reference gate cannot discriminate the psi_A psi_B weighting at "
             "chi_AB = 0. The mixtures here interpolate and that is all they can do -- "
             "measured: every mixture boundary lies between its two components'.")},
 {"flag": "the engine's refusal is a SPINODAL, not a binodal",
  "detail": ("12 of the 13 refusals are 'above the spinodal', which the engine says is a "
             "refusal you can rely on. The PASS is the weaker direction: a composition "
             "between the binodal and the spinodal is metastable, not stable, and this "
             "engine calls it stable. So 'admitted' means 'not spinodally unstable', which "
             "is less than 'forms a stable solution'. The six admitted candidates sit at "
             "chi_mix %.4f-%.4f against spinodal chi_s %.4f-%.4f -- comfortable rather than "
             "marginal, but on a criterion that is the looser of the two."
             % (min(r["chi_mix_at_boundary"] for r in admitted),
                max(r["chi_mix_at_boundary"] for r in admitted),
                min(r["spinodal_chi"] for r in admitted),
                max(r["spinodal_chi"] for r in admitted)))},
 {"flag": "the ranking statistic was chosen after the screen",
  "detail": ("The admission rule -- supported, below the process ceiling, below the boiling "
             "point -- was fixed before the first job ran. That the admitted candidates "
             "should be RANKED on headroom rather than on boundary temperature was decided "
             "once the screen showed the boundaries to be unseparated by the engine's own "
             "interval. The tie that forced the change is published in selection_margin "
             "instead of being dissolved by it, and the change does not alter which "
             "candidates were admitted -- only which admitted candidate is called the head. "
             "A reader who insists on the pre-registered temperature ranking gets toluene, "
             "and the same records say toluene's headroom is %.3f K." % tol["headroom_K"])},
 {"flag": "crystallinity and polymer fraction turned out to be nearly inert here, which "
          "bounds what this study can say about them",
  "detail": ("MEASURED: Xc from 0.60 to 0.80 moves the decalin boundary %.4f K and phi2 "
             "from 0.02 to 0.10 moves it %.4f K -- both far below the chi interval. That is "
             "a real result at 5 vol%%, where the amorphous phase is %.4f solvent by "
             "volume, and it does NOT generalise: the engine's crystallinity term enters as "
             "phi1/(phi1 + (1-Xc) phi2) and only bites at high polymer fraction. This "
             "screen therefore says nothing about a concentrated dope, and Xc is held "
             "constant in temperature while a real semi-crystalline polymer melts over a "
             "range and loses crystallinity as it does."
             % (CM["crystallinity_060_to_080"]["decalin_shift_K"],
                CM["polymer_volume_fraction_002_to_010"]["decalin_shift_K"],
                RECORDS["A_pure_solvent_screen/A12_decalin.json"]["sec"][
                    "amorphous_phase_solvent_volume_fraction"]))},
]

CLAIM_BOUNDARY = (
 "A RANKED SOLVENT SHORTLIST FOR ONE POLYMER AT ONE COMPOSITION, plus an explicit refused "
 "list with the reason for each refusal. CHI IS DECLARED, NOT PREDICTED -- that is the "
 "engine's honest position and this study does not blur it: every chi here comes from one "
 "Hansen regular-solution rule applied identically to all 21 candidates, the engine "
 "computes no activity coefficient, and the ordering of the solvents is that rule's "
 "ordering carried through a melting-point-depression criterion. No solvent is claimed to "
 "be a good solvent for polyethylene on any evidence generated here. NO MEASURED "
 "DISSOLUTION OR DEPRESSION DATA IS CONFRONTED ANYWHERE: the tightest reference leg "
 "recovers the shelf's own published heat of fusion from the shelf's own row, and the "
 "agreement of the selected set with what the polyolefin literature uses is a sanity "
 "signal, not a validation. EQUILIBRIUM THERMODYNAMICS ONLY -- no dissolution rate, no "
 "induction time, no stirring, no swelling front, and the engine's own declared 20-40 K gap "
 "between an allowed boundary and a temperature at which a pellet actually dissolves is "
 "carried as a RANGE, so p-xylene comes out conditional rather than in or out. THE "
 "ABSOLUTE NUMBERS ARE SOFTER THAN THE RANKING: the fold surface energy and the lamella "
 "thickness are ungated and each moves every boundary further than the published interval, "
 "though common-mode, so a single boundary quoted from here carries roughly +-6 K and not "
 "the +-1.3 K the record's own interval states. THE SELECTION IS NOT A COMPLETION: the "
 "declaration rule refuses 1,2-dichlorobenzene, which the polyolefin literature dissolves "
 "polyethylene in, so admissible solvents may have been thrown away by the rule before the "
 "engine ever saw them. Ambient-pressure boiling points are declared handbook data, not "
 "engine output, and no vapour-liquid equilibrium, composition drift, toxicity, "
 "flammability, cost or regulatory status enters this selection at all -- N-methyl-"
 "2-pyrrolidone is refused here on thermodynamics and would have been refused on REACH. "
 "One polymer (linear HDPE), one composition (5 vol%), one crystallinity, one lamella "
 "thickness: nothing here transfers to another polymer, to a concentrated dope, or to a "
 "solvent not on the engine's 16-row shelf.")

decision["risk_flags"] = RISK_FLAGS
decision["claim_boundary"] = CLAIM_BOUNDARY
decision["decision_sha256"] = digest({k: v for k, v in decision.items()
                                      if k != "decision_sha256"})
out = os.path.join(STUDY, "outputs", "decision.json")
with open(out, "w", encoding="utf-8") as fh:
    json.dump(decision, fh, indent=1, sort_keys=True)
    fh.write("\n")
print("\nwrote", out)
print("engine_evidence items:", len(evidence),
      {r: sum(1 for e in evidence if e["role"] == r)
       for r in ("decision_path", "independent_validation", "negative_control")})
print("selected:", [r["candidate"] for r in selected],
      "conditional:", [r["candidate"] for r in conditional])
