#!/usr/bin/env python3
"""Electromagnetics engine: real FDTD transmission through a dielectric slab.

Runs inside the lane's own conda environment (.conda-meep).  This is a genuine
time-domain Maxwell solve, normalised against an empty-cell reference run, and the
answer is confronted with the exact Airy transmission of a single lossless slab.

Unlike the RCWA engine, which is restricted to periodic gratings, this integrates
Maxwell's equations directly, so it is the honest starting point for any structure
whose response is not analytic.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import (emit, gate, guard_main, not_established,  # noqa: E402
                   read_params, reference_gate,
                   refinement_uncertainty, widen_to)


def airy_transmission(n, k, d_um, wavelength_um):
    """Exact intensity transmission of a single slab in vacuum, normal incidence."""
    n_c = complex(n, k)
    r = (1.0 - n_c) / (1.0 + n_c)
    t01 = 2.0 / (1.0 + n_c)
    t10 = 2.0 * n_c / (1.0 + n_c)
    beta = 2.0 * math.pi * d_um / wavelength_um * n_c
    e = complex(math.cos(beta.real), math.sin(beta.real)) * math.exp(-beta.imag)
    num = t01 * t10 * e
    den = 1.0 + r * (-r) * e * e
    # standard Airy form: t = t01 t10 e^{i beta} / (1 - r^2 e^{2 i beta})
    den = 1.0 - (r ** 2) * (e ** 2)
    t = num / den if abs(den) > 0 else complex(0.0, 0.0)
    return float(abs(t) ** 2)


def engine_version() -> str:
    try:
        import meep as _mp
        return f"meep {_mp.__version__}"
    except Exception:                                    # noqa: BLE001
        return "meep (version unavailable)"


def body() -> None:
    p = read_params()
    import meep as mp
    import numpy as np

    n = float(p["slab_refractive_index"])
    k = float(p["slab_extinction_coefficient"])
    d = float(p["slab_thickness_um"])
    lam = float(p["wavelength_um"])
    base_res = int(round(p["resolution_pixels_per_um"]))

    fcen = 1.0 / lam
    df = 0.4 * fcen

    # A Drude-conductivity slab needs a positive real permittivity: eps_r = n^2 - k^2.
    # Metals (k > n) are a different material model and this engine does not implement it.
    if k >= 0.9 * n:
        emit({
            "ok": True,
            "engine_version": engine_version(),
            "observable": {"name": "transmission", "value": None, "unit": "-",
                           "uncertainty": not_established(
                               "the solver was not invoked, so there is nothing to bound")},
            "gates": [{
                "name": "real_permittivity_is_positive", "kind": "envelope",
                "status": "failed",
                "detail": (f"n = {n:g} and k = {k:g} give eps_r = n^2 - k^2 = "
                           f"{n * n - k * k:g}. The margin is 10 % of n^2: as k rises "
                           f"toward n the real permittivity goes to zero and the Drude "
                           f"conductivity 2 pi f 2 n k / eps_r diverges, and Meep returns "
                           f"NaN fields rather than an answer -- k = 3.4999 against "
                           f"n = 3.5 does exactly that. This engine builds "
                           f"the slab as a dielectric with a Drude conductivity, a form "
                           f"that requires eps_r > 0. A material with k >= n is metallic "
                           f"and needs a dispersive model this engine does not carry."),
            }],
            "diagnostics": {"solver_invoked": False, "solver": "meep (not invoked)"},
        })
        return

    def run(resolution, with_slab):
        dpml = 2.0 * lam
        pad = 2.0 * lam
        sz = 2 * dpml + 2 * pad + d
        cell = mp.Vector3(0, 0, sz)
        geometry = []
        if with_slab:
            # eps(omega) = eps_r (1 + i sigma_D / omega) must equal (n + i k)^2, so
            # eps_r = n^2 - k^2 and sigma_D = omega * 2 n k / (n^2 - k^2).
            #
            # The previous form passed `index=n`, which sets eps_r = n^2, giving
            # n^2 + 2ink instead of (n+ik)^2 -- a genuinely different complex index. For
            # n=1, k=5 the simulated material was 2.3505 + 2.1272i rather than 1 + 5i, and
            # the transmission came out 7.6e7 times the truth while every physical gate
            # passed. The FDTD was converging correctly on the wrong material.
            eps_r = n * n - k * k
            geometry = [mp.Block(size=mp.Vector3(mp.inf, mp.inf, d),
                                 center=mp.Vector3(),
                                 material=mp.Medium(
                                     epsilon=eps_r,
                                     D_conductivity=(2 * math.pi * fcen * 2 * n * k
                                                     / eps_r)))]
        src_z = -0.5 * sz + dpml + 0.5 * pad
        mon_z = 0.5 * sz - dpml - 0.25 * pad
        sim = mp.Simulation(
            cell_size=cell,
            boundary_layers=[mp.PML(dpml, direction=mp.Z)],
            geometry=geometry,
            sources=[mp.Source(mp.GaussianSource(fcen, fwidth=df),
                               component=mp.Ex, center=mp.Vector3(0, 0, src_z))],
            resolution=resolution,
            dimensions=1,
        )
        flux = sim.add_flux(fcen, 0.0, 1, mp.FluxRegion(center=mp.Vector3(0, 0, mon_z)))
        # `stop_when_fields_decayed` compares the field over the last dT window against
        # the largest window it has ever seen. For a thick slab the pulse has not arrived
        # within the first window, so both are zero, `0 <= 0 * 1e-7` is true, the run
        # halts, and the empty-cell reference flux is exactly 0 -- which made the
        # transmission NaN and the lane report `contradicted`, i.e. "the physics is
        # refuted", for a request inside the declared envelope where the solver had
        # produced nothing at all.
        #
        # The fix has to be a single run. Flying the pulse first and arming the decay test
        # afterwards builds a FRESH closure whose reference maximum is the residual
        # ringing rather than the pulse peak, so it then waits for that residual to decay
        # by another factor of 1e-7 -- correct, but an order of magnitude slower. Instead
        # the decay monitor is fed from t = 0, so it sees the peak, and its verdict is
        # simply ignored until the pulse has had time to cross the cell.
        travel = (mon_z - src_z) + 2.0 * lam          # c = 1 in Meep units
        # The decay window must outlast one cavity round trip. With a fixed 25-unit
        # window and a slab whose round trip 2nd/c exceeds it, an entire window falls
        # between two arrivals of the ringing pulse, the run stops, and the DFT returns a
        # TRUNCATED Airy geometric series -- for n=2, d=15 the old code returned 0.9754595
        # against the series cut after one round trip, 0.9754611, agreeing to 1.6e-6 while
        # the true answer was 1.0.
        window = max(25.0, 3.0 * round_trip)
        decayed = mp.stop_when_fields_decayed(
            window, mp.Ex, mp.Vector3(0, 0, mon_z), 1e-7)
        seen = {"peak": 0.0}

        def stop(state):
            # Track the peak ourselves. The decay monitor's own reference maximum is
            # private, and a time-only guard is not enough: for a thick slab the guard
            # expires exactly as the pulse arrives, the window that straddles the arrival
            # can still be ~0, and `0 <= 0 * 1e-7` halts the run with a zero flux again.
            # Refusing to stop until something has actually reached the monitor is the
            # condition that cannot be defeated by timing.
            seen["peak"] = max(seen["peak"], abs(
                state.get_field_point(mp.Ex, mp.Vector3(0, 0, mon_z))) ** 2)
            verdict = decayed(state)                  # always: it must observe the peak
            try:
                source_end = state.fields.last_source_time()
            except Exception:                          # noqa: BLE001
                source_end = 0.0
            if seen["peak"] <= 0.0 or state.round_time() < source_end + travel:
                return False
            return verdict

        sim.run(until_after_sources=stop)
        value = float(mp.get_fluxes(flux)[0])
        sim.reset_meep()
        return value

    # Envelope, checked BEFORE the ladder runs. The previous placement spent forty
    # seconds on six FDTD simulations, discarded them, and then published
    # "solver_invoked": false with a null ladder -- a record that was simply untrue.
    #
    # The variable is the cavity round trip, not a phase estimate. An independent reviewer
    # proved the mechanism: with a decay window shorter than 2nd/c, a whole window falls
    # between two arrivals of the ringing pulse, the run halts, and the DFT returns a
    # TRUNCATED Airy geometric series. For n=2, d=15 the measured 0.9754595 equals the
    # series cut after one round trip, 0.9754611, to 1.6e-6. The window now scales with
    # the round trip, and past this line the run would be too long to be useful.
    round_trip = 2.0 * n * d
    optical_wavelengths = n * d / lam
    if round_trip > 300.0:
        emit({
            "ok": True,
            "engine_version": engine_version(),
            "observable": {"name": "transmission", "value": None, "unit": "-",
                           "uncertainty": not_established(
                               "the solver was not invoked, so there is nothing to bound")},
            "gates": [{
                "name": "cavity_ring_down_fits_in_a_tractable_run",
                "kind": "envelope", "status": "failed",
                "detail": (f"the slab is {optical_wavelengths:.4g} optical wavelengths "
                           f"thick, so one Fabry-Perot round trip is {round_trip:.4g} Meep "
                           f"time units and the decay window this engine needs scales with "
                           f"it. The transmission is correct only once the ringing has been "
                           f"integrated over many round trips; beyond this line the run is "
                           f"no longer tractable, and the engine declines rather than "
                           f"return a truncated geometric series -- which is what it used "
                           f"to do, reporting 0.478 where the exact answer is 1.0."),
            }],
            "diagnostics": {"solver_invoked": False, "round_trip_time": round_trip,
                            "optical_wavelengths": optical_wavelengths,
                            "solver": "meep FDTD (not invoked)"},
        })
        return
    ladder, labels, meta = [], [], []
    for mult, tag in ((1.0, "base"), (1.5, "1.5x"), (2.0, "2x")):
        res = max(int(round(base_res * mult)), 8)
        empty = run(res, False)
        slab = run(res, True)
        T = slab / empty if empty > 0 else float("nan")
        ladder.append(T)
        labels.append(f"resolution {res} px/um")
        meta.append({"resolution": res, "empty_flux": empty, "slab_flux": slab,
                     "transmission": T})

    if not all(m["empty_flux"] > 0 for m in meta) or not all(
            math.isfinite(v) for v in ladder):
        emit({
            "ok": False,
            "engine_version": engine_version(),
            "observable": {"name": "transmission", "value": None, "unit": "-",
                           "uncertainty": not_established(
                               "the normalisation run carried no energy, so no "
                               "transmission could be formed")},
            "gates": [{
                "name": "normalisation_run_carried_energy", "kind": "numerical",
                "status": "failed",
                "detail": ("empty-cell reference flux per level: "
                           + str([m["empty_flux"] for m in meta])
                           + ". A zero reference means the pulse never reached the "
                             "monitor, so the solver produced nothing; this is an engine "
                             "failure, not a statement about the physics."),
            }],
            "diagnostics": {"solver_invoked": True, "resolution_ladder": meta,
                            "solver": "meep FDTD"},
        })
        return

    T = ladder[-1]
    reference = airy_transmission(n, k, d, lam)
    unc = refinement_uncertainty(ladder, labels, "transmission", value=T)
    widen_to(unc, reference)

    # optical thickness per wavelength: below a few pixels per wavelength inside the
    # slab, FDTD numerical dispersion dominates and no ladder can see it.
    px_per_wavelength_in_slab = meta[-1]["resolution"] * lam / max(n, 1e-9)
    # The coarsest rung is the one that limits the ladder.
    px_per_wavelength_in_slab_coarsest = meta[0]['resolution'] * lam / max(n, 1e-12)

    gates = [
        gate("normalisation_run_carried_energy", "numerical",
             all(m["empty_flux"] > 0 for m in meta),
             "empty-cell reference flux per level: "
             + str([float(f"{m['empty_flux']:.6g}") for m in meta])),
        gate("transmission_in_unit_interval", "physical",
             -1e-6 <= T <= 1.0 + 1e-6,
             f"transmission {T:.6f}; a passive lossless-or-lossy slab cannot transmit "
             f"more than the incident power"),
        # `(k <= 0) or ...` made this pass with a detail sentence asserting the opposite
        # of the numbers printed beside it. If the comparison does not apply, say so.
        ({"name": "lossy_slab_transmits_less_than_lossless", "kind": "physical",
          "status": ("passed" if T <= airy_transmission(n, 0.0, d, lam) + 1e-6
                     else "failed"),
          "detail": (f"with k={k:g} the transmission {T:.6f} must not exceed the "
                     f"lossless value {airy_transmission(n, 0.0, d, lam):.6f}")}
         if k > 0 else
         {"name": "lossy_slab_transmits_less_than_lossless", "kind": "physical",
          "status": "not_applicable",
          "detail": (f"k = {k:g}, so the slab is lossless and there is nothing to "
                     f"compare it against; the transmission is {T:.6f}")}),
        # The Airy comparison measures FDTD numerical dispersion, which is discretisation,
        # not physics. At the hard-minimum resolution the answer is already 8.8 % high
        # while the model is exactly right, and `contradicted` would tell a router to
        # discard a correct candidate over a coarse grid. The absolute floor of 0.02 also
        # made the tolerance meaningless for small transmissions: a value of 1e-6 was
        # held to +-0.02, so an answer 4.65x the truth passed.
        gate("agrees_with_exact_airy_transmission", "numerical",
             abs(T - reference) <= 0.05 * max(reference, 1e-12),
             f"FDTD {T:.6f} vs exact Airy {reference:.6g} (relative difference "
             f"{abs(T - reference) / max(reference, 1e-300):.3g}). The tolerance is "
             f"purely relative: an absolute floor would have made this vacuous wherever "
             f"the transmission is small, which is exactly where an absorber lives"),
        gate("resolution_refinement_converged", "numerical",
             (max(ladder) - min(ladder)) <= 0.02 * abs(ladder[-1]),
             f"transmission across the resolution ladder: {[f'{v:.6f}' for v in ladder]} "
             f"at {[m['resolution'] for m in meta]} px/um. The spread is taken over all "
             f"three rungs, not the last two: a non-monotone ladder can have its last two "
             f"points agree while wobbling by fifteen percent overall"),
        gate("grid_resolves_the_wavelength_inside_the_slab", "numerical",
             px_per_wavelength_in_slab_coarsest >= 20.0,
             f"{px_per_wavelength_in_slab_coarsest:.2f} pixels per wavelength inside the "
             f"slab at the COARSEST rung ({meta[0]['resolution']} px/um), which is the "
             f"rung that limits the ladder. The threshold is 20: at 8 px/wavelength the "
             f"FDTD answer is already about 9 % off through numerical dispersion alone, "
             f"so a threshold of 8 was calibrated exactly where the error appears"),
        reference_gate("refinement_ladder_is_a_usable_error_estimate",
                       unc,
                       reference,
                       "exact Airy slab transmission", value=T),
    ]

    emit({
        "ok": True,
        "engine_version": engine_version(),
        "observable": {
            "name": "transmission",
            "value": T,
            "unit": "-",
            "uncertainty": unc,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "exact_airy_transmission", "value": reference, "unit": "-"},
                {"name": "lossless_airy_transmission",
                 "value": airy_transmission(n, 0.0, d, lam), "unit": "-"},
                {"name": "optical_thickness_in_wavelengths",
                 "value": n * d / lam, "unit": "-"},
                {"name": "pixels_per_wavelength_in_slab",
                 "value": px_per_wavelength_in_slab, "unit": "-"},
                # Not the absorbed fraction: with k = 0 this is the reflectance, and
                # publishing 0.466 as "absorbed" for a lossless slab fed a wrong number
                # into the Tier -1 screen and into any downstream consumer.
                {"name": "one_minus_transmission", "value": 1.0 - T, "unit": "-"},
            ],
            "resolution_ladder": meta,
            "solver": "meep finite-difference time domain, 1-D, PML terminated, "
                      "normalised against an empty-cell run",
        },
    })


if __name__ == "__main__":
    guard_main(body)
