#!/usr/bin/env python3
"""Adsorbate vibrational entropy and zero-point energy, from the same UMA/OC20 potential.

Runs in the same `uma` conda environment and loads the same UMA-S-1p1 checkpoint as
`uma_surface`, on the same `oc20` task head, and rebuilds the same slab. It adds the one
thing `uma_surface` cannot supply and every downstream use of it needs.

WHY THIS EXISTS
---------------
`uma_surface` returns an ELECTRONIC energy difference. A microkinetic model needs a free
energy, and the two differ by a zero-point correction and an entropy term. Where a
microkinetic chain does not have them it must adopt a convention, and the usual convention
is that an adsorbed molecule has no vibrational entropy at all -- it is "frozen" on the
surface, so dG_ads = dE_ads + T*S_gas.

That convention is not small and it is not uniform. Measured with `pmutt_thermo` on this
machine for CO at 500 K, holding everything else fixed, giving the adsorbate five modes
instead of zero moves its entropy by 29.9 J/mol/K at 500 cm^-1 and by 122.2 J/mol/K at
50 cm^-1 -- 0.155 to 0.633 eV at that temperature. A bracket that wide cannot rank two
catalysts, because the equilibrium constant it feeds is exponential in it.

This engine replaces the bracket with a number, and the number is SYSTEM-DEPENDENT rather
than a constant that could be assumed once. Measured here at 500 K:

    CO/Pt(111) atop   74.5 J/mol/K        CO/Pd(111) atop   90.2 J/mol/K
                                          CO/Pd(111) fcc    62.0 J/mol/K

State the comparison carefully, because an adversarial review caught the first version of
this docstring getting it wrong. Atop-to-atop, Pd exceeds Pt by 15.7 J/mol/K. But at the
sites experiment actually finds occupied at low coverage -- atop on Pt, the three-fold
hollow on Pd -- Pd sits 12.5 J/mol/K BELOW Pt, the opposite sign. The spread is dominated
by SITE, not by metal: a hollow-bound CO is laterally confined and its frustrated
translations stiffen from 24 to 137 cm^-1.

So the defensible claim is the weaker and more useful one: this term varies by 28 J/mol/K
(0.15 eV at 500 K, a factor of 33 in an adsorption equilibrium constant) across
configurations a catalysis study would legitimately compare, and no single assumed value
can stand in for it. Which way any particular ranking moves depends on which sites are
occupied, and that is a question for the study, not for this engine.

WHAT IS COMPUTED
----------------
A PARTIAL Hessian: only the adsorbate degrees of freedom are displaced, with the slab held
at its relaxed positions. That is the standard surface-science approximation and it is what
keeps the cost at 45 seconds rather than fifteen minutes.

It is an approximation with a measured size, and the first version of this file claimed
wrongly that the metal contribution "cancels between the clean slab and the adslab". An
adversarial review performed that cancellation -- recomputing S(adslab) - S(clean slab)
with the top metal layer free -- and it does not: CO/Pt(111) moves 74.5 to 79.0
(+4.5 J/mol/K) and CO/Al(111) moves 94.7 to 105.5 (+10.8). The reason is physical: the
frustrated translations at 24-51 cm^-1 lie inside the acoustic band of every one of the
nine metals, and on the lighter ones (Al, Cu, Ni) the frustrated rotation and metal-carbon
stretch do too. The error is largest where the adsorbate and metal masses are comparable,
which in this domain means CO, N, O and OH on aluminium. Only the top layer was freed in
that probe, so +4.5 and +10.8 are lower bounds. This is a declared exclusion, not a
correction applied here.

From the resulting frequencies, `ase.thermochemistry.HarmonicThermo` gives:

    S_vib(T)   the vibrational entropy, which is the primary observable
    ZPE        sum(h*nu)/2, which is what turns `uma_surface`'s dE into a dH

WHERE THIS BREAKS, AND WHY THE ENVELOPE IS WHERE IT IS
------------------------------------------------------
The harmonic approximation is worst exactly where this quantity is largest. About two
thirds of S_vib comes from the two frustrated translations, which on these systems land at
26-48 cm^-1; at 500 K those have h*nu/kT of 0.07-0.14, meaning they are barely quantised
and are really hindered translations on a corrugated surface, not harmonic oscillators.
A mode that soft is closer to a free 2-D translator than to a spring.

So the envelope refuses a run whose softest real mode has h*nu/kT below
`SOFT_MODE_FLOOR`, rather than returning a number the model cannot support. Below that
floor the honest statement is a bound, not a value, and the engine says so and publishes
the free-translator ceiling instead of pretending.

THE BENCHMARK IS A DIFFERENT OBSERVABLE FROM THE ANSWER
--------------------------------------------------------
The entropy itself has no direct measurement to check against on a per-system basis, so
the reference gate uses the frequencies, which do: the internal stretch of an adsorbed
diatomic is measured to a few cm^-1 by infrared reflection-absorption spectroscopy. A
computed stretch that lands on the measured one is evidence the curvature of the potential
is right, which is what the entropy integrates. This engine will report a red-shift against
experiment because the underlying DFT is RPBE and RPBE red-shifts the CO stretch; that is a
known, quantified, declared bias, not a bug, and the tolerance covers it.
"""

from __future__ import annotations

import math
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import (emit, gate, guard_main, read_params,  # noqa: E402
                   refinement_uncertainty)
from uma_surface import (ADSORBATE_GEOMETRY, ADSORBATES, FACETS,  # noqa: E402
                         INITIAL_HEIGHT, METALS, SITES)

# Physical constants, in the units this file mixes.
EV_PER_CM1 = 1.239841984e-4          # eV per wavenumber
J_PER_MOL_PER_EV = 96485.33212       # J/mol per eV
KB_EV = 8.617333262e-5               # eV/K
R_GAS = 8.31446261815324             # J/(mol K)

# The optimiser has to be tighter than `uma_surface`'s, because a Hessian is a second
# derivative and residual forces enter it directly. At fmax = 0.05 eV/A the softest modes
# came out imaginary on half the systems tried; at 0.01 they do not.
FMAX_EV_PER_ANGSTROM = 0.01
MAX_OPTIMISER_STEPS = 400

# Below this, a mode is not a harmonic oscillator in any useful sense: h*nu/kT this small
# means the level spacing is far under thermal energy and the real motion is a hindered
# translation across the surface corrugation. 0.05 corresponds to 17 cm^-1 at 500 K.
SOFT_MODE_FLOOR = 0.05

# A mode below this magnitude is numerical noise around zero rather than a genuine
# instability, and ase reports it as imaginary. An adversarial review pointed out that
# the original 50 cm^-1 threshold corresponded to a force constant LARGER than that of the
# 47.6 cm^-1 mode this engine publishes as real on Pt(111) -- so a genuine instability of
# the same stiffness as a reported mode was being called noise. The threshold is now below
# every mode any accepted run has published.
IMAGINARY_TOLERANCE_CM1 = 20.0

# Copied from `uma_surface`, and dropped here by mistake in the first version. Without it
# this engine published a vibrational entropy of 43.9 J/mol/K for H2O sitting 4.06 Angstrom
# above Pt(111) -- desorbed, with four imaginary modes -- and called it `supported`. There
# is no adsorbate entropy for a molecule that is not adsorbed.
BONDED_DISTANCE_ANGSTROM = 3.0

# Also from `uma_surface`, and for the same stated reason: a perfectly symmetric start is a
# stationary point the optimiser cannot leave, so a site-stability check on one passes by
# construction even when the site is a saddle. The adsorbate starts slightly off-site.
SITE_JITTER_ANGSTROM = 0.10
SITE_DRIFT_LIMIT = 0.15          # in units of the nearest-neighbour metal distance

# Finite-difference displacements for the refinement ladder, in Angstrom. Central
# differences, so the truncation error is O(delta^2) and the round-off error grows as
# 1/delta -- this brackets the useful window from both sides.
DELTA_LADDER = (0.005, 0.01, 0.02)

# ---------------------------------------------------------------- external benchmarks
# Internal-stretch wavenumbers of adsorbed diatomics, by infrared reflection-absorption
# spectroscopy at low coverage. These are among the best-measured numbers in surface
# science, good to a few cm^-1, which is why they make a usable reference for a quantity
# whose own uncertainty is tens of percent.
#
#   key: (Z, facet, adsorbate, site) -> (nu_exp_cm1, tolerance_cm1, provenance)
#
# The tolerance is dominated by the functional, not by the measurement. RPBE over-binds
# the CO 2-pi* and red-shifts the internal stretch by 50-100 cm^-1 against experiment; the
# window is set to cover that known bias, so the gate tests whether the potential is
# behaving like the RPBE it was fitted to, not whether RPBE is right.
EXPERIMENTAL_STRETCH = {
    (78, 111, "CO", "ontop"): (
        2100.0, 130.0,
        "CO/Pt(111) atop at low coverage: 2100 cm^-1 by IRAS (Hayden & Bradshaw, Surf. "
        "Sci. 125 (1983) 787). The window covers the one-sided RPBE red-shift."),
    (29, 111, "CO", "ontop"): (
        2070.0, 120.0,
        "CO/Cu(111) atop: 2070-2076 cm^-1 by IRAS and EELS at low coverage."),
    (46, 111, "CO", "fcc"): (
        1840.0, 120.0,
        "CO/Pd(111) three-fold hollow, the site experiment finds occupied below about "
        "0.5 ML: 1830-1850 cm^-1 by IRAS. The window is narrowed from an earlier 150 so "
        "that it cannot overlap the atop band -- an adversarial review pointed out that "
        "overlapping windows let one computed number satisfy both site assignments, which "
        "destroys the only thing this benchmark is for."),
}

# Deliberately NOT tabulated, and the reasons are the point:
#
#   (78, 111, "CO", "fcc")   The first version carried 1840 +- 150 here with provenance
#       that admitted no one had measured it on this system -- a fabricated reference that
#       then certified a computed 1742 cm^-1 as agreeing with spectroscopy. A benchmark
#       nobody measured is worse than no benchmark, so the entry is gone and a hollow-site
#       run on Pt now reports `not_applicable` and publishes its frequencies unchecked.
#
#   (46, 111, "CO", "ontop") The 2080 cm^-1 atop band on Pd(111) is a high-coverage
#       feature, seen above roughly 0.5-0.6 ML. This engine's default cell is 0.25 ML, so
#       comparing against it would be a coverage mismatch of exactly the kind `uma_surface`
#       withdraws its own comparison for. The frequencies are still published.

# Campbell and Sellers, J. Am. Chem. Soc. 134 (2012) 18109: across a large set of
# molecularly adsorbed species, the adsorbed-state entropy tracks the gas-phase entropy,
# S_ads ~ 0.70 * S_gas - 3.3R. It is a correlation over many systems, not a prediction for
# one, so it is published as an external comparison and never as a pass/fail gate.
CAMPBELL_SELLERS_SLOPE = 0.70
CAMPBELL_SELLERS_INTERCEPT = -3.3 * R_GAS

# Gas-phase standard entropies, J/(mol K), from JANAF, for that comparison only.
GAS_ENTROPY_JANAF = {
    ("CO", 300.0): 197.7, ("CO", 400.0): 206.2, ("CO", 500.0): 212.8,
    ("CO", 600.0): 218.2, ("CO", 700.0): 222.9,
    ("H2O", 300.0): 188.8, ("H2O", 400.0): 198.7, ("H2O", 500.0): 206.5,
    ("H2O", 600.0): 213.1, ("H2O", 700.0): 218.7,
}


def _interpolated_gas_entropy(name: str, temperature: float):
    """JANAF gas entropy at T, linearly between tabulated 100 K steps, or None."""
    grid = sorted(t for (species, t) in GAS_ENTROPY_JANAF if species == name)
    if not grid or not (grid[0] <= temperature <= grid[-1]):
        return None
    lower = max(t for t in grid if t <= temperature)
    upper = min(t for t in grid if t >= temperature)
    if lower == upper:
        return GAS_ENTROPY_JANAF[(name, lower)]
    span = (temperature - lower) / (upper - lower)
    return (GAS_ENTROPY_JANAF[(name, lower)] * (1 - span)
            + GAS_ENTROPY_JANAF[(name, upper)] * span)


def body() -> None:
    p = read_params()
    z = int(round(p["metal_atomic_number"]))
    facet = FACETS.get(int(round(p["facet_code"])))
    adsorbate = ADSORBATES.get(int(round(p["adsorbate_code"])))
    site_code = int(round(p["site_code"]))
    n_cell = int(round(p["supercell_size"]))
    n_layers = int(round(p["n_layers"]))
    n_free = int(round(p["free_layers"]))
    vacuum = float(p["vacuum_angstrom"])
    requested_lattice = float(p["lattice_constant_angstrom"])
    temperature = float(p["temperature_K"])

    # ---- envelope, before the checkpoint is even loaded ----------------------------
    if z not in METALS:
        emit({"ok": False, "note": (
            f"atomic number {z} is not one of the nine fcc metals this engine builds "
            f"slabs for ({', '.join(sorted(METALS.values()))}). ase refuses to guess an "
            f"fcc lattice constant for a metal whose reference state is not fcc, and "
            f"inventing one fabricates a phase."),
            "engine_version": "UMA-S-1p1 oc20 + ase.vibrations",
            "observable": None,
            "gates": [gate("metal_is_an_fcc_metal_inside_the_oc20_distribution",
                           "envelope", False, f"metal_atomic_number = {z}")],
            "diagnostics": {"supported_metals": sorted(METALS.values())}})
        return
    if facet is None or adsorbate is None:
        emit({"ok": False, "note": "unknown facet or adsorbate code",
              "engine_version": "UMA-S-1p1 oc20 + ase.vibrations", "observable": None,
              "gates": [gate("facet_and_adsorbate_are_supported", "envelope", False,
                             f"facet_code/adsorbate_code out of table")],
              "diagnostics": {}})
        return
    site = SITES[facet].get(site_code)
    if site is None:
        emit({"ok": False, "note": (
            f"the ({facet}) surface has no site {site_code}; an hcp hollow exists on "
            f"(111) and not on (100), and asking for one is a request for a geometry "
            f"that does not exist rather than a calculation that is hard"),
            "engine_version": "UMA-S-1p1 oc20 + ase.vibrations", "observable": None,
            "gates": [gate("site_exists_on_the_requested_facet", "envelope", False,
                           f"facet {facet}, site_code {site_code}; available: "
                           f"{SITES[facet]}")],
            "diagnostics": {"available_sites": SITES[facet]}})
        return
    if n_free >= n_layers:
        emit({"ok": False, "note": (
            "every layer is free, so the slab has no bulk-like anchor and can drift or "
            "reconstruct; OC20's convention holds the bottom layers fixed"),
            "engine_version": "UMA-S-1p1 oc20 + ase.vibrations", "observable": None,
            "gates": [gate("at_least_one_layer_is_held_at_bulk_positions", "envelope",
                           False, f"n_layers = {n_layers}, free_layers = {n_free}")],
            "diagnostics": {}})
        return

    # ------------------------------------------------------------------ the calculation
    import numpy as np
    from ase import Atoms
    from ase.build import add_adsorbate, bulk, fcc100, fcc111
    from ase.constraints import FixAtoms
    from ase.optimize import LBFGS
    from ase.thermochemistry import HarmonicThermo
    from ase.vibrations import Vibrations
    from fairchem.core import FAIRChemCalculator, pretrained_mlip

    symbol = METALS[z]
    # ASE's default fcc cell is primitive, whose first cell length is the nearest-neighbour
    # distance. This interface accepts the conventional cubic lattice parameter published
    # by uma_surface, so request ASE's cubic cell explicitly.
    reference_lattice = float(bulk(symbol, crystalstructure="fcc", cubic=True).cell.cellpar()[0])
    if requested_lattice < 0.0 or (requested_lattice > 0.0
                                   and not 0.95 * reference_lattice
                                   <= requested_lattice <= 1.05 * reference_lattice):
        emit({
            "ok": False,
            "note": (
                "a supplied lattice constant must remain within five percent of ASE's "
                f"fcc reference for {symbol}: requested {requested_lattice:.4f} A, "
                f"reference {reference_lattice:.4f} A"),
            "engine_version": "UMA-S-1p1 oc20 + ase.vibrations",
            "observable": None,
            "gates": [gate(
                "supplied_lattice_constant_is_within_the_fcc_material_envelope",
                "envelope", False,
                f"requested {requested_lattice:.4f} A; allowed "
                f"[{0.95 * reference_lattice:.4f}, {1.05 * reference_lattice:.4f}] A")],
            "diagnostics": {},
        })
        return
    lattice_constant = (reference_lattice if requested_lattice == 0.0
                        else requested_lattice)
    lattice_source = ("ASE fcc reference" if requested_lattice == 0.0
                      else "explicit caller-supplied fcc lattice")
    predictor = pretrained_mlip.get_predict_unit("uma-s-1p1", device="cpu")
    calc = FAIRChemCalculator(predictor, task_name="oc20")

    builder = fcc111 if facet == 111 else fcc100
    slab = builder(symbol, size=(n_cell, n_cell, n_layers), vacuum=vacuum,
                   a=lattice_constant)
    slab.pbc = True
    slab.set_constraint(FixAtoms(mask=[t > n_free for t in slab.get_tags()]))
    template_info = dict(slab.info)

    spec = ADSORBATE_GEOMETRY[adsorbate]
    ads = Atoms(symbols=[s for s, _, _, _ in spec],
                positions=[[x, y, zz] for _, x, y, zz in spec])
    info = template_info["adsorbate_info"]
    target = np.dot(np.asarray(info["sites"][site], dtype=float),
                    np.asarray(info["cell"], dtype=float))
    add_adsorbate(slab, ads, INITIAL_HEIGHT[site],
                  position=(target[0] + SITE_JITTER_ANGSTROM,
                            target[1] + 0.6 * SITE_JITTER_ANGSTROM),
                  mol_index=0)
    slab.set_constraint(FixAtoms(mask=[t > n_free for t in slab.get_tags()]))
    slab.calc = calc

    opt = LBFGS(slab, logfile=None)
    opt.run(fmax=FMAX_EV_PER_ANGSTROM, steps=MAX_OPTIMISER_STEPS)
    relax_steps = int(opt.get_number_of_steps())
    residual = float(np.sqrt((slab.get_forces() ** 2).sum(axis=1)).max())
    converged = residual <= FMAX_EV_PER_ANGSTROM * 1.001

    n_ads = len(spec)
    adsorbate_indices = list(range(len(slab) - n_ads, len(slab)))
    metal_indices = list(range(len(slab) - n_ads))
    z_top = float(max(slab.positions[i, 2] for i in metal_indices))
    i_bind = adsorbate_indices[0]
    height = float(slab.positions[i_bind, 2] - z_top)
    bond = float(min(slab.get_distances(i_bind, metal_indices, mic=True)))
    surface_cell = np.asarray(slab.cell)[:2, :2]
    frac = np.linalg.solve(surface_cell.T, slab.positions[i_bind, :2] - target)
    frac -= np.round(frac)
    drift = float(np.linalg.norm(np.dot(frac, surface_cell)))
    nearest_neighbour = float(min(
        slab.get_distances(metal_indices[0], metal_indices[1:], mic=True)))

    if bond > BONDED_DISTANCE_ANGSTROM:
        emit({
            "ok": False,
            "note": (f"the adsorbate relaxed to {bond:.2f} Angstrom from the nearest metal "
                     f"atom, past the {BONDED_DISTANCE_ANGSTROM} Angstrom this stack calls "
                     f"bonded. It desorbed. A vibrational entropy of an adsorbed state is "
                     f"not defined for a molecule that is not adsorbed, and the modes of a "
                     f"desorbed fragment in a periodic box are the box's, not the "
                     f"surface's."),
            "engine_version": "UMA-S-1p1 oc20 + ase.vibrations",
            "observable": None,
            "gates": [gate("adsorbate_is_still_bonded_to_the_surface", "envelope", False,
                           f"nearest metal-adsorbate distance {bond:.3f} A > "
                           f"{BONDED_DISTANCE_ANGSTROM} A; height above the top layer "
                           f"{height:.3f} A")],
            "diagnostics": {"bond_angstrom": bond, "height_angstrom": height,
                            "system": f"{adsorbate} on {symbol}({facet}) {site}"},
        })
        return

    # ---- the ladder: the same Hessian at three finite-difference displacements ------
    workdir = tempfile.mkdtemp(prefix="uma_vib_")
    ladder, labels, rungs = [], [], []
    try:
        for delta in DELTA_LADDER:
            name = os.path.join(workdir, f"vib_{delta:g}")
            vib = Vibrations(slab, indices=adsorbate_indices, name=name, delta=delta)
            vib.run()
            energies = list(vib.get_energies())         # complex; imaginary = unstable
            vib.clean()

            real_ev, imaginary_cm1 = [], []
            for value in energies:
                if abs(getattr(value, "imag", 0.0)) > 1e-12:
                    imaginary_cm1.append(abs(value.imag) / EV_PER_CM1)
                else:
                    real_ev.append(float(value.real))
            real_ev = [e for e in real_ev if e > 0.0]
            if not real_ev:
                raise RuntimeError(
                    f"every mode came out imaginary or zero at delta = {delta} A; the "
                    f"relaxed structure is not a minimum of this potential")
            thermo = HarmonicThermo(real_ev)
            entropy_ev_per_k = float(thermo.get_entropy(temperature, verbose=False))
            rungs.append({
                "delta_angstrom": delta,
                "entropy_J_per_mol_K": entropy_ev_per_k * J_PER_MOL_PER_EV,
                "zero_point_energy_eV": float(thermo.get_ZPE_correction()),
                "wavenumbers_cm-1": sorted(round(e / EV_PER_CM1, 1) for e in real_ev),
                "imaginary_cm-1": sorted(round(v, 1) for v in imaginary_cm1),
            })
            ladder.append(rungs[-1]["entropy_J_per_mol_K"])
            labels.append(f"delta = {delta:g} A")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

    primary = rungs[DELTA_LADDER.index(0.01)]
    entropy = primary["entropy_J_per_mol_K"]
    zpe = primary["zero_point_energy_eV"]
    wavenumbers = primary["wavenumbers_cm-1"]
    imaginary = primary["imaginary_cm-1"]
    softest_cm1 = min(wavenumbers) if wavenumbers else float("nan")
    softest_ratio = softest_cm1 * EV_PER_CM1 / (KB_EV * temperature)

    # A free 2-D translator is the ceiling the soft frustrated modes are heading towards,
    # and it is what the answer should be replaced by when they are too soft to trust.
    mass_amu = sum({"H": 1.008, "C": 12.011, "N": 14.007, "O": 15.999}[s]
                   for s, _, _, _ in spec)
    area_m2 = abs(float(np.linalg.det(np.asarray(slab.cell)[:2, :2]))) * 1e-20
    # Sackur-Tetrode in two dimensions, per mole.
    two_d_translator = R_GAS * (
        math.log(2.0 * math.pi * mass_amu * 1.66053907e-27 * 1.380649e-23
                 * temperature / (6.62607015e-34 ** 2) * area_m2) + 2.0)
    # The 2-D translator replaces the TWO frustrated translations only. An adversarial
    # review showed the first version published it as though it bounded the whole answer,
    # when the remaining modes still contribute -- at 710 K on Pd it was 78.5 against a
    # true bound of 116.7. The honest ceiling is the translator plus the modes it does not
    # replace, and the two softest real modes are the ones it does.
    remaining_ev = sorted(e * EV_PER_CM1 for e in wavenumbers)[2:]
    remaining_entropy = (float(HarmonicThermo(remaining_ev).get_entropy(
        temperature, verbose=False)) * J_PER_MOL_PER_EV) if remaining_ev else 0.0
    soft_mode_ceiling = two_d_translator + remaining_entropy

    uncert = refinement_uncertainty(ladder, labels, "adsorbate vibrational entropy",
                                    value=entropy)
    uncert["basis"] = (
        f"the same partial Hessian recomputed at central-difference displacements of "
        f"{', '.join(f'{d:g}' for d in DELTA_LADDER)} Angstrom. Truncation error falls as "
        f"delta^2 and round-off grows as 1/delta, so this brackets the useful window from "
        f"both sides and the spread is the numerical error on the entropy -- it is NOT the "
        f"error of the harmonic approximation itself, which is far larger and is what the "
        f"soft-mode envelope is about.")

    benchmark = None
    if adsorbate == "CO":
        key = (z, facet, adsorbate, site)
        benchmark = EXPERIMENTAL_STRETCH.get(key)

    gases = _interpolated_gas_entropy(adsorbate, temperature)
    campbell_sellers = (CAMPBELL_SELLERS_SLOPE * gases + CAMPBELL_SELLERS_INTERCEPT
                        if gases is not None else None)

    gates = [
        gate("supplied_lattice_constant_is_within_the_fcc_material_envelope", "envelope",
             True,
             f"{lattice_source}: {lattice_constant:.4f} A against ASE fcc reference "
             f"{reference_lattice:.4f} A"),
        gate("relaxation_reached_the_force_tolerance", "numerical", converged,
             f"residual |F|max = {residual:.4g} eV/A after {relax_steps} steps against a "
             f"{FMAX_EV_PER_ANGSTROM} eV/A tolerance; a Hessian is a second derivative and "
             f"residual forces enter it directly"),
        ({"name": "relaxed_structure_is_a_minimum", "kind": "physical",
          "status": "failed",
          "detail": (f"{len(imaginary)} imaginary mode(s) at "
                     f"{imaginary} cm^-1, beyond the {IMAGINARY_TOLERANCE_CM1:g} cm^-1 "
                     f"noise threshold: this is a saddle point, and a harmonic entropy "
                     f"is not defined on it")}
         if any(v > IMAGINARY_TOLERANCE_CM1 for v in imaginary) else
         gate("relaxed_structure_is_a_minimum", "physical", True,
              f"{len(imaginary)} imaginary mode(s) {imaginary} cm^-1, all within the "
              f"{IMAGINARY_TOLERANCE_CM1:g} cm^-1 numerical-noise threshold")),
        gate("mode_count_matches_the_adsorbate_degrees_of_freedom", "numerical",
             len(wavenumbers) + len(imaginary) == 3 * n_ads,
             f"{len(wavenumbers)} real + {len(imaginary)} imaginary = "
             f"{len(wavenumbers) + len(imaginary)} against 3N = {3 * n_ads} for a "
             f"{n_ads}-atom adsorbate"),
        gate("entropy_is_below_the_free_translator_ceiling", "physical",
             0.0 < entropy <= soft_mode_ceiling,
             f"S_vib = {entropy:.4g} J/mol/K against {soft_mode_ceiling:.4g}, the ceiling "
             f"reached by replacing the two frustrated translations with a free "
             f"two-dimensional translator ({two_d_translator:.4g} J/mol/K on this cell) "
             f"and keeping the remaining {len(remaining_ev)} modes harmonic "
             f"({remaining_entropy:.4g}). A harmonic oscillator cannot carry more entropy "
             f"than the free motion it approximates, so exceeding this is a contradiction "
             f"rather than a large number"),
        gate("adsorbate_stayed_at_the_requested_site", "physical",
             drift <= SITE_DRIFT_LIMIT * nearest_neighbour,
             f"lateral drift {drift:.3f} A from the requested {site} site, "
             f"{drift / nearest_neighbour:.3f} of the {nearest_neighbour:.3f} A "
             f"nearest-neighbour spacing, against a {SITE_DRIFT_LIMIT} limit. The "
             f"adsorbate starts {SITE_JITTER_ANGSTROM} A off-site precisely so that this "
             f"check cannot pass by symmetry on a saddle"),
    ]

    # Soft-mode envelope. Placed after the physical checks so its detail can quote them.
    if not math.isfinite(softest_ratio) or softest_ratio < SOFT_MODE_FLOOR:
        emit({
            "ok": False,
            "note": (f"the softest real mode is {softest_cm1:.1f} cm^-1, giving "
                     f"h*nu/kT = {softest_ratio:.3g} at {temperature:g} K, below the "
                     f"{SOFT_MODE_FLOOR} floor this engine will report a harmonic entropy "
                     f"for. A mode that soft is a hindered translation across the surface "
                     f"corrugation, not an oscillator, and the harmonic value for it is "
                     f"not an approximation that converges. The honest statement here is "
                     f"the ceiling reached by replacing the two frustrated translations "
                     f"with a free two-dimensional translator and keeping the rest "
                     f"harmonic, {soft_mode_ceiling:.4g} J/mol/K, published below. Note "
                     f"this is a BOUND on the entropy, not a replacement value, and it "
                     f"lies above the harmonic number that was withheld."),
            "engine_version": "UMA-S-1p1 oc20 + ase.vibrations",
            "observable": None,
            "gates": gates + [gate("softest_mode_is_hard_enough_to_be_harmonic",
                                   "envelope", False,
                                   f"softest real mode {softest_cm1:.1f} cm^-1, "
                                   f"h*nu/kT = {softest_ratio:.3g} < {SOFT_MODE_FLOOR}")],
            "diagnostics": {
                "wavenumbers_cm-1": wavenumbers,
                "imaginary_cm-1": imaginary,
                "free_translator_ceiling_J_per_mol_K": soft_mode_ceiling,
                "two_dimensional_free_translator_entropy_J_per_mol_K": two_d_translator,
                "harmonic_entropy_that_was_withheld_J_per_mol_K": entropy,
                "system": f"{adsorbate} on {symbol}({facet}) {site}, {n_cell}x{n_cell}, "
                          f"{n_layers} layers",
            },
        })
        return

    gates.append(gate("softest_mode_is_hard_enough_to_be_harmonic", "envelope", True,
                      f"softest real mode {softest_cm1:.1f} cm^-1, h*nu/kT = "
                      f"{softest_ratio:.3g} at {temperature:g} K, above the "
                      f"{SOFT_MODE_FLOOR} floor"))

    if benchmark is not None:
        nu_exp, tolerance, provenance = benchmark
        stretch = max(wavenumbers)
        gates.append({
            "name": "internal_stretch_agrees_with_infrared_spectroscopy",
            "kind": "numerical",
            "status": "passed" if abs(stretch - nu_exp) <= tolerance else "failed",
            "detail": (f"computed {stretch:.1f} cm^-1 against a measured {nu_exp:.0f} "
                       f"+- {tolerance:.0f} cm^-1. {provenance} The entropy this engine "
                       f"reports integrates the same curvature this mode measures, so a "
                       f"stretch in the window is the evidence that the curvature is "
                       f"right."),
        })
    else:
        gates.append({
            "name": "internal_stretch_agrees_with_infrared_spectroscopy",
            "kind": "numerical", "status": "not_applicable",
            "detail": ((f"{adsorbate} is a single atom and has no internal stretch to "
                        f"compare against")
                       if n_ads == 1 else
                       (f"no infrared reference is tabulated for {adsorbate} on "
                        f"{symbol}({facet}) at the {site} site, so the frequencies are "
                        f"published unchecked; the highest mode here is "
                        f"{max(wavenumbers):.1f} cm^-1")),
        })

    # No `reference_gate` here, deliberately. That helper asks whether a refinement ladder
    # bounds its own error against a reference, and this ladder cannot: it measures the
    # finite-difference noise, while the error that matters is the harmonic approximation
    # itself. Calling it would produce a `not_applicable` that says nothing. The honest
    # external check for this engine is the infrared stretch above, which is a DIFFERENT
    # observable measured to a few cm^-1, and the soft-mode envelope, which refuses the
    # regime where harmonic breaks rather than reporting a number and disclaiming it.

    secondary = [
        {"name": "zero_point_energy_eV", "value": zpe, "unit": "eV"},
        {"name": "zero_point_energy_kJ_per_mol", "value": zpe * 96.48533212331001,
         "unit": "kJ/mol"},
        {"name": "entropy_contribution_at_temperature_eV",
         "value": entropy * temperature / J_PER_MOL_PER_EV, "unit": "eV"},
        {"name": "gibbs_correction_to_electronic_energy_eV",
         "value": zpe - entropy * temperature / J_PER_MOL_PER_EV, "unit": "eV"},
        {"name": "softest_real_mode_cm-1", "value": softest_cm1, "unit": "1/cm"},
        {"name": "softest_mode_hnu_over_kT", "value": softest_ratio, "unit": "-"},
        {"name": "highest_mode_cm-1", "value": max(wavenumbers), "unit": "1/cm"},
        {"name": "imaginary_mode_count", "value": float(len(imaginary)), "unit": "-"},
        {"name": "free_translator_ceiling_J_per_mol_K", "value": soft_mode_ceiling,
         "unit": "J/mol/K"},
        {"name": "two_dimensional_free_translator_entropy_J_per_mol_K",
         "value": two_d_translator, "unit": "J/mol/K"},
        {"name": "lateral_drift_from_site_angstrom", "value": drift, "unit": "angstrom"},
        {"name": "nearest_metal_distance_angstrom", "value": bond, "unit": "angstrom"},
        {"name": "adsorbate_height_above_surface_angstrom", "value": height,
         "unit": "angstrom"},
        {"name": "residual_force_eV_per_angstrom", "value": residual, "unit": "eV/angstrom"},
        {"name": "slab_lattice_constant_angstrom", "value": lattice_constant,
         "unit": "angstrom"},
    ]
    if campbell_sellers is not None:
        secondary += [
            {"name": "campbell_sellers_correlation_entropy_J_per_mol_K",
             "value": campbell_sellers, "unit": "J/mol/K"},
            {"name": "deviation_from_campbell_sellers_J_per_mol_K",
             "value": entropy - campbell_sellers, "unit": "J/mol/K"},
        ]

    emit({
        "ok": True,
        "engine_version": "UMA-S-1p1 oc20 + ase.vibrations partial Hessian",
        "observable": {
            "name": "adsorbate_vibrational_entropy_J_per_mol_K",
            "value": entropy,
            "unit": "J/mol/K",
            "uncertainty": uncert,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": secondary,
            "system": (f"{adsorbate} on {symbol}({facet}) at the {site} site, "
                       f"{n_cell}x{n_cell} cell, {n_layers} layers ({n_free} relaxed), "
                       f"{vacuum:g} A vacuum, {temperature:g} K"),
            "wavenumbers_cm-1": wavenumbers,
            "imaginary_cm-1": imaginary,
            "delta_ladder": rungs,
            "relaxation": {"steps": relax_steps, "residual_fmax_eV_per_A": residual,
                           "tolerance_eV_per_A": FMAX_EV_PER_ANGSTROM},
            "lattice_constant": {"angstrom": lattice_constant,
                                 "source": lattice_source,
                                 "ase_fcc_reference_angstrom": reference_lattice},
            "convention": (
                "PARTIAL Hessian over the adsorbate degrees of freedom only, with the "
                "slab held at its relaxed positions. Metal phonons are excluded, which is "
                "a standard surface-science approximation but do not generally cancel "
                "between the clean slab and the adslab. Their omission is therefore an "
                "explicit model limitation. The entropy is the harmonic vibrational term "
                "alone: it contains no configurational, rotational or translational "
                "contribution, and it is NOT a free energy of adsorption."),
            "what_this_is_for": (
                "uma_surface returns an electronic energy difference. Adding this ZPE "
                "turns it into an enthalpy; subtracting T times this entropy from the "
                "gas-phase entropy gives the free-energy change a microkinetic model "
                "needs. The frozen-adsorbate convention that these numbers replace is "
                "worth 0.155 to 0.633 eV at 500 K, measured on this machine."),
            "solver": "ase.vibrations.Vibrations + ase.thermochemistry.HarmonicThermo",
        },
    })


if __name__ == "__main__":
    guard_main(body)
