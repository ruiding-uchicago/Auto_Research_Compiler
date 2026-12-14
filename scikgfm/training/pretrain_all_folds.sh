#!/usr/bin/env bash
# Pretrain the six fold checkpoints with the released configuration (one GPU per fold).
# Run from the module root. Outputs go to $SCIKGFM_REBUILD_DIR (default: ./checkpoints_rebuild), so
# the released checkpoints in ./checkpoints are never overwritten.
set -euo pipefail
OUT="${SCIKGFM_REBUILD_DIR:-./checkpoints_rebuild}"
mkdir -p "$OUT"
for FOLD in A B C D E F; do
  python training/scikgfm_pretrain.py --tag "${FOLD}_full" --fold "$FOLD" \
    --steps 300000 --batch-size 8 --num-negative 32 --lr 5e-4 --cap 100000 \
    --dim 64 --layers 6 --seed 1 --device cuda --out-ckpt-dir "$OUT"
done
