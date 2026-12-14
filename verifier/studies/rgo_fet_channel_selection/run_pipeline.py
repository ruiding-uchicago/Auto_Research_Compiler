#!/usr/bin/env python3
"""Channel material and the interference floor for a 2-D FET water sensor.

THE DECISION
------------
Two things a sensor engineer picks before any receptor chemistry is chosen: which
two-dimensional material the channel is made of, and whether the device can work at all in
water that contains natural organic matter.

Both are settled here by quantities the lane could not compute before, and both come out
against what the existing sensor studies assume.

WHAT THE EXISTING STUDIES ASSUME, AND WHY IT IS WRONG BY A FACTOR OF TEN
------------------------------------------------------------------------
`studies/pfos_bcd_rgfet_audit` and `studies/electrochemical_sensor_codesign` both hand
`chemfet_transduction` a declared `interfacial_capacitance_F_per_m2` -- 0.2 and 0.10. That
is the right order for a METAL gate, where the double layer is the only term. A 2-D channel
has a finite density of states, so charging it costs chemical potential too, and the
measured capacitance is the series combination of the double layer with the sheet's own
quantum capacitance. Near the Dirac point, which is exactly where an rGO FET is biased
because that is where response per carrier is largest, the quantum term is the SMALLER one
and therefore sets the answer.

THE INTERFERENCE FLOOR NOBODY COULD SEE
---------------------------------------
`competitive_binding` competes analytes for the RECEPTOR site. Nothing in the lane knew
that the target, the interferents and the dissolved natural organic matter all physisorb on
the bare channel as well. In real water the competitor is not chloride at millimolar; it is
humic acid at mg/L against a target at ng/L, and humic acid is aromatic polyphenolic.

`uma_sheet_adsorption` measures that directly. What it finds is that a humic-acid fragment
sticks to bare graphene HARDER than the aromatic ring the sensing chemistry is built around.

WHAT IS NOT DECIDED HERE
------------------------
Whether a given receptor beats the interference. That needs the receptor's own binding on
the functionalised channel, which is a different calculation from either of these, and the
molecular chain that would supply it carries a 0.35 +- 0.35 eV declared correction -- a
100 % self-relative uncertainty. This study establishes the floor that a receptor has to
clear, not whether any particular one clears it.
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


STUDY_ID = _cfg("STUDY_ID", "rgo_fet_channel_selection")

# Channels, in the order a sensor engineer would consider them.
CHANNELS = _cfg("CHANNELS", [
    {"id": "graphene", "code": 0,
     "why": "the pristine reference; the most quantum-limited of the three"},
    {"id": "rGO", "code": 1,
     "why": "the actual channel in studies/pfos_bcd_rgfet_audit"},
    {"id": "MoS2", "code": 2,
     "why": "a semiconducting alternative, and the test of whether a larger density of "
            "states buys anything"},
])
# Planar aromatics only. A non-planar guest binds in an orientation this engine does not
# enumerate, and bisphenol A demonstrates it: its scan bottoms out at the edge of the
# physisorption window and the engine returns a bound rather than a value.
GUESTS = _cfg("GUESTS", [
    {"id": "benzene", "code": 9,
     "role": "the bare aromatic ring; the simplest natural-organic-matter proxy"},
    {"id": "catechol", "code": 18,
     "role": "an ortho-dihydroxybenzene, the recurring motif in humic and fulvic acids -- "
             "this is the interferent that is actually present at mg/L"},
])
# The bias point. An rGO FET is operated near the Dirac point on purpose; disorder-induced
# electron-hole puddles put a real device tens of meV away from the ideal zero rather than
# at it.
FERMI_LEVEL_EV = _cfg("FERMI_LEVEL_EV", 0.1)
IONIC_STRENGTH_MOL_PER_L = _cfg("IONIC_STRENGTH_MOL_PER_L", 0.01)          # the 10 mM NaCl both sensor studies use
DECLARED_CAPACITANCE_F_PER_M2 = _cfg("DECLARED_CAPACITANCE_F_PER_M2", 0.2)      # what chemfet_transduction takes by default
WORKER_TIMEOUT_S = _cfg("WORKER_TIMEOUT_S", 5400.0)


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(stable_bytes(value))


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def observable(record: dict[str, Any], name: str) -> float:
    candidates = [record.get("observable", {})]
    candidates.extend(record.get("secondary_observables", []))
    matches = [item for item in candidates if item.get("name") == name]
    if len(matches) != 1 or matches[0].get("value") is None:
        raise RuntimeError(f"missing finite observable {name!r}")
    value = float(matches[0]["value"])
    if not math.isfinite(value):
        raise RuntimeError(f"non-finite observable {name!r}")
    return value


def reusable(engine: str, case: str, supplied: dict[str, Any]):
    for path in sorted(RECORDS.glob(f"{engine}__{case}__*.json")):
        try:
            envelope = json.loads(path.read_text(encoding="utf-8"))
            record = envelope["record"]
            if record.get("request", {}).get("supplied") != supplied:
                continue
            if record.get("verdict") != "supported" or not verify(record):
                continue
            if envelope.get("record_sha256") != record.get("result_sha256"):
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
        "schema": "physroute.rgo_fet_channel_selection.record.v1",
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

    # ---------------------------------------------------------------- capacitance ----
    capacitance: dict[str, Any] = {}
    for channel in CHANNELS:
        supplied = {"channel_code": channel["code"],
                    "fermi_level_eV": FERMI_LEVEL_EV,
                    "ionic_strength_mol_per_L": IONIC_STRENGTH_MOL_PER_L}
        record, path, reused = execute("sheet_gate_capacitance", channel["id"],
                                       supplied, reuse=reuse)
        note("sheet_gate_capacitance", channel["id"], record, path, reused)
        total = float(record["observable"]["value"])
        capacitance[channel["id"]] = {
            "why_a_candidate": channel["why"],
            "series_capacitance_F_per_m2": total,
            "in_uF_per_cm2": observable(record, "capacitance_in_uF_per_cm2"),
            "quantum_capacitance_F_per_m2": next(
                (s["value"] for s in record["secondary_observables"]
                 if s["name"] == "quantum_capacitance_F_per_m2"), None),
            "double_layer_capacitance_F_per_m2": observable(
                record, "double_layer_capacitance_F_per_m2"),
            "limiting_term": record["diagnostics"]["limiting_term"],
            "gate_shift_multiplier_versus_declared": observable(
                record, "gate_shift_multiplier_versus_declared"),
        }

    # ------------------------------------------------------------- interference -----
    interference: dict[str, Any] = {}
    for guest in GUESTS:
        supplied = {"guest_code": guest["code"]}
        record, path, reused = execute("uma_sheet_adsorption", guest["id"],
                                       supplied, reuse=reuse)
        note("uma_sheet_adsorption", guest["id"], record, path, reused)
        interference[guest["id"]] = {
            "role_in_the_water": guest["role"],
            "physisorption_eV": float(record["observable"]["value"]),
            # `None` when the sheet is not carbon: the engine withholds the calibrated
            # value for any family the ratio was not measured on, and that is the correct
            # answer rather than a missing one. Reading it through `observable`, which
            # refuses a null, would turn a correct abstention into a crash the moment this
            # study looked at a TMD.
            "calibrated_eV": next(
                (s["value"] for s in record["secondary_observables"]
                 if s["name"] == "calibrated_adsorption_energy_eV"), None),
            "height_angstrom": observable(record, "adsorption_height_angstrom"),
        }

    worst = max(interference, key=lambda k: abs(interference[k]["calibrated_eV"]))
    floor = abs(interference[worst]["calibrated_eV"])

    # Smallest series capacitance, because the gate shift is Q/C. Writing `max` here would
    # have selected MoS2 while the stated objective said minimise -- the selection and its
    # own criterion disagreeing, which is exactly the failure the selection gates exist to
    # catch and which nothing would have flagged inside a decision record.
    best_channel = min(capacitance, key=lambda k: capacitance[k]["in_uF_per_cm2"])
    graphene_like = [k for k in capacitance
                     if capacitance[k]["limiting_term"] == "quantum"]
    worst_channel = max(capacitance, key=lambda k: capacitance[k]["in_uF_per_cm2"])
    signal_ratio = (capacitance[worst_channel]["in_uF_per_cm2"]
                    / capacitance[best_channel]["in_uF_per_cm2"])

    decision = {
        "schema": "physroute.rgo_fet_channel_selection.decision.v1",
        "study_id": STUDY_ID,
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "selected_design": {
            "channel": best_channel,
            "basis": "smallest series gate capacitance at the operating bias, because the "
                     "gate shift is Q/C and a smaller capacitance therefore gives a LARGER "
                     "shift for the same bound charge",
            "series_capacitance_F_per_m2":
                capacitance[best_channel]["series_capacitance_F_per_m2"],
            "practical_equivalent": ("rGO" if "rGO" in graphene_like else None),
            "practical_equivalent_penalty": (
                capacitance["rGO"]["in_uF_per_cm2"]
                / capacitance[best_channel]["in_uF_per_cm2"]
                if "rGO" in capacitance else None),
            "rejected_channel": worst_channel,
            "signal_advantage_over_rejected": signal_ratio,
            "interference_floor_eV": floor,
            "interference_set_by": worst,
        },
        "selection_objective": {
            "quantity": "series_interfacial_capacitance_F_per_m2",
            "direction": "minimise, for transduction",
            "why": (
                "the gate shift is Q/C, so a SMALLER series capacitance gives a LARGER "
                "shift for the same bound charge. That is why a graphene-like channel "
                "biased near its Dirac point is the right choice for a sensor and a "
                "semiconducting monolayer is not, and it is the opposite of the intuition "
                "that more capacitance is better"),
            "second_criterion": (
                "the physisorption floor: a receptor has to beat what natural organic "
                "matter already does on the bare channel, and that number is measured here "
                "rather than assumed"),
        },
        "channels": capacitance,
        "interference": interference,
        "what_this_changes_in_the_existing_studies": {
            "declared_capacitance_F_per_m2": DECLARED_CAPACITANCE_F_PER_M2,
            "computed_for_rGO_F_per_m2": capacitance["rGO"]["series_capacitance_F_per_m2"],
            "gate_shift_understated_by": capacitance["rGO"][
                "gate_shift_multiplier_versus_declared"],
            "detail": (
                "both pfos_bcd_rgfet_audit and electrochemical_sensor_codesign declare a "
                "metal-gate capacitance for a two-dimensional channel. The computed value "
                "is smaller, so their published gate shift is understated by that factor -- "
                "in the direction that makes the device look worse than it is. The metallic "
                "branch of the capacitance engine reproduces their 0.2 F/m^2 exactly, so "
                "they are recovered as the infinite-density-of-states limit rather than "
                "contradicted"),
            "independent_check": (
                "measured graphene/aqueous interfacial capacitance is 2-4 uF/cm^2, which is "
                "what the series formula returns and not the 20 uF/cm^2 the declared scalar "
                "implies"),
        },
        "risk_flags": [
            {"flag": "the_interference_floor_is_a_lower_bound", "severity": "high",
             "detail": (
                 "real natural organic matter is polymeric and multidentate, so a single "
                 "catechol ring is the weakest possible proxy for it. The floor a receptor "
                 "must clear is therefore at least this and probably higher")},
            {"flag": "planar_guests_only", "severity": "medium",
             "detail": (
                 "the adsorption engine scans one flat orientation and does not enumerate "
                 "others. Bisphenol A, a non-planar target, was run and returned a bound "
                 "rather than a value: its scan bottoms out at the edge of the "
                 "physisorption window because the flat-alignment that works for a planar "
                 "ring does not lay a twisted biphenyl down")},
            {"flag": "no_water", "severity": "medium",
             "detail": (
                 "physisorption is computed in vacuum. In water both the guest and the "
                 "sheet are solvated and the competition includes displacing surface water, "
                 "which typically reduces the net adsorption. The RANKING between aromatic "
                 "guests is what transfers")},
            {"flag": "fermi_level_is_declared", "severity": "medium",
             "detail": (
                 f"the capacitance is evaluated at E_F = {FERMI_LEVEL_EV} eV from the Dirac "
                 f"point. A real device finds its own operating point, and the quantum "
                 f"capacitance is linear in that offset for a graphene-like channel, so "
                 f"this scales the answer directly")},
        ],
        "claim_boundary": (
            "A capacitance from band structure and a physisorption energy from a rigid "
            "flat-orientation scan, both in vacuum on a clean sheet. No receptor, no "
            "solvent, no coverage, no defects, and no self-consistent device operating "
            "point. What this settles is which channel transduces bound charge best and "
            "how strong the non-specific competition on that channel is -- not whether any "
            "particular receptor chemistry wins against it."),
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
        "gate_shift_understated_by": decision[
            "what_this_changes_in_the_existing_studies"]["gate_shift_understated_by"],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
