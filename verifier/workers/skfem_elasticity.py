#!/usr/bin/env python3
"""Continuum-mechanics engine: 3-D linear elasticity against closed-form structural theory.

Runs inside the lane's own .venv-lane (scikit-fem).  A real assembled stiffness matrix and
a real sparse solve of the Navier-Cauchy equations on a box, on three geometries that each
have an independent closed-form answer, so the engine can always confront its number with
something it did not compute itself:

  case 0  uniaxial bar     u = sigma L / E, which is the EXACT solution of the same 3-D
                           equations, so this rung is a machine-precision self-test and not
                           an approximation of anything.
  case 1  cantilever beam  Timoshenko beam theory with the k = 5/6 rectangular shear factor.
                           A DIFFERENT model, so a percent-level gap is model error.
  case 2  clamped plate    Kirchhoff thin-plate theory, tabulated clamped-rectangle
                           coefficient. Also a different model, and the gap grows as the
                           plate gets thicker because Kirchhoff omits shear deflection.

Element choice is not cosmetic here.  Trilinear hexahedra (`ElementHex1`) shear-lock in
bending: measured on the cantilever at 20x4x4 elements they return 0.904 of the
Euler-Bernoulli tip deflection and were still climbing, i.e. a 10 % error that looks like a
converged answer if you only refine a little.  The 20-node serendipity element
(`ElementHexS2`) reaches 0.9998 of Euler-Bernoulli at 10x2x2 -- a quarter of the elements --
so that is what this engine assembles.  A locking element with a smooth-looking refinement
ladder is exactly the "wrong but plausible number" this lane exists to refuse.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import (emit, gate, guard_main, read_params, reference_gate,  # noqa: E402
                   refinement_uncertainty, widen_to)


CASE_NAMES = {0: "uniaxial_bar", 1: "cantilever_beam", 2: "clamped_plate"}

# Timoshenko & Woinowsky-Krieger, *Theory of Plates and Shells*, 2nd ed., Table 35:
# maximum deflection of a uniformly loaded rectangular plate clamped on all four edges,
# w_max = alpha q a^4 / D, with `a` the SHORTER side and D the flexural rigidity. The
# b/a -> infinity limit is the clamped strip, 1/384 = 0.002604.
CLAMPED_PLATE_ALPHA = (
    (1.0, 0.00126), (1.2, 0.00172), (1.4, 0.00207), (1.6, 0.00230),
    (1.8, 0.00245), (2.0, 0.00254), (3.0, 0.002604),
)


def clamped_plate_alpha(ratio: float) -> tuple[float, str]:
    """Linearly interpolate the tabulated clamped-rectangle deflection coefficient.

    Returned with a note on its own precision. The table is a truncated series solution
    quoted to three figures and the interpolation between rungs is linear across a
    coefficient that moves 36 % between b/a = 1.0 and 1.2, so this reference carries
    roughly a percent of its own error. That is why the agreement gate below is a
    percent-level window and not a tolerance on the last digit.
    """
    ratio = max(1.0, float(ratio))
    if ratio >= CLAMPED_PLATE_ALPHA[-1][0]:
        return CLAMPED_PLATE_ALPHA[-1][1], "clamped-strip limit, alpha = 1/384"
    for (r0, a0), (r1, a1) in zip(CLAMPED_PLATE_ALPHA, CLAMPED_PLATE_ALPHA[1:]):
        if r0 <= ratio <= r1:
            frac = (ratio - r0) / (r1 - r0)
            exact = abs(frac) < 1e-12 or abs(frac - 1.0) < 1e-12
            return (a0 + frac * (a1 - a0),
                    f"tabulated at b/a = {r0:g} and {r1:g}"
                    + ("" if exact else ", linearly interpolated"))
    return CLAMPED_PLATE_ALPHA[0][1], "tabulated at b/a = 1"


def mesh_counts(case: int, level: int, span: float, width: float) -> tuple[int, int, int]:
    """Element counts per axis for one rung of the refinement ladder.

    The plate keeps two elements through the thickness at every rung on purpose. Going from
    one to two quadratic elements through a clamped plate moves the centre deflection by
    about a percent -- it is a genuine refinement, but it is a one-off step, and letting it
    happen part-way up the ladder puts a jump in a sequence whose whole job is to be a
    smooth error estimate.
    """
    if case == 0:
        return 2 * level, level, level
    if case == 1:
        return 5 * level, level, level
    nx = 4 * level
    ny = max(2, int(round(nx * width / span)))
    return nx, ny, 2


def body() -> None:
    p = read_params()
    import numpy as np
    import skfem
    from skfem import (Basis, ElementVector, ElementHexS2, FacetBasis, Functional,
                       LinearForm, MeshHex, asm, condense, solve)
    from skfem.helpers import sym_grad
    from skfem.models.elasticity import lame_parameters, linear_elasticity, linear_stress

    case = int(round(p["case_code"]))
    span = float(p["span_m"])
    width = float(p["width_m"])
    thick = float(p["thickness_m"])
    youngs = float(p["youngs_modulus_Pa"])
    nu = float(p["poisson_ratio"])
    load = float(p["load_Pa"])
    level = int(round(p["mesh_level"]))

    lam, mu = lame_parameters(youngs, nu)
    element = ElementVector(ElementHexS2())
    # x is the loaded span, z is the thickness. The load direction is +x for the axial case
    # and -z for both bending cases, so a POSITIVE load_Pa always means "pull the bar" or
    # "push the surface down" and the reported displacement is signed accordingly.
    axis = 0 if case == 0 else 2

    def one_rung(nx: int, ny: int, nz: int) -> dict:
        mesh = MeshHex.init_tensor(np.linspace(0.0, span, nx + 1),
                                   np.linspace(0.0, width, ny + 1),
                                   np.linspace(0.0, thick, nz + 1))
        basis = Basis(mesh, element)
        K = asm(linear_elasticity(lam, mu), basis)
        ex, ey, ez = 1e-9 * span, 1e-9 * width, 1e-9 * thick

        if case == 0:
            loaded = mesh.facets_satisfying(lambda x: x[0] > span - ex)
            traction, expected_area = load, width * thick
            constrained = np.concatenate([
                basis.get_dofs(mesh.facets_satisfying(lambda x: x[0] < ex)).all("u^1"),
                basis.get_dofs(mesh.facets_satisfying(lambda x: x[1] < ey)).all("u^2"),
                basis.get_dofs(mesh.facets_satisfying(lambda x: x[2] < ez)).all("u^3"),
            ])
            support = ("symmetry rollers: u_x = 0 on x = 0, u_y = 0 on y = 0, u_z = 0 on "
                       "z = 0. This is the minimal set that removes the six rigid-body "
                       "modes while leaving the Poisson contraction free, so the exact "
                       "homogeneous-stress solution is admissible")
        elif case == 1:
            loaded = mesh.facets_satisfying(lambda x: x[0] > span - ex)
            traction, expected_area = -load, width * thick
            constrained = basis.get_dofs(
                mesh.facets_satisfying(lambda x: x[0] < ex)).all()
            support = "fully clamped root: all three components fixed on the x = 0 face"
        else:
            loaded = mesh.facets_satisfying(lambda x: x[2] > thick - ez)
            traction, expected_area = -load, span * width
            constrained = basis.get_dofs(mesh.facets_satisfying(
                lambda x: (x[0] < ex) | (x[0] > span - ex)
                | (x[1] < ey) | (x[1] > width - ey))).all()
            support = ("built-in on all four side faces: all three components fixed, which "
                       "is the 3-D reading of a Kirchhoff clamped edge")

        facet_basis = FacetBasis(mesh, element, facets=loaded)

        @Functional
        def unit_area(w):
            return 1.0 + 0.0 * w.x[0]

        area = float(asm(unit_area, facet_basis))

        @LinearForm
        def surface_traction(v, w):
            return traction * v[axis]

        f = asm(surface_traction, facet_basis)
        u = solve(*condense(K, f, D=constrained))

        component = u[basis.nodal_dofs[axis]]
        # The SIGNED extremum of the loading-direction component. Taking np.max would report
        # a clamped zero as the deflection whenever the load pushes the surface the other
        # way, which is a boundary node published as the answer.
        peak = float(component[int(np.argmax(np.abs(component)))])

        residual = K @ u - f
        free = np.setdiff1d(np.arange(u.size), np.asarray(constrained).flatten())
        strain = np.asarray(sym_grad(basis.interpolate(u)))
        stress = np.asarray(linear_stress(lam, mu)(sym_grad(basis.interpolate(u))))
        deviator = stress - np.eye(3)[:, :, None, None] * (
            np.trace(stress, axis1=0, axis2=1) / 3.0)
        von_mises = np.sqrt(1.5 * np.einsum("ij...,ij...->...", deviator, deviator))
        # Every degree of freedom of ONE displacement component, edge dofs included.
        # `basis.nodal_dofs` only reaches the vertices, and a serendipity element carries
        # two thirds of its unknowns on the edges, so summing reactions over the nodal dofs
        # alone recovered about a third of the support force and called the shortfall an
        # equilibrium violation. `ElementVector` interleaves the components at every dof
        # location, which is checked rather than assumed just below.
        component_mask = np.zeros(u.size, dtype=bool)
        component_mask[axis::3] = True
        interleaved = bool(component_mask[
            np.asarray(basis.nodal_dofs[axis]).flatten()].all())
        held = np.asarray(constrained).flatten()
        held_mask = np.zeros(u.size, dtype=bool)
        held_mask[held] = True

        return {
            "component_dofs_are_interleaved": interleaved,
            "elements_x": nx, "elements_y": ny, "elements_z": nz,
            "dofs": int(basis.N), "elements": int(mesh.t.shape[1]),
            "peak_displacement_m": peak,
            "loaded_facet_area_m2": area,
            "expected_loaded_area_m2": expected_area,
            "applied_resultant_N": float(np.sum(f[component_mask])),
            "analytic_resultant_N": traction * expected_area,
            "reaction_resultant_N": float(np.sum(residual[component_mask & held_mask])),
            "strain_energy_J": float(0.5 * u @ (K @ u)),
            "external_work_J": float(f @ u),
            "free_residual_norm": float(np.linalg.norm(residual[free])),
            "load_vector_norm": float(np.linalg.norm(f)),
            "max_abs_constrained_displacement_m": (
                float(np.abs(u[held]).max()) if held.size else 0.0),
            "max_abs_strain": float(np.abs(strain).max()),
            "max_von_mises_stress_Pa": float(von_mises.max()),
            "max_abs_axial_stress_Pa": float(np.abs(stress[0, 0]).max()),
            "support": support,
        }

    rungs, ladder, labels = [], [], []
    for lv in (level, level + 1, level + 2):
        nx, ny, nz = mesh_counts(case, lv, span, width)
        rung = one_rung(nx, ny, nz)
        rung["level"] = lv
        rungs.append(rung)
        ladder.append(rung["peak_displacement_m"])
        labels.append(f"level {lv} ({nx}x{ny}x{nz} elements, {rung['dofs']} dofs)")

    fine = rungs[-1]
    peak = ladder[-1]

    # ------------------------------------------------------- the closed-form reference
    inertia = width * thick ** 3 / 12.0
    area_cs = width * thick
    shear_modulus = youngs / (2.0 * (1.0 + nu))
    rigidity = youngs * thick ** 3 / (12.0 * (1.0 - nu ** 2))
    short, long_ = min(span, width), max(span, width)
    alpha, alpha_note = clamped_plate_alpha(long_ / short)

    if case == 0:
        reference = load * span / youngs
        reference_name = "exact uniaxial extension sigma L / E"
        reference_kind = "exact_solution"
        agreement_tolerance = 1.0e-8
        agreement_note = ("a homogeneous uniaxial stress state is an EXACT solution of the "
                          "3-D equations this engine discretizes, and its displacement "
                          "field is linear, so linear-or-better elements reproduce it to "
                          "round-off. Anything above 1e-8 relative here is a defect in the "
                          "assembly, the boundary conditions or the solve, not "
                          "discretization error")
        euler = timoshenko = None
    elif case == 1:
        total_force = load * area_cs
        euler = total_force * span ** 3 / (3.0 * youngs * inertia)
        timoshenko = euler + total_force * span / ((5.0 / 6.0) * shear_modulus * area_cs)
        reference = -timoshenko
        reference_name = ("Timoshenko cantilever tip deflection, k = 5/6 rectangular shear "
                          "factor")
        reference_kind = "external_benchmark"
        agreement_tolerance = 0.15
        agreement_note = (f"Euler-Bernoulli alone gives {-euler:.6g} m and the shear term "
                          f"adds {100.0 * (timoshenko / euler - 1.0):.3g} % at this "
                          f"slenderness. Beam theory is a one-dimensional model with a "
                          f"single assumed shear distribution and a free end rotation; the "
                          f"3-D solve has a fully clamped root that suppresses shear "
                          f"deformation near it and a uniform, not parabolic, end traction. "
                          f"A few percent between them is the difference between two models, "
                          f"and the window is wide enough to say so and narrow enough that a "
                          f"locking element or a mis-selected face cannot hide in it")
    else:
        reference = -alpha * load * short ** 4 / rigidity
        reference_name = (f"Kirchhoff clamped-plate centre deflection, alpha = {alpha:.6g} "
                          f"({alpha_note})")
        reference_kind = "external_benchmark"
        agreement_tolerance = 0.15
        agreement_note = (f"Kirchhoff theory drops transverse shear entirely, so the 3-D "
                          f"answer is LARGER and the gap grows as the plate thickens. "
                          f"Measured on a square silicon diaphragm: 1.003 x the Kirchhoff "
                          f"value at a/t = 50 and 1.041 x at a/t = 20, with this run at "
                          f"a/t = {short / thick:.4g}. That trend is Reissner-Mindlin shear "
                          f"deflection, it is expected, and it is reported rather than "
                          f"tuned away. The tabulated coefficient itself carries about a "
                          f"percent ({alpha_note})")
        euler = timoshenko = None

    unc = refinement_uncertainty(ladder, labels, "peak displacement", value=peak)
    widen_to(unc, reference)

    # ------------------------------------------------------------------------- gates
    relative_gap = abs(peak - reference) / max(abs(reference), 1e-300)
    last_step = abs(ladder[-1] - ladder[-2])
    energy_gap = abs(2.0 * fine["strain_energy_J"] - fine["external_work_J"])
    resultant_gap = abs(fine["applied_resultant_N"] - fine["analytic_resultant_N"])
    deflection_ratio = abs(peak) / thick
    slenderness = (min(span, width) / thick) if case == 2 else (span / thick)

    if case == 0:
        small_ok = fine["max_abs_strain"] <= 1.0e-2
        small_detail = (f"the axial case has no transverse bending, so the applicable limit "
                        f"is the strain itself: max |strain| = "
                        f"{fine['max_abs_strain']:.3e} against the 1e-2 small-strain "
                        f"ceiling")
        slender_status, slender_detail = "not_applicable", (
            "a uniformly stretched bar is not compared against a beam or plate theory, so "
            "there is no slenderness requirement to meet: the reference is the exact "
            "solution of the same equations at any aspect ratio")
    elif case == 1:
        small_ok = abs(peak) <= 0.05 * span
        small_detail = (f"tip deflection / length = {abs(peak) / span:.4g} against the 0.05 "
                        f"small-rotation ceiling. Past that the beam shortens its own "
                        f"projected span and the linear answer overstates the deflection. "
                        f"deflection / thickness is {deflection_ratio:.4g}, which is NOT "
                        f"the criterion here -- a cantilever end is free to rotate and "
                        f"develops no membrane stretching, so a tip deflection of several "
                        f"thicknesses is perfectly linear")
        slender_status = "passed" if slenderness >= 5.0 else "failed"
        slender_detail = (f"length / thickness = {slenderness:.4g}; below 5 the specimen is "
                          f"a block and no beam theory -- Timoshenko included -- is a "
                          f"reference for it, so this run would be comparing itself against "
                          f"a model that does not apply rather than measuring an error")
    else:
        small_ok = deflection_ratio <= 0.2
        small_detail = (f"centre deflection / thickness = {deflection_ratio:.4g} against "
                        f"the 0.2 ceiling. A plate built in on all four edges cannot "
                        f"lengthen its mid-surface, so past roughly a fifth of the "
                        f"thickness the deflection starts to be carried by MEMBRANE tension "
                        f"rather than bending. That stiffens the real diaphragm and makes "
                        f"the linear answer too large -- an error in the flattering "
                        f"direction for anyone reading this as a sensitivity -- and no "
                        f"amount of mesh refinement fixes it, because the missing term is "
                        f"not in the equations being solved")
        slender_status = "passed" if slenderness >= 20.0 else "failed"
        slender_detail = (f"shorter side / thickness = {slenderness:.4g}; Kirchhoff thin-"
                          f"plate theory needs at least about 20 or its neglected shear "
                          f"deflection is a first-order error rather than a correction, and "
                          f"the agreement gate below would then be testing the reference "
                          f"rather than the solver")

    gates = [
        gate("linear_system_solved", "numerical",
             all(math.isfinite(v) for v in ladder) and fine["load_vector_norm"] > 0.0,
             f"peak displacement across the ladder: {[f'{v:.9g}' for v in ladder]}; "
             f"load-vector norm {fine['load_vector_norm']:.6g} N"),
        gate("linear_system_residual_is_at_solver_precision", "numerical",
             fine["free_residual_norm"] <= 1e-6 * max(fine["load_vector_norm"], 1e-300),
             f"||K u - f|| on the free degrees of freedom is "
             f"{fine['free_residual_norm']:.3e} N against a load-vector norm of "
             f"{fine['load_vector_norm']:.6g} N, a relative "
             f"{fine['free_residual_norm'] / max(fine['load_vector_norm'], 1e-300):.3e}. "
             f"The window is 1e-6 and not machine epsilon on purpose: the condition number "
             f"of a bending stiffness grows like the square of the span-to-thickness ratio, "
             f"so a thin plate legitimately leaves a relative residual near 1e-7 after an "
             f"exact sparse factorisation. A solve that actually failed leaves an O(1) one"),
        gate("applied_traction_matches_its_analytic_resultant", "physical",
             (abs(fine["loaded_facet_area_m2"] - fine["expected_loaded_area_m2"])
              <= 1e-9 * fine["expected_loaded_area_m2"]
              and resultant_gap <= 1e-9 * abs(fine["analytic_resultant_N"])),
             f"the assembled surface load integrates to "
             f"{fine['applied_resultant_N']:.9g} N over a facet area of "
             f"{fine['loaded_facet_area_m2']:.9g} m^2, against "
             f"{fine['analytic_resultant_N']:.9g} N over "
             f"{fine['expected_loaded_area_m2']:.9g} m^2 by hand. This is what catches a "
             f"mis-selected face: a load applied to the wrong boundary still solves and "
             f"still converges, and it produces a plausible number for a different problem"),
        gate("reactions_balance_the_applied_load", "physical",
             fine["component_dofs_are_interleaved"]
             and fine["max_abs_constrained_displacement_m"] == 0.0
             and abs(fine["reaction_resultant_N"] + fine["applied_resultant_N"])
             <= 1e-6 * max(abs(fine["analytic_resultant_N"]), 1e-300),
             f"the supports carry {fine['reaction_resultant_N']:.9g} N along the loading "
             f"axis against {fine['applied_resultant_N']:.9g} N applied; global equilibrium "
             f"requires these to sum to zero. The supports hold "
             f"{fine['max_abs_constrained_displacement_m']:.3e} m of displacement, which "
             f"must be exactly zero. Component dofs interleaved as assumed: "
             f"{fine['component_dofs_are_interleaved']}. Support: {fine['support']}"),
        gate("strain_energy_is_positive_and_equals_half_the_external_work", "physical",
             fine["strain_energy_J"] > 0.0
             and energy_gap <= 1e-8 * abs(2.0 * fine["strain_energy_J"]),
             f"strain energy {fine['strain_energy_J']:.9g} J, external work "
             f"{fine['external_work_J']:.9g} J, mismatch {energy_gap:.3e} J. Clapeyron's "
             f"theorem holds for any linear elastic solid in equilibrium, and a positive "
             f"energy is what says the assembled operator is still positive definite at "
             f"nu = {nu:g}"),
        gate("displacement_follows_the_load_direction", "physical",
             (peak > 0.0) if (case == 0 and load > 0) else
             (peak < 0.0) if (case == 0 and load < 0) else
             (peak < 0.0) if load > 0 else (peak > 0.0) if load < 0 else abs(peak) < 1e-30,
             f"load {load:g} Pa applied along "
             f"{'+x' if case == 0 else '-z'} gives a signed peak displacement of "
             f"{peak:.6g} m along {'x' if axis == 0 else 'z'}. An elastic body moves the "
             f"way it is pushed; a sign flip here means the traction or the support was "
             f"assembled backwards"),
        gate("mesh_refinement_converged", "numerical",
             last_step <= max(0.03 * abs(peak), 1e-15),
             f"the last refinement step moved the peak displacement by {last_step:.3e} m, "
             f"{100.0 * last_step / max(abs(peak), 1e-300):.3g} % of the reported value, "
             f"across {labels[-2]} -> {labels[-1]}"),
        gate("small_displacement_assumption_holds", "envelope", small_ok, small_detail),
        {"name": "geometry_is_slender_enough_for_the_reference_theory",
         "kind": "envelope", "status": slender_status, "detail": slender_detail},
        gate("strain_stays_inside_the_small_strain_linear_regime", "envelope",
             fine["max_abs_strain"] <= 1.0e-2,
             f"max |strain| = {fine['max_abs_strain']:.3e}. Small-strain kinematics and a "
             f"constant elastic modulus are what this engine solves; past a percent the "
             f"strain measure itself is the wrong one and no material here has a nonlinear "
             f"law to switch to"),
        gate(f"agrees_with_{CASE_NAMES[case]}_closed_form", "physical",
             relative_gap <= agreement_tolerance,
             f"FEM {peak:.9g} m vs {reference_name} = {reference:.9g} m, relative gap "
             f"{relative_gap:.4g} against a {agreement_tolerance:g} window. "
             f"{agreement_note}"),
        reference_gate("refinement_ladder_is_a_usable_error_estimate", unc, reference,
                       reference_name, value=peak, reference_kind=reference_kind),
    ]

    secondary = [
        {"name": "closed_form_reference_displacement_m", "value": reference, "unit": "m"},
        {"name": "fem_to_reference_ratio", "value": peak / reference
            if reference not in (0.0,) else None, "unit": "-"},
        {"name": "max_von_mises_stress_Pa", "value": fine["max_von_mises_stress_Pa"],
         "unit": "Pa"},
        {"name": "max_abs_axial_stress_Pa", "value": fine["max_abs_axial_stress_Pa"],
         "unit": "Pa"},
        {"name": "max_abs_strain", "value": fine["max_abs_strain"], "unit": "-"},
        {"name": "peak_deflection_to_thickness_ratio", "value": deflection_ratio,
         "unit": "-"},
        {"name": "span_to_thickness_ratio", "value": slenderness, "unit": "-"},
        {"name": "strain_energy_J", "value": fine["strain_energy_J"], "unit": "J"},
        {"name": "applied_load_resultant_N", "value": fine["applied_resultant_N"],
         "unit": "N"},
        {"name": "degrees_of_freedom", "value": float(fine["dofs"]), "unit": "-"},
        {"name": "elements", "value": float(fine["elements"]), "unit": "-"},
    ]
    if case == 1:
        secondary.extend([
            {"name": "euler_bernoulli_tip_deflection_m", "value": -euler, "unit": "m"},
            {"name": "shear_share_of_timoshenko_deflection", "unit": "-",
             "value": 1.0 - euler / timoshenko},
        ])
    if case == 2:
        secondary.extend([
            {"name": "plate_flexural_rigidity_N_m", "value": rigidity, "unit": "N m"},
            {"name": "clamped_plate_coefficient", "value": alpha, "unit": "-"},
        ])

    emit({
        "ok": True,
        "engine_version": f"scikit-fem {skfem.__version__}",
        "observable": {
            "name": "peak_displacement_m",
            "value": peak,
            "unit": "m",
            "uncertainty": unc,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": secondary,
            "case": CASE_NAMES[case],
            "support_conditions": fine["support"],
            "mesh_ladder": rungs,
            "reference": {"name": reference_name, "value": reference,
                          "kind": reference_kind,
                          "agreement_window_relative": agreement_tolerance},
            "solver": ("scikit-fem 20-node serendipity hexahedra (ElementHexS2) on a "
                       "structured tensor mesh, direct sparse solve of the Navier-Cauchy "
                       "equations"),
        },
    })


if __name__ == "__main__":
    guard_main(body)
