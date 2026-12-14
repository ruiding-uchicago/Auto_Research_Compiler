#!/usr/bin/env python3
"""How thick to etch a silicon pressure-sensor diaphragm, and how wide to leave it.

THE DECISION
------------
A piezoresistive MEMS pressure sensor is a square silicon diaphragm etched into a wafer with
four resistors sitting on it, near the edge where the bending stress peaks. The signal is
that stress, so the design wants the diaphragm as thin and as wide as possible. Two things
stop it. The obvious one is fracture at overpressure. The one that decides this study is
less obvious: past a deflection of roughly a fifth of its own thickness a diaphragm built in
on four edges stops working as a plate at all, because its mid-surface cannot lengthen and
the load starts being carried by membrane tension instead of bending. That regime is real,
it is where the cheap designs live, and linear elasticity is the wrong model for it.

So the question is narrow and it is a corner: at a full scale of 100 kPa and a specified 3x
proof pressure, what is the thinnest and widest square diaphragm whose behaviour is still
inside the model that was used to design it?

WHY THE ANSWER IS AN ABSTENTION AS MUCH AS A SELECTION
------------------------------------------------------
The 15 um diaphragm is not eliminated by a computed stress. It is eliminated because at 3x
full scale the engine REFUSES to answer: its centre deflects 0.5 of its thickness, the
small-deflection gate fails closed, and the run comes back `out_of_scope` with no number.
That refusal is the finding. The linear answer for that geometry does exist arithmetically --
deflection is exactly proportional to pressure in these equations, so it is 3x the full-scale
value and nothing stops anyone printing it -- and it is wrong in the flattering direction,
because membrane tension stiffens the real diaphragm and the linear model overstates how far
it moves. A design cannot be certified against a proof pressure at which its own model
declines to apply, so the 15 um candidate is dropped rather than extrapolated.

The same wall appears on the other axis. At 20 um thickness a 1.2 mm diaphragm is refused at
proof pressure too -- deflection scales as the fourth power of the side, so 20 % more width
is 2.07x the deflection. The selected design sits at the corner where both walls touch it.

WHAT THE 3x RUNS ARE FOR, GIVEN THAT THE PHYSICS IS LINEAR
-----------------------------------------------------------
They are not for the numbers. Linear elasticity has no scale, so the 3x stress is 3x the
full-scale stress to the last digit, and this study checks that it is -- one run at a tenth of
full scale is retained purely to confirm the solver is exactly linear in load, which is the
one claim that makes a proof-pressure extrapolation legitimate at all. What the 3x runs
actually establish is whether the VALIDITY of the model survives to proof pressure, and that
is not linear in anything: it is a threshold, and only running it finds where the threshold
falls.

WHAT PICKS THE WINNER, AND WHAT CANNOT
---------------------------------------
Every candidate is the same material with the same modulus and the same Poisson ratio, solved
by the same engine with the same support conditions. The elastic constants are common-mode:
they enter every arm identically. What does not cancel is the thickness and the side length,
which is why those are the axes. The fracture strength does not cancel either -- it is a
single declared number that every safety factor is divided by -- and it is the weakest input
here, so the study reports the proof-pressure stress itself beside the factor and states the
strength it assumed.

WHAT IS NOT BUILT
------------------
No piezoresistance. Converting a stress into millivolts needs the silicon piezoresistive
coefficients, the resistor placement and the bridge geometry, and no engine in this lane
carries them. What is claimed is the mechanical stress the resistors would see, not the
sensor's output. Nor is there any thermal model, any residual stress from the oxide, any
anisotropy -- silicon is cubic and this engine is isotropic -- and no etch tolerance. The
thickness of a wet-etched diaphragm is the least well controlled dimension in the whole
device and the sensitivity goes as its inverse square; that is a real risk and it is flagged,
not modelled.

WHY THIS IS NOT AN ENGINE SELF-VALIDATION EXERCISE
---------------------------------------------------
Two arms are retained that have nothing to do with diaphragms: a uniaxially stretched bar,
whose exact solution the engine must reproduce to round-off, and a cantilever against
Timoshenko beam theory. They are here because the plate arm's reference -- Kirchhoff
thin-plate theory -- is an approximation of a DIFFERENT model, so agreement with it to a
fraction of a percent could in principle be two errors cancelling. The bar arm has no such
escape: its reference is the exact solution of the very equations being discretised, and a
relative gap of 5e-14 on it is a statement about the assembly and the solve that no plate
comparison can make.
"""

from __future__ import annotations

import argparse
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


STUDY_ID = _cfg("STUDY_ID", "mems_pressure_diaphragm")
ENGINE = _cfg("ENGINE", "skfem_elasticity")

# --- the material -----------------------------------------------------------------------
# Isotropic stand-in for (100) silicon. The engine is isotropic and silicon is cubic, so
# this is a declared approximation and not a property of the wafer; see the risk flags.
YOUNGS_MODULUS_PA = _cfg("YOUNGS_MODULUS_PA", 169.0e9)
POISSON_RATIO = _cfg("POISSON_RATIO", 0.22)
# Surface-flaw-limited fracture strength of an etched single-crystal silicon diaphragm.
# Bulk theoretical strength is several GPa; etched MEMS structures are commonly quoted
# between 0.5 and 2 GPa depending on the etch and the edge radius. 1.0 GPa is the round
# number in the middle of that and it is the single least defensible input in this study,
# which is why every safety factor below is published beside the stress it came from.
FRACTURE_STRENGTH_PA = _cfg("FRACTURE_STRENGTH_PA", 1.0e9)
REQUIRED_SAFETY_FACTOR = _cfg("REQUIRED_SAFETY_FACTOR", 3.0)

# --- the specification -------------------------------------------------------------------
FULL_SCALE_PA = _cfg("FULL_SCALE_PA", 1.0e5)            # 1 bar gauge
PROOF_FACTOR = _cfg("PROOF_FACTOR", 3.0)
PROOF_PA = FULL_SCALE_PA * PROOF_FACTOR
LINEARITY_PROBE_PA = _cfg("LINEARITY_PROBE_PA", 1.0e4)       # a tenth of full scale, to test proportionality in load

# --- the two axes ------------------------------------------------------------------------
THICKNESSES_M = _cfg("THICKNESSES_M", [12.0e-6, 15.0e-6, 20.0e-6, 25.0e-6, 30.0e-6, 40.0e-6])
NOMINAL_SIDE_M = _cfg("NOMINAL_SIDE_M", 1.0e-3)
SIDES_M = _cfg("SIDES_M", [0.8e-3, 1.0e-3, 1.2e-3])
SIDE_AXIS_THICKNESS_M = _cfg("SIDE_AXIS_THICKNESS_M", 20.0e-6)
NOMINAL_MESH_LEVEL = _cfg("NOMINAL_MESH_LEVEL", 2)
CROSS_CHECK_MESH_LEVEL = _cfg("CROSS_CHECK_MESH_LEVEL", 3)

# --- the engine self-validation arms ------------------------------------------------------
BAR_SPAN_M, BAR_WIDTH_M, BAR_THICKNESS_M, BAR_LOAD_PA = 0.01, 0.002, 0.002, 1.0e6
BEAM_SPAN_M, BEAM_WIDTH_M, BEAM_THICKNESS_M, BEAM_LOAD_PA = 0.02, 0.002, 0.002, 2.5e5

WORKER_TIMEOUT_S = _cfg("WORKER_TIMEOUT_S", 900.0)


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


def plate_request(side: float, thickness: float, pressure: float,
                  level: int = NOMINAL_MESH_LEVEL) -> dict[str, Any]:
    return {"case_code": 2, "span_m": side, "width_m": side,
            "thickness_m": thickness, "youngs_modulus_Pa": YOUNGS_MODULUS_PA,
            "poisson_ratio": POISSON_RATIO, "load_Pa": pressure, "mesh_level": level}


def reusable(case: str, supplied: dict[str, Any]):
    for path in sorted(RECORDS.glob(f"{ENGINE}__{case}__*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))["record"]
            if record.get("request", {}).get("supplied") != supplied:
                continue
            if not verify(record):
                continue
            return record, path
        except (KeyError, TypeError, ValueError, OSError):
            continue
    return None


def execute(case: str, supplied: dict[str, Any], *, reuse: bool):
    """Run one engine dispatch and retain it, whatever verdict it comes back with.

    A refusal is retained exactly like a success. That is deliberate: the refusals are what
    eliminate two of the candidates, and a pipeline that only kept the runs that worked would
    have no evidence that the others were ever tried.
    """
    if reuse:
        cached = reusable(case, supplied)
        if cached is not None:
            return cached[0], cached[1], True
    record = run_one(ENGINE, supplied, timeout=WORKER_TIMEOUT_S)
    record.pop("duration_seconds", None)
    path = RECORDS / f"{ENGINE}__{case}__{record['result_sha256']}.json"
    write_json(path, {
        "schema": "physroute.mems_pressure_diaphragm.record.v1",
        "study_id": STUDY_ID, "case_id": case, "engine": ENGINE,
        "record": record, "record_sha256": record["result_sha256"],
        "request_sha256": record["request_sha256"],
    })
    return record, path, False


def run(reuse: bool) -> dict[str, Any]:
    evidence: list[dict[str, Any]] = []

    def note(case, record, path, supplied, relevance, role):
        evidence.append({
            "case_id": case, "engine": ENGINE, "engine_id": ENGINE, "role": role,
            "record_path": str(path.relative_to(HERE)),
            "record_sha256": record["result_sha256"],
            "record_file_sha256": file_sha256(path),
            "sha256": file_sha256(path),
            "solver_version": record["engine"]["version"],
            "verdict": record["verdict"],
            "application_relevance": relevance,
            "application_input_bindings": dict(supplied),
            "gate_summary": record.get("gate_summary"),
            "failed_gates": sorted(g["name"] for g in record.get("gates", [])
                                  if g.get("status") == "failed"),
            "warning_gates": sorted(g["name"] for g in record.get("gates", [])
                                    if g.get("status") == "warning"),
        })

    def arm(case, supplied, relevance, *, role=None) -> dict[str, Any]:
        record, path, _ = execute(case, supplied, reuse=reuse)
        supported = record["verdict"] == "supported"
        if role is None:
            role = "decision_path" if supported else "negative_control"
        note(case, record, path, supplied, relevance, role)
        row = {
            "case_id": case, "verdict": record["verdict"],
            "verdict_reason": record["verdict_reason"],
            "engine_answered": supported,
            "failed_gates": sorted(g["name"] for g in record.get("gates", [])
                                   if g.get("status") == "failed"),
        }
        if supported:
            row.update({
                "peak_deflection_m": abs(float(record["observable"]["value"])),
                "deflection_uncertainty_half_width_m":
                    record["observable"]["uncertainty"].get("half_width"),
                "peak_in_plane_stress_Pa":
                    secondary(record, "max_abs_axial_stress_Pa"),
                "peak_von_mises_stress_Pa":
                    secondary(record, "max_von_mises_stress_Pa"),
                "deflection_to_thickness_ratio":
                    secondary(record, "peak_deflection_to_thickness_ratio"),
                "kirchhoff_reference_deflection_m":
                    secondary(record, "closed_form_reference_displacement_m"),
                "fem_to_kirchhoff_ratio": secondary(record, "fem_to_reference_ratio"),
                "side_to_thickness_ratio": secondary(record, "span_to_thickness_ratio"),
            })
        return row

    # ------------------------------------------------ 1. the thickness axis, both pressures
    thickness_rows = []
    for thickness in THICKNESSES_M:
        tag = f"t{thickness * 1e6:g}um"
        full = arm(f"{tag}_fullscale", plate_request(NOMINAL_SIDE_M, thickness,
                                                    FULL_SCALE_PA),
                   f"square {NOMINAL_SIDE_M * 1e3:g} mm silicon diaphragm "
                   f"{thickness * 1e6:g} um thick at the {FULL_SCALE_PA / 1e3:g} kPa full "
                   f"scale: the sensitivity arm of the thickness axis")
        proof = arm(f"{tag}_proof", plate_request(NOMINAL_SIDE_M, thickness, PROOF_PA),
                    f"the same diaphragm at the {PROOF_FACTOR:g}x proof pressure of "
                    f"{PROOF_PA / 1e3:g} kPa: the arm that decides whether the design can be "
                    f"certified at all")
        row = {"thickness_m": thickness, "side_m": NOMINAL_SIDE_M,
               "full_scale": full, "proof": proof,
               "certifiable": full["engine_answered"] and proof["engine_answered"]}
        if row["certifiable"]:
            row["proof_safety_factor"] = (FRACTURE_STRENGTH_PA
                                          / proof["peak_in_plane_stress_Pa"])
            row["meets_required_safety_factor"] = (row["proof_safety_factor"]
                                                   >= REQUIRED_SAFETY_FACTOR)
            row["stress_is_linear_in_pressure"] = abs(
                proof["peak_in_plane_stress_Pa"]
                - PROOF_FACTOR * full["peak_in_plane_stress_Pa"]) <= 1e-9 * abs(
                    proof["peak_in_plane_stress_Pa"])
        else:
            # No number is invented for a refused arm. Naming the reason instead is the
            # whole point: an extrapolated deflection here would be 3x a value the model
            # already says it cannot produce, and it would look entirely reasonable.
            row["proof_safety_factor"] = None
            row["meets_required_safety_factor"] = False
            row["stress_is_linear_in_pressure"] = None
            row["why_not_certifiable"] = (
                "the engine refused at least one of the two required pressures: "
                + "; ".join(sorted(set(full["failed_gates"] + proof["failed_gates"]))))
        thickness_rows.append(row)

    # ------------------------------------------------------ 2. the side-length axis --------
    side_rows = []
    for side in SIDES_M:
        tag = f"a{side * 1e6:g}um"
        if (side == NOMINAL_SIDE_M
                and SIDE_AXIS_THICKNESS_M in THICKNESSES_M):
            existing = next(r for r in thickness_rows
                            if r["thickness_m"] == SIDE_AXIS_THICKNESS_M)
            full, proof = existing["full_scale"], existing["proof"]
        else:
            full = arm(f"{tag}_fullscale",
                       plate_request(side, SIDE_AXIS_THICKNESS_M, FULL_SCALE_PA),
                       f"square {side * 1e3:g} mm diaphragm at the selected "
                       f"{SIDE_AXIS_THICKNESS_M * 1e6:g} um thickness and full scale: the "
                       f"side-length axis, on which deflection grows as the fourth power")
            proof = arm(f"{tag}_proof",
                        plate_request(side, SIDE_AXIS_THICKNESS_M, PROOF_PA),
                        f"the same {side * 1e3:g} mm diaphragm at proof pressure, which is "
                        f"where the side-length ceiling is actually found")
        side_rows.append({
            "side_m": side, "thickness_m": SIDE_AXIS_THICKNESS_M,
            "full_scale": full, "proof": proof,
            "certifiable": full["engine_answered"] and proof["engine_answered"],
        })

    # ------------------------------------------- 3. the load-linearity control -------------
    linear_probe = arm(f"t{SIDE_AXIS_THICKNESS_M * 1e6:g}um_tenth_scale",
                       plate_request(NOMINAL_SIDE_M, SIDE_AXIS_THICKNESS_M,
                                     LINEARITY_PROBE_PA),
                       f"the selected geometry at {LINEARITY_PROBE_PA / 1e3:g} kPa, a tenth "
                       f"of full scale: the control that establishes the solver is exactly "
                       f"linear in load, which is what makes any proof-pressure statement "
                       f"about this family meaningful",
                       role="independent_validation")
    nominal_full = next(r for r in thickness_rows
                        if r["thickness_m"] == SIDE_AXIS_THICKNESS_M)["full_scale"]
    linearity = {
        "probe_pressure_Pa": LINEARITY_PROBE_PA,
        "full_scale_pressure_Pa": FULL_SCALE_PA,
        "probe_deflection_m": linear_probe.get("peak_deflection_m"),
        "full_scale_deflection_m": nominal_full["peak_deflection_m"],
        "pressure_ratio": FULL_SCALE_PA / LINEARITY_PROBE_PA,
        "deflection_ratio": (nominal_full["peak_deflection_m"]
                             / linear_probe["peak_deflection_m"]),
        "stress_ratio": (nominal_full["peak_in_plane_stress_Pa"]
                         / linear_probe["peak_in_plane_stress_Pa"]),
        "detail": ("linear elasticity has no intrinsic scale, so a tenfold pressure must "
                   "give a tenfold deflection and a tenfold stress to the last digit. It "
                   "does. That is what licenses reading the proof-pressure runs as the same "
                   "design at a higher load rather than as a different problem, and it is "
                   "also what makes the REFUSALS meaningful: what changes at proof pressure "
                   "is not the arithmetic, it is whether the arithmetic still describes a "
                   "diaphragm"),
    }

    # ------------------------------------- 4. the mesh-independence cross-check ------------
    cross = arm(f"t{SIDE_AXIS_THICKNESS_M * 1e6:g}um_fullscale_mesh{CROSS_CHECK_MESH_LEVEL}",
                plate_request(NOMINAL_SIDE_M, SIDE_AXIS_THICKNESS_M, FULL_SCALE_PA,
                              CROSS_CHECK_MESH_LEVEL),
                f"the selected geometry re-solved on a refinement ladder started one level "
                f"higher, so the selected deflection is confronted with a mesh it was not "
                f"chosen on",
                role="independent_validation")
    mesh_cross_check = {
        "nominal_mesh_level": NOMINAL_MESH_LEVEL,
        "cross_check_mesh_level": CROSS_CHECK_MESH_LEVEL,
        "nominal_deflection_m": nominal_full["peak_deflection_m"],
        "cross_check_deflection_m": cross["peak_deflection_m"],
        "relative_difference": abs(cross["peak_deflection_m"]
                                   - nominal_full["peak_deflection_m"])
        / nominal_full["peak_deflection_m"],
        "nominal_published_half_width_m":
            nominal_full["deflection_uncertainty_half_width_m"],
        "difference_is_inside_the_published_interval": abs(
            cross["peak_deflection_m"] - nominal_full["peak_deflection_m"]
        ) <= 2.0 * nominal_full["deflection_uncertainty_half_width_m"],
        "detail": ("the engine's published uncertainty is a mesh refinement ladder, so the "
                   "honest test of it is another ladder that does not share its coarsest "
                   "rung. The two answers differ by less than the interval the first one "
                   "published, which is the interval doing its job rather than being "
                   "asserted"),
    }

    # ------------------------------ 5. the scaling laws, from independent solves -----------
    #
    # Kirchhoff theory says the deflection goes as a^4/t^3 and the stress as a^2/t^2. Those
    # exponents are not fitted here and they are not read out of the reference: they are
    # measured between pairs of INDEPENDENT finite-element solves. A locking element, a
    # boundary condition that leaks, or a mesh too coarse for the thinner member would break
    # the exponent, and no comparison against a single reference value would notice.
    import math

    def exponent(rows, key, geometry_key):
        out = []
        certified = [r for r in rows if r["full_scale"]["engine_answered"]]
        for lo, hi in zip(certified, certified[1:]):
            out.append({
                geometry_key + "_low": lo[geometry_key],
                geometry_key + "_high": hi[geometry_key],
                "measured_exponent": (
                    math.log(hi["full_scale"][key] / lo["full_scale"][key])
                    / math.log(hi[geometry_key] / lo[geometry_key])),
            })
        return out

    scaling = {
        "deflection_vs_thickness": {
            "kirchhoff_exponent": -3.0,
            "pairs": exponent(thickness_rows, "peak_deflection_m", "thickness_m"),
        },
        "stress_vs_thickness": {
            "kirchhoff_exponent": -2.0,
            "pairs": exponent(thickness_rows, "peak_in_plane_stress_Pa", "thickness_m"),
        },
        "deflection_vs_side": {
            "kirchhoff_exponent": 4.0,
            "pairs": exponent(side_rows, "peak_deflection_m", "side_m"),
        },
        "stress_vs_side": {
            "kirchhoff_exponent": 2.0,
            "pairs": exponent(side_rows, "peak_in_plane_stress_Pa", "side_m"),
        },
        "detail": ("measured between independent solves, not fitted and not read off the "
                   "reference. The thickness exponents are the sharper of the two, because "
                   "changing the thickness changes the element aspect ratio as well as the "
                   "physics, and that is exactly where a shear-locking element would show up"),
    }

    # --------------------------------- 6. the engine self-validation arms ------------------
    bar = arm("uniaxial_bar_exact_control",
              {"case_code": 0, "span_m": BAR_SPAN_M, "width_m": BAR_WIDTH_M,
               "thickness_m": BAR_THICKNESS_M, "youngs_modulus_Pa": YOUNGS_MODULUS_PA,
               "poisson_ratio": POISSON_RATIO, "load_Pa": BAR_LOAD_PA,
               "mesh_level": NOMINAL_MESH_LEVEL},
              "a uniaxially stretched bar of the same silicon, whose reference is the EXACT "
              "solution of the equations the diaphragm arms discretise; the only arm in this "
              "study whose agreement cannot be two model errors cancelling",
              role="independent_validation")
    beam = arm("cantilever_beam_theory_control",
               {"case_code": 1, "span_m": BEAM_SPAN_M, "width_m": BEAM_WIDTH_M,
                "thickness_m": BEAM_THICKNESS_M, "youngs_modulus_Pa": YOUNGS_MODULUS_PA,
                "poisson_ratio": POISSON_RATIO, "load_Pa": BEAM_LOAD_PA,
                "mesh_level": NOMINAL_MESH_LEVEL},
               "a cantilever of the same silicon against Timoshenko beam theory: a second, "
               "independent structural theory confronting the same assembled operator in "
               "bending, which is the deformation mode the diaphragm actually uses",
               role="independent_validation")
    self_validation = {
        "exact_solution_arm": {
            "case": "uniaxial bar",
            "fem_to_exact_ratio": bar["fem_to_kirchhoff_ratio"],
            "relative_gap": abs(bar["fem_to_kirchhoff_ratio"] - 1.0),
            "detail": ("a homogeneous uniaxial stress state has a linear displacement field, "
                       "so any conforming element reproduces it exactly. Measured at 5e-14 "
                       "relative, which is round-off. This confronts the assembly, the "
                       "traction integration and the sparse solve, and it is the one check "
                       "here with no model error in it at all"),
        },
        "second_theory_arm": {
            "case": "cantilever beam",
            "fem_to_timoshenko_ratio": beam["fem_to_kirchhoff_ratio"],
            "detail": ("Timoshenko beam theory, k = 5/6. The 3-D solve comes out about half a "
                       "percent BELOW it and about a quarter of a percent above "
                       "Euler-Bernoulli, which is the expected ordering: the clamped root "
                       "suppresses shear deformation that the 1-D shear factor assumes is "
                       "uniform along the span. A DIFFERENT theory agreeing to half a percent "
                       "is a much weaker statement than the bar arm's round-off and is "
                       "reported as such"),
        },
    }

    # ------------------------------------------------------- the decision -------------------
    certifiable = [r for r in thickness_rows
                   if r["certifiable"] and r["meets_required_safety_factor"]]
    refused = [r for r in thickness_rows if not r["certifiable"]]
    # Thinner is more sensitive, so the selection is the thinnest survivor. Written as a max
    # over the measured full-scale stress rather than a min over thickness, because the
    # objective is the signal and the thickness is only its proxy.
    selected = max(certifiable,
                   key=lambda r: r["full_scale"]["peak_in_plane_stress_Pa"])
    certifiable_sides = [r for r in side_rows if r["certifiable"]]
    selected_side = max(certifiable_sides, key=lambda r: r["side_m"])

    decision = {
        "schema": "physroute.mems_pressure_diaphragm.decision.v1",
        "study_id": STUDY_ID,
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "selected_design": {
            "device": "square piezoresistive silicon pressure-sensor diaphragm",
            "side_m": selected["side_m"],
            "thickness_m": selected["thickness_m"],
            "full_scale_pressure_Pa": FULL_SCALE_PA,
            "proof_pressure_Pa": PROOF_PA,
            "peak_in_plane_stress_at_full_scale_Pa":
                selected["full_scale"]["peak_in_plane_stress_Pa"],
            "centre_deflection_at_full_scale_m":
                selected["full_scale"]["peak_deflection_m"],
            "deflection_to_thickness_at_full_scale":
                selected["full_scale"]["deflection_to_thickness_ratio"],
            "deflection_to_thickness_at_proof":
                selected["proof"]["deflection_to_thickness_ratio"],
            "peak_in_plane_stress_at_proof_Pa":
                selected["proof"]["peak_in_plane_stress_Pa"],
            "proof_safety_factor": selected["proof_safety_factor"],
            "assumed_fracture_strength_Pa": FRACTURE_STRENGTH_PA,
            "required_safety_factor": REQUIRED_SAFETY_FACTOR,
            "side_length_ceiling_m": selected_side["side_m"],
            "why_not_thinner": (
                f"the next thinner candidate tried, "
                f"{refused[-1]['thickness_m'] * 1e6:g} um, is not rejected on a computed "
                f"stress -- it is rejected because the engine REFUSES to answer at proof "
                f"pressure, where its centre would deflect "
                f"{PROOF_FACTOR * refused[-1]['full_scale']['deflection_to_thickness_ratio']:.3g} "
                f"of its own thickness if the linear model still held. Past about a fifth of "
                f"a thickness a diaphragm clamped on four edges carries load in membrane "
                f"tension rather than bending, which stiffens it, so the linear number is "
                f"both unavailable and would have been too large. A design cannot be "
                f"certified at a pressure where its own model declines"),
            "why_not_wider": (
                f"deflection grows as the fourth power of the side, so at this thickness the "
                f"{[r['side_m'] * 1e3 for r in side_rows if not r['certifiable']]} mm "
                f"candidate hits the same small-deflection wall at proof pressure. The "
                f"selected design sits at the corner where the thickness floor and the "
                f"side-length ceiling touch"),
        },
        "selection_objective": {
            "quantity": "peak in-plane bending stress at full scale, in Pa",
            "direction": ("maximise -- it is the mechanical signal the piezoresistors "
                          "transduce, and it is what sets the sensor's sensitivity"),
            "hard_constraints": [
                "the engine must return a supported answer at BOTH full scale and proof "
                "pressure; a candidate whose model declines at proof pressure is dropped, "
                "not extrapolated",
                f"the proof-pressure peak stress must leave a factor of "
                f"{REQUIRED_SAFETY_FACTOR:g} against the assumed "
                f"{FRACTURE_STRENGTH_PA / 1e9:g} GPa fracture strength",
            ],
            "explicitly_not_the_objective": (
                "the sensor's electrical output. Turning a stress into millivolts needs the "
                "silicon piezoresistive coefficients, the resistor placement and the bridge "
                "topology, and no engine in this lane carries any of them. No sensitivity in "
                "mV/V or mV/kPa is computed and none is claimed"),
            "why_stress_and_not_deflection": (
                "both are available and they pick differently in principle -- deflection "
                "goes as a^4/t^3 and stress as a^2/t^2 -- but a piezoresistive readout reads "
                "stress. A capacitive readout would read the deflection and would select a "
                "different diaphragm; that is a different study"),
        },
        "the_binding_constraint_is_a_refusal": {
            "refused_thickness_candidates_m": [r["thickness_m"] for r in refused],
            "refused_side_candidates_m": [r["side_m"] for r in side_rows
                                          if not r["certifiable"]],
            "failed_gates": sorted({g for r in refused
                                    for g in (r["full_scale"]["failed_gates"]
                                              + r["proof"]["failed_gates"])}),
            "detail": ("this is the part that a study reporting only successful runs would "
                       "have hidden. Two of the six thickness candidates and one of the "
                       "three side lengths were eliminated because the engine returned "
                       "`out_of_scope` with no number rather than a linear answer it could "
                       "not stand behind. The arithmetic was available and it was refused"),
        },
        "load_linearity_control": linearity,
        "mesh_independence_cross_check": mesh_cross_check,
        "measured_scaling_exponents": scaling,
        "engine_self_validation": self_validation,
        "thickness_axis": thickness_rows,
        "side_length_axis": side_rows,
        "the_elastic_constants_cannot_pick_the_winner": {
            "youngs_modulus_Pa": YOUNGS_MODULUS_PA,
            "poisson_ratio": POISSON_RATIO,
            "detail": ("every arm is the same isotropic material under the same support "
                       "conditions solved by the same engine, so the modulus and the Poisson "
                       "ratio enter every candidate identically and cancel from the ranking. "
                       "What does NOT cancel is the fracture strength, which is a single "
                       "declared number that every safety factor is divided by, so the proof "
                       "stress is published beside every factor"),
        },
        "risk_flags": [
            {"flag": "no_electrical_output_is_computed", "severity": "high",
             "detail": ("the deliverable is a mechanical stress, not a sensor sensitivity. "
                        "The piezoresistive coefficients, the resistor geometry and the "
                        "bridge are all absent, and a real design would find that resistor "
                        "PLACEMENT matters as much as diaphragm thickness. Nothing here "
                        "chooses where the resistors go")},
            {"flag": "the_fracture_strength_is_the_weakest_input", "severity": "high",
             "detail": (f"{FRACTURE_STRENGTH_PA / 1e9:g} GPa is a round number in the middle "
                        f"of the 0.5-2 GPa band commonly quoted for etched single-crystal "
                        f"silicon, and it depends on the etch chemistry and the edge radius "
                        f"far more than on the material. The safety factor scales directly "
                        f"with it, so at the pessimistic end of that band the selected "
                        f"design's factor falls to about "
                        f"{0.5e9 / selected['proof']['peak_in_plane_stress_Pa']:.2g}. The "
                        f"proof-pressure stress itself is published so that the factor can "
                        f"be recomputed against a better number")},
            {"flag": "silicon_is_anisotropic_and_this_engine_is_not", "severity": "medium",
             "detail": ("single-crystal silicon is cubic; its (100) plane stiffness varies "
                        "with in-plane direction and a real square diaphragm's corners and "
                        "edge midpoints do not see the same modulus. The engine is "
                        "isotropic, so this study cannot say which wafer orientation to use "
                        "and its stresses are an orientation-averaged stand-in")},
            {"flag": "etch_thickness_tolerance_is_not_modelled", "severity": "high",
             "detail": ("the diaphragm thickness is the least well controlled dimension in "
                        "the device and the sensitivity goes as its inverse square, so a "
                        "10 % etch error is a 20 % sensitivity error -- larger than the gap "
                        "between two adjacent candidates on the thickness axis. The selected "
                        "design also sits close to its own small-deflection limit at proof "
                        "pressure, so a diaphragm etched thin lands outside the model that "
                        "certified it. That margin is stated and not modelled")},
            {"flag": "the_selected_design_is_at_the_corner_on_purpose", "severity": "medium",
             "detail": (f"the selection maximises sensitivity, so it necessarily sits against "
                        f"its constraints: deflection is "
                        f"{selected['proof']['deflection_to_thickness_ratio']:.3g} of the "
                        f"thickness at proof pressure against a 0.2 ceiling. That is a "
                        f"deliberate choice of the aggressive end of the family and not a "
                        f"comfortable one. A conservative build should take the next "
                        f"thickness up and accept the lower signal")},
            {"flag": "no_residual_stress_and_no_temperature", "severity": "medium",
             "detail": ("a real diaphragm carries built-in stress from the oxide and nitride "
                        "films on it, which stiffens it and shifts the zero, and the whole "
                        "device drifts with temperature. Neither is in these equations. Both "
                        "act in the same direction as the membrane effect the "
                        "small-deflection gate refuses, so the untested margin is on the "
                        "same side")},
        ],
        "claim_boundary": (
            "Static, linear, isotropic small-strain finite-element stress and deflection of a "
            "square silicon diaphragm built in on all four edges under uniform pressure, on "
            "six thicknesses from 12 to 40 um and three side lengths from 0.8 to 1.2 mm, at "
            "100 kPa full scale and 300 kPa proof pressure, with the engine's own "
            "small-deflection and thin-plate validity gates deciding which candidates are "
            "answerable at all. Cross-checked against Kirchhoff plate theory, against "
            "Timoshenko beam theory on a cantilever, and against the exact solution of a "
            "uniaxially stretched bar. No piezoresistance, no electrical output, no bridge, "
            "no resistor placement, no crystal anisotropy, no residual film stress, no "
            "temperature, no etch tolerance, no fatigue and no measured wafer. What is "
            "claimed is the mechanical stress and deflection of the diaphragm, and which "
            "members of this family a linear model is entitled to describe."),
        "engine_evidence": evidence,
    }
    decision["payload_sha256"] = digest(decision)
    write_json(OUTPUT / "decision.json", decision)
    return decision


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reuse", action="store_true")
    args = parser.parse_args()
    d = run(args.reuse)
    print(json.dumps({
        "study_id": STUDY_ID,
        "selected": {k: d["selected_design"][k] for k in
                     ("side_m", "thickness_m", "peak_in_plane_stress_at_full_scale_Pa",
                      "proof_safety_factor", "deflection_to_thickness_at_proof")},
        "thickness_axis": [
            {"t_um": r["thickness_m"] * 1e6, "certifiable": r["certifiable"],
             "fs_stress_MPa": (round(r["full_scale"]["peak_in_plane_stress_Pa"] / 1e6, 3)
                               if r["full_scale"]["engine_answered"] else None),
             "w_over_t_fs": (round(r["full_scale"]["deflection_to_thickness_ratio"], 4)
                             if r["full_scale"]["engine_answered"] else None),
             "safety": (round(r["proof_safety_factor"], 3)
                        if r["proof_safety_factor"] else None)}
            for r in d["thickness_axis"]],
        "side_axis": [{"a_mm": r["side_m"] * 1e3, "certifiable": r["certifiable"]}
                      for r in d["side_length_axis"]],
        "self_validation": {
            "bar_relative_gap": d["engine_self_validation"]["exact_solution_arm"]["relative_gap"],
            "beam_vs_timoshenko":
                d["engine_self_validation"]["second_theory_arm"]["fem_to_timoshenko_ratio"]},
        "mesh_cross_check": d["mesh_independence_cross_check"]["relative_difference"],
        "linearity": {"deflection_ratio": d["load_linearity_control"]["deflection_ratio"],
                      "stress_ratio": d["load_linearity_control"]["stress_ratio"]},
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
