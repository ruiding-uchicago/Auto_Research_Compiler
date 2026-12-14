#!/usr/bin/env python3
"""Auditable numerical utilities for the separation co-design sidecar."""

from __future__ import annotations

import hashlib
import json
import math
import random
from pathlib import Path
from typing import Any, Iterable


R_GAS = 8.31446261815324
T95 = {2: 12.706, 3: 4.303, 4: 3.182, 5: 2.776, 6: 2.571,
       7: 2.447, 8: 2.365, 9: 2.306, 10: 2.262}


def dump_json(value: Any) -> str:
    return json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dump_json(value), encoding="utf-8")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def assert_within(path: Path, root: Path) -> Path:
    resolved = path.resolve()
    resolved.relative_to(root.resolve())
    return resolved


def mean_interval(values: Iterable[float]) -> dict[str, Any]:
    sample = [float(value) for value in values]
    if not sample or not all(math.isfinite(value) for value in sample):
        raise ValueError("replicate values must be finite and non-empty")
    n = len(sample)
    mean = sum(sample) / n
    if n < 2:
        sem = half = 0.0
        t_value = None
    else:
        variance = sum((value - mean) ** 2 for value in sample) / (n - 1)
        sem = math.sqrt(max(variance, 0.0) / n)
        t_value = T95.get(n, 1.96)
        half = t_value * sem
    return {
        "mean": mean,
        "sample_standard_error": sem,
        "student_t_95_half_width": half,
        "student_t_95_interval": [mean - half, mean + half],
        "replicates": sample,
        "n": n,
        "t_multiplier": t_value,
    }


def quantile(values: Iterable[float], probability: float) -> float:
    ordered = sorted(float(value) for value in values)
    if not ordered:
        raise ValueError("cannot take a quantile of an empty collection")
    if not 0.0 <= probability <= 1.0:
        raise ValueError("probability must be between zero and one")
    position = probability * (len(ordered) - 1)
    lower = int(math.floor(position))
    upper = int(math.ceil(position))
    if lower == upper:
        return ordered[lower]
    weight = position - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def langmuir_loading(pressure_pa: float, q_sat_mol_kg: float, affinity_pa_inv: float) -> float:
    bp = affinity_pa_inv * pressure_pa
    return q_sat_mol_kg * bp / (1.0 + bp)


def quadratic_loading(pressure_pa: float, n_m_mol_kg: float, ka_pa_inv: float,
                      kb_pa2_inv: float) -> float:
    denominator = 1.0 + ka_pa_inv * pressure_pa + kb_pa2_inv * pressure_pa ** 2
    return (n_m_mol_kg * pressure_pa
            * (ka_pa_inv + 2.0 * kb_pa2_inv * pressure_pa) / denominator)


def fit_langmuir(pressures_pa: Iterable[float], loadings_mol_kg: Iterable[float],
                  weights: Iterable[float] | None = None) -> dict[str, Any]:
    """Fit q=q_sat*b*p/(1+b*p) by profiling q_sat over log(b).

    For a fixed affinity, q_sat has a closed weighted least-squares solution.  This
    leaves a bounded one-dimensional minimisation, implemented here without SciPy so
    the fitting path remains small and inspectable.
    """
    pressures = [float(value) for value in pressures_pa]
    loadings = [float(value) for value in loadings_mol_kg]
    if len(pressures) != len(loadings) or len(pressures) < 3:
        raise ValueError("a Langmuir fit needs at least three paired observations")
    if any(value <= 0.0 or not math.isfinite(value) for value in pressures):
        raise ValueError("pressures must be finite and positive")
    if any(value < 0.0 or not math.isfinite(value) for value in loadings):
        raise ValueError("loadings must be finite and non-negative")
    fit_weights = ([1.0] * len(pressures) if weights is None
                   else [float(value) for value in weights])
    if len(fit_weights) != len(pressures) or any(value <= 0.0 for value in fit_weights):
        raise ValueError("weights must be positive and aligned with observations")

    min_qsat = max(loadings) * (1.0 + 1.0e-9)

    def at(log_b: float) -> tuple[float, float, list[float]]:
        b_value = math.exp(log_b)
        shapes = [b_value * p / (1.0 + b_value * p) for p in pressures]
        denominator = sum(w * x * x for w, x in zip(fit_weights, shapes))
        if denominator <= 0.0:
            return float("inf"), min_qsat, []
        q_sat = sum(w * x * q for w, x, q in zip(fit_weights, shapes, loadings)) / denominator
        q_sat = max(q_sat, min_qsat)
        predicted = [q_sat * x for x in shapes]
        objective = sum(w * (q - pred) ** 2
                        for w, q, pred in zip(fit_weights, loadings, predicted))
        return objective, q_sat, predicted

    lower = math.log(1.0e-12)
    upper = math.log(1.0e-2)
    points = 801
    step = (upper - lower) / (points - 1)
    grid = [lower + index * step for index in range(points)]
    objectives = [at(value)[0] for value in grid]
    best_index = min(range(points), key=objectives.__getitem__)
    a = grid[max(best_index - 2, 0)]
    b = grid[min(best_index + 2, points - 1)]
    golden = (math.sqrt(5.0) - 1.0) / 2.0
    c = b - golden * (b - a)
    d = a + golden * (b - a)
    for _ in range(100):
        if at(c)[0] <= at(d)[0]:
            b, d = d, c
            c = b - golden * (b - a)
        else:
            a, c = c, d
            d = a + golden * (b - a)
    log_affinity = 0.5 * (a + b)
    objective, q_sat, predicted = at(log_affinity)
    affinity = math.exp(log_affinity)
    residuals = [q - pred for q, pred in zip(loadings, predicted)]
    sse = sum(value * value for value in residuals)
    mean_q = sum(loadings) / len(loadings)
    total = sum((value - mean_q) ** 2 for value in loadings)
    return {
        "model": "Langmuir",
        "equation": "q(p)=q_sat*b*p/(1+b*p)",
        "pressure_unit": "Pa",
        "loading_unit": "mol/kg_framework",
        "q_sat_mol_per_kg": q_sat,
        "affinity_per_Pa": affinity,
        "zero_pressure_henry_slope_mol_per_kg_Pa": q_sat * affinity,
        "objective_weighted_sse": objective,
        "rmse_mol_per_kg": math.sqrt(sse / len(loadings)),
        "r_squared": 1.0 - sse / total if total > 0.0 else 1.0,
        "observed_mol_per_kg": loadings,
        "predicted_mol_per_kg": predicted,
        "residuals_mol_per_kg": residuals,
        "pressure_Pa": pressures,
        "fit_method": "profiled q_sat plus bounded golden-section search in log(affinity)",
        "zero_pressure_slope_is_analytic_derivative_not_operating_secant": True,
    }


def fit_quadratic(pressures_pa: Iterable[float], loadings_mol_kg: Iterable[float]) -> dict[str, Any]:
    """Fit pyGAPS/RUPTURA's cooperative Quadratic isotherm.

    At fixed n_m, rearranging the model gives a two-column linear least-squares
    problem in Ka and Kb.  Profiling n_m therefore leaves a bounded 1-D search.
    Pressures are scaled to bar during fitting and converted back to Pa units.
    """
    pressures = [float(value) for value in pressures_pa]
    loadings = [float(value) for value in loadings_mol_kg]
    if len(pressures) != len(loadings) or len(pressures) < 4:
        raise ValueError("a Quadratic fit needs at least four paired observations")
    p_bar = [value / 1.0e5 for value in pressures]
    max_loading = max(loadings)

    def solve_linear(n_m: float) -> tuple[float, float]:
        rows = [(p * (n_m - q), p * p * (2.0 * n_m - q))
                for p, q in zip(p_bar, loadings)]
        aa = sum(a * a for a, _ in rows)
        ab = sum(a * b for a, b in rows)
        bb = sum(b * b for _, b in rows)
        ay = sum(a * q for (a, _), q in zip(rows, loadings))
        by = sum(b * q for (_, b), q in zip(rows, loadings))
        determinant = aa * bb - ab * ab
        if determinant <= 1.0e-30:
            return 0.0, 0.0
        ka = (ay * bb - by * ab) / determinant
        kb = (by * aa - ay * ab) / determinant
        return max(ka, 1.0e-12), max(kb, 1.0e-12)

    def at(log_n_m: float) -> tuple[float, float, float, list[float]]:
        n_m = math.exp(log_n_m)
        ka_bar, kb_bar2 = solve_linear(n_m)
        predicted = [
            n_m * p * (ka_bar + 2.0 * kb_bar2 * p)
            / (1.0 + ka_bar * p + kb_bar2 * p * p)
            for p in p_bar
        ]
        objective = sum((q - estimate) ** 2 for q, estimate in zip(loadings, predicted))
        return objective, ka_bar, kb_bar2, predicted

    lower = math.log(max(max_loading * 0.500001, 1.0e-8))
    upper = math.log(max(max_loading * 100.0, 1.0))
    grid = [lower + (upper - lower) * index / 600.0 for index in range(601)]
    objectives = [at(value)[0] for value in grid]
    best = min(range(len(grid)), key=objectives.__getitem__)
    a = grid[max(best - 2, 0)]
    b = grid[min(best + 2, len(grid) - 1)]
    golden = (math.sqrt(5.0) - 1.0) / 2.0
    c = b - golden * (b - a)
    d = a + golden * (b - a)
    for _ in range(100):
        if at(c)[0] <= at(d)[0]:
            b, d = d, c
            c = b - golden * (b - a)
        else:
            a, c = c, d
            d = a + golden * (b - a)
    log_n_m = 0.5 * (a + b)
    objective, ka_bar, kb_bar2, predicted = at(log_n_m)
    n_m = math.exp(log_n_m)
    ka_pa = ka_bar / 1.0e5
    kb_pa2 = kb_bar2 / 1.0e10
    residuals = [q - estimate for q, estimate in zip(loadings, predicted)]
    sse = sum(value * value for value in residuals)
    mean_q = sum(loadings) / len(loadings)
    total = sum((value - mean_q) ** 2 for value in loadings)
    return {
        "model": "Quadratic",
        "equation": "q(p)=n_m*p*(Ka+2*Kb*p)/(1+Ka*p+Kb*p^2)",
        "pressure_unit": "Pa",
        "loading_unit": "mol/kg_framework",
        "n_m_mol_per_kg": n_m,
        "asymptotic_loading_mol_per_kg": 2.0 * n_m,
        "Ka_per_Pa": ka_pa,
        "Kb_per_Pa2": kb_pa2,
        "zero_pressure_henry_slope_mol_per_kg_Pa": n_m * ka_pa,
        "objective_sse": objective,
        "rmse_mol_per_kg": math.sqrt(sse / len(loadings)),
        "r_squared": 1.0 - sse / total if total > 0.0 else 1.0,
        "observed_mol_per_kg": loadings,
        "predicted_mol_per_kg": predicted,
        "residuals_mol_per_kg": residuals,
        "pressure_Pa": pressures,
        "fit_method": "profile n_m; solve positive Ka,Kb linearized normal equations",
        "zero_pressure_slope_is_analytic_derivative_not_operating_secant": True,
    }


def choose_isotherm_model(pressures_pa: Iterable[float], loadings_mol_kg: Iterable[float]) -> str:
    pressures = [float(value) for value in pressures_pa]
    loadings = [float(value) for value in loadings_mol_kg]
    slopes = [(loadings[index] - loadings[index - 1]) /
              (pressures[index] - pressures[index - 1])
              for index in range(1, len(pressures))]
    cooperative = (len(slopes) >= 3 and min(slopes) > 0.0
                   and max(slopes[1:]) > 1.20 * slopes[0])
    return "Quadratic" if cooperative else "Langmuir"


def fit_isotherm(pressures_pa: Iterable[float], loadings_mol_kg: Iterable[float],
                  model: str) -> dict[str, Any]:
    if model == "Langmuir":
        return fit_langmuir(pressures_pa, loadings_mol_kg)
    if model == "Quadratic":
        return fit_quadratic(pressures_pa, loadings_mol_kg)
    raise ValueError(f"unsupported isotherm model {model!r}")


def bootstrap_langmuir(observations: list[dict[str, Any]], samples: int,
                       random_seed: int) -> list[dict[str, float]]:
    rng = random.Random(random_seed)
    draws: list[dict[str, float]] = []
    for _ in range(samples):
        means = []
        for observation in observations:
            replicates = [float(value) for value in observation["replicate_loadings_mol_per_kg"]]
            resampled = [replicates[rng.randrange(len(replicates))]
                         for _ in range(len(replicates))]
            means.append(sum(resampled) / len(resampled))
        fit = fit_langmuir(
            [float(item["pressure_Pa"]) for item in observations], means)
        draws.append({
            "q_sat_mol_per_kg": float(fit["q_sat_mol_per_kg"]),
            "affinity_per_Pa": float(fit["affinity_per_Pa"]),
            "zero_pressure_henry_slope_mol_per_kg_Pa": float(
                fit["zero_pressure_henry_slope_mol_per_kg_Pa"]),
        })
    return draws


def bootstrap_isotherm(observations: list[dict[str, Any]], samples: int,
                       random_seed: int, model: str) -> list[dict[str, float | str]]:
    rng = random.Random(random_seed)
    draws: list[dict[str, float | str]] = []
    pressures = [float(item["pressure_Pa"]) for item in observations]
    for _ in range(samples):
        means = []
        for observation in observations:
            replicates = [float(value) for value in observation["replicate_loadings_mol_per_kg"]]
            resampled = [replicates[rng.randrange(len(replicates))]
                         for _ in range(len(replicates))]
            means.append(sum(resampled) / len(resampled))
        fit = fit_isotherm(pressures, means, model)
        if model == "Langmuir":
            draws.append({
                "model": "Langmuir",
                "q_sat_mol_per_kg": float(fit["q_sat_mol_per_kg"]),
                "affinity_per_Pa": float(fit["affinity_per_Pa"]),
                "zero_pressure_henry_slope_mol_per_kg_Pa": float(
                    fit["zero_pressure_henry_slope_mol_per_kg_Pa"]),
            })
        else:
            draws.append({
                "model": "Quadratic",
                "n_m_mol_per_kg": float(fit["n_m_mol_per_kg"]),
                "Ka_per_Pa": float(fit["Ka_per_Pa"]),
                "Kb_per_Pa2": float(fit["Kb_per_Pa2"]),
                "zero_pressure_henry_slope_mol_per_kg_Pa": float(
                    fit["zero_pressure_henry_slope_mol_per_kg_Pa"]),
            })
    return draws


def summarise_bootstrap(draws: list[dict[str, float]]) -> dict[str, Any]:
    if not draws:
        raise ValueError("bootstrap draws are empty")
    summary: dict[str, Any] = {"samples": len(draws), "interval_kind": "seed_resampling_percentile"}
    for key in draws[0]:
        if not isinstance(draws[0][key], (int, float)):
            continue
        values = [draw[key] for draw in draws]
        summary[key] = {
            "median": quantile(values, 0.5),
            "percentile_95_interval": [quantile(values, 0.025), quantile(values, 0.975)],
        }
    return summary


def isotherm_loading(pressure_pa: float, fit: dict[str, Any]) -> float:
    if fit.get("model", "Langmuir") in ("Langmuir", "single_site_Langmuir"):
        return langmuir_loading(
            pressure_pa, float(fit["q_sat_mol_per_kg"]), float(fit["affinity_per_Pa"]))
    if fit["model"] == "Quadratic":
        return quadratic_loading(
            pressure_pa, float(fit["n_m_mol_per_kg"]), float(fit["Ka_per_Pa"]),
            float(fit["Kb_per_Pa2"]))
    raise ValueError(f"unsupported isotherm model {fit.get('model')!r}")


def reduced_spreading_pressure(pressure_pa: float, fit: dict[str, Any]) -> float:
    if fit.get("model", "Langmuir") in ("Langmuir", "single_site_Langmuir"):
        return float(fit["q_sat_mol_per_kg"]) * math.log1p(
            float(fit["affinity_per_Pa"]) * pressure_pa)
    if fit["model"] == "Quadratic":
        return float(fit["n_m_mol_per_kg"]) * math.log(
            1.0 + float(fit["Ka_per_Pa"]) * pressure_pa
            + float(fit["Kb_per_Pa2"]) * pressure_pa ** 2)
    raise ValueError(f"unsupported isotherm model {fit.get('model')!r}")


def pressure_at_spreading(spreading_pressure: float, fit: dict[str, Any]) -> float:
    if fit.get("model", "Langmuir") in ("Langmuir", "single_site_Langmuir"):
        qsat = float(fit["q_sat_mol_per_kg"])
        affinity = float(fit["affinity_per_Pa"])
        return math.expm1(min(spreading_pressure / qsat, 700.0)) / affinity
    if fit["model"] == "Quadratic":
        n_m = float(fit["n_m_mol_per_kg"])
        ka = float(fit["Ka_per_Pa"])
        kb = float(fit["Kb_per_Pa2"])
        z = math.expm1(min(spreading_pressure / n_m, 700.0))
        return (-ka + math.sqrt(ka * ka + 4.0 * kb * z)) / (2.0 * kb)
    raise ValueError(f"unsupported isotherm model {fit.get('model')!r}")


def solve_iast(total_pressure_pa: float, gas_fractions: dict[str, float],
               fits: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Solve binary IAST for supported models from equal spreading pressures."""
    components = list(gas_fractions)
    if len(components) != 2:
        raise ValueError("this audit solver intentionally supports exactly two adsorbates")
    if abs(sum(gas_fractions.values()) - 1.0) > 1.0e-10:
        raise ValueError("gas fractions must sum to one")
    if total_pressure_pa <= 0.0:
        raise ValueError("total pressure must be positive")

    def pure_pressure(component: str, spreading_pressure: float) -> float:
        return pressure_at_spreading(spreading_pressure, fits[component])

    def closure(spreading_pressure: float) -> float:
        return sum(gas_fractions[name] * total_pressure_pa /
                   max(pure_pressure(name, spreading_pressure), 1.0e-300)
                   for name in components) - 1.0

    lo = 1.0e-16
    hi = max(reduced_spreading_pressure(
        total_pressure_pa / max(gas_fractions[name], 1.0e-12), fits[name])
        for name in components)
    hi = max(hi, 1.0)
    while closure(hi) > 0.0:
        hi *= 2.0
        if hi > 1.0e6:
            raise RuntimeError("IAST spreading-pressure root could not be bracketed")
    for _ in range(180):
        mid = 0.5 * (lo + hi)
        if closure(mid) > 0.0:
            lo = mid
        else:
            hi = mid
    spreading = 0.5 * (lo + hi)
    p0 = {name: pure_pressure(name, spreading) for name in components}
    x_ads = {name: gas_fractions[name] * total_pressure_pa / p0[name]
             for name in components}
    x_sum = sum(x_ads.values())
    x_ads = {name: value / x_sum for name, value in x_ads.items()}
    pure_q = {name: isotherm_loading(p0[name], fits[name]) for name in components}
    total_loading = 1.0 / sum(x_ads[name] / pure_q[name] for name in components)
    component_loading = {name: x_ads[name] * total_loading for name in components}
    first, second = components
    selectivity = ((component_loading[first] / component_loading[second]) /
                   (gas_fractions[first] / gas_fractions[second]))
    spreading_check = {name: reduced_spreading_pressure(p0[name], fits[name])
                       for name in components}
    return {
        "total_pressure_Pa": total_pressure_pa,
        "gas_fraction": gas_fractions,
        "adsorbed_fraction": x_ads,
        "component_loading_mol_per_kg": component_loading,
        "total_loading_mol_per_kg": total_loading,
        "hypothetical_pure_pressure_Pa": p0,
        "reduced_spreading_pressure_mol_per_kg": spreading,
        "spreading_pressure_check_mol_per_kg": spreading_check,
        "selectivity_first_over_second": selectivity,
        "component_order": components,
        "method": "independent bisection of the Myers-Prausnitz equal-spreading-pressure equations",
    }


def interpolated_crossing(times: list[float], values: list[float], threshold: float) -> float | None:
    for index, value in enumerate(values):
        if value >= threshold:
            if index == 0:
                return times[0]
            t0, t1 = times[index - 1], times[index]
            y0, y1 = values[index - 1], values[index]
            if not all(math.isfinite(item) for item in (t0, t1, y0, y1)):
                return None
            if abs(y1 - y0) < 1.0e-15:
                return t1
            fraction = (threshold - y0) / (y1 - y0)
            return t0 + fraction * (t1 - t0)
    return None


def integrate_until(times: list[float], values: list[float], stop: float) -> float:
    if stop <= times[0]:
        return 0.0
    area = 0.0
    for index in range(1, len(times)):
        left, right = times[index - 1], times[index]
        if left >= stop:
            break
        right_used = min(right, stop)
        if right_used <= left:
            continue
        y0, y1 = values[index - 1], values[index]
        if right_used < right:
            fraction = (right_used - left) / (right - left)
            y1 = y0 + fraction * (y1 - y0)
        area += 0.5 * (y0 + y1) * (right_used - left)
        if right >= stop:
            break
    return area
