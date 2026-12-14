#!/usr/bin/env python3
"""Engine registry of OmniPhysVerifier.

Each engine declares:
  - the interpreter it runs under (resolved from the environment variables in ENVIRONMENTS.md)
  - its worker script
  - its input parameters, with units and hard applicability bounds
  - the scope statement and exclusions that go into every result

The bounds here are OBJECTIVE ones only: physical impossibility, numerical
domain limits, and documented model-validity limits.  Where a boundary is a
matter of scientific judgement it is declared as a `soft` bound: exceeding it
does not fail the run, it is recorded as a warning check and the caller decides.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

LANE = Path(__file__).resolve().parents[1]
# Root under which the per-solver environments live. See ENVIRONMENTS.md for the layout
# and for the per-environment overrides `_py` honours.
WORKSPACES = Path(
    os.environ.get("PHYSROUTE_WORKSPACES_ROOT", str(LANE.parent))
).expanduser().resolve()
WORKERS = LANE / "workers"
# The verifier's own interpreter (numpy, scipy, pyscf, scikit-fem, pybamm, ...). Defaults to
# a virtual environment at `verifier/.venv-lane`.
LANE_PYTHON = os.environ.get("PHYSROUTE_LANE_PYTHON",
                             str(LANE / ".venv-lane" / "bin" / "python"))
# The Meep interpreter (conda-forge `pymeep`). Defaults to `verifier/.conda-meep`.
MEEP_PYTHON = os.environ.get("PHYSROUTE_MEEP_PYTHON",
                             str(LANE / ".conda-meep" / "bin" / "python"))
# The FAIRChem UMA interpreter (fairchem-core, ase, rdkit; sevenn for the two-potential
# engines). Defaults to `$PHYSROUTE_WORKSPACES_ROOT/uma/bin/python`.
UMA_PYTHON = os.environ.get("PHYSROUTE_UMA_PYTHON",
                            str(WORKSPACES / "uma" / "bin" / "python"))
# A plain CPython 3 with numpy; used by engines that call a standalone binary.
SYSTEM_PYTHON = os.environ.get("PHYSROUTE_SYSTEM_PYTHON",
                               shutil.which("python3") or "python3")


def _molecular_library_bounds() -> tuple[int, int]:
    """Highest receptor and analyte code the shared molecular library actually carries.

    Derived rather than written down, so that dropping candidates into
    `workers/_complex_library_extra.json` widens the declared parameter domain with it. The
    alternative -- a hand-maintained ceiling -- is either too tight, which refuses a
    candidate the library can build, or too loose, which admits a code with no entry and
    turns a graded refusal into a worker crash.

    The library's own top-level imports are stdlib only (rdkit is imported inside its
    functions), so this is safe from the lane interpreter. If it cannot be read for any
    reason the registry falls back to the built-in set rather than failing to import.
    """
    import importlib.util

    try:
        spec = importlib.util.spec_from_file_location(
            "_complex_library_bounds", str(WORKERS / "_complex_library.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return max(module.RECEPTORS), max(module.ANALYTES)
    except Exception:                                    # noqa: BLE001
        return 5, 7


RECEPTOR_CODE_MAX, ANALYTE_CODE_MAX = _molecular_library_bounds()


def _raspa_library_bounds() -> tuple[int, int]:
    """Highest framework and adsorbate code the shared RASPA library actually carries.

    Same reasoning as `_molecular_library_bounds`, and the same failure modes if it were
    hand-maintained: too tight refuses a framework whose fixture is sitting right there,
    too loose admits a code with no entry and turns a graded refusal into a worker crash.
    Dropping a framework into `workers/_raspa_library_extra.json` -- or a row into
    `workers/_raspa_library_bulk.tsv`, which is where the shipped eleven thousand live --
    widens the declared parameter domain with it. That is not a hypothetical: the bound
    moved from 1,271 to 10,960 when the CoRE MOF shelf went from a stratified sample to
    every eligible structure, and nothing in this file changed.

    That library's top-level imports are stdlib only, so this is safe from the lane
    interpreter. If it cannot be read the registry falls back to the built-in set rather
    than failing to import.
    """
    import importlib.util

    try:
        spec = importlib.util.spec_from_file_location(
            "_raspa_library_bounds", str(WORKERS / "_raspa_library.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return max(module.FRAMEWORKS), max(module.ADSORBATES)
    except Exception:                                    # noqa: BLE001
        return 1, 1


RASPA_FRAMEWORK_CODE_MAX, RASPA_ADSORBATE_CODE_MAX = _raspa_library_bounds()


def _sheet_library_bounds() -> tuple[int, int]:
    """Highest sheet and channel code the shared 2-D materials library actually carries.

    Third instance of the same pattern, for the same reason. `workers/_sheet_library.py`
    holds the sheet structures and the channel band parameters that `uma_sheet_adsorption`
    and `sheet_gate_capacitance` read, and `tools/sheet_entry.py` drops generated entries --
    the rGO cells, which no database has -- into `workers/_sheet_library_extra.json`. A
    hand-maintained ceiling here would go stale the first time somebody generated a
    structure, and going stale in the tight direction refuses a sheet that is sitting right
    there in the library.

    That module's top-level imports are stdlib only, so this is safe from the lane
    interpreter. If it cannot be read the registry falls back to the two sheets and five
    channels the workers shipped with, rather than failing to import.
    """
    import importlib.util

    try:
        spec = importlib.util.spec_from_file_location(
            "_sheet_library_bounds", str(WORKERS / "_sheet_library.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return max(module.SHEETS), max(module.CHANNELS)
    except Exception:                                    # noqa: BLE001
        return 1, 4


SHEET_CODE_MAX, SHEET_CHANNEL_CODE_MAX = _sheet_library_bounds()


def _ester_library_bounds() -> int:
    """Highest ester placement code `workers/_ester_library.py` actually carries.

    Fourth instance of the pattern `_complex_library_bounds`, `_raspa_library_bounds` and
    `_sheet_library_bounds` already use, for the same reason. The placements are the
    candidate set of E-B's ordering, so a screening campaign widens them by writing
    `workers/_ester_library_extra.json` -- and a ceiling written down here by hand would
    go stale the first time somebody did, in the direction that refuses a placement the
    library can already build.

    That module's top-level imports are stdlib only, so this is safe from the lane
    interpreter. If it cannot be read the registry falls back to the eleven placements the
    worker shipped with rather than failing to import.
    """
    import importlib.util

    try:
        spec = importlib.util.spec_from_file_location(
            "_ester_library_bounds", str(WORKERS / "_ester_library.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return max(module.ESTERS)
    except Exception:                                    # noqa: BLE001
        return 10


ESTER_CODE_MAX = _ester_library_bounds()


def _monomer_library_bounds() -> int:
    """Highest monomer code the conjugated-monomer shelf actually carries.

    Derived rather than written down, so that dropping a SMILES into
    `workers/_monomer_library_extra.json` widens the declared parameter domain with it.
    The shelf's own top-level imports are stdlib only, so this is safe from the lane
    interpreter; if it cannot be read the registry falls back to the released 31 rather
    than failing to import.
    """
    import importlib.util

    try:
        spec = importlib.util.spec_from_file_location(
            "_monomer_library_bounds", str(WORKERS / "_monomer_library.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return max(module.MONOMERS)
    except Exception:                                    # noqa: BLE001
        return 30


MONOMER_CODE_MAX = _monomer_library_bounds()


def _colorimetry_shelf_bounds() -> int:
    """Highest spectrum code the colorimetry shelf actually carries.

    That module's top-level imports are stdlib plus numpy, and numpy is present in the
    lane interpreter, so this is safe to read at registry-import time. If it cannot be
    read for any reason the registry falls back to the 36 shipped spectra rather than
    failing to import.
    """
    import importlib.util

    try:
        spec = importlib.util.spec_from_file_location(
            "_colorimetry_bounds", str(WORKERS / "_colorimetry.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return max(module.SPECTRA)
    except Exception:                                    # noqa: BLE001
        return 35


SPECTRUM_CODE_MAX = _colorimetry_shelf_bounds()


def _py(env: str, rel: str) -> str:
    """Interpreter of one solver environment.

    `PHYSROUTE_PYTHON_<ENV>` (for example `PHYSROUTE_PYTHON_CANTERA`) names the interpreter
    directly; otherwise it is `rel` under `PHYSROUTE_WORKSPACES_ROOT`.
    """
    override = os.environ.get("PHYSROUTE_PYTHON_" + env.upper())
    return override or str(WORKSPACES / rel)


def _bin(name: str, rel: str) -> str:
    """A standalone solver binary. `PHYSROUTE_<NAME>_BINARY` names it directly; otherwise it
    is `rel` under `PHYSROUTE_WORKSPACES_ROOT`."""
    override = os.environ.get("PHYSROUTE_" + name.upper() + "_BINARY")
    return override or str(WORKSPACES / rel)


# param: (unit, default, hard_min, hard_max, soft_min, soft_max, description)
Param = tuple


ENGINES: dict[str, dict] = {
    # ------------------------------------------------------------------ catalysis
    "cantera_kinetics": {
        "title": "Gas-phase / surface-analogue reversible kinetics and CSTR conversion",
        "domain": "catalysis",
        "interpreter": _py("cantera", "cantera/.venv/bin/python"),
        "worker": str(WORKERS / "cantera_kinetics.py"),
        "library": "cantera",
        "scope": (
            "Single reversible first-order reaction A<=>B in an ideal-gas phase with "
            "constant-cp thermodynamics, evaluated as a closed batch reactor to equilibrium "
            "and as a continuous stirred-tank reactor at the requested residence time."
        ),
        "exclusions": [
            "No real surface mechanism, coverage effects, or site balance.",
            "No transport limitation; this is a perfectly mixed reactor.",
            "Thermodynamics are caller-declared, not from a validated database.",
            "The BALANCE of the feed is product B: inlet_mole_fraction_A = 0.8 means 0.2 "
            "B, not 0.2 inert. At the declared defaults that puts the feed slightly past "
            "equilibrium (B/A = 0.25 against Kc = 0.247), so the reaction runs backward "
            "and the equilibrium conversion of A is correctly NEGATIVE. That is physics, "
            "not a fault, and the engine states the direction explicitly.",],
        "params": {
            "temperature_K":        ("K",        700.0,  100.0, 4000.0,  250.0, 1500.0, "reactor temperature"),
            "pressure_Pa":          ("Pa",     101325.0,    1.0,  1e9,   1e3,    1e7,  "reactor pressure"),
            "pre_exponential_A":    ("1/s",      2.5e3,  1e-12,  1e18,  1e-3,   1e15, "Arrhenius prefactor of the forward step"),
            "temperature_exponent": ("-",         0.25,  -5.0,    5.0,  -2.0,    2.0,  "Arrhenius b"),
            "activation_energy_J_per_mol": ("J/mol", 15000.0, 0.0, 1.0e6, 0.0, 4.0e5, "forward activation energy"),
            "delta_h_J_per_mol":    ("J/mol",  12000.0, -1.0e6, 1.0e6, -4e5,   4e5,  "reaction enthalpy at 300 K"),
            "delta_s_J_per_mol_K":  ("J/mol/K",    5.0, -1000.0, 1000.0, -300.0, 300.0, "reaction entropy at 300 K"),
            "inlet_mole_fraction_A": ("-",         0.8,    0.0,   1.0,   0.01,   1.0,  "inlet A mole fraction"),
            "residence_time_s":     ("s",         0.05,  1e-9,   1e6,   1e-6,   1e4,  "CSTR residence time"),
        },
        "observable": ("equilibrium_conversion_of_A", "-"),
    },
    # ------------------------------------------------------------------ adsorption
    "pygaps_isotherm": {
        "title": "Single- and multi-component adsorption equilibrium, Henry regime and IAST selectivity",
        "domain": "adsorption",
        "interpreter": _py("pygaps", "pygaps/.venv/bin/python"),
        "worker": str(WORKERS / "pygaps_isotherm.py"),
        "library": "pygaps",
        "scope": (
            "Langmuir-model pure-component isotherms for two species generated from caller "
            "parameters, fitted by pyGAPS, reduced to Henry constants, and combined by IAST "
            "at the requested bulk composition and pressure."
        ),
        "exclusions": [
            "No measured isotherm; the points are generated from the declared model.",
            "IAST assumes an ideal adsorbed solution and thermodynamic consistency.",
            "No kinetics, no heat of adsorption, no framework flexibility.",
        ],
        "params": {
            "temperature_K":      ("K",     298.0,   10.0, 2000.0,  77.0,  600.0, "isotherm temperature"),
            "saturation_A_mol_per_kg": ("mol/kg", 10.0, 1e-6, 1e4,  0.01,  100.0, "A saturation loading"),
            "affinity_A_per_bar": ("1/bar",   2.0,  1e-12,  1e12,  1e-6,   1e6,  "A Langmuir affinity"),
            "saturation_B_mol_per_kg": ("mol/kg",  6.0, 1e-6, 1e4,  0.01,  100.0, "B saturation loading"),
            "affinity_B_per_bar": ("1/bar",   0.4,  1e-12,  1e12,  1e-6,   1e6,  "B Langmuir affinity"),
            "total_pressure_bar": ("bar",     1.0,  1e-9,   1e4,   1e-6,   200.0, "bulk total pressure"),
            "bulk_fraction_A":    ("-",       0.5,   0.0,    1.0,   0.001, 0.999, "bulk mole fraction of A"),
        },
        "observable": ("iast_selectivity_A_over_B", "-"),
    },
    # ------------------------------------------------------- porous-media transport / reaction
    "openpnm_transport": {
        "title": "Porous-network diffusion with a first-order sink; effective diffusivity and Thiele modulus",
        "domain": "porous_transport",
        "interpreter": _py("openpnm", "openpnm/.venv/bin/python"),
        "worker": str(WORKERS / "openpnm_transport.py"),
        "library": "openpnm",
        "scope": (
            "One-dimensional pore-network Fickian diffusion on a linear Cubic network with an "
            "optional linear (first-order) volumetric sink, fixed-concentration inlet and outlet."
        ),
        "exclusions": [
            "Synthetic network geometry; no imaged pore structure.",
            "Linear kinetics only; no Langmuir-Hinshelwood or coverage dependence.",
            "Isothermal, single component, no convection.",
            "Both ends have fixed concentrations. The published reaction-effectiveness "
            "ratio belongs to that two-Dirichlet slab and is not the textbook pellet "
            "effectiveness factor with a symmetry/no-flux centre boundary.",
            "Geometric obstruction enters only as the lumped ratio porosity/tortuosity on "
            "a straight-through cubic lattice. That is the Bruggeman-style statement "
            "D_eff = D*porosity/tortuosity, not a resolved pore morphology: no pore-size "
            "distribution, no percolation threshold, no Knudsen or surface diffusion, and "
            "no dead-end porosity. Two media with the same ratio are the same medium here.",],
        "params": {
            "length_m":          ("m",      1.0e-3,  1e-9,   1e3,   1e-6,  1.0,   "domain length"),
            "area_m2":           ("m^2",    1.0e-6,  1e-18,  1e6,   1e-12, 1.0,   "cross-sectional area"),
            "diffusivity_m2_per_s": ("m^2/s", 2.0e-5, 1e-18,  1e2,   1e-12, 1e-2,  "bulk molecular diffusivity in the open fluid"),
            "inlet_concentration_mol_per_m3": ("mol/m^3", 40.0, 0.0, 1e9, 1e-6, 1e6, "inlet concentration"),
            "outlet_concentration_mol_per_m3": ("mol/m^3", 0.0, 0.0, 1e9, 0.0, 1e6, "outlet concentration"),
            "rate_constant_per_s": ("1/s",     0.0,   0.0,   1e12,   0.0,   1e6,  "first-order volumetric sink"),
            "porosity":          ("-",       1.0,   1e-6,    1.0,   0.2,   0.8,   "void fraction open to diffusion; 1 is an open channel"),
            "tortuosity":        ("-",       1.0,     1.0,   50.0,   1.0,   6.0,  "path-length multiplier; 1 is straight through"),
            "n_pores":           ("-",        41,      5,   4001,     11,   801,  "pores along the line"),
        },
        "observable": ("effective_diffusivity_m2_per_s", "m^2/s"),
    },
    # ------------------------------------------------------------ optics / photovoltaics
    "solcore_optics": {
        "title": "Coherent thin-film stack optics and spectral short-circuit current",
        "domain": "photovoltaics",
        "interpreter": _py("solcore", "solcore/.venv/bin/python"),
        "worker": str(WORKERS / "solcore_optics.py"),
        "library": "solcore",
        "scope": (
            "Normal- or oblique-incidence coherent transfer-matrix optics for an "
            "air / antireflection / absorber / air stack with caller-supplied constant n,k, "
            "integrated against a flat photon flux to a short-circuit current density."
        ),
        "exclusions": [
            "Constant (non-dispersive) optical constants.",
            "Flat photon flux, not a measured AM1.5G spectrum.",
            "No carrier transport, recombination, or contact model.",
            "Coherent transfer matrix, so the absorber must be thin enough for its "
            "interference fringes to be resolved on the wavelength grid. Measured over "
            "400-1100 nm at the finest rung (1499 points), that ceiling is about 15 um -- "
            "an order of magnitude below the recommended thickness range, which is set by "
            "what the optics library will accept rather than by what it can resolve. "
            "Beyond it the fringe gate fails and the run is `inconclusive`.",],
        "params": {
            "arc_n":            ("-",     2.0,   1.0,  10.0,   1.0,   4.0,  "ARC refractive index"),
            "arc_thickness_nm": ("nm",  100.0,   0.0, 1e5,     0.0, 2000.0, "ARC thickness"),
            "absorber_n":       ("-",     3.5,   1.0,  10.0,   1.0,   6.0,  "absorber refractive index"),
            "absorber_k":       ("-",     0.2,   0.0,  10.0,   0.0,   2.0,  "absorber extinction coefficient"),
            "absorber_thickness_nm": ("nm", 500.0, 1.0, 1e7,   10.0,  1e5,  "absorber thickness"),
            "wavelength_min_nm": ("nm",  400.0, 100.0, 3.0e4, 250.0, 2500.0, "spectrum start"),
            "wavelength_max_nm": ("nm", 1100.0, 100.0, 3.0e4, 300.0, 4000.0, "spectrum end"),
            "photon_flux_per_m2_s_m": ("1/(m^2 s m)", 5.0e26, 0.0, 1e35, 1e20, 1e30, "flat spectral photon flux"),
            "collection_efficiency": ("-", 0.9,   0.0,   1.0,   0.1,   1.0,  "carrier collection efficiency"),
            "incidence_angle_deg": ("deg", 0.0,   0.0,  89.9,   0.0,  60.0,  "angle of incidence"),
        },
        "observable": ("spectral_Jsc_A_per_m2", "A/m^2"),
    },
    # ------------------------------------------------------------ readout circuits
    "ngspice_circuit": {
        "title": "Native ngspice two-diode photovoltaic cell: Voc, Jsc, fill factor, maximum power",
        "domain": "photovoltaic_device",
        "interpreter": _py("solcore", "solcore/.venv/bin/python"),
        "worker": str(WORKERS / "ngspice_circuit.py"),
        "library": "ngspice",
        "native_binary": _bin("ngspice", "ngspice/bin/ngspice"),
        "scope": (
            "Finite-area two-diode equivalent circuit solved by native ngspice-46 with a DC "
            "voltage sweep, including series and shunt resistance."
        ),
        "exclusions": [
            "Lumped equivalent circuit; no spatial current crowding or distributed series resistance.",
            "Ideality factors and saturation currents are caller-declared, not extracted from a measurement.",
            "Isothermal at the declared temperature.",
            "The DC sweep is run at very tight tolerances, and at isolated photocurrents "
            "ngspice's operating point fails part-way through the sweep. The engine now "
            "refuses a truncated output file rather than extrapolating from the rows that "
            "survived; the symptom is an `inconclusive` verdict on an input a few parts "
            "per million away from one that runs clean.",],
        "params": {
            "photocurrent_density_A_per_m2": ("A/m^2", 390.7, 0.0, 1e6, 1.0, 1000.0, "Jsc"),
            "j01_A_per_m2": ("A/m^2", 1.0e-12, 1e-30, 1e-2, 1e-20, 1e-6, "diode-1 saturation current density AT 27 C; ngspice scales it to the operating temperature"),
            "j02_A_per_m2": ("A/m^2", 1.0e-8,  0.0,   1e-1, 0.0,   1e-4, "diode-2 saturation current density AT 27 C; ngspice scales it to the operating temperature"),
            "ideality_1":  ("-",       1.0,    0.5,    3.0,  1.0,   1.5,  "diode-1 ideality"),
            "ideality_2":  ("-",       2.0,    0.5,    5.0,  1.5,   3.0,  "diode-2 ideality"),
            "series_resistance_ohm_cm2": ("ohm cm^2", 0.5, 0.0, 1e4, 0.0, 20.0, "lumped series resistance"),
            "shunt_resistance_ohm_cm2":  ("ohm cm^2", 1.0e4, 1.0, 1e12, 100.0, 1e8, "lumped shunt resistance"),
            "area_cm2":    ("cm^2",    1.0,   1e-8,   1e6,  1e-4,  1e4,  "active area"),
            "temperature_K": ("K",   300.0,   50.0,  700.0, 250.0, 400.0, "cell temperature"),
        },
        "observable": ("open_circuit_voltage_V", "V"),
    },
    # ------------------------------------------------------------ semiconductor devices
    "devsim_moscap": {
        "title": "One-dimensional MOS capacitor: DEVSIM Poisson solution against the exact Boltzmann reference",
        "domain": "semiconductor_device",
        "interpreter": _py("devsim", "devsim/.venv/bin/python"),
        "worker": str(WORKERS / "devsim_moscap.py"),
        "library": "devsim",
        "scope": (
            "Equilibrium one-dimensional metal / oxide / p-type-silicon capacitor solved by DEVSIM "
            "and compared against the exact first-integral Poisson-Boltzmann surface charge."
        ),
        "exclusions": [
            "No interface traps, no fixed oxide charge, flat-band voltage set to zero.",
            "Boltzmann statistics; no degenerate doping, no quantum confinement.",
            "Equilibrium only; no transport, no frequency response.",
        ],
        "params": {
            "acceptor_density_cm3": ("1/cm^3", 1.0e16, 1e10, 1e20, 1e14, 1e18, "substrate doping"),
            "oxide_thickness_nm":   ("nm",       10.0,  0.3, 1e4,   1.0, 500.0, "gate oxide thickness"),
            "silicon_thickness_um": ("um",        2.0, 0.05, 1e3,   0.5, 100.0, "substrate thickness"),
            "temperature_K":        ("K",       300.0, 50.0, 700.0, 250.0, 450.0, "device temperature"),
            "gate_voltage_V":       ("V",         0.2, -5.0,   5.0,  -2.0,   2.0, "gate bias"),
            "oxide_relative_permittivity": ("-",  3.9,  1.0,  100.0, 2.0,  40.0, "oxide dielectric constant"),
        },
        "observable": ("gate_charge_C_per_cm2", "C/cm^2"),
    },
    # ------------------------------------------------------------ molecular simulation, GCMC
    "raspa3_gcmc": {
        "title": "Grand-canonical Monte Carlo adsorption loading with a seed-replicate interval",
        "domain": "molecular_simulation",
        "interpreter": SYSTEM_PYTHON,
        "worker": str(WORKERS / "raspa3_gcmc.py"),
        "library": "raspa3",
        "native_binary": _bin("raspa3", "raspa3/bin/raspa3"),
        "scope": (
            "A single adsorbate in a rigid nanoporous framework with ChargeMethod=None, at "
            "the caller's temperature and pressure, sampled by RASPA3 grand-canonical Monte "
            "Carlo over independent random seeds, with a tenth-pressure Henry control. Two "
            "frameworks are built in -- all-silica MFI (silicalite-1) and IRMOF-1 (MOF-5) "
            "-- and two adsorbates, methane and CO2; both built-in pairs come from fixtures "
            "that study 1 ran roughly forty GCMC jobs through. The framework/adsorbate pair "
            "is selected by parameter, and the tables are data: further entries are added "
            "through workers/_raspa_library_extra.json without a code change."
        ),
        "exclusions": [
            "Frameworks and adsorbates are a data table, not a fixed pair, but each entry "
            "still needs a read-only fixture directory: a CIF, a molecule definition and a "
            "force field on disk. tools/raspa_framework_entry.py generates the table entry "
            "and a force field from a CIF, assigning generic UFF Lennard-Jones parameters "
            "by element -- and a generic force field is the dominant error in this kind of "
            "screen, so a loading computed on one is a screening number, not a prediction. "
            "A structure whose force field matters has to bring its own.",
            "Rigid framework, no charges, no flexibility. ChargeMethod=None means "
            "framework-guest electrostatics are not summed, so a CO2 loading here is "
            "dispersion-dominated: the molecule definition carries site charges but they do "
            "not see the framework. For an uncharged all-silica framework that is exact; "
            "for a MOF with partial charges it is an approximation, and the same one study "
            "1 made.",
            "Short production runs: the seed spread is the uncertainty and it is not small.",
            "The loading is per unit cell. Converting it to mol/kg or g/g needs the "
            "framework's unit-cell mass, which the engine now publishes as a secondary "
            "observable; without that number no consumer can change the basis.",],
        "params": {
            "temperature_K": ("K", 300.0, 20.0, 2000.0, 77.0, 800.0, "external temperature"),
            "pressure_Pa": ("Pa", 100000.0, 1.0, 1e9, 100.0, 1e8, "external pressure"),
            "production_cycles": ("-", 2000, 100, 200000, 500, 50000, "production Monte Carlo cycles"),
            "initialisation_cycles": ("-", 500, 50, 50000, 200, 10000, "initialisation cycles"),
            "unit_cells_per_side": ("-", 2, 1, 5, 1, 3,
                                    "unit cells per side. The floor is 1 because a "
                                    "large-cell framework satisfies minimum image there "
                                    "and MFI does not: the check is now against the "
                                    "selected framework's own shortest perpendicular width "
                                    "(MFI 13.383 A, IRMOF-1 25.832 A) versus twice the 12 "
                                    "A cutoff, and it refuses before dispatch rather than "
                                    "after a 46 s run. The ceiling is 5, not 4, because "
                                    "the library made the old ceiling bite: 27 of the 270 "
                                    "IZA all-silica frameworks -- TON, MTW, MTT, CFI, ATS "
                                    "and the rest of the 1-D channel zeolites -- have a "
                                    "shortest perpendicular width of 5.25 A, so they need "
                                    "5 cells to reach 24 A and could not be run at any "
                                    "allowed box size. The default is unchanged"),
            "independent_seeds": ("-", 3, 2, 8, 2, 5, "independent random seeds"),
            "framework_code": ("-", 0, 0, RASPA_FRAMEWORK_CODE_MAX,
                               0, RASPA_FRAMEWORK_CODE_MAX,
                               "0=MFI_SI (all-silica silicalite-1, Si96O192, 13.383 A "
                               "shortest width), 1=IRMOF-1 (MOF-5, Zn32O104C192H96, 25.832 "
                               "A). Both fixtures carry a CIF, a force field and molecule "
                               "definitions for both adsorbates. Codes above 1 come from "
                               "workers/_raspa_library_extra.json and the upper bound here "
                               "follows that file; each needs its own fixture directory, "
                               "which tools/raspa_framework_entry.py generates from a CIF"),
            "adsorbate_code": ("-", 0, 0, RASPA_ADSORBATE_CODE_MAX,
                               0, RASPA_ADSORBATE_CODE_MAX,
                               "0=methane (the molecule this engine was validated on), "
                               "1=CO2 (three-site; read it as a dispersion-dominated "
                               "loading, see the exclusions). Codes above 1 come from "
                               "workers/_raspa_library_extra.json, and the molecule "
                               "definition each one names must exist in every framework "
                               "fixture it is run against"),
        },
        "observable": ("absolute_loading_molecules_per_unit_cell", "molecules/unit_cell"),
    },
    # ---------------------------------------------------------------- liquid chromatography column
    "cadet_column": {
        "title": "Liquid chromatography column: first moment against the exact linear-LRM value",
        "domain": "liquid_column",
        "interpreter": _py("cadet", "cadet/.venv/bin/python"),
        "worker": str(WORKERS / "cadet_column.py"),
        "library": "cadet",
        "scope": (
            "A rectangular pulse of one solute through a lumped-rate model without pores, "
            "with linear equilibrium binding and axial dispersion, solved by CADET-Core "
            "on an axial mesh ladder and reduced to the chromatogram's first moment."
        ),
        "exclusions": [
            "Linear equilibrium binding only; no competitive or kinetic isotherm.",
            "No particle pores, no film resistance, no gradient elution.",
            "Isothermal, single component, synthetic column geometry.",
            "A single injection into a CLEAN column, not a cycle. The bed starts free of "
            "adsorbate, so the first moment reports the full stoichiometric retardation. A "
            "column re-used without full regeneration carries residual loading and elutes "
            "earlier than this.",
        ],
        "params": {
            "column_length_m": ("m", 0.1, 1e-3, 10.0, 0.01, 2.0, "column length"),
            "cross_section_area_m2": ("m^2", 1e-4, 1e-10, 1.0, 1e-8, 0.1, "cross-sectional area"),
            "porosity": ("-", 0.4, 0.05, 0.95, 0.2, 0.8, "total porosity"),
            "interstitial_velocity_m_per_s": ("m/s", 1e-3, 1e-7, 1.0, 1e-5, 0.1, "interstitial velocity"),
            "axial_dispersion_m2_per_s": ("m^2/s", 1e-7, 1e-12, 1e-2, 1e-10, 1e-4, "axial dispersion"),
            "linear_equilibrium_constant": ("-", 2.0, 0.0, 1e4, 0.0, 100.0, "linear binding equilibrium constant"),
            "feed_concentration_mol_per_m3": ("mol/m^3", 1.0, 1e-9, 1e6, 1e-3, 1e4, "pulse concentration"),
            "injection_duration_s": ("s", 10.0, 1e-3, 1e5, 0.1, 1e4, "pulse duration"),
            "axial_cells": ("-", 100, 10, 2000, 30, 1000, "base number of axial cells"),
        },
        "observable": ("mean_residence_time_s", "s"),
    },
    # ---------------------------------------------------------------- gas-phase column breakthrough
    "ruptura_column": {
        "title": "Fixed-bed breakthrough against the exact linear-isotherm retardation",
        "domain": "gas_column",
        "interpreter": _py("ruptura", "ruptura/.venv/bin/python"),
        "worker": str(WORKERS / "ruptura_column.py"),
        "library": "ruptura",
        "scope": (
            "Single adsorbing species with a Henry isotherm plus an inert carrier in an "
            "isothermal isobaric packed column, integrated by RUPTURA on a grid ladder, "
            "reported as the time at which the outlet reaches half the feed composition."
        ),
        "exclusions": [
            "Linear isotherm only; no competitive or nonlinear adsorption.",
            "Isothermal and isobaric: no heat of adsorption, no pressure drop.",
            "Synthetic column geometry; no measured packing or dispersion.",
            "Single saturation of a CLEAN bed, not a cycle. The column starts empty, so the "
            "breakthrough time is the full stoichiometric capacity. A PSA or TSA bed starts "
            "from its regenerated loading and only the working capacity is available, so the "
            "cyclic adsorption step is shorter than this by the ratio of total to working "
            "capacity -- a factor of 2.53 on a 13X CO2 design point at 4 bar / 0.1 bar. "
            "Nothing here models pressurisation, blowdown, purge, equalisation or the "
            "approach to a cyclic steady state.",
        ],
        "params": {
            "henry_coefficient_mol_per_kg_Pa": ("mol/(kg Pa)", 1e-6, 1e-12, 1e-2, 1e-9, 1e-3, "Henry coefficient"),
            "column_length_m": ("m", 0.3, 1e-3, 100.0, 0.01, 10.0, "column length"),
            "interstitial_velocity_m_per_s": ("m/s", 0.1, 1e-5, 100.0, 1e-3, 10.0, "interstitial velocity"),
            "void_fraction": ("-", 0.4, 0.05, 0.95, 0.2, 0.8, "column void fraction"),
            "particle_density_kg_per_m3": ("kg/m^3", 1000.0, 100.0, 8000.0, 300.0, 3000.0, "particle density"),
            "temperature_K": ("K", 300.0, 100.0, 1200.0, 200.0, 800.0, "column temperature"),
            "total_pressure_Pa": ("Pa", 100000.0, 1000.0, 1e8, 1e4, 1e7, "total pressure"),
            "target_mole_fraction": ("-", 0.05, 1e-9, 0.999, 1e-4, 0.5, "feed mole fraction of the adsorbing species"),
            "mass_transfer_coefficient_per_s": ("1/s", 0.5, 1e-4, 1e4, 0.01, 100.0, "linear driving-force coefficient"),
            "axial_dispersion_m2_per_s": ("m^2/s", 1e-5, 1e-12, 1.0, 1e-9, 1e-2, "axial dispersion"),
            "grid_points": ("-", 60, 20, 600, 30, 400, "base number of axial grid points"),
        },
        "observable": ("breakthrough_time_s", "s"),
    },
    # ------------------------------------------------------------- periodic optics, RCWA
    "grcwa_grating": {
        "title": "Rigorous coupled-wave analysis of a binary dielectric grating",
        "domain": "periodic_optics",
        "interpreter": _py("grcwa", "grcwa/.venv/bin/python"),
        "worker": str(WORKERS / "grcwa_grating.py"),
        "library": "grcwa",
        "scope": (
            "Zeroth-order reflectance and transmittance of a one-dimensional binary "
            "grating in vacuum, at the caller's period, fill factor, index and angle, "
            "refined over three Fourier truncation orders."
        ),
        "exclusions": [
            "One patterned layer, no substrate stack, no dispersion.",
            "The observable is the zeroth (specular) order. The summed efficiency over "
            "all propagating orders is published separately as a secondary observable.",
            "grcwa forms the inverse permittivity by direct matrix inversion of the "
            "Fourier matrix (the Laurent rule), not by Li's inverse rule, so TM "
            "convergence at high index contrast is slow. Measured at the declared "
            "defaults, which realise 99, 129 and 139 in-plane orders: the zeroth order "
            "moves only 0.05 % across those three rungs, yet it sits 0.63 % below the "
            "converged answer an independent Li-rule calculation gives at 1025 orders "
            "(0.5427848 against the 0.5393469 reported here). THE PUBLISHED INTERVAL DOES "
            "NOT BOUND THE TRUNCATION ERROR: the ladder is self-consistent and still "
            "biased, because every rung shares the same Laurent-rule error. Treat the "
            "zeroth-order efficiency of a high-contrast TM grating as accurate to about "
            "one percent, not to the interval width.",
            "The exact slab limit is available only at fill factor 0 or 1.",
        ],
        "params": {
            "period_um": ("um", 0.8, 0.01, 100.0, 0.05, 20.0, "grating period"),
            "grating_thickness_um": ("um", 0.22, 0.001, 20.0, 0.01, 5.0, "patterned layer thickness"),
            "ridge_refractive_index": ("-", 3.5, 1.0, 10.0, 1.0, 5.0, "ridge refractive index"),
            "ridge_extinction_coefficient": ("-", 0.0, 0.0, 5.0, 0.0, 1.0, "ridge extinction coefficient"),
            "fill_factor": ("-", 0.5, 0.0, 1.0, 0.0, 1.0, "ridge fraction of the period; 0 or 1 gives the exact slab limit"),
            "wavelength_um": ("um", 0.6, 0.1, 30.0, 0.2, 12.0, "free-space wavelength"),
            "incidence_angle_deg": ("deg", 0.0, 0.0, 89.0, 0.0, 60.0, "angle of incidence"),
            "fourier_orders": ("-", 101, 5, 200, 9, 121, "base number of Fourier orders"),
        },
        "observable": ("zeroth_order_transmittance", "-"),
    },
    # ----------------------------------------------------------------- thermochemistry
    "pmutt_thermo": {
        "title": "Statistical-mechanical heat capacity and entropy against exact limits",
        "domain": "thermochemistry",
        "interpreter": _py("pmutt", "pmutt/.venv/bin/python"),
        "worker": str(WORKERS / "pmutt_thermo.py"),
        "library": "pmutt",
        "scope": (
            "Ideal-gas partition-function thermochemistry for a caller-declared species: "
            "free translation, a rigid rotor at the requested rotational temperature and "
            "a set of identical harmonic modes, evaluated at one temperature."
        ),
        "exclusions": [
            "Rigid-rotor harmonic-oscillator only: no anharmonicity, no hindered rotors.",
            "Identical vibrational modes; no real frequency spectrum.",
            "Ideal gas at one bar; no real-gas or condensed-phase correction.",
            "Linear rotors only. A nonlinear molecule needs three rotational "
            "temperatures and this schema carries one, so linear_molecule=0 is refused "
            "as out of envelope rather than answered with an inflated entropy.",
        ],
        "params": {
            "temperature_K": ("K", 500.0, 1.0, 6000.0, 50.0, 3000.0, "temperature"),
            "molecular_mass_amu": ("amu", 28.0, 1.0, 500.0, 2.0, 300.0, "molecular mass"),
            "rotational_temperature_K": ("K", 2.88, 0.01, 100.0, 0.05, 90.0, "rotational temperature"),
            "vibrational_wavenumber_cm-1": ("1/cm", 2359.0, 10.0, 5000.0, 50.0, 4000.0, "harmonic wavenumber"),
            "vibrational_mode_count": ("-", 1, 0, 30, 0, 20, "number of identical harmonic modes"),
            "linear_molecule": ("-", 1, 0, 1, 0, 1, "1 = linear rotor, 0 = nonlinear"),
            "spin_degeneracy": ("-", 1, 1, 6, 1, 4, "electronic ground-state degeneracy"),
            # Entropy carries -R ln(sigma); Cp does not. Hard-coding sigma=1 made the
            # entropy of every symmetric molecule wrong with no Cp gate able to see it.
            "rotational_symmetry_number": ("-", 2, 1, 12, 1, 12,
                                           "rotational symmetry number sigma: the number "
                                           "of indistinguishable orientations (1 for CO "
                                           "and HCl, 2 for N2, O2 and CO2)"),
        },
        "observable": ("heat_capacity_over_R", "-"),
    },
    # ------------------------------------------------------ machine-learned potentials / interaction energy
    "uma_interaction": {
        "title": "UMA rigid interaction energy for benchmark and PFAS-recognition dimers",
        "domain": "molecular_interaction",
        "interpreter": UMA_PYTHON,
        "worker": str(WORKERS / "uma_interaction.py"),
        "library": "fairchem",
        "scope": (
            "Supermolecular interaction energy of a rigid dimer at a caller-chosen "
            "separation, evaluated with UMA-S-1p1 on CPU. S22 systems retain their "
            "CCSD(T)/CBS checks; the charged phenylguanidinium/acetate system is an "
            "application-specific PFOA carboxylate-recognition proxy without an energy "
            "benchmark."
        ),
        "exclusions": [
            "Rigid monomers at tabulated geometries; no relaxation.",
            "A machine-learned potential is only as good as its training distribution.",
            "Only the three tabulated dimers carry a benchmark reference.",
            "The phenylguanidinium/acetate ion pair isolates headgroup recognition; it "
            "omits the PFOA tail, explicit solvent, counterions and polymer environment "
            "and is not a binding-free-energy or selectivity calculation.",
        ],
        "params": {
            "system_code": ("-", 0, 0, 3, 0, 3,
                            "0=water dimer, 1=methane dimer, 2=ammonia dimer, "
                            "3=phenylguanidinium/acetate PFAS-headgroup proxy"),
            "separation_angstrom": ("A", 0.0, 0.0, 30.0, 0.0, 8.0,
                                    "centre-of-mass separation; 0 uses the tabulated "
                                    "benchmark or application-proxy contact geometry"),
        },
        "observable": ("interaction_energy_kcal_per_mol", "kcal/mol"),
    },
    # ------------------------------------------- PFAS receptor molecular co-design
    "uma_complex": {
        "title": "UMA pre-relaxation of a PFAS/receptor ion-pair candidate",
        "domain": "molecular_interaction",
        "interpreter": UMA_PYTHON,
        "worker": str(WORKERS / "uma_complex.py"),
        "library": "fairchem",
        "output_artifacts": {
            "uma_relaxed_complex_geometry": "molecular_geometry",
        },
        "scope": (
            "A deterministic receptor/carboxylate candidate and docking pose from the "
            "declared finite library, relaxed with UMA-S-1p1's OMol task on CPU. The "
            "reported gas-phase frozen-fragment interaction is evaluated at that relaxed "
            "geometry, and the geometry is emitted as a content-addressed artifact for "
            "higher-fidelity refinement."
        ),
        "exclusions": [
            "The discrete library contains three guanidinium receptors, PFOA, PFBA and "
            "acetate, with three deterministic headgroup poses; it is not an exhaustive "
            "conformer or receptor search.",
            "The ion-pair gas-phase electronic interaction is not an aqueous binding free "
            "energy and must not be used directly as a binding constant.",
            "No entropy, protonation equilibrium, explicit water, counterions or surface "
            "immobilisation are modelled.",
            "The frozen-fragment energy has no basis-set-superposition correction; the "
            "purpose of this stage is pre-relaxation and screening before xTB/DFT.",
        ],
        "params": {
            "receptor_code": ("-", 0, 0, RECEPTOR_CODE_MAX, 0, RECEPTOR_CODE_MAX,
                              "0=guanidinium, 1=methylguanidinium, 2=phenylguanidinium, "
                              "3=methylammonium, 4=imidazolium, 5=tetramethylammonium "
                              "(no polar hydrogen: an electrostatic-only control). Codes "
                              "above 5 come from workers/_complex_library_extra.json and "
                              "the upper bound here follows that file"),
            "analyte_code": ("-", 0, 0, ANALYTE_CODE_MAX, 0, ANALYTE_CODE_MAX,
                             "0=PFOA, 1=PFBA, 2=acetate, 3=PFOS, and the water background "
                             "4=chloride, 5=nitrate, 6=bicarbonate, 7=sulfate. 8-19 are "
                             "hand-annotated additions in "
                             "workers/_complex_library_extra.json and the rest is the "
                             "shelf in workers/_complex_library_bulk.tsv: FreeSolv, EPA "
                             "PFAS, curated DSSTox contaminants and polymer repeat units. "
                             "Search it by name or SMILES; "
                             "workers/_complex_library_build_manifest.json says which "
                             "codes cannot be constructed and why"),
            "pose_code": ("-", 0, 0, 2, 0, 2,
                          "three deterministic rotations about the headgroup contact axis"),
            "fmax_eV_per_A": ("eV/A", 0.08, 0.01, 0.5, 0.03, 0.2,
                               "UMA BFGS force threshold"),
            "max_steps": ("-", 160, 5, 1000, 20, 500,
                          "maximum UMA BFGS steps"),
        },
        "observable": ("gas_phase_frozen_fragment_interaction_energy_eV", "eV"),
    },
    "xtb_complex": {
        "title": "GFN2-xTB implicit-water refinement of a PFAS/receptor complex",
        "domain": "molecular_interaction",
        "interpreter": _py("cadet", "cadet/.venv/bin/python"),
        "worker": str(WORKERS / "xtb_complex.py"),
        "library": "xtb",
        "input_artifact_kinds": ["molecular_geometry"],
        "required_input_artifacts": {
            "uma_relaxed_complex_geometry": "molecular_geometry",
        },
        "output_artifacts": {
            "xtb_water_relaxed_complex_geometry": "molecular_geometry",
        },
        "scope": (
            "A content-addressed UMA-relaxed receptor/analyte geometry refined with "
            "GFN2-xTB and ALPB implicit water. Frozen-fragment interaction energies are "
            "reported in ALPB water and in gas at the same refined geometry, and the "
            "refined geometry is emitted for selected DFT validation."
        ),
        "exclusions": [
            "ALPB is an implicit-solvent model and omits explicit hydration shells, ions "
            "and surface immobilisation.",
            "The aqueous frozen-fragment interaction is a model energy difference, not a "
            "standard binding free energy or an experimentally calibrated affinity.",
            "No conformational entropy, protonation equilibrium or pose population is "
            "included.",
        ],
        "params": {
            "fmax_eV_per_A": ("eV/A", 0.08, 0.01, 0.5, 0.03, 0.2,
                               "GFN2-xTB ALPB-water BFGS force threshold"),
            "max_steps": ("-", 240, 5, 1500, 20, 800,
                          "maximum GFN2-xTB BFGS steps"),
        },
        "observable": ("aqueous_frozen_fragment_interaction_energy_eV", "eV"),
    },
    "pyscf_complex": {
        "title": "Counterpoise DFT validation of an xTB-refined PFAS/receptor complex",
        "domain": "quantum_chemistry",
        "interpreter": LANE_PYTHON,
        "worker": str(WORKERS / "pyscf_complex.py"),
        "library": "pyscf",
        "input_artifact_kinds": ["molecular_geometry"],
        "required_input_artifacts": {
            "xtb_water_relaxed_complex_geometry": "molecular_geometry",
        },
        "scope": (
            "Boys-Bernardi counterpoise interaction energy from density-fitted HF, PBE or "
            "PBE0 single points on an unchanged, content-addressed xTB/ALPB-water geometry. "
            "Selectable ladders range from a STO-3G/def2-SVP smoke check through "
            "diffuse def2-SVPD/def2-TZVPD refinement for anionic selected poses."
        ),
        "exclusions": [
            "The calculation is a gas-phase electronic single point on a solvent-refined "
            "geometry; it does not replace the ALPB solvent term.",
            "No dispersion correction, vibrational analysis, thermal correction or "
            "conformational entropy is included.",
            "Even def2-TZVPD is not a complete-basis correlated benchmark; every basis "
            "ladder is an error diagnostic rather than a confidence interval.",
        ],
        "params": {
            "functional_code": ("-", 1, 0, 2, 0, 2,
                                "0=Hartree-Fock, 1=PBE, 2=PBE0"),
            "basis_code": ("-", 1, 0, 3, 0, 2,
                           "0=STO-3G only, 1=STO-3G->def2-SVP smoke ladder, "
                           "2=def2-SVP->def2-SVPD diffuse-basis validation, "
                           "3=def2-SVPD->def2-TZVPD selected-candidate refinement"),
            "grid_level": ("-", 1, 0, 4, 0, 3,
                           "PySCF DFT numerical integration grid level"),
        },
        "observable": ("gas_phase_counterpoise_interaction_energy_eV", "eV"),
    },
    "binding_delta": {
        "title": "Electronic delta correction of an implicit-water receptor interaction",
        "domain": "binding_thermodynamics",
        "interpreter": LANE_PYTHON,
        "worker": str(WORKERS / "binding_delta.py"),
        "library": "physroute analytic bridge",
        "required_handoff_parameters": [
            "xtb_aqueous_interaction_eV",
            "xtb_gas_interaction_eV",
            "dft_gas_interaction_eV",
            "xtb_aqueous_pose_half_width_eV",
            "dft_basis_half_width_eV",
        ],
        "scope": (
            "The same-geometry electronic correction E_DFT,gas-E_xTB,gas is added to the "
            "GFN2-xTB/ALPB-water frozen-fragment interaction. Pose sensitivity, basis "
            "sensitivity and a declared model-form allowance are propagated by conservative "
            "linear addition."
        ),
        "exclusions": [
            "The output is not a standard binding free energy and must not be converted "
            "directly into an equilibrium constant.",
            "No conformational or association entropy, protonation equilibrium, explicit "
            "hydration, counterion or surface-immobilisation term is added.",
            "The model-discrepancy allowance is caller-declared rather than calibrated to "
            "PFAS/receptor measurements.",
            "Same-geometry and same-fragment provenance is enforced by the workflow handoff "
            "record, not by this scalar arithmetic worker.",
        ],
        "params": {
            "xtb_aqueous_interaction_eV": ("eV", -0.3, -20.0, 5.0, -5.0, 2.0,
                                           "GFN2-xTB/ALPB-water interaction"),
            "xtb_gas_interaction_eV": ("eV", -3.0, -20.0, 5.0, -10.0, 2.0,
                                       "same-geometry GFN2-xTB gas interaction"),
            "dft_gas_interaction_eV": ("eV", -3.0, -20.0, 5.0, -10.0, 2.0,
                                       "same-geometry counterpoise DFT gas interaction"),
            "xtb_aqueous_pose_half_width_eV": ("eV", 0.05, 0.0, 10.0, 0.0, 1.0,
                                                "xTB aqueous pose sensitivity half-width"),
            "dft_basis_half_width_eV": ("eV", 0.2, 0.0, 10.0, 0.0, 2.0,
                                        "DFT basis-refinement sensitivity half-width"),
            "declared_model_discrepancy_eV": ("eV", 0.5, 0.0, 10.0, 0.1, 2.0,
                                              "additional uncalibrated model-form half-width"),
        },
        "observable": ("delta_corrected_implicit_water_interaction_energy_eV", "eV"),
    },
    "competitive_binding": {
        "title": "Competitive PFOA/PFBA/acetate site occupancy from corrected free-energy inputs",
        "domain": "binding_thermodynamics",
        "interpreter": LANE_PYTHON,
        "worker": str(WORKERS / "competitive_binding.py"),
        "library": "physroute analytic bridge",
        "required_handoff_parameters": [
            "pfoa_interaction_eV",
            "pfba_interaction_eV",
            "acetate_interaction_eV",
            "pfoa_interaction_half_width_eV",
            "pfba_interaction_half_width_eV",
            "acetate_interaction_half_width_eV",
        ],
        "scope": (
            "A three-ligand competitive Langmuir site balance at caller-declared bulk "
            "concentrations. Delta-corrected implicit-water interaction energies become "
            "conditional standard free energies only after adding an explicit common "
            "non-electronic correction; conservative energy intervals are propagated by "
            "adverse-corner evaluation."
        ),
        "exclusions": [
            "The common association/immobilisation correction is declared, not fitted to "
            "PFAS binding measurements; conditional Kd values are model outputs.",
            "One independent site type, equilibrium binding and ideal activities only; no "
            "cooperativity, kinetic trapping, receptor heterogeneity or fouling.",
            "Only PFOA, PFBA and acetate compete. Real water contains many additional ions "
            "and organic interferents.",
            "The interval is a conservative model envelope, not a posterior or confidence "
            "interval.",
        ],
        "params": {
            "pfoa_interaction_eV": ("eV", -0.5, -20.0, 5.0, -5.0, 2.0, "PFOA corrected interaction"),
            "pfba_interaction_eV": ("eV", -0.4, -20.0, 5.0, -5.0, 2.0, "PFBA corrected interaction"),
            "acetate_interaction_eV": ("eV", -0.3, -20.0, 5.0, -5.0, 2.0, "acetate corrected interaction"),
            "pfoa_interaction_half_width_eV": ("eV", 0.5, 0.0, 10.0, 0.0, 2.0, "PFOA interaction half-width"),
            "pfba_interaction_half_width_eV": ("eV", 0.5, 0.0, 10.0, 0.0, 2.0, "PFBA interaction half-width"),
            "acetate_interaction_half_width_eV": ("eV", 0.5, 0.0, 10.0, 0.0, 2.0, "acetate interaction half-width"),
            "pfoa_concentration_M": ("mol/L", 1e-8, 1e-18, 10.0, 1e-12, 1e-3, "PFOA concentration"),
            "pfba_concentration_M": ("mol/L", 1e-7, 1e-18, 10.0, 1e-12, 1e-2, "PFBA concentration"),
            "acetate_concentration_M": ("mol/L", 1e-3, 1e-18, 10.0, 1e-9, 1.0, "acetate concentration"),
            "temperature_K": ("K", 298.15, 200.0, 500.0, 273.15, 373.15, "solution temperature"),
            "common_non_electronic_correction_eV": ("eV", 0.731796742068686, -5.0, 10.0, 0.6528527279777455, 0.8107407561596265, "common association, entropy and immobilisation correction, CALIBRATED against measured aqueous association constants in workers/_binding_calibration.py; the recommended range is the band five measured host/guest pairs support and a value outside it fails a physical gate"),
            "common_correction_half_width_eV": ("eV", 0.07894401409094048, 0.0, 10.0, 0.07894401409094048, 2.0, "uncertainty in the common correction; the default and the recommended floor are the MEASURED spread of the calibration set, and declaring less than that fails a physical gate"),
            "differential_correction_half_width_eV": ("eV", 0.15, 0.0, 10.0, 0.05, 1.0, "species-dependent correction uncertainty"),
        },
        "observable": ("pfoa_fractional_site_occupancy", "-"),
    },
    "chemfet_transduction": {
        "title": "Debye-screened bound-charge to effective ChemFET gate-shift model",
        "domain": "sensor_transduction",
        "interpreter": LANE_PYTHON,
        "worker": str(WORKERS / "chemfet_transduction.py"),
        "library": "physroute analytic bridge",
        "required_handoff_parameters": [
            "pfoa_fractional_site_occupancy",
            "occupancy_half_width",
            "debye_length_nm",
        ],
        "scope": (
            "The equilibrium PFOA-bound site density is converted to charge per area, "
            "screened by exp(-distance/Debye length), and divided by a declared interfacial "
            "capacitance to obtain an effective gate-voltage shift for a downstream FET "
            "transport simulation."
        ),
        "exclusions": [
            "Linear-capacitor and primitive Debye screening model only; no nonlinear "
            "Poisson-Boltzmann, Stern layer or ion-specific adsorption.",
            "No interface traps, charge regulation, receptor orientation distribution, "
            "fouling or kinetic response time.",
            "The effective bound charge and capacitance are caller-declared and require "
            "experimental calibration for a fabricated surface.",
        ],
        "params": {
            "pfoa_fractional_site_occupancy": ("-", 0.5, 0.0, 1.0, 0.0, 1.0, "competitive target occupancy"),
            "occupancy_half_width": ("-", 0.25, 0.0, 1.0, 0.0, 0.75, "target occupancy half-width; used only when the asymmetric endpoints below are not supplied"),
            "occupancy_interval_low": ("-", 0.0, 0.0, 1.0, 0.0, 1.0, "lower corner of the upstream occupancy interval; supply this and occupancy_interval_high together so the ASYMMETRY of a corner interval on a bounded exponential survives the handoff. Leave both at 0 to fall back to the symmetric reconstruction, which is recorded as a fallback"),
            "occupancy_interval_high": ("-", 0.0, 0.0, 1.0, 0.0, 1.0, "upper corner of the upstream occupancy interval"),
            "debye_length_nm": ("nm", 9.6, 0.01, 1e6, 0.1, 1000.0, "electrolyte Debye length"),
            "receptor_density_per_nm2": ("1/nm^2", 0.05, 1e-6, 10.0, 1e-3, 1.0, "functional receptor density"),
            "effective_bound_charge_e": ("-", -1.0, -10.0, 10.0, -2.0, 2.0,
                                           "effective charge per occupied PFOA site, expressed as a signed multiple of the elementary charge"),
            "charge_centroid_distance_nm": ("nm", 1.0, 0.0, 100.0, 0.1, 10.0, "charge distance from sensing surface"),
            "interfacial_capacitance_F_per_m2": ("F/m^2", 0.2, 1e-6, 100.0, 0.01, 2.0, "effective interface capacitance"),
            "declared_transduction_relative_half_width": ("-", 0.5, 0.0, 10.0, 0.1, 2.0, "additional relative model discrepancy"),
        },
        "observable": ("effective_gate_voltage_shift_V", "V"),
    },
    "devsim_fet": {
        "title": "Real 2-D DEVSIM FET transfer response to an effective ChemFET gate shift",
        "domain": "semiconductor_device",
        "interpreter": LANE_PYTHON,
        "worker": str(WORKERS / "devsim_fet.py"),
        "library": "devsim",
        "required_handoff_parameters": [
            "effective_gate_voltage_shift_V",
            "effective_gate_shift_half_width_V",
        ],
        "scope": (
            "A real 2-D four-terminal DEVSIM nMOS transfer calculation is run for the "
            "baseline gate sweep and for the low, nominal and high upstream effective gate "
            "shifts. The operating point maximises absolute relative drain-current response "
            "subject to solver, carrier, continuity, KCL and current-floor gates."
        ),
        "exclusions": [
            "Synthetic/reference-equation nMOS fixture, not a calibrated fabricated ChemFET.",
            "Drain current is A/cm for the 2-D implicit depth, not a full-device current.",
            "No binding chemistry is inferred here; the effective gate shift and its "
            "interval must arrive through typed handoffs.",
            "The operating-point recommendation is a simulated sensitivity optimum, not a "
            "fabrication, noise, reliability or bias-safety recommendation.",
        ],
        "params": {
            "effective_gate_voltage_shift_V": ("V", 0.05, -1.0, 1.0, -0.3, 0.3, "nominal effective gate shift"),
            "effective_gate_shift_half_width_V": ("V", 0.02, 0.0, 1.0, 0.0, 0.2, "effective gate-shift half-width"),
            "drain_voltage_V": ("V", 0.05, 0.0, 0.2, 0.01, 0.1, "drain bias"),
            "gate_sweep_min_V": ("V", -0.8, -1.0, 1.0, -1.0, 0.5, "baseline gate-sweep minimum"),
            "gate_sweep_max_V": ("V", 0.8, -1.0, 1.0, -0.5, 1.0, "baseline gate-sweep maximum"),
            "gate_point_count": ("-", 5, 3, 11, 3, 9, "number of transfer-curve gate points"),
            "current_floor_A_per_cm": ("A/cm", 1e-6, 1e-12, 1e3, 1e-9, 1.0, "minimum baseline current for a relative signal"),
        },
        "observable": ("recommended_relative_drain_current_signal", "-"),
    },
    # ------------------------------------------------ heterogeneous catalysis / surface adsorption (OC20 task head)
    "uma_surface": {
        "title": "UMA/OC20 adsorption energy of a molecule on an fcc metal slab, against measured heats of adsorption",
        "domain": "surface_catalysis",
        "interpreter": UMA_PYTHON,
        "worker": str(WORKERS / "uma_surface.py"),
        "library": "fairchem",
        "scope": (
            "E_ads = E(slab+adsorbate) - E(slab) - E(gas reference), every term a UMA-S-1p1 "
            "total energy from the oc20 task head, on an fcc(111) or fcc(100) slab built at "
            "the potential's own equilibrium lattice constant, with the bottom layers frozen "
            "at bulk positions and the top layers plus the adsorbate relaxed to 0.05 eV/A as "
            "OC20 does. The published number uses the ELEMENTAL GAS-MOLECULE reference "
            "(*CO<-CO, *H<-1/2 H2, *O<-1/2 O2, *OH<-1/2 O2 + 1/2 H2, *N<-1/2 N2, "
            "*H2O<-H2O), which is the convention the quoted experimental heats of adsorption "
            "use; the OC20 / computational-hydrogen-electrode water-referenced value "
            "(*O<-H2O-H2, *OH<-H2O-1/2 H2) is published beside it. Negative means bound. "
            "Refined over slab thickness and widened to cover a coverage probe."
        ),
        "exclusions": [
            "Electronic energy difference only: no zero-point, thermal or entropic term on "
            "either side, so this is not an enthalpy or a free energy of adsorption and it "
            "is not directly a TPD desorption energy.",
            "The reference DFT behind OC20 is RPBE, so the model reproduces RPBE's answer "
            "and RPBE's errors, not nature's: CO is under-bound on Pt(111) by about 0.3 eV "
            "and over-bound on Ni(111) by about 0.5 eV, and there is no dispersion term "
            "anywhere in the model, so physisorbed species (H2O on Pt(111) here comes out "
            "at -0.05 eV against a measured -0.3 to -0.5 eV) are lost entirely.",
            "Every GGA functional puts CO in a hollow site on Pt(111) and Cu(111) where "
            "experiment sees it atop -- the CO/Pt(111) puzzle -- and this model inherits "
            "that. Site-resolved conclusions from this engine are not supported; the "
            "ordering is computed and reported and the disagreement is raised as a warning.",
            "1/2 E(O2) is NOT taken from the model by default. OC20's reference set is "
            "{N2, H2, H2O, CO} and contains no O2; asked for one anyway this checkpoint "
            "misses the heat of formation of water by 0.236 eV, which would land entirely "
            "on every oxygen adsorption energy. The default reconstructs 1/2 E(O2) from "
            "E(H2O) - E(H2) and the measured heat of formation. oxygen_reference_code = 1 "
            "restores the model's own O2 and is the built-in negative control: the gate "
            "that measures the water formation energy fails on it.",
            "Site stability is tested only by whether a deliberately off-centre start "
            "relaxes back. A symmetric saddle point can still be held by symmetry and will "
            "be reported as a bound site; no vibrational analysis is performed, so nothing "
            "here proves a configuration has no imaginary mode.",
            "fcc metals only, and only those nine. ase cannot guess an fcc lattice constant "
            "for bcc Fe or W or hcp Ru, Co and Ti, and inventing one would fabricate a "
            "phase; Fe and Co additionally have a magnetic ground state that OC20's spin "
            "settings treat differently. Alloys, oxides, steps, defects, adsorbate-adsorbate "
            "co-adsorption and solvent are all outside this engine.",
            "Vacuum is not an uncertainty here and is not offered as one. At fixed geometry "
            "this potential returns the same adsorption energy to 2e-6 eV for any gap from "
            "6 to 26 Angstrom, because beyond its message-passing cutoff a wider box is not "
            "a different calculation. The minimum gap is therefore enforced geometrically, "
            "as a slab-model requirement the potential itself is blind to.",
        ],
        "params": {
            # Hard domain 13..79 deliberately admits Fe (26), Ru (44) and Co (27) so that
            # the worker refuses them BY NAME with the reason, rather than the lane bouncing
            # them off a bound that explains nothing.
            "metal_atomic_number": ("-", 78, 13, 79, 13, 79,
                                    "fcc metal by atomic number: 13=Al, 28=Ni, 29=Cu, "
                                    "45=Rh, 46=Pd, 47=Ag, 77=Ir, 78=Pt, 79=Au; any other "
                                    "value inside this range is refused as out of scope "
                                    "with the reason"),
            "facet_code": ("-", 0, 0, 1, 0, 1, "0=(111) close-packed, 1=(100)"),
            "adsorbate_code": ("-", 0, 0, 5, 0, 5,
                               "0=CO, 1=H, 2=O, 3=OH, 4=N, 5=H2O"),
            "site_code": ("-", 0, 0, 3, 0, 3,
                          "on (111): 0=atop, 1=bridge, 2=fcc hollow, 3=hcp hollow; on "
                          "(100): 0=atop, 1=bridge, 2=four-fold hollow, and 3 does not "
                          "exist on that surface and is refused"),
            "supercell_size": ("-", 2, 1, 4, 2, 3,
                               "lateral n x n surface cell; the coverage is 1/n^2 "
                               "monolayer, so 2 is 0.25 ML and 1 is a full monolayer. The "
                               "tabulated experimental values are low-coverage "
                               "determinations and the comparison is withdrawn above "
                               "0.25 ML"),
            "n_layers": ("-", 4, 2, 8, 3, 6, "metal layers in the slab"),
            "free_layers": ("-", 2, 1, 8, 1, 3,
                            "top layers allowed to relax; the rest are frozen at bulk "
                            "positions as OC20 does. At least one layer must stay frozen "
                            "or the slab has no bulk anchor"),
            "vacuum_angstrom": ("A", 10.0, 3.0, 30.0, 7.0, 15.0,
                                "vacuum added above and below the slab; the gap between "
                                "periodic images is twice this and must reach 10 A"),
            "oxygen_reference_code": ("-", 0, 0, 1, 0, 1,
                                      "how 1/2 E(O2) is obtained, which matters only for "
                                      "O and OH: 0 = reconstructed from E(H2O) - E(H2) and "
                                      "the experimental heat of formation of water, "
                                      "1 = the model's own O2 molecule, which is outside "
                                      "OC20's reference set and shifts every oxygen result "
                                      "by 0.236 eV. This is the built-in negative control"),
        },
        "observable": ("adsorption_energy_eV", "eV"),
    },
    # ------------------------------------------- explicit-solvent alchemical free energy (first sampling-based uncertainty in the registry)
    "openmm_solvation": {
        "title": "Hydration free energy by alchemical decoupling in explicit water, with a BAR sampling error bar",
        "domain": "molecular_solvation",
        "interpreter": UMA_PYTHON,
        "worker": str(WORKERS / "openmm_solvation.py"),
        "library": "openmm",
        "scope": (
            "The reversible work of decoupling one anion from explicit TIP3P water, in a "
            "charging leg and a softcore Lennard-Jones leg, evaluated by Bennett "
            "acceptance ratio between adjacent lambda windows. This is the desolvation "
            "term four application studies rest on and none of them computes: an ion in "
            "water wears a hydration shell that must come off before it can bind, and "
            "that cost differs by tens of kJ/mol between the guests those studies must "
            "tell apart. It is also the first engine here whose uncertainty is a sampling "
            "uncertainty rather than a discretisation interval or a declared width."
        ),
        "exclusions": [
            "The ABSOLUTE hydration free energy of a single ion is not an observable. It "
            "carries the proton-hydration convention and the water surface potential, and "
            "published values for one ion span tens of kJ/mol depending on the "
            "convention. FOR AN ION the benchmark gate is therefore on a DIFFERENCE "
            "between two like-charged ions, where both terms cancel exactly, and the "
            "absolute number is published as a diagnostic and is not gated. For a NEUTRAL "
            "solute neither term exists, the absolute value is an observable, and the "
            "engine gates on it directly against the FreeSolv measurement carried in the "
            "library entry.",
            "The published interval is the BAR sampling error alone. It does NOT contain "
            "force-field error, which for a charged organic solute under GAFF2 with "
            "AM1-BCC charges is several kJ/mol and is the larger term. Perfluoroalkyl "
            "parameters are known-poor and are being actively re-fitted in the "
            "literature; a PFOA number carries that error whatever its error bar says.",
            "Apple's OpenCL exposes no FP64, so mixed and double precision are both "
            "refused by this hardware and only single is available. OpenMM issue 5230 "
            "reports a case where that costs 10 kJ/mol on an alchemical decomposition, "
            "so every run measures its own arithmetic penalty against the "
            "double-precision Reference platform and gates on it rather than assuming it "
            "away.",
            "Resolution ceiling: converged alchemical free energies reach about 2 kJ/mol "
            "of statistical precision and experimental reproducibility is about "
            "3.5 kJ/mol. The 1.8 kJ/mol PFOS-versus-PFOA selectivity a sensor study "
            "would like is below both, and no method resolves it. Contrasts of tens of "
            "kJ/mol, such as PFOA against chloride, are what this engine is for.",
            "Hydration of a single solute only. There is no host, no binding, no "
            "competition and no ionic strength beyond the neutralising counter-ion; a "
            "binding free energy needs the host present and is a different calculation.",
            "The declared molecular library only. This is not an arbitrary molecule "
            "solvator: the solute must be an entry the shared library can construct, "
            "which is checked in advance and recorded in "
            "workers/_complex_library_build_manifest.json.",
            "The benchmark gate is absolute for a NEUTRAL solute with a measured FreeSolv "
            "value and a like-charged difference for an ion. For an ion with no measured "
            "partner on file it abstains, and the absolute number it prints is not a "
            "single-ion hydration free energy.",
        ],
        "params": {
            "analyte_code": ("-", 2, 0, ANALYTE_CODE_MAX, 0, ANALYTE_CODE_MAX,
                             "0=PFOA, 1=PFBA, 2=acetate, 3=PFOS, 4=chloride, 5=nitrate, "
                             "6=bicarbonate, 7=sulfate, and anything on the shared shelf. "
                             "GAFF2/AM1-BCC parameterisation is automatic per molecule, "
                             "so a new entry costs one SMILES line and no force-field "
                             "work. Pick one of the 636 FreeSolv entries "
                             "(shelf source `freesolv`) and the benchmark gate compares "
                             "the ABSOLUTE hydration free energy against experiment, "
                             "which is convention-free for a neutral solute; for an ion "
                             "only the like-charged difference below can be gated"),
            "reference_analyte_code": ("-", 4, 0, ANALYTE_CODE_MAX, 0, ANALYTE_CODE_MAX,
                                       "the ion the convention-free difference is taken "
                                       "against; 4=chloride is the best-established"),
            "reference_solvation_kJ_per_mol": ("kJ/mol", 0.0, -2000.0, 2000.0,
                                               -600.0, 0.0,
                                               "this engine's own result for the "
                                               "reference ion, fed back so the benchmark "
                                               "gate can compare a difference; 0 means "
                                               "not supplied and the gate abstains"),
            "production_ps_per_window": ("ps", 24.0, 2.0, 2000.0, 20.0, 500.0,
                                         "sampling per lambda window after equilibration"),
            "equilibration_ps_per_window": ("ps", 4.0, 1.0, 500.0, 2.0, 100.0,
                                            "discarded before sampling at each window"),
            "temperature_K": ("K", 298.15, 250.0, 400.0, 273.0, 320.0, "thermostat"),
            "solvent_padding_angstrom": ("angstrom", 12.0, 8.0, 20.0, 10.0, 16.0,
                                         "TIP3P box padding around the solute"),
            "window_density_code": ("-", 1, 1, 4, 1, 2,
                                    "lambda schedule refinement: 1 is the declared "
                                    "schedule, n subdivides every interval n-fold"),
        },
        "observable": ("hydration_free_energy_kJ_per_mol", "kJ/mol"),
    },
    # ------------------------------------------------- adsorbate vibrational entropy and zero-point energy (same UMA checkpoint)
    "uma_vibrations": {
        "title": "UMA/OC20 adsorbate vibrational entropy and zero-point energy from a partial Hessian",
        "domain": "surface_catalysis",
        "interpreter": UMA_PYTHON,
        "worker": str(WORKERS / "uma_vibrations.py"),
        "library": "fairchem",
        "scope": (
            "The harmonic vibrational entropy and zero-point energy of an adsorbate on an "
            "fcc metal slab, from a finite-difference partial Hessian over the adsorbate "
            "degrees of freedom on the same UMA-S-1p1 oc20 potential. A positive "
            "`lattice_constant_angstrom` reconstructs the same facet, cell, layer, and "
            "cubic-fcc lattice construction used by an `uma_surface` record; the default "
            "keeps the standalone ASE reference lattice. This is what turns that engine's electronic "
            "adsorption energy into an enthalpy and a free energy: a microkinetic model "
            "without these terms must assume an adsorbed molecule has no vibrational "
            "entropy at all, and that assumption is worth 0.155 to 0.633 eV at 500 K and "
            "is not uniform across metals."
        ),
        "exclusions": [
            "Harmonic and partial: only the adsorbate is displaced and the slab is held "
            "at its relaxed positions. The metal contribution does NOT cancel between the "
            "clean slab and the adslab -- measured, freeing the top metal layer moves "
            "CO/Pt(111) by +4.5 J/mol/K and CO/Al(111) by +10.8, and those are lower "
            "bounds since only one layer was freed. The frustrated translations at "
            "24-51 cm^-1 lie inside the acoustic band of all nine metals, and on the "
            "lighter ones the frustrated rotation and metal-carbon stretch do too, so the "
            "error is largest where adsorbate and metal masses are comparable: CO, N, O "
            "and OH on aluminium.",
            "About two thirds of the entropy comes from the two frustrated translations, "
            "which land at 26-48 cm^-1 on these systems -- barely quantised at reaction "
            "temperature, and physically hindered translations across the surface "
            "corrugation rather than oscillators. The envelope refuses a run whose "
            "softest mode falls below h*nu/kT = 0.05 and publishes the two-dimensional "
            "free-translator ceiling instead of a harmonic number that cannot converge.",
            "The vibrational term only. There is no configurational entropy, no coverage "
            "dependence beyond the cell that was built, and no anharmonic or "
            "hindered-rotor correction; this is not a free energy of adsorption.",
            "The published interval is the finite-difference ladder alone, about 0.2 per "
            "cent. It does NOT contain the terms that actually move this quantity: site "
            "choice is worth up to 28 J/mol/K, the frozen metal 4.5 to 10.8, and coverage "
            "about 1.9. Read the interval as numerical precision, never as accuracy.",
            "The frequencies reproduce RPBE, which red-shifts the CO internal stretch by "
            "50-100 cm^-1 against infrared spectroscopy. The reference gate's window "
            "covers that known bias, so it tests whether the potential behaves like the "
            "RPBE it was fitted to, not whether RPBE is right.",
            "Same nine fcc metals, six adsorbates and two facets as `uma_surface`, for "
            "the same reason: ase will not guess an fcc lattice constant for a metal "
            "whose reference state is not fcc.",
        ],
        "params": {
            "metal_atomic_number": ("-", 78, 13, 79, 13, 79,
                                    "13=Al, 28=Ni, 29=Cu, 45=Rh, 46=Pd, 47=Ag, 77=Ir, "
                                    "78=Pt, 79=Au"),
            "facet_code": ("-", 0, 0, 1, 0, 1, "0=(111), 1=(100)"),
            "adsorbate_code": ("-", 0, 0, 5, 0, 5, "0=CO, 1=H, 2=O, 3=OH, 4=N, 5=H2O"),
            "site_code": ("-", 0, 0, 3, 0, 3,
                          "(111): 0=ontop, 1=bridge, 2=fcc, 3=hcp; (100): 0=ontop, "
                          "1=bridge, 2=hollow"),
            "supercell_size": ("-", 2, 2, 4, 2, 3,
                               "lateral cell in surface unit cells; 2 is 1/4 monolayer"),
            "n_layers": ("-", 4, 2, 8, 3, 6, "metal layers in the slab"),
            "free_layers": ("-", 2, 1, 7, 1, 3,
                            "top layers allowed to relax; the rest are frozen at bulk"),
            "vacuum_angstrom": ("angstrom", 10.0, 5.0, 30.0, 8.0, 15.0,
                                "vacuum on each side of the slab"),
            "lattice_constant_angstrom": ("angstrom", 0.0, 0.0, 6.0, 0.0, 5.0,
                                           "0 = ASE fcc reference lattice used by the "
                                           "standalone vibration calculation; a positive "
                                           "value explicitly builds the Hessian slab at that "
                                           "cubic fcc lattice constant, for a same-lattice "
                                           "handoff from uma_surface"),
            "temperature_K": ("K", 500.0, 50.0, 1500.0, 200.0, 900.0,
                              "temperature the entropy is evaluated at"),
        },
        "observable": ("adsorbate_vibrational_entropy_J_per_mol_K", "J/mol/K"),
    },
    # ------------------------------------------------------------------- 2-D sheet adsorption
    "uma_sheet_adsorption": {
        "title": "Adsorption energy of a molecule on a two-dimensional sheet (UMA/OMC)",
        "domain": "surface_catalysis",
        "interpreter": UMA_PYTHON,
        "worker": str(WORKERS / "uma_sheet_adsorption.py"),
        "library": "fairchem",
        "input_artifact_kinds": ["crystal_structure"],
        "scope": (
            "The adsorption energy of a molecule from the shared molecular library onto a "
            "periodic two-dimensional sheet, on the UMA-S-1p1 `omc` head, sheet frozen and "
            "guest relaxed, with the in-plane lattice constant taken from an `omat` scan. "
            "This is the non-specific binding that a 2-D FET sensor competes against: "
            "`competitive_binding` competes analytes for the receptor site, and nothing "
            "else here knows that the target, the interferents and the natural organic "
            "matter all physisorb on the bare channel as well."
        ),
        "exclusions": [
            "The head matters more than the parameters and it is not the obvious one. "
            "Measured on this machine against benzene's -0.50 eV on graphite: `omat` "
            "returns +0.162 eV at 5.44 A, i.e. REPULSIVE, because it carries no dispersion; "
            "`odac` returns -2.166 eV, over-binding fourfold; `omc` returns -0.220 eV at "
            "3.44 A and is what this engine uses. `head_code` can select the other two, and "
            "the benchmark gate fails on both -- that is what it is for.",
            "The `omc` head under-binds carbon physisorption by a measured factor of "
            "0.76 +- 0.05, from water, benzene, phenol and naphthalene on graphene. The "
            "ordering is 4 of 4 correct across a sevenfold range, which is what a screen "
            "needs; the calibrated absolute is published as a secondary and is withheld "
            "entirely for any sheet family the ratio was not measured on.",
            "Sheet frozen at its relaxed in-plane lattice constant. No sheet buckling, no "
            "substrate, no solvent, and no coverage dependence beyond the supercell that "
            "was built. This is a single molecule on a clean sheet in vacuum.",
            "Physisorption only. The height gate refuses anything below 2.6 A, which is "
            "where chemisorption starts, because the calibration does not cover it.",
            "One guest orientation, relaxed from a flat start. A guest with a strongly "
            "orientation-dependent binding needs several runs and the engine does not "
            "enumerate them.",
        ],
        "params": {
            "sheet_code": ("-", 0, 0, SHEET_CODE_MAX, 0, SHEET_CODE_MAX,
                           "a sheet from workers/_sheet_library.py: 0=graphene and "
                           "1=h-BN are the built-ins the calibration and its control were "
                           "measured on, 2-26 are the hand-annotated entries -- the "
                           "generated rGO cells, the TMDs, the MXene terminations -- and "
                           "27 upwards is the imported shelf, the whole of 2DMatPedia and "
                           "MC2D. Nine thousand codes is not a list to read: find one with "
                           "`_sheet_library.find('MoS2')`, which matches a formula in any "
                           "spelling or a database identifier. Still IGNORED when a "
                           "crystal_structure artifact with periodic=[true,true,false] is "
                           "supplied, which remains the general intake"),
            "guest_code": ("-", 9, 0, ANALYTE_CODE_MAX, 0, ANALYTE_CODE_MAX,
                           "an analyte from the shared molecular library; the same codes "
                           "`uma_complex` and `openmm_solvation` use. The default is 9, "
                           "benzene -- the guest the physisorption calibration is measured "
                           "on, so a default run reproduces the benchmark. It is not 0: "
                           "PFOA is a long perfluorinated chain that does not fit the "
                           "default 5x5 cell, and an engine whose declared default is "
                           "refused by its own envelope is one nobody can run blind"),
            "supercell_size": ("-", 5, 1, 8, 4, 6,
                               "lateral supercell. The floor is 1, not 3, because a "
                               "supplied structure is often ALREADY a supercell -- a 6x6 "
                               "graphene cell carrying nine epoxides, a 4x4 MoS2 cell with "
                               "a sulfur vacancy -- and tiling that again would be a "
                               "300-atom run of the same physics. Nothing is lost by "
                               "lowering it: the check that actually protects the answer is "
                               "the engine's guest-image gate, which measures the guest's "
                               "real in-plane extent against the real cell and refuses "
                               "before the potential loads"),
            "head_code": ("-", 0, 0, 2, 0, 0,
                          "0=omc (the calibrated one), 1=omat, 2=odac. The last two are "
                          "negative controls: both fail the physisorption benchmark, one "
                          "by being repulsive and one by over-binding fourfold"),
        },
        "observable": ("sheet_adsorption_energy_eV", "eV"),
    },
    # --------------------------------------------------------------- 2-D channel gate capacitance
    "sheet_gate_capacitance": {
        "title": "Series interfacial capacitance of a two-dimensional FET channel in electrolyte",
        "domain": "sensor_transduction",
        "interpreter": SYSTEM_PYTHON,
        "worker": str(WORKERS / "sheet_gate_capacitance.py"),
        "library": "analytic",
        "scope": (
            "The small-signal gate capacitance of a two-dimensional channel in an aqueous "
            "electrolyte, as the series combination of the electrochemical double layer "
            "(Gouy-Chapman diffuse layer with a declared Stern layer) and the sheet's own "
            "quantum capacitance from its band structure. This is the quantity "
            "`chemfet_transduction` divides bound charge by, and which it currently takes "
            "as a declared scalar of 0.2 F/m^2 -- a value that is right for a metal gate "
            "and six to seventeen times too large for graphene biased near its Dirac point."
        ),
        "exclusions": [
            "Equilibrium small-signal capacitance only. No faradaic or pseudo-capacitance, "
            "no surface-state or trap capacitance, no frequency dependence, and therefore "
            "nothing about the impedance spectrum -- `pyimpspec_eis` is the engine for "
            "that.",
            "The Stern-layer capacitance is DECLARED at 25 uF/cm^2, not computed. It is a "
            "molecular-scale property that no continuum model predicts, and published "
            "aqueous values run 20 to 40. On a two-dimensional channel this matters less "
            "than it looks, because the quantum term is the limiting one.",
            "Band parameters -- Fermi velocity, effective mass, valley degeneracy -- are "
            "literature constants read from a table, not computed. The engine publishes the "
            "quantum capacitance separately so a caller can see how much of the answer is "
            "theirs.",
            "A symmetric 1:1 electrolyte. The Gouy-Chapman form used here is the binary "
            "symmetric one, and a 2:1 or mixed electrolyte needs the full Poisson-Boltzmann "
            "solution.",
            "The Fermi level is an input, not the result of a self-consistent solution with "
            "the electrolyte. A real device finds its own operating point; this returns the "
            "capacitance at the one you name.",
        ],
        "params": {
            "channel_code": ("-", 0, 0, SHEET_CHANNEL_CODE_MAX, 0, SHEET_CHANNEL_CODE_MAX,
                             "a channel from workers/_sheet_library.py. 0=graphene, "
                             "1=reduced graphene oxide, 2=MoS2, 3=WS2 and 4=metallic gate "
                             "(the control that recovers the declared 0.2 F/m^2 scalar as a "
                             "limit) are the built-ins; 5-13 are the rest of the TMDs, "
                             "phosphorene, SnS2, In2Se3, graphitic ZnO, a Ti3C2Tx MXene and "
                             "graphdiyne, each with a cited band parameter; 14 upwards is "
                             "every C2DB row that carries one -- a DOS effective mass at a "
                             "band edge, or a zero gap, which is a metallic channel. Those "
                             "carry no valley degeneracy, because no source publishes one, "
                             "so the engine declares g_v = 1, raises a warning gate saying "
                             "so, and reports the g_v = 6 end of the range beside it. "
                             "workers/_sheet_library_channels.tsv is the readable table"),
            "fermi_level_eV": ("eV", 0.1, 0.0, 2.0, 0.02, 0.5,
                               "Fermi level measured from the Dirac point or band edge. "
                               "Zero is the ideal Dirac point, where a linear band has no "
                               "density of states at all; real disordered sheets sit tens "
                               "of meV away because of electron-hole puddles"),
            "ionic_strength_mol_per_L": ("mol/L", 0.01, 1e-06, 5.0, 0.0001, 1.0,
                                         "ionic strength of the electrolyte; 0.01 is the "
                                         "10 mM NaCl both sensor studies use"),
            "surface_potential_V": ("V", 0.0, -0.5, 0.5, -0.2, 0.2,
                                    "potential across the diffuse layer. Zero gives the "
                                    "linearised Gouy-Chapman limit; the cosh factor grows "
                                    "the diffuse capacitance away from it"),
            "temperature_K": ("K", 298.15, 273.0, 373.0, 288.0, 313.0,
                              "electrolyte temperature"),
        },
        "observable": ("series_interfacial_capacitance_F_per_m2", "F/m^2"),
    },
    # ------------------------------------------------------------------- solid-state ion migration
    "uma_solid_migration": {
        "title": "UMA/OMat cation vacancy migration barrier in an ionic crystal by CI-NEB",
        "domain": "solid_state_transport",
        "interpreter": UMA_PYTHON,
        "worker": str(WORKERS / "uma_solid_migration.py"),
        "library": "fairchem",
        "scope": (
            "The migration barrier for a cation vacancy hop in an ionic crystal, from a "
            "climbing-image nudged elastic band on the UMA-S-1p1 `omat` head -- the "
            "inorganic-materials task, which every run of `uma_surface` and "
            "`uma_vibrations` loads and neither calls. The lattice constant and bulk "
            "modulus come from a Birch-Murnaghan fit on the same potential, and the "
            "lattice constant against its measured value is the only external check here "
            "that does not rest on somebody else's calculation. This is the first "
            "quantity in the lane that says anything about transport inside a solid: "
            "before it, a study choosing between two solid interphases had nothing to "
            "choose on but a radius ratio."
        ),
        "exclusions": [
            "The BARRIER is the observable. Conductivity, areal resistance and any "
            "thickness read off them are secondaries carrying an assumed vacancy "
            "fraction, which is not a property of the material at all -- in an artificial "
            "interphase it is set by deposition, and across a defensible 1e-6 to 1e-2 "
            "window it moves the conductivity by four decades. That is wider than the "
            "supercell ladder (about 0.7 decades) and wider than the potential's own "
            "accuracy (about 2.2). Rank chemistries on the barrier, where a difference of "
            "0.3 eV is five decades of conductivity and survives a common vacancy "
            "fraction; do not read an absolute thickness cap off the secondaries.",
            "A measured activation energy in the intrinsic regime is E_mig + 1/2 E_form, "
            "and for LiF that Schottky term is about 1.2 eV -- an apparent 1.9 eV that no "
            "room-temperature experiment sees. Every real interphase is extrinsic, so "
            "E_a = E_mig is the right comparison at 298 K. The formation energy is not "
            "computed here and the intrinsic regime is out of scope.",
            "The attempt frequency is declared at 1e13 s^-1, not computed. Vineyard needs "
            "full Hessians of the initial and saddle configurations; that is a large cost "
            "for a factor worth about one decade against the vacancy fraction's four.",
            "ase prototypes only -- LiF rocksalt and Li2O fluorite. Li3N, the obvious "
            "third candidate, is deliberately absent: it has no ase prototype, and its "
            "intraplanar and interplanar barriers differ by an order of magnitude, so "
            "'the barrier' is not well posed for it without a hop enumeration this engine "
            "does not do. A hand-built cell is refused before the potential loads.",
            "One nearest-neighbour vacancy hop on a perfect bulk lattice. No grain "
            "boundaries, no space charge, no amorphous phase, no interface with the metal "
            "-- and a real artificial interphase is all four. Absolute resistances will "
            "therefore be far too high for a polycrystalline film; the comparison between "
            "chemistries is what transfers.",
            "No electronic structure, so no electrochemical stability window and no "
            "electronic leakage current. A coating that conducts lithium beautifully and "
            "also conducts electrons is a short circuit, and nothing here would notice.",
            "Endpoint degeneracy and the agreement between 5 and 7 images are symmetry "
            "identities for a nearest-neighbour hop in rocksalt, not evidence of "
            "convergence. They catch a slipped band, not a wrong-hop band, and they will "
            "not hold for a hop without that mirror plane.",
        ],
        "input_artifact_kinds": ["crystal_structure"],
        "params": {
            "material_code": ("-", 0, 0, 1, 0, 1,
                              "0=LiF (rocksalt), 1=Li2O (fluorite). IGNORED when a "
                              "crystal_structure artifact is supplied, which is the "
                              "general intake path: any structure from OPTIMADE, Materials "
                              "Project or a local CIF runs without a code change, provided "
                              "its content names a migrating_species"),
            "supercell_size": ("-", 2, 2, 3, 2, 3,
                               "cubic conventional cells per side; 2 is 63 atoms for LiF "
                               "with one vacancy, 3 is 215. This is the refinement ladder"),
            "neb_image_count": ("-", 5, 5, 9, 5, 7,
                                "images in the band including both endpoints; must be odd "
                                "so one image sits on the mirror plane carrying the saddle. "
                                "The floor is 5, not 3: a three-image band has a single "
                                "intermediate image, which cannot resolve a path shape at "
                                "all, and ase's own residual reduces over an empty array "
                                "and raises. Refused before dispatch rather than after a "
                                "305 s crash"),
            "vacancy_fraction": ("-", 1.0e-4, 1.0e-8, 1.0e-1, 1.0e-6, 1.0e-2,
                                 "assumed cation vacancy fraction; a processing input, "
                                 "not a computed property. It scales the conductivity "
                                 "linearly and nothing else"),
            "temperature_K": ("K", 298.15, 100.0, 1000.0, 250.0, 500.0,
                              "temperature the conductivity is evaluated at"),
            "attempt_frequency_THz": ("THz", 10.0, 1.0, 100.0, 3.0, 30.0,
                                      "declared attempt frequency; 10 THz = 1e13 s^-1"),
            "coating_thickness_nm": ("nm", 1.0, 0.1, 1000.0, 0.5, 100.0,
                                     "interphase thickness the areal resistance is "
                                     "reported at"),
        },
        "observable": ("vacancy_migration_barrier_eV", "eV"),
    },
    # --------------------------------------------------------- ester thermal-elimination barrier
    "ester_elimination_barrier": {
        "title": "Ei elimination activation energy of a cleavable tert-alkyl ester (UMA/omol)",
        "domain": "molecular_reactivity",
        "interpreter": UMA_PYTHON,
        "worker": str(WORKERS / "ester_elimination_barrier.py"),
        "library": "fairchem",
        "scope": (
            "The Arrhenius activation energy of the concerted six-centre Ei (retro-ene) "
            "elimination that releases isobutylene and the free acid from a tert-alkyl "
            "ester, in the neutral gas phase. A real saddle search -- CI-NEB then an ASE "
            "dimer minimum-mode translation -- on the UMA-S-1p1 `omol` head, with the "
            "electronic barrier converted to an E_a by that method's own finite-difference "
            "Hessian, and the whole recipe repeated on GFN2-xTB as an independent check "
            "whose spread against the primary is the published interval. This is the "
            "thermal degradation route of a cleavable ester linkage above about 210 C, "
            "and the quantity that orders where in a conjugated backbone such a linkage "
            "can be put."
        ),
        "exclusions": [
            "THE ORDERING IS THE PRODUCT. A method offset common to every placement "
            "cancels out of the ordering and does not cancel out of the absolute, which "
            "is why this engine is built to rank placements rather than to predict one "
            "number. Measured on the anchor, the three tiers of the step-0a probe land at "
            "1.790 (UMA `omol`), 1.820 (GFN2-xTB) and 1.706 eV (B3LYP/6-31G(d)) against a "
            "measured 1.699-1.807 eV: two inside the band with no tolerance at all, and "
            "still 0.112 eV apart from each other. Rank on this number; read the "
            "deviation secondary before reading any single absolute.",
            "The published interval is the METHOD SPREAD between two independent "
            "potentials, not a discretization interval. Measured on the anchor, the "
            "saddle-force ladder is worth under 0.03 eV while the spread across three "
            "functionals at converged basis is 0.394 eV -- 3.6x the width of the measured "
            "band. B3LYP/6-31G(d)'s excellent agreement with experiment is basis "
            "incompleteness cancelling functional error, so DFT is not the accurate tier "
            "the cheap ones approximate. The ladder is still run, still gated, and "
            "published as a diagnostic that says the numerics are not the problem.",
            "The published scalar is a predicted Arrhenius E_a at the requested "
            "temperature, NOT an electronic barrier. They differ by about -0.15 eV here, "
            "and the measurement it is confronted with is an E_a; publishing the barrier "
            "against it would be an unstated 0.15 eV offset. The correction is computed "
            "per method from that method's own Hessian -- measured, the three tiers agree "
            "on it to 0.011 eV -- and it is about 60 % of the cost of a run.",
            "THE ACID ROUTE IS OUT OF SCOPE AND IS REFUSED BY NAME. The other degradation "
            "route for this linkage is A_AL1 at roughly stomach pH: protonation, a "
            "tert-butyl cation, a solvated ionic saddle. It has a different rate law and a "
            "different transition state, it needs an explicit proton and an explicit "
            "solvent, and neither is here. `charge` or `implicit_solvent_code` away from "
            "zero fails an envelope gate rather than returning the neutral number.",
            "One conformer of one fragment in vacuum. No condensed phase, no chain, no "
            "neighbours: in a real film the liberated carboxylic acid very likely "
            "autocatalyses further cleavage, so a correct unimolecular gas-phase barrier "
            "will not reproduce a measured degradation-onset temperature and this engine "
            "does not claim one. Barrier -> yield needs Eyring plus chain statistics and "
            "that layer does not exist in this lane.",
            "The measured anchor applies only to tert-butyl esters of saturated aliphatic "
            "acids. For a conjugated or heteroaromatic acyl group the agreement gate "
            "returns `not_applicable`, `escalation_required` comes back True, and that is "
            "the honest report -- a placement outside the table has no confrontation, not "
            "a passing one.",
            "The one-imaginary-mode gate is written against a magnitude floor and not "
            "against a count, because both cheap tiers show a spurious 9-45i methyl "
            "torsion inside the finite-difference noise that B3LYP at the same "
            "displacement does not. Entries below the floor are reported in the record "
            "rather than filtered away.",
        ],
        "params": {
            "ester_code": ("-", 0, 0, ESTER_CODE_MAX, 0, ESTER_CODE_MAX,
                           "an ester placement from workers/_ester_library.py. 0-4 are "
                           "tert-butyl esters of saturated aliphatic acids -- the family "
                           "the gas-phase pyrolysis measurement was made on, and the only "
                           "codes the agreement gate fires for; 5-10 put the acyl group "
                           "on a ring, a thiophene or a vinyl at zero, one and two sp3 "
                           "carbons of separation, which is the placement axis the "
                           "ordering is over. `_ester_library.find('thiophene')` finds "
                           "one; a new placement goes in "
                           "workers/_ester_library_extra.json and widens this bound with "
                           "no code change"),
            "primary_method_code": ("-", 0, 0, 1, 0, 1,
                                    "which tier is published: 0 = UMA-S-1p1 `omol`, "
                                    "1 = GFN2-xTB. BOTH always run -- the spread between "
                                    "them is the published interval -- and this chooses "
                                    "only which is the value and which is the check. The "
                                    "default is UMA despite GFN2 being twenty times "
                                    "cheaper and only 0.03 eV away on the anchor, because "
                                    "GFN2 gets the anchor's REACTION energy wrong by "
                                    "0.6 eV where UMA and B3LYP agree to 0.07: its "
                                    "barrier agreement is a cancellation, and a "
                                    "cancellation will not repeat across placements with "
                                    "different thermodynamics"),
            "temperature_K": ("K", 538.15, 200.0, 1200.0, 400.0, 800.0,
                              "the temperature the Arrhenius E_a is reported at. The "
                              "default is 538.15 K = 265 C, the mid-point of the 240-290 C "
                              "band the anchor was measured over, so that the computed "
                              "number and the measured one are the same quantity at the "
                              "same temperature"),
            "neb_image_count": ("-", 9, 5, 21, 7, 13,
                                "images in the climbing-image NEB that locates the saddle "
                                "region. The dimer that follows is what actually converges "
                                "the saddle, so this buys a better starting point rather "
                                "than a better answer: measured on the anchor, the whole "
                                "ladder from the NEB top image to the converged dimer is "
                                "worth 0.03 eV"),
            "saddle_fmax_eV_per_angstrom": ("eV/angstrom", 0.03, 0.002, 0.30, 0.01, 0.05,
                                            "force tolerance the dimer minimum-mode "
                                            "translation is run to. The engine also "
                                            "records the barrier at 0.10 eV/A on the way "
                                            "past, which with the NEB top image is the "
                                            "three-rung refinement ladder"),
            "finite_difference_step_angstrom": ("angstrom", 0.015, 0.003, 0.06, 0.01, 0.02,
                                                "displacement for both finite-difference "
                                                "Hessians. It sets the noise floor on the "
                                                "small imaginary entries the "
                                                "one-imaginary-mode gate has to tolerate: "
                                                "at 0.015 A both cheap tiers show a "
                                                "spurious 9-45i methyl torsion that B3LYP "
                                                "does not"),
            "imaginary_mode_floor_cm": ("1/cm", 100.0, 1.0, 1000.0, 50.0, 300.0,
                                        "magnitude floor for the one-imaginary-mode gate. "
                                        "Exactly one mode must sit at or above it; "
                                        "everything below is reported in the record "
                                        "rather than filtered. The reaction-coordinate "
                                        "mode of this saddle is 860-1290i cm^-1 across "
                                        "the three measured tiers, so 100i separates it "
                                        "from finite-difference noise by an order of "
                                        "magnitude"),
            "heavy_atom_ceiling": ("-", 14, 1, 60, 8, 16,
                                   "largest fragment this run will accept, in heavy "
                                   "atoms. A cost statement and not a physical one, which "
                                   "is why it is a parameter: measured on this machine at "
                                   "20 atoms, one placement is 20 s on GFN2-xTB and about "
                                   "4 minutes on UMA, of which roughly 60 % is the two "
                                   "Hessians at 6N single points each. Raise it and raise "
                                   "the lane's --timeout with it"),
            "agreement_tolerance_eV": ("eV", 0.25, 0.0, 2.0, 0.05, 0.5,
                                       "how far outside the measured band a predicted E_a "
                                       "may fall and still pass the agreement gate. The "
                                       "band is 1.699-1.807 eV, so the default pass "
                                       "window is [1.449, 2.056] eV. 0.25 eV is 14 % of "
                                       "the quantity, well under the half-the-quantity "
                                       "line the discriminability gate draws, and it is "
                                       "the conventional band for barrier-height "
                                       "benchmarks of semiempirical and machine-learned "
                                       "potentials. All three measured tiers also pass at "
                                       "0.10"),
            "method_agreement_tolerance_eV": ("eV", 0.30, 0.0, 2.0, 0.05, 0.6,
                                              "how far the two tiers may disagree on this "
                                              "placement before its position in the "
                                              "ordering is called unestablished. Set from "
                                              "the anchor, where three independent "
                                              "methods agree to 0.112 eV"),
            "ladder_tolerance_eV": ("eV", 0.05, 0.0, 1.0, 0.01, 0.15,
                                    "width the three-rung saddle-force ladder may span. "
                                    "Measured on the anchor it is 0.03 eV on UMA and "
                                    "0.02 eV on GFN2, i.e. a quarter of the method "
                                    "spread. This gate exists to establish that the "
                                    "numerics are not what limits the answer"),
            "charge": ("e", 0, -2, 2, 0, 0,
                       "total charge. Anything but zero fails "
                       "`no_explicit_charge_or_solvent_was_requested` by name: the "
                       "charged route is A_AL1 under acid, a different reaction with a "
                       "different saddle, and this engine refuses it rather than "
                       "answering it with the neutral number"),
            "implicit_solvent_code": ("-", 0, 0, 1, 0, 0,
                                      "0 = gas phase, which is the only thing computed "
                                      "here. 1 requests a solvent and is refused by the "
                                      "same named envelope gate, for the same reason: the "
                                      "solvated route is ionic and is not this reaction"),
            "conformer_count": ("-", 20, 1, 500, 5, 50,
                                "ETKDG conformers embedded and MMFF-minimised before the "
                                "lowest is taken as the reactant. The transferring "
                                "hydrogen is then chosen as the one this conformer "
                                "already holds nearest the carbonyl oxygen, so the answer "
                                "does not depend on how RDKit numbered the methyls"),
            "conformer_seed": ("-", 20260907, 0, 2147483647, 0, 2147483647,
                               "ETKDG random seed. Both tiers are handed the same seed, "
                               "so they start from the same MMFF geometry and the spread "
                               "between them is the potential and not the starting point"),
            "check_tier_timeout_s": ("s", 600.0, 10.0, 7200.0, 60.0, 1800.0,
                                     "wall-clock budget for the check tier, which runs "
                                     "under a second interpreter. GFN2-xTB is 20 s on the "
                                     "anchor; the budget is large because the cross-"
                                     "interpreter tier can also be pointed at a slower "
                                     "potential"),
        },
        "observable": ("ei_elimination_activation_energy_eV", "eV"),
    },
    # --------------------------------------------------------------- time-domain electromagnetics, FDTD
    "meep_fdtd": {
        "title": "Finite-difference time-domain transmission through a dielectric slab",
        "domain": "electromagnetics",
        "interpreter": MEEP_PYTHON,
        "worker": str(WORKERS / "meep_fdtd.py"),
        "library": "meep",
        "scope": (
            "One-dimensional normal-incidence FDTD through a single homogeneous slab in "
            "vacuum, PML terminated, normalised against an empty-cell run and refined "
            "over three grid resolutions."
        ),
        "exclusions": [
            "Single slab, normal incidence, non-dispersive index.",
            "Loss is entered as a Drude conductivity chosen so that the permittivity is "
            "exactly (n + i k)^2; this requires n > k, and a metallic material (k >= n) "
            "is refused as out of envelope rather than silently simulated as something "
            "else.",
            "Optically thick slabs are refused. Agreement with the exact Airy "
            "transmission is about 0.1 % up to a few tens of optical wavelengths and "
            "degrades to tens of percent at a hundred, and the disagreement does not go "
            "away with resolution. The cause is not established; the bound is empirical.",
            "One dimension: no lateral structure, no diffraction, no polarisation split.",
            "slab_refractive_index has a hard floor of 1, and every metal in the visible "
            "has n below it -- gold at 600 nm is n = 0.25, k = 2.95. A real metal "
            "therefore cannot be entered as declared: it is refused by the hard-domain "
            "check before dispatch rather than by the engine's own metallic gate. Both "
            "outcomes are `out_of_scope`; only the second explains why.",],
        "params": {
            "slab_refractive_index": ("-", 3.5, 1.0, 10.0, 1.0, 5.0, "real refractive index"),
            "slab_extinction_coefficient": ("-", 0.0, 0.0, 5.0, 0.0, 1.0, "extinction coefficient k"),
            "slab_thickness_um": ("um", 0.4, 0.005, 50.0, 0.02, 10.0, "slab thickness"),
            "wavelength_um": ("um", 1.0, 0.1, 30.0, 0.2, 12.0, "source centre wavelength"),
            # The default has to be a CONVERGED configuration. At 80 px/um the three-rung
            # ladder spans 3.4 % and the answer is 1.1 % off the exact Airy value, which
            # the tightened convergence gate correctly refuses; FDTD numerical dispersion
            # falls as 1/resolution^2, so the default is set where the ladder closes.
            "resolution_pixels_per_um": ("1/um", 240, 8, 1200, 20, 800,
                                         "base grid resolution"),
        },
        "observable": ("transmission", "-"),
    },
    # 2-D FDTD plasmon resonance
    "meep_lspr_cylinder": {
        "title": "Two-dimensional FDTD plasmon resonance of a metal nanocylinder, "
                 "confronted with the exact cylindrical-harmonic series",
        "domain": "electromagnetics",
        "interpreter": MEEP_PYTHON,
        "worker": str(WORKERS / "meep_lspr_cylinder.py"),
        "library": "meep",
        "scope": (
            "Scattering, absorption and extinction spectra of one infinite circular "
            "cylinder at normal incidence in a homogeneous non-absorbing host, solved by "
            "2-D FDTD on a three-level resolution ladder and confronted at every "
            "wavelength with the exact cylindrical-harmonic (2-D Mie) series evaluated at "
            "the SAME permittivity. Gold and silver are the Rakic Drude-Lorentz fits "
            "shipped in meep.materials, so a metal needs no hand-fitted permittivity and "
            "no new dependency. The published observable is the wavelength of the "
            "extinction maximum -- the localized surface plasmon resonance position, which "
            "is what a UV-vis or dark-field sensing measurement reads. This is the engine "
            "`meep_fdtd` cannot be: that worker is a 1-D slab whose loss model is a Drude "
            "conductivity requiring n > k, and whose `slab_refractive_index` floor of 1 "
            "means a metal cannot even be spelled in its parameter space."
        ),
        "exclusions": [
            "TWO DIMENSIONS. An infinite cylinder, not a sphere and not a rod. The "
            "quasi-static resonance condition is Re(eps) = -n_host^2, not the -2 n_host^2 "
            "of a sphere, so the resonance sits BLUE of a sphere's and no number here may "
            "be read as a prediction for a colloidal nanosphere. There is also no "
            "depolarisation along the axis and therefore no aspect-ratio tuning.",
            "ONE PARTICLE. No dimer, no gap, no array: nothing here carries the "
            "gap-plasmon hot spot that a SERS substrate lives on. The near-field "
            "enhancement that is published is a single-particle surface field.",
            "The near-field |E|^2 diagnostic is NOT CONVERGED and must not carry a "
            "decision. Measured on silver at 60 nm it read 18.4, 16.4 and 24.7 across a "
            "150/300/600 px/um ladder while the resonance POSITION on the same ladder "
            "spanned 2.2 nm. |E|^4 is published beside it as the standard electromagnetic "
            "surrogate for a SERS enhancement factor; it is a proxy and not a measured "
            "enhancement factor, it omits the chemical enhancement and any average over a "
            "molecular layer, and it inherits the non-convergence of the field it squares.",
            "NORMAL INCIDENCE ONLY, and one polarisation per run. polarisation_code = 0 is "
            "E in the plane (MEEP component Hz), the only case with a plasmon; "
            "polarisation_code = 1 is E along the axis and has no dipolar pole at all, so "
            "its extinction rises monotonically toward one window edge and the "
            "interior-resonance gate refuses the run. The reference series is switched by "
            "the same parameter: using the axial series against an in-plane simulation "
            "reports the FDTD as 94 % wrong.",
            "A dispersive metal is STAIRCASED. MEEP subpixel-smooths a permittivity but "
            "not a susceptibility, so the curved boundary of a Drude-Lorentz cylinder is "
            "first-order accurate where a lossless dielectric cylinder is second-order. "
            "Measured against the exact series: a lossless n = 2 cylinder is 0.47 % at "
            "resolution 200, 0.02 % at 400, -0.02 % at 800; silver at 60 nm is 24 %, 8.9 % "
            "and 6.4 % on-resonance at 150, 300 and 600. The resolution needed for a metal "
            "is an order of magnitude higher than for a dielectric of the same size.",
            "Small gold particles in a low-index host have NO interior extinction maximum "
            "in the visible: interband absorption damps the dipolar pole so hard that both "
            "the FDTD and the exact series rise monotonically into the ultraviolet. The "
            "engine refuses these as out of envelope rather than reporting a window edge "
            "as a resonance. Measured on the exact series over 380-950 nm in vacuum, gold "
            "has no interior extinction maximum at 30, 40, 60, 80 or 100 nm and first "
            "acquires one at 140 nm; in water every diameter from 30 nm up has one. So "
            "gold needs a host above about n = 1.3, or a diameter of 140 nm and above, "
            "before there is a resonance to report at all.",
            "The host is non-absorbing and non-dispersive. A real aqueous analyte with its "
            "own absorption band inside the scan window is outside this.",
            "No substrate. A particle on glass sees a broken symmetry and an image dipole, "
            "both of which shift and split the resonance; this cylinder is embedded in an "
            "unbounded host.",
        ],
        "params": {
            "material_code": ("-", 0, 0, 2, 0, 2,
                              "0 = gold, 1 = silver, both the Rakic Drude-Lorentz fits "
                              "shipped in meep.materials and evaluated identically by the "
                              "FDTD and by the reference series. 2 = a lossless "
                              "non-dispersive cylinder of index `dielectric_index`; it "
                              "carries no plasmon and exists so that the exact-series gate "
                              "can be exercised where it is sharp, since a material that "
                              "contributes no error of its own is the only way to separate "
                              "the FDTD's error from the metal's staircase"),
            "diameter_nm": ("nm", 100.0, 5.0, 400.0, 20.0, 250.0,
                            "cylinder diameter. Below 20 nm the quasi-static limit is "
                            "reached and nothing depends on size any more except the "
                            "amplitude; above 250 nm the dipolar resonance has split into "
                            "multipoles and 'the' resonance position stops being a single "
                            "well-defined number"),
            "host_refractive_index": ("-", 1.333, 1.0, 2.0, 1.0, 1.8,
                                      "refractive index of the surrounding medium; 1.0 "
                                      "vacuum, 1.333 water, 1.45 fused silica or a "
                                      "concentrated sugar solution. This is the sensing "
                                      "variable"),
            "polarisation_code": ("-", 0, 0, 1, 0, 1,
                                  "0 = E in the plane and H along the cylinder axis (MEEP "
                                  "source component Hz), the only polarisation with a "
                                  "plasmon; 1 = E along the axis (component Ez). The "
                                  "reference series switches with it: b_n for 0, a_n for "
                                  "1. This parameter exists because `grcwa_grating` in "
                                  "this lane hard-codes one polarisation and a study built "
                                  "on it reported a gain that changes sign above 45 "
                                  "degrees before anyone noticed"),
            "wavelength_min_nm": ("nm", 400.0, 200.0, 3000.0, 300.0, 1500.0,
                                  "short-wavelength edge of the scan. The hard floor is "
                                  "200 nm and not 248 nm ON PURPOSE: the Rakic fits start "
                                  "at 248 nm, so this is what lets "
                                  "`dispersion_model_covers_the_scan_window` be made to "
                                  "fail on demand. A hard floor set at the fit's own edge "
                                  "would have made that gate unfailable, and an unfailable "
                                  "gate inflates the passed count without testing anything"),
            "wavelength_max_nm": ("nm", 800.0, 300.0, 6000.0, 400.0, 2500.0,
                                  "long-wavelength edge of the scan. The window has to "
                                  "contain the resonance AND its long-wavelength half "
                                  "width, or no linewidth can be measured; both are gated. "
                                  "The ceiling stops short of the red edge of the Rakic "
                                  "gold fit (6199 nm), so the dispersion-coverage gate is "
                                  "reachable from the blue side only; a mid-infrared window "
                                  "would also put the whole cell inside one wavelength, "
                                  "which is a different engine's problem"),
            "resolution_pixels_per_um": ("1/um", 200, 40, 1200, 150, 800,
                                         "base grid resolution; the ladder runs it at 1x, "
                                         "1.5x and 2x. Two-dimensional FDTD costs about "
                                         "resolution^3, so the recommended ceiling of 800 "
                                         "on the base rung already means a 1600 px/um "
                                         "finest rung and several minutes per spectrum"),
            "pml_thickness_um": ("um", 0.30, 0.05, 2.0, 0.15, 1.0,
                                 "perfectly-matched-layer thickness. Its adequacy is not "
                                 "assumed: the empty-cell run measures the net flux "
                                 "through the closed measurement box, which energy "
                                 "conservation forces to zero, and gates on it"),
            "monitor_padding_um": ("um", 0.25, 0.05, 2.0, 0.10, 1.0,
                                   "gap between the particle and the flux box, and again "
                                   "between the box and the PML. The box must sit outside "
                                   "the evanescent near field or it measures stored energy "
                                   "rather than radiated power"),
            "dielectric_index": ("-", 3.5, 1.05, 6.0, 1.5, 4.5,
                                 "index of the material_code = 2 control cylinder; ignored "
                                 "for the metals"),
        },
        "observable": ("lspr_extinction_peak_wavelength_nm", "nm"),
    },
    # -------------------------------------------------------------------- solution colorimetry
    "solution_colour_metric": {
        "title": "Solution colour from a measured absorbance spectrum: the best CIEDE2000 "
                 "reachable over the erased optical-density axis",
        "domain": "colorimetry",
        "interpreter": LANE_PYTHON,
        "worker": str(WORKERS / "solution_colour_metric.py"),
        "library": "none; from-scratch CIE colorimetry on shelved CIE tables",
        "scope": (
            "A transmitting solution whose absorbance spectrum is supplied, converted to CIE "
            "XYZ under illuminant D65 and a declared 2-degree observer by rectangle-rule "
            "integration on the 1 nm CIE tables, to L*a*b* on a declared reference white, "
            "and scored as a CIEDE2000 distance to a caller-supplied target Lab, minimised "
            "over the optical-density scale (concentration x path length) inside the "
            "instrument's own re-dilution window."
        ),
        "exclusions": [
            "The published scalar is an ORDERING over candidate spectra, not a calibrated "
            "absolute colour difference for any one of them. It is comparable between "
            "spectra run at the same declared conventions and nothing more is claimed.",
            "Beer-Lambert only: no scattering, no fluorescence, no solvent refraction and no "
            "cuvette or well-wall reflection. A turbid or emissive sample is outside this.",
            "Solution colour, not film colour. There is no thin-film interference, no "
            "substrate, no thickness and no angle; the measurement this reproduces does not "
            "have one either.",
            "Illuminant D65 only. Neither the illuminant nor the 10-degree observers are on "
            "the shelf, so a colour-constancy or an illuminant-metamerism question is not "
            "one this engine can be asked.",
            "The absolute optical density of a min-max normalised trace is NOT recoverable. "
            "Where the caller declares one, every absolute number in the record belongs to "
            "that declaration; the ordering does not, because it is a function of the "
            "spectral shape alone.",
            "Spectra synthesised by Gaussian broadening of monomer TD-DFT oscillator "
            "strengths are a weak proxy for measured ones and are outside what this engine "
            "is honest on: a computed 31-monomer table has its brightest transition spanning "
            "187.0-336.1 nm, with 0 of 31 inside the 350-800 nm window a spectrometer sees. "
            "A monomer's gap is not a copolymer's lambda-max.",
            "The reachability refusal is a statement about the TARGET, not about the "
            "candidate: it asks whether any absorbing solution reaches that colour at any "
            "dilution, not whether this one does.",
        ],
        "params": {
            "spectrum_code":        ("-",   0,   0,  SPECTRUM_CODE_MAX, 0, SPECTRUM_CODE_MAX, "shelf spectrum in workers/_colorimetry_spectra_bulk.tsv; an absorption_spectrum artifact with role 'spectrum' overrides it"),
            "target_L":             ("-",  75.0,   0.0,  100.0,   0.0,  100.0, "target CIE L*"),
            "target_a":             ("-",  36.0, -128.0, 128.0, -100.0, 100.0, "target CIE a*"),
            "target_b":             ("-",  70.0, -128.0, 128.0, -100.0, 100.0, "target CIE b*"),
            "observer_code":        ("-",   0,     0,      1,      0,      1,  "0=CIE 1931 2 deg (the in-loop convention), 1=CIE 2015 2 deg (the database convention); the other one is recomputed and published as the interval's alternative basis"),
            "whitepoint_convention_code": ("-", 0, 0,     1,      0,      1,  "reference white for L*a*b*: 0=CIE published chromaticity (what colour.XYZ_to_Lab defaults to), 1=the perfect diffuser integrated through the same tables. Stated nowhere in the source pipeline, and the difference between reproducing its Lab to 4.6e-09 dE00 and to 2.5e-03, so it is a parameter and not a default"),
            "out_of_band_rule_code":("-",   0,     0,      1,      0,      1,  "outside the measured support: 0=hold the end values (CIE 15 for a truncated measurement), 1=treat as transparent"),
            "blank_absorbance":     ("-",   2.0,   0.0,    6.0,   0.0,    3.0, "the b in the transmittance convention T = 10^(b - A)/100; b = 2 is plain Beer-Lambert T = 10^-A"),
            "declared_peak_absorbance": ("-", 0.0, 0.0,   10.0,   0.0,    2.5, "peak optical density the well actually had; 0 means undeclared, which is a refusal on min-max normalised input rather than a silent pass"),
            "declared_baseline_absorbance": ("-", 0.0, -1.0, 5.0, 0.0,    0.5, "absorbance floor the well actually had; min-max scaling forces it to zero and no rescaling undoes that"),
            "instrument_window_low_absorbance":  ("-", 0.3, 0.0, 10.0, 0.05, 1.0, "lower peak-absorbance bound of the instrument's re-dilution gate"),
            "instrument_window_high_absorbance": ("-", 2.5, 0.0, 10.0, 1.0,  4.0, "upper peak-absorbance bound of the instrument's re-dilution gate"),
            "optical_density_grid_points": ("-", 513, 130, 20001, 257, 4097, "finest rung of the optical-density search ladder; the two coarse rungs are fixed at 33 and 129 so the ladder measures the convergence of the rung actually used"),
            "window_coverage_tolerance": ("-", 0.01, 0.0, 1.0, 0.0, 0.05, "fraction of the D65-weighted photopic response allowed to fall outside the measured support before the run is refused as an extrapolation"),
            "cmf_agreement_tolerance_delta_e": ("-", 2.3, 0.0, 100.0, 0.5, 6.0, "observer-convention spread above which the run is graded a warning; 2.3 is the difference the source group itself calls barely discernible"),
            "reachability_tolerance_delta_e": ("-", 1.0, 0.0, 100.0, 0.1, 3.0, "how far outside the object-colour solid a target may sit before the run is contradicted"),
            "reference_lab_tolerance_delta_e": ("-", 1e-6, 0.0, 100.0, 1e-9, 0.01, "agreement required between the chain's own Lab and a reference Lab travelling with the spectrum"),
            "sharma_tolerance_delta_e": ("-", 1e-9, 0.0, 1.0, 1e-12, 1e-6, "agreement required against the 34 Sharma/Wu/Dalal verification pairs; the from-scratch core reaches 3.553e-15"),
        },
        "input_artifact_kinds": ["absorption_spectrum"],
        "observable": ("min_achievable_delta_e", "-"),
    },
    # ------------------------------------------------------------- molecules / solvation
    "xtb_molecular": {
        "title": "GFN-xTB rigid interaction energy with a dissociated control",
        "domain": "molecular_interaction",
        "interpreter": _py("cadet", "cadet/.venv/bin/python"),
        "worker": str(WORKERS / "xtb_molecular.py"),
        "library": "xtb",
        "scope": (
            "Supermolecular interaction energy of a rigid dimer at a caller-chosen "
            "separation, evaluated with GFN1- or GFN2-xTB, optionally with implicit "
            "solvation, together with a 20 Angstrom dissociated control. The library "
            "includes three S22 benchmarks and a charged phenylguanidinium/acetate "
            "PFOA carboxylate-recognition proxy."
        ),
        "exclusions": [
            "Rigid monomers: no geometry relaxation and no basis-set superposition correction.",
            "Semiempirical tight binding, not a correlated wavefunction method.",
            "Only the three tabulated dimers have a benchmark reference.",
            "The application proxy tests only local carboxylate recognition and omits "
            "the PFOA tail, explicit hydration, counterions and polymer confinement; "
            "its interaction energy is not a standard aqueous binding free energy.",
        ],
        "params": {
            "system_code": ("-", 0, 0, 3, 0, 3,
                            "0=water dimer, 1=methane dimer, 2=ammonia dimer, "
                            "3=phenylguanidinium/acetate PFAS-headgroup proxy"),
            "separation_angstrom": ("A", 0.0, 0.0, 30.0, 0.0, 8.0,
                                    "centre-of-mass separation; 0 uses the tabulated "
                                    "benchmark or application-proxy contact geometry"),
            "method_code": ("-", 2, 1, 2, 1, 2, "1=GFN1-xTB, 2=GFN2-xTB"),
            "solvent_code": ("-", 0, 0, 3, 0, 3, "0=gas, 1=water, 2=acetonitrile, 3=toluene"),
        },
        "observable": ("interaction_energy_kcal_per_mol", "kcal/mol"),
    },
    # ------------------------------------------------------------- material existence gate
    "materials_gate": {
        "title": "Composition-level materials screen: charge balance, electronegativity and packing",
        "domain": "materials_screening",
        "interpreter": _py("cadet", "cadet/.venv/bin/python"),
        "worker": str(WORKERS / "materials_gate.py"),
        "library": "pymatgen",
        "scope": (
            "Composition-level plausibility screen built from pymatgen's element data: "
            "oxidation-state charge balance, electronegativity spread, ionic-radius ratio "
            "and a hard-sphere packing estimate for a caller-declared binary formula."
        ),
        "exclusions": [
            "Composition only: no crystal structure, no formation energy, no phase diagram.",
            "Charge balance is a necessary condition for an ionic compound, never a sufficient one.",
            "No Materials Project query is performed; this runs entirely offline.",
        ],
        "params": {
            "cation_atomic_number": ("-", 11, 1, 83, 3, 83, "cation atomic number"),
            "anion_atomic_number": ("-", 17, 1, 83, 5, 53, "anion atomic number"),
            "cation_count": ("-", 1, 1, 12, 1, 6, "cations per formula unit"),
            "anion_count": ("-", 1, 1, 12, 1, 6, "anions per formula unit"),
            "cation_oxidation_state": ("-", 1, -6, 8, -4, 7, "assumed cation oxidation state"),
            "anion_oxidation_state": ("-", -1, -6, 8, -4, 7, "assumed anion oxidation state"),
        },
        "observable": ("radius_ratio", "-"),
    },
    # --------------------------------------------------------------- aqueous speciation
    "solution_chemistry": {
        "title": "Aqueous electrolyte: ionic strength, activity, Debye length and speciation",
        "domain": "solution_chemistry",
        "interpreter": _py("pyeql", "pyeql/.venv/bin/python"),
        "worker": str(WORKERS / "solution_chemistry.py"),
        "library": "pyEQL",
        "scope": (
            "A binary strong electrolyte in water at the caller's concentration and "
            "temperature, evaluated with pyEQL for ionic strength, activity and "
            "conductivity, with the Debye screening length from Gouy-Chapman theory."
        ),
        "exclusions": [
            "Single binary salt; no mixed electrolytes, no carbonate system.",
            "Dilute-solution theory: the Debye length loses meaning above roughly 0.1 M.",
            "No surface complexation, no Stern layer, no ion-specific adsorption.",
        ],
        "params": {
            "concentration_mol_per_L": ("mol/L", 0.001, 1e-9, 10.0, 1e-6, 1.0, "salt concentration"),
            "temperature_K": ("K", 298.15, 273.16, 373.0, 283.0, 343.0, "solution temperature"),
            "salt_code": ("-", 0, 0, 3, 0, 3, "0=NaCl, 1=KCl, 2=CaCl2, 3=Na2SO4"),
        },
        "observable": ("debye_length_nm", "nm"),
    },
    # ------------------------------------------------------- quantum chemistry / electronic structure
    "pyscf_dft": {
        "title": "Real DFT or Hartree-Fock binding energy of a first- or second-row diatomic",
        "domain": "quantum_chemistry",
        "interpreter": LANE_PYTHON,
        "worker": str(WORKERS / "pyscf_dft.py"),
        "library": "pyscf",
        "scope": (
            "Self-consistent-field total energies of a diatomic and of its two separated "
            "atoms, at the caller's bond length, method and charge, differenced into a "
            "binding energy and refined across a double- and triple-zeta basis."
        ),
        "exclusions": [
            "No zero-point energy, no relativistic or spin-orbit correction.",
            "Single-determinant reference; strongly multireference bonds are outside scope.",
            "No geometry optimisation: the bond length is exactly what the caller supplied.",
        ],
        "params": {
            "atom_a_atomic_number": ("-", 1, 1, 18, 1, 18, "atomic number of the first atom (1-18)"),
            "atom_b_atomic_number": ("-", 1, 1, 18, 1, 18, "atomic number of the second atom (1-18)"),
            "bond_length_angstrom": ("A", 0.7414, 0.3, 10.0, 0.5, 4.0, "internuclear distance"),
            "functional_code": ("-", 1, 0, 3, 0, 3, "0=Hartree-Fock, 1=PBE, 2=B3LYP, 3=PBE0"),
            "charge": ("-", 0, -2, 2, -1, 1, "total charge"),
            "unpaired_electrons": ("-", 0, 0, 6, 0, 4, "number of unpaired electrons in the molecule"),
        },
        "observable": ("binding_energy_eV", "eV"),
    },
    # --------------------------------------------------- conjugated-monomer vertical excitation (TD-DFT)
    "conjugated_monomer_excitation": {
        "title": "Brightest TD-DFT vertical excitation of a conjugated monomer, against Gaussian 16",
        "domain": "quantum_chemistry",
        "interpreter": LANE_PYTHON,
        "worker": str(WORKERS / "conjugated_monomer_excitation.py"),
        "library": "pyscf",
        "scope": (
            "Gas-phase vertical excitation spectrum of one monomer from the lane's "
            "conjugated-monomer shelf: an RDKit ETKDG/MMFF conformer ensemble, each member "
            "relaxed with geomeTRIC on a density-fitted B3LYP surface, then linear-response "
            "TD-DFT for the first ten states, reported as the wavelength of the "
            "highest-oscillator-strength transition and refined across a def2-SVP two-grid "
            "and reported-basis ladder. Run at the reference table's own B3LYP/6-31G(d,p) geometry "
            "and B3LYP/6-31+G(d,p) excitation level wherever every element has a Pople "
            "basis, so that the residual against their released Gaussian-16 table is "
            "code-versus-code rather than a level-of-theory offset."
        ),
        "exclusions": [
            "The product is an ORDERING over a candidate set, not a predicted lambda-max. "
            "The number is a gas-phase vertical excitation of a single MONOMER; their "
            "measurement is a chloroform solution of a COPOLYMER, whose lambda-max runs "
            "350-688 nm while the brightest computed transition of all 31 released "
            "monomers spans 187-336 nm. No shift between the two is applied or implied.",
            "The published interval is the basis-and-grid refinement ladder. The CONFORMER "
            "term is larger, it is an input sensitivity rather than a discretization "
            "error, and it is published separately as conformer_ensemble_spread_nm with "
            "its own gate. A monomer that RDKit embeds as a single conformer has no such "
            "spread measured at all, and its gate says so rather than printing zero.",
            "No solvent, no vibronic structure, no zero-point or thermal correction, no "
            "excited-state relaxation: these are vertical excitations at a ground-state "
            "minimum. TD-B3LYP also understates charge-transfer excitations, which is the "
            "known failure mode for a donor-acceptor monomer.",
            "Linear-response TD-DFT with a hybrid functional; the transition is assumed "
            "single-reference and singlet. No triplets are solved.",
            "The Gaussian-16 column is the reference, never a fallback. A run that cannot "
            "compute returns no value rather than returning their number.",
        ],
        "params": {
            "monomer_code":              ("-",  8, 0, MONOMER_CODE_MAX, 0, MONOMER_CODE_MAX, "monomer on the conjugated-monomer shelf; codes 0-30 are the 31 monomers of the user-supplied reference shelf (see THIRD_PARTY.md), higher codes come from workers/_monomer_library_extra.json and carry no reference"),
            "level_of_theory_code":      ("-",  0, 0, 2, 0, 2, "0 = their Pople level where every element has a basis and def2-SVP otherwise, 1 = force B3LYP/6-31G(d,p)//6-31+G(d,p), 2 = force def2-SVP"),
            "excited_states":            ("-", 10, 1, 40, 4, 20, "TD-DFT states solved; 10 is theirs, and the brightest-is-not-the-last gate is what says when it was too few"),
            "conformer_count":           ("-",  3, 1, 20, 1, 8, "ETKDG conformers requested, pruned at 0.5 A RMS; each survivor costs one relaxation plus one TD-DFT"),
            "conformer_seed":            ("-", 20260907, 0, 2147483647, 0, 2147483647, "ETKDG random seed; the ensemble is reproducible given it"),
            "grid_level":                ("-",  3, 0, 9, 2, 5, "PySCF exchange-correlation grid of the coarse rung; the ladder's second rung is this plus one"),
            "heavy_atom_ceiling":        ("-", 14, 1, 400, 6, 24, "largest monomer this run will attempt, in heavy atoms; the default is what fits the lane's 900 s worker budget at the measured cost, not a physical limit"),
            "agreement_tolerance_nm":    ("nm", 12.0, 0.1, 500.0, 3.0, 30.0, "declared window for agreement with the Gaussian-16 brightest transition; pre-registered at 12 nm before any of the 31 were run"),
            "conformer_spread_tolerance_nm": ("nm", 10.0, 0.0, 500.0, 2.0, 40.0, "declared window for the conformer-ensemble spread, above which the ensemble term is wider than the answer is worth"),
            "include_triple_zeta_rung":  ("-",  0, 0, 1, 0, 1, "add a def2-TZVP rung to the refinement ladder; measured at 274 s for a 7-heavy-atom monomer on 8 threads, which is why it is off by default"),
            "geometry_optimisation":     ("-",  1, 0, 1, 0, 1, "1 relaxes each conformer on the B3LYP surface, as their protocol does; 0 leaves the MMFF geometry and the gate says the excitation is then of an MMFF structure"),
        },
        "observable": ("brightest_vertical_excitation_nm", "nm"),
    },
    # ------------------------------------------------------------ general PDE / FEM
    "skfem_poisson": {
        "title": "Finite-element solution of a Poisson problem against its exact Fourier series",
        "domain": "continuum_pde",
        "interpreter": LANE_PYTHON,
        "worker": str(WORKERS / "skfem_poisson.py"),
        "library": "scikit-fem",
        "scope": (
            "Steady Poisson equation with a uniform source on a rectangle with homogeneous "
            "Dirichlet boundaries, solved with linear triangular elements on a refinement "
            "ladder and compared against the exact double Fourier series."
        ),
        "exclusions": [
            "Linear, isotropic, steady and source-uniform only.",
            "No coupling to any other field.",
            "Rectangular domain only; no imported geometry.",
        ],
        "params": {
            "width_m": ("m", 1.0, 1e-6, 1e4, 1e-3, 100.0, "domain width"),
            "height_m": ("m", 1.0, 1e-6, 1e4, 1e-3, 100.0, "domain height"),
            "thermal_conductivity_W_per_m_K": ("W/(m K)", 1.0, 1e-9, 1e6, 1e-3, 1e4, "isotropic diffusion coefficient"),
            # Soft bounds were +-1e6, which no real current-collection or heat-spreading
            # problem can reach: -sigma*t*grad^2 V = j / t puts a 1 A/cm^2 sheet at ~3e7, so
            # every physically-scaled use raised a warning and a warning that fires on every
            # honest use trains people to ignore warnings. Widened to +-1e8, which clears that
            # by 3x and stays a decade inside the hard bound. Poisson is strictly linear in the
            # source, so the recommended range carries no accuracy claim -- a study measured
            # the inertness of a source-and-conductivity rescaling at 1.2e-13 relative.
            "source_density": ("W/m^3", 1.0, -1e9, 1e9, -1e8, 1e8, "uniform volumetric source"),
            "refinement_level": ("-", 5, 2, 8, 3, 7, "base mesh refinement level"),
        },
        "observable": ("extreme_field_value", "K"),
    },
    "skfem_elasticity": {
        "title": "Finite-element linear elasticity against closed-form structural theory",
        "domain": "continuum_pde",
        "interpreter": LANE_PYTHON,
        "worker": str(WORKERS / "skfem_elasticity.py"),
        "library": "scikit-fem",
        "scope": (
            "Static, linear, isotropic, small-strain elasticity on a rectangular box, "
            "solved with 20-node serendipity hexahedra on a mesh refinement ladder, in one "
            "of three configurations that each carry an independent closed-form reference: "
            "a uniaxially loaded bar against its exact solution, a tip-loaded cantilever "
            "against Timoshenko beam theory, and a uniformly pressurised plate built in on "
            "all four edges against Kirchhoff thin-plate theory."
        ),
        "exclusions": [
            "Linear elastic and small-strain only: no plasticity, no creep, no damage, no "
            "hyperelasticity, and no geometric nonlinearity. A plate whose centre deflects "
            "past a fifth of its thickness is refused rather than answered, because the "
            "membrane stiffening that then dominates is not in the equations being solved.",
            "Static: no dynamics, no modal analysis, no time dependence, no damping.",
            "No contact, no friction, no self-weight, no thermal or piezoelectric coupling.",
            "Isotropic constitutive law only. Silicon is cubic-anisotropic and a real "
            "diaphragm's stiffness depends on wafer orientation; that variation is outside "
            "this engine and any orientation-dependent claim needs a different one.",
            "Rectangular box domain and the three declared support sets only; no imported "
            "geometry, no fillets, no residual stress from fabrication.",
        ],
        "params": {
            "case_code": ("-", 2, 0, 2, 0, 2, "0=uniaxial bar against its exact solution, 1=tip-loaded cantilever vs Timoshenko beam theory, 2=uniformly pressurised plate clamped on four edges vs Kirchhoff plate theory"),
            "span_m": ("m", 1.0e-3, 1e-9, 10.0, 1e-6, 1.0, "loaded span: bar length, beam length, or the plate side along x"),
            "width_m": ("m", 1.0e-3, 1e-9, 10.0, 1e-6, 1.0, "transverse width: cross-section width for the bar and beam, the plate side along y"),
            "thickness_m": ("m", 2.0e-5, 1e-10, 1.0, 1e-8, 0.1, "thickness along z"),
            "youngs_modulus_Pa": ("Pa", 169.0e9, 1e3, 1e13, 1e6, 1e12, "isotropic Young's modulus"),
            "poisson_ratio": ("-", 0.22, -0.99, 0.49, 0.0, 0.45, "Poisson ratio; 0.5 is incompressible and singular for this displacement formulation"),
            "load_Pa": ("Pa", 1.0e5, -1e12, 1e12, -1e9, 1e9, "surface traction magnitude: axial traction on the bar end, shear traction on the beam tip face, uniform pressure on the plate face"),
            "mesh_level": ("-", 2, 1, 4, 2, 4, "base refinement level; the ladder solves this level and the next two"),
        },
        "observable": ("peak_displacement_m", "m"),
    },
    # ------------------------------------------------------------------- battery
    "pybamm_battery": {
        "title": "Lithium-ion discharge simulation: terminal voltage, capacity and energy",
        "domain": "battery",
        "interpreter": LANE_PYTHON,
        "worker": str(WORKERS / "pybamm_battery.py"),
        "library": "pybamm",
        "scope": (
            "Constant-current discharge of a single lithium-ion cell using PyBaMM's "
            "single-particle or Doyle-Fuller-Newman model with the Chen2020 parameter set, "
            "run to the caller's cut-off voltage or time limit."
        ),
        "exclusions": [
            "One published parameter set; no cell-specific fitting.",
            "No ageing, no thermal runaway, no mechanical model.",
            "Isothermal unless the thermal option is selected.",
        ],
        "params": {
            "c_rate": ("-", 1.0, 1e-3, 20.0, 0.05, 5.0, "discharge rate in multiples of the 1 h capacity"),
            "model_code": ("-", 1, 0, 2, 0, 2, "0=SPM, 1=SPMe, 2=DFN"),
            "ambient_temperature_K": ("K", 298.15, 250.0, 340.0, 273.0, 320.0, "ambient temperature"),
            "lower_voltage_cutoff_V": ("V", 2.5, 1.5, 4.0, 2.0, 3.2, "discharge cut-off"),
            "max_time_s": ("s", 7200.0, 1.0, 1e6, 60.0, 1e5, "integration time limit"),
        },
        "observable": ("discharge_capacity_Ah", "A h"),
    },
    # ------------------------------------------------------------ electrochemical impedance
    "pyimpspec_eis": {
        "title": "Randles-cell impedance spectrum with Kramers-Kronig and passivity screening",
        "domain": "electrochemistry",
        "interpreter": _py("pyimpspec", "pyimpspec/.venv/bin/python"),
        "worker": str(WORKERS / "pyimpspec_eis.py"),
        "library": "pyimpspec",
        "scope": (
            "Analytic Randles equivalent circuit (Rs + Rct||CPE + optional Warburg) evaluated over "
            "a logarithmic frequency sweep, screened for passivity and Kramers-Kronig consistency."
        ),
        "exclusions": [
            "Synthetic spectrum from a declared circuit; no measured electrode.",
            "A KK-consistent spectrum does not identify a unique physical mechanism.",
            "No temperature, concentration, or electrode-area interpretation.",
        ],
        "params": {
            "series_resistance_ohm":     ("ohm",   12.0,  0.0,  1e9,  0.1,  1e6,  "Rs"),
            "charge_transfer_resistance_ohm": ("ohm", 220.0, 0.0, 1e12, 1.0, 1e8, "Rct"),
            "double_layer_capacitance_F": ("F",  2.0e-5, 1e-15, 1.0, 1e-12, 1e-1, "Cdl"),
            "cpe_exponent":              ("-",     1.0,   0.3,  1.0,  0.6,   1.0, "CPE exponent (1 = ideal capacitor)"),
            "warburg_coefficient_ohm_s_half": ("ohm s^-0.5", 0.0, 0.0, 1e9, 0.0, 1e5, "Warburg sigma (0 disables)"),
            "frequency_min_Hz":          ("Hz",    0.1,  1e-6,  1e6,  1e-3,  1e3,  "lowest frequency"),
            "frequency_max_Hz":          ("Hz",    1e6,   1.0,  1e12, 1e2,   1e8,  "highest frequency"),
            "points_per_decade":         ("-",      12,     2,   200,     5,   50,  "sweep density"),
            "phase_permutation":         ("-",     0.0,   0.0,   1.0,   0.0,  1.0,  "set to 1 to reverse the phase order: a deliberate causality-violating control that Kramers-Kronig screening must reject"),
        },
        "observable": ("low_frequency_real_impedance_ohm", "ohm"),
    },
    # ------------------------------------------------- amperometry / voltammetry (diffusion-controlled current)
    "voltammetry_diffusion": {
        "title": "Amperometric and voltammetric current from semi-infinite planar diffusion: "
                 "Cottrell step, Randles-Sevcik sweep and Butler-Volmer quasi-reversible sweep",
        "domain": "electrochemistry",
        "interpreter": LANE_PYTHON,
        "worker": str(WORKERS / "voltammetry_diffusion.py"),
        "library": "scipy",
        "scope": (
            "The faradaic current at a planar electrode for one diffusing electroactive "
            "species under one-dimensional semi-infinite diffusion, integrated by "
            "Crank-Nicolson on a three-level mesh-and-timestep refinement ladder. Three "
            "electrode boundary conditions: a fully driving potential step (whose exact "
            "answer is Cottrell), a Nernstian reversible linear sweep (whose exact peak is "
            "Randles-Sevcik) and a Butler-Volmer quasi-reversible linear sweep (which has "
            "no closed form and must instead reproduce the reversible-to-irreversible "
            "transition). This is the first engine in the lane that takes a scan rate or a "
            "potential and returns a current: `pyimpspec_eis` accepts a charge-transfer "
            "resistance as an INPUT and never solves for one, and the potentiometric arm in "
            "`studies/sweat_chloride_sensor` computes an equilibrium voltage with no current "
            "at all."
        ),
        "exclusions": [
            "The FARADAIC current only. There is no double-layer charging current here, "
            "which is a separate additive term proportional to the scan rate and to the "
            "interfacial capacitance -- get that from `sheet_gate_capacitance` and add it, "
            "as `studies/voltammetric_readout_protocol` does. At high scan rate the "
            "charging term is the one that decides whether a peak is measurable, and this "
            "engine on its own will not tell you.",
            "No uncompensated solution resistance, so no ohmic distortion of the wave and "
            "no apparent peak separation from iR drop.",
            "One species, planar geometry, equal diffusion coefficients for the oxidised "
            "and reduced forms, no supporting-electrolyte migration and no convection. A "
            "microelectrode's radial diffusion, a rotating disc's convection and a "
            "partially blocked electrode's overlapping microscopic diffusion fields all "
            "need two dimensions and are outside this.",
            "No adsorption of either form on the electrode and no coupled homogeneous "
            "chemistry (no EC, CE or catalytic mechanism).",
            "FORWARD SWEEP ONLY. The observable is a peak current, not a peak separation: "
            "there is no reversal segment, so nothing here reports the 59/n mV anodic-to-"
            "cathodic separation that a cyclic voltammogram would.",
            "The Butler-Volmer surface condition is an IMPLICIT Robin row, solved "
            "simultaneously with the interior. It has to be: an earlier version evaluated "
            "the first interior node at the previous time level, and the resulting lag error "
            "was of order dt/dx, which on this ladder (nt = 5 nx) contains no nx at all, so "
            "the refinement ladder could not see it. It showed up instead as a dependence of "
            "the answer on the DOMAIN SPAN -- +1.7e-4 at 4 diffusion lengths falling to "
            "-1.5e-5 at 20 -- while the published interval shrank fourfold across the same "
            "ladder and said nothing about it. The `the_closed_form_limit_is_reproduced` gate "
            "is what caught it. The Robin form removed it: the same scan now spans 3e-5 "
            "instead of 1.9e-4.",
            "The far field is a Dirichlet condition at bulk concentration, which is the "
            "only tractable statement of `semi-infinite` on a finite mesh and is also why "
            "truncating the domain biases the current HIGH rather than merely blurring it. "
            "`domain_span_in_diffusion_lengths` is allowed down to 0.1 so that the "
            "semi-infinite gate can be made to fail on demand; at 0.5 the Randles-Sevcik "
            "coefficient comes out 0.482088 instead of 0.4463, and refining the mesh there "
            "shrinks the refinement ladder without moving the 8 % bias at all.",
        ],
        "params": {
            "boundary_condition_code": ("-", 1, 0, 3, 0, 3,
                                        "0 = potential step to a fully driving potential "
                                        "(chronoamperometry; the exact answer is Cottrell), "
                                        "1 = Nernstian reversible linear sweep (the exact "
                                        "peak is Randles-Sevcik), 2 = Butler-Volmer "
                                        "quasi-reversible linear sweep (no closed form; the "
                                        "testable content is the reversible-to-irreversible "
                                        "transition), 3 = Butler-Volmer step held at a "
                                        "FINITE overpotential, which must collapse onto "
                                        "Cottrell once its own dimensionless rate "
                                        "k_f sqrt(t/D) is large and fall below it when it is "
                                        "not. Mode 0 assumes the step is fully driving; only "
                                        "mode 3 can tell you whether the step you chose "
                                        "actually is"),
            "diffusion_coefficient_m2_per_s": ("m^2/s", 1.0e-9, 1e-14, 1e-6, 1e-11, 1e-8,
                                               "diffusion coefficient of the electroactive "
                                               "species; 1e-9 is the aqueous small-ion "
                                               "order and the value both prototype and "
                                               "textbook worked examples use"),
            "bulk_concentration_mol_per_m3": ("mol/m^3", 1.0, 1e-6, 1e5, 1e-3, 1e3,
                                              "bulk concentration of the oxidised form; "
                                              "1 mol/m^3 = 1 mM"),
            "electrode_area_m2": ("m^2", 1.0e-4, 1e-12, 1.0, 1e-8, 1e-2,
                                  "geometric electrode area; 1e-4 m^2 = 1 cm^2. The current "
                                  "is strictly proportional to this, so a blocked-electrode "
                                  "signal is expressed by lowering it"),
            "electrons_transferred": ("-", 1, 1, 4, 1, 2, "n, electrons per redox event"),
            "temperature_K": ("K", 298.15, 253.0, 373.0, 288.0, 313.0,
                              "electrolyte temperature; it enters only through RT/nF, which "
                              "sets both the wave position and the wave width"),
            "scan_rate_V_per_s": ("V/s", 0.1, 1e-5, 1000.0, 0.005, 1.0,
                                  "linear potential sweep rate; ignored by the "
                                  "potential-step mode. The faradaic peak grows as its "
                                  "square root while double-layer charging grows linearly, "
                                  "so the two do not scale together"),
            "initial_potential_V": ("V", 0.3, -2.0, 2.0, -1.0, 1.0,
                                    "sweep start potential. It must be POSITIVE of the "
                                    "final potential -- this engine solves a reduction -- "
                                    "and far enough above E0' that the wave starts from a "
                                    "flat baseline"),
            "final_potential_V": ("V", -0.3, -2.0, 2.0, -1.0, 1.0,
                                  "sweep end potential; the sweep does not reverse"),
            "formal_potential_V": ("V", 0.0, -2.0, 2.0, -1.0, 1.0,
                                   "E0' of the couple, on the same reference as the sweep "
                                   "limits"),
            "standard_rate_constant_m_per_s": ("m/s", 1.0, 1e-12, 1e3, 1e-7, 10.0,
                                               "k0, the heterogeneous standard rate "
                                               "constant. Used only by the Butler-Volmer "
                                               "mode. The regime is set by the "
                                               "Matsuda-Ayabe number k0/sqrt(D n F v / R T): "
                                               "above about 15 the wave is reversible, below "
                                               "1e-2 totally irreversible"),
            "transfer_coefficient": ("-", 0.5, 0.05, 0.95, 0.3, 0.7,
                                     "alpha, the Butler-Volmer symmetry factor"),
            "sampling_time_s": ("s", 1.0, 1e-5, 1e4, 1e-3, 100.0,
                                "step duration and current-sampling time; used only by the "
                                "two potential-step modes"),
            "step_potential_V": ("V", -0.3, -2.0, 2.0, -1.0, 1.0,
                                 "the potential the electrode is HELD at in the "
                                 "Butler-Volmer step mode (code 3). Used by that mode only: "
                                 "code 0 imposes a fully driving step by construction and "
                                 "ignores this, which is exactly why code 3 exists. The "
                                 "overpotential is this minus the formal potential, and it "
                                 "enters the kinetics exponentially"),
            "domain_span_in_diffusion_lengths": ("-", 8.0, 0.1, 100.0, 6.0, 30.0,
                                                 "x_max expressed as a multiple of "
                                                 "sqrt(D t_total). This is the knob the "
                                                 "semi-infinite gate tests, and it is "
                                                 "deliberately allowed far below the safe "
                                                 "value so that the gate can fail: at 0.5 "
                                                 "the far-field Dirichlet wall sits inside "
                                                 "the diffusion layer, resupplies the "
                                                 "electrode, and inflates the "
                                                 "Randles-Sevcik coefficient by 8.0 % while "
                                                 "the refinement ladder gets TIGHTER. Six "
                                                 "is the floor the gate enforces"),
            "space_nodes": ("-", 600, 50, 2400, 200, 1200,
                            "nodes on the coarsest ladder rung; the ladder doubles the node "
                            "count and the timestep count twice more, so the reported value "
                            "comes from 4x this. Refining this does NOT fix a truncated "
                            "domain, which is the whole point of the semi-infinite gate"),
        },
        "observable": ("peak_faradaic_current_A", "A"),
    },
    # ------------------------------- water self-diffusion in hydrated Nafion (independent-seed spread as the uncertainty)
    "nafion_water_diffusion": {
        "title": "Water mean-square displacement at a declared lag in hydrated Na+-form "
                 "Nafion by all-atom molecular dynamics, with the uncertainty taken from "
                 "independent seeds",
        "domain": "membrane_water_transport",
        "interpreter": UMA_PYTHON,
        "worker": str(WORKERS / "nafion_water_diffusion.py"),
        "library": "openmm",
        "scope": (
            "The ensemble mean-square displacement of water oxygens at a DECLARED LAG TIME, "
            "inside a hydrated Nafion box at a declared hydration level lambda (water "
            "molecules per sulfonate) and temperature, from an all-atom MD trajectory. The "
            "observable is a displacement over a stated time, read straight off the "
            "multiple-origin MSD curve: nothing is fitted, nothing is extrapolated, and "
            "NOTHING IS ASSERTED ABOUT THE TRANSPORT REGIME. It is monotone in water "
            "mobility, which is what a ranking decision needs. An apparent diffusivity "
            "MSD/6t IS published, as a clearly-named secondary in the diagnostics together "
            "with the log-log MSD slope that says whether it may be read as a self-diffusion "
            "coefficient at all. Two application studies in this lane sit on a PEM "
            "membrane and neither models the water in it: `pemwe_mea_membrane_ptl` declares "
            "the membrane's proton conductivity as a single number and flags that it has no "
            "hydration model, and `pem_mea_cathode_gdl` is dry by construction. "
            "`openpnm_transport` cannot fill that hole -- a pore network takes a diffusivity "
            "as an INPUT. This engine measures water mobility directly, at molecular scale, "
            "and its uncertainty "
            "is the spread across independent seeds: independent in the PACKING of the box "
            "as well as in the thermostat, so the interval contains configurational sampling "
            "and not only thermal noise. The force field needed no hand-written parameters: "
            "parmchk2 on the oligomer emits an empty frcmod, which every run re-checks and "
            "gates on."
        ),
        "exclusions": [
            "THIS IS NOT A PROTON CONDUCTIVITY AND NONE CAN BE READ OFF IT. Proton transport "
            "in Nafion is roughly half structural -- Grotthuss hopping, the proton relayed "
            "along a hydrogen-bond chain by making and breaking O-H bonds. A classical force "
            "field has fixed bonds and fixed charges, so there is no chemistry in it and "
            "there can be no hopping in it. What is measured here is the VEHICULAR motion of "
            "intact water molecules. Substituting it into a Nernst-Einstein expression "
            "produces a number that is the proton conductivity of nothing, and it errs in "
            "the direction that flatters the membrane. The counterion here is Na+, which "
            "does not hop at all, so the run does not even contain the vehicular part of "
            "proton transport.",
            "Na+-FORM Nafion, not the acid form. The acid form needs a classical hydronium, "
            "and no hydronium parameter set ships with AmberTools -- one would have to be "
            "taken from a paper and hand-entered, which is the fabrication this engine "
            "refuses. Na+ has a published, distributed set (Joung & Cheatham, J. Phys. Chem. "
            "B 112 (2008) 9020). The cost is that alkali-form Nafion holds water somewhat "
            "more tightly than acid-form, so the absolute number is an Na+-form number.",
            "The absolute value is NOT gated against PFG-NMR, because TIP3P water diffuses "
            "about 2.3 times faster than real water (about 5.2e-9 against a measured 2.30e-9 "
            "m^2/s at 298 K; Mark & Nilsson, J. Phys. Chem. A 105 (2001) 9954). Every run "
            "therefore also measures BULK TIP3P with the identical machinery and the "
            "benchmark gate is on the confinement ratio D(membrane)/D(bulk), where the water "
            "model's over-mobility cancels. The absolute comparison is published as a "
            "diagnostic. The tolerance on the ratio is a factor of two: this engine ranks "
            "hydration levels, it does not reproduce an absolute measurement.",
            "No morphology beyond the box that is built. The box is 3.3-3.5 nm on a side and "
            "Nafion's ionomer-peak spacing is 4-5 nm, so whatever water clustering appears "
            "is what a box this size can hold. Nothing is claimed about the domain structure "
            "of a real membrane, about crystallinity, or about the effect of processing "
            "history or annealing.",
            "No finite-size correction. A diffusion coefficient measured under periodic "
            "boundary conditions is systematically low by the Yeh-Hummer hydrodynamic term, "
            "and neither the membrane box nor the 512-water bulk reference box is corrected "
            "for it. The bulk leg is deliberately run at a comparable box size so that the "
            "two errors partly cancel in the confinement RATIO the benchmark gate uses, but "
            "the cancellation is not exact and no correction is claimed. The absolute number "
            "is therefore a lower bound on the same force field at infinite box size.",
            "THE PRIMARY OBSERVABLE IS A DISPLACEMENT, NOT A DIFFUSION COEFFICIENT, AND "
            "THE DIFFERENCE IS THE POINT. Calling a number a self-diffusion coefficient "
            "commits you to the Fickian regime, and reaching an MSD log-log slope of 1 in a "
            "hydrated ionomer needs tens of nanoseconds per replica. This engine runs three "
            "replicas of a few nanoseconds, so it reports what it actually measured: the "
            "ensemble mean-square displacement at a stated lag. The log-log slope is "
            "published per replica as a DIAGNOSTIC and never refuses; a slope materially "
            "below 0.90 means the water is still sub-diffusive at that lag, so the apparent "
            "diffusivity in the diagnostics is a LOWER BOUND on the long-time coefficient "
            "and must not be called a self-diffusion coefficient. An earlier version of this "
            "engine made the slope a hard gate, refused every hydration level it was asked "
            "about at a cost of hours per refusal, and taught nothing that the slope printed "
            "beside a displacement does not.",
            "The apparent diffusivity is a DIAGNOSTIC SECONDARY and is the only quantity "
            "with a literature counterpart, so it is what the PFG-NMR benchmark gate "
            "compares -- the primary observable, a displacement at a lag, has no published "
            "equivalent. That is stated in the record rather than left implicit.",
            "SUPERSEDED NOTE, kept because the reasoning still applies to the diagnostic: The Fickian gate accepts an ENSEMBLE log-log MSD slope of 0.85 or better, not 1.00, because reaching 1.00 in a hydrated ionomer needs tens of nanoseconds per replica and this engine runs three. A slope of about 0.86 means the fitted window is still mildly sub-diffusive, so MSD/6t over it UNDERSTATES the long-time coefficient. Every value this engine publishes is therefore a lower bound on the true self-diffusion coefficient of the same force field, and it is labelled as one: the gate prints the ensemble slope and its margin over 0.85 in its own detail text so a reader can see how far from Fickian the window was. Ranking hydration levels and a factor-of-two comparison with PFG-NMR are what this supports; a converged absolute coefficient is not.",
            "SELF-diffusion, not the Fickian transport coefficient. The MSD slope and the "
            "coefficient that drives a concentration gradient differ by a thermodynamic "
            "factor this engine does not compute, and published water-in-Nafion values for "
            "the two differ by orders of magnitude (NMR self-diffusion ~1e-6 cm^2/s, water "
            "uptake ~1e-8 cm^2/s). Do not feed this number to a permeation model as though "
            "it were a Fickian diffusivity.",
            "No membrane mechanics, no swelling stress, no water uptake isotherm and no "
            "electro-osmotic drag. Lambda is a DECLARED input here, not something solved "
            "for: the engine does not predict how much water the membrane takes up at a "
            "given activity, only how fast the water moves once it is there.",
            "Two temperatures only, 303 K and 353 K, because those are the two that were "
            "run. The engine will accept anything in its declared bounds, and the "
            "PFG-NMR benchmark gate abstains outside 303 +- 6 K, but no temperature "
            "dependence and no activation energy is claimed from two points.",
            "Apple's OpenCL exposes no FP64, so mixed and double precision are both refused "
            "by this hardware and only single is available -- the same constraint "
            "`openmm_solvation` runs under. For a transport coefficient taken as a slope "
            "over 10^5 stochastic steps this matters much less than it does for an "
            "alchemical free energy, but the seed spread does not contain arithmetic error "
            "and the warning gate says so.",
            "GAFF2 perfluoroalkyl parameters are known-poor and are being actively re-fitted "
            "in the literature. The published interval is a SEED SPREAD and does not contain "
            "force-field error, which is the larger term; the confinement-ratio gate against "
            "PFG-NMR is what tests that.",
        ],
        "params": {
            "hydration_lambda": ("H2O/SO3-", 12.0, 1.0, 22.0, 2.0, 20.0,
                                 "water molecules per sulfonate. The soft window is a "
                                 "MODEL-VALIDITY window, not a benchmark window: a "
                                 "fixed-lambda periodic box describes a membrane from a "
                                 "couple of waters per sulfonate up to the roughly 20 that "
                                 "Nafion 117 reaches in liquid water. Whether a PFG-NMR "
                                 "comparison is available is a separate question and is "
                                 "handled by the benchmark gate, which abstains outside the "
                                 "2-14 range the anchor covers (Zawodzinski et al., "
                                 "J. Phys. Chem. 95 (1991) 6040) rather than by narrowing "
                                 "the domain. Below about 5-6 the aqueous phase in "
                                 "Nafion is below its percolation threshold and water motion "
                                 "is strongly sub-diffusive, so the FICKIAN GATE is expected "
                                 "to refuse a short trajectory there -- that is the gate "
                                 "working, not a defect. Above 22 the membrane is a swollen "
                                 "gel and a fixed-lambda box stops describing it"),
            "temperature_K": ("K", 353.15, 273.16, 373.0, 298.0, 358.0,
                              "membrane temperature. 353.15 K is the default for two "
                              "reasons: it is the 80 C operating point both PEM studies in "
                              "this lane declare, and water moves roughly threefold faster "
                              "there than at 30 C, so a given lag is reached in about a "
                              "third of the wall clock. RUNNING HOT IS STANDARD PRACTICE "
                              "HERE, NOT A SHORTCUT. The PFG-NMR anchor is at 303 K and the "
                              "benchmark gate compares the CONFINEMENT RATIO rather than "
                              "either diffusivity, because the ratio is far less "
                              "temperature-sensitive than the coefficients it is built from; "
                              "that approximation is declared in the gate's own detail and "
                              "is one of the reasons its tolerance is a factor of two. Hard "
                              "bounds are the liquid range of TIP3P at 1 bar"),
            "seed_count": ("-", 3, 1, 8, 3, 5,
                           "number of INDEPENDENT replicas. Each seed drives the packing "
                           "rotations and translations, the Langevin thermostat and the "
                           "Monte Carlo barostat, so replicas differ in configuration and "
                           "not only in noise history -- which is what makes the published "
                           "interval a configurational one. One seed is allowed only so "
                           "that the `seed_spread_is_an_interval` gate can be made to fail "
                           "on demand; it cannot produce a measured uncertainty and the "
                           "engine says so rather than inventing one. Cost is LINEAR in "
                           "this and it is the dominant cost of the engine: about 40-60 "
                           "minutes of wall clock per seed at the defaults on this "
                           "machine's GPU, measured"),
            "production_ps": ("ps", 1200.0, 100.0, 12000.0, 600.0, 6000.0,
                              "constant-volume trajectory per seed from which the MSD is "
                              "taken. The Fickian fit window ends at HALF of this, because "
                              "beyond that a multiple-origin MSD has too few independent "
                              "origins left and its tail biases the slope. Shortening this "
                              "is the direct way to make the Fickian gate refuse, and the "
                              "soft floor of 1000 ps is MEASURED: at lambda = 12 and 353 K "
                              "an 800 ps trajectory has a log-log slope of 0.68 over every "
                              "window inside it and is refused, while 3000 ps reaches 0.92 "
                              "over [750, 1500] ps. This is the parameter that decides "
                              "whether this engine can answer at all, and it costs about "
                              "twenty minutes of wall clock per nanosecond per seed"),
            "equilibration_ps": ("ps", 800.0, 50.0, 4000.0, 200.0, 1600.0,
                                 "constant-pressure equilibration at the production state, "
                                 "after the anneal. This is the window the equilibration "
                                 "gate is measured on, and all three of its criteria: the "
                                 "relative density drift over the second half of it must be "
                                 "under 2.5 %, that drift must not be statistically "
                                 "SIGNIFICANT (|t| <= 3), and the water must walk more than "
                                 "0.60 nm across the whole window. Shortening this is the "
                                 "direct way to make that gate refuse. The t criterion is "
                                 "the one that separates: measured on three replicas each, "
                                 "an equilibrated lambda = 12 box at 353 K gives "
                                 "t = 1.33/2.28/2.11 at 0.87-1.01 % drift, while a lambda = "
                                 "6 replica that was genuinely still compressing gives "
                                 "t = 5.64 at 2.02 %"),
            "compression_ps": ("ps", 400.0, 50.0, 2000.0, 200.0, 1000.0,
                               "high-temperature high-pressure compression, at 600 K and "
                               "500 bar, which is what takes the packed box from roughly "
                               "half density to polymer density. A perfluorinated backbone "
                               "is stiff: at 353 K and 1 bar a box packed at half density "
                               "was MEASURED not to reach polymer density in any affordable "
                               "time, which is why this stage exists. The cooling ramp that "
                               "follows is half of this"),
            "chain_count": ("-", 32, 8, 64, 16, 48,
                            "Nafion oligomers in the box, one sulfonate and one Na+ each. "
                            "32 gives a 3.3-3.5 nm cube, so the 1.0 nm nonbonded cutoff "
                            "sits comfortably inside the minimum image. Below 16 the box "
                            "is too small for a 1.0 nm cutoff and the water statistics get "
                            "thin; above 48 the cost stops being affordable"),
            "msd_fit_start_ps": ("ps", 250.0, 2.0, 3000.0, 100.0, 1500.0,
                                 "lower edge of the Fickian fit window. Short-time water "
                                 "motion inside a hydration cage is sub-diffusive, so a "
                                 "window that starts too early has a log-log slope well "
                                 "below 1 and the Fickian gate refuses; a window that "
                                 "starts too late has too few points and the same gate "
                                 "refuses on R^2. It must be below half of production_ps or "
                                 "the run abstains before dispatch. 750 ps is the MEASURED "
                                 "optimum at lambda = 12 and 353 K on a 3000 ps trajectory: "
                                 "the five windows 250-500, 375-750, 500-1000, 750-1500 and "
                                 "1000-2000 ps give log-log slopes 0.857, 0.870, 0.897, "
                                 "0.923 and 0.897, and linear-fit R^2 above 0.9997 on ALL "
                                 "FIVE. Goodness of linear fit cannot tell them apart and "
                                 "the log-log slope can, which is why the SLOPE, not R^2, "
                                 "is what labels the number"),
            "msd_lag_ps": ("ps", 500.0, 5.0, 6000.0, 100.0, 2000.0,
                           "THE LAG THE PRIMARY OBSERVABLE IS REPORTED AT. The observable is "
                           "the ensemble mean-square displacement of water oxygens at this "
                           "lag, read off the multiple-origin MSD curve with no fit, so this "
                           "parameter DEFINES the quantity rather than approximating "
                           "anything. It must stay below half of production_ps, because a "
                           "multiple-origin MSD is only defined out to half the trajectory "
                           "and beyond that has too few independent origins to mean "
                           "anything; the run abstains before dispatch otherwise. A longer "
                           "lag is a more nearly diffusive quantity and costs proportionally "
                           "more wall clock; 500 ps at 353 K is what was measured to be "
                           "affordable at three replicas"),
        },
        "observable": ("water_msd_at_lag_angstrom2", "A^2"),
    },
    'schottky_contact_transport': {
        'title': 'Metal/n-semiconductor Schottky contact: specific contact resistivity from the Tsu-Esaki tunnelling integral over a WKB depletion barrier',
        'domain': 'semiconductor_device',
        'interpreter': LANE_PYTHON,
        'worker': str(WORKERS / 'schottky_contact_transport.py'),
        'library': 'none; from-scratch WKB and Tsu-Esaki quadrature on numpy and scipy',
        'scope': 'A one-dimensional metal/n-type-semiconductor Schottky contact at zero bias, with the bulk Fermi level solved self-consistently from the normalised Fermi-Dirac integral F_{1/2} against incomplete donor ionisation, the barrier taken as the depletion-approximation parabola U(x) = -q xi + q(V_bi - V)(1 - x/W)^2, the transmission taken as the closed-form WKB action through that parabola -ln T = (q V_bi/E_00) h(a) with h(a) = sqrt(1-a^2) - a^2 arccosh(1/a), and the current taken as the transverse-momentum-integrated Tsu-Esaki integral. The published observable is 1/(dJ/dV) at zero bias in ohm cm^2, checked against the exact Richardson thermionic-emission closed form in the low-doping high-temperature limit and against the Padovani-Stratton field-emission asymptote in the degenerate limit, with E_00 itself cross-checked against a second derivation of it from the depletion field.',
        "exclusions": [
            'The barrier height is an INPUT and is not predicted. There is no Schottky-Mott relation and no charge-neutrality-level pinning branch in this version, because pinning needs a metal work function and a pinning factor S together -- a two-parameter relation whose cross-parameter gate belongs in cross_parameter_gates() in src/lane.py. See DEFERRED_SHARED_FILE_EDITS below.',
            'One carrier. The semiconductor is n-type throughout, there is no hole current, no minority-carrier injection and no recombination in the depletion region, so a barrier approaching the band gap is refused rather than approximated.',
            'The depletion approximation, which means an abrupt edge at x = W and no free carriers inside it. There is no self-consistent Poisson solution, no quantum confinement of the accumulated electrons at the interface, and no Debye tail; `devsim_moscap` is the engine that solves Poisson, in a different geometry.',
            'The WKB action is the standard one-dimensional Gamow exponent with no prefactor and no transverse-momentum-dependent barrier: transverse energy is integrated out of the supply function but the transmission is evaluated at the longitudinal energy alone, and there is no quantum reflection above the barrier top, where T is taken as exactly one.',
            'Both the Richardson mass that sets A* and the tunnelling mass that sets E_00 are tabulated constants read from a shelf, not computed from a band structure. They are different masses in different places and the engine publishes A* and E_00 separately so a caller can see how much of the answer is theirs. The 4H-SiC tunnelling mass is the least certain entry in that table.',
            'No interface states, no interfacial oxide, no barrier-height inhomogeneity and no series spreading resistance. A measured contact whose rho_c is dominated by a patchy barrier or by an unintentional interlayer is outside what this can be asked.',
            'Zero-bias resistivity, not a full I-V fit. The rectification ratio is published as a secondary at one caller-named bias, clamped to 0.8 V_bi because at flat band the depletion barrier this integrates has no width left, and no ideality factor is extracted.',
            'No band-gap narrowing and no impurity-band conduction, so the heavy-degeneracy ceiling is a refusal and not a correction. The depletion charge and E_00 both use the IONISED donor density, which under freeze-out is lower in the bulk than inside the depletion region; that approximation is why freeze-out is gated rather than modelled.',
            'Donor ionisation uses the Pearson-Bardeen narrowing E_ion(N) = E_ion(0)[1 - (N/N_Mott)^(1/3)] with full ionisation asserted above N_Mott, and that assertion puts a STEP in N_d^+/N_d at N_Mott: 0.83 just below it, 1.00 just above, for silicon. The step is a real discontinuity in the model and is not smoothed. It is there because the alternative -- a fixed donor level -- is not a smoother approximation but a wrong one: it reports a degenerate 1e19 cm^-3 silicon contact as two thirds frozen out at 300 K, which took the field-emission probes out of the degenerate regime and failed two of the four reference gates.',
            "The Richardson gate is the only gate that sees the absolute prefactor 4 pi q^3 m*/h^3 at all -- the Padovani-Stratton gates share that prefactor with the engine, so it cancels out of them -- but it does NOT test the shelf number behind it. Its closed form takes A* from the same shelf entry m_richardson = 0.93 that the engine's prefactor uses, so what it confronts is the reduction of the Tsu-Esaki quadrature to the Boltzmann closed form plus the consistency of two spellings of one prefactor. A mutation substituting the density-of-states mass for the Richardson mass inside the engine moves rho_c by 17 % and is caught by this gate and by nothing else; a WRONG SHELF VALUE of m_richardson would be caught by nothing. An earlier version of this line said 'only the Richardson gate tests the absolute prefactor', which overstated what it does, and is corrected here.",
            "NO GATE CONSTRAINS THE ABSOLUTE SCALE OF E_00, i.e. of the tunnelling mass. The two Padovani-Stratton gates build their reference out of the engine's own E_00 -- it appears both in T_F = exp(-(V_bi/E_00) h(a_F)) and in E_t = E_00/arccosh(1/a_F) -- so a scale error propagates into both sides and cancels: they confront the SHAPE of T(E), not the SCALE of the tunnelling energy. The gate `the_tunnelling_energy_scale_agrees_with_the_depletion_field` was added to close the part of this that is a code error: it re-derives E_00 from the depletion field as (hbar/2) E_max sqrt(q/(2 m_t V_bi)), which is algebraically identical but shares no line with the engine's (q hbar/2) sqrt(N_d^+/(m_t eps)), and it fires on a 1.3x mutation of E_00 (worth a factor 8.37 in rho_c: 6.184817e-05 instead of 5.175893e-04 ohm cm^2; before this gate existed that mutation passed 16 of 16 applicable gates with the verdict `supported`, and it now returns `inconclusive` with escalation_required = True). What remains ungated, and cannot be gated from inside this engine, is the tunnelling MASS: m_tunnel enters both spellings from the same shelf entry, so a wrong value -- or the caller's tunnelling_mass_override -- moves reference and value together. MEASURED: m_tunnel = 5.0 m0 takes the reference case from 5.175893e-04 to 3.5561 ohm cm^2, four orders of magnitude, with every applicable gate passing; a 30 % error in m_tunnel (published silicon values disagree by about that much) is worth roughly a factor 8 in rho_c. No independent route exists -- E_00 is DEFINED by that mass and this lane holds no measured rho_c to confront -- so this is a documented hole and not a gated quantity. The override exists precisely so the reader owns it.",
            'The gate `the_supply_function_quadrature_matches_its_closed_form` is routed through `_wire.reference_gate`, whose `below_reference_precision` branch passes any disagreement at or below 1e-4 relative without asking the refinement ladder anything. An independent reviewer injected a 1e-5 relative error into the T = 1 quadrature and the gate passed; a 50 % error fails it. Read that gate as a check at the 1e-4 level, not at the 1e-12 level the quadrature actually reaches. The fix belongs in a shared file this engine may not touch; see SHARED_FILE_EDITS.',
            'The published interval is the discretization spread of the sub-barrier energy quadrature and is therefore very small -- eight to nine orders below the value. It is NOT an accuracy claim about rho_c. The sensitivity to the input barrier height, which on a typical silicon case is a factor of two for +/- 20 meV, is published as the secondary `rho_c_sensitivity_to_barrier_height_factor` and is what a device engineer should read as the real bar.',
        ],
        "params": {
            'semiconductor_code': ('-', 0, 0, 4, 0, 4, 'shelf semiconductor: 0=n-Si, 1=n-GaAs, 2=n-Ge, 3=n-In0.53Ga0.47As, 4=n-4H-SiC. Each carries a permittivity, a density-of-states mass for N_c, a tunnelling mass for E_00, the effective mass that reproduces the accepted Richardson constant, the band gap and a donor ionisation energy'),
            'barrier_height_eV': ('eV', 0.6, 0.02, 3.0, 0.15, 1.2, "zero-field barrier height measured from the metal Fermi level to the semiconductor conduction band edge at the interface. An input, not a prediction; the hard ceiling is the widest gap on the shelf and the engine separately refuses a barrier at or above the chosen material's own gap"),
            'donor_density_cm3': ('1/cm^3', 1e+19, 10000000000000.0, 5e+21, 1000000000000000.0, 1e+21, 'nominal donor density. The engine ionises it against the donor level and uses N_d^+ for both the depletion charge and E_00'),
            'temperature_K': ('K', 300.0, 20.0, 800.0, 150.0, 600.0, 'contact temperature. The lower hard bound is where the Fermi-integral inverter and the freeze-out solve still bracket; the soft floor is where silicon donor freeze-out starts to dominate the answer'),
            'statistics_code': ('-', 0, 0, 1, 0, 1, 'bulk carrier statistics: 0=full Fermi-Dirac F_{1/2} (the default and the only one honest at high doping), 1=Boltzmann. Setting 1 in a degenerate bulk is refused by an envelope gate rather than silently accepted'),
            'image_force_code': ('-', 0, 0, 1, 0, 1, '0=no Schottky-effect lowering (the reference conventions are defined without it), 1=lower the barrier by sqrt(q E_max/4 pi eps) self-consistently with the field. The lowering is computed and gated either way'),
            'tunnelling_mass_override': ('-', 0.0, 0.0, 5.0, 0.0, 2.0, 'tunnelling effective mass in units of m0, overriding the shelf value in E_00 only; 0 means use the shelf. It is the single largest lever on the tunnelling exponent and no source agrees on it, so it is exposed rather than buried'),
            'energy_grid_points': ('-', 1201, 101, 200001, 401, 40001, 'finest rung of the sub-barrier energy ladder; the two coarser rungs are this divided by two and by four, so the ladder measures the convergence of the grid actually used rather than of a grid nobody chose'),
            'rectification_test_voltage_V': ('V', 0.5, 0.01, 5.0, 0.05, 2.0, 'bias at which the forward/reverse rectification ratio is reported. Clamped internally to 0.8 V_bi, and the clamp is stated in the gate detail'),
            'finite_difference_voltage_V': ('V', 0.001, 1e-09, 0.1, 1e-05, 0.01, 'half-step of the central difference of the full bias-dependent current that the analytic zero-bias conductance is checked against. Too small and it is floating-point noise, too large and it measures curvature'),
            'epilayer_thickness_um': ('um', 2.0, 0.01, 1000.0, 0.1, 500.0, "thickness of the doped layer the depletion region has to fit inside; a fully depleted layer has no neutral bulk for the barrier's boundary condition to terminate on"),
            'barrier_sensitivity_eV': ('eV', 0.02, 0.0001, 0.5, 0.005, 0.1, 'half-width of the barrier-height perturbation behind the monotonicity gate and the published sensitivity secondary. 20 meV is the scale on which reported barrier heights for one metal/semiconductor pair disagree'),
            'min_ionised_donor_fraction': ('-', 0.5, 0.0, 1.0, 0.2, 1.0, 'floor on N_d^+/N_d below which the run is refused as frozen out. Judgement: at 0.5 the ionised doping is within a factor two of the nominal one'),
            'max_reduced_fermi_level': ('-', 4.0, -20.0, 30.0, 0.0, 10.0, 'ceiling on eta = (E_F - E_c)/kT above which the run is refused as too degenerate for a rigid parabolic single band. 4 is roughly 4e20 cm^-3 in silicon at 300 K, above which band-gap narrowing this engine does not have becomes the leading term'),
            'grid_convergence_tolerance': ('-', 0.001, 1e-12, 1.0, 1e-08, 0.01, 'relative move of rho_c across the last ladder step above which the energy grid is declared unconverged'),
            'conductance_consistency_tolerance': ('-', 0.001, 1e-12, 1.0, 1e-08, 0.01, 'relative agreement demanded between the analytic zero-bias conductance and a central difference of the full Tsu-Esaki current; the two share no code path'),
            'wkb_closed_form_tolerance': ('-', 1e-10, 1e-16, 1.0, 1e-14, 1e-06, 'relative agreement demanded between the closed-form WKB action h(a) and an independent 64-node quadrature of the same integral; the from-scratch pair reaches 7.1e-16, worst over eleven values of a'),
            'thermionic_limit_tolerance': ('-', 0.2, 0.001, 10.0, 0.05, 1.0, 'fractional agreement demanded against the exact Richardson closed form on the low-doping high-temperature probe, where the measured deviation is 7.19 % and matches, to the digit, the 7.19 % of the conductance that is sub-barrier there'),
            'field_emission_tolerance_factor': ('-', 2.0, 1.0, 100.0, 1.2, 10.0, 'multiplicative agreement demanded against the Padovani-Stratton field-emission asymptote on the degenerate probe (N_d = 1e20 cm^-3, T = 150 K, E_00/kT = 9.63), where the measured factor is 1.426'),
            'yu_tolerance_factor': ('-', 3.0, 1.0, 100.0, 1.5, 20.0, "multiplicative agreement demanded against the Padovani-Stratton tunnelling closed form at three doping points (6e19, 1e20, 2e20 cm^-3 at 300 K), where the measured factors are 2.066, 1.085 and 1.338. The gate it controls was renamed after review from yu_1970_tunnelling_law_at_three_doping_points to padovani_stratton_tunnelling_law_at_three_doping_points, because the reference is that closed form and not Yu's published figure; this KEY keeps its historical spelling so that stored requests do not change meaning"),
            'e00_field_consistency_tolerance': ('-', 1e-12, 1e-16, 1.0, 1e-14, 1e-06, 'relative agreement demanded between E_00 = (q hbar/2) sqrt(N_d^+/(m_t eps)) as the engine computes it and E_00 = (hbar/2) E_max sqrt(q/(2 m_t V_bi)) re-derived from the depletion field, which is the same number by an identity but shares no line of code. Added after review: it is the only gate that can see a SCALE error in the tunnelling energy, since the Padovani-Stratton references contain E_00 on both sides and cancel it. Measured agreement is 0.0 on the reference case and 4.1e-16 worst over 540 material/doping/temperature/barrier/image-force combinations; a 1.3x error in E_00 shows up as 2.308e-01, and at N_d = 6e18 cm^-3 the residual 2.27e-16 fails a tolerance of 1e-16, so the knob bites'),
            'boltzmann_limit_tolerance_eV': ('eV', 0.001, 1e-09, 1.0, 1e-06, 0.01, 'agreement demanded between the inverted Fermi-Dirac xi and its analytic Boltzmann limit at n/N_c = 1e-4, where the measured deviation is 9.14e-07 eV; the same inverter at n/N_c = 1 deviates by 9.0e-03 eV, which is what makes the gate failable'),
        },
        'observable': ('specific_contact_resistivity_ohm_cm2', 'ohm*cm^2'),
    },
    'mie_coated_sphere': {
        'title': 'Exact Aden-Kerker series for a coated (core-shell) sphere: extinction resonance position against four closed-form limits',
        'domain': 'electromagnetics',
        'interpreter': LANE_PYTHON,
        'worker': str(WORKERS / 'mie_coated_sphere.py'),
        'library': 'none; from-scratch Aden-Kerker series on scipy Bessel functions, with the Rakic Drude-Lorentz permittivity on the shelf',
        'scope': "Scattering, absorption and extinction efficiencies of ONE concentric two-layer sphere -- core radius a of one material, shell out to radius b of another -- in an unbounded non-absorbing host, from the exact Aden-Kerker coated-sphere coefficients as written in Bohren & Huffman eq. 8.2, evaluated on scipy Bessel functions through psi_n(z) = z j_n(z) and chi_n(z) = -z y_n(z) over a wavelength grid. The published observable is the wavelength of the extinction maximum, which is what a UV-vis extinction spectrum of a colloid reads; the linewidth is a secondary. Gold and silver are the Rakic Drude-Lorentz fits shelved in workers/_mie_coated_permittivity_rakic.csv, copied out of the lane's own meep/materials.py and checked back against it to 8.6e-16 (gold) and 1.5e-15 (silver) relative over 250-2000 nm, so this engine and `meep_lspr_cylinder` cannot disagree about the material. There is no discretized solver here: the engine IS the exact solution, so its references are statements the closed form must satisfy about itself. All four are measured on the run itself, and these are the values the default silica-core gold-shell geometry actually returns: collapse of the two-layer recursion onto an independently coded one-layer Mie series, 1.144e-16; Q_sca recomputed as the Gauss-Legendre angular integral of |S1|^2 + |S2|^2, 3.763e-16 relative; the lossless optical theorem Q_ext = Q_sca, 1.420e-13; and convergence onto the coated-sphere dipole closed form of Bohren & Huffman eq. 5.34 in the small-size limit, a peak gap of 0.0231 nm at 2 nm outer diameter (0.0183 nm on solid gold at 40 nm, 0.0446 nm on solid silver) with the on-resonance spectra agreeing to 8.1e-4 relative. The published observable is 680.3584306219055 nm at that geometry, with a half-width of 0.00066158388040094 nm. The published interval is the joint multipole-order and wavelength-grid truncation ladder (161 -> 321 points, order 1x -> 2x; the grid term is 0.00051 nm and the multipole term is exactly 0 at the default margin of 12), widened onto a grid-free Brent maximum of the same analytic series at 680.3592482080488 nm. The `*_at_peak` secondaries -- Q_ext, Q_sca, Q_abs, the albedo and the cross section -- are the exact series RE-EVALUATED at the published peak wavelength, which is the parabolic interpolant of the grid maximum and lies 0.67 nm from the nearest grid point at the default geometry; an earlier version of this engine published the grid-point values under those names and was wrong by 2.1e-04 relative on Q_ext, 2.3e-03 on Q_sca and 2.1e-03 on the albedo. Both columns are now in `diagnostics.peak_evaluation`. No secondary carries an interval and no gate constrains one: only the peak WAVELENGTH has a refinement ladder.",
        "exclusions": [
            "A SPHERE, not a cylinder and not a rod. The quasi-static resonance condition here is Re(eps) = -2 n_host^2, while `meep_lspr_cylinder` solves an infinite cylinder whose condition is Re(eps) = -n_host^2 and whose resonance therefore sits BLUE of this one. Measured on the same shelved permittivity in water, the sphere root is 512.68 nm for gold and 405.85 nm for silver, and that engine's own docstring puts its cylinder root 43 nm to the blue of each. No number here may be read as a prediction for a cylinder, and none there for a sphere. There is also no aspect-ratio or shape tuning of any kind: the only geometric freedoms are the core diameter and the shell thickness.",
            'TWO CONCENTRIC LAYERS EXACTLY. Not three, not a graded index, not an eccentric core, not a rough or incomplete shell. A real nanoshell synthesised by seeded growth is none of these things, and the offset of an eccentric core splits the resonance in a way this engine cannot represent at all.',
            "ONE PARTICLE in an unbounded host. No dimer, no gap, no array, no substrate and no concentration: nothing here carries the gap-plasmon hot spot a SERS substrate lives on, the image dipole of a particle on glass, or the near-field coupling that shifts an aggregated colloid's spectrum by hundreds of nanometres.",
            'THE PUBLISHED INTERVAL IS A DISCRETIZATION INTERVAL AND IT IS SUB-PICOMETRE. It is the truncation error of the series evaluation and it is not the accuracy of the answer. The model error is three to four orders of magnitude larger and is not measured anywhere in this engine: the Rakic fit is BULK gold and silver, and a shell thinner than the electron mean free path has additional surface-scattering damping that broadens and shifts a real resonance by tens of nanometres. A reader who takes the interval as the error bar on a nanoshell prediction has read the wrong field.',
            'No quantum size effects, no spill-out, no nonlocal or hydrodynamic response, and no chemical interface damping. Below roughly 5 nm of metal a local bulk permittivity is the wrong model and this engine will still return a confident number.',
            'The host is non-absorbing and non-dispersive, and its index is a single real constant. A real aqueous analyte with its own absorption band inside the scan window is outside this.',
            'Far-field cross sections only. There is no near field, no |E|^2 and no |E|^4 SERS surrogate here; `meep_lspr_cylinder` publishes those for its own geometry and publishes them as not converged.',
            'THE psi/chi FORMULATION HAS A MEASURED NUMERICAL CEILING and the hard diameter bounds deliberately reach past it so the guard is exercisable. On solid gold in water at 500 nm the homogeneous-collapse residual runs 1.3e-16 at outer diameter 500 nm, 3.3e-16 at 3000 nm, NaN at 3500 nm and 9.8e-01 at 4000 nm -- exact to round-off out to outer size parameter y ~ 25, then failing outright. A lossless dielectric of the same size is still exact at y = 84, so this is the absorbing shell and not the size. Both failures return `inconclusive` with a named gate rather than a number.',
            'Unpolarised, single-scattering, plane-wave illumination at one wavelength at a time. There is no angular distribution published beyond the internal quadrature check, no polarisation dependence (a sphere has none) and no multiple scattering, so nothing here is a turbid-medium or a radiative-transfer answer.',
            "C_ext = C_sca + C_abs IS NOT CHECKED AND CANNOT BE. Q_abs is defined as Q_ext - Q_sca, there is no independent absorption series in this formulation, and a gate asserting the identity would be arithmetic reporting itself as physics. `absorption_efficiency_is_non_negative` was written as the failable half of that statement and then removed for the same reason, with the measurement on record: probed on solid gold in water at outer diameters 3000 to 6000 nm, the recursion's breakdown produces NaN and the minimum Q_abs at the finite points stayed between +0.42 and +0.55, so no input in this parameter space makes it fail. What is gated instead is the lossless optical theorem (the sign convention), the recursion's finiteness (the failure the breakdown really produces), and Im(eps) >= 0 over the window -- whose named failing input is the shelf itself, verified by mutation.",
            "THE PUBLISHED PEAK IS THE COARSER OF THE TWO NUMBERS THIS ENGINE HOLDS. The observable is the parabolic interpolant of the grid maximum, because the published interval has to be a refinement ladder of the published quantity and a grid-free root has no ladder of its own. The engine ALSO computes a bounded Brent maximum of the same analytic series on every interior run, grid-free to 1e-10 um, and uses it only to widen the interval. The two differ by 0.00082 nm at the default geometry (3.23 pre-widening ladder half-widths) and by 0.0088 nm on a solid 40 nm gold sphere (5.93 half-widths). Nothing here is unsound -- the published half-width is the widened one and covers the Brent value in both cases -- but the ladder alone understates the distance to the grid-free answer by a factor of three to six, and a reader who wants this engine's best estimate of the extinction maximum should read the secondary `grid_free_peak_wavelength_nm` rather than the observable. `refinement_ladder_is_a_usable_error_estimate` passes at the default geometry only on its reference-precision clause (1.2e-06 relative), not because the ladder brackets the Brent value, which it does not; it is failable and fails at `wavelength_grid_points` = 41 with `wavelength_max_nm` = 1200.",
            "THE SHELVED PERMITTIVITY IS NOT CONSTRAINED BY ANY RUN-TIME GATE, AND IT IS THE LARGEST UNGATED LEVER ON THE OBSERVABLE. Exactly one physical-kind gate exists here, `both_layer_permittivities_are_passive`, and its only failing input is the data file rather than a parameter: no setting of the eighteen parameters can make it fail. It catches the errors that drive Im(eps) negative -- flipping the sign of gold's Drude damping in `_mie_coated_permittivity_rakic.csv` gives Im(eps) = -0.0540555 at 900 nm and `contradicted` -- and it catches nothing else. Measured: a 1 % error in gold's Drude oscillator strength (0.760 -> 0.7676) moves the published peak by 2.75 nm, a 1 % error in the plasma frequency (9.03 -> 9.1203 eV) by 3.95 nm, and a 1 % error in a Lorentz strength by 0.045 nm, and ALL THREE come back `supported` with every gate passing, because each keeps Im(eps) >= 0. Those shifts are 4000 to 6000 times the published interval. The transcription of the six Rakic terms per metal was checked against the lane's own meep/materials.py to 8.6e-16 (gold) and 1.5e-15 (silver) by hand at build time, and that check is NOT re-run by any gate, so the provenance of those twelve numbers is the whole defence. No gate in this engine constrains them.",
            "A sphere past the dipolar size range grows a quadrupole shoulder and 'the' resonance stops being one number. The engine counts the local maxima that reach a quarter of the global maximum and refuses the run as out of envelope when there is more than one, rather than publishing the taller of two peaks as the resonance.",
        ],
        "params": {
            'core_material_code': ('-', 2, 0, 2, 0, 2, '0 = gold, 1 = silver, both the Rakic Drude-Lorentz fits shelved in workers/_mie_coated_permittivity_rakic.csv and checked back against meep.materials to 1.5e-15 relative. 2 = a lossless non-dispersive core of index `core_index`, which is the silica core of the default nanoshell and also the way the optical-theorem and angular-integral gates get exercised on a material that contributes no loss of its own'),
            'shell_material_code': ('-', 0, 0, 2, 0, 2, 'the same encoding for the shell, read only when `shell_thickness_nm` is above zero. A zero-thickness shell is the same sphere as its core, so the shell material is then ignored and the record says so in `geometry_is_effectively_homogeneous`'),
            'core_index': ('-', 1.45, 1.0, 6.0, 1.0, 4.0, 'refractive index of the core when `core_material_code` = 2; 1.45 is fused silica, which is the classic nanoshell core. Ignored for the metals'),
            'shell_index': ('-', 1.45, 1.0, 6.0, 1.0, 4.0, 'refractive index of the shell when `shell_material_code` = 2; 1.45 is the silica coating of a silica-shelled gold colloid. Ignored for the metals'),
            'core_diameter_nm': ('nm', 60.0, 0.5, 5000.0, 5.0, 300.0, 'diameter of the core. The hard ceiling of 5000 nm is ON PURPOSE: the psi/chi recursion breaks down for an absorbing shell past outer size parameter y ~ 25, which for gold in water at 500 nm is an outer diameter near 3500 nm, and a hard bound set below that would make `the_layered_recursion_is_numerically_stable` and `the_coated_recursion_collapses_to_the_homogeneous_sphere_series` unfailable. The soft ceiling of 300 nm is where a single resonance position stops being a meaningful summary of the spectrum'),
            'shell_thickness_nm': ('nm', 10.0, 0.0, 2000.0, 0.0, 100.0, 'thickness of the shell, so the outer diameter is `core_diameter_nm` + 2 x this. Zero is allowed and means a homogeneous sphere of the core material, which is the configuration in which the Frohlich gate applies. Below about 2 nm the bulk permittivity of a metal shell is the wrong model and nothing here says so -- see the exclusions -- which is why the soft floor is at zero rather than pretending a thin shell is refused'),
            'host_refractive_index': ('-', 1.333, 1.0, 2.0, 1.0, 1.8, 'refractive index of the surrounding medium; 1.0 vacuum, 1.333 water, 1.45 fused silica or a concentrated sugar solution. This is the sensing variable, and it enters the resonance condition as -2 n_host^2'),
            'wavelength_min_nm': ('nm', 400.0, 200.0, 3000.0, 300.0, 1500.0, "short-wavelength edge of the scan. The hard floor is 200 nm and not 248 nm ON PURPOSE: the shelved Rakic fits start at 247.97 nm, so this is what lets `dispersion_model_covers_the_shelved_fit_support` be made to fail on demand. A hard floor at the fit's own edge would have made that gate unfailable, and an unfailable gate inflates the passed count without testing anything"),
            'wavelength_max_nm': ('nm', 900.0, 300.0, 6000.0, 400.0, 2500.0, 'long-wavelength edge of the scan. The window has to contain the resonance AND its long-wavelength half width or no linewidth can be measured; both are gated. The ceiling stops short of the red edge of the shelved gold fit (6199.2 nm) so the coverage gate is reachable from the blue side only'),
            'wavelength_grid_points': ('-', 161, 41, 4001, 81, 801, 'points in the base wavelength grid, uniform in wavelength. The ladder recomputes at 2 N - 1 points and then again at doubled multipole order, so this is the coarsest of three rungs and the grid term is the one that dominates the published interval'),
            'multipole_order_margin': ('-', 12, 0, 60, 6, 30, "terms added to Wiscombe's sphere criterion y + 4 y^(1/3). The hard floor is 0 so that `the_series_is_converged_in_multipole_order` can be made to fail: measured on a 400 nm gold sphere in water the doubled-order drift is 2.1e-08 at margin 0, 1.3e-11 at margin 2 and 0 at margin 12, against a default tolerance of 1e-10"),
            'quasistatic_reference_diameter_nm': ('nm', 2.0, 0.05, 20.0, 0.5, 6.0, "outer diameter at which the dipole-limit gate is evaluated, at the run's own core volume fraction and materials. It is not the particle being reported on: it is the size at which the exact series must agree with the closed-form asymptote, and at 20 nm it no longer has to"),
            'dipole_limit_tolerance_nm': ('nm', 1.0, 0.0, 100.0, 0.05, 5.0, 'agreement demanded between the shrunken series peak and the coated-sphere dipole closed form at 2 nm outer diameter. Measured 0.0231 nm at the default silica-core gold-shell geometry, 0.0183 nm on a solid 40 nm gold sphere in water and 0.0446 nm on solid silver -- not zero, as an earlier version of this entry said. Against the default of 1 nm that is roughly forty-fold headroom, so 0.02 nm fails the gate at the default geometry and 0.01 nm fails it on all three, which is how it is exercised'),
            'frohlich_tolerance_nm': ('nm', 10.0, 0.0, 200.0, 1.0, 30.0, 'agreement demanded between the dipole peak and the root of Re(eps) = -2 n_host^2. Ten nanometres and not one: the gap is interband loss sloping Im(eps) under the pole, measured on a solid 40 nm sphere in water at 5.0305 nm for gold (517.7058 against 512.6752) and 0.3612 nm for silver (405.4879 against 405.8491). This gate is not_applicable on any genuinely two-layer geometry, including the default one -- see SHARED_FILE_EDITS'),
            'homogeneous_collapse_tolerance': ('-', 1e-10, 0.0, 1.0, 1e-14, 1e-06, "largest coefficient residual allowed when the two-layer recursion is asked to reproduce the independently coded one-layer series. The residual is 1.144e-16 at the default geometry (2.5e-17 on solid gold at 40 nm, 3.0e-16 on solid silver) and 9.8e-01 at 4000 nm outer diameter, so this is the run's numerical health check; a tolerance of 1e-18 fails it"),
            'optical_theorem_tolerance': ('-', 1e-09, 0.0, 1.0, 1e-13, 1e-06, 'largest relative Q_ext - Q_sca allowed once both imaginary parts are removed and the particle is lossless; measured 1.420e-13 at the default geometry (1.081e-13 on solid gold at 40 nm, 3.373e-14 on solid silver), so the soft floor of 1e-13 is already below the default residual and 1e-14 fails the gate. This is the only test of the sign convention of the extinction sum'),
            'multipole_convergence_tolerance': ('-', 1e-10, 0.0, 1.0, 1e-14, 1e-06, 'largest relative spectrum drift allowed when the multipole order is doubled'),
            'ladder_convergence_tolerance_nm': ('nm', 1.0, 0.0, 100.0, 0.01, 5.0, 'spread of the extinction peak across the three ladder rungs above which the numerics are not trusted; measured 0.00051 nm at the default geometry and grid, all of it the grid term, and 0.0001 nm fails the gate'),
        },
        'observable': ('extinction_peak_wavelength_nm', 'nm'),
    },
    'oxide_stack_eis': {
        'title': 'Oxide-passivated two-electrode impedance spectrum: the nested Rs + (Rox||Cox) + (Rct||CPE) stack with a bare-area fraction, screened for Kramers-Kronig consistency and analysed for parameter identifiability',
        'domain': 'electrochemistry',
        'interpreter': LANE_PYTHON,
        'worker': str(WORKERS / 'oxide_stack_eis.py'),
        'library': 'none; from-scratch complex circuit algebra, a Boukamp linear Kramers-Kronig least-squares screen and an SVD identifiability analysis on numpy',
        'scope': 'The forward impedance of a two-electrode cell whose working electrode carries an oxide film over a fraction (1 - f) of its area. Complex nodal algebra over a logarithmic frequency sweep for the defective-coating topology Z = R_s + [f*y_far + (1-f)*y_ox*y_far/(y_ox+y_far)]^-1, with y_far = 1/R_ct + Q(jw)^alpha and y_ox = 1/R_ox + jw*C_ox, resistances scaling as 1/area and capacitances as area. Confronted with THREE INDEPENDENT REFERENCES, all three on the circuit algebra: the f = 1 collapse against the independently coded single-Randles closed form R_s + R_ct/(1 + R_ct Q (jw)^alpha), reproduced to 3.3926e-16 relative over 106 frequencies; the w -> 0 limit against the exact parallel-conductance closed form R_s + [f/R_ct + (1-f)/(R_ox+R_ct)]^-1, 30958.666592 ohm from a four-rung frequency ladder against 30958.666667 ohm; and the PUBLISHED HEADLINE NUMBER ITSELF against a scalar-cmath evaluation at the declared frequency that takes hertz in, applies its own 2*pi, and adds the covered branch as the series impedance Z_ox + Z_far rather than as the admittance product y_ox*y_far/(y_ox+y_far), agreeing to 1.23e-16 relative -- 29516.150793974437 ohm against 29516.15079397444 ohm. That third gate was added after an independent review found the primary ungated: reading the spectrum at f instead of at 2*pi*f, or scaling the extracted real part by 1.05, published 30766.21 ohm and 30991.96 ohm with all 17 worker gates and all 51 lane gates green. The Bazant-Thornton-Ajdari RC-time gate is NOT a fourth reference and an earlier version of this fragment wrongly called it one: R_bulk * C_dl = lambda_D L / D is an exact algebraic identity given Nernst-Einstein and Debye-Huckel, so it is a code-mutation sentinel and is described as one below. A Kramers-Kronig screen fits a basis of RC elements whose poles are all in the left half plane, so a large residual is a causality verdict on the spectrum rather than on the optimiser: 0.000516 % on the passive default set against 3.983 % for the declared negative-resistance control, and the separation has since been mapped over every reachable non-causal configuration -- minimum 3.11 % worst residual across 15 of them, against a passive maximum of 0.0015 % over 4 to 300 points per decade -- so there is no milder non-passivity that slips under the 1 % tolerance and no false-failure region either.',
        "exclusions": [
            'FORWARD ONLY. This engine generates a spectrum from declared elements and never fits one. It does not take a measured or digitised impedance spectrum, it does not estimate circuit elements from data, and nothing in the record is a fitted value. A reader looking for R_ct extracted from an experiment is looking at the wrong engine, and the follow-on that would provide it is named in SHARED_FILE_EDITS.',
            'The identifiability analysis is a statement about what a spectrum COULD determine, computed from the Jacobian at the declared elements and a declared noise level. It is not a fit, it has no residual, and its standard errors are Cramer-Rao lower bounds under Gaussian relative noise: a real fit with a real optimiser on real data will do worse, never better.',
            'The published interval is a sensitivity to a DECLARED input tolerance on the elements the analysis measures as unidentifiable. It is not a confidence interval, it contains no measurement noise, and it says nothing about whether the circuit topology is the right one for the electrode.',
            'The bare-area fraction is a geometric area weighting on lumped elements, not a pore model. There is no pore geometry, no transmission line down a pore, no current distribution across the electrode and no coupling between neighbouring bare patches. A spectrum this engine reproduces does not establish that the film is broken over that fraction of the area: f is correlated with Q at -1.0000 on the default set, because the bare branch depends only on the product f*Q.',
            'No diffusion impedance. There is no Warburg tail and no finite-length diffusion element, so a mass-transport-limited low-frequency arc is outside this; `pyimpspec_eis` carries a semi-infinite Warburg coefficient and `voltammetry_diffusion` solves the transport problem properly.',
            'The CPE is a phenomenological constant-phase element, not a derived distribution of relaxation times. Its Q has units of S s^alpha and is NOT a capacitance; no effective capacitance is reported from it, because which of the Brug, Hsu-Mansfeld and pore-model conversions applies depends on the physical origin of the dispersion and this engine does not know it.',
            "NO INDEPENDENT REFERENCE CONSTRAINS THE ELECTROLYTE BLOCK, AND NO GATE PRETENDS TO. The `the_bazant_thornton_ajdari_rc_time_is_recovered` gate compares R_bulk * C_dl against tau_c = lambda_D L / D and measures 0.0 relative error at a declared 1e-6 tolerance, which sounds like a confrontation and is not one: Nernst-Einstein sigma = 2 n z^2 e^2 D/(k_B T) and Debye-Huckel lambda_D^2 = eps k_B T/(2 z^2 e^2 n) together give sigma = eps D/lambda_D^2 exactly, so the two sides are the same expression and agreement is algebra. An independent review confirmed <= 3.3e-16 over six randomised electrolytes with every input varied. The gate is kept because it does catch coding errors in the block -- dropping the 2 in the Debye length, substituting the Debye time for tau_c, dropping the two-electrode series-capacitance factor, and three of the reviewer's own mutations -- but it constrains no physical constant. WHAT A PLAUSIBLE ERROR THERE IS WORTH: exactly zero in the published observable. No electrolyte quantity enters the spectrum. R_s, R_ox, C_ox, R_ct, Q and alpha are all declared by the caller, so a wrong permittivity, diffusivity, concentration or temperature cannot move `real_impedance_at_declared_frequency_ohm` by one bit. An error of a factor k in lambda_D moves exactly two things: the lambda_D/L ratio in the `the_double_layer_is_thin_compared_to_the_cell` envelope gate, by k, which can flip a run between in-scope and out_of_scope at the declared 0.01 ceiling; and the derived `diffuse_layer_capacitance_F_per_cm2` secondary, by 1/k. An error of a factor k in the conductivity moves `bulk_resistance_ohm` by 1/k and therefore the warning-grade-only `the_declared_series_resistance_matches_the_electrolyte_block` ratio. Those secondaries and that envelope ceiling are the whole exposure, and a reader who needs a trustworthy interfacial capacitance should not take it from here.",
            'The electrolyte block -- Debye length, Nernst-Einstein conductivity, diffuse-layer capacitance, bulk resistance -- is the Debye-Huckel linear limit of Poisson-Nernst-Planck for a symmetric binary electrolyte. There is no Stern layer, no Gouy-Chapman nonlinearity at high polarisation, no specific adsorption and no ion-ion correlation, so it is a scale-setting and internal-consistency check and not a prediction of the interfacial capacitance of a real electrode.',
            'Linear response at one small-signal amplitude. There is no DC bias, no potential dependence of any element, and therefore no statement about corrosion rate, polarisation resistance at a stated overpotential, or film growth under bias.',
            'No temperature dependence of the circuit elements. The temperature enters the electrolyte block only; R_s, R_ox, C_ox, R_ct and Q are whatever the caller declares at whatever temperature they were measured.',
            '`non_passive_control = 1` produces a deliberately NON-CAUSAL spectrum as a negative control for the Kramers-Kronig screen. Its impedance values are not physics and must not be read as a prediction about anything; the run exists to be rejected.',
        ],
        "params": {
            'series_resistance_ohm': ('ohm', 12.0, 0.0, 1000000000.0, 0.1, 1000000.0, 'R_s: uncompensated electrolyte plus lead resistance. The electrolyte block derives 2L/(sigma A) independently and a warning gate compares the two; 8.32 ohm derived against the 12.0 declared here'),
            'oxide_resistance_ohm': ('ohm', 40000.0, 1e-09, 1000000000000.0, 1.0, 1000000000.0, "R_ox: the film's ionic/electronic leakage resistance, referred to the FULL electrode area; the covered branch carries it as R_ox/(1-f). HARD LOWER BOUND RAISED FROM 0.0 TO 1e-9 ohm after an independent review: R_ox = 0 is a SHORT, the worker's admittance form used to map 1/R -> 0.0 there, which is an OPEN, and the nested ladder returned 110011.999 ohm against the closed form's correct 2212 ohm -- a factor of 50 on an input this table called admissible. The worker now also refuses it in `element_values_are_physically_signed`, so the refusal does not depend on the lane reaching this bound first. 1e-9 ohm is nine orders below any real film, so nothing physical is excluded; a genuinely shorted film is the bare_area_fraction = 1 limit, which this engine does model"),
            'oxide_capacitance_F': ('F', 8e-09, 1e-18, 1.0, 1e-12, 0.0001, "C_ox: the film's geometric capacitance at full electrode area. Measured least identifiable of the seven elements on the default sweep, relative standard error 1.33 at 1 % noise"),
            'charge_transfer_resistance_ohm': ('ohm', 2200.0, 1e-09, 1000000000000.0, 1.0, 1000000000.0, 'R_ct: faradaic charge-transfer resistance at full electrode area, shared by the bare and covered branches. HARD LOWER BOUND RAISED FROM 0.0 TO 1e-9 ohm for the same reason as R_ox: zero is a short, the admittance form read it as an open, and at R_ct = 0 both the collapse and the DC reference gates failed -- an input declared admissible here had to be rescued by a reference gate downstream. An infinitely fast faradaic reaction is not this circuit; it degenerates the R_ct||CPE branch into the CPE alone and leaves the identifiability analysis describing six elements while reporting seven'),
            'double_layer_cpe_magnitude_S_s_alpha': ('S s^alpha', 4e-05, 1e-18, 1.0, 1e-12, 0.1, 'Q in Y = Q(jw)^alpha for the double layer. This is NOT a capacitance and has units of S s^alpha; it equals C_dl in farads only at alpha = 1'),
            'cpe_exponent': ('-', 0.88, 0.05, 1.0, 0.6, 1.0, 'alpha: 1 is an ideal capacitor, 0.5 a semi-infinite diffusion-like phase. Hard lower bound 0.05 rather than 0 because Y = Q(jw)^0 is a pure conductance and degenerate with 1/R_ct; the soft floor 0.6 is where a depressed arc stops being interpretable as double-layer dispersion'),
            'bare_area_fraction': ('-', 0.02, 0.0, 1.0, 0.0, 0.2, "f: fraction of the electrode area where the film is absent. 0 is the fully covered nested stack, 1 the single Randles arc used by the collapse reference gate. The soft ceiling 0.2 is where 'a film with defects' stops being a description of the electrode"),
            'frequency_min_Hz': ('Hz', 0.01, 1e-08, 1000000.0, 0.001, 1000.0, "lowest swept frequency; the DC-limit ladder is anchored two decades below the circuit's slowest corner and not here, so this does not decide that gate"),
            'frequency_max_Hz': ('Hz', 100000.0, 1.0, 1000000000000.0, 100.0, 10000000.0, 'highest swept frequency; the high-frequency-intercept gate fails if the film capacitance has not shorted by here'),
            'points_per_decade': ('-', 15, 4, 300, 7, 60, 'sweep density. The primary observable is evaluated in closed form at the declared frequency and does not depend on it; the Kramers-Kronig screen and the Jacobian do'),
            'declared_frequency_Hz': ('Hz', 1.0, 1e-08, 1000000000000.0, 0.001, 100000.0, 'the frequency the primary observable is read at, which must lie inside the swept window or the run is refused: a number published with no screening behind it is worse than no number'),
            'electrolyte_concentration_mol_per_L': ('mol/L', 0.1, 1e-09, 20.0, 0.0001, 5.0, 'symmetric binary electrolyte concentration; sets the Debye length and the Nernst-Einstein conductivity. The soft ceiling 5 M is where Debye-Huckel linearisation stops meaning anything'),
            'ion_valence': ('-', 1, 1, 4, 1, 3, 'z for a z:z electrolyte; enters the Debye length as z and the conductivity as z^2'),
            'relative_permittivity': ('-', 78.3, 1.0, 300.0, 20.0, 100.0, 'static relative permittivity of the solvent; 78.3 is water at 298.15 K'),
            'ion_diffusivity_m2_per_s': ('m^2/s', 1.6e-09, 1e-14, 1e-06, 1e-11, 1e-08, 'ambipolar ion diffusivity; 1.6e-9 is roughly aqueous KCl. Cancels out of the Bazant-Thornton-Ajdari identity and is therefore not what that gate tests'),
            'cell_half_gap_m': ('m', 0.0005, 1e-09, 1.0, 1e-06, 0.1, 'L: half the electrode separation. Sets the bulk resistance and, with the Debye length, whether a lumped circuit describes the cell at all'),
            'electrode_area_cm2': ('cm^2', 1.0, 1e-08, 10000.0, 0.001, 100.0, 'geometric electrode area, used only to turn the areal electrolyte quantities into the lumped ohms and farads the consistency gate compares against'),
            'temperature_K': ('K', 298.15, 1.0, 1000.0, 250.0, 350.0, 'temperature of the electrolyte block. The declared circuit elements carry no temperature dependence, so this does not move the spectrum'),
            'assumed_relative_noise': ('-', 0.01, 1e-09, 1.0, 0.001, 0.1, 'relative measurement error per frequency assumed when the Jacobian is inverted into standard errors. It scales every standard error linearly and decides which elements the interval is built from; it is an assumption and is named as one'),
            'identifiability_threshold_relative': ('-', 0.25, 1e-06, 1000000.0, 0.05, 1.0, "an element whose relative standard error exceeds this is declared not identifiable and enters the published sensitivity interval. 0.25 = 'determined to within a quarter of its own value'"),
            'element_tolerance_relative': ('-', 0.05, 1e-09, 1.0, 0.01, 0.3, "the tolerance propagated through the spectrum, one unidentifiable element at a time, to produce the published interval. The interval's width is this number times a measured derivative, so it is the one declared input the interval depends on and it is the caller's to set"),
            'kramers_kronig_residual_tolerance_percent': ('%', 1.0, 0.0, 1000.0, 0.1, 5.0, 'worst linear-Kramers-Kronig residual, in percent of |Z|, above which the spectrum is declared non-causal. Measured 0.000516 % on the passive default set and 3.983 % on the negative-resistance control. The floor has since been mapped and the 1 % default sits in a genuine gap: over every reachable non-causal configuration -- non_passive_control = 1 crossed with bare_area_fraction 0 to 0.5 and |R_ct| from 20 ohm to 1e6 ohm -- the MINIMUM worst residual is 3.11 %, all 15 failing at >= 3.1x the tolerance, while passive spectra at 4, 5, 6, 7, 8, 10, 15, 60 and 300 points per decade never exceed 0.0015 %. There is no milder non-passivity reachable through any exposed knob and no false-failure region'),
            'single_randles_collapse_tolerance_relative': ('-', 1e-12, 0.0, 1.0, 1e-15, 1e-09, 'agreement required between the nested algebra at f = 1 and the independently coded single-Randles closed form; the two reach 3.3926e-16, which is double-precision rounding'),
            'declared_point_agreement_tolerance_relative': ('-', 1e-12, 0.0, 1.0, 1e-15, 1e-09, 'agreement required between the PUBLISHED headline number and `declared_point_closed_form`, the independent scalar-cmath evaluation at the declared frequency, and between the published sensitivity interval and the envelope recomputed from the recorded excursions. Measured 1.23e-16 and 0.0 on the defaults, which is double-precision rounding. This is the tolerance on the two gates added after an independent review found the primary observable and the published interval confronted by nothing: it is a code-agreement bar between two routes, so it belongs at machine precision and not at a physical tolerance'),
            'rc_time_identity_tolerance_relative': ('-', 1e-06, 0.0, 1.0, 1e-12, 0.0001, 'agreement required between R_bulk * C_dl and the Bazant-Thornton-Ajdari tau_c = lambda_D L / D; measured 0.0. NOT A REFERENCE TOLERANCE: the two sides are algebraically identical given Nernst-Einstein and Debye-Huckel, so this bar can only be breached by a coding error in the electrolyte block. See the exclusion that says so and names what such an error is worth in the observable'),
            'minimum_resolved_dispersion_fraction': ('-', 0.05, 0.0, 1.0, 0.01, 0.5, 'fraction of the closed-form DC-to-R_s real span the swept window must actually cover, or the run is out of scope: a flat |Z| is trivially causal and carries no information about the circuit. A 30-100 kHz window on the default circuit covers 1.05e-4 of it and is refused'),
            'debye_length_to_gap_ratio_max': ('-', 0.01, 0.0, 1.0, 1e-06, 0.1, 'largest lambda_D/L for which a lumped R_s in series with a lumped C_dl is the thin-double-layer limit of Poisson-Nernst-Planck. Above it the tau_D << tau_c << tau_L ordering fails and the run is refused'),
            'series_resistance_agreement_factor': ('-', 3.0, 1.0, 1000000000000.0, 2.0, 10.0, "how far the declared R_s may sit from the electrolyte block's own 2L/(sigma A) before the mismatch is graded a warning. A judgement, not a physical bound: R_s legitimately absorbs contact and lead resistance"),
            'dc_ladder_decades_per_rung': ('-', 2.0, 0.5, 6.0, 1.0, 3.0, "decades between rungs of the four-rung DC-limit ladder. Wider rungs converge further but make the ladder's own last step a worse estimate of what remains"),
            'non_passive_control': ('-', 0.0, 0.0, 1.0, 0.0, 1.0, 'set to 1 to use -R_ct instead of R_ct: a declared negative resistance that puts a pole in the right half plane and that the Kramers-Kronig gate must reject. Note that the passivity and non-inductive gates both PASS on it at the default f = 0.02, so this control is what distinguishes the causality screen from the cheap ones'),
        },
        'observable': ('real_impedance_at_declared_frequency_ohm', 'ohm'),
    },
    'alloy_formation_hull': {
        'title': 'Formation-energy convex hull of a binary alloy, and the signed competing-phase margin of a nominated disordered composition',
        'domain': 'alloy_thermodynamics',
        'interpreter': UMA_PYTHON,
        'worker': str(WORKERS / 'alloy_formation_hull.py'),
        'library': 'fairchem + pymatgen (PhaseDiagram/PDEntry) + sevenn; the quasirandom structure generator is from scratch, because icet and sqsgenerator are installed in no interpreter on this machine',
        'scope': "The zero-temperature formation-energy convex hull of a declared binary A-B system, built from the two elemental references in their own ground-state structures (fcc Ni/Al/Cu, hcp Ti, bcc Fe/Cr) and a declared set of ordered prototypes (B2, L1_0, L1_2 at A3B and AB3), every cell relaxed in positions and cell degrees of freedom on the UMA-S-1p1 `omat` head; the hull itself is pymatgen's `PhaseDiagram` over `PDEntry` cell totals. The nominated composition is realised as a DISORDERED solid solution on the parent lattice by a from-scratch Metropolis search over same-lattice swaps whose objective is the squared Warren-Cowley short-range-order parameter of the first two neighbour shells, one realisation per seed, and the primary observable is that solid solution's formation energy minus the hull's at its own composition, signed, in meV/atom -- negative below the hull, positive above it. The target is scored from OUTSIDE the phase diagram it is compared against. The published interval is the spread over Monte Carlo seeds; the spread between UMA and SevenNet 7net-0 is a secondary. Reference gates: pymatgen's own formation energy for an elemental entry and the hull at x = 0 and x = 1 must be zero to 1e-12 eV/atom (measured 0.0 exactly on Ni-Al); a two-element phase diagram must return the ideal mixing line exactly (0.0); a one-phase diagram must return that phase (0.0); a from-scratch monotone-chain lower envelope must agree with pymatgen (2.22e-16 eV/atom); the PhaseDiagram must hold exactly the declared competing set and not the candidate itself; and the ordered prototypes must land inside declared formation-energy bands -- B2 NiAl measured -0.6583 against -0.78 to -0.62, L1_2 Ni3Al -0.4350 against -0.52 to -0.36. Those last ones are SANITY BANDS and not a benchmark confrontation: after the default 0.06 eV/atom slack the B2 window is 0.28 eV/atom wide on a -0.66 eV/atom value, 42 % of the value, and any working potential lands inside it; the slack is clamped so it cannot carry a band across zero, because the sign is the one thing such a band does constrain. The sign-agreement gate between the two potentials is graded against a dead band equal to the seed half-width this run measured, and reports not_applicable when neither potential resolves the margin from zero.",
        "exclusions": [
            'The hull is a PROTOTYPE hull, not the experimental hull. It contains exactly the prototypes declared for the system -- B2, L1_0 and the two L1_2 orderings -- and real Ni-Al also has D0_11 Al3Ni and D5_13 Al3Ni2, real Ti-Al has D0_19 Ti3Al and D0_22 TiAl3, and Fe-Cr has the 30-atom tetragonal sigma phase. A hull missing a phase sits too HIGH, which makes every margin measured against it too LOW, i.e. flatteringly stable. The gate on a disordered alloy sitting far below the hull is the only automatic warning that this has happened.',
            'A pair-correlation quasirandom structure is not a cluster-expansion SQS. Two shells of PAIR correlations are matched and nothing else: triplet and higher correlations are free, and on the reference run three 16-site cells all reached alpha_1 = alpha_2 = 0 exactly and still spread 42 meV/atom in energy because of it. That spread is measured and published as the interval rather than being removed, because at this cell size it is a real width of the ensemble.',
            'Zero temperature, and no entropy of any kind is in the observable. The margin is an enthalpy difference at 0 K: no configurational entropy, no vibrational entropy, no thermal expansion, no short-range order at finite temperature. The ideal configurational term is published as a secondary crossover temperature -- the T at which -T*S_ideal of the disordered phase would pay for the margin, 4074 K on the Ni-Al reference run -- and that number is an upper bound on the effect of the term it describes, not a transition temperature.',
            "Collinear magnetism is never specified, because the UMA `omat` head takes no spin argument. Cr, Mn, Fe and Co are refused unless the caller attests it, since their energies depend on an ordering the cell does not encode. Nickel is NOT refused: its 0.62 muB ferromagnetism is the same effect an order of magnitude smaller and is inside what the head's training distribution covers for Ni-Al intermetallics, but a Ni-rich margin still carries it as an unstated assumption.",
            "The second potential is evaluated as a single point on the geometries the first one relaxed. That makes the published model-discrepancy secondary a LOWER BOUND on the true method spread, and it is the reason that number is not the record's interval. Do not add it to the seed spread: one is a measured width, the other is knowingly short, and their sum is neither.",
            'Binaries only, and one composition per run. There is no ternary hull, no composition sweep, and no temperature axis. A four-system composition grid is of order 250 serial relaxations, which this machine runs one at a time.',
            'No experimental phase boundary is computed or compared. A positive margin does not say the solid solution is absent from the real phase diagram at any temperature, and a negative one does not say it forms; both are statements about a 0 K hull of a declared prototype set on one machine-learning potential.',
            'The declared formation-energy bands were written from MEMORY, not read from a compilation in session, and nobody has since checked them against a document -- not the builder, not the independent reviewer. Five numbers are affected (B2 NiAl, L1_2 Ni3Al, L1_0 TiAl, and the two edges of the Cu-Ni solid-solution band). Whoever registers this engine should check them. A wrong band is not a wrong observable: it would make one physical gate grade against the wrong window, and at the default 0.06 eV/atom slack that window is already 42 % of the value wide, so only a band wrong by more than about 0.2 eV/atom would change any verdict.',
            'NO GATE CAN DETECT THE CANDIDATE BEING ADDED TO ITS OWN HULL WHILE IT SITS ABOVE THAT HULL, and this is the one way to get a hull margin silently wrong. An independent reviewer ran exactly that mutation -- the relaxed disordered cell appended to the PDEntry list -- and the margin did not move (243.3405 before and after) because a point above the lower envelope is not a vertex of it. Two things now bear on it and neither is a physical measurement of the candidate: `the_hull_holds_only_the_declared_competitors_and_not_the_candidate` counts what the PhaseDiagram was built from and catches that mutation (6 entries -> 7), but it is a structural assertion that passes by construction in unmutated code; and `the_independent_lower_envelope_agrees_with_pymatgen` catches it only once the candidate is at or below the hull. A plausible error here is worth the whole margin -- it would drive any candidate to 0 or negative -- so read `competing_phase_count` in the secondaries, which is 6 on Ni-Al, and not a gate count.',
            'On Ni-Al the L1_0 prototype relaxes down the Bain path into B2 (relaxed c/a = 0.707, formation energies agreeing to 1.5e-05 eV/atom), so the declared prototype count overstates the number of independent competing phases by one on that system. The relaxed cell parameters are in the record so a reader can see it.',
        ],
        "params": {
            'system_code': ('-', 0, 0, 3, 0, 3, '0=Ni-Al (fcc parent), 1=Ti-Al (fcc parent), 2=Cu-Ni (fcc parent, a system with NO stable intermetallic, which is the code path where the hull is the ideal mixing line), 3=Fe-Cr (bcc parent, refused by default as magnetically unstated). The declared element set is Al, Cr, Cu, Fe, Ni, Ti'),
            'target_b_fraction': ('-', 0.5, 0.0, 1.0, 0.05, 0.95, 'atomic fraction of the SECOND element of the system pair, which is the composition the margin is reported at. The hard bounds are the composition simplex itself; the soft bounds are where a 16-site cell can still realise the fraction exactly. At 0 or 1 the answer is 0 ALGEBRAICALLY and the seed interval is honestly not_established, because every seed then builds the identical structure. It is not 0 numerically: the margin is a difference of separately relaxed energies and comes back as float noise, measured -9.93e-06 and +1.99e-05 meV/atom on two byte-identical runs, so do not read the sign of an endpoint margin. The sign-agreement gate reports not_applicable there for that reason; an earlier report claiming the endpoint returns `supported` with a value of `exactly 0.0` was wrong on both counts and the verdict used to flip with the noise'),
            'supercell_sites': ('-', 16, 4, 64, 8, 32, "site budget for the disordered cell. The realised count is the largest most-cubic repetition of the conventional cell that fits: 16 for the default on an fcc parent (2x2x1 of a 4-site cell). The floor is one conventional cell; the ceiling is where the serial relaxations stop fitting inside the lane's wall-clock budget and the run returns budget_exceeded instead of an answer -- 16 sites and three seeds is 44 s, and cost grows faster than linearly"),
            'monte_carlo_seed_count': ('-', 3, 1, 8, 2, 5, 'independent quasirandom realisations. THIS IS THE INTERVAL: at 1 there is no spread to measure and the uncertainty is declared not_established rather than invented'),
            'base_seed': ('-', 20260926, 0, 2147483647, 0, 2147483647, 'first Monte Carlo seed; the run uses base_seed + k for k in range(monte_carlo_seed_count) and every seed is in the record, so the interval is reproducible rather than merely quoted'),
            'monte_carlo_sweeps': ('-', 40, 1, 400, 10, 200, 'swap attempts per site in the short-range-order search, annealed linearly to zero temperature'),
            'monte_carlo_temperature': ('-', 0.05, 0.0, 10.0, 0.0, 0.5, 'starting Metropolis temperature on the short-range-order objective, which is dimensionless (a sum of squared Warren-Cowley parameters). 0 makes the search a plain downhill one'),
            'force_tolerance_eV_per_angstrom': ('eV/angstrom', 0.03, 0.001, 1.0, 0.01, 0.05, 'relaxation target for every cell, measured on the cell-filtered system so that an unrelaxed stress cannot pass as converged. The gate ceiling is 1.5x this'),
            'max_relaxation_steps': ('-', 200, 10, 2000, 50, 500, 'LBFGS step ceiling per structure; hitting it is what the convergence envelope gate catches'),
            'composition_tolerance': ('-', 0.01, 0.0, 0.5, 0.0, 0.05, "how far the realisable supercell fraction may sit from the nominated one before the run is refused. 16 fcc sites realise 0.5 exactly and 0.30 not at all (nearest 5/16 = 0.3125), and a margin at the wrong composition is measured against the wrong competing phases. Also the window inside which a system's published solid-solution enthalpy is read"),
            'short_range_order_tolerance': ('-', 0.15, 0.0, 2.0, 0.05, 0.3, 'largest |alpha_m| still called quasirandom. A 4-site fcc cell at x = 0.5 is forced to alpha_1 = -0.333 and fails here, correctly: that cell is L1_0, and it returns an ordered energy'),
            'published_band_slack_eV_per_atom': ('eV/atom', 0.06, 0.0, 1.0, 0.0, 0.15, 'widening applied to each side of a published formation-energy band before it is graded. The bands are already wide because calorimetry and PBE disagree by about 0.1 eV/atom on these compounds; this is the allowance for the potential on top of that. It is clamped at zero: a band lying wholly on one side of zero keeps that side however large the slack, because widening +0.01..+0.15 into -0.05..+0.21 would let a Cu-Ni mixing enthalpy of the wrong SIGN pass a gate whose whole content is the sign'),
            'hull_consistency_tolerance_eV_per_atom': ('eV/atom', 1e-09, 0.0, 1.0, 1e-12, 1e-06, "agreement required between pymatgen's hull and the from-scratch lower envelope; measured 2.22e-16 on the reference run"),
            'elemental_zero_tolerance_eV_per_atom': ('eV/atom', 1e-12, 0.0, 0.001, 0.0, 1e-09, 'how far from exactly zero an elemental formation energy and the hull at x = 0 and x = 1 may sit. Measured 0.0 exactly; handing PDEntry a per-atom energy where it wants a cell total moves the companion check to 3.46 eV/atom, and four numerical gates then fail together'),
            'disorder_below_hull_limit_meV_per_atom': ('meV/atom', 50.0, 0.0, 10000.0, 10.0, 200.0, 'how far below the prototype hull a disordered alloy may sit before the run is graded contradicted. A small negative margin is a legitimate answer; a large one means the declared prototype set is missing the phase that actually sits there'),
            'seed_spread_floor_meV_per_atom': ('meV/atom', 0.01, 0.0, 100.0, 0.001, 1.0, "below this half-width the published seed spread is graded a warning rather than a pass, because what it measures is then the optimiser's own reproducibility on a single occupation and not the width of the ensemble. On a 4-site cell the half-width is of order 1e-4 meV/atom -- 6.0e-05 and 8.94e-05 on two byte-identical runs, because it is LBFGS stopping in a slightly different place and not a reproducible constant -- against 21.1 on a 16-site one. Both grade a warning, which is the point; neither digit is a measured constant"),
            'sign_resolution_floor_meV_per_atom': ('meV/atom', 1.0, 0.0, 1000.0, 0.1, 50.0, 'dead band below which the two potentials are not asked to agree on the SIGN of the margin. The band actually used is the larger of this floor and the seed half-width the run measured (21.1 meV/atom on the Ni-Al reference), so this value only bites where there is no replicate interval -- a pure endpoint, or monte_carlo_seed_count = 1. Without it the gate graded float noise and the endpoint verdict flipped between `supported` and `inconclusive` on identical input. At 0 the bare sign test is restored, with that nondeterminism'),
            'magnetic_elements_attested_code': ('-', 0, 0, 1, 0, 1, '0=refuse a system containing Cr, Mn, Fe or Co, 1=the caller attests that an unstated collinear magnetic state is acceptable for the question being asked'),
            'second_potential_code': ('-', 1, 0, 1, 0, 1, '0=UMA only, 1=also evaluate SevenNet 7net-0 as a single point on the UMA geometries, which supplies the model-discrepancy secondary and the sign-agreement gate. At 0 that gate reports not_applicable rather than passing vacuously'),
        },
        'observable': ('competing_phase_margin_meV_per_atom', 'meV/atom'),
    },
    'polymer_solvent_miscibility': {
        'title': 'Dissolution boundary of a semi-crystalline polymer in a binary solvent mixture, from Flory-Huggins with a Flory melting-point-depression criterion and a declared chi',
        'domain': 'polymer_solution_thermodynamics',
        'interpreter': LANE_PYTHON,
        'worker': str(WORKERS / 'polymer_solvent_miscibility.py'),
        'library': 'none; from-scratch Flory-Huggins on a shelved handbook table of crystal thermodynamics and Hansen parameters',
        'scope': "Flory's melting-point-depression criterion for a crystalline polymer in equilibrium with the amorphous phase it melts into, 1/T - 1/Tm_c = (R Vu / (dH_u V1)) (phi1_eff - chi_mix(T) phi1_eff^2), solved for the temperature at which dissolution first becomes thermodynamically allowed. Tm_c is the Gibbs-Thomson melting point of a lamella of declared thickness, Tm0 (1 - 2 sigma_e / (dH_v l)); phi1_eff = phi1 / (phi1 + (1 - Xc) phi2) is the diluent fraction of the amorphous phase alone, because the crystal is impenetrable to solvent; and the binary diluent enters through ideal volume additivity for V1 and the single-liquid (Scott) mixing rule chi_mix = psi_A chi_PA + psi_B chi_PB - psi_A psi_B chi_AB, with chi_i(T) = chi_ref[(1 - f_H) + f_H T_ref/T]. Every chi is DECLARED by the caller at 298.15 K and none is predicted. Crystal thermodynamics (Tm0, dH_u, Vu, rho_c, sigma_e) and Hansen parameters come from a 10-polymer, 16-solvent handbook shelf carried inside the worker; the boundary is algebraic in 1/T and the published value is the closed form, confronted in every run with an own-written bisection tolerance ladder, with scipy.optimize.brentq, with the exact zero-diluent limit, with the classical van 't Hoff cryoscopic limit, with the shelf's published heat of fusion recovered through the literature's own Flory-plot inversion (which is blind to Tm_c by construction, because it fits (1/Tm - 1/Tm_c)/phi1), with an independently written Gibbs-Thomson solve of the lamellar melting point, with the two exact crystallinity limits of phi1_eff, and with the requirement that a pure solvent declared two different ways give the identical boundary.",
        "exclusions": [
            'CHI IS DECLARED, NOT PREDICTED, AND NO ACTIVITY COEFFICIENT IS COMPUTED ANYWHERE. This engine cannot tell you whether a solvent is good for a polymer; it tells you what follows from a chi you supply. The uncertainty it publishes is the size of that dependence and not the accuracy of the boundary against an experiment.',
            "There is NO confrontation with a published, measured (Tm, phi1) melting-point depression pair for a real polymer/solvent system. The reference gates confront handbook equilibrium melting points and heats of fusion, the exact cryoscopic limit, the mixing rule's endpoints, the two exact crystallinity limits, the pure-solvent invariance of the mixing rules and an independently written Gibbs-Thomson solve -- every one of which is a limit of this engine's own equations or a shelf constant it was handed. The only second OPINION in the record is the Hansen regular-solution chi, and that is a two-parameter correlation. Anyone quoting a boundary from this engine as validated against experiment is quoting something that was not done.",
            'The Flory-plot inversion leg does NOT test the Gibbs-Thomson melting point. It fits (1/Tm - 1/Tm_c)/phi1 against phi1, so an error in Tm_c divides out of it to first order -- demonstrated by execution: a flipped Gibbs-Thomson sign and a dropped rho_c both pass it. It confronts k = R Vu/(dH_u V1), the Vu/V1 ratio, the mixed molar volume and the fit, against a handbook heat of fusion. Earlier text here and in the worker called it a confrontation of the whole chain; that claim was wrong and has been removed.',
            "Every gate in this engine that can FAIL on the chi model is graded against `chi_model_spread_tolerance_K`, which is a declared bar and not a measurement. The coverage gate that asks whether the caller's declared chi band contains the Hansen estimate is graded no worse than a WARNING, because a caller can make it green by declaring a looser chi_uncertainty -- which also widens the published interval, so grading it a failure rewarded exactly the wrong move. The failable confrontation is the spread between the two chi models, which does not read chi_uncertainty at all.",
            'EQUILIBRIUM THERMODYNAMICS ONLY. Nothing here is a dissolution RATE, a swelling front velocity, an induction time or a stirring condition. A boundary temperature at which dissolution is allowed is routinely 20-40 K below the temperature at which a real pellet actually goes into solution in an hour, and this engine has no kinetics with which to close that gap.',
            'The crystal phase is PURE POLYMER and impenetrable to solvent. Solvent-induced crystallisation, solvate or clathrate crystal forms, and cocrystals with the diluent are all outside this: each of them changes which crystal is melting and therefore changes Tm0 and dH_u, which are shelf constants here.',
            'The lamella thickness is DECLARED and is not solved for. There is no crystal growth model, no Lauritzen-Hoffman kinetics, no lamellar thickness distribution and no annealing history, so the Gibbs-Thomson term is as good as the thickness the caller supplies -- and it is not a small term: it is 12.73 K of the default case, and it enters as 1/l.',
            'NO GATE CONSTRAINS sigma_e OR THE LINEARISED GIBBS-THOMSON FORM, AND HERE IS WHAT THAT IS WORTH. The lamellar melting point Tm_c = Tm0 (1 - 2 sigma_e/(dH_v l)) is now confronted with an independently written solve of the same equation -- which catches a flipped sign (21.5 K on the defaults) and a dropped rho_c (6.9 K on PVDF/NMP) and is why those two mutations no longer survive -- but that leg is a REDUNDANT IMPLEMENTATION, not an independent physical reference. The basal fold surface energy sigma_e is a shelf constant marked approximate on six of the ten rows and enters Tm_c linearly: on the defaults the whole depression is 12.73 K, so a 30 % error in sigma_e -- the honest spread of published values -- is 3.8 K in the reported boundary, TWICE the published 1.80 K half-width, and nothing in this engine would flag it. The linearised form itself is confronted with no thickness-resolved measured melting point either. A caller who needs the lamellar term to be right must bring their own sigma_e and their own thickness.',
            'Xc is a DECLARED degree of crystallinity, constant in temperature. A real semi-crystalline polymer melts over a range and its crystallinity falls as it does; this model evaluates one composition against one crystal population.',
            'NO LCST, no closed-loop miscibility, no pressure dependence and no concentration dependence of chi. chi(T) here is strictly A + B/T, which is a UCST-only form: it falls monotonically with temperature, so a system whose solubility DECREASES on heating -- poly(ethylene oxide) in water is the obvious one, and it is on the shelf -- is outside what this engine can represent and its boundary will be the wrong side of the real one.',
            'The single-liquid mixing rule collapses a ternary Flory-Huggins problem onto one effective chi, so the polymer cannot partition preferentially into one of the two solvents. Preferential adsorption and cosolvency driven by local composition are outside it, and the -psi_A psi_B chi_AB cross term is the only place where a mixture is allowed to behave unlike its components.',
            "Ideal volume additivity for the mixed solvent's molar volume, and a volume-fraction average for its Hansen parameters. Both are the standard rules and neither is exact; an excess volume of mixing is not modelled.",
            'Infinite-dilution chain statistics: the melting criterion drops the 1/N term, so no molecular weight enters it. degree_of_polymerization is used ONLY for the spinodal, where it is the leading finite-chain correction.',
            'The amorphous-phase stability check is a SPINODAL and not a binodal. A composition between the binodal and the spinodal is metastable, not stable, and this engine will call it stable. The refusal it does make -- above the spinodal -- is a refusal you can rely on; the pass is weaker than it sounds.',
            "The handbook shelf was NOT re-derived by this lane. Each row carries its own `provenance` string, and four of the ten polymers are marked approximate because their published equilibrium melting point or heat of fusion spans a real range. PVA's Tm0 is an extrapolation past its own decomposition temperature.",
            'The miscibility-gap shelf covers eight water-plus-non-polar pairs and nothing else. A pair that is not on it is treated as fully miscible and the record says so in `miscibility_shelf_hit`; a real gap this engine has not been told about will pass the composition gate and be averaged over two phases without complaint.',
        ],
        "params": {
            'polymer_code': ('-', 0, 0, 9, 0, 9, 'semi-crystalline polymer on the shelf inside workers/polymer_solvent_miscibility.py, codes 0..9. Each row carries Tm0, dH_u per repeat unit, the amorphous repeat-unit molar volume, the crystal density, a fold surface energy and three Hansen parameters, plus a provenance string saying how firm it is'),
            'solvent_a_code': ('-', 0, 0, 15, 0, 15, 'first solvent, codes 0..15; molar volume at 298 K and three Hansen parameters'),
            'solvent_b_code': ('-', 6, 0, 15, 0, 15, "second solvent, codes 0..15. Setting it equal to solvent_a_code is the legitimate way to run a PURE solvent: the mixing rule then reduces to that solvent's own chi identically at any composition"),
            'solvent_a_volume_fraction': ('-', 0.7, 0.0, 1.0, 0.0, 1.0, 'volume fraction of solvent A WITHIN THE SOLVENT PHASE, not within the whole system. The hard bounds are the objective ones for a volume fraction; the envelope gate that refuses a composition inside a known liquid-liquid miscibility gap is what narrows this in practice and it is shelf-driven, not a bound'),
            'polymer_volume_fraction': ('-', 0.05, 0.0, 1.0, 0.005, 0.3, 'overall polymer volume fraction phi2. Hard bounds include 0 and 1 so the envelope gate that refuses a non-interior fraction is reachable and can be made to fail on demand; the soft ceiling is where a dilute Flory-Huggins treatment of a semi-crystalline polymer stops describing a solution and starts describing a plasticised gel'),
            'crystallinity': ('-', 0.6, -1.0, 2.0, 0.0, 0.95, "degree of crystallinity Xc as a volume fraction of the polymer. It enters through the amorphous-phase enrichment phi1_eff = phi1/(phi1 + (1-Xc) phi2), because the crystal is impenetrable to solvent. THE HARD BOUNDS ARE DELIBERATELY WIDER THAN THE PHYSICAL RANGE: the refusal for a crystallinity outside [0, 1] lives in a named envelope gate where a reader can see the reasoning, not in a bound that refuses before dispatch and says only 'outside the hard domain'. Same reason nafion_water_diffusion allows seed_count = 1"),
            'lamella_thickness_nm': ('nm', 20.0, 0.1, 10000.0, 3.0, 200.0, "crystal lamella thickness in the Gibbs-Thomson term Tm_c = Tm0 (1 - 2 sigma_e/(dH_v l)). NOT a small correction: at the default 20 nm polyethylene's melting point falls 12.7 K below its equilibrium 414.6 K. The soft floor is where linearised Gibbs-Thomson stops being valid at all; below it the run is warned and, once the term reaches unity, refused by a named envelope gate"),
            'fold_surface_energy_mJ_per_m2': ('mJ/m^2', 0.0, 0.0, 500.0, 0.0, 200.0, "basal fold surface energy sigma_e. 0 means UNDECLARED and the shelf's own value for the polymer is used, which is the row most often marked approximate; declaring it overrides the shelf and the record says which was used"),
            'chi_polymer_solvent_a': ('-', 0.4, -5.0, 50.0, -0.5, 2.0, 'Flory-Huggins chi between the polymer and solvent A, AT 298.15 K, referenced to the mixed-solvent molar volume. DECLARED, not predicted: this is the parameter the published uncertainty is a sensitivity to. The soft ceiling is the theta-and-a-bit region; above about 1 a high-molecular-weight polymer does not dissolve at any composition and the run will say so rather than report a number'),
            'chi_polymer_solvent_b': ('-', 0.4, -5.0, 50.0, -0.5, 2.0, 'the same for solvent B, at 298.15 K'),
            'chi_solvent_a_solvent_b': ('-', 0.0, -5.0, 50.0, -1.0, 2.0, "solvent-solvent chi in the single-liquid rule's cross term -psi_A psi_B chi_AB. This is the ONLY term that lets a mixture behave unlike its components -- cosolvency, where two non-solvents dissolve what neither does alone, is entirely this term. At 0 the mixing rule is linear and the endpoint reference gate cannot discriminate the psi_A psi_B weighting, which the gate's own detail states"),
            'chi_enthalpic_fraction': ('-', 0.5, 0.0, 1.0, 0.0, 1.0, 'the fraction f_H of each declared chi that scales as 1/T, so chi(T) = chi_ref[(1-f_H) + f_H T_ref/T] with T_ref = 298.15 K. At 0 chi is temperature-independent, the Flory plot is exactly linear and the chi-recovery gate is machine precision; at 1 chi is purely enthalpic. This form is UCST-only -- chi falls monotonically with T -- so it cannot represent an LCST'),
            'chi_uncertainty': ('-', 0.05, 0.0, 5.0, 0.0, 0.3, "the caller's declared allowance on chi, propagated through the boundary solve by re-solving with BOTH polymer-solvent chi values shifted coherently, which is the worst case for a mixed solvent. THIS IS WHAT THE PUBLISHED INTERVAL IS. At 0 the observable carries not_established with the reason and the engine does NOT fall back on a floor -- a pre-registered band is an assumed error bar and there is no member of UNCERTAINTY_KINDS for one. 0.05 is the order of a chi read off a Flory plot; it is not a measurement made by this lane"),
            'degree_of_polymerization': ('-', 1000.0, 1.0, 10000000.0, 50.0, 100000.0, 'repeat units per chain, used ONLY in the spinodal chi_s = 0.5(1/phi1 + 1/(m phi2)) with m = N Vu/V1. The melting criterion itself drops the 1/N term, so the boundary is molecular-weight independent here and this parameter cannot move it'),
            'temperature_search_low_K': ('K', 200.0, 1.0, 2000.0, 150.0, 400.0, 'lower edge of the range the boundary is reported inside. A boundary outside the declared range is a named envelope refusal and is NOT extrapolated, because a dissolution temperature the experiment cannot reach is not an answer to the question asked'),
            'temperature_search_high_K': ('K', 800.0, 1.0, 2000.0, 300.0, 900.0, 'upper edge of that range. The soft ceiling is above the equilibrium melting point of every polymer on the shelf (PTFE, 605 K) and well below where any of them survives chemically'),
            'hansen_entropic_chi': ('-', 0.34, 0.0, 2.0, 0.2, 0.6, 'the entropic constant in the INDEPENDENT chi estimate chi_H = chi_s0 + a V1 (dDelta)^2/RT, whose boundary the published interval is widened onto. 0.34 is the conventional value for a polymer solution; the soft window spans the range different authors use, and the point of the second estimate is that it uses no declared chi at all'),
            'hansen_prefactor': ('-', 1.0, 0.0, 5.0, 0.5, 1.0, "the coefficient a in that estimate. 1.0 is plain regular-solution theory on Hansen's quadratic form; values near 0.6 are what correlations fitted to polymer solutions prefer, which is itself a statement about how firm this second estimate is"),
            'chi_model_spread_tolerance_K': ('K', 20.0, 0.0, 1000.0, 5.0, 100.0, 'boundary-temperature spread between the declared chi and the INDEPENDENT Hansen estimate above which the run is graded a FAILURE, with a warning band from half of it upwards, because past that width which chi model was used decides the answer rather than modifying it. THIS IS THE ONLY FAILABLE CONFRONTATION OF THE CHI MODEL AND IT DOES NOT READ chi_uncertainty: the default was 40 K, which an independent review measured at 22x the 1.86 K spread of the reference case, and it is 20 K here -- the size of the kinetic gap the exclusions already name, and a bar that fails on measured inputs (PET/DMSO at 54.95 K, PLLA/1,4-dioxane at 50.28 K, PEO/water at 297.92 K) while passing the sensible ones (defaults 1.86 K, PVDF/NMP 2.86 K, iPP/decalin 4.20 K, iPS/chloroform 7.73 K)'),
            'van_t_hoff_relative_tolerance': ('-', 0.001, 0.0, 1.0, 1e-08, 0.01, 'agreement required in the dilute limit against the classical cryoscopic closed form R Tm_c^2 x1/dH_u. Measured on the defaults: 1.192e-06, and the residual is the linearisation itself, which is O(dT/Tm_c)'),
            'heat_of_fusion_recovery_relative_tolerance': ('-', 0.001, 0.0, 1.0, 1e-08, 0.01, "agreement required between the shelf's published dH_u and the value recovered by running the literature's own Flory-plot inversion back through this engine's boundary curve. Measured on the defaults: 4109.417 against 4110 J/mol, 1.418e-04"),
            'chi_recovery_tolerance': ('-', 0.02, 0.0, 10.0, 1e-06, 0.2, "agreement required between that fit's slope and chi_mix(Tm_c), the temperature the dilute end of the plot sits at. Exact at chi_enthalpic_fraction = 0; measured 3.58e-03 at 0.5, where a temperature-dependent chi puts curvature into a plot that is only linear without it. Graded a warning, never a failure"),
            'exact_root_agreement_K': ('K', 1e-06, 0.0, 10.0, 1e-12, 0.001, 'agreement required between the closed form and the two independent root finders solving the criterion it claims to invert. Measured 1.41e-10 K (bisection) and 0.0 K (brentq). This is the gate that catches a sign slip in the chi phi1_eff^2 term of the SOLVED criterion, and it is the only one that does; the Gibbs-Thomson sign, the V1 mixing weights and the crystallinity direction are caught by three separate gates and not by this one'),
            'bisection_iterations': ('-', 40, 10, 200, 20, 80, "halvings in the finest rung of the own-written bisection tolerance ladder; the two coarse rungs are this over four and this over two, so the ladder measures the convergence of the rung actually used. The ladder is a DIAGNOSTIC and not the published interval: this engine's boundary is algebraic, so its numerical error is machine precision and publishing that as the uncertainty would be flattering and false"),
        },
        'observable': ('dissolution_boundary_temperature_K', 'K'),
    },
    'stick_slip_1dof': {
        'title': 'Coulomb stick-slip of a 1-DOF oscillator: the fractional force drop per slip event against its quasi-static closed form',
        'domain': 'contact_dynamics',
        'interpreter': LANE_PYTHON,
        'worker': str(WORKERS / 'stick_slip_1dof.py'),
        'library': 'none; from-scratch hybrid stick-slip integrator on scipy.integrate.solve_ivp',
        'scope': "A single mass on a tension-only linear spring, driven at constant velocity against a surface with a Coulomb friction law of two constant coefficients, with linear viscous damping to ground. The alternating stick and slip phases are integrated as a hybrid system -- the stick phase in closed form, the slip phase with DOP853 and a terminal zero-velocity event -- on the nondimensional equation X'' = max(0, D - X) - mu_k/(mu_s - mu_k) - 2 zeta X', and the fractional tension drop across one slip is compared against the quasi-static closed form r = 2 (1 - mu_k/mu_s) D(zeta) with D(zeta) = (1 + exp(-pi zeta/sqrt(1 - zeta^2)))/2, which the worker's docstring derives from the damped-oscillator solution rather than quoting. Measured against that closed form at the defaults: 0.9272030299 against 0.9272339465, 3.33e-05 relative, the whole of which is the residual of the quasi-static limit and not solver error. A second ladder in the drive rate itself measures that residual's convergence order at 1.0003 and Richardson-extrapolates to q = 0, recovering the closed form to 1.18e-09 relative. The published interval is that ladder widened onto the closed form and is therefore ONE-SIDED: low is the integrated value, high is the closed form, so it must be read as low/high and not as value +/- half_width.",
        "exclusions": [
            'One degree of freedom and one contact. A reader looking for the frictional instability of a structure -- squeal, mode coupling, flutter of a brake or a bowed string -- will not find it here: those need at least two coupled modes and this engine has one coordinate.',
            "A two-coefficient Coulomb law only. There is no rate-and-state friction, no velocity-weakening branch, no Stribeck curve, no dwell-time dependence of mu_s and no contact compliance. Stick-slip in this engine comes from mu_s > mu_k alone, so it cannot be asked whether an experiment's instability is instead rate-dependent.",
            'Linear spring and linear viscous damping. The spring is tension-only, which is the one nonlinearity present, and a run in which it would go slack before the mass re-sticks is refused rather than answered, because the closed form it is scored against assumes a bilateral spring.',
            'Quasi-static drive only. The continuous-sliding branch that takes over at high drive velocity, and the Hopf-like transition into it, are outside this engine; a drive fast enough to matter is refused against a dimensionless criterion and not silently extrapolated.',
            "No gate in this engine constrains the absolute distance between the answer and the closed form to better than quasistatic_residual_coefficient_max x Q, which is 2.827e-03 at the defaults -- 85 times the honest 3.334e-05 residual. That ceiling is new this round and it replaces an unbounded hole: every closed-form bar's measured term comes from the drive-rate ladder, whose steps scale with Q, so before the ceiling an error PROPORTIONAL TO q inflated the bar by exactly the factor it inflated the answer and nothing caught it. Measured, on the current file with the ceiling removed: force_drop_ratio x (1 + 30 q) publishes 0.9364750602 against 0.9272339465, 9.966e-03 relative, `supported`, escalation_required False, 36 passed / 0 failed, hash verifying, bar self-inflated 6.668e-05 -> 1.993e-02. With the ceiling it ends `contradicted`. What the ceiling still admits, re-measured this round: an error proportional to q survives to coefficient 8 on the force drop (2.633234955519721e-03 relative, 4.657 Q; coefficient 7 also survives at 2.299912736452144e-03, 4.068 Q) and to coefficient 7 on the peak speed (2.660519602411808e-03, 4.706 Q; coefficient 6 also survives at 2.32707746087465e-03, 4.116 Q), and ends `contradicted` from 9 (2.9665571745872985e-03, 5.247 Q) and 8 (2.993961743948841e-03, 5.295 Q) respectively. AND THAT WINDOW IS LINEAR IN A DECLARED KNOB, which is this engine's fourth instance of one defect class and is named here rather than claimed closed. Every figure above is the window at the DEFAULT quasistatic_residual_coefficient_max = 5. Until this round its RECOMMENDED range ran 2.0 .. 20.0, so a caller who never left the recommended envelope could widen both closed-form bars by a factor 4 over the default with no warning and no escalation. Measured before the change: peak_speed -> peak_speed * (1 + 30 q) inside the integrator with quasistatic_residual_coefficient_max = 20.0 and everything else default, through lane.run_one -- verdict `supported`, escalation_required False, 36 passed / 0 failed / 0 warning / 2 not_applicable, result_sha256 verifying, NO recommended-range warning anywhere, peak_speed_bar_relative held at exactly 20 Q = 1.1307923006737261e-02 (4.0 times the default's 2.8269807516843153e-03), and peak_slip_speed_m_per_s published as 0.028087933837154088 against its own closed-form secondary 0.027800760629838574 -- 1.0329688857767815e-02 relative, 31.65 times the honest 3.264107221417673e-04 peak residual. The RECOMMENDED maximum is therefore now 5.0, the unchanged default, so no caller inside the recommended envelope can widen either bar at all: measured after the change, that same mutation at 20.0 is `contradicted`, 35 passed / 1 failed / 1 warning / 2 not_applicable, escalation_required True, with quasistatic_residual_coefficient_max_within_recommended_range reporting `warning`; at 7.0 `contradicted` with the bar at 3.957773052358042e-03; at 5.0 `contradicted` with the bar at 2.8269807516843153e-03. THE HOLE IS NOT CLOSED, ONLY MOVED OUTSIDE THE RECOMMENDED ENVELOPE: the hard range is still 1e-03 .. 1e+09, a caller who declares 20.0 still gets the 1.1308e-02 bar and still ships that peak speed 1.0330e-02 wrong as `supported`, and what they now get instead of silence is a `warning` gate and escalation_required True -- a flag, not a refusal. The admitted relative error is exactly quasistatic_residual_coefficient_max x Q on either quantity, without limit, and no gate in this engine bounds it. For the PRIMARY observable the published interval brackets what the gate admits, because widen_to puts the closed form at one end of it: at the surviving coefficient-8 force drop the record publishes 0.9296755713432555 with interval [0.9272339465033783, 0.9296755716111628], half-width 1.2208125538922254e-03. For the PEAK SPEED it does not -- a secondary carries no interval in this contract, so nothing in the record brackets a peak speed up to 2.8e-03 wrong at the default and up to quasistatic_residual_coefficient_max x Q above it; what a reader has instead is the secondaries peak_slip_speed_m_per_s, closed_form_peak_slip_speed_m_per_s, drive_rate_extrapolated_nondimensional_peak_speed and nondimensional_closed_form_peak_speed, plus peak_speed_bar_relative, which says what the gate actually allowed. Raising quasistatic_number_max widens the ceiling with everything else: measured at drive_velocity = 5e-3 m/s with quasistatic_number_max raised to 1.0 (Q = 0.2827) the answer is 0.9093648601441426 against 0.9272339465033783, 1.927e-02 relative -- 578 times the default run's 3.334e-05 -- the peak slip speed is 17.71 % high, the ceiling out there is 1.413, and fifteen of the sixteen gates this worker emits pass while the sixteenth (refinement_ladder_is_a_usable_error_estimate) abstains by design: the measured order is 1.1543 and the predicted residual 1.854e-02, so the gap really is one predicted residual. It is NOT true, and an earlier version of this text said it was, that the consistency question and the accuracy question coincide while Q is small; at the default Q = 5.654e-04 the gate admits 2.827e-03 and the answer is 3.334e-05 from the limit. What bounds that 1.927e-02 in the record is the published interval, which covers the closed form by construction (half-width 9.825e-03 relative there against 1.546e-05 at the defaults), plus lane.py's recommended-range `warning` on quasistatic_number_max, which promotes escalation_required to True while the verdict stays `supported`. A reader who needs an absolute accuracy claim at large Q must read the interval and the closed-form secondary, not the gate list.",
            "Four further things no gate here constrains, named rather than implied. (1) The bar of `the_drive_rate_extrapolation_recovers_the_closed_form` still contains the reported value and cannot be made not to with three rungs -- the coarser Richardson estimate must use the first rung -- so an error in the reported value alone still widens that one bar. What stops that being read as a pass is not the bar but the ladder-health abstention: the same error moves the measured convergence order off 1 and the gate reports `not_applicable`, which escalates. Measured: a 5e-02 error in the reported ratio takes the order to non-finite and the gate abstains. (2) `the_drive_rate_ladder_is_a_usable_error_estimate` is asked about the drive-rate ladder's v/4 rung, not about the published value, and passes unchanged when the published value alone is corrupted; it answers the question its name asks and is not a statement about the reported number. (3) `the_peak_speed_drive_rate_extrapolation_recovers_the_closed_form`, added this round, has the same unavoidable self-reference as (1) for the same three-rung reason and is governed the same way, by the ladder-health abstention and not by its bar -- measured, the one-rung, two-rung and drive-rung peak-speed corruptions take that ladder's order to 9.2643 (a x1.05 error on the reported peak speed, alone or with the rung beside it), 3.2258 (the same at x1.0006 on two rungs) and -8.1911 (the drive-rate ladder's v/2 rung) and the gate abstains on all of them. It is also blind by construction to an error proportional to q, since extrapolating to q = 0 removes such an error with the residual: measured, it passes at 1.4e-05 relative on a peak speed 33.4 % wrong, which is what quasistatic_residual_coefficient_max is for. (4) `a_slip_event_terminated_in_a_re_stick` is emitted with a literal True on the success path -- its three failing emissions are real, but where it is emitted True it records only that control reached there. And two places where a gate here CAN fail on a CORRECT run, both conservative and both warned: solver_rtol at or below about 1e-11, where all three rtol rungs land in double-precision noise and the_tolerance_ladder_converged's monotonicity clause fails on an answer right to 14 digits (measured at 1e-13: steps 1.33e-15 then 1.11e-14, verdict `inconclusive` with escalation); and drive_velocity_m_per_s at the hard minimum 1e-15, where all three rungs of the DRIVE-RATE ladder sit in round-off and BOTH order gates fail on a correct answer (measured, everything else default: verdict `inconclusive`, escalation_required True, 30 passed / 2 failed / 1 warning / 5 not_applicable, value 0.9272339465035553, which is 1.9086e-13 relative from the closed form). The second was not named until this round, and the new peak-speed order gate inherits it.",
            'Underdamped only. At zeta >= 1 there is no slip EVENT -- the released mass creeps onto the kinetic equilibrium and its velocity never returns to zero at finite time -- so the observable does not exist rather than being inaccurate.',
            'Dry friction with constant normal load. No lubrication, no wear, no thermal softening of the interface, no normal-load modulation and no out-of-plane motion.',
            "Deterministic and single-event. The observable is one slip's force drop, not a distribution over a heterogeneous interface, and nothing here is stochastic: there is no asperity statistics and no Gutenberg-Richter-style event-size spread.",
            'This engine carries no elasticity field. It is a lumped oscillator; `skfem_elasticity` holds the continuum side and has no mass matrix, so neither of them answers a frictional-contact continuum question.',
        ],
        "params": {
            'mass_kg': ('kg', 1.0, 1e-12, 1000000000.0, 1e-06, 10000.0, 'sliding mass; enters the answer only through the dimensionless drive rate v/(Delta omega) with omega = sqrt(k/m)'),
            'spring_stiffness_N_per_m': ('N/m', 100.0, 1e-09, 1000000000000000.0, 0.01, 1000000000.0, 'drive-spring stiffness, tension-only'),
            'normal_load_N': ('N', 1.0, 1e-12, 1000000000000.0, 1e-06, 1000000.0, 'constant normal load pressing the mass onto the surface'),
            'mu_static': ('-', 0.6, 1e-09, 10.0, 0.05, 2.0, 'static friction coefficient; the tension at slip onset is mu_s times the normal load'),
            'mu_kinetic': ('-', 0.3, 0.0, 10.0, 0.0, 2.0, 'kinetic friction coefficient; mu_k >= mu_s is admitted by the hard bounds on purpose so the run reaches the envelope gate that names the refusal rather than being rejected as a bad number'),
            'damping_ratio': ('-', 0.05, 0.0, 10.0, 0.0001, 0.5, 'viscous damping ratio zeta, so c = 2 zeta sqrt(k m); zeta >= 1 is admitted by the hard bounds so the overdamped refusal is a named envelope gate and not a bounds rejection'),
            'drive_velocity_m_per_s': ('m/s', 1e-05, 1e-15, 1000.0, 1e-09, 0.01, 'constant driver velocity; the quasi-static limit is v -> 0 and the residual is first order in it, measured at 0.0590 Q over four decades (0.0607, 0.0591, 0.0590, 0.0590 at v = 1e-3, 1e-4, 1e-5, 1e-6). At the HARD minimum 1e-15 all three rungs of the drive-rate ladder sit in round-off and BOTH order gates fail on a correct answer: measured, everything else default, verdict `inconclusive`, escalation_required True, 30 passed / 2 failed / 1 warning / 5 not_applicable, 0.66 s, value 0.9272339465035553, which is 1.9086e-13 relative from the closed form -- right to 12 digits and reported as inconclusive. Conservative and warned, not a leak, and the reason the recommended minimum is 1e-9'),
            'slip_events': ('-', 3, 1, 200, 1, 20, "stick-slip cycles to integrate; the observable is the LAST one's drop and the spread across them is published as a diagnostic, because every onset state is identical by construction and no input makes that spread nonzero"),
            'solver_rtol': ('-', 1e-06, 1e-13, 0.001, 1e-09, 0.0001, 'coarsest rung of the solve_ivp tolerance ladder; the other two are this divided by 1e3 and 1e6, and the published interval is built from the two finest'),
            'quasistatic_number_max': ('-', 0.02, 1e-09, 1.0, 0.0001, 0.05, 'ceiling on Q = (driver advance during one slip)/(slip distance); above it the driver reloads the spring appreciably mid-slip and the run is refused as not quasi-static. The hard max is 1.0 and the recommended max 0.05 on purpose: nothing becomes undefined at Q = 0.1, the answer merely stops being the quasi-static one, and every closed-form bar in this engine scales with Q, so raising this knob widens the bars along with the error it admits -- at Q = 0.283 the answer is 1.93e-02 from the closed form with all gates passing. See the matching exclusion; that is a documented hole, not a guarded one'),
            'closed_form_tolerance_in_predicted_residuals': ('-', 2.0, 1.01, 10000.0, 1.2, 10.0, "admissible gap to the closed form, in units of the remaining residual the drive-rate ladder itself PREDICTS at the reported rung (four times the step between its SECOND and THIRD rungs, for the first-order convergence it measures -- the algebraically equal form 2 x its first step was withdrawn because the reported value is one of that difference's two terms, so an error in it inflated its own bar 29-fold and the gate still passed), floored at ten times the tolerance ladder's COARSER step over the closed form. That floor was itself ten times the published half-width over |r| until a second review measured it: the half-width comes from the ladder's two FINEST rungs, one of which is the reported value, and a 5e-02 error in that value alone drove the floor from 1.44e-09 to 2.4e-01 and turned a hard failure into a `not_applicable`. Measured after the change: the same mutation fails the gate, bar 6.668e-05 against a gap of 4.996e-02. Stating it in units of Q instead was wrong and is the defect this default records: the Q coefficient runs 0.0590 at zeta = 0.05 to 0.2928 at zeta = 0.4 (0.2928083443201779 at mu_k/mu_s = 0.5 and 0.2931682575700128 at 5/6), so a 0.2 Q bar calibrated at the default damping reported `contradicted` on a correct zeta = 0.4 run whose answer, 0.6267460816031151 against a closed form 0.6269133609900543, is right to 2.668e-04. An earlier version of this text put that zeta = 0.4 coefficient at 0.37; it does not reproduce and is withdrawn -- the worker docstring has carried the correction since the previous round and this entry did not, so the two shipped files contradicted each other"),
            'peak_speed_tolerance_in_predicted_residuals': ('-', 2.0, 1.01, 10000.0, 1.2, 10.0, "same, for the interior peak-slip-speed check, against that quantity's OWN predicted residual on the same ladder (its v/2 and v/4 rungs); its quasi-static residual is about ten times the force drop's, so it cannot share the force drop's bar. Its floor was the defect a second review blocked on: 10 x the tolerance ladder's FINEST step over the REPORTED peak speed, which a 5 % error in that reported peak speed inflated from 2.01e-11 to 4.76e-01 -- 9.5x the error itself, 730x the honest bar -- so the record came out `supported`, escalation False, all 32 gates passing, publishing a peak speed 5 % wrong. The floor is now 10 x the ladder's COARSER step, capped at the declared tolerance_ladder_tolerance, and both terms are normalised on the nondimensional closed-form peak speed (the predicted-residual term was still normalised on the drive-rate ladder's v/4 rung until this round). At the defaults the floor is 6.34e-07 against a bar of 6.53e-04, and the same mutation FAILS the gate. What must NOT be read into that: an earlier version of this text claimed that neither the bar nor its scale could then move with the quantity under test. That was false and is withdrawn. Both terms are outputs of the integration and an error reaching the rungs they are built from moves them -- measured on the current file, the two-rung tolerance-ladder error moves the floor 6.34e-07 -> 1.00e-06, the same error at tolerance_ladder_tolerance = 1e-04 moves it to 1.00e-04, and a v/2-rung drive-rate error moves the predicted-residual term 3.26e-04 -> 2.00e-01 (x614). What is true is that both movements are now bounded above by two quantities containing no integration output: tolerance_ladder_tolerance, which caps the floor, and quasistatic_residual_coefficient_max x Q, which caps the predicted-residual term. Every one of those mutations ends `contradicted`. The peak speed's own drive-rate ladder is also gated now, by the_peak_speed_residual_is_first_order_in_the_drive_rate and the_peak_speed_drive_rate_extrapolation_recovers_the_closed_form; before this round nothing in the engine asked anything of it"),
            'energy_balance_tolerance': ('-', 1e-06, 1e-14, 1.0, 1e-10, 0.001, 'admissible relative residual of spring work minus friction minus viscous dissipation minus kinetic-energy change over one slip; reached 2.07e-14 at the default finest rung'),
            'tolerance_ladder_tolerance': ('-', 1e-06, 1e-14, 1.0, 1e-10, 0.0001, "the ladder's last relative step must be below this AND no larger than the step before it, so a ladder that has stopped shrinking cannot be read as converged. It now also gates the PEAK-SPEED tolerance ladder, which nothing constrained before -- `the_peak_speed_tolerance_ladder_converged`, the closure of the asymmetry that let the peak-speed bar be inflated by the peak speed. That gate carries the below-this clause ONLY: the no-larger-than-before clause is not mirrored because it fires on healthy input there (at solver_rtol = 1e-3 the peak-speed steps are 1.97e-08 then 6.34e-08, non-monotone because the probe grid's interpolation error does not shrink with rtol, on a run that is right and whose force-drop ladder IS monotone). Note also that at solver_rtol at or below about 1e-11 all three rungs sit in double-precision noise and the force-drop gate's monotonicity clause can fail on a correct answer: measured at 1e-13, steps 1.33e-15 then 1.11e-14, verdict `inconclusive` with escalation. Conservative, not a leak, and the reason the recommended minimum is 1e-9. Finally, THIS tolerance (one times it, not ten times it) is the CAP on both closed-form bars' solver floors: a floor taken from ladder rungs can still be inflated by an error that carries two neighbouring rungs with it (measured on the current file with the cap removed: the reported peak speed and the rung beside it both +5 % leave the ladder step at 2.107e-11, drive the floor to 5.002e-01 and `peak_slip_speed_matches_the_closed_form` reports `passed` on a peak speed 5 % wrong), and since these two gates already require each ladder's last step to be below this tolerance, no wider floor describes a resolution this record admits to. The cap was TEN times this tolerance for one round, and ten times was not a cap: the RECOMMENDED maximum here is 1e-04, so a caller who never left the recommended envelope could reach a ceiling of 1e-03 on a self-inflated peak-speed floor, above the honest peak-speed bar of 6.53e-04, and walk an error out through the gap with no warning of any kind. Measured by restoring the ten-times cap on the current file: a two-rung peak-speed error of 6e-04 relative at tolerance_ladder_tolerance = 1e-04 gives floor and bar 1.00e-03 and the peak-speed gate reports `passed` (that run came out `supported`, escalation False, all 33 gates passing and no recommended-range warning on the round-2 file; on the current one the new order gate fires). With the cap at one times the tolerance the floor is 1.00e-04, the bar stays at 6.53e-04 and the run ends `contradicted` at both 1e-04 and the default 1e-06. At the defaults the cap does not bind (floors 3.25e-08 and 6.34e-07 against a cap of 1e-06)"),
            'convergence_order_tolerance': ('-', 0.2, 0.001, 2.0, 0.02, 0.5, 'admissible deviation of the MEASURED convergence order in the drive rate from the expected 1; halving the drive twice at the finest tolerance measures it on the run in hand, which is what licenses stating the other bars in units of Q'),
            'quasistatic_residual_coefficient_max': ('-', 5.0, 0.001, 1000000000.0, 2.0, 5.0, "ceiling on the residual coefficient (relative gap to the closed form, divided by Q), and the ONLY term of either closed-form bar that is not an output of an integration: Q is the caller's drive velocity times the closed-form slip duration over the closed-form slip distance, and this is a declared knob, so together they bound how far a bar can be widened by an error that also contaminates the ladder the bar is measured from. It exists because both surviving mutations of the round-2 file were errors PROPORTIONAL TO q injected into the integrator, which is a perfectly first-order sequence and therefore invisible to every order check, every Richardson check (extrapolating to q = 0 removes the bug with the residual) and every ladder-step check, while inflating the predicted residual by exactly the factor it inflates the answer: measured on the current file with this ceiling removed, peak_speed x (1 + 1000 q) publishes a peak slip speed 33.4 % from its own closed-form secondary and force_drop_ratio x (1 + 30 q) publishes a primary 9.966e-03 from the closed form, both `supported`, escalation_required False, 36 passed / 0 failed, hash verifying, with the bars self-inflated to 6.675e-01 and 1.993e-02. With the ceiling in place both end `contradicted`. The default 5 is a loose order-of-magnitude bound and not a calibration: the honest coefficient is a function of zeta and mu_k/mu_s only and is O(1) because Q is itself the driver's advance over the slip distance, and over the points measured -- a 96-point grid of zeta in 0 .. 0.95 against mu_k/mu_s in 0.5 .. 0.98, drive velocity 1e-07 to 1e-02 m/s (Q from 5.654e-06 to 0.5654) and the study's 119 answered records -- it DID NOT EXCEED 0.3729 for the force drop (zeta = 0.75, mu_k/mu_s = 0.98: 0.37289762798750137) or 0.674 for the peak speed, so 5 leaves 13.4x and 7.4x headroom and bound on no healthy run in that sweep (tightest margin 3.9155x: the peak-speed bar 1.6718e-02 against a ceiling of 6.5460e-02 at zeta = 1e-04, mu_k/mu_s = 0.98, where Q = 1.3092e-02). An earlier version of this text said the coefficient `never exceeds 0.359` and that 5 leaves `13.9x`; the blanket claim and both numbers are withdrawn -- 0.359 is exceeded at zeta = 0.75 inside the range that sentence declared, and what is stated here is a maximum over listed points, not a bound. THE RECOMMENDED MAXIMUM OF THIS KNOB WAS 20.0 AND IS NOW 5.0, which is the default, so no caller inside the recommended envelope can widen either closed-form bar at all. That is the fourth instance in this engine of one defect class -- a cap that can be walked outward inside the recommended envelope -- and it is the same closure tolerance_ladder_tolerance got when its 10x cap became 1x. Measured before the narrowing: peak_speed x (1 + 30 q) inside the integrator with this knob at 20.0 and everything else default came out `supported`, escalation_required False, 36 passed / 0 failed / 0 warning / 2 not_applicable, hash verifying, NO recommended-range warning anywhere, with the peak-speed bar held at exactly 20 Q = 1.1307923006737261e-02 (4.0x the default's 2.8269807516843153e-03) and peak_slip_speed_m_per_s published as 0.028087933837154088 against its own closed-form secondary 0.027800760629838574, 1.0329688857767815e-02 relative, 31.65 times the honest 3.264107221417673e-04 peak residual, on a secondary that carries no interval. Measured after it: the same mutation at 20.0 is `contradicted`, 35/1/1w/2, escalation_required True, with quasistatic_residual_coefficient_max_within_recommended_range reporting `warning`; at 7.0 `contradicted` with the bar at 3.957773052358042e-03; at the default 5.0 `contradicted` with the bar at 2.8269807516843153e-03. THE HOLE IS NOT CLOSED, ONLY MOVED OUTSIDE THE RECOMMENDED ENVELOPE: the hard range is still 1e-03 .. 1e+09, a caller who declares 20.0 still gets the 1.1308e-02 bar and still ships that peak speed 1.0330e-02 wrong as `supported`, and what they now get instead of silence is a `warning` gate and escalation_required True -- a flag, not a refusal. The admitted relative error is exactly this knob x Q on either quantity, without limit, and no gate here bounds it. All 129 records of studies/stick_slip_connector_margin resolve this knob to the unchanged default 5.0 and none supplies it, and lane.envelope_gates prints only `name=value unit` on a `passed` recommended-range gate, so the narrowing moved no gate status, no gate detail and no result_sha256 in the study -- measured record by record, not assumed. The bar is min(tolerance x predicted residual, this x Q), THEN floored, because at a very slow drive this x Q falls below what the integrator resolves"),
            'extrapolation_tolerance_in_predicted_residuals': ('-', 2.0, 1.01, 10000.0, 1.2, 10.0, "admissible gap between the q -> 0 Richardson extrapolation of the drive-rate ladder and the closed form, in units of the difference between that extrapolation and the one from the ladder's coarser pair -- the size of the O(Q^2) term neither removed, measured on the run in hand"),
        },
        'observable': ('stick_slip_force_drop_ratio', '-'),
    },
    'slab_mode_eigengate': {
        'title': 'Guided TM modes of a uniaxial slab on a substrate as a 1-D transcendental eigenproblem, confronted with the exact closed-form inversion, the isotropic retarded limit, the non-retarded asymptote and an independent finite-difference eigensolve of the same differential equation',
        'domain': 'electromagnetics',
        'interpreter': LANE_PYTHON,
        'worker': str(WORKERS / 'slab_mode_eigengate.py'),
        'library': 'none; from-scratch 1-D eigensolver on hand-rolled bisection, plus a hand-rolled finite-difference eigensolve (LDL^T inertia count for the eigenvalues, inverse iteration by the Thomas algorithm for the eigenvectors), with numpy used only for array assembly and the depth-profile quadrature',
        'scope': "The TM (p-polarised) guided-mode dispersion of one uniaxial slab of thickness d with in-plane permittivity eps_t and out-of-plane eps_z, on an isotropic substrate under an isotropic cover, at one real frequency. The anisotropic wave equation gives k_z^2 = k0^2 eps_t (1 - N^2/eps_z) inside the slab and a_j = k0 sqrt(N^2 - eps_j) outside, and the two TM boundary conditions -- H_y and (1/eps) dH_y/dz continuous -- give tan(k_z d)(p^2 - q_c q_s) = p(q_c + q_s) with p = k_z/eps_t, q_j = a_j/eps_j, which for a vacuum cover is tan(k_z d)(p^2 - a1 a3/eps_s) = p(a1 + a3/eps_s). That form is solved in its pole-free equivalent k_z d = l pi + atan2(q_c, p) + atan2(q_s, p) by bisection on a bracket derived from the window, continued in thickness from a limit where the root is known analytically -- the closed-form cutoff thickness for eps_z > 0, the non-retarded closed form for eps_z < 0. The published branch is classified from its depth profile's node count and never from the root index. FOUR references, and they are not equally independent: the exact closed-form inversion of the dispersion relation for the thickness that supports a chosen index, and the exact retarded three-layer dispersion in the isotropic limit on a fixed internal leg (eps 4.0 on eps 2.25 at 1.55 um, N = 1.8 recovered to 3.5e-13 relative), BOTH of which invert the same equation through the same k_z and phase-deficit code as the answer and so test the root finder rather than the equation; the non-retarded beta ~ 1/d ladder of a hyperbolic slab, which does not share k_z but exists only for eps_out_of_plane < 0; and a finite-difference eigensolve of the differential equation itself, -d/dz((1/eps_t) dH/dz) - k0^2 H = -(beta^2/eps_z) H, on a flux-conservative interface-aligned grid with beta^2 taken as an eigenvalue by inertia counting, which shares no line with the transcendental form and is the only one of the four that a systematic error in the dispersion relation cannot cancel out of (Richardson-extrapolated from 200 and 400 cells across the slab it reproduces the reference case to 3.7e-11 relative). That fourth leg is COST-CAPPED and therefore not universal: its box must hold the mode's evanescent tail, whose length diverges as a slab approaches its cutoff, so above fd_max_total_cells the leg is refused before it is built and its gate reports not_applicable with the required cell count. The band in which that happens, and what is unconstrained inside it, is named in the exclusions rather than left to be inferred.",
        "exclusions": [
            'REAL PERMITTIVITIES ONLY. There is no loss anywhere in this engine, so there is no linewidth, no propagation length, no quality factor and no leaky or quasi-bound root. A polariton whose damping matters is outside this, and the guided indices here are the lossless limit of the real ones rather than an approximation to them.',
            'ONE SLAB AND ONE SUBSTRATE. No multilayer stack, no buffer or spacer layer, no metallic back reflector and no second anisotropic film. A supported-film measurement with an oxide underlayer is three interfaces, not two.',
            'TM ONLY. TE modes of a uniaxial slab with the axis along z see only eps_t and obey a different, simpler dispersion relation; nothing here is a statement about them, and a measurement that mixes polarisations is not one run of this engine.',
            'ONE FREQUENCY, NON-DISPERSIVE. The permittivities are numbers the caller supplies, not functions of frequency, so a polariton BAND or a group velocity is many runs of this engine and a finite difference between them, never one record. Nothing here differentiates the dispersion relation.',
            'eps_in_plane MUST BE POSITIVE, and this is a refusal rather than a limit. With eps_t < 0 the quantity p = k_z/eps_t changes sign, both branch phases move from (0, pi/2) into (pi/2, pi), the node count stops being the branch label, and the surface-polariton pair appears alongside the volume branches. That is a different engine and this one refuses the request instead of mislabelling its roots.',
            "A HYPERBOLIC SLAB (eps_z < 0) HAS A BACK-BENT SECOND ROOT PER BRANCH once it is thick enough that k_z(n_sub) d already exceeds the phase deficit at the substrate light line, and the two roots have the SAME node count, so the field does not separate them either. Only the continuation from the analytic limit decides which one is meant. Measured on the shipped defaults: branch l = 0 has one root up to about 730 nm, two between 730 nm and about 1148 nm, and none above -- the pair annihilates at a fold and the mode ceases to exist as a bound state. Above the fold the engine refuses the run as out of envelope rather than reporting one of a merging pair. An earlier version of this entry claimed the refusal band widens as branch_scan_points falls; that was never measured and it is not true. Measured at 600 and at 6000 scan points the boundary does not move at all -- 1148 nm is answered and 1149 nm refused at both -- and a direct 400001-point scan of the branch function puts the fold between 1148.7 and 1149 nm (its minimum is at scan noise, 6.4e-08 at 1148.0 nm and 2.3e-08 at 1148.7 nm, and jumps to 2.8e-05 at 1149.0 nm), so the refusals at 1149 nm and above are physically correct rather than conservative and no false refusal has been constructed. What a caller near the fold does need is CONTINUATION STEPS, and ONLY those: an earlier version of this entry said 1148 nm 'needs continuation_steps = 400 as well as branch_scan_points = 6000', and the second half of that is not true. Measured all four ways: continuation_steps = 400 at the DEFAULT 600 scan points is supported at 2.0163783108094346 +/- 0.050702637448453935; branch_scan_points = 6000 at the default 48 steps is inconclusive on the step guard; the defaults alone are inconclusive on the step guard; and both together are supported at 2.0163783108094337 +/- 0.05070258590567678. The scan points change the answer only in its sixteenth digit and the half-width in its eighth, and they change no verdict. A golden case should still pin both, so that the recorded digits are reproducible, but the step count is the one that is load-bearing.",
            'THE NON-RETARDED ASYMPTOTE DOES NOT EXIST FOR eps_out_of_plane > 0. For an ordinary anisotropic dielectric slab k_z is imaginary in the k0 -> 0 limit and there is no electrostatic guided branch to be an asymptote of, so that reference gate reports itself not_applicable on every such run. One of the four reference confrontations is therefore absent for a dielectric slab and present for a hyperbolic one, and it happens to be the one of the first three that does NOT share the k_z implementation -- which is why the finite-difference leg matters most on exactly the dielectric case. See the next exclusion.',
            "A SYSTEMATIC ERROR IN THE DISPERSION RELATION SMALLER THAN ABOUT ONE PART IN 10^6 IS NOT CONSTRAINED BY ANY GATE HERE, and this is a hole rather than a limit, so it is named. The closed-form inversion and the isotropic-limit legs both compute their reference THROUGH the same Slab.kz and Slab.phase_deficit that produce the answer, so an error in either cancels between the two sides exactly; the electrostatic leg does not, but it is not_applicable for eps_out_of_plane > 0; the two field-level physical gates bite only at their own 1e-5 and 1e-6 tolerances; and the finite-difference eigensolve, which is the sharp one, is limited by its own O(h^2) convergence to the 1e-6 declared in fd_check_tolerance (worst legitimate gap observed on any case: 1.077e-07, at 1148 nm). WHERE EXACTLY IT ESCAPES, LOCATED BY MUTATION THIS ROUND: scaling Slab.kz by 1 + 1e-6 is CAUGHT -- the reference case publishes 37.07372315011136, 1.28e-06 relative and 20.1 published half-widths out, and the FD gate FAILS at 1.283e-06 with its refinement ratio still 5.745, verdict inconclusive. The escape sits just under that bar: 1 + 7e-7 on Slab.kz publishes 37.0737374249761, which is 8.984e-07 relative and 14.1 published half-widths from the true 37.07377073297515, with verdict `supported`, escalation_required FALSE, ZERO failed gates, and the FD gate PASSING at a gap of 8.984e-07 against its own 1e-6 bar (ratio 5.04). THIS HOLE IS OPEN AND IS NOT CLOSED IN THIS ROUND, and it is not closable by tightening fd_check_tolerance alone, because that bar already sits at the FD leg's own O(h^2) error on the default grid -- it needs a sharper independent reference. For the historical record: before the finite-difference leg existed, 1 + 1e-6 came back `supported` on all sixteen gates, and 1 + 1e-5 on the 900 nm dielectric case came back `supported` on fifteen with the answer fifty half-widths out (re-run this round on the current code, 1 + 1e-5 there is now inconclusive with the FD gate failing at 1.718e-06). A caller who needs better than a part in 10^6 must raise fd_reference_cells and lower fd_check_tolerance together, re-run, and read the refinement ratio in that gate's detail rather than its status. Note also what the finite-difference leg does NOT decide: it confronts the equation, not the branch choice. Both roots of a fold pair are genuine eigenvalues of the same operator with the same node count, and that was RE-MEASURED this round because the cost cap invalidated the thickness an earlier version of this exclusion quoted. With the selection in track() (the inline min(roots, key=lambda r: abs(r - n_prev))) mutated to roots[0]: at d = 900 nm the engine publishes the low root 1.4823990061802812 and the FD gate PASSES it at 2.475e-11 relative with a refinement ratio of 4.00, and at d = 1000 nm it publishes 1.542808907251613 and the gate passes at 1.082e-10 -- in both cases while the step guard, the naive-tracker gate and both inversion gates FAIL and the verdict is inconclusive. WITHDRAWN AND CORRECTED: this exclusion used to say the same mutation at d* = 765.687 nm made that gate pass 'at 2.71e-11 on the wrong root 1.4505438'. On the code as shipped it does not pass there -- it is NOT_APPLICABLE, because the low root 1.4505438248244011 sits a hair above the substrate light line sqrt(eps_s) = 1.4491377, the three boxes come to [103792, 207583, 16466] cells and the largest is over fd_max_total_cells = 100000. The hop is still caught there (same four gates failed, inconclusive, published 1.4505438248244011); only the sentence was stale. Root-hopping and a wrong dispersion relation are different errors and each has its own gates. What that leg no longer does is abstain on a LARGE error: its scan window runs from the substrate light line to 1.3 x the published index for eps_out_of_plane < 0, so a published index more than about 30 % below the true eigenvalue used to leave the scan empty, which the leg reported as 'box not built' and the gate as not_applicable -- the gate switching itself off on exactly the errors it exists for. Measured at Slab.kz x 1.5 (published 21.4819469478 against a true 37.0737707) and x 2.0. An empty scan is now re-run over a tight window around the published root at eight times the density, and if that finds nothing the gate FAILS: both mutations now come back contradicted.",
            'FOR A BARELY BOUND SLAB THE FINITE-DIFFERENCE LEG DOES NOT RUN, AND FOR eps_out_of_plane > 0 THAT LEAVES NO GATE AT ALL ON THE DISPERSION RELATION. This is a hole, not a limit, and it is the price of bounding the leg\'s cost. The box has to hold the mode\'s evanescent tail: each padding side needs fd_padding_decay_lengths/(a_j h) cells with h = d/fd_reference_cells and a_j = k0 sqrt(N^2 - eps_j), and a_j GOES TO ZERO as a mode approaches its cutoff and stops being bound, so the cell count diverges on an ordinary thin dielectric slab while the answer itself stays a millisecond of bisection. RE-MEASURED THIS ROUND on this machine, because an earlier version of this exclusion quoted wall times from another one and one verdict wrongly. Uncapped on the eps_t = 4.0 / eps_z = 6.25 / 1.55 um leg (default eps_substrate = 2.1, closed-form cutoff printed as 181.684 nm), coarse-grid cells and the whole request\'s wall time: 885 cells / 0.40 s at 900 nm, 5,115 / 0.72 s at 300 nm, 70,321 / 5.12 s at 190 nm, 439,095 / 28.4 s at 183 nm, and 3,262,015 / 757.7 s at 181.6845 nm. THAT LAST NUMBER CORRECTS A CLAIM: 757.7 s is 84 % of the lane\'s 900 s worker budget and the request FINISHED, so `budget_exceeded` was not observed on this machine and is no longer claimed -- a slower machine or a thinner slab would go over, which is still why the cap exists. A SECOND CORRECTION: 181.6845 nm is INCONCLUSIVE, not supported, because the step guard reports an infinite fractional step at step 1 and the tangent residual is 3.629e-08 against 1e-10; there the cap buys back 757 s of runtime, not a verdict. 190 nm and 183 nm ARE supported with escalation_required = true. fd_max_total_cells now refuses the box before it is built (183 nm: 28.4 s -> 0.31 s; 181.6845 nm: 757.7 s -> 0.31 s), the gate reports not_applicable with the required cell count, and the run raises escalation_required. THE PRICE, NAMED: on that dielectric leg the cap bites at and below 193.4 nm -- boundary located by scanning, 100,338 cells at 193.4 nm refused against 99,503 at 193.5 nm built, i.e. within 6.45 % of cutoff, correcting an earlier "below about 194 nm ... about 7 %" -- and in that band NOTHING in this engine constrains a systematic error in Slab.kz or Slab.phase_deficit -- the two inversion legs cancel it exactly, the electrostatic leg is not_applicable because eps_out_of_plane > 0, and only the two field-level gates at their own 1e-5 and 1e-6 bars remain. A factor 1 + 1e-6 on Slab.kz is worth 1.28e-06 relative in the published index, 20.1 published half-widths. The gate is deliberately NOT added to the lane\'s INAPPLICABLE_BY_DESIGN set, because a barely-bound slab is an unusual request rather than the healthy default path and the flag should fire. Both escapes are caller parameters and both were RE-RUN this round at 190 nm: fd_max_total_cells = 2e6 restores the gate (supported, FD gate passed, 5.12 s) and so does fd_reference_cells = 100 (supported, FD gate passed, 2.91 s), on the identical value 1.4498804576571662. The worst bounded cost found anywhere at the default cap is 3.76 s, at 193.5 nm on a 99,503-cell box, against 0.59 s for the reference case on its 5,555-cell box; an earlier version said 6.6 s at 195 nm, and 195 nm measures 3.34 s. FOR eps_out_of_plane < 0 THE BAND IS NARROWER BUT NOT ABSENT, AND IT IS THE FOLD PAIR. An earlier version of this exclusion said \'no hyperbolic case run so far has hit the cap, the widest being the 1148 nm fold case at 11,084 cells\'. The 11,084 is correct for the PUBLISHED root and the rest understated the cap, so the interaction was measured with fd_box_cells on the hyperbolic defaults (eps_t = 4.9, eps_z = -3.0, eps_s = 2.1, vacuum, 12.5 um, l = 0, fd_reference_cells = 200, fd_padding_decay_lengths = 12, all three boxes priced as fd_reference prices them). (i) ON THE PUBLISHED (HIGH) ROOT THE CAP NEVER BITES in the range this engine answers: 400 thicknesses scanned from 1 nm to 1148.7 nm give a largest box from 5,547 cells (50 nm) to 11,312 cells (1148.7 nm; 11,084 at 1148 nm), against the 100000 cap -- about a factor 8.8 in hand at the worst point. (ii) ON THE LOW MEMBER OF THE FOLD PAIR IT BITES OVER ROUGHLY 730-805 nm, which contains the engine\'s own reference-1 thickness d* = 765.687 nm. Above the pair onset at 730.03 nm that root sits a hair over the substrate light line sqrt(eps_s) = 1.4491377 (1.4491377 at 730.03 nm, 1.4505438 at 765.687 nm, 1.4545586 at 800 nm), so a_substrate is nearly zero and the box diverges for the same reason it does at a dielectric cutoff, inside a slab that has no cutoff: 13,093,563 cells at 730.03 nm, 7,504,686 at 731, 2,456,504 at 733, 207,583 at 765.687, 106,843 at 800, and 99,823 at 805 nm, which is the first one under the cap -- boundary between 804 nm (101,152, refused) and 805 nm (99,823, built); 44,076 by 900 nm and 12,139 by 1148 nm. (iii) WHAT IT COSTS: the low root is only reached by a root HOP, so 730-805 nm is exactly where the FD leg cannot confirm-or-deny a hopped answer -- but it does not leave the hop unopposed (measured at d* = 765.687 nm with track() mutated to roots[0]: four gates fail and the verdict is inconclusive), and unlike the eps_out_of_plane > 0 case the electrostatic leg IS applicable there and passes its rate test. What is lost in that band is the one reference sharing no line with the transcendental form, so a systematic error in Slab.kz is again constrained only at the field-level gates\' 1e-5 and 1e-6 bars, worth 1.28e-06 relative (20.1 published half-widths) on the reference case. The same two escapes apply.',
            "THE INDEPENDENT ENUMERATOR'S SCAN WINDOW USED TO BE READ OFF THE TRACKER IT CHECKS. It was n_max_enum = max(branch_roots) * 1.05, i.e. a completeness check searching a range set by the very output whose completeness it certifies, which cannot see a branch the tracker missed entirely. The upper end is now the LARGER of that and a bound that never touches the tracker: sqrt(eps_out_of_plane) for a dielectric slab (the hard top of the bound window, with nothing above it) and 1.1 x the non-retarded closed form of the highest branch asked for, for a hyperbolic one. Taking the larger means the window can only grow, so no request loses a root it used to find, and the gate's detail prints both candidates and which one won. The condition was also only half a completeness test -- it asked the enumerator to find AT LEAST as many roots as the tracker produced, which a tracker returning three of four branches satisfies -- so the gate now also requires every node-count LABEL the enumerator finds below the number of branches REQUESTED to be matched by a tracked root. Labels rather than positions, so the fold pair (two genuine roots with the same node count, owned by the multiplicity gate) does not trip it, measured passing at 1148 nm and 1135 nm; and requested rather than delivered, so branches_to_enumerate = 1 on a dielectric slab whose window holds two does not trip it either, measured passing at 1, 4 and 8. Mutation-tested: with the branch loop cut short so the tracker silently returns three of the four branches asked for, the gate FAILS and names label 3 at 183.83443 -- while the same mutation under the OLD tracker-set window comes back `supported` with no failed gate, which is the measurement that makes the window change load-bearing rather than cosmetic. ONE PUBLISHED NUMBER MOVED: the same enumeration_grid_points now span a slightly wider window, so the enumerator's own root shifts at its bisection tolerance and the interval that is widened onto it shifts with it. The reference-case half-width goes from 2.3634364474389713e-06 to 2.3634264252336834e-06, a change of 1.0e-11 in N and seven orders below the half-width itself, measured by reverting that one line; the published value 37.07377073297515 and every other case's value and verdict are unchanged. What this does NOT fix: the enumerator still shares Slab.kz and Slab.f_tan_cleared with the tracker, so it confronts the root finder and not the equation. Only the finite-difference leg does the latter.",
            "THREE REACHABLE INPUTS MAKE GATES FAIL ON PHYSICS THAT IS FINE, all of them in the conservative direction -- a correct answer comes back inconclusive, never the reverse -- and all three RE-RUN this round with their FULL failed-gate lists, because an earlier version of this exclusion named only the finite-difference gate and two of the three runs are dirtier than that. (1) fd_padding_decay_lengths = 2.0, its declared hard floor, on the reference case: gap 9.693e-03, ratio 0.9945 (the box is too SHORT, and because both grids are truncated at the same physical width, refining cells cannot shrink that error, so the ratio collapses to 1 and looks exactly like a wrong root). FAILED: exactly one gate, the FD gate. (2) mode_order_index = 40 at slab_thickness_nm = 20: gap 7.772e-03, ratio 1.334, node count 40 correct (200 cells is about five per half-period of a 40-node mode, so it is the slab grid that has not converged). FAILED: TWO gates -- the FD gate AND the_local_tan_form_tracker_stays_on_the_same_branch, on a published root of 9966.41935191608. (3) eps_out_of_plane = -10000: gap 2.056e-06 against the 1e-6 bar with a ratio of 3.914, i.e. cleanly second order and simply not yet inside the bar. FAILED: THREE gates -- the FD gate AND the_tolerance_ladder_bounds_the_distance_to_the_exactly_inverted_root AND the_exactly_inverted_root_is_recovered_to_the_declared_tolerance, on a published root of 2809.0889008316417. The FD gate's failure text names all three causes and prints the ratio, the padding and the measured padding sensitivity, but a reader who goes by the status alone will read any of them as a wrong answer -- and a reader told only about the FD gate will be surprised by the other two names.",
            'THREE 1e-6 BARS ARE WRITTEN INTO THE SOURCE RATHER THAN EXPOSED AS PARAMETERS, and an earlier accounting of this engine named only one of them. They are: the_root_tolerance_ladder_is_converged (last_step <= 1e-6 * abs(value)); the_local_tan_form_tracker_stays_on_the_same_branch (naive_gap <= 1e-6, already a relative difference); and the_independent_enumeration_reproduces_the_branch_ladder (enum_match <= 1e-6 for the published branch, plus abs(t - r) <= 1e-6 * abs(t) for the node-count LABEL match). None is computed from the array it judges -- each compares two numbers made by different code paths against a constant -- but a caller who needs a different bar on any of the three has to edit the worker, not pass a parameter. Every other tolerance in this engine is in `params` above with a declared hard range.',
            'THE PUBLISHED ANGLES ARE PROJECTIONS OF THE EIGENVALUE, NOT INDEPENDENT ANSWERS. `hyperbolic_ray_angle_deg` is atan(beta eps_t / (k_z |eps_z|)), the direction of time-averaged S_x/S_z, and `wavevector_zenith_angle_deg` is atan(beta/k_z); they are the same number twice, seen through two conventions, and neither is a far-field pattern computed by this engine. A far-field null also involves the source, the aperture and the substrate, none of which are here.',
            "THE TOTAL POWER FLUX CAN COME OUT NEGATIVE and is published as a diagnostic secondary rather than gated. S_x goes as beta/eps_z(z) |H_y|^2, so a slab with eps_z < 0 contributes backward flux while both evanescent tails contribute forward; on the shipped defaults the total is -0.0719 in the engine's arbitrary units, meaning the confined part wins. Which sign convention makes that a physical statement about the group velocity is the caller's to declare, so this engine reports the number and refuses to rule on it.",
            'NO SOURCE, NO COUPLING EFFICIENCY, NO GRATING. `prism_phase_match_angle_deg` is asin(N/n_prism) and is published only when the prism index exceeds N; it says the angle at which momentum matches and says nothing about how much light couples.',
        ],
        "params": {
            'wavelength_um': ('um', 12.5, 0.001, 1000.0, 0.2, 100.0, 'free-space wavelength; 12.5 um is the hBN lower hyperbolic band'),
            'slab_thickness_nm': ('nm', 100.0, 0.001, 1000000.0, 1.0, 5000.0, 'slab thickness'),
            'eps_in_plane': ('-', 4.9, -10000.0, 10000.0, 0.5, 60.0, 'eps_t, the in-plane permittivity; must be positive for this engine and the envelope gate refuses it otherwise'),
            'eps_out_of_plane': ('-', -3.0, -10000.0, 10000.0, -60.0, 60.0, 'eps_z, the out-of-plane permittivity; negative means a hyperbolic slab with no upper cutoff on the index'),
            'eps_substrate': ('-', 2.1, 1e-06, 10000.0, 1.0, 20.0, 'isotropic substrate permittivity below the slab'),
            'eps_cover': ('-', 1.0, 1e-06, 10000.0, 1.0, 10.0, "isotropic cover permittivity above the slab; 1.0 is vacuum, which is the case the proposal's stated form of the dispersion relation assumes"),
            'mode_order_index': ('-', 0, 0, 40, 0, 6, 'TM branch l whose effective index is the published observable; the depth profile must carry exactly l nodes'),
            'branches_to_enumerate': ('-', 4, 1, 16, 2, 8, 'how many branches l = 0.. are solved for the ordering, spacing and orthogonality checks'),
            'continuation_steps': ('-', 48, 2, 4000, 16, 512, 'geometric thickness steps from the analytic anchor to the requested thickness; 2 is reachable on purpose so the step guard can be made to fail'),
            'continuation_start_offset': ('-', 0.001, 1e-12, 0.5, 1e-06, 0.05, 'fractional thickness above the closed-form cutoff where continuation starts, for eps_out_of_plane > 0'),
            'root_tolerance_exponent': ('-', 12, 7, 15, 9, 14, 'finest bisection tolerance 10^-x in effective-index units; the published interval is the spread over 10^-(x-6), 10^-(x-3) and 10^-x, and 15 is the floor double precision can bisect to'),
            'branch_hop_tolerance': ('-', 0.05, 0.0001, 1.0, 0.01, 0.2, 'largest fractional change in N allowed between adjacent continuation steps, and the separation demanded of two roots of the same branch before the choice between them is called meaningful'),
            'isotropic_check_tolerance': ('-', 1e-08, 1e-15, 0.01, 1e-12, 1e-06, 'relative agreement demanded on the fixed isotropic leg, both against the closed-form inversion and against the independent tangent-form enumerator'),
            'inversion_check_tolerance': ('-', 1e-09, 1e-15, 0.01, 1e-12, 1e-06, "relative agreement demanded between the tracker and the exactly inverted root on the caller's own permittivities"),
            'electrostatic_tolerance': ('-', 0.02, 1e-09, 1.0, 0.001, 0.1, 'relative agreement demanded with the non-retarded closed form at the finer thin-slab probe; the rate of approach is checked as well as the value'),
            'electrostatic_probe_factor': ('-', 0.1, 1e-06, 0.9, 0.01, 0.5, 'thickness multiple at which the non-retarded asymptote is probed, and the continuation anchor for a hyperbolic slab'),
            'orthogonality_tolerance': ('-', 1e-06, 1e-15, 1.0, 1e-12, 0.0001, "largest normalised Sturm-Liouville overlap allowed between two distinct branches. No physical parameter set has been found that makes this gate fail, but the tolerance itself reaches it: 1e-15 is inside this hard range, is below what Simpson on a double-precision profile can deliver (the reference case measures 1.9e-12), and earns the lane's harshest verdict, contradicted, for what is really a bar set too tight"),
            'residual_tolerance': ('-', 1e-10, 1e-16, 1.0, 1e-14, 1e-08, 'largest normalised residual allowed when the root is substituted back into the original tangent form'),
            'interface_continuity_tolerance': ('-', 1e-05, 1e-15, 1.0, 1e-09, 0.001, 'largest relative jump allowed in E_x across either interface, measured by finite differences of the computed H_y(z); displacing the root by one part in a million already raises it to 9.7e-6. As with orthogonality_tolerance, no physical input has been found that fails this gate, but 1e-15 is inside the hard range and does fail it -- the measured jump at the true root is 5.4e-09, the finite-difference truncation -- and that run comes back contradicted'),
            'profile_points': ('-', 2001, 101, 200001, 501, 20001, 'grid across the slab for the node count, the Simpson overlap integrals and the confinement fraction'),
            'enumeration_grid_points': ('-', 20000, 200, 500000, 2000, 100000, 'sign-scan grid for the independent tangent-form branch enumerator, which carries no branch label'),
            'branch_scan_points': ('-', 600, 60, 100000, 200, 20000, 'sign-scan grid, geometric in a_s/k0, used to find every root of one branch at one thickness; too few and a back-bent root near the substrate light line is missed and the run is refused rather than answered'),
            'fd_reference_cells': ('-', 200, 20, 2000, 100, 800, "cells across the slab in the INDEPENDENT finite-difference eigensolve of the differential equation; the leg runs at this count and at twice it and Richardson-extrapolates the two. THE PADDING, NOT THIS NUMBER, IS WHAT DOMINATES THE COST, and an earlier version of this entry said only 'about 3x this many cells in the slab plus the evanescent padding', which is true and useless: the padding is fd_padding_decay_lengths/(a_j h) cells per side, so the box is -- counting the largest of the three boxes fd_reference prices, which is what the cap compares against -- 5,555 cells on the reference case, 1,769 on the 900 nm dielectric case (885 on its coarse grid) and 140,640 at 190 nm on the same dielectric leg, which the engine reports as 4.577 % above its cutoff. See fd_max_total_cells, which bounds it. LOWERING this number is one of the two ways to buy a capped box back, because h = d/fd_reference_cells and every padding side scales with 1/h. Raise it for a thick slab or a high branch: at the default 200/400 the reference case extrapolates to 3.7e-11 of the published root and the worst case run so far (1148 nm) to 1.08e-07"),
            'fd_padding_decay_lengths': ('-', 12.0, 2.0, 60.0, 6.0, 24.0, "how many 1/e decay lengths of the mode the finite-difference box extends beyond each interface before the Dirichlet end; 12 puts the truncation error near exp(-24) and well under the h^2 term, and the measured sensitivity to widening it by half is 2e-11 relative on the reference case. REACHABLE FALSE FAILURE, and it is the declared hard floor: at 2.0 the finite-difference gate FAILS on the clean reference case with a gap of 9.693e-03 and a refinement ratio of 0.9945, and the answer is fine. A short box is truncated at the same physical width on both grids, so refining the cells cannot shrink that error and the ratio collapses towards 1 -- which is also what a wrong published root looks like. The gate's failure text names this third cause and prints both the padding and the measured padding sensitivity, but a reader who goes by the status alone will misread it"),
            'fd_max_total_cells': ('-', 100000, 2000, 20000000, 20000, 400000, "HARD CEILING on the number of cells in any one of the three finite-difference boxes this leg builds, checked BEFORE any of them is built. It exists because the box width is not bounded by anything physical: the padding needs fd_padding_decay_lengths / (a_j h) cells per side with a_j = k0 sqrt(N^2 - eps_j), and a_j goes to ZERO as a mode approaches its cutoff and stops being bound, so the cell count diverges on an ordinary thin dielectric slab while the answer itself stays a millisecond of bisection. Uncapped measurements on the eps_t = 4.0 / eps_z = 6.25 / 1.55 um leg, whose closed-form cutoff is printed as 181.684 nm, re-measured this round -- coarse-grid cells and the whole request's wall time: 885 cells / 0.40 s at 900 nm, 5,115 / 0.72 s at 300 nm, 70,321 / 5.12 s at 190 nm, 439,095 / 28.4 s at 183 nm, and 3,262,015 / 757.7 s at 181.6845 nm (84 % of the lane's 900 s worker budget, and it finishes -- `budget_exceeded` was not observed and is not claimed). At the default the whole run is bounded at 3.76 s (measured worst case, 193.5 nm on that leg, 99,503 cells in the largest of the three boxes) against 0.59 s for the reference case at 5,555. When the cap is hit the finite-difference gate reports not_applicable with the required cell count in its detail and the run raises escalation_required, because the check genuinely did not happen; see the exclusion that names what is then unconstrained. Both directions are reachable and were run: raising this to 2e6 restores the gate at 190 nm, and lowering fd_reference_cells to 100 restores it as well because h doubles and every padding side halves (re-measured this round: supported with the FD gate passed, 5.12 s and 2.91 s respectively, same value 1.4498804576571662)"),
            'fd_scan_points': ('-', 200, 16, 20000, 60, 2000, 'geometric scan of the index window used to bracket the finite-difference eigenvalues by inertia count; a cell that contains more than one eigenvalue is subdivided recursively rather than reported as one'),
            'fd_check_tolerance': ('-', 1e-06, 1e-12, 1.0, 1e-08, 0.0001, 'relative agreement demanded between the published root and the Richardson extrapolation of the two finite-difference grids. This is the bar of the only reference in the run that a systematic error in the dispersion relation cannot cancel out of, and it is reachably failable in both directions: 1e-12 fails on the reference case at 3.7e-11'),
            'coupling_prism_index': ('-', 4.0, 1.0, 12.0, 1.0, 5.0, 'prism index for the phase-match angle secondary, which is published only when it exceeds the mode index'),
        },
        'observable': ('tm_mode_effective_index', '-'),
    },
    'uma_solid_migration_v2': {
        'title': 'Cation vacancy migration barrier in an ionic crystal by CI-NEB, on UMA/OMat or SevenNet, with an anisotropic supercell and an optional double-hump split',
        'domain': 'solid_state_transport',
        'interpreter': UMA_PYTHON,
        'worker': str(WORKERS / 'uma_solid_migration_v2.py'),
        'library': 'fairchem + sevenn',
        'scope': "The migration barrier for a cation vacancy hop in an ionic crystal, from a climbing-image nudged elastic band on either the UMA-S-1p1 `omat` head -- the inorganic-materials task, which every run of `uma_surface` and `uma_vibrations` loads and neither calls -- or SevenNet-0, an independent E(3)-equivariant potential trained on Materials Project relaxation trajectories, selected by `potential_code`. With `run_check_potential = 1` the whole recipe runs on both and the published interval is the spread between them, a model discrepancy and not a discretization one, exactly as `ester_elimination_barrier` publishes its UMA/GFN2 spread. The supercell is three independent axes, so a layered or thin-c cell is expressible; the supplied cell may be used verbatim (`cell_mode = 1`) instead of being rescaled by a 7-point Birch-Murnaghan fit; and a band that comes back two-humped can be split at its relaxed intermediate into two bands whose energy span is then the observable, instead of being refused. The lattice constant from that fit against its MEASURED value is the reference gate and the only external check here that does not rest on somebody else's calculation: measured on LiF against Wyckoff 1998's 4.0264 A, UMA-S-1p1 `omat` gives 4.0651 A (+0.96 %) and SevenNet-0 gives 4.0862 A (+1.48 %), 0.0211 A apart from each other. The OBSERVABLE itself is confronted separately by `the_barrier_is_near_the_published_range`, which v2 had silently dropped while its docstring said it was unchanged and which is restored here: it grades every barrier the run measured -- both potentials at `run_check_potential = 1`, not just the published one -- against the tabulated range in MATERIALS or on the supplied artifact, widened by 0.15 eV a side as v1 widened it, and abstains when the material carries no published range. That widening makes it coarse and the exclusions say by how much.",
        "exclusions": [
            'The BARRIER is the observable. Conductivity, areal resistance and any thickness read off them are secondaries carrying an assumed vacancy fraction, which is not a property of the material at all -- in an artificial interphase it is set by deposition, and across a defensible 1e-6 to 1e-2 window it moves the conductivity by four decades. That is wider than any supercell axis step and wider than the two-potential spread. Rank chemistries on the barrier, where a difference of 0.3 eV is five decades of conductivity and survives a common vacancy fraction; do not read an absolute thickness cap off the secondaries.',
            "UNDER `split_double_hump = 1` THE OBSERVABLE CHANGES DEFINITION, AND IT IS STILL ONE SCALAR. It becomes the energy span of the two-step sequence, max(E_saddle_1, E_saddle_2) - min(E_initial, E_intermediate), measured from the deepest basin the process visits. v1's exclusion warned that a two-humped band's number 'would be the larger of two different barriers'; that warning is about max(band) - E_initial, which measures the taller saddle from whichever endpoint the band happened to be walked from and changes if you walk it backwards. The energy span does not. When the intermediate is the DEEPER basin the span is larger than either individual forward barrier, which is correct -- a trapped intermediate is what limits the rate -- and `barrier_definition` in the diagnostics names which definition produced the published number on every run. The two individual forward barriers are secondaries and are not the observable.",
            'The declared attempt frequency gets WORSE under the split, not better. It is 1e13 s^-1 by default and never computed -- Vineyard needs full Hessians of the initial and saddle configurations -- and it is the prefactor for ONE elementary hop. Put beside an energy span for a two-step sequence with a quasi-equilibrated intermediate it is not the right prefactor at all, and the conductivity secondary says so in its own gate text on split runs.',
            'A measured activation energy in the intrinsic regime is E_mig + 1/2 E_form, and for LiF that Schottky term is about 1.2 eV -- an apparent 1.9 eV that no room-temperature experiment sees. Every real interphase is extrinsic, so E_a = E_mig is the right comparison at 298 K. The formation energy is not computed here and the intrinsic regime is out of scope.',
            "THE THREE SUPERCELL AXES ARE NOT ONE LADDER KNOB AND THE ENGINE DOES NOT CLIMB THEM. A single request runs a single supercell and publishes `not_established` unless `run_check_potential = 1` gave it a two-potential spread. Bounding the discretization needs four requests -- hold two axes and step the third, three times -- and the published number is the LARGEST of the three differences, not their sum and not any one of them. v1's 0.042 eV on LiF is the ISOTROPIC (2,2,2)->(3,3,3) difference; the per-axis decomposition has not been measured by anyone and this engine does not imply it has.",
            '`cell_mode = 1` (supplied_fixed) SILENCES THE REFERENCE GATE. The equation of state does not run, so there is no computed lattice constant and the only external check that does not rest on another calculation cannot be made. The gate is emitted as `not_applicable` under its own name and the record says so; a run in that mode is one confrontation short and must not be ranked against a `cell_mode = 0` run on how many gates passed. The mode is also refused outright without a supplied structure, because freezing an ase prototype at its tabulated EXPERIMENTAL lattice constant while computing forces with a potential whose minimum is 1 % away puts every ion under a residual stress the barrier then absorbs.',
            "A THIN SUPERCELL AXIS DEFEATS THE IN-CELL-HOP FILTER AND THE ENGINE NOW CATCHES IT WITH A SEPARATE GATE. The filter admits a neighbour only when its direct separation equals its minimum-image separation, which is what stops a band being interpolated the long way through the cell. At exactly half a lattice translation those two distances are EQUAL, so a thin axis passes the filter on a hop whose forward and backward images are the same length and whose interpolation direction is arbitrary. Measured on LiF at a0 = 4.0651 A, (2,2,1) passes the filter with 8 eligible neighbours and a 2.8745 A hop against a 4.0651 A shortest translation; (3,3,1) and (1,1,1) likewise with 15 and 3. All three fail `the_hop_is_not_degenerate_with_its_own_periodic_image`, which is a NUMERICAL gate and therefore returns `inconclusive` with 'use a thicker axis' rather than claiming the physics was refuted.",
            "ase prototypes only when no artifact is supplied -- LiF rocksalt and Li2O antifluorite. Li3N, the obvious third candidate, is deliberately absent: it has no ase prototype, and its intraplanar and interplanar barriers differ by an order of magnitude, so 'the barrier' is not well posed for it without a hop enumeration this engine does not do. A hand-built cell is refused before the potential loads. A supplied `crystal_structure` artifact with arbitrary lattice vectors parses and builds with no schema change, including a non-cubic hexagonal cell -- but such a cell at `cell_mode = 0`, the default mode, meets the equation of state first, and that leg has FOUR MEASURED outcomes on real artifacts, all four now named in the record. (1) The fit RAISES: a hexagonal Li2F2 probe cell gave scipy's 'Optimal parameters not found'. (2) The fit CONVERGES to a NEGATIVE V0, whose cube root is complex: a rocksalt LiF cell supplied at a = 4.60 A does this, and any supplied lattice more than roughly 10 % off this potential's equilibrium will. (3) The fit CONVERGES to a minimum OUTSIDE the scanned window: rocksalt LiF supplied at a = 4.30 A fits V0 = 67.211 A^3 against a scanned [70.343, 89.435] A^3 and rescales the cell by -5.45 % linear to a volume no energy in the record was computed at. (4) The fit CONVERGES TO A MAXIMUM of E(V): ase returns a positive V0 INSIDE the scanned window together with a NEGATIVE B0. Found in round 3 and closed in round 3, and it was the worst of the four because nothing failed -- MEASURED by reflecting the reference case's own seven LiF energies about their mean, which is what an isotropic scan of a cell whose SHAPE is wrong looks like: V0 = 67.1758490 A^3 inside [57.7517, 73.4262], relaxed_scale = 1.0096111, B0 = -68.0385 GPa, i.e. -197.5 % against the measured 69.8 GPa. Every assertion the round-2 guard makes passed, the round-2 window gate passed, and the only gate that sees B0 is a diagnostic declared never to fail, so it returned `warning` and a warning does not move a verdict. (1), (2) and (4) all emit the failed numerical gate `the_equation_of_state_fitted` -- the guard spans the fit AND every quantity derived from it, which the first attempt at this fix did NOT: it wrapped the call only, so case (2) still returned an EMPTY gate list and a raw TypeError string while the prose claimed the case was closed. (3) emits its own graded gate `the_fitted_volume_minimum_is_inside_the_scanned_window`, which passes on both prototype paths and fails on that cell -- and (4) is why that window gate is not sufficient on its own: a maximum of E(V) has its stationary point INSIDE the window, so the window gate passes on it. A supplied structure at `cell_mode = 0` therefore CAN produce a barrier -- the a = 4.30 A cell produced 0.6735 eV -- and an earlier revision of this fragment wrongly said it could not. What is NOT established for a supplied cell at `cell_mode = 0` is anything about a NON-CUBIC one: an isotropic scan of a cell with two independent axes need not have a Birch-Murnaghan minimum at all, and for the hexagonal probe it did not, so a layered structure is supported end to end only at `cell_mode = 1` today. The advertised general path means the intake plus these named refusals, not a guarantee of a number.",
            "One nearest-neighbour vacancy hop on a perfect bulk lattice, and only the FIRST cation site's nearest eligible neighbour. No hop enumeration, no grain boundaries, no space charge, no amorphous phase, no interface with the metal -- and a real artificial interphase is all four. Absolute resistances will therefore be far too high for a polycrystalline film; the comparison between chemistries is what transfers.",
            'No electronic structure in either potential, so no electrochemical stability window and no electronic leakage current. A coating that conducts lithium beautifully and also conducts electrons is a short circuit, and nothing here would notice.',
            "THE TWO POTENTIALS ARE NOT A GOOD AND A BAD ONE. SevenNet-0 is the check tier because it is independent of UMA's training set and architecture, not because it is better or cheaper: measured on LiF it has the worse lattice constant (+1.48 % against +0.96 %) and a bulk modulus 24.05 % below the measured 69.8 GPa where UMA is 2.52 % below -- both inside the 25 % warning window, SevenNet-0 by one percentage point. Two independent potentials bracket a barrier; the better one alone does not bound its own error. `the_two_potentials_agree_on_the_barrier` therefore never FAILS a run -- the spread IS the interval -- and only warns above 0.25 eV.",
            'Endpoint degeneracy and the agreement between 5 and 7 images are symmetry identities for a nearest-neighbour hop in rocksalt, not evidence of convergence. They catch a slipped band, not a wrong-hop band, and they will not hold for a hop without that mirror plane -- which is exactly the case an anisotropic supercell or a supplied layered structure is likely to present.',
            "A CONVERGED BAND HAS NOW BEEN RUN, and two earlier revisions of this fragment said otherwise -- the claim was stale, not cautious. RE-RUN IN ROUND 3 AGAINST THE CODE ON DISK, because the round-2 numbers in this slot no longer reproduced. v1's own reference case (LiF prototype, cell_mode 0, potential_code 0, (2,2,2), no check tier, no split) has been run repeatedly across three review rounds, and the measured wall time for it has varied by nearly a FACTOR OF TWO on identical arithmetic, depending on nothing but how many of these were running side by side. NO WALL TIME IS QUOTED HERE ANY MORE, on purpose: every specific figure that stood in this slot was overtaken by the next re-run on a differently loaded machine, and a number that does not reproduce does not belong in a registry entry. Wall time is a machine statement here; `duration_seconds` on the record in front of you is the number to read, and for this exact request it is on studies/migration_barrier_potential_agreement/results/single_potential_control/Li_in_LiF_run_check_0.json. Every one of those runs gives, identically, barrier = 0.67462158203125 eV, band residual 0.03504714785283428 eV/A in 27 FIRE steps against a 0.05 target, endpoints at 0.02948 eV/A in 9 steps each, hop 2.874458593627236 A, a0 = 4.065098 A, B0 = 68.038 GPa, verdict `supported`, 38 gates of which 36 passed, 0 failed, 1 warning and 1 not_applicable. The earlier '215 s' and '18 gates of which 17 are evaluated' in this slot were both wrong by the time they were shipped (the gate count by 20). A supplied rocksalt LiF cell at a = 4.30 A also produced a converged band, 0.6735 eV. WHAT IS AND IS NOT BITWISE REPRODUCIBLE, MEASURED, because an earlier revision said 'reproduced to all printed digits' and that is not true of every quantity. Across every run of this request that has ever been recorded, the BARRIER is bitwise identical (0.67462158203125 eV), as are the hop distance (2.874458593627236 A), the FIRE step count (27), the band residual (0.03504714785283428 eV/A) and relaxed_scale (1.009611148317984). The equation-of-state secondaries are NOT, and two distinct values are on record on this machine, and the split is between the lane and a stand-alone probe rather than between one run and another: EVERY run of the reference case through src/lane.py recorded in rounds 2 and 3 gives a0 = 4.065098327587531 A with B0 = 68.03845629287036 GPa, while the stand-alone 7-point EOS probe in studies/migration_barrier_potential_agreement/results/preflight/equation_of_state_all_pairs.json row 0 gives a0 = 4.065098195612939 A with B0 = 68.03817375627774 GPa -- same code, same seven volumes, different process. So a0 reproduces to 7 significant figures and B0 to 5, a disagreement in the 6th figure of the modulus. That is CPU nondeterminism in the potential's own summation order, not a defect, but it is why a0 is quoted here to 7 figures (4.065098 A) and not to 8, and why any downstream comparison of a0 or B0 between two runs must carry a tolerance. The barrier needs none. What has been executed besides: both potentials return a converged equation of state on LiF (a0 = 4.065098 A and 4.086179 A); every new parameter parses; and eight gate NAMES have been driven to a REAL failure through `contract.decide_verdict` -- four envelope gates giving `out_of_scope`, and `the_hop_is_not_degenerate_with_its_own_periodic_image`, `the_equation_of_state_fitted`, `the_fitted_volume_minimum_is_inside_the_scanned_window` and `the_relaxed_intermediate_did_not_collapse_into_an_endpoint` giving `inconclusive`. `the_equation_of_state_fitted` now carries FOUR distinct failure modes driven separately, the fourth being round 3's negative-B0 case. STILL UNMEASURED: the supercell ladder and the split's success path. The two-potential barrier spread is NO LONGER unmeasured and an earlier revision of this sentence was stale: `studies/migration_barrier_potential_agreement` measured it on six migrating-species/host pairs, half-widths from 0.00326 eV (Na in NaCl) to 0.0693 eV (Li in LiF), and it is the largest on the engine's own reference case. `run_check_potential = 1` doubles the cost and `split_double_hump = 1` triples it. NOTE ON READING ANY RECORD FROM THIS ENGINE: `escalation_required` is True on every one of them, including the clean reference case, because `the_conductivity_is_dominated_by_an_assumed_vacancy_fraction` is a permanent `warning` gate and the contract escalates on any warning. Proven by mutation rather than argued: flip that one gate to `passed` or delete it and the reference record comes back escalation_required False with the verdict unchanged. Escalation is therefore not a signal here; the gate list is.",
            "THE RESTORED BARRIER GATE IS COARSE, AND HERE IS THE MEASURED SIZE OF IT. `the_barrier_is_near_the_published_range` widens the tabulated range by 0.15 eV a side -- v1's number, on v1's stated reason that published barriers are themselves functional and cell-size dependent over about that range. On LiF that makes the window [0.4800, 0.8800] eV: 0.40 eV wide against a barrier of 0.67 eV, so a 30 % error in the barrier passes it. MEASURED, and this is the magnitude that matters: SevenNet-0's LiF barrier is 0.535980 eV, which is 0.0940 eV BELOW the tabulated 0.63 eV edge and still 0.0560 eV inside the widened one, so it PASSES; on Li2O BOTH potentials sit below the tabulated 0.30 eV edge (0.235489 and 0.212311 eV, i.e. 0.0645 and 0.0877 eV under it) and both PASS. Restoring the gate therefore flipped no verdict in the study that found it missing, and the honest description of what it buys is that it catches a wrong lattice, a wrong hop or a wrong sublattice, not a bad potential. Do not read a pass as an accuracy claim; the tabulated range and both barriers are printed in the gate's own detail so the tighter comparison can be made by hand. The window was NOT narrowed to make the known SevenNet excursion fail, because choosing a bar after seeing the number it judges is not a check. IT IS DECISIVE IN BOTH DIRECTIONS, proven by mutation: a primary barrier of 1.5 eV against the LiF range returns `failed`, and so does the real 0.674622 eV primary paired with a CHECK-tier barrier of 0.30 eV -- the leg a straight port from v1 would never have looked at. AND A MALFORMED RANGE ABSTAINS RATHER THAN CRASHING: the crystal_structure validator does not constrain `reference_barrier`, and v1's straight three-way unpack would raise through `guard_main` into a gates=[] record on a two-element list. Measured on eight shapes: (0.63, 0.73, note) and [0.63, 0.73] grade, while a reversed range, a range of strings, a one-element range, a range with None in it, a bare float and None itself all abstain with the offending value printed. None of the eight raises. WHAT IS STILL NOT CONFRONTED: the CHECK tier's lattice constant and bulk modulus. `_reference_gates` is called with the PRIMARY tier for those two, so at `run_check_potential = 1` the second potential's a0 and B0 are published as secondaries and diagnostics and no gate grades them. The barrier gate is the one exception and it now grades both legs. The magnitude of the gap is the check tier's own equation-of-state error, measured on LiF as +1.48 % in a0 against UMA's +0.96 % and -24.05 % in B0 against UMA's -2.52 %: a check tier whose cell was far wronger than that would still contribute half of the published interval with nothing failing.",
            "EXCLUSION, A SMALLER HOLE AND NO GATE COVERS IT EITHER: WHEN THE CHECK TIER'S OWN EQUATION OF STATE FAILS, NOTHING FAILS. At `run_check_potential = 1`, if the second potential's fit raises or converges to an unusable V0, that tier returns without a barrier, `the_two_potentials_agree_on_the_barrier` is emitted `not_applicable` with the reason in its detail, the uncertainty falls back to `not_established`, and the verdict can still read `supported` on the primary potential alone. The abstention does set `escalation_required`, so it is not silent -- but the quantity that went missing is the entire published interval, and what a plausible error in the check tier is worth is that whole model_discrepancy_interval -- WHICH IS NOW MEASURED, where an earlier revision of this exclusion said it never had been. studies/migration_barrier_potential_agreement ran run_check_potential = 1 on six migrating-species/host pairs and the UMA-minus-SevenNet barrier spread came out between 0.0065 eV (Na in NaCl) and 0.1386 eV (Li in LiF, this engine's own reference case), i.e. up to 2.3 decades of conductivity on this engine's own 16.9 decades per eV. The LiF equation-of-state spread (0.0211 A of lattice constant, 15.0 GPa of modulus) is the diagnostic beside that, not the magnitude itself. No gate constrains the check tier's numerical health. Read the abstention, not the verdict.",
            'EXCLUSION, AND IT IS A HOLE NO GATE COVERS: THE SPLIT\'S SUCCESS PATH HAS NEVER EXECUTED. The quantity is the split observable itself, E_eff = max(E_saddle_1, E_saddle_2) - min(E_initial, E_intermediate), together with the two extra CI-NEB legs it is built from and the three gates that grade them -- `the_intermediate_is_below_both_flanking_saddles`, `both_split_legs_are_single_humped` and `both_split_legs_converged`. Every two-humped band anyone has produced on this engine COLLAPSED at the relaxed intermediate, and the collapse returns before the legs are built, so those four code paths have never run. What a plausible error there is worth in the observable is the depth of the intermediate basin: an intermediate 0.3 eV below the initial state makes E_eff 0.3 eV larger than v1\'s max(band) - E_initial, and 0.3 eV is 5.1 decades of conductivity at 298 K on this engine\'s own 16.903498861044426 decades per eV, which is the value the secondary `decades_of_conductivity_per_eV_of_barrier` carries on every record. A wrong basin or a sign error in that one line is five decades in the transport secondary. WITHDRAWN IN ROUND 4: this exclusion used to continue "and NOTHING CONSTRAINS IT, because every gate that would is downstream of the same unexecuted branch". THAT IS FALSE AND IS WITHDRAWN. Round 3 restored `the_barrier_is_near_the_published_range`, which is NOT downstream of the split branch and does grade E_eff whenever the material carries a published range -- MEASURED by calling the shipped gate function with LiF\'s own MATERIALS entry (tabulated 0.63-0.73 eV, widened window [0.4800, 0.8800] eV): E_eff = 0.8746 eV passes, 0.88 eV passes, 0.88001 eV fails, 0.95 eV fails, 0.9746 eV fails. The three split gates named above ARE downstream of the branch and do not run; that one is not and does. What is genuinely unconstrained is the split legs\' own numerics: the two extra bands, the relaxed intermediate energy and those three gates. AND THAT RESTORED GATE OPENS A HOLE OF ITS OWN IN SPLIT MODE, NAMED HERE AND NOT CLOSED. At `split_double_hump = 1` the number it grades is E_eff, a TWO-STEP ENERGY SPAN, while every `reference_barrier` entry in MATERIALS or on a supplied artifact is an ELEMENTARY-HOP barrier; the gate\'s kind is `physical`, so a failure reads `contradicted` rather than `inconclusive`. Since a deeper intermediate makes E_eff legitimately larger than either forward barrier, a CORRECT split run can fail it: on this engine\'s own reference material 0.674622 + 0.3 = 0.9746 eV, one of the measured `failed` rows above, so an intermediate more than 0.205378 eV below the initial state on LiF\'s 0.674622 eV hop is reported as contradicting the literature. The crossing is measured at E_eff = 0.88 eV (passes) / 0.88001 eV (fails). In split mode that gate therefore confronts only that the span has not left a single-hop window; it does NOT confront whether the span itself is right, and no tabulated span exists to confront it with. The gate\'s own detail now says this inside the record -- measured before the round-4 edit, that detail contained none of the substrings "split", "E_eff", "energy span" or "two-step". No record in this repository is exposed to it, because `split_double_hump = 0` on every one of them and the split\'s success path has never run. It is named and not fixed because both ways of fixing it -- excluding the gate when `barrier_definition` is the energy span, or widening its window in split mode -- change what a gate does or what a bar is, and round 4 may do neither. The collapse path itself is exercised and IS graded: `the_relaxed_intermediate_did_not_collapse_into_an_endpoint` used to be hardcoded to pass inside the branch the collapse case has already returned from -- it could not fail and was absent from the record on the one path it exists for -- and it is now emitted on every run that attempted the split, graded on the measured separation, as a NUMERICAL gate. The SAME defect on `the_hop_is_not_degenerate_with_its_own_periodic_image` is fixed too: its pass-side emission was a literal True, justified by an early return above it, and it is now graded on the measured boolean. Proven by mutation, not by reading -- bypass both degeneracy refusals and run a real band on the degenerate (2,2,1) LiF cell, and the graded file publishes a barrier with that gate FAILED and verdict `inconclusive` where the literal-True file publishes the IDENTICAL barrier with it PASSED and verdict `supported`. THE PUBLISHED VALUE IS DELETED HERE RATHER THAN REPRINTED, and this fragment reprinted it for one round after the worker docstring had deleted it: the builder\'s bypass gave 0.8236923217773438 eV and an independent reviewer\'s bypass of the same two refusals gave 0.9861869812011719 eV, so the number depends on how the bypass is built, and what the mutation establishes is the verdict FLIP at an identical value within each pair and not the value. The reason the kind stays numerical: a collapsed intermediate means the second hump was an interpolation artefact and `inconclusive` rather than `contradicted` is the honest verdict. Do not rank a `split_double_hump = 1` record against anything until one genuinely two-humped, non-collapsing band exists; `barrier_definition` in the diagnostics names which formula produced the published number on every run.',
            "EXCLUSION, NAMED IN ROUND 4 AFTER GOING UNNAMED FOR THREE: TWO BARS ARE BUILT OUT OF A RUN OUTPUT RATHER THAN AN INDEPENDENT QUANTITY. `the_migrating_ion_landed_where_it_was_aimed` grades `landing_error` against LANDING_TOLERANCE * max(out['travelled'], 1e-9), and `the_relaxed_intermediate_did_not_collapse_into_an_endpoint` grades the relaxed intermediate's separation from each endpoint against INTERMEDIATE_SEPARATION_TOLERANCE * max(out['travelled'], 1e-9). Both tolerances are 0.25. `travelled` is measured on the band the run produced, so both bars can move when the run moves, and the invariant reference was available all along: `primary['hop_distance']` is fixed by the lattice before any band is walked. MEASURED, which is why this is named at its size rather than called a live defect: on the reference case travelled == hop_distance == 2.874458593627236 A to the last bit, so on every record in this repository the two bars are numerically identical to the invariant ones and no published number depends on the difference; and the geometry keeps it a cone rather than a bar that grows with the error, because `travelled` is the start-to-target separation and not the error itself. It is not fixed in round 4 because moving a bar onto a different quantity is a bar change and round 4 may not make one. It is the first thing a round that may touch bars should do.",
            'EXCLUSION, NAMED IN ROUND 4 AND NOT CLOSED: THE EQUATION-OF-STATE GUARD TESTS THE SIGN OF B0 AND NOT ITS MAGNITUDE, SO A DEGENERATE FIT WITH A TINY POSITIVE MODULUS STILL PUBLISHES. Round 3 closed the negative-B0 case by raising under `the_equation_of_state_fitted` on a non-finite or non-positive B0. A nearly zero POSITIVE B0 passes that condition. MEASURED by re-running the study\'s own studies/migration_barrier_potential_agreement/tools/probe_eos_guard.py against ase 3.27.0: the "flat+noise" curve -- an E(V) with no real curvature plus numerical noise -- fits to V0 = 65.25446272001646 A^3, POSITIVE and INSIDE the reference case\'s scanned window [57.7517, 73.4262] A^3, with relaxed_scale = 0.98967 and B0 = +1.33457e-06 eV/A^3 = +2.14e-04 GPa, about 0.0002 GPa. Every assertion the guard makes passes on it, `the_fitted_volume_minimum_is_inside_the_scanned_window` passes on it, and `bulk_modulus_is_the_right_size` -- declared never to fail a run -- only warns, so a band would be walked on a cell rescaled onto numerical noise and a barrier published. WHAT IT NEEDS IS A FLOOR ON |B0| (or on the curvature\'s signal-to-noise) BESIDE THE SIGN TEST, and round 4 is a text round forbidden to move a bar, so it is named here instead of being guessed at: choosing that floor is a physics decision and belongs in a round that can mutate it. No record in this repository stands on it -- all six published pairs and the control carry a positive V0 inside the scanned window and a modulus between 23.8 and 82.6 GPa.',
        ],
        "params": {
            'material_code': ('-', 0, 0, 1, 0, 1, '0=LiF (rocksalt), 1=Li2O (antifluorite). IGNORED when a crystal_structure artifact is supplied, which is the general intake path: any structure from OPTIMADE, Materials Project or a local CIF runs without a code change, provided its content names a migrating_species. Arbitrary lattice vectors including non-cubic hexagonal ones already work and needed no schema change'),
            'neb_image_count': ('-', 5, 5, 9, 5, 7, "images in the band including both endpoints; must be odd so one image sits on the mirror plane carrying the saddle of a symmetric hop. The floor is 5, not 3: a three-image band has a single intermediate image, which cannot resolve a path shape at all, and ase's own residual reduces over an empty array and raises. Refused before dispatch rather than after a 305 s crash. Under split_double_hump this count is used for EACH of the two legs, so the cost is a little over double"),
            'vacancy_fraction': ('-', 0.0001, 1e-08, 0.1, 1e-06, 0.01, 'assumed cation vacancy fraction; a processing input, not a computed property. It scales the conductivity linearly and nothing else'),
            'temperature_K': ('K', 298.15, 100.0, 1000.0, 250.0, 500.0, 'temperature the conductivity secondary is evaluated at. It does not enter the barrier'),
            'attempt_frequency_THz': ('THz', 10.0, 1.0, 100.0, 3.0, 30.0, 'declared attempt frequency; 10 THz = 1e13 s^-1. Not computed, and under split_double_hump it is the prefactor for one elementary hop sitting beside an energy span for two, which the gate text says out loud'),
            'coating_thickness_nm': ('nm', 1.0, 0.1, 1000.0, 0.5, 100.0, 'interphase thickness the areal resistance is reported at'),
            'potential_code': ('-', 0, 0, 1, 0, 1, 'which potential is PUBLISHED: 0 = UMA-S-1p1 `omat` (fairchem.core 2.4.0), 1 = SevenNet-0 (sevenn 0.12.1). Both checkpoints are local to the `uma` conda environment and neither is fetched at run time. The default is UMA despite SevenNet being a smaller model, because measured on LiF UMA has the better lattice constant (+0.96 % against +1.48 %) and the better bulk modulus (-2.52 % against -24.05 %, both inside the 25 % window). That is an argument about the equation of state, not about the barrier, and it is why the interval is the spread rather than a claim about either one'),
            'run_check_potential': ('-', 0, 0, 1, 0, 1, '1 = run the WHOLE recipe a second time on the other potential and publish the spread between the two barriers as a model_discrepancy_interval, the way ester_elimination_barrier publishes its UMA/GFN2 spread. 0 = single potential, and the observable then carries not_established with the per-axis ladder instruction, which is honest and is not a bug. The default is 0 because this roughly DOUBLES the work of a run. The "job of order an hour" that stood here as the reason, and the claim that "the lane cannot run two of these at once", are both DELETED: measured, a run of this engine costs of order MINUTES rather than an hour at roughly one core, and SEVEN have been run side by side on a 16-core machine without contention. No wall time is quoted here on purpose -- every figure that has stood in this slot was overtaken by the next re-run on a differently loaded machine. Read `duration_seconds` on the record in front of you; the measured wall time of every run of this engine that exists is in the `wall s` column of studies/migration_barrier_potential_agreement/RUN_REPORT.md. A result that will be RANKED ON should set this to 1, because a barrier with no interval cannot be compared to another barrier with no interval'),
            'cell_mode': ('-', 0, 0, 1, 0, 1, "0 = relaxed_scale: the cell -- prototype or supplied -- is multiplied by the linear scale from a 7-point +-4 % Birch-Murnaghan fit on the potential in use, which is v1's only behaviour. 1 = supplied_fixed: the supplied cell is used verbatim and the equation of state does not run, which is the right thing for a cell already relaxed at a level of theory you trust more than the potential, and which is REFUSED without a supplied structure. Mode 1 costs the reference gate: no fit means no a0 means no confrontation with the measured lattice constant, and the gate is emitted not_applicable under its own name rather than silently dropped. What mode 0 costs on a SUPPLIED cell is the other side of the same coin and it is gated, not silent: if the fit does not produce a usable minimum the run stops with `the_equation_of_state_fitted` failed, and if the minimum it finds lies outside the +-4 % scan the run publishes its barrier but fails `the_fitted_volume_minimum_is_inside_the_scanned_window`, because the cell the band ran on was then never sampled by the curve that chose it. Measured: a supplied LiF cell at a = 4.60 A hits the first, one at a = 4.30 A hits the second, and both prototypes pass"),
            'supercell_a': ('-', 2, 1, 6, 2, 3, "conventional cells along the first lattice vector. Hard floor 1 because a one-cell axis is a legal cell that computes -- it is refused by a graded numerical gate, not by a bound, since at that thickness the hop is degenerate with its own periodic image and the honest answer is `inconclusive` with a reason rather than 'outside the domain'. Hard ceiling 6 is where any plausible serial CPU band stops; the real cost limit is supercell_atom_ceiling, because with three axes the cost is a product"),
            'supercell_b': ('-', 2, 1, 6, 2, 3, 'conventional cells along the second lattice vector. Together with supercell_a this bounds the defect-image interaction IN THE PLANE the hop lies in, where the elastic and electrostatic image fields are largest, so these two are the axes a convergence study should step first on a cubic cation sublattice'),
            'supercell_c': ('-', 2, 1, 6, 2, 3, 'conventional cells along the third lattice vector. On a cubic sublattice this is the smaller contribution to the image error; on a layered structure -- the case the anisotropic axes and cell_mode exist for -- it can be the larger one, and the same 2->3 step means a different physical separation along c than along a. Set to 1 and the run trips `the_hop_is_not_degenerate_with_its_own_periodic_image`, measured on LiF at (2,2,1), (3,3,1) and (1,1,1)'),
            'supercell_atom_ceiling': ('-', 300, 8, 5000, 64, 512, "largest supercell this run will build, in atoms, checked on the unrelaxed cell before any checkpoint loads. A COST statement and not a physical one, which is why it is a parameter rather than a constant: v1's single scalar knob capped the worst case at 215 atoms by construction, and with three independent axes 4x4x4 of a rocksalt conventional cell is 512 and 6x6x6 is 1728. The default 300 admits v1's whole range and nothing much beyond it. Raise it and raise the lane's --timeout with it, and remember run_check_potential doubles the work at any ceiling"),
            'split_double_hump': ('-', 0, 0, 1, 0, 1, "0 = v1's behaviour: a band that rises and falls more than once fails `the_band_is_a_single_elementary_hop`, a numerical gate, and the run is inconclusive. 1 = relax the band's deepest interior minimum, run two further CI-NEBs through it, and publish the ENERGY SPAN max(E_saddle_1, E_saddle_2) - min(E_initial, E_intermediate) as the single primary observable. Detection was already in v1 -- rises, falls and single_hump are computed there -- so only the split is new. If the relaxed intermediate collapses back into an endpoint the split is ABANDONED, the single-hump gate fails as it would have at 0 -- and `the_relaxed_intermediate_did_not_collapse_into_an_endpoint` fails beside it, graded on the measured separation, so the collapse is a named gate and not just a sentence in another gate's detail -- and the record says the second hump was an interpolation artefact. Costs roughly three bands instead of one"),
        },
        'observable': ('vacancy_migration_barrier_eV', 'eV'),
        'input_artifact_kinds': ['crystal_structure'],
    },
    'saw_layered_dispersion': {
        'title': 'Surface acoustic wave phase velocity on a layered anisotropic half-space: Stroh partial waves against an independent SAFE eigensolver and three closed-form legs',
        'domain': 'elastodynamics',
        'interpreter': LANE_PYTHON,
        'worker': str(WORKERS / 'saw_layered_dispersion.py'),
        'library': 'none; a from-scratch Stroh 6x6 partial-wave solver plus a from-scratch 1-D SAFE cross-check on scikit-fem',
        'scope': "Time-harmonic linear elastodynamics, C_ijkl u_k,lj = rho u_i'' with a traction-free surface, on one homogeneous layer of declared frequency-thickness product over a homogeneous anisotropic half-space, propagating in a surface direction whose sagittal plane is a mirror plane of both media. Solved twice: as a Stroh 6x6 partial-wave problem whose radiation condition is the substrate's decaying invariant subspace and whose layer is crossed by a QR-stabilised matrix exponential, and as a 1-D semi-analytical finite-element eigenproblem on quadratic line elements with the exp(i k x1) phase carried analytically and the half-space truncated and clamped. The published velocity is the fundamental guided branch of a requested polarisation class, sagittal (Rayleigh/Sezawa) or shear-horizontal (Love), and the published interval is the spread between the two solvers. FOUR references are confronted on every call, on materials pinned in the worker and not taken from the request, and between them they walk through all three symmetry branches of the Voigt-to-tensor map: the isotropic Rayleigh secular equation on fused silica (exact root 3405.3310104988 m/s, recovered to 5.15e-09 relative), the Love-wave closed form for gold over fused silica at k*h = 3 (exact 1293.3182906278 m/s, recovered to 1.09e-08), the published surface-wave velocity of silicon (001) along [100] (4921 m/s tabulated, 4918.913190 m/s computed, 4.241e-04 relative), and the transversely-isotropic secular equation on zinc oxide with the c-axis along the surface normal (exact 2617.3297240939 m/s, recovered to 2.01e-09), whose reference reads the c_ij off the shelf as scalars and shares no code and no data path with either solver.",
        "exclusions": [
            'Purely elastic. There is no piezoelectric coupling anywhere in this engine, so the velocity returned for zinc oxide is the velocity of the elastic problem and not the velocity a real ZnO device shows; the electromechanical coupling that a SAW designer cares about is precisely the difference and it is absent. No electrostatics, no free or shorted surface condition, no coupling coefficient K^2.',
            'Lossless and non-dispersive in the material. There is no viscoelasticity, no attenuation, no thermoelastic damping and no temperature dependence of any elastic constant, so propagation loss, insertion loss, Q and the temperature coefficient of frequency are all outside this engine and cannot be inferred from what it returns.',
            "Guided branches only. A leaky surface wave, a pseudo-surface wave and a high-velocity pseudo-SAW all have complex velocity and none of them is sought here: the search window ends at the substrate's limiting velocity and a pair with no guided root is refused rather than continued into the complex plane. The famous leaky branches of LiNbO3 and quartz are therefore not reachable through this engine, and the absence of a guided root is not evidence that no surface wave propagates. The concrete case a reader will hit first is silicon (001) along [110], reached with propagation_azimuth_deg = 45: it passes the mirror gate, because [110] is a mirror-plane direction, and is then refused as out_of_scope because the limiting velocity along [110] is 4674.920 m/s and the familiar Si [110] surface wave near 5085 m/s lies above it and is a pseudo-SAW.",
            'One layer. There is no multilayer stack, no graded film, no interfacial layer and no imperfect bond: the layer and the substrate are welded with exact continuity of displacement and traction, which is the strongest bond that exists and not a realistic one for a deposited film.',
            'Directions with a sagittal mirror plane only. The branch classification here is by polarisation, which is exact only where the shear-horizontal motion decouples; on a cubic crystal that holds along [100] and [110] on (001) and fails in between, and an azimuth in between is refused rather than answered. A general propagation direction on a general crystal is outside this engine, and so is any claim about the anisotropy of the velocity as a continuous function of azimuth.',
            'A flat, bare, semi-infinite surface. No grating, no interdigital transducer, no metallisation, no periodic loading and therefore no stopband, no Bragg reflection and no resonator response. The scalar published here is a phase velocity of an unbounded wave and not a device frequency.',
            'The phase velocity is the product; the group velocity beside it is a two-point finite difference along the tracking ladder and carries no measured interval of its own. Reading a group delay or an energy velocity off it is not supported.',
            'Small-strain linear elasticity. No nonlinear elastic constants, no acoustoelastic effect, no prestress and no residual film stress -- which is one of the larger real shifts in a deposited-film SAW device and is not in the equations being solved.',
            "NO REFERENCE COVERS THE IN-PLANE ROTATION OF THE STIFFNESS TENSOR. All four pinned verification legs run at azimuth 0, where `rotate_about_x3` is the identity, so on a request with propagation_azimuth_deg != 0 nothing in this engine confronts the rotated tensor with an independent value. The mirror-defect gate is a symmetry test, not a value test: it would catch a rotation that destroyed the sagittal mirror symmetry at 0 or 45 degrees on a cubic (001) surface, and it would NOT catch a rotation by the wrong angle or in the wrong sense, because that surface has the same mirror symmetry at +45 and -45 degrees. A plausible error there is worth nothing at 0 degrees and up to the full [100]-to-[110] anisotropy of the surface wave velocity -- of order 5 percent on silicon -- at an azimuth in between. This is an honestly uncovered hole and not a gated risk; a reader who needs a rotated azimuth should check one direction against a published anisotropy curve first. HOW MUCH OF IT IS REACHABLE TODAY, re-measured in round 3 -- and the round-2 text here claimed 'no request on this shelf currently returns a `supported` value that depends on the rotation', which is FALSE and is withdrawn. IT IS REACHABLE: {layer_code 0, substrate_code 2, propagation_azimuth_deg 45, f*h 1301.32, velocity_scan_points 3000, tracking_steps 10} -- fused silica on silicon (001) along [110], the boundary record of this engine's own coverage study -- returns `supported` at 4038.374858429629 m/s with 48 passed / 0 failed / 3 not_applicable. THE MAGNITUDE, concretely: the same film and thickness at azimuth 0 publishes 4000.0014534910497 m/s, so the rotation is worth 0.96 percent of the answer at that operating point and no reference confronts it. What does travel with such a run is escalation_required True, because the_zero_thickness_limit_recovers_the_bare_substrate_rayleigh_velocity abstains there -- the bare [110] substrate has no guided sagittal root to compare against -- and an abstaining physical gate raises the flag. That is a warning, not a reference. The narrower statements that ARE true, each re-measured: the cubic rows are refused as out_of_scope by the mirror gate at 15, 30 and 60 degrees (37 passed / 1 failed, 0.75 s each); at azimuth 45 with the DEFAULT f*h of 500 that pair is refused out_of_scope by a_guided_branch_of_the_requested_polarisation_exists, which is why the reachable case above needs a thick film; and the isotropic rows used as BOTH layer and substrate, plus the one hexagonal row (c-axis along the surface normal), are azimuth-invariant by symmetry -- zinc oxide returns 2718.5668282912543 m/s identically at 15 and at 30 degrees. The exposure widens further the moment a lower-symmetry row -- orthorhombic, trigonal, or a hexagonal crystal with the c-axis in the surface -- is added to MATERIALS, which is exactly when a reference leg at a nonzero azimuth has to be added with it.",
            "NO GATE CONSTRAINS THE PUBLISHED VELOCITY AGAINST AN INDEPENDENT REFERENCE ON A LAYERED ANISOTROPIC REQUEST, which is the default and the ordinary case. `the_closed_form_for_this_request_is_reproduced` is failable and does fail a mutation, but it exists only on the requests that have a closed form -- an isotropic Love case, or layer_code equal to substrate_code on an isotropic row -- and on every other request IT IS NOT EMITTED AT ALL. It used to be emitted as `not_applicable`, which put escalation_required True on every clean run including the reference case; a gate that fires on correct input is a defect, so it was withdrawn where it cannot be evaluated rather than whitelisted in a shared file. The consequence, named rather than argued: on such a request the quantity rayleigh_phase_velocity_m_per_s is confronted with nothing external. The four pinned legs run on every call and they do catch an error in the machinery every request shares -- the Voigt-to-tensor map, the Christoffel matrix, the traction sign, the radiation condition, the propagator -- but they are references on their own pinned materials, and the two-solver spread is an agreement between two of this engine's own solvers, which is not a reference. WHAT ROUND 3 CLOSED. Round 2 graded the pinned Love leg at love_limit_tolerance = 1e-04 while that leg achieves 1.09e-08, and the slack was reachable THROUGH THE DEFAULT REQUEST: a factor 1.0003 on k*h inside the layer propagator published 4596.176643 m/s -- 1.90e-05 relative, 6.3 times that run's own published half-width -- as `supported` with zero failed gates, and 1.0009 published 4596.002022 m/s at 5.70e-05, 18.9 half-widths, with that leg still passing at 9.76e-05. The default is now 1e-06: a declared parameter, 92x above what the leg achieves, identical on the clean run and on every mutant. MEASURED THIS ROUND on the DEFAULT request through src/lane.py run_one, on fresh copies of the worker: 1.0003 -> `inconclusive`, 48 passed / 1 failed, naming love_wave_limit_matches_the_closed_form at 3.26e-05 against 1e-06; 1.0009 -> `inconclusive` at 9.76e-05 against the same 1e-06; 1.01 -> `inconclusive` at 1.07e-03 with the two-solver gate failing beside it. The clean default request is unchanged at 4596.263924484844 m/s, 49 passed / 0 failed / 2 not_applicable, escalation_required False. WHAT IS STILL OPEN, WITH ITS MEASURED MAGNITUDE. Every pinned leg crosses the propagator with ISOTROPIC media (gold on fused silica at k*h = 3), and the two legs that carry an anisotropic tensor -- cubic silicon, hexagonal zinc oxide -- are BARE half-spaces at k*h = 0 with no propagator to cross. An error that bites only when the LAYER is anisotropic is therefore walked by no pinned leg. Measured: the same 1.0003 factor applied to k*h only for a non-isotropic layer leaves the default request BIT-IDENTICAL (so it is a distinct code path, not a restatement) and publishes {'substrate_code': 0, 'layer_code': 2} -- silicon on fused silica -- at 3636.342234 m/s where 3636.282932 is right: 1.63e-05 relative, 15.8 times that run's own published relative half-width of 1.03e-06, verdict `supported`, 49 passed / 0 FAILED, escalation_required False. NO GATE CONSTRAINS THAT. It shares a closure with the azimuth exclusion immediately above: one reference leg that crosses a propagator built from an anisotropic medium at a nonzero azimuth closes both. The record says so on every such run in the `own_case_closed_form_gate` diagnostic.",
            "RESULT_SHA256 ON A RECORD OF THIS ENGINE DEPENDS ON WHETHER THIS ENTRY IS IN src/engines.py WHEN src/lane.py IS IMPORTED, and until the engine is merged that is a property of the harness that produced the record rather than of the answer. No gate can see it. src/lane.py builds ENGINE_PARAM_UNITS over ENGINES at import time (src/lane.py:288-297), so an ENTRY assigned into engines.ENGINES AFTER `import lane` contributes none of its 25 unit-carrying parameters to that map and one assigned BEFORE contributes all 25. MEASURED ON THE DEFAULT REQUEST BOTH WAYS IN ROUND 4: verdict `supported`, escalation_required False, 51 gates at 49 passed / 0 failed / 2 not_applicable, value 4596.263924484844 m/s, half_width 0.013860328037935687 m/s and request_sha256 2a15ca87c464617c9326f421c0f39ce2cd3d02b2d849e5419cc3d72d00964bd8 are IDENTICAL either way, and contract.verify() passes either way -- but diagnostics.physlite.checks_run, and the clause of physlite_tier_minus_one_screen's detail that quotes it, go 12 -> 14, because polarisation_purity then reaches the PhysLite claim, and that detail is inside the digest. So result_sha256 is df96d9a1986d1ef5f9e5da9cbe275fec3084bd4bcc848f8bd92114044295da59 with the ENTRY assigned after and 50d783d7c927e756f034bc53d1afbedbfb21cfaa3a78a72f91cbb7eac68165e5 with it assigned before. NOTHING PHYSICAL MOVES -- no verdict, no value, no interval, no gate count -- and the field that moves lives in a gate that is not_applicable by design and states in its own text that it supports nothing. It is provenance bookkeeping and it is NOT closed by code: what is done instead is that the engine's coverage study, studies/saw_layer_thickness_selection, regenerates every one of its 39 records with the ENTRY assigned BEFORE src/lane.py is imported -- the configuration merging produces -- and says so with the 12 -> 14 figure in its RUN_REPORT and in outputs/decision.json::provenance. A reader who replays one of those records the other way round reproduces every number in it and not its result_sha256.",
            "NO GATE BOUNDS THE COST OF A LEGAL REQUEST, and the bound that exists is a refusal in a shared file rather than anything this engine owns. The declared box has no cost ceiling in it: tracking_steps to 400, velocity_scan_points to 40000 plus a 2x dense re-scan at every rung, safe_elements_per_wavelength to 400, safe_substrate_depth_wavelengths to 500 and safe_mesh_levels to 8 are all inside the HARD bounds, and extrapolating from the 10.5 s the DEFAULT request took in round 4 that is hours of Stroh work plus a dense Hermitian eigenproblem that does not fit in memory. What makes it a refusal and not a wrong answer, measured rather than assumed: src/lane.py's WORKER_TIMEOUT_DEFAULT = 900.0 s kills it, and the worker contains NO try/except of its own outside _wire.guard_main -- grep-checked in round 4 -- so nothing in it swallows a failure and publishes a derived quantity instead. No cost gate is offered on purpose: a bar built from the run's own cost is the bar-from-the-quantity-it-judges defect this engine is otherwise careful about. The soft bounds (velocity_scan_points 400 to 6000, tracking_steps 4 to 40, safe_mesh_levels 2 to 4) warn and do not refuse.",
        ],
        "params": {
            'substrate_code': ('-', 2, 0, 6, 0, 6, 'half-space material from the shelf in workers/saw_layered_dispersion.py: 0=fused silica, 1=aluminium, 2=silicon (cubic), 3=diamond (cubic), 4=gold, 5=zinc oxide (hexagonal, c along the surface normal, elastic constants only), 6=PMMA'),
            'layer_code': ('-', 0, 0, 6, 0, 6, 'layer material, same shelf; equal to substrate_code means a homogeneous half-space and the bare Rayleigh problem'),
            'frequency_thickness_product_m_per_s': ('m/s', 500.0, 1e-06, 10000000.0, 10.0, 20000.0, 'f times h, the only place frequency and layer thickness enter -- neither appears separately in either solver. 500 m/s is a 1 micron film at 500 MHz; the real ceiling is the k*h gate below and not this bound'),
            'propagation_azimuth_deg': ('deg', 0.0, -180.0, 180.0, -90.0, 90.0, 'propagation direction inside the surface plane, as a rotation of both crystals about the surface normal. 0 and 45 are mirror-plane directions of a cubic (001) surface and pass; 30 is refused by the mirror gate'),
            'branch_code': ('-', 0, 0, 1, 0, 1, "which branch to publish: 0=fundamental sagittal (Rayleigh, or Sezawa-loaded Rayleigh), 1=fundamental shear-horizontal (Love). The other class's fundamental is published as a secondary either way"),
            'tracking_steps': ('-', 6, 2, 400, 4, 40, 'rungs of the frequency-thickness tracking ladder from f*h/tracking_steps up to the request; the tracker exists to make a branch hop visible, and more rungs make its declared step bound easier to satisfy on a steep branch'),
            'max_tracking_step_fraction': ('-', 0.25, 1e-09, 2.0, 0.02, 0.5, 'declared bound on the fractional change of the fundamental between neighbouring rungs; exceeding it FAILS the run as inconclusive rather than being smoothed, because a hop and a steep branch are indistinguishable to the tracker'),
            'velocity_scan_points': ('-', 1200, 40, 40000, 400, 6000, "points in the global scan of the guided window at each rung. This is the engine's dominant cost and its dominant risk: two branches inside one cell present as one local minimum. Gold over fused silica at f*h = 155 m/s needs about 3000"),
            'root_residual_tolerance': ('-', 1e-06, 1e-15, 0.01, 1e-12, 1e-05, 'largest smallest-singular-value of the traction block still accepted as a root; the basis is orthonormal so this number is already relative'),
            'min_root_separation_scan_cells': ('-', 3.0, 1.0, 1000.0, 2.0, 10.0, 'how many scan cells two neighbouring guided roots must be apart before the scan is trusted to have separated them; below 1 cell the criterion is vacuous'),
            'max_kh': ('-', 60.0, 0.001, 10000.0, 5.0, 200.0, "declared ceiling on k*h. The layer propagator's dynamic range is exp(k h |Im p|), about 1e26 at 60, and the SAFE leg needs of order k*h/(2 pi) times elements_per_wavelength elements inside the layer alone"),
            'sublayer_wavenumber_thickness': ('-', 1.0, 0.001, 20.0, 0.25, 2.0, 'k times the thickness of one propagator sublayer; the layer is cut into ceil(k*h / this) pieces with a re-orthonormalisation between them. Above about 20 the per-sublayer exponential overflows a double for a strongly evanescent partial wave'),
            'safe_elements_per_wavelength': ('-', 16.0, 2.0, 400.0, 8.0, 64.0, "quadratic line elements per wavelength in the SAFE leg's depth mesh; the mesh ladder solves this and two coarser-to-finer multiples of it"),
            'safe_substrate_depth_wavelengths': ('-', 6.0, 0.1, 500.0, 3.0, 30.0, 'where the SAFE leg truncates and clamps the half-space, in wavelengths. This truncation is the measured origin of the published two-solver spread, so it is the parameter to move if that spread is too wide'),
            'safe_mesh_levels': ('-', 3, 1, 8, 2, 4, "refinement levels of the SAFE depth mesh; published as a diagnostic interval saying which solver the two-method spread belongs to, never as the observable's uncertainty"),
            'method_agreement_tolerance': ('-', 0.0005, 1e-12, 1.0, 1e-05, 0.02, "relative spread between the two solvers above which the run is inconclusive. This spread IS the published interval, so a failure here is not a narrower error bar, it is the statement that the interval cannot be trusted. READ THE DEFAULT AS A BACKSTOP, NOT AS THE ACHIEVABLE SCALE: measured over ten shelf pairs the spread runs from 2.9e-08 (gold on fused silica, Love branch) through 4.4e-07 (the default case) to 4.0e-05 (fused silica on ZnO), it is dominated by the SAFE leg's clamped truncation depth rather than by either discretisation, and 5e-4 leaves the worst of those about a decade of headroom. The previous default of 5e-3 was four decades above the reference case and was reachable: a 1 percent error in the propagator thickness published a 1.1e-03 error with this gate PASSING at a 1.25e-03 spread. Tighten it toward 1e-5 on an isotropic pair, or raise it if you deepen safe_substrate_depth_wavelengths and still see a wide spread"),
            'isotropic_limit_tolerance': ('-', 1e-06, 1e-16, 0.01, 1e-12, 1e-05, 'relative agreement required between the bare-half-space solver and the isotropic Rayleigh secular equation on fused silica; the measured error is 5.15e-09'),
            'love_limit_tolerance': ('-', 1e-06, 1e-16, 0.1, 1e-09, 0.001, "relative agreement required between the 6x6 layered Stroh solver and the Love closed form for gold over fused silica at love_reference_kh. THIS IS THE ENGINE'S ONLY CHECK THAT REACHES THE LAYER PROPAGATOR ON A REQUEST WITH NO CLOSED FORM OF ITS OWN -- the default, layered, anisotropic case -- so its bar is what bounds a geometry or propagator error there. Round 1 and round 2 set it to 1e-04 while the leg achieves 1.09e-08, and those four decades were reachable through the DEFAULT request: MEASURED by asking for 1e-04 explicitly on copies of the worker, a factor 1.0003 on k*h inside the propagator returns `supported`, escalation_required False, 49 passed / 0 FAILED, publishing 4596.176642527243 m/s (1.90e-05 relative, 6.3 published half-widths), and 1.0009 likewise at 4596.002021544765 m/s (5.70e-05, 18.9 half-widths). At the default of 1e-06 both return `inconclusive` naming this gate, at 3.26e-05 and 9.76e-05. MEASURED HEADROOM, because a bar tightened past what the method delivers is a false-failure machine: 1.09e-08 at the shipped love_reference_kh = 3.0, and the worst value the leg returns anywhere in the declared parameter box where it finds the right root is that same 1.09e-08 -- swept over velocity_scan_points 400..40000, root_residual_tolerance 1e-06..1e-02, polarisation_purity 0.5..1.0, sublayer_wavenumber_thickness 1e-03..20 and love_reference_kh 0.05..20 -- so 1e-06 is 92x of headroom. Two corners return the WRONG root and fail at any bar (velocity_scan_points = 40 gives 0.495; love_reference_kh = 50, past the soft ceiling of 10, gives 0.665), and root_residual_tolerance at 1e-09 or below makes the leg mis-select or find nothing, which fails at either bar. Raising it back to 1e-04 re-opens the window above, which is deliberate: the bar is the caller's"),
            'hexagonal_limit_tolerance': ('-', 1e-06, 1e-16, 0.01, 1e-12, 1e-05, "relative agreement required between the bare-half-space Stroh solver on the shelf's hexagonal row (zinc oxide, c-axis along the surface normal) and the exact transversely-isotropic secular equation for the same constants; the measured error is 2.01e-09. This leg exists because the hexagonal branch of the Voigt map was reachable from substrate_code with no reference covering it: a 3 percent error injected into c13 returned `supported` with zero failed gates and the velocity wrong by 3.96e-04. It is graded like the other exact-solution legs and not like the silicon benchmark, because the reference is the exact root of the same equations and carries no elastic-constant table of its own"),
            'own_case_closed_form_tolerance': ('-', 1e-06, 1e-16, 0.1, 1e-09, 0.0001, "relative agreement required between the published velocity and a closed form for the CALLER'S OWN request, on the requests that have one -- an isotropic Love case, or layer_code equal to substrate_code on an isotropic row. It is a SEPARATE parameter from love_limit_tolerance on purpose. Round 1 made this gate borrow the pinned Love leg's 1e-04, which was that leg's round-1 and round-2 default -- round 3 tightened the pinned leg to 1e-06 too, so nothing in this engine grades anything at 1e-04 any more -- and three and a half decades too loose here: re-measured in round 4, the gap on a healthy run is 1.87e-09 on the Au/SiO2 Love branch, 1.67e-09 on homogeneous fused silica and 5.95e-09 on homogeneous gold, and the borrowed bar left a reachable window in which a 0.03 percent error in the layer thickness inside the propagator published a 3.81e-05 relative error -- about twice the half-width that run itself published -- as `supported` with zero failed gates. At 1e-6 both that mutation and the 1 percent one fail this gate. The gap it measures is set by how precisely the root is refined -- brentq at xtol 1e-12 on a self-consistent k*h converged to 1e-12 -- and not by velocity_scan_points, which only brackets the root, so it does not drift with the scan. Raise it only if you also raise root_residual_tolerance, which is the parameter that lets a sloppier root through"),
            'love_reference_kh': ('-', 3.0, 0.05, 50.0, 0.5, 10.0, 'k*h at which the Love verification leg is evaluated. Below about 0.6 the Love and sagittal fundamentals of that pair come within a few m/s of each other and the leg measures the scan resolution rather than the solver'),
            'published_velocity_tolerance': ('-', 0.01, 1e-06, 1.0, 0.001, 0.05, 'relative agreement required against the tabulated silicon (001)/[100] velocity. Deliberately looser than the closed-form legs: the reference is an external benchmark carrying its own elastic-constant set, and the measured deviation of 4.241e-04 is dominated by which c_ij table is used'),
            'localisation_depth_wavelengths': ('-', 6.0, 0.001, 1000.0, 1.0, 20.0, 'slowest substrate partial-wave decay length still accepted as a surface wave, in wavelengths. A branch approaching the limiting velocity delocalises and stops being a surface wave before it stops being a root'),
            'polarisation_purity': ('-', 0.9, 0.5, 1.0, 0.7, 0.999, 'energy fraction in one polarisation class required to call a mode that class. Below 0.5 two classes could claim the same mode and the classification stops being a partition; on a mirror-plane direction the measured fractions are 1.000000 and 1e-30'),
            'substrate_c12_override_GPa': ('GPa', 0.0, -2000.0, 2000.0, 0.0, 500.0, "replaces the substrate's shelf c12 (or its Lame lambda, for an isotropic entry); 0 means use the shelf. It is here so the positive-definiteness gate is reachable from a request -- 400 GPa on silicon drives the smallest Voigt eigenvalue to -234 GPa -- and so a what-if on the off-diagonal constant does not need a new shelf row"),
            'scan_density_shift_tolerance': ('-', 1e-07, 1e-16, 0.1, 1e-09, 0.0001, "how far the fundamental may move when the guided-window scan is re-run at TWICE the requested velocity_scan_points before the scan is declared unresolved. It was a bare 1e-7 literal in the worker until round 3 with no measurement beside it; it is exposed here because it is the tightest bar in the engine relative to what the method delivers, and therefore the one most likely to produce a FALSE failure. MEASURED HEADROOM, round 3, on the reference case: the shift is 1.53e-08, i.e. 6.5x below this bar -- not the decades the other tolerances carry. Raise it toward 1e-6 if a legitimate request fails here, and read a failure as `the scan may not have separated two branches`, which is this engine's dominant risk"),
            'zero_thickness_limit_tolerance': ('-', 0.001, 1e-16, 0.1, 1e-09, 0.01, "relative agreement required between the sagittal fundamental of the LOADED assembly at f*h/10000 and the bare substrate's own Rayleigh root. It was a bare 1e-3 literal in the worker until round 3. MEASURED on the reference case in round 3: the gap is 7.66e-06, about 130x below this bar, so the default is a loose backstop and not a statement of what the h -> 0 limit achieves -- tighten it toward 1e-5 if you want it to bite. What it tests is the h -> 0 continuity of the SUBSTRATE side (the Schur radiation condition, the traction block, the root tracker); it is structurally blind to the layer propagator, because at k*h ~ 1e-4 the propagator is the identity to round-off whatever medium builds it, and that blindness was measured, not assumed"),
            'mirror_symmetry_tolerance': ('-', 1e-09, 1e-16, 0.01, 1e-12, 1e-06, 'largest stiffness component coupling u2 to the sagittal motion, relative to max|C|, still treated as decoupled. Below double precision nothing can pass; at 30 degrees on silicon the measured defect is 0.0664'),
        },
        'observable': ('rayleigh_phase_velocity_m_per_s', 'm/s'),
    },
}


def engine_ids() -> list[str]:
    return sorted(ENGINES)


def default_request(engine_id: str) -> dict:
    spec = ENGINES[engine_id]
    return {name: meta[1] for name, meta in spec["params"].items()}
