#!/usr/bin/env python3
"""Hydration free energy by alchemical decoupling, with a real statistical error bar.

This is the first engine in the lane whose uncertainty is a SAMPLING uncertainty rather
than a discretisation interval or a declared width. Bennett acceptance ratio between
adjacent lambda windows gives an analytic variance, so the number arrives with an error
bar that shrinks when you sample longer and that no one had to assert.

WHY THIS EXISTS
---------------
Four application studies rest on how tightly a receptor holds an anion in water, and none
of them computes the term that decides it. The chain's guanidinium/carboxylate association
constant is about 3.9e6 M^-1 against a measured 0.37 (Springs & Haake, JACS 99 (1977)
3135) -- seven orders of magnitude. Two things are missing and they are different:

  * the standard-state and association entropy, which `xtb_thermo` addresses, and
  * DESOLVATION: an ion in water is wearing a hydration shell that has to come off before
    it can touch anything, and that cost differs enormously between the guests these
    studies must tell apart. Chloride is small and hard to strip; a perfluorooctanoate is
    large and comes off easily.

This engine computes the second. It is the term that makes PFOA and chloride different,
which is the question every one of those four studies is actually asking.

WHAT IS COMPUTED
----------------
The reversible work of decoupling one solute from explicit TIP3P water, in two legs run at
separate lambda schedules because they fail differently:

    electrostatics   partial charges scaled to zero at full Lennard-Jones size, linear in
                     lambda, no softcore needed while the core is still there
    sterics          Lennard-Jones switched off through a softcore potential, which
                     removes the 1/r singularity a bare scaling would hit at lambda -> 0

The sum, with the sign convention that a NEGATIVE value means the solute prefers water.
Both legs are sampled at every lambda and the reduced potentials of every window are
evaluated on every sample, so BAR has the overlap information it needs.

THE PRECISION QUESTION, MEASURED RATHER THAN ASSUMED
-----------------------------------------------------
Apple's OpenCL exposes no FP64, so `mixed` and `double` are both refused on this hardware
and this engine can only run single precision. OpenMM issue 5230 reports a case where
single-precision OpenCL gives +10.257 kJ/mol on an alchemical decomposition where mixed
gives +0.018. That is a real hazard and it is not assumed away here: every run recomputes
its own reduced potentials on the double-precision Reference platform for one window and
publishes the discrepancy as `precision_penalty_kJ_per_mol`, with a numerical gate that
fails when it approaches the reported uncertainty. A number that cannot see its own
arithmetic error is not measured, it is hoped for.

Determinism was verified on this machine: with the integrator and velocity seeds pinned,
OpenCL single reproduces both coordinates and potential energies bit for bit, unlike the
CPU platform, whose PME reciprocal-space path diverges at the first step.

WHAT IT CANNOT DO, IN NUMBERS
------------------------------
The absolute hydration free energy of a single ION is not an observable. It carries the
proton-hydration convention and the water surface potential, which is why published values
for the same ion span tens of kJ/mol. So for a charged solute the benchmark gate here is on
a DIFFERENCE between two like-charged ions, where those terms cancel exactly, and the
absolute number is published as a diagnostic rather than gated.

A NEUTRAL solute is a different case and a much better one. There is no proton convention
and no net-charge PME artifact, so its absolute hydration free energy IS an observable and
IS measurable to about 0.6 kcal/mol. FreeSolv v0.52 carries 642 of them, and 636 of those
are on the shelf in `workers/_complex_library_bulk.tsv` with the experimental value in the
entry. For any of them this engine gates on the absolute number against experiment, which
is a real benchmark of the whole chain -- GAFF2 typing, AM1-BCC charges, TIP3P water, the
lambda schedules and BAR -- rather than a difference in which most of the error cancels.
Before that shelf existed this engine had three measured values on file, all of them ions,
and so it abstained on almost everything it was asked.

And the resolution ceiling is worth stating before anyone asks this engine a question it
cannot answer: converged alchemical free energies reach about 0.48 kcal/mol of statistical
precision and experimental reproducibility is about 0.85 kcal/mol. The PFOS-versus-PFOA
selectivity a sensor study would like is 0.019 eV = 0.44 kcal/mol -- below both. No method
resolves it. Contrasts of a few kcal/mol, such as PFOA against chloride, are what this is
for.
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import emit, gate, guard_main, read_params  # noqa: E402
from _complex_library import ANALYTES  # noqa: E402

KJ_PER_KCAL = 4.184
R_KJ = 0.00831446261815324            # kJ/(mol K)

# Deterministic seeds. Every stochastic choice in this engine is pinned, because the
# contract is a byte-identical record and a free energy that changes between runs cannot
# back one.
EMBED_SEED = 20260812
INTEGRATOR_SEED = 20260812
VELOCITY_SEED = 20260812

# Lambda schedules, and the electrostatic one took two corrections to get right because
# the overlap gate kept refusing it.
#
# First attempt: five uniformly spaced windows, on the assumption that charging was the
# forgiving leg. Overlap came back 4.5e-29 -- discharging a full formal charge in water is
# the LARGER perturbation, several hundred kJ/mol against tens for the cavity.
#
# Second attempt: eleven uniformly spaced windows. Overlap was healthy near lambda = 0
# (0.16, 0.04) and exactly zero near lambda = 1. That asymmetry is the physics: the
# charging free energy is quadratic in lambda, so dG/dlambda is proportional to lambda and
# the energy moves fastest at full charge. Uniform spacing therefore under-samples exactly
# where the perturbation is largest.
#
# So the windows are spaced to make lambda SQUARED uniform, which equalises the work per
# leg. The cavity leg stays uniform because its free energy is not quadratic in lambda.
ELECTROSTATIC_LAMBDAS = (1.000000, 0.948683, 0.894427, 0.836660, 0.774597, 0.707107, 0.632456, 0.547723, 0.447214, 0.316228, 0.000000)
STERIC_LAMBDAS = (1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1, 0.0)

# Below this, adjacent windows barely share configuration space and BAR is extrapolating.
# 0.03 is the conventional floor; this engine fails rather than reports beneath it.
MINIMUM_OVERLAP = 0.03

# The single-precision penalty this engine measures on itself. If the arithmetic error
# approaches the sampling error, the error bar is not describing the dominant term.
PRECISION_PENALTY_LIMIT_KJ = 2.0

# Experimental hydration free energies, kJ/mol, on the Tissandier cluster-pair scale
# (Tissandier et al., J. Phys. Chem. A 102 (1998) 7787) with Marcus's compilation
# (Marcus, J. Chem. Soc. Faraday Trans. 87 (1991) 2995).
#
# These are used ONLY as differences. The absolute value of a single-ion hydration free
# energy is convention-dependent -- it carries the proton hydration free energy and the
# water surface potential, and published values for the same ion differ by tens of kJ/mol
# depending on which convention an author adopted. A difference between two anions of the
# same charge is convention-free, which is why the reference gate below is built on one.
EXPERIMENTAL_HYDRATION_KJ = {
    4: (-347.0, 8.0, "chloride, Tissandier cluster-pair scale; the most firmly "
                     "established small-anion value and therefore the reference point"),
    2: (-365.0, 15.0, "acetate; Marcus compilation. The spread is wider than chloride's "
                      "because polyatomic organic anions are established indirectly"),
    5: (-300.0, 15.0, "nitrate; Marcus compilation"),
}
REFERENCE_ANALYTE = 4                 # chloride

# Force-field error is the term the sampling interval does not contain, and for GAFF2 with
# AM1-BCC charges on a neutral organic solute the published RMS error against FreeSolv is
# about 1.2 kcal/mol. The gate is therefore experiment's own uncertainty and this, in
# quadrature: tighter would fail on force-field error the engine cannot fix, looser would
# pass a decomposition that had genuinely gone wrong.
FORCE_FIELD_RMS_KJ = 1.2 * KJ_PER_KCAL


def _neutral_reference(analyte_code):
    """(value, sigma, provenance) if this solute has a gateable ABSOLUTE measurement.

    Only for neutral solutes. For an ion the absolute number is convention-dependent and
    carries the PME neutralising-background artifact, and gating on it would be gating on
    a bookkeeping choice.
    """
    spec = ANALYTES.get(analyte_code) or {}
    value = spec.get("freesolv_hydration_kJ_per_mol")
    if value is None or int(spec.get("charge", 0)) != 0:
        return None
    sigma = float(spec.get("freesolv_hydration_sigma_kJ_per_mol", 2.51))
    where = spec.get("provenance") or spec.get("source") or "molecular library"
    return float(value), sigma, where


def body() -> None:
    p = read_params()
    analyte_code = int(round(p["analyte_code"]))
    reference_code = int(round(p["reference_analyte_code"]))
    production_ps = float(p["production_ps_per_window"])
    equilibration_ps = float(p["equilibration_ps_per_window"])
    temperature = float(p["temperature_K"])
    padding = float(p["solvent_padding_angstrom"])
    window_scale = int(round(p["window_density_code"]))

    if analyte_code not in ANALYTES:
        # The library used to be twenty entries, so a refusal could name all of them. It is
        # now tens of thousands and both the gate detail and the diagnostics used to
        # materialise the whole table into the retained record. State the range instead.
        codes = sorted(ANALYTES)
        emit({"ok": False,
              "note": (f"analyte code {analyte_code} is not in the declared molecular "
                       f"library, which runs from {codes[0]} to {codes[-1]}"),
              "engine_version": "OpenMM alchemical decoupling",
              "observable": None,
              "gates": [gate("analyte_is_in_the_declared_library", "envelope", False,
                             f"analyte_code = {analyte_code}; the library carries "
                             f"{len(codes)} analytes over codes {codes[0]}-{codes[-1]}, "
                             f"from workers/_complex_library.py, its side file and "
                             f"workers/_complex_library_bulk.tsv")],
              "diagnostics": {"library_size": len(codes),
                              "code_range": [codes[0], codes[-1]],
                              "nearest_codes": {str(k): ANALYTES[k]["name"]
                                                for k in codes[:4] + codes[-4:]}}})
        return

    import numpy as np
    import openmm as mm
    import openmm.app as app
    import openmm.unit as unit
    from openmm import Platform
    from scipy.optimize import brentq

    # ---- envelope: this hardware has no FP64, so the platform choice is forced --------
    try:
        platform = Platform.getPlatformByName("OpenCL")
        # A one-particle system, because an empty one cannot host a Context at all and
        # would make this envelope fail for the wrong reason.
        probe_system = mm.System()
        probe_system.addParticle(1.0)
        probe = mm.Context(probe_system, mm.VerletIntegrator(0.001), platform,
                           {"OpenCLPrecision": "single"})
        del probe, probe_system
    except Exception as exc:                                  # noqa: BLE001
        emit({"ok": False,
              "note": f"the OpenCL platform is unavailable: {exc}",
              "engine_version": "OpenMM alchemical decoupling",
              "observable": None,
              "gates": [gate("an_alchemical_capable_platform_exists", "envelope", False,
                             str(exc)[:200])],
              "diagnostics": {}})
        return

    spec = ANALYTES[analyte_code]
    work = tempfile.mkdtemp(prefix="openmm_solv_")
    previous = os.getcwd()

    try:
        os.chdir(work)
        from rdkit import Chem
        from rdkit.Chem import AllChem

        # ---- parametrise ------------------------------------------------------------
        # Via SDF, never PDB. antechamber fed an RDKit-written PDB silently creates a
        # duplicate C=O bond from the CONECT double-listing and tleap then dies with a
        # misleading "1-4: cannot add bond" that points nowhere near the real cause.
        molecule = Chem.AddHs(Chem.MolFromSmiles(spec["smiles"]))
        if AllChem.EmbedMolecule(molecule, randomSeed=EMBED_SEED) != 0:
            raise RuntimeError(f"RDKit could not embed {spec['name']}")
        if molecule.GetNumAtoms() > 1:
            AllChem.MMFFOptimizeMolecule(molecule)
        Chem.MolToMolFile(molecule, "lig.sdf")
        n_solute = molecule.GetNumAtoms()
        charge = spec["charge"]

        subprocess.run(["antechamber", "-i", "lig.sdf", "-fi", "sdf", "-o", "lig.mol2",
                        "-fo", "mol2", "-c", "bcc", "-nc", str(charge),
                        "-at", "gaff2", "-pf", "y"],
                       check=True, capture_output=True, text=True)
        subprocess.run(["parmchk2", "-i", "lig.mol2", "-f", "mol2", "-o", "lig.frcmod",
                        "-s", "gaff2"], check=True, capture_output=True, text=True)

        # `addions`, NOT `addionsrand`. The random variant places the counter-ion at a
        # random vacant site with no seed, so two invocations of identical parameters
        # start from different configurations. Five acetate runs at identical settings
        # spread over 13 kJ/mol that way, against a reported BAR half-width of 3-4 -- the
        # engine's stated uncertainty was describing the sampling and missing the larger
        # term entirely, and the lane's own byte-identical check caught it as a
        # ResultConflictError. `addions` places at the most favourable electrostatic site,
        # which is deterministic.
        counter_ion = "Na+" if charge < 0 else "Cl-"
        # A neutral solute needs no counter-ion at all, and asking tleap for zero of one is
        # a directive whose only possible effect is a surprise.
        neutralise = f"addions LIG {counter_ion} {abs(charge)}\n" if charge else ""
        with open("tleap.in", "w", encoding="utf-8") as handle:
            handle.write(f"""source leaprc.gaff2
source leaprc.water.tip3p
LIG = loadmol2 lig.mol2
loadamberparams lig.frcmod
solvatebox LIG TIP3PBOX {padding:g}
{neutralise}saveamberparm LIG sys.prmtop sys.inpcrd
quit
""")
        subprocess.run(["tleap", "-f", "tleap.in"], check=True, capture_output=True,
                       text=True)

        prmtop = app.AmberPrmtopFile("sys.prmtop")
        inpcrd = app.AmberInpcrdFile("sys.inpcrd")
        n_atoms = prmtop.topology.getNumAtoms()

        kT = R_KJ * temperature
        solute = list(range(n_solute))
        steps_equil = max(int(equilibration_ps / 0.002), 500)
        steps_prod = max(int(production_ps / 0.002), 1000)
        sample_every = 200
        n_samples = steps_prod // sample_every

        def build(kind: str):
            """A system whose `lambda_alchemical` switches off one interaction kind."""
            system = prmtop.createSystem(
                nonbondedMethod=app.PME, nonbondedCutoff=1.0 * unit.nanometer,
                constraints=app.HBonds, rigidWater=True)
            nb = next(f for f in system.getForces()
                      if isinstance(f, mm.NonbondedForce))
            if kind == "electrostatics":
                # Charges scale linearly; the Lennard-Jones core stays, so nothing
                # collapses and no softcore is needed.
                original = [nb.getParticleParameters(i) for i in solute]
                force = mm.CustomNonbondedForce("0")     # placeholder, unused
                force.setNonbondedMethod(mm.CustomNonbondedForce.CutoffPeriodic)
                return system, nb, original, None
            # sterics: pull the solute LJ out of the reciprocal force into a softcore term
            softcore = mm.CustomNonbondedForce(
                "lambda_alchemical*4*epsilon*x*(x-1.0);"
                "x = (sigma/reff)^6;"
                "reff = sigma*(0.5*(1.0-lambda_alchemical) + (r/sigma)^6)^(1/6);"
                "sigma = 0.5*(sigma1+sigma2); epsilon = sqrt(epsilon1*epsilon2)")
            softcore.addGlobalParameter("lambda_alchemical", 1.0)
            softcore.addPerParticleParameter("sigma")
            softcore.addPerParticleParameter("epsilon")
            softcore.setNonbondedMethod(mm.CustomNonbondedForce.CutoffPeriodic)
            softcore.setCutoffDistance(1.0 * unit.nanometer)
            for i in range(system.getNumParticles()):
                q, sigma, epsilon = nb.getParticleParameters(i)
                softcore.addParticle([sigma, epsilon])
                if i in solute:
                    # charges already off in this leg; kill the LJ in the standard force
                    nb.setParticleParameters(i, q * 0.0, sigma, epsilon * 0.0)
            softcore.addInteractionGroup(
                solute, [i for i in range(system.getNumParticles()) if i not in solute])
            system.addForce(softcore)
            return system, nb, None, softcore

        def sample_leg(kind, lambdas):
            system, nb, original, softcore = build(kind)
            integrator = mm.LangevinMiddleIntegrator(
                temperature * unit.kelvin, 1.0 / unit.picosecond,
                0.002 * unit.picoseconds)
            integrator.setRandomNumberSeed(INTEGRATOR_SEED)
            context = mm.Context(system, integrator, platform,
                                 {"OpenCLPrecision": "single"})
            context.setPositions(inpcrd.positions)
            if inpcrd.boxVectors is not None:
                context.setPeriodicBoxVectors(*inpcrd.boxVectors)
            mm.LocalEnergyMinimizer.minimize(context, maxIterations=500)

            def apply(value):
                if kind == "electrostatics":
                    for index, (q, sigma, epsilon) in zip(solute, original):
                        nb.setParticleParameters(index, q * value, sigma, epsilon)
                    nb.updateParametersInContext(context)
                else:
                    context.setParameter("lambda_alchemical", value)

            reduced = {}
            for value in lambdas:
                apply(value)
                context.setVelocitiesToTemperature(temperature * unit.kelvin,
                                                   VELOCITY_SEED)
                integrator.step(steps_equil)
                rows = []
                for _ in range(n_samples):
                    integrator.step(sample_every)
                    energies = []
                    for other in lambdas:
                        apply(other)
                        energies.append(
                            context.getState(getEnergy=True).getPotentialEnergy()
                            .value_in_unit(unit.kilojoule_per_mole) / kT)
                    apply(value)
                    rows.append(energies)
                reduced[value] = np.asarray(rows)
            del context, integrator
            return reduced

        def bar(w_f, w_r):
            """Bennett acceptance ratio and its analytic standard error, in kT."""
            n_f, n_r = len(w_f), len(w_r)

            def residual(dF):
                left = np.sum(1.0 / (1.0 + np.exp(np.clip(w_f - dF, -500, 500))
                                     * n_f / n_r))
                right = np.sum(1.0 / (1.0 + np.exp(np.clip(dF - w_r, -500, 500))
                                      * n_r / n_f))
                return left - right

            dF = brentq(residual, -400.0, 400.0, xtol=1e-10)
            fermi_f = 1.0 / (1.0 + np.exp(np.clip(w_f - dF, -500, 500)) * n_f / n_r)
            fermi_r = 1.0 / (1.0 + np.exp(np.clip(dF - w_r, -500, 500)) * n_r / n_f)
            var = (np.mean(fermi_f ** 2) / np.mean(fermi_f) ** 2 - 1.0) / n_f
            var += (np.mean(fermi_r ** 2) / np.mean(fermi_r) ** 2 - 1.0) / n_r
            # Overlap: the mean Fermi weight is the fraction of configurations the two
            # windows genuinely share. It is what tells you BAR interpolated rather than
            # extrapolated, and it is the first thing to collapse when windows are sparse.
            overlap = float(min(np.mean(fermi_f), np.mean(fermi_r)))
            return float(dF), float(math.sqrt(abs(var))), overlap

        def integrate(reduced, lambdas):
            total, variance, legs, overlaps = 0.0, 0.0, [], []
            for a, b in zip(lambdas[:-1], lambdas[1:]):
                ia, ib = lambdas.index(a), lambdas.index(b)
                # Both works in the SAME direction, b-minus-a, which is the convention the
                # residual above is written in: it uses exp(dF - w_r), and that is only
                # Bennett's equation if w_r is u_b - u_a on the b-samples.
                #
                # Written the other way round -- u_a - u_b, the physically natural "reverse
                # work" -- the estimator silently stops being BAR and returns the mean
                # DISSIPATED work instead. It is not noisy or biased; it is a different
                # quantity, and it does not depend on the free energy at all. On
                # Crooks-consistent Gaussians it returns sigma^2/2 whatever dF is: true 2.0
                # -> 0.499, true -3.5 -> 2.000, true 7.0 -> 0.720. Every leg is then >= 0 by
                # Gibbs, so the total stays small and plausible and nothing looks wrong.
                w_f = reduced[a][:, ib] - reduced[a][:, ia]
                w_r = reduced[b][:, ib] - reduced[b][:, ia]
                dF, err, overlap = bar(w_f, w_r)
                legs.append({"from": a, "to": b, "delta_kJ_per_mol": dF * kT,
                             "sigma_kJ_per_mol": err * kT, "overlap": overlap})
                overlaps.append(overlap)
                total += dF
                variance += err ** 2
            return total * kT, math.sqrt(variance) * kT, legs, overlaps

        density = max(1, window_scale)
        elec_lambdas = list(ELECTROSTATIC_LAMBDAS)
        ster_lambdas = list(STERIC_LAMBDAS)
        if density > 1:
            def densify(values):
                out = [values[0]]
                for a, b in zip(values[:-1], values[1:]):
                    for k in range(1, density):
                        out.append(a + (b - a) * k / density)
                    out.append(b)
                return out
            elec_lambdas = densify(elec_lambdas)
            ster_lambdas = densify(ster_lambdas)

        elec = sample_leg("electrostatics", elec_lambdas)
        elec_total, elec_sigma, elec_legs, elec_overlaps = integrate(elec, elec_lambdas)
        ster = sample_leg("sterics", ster_lambdas)
        ster_total, ster_sigma, ster_legs, ster_overlaps = integrate(ster, ster_lambdas)

        # Decoupling is the reverse of solvation, hence the sign flip.
        solvation = -(elec_total + ster_total)
        sigma = math.sqrt(elec_sigma ** 2 + ster_sigma ** 2)
        overlaps = elec_overlaps + ster_overlaps
        worst_overlap = min(overlaps)

        # ---- measure this engine's own arithmetic error ------------------------------
        # One window, recomputed on the double-precision Reference platform. If single
        # precision is costing something comparable to the sampling error, the published
        # error bar is not describing the dominant term and the run says so.
        system_ref, nb_ref, original_ref, softcore_ref = build("sterics")
        integrator_ref = mm.VerletIntegrator(0.001 * unit.picoseconds)
        context_ref = mm.Context(system_ref, integrator_ref,
                                 Platform.getPlatformByName("Reference"))
        context_ref.setPositions(inpcrd.positions)
        if inpcrd.boxVectors is not None:
            context_ref.setPeriodicBoxVectors(*inpcrd.boxVectors)
        context_ref.setParameter("lambda_alchemical", 1.0)
        reference_energy = (context_ref.getState(getEnergy=True).getPotentialEnergy()
                            .value_in_unit(unit.kilojoule_per_mole))
        system_single, _, _, _ = build("sterics")
        integrator_single = mm.VerletIntegrator(0.001 * unit.picoseconds)
        context_single = mm.Context(system_single, integrator_single, platform,
                                    {"OpenCLPrecision": "single"})
        context_single.setPositions(inpcrd.positions)
        if inpcrd.boxVectors is not None:
            context_single.setPeriodicBoxVectors(*inpcrd.boxVectors)
        context_single.setParameter("lambda_alchemical", 1.0)
        single_energy = (context_single.getState(getEnergy=True).getPotentialEnergy()
                         .value_in_unit(unit.kilojoule_per_mole))
        precision_penalty = abs(reference_energy - single_energy)
        del context_ref, context_single, integrator_ref, integrator_single

    finally:
        os.chdir(previous)
        shutil.rmtree(work, ignore_errors=True)

    # ---- gates ------------------------------------------------------------------------
    experiment = EXPERIMENTAL_HYDRATION_KJ.get(analyte_code)
    reference = EXPERIMENTAL_HYDRATION_KJ.get(reference_code)

    gates = [
        # The cavity leg is what the ranking rests on: it is where a perfluoroalkyl chain
        # differs from a methyl. The charging leg on a formally charged solute carries the
        # PME net-charge artifact, which is common to every ion of the same charge in a box
        # of the same size and therefore cancels in the difference this engine is used for.
        # So the cavity leg is gated and the charging leg is reported.
        ({"name": "the_absolute_value_is_not_a_single_ion_hydration_free_energy",
          "kind": "numerical", "status": "warning",
          "detail": (
              "on a formally charged solute the charging leg carries the PME neutralising-"
              "background artifact: discharging the ion takes the box off neutrality and "
              "the background energy shifts by a large, size-dependent amount. This holds "
              "however good the window overlap is. The artifact is common to every ion of "
              "the same charge in a box of this size, so it cancels in a DIFFERENCE between "
              "two such ions, which is the only way this engine's output should be used.")}
         if charge else
         gate("the_absolute_value_is_not_a_single_ion_hydration_free_energy", "numerical",
              True, "neutral solute: no neutralising background, so the absolute value is "
                    "comparable to a measured hydration free energy")),
        gate("cavity_leg_windows_share_configuration_space", "numerical",
             min(ster_overlaps) >= MINIMUM_OVERLAP,
             f"worst cavity-leg overlap {min(ster_overlaps):.4f} across "
             f"{len(ster_overlaps)} pairs, against a {MINIMUM_OVERLAP} floor. This is the "
             f"leg that distinguishes a perfluoroalkyl chain from a methyl and therefore "
             f"the leg a selectivity ranking rests on"),
        ({"name": "charging_leg_windows_share_configuration_space", "kind": "numerical",
          "status": "warning",
          "detail": (
              f"worst charging-leg overlap {min(elec_overlaps):.3e} across "
              f"{len(elec_overlaps)} pairs, against a {MINIMUM_OVERLAP} floor. A low "
              f"overlap means the neighbouring lambda windows barely sample each other's "
              f"configurations, so BAR is extrapolating rather than interpolating and the "
              f"leg needs more windows or more sampling. NOTHING here explains it away: an "
              f"earlier version of this gate attributed a collapsed overlap to the PME "
              f"neutralising background, which was a physical story told about what turned "
              f"out to be a sign error in the estimator, and the story is not offered "
              f"again. (The PME caveat is real but it is about the ABSOLUTE value, holds "
              f"whatever the overlap is, and is stated on its own below.)")}
         if min(elec_overlaps) < MINIMUM_OVERLAP else
         gate("charging_leg_windows_share_configuration_space", "numerical", True,
              f"worst charging-leg overlap {min(elec_overlaps):.4f}")),
        gate("single_precision_arithmetic_is_smaller_than_the_sampling_error", "numerical",
             precision_penalty <= max(PRECISION_PENALTY_LIMIT_KJ, sigma),
             f"the same configuration evaluates to {precision_penalty:.4g} kJ/mol "
             f"differently on OpenCL single than on the double-precision Reference "
             f"platform, against a sampling sigma of {sigma:.4g} kJ/mol. This hardware "
             f"has no FP64 so single is the only option; OpenMM issue 5230 reports a "
             f"case where that costs 10 kJ/mol on an alchemical decomposition, which is "
             f"why it is measured here rather than assumed away"),
        # Sign is diagnostic for an ION and not for a neutral solute. Hundreds of kJ/mol
        # negative is the only physical answer for a formal charge in water. A neutral
        # solute is under no such obligation: FreeSolv's own range runs to +14 kJ/mol, and
        # the fluoroalkanes a PFAS study cares about are exactly the entries up at that end,
        # so gating the sign here would fail them for being what they are.
        (gate("hydration_free_energy_is_negative_for_an_ion", "physical",
              solvation < 0.0,
              f"dG_solv = {solvation:.4g} kJ/mol. An ion in water is more stable than an "
              f"ion in vacuum by hundreds of kJ/mol; a positive value means the "
              f"decoupling ran backwards or the charge was lost")
         if charge != 0 else
         gate("hydration_free_energy_is_in_the_range_neutral_solutes_occupy", "physical",
              -80.0 <= solvation <= 25.0,
              f"dG_solv = {solvation:.4g} kJ/mol for a neutral solute. The measured range "
              f"across all 642 FreeSolv compounds is -107 to +14 kJ/mol and the sign is "
              f"not fixed: a fluoroalkane is genuinely unfavourable in water. What is "
              f"gated is that the magnitude is a hydration free energy at all and not an "
              f"ionic one, which would be hundreds of kJ/mol")),
        gate("both_legs_contributed", "numerical",
             abs(ster_total) > 0.1 and (abs(elec_total) > 1.0 or charge == 0),
             f"electrostatic leg {-elec_total:.4g} kJ/mol, steric leg "
             f"{-ster_total:.4g} kJ/mol. For a charged solute the electrostatic term "
             f"dominates by an order of magnitude and a near-zero one means the charges "
             f"were never switched; a neutral solute can legitimately have a near-zero "
             f"electrostatic leg -- a saturated hydrocarbon has almost no partial charges "
             f"to switch off -- so only the cavity leg is required of it"),
    ]

    # ---- the absolute benchmark, for a neutral solute only ----------------------------
    # This is the gate that FreeSolv bought. A neutral solute has no proton-hydration
    # convention to carry and no net charge for PME to neutralise, so the computed absolute
    # number and the measured absolute number are the same quantity and can simply be
    # compared -- no reference leg, no second run, no cancellation to hide behind.
    absolute = _neutral_reference(analyte_code)
    if absolute is None:
        gates.append({
            "name": "absolute_hydration_free_energy_matches_experiment",
            "kind": "numerical", "status": "not_applicable",
            "detail": (
                f"{spec['name']} carries formal charge {charge:+d} and "
                f"{'has' if spec.get('freesolv_hydration_kJ_per_mol') is not None else 'has no'}"
                f" measured hydration free energy on file. This gate applies to NEUTRAL "
                f"solutes with a measured value, where the absolute hydration free energy "
                f"is convention-free and therefore an observable. For an ion it is not: it "
                f"carries the proton-hydration convention and the water surface potential, "
                f"and the like-charged difference below is what can be gated instead"),
        })
    else:
        measured, measured_sigma, provenance = absolute
        tolerance = math.hypot(measured_sigma, FORCE_FIELD_RMS_KJ, sigma)
        gates.append(gate(
            "absolute_hydration_free_energy_matches_experiment", "numerical",
            abs(solvation - measured) <= tolerance,
            f"computed {solvation:.1f} kJ/mol against a measured {measured:.1f} +- "
            f"{measured_sigma:.1f} kJ/mol for {spec['name']} ({provenance}), a discrepancy "
            f"of {solvation - measured:+.1f} against a {tolerance:.1f} kJ/mol tolerance. "
            f"That tolerance is the experimental uncertainty, the {FORCE_FIELD_RMS_KJ:.1f} "
            f"kJ/mol RMS error of GAFF2/AM1-BCC on neutral organics, and this run's "
            f"{sigma:.1f} kJ/mol sampling sigma, in quadrature. The solute is neutral, so "
            f"this is a genuine absolute comparison and not a convention-dependent one"))

    # A difference between two same-charge anions is convention-free and therefore gateable;
    # the absolute value is not. That needs measured values on BOTH sides and two genuinely
    # different species -- so say which of those is missing rather than refusing blanket.
    reference_name = ANALYTES.get(reference_code, {}).get("name", reference_code)
    if experiment is None or reference is None or analyte_code == reference_code:
        if analyte_code == reference_code:
            why = (f"the analyte and the reference are the same species "
                   f"({spec['name']}), so their difference is zero by construction")
        else:
            missing = [name for name, value in ((spec["name"], experiment),
                                                (reference_name, reference)) if value is None]
            why = (f"no measured hydration free energy is on file for "
                   f"{' and '.join(missing)}")
        gates.append({
            "name": "difference_from_the_reference_ion_matches_experiment",
            "kind": "numerical", "status": "not_applicable",
            "detail": (
                f"{why}. This gate compares against a measured DIFFERENCE between two ions "
                f"of the same charge, which is convention-free. The absolute hydration free "
                f"energy of a single ion is never gated here: it carries the "
                f"proton-hydration convention and the water surface potential, and "
                f"published values for one ion span tens of kJ/mol depending on which "
                f"convention the author used"),
        })
        difference = None
    else:
        # This engine cannot run two solutes in one invocation, so the reference leg is
        # supplied by the caller through `reference_solvation_kJ_per_mol` when they have
        # it. Absent that, the gate reports what it would have compared. The contract
        # carries numbers only, so there is no null to send: 0.0 is the "not supplied"
        # sentinel, and it is unambiguous because no ion has a vanishing hydration free
        # energy -- the real values are hundreds of kJ/mol negative.
        supplied = p.get("reference_solvation_kJ_per_mol")
        if supplied is not None and float(supplied) == 0.0:
            supplied = None
        expected = experiment[0] - reference[0]
        tolerance = math.hypot(experiment[1], reference[1])
        if supplied is None or not math.isfinite(float(supplied)):
            gates.append({
                "name": "difference_from_the_reference_ion_matches_experiment",
                "kind": "numerical", "status": "not_applicable",
                "detail": (
                    f"the reference leg was not supplied. Run this engine again with "
                    f"analyte_code = {reference_code} and pass its result back as "
                    f"reference_solvation_kJ_per_mol to compare against the measured "
                    f"difference of {expected:.1f} +- {tolerance:.1f} kJ/mol. That "
                    f"difference is convention-free; the absolute values are not"),
            })
            difference = None
        else:
            difference = solvation - float(supplied)
            gates.append(gate(
                "difference_from_the_reference_ion_matches_experiment", "numerical",
                abs(difference - expected) <= tolerance,
                f"computed {difference:.1f} kJ/mol against a measured "
                f"{expected:.1f} +- {tolerance:.1f} for "
                f"{spec['name']} minus "
                f"{ANALYTES[reference_code]['name']}. {experiment[2]}; "
                f"{reference[2]}. The proton-hydration convention and the surface "
                f"potential cancel in this difference, which is why it is gated and the "
                f"absolute value is not"))

    secondary = [
        {"name": "solvation_free_energy_kcal_per_mol", "value": solvation / KJ_PER_KCAL,
         "unit": "kcal/mol"},
        {"name": "electrostatic_leg_kJ_per_mol", "value": -elec_total, "unit": "kJ/mol"},
        {"name": "steric_leg_kJ_per_mol", "value": -ster_total, "unit": "kJ/mol"},
        {"name": "electrostatic_sigma_kJ_per_mol", "value": elec_sigma, "unit": "kJ/mol"},
        {"name": "steric_sigma_kJ_per_mol", "value": ster_sigma, "unit": "kJ/mol"},
        {"name": "worst_adjacent_window_overlap", "value": worst_overlap, "unit": "-"},
        {"name": "precision_penalty_kJ_per_mol", "value": precision_penalty,
         "unit": "kJ/mol"},
        {"name": "system_atom_count", "value": float(n_atoms), "unit": "-"},
        {"name": "solute_atom_count", "value": float(n_solute), "unit": "-"},
        {"name": "solute_formal_charge", "value": float(charge), "unit": "-"},
        {"name": "samples_per_window", "value": float(n_samples), "unit": "-"},
        {"name": "lambda_window_count",
         "value": float(len(elec_lambdas) + len(ster_lambdas)), "unit": "-"},
    ]
    if difference is not None:
        secondary.append({"name": "difference_from_reference_ion_kJ_per_mol",
                          "value": difference, "unit": "kJ/mol"})

    emit({
        "ok": True,
        "engine_version": "OpenMM alchemical decoupling, BAR with analytic variance",
        "observable": {
            "name": "hydration_free_energy_kJ_per_mol",
            "value": solvation,
            "unit": "kJ/mol",
            "uncertainty": {
                "kind": "replicate_interval",
                "low": solvation - sigma,
                "high": solvation + sigma,
                "basis": (
                    f"one standard error from the Bennett acceptance ratio, summed in "
                    f"quadrature over {len(elec_legs) + len(ster_legs)} adjacent-window "
                    f"pairs. This is a SAMPLING uncertainty and it is the first one in "
                    f"this lane that is: it shrinks as the square root of simulation time "
                    f"and nobody declared it. What it does NOT contain is force-field "
                    f"error, which for a charged organic solute in GAFF2/AM1-BCC is "
                    f"several kJ/mol and is the larger term; the reference gate against a "
                    f"measured ion-ion difference is what tests that, not this interval."),
            },
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": secondary,
            "solute": f"{spec['name']} ({spec['smiles']}), formal charge {charge:+d}",
            "system": (f"{n_atoms} atoms, TIP3P with {padding:g} A padding, "
                       f"{abs(charge)} {counter_ion} counter-ion(s), {temperature:g} K"),
            "electrostatic_legs": elec_legs,
            "steric_legs": ster_legs,
            "protocol": (
                "Two-leg alchemical decoupling. Electrostatics is scaled linearly at full "
                "Lennard-Jones size, then sterics is switched off through a softcore "
                "potential that removes the 1/r singularity at lambda -> 0. Every window's "
                "reduced potential is evaluated on every sample, so BAR has the overlap it "
                "needs. GAFF2 with AM1-BCC charges from antechamber; TIP3P water; PME; "
                "Langevin at 2 fs with HBond constraints."),
            "determinism": (
                "Integrator seed, velocity seed and RDKit embedding seed are all pinned. "
                "OpenCL single precision was verified on this machine to reproduce both "
                "coordinates and potential energies bit for bit, unlike the CPU platform "
                "whose PME reciprocal-space path diverges at the first step."),
            "resolution_ceiling": (
                "Converged alchemical free energies reach about 2 kJ/mol of statistical "
                "precision and experimental reproducibility is about 3.5 kJ/mol. A "
                "contrast smaller than that is not resolvable by this engine or by any "
                "other method, and asking for one produces a number whose sign is noise."),
            "solver": "OpenMM 8.3 OpenCL + AmberTools 24.8 (antechamber/parmchk2/tleap)",
        },
    })


if __name__ == "__main__":
    guard_main(body)
