#!/usr/bin/env python3
"""Surface-adsorption engine: UMA's OC20 task head, E_ads of a molecule on a metal slab.

Runs inside the same `uma` conda environment as `uma_interaction`, and loads the same
UMA-S-1p1 checkpoint. That checkpoint carries five task heads -- oc20, odac, omat, omc,
omol -- and `uma_interaction` uses only `omol`. This engine uses `oc20` (Open Catalyst:
adsorbate on slab), which is the head whose training distribution is exactly this
question.

WHAT IS COMPUTED, AND AGAINST WHAT REFERENCE
--------------------------------------------
    E_ads = E(slab + adsorbate) - E(slab) - E(gas reference)

with every term a UMA-oc20 total energy, and both slabs relaxed under the same
constraint (OC20's: the bottom layers are frozen at bulk positions, the top ones relax).

The reference is where this quantity is usually got wrong, so it is stated exactly. The
published number uses the ELEMENTAL GAS-MOLECULE convention, which is the convention the
experimental numbers quoted in the surface-science literature use:

    *CO  ->  CO(g)          *H  ->  1/2 H2(g)        *N  ->  1/2 N2(g)
    *O   ->  1/2 O2(g)      *OH ->  1/2 O2 + 1/2 H2  *H2O -> H2O(g)

A negative value means the adsorbed state lies below the clean slab plus the gas
molecule. The same E(slab+ads) - E(slab) difference is also published against the
WATER-REFERENCED convention (O <- H2O - H2, OH <- H2O - 1/2 H2), which is what OC20
itself uses, what the computational-hydrogen-electrode literature reports, and what a
reader comparing against an ORR volcano will expect. The two differ by 2.71 eV per
oxygen atom. Reporting one and labelling it the other is the classic silent defect here,
so both are always present and both are named.

There is a second trap inside the oxygen reference. OC20 references its adsorption
energies to N2, H2, H2O and CO (Chanussot et al., ACS Catal. 11 (2021) 6059; the DFT is
VASP/RPBE) -- there is no O2 in that set, because a GGA functional describes the O2
triplet poorly and because an isolated O2 is not in the training distribution of a
potential fitted to adsorbate-on-slab configurations. Asked for O2 anyway, this
checkpoint returns a molecule whose formation energy of water,
E(H2O) - E(H2) - 1/2 E(O2), is -2.949 eV against the experimental -2.713 eV: a 0.236 eV
error that lands entirely on every oxygen adsorption energy. So 1/2 E(O2) is by default
NOT taken from the model. It is reconstructed from the model's own H2O and H2 plus the
measured heat of formation of water:

    1/2 E(O2) = E(H2O) - E(H2) - dE_f(H2O, electronic, experiment)

`oxygen_reference_code = 1` switches to the model's own O2 and shifts every oxygen result
by +0.236 eV. That path is the engine's built-in negative control: the gate that measures
the water formation energy fails on it and says why.

WHAT IS REFINED
---------------
Slab thickness, over three consecutive layer counts, widened to cover a coverage probe in
the other lateral cell. Both move the answer: on the declared defaults CO/Pt(111) atop
spans 0.107 eV over 3/4/5 layers and shifts 0.059 eV between 1/4 and 1/9 monolayer, and
O/Pt(111) fcc spans 0.124 eV over the same ladder.

Vacuum is NOT the ladder. At fixed geometry this potential returns the same adsorption
energy to 5e-7 eV for any gap from 6 to 26 Angstrom, because it is a message-passing model
with a finite radial cutoff and beyond that cutoff a wider box is not a different
calculation. That is precisely the ladder that cannot move which README design rule 8
forbids publishing as an uncertainty. It is measured anyway, on every run, and published
as a secondary observable -- as the evidence for that statement, not as an error bar, and
not as a gate either, because a check that reads 5e-7 on every input this engine accepts
is a check that cannot fail.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import (emit, gate, guard_main, not_established, read_params,  # noqa: E402
                   reference_gate, refinement_uncertainty, widen_to)

EV_KJ = 96.48533212331001            # kJ/mol per eV


# ----------------------------------------------------------------------------- domain
# fcc metals only. `ase.build.fcc111` refuses to guess a lattice constant for anything
# whose tabulated reference state is not fcc ("Can't guess lattice constant for fcc-Fe"),
# and forcing one would fabricate a phase that does not exist at ambient conditions. Fe,
# Co, Ru, W, Mo, Ti are all outside this engine for that reason, and Fe/Co additionally
# carry a magnetic ground state that OC20's DFT settings treat differently from these.
METALS = {13: "Al", 28: "Ni", 29: "Cu", 45: "Rh", 46: "Pd",
          47: "Ag", 77: "Ir", 78: "Pt", 79: "Au"}

FACETS = {0: 111, 1: 100}

ADSORBATES = {0: "CO", 1: "H", 2: "O", 3: "OH", 4: "N", 5: "H2O"}

# ase names the sites; the (100) surface has no hcp site, so code 3 does not exist there.
SITES = {111: {0: "ontop", 1: "bridge", 2: "fcc", 3: "hcp"},
         100: {0: "ontop", 1: "bridge", 2: "hollow"}}

# Binding atom FIRST and at the origin: `add_adsorbate(..., mol_index=0)` places that atom
# over the site. ase.build.molecule("CO") returns O first, so using it directly would
# stand every CO on its oxygen -- a 1 eV error that runs perfectly cleanly.
ADSORBATE_GEOMETRY = {
    "CO":  [("C", 0.0, 0.0, 0.0), ("O", 0.0, 0.0, 1.15)],
    "H":   [("H", 0.0, 0.0, 0.0)],
    "O":   [("O", 0.0, 0.0, 0.0)],
    "OH":  [("O", 0.0, 0.0, 0.0), ("H", 0.0, 0.76, 0.60)],
    "N":   [("N", 0.0, 0.0, 0.0)],
    "H2O": [("O", 0.0, 0.0, 0.0), ("H", 0.76, 0.0, 0.59), ("H", -0.76, 0.0, 0.59)],
}

# Initial height of the binding atom above the top metal layer, by site type. These are
# starting guesses for the optimiser, not results; the relaxed values come out of the run
# and are checked against diffraction below (C-Pt 1.849 A atop and O-Pt 2.045 A in the fcc
# hollow, against LEED's 1.85 +- 0.10 and 2.02 +- 0.07).
INITIAL_HEIGHT = {"ontop": 1.95, "bridge": 1.55, "fcc": 1.35, "hcp": 1.35, "hollow": 1.15}

GAS_GEOMETRY = {
    "CO":  [("C", 0.0, 0.0, 0.0), ("O", 0.0, 0.0, 1.13)],
    "H2":  [("H", 0.0, 0.0, 0.0), ("H", 0.0, 0.0, 0.74)],
    "O2":  [("O", 0.0, 0.0, 0.0), ("O", 0.0, 0.0, 1.21)],
    "N2":  [("N", 0.0, 0.0, 0.0), ("N", 0.0, 0.0, 1.10)],
    "H2O": [("O", 0.0, 0.0, 0.0), ("H", 0.7575, 0.0, 0.5871), ("H", -0.7575, 0.0, 0.5871)],
}

# Stoichiometry of the gas reference in the two conventions. "halfO2" is resolved either
# from the experimental water anchor or from the model's own O2 (see `oxygen_reference`).
ELEMENTAL_REFERENCE = {
    "CO":  {"CO": 1.0},
    "H":   {"H2": 0.5},
    "O":   {"halfO2": 1.0},
    "OH":  {"halfO2": 1.0, "H2": 0.5},
    "N":   {"N2": 0.5},
    "H2O": {"H2O": 1.0},
}
WATER_REFERENCE = {                       # OC20 / computational-hydrogen-electrode scale
    "CO":  {"CO": 1.0},
    "H":   {"H2": 0.5},
    "O":   {"H2O": 1.0, "H2": -1.0},
    "OH":  {"H2O": 1.0, "H2": -0.5},
    "N":   {"N2": 0.5},
    "H2O": {"H2O": 1.0},
}

# H2(g) + 1/2 O2(g) -> H2O(g), ELECTRONIC energy, i.e. what a 0 K frozen-nuclei
# calculation should reproduce.
#   JANAF dfH(H2O, g, 0 K)     = -238.921 kJ/mol = -2.4763 eV
#   zero-point energies        H2O 0.5584, H2 0.2728, O2 0.0980 eV
#                              (harmonic, from 3657/1595/3756, 4401 and 1580 cm^-1)
#   dZPE                       = 0.5584 - 0.2728 - 0.0490 = +0.2366 eV
#   dE_electronic              = -2.4763 - 0.2366            = -2.7129 eV
WATER_FORMATION_EV = -2.7129

# The oxygen reference is only usable if it reproduces this. A reference built from H2O
# and H2 plus the number above reproduces it by construction, which is the point of
# building it that way; the model's own O2 does not, and the gate says by how much.
WATER_FORMATION_TOLERANCE_EV = 0.15

# --------------------------------------------------------------- external benchmarks
# Experimental adsorption energies at LOW coverage on the close-packed face, on the
# elemental-gas-molecule scale defined above, back-corrected to an electronic energy only
# in the sense that no ZPE or thermal correction is applied to either side -- these are
# the numbers the surface-science literature quotes and the numbers DFT papers are
# compared against. The second entry is the spread between independent determinations,
# NOT a statistical error bar: where two established techniques disagree, it covers both.
#
#   key: (Z, facet, adsorbate, site) -> (E_exp_eV, spread_eV, provenance)
EXPERIMENTAL_EADS = {
    (78, 111, "CO", "ontop"): (
        -1.70, 0.25,
        "CO/Pt(111), low coverage. Thermal desorption gives -1.43 eV (Ertl, Neumann & "
        "Streit, Surf. Sci. 64 (1977) 393); single-crystal adsorption calorimetry gives "
        "an initial heat of 180 +- 8 kJ/mol = -1.87 eV (Yeo, Vattuone & King, J. Chem. "
        "Phys. 106 (1997) 392). The two bracket -1.70 and the +-0.25 eV spread covers "
        "both; no single number here is better established than that."),
    (78, 111, "H", "fcc"): (
        -0.45, 0.10,
        "H/Pt(111) against 1/2 H2(g), low coverage, from the dissociative heat of "
        "adsorption of H2 (Christmann, Ertl & Pignet, Surf. Sci. 54 (1976) 365): about "
        "-0.85 to -0.90 eV per H2, hence -0.42 to -0.45 eV per H atom."),
    (78, 111, "O", "fcc"): (
        -1.10, 0.35,
        "O/Pt(111) against 1/2 O2(g) at about 0.25 ML. Desorption and equilibrium "
        "determinations give 2.1-2.4 eV per O2 (Campbell, Ertl, Kuipers & Segner, Surf. "
        "Sci. 107 (1981) 220), i.e. -1.05 to -1.20 eV per O. Single-crystal calorimetry "
        "gives a much larger initial heat, 339 +- 32 kJ/mol O2 = -1.76 eV per O (Yeo, "
        "Vattuone & King 1997). The determinations disagree by more than either stated "
        "error; +-0.35 eV is the honest width of the benchmark itself."),
    (29, 111, "CO", "ontop"): (
        -0.50, 0.15,
        "CO/Cu(111), low coverage: desorption near 170 K, heat of adsorption about "
        "50 kJ/mol = -0.5 eV."),
    (46, 111, "CO", "fcc"): (
        -1.50, 0.20,
        "CO/Pd(111) at the fcc hollow, the site occupied at low coverage: heat of "
        "adsorption about 142-149 kJ/mol = -1.47 to -1.54 eV."),
    (28, 111, "CO", "hcp"): (
        -1.35, 0.20,
        "CO/Ni(111) at the hollow site occupied at low coverage: about 125-130 kJ/mol "
        "= -1.30 to -1.35 eV."),
    (47, 111, "CO", "ontop"): (
        -0.28, 0.10,
        "CO/Ag(111): very weakly held, desorbing below 100 K, about 27 kJ/mol = "
        "-0.28 eV. Binding here is dispersion-dominated and an RPBE-class description "
        "has no dispersion term at all."),
}

# The accuracy an RPBE-trained potential can honestly claim for a chemisorption energy.
# OC20's reference DFT is RPBE; a potential fitted to it inherits the functional's error
# against nature on top of its own fit error against RPBE (tens of meV). Measured against
# the table below, the worst case here is CO on Ni(111): -1.85 eV against a measured
# -1.35, the textbook GGA over-binding of CO in a hollow site. A window that failed on
# that would be refereeing RPBE against nature, which is not what this engine is for.
# What this window is sized to catch is a broken pipeline -- an inverted molecule, a
# missing or mis-signed gas reference, the wrong stoichiometry in the reference -- and
# every one of those is wrong by an electronvolt or more, not by half of one.
MODEL_TOLERANCE_EV = 0.40

# Measured bond lengths, a second and completely independent external confrontation: a
# structure, not an energy. The window is tight where the energy window cannot be, because
# a LEED bond length is known to about 0.1 A and a GGA-level metal-adsorbate bond length
# is good to about 0.05 A. This is the check that catches a molecule standing on the wrong
# end of itself -- ase.build.molecule("CO") returns O first, and a CO adsorbed through its
# oxygen relaxes to a completely different distance while still returning a plausible
# energy.
#   key: (Z, facet, adsorbate, site) -> (d_eV_A, spread_A, provenance)
EXPERIMENTAL_BOND_LENGTH = {
    (78, 111, "CO", "ontop"): (
        1.85, 0.10,
        "Pt-C for the atop CO of Pt(111)-c(4x2)-2CO by dynamical LEED (Ogletree, Van Hove "
        "& Somorjai, Surf. Sci. 173 (1986) 351), which also gives C-O = 1.15 +- 0.05 A"),
    (78, 111, "CO", "bridge"): (
        2.08, 0.07,
        "Pt-C for the bridge-bonded CO of the same c(4x2) unit cell (Ogletree, Van Hove & "
        "Somorjai 1986)"),
    (78, 111, "O", "fcc"): (
        2.02, 0.07,
        "Pt-O in p(2x2)-O/Pt(111) by dynamical LEED (Materer et al., Surf. Sci. 325 "
        "(1995) 207)"),
}
BOND_LENGTH_TOLERANCE_ANGSTROM = 0.10

# Experimentally established adsorption SITE at low coverage. Every GGA functional gets
# CO/Pt(111) wrong -- the "CO/Pt(111) puzzle" -- and a potential trained on GGA data
# inherits it, so this is checked and reported separately from the energy.
EXPERIMENTAL_SITE = {
    (78, 111, "CO"): ("ontop",
                      "atop at low coverage, from LEED and vibrational spectroscopy "
                      "(Steininger, Lehwald & Ibach, Surf. Sci. 123 (1982) 264; Blackman "
                      "et al., Phys. Rev. Lett. 61 (1988) 2352)"),
    (29, 111, "CO"): ("ontop", "atop on Cu(111), from infrared spectroscopy"),
    (46, 111, "CO"): ("fcc", "fcc hollow on Pd(111) at low coverage, from LEED"),
    (28, 111, "CO"): ("hcp", "hollow on Ni(111) at low coverage, from LEED and HREELS"),
    (78, 111, "O"): ("fcc", "fcc hollow, p(2x2)-O on Pt(111), from LEED and STM"),
}

# Relaxation settings. fmax 0.05 eV/A is OC20's own relaxation criterion; the residual
# energy against a 0.03 eV/A relaxation is under 5 meV, which is small against the 30-110
# meV that the slab-thickness ladder measures.
FMAX_EV_PER_ANGSTROM = 0.05
MAX_OPTIMISER_STEPS = 300

# The message-passing cutoff of UMA-S-1p1, measured in `uma_interaction` by scanning a
# dimer until the interaction reached float32 noise.
GRAPH_CUTOFF_ANGSTROM = 6.8

# The gap a SLAB MODEL needs between periodic images. 10 Angstrom is the conventional
# floor in the surface-science literature and is what OC20's own slabs use. It is not a
# property of this potential: see the gate text, which reports the measurement showing
# that this potential cannot tell 6 A from 26 A.
MINIMUM_SLAB_GAP_ANGSTROM = 10.0

# The tabulated experimental adsorption energies are low-coverage determinations. Above
# this coverage the measured quantity is a different one -- CO on Pt(111) falls from
# -1.9 eV to -1.2 eV between the dilute limit and half a monolayer -- so the comparison is
# withdrawn rather than made against the wrong number.
BENCHMARK_MAX_COVERAGE_ML = 0.26

# A deterministic lateral nudge of the adsorbate off the exact site position. Without it
# every high-symmetry site is a stationary point and the relaxation cannot leave it, so a
# site-stability test would pass by construction on a site that is really a saddle. With
# it, O started at the Pt(111) bridge site rolls 0.26 nearest-neighbour distances into the
# fcc hollow while genuinely stable sites move by 0.01-0.04.
SITE_JITTER_ANGSTROM = 0.10
# Half the shortest distance between two distinct sites on the (111) lattice
# (bridge -> hollow, 0.289 d_nn). Beyond this the adsorbate is closer to a different site
# than to the one that was requested.
SITE_MIGRATION_FRACTION = 0.15
# Longest distance that can still be called a metal-adsorbate bond. Chemisorbed C, N, O
# and H sit at 1.5-2.2 A from the nearest metal atom on these surfaces.
BONDED_DISTANCE_ANGSTROM = 3.0
# Two sites closer than this in energy are not ordered by this model at all, and reading
# an ordering off them would manufacture a disagreement out of round-off.
SITE_DEGENERACY_EV = 0.02


def engine_version() -> str:
    try:
        import fairchem.core as fc
        return f"fairchem {getattr(fc, '__version__', 'unknown')} UMA-S-1p1 (oc20, CPU)"
    except Exception:                                    # noqa: BLE001
        return "fairchem UMA-S-1p1 (oc20 task, CPU; version unavailable)"


def _refuse(gates, note):
    """Emit an out-of-envelope record without loading the potential at all."""
    emit({
        "ok": True,
        "engine_version": engine_version(),
        "observable": {"name": "adsorption_energy_eV", "value": None, "unit": "eV",
                       "uncertainty": not_established(
                           "the solver was not invoked, so there is nothing to bound")},
        "gates": gates,
        "diagnostics": {"solver_invoked": False, "refusal": note,
                        "solver": "fairchem UMA-S-1p1 oc20 (not invoked)"},
    })


def body() -> None:                                       # noqa: C901 - one linear recipe
    os.environ.setdefault("TORCHDYNAMO_DISABLE", "1")
    os.environ.setdefault("PYTHONHASHSEED", "0")
    p = read_params()

    z = int(round(p["metal_atomic_number"]))
    facet_code = int(round(p["facet_code"]))
    ads_code = int(round(p["adsorbate_code"]))
    site_code = int(round(p["site_code"]))
    n_cell = int(round(p["supercell_size"]))
    n_layers = int(round(p["n_layers"]))
    n_free = int(round(p["free_layers"]))
    vacuum = float(p["vacuum_angstrom"])
    o_ref_code = int(round(p["oxygen_reference_code"]))

    facet = FACETS.get(facet_code)
    adsorbate = ADSORBATES.get(ads_code)

    # ------------------------------------------------------------------ envelope gates
    # Each of these refuses a request this engine cannot answer, rather than answering it
    # with something that merely runs. They are evaluated before the potential is loaded.
    envelope = []
    ok_metal = z in METALS
    envelope.append(gate(
        "metal_is_an_fcc_metal_inside_the_oc20_distribution", "envelope", ok_metal,
        f"metal_atomic_number = {z}"
        + (f" ({METALS[z]})" if ok_metal else "")
        + f". This engine builds fcc(111) and fcc(100) slabs, so the element's ambient "
          f"phase must be fcc: {sorted(METALS)} "
          f"= {[METALS[k] for k in sorted(METALS)]}. Fe (26) and W (74) are bcc, Ru (44), "
          f"Co (27) and Ti (22) are hcp; ase refuses to guess an fcc lattice constant for "
          f"them and inventing one would fabricate a phase. Fe and Co additionally have a "
          f"magnetic ground state that OC20's spin settings treat differently from the "
          f"non-magnetic metals here."))
    ok_facet = facet is not None
    envelope.append(gate("facet_is_supported", "envelope", ok_facet,
                         f"facet_code = {facet_code}; supported: "
                         f"{ {k: f'({v})' for k, v in FACETS.items()} }"))
    ok_ads = adsorbate is not None
    envelope.append(gate("adsorbate_is_supported", "envelope", ok_ads,
                         f"adsorbate_code = {ads_code}; supported: {ADSORBATES}"))
    site = SITES.get(facet, {}).get(site_code) if ok_facet else None
    envelope.append(gate(
        "site_exists_on_the_requested_facet", "envelope", site is not None,
        f"site_code = {site_code} on the "
        f"{'(' + str(facet) + ')' if ok_facet else 'unknown'} facet. The (111) surface "
        f"has {SITES[111]}; the (100) surface has {SITES[100]} and no hcp hollow at all, "
        f"because there is no second layer offset to sit over. Requesting a site the "
        f"surface does not have is not a weakly-bound configuration, it is a geometry "
        f"that does not exist."))
    envelope.append(gate(
        "at_least_one_layer_is_held_at_bulk_positions", "envelope", n_free < n_layers,
        f"free_layers = {n_free} of n_layers = {n_layers}. OC20 relaxes the top layers "
        f"and freezes the rest at bulk-terminated positions; that frozen region is what "
        f"makes the slab a model of a semi-infinite crystal rather than a free-standing "
        f"film. With every layer free there is no bulk anchor and the quantity computed "
        f"is not a surface adsorption energy."))
    envelope.append(gate(
        "vacuum_is_a_valid_slab_model", "envelope",
        2.0 * vacuum >= MINIMUM_SLAB_GAP_ANGSTROM,
        f"vacuum_angstrom = {vacuum:g} leaves {2.0 * vacuum:g} A between periodic slab "
        f"images against the {MINIMUM_SLAB_GAP_ANGSTROM:g} A that a slab model needs for "
        f"the two surfaces to be independent. This bound is a property of the SLAB MODEL, "
        f"not of this potential, and the distinction matters: measured on this machine, "
        f"the adsorption energy of CO on Pt(111) at fixed relaxed geometry is the same to "
        f"6 decimal places (-1.421300 vs -1.421298 eV) whether the gap is 6 A or 26 A, "
        f"because a message-passing network with a {GRAPH_CUTOFF_ANGSTROM:g} A cutoff "
        f"simply stops seeing the neighbouring image. The potential is therefore blind to "
        f"a vacuum error that a real DFT calculation -- which this engine exists to stand "
        f"in for, and which has long-range electrostatics and overlapping wavefunctions -- "
        f"would not survive. A number that silently agrees with itself is not evidence "
        f"that the cell was big enough, so the check is geometric and it refuses."))

    if any(g["status"] == "failed" for g in envelope):
        _refuse(envelope, "the request is outside the declared domain of this engine")
        return

    # ------------------------------------------------------------------ the calculation
    import numpy as np
    from ase import Atoms
    from ase.build import add_adsorbate, bulk, fcc100, fcc111
    from ase.constraints import FixAtoms
    from ase.data import atomic_numbers, reference_states
    from ase.optimize import LBFGS
    from fairchem.core import FAIRChemCalculator, pretrained_mlip

    symbol = METALS[z]
    predictor = pretrained_mlip.get_predict_unit("uma-s-1p1", device="cpu")
    calc = FAIRChemCalculator(predictor, task_name="oc20")

    def single_point(atoms):
        at = atoms.copy()
        at.calc = calc
        return float(at.get_potential_energy())

    def relax(atoms):
        """Relax under whatever constraint the atoms carry; report the residual force."""
        at = atoms.copy()
        at.calc = calc
        opt = LBFGS(at, logfile=None)
        opt.run(fmax=FMAX_EV_PER_ANGSTROM, steps=MAX_OPTIMISER_STEPS)
        forces = at.get_forces()                 # constraints already applied by ase
        fmax = float(np.sqrt((forces ** 2).sum(axis=1)).max()) if len(at) else 0.0
        return float(at.get_potential_energy()), at, int(opt.get_number_of_steps()), fmax

    def gas_molecule(name):
        spec = GAS_GEOMETRY[name]
        at = Atoms(symbols=[s for s, _, _, _ in spec],
                   positions=[[x, y, zz] for _, x, y, zz in spec],
                   cell=[16.0, 16.0, 16.0], pbc=True)
        at.center()
        return at

    # ---- gas-phase references -----------------------------------------------------
    gas_energy, gas_steps, gas_fmax = {}, {}, {}
    for name in GAS_GEOMETRY:
        e, _, steps, fmax = relax(gas_molecule(name))
        gas_energy[name], gas_steps[name], gas_fmax[name] = e, steps, fmax

    water_formation_model = (gas_energy["H2O"] - gas_energy["H2"]
                             - 0.5 * gas_energy["O2"])
    half_o2_from_water = gas_energy["H2O"] - gas_energy["H2"] - WATER_FORMATION_EV
    half_o2_from_model = 0.5 * gas_energy["O2"]
    half_o2 = half_o2_from_model if o_ref_code == 1 else half_o2_from_water

    def reference_energy(table):
        total = 0.0
        for species, coefficient in table[adsorbate].items():
            total += coefficient * (half_o2 if species == "halfO2" else gas_energy[species])
        return total

    e_gas_elemental = reference_energy(ELEMENTAL_REFERENCE)
    e_gas_water = reference_energy(WATER_REFERENCE)

    # ---- the metal's own equilibrium lattice constant ------------------------------
    # ase.build hands out the EXPERIMENTAL lattice constant. A potential trained on RPBE
    # data has its own, 1-3 % larger, and building the slab at the experimental value
    # would put every slab under a percent-level compressive strain that adsorption
    # energies are sensitive to. OC20's own slabs come from DFT-relaxed bulk, so the
    # in-distribution choice is the potential's own minimum.
    a_experimental = float(reference_states[atomic_numbers[symbol]]["a"])
    scan_a = [a_experimental * f for f in (0.94, 0.955, 0.97, 0.985, 1.0,
                                           1.015, 1.03, 1.045, 1.06)]
    scan_e = []
    for a in scan_a:
        cell = bulk(symbol, "fcc", a=a)
        cell.pbc = True
        scan_e.append(single_point(cell) / len(cell))
    quad = np.polyfit(scan_a, scan_e, 2)
    a_relaxed = float(-quad[1] / (2.0 * quad[0])) if quad[0] > 0 else float("nan")
    lattice_fit_ok = (quad[0] > 0 and math.isfinite(a_relaxed)
                      and scan_a[0] < a_relaxed < scan_a[-1])
    a_slab = a_relaxed if lattice_fit_ok else a_experimental
    # Evaluated, not read off the parabola: the fit locates the minimum, but the surface
    # energy below is a difference against this number and a fitted value would put the
    # fit's residual straight into it.
    bulk_cell = bulk(symbol, "fcc", a=a_slab)
    bulk_cell.pbc = True
    e_bulk_per_atom = single_point(bulk_cell) / len(bulk_cell)

    # ---- slab construction --------------------------------------------------------
    builder = fcc111 if facet == 111 else fcc100

    def make_slab(n, layers):
        slab = builder(symbol, size=(n, n, layers), vacuum=vacuum, a=a_slab)
        slab.pbc = True                     # ase leaves z aperiodic; oc20 wants full 3D
        slab.set_constraint(FixAtoms(mask=[t > n_free for t in slab.get_tags()]))
        return slab

    def site_position(slab, which):
        info = slab.info["adsorbate_info"]
        frac = np.asarray(info["sites"][which], dtype=float)
        return np.dot(frac, np.asarray(info["cell"], dtype=float))

    clean_cache = {}

    def clean_slab(n, layers):
        if (n, layers) not in clean_cache:
            template = make_slab(n, layers)
            energy, relaxed, steps, fmax = relax(template)
            relaxed.info = dict(template.info)
            clean_cache[(n, layers)] = (energy, relaxed, steps, fmax, template)
        return clean_cache[(n, layers)]

    def adslab_run(n, layers, which_site):
        """E_ads at one (cell, thickness, site), plus the relaxed geometry diagnostics."""
        e_clean, relaxed_clean, steps_c, fmax_c, template = clean_slab(n, layers)
        spec = ADSORBATE_GEOMETRY[adsorbate]
        ads = Atoms(symbols=[s for s, _, _, _ in spec],
                    positions=[[x, y, zz] for _, x, y, zz in spec])
        target = site_position(template, which_site)
        combined = relaxed_clean.copy()
        combined.info = dict(template.info)
        add_adsorbate(combined, ads,
                      INITIAL_HEIGHT[which_site],
                      position=(target[0] + SITE_JITTER_ANGSTROM,
                                target[1] + 0.6 * SITE_JITTER_ANGSTROM),
                      mol_index=0)
        combined.set_constraint(FixAtoms(mask=[t > n_free for t in combined.get_tags()]))
        e_total, relaxed, steps_a, fmax_a = relax(combined)

        n_ads = len(spec)
        i_bind = len(relaxed) - n_ads
        metal_indices = list(range(len(relaxed) - n_ads))
        bond = float(min(relaxed.get_distances(i_bind, metal_indices, mic=True)))
        z_top = float(max(relaxed.positions[i, 2] for i in metal_indices))
        height = float(relaxed.positions[i_bind, 2] - z_top)
        # lateral drift from the requested site, minimum image inside the surface cell
        surface_cell = np.asarray(relaxed.cell)[:2, :2]
        delta = relaxed.positions[i_bind, :2] - target
        frac = np.linalg.solve(surface_cell.T, delta)
        frac -= np.round(frac)
        drift = float(np.linalg.norm(np.dot(frac, surface_cell)))
        return {
            "e_ads": e_total - e_clean - e_gas_elemental,
            "e_clean": e_clean, "e_total": e_total,
            "steps": (steps_c, steps_a), "fmax": max(fmax_c, fmax_a),
            "converged": (steps_c < MAX_OPTIMISER_STEPS and steps_a < MAX_OPTIMISER_STEPS
                          and max(fmax_c, fmax_a) <= FMAX_EV_PER_ANGSTROM * 1.001),
            "bond_angstrom": bond, "height_angstrom": height,
            "drift_angstrom": drift, "relaxed": relaxed, "clean": relaxed_clean,
        }

    d_nn = a_slab / math.sqrt(2.0)             # fcc nearest-neighbour distance

    # ---- slab-thickness ladder ----------------------------------------------------
    start = max(n_layers - 1, n_free + 1)
    rungs = [start, start + 1, start + 2]
    ladder_runs = {L: adslab_run(n_cell, L, site) for L in rungs}
    primary = ladder_runs[n_layers]
    value = primary["e_ads"]
    ladder = [ladder_runs[L]["e_ads"] for L in rungs]
    labels = [f"{n_cell}x{n_cell}x{L} slab, {n_free} layers relaxed" for L in rungs]

    # ---- coverage probe ------------------------------------------------------------
    # The other finite-size direction. Thickness and coverage are both real and they are
    # not the same knob, so the published interval covers both rather than the thickness
    # ladder alone: a caller comparing against a low-coverage measurement needs to know
    # that this cell is 1/n^2 monolayer, not the dilute limit.
    probe_cell = n_cell + 1 if n_cell <= 2 else n_cell - 1
    coverage_run = adslab_run(probe_cell, n_layers, site)
    coverage_shift = coverage_run["e_ads"] - value

    # ---- site scan -----------------------------------------------------------------
    site_energies = {site: value}
    site_runs = {site: primary}
    for other in SITES[facet].values():
        if other == site:
            continue
        run = adslab_run(n_cell, n_layers, other)
        site_runs[other] = run
        site_energies[other] = run["e_ads"]
    most_stable = min(site_energies, key=site_energies.get)

    # ---- vacuum sensitivity, measured, at fixed relaxed geometry --------------------
    def with_vacuum(atoms, target_vacuum):
        at = atoms.copy()
        cell = np.asarray(at.cell).copy()
        span = float(at.positions[:, 2].max() - at.positions[:, 2].min())
        cell[2, 2] = span + 2.0 * target_vacuum
        at.set_cell(cell)
        at.center(axis=2)
        at.pbc = True
        return at

    vacuum_probe = []
    for target in (vacuum, vacuum + 4.0):
        e_pair = [single_point(with_vacuum(primary[key], target))
                  for key in ("clean", "relaxed")]
        vacuum_probe.append((target, e_pair[1] - e_pair[0] - e_gas_elemental))
    vacuum_sensitivity = abs(vacuum_probe[1][1] - vacuum_probe[0][1])

    # ---- surface energy of the clean slab ------------------------------------------
    e_clean, relaxed_clean = primary["e_clean"], primary["clean"]
    area_angstrom2 = float(abs(np.linalg.det(np.asarray(relaxed_clean.cell)[:2, :2])))
    surface_energy_J_m2 = ((e_clean - len(relaxed_clean) * e_bulk_per_atom)
                           / (2.0 * area_angstrom2) * 16.02176634)

    # ---- the two conventions --------------------------------------------------------
    e_ads_water_referenced = value + (e_gas_elemental - e_gas_water)
    coverage_ML = 1.0 / float(n_cell ** 2)

    # ------------------------------------------------------------------- uncertainty
    unc = refinement_uncertainty(ladder, labels, "adsorption energy", value=value)
    widen_to(unc, coverage_run["e_ads"])
    unc["basis"] = (
        f"adsorption energy recomputed on a real slab-thickness ladder "
        f"({rungs[0]}/{rungs[1]}/{rungs[2]} metal layers, {n_free} relaxed in each), then "
        f"widened to cover a coverage probe at {probe_cell}x{probe_cell} "
        f"({1.0 / probe_cell ** 2:.3f} ML against this run's {coverage_ML:.3f} ML), which "
        f"moved the answer by {coverage_shift:+.4f} eV. Both are finite-size errors of the "
        f"same quantity, so the published width is their union and the thickness ladder "
        f"alone is retained under ladder_low/ladder_high. This is a finite-size interval "
        f"and nothing more: it does not contain the error of the underlying functional, "
        f"which is the larger term and is reported against experiment separately. Vacuum "
        f"was deliberately NOT used as the ladder -- measured on this run it moves the "
        f"answer by {vacuum_sensitivity:.2e} eV, a ladder that cannot move.")

    # ------------------------------------------------------------------------- gates
    reference_site = EXPERIMENTAL_SITE.get((z, facet, adsorbate))
    benchmark = EXPERIMENTAL_EADS.get((z, facet, adsorbate, site))
    coverage_ok = coverage_ML <= BENCHMARK_MAX_COVERAGE_ML
    all_runs = (list(ladder_runs.values()) + [coverage_run]
                + [r for s, r in site_runs.items() if s != site])

    gates = list(envelope)
    gates.append(gate(
        "energies_are_finite", "numerical",
        all(math.isfinite(v) for v in ladder + list(gas_energy.values())
            + [value, e_clean, e_ads_water_referenced]),
        f"E(slab) = {e_clean:.6f} eV, E(slab+{adsorbate}) = {primary['e_total']:.6f} eV, "
        f"gas references = { {k: round(v, 6) for k, v in gas_energy.items()} }"))

    stalled = [f"slab {r['steps']} steps, fmax {r['fmax']:.3f}"
               for r in all_runs if not r["converged"]]
    stalled += [f"gas {name}: {gas_steps[name]} steps, fmax {gas_fmax[name]:.3f}"
                for name in gas_energy
                if gas_steps[name] >= MAX_OPTIMISER_STEPS
                or gas_fmax[name] > FMAX_EV_PER_ANGSTROM * 1.001]
    gates.append(gate(
        "every_relaxation_reached_the_force_tolerance", "numerical", not stalled,
        f"{len(all_runs)} slab relaxations plus {len(gas_energy)} gas-molecule "
        f"relaxations, each to fmax <= {FMAX_EV_PER_ANGSTROM} eV/A within "
        f"{MAX_OPTIMISER_STEPS} steps. Largest residual force on any slab: "
        f"{max(r['fmax'] for r in all_runs):.4f} eV/A; on any gas molecule: "
        f"{max(gas_fmax.values()):.4f} eV/A. "
        + ("" if not stalled else f"UNCONVERGED: {stalled}. An unrelaxed geometry is not a "
                                  f"minimum, and the difference of two configurations that "
                                  f"are not minima is not an adsorption energy.")))

    last_step = abs(ladder[-1] - ladder[-2])
    step_tolerance = max(0.03, 0.03 * abs(value))
    gates.append(gate(
        "slab_thickness_ladder_converged", "numerical", last_step <= step_tolerance,
        f"adsorption energy across {rungs} layers: "
        f"{[round(v, 4) for v in ladder]} eV. The step between the two thickest slabs is "
        f"{last_step:.4f} eV against a tolerance of {step_tolerance:.4f} eV "
        f"(3 % of the value, with a 0.03 eV floor so that a near-zero adsorption energy is "
        f"not judged by round-off). The full ladder spans {max(ladder) - min(ladder):.4f} "
        f"eV and that spread, not this step, is what is published as the interval."))

    # There is deliberately NO gate on the vacuum sensitivity. One was written, measured,
    # and deleted: the number is under 1e-5 eV at every vacuum from 3 to 13 Angstrom, so a
    # gate on it would pass for every input this engine can be given, including inputs that
    # are badly wrong -- a check that cannot fail. It is published as a secondary
    # observable and used in the uncertainty basis, where its job is to demonstrate that
    # vacuum is a knob that cannot move the answer and therefore must not be sold as an
    # uncertainty (README design rule 8). The vacuum that CAN be got wrong is refused
    # geometrically, up in the envelope gates.

    gates.append(gate(
        "bulk_lattice_scan_found_a_minimum", "numerical", lattice_fit_ok,
        f"a nine-point energy-volume scan of fcc {symbol} over +-6 % of the experimental "
        f"lattice constant {a_experimental:.4f} A gives a parabolic minimum at "
        f"{a_relaxed:.4f} A ({100.0 * (a_relaxed / a_experimental - 1.0):+.2f} % against "
        f"experiment, the sign and size expected of an RPBE-class description). The slab "
        f"is built at {a_slab:.4f} A. If the fit had no minimum inside the scanned window "
        f"there would be no defensible lattice constant to build a slab at."))

    gates.append(gate(
        "clean_slab_surface_energy_is_physical", "physical",
        0.0 < surface_energy_J_m2 < 5.0,
        f"the relaxed clean slab lies {surface_energy_J_m2:.3f} J/m^2 above "
        f"{len(relaxed_clean)} atoms of bulk {symbol} at the same lattice constant. A "
        f"negative surface energy would mean the crystal gains energy by cleaving itself, "
        f"and no elemental metal exceeds about 4 J/m^2 (experimental estimates: Al 1.1, "
        f"Ag 1.25, Au 1.5, Cu 1.8, Pd 2.0, Ni 2.4, Pt 2.5, Rh 2.7, Ir 3.0 J/m^2; a "
        f"GGA-level calculation typically lands 20-30 % below those). This is a bound, "
        f"not a benchmark: it catches a broken slab or a mis-referenced bulk, and it does "
        f"not certify the number."))

    bonded = primary["bond_angstrom"] <= BONDED_DISTANCE_ANGSTROM
    drift_text = (
        f"the {adsorbate} binding atom was started {SITE_JITTER_ANGSTROM} A off the exact "
        f"{site} position -- deliberately, because a perfectly symmetric start is a "
        f"stationary point that no optimiser can leave, which would make this check pass "
        f"on a site that is really a saddle -- and ended {primary['drift_angstrom']:.3f} A "
        f"away from it, {primary['drift_angstrom'] / d_nn:.3f} nearest-neighbour distances "
        f"(d_nn = {d_nn:.3f} A). The threshold is {SITE_MIGRATION_FRACTION} d_nn, half the "
        f"shortest distance between two distinct sites on this lattice. Final bond length "
        f"{primary['bond_angstrom']:.3f} A, height above the top metal layer "
        f"{primary['height_angstrom']:.3f} A.")
    if not bonded:
        # A molecule that has left the surface has no site, so asking which site it sits
        # at compares nothing. Reporting migration here would also double-count the same
        # observation as the bonding gate below.
        gates.append({
            "name": "adsorbate_stayed_at_the_requested_site", "kind": "physical",
            "status": "not_applicable",
            "detail": (f"the adsorbate is {primary['bond_angstrom']:.3f} A from the "
                       f"nearest metal atom, i.e. not bonded to the surface at all, so a "
                       f"lateral site assignment is meaningless. " + drift_text)})
    else:
        gates.append(gate(
            "adsorbate_stayed_at_the_requested_site", "physical",
            primary["drift_angstrom"] <= SITE_MIGRATION_FRACTION * d_nn,
            drift_text + " Beyond the threshold the adsorbate has left the site the caller "
                         "asked about, it is closer to a different one, and the energy "
                         "reported belongs to that other site: the requested site is not a "
                         "minimum of this potential."))

    gates.append({
        "name": "adsorbate_is_still_bonded_to_the_surface", "kind": "physical",
        "status": "passed" if bonded else "warning",
        "detail": (f"nearest {adsorbate}-{symbol} distance after relaxation is "
                   f"{primary['bond_angstrom']:.3f} A against a "
                   f"{BONDED_DISTANCE_ANGSTROM:g} A ceiling for a metal-adsorbate bond."
                   + ("" if bonded else
                      f" The species did not chemisorb at the {site} site in this model, "
                      f"so the {value:+.3f} eV reported is the desorbed limit and not a "
                      f"binding energy. This is graded a warning and not a contradiction: "
                      f"'it does not bind' is a legitimate answer to 'how strongly does it "
                      f"bind'. It fires on exactly the species an RPBE-class potential is "
                      f"expected to lose -- H2O on Pt(111) comes out at -0.05 eV and 4.5 A "
                      f"here against a measured -0.3 to -0.5 eV, because there is no "
                      f"dispersion term anywhere in the model."))})

    # ---- the oxygen reference -------------------------------------------------------
    uses_o2 = (o_ref_code == 1
               and "halfO2" in ELEMENTAL_REFERENCE[adsorbate])
    water_error = abs(water_formation_model - WATER_FORMATION_EV)
    if uses_o2:
        gates.append(gate(
            "gas_reference_reproduces_the_heat_of_formation_of_water", "numerical",
            water_error <= WATER_FORMATION_TOLERANCE_EV,
            f"oxygen_reference_code = 1 was requested, so 1/2 E(O2) is taken from this "
            f"potential's own O2 molecule. That molecule can be checked: it gives "
            f"H2 + 1/2 O2 -> H2O = {water_formation_model:.4f} eV against the "
            f"experimental electronic {WATER_FORMATION_EV:.4f} eV (JANAF 0 K heat of "
            f"formation with the harmonic zero-point energies removed), an error of "
            f"{water_error:.4f} eV against a tolerance of "
            f"{WATER_FORMATION_TOLERANCE_EV} eV. OC20 references its adsorption energies "
            f"to N2, H2, H2O and CO and contains no O2 precisely because of this: an "
            f"isolated O2 is not in the training distribution of a potential fitted to "
            f"adsorbate-on-slab configurations, and the whole error lands on the oxygen "
            f"chemical potential. "
            f"With oxygen_reference_code = 0 the same 1/2 E(O2) is reconstructed from "
            f"E(H2O) - E(H2) and the measured heat of formation, which moves this run's "
            f"answer by {half_o2_from_model - half_o2_from_water:+.4f} eV per oxygen "
            f"atom."))
    else:
        gates.append({
            "name": "gas_reference_reproduces_the_heat_of_formation_of_water",
            "kind": "numerical", "status": "not_applicable",
            "detail": (
                f"no O2 enters this reference"
                + ("" if "halfO2" not in ELEMENTAL_REFERENCE[adsorbate] else
                   f", because oxygen_reference_code = 0 reconstructs 1/2 E(O2) from "
                   f"E(H2O) - E(H2) and the experimental heat of formation of water. That "
                   f"makes this check an identity, so it is reported rather than passed. "
                   f"For the record the model's own O2 would give "
                   f"{water_formation_model:.4f} eV against {WATER_FORMATION_EV:.4f} eV "
                   f"and would move this answer by "
                   f"{half_o2_from_model - half_o2_from_water:+.4f} eV per oxygen atom")
                + ".")})

    # ---- site ordering against experiment --------------------------------------------
    ordering = sorted(site_energies.items(), key=lambda kv: kv[1])
    ordering_text = ", ".join(f"{k} {v:+.3f}" for k, v in ordering)
    if reference_site is None:
        gates.append({
            "name": "model_site_ordering_matches_experiment", "kind": "physical",
            "status": "not_applicable",
            "detail": (f"no experimentally established site is tabulated for {adsorbate} "
                       f"on {symbol}({facet}), so the computed ordering ({ordering_text}) "
                       f"is reported without a reference to test it against.")})
    else:
        # Two sites within 20 meV are not ordered by this model, and claiming they are
        # would manufacture a disagreement out of round-off: CO on Pt(111) puts bridge and
        # fcc 0.0001 eV apart here.
        floor = min(site_energies.values()) + SITE_DEGENERACY_EV
        tied = sorted(s for s, v in site_energies.items() if v <= floor)
        agrees = reference_site[0] in tied
        gates.append({
            "name": "model_site_ordering_matches_experiment", "kind": "physical",
            "status": "passed" if agrees else "warning",
            "detail": (
                f"this run's ordering at {coverage_ML:.3f} ML is {ordering_text} eV, so "
                f"the model's most stable site is {most_stable} "
                f"({'tied within ' + str(SITE_DEGENERACY_EV) + ' eV with ' + ', '.join(t for t in tied if t != most_stable) if len(tied) > 1 else 'unambiguously'}); "
                f"the experimentally established site is {reference_site[0]} "
                f"({reference_site[1]})."
                + ("" if agrees else
                   f" The measured site sits "
                   f"{site_energies[reference_site[0]] - site_energies[most_stable]:+.3f} "
                   f"eV above the model's minimum, more than the {SITE_DEGENERACY_EV} eV "
                   f"below which this model does not order sites at all. This is the "
                   f"CO/Pt(111) puzzle and its relatives: every GGA "
                   f"functional puts CO in a hollow site on Pt(111) and Cu(111) where "
                   f"experiment sees it atop, and a potential fitted to GGA data inherits "
                   f"that error rather than curing it. It is graded a warning and not a "
                   f"failure because the energy at the requested site is still the "
                   f"quantity that was asked for and is still within the benchmark "
                   f"window; but any conclusion of the form 'this adsorbate prefers site "
                   f"X' taken from this engine is not supported, and a coverage or "
                   f"microkinetic model built on the site assignment would be wrong."))})

    # ---- the experimental adsorption energy ------------------------------------------
    if benchmark is None or not coverage_ok:
        near = [k for k in EXPERIMENTAL_EADS if k[0] == z and k[2] == adsorbate]
        gates.append({
            "name": "agrees_with_the_experimental_adsorption_energy", "kind": "numerical",
            "status": "not_applicable",
            "detail": (
                (f"no experimental adsorption energy is tabulated for {adsorbate} on "
                 f"{symbol}({facet}) at the {site} site."
                 + (f" It is tabulated for the same system at the {near[0][3]} site, which "
                    f"is the site occupied at low coverage; the measurement describes that "
                    f"site and not this one, so comparing them would certify the wrong "
                    f"configuration." if near else "")
                 ) if benchmark is None else
                (f"an experimental value is tabulated for {adsorbate} on {symbol}({facet}) "
                 f"at the {site} site, but this run is at {coverage_ML:.3f} ML and every "
                 f"tabulated value is a low-coverage determination (at or below "
                 f"{BENCHMARK_MAX_COVERAGE_ML:g} ML). Adsorption energy is strongly "
                 f"coverage dependent -- CO on Pt(111) falls from -1.9 eV in the dilute "
                 f"limit to -1.2 eV at half a monolayer -- so the two are different "
                 f"quantities and the comparison is withdrawn rather than made against the "
                 f"wrong number. Use supercell_size >= 2 to reach the regime the "
                 f"measurement describes.")
                + f" This run therefore has no external confrontation and its "
                  f"{value:+.4f} eV is supported by nothing outside the model.")})
        reference_value = None
    else:
        reference_value, spread, provenance = benchmark
        window = spread + MODEL_TOLERANCE_EV
        deviation = value - reference_value
        gates.append(reference_gate(
            "refinement_ladder_is_a_usable_error_estimate", unc, reference_value,
            f"the experimental adsorption energy of {adsorbate} on {symbol}({facet})",
            value=value, reference_kind="external_benchmark"))
        gates.append(gate(
            "agrees_with_the_experimental_adsorption_energy", "numerical",
            abs(deviation) <= window,
            f"UMA-oc20 gives {value:+.4f} eV against the experimental "
            f"{reference_value:+.4f} eV (difference {deviation:+.4f} eV) on the "
            f"elemental-gas-molecule scale. {provenance} The window is "
            f"{window:.2f} eV = {spread:.2f} eV of experimental spread plus "
            f"{MODEL_TOLERANCE_EV:.2f} eV, which is what an RPBE-trained potential can "
            f"honestly claim: OC20's reference DFT is RPBE and this model reproduces that "
            f"functional's answer, including its systematic under-binding of CO, not "
            f"nature's."
            + (f" NOTE: that window is wider than the quantity itself "
               f"({window:.2f} eV against |{reference_value:+.2f}| eV), so passing it "
               f"does not distinguish a correct binding energy from no binding at all. "
               f"Read the deviation, which is published as a secondary observable, rather "
               f"than the pass." if window > abs(reference_value) else "")))

    # ---- the measured bond length ----------------------------------------------------
    structure = EXPERIMENTAL_BOND_LENGTH.get((z, facet, adsorbate, site))
    if structure is None:
        gates.append({
            "name": "agrees_with_the_measured_bond_length", "kind": "numerical",
            "status": "not_applicable",
            "detail": (f"no diffraction bond length is tabulated for {adsorbate} at the "
                       f"{site} site of {symbol}({facet}); this run's relaxed value is "
                       f"{primary['bond_angstrom']:.3f} A and nothing outside the model "
                       f"tests it.")})
        d_reference = None
    else:
        d_reference, d_spread, d_provenance = structure
        d_window = d_spread + BOND_LENGTH_TOLERANCE_ANGSTROM
        gates.append(gate(
            "agrees_with_the_measured_bond_length", "numerical",
            abs(primary["bond_angstrom"] - d_reference) <= d_window,
            f"the relaxed {adsorbate}-{symbol} distance is "
            f"{primary['bond_angstrom']:.3f} A against a measured {d_reference:.2f} +- "
            f"{d_spread:.2f} A (difference "
            f"{primary['bond_angstrom'] - d_reference:+.3f} A, window {d_window:.2f} A). "
            f"{d_provenance}. This is an independent confrontation with a different "
            f"observable from the energy: a geometry can only land here if the adsorbate "
            f"is bonded through the right atom, at the right site, at the right height. "
            f"It fails for any run in which the adsorbate desorbs or migrates -- H2O on "
            f"Pt(111) ends 4.5 A out -- and it is the check that would catch a CO "
            f"adsorbed through its oxygen."))

    # -------------------------------------------------------------------------- emit
    secondary = [
        {"name": "adsorption_energy_kJ_per_mol", "value": value * EV_KJ, "unit": "kJ/mol"},
        {"name": "adsorption_energy_water_referenced_eV",
         "value": e_ads_water_referenced, "unit": "eV"},
        {"name": "experimental_adsorption_energy_eV",
         "value": reference_value if reference_value is not None else float("nan"),
         "unit": "eV"},
        {"name": "deviation_from_experiment_eV",
         "value": (value - reference_value) if reference_value is not None else float("nan"),
         "unit": "eV"},
        {"name": "coverage_monolayer", "value": coverage_ML, "unit": "-"},
        {"name": "coverage_sensitivity_eV", "value": coverage_shift, "unit": "eV"},
        {"name": "slab_thickness_spread_eV", "value": max(ladder) - min(ladder), "unit": "eV"},
        {"name": "vacuum_sensitivity_eV", "value": vacuum_sensitivity, "unit": "eV"},
        {"name": "adsorbate_bond_length_angstrom",
         "value": primary["bond_angstrom"], "unit": "A"},
        {"name": "measured_bond_length_angstrom",
         "value": d_reference if d_reference is not None else float("nan"), "unit": "A"},
        {"name": "adsorbate_height_above_surface_angstrom",
         "value": primary["height_angstrom"], "unit": "A"},
        {"name": "lateral_drift_from_site_angstrom",
         "value": primary["drift_angstrom"], "unit": "A"},
        {"name": "relaxed_lattice_constant_angstrom", "value": a_relaxed, "unit": "A"},
        {"name": "experimental_lattice_constant_angstrom",
         "value": a_experimental, "unit": "A"},
        {"name": "clean_slab_surface_energy_J_per_m2",
         "value": surface_energy_J_m2, "unit": "J/m^2"},
        {"name": "water_formation_energy_model_eV",
         "value": water_formation_model, "unit": "eV"},
        {"name": "gas_reference_energy_eV", "value": e_gas_elemental, "unit": "eV"},
        {"name": "clean_slab_energy_eV", "value": e_clean, "unit": "eV"},
        {"name": "adslab_energy_eV", "value": primary["e_total"], "unit": "eV"},
    ]
    for name, energy in sorted(site_energies.items()):
        secondary.append({"name": f"adsorption_energy_at_{name}_site_eV",
                          "value": energy, "unit": "eV"})

    emit({
        "ok": True,
        "engine_version": engine_version(),
        "observable": {
            "name": "adsorption_energy_eV",
            "value": value,
            "unit": "eV",
            "uncertainty": unc,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": secondary,
            "system": (f"{adsorbate} at the {site} site of {symbol}({facet}), "
                       f"{n_cell}x{n_cell}x{n_layers} slab, {n_free} layers relaxed, "
                       f"{vacuum:g} A vacuum, {coverage_ML:.3f} ML"),
            "convention": (
                "E_ads = E(slab+adsorbate) - E(slab) - E(gas reference), all UMA-oc20 "
                "total energies, both slabs relaxed under the same constraint. The "
                "published value uses the elemental-gas-molecule reference "
                "(CO, 1/2 H2, 1/2 O2, 1/2 N2, H2O); "
                "adsorption_energy_water_referenced_eV uses OC20's own reference set "
                "(O <- H2O - H2, OH <- H2O - 1/2 H2). Negative means bound. No "
                "zero-point, thermal or entropic correction is applied to either side, "
                "so this is an electronic energy difference and not an enthalpy."),
            "oxygen_reference": (
                "1/2 E(O2) = E(H2O) - E(H2) - dEf(H2O) with the experimental heat of "
                "formation" if o_ref_code == 0 else
                "1/2 E(O2) taken from the model's own O2 molecule"),
            "site_energies_eV": {k: round(v, 6) for k, v in site_energies.items()},
            "most_stable_site": most_stable,
            "thickness_ladder_eV": {str(L): round(ladder_runs[L]["e_ads"], 6) for L in rungs},
            "coverage_probe": {"cell": f"{probe_cell}x{probe_cell}",
                               "coverage_ML": 1.0 / probe_cell ** 2,
                               "e_ads_eV": coverage_run["e_ads"]},
            "gas_reference_energies_eV": {k: round(v, 6) for k, v in gas_energy.items()},
            "half_o2_energy_eV": {"water_anchored": half_o2_from_water,
                                  "model_own_o2": half_o2_from_model},
            "relaxation": {"fmax_eV_per_A": FMAX_EV_PER_ANGSTROM,
                           "max_steps": MAX_OPTIMISER_STEPS,
                           "slab_relaxations": len(all_runs)},
            "solver": ("fairchem UMA-S-1p1 machine-learned interatomic potential, oc20 "
                       "task head, LBFGS relaxation with OC20's bottom-layer constraint"),
        },
    })


if __name__ == "__main__":
    guard_main(body)
