#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
LANE=$(CDPATH= cd -- "$ROOT/../.." && pwd)
PYTHON=${PYTHON:-"$LANE/.venv-lane/bin/python"}
export PYTHONDONTWRITEBYTECODE=1
export TMPDIR="$ROOT/tmp"
mkdir -p "$TMPDIR"
exec "$PYTHON" -B "$ROOT/run_pipeline.py" "$@"
