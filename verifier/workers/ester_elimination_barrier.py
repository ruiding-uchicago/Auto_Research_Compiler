#!/usr/bin/env python3
"""Ei (retro-ene) elimination barrier of a cleavable tert-alkyl ester, on UMA's `omol` head.

WHY THIS ENGINE EXISTS
----------------------
A degradable luminescent polymer carries a tert-butyl ester in the backbone and is meant
to fall apart on demand. Above about 210 C it does so by a concerted six-centre
elimination -- closed shell, neutral, unimolecular -- that releases isobutylene and the
free acid. The design variable is WHERE that ester sits relative to the conjugation, and
nothing in this lane could see a covalent bond being made or broken at all: every
molecular engine here is a binding energy, a spectrum or a relaxation on an intact
molecule. This engine orders placements by how labile they are.

WHAT IT PUBLISHES, AND WHY IT IS AN E_a AND NOT A BARRIER
---------------------------------------------------------
The scalar is a predicted **Arrhenius activation energy at the requested temperature**,
not the electronic barrier. The two differ by -0.15 eV here, and the thing it is compared
against -- gas-phase pyrolysis kinetics -- is an E_a. Publishing the electronic barrier
against a measured E_a would be an unstated 0.15 eV offset, so the correction is computed
per method from that method's OWN finite-difference Hessian and the conversion is on the
critical path rather than at the edge of it:

    E_a = dE_elec + dZPE + dE_vib,thermal(T) + RT

For a unimolecular reaction the translational and rotational enthalpies of saddle and
reactant are both those of a non-linear polyatomic and cancel exactly, which is why no
term for them appears. Measured on tert-butyl acetate, the three methods of the step-0a
probe agree on this correction to 0.011 eV: -0.145 (GFN2-xTB), -0.156 (UMA), -0.147
(B3LYP). It is not a fitted offset and it is not shared between tiers.

THE ORDERING IS THE PRODUCT
---------------------------
An offset common to every placement cancels out of the ordering, which is why the
ordering survives a method that misses the absolute anchor. What it does NOT survive is a
placement that changes reaction: a saddle on a different route leaves the ordering
entirely, and that is what the IRC gate is for. Read the ordering; read the deviation
secondary before reading any single absolute.

WHERE THE INTERVAL COMES FROM, AND WHERE IT DOES NOT
----------------------------------------------------
Both tiers are run on every placement and the published interval is the spread between
them. This is not the plan's design and the change was forced by measurement. Plan §2.2
named a `discretization_interval` from an NEB image-count and saddle-force ladder;
measured on the anchor, that ladder is worth under 0.03 eV, while

    the three-tier method spread is                 0.112 eV
    the functional spread at converged basis is     0.394 eV
        (B3LYP 1.678 / PBE0 1.804 / M06-2X 2.073 at def2-TZVP)

and the second of those is 3.6x the width of the measured band itself. B3LYP/6-31G(d)'s
near-perfect agreement with experiment is basis incompleteness cancelling functional
error. So DFT is NOT the accurate tier the cheap ones approximate, the three tiers are
separated by cost and not by accuracy, and publishing the numerical ladder as the
uncertainty would be a claim of 0.01 eV precision on a quantity whose model error is
twenty times that. The ladder is still run and still gated -- it is published as a
diagnostic that says the numerics are not the problem.

WHICH TIERS, AND WHY UMA RATHER THAN THE TWENTY-TIMES-CHEAPER ONE
-----------------------------------------------------------------
Measured on tert-butyl acetate against a band of 1.699-1.807 eV:

    tier                    E_a       reaction energy    cost per placement
    GFN2-xTB 6.7.1          1.820     1.131 eV           20 s
    UMA-S-1p1 `omol`        1.790     0.487              7 min
    B3LYP/6-31G(d)          1.706     0.554              70 min

UMA and B3LYP land inside the measured band with no tolerance at all; GFN2 is 0.010 eV
outside it. GFN2 is nevertheless the CHECK tier and not the primary, because it gets the
reaction energy wrong by 0.6 eV on a quantity the other two agree on to 0.07 eV. Its
barrier agreement is a cancellation, not a competence, and across placements with
differing thermodynamics that cancellation will not repeat. `primary_method_code` selects
the other way round for anyone who wants to see it.

WHAT WOULD MAKE THIS WRONG, AND IS THEREFORE GATED
--------------------------------------------------
  - the acid route, which is a different reaction entirely: A_AL1, protonation to a
    tert-butyl cation through a solvated ionic saddle, at roughly stomach pH. It needs an
    explicit proton and a solvent, neither of which is here, and it is refused BY NAME
    rather than answered with the neutral number;
  - a saddle on the wrong reaction, caught by a hand-written damped descent along the
    imaginary mode that has to land on the ester one way and on the alkene plus the acid
    the other;
  - a saddle that is not a saddle. The gate is written against a MAGNITUDE FLOOR and not
    against a count, because it has to be: both cheap tiers show a spurious 9-45i methyl
    torsion inside the finite-difference noise of a 0.015 A displacement, which B3LYP at
    the same displacement does not. Counting nonzero imaginary entries would refuse a
    perfectly good saddle;
  - a placement outside the family the anchor was measured on, where the agreement gate
    returns `not_applicable`, `escalation_required` comes back True, and that is the
    honest report rather than a defect.
"""

from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np                                                        # noqa: E402

from _wire import (emit, gate, guard_main, not_established, read_params,   # noqa: E402
                   reference_gate, refinement_uncertainty)
from _ester_library import (ANCHOR_FUNCTIONAL_SPREAD_EV,                   # noqa: E402
                            ANCHOR_THREE_TIER_SPREAD_EV, ESTERS,
                            MEASURED_BAND_EV, MEASURED_BAND_SOURCE,
                            MEASURED_BAND_TEMPERATURE_K)

# The interpreter that carries the GFN2-xTB python bindings. `xtb_molecular`'s registered
# venv is gone, which is why this does not use it: conda base carries xtb-python 6.7.1
# with a working ASE calculator, measured, and the uma environment does not carry xtb at
# all. So the check tier is a cross-interpreter handoff -- this same file, re-invoked with
# `--tier xtb` -- and not a second copy of the machinery.
XTB_PYTHON = os.environ.get("PHYSROUTE_XTB_PYTHON", "python3")
TIER_MARKER = "__TIER__"

BOLTZMANN_EV_PER_K = 8.617333262e-5
# eV per cm^-1: h*c in eV*cm.
EV_PER_WAVENUMBER = 1.2398419e-4

# The six-centre ring, as a substructure. Carbonyl carbon, carbonyl oxygen, ester oxygen,
# then a saturated carbon carrying three more carbons -- a tertiary alkyl ester. Anything
# that does not match has no such ring: ethyl acetate matches nothing here, and it
# eliminates by a different route at a different temperature.
ESTER_SMARTS = "[CX3](=[OX1])[OX2][CX4]([#6])([#6])[#6]"

# Where the constrained drive puts the two reacting bonds before it lets go. These are the
# PRODUCT geometry, not the saddle: 3.1 A is well past the ester C-O bond it replaces and
# 0.99 A is a formed O-H. The drive exists because the NEB needs two endpoints in the same
# atom order, and building the alkene and the acid separately would not have one.
PRODUCT_C_O_ANGSTROM = 3.1
PRODUCT_O_H_ANGSTROM = 0.99
DRIVE_INCREMENTS = 6
DRIVE_FMAX_EV_PER_ANGSTROM = 0.05
ENDPOINT_FMAX_EV_PER_ANGSTROM = 0.02
# The first rung of the saddle-force ladder. The dimer is stopped here, the barrier is
# read, and then it is allowed to continue to the requested tolerance -- so the ladder
# costs the steps it would have taken anyway.
LOOSE_SADDLE_FMAX_EV_PER_ANGSTROM = 0.10
NEB_FMAX_EV_PER_ANGSTROM = 0.10
MAX_OPTIMISER_STEPS = 600
MAX_NEB_STEPS = 300
MAX_DIMER_STEPS = 250
# How far the damped descent is pushed along the imaginary mode before it is released.
IRC_STEP_ANGSTROM = 0.30

# Bond-length windows the descent endpoints are classified against, in angstrom. These are
# not tight: they separate "the ester" from "the alkene plus the acid", which differ by
# 1.8 A on the breaking C-O and by 1.4 A on the transferring H, so anything in between is
# neither and the gate should say so.
ESTER_C_O_MAX = 1.75
PRODUCT_C_O_MIN = 2.40
PRODUCT_O_H_MAX = 1.20


def engine_version() -> str:
    try:
        import fairchem.core as fc
        return f"fairchem {getattr(fc, '__version__', 'unknown')} UMA-S-1p1 (omol, CPU)"
    except Exception:                                    # noqa: BLE001
        return "fairchem UMA-S-1p1 (omol task, CPU; version unavailable)"


METHOD_NAMES = {0: "UMA-S-1p1 omol", 1: "GFN2-xTB"}
METHOD_KINDS = {0: "uma", 1: "xtb"}


# --------------------------------------------------------------------------- geometry
def build_reactant(smiles: str, conformer_count: int, seed: int):
    """SMILES -> ASE Atoms plus the indices of the six-centre ring.

    The atom ORDER is what matters downstream and is why the product is made by driving
    this geometry rather than by embedding the alkene and the acid separately: a NEB needs
    both endpoints in the same order, and two independent embeddings do not have one.
    """
    from ase import Atoms
    from rdkit import Chem
    from rdkit.Chem import AllChem

    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None, None, f"RDKit could not parse the SMILES {smiles!r}"
    mol = Chem.AddHs(mol)
    matches = mol.GetSubstructMatches(Chem.MolFromSmarts(ESTER_SMARTS))
    if not matches:
        return None, None, ("no tertiary alkyl ester was found: nothing in this molecule "
                            "matches C(=O)-O-C(C)(C)(C)")
    match = matches[0]
    c_acyl, o_carbonyl, o_ester, c_tert = match[0], match[1], match[2], match[3]
    betas = [n.GetIdx() for n in mol.GetAtomWithIdx(c_tert).GetNeighbors()
             if n.GetIdx() != o_ester]
    beta_hydrogens = [(b, n.GetIdx()) for b in betas
                      for n in mol.GetAtomWithIdx(b).GetNeighbors()
                      if n.GetAtomicNum() == 1]
    if not beta_hydrogens:
        return None, None, ("the tertiary alkyl ester carries no beta hydrogen, so there "
                            "is no six-centre ring to close and no Ei route to compute")

    status = AllChem.EmbedMultipleConfs(mol, numConfs=int(conformer_count),
                                        randomSeed=int(seed))
    if len(status) == 0:
        return None, None, "RDKit produced no conformer for this molecule"
    energies = AllChem.MMFFOptimizeMoleculeConfs(mol, maxIters=2000)
    if not energies or any(flag != 0 for flag, _ in energies):
        AllChem.UFFOptimizeMoleculeConfs(mol, maxIters=2000)
        energies = [(0, 0.0) for _ in status]
    best = min(range(len(energies)), key=lambda i: energies[i][1])
    conf = mol.GetConformer(list(status)[best] if len(status) > best else 0)
    atoms = Atoms(symbols=[a.GetSymbol() for a in mol.GetAtoms()],
                  positions=[list(conf.GetAtomPosition(i))
                             for i in range(mol.GetNumAtoms())])
    index = {"c_acyl": int(c_acyl), "o_carbonyl": int(o_carbonyl),
             "o_ester": int(o_ester), "c_tert": int(c_tert),
             "beta_hydrogens": [[int(b), int(h)] for b, h in beta_hydrogens],
             "heavy_atoms": int(sum(1 for a in mol.GetAtoms() if a.GetAtomicNum() > 1)),
             "atom_count": int(mol.GetNumAtoms())}
    return atoms, index, ""


def distance(atoms, i: int, j: int) -> float:
    x = atoms.get_positions()
    return float(np.linalg.norm(x[i] - x[j]))


# --------------------------------------------------------------------------- one tier
def make_calculator(kind: str):
    """Return (attach, label). `attach` puts the potential on an Atoms and returns it."""
    if kind == "uma":
        os.environ.setdefault("TORCHDYNAMO_DISABLE", "1")
        os.environ.setdefault("PYTHONHASHSEED", "0")
        from fairchem.core import FAIRChemCalculator, pretrained_mlip
        predictor = pretrained_mlip.get_predict_unit("uma-s-1p1", device="cpu")

        def attach(atoms):
            atoms.info.update({"charge": 0, "spin": 1})
            atoms.calc = FAIRChemCalculator(predictor, task_name="omol")
            return atoms
        return attach, engine_version()

    if kind == "xtb":
        import xtb
        from xtb.ase.calculator import XTB

        def attach(atoms):
            atoms.calc = XTB(method="GFN2-xTB", accuracy=0.2)
            return atoms
        return attach, f"xtb-python {getattr(xtb, '__version__', 'unknown')} GFN2-xTB"

    raise ValueError(f"unknown tier {kind!r}")


def thermal_correction(freq_reactant, freq_saddle, temperature_K: float) -> dict:
    """Electronic barrier -> Arrhenius E_a, from the two finite-difference Hessians.

    ASE returns all 3N frequencies, so the bookkeeping is done by COUNT rather than by a
    cutoff: a non-linear N-atom minimum has 3N-6 real modes and the saddle has 3N-7 plus
    one imaginary. The six smallest-magnitude entries are the translation/rotation residue
    and are dropped from both; the largest imaginary entry is dropped from the saddle. Any
    imaginary entry that survives is REPORTED, not hidden -- it is the quality signal for
    the finite-difference Hessian and it is what the one-imaginary-mode gate reads.
    """
    def modes(frequencies, is_saddle):
        signed = np.sort(np.array([
            (z.real if abs(z.imag) < 1e-9 else -abs(z.imag)) for z in frequencies]))
        leftover = [float(-v) for v in signed if v < 0.0]
        if is_saddle:
            signed = signed[1:]
            leftover = leftover[1:]
        return np.sort(np.abs(signed))[6:], leftover

    w_reactant, imag_reactant = modes(freq_reactant, False)
    w_saddle, imag_saddle = modes(freq_saddle, True)
    zpe = lambda w: float(0.5 * (w * EV_PER_WAVENUMBER).sum())          # noqa: E731
    def vibrational(w):
        x = w * EV_PER_WAVENUMBER / (BOLTZMANN_EV_PER_K * temperature_K)
        return float(((w * EV_PER_WAVENUMBER) / np.expm1(x)).sum())
    d_zpe = zpe(w_saddle) - zpe(w_reactant)
    d_vib = vibrational(w_saddle) - vibrational(w_reactant)
    rt = BOLTZMANN_EV_PER_K * temperature_K
    return {"correction_eV": d_zpe + d_vib + rt, "zero_point_shift_eV": d_zpe,
            "thermal_vibrational_shift_eV": d_vib, "rt_eV": rt,
            "real_mode_count_reactant": int(len(w_reactant)),
            "real_mode_count_saddle": int(len(w_saddle)),
            "leftover_imaginary_reactant_cm": imag_reactant,
            "leftover_imaginary_saddle_cm": imag_saddle}


def run_tier(kind: str, job: dict) -> dict:                # noqa: C901 - one linear recipe
    """Endpoints, CI-NEB, dimer, two Hessians, thermal correction and the damped descent.

    Every number one method produces, in one place, so the two tiers differ only in the
    potential and the spread between them means what it says.
    """
    from ase.constraints import FixInternals
    from ase.mep import NEB
    from ase.mep.dimer import DimerControl, MinModeAtoms, MinModeTranslate
    from ase.optimize import BFGS, FIRE
    from ase.vibrations import Vibrations

    attach, label = make_calculator(kind)
    out = {"ok": False, "method": kind, "solver": label, "note": ""}

    atoms, index, note = build_reactant(job["smiles"], job["conformer_count"],
                                        job["conformer_seed"])
    if atoms is None:
        out["note"] = note
        return out
    out["index"] = index

    c_tert, o_ester = index["c_tert"], index["o_ester"]
    o_carbonyl = index["o_carbonyl"]

    reactant = attach(atoms.copy())
    BFGS(reactant, logfile=None).run(fmax=ENDPOINT_FMAX_EV_PER_ANGSTROM,
                                     steps=MAX_OPTIMISER_STEPS)
    e_reactant = float(reactant.get_potential_energy())
    out["reactant_residual_force"] = float(np.abs(reactant.get_forces()).max())

    # Which beta hydrogen transfers: the one this conformer already holds nearest the
    # carbonyl oxygen. The s-cis ester puts one of them 2.3-2.5 A away, which is the ring
    # about to close; choosing by distance rather than by index makes the answer
    # independent of how RDKit happened to number the methyls.
    positions = reactant.get_positions()
    ranked = sorted((float(np.linalg.norm(positions[h] - positions[o_carbonyl])), b, h)
                    for b, h in index["beta_hydrogens"])
    contact, c_beta, h_transfer = ranked[0]
    out.update({"transfer_hydrogen": int(h_transfer), "beta_carbon": int(c_beta),
                "reactant_O_H_contact_angstrom": contact})

    # ---- the product endpoint, by driving the two reacting bonds -------------------
    product = attach(reactant.copy())
    c_o_start = distance(product, c_tert, o_ester)
    o_h_start = distance(product, o_carbonyl, h_transfer)
    for step in range(1, DRIVE_INCREMENTS + 1):
        fraction = step / DRIVE_INCREMENTS
        target_c_o = c_o_start + fraction * (PRODUCT_C_O_ANGSTROM - c_o_start)
        target_o_h = o_h_start + fraction * (PRODUCT_O_H_ANGSTROM - o_h_start)
        product.set_constraint(FixInternals(
            bonds=[[target_c_o, [c_tert, o_ester]],
                   [target_o_h, [o_carbonyl, h_transfer]]]))
        # Without this the optimiser can find itself already converged and return before
        # the constraint has ever been applied, leaving the "product" identical to the
        # reactant -- after which the NEB interpolates between two copies of the same
        # geometry, the tangent has zero length, and the potential is handed NaN
        # coordinates. `set_positions` is where ASE projects onto the constraint manifold.
        product.set_positions(product.get_positions())
        BFGS(product, logfile=None).run(fmax=DRIVE_FMAX_EV_PER_ANGSTROM, steps=200)
    product.set_constraint()
    BFGS(product, logfile=None).run(fmax=ENDPOINT_FMAX_EV_PER_ANGSTROM,
                                    steps=MAX_OPTIMISER_STEPS)
    e_product = float(product.get_potential_energy())
    out.update({
        "reaction_energy_eV": e_product - e_reactant,
        "product_C_O_angstrom": distance(product, c_tert, o_ester),
        "product_O_H_angstrom": distance(product, o_carbonyl, h_transfer),
        "product_C_C_angstrom": distance(product, c_tert, c_beta),
        "product_residual_force": float(np.abs(product.get_forces()).max()),
    })
    separated = (out["product_C_O_angstrom"] >= PRODUCT_C_O_MIN
                 and out["product_O_H_angstrom"] <= PRODUCT_O_H_MAX)
    out["product_endpoint_built"] = bool(separated)
    if not separated:
        out["note"] = (f"the constrained drive did not reach an alkene-plus-acid endpoint: "
                       f"C-O {out['product_C_O_angstrom']:.3f} A, O-H "
                       f"{out['product_O_H_angstrom']:.3f} A after release")
        return out

    # ---- CI-NEB, then a dimer minimum-mode translation -----------------------------
    n_images = int(job["neb_image_count"])
    images = [reactant] + [attach(reactant.copy()) for _ in range(n_images - 2)] + [product]
    band = NEB(images, climb=True, k=0.5)
    band.interpolate(mic=False)
    FIRE(band, logfile=None).run(fmax=NEB_FMAX_EV_PER_ANGSTROM, steps=MAX_NEB_STEPS)
    energies = np.array([float(im.get_potential_energy()) for im in images]) - e_reactant
    out["neb_band_eV"] = [float(v) for v in energies]
    top = int(np.argmax(energies))
    out["neb_top_image"] = top
    if top in (0, len(images) - 1):
        out["note"] = (f"the CI-NEB maximum is at endpoint image {top}, so the band never "
                       f"climbed: there is no saddle between these two minima")
        return out
    barrier_neb = float(energies[top])

    saddle = attach(images[top].copy())
    control = DimerControl(initial_eigenmode_method="displacement",
                           displacement_method="vector", logfile=None,
                           dimer_separation=0.005, f_rot_min=0.10, f_rot_max=1.00,
                           max_num_rot=4, trial_angle=np.pi / 4)
    dimer = MinModeAtoms(saddle, control)
    seed = images[top].get_positions() - images[top - 1].get_positions()
    dimer.displace(displacement_vector=seed / np.linalg.norm(seed) * 0.02)
    translate = MinModeTranslate(dimer, logfile=None)
    translate.run(fmax=LOOSE_SADDLE_FMAX_EV_PER_ANGSTROM, steps=MAX_DIMER_STEPS)
    barrier_loose = float(saddle.get_potential_energy()) - e_reactant
    translate.run(fmax=float(job["saddle_fmax"]), steps=MAX_DIMER_STEPS)
    barrier = float(saddle.get_potential_energy()) - e_reactant
    out.update({
        "barrier_electronic_eV": barrier,
        "saddle_force_ladder_eV": [barrier_neb, barrier_loose, barrier],
        "saddle_residual_force": float(np.abs(saddle.get_forces()).max()),
        "saddle_C_O_angstrom": distance(saddle, c_tert, o_ester),
        "saddle_O_H_angstrom": distance(saddle, o_carbonyl, h_transfer),
        "saddle_C_H_angstrom": distance(saddle, c_beta, h_transfer),
        "saddle_C_C_angstrom": distance(saddle, c_tert, c_beta),
    })

    # ---- the two Hessians, and the conversion to an Arrhenius E_a -------------------
    cache = tempfile.mkdtemp(prefix="ei_vib_")
    try:
        vib_saddle = Vibrations(saddle, name=os.path.join(cache, "saddle"),
                                delta=float(job["fd_step"]))
        vib_saddle.run()
        freq_saddle = vib_saddle.get_frequencies()
        vib_reactant = Vibrations(reactant, name=os.path.join(cache, "reactant"),
                                  delta=float(job["fd_step"]))
        vib_reactant.run()
        freq_reactant = vib_reactant.get_frequencies()
        thermal = thermal_correction(freq_reactant, freq_saddle,
                                     float(job["temperature_K"]))
        imaginary = sorted((float(abs(z.imag)) for z in freq_saddle if abs(z.imag) > 1e-9),
                           reverse=True)
        out["saddle_imaginary_cm"] = imaginary
        out["reactant_imaginary_cm"] = sorted(
            (float(abs(z.imag)) for z in freq_reactant if abs(z.imag) > 1e-9), reverse=True)
        out.update(thermal)
        out["activation_energy_eV"] = barrier + thermal["correction_eV"]
        out["activation_energy_ladder_eV"] = [v + thermal["correction_eV"]
                                              for v in out["saddle_force_ladder_eV"]]

        # ---- the damped descent, both ways along the reaction-coordinate mode --------
        # There is no IRC anywhere in this lane, so this is hand-written: push the saddle
        # a short way along the largest imaginary eigenvector and relax. A saddle on the
        # wrong reaction fails here and nowhere else.
        dominant = int(np.argmax([abs(z.imag) for z in freq_saddle]))
        mode = vib_saddle.get_mode(dominant)
        mode = mode / np.linalg.norm(mode)
        descent = []
        for sign in (+1.0, -1.0):
            walker = attach(saddle.copy())
            walker.positions += sign * IRC_STEP_ANGSTROM * mode
            BFGS(walker, logfile=None).run(fmax=ENDPOINT_FMAX_EV_PER_ANGSTROM,
                                           steps=MAX_OPTIMISER_STEPS)
            c_o = distance(walker, c_tert, o_ester)
            o_h = distance(walker, o_carbonyl, h_transfer)
            if c_o <= ESTER_C_O_MAX:
                landed = "ester"
            elif c_o >= PRODUCT_C_O_MIN and o_h <= PRODUCT_O_H_MAX:
                landed = "alkene_plus_acid"
            else:
                landed = "neither"
            descent.append({
                "direction": "+mode" if sign > 0 else "-mode", "landed_on": landed,
                "energy_relative_to_reactant_eV":
                    float(walker.get_potential_energy()) - e_reactant,
                "C_O_angstrom": c_o, "O_H_angstrom": o_h,
                "C_C_angstrom": distance(walker, c_tert, c_beta),
                "C_H_angstrom": distance(walker, c_beta, h_transfer)})
        out["descent"] = descent
        out["descent_connects_ester_to_products"] = bool(
            {d["landed_on"] for d in descent} == {"ester", "alkene_plus_acid"})
    finally:
        shutil.rmtree(cache, ignore_errors=True)

    out.update({"energy_reactant_eV": e_reactant, "energy_product_eV": e_product,
                "energy_saddle_eV": float(saddle.get_potential_energy()), "ok": True})
    return out


def run_tier_out_of_process(kind: str, job: dict, interpreter: str) -> dict:
    """Run one tier under another interpreter -- this same file, with `--tier`.

    The two potentials do not live in the same environment: fairchem is in the uma env and
    xtb-python is in conda base, and neither will import in the other. Re-invoking this
    file rather than shipping a second copy of the recipe is what keeps the check leg an
    independent POTENTIAL rather than an independent implementation.
    """
    if not os.path.exists(interpreter):
        return {"ok": False, "method": kind, "note":
                f"the interpreter carrying this tier is missing: {interpreter}. Set "
                f"PHYSROUTE_XTB_PYTHON to one that has xtb-python installed"}
    environment = dict(os.environ)
    environment.pop("PYTHONPATH", None)
    environment.pop("PYTHONHOME", None)
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        proc = subprocess.run(
            [interpreter, "-B", os.path.abspath(__file__), "--tier", kind],
            input=json.dumps(job), capture_output=True, text=True, errors="replace",
            env=environment, timeout=float(job.get("tier_timeout_s", 600.0)))
    except subprocess.TimeoutExpired:
        return {"ok": False, "method": kind,
                "note": f"the {kind} tier exceeded its {job.get('tier_timeout_s', 600.0)} s budget"}
    bodies = [line[len(TIER_MARKER):] for line in proc.stdout.splitlines()
              if line.startswith(TIER_MARKER)]
    if len(bodies) != 1:
        tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-3:]
        return {"ok": False, "method": kind,
                "note": (f"the {kind} tier produced {len(bodies)} result lines under "
                         f"{interpreter}: " + " | ".join(tail))}
    try:
        return json.loads(bodies[0])
    except json.JSONDecodeError as exc:
        return {"ok": False, "method": kind, "note": f"the {kind} tier emitted bad JSON: {exc}"}


# --------------------------------------------------------------------------- the engine
def _refuse(gates, note, name="ei_elimination_activation_energy_eV"):
    emit({
        "ok": True,
        "engine_version": engine_version(),
        "observable": {"name": name, "value": None, "unit": "eV",
                       "uncertainty": not_established(
                           "the solver was not invoked, so there is nothing to bound")},
        "gates": gates,
        "diagnostics": {"solver_invoked": False, "refusal": note},
    })


def body() -> None:                                        # noqa: C901 - one linear recipe
    p = read_params()
    p.pop("__artifacts__", None)

    ester_code = int(round(p["ester_code"]))
    primary_code = int(round(p["primary_method_code"]))
    temperature = float(p["temperature_K"])
    charge = int(round(p["charge"]))
    solvent_code = int(round(p["implicit_solvent_code"]))
    heavy_ceiling = int(round(p["heavy_atom_ceiling"]))
    imaginary_floor = float(p["imaginary_mode_floor_cm"])
    agreement_tolerance = float(p["agreement_tolerance_eV"])
    method_tolerance = float(p["method_agreement_tolerance_eV"])
    ladder_tolerance = float(p["ladder_tolerance_eV"])

    envelope = []
    ester = ESTERS.get(ester_code)
    envelope.append(gate(
        "ester_is_in_the_declared_placement_set", "envelope", ester is not None,
        f"ester_code={ester_code}"
        + (f" = {ester['name']} ({ester['placement']}), one of {len(ESTERS)} placements in "
           f"workers/_ester_library.py" if ester else
           f" is not in the library, which carries {len(ESTERS)} placements on codes "
           f"0-{max(ESTERS)}. `python3 -c \"import _ester_library as e; "
           f"print(e.find('thiophene'))\"` from workers/ finds one; a new placement goes "
           f"in workers/_ester_library_extra.json, which is merged on import")))
    if ester is None:
        _refuse(envelope, "ester_code outside the declared placement set")
        return

    # The acid route is a DIFFERENT REACTION and is refused by name rather than answered
    # with the neutral number. A_AL1 at roughly stomach pH is protonation of the carbonyl,
    # heterolysis to a tert-butyl cation, and a solvated ionic saddle; it has an explicit
    # proton and an explicit solvent, and it has no six-centre ring at all. Under this
    # contract a named envelope refusal is an ordinary successful answer.
    envelope.append(gate(
        "no_explicit_charge_or_solvent_was_requested", "envelope",
        charge == 0 and solvent_code == 0,
        f"charge={charge:+d}, implicit_solvent_code={solvent_code}. This engine computes "
        f"the neutral gas-phase concerted six-centre Ei elimination, the route that opens "
        f"above about 210 C. The other degradation route for this linkage -- A_AL1 under "
        f"acid, protonation to a tert-butyl cation through a solvated ionic saddle -- is "
        f"a different reaction with a different rate law and a different saddle, and it "
        f"needs an explicit proton and an explicit solvent that are not here. Answering "
        f"it with the neutral barrier would be wrong by more than the whole ordering this "
        f"engine publishes"))
    if charge != 0 or solvent_code != 0:
        _refuse(envelope, "an explicit charge or solvent was requested, which is the acid route")
        return

    atoms, index, note = build_reactant(ester["smiles"], int(round(p["conformer_count"])),
                                        int(round(p["conformer_seed"])))
    envelope.append(gate(
        "the_linkage_bears_a_beta_hydrogen_on_a_tertiary_alkyl_ester", "envelope",
        atoms is not None,
        (f"{ester['name']} ({ester['smiles']}) closes a six-centre ring "
         f"C(=O)-O-C(t)-C(b)-H: carbonyl C {index['c_acyl']}, carbonyl O "
         f"{index['o_carbonyl']}, ester O {index['o_ester']}, tertiary C "
         f"{index['c_tert']}, {len(index['beta_hydrogens'])} candidate beta hydrogens"
         if atoms is not None else
         f"{ester['name']} ({ester['smiles']}): {note}. The Ei route needs a tertiary "
         f"alkyl ester with a beta hydrogen -- a primary or secondary ester such as ethyl "
         f"acetate has no such ring and eliminates by a different route at a different "
         f"temperature, so this engine refuses it rather than answering about the wrong "
         f"reaction")))
    if atoms is None:
        _refuse(envelope, "the molecule bears no tertiary alkyl ester with a beta hydrogen")
        return

    heavy = index["heavy_atoms"]
    envelope.append(gate(
        "heavy_atom_count_within_the_costed_ceiling", "envelope",
        heavy <= heavy_ceiling,
        f"{heavy} heavy atoms ({index['atom_count']} atoms in total) against a declared "
        f"ceiling of {heavy_ceiling}. The ceiling is a cost statement, not a physical one, "
        f"and it is a parameter: measured on this machine at 20 atoms, one placement is "
        f"20 s on GFN2-xTB and 7 minutes on UMA, of which about 60 % is the two "
        f"finite-difference Hessians -- 6N single points each, so the cost is linear in "
        f"atom count with a growing per-call term. Raise it and raise the lane's "
        f"--timeout with it"))
    if heavy > heavy_ceiling:
        _refuse(envelope, "the fragment is larger than the costed ceiling")
        return

    job = {
        "smiles": ester["smiles"],
        "conformer_count": int(round(p["conformer_count"])),
        "conformer_seed": int(round(p["conformer_seed"])),
        "neb_image_count": int(round(p["neb_image_count"])),
        "saddle_fmax": float(p["saddle_fmax_eV_per_angstrom"]),
        "fd_step": float(p["finite_difference_step_angstrom"]),
        "temperature_K": temperature,
        "tier_timeout_s": float(p["check_tier_timeout_s"]),
    }

    # Both tiers, always. The spread between them IS the published interval, so a run that
    # skips one has no measured uncertainty to publish -- which is a numerical gate, not a
    # silently narrower error bar.
    tiers = {}
    for code, kind in METHOD_KINDS.items():
        if kind == "uma":
            tiers[code] = run_tier(kind, job)
        else:
            tiers[code] = run_tier_out_of_process(kind, job, XTB_PYTHON)

    primary = tiers[primary_code]
    check_code = 1 - primary_code
    check = tiers[check_code]

    if not primary.get("ok"):
        gates = list(envelope) + [gate(
            "the_primary_tier_completed_its_saddle_search", "numerical", False,
            f"the {METHOD_NAMES[primary_code]} tier did not produce a saddle: "
            f"{primary.get('note') or 'no reason recorded'}")]
        _refuse(gates, "the primary tier produced no saddle")
        return

    activation_energy = float(primary["activation_energy_eV"])
    barrier = float(primary["barrier_electronic_eV"])
    ladder = [float(v) for v in primary["activation_energy_ladder_eV"]]
    ladder_labels = ["ci-neb climbing image",
                     f"dimer at fmax {LOOSE_SADDLE_FMAX_EV_PER_ANGSTROM} eV/A",
                     f"dimer at fmax {job['saddle_fmax']:g} eV/A"]
    ladder_unc = refinement_uncertainty(
        ladder, ladder_labels, "the predicted activation energy", value=activation_energy)
    ladder_width = float(max(ladder) - min(ladder))

    check_energy = float(check["activation_energy_eV"]) if check.get("ok") else None
    method_spread = (abs(activation_energy - check_energy)
                     if check_energy is not None else None)

    # THE PUBLISHED INTERVAL. Not the ladder -- see the header. The two tiers are two
    # independent potentials on the same reaction, and the width between them is the
    # honest statement of how well this quantity is known here.
    if check_energy is not None:
        low, high = sorted((activation_energy, check_energy))
        uncertainty = {
            "kind": "model_discrepancy_interval",
            "low": low, "high": high,
            "half_width": 0.5 * (high - low),
            "relative_half_width": (0.5 * (high - low) / abs(activation_energy)
                                    if activation_energy else None),
            "value_hint": activation_energy,
            "methods": [{"method": METHOD_NAMES[code],
                         "activation_energy_eV": (float(t["activation_energy_eV"])
                                                  if t.get("ok") else None),
                         "electronic_barrier_eV": (float(t["barrier_electronic_eV"])
                                                   if t.get("ok") else None),
                         "thermal_correction_eV": (float(t["correction_eV"])
                                                   if t.get("ok") else None)}
                        for code, t in sorted(tiers.items())],
            "basis": (
                f"the spread between two independent potentials -- "
                f"{METHOD_NAMES[primary_code]} and {METHOD_NAMES[check_code]} -- each run "
                f"through its own saddle search and its own finite-difference Hessian on "
                f"this placement. It is NOT a discretization interval: the saddle-force "
                f"ladder on this run spans {ladder_width:.4f} eV, and on the measured "
                f"anchor the three-tier spread is {ANCHOR_THREE_TIER_SPREAD_EV} eV while "
                f"the spread across three functionals at converged basis is "
                f"{ANCHOR_FUNCTIONAL_SPREAD_EV} eV, which is 3.6x the width of the "
                f"measured band itself. The numerics are not what bounds this number"),
        }
    else:
        uncertainty = not_established(
            f"the {METHOD_NAMES[check_code]} check tier did not run "
            f"({check.get('note') or 'no reason recorded'}), and the published interval "
            f"for this engine IS the spread between the two tiers. The saddle-force "
            f"ladder spans {ladder_width:.4f} eV and is published as a diagnostic, but it "
            f"measures the numerics and not the model error, which on the anchor is "
            f"{ANCHOR_THREE_TIER_SPREAD_EV} eV across three methods. Nothing measured on "
            f"this run bounds this value")

    band_low, band_high = MEASURED_BAND_EV
    band_mid = 0.5 * (band_low + band_high)
    anchored = bool(ester.get("anchored"))
    per_compound = ester.get("measured_activation_energy_eV")
    if activation_energy < band_low:
        deviation = activation_energy - band_low
    elif activation_energy > band_high:
        deviation = activation_energy - band_high
    else:
        deviation = 0.0

    # ---- gates ---------------------------------------------------------------------
    dominant_imaginary = (primary["saddle_imaginary_cm"][0]
                          if primary.get("saddle_imaginary_cm") else 0.0)
    above_floor = [v for v in primary.get("saddle_imaginary_cm", [])
                   if v >= imaginary_floor]
    below_floor = [v for v in primary.get("saddle_imaginary_cm", [])
                   if v < imaginary_floor]
    descent = primary.get("descent", [])
    landed = [d["landed_on"] for d in descent]

    gates = list(envelope) + [
        gate("the_saddle_has_exactly_one_imaginary_frequency", "physical",
             len(above_floor) == 1,
             f"the {METHOD_NAMES[primary_code]} saddle has {len(above_floor)} imaginary "
             f"mode(s) at or above {imaginary_floor:g}i cm^-1 "
             f"({[round(v, 1) for v in above_floor]}), and "
             f"{len(below_floor)} below it ({[round(v, 1) for v in below_floor]}). This "
             f"is written against a MAGNITUDE FLOOR and not against a count, and it has "
             f"to be: measured on the anchor, both cheap tiers show a spurious 9-45i "
             f"methyl torsion inside the finite-difference noise of a "
             f"{job['fd_step']:g} A displacement that B3LYP at the same displacement does "
             f"not. Counting nonzero imaginary entries would refuse a perfectly good "
             f"saddle. The entries below the floor are reported here rather than filtered "
             f"away; raise `finite_difference_step_angstrom` or lower "
             f"`imaginary_mode_floor_cm` to see them move"),
        gate("the_imaginary_mode_connects_the_ester_to_isobutylene_plus_acid", "physical",
             bool(primary.get("descent_connects_ester_to_products")),
             f"a damped descent {IRC_STEP_ANGSTROM} A along the {dominant_imaginary:.0f}i "
             f"cm^-1 mode, both ways, then relaxed: "
             + "; ".join(f"{d['direction']} -> {d['landed_on']} (C-O {d['C_O_angstrom']:.3f}, "
                         f"O-H {d['O_H_angstrom']:.3f}, C=C {d['C_C_angstrom']:.3f} A)"
                         for d in descent)
             + f". The two ends must be the ester on one side and the alkene plus the acid "
               f"on the other. There is no IRC anywhere in this lane, so this is "
               f"hand-written; it is also the only gate that catches a saddle on a "
               f"different reaction, which is the one failure the ordering does not "
               f"survive"),
        gate("the_saddle_lies_above_both_endpoints", "physical",
             barrier > 0.0 and barrier > float(primary["reaction_energy_eV"]),
             f"the saddle is {barrier:.4f} eV above the ester and "
             f"{barrier - float(primary['reaction_energy_eV']):.4f} eV above the "
             f"alkene-plus-acid complex, whose own energy is "
             f"{float(primary['reaction_energy_eV']):+.4f} eV. A 'saddle' below either "
             f"minimum is a point on a downhill path, not a transition state"),
        gate("the_endpoint_and_saddle_searches_converged", "numerical",
             (float(primary["reactant_residual_force"]) <= ENDPOINT_FMAX_EV_PER_ANGSTROM * 1.5
              and float(primary["product_residual_force"]) <= ENDPOINT_FMAX_EV_PER_ANGSTROM * 1.5
              and float(primary["saddle_residual_force"]) <= float(job["saddle_fmax"]) * 1.5),
             f"residual forces: reactant {primary['reactant_residual_force']:.4f}, product "
             f"{primary['product_residual_force']:.4f} eV/A against "
             f"{ENDPOINT_FMAX_EV_PER_ANGSTROM}; saddle "
             f"{primary['saddle_residual_force']:.4f} eV/A against "
             f"{job['saddle_fmax']:g}. The saddle criterion is the loose one on purpose: "
             f"a dimer polishes the minimum mode, not the gradient, and the anchor's "
             f"barrier moved {ladder_width:.4f} eV over the whole ladder"),
        gate("the_barrier_is_stable_across_the_refinement_ladder", "numerical",
             ladder_width <= ladder_tolerance,
             f"the predicted E_a across the saddle-force ladder is "
             f"{[round(v, 4) for v in ladder]} eV for "
             f"{ladder_labels}, a width of {ladder_width:.4f} eV against a declared "
             f"{ladder_tolerance:g} eV. This gate is here to establish that the numerics "
             f"are NOT the problem, and on the anchor it is worth under 0.03 eV against a "
             f"three-method spread of {ANCHOR_THREE_TIER_SPREAD_EV} eV. It is a "
             f"diagnostic, not the uncertainty; read the published interval for that"),
        gate("the_two_methods_agree_within_the_declared_tolerance", "numerical",
             method_spread is not None and method_spread <= method_tolerance,
             (f"{METHOD_NAMES[primary_code]} {activation_energy:.4f} eV against "
              f"{METHOD_NAMES[check_code]} {check_energy:.4f} eV, a spread of "
              f"{method_spread:.4f} eV against a declared {method_tolerance:g}. The "
              f"tolerance is set from the anchor, where three independent methods agree "
              f"to {ANCHOR_THREE_TIER_SPREAD_EV} eV; a placement whose two tiers disagree "
              f"by much more than that is outside the regime that agreement was measured "
              f"in, and its position in the ordering is not established"
              if check_energy is not None else
              f"the {METHOD_NAMES[check_code]} check tier did not run: "
              f"{check.get('note') or 'no reason recorded'}. The published interval for "
              f"this engine is the spread between the two tiers, so without it there is "
              f"no measured uncertainty and no independent confrontation -- which is a "
              f"numerical finding, not a narrower error bar")),
    ]

    # The §2.0 benchmark triplet. The first member declines by design and says so; the
    # other two fire only where a measurement exists.
    gates.append(reference_gate(
        "refinement_ladder_is_a_usable_error_estimate", ladder_unc,
        band_mid if anchored else None,
        "the measured gas-phase pyrolysis activation energy",
        value=activation_energy, reference_kind="external_benchmark"))

    if anchored:
        reference = float(per_compound) if per_compound is not None else band_mid
        window = agreement_tolerance
        gates.append({
            "name": "benchmark_tolerance_can_discriminate", "kind": "numerical",
            "status": "passed" if window <= 0.5 * abs(reference) else "warning",
            "detail": (
                f"the agreement window is +-{window:.4f} eV outside a measured band of "
                f"{band_low:.4f}-{band_high:.4f} eV, i.e. {100 * window / band_mid:.0f} % "
                f"of the quantity being measured, and this run differs from the nearer "
                f"band edge by {deviation:+.4f} eV. A window covering more than half the "
                f"quantity cannot distinguish a working method from a badly wrong one. "
                f"The deviation is published as its own secondary observable; read that "
                f"rather than the pass")})
        gates.append(gate(
            "agrees_with_the_measured_gas_phase_pyrolysis_activation_energy", "numerical",
            band_low - window <= activation_energy <= band_high + window,
            f"predicted E_a {activation_energy:.4f} eV at {temperature:.2f} K for "
            f"{ester['name']}, against a measured band of {band_low:.4f}-{band_high:.4f} "
            f"eV, so the pass window is [{band_low - window:.4f}, "
            f"{band_high + window:.4f}] eV and the deviation from the nearer edge is "
            f"{deviation:+.4f} eV"
            + (f". This compound has its own measurement, {reference:.4f} eV "
               f"({ester['source']}), and this run differs from it by "
               f"{activation_energy - reference:+.4f} eV"
               if per_compound is not None else
               f". This compound carries the band rather than a number of its own: "
               f"{ester['source']}")
            + f". Band: {MEASURED_BAND_SOURCE}"))
    else:
        gates.append({
            "name": "benchmark_tolerance_can_discriminate", "kind": "numerical",
            "status": "not_applicable",
            "detail": (f"{ester['name']} has no measured gas-phase pyrolysis E_a, so "
                       f"there is no agreement window whose discriminating power could be "
                       f"asked about")})
        gates.append({
            "name": "agrees_with_the_measured_gas_phase_pyrolysis_activation_energy",
            "kind": "numerical", "status": "not_applicable",
            "detail": (
                f"{ester['name']} is not in the family the anchor was measured on "
                f"({ester['placement']}; {ester['source']}). The measured band "
                f"{band_low:.4f}-{band_high:.4f} eV is for tert-butyl esters of saturated "
                f"aliphatic acids, and a conjugated or heteroaromatic acyl group changes "
                f"the carbonyl's basicity, which is one of the two bonds the six-centre "
                f"ring makes. Comparing this run to that band would certify the wrong "
                f"compound as correct, so there genuinely is no confrontation here and "
                f"`escalation_required` comes back True. That is the honest report for a "
                f"placement outside the table, and the reason the ORDERING rather than "
                f"the absolute is what this engine sells")})

    secondary = [
        {"name": "electronic_barrier_eV", "value": barrier, "unit": "eV"},
        {"name": "thermal_correction_to_arrhenius_eV",
         "value": float(primary["correction_eV"]), "unit": "eV"},
        {"name": "reaction_energy_eV", "value": float(primary["reaction_energy_eV"]),
         "unit": "eV"},
        {"name": "deviation_from_the_measured_band_eV",
         "value": (deviation if anchored else None), "unit": "eV"},
        {"name": "check_tier_activation_energy_eV", "value": check_energy, "unit": "eV"},
        {"name": "method_spread_eV", "value": method_spread, "unit": "eV"},
        # What S-1 needs to decide whether two placements are actually separated. It is the
        # larger of this run's own measured method spread and the anchor's three-tier
        # spread, because a placement ordering cannot resolve gaps below either.
        {"name": "minimum_resolvable_barrier_spread_eV",
         "value": max(ANCHOR_THREE_TIER_SPREAD_EV, method_spread or 0.0), "unit": "eV"},
        {"name": "saddle_force_ladder_width_eV", "value": ladder_width, "unit": "eV"},
        {"name": "dominant_imaginary_frequency_cm", "value": dominant_imaginary,
         "unit": "1/cm"},
        {"name": "largest_subthreshold_imaginary_frequency_cm",
         "value": (max(below_floor) if below_floor else 0.0), "unit": "1/cm"},
        {"name": "breaking_C_O_distance_angstrom",
         "value": float(primary["saddle_C_O_angstrom"]), "unit": "angstrom"},
        {"name": "forming_O_H_distance_angstrom",
         "value": float(primary["saddle_O_H_angstrom"]), "unit": "angstrom"},
        {"name": "forming_C_C_double_bond_angstrom",
         "value": float(primary["saddle_C_C_angstrom"]), "unit": "angstrom"},
        {"name": "saddle_residual_force_eV_per_angstrom",
         "value": float(primary["saddle_residual_force"]), "unit": "eV/angstrom"},
        # The ordering axis S-1 asks about, carried through so a study can rank on
        # placement without reading the library.
        {"name": "spacer_carbons_between_ester_and_conjugation",
         "value": (float(ester["spacer_carbons"])
                   if ester.get("spacer_carbons") is not None else None), "unit": "-"},
        {"name": "heavy_atom_count", "value": float(heavy), "unit": "-"},
    ]

    emit({
        "ok": True,
        "engine_version": primary.get("solver", engine_version()),
        "observable": {
            "name": "ei_elimination_activation_energy_eV",
            "value": activation_energy,
            "unit": "eV",
            "uncertainty": uncertainty,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": secondary,
            "solver_invoked": True,
            "solver": primary.get("solver", engine_version()),
            "primary_method": METHOD_NAMES[primary_code],
            "check_method": METHOD_NAMES[check_code],
            "ester": {"code": ester_code, "name": ester["name"],
                      "smiles": ester["smiles"], "placement": ester["placement"],
                      "anchored": anchored, "source": ester["source"]},
            "temperature_K": temperature,
            "measured_band_eV": [band_low, band_high],
            "measured_band_source": MEASURED_BAND_SOURCE,
            "measured_band_temperature_K": MEASURED_BAND_TEMPERATURE_K,
            # Published as a diagnostic on purpose: this is the number that says the
            # numerics are not what limits the answer.
            "saddle_force_ladder": ladder_unc,
            "anchor_three_tier_spread_eV": ANCHOR_THREE_TIER_SPREAD_EV,
            "anchor_functional_spread_eV": ANCHOR_FUNCTIONAL_SPREAD_EV,
            "tiers": {METHOD_NAMES[code]: t for code, t in sorted(tiers.items())},
        },
    })


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--tier":
        # Called by `run_tier_out_of_process` under a different interpreter. It writes its
        # own marker, never `__RESULT__`, so a tier can never be mistaken for an answer.
        _job = json.loads(sys.stdin.read() or "{}")
        try:
            _payload = run_tier(sys.argv[2], _job)
        except Exception as _exc:                        # noqa: BLE001
            _payload = {"ok": False, "method": sys.argv[2],
                        "note": f"{type(_exc).__name__}: {_exc}"}
        sys.stdout.write(TIER_MARKER + json.dumps(_payload, default=float) + "\n")
        sys.stdout.flush()
    else:
        guard_main(body)
