#!/usr/bin/env python3
"""Re-derive this study's selection from its own records. No network, no GPU, no engine run.

Registered as this study's `verification` command, so it has to resolve from a cold start
and it has to be able to FAIL. Every headline number is recomputed from the contract
records in results/ and then compared against outputs/decision.json -- the decision file is
the thing under test, never the source of truth. Tampering with a published number in
decision.json, with a record, or with the frontier makes a named check fail.

  1. every record under results/ is a mie_coated_sphere contract record and passes
     contract.verify; every engine_evidence item's sha256 matches the file bytes and its
     application_input_bindings equal the record's own request.supplied EXACTLY
  2. the decision's own decision_sha256 covers the rest of the decision
  3. the declared instrument setting (window, grid, host index, every tolerance at its
     registry default) is identical in every candidate record, so the candidates are
     comparable
  4. every on-target candidate satisfies the DECLARED acceptance -- |peak - 808.0| <= that
     run's own published uncertainty half_width -- and carries verdict `supported`
  5. the locus table in outputs/target_locus.csv is reproduced from the records, column by
     column, including the derived absorption cross section
  6. the selected frontier is recomputed from the records by non-domination and must equal
     the selected_design, and the 5 nm shell floor must be what excludes the rejected rows
  7. the per-pair tuning ranges are recomputed from the B records, and the four
     metal-core pairs' shortfall to the target is recomputed rather than restated
  8. the measured geometry sensitivity in selection_margin is recomputed from the C records
     and must exceed the numerical half-width by the factor the decision claims
  9. the engine's own registered reference numbers are reproduced by the E records
 10. the five `*_at_peak` secondaries are the series AT the published peak, not the
     grid-maximum column -- the mislabelling the engine's reviewer found, guarded here so a
     regression back to it is visible rather than silent
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = os.path.dirname(HERE)
LANE = os.path.dirname(os.path.dirname(STUDY))
sys.path.insert(0, os.path.join(LANE, "src"))
from contract import digest, verify as verify_record        # noqa: E402

ENGINE_ID = "mie_coated_sphere"
TARGET_NM = 808.0
SHELL_FLOOR_NM = 5.0
# The engine's own registered reference geometries, as THIS study's records return them.
# A failure here says the engine or its permittivity shelf changed, not that the study is
# wrong -- and that is exactly why it is checked.
ENGINE_REFERENCES = {
    "results/E_engine_reference/registry_default_silica_core_gold_shell.json":
        680.3584306219055,
    "results/E_engine_reference/solid_gold_40nm_homogeneous.json": 526.4939216637996,
    "results/E_engine_reference/solid_silver_40nm_homogeneous.json": 423.1272182352791,
}
DECLARED_SETTING = {
    "host_refractive_index": 1.333,
    "wavelength_min_nm": 400.0,
    "wavelength_max_nm": 1400.0,
    "wavelength_grid_points": 401,
}

fails: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> bool:
    print("  %-62s %s%s" % (label, "PASS" if ok else "FAIL",
                            "" if ok else "  -- " + detail))
    if not ok:
        fails.append(label)
    return ok


def close(a, b, tol) -> bool:
    try:
        return abs(float(a) - float(b)) <= tol
    except (TypeError, ValueError):
        return False


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load(rel: str) -> dict:
    with open(os.path.join(STUDY, rel), encoding="utf-8") as handle:
        return json.load(handle)


def walk_records() -> list[str]:
    out = []
    for root, _dirs, names in os.walk(os.path.join(STUDY, "results")):
        for name in sorted(names):
            if name.endswith(".json"):
                out.append(os.path.relpath(os.path.join(root, name), STUDY))
    return sorted(out)


def secondaries(record: dict) -> dict:
    return {item["name"]: item["value"]
            for item in record.get("secondary_observables", [])}


def absorption_cross_section_nm2(record: dict) -> float:
    """C_abs from the engine's own secondaries: Q_abs x pi b^2, b the OUTER radius."""
    sec = secondaries(record)
    supplied = record["request"]["supplied"]
    b_nm = 0.5 * float(supplied["core_diameter_nm"]) + float(supplied["shell_thickness_nm"])
    return float(sec["absorption_efficiency_at_peak"]) * math.pi * b_nm ** 2


def metal_volume_nm3(record: dict) -> float:
    supplied = record["request"]["supplied"]
    a = 0.5 * float(supplied["core_diameter_nm"])
    b = a + float(supplied["shell_thickness_nm"])
    return (4.0 / 3.0) * math.pi * (b ** 3 - a ** 3)


def main() -> int:
    decision = load("outputs/decision.json")
    records = walk_records()
    print("core_shell_plasmon_tuning: re-deriving the selection from %d records" % len(records))

    # ---------------------------------------------------------------- 1. record integrity
    print("\n[1] record integrity")
    loaded: dict[str, dict] = {}
    bad_contract, bad_engine = [], []
    for rel in records:
        record = load(rel)
        loaded[rel] = record
        if not verify_record(record):
            bad_contract.append(rel)
        if (record.get("engine") or {}).get("id") != ENGINE_ID:
            bad_engine.append(rel)
    check("every record passes contract.verify", not bad_contract, str(bad_contract[:3]))
    check("every record is a %s record" % ENGINE_ID, not bad_engine, str(bad_engine[:3]))

    evidence = decision["engine_evidence"]
    hash_bad, bind_bad, verdict_bad, role_bad = [], [], [], []
    for item in evidence:
        rel = item["record_path"]
        path = os.path.join(STUDY, rel)
        if not os.path.isfile(path) or sha256_file(path) != item.get("sha256"):
            hash_bad.append(rel)
            continue
        record = loaded.get(rel) or load(rel)
        if record.get("verdict") != "supported":
            verdict_bad.append(rel)
        if item.get("application_input_bindings") != record["request"]["supplied"]:
            bind_bad.append(rel)
        if item.get("role") not in ("decision_path", "independent_validation",
                                    "negative_control"):
            role_bad.append(rel)
    check("engine_evidence file hashes match the bytes on disk", not hash_bad, str(hash_bad[:3]))
    check("engine_evidence bindings equal request.supplied exactly", not bind_bad,
          str(bind_bad[:3]))
    check("every evidence record carries verdict `supported`", not verdict_bad,
          str(verdict_bad[:3]))
    check("every evidence role is one of the three declared roles", not role_bad,
          str(role_bad[:3]))
    check("at least one evidence item is on the decision path",
          any(item["role"] == "decision_path" for item in evidence))

    # ------------------------------------------------------------ 2. the decision's own hash
    print("\n[2] the decision file has not been edited under its own hash")
    body = {k: v for k, v in decision.items() if k != "decision_sha256"}
    check("decision_sha256 covers the decision",
          decision.get("decision_sha256") == digest(body),
          "recomputed %s" % digest(body))

    # ------------------------------------------- 3. one instrument setting for every candidate
    print("\n[3] one declared instrument setting across the candidate legs")
    candidate_legs = [rel for rel in records
                      if rel.startswith(("results/A_target_locus/",
                                         "results/B_tuning_range/",
                                         "results/C_geometry_sensitivity/"))]
    setting_bad = []
    for rel in candidate_legs:
        supplied = loaded[rel]["request"]["supplied"]
        for key, value in DECLARED_SETTING.items():
            if not close(supplied.get(key), value, 0.0):
                setting_bad.append((rel, key, supplied.get(key)))
    check("every candidate record uses the declared window/grid/host",
          not setting_bad, str(setting_bad[:2]))
    tolerance_keys = ("dipole_limit_tolerance_nm", "frohlich_tolerance_nm",
                      "homogeneous_collapse_tolerance", "optical_theorem_tolerance",
                      "multipole_convergence_tolerance", "ladder_convergence_tolerance_nm",
                      "multipole_order_margin", "quasistatic_reference_diameter_nm")
    loosened = [(rel, key) for rel in candidate_legs for key in tolerance_keys
                if key in loaded[rel]["request"]["supplied"]]
    check("no candidate record overrides an engine tolerance", not loosened,
          str(loosened[:3]))

    # ----------------------------------------------------- 4. the declared acceptance rule
    print("\n[4] the on-target acceptance rule, as declared")
    locus = [rel for rel in records if rel.startswith("results/A_target_locus/")]
    check("the target locus leg is not empty", bool(locus))
    off_target, unsupported = [], []
    for rel in locus:
        record = loaded[rel]
        value = record["observable"]["value"]
        half = record["observable"]["uncertainty"].get("half_width")
        if record["verdict"] != "supported":
            unsupported.append(rel)
        elif value is None or half is None or abs(value - TARGET_NM) > half:
            off_target.append((rel, value, half))
    check("every locus record is `supported`", not unsupported, str(unsupported[:3]))
    check("every locus peak sits on %.1f nm inside its OWN half_width" % TARGET_NM,
          not off_target, str(off_target[:2]))
    kinds = {loaded[rel]["observable"]["uncertainty"].get("kind") for rel in locus}
    check("the published interval is a measured discretization interval",
          kinds == {"discretization_interval"}, str(sorted(kinds)))
    degenerate = [rel for rel in locus
                  if loaded[rel]["observable"]["uncertainty"].get("degenerate")]
    check("no locus record publishes a zero-width interval", not degenerate,
          str(degenerate[:3]))

    # ------------------------------------------------------- 5. the locus table is reproduced
    print("\n[5] outputs/target_locus.csv is reproduced from the records")
    with open(os.path.join(STUDY, "outputs/target_locus.csv"), encoding="utf-8") as handle:
        table = list(csv.DictReader(handle))
    check("the csv has one row per locus record", len(table) == len(locus),
          "%d rows against %d records" % (len(table), len(locus)))
    row_bad = []
    for row in table:
        rel = row["record_path"]
        if rel not in loaded:
            row_bad.append((rel, "missing record"))
            continue
        record = loaded[rel]
        supplied = record["request"]["supplied"]
        sec = secondaries(record)
        # EVERY numeric column, not a chosen few: a column nobody recomputes is a column
        # anybody can edit.
        expected = {
            "core_diameter_nm": supplied["core_diameter_nm"],
            "shell_thickness_nm": supplied["shell_thickness_nm"],
            "peak_wavelength_nm": record["observable"]["value"],
            "half_width_nm": record["observable"]["uncertainty"]["half_width"],
            "offset_from_target_nm": record["observable"]["value"] - TARGET_NM,
            "extinction_efficiency_at_peak": sec["extinction_efficiency_at_peak"],
            "scattering_albedo_at_peak": sec["scattering_albedo_at_peak"],
            "absorbed_fraction": 1.0 - float(sec["scattering_albedo_at_peak"]),
            "extinction_cross_section_nm2": sec["extinction_cross_section_at_peak_nm2"],
            "absorption_cross_section_nm2": absorption_cross_section_nm2(record),
            "absorption_cross_section_per_nm3_of_metal":
                absorption_cross_section_nm2(record) / metal_volume_nm3(record),
            "extinction_linewidth_nm": sec["extinction_linewidth_nm"],
        }
        for key, want in expected.items():
            got = row.get(key)
            if got is None or not close(got, want, 1.0e-9 * max(1.0, abs(float(want)))):
                row_bad.append((rel, key, got, want))
        pair_in_row = row.get("material_pair", "")
        if not pair_in_row or pair_in_row not in os.path.basename(rel):
            row_bad.append((rel, "material_pair", pair_in_row, "does not name this record"))
        floor_flag = "yes" if float(supplied["shell_thickness_nm"]) >= SHELL_FLOOR_NM else "no"
        if row.get("clears_the_5nm_shell_floor") != floor_flag:
            row_bad.append((rel, "clears_the_5nm_shell_floor",
                            row.get("clears_the_5nm_shell_floor"), floor_flag))
    check("every csv cell matches the record it names", not row_bad, str(row_bad[:2]))
    csv_columns = set(table[0].keys()) if table else set()
    unchecked = csv_columns - set(expected) - {"record_path", "material_pair",
                                               "clears_the_5nm_shell_floor"}
    check("no csv column goes unrecomputed", not unchecked, str(sorted(unchecked)))

    # ------------------------------------------------------------- 6. the frontier, recomputed
    print("\n[6] the selected frontier, recomputed by non-domination")
    eligible = []
    for rel in locus:
        record = loaded[rel]
        supplied = record["request"]["supplied"]
        if float(supplied["shell_thickness_nm"]) + 1.0e-12 < SHELL_FLOOR_NM:
            continue
        sec = secondaries(record)
        eligible.append({
            "record_path": rel,
            "core_diameter_nm": float(supplied["core_diameter_nm"]),
            "absorbed_fraction": 1.0 - float(sec["scattering_albedo_at_peak"]),
            "absorption_cross_section_nm2": absorption_cross_section_nm2(record),
        })
    frontier = []
    for cand in eligible:
        dominated = any(
            other is not cand
            and other["absorbed_fraction"] >= cand["absorbed_fraction"]
            and other["absorption_cross_section_nm2"] >= cand["absorption_cross_section_nm2"]
            and (other["absorbed_fraction"] > cand["absorbed_fraction"]
                 or other["absorption_cross_section_nm2"]
                 > cand["absorption_cross_section_nm2"])
            for other in eligible)
        if not dominated:
            frontier.append(cand["record_path"])
    selected = [row["record_path"] for row in decision["selected_design"]["selected_geometries"]]
    check("the recomputed frontier equals the selected geometries",
          sorted(frontier) == sorted(selected),
          "recomputed %s against selected %s" % (sorted(frontier), sorted(selected)))
    check("every selected geometry clears the declared %.1f nm shell floor" % SHELL_FLOOR_NM,
          all(float(loaded[rel]["request"]["supplied"]["shell_thickness_nm"]) >= SHELL_FLOOR_NM
              for rel in selected))
    excluded = [row["record_path"] for row in
                decision["selected_design"]["excluded_by_the_shell_floor"]]
    check("the rows excluded by the shell floor really are below it",
          all(float(loaded[rel]["request"]["supplied"]["shell_thickness_nm"]) < SHELL_FLOOR_NM
              for rel in excluded) and bool(excluded),
          str(excluded[:3]))
    for row in decision["selected_design"]["selected_geometries"]:
        record = loaded[row["record_path"]]
        sec = secondaries(record)
        supplied = record["request"]["supplied"]
        ok = (close(row["core_diameter_nm"], supplied["core_diameter_nm"], 1e-9)
              and close(row["shell_thickness_nm"], supplied["shell_thickness_nm"], 1e-9)
              and close(row["peak_wavelength_nm"], record["observable"]["value"], 1e-9)
              and close(row["half_width_nm"],
                        record["observable"]["uncertainty"]["half_width"], 1e-12)
              and close(row["absorbed_fraction"],
                        1.0 - float(sec["scattering_albedo_at_peak"]), 1e-9)
              and close(row["absorption_cross_section_nm2"],
                        absorption_cross_section_nm2(record), 1e-6)
              and close(row["absorption_cross_section_per_nm3_of_metal"],
                        absorption_cross_section_nm2(record) / metal_volume_nm3(record),
                        1e-12))
        check("selected row %s reproduces its record" % row["record_path"].split("/")[-1], ok)

    # -------------------------------------------------- 7. the tuning ranges, recomputed
    print("\n[7] per-pair tuning ranges and the shortfall to the target")
    ranges: dict[str, dict] = {}
    for rel in [r for r in records if r.startswith("results/B_tuning_range/")]:
        record = loaded[rel]
        if record["verdict"] != "supported":
            continue
        pair = os.path.basename(rel).split("__")[0]
        edge = os.path.basename(rel).split("__")[1]
        ranges.setdefault(pair, {})[edge] = (record["observable"]["value"], rel)
    published = decision["selected_design"]["material_pair_tuning_ranges"]
    check("a tuning range is published for every pair with records",
          sorted(published) == sorted(ranges), "%s / %s" % (sorted(published), sorted(ranges)))
    range_bad = []
    for pair, edges in ranges.items():
        row = published.get(pair, {})
        if not close(row.get("blue_edge_nm"), edges["blue_edge"][0], 1e-9):
            range_bad.append((pair, "blue"))
        if not close(row.get("red_edge_nm"), edges["red_edge"][0], 1e-9):
            range_bad.append((pair, "red"))
        reaches = edges["blue_edge"][0] <= TARGET_NM <= edges["red_edge"][0]
        if bool(row.get("reaches_the_target")) != reaches:
            range_bad.append((pair, "reaches_the_target"))
        if not reaches:
            shortfall = TARGET_NM - edges["red_edge"][0]
            if not close(row.get("shortfall_to_target_nm"), shortfall, 1e-9):
                range_bad.append((pair, "shortfall"))
    check("every published range and shortfall is the number in the record",
          not range_bad, str(range_bad[:3]))
    check("exactly the two dielectric-core pairs reach the target",
          sorted(p for p, row in published.items() if row.get("reaches_the_target"))
          == ["silica_core_gold_shell", "silica_core_silver_shell"],
          str(sorted(p for p, row in published.items() if row.get("reaches_the_target"))))

    # ----------------------------------------- 8. the interval the selection actually rests on
    print("\n[8] the measured intervals in selection_margin")
    margin = decision["selection_margin"]
    numeric = [loaded[rel]["observable"]["uncertainty"]["half_width"] for rel in locus]
    check("published widest locus half_width is the widest one measured",
          close(margin["widest_locus_half_width_nm"], max(numeric), 1e-15),
          "measured %r" % max(numeric))
    sens_rows = margin["measured_geometry_sensitivity"]
    sens_bad = []
    for row in sens_rows:
        base = loaded[row["base_record_path"]]
        pert = loaded[row["perturbed_record_path"]]
        d_shell = (float(pert["request"]["supplied"]["shell_thickness_nm"])
                   - float(base["request"]["supplied"]["shell_thickness_nm"]))
        d_core = (float(pert["request"]["supplied"]["core_diameter_nm"])
                  - float(base["request"]["supplied"]["core_diameter_nm"]))
        d_peak = pert["observable"]["value"] - base["observable"]["value"]
        if not (close(row["delta_shell_thickness_nm"], d_shell, 1e-9)
                and close(row["delta_core_diameter_nm"], d_core, 1e-9)
                and close(row["delta_peak_wavelength_nm"], d_peak, 1e-6)):
            sens_bad.append(row["perturbed_record_path"])
        ratio = abs(d_peak) / base["observable"]["uncertainty"]["half_width"]
        if not close(row["in_units_of_the_base_half_width"], ratio, 1.0):
            sens_bad.append(row["perturbed_record_path"] + ":ratio")
    check("every published sensitivity is recomputed from its two records",
          not sens_bad, str(sens_bad[:3]))
    check("the geometry sensitivity dominates the numerical interval by >1000x",
          all(row["in_units_of_the_base_half_width"] > 1000.0 for row in sens_rows),
          str([row["in_units_of_the_base_half_width"] for row in sens_rows]))

    # The ranking quantity carries no engine-published interval, so the movement this study
    # measured on it is the only number standing behind the ORDER of the frontier. It is
    # recomputed here rather than restated, and it has to stay far below the gap it is
    # meant to be small against.
    gaps = sorted(row["absorbed_fraction"]
                  for row in decision["selected_design"]["selected_geometries"])
    widest_gap = gaps[-1] - gaps[0]
    rank_bad = []
    for row in margin["grid_refinement_of_the_ranking_quantity"]:
        base, fine = loaded[row["base_record_path"]], loaded[row["refined_record_path"]]
        f_base = 1.0 - float(secondaries(base)["scattering_albedo_at_peak"])
        f_fine = 1.0 - float(secondaries(fine)["scattering_albedo_at_peak"])
        moved = abs(f_fine - f_base) / f_base
        if not (close(row["absorbed_fraction_at_401_points"], f_base, 1e-12)
                and close(row["absorbed_fraction_at_801_points"], f_fine, 1e-12)
                and close(row["relative_movement_of_the_absorbed_fraction"], moved, 1e-15)):
            rank_bad.append(row["refined_record_path"])
        if moved >= 0.01 * widest_gap:
            rank_bad.append(row["refined_record_path"] + ":not small against the gap")
    check("the movement of the ranking quantity under grid doubling is recomputed",
          not rank_bad, str(rank_bad[:3]))

    # ------------------------------------------------ 9. the engine's registered references
    print("\n[9] the engine's own reference geometries")
    for rel, want in ENGINE_REFERENCES.items():
        record = loaded.get(rel)
        got = None if record is None else record["observable"]["value"]
        check("reference reproduced: %s" % rel.split("/")[-1],
              got is not None and close(got, want, 1e-9),
              "got %r, registered %r" % (got, want))

    # ----------------------------------------- 10. the secondaries are AT the published peak
    print("\n[10] the `*_at_peak` secondaries are not the grid-maximum column")
    label_bad, indistinct = [], []
    for rel in records:
        record = loaded[rel]
        peak_eval = (record.get("diagnostics") or {}).get("peak_evaluation")
        sec = secondaries(record)
        if not peak_eval or "extinction_efficiency_at_peak" not in sec:
            continue
        at_peak = peak_eval["at_the_published_peak"]["q_ext"]
        at_grid = peak_eval["at_the_grid_maximum"]["q_ext"]
        if not close(sec["extinction_efficiency_at_peak"], at_peak, 0.0):
            label_bad.append(rel)
        if at_grid is not None and close(sec["extinction_efficiency_at_peak"], at_grid, 0.0) \
                and not close(at_peak, at_grid, 0.0):
            indistinct.append(rel)
    check("extinction_efficiency_at_peak IS the at-the-published-peak column",
          not label_bad, str(label_bad[:3]))
    check("it is not the grid-maximum column", not indistinct, str(indistinct[:3]))

    print("\n%d check(s) failed" % len(fails))
    for name in fails:
        print("  FAILED: %s" % name)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
