#!/usr/bin/env python3
"""Sensing film, analyte and maximum operating humidity for a 2-D chemiresistive gas sensor.

THE DECISION
------------
A chemiresistor is the simplest gas sensor there is: a film between two contacts, no gate,
no reference electrode, no optics. Three things have to be fixed before anything else can
be: which two-dimensional film, which analyte the part is rated for, and up to what relative
humidity the rating holds. The third is what actually kills chemiresistors in the field, and
it is decided here.

WHAT IS NOT CLAIMED, AND WHY
----------------------------
No resistance change. Not in ohms, not as dR/R, not as a percentage. A chemiresistive
response is a CONDUCTANCE change, which needs the charge transferred per adsorbed molecule
and a carrier-density-to-conductance relation for the film. `uma_sheet_adsorption` supplies
neither -- it returns an adsorption energy and a height. Turning an adsorption energy into a
dR/R would mean inventing both missing links, and the number would look entirely plausible.
So the response magnitude is out of scope here and is stated as such.

What an adsorption energy DOES settle is which molecule occupies the film. That is the
selectivity question, and selectivity against water is the one that decides whether a
chemiresistor works outside a dry box.

HOW SELECTIVITY BECOMES A HUMIDITY SPECIFICATION
------------------------------------------------
Competitive Langmuir adsorption of an analyte and water on one site type gives
    theta_analyte / theta_water = (p_analyte / p_water) * exp(margin / kT)
with `margin` the difference in binding free energy. Setting that ratio to one and solving
for the water partial pressure gives the relative humidity at which the interferent takes
the film away from the analyte -- a number that goes straight onto a data sheet.

The engine gives binding ENERGIES, not free energies, so the margin is bracketed by two
closures rather than asserted:

  A  enthalpic          the two guests lose the same entropy on adsorption
  B  Sackur-Tetrode     the analyte, being heavier, loses more translational entropy, and
                        that difference is charged against it

The SPREAD between those two closures is a measured uncertainty on the margin, not a
declared one. It is widened further by the engine's own measured head calibration, 0.76
+- 0.05 on four guests against experiment, and the decision is taken on the resulting
LOWER edge.

WHAT THE MODEL IS NOT ENTITLED TO ORDER
---------------------------------------
Two things, and both bite:

  * `SITE_DEGENERACY_EV = 0.02`. Graphene, Stone-Wales graphene and monovacancy graphene bind
    water within 6.1 and 3.1 meV of each other. They are TIED and this study says so; the
    film is chosen among them on provenance, not on a physisorption energy the model cannot
    resolve. Ammonia -- the single most published graphene chemiresistor analyte -- lands
    within 12 meV of water and is refused for the same reason.
  * the engine's calibration is withdrawn off carbon. MoS2 returns a perfectly ordinary
    `supported` verdict with a value and NO calibrated secondary. An absolute margin is what
    the exponential needs, so MoS2 carries no humidity rating here at all.

THE FILMS INDUSTRY ACTUALLY USES: THE CELL WAS THE SMALLER PROBLEM
------------------------------------------------------------------
rGO-epoxide, rGO-hydroxyl and Ti3C2(OH)2 MXene used to return `out_of_scope` here, on the
engine's vacuum-gap envelope gate. That gate is right -- the reference state parks the guest
10.0 A above the sheet and calls it isolated, and the potential's message-passing cutoff is
6.8 A, so 20.0 A of vacuum is a derived floor and not a preference -- and the reason those
three films failed it is that `workers/_sheet_library.py` writes every entry in a fixed 24.0 A
out-of-plane cell. A 9.43 A thick MXene has 14.57 A of vacuum in a 24 A cell and the refusal
was a library limitation, not a fact about the material.

They are now supplied instead as `crystal_structure` artifacts in a 29.93 A cell by
`tools/tall_cell_sheet.py`, which is the intake the engine already declares. Nothing was
weakened: same sheet, same in-plane cell, same in-plane fractional coordinates, same cartesian
buckling, only |a3| lengthened, and the height is the gate's own arithmetic (the 9.42836 A
MXene slab plus the 20.0 A floor plus 0.5 A of declared headroom). The route is controlled by
running graphene itself through it in the same taller cell, where it reproduces the
library-path energy to 2 micro-eV and the height to 1e-6 A.

THE VACUUM GATE NOW PASSES ON ALL THREE. Every one of them is still refused, and the reason is
the finding. The engine's rigid height scan runs 2.8 to 4.6 A above the slab's TOPMOST ATOM,
and on a decorated or terminated basal plane the topmost atom is an epoxide oxygen, a hydroxyl
hydrogen or an MXene -OH standing 1.3 to 2.0 A out of the plane. The window therefore sits
above the well: five of the six new runs put their minimum on the 2.8 A endpoint and the sixth
(water on rGO-epoxide) finds a 0.8 meV dimple at 3.68 A that a guest started at 4.5 A does not
return to. All six come back `inconclusive`, which is the correct verdict for a depth that is a
BOUND. That is an engine limitation -- the scan is referenced to the wrong plane for a rough
surface -- and it is not one a taller cell, or this study, can fix.

And underneath it, unchanged: all three films are OFF CARBON, so even a bracketed minimum would
carry no calibrated absolute, because the 0.76 +- 0.05 ratio was measured on water, benzene,
phenol and naphthalene on GRAPHENE and a humidity rating is exponential in an absolute margin.
Two independent fail-closed reasons, either of which alone forbids ranking these films against
graphene. What the taller cells changed is the study's stated gap: from "the sheet library
cannot present these films to the solver at all" to "the solver sees them, and returns bounds
it will not let anyone rank". Their withheld counterfactuals -- what borrowing carbon's
calibration would have produced -- are published, as MoS2's already were.

Acetone and ethanol, the two analytes a breath-sensing group would ask for first, come back
`inconclusive`: their minima sit at the low endpoint of the engine's 2.8-4.6 A scan, so the
depth is a bound and not a value. Their withheld bounds are retained and published as
counterfactuals, because they are LARGER than the analyte that was selected against them and
would have changed the answer.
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
sys.path.insert(0, str(LANE / "tools"))

from contract import digest, stable_bytes, verify   # noqa: E402
from lane import run_one                            # noqa: E402
from tall_cell_sheet import (CELL_HEIGHT_HEADROOM_ANGSTROM,  # noqa: E402
                             MIN_VACUUM_ANGSTROM, derived_cell_height, slab_geometry,
                             tall_cell_artifact)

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


STUDY_ID = _cfg("STUDY_ID", "chemiresistive_humidity_selectivity")
RECORD_SCHEMA = _cfg("RECORD_SCHEMA", "physroute.chemiresistive_humidity_selectivity.record.v1")
DECISION_SCHEMA = _cfg("DECISION_SCHEMA", "physroute.chemiresistive_humidity_selectivity.decision.v1")
# Raised from 3000 s. The three films the taller cells made evaluable are the biggest slabs
# this study has ever run -- Ti3C2(OH)2 at supercell 5 is 225 atoms against graphene's 50 --
# and they did not exist here before because the engine refused them on the envelope gate. A
# wall-clock budget is not a physical tolerance; nothing about the recipe or any gate moved.
WORKER_TIMEOUT_S = _cfg("WORKER_TIMEOUT_S", 9000.0)

# Records already on disk under runs/ are imported rather than re-solved when they match a
# request exactly and verify against their own contract hash. Content-addressed and
# hash-checked, so importing one cannot smuggle in a number: a tampered record fails
# `verify` and is skipped.
IMPORT_ROOTS = (LANE / "runs",)

# --------------------------------------------------------------------------- constants
#
# All declared, all textbook, and all re-derived independently in verify.py so that editing
# one of them in the decision file does not move the check that reads it.
BOLTZMANN_EV_PER_K = _cfg("BOLTZMANN_EV_PER_K", 8.617333262e-5)      # CODATA
TEMPERATURE_K = _cfg("TEMPERATURE_K", 298.15)                   # room temperature; a chemiresistor with no heater
AMBIENT_PRESSURE_PA = _cfg("AMBIENT_PRESSURE_PA", 101325.0)
ANALYTE_CONCENTRATION_PPMV = _cfg("ANALYTE_CONCENTRATION_PPMV", 1.0)         # the rating point, declared
# The design requirement the selection is taken against. 80 % RH is ordinary indoor and
# outdoor air; a part that cannot hold its rating there is not a field instrument.
REQUIRED_RELATIVE_HUMIDITY_PERCENT = _cfg("REQUIRED_RELATIVE_HUMIDITY_PERCENT", 80.0)
# This lane's convention: two candidates within 20 meV are not ordered by the model.
SITE_DEGENERACY_EV = _cfg("SITE_DEGENERACY_EV", 0.02)
# The engine's own measured omc-to-experiment ratio on carbon, from water, benzene, phenol
# and naphthalene on graphene: 4 of 4 ordering correct across a sevenfold range. The spread
# is the measured one, which is why it may be propagated.
HEAD_CALIBRATION = _cfg("HEAD_CALIBRATION", 0.76)
HEAD_CALIBRATION_SPREAD = _cfg("HEAD_CALIBRATION_SPREAD", 0.05)
# The window the engine declares a physisorption minimum to live in.
PHYSISORPTION_WINDOW_A = _cfg("PHYSISORPTION_WINDOW_A", (2.6, 4.2))

# The interferent. Water on graphene is inside the engine's measured calibration set, which
# is the whole reason this comparison is allowed to be made at all.
INTERFERENT = _cfg("INTERFERENT", {
    "id": "water",
    "guest_code": 8,
    "molar_mass_g_per_mol": 18.015,
    "role": "the interferent that decides whether a chemiresistor works outside a dry box",
})

ANALYTES = _cfg("ANALYTES", [
    {"id": "toluene", "guest_code": 86, "molar_mass_g_per_mol": 92.141,
     "why": "an aromatic BTEX vapour with an occupational limit at the ppm this study rates; "
            "the closest analyte to the aromatics the engine's calibration was measured on"},
    {"id": "formaldehyde", "guest_code": 119, "molar_mass_g_per_mol": 30.026,
     "why": "the indoor-air carbonyl every low-cost sensor claims, and the smallest analyte "
            "here that still returns a value"},
    {"id": "acetone", "guest_code": 258, "molar_mass_g_per_mol": 58.079,
     "why": "the breath ketone a diabetes screen would target; asked for first and refused"},
    {"id": "ethanol", "guest_code": 131, "molar_mass_g_per_mol": 46.069,
     "why": "the standard interferent-or-target of every VOC sensor datasheet"},
    {"id": "ammonia", "guest_code": 375, "molar_mass_g_per_mol": 17.031,
     "why": "the most published graphene chemiresistor analyte of all"},
])

SHEETS = _cfg("SHEETS", [
    {"id": "graphene", "sheet_code": 0, "supercell_size": 5, "family": "carbon",
     "why": "the pristine film and the one the 0.76 calibration was measured on"},
    {"id": "graphene_stone_wales", "sheet_code": 23, "supercell_size": 1, "family": "carbon",
     "why": "a 5-7-7-5 topological defect: carbon-only, so the calibration still applies, "
            "and the cheapest test of whether defect engineering buys selectivity"},
    {"id": "graphene_monovacancy", "sheet_code": 24, "supercell_size": 1, "family": "carbon",
     "why": "a missing carbon: the most reactive carbon-only defect the library has"},
    {"id": "MoS2", "sheet_code": 2, "supercell_size": 5, "family": "tmd",
     "why": "the semiconducting film the chemiresistor literature reaches for after "
            "graphene; the test of what happens when the calibration is withdrawn"},
    {"id": "rGO_epoxide_0p25ML", "sheet_code": 19, "supercell_size": 1,
     "family": "graphene_oxide", "tall_cell": True,
     "why": "reduced graphene oxide with epoxide coverage -- the film most real "
            "chemiresistors are actually made of"},
    {"id": "rGO_hydroxyl_0p25ML", "sheet_code": 21, "supercell_size": 1,
     "family": "graphene_oxide", "tall_cell": True,
     "why": "the hydroxylated variant, where water has an explicit hydrogen-bond partner"},
    {"id": "Ti3C2OH2_MXene", "sheet_code": 15, "supercell_size": 5, "family": "mxene",
     "tall_cell": True,
     "why": "a hydroxyl-terminated MXene, the current favourite for room-temperature "
            "chemiresistive gas sensing"},
])

# ------------------------------------------------------------------- the taller cells
#
# The three films marked `tall_cell` are the ones the shelved 24.0 A cell refuses. They are
# supplied as `crystal_structure` artifacts instead, at a height taken from the gate's own
# arithmetic rather than chosen: the thickest of them plus the engine's 20.0 A vacuum floor
# plus a declared 0.5 A of headroom. `sheet_code` is still passed alongside, unchanged, even
# though the engine ignores it once an artifact is present -- so the retained record says on
# its face which library entry each cell stands in for, and verify.py re-derives the whole
# equivalence from `_sheet_library` directly.
TALL_CELL_SHEET_CODES = _cfg("TALL_CELL_SHEET_CODES", [15, 19, 21])
CELL_HEIGHT_A = derived_cell_height(TALL_CELL_SHEET_CODES)
# The control on the route itself. Graphene already clears the floor at 24.0 A, so running it
# through the artifact path in the SAME 29.93 A cell is a comparison against a known answer:
# without it, a new number on a new film proves nothing. It is deliberately NOT a candidate
# film -- graphene is already in the table once, and entering it twice would manufacture a
# fourth tied leader out of the same material.
CONTROL_FILM = _cfg("CONTROL_FILM", "graphene_tall_cell")
CONTROL_SHEET_CODE = _cfg("CONTROL_SHEET_CODE", 0)
CONTROL_SUPERCELL_SIZE = _cfg("CONTROL_SUPERCELL_SIZE", 5)
CONTROL_AGAINST = _cfg("CONTROL_AGAINST", "graphene")
CONTROL_GUESTS = _cfg("CONTROL_GUESTS", ("water", "toluene"))
# Both cells present more than 20 A of vacuum and the potential's message passing stops at
# 6.8 A, so the two paths should agree to numerical noise, not merely closely. 1 meV is two
# orders of magnitude below the 20 meV this study refuses to resolve at all.
CONTROL_TOLERANCE_EV = _cfg("CONTROL_TOLERANCE_EV", 0.001)

# Which (sheet, guest) pairs are solved. The carbon family carries the decision, so it gets
# the interferent and both analytes that return a value; the refused analytes are run on
# graphene only, because a refusal does not need to be reproduced on three films to be a
# refusal; MoS2 gets the interferent and the selected-analyte candidate so that the withheld
# counterfactual can be published rather than merely mentioned.
CARBON_SHEETS = _cfg("CARBON_SHEETS", ("graphene", "graphene_stone_wales", "graphene_monovacancy"))
# The declared tie-break among films the model does not order. Provenance, not physics: it is
# the film the 0.76 +- 0.05 calibration was measured on.
PROVENANCE_FILM = _cfg("PROVENANCE_FILM", "graphene")
VALUED_ANALYTES = _cfg("VALUED_ANALYTES", ("toluene", "formaldehyde"))
REFUSED_ANALYTES = _cfg("REFUSED_ANALYTES", ("acetone", "ethanol", "ammonia"))


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(stable_bytes(value))


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def secondary(record: dict[str, Any], name: str) -> float | None:
    """Read a diagnostic secondary, tolerating a deliberately absent one.

    `calibrated_adsorption_energy_eV` is present with a null value when the engine withholds
    it off carbon. That is a correct abstention rather than a missing field, so this returns
    None instead of raising -- a reader that raised here would turn the engine's refusal into
    a crash.
    """
    for item in record.get("secondary_observables", []):
        if item.get("name") == name:
            value = item.get("value")
            if value is None:
                return None
            value = float(value)
            return value if math.isfinite(value) else None
    return None


def gate_status(record: dict[str, Any], name: str) -> str | None:
    for item in record.get("gates", []):
        if item.get("name") == name:
            return item.get("status")
    return None


def saturation_vapour_pressure_pa(temperature_k: float) -> float:
    """Buck (1981) over liquid water. Closed form, so verify.py recomputes it."""
    celsius = temperature_k - 273.15
    return 611.21 * math.exp(
        (18.678 - celsius / 234.5) * (celsius / (257.14 + celsius))
    )


# --------------------------------------------------------------------------- dispatch


def _matching_record(path: Path, supplied: dict[str, Any],
                     artifacts: list[dict[str, Any]]) -> dict[str, Any] | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    record = payload.get("record") if isinstance(payload.get("record"), dict) else payload
    if not isinstance(record, dict):
        return None
    if record.get("contract") != "physroute.candidate_result.v2":
        return None
    if record.get("engine", {}).get("id") != "uma_sheet_adsorption":
        return None
    if record.get("request", {}).get("supplied") != supplied:
        return None
    # The ARTIFACTS as well as the params. `sheet_code` is passed unchanged alongside a supplied
    # cell and the engine ignores it, so a library-path record and an artifact-path record for
    # the same film have IDENTICAL `supplied` blocks. Matching on params alone would import the
    # 24 A answer for a 29.93 A request, silently, and the two are different runs.
    if [a.get("content_sha256") for a in record.get("request", {}).get("artifacts", [])] \
            != [a.get("content_sha256") for a in artifacts]:
        return None
    if not verify(record):
        return None
    # A run that ran out of wall clock is not a finding and must not be reused as one: it would
    # be imported forever, and the film it was about would carry a timeout instead of an answer.
    if record.get("verdict") == "budget_exceeded":
        return None
    return record


def reusable(supplied: dict[str, Any],
             artifacts: list[dict[str, Any]]) -> dict[str, Any] | None:
    for root in (RECORDS, *IMPORT_ROOTS):
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*.json")):
            record = _matching_record(path, supplied, artifacts)
            if record is not None:
                return record
    return None


def execute(case: str, supplied: dict[str, Any], *, reuse: bool,
            artifacts: list[dict[str, Any]] | None = None) -> tuple[dict, Path, bool]:
    artifacts = list(artifacts or [])
    record = reusable(supplied, artifacts) if reuse else None
    imported = record is not None
    if record is None:
        record = run_one("uma_sheet_adsorption", supplied, timeout=WORKER_TIMEOUT_S,
                         artifacts=artifacts)
    # A non-supported record is retained on purpose: the refusals are the finding, and a
    # pipeline that raised here would delete its own evidence.
    for key in ("duration_seconds", "case_id", "case_title", "case_scenario", "case_source",
                "case_expectation", "worker_stderr_tail"):
        record.pop(key, None)
    path = RECORDS / f"uma_sheet_adsorption__{case}__{record['result_sha256']}.json"
    write_json(path, {
        "schema": RECORD_SCHEMA,
        "study_id": STUDY_ID,
        "case_id": case,
        "engine": "uma_sheet_adsorption",
        "record": record,
        "record_sha256": record["result_sha256"],
        "request_sha256": record["request_sha256"],
    })
    return record, path, imported


# --------------------------------------------------------------------------- arithmetic


def margins(analyte_cal_eV: float, water_cal_eV: float, molar_mass: float,
            kT_eV: float) -> dict[str, float]:
    """Both closures, the propagated head calibration, and the fail-closed lower edge."""
    margin_a = abs(analyte_cal_eV) - abs(water_cal_eV)
    entropy_penalty = kT_eV * 1.5 * math.log(
        molar_mass / INTERFERENT["molar_mass_g_per_mol"])
    margin_b = margin_a - entropy_penalty
    head = abs(margin_a) * (HEAD_CALIBRATION_SPREAD / HEAD_CALIBRATION)
    return {
        "margin_enthalpic_closure_eV": margin_a,
        "differential_translational_entropy_penalty_eV": entropy_penalty,
        "margin_sackur_tetrode_closure_eV": margin_b,
        "closure_spread_eV": abs(margin_a - margin_b),
        "head_calibration_half_width_eV": head,
        "margin_lower_edge_eV": margin_b - head,
    }


def humidity_tolerance(margin_low_eV: float, kT_eV: float, p_analyte_pa: float,
                       p_saturation_pa: float) -> float:
    """The RH at which theta_analyte = theta_water, in percent. May exceed 100."""
    return 100.0 * p_analyte_pa * math.exp(margin_low_eV / kT_eV) / p_saturation_pa


# --------------------------------------------------------------------------- pipeline


def run(reuse: bool) -> dict[str, Any]:
    kT_eV = BOLTZMANN_EV_PER_K * TEMPERATURE_K
    p_analyte = AMBIENT_PRESSURE_PA * ANALYTE_CONCENTRATION_PPMV * 1.0e-6
    p_saturation = saturation_vapour_pressure_pa(TEMPERATURE_K)

    by_sheet = {sheet["id"]: sheet for sheet in SHEETS}
    by_analyte = {analyte["id"]: analyte for analyte in ANALYTES}

    evidence: list[dict[str, Any]] = []
    solved: dict[tuple[str, str], dict[str, Any]] = {}

    # One artifact per film that needs one, built once. The validator inside `make_artifact`
    # runs here, so a bad cell is refused before any potential loads.
    artifacts_by_film: dict[str, list[dict[str, Any]]] = {
        sheet["id"]: [tall_cell_artifact(sheet["sheet_code"], CELL_HEIGHT_A)]
        for sheet in SHEETS if sheet.get("tall_cell")}
    control_artifacts = [tall_cell_artifact(CONTROL_SHEET_CODE, CELL_HEIGHT_A)]

    def dispatch(sheet_id: str, guest_id: str, guest_code: int, role: str,
                 relevance: str, *, sheet_code: int | None = None,
                 supercell_size: int | None = None,
                 artifacts: list[dict[str, Any]] | None = None) -> None:
        sheet = by_sheet.get(sheet_id)
        supplied = {
            "guest_code": guest_code,
            "sheet_code": sheet["sheet_code"] if sheet else sheet_code,
            "supercell_size": sheet["supercell_size"] if sheet else supercell_size}
        supplied_artifacts = (artifacts if artifacts is not None
                              else artifacts_by_film.get(sheet_id, []))
        case = f"{sheet_id}__{guest_id}"
        record, path, imported = execute(case, supplied, reuse=reuse,
                                         artifacts=supplied_artifacts)
        item = {
            "case_id": case,
            "engine": "uma_sheet_adsorption",
            "engine_id": "uma_sheet_adsorption",
            "role": role,
            "record_path": str(path.relative_to(HERE)),
            "record_sha256": record["result_sha256"],
            "record_file_sha256": file_sha256(path),
            "sha256": file_sha256(path),
            "solver_version": record["engine"]["version"],
            "verdict": record["verdict"],
            "imported_without_resolving": imported,
            "application_relevance": relevance,
            "application_input_bindings": supplied,
            # Which intake this case used. A library-path and an artifact-path run for the
            # same film carry identical `supplied` blocks, so this is the field that says
            # which cell the number is about.
            "supplied_as_crystal_structure_artifact": bool(supplied_artifacts),
            "supplied_cell_height_A": (CELL_HEIGHT_A if supplied_artifacts else None),
            "artifact_content_sha256": (supplied_artifacts[0]["content_sha256"]
                                        if supplied_artifacts else None),
        }
        evidence.append(item)
        solved[(sheet_id, guest_id)] = {
            "record": record,
            "supplied": supplied,
            "record_path": item["record_path"],
        }

    # --- the interferent on every candidate film ------------------------------------
    for sheet in SHEETS:
        dispatch(sheet["id"], INTERFERENT["id"], INTERFERENT["guest_code"],
                 "decision_path" if sheet["id"] in CARBON_SHEETS else "negative_control",
                 f"water on {sheet['id']}: the humidity interferent this design is rated "
                 f"against")
    # --- the analytes that return a value, on the whole carbon family ---------------
    for sheet_id in CARBON_SHEETS:
        for analyte_id in VALUED_ANALYTES:
            dispatch(sheet_id, analyte_id, by_analyte[analyte_id]["guest_code"],
                     "decision_path",
                     f"{analyte_id} on {sheet_id}: a candidate analyte for the rating")
    # --- the analytes that are refused, on the reference film only ------------------
    for analyte_id in REFUSED_ANALYTES:
        dispatch("graphene", analyte_id, by_analyte[analyte_id]["guest_code"],
                 "negative_control",
                 f"{analyte_id} on graphene: retained because the engine refuses it and the "
                 f"withheld bound would have entered the ranking")
    # --- the withdrawn-calibration films, with the strongest analyte ------------------
    #
    # MoS2 and the three films the taller cells made evaluable. All four are off carbon, so the
    # engine gives them a value and withholds the calibrated absolute; running the selected
    # analyte on each is what lets the withheld counterfactual be PUBLISHED -- what borrowing
    # carbon's 0.76 would have produced, and whether it would have beaten the selection --
    # rather than merely mentioned.
    for sheet in SHEETS:
        if sheet["family"] == "carbon":
            continue
        dispatch(sheet["id"], "toluene", by_analyte["toluene"]["guest_code"],
                 "negative_control",
                 f"toluene on {sheet['id']}: retained so the counterfactual that borrowing "
                 f"carbon's calibration would produce can be published rather than merely "
                 f"mentioned")
    # --- the control on the artifact route itself -------------------------------------
    #
    # Graphene, the film the calibration was measured on, through the SAME artifact path in the
    # SAME 29.93 A cell. It already clears the vacuum floor at 24.0 A, so the two paths must
    # agree; without this the taller-cell numbers on the new films are a new method with no
    # reference point.
    for guest_id in CONTROL_GUESTS:
        dispatch(CONTROL_FILM, guest_id, by_analyte[guest_id]["guest_code"]
                 if guest_id in by_analyte else INTERFERENT["guest_code"],
                 # `independent_validation`, which is what it is: the same physical question
                 # answered through the other intake. `studies/portfolio.py` accepts exactly
                 # three evidence roles and "control" is not one of them.
                 "independent_validation",
                 f"{guest_id} on graphene supplied as a {CELL_HEIGHT_A} A crystal_structure "
                 f"artifact: the control that the taller-cell intake reproduces the "
                 f"library-path answer for a sheet that already worked",
                 sheet_code=CONTROL_SHEET_CODE, supercell_size=CONTROL_SUPERCELL_SIZE,
                 artifacts=control_artifacts)

    # ---------------------------------------------------------------- eligibility ----
    #
    # Fail-closed, in this order. Each step names why a candidate leaves the arithmetic, and
    # a candidate that leaves it carries NO margin and NO humidity number -- not a
    # pessimistic one, none.
    films: dict[str, Any] = {}
    for sheet in SHEETS:
        water = solved[(sheet["id"], INTERFERENT["id"])]["record"]
        entry: dict[str, Any] = {
            "why_a_candidate": sheet["why"],
            "sheet_code": sheet["sheet_code"],
            "supercell_size": sheet["supercell_size"],
            "declared_family": sheet["family"],
            "water_verdict": water["verdict"],
            "water_energy_omc_eV": water["observable"]["value"],
            "water_energy_calibrated_eV": secondary(
                water, "calibrated_adsorption_energy_eV"),
            "water_height_angstrom": secondary(water, "adsorption_height_angstrom"),
            "calibration_gate": gate_status(
                water, "the_calibration_applies_to_this_sheet"),
            "supercell_gate": gate_status(
                water, "supercell_size_within_recommended_range"),
            "vacuum_gate": gate_status(water, "the_vacuum_gap_is_wide_enough"),
        }
        # Provenance of the cell this film was evaluated in, for the three that could not be
        # evaluated at all out of the library. Measured from the library entry, not asserted.
        if sheet.get("tall_cell"):
            geometry = slab_geometry(sheet["sheet_code"])
            entry["supplied_as_crystal_structure_artifact"] = True
            entry["cell_provenance"] = {
                "source": "workers/_sheet_library.py",
                "source_sheet_code": sheet["sheet_code"],
                "source_sheet_name": geometry["name"],
                "library_cell_extent_A": geometry["cell_extent_A"],
                "slab_thickness_A": geometry["slab_thickness_A"],
                "vacuum_in_the_library_cell_A": geometry["vacuum_A"],
                "supplied_cell_extent_A": CELL_HEIGHT_A,
                "vacuum_in_the_supplied_cell_A": CELL_HEIGHT_A
                - geometry["slab_thickness_A"],
                "engine_vacuum_floor_A": MIN_VACUUM_ANGSTROM,
                "artifact_content_sha256":
                    artifacts_by_film[sheet["id"]][0]["content_sha256"],
                "what_changed": (
                    "only |a3|. Same symbols in the same order, same a1 and a2, same in-plane "
                    "fractional coordinates, same cartesian buckling about the slab "
                    "mid-plane, same declared family. verify.py re-derives all of that "
                    "against _sheet_library directly"),
                "generated_by": "tools/tall_cell_sheet.py",
            }
        else:
            entry["supplied_as_crystal_structure_artifact"] = False
            entry["cell_provenance"] = None
        if water["verdict"] != "supported":
            entry["eligible_for_a_humidity_rating"] = False
            entry["ineligible_because"] = (
                f"the engine returned {water['verdict']} for water on this film, so any depth "
                f"it published is a bound and not a value: "
                + "; ".join(g["name"] for g in water["gates"] if g["status"] == "failed"))
        elif entry["water_energy_calibrated_eV"] is None:
            entry["eligible_for_a_humidity_rating"] = False
            entry["ineligible_because"] = (
                "the engine returned a value but WITHHELD the calibrated absolute, because "
                f"the 0.76 +- 0.05 ratio was measured on carbon and this film is family "
                f"'{sheet['family']}'. A humidity rating is exponential in an ABSOLUTE "
                "margin, so a raw-only energy cannot produce one")
        else:
            entry["eligible_for_a_humidity_rating"] = True
            entry["ineligible_because"] = None
        films[sheet["id"]] = entry

    eligible_films = [k for k in films if films[k]["eligible_for_a_humidity_rating"]]

    # ------------------------------------------------------------------- candidates ----
    candidates: dict[str, Any] = {}
    for (sheet_id, guest_id), payload in sorted(solved.items()):
        if guest_id == INTERFERENT["id"] or sheet_id == CONTROL_FILM:
            continue
        analyte = by_analyte[guest_id]
        record = payload["record"]
        film = films[sheet_id]
        key = f"{sheet_id}__{guest_id}"
        entry: dict[str, Any] = {
            "film": sheet_id,
            "analyte": guest_id,
            "why_this_analyte": analyte["why"],
            "molar_mass_g_per_mol": analyte["molar_mass_g_per_mol"],
            "verdict": record["verdict"],
            "energy_omc_eV": record["observable"]["value"],
            "energy_calibrated_eV": secondary(record, "calibrated_adsorption_energy_eV"),
            "height_angstrom": secondary(record, "adsorption_height_angstrom"),
            "failed_gates": [g["name"] for g in record["gates"] if g["status"] == "failed"],
        }
        if record["verdict"] != "supported":
            entry["ranked"] = False
            entry["excluded_because"] = (
                f"the engine returned {record['verdict']}: "
                + "; ".join(entry["failed_gates"])
                + ". The published depth is a bound, not a value, so it may not be ranked")
        elif not film["eligible_for_a_humidity_rating"]:
            entry["ranked"] = False
            entry["excluded_because"] = (
                f"the film is not eligible: {film['ineligible_because']}")
        elif entry["energy_calibrated_eV"] is None:
            entry["ranked"] = False
            entry["excluded_because"] = (
                "the calibrated absolute is withheld for this analyte on this film")
        else:
            entry["ranked"] = True
            entry["excluded_because"] = None
            entry.update(margins(entry["energy_calibrated_eV"],
                                 film["water_energy_calibrated_eV"],
                                 analyte["molar_mass_g_per_mol"], kT_eV))
            entry["margin_resolved_against_site_degeneracy"] = (
                entry["margin_lower_edge_eV"] > SITE_DEGENERACY_EV)
            if entry["margin_resolved_against_site_degeneracy"]:
                entry["humidity_tolerance_RH_percent"] = humidity_tolerance(
                    entry["margin_lower_edge_eV"], kT_eV, p_analyte, p_saturation)
            else:
                # A margin the model cannot resolve produces no humidity number. Publishing
                # one computed from an unresolved margin would be the whole failure mode.
                entry["humidity_tolerance_RH_percent"] = None
            entry["meets_the_humidity_requirement"] = bool(
                entry["humidity_tolerance_RH_percent"] is not None
                and entry["humidity_tolerance_RH_percent"]
                >= REQUIRED_RELATIVE_HUMIDITY_PERCENT)
            entry["works_in_saturated_air"] = bool(
                entry["humidity_tolerance_RH_percent"] is not None
                and entry["humidity_tolerance_RH_percent"] >= 100.0)
        candidates[key] = entry

    qualified = {k: v for k, v in candidates.items()
                 if v["ranked"] and v.get("meets_the_humidity_requirement")}

    # ------------------------------------------------------- the film-family tie ----
    #
    # Every pair of eligible films is compared on the SAME analyte and declared tied when the
    # gap is inside the 20 meV the model cannot resolve. This is written down as data rather
    # than avoided, so verify.py can recompute it and refuse a decision that ranks a tied
    # pair.
    film_ties: list[dict[str, Any]] = []
    for analyte_id in VALUED_ANALYTES:
        rows = {sid: candidates[f"{sid}__{analyte_id}"] for sid in eligible_films
                if f"{sid}__{analyte_id}" in candidates
                and candidates[f"{sid}__{analyte_id}"]["ranked"]}
        names = sorted(rows)
        for i, left in enumerate(names):
            for right in names[i + 1:]:
                gap = abs(rows[left]["margin_lower_edge_eV"]
                          - rows[right]["margin_lower_edge_eV"])
                film_ties.append({
                    "analyte": analyte_id, "films": [left, right],
                    "margin_gap_eV": gap,
                    "tied_by_site_degeneracy": gap <= SITE_DEGENERACY_EV,
                })
    # Also on the interferent alone, which is the comparison a humidity argument is most
    # tempted to make.
    water_ties: list[dict[str, Any]] = []
    names = sorted(eligible_films)
    for i, left in enumerate(names):
        for right in names[i + 1:]:
            gap = abs(abs(films[left]["water_energy_calibrated_eV"])
                      - abs(films[right]["water_energy_calibrated_eV"]))
            water_ties.append({
                "films": [left, right], "water_affinity_gap_eV": gap,
                "tied_by_site_degeneracy": gap <= SITE_DEGENERACY_EV,
            })

    all_films_tied = all(row["tied_by_site_degeneracy"] for row in film_ties + water_ties)

    # ----------------------------------------------------------------- selection ----
    #
    # The analyte is chosen on the lower edge of the margin, which is the only quantity here
    # that both closures and the measured head calibration agree is at least that large.
    selected_analyte = None
    leaders: list[str] = []
    resolvably_worse: list[dict[str, Any]] = []
    tie_break = "no candidate qualified, so nothing was tie-broken"
    selected_film = None
    if qualified:
        best_key = max(qualified, key=lambda k: qualified[k]["margin_lower_edge_eV"])
        best_margin = qualified[best_key]["margin_lower_edge_eV"]
        selected_analyte = qualified[best_key]["analyte"]

        # The film, and the one place this study could most easily lie to itself. The best
        # film wins by 4.5 meV over the next, which is INSIDE the 20 meV the model does not
        # order in -- so "largest margin" is not a legitimate tie-break between them. Every
        # film within the floor of the leader is a leader, and the choice among leaders is
        # made on declared provenance instead.
        same_analyte = {k: v for k, v in qualified.items()
                        if v["analyte"] == selected_analyte}
        leaders = sorted(k.split("__")[0] for k, v in same_analyte.items()
                         if best_margin - v["margin_lower_edge_eV"] <= SITE_DEGENERACY_EV)
        if PROVENANCE_FILM in leaders:
            selected_film = PROVENANCE_FILM
            tie_break = (
                f"the leading films are inside the {SITE_DEGENERACY_EV * 1000:.0f} meV "
                f"site-degeneracy floor of each other, so the model does not order them and "
                f"the largest margin is not a legitimate tie-break. {PROVENANCE_FILM} is "
                f"taken on declared provenance: it is the film the 0.76 +- 0.05 calibration "
                f"was measured on, and the only candidate supplied as a primitive cell and "
                f"therefore the only one whose record carries no supercell envelope warning")
        else:
            selected_film = best_key.split("__")[0]
            tie_break = (
                f"{PROVENANCE_FILM} is not inside the "
                f"{SITE_DEGENERACY_EV * 1000:.0f} meV site-degeneracy floor of the leader, "
                f"so the ordering is resolved and the largest lower-edge margin decides")

        # Films the model DOES order below the selection, with what the ordering costs. This
        # is a resolved rejection, not a tie: the deficit is larger than the floor.
        for key, body in sorted(same_analyte.items()):
            film_id = key.split("__")[0]
            deficit = (candidates[f"{selected_film}__{selected_analyte}"][
                "margin_lower_edge_eV"] - body["margin_lower_edge_eV"])
            if deficit <= SITE_DEGENERACY_EV:
                continue
            resolvably_worse.append({
                "film": film_id,
                "margin_deficit_eV": deficit,
                "occupancy_ratio_penalty": math.exp(deficit / kT_eV),
                "humidity_tolerance_RH_percent": body["humidity_tolerance_RH_percent"],
                "detail": (
                    f"resolved below the selection by {deficit * 1000:.1f} meV, past the "
                    f"{SITE_DEGENERACY_EV * 1000:.0f} meV floor, which costs a factor of "
                    f"{math.exp(deficit / kT_eV):.0f} in the analyte-to-water occupancy "
                    f"ratio at the same humidity"),
            })

    selected_key = f"{selected_film}__{selected_analyte}"
    selected = candidates.get(selected_key)
    if selected is None:
        # No dead code pretending to handle a path that was never taken. If nothing clears
        # the humidity requirement on a film the engine will calibrate, this study has no
        # design to select and has to be re-registered as a `scientific_abstention` -- which
        # is a decision for a human, not something to paper over with a pessimistic number.
        raise SystemExit(
            f"no (film, analyte) pair cleared the "
            f"{REQUIRED_RELATIVE_HUMIDITY_PERCENT:.0f} %RH requirement on a film whose "
            f"calibrated absolute the engine publishes. eligible films: "
            f"{sorted(eligible_films)}; refused candidates: "
            f"{sorted(k for k, v in candidates.items() if not v['ranked'])}. This study "
            f"must be re-registered as a scientific_abstention rather than forced to "
            f"select something.")

    # ----------------------------------------------------- withheld counterfactuals ----
    #
    # Same discipline as studies/pem_mea_cathode_gdl: the numbers that were refused are
    # written down, so that whether refusing changed the answer is a fact on the page rather
    # than a claim in prose.
    counterfactuals: list[dict[str, Any]] = []
    for key, entry in sorted(candidates.items()):
        if entry["ranked"] or entry["energy_omc_eV"] is None:
            continue
        borrowed = entry["energy_omc_eV"] / HEAD_CALIBRATION
        water_cal = films[entry["film"]]["water_energy_calibrated_eV"]
        if water_cal is None:
            water_raw = films[entry["film"]]["water_energy_omc_eV"]
            water_cal = None if water_raw is None else water_raw / HEAD_CALIBRATION
        if water_cal is None:
            counterfactuals.append({
                "candidate": key, "why_refused": entry["excluded_because"],
                "counterfactual_possible": False,
                "detail": "no energy was published for the interferent on this film either, "
                          "so not even a wrong number can be constructed",
            })
            continue
        block = margins(borrowed, water_cal, by_analyte[entry["analyte"]][
            "molar_mass_g_per_mol"], kT_eV)
        resolved = block["margin_lower_edge_eV"] > SITE_DEGENERACY_EV
        counterfactuals.append({
            "candidate": key,
            "why_refused": entry["excluded_because"],
            "counterfactual_possible": True,
            "borrowed_calibration": HEAD_CALIBRATION,
            "withheld_calibrated_energy_eV": borrowed,
            "withheld_margin_lower_edge_eV": block["margin_lower_edge_eV"],
            "withheld_humidity_tolerance_RH_percent": (
                humidity_tolerance(block["margin_lower_edge_eV"], kT_eV, p_analyte,
                                   p_saturation) if resolved else None),
            "would_have_been_resolved": resolved,
            "would_have_beaten_the_selected_design": bool(
                selected is not None and resolved
                and block["margin_lower_edge_eV"] > selected["margin_lower_edge_eV"]),
        })

    # ------------------------------------------- the control on the taller-cell route ----
    #
    # Graphene through the artifact intake in the same 29.93 A cell, against graphene through
    # the library intake in its 24.0 A one. Both clear the vacuum floor and the potential's
    # message passing stops at 6.8 A, so the two must agree to numerical noise. This is the
    # only reason to believe the taller-cell numbers on the three new films at all.
    control_comparisons: list[dict[str, Any]] = []
    for guest_id in CONTROL_GUESTS:
        library_record = solved[(CONTROL_AGAINST, guest_id)]["record"]
        artifact_record = solved[(CONTROL_FILM, guest_id)]["record"]
        left = library_record["observable"]["value"]
        right = artifact_record["observable"]["value"]
        left_h = secondary(library_record, "adsorption_height_angstrom")
        right_h = secondary(artifact_record, "adsorption_height_angstrom")
        control_comparisons.append({
            "guest": guest_id,
            "library_path_case": f"{CONTROL_AGAINST}__{guest_id}",
            "artifact_path_case": f"{CONTROL_FILM}__{guest_id}",
            "library_path_verdict": library_record["verdict"],
            "artifact_path_verdict": artifact_record["verdict"],
            "library_path_energy_omc_eV": left,
            "artifact_path_energy_omc_eV": right,
            "absolute_difference_eV": (None if left is None or right is None
                                       else abs(right - left)),
            "library_path_height_angstrom": left_h,
            "artifact_path_height_angstrom": right_h,
            "height_difference_angstrom": (None if left_h is None or right_h is None
                                           else abs(right_h - left_h)),
            "agrees_within_tolerance": bool(
                left is not None and right is not None
                and abs(right - left) <= CONTROL_TOLERANCE_EV
                and library_record["verdict"] == artifact_record["verdict"]),
        })
    control_margin = None
    if all(row["agrees_within_tolerance"] for row in control_comparisons):
        control_margin = margins(
            solved[(CONTROL_FILM, "toluene")]["record"]["observable"]["value"]
            / HEAD_CALIBRATION,
            solved[(CONTROL_FILM, "water")]["record"]["observable"]["value"]
            / HEAD_CALIBRATION,
            by_analyte["toluene"]["molar_mass_g_per_mol"], kT_eV)["margin_lower_edge_eV"]
    artifact_route_control = {
        "why": ("a new number on a new film proves nothing without a reference point. Graphene "
                "already clears the engine's vacuum floor in the library's 24.0 A cell, so "
                "putting it through the taller-cell artifact intake tests the ROUTE against a "
                "known answer rather than testing a new material"),
        "sheet_code": CONTROL_SHEET_CODE,
        "supercell_size": CONTROL_SUPERCELL_SIZE,
        "compared_against_film": CONTROL_AGAINST,
        "library_cell_extent_A": slab_geometry(CONTROL_SHEET_CODE)["cell_extent_A"],
        "artifact_cell_extent_A": CELL_HEIGHT_A,
        "cell_height_arithmetic": (
            f"the thickest sheet supplied this way is sheet_code 15, "
            f"Ti3C2(OH)2, whose slab is "
            f"{slab_geometry(15)['slab_thickness_A']:.5f} A thick. That plus the engine's "
            f"derived {MIN_VACUUM_ANGSTROM} A vacuum floor is "
            f"{slab_geometry(15)['slab_thickness_A'] + MIN_VACUUM_ANGSTROM:.5f} A, and the "
            f"height used is that plus a declared {CELL_HEIGHT_HEADROOM_ANGSTROM} A of "
            f"headroom for the guest's own out-of-plane extent against the 6.8 A "
            f"message-passing cutoff: {CELL_HEIGHT_A} A"),
        "tolerance_eV": CONTROL_TOLERANCE_EV,
        "comparisons": control_comparisons,
        "route_reproduces_the_library_path": all(
            row["agrees_within_tolerance"] for row in control_comparisons),
        "reproduced_margin_lower_edge_eV": control_margin,
        "what_this_does_not_show": (
            "that the 0.76 +- 0.05 calibration transfers off carbon. It does not, and this "
            "control is not about that: it shows the taller-cell INTAKE returns the same "
            "number as the library intake for the same sheet, nothing more"),
    }

    # ------------------------------------------------------------------ decision ----
    decision: dict[str, Any] = {
        "schema": DECISION_SCHEMA,
        "study_id": STUDY_ID,
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "selected_design": {
            "sensing_film": selected_film,
            "film_family": films[selected_film]["declared_family"],
            "rated_analyte": selected_analyte,
            "rated_concentration_ppmv": ANALYTE_CONCENTRATION_PPMV,
            "operating_temperature_K": TEMPERATURE_K,
            "maximum_operating_relative_humidity_percent": min(
                100.0, selected["humidity_tolerance_RH_percent"]),
            "humidity_tolerance_RH_percent_unclipped":
                selected["humidity_tolerance_RH_percent"],
            "works_in_saturated_air": selected["works_in_saturated_air"],
            "humidity_headroom_over_saturation": (
                selected["humidity_tolerance_RH_percent"] / 100.0),
            "selectivity_margin_lower_edge_eV": selected["margin_lower_edge_eV"],
            "selectivity_margin_interval_eV": [
                selected["margin_sackur_tetrode_closure_eV"],
                selected["margin_enthalpic_closure_eV"]],
            "film_tie_break": tie_break,
            "films_tied_with_the_selection": [sid for sid in leaders
                                              if sid != selected_film],
            "films_resolvably_worse_than_the_selection": resolvably_worse,
            "basis": (
                "the largest lower-edge selectivity margin over water among the analytes "
                "the engine is willing to give a value for, on a film whose calibrated "
                "absolute the engine is willing to publish, converted to a humidity limit "
                "through a competitive Langmuir occupancy ratio"),
        },
        "selection_objective": {
            "quantity": "maximum_operating_relative_humidity_percent",
            "direction": "maximise, subject to the margin being resolved",
            "requirement_relative_humidity_percent": REQUIRED_RELATIVE_HUMIDITY_PERCENT,
            "why": (
                "a chemiresistor's field failure is humidity, not sensitivity. The film that "
                "holds its analyte against the most water vapour is the right one, and the "
                "humidity at which water takes the film is a datasheet line rather than a "
                "figure of merit somebody has to interpret"),
            "resolution_floor_eV": SITE_DEGENERACY_EV,
            "second_criterion": (
                "the margin must survive BOTH free-energy closures and the engine's own "
                "measured head calibration. The decision is taken on the lower edge, so a "
                "candidate that wins only under the more generous closure does not win"),
        },
        "primary_quantity": {
            "name": "maximum_operating_relative_humidity_percent",
            "value": min(100.0, selected["humidity_tolerance_RH_percent"]),
            "unit": "%RH",
            "uncertainty": {
                "kind": "model_discrepancy_interval",
                "basis": (
                    "MEASURED, from two independent free-energy closures and the engine's "
                    "own measured head calibration, not asserted. The enthalpic and "
                    "Sackur-Tetrode closures bracket the binding free-energy margin; the "
                    "0.76 +- 0.05 omc-to-experiment ratio was measured on four guests "
                    "against experiment and is propagated as a relative half-width. The "
                    "reported humidity is computed from the LOWER edge of the resulting "
                    "margin, so it is a floor"),
                "margin_interval_eV": [
                    selected["margin_sackur_tetrode_closure_eV"],
                    selected["margin_enthalpic_closure_eV"]],
                "closure_spread_eV": selected["closure_spread_eV"],
                "head_calibration_half_width_eV":
                    selected["head_calibration_half_width_eV"],
                "margin_lower_edge_eV": selected["margin_lower_edge_eV"],
                "humidity_from_the_upper_margin_edge_RH_percent": humidity_tolerance(
                    selected["margin_enthalpic_closure_eV"], kT_eV, p_analyte,
                    p_saturation),
            },
        },
        "declared_conditions": {
            "boltzmann_eV_per_K": BOLTZMANN_EV_PER_K,
            "temperature_K": TEMPERATURE_K,
            "kT_eV": kT_eV,
            "ambient_pressure_Pa": AMBIENT_PRESSURE_PA,
            "analyte_concentration_ppmv": ANALYTE_CONCENTRATION_PPMV,
            "analyte_partial_pressure_Pa": p_analyte,
            "saturation_vapour_pressure_Pa": p_saturation,
            "saturation_vapour_pressure_closure": "Buck (1981) over liquid water",
            "head_calibration": HEAD_CALIBRATION,
            "head_calibration_spread": HEAD_CALIBRATION_SPREAD,
            "site_degeneracy_eV": SITE_DEGENERACY_EV,
            "interferent": INTERFERENT,
            # The taller-cell intake, declared here so verify.py can pin it rather than read
            # whatever height the artifact happens to carry.
            "engine_vacuum_floor_A": MIN_VACUUM_ANGSTROM,
            "supplied_cell_extent_A": CELL_HEIGHT_A,
            "supplied_cell_headroom_A": CELL_HEIGHT_HEADROOM_ANGSTROM,
            "films_supplied_as_taller_cells": sorted(artifacts_by_film),
        },
        "films": films,
        "artifact_route_control": artifact_route_control,
        "candidates": candidates,
        "film_margin_ties": film_ties,
        "film_water_affinity_ties": water_ties,
        "all_eligible_films_are_tied": all_films_tied,
        "eligible_films": sorted(eligible_films),
        "refused_films": sorted(k for k in films
                                if not films[k]["eligible_for_a_humidity_rating"]),
        "refused_candidates": sorted(k for k, v in candidates.items() if not v["ranked"]),
        "withheld_counterfactuals": counterfactuals,
        "what_is_not_claimed": {
            "resistance_response": (
                "no dR/R, no ohms and no percentage response. That needs the charge "
                "transferred per adsorbed molecule and a carrier-density-to-conductance "
                "relation for the film; this engine returns neither, and inventing them "
                "would produce a plausible number with nothing behind it"),
            "response_and_recovery_time": (
                "no kinetics. An equilibrium occupancy says nothing about how long the film "
                "takes to reach it or to clear, and a 0.5 eV physisorption well is where a "
                "chemiresistor's recovery problem starts"),
            "absolute_detection_limit": (
                "no ppb floor. That is set by the readout noise and the response magnitude, "
                "and neither is computed here"),
            "ranking_across_sheet_families": (
                "no comparison of a non-carbon film against a carbon one. The engine's 0.76 "
                "+- 0.05 omc-to-experiment ratio was measured on water, benzene, phenol and "
                "naphthalene on GRAPHENE, and a humidity limit is exponential in an absolute "
                "margin. Raw omc energies on two different sheet families are two numbers "
                "from a head whose systematic offset has been measured on one of them, so "
                "ordering them would be a claim about the offset and not about the films. "
                "MoS2 therefore carries a value and no rating; rGO-epoxide, rGO-hydroxyl and "
                "Ti3C2(OH)2 carry bounds and no rating, having been refused a second time on "
                "the height-scan gate. Their withheld counterfactuals are published so that "
                "what borrowing the ratio would have produced is on the page rather than "
                "implied"),
            "cross_selectivity_between_analytes": (
                "only analyte-against-water is decided. Two analytes competing with each "
                "other on the same film is the same arithmetic but was not run, because the "
                "two that return values are two orders of magnitude apart in margin"),
        },
        "risk_flags": [
            {"flag": "one_molecule_on_a_clean_sheet_in_vacuum", "severity": "high",
             "detail": (
                 "the engine puts a single guest on a frozen pristine sheet with no "
                 "substrate, no solvent and no coverage dependence. A real chemiresistive "
                 "film is polycrystalline, on a substrate, and works at coverages where "
                 "adsorbate-adsorbate interaction matters. The RANKING is what transfers")},
            {"flag": "langmuir_is_this_study_s_arithmetic_not_a_solver", "severity": "medium",
             "detail": (
                 "the occupancy ratio and the humidity limit are a closed-form single-site "
                 "competitive Langmuir relation computed here from the engine's binding "
                 "energies. One site type, no lateral interaction, no defect site "
                 "distribution. verify.py recomputes every step of it from the records "
                 "rather than reading it back")},
            {"flag": "adsorption_energies_are_not_free_energies", "severity": "medium",
             "detail": (
                 "the exponent wants a free-energy margin and the engine returns an energy. "
                 "The two closures bracket it and the decision is taken on the lower edge, "
                 "but the rotational part of the differential entropy loss is not computed "
                 "and has the same sign as the translational part, so the lower edge is "
                 "still slightly optimistic")},
            {"flag": "defective_films_carry_a_supercell_envelope_warning",
             "severity": "low",
             "detail": (
                 "Stone-Wales graphene, monovacancy graphene and both rGO cells are prebuilt "
                 "supercells and are run at supercell_size 1, which is inside the engine's "
                 "hard domain but below its recommended 4-6, so all four records carry an "
                 "envelope warning and require escalation. Tiling an already-tiled cell would "
                 "be the same physics at three times the cost; the guest-image gate that "
                 "actually protects the answer passed on all of them")},
            {"flag": "the_films_that_industry_uses_still_carry_no_rating",
             "severity": "high",
             "detail": (
                 "rGO with epoxide or hydroxyl coverage and hydroxyl-terminated MXene -- the "
                 "films most real room-temperature chemiresistors are made of -- still carry "
                 "no humidity rating, and the reason has MOVED. They used to be refused "
                 "out_of_scope on the vacuum-gap envelope gate, because the sheet library "
                 "builds every entry in a fixed 24 A cell and a 9.43 A thick MXene has only "
                 "14.6 A of vacuum in one. That was a library limitation and it is gone: they "
                 "are supplied here as 29.93 A cells and the vacuum gate passes on all three, "
                 "on the engine's own arithmetic and with no gate weakened. What refuses them "
                 "now is the height-scan gate, for a physical reason, and underneath that the "
                 "withheld off-carbon calibration. Both are fail-closed and either alone "
                 "forbids ranking them against graphene. The gap between this study and the "
                 "technology is therefore no longer 'these films cannot be presented to the "
                 "solver' -- it is 'the solver sees them and returns bounds'")},
            {"flag": "the_height_scan_is_referenced_to_the_topmost_atom",
             "severity": "high",
             "detail": (
                 "the engine scans the guest from 2.8 to 4.6 A above the slab's TOPMOST ATOM. "
                 "On pristine graphene that is the basal plane and the window is right. On a "
                 "decorated or terminated sheet it is an epoxide oxygen, a basal hydroxyl "
                 "hydrogen or an MXene -OH standing 1.3-2.0 A out of the plane, so the same "
                 "window sits 1-2 A too high and the guest never reaches the well. Measured "
                 "here: five of the six runs on the three new films put their minimum ON the "
                 "2.8 A endpoint, and the sixth finds a 0.8 meV dimple at 3.68 A that a guest "
                 "started at 4.5 A does not return to. All six are refused `inconclusive`, "
                 "which is correct -- the depth is a bound. This is an ENGINE limitation, not "
                 "a fact about rGO or MXene and not something a taller cell fixes; it would "
                 "need the scan referenced to the basal plane, or a wider window, and that is "
                 "a change to uma_sheet_adsorption rather than to this study")},
            {"flag": "three_films_are_supplied_as_generated_taller_cells",
             "severity": "medium",
             "detail": (
                 "sheet codes 15, 19 and 21 do not reach the engine from the library at all "
                 "here: `tools/tall_cell_sheet.py` re-expresses each library entry in a "
                 "29.93 A out-of-plane cell and hands it over as a crystal_structure "
                 "artifact. Only |a3| changes -- symbols, a1, a2, in-plane fractional "
                 "coordinates, cartesian buckling and the declared family are the library's "
                 "own, and verify.py re-derives every one of those against _sheet_library "
                 "rather than trusting the artifact. The route is controlled by running "
                 "graphene through it in the same cell, where it reproduces the library-path "
                 "energy to 2 micro-eV. What no cell height fixes is that these are still "
                 "single seeded members of a stochastic rGO ensemble and one idealised MXene "
                 "termination")},
        ],
        "claim_boundary": (
            "A sensing film, one rated analyte at a declared 1 ppm in air, and the relative "
            "humidity up to which that rating holds at 298.15 K, for a chemiresistive gas "
            "sensor. The evidence is single-molecule physisorption energies on frozen "
            "two-dimensional sheets in vacuum from one rigid flat-orientation height scan "
            "per guest, converted to an occupancy ratio by a single-site competitive "
            "Langmuir relation that is this study's own closed-form arithmetic. No "
            "resistance change in any unit, no charge transfer per molecule, no "
            "carrier-density-to-conductance relation, and therefore no response magnitude, "
            "no detection limit and no signal-to-noise. No kinetics, so no response or "
            "recovery time. No substrate, no grain boundaries, no coverage dependence, no "
            "oxygen or ozone pre-adsorption, and no heater. Only three films carry a "
            "humidity rating at all -- the carbon family, where the engine's 0.76 +- 0.05 "
            "calibration was measured -- and the model does not order those three against "
            "each other. The four films that are not carbon (MoS2, rGO-epoxide, "
            "rGO-hydroxyl and Ti3C2(OH)2 MXene) all reach the solver here -- three of them "
            "only because they are supplied as 29.93 A cells rather than the sheet library's "
            "24.0 A ones, which is a change of intake and not of physics, controlled by "
            "putting graphene through the same intake. None of them is ranked. MoS2 returns a "
            "value with the calibrated absolute withheld off carbon; the other three are "
            "refused `inconclusive` because the engine's rigid height scan is referenced to "
            "the slab's topmost atom and a decorated basal plane puts its well outside that "
            "window, so their depths are bounds. What is published for all four is the raw "
            "number and the withheld counterfactual that borrowing carbon's calibration would "
            "have produced. What is claimed is which analyte a bare-carbon chemiresistive "
            "film can hold against ambient water vapour and up to what humidity, not how "
            "large the resistance change is when it does, and not how any non-carbon film "
            "compares."),
        "engine_evidence": evidence,
    }
    decision["payload_sha256"] = digest(decision)
    write_json(OUTPUT / "decision.json", decision)
    return decision


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reuse", action="store_true",
                        help="import an existing hash-verified record for an identical "
                             "request instead of re-solving it")
    args = parser.parse_args()
    decision = run(args.reuse)
    print(json.dumps({
        "study_id": STUDY_ID,
        "decision_status": decision["decision_status"],
        "selected_design": decision["selected_design"],
        "eligible_films": decision["eligible_films"],
        "refused_films": decision["refused_films"],
        "refused_candidates": decision["refused_candidates"],
        "artifact_route_control": {
            "artifact_cell_extent_A":
                decision["artifact_route_control"]["artifact_cell_extent_A"],
            "route_reproduces_the_library_path":
                decision["artifact_route_control"]["route_reproduces_the_library_path"],
            "comparisons": [
                {k: row[k] for k in ("guest", "library_path_energy_omc_eV",
                                     "artifact_path_energy_omc_eV",
                                     "absolute_difference_eV", "agrees_within_tolerance")}
                for row in decision["artifact_route_control"]["comparisons"]],
        },
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
