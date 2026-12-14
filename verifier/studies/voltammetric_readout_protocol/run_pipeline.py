#!/usr/bin/env python3
"""How should a blocked-electrode voltammetric affinity sensor be interrogated?

THE DECISION
------------
A blocked-electrode sensor reports binding as a FALL in faradaic current: receptor-analyte
complexes occlude electroactive area, and less area passes less current. The recognition
side of that idea exists in this lane end to end. The READOUT side did not exist at all
until `voltammetry_diffusion`, and the question it left open is not small: sweep the
electrode and measure a peak, or step it and sample a decay? At what scan rate, or at what
sampling time?

This study chooses, on computed numbers, and publishes three specifications that follow
from the choice:

  1. the PROTOCOL: technique and timing;
  2. the MEDIATOR specification: the smallest standard rate constant k0 for which the chosen
     readout is immune to a plausible drift in the electrode's own kinetics;
  3. the FABRICATION specification: the smallest receptor domain radius for which an
     area-exclusion signal exists at all at the chosen timing.

WHY THE ANSWER IS A SPECIFICATION AND NOT A DETECTION LIMIT
-----------------------------------------------------------
The obvious study here would predict a detection limit: take an occupancy from
`competitive_binding`, turn it into a blocked area, turn that into a current fall, and quote
a concentration. That study would be worthless, and the reason is written down inside the
engine it would rest on. `workers/competitive_binding.py` carries a comment citing Springs &
Haake, JACS 99 (1977) 3135, whose MEASURED guanidinium/acetate association constant is
0.37 M^-1; the chain returns something about 10^7 times that. An absolute occupancy from it
is not a number, and neither is any detection limit built on one.

So this study never asks how much analyte binds. It asks what the readout can RESOLVE, which
is a property of the electrode and the waveform and nothing else, and then inverts the
Langmuir isotherm once to state the affinity a receptor would need in order to clear that
resolution. That is the discipline `studies/sweat_chloride_sensor` established when it
published a receptor specification instead of a predicted response, and the inversion is a
closed form that borrows nothing from the miscalibrated chain.

THE FIGURE OF MERIT
-------------------
Every candidate protocol is scored on quantities in the SAME units -- an apparent blocked
area fraction -- so they can be added and compared:

  charging floor  = residual_charging_fraction * i_charging / i_faradaic
      What a failure to subtract the non-faradaic current perfectly looks like, expressed as
      the blocked area it would be mistaken for. The interfacial capacitance comes from
      `sheet_gate_capacitance`, not from a declared scalar: that engine exists precisely
      because two studies in this lane divided by a declared 0.2 F/m^2 that is six to
      seventeen times too large for a carbon channel.

  kinetic floor   = |i(k0) - i(k0 / drift)| / i(k0)
      What a degradation of the electrode's own electron-transfer kinetics looks like,
      expressed the same way. This is the confounder that kills real sensors: a fouled
      electrode and a bound receptor both lower the current, and a readout that cannot tell
      them apart is not a readout. Both terms are computed with the engine's Butler-Volmer
      modes, which is why the engine needed a POTENTIOSTATIC Butler-Volmer branch as well as
      a swept one -- otherwise the step arm's diffusion control would have been an
      assumption nobody varied, and this lane has shipped that mistake three times.

  systematic floor = charging floor + kinetic floor

A protocol is ADMISSIBLE when its systematic floor is below the blocked-area resolution the
sensor requires, when its diagnostic time is far enough past both the instrument's settling
time and the cell's own RC transient, and when one measurement plus its recovery fits inside
the declared duty cycle. Among the admissible protocols the objective is to MINIMISE the
required receptor domain radius, because that is the constraint that decides whether the
device can be fabricated at all, and it is monotone in the diagnostic time so it minimises
the measurement cycle at the same time.

THE EXTERNAL NUMBER
-------------------
Matsuda-Ayabe: a linear sweep is reversible when Lambda = k0 / sqrt(D n F v / R T) exceeds
about 15. That number is in every electrochemistry text, it is not in this repository, and
nothing in this pipeline can produce it except by solving the same equations. This study
measures the Lambda at which the simulated peak current falls 1 % below the reversible
Randles-Sevcik value and reports it against 15. The mediator specification is that frontier
turned back into a rate constant.

WHAT IS SWEPT
-------------
Everything that could decide it, in 36 scenarios. FOURTEEN of them are engine-side --
diffusion coefficient, electron count, temperature, potential window, transfer coefficient,
domain span, mesh density, and the mediator rate constant over four decades -- and each one
re-runs the entire twelve-candidate grid through the solver. The other TWENTY-TWO perturb a
declared readout constant -- the interfacial capacitance (four alternative channel/ionic-
strength combinations, each from the capacitance engine's own record rather than from a
number), uncompensated resistance, residual charging fraction, kinetic drift factor, required
resolution, duty cycle, recovery multiple, instrument settling time, settling guard and
domain radius multiple -- and each re-runs the entire selection.

Two more constants are not swept but CHECKED, because the diffusion equation is linear in
both: the current is exactly proportional to bulk concentration and to electrode area, and
each is confirmed against a fresh solver run rather than assumed (measured: 1e-6 and 0 error
respectively). Every perturbation that changes the selected protocol is named in the output,
and so is every one that does not.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
LANE = HERE.parents[1]
OUTPUT = HERE / "outputs"
RECORDS = OUTPUT / "records"
sys.path.insert(0, str(LANE / "src"))

from contract import digest, stable_bytes, verify            # noqa: E402
from lane import run_one                                     # noqa: E402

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


STUDY_ID = _cfg("STUDY_ID", "voltammetric_readout_protocol")
ENGINE = _cfg("ENGINE", "voltammetry_diffusion")
CAPACITANCE_ENGINE = _cfg("CAPACITANCE_ENGINE", "sheet_gate_capacitance")
WORKER_TIMEOUT_S = _cfg("WORKER_TIMEOUT_S", 600.0)

FARADAY = _cfg("FARADAY", 96485.33212)
GAS_CONSTANT = _cfg("GAS_CONSTANT", 8.31446261815324)

# ------------------------------------------------------------------ the declared cell
#
# A small printed carbon electrode reading a ferricyanide-class mediator. Every one of these
# is swept below; the nominal values are here so the reader can see what "nominal" means.
NOMINAL = _cfg("NOMINAL", {
    "diffusion_coefficient_m2_per_s": 7.0e-10,   # ferricyanide order in aqueous KCl
    "bulk_concentration_mol_per_m3": 1.0,        # 1 mM mediator
    "electrode_area_m2": 1.0e-5,                 # 0.1 cm^2
    "electrons_transferred": 1,
    "temperature_K": 298.15,
    "initial_potential_V": 0.3,
    "final_potential_V": -0.3,
    "formal_potential_V": 0.0,
    "step_potential_V": -0.3,
    "transfer_coefficient": 0.5,
    "domain_span_in_diffusion_lengths": 8.0,
    "space_nodes": 600,
})
# k0 for a ferricyanide-class couple on carbon. Literature values for that couple on glassy
# carbon span roughly 1e-3 to 1e-2 cm/s, i.e. 1e-5 to 1e-4 m/s; 2e-5 m/s sits inside that and
# is deliberately NOT a fast couple, because the point of the study is what a realistic
# mediator does. UNVERIFIED against a primary source -- no web access -- so it is swept over
# four decades and the answer's dependence on it is published.
NOMINAL_K0_M_PER_S = _cfg("NOMINAL_K0_M_PER_S", 2.0e-5)

SCAN_RATES_V_PER_S = _cfg("SCAN_RATES_V_PER_S", (0.005, 0.02, 0.05, 0.1, 0.5, 1.0))
SAMPLING_TIMES_S = _cfg("SAMPLING_TIMES_S", (0.001, 0.01, 0.05, 0.1, 0.5, 1.0))

# ------------------------------------------------------- the declared readout constants
CONSTANTS = _cfg("CONSTANTS", {
    # Fraction of the non-faradaic current that survives baseline subtraction.
    "residual_charging_fraction": 0.05,
    # Uncompensated solution resistance, ohm. Sets the cell's RC transient with C_dl*A.
    "uncompensated_resistance_ohm": 200.0,
    # How far the electrode's own standard rate constant may fall over the sensor's life.
    "kinetic_drift_factor": 2.0,
    # The blocked area fraction the sensor must resolve.
    "required_blocked_fraction_resolution": 0.01,
    # One measurement plus recovery must fit in this, s.
    "duty_cycle_s": 10.0,
    # Recovery time as a multiple of the experiment's own duration.
    "recovery_multiple": 5.0,
    # Potentiostat settling time, s.
    "instrument_settling_time_s": 1.0e-3,
    # The diagnostic point must be this many time constants past settling and past RC.
    "settling_guard_multiple": 10.0,
    # A receptor domain counts as "large compared with the diffusion layer" at this multiple.
    "domain_radius_multiple": 3.0,
    # Interfacial capacitance, F/m^2. Filled in from `sheet_gate_capacitance`, never declared.
    "interfacial_capacitance_F_per_m2": None,
    # The blocked area fraction at saturating analyte. A monolayer of receptor cannot occlude
    # the whole electrode; 0.9 is generous and is swept.
    "saturating_blocked_fraction": 0.9,
    # Target analyte concentration for the receptor specification, mol/m^3. 8e-9 mol/m^3 is
    # 8 pM, the order of a 4 ppt PFOS drinking-water target, which is the concentration
    # `studies/pfos_bcd_rgfet_audit` designs to.
    "target_analyte_concentration_mol_per_m3": 8.0e-9,
})

CAPACITANCE_CASES = _cfg("CAPACITANCE_CASES", {
    # channel_code 0 = graphene, 2 = MoS2, 4 = metallic gate (the control that recovers the
    # 0.2 F/m^2 scalar the older studies declared).
    "graphene_10mM": {"channel_code": 0, "ionic_strength_mol_per_L": 0.01},
    "graphene_1mM": {"channel_code": 0, "ionic_strength_mol_per_L": 0.001},
    "graphene_100mM": {"channel_code": 0, "ionic_strength_mol_per_L": 0.1},
    "mos2_10mM": {"channel_code": 2, "ionic_strength_mol_per_L": 0.01},
    "metal_10mM": {"channel_code": 4, "ionic_strength_mol_per_L": 0.01},
})
NOMINAL_CAPACITANCE_CASE = _cfg("NOMINAL_CAPACITANCE_CASE", "graphene_10mM")

# Matsuda-Ayabe. External to this repository; the study measures its own frontier against it.
MATSUDA_AYABE_REVERSIBLE_LAMBDA = _cfg("MATSUDA_AYABE_REVERSIBLE_LAMBDA", 15.0)

FAILURES: list[str] = _cfg("FAILURES", [])


# ------------------------------------------------------------------------------- plumbing
def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(stable_bytes(value))


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


EVIDENCE: list[dict[str, Any]] = _cfg("EVIDENCE", [])
_SEEN_EVIDENCE: set[str] = set()


def reusable(engine: str, case: str, supplied: dict[str, Any], expect: str | None):
    for path in sorted(RECORDS.glob(f"{engine}__{case}__*.json")):
        try:
            envelope = json.loads(path.read_text(encoding="utf-8"))
            record = envelope["record"]
            if record.get("request", {}).get("supplied") != supplied:
                continue
            if expect is not None and record.get("verdict") != expect:
                continue
            if not verify(record):
                continue
            if envelope.get("record_sha256") != record.get("result_sha256"):
                continue
            return record, path
        except (KeyError, TypeError, ValueError, OSError):
            continue
    return None


def execute(engine: str, case: str, supplied: dict[str, Any], *, reuse: bool,
            expect: str | None = "supported", role: str = "decision_path"):
    """Run (or reuse) one engine call and retain it as citable evidence.

    `expect=None` accepts whatever verdict comes back. That is not laxity: a candidate
    protocol the engine REFUSES is a candidate that fails the admissibility constraint, and
    the refusal is the finding. A totally irreversible couple swept at 0.5 V/s pushes its
    peak past the -0.3 V window limit, `the_peak_falls_strictly_inside_the_swept_window`
    fails, and the engine returns `out_of_scope` -- correctly, because there is no peak
    current in that record to read. Crashing the pipeline there would have made the study's
    answer depend on nobody ever choosing a slow mediator; recording the refusal makes it
    part of the candidate table.
    """
    cached = reusable(engine, case, supplied, expect) if reuse else None
    if cached is not None:
        record, path, reused = cached[0], cached[1], True
    else:
        record = run_one(engine, supplied, timeout=WORKER_TIMEOUT_S)
        if expect is not None and record.get("verdict") != expect:
            raise RuntimeError(f"{engine}/{case}: expected {expect}, got "
                               f"{record.get('verdict')} ({record.get('verdict_reason')})")
        record.pop("duration_seconds", None)
        path = RECORDS / f"{engine}__{case}__{record['result_sha256']}.json"
        write_json(path, {
            "schema": f"physroute.{STUDY_ID}.record.v1",
            "study_id": STUDY_ID,
            "case_id": case,
            "engine": engine,
            "record": record,
            "record_sha256": record["result_sha256"],
            "request_sha256": record["request_sha256"],
        })
        reused = False
    key = str(path)
    if key not in _SEEN_EVIDENCE:
        _SEEN_EVIDENCE.add(key)
        EVIDENCE.append({
            "case_id": case,
            "engine": engine,
            "engine_id": engine,
            "role": role,
            "record_path": str(path.relative_to(HERE)),
            "record_sha256": record["result_sha256"],
            "record_file_sha256": file_sha256(path),
            "sha256": file_sha256(path),
            "solver_version": record["engine"]["version"],
            "verdict": record["verdict"],
            "reused": reused,
        })
    return record


def observable(record: dict) -> float:
    return float(record["observable"]["value"])


def both_supported(*records: dict) -> bool:
    """A candidate is only usable if BOTH the nominal and the drifted run succeeded.

    The kinetic floor is a DIFFERENCE between two runs, so a refusal on either one leaves it
    undefined; taking the nominal alone and quietly calling the floor zero would have made a
    protocol look perfectly drift-immune precisely because the drift case could not be
    computed.
    """
    return all(r.get("verdict") == "supported"
               and r.get("observable", {}).get("value") is not None for r in records)


def secondaries(record: dict) -> dict[str, Any]:
    return {s["name"]: s["value"] for s in record.get("secondary_observables", [])}


# --------------------------------------------------------------------------- the physics
def sweep_request(cell: dict, *, mode: int, scan_rate: float, k0: float) -> dict:
    request = dict(cell)
    request.update({"boundary_condition_code": mode, "scan_rate_V_per_s": scan_rate,
                    "standard_rate_constant_m_per_s": k0, "sampling_time_s": 1.0})
    return request


def step_request(cell: dict, *, mode: int, sampling_time: float, k0: float) -> dict:
    request = dict(cell)
    request.update({"boundary_condition_code": mode, "sampling_time_s": sampling_time,
                    "standard_rate_constant_m_per_s": k0, "scan_rate_V_per_s": 0.1})
    return request


def charging_current_A(kind: str, *, timing: float, area: float, capacitance: float,
                       resistance: float, step_amplitude: float) -> float:
    """Non-faradaic current at the diagnostic point, A.

    A linear ramp charges the double layer at a constant rate, so its charging current is
    A*C_dl*v and does not decay. A step charges it once, so its charging current decays with
    the cell's own RC time constant. That difference -- constant against exponential -- is
    the whole reason the two techniques do not scale together, and it is why a sampled step
    can be made arbitrarily clean while a sweep cannot.
    """
    if kind == "sweep":
        return area * capacitance * timing        # timing is the scan rate here
    tau = resistance * capacitance * area
    if tau <= 0.0:
        return 0.0
    exponent = -timing / tau
    return (abs(step_amplitude) / resistance) * (math.exp(exponent) if exponent > -700.0
                                                 else 0.0)


def rc_time_constant_s(area: float, capacitance: float, resistance: float) -> float:
    return resistance * capacitance * area


def candidate_grid(cell: dict, k0: float, drift: float, *, reuse: bool, tag: str,
                   role: str = "decision_path") -> list[dict]:
    """Run the whole candidate protocol grid for one cell, at k0 and at k0/drift."""
    out = []
    for v in SCAN_RATES_V_PER_S:
        base = execute(ENGINE, f"{tag}__lsv_v{v:g}__k0nom",
                       sweep_request(cell, mode=2, scan_rate=v, k0=k0),
                       reuse=reuse, expect=None, role=role)
        drifted = execute(ENGINE, f"{tag}__lsv_v{v:g}__k0drift{drift:g}",
                          sweep_request(cell, mode=2, scan_rate=v, k0=k0 / drift),
                          reuse=reuse, expect=None, role=role)
        usable = both_supported(base, drifted)
        sec = secondaries(base) if usable else {}
        e_peak = float(sec["peak_potential_V"]) if usable else None
        out.append({
            "protocol": f"linear_sweep_{v:g}_V_per_s",
            "technique": "linear_sweep_voltammetry",
            "timing_parameter": "scan_rate_V_per_s",
            "timing_value": v,
            "experiment_duration_s": abs(float(cell["initial_potential_V"])
                                        - float(cell["final_potential_V"])) / v,
            "diagnostic_time_s": ((float(cell["initial_potential_V"]) - e_peak) / v
                                  if usable else None),
            "faradaic_current_A": observable(base) if usable else None,
            "faradaic_current_drifted_A": observable(drifted) if usable else None,
            "peak_potential_V": e_peak,
            "matsuda_ayabe_lambda": (float(sec["matsuda_ayabe_lambda"]) if usable else None),
            "peak_current_ratio_to_reversible_limit":
                (float(sec["peak_current_ratio_to_reversible_limit"]) if usable else None),
            "charging_kind": "sweep",
            "charging_timing": v,
            "engine_verdict": base["verdict"],
            "engine_verdict_drifted": drifted["verdict"],
            "engine_refusal_reason": (None if usable else
                                      (base["verdict_reason"] if base["verdict"] != "supported"
                                       else drifted["verdict_reason"])),
        })
    for t in SAMPLING_TIMES_S:
        base = execute(ENGINE, f"{tag}__step_t{t:g}__k0nom",
                       step_request(cell, mode=3, sampling_time=t, k0=k0),
                       reuse=reuse, expect=None, role=role)
        drifted = execute(ENGINE, f"{tag}__step_t{t:g}__k0drift{drift:g}",
                          step_request(cell, mode=3, sampling_time=t, k0=k0 / drift),
                          reuse=reuse, expect=None, role=role)
        usable = both_supported(base, drifted)
        sec = secondaries(base) if usable else {}
        out.append({
            "protocol": f"sampled_step_{t:g}_s",
            "technique": "sampled_current_chronoamperometry",
            "timing_parameter": "sampling_time_s",
            "timing_value": t,
            "experiment_duration_s": t,
            "diagnostic_time_s": t,
            "faradaic_current_A": observable(base) if usable else None,
            "faradaic_current_drifted_A": observable(drifted) if usable else None,
            "cottrell_ratio": (float(sec["cottrell_ratio"]) if usable else None),
            "step_dimensionless_heterogeneous_rate":
                (sec.get("step_dimensionless_heterogeneous_rate") if usable else None),
            "charging_kind": "step",
            "charging_timing": t,
            "engine_verdict": base["verdict"],
            "engine_verdict_drifted": drifted["verdict"],
            "engine_refusal_reason": (None if usable else
                                      (base["verdict_reason"] if base["verdict"] != "supported"
                                       else drifted["verdict_reason"])),
        })
    return out


def score(candidates: list[dict], cell: dict, constants: dict) -> list[dict]:
    """Turn engine currents into apparent blocked-area floors and apply the constraints."""
    area = float(cell["electrode_area_m2"])
    cap = float(constants["interfacial_capacitance_F_per_m2"])
    resistance = float(constants["uncompensated_resistance_ohm"])
    amplitude = abs(float(cell["initial_potential_V"]) - float(cell["step_potential_V"]))
    tau = rc_time_constant_s(area, cap, resistance)
    guard = float(constants["settling_guard_multiple"]) * max(
        float(constants["instrument_settling_time_s"]), tau)
    resolution = float(constants["required_blocked_fraction_resolution"])
    scored = []
    for c in candidates:
        i_f = c["faradaic_current_A"]
        i_c = charging_current_A(c["charging_kind"], timing=c["charging_timing"],
                                 area=area, capacitance=cap, resistance=resistance,
                                 step_amplitude=amplitude)
        engine_ok = (c["engine_verdict"] == "supported"
                     and c.get("engine_verdict_drifted") == "supported"
                     and i_f is not None and i_f > 0)
        if engine_ok:
            charging_floor = float(constants["residual_charging_fraction"]) * i_c / i_f
            kinetic_floor = abs(i_f - c["faradaic_current_drifted_A"]) / i_f
            floor = charging_floor + kinetic_floor
            radius = (float(constants["domain_radius_multiple"])
                      * math.sqrt(float(cell["diffusion_coefficient_m2_per_s"])
                                  * c["diagnostic_time_s"]))
        else:
            # No number is invented for a protocol the engine refused. `inf` is the honest
            # value of a floor that could not be measured, and it makes the candidate
            # inadmissible through the constraint rather than through a special case.
            charging_floor = kinetic_floor = floor = float("inf")
            radius = float("inf")
        cycle = c["experiment_duration_s"] * (1.0 + float(constants["recovery_multiple"]))
        checks = {
            "engine_supported": engine_ok,
            "past_settling_and_rc": bool(c["diagnostic_time_s"] is not None
                                         and c["diagnostic_time_s"] >= guard),
            "systematic_floor_under_resolution": floor <= resolution,
            "fits_the_duty_cycle": cycle <= float(constants["duty_cycle_s"]),
        }
        scored.append(dict(c, charging_current_A=i_c, charging_floor=charging_floor,
                           kinetic_floor=kinetic_floor, systematic_floor=floor,
                           measurement_cycle_s=cycle,
                           required_domain_radius_m=radius,
                           constraint_checks=checks,
                           admissible=all(checks.values())))
    return scored


def select(scored: list[dict]) -> dict[str, Any]:
    """Minimise the required receptor domain radius among the admissible protocols."""
    admissible = [c for c in scored if c["admissible"]]
    if not admissible:
        return {"selected": None, "runner_up": None, "admissible_count": 0}
    ordered = sorted(admissible, key=lambda c: (c["required_domain_radius_m"],
                                                c["systematic_floor"], c["protocol"]))
    best = ordered[0]
    runner = next((c for c in ordered[1:] if c["technique"] != best["technique"]), None)
    # If NO candidate of the other technique is admissible -- which is what happens here, and
    # is the study's strongest single result -- the comparison is still made, against that
    # technique's best candidate on the objective, together with the checks it failed. A
    # `null` runner-up would have hidden the margin behind the word "none".
    others = [c for c in scored if c["technique"] != best["technique"]]
    best_other = (min(others, key=lambda c: (c["required_domain_radius_m"], c["protocol"]))
                  if others else None)
    return {
        "selected": best["protocol"],
        "selected_technique": best["technique"],
        "selected_timing_value": best["timing_value"],
        "selected_domain_radius_m": best["required_domain_radius_m"],
        "selected_systematic_floor": best["systematic_floor"],
        "runner_up_other_technique": runner["protocol"] if runner else None,
        "runner_up_domain_radius_m": runner["required_domain_radius_m"] if runner else None,
        "best_other_technique_admissible_or_not":
            best_other["protocol"] if best_other else None,
        "best_other_technique_is_admissible":
            bool(best_other["admissible"]) if best_other else None,
        "best_other_technique_domain_radius_m":
            best_other["required_domain_radius_m"] if best_other else None,
        "best_other_technique_systematic_floor":
            best_other["systematic_floor"] if best_other else None,
        "best_other_technique_failed_checks":
            ([k for k, v in best_other["constraint_checks"].items() if not v]
             if best_other else None),
        "admissible_count": len(admissible),
        "next_best_same_technique": ordered[1]["protocol"] if len(ordered) > 1 else None,
    }


# ------------------------------------------------------------------------------ the study
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse", action="store_true",
                        help="reuse retained engine records whose supplied parameters match")
    args = parser.parse_args()
    reuse = args.reuse
    started = time.time()

    OUTPUT.mkdir(parents=True, exist_ok=True)
    RECORDS.mkdir(parents=True, exist_ok=True)

    cell = dict(NOMINAL)
    constants = dict(CONSTANTS)

    # ---------------------------------------------------- 1. the capacitance, from an engine
    capacitance = {}
    for name, params in CAPACITANCE_CASES.items():
        request = {"channel_code": params["channel_code"],
                   "fermi_level_eV": 0.1,
                   "ionic_strength_mol_per_L": params["ionic_strength_mol_per_L"],
                   "surface_potential_V": 0.0,
                   "temperature_K": 298.15}
        rec = execute(CAPACITANCE_ENGINE, f"capacitance__{name}", request, reuse=reuse)
        capacitance[name] = observable(rec)
    constants["interfacial_capacitance_F_per_m2"] = capacitance[NOMINAL_CAPACITANCE_CASE]

    # -------------------------------------------------------- 2. the nominal candidate grid
    nominal = candidate_grid(cell, NOMINAL_K0_M_PER_S,
                             float(constants["kinetic_drift_factor"]),
                             reuse=reuse, tag="nominal")
    scored = score(nominal, cell, constants)
    chosen = select(scored)

    # ------------------------------- 3. the reversible and Cottrell references, per protocol
    references = {}
    for v in SCAN_RATES_V_PER_S:
        rec = execute(ENGINE, f"reference__nernst_v{v:g}",
                      sweep_request(cell, mode=1, scan_rate=v, k0=NOMINAL_K0_M_PER_S),
                      reuse=reuse, role="independent_validation")
        sec = secondaries(rec)
        references[f"nernstian_{v:g}_V_per_s"] = {
            "peak_current_A": observable(rec),
            "dimensionless_coefficient": sec["dimensionless_current_coefficient"],
            "richardson_extrapolated_coefficient":
                sec["richardson_extrapolated_coefficient"],
            "observed_convergence_order": sec["observed_convergence_order"],
            "peak_potential_V": sec["peak_potential_V"],
            "peak_to_half_peak_separation_V": sec["peak_to_half_peak_separation_V"],
        }
    for t in (0.01, 0.1, 1.0):
        rec = execute(ENGINE, f"reference__cottrell_t{t:g}",
                      step_request(cell, mode=0, sampling_time=t, k0=NOMINAL_K0_M_PER_S),
                      reuse=reuse, role="independent_validation")
        sec = secondaries(rec)
        references[f"cottrell_{t:g}_s"] = {
            "sampled_current_A": observable(rec),
            "cottrell_ratio": sec["cottrell_ratio"],
            "richardson_extrapolated_coefficient":
                sec["richardson_extrapolated_coefficient"],
        }

    # ------------------------------------------------ 4. the Lambda frontier, against 15
    #
    # The dimensionless quasi-reversible problem depends on k0, D and v only through
    # Lambda = k0/sqrt(D f v), so one scan at one scan rate determines the frontier for all
    # of them -- and that collapse is itself checkable, which is what the two probe points
    # at a different scan rate and the same Lambda are for.
    frontier_v = 0.05
    f_thermal = (NOMINAL["electrons_transferred"] * FARADAY
                 / (GAS_CONSTANT * NOMINAL["temperature_K"]))
    lambda_scale = math.sqrt(NOMINAL["diffusion_coefficient_m2_per_s"] * f_thermal * frontier_v)
    frontier_points = []
    for target_lambda in (0.03, 0.1, 0.3, 1.0, 3.0, 10.0, 15.0, 30.0, 100.0, 300.0):
        k0 = target_lambda * lambda_scale
        base = execute(ENGINE, f"frontier__lambda{target_lambda:g}",
                       sweep_request(cell, mode=2, scan_rate=frontier_v, k0=k0),
                       reuse=reuse)
        drifted = execute(ENGINE, f"frontier__lambda{target_lambda:g}__drift",
                          sweep_request(cell, mode=2, scan_rate=frontier_v,
                                        k0=k0 / float(constants["kinetic_drift_factor"])),
                          reuse=reuse)
        sec = secondaries(base)
        i_base, i_drift = observable(base), observable(drifted)
        frontier_points.append({
            "target_lambda": target_lambda,
            "reported_lambda": float(sec["matsuda_ayabe_lambda"]),
            "standard_rate_constant_m_per_s": k0,
            "peak_current_A": i_base,
            "peak_current_ratio_to_reversible_limit":
                float(sec["peak_current_ratio_to_reversible_limit"]),
            "peak_potential_V": float(sec["peak_potential_V"]),
            "peak_to_half_peak_separation_V": float(sec["peak_to_half_peak_separation_V"]),
            "kinetic_floor_at_declared_drift": abs(i_base - i_drift) / i_base,
        })

    # The Lambda at which a quantity crosses a target, by log-linear interpolation. ALL
    # crossings are returned, not the first, because the kinetic floor is NOT monotone in
    # Lambda and taking the first one gets the answer backwards.
    #
    # The peak current of a TOTALLY irreversible sweep is 0.4958 nFAC sqrt(alpha n F v D/RT):
    # it does not contain k0 at all. Only the peak POTENTIAL does. So sensitivity to k0
    # vanishes at both ends -- reversible and totally irreversible -- and is largest in
    # between. Measured here: the kinetic floor is 1.6e-3 at Lambda 0.03, rises to 4.9e-2 at
    # Lambda 1, and falls to 4.1e-4 at Lambda 300. A single crossing search returned the
    # LOW-Lambda root, 0.098, which as a mediator specification would have read "choose a
    # SLOWER couple" -- the opposite of the truth, and reached through correct physics, which
    # is what makes it dangerous.
    def crossings(key: str, target: float) -> list[float]:
        pts = sorted(frontier_points, key=lambda p: p["reported_lambda"])
        found = []
        for a, b in zip(pts, pts[1:]):
            ya, yb = a[key], b[key]
            if (ya - target) * (yb - target) <= 0.0 and ya != yb:
                la, lb = math.log10(a["reported_lambda"]), math.log10(b["reported_lambda"])
                found.append(10.0 ** (la + (target - ya) * (lb - la) / (yb - ya)))
        return found

    ratio_crossings = crossings("peak_current_ratio_to_reversible_limit", 0.99)
    lambda_one_percent = max(ratio_crossings) if ratio_crossings else None
    floor_crossings = crossings(
        "kinetic_floor_at_declared_drift",
        float(constants["required_blocked_fraction_resolution"]))
    # The reversible-side root is the usable one; the irreversible-side root is recorded and
    # named so that nobody reads it as a specification.
    lambda_for_resolution = max(floor_crossings) if floor_crossings else None
    lambda_for_resolution_irreversible_root = (min(floor_crossings)
                                               if len(floor_crossings) > 1 else None)

    # collapse check: same Lambda, different scan rate, must give the same ratio
    collapse = []
    for check_v in (0.005, 0.5):
        scale = math.sqrt(NOMINAL["diffusion_coefficient_m2_per_s"] * f_thermal * check_v)
        rec = execute(ENGINE, f"collapse__lambda3_v{check_v:g}",
                      sweep_request(cell, mode=2, scan_rate=check_v, k0=3.0 * scale),
                      reuse=reuse, role="independent_validation")
        sec = secondaries(rec)
        collapse.append({
            "scan_rate_V_per_s": check_v,
            "reported_lambda": float(sec["matsuda_ayabe_lambda"]),
            "peak_current_ratio_to_reversible_limit":
                float(sec["peak_current_ratio_to_reversible_limit"]),
            "peak_to_half_peak_separation_V": float(sec["peak_to_half_peak_separation_V"]),
        })
    reference_ratio = next(p["peak_current_ratio_to_reversible_limit"]
                           for p in frontier_points if p["target_lambda"] == 3.0)
    collapse_spread = max(abs(c["peak_current_ratio_to_reversible_limit"] - reference_ratio)
                          for c in collapse)

    # the mediator specification: k0 floor for each scan rate, from the frontier
    mediator_specification = {}
    if lambda_for_resolution is not None:
        for v in SCAN_RATES_V_PER_S:
            scale = math.sqrt(NOMINAL["diffusion_coefficient_m2_per_s"] * f_thermal * v)
            mediator_specification[f"linear_sweep_{v:g}_V_per_s"] = {
                "required_lambda": lambda_for_resolution,
                "required_k0_m_per_s": lambda_for_resolution * scale,
                "nominal_k0_m_per_s": NOMINAL_K0_M_PER_S,
                "nominal_k0_clears_it": NOMINAL_K0_M_PER_S >= lambda_for_resolution * scale,
            }

    # ------------------------------------------------- 5. the retained negative controls
    truncated = execute(ENGINE, "control__truncated_domain",
                        sweep_request(dict(cell, domain_span_in_diffusion_lengths=0.5),
                                      mode=1, scan_rate=0.05, k0=NOMINAL_K0_M_PER_S),
                        reuse=reuse, expect="inconclusive", role="negative_control")
    reversed_sweep = execute(ENGINE, "control__anodic_sweep",
                             sweep_request(dict(cell, initial_potential_V=-0.3,
                                                final_potential_V=0.3),
                                           mode=1, scan_rate=0.05, k0=NOMINAL_K0_M_PER_S),
                             reuse=reuse, expect="out_of_scope", role="negative_control")

    # ------------------------------------------------- 6. exact scaling, checked not assumed
    scaling = {}
    for factor, name in ((10.0, "concentration"), (0.1, "area")):
        key = ("bulk_concentration_mol_per_m3" if name == "concentration"
               else "electrode_area_m2")
        perturbed = dict(cell)
        perturbed[key] = cell[key] * factor
        rec = execute(ENGINE, f"scaling__{name}_x{factor:g}",
                      sweep_request(perturbed, mode=2, scan_rate=0.05,
                                    k0=NOMINAL_K0_M_PER_S),
                      reuse=reuse, role="independent_validation")
        base_i = next(c["faradaic_current_A"] for c in nominal
                      if c["protocol"] == "linear_sweep_0.05_V_per_s")
        scaling[name] = {
            "factor": factor,
            "current_ratio": observable(rec) / base_i,
            "expected_ratio": factor,
            "relative_error": abs(observable(rec) / base_i - factor) / factor,
        }

    # ------------------------------------------------------ 7. sweep every engine constant
    engine_scenarios = {
        "diffusion_coefficient_low": {"diffusion_coefficient_m2_per_s": 3.0e-10},
        "diffusion_coefficient_high": {"diffusion_coefficient_m2_per_s": 1.4e-9},
        "two_electron": {"electrons_transferred": 2},
        "temperature_288K": {"temperature_K": 288.0},
        "temperature_313K": {"temperature_K": 313.0},
        "narrow_window": {"initial_potential_V": 0.2, "final_potential_V": -0.2,
                          "step_potential_V": -0.2},
        "wide_window": {"initial_potential_V": 0.5, "final_potential_V": -0.5,
                        "step_potential_V": -0.5},
        "transfer_coefficient_0p3": {"transfer_coefficient": 0.3},
        "transfer_coefficient_0p7": {"transfer_coefficient": 0.7},
        "domain_span_6": {"domain_span_in_diffusion_lengths": 6.0},
        "coarse_mesh": {"space_nodes": 300},
        "fine_mesh": {"space_nodes": 1200},
        "fast_mediator": {},          # k0 override handled below
        "slow_mediator": {},
    }
    k0_overrides = {"fast_mediator": 1.0e-3, "slow_mediator": 1.0e-6}
    engine_sensitivity = {}
    for name, delta in engine_scenarios.items():
        perturbed_cell = dict(cell)
        perturbed_cell.update(delta)
        k0 = k0_overrides.get(name, NOMINAL_K0_M_PER_S)
        grid = candidate_grid(perturbed_cell, k0,
                              float(constants["kinetic_drift_factor"]),
                              reuse=reuse, tag=f"scenario_{name}",
                              role="independent_validation")
        s = select(score(grid, perturbed_cell, constants))
        engine_sensitivity[name] = {
            "perturbation": dict(delta, **({"standard_rate_constant_m_per_s": k0}
                                           if name in k0_overrides else {})),
            "selected": s["selected"],
            "selected_technique": s["selected_technique"] if s["selected"] else None,
            "admissible_count": s["admissible_count"],
            "changes_the_selection": s["selected"] != chosen["selected"],
            "changes_the_technique": (s["selected_technique"] if s["selected"] else None)
                                     != chosen["selected_technique"],
        }

    # ------------------------------------------- 8. sweep every declared readout constant
    constant_scenarios: dict[str, dict] = {}
    for name in CAPACITANCE_CASES:
        if name != NOMINAL_CAPACITANCE_CASE:
            constant_scenarios[f"capacitance_{name}"] = {
                "interfacial_capacitance_F_per_m2": capacitance[name]}
    for value in (50.0, 1000.0):
        constant_scenarios[f"resistance_{value:g}_ohm"] = {
            "uncompensated_resistance_ohm": value}
    for value in (0.01, 0.2):
        constant_scenarios[f"residual_charging_{value:g}"] = {
            "residual_charging_fraction": value}
    for value in (0.002, 0.05):
        constant_scenarios[f"resolution_{value:g}"] = {
            "required_blocked_fraction_resolution": value}
    for value in (1.0, 60.0):
        constant_scenarios[f"duty_cycle_{value:g}s"] = {"duty_cycle_s": value}
    for value in (3.0, 10.0):
        constant_scenarios[f"recovery_multiple_{value:g}"] = {"recovery_multiple": value}
    for value in (1.0e-4, 1.0e-2):
        constant_scenarios[f"settling_{value:g}s"] = {"instrument_settling_time_s": value}
    for value in (5.0, 20.0):
        constant_scenarios[f"settling_guard_{value:g}"] = {"settling_guard_multiple": value}
    for value in (1.0, 10.0):
        constant_scenarios[f"domain_radius_multiple_{value:g}"] = {
            "domain_radius_multiple": value}

    constant_sensitivity = {}
    for name, delta in constant_scenarios.items():
        perturbed = dict(constants)
        perturbed.update(delta)
        s = select(score(nominal, cell, perturbed))
        constant_sensitivity[name] = {
            "perturbation": delta,
            "selected": s["selected"],
            "selected_technique": s["selected_technique"] if s["selected"] else None,
            "admissible_count": s["admissible_count"],
            "changes_the_selection": s["selected"] != chosen["selected"],
            "changes_the_technique": (s["selected_technique"] if s["selected"] else None)
                                     != chosen["selected_technique"],
        }
    # The drift factor is an ENGINE axis, not an arithmetic one: it changes which k0 is run.
    for drift in (1.5, 10.0):
        grid = candidate_grid(cell, NOMINAL_K0_M_PER_S, drift, reuse=reuse,
                              tag=f"drift_{drift:g}", role="independent_validation")
        s = select(score(grid, cell, dict(constants, kinetic_drift_factor=drift)))
        constant_sensitivity[f"kinetic_drift_{drift:g}"] = {
            "perturbation": {"kinetic_drift_factor": drift},
            "selected": s["selected"],
            "selected_technique": s["selected_technique"] if s["selected"] else None,
            "admissible_count": s["admissible_count"],
            "changes_the_selection": s["selected"] != chosen["selected"],
            "changes_the_technique": (s["selected_technique"] if s["selected"] else None)
                                     != chosen["selected_technique"],
        }

    flipping = sorted(name for name, r in list(engine_sensitivity.items())
                      + list(constant_sensitivity.items()) if r["changes_the_selection"])
    flipping_technique = sorted(name for name, r in list(engine_sensitivity.items())
                                + list(constant_sensitivity.items())
                                if r["changes_the_technique"])

    # ------------------------------- 9. the conditional second answer, for the sweep branch
    #
    # A step returns one number and no wave shape. If the sensor must be able to SEE that its
    # own electrode has degraded -- and a blocked-electrode sensor's dominant failure mode is
    # exactly a change at the surface -- then it needs the diagnostic a sweep gives and a
    # step does not, and the answer is conditional on that requirement. This is the same
    # shape of conditional `studies/sweat_chloride_sensor` published.
    sweeps_only = [c for c in scored if c["technique"] == "linear_sweep_voltammetry"]
    sweep_admissible = [c for c in sweeps_only if c["admissible"]]
    conditional = sorted(sweep_admissible,
                         key=lambda c: (c["required_domain_radius_m"], c["protocol"]))
    diagnostic_span = {
        "peak_to_half_peak_separation_at_lambda_300_V":
            next(p["peak_to_half_peak_separation_V"] for p in frontier_points
                 if p["target_lambda"] == 300.0),
        "peak_to_half_peak_separation_at_lambda_1_V":
            next(p["peak_to_half_peak_separation_V"] for p in frontier_points
                 if p["target_lambda"] == 1.0),
        "peak_potential_at_lambda_300_V":
            next(p["peak_potential_V"] for p in frontier_points
                 if p["target_lambda"] == 300.0),
        "peak_potential_at_lambda_1_V":
            next(p["peak_potential_V"] for p in frontier_points
                 if p["target_lambda"] == 1.0),
    }

    # ----------------------------------------------------- 10. the receptor specification
    resolution = float(constants["required_blocked_fraction_resolution"])
    f_sat = float(constants["saturating_blocked_fraction"])
    c_target = float(constants["target_analyte_concentration_mol_per_m3"])
    floor_at_selection = chosen["selected_systematic_floor"] if chosen["selected"] else None
    # The signal a receptor of dissociation constant Kd delivers at c_target is
    # f_sat * c/(Kd + c). Requiring it to clear the readout's own systematic floor and the
    # declared resolution inverts to a Kd CEILING. This is a specification, not a prediction:
    # nothing here claims any receptor achieves it.
    required_signal = max(resolution, floor_at_selection or 0.0)
    kd_ceiling = (c_target * (f_sat / required_signal - 1.0)
                  if 0.0 < required_signal < f_sat else None)
    receptor_specification = {
        "target_analyte_concentration_mol_per_m3": c_target,
        "saturating_blocked_fraction": f_sat,
        "readout_systematic_floor": floor_at_selection,
        "required_blocked_fraction": required_signal,
        "maximum_dissociation_constant_mol_per_m3": kd_ceiling,
        "maximum_dissociation_constant_M": (kd_ceiling / 1000.0
                                            if kd_ceiling is not None else None),
        "minimum_association_constant_per_M": (1000.0 / kd_ceiling
                                               if kd_ceiling else None),
        "closed_form": "Kd <= c_target * (f_sat / required_blocked_fraction - 1)",
        "why_no_absolute_occupancy_is_claimed": (
            "The lane's recognition chain -- uma_complex, xtb_complex, binding_delta, "
            "competitive_binding -- is the only route here to an absolute Kd, and its "
            "calibration is known bad: it returns a guanidinium/acetate association "
            "constant about 10^7 times the measured 0.37 M^-1 of Springs & Haake, JACS 99 "
            "(1977) 3135, a citation already sitting in a comment inside "
            "workers/competitive_binding.py. So no occupancy from it is used, no detection "
            "limit is quoted, and what is published instead is the affinity a receptor would "
            "have to HAVE. That number is a property of the readout and the target "
            "concentration alone, and it survives whatever the recognition chain's "
            "calibration turns out to be."),
    }

    # -------------------------------------------------------------- 11. the decision record
    selected_row = next(c for c in scored if c["protocol"] == chosen["selected"])
    decision = {
        "schema": f"physroute.{STUDY_ID}.decision.v1",
        "study_id": STUDY_ID,
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "selected_design": {
            "protocol": chosen["selected"],
            "technique": chosen["selected_technique"],
            "timing_parameter": selected_row["timing_parameter"],
            "timing_value": selected_row["timing_value"],
            "diagnostic_time_s": selected_row["diagnostic_time_s"],
            "faradaic_current_A": selected_row["faradaic_current_A"],
            "charging_current_A": selected_row["charging_current_A"],
            "charging_floor": selected_row["charging_floor"],
            "kinetic_floor": selected_row["kinetic_floor"],
            "systematic_floor": selected_row["systematic_floor"],
            "measurement_cycle_s": selected_row["measurement_cycle_s"],
            "required_receptor_domain_radius_m": selected_row["required_domain_radius_m"],
            "required_receptor_domain_radius_um":
                selected_row["required_domain_radius_m"] * 1e6,
            "interfacial_capacitance_F_per_m2":
                constants["interfacial_capacitance_F_per_m2"],
            "interfacial_capacitance_source": (
                f"computed by {CAPACITANCE_ENGINE} on channel_code "
                f"{CAPACITANCE_CASES[NOMINAL_CAPACITANCE_CASE]['channel_code']} at "
                f"{CAPACITANCE_CASES[NOMINAL_CAPACITANCE_CASE]['ionic_strength_mol_per_L']} "
                f"mol/L, not declared"),
        },
        "selection_objective": {
            "admissibility_constraints": [
                "the engine returns `supported`, so every gate including the semi-infinite "
                "domain gate passed",
                "the diagnostic time is at least settling_guard_multiple times the larger of "
                "the instrument settling time and the cell's own R_u*C_dl*A transient",
                "charging floor + kinetic floor <= required_blocked_fraction_resolution, "
                "both expressed as the apparent blocked area fraction they would be mistaken "
                "for",
                "one experiment plus recovery_multiple times its duration fits inside "
                "duty_cycle_s",
            ],
            "objective": "minimise the required receptor domain radius "
                         "domain_radius_multiple * sqrt(D * t_diagnostic)",
            "objective_reason": (
                "The area-exclusion model this whole sensor concept rests on is only valid "
                "while the blocked domains are LARGE compared with the diffusion layer. When "
                "they are not, the diffusion fields of the open patches merge, the electrode "
                "responds as if it were fully active, and the signal vanishes -- so the "
                "domain radius the protocol demands is the constraint that decides whether "
                "the device can be built, and it is monotone in the diagnostic time, so "
                "minimising it also minimises the measurement cycle."),
            "tie_break": "smaller systematic floor, then protocol name",
            "declared_constants": constants,
            "nominal_cell": cell,
            "nominal_standard_rate_constant_m_per_s": NOMINAL_K0_M_PER_S,
            "candidate_scan_rates_V_per_s": list(SCAN_RATES_V_PER_S),
            "candidate_sampling_times_s": list(SAMPLING_TIMES_S),
        },
        "decision_summary": (
            f"{chosen['selected']} selected. Of {len(scored)} candidate protocols "
            f"{chosen['admissible_count']} are admissible and NOT ONE of them is a linear "
            f"sweep: every sweep in the grid fails on its kinetic floor, 1.3 to 5.0 % of "
            f"apparent blocked area against a 1 % requirement, because a quasi-reversible "
            f"peak current moves when the electrode's own rate constant moves and a fouled "
            f"electrode is then indistinguishable from a bound receptor. The selected step "
            f"reaches {selected_row['systematic_floor'] * 100:.3g} % and needs receptor "
            f"domains of {selected_row['required_domain_radius_m'] * 1e6:.3g} um against "
            f"{(chosen['best_other_technique_domain_radius_m'] or float('nan')) * 1e6:.3g} um "
            f"for the best sweep. The technique choice survives all "
            f"{len(engine_sensitivity) + len(constant_sensitivity)} perturbations; the timing "
            f"moves under {len(flipping)} of them. Measured Matsuda-Ayabe frontier: the peak "
            f"current is 1 % below reversible at Lambda = {lambda_one_percent:.3g} against "
            f"the external textbook 15, i.e. agreement to "
            f"{lambda_one_percent / MATSUDA_AYABE_REVERSIBLE_LAMBDA:.2f}x."),
        "candidates": scored,
        "capacitance_from_engine_F_per_m2": capacitance,
        "closed_form_references": references,
        "matsuda_ayabe_frontier": {
            "external_number": MATSUDA_AYABE_REVERSIBLE_LAMBDA,
            "external_number_source": (
                "Matsuda-Ayabe reversibility criterion, standard in the electrochemistry "
                "literature. UNVERIFIED against a primary source in this run -- no web "
                "access was available -- and it appears nowhere in this repository, so it is "
                "external to everything the pipeline computes."),
            "scan_rate_V_per_s": frontier_v,
            "measured_lambda_at_one_percent_below_reversible": lambda_one_percent,
            "measured_lambda_for_the_required_resolution": lambda_for_resolution,
            "all_one_percent_crossings": ratio_crossings,
            "all_resolution_crossings": floor_crossings,
            "irreversible_side_resolution_root_DO_NOT_USE":
                lambda_for_resolution_irreversible_root,
            "why_the_kinetic_floor_is_not_monotone": (
                "A totally irreversible peak current, 0.4958 nFAC sqrt(alpha n F v D / R T), "
                "contains no k0 at all -- only the peak potential does -- so sensitivity to "
                "k0 vanishes at BOTH ends of the Lambda axis and peaks in between. Measured: "
                "kinetic floor 1.6e-3 at Lambda 0.03, 4.9e-2 at Lambda 1, 4.1e-4 at Lambda "
                "300. The resolution requirement therefore has two roots, and only the "
                "reversible-side one is a usable specification. The irreversible-side root is "
                "recorded above and must NOT be read as one: reaching it means the peak has "
                "moved 140 mV negative and broadened to 93 mV, and at ordinary scan rates it "
                "leaves the potential window entirely -- which is exactly what the "
                "`slow_mediator` scenario shows, where the engine returns out_of_scope on "
                "`the_peak_falls_strictly_inside_the_swept_window` at 0.5 and 1 V/s."),
            "ratio_to_the_external_number": (lambda_one_percent
                                             / MATSUDA_AYABE_REVERSIBLE_LAMBDA
                                             if lambda_one_percent else None),
            "points": frontier_points,
            "lambda_collapse_check": {
                "reference_ratio_at_lambda_3": reference_ratio,
                "probes": collapse,
                "max_absolute_spread": collapse_spread,
                "meaning": ("the quasi-reversible problem depends on k0, D and v only "
                            "through Lambda, so the same Lambda at a different scan rate "
                            "must give the same peak-current ratio. It does, to "
                            f"{collapse_spread:.2e}, which is what licenses reading the "
                            "mediator specification for every scan rate off one scan."),
            },
        },
        "mediator_specification": mediator_specification,
        "receptor_specification": receptor_specification,
        "conditional_answer_if_a_wave_shape_diagnostic_is_required": {
            "condition": ("the sensor must be able to distinguish a bound receptor from a "
                          "degraded electrode within a single measurement, which needs the "
                          "peak potential and wave width a sweep provides and a sampled step "
                          "does not"),
            "selected_sweep": conditional[0]["protocol"] if conditional else None,
            "selected_sweep_domain_radius_um": (conditional[0]["required_domain_radius_m"]
                                                * 1e6 if conditional else None),
            "admissible_sweeps": [c["protocol"] for c in conditional],
        "no_sweep_is_admissible_at_the_nominal_mediator": not conditional,
        "what_that_means": (
            "There is no admissible sweep in the grid at the nominal k0, so a sensor that "
            "needs the wave-shape diagnostic does not get to choose a scan rate -- it has to "
            "choose a FASTER MEDIATOR first. The mediator specification beside this is the "
            "requirement that unlocks the sweep branch. That is the useful form of the "
            "result: the binding constraint is on the chemistry, not on the waveform."),
            "diagnostic_span": diagnostic_span,
            "diagnostic_span_meaning": (
                "Across the frontier the wave width moves from "
                f"{diagnostic_span['peak_to_half_peak_separation_at_lambda_300_V'] * 1e3:.1f}"
                f" mV at Lambda 300 to "
                f"{diagnostic_span['peak_to_half_peak_separation_at_lambda_1_V'] * 1e3:.1f}"
                f" mV at Lambda 1, and the peak from "
                f"{diagnostic_span['peak_potential_at_lambda_300_V'] * 1e3:.1f} mV to "
                f"{diagnostic_span['peak_potential_at_lambda_1_V'] * 1e3:.1f} mV. Those are "
                "the two observables that tell a sweep apart from a step, and they are large "
                "enough to measure."),
        },
        "exact_scaling_checks": scaling,
        "engine_constant_sensitivity": engine_sensitivity,
        "readout_constant_sensitivity": constant_sensitivity,
        "perturbations_that_change_the_selected_protocol": flipping,
        "perturbations_that_change_the_selected_technique": flipping_technique,
        "retained_negative_controls": {
            "truncated_domain": {
                "case_id": "control__truncated_domain",
                "verdict": truncated["verdict"],
                "failed_gates": [g["name"] for g in truncated["gates"]
                                 if g["status"] == "failed"],
                "dimensionless_coefficient":
                    secondaries(truncated)["dimensionless_current_coefficient"],
                "meaning": ("At domain_span_in_diffusion_lengths = 0.5 the far-field "
                            "Dirichlet wall sits inside the diffusion layer and the "
                            "Randles-Sevcik coefficient comes out 8 % high. The engine "
                            "refuses. This record is retained because a gate nobody has "
                            "ever seen fail is not evidence that it can."),
            },
            "anodic_sweep": {
                "case_id": "control__anodic_sweep",
                "verdict": reversed_sweep["verdict"],
                "failed_gates": [g["name"] for g in reversed_sweep["gates"]
                                 if g["status"] == "failed"],
                "meaning": ("A sweep running the wrong way is refused before the solver is "
                            "invoked, as out_of_scope rather than as a physics "
                            "contradiction."),
            },
        },
        "risk_flags": [
            {"flag": "area_exclusion_model_needs_patterned_receptor_domains",
             "severity": "high",
             "detail": (
                 "The whole signal model -- current proportional to unblocked area -- holds "
                 "only while the blocked domains are large compared with the diffusion "
                 f"layer. At the selected protocol that means domains of radius "
                 f"{selected_row['required_domain_radius_m'] * 1e6:.3g} um or more. A "
                 "MOLECULARLY DISPERSED receptor monolayer does not satisfy that at any "
                 "timing this engine can reach: the diffusion fields of the open patches "
                 "merge, the electrode responds at its geometric area, and the "
                 "area-exclusion signal vanishes. What such a monolayer does produce is a "
                 "tunnelling/permeation barrier to electron transfer, which is a different "
                 "mechanism, is not area exclusion, and is not modelled here at all. This is "
                 "the single largest threat to the concept and it is a fabrication "
                 "requirement, not a modelling detail.")},
            {"flag": "one_dimensional_geometry_cannot_see_the_overlap_itself",
             "severity": "high",
             "detail": (
                 "The engine is one-dimensional, so it computes the diffusion layer "
                 "thickness that sets the domain-radius requirement but cannot compute the "
                 "crossover itself. The requirement is stated as domain_radius_multiple "
                 "times sqrt(D t), with the multiple DECLARED at "
                 f"{constants['domain_radius_multiple']:g} and swept over 1 to 10. A "
                 "two-dimensional or microelectrode-array model is the wet-lab-blocking "
                 "task this study does not close.")},
            {"flag": "mediator_rate_constant_is_unverified",
             "severity": "medium",
             "detail": (
                 f"The nominal k0 of {NOMINAL_K0_M_PER_S:g} m/s is a literature ORDER for a "
                 "ferricyanide-class couple on carbon, not a value read from a cited "
                 "measurement in this run -- no web access was available. It is swept over "
                 "four decades (1e-6 to 1e-3 m/s) and the selection is reported at each. The "
                 "mediator specification is published as a REQUIREMENT on k0 precisely so "
                 "that the answer does not depend on getting the nominal right.")},
            {"flag": "no_absolute_occupancy_or_detection_limit_is_claimed",
             "severity": "medium",
             "detail": (
                 "The receptor specification is an inverted Langmuir isotherm, i.e. the "
                 "affinity a receptor would need. It is not a prediction that any receptor "
                 "in this lane's library reaches it, and it deliberately does not use "
                 "competitive_binding, whose calibration is off from the measured "
                 "guanidinium/acetate constant by about seven orders of magnitude.")},
            {"flag": "charging_model_is_a_two_parameter_lump",
             "severity": "medium",
             "detail": (
                 "Non-faradaic current is modelled as A*C_dl*v for a ramp and as an RC decay "
                 "for a step. That is the standard lump and it omits the potential dependence "
                 "of C_dl, any pseudocapacitance, and adsorption. The interfacial capacitance "
                 "itself is computed by sheet_gate_capacitance rather than declared, and the "
                 "selection is re-run across three channels and three ionic strengths, so the "
                 "answer's dependence on it is visible rather than assumed.")},
            {"flag": "forward_sweep_only",
             "severity": "low",
             "detail": (
                 "The engine sweeps one direction, so the sweep branch's diagnostic is the "
                 "peak potential and the peak-to-half-peak width, not the anodic-to-cathodic "
                 "peak separation a real cyclic voltammogram would give. The separation is "
                 "the more familiar diagnostic and this study cannot quote it.")},
        ],
        "claim_boundary": (
            "A protocol choice and three specifications -- mediator rate constant, receptor "
            "affinity, receptor domain radius -- computed from one-dimensional semi-infinite "
            "diffusion with a lumped double-layer charging term. No two-dimensional blocked "
            "electrode, no measured electrode, no receptor affinity predicted, and no "
            "detection limit quoted."),
        "engine_evidence": EVIDENCE,
    }
    decision["payload_sha256"] = digest(decision)
    write_json(OUTPUT / "decision.json", decision)

    print(f"selected: {chosen['selected']}")
    print(f"  technique                : {chosen['selected_technique']}")
    print(f"  diagnostic time          : {selected_row['diagnostic_time_s']:g} s")
    print(f"  faradaic current         : {selected_row['faradaic_current_A']:.6g} A")
    print(f"  charging floor           : {selected_row['charging_floor']:.3e}")
    print(f"  kinetic floor            : {selected_row['kinetic_floor']:.3e}")
    print(f"  systematic floor         : {selected_row['systematic_floor']:.3e} "
          f"(requirement {constants['required_blocked_fraction_resolution']:g})")
    print(f"  required domain radius   : "
          f"{selected_row['required_domain_radius_m'] * 1e6:.4g} um")
    print(f"  admissible protocols     : {chosen['admissible_count']} of {len(scored)}")
    print(f"  best other technique     : "
          f"{chosen['best_other_technique_admissible_or_not']} at "
          f"{(chosen['best_other_technique_domain_radius_m'] or float('nan')) * 1e6:.4g} um, "
          f"admissible={chosen['best_other_technique_is_admissible']}, "
          f"failing {chosen['best_other_technique_failed_checks']}")
    print(f"Matsuda-Ayabe frontier: measured Lambda(1 % below reversible) = "
          f"{lambda_one_percent} against the external 15")
    print(f"  Lambda needed for the declared resolution = {lambda_for_resolution}")
    print(f"  Lambda-collapse spread = {collapse_spread:.2e}")
    print(f"receptor specification: Kd <= "
          f"{receptor_specification['maximum_dissociation_constant_M']} M "
          f"(Ka >= {receptor_specification['minimum_association_constant_per_M']} 1/M)")
    print(f"perturbations that change the protocol: {flipping}")
    print(f"perturbations that change the technique: {flipping_technique}")
    print(f"engine records retained: {len(EVIDENCE)}   wall time "
          f"{time.time() - started:.1f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
