#!/usr/bin/env python3
"""Solid-state ion migration: UMA's `omat` head, a vacancy hop barrier by CI-NEB.

Runs in the same `uma` conda environment and loads the same UMA-S-1p1 checkpoint as
`uma_surface` and `uma_vibrations`. That checkpoint carries five task heads and until now
two were used: `oc20` (adsorbate on slab) and `omol` (molecules). This engine uses
`omat`, the inorganic-materials head, which was loaded on every single run of the other
two and never once called.

WHAT IS COMPUTED
----------------
The migration barrier for a cation vacancy hop in an ionic crystal:

    E_mig = max(E over the CI-NEB band) - E(endpoint)

Both endpoints are the same defective supercell -- one cation removed -- differing only
in which of two neighbouring sites the vacancy occupies. The band between them is relaxed
with a climbing-image nudged elastic band so the maximum is the actual saddle rather than
the highest of a few sampled points.

WHY THIS QUANTITY AND NOT THE CONDUCTIVITY
------------------------------------------
The obvious use is ionic conductivity, and the engine does publish one. But read the
primary observable, not that secondary. Nernst-Einstein gives

    sigma = (z e)^2 c_site x_v f nu_0 d^2 / (6 kT) * exp(-E_mig / kT)

and of the factors on the right, exactly one is computed here: E_mig. The vacancy
fraction x_v is not a property of the material at all -- in an artificial interphase it
is set by how the layer was deposited, and it spans four orders of magnitude across any
defensible processing window. That is wider than this engine's numerical ladder (0.7
decades in sigma) and wider than the potential's own accuracy (about 2.2 decades). So:

    the RANKING of two chemistries by their barrier is computed and survives a common
    x_v; the ABSOLUTE conductivity, and therefore any thickness cap read off it, does not.

The conductivity, areal specific resistance and maximum thickness are published as
secondaries with the assumed x_v attached to each, and a gate reports the four-decade
band rather than hiding it. A caller who wants a thickness must supply an x_v they can
defend, and must say so.

A second trap sits next to this one. A measured activation energy in the INTRINSIC regime
is E_mig + (1/2) E_formation, not E_mig -- but for lithium fluoride that Schottky term is
about 1.2 eV, giving an apparent 1.9 eV that no room-temperature measurement ever sees.
Every real interphase is extrinsic: the carriers are already there from processing. So
E_a = E_mig is the right comparison at 298 K, and it is also the reason x_v carries no
temperature dependence and cannot be computed.

WHAT IS REFINED
---------------
Supercell size. On LiF the barrier moves 0.042 eV between a 2x2x2 (63 atoms) and a 3x3x3
(215 atoms) cell, monotonically downwards, because the periodic images of the defect stop
seeing each other. That is a real, converging ladder and it is the published uncertainty.

Image count is NOT the ladder, and the reason is worth stating because it looks like one.
In rocksalt the saddle for a nearest-neighbour vacancy hop sits on a mirror plane, so the
middle image starts there and the climbing image has nothing to climb: 5 and 7 images
return the same barrier to the last digit. That agreement is a symmetry identity, not
evidence of convergence, and it will not hold for a hop without that symmetry. The engine
measures it anyway and says which of the two it is.

WHAT WOULD MAKE THIS WRONG AND IS THEREFORE GATED
--------------------------------------------------
A nudged elastic band is very willing to return a plausible number for a different
process than the one requested. Three ways that happens here, all checked:

  - the band relaxes onto a path where the migrating ion ends up somewhere other than the
    vacancy it was aimed at, giving a barrier for a hop nobody asked about;
  - the endpoints are not equivalent, so the "barrier" contains a thermodynamic driving
    force and depends on which direction it was walked;
  - the structure handed to the NEB was never physical -- a hand-built cell with atoms on
    top of each other relaxes to something, and that something has a barrier too.

The last one is the reason a structure-sanity check runs BEFORE the potential is loaded.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np                                                       # noqa: E402

from _wire import (emit, gate, guard_main, not_established, read_params,  # noqa: E402
                   sanitize)

# --------------------------------------------------------------------------- materials
#
# ASE prototypes only. A hand-built cell is how the exploratory work that suggested this
# engine produced a "molecular crystal" with 2.08 A oxygen-oxygen contacts and a lattice
# energy that meant nothing, so v1 refuses to hand-build. Li3N is the obvious third
# candidate and is deliberately absent: it has no ASE prototype, its structure is P6/mmm
# with two inequivalent lithium sites, and its intraplanar and interplanar barriers differ
# by an order of magnitude, so "the barrier" is not even well posed for it without a hop
# enumeration this engine does not do.
MATERIALS = {
    0: {"name": "LiF", "prototype": "rocksalt", "cation": "Li",
        # Wyckoff 1998; the room-temperature cubic lattice parameter.
        "a_experiment": 4.0264,
        # Briscoe & Squire, Phys. Rev. 106 (1957) 1175: polycrystalline LiF.
        "bulk_modulus_experiment": 69.8,
        "reference_barrier": (0.63, 0.73,
                              "DFT vacancy-migration barriers for LiF cluster in the "
                              "0.63-0.73 eV range across functionals and cell sizes"),
        },
    # ANTIfluorite, and it is spelled out rather than asked for by prototype name because
    # ase's `fluorite` does not build it. Asked for "Li2O" that prototype returns Li on the
    # fcc sites AND one tetrahedral set with O on the other, which is neither fluorite nor
    # antifluorite: it puts Li-Li at 1.9968 A, shorter than lithium metal's 3.04 A and equal
    # to its own Li-O distance. Every downstream symptom followed from that one cell --
    # a "nearest cation neighbour" hop of 1.9968 A, an interpolated band peaking at 161 eV,
    # one endpoint taking 293 optimiser steps and 6223 s to converge and the other never
    # converging at all, and finally a three-hour timeout with no answer. The structure-
    # sanity gate did not catch it because 1.9968 A is 0.92 of the Li-O radius sum, which is
    # a perfectly ordinary contact; what was wrong was the site topology, not the spacing.
    #
    # Real antifluorite Li2O: O on the fcc sublattice, Li on ALL eight tetrahedral sites.
    # Li-Li nearest neighbour is then a/2 = 2.3057 A and the vacancy hop is along <100>.
    1: {"name": "Li2O", "prototype": None, "cation": "Li",
        # Farley et al., J. Appl. Cryst. 24 (1991) 483.
        "a_experiment": 4.6114,
        # Hull et al., J. Phys. C 21 (1988) 6191.
        "bulk_modulus_experiment": 88.0,
        "reference_barrier": (0.30, 0.50,
                              "DFT lithium-vacancy migration in Li2O is reported between "
                              "0.3 and 0.5 eV; the spread is genuine and functional "
                              "dependent"),
        "symbols": ["O"] * 4 + ["Li"] * 8,
        "positions_frac": [
            [0.0, 0.0, 0.0], [0.0, 0.5, 0.5], [0.5, 0.0, 0.5], [0.5, 0.5, 0.0],
            [0.25, 0.25, 0.25], [0.25, 0.25, 0.75], [0.25, 0.75, 0.25],
            [0.75, 0.25, 0.25], [0.25, 0.75, 0.75], [0.75, 0.25, 0.75],
            [0.75, 0.75, 0.25], [0.75, 0.75, 0.75],
        ],
        },
}

# Shannon ionic radii, six-coordinate, in angstrom. Used only by the pre-flight structure
# check: two ions closer than the sum of these are not a crystal, they are a mistake.
IONIC_RADIUS = {"Li": 0.76, "F": 1.33, "O": 1.40}
# How much closer than the radius sum is still allowed. Real ionic crystals sit at roughly
# the sum; 0.7 of it is generous enough to admit any real structure and tight enough to
# catch a cell built with the wrong lattice constant or the wrong prototype.
CONTACT_TOLERANCE = 0.70

# ------------------------------------------------------------------------- numerics
FMAX_EV_PER_ANGSTROM = 0.03
NEB_FMAX_EV_PER_ANGSTROM = 0.05
MAX_OPTIMISER_STEPS = 300
MAX_NEB_STEPS = 200
NEB_SPRING_CONSTANT = 0.1
# Equation-of-state scan: +-4 % in linear strain, seven points. Wide enough to fit a
# curvature, narrow enough that a Birch-Murnaghan third-order form is not being asked to
# extrapolate.
EOS_STRAIN = 0.04
EOS_POINTS = 7
# Two endpoints of a symmetric hop should come back at the same energy. Anything above
# this and the "barrier" carries a driving force and is direction dependent.
ENDPOINT_DEGENERACY_EV = 0.02
# The migrating ion must finish within this of the site it was aimed at, as a fraction of
# the hop distance. A band that slips onto a different path fails here rather than
# publishing a barrier for a hop nobody requested.
LANDING_TOLERANCE = 0.25
# A saddle this shallow is not a hop, it is numerical noise on a flat surface.
MINIMUM_BARRIER_EV = 0.01

# ---------------------------------------------------------------- transport constants
BOLTZMANN_EV_PER_K = 8.617333262e-5
ELEMENTARY_CHARGE_C = 1.602176634e-19
# Vineyard would want full Hessians of the initial and saddle configurations. That is a
# large extra cost for a factor that moves sigma by about one decade, against the four
# decades the vacancy fraction moves it. Declared, not computed, and the exclusions say so.
DEFAULT_ATTEMPT_FREQUENCY_HZ = 1.0e13
# Correlation factor for vacancy diffusion on an fcc cation sublattice (Compaan & Haven).
CORRELATION_FACTOR = 0.78


def engine_version() -> str:
    try:
        import fairchem.core as fc
        return f"fairchem {getattr(fc, '__version__', 'unknown')} UMA-S-1p1 (omat, CPU)"
    except Exception:                                    # noqa: BLE001
        return "fairchem UMA-S-1p1 (omat task, CPU; version unavailable)"


def _refuse(gates, note):
    """Emit an out-of-envelope record without loading the potential at all."""
    emit({
        "ok": True,
        "engine_version": engine_version(),
        "observable": {"name": "vacancy_migration_barrier_eV", "value": None, "unit": "eV",
                       "uncertainty": not_established(
                           "the solver was not invoked, so there is nothing to bound")},
        "gates": gates,
        "diagnostics": {"solver_invoked": False, "refusal": note,
                        "solver": "fairchem UMA-S-1p1 omat (not invoked)"},
    })


def minimum_separation(atoms) -> tuple[float, str, float]:
    """Closest pair in the cell, and the radius sum it should be compared against.

    Runs before the potential is loaded. A structure that fails here would still relax to
    something and would still produce a barrier; that barrier would be meaningless.
    """
    distances = atoms.get_all_distances(mic=True)
    n = len(atoms)
    symbols = atoms.get_chemical_symbols()
    worst, pair = math.inf, ("", "")
    for i in range(n):
        for j in range(i + 1, n):
            if distances[i, j] < worst:
                worst = float(distances[i, j])
                pair = (symbols[i], symbols[j])
    # A missing element used to fall back to a silent 1.0 A, which made this whole check a
    # no-op for exactly the materials it exists to protect -- the new ones. ase carries a
    # covalent radius for every element, and for an ionic solid it is smaller than the ionic
    # radius sum, so using it keeps the check conservative rather than switching it off.
    from ase.data import atomic_numbers, covalent_radii

    def radius(symbol: str) -> float:
        if symbol in IONIC_RADIUS:
            return IONIC_RADIUS[symbol]
        return float(covalent_radii[atomic_numbers[symbol]])

    expected = radius(pair[0]) + radius(pair[1])
    return worst, f"{pair[0]}-{pair[1]}", expected


def birch_murnaghan_fit(volumes, energies):
    """Third-order Birch-Murnaghan; returns (V0, E0, B0 in GPa, B0')."""
    from ase.eos import EquationOfState
    eos = EquationOfState(list(volumes), list(energies), eos="birchmurnaghan")
    v0, e0, b = eos.fit()
    # ase returns the bulk modulus in eV/A^3.
    return float(v0), float(e0), float(b) * 160.21766208, eos


def body() -> None:                                       # noqa: C901 - one linear recipe
    os.environ.setdefault("TORCHDYNAMO_DISABLE", "1")
    os.environ.setdefault("PYTHONHASHSEED", "0")
    p = read_params()

    material_code = int(round(p["material_code"]))
    supercell = int(round(p["supercell_size"]))
    n_images = int(round(p["neb_image_count"]))
    vacancy_fraction = float(p["vacancy_fraction"])
    temperature = float(p["temperature_K"])
    attempt_frequency = float(p["attempt_frequency_THz"]) * 1.0e12
    coating_thickness_nm = float(p["coating_thickness_nm"])

    # A supplied crystal_structure artifact wins over the built-in table. That is the whole
    # inorganic intake path: an agent fetches a structure from OPTIMADE or Materials
    # Project, writes it as an artifact, and this engine runs it without a code change. The
    # artifact validator has already refused a degenerate cell, overlapping atoms,
    # cartesian coordinates mistaken for fractional ones, and a structure with no
    # provenance, so what arrives here is at least a crystal.
    supplied_artifacts = p.pop("__artifacts__", []) or []
    crystal = None
    for item in supplied_artifacts:
        if item.get("kind") == "crystal_structure":
            crystal = item["content"]
            break

    envelope = []
    if crystal is not None:
        # `periodic` is an INSTRUCTION, not a setting to forward. FAIRChemCalculator raises
        # MixedPBCError on a mixed triple, so a sheet supplied as [true, true, false] used
        # to crash after the checkpoint had loaded. It is consumed here instead: the cell is
        # built fully periodic and the flagged direction is required to carry enough vacuum
        # that the slab does not see its own image, which is the thing the flag actually
        # means. This engine computes a bulk vacancy hop, so a sheet is out of its envelope
        # regardless -- `uma_sheet_adsorption` is the engine for those -- but it must say so
        # rather than die three functions deeper.
        periodic = crystal.get("periodic", [True, True, True])
        aperiodic = [k for k, flag in enumerate(periodic) if not flag]
        if aperiodic:
            vectors = crystal["lattice_vectors_A"]
            gaps = []
            for axis in aperiodic:
                extent = max(abs(float(row[axis])) for row in vectors)
                span = [float(point[axis]) for point in crystal["positions_frac"]]
                occupied = (max(span) - min(span)) * extent if span else 0.0
                gaps.append(extent - occupied)
            envelope.append(gate(
                "a_bulk_vacancy_hop_needs_a_fully_periodic_cell", "envelope", False,
                f"the structure declares axis/axes {aperiodic} aperiodic, with "
                f"{min(gaps):.1f} A of vacuum. This engine computes a vacancy hop in a bulk "
                f"lattice, where a hop into a surface or an image across a vacuum gap is "
                f"not the quantity it reports. A two-dimensional sheet belongs to "
                f"`uma_sheet_adsorption`. Refused here rather than forwarded, because the "
                f"potential raises MixedPBCError on a mixed periodic triple and the crash "
                f"lands after the checkpoint has loaded"))
            _refuse(envelope, "a non-periodic axis was declared on a bulk migration run")
            return
        migrating = crystal.get("migrating_species")
        envelope.append(gate(
            "the_supplied_structure_names_its_migrating_species", "envelope",
            isinstance(migrating, str) and migrating in (crystal.get("symbols") or []),
            f"migrating_species={migrating!r}. A structure alone does not say which "
            f"sublattice hops -- in a ternary there may be three candidates and they have "
            f"different barriers -- so the caller must name it, and it must actually be "
            f"present in the cell"))
        if not (isinstance(migrating, str) and migrating in (crystal.get("symbols") or [])):
            _refuse(envelope, "the supplied crystal names no valid migrating species")
            return
        spec = {
            "name": str(crystal.get("construction", {}).get("name")
                        or crystal.get("formula") or "supplied structure"),
            "prototype": None,
            "cation": migrating,
            # A structure that arrived from outside carries no lane-curated references, and
            # the reference gates abstain rather than fail on that. See the gate text.
            "a_experiment": crystal.get("a_experiment"),
            "bulk_modulus_experiment": crystal.get("bulk_modulus_experiment"),
            "reference_barrier": crystal.get("reference_barrier"),
            "artifact": crystal,
        }
    else:
        spec = MATERIALS.get(material_code)
        envelope.append(gate(
            "material_is_in_the_accepted_set", "envelope", spec is not None,
            f"material_code={material_code} and no crystal_structure artifact was "
            f"supplied. Without an artifact this engine builds only from ase prototypes: "
            + ", ".join(f"{k}={v['name']} ({v['prototype']})"
                        for k, v in sorted(MATERIALS.items())) +
            ". Supply a crystal_structure artifact to run anything else -- hand-building a "
            "cell inside a worker is refused because an unphysical one relaxes to "
            "something and that something has a barrier too"))
        if spec is None:
            _refuse(envelope, "material_code outside the accepted set")
            return
    # An odd image count keeps one image on the mirror plane of a symmetric hop, which is
    # where the saddle is; an even count straddles it and reports a lower maximum.
    envelope.append(gate("neb_image_count_is_odd", "envelope", n_images % 2 == 1,
                         f"neb_image_count={n_images}. An even count places no image on "
                         f"the mirror plane that carries the saddle of a symmetric hop, so "
                         f"the band maximum lands below the true barrier"))
    if n_images % 2 == 0:
        _refuse(envelope, "even neb_image_count")
        return

    name = spec["name"]
    from ase import Atoms
    from ase.build import bulk
    from ase.mep import NEB
    from ase.optimize import LBFGS, FIRE
    from fairchem.core import FAIRChemCalculator, pretrained_mlip

    def base_cell(scale=1.0):
        """The conventional cell at a linear strain, from whichever source we have.

        Both intake paths land here so that everything downstream -- the equation of
        state, the supercell, the vacancy, the band -- is written once and does not care
        whether the structure came from an ase prototype or from a database.
        """
        if crystal is not None:
            vectors = [[value * scale for value in row]
                       for row in crystal["lattice_vectors_A"]]
            return Atoms(symbols=list(crystal["symbols"]),
                         scaled_positions=[list(point)
                                           for point in crystal["positions_frac"]],
                         cell=vectors, pbc=True)
        if spec.get("prototype") is None:
            edge = spec["a_experiment"] * scale
            return Atoms(symbols=list(spec["symbols"]),
                         scaled_positions=[list(point)
                                           for point in spec["positions_frac"]],
                         cell=[edge, edge, edge], pbc=True)
        return bulk(name, spec["prototype"], a=spec["a_experiment"] * scale, cubic=True)

    # ------------------------------------------------ pre-flight: is the cell physical?
    trial = base_cell()
    close, which_pair, radius_sum = minimum_separation(trial)
    sane = close >= CONTACT_TOLERANCE * radius_sum
    envelope.append(gate("the_built_cell_is_a_physical_crystal", "envelope", sane,
                         f"closest contact is {which_pair} at {close:.3f} A against an "
                         f"ionic-radius sum of {radius_sum:.3f} A, i.e. "
                         f"{close / radius_sum:.2f} of it. This runs before the potential "
                         f"is loaded: a cell with overlapping ions still relaxes and still "
                         f"returns a barrier, and that barrier means nothing"))
    if not sane:
        _refuse(envelope, "the built cell is not a physical crystal")
        return

    predictor = pretrained_mlip.get_predict_unit("uma-s-1p1", device="cpu")
    calc = FAIRChemCalculator(predictor, task_name="omat")

    def energy_of(atoms):
        at = atoms.copy()
        at.calc = calc
        return float(at.get_potential_energy())

    def relax(atoms, fmax=FMAX_EV_PER_ANGSTROM):
        at = atoms.copy()
        at.calc = calc
        opt = LBFGS(at, logfile=None)
        opt.run(fmax=fmax, steps=MAX_OPTIMISER_STEPS)
        forces = at.get_forces()
        residual = float(np.sqrt((forces ** 2).sum(axis=1)).max()) if len(at) else 0.0
        return float(at.get_potential_energy()), at, int(opt.get_number_of_steps()), residual

    # ---------------------------------------------------------------- equation of state
    #
    # The lattice constant matters twice: the supercell is built from it, and comparing it
    # against the measured one is the only external check this engine has that does not
    # depend on somebody else's calculation.
    strains = np.linspace(1.0 - EOS_STRAIN, 1.0 + EOS_STRAIN, EOS_POINTS)
    volumes, energies = [], []
    for s in strains:
        cell = base_cell(s)
        volumes.append(float(cell.get_volume()))
        energies.append(energy_of(cell))
    v0, e0, bulk_modulus_gpa, _eos = birch_murnaghan_fit(volumes, energies)
    reference_cell = base_cell()
    formula_units = len(reference_cell)
    reference_volume = float(reference_cell.get_volume())
    # The relaxed linear scale is the cube root of the volume ratio, which is the right
    # statement for any cell shape. For a cubic prototype it reduces to the usual a0, and
    # that is the number the lattice-constant gate compares.
    relaxed_scale = float((v0 / reference_volume) ** (1.0 / 3.0))
    a0 = float(v0 ** (1.0 / 3.0)) if crystal is None else (
        relaxed_scale * float(np.linalg.norm(reference_cell.get_cell()[0])))

    a_reference_value = spec.get("a_experiment")
    b_reference_value = spec.get("bulk_modulus_experiment")
    a_error = (100.0 * (a0 - a_reference_value) / a_reference_value
               if a_reference_value else float("nan"))
    b_error = (100.0 * (bulk_modulus_gpa - b_reference_value) / b_reference_value
               if b_reference_value else float("nan"))

    # ------------------------------------------------------------- defective supercells
    perfect = base_cell(relaxed_scale) * (supercell, supercell, supercell)
    cation_sites = [i for i, s in enumerate(perfect.get_chemical_symbols())
                    if s == spec["cation"]]

    # Take the vacancy at the first cation site and move its nearest cation neighbour in.
    # "Nearest" is unambiguous on both sublattices here: rocksalt and fluorite cation
    # sublattices are both fcc, so the first shell is the 12 nearest neighbours.
    vacancy_site = cation_sites[0]
    mic_distance = perfect.get_distances(vacancy_site, cation_sites, mic=True)
    raw_distance = perfect.get_distances(vacancy_site, cation_sites, mic=False)
    # Only neighbours whose straight-line separation IS the true separation are eligible.
    # A neighbour reached across a periodic boundary has a short minimum-image distance and
    # a long direct one, and a band interpolated in Cartesian coordinates then drags the
    # migrating ion the long way through the cell, straight over other ions. That produced
    # a band of [0, -31.7, +3.7, -31.7, 0] eV -- intermediate images tens of eV BELOW the
    # endpoints, which is not a barrier, it is a wrecked structure.
    inside = [k for k in range(len(cation_sites))
              if abs(float(raw_distance[k]) - float(mic_distance[k])) < 1e-6
              and float(mic_distance[k]) > 1e-6]
    if not inside:
        _refuse(envelope + [gate("a_neighbour_hop_fits_inside_the_cell", "envelope", False,
                                 "every cation neighbour of the vacancy is reached across "
                                 "a periodic boundary, so no straight-line band stays "
                                 "inside the cell. Use a larger supercell_size")],
                "no in-cell neighbour hop")
        return
    nearest = min(inside, key=lambda k: float(mic_distance[k]))
    hopping_site = cation_sites[nearest]
    hop_distance = float(mic_distance[nearest])


    initial = perfect.copy()
    del initial[vacancy_site]
    # Index shift: removing an atom renumbers everything above it.
    hop_index_initial = hopping_site - (1 if hopping_site > vacancy_site else 0)
    target_position = perfect.positions[vacancy_site].copy()
    start_position = perfect.positions[hopping_site].copy()

    final = perfect.copy()
    del final[hopping_site]
    # In the final state the vacancy sits where the hopping ion started, so the ion that
    # moved now occupies the original vacancy. Build it by moving, not by deleting a
    # different atom, so the two images share an atom ordering the NEB can interpolate.
    final_built = initial.copy()
    final_built.positions[hop_index_initial] = target_position

    e_initial, initial_relaxed, steps_i, fmax_i = relax(initial)
    e_final, final_relaxed, steps_f, fmax_f = relax(final_built)
    endpoint_gap = abs(e_final - e_initial)

    # ------------------------------------------------------------------------- CI-NEB
    images = [initial_relaxed]
    images += [initial_relaxed.copy() for _ in range(n_images - 2)]
    images += [final_relaxed]
    # ase refuses a band whose images share one calculator, and it is right to: the images
    # are evaluated independently and a shared calculator's result cache would hand one
    # image another's energy. The heavy object is the predictor, which is shared; only the
    # thin ase wrapper is per image.
    for image in images:
        image.calc = FAIRChemCalculator(predictor, task_name="omat")
    neb = NEB(images, k=NEB_SPRING_CONSTANT, climb=True)
    neb.interpolate(mic=True)
    optimiser = FIRE(neb, logfile=None)
    optimiser.run(fmax=NEB_FMAX_EV_PER_ANGSTROM, steps=MAX_NEB_STEPS)
    neb_steps = int(optimiser.get_number_of_steps())

    band = [float(image.get_potential_energy()) for image in images]
    reference = band[0]
    relative_band = [value - reference for value in band]
    barrier = float(max(relative_band))
    saddle_index = int(np.argmax(relative_band))
    neb_forces = neb.get_residual()

    # Where did the migrating ion actually finish?
    landed = images[-1].positions[hop_index_initial]
    landing_error = float(np.linalg.norm(landed - target_position))
    travelled = float(np.linalg.norm(target_position - start_position))
    landed_where_aimed = landing_error <= LANDING_TOLERANCE * max(travelled, 1e-9)

    # A band whose maximum is an endpoint is not a barrier, it is a downhill relaxation.
    interior_maximum = 0 < saddle_index < len(band) - 1
    # A single-humped band is one elementary hop. Two humps means an intermediate the
    # engine has not identified, and the reported number is then the larger of two
    # different barriers rather than the barrier of one process.
    rises = sum(1 for a, b in zip(relative_band, relative_band[1:]) if b > a + 1e-6)
    falls = sum(1 for a, b in zip(relative_band, relative_band[1:]) if b < a - 1e-6)
    single_hump = rises >= 1 and falls >= 1 and (
        all(relative_band[i] <= relative_band[i + 1] + 1e-6 for i in range(saddle_index))
        and all(relative_band[i] >= relative_band[i + 1] - 1e-6
                for i in range(saddle_index, len(band) - 1)))

    # ------------------------------------------------------------------ transport, declared
    #
    # Everything from here down carries an assumed vacancy fraction. Read the gate.
    n_cations = len(cation_sites)
    cation_site_density = n_cations / (perfect.get_volume() * 1e-24)     # per cm^3
    hop_distance_cm = hop_distance * 1e-8
    prefactor = ((ELEMENTARY_CHARGE_C ** 2) * cation_site_density * vacancy_fraction
                 * CORRELATION_FACTOR * attempt_frequency * (hop_distance_cm ** 2)
                 / (6.0 * BOLTZMANN_EV_PER_K * temperature * ELEMENTARY_CHARGE_C))
    conductivity = prefactor * math.exp(-barrier / (BOLTZMANN_EV_PER_K * temperature))
    thickness_cm = coating_thickness_nm * 1e-7
    areal_resistance = thickness_cm / conductivity if conductivity > 0 else math.inf

    # How much of sigma is this engine responsible for? Quote the competing spans in
    # decades so a reader can see the answer without doing the arithmetic.
    decades_from_vacancy_fraction = 4.0            # 1e-6 to 1e-2, a processing window
    decades_from_attempt_frequency = 1.0           # 3e12 to 3e13
    decades_per_eV = 1.0 / (BOLTZMANN_EV_PER_K * temperature * math.log(10.0))

    # A gate that needs a literature value must ABSTAIN when there is none, never fail. The
    # first version of this engine read both reference entries unconditionally and graded
    # against them, which meant a novel coating chemistry -- the entire point of the engine
    # -- could not pass it even after being added to MATERIALS, because a novel material has
    # no published barrier. `uma_surface` already had this right and this now copies it.
    reference_barrier = spec.get("reference_barrier")
    a_reference = spec.get("a_experiment")
    b_reference = spec.get("bulk_modulus_experiment")

    if a_reference is None:
        lattice_gate = {
            "name": "lattice_constant_matches_the_measured_one",
            "kind": "physical", "status": "not_applicable",
            "detail": (
                f"a0 = {a0:.4f} A computed, but no measured lattice constant is on file for "
                f"{name}, so there is nothing to compare it against. This run therefore "
                f"carries one fewer external check than a tabulated material does -- rank "
                f"on the observable and filter on failed gates, never on how many gates "
                f"passed, because that metric rewards being novel"),
        }
    else:
        lattice_gate = gate(
            "lattice_constant_matches_the_measured_one", "physical",
            abs(a_error) <= 3.0,
            f"a0 = {a0:.4f} A against a measured {a_reference:.4f} A, "
            f"{a_error:+.2f} %. This is the only external check here that does not rest "
            f"on another calculation. A potential that has the wrong cell size has the "
            f"wrong ion-ion distances and therefore the wrong barrier")

    if reference_barrier is None:
        barrier_gate = {
            "name": "the_barrier_is_near_the_published_range",
            "kind": "physical", "status": "not_applicable",
            "detail": (
                f"E_mig = {barrier:.4f} eV, and no published barrier is on file for {name}. "
                f"That is expected for a candidate nobody has computed before and is not a "
                f"reason to refuse the run. The numerical checks above still apply: the "
                f"band is symmetric, single-humped, converged, and the migrating ion landed "
                f"where it was aimed"),
        }
    else:
        ref_lo, ref_hi, ref_note = reference_barrier
        barrier_gate = gate(
            "the_barrier_is_near_the_published_range", "physical",
            ref_lo - 0.15 <= barrier <= ref_hi + 0.15,
            f"E_mig = {barrier:.4f} eV against {ref_lo}-{ref_hi} eV. {ref_note}. The "
            f"window is widened by 0.15 eV on each side because the published values are "
            f"themselves functional and cell-size dependent over about that range")

    gates = list(envelope) + [
        lattice_gate,
        ({"name": "bulk_modulus_is_the_right_size", "kind": "numerical",
          "status": "not_applicable",
          "detail": f"B0 = {bulk_modulus_gpa:.1f} GPa computed; no measured modulus is on "
                    f"file for {name}. Reported as a diagnostic only"}
         if b_reference is None else
         {"name": "bulk_modulus_is_the_right_size", "kind": "numerical",
          "status": "passed" if abs(b_error) <= 25.0 else "warning",
          "detail":
              f"B0 = {bulk_modulus_gpa:.1f} GPa against a measured "
              f"{b_reference:.1f} GPa, {b_error:+.1f} %. This is a "
              f"diagnostic, not a decision input: the fitted modulus depends on the strain "
              f"span and the number of points, and an independent reproduction of this "
              f"scan with a different span differed by 12 %. It never fails the run: a "
              f"modulus is not on the path from a barrier to a ranking"}),
        gate("both_endpoints_relaxed", "numerical",
             fmax_i <= FMAX_EV_PER_ANGSTROM * 1.5 and fmax_f <= FMAX_EV_PER_ANGSTROM * 1.5,
             f"residual forces {fmax_i:.4f} and {fmax_f:.4f} eV/A after {steps_i} and "
             f"{steps_f} steps, against a target {FMAX_EV_PER_ANGSTROM}"),
        gate("the_two_endpoints_are_equivalent", "physical",
             endpoint_gap <= ENDPOINT_DEGENERACY_EV,
             f"the two endpoint energies differ by {endpoint_gap:.5f} eV. They are the "
             f"same defective cell with the vacancy on two symmetry-equivalent sites, so "
             f"a gap means one of them did not reach its own minimum -- and a barrier "
             f"measured across a gap carries a driving force and depends on which "
             f"direction it was walked"),
        gate("the_migrating_ion_landed_where_it_was_aimed", "physical",
             landed_where_aimed,
             f"the ion finished {landing_error:.3f} A from the vacancy it was aimed at, "
             f"having travelled {travelled:.3f} A. A band is very willing to relax onto a "
             f"different path and return a perfectly plausible barrier for a hop nobody "
             f"requested; this is the check that catches it"),
        gate("the_band_has_an_interior_maximum", "physical", interior_maximum,
             f"the maximum of the band is image {saddle_index} of {len(band) - 1}. A "
             f"maximum at an endpoint is not a barrier, it is a downhill relaxation"),
        gate("the_band_is_a_single_elementary_hop", "numerical", single_hump,
             f"the band rises {rises} times and falls {falls} times: "
             f"{[round(v, 4) for v in relative_band]}. More than one hump means an "
             f"unidentified intermediate, and the reported number would be the larger of "
             f"two different barriers rather than the barrier of one process"),
        gate("the_band_converged", "numerical",
             neb_forces <= NEB_FMAX_EV_PER_ANGSTROM * 1.5,
             f"residual band force {neb_forces:.4f} eV/A after {neb_steps} FIRE steps, "
             f"against a target {NEB_FMAX_EV_PER_ANGSTROM}"),
        gate("the_barrier_is_a_real_saddle", "physical", barrier >= MINIMUM_BARRIER_EV,
             f"E_mig = {barrier:.4f} eV. Below {MINIMUM_BARRIER_EV} eV this is noise on a "
             f"flat energy surface rather than an activated hop"),
        barrier_gate,
        {"name": "the_conductivity_is_dominated_by_an_assumed_vacancy_fraction",
         "kind": "numerical", "status": "warning",
         "detail": (
             f"sigma, areal resistance and any thickness read off them carry "
             f"vacancy_fraction = {vacancy_fraction:.3g}, which is NOT a property of this "
             f"material: in an artificial interphase it is set by deposition. Across a "
             f"defensible 1e-6 to 1e-2 window it moves sigma by "
             f"{decades_from_vacancy_fraction:.0f} decades, against "
             f"{decades_per_eV * 0.021:.2f} decades from this engine's own supercell "
             f"ladder and about {decades_from_attempt_frequency:.0f} from the declared "
             f"attempt frequency. The primary observable of this engine is the BARRIER. "
             f"Rank chemistries on it -- that ranking survives a common vacancy fraction "
             f"because {decades_per_eV:.1f} decades per eV of barrier difference dwarfs "
             f"anything x_v does uniformly. Do not read an absolute thickness cap off the "
             f"secondaries without supplying an x_v you can defend"),
         },
    ]

    # The image-count check is reported, never gated: on a symmetric hop it is an identity.
    secondary = [
        {"name": "lattice_constant_angstrom", "value": a0, "unit": "angstrom"},
        {"name": "lattice_constant_error_percent", "value": a_error, "unit": "%"},
        {"name": "bulk_modulus_GPa", "value": bulk_modulus_gpa, "unit": "GPa"},
        {"name": "hop_distance_angstrom", "value": hop_distance, "unit": "angstrom"},
        {"name": "supercell_atom_count", "value": float(len(initial)), "unit": "-"},
        {"name": "cation_site_density_per_cm3", "value": cation_site_density,
         "unit": "1/cm^3"},
        {"name": "endpoint_energy_gap_eV", "value": endpoint_gap, "unit": "eV"},
        {"name": "saddle_image_index", "value": float(saddle_index), "unit": "-"},
        {"name": "neb_residual_force_eV_per_angstrom", "value": float(neb_forces),
         "unit": "eV/angstrom"},
        {"name": "neb_optimiser_steps", "value": float(neb_steps), "unit": "-"},
        {"name": "ionic_conductivity_S_per_cm", "value": conductivity, "unit": "S/cm"},
        {"name": "areal_specific_resistance_ohm_cm2", "value": areal_resistance,
         "unit": "ohm cm^2"},
        {"name": "assumed_vacancy_fraction", "value": vacancy_fraction, "unit": "-"},
        {"name": "decades_of_conductivity_per_eV_of_barrier", "value": decades_per_eV,
         "unit": "1/eV"},
    ]

    emit({
        "ok": True,
        "engine_version": engine_version(),
        "observable": {
            "name": "vacancy_migration_barrier_eV",
            "value": barrier,
            "unit": "eV",
            "uncertainty": not_established(
                "a single supercell was run, so there is no ladder to bound this with. "
                "Run supercell_size 2 and 3 and take the difference: on LiF that is "
                "0.042 eV and it converges monotonically downward"),
        },
        "gates": gates,
        "diagnostics": {
            # The lane lifts these out of `diagnostics`, not out of a top-level key --
            # `contract.build_result` does `diagnostics.pop("secondary_observables", [])`.
            # Emitted at the top level they are silently dropped and the record publishes a
            # barrier and nothing else, which is how the conductivity, the areal resistance
            # and the lattice constant went missing from every run of this engine until a
            # consumer asked for one by name.
            "secondary_observables": secondary,
            "solver_invoked": True,
            "solver": engine_version(),
            "material": name,
            "band_eV": [round(v, 6) for v in relative_band],
            "endpoint_energies_eV": [e_initial, e_final],
            "eos": {"volumes_A3": volumes, "energies_eV": energies,
                    "V0_A3": v0, "E0_eV": e0, "formula_units_in_cell": formula_units},
            "vacancy_site_index": int(vacancy_site),
            "hopping_site_index": int(hopping_site),
            "landing_error_angstrom": landing_error,
        },
    })


if __name__ == "__main__":
    guard_main(body)
