"""Command-line zero-shot relation completion with a SciKGFM fold checkpoint.

    # a plain head<TAB>relation<TAB>tail file of string ids
    python -m scikgfm.predict --tsv my_graph.tsv --head "mat:sio2" --relation has_bandgap --topk 10

    # an ULTRA-format dataset written by training/to_ultra.py
    python -m scikgfm.predict --dataset $SCIKGFM_DATA/ultra/zif_orr__tgt --head-id 12 --relation-id 3

    # path explanation for one candidate
    python -m scikgfm.predict --tsv my_graph.tsv --head "mat:sio2" --relation has_bandgap --explain "bin:bandgap_q4"

Choose the fold with --fold: F is the released checkpoint, and A..E are available after
rebuilding them with training/. For a graph from the pretraining panel, use the fold that held it
out (configs/folds.json) so the prediction stays zero-shot; any fold works for a new graph.
"""
from __future__ import annotations

import argparse
import json

from .inference import explain, load_tsv, load_ultra_dataset, predict
from .model import count_parameters, load_model


def _lookup(names, value, what):
    try:
        return names.index(value)
    except ValueError:
        raise SystemExit(f"unknown {what}: {value!r}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--tsv", help="head<TAB>relation<TAB>tail file")
    src.add_argument("--dataset", help="ULTRA-format dataset directory")
    ap.add_argument("--fold", default="F", help="F (the released checkpoint), A..E after rebuilding, or a checkpoint path")
    ap.add_argument("--head", help="entity name (as written in the graph)")
    ap.add_argument("--head-id", type=int)
    ap.add_argument("--relation", help="relation name (as written in the graph)")
    ap.add_argument("--relation-id", type=int)
    ap.add_argument("--direction", choices=["tail", "head"], default="tail")
    ap.add_argument("--topk", type=int, default=10)
    ap.add_argument("--explain", help="candidate entity name to explain instead of ranking")
    ap.add_argument("--device", default="cpu")
    a = ap.parse_args(argv)

    g = load_tsv(a.tsv, a.device) if a.tsv else load_ultra_dataset(a.dataset, a.device)
    model = load_model(a.fold, a.device)
    head = a.head_id if a.head_id is not None else _lookup(g.ent_text, a.head, "entity")
    rel = a.relation_id if a.relation_id is not None else _lookup(g.rel_text, a.relation, "relation")
    if a.explain:
        out = explain(model, g, head, rel, _lookup(g.ent_text, a.explain, "entity"))
    else:
        out = predict(model, g, head, rel, a.direction, a.topk)
        out["n_parameters"] = count_parameters(model)
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
