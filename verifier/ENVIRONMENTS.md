# Solver environments

OmniPhysVerifier runs every engine's worker as a separate process under the interpreter the
registry names for it. The solvers live in those interpreters; none is vendored or
redistributed here. The registry (`src/engines.py`) resolves every interpreter and binary
from environment variables, so the same checkout runs on any machine once the variables
point at installed environments.

An engine whose interpreter, binary or package is absent fails closed: the record is
`inconclusive` and its reason names the missing interpreter or import. Nothing is skipped
silently.

## Environment variables

| Variable | Used for | Default |
|---|---|---|
| `PHYSROUTE_WORKSPACES_ROOT` | Root under which the per-solver environments below live | the repository root |
| `PHYSROUTE_LANE_PYTHON` | The verifier's own interpreter (numpy, scipy, PySCF, scikit-fem, PyBaMM, RDKit, geomeTRIC, jsonschema) | `verifier/.venv-lane/bin/python` |
| `PHYSROUTE_MEEP_PYTHON` | Meep | `verifier/.conda-meep/bin/python` |
| `PHYSROUTE_UMA_PYTHON` | FAIRChem UMA, ASE, RDKit, OpenMM, AmberTools, pymatgen, SevenNet | `$PHYSROUTE_WORKSPACES_ROOT/uma/bin/python` |
| `PHYSROUTE_SYSTEM_PYTHON` | Plain CPython 3 with numpy, for engines that drive a standalone binary | first `python3` on `PATH` |
| `PHYSROUTE_PYTHON_CANTERA` | Cantera | `$PHYSROUTE_WORKSPACES_ROOT/cantera/.venv/bin/python` |
| `PHYSROUTE_PYTHON_PYGAPS` | pyGAPS | `$PHYSROUTE_WORKSPACES_ROOT/pygaps/.venv/bin/python` |
| `PHYSROUTE_PYTHON_OPENPNM` | OpenPNM | `$PHYSROUTE_WORKSPACES_ROOT/openpnm/.venv/bin/python` |
| `PHYSROUTE_PYTHON_SOLCORE` | Solcore | `$PHYSROUTE_WORKSPACES_ROOT/solcore/.venv/bin/python` |
| `PHYSROUTE_PYTHON_DEVSIM` | DEVSIM | `$PHYSROUTE_WORKSPACES_ROOT/devsim/.venv/bin/python` |
| `PHYSROUTE_PYTHON_CADET` | CADET-Python, xtb-python, ASE, pymatgen | `$PHYSROUTE_WORKSPACES_ROOT/cadet/.venv/bin/python` |
| `PHYSROUTE_PYTHON_RUPTURA` | RUPTURA | `$PHYSROUTE_WORKSPACES_ROOT/ruptura/.venv/bin/python` |
| `PHYSROUTE_PYTHON_GRCWA` | grcwa | `$PHYSROUTE_WORKSPACES_ROOT/grcwa/.venv/bin/python` |
| `PHYSROUTE_PYTHON_PMUTT` | pMuTT | `$PHYSROUTE_WORKSPACES_ROOT/pmutt/.venv/bin/python` |
| `PHYSROUTE_PYTHON_PYEQL` | pyEQL | `$PHYSROUTE_WORKSPACES_ROOT/pyeql/.venv/bin/python` |
| `PHYSROUTE_PYTHON_PYIMPSPEC` | pyimpspec | `$PHYSROUTE_WORKSPACES_ROOT/pyimpspec/.venv/bin/python` |
| `PHYSROUTE_XTB_PYTHON` | xtb-python check tier of `ester_elimination_barrier`; xTB stages of the PFAS studies | `python3` |
| `PHYSROUTE_NGSPICE_BINARY` | ngspice executable | `$PHYSROUTE_WORKSPACES_ROOT/ngspice/bin/ngspice` |
| `PHYSROUTE_RASPA3_BINARY` | RASPA3 executable | `$PHYSROUTE_WORKSPACES_ROOT/raspa3/bin/raspa3` |
| `PHYSROUTE_RASPA3_LIB` | RASPA3 runtime library directory | `$PHYSROUTE_WORKSPACES_ROOT/raspa3/lib` |
| `PHYSROUTE_RASPA3_SOURCE` | RASPA3 source tree (example molecule definitions) | `$PHYSROUTE_WORKSPACES_ROOT/raspa3/upstream` |
| `PHYSROUTE_CADET_PREFIX` | CADET-Core install prefix | `$PHYSROUTE_WORKSPACES_ROOT/cadet/install/cadet-frontend` |
| `PHYSROUTE_DEVSIM_FET_ROOT` | DEVSIM 2-D nMOS transfer-case driver and mesh used by `devsim_fet` (see `studies/chemfet_device/README.md`) | `$PHYSROUTE_WORKSPACES_ROOT/devsim_fet` |
| `AMBERHOME` | AmberTools (`antechamber`, `parmchk2`, `tleap`) for the OpenMM engines | the prefix of the running interpreter |
| `PHYSROUTE_RDKIT_PYTHON` | Interpreter with RDKit for `tools/molecular_library_*.py` | `python3` |
| `PHYSROUTE_ASTMG173_CSV` | ASTM G173 spectrum for `physlite/generate_tables.py` | Solcore's bundled copy under `$PHYSROUTE_WORKSPACES_ROOT/solcore/upstream` |
| `PHYSROUTE_CORE_MOF_2019` | Unpacked CoRE MOF 2019 release for `library/tools/select_core_mof.py` | `verifier/library/datasets/core_mof_2019` |
| `PHYSROUTE_USER_AGENT` | HTTP user agent of the library fetch scripts | `omniphysverifier-library-build/1.0` |

Shelf switches (`PHYSROUTE_MONOMER_SHELF`, `PHYSROUTE_COLORIMETRY_SHELF`,
`PHYSROUTE_SHEET_SHELF`, `PHYSROUTE_POLYMER_SHELF`, `PHYSROUTE_LIBRARY_MANIFEST`) accept
`off` to load an empty shelf during a rebuild.

`env.example.sh` sets every variable for a layout with all environments under one root.

## Engines by environment

| Environment variable | Engines | Solver packages | Install |
|---|---|---|---|
| `PHYSROUTE_LANE_PYTHON` | `pyscf_dft`, `pyscf_complex`, `conjugated_monomer_excitation`, `binding_delta`, `competitive_binding`, `chemfet_transduction`, `devsim_fet`, `skfem_poisson`, `skfem_elasticity`, `pybamm_battery`, `voltammetry_diffusion`, `solution_colour_metric`, `schottky_contact_transport`, `mie_coated_sphere`, `oxide_stack_eis`, `polymer_solvent_miscibility`, `stick_slip_1dof`, `slab_mode_eigengate`, `saw_layered_dispersion` | numpy, scipy, PySCF, geomeTRIC, RDKit, scikit-fem, PyBaMM, jsonschema | https://pyscf.org, https://github.com/leeping/geomeTRIC, https://www.rdkit.org, https://github.com/kinnala/scikit-fem, https://pybamm.org |
| `PHYSROUTE_UMA_PYTHON` | `uma_interaction`, `uma_complex`, `uma_surface`, `uma_vibrations`, `uma_sheet_adsorption`, `uma_solid_migration`, `uma_solid_migration_v2`, `alloy_formation_hull`, `ester_elimination_barrier`, `openmm_solvation`, `nafion_water_diffusion` | FAIRChem (UMA-S-1p1 checkpoint), ASE, RDKit, pymatgen, SevenNet, OpenMM, AmberTools | https://github.com/facebookresearch/fairchem (UMA weights: https://huggingface.co/facebook/UMA, gated), https://wiki.fysik.dtu.dk/ase, https://github.com/MDIL-SNU/SevenNet, https://openmm.org, https://ambermd.org/AmberTools.php |
| `PHYSROUTE_MEEP_PYTHON` | `meep_fdtd`, `meep_lspr_cylinder` | Meep (conda-forge `pymeep`), scipy | https://meep.readthedocs.io |
| `PHYSROUTE_PYTHON_CADET` | `cadet_column`, `xtb_complex`, `xtb_molecular`, `materials_gate` | CADET-Python with CADET-Core, xtb-python, ASE, pymatgen | https://cadet.github.io, https://github.com/grimme-lab/xtb-python, https://pymatgen.org |
| `PHYSROUTE_PYTHON_SOLCORE` | `solcore_optics`, `ngspice_circuit` | Solcore; ngspice binary via `PHYSROUTE_NGSPICE_BINARY` | https://github.com/qpv-research-group/solcore5, https://ngspice.sourceforge.io |
| `PHYSROUTE_SYSTEM_PYTHON` | `raspa3_gcmc`, `sheet_gate_capacitance` | numpy; RASPA3 binary via `PHYSROUTE_RASPA3_BINARY` | https://github.com/iRASPA/RASPA3 |
| `PHYSROUTE_PYTHON_CANTERA` | `cantera_kinetics` | Cantera | https://cantera.org/install |
| `PHYSROUTE_PYTHON_PYGAPS` | `pygaps_isotherm` | pyGAPS | https://github.com/pauliacomi/pyGAPS |
| `PHYSROUTE_PYTHON_OPENPNM` | `openpnm_transport` | OpenPNM | https://openpnm.org |
| `PHYSROUTE_PYTHON_DEVSIM` | `devsim_moscap` (and the transfer cases of `devsim_fet`) | DEVSIM | https://devsim.org |
| `PHYSROUTE_PYTHON_RUPTURA` | `ruptura_column` | RUPTURA | https://github.com/iRASPA/RUPTURA |
| `PHYSROUTE_PYTHON_GRCWA` | `grcwa_grating` | grcwa | https://github.com/weiliangjinca/grcwa |
| `PHYSROUTE_PYTHON_PMUTT` | `pmutt_thermo` | pMuTT | https://github.com/VlachosGroup/pMuTT |
| `PHYSROUTE_PYTHON_PYEQL` | `solution_chemistry` | pyEQL | https://github.com/KingsburyLab/pyEQL |
| `PHYSROUTE_PYTHON_PYIMPSPEC` | `pyimpspec_eis` | pyimpspec | https://github.com/vyrjana/pyimpspec |

Together these cover all 49 engines across 15 interpreter environments. Engines in one
environment share it because they need the same packages; any environment can be split
by pointing its variable at a different interpreter.

## Licensing of external solvers

Every solver is invoked as a separate process through its own public interface. Each
package keeps its own license (for example, Meep and CADET are GPL-licensed, xtb is
LGPL-licensed, and the UMA checkpoint carries the license accepted on Hugging Face);
none of their code or weights is distributed in this repository.

## Data inputs

Shelves and study inputs that users fetch themselves are listed in `THIRD_PARTY.md`,
together with the scripts that rebuild them.
