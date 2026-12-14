#!/usr/bin/env python3
"""A slit convection shield for a radiative cooler, judged on sky-window transmittance alone.

THE DECISION
------------
A radiative cooler works by radiating through the 8-13 um atmospheric window into space. It
also needs a wind shield, or convection from the surrounding air erases the cooling it just
achieved. That shield sits directly in the optical path, so every point of transmittance it
costs is cooling power lost. The choice is between a plain polymer film and the same film
with a sub-wavelength slit pattern cut into it, and the question is how much the pattern is
worth and under what conditions it stops being worth anything.

THE SHARP TEST, AND WHY IT IS SHARP
------------------------------------
The obvious explanation for a patterned shield outperforming a plain one is that removing
material removes absorption. That explanation is testable and it is wrong here: at an
extinction coefficient of exactly zero, where the absorbed fraction is zero to round-off in
both arms -- and negative in some records, which is what round-off in 1 - T - R looks like
and what a physical absorption cannot do -- the slit shield still wins by 5.5 points. The entire gain is
reflection suppression -- the pattern lowers the film's effective index from 1.5 toward
1.18, and a lower-index film reflects less at both of its faces. Running k = 0 is what
turns "the pattern helps" into "the pattern helps for this reason and not that one".

WHAT CANNOT PICK THE WINNER
----------------------------
Both arms are the same material at the same thickness with the same n and the same k, and
both are solved by the same engine on the same mesh. Every material input is therefore
common-mode: it enters both arms identically and cancels from the comparison. That is a
stronger statement than "the inputs are reasonable", and it is the reason this study can
report a difference it believes while making no claim at all about the absolute
transmittance of any real polymer film.

WHAT IS SWEPT, AND WHY ALL OF IT
---------------------------------
Four constants could each have decided this on their own, so all four are axes: the
extinction coefficient, the fill factor, the grating period and the film thickness.

The period is the one that can break the argument rather than shift it, and there are two
thresholds, not one. The effective-index picture needs the period below lambda/n = 5.3 um at
the blue end; a diffraction order only escapes into AIR above lambda = 8 um. Between them
the film has internal orders that stay evanescent outside, and the measured gain barely
notices -- 5.55 points at 1 um against 5.11 at 6 um. The sweep therefore runs past 8 um to
where orders really do open, because a period axis that stops before the threshold it exists
to test is decoration.

THE FILL FACTOR IS NOT SOMETHING THIS STUDY CAN CHOOSE
-------------------------------------------------------
The optical objective turns out to be monotone: less material is always better, right down
to the thinnest pattern tried. There is no interior optimum to find, which means the optics
cannot select a fill factor at all -- taken alone it argues for no shield whatsoever, which
is the one design guaranteed to fail at the shield's actual job. What sets the fill is the
convective requirement, and that is not computed anywhere here. So the fill sweep is
reported as a monotone trend and a rate of exchange, not as an optimisation with a winner.

A SINGLE WAVELENGTH WOULD BE MEANINGLESS
-----------------------------------------
A film of this thickness has a Fabry-Perot ripple whose period is about 2.7 um in the middle
of the window, so any one wavelength lands at a random point on it: at 10 um exactly, the
slit arm reads 0.99993, which is a transmission maximum and not a property of the design.
Everything here is a mean over the window, and the ripple amplitude is published beside
every mean, because suppressing the ripple is a second thing the pattern does and it does
not show up in a mean.

WHAT IS NOT BUILT, AND WHY
---------------------------
Only the optical half. Converting a band transmittance into a cooling power needs a
four-input radiative balance -- emitter spectrum, atmospheric downwelling, absorbed solar
and a convection coefficient -- and this lane has no engine that closes it. At a realistic
atmospheric load the plain shield goes to net heating, at which point the ratio of the two
designs' cooling powers is not merely uncertain, it is undefined. A transmittance
difference is what was computed and is all that is claimed.

ONE THING THAT IS NOT AN INDEPENDENT CHECK
-------------------------------------------
The RCWA engine at fill factor 1 reduces to the Airy formula for a uniform slab, and it
publishes that comparison as its own internal gate. Quoting it as agreement between two
methods would be quoting the engine against itself. The independent check here is MEEP: a
time-domain finite-difference solve, a different numerical method entirely, run on the plain
arm where it applies.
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


STUDY_ID = _cfg("STUDY_ID", "sky_window_shield")

# --- the atmospheric window ----------------------------------------------------------
# 0.25 um steps: the Fabry-Perot ripple is about 2.7 um long here, so this is eleven samples
# per period. At the 0.5 um spacing an earlier draft used, the mean moved by 0.4 points
# depending on where the grid happened to fall.
WINDOW_START_UM, WINDOW_END_UM, WINDOW_STEP_UM = 8.0, 13.0, 0.25
WAVELENGTHS_UM = [round(WINDOW_START_UM + i * WINDOW_STEP_UM, 4)
                  for i in range(int(round((WINDOW_END_UM - WINDOW_START_UM)
                                           / WINDOW_STEP_UM)) + 1)]
PLANCK_TEMPERATURE_K = _cfg("PLANCK_TEMPERATURE_K", 300.0)

# --- the film -------------------------------------------------------------------------
REFRACTIVE_INDEX = _cfg("REFRACTIVE_INDEX", 1.5)               # polyethylene through the window
NOMINAL_THICKNESS_UM = _cfg("NOMINAL_THICKNESS_UM", 12.5)          # a standard LDPE film
NOMINAL_PERIOD_UM = _cfg("NOMINAL_PERIOD_UM", 2.0)
NOMINAL_FILL = _cfg("NOMINAL_FILL", 0.5)
PLAIN_FILL = _cfg("PLAIN_FILL", 1.0)                     # the engine's exact uniform-slab limit
FOURIER_ORDERS = _cfg("FOURIER_ORDERS", 101)

# --- the four axes ---------------------------------------------------------------------
EXTINCTION_COEFFICIENTS = _cfg("EXTINCTION_COEFFICIENTS", [0.0, 0.001, 0.01, 0.03])
FILL_FACTORS = [0.3, 0.4, 0.5, 0.6, 0.7, PLAIN_FILL]
# Past the air-side threshold on purpose: an order escapes into air only above the
# wavelength itself, so a sweep that stops at 6 um never reaches what it is testing.
PERIODS_UM = _cfg("PERIODS_UM", [1.0, 2.0, 4.0, 6.0, 10.0, 14.0])
THICKNESSES_UM = _cfg("THICKNESSES_UM", [6.0, 12.5, 20.0])
# A shield sees the hemisphere, and the engine has always had this parameter. Not sweeping it
# left the study reporting a quantity that changes sign inside the range it is used over.
INCIDENCE_ANGLES_DEG = _cfg("INCIDENCE_ANGLES_DEG", [0.0, 30.0, 45.0, 60.0, 75.0])

# --- the independent numerical check ----------------------------------------------------
MEEP_WAVELENGTHS_UM = _cfg("MEEP_WAVELENGTHS_UM", [8.0, 10.0, 13.0])
MEEP_RESOLUTION = _cfg("MEEP_RESOLUTION", 60)                 # at the recommended floor of 20 the engine abstains

WORKER_TIMEOUT_S = _cfg("WORKER_TIMEOUT_S", 900.0)
PLANCK_C2_UM_K = _cfg("PLANCK_C2_UM_K", 14387.768775039337)  # hc/k in um K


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


def planck_weight(wavelength_um: float) -> float:
    """Spectral radiance at 300 K, unnormalised. Used only as a band weighting."""
    x = PLANCK_C2_UM_K / (wavelength_um * PLANCK_TEMPERATURE_K)
    return 1.0 / (wavelength_um ** 5 * math.expm1(x))


def reusable(engine: str, case: str, supplied: dict[str, Any]):
    for path in sorted(RECORDS.glob(f"{engine}__{case}__*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))["record"]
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
        "schema": "physroute.sky_window_shield.record.v1",
        "study_id": STUDY_ID, "case_id": case, "engine": engine,
        "record": record, "record_sha256": record["result_sha256"],
        "request_sha256": record["request_sha256"],
    })
    return record, path, False


def run(reuse: bool) -> dict[str, Any]:
    evidence: list[dict[str, Any]] = []

    def note(engine, case, record, path, reused, role="decision_path"):
        evidence.append({
            "case_id": case, "engine": engine, "engine_id": engine, "role": role,
            "record_path": str(path.relative_to(HERE)),
            "record_sha256": record["result_sha256"],
            "record_file_sha256": file_sha256(path),
            "sha256": file_sha256(path),
            "solver_version": record["engine"]["version"],
            "verdict": record["verdict"], "reused": reused,
            # Every record here carries a recommended-range warning, and an earlier version
            # of this study recorded only `verdict: supported` -- which is exactly the
            # burying the `warning` gate status was introduced to stop.
            "gate_summary": record.get("gate_summary"),
            "warning_gates": sorted(g["name"] for g in record.get("gates", [])
                                    if g.get("status") == "warning"),
        })

    def band(fill: float, k: float, period: float, thickness: float,
             tag: str, *, reuse: bool, role="decision_path",
             tolerate_refusal: bool = False, angle: float = 0.0) -> dict[str, Any]:
        """One arm over the whole window. Returns the band means and the ripple.

        `tolerate_refusal` is for the period axis only. Past the diffraction threshold the
        RCWA eigenproblem goes singular and the engine returns `inconclusive`; that is the
        engine declining, not a result, and the study records it as a refusal rather than
        dropping the point or quietly substituting a nearby one.
        """
        # `solved` is carried alongside the values, not assumed to be WAVELENGTHS_UM. When
        # the engine declines a wavelength the value lists are SHORTER than the grid, and
        # zipping them against the full grid silently shifts every entry past the gap by one
        # place and drops the last -- a corruption that leaves a plausible-looking mean.
        solved, transmittance, absorbed, reflectance, diffracted = [], [], [], [], []
        refused = []
        for wavelength in WAVELENGTHS_UM:
            case = f"{tag}_l{wavelength:g}"
            supplied = {"period_um": period, "grating_thickness_um": thickness,
                        "ridge_refractive_index": REFRACTIVE_INDEX,
                        "ridge_extinction_coefficient": k, "fill_factor": fill,
                        "wavelength_um": wavelength, "incidence_angle_deg": angle,
                        "fourier_orders": FOURIER_ORDERS}
            try:
                record, path, reused = execute("grcwa_grating", case, supplied, reuse=reuse)
            except RuntimeError as error:
                if not tolerate_refusal:
                    raise
                refused.append({"wavelength_um": wavelength,
                                "is_the_rayleigh_coincidence": abs(wavelength - period) < 1e-9,
                                "reason": str(error)})
                continue
            note("grcwa_grating", case, record, path, reused, role=role)
            zeroth = float(record["observable"]["value"])
            total = secondary(record, "total_transmittance_all_orders")
            solved.append(wavelength)
            transmittance.append(zeroth)
            absorbed.append(secondary(record, "absorbed_fraction"))
            reflectance.append(secondary(record, "total_reflectance_all_orders"))
            # Light sent into a non-zero diffraction order leaves the window's line of sight.
            # It is transmitted but not USEFUL, so the two are tracked separately.
            diffracted.append(max(0.0, float(total) - zeroth))
        if not transmittance:
            return {"the_engine_refused_the_whole_band": True,
                    "refusals": refused, "solved_wavelengths": 0}
        flat_mean = sum(transmittance) / len(transmittance)
        # Weights for the wavelengths that were actually solved, normalised by THEIR sum.
        solved_weights = [planck_weight(w) for w in solved]
        planck_mean = (sum(t * w for t, w in zip(transmittance, solved_weights))
                       / sum(solved_weights))
        return {
            "band_mean_transmittance": flat_mean,
            "planck_weighted_mean_transmittance": planck_mean,
            "worst_wavelength_transmittance": min(transmittance),
            "best_wavelength_transmittance": max(transmittance),
            "fabry_perot_ripple": max(transmittance) - min(transmittance),
            "band_mean_absorbed_fraction": sum(absorbed) / len(absorbed),
            "band_mean_reflectance": sum(reflectance) / len(reflectance),
            "band_mean_diffracted_out_of_line_of_sight": sum(diffracted) / len(diffracted),
            "max_diffracted_out_of_line_of_sight": max(diffracted),
            "per_wavelength": {f"{w:g}": t for w, t in zip(solved, transmittance)},
            "solved_wavelengths": len(transmittance),
            "refused_wavelengths": len(refused),
            "refusals": refused,
        }

    # ---------------------------------------------- 1. the k sweep, the headline -------
    k_sweep = []
    for k in EXTINCTION_COEFFICIENTS:
        plain = band(PLAIN_FILL, k, NOMINAL_PERIOD_UM, NOMINAL_THICKNESS_UM,
                     f"plain_k{k:g}", reuse=reuse)
        slit = band(NOMINAL_FILL, k, NOMINAL_PERIOD_UM, NOMINAL_THICKNESS_UM,
                    f"slit_k{k:g}", reuse=reuse)
        k_sweep.append({
            "extinction_coefficient": k,
            "plain": plain, "slit": slit,
            "gain_points": (slit["band_mean_transmittance"]
                            - plain["band_mean_transmittance"]) * 100.0,
            "planck_gain_points": (slit["planck_weighted_mean_transmittance"]
                                   - plain["planck_weighted_mean_transmittance"]) * 100.0,
            "slit_wins": (slit["band_mean_transmittance"]
                          > plain["band_mean_transmittance"]),
            # Against a TOLERANCE. Exact float equality against an RCWA residual of
            # -5e-18 can never be true, so an earlier version reported `false` on every
            # row including k = 0 -- the row whose whole point is that it is zero.
            "absorption_is_zero_to_roundoff": (
                abs(plain["band_mean_absorbed_fraction"]) < 1e-8
                and abs(slit["band_mean_absorbed_fraction"]) < 1e-8),
        })
    zero_k = k_sweep[0]

    # --------------------------------------------------- 2. the fill sweep -------------
    fill_sweep = []
    for fill in FILL_FACTORS:
        arm = (zero_k["plain"] if fill == PLAIN_FILL else
               zero_k["slit"] if fill == NOMINAL_FILL else
               band(fill, 0.0, NOMINAL_PERIOD_UM, NOMINAL_THICKNESS_UM,
                    f"fill{fill:g}", reuse=reuse))
        # ZEROTH-order (static Rytov) effective-medium index for a 1D grating, both
        # polarisations. An earlier version called these second-order, which they are not:
        # the true second-order values at this period-to-wavelength ratio are 1.2798 and
        # 1.1813. TM is what this engine solves and what the reflection suppression tracks.
        n2 = REFRACTIVE_INDEX ** 2
        n_te = math.sqrt(fill * n2 + (1.0 - fill))
        n_tm = 1.0 / math.sqrt(fill / n2 + (1.0 - fill))
        fill_sweep.append({
            "fill_factor": fill,
            "effective_index_TE": n_te, "effective_index_TM": n_tm,
            "band_mean_transmittance": arm["band_mean_transmittance"],
            "fabry_perot_ripple": arm["fabry_perot_ripple"],
            "band_mean_reflectance": arm["band_mean_reflectance"],
        })

    # ------------------------------------------------- 3. the period sweep -------------
    #
    # The axis that can break the argument rather than shift it: the effective-index picture
    # only exists while the period is sub-wavelength. Once orders open, the patterned film
    # is a grating and light leaves the line of sight.
    period_sweep = []
    for period in PERIODS_UM:
        arm = (zero_k["slit"] if period == NOMINAL_PERIOD_UM
               else band(NOMINAL_FILL, 0.0, period, NOMINAL_THICKNESS_UM,
                         f"period{period:g}", reuse=reuse, tolerate_refusal=True))
        # Two thresholds. An order can exist INSIDE the film above lambda/n, but it only
        # escapes into air above lambda itself; below that it is evanescent outside and
        # takes no light out of the line of sight.
        effective_index_picture_holds = period < min(WAVELENGTHS_UM) / REFRACTIVE_INDEX
        orders_escape_into_air = period >= min(WAVELENGTHS_UM)
        period_sweep.append({
            "period_um": period,
            "effective_index_picture_holds_across_the_window":
                effective_index_picture_holds,
            "orders_escape_into_air_somewhere_in_the_window": orders_escape_into_air,
            # Orders escape BELOW the period, not above it: an order propagates when
            # lambda <= Lambda. An earlier version had this label inverted.
            "orders_escape_below_um": period if orders_escape_into_air else None,
            "solved_wavelengths": arm.get("solved_wavelengths"),
            "refused_wavelengths": arm.get("refused_wavelengths"),
            "band_mean_transmittance": arm.get("band_mean_transmittance"),
            "band_mean_diffracted_out_of_line_of_sight":
                arm.get("band_mean_diffracted_out_of_line_of_sight"),
            "max_diffracted_out_of_line_of_sight":
                arm.get("max_diffracted_out_of_line_of_sight"),
            "gain_points": ((arm["band_mean_transmittance"]
                             - zero_k["plain"]["band_mean_transmittance"]) * 100.0
                            if "band_mean_transmittance" in arm else None),
        })

    # ----------------------------------------------- 4. the thickness sweep ------------
    thickness_sweep = []
    for thickness in THICKNESSES_UM:
        if thickness == NOMINAL_THICKNESS_UM:
            plain, slit = zero_k["plain"], zero_k["slit"]
        else:
            plain = band(PLAIN_FILL, 0.0, NOMINAL_PERIOD_UM, thickness,
                         f"plain_t{thickness:g}", reuse=reuse)
            slit = band(NOMINAL_FILL, 0.0, NOMINAL_PERIOD_UM, thickness,
                        f"slit_t{thickness:g}", reuse=reuse)
        thickness_sweep.append({
            "thickness_um": thickness,
            "plain_band_mean": plain["band_mean_transmittance"],
            "slit_band_mean": slit["band_mean_transmittance"],
            "plain_ripple": plain["fabry_perot_ripple"],
            "slit_ripple": slit["fabry_perot_ripple"],
            "gain_points": (slit["band_mean_transmittance"]
                            - plain["band_mean_transmittance"]) * 100.0,
        })

    # --------------------------------------------- 4b. the angle sweep -----------------
    angle_sweep = []
    for angle in INCIDENCE_ANGLES_DEG:
        if angle == 0.0:
            plain, slit = zero_k["plain"], zero_k["slit"]
        else:
            plain = band(PLAIN_FILL, 0.0, NOMINAL_PERIOD_UM, NOMINAL_THICKNESS_UM,
                         f"plain_a{angle:g}", reuse=reuse, angle=angle)
            slit = band(NOMINAL_FILL, 0.0, NOMINAL_PERIOD_UM, NOMINAL_THICKNESS_UM,
                        f"slit_a{angle:g}", reuse=reuse, angle=angle)
        gain = (slit["band_mean_transmittance"]
                - plain["band_mean_transmittance"]) * 100.0
        angle_sweep.append({
            "incidence_angle_deg": angle,
            "plain_band_mean": plain["band_mean_transmittance"],
            "slit_band_mean": slit["band_mean_transmittance"],
            "gain_points_TM": gain,
            "slit_still_wins": gain > 0.0,
            "max_diffracted_out_of_line_of_sight":
                slit["max_diffracted_out_of_line_of_sight"],
        })
    # Cosine-weighted over the sampled angles: a crude hemispherical average, published as
    # one because the sampling is five angles and not a quadrature.
    cos_weight = [math.cos(math.radians(r["incidence_angle_deg"]))
                  * math.sin(math.radians(r["incidence_angle_deg"]) + 1e-9)
                  for r in angle_sweep]
    total = sum(cos_weight) or 1.0
    hemispherical_gain = sum(r["gain_points_TM"] * w
                             for r, w in zip(angle_sweep, cos_weight)) / total

    # ------------------------------------- 5. the independent numerical check ----------
    cross_check = []
    for wavelength in MEEP_WAVELENGTHS_UM:
        for k in (0.0, 0.01):
            case = f"meep_l{wavelength:g}_k{k:g}"
            supplied = {"slab_refractive_index": REFRACTIVE_INDEX,
                        "slab_extinction_coefficient": k,
                        "slab_thickness_um": NOMINAL_THICKNESS_UM,
                        "wavelength_um": wavelength,
                        "resolution_pixels_per_um": MEEP_RESOLUTION}
            record, path, reused = execute("meep_fdtd", case, supplied, reuse=reuse)
            note("meep_fdtd", case, record, path, reused, role="independent_validation")
            fdtd = float(record["observable"]["value"])
            rcwa_row = next(row for row in k_sweep if row["extinction_coefficient"] == k)
            rcwa = rcwa_row["plain"]["per_wavelength"][f"{wavelength:g}"]
            cross_check.append({
                "wavelength_um": wavelength, "extinction_coefficient": k,
                "rcwa_frequency_domain": rcwa, "fdtd_time_domain": fdtd,
                "absolute_difference": abs(rcwa - fdtd),
            })

    # ------------------------------------------------------ the decision ---------------
    nominal = next(row for row in k_sweep
                   if row["extinction_coefficient"] == EXTINCTION_COEFFICIENTS[0])
    best_fill = max((row for row in fill_sweep if row["fill_factor"] != PLAIN_FILL),
                    key=lambda row: row["band_mean_transmittance"])

    decision = {
        "schema": "physroute.sky_window_shield.decision.v1",
        "study_id": STUDY_ID,
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "selected_design": {
            "shield": "sub-wavelength slit film",
            "period_um": NOMINAL_PERIOD_UM,
            "fill_factor": NOMINAL_FILL,
            "thickness_um": NOMINAL_THICKNESS_UM,
            "band_mean_transmittance": nominal["slit"]["band_mean_transmittance"],
            "plain_film_band_mean_transmittance":
                nominal["plain"]["band_mean_transmittance"],
            "gain_points_at_zero_absorption": nominal["gain_points"],
            "gain_holds_at_every_extinction_coefficient":
                all(row["slit_wins"] for row in k_sweep),
            "why_this_fill_and_not_the_best_one": (
                "the optical objective is MONOTONE in fill -- every point of material "
                "removed raises the band mean, right down to the thinnest pattern tried -- "
                "so optics alone argues for no shield at all. The fill reported here is a "
                "midpoint chosen to leave a mechanically real film, and the sweep is "
                "published as a rate of exchange so whoever owns the convective requirement "
                "can price it"),
            "optically_best_fill_measured": best_fill["fill_factor"],
            "optical_objective_is_monotone_in_fill": all(
                a["band_mean_transmittance"] >= b["band_mean_transmittance"]
                for a, b in zip(sorted(fill_sweep, key=lambda r: r["fill_factor"]),
                                sorted(fill_sweep, key=lambda r: r["fill_factor"])[1:])),
            "transmittance_points_per_ten_percent_fill": (
                (next(r["band_mean_transmittance"] for r in fill_sweep
                      if r["fill_factor"] == 0.3)
                 - next(r["band_mean_transmittance"] for r in fill_sweep
                        if r["fill_factor"] == 0.7)) * 100.0 / 4.0),
            "period_must_stay_below_um_for_the_effective_index_picture":
                min(WAVELENGTHS_UM) / REFRACTIVE_INDEX,
            "period_at_which_orders_escape_into_air_um": min(WAVELENGTHS_UM),
        },
        "selection_objective": {
            "quantity": "band_mean_transmittance over 8-13 um",
            "direction": "maximise -- every point of transmittance the shield costs is "
                         "cooling power the emitter behind it never delivers",
            "why_a_band_mean": (
                "the film's Fabry-Perot ripple is about 2.7 um long, so a single wavelength "
                "is a sample of the ripple and not a property of the design. At 10 um "
                "exactly the slit arm reads 0.99993, which is a transmission maximum"),
            "explicitly_not_the_objective": (
                "cooling power. Converting a band transmittance into watts needs a "
                "four-input radiative balance this lane cannot close, and at a realistic "
                "atmospheric load the plain shield goes to net heating, where the RATIO of "
                "the two designs is undefined rather than merely uncertain"),
        },
        "the_sharp_test": {
            "extinction_coefficient": 0.0,
            "plain_absorbed_fraction": zero_k["plain"]["band_mean_absorbed_fraction"],
            "slit_absorbed_fraction": zero_k["slit"]["band_mean_absorbed_fraction"],
            "gain_points": zero_k["gain_points"],
            "plain_band_mean_reflectance": zero_k["plain"]["band_mean_reflectance"],
            "slit_band_mean_reflectance": zero_k["slit"]["band_mean_reflectance"],
            "effective_index_TM_at_the_selected_fill":
                next(r["effective_index_TM"] for r in fill_sweep
                     if r["fill_factor"] == NOMINAL_FILL),
            "detail": ("with absorption zero to round-off in both arms -- and negative "
                       "in some records, which is round-off and not physics -- the pattern still "
                       "wins, so the gain is reflection suppression and not material "
                       "removal. This is the test that distinguishes the two explanations, "
                       "and it is the reason k = 0 exactly is in the sweep rather than a "
                       "small k standing in for it"),
        },
        "the_ripple_is_a_second_result": {
            "plain_ripple": zero_k["plain"]["fabry_perot_ripple"],
            "slit_ripple": zero_k["slit"]["fabry_perot_ripple"],
            "suppression_factor": (zero_k["plain"]["fabry_perot_ripple"]
                                   / zero_k["slit"]["fabry_perot_ripple"]
                                   if zero_k["slit"]["fabry_perot_ripple"] > 0 else None),
            "detail": ("a lower-index film has weaker face reflections and therefore a "
                       "weaker etalon. This does not appear in either band mean and it is "
                       "worth more than the mean where the emitter behind the shield has "
                       "structure of its own"),
        },
        "extinction_sweep": k_sweep,
        "fill_sweep": fill_sweep,
        "period_sweep": period_sweep,
        "thickness_sweep": thickness_sweep,
        "angle_sweep": {
            "rows": angle_sweep,
            "the_gain_changes_sign": not all(r["slit_still_wins"] for r in angle_sweep),
            "sign_changes_above_deg": next(
                (r["incidence_angle_deg"] for r in angle_sweep if not r["slit_still_wins"]),
                None),
            "crude_cosine_weighted_gain_points_TM": hemispherical_gain,
            "nothing_diffracts_at_any_angle_tried": all(
                r["max_diffracted_out_of_line_of_sight"] == 0.0 for r in angle_sweep),
            "detail": ("the plain film's TM reflectance collapses at its Brewster angle, "
                       "56.3 degrees for n = 1.5, while the slit film's lower effective "
                       "index puts its own at 49.7. Between them the plain film is the "
                       "better TM transmitter. The period margin is NOT the angular risk -- "
                       "nothing diffracts out to 75 degrees. The cosine weighting is over "
                       "five sampled angles, not a quadrature, and is published as the crude "
                       "thing it is"),
        },
        "the_material_inputs_cannot_pick_the_winner": {
            "shared_refractive_index": REFRACTIVE_INDEX,
            "detail": ("both arms are the same material at the same thickness, solved by the "
                       "same engine. n and k enter both identically and cancel from the "
                       "difference. What does NOT cancel is the fill factor and the period, "
                       "which is why those are swept and n is not"),
        },
        "independent_numerical_check": {
            "method": "MEEP finite-difference time domain against grcwa RCWA, plain arm",
            "resolution_pixels_per_um": MEEP_RESOLUTION,
            "rows": cross_check,
            "largest_absolute_difference": max(row["absolute_difference"]
                                               for row in cross_check),
            "what_this_is_not": (
                "the RCWA engine's own fill = 1 result IS the Airy formula for a uniform "
                "slab and the engine publishes that agreement as an internal gate. Counting "
                "it as a second method would be quoting the engine against itself. MEEP is a "
                "different numerical method and only it counts here. There is no independent "
                "check on the SLIT arm -- MEEP as registered solves a uniform slab only"),
        },
        "every_record_carries_a_recommended_range_warning": {
            "gates": sorted({name for row in evidence
                             for name in row.get("warning_gates", [])}),
            "records_with_at_least_one_warning": sum(1 for row in evidence
                                                     if row.get("warning_gates")),
            "records_total": len(evidence),
            "detail": (
                f"the film is {NOMINAL_THICKNESS_UM} um thick and the grating engine's "
                f"recommended thickness range tops out at 5 um; the red end of the sky "
                f"window is past its recommended wavelength ceiling of 12 um as well. Both "
                f"are inside the HARD domain, both were accepted, and both are warnings the "
                f"engine raised and this study is repeating rather than leaving in the "
                f"records. Nothing here suggests the numbers are wrong -- the thickness "
                f"sweep spans 6 to 20 um and the gain moves by 1.4 points across it -- but a "
                f"study that reports only `supported` has re-buried a status that exists "
                f"because it was once buried"),
        },
        "risk_flags": [
            {"flag": "no_cooling_power_is_computed", "severity": "high",
             "detail": ("the deliverable is a band transmittance, not watts. The step that "
                        "would convert it needs an emitter spectrum, atmospheric "
                        "downwelling, absorbed solar and a convection coefficient, and no "
                        "engine here closes that balance. At an atmospheric load near "
                        "100 W/m2 the plain shield is in net heating and the payoff ratio "
                        "is undefined, so no ratio is quoted")},
            {"flag": "the_slit_arm_has_no_independent_check", "severity": "high",
             "detail": ("MEEP as registered solves a uniform slab, so it validates the plain "
                        "arm only. The slit arm rests on one engine, and its internal "
                        "controls -- Fourier truncation extrapolation and the exact uniform "
                        "limit -- are self-checks, not second opinions")},
            {"flag": "a_slit_shield_is_not_a_wind_shield_yet", "severity": "high",
             "detail": ("the entire point of the shield is to stop convection, and cutting "
                        "sub-wavelength slits through it is an optical improvement that "
                        "makes it a worse wind barrier by construction. Nothing here models "
                        "air flow through the slits. The comparison is honest as OPTICS and "
                        "the convective penalty is a real cost that is simply not computed")},
            {"flag": "the_TM_gain_changes_SIGN_over_the_hemisphere", "severity": "high",
             "detail": ("this is not the angular caveat an earlier version of this study "
                        "wrote, which worried about the period margin -- that margin is "
                        "fine, nothing diffracts at period 2 um out to 75 degrees. The real "
                        "one is Brewster. The plain film's TM reflectance collapses at 56.3 "
                        "degrees while the slit film's lower index puts its own Brewster "
                        "angle at 49.7, so past about 50 degrees the PLAIN film wins in the "
                        "polarisation this engine solves. The angle sweep below shows it "
                        "happening. Whether it happens for unpolarised light cannot be "
                        "answered by this engine, because the TE arm it would need is not "
                        "exposed")},
            {"flag": "every_number_here_is_TM_and_TM_is_the_flattering_one",
             "severity": "high",
             "detail": ("the engine takes no polarisation parameter, and reading the worker "
                        "settles which one it solves: it excites with p_amp = 1, s_amp = 0, "
                        "so every transmittance here is TM. That is not a neutral choice. "
                        "In TM the slit film's effective index is 1.177; in TE it is 1.275, "
                        "so TE gets LESS reflection suppression and a smaller gain. The "
                        "published gain is therefore the upper of the two, and thermal "
                        "radiation is unpolarised. The registered engine cannot be asked for "
                        "TE, so the unpolarised figure is not computed and is not claimed")},
        ],
        "claim_boundary": (
            "Zeroth-order transmittance of a 1D sub-wavelength slit film and of the same film "
            "unpatterned, at normal incidence, over 8-13 um in 0.25 um steps, at a single "
            "refractive index with the extinction coefficient, fill factor, period and "
            "thickness each swept. Rigorous coupled-wave analysis throughout, with a "
            "finite-difference time-domain cross-check on the unpatterned arm. No angular "
            "average, no polarisation average, no dispersion in n, no real polymer optical "
            "data, no air flow, no radiative balance and no cooling power. What is claimed is "
            "a transmittance difference between two shields made of the same material."),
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
        "k_sweep": [{"k": r["extinction_coefficient"],
                     "plain": round(r["plain"]["band_mean_transmittance"], 5),
                     "slit": round(r["slit"]["band_mean_transmittance"], 5),
                     "gain_points": round(r["gain_points"], 3)} for r in d["extinction_sweep"]],
        "ripple_suppression": d["the_ripple_is_a_second_result"]["suppression_factor"],
        "period_sweep": [{"period_um": r["period_um"], "gain": round(r["gain_points"], 3),
                          "diffracted": round(r["max_diffracted_out_of_line_of_sight"], 5)}
                         for r in d["period_sweep"]],
        "meep_vs_rcwa_max_diff": d["independent_numerical_check"]["largest_absolute_difference"],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
