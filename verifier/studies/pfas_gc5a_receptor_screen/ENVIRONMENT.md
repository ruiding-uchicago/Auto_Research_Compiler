# Observed CPU environments

These are the existing interpreters used for the retained run. No package was
installed or modified by this branch.

| Stage | Interpreter | Python | Relevant packages |
|---|---|---:|---|
| Build, tests, UMA | `$PHYSROUTE_UMA_PYTHON` | 3.12.11 | RDKit 2025.03.3; ASE 3.27.0; fairchem-core 2.4.0; torch 2.10.0 |
| Full/local xTB | `$PHYSROUTE_XTB_PYTHON` | 3.12.7 | Python package metadata `xtb` 22.1; module/lib version 20.2; ASE 3.27.0; RDKit 2025.03.5; NumPy 2.2.6 |
| Local DFT | `$PHYSROUTE_LANE_PYTHON` | 3.13.0 | PySCF 2.14.0; NumPy 2.5.2 |

All model/quantum stages set their CPU thread count to four in the retained run.
UMA explicitly requests `device="cpu"`; neither MPS nor GPU is used. PySCF's
`def2-SVPD` basis and ghost-atom syntax were separately instantiated before the
production local counterpoise calculations.

The fairchem checkpoint was already available to the environment. This branch
contains no credential, API key, model checkpoint, or copied environment.
