"""Zero-shot full-context evaluation over the pretraining panel, fold-isolated.

Each graph is scored by the one fold checkpoint that held it out, so no checkpoint is ever scored on
a graph from its own pretraining mix. Comparator checkpoints (for example the released ULTRA 3g and
50g checkpoints) belong to no fold and score every graph under the identical protocol.

    python evaluation/run_zero_shot_panel.py --device cuda
    python evaluation/run_zero_shot_panel.py --graphs zif_orr,co2rr --device cpu
    python evaluation/run_zero_shot_panel.py --comparator ultra_50g=path/to/ultra_50g.pth \
                                             --comparator ultra_3g=path/to/ultra_3g.pth
    python evaluation/collect_zero_shot.py

Graphs without a built split are skipped and listed at the end.
"""
from __future__ import annotations

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "training"))
sys.path.insert(0, os.path.dirname(HERE))
from scikgfm import paths  # noqa: E402
import scikgfm_folds as F  # noqa: E402
from scikgfm_eval import run_eval_cell  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--graphs", default=None, help="comma list (default: the whole panel)")
    ap.add_argument("--comparator", action="append", default=[], metavar="NAME=PATH")
    ap.add_argument("--skip-scikgfm", action="store_true")
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--tgt-cap", type=int, default=0)
    ap.add_argument("--max-test", type=int, default=5000)
    ap.add_argument("--out-dir", default=os.path.join(paths.RESULTS, "zero_shot"))
    ap.add_argument("--export-ranks-dir", default=None)
    a = ap.parse_args()

    graphs = a.graphs.split(",") if a.graphs else F.ALL_KGS
    comps = [c.split("=", 1) for c in a.comparator]
    skipped = []
    for kg in graphs:
        if not os.path.exists(os.path.join(paths.SPLITS, kg, "id_disjoint.parquet")):
            skipped.append(kg)
            continue
        fold = F.fold_of(kg)
        cells = [] if a.skip_scikgfm else [(f"scikgfm_{fold}_full",
                                            os.path.join(paths.CKPT_DIR, f"scikgfm_{fold}_full.pth"))]
        cells += [(name, path) for name, path in comps]
        for name, path in cells:
            run_eval_cell(os.path.abspath(path), name, kg, 0, 1, device_name=a.device,
                          out_dir=a.out_dir, tgt_cap=a.tgt_cap, max_test=(a.max_test or None),
                          export_ranks_dir=a.export_ranks_dir)
    if skipped:
        print(f"\n{len(skipped)} graph(s) skipped (no split built): {', '.join(skipped)}")


if __name__ == "__main__":
    main()
