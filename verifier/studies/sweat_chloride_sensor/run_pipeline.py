#!/usr/bin/env python3
"""Sweat-chloride readout for cystic-fibrosis triage: ISE, or a receptor ISFET?

THE DECISION
------------
The diagnostic threshold is 60 mmol/L chloride, with 30 the lower reference bound, so a
sweat-chloride device has to resolve a factor of two in concentration. Two readouts
compete: a potentiometric ion-selective electrode, which is what clinical instruments use,
and a receptor-functionalised ISFET, which is what a wearable would want.

THIS IS A SPECIFICATION STUDY, NOT A PREDICTION
------------------------------------------------
Nothing in this lane can tell you a receptor's chloride dissociation constant. The
molecular chain's declared correction carries a 100 % self-relative uncertainty, so the
occupancy it implies spans essentially the whole unit interval, and the two anchors that do
exist -- a 1977 measurement of guanidinium/acetate at 2.7 M and this lane's own computed
2.87e-10 M for the same pair -- sit ten decades apart and on opposite sides of the answer.

So the deliverable is the RECEPTOR SPECIFICATION a working ISFET would need, and a
head-to-head against the ISE computed in the same units. Both are things the lane can
actually settle.

THE RESULT THAT MAKES IT A STUDY
--------------------------------
The analyte IS the electrolyte. Raising chloride raises receptor occupancy, which helps,
and simultaneously compresses the Debye length, which screens the bound charge and hurts.
Those fight, and below a critical affinity the screening wins: **the sensor reads
backwards** -- more chloride, smaller signal.

The crossing is not a fitted artefact. Setting the two responses equal,

    Kd* = c1 c2 (S1 - S2) / (c2 S2 - c1 S1),      S(c) = exp(-d / lambda_D(c))

and receptor density, interfacial capacitance and effective charge all CANCEL. Only the
engine-computed Debye lengths and one declared length survive, so the crossing is a
property of the electrostatics rather than of the device.

Sweeping that one declared length gives the hard limit. Since occupancy can at most double
between 30 and 60 mmol/L while the screening ratio grows as exp(d/lambda), no positive Kd
gives a forward response once the charge centroid sits beyond

    d_max = ln 2 / (1/lambda_60 - 1/lambda_30)

which this study computes from its own solution-chemistry records.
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


STUDY_ID = _cfg("STUDY_ID", "sweat_chloride_sensor")

# The clinical decision points. 30 and 60 mmol/L bracket the diagnostic threshold; 10 and
# 100 are there so the Debye trend is a curve and not two points.
CONCENTRATIONS_M = _cfg("CONCENTRATIONS_M", [0.010, 0.030, 0.060, 0.100])
LOW_M, HIGH_M = 0.030, 0.060
# Charge-centroid distances swept. 0.3 nm is a receptor sitting on the oxide; 2 nm is a
# long tether.
CENTROID_NM = _cfg("CENTROID_NM", [0.3, 0.5, 0.7, 1.0, 1.5, 2.0, 2.5, 3.0])
NOMINAL_CENTROID_NM = _cfg("NOMINAL_CENTROID_NM", 1.0)
# Device anchor. Only the ISE comparison uses these -- the crossing and the ceiling do not.
RECEPTOR_DENSITY_PER_NM2 = _cfg("RECEPTOR_DENSITY_PER_NM2", 0.5)
INTERFACIAL_CAPACITANCE_F_PER_M2 = _cfg("INTERFACIAL_CAPACITANCE_F_PER_M2", 0.2)
BOUND_CHARGE_E = _cfg("BOUND_CHARGE_E", -1.0)
FARADAY = _cfg("FARADAY", 96485.33212)
GAS_CONSTANT = _cfg("GAS_CONSTANT", 8.31446261815324)
TEMPERATURE_K = _cfg("TEMPERATURE_K", 298.15)
WORKER_TIMEOUT_S = _cfg("WORKER_TIMEOUT_S", 600.0)


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(stable_bytes(value))


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def secondary(record: dict[str, Any], name: str):
    for item in record.get("secondary_observables", []):
        if item.get("name") == name:
            return item.get("value")
    return None


def reusable(engine: str, case: str, supplied: dict[str, Any]):
    for path in sorted(RECORDS.glob(f"{engine}__{case}__*.json")):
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


def execute(engine: str, case: str, supplied: dict[str, Any], *, reuse: bool):
    if reuse:
        cached = reusable(engine, case, supplied)
        if cached is not None:
            return cached[0], cached[1], True
    record = run_one(engine, supplied, timeout=WORKER_TIMEOUT_S)
    if record.get("verdict") != "supported":
        raise RuntimeError(f"{engine}/{case}: {record.get('verdict')} "
                           f"({record.get('verdict_reason')})")
    record.pop("duration_seconds", None)
    path = RECORDS / f"{engine}__{case}__{record['result_sha256']}.json"
    write_json(path, {
        "schema": "physroute.sweat_chloride_sensor.record.v1",
        "study_id": STUDY_ID, "case_id": case, "engine": engine,
        "record": record, "record_sha256": record["result_sha256"],
        "request_sha256": record["request_sha256"],
    })
    return record, path, False


def occupancy(concentration_M: float, kd_M: float) -> float:
    return concentration_M / (concentration_M + kd_M)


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

    # ------------------------------------------------------- the electrolyte -------
    solution: dict[float, dict[str, Any]] = {}
    for concentration in CONCENTRATIONS_M:
        case = f"NaCl_{int(concentration * 1000)}mM"
        supplied = {"concentration_mol_per_L": concentration}
        record, path, reused = execute("solution_chemistry", case, supplied, reuse=reuse)
        note("solution_chemistry", case, record, path, reused)
        solution[concentration] = {
            "debye_length_nm": float(record["observable"]["value"]),
            "activity_coefficient": secondary(record, "pyeql_activity_coefficient"),
            "analytic_debye_nm": 0.304 / math.sqrt(concentration),
        }

    lambda_low = solution[LOW_M]["debye_length_nm"]
    lambda_high = solution[HIGH_M]["debye_length_nm"]

    # -------------------------------------------- the ceiling, and it is parameter-free
    #
    # Occupancy can at most double from LOW to HIGH (it does, as Kd -> infinity), while the
    # screening ratio between the two grows as exp(d * (1/lambda_high - 1/lambda_low)).
    # Beyond the d where those balance, NO positive Kd gives a forward response.
    screening_exponent = 1.0 / lambda_high - 1.0 / lambda_low
    centroid_ceiling_nm = math.log(2.0) / screening_exponent

    # ------------------------------------- the crossing affinity, prefactors cancelled
    def crossing_kd_M(centroid_nm: float) -> float:
        s_low = math.exp(-centroid_nm / lambda_low)
        s_high = math.exp(-centroid_nm / lambda_high)
        denominator = HIGH_M * s_high - LOW_M * s_low
        if abs(denominator) < 1e-30:
            return math.inf
        return LOW_M * HIGH_M * (s_low - s_high) / denominator

    centroid_sweep = []
    for centroid in CENTROID_NM:
        kd_star = crossing_kd_M(centroid)
        # The Kd that maximises the differential response at this centroid, found on a fine
        # logarithmic sweep -- this is what a receptor should be designed for.
        best_kd, best_delta = None, -math.inf
        for exponent in [x / 40.0 for x in range(-200, 41)]:
            kd = 10.0 ** exponent
            delta = (occupancy(HIGH_M, kd) * math.exp(-centroid / lambda_high)
                     - occupancy(LOW_M, kd) * math.exp(-centroid / lambda_low))
            if delta > best_delta:
                best_kd, best_delta = kd, delta
        prefactor = (RECEPTOR_DENSITY_PER_NM2 * 1e18 * abs(BOUND_CHARGE_E) * 1.602176634e-19
                     / INTERFACIAL_CAPACITANCE_F_PER_M2)
        centroid_sweep.append({
            "charge_centroid_nm": centroid,
            "crossing_kd_M": kd_star if math.isfinite(kd_star) and kd_star > 0 else None,
            "crossing_kd_mM": (kd_star * 1000.0
                               if math.isfinite(kd_star) and kd_star > 0 else None),
            "optimal_kd_mM": best_kd * 1000.0,
            "max_differential_response_mV": best_delta * prefactor * 1000.0,
            "reads_forward_at_any_kd": best_delta > 0.0,
        })

    nominal = next(row for row in centroid_sweep
                   if row["charge_centroid_nm"] == NOMINAL_CENTROID_NM)

    # ---------------------------------------- the ISE arm, computed not declared -----
    #
    # A Nernstian electrode responds to ACTIVITY, not concentration, and the lane already
    # publishes the activity coefficient. Using concentration instead would overstate the
    # ISE by the ratio of the two coefficients -- small, but it is free to get right.
    slope_mV = 1000.0 * GAS_CONSTANT * TEMPERATURE_K / FARADAY
    activity_low = solution[LOW_M]["activity_coefficient"] * LOW_M
    activity_high = solution[HIGH_M]["activity_coefficient"] * HIGH_M
    ise_mV = slope_mV * math.log(activity_high / activity_low)
    ise_ideal_mV = slope_mV * math.log(HIGH_M / LOW_M)

    isfet_at_nominal_mV = nominal["max_differential_response_mV"]
    # The ISFET's response falls steeply with the charge centroid, so a single number is a
    # statement about one unjustified distance. The study's own sweep contains responses
    # from 45 mV down to under 1 mV, and the readout that wins CHANGES inside that range --
    # so what is reported is the crossover distance, not a winner.
    best_row = max(centroid_sweep, key=lambda row: row["max_differential_response_mV"])
    isfet_best_mV = best_row["max_differential_response_mV"]

    forward = [row for row in centroid_sweep if row["reads_forward_at_any_kd"]]
    crossover_nm = None
    for low, high in zip(forward, forward[1:]):
        if ((low["max_differential_response_mV"] - ise_mV)
                * (high["max_differential_response_mV"] - ise_mV) < 0.0):
            # linear interpolation in the centroid between the bracketing rows
            span = (high["max_differential_response_mV"]
                    - low["max_differential_response_mV"])
            fraction = (ise_mV - low["max_differential_response_mV"]) / span
            crossover_nm = (low["charge_centroid_nm"]
                            + fraction * (high["charge_centroid_nm"]
                                          - low["charge_centroid_nm"]))
            break
    ise_wins = ise_mV > isfet_at_nominal_mV

    # --------------------------------- what density would the ISFET need to match? ----
    required_density = (RECEPTOR_DENSITY_PER_NM2 * ise_mV / isfet_at_nominal_mV
                        if isfet_at_nominal_mV > 0 else math.inf)

    # A response-based Kd window, because the reads-forward interval is bounded below by
    # the point where the response is exactly zero -- an interval that is technically
    # correct and useless as a specification.
    def window_at(fraction: float) -> list[float]:
        peak = nominal["max_differential_response_mV"]
        inside = []
        for exponent in [x / 100.0 for x in range(-300, 401)]:
            kd = 10.0 ** exponent
            delta = (occupancy(HIGH_M, kd) * math.exp(-NOMINAL_CENTROID_NM / lambda_high)
                     - occupancy(LOW_M, kd) * math.exp(-NOMINAL_CENTROID_NM / lambda_low))
            prefactor = (RECEPTOR_DENSITY_PER_NM2 * 1e18 * abs(BOUND_CHARGE_E)
                         * 1.602176634e-19 / INTERFACIAL_CAPACITANCE_F_PER_M2)
            if delta * prefactor * 1000.0 >= fraction * peak:
                inside.append(kd * 1000.0)
        return [min(inside), max(inside)] if inside else []

    decision = {
        "schema": "physroute.sweat_chloride_sensor.decision.v1",
        "study_id": STUDY_ID,
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "selected_design": {
            "readout": ("ion-selective electrode, UNLESS the receptor's charge centroid "
                        "can be held below the crossover distance below"),
            "basis": ("larger differential response across the 30-to-60 mmol/L diagnostic "
                      "step, both computed in millivolts from this lane's own records. "
                      "The comparison is CONDITIONAL: the ISFET response falls steeply "
                      "with the charge centroid and the winner changes inside the study's "
                      "own swept range, so a single winner would be a statement about one "
                      "unjustified distance"),
            "ise_response_mV": ise_mV,
            "isfet_response_at_1nm_centroid_mV": isfet_at_nominal_mV,
            "isfet_response_at_its_best_centroid_mV": isfet_best_mV,
            "isfet_best_centroid_nm": best_row["charge_centroid_nm"],
            "crossover_centroid_nm": crossover_nm,
            "who_wins": {
                "centroid_below_the_crossover": "receptor ISFET",
                "centroid_above_the_crossover": "ion-selective electrode",
                "at_the_sibling_study_density_0p05_per_nm2": (
                    "ion-selective electrode at every centroid -- the ISFET peaks near "
                    f"{isfet_best_mV * 0.05 / RECEPTOR_DENSITY_PER_NM2:.2f} mV there, "
                    f"against the electrode's {ise_mV:.2f}"),
            },
            "margin_ratio_at_1nm": (ise_mV / isfet_at_nominal_mV
                                    if isfet_at_nominal_mV > 0 else None),
            "receptor_specification": {
                "kd_window_mM_reads_forward_at_all": [nominal["crossing_kd_mM"],
                                                      nominal["optimal_kd_mM"] * 5.0],
                "kd_window_mM_for_half_the_peak_response": window_at(0.5),
                "kd_window_mM_for_eighty_percent": window_at(0.8),
                "optimal_kd_mM": nominal["optimal_kd_mM"],
                "charge_centroid_must_be_below_nm": centroid_ceiling_nm,
                "charge_centroid_should_be_below_nm": crossover_nm,
                "receptor_density_needed_to_match_the_ise_per_nm2": required_density,
                "note": ("the reads-forward window is bounded below by the crossing, where "
                         "the response is exactly zero, so it is technically correct and "
                         "useless as a target. The response-based windows are the "
                         "specification; the ceiling is a hard bound and the crossover is "
                         "the design goal"),
            },
        },
        "selection_objective": {
            "quantity": "differential_response_across_the_diagnostic_step_mV",
            "direction": "maximise",
            "why": ("a triage device has to separate 30 from 60 mmol/L. Anything that "
                    "responds more strongly to that step is the better readout, whatever "
                    "its absolute signal"),
            "explicitly_not_the_objective": (
                "any particular receptor's affinity. This lane cannot compute one, so the "
                "study specifies the affinity a working receptor would need instead of "
                "predicting one"),
        },
        "electrolyte": {f"{int(c * 1000)}mM": body for c, body in solution.items()},
        "the_sensor_can_read_backwards": {
            "crossing_kd_at_1nm_mM": nominal["crossing_kd_mM"],
            "detail": (
                "below this affinity the Debye compression from 30 to 60 mmol/L outweighs "
                "the occupancy gain and the device responds NEGATIVELY to rising chloride. "
                "The analyte is the electrolyte, so the two effects are not independent"),
            "prefactors_cancel": (
                "setting the two responses equal gives Kd* = c1 c2 (S1-S2)/(c2 S2 - c1 S1), "
                "in which receptor density, interfacial capacitance and effective charge "
                "all cancel. The crossing depends only on the engine-computed Debye lengths "
                "and the declared centroid, so it is a property of the electrostatics and "
                "not of the device"),
        },
        "the_hard_ceiling": {
            "charge_centroid_ceiling_nm": centroid_ceiling_nm,
            "derivation": (
                "occupancy can at most double across the step, while the screening ratio "
                "grows as exp(d (1/lambda_high - 1/lambda_low)). Beyond d = ln2 / "
                "(1/lambda_high - 1/lambda_low) no positive Kd gives a forward response at "
                "all, for any receptor that exists or could exist"),
            "computed_from": {"lambda_30mM_nm": lambda_low, "lambda_60mM_nm": lambda_high},
        },
        "centroid_sweep": centroid_sweep,
        "the_ise_arm": {
            "nernst_slope_mV_per_decade": slope_mV * math.log(10.0),
            "response_on_activity_mV": ise_mV,
            "response_on_concentration_mV": ise_ideal_mV,
            "activity_coefficients": {f"{int(c * 1000)}mM": solution[c]["activity_coefficient"]
                                      for c in (LOW_M, HIGH_M)},
            "detail": (
                "a Nernstian electrode responds to activity, and the lane publishes the "
                "activity coefficient as a secondary, so this arm is computed rather than "
                "taken from a textbook. Using concentration would overstate it by "
                f"{ise_ideal_mV - ise_mV:.3f} mV"),
        },
        "risk_flags": [
            {"flag": "no_receptor_affinity_is_computable_here", "severity": "high",
             "detail": ("the molecular chain's declared correction carries a 100 % "
                        "self-relative uncertainty, so the occupancy it implies spans "
                        "essentially the unit interval. The two available anchors for "
                        "guanidinium/acetate -- a 1977 measurement at 2.7 M and this lane's "
                        "own 2.8664e-10 M -- are 9.97 decades apart and fall on opposite "
                        "sides of the crossing, 2.70 M above it and 2.87e-10 M below. That "
                        "is why this is a specification and not a prediction")},
            {"flag": "sweat_is_not_nacl", "severity": "medium",
             "detail": ("solution_chemistry takes a single binary salt. Real sweat carries "
                        "lactate at 10-30 mmol/L, plus potassium, ammonium and bicarbonate. "
                        "Lactate is at chloride-comparable concentration and would compete "
                        "for a cationic receptor; it is also elevated in exercise, which is "
                        "when a wearable would be worn")},
            {"flag": "exponential_screening", "severity": "medium",
             "detail": ("the screening factor is exp(-d/lambda_D), the linearised "
                        "Gouy-Chapman form. At 100 mmol/L the engine's own exclusion notes "
                        "that its model loses meaning above about 0.1 M, so the 30 and 60 "
                        "mmol/L decision points are inside its range and the 100 mmol/L "
                        "trend point sits on the boundary")},
            {"flag": "the_head_to_head_turns_on_the_charge_centroid", "severity": "high",
             "detail": ("the ISFET response falls as exp(-d/lambda_D) and the study's own "
                        "sweep spans 45 mV at 0.3 nm down to under 1 mV at 2.5 nm, so the "
                        "readout that wins changes inside the declared design space. The "
                        "crossover distance is reported instead of a winner. An earlier "
                        "version of this study fixed the centroid at 1 nm without "
                        "justification and reported the response there as the ISFET's "
                        "best case, which it is not -- the sweep contained a value three "
                        "times larger")},
            {"flag": "the_receptor_density_is_an_anchor", "severity": "low",
             "detail": (f"the ISFET arm is quoted at {RECEPTOR_DENSITY_PER_NM2}/nm^2. The "
                        "crossing and the ceiling do not depend on it -- only the "
                        "head-to-head does, and the study reports the density that would "
                        "be needed to match the ISE rather than asserting one")},
        ],
        "claim_boundary": (
            "Debye screening and Langmuir occupancy in a single binary electrolyte, with "
            "the electrode arm computed on activity. No receptor affinity is predicted, no "
            "transistor is simulated, no drift or noise floor is modelled, and no "
            "interferent other than the analyte's own counter-ion is present. The product "
            "is a receptor specification and a readout comparison, not a device."),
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
        "selected_design": decision["selected_design"],
        "crossing_kd_mM": decision["the_sensor_can_read_backwards"]["crossing_kd_at_1nm_mM"],
        "centroid_ceiling_nm": decision["the_hard_ceiling"]["charge_centroid_ceiling_nm"],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
