#!/usr/bin/env python3
"""Which metal, and which particle size, for a plasmonic refractive-index sensor.

THE DECISION
------------
A localized-surface-plasmon refractive-index sensor is a metal nanoparticle whose resonance
wavelength moves when the medium around it changes index. Two things are chosen here: the
METAL (gold or silver) and the particle DIAMETER. Everything downstream -- the spectrometer
band, the readout modality, the limit of detection -- follows from those two numbers.

THE OBJECTIVE, AND WHY IT IS NOT S/FWHM ALONE
----------------------------------------------
The quantity a sensor is judged on is the smallest index change it can resolve. For a
resonance of width W located against noise, the position of the peak can be located to
about sigma_lambda ~ W / SNR, so the resolvable index change is

    delta_n  ~  sigma_lambda / S  ~  W / (S * SNR),      S = d(lambda_peak) / d(n_host)

and the signal-to-noise ratio of a single particle is proportional to how strongly it
scatters, which is the efficiency Q. The objective maximised here is therefore

    FOM_LOD  =  S * Q_sca(peak) / W        [RIU^-1, larger is better]

and the conventional figure of merit FOM = S / W is carried alongside as an objective
VARIANT, not as the objective. That distinction is the whole shape of this study's answer:

  * on S/W alone, silver is monotone in size -- smaller is always better, all the way to
    the quasi-static limit -- so the optics ALONE cannot choose a diameter, exactly the
    situation `studies/sky_window_shield` reported for its fill factor. Reporting a winner
    there would be reporting the smallest number on the grid.
  * on S/W alone, GOLD does have an interior optimum, near 40-50 nm. So the flat silver
    landscape is a fact about silver and not an artifact of the objective -- the same
    objective produces an interior optimum for the other material.
  * on S*Q/W both metals have an interior optimum, because Q collapses as the particle
    shrinks (Q_sca ~ x^3 in the small-particle limit): the narrowing resonance stops paying
    for the vanishing signal.

WHAT THIS IS JUDGED AGAINST
---------------------------
Three external numbers, in decreasing order of how much weight they can carry.

1. THE EXACT CYLINDRICAL-HARMONIC SERIES. Every engine record retains the exact 2-D Mie
   spectrum computed at the same permittivity, so the entire candidate table can be rebuilt
   from closed form and the ranking compared. This is not a benchmark; it is the exact
   solution of the equations the FDTD discretizes, and it costs nothing.

2. THE QUASI-STATIC FROHLICH LIMIT. As the diameter goes to zero the resonance of a 2-D
   cylinder must approach the wavelength where Re(eps) = -n_host^2, and the sensitivity
   must approach d(lambda_Frohlich)/d(n_host). Both are computed from the same Rakic
   permittivity by a code path that touches neither the FDTD nor the series. Silver obeys
   it; gold does NOT, and the discrepancy is itself the result -- see below.

   The same code path, run with the SPHERE shape factor (Re(eps) = -2 n_host^2), puts the
   pole at 512.7 nm for gold in water and 405.9 nm for silver. Those are the two most
   widely quoted colloid resonances in the whole field -- "gold nanospheres absorb at
   520 nm", "silver nanospheres at 400 nm" -- so the permittivity this study rests on is
   confronted with published numbers even though the geometry is not. The cylinder pole
   sits 43 nm to the blue of each, and that offset is geometry, not error.

3. PUBLISHED SENSITIVITIES, ~60-200 nm/RIU for quasi-spherical gold and silver particles
   and several hundred for rods and stars. This is REMEMBERED literature. There is no web
   access here and no copy of any of those papers in this repository, so it is recorded as
   an order-of-magnitude context check and is not allowed to decide anything.

THE ENGINE'S OWN LADDER IS AN AXIS TOO
---------------------------------------
The extinction PEAK moves about 1.3 % across the engine's three resolution rungs and the
long-wavelength half width by tens of percent, against a sensing shift of only about 10 nm.
Assuming that away would be exactly the mistake this lane keeps finding, so the entire
ranking is rebuilt on EVERY rung. Most of the peak error cancels in the difference between
the two host indices -- same particle, same grid -- and the size of that cancellation is
published rather than asserted. If the rungs disagree about the winner, or if the winner's
margin is narrower than its own ladder spread, a high-severity risk flag says so.

THE GOLD ANOMALY IS A RESULT, NOT AN ERROR
-------------------------------------------
Silver's extinction peak converges to the electrostatic pole: at 15 nm the series puts it at
365.7 nm against a Frohlich wavelength of 362.6 nm, 0.9 % away. Gold's does not: at 10 nm
the peak is at 486.1 nm against a Frohlich wavelength of 469.7 nm, 16 nm away, and the gap
does not close as the particle shrinks. The cause is gold's interband absorption edge, which
sits right on top of the pole and is large and strongly dispersive there: the maximum of
Im(alpha) is dragged to the red of the maximum of |alpha|. That is also why gold has no
interior extinction maximum at all in a low-index host, which the engine refuses as out of
envelope rather than reporting a window edge as a resonance. The consequence shows up in the
(1.000 -> 1.333) host pair below: gold at 30, 40, 60, 80 and 100 nm is REFUSED in air and
only 140 and 200 nm survive, so on this geometry gold is not usable as a gas-phase index
sensor at all below about 140 nm -- there is no resonance to track. Silver has an interior
maximum at every diameter and every host index; what limits silver instead is convergence,
and the engine's own `resolution_refinement_converged` gate refuses the 30 nm silver
particle at 450/675/900 px/um, where the peak still moves 2.8 % across the ladder. The
small-diameter boundary of this study is therefore set by the engine, not by the grid, and
the refusals are retained rather than deleted.

WHAT IS SWEPT, AND WHY ALL OF IT
---------------------------------
This lane has three times shipped an answer that was set by a constant nobody varied. Seven
things could each have decided this one, so all seven are axes:

  host index pair   (1.333 -> 1.45), (1.000 -> 1.333), (1.333 -> 1.400)
  material          gold and silver, the whole grid for each
  polarisation      E in the plane and E along the axis; the axial case has no plasmon and
                    the engine must refuse it, which is the polarisation convention made
                    operational rather than asserted
  resolution        the base rung raised by 1.25x at the leading candidates
  PML and padding   the nominal small cell against a cell with both enlarged
  scan window       the nominal window against a wider one, which is what would expose a
                    "resonance" that was really a window edge
  the objective     S*Q_sca/W, S*Q_ext/W and S/W -- because the readout modality (dark-field
                    single particle vs ensemble absorbance) is itself an unstated constant,
                    and it moves the answer

WHAT IS NOT CLAIMED
-------------------
This is a 2-D infinite cylinder, not a sphere and not a rod. Its quasi-static condition is
Re(eps) = -n_h^2 rather than the -2 n_h^2 of a sphere, so its resonance sits blue of a
colloidal sphere's and no wavelength here is a prediction for one. There is no substrate,
no dimer and no ensemble average. The near-field enhancement the engine publishes is NOT
used for anything: it moved by 50 % across the engine's own resolution ladder while the
resonance position moved by 0.6 %, and a study that took a decision from it would be taking
it from the grid.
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

from contract import digest, stable_bytes, verify    # noqa: E402
from engines import ENGINES                        # noqa: E402
from lane import run_one                             # noqa: E402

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


STUDY_ID = _cfg("STUDY_ID", "lspr_index_sensor")
ENGINE = _cfg("ENGINE", "meep_lspr_cylinder")
WORKER_TIMEOUT_S = _cfg("WORKER_TIMEOUT_S", 5400.0)

# --------------------------------------------------------------------------- the candidates
MATERIAL_CODE = _cfg("MATERIAL_CODE", {"gold": 0, "silver": 1})
# Scan windows wide enough to contain the resonance AND its long-wavelength half width for
# every diameter on the grid. Gold's is redder because gold's resonance is redder and much
# broader; silver's stops at 800 nm because nothing of silver's dipolar resonance lives past
# it. The window is itself swept (WIDE_WINDOW_NM below).
WINDOW_NM = _cfg("WINDOW_NM", {"gold": (380.0, 950.0), "silver": (300.0, 800.0)})
WIDE_WINDOW_NM = _cfg("WIDE_WINDOW_NM", {"gold": (330.0, 1100.0), "silver": (280.0, 950.0)})
DIAMETERS_NM = _cfg("DIAMETERS_NM", (30.0, 40.0, 60.0, 80.0, 100.0, 140.0, 200.0))

# --------------------------------------------------------------------------- the constants
NOMINAL_HOST_PAIR = _cfg("NOMINAL_HOST_PAIR", (1.333, 1.45))          # water to a concentrated sugar solution
ALTERNATIVE_HOST_PAIRS = _cfg("ALTERNATIVE_HOST_PAIRS", ((1.0, 1.333), (1.333, 1.40)))
NOMINAL_PML_UM, NOMINAL_PAD_UM = 0.25, 0.15
WIDE_PML_UM, WIDE_PAD_UM = 0.40, 0.30
# The engine refuses a run with fewer than 12 pixels across the diameter. 13 is asked for
# here so that the smallest particles are not sitting exactly on the engine's own gate.
PIXELS_ACROSS_DIAMETER = _cfg("PIXELS_ACROSS_DIAMETER", 13.0)
RESOLUTION_FLOOR = _cfg("RESOLUTION_FLOOR", 200)
RESOLUTION_STEP = _cfg("RESOLUTION_STEP", 50)
RESOLUTION_BUMP = _cfg("RESOLUTION_BUMP", 1.25)                      # the resolution axis
# The first gold-200 run was only 41.0% away from the exact-series sensitivity at its
# published (finest) rung.  A targeted 250 px/um base rerun reduced that gap to 6.5%.
# Apply the same refinement to the paired silver candidate so the diameter comparison has
# one declared numerical rule rather than a material-specific exception.
TARGETED_BASE_RESOLUTION = _cfg("TARGETED_BASE_RESOLUTION", {200.0: 250})

# The leading candidates, fixed BEFORE the FDTD ran, from the exact series' own landscape.
# Naming them in advance is what makes the request list static and the sweep shardable; it
# also stops the sweep axes from being chosen after seeing the answer.
FOCUS = _cfg("FOCUS", (("silver", 40.0), ("silver", 30.0), ("silver", 100.0), ("gold", 60.0)))
POLARISATION_CONTROLS = _cfg("POLARISATION_CONTROLS", (("silver", 40.0), ("silver", 100.0), ("gold", 60.0), ("gold", 140.0)))
BOUNDARY_TARGETS = _cfg("BOUNDARY_TARGETS", (("silver", 40.0), ("silver", 100.0), ("gold", 60.0)))
WINDOW_TARGETS = _cfg("WINDOW_TARGETS", (("silver", 40.0), ("gold", 60.0)))
RESOLUTION_TARGETS = _cfg("RESOLUTION_TARGETS", (("silver", 40.0), ("silver", 100.0), ("gold", 60.0)))
THREE_POINT_TARGETS = _cfg("THREE_POINT_TARGETS", (("silver", 40.0), ("gold", 60.0)))

OBJECTIVES = _cfg("OBJECTIVES", ("S*Qsca/W", "S*Qext/W", "S/W"))
PRIMARY_OBJECTIVE = _cfg("PRIMARY_OBJECTIVE", "S*Qsca/W")

# Remembered literature, unverified. Never allowed to decide anything.
PUBLISHED_SENSITIVITY_RANGE_NM_PER_RIU = _cfg("PUBLISHED_SENSITIVITY_RANGE_NM_PER_RIU", (60.0, 200.0))
PUBLISHED_SENSITIVITY_SOURCE = (
    _cfg("PUBLISHED_SENSITIVITY_SOURCE", "UNVERIFIED remembered literature: bulk refractive-index sensitivities quoted for "
    "quasi-spherical gold and silver nanoparticles are of order 60-200 nm/RIU, with "
    "anisotropic shapes (rods, stars, shells) reaching several hundred. There is no web "
    "access in this environment and no copy of any such paper in this repository, so this "
    "range is an order-of-magnitude context check only. Nothing in the decision depends on "
    "it; the decisive external comparisons are the exact series and the quasi-static "
    "Frohlich limit, both of which are recomputed from the retained records.")
)


def base_resolution(diameter_nm: float) -> int:
    """Enough pixels across the particle that the engine's own staircase gate is satisfied
    at the COARSEST rung, rounded up to a round number."""
    needed = PIXELS_ACROSS_DIAMETER / (diameter_nm / 1000.0)
    stepped = RESOLUTION_STEP * math.ceil(needed / RESOLUTION_STEP)
    base = int(max(RESOLUTION_FLOOR, stepped))
    for target_diameter, target_resolution in TARGETED_BASE_RESOLUTION.items():
        if math.isclose(diameter_nm, target_diameter, rel_tol=0.0, abs_tol=1e-12):
            return max(base, target_resolution)
    return base


def supplied_params(material: str, diameter_nm: float, host: float, *,
                    polarisation: int = 0, resolution: int | None = None,
                    pml_um: float = NOMINAL_PML_UM, pad_um: float = NOMINAL_PAD_UM,
                    window: tuple[float, float] | None = None) -> dict[str, Any]:
    lo, hi = window if window is not None else WINDOW_NM[material]
    return {
        "material_code": MATERIAL_CODE[material],
        "diameter_nm": diameter_nm,
        "host_refractive_index": host,
        "polarisation_code": polarisation,
        "wavelength_min_nm": lo,
        "wavelength_max_nm": hi,
        "resolution_pixels_per_um": resolution or base_resolution(diameter_nm),
        "pml_thickness_um": pml_um,
        "monitor_padding_um": pad_um,
    }


def case_id(tag: str, material: str, diameter_nm: float, host: float) -> str:
    return f"{tag}__{material}_{diameter_nm:.0f}nm__n{host:.3f}"


def all_requests() -> list[tuple[str, dict[str, Any], str]]:
    """Every engine request this study makes, as (case_id, supplied, axis).

    A pure function of the constants above, evaluated before anything runs. Both the
    pipeline and the verifier build the same list, so the verifier never has to trust a
    filename or a case label to find the record for a physical configuration.
    """
    out: list[tuple[str, dict[str, Any], str]] = []
    seen: set[str] = set()

    def add(tag, material, diameter, host, axis, **kw):
        cid = case_id(tag, material, diameter, host)
        if cid in seen:
            return
        seen.add(cid)
        out.append((cid, supplied_params(material, diameter, host, **kw), axis))

    hosts = {NOMINAL_HOST_PAIR[0], NOMINAL_HOST_PAIR[1]}
    for pair in ALTERNATIVE_HOST_PAIRS:
        hosts.update(pair)
    # the full grid at the nominal-pair indices, and the alternative-pair indices too
    for material in MATERIAL_CODE:
        for diameter in DIAMETERS_NM:
            for host in sorted(hosts):
                if host in (1.40,) and (material, diameter) not in THREE_POINT_TARGETS:
                    continue
                axis = ("grid" if host in NOMINAL_HOST_PAIR else "host_pair")
                add("grid", material, diameter, host, axis)
    for material, diameter in POLARISATION_CONTROLS:
        for host in NOMINAL_HOST_PAIR:
            add("axialE", material, diameter, host, "polarisation", polarisation=1)
    for material, diameter in RESOLUTION_TARGETS:
        bumped = int(RESOLUTION_STEP * math.ceil(
            RESOLUTION_BUMP * base_resolution(diameter) / RESOLUTION_STEP))
        for host in NOMINAL_HOST_PAIR:
            add("finer", material, diameter, host, "resolution", resolution=bumped)
    for material, diameter in BOUNDARY_TARGETS:
        for host in NOMINAL_HOST_PAIR:
            add("widecell", material, diameter, host, "boundaries",
                pml_um=WIDE_PML_UM, pad_um=WIDE_PAD_UM)
    for material, diameter in WINDOW_TARGETS:
        for host in NOMINAL_HOST_PAIR:
            add("widewindow", material, diameter, host, "window",
                window=WIDE_WINDOW_NM[material])
    return out


# ------------------------------------------------------------------------------- plumbing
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


CURRENT_MODEL_EXCLUSIONS = tuple(ENGINES[ENGINE]["exclusions"])
REQUIRED_SUPPORTED_SECONDARIES = _cfg("REQUIRED_SUPPORTED_SECONDARIES", {
    "exact_series_extinction_peak_wavelength_nm",
    "q_extinction_at_peak",
    "q_scattering_at_peak",
    "q_absorption_at_peak",
    "extinction_linewidth_nm",
    "extinction_red_half_width_nm",
    "exact_series_red_half_width_nm",
    "quasistatic_frohlich_wavelength_nm",
    "quasistatic_sphere_frohlich_wavelength_nm",
    "near_field_intensity_enhancement_at_peak",
})


def reusable(engine: str, case: str, supplied: dict[str, Any]):
    for path in sorted(RECORDS.glob(f"{engine}__{case}__*.json")):
        try:
            envelope = json.loads(path.read_text(encoding="utf-8"))
            record = envelope["record"]
            if record.get("request", {}).get("supplied") != supplied:
                continue
            if tuple((record.get("model_validity") or {}).get("exclusions", [])) != CURRENT_MODEL_EXCLUSIONS:
                continue
            if record.get("verdict") == "supported":
                names = {item.get("name") for item in record.get("secondary_observables", [])}
                if not REQUIRED_SUPPORTED_SECONDARIES <= names:
                    continue
            if not verify(record):
                continue
            return record, path
        except (KeyError, TypeError, ValueError, OSError):
            continue
    return None


def execute(case: str, supplied: dict[str, Any], *, reuse: bool):
    """Run one engine request, or reuse a retained record for the same supplied params.

    Unlike most studies here this one accepts a NON-`supported` verdict as a legitimate
    result: an axial-polarisation run, or a small gold particle in vacuum, is refused by the
    engine's interior-resonance gate and that refusal is the evidence the study wants. What
    is never accepted is a crash.
    """
    if reuse:
        cached = reusable(ENGINE, case, supplied)
        if cached is not None:
            return cached[0], cached[1], True
    record = run_one(ENGINE, supplied, timeout=WORKER_TIMEOUT_S)
    if record.get("verdict") not in ("supported", "out_of_scope", "inconclusive"):
        raise RuntimeError(f"{ENGINE}/{case}: {record.get('verdict')} "
                           f"({record.get('verdict_reason')})")
    record.pop("duration_seconds", None)
    path = RECORDS / f"{ENGINE}__{case}__{record['result_sha256']}.json"
    write_json(path, {
        "schema": f"physroute.{STUDY_ID}.record.v1",
        "study_id": STUDY_ID, "case_id": case, "engine": ENGINE,
        "record": record, "record_sha256": record["result_sha256"],
        "request_sha256": record["request_sha256"],
    })
    return record, path, False


# ------------------------------------------------------------------- reading a record back
def read_point(record: dict[str, Any]) -> dict[str, Any] | None:
    """Everything the sensor arithmetic needs from one engine record, or None if the engine
    refused. The exact-series numbers travel beside the FDTD ones so that the whole table
    can be rebuilt from closed form."""
    if record.get("verdict") != "supported":
        return None
    observable = record.get("observable") or {}
    peak = observable.get("value")
    red = secondary(record, "extinction_red_half_width_nm")
    if peak is None or red is None:
        return None
    return {
        "peak_nm": float(peak),
        "linewidth_nm": 2.0 * float(red),
        "q_sca": float(secondary(record, "q_scattering_at_peak")),
        "q_ext": float(secondary(record, "q_extinction_at_peak")),
        "exact_peak_nm": float(secondary(record, "exact_series_extinction_peak_wavelength_nm")),
        "exact_linewidth_nm": (2.0 * float(secondary(record, "exact_series_red_half_width_nm"))
                               if secondary(record, "exact_series_red_half_width_nm")
                               is not None else None),
        "frohlich_nm": secondary(record, "quasistatic_frohlich_wavelength_nm"),
        "sphere_frohlich_nm": secondary(record,
                                        "quasistatic_sphere_frohlich_wavelength_nm"),
        "near_field": secondary(record, "near_field_intensity_enhancement_at_peak"),
        # the whole ladder, because the sensor arithmetic has to be redone rung by rung: the
        # peak wavelength moves by 1.3 % across this engine's ladder, which is a tenth of a
        # sensing shift, and the only way to know whether that overturns the ranking is to
        # rank at every rung
        "ladder": list((record.get("diagnostics") or {}).get("resolution_ladder", [])),
        "ladder_peaks": [r["extinction_peak_wavelength_nm"]
                         for r in (record.get("diagnostics") or {})
                         .get("resolution_ladder", [])],
        "ladder_near_field": [r["near_field_intensity_enhancement"]
                              for r in (record.get("diagnostics") or {})
                              .get("resolution_ladder", [])],
        "half_width_uncertainty_nm": (observable.get("uncertainty") or {}).get("half_width"),
    }


def score(low: dict[str, Any], high: dict[str, Any], pair: tuple[float, float],
          objective: str, exact: bool = False) -> dict[str, Any]:
    """Sensitivity, linewidth and figure of merit from a pair of host indices.

    `exact` rebuilds the identical arithmetic from the exact series carried in the same two
    records, which is how the ranking is checked without re-running anything.
    """
    key_peak = "exact_peak_nm" if exact else "peak_nm"
    key_width = "exact_linewidth_nm" if exact else "linewidth_nm"
    if low is None or high is None:
        return {"admissible": False, "reason": "the engine refused one of the two hosts"}
    if low.get(key_width) is None or high.get(key_width) is None:
        return {"admissible": False, "reason": "no linewidth inside the scan window"}
    sensitivity = (high[key_peak] - low[key_peak]) / (pair[1] - pair[0])
    width = low[key_width]
    signal = {"S*Qsca/W": low["q_sca"], "S*Qext/W": low["q_ext"], "S/W": 1.0}[objective]
    return {
        "admissible": sensitivity > 0.0,
        "reason": ("" if sensitivity > 0.0 else
                   "the resonance moves BLUE as the host index rises, which a plasmon "
                   "cannot do; this is a mode crossing, not a sensitivity"),
        "sensitivity_nm_per_riu": sensitivity,
        "linewidth_nm": width,
        "signal_efficiency": signal,
        "figure_of_merit_per_riu": sensitivity * signal / width,
        "resonance_wavelength_nm": low[key_peak],
    }


SIGNAL_KEY = _cfg("SIGNAL_KEY", {"S*Qsca/W": "scattering_efficiency_at_peak",
              "S*Qext/W": "extinction_efficiency_at_peak"})


def rung_score(low, high, pair, objective, k):
    """The identical arithmetic, redone on ONE rung of the engine's resolution ladder.

    The engine publishes the finest rung as its observable, so rung -1 must reproduce
    `score` exactly; the coarser rungs are what say whether the decision survives its own
    discretization.
    """
    if low is None or high is None:
        return None
    try:
        a, b = low["ladder"][k], high["ladder"][k]
    except (IndexError, KeyError, TypeError):
        return None
    if a.get("red_half_width_nm") is None or b.get("red_half_width_nm") is None:
        return None
    sensitivity = ((b["extinction_peak_wavelength_nm"] - a["extinction_peak_wavelength_nm"])
                   / (pair[1] - pair[0]))
    width = 2.0 * a["red_half_width_nm"]
    signal = 1.0 if objective == "S/W" else a[SIGNAL_KEY[objective]]
    return {"admissible": sensitivity > 0.0, "resolution": a["resolution"],
            "sensitivity_nm_per_riu": sensitivity, "linewidth_nm": width,
            "signal_efficiency": signal,
            "figure_of_merit_per_riu": sensitivity * signal / width}


def rank(table: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ok = [row for row in table if row["scored"]["admissible"]]
    return sorted(ok, key=lambda r: -r["scored"]["figure_of_merit_per_riu"])


# --------------------------------------------------------------------------------- the run
def run(reuse: bool) -> dict[str, Any]:
    evidence: list[dict[str, Any]] = []
    seen_evidence: set[str] = set()
    points: dict[str, dict[str, Any] | None] = {}
    verdicts: dict[str, str] = {}
    gate_failures: dict[str, list[str]] = {}

    for cid, supplied, axis in all_requests():
        record, path, reused = execute(cid, supplied, reuse=reuse)
        points[cid] = read_point(record)
        verdicts[cid] = record.get("verdict")
        gate_failures[cid] = [g["name"] for g in record.get("gates", [])
                              if g["status"] == "failed"]
        key = str(path)
        if key not in seen_evidence:
            seen_evidence.add(key)
            evidence.append({
                "case_id": cid, "engine": ENGINE, "engine_id": ENGINE,
                "role": "decision_path" if axis in ("grid", "host_pair")
                        else "independent_validation" if axis in ("resolution", "boundaries",
                                                                  "window")
                        else "negative_control",
                "axis": axis,
                "record_path": str(path.relative_to(HERE)),
                "record_sha256": record["result_sha256"],
                "record_file_sha256": file_sha256(path),
                "sha256": file_sha256(path),
                "solver_version": record["engine"]["version"],
                "verdict": record["verdict"],
                "gate_summary": record.get("gate_summary"),
                "reused": reused,
                "application_relevance": (
                    "one extinction spectrum of the candidate particle in one host index; "
                    "the sensor arithmetic is built entirely from these"),
            })

    def point(tag, material, diameter, host):
        return points.get(case_id(tag, material, diameter, host))

    def build_table(pair, objective, tag="grid", exact=False):
        table = []
        for material in sorted(MATERIAL_CODE):
            for diameter in DIAMETERS_NM:
                low = point(tag, material, diameter, pair[0])
                high = point(tag, material, diameter, pair[1])
                # the ladder is the FDTD's own discretization, so it is attached only to the
                # FDTD table; carrying it beside exact-series numbers would invite reading it
                # as the series' error, which the series does not have
                rungs = ([] if exact else
                         [rung_score(low, high, pair, objective, k) for k in range(3)])
                fom = [r["figure_of_merit_per_riu"] for r in rungs if r]
                table.append({
                    "material": material, "diameter_nm": diameter,
                    "base_resolution_pixels_per_um": base_resolution(diameter),
                    "scored": score(low, high, pair, objective, exact=exact),
                    "engine_refused_low_host": low is None,
                    "engine_refused_high_host": high is None,
                    "across_the_resolution_ladder": {
                        "rungs": rungs,
                        "sensitivity_nm_per_riu": [r["sensitivity_nm_per_riu"]
                                                   for r in rungs if r],
                        "linewidth_nm": [r["linewidth_nm"] for r in rungs if r],
                        "figure_of_merit_per_riu": fom,
                        "figure_of_merit_relative_spread": ((max(fom) - min(fom)) / max(fom)
                                                            if fom else None),
                    },
                })
        return table

    nominal_table = build_table(NOMINAL_HOST_PAIR, PRIMARY_OBJECTIVE)
    nominal_rank = rank(nominal_table)
    if not nominal_rank:
        raise RuntimeError("no admissible candidate at the nominal host pair")
    winner = nominal_rank[0]

    exact_table = build_table(NOMINAL_HOST_PAIR, PRIMARY_OBJECTIVE, exact=True)
    exact_rank = rank(exact_table)

    # ------------------------------------- does the engine's own ladder overturn the answer?
    # The extinction peak moves by about 1.3 % across this engine's three rungs, which is a
    # tenth of a sensing shift, and the long-wavelength half width moves by tens of percent.
    # Neither number is small, so the ranking is rebuilt on every rung. Most of the peak
    # error cancels between the two host indices -- it is the same particle on the same grid
    # -- and the measurement of how much cancels is this table.
    rung_rankings = []
    for k in range(3):
        rows = []
        for material in sorted(MATERIAL_CODE):
            for diameter in DIAMETERS_NM:
                s = rung_score(point("grid", material, diameter, NOMINAL_HOST_PAIR[0]),
                               point("grid", material, diameter, NOMINAL_HOST_PAIR[1]),
                               NOMINAL_HOST_PAIR, PRIMARY_OBJECTIVE, k)
                if s and s["admissible"]:
                    rows.append({"material": material, "diameter_nm": diameter, **s})
        rows.sort(key=lambda r: -r["figure_of_merit_per_riu"])
        rung_rankings.append({
            "rung": k,
            "resolution_multiplier": (1.0, 1.5, 2.0)[k],
            "selected": ({"material": rows[0]["material"],
                          "diameter_nm": rows[0]["diameter_nm"]} if rows else None),
            "admissible_count": len(rows),
            "ordering": [(r["material"], r["diameter_nm"]) for r in rows],
            "rows": rows,
        })
    finest = rung_rankings[-1]["selected"]
    ladder_stable = all(r["selected"] == finest for r in rung_rankings)

    # -------------------------------------------------------------------- objective variant
    objective_variants = {}
    for objective in OBJECTIVES:
        ordered = rank(build_table(NOMINAL_HOST_PAIR, objective))
        objective_variants[objective] = {
            "selected": {"material": ordered[0]["material"],
                         "diameter_nm": ordered[0]["diameter_nm"]} if ordered else None,
            "changes_the_material": bool(ordered) and ordered[0]["material"] != winner["material"],
            "changes_the_diameter": bool(ordered) and ordered[0]["diameter_nm"] != winner["diameter_nm"],
            "ordering": [{"material": r["material"], "diameter_nm": r["diameter_nm"],
                          "figure_of_merit_per_riu": r["scored"]["figure_of_merit_per_riu"]}
                         for r in ordered],
        }
    # Is the S/W landscape monotone in size for each material? This is the sky_window_shield
    # question: an objective with no interior optimum cannot select anything.
    monotone = {}
    for material in sorted(MATERIAL_CODE):
        for objective in OBJECTIVES:
            rows = [r for r in build_table(NOMINAL_HOST_PAIR, objective)
                    if r["material"] == material and r["scored"]["admissible"]]
            rows.sort(key=lambda r: r["diameter_nm"])
            values = [r["scored"]["figure_of_merit_per_riu"] for r in rows]
            best = max(range(len(values)), key=lambda i: values[i]) if values else None
            monotone[f"{material}|{objective}"] = {
                "diameters_nm": [r["diameter_nm"] for r in rows],
                "figure_of_merit_per_riu": values,
                "argmax_diameter_nm": rows[best]["diameter_nm"] if best is not None else None,
                "optimum_is_interior": (best is not None and 0 < best < len(values) - 1),
            }

    # ------------------------------------------------------------------------ host-pair axis
    host_pair_sweep = {}
    for pair in (NOMINAL_HOST_PAIR,) + ALTERNATIVE_HOST_PAIRS:
        tag = "grid"
        ordered = rank(build_table(pair, PRIMARY_OBJECTIVE, tag=tag))
        host_pair_sweep[f"{pair[0]}->{pair[1]}"] = {
            "selected": {"material": ordered[0]["material"],
                         "diameter_nm": ordered[0]["diameter_nm"]} if ordered else None,
            "admissible_count": len(ordered),
            "changes_the_selection": (not ordered
                                      or ordered[0]["material"] != winner["material"]
                                      or ordered[0]["diameter_nm"] != winner["diameter_nm"]),
            "refused_candidates": [
                {"material": r["material"], "diameter_nm": r["diameter_nm"],
                 "reason": r["scored"].get("reason", "")}
                for r in build_table(pair, PRIMARY_OBJECTIVE, tag=tag)
                if not r["scored"]["admissible"]],
        }

    # --------------------------------------------------------------- linearity of the shift
    three_point = []
    for material, diameter in THREE_POINT_TARGETS:
        a = point("grid", material, diameter, 1.333)
        b = point("grid", material, diameter, 1.40)
        c = point("grid", material, diameter, 1.45)
        if not (a and b and c):
            three_point.append({"material": material, "diameter_nm": diameter,
                                "available": False})
            continue
        s_low = (b["peak_nm"] - a["peak_nm"]) / (1.40 - 1.333)
        s_high = (c["peak_nm"] - b["peak_nm"]) / (1.45 - 1.40)
        s_full = (c["peak_nm"] - a["peak_nm"]) / (1.45 - 1.333)
        three_point.append({
            "material": material, "diameter_nm": diameter, "available": True,
            "sensitivity_1p333_to_1p40_nm_per_riu": s_low,
            "sensitivity_1p40_to_1p45_nm_per_riu": s_high,
            "sensitivity_1p333_to_1p45_nm_per_riu": s_full,
            "curvature_relative": abs(s_high - s_low) / abs(s_full),
        })

    # ------------------------------------------------------------------- polarisation axis
    polarisation_control = []
    for material, diameter in POLARISATION_CONTROLS:
        for host in NOMINAL_HOST_PAIR:
            cid = case_id("axialE", material, diameter, host)
            polarisation_control.append({
                "material": material, "diameter_nm": diameter, "host_refractive_index": host,
                "verdict": verdicts.get(cid),
                "failed_gates": gate_failures.get(cid, []),
                "produced_a_resonance": points.get(cid) is not None,
            })

    # -------------------------------------------------------- numerical-constant sweeps
    def variant_rows(tag, targets):
        rows = []
        for material, diameter in targets:
            low = point(tag, material, diameter, NOMINAL_HOST_PAIR[0])
            high = point(tag, material, diameter, NOMINAL_HOST_PAIR[1])
            base_low = point("grid", material, diameter, NOMINAL_HOST_PAIR[0])
            base_high = point("grid", material, diameter, NOMINAL_HOST_PAIR[1])
            variant = score(low, high, NOMINAL_HOST_PAIR, PRIMARY_OBJECTIVE)
            nominal = score(base_low, base_high, NOMINAL_HOST_PAIR, PRIMARY_OBJECTIVE)
            row = {"material": material, "diameter_nm": diameter,
                   "nominal": nominal, "variant": variant}
            if variant.get("admissible") and nominal.get("admissible"):
                row["sensitivity_shift_nm_per_riu"] = (
                    variant["sensitivity_nm_per_riu"] - nominal["sensitivity_nm_per_riu"])
                row["figure_of_merit_relative_change"] = (
                    variant["figure_of_merit_per_riu"] / nominal["figure_of_merit_per_riu"] - 1.0)
                row["peak_shift_nm"] = variant["resonance_wavelength_nm"] - \
                    nominal["resonance_wavelength_nm"]
            rows.append(row)
        return rows

    resolution_sweep = variant_rows("finer", RESOLUTION_TARGETS)
    boundary_sweep = variant_rows("widecell", BOUNDARY_TARGETS)
    window_sweep = variant_rows("widewindow", WINDOW_TARGETS)

    # ----------------------------------------------------------- the quasi-static anchor
    # The anchor is the d -> 0 limit, so it is evaluated at the SMALLEST diameter on the grid
    # for which the engine produced a resonance at both host indices. Pinning it to
    # DIAMETERS_NM[0] unconditionally would have silently dropped a whole material the moment
    # its smallest particle fell outside the envelope.
    frohlich = []
    for material in sorted(MATERIAL_CODE):
        low = high = None
        chosen = None
        for diameter in DIAMETERS_NM:
            low = point("grid", material, diameter, NOMINAL_HOST_PAIR[0])
            high = point("grid", material, diameter, NOMINAL_HOST_PAIR[1])
            if low and high:
                chosen = diameter
                break
        if chosen is None:
            continue
        s_quasi = ((high["frohlich_nm"] - low["frohlich_nm"])
                   / (NOMINAL_HOST_PAIR[1] - NOMINAL_HOST_PAIR[0]))
        measured = score(low, high, NOMINAL_HOST_PAIR, PRIMARY_OBJECTIVE)
        frohlich.append({
            "material": material,
            "smallest_diameter_nm": chosen,
            "frohlich_wavelength_at_1p333_nm": low["frohlich_nm"],
            "frohlich_wavelength_at_1p45_nm": high["frohlich_nm"],
            "quasistatic_sensitivity_nm_per_riu": s_quasi,
            "measured_peak_at_1p333_nm": low["peak_nm"],
            "measured_sensitivity_nm_per_riu": measured["sensitivity_nm_per_riu"],
            "peak_minus_frohlich_nm": low["peak_nm"] - low["frohlich_nm"],
            "sensitivity_ratio_to_quasistatic": (measured["sensitivity_nm_per_riu"] / s_quasi
                                                 if s_quasi else None),
            # The SPHERE pole at the same permittivity, which is what a colloid chemist
            # would compare against. This is the number that turns "a cylinder is not a
            # sphere" into a measured offset instead of a caveat, and it is also the only
            # check anywhere here against the two best-known published colloid resonances.
            "sphere_frohlich_wavelength_at_1p333_nm": low["sphere_frohlich_nm"],
            "sphere_frohlich_wavelength_at_1p45_nm": high["sphere_frohlich_nm"],
            "cylinder_is_blue_of_the_sphere_pole_by_nm": (
                high["sphere_frohlich_nm"] - high["frohlich_nm"]
                if (high["sphere_frohlich_nm"] is not None) else None),
            "sphere_quasistatic_sensitivity_nm_per_riu": (
                (high["sphere_frohlich_nm"] - low["sphere_frohlich_nm"])
                / (NOMINAL_HOST_PAIR[1] - NOMINAL_HOST_PAIR[0])
                if (low["sphere_frohlich_nm"] is not None
                    and high["sphere_frohlich_nm"] is not None) else None),
        })

    # --------------------------------------------------- what the near field cannot decide
    near_field = []
    for material, diameter in FOCUS:
        p = point("grid", material, diameter, NOMINAL_HOST_PAIR[0])
        if not p:
            continue
        ladder = [v for v in p["ladder_near_field"] if v is not None]
        peaks = [v for v in p["ladder_peaks"] if v is not None]
        near_field.append({
            "material": material, "diameter_nm": diameter,
            "near_field_ladder": ladder,
            "near_field_relative_spread": ((max(ladder) - min(ladder)) / max(ladder)
                                           if ladder else None),
            "peak_wavelength_ladder_nm": peaks,
            "peak_relative_spread": ((max(peaks) - min(peaks)) / max(peaks)
                                     if peaks else None),
            "sers_proxy_e4": (ladder[-1] ** 2) if ladder else None,
        })

    # ------------------------------------------------------------------------ the decision
    runner_up = nominal_rank[1] if len(nominal_rank) > 1 else None
    best_other = next((r for r in nominal_rank if r["material"] != winner["material"]), None)
    winner_ladder = next(
        (row["across_the_resolution_ladder"] for row in nominal_table
         if row["material"] == winner["material"]
         and row["diameter_nm"] == winner["diameter_nm"]), {})
    winner_spread = winner_ladder.get("figure_of_merit_relative_spread")
    margin = ((winner["scored"]["figure_of_merit_per_riu"]
               / runner_up["scored"]["figure_of_merit_per_riu"] - 1.0)
              if runner_up else None)

    risk_flags = [
        {"flag": "two_dimensional_geometry", "severity": "high",
         "detail": ("an infinite cylinder, not a sphere. The quasi-static condition is "
                    "Re(eps) = -n_h^2 rather than -2 n_h^2, so every resonance here sits "
                    "blue of the corresponding colloidal sphere and no wavelength may be "
                    "read as a prediction for one. The SPHERE pole at the same "
                    "permittivity is published under quasistatic_frohlich_anchor precisely "
                    "so the offset is a number rather than a caveat. The RANKING by size "
                    "and material is the transferable content; the absolute wavelengths "
                    "are not.")},
        {"flag": "linewidth_is_one_sided_for_gold", "severity": "medium",
         "detail": ("gold's extinction does not fall to half its peak on the blue side "
                    "inside any visible window, because the interband absorption edge "
                    "holds it up, so W is twice the LONG-WAVELENGTH half width for both "
                    "materials. For a symmetric resonance that equals the FWHM; for an "
                    "asymmetric one it does not, and on the silver rows where both sides "
                    "exist the two definitions differ by up to about 20 %.")},
        {"flag": "amplitude_converges_far_more_slowly_than_position", "severity": "medium",
         "detail": ("the engine's extinction AMPLITUDE, and therefore Q in the objective, "
                    "carries several percent of discretization error where the peak "
                    "POSITION carries well under one. The LINEWIDTH is worse still, and "
                    "worse in a way that does not go away: measured against the exact "
                    "series over resolutions 150/300/600, the long-wavelength half width "
                    "of silver at 60 nm reads -15.7 %, +6.6 %, +8.3 %, converging on an "
                    "eight-percent OVERSHOOT rather than on zero, while gold at 100 nm "
                    "reads +6.2 %, +3.9 %, +2.2 % and does converge. Both W and Q enter the "
                    "objective linearly, so every absolute figure of merit here carries "
                    "roughly ten percent. The RANKING is what this study reports, and the "
                    "exact-series table -- which has no discretization error at all -- is "
                    "what establishes that the ranking survives it.")},
        {"flag": "no_substrate_no_ensemble", "severity": "medium",
         "detail": ("a real sensor chip has particles on glass with an image dipole, a size "
                    "distribution and a surface chemistry, all of which broaden the "
                    "ensemble resonance beyond anything computed here. The linewidths below "
                    "are homogeneous linewidths and are lower bounds on what a chip would "
                    "show, so every figure of merit here is an upper bound.")},
        {"flag": "remembered_literature_is_not_a_citation", "severity": "medium",
         "detail": PUBLISHED_SENSITIVITY_SOURCE},
    ]
    if not ladder_stable:
        risk_flags.append({
            "flag": "the_selection_moves_across_the_engines_resolution_ladder",
            "severity": "high",
            "detail": (f"the ranking was rebuilt on each of the engine's three resolution "
                       f"rungs and they do not all pick the same design: "
                       f"{[r['selected'] for r in rung_rankings]}. The finest rung is the "
                       f"published answer, but a decision that moves with the grid is a "
                       f"decision about the grid, and this flag is here rather than buried "
                       f"in a convergence table.")})
    if winner_spread is not None and margin is not None and winner_spread > margin:
        risk_flags.append({
            "flag": "the_margin_is_smaller_than_the_discretization_spread",
            "severity": "high",
            "detail": (f"the selected design leads the runner-up by {margin * 100:.1f} % of "
                       f"the figure of merit, while its own value moves by "
                       f"{winner_spread * 100:.1f} % across the engine's resolution ladder. "
                       f"The ORDER survives the ladder (see "
                       f"the_decision_against_the_engines_own_ladder), but the margin does "
                       f"not exceed the numerical spread and should not be quoted as if it "
                       f"did.")})
    decision = {
        "schema": f"physroute.{STUDY_ID}.decision.v1",
        "study_id": STUDY_ID,
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "selected_design": {
            "material": winner["material"],
            "diameter_nm": winner["diameter_nm"],
            "geometry": "infinite circular cylinder, 2-D, no substrate, single particle",
            "polarisation": "E in the plane of the cross-section (H along the cylinder axis)",
            "host_index_pair": list(NOMINAL_HOST_PAIR),
            "resonance_wavelength_nm": winner["scored"]["resonance_wavelength_nm"],
            "sensitivity_nm_per_riu": winner["scored"]["sensitivity_nm_per_riu"],
            "linewidth_nm": winner["scored"]["linewidth_nm"],
            "scattering_efficiency_at_resonance": winner["scored"]["signal_efficiency"],
            "figure_of_merit_per_riu": winner["scored"]["figure_of_merit_per_riu"],
            "base_resolution_pixels_per_um": winner["base_resolution_pixels_per_um"],
        },
        "selection_objective": {
            "objective": PRIMARY_OBJECTIVE,
            "definition": ("S * Q_sca(peak) / W, with S the extinction-peak shift per unit "
                           "host refractive index in nm/RIU, W twice the long-wavelength "
                           "half width of the extinction peak in nm, and Q_sca the "
                           "scattering efficiency at the peak. Its reciprocal is "
                           "proportional to the smallest resolvable index change for a "
                           "peak located against additive noise."),
            "why_not_the_conventional_S_over_W": (
                "S/W alone is monotone in size for silver over this whole grid, so it "
                "cannot select a diameter; the same objective DOES have an interior "
                "optimum for gold, which is how we know the silver result is a fact about "
                "silver and not a defect of the objective."),
            "declared_constants": {
                "host_index_pair": list(NOMINAL_HOST_PAIR),
                "pml_thickness_um": NOMINAL_PML_UM,
                "monitor_padding_um": NOMINAL_PAD_UM,
                "pixels_across_diameter_at_coarsest_rung": PIXELS_ACROSS_DIAMETER,
                "resolution_floor_pixels_per_um": RESOLUTION_FLOOR,
                "scan_window_nm": {k: list(v) for k, v in WINDOW_NM.items()},
                "diameters_nm": list(DIAMETERS_NM),
                "targeted_base_resolution_refinements": [
                    {"diameter_nm": diameter, "base_resolution_pixels_per_um": resolution,
                     "reason": ("targeted recomputation after the gold-200 nm FDTD/exact "
                                "sensitivity gap exceeded 40% at the unrefined base")}
                    for diameter, resolution in sorted(TARGETED_BASE_RESOLUTION.items())
                ],
                "linewidth_definition": (
                    "twice the LONG-WAVELENGTH half width. Gold's extinction never falls "
                    "to half its peak on the blue side inside any visible window, because "
                    "the interband absorption edge holds it up, so a two-sided FWHM does "
                    "not exist for gold and using one would have compared a silver "
                    "linewidth against a window edge."),
            },
            "every_constant_that_was_swept": [
                "host index pair", "material", "polarisation", "base resolution",
                "PML thickness and monitor padding", "scan window", "the objective itself",
            ],
        },
        "candidates": nominal_table,
        "ranking": [{"material": r["material"], "diameter_nm": r["diameter_nm"],
                     "figure_of_merit_per_riu": r["scored"]["figure_of_merit_per_riu"],
                     "sensitivity_nm_per_riu": r["scored"]["sensitivity_nm_per_riu"],
                     "linewidth_nm": r["scored"]["linewidth_nm"],
                     "signal_efficiency": r["scored"]["signal_efficiency"]}
                    for r in nominal_rank],
        "runner_up": ({"material": runner_up["material"],
                       "diameter_nm": runner_up["diameter_nm"],
                       "figure_of_merit_per_riu": runner_up["scored"]["figure_of_merit_per_riu"],
                       "margin_relative": margin}
                      if runner_up else None),
        "best_of_the_other_material": ({
            "material": best_other["material"], "diameter_nm": best_other["diameter_nm"],
            "figure_of_merit_per_riu": best_other["scored"]["figure_of_merit_per_riu"],
            "times_worse_than_the_selection": (
                winner["scored"]["figure_of_merit_per_riu"]
                / best_other["scored"]["figure_of_merit_per_riu"])}
            if best_other else None),
        "independent_exact_series_check": {
            "what_this_is": (
                "the identical sensor arithmetic rebuilt from the exact cylindrical-harmonic "
                "series that every record carries beside its FDTD spectrum. Same "
                "permittivity, same wavelength grid, no FDTD. This is the exact solution of "
                "the equations the solver discretizes, so agreement is a statement about "
                "discretization only."),
            "what_this_is_not": (
                "it is NOT an independent physical model and NOT an experiment. It cannot "
                "tell you whether a 2-D cylinder is a good stand-in for a real colloid."),
            "exact_series_ranking": [
                {"material": r["material"], "diameter_nm": r["diameter_nm"],
                 "figure_of_merit_per_riu": r["scored"]["figure_of_merit_per_riu"],
                 "sensitivity_nm_per_riu": r["scored"]["sensitivity_nm_per_riu"]}
                for r in exact_rank],
            "exact_series_selection": ({"material": exact_rank[0]["material"],
                                        "diameter_nm": exact_rank[0]["diameter_nm"]}
                                       if exact_rank else None),
            "agrees_with_the_fdtd_selection": (
                bool(exact_rank)
                and exact_rank[0]["material"] == winner["material"]
                and exact_rank[0]["diameter_nm"] == winner["diameter_nm"]),
        },
        "quasistatic_frohlich_anchor": {
            "what_this_is": (
                "the wavelength where Re(eps) = -n_host^2, the d -> 0 pole of the 2-D "
                "cylinder polarisability, evaluated from the same Rakic permittivity by a "
                "code path that touches neither the FDTD nor the series. The SPHERE pole, "
                "Re(eps) = -2 n_host^2, is carried beside it: it is what a colloid chemist "
                "compares against, it lands at about 513 nm for gold in water and about "
                "406 nm for silver -- the two best-known published colloid resonances -- and "
                "the gap between the two poles is exactly how much of this engine's blue "
                "shift is geometry rather than error."),
            "rows": frohlich,
        },
        "published_sensitivity_context": {
            "range_nm_per_riu": list(PUBLISHED_SENSITIVITY_RANGE_NM_PER_RIU),
            "source": PUBLISHED_SENSITIVITY_SOURCE,
            "selected_design_sensitivity_nm_per_riu": winner["scored"]["sensitivity_nm_per_riu"],
            "inside_the_remembered_range": (
                PUBLISHED_SENSITIVITY_RANGE_NM_PER_RIU[0]
                <= winner["scored"]["sensitivity_nm_per_riu"]
                <= PUBLISHED_SENSITIVITY_RANGE_NM_PER_RIU[1]),
        },
        "the_decision_against_the_engines_own_ladder": {
            "what_this_is": (
                "the whole ranking rebuilt on each of the engine's three resolution rungs. "
                "The extinction PEAK moves about 1.3 % across the ladder and the "
                "long-wavelength half width by tens of percent, so neither is negligible "
                "next to a sensing shift of about 10 nm. Most of the peak error cancels in "
                "the difference between the two host indices, because it is the same "
                "particle on the same grid, and this table measures how much."),
            "rungs": rung_rankings,
            "selection_is_stable_across_the_ladder": ladder_stable,
            "selected_at_the_finest_rung": finest,
            "winner_figure_of_merit_relative_spread": winner_spread,
            "winner_margin_over_the_runner_up": margin,
            "the_margin_exceeds_the_discretization_spread": (
                None if (winner_spread is None or margin is None)
                else bool(margin > winner_spread)),
        },
        "host_pair_sweep": host_pair_sweep,
        "three_point_linearity": three_point,
        "polarisation_control": polarisation_control,
        "resolution_sweep": resolution_sweep,
        "boundary_sweep": boundary_sweep,
        "window_sweep": window_sweep,
        "objective_variants": objective_variants,
        "size_landscape_is_monotone": monotone,
        "what_the_near_field_cannot_decide": {
            "statement": (
                "the near-field |E|^2 maximum and the |E|^4 SERS proxy built from it are "
                "published by the engine and are used for NOTHING here. Across the engine's "
                "own resolution ladder they move by tens of percent while the resonance "
                "position moves by well under one. A SERS substrate study on this engine "
                "would be a study of the grid."),
            "rows": near_field,
        },
        "risk_flags": risk_flags,
        "claim_boundary": (
            "A ranking of metal and diameter for a 2-D single-cylinder plasmonic "
            "refractive-index sensor, decided by an FDTD engine and reproduced from the "
            "exact cylindrical-harmonic series. Absolute resonance wavelengths are those of "
            "an infinite cylinder and are not predictions for colloidal spheres; no "
            "substrate, ensemble, surface chemistry or detection limit in real units is "
            "computed here."),
        "decision_summary": (
            f"{winner['material']} at {winner['diameter_nm']:.0f} nm diameter selected: "
            f"S = {winner['scored']['sensitivity_nm_per_riu']:.1f} nm/RIU, linewidth "
            f"{winner['scored']['linewidth_nm']:.1f} nm, Q_sca "
            f"{winner['scored']['signal_efficiency']:.2f}, "
            f"{PRIMARY_OBJECTIVE} = {winner['scored']['figure_of_merit_per_riu']:.3f} RIU^-1"),
        "engine_evidence": evidence,
    }
    decision["payload_sha256"] = digest(decision)
    return decision


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse", action="store_true",
                        help="reuse a retained record whenever one exists for exactly the "
                             "same supplied parameters and still verifies")
    args = parser.parse_args()
    decision = run(args.reuse)
    write_json(OUTPUT / "decision.json", decision)
    print(json.dumps({"study_id": STUDY_ID,
                      "selected": decision["selected_design"],
                      "records": len(decision["engine_evidence"])}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
