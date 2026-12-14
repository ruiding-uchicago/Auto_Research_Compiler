"""Score the query panel with SciKGFM and keep its top-20 candidates and scores per query.

Input:  $SCIKGFM_DATA/queries/<kg>.jsonl (build_queries.py)
Output: $SCIKGFM_DATA/topm/<kg>.jsonl, one line per query, adding
        retriever_rank / retriever_rr   SciKGFM's filtered rank of the true answer (pessimistic ties)
        topm_ids / topm_scores / topm_texts   top-20 over the filtered candidate set
        true_in_topm, n_candidates
These files feed confidence_gate.py (label-free risk-coverage) and any reranker whose output
agreement_gate.py scores.

Scoring is ULTRA's own tasks.all_negative / strict_negative_mask / compute_ranking on the same
target graph the zero-shot evaluation builds (same overlap filter), with each graph scored by the
fold checkpoint that held it out. --tgt-cap 0 (the default) scores the full context, as in the
paper; --tgt-cap -1 caps every target's message-passing graph at 100,000 edges.

    python evaluation/dump_topm.py --all --device cuda
    python evaluation/dump_topm.py --target zif_orr --device cpu
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import pandas as pd
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "training"))
sys.path.insert(0, os.path.dirname(HERE))
from scikgfm import paths  # noqa: E402
import ultra_runtime as ur  # noqa: E402
import to_ultra  # noqa: E402
import scikgfm_folds as F  # noqa: E402
from scikgfm_eval import leaked_path_for, resolve_tgt_cap, load_checkpoint  # noqa: E402
from ultra import tasks, datasets  # noqa: E402


def _ultra_index(dataset_id):
    """Original entity/relation string -> the index ULTRA's tensors use.

    Two re-indexings sit between a graph's ids and ULTRA's tensors: to_ultra writes integer ids
    (vocab/), and ULTRA's TransductiveDataset.process renumbers those integer tokens by order of first
    appearance over train.txt, valid.txt, test.txt. The second map is not stored on the dataset, so it
    is replayed here.
    """
    d = os.path.join(paths.ULTRA_DATA, dataset_id)

    def _tsv(kind):
        df = pd.read_csv(os.path.join(d, "vocab", f"{kind}.tsv"), sep="\t", header=0,
                         names=["idx", "name"], dtype={"idx": int, "name": str}, keep_default_na=False)
        return dict(zip(df["idx"].astype(str), df["name"]))

    tok2ent, tok2rel = _tsv("entities"), _tsv("relations")
    inv_ent, inv_rel = {}, {}
    for fn in ("train.txt", "valid.txt", "test.txt"):
        p = os.path.join(d, "raw", fn)
        if not os.path.exists(p):
            continue
        with open(p, encoding="utf-8") as fin:
            for line in fin:
                parts = line.split()
                if len(parts) != 3:
                    continue
                u, r, v = parts
                if u not in inv_ent:
                    inv_ent[u] = len(inv_ent)
                if v not in inv_ent:
                    inv_ent[v] = len(inv_ent)
                if r not in inv_rel:
                    inv_rel[r] = len(inv_rel)
    ent2i = {tok2ent[t]: i for t, i in inv_ent.items() if t in tok2ent}
    rel2i = {tok2rel[t]: i for t, i in inv_rel.items() if t in tok2rel}
    return ent2i, rel2i, {i: e for e, i in ent2i.items()}


@torch.no_grad()
def dump_kg(kg, ckpt, topm=20, device_name="cuda", batch_size=4, tgt_cap=0):
    qp = os.path.join(paths.QUERIES, f"{kg}.jsonl")
    if not os.path.exists(qp):
        return {"kg": kg, "skipped": "no query file"}
    queries = [json.loads(l) for l in open(qp)]
    eff_cap = resolve_tgt_cap(tgt_cap)
    meta = to_ultra.build(kg, "tgt", seed=1, shots=None,
                          cap=(eff_cap if eff_cap else to_ultra.DEFAULT_CAP), drop_leaked=leaked_path_for(kg))
    did = meta["dataset_id"]
    ur.register_dataset(did)
    ds = getattr(datasets, did)(root=paths.ULTRA_DATA)
    ent2i, rel2i, i2ent = _ultra_index(did)
    ent_txt = {q["known_id"]: q["known_text"] for q in queries}
    ent_txt.update({q["true_id"]: q["true_text"] for q in queries})

    device = ur.get_device(device_name)
    model, _, _ = load_checkpoint(ckpt, device)
    model.eval()
    data = ds[2].to(device)
    filtered = ur.filtered_graph(ds, device)
    n_ent = int(data.num_nodes)

    # regroup the two directional queries onto their source triple, as ULTRA's test() does
    triples, unmapped = {}, 0
    for q in queries:
        h_id = q["known_id"] if q["direction"] == "tail" else q["true_id"]
        t_id = q["true_id"] if q["direction"] == "tail" else q["known_id"]
        h, t, r = ent2i.get(h_id), ent2i.get(t_id), rel2i.get(q["relation"])
        if h is None or t is None or r is None:
            unmapped += 1
            continue
        triples.setdefault((h, r, t), {})[q["direction"]] = q
    keys = list(triples)
    out, t0 = [], time.time()
    for s in range(0, len(keys), batch_size):
        chunk = keys[s:s + batch_size]
        batch = torch.tensor([[h, t, r] for (h, r, t) in chunk], device=device)
        t_batch, h_batch = tasks.all_negative(data, batch)
        t_pred, h_pred = model(data, t_batch), model(data, h_batch)
        t_mask, h_mask = tasks.strict_negative_mask(filtered, batch)
        pos_h, pos_t, _ = batch.t()
        t_rank = tasks.compute_ranking(t_pred, pos_t, t_mask)
        h_rank = tasks.compute_ranking(h_pred, pos_h, h_mask)
        for j, key in enumerate(chunk):
            for direction, pred, mask, rank, true_i in (("tail", t_pred[j], t_mask[j], t_rank[j], pos_t[j]),
                                                        ("head", h_pred[j], h_mask[j], h_rank[j], pos_h[j])):
                q = triples[key].get(direction)
                if q is None:
                    continue
                sc = pred.clone()
                sc[~mask] = float("-inf")          # filtered candidate set ...
                sc[true_i] = pred[true_i]          # ... with the truth always eligible
                tk = torch.topk(sc, min(topm, n_ent))
                ids = [i2ent.get(i, str(i)) for i in tk.indices.tolist()]
                rk = int(rank)
                out.append({**q, "retriever_rank": rk, "retriever_rr": round(1.0 / rk, 6),
                            "topm_ids": ids, "topm_scores": [round(float(x), 6) for x in tk.values.tolist()],
                            "topm_texts": [ent_txt.get(x, x) for x in ids],
                            "true_in_topm": int(true_i) in tk.indices.tolist(), "n_candidates": n_ent})
    os.makedirs(paths.TOPM, exist_ok=True)
    out.sort(key=lambda o: int(o["qid"].rsplit("_", 1)[1]))
    with open(os.path.join(paths.TOPM, f"{kg}.jsonl"), "w") as fh:
        for o in out:
            fh.write(json.dumps(o, ensure_ascii=False) + "\n")
    nq = len(out)
    return {"kg": kg, "ckpt": os.path.basename(ckpt), "n_queries": nq, "n_unmapped": unmapped,
            "mrr": round(sum(o["retriever_rr"] for o in out) / nq, 5) if nq else None,
            "n_candidates": n_ent, "seconds": round(time.time() - t0, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target")
    ap.add_argument("--all", action="store_true", help="every graph with a query file")
    ap.add_argument("--ckpt", help="explicit checkpoint; default: the fold checkpoint that held the graph out")
    ap.add_argument("--topm", type=int, default=20)
    ap.add_argument("--batch-size", type=int, default=4)
    ap.add_argument("--tgt-cap", type=int, default=0, help="0 full context (default), -1 cap at 100k edges")
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.all:
        targets = sorted(f[:-6] for f in os.listdir(paths.QUERIES) if f.endswith(".jsonl"))
    elif a.target:
        targets = [a.target]
    else:
        ap.error("need --target or --all")
    for i, kg in enumerate(targets, 1):
        if os.path.exists(os.path.join(paths.TOPM, f"{kg}.jsonl")) and not a.force:
            print(f"[{i}/{len(targets)}] {kg:22} skip (exists)", flush=True)
            continue
        ckpt = a.ckpt or os.path.join(paths.CKPT_DIR, f"scikgfm_{F.fold_of(kg)}_full.pth")
        r = dump_kg(kg, ckpt, a.topm, a.device, a.batch_size, a.tgt_cap)
        print(f"[{i}/{len(targets)}] {kg:22} " + json.dumps(r), flush=True)


if __name__ == "__main__":
    main()
