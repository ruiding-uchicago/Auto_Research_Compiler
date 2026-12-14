"""Deterministic scenario propagation for descriptor and BEP discrepancies."""

from __future__ import annotations

from collections import Counter
import math
from typing import Mapping

import numpy as np

from bep import bootstrap_relations, literature_adsorption_energies
from config import CANDIDATES, OPERATING_CONDITIONS, UNCERTAINTY
from microkinetic import Energetics, evaluate


def _surface_rows(screen: Mapping) -> dict[str, Mapping]:
    return {row["candidate"]["symbol"]: row for row in screen["candidates"]}


def descriptor_envelope(surface_row: Mapping, metal: str) -> dict:
    literature = literature_adsorption_energies(metal)
    output = {}
    for species in ("CO", "O"):
        uma = surface_row["adsorbates"][species]
        interval = uma["scenario_interval_eV"]
        low = min(float(interval["low"]), literature[species])
        high = max(float(interval["high"]), literature[species])
        output[species] = {
            "low_eV": low,
            "high_eV": high,
            "literature_periodic_DFT_eV": literature[species],
            "UMA_selected_eV": float(uma["selected_descriptor_eV"]),
            "basis": (
                "union of the UMA finite-size/site sensitivity interval and the "
                "CatMAP periodic-DFT point; a scenario envelope, not a confidence interval"
            ),
        }
    return output


def propagate(
    screen: Mapping,
    thermo: Mapping,
) -> dict:
    rng = np.random.default_rng(int(UNCERTAINTY["seed"]))
    sample_count = int(UNCERTAINTY["samples"])
    bep_samples = bootstrap_relations(rng, sample_count)
    surface = _surface_rows(screen)
    pressure_ratio = (
        float(OPERATING_CONDITIONS["pressure_Pa"])
        / float(thermo["reference_pressure_Pa"])
    )
    activities = {
        name: float(value) * pressure_ratio
        for name, value in OPERATING_CONDITIONS["mole_fractions"].items()
    }
    envelopes = {
        candidate["symbol"]: descriptor_envelope(surface[candidate["symbol"]], candidate["symbol"])
        for candidate in CANDIDATES
    }
    values: dict[str, list[float]] = {candidate["symbol"]: [] for candidate in CANDIDATES}
    failures: Counter[str] = Counter()
    rank_first: Counter[str] = Counter()
    for index in range(sample_count):
        sample_values = {}
        for candidate in CANDIDATES:
            metal = candidate["symbol"]
            envelope = envelopes[metal]
            e_co = rng.uniform(envelope["CO"]["low_eV"], envelope["CO"]["high_eV"])
            e_o = rng.uniform(envelope["O"]["low_eV"], envelope["O"]["high_eV"])
            lattice = float(surface[metal]["adsorbates"]["CO"]["lattice_constant_angstrom"])
            relations = bep_samples[index]
            energetics = Energetics(
                metal=metal,
                adsorption_CO_eV=float(e_co),
                adsorption_O_eV=float(e_o),
                lattice_constant_angstrom=lattice,
                bep_O_CO_slope=relations["O_CO"][0],
                bep_O_CO_intercept_eV=relations["O_CO"][1],
                bep_O_O_slope=relations["O_O"][0],
                bep_O_O_intercept_eV=relations["O_O"][1],
                descriptor_source="UMA/literature-DFT union scenario",
            )
            try:
                result = evaluate(
                    energetics,
                    activities,
                    float(OPERATING_CONDITIONS["temperature_K"]),
                    thermo,
                )
                tof = max(float(result["net_CO2_TOF_per_site_per_s"]), 1.0e-300)
            except (RuntimeError, ValueError, FloatingPointError):
                failures[metal] += 1
                tof = 1.0e-300
            values[metal].append(tof)
            sample_values[metal] = tof
        rank_first[max(sample_values, key=sample_values.get)] += 1
    summaries = {}
    for candidate in CANDIDATES:
        metal = candidate["symbol"]
        array = np.asarray(values[metal], dtype=float)
        log_array = np.log10(np.maximum(array, 1.0e-300))
        summaries[metal] = {
            "descriptor_envelope": envelopes[metal],
            "TOF_per_site_per_s_quantiles": {
                str(percentile): float(np.quantile(array, percentile))
                for percentile in (0.05, 0.50, 0.95)
            },
            "log10_TOF_quantiles": {
                str(percentile): float(np.quantile(log_array, percentile))
                for percentile in (0.05, 0.50, 0.95)
            },
            "solver_failures": int(failures[metal]),
            "front_runner_fraction": rank_first[metal] / sample_count,
        }
    leading_metal, leading_count = rank_first.most_common(1)[0]
    return {
        "schema": "catalysis_v2.scenario_propagation.v1",
        "sample_count": sample_count,
        "seed": int(UNCERTAINTY["seed"]),
        "sampling": {
            "descriptors": "independent uniform draws over explicit method-union envelopes",
            "BEP": "paired nonparametric bootstrap over source-metal DFT rows",
            "excluded": [
                "adsorbate vibrational and lateral-interaction model form",
                "surface reconstruction and oxidation state",
                "active-area and deactivation uncertainty",
                "reactor heat release and internal pore diffusion",
            ],
        },
        "candidates": summaries,
        "front_runner_counts": dict(rank_first),
        "scenario_front_runner": leading_metal,
        "scenario_front_runner_fraction": leading_count / sample_count,
        "robust_ranking_gate": (
            leading_count / sample_count
            >= float(UNCERTAINTY["ranking_stability_threshold"])
        ),
        "interpretation": (
            "Quantiles and rank fractions describe this declared scenario ensemble only; "
            "they are not calibrated probabilities or confidence intervals."
        ),
    }

