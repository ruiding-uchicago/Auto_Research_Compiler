#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
LANE=$(CDPATH= cd -- "$ROOT/../.." && pwd)
PYTHON=${PYTHON:-"$LANE/.venv-lane/bin/python"}
export PYTHONDONTWRITEBYTECODE=1
exec "$PYTHON" -B "$ROOT/verify.py" "$@"
