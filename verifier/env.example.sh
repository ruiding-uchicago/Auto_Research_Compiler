# Source this file after editing ROOT: `. ./env.example.sh`
# Every solver environment lives under one root; see ENVIRONMENTS.md for the packages each needs.
ROOT="${PHYSROUTE_WORKSPACES_ROOT:-$HOME/physroute-envs}"
export PHYSROUTE_WORKSPACES_ROOT="$ROOT"

export PHYSROUTE_LANE_PYTHON="$ROOT/lane/bin/python"
export PHYSROUTE_MEEP_PYTHON="$ROOT/meep/bin/python"
export PHYSROUTE_UMA_PYTHON="$ROOT/uma/bin/python"
export PHYSROUTE_SYSTEM_PYTHON="$(command -v python3)"
export PHYSROUTE_XTB_PYTHON="$ROOT/cadet/.venv/bin/python"

export PHYSROUTE_PYTHON_CANTERA="$ROOT/cantera/.venv/bin/python"
export PHYSROUTE_PYTHON_PYGAPS="$ROOT/pygaps/.venv/bin/python"
export PHYSROUTE_PYTHON_OPENPNM="$ROOT/openpnm/.venv/bin/python"
export PHYSROUTE_PYTHON_SOLCORE="$ROOT/solcore/.venv/bin/python"
export PHYSROUTE_PYTHON_DEVSIM="$ROOT/devsim/.venv/bin/python"
export PHYSROUTE_PYTHON_CADET="$ROOT/cadet/.venv/bin/python"
export PHYSROUTE_PYTHON_RUPTURA="$ROOT/ruptura/.venv/bin/python"
export PHYSROUTE_PYTHON_GRCWA="$ROOT/grcwa/.venv/bin/python"
export PHYSROUTE_PYTHON_PMUTT="$ROOT/pmutt/.venv/bin/python"
export PHYSROUTE_PYTHON_PYEQL="$ROOT/pyeql/.venv/bin/python"
export PHYSROUTE_PYTHON_PYIMPSPEC="$ROOT/pyimpspec/.venv/bin/python"

export PHYSROUTE_NGSPICE_BINARY="$ROOT/ngspice/bin/ngspice"
export PHYSROUTE_RASPA3_BINARY="$ROOT/raspa3/bin/raspa3"
export PHYSROUTE_RASPA3_LIB="$ROOT/raspa3/lib"
export PHYSROUTE_RASPA3_SOURCE="$ROOT/raspa3/upstream"
export PHYSROUTE_CADET_PREFIX="$ROOT/cadet/install/cadet-frontend"
export PHYSROUTE_DEVSIM_FET_ROOT="$ROOT/devsim_fet"
