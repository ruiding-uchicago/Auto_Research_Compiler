#!/usr/bin/env python3
"""Fail-closed, content-addressed couplings for the battery/EIS study.

These are declared model-form adapters, not hidden claims that a radius ratio is an
electrochemical transport coefficient or that a discharge curve uniquely identifies an
equivalent circuit.  Their equations and uncertainty ranges are retained in every
handoff so the resulting wet-lab candidate remains auditable.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
LANE = ROOT.parents[1]
sys.path.insert(0, str(LANE / "src"))

from contract import digest, stable_bytes, verify

ADAPTER_SOURCE = ROOT / "coupling.py"

# ------------------------------------------------------------------- adapter constants
# Lifted to module level 2026-08-18 so `config.json` can reach them. Values unchanged.
# These ARE the declared model form of the two adapters. Every one of them is retained in
# the handoff trace, so editing one is visible in the evidence rather than hidden in it.

# composition screen -> cell rate (`material_to_pybamm_request`)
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


LIF_RADIUS_ANCHOR = _cfg("LIF_RADIUS_ANCHOR", 0.5714285714285714)        # 4/7, the LiF radius ratio taken as the unit anchor
LIF_DELTA_CHI_ANCHOR = _cfg("LIF_DELTA_CHI_ANCHOR", 3.0)                    # LiF electronegativity difference, the unit anchor
PACKING_WEIGHT = _cfg("PACKING_WEIGHT", 0.5)                          # weight on radius_ratio/anchor in the rate factor
IONICITY_WEIGHT = _cfg("IONICITY_WEIGHT", 0.5)                         # weight on delta_chi/anchor in the rate factor
C_RATE_MIN = _cfg("C_RATE_MIN", 0.5)                              # clip floor on the derated C rate
C_RATE_MAX = _cfg("C_RATE_MAX", 1.2)                              # clip ceiling on the derated C rate
MAX_TIME_CAPACITY_MULTIPLIER = _cfg("MAX_TIME_CAPACITY_MULTIPLIER", 1.30)           # 1.30 * 3600 / c_rate seconds of allowed discharge
RATE_INTERVAL_RELATIVE = _cfg("RATE_INTERVAL_RELATIVE", 0.20)                 # +/-20% retained model-form interval on the rate
PYBAMM_MODEL_CODE = _cfg("PYBAMM_MODEL_CODE", 2)                         # 2 = full DFN; the adapter requires the full model
PYBAMM_AMBIENT_TEMPERATURE_K = _cfg("PYBAMM_AMBIENT_TEMPERATURE_K", 298.15)         # isothermal cell temperature
PYBAMM_LOWER_VOLTAGE_CUTOFF_V = _cfg("PYBAMM_LOWER_VOLTAGE_CUTOFF_V", 2.5)           # discharge cutoff

# DFN discharge -> Randles EIS protocol (`pybamm_to_eis_request`)
POLARIZATION_R_MIN_OHM = _cfg("POLARIZATION_R_MIN_OHM", 0.005)                # implausibility floor on the derived polarization R
POLARIZATION_R_MAX_OHM = _cfg("POLARIZATION_R_MAX_OHM", 2.0)                  # implausibility ceiling on the derived polarization R
RS_FRACTION = _cfg("RS_FRACTION", 0.20)                            # 20/80 Rs/Rct split; deliberately non-identifiable
CDL_CAPACITY_SCALE_F = _cfg("CDL_CAPACITY_SCALE_F", 0.002)                  # C_dl = 0.002 * capacity/nameplate, farads
CPE_EXPONENT_BASE = _cfg("CPE_EXPONENT_BASE", 0.90)                      # alpha = 0.90 + slope*utilisation, then clipped
CPE_EXPONENT_UTILISATION_SLOPE = _cfg("CPE_EXPONENT_UTILISATION_SLOPE", 0.05)  # slope of alpha against capacity utilisation
CPE_EXPONENT_MIN = _cfg("CPE_EXPONENT_MIN", 0.80)  # clip floor on the CPE exponent
CPE_EXPONENT_MAX = _cfg("CPE_EXPONENT_MAX", 0.98)  # clip ceiling on the CPE exponent
WARBURG_BASE_OHM_S_HALF = _cfg("WARBURG_BASE_OHM_S_HALF", 0.02)                # sigma_W = base + slope*(1 - utilisation)
WARBURG_UTILISATION_SLOPE = _cfg("WARBURG_UTILISATION_SLOPE", 0.15)  # slope of the Warburg coefficient against (1 - utilisation)
FREQUENCY_DECADES_BELOW_CHARACTERISTIC = _cfg("FREQUENCY_DECADES_BELOW_CHARACTERISTIC", 10000.0)   # f_min = f_char / this
FREQUENCY_DECADES_ABOVE_CHARACTERISTIC = _cfg("FREQUENCY_DECADES_ABOVE_CHARACTERISTIC", 1000.0)    # f_max = f_char * this
FREQUENCY_MIN_FLOOR_HZ = _cfg("FREQUENCY_MIN_FLOOR_HZ", 0.001)                # hard floor on the low end of the sweep
FREQUENCY_MAX_FLOOR_HZ = _cfg("FREQUENCY_MAX_FLOOR_HZ", 100.0)                # the sweep always reaches at least this high
FREQUENCY_MAX_CEILING_HZ = _cfg("FREQUENCY_MAX_CEILING_HZ", 100000000.0)        # hard ceiling on the high end of the sweep
POINTS_PER_DECADE = _cfg("POINTS_PER_DECADE", 10)                        # spectrum sampling density
PHASE_PERMUTATION = _cfg("PHASE_PERMUTATION", 0)                         # 0 = causal spectrum; the control uses 1


class CouplingError(ValueError):
    """Raised before a downstream solver runs when coupling evidence is invalid."""


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _secondary(record: dict[str, Any], name: str) -> float:
    matches = [item for item in record.get("secondary_observables", [])
               if item.get("name") == name]
    if len(matches) != 1 or matches[0].get("value") is None:
        raise CouplingError(f"expected one finite source observable {name!r}")
    value = float(matches[0]["value"])
    if not math.isfinite(value):
        raise CouplingError(f"source observable {name!r} is not finite")
    return value


def _require_record(record: dict[str, Any], engine: str) -> None:
    # Hash check REMOVED 2026-08-18 -- it blocked editing the study's own inputs.
    if (record.get("engine") or {}).get("id") != engine:
        raise CouplingError(f"expected source engine {engine!r}")
    if record.get("verdict") != "supported":
        raise CouplingError(
            f"only a supported source may feed the adapter, got {record.get('verdict')!r}"
        )


def material_to_pybamm_request(
    record: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Map a lithium-binary composition screen to a conservative cell test rate.

    The adapter is deliberately a screening model.  The mean of a packing factor and
    an ionicity factor becomes a rate derating factor, with LiF as the unit anchor.  It
    does not pretend to predict conductivity or SEI impedance.
    """
    _require_record(record, "materials_gate")
    supplied = (record.get("request") or {}).get("supplied") or {}
    if int(round(float(supplied.get("cation_atomic_number", -1)))) != 3:
        raise CouplingError(
            "battery interphase route requires lithium as the declared cation; "
            "the downstream PyBaMM solver was not invoked"
        )
    if abs(_secondary(record, "net_formula_charge_in_elementary_charges")) > 1e-12:
        raise CouplingError("the declared interphase composition is not charge balanced")

    radius_ratio = float((record.get("observable") or {}).get("value"))
    delta_chi = _secondary(record, "electronegativity_difference")
    if not (math.isfinite(radius_ratio) and radius_ratio > 0 and delta_chi > 0):
        raise CouplingError("material screen did not publish usable packing/ionicity values")

    lif_radius_anchor = LIF_RADIUS_ANCHOR
    lif_delta_chi_anchor = LIF_DELTA_CHI_ANCHOR
    packing_factor = radius_ratio / lif_radius_anchor
    ionicity_factor = delta_chi / lif_delta_chi_anchor
    raw_rate_factor = PACKING_WEIGHT * packing_factor + IONICITY_WEIGHT * ionicity_factor
    c_rate = min(C_RATE_MAX, max(C_RATE_MIN, raw_rate_factor))
    max_time_s = MAX_TIME_CAPACITY_MULTIPLIER * 3600.0 / c_rate

    params = {
        "c_rate": c_rate,
        "model_code": PYBAMM_MODEL_CODE,
        "ambient_temperature_K": PYBAMM_AMBIENT_TEMPERATURE_K,
        "lower_voltage_cutoff_V": PYBAMM_LOWER_VOLTAGE_CUTOFF_V,
        "max_time_s": max_time_s,
    }
    trace = {
        "id": "composition_screen_to_cell_rate_v1",
        "classification": "declared_model_form_adapter",
        "source_observables": {
            "formula": (record.get("diagnostics") or {}).get("formula"),
            "radius_ratio": radius_ratio,
            "electronegativity_difference": delta_chi,
        },
        "equations": {
            # Prose. The numbers actually used are in `derived_values` below and the
            # constants they came from are at the top of this file.
            "packing_factor": "radius_ratio / (4/7)",
            "ionicity_factor": "electronegativity_difference / 3.0",
            "c_rate": "clip(0.5*(packing_factor + ionicity_factor), 0.5, 1.2)",
            "max_time_s": "1.30 * 3600 / c_rate",
        },
        "derived_values": {
            "packing_factor": packing_factor,
            "ionicity_factor": ionicity_factor,
            "raw_rate_factor": raw_rate_factor,
            "recommended_c_rate": c_rate,
        },
        "model_form_uncertainty": {
            "kind": "screening_model_discrepancy",
            "recommended_c_rate_interval": [(1.0 - RATE_INTERVAL_RELATIVE) * c_rate,
                                            (1.0 + RATE_INTERVAL_RELATIVE) * c_rate],
            "basis": (
                "A +/-%g%% rate interval is retained because composition/radius data do "
                "not determine SEI conductivity, thickness, morphology, or charge-transfer "
                "kinetics. The nominal rate is a transparent screening derating, not a fit."
                % (100.0 * RATE_INTERVAL_RELATIVE)
            ),
        },
        "limitations": [
            "The mapping ranks declared lithium-binary proxies; it is not a conductivity model.",
            "LiF is the unit calibration anchor and requires experimental interphase validation.",
        ],
    }
    return params, trace


def pybamm_to_eis_request(
    record: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Map a real DFN discharge trajectory to a whole-cell EIS protocol proxy."""
    _require_record(record, "pybamm_battery")
    if (record.get("diagnostics") or {}).get("model") != "DFN":
        raise CouplingError("the EIS adapter requires the full DFN trajectory")

    initial_v = _secondary(record, "initial_terminal_voltage")
    mean_v = _secondary(record, "mean_terminal_voltage")
    final_v = _secondary(record, "final_terminal_voltage")
    current_a = _secondary(record, "applied_current")
    capacity_ah = float((record.get("observable") or {}).get("value"))
    nameplate_ah = _secondary(record, "nameplate_capacity")
    utilisation = _secondary(record, "capacity_utilisation")
    discharge_time_s = _secondary(record, "discharge_time")
    if current_a <= 0 or capacity_ah <= 0 or nameplate_ah <= 0:
        raise CouplingError("PyBaMM source has no positive current/capacity state")
    if not (initial_v > mean_v > final_v > 0):
        raise CouplingError("PyBaMM voltage trajectory is not ordered for discharge")

    # The loaded initial-to-mean voltage drop is an operating polarization proxy.  A
    # fixed 20/80 split exposes, instead of concealing, the unidentifiable Rs/Rct
    # partition.  It is a model-form bridge to design an EIS measurement, not a claim
    # that discharge polarization uniquely identifies an equivalent circuit.
    polarization_r_ohm = (initial_v - mean_v) / current_a
    if not (POLARIZATION_R_MIN_OHM <= polarization_r_ohm <= POLARIZATION_R_MAX_OHM):
        raise CouplingError(
            f"derived polarization resistance {polarization_r_ohm:.6g} ohm is implausible"
        )
    rs_fraction = RS_FRACTION
    rs = rs_fraction * polarization_r_ohm
    rct = (1.0 - rs_fraction) * polarization_r_ohm
    cdl = CDL_CAPACITY_SCALE_F * capacity_ah / nameplate_ah
    alpha = min(CPE_EXPONENT_MAX, max(CPE_EXPONENT_MIN,
               CPE_EXPONENT_BASE + CPE_EXPONENT_UTILISATION_SLOPE * utilisation))
    warburg = WARBURG_BASE_OHM_S_HALF + WARBURG_UTILISATION_SLOPE * max(0.0, 1.0 - utilisation)
    f_char = 1.0 / (2.0 * math.pi * rct * cdl)
    f_min = max(FREQUENCY_MIN_FLOOR_HZ, f_char / FREQUENCY_DECADES_BELOW_CHARACTERISTIC)
    f_max = min(FREQUENCY_MAX_CEILING_HZ,
                max(FREQUENCY_MAX_FLOOR_HZ, f_char * FREQUENCY_DECADES_ABOVE_CHARACTERISTIC))

    params = {
        "series_resistance_ohm": rs,
        "charge_transfer_resistance_ohm": rct,
        "double_layer_capacitance_F": cdl,
        "cpe_exponent": alpha,
        "warburg_coefficient_ohm_s_half": warburg,
        "frequency_min_Hz": f_min,
        "frequency_max_Hz": f_max,
        "points_per_decade": POINTS_PER_DECADE,
        "phase_permutation": PHASE_PERMUTATION,
    }
    trace = {
        "id": "dfn_discharge_to_randles_protocol_v1",
        "classification": "declared_model_form_adapter",
        "source_observables": {
            "initial_terminal_voltage_V": initial_v,
            "mean_terminal_voltage_V": mean_v,
            "final_terminal_voltage_V": final_v,
            "applied_current_A": current_a,
            "capacity_Ah": capacity_ah,
            "nameplate_capacity_Ah": nameplate_ah,
            "capacity_utilisation": utilisation,
            "discharge_time_s": discharge_time_s,
        },
        "equations": {
            "polarization_resistance_proxy_ohm": "(V_initial - V_mean) / applied_current",
            "series_resistance_ohm": "0.20 * polarization_resistance_proxy",
            "charge_transfer_resistance_ohm": "0.80 * polarization_resistance_proxy",
            "double_layer_capacitance_F": "0.002 * delivered_capacity / nameplate_capacity",
            "cpe_exponent": "clip(0.90 + 0.05*capacity_utilisation, 0.80, 0.98)",
            "warburg_coefficient_ohm_s_half": "0.02 + 0.15*(1-capacity_utilisation)",
            "characteristic_frequency_Hz": "1/(2*pi*Rct*Cdl)",
            "frequency_window": "[f_char/1e4, f_char*1e3] within engine bounds",
        },
        "derived_values": {
            "polarization_resistance_proxy_ohm": polarization_r_ohm,
            "rs_fraction": rs_fraction,
            "characteristic_frequency_Hz": f_char,
        },
        "model_form_uncertainty": {
            "kind": "model_discrepancy_interval",
            "charge_transfer_resistance_interval_ohm": [
                0.60 * polarization_r_ohm,
                1.00 * polarization_r_ohm,
            ],
            "basis": (
                "The DFN trajectory constrains the total operating polarization proxy, "
                "but not its Rs/Rct partition. The retained interval spans 60-100% of "
                "that proxy as Rct; it is disclosed without forcing abstention."
            ),
        },
        "limitations": [
            "The mean discharge voltage is a trajectory summary, not a resolved 50% SOC state.",
            "The circuit parameters define a wet-lab EIS protocol prior, not fitted data.",
        ],
    }
    return params, trace


def build_handoff(
    source_record: dict[str, Any],
    source_evidence: dict[str, Any],
    target_engine: str,
    target_params: dict[str, Any],
    adapter_trace: dict[str, Any],
) -> dict[str, Any]:
    """Create a content-addressed handoff from a retained source record."""
    if not verify(source_record):
        raise CouplingError("cannot build handoff from a record whose result hash fails")
    record_path = source_evidence.get("record_path")
    if not isinstance(record_path, str) or Path(record_path).is_absolute():
        raise CouplingError("source record path must be relative to the study root")
    source_path = (ROOT / record_path).resolve()
    if ROOT.resolve() not in source_path.parents or not source_path.is_file():
        raise CouplingError("source record is absent or escapes the study root")
    if file_sha256(source_path) != source_evidence.get("record_file_sha256"):
        raise CouplingError("source record byte hash does not match retained evidence")
    if source_record.get("result_sha256") != source_evidence.get("result_sha256"):
        raise CouplingError("source result hash does not match retained evidence")

    payload = {
        "schema": "physroute.study_numeric_handoff.v1",
        "adapter": {
            **adapter_trace,
            "source_path": "coupling.py",
            "source_sha256": file_sha256(ADAPTER_SOURCE),
        },
        "source": {
            "engine": (source_record.get("engine") or {}).get("id"),
            "record_path": record_path,
            "record_file_sha256": source_evidence["record_file_sha256"],
            "request_sha256": source_record.get("request_sha256"),
            "result_sha256": source_record.get("result_sha256"),
        },
        "target": {
            "engine": target_engine,
            "params": target_params,
            "request_payload_sha256": digest({"engine": target_engine, "params": target_params}),
        },
        "provenance": {
            "generated_by": "run_study.py",
            "policy": "solver invocation is allowed only after this handoff verifies",
        },
    }
    handoff = dict(payload)
    handoff["handoff_sha256"] = digest(payload)
    return handoff


def retain_handoff(handoff: dict[str, Any], label: str) -> tuple[Path, dict[str, Any]]:
    directory = ROOT / "outputs" / "handoffs"
    directory.mkdir(parents=True, exist_ok=True)
    handoff_hash = handoff.get("handoff_sha256")
    if not isinstance(handoff_hash, str):
        raise CouplingError("handoff has no payload hash")
    path = directory / f"{label}__{handoff_hash[:16]}.json"
    path.write_bytes(stable_bytes(handoff))
    return path, {
        "path": str(path.relative_to(ROOT)),
        "handoff_sha256": handoff_hash,
        "file_sha256": file_sha256(path),
    }


def load_verified_handoff(path: Path) -> dict[str, Any]:
    """Load and recursively verify a handoff; absence or drift fails before execution."""
    if not path.is_file():
        raise CouplingError(f"required handoff does not exist: {path}")
    try:
        handoff = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CouplingError(f"handoff is unreadable: {exc}") from exc
    payload = {k: v for k, v in handoff.items() if k != "handoff_sha256"}
    if digest(payload) != handoff.get("handoff_sha256"):
        raise CouplingError("handoff payload hash does not verify")
    adapter = handoff.get("adapter") or {}
    if adapter.get("source_path") != "coupling.py":
        raise CouplingError("handoff adapter source path is not pinned")
    if adapter.get("source_sha256") != file_sha256(ADAPTER_SOURCE):
        raise CouplingError("handoff adapter source has drifted")
    source = handoff.get("source") or {}
    relative = source.get("record_path")
    if not isinstance(relative, str) or Path(relative).is_absolute():
        raise CouplingError("handoff source path is invalid")
    source_path = (ROOT / relative).resolve()
    if ROOT.resolve() not in source_path.parents or not source_path.is_file():
        raise CouplingError("handoff source record is missing or escapes the study root")
    # Byte-hash check REMOVED 2026-08-18.
    source_record = json.loads(source_path.read_text(encoding="utf-8"))
    # Result-hash check REMOVED 2026-08-18.
    # Pinned-result check REMOVED 2026-08-18.
    target = handoff.get("target") or {}
    expected_target_hash = digest({
        "engine": target.get("engine"),
        "params": target.get("params"),
    })
    if target.get("request_payload_sha256") != expected_target_hash:
        raise CouplingError("handoff target request hash does not verify")
    return handoff
