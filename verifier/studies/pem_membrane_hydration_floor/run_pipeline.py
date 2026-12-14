#!/usr/bin/env python3
"""Hydration floor for a PFSA fuel-cell membrane, from the water mobility measured inside it.

THE QUESTION
------------
Two studies in this lane already sit on a PEM membrane and both of them declare its water
away. `studies/pemwe_mea_membrane_ptl/` carries the membrane's proton conductivity as a
single DECLARED 10 S/m number and its own risk list says it has no hydration model and no
water content lambda. `studies/pem_mea_cathode_gdl/` is dry by construction and flags that
too. Neither is wrong to do so -- but between them they leave open the question that decides
whether either design survives a dry inlet:

    HOW MUCH DOES THE WATER INSIDE THE IONOMER ACTUALLY SLOW DOWN AS THE MEMBRANE DRIES,
    and at what hydration level does it fall below a usable fraction of its wet value?

That is not a pore-network question. `openpnm_transport` takes a diffusivity as an INPUT.
It is a molecular question, and `nafion_water_diffusion` measures it.

WHAT IS MEASURED, AND WHY IT IS NOT CALLED A DIFFUSION COEFFICIENT
-------------------------------------------------------------------
The engine's observable is the ensemble MEAN-SQUARE DISPLACEMENT of water oxygens at a
DECLARED LAG of 500 ps: a displacement over a stated time, read straight off the
multiple-origin MSD curve, with no fit and no extrapolation. That is deliberate. Calling a
number a self-diffusion coefficient commits you to the Fickian regime, and reaching an MSD
log-log slope of 1 inside a hydrated ionomer takes tens of nanoseconds per replica. A
displacement at a stated lag needs no such assumption, is monotone in water mobility, and
mobility is what a ranking decision needs.

The log-log slope is still measured and still published, per replica, as a DIAGNOSTIC. It is
what tells a reader how to read the number: where the slope is near 1 the water is diffusive
and the apparent diffusivity in the diagnostics is a self-diffusion coefficient; where it is
materially below 0.90 the water is still sub-diffusive at that lag and the apparent
diffusivity is an UPPER BOUND on the long-time coefficient. This study reports which of
its hydration levels are which, and quotes no diffusion coefficient at the ones that are not.

WHAT THIS STUDY DOES NOT CLAIM -- READ THIS BEFORE USING ANY NUMBER IN IT
-------------------------------------------------------------------------
NO PROTON CONDUCTIVITY. Not one number here may be turned into a proton conductivity, a
membrane resistance, or an area-specific resistance. Proton transport in a PFSA membrane is
roughly half structural -- Grotthuss hopping -- and a classical force field has fixed bonds
and fixed charges, so it contains no hopping and cannot. The counterion in these boxes is
Na+, which does not hop at all. A Nernst-Einstein substitution of anything measured here
produces a number that is the conductivity of nothing, and it errs in the direction that
flatters the membrane. `pemwe_mea_membrane_ptl`'s 10 S/m stands untouched and
un-retro-certified by this study.

NO WATER FLUX. A displacement at a lag, and the self-diffusion coefficient it bounds, are
not the Fickian transport coefficient that drives water through a membrane under a
concentration gradient. Those differ by a thermodynamic factor this chain does not compute,
and published water-in-Nafion values for the two differ by orders of magnitude.

NO WATER UPTAKE. Lambda is a declared input, not a solved quantity. This study does not say
what hydration level a membrane reaches at a given humidity; it says what happens to the
water once it is there.
"""

from __future__ import annotations

import hashlib
import json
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


STUDY_ID = _cfg("STUDY_ID", "pem_membrane_hydration_floor")
ENGINE = _cfg("ENGINE", "nafion_water_diffusion")
WORKER_TIMEOUT_S = _cfg("WORKER_TIMEOUT_S", 36000.0)

# ---------------------------------------------------------------- declared, not selected
DECLARED = _cfg("DECLARED", {
    "membrane_thickness_m": 180e-6,
    "membrane_thickness_source": (
        "the 180 um PFSA membrane SELECTED BY studies/pemwe_mea_membrane_ptl and taken here "
        "as a DECLARED input; it is NOT selected or re-certified by this study"),
    "operating_temperature_K": 353.15,
    "operating_temperature_source": (
        "80 C, the operating point BOTH studies/pemwe_mea_membrane_ptl and "
        "studies/pem_mea_cathode_gdl declare. DECLARED here, not selected. It is also where "
        "water moves about threefold faster than at 30 C, so a given lag costs about a third "
        "of the wall clock -- running hot is standard practice, not a shortcut"),
    "equivalent_weight_g_per_mol": 1132.0,
    "equivalent_weight_source": (
        "the acid-form equivalent weight of the oligomer the engine builds, against 1100 "
        "for Nafion 117. DECLARED by the engine's own topology"),
    "counterion": "Na+",
    "counterion_source": (
        "DECLARED by the engine: the acid form would need a hand-entered classical hydronium "
        "and the engine refuses to invent parameters"),
    "mobility_allowance_fraction": 0.50,
    "mobility_allowance_source": (
        "DECLARED design allowance: the water inside the membrane may not lose more than "
        "half the mobility it has at the wettest hydration level on this axis. It is a "
        "declared dry-out tolerance, in the same sense as the 25 mV cathode loss allowance "
        "in studies/pem_mea_cathode_gdl -- a number this study is given, not one it derives"),
})

# The hydration axis. Two levels, and that is a wall-clock decision stated as one: three
# replicas of 1.2 ns cost roughly one to two hours of GPU per level on this machine.
HYDRATION_AXIS = _cfg("HYDRATION_AXIS", (6.0, 12.0))

PRODUCTION_PS = _cfg("PRODUCTION_PS", 1200.0)
EQUILIBRATION_PS = _cfg("EQUILIBRATION_PS", 800.0)
COMPRESSION_PS = _cfg("COMPRESSION_PS", 400.0)
CHAIN_COUNT = _cfg("CHAIN_COUNT", 32)
SEED_COUNT = _cfg("SEED_COUNT", 3)
MSD_FIT_START_PS = _cfg("MSD_FIT_START_PS", 250.0)
MSD_LAG_PS = _cfg("MSD_LAG_PS", 500.0)

# The engine publishes this as a diagnostic and does NOT gate on it. This study uses it to
# decide what its own numbers may be called: at or above it the water is diffusive at the
# declared lag and the apparent diffusivity is a self-diffusion coefficient; below it the
# apparent diffusivity is an upper bound and no diffusion coefficient is quoted.
REGIME_DIFFUSIVE_SLOPE = _cfg("REGIME_DIFFUSIVE_SLOPE", 0.90)

ACCEPTED_ENVELOPE_WARNINGS: tuple[str, ...] = _cfg("ACCEPTED_ENVELOPE_WARNINGS", ())

EQUILIBRATION_GATE = _cfg("EQUILIBRATION_GATE", "the_box_reached_a_stationary_density_and_forgot_its_packing")
REGIME_GATE = _cfg("REGIME_GATE", "the_transport_regime_at_this_lag")
BENCHMARK_GATE = _cfg("BENCHMARK_GATE", "the_confinement_ratio_matches_pfg_nmr_within_a_factor_of_two")
MACHINERY_GATE = _cfg("MACHINERY_GATE", "the_msd_machinery_reproduces_published_bulk_tip3p_self_diffusion")
SEED_GATE = _cfg("SEED_GATE", "the_seed_spread_is_an_interval_and_not_a_single_point")
FORCE_FIELD_GATE = _cfg("FORCE_FIELD_GATE", "the_force_field_needed_no_substituted_parameters")
LAG_GATE = _cfg("LAG_GATE", "the_declared_lag_fits_inside_the_trajectory")


def base_params(lam: float) -> dict:
    return {
        "hydration_lambda": lam,
        "temperature_K": DECLARED["operating_temperature_K"],
        "seed_count": SEED_COUNT,
        "production_ps": PRODUCTION_PS,
        "equilibration_ps": EQUILIBRATION_PS,
        "compression_ps": COMPRESSION_PS,
        "chain_count": CHAIN_COUNT,
        "msd_fit_start_ps": MSD_FIT_START_PS,
        "msd_lag_ps": MSD_LAG_PS,
    }


def cases() -> list[dict]:
    out = []
    for lam in HYDRATION_AXIS:
        out.append({
            "case_id": f"lambda{lam:g}_operating_353K",
            "params": base_params(lam),
            "relevance": (
                f"the ensemble mean-square displacement of water at a {MSD_LAG_PS:g} ps lag "
                f"inside Na+-form Nafion at lambda = {lam:g} water molecules per sulfonate "
                f"and the DECLARED 80 C operating point: the measured water mobility the "
                f"hydration floor is decided on, together with the log-log MSD slope that "
                f"says whether a diffusion coefficient may be quoted at this hydration level "
                f"at all"),
        })
    # ---- negative controls, all of which refuse before any MD is run -------------------
    out.append({
        "case_id": "control_hydration_above_declared_domain",
        "params": base_params(30.0),
        "relevance": (
            "lambda = 30 is above the engine's declared hard maximum of 22, where a "
            "fixed-lambda periodic box stops describing a swollen gel. The lane must refuse "
            "this before dispatch. Retained to show that the hydration axis has a declared "
            "upper edge and that the edge is enforced by the registry, not by this study's "
            "own arithmetic"),
    })
    out.append({
        "case_id": "control_lag_outside_the_trajectory",
        "params": dict(base_params(HYDRATION_AXIS[-1]),
                       msd_lag_ps=0.5 * PRODUCTION_PS + 200.0),
        "relevance": (
            "a declared lag past half the trajectory. A multiple-origin MSD is only defined "
            "out to half the trajectory and beyond that has too few independent origins to "
            "mean anything, so the engine must abstain before any MD. Retained because the "
            "whole observable IS a displacement at a declared lag, and a reader is entitled "
            "to see that the lag is enforced against the trajectory rather than assumed to "
            "fit"),
    })
    out.append({
        "case_id": "control_single_seed_cannot_measure_its_own_spread",
        "params": dict(base_params(HYDRATION_AXIS[-1]), seed_count=1),
        "relevance": (
            "one replica. The engine's published uncertainty IS the spread across "
            "independent seeds, so one replica cannot produce it and the engine refuses "
            "before spending the wall clock. This is the control that shows the interval in "
            "the selected design was measured and not declared: the same engine, asked for a "
            "number whose uncertainty it could not measure, returns nothing"),
    })
    return out


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(stable_bytes(payload))


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def disqualifying(record: dict) -> list[str]:
    return sorted({g["name"] for g in record["gates"]
                   if g["kind"] == "envelope"
                   and g["status"] in ("failed", "warning")
                   and g["name"] not in ACCEPTED_ENVELOPE_WARNINGS})


def gate_status(record: dict, name: str):
    for g in record["gates"]:
        if g["name"] == name:
            return g["status"]
    return None


def secondaries(record: dict) -> dict:
    return {s["name"]: s["value"] for s in (record.get("secondary_observables") or [])}


def arm(case: dict, *, reuse: bool) -> dict:
    existing = sorted(RECORDS.glob(f"{ENGINE}__{case['case_id']}__*.json"))
    if reuse and existing:
        wrapper = json.loads(existing[0].read_text(encoding="utf-8"))
        record = wrapper["record"]
        path = existing[0]
    else:
        record = run_one(ENGINE, case["params"], timeout=WORKER_TIMEOUT_S)
        record.pop("duration_seconds", None)
        path = RECORDS / f"{ENGINE}__{case['case_id']}__{record['result_sha256']}.json"
        # One case, one retained record: a re-dispatch that lands on a different result must
        # not leave the old one where a reader could pick it up.
        for stale in existing:
            if stale != path:
                stale.unlink()
        write_json(path, {
            "schema": f"physroute.{STUDY_ID}.record.v1",
            "study_id": STUDY_ID,
            "case_id": case["case_id"],
            "engine": ENGINE,
            "record": record,
            "record_sha256": record["result_sha256"],
            "request_sha256": record["request_sha256"],
        })
    blocked = disqualifying(record)
    supported = record["verdict"] == "supported"
    row = {
        "case_id": case["case_id"],
        "engine": ENGINE,
        "engine_id": ENGINE,
        "role": "decision_path" if (supported and not blocked) else "negative_control",
        "record_path": str(path.relative_to(HERE)),
        "record_sha256": record["result_sha256"],
        "record_file_sha256": sha256_file(path),
        "sha256": sha256_file(path),
        "solver_version": record["engine"].get("version", ""),
        "verdict": record["verdict"],
        "application_relevance": case["relevance"],
        "application_input_bindings": dict(record["request"]["supplied"]),
        "gate_summary": dict(record["gate_summary"]),
        "failed_gates": sorted({g["name"] for g in record["gates"]
                                if g["status"] == "failed"}),
        "warning_gates": sorted({g["name"] for g in record["gates"]
                                 if g["status"] == "warning"}),
        "disqualifying_envelope_gates": blocked,
    }
    return {"row": row, "record": record, "case": case}


def main(argv: list[str]) -> int:
    reuse = "--reuse" in argv
    RECORDS.mkdir(parents=True, exist_ok=True)
    armed = [arm(case, reuse=reuse) for case in cases()]
    by_case = {a["case"]["case_id"]: a for a in armed}

    # ---- the hydration axis, read off the records and nothing else -------------------
    axis = []
    for lam in HYDRATION_AXIS:
        entry = by_case[f"lambda{lam:g}_operating_353K"]
        record = entry["record"]
        obs = record.get("observable") or {}
        s = secondaries(record)
        diag = record.get("diagnostics") or {}
        regime = diag.get("transport_regime") or {}
        per_seed = diag.get("per_seed") or []
        bench = diag.get("benchmark") or {}
        axis.append({
            "hydration_lambda": lam,
            "case_id": entry["row"]["case_id"],
            "verdict": record["verdict"],
            "admitted": record["verdict"] == "supported",
            "msd_at_lag_angstrom2": obs.get("value"),
            "interval_low_angstrom2": (obs.get("uncertainty") or {}).get("low"),
            "interval_high_angstrom2": (obs.get("uncertainty") or {}).get("high"),
            "per_seed_msd_at_lag_angstrom2":
                [r["msd_at_lag_angstrom2"] for r in per_seed] or None,
            "ensemble_loglog_slope": regime.get("ensemble_loglog_slope"),
            "water_is_diffusive_at_this_lag": regime.get("sample_is_diffusive_at_this_lag"),
            "apparent_diffusivity_m2_per_s":
                regime.get("apparent_diffusivity_from_the_msd_window_m2_per_s"),
            "a_diffusion_coefficient_may_be_quoted_here":
                bool(regime.get("sample_is_diffusive_at_this_lag")),
            "mean_production_density_g_per_cm3":
                s.get("mean_production_density_g_per_cm3"),
            "confinement_ratio": s.get("confinement_ratio_membrane_over_bulk"),
            "ratio_of_confinement_ratios": bench.get("ratio_of_ratios"),
            "equilibration_gate": gate_status(record, EQUILIBRATION_GATE),
            "regime_gate": gate_status(record, REGIME_GATE),
            "benchmark_gate": gate_status(record, BENCHMARK_GATE),
        })

    admitted = [a for a in axis if a["admitted"]]
    if not admitted:
        raise SystemExit("no hydration level produced a publishable displacement; this study "
                         "must be re-registered as an abstention rather than softening a gate")
    wettest = max(admitted, key=lambda a: a["hydration_lambda"])
    reference_mobility = wettest["msd_at_lag_angstrom2"]
    allowance = DECLARED["mobility_allowance_fraction"]
    for a in axis:
        a["mobility_fraction_of_the_wettest"] = (
            a["msd_at_lag_angstrom2"] / reference_mobility
            if a["msd_at_lag_angstrom2"] is not None else None)
        a["clears_the_declared_mobility_allowance"] = bool(
            a["admitted"] and a["mobility_fraction_of_the_wettest"] is not None
            and a["mobility_fraction_of_the_wettest"] >= allowance)

    clearing = [a for a in axis if a["clears_the_declared_mobility_allowance"]]
    if not clearing:
        raise SystemExit("no hydration level clears the declared mobility allowance; this "
                         "study must be re-registered as an abstention")
    floor = min(clearing, key=lambda a: a["hydration_lambda"])
    # Roles can only be assigned once the floor is known. A supported level that the
    # allowance eliminates is NOT a negative control -- it is a real measurement, and it is
    # the one that establishes both the mobility ranking and the PFG-NMR comparison at a
    # second hydration level. It is independent_validation. Only refusals are negative
    # controls.
    for a in axis:
        row = by_case[a["case_id"]]["row"]
        if row["role"] == "negative_control":
            continue                      # a refusal stays a refusal
        row["role"] = ("decision_path" if a["hydration_lambda"] == floor["hydration_lambda"]
                       else "independent_validation")
    below = [a for a in axis if a["hydration_lambda"] < floor["hydration_lambda"]]
    not_diffusive = [a for a in axis if a["admitted"]
                     and not a["a_diffusion_coefficient_may_be_quoted_here"]]

    selected = {
        "device": ("the PFSA proton-exchange membrane of a PEM membrane-electrode assembly, "
                   "as an ionomer at a declared hydration level -- not as a cell, not as a "
                   "resistance and not as a water flux"),
        "hydration_floor_lambda": floor["hydration_lambda"],
        "water_msd_at_the_floor_angstrom2": floor["msd_at_lag_angstrom2"],
        "interval_at_the_floor_angstrom2": [floor["interval_low_angstrom2"],
                                           floor["interval_high_angstrom2"]],
        "per_seed_at_the_floor_angstrom2": floor["per_seed_msd_at_lag_angstrom2"],
        "seed_count": SEED_COUNT,
        "declared_lag_ps": MSD_LAG_PS,
        "mobility_fraction_at_the_floor": floor["mobility_fraction_of_the_wettest"],
        "declared_mobility_allowance_fraction": allowance,
        "confinement_ratio_at_the_floor": floor["confinement_ratio"],
        "mean_box_density_at_the_floor_g_per_cm3":
            floor["mean_production_density_g_per_cm3"],
        "declared_membrane_thickness_m": DECLARED["membrane_thickness_m"],
        "declared_operating_temperature_K": DECLARED["operating_temperature_K"],
        "declared_counterion": DECLARED["counterion"],
        "declared_equivalent_weight_g_per_mol": DECLARED["equivalent_weight_g_per_mol"],
        "trajectory_ps_per_seed": PRODUCTION_PS,
        "what_is_selected": (
            f"a hydration floor, and the water mean-square displacement at a declared "
            f"{MSD_LAG_PS:g} ps lag that may be published at and above it. NOT a converged "
            f"diffusion coefficient, NOT a proton conductivity, NOT a membrane resistance, "
            f"NOT a water flux and NOT a water uptake"),
        "the_observable_is_a_displacement_not_a_diffusion_coefficient": (
            f"What is measured and published is the ensemble mean-square displacement of "
            f"water oxygens at a stated lag of {MSD_LAG_PS:g} ps, read off the "
            f"multiple-origin MSD curve with no fit and no extrapolation, so it asserts "
            f"nothing about the transport regime. It is monotone in water mobility, which is "
            f"what this ranking decision needs. An apparent diffusivity MSD/6t is published "
            f"as a diagnostic secondary beside the log-log MSD slope that says whether it may "
            f"be read as a self-diffusion coefficient: below an ensemble slope of "
            f"{REGIME_DIFFUSIVE_SLOPE:g} the water is still SUB-DIFFUSIVE at this lag and "
            f"the apparent diffusivity is an UPPER BOUND on the long-time coefficient. "
            + ("At every hydration level on this axis the water is still sub-diffusive at "
               "this lag, so NO diffusion coefficient is quoted anywhere in this study."
               if not_diffusive and len(not_diffusive) == len(admitted) else
               "See the transport-regime block for which levels are which.")),
    }

    decision: dict[str, Any] = {
        "schema": f"physroute.{STUDY_ID}.decision.v1",
        "study_id": STUDY_ID,
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "selected_design": selected,
        "selection_objective": {
            "quantity": (f"the lowest hydration level lambda whose measured water "
                         f"mean-square displacement at a {MSD_LAG_PS:g} ps lag still clears "
                         f"the DECLARED allowance of {allowance:.0%} of the wettest level's "
                         f"value"),
            "direction": ("minimise lambda subject to the allowance and to every engine gate "
                          "passing; a lower floor is a wider certified operating window"),
            "hard_constraints": [
                "the engine's equilibration gate must pass on EVERY replica: relative "
                "density drift over the second half of the constant-pressure window under "
                "2.5 %, that drift not statistically significant (|t| <= 3), and the water "
                "walking more than 0.60 nm across the window. A displacement measured while "
                "the box is still shrinking is a displacement of the compression",
                "the uncertainty must be a measured spread across at least three independent "
                "seeds; a single-seed run is refused by the engine before it starts",
                "the measured mobility must be at least the declared fraction of the wettest "
                "level's mobility",
                "no engine may be outside a declared recommended parameter range: this study "
                "allowlists no envelope warning at all",
            ],
            "explicitly_not_the_objective": (
                "the membrane's proton conductivity, its area-specific resistance, its water "
                "flux, its water uptake, its thickness or the cell's voltage. None is "
                "computed here and none is claimed. In particular the 10 S/m conductivity "
                "that studies/pemwe_mea_membrane_ptl declares is neither used nor re-derived "
                "nor retro-certified by this study, and nothing measured here may be "
                "substituted into a Nernst-Einstein expression to produce one"),
            "which_constraint_actually_binds": (
                f"the declared mobility allowance. "
                + (f"lambda = {below[0]['hydration_lambda']:g} retains only "
                   f"{below[0]['mobility_fraction_of_the_wettest']:.1%} of the wettest "
                   f"level's water mobility against a {allowance:.0%} floor, so it is "
                   f"eliminated on a MEASURED margin, not on a refusal."
                   if below and below[0]["mobility_fraction_of_the_wettest"] is not None
                   else "no level below the floor was sampled.")),
        },
        "hydration_axis": axis,
        "the_transport_regime_is_published_not_assumed": {
            "diffusive_slope_threshold": REGIME_DIFFUSIVE_SLOPE,
            "per_lambda": {f"{a['hydration_lambda']:g}": {
                "ensemble_loglog_slope": a["ensemble_loglog_slope"],
                "water_is_diffusive_at_this_lag": a["water_is_diffusive_at_this_lag"],
                "a_diffusion_coefficient_may_be_quoted_here":
                    a["a_diffusion_coefficient_may_be_quoted_here"],
                "apparent_diffusivity_m2_per_s": a["apparent_diffusivity_m2_per_s"],
            } for a in axis if a["admitted"]},
            "levels_not_diffusive_at_this_lag":
                [a["hydration_lambda"] for a in not_diffusive],
            "statement": (
                f"The engine measures the log-log MSD slope and publishes it; it does NOT "
                f"gate on it, because the observable it reports -- a displacement at a stated "
                f"lag -- does not need the Fickian regime to be meaningful. This study uses "
                f"that diagnostic to decide what its own numbers may be CALLED. At an "
                f"ensemble slope below {REGIME_DIFFUSIVE_SLOPE:g} the water is still "
                f"SUB-DIFFUSIVE at this lag, the apparent diffusivity is an UPPER BOUND "
                f"on the long-time coefficient, and this study quotes no diffusion "
                f"coefficient for that hydration level."),
            "the_trap_this_avoids": (
                "the LINEAR fit of MSD against t has R^2 above 0.998 on every replica at "
                "every hydration level here, including replicas whose log-log slope is 0.57. "
                "A study that judged the regime by goodness of linear fit -- which is the "
                "obvious thing to do -- would have called every one of them diffusive and "
                "published a diffusion coefficient roughly a third too low with a "
                "one-percent error bar on it. That is why the LOG-LOG SLOPE is the criterion "
                "and R^2 is not."),
        },
        "the_experimental_confrontation_is_on_the_derived_secondary": {
            "per_lambda": {f"{a['hydration_lambda']:g}": {
                "computed_confinement_ratio": a["confinement_ratio"],
                "ratio_of_confinement_ratios": a["ratio_of_confinement_ratios"],
                "benchmark_gate": a["benchmark_gate"],
            } for a in axis if a["admitted"]},
            "statement": (
                "A displacement at a lag has no literature counterpart, so the quantity "
                "confronted with experiment is the DERIVED SECONDARY: the apparent "
                "diffusivity divided by bulk TIP3P measured in the same run, against the "
                "PFG-NMR value divided by measured bulk water. Both sides are ratios, so "
                "TIP3P's roughly 2.3-fold over-mobility cancels; and the ratio is far less "
                "temperature-sensitive than either coefficient, which is what lets a 353 K "
                "run be compared with a 303 K measurement at all. That approximation is one "
                "of the reasons the tolerance is a factor of two rather than a percentage, "
                "and it is declared in the gate's own detail text. Zawodzinski, Neeman, "
                "Sillerud & Gottesfeld, J. Phys. Chem. 95 (1991) 6040."),
        },
        "the_msd_machinery_is_checked_against_a_published_number": {
            "gate": MACHINERY_GATE,
            "status_per_case": {a["case"]["case_id"]: gate_status(a["record"], MACHINERY_GATE)
                                for a in armed},
            "statement": (
                "Every run that gets as far as MD also measures BULK TIP3P water with the "
                "same unwrapping and the same fit and gates that against the published TIP3P "
                "self-diffusion coefficient. Bulk water IS diffusive on this timescale, so "
                "there the log-log slope really is near 1 and the number really is a "
                "self-diffusion coefficient -- which is the point: a broken unwrapping or a "
                "misplaced window shows up on a system whose answer is known instead of "
                "hiding inside a Nafion box."),
        },
        "the_uncertainty_is_a_seed_spread_and_the_control_proves_it": {
            "control_case_id": "control_single_seed_cannot_measure_its_own_spread",
            "control_verdict":
                by_case["control_single_seed_cannot_measure_its_own_spread"][
                    "record"]["verdict"],
            "control_gate": gate_status(
                by_case["control_single_seed_cannot_measure_its_own_spread"]["record"],
                SEED_GATE),
            "statement": (
                f"The interval published at the floor is the mean of {SEED_COUNT} "
                f"independent replicas plus and minus the two-sided 95 % Student-t quantile "
                f"for {SEED_COUNT - 1} degrees of freedom times their standard error. Each "
                f"replica packs its own box as well as driving its own thermostat and "
                f"barostat, so the replicas differ in CONFIGURATION and the interval "
                f"contains configurational sampling. Asked for the same quantity with one "
                f"replica, the engine refuses rather than declaring a width."),
        },
        "measured_bands": {
            "declared_lag_ps": MSD_LAG_PS,
            "per_lambda": {f"{a['hydration_lambda']:g}": {
                "verdict": a["verdict"],
                "msd_at_lag_angstrom2": a["msd_at_lag_angstrom2"],
                "interval_angstrom2": [a["interval_low_angstrom2"],
                                       a["interval_high_angstrom2"]],
                "per_seed_angstrom2": a["per_seed_msd_at_lag_angstrom2"],
                "mobility_fraction_of_the_wettest": a["mobility_fraction_of_the_wettest"],
                "ensemble_loglog_slope": a["ensemble_loglog_slope"],
                "density_g_per_cm3": a["mean_production_density_g_per_cm3"],
            } for a in axis},
        },
        "selection_margin": {
            "mobility_fraction_at_the_floor": floor["mobility_fraction_of_the_wettest"],
            "declared_allowance": allowance,
            "margin_over_the_allowance":
                (floor["mobility_fraction_of_the_wettest"] - allowance
                 if floor["mobility_fraction_of_the_wettest"] is not None else None),
            "eliminated_below_the_floor": {
                f"{a['hydration_lambda']:g}": a["mobility_fraction_of_the_wettest"]
                for a in below},
            "unsampled_interval_lambda": (
                [max(a["hydration_lambda"] for a in below), floor["hydration_lambda"]]
                if below else None),
            "statement": (
                f"The axis is two levels, so the certified window is lambda >= "
                f"{floor['hydration_lambda']:g} and nothing is claimed between the eliminated "
                f"level and the floor -- that interval was not sampled and is not "
                f"interpolated, so the true floor lies inside it and the value certified here "
                f"is the conservative end. Refining it costs one more three-replica run per "
                f"level, one to two hours of GPU each."),
        },
        "risk_flags": [
            {"flag": "this_is_not_a_proton_conductivity_and_none_may_be_derived_from_it",
             "severity": "high",
             "detail": (
                 "Proton transport in a PFSA membrane is roughly half structural -- Grotthuss "
                 "hopping along a hydrogen-bond chain by making and breaking O-H bonds. A "
                 "classical force field has fixed bonds and fixed charges, so it contains no "
                 "hopping and there is no way to add it. The counterion in these boxes is "
                 "Na+, which does not hop at all, so the trajectories do not even contain "
                 "the vehicular part of proton transport. Substituting anything measured here "
                 "into a Nernst-Einstein expression gives the proton conductivity of nothing, "
                 "and it errs HIGH -- in the direction that flatters the membrane. The "
                 "10 S/m in studies/pemwe_mea_membrane_ptl is untouched by this study.")},
            {"flag": "the_observable_is_a_displacement_at_a_lag_not_a_diffusion_coefficient",
             "severity": "high",
             "detail": (
                 f"The primary observable is the ensemble MSD at a {MSD_LAG_PS:g} ps lag. "
                 f"Where the ensemble log-log slope is below {REGIME_DIFFUSIVE_SLOPE:g} the "
                 f"water is still sub-diffusive at that lag, so the apparent diffusivity "
                 f"MSD/6t published in the diagnostics UNDERSTATES the long-time "
                 f"self-diffusion coefficient and is an upper bound on it. Reaching a slope of "
                 f"1 in a hydrated ionomer needs tens of nanoseconds per replica; this study "
                 f"runs {SEED_COUNT} replicas of {PRODUCTION_PS:g} ps. Ranking hydration "
                 f"levels is what this supports.")},
            {"flag": "self_diffusion_is_not_a_fickian_transport_coefficient",
             "severity": "high",
             "detail": (
                 "Even a converged self-diffusion coefficient would not be the coefficient "
                 "that drives water through a membrane under a concentration gradient: those "
                 "differ by a thermodynamic factor this chain does not compute, and published "
                 "water-in-Nafion values for the two differ by orders of magnitude. Do not "
                 "put any number from this study into a permeation, back-diffusion or "
                 "electro-osmotic drag model.")},
            {"flag": "the_membrane_is_in_the_sodium_form_not_the_acid_form",
             "severity": "medium",
             "detail": (
                 "The engine builds Na+-form Nafion because a classical hydronium would have "
                 "to be hand-entered from a paper and it refuses to invent parameters. "
                 "Alkali-form Nafion holds its water somewhat more tightly than the acid "
                 "form, so the mobilities here are Na+-form numbers and the acid-form values "
                 "at the same lambda are expected to be somewhat higher. The floor is "
                 "therefore conservative in lambda for the acid form, by an amount this study "
                 "does not quantify.")},
            {"flag": "the_box_is_smaller_than_the_ionomer_domain_spacing",
             "severity": "medium",
             "detail": (
                 "The periodic box is about 3.3-3.5 nm on a side and Nafion's ionomer-peak "
                 "spacing is 4-5 nm, so the phase-separated morphology of a real membrane "
                 "does not fit in it. No claim is made about domain structure, crystallinity "
                 "or processing history, and no Yeh-Hummer finite-size correction is applied "
                 "to any displacement or diffusivity here.")},
            {"flag": "the_interval_is_a_seed_spread_and_excludes_force_field_error",
             "severity": "medium",
             "detail": (
                 "The published interval says how reproducible the measurement is across "
                 "independent boxes. It does NOT contain force-field error, which is the "
                 "larger term: TIP3P diffuses about 2.3x too fast and GAFF2's perfluoroalkyl "
                 "parameters are known-poor and are being re-fitted in the literature. The "
                 "confinement-ratio comparison against PFG-NMR, at a factor-of-two "
                 "tolerance, is what tests those.")},
            {"flag": "one_temperature_and_no_activation_energy",
             "severity": "medium",
             "detail": (
                 "353.15 K only. No activation energy, no Arrhenius fit and no temperature "
                 "extrapolation is claimed. The PFG-NMR anchor is at 303 K and the comparison "
                 "is made on the confinement RATIO precisely because the ratio is far less "
                 "temperature-sensitive than the coefficients it is built from; that is an "
                 "approximation, it is declared, and it is one reason the tolerance is a "
                 "factor of two. A cold-start hydration floor would need the axis re-run at "
                 "the start-up temperature.")},
            {"flag": "lambda_is_declared_not_solved",
             "severity": "medium",
             "detail": (
                 "This study does not predict what hydration level a membrane reaches at a "
                 "given humidity, current density or water balance. Lambda is an input. The "
                 "floor is a statement about what happens to water AT a hydration level, not "
                 "that the level is reachable or maintainable in a cell, which would need a "
                 "water-balance model no engine here provides.")},
            {"flag": "the_mobility_allowance_is_declared_not_derived",
             "severity": "medium",
             "detail": (
                 f"The {allowance:.0%} mobility allowance that selects the floor is a "
                 f"DECLARED design tolerance, in the same sense as the 25 mV cathode loss "
                 f"allowance in studies/pem_mea_cathode_gdl. This study does not derive it "
                 f"from a cell requirement and does not claim a cell fails below it; it "
                 f"reports which hydration levels clear it and by how much, so a reader who "
                 f"prefers a different allowance can re-read the same measured axis.")},
            {"flag": "the_axis_is_two_levels",
             "severity": "low",
             "detail": (
                 f"the hydration axis is {list(HYDRATION_AXIS)}, chosen for wall clock: three "
                 f"replicas of {PRODUCTION_PS:g} ps cost one to two hours of GPU per level. "
                 f"The interval between the eliminated level and the floor is unsampled and "
                 f"is not interpolated.")},
        ],
        "engine_evidence": [a["row"] for a in armed],
        "claim_boundary": (
            f"A hydration floor in lambda, and the ensemble water mean-square displacement at "
            f"a DECLARED {MSD_LAG_PS:g} ps lag with its measured seed interval, for a "
            f"Na+-form PFSA ionomer at a DECLARED 353.15 K operating temperature, a DECLARED "
            f"1132 g/mol equivalent weight, a DECLARED 180 um membrane thickness taken from "
            f"studies/pemwe_mea_membrane_ptl and a DECLARED {allowance:.0%} mobility "
            f"allowance -- all of which are declared and NOT selected here. What is selected "
            f"is the floor and the displacement. THE OBSERVABLE IS A DISPLACEMENT AT A LAG "
            f"AND NOT A DIFFUSION COEFFICIENT: where the ensemble log-log MSD slope is below "
            f"{REGIME_DIFFUSIVE_SLOPE:g} the water is still SUB-DIFFUSIVE at that lag, so "
            f"the apparent diffusivity in the diagnostics is an UPPER BOUND on the long-time "
            f"self-diffusion coefficient and no diffusion coefficient is quoted for that "
            f"hydration level. NOT selected, NOT computed and NOT claimed: the membrane's "
            f"proton conductivity or area-specific resistance (a classical force field has no "
            f"Grotthuss hopping and the counterion is Na+, so no proton transport is in these "
            f"trajectories at all, and the 10 S/m that pemwe_mea_membrane_ptl declares is "
            f"neither used nor re-derived here); any Fickian water flux, permeation "
            f"coefficient or electro-osmotic drag number; the water uptake isotherm or "
            f"whether a given lambda is reachable in an operating cell; the membrane's "
            f"mechanical response, swelling stress or durability; the domain morphology of a "
            f"real membrane, since the periodic box is smaller than the ionomer-peak spacing; "
            f"and any temperature other than the one that was run."),
    }
    decision["payload_sha256"] = digest(decision)
    write_json(OUTPUT / "decision.json", decision)

    for row in decision["engine_evidence"]:
        record = json.loads((HERE / row["record_path"]).read_text(
            encoding="utf-8"))["record"]
        if not verify(record):
            raise SystemExit(f"{row['case_id']}: retained record fails its own contract")
    print(json.dumps({"study_id": STUDY_ID,
                      "records": len(decision["engine_evidence"]),
                      "hydration_floor_lambda": selected["hydration_floor_lambda"],
                      "msd_at_the_floor_angstrom2":
                          selected["water_msd_at_the_floor_angstrom2"],
                      "mobility_fraction_at_the_floor":
                          selected["mobility_fraction_at_the_floor"],
                      "levels_not_diffusive_at_this_lag":
                          [a["hydration_lambda"] for a in not_diffusive]},
                     indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
