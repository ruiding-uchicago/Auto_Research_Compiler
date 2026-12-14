#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
WORKSPACES_ROOT=${PHYSROUTE_WORKSPACES_ROOT:-"$(CDPATH= cd -- "$ROOT/../../.." && pwd)"}
UMA_PY=${PHYSROUTE_UMA_PYTHON:-"$WORKSPACES_ROOT/uma/bin/python"}
XTB_PY=${PHYSROUTE_XTB_PYTHON:-"$WORKSPACES_ROOT/cadet/.venv/bin/python"}
PYSCF_PY=${PHYSROUTE_LANE_PYTHON:-"$ROOT/../../.venv-lane/bin/python"}

cd "$ROOT"
export PYTHONDONTWRITEBYTECODE=1
export TMPDIR="$ROOT/runtime/pipeline_tmp"
mkdir -p "$TMPDIR"

allow_scientific_inconclusive() {
    set +e
    "$@"
    code=$?
    set -e
    if [ "$code" -ne 0 ] && [ "$code" -ne 2 ]; then
        return "$code"
    fi
}

"$UMA_PY" -B build_inputs.py
"$UMA_PY" -B source_data.py
"$UMA_PY" -B freeze_protocol.py
allow_scientific_inconclusive "$UMA_PY" -B workers/uma_stage.py --threads 4
allow_scientific_inconclusive "$XTB_PY" -B workers/xtb_stage.py --threads 4
"$PYSCF_PY" -B pyscf_feasibility.py
allow_scientific_inconclusive "$UMA_PY" -B fit_adapter.py
allow_scientific_inconclusive "$UMA_PY" -B run_device.py

allow_scientific_inconclusive "$UMA_PY" -B workers/uma_stage.py \
    --threads 4 \
    --case pfos__wide_thread_head_out \
    --output-dir outputs/rerun/uma \
    --summary-output outputs/rerun/UMA_STAGE.json \
    --run-root runs/uma_rerun
allow_scientific_inconclusive "$XTB_PY" -B workers/xtb_stage.py \
    --threads 4 \
    --case pfos__wide_thread_head_out \
    --uma-dir outputs/rerun/uma \
    --output-dir outputs/rerun/xtb \
    --summary-output outputs/rerun/XTB_STAGE.json \
    --run-root runs/xtb_rerun
allow_scientific_inconclusive "$UMA_PY" -B fit_adapter.py \
    --output outputs/rerun/ADAPTER.json
allow_scientific_inconclusive "$UMA_PY" -B run_device.py \
    --sidecar-root runs/devsim_rerun \
    --output outputs/rerun/DEVICE_STAGE.json
allow_scientific_inconclusive "$UMA_PY" -B rerun_evidence.py
"$PYSCF_PY" -B build_portfolio_evidence.py

# Finalize after the rerun so the primary decision records the complete
# executed-engine evidence, portfolio coverage, and reproducibility status.
"$UMA_PY" -B finalize_design.py

"$UMA_PY" -B -m unittest discover -s tests -p 'test_*.py' -v
"$UMA_PY" -B make_manifest.py
"$UMA_PY" -B verify_artifacts.py
