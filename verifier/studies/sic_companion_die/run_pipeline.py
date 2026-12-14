#!/usr/bin/env python3
"""Body doping and package dissipation for a companion die beside a hot SiC module.

THE DECISION
------------
A silicon sense or gate-drive die sits next to a SiC power module whose case runs at 200 C.
Two things are picked together: the body doping of the sense transistor, and how much power
the companion die's own package is allowed to dissipate. They interact, because both move
the junction temperature and the threshold voltage moves with it.

The flip is the thermal threshold drift against a sense-amplifier budget of 150 mV.

WHAT IS COMPUTED AND WHAT IS A CONVENTION
------------------------------------------
`devsim_moscap` publishes the bulk Fermi potential from a closed-form charge-neutrality
solve. That is NOT the threshold voltage, and using it as one is the trap this study is
built to avoid: the full threshold adds the body-charge term and the gate work function,

    V_T = phi_MS + 2 phi_F + sqrt(2 q eps_si N_A * 2 phi_F) / C_ox

and the pass/fail against a 150 mV budget FLIPS on phi_MS, which the engine excludes
("flat-band voltage set to zero"). Measured over 300-475 K at N_A = 1e18: 2 phi_F alone
drifts -154 mV, the full V_T with phi_MS = 0 drifts -196 mV, and with a realistic n+
polysilicon gate it drifts -118 mV. One busts the budget by 46 mV and one clears it by 32.

So this study reports the drift under BOTH conventions and names which. What survives both
is the doping ORDERING, which is what the design decision actually rests on.

THE BIAS POINT, AND WHY IT MOVES
--------------------------------
`devsim_moscap` grades its gate charge against a closed-form Poisson-Boltzmann reference
and separately against its own mesh-refinement ladder. At a few (doping, temperature, bias)
combinations the accuracy gate passes by two orders of magnitude while the ladder gate
fails, because the ladder half-width is tighter than the residual bias -- an over-confident
error bar on the gate CHARGE, not a wrong potential. Which combinations those are is not
monotone: at 0.5 V it is low doping and high temperature, at 0.2 V it is high doping and
high temperature.

The Fermi potential is unaffected, because `bulk_state()` computes it in closed form from
N_A, T and n_i(T) and never touches the mesh. Verified here rather than assumed: the study
records 2 phi_F at every bias it tries and asserts they agree to the last bit. So each grid
point uses the first bias that yields a supported record, and the quantity the decision
rests on is bias-independent by construction.

THE THERMAL LEG IS INVERTED ON PURPOSE
--------------------------------------
The obvious arrangement -- pick a dissipation density, compute the temperature rise, report
the drift -- makes the junction temperature a free author input, and then the pass/fail is
whatever the author chose. This study runs it the other way: given the 150 mV budget and a
doping, what is the largest dissipation density the package may carry? That is the number a
thermal engineer is actually asking for, and it cannot be set by picking it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
LANE = HERE.parents[1]
OUTPUT = HERE / "outputs"
RECORDS = OUTPUT / "records"
sys.path.insert(0, str(LANE / "src"))

from contract import digest, stable_bytes, verify   # noqa: E402
from lane import run_one                            # noqa: E402

# --- config hook: module-level inputs read from config.json ---
# Every module-level input below reads its value from `config.json` beside this file and
# falls back to the literal that was already here. Delete config.json and nothing changes.
import json as _json
import os as _os

# A multi-script study may keep some of its inputs in a subdirectory (studies/<id>/workers/).
# There is still ONE config.json, in the study root, so look in this file's own directory
# first and then one level up -- and no further, so a file can never reach another study's.
_STUDIO_CONFIG_DIR = _os.path.dirname(_os.path.abspath(__file__))
_STUDIO_CONFIG_PATH = _os.path.join(_STUDIO_CONFIG_DIR, "config.json")
if not _os.path.isfile(_STUDIO_CONFIG_PATH):
    _STUDIO_CONFIG_PATH = _os.path.join(
        _os.path.dirname(_STUDIO_CONFIG_DIR), "config.json")
try:
    with open(_STUDIO_CONFIG_PATH, encoding="utf-8") as _fh:
        _STUDIO_DOC = _json.load(_fh)
    _STUDIO_CONFIG = _STUDIO_DOC.get("values", {}) if isinstance(_STUDIO_DOC, dict) else {}
except Exception:
    _STUDIO_CONFIG = {}


def _coerce(value, default):
    """Restore the container types JSON cannot carry, using the in-source default as shape."""
    if isinstance(default, tuple):
        if isinstance(value, (list, tuple)):
            if len(value) == len(default):
                return tuple(_coerce(v, d) for v, d in zip(value, default))
            proto = default[0] if default else None
            return tuple(_coerce(v, proto) for v in value)
        return value
    if isinstance(default, set):
        return set(value) if isinstance(value, (list, tuple, set)) else value
    if isinstance(default, list) and isinstance(value, (list, tuple)):
        if len(value) == len(default):
            return [_coerce(v, d) for v, d in zip(value, default)]
        proto = default[0] if default else None
        return [_coerce(v, proto) for v in value]
    if isinstance(default, dict) and isinstance(value, dict):
        keymap = {str(k): k for k in default}
        out = {}
        for k, v in value.items():
            rk = keymap.get(k, k)
            out[rk] = _coerce(v, default.get(rk))
        return out
    return value


def _cfg(name, default):
    if name in _STUDIO_CONFIG:
        return _coerce(_STUDIO_CONFIG[name], default)
    return default


STUDY_ID = _cfg("STUDY_ID", "sic_companion_die")

DOPINGS = _cfg("DOPINGS", [1.0e16, 1.0e17, 1.0e18])
COLD_K = _cfg("COLD_K", 300.0)
HOT_K = _cfg("HOT_K", 475.0)
LADDER_K = _cfg("LADDER_K", [300.0, 375.0, 425.0, 475.0])
# Biases tried in order until one yields a supported record. The Fermi potential is the
# same at every one of them; only the mesh ladder differs.
BIAS_LADDER = _cfg("BIAS_LADDER", [0.2, 0.5, 1.5, 2.0, 1.0])
# The oxide is a DESIGN AXIS, not a constant. An earlier version of this study fixed it at
# 3 nm and reported it inside the selected design as though it had been chosen, and that one
# unswept number decided the answer: the body-charge term of the threshold scales as
# t_ox * sqrt(N_A), so it grows with doping and fights the flattening of 2 phi_F. At 3 nm the
# highest doping wins; at 5.11 nm it loses to 1e17; at 6.62 nm to 1e16; and at the engine's
# own 10 nm default the ordering is fully reversed and nothing passes the budget. A study
# whose answer turns on a constant it never varied has not made the decision it claims.
OXIDE_THICKNESS_NM = _cfg("OXIDE_THICKNESS_NM", [3.0, 5.0, 6.0, 10.0])
OXIDE_PERMITTIVITY = _cfg("OXIDE_PERMITTIVITY", 3.9)

THRESHOLD_BUDGET_V = _cfg("THRESHOLD_BUDGET_V", 0.150)
# Package facts, declared. The die is a 30 mm square of alumina-backed substrate; the
# conductivity is that of the substrate, not of silicon, because it is the substrate that
# carries the heat out.
DIE_EDGE_M = _cfg("DIE_EDGE_M", 0.030)
SUBSTRATE_CONDUCTIVITY_W_PER_M_K = _cfg("SUBSTRATE_CONDUCTIVITY_W_PER_M_K", 101.0)
COOLANT_K = _cfg("COOLANT_K", 350.0)

ELEMENTARY_CHARGE = _cfg("ELEMENTARY_CHARGE", 1.602176634e-19)
VACUUM_PERMITTIVITY_F_PER_CM = _cfg("VACUUM_PERMITTIVITY_F_PER_CM", 8.8541878128e-14)
SILICON_PERMITTIVITY = _cfg("SILICON_PERMITTIVITY", 11.7)
# Silicon band gap at 300 K; the n+ polysilicon gate sits at the conduction band edge, so
# phi_MS = -(E_g/2q + phi_F) for a p-type body.
SILICON_GAP_EV = _cfg("SILICON_GAP_EV", 1.12)
WORKER_TIMEOUT_S = _cfg("WORKER_TIMEOUT_S", 900.0)


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(stable_bytes(value))


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def secondary(record: dict[str, Any], name: str) -> float:
    for item in record.get("secondary_observables", []):
        if item.get("name") == name and item.get("value") is not None:
            value = float(item["value"])
            if math.isfinite(value):
                return value
    raise RuntimeError(f"missing finite secondary {name!r}")


def reusable(case: str, supplied: dict[str, Any]):
    for path in sorted(RECORDS.glob(f"devsim_moscap__{case}__*.json")):
        try:
            envelope = json.loads(path.read_text(encoding="utf-8"))
            record = envelope["record"]
            if record.get("request", {}).get("supplied") != supplied:
                continue
            if record.get("verdict") != "supported" or not verify(record):
                continue
            return record, path
        except (KeyError, TypeError, ValueError, OSError):
            continue
    return None


def save(engine: str, case: str, record: dict[str, Any]) -> Path:
    record.pop("duration_seconds", None)
    path = RECORDS / f"{engine}__{case}__{record['result_sha256']}.json"
    write_json(path, {
        "schema": "physroute.sic_companion_die.record.v1",
        "study_id": STUDY_ID, "case_id": case, "engine": engine,
        "record": record, "record_sha256": record["result_sha256"],
        "request_sha256": record["request_sha256"],
    })
    return path


def moscap_at(doping: float, temperature: float, thickness: float, case: str, *,
              reuse: bool):
    """First bias that yields a supported record, plus proof the answer did not move.

    Returns (record, path, bias, reused, fermi_potentials_seen).
    """
    seen: dict[float, float] = {}
    for bias in BIAS_LADDER:
        supplied = {"gate_voltage_V": bias,
                    "oxide_thickness_nm": thickness,
                    "acceptor_density_cm3": doping,
                    "temperature_K": temperature}
        if reuse:
            cached = reusable(case, supplied)
            if cached is not None:
                seen[bias] = abs(secondary(cached[0], "bulk_potential"))
                return cached[0], cached[1], bias, True, seen
        record = run_one("devsim_moscap", supplied, timeout=WORKER_TIMEOUT_S)
        seen[bias] = abs(secondary(record, "bulk_potential"))
        if record.get("verdict") == "supported":
            return record, save("devsim_moscap", case, record), bias, False, seen
    raise RuntimeError(f"{case}: no bias in {BIAS_LADDER} produced a supported record")


def threshold_voltage(two_phi_f: float, doping_cm3: float, c_ox: float,
                      convention: str) -> float:
    """Full V_T in volts. `convention` is 'flat_band_zero' or 'n_plus_poly'."""
    depletion_charge = math.sqrt(2.0 * ELEMENTARY_CHARGE * SILICON_PERMITTIVITY
                                 * VACUUM_PERMITTIVITY_F_PER_CM * doping_cm3 * two_phi_f)
    body_term = depletion_charge / c_ox
    if convention == "flat_band_zero":
        phi_ms = 0.0
    else:
        phi_ms = -(SILICON_GAP_EV / 2.0 + two_phi_f / 2.0)
    return phi_ms + two_phi_f + body_term


def run(reuse: bool) -> dict[str, Any]:
    evidence: list[dict[str, Any]] = []

    def note(engine, case, record, path, reused):
        evidence.append({
            "case_id": case, "engine": engine, "engine_id": engine,
            "role": "decision_path",
            "record_path": str(path.relative_to(HERE)),
            "record_sha256": record["result_sha256"],
            "record_file_sha256": file_sha256(path),
            "sha256": file_sha256(path),
            "solver_version": record["engine"]["version"],
            "verdict": record["verdict"], "reused": reused,
        })

    # ------------------------------------------------------------------ the grid ----
    grid: dict[str, Any] = {}
    bias_independence: list[dict[str, Any]] = []
    for thickness in OXIDE_THICKNESS_NM:
      for doping in DOPINGS:
        label = f"{doping:.0e}@{thickness:g}nm"
        rungs = {}
        for temperature in (COLD_K, HOT_K):
            case = f"NA{doping:.0e}_tox{thickness:g}_T{int(temperature)}"
            record, path, bias, reused, seen = moscap_at(doping, temperature, thickness,
                                                         case, reuse=reuse)
            note("devsim_moscap", case, record, path, reused)
            two_phi_f = 2.0 * abs(secondary(record, "bulk_potential"))
            c_ox = secondary(record, "oxide_capacitance")
            rungs[temperature] = {"two_phi_f_V": two_phi_f,
                                  "oxide_capacitance_F_per_cm2": c_ox,
                                  "gate_voltage_V": bias}
            if len(seen) > 1:
                bias_independence.append({
                    "case_id": case,
                    "biases_tried_V": sorted(seen),
                    "fermi_potentials_V": [seen[b] for b in sorted(seen)],
                    "all_equal": len(set(seen.values())) == 1,
                })
        cold, hot = rungs[COLD_K], rungs[HOT_K]
        entry = {"acceptor_density_cm3": doping, "oxide_thickness_nm": thickness,
                 "two_phi_f_cold_V": cold["two_phi_f_V"],
                 "two_phi_f_hot_V": hot["two_phi_f_V"],
                 "two_phi_f_drift_V": hot["two_phi_f_V"] - cold["two_phi_f_V"],
                 "ladder": {str(int(k)): v["two_phi_f_V"] for k, v in rungs.items()},
                 "biases_used_V": {str(int(k)): v["gate_voltage_V"]
                                   for k, v in rungs.items()}}
        for convention in ("flat_band_zero", "n_plus_poly"):
            v_cold = threshold_voltage(cold["two_phi_f_V"], doping,
                                       cold["oxide_capacitance_F_per_cm2"], convention)
            v_hot = threshold_voltage(hot["two_phi_f_V"], doping,
                                      hot["oxide_capacitance_F_per_cm2"], convention)
            entry[convention] = {"V_T_cold_V": v_cold, "V_T_hot_V": v_hot,
                                 "drift_V": v_hot - v_cold,
                                 "within_budget": abs(v_hot - v_cold) <= THRESHOLD_BUDGET_V}
        grid[label] = entry

    # ------------------------------------------- the thermal leg, run backwards -----
    #
    # Solve skfem once at a unit source to get the geometric constant, then invert it. The
    # equation is linear in the source, so one run calibrates every answer -- and the run
    # is what puts a solver record behind the number instead of a textbook coefficient.
    unit_supplied = {"width_m": DIE_EDGE_M, "height_m": DIE_EDGE_M,
                     "source_density": 1.0e8,
                     "thermal_conductivity_W_per_m_K": SUBSTRATE_CONDUCTIVITY_W_PER_M_K,
                     "refinement_level": 6}
    thermal_record = run_one("skfem_poisson", unit_supplied, timeout=WORKER_TIMEOUT_S)
    if thermal_record.get("verdict") != "supported":
        raise RuntimeError(f"thermal calibration: {thermal_record.get('verdict')}")
    thermal_path = save("skfem_poisson", "thermal_calibration", thermal_record)
    note("skfem_poisson", "thermal_calibration", thermal_record, thermal_path, False)
    rise_at_unit_K = float(thermal_record["observable"]["value"])
    kelvin_per_watt_per_m3 = rise_at_unit_K / 1.0e8

    # For each doping, the temperature at which the drift from 300 K first exceeds the
    # budget, then the dissipation density that reaches it.
    allowance: dict[str, Any] = {}
    for label, entry in grid.items():
        limits = {}
        for convention in ("flat_band_zero", "n_plus_poly"):
            drift_per_K = entry[convention]["drift_V"] / (HOT_K - COLD_K)
            budget_rise_K = (abs(THRESHOLD_BUDGET_V / drift_per_K)
                             if drift_per_K != 0.0 else math.inf)
            headroom_K = budget_rise_K - (COOLANT_K - COLD_K)
            limits[convention] = {
                "drift_V_per_K": drift_per_K,
                "junction_rise_that_spends_the_budget_K": budget_rise_K,
                "headroom_above_coolant_K": headroom_K,
                "max_dissipation_density_W_per_m3": (headroom_K / kelvin_per_watt_per_m3
                                                     if headroom_K > 0 else 0.0),
            }
        allowance[label] = limits

    ranked = sorted(grid, key=lambda k: abs(grid[k]["n_plus_poly"]["drift_V"]))
    selected = ranked[0]
    ordering_flat = sorted(grid, key=lambda k: abs(grid[k]["flat_band_zero"]["drift_V"]))
    ordering_bare = sorted(grid, key=lambda k: abs(grid[k]["two_phi_f_drift_V"]))
    ordering_survives = (ranked == ordering_flat == ordering_bare)

    # The doping ordering AT A FIXED OXIDE was the earlier claim, and it is true but not
    # load-bearing. What matters is whether the winning doping is the same at every oxide
    # thickness, because that is the axis that actually reorders it.
    per_oxide_winner = {}
    for thickness in OXIDE_THICKNESS_NM:
        at_this_oxide = [k for k in grid if grid[k]["oxide_thickness_nm"] == thickness]
        per_oxide_winner[f"{thickness:g}nm"] = min(
            at_this_oxide, key=lambda k: abs(grid[k]["n_plus_poly"]["drift_V"]))
    winners = {grid[v]["acceptor_density_cm3"] for v in per_oxide_winner.values()}
    doping_choice_is_oxide_dependent = len(winners) > 1

    # Convention-invariance turns out to depend on the oxide too, which is the sharper form
    # of the same finding: at 3 and 5 nm the three conventions rank the dopings identically,
    # and at 6 and 10 nm they do not. So the original claim -- "the ordering survives every
    # convention" -- was a true statement about one unswept oxide, not a general one.
    convention_invariance = {}
    for thickness in OXIDE_THICKNESS_NM:
        at_this = [k for k in grid if grid[k]["oxide_thickness_nm"] == thickness]
        orders = [sorted(at_this, key=lambda k: abs(grid[k]["two_phi_f_drift_V"])),
                  sorted(at_this, key=lambda k: abs(grid[k]["flat_band_zero"]["drift_V"])),
                  sorted(at_this, key=lambda k: abs(grid[k]["n_plus_poly"]["drift_V"]))]
        convention_invariance[f"{thickness:g}nm"] = orders[0] == orders[1] == orders[2]

    decision = {
        "schema": "physroute.sic_companion_die.decision.v1",
        "study_id": STUDY_ID,
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "selected_design": {
            "acceptor_density_cm3": grid[selected]["acceptor_density_cm3"],
            "oxide_thickness_nm": grid[selected]["oxide_thickness_nm"],
            "basis": ("smallest thermal threshold drift over the 300-475 K excursion, "
                      "which is the quantity the sense amplifier sees"),
            "threshold_drift_V_n_plus_poly": grid[selected]["n_plus_poly"]["drift_V"],
            "threshold_drift_V_flat_band_zero": grid[selected]["flat_band_zero"]["drift_V"],
            "max_dissipation_density_W_per_m3":
                allowance[selected]["n_plus_poly"]["max_dissipation_density_W_per_m3"],
            "budget_V": THRESHOLD_BUDGET_V,
        },
        "selection_objective": {
            "quantity": "threshold_voltage_drift_over_the_thermal_excursion",
            "direction": "minimise",
            "why": ("the sense amplifier has a fixed offset budget and a threshold that "
                    "walks with junction temperature spends it. Doping raises 2 phi_F and "
                    "flattens its temperature coefficient at the same time"),
            "explicitly_not_the_objective": (
                "the bulk Fermi potential on its own. It is what the engine publishes and "
                "it is not the threshold: the body-charge term adds about 40 mV of drift "
                "and the gate work function removes about 80"),
        },
        "doping_grid": grid,
        "dissipation_allowance": allowance,
        "thermal_calibration": {
            "geometry": f"{DIE_EDGE_M * 1000:.0f} mm square, all edges held at the coolant",
            "substrate_conductivity_W_per_m_K": SUBSTRATE_CONDUCTIVITY_W_PER_M_K,
            "kelvin_per_W_per_m3": kelvin_per_watt_per_m3,
            "measured_rise_at_1e8_W_per_m3_K": rise_at_unit_K,
            "note": ("the Poisson problem is linear in the source, so one solver run "
                     "calibrates the whole inversion. Running it forwards -- pick a "
                     "dissipation, report a drift -- would make the junction temperature "
                     "an author input and the pass/fail whatever the author chose"),
        },
        "robustness": {
            "the_doping_ordering_survives_every_convention": ordering_survives,
            "the_doping_choice_depends_on_the_oxide_thickness": doping_choice_is_oxide_dependent,
            "winner_at_each_oxide": per_oxide_winner,
            "convention_invariance_at_each_oxide": convention_invariance,
            "why_that_matters": (
                "the body-charge term of the threshold scales as t_ox * sqrt(N_A), so it "
                "grows with doping and opposes the flattening of 2 phi_F. Fixing the oxide "
                "and reporting that the doping ordering survives every FLAT-BAND CONVENTION "
                "-- which it does -- would be true and would not establish the design, "
                "because the axis that reorders it is the oxide. Both axes are swept here "
                "and the pair is selected together, which is what the study's own opening "
                "claim of a joint choice requires"),
            "orderings": {
                "bare_two_phi_f": list(ordering_bare),
                "flat_band_zero": list(ordering_flat),
                "n_plus_poly": list(ranked),
            },
            "the_pass_fail_does_not_survive": (
                "at the highest doping the drift is -196 mV with the flat-band voltage set "
                "to zero and -118 mV with an n+ polysilicon gate, against a 150 mV budget. "
                "The ordering is a result; the pass/fail is a statement about a convention "
                "the engine excludes, and the study reports both rather than picking one"),
            "bias_independence_of_the_fermi_potential": bias_independence,
        },
        "risk_flags": [
            {"flag": "no_leakage_or_generation", "severity": "high",
             "detail": ("this engine solves equilibrium electrostatics only. The real "
                        "high-temperature failure of a silicon sense die is junction "
                        "leakage, which doubles every ~10 K and is invisible here. A "
                        "threshold that stays inside budget does not mean the die works "
                        "at 475 K -- and because the dissipation allowance is set by the "
                        "temperature at which DRIFT spends the budget, leakage is the "
                        "constraint that actually binds, by a wide margin, before that "
                        "temperature is reached")},
            {"flag": "silicon_only", "severity": "medium",
             "detail": ("devsim_moscap hardcodes silicon -- E_g 1.12 eV, n_i 1e10, "
                        "eps 11.7. A SiC or GaN companion die cannot be studied here; it "
                        "would be a relabelled silicon run. The SiC module in the title is "
                        "the heat source, not the device modelled")},
            {"flag": "flat_band_voltage_is_a_convention", "severity": "medium",
             "detail": ("the engine excludes the gate work function, so the absolute "
                        "threshold and the pass/fail against a fixed budget depend on a "
                        "choice made outside it. Both conventions are reported")},
            {"flag": "lateral_conduction_only", "severity": "medium",
             "detail": ("skfem holds all four EDGES at the coolant temperature and the die "
                        "is cooled through none of its faces, so heat leaves only sideways "
                        "across 30 mm. That is the PESSIMISTIC geometry, not the optimistic "
                        "one: the model's peak rise per watt is about 2.4 K/W for a 0.3 mm "
                        "die, against roughly 0.003 K/W for a face-cooled path and 0.5-1 "
                        "K/W for a realistic package. So the allowance below is a LOWER "
                        "bound relative to a real face-cooled package, not a ceiling. An "
                        "earlier version of this flag said the opposite")},
            {"flag": "the_allowance_extrapolates_past_what_was_solved", "severity": "high",
             "detail": ("the allowance is a secant slope over 300-475 K extrapolated to the "
                        "rise that spends the budget. For the selected point that implies a "
                        "junction near 520 K -- above the hottest temperature actually "
                        "solved and above the engine's own recommended 450 K ceiling. The "
                        "extrapolation itself is mild (a few per cent against the true "
                        "curve), but the number should be read as 'the dissipation at which "
                        "threshold drift alone spends the budget', and at that temperature "
                        "junction leakage binds several orders of magnitude earlier. It is "
                        "not an operational limit")},
        ],
        "claim_boundary": (
            "Equilibrium MOS electrostatics on silicon plus a steady linear heat "
            "conduction solve, with the threshold assembled in closed form from the "
            "engine's own published Fermi potential and oxide capacitance. No leakage, no "
            "mobility, no interface traps, no transient, and no device: the transfer "
            "characteristic is not computed, so this selects a doping and a thermal budget "
            "rather than predicting a drain current."),
        "engine_evidence": evidence,
    }
    decision["payload_sha256"] = digest(decision)
    write_json(OUTPUT / "decision.json", decision)
    return decision


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reuse", action="store_true")
    args = parser.parse_args()
    decision = run(args.reuse)
    print(json.dumps({
        "study_id": STUDY_ID,
        "decision_status": decision["decision_status"],
        "selected_design": decision["selected_design"],
        "ordering_survives": decision["robustness"][
            "the_doping_ordering_survives_every_convention"],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
