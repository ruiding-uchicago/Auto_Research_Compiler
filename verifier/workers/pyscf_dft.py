#!/usr/bin/env python3
"""Quantum-chemistry engine: real DFT/HF binding energy of a diatomic.

Runs inside the lane's own .venv-lane (PySCF).  Element identity is passed as an
atomic number and the method/basis as small integer codes, because the lane's
parameter channel is numeric; nothing here is a fixture.

The binding energy of several diatomics is known spectroscopically, so this engine
can confront its own answer with an experimental reference rather than only with
itself.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import (emit, gate, guard_main, not_established, read_params,  # noqa: E402
                   reference_gate, refinement_uncertainty, widen_to)

HARTREE_EV = 27.211386245988

SYMBOL = {1: "H", 2: "He", 3: "Li", 4: "Be", 5: "B", 6: "C", 7: "N", 8: "O",
          9: "F", 10: "Ne", 11: "Na", 12: "Mg", 13: "Al", 14: "Si", 15: "P",
          16: "S", 17: "Cl", 18: "Ar"}

# ground-state spin multiplicity minus one (number of unpaired electrons)
ATOM_SPIN = {1: 1, 2: 0, 3: 1, 4: 0, 5: 1, 6: 2, 7: 3, 8: 2, 9: 1, 10: 0,
             11: 1, 12: 0, 13: 1, 14: 2, 15: 3, 16: 2, 17: 1, 18: 0}

FUNCTIONALS = {0: "hf", 1: "pbe", 2: "b3lyp", 3: "pbe0"}
BASES = {0: "def2-svp", 1: "def2-tzvp"}

# Spectroscopic well depths De in eV, the equilibrium bond length in Angstrom, and the
# number of unpaired electrons in the electronic GROUND state. Used only as an external
# reference the engine must confront, never as an input.
#
# Two corrections an independent review found here. First, the N2 entry was 9.7538, which
# is D0, not De: seven of the eight entries reproduce D0 + ZPE to within 1.2 meV and N2
# reproduced bare D0 to 0.1 meV. De(N2) = D0(9.7538) + ZPE(0.1458) = 9.8996.
# Second, the table was keyed on atomic numbers alone, so a request for O2 with the
# schema's default of zero unpaired electrons -- a closed-shell singlet, an excited state
# 1.65 eV above the ground state -- was compared against the well depth of X3Sigma-g and
# reported as agreement. The spin state is now part of the key.
#
# key: (Z_low, Z_high, unpaired_electrons)  ->  (De_eV, r_e_Angstrom, name)
KNOWN_DE = {
    (1, 1, 0): (4.7477, 0.7414, "H2 X1Sigma+g"),
    (7, 7, 0): (9.8996, 1.0977, "N2 X1Sigma+g"),
    (8, 8, 2): (5.2132, 1.2075, "O2 X3Sigma-g"),
    (6, 8, 0): (11.2260, 1.1283, "CO X1Sigma+"),
    (9, 9, 0): (1.6598, 1.4119, "F2 X1Sigma+g"),
    (17, 17, 0): (2.5141, 1.9879, "Cl2 X1Sigma+g"),
    (1, 9, 0): (6.1221, 0.9168, "HF X1Sigma+"),
    (1, 17, 0): (4.6180, 1.2746, "HCl X1Sigma+"),
}


def body() -> None:
    p = read_params()
    from pyscf import dft, gto, scf

    za, zb = int(round(p["atom_a_atomic_number"])), int(round(p["atom_b_atomic_number"]))
    r = float(p["bond_length_angstrom"])
    xc = FUNCTIONALS[int(round(p["functional_code"]))]
    charge = int(round(p["charge"]))
    mult_extra = int(round(p["unpaired_electrons"]))

    if za not in SYMBOL or zb not in SYMBOL:
        raise ValueError(f"atomic numbers must be 1..18, got {za} and {zb}")

    # The atomic references are computed as neutral atoms, so E_A + E_B - E_AB is a
    # binding energy only for a neutral molecule. For a cation the correct dissociation
    # limit is atom plus ion, and the quantity this engine computes is not a binding
    # energy at all -- it returned -11.7 eV for H2+, which is genuinely bound by 2.79 eV,
    # and called the result `contradicted`. Refuse it instead of answering wrongly.
    if charge != 0:
        emit({
            "ok": True,
            "engine_version": f"pyscf {__import__('pyscf').__version__}",
            "observable": {"name": "binding_energy_eV", "value": None, "unit": "eV",
                           "uncertainty": not_established(
                               "the solver was not invoked, so there is nothing to bound")},
            "gates": [{
                "name": "dissociation_limit_matches_the_requested_charge",
                "kind": "envelope", "status": "failed",
                "detail": (f"charge = {charge:+d} was requested. This engine forms "
                           f"E(A) + E(B) - E(AB) with both fragments neutral, which is "
                           f"the dissociation limit of a neutral molecule only. For a "
                           f"charged species the limit is atom plus ion and the "
                           f"difference computed here is not a binding energy. Set "
                           f"charge = 0, or use an engine that resolves the correct "
                           f"asymptote."),
            }],
            "diagnostics": {"solver_invoked": False, "solver": "pyscf (not invoked)"},
        })
        return

    def energy(atom_spec, spin, basis, chg=0):
        mol = gto.M(atom=atom_spec, basis=basis, charge=chg, spin=spin,
                    verbose=0, unit="Angstrom")
        mf = (scf.HF(mol) if xc == "hf" else dft.KS(mol))
        if xc != "hf":
            mf.xc = xc
        mf.max_cycle = 200
        e = mf.kernel()
        if not mf.converged:
            # Open-shell atoms were previously left without a second-order fallback, and
            # the fluorine atom simply does not converge in def2-SVP by DIIS alone. Every
            # fluorine-containing benchmark therefore came back inconclusive because of a
            # refinement rung the caller never asked for. Newton works for any spin.
            mf = mf.newton()
            e = mf.kernel()
        return float(e), bool(mf.converged)

    ladder, labels, diag = [], [], []
    for code in (0, 1):
        basis = BASES[code]
        e_ab, c_ab = energy(f"{SYMBOL[za]} 0 0 0; {SYMBOL[zb]} 0 0 {r}",
                            mult_extra, basis, charge)
        e_a, c_a = energy(f"{SYMBOL[za]} 0 0 0", ATOM_SPIN[za], basis)
        e_b, c_b = energy(f"{SYMBOL[zb]} 0 0 0", ATOM_SPIN[zb], basis)
        be = (e_a + e_b - e_ab) * HARTREE_EV
        ladder.append(be)
        labels.append(basis)
        diag.append({"basis": basis, "E_AB": e_ab, "E_A": e_a, "E_B": e_b,
                     "binding_eV": be, "converged": c_ab and c_a and c_b})

    binding = ladder[-1]
    converged = all(d["converged"] for d in diag)

    key = (min(za, zb), max(za, zb), mult_extra)
    known = KNOWN_DE.get(key)
    reference, reference_name = None, None
    off_state = None
    if known is not None and abs(r - known[1]) / known[1] < 0.05:
        reference, _, reference_name = known
    elif known is None:
        # Was there a tabulated entry for this pair in a *different* spin state? If so the
        # caller has asked for an excited state, and saying "no reference" without saying
        # why would hide the most useful thing this engine knows.
        for (ka, kb, spin), entry in KNOWN_DE.items():
            if (ka, kb) == (min(za, zb), max(za, zb)):
                off_state = (spin, entry[2])
                break

    unc = refinement_uncertainty(ladder, labels, "binding energy")

    gates = [
        gate("all_scf_converged", "numerical", converged,
             f"SCF convergence per basis: {[d['converged'] for d in diag]}"),
        gate("total_energies_finite", "numerical",
             all(math.isfinite(d["E_AB"]) for d in diag),
             "E(AB) = " + str([round(d["E_AB"], 8) for d in diag]) + " Ha"),
        # This is a statement about the requested geometry, not about the physics. At a
        # separation well past r_e, or on a repulsive wall, a positive energy relative to
        # the atoms is the correct answer, and reporting it as `contradicted` told a
        # router to discard a candidate over an arithmetically correct number. It is a
        # physical claim only when the caller asked about a near-equilibrium geometry.
        gate("molecule_below_separated_atoms", "physical",
             binding > 0 or known is None or abs(r - known[1]) / known[1] >= 0.05,
             f"binding energy {binding:.4f} eV at r = {r:g} A"
             + ("" if known is None else
                f", against the tabulated equilibrium {known[1]:g} A for {known[2]}")
             + ". A bound molecule lies below its separated atoms at equilibrium; away "
               "from equilibrium a positive value is the repulsive wall or the "
               "dissociation tail and is not a contradiction"),
        gate("binding_energy_physically_bounded", "physical", binding < 12.0,
             f"binding energy {binding:.4f} eV; no first- or second-row diatomic binds "
             f"more strongly than about 12 eV"),
        gate("basis_set_refinement_converged", "numerical",
             abs(ladder[-1] - ladder[0]) < max(0.3, 0.05 * abs(ladder[-1])),
             f"binding energy across the basis ladder: {[f'{v:.4f}' for v in ladder]} eV"),
    ]

    unc["value_hint"] = binding
    if reference is not None:
        # NOT widened. The reference here is an experiment or a CCSD(T)/CBS number, not
        # the exact solution of the equations this solver discretizes. Merging it into an
        # interval labelled `discretization_interval` reported functional error under a
        # numerical-convergence label -- for N2 the published interval became 150x the
        # actual basis-set spread. The deviation is published as its own observable.
        gates.append(reference_gate("refinement_ladder_is_a_usable_error_estimate",
                                    unc,
                                    reference,
                                    f"spectroscopic well depth De of {SYMBOL[za]}{SYMBOL[zb]}",
                                    value=binding,
                                    reference_kind="external_benchmark"))
        tolerance = max(1.0, 0.25 * reference)
        gates.append({
            "name": "benchmark_tolerance_can_discriminate", "kind": "numerical",
            "status": "passed" if tolerance <= 0.5 * abs(reference) else "warning",
            "detail": (
                f"the agreement window is +-{tolerance:.4f} eV against a well depth of "
                f"{reference:.4f} eV, i.e. {100 * tolerance / abs(reference):.0f} % of the "
                f"quantity being measured, and the computed value differs from it by "
                f"{100 * abs(binding - reference) / abs(reference):.1f} %. A window "
                f"covering more than half the quantity cannot distinguish a working method "
                f"from a badly wrong one: F2 has De = 1.66 eV, so a 1 eV floor is 60 % of "
                f"it, and PBE's genuine 39 % overbinding of F2 passes inside it. The "
                f"deviation itself is published as a secondary observable; read that "
                f"rather than the pass.")})
        gates.append(gate("agrees_with_spectroscopic_well_depth", "numerical",
                          abs(binding - reference) < tolerance,
                          f"computed {binding:.4f} eV for {reference_name} vs "
                          f"spectroscopic De {reference:.4f} eV "
                          f"(difference {binding - reference:+.4f} eV). A 1 eV / 25 % window "
                          f"is the honest tolerance for a single-determinant method at a "
                          f"double/triple-zeta basis without ZPE or relativistic corrections"))
    elif off_state is not None:
        gates.append({
            "name": "agrees_with_spectroscopic_well_depth", "kind": "physical",
            "status": "not_applicable",
            "detail": (f"{SYMBOL[za]}{SYMBOL[zb]} was requested with "
                       f"{mult_extra} unpaired electrons, but the tabulated ground state "
                       f"{off_state[1]} has {off_state[0]}. This is a different "
                       f"electronic state, so the ground-state well depth is not its "
                       f"reference and comparing them would certify the wrong state as "
                       f"correct. Set unpaired_electrons = {off_state[0]} to reach the "
                       f"state the reference describes.")})
    else:
        gates.append({"name": "agrees_with_spectroscopic_well_depth", "kind": "physical",
                      "status": "not_applicable",
                      "detail": f"no spectroscopic reference is tabulated for "
                                f"{SYMBOL[za]}{SYMBOL[zb]} at r = {r:g} A with "
                                f"{mult_extra} unpaired electrons"})

    emit({
        "ok": True,
        "engine_version": f"pyscf {__import__('pyscf').__version__}",
        "observable": {
            "name": "binding_energy_eV",
            "value": binding,
            "unit": "eV",
            "uncertainty": unc,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "total_energy_molecule", "value": diag[-1]["E_AB"], "unit": "Ha"},
                {"name": "total_energy_atom_a", "value": diag[-1]["E_A"], "unit": "Ha"},
                {"name": "total_energy_atom_b", "value": diag[-1]["E_B"], "unit": "Ha"},
                {"name": "binding_energy_small_basis", "value": ladder[0], "unit": "eV"},
                {"name": "relative_deviation_from_spectroscopic_De",
                 "value": (abs(binding - reference) / abs(reference)
                           if reference else float("nan")), "unit": "-"},
                {"name": "spectroscopic_reference_De",
                 "value": reference if reference is not None else float("nan"), "unit": "eV"},
                {"name": "basis_set_shift", "value": ladder[-1] - ladder[0], "unit": "eV"},
            ],
            "molecule": f"{SYMBOL[za]}{SYMBOL[zb]} at {r:g} Angstrom",
            "method": xc,
            "basis_ladder": diag,
            "solver": "pyscf RKS/UKS self-consistent field",
        },
    })


if __name__ == "__main__":
    guard_main(body)
