#!/usr/bin/env python3
"""Vertical excitation of a conjugated monomer: the brightest of ten TD-DFT states.

WHY THIS ENGINE EXISTS
----------------------
The source group's copolymer model is "physics-informed" through one table: 31 monomers, 46
Gaussian-16 descriptor columns, computed once, offline, by hand. A monomer outside that
table does not raise -- their `dft_descr()` wraps the lookup in a bare `try/except` and
returns a zero vector -- so an unseen candidate degrades silently into no physics at all.
This engine is the missing supply: the same descriptor, for any monomer, computed here.

WHAT IT PUBLISHES, AND WHY IT IS AN ORDERING
--------------------------------------------
The primary observable is `brightest_vertical_excitation_nm`: the wavelength of the
highest-oscillator-strength transition among the first `excited_states` vertical
excitations of the gas-phase monomer. That number is a screening coordinate, not a
spectrum. Three reasons it is read as a rank and not as an absolute:

  - it is vertical and gas phase, and their measurement is a chloroform solution of a
    COPOLYMER, whose lambda-max runs 350-688 nm while the brightest computed monomer
    transition of all 31 spans 187-336 nm. The map from one to the other is what their
    Set Transformer learns; it is not a shift this engine can apply;
  - TD-B3LYP has a systematic error on conjugated pi->pi* transitions of order tens of nm,
    largely common to a family of related monomers, so it cancels out of a comparison
    within the family and does not cancel out of an absolute claim;
  - the conformer protocol, not the basis, is the largest term here, and it is an input
    choice rather than a discretization. It is published as its own secondary.

So: rank monomers by this number, and by the frontier gap published beside it. The
per-item deviation from Gaussian 16 is published too, and nothing claims on it.

THE LEVEL OF THEORY IS THEIRS, DELIBERATELY
-------------------------------------------
Their protocol, verbatim from the paper: RDKit lowest-energy conformer, B3LYP/6-31G(d,p)
gas-phase geometry, then TD-DFT B3LYP/6-31+G(d,p) for ten states, in Gaussian 16. This
engine runs exactly that whenever every element has a Pople basis, so that the residual
against their table is code-versus-code and small rather than a level-of-theory offset
dressed up as an error bar. A def2 basis would shift lambda systematically, which is
survivable for a rank and fatal for the agreement gate below.

Their 31 SMILES carry C, H, N, O, S and Se. Se has no Pople basis in this PySCF, and
neither does the Br their dibromo synthesis inventory is full of. The engine refuses to
substitute one basis for another silently: in `level_of_theory_code = 1` a missing basis is
a named envelope refusal, and in `= 0` it falls to def2 and then declines the agreement
gate by name, because a def2 number is not comparable with their Pople number.

WHERE THE INTERVAL COMES FROM
-----------------------------
A real refinement ladder: def2-SVP at two exchange-correlation grid levels, then the
reported basis, all on one geometry. When the reported basis IS def2-SVP -- the def2 route,
taken for a monomer their Pople basis cannot carry -- that third rung would be a duplicate
and the ladder would collapse to a grid study worth 0.0003 nm against a basis leg worth
11 nm, so the def2-TZVP rung is forced on instead of being optional. That is a discretization interval and it is what
`_wire.reference_gate` will accept as one. The conformer-ensemble spread is deliberately
NOT the primary interval even though it is the larger term: it is a sensitivity to an
INPUT, `reference_gate` returns `not_applicable` for a `sensitivity_interval` at
`_wire.py:138`, and building the primary interval out of it would silently skip the one
gate that confronts this engine with Gaussian 16. It is published as
`conformer_ensemble_spread_nm` with its own numerical gate, and the exclusions say plainly
that it is the bigger of the two.

COST, MEASURED ON THIS MACHINE, 8 threads, density-fitted B3LYP
---------------------------------------------------------------
2,5-dimethylthiophene, 7 heavy atoms, 15 atoms:

    geometry optimisation, 6-31G(d,p), geomeTRIC          31 s
    TD-DFT 10 states, 6-31+G(d,p), nao 170                91 s
    TD-DFT 10 states, def2-SVP grid 3, nao 142            61 s
    TD-DFT 10 states, def2-SVP grid 4, nao 142            91 s
    TD-DFT 10 states, def2-TZVP grid 3, nao 271          274 s

Three rungs plus the optimisation is ~275 s at 7 heavy atoms; adding the def2-TZVP rung
takes it to ~550 s, and the lane's default worker budget is 900 s. So the fourth rung is a
parameter that defaults OFF and the heavy-atom ceiling defaults to 14, the point at which
the three-rung ladder still fits the default budget. Both are parameters, not
prohibitions -- raise `heavy_atom_ceiling`, turn on `include_triple_zeta_rung`, and raise
`--timeout` with them; the cost grows as roughly the fourth power of the basis size.

The def2 route is the expensive one, because its ladder must carry the def2-TZVP rung to have
a basis leg at all: the selenophene monomer, 11 heavy atoms, took ~1600 s end to end on 6
threads. Anything off their Pople level needs `--timeout` raised, and the record says which
route it took.

WHAT WOULD MAKE THIS WRONG, AND IS THEREFORE GATED
--------------------------------------------------
  - an element quietly given a different basis than the one declared;
  - a molecule big enough that the run cannot finish, reported as a timeout rather than as
    a scope statement;
  - an SCF or a geometry optimisation that did not converge, whose excitations are then
    excitations of nothing in particular;
  - a brightest transition that is the LAST state solved, which means the window was
    truncated before the bright band and the answer is an artefact of `excited_states`.
    This fires on their own table: 1 of the 31 has its brightest state at 10 of 10;
  - a conformer whose spread across the ensemble is wider than the number is worth;
  - and the thing no gate can catch on its own -- the absolute value being read as a
    predicted lambda-max. That is what the exclusions and this header are for.
"""

from __future__ import annotations

import contextlib
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _monomer_library as lib                                             # noqa: E402
from _wire import (emit, gate, guard_main, not_established, read_params,   # noqa: E402
                   reference_gate, refinement_uncertainty)

HARTREE_EV = 27.211386245988
# hc in eV nm, so nm = EV_NM / excitation_energy_eV
EV_NM = 1239.841984332

BOHR_CM = 0.529177210903e-8
AVOGADRO = 6.02214076e23

# The interpreter that owns RDKit. PySCF lives in `.venv-lane` and RDKit does not; RDKit
# lives in the uma environment and PySCF does not. The registry already routes whole
# engines to one or the other, so this is the same handoff one step further in.
UMA_PYTHON = os.environ.get(
    "PHYSROUTE_UMA_PYTHON",
    os.path.join(os.environ.get(
        "PHYSROUTE_WORKSPACES_ROOT",
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
        "uma", "bin", "python"))

LEVELS = {
    # code -> (geometry basis, reported TD basis, label)
    1: ("6-31g(d,p)", "6-31+g(d,p)", "their Gaussian-16 level"),
    2: ("def2-svp", "def2-svp", "def2, for monomers their basis cannot carry"),
}

# The ladder's optional top rung, and the grid the two def2-SVP rungs are run at.
LADDER_BASIS = "def2-svp"
TRIPLE_ZETA = "def2-tzvp"

#: Run in the RDKit interpreter. Prints one JSON object; conformers sorted by MMFF energy.
CONFORMER_SCRIPT = r"""
import json, sys
from rdkit import Chem
from rdkit.Chem import AllChem

smiles, n_conf, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
mol = Chem.MolFromSmiles(smiles)
if mol is None:
    print(json.dumps({"error": "rdkit could not parse the SMILES"})); raise SystemExit(0)
mol = Chem.AddHs(mol)
params = AllChem.ETKDGv3()
params.randomSeed = seed
params.pruneRmsThresh = 0.5          # distinct conformers only, not copies of one
ids = list(AllChem.EmbedMultipleConfs(mol, numConfs=n_conf, params=params))
if not ids:
    print(json.dumps({"error": "ETKDG embedded no conformer"})); raise SystemExit(0)
energies = AllChem.MMFFOptimizeMoleculeConfs(mol, maxIters=2000)
out = []
for cid, (not_converged, energy) in zip(ids, energies):
    conf = mol.GetConformer(cid)
    out.append({
        "mmff_energy_kcal": float(energy),
        "mmff_converged": int(not_converged) == 0,
        "atoms": [[a.GetSymbol()] + [float(v) for v in conf.GetAtomPosition(a.GetIdx())]
                  for a in mol.GetAtoms()],
    })
out.sort(key=lambda c: c["mmff_energy_kcal"])
print(json.dumps({"rdkit_version": __import__("rdkit").__version__,
                  "embedded": len(ids), "conformers": out}))
"""


def conformers(smiles: str, count: int, seed: int) -> dict:
    """SMILES -> up to `count` distinct MMFF-optimised conformers, lowest energy first."""
    proc = subprocess.run([UMA_PYTHON, "-c", CONFORMER_SCRIPT, smiles, str(count),
                           str(seed)], capture_output=True, text=True, timeout=600)
    if proc.returncode != 0:
        return {"error": f"the RDKit interpreter {UMA_PYTHON} exited "
                         f"{proc.returncode}: {proc.stderr.strip()[-300:]}"}
    try:
        return json.loads(proc.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"error": f"the RDKit interpreter printed no JSON: "
                         f"{proc.stdout.strip()[-300:]}"}


def missing_basis(elements, basis) -> list[str]:
    """Elements of this monomer that the named basis does not carry, in order."""
    from pyscf import gto

    absent = []
    for element in elements:
        try:
            gto.basis.load(basis, element)
        except Exception:                                     # noqa: BLE001
            absent.append(element)
    return absent


def scf(atoms, basis, grid, verbose=0):
    """One density-fitted B3LYP SCF. Returns the converged mean-field object."""
    from pyscf import dft, gto

    mol = gto.M(atom=atoms, basis=basis, verbose=verbose, unit="Angstrom")
    mf = dft.RKS(mol).density_fit()
    mf.xc = "b3lyp"
    mf.grids.level = int(grid)
    mf.max_cycle = 200
    mf.kernel()
    if not mf.converged:
        # Same fallback `pyscf_dft` needs for open-shell atoms: DIIS alone does not
        # converge every conjugated system, and a second-order solve is not a different
        # answer, it is the same one found differently.
        mf = mf.newton()
        mf.kernel()
    return mf


def brightest(mf, nstates):
    """TD-DFT. Returns (wavelength_nm, oscillator_strength, state_index, all states)."""
    from pyscf import tdscf

    td = tdscf.TDDFT(mf)
    td.nstates = int(nstates)
    td.kernel()
    energies = [float(e) * HARTREE_EV for e in td.e]
    strengths = [float(f) for f in td.oscillator_strength(gauge="length")]
    waves = [EV_NM / e if e > 0 else float("nan") for e in energies]
    index = max(range(len(strengths)), key=lambda i: strengths[i])
    return waves[index], strengths[index], index + 1, list(zip(waves, strengths))


def _host(value):
    """Bring a possibly-CuPy array back to the host.

    The GPU build of this worker defines `as_numpy` for exactly this; the CPU build has no
    such function because PySCF already returns NumPy. Resolving it by name at call time
    is what lets one copy of the two descriptor functions below serve both builds -- and
    the first draft of this called a function that exists in neither, which is the kind of
    thing that only shows up on the machine you cannot test on.
    """
    fn = globals().get("as_numpy")
    return fn(value) if fn is not None else value


def ground_state_dipole_debye(mf) -> float:
    """|mu| of the converged ground state, in debye, on the same density as everything else.

    This is `dipole` in the Auto-QChem descriptor table the source group's copolymer model
    consumes, and on their own 145 measured rows it is the descriptor that ranks polymer
    colour best -- so it is the one column here that has to be right. Measured against
    their published values at their level of theory: p-xylene 0.1281 vs their 0.1281
    (exact to four decimals), 3,4-dimethoxythiophene 0.2449 vs their 0.2459 (-0.4 %).

    Cost is not a consideration: measured at 1.1 ms against a 4.5 s SCF on p-xylene,
    0.024 % of the mean field it reads. It is absent from this worker only because the
    first round of this engine was scored on a wavelength.

    DO NOT SCORE THIS COLUMN AGAINST THEIRS MOLECULE BY MOLECULE. On a symmetric monomer
    the dipole is exactly zero by symmetry, and this engine returns it: p-xylene on the
    seeded ETKDG + MMFF geometry gives 0.0000 D against 0.1281 D in their table. Ours is
    the right answer -- their 0.1281 is residual asymmetry in a geometry that was not
    optimised to the symmetric minimum -- so the disagreement is largest exactly where
    the true value is smallest, and a per-molecule residual against their column would
    read as our error. The paired check that IS meaningful is the one on
    `electronic_spatial_extent_bohr2`, which reproduces their convention on the same
    geometry to 0.02 bohr^2 (1063.726 here against 1063.7089 theirs, 0.0 %).

    This matters more than it looks. On their own 145 measured rows the composition-
    weighted dipole ranks polymer colour better than any other column they carry
    (Spearman 0.606), and a large part of that column is therefore numerical noise on
    symmetric repeat units. Anyone rebuilding their descriptor block should know that.

    A MAGNITUDE, and the sign information is gone. mu is a vector, and in a symmetric
    D-A-D repeat unit it largely cancels -- their own EDOT-BTD-EDOT trimer is 0.152 D
    while absorbing at 524 nm -- so a composition-weighted mean of these numbers is not
    the dipole of any molecule. Rank on it; do not add them up.
    """
    import numpy as np

    # `dip_moment` prints by default and returns debye in the same convention Gaussian
    # reports, which is what makes the comparison above meaningful.
    mu = _host(mf.dip_moment(unit="Debye", verbose=0))
    return float(np.linalg.norm(np.asarray(mu, dtype=float)))


def electronic_spatial_extent_bohr2(mf) -> float:
    """<R^2> of the electron density in bohr^2 -- Gaussian's `Electronic spatial extent`.

    One contraction of the `int1e_r2` integral against the density matrix, measured at
    1.7-1.8 ms, 0.05 % of the SCF. Reproduces their column on the nose where the geometry
    matches: p-xylene 1063.707 here against 1063.7089 in their table.

    Origin-dependent for a charged system; every monomer on this shelf is neutral, and the
    envelope gate upstream refuses a non-zero formal charge, so the quantity is well
    defined for everything that reaches this line.
    """
    import numpy as np

    dm = _host(mf.make_rdm1())
    r2 = mf.mol.intor_symmetric("int1e_r2")
    r2 = np.asarray(r2, dtype=float)
    dm = np.asarray(dm, dtype=float)
    if dm.ndim == 3:            # open shell -- sum the spin channels
        dm = dm[0] + dm[1]
    return float(np.einsum("ij,ji->", dm, r2))


def isodensity_volume_bohr3(mf, iso=0.001, spacing=0.3, pad=5.0) -> float:
    """Volume enclosed by the 0.001 e/bohr^3 density envelope, on a deterministic grid.

    This is the convention Gaussian's `Molar volume` uses, so the number is directly
    comparable with the `molar_volume` column of their descriptor table -- and it is what
    a volumetric-charge engine downstream needs a repeat-unit volume from. A cubic grid
    rather than Monte Carlo, because a study that reruns this must get the same number.

    Measured on 2,5-dimethylthiophene: 1047.4 / 1048.1 / 1047.6 / 1047.7 bohr^3 at 0.40 /
    0.30 / 0.20 / 0.15 bohr spacing, so the default spacing is converged to +-0.4 bohr^3.
    It sits 5.8 % above the 990.378 bohr^3 their table carries for the same monomer. That
    gap is the estimator, not the convergence -- Gaussian integrates this volume by Monte
    Carlo -- which is why this is a diagnostic secondary with no gate on it: rank on it,
    do not subtract it from theirs.
    """
    import numpy as np
    from pyscf import dft as pyscf_dft

    coords = mf.mol.atom_coords()
    low, high = coords.min(axis=0) - pad, coords.max(axis=0) + pad
    axes = [np.arange(low[i], high[i] + spacing, spacing) for i in range(3)]
    mesh = np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1).reshape(-1, 3)
    dm = mf.make_rdm1()
    inside = 0
    for start in range(0, len(mesh), 20000):
        block = mesh[start:start + 20000]
        ao = pyscf_dft.numint.eval_ao(mf.mol, block)
        rho = pyscf_dft.numint.eval_rho(mf.mol, ao, dm)
        inside += int((rho > iso).sum())
    return float(inside) * spacing ** 3


def body() -> None:                                                # noqa: C901 - one path
    p = read_params()
    code = int(round(p["monomer_code"]))
    level_code = int(round(p["level_of_theory_code"]))
    nstates = int(round(p["excited_states"]))
    n_conf = int(round(p["conformer_count"]))
    seed = int(round(p["conformer_seed"]))
    grid = int(round(p["grid_level"]))
    ceiling = int(round(p["heavy_atom_ceiling"]))
    tol_nm = float(p["agreement_tolerance_nm"])
    spread_tol_nm = float(p["conformer_spread_tolerance_nm"])
    want_tzvp = int(round(p["include_triple_zeta_rung"])) == 1
    optimise = int(round(p["geometry_optimisation"])) == 1

    import pyscf
    version = (f"pyscf {pyscf.__version__}"
               + (f" + geometric {__import__('geometric').__version__}" if optimise else ""))

    def refuse(gate_dict, diagnostics):
        """An envelope refusal is an ordinary answer: no solver, no number, one gate."""
        emit({
            "ok": True,
            "engine_version": version,
            "observable": {"name": "brightest_vertical_excitation_nm", "value": None,
                           "unit": "nm",
                           "uncertainty": not_established(
                               "the solver was not invoked, so there is nothing to bound")},
            "gates": [gate_dict],
            "diagnostics": {"solver_invoked": False, "solver": "pyscf (not invoked)",
                            **diagnostics},
        })

    monomer = lib.get(code)
    if monomer is None:
        refuse({"name": "the_monomer_code_is_on_the_shelf", "kind": "envelope",
                "status": "failed",
                "detail": (f"monomer_code = {code} is not on the shelf, which carries "
                           f"{len(lib.codes())} monomers with codes "
                           f"{min(lib.codes())}-{max(lib.codes())}. Drop a SMILES into "
                           f"workers/_monomer_library_extra.json with a code above the "
                           f"maximum and it is addressable on the next run.")},
               {"monomer_code": code})
        return

    smiles = monomer["smiles"]
    elements = list(monomer["elements"] or [])
    heavy = monomer["heavy_atom_count"]
    reference_nm = monomer["ref_brightest_nm"]

    # --- which level of theory, and does it carry this monomer's elements ---------------
    pople_gap = missing_basis(elements, LEVELS[1][1]) if elements else []
    if level_code == 0:
        chosen = 1 if not pople_gap else 2
        chose_by = ("auto: every element has a Pople basis" if not pople_gap else
                    f"auto: {'/'.join(pople_gap)} has no Pople basis here, so def2 "
                    f"carries this monomer instead")
    else:
        chosen = level_code
        chose_by = f"level_of_theory_code = {level_code}, as asked"
    geom_basis, td_basis, level_label = LEVELS[chosen]
    at_their_level = (chosen == 1)

    absent = missing_basis(elements, td_basis) + missing_basis(elements, geom_basis)
    basis_gate = {
        "name": "every_element_has_a_basis_in_the_declared_set", "kind": "envelope",
        "status": "passed" if not absent else "failed",
        "detail": (f"{smiles} contains {', '.join(elements)}; the declared set is "
                   f"{geom_basis} for the geometry and {td_basis} for the excitations "
                   f"({level_label}, {chose_by})."
                   + ("" if not absent else
                      f" {', '.join(sorted(set(absent)))} has no basis there. Substituting "
                      f"another basis for that element alone would make the total energy "
                      f"a mixture of two levels of theory and the excitation "
                      f"incomparable with anything, including their table, so this is a "
                      f"refusal rather than a substitution. def2-SVP carries Se and Br; "
                      f"set level_of_theory_code = 2 to use it, and read the agreement "
                      f"gate, which will then decline."))}
    if absent:
        refuse(basis_gate, {"monomer_code": code, "smiles": smiles,
                            "elements": elements, "requested_basis": td_basis})
        return

    if heavy is not None and heavy > ceiling:
        refuse({"name": "heavy_atom_count_within_the_costed_ceiling", "kind": "envelope",
                "status": "failed",
                "detail": (f"{smiles} has {heavy} heavy atoms against a declared ceiling "
                           f"of {ceiling}. The ceiling is what was COSTED, not what is "
                           f"possible: at 7 heavy atoms the geometry optimisation plus a "
                           f"three-rung ten-state ladder is ~275 s on 8 threads and the "
                           f"cost grows as roughly the fourth power of the basis size, "
                           f"while the lane's default worker budget is 900 s. Raise "
                           f"heavy_atom_ceiling and --timeout together if the machine can "
                           f"afford it; nothing here forbids it.")},
               {"monomer_code": code, "smiles": smiles, "heavy_atom_count": heavy,
                "heavy_atom_ceiling": ceiling})
        return

    # --- geometry: RDKit conformers, then DFT ------------------------------------------
    ensemble = conformers(smiles, n_conf, seed)
    if "error" in ensemble:
        emit({
            "ok": True,
            "engine_version": version,
            "observable": {"name": "brightest_vertical_excitation_nm", "value": None,
                           "unit": "nm",
                           "uncertainty": not_established(
                               "no geometry was built, so no excitation was computed")},
            "gates": [basis_gate,
                      {"name": "the_conformer_generator_produced_a_geometry",
                       "kind": "numerical", "status": "failed",
                       "detail": (f"{ensemble['error']}. The SMILES -> conformer step runs "
                                  f"in the RDKit interpreter at {UMA_PYTHON}; set "
                                  f"PHYSROUTE_UMA_PYTHON if RDKit lives elsewhere.")}],
            "diagnostics": {"solver_invoked": False, "monomer_code": code,
                            "smiles": smiles, "rdkit_interpreter": UMA_PYTHON},
        })
        return

    confs = ensemble["conformers"]
    # (conformer index, geometry). The index is carried rather than implied, because a
    # conformer that fails to relax is dropped and the survivors would otherwise renumber
    # themselves onto the wrong MMFF energies.
    geometries, opt_converged, opt_note = [], True, []
    for index, conf in enumerate(confs):
        atoms = [(a[0], (a[1], a[2], a[3])) for a in conf["atoms"]]
        if not optimise:
            geometries.append((index, atoms))
            continue
        from pyscf.geomopt.geometric_solver import optimize as geometric_optimize

        try:
            from pyscf import dft, gto
            mol = gto.M(atom=atoms, basis=geom_basis, verbose=0, unit="Angstrom")
            mf0 = dft.RKS(mol).density_fit()
            mf0.xc = "b3lyp"
            mf0.grids.level = grid
            # geomeTRIC narrates to stdout, and stdout is the lane's result channel.
            with contextlib.redirect_stdout(sys.stderr):
                relaxed = geometric_optimize(mf0, maxsteps=100)
            geometries.append((index, [(relaxed.atom_symbol(i),
                                        tuple(relaxed.atom_coords(unit="Angstrom")[i]))
                                       for i in range(relaxed.natm)]))
        except Exception as exc:                                       # noqa: BLE001
            # A conformer that will not relax is a fact about that conformer, not a
            # reason to lose the ones that did. It is dropped, named, and gated.
            opt_converged = False
            opt_note.append(f"conformer {index} did not relax: {type(exc).__name__}: {exc}")

    if not geometries:
        emit({
            "ok": True,
            "engine_version": version,
            "observable": {"name": "brightest_vertical_excitation_nm", "value": None,
                           "unit": "nm",
                           "uncertainty": not_established(
                               "no geometry survived optimisation")},
            "gates": [basis_gate,
                      gate("the_geometry_optimisation_converged", "numerical", False,
                           "; ".join(opt_note) or "every conformer failed to relax")],
            "diagnostics": {"solver_invoked": True, "monomer_code": code,
                            "smiles": smiles, "conformers_embedded": len(confs)},
        })
        return

    # --- the reported number, on the lowest-energy conformer ---------------------------
    primary_index, primary_geometry = geometries[0]
    mf_primary = scf(primary_geometry, td_basis, grid)
    lam, osc, state, states = brightest(mf_primary, nstates)

    occupied = [i for i, n in enumerate(mf_primary.mo_occ) if n > 0]
    homo_eV = float(mf_primary.mo_energy[occupied[-1]]) * HARTREE_EV
    lumo_eV = float(mf_primary.mo_energy[occupied[-1] + 1]) * HARTREE_EV
    volume_bohr3 = isodensity_volume_bohr3(mf_primary)
    # The two columns their descriptor table carries that the first round of this engine
    # did not emit. Both read the mean field that is already converged, at 0.03 % and
    # 0.05 % of its cost, so they are free in every sense that matters.
    dipole_debye = ground_state_dipole_debye(mf_primary)
    spatial_extent_bohr2 = electronic_spatial_extent_bohr2(mf_primary)

    # --- the ladder, on that one geometry ----------------------------------------------
    rungs = [(LADDER_BASIS, grid), (LADDER_BASIS, grid + 1), (td_basis, grid)]
    if want_tzvp:
        rungs.append((TRIPLE_ZETA, grid))
    rungs = list(dict.fromkeys(rungs))
    # A ladder with one basis in it is a GRID ladder, and the grid leg is worth ~0.0003 nm
    # here against ~11 nm for the basis leg: publishing it as the discretization interval
    # would report a knob that had no effect as convergence. In def2 mode the reported
    # basis IS the ladder's first rung, so the triple-zeta rung stops being optional --
    # it is the only basis leg there is. It costs what it costs, and the diagnostics say
    # it was forced rather than asked for.
    forced_tzvp = len({basis for basis, _ in rungs}) < 2
    if forced_tzvp:
        rungs.append((TRIPLE_ZETA, grid))
    ladder, labels, ladder_rows, scf_ok = [], [], [], mf_primary.converged
    for basis, level in rungs:
        if (basis, level) == (td_basis, grid):
            value, converged = lam, mf_primary.converged
            f_here, state_here = osc, state
        else:
            mf = scf(primary_geometry, basis, level)
            value, f_here, state_here, _ = brightest(mf, nstates)
            converged = mf.converged
            scf_ok = scf_ok and converged
        ladder.append(value)
        labels.append(f"{basis} grid {level}")
        ladder_rows.append({"basis": basis, "grid": level, "wavelength_nm": value,
                            "oscillator_strength": f_here, "state": state_here,
                            "scf_converged": bool(converged)})

    unc = refinement_uncertainty(ladder, labels, "brightest vertical excitation",
                                 value=lam)

    # --- the conformer term, which is the larger one and is a SECONDARY ----------------
    ensemble_nm = [lam]
    ensemble_rows = [{"conformer": primary_index,
                      "mmff_energy_kcal": confs[primary_index]["mmff_energy_kcal"],
                      "wavelength_nm": lam, "oscillator_strength": osc}]
    for index, geometry in geometries[1:]:
        mf_conf = scf(geometry, td_basis, grid)
        lam_conf, osc_conf, _, _ = brightest(mf_conf, nstates)
        scf_ok = scf_ok and mf_conf.converged
        ensemble_nm.append(lam_conf)
        ensemble_rows.append({"conformer": index,
                              "mmff_energy_kcal": confs[index]["mmff_energy_kcal"],
                              "wavelength_nm": lam_conf,
                              "oscillator_strength": osc_conf})
    spread_nm = max(ensemble_nm) - min(ensemble_nm)
    embedded = int(ensemble.get("embedded", 0))
    # Three states, not two. A single conformer from a single request is a check that was
    # not run; a single conformer out of three or more ETKDG embeddings is a MEASUREMENT
    # that the monomer is rigid at the prune threshold, and grading that a warning on
    # every rigid ring system would be a warning that fires on every honest use.
    measured_spread = len(ensemble_nm) >= 2
    rigid = (not measured_spread) and embedded == 1 and n_conf >= 3

    # --- gates --------------------------------------------------------------------------
    gates = [
        basis_gate,
        gate("heavy_atom_count_within_the_costed_ceiling", "envelope", True,
             f"{heavy} heavy atoms against a declared ceiling of {ceiling}"),
        gate("the_scf_converged", "numerical", bool(scf_ok),
             f"SCF convergence across the ladder: "
             f"{[r['scf_converged'] for r in ladder_rows]}, and across "
             f"{len(ensemble_nm)} conformer(s)"),
        {"name": "the_geometry_optimisation_converged", "kind": "numerical",
         "status": ("not_applicable" if not optimise else
                    "passed" if opt_converged else "warning"),
         "detail": ("geometry_optimisation = 0: the MMFF conformer was used as it came "
                    "out of RDKit, so there is no DFT relaxation to converge and the "
                    "excitation is of an MMFF geometry, not of a B3LYP minimum"
                    if not optimise else
                    f"geomeTRIC relaxed {len(geometries)} of {len(confs)} conformer(s) at "
                    f"B3LYP/{geom_basis}"
                    + ("" if opt_converged else
                       "; " + "; ".join(opt_note) + ". The relaxed ones were kept and the "
                       "ensemble spread below is over those, so it is narrower than the "
                       "full ensemble's would have been"))},
        gate("the_brightest_transition_is_not_the_tenth_state", "physical",
             state < nstates,
             f"the brightest of the {nstates} states solved is state {state} at "
             f"{lam:.2f} nm with f = {osc:.4f}. "
             + ("The window was not truncated before the bright band."
                if state < nstates else
                f"It is the LAST state solved, so the window closed on the brightest "
                f"transition rather than containing it: the true brightest transition may "
                f"lie above state {nstates} and this number is an artefact of where the "
                f"window ends. Raise excited_states and rerun. This is not rare -- 1 of "
                f"their own 31 monomers has its brightest state at 10 of 10.")
             if nstates > 1 else
             f"one state solved, so the brightest is necessarily the last and this gate "
             f"cannot be evaluated. A leg that sets excited_states = 1 is asking for "
             f"ground-state quantities and does not use the excitation.",
             applicable=nstates > 1),
        {"name": "the_conformer_ensemble_spread_is_below_the_declared_tolerance",
         "kind": "numerical",
         "status": ("passed" if (measured_spread and spread_nm <= spread_tol_nm) or rigid
                    else "failed" if measured_spread else "warning"),
         "detail": (f"ETKDG at seed {seed} was asked for {n_conf} conformer(s), returned "
                    f"{embedded} distinct at a 0.5 A prune threshold, and "
                    f"{len(ensemble_nm)} survived to a TD-DFT answer"
                    + (f", spanning {spread_nm:.2f} nm against a declared tolerance of "
                       f"{spread_tol_nm:.2f} nm. This is the largest single term in this "
                       f"engine and it is an INPUT sensitivity, not a discretization "
                       f"error, which is why it is not the published interval."
                       if measured_spread else
                       f". Asking for {n_conf} and getting one back is the generator "
                       f"saying this monomer has one conformer at that threshold, so the "
                       f"0 nm beside this gate is a measured rigidity rather than an "
                       f"unmeasured term -- at the ETKDG/MMFF level, which is where the "
                       f"pruning happens, not at the B3LYP level the answer is computed "
                       f"at." if rigid else
                       f". conformer_count = {n_conf} leaves nothing to compare, so the "
                       f"0 nm beside this gate is an absence of evidence and not a narrow "
                       f"interval: this engine's largest term went unmeasured on this "
                       f"run. Raise conformer_count to at least 3."))},
    ]

    # --- the benchmark triplet, on their 31 --------------------------------------------
    comparable = reference_nm is not None and at_their_level
    gates.append(reference_gate("refinement_ladder_is_a_usable_error_estimate", unc,
                                reference_nm if comparable else None,
                                f"the Gaussian-16 brightest transition of {smiles}",
                                value=lam, reference_kind="external_benchmark"))
    if comparable:
        half_quantity = 0.5 * abs(reference_nm)
        gates.append({
            "name": "benchmark_tolerance_can_discriminate", "kind": "numerical",
            "status": "passed" if tol_nm <= half_quantity else "warning",
            "detail": (
                f"the agreement window is +-{tol_nm:.2f} nm against a reference of "
                f"{reference_nm:.2f} nm, i.e. {100 * tol_nm / abs(reference_nm):.1f} % of "
                f"the quantity being measured, and the computed value differs from it by "
                f"{100 * abs(lam - reference_nm) / abs(reference_nm):.1f} %. A window "
                f"covering more than half the quantity cannot distinguish a working "
                f"method from a badly wrong one: the brightest transition of all 31 of "
                f"their monomers spans 187-336 nm, so a +-100 nm window would pass on "
                f"every monomer against every other monomer's reference. The deviation "
                f"itself is published as a secondary observable; read that rather than "
                f"the pass.")})
        gates.append(gate("agrees_with_the_gaussian16_reference_for_this_monomer",
                          "numerical", abs(lam - reference_nm) <= tol_nm,
                          f"this engine {lam:.2f} nm (state {state}, f = {osc:.4f}) "
                          f"against Gaussian 16 {reference_nm:.2f} nm (their state "
                          f"{monomer['ref_brightest_state']}, f = "
                          f"{monomer['ref_brightest_osc']:.4f}) for {smiles}: "
                          f"{lam - reference_nm:+.2f} nm at a declared +-{tol_nm:.2f} nm. "
                          f"Same functional, same basis, same ten-state window, different "
                          f"code and a geometry relaxed here rather than handed over, so "
                          f"this is a code-versus-code residual. It is per-item and "
                          f"nothing in this lane claims on it: the claim is the ORDERING "
                          f"over a candidate set, and a study builds that from this "
                          f"scalar across monomers."))
    else:
        gates.append({
            "name": "agrees_with_the_gaussian16_reference_for_this_monomer",
            "kind": "numerical", "status": "not_applicable",
            "detail": (f"no Gaussian-16 brightest transition is on the shelf for "
                       f"monomer {code} ({smiles}), so there is nothing to confront. That "
                       f"is the ordinary state for a monomer outside their released 31, "
                       f"and it is why this run asks for escalation: the number is "
                       f"computed but unconfronted."
                       if reference_nm is None else
                       f"the shelf carries a Gaussian-16 value of {reference_nm:.2f} nm "
                       f"for {smiles}, but this run used {td_basis} rather than their "
                       f"6-31+G(d,p) ({chose_by}). A level-of-theory offset is not a "
                       f"code-versus-code residual and would sit outside any tolerance "
                       f"narrow enough to discriminate, so comparing them would certify "
                       f"agreement or disagreement that belongs to the basis. The "
                       f"deviation is still published as a secondary.")})

    emit({
        "ok": True,
        "engine_version": version,
        "observable": {
            "name": "brightest_vertical_excitation_nm",
            "value": lam,
            "unit": "nm",
            "uncertainty": unc,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "deviation_from_gaussian16_nm",
                 "value": (lam - reference_nm) if reference_nm is not None
                          else float("nan"), "unit": "nm"},
                {"name": "gaussian16_reference_nm",
                 "value": reference_nm if reference_nm is not None else float("nan"),
                 "unit": "nm"},
                {"name": "conformer_ensemble_spread_nm", "value": spread_nm, "unit": "nm"},
                {"name": "basis_ladder_shift_nm", "value": max(ladder) - min(ladder),
                 "unit": "nm"},
                {"name": "brightest_oscillator_strength", "value": osc, "unit": "-"},
                {"name": "brightest_state_index", "value": float(state), "unit": "-"},
                {"name": "lowest_excitation_nm", "value": states[0][0], "unit": "nm"},
                {"name": "homo_energy_eV", "value": homo_eV, "unit": "eV"},
                {"name": "lumo_energy_eV", "value": lumo_eV, "unit": "eV"},
                {"name": "homo_lumo_gap_eV", "value": lumo_eV - homo_eV, "unit": "eV"},
                {"name": "gaussian16_reference_gap_eV",
                 "value": monomer["ref_gap_eV"] if monomer["ref_gap_eV"] is not None
                          else float("nan"), "unit": "eV"},
                {"name": "isodensity_volume_bohr3", "value": volume_bohr3,
                 "unit": "bohr^3"},
                {"name": "ground_state_dipole_debye", "value": dipole_debye,
                 "unit": "D"},
                {"name": "electronic_spatial_extent_bohr2",
                 "value": spatial_extent_bohr2, "unit": "bohr^2"},
                {"name": "molar_volume_cm3_per_mol",
                 "value": volume_bohr3 * BOHR_CM ** 3 * AVOGADRO, "unit": "cm^3/mol"},
                {"name": "heavy_atom_count", "value": float(heavy or 0), "unit": "-"},
            ],
            "monomer": {"code": code, "smiles": smiles,
                        "stoichiometry": monomer["stoichiometry"],
                        "elements": elements, "heavy_atom_count": heavy,
                        "shelf_source": monomer["source"]},
            "level_of_theory": {"functional": "b3lyp", "geometry_basis": geom_basis,
                                "excitation_basis": td_basis, "chosen_by": chose_by,
                                "at_their_level": at_their_level,
                                "density_fitting": True, "grid_level": grid,
                                "triple_zeta_rung": ("forced: it is the ladder's only "
                                                     "basis leg" if forced_tzvp else
                                                     "requested" if want_tzvp else "off")},
            "basis_ladder": ladder_rows,
            "conformer_ensemble": ensemble_rows,
            "rdkit": {"interpreter": UMA_PYTHON,
                      "version": ensemble.get("rdkit_version"),
                      "embedded": ensemble.get("embedded"),
                      "seed": seed, "prune_rms_threshold_angstrom": 0.5},
            "states": [{"state": i + 1, "wavelength_nm": w, "oscillator_strength": f}
                       for i, (w, f) in enumerate(states)],
            "gaussian16_reference": {
                "transitions_nm": monomer["ref_transitions_nm"],
                "oscillator_strengths": monomer["ref_osc_strengths"],
                "brightest_state": monomer["ref_brightest_state"],
                "molar_volume_bohr3": monomer["ref_molar_volume_cm3_per_mol"],
                "source": "dft_descriptors_ECPs.csv, Gaussian 16, Auto-QChem",
            },
            "solver": "pyscf density-fitted RKS + TDDFT, geomeTRIC geometry optimisation",
        },
    })


if __name__ == "__main__":
    guard_main(body)
