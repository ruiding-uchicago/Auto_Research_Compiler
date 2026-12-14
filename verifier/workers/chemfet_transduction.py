#!/usr/bin/env python3
"""Map competitive target occupancy and Debye screening to an effective gate shift."""

from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from _wire import emit, gate, guard_main, read_params  # noqa: E402

E_CHARGE = 1.602176634e-19


def body() -> None:
    p = read_params()
    occupancy = float(p["pfoa_fractional_site_occupancy"])
    occupancy_half = float(p["occupancy_half_width"])
    supplied_low = float(p["occupancy_interval_low"])
    supplied_high = float(p["occupancy_interval_high"])
    debye_nm = float(p["debye_length_nm"])
    density_nm2 = float(p["receptor_density_per_nm2"])
    charge_e = float(p["effective_bound_charge_e"])
    distance_nm = float(p["charge_centroid_distance_nm"])
    capacitance = float(p["interfacial_capacitance_F_per_m2"])
    transduction_half = float(p["declared_transduction_relative_half_width"])

    screening = math.exp(-distance_nm / debye_nm)
    site_density_m2 = density_nm2 * 1.0e18
    surface_charge = occupancy * charge_e * E_CHARGE * site_density_m2
    screened_charge = surface_charge * screening
    value = -screened_charge / capacitance

    # The occupancy interval upstream is a corner interval on a [0, 1] bounded exponential
    # and is therefore ASYMMETRIC by construction. Reconstructing it as
    # occupancy +- half_width destroyed that: the shipped record's
    # [1.9e-12, 0.99999945] became [0, 0.5376], halving the upper corner and replacing the
    # lower one with an exact zero the model never produced. So the endpoints are now taken
    # directly when the caller supplies them, and the symmetric reconstruction survives
    # only as the fallback for a caller that has nothing better -- where it is recorded as
    # a fallback rather than passed off as the interval.
    interval_supplied = supplied_high > supplied_low or supplied_high > 0.0
    if interval_supplied:
        occupancy_low = max(0.0, min(supplied_low, supplied_high))
        occupancy_high = min(1.0, max(supplied_low, supplied_high))
        interval_source = "asymmetric_interval_supplied_by_the_upstream_engine"
    else:
        occupancy_low = max(0.0, occupancy - occupancy_half)
        occupancy_high = min(1.0, occupancy + occupancy_half)
        interval_source = (
            "symmetric_fallback_reconstructed_from_a_half_width; the upstream asymmetry, "
            "if any, is not recoverable from one scalar and is NOT represented here")
    shifts = [
        -occupancy_low * charge_e * E_CHARGE * site_density_m2 * screening / capacitance,
        -occupancy_high * charge_e * E_CHARGE * site_density_m2 * screening / capacitance,
    ]
    physical_low, physical_high = min(shifts), max(shifts)
    model_margin = abs(value) * transduction_half
    low = physical_low - model_margin
    high = physical_high + model_margin
    uncertainty = {
        "kind": "model_discrepancy_interval",
        "low": low,
        "high": high,
        "half_width": 0.5 * (high - low),
        "relative_half_width": 0.5 * (high - low) / max(abs(value), 1e-300),
        "occupancy_interval_used": [occupancy_low, occupancy_high],
        "occupancy_interval_source": interval_source,
        "basis": (
            "The competitive-binding occupancy interval is propagated through the "
            "Debye-screened capacitor model and widened by the declared relative "
            "transduction discrepancy. It excludes interface traps and nonlinear "
            "double-layer physics and is not a confidence interval. "
            + interval_source
        ),
    }
    gates = [
        gate(
            "occupancy_and_interval_are_physical", "physical",
            0.0 <= occupancy <= 1.0 and occupancy_half >= 0.0,
            f"occupancy={occupancy:.9g}, supplied half-width={occupancy_half:.9g}",
        ),
        # A gate that can fail, and whose failure means the interval this engine is
        # propagating is not the interval the upstream engine computed. It compares two
        # SEPARATELY supplied handoffs against each other rather than one field of a
        # request against another field of the same request.
        gate(
            "supplied_occupancy_interval_brackets_the_nominal_occupancy", "physical",
            (not interval_supplied)
            or (occupancy_low <= occupancy <= occupancy_high),
            f"nominal occupancy {occupancy:.9g} against the supplied interval "
            f"[{occupancy_low:.9g}, {occupancy_high:.9g}] "
            f"({interval_source}). "
            + ("" if (not interval_supplied)
               or (occupancy_low <= occupancy <= occupancy_high) else
               "The nominal value lies outside its own interval, so the two handoffs do "
               "not describe the same distribution and neither can be propagated."),
        ),
        gate(
            "debye_length_and_capacitance_are_positive", "physical",
            debye_nm > 0.0 and capacitance > 0.0,
            f"Debye length={debye_nm:.6g} nm, capacitance={capacitance:.6g} F/m^2",
        ),
        gate(
            "screening_factor_is_bounded", "physical",
            0.0 < screening <= 1.0,
            f"exp(-{distance_nm:.6g}/{debye_nm:.6g})={screening:.9g}",
        ),
        gate(
            "effective_gate_shift_is_finite", "numerical",
            math.isfinite(value) and math.isfinite(low) and math.isfinite(high),
            f"effective gate shift {value:+.9g} V in [{low:+.9g}, {high:+.9g}] V",
        ),
    ]
    emit({
        "ok": True,
        "engine_version": "physroute Debye-screened ChemFET capacitor model v1",
        "observable": {
            "name": "effective_gate_voltage_shift_V",
            "value": value,
            "unit": "V",
            "uncertainty": uncertainty,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "effective_gate_shift_half_width_V", "value": uncertainty["half_width"], "unit": "V"},
                {"name": "debye_screening_factor", "value": screening, "unit": "-"},
                {"name": "bound_surface_charge_C_per_m2", "value": surface_charge, "unit": "C/m^2"},
                {"name": "screened_surface_charge_C_per_m2", "value": screened_charge, "unit": "C/m^2"},
            ],
            "sign_convention": (
                "effective gate shift = -screened bound-layer charge / interfacial "
                "capacitance; a negatively charged PFOA layer therefore gives a positive "
                "effective gate shift under this electrostatic convention"
            ),
            "model": "linear capacitor with exp(-distance/Debye length) screening",
            "occupancy_interval": {
                "low": occupancy_low,
                "high": occupancy_high,
                "source": interval_source,
                "supplied_low": supplied_low,
                "supplied_high": supplied_high,
                "symmetric_reconstruction_would_have_given": [
                    max(0.0, occupancy - occupancy_half),
                    min(1.0, occupancy + occupancy_half),
                ],
            },
        },
    })


if __name__ == "__main__":
    guard_main(body)
