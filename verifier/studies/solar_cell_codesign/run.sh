#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
LANE=$(CDPATH= cd -- "$ROOT/../.." && pwd)
PYTHON=${PHYSROUTE_LANE_PYTHON:-$LANE/.venv-lane/bin/python}
export PYTHONDONTWRITEBYTECODE=1
"$PYTHON" -B "$ROOT/run_pipeline.py" "$@"
"$PYTHON" -B "$ROOT/verify.py"
