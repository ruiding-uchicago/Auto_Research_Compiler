#!/bin/sh
set -eu

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
[ "$(basename -- "$ROOT")" = "co2_ch4_separation" ] || {
  printf '%s\n' "workspace root guard failed" >&2
  exit 2
}

exec python3 "$ROOT/registered_wrapper_validation.py" "$@"
