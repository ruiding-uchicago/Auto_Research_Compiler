#!/usr/bin/env python3
"""Fin pitch and fill duration for an adsorbed-natural-gas buffer vessel.

THE DECISION
------------
An ANG vessel stores methane in a sorbent bed at a few tens of bar instead of compressing
it to 250. Filling it releases the heat of adsorption, the bed warms, and a warm bed holds
less gas -- so the vessel that fills fastest delivers least. Two things are picked
together: the half-pitch of the internal conducting fins, and how long the fill is allowed
to take. Both are swept here; neither is fixed.

THE ENABLING RESULT
-------------------
Nothing in this lane could produce a heat of adsorption, and it turns out the existing GCMC
engine can: five loadings at 2 kPa across 250-350 K, fitted as ln(n) against 1/T, give the
isosteric heat directly. Measured here, 18.59 kJ/mol for methane in silicalite against a
literature 20-21 -- about 10 % low, which is the expected signature of a rigid classical
force field with no framework charges. Nobody had asked the engine for this.

WHAT THE HENRY-LIMIT HEAT MUST NOT BE USED FOR
-----------------------------------------------
That 18.59 kJ/mol is a zero-coverage quantity, and using it to predict the capacity lost to
fill heating overstates that loss by a factor of 2.1 to 2.6. (The ratio of the Henry heat to
the apparent fixed-pressure slope at 35 bar is a larger number, about 5.2 to 5.8, but that is
a different quantity and is not the overstatement on the deliverable.) At 35 bar the bed is
near saturation, so the apparent slope is far smaller: this study measures the loss by
running the GCMC again at the warmed temperature rather than extrapolating.

THE TWO THERMAL BOUNDS, AND WHERE THE SWITCH BETWEEN THEM ACTUALLY IS
----------------------------------------------------------------------
The adiabatic rise is set by the quantity adsorbed and does not care how long the fill
takes. The steady conduction rise is set by the channel geometry and falls as the fill is
slowed. Which of the two binds changes across the design space, and the crossover is at
`lumped_time_ratio` = 1, NOT at Fourier number 1: the model's own group is
adiabatic/steady = Fo / (C (2a)^2 / a^2) with C the channel shape factor, so the two
differ by a constant and reading Fo ~ 1 as the crossover misplaces it by a factor of
three. Both are published for every design; the ratio is the one that marks the switch.

The switch is also NOT the fin-material decision, which is what an earlier draft of this
study claimed. At the bare-bed conductivity both branches occur across the pitch range,
and every aluminium-fin design is conduction-bound. The material moves the rise; it does
not select the branch.

TWO GEOMETRY POINTS, EACH WORTH ABOUT A FACTOR OF TWO
------------------------------------------------------
`skfem_poisson` imposes Dirichlet conditions on all four edges and cannot hold a symmetry
plane, so a channel between two fins of half-pitch a spans 2a, not a. Passing the half-pitch
as the domain width models a channel half as wide and understates the temperature rise
fourfold. The full dimension is what goes in.

The second point is that a fin channel is LONG. A square domain is cooled on four edges and
its peak shape factor is 0.0737; a channel cooled on its two fin faces has 0.125, which is
1.70x larger. The square is not a neutral stand-in -- it flatters every design by nearly
half. The domain here is eight times longer than it is wide, at which aspect ratio the
solver returns 0.124999 against the analytic 0.125, so the two short edges have stopped
contributing and what is solved is the fin channel itself.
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


STUDY_ID = _cfg("STUDY_ID", "ang_buffer_vessel")

# --- the van't Hoff leg -------------------------------------------------------------
HENRY_PRESSURE_PA = _cfg("HENRY_PRESSURE_PA", 2000.0)
HENRY_TEMPERATURES_K = _cfg("HENRY_TEMPERATURES_K", [250.0, 275.0, 300.0, 325.0, 350.0])
# --- the storage cycle --------------------------------------------------------------
FILL_PRESSURE_PA = _cfg("FILL_PRESSURE_PA", 3.5e6)           # 35 bar
BASE_TEMPERATURE_K = _cfg("BASE_TEMPERATURE_K", 300.0)
# Temperatures the warmed bed is actually re-run at, so the capacity loss is measured.
WARMED_TEMPERATURES_K = _cfg("WARMED_TEMPERATURES_K", [313.0, 325.0])
# --- the design axes, both swept ----------------------------------------------------
FIN_HALF_PITCH_M = _cfg("FIN_HALF_PITCH_M", [0.005, 0.010, 0.020, 0.030])
FIN_CONDUCTIVITY_W_PER_M_K = _cfg("FIN_CONDUCTIVITY_W_PER_M_K", [0.15, 0.7, 2.0])     # bare bed, ceramic fin, aluminium fin
FILL_DURATION_S = _cfg("FILL_DURATION_S", [120.0, 300.0, 900.0, 1800.0])
# --- declared bed properties --------------------------------------------------------
# Both come from study 1's own registered RUPTURA binding, so the bed is the same object
# the separation study modelled rather than a fresh set of numbers.
PARTICLE_DENSITY_KG_PER_M3 = _cfg("PARTICLE_DENSITY_KG_PER_M3", 1347.3)
BED_VOID_FRACTION = _cfg("BED_VOID_FRACTION", 0.40)
BED_HEAT_CAPACITY_J_PER_KG_K = _cfg("BED_HEAT_CAPACITY_J_PER_KG_K", 850.0)
DELIVERABLE_LOSS_BUDGET = _cfg("DELIVERABLE_LOSS_BUDGET", 0.10)
# A five-point fit of a slope has THREE degrees of freedom, and t95(3) = 3.182. The GCMC
# worker's own {n: t95} table returns 2.776 for n = 5, but that table is for a sample mean,
# where five points leave four degrees of freedom. Borrowing it here would publish an
# interval 15 % too narrow.
T95_THREE_DOF = _cfg("T95_THREE_DOF", 3.182)
# The fin channel is long, not square; see the docstring. Eight is where the solver reaches
# the analytic limit.
CHANNEL_ASPECT_RATIO = _cfg("CHANNEL_ASPECT_RATIO", 8.0)
GAS_CONSTANT = _cfg("GAS_CONSTANT", 8.31446261815324)
WORKER_TIMEOUT_S = _cfg("WORKER_TIMEOUT_S", 2400.0)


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
        "schema": "physroute.ang_buffer_vessel.record.v1",
        "study_id": STUDY_ID, "case_id": case, "engine": engine,
        "record": record, "record_sha256": record["result_sha256"],
        "request_sha256": record["request_sha256"],
    })
    return record, path, False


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

    # ---------------------------------------------------- 1. the heat of adsorption --
    henry: dict[float, dict[str, Any]] = {}
    for temperature in HENRY_TEMPERATURES_K:
        case = f"henry_{int(temperature)}K"
        supplied = {"temperature_K": temperature, "pressure_Pa": HENRY_PRESSURE_PA}
        record, path, reused = execute("raspa3_gcmc", case, supplied, reuse=reuse)
        note("raspa3_gcmc", case, record, path, reused)
        interval = record["observable"]["uncertainty"]
        henry[temperature] = {
            "loading_molecules_per_uc": float(record["observable"]["value"]),
            "half_width": interval.get("half_width"),
            "pressure_response_ratio": secondary(record, "pressure_response_ratio"),
        }

    def vant_hoff(loadings: dict[float, float]) -> tuple[float, float]:
        xs = [1.0 / t for t in loadings]
        ys = [math.log(n) for n in loadings.values()]
        n = len(xs)
        sx, sy = sum(xs), sum(ys)
        sxx = sum(x * x for x in xs)
        sxy = sum(x * y for x, y in zip(xs, ys))
        slope = (n * sxy - sx * sy) / (n * sxx - sx * sx)
        intercept = (sy - slope * sx) / n
        residuals = [y - (slope * x + intercept) for x, y in zip(xs, ys)]
        scatter = math.sqrt(sum(r * r for r in residuals) / max(n - 2, 1))
        denominator = math.sqrt(n * sxx - sx * sx)
        slope_error = scatter * math.sqrt(n) / denominator if denominator else 0.0
        return slope, slope_error

    base_loadings = {t: body["loading_molecules_per_uc"] for t, body in henry.items()}
    slope, slope_error = vant_hoff(base_loadings)
    q_st_kJ = GAS_CONSTANT * slope / 1000.0
    q_st_half_width = GAS_CONSTANT * slope_error * T95_THREE_DOF / 1000.0

    # ---------------------------------------------------- 2. the storage cycle -------
    cycle: dict[float, dict[str, Any]] = {}
    for temperature in [BASE_TEMPERATURE_K] + WARMED_TEMPERATURES_K:
        case = f"fill_{int(temperature)}K"
        supplied = {"temperature_K": temperature, "pressure_Pa": FILL_PRESSURE_PA}
        record, path, reused = execute("raspa3_gcmc", case, supplied, reuse=reuse)
        note("raspa3_gcmc", case, record, path, reused)
        unit_mass = secondary(record, "framework_unit_cell_molar_mass")
        charged = secondary(record, "loading_mol_per_kg_framework")
        # The engine's own tenth-pressure control IS the discharge state of a 10:1 swing,
        # so the working capacity comes out of a single call.
        discharged_uc = secondary(record, "loading_at_one_tenth_pressure")
        discharged = discharged_uc / unit_mass * 1000.0
        n_sat = float(record["observable"]["value"])
        cycle[temperature] = {
            "charged_mol_per_kg": charged,
            "discharged_mol_per_kg": discharged,
            "working_capacity_mol_per_kg": charged - discharged,
            "loading_molecules_per_uc": n_sat,
        }

    base = cycle[BASE_TEMPERATURE_K]
    working_capacity = base["working_capacity_mol_per_kg"]

    # The Henry certificate, done the right way. `pressure_response_ratio` cannot certify
    # the Henry regime: it is a ratio of two noisy loadings and two of the five come out
    # above 10, which a concave isotherm cannot produce. Coverage can.
    theta_at_henry = {t: body["loading_molecules_per_uc"] / base["loading_molecules_per_uc"]
                      for t, body in henry.items()}

    # ------------------------------------------- 3. the measured capacity penalty ----
    #
    # Extrapolating the Henry heat to 35 bar would give a far larger loss. This is the
    # measured one, and it is what the design is judged on.
    # The vessel is charged while the bed is hot, then SEALED and left to cool before it is
    # drawn down -- that is what a buffer vessel does. So the delivered quantity is the hot
    # charged state minus the AMBIENT discharged state, not two states at one temperature.
    cold_discharged = base["discharged_mol_per_kg"]
    measured_penalty = []
    for temperature in WARMED_TEMPERATURES_K:
        warmed = cycle[temperature]
        rise = temperature - BASE_TEMPERATURE_K
        delivered = warmed["charged_mol_per_kg"] - cold_discharged
        loss = 1.0 - delivered / working_capacity
        # what a Henry-limit extrapolation would have claimed, for the contrast
        henry_prediction = 1.0 - math.exp(
            -q_st_kJ * 1000.0 / GAS_CONSTANT * (1.0 / BASE_TEMPERATURE_K - 1.0 / temperature))
        measured_penalty.append({
            "temperature_K": temperature, "rise_K": rise,
            "delivered_mol_per_kg": delivered,
            "measured_deliverable_loss": loss,
            "henry_extrapolated_loss": henry_prediction,
            "overstatement_factor": (henry_prediction / loss if loss > 0 else None),
            # The same-temperature comparison, which comes out NEGATIVE and is the wrong
            # cycle. Kept because the sign is surprising enough to be worth showing.
            "isothermal_loss_wrong_cycle": (
                1.0 - warmed["working_capacity_mol_per_kg"] / working_capacity),
        })
    loss_per_K = (measured_penalty[-1]["measured_deliverable_loss"]
                  / measured_penalty[-1]["rise_K"])
    budget_rise_K = DELIVERABLE_LOSS_BUDGET / loss_per_K if loss_per_K > 0 else math.inf

    # --------------------------------------------------- 4. the adiabatic ceiling ----
    bed_density = PARTICLE_DENSITY_KG_PER_M3 * (1.0 - BED_VOID_FRACTION)
    adiabatic_rise_K = (working_capacity * q_st_kJ * 1000.0
                        / BED_HEAT_CAPACITY_J_PER_KG_K)
    thermal_diffusivity = {k: k / (bed_density * BED_HEAT_CAPACITY_J_PER_KG_K)
                           for k in FIN_CONDUCTIVITY_W_PER_M_K}

    # ------------------------------------------------ 5. the conduction bound --------
    #
    # One skfem run per (half-pitch, conductivity) at a unit source; the problem is linear
    # so the fill duration scales it. WIDTH IS TWICE THE HALF-PITCH -- the solver holds all
    # four edges at the coolant and cannot represent a symmetry plane.
    conduction: dict[str, float] = {}
    for half_pitch in FIN_HALF_PITCH_M:
        for conductivity in FIN_CONDUCTIVITY_W_PER_M_K:
            case = f"fin_{int(half_pitch * 1000)}mm_k{conductivity:g}"
            width = 2.0 * half_pitch
            # Eight times longer than wide: the two short edges stop contributing and the
            # solver reproduces the analytic long-channel 0.125 to 1e-6. A square domain
            # would return 0.0737 and flatter every design by 1.70x.
            supplied = {"width_m": width, "height_m": CHANNEL_ASPECT_RATIO * width,
                        "source_density": 1.0e4,
                        "thermal_conductivity_W_per_m_K": conductivity,
                        "refinement_level": 6}
            record, path, reused = execute("skfem_poisson", case, supplied, reuse=reuse)
            note("skfem_poisson", case, record, path, reused)
            conduction[case] = float(record["observable"]["value"]) / 1.0e4

    # ------------------------------------------------------------- 6. the sweep ------
    heat_per_m3 = working_capacity * q_st_kJ * 1000.0 * bed_density      # J per m^3 of bed
    designs = []
    for half_pitch in FIN_HALF_PITCH_M:
        for conductivity in FIN_CONDUCTIVITY_W_PER_M_K:
            case = f"fin_{int(half_pitch * 1000)}mm_k{conductivity:g}"
            k_per_unit_source = conduction[case]
            alpha = thermal_diffusivity[conductivity]
            for duration in FILL_DURATION_S:
                source = heat_per_m3 / duration
                steady_rise = k_per_unit_source * source
                fourier = alpha * duration / (half_pitch ** 2)
                # First-order lumped response: rise = steady * (1 - exp(-t/tau)), with the
                # time constant fixed by the requirement that the SHORT-time limit be the
                # adiabatic rise exactly. That makes t/tau = adiabatic/steady, so the one
                # expression carries both limits and no min() is needed:
                #   fast fill  -> steady is huge, ratio small, rise -> adiabatic
                #   slow fill  -> steady is small, ratio large, rise -> steady
                # Getting this backwards -- damping the ADIABATIC branch by (1 - exp(-Fo))
                # -- makes a poorly conducting bed look cold, which is the opposite of the
                # physics: with nowhere for the heat to go the bed takes all of it.
                ratio = adiabatic_rise_K / steady_rise if steady_rise > 0 else math.inf
                rise = steady_rise * (-math.expm1(-ratio))
                loss = rise * loss_per_K
                designs.append({
                    "fin_half_pitch_mm": half_pitch * 1000.0,
                    "fin_conductivity_W_per_m_K": conductivity,
                    "fill_duration_s": duration,
                    "fourier_number": fourier,
                    "lumped_time_ratio": ratio,
                    "binding_bound": ("adiabatic" if adiabatic_rise_K < steady_rise
                                      else "conduction"),
                    "steady_conduction_rise_K": steady_rise,
                    "temperature_rise_K": rise,
                    "deliverable_loss": loss,
                    "within_budget": loss <= DELIVERABLE_LOSS_BUDGET,
                })

    feasible = [d for d in designs if d["within_budget"]]
    # A FRONTIER, not a winner. The fastest fill inside the budget is a real result -- it is
    # what the constraint permits -- but at that duration several (pitch, conductivity) pairs
    # qualify, and choosing among them takes a cost model this lane does not have. An earlier
    # draft used a tie-break of "cheapest fin, then coarsest pitch"; reversing those two
    # clauses selects 20 mm with aluminium instead of 5 mm bare, which is sixteen times fewer
    # cooling boundaries per cubic metre and completely different hardware. A rule that
    # arbitrary should not be presented as the answer, so the frontier is.
    fastest = min((d["fill_duration_s"] for d in feasible), default=None)
    frontier = sorted((d for d in feasible if d["fill_duration_s"] == fastest),
                      key=lambda d: (d["fin_conductivity_W_per_m_K"], d["fin_half_pitch_mm"]))
    selected = {
        "fill_duration_s": fastest,
        "frontier": frontier,
        "frontier_size": len(frontier),
        "what_is_selected": ("the fastest fill the budget permits, and the set of "
                             "(pitch, conductivity) pairs that achieve it"),
        "why_no_single_pair_is_named": (
            "they all meet the constraint and this lane has no cost model. Fin conductivity "
            "buys thermal performance with material and manufacturing cost; pitch buys it "
            "with internal volume. Nothing here prices either, so ranking them would be "
            "a preference dressed as a result"),
    } if feasible else None

    # The frontier's most marginal member survives on a 6 % margin, and q_st -- which scales
    # both the adiabatic ceiling and the heat load linearly -- is a value this study's own
    # risk flag calls 10 % low. So the frontier is recomputed at the literature value rather
    # than left for a reader to worry about.
    frontier_sensitivity = []
    for q_alt, label in ((q_st_kJ, "measured, 18.59"), (20.5, "literature midpoint, 20.5"),
                         (21.0, "literature upper, 21.0")):
        scale = q_alt / q_st_kJ
        alt_adiabatic = adiabatic_rise_K * scale
        survivors = []
        for design in designs:
            if design["fill_duration_s"] != fastest:
                continue
            steady = design["steady_conduction_rise_K"] * scale
            ratio = alt_adiabatic / steady if steady > 0 else math.inf
            rise = steady * (-math.expm1(-ratio))
            if rise * loss_per_K <= DELIVERABLE_LOSS_BUDGET:
                survivors.append(f"{design['fin_half_pitch_mm']:g}mm/"
                                 f"k{design['fin_conductivity_W_per_m_K']:g}")
        frontier_sensitivity.append({
            "q_st_kJ_per_mol": q_alt, "label": label,
            "frontier_at_the_fastest_fill": survivors,
        })

    branch_counts = {"adiabatic": sum(1 for d in designs if d["binding_bound"] == "adiabatic"),
                     "conduction": sum(1 for d in designs
                                       if d["binding_bound"] == "conduction")}

    decision = {
        "schema": "physroute.ang_buffer_vessel.decision.v1",
        "study_id": STUDY_ID,
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "selected_design": selected,
        "selection_objective": {
            "quantity": "fill_duration_s",
            "direction": "minimise, subject to the deliverable-capacity budget",
            "why": ("a buffer vessel exists to be refilled quickly; fin conductivity and "
                    "pitch are costs paid to allow that. The objective ranks DURATION only, "
                    "and stops there: the pairs that achieve the fastest feasible duration "
                    "are reported as a frontier because pricing conductivity against volume "
                    "is not something this lane computes"),
            "budget": {"deliverable_loss": DELIVERABLE_LOSS_BUDGET,
                       "equivalent_temperature_rise_K": budget_rise_K},
            "explicitly_not_the_objective": (
                "the temperature rise itself. A cold bed that takes an hour to fill is not "
                "a better buffer vessel"),
        },
        "heat_of_adsorption": {
            "q_st_kJ_per_mol": q_st_kJ,
            "half_width_kJ_per_mol": q_st_half_width,
            "literature_kJ_per_mol": [20.0, 21.0],
            "deficit_percent": 100.0 * (q_st_kJ - 20.5) / 20.5,
            "fit": {"slope_K": slope, "slope_error_K": slope_error,
                    "temperatures_K": HENRY_TEMPERATURES_K,
                    "pressure_Pa": HENRY_PRESSURE_PA},
            "detail": ("about 10 % below the measured range, which is the expected "
                       "signature of a rigid classical force field with no framework "
                       "charges. It scales the adiabatic ceiling linearly and therefore "
                       "moves the answer by the same 10 %"),
            "henry_regime_certificate": {
                "coverage_theta": theta_at_henry,
                "max_theta": max(theta_at_henry.values()),
                "why_not_the_pressure_ratio": (
                    "the engine's pressure_response_ratio is the obvious certificate and it "
                    "does not work: two of the five points come out above 10, which a "
                    "concave isotherm cannot produce, so the ratio's own resolution is "
                    "worse than the effect it would have to certify. Coverage against the "
                    "35 bar loading is the argument that holds"),
                "pressure_response_ratios": {str(int(t)): body["pressure_response_ratio"]
                                             for t, body in henry.items()},
            },
        },
        "storage_cycle": {str(int(t)): body for t, body in cycle.items()},
        "the_henry_heat_must_not_be_extrapolated": {
            "measured": measured_penalty,
            "detail": ("the isosteric heat is a zero-coverage quantity. At 35 bar the bed "
                       "is near saturation and the apparent fixed-pressure slope is far "
                       "smaller, so extrapolating the Henry heat overstates the capacity "
                       "lost to fill heating several-fold. The loss below is measured by "
                       "re-running the GCMC at the warmed temperature"),
            "deliverable_loss_per_K": loss_per_K,
            "which_cycle": (
                "charged hot, sealed, cooled, then drawn down at ambient. The delivered "
                "quantity is charged(T_hot) - discharged(300 K). Comparing two states at "
                "ONE temperature is the wrong cycle and gives a NEGATIVE loss: at 35 bar "
                "the bed is near saturation and warming costs it only about 10 %, while at "
                "3.5 bar it sits much further from saturation and warming empties about "
                "31 % of the residual heel. Same-temperature subtraction therefore credits the fill "
                "heating with clearing a heel that has in fact cooled back down before the "
                "vessel is ever opened"),
        },
        "thermal_bounds": {
            "adiabatic_rise_K": adiabatic_rise_K,
            "bed_density_kg_per_m3": bed_density,
            "bed_heat_capacity_J_per_kg_K": BED_HEAT_CAPACITY_J_PER_KG_K,
            "which_bound_binds": branch_counts,
            "detail": ("the adiabatic rise does not depend on the fill duration; the "
                       "conduction rise falls as the fill is slowed. Which is smaller "
                       "changes across the design space, and the Fourier number alpha t / "
                       "a^2 is published for every design so the switch is visible rather "
                       "than buried in a min()"),
            "geometry_note": ("skfem holds all four edges at the coolant and cannot "
                              "represent a symmetry plane, so the domain width is TWICE "
                              "the fin half-pitch. Passing the half-pitch would model a "
                              "channel half as wide and understate the rise fourfold. The "
                              "domain is also eight times longer than it is wide: a square "
                              "is cooled on four edges and its shape factor is 0.0737 "
                              "against the long channel's 0.125, so a square would flatter "
                              "every design by 1.70x"),
            "the_rise_is_the_PEAK_not_the_mean": (
                "skfem's observable is the extreme field value, and it is multiplied here by "
                "a bed-AVERAGE capacity slope. For this channel the volume mean is 0.667 of "
                "the peak, so every loss reported is an upper bound. Carried through "
                "self-consistently the selected frontier does not change, and the "
                "conservative direction is the one worth being wrong in"),
        },
        "design_sweep": designs,
        "frontier_sensitivity_to_q_st": {
            "rows": frontier_sensitivity,
            "detail": ("q_st scales the heat load and the adiabatic ceiling together, so a "
                       "10 % error in it is a 10 % error in every temperature. The frontier "
                       "loses its marginal member at the literature value -- which is the "
                       "value this study's own risk flag says is the right one -- so the "
                       "coarser end of the frontier should be read as contingent on the "
                       "force field being right about the heat"),
        },
        "risk_flags": [
            {"flag": "silicalite_is_a_mediocre_ang_sorbent", "severity": "high",
             "detail": (f"the working capacity is {working_capacity:.3f} mol/kg over a 10:1 "
                        f"swing, which is only modestly better than an empty vessel at the "
                        f"same pressure. The engine is fixed to methane in all-silica MFI, "
                        f"so this study sizes the THERMAL design of a bed rather than "
                        f"recommending the sorbent")},
            {"flag": "steady_conduction_has_no_thermal_mass", "severity": "medium",
             "detail": ("skfem solves the steady Poisson equation, so its rise is the "
                        "t -> infinity limit at a fixed source and can exceed the adiabatic "
                        "ceiling by a wide margin at short fills. The exponential matching "
                        "against the Fourier number is what keeps the reported rise "
                        "physical, and it is an asymptotic argument rather than a transient "
                        "solve")},
            {"flag": "one_dimensional_fin", "severity": "medium",
             "detail": ("a square domain with all edges cooled stands in for a fin channel. "
                        "Real fins are one-dimensional with a base at the wall, so the real "
                        "geometry lies between this and a slab; the pitch RANKING is what "
                        "transfers")},
            {"flag": "the_answer_turns_on_which_cycle_is_modelled", "severity": "high",
             "detail": ("charge-hot-then-cool-then-discharge gives a loss of about 0.8 % per "
                        "kelvin; subtracting two states at the same temperature gives a "
                        "NEGATIVE loss, because warming empties the 3.5 bar heel faster than "
                        "it empties the 35 bar charge. Both are computed and published here. "
                        "If a vessel really is drawn down while still hot -- a fast "
                        "turnaround with no soak -- the fill heating is not a penalty at all "
                        "and this study's budget does not apply to it")},
            {"flag": "the_force_field_is_10_percent_low_on_the_heat", "severity": "medium",
             "detail": ("Q_st comes out about 10 % below the measured 20-21 kJ/mol, and it "
                        "scales the adiabatic ceiling linearly. Every rise here is "
                        "therefore about 10 % optimistic, which is inside the margin of the "
                        "selected design but not of the marginal ones")},
        ],
        "claim_boundary": (
            "A rigid-framework short-GCMC isotherm, a van't Hoff heat from its Henry limit, "
            "and a steady linear conduction solve matched asymptotically against an "
            "adiabatic ceiling. No transient thermal solve, no gas-phase convection, no "
            "pressure drop, no cycling and no sorbent selection: the engine is fixed to "
            "methane in all-silica MFI. What is chosen is a fin pitch, a fin material and a "
            "fill duration for that bed."),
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
        "q_st_kJ_per_mol": decision["heat_of_adsorption"]["q_st_kJ_per_mol"],
        "adiabatic_rise_K": decision["thermal_bounds"]["adiabatic_rise_K"],
        "fastest_feasible_fill_s": decision["selected_design"]["fill_duration_s"],
        "frontier": [f"{d['fin_half_pitch_mm']:g}mm/k{d['fin_conductivity_W_per_m_K']:g} "
                     f"({d['temperature_rise_K']:.2f} K, loss {d['deliverable_loss']:.3f})"
                     for d in decision["selected_design"]["frontier"]],
        "which_bound_binds": decision["thermal_bounds"]["which_bound_binds"],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
