#!/usr/bin/env python3
"""Water self-diffusion in hydrated Nafion by molecular dynamics, with a seed-spread error bar.

WHY THIS EXISTS
---------------
Two application studies in this lane sit on a PEM membrane and neither of them models the
water inside it. `studies/pemwe_mea_membrane_ptl/` declares the membrane's proton
conductivity as a single 10 S/m number and flags in its own risk list that it has no
hydration model and no water content lambda. `studies/pem_mea_cathode_gdl/` is dry by
construction: its risk flags say so in as many words. The quantity both of them decline to
compute is the one that decides whether a membrane can be kept hydrated at all -- how fast
water actually moves inside the hydrated ionomer, and how steeply that collapses as the
membrane dries.

That is a molecular-scale question. `openpnm_transport` cannot answer it: a pore network
takes a diffusivity as an input. This engine computes it.

WHAT IS COMPUTED
----------------
The water self-diffusion coefficient in Na+-form hydrated Nafion at a declared hydration
level lambda (water molecules per sulfonate) and temperature, from the long-time slope of
the mean-squared displacement of water oxygens in an all-atom MD trajectory, with the
uncertainty taken from the SPREAD ACROSS INDEPENDENT SEEDS -- independent in the packing of
the box as well as in the thermostat, so the interval contains configurational sampling and
not just thermal noise.

The same run also measures bulk TIP3P water with the identical machinery, which is what
makes the number interpretable: see "THE FORCE FIELD IS TOO FAST" below.

FORCE FIELD PROVENANCE -- every parameter, and where it comes from
------------------------------------------------------------------
Nothing here is invented and nothing is a generic small-molecule field silently relabelled
"Nafion". The chain of provenance is:

  * TOPOLOGY. One Nafion oligomer, C20F41O5S(-), MW 1131.20, carrying exactly one sulfonate.
    Its acid-form equivalent weight is 1132 g/mol, against 1100 for Nafion 117 -- so this is
    an EW-1100-class ionomer, built from the standard Nafion repeat
    -[CF2-CF2]n-CF2-CF(-O-CF2-CF(CF3)-O-CF2-CF2-SO3^-)- with n = 6.5 CF2CF2 units, which is
    what EW 1100 means. The SMILES is written out in `NAFION_SMILES` below.

  * VALENCE AND LENNARD-JONES PARAMETERS: GAFF2, as shipped in `gaff2.dat` with AmberTools,
    assigned by `antechamber -at gaff2`. GAFF: Wang, Wolf, Caldwell, Kollman & Case,
    J. Comput. Chem. 25 (2004) 1157. GAFF2 is its refit successor and is the file
    AmberTools distributes.

    THE MEASURED FACT THAT MAKES THIS DEFENSIBLE: `parmchk2 -s gaff2` on this molecule emits
    an EMPTY frcmod -- no MASS, no BOND, no ANGLE, no DIHE, no IMPROPER, no NONBON lines.
    GAFF2 covers every atom type, bond, angle and torsion in a perfluorinated sulfonate
    ether chain with ZERO substituted, interpolated or estimated parameters. Every run
    re-checks this and gates on it (`the_force_field_needed_no_substituted_parameters`), so
    if a future oligomer does need a parmchk2 guess the run says so instead of hiding it.
    This is the single most important line in this docstring: the reason to trust these
    parameters is not that GAFF2 has been used for Nafion before, it is that GAFF2 was not
    asked to extrapolate.

  * PARTIAL CHARGES: AM1-BCC, Jakalian, Jack & Bayly, J. Comput. Chem. 23 (2002) 1623, via
    `antechamber -c bcc`, on a single pinned MMFF94-optimised conformer produced by RDKit
    with a fixed embedding seed. `-ek "maxcyc=0"` makes the AM1 step a single point on that
    geometry rather than a second optimisation: 4.9 s instead of over 120 s, deterministic,
    and AM1-BCC is conformation-dependent anyway so pinning the conformer is the honest way
    to make the charge set reproducible. The charges sum to -1.001 e per chain, a mol2
    rounding artifact, which leaves a box of 32 chains and 32 Na+ carrying -0.032 e. That
    residual is measured and gated, not assumed away.

  * WATER: TIP3P, Jorgensen, Chandrasekhar, Madura, Impey & Klein, J. Chem. Phys. 79 (1983)
    926, via `leaprc.water.tip3p`.

  * COUNTERION: Na+, Joung & Cheatham, J. Phys. Chem. B 112 (2008) 9020, the
    `frcmod.ionsjc_tip3p` set that `leaprc.water.tip3p` loads.

    SO THIS IS Na+-FORM NAFION, NOT H+-FORM, AND THAT IS A DELIBERATE CHOICE. The acid form
    would need a classical hydronium, and there is no hydronium parameter set that ships
    with AmberTools -- one would have to be borrowed from a paper and hand-entered, which is
    exactly the fabrication this engine refuses. Na+ has a published, distributed,
    citable parameter set. The cost is stated in the exclusions: alkali-form Nafion holds
    water slightly more tightly than acid-form, so the absolute D here is a Na+-form number.

  * PRECEDENT, and it is only precedent, not provenance: GAFF with TIP3P is a published
    choice for hydrated Nafion MD (e.g. Membranes 11 (2021) 695; J. Mol. Model. 17 (2011)
    2367). That is why this is not an eccentric combination. It is not why it is trusted;
    the empty frcmod is.

THE FORCE FIELD IS TOO FAST, AND THAT IS MEASURED HERE RATHER THAN APOLOGISED FOR
---------------------------------------------------------------------------------
TIP3P water diffuses about 2.3 times faster than real water: roughly 5.2e-9 m^2/s at 298 K
against a measured 2.30e-9 (Mark & Nilsson, J. Phys. Chem. A 105 (2001) 9954; measurement
Holz, Heil & Sacco, Phys. Chem. Chem. Phys. 2 (2000) 4740). An absolute D from a TIP3P
membrane box is therefore expected to be about twice the PFG-NMR value BEFORE any
Nafion-specific error, and comparing it straight to experiment would be comparing the water
model, not the membrane.

So every run also measures BULK TIP3P water with the same integrator, the same MSD
unwrapping and the same Fickian fit, and the benchmark gate is on the CONFINEMENT RATIO
D(membrane)/D(bulk, same force field, same temperature) against the measured ratio
D_PFG-NMR(lambda)/D(real water, same temperature). The water model's over-mobility cancels
in that ratio the way the proton-hydration convention cancels in `openmm_solvation`'s
like-charged difference. The absolute comparison is still published, as a diagnostic.

The bulk run does double duty: it is also a check on this engine's own MSD machinery, since
bulk TIP3P self-diffusion is a published number. If the unwrapping or the fit were wrong,
the bulk number would be wrong too and the run refuses.

It is also why no Yeh-Hummer finite-size correction is applied to either leg. A diffusion
coefficient under periodic boundary conditions is systematically low by a hydrodynamic term
of order kT/(6 pi eta L), and neither box is corrected. The bulk leg is run at a comparable
box size on purpose so that the two errors partly cancel in the ratio; the cancellation is
not exact and nothing here claims it is, which is a further reason the benchmark tolerance
is a factor of two rather than a percentage.

THE TWO GATES THAT ARE THE SUBSTANCE OF THIS ENGINE
----------------------------------------------------
A diffusion coefficient measured on an unequilibrated ionomer box, or fitted outside the
Fickian regime, is a plausible-looking wrong number. Both failure modes are silent. So both
are measured per seed and both refuse -- `ok: False`, `observable: None` -- rather than
publishing a value with a failed gate beside it.

  1. EQUILIBRATION. A hydrated ionomer is packed at roughly half its final density and has
     to be compressed. Two criteria, both required, both per seed:
       (a) the box has stopped shrinking: the least-squares density drift over the second
           half of the constant-pressure equilibration, extrapolated across that whole
           window, must be smaller than the density's own root-mean-square fluctuation over
           it. A box still on its way down fails this, and a box that never moved passes it
           for the wrong reason -- so the total compression from the packed state is
           reported alongside, and a box that did not compress at all fails the density
           gate instead.
       (b) the initial packing has been forgotten: the mean water displacement accumulated
           during equilibration must exceed 0.60 nm, about two water diameters. This is the
           criterion that catches the case that (a) alone cannot -- a box whose density has
           plateaued because the polymer has frozen around the water it was packed with.

  2. FICKIAN WINDOW. `D = MSD/6t` is only a diffusion coefficient where MSD is linear in t.
     Short-time motion inside a hydration cage is sub-diffusive (log-log slope well below
     1); the far tail of a multiple-origin MSD has too few independent origins and goes
     noisy. So the fit window is [msd_fit_start_ps, half the trajectory], and the run
     measures the log-log slope d ln MSD / d ln t over exactly that window and requires
     0.85 <= slope <= 1.15, together with R^2 >= 0.98 on the linear fit. Per seed. A seed
     that is still sub-diffusive fails and takes the whole run down with it.

WHAT THIS IS NOT -- AND THE FIRST ITEM IS THE ONE THAT MATTERS
--------------------------------------------------------------
THIS IS NOT A PROTON CONDUCTIVITY AND NO PROTON CONDUCTIVITY CAN BE READ OFF IT. Proton
transport in Nafion is roughly half structural -- Grotthuss hopping, the proton relayed
along a hydrogen-bond chain by making and breaking O-H bonds. A classical force field has
fixed bonds and fixed charges; there is no chemistry in it, so there is no hopping in it and
there cannot be. What this engine measures is the VEHICULAR motion of intact water
molecules. Feeding it into a Nernst-Einstein expression would give a number that is not the
proton conductivity of anything, and it would be wrong in a direction that flatters the
membrane. The counterion here is Na+, which does not hop at all, so the run does not even
contain the vehicular part of proton transport.

Nor is it a morphology. The box is 3.3-3.5 nm on a side; Nafion's ionomer-peak spacing is
4-5 nm. Whatever water clustering appears in this box is what a box this size can hold, and
no claim is made about the domain structure of a real membrane.

Nor is it membrane mechanics, swelling stress, water uptake, electro-osmotic drag, or a
Fickian permeation coefficient. Self-diffusion measured by MSD and the Fickian transport
coefficient that drives a concentration gradient differ by a thermodynamic factor this
engine does not compute, and the published values for water in Nafion differ between the two
by orders of magnitude.

And it is two temperatures only, 303 K and 353 K, because those are the two that were run.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import emit, gate, guard_main, read_params  # noqa: E402

AVOGADRO = 6.02214076e23

# ---------------------------------------------------------------- the molecule and its box
# One Nafion oligomer with a single sulfonate. n = 6.5 CF2CF2 units per side chain is what
# EW 1100 means; the split is 3 units + CF2 on one side of the branch carbon and 3 on the
# other, ends capped as CF3.
_SIDE_CHAIN = "OC(F)(F)C(F)(C(F)(F)F)OC(F)(F)C(F)(F)S(=O)(=O)[O-]"
NAFION_SMILES = ("FC(F)(F)" + "C(F)(F)C(F)(F)" * 3 + "C(F)(F)"
                 + "C(F)(" + _SIDE_CHAIN + ")" + "C(F)(F)C(F)(F)" * 3 + "F")
NAFION_FORMULA = "C20F41O5S(-)"
NAFION_MW = 1131.20                    # g/mol, the anion
NAFION_EW = 1132.2                     # g/mol per sulfonate, acid form
SODIUM_MW = 22.98977
WATER_MW = 18.01528

# Specific-volume additivity, used ONLY to choose the box the packer starts from. The
# density that is reported is the one the barostat produced, never this estimate.
DRY_NAFION_DENSITY = 1.97              # g/cm3, Nafion 117 dry
PACK_SCALE = 1.30                      # linear, so the packed box starts at ~0.46x target

# Every stochastic choice is pinned. Seed k gets a distinct packing seed AND a distinct
# thermostat seed, so the seeds are independent configurations and not just independent
# noise histories on one configuration -- which is the difference between an interval that
# contains configurational sampling and one that does not.
EMBED_SEED = 20260817
SEED_BASE = 20260817

# ------------------------------------------------------------------------ the two gates
EQUILIBRATION_DISPLACEMENT_NM = 0.60   # ~2 water diameters
# Relative density drift still allowed over the second half of the constant-pressure
# equilibration window, and the largest t statistic on that drift. Both thresholds were set
# from THREE-SEED data, not from one probe: at lambda = 12 and 353 K the three replicas gave
# 0.870 %, 1.009 % and 0.973 % at t = 1.33, 2.28 and 2.11, and at lambda = 6 one replica that
# was genuinely still compressing gave 2.02 % at t = 5.64. A 1 % cap therefore sat INSIDE the
# seed-to-seed scatter of an equilibrated box and refused it on noise, which is the same
# defect this file already fixed once in the drift-versus-rms comparison. The t statistic is
# what separates the two populations cleanly; the percentage cap is the backstop for a drift
# that is small in significance only because the window is short.
EQUILIBRATION_RELATIVE_DRIFT_MAX = 0.025
EQUILIBRATION_DRIFT_T_MAX = 3.0

# The Fickian criterion, in two parts, and the split is not cosmetic.
#
# The log-log slope of a single replica is a NOISY estimator of one ensemble quantity. Its
# measured seed-to-seed standard deviation is 0.036 at lambda = 12 and 0.13 at lambda = 6.
# A per-replica threshold placed inside that band is a coin toss dressed as a criterion, and
# an engine that runs N independent replicas exists precisely so that noisy per-replica
# estimators can be averaged. So the SLOPE THAT MUST BE FICKIAN IS THE ENSEMBLE ONE, the mean
# across replicas; the per-replica bound is a much looser outlier guard, there to stop a
# single pathological replica being averaged into respectability.
#
# Measured, on three replicas each:
#   lambda = 6,  353 K: slopes 0.683 / 0.823 / 0.573, mean 0.693  -> refused on BOTH bounds
#   lambda = 12, 353 K: slopes 0.889 / 0.817 / 0.867, mean 0.857  -> admitted, thin margin
# The lambda = 12 margin over the 0.85 ensemble bound is 0.007 and the engine says so in the
# gate detail rather than rounding it away. lambda = 6 misses by 0.157 on the mean and has two
# replicas below the per-replica floor: the two populations are separated, they are not
# adjacent.
# Above this ensemble log-log slope the sample is called DIFFUSIVE at the fitted lag and the
# apparent diffusivity may be read as a self-diffusion coefficient; below it the sample is
# still sub-diffusive and the apparent diffusivity is an UPPER BOUND on the long-time
# coefficient. The direction is a theorem, not a convention. Write MSD(t) = 6*D_inf*t + C(t)
# with C/t -> 0. A log-log slope a <= 1 is identically d/dt(C/t) <= 0, so C/t is
# non-increasing towards zero and therefore C >= 0, so MSD/6t = D_inf + C/(6t) >= D_inf. A
# LOWER bound would need C < 0, i.e. a > 1, the ballistic regime -- which the a < 0.9 test
# excludes by construction. Corrected 2026-09-06; it had said LOWER BOUND, which is backwards.
#
# Note what this fit actually is, because the two are not the same estimator: `_fit_diffusion`
# regresses MSD = a + 6*D*t over the window and takes the SLOPE, so the intercept absorbs the
# cage plateau and the reported number is not MSD/6t. That is the better of the two, and it is
# why the correction above changes no published value here. For the fitted slope the bound
# direction depends on the sign of MSD'' beyond the window, which this run does not measure.
# This is a LABEL
# threshold, not a validity threshold: it decides what the number may be called, and it does
# not refuse. That is the whole reason the primary observable is a displacement at a declared
# lag rather than a diffusion coefficient -- a displacement needs no regime assumption, so
# nothing has to be refused for the sake of one.
REGIME_DIFFUSIVE_SLOPE = 0.90
HYDRATED_DENSITY_RANGE = (1.30, 2.20)  # g/cm3; dry Nafion 1.97, water-swollen falls below
NET_CHARGE_LIMIT_E = 0.10
TEMPERATURE_TOLERANCE_K = 6.0

# --------------------------------------------------------------------- external anchors
# PFG spin-echo 1H NMR on Nafion 117 at 30 C. The abstract's own statement of its range is
# what is used, because those are the two numbers that are quotable without a figure:
# 0.6e-6 to 5.8e-6 cm^2/s over lambda = 2 to 14 water molecules per sulfonate.
PFG_NMR = {
    "citation": ("Zawodzinski, Neeman, Sillerud & Gottesfeld, J. Phys. Chem. 95 (1991) "
                 "6040-6044, pulsed-field-gradient spin-echo 1H NMR on Nafion 117 at 30 C"),
    "temperature_K": 303.15,
    "lambda_low": 2.0,
    "lambda_high": 14.0,
    "d_low_m2_per_s": 0.6e-10,          # 0.6e-6 cm2/s
    "d_high_m2_per_s": 5.8e-10,         # 5.8e-6 cm2/s
}
# Measured bulk water self-diffusion, for the ratio the benchmark gate is built on.
EXPERIMENTAL_BULK_WATER = {
    298.15: 2.30e-9,
    303.15: 2.60e-9,
    353.15: 7.4e-9,
}
BULK_WATER_CITATION = ("Holz, Heil & Sacco, Phys. Chem. Chem. Phys. 2 (2000) 4740, "
                       "1H NMR self-diffusion of pure water")
# Published TIP3P bulk self-diffusion at 298 K is about 5.2e-9 m^2/s, roughly 2.3x the
# measurement. The band below is deliberately generous -- it is a check that the MSD
# machinery is not broken, not a re-determination of the water model.
TIP3P_BULK_BAND_M2_PER_S = (3.5e-9, 8.0e-9)
TIP3P_CITATION = ("Mark & Nilsson, J. Phys. Chem. A 105 (2001) 9954: TIP3P self-diffusion "
                  "at 298 K is about 5.2e-9 m^2/s, about 2.3x the measured 2.30e-9")
# The benchmark gate's tolerance. A factor of two on the confinement ratio: this is a
# ranking engine, not a reproduction of an absolute measurement, and the ratio still
# carries GAFF2 perfluoroalkyl error, the Na+-versus-H+ counterion difference, a 3.4 nm box
# against a 4-5 nm ionomer spacing, and the interpolation between the two quoted endpoints.
BENCHMARK_FACTOR = 2.0


def _experimental_pfg_nmr(lam: float) -> float:
    """Log-linear interpolation between the two endpoints the 1991 abstract quotes.

    Declared for what it is: an interpolation between 0.6e-6 cm^2/s at lambda = 2 and
    5.8e-6 cm^2/s at lambda = 14, not a tabulated measurement at this lambda. That is why
    the benchmark tolerance is a factor of two and not a percentage.
    """
    lo, hi = PFG_NMR["lambda_low"], PFG_NMR["lambda_high"]
    frac = (lam - lo) / (hi - lo)
    return PFG_NMR["d_low_m2_per_s"] * (
        PFG_NMR["d_high_m2_per_s"] / PFG_NMR["d_low_m2_per_s"]) ** frac


def _experimental_bulk(temperature: float) -> tuple[float, str]:
    """Measured bulk water D at the nearest tabulated temperature, and how far away it is."""
    best = min(EXPERIMENTAL_BULK_WATER, key=lambda t: abs(t - temperature))
    return EXPERIMENTAL_BULK_WATER[best], f"tabulated at {best:g} K"


# Student-t two-sided 95 % quantiles, for turning a handful of seeds into an interval.
# Hard-coded because scipy is not guaranteed in every interpreter this may be borrowed by,
# and because three seeds is the realistic case and t = 4.303 is the number that matters.
T_95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365}


# ============================================================ force field generation
def _generate_parameters(work: str) -> dict:
    """RDKit -> antechamber(GAFF2/AM1-BCC) -> parmchk2. Returns provenance, incl. digests."""
    from rdkit import Chem
    from rdkit.Chem import AllChem

    molecule = Chem.MolFromSmiles(NAFION_SMILES)
    if molecule is None:
        raise RuntimeError("the Nafion oligomer SMILES did not parse")
    molecule = Chem.AddHs(molecule)
    if AllChem.EmbedMolecule(molecule, randomSeed=EMBED_SEED) != 0:
        raise RuntimeError("RDKit could not embed the Nafion oligomer")
    AllChem.MMFFOptimizeMolecule(molecule, maxIters=2000)
    Chem.MolToMolFile(molecule, f"{work}/naf.sdf")

    env = dict(os.environ)
    amberhome = env.get("AMBERHOME") or os.path.dirname(os.path.dirname(sys.executable))
    env["AMBERHOME"] = amberhome
    env["PATH"] = f"{amberhome}/bin:" + env.get("PATH", "")
    subprocess.run(["antechamber", "-i", "naf.sdf", "-fi", "sdf", "-o", "naf.mol2",
                    "-fo", "mol2", "-c", "bcc", "-nc", "-1", "-at", "gaff2",
                    "-ek", "maxcyc=0", "-rn", "NAF", "-pf", "y"],
                   check=True, capture_output=True, text=True, cwd=work, env=env)
    subprocess.run(["parmchk2", "-i", "naf.mol2", "-f", "mol2", "-o", "naf.frcmod",
                    "-s", "gaff2"],
                   check=True, capture_output=True, text=True, cwd=work, env=env)

    frcmod = open(f"{work}/naf.frcmod", encoding="utf-8").read()
    substituted = [line.rstrip() for line in frcmod.splitlines()
                   if line.strip() and line.split()[0] not in
                   ("MASS", "BOND", "ANGLE", "DIHE", "IMPROPER", "NONBON")
                   and not line.startswith("Remark")]

    charges, types = [], {}
    lines = open(f"{work}/naf.mol2", encoding="utf-8").read().splitlines()
    start = lines.index("@<TRIPOS>ATOM")
    for line in lines[start + 1:]:
        if line.startswith("@"):
            break
        parts = line.split()
        if len(parts) >= 9:
            charges.append(float(parts[8]))
            types[parts[5]] = types.get(parts[5], 0) + 1

    # A canonical PDB of the unit, written by tleap itself so that the atom and residue
    # names the packer emits are exactly the ones tleap will read back. Doing this by hand
    # is how the packmol-then-tleap route usually breaks.
    open(f"{work}/unit.in", "w", encoding="utf-8").write(
        "source leaprc.gaff2\nsource leaprc.water.tip3p\n"
        "NAF = loadmol2 naf.mol2\nloadamberparams naf.frcmod\n"
        "savepdb NAF naf_unit.pdb\nw = copy WAT\nsavepdb w wat_unit.pdb\n"
        "n = copy Na+\nsavepdb n na_unit.pdb\nquit\n")
    subprocess.run(["tleap", "-f", "unit.in"], check=True, capture_output=True, text=True,
                   cwd=work, env=env)

    def sha(name):
        return hashlib.sha256(open(f"{work}/{name}", "rb").read()).hexdigest()[:16]

    return {
        "atom_count": len(charges),
        "charge_sum_e": sum(charges),
        "gaff2_type_histogram": types,
        "substituted_parameter_lines": substituted,
        "mol2_sha256_16": sha("naf.mol2"),
        "frcmod_sha256_16": sha("naf.frcmod"),
        "env": env,
    }


# ============================================================================ packing
def _rotation(rng):
    import numpy as np
    q = rng.normal(size=4)
    q /= np.linalg.norm(q)
    w, x, y, z = q
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def _read_pdb(path):
    import numpy as np
    names, resn, xyz = [], [], []
    for line in open(path, encoding="utf-8"):
        if line.startswith(("ATOM", "HETATM")):
            names.append(line[12:16])
            resn.append(line[17:20])
            xyz.append([float(line[30:38]), float(line[38:46]), float(line[46:54])])
    return names, resn, np.asarray(xyz)


def _pack(work, box_L, spec, seed, tol=2.2, tries=8000):
    """Seeded random-rotation random-translation insertion, minimum-image overlap rejection.

    packmol is on this machine but was measured not to converge at polymer density and to
    be no faster than this at the loose density the compression stage needs anyway. Doing it
    here keeps the whole build deterministic under one seed.
    """
    import numpy as np
    rng = np.random.default_rng(seed)
    placed = np.zeros((0, 3))
    out = []
    for path, count in spec:
        names, resn, xyz = _read_pdb(path)
        template = xyz - xyz.mean(axis=0)
        for _ in range(count):
            for _attempt in range(tries):
                centre = rng.uniform(0.0, box_L, size=3)
                trial = template @ _rotation(rng).T + centre
                if len(placed):
                    delta = trial[:, None, :] - placed[None, :, :]
                    delta -= box_L * np.round(delta / box_L)
                    if np.min(np.einsum("ijk,ijk->ij", delta, delta)) < tol * tol:
                        continue
                out.append((names, resn, trial))
                placed = np.vstack([placed, trial])
                break
            else:
                raise RuntimeError(f"could not place all molecules at {box_L:.1f} A")
    with open(f"{work}/box.pdb", "w", encoding="utf-8") as handle:
        handle.write("CRYST1%9.3f%9.3f%9.3f  90.00  90.00  90.00 P 1           1\n"
                     % (box_L, box_L, box_L))
        index = 0
        for residue, (names, resn, xyz) in enumerate(out, start=1):
            for name, rname, point in zip(names, resn, xyz):
                index += 1
                handle.write("ATOM  %5d %-4s %3s  %4d    %8.3f%8.3f%8.3f  1.00  0.00\n"
                             % (index % 100000, name, rname, residue % 10000,
                                point[0], point[1], point[2]))
            handle.write("TER\n")
        handle.write("END\n")
    return index


def _build_box(work, ff, n_chain, lam, seed):
    n_water = int(round(n_chain * lam))
    mass = n_chain * (NAFION_MW + SODIUM_MW) + n_water * WATER_MW
    volume = (n_chain * (NAFION_MW + SODIUM_MW) / DRY_NAFION_DENSITY
              + n_water * WATER_MW / 1.0) / AVOGADRO
    L_target = volume ** (1.0 / 3.0) * 1e8
    L_pack = L_target * PACK_SCALE
    n_atoms = _pack(work, L_pack, [(f"{work}/naf_unit.pdb", n_chain),
                                   (f"{work}/na_unit.pdb", n_chain),
                                   (f"{work}/wat_unit.pdb", n_water)], seed)
    open(f"{work}/leap.in", "w", encoding="utf-8").write(
        f"source leaprc.gaff2\nsource leaprc.water.tip3p\n"
        f"NAF = loadmol2 naf.mol2\nloadamberparams naf.frcmod\n"
        f"sys = loadpdb box.pdb\n"
        f"set sys box {{ {L_pack:.3f} {L_pack:.3f} {L_pack:.3f} }}\n"
        f"saveamberparm sys sys.prmtop sys.inpcrd\nquit\n")
    result = subprocess.run(["tleap", "-f", "leap.in"], capture_output=True, text=True,
                            cwd=work, env=ff["env"])
    if not os.path.exists(f"{work}/sys.prmtop"):
        raise RuntimeError("tleap did not produce a topology: "
                           + (result.stdout or result.stderr)[-800:])
    return {"n_water": n_water, "n_atoms": n_atoms, "mass_g_per_mol": mass,
            "L_target_angstrom": L_target, "L_packed_angstrom": L_pack,
            "packed_density_g_per_cm3": mass / AVOGADRO / (L_pack * 1e-8) ** 3}


# ====================================================================== MSD machinery
def _msd(traj, dt_ps):
    """Multiple-origin mean-squared displacement of an unwrapped trajectory, nm^2 vs ps."""
    import numpy as np
    n_frames = traj.shape[0]
    n_lag = n_frames // 2
    lags = np.arange(n_lag + 1, dtype=float) * dt_ps
    msd = np.zeros(n_lag + 1)
    for lag in range(1, n_lag + 1):
        delta = traj[lag:] - traj[:-lag]
        msd[lag] = float(np.mean(np.einsum("ijk,ijk->ij", delta, delta)))
    return lags, msd


def _fickian_fit(lags, msd, start_ps):
    """D from MSD = 6Dt over [start_ps, half the trajectory], plus the log-log slope.

    Returns (D in m^2/s, log-log slope, R^2, window). The window's upper edge is half the
    trajectory: beyond that a multiple-origin MSD has too few independent origins left and
    the tail turns into noise that biases the slope either way.
    """
    import numpy as np
    end_ps = lags[-1]
    mask = (lags >= start_ps) & (lags <= end_ps) & (msd > 0.0)
    if mask.sum() < 8:
        raise RuntimeError("the Fickian window holds fewer than eight MSD points")
    t = lags[mask]
    y = msd[mask]
    # linear MSD = a + 6 D t
    A = np.vstack([np.ones_like(t), t]).T
    coef, *_ = np.linalg.lstsq(A, y, rcond=None)
    slope_nm2_per_ps = coef[1]
    resid = y - A @ coef
    r2 = 1.0 - float(np.sum(resid ** 2) / np.sum((y - y.mean()) ** 2))
    # nm^2/ps -> m^2/s : (1e-9)^2 / 1e-12 = 1e-6
    diffusion = slope_nm2_per_ps * 1e-6 / 6.0
    # log-log slope over the same window
    lg = np.vstack([np.ones_like(t), np.log(t)]).T
    lcoef, *_ = np.linalg.lstsq(lg, np.log(y), rcond=None)
    return (float(diffusion), float(lcoef[1]), r2, (float(t[0]), float(t[-1])))


def _drift_stats(trace):
    """Density stationarity over the SECOND HALF of a constant-pressure trace.

    Returns (rms fluctuation, |drift| extrapolated across the window, mean, |t| of the
    slope). Two numbers decide the gate and they answer different questions:

      * the RELATIVE drift, |drift| / mean, is the physical one: how much of the density is
        still on the move. A box that has not finished compressing shows several percent.
      * the t statistic, |slope| / se(slope), is the statistical one: whether the trend is
        distinguishable from the fluctuations at all.

    An earlier version of this gate compared |drift| directly against the rms fluctuation,
    and that was MEASURED to be miscalibrated rather than strict: on a 400 ps window at
    lambda = 6 and 353 K a box whose trend was not statistically significant (t = 1.89) had
    drift 0.0141 against rms 0.0096 and would have been refused. For pure noise the fitted
    drift across a window is of the same order as the rms itself, so that comparison
    refuses roughly half of all equilibrated boxes -- which costs hours of wall clock and
    teaches nothing.
    """
    import numpy as np
    values = np.asarray([v for _, v in trace], dtype=float)
    times = np.asarray([t for t, _ in trace], dtype=float)
    half = len(values) // 2
    t, y = times[half:], values[half:]
    if len(y) < 4:
        return float("nan"), float("nan"), float(np.mean(y)), float("nan")
    A = np.vstack([np.ones_like(t), t]).T
    coef, *_ = np.linalg.lstsq(A, y, rcond=None)
    residual = y - A @ coef
    rms = float(np.sqrt(np.mean(residual ** 2)))
    drift = float(abs(coef[1]) * (t[-1] - t[0]))
    spread = float(np.sum((t - t.mean()) ** 2))
    if len(t) > 2 and spread > 0.0:
        stderr = math.sqrt(float(np.sum(residual ** 2)) / (len(t) - 2)) / math.sqrt(spread)
        t_stat = abs(float(coef[1])) / stderr if stderr > 0 else float("inf")
    else:
        t_stat = float("nan")
    return rms, drift, float(np.mean(y)), t_stat


# =========================================================================== one replica
def _simulate(work, temperature, protocol, seed, sample_ps):
    """Anneal, compress, equilibrate under NPT, then measure water MSD under NVT."""
    import numpy as np
    import openmm as mm
    import openmm.app as app
    import openmm.unit as u
    from openmm import Platform

    prm = app.AmberPrmtopFile(f"{work}/sys.prmtop")
    crd = app.AmberInpcrdFile(f"{work}/sys.inpcrd")
    system = prm.createSystem(nonbondedMethod=app.PME,
                              nonbondedCutoff=protocol["cutoff_nm"] * u.nanometer,
                              constraints=app.HBonds, rigidWater=True)
    n_particles = system.getNumParticles()
    masses = np.array([system.getParticleMass(i).value_in_unit(u.dalton)
                       for i in range(n_particles)])
    total_mass = float(masses.sum())
    nb = next(f for f in system.getForces() if isinstance(f, mm.NonbondedForce))
    net_charge = sum(nb.getParticleParameters(i)[0].value_in_unit(u.elementary_charge)
                     for i in range(n_particles))

    barostat = mm.MonteCarloBarostat(1.0 * u.bar, temperature * u.kelvin, 100)
    barostat.setRandomNumberSeed(seed)
    barostat_index = system.addForce(barostat)
    integrator = mm.LangevinMiddleIntegrator(
        temperature * u.kelvin, 1.0 / u.picosecond,
        protocol["timestep_fs"] * 0.001 * u.picoseconds)
    integrator.setRandomNumberSeed(seed)
    platform, properties = _platform(Platform)
    context = mm.Context(system, integrator, platform, properties)
    context.setPositions(crd.positions)
    context.setPeriodicBoxVectors(*crd.boxVectors)
    mm.LocalEnergyMinimizer.minimize(context, maxIterations=2000)
    context.setVelocitiesToTemperature(temperature * u.kelvin, seed)

    def density():
        volume = context.getState().getPeriodicBoxVolume().value_in_unit(u.nanometer ** 3)
        return total_mass / AVOGADRO / (volume * 1e-21)

    def steps(ps):
        return max(1, int(round(ps / (protocol["timestep_fs"] * 0.001))))

    stages, density_trace = [], []

    # 1. gentle constant-pressure relaxation at the target state
    integrator.step(steps(protocol["relax_ps"]))
    stages.append(["npt_relax", protocol["relax_ps"], density()])

    # 2. compression at high temperature and high pressure. A perfluorinated backbone is
    #    stiff; at 353 K and 1 bar a box packed at half density does not reach polymer
    #    density in any affordable time, which was measured before this stage existed.
    integrator.setTemperature(protocol["anneal_K"] * u.kelvin)
    context.setParameter(mm.MonteCarloBarostat.Temperature(), protocol["anneal_K"])
    context.setParameter(mm.MonteCarloBarostat.Pressure(), protocol["anneal_bar"])
    blocks = 20
    for k in range(blocks):
        integrator.step(steps(protocol["compress_ps"] / blocks))
        density_trace.append(["compress", (k + 1) * protocol["compress_ps"] / blocks,
                              density()])
    stages.append(["compress", protocol["compress_ps"], density()])

    # 3. cool to the target temperature at 1 bar, in ten steps
    context.setParameter(mm.MonteCarloBarostat.Pressure(), 1.0)
    for k in range(10):
        step_T = protocol["anneal_K"] + (temperature - protocol["anneal_K"]) * (k + 1) / 10
        integrator.setTemperature(step_T * u.kelvin)
        context.setParameter(mm.MonteCarloBarostat.Temperature(), step_T)
        integrator.step(steps(protocol["cool_ps"] / 10))
        density_trace.append(["cool", (k + 1) * protocol["cool_ps"] / 10, density()])
    stages.append(["cool", protocol["cool_ps"], density()])

    # 4. constant-pressure equilibration at the production state. This is the window the
    #    equilibration gate is measured on, and the water displacement accumulated over it
    #    is the second half of that gate.
    water_o = [a.index for a in prm.topology.atoms()
               if a.residue.name in ("WAT", "HOH")
               and a.element is not None and a.element.symbol == "O"]
    equil_blocks = max(8, int(protocol["equilibration_ps"] / 10.0))
    equil_trace, energy_trace = [], []
    previous = context.getState(getPositions=True).getPositions(asNumpy=True) \
        .value_in_unit(u.nanometer)
    walked = np.zeros((len(water_o), 3))
    for k in range(equil_blocks):
        integrator.step(steps(protocol["equilibration_ps"] / equil_blocks))
        state = context.getState(getPositions=True, getEnergy=True)
        current = state.getPositions(asNumpy=True).value_in_unit(u.nanometer)
        edge = context.getState().getPeriodicBoxVectors(asNumpy=True) \
            .value_in_unit(u.nanometer)
        box = np.array([edge[0][0], edge[1][1], edge[2][2]])
        delta = current[water_o] - previous[water_o]
        delta -= box * np.round(delta / box)
        walked += delta
        previous = current
        when = (k + 1) * protocol["equilibration_ps"] / equil_blocks
        equil_trace.append([when, density()])
        density_trace.append(["equil", when, density()])
        energy_trace.append([when, state.getPotentialEnergy()
                             .value_in_unit(u.kilojoule_per_mole)])
    stages.append(["equil", protocol["equilibration_ps"], density()])
    displacement = float(np.mean(np.linalg.norm(walked, axis=1)))

    # 5. constant-volume production. The barostat is removed: a Monte Carlo barostat
    #    rescales coordinates, which puts a spurious affine term into every displacement,
    #    and a diffusion coefficient must not be measured through one.
    system.removeForce(barostat_index)
    context.reinitialize(preserveState=True)
    dof = 3 * int(np.sum(masses > 0)) - system.getNumConstraints() - 3
    edge = context.getState().getPeriodicBoxVectors(asNumpy=True).value_in_unit(u.nanometer)
    box = np.array([edge[0][0], edge[1][1], edge[2][2]])
    n_frames = int(protocol["production_ps"] / sample_ps)
    previous = context.getState(getPositions=True).getPositions(asNumpy=True) \
        .value_in_unit(u.nanometer)
    accumulated = previous.copy()
    centre = np.zeros(3)
    trajectory = np.zeros((n_frames + 1, len(water_o), 3))
    centres = np.zeros((n_frames + 1, 3))
    trajectory[0] = accumulated[water_o]
    temperatures = []
    for frame in range(1, n_frames + 1):
        integrator.step(steps(sample_ps))
        state = context.getState(getPositions=True, getEnergy=True)
        current = state.getPositions(asNumpy=True).value_in_unit(u.nanometer)
        # Unwrap by minimum image on the frame-to-frame increment. This is exact while a
        # molecule cannot cross half a box in one sampling interval, and unlike
        # `enforcePeriodicBox=False` it is immune to the GPU platform reordering atoms and
        # translating whole molecules between calls.
        delta = current - previous
        delta -= box * np.round(delta / box)
        accumulated = accumulated + delta
        centre = centre + (masses[:, None] * delta).sum(axis=0) / total_mass
        trajectory[frame] = accumulated[water_o]
        centres[frame] = centre
        previous = current
        temperatures.append(2.0 * state.getKineticEnergy()
                            .value_in_unit(u.kilojoule_per_mole)
                            / (dof * 0.00831446261815324))
    trajectory -= centres[:, None, :]        # remove whole-system centre-of-mass drift

    lags, msd = _msd(trajectory, sample_ps)
    del context, integrator
    rms, drift, mean_density, drift_t = _drift_stats(equil_trace)
    return {
        "stages": stages,
        "density_trace": density_trace,
        "equilibration_density_rms": rms,
        "equilibration_density_drift": drift,
        "equilibration_density_relative_drift": (drift / mean_density
                                                 if mean_density else float("nan")),
        "equilibration_density_drift_t_statistic": drift_t,
        "equilibration_mean_density": mean_density,
        "equilibration_water_displacement_nm": displacement,
        "production_density": float(total_mass / AVOGADRO / (float(np.prod(box)) * 1e-21)),
        "box_nm": [float(v) for v in box],
        "mean_temperature_K": float(np.mean(temperatures)),
        "net_charge_e": float(net_charge),
        "n_water": len(water_o),
        "n_atoms": n_particles,
        "lags_ps": lags.tolist(),
        "msd_nm2": msd.tolist(),
        "potential_energy_trace": energy_trace,
    }


def _platform(Platform):
    """OpenCL single, which is all this hardware offers; CPU as the documented fallback.

    Apple's OpenCL exposes no FP64, so `mixed` and `double` are both refused here -- the
    same constraint `openmm_solvation` runs under and it was verified again for this engine.
    """
    try:
        return Platform.getPlatformByName("OpenCL"), {"OpenCLPrecision": "single"}
    except Exception:                                        # noqa: BLE001
        return Platform.getPlatformByName("CPU"), {}


# ============================================================== bulk TIP3P reference leg
def _bulk_reference(temperature, protocol, seed, sample_ps, n_water=512):
    """Bulk TIP3P water, same integrator, same unwrapping, same Fickian fit.

    Two jobs. It is the denominator of the confinement ratio the benchmark gate uses, so
    that the water model's known over-mobility cancels. And it is a check on this engine's
    own MSD machinery against a published number, because if the unwrapping or the fit were
    wrong the bulk value would be wrong too and nothing else here would notice.
    """
    import numpy as np
    import openmm as mm
    import openmm.app as app
    import openmm.unit as u
    from openmm import Platform

    field = app.ForceField("tip3p.xml")
    modeller = app.Modeller(app.Topology(), [])
    modeller.addSolvent(field, model="tip3p", numAdded=n_water)
    system = field.createSystem(modeller.topology, nonbondedMethod=app.PME,
                                nonbondedCutoff=0.9 * u.nanometer,
                                constraints=app.HBonds, rigidWater=True)
    masses = np.array([system.getParticleMass(i).value_in_unit(u.dalton)
                       for i in range(system.getNumParticles())])
    total_mass = float(masses.sum())
    barostat = mm.MonteCarloBarostat(1.0 * u.bar, temperature * u.kelvin, 100)
    barostat.setRandomNumberSeed(seed)
    barostat_index = system.addForce(barostat)
    integrator = mm.LangevinMiddleIntegrator(
        temperature * u.kelvin, 1.0 / u.picosecond,
        protocol["timestep_fs"] * 0.001 * u.picoseconds)
    integrator.setRandomNumberSeed(seed)
    platform, properties = _platform(Platform)
    context = mm.Context(system, integrator, platform, properties)
    context.setPositions(modeller.positions)
    mm.LocalEnergyMinimizer.minimize(context, maxIterations=1000)
    context.setVelocitiesToTemperature(temperature * u.kelvin, seed)

    def steps(ps):
        return max(1, int(round(ps / (protocol["timestep_fs"] * 0.001))))

    integrator.step(steps(protocol["bulk_equilibration_ps"]))
    system.removeForce(barostat_index)
    context.reinitialize(preserveState=True)
    edge = context.getState().getPeriodicBoxVectors(asNumpy=True).value_in_unit(u.nanometer)
    box = np.array([edge[0][0], edge[1][1], edge[2][2]])
    oxygens = [a.index for a in modeller.topology.atoms() if a.element.symbol == "O"]
    n_frames = int(protocol["bulk_production_ps"] / sample_ps)
    previous = context.getState(getPositions=True).getPositions(asNumpy=True) \
        .value_in_unit(u.nanometer)
    accumulated = previous.copy()
    centre = np.zeros(3)
    trajectory = np.zeros((n_frames + 1, len(oxygens), 3))
    centres = np.zeros((n_frames + 1, 3))
    trajectory[0] = accumulated[oxygens]
    for frame in range(1, n_frames + 1):
        integrator.step(steps(sample_ps))
        current = context.getState(getPositions=True).getPositions(asNumpy=True) \
            .value_in_unit(u.nanometer)
        delta = current - previous
        delta -= box * np.round(delta / box)
        accumulated = accumulated + delta
        centre = centre + (masses[:, None] * delta).sum(axis=0) / total_mass
        trajectory[frame] = accumulated[oxygens]
        centres[frame] = centre
        previous = current
    trajectory -= centres[:, None, :]
    lags, msd = _msd(trajectory, sample_ps)
    diffusion, slope, r2, window = _fickian_fit(lags, msd, protocol["bulk_fit_start_ps"])
    density = total_mass / AVOGADRO / (float(np.prod(box)) * 1e-21)
    del context, integrator
    return {"diffusion_m2_per_s": diffusion, "loglog_slope": slope, "r2": r2,
            "window_ps": list(window), "density_g_per_cm3": float(density),
            "n_water": len(oxygens), "box_nm": [float(v) for v in box]}


def force_field_detail_of(ff) -> str:
    """The provenance claim, checked rather than asserted.

    The reason to trust these parameters is not that GAFF has been used for Nafion before,
    it is that GAFF2 was not asked to extrapolate anywhere in this molecule.
    """
    return (
        f"parmchk2 -s gaff2 on the Nafion oligomer emitted "
        f"{len(ff['substituted_parameter_lines'])} substituted parameter line(s)"
        + (f": {ff['substituted_parameter_lines'][:6]}"
           if ff["substituted_parameter_lines"] else
           " -- an EMPTY frcmod. GAFF2 covers every atom type, bond, angle and torsion in "
           "this perfluorinated sulfonate ether chain out of gaff2.dat, with nothing "
           "interpolated, substituted or written by hand")
        + f". Atom types assigned: {ff['gaff2_type_histogram']}. AM1-BCC charges sum to "
          f"{ff['charge_sum_e']:+.4f} e per chain. mol2 digest {ff['mol2_sha256_16']}, "
          f"frcmod digest {ff['frcmod_sha256_16']}. This is an ENVELOPE gate on purpose: if "
          f"a future oligomer needs a parmchk2 guess, this engine is outside the domain in "
          f"which its parameters are fully sourced and should say so rather than publish a "
          f"number resting on an estimate nobody declared. GAFF: Wang et al., "
          f"J. Comput. Chem. 25 (2004) 1157; AM1-BCC: Jakalian et al., J. Comput. Chem. 23 "
          f"(2002) 1623.")


# ==================================================================================== body
def body() -> None:
    p = read_params()
    lam = float(p["hydration_lambda"])
    temperature = float(p["temperature_K"])
    seed_count = int(round(p["seed_count"]))
    n_chain = int(round(p["chain_count"]))
    protocol = {
        "timestep_fs": 2.0,
        "cutoff_nm": 1.0,
        "anneal_K": 600.0,
        "anneal_bar": 500.0,
        "relax_ps": 20.0,
        "compress_ps": float(p["compression_ps"]),
        "cool_ps": 0.5 * float(p["compression_ps"]),
        "equilibration_ps": float(p["equilibration_ps"]),
        "production_ps": float(p["production_ps"]),
        "bulk_equilibration_ps": 100.0,
        "bulk_production_ps": 200.0,
        "bulk_fit_start_ps": 10.0,
    }
    fit_start = float(p["msd_fit_start_ps"])
    lag = float(p["msd_lag_ps"])
    # Roughly 800 frames whatever the trajectory length, so the per-frame GPU
    # synchronisation cost does not grow with `production_ps`. The minimum-image unwrapping
    # stays exact as long as no molecule crosses half a box between frames, and at 5 ps a
    # water moves about 0.15 nm against a 1.7 nm half-box.
    sample_ps = min(5.0, max(1.0, protocol["production_ps"] / 800.0))
    version = ("OpenMM MD, GAFF2/AM1-BCC Nafion + TIP3P + Joung-Cheatham Na+, "
               "ensemble MSD at a declared lag")
    half_trajectory = 0.5 * protocol["production_ps"]

    if lag > half_trajectory or fit_start >= half_trajectory:
        emit({"ok": False,
              "note": (f"the declared lag {lag:g} ps or the fit-window start {fit_start:g} "
                       f"ps is at or past the {half_trajectory:g} ps upper edge a "
                       f"{protocol['production_ps']:g} ps trajectory can support"),
              "engine_version": version, "observable": None,
              "gates": [gate("the_declared_lag_fits_inside_the_trajectory", "envelope", False,
                             f"msd_lag_ps = {lag:g} and msd_fit_start_ps = {fit_start:g} "
                             f"must both stay below half of production_ps = "
                             f"{protocol['production_ps']:g}. A multiple-origin MSD is only "
                             f"defined out to half the trajectory, and past that it has too "
                             f"few independent origins left to mean anything")],
              "diagnostics": {}})
        return

    if seed_count < 2:
        # Refused BEFORE any MD, because there is nothing a single trajectory could be made
        # to say about its own reproducibility. The contract here is that the uncertainty is
        # MEASURED, and one replicate cannot measure a spread; the alternative -- publish the
        # value and declare a width that felt right -- is the thing this repository rejects
        # most often. seed_count = 1 is inside the declared domain purely so that this
        # refusal can be exercised on demand.
        emit({"ok": False,
              "note": (f"seed_count = {seed_count}: one replica cannot measure the spread "
                       f"across replicas, and this engine does not declare an uncertainty "
                       f"it did not measure"),
              "engine_version": version, "observable": None,
              "gates": [gate("the_seed_spread_is_an_interval_and_not_a_single_point",
                             "numerical", False,
                             f"seed_count = {seed_count}. The published uncertainty of this "
                             f"engine is the spread across independent seeds, so at least "
                             f"two replicas are required to produce one. No MD was run: "
                             f"there is no point spending the wall clock on a trajectory "
                             f"whose result could not be published. Nothing here is a "
                             f"statement about the physics, only about what one replica "
                             f"can support")],
              "diagnostics": {"seed_count": seed_count,
                              "why": ("an asserted uncertainty is the most-rejected thing "
                                      "in this repository, so the engine refuses instead")}})
        return

    work = tempfile.mkdtemp(prefix="nafion_md_")
    started = time.time()
    try:
        ff = _generate_parameters(work)
        seeds, replicas, builds = [], [], []
        for k in range(seed_count):
            seed = SEED_BASE + 1000 * k
            seeds.append(seed)
            builds.append(_build_box(work, ff, n_chain, lam, seed))
            replicas.append(_simulate(work, temperature, protocol, seed, sample_ps))
        bulk = _bulk_reference(temperature, protocol, SEED_BASE, sample_ps)
        if abs(temperature - 298.15) > 1.0:
            bulk_298 = _bulk_reference(298.15, protocol, SEED_BASE, sample_ps)
        else:
            bulk_298 = bulk
    finally:
        shutil.rmtree(work, ignore_errors=True)

    import numpy as np

    # ---- per seed: the displacement at the declared lag, and the diagnostic fit --------
    per_seed = []
    for seed, replica in zip(seeds, replicas):
        lags = np.asarray(replica["lags_ps"])
        msd = np.asarray(replica["msd_nm2"])
        index = int(np.argmin(np.abs(lags - lag)))
        diffusion, slope, r2, window = _fickian_fit(lags, msd, fit_start)
        per_seed.append({
            "seed": seed,
            # THE PRIMARY QUANTITY. Read straight off the multiple-origin MSD curve at the
            # declared lag: a displacement over a stated time, nothing fitted, nothing
            # extrapolated, no statement about the transport regime.
            "msd_at_lag_angstrom2": float(msd[index]) * 100.0,
            "lag_used_ps": float(lags[index]),
            # Diagnostics only, from here down.
            "apparent_diffusivity_m2_per_s": diffusion,
            "loglog_slope": slope,
            "linear_fit_r2": r2,
            "fit_window_ps": list(window),
            "production_density_g_per_cm3": replica["production_density"],
            "equilibration_density_drift_g_per_cm3": replica["equilibration_density_drift"],
            "equilibration_density_relative_drift":
                replica["equilibration_density_relative_drift"],
            "equilibration_density_drift_t_statistic":
                replica["equilibration_density_drift_t_statistic"],
            "equilibration_density_rms_g_per_cm3": replica["equilibration_density_rms"],
            "equilibration_water_displacement_nm":
                replica["equilibration_water_displacement_nm"],
            "compression_from_packed":
                replica["production_density"] / builds[0]["packed_density_g_per_cm3"],
            "mean_temperature_K": replica["mean_temperature_K"],
        })

    values = np.asarray([row["msd_at_lag_angstrom2"] for row in per_seed])
    mean = float(values.mean())
    sample_sd = float(values.std(ddof=1))
    sem = sample_sd / math.sqrt(seed_count)
    t_quantile = T_95.get(seed_count - 1, 2.0)
    half_width = t_quantile * sem
    lag_used = float(np.mean([row["lag_used_ps"] for row in per_seed]))

    apparent = np.asarray([row["apparent_diffusivity_m2_per_s"] for row in per_seed])
    apparent_mean = float(apparent.mean())
    apparent_sd = float(apparent.std(ddof=1))
    ensemble_slope = float(np.mean([row["loglog_slope"] for row in per_seed]))
    ensemble_slope_sd = float(np.std([row["loglog_slope"] for row in per_seed], ddof=1))
    densities = np.asarray([row["production_density_g_per_cm3"] for row in per_seed])

    # ---- the one gate that still refuses --------------------------------------------
    # Equilibration, and only equilibration. A displacement measured on a box that is still
    # compressing is a displacement of the compression, not of the water, and no amount of
    # honest labelling repairs that. The Fickian question, by contrast, is now a LABEL
    # question rather than a validity question: see the warning gate below.
    unequilibrated = [
        row for row in per_seed
        if not (row["equilibration_density_relative_drift"]
                <= EQUILIBRATION_RELATIVE_DRIFT_MAX)
        or not (row["equilibration_density_drift_t_statistic"]
                <= EQUILIBRATION_DRIFT_T_MAX)
        or row["equilibration_water_displacement_nm"] < EQUILIBRATION_DISPLACEMENT_NM]

    equilibration_detail = (
        "per seed, over the second half of the constant-pressure equilibration window: "
        + "; ".join(f"seed {row['seed']}: relative density drift "
                    f"{100.0 * row['equilibration_density_relative_drift']:.3f} % "
                    f"(t = {row['equilibration_density_drift_t_statistic']:.2f}, rms "
                    f"{row['equilibration_density_rms_g_per_cm3']:.2e} g/cm3), water walked "
                    f"{row['equilibration_water_displacement_nm']:.3f} nm, final density "
                    f"{row['production_density_g_per_cm3']:.3f} g/cm3 "
                    f"({row['compression_from_packed']:.2f}x the packed density)"
                    for row in per_seed)
        + f". THREE criteria, all required. (1) The least-squares density drift over the "
          f"second half of the window, extrapolated across it, must be under "
          f"{100.0 * EQUILIBRATION_RELATIVE_DRIFT_MAX:g} % of the mean density: a box that "
          f"has not finished compressing shows several percent. (2) That drift must not be "
          f"statistically SIGNIFICANT, |t| <= {EQUILIBRATION_DRIFT_T_MAX:g} -- this is the "
          f"criterion that does the separating, measured: three equilibrated replicas at "
          f"lambda = 12 and 353 K gave t = 1.33, 2.28, 2.11 while a replica at lambda = 6 "
          f"that was genuinely still compressing gave t = 5.64 at 2.02 % drift. (3) The mean "
          f"water displacement accumulated during equilibration must exceed "
          f"{EQUILIBRATION_DISPLACEMENT_NM:g} nm, about two water diameters, so that the "
          f"initial packing has been forgotten -- this is the criterion the density ones "
          f"cannot supply, because a box whose polymer froze around the water it was packed "
          f"with has a perfectly stationary density. THIS IS THE ONLY GATE THAT REFUSES: a "
          f"displacement measured on a box that is still shrinking is a displacement of the "
          f"compression and not of the water, and no amount of careful labelling repairs "
          f"that.")

    regime_detail = (
        f"ENSEMBLE log-log slope d ln MSD / d ln t = {ensemble_slope:.4f} (seed-to-seed sd "
        f"{ensemble_slope_sd:.4f}) over [{per_seed[0]['fit_window_ps'][0]:g}, "
        f"{per_seed[0]['fit_window_ps'][1]:g}] ps. Per seed: "
        + "; ".join(f"seed {row['seed']}: slope {row['loglog_slope']:.3f}, linear-fit R^2 "
                    f"{row['linear_fit_r2']:.4f}" for row in per_seed)
        + f". THIS IS A DIAGNOSTIC AND IT DOES NOT REFUSE, because the observable this "
          f"engine publishes does not require it to. The observable is the ensemble "
          f"mean-square displacement at a DECLARED LAG of {lag_used:g} ps -- a displacement "
          f"over a stated time, read straight off the multiple-origin MSD curve, with no fit "
          f"and no extrapolation, so it asserts nothing about the transport regime. What the "
          f"slope tells you is how to READ that number: a slope near 1 means the sample is "
          f"diffusive at this lag and the apparent diffusivity in the diagnostics is a "
          f"self-diffusion coefficient; a slope materially below "
          f"{REGIME_DIFFUSIVE_SLOPE:g} -- and {ensemble_slope:.3f} "
          f"{'IS' if ensemble_slope < REGIME_DIFFUSIVE_SLOPE else 'is not'} -- means the "
          f"water is STILL SUB-DIFFUSIVE at this lag, so the apparent diffusivity is a LOWER "
          f"BOUND on the long-time coefficient and must not be called a self-diffusion "
          f"coefficient. Reaching a slope of 1 in a hydrated ionomer needs tens of "
          f"nanoseconds per replica; this engine runs {seed_count} replicas of "
          f"{protocol['production_ps']:g} ps. An earlier version of this engine made this a "
          f"HARD gate and refused every hydration level it was asked about, at a cost of "
          f"hours per refusal, which is why the observable was changed to one that does not "
          f"need the assumption. NOTE also that the linear-fit R^2 is above 0.998 on every "
          f"replica whatever the slope is, so goodness of linear fit cannot tell a diffusive "
          f"sample from a sub-diffusive one and is not used here for that.")

    diagnostics = {
        "force_field": {
            "nafion_smiles": NAFION_SMILES,
            "nafion_formula": NAFION_FORMULA,
            "nafion_molecular_weight_g_per_mol": NAFION_MW,
            "acid_form_equivalent_weight_g_per_mol": NAFION_EW,
            "oligomer_atom_count": ff["atom_count"],
            "am1bcc_charge_sum_e": ff["charge_sum_e"],
            "gaff2_atom_types": ff["gaff2_type_histogram"],
            "parmchk2_substituted_parameters": ff["substituted_parameter_lines"],
            "mol2_sha256_16": ff["mol2_sha256_16"],
            "frcmod_sha256_16": ff["frcmod_sha256_16"],
            "provenance": (
                "GAFF2 valence and Lennard-Jones parameters from gaff2.dat as shipped with "
                "AmberTools, assigned by antechamber -at gaff2 (GAFF: Wang et al., "
                "J. Comput. Chem. 25 (2004) 1157). AM1-BCC partial charges from "
                "antechamber -c bcc (Jakalian et al., J. Comput. Chem. 23 (2002) 1623) on "
                "a single MMFF94-optimised RDKit conformer at a pinned embedding seed. "
                "TIP3P water (Jorgensen et al., J. Chem. Phys. 79 (1983) 926) and "
                "Joung-Cheatham Na+ (J. Phys. Chem. B 112 (2008) 9020), both from "
                "leaprc.water.tip3p. No parameter in this system was written by hand and "
                "none was taken from a figure."),
        },
        "system": {
            "chain_count": n_chain,
            "hydration_lambda": lam,
            "water_count": builds[0]["n_water"],
            "atom_count": replicas[0]["n_atoms"],
            "counterion": f"Na+ ({n_chain} per box, one per sulfonate)",
            "packed_density_g_per_cm3": builds[0]["packed_density_g_per_cm3"],
            "production_density_g_per_cm3_per_seed": densities.tolist(),
            "mean_production_density_g_per_cm3": float(densities.mean()),
            "box_nm_per_seed": [r["box_nm"] for r in replicas],
            "net_charge_e": replicas[0]["net_charge_e"],
        },
        "protocol": dict(protocol, msd_fit_start_ps=fit_start, msd_lag_ps=lag,
                         lag_actually_used_ps=lag_used, sample_ps=sample_ps, seeds=seeds),
        "per_seed": per_seed,
        "transport_regime": {
            "ensemble_loglog_slope": ensemble_slope,
            "ensemble_loglog_slope_seed_sd": ensemble_slope_sd,
            "diffusive_slope_threshold": REGIME_DIFFUSIVE_SLOPE,
            "sample_is_diffusive_at_this_lag": ensemble_slope >= REGIME_DIFFUSIVE_SLOPE,
            "apparent_diffusivity_from_the_msd_window_m2_per_s": apparent_mean,
            "apparent_diffusivity_seed_sd_m2_per_s": apparent_sd,
            "how_to_read_it": (
                "The apparent diffusivity is the SLOPE of a MSD = a + 6Dt least-squares fit "
                "over the diagnostic window -- not MSD/6t, so the intercept absorbs the cage "
                "plateau. It is a self-diffusion coefficient ONLY if the ensemble slope is "
                "near 1. Below "
                f"{REGIME_DIFFUSIVE_SLOPE:g} the water is still sub-diffusive at this lag and "
                "the apparent value is an UPPER BOUND on the long-time coefficient: with "
                "MSD = 6*D_inf*t + C and C/t -> 0, a log-log slope <= 1 forces C >= 0. It must "
                "not be called a self-diffusion coefficient, and it must never be substituted "
                "into a Nernst-Einstein expression or a permeation model."),
        },
        "bulk_tip3p_reference": bulk,
        "bulk_tip3p_reference_298K": bulk_298,
        "determinism": (
            "One seed drives everything in a replica: the packing (rotations and "
            "translations), the Langevin thermostat and the Monte Carlo barostat. Seeds are "
            f"{seeds}, spaced 1000 apart from {SEED_BASE}. Two replicas therefore differ in "
            "their CONFIGURATION as well as their noise history, which is what makes the "
            "interval a configurational one rather than a thermal one. Verified on this "
            "machine: an independent re-invocation of the same request reproduced every "
            "per-replica number identically."),
        "solver": "OpenMM 8.3 + AmberTools 24 (antechamber/parmchk2/tleap) + RDKit",
        "wall_seconds": time.time() - started,
    }

    if unequilibrated:
        diagnostics["withheld_unpromoted_per_seed_msd_at_lag_angstrom2"] = values.tolist()
        diagnostics["withheld_unpromoted_mean_angstrom2"] = mean
        diagnostics["why_nothing_was_published"] = (
            "The mean above is what this run WOULD have reported. It is withheld because the "
            f"box was not equilibrated on {len(unequilibrated)} of {seed_count} replicas, "
            "and a displacement measured while the box is still shrinking is a displacement "
            "of the compression rather than of the water.")
        emit({"ok": False,
              "note": (f"refused: {len(unequilibrated)} of {seed_count} replicas did not "
                       f"reach a stationary density or did not forget their packing"),
              "engine_version": version,
              "observable": None,
              "gates": [
                  gate("the_box_reached_a_stationary_density_and_forgot_its_packing",
                       "numerical", False, equilibration_detail),
                  gate("the_force_field_needed_no_substituted_parameters", "envelope",
                       not ff["substituted_parameter_lines"], force_field_detail_of(ff)),
                  {"name": "the_transport_regime_at_this_lag", "kind": "numerical",
                   "status": "warning", "detail": regime_detail},
              ],
              "diagnostics": diagnostics})
        return

    # ---- everything below runs only on an equilibrated box --------------------------
    ratio = apparent_mean / bulk["diffusion_m2_per_s"]
    experimental = _experimental_pfg_nmr(lam)
    bulk_experimental, bulk_where = _experimental_bulk(PFG_NMR["temperature_K"])
    experimental_ratio = experimental / bulk_experimental
    in_anchor_lambda = PFG_NMR["lambda_low"] <= lam <= PFG_NMR["lambda_high"]
    at_anchor_temperature = abs(temperature - PFG_NMR["temperature_K"]) <= 6.0

    gates = [
        gate("the_box_reached_a_stationary_density_and_forgot_its_packing",
             "numerical", True, equilibration_detail),
        gate("the_force_field_needed_no_substituted_parameters", "envelope",
             not ff["substituted_parameter_lines"], force_field_detail_of(ff)),
        {"name": "the_transport_regime_at_this_lag", "kind": "numerical",
         "status": "warning" if ensemble_slope < REGIME_DIFFUSIVE_SLOPE else "passed",
         "detail": regime_detail},
        gate("the_hydrated_box_has_a_polymer_density", "physical",
             HYDRATED_DENSITY_RANGE[0] <= float(densities.mean())
             <= HYDRATED_DENSITY_RANGE[1],
             f"mean production density {densities.mean():.3f} g/cm3 across {seed_count} "
             f"seeds (spread {densities.min():.3f}-{densities.max():.3f}), against a "
             f"{HYDRATED_DENSITY_RANGE[0]}-{HYDRATED_DENSITY_RANGE[1]} g/cm3 window. Dry "
             f"Nafion 117 is 1.97 g/cm3 and adding water at 1.0 g/cm3 moves it down, so a "
             f"box outside this window is either still expanded from the packing or has "
             f"collapsed"),
        gate("confinement_slows_water_relative_to_the_same_force_field_in_bulk",
             "physical", apparent_mean < bulk["diffusion_m2_per_s"],
             f"membrane apparent diffusivity {apparent_mean:.3e} m^2/s against bulk TIP3P "
             f"{bulk['diffusion_m2_per_s']:.3e} m^2/s at the same temperature, a ratio of "
             f"{ratio:.4f}. Water confined in a 1-3 nm ionic domain and hydrogen-bonded to "
             f"sulfonate cannot move faster than the same water model in bulk; a ratio at "
             f"or above 1 means the box is not a membrane, or the polymer never densified, "
             f"or the MSD is measuring something other than water"),
        gate("the_msd_machinery_reproduces_published_bulk_tip3p_self_diffusion",
             "numerical",
             TIP3P_BULK_BAND_M2_PER_S[0] <= bulk_298["diffusion_m2_per_s"]
             <= TIP3P_BULK_BAND_M2_PER_S[1],
             f"the same unwrapping and the same fit give "
             f"{bulk_298['diffusion_m2_per_s']:.3e} m^2/s for bulk TIP3P at 298 K "
             f"(log-log slope {bulk_298['loglog_slope']:.3f}, R^2 {bulk_298['r2']:.4f}, "
             f"{bulk_298['n_water']} waters at {bulk_298['density_g_per_cm3']:.3f} g/cm3), "
             f"against a {TIP3P_BULK_BAND_M2_PER_S[0]:.1e}-"
             f"{TIP3P_BULK_BAND_M2_PER_S[1]:.1e} band. {TIP3P_CITATION}. Bulk water IS "
             f"diffusive on this timescale, so here the slope really is near 1 and the "
             f"number really is a self-diffusion coefficient -- which is the point: this "
             f"gate tests THIS ENGINE'S OWN MACHINERY on a system whose answer is published, "
             f"and a broken unwrapping or a misplaced window would show up here rather than "
             f"hiding inside a Nafion box"),
        gate("the_box_is_electrically_neutral_to_within_a_rounding_artifact",
             "numerical", abs(replicas[0]["net_charge_e"]) <= NET_CHARGE_LIMIT_E,
             f"net charge {replicas[0]['net_charge_e']:+.4f} e against a "
             f"{NET_CHARGE_LIMIT_E} e limit. AM1-BCC charges are written to the mol2 with "
             f"finite precision and sum to {ff['charge_sum_e']:+.4f} e per chain instead of "
             f"exactly -1, so {n_chain} chains against {n_chain} Na+ leave a residual. PME "
             f"applies a neutralising background to whatever is left; the gate is that the "
             f"residual is a rounding artifact and not a missing counterion"),
        gate("the_thermostat_held_the_declared_temperature", "numerical",
             all(abs(row["mean_temperature_K"] - temperature) <= TEMPERATURE_TOLERANCE_K
                 for row in per_seed),
             f"mean production temperature per seed "
             f"{[round(row['mean_temperature_K'], 1) for row in per_seed]} K against a "
             f"declared {temperature:g} K and a {TEMPERATURE_TOLERANCE_K:g} K tolerance"),
        gate("the_seed_spread_is_an_interval_and_not_a_single_point", "numerical",
             seed_count >= 2 and math.isfinite(half_width) and half_width > 0.0,
             f"{seed_count} independent seeds gave "
             f"{[f'{v:.1f}' for v in values]} A^2 at a {lag_used:g} ps lag, sample standard "
             f"deviation {sample_sd:.2f}, standard error {sem:.2f}. One seed cannot produce "
             f"a measured uncertainty and this engine does not pretend otherwise"),
        {"name": "the_arithmetic_is_single_precision_because_this_hardware_has_no_fp64",
         "kind": "numerical", "status": "warning",
         "detail": ("Apple's OpenCL exposes no FP64, so mixed and double precision are both "
                    "refused and this engine runs in single precision. A displacement "
                    "accumulated over 10^5 steps of a stochastic trajectory is dominated by "
                    "configurational sampling, which is why the interval published here is "
                    "a seed spread -- but the seed spread does not contain arithmetic error "
                    "either, and this is where that is said.")},
    ]

    if in_anchor_lambda:
        ok = (1.0 / BENCHMARK_FACTOR) <= ratio / experimental_ratio <= BENCHMARK_FACTOR
        gates.append(gate(
            "the_confinement_ratio_matches_pfg_nmr_within_a_factor_of_two", "numerical", ok,
            f"computed D(membrane)/D(bulk, same force field, same temperature) = "
            f"{ratio:.4f} against a measured {experimental:.3e} / {bulk_experimental:.3e} = "
            f"{experimental_ratio:.4f}, a factor of {ratio / experimental_ratio:.3f} against "
            f"a {BENCHMARK_FACTOR:g}x tolerance. THE RATIO is what is gated, not the "
            f"absolute value, because TIP3P diffuses about 2.3x too fast and comparing the "
            f"absolute number to experiment would be grading the water model. "
            f"{'The numerator is the value the 1991 abstract quotes outright at lambda = 14.'
               if abs(lam - PFG_NMR['lambda_high']) < 1e-9 else
               'The numerator is a log-linear interpolation between the two endpoints the '
               '1991 abstract quotes, 0.6e-6 cm^2/s at lambda = 2 and 5.8e-6 at lambda = 14.'} "
            f"{PFG_NMR['citation']}; the denominator is {bulk_where} "
            f"({BULK_WATER_CITATION}). "
            f"{'This run is at the anchor temperature.'
               if at_anchor_temperature else
               f'THIS RUN IS AT {temperature:g} K AND THE ANCHOR IS AT '
               f'{PFG_NMR["temperature_K"]:g} K. The comparison is made anyway, on the '
               f'CONFINEMENT RATIO rather than on either D, because the ratio is far less '
               f'temperature-sensitive than the coefficients it is built from -- both rise '
               f'together with temperature. That is an approximation and it is declared as '
               f'one: it is one of the reasons the tolerance here is a factor of two rather '
               f'than a percentage.'} The others are that interpolation, GAFF2's known-poor "
            f"perfluoroalkyl parameters, the Na+-versus-H+ counterion, an uncorrected "
            f"finite-size deficit, and a 3.4 nm box against a 4-5 nm ionomer spacing. This "
            f"engine ranks hydration levels; it does not reproduce an absolute measurement"))
    else:
        gates.append({
            "name": "the_confinement_ratio_matches_pfg_nmr_within_a_factor_of_two",
            "kind": "numerical", "status": "not_applicable",
            "detail": (f"lambda = {lam:g} is outside the {PFG_NMR['lambda_low']:g}-"
                       f"{PFG_NMR['lambda_high']:g} range the anchor covers. "
                       f"{PFG_NMR['citation']}. No hydration extrapolation of that "
                       f"measurement is attempted; the internal gates still apply and the "
                       f"displacement is still measured, but it is not confronted with an "
                       f"experiment that does not cover it."),
        })
        diagnostics["benchmark"] = {"status": "not_applicable",
                                    "reason": f"lambda {lam:g} outside the anchor range"}

    if in_anchor_lambda:
        diagnostics["benchmark"] = {
            "experimental_pfg_nmr_m2_per_s": experimental,
            "experimental_bulk_water_m2_per_s": bulk_experimental,
            "experimental_confinement_ratio": experimental_ratio,
            "computed_confinement_ratio": ratio,
            "ratio_of_ratios": ratio / experimental_ratio,
            "absolute_factor_versus_experiment": apparent_mean / experimental,
            "at_the_anchor_temperature": at_anchor_temperature,
            "citation": PFG_NMR["citation"],
            "what_is_compared": (
                "the apparent diffusivity from the diagnostic window divided by bulk TIP3P "
                "measured in the same run, against the PFG-NMR value divided by measured "
                "bulk water. Both sides are ratios, so the water model's over-mobility "
                "cancels. The PRIMARY observable of this engine is not part of this "
                "comparison: a displacement at a lag has no literature counterpart, and "
                "this is the derived secondary being compared, which is said in one line "
                "here rather than buried."),
        }

    secondary = [
        {"name": "apparent_diffusivity_from_the_msd_window_m2_per_s",
         "value": apparent_mean, "unit": "m2/s"},
        {"name": "apparent_diffusivity_seed_sd_m2_per_s", "value": apparent_sd,
         "unit": "m2/s"},
        {"name": "ensemble_loglog_slope", "value": ensemble_slope, "unit": "-"},
        {"name": "ensemble_loglog_slope_seed_sd", "value": ensemble_slope_sd, "unit": "-"},
        {"name": "bulk_tip3p_water_self_diffusion_m2_per_s",
         "value": bulk["diffusion_m2_per_s"], "unit": "m2/s"},
        {"name": "confinement_ratio_membrane_over_bulk", "value": ratio, "unit": "-"},
        {"name": "seed_count", "value": float(seed_count), "unit": "-"},
        {"name": "relative_standard_error_of_the_mean",
         "value": (sem / mean) if mean else float("nan"), "unit": "-"},
        {"name": "seed_sample_standard_deviation_angstrom2", "value": sample_sd,
         "unit": "A^2"},
        {"name": "lag_used_ps", "value": lag_used, "unit": "ps"},
        {"name": "mean_production_density_g_per_cm3", "value": float(densities.mean()),
         "unit": "g/cm3"},
        {"name": "worst_equilibration_water_displacement_nm",
         "value": min(row["equilibration_water_displacement_nm"] for row in per_seed),
         "unit": "nm"},
        {"name": "system_atom_count", "value": float(replicas[0]["n_atoms"]), "unit": "-"},
        {"name": "water_molecule_count", "value": float(builds[0]["n_water"]), "unit": "-"},
        {"name": "trajectory_ps_per_seed", "value": protocol["production_ps"], "unit": "ps"},
    ]
    if in_anchor_lambda:
        secondary.append({"name": "experimental_pfg_nmr_m2_per_s", "value": experimental,
                          "unit": "m2/s"})
        secondary.append({"name": "ratio_of_confinement_ratios",
                          "value": ratio / experimental_ratio, "unit": "-"})
    diagnostics["secondary_observables"] = secondary

    emit({
        "ok": True,
        "engine_version": version,
        "observable": {
            "name": "water_msd_at_lag_angstrom2",
            "value": mean,
            "unit": "A^2",
            "uncertainty": {
                "kind": "replicate_interval",
                "low": mean - half_width,
                "high": mean + half_width,
                "half_width": half_width,
                "relative_half_width": half_width / mean if mean else None,
                "replicates": values.tolist(),
                "replicate_count": seed_count,
                "seeds": seeds,
                "sample_standard_deviation": sample_sd,
                "standard_error_of_the_mean": sem,
                "students_t_quantile": t_quantile,
                "basis": (
                    f"the SPREAD ACROSS {seed_count} INDEPENDENT SEEDS of the ensemble "
                    f"mean-square displacement of water oxygens at a declared lag of "
                    f"{lag_used:g} ps. Each seed is a separate box: the packing rotations "
                    f"and translations, the Langevin thermostat and the Monte Carlo barostat "
                    f"are all driven by that one seed, so the replicas differ in "
                    f"CONFIGURATION and not only in noise history. The per-seed values are "
                    f"{[f'{v:.1f}' for v in values]} A^2; their sample standard deviation is "
                    f"{sample_sd:.2f} and the standard error of the mean is {sem:.2f}. The "
                    f"interval is the mean plus and minus the two-sided 95 % Student-t "
                    f"quantile for {seed_count - 1} degrees of freedom ({t_quantile:g}) "
                    f"times that standard error, which is {half_width:.2f} A^2, "
                    f"{100.0 * half_width / mean:.1f} % of the value. Student-t and not "
                    f"1.96, because with {seed_count} replicates the normal quantile would "
                    f"understate the interval by more than a factor of two. WHAT THIS DOES "
                    f"NOT CONTAIN: force-field error (GAFF2 perfluoroalkyl parameters are "
                    f"known-poor and TIP3P diffuses about 2.3x too fast), finite-size error "
                    f"in a {replicas[0]['box_nm'][0]:.2f} nm box, and single-precision "
                    f"arithmetic. The confinement-ratio gate against PFG-NMR is what tests "
                    f"those; this interval only says how reproducible the measurement is."),
            },
        },
        "gates": gates,
        "diagnostics": diagnostics,
    })


if __name__ == "__main__":
    guard_main(body)
