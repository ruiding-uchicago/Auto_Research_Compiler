# Shared ChemFET device module

`chemfet_device.py` is the DEVSIM 2-D nMOS transfer-curve module shared by the
`devsim_fet` engine (`workers/devsim_fet.py`) and the `pfos_bcd_rgfet_audit`
study (`run_device.py`). It is not a registered study.

The module drives a DEVSIM transfer-case script and mesh fixture from a device
root, and confines every generated file to the calling study or run directory.

| Setting | Environment variable | Default |
|---|---|---|
| Device root (`verifier/transfer_case.py`, `gmsh_mos2d.msh`, `gmsh_mos2d_create.py`) | `PHYSROUTE_DEVSIM_FET_ROOT` | `$PHYSROUTE_WORKSPACES_ROOT/devsim_fet` |
| DEVSIM interpreter | `PHYSROUTE_PYTHON_DEVSIM` | `$PHYSROUTE_WORKSPACES_ROOT/devsim/.venv/bin/python` |

The SHA-256 of the module as used for the recorded PFOS audit was
`0bd4032effd15368d71ba6c1c3029e359448821eab0712f95565ba7ce40d5d7f`; this copy
differs from it only in how the two defaults above are resolved.
