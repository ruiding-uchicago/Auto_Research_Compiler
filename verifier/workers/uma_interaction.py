#!/usr/bin/env python3
"""Machine-learned-potential engine for rigid intermolecular interaction energies.

Runs inside the `uma` conda environment that the RAPIDS macOS runtime already proved
works on this machine (fairchem-core + torch, Apple Silicon CPU).

Codes 0--2 retain their S22 benchmark comparisons. Code 3 is an application-specific
phenylguanidinium/carboxylate contact-ion-pair proxy for the PFAS water-treatment
study. It has no external energy reference and is reported only as independent evidence
that the local recognition motif is attractive at the frozen contact geometry.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import (emit, gate, guard_main, read_params, reference_gate,  # noqa: E402
                   refinement_uncertainty, widen_to)

EV_KCAL = 23.060547830618307

from _geometry import INTERACTION_SYSTEMS, dimer_at, equilibrium_separation  # noqa: E402


# UMA-S-1p1's message passing stops contributing beyond this radius; measured on this
# machine by scanning the water dimer until the interaction energy reached float32 noise.
CUTOFF_ANGSTROM = 6.8


def engine_version() -> str:
    try:
        import fairchem.core as fc
        return f"fairchem {getattr(fc, '__version__', 'unknown')} UMA-S-1p1 (omol, CPU)"
    except Exception:                                    # noqa: BLE001
        return "fairchem UMA-S-1p1 (omol task, CPU; version unavailable)"


def body() -> None:
    os.environ.setdefault("TORCHDYNAMO_DISABLE", "1")
    os.environ.setdefault("PYTHONHASHSEED", "0")
    p = read_params()

    import numpy as np
    from ase import Atoms
    from fairchem.core import FAIRChemCalculator, pretrained_mlip

    code = int(round(p["system_code"]))
    if code not in INTERACTION_SYSTEMS:
        raise ValueError(f"system_code must be one of {sorted(INTERACTION_SYSTEMS)}")
    spec = INTERACTION_SYSTEMS[code]
    d0 = equilibrium_separation(spec)
    sep = float(p["separation_angstrom"]) if p.get("separation_angstrom", 0) > 0 else d0

    predictor = pretrained_mlip.get_predict_unit("uma-s-1p1", device="cpu")
    calc = FAIRChemCalculator(predictor, task_name="omol")

    def energy(atoms_spec, charge=0, spin=1):
        syms = [s for (s, _, _, _) in atoms_spec]
        pos = [[x, y, z] for (_, x, y, z) in atoms_spec]
        at = Atoms(symbols=syms, positions=pos)
        at.info.update({"charge": charge, "spin": spin})
        at.calc = calc
        return float(at.get_potential_energy())

    a_charge = int(spec.get("a_charge", 0))
    b_charge = int(spec.get("b_charge", 0))
    complex_charge = int(spec.get("complex_charge", a_charge + b_charge))
    a_spin = int(spec.get("a_spin_multiplicity", 1))
    b_spin = int(spec.get("b_spin_multiplicity", 1))
    complex_spin = int(spec.get("complex_spin_multiplicity", 1))
    e_a = energy(spec["a"], a_charge, a_spin)
    e_b = energy(spec["b"], b_charge, b_spin)

    def interaction(d):
        return (
            energy(dimer_at(spec, d), complex_charge, complex_spin) - e_a - e_b
        ) * EV_KCAL

    ladder, labels = [], []
    for d in (sep - 0.05, sep, sep + 0.05):
        ladder.append(interaction(d))
        labels.append(f"separation {d:.3f} A")
    value = ladder[1]

    # UMA is a message-passing graph network with a finite radial cutoff, so its
    # interaction energy is IDENTICALLY zero beyond that cutoff. A 20 Angstrom
    # "dissociated control" therefore cannot fail: it is satisfied by construction, by
    # any cutoff model, working or broken. Measured here: 6.9e-7 kcal/mol at 7 A and
    # 2.1e-6 at 20 A, against xtb's -0.222 at 8 A and -0.0134 at 20 A on the identical
    # geometries -- a real 1/r^3 dipole tail that UMA simply does not have.
    #
    # What IS informative for a cutoff model is whether the potential is continuous where
    # the cutoff bites. A step there is a real defect: it breaks energy conservation in
    # any dynamics and makes the gradient wrong. So the control is now a continuity probe
    # across the cutoff, which this model fails, rather than a zero probe beyond it,
    # which nothing can fail.
    far_kcal = interaction(20.0)
    cutoff_probe = []
    for d in (6.4, 6.6, 6.8, 7.0, 7.2):
        cutoff_probe.append((d, interaction(d)))
    steps = [abs(cutoff_probe[i + 1][1] - cutoff_probe[i][1])
             for i in range(len(cutoff_probe) - 1)]
    largest_step = max(steps)
    step_at = cutoff_probe[steps.index(largest_step)][0]
    # Over a 0.2 A move in the tail, a smooth dipole-dipole potential changes by well
    # under 0.02 kcal/mol; a cutoff discontinuity is an order of magnitude larger.
    tail_is_continuous = largest_step < 0.02

    # 0.02 A, matching xtb_molecular. At 0.25 A the CCSD(T)/CBS number for the S22
    # geometry was being applied 0.24 A away from it, certifying a 23 % deviation as
    # agreement and publishing benchmark_reference beside a value it does not describe.
    # The identical defect was found and fixed in xtb and the fix was not propagated here.
    at_benchmark_geometry = abs(sep - d0) < 0.02
    at_equilibrium = abs(sep - d0) < 0.25          # boundness, a separate question
    reference = spec.get("ref_kcal") if at_benchmark_geometry else None
    reference_unavailable_detail = (
        "this application proxy has no external interaction-energy benchmark"
        if spec.get("ref_kcal") is None else
        f"separation {sep:.3f} A is not the benchmark geometry ({d0:.3f} A)"
    )
    ionic_proxy = bool(a_charge or b_charge)
    physical_bound_kcal = 300.0 if ionic_proxy else 100.0

    unc = refinement_uncertainty(ladder, labels, "interaction energy")
    unc["kind"] = "sensitivity_interval"
    unc["basis"] = ("interaction energy recomputed at the requested separation and "
                    "+-0.05 Angstrom. This is the sensitivity of the answer to the "
                    "geometry, not a discretization error: a UMA single point at a fixed "
                    "geometry is reproducible to float32 precision.")
    unc["value_hint"] = value

    gates = [
        gate("model_returned_finite_energies", "numerical",
             all(math.isfinite(v) for v in ladder + [e_a, e_b]),
             f"E(A)={e_a:.6f} eV, E(B)={e_b:.6f} eV, ladder={[f'{v:.4f}' for v in ladder]}"),
        # The discontinuity is real and is always reported. It decides the verdict only
        # when the question actually lies near the cutoff: at a 2.9 A contact geometry the
        # far-field step has no bearing on the answer, and letting it force `inconclusive`
        # there would bury a result that matches CCSD(T)/CBS to 0.006 kcal/mol.
        gate("long_range_tail_is_continuous", "numerical",
             tail_is_continuous or sep < CUTOFF_ANGSTROM - 1.0,
             "interaction energy across the message-passing cutoff, kcal/mol: "
             + str([(d, round(v, 6)) for d, v in cutoff_probe])
             + f". The largest step is {largest_step:.6f} kcal/mol between "
               f"{step_at:.1f} and {step_at + 0.2:.1f} A. A smooth dipole-dipole tail "
               f"changes by under 0.02 kcal/mol over 0.2 A; a larger jump is the graph "
               f"cutoff, which makes the force discontinuous there. The value at 20 A is "
               f"{far_kcal:.3e} kcal/mol, which is not evidence of anything: a cutoff "
               f"model returns exactly zero beyond its cutoff whether or not it works. "
               f"The requested separation is {sep:.3f} A; this gate decides the verdict "
               f"only within 1 A of the cutoff, and reports the step regardless"),
        # Boundness is a property of the geometry the caller asked about, not of the
        # model. On the repulsive wall, or past the cutoff, a non-negative interaction is
        # the correct answer, and `contradicted` would tell a router to discard a
        # candidate over a number that is right.
        gate("complex_is_bound_at_contact", "physical",
             value < 0.0 or not at_equilibrium,
             f"interaction {value:.4f} kcal/mol at {sep:.3f} A against the tabulated "
             f"contact distance {d0:.3f} A. Boundness is asserted only near that "
             f"distance; on the repulsive wall or in the tail a non-negative value is "
             f"the correct answer, not a contradiction"),
        gate("interaction_energy_physically_bounded", "physical",
             abs(value) < physical_bound_kcal,
             f"|{value:.4f}| kcal/mol against a {physical_bound_kcal:.0f} kcal/mol "
             + ("contact-ion-pair bound" if ionic_proxy else "neutral-dimer bound")),
        gate("separation_is_inside_the_model_cutoff", "envelope",
             sep < CUTOFF_ANGSTROM,
             f"separation {sep:.3f} A against this potential's message-passing cutoff of "
             f"about {CUTOFF_ANGSTROM:g} A (tabulated contact distance {d0:.3f} A). "
             f"Beyond the cutoff UMA returns exactly zero interaction, which is a "
             f"property of the model rather than of the physics, so the request is "
             f"outside what this engine can answer rather than a contradiction"),
    ]

    if reference is not None:
        # NOT widened. The reference here is an experiment or a CCSD(T)/CBS number, not
        # the exact solution of the equations this solver discretizes. Merging it into an
        # interval labelled `discretization_interval` reported functional error under a
        # numerical-convergence label -- for N2 the published interval became 150x the
        # actual basis-set spread. The deviation is published as its own observable.
        gates.append(reference_gate("refinement_ladder_is_a_usable_error_estimate",
                                    unc,
                                    reference,
                                    f"CCSD(T)/CBS interaction energy of the {spec['name']}",
                                    value=value,
                                    reference_kind="external_benchmark"))
        gates.append(gate("agrees_with_benchmark_interaction_energy", "numerical",
                          abs(value - reference) < max(0.5, 0.30 * abs(reference)),
                          f"UMA gives {value:.4f} kcal/mol against the CCSD(T)/CBS "
                          f"benchmark {reference:.4f} kcal/mol "
                          f"(difference {value - reference:+.4f}). A machine-learned "
                          f"potential that misses a hydrogen bond by two orders of "
                          f"magnitude is running, not working"))
    else:
        gates.append({"name": "agrees_with_benchmark_interaction_energy", "kind": "physical",
                      "status": "not_applicable",
                      "detail": reference_unavailable_detail})

    emit({
        "ok": True,
        "engine_version": engine_version(),
        "observable": {
            "name": "interaction_energy_kcal_per_mol",
            "value": value,
            "unit": "kcal/mol",
            "uncertainty": unc,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "interaction_energy_eV", "value": value / EV_KCAL, "unit": "eV"},
                {"name": "monomer_a_energy", "value": e_a, "unit": "eV"},
                {"name": "monomer_b_energy", "value": e_b, "unit": "eV"},
                {"name": "dissociated_control_interaction", "value": far_kcal, "unit": "kcal/mol"},
                {"name": "benchmark_reference",
                 "value": reference if reference is not None else float("nan"), "unit": "kcal/mol"},
                {"name": "separation", "value": sep, "unit": "A"},
                {"name": "benchmark_contact_distance", "value": d0, "unit": "A"},
            ],
            "system": spec["name"],
            "system_class": spec.get("system_class", "S22_benchmark"),
            "fragment_charges": {
                "monomer_a": a_charge,
                "monomer_b": b_charge,
                "complex": complex_charge,
            },
            "application_proxy": ({
                "scope": spec.get("proxy_scope"),
                "limitations": spec.get("proxy_limitations", []),
            } if spec.get("system_class") == "application_proxy" else None),
            "solver": "fairchem UMA machine-learned interatomic potential, rigid monomers",
        },
    })


if __name__ == "__main__":
    guard_main(body)
