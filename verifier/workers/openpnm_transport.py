#!/usr/bin/env python3
"""Porous-transport engine: 1-D pore-network diffusion with an optional first-order sink.

Runs inside the OpenPNM environment.  Geometry, diffusivity, boundary
concentrations and the rate constant are all caller-supplied, and the network is
solved on a real mesh-refinement ladder so the reported value carries a
discretization interval rather than a bare point value.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import (emit, gate, guard_main, read_params, reference_gate,  # noqa: E402
                   refinement_uncertainty, widen_to)


def analytic_reaction_diffusion_inlet_flux(D, area, L, k, c_in, c_out):
    """Exact 1-D steady diffusion-reaction inlet flux (mol/s), positive into the domain."""
    if k <= 0:
        return D * area * (c_in - c_out) / L
    m = math.sqrt(k / D)
    mL = m * L
    if mL > 700:  # avoid overflow: fully reaction-controlled
        return D * area * m * c_in
    sh, ch = math.sinh(mL), math.cosh(mL)
    return D * area * m * (c_in * ch - c_out) / sh


def solve_level(op, np, n_pores, *, L, area, D, c_in, c_out, k, porosity=1.0,
                tortuosity=1.0):
    spacing = L / (n_pores - 1)
    net = op.network.Cubic(shape=[n_pores, 1, 1], spacing=[spacing, 1.0, 1.0], connectivity=6)
    phase = op.phase.Phase(network=net, name=f"cand_{n_pores}")
    # A porous solid offers the diffusing species only the void fraction of the face, and
    # makes it travel a path `tortuosity` times longer than the straight line. Both enter
    # the conductance and nothing else, which is exactly the Bruggeman-style statement
    # D_eff = D * porosity / tortuosity. At the defaults of 1 and 1 this is the open
    # channel and the conductance is unchanged.
    open_area = area * porosity
    path = spacing * tortuosity
    phase["throat.diffusive_conductance"] = np.full(net.Nt, D * open_area / path,
                                                    dtype=float)

    alg = op.algorithms.FickianDiffusion(network=net, phase=phase, name=f"fick_{n_pores}")
    left, right = net.pores("left"), net.pores("right")

    if k > 0.0:
        pore_volume = np.full(net.Np, area * spacing, dtype=float)
        pore_volume[left] *= 0.5
        pore_volume[right] *= 0.5
        phase["pore.rxn_A1"] = -k * pore_volume
        phase["pore.rxn_A2"] = np.zeros(net.Np, dtype=float)
        phase.add_model(
            propname="pore.rxn",
            model=op.models.physics.source_terms.linear,
            X="pore.concentration",
            A1="pore.rxn_A1",
            A2="pore.rxn_A2",
            regen_mode="deferred",
        )
        interior = np.array([i for i in range(net.Np) if i not in set(left) | set(right)], dtype=int)
        if interior.size:
            alg.set_source(propname="pore.rxn", pores=interior)

    alg.set_value_BC(pores=left, values=c_in)
    alg.set_value_BC(pores=right, values=c_out)
    alg.run()

    c = np.asarray(alg["pore.concentration"], dtype=float)
    conns = np.asarray(net["throat.conns"], dtype=int)
    g = np.asarray(phase["throat.diffusive_conductance"], dtype=float)
    q = g * (c[conns[:, 0]] - c[conns[:, 1]])
    net_rate = np.zeros(net.Np, dtype=float)
    np.add.at(net_rate, conns[:, 0], q)
    np.add.at(net_rate, conns[:, 1], -q)

    inlet_flux = float(net_rate[left[0]])
    outlet_flux = float(-net_rate[right[0]])
    converged = bool(getattr(alg.soln, "is_converged", True))
    interior_imbalance = 0.0
    if k <= 0.0 and net.Np > 2:
        interior_imbalance = float(np.max(np.abs(net_rate[1:-1]), initial=0.0))
    return {
        "n_pores": n_pores,
        "converged": converged,
        "concentration_min": float(c.min()),
        "concentration_max": float(c.max()),
        "inlet_flux": inlet_flux,
        "outlet_flux": outlet_flux,
        "interior_imbalance": interior_imbalance,
        "consumed": inlet_flux - outlet_flux,
    }


def body() -> None:
    p = read_params()
    import numpy as np
    import openpnm as op

    L = float(p["length_m"])
    area = float(p["area_m2"])
    D = float(p["diffusivity_m2_per_s"])
    c_in = float(p["inlet_concentration_mol_per_m3"])
    c_out = float(p["outlet_concentration_mol_per_m3"])
    k = float(p["rate_constant_per_s"])
    porosity = float(p["porosity"])
    tortuosity = float(p["tortuosity"])
    D_eff_expected = D * porosity / tortuosity
    n0 = int(round(float(p["n_pores"])))
    n0 = max(n0, 5)

    drive_total = c_in - c_out
    if abs(drive_total) <= 0.0:
        emit({
            "ok": False,
            "note": ("inlet and outlet concentrations are equal, so there is no diffusive "
                     "driving force and an effective diffusivity is not defined (0/0); "
                     "this is a well-posed degenerate input, not a physics violation"),
            "engine_version": f"openpnm {op.__version__}",
            "observable": None,
            "gates": [gate("non_zero_driving_force", "numerical", False,
                           f"c_in = c_out = {c_in:.6g} mol/m^3")],
            "diagnostics": {"degenerate_input": "zero concentration difference"},
        })
        return

    ladder, labels, deff = [], [], []
    levels = [n0, 2 * n0 - 1, 4 * n0 - 3]
    solutions = []
    for n in levels:
        sol = solve_level(op, np, n, L=L, area=area, D=D, c_in=c_in, c_out=c_out, k=k,
                          porosity=porosity, tortuosity=tortuosity)
        solutions.append(sol)
        drive = (c_in - c_out)
        d_eff = sol["inlet_flux"] * L / (area * drive) if abs(drive) > 0 else float("nan")
        deff.append(d_eff)
        ladder.append(sol["inlet_flux"])
        labels.append(f"n_pores={n}")

    final = solutions[-1]
    # The closed form is confronted on the SAME medium the network solved: the sink acts
    # on the bed volume while transport sees D_eff, so the Thiele modulus is built from
    # D_eff too. Comparing a porous network against an open-channel analytic would report
    # the porosity as a solver error.
    analytic_flux = analytic_reaction_diffusion_inlet_flux(
        D_eff_expected, area, L, k, c_in, c_out)
    thiele = L * math.sqrt(k / D_eff_expected) if k > 0 else 0.0
    plug_flow_flux = D_eff_expected * area * (c_in - c_out) / L
    enhancement = (final["inlet_flux"] / plug_flow_flux) if plug_flow_flux != 0 else float("nan")

    # This ratio is specific to the solved two-Dirichlet-boundary slab.  It is not the
    # textbook porous-catalyst effectiveness factor, whose pellet problem uses a symmetry
    # or no-flux boundary at the centre.  The old generic name let a router erase that
    # boundary-condition distinction.
    volume = area * L
    ideal_rate = k * c_in * volume
    effectiveness = (final["consumed"] / ideal_rate) if ideal_rate > 0 else float("nan")

    # Richardson extrapolation on the h, h/2, h/4 ladder: estimate the observed order and
    # the zero-spacing limit, which is a better value than the finest grid alone.
    richardson, observed_order = float("nan"), float("nan")
    d1, d2 = ladder[1] - ladder[0], ladder[2] - ladder[1]
    if d1 != 0 and d2 != 0 and (d1 / d2) > 1.0:
        observed_order = math.log(d1 / d2) / math.log(2.0)
        richardson = ladder[2] + d2 / (2.0 ** observed_order - 1.0)

    rel_analytic = abs(final["inlet_flux"] - analytic_flux) / max(abs(analytic_flux), 1e-300)
    # Compare the ZERO-SPACING limit against the closed form, not the finest grid. The
    # flux is evaluated as a one-sided difference at x = h/2, so its error is O(h); the
    # convergence gate's tolerance (1e-2) was looser than this agreement gate's (5e-3) on
    # the SAME quantity, which guaranteed a band -- ordinary Thiele moduli of 2 to 3 --
    # where the mesh was declared converged and a pure first-order discretisation error of
    # 0.6 to 1.0 % was then graded a physical contradiction of the candidate.
    rel_richardson = (abs(richardson - analytic_flux) / max(abs(analytic_flux), 1e-300)
                      if math.isfinite(richardson) else rel_analytic)

    # A mismatch against the closed form is a physics statement ONLY if the refinement
    # ladder has converged. Otherwise it is a discretization artefact and the run must
    # abstain rather than tell the caller to reject the candidate.
    mesh_converged = abs(ladder[-1] - ladder[-2]) / max(abs(ladder[-1]), 1e-300) < 1e-2
    closed_form_kind = "physical" if mesh_converged else "numerical"
    under_resolved = False
    if k > 0.0:
        penetration_depth = math.sqrt(D / k)
        pore_spacing = L / (final["n_pores"] - 1)
        under_resolved = penetration_depth < 3.0 * pore_spacing

    gates = [
        gate("solver_converged", "numerical", final["converged"],
             f"OpenPNM reports converged={final['converged']} at n_pores={final['n_pores']}"),
        gate("concentrations_non_negative", "physical", final["concentration_min"] >= -1e-9 * max(abs(c_in), 1.0),
             f"min c = {final['concentration_min']:.6g} mol/m^3"),
        gate("concentrations_within_boundary_values", "physical",
             final["concentration_max"] <= max(c_in, c_out) * (1 + 1e-6) + 1e-12,
             f"max c = {final['concentration_max']:.6g} <= max(c_in,c_out) = {max(c_in, c_out):.6g}"),
        ({"name": "interior_mass_balance", "kind": "physical", "status": "not_applicable",
          "detail": "no interior balance exists once a volumetric sink consumes material"}
         if k > 0.0 else
         gate("interior_mass_balance", "physical",
              final["interior_imbalance"] <= 1e-9 * max(abs(final["inlet_flux"]), 1e-30),
              f"max interior residual = {final['interior_imbalance']:.3e} mol/s")),
        gate("flux_matches_closed_form_solution", closed_form_kind, rel_richardson < 5e-3,
             f"network inlet flux={final['inlet_flux']:.9g} on the finest grid, "
             f"Richardson zero-spacing limit={richardson:.9g}, closed form="
             f"{analytic_flux:.9g} mol/s. The extrapolated limit differs from the closed "
             f"form by {rel_richardson:.3e}, the finest grid by {rel_analytic:.3e}; the "
             f"verdict is decided on the extrapolated limit, because a first-order "
             f"discretisation error is not a disagreement about the physics"),
        gate("consumption_non_negative", "physical", final["consumed"] >= -1e-12 * max(abs(final["inlet_flux"]), 1.0),
             f"inlet-outlet = {final['consumed']:.6g} mol/s"),
        gate("mesh_refinement_converged", "numerical", mesh_converged,
             f"inlet flux across mesh ladder: {[f'{v:.9g}' for v in ladder]}; "
             f"observed order={observed_order:.2f}, zero-spacing limit={richardson:.9g} mol/s"),
        ({"name": "effective_diffusivity_not_above_molecular", "kind": "physical",
          "status": "not_applicable",
          "detail": "with a sink the reported quantity is an apparent flux-equivalent "
                    "diffusivity, which legitimately exceeds the molecular value; the "
                    "closed-form comparison is the meaningful check instead"}
         if k > 0.0 else
         gate("effective_diffusivity_not_above_molecular", "physical",
              deff[-1] <= D * (1 + 1e-6),
              f"D_eff={deff[-1]:.6g} <= D={D:.6g} m^2/s; the porous medium reduces it to "
              f"D*porosity/tortuosity = {D_eff_expected:.6g} m^2/s")),
    ]

    # Resolution adequacy: with a fast sink the concentration decays over sqrt(D/k),
    # and a mesh coarser than that penetration depth cannot represent the profile.
    if k > 0.0:
        penetration = math.sqrt(D_eff_expected / k)
        spacing = L / (final["n_pores"] - 1)
        resolved = penetration >= 3.0 * spacing
        gates.append(gate(
            "mesh_resolves_reaction_penetration_depth", "numerical", resolved,
            (f"penetration depth sqrt(D/k)={penetration:.4g} m spans "
             f"{penetration / spacing:.1f} pore spacings")
            if resolved else
            (f"WARNING penetration depth sqrt(D/k)={penetration:.4g} m is only "
             f"{penetration / spacing:.2f} pore spacings at n_pores={final['n_pores']}; "
             f"the reaction boundary layer is under-resolved and the reported flux "
             f"is a mesh artefact even though the refinement ladder converged")))

    # Naming honesty: with a sink the sink pulls extra flux in, so flux*L/(A*dc) is an
    # apparent flux-equivalent diffusivity that legitimately exceeds the molecular value.
    # Calling that an "effective diffusivity" was silently wrong.
    obs_name = ("effective_diffusivity_m2_per_s" if k <= 0.0
                else "apparent_flux_equivalent_diffusivity_m2_per_s")
    drive_span = c_in - c_out
    deff_reference = (analytic_flux * L / (area * drive_span)) if drive_span else None
    deff_richardson = (richardson * L / (area * drive_span)) if (drive_span and math.isfinite(richardson)) else None
    unc = refinement_uncertainty(deff, labels, obs_name)
    widen_to(unc, deff_reference, deff_richardson)
    # A ladder that cannot move is not an error estimate. With no reaction term this engine
    # reduces to D_eff = D*porosity/tortuosity exactly, the FEM reproduces that identity to
    # round-off, and the "discretization_interval" it publishes is 1e-14 relative -- the
    # error bar on an identity, dressed as the error bar on a physical quantity. With a
    # reaction term the mesh genuinely matters and the same ladder reports ~1e-3. The record
    # has to say which of those two it is.
    relative = unc.get("relative_half_width")
    ladder_is_informative = bool(relative is not None and relative > 1e-9)
    gates.append({
        "name": "the_refinement_ladder_measured_something",
        "kind": "numerical",
        "status": "passed" if ladder_is_informative else "warning",
        "detail": (
            f"relative half-width {relative:.3e}. "
            + ("The mesh genuinely changes the answer here, so the interval is a "
               "discretisation error."
               if ladder_is_informative else
               "That is round-off, not a discretisation error. With no reaction term this "
               "engine IS the closed form D*porosity/tortuosity -- the solver reproduces an "
               "identity, the mesh cannot change the answer, and the published interval "
               "bounds arithmetic rather than physics. Read the value as exact and the "
               "interval as meaningless; it says nothing about how well a real porous "
               "medium is represented, which is a separate question this engine does not "
               "address at all.")),
    })
    gates.append(reference_gate("refinement_ladder_is_a_usable_error_estimate",
                                unc,
                                deff_reference,
                                "closed-form diffusion-reaction diffusivity", value=deff[-1]))

    emit({
        "ok": True,
        "engine_version": f"openpnm {op.__version__}",
        "observable": {
            "name": obs_name,
            "value": deff[-1],
            "unit": "m^2/s",
            "uncertainty": unc,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "inlet_flux", "value": final["inlet_flux"], "unit": "mol/s"},
                {"name": "outlet_flux", "value": final["outlet_flux"], "unit": "mol/s"},
                {"name": "consumption_rate", "value": final["consumed"], "unit": "mol/s"},
                {"name": "thiele_modulus", "value": thiele, "unit": "-"},
                {"name": "two_dirichlet_boundary_reaction_effectiveness_ratio",
                 "value": effectiveness, "unit": "-"},
                {"name": "inlet_flux_enhancement_over_pure_diffusion", "value": enhancement, "unit": "-"},
                {"name": "richardson_extrapolated_inlet_flux", "value": richardson, "unit": "mol/s"},
                {"name": "observed_convergence_order", "value": observed_order, "unit": "-"},
                {"name": "closed_form_inlet_flux", "value": analytic_flux, "unit": "mol/s"},
                {"name": "peclet_free_diffusion_time", "value": L * L / D, "unit": "s"},
            ],
            "mesh_ladder": solutions,
            "solver": "openpnm.algorithms.FickianDiffusion on a Cubic line network",
        },
    })


if __name__ == "__main__":
    guard_main(body)
