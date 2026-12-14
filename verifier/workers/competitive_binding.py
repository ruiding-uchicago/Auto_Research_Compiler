#!/usr/bin/env python3
"""Competitive three-ligand Langmuir occupancy with explicit free-energy corrections."""

from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from _binding_calibration import (  # noqa: E402
    CALIBRATED_BAND_EV,
    CALIBRATED_CORRECTION_EV,
    CALIBRATED_HALF_WIDTH_EV,
    CALIBRATION,
)
from _wire import emit, gate, guard_main, read_params  # noqa: E402

K_B_EV_PER_K = 8.617333262145e-5


def _occupancies(free_energies, concentrations, temperature):
    beta = 1.0 / (K_B_EV_PER_K * temperature)
    logs = [
        -free_energy * beta + math.log(concentration)
        for free_energy, concentration in zip(free_energies, concentrations)
    ]
    scale = max(0.0, *logs)
    weights = [math.exp(value - scale) for value in logs]
    empty = math.exp(-scale)
    denominator = empty + sum(weights)
    return [weight / denominator for weight in weights], empty / denominator


def body() -> None:
    p = read_params()
    labels = ("PFOA", "PFBA", "acetate")
    interactions = [
        float(p["pfoa_interaction_eV"]),
        float(p["pfba_interaction_eV"]),
        float(p["acetate_interaction_eV"]),
    ]
    interaction_halves = [
        float(p["pfoa_interaction_half_width_eV"]),
        float(p["pfba_interaction_half_width_eV"]),
        float(p["acetate_interaction_half_width_eV"]),
    ]
    concentrations = [
        float(p["pfoa_concentration_M"]),
        float(p["pfba_concentration_M"]),
        float(p["acetate_concentration_M"]),
    ]
    temperature = float(p["temperature_K"])
    common_correction = float(p["common_non_electronic_correction_eV"])
    common_half = float(p["common_correction_half_width_eV"])
    differential_half = float(p["differential_correction_half_width_eV"])

    # `interactions` are INTERACTION ENERGIES. binding_delta, which produces them, says so
    # in its own interpretation field: "not a standard binding free energy and cannot be
    # exponentiated into Kd without an explicit thermodynamic model." This file then
    # exponentiates them, with `common_non_electronic_correction_eV` standing in for the
    # entire missing model.
    #
    # That scalar used to be DECLARED, and at +0.35 eV it made this engine report
    # Ka ~ 3.9e6 M^-1 for guanidinium/acetate against a measured 0.37 (Springs & Haake,
    # JACS 99 (1977) 3135) -- seven orders of magnitude. It is now CALIBRATED, against that
    # measurement and against the alkylguanidinium substitution series experiment cannot
    # tell apart from it, and its half-width is the SPREAD of the corrections that set
    # implies rather than a number anyone chose. `workers/_binding_calibration.py` holds the
    # set, every citation, and what the set does not cover. The band it supports is
    # checked below and a correction outside it is contradicted, not warned about: 0.35 eV
    # is not a conservative choice, it is a refuted one.
    #
    # The zero guard stays. An interaction energy exponentiated with NO thermodynamic model
    # at all is not an approximation, it is a category error, and it fails closed.
    if abs(common_correction) < 1e-12:
        emit({
            "ok": False,
            "note": (
                "common_non_electronic_correction_eV is zero, which asks this engine to "
                "exponentiate a bare interaction energy into a dissociation constant. An "
                "interaction energy is not a binding free energy: it omits the "
                "translational and rotational entropy a bimolecular association costs at "
                "the 1 M standard state, worth +0.22 to +0.35 eV, plus solvent "
                "reorganisation. Supply the correction explicitly, from xtb mRRHO "
                "thermostatistics or an equivalent, or use an engine that computes a free "
                "energy directly."),
            "engine_version": "competitive Langmuir over declared free energies",
            "observable": None,
            "gates": [gate("interaction_energies_carry_a_declared_thermodynamic_model",
                           "envelope", False,
                           "common_non_electronic_correction_eV = 0; the standard-state "
                           "and association-entropy term is not optional")],
            "diagnostics": {"missing": "standard-state and association entropy"},
        })
        return
    free_energies = [value + common_correction for value in interactions]
    total_halves = [
        value + common_half + differential_half for value in interaction_halves
    ]
    occupancies, empty = _occupancies(free_energies, concentrations, temperature)

    # Worst-case target occupancy makes target binding weakest and every competitor
    # strongest. The opposite corner gives the upper bound. This interval is deliberately
    # conservative and retains correlated/common terms as if they could all move adversely.
    lower_energies = [
        free_energies[0] + total_halves[0],
        free_energies[1] - total_halves[1],
        free_energies[2] - total_halves[2],
    ]
    upper_energies = [
        free_energies[0] - total_halves[0],
        free_energies[1] + total_halves[1],
        free_energies[2] + total_halves[2],
    ]
    lower = _occupancies(lower_energies, concentrations, temperature)[0][0]
    upper = _occupancies(upper_energies, concentrations, temperature)[0][0]
    target = occupancies[0]
    uncertainty = {
        "kind": "model_discrepancy_interval",
        "low": min(lower, upper),
        "high": max(lower, upper),
        "half_width": 0.5 * abs(upper - lower),
        "relative_half_width": (
            0.5 * abs(upper - lower) / target if target > 0.0 else None
        ),
        "basis": (
            "Competitive-Langmuir corner interval. The lower corner weakens PFOA and "
            "strengthens both interferents by their full conservative energy half-widths; "
            "the upper corner does the reverse. This is a model-discrepancy envelope, not "
            "a confidence interval."
        ),
    }
    # Reported in decades as well as linearly, because a linear half-width on a [0, 1]
    # bounded exponential is close to meaningless. dln(theta)/dE is about -39/eV here, so a
    # relative half-width below 1 needs an energy half-width under 0.024 eV -- 0.55
    # kcal/mol, below chemical accuracy for any method that exists. The shipped record read
    # "0.0376 +- 0.50", which invited the reading "13x" for what is really an interval that
    # spans the whole unit interval; the same interval is 5.86 decades wide, and saying so
    # is the difference between an uncertainty a reader can act on and one they cannot.
    def _log10(value: float) -> float | None:
        return math.log10(value) if value > 0.0 else None

    log_interval = {
        "value": _log10(target),
        "low": _log10(uncertainty["low"]),
        "high": _log10(uncertainty["high"]),
    }
    log_interval["half_width_decades"] = (
        0.5 * (log_interval["high"] - log_interval["low"])
        if log_interval["low"] is not None and log_interval["high"] is not None
        else None)

    beta = 1.0 / (K_B_EV_PER_K * temperature)
    intrinsic = [math.exp(-(free_energies[0] - value) * beta) for value in free_energies[1:]]
    kd_values = [math.exp(max(-700.0, min(700.0, value * beta))) for value in free_energies]
    calibration_low, calibration_high = CALIBRATED_BAND_EV
    correction_in_band = calibration_low <= common_correction <= calibration_high
    half_width_not_understated = (
        common_half >= CALIBRATED_HALF_WIDTH_EV - 1e-12)
    finite = all(
        math.isfinite(value)
        for value in interactions + interaction_halves + concentrations
        + free_energies + occupancies + [empty, temperature]
    )
    gates = [
        gate(
            "binding_model_inputs_are_finite", "numerical", finite,
            f"free energies {dict(zip(labels, [round(v, 6) for v in free_energies]))} eV",
        ),
        gate(
            "all_concentrations_are_positive", "physical",
            all(value > 0.0 for value in concentrations),
            f"concentrations {dict(zip(labels, concentrations))} M",
        ),
        gate(
            "energy_half_widths_are_nonnegative", "physical",
            all(value >= 0.0 for value in interaction_halves)
            and common_half >= 0.0 and differential_half >= 0.0,
            f"interaction half-widths {interaction_halves}, common {common_half}, "
            f"differential {differential_half} eV",
        ),
        gate(
            "site_balance_is_closed", "physical",
            abs(sum(occupancies) + empty - 1.0) <= 1e-12,
            f"empty={empty:.9g}, occupied={sum(occupancies):.9g}",
        ),
        gate(
            "occupancy_interval_is_bounded", "numerical",
            0.0 <= uncertainty["low"] <= target <= uncertainty["high"] <= 1.0,
            f"PFOA occupancy {target:.9g} in [{uncertainty['low']:.9g}, "
            f"{uncertainty['high']:.9g}]",
        ),
        # The gate that would have caught seven orders of magnitude. It compares a caller's
        # declared correction against a MEASURED band -- not against another field of the
        # same request -- so it can fail, and it does: the value three studies shipped,
        # +0.35 eV, is 0.30 eV outside it.
        gate(
            "common_correction_lies_inside_the_measured_calibration_band", "physical",
            correction_in_band,
            f"declared common_non_electronic_correction_eV = {common_correction:.6f} eV "
            f"against the band [{calibration_low:.6f}, {calibration_high:.6f}] eV that "
            f"{len(CALIBRATION['members'])} measured host/guest pairs support "
            f"(centre {CALIBRATED_CORRECTION_EV:.6f}, measured half-width "
            f"{CALIBRATED_HALF_WIDTH_EV:.6f}); anchor "
            f"{CALIBRATION['anchor']['pair']} Ka = "
            f"{CALIBRATION['anchor']['measured_Ka_M_inverse']} M^-1, Springs & Haake, "
            f"JACS 99 (1977) 3135. "
            + ("" if correction_in_band else
               f"OUTSIDE THE BAND by "
               f"{min(abs(common_correction - calibration_low), abs(common_correction - calibration_high)):.6f} eV, "
               f"which is {abs(common_correction - CALIBRATED_CORRECTION_EV) / (K_B_EV_PER_K * temperature) / math.log(10.0):.2f} "
               f"decades of association constant. An exponential model cannot be given a "
               f"refuted exponent and still be called conservative."),
        ),
        # Declaring a half-width NARROWER than the measured spread of the calibration set
        # is the more insidious failure, because it makes the record look better rather
        # than worse. It is also checkable, so it is checked.
        gate(
            "common_correction_half_width_is_not_narrower_than_the_measured_spread",
            "physical", half_width_not_understated,
            f"declared common_correction_half_width_eV = {common_half:.6f} eV against a "
            f"measured spread of {CALIBRATED_HALF_WIDTH_EV:.6f} eV "
            f"({CALIBRATION['half_width_decomposition']['chain_host_to_host_spread_eV']:.6f} "
            f"of it this chain's own host-to-host disagreement on pairs experiment cannot "
            f"distinguish, "
            f"{CALIBRATION['half_width_decomposition']['ionic_strength_convention_eV']:.6f} "
            f"the ionic-strength convention of the 1977 measurement)"
            + ("" if half_width_not_understated else
               ". A declared uncertainty may be wider than the measured one; it may not be "
               "narrower."),
        ),
    ]
    emit({
        "ok": True,
        "engine_version": "physroute competitive Langmuir free-energy model v1",
        "observable": {
            "name": "pfoa_fractional_site_occupancy",
            "value": target,
            "unit": "-",
            "uncertainty": uncertainty,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "pfoa_occupancy_half_width", "value": uncertainty["half_width"], "unit": "-"},
                # The two corners themselves, so that a downstream engine can consume the
                # ASYMMETRIC interval this worker computed instead of rebuilding a
                # symmetric one from the half-width. chemfet_transduction used to do the
                # latter and turned [1.9e-12, 0.99999945] into [0, 0.5376]: the upper
                # corner halved, the lower corner replaced by an exact zero the model never
                # produced. An interval on a bounded exponential is asymmetric by
                # construction and cannot survive a single scalar.
                {"name": "pfoa_occupancy_interval_low", "value": uncertainty["low"], "unit": "-"},
                {"name": "pfoa_occupancy_interval_high", "value": uncertainty["high"], "unit": "-"},
                {"name": "pfoa_occupancy_half_width_decades",
                 "value": log_interval["half_width_decades"], "unit": "decade"},
                {"name": "log10_pfoa_fractional_site_occupancy",
                 "value": log_interval["value"], "unit": "log10"},
                {"name": "pfoa_conditional_binding_free_energy_eV",
                 "value": free_energies[0], "unit": "eV"},
                {"name": "pfba_fractional_site_occupancy", "value": occupancies[1], "unit": "-"},
                {"name": "acetate_fractional_site_occupancy", "value": occupancies[2], "unit": "-"},
                {"name": "unoccupied_site_fraction", "value": empty, "unit": "-"},
                {"name": "pfoa_over_pfba_intrinsic_selectivity", "value": intrinsic[0], "unit": "-"},
                {"name": "pfoa_over_acetate_intrinsic_selectivity", "value": intrinsic[1], "unit": "-"},
                {"name": "pfoa_conditional_Kd_M", "value": kd_values[0], "unit": "mol/L"},
                {"name": "pfba_conditional_Kd_M", "value": kd_values[1], "unit": "mol/L"},
                {"name": "acetate_conditional_Kd_M", "value": kd_values[2], "unit": "mol/L"},
            ],
            "free_energies_eV": dict(zip(labels, free_energies)),
            "concentrations_M": dict(zip(labels, concentrations)),
            "log10_occupancy_interval": log_interval,
            "correction_calibration": CALIBRATION,
            "interpretation": (
                "The conditional Kd values follow only after adding the common "
                "non-electronic correction. That correction is now calibrated against "
                "measured aqueous association constants (see correction_calibration) "
                "rather than declared, and its half-width is the spread of the "
                "corrections the calibration set implies. The Kd values are still model "
                "outputs and still inherit everything the calibration does not cover, "
                "listed under correction_calibration.not_covered -- in particular the set "
                "is a free bimolecular association, so a surface-tethered receptor "
                "inherits a solution standard state and this correction is an upper bound "
                "on the correction, hence a lower bound on occupancy."
            ),
        },
    })


if __name__ == "__main__":
    guard_main(body)
