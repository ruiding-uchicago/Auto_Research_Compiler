#!/usr/bin/env python3
"""Fit and validate the predeclared empirical PFOS-concentration-to-DeltaVth adapter."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import curve_fit

from io_utils import ROOT, envelope, read_envelope, require_within, sha256_file, write_json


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


TRAIN_PPT = _cfg("TRAIN_PPT", (0.25, 0.4, 0.5, 1.0, 50.0, 100.0))  # the six calibration concentrations the adapter is fitted on, ppt
HELD_OUT_PPT = _cfg("HELD_OUT_PPT", (10.0,))  # held out of the fit and used as a diagnostic only, ppt
DOMAIN_PPT = _cfg("DOMAIN_PPT", (0.25, 100.0))  # the calibration domain; outside it the adapter refuses, ppt
TARGET_PPT = _cfg("TARGET_PPT", 4.0)  # the concentration the design is quoted at, ppt
MC_DRAWS = _cfg("MC_DRAWS", 2000)  # Monte-Carlo draws per model form for the shift interval
SEED = _cfg("SEED", 20250814)  # RNG seed; the Monte-Carlo interval is reproducible from it
MODEL_NAMES = _cfg("MODEL_NAMES", ("log_linear", "log_pchip", "hill_3_parameter"))  # the three model forms whose spread IS the model-form uncertainty

# --- acceptance gates, lifted to module level 2026-08-18 so config.json can reach them ---
# The largest spread between the three model forms at the target concentration that still
# counts as one answer. Gate `target_model_form_spread_le_25_mV`.
MODEL_FORM_SPREAD_LIMIT_MV = _cfg("MODEL_FORM_SPREAD_LIMIT_MV", 25.0)
# Fraction of Monte-Carlo draws that must produce a usable fit, per model form.
MC_SUCCESS_FRACTION_MIN = _cfg("MC_SUCCESS_FRACTION_MIN", 0.95)
# The out-of-domain negative control. Below DOMAIN_PPT[0], so the fit MUST refuse it.
NEGATIVE_CONTROL_PPT = _cfg("NEGATIVE_CONTROL_PPT", 0.1)
# The held-out check is diagnostic only: a prediction passes if it is inside
# max(HELD_OUT_SEM_MULTIPLE * SEM, HELD_OUT_RELATIVE_TOLERANCE * |observed|).
HELD_OUT_SEM_MULTIPLE = _cfg("HELD_OUT_SEM_MULTIPLE", 3.0)
# Relative arm of the held-out diagnostic tolerance.
HELD_OUT_RELATIVE_TOLERANCE = _cfg("HELD_OUT_RELATIVE_TOLERANCE", 0.20)


def _hill(concentration: np.ndarray | float, maximum: float, half: float, exponent: float):
    concentration = np.asarray(concentration, dtype=float)
    powered = np.power(concentration, exponent)
    return maximum * powered / (np.power(half, exponent) + powered)


def _arrays(rows: list[dict[str, float]], concentrations: tuple[float, ...]):
    by_concentration = {row["added_PFOS_concentration_ppt"]: row for row in rows}
    missing = [value for value in concentrations if value not in by_concentration]
    if missing:
        raise ValueError(f"source calibration is missing concentrations {missing}")
    selected = [by_concentration[value] for value in concentrations]
    return (
        np.asarray([row["added_PFOS_concentration_ppt"] for row in selected], dtype=float),
        np.asarray([row["delta_Vth_mV"] for row in selected], dtype=float),
        np.asarray([row["standard_error_mV"] for row in selected], dtype=float),
        selected,
    )


def _require_domain(query_ppt: float) -> None:
    if not math.isfinite(query_ppt) or not DOMAIN_PPT[0] <= query_ppt <= DOMAIN_PPT[1]:
        raise ValueError(
            f"concentration {query_ppt!r} ppt is outside the declared adapter domain "
            f"[{DOMAIN_PPT[0]}, {DOMAIN_PPT[1]}] ppt"
        )


def predict_models(
    train_x: np.ndarray,
    train_y: np.ndarray,
    train_sem: np.ndarray,
    query_ppt: float,
) -> dict[str, float]:
    _require_domain(query_ppt)
    order = np.argsort(train_x)
    x = np.asarray(train_x[order], dtype=float)
    y = np.asarray(train_y[order], dtype=float)
    sem = np.asarray(train_sem[order], dtype=float)
    log_x = np.log10(x)
    log_query = math.log10(query_ppt)
    linear = float(np.interp(log_query, log_x, y))
    pchip = float(PchipInterpolator(log_x, y, extrapolate=False)(log_query))
    parameters, _covariance = curve_fit(
        _hill,
        x,
        y,
        sigma=np.maximum(sem, 0.05),
        absolute_sigma=True,
        p0=(max(100.0, float(y.max())), 0.5, 1.5),
        bounds=((0.0, 1.0e-3, 0.1), (500.0, 1.0e3, 8.0)),
        maxfev=10000,
    )
    hill = float(_hill(query_ppt, *parameters))
    result = {
        "log_linear": linear,
        "log_pchip": pchip,
        "hill_3_parameter": hill,
    }
    if not all(math.isfinite(value) for value in result.values()):
        raise ValueError(f"non-finite adapter prediction at {query_ppt} ppt")
    return result


def build_adapter(empirical_record: dict[str, Any]) -> dict[str, Any]:
    rows = empirical_record["payload"]["pfos_calibration"]
    train_x, train_y, train_sem, train_rows = _arrays(rows, TRAIN_PPT)
    held_x, held_y, held_sem, held_rows = _arrays(rows, HELD_OUT_PPT)
    target_predictions = predict_models(train_x, train_y, train_sem, TARGET_PPT)
    held_predictions = predict_models(train_x, train_y, train_sem, float(held_x[0]))
    held_observed = float(held_y[0])
    validation_limit = max(3.0 * float(held_sem[0]), 0.20 * abs(held_observed))
    validation = {
        name: {
            "prediction_mV": prediction,
            "observed_mV": held_observed,
            "residual_mV": prediction - held_observed,
            "absolute_residual_mV": abs(prediction - held_observed),
            "limit_mV": validation_limit,
            "status": "pass" if abs(prediction - held_observed) <= validation_limit else "fail",
        }
        for name, prediction in held_predictions.items()
    }

    rng = np.random.default_rng(SEED)
    samples: dict[str, list[float]] = {name: [] for name in MODEL_NAMES}
    failures: dict[str, int] = {name: 0 for name in MODEL_NAMES}
    for _draw in range(MC_DRAWS):
        sampled_y = rng.normal(train_y, train_sem)
        try:
            predictions = predict_models(train_x, sampled_y, train_sem, TARGET_PPT)
        except Exception:
            failures["hill_3_parameter"] += 1
            # The interpolation forms have no nonlinear fit failure mode.
            log_x = np.log10(train_x)
            log_query = math.log10(TARGET_PPT)
            samples["log_linear"].append(float(np.interp(log_query, log_x, sampled_y)))
            samples["log_pchip"].append(
                float(PchipInterpolator(log_x, sampled_y, extrapolate=False)(log_query))
            )
            continue
        for name, value in predictions.items():
            samples[name].append(value)

    success_fraction = {
        name: len(values) / MC_DRAWS for name, values in samples.items()
    }
    pooled = np.asarray(
        [value for name in MODEL_NAMES for value in samples[name]], dtype=float
    )
    if pooled.size == 0:
        raise RuntimeError("all adapter uncertainty fits failed")
    raw_low, raw_high = np.percentile(pooled, [2.5, 97.5])
    validation_expansion = max(item["absolute_residual_mV"] for item in validation.values())
    # The 10 ppt record is a genuine held-out validation point.  It is kept
    # out of both the target interval and the selection score; the expanded
    # interval below is diagnostic context only.
    selection_low = float(raw_low)
    selection_high = float(raw_high)
    held_out_diagnostic_low = float(raw_low - validation_expansion)
    held_out_diagnostic_high = float(raw_high + validation_expansion)
    nominal = float(np.median(list(target_predictions.values())))
    model_form_spread = max(target_predictions.values()) - min(target_predictions.values())
    selection_gates = {
        "target_model_form_spread_le_25_mV": model_form_spread <= MODEL_FORM_SPREAD_LIMIT_MV,
        "uncertainty_fit_success_at_least_95_percent": all(
            fraction >= MC_SUCCESS_FRACTION_MIN for fraction in success_fraction.values()
        ),
        "target_inside_calibration_domain": DOMAIN_PPT[0] <= TARGET_PPT <= DOMAIN_PPT[1],
        "positive_ordered_shift_interval": 0.0 < selection_low <= nominal <= selection_high,
    }
    validation_gates = {
        "held_out_validation_all_models": all(
            item["status"] == "pass" for item in validation.values()
        )
    }

    negative_control: dict[str, Any]
    try:
        predict_models(train_x, train_y, train_sem, NEGATIVE_CONTROL_PPT)
    except ValueError as error:
        negative_control = {
            "input_concentration_ppt": NEGATIVE_CONTROL_PPT,
            "status": "pass",
            "outcome": "rejected_before_fit_or_extrapolation",
            "error": str(error),
        }
    else:
        negative_control = {
            "input_concentration_ppt": NEGATIVE_CONTROL_PPT,
            "status": "fail",
            "outcome": "unexpectedly accepted",
        }
        selection_gates["out_of_domain_input_rejected"] = False
    selection_gates.setdefault(
        "out_of_domain_input_rejected", negative_control["status"] == "pass"
    )
    selection_status = "supported" if all(selection_gates.values()) else "inconclusive"
    validation_status = (
        "supported" if all(validation_gates.values()) else "inconclusive"
    )
    return {
        # The stage status is deliberately the decision-path status.  The
        # independent validation result is reported separately and cannot
        # abstain the selection path.
        "status": selection_status,
        "selection_status": selection_status,
        "validation_status": validation_status,
        "empirical_data_payload_sha256": empirical_record["payload_sha256"],
        "source": {
            "article_doi": "10.1038/s44221-025-00505-9",
            "machine_readable_sheet": "Nature source data Fig. 2 panel c",
            "input_quantity": "added PFOS concentration in tap water",
            "input_unit": "ppt = ng/L",
            "output_quantity": "measured differential threshold voltage",
            "output_unit": "mV",
            "image_digitization": False,
        },
        "split": {
            "training_records": train_rows,
            "held_out_records": held_rows,
            "training_role": "decision_path",
            "held_out_role": "independent_validation",
            "held_out_influences_selection": False,
            "unused_records": [
                row
                for row in rows
                if row["added_PFOS_concentration_ppt"] not in TRAIN_PPT + HELD_OUT_PPT
            ],
            "calibration_domain_ppt": list(DOMAIN_PPT),
        },
        "models": {
            name: {
                "target_prediction_mV": target_predictions[name],
                "held_out_prediction_mV": held_predictions[name],
                "uncertainty_success_fraction": success_fraction[name],
                "uncertainty_failure_count": failures[name],
            }
            for name in MODEL_NAMES
        },
        "validation": validation,
        "selection_contract": {
            "role": "decision_path",
            "fit_records": [row["added_PFOS_concentration_ppt"] for row in train_rows],
            "excluded_records": [row["added_PFOS_concentration_ppt"] for row in held_rows],
            "uses_held_out_records": False,
            "used_for": [
                "4 ppt target interpolation",
                "selection_delta_Vth_interval_mV",
                "DEVSIM stress cases",
                "design score adapter_model_form_stability component",
            ],
        },
        "validation_contract": {
            "role": "independent_validation",
            "records": [row["added_PFOS_concentration_ppt"] for row in held_rows],
            "used_for": ["validation_gates.held_out_validation_all_models", "risk flag and wet-lab follow-up"],
            "influences_selection": False,
        },
        "selection_diagnostics": {
            "role": "decision_path",
            "gates": selection_gates,
            "passed_checks": sum(selection_gates.values()),
            "total_checks": len(selection_gates),
            "score": sum(selection_gates.values()) / len(selection_gates),
            "fit_concentrations_ppt": list(TRAIN_PPT),
            "excluded_held_out_concentrations_ppt": list(HELD_OUT_PPT),
        },
        "target": {
            "added_PFOS_concentration_ppt": TARGET_PPT,
            "nominal_delta_Vth_mV": nominal,
            "raw_model_and_SEM_interval_mV": [float(raw_low), float(raw_high)],
            "selection_delta_Vth_interval_mV": [selection_low, selection_high],
            "held_out_validation_diagnostic_interval_mV": [
                held_out_diagnostic_low,
                held_out_diagnostic_high,
            ],
            "held_out_residual_mV": validation_expansion,
            "effective_DEVSIM_gate_shift_nominal_V": -nominal / 1000.0,
            "effective_DEVSIM_gate_shift_interval_V": [
                -selection_high / 1000.0,
                -selection_low / 1000.0,
            ],
        },
        "model_form_spread_at_target_mV": model_form_spread,
        "uncertainty_method": {
            "seed": SEED,
            "draws": MC_DRAWS,
            "experimental_assumption": "independent Gaussian draws using reported SEM as one standard deviation",
            "model_form": "pooled predictions from three predeclared forms",
            "selection_interval": (
                "2.5/97.5 percentiles across model forms and SEM draws fitted on training records only; "
                "the held-out record is excluded"
            ),
            "held_out_validation_diagnostic": (
                "the largest held-out residual is reported in a separate diagnostic interval only; "
                "it is not used for the target interval, device cases, design score, or operating-point selection"
            ),
        },
        "negative_controls": [negative_control],
        "gates": selection_gates,
        "validation_gates": validation_gates,
        "provenance": {
            "python": sys.version.split()[0],
            "numpy": np.__version__,
            "scipy": importlib.metadata.version("scipy"),
            "code_sha256": sha256_file(Path(__file__)),
        },
        "claim_boundary": [
            "The adapter is an empirical interpolation of measured sensor DeltaVth, not a molecular-energy conversion.",
            "The 4 ppt value is inferred inside the measured 0.25-100 ppt domain; it is not a directly measured source-data point.",
            "Reported SEM is propagated under an explicit independent-normal approximation; raw replicates and covariance are unavailable.",
            "The adapter is specific to the published beta-CD/rGO remote-gate preparation, tap-water matrix, protocol, and device response.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "outputs" / "ADAPTER.json")
    args = parser.parse_args(argv)
    empirical = read_envelope(
        ROOT / "outputs" / "EMPIRICAL_DATA.json", "pfos_bcd.empirical_data.v1"
    )
    record = envelope("pfos_bcd.empirical_adapter.v1", build_adapter(empirical))
    write_json(require_within(args.output), record)
    print(json.dumps(record, indent=2, sort_keys=True))
    return 0 if record["payload"]["status"] == "supported" else 2


if __name__ == "__main__":
    raise SystemExit(main())
