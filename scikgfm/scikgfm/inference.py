"""Open-world zero-shot relation completion and path explanations with a SciKGFM checkpoint.

The evaluation harness (evaluation/scikgfm_eval.py) scores a known triple and reports where the true
answer ranked. This module answers an open question instead: given (head, relation, ?), score every
entity of the graph, mask the (head, relation, *) edges the graph already states, and return the
top-k. Scoring needs only the head and the relation (`tasks.all_negative` builds the candidate batch
from them), so a placeholder fills the answer slot. No retraining and no new model code.

A graph is message-passed over its TRAIN edges only, the protocol every reported number uses.
Valid/test edges, when present, are not masked and are flagged `heldout` in the output, so a known
fact the model was not shown is distinguishable from a novel proposal.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass

import torch

from . import paths

paths.add_ultra_to_path()

from torch_geometric.data import Data  # noqa: E402
from ultra import tasks  # noqa: E402


@dataclass
class Graph:
    name: str
    data: Data                 # train-only message-passing graph
    ent_text: list[str]
    rel_text: list[str]
    known: dict                # (h, r) -> set of tails already in the graph
    known_h: dict              # (t, r) -> set of heads already in the graph
    heldout: set               # (h, r, t) triples in valid/test
    n_edges: int


def _read_vocab(path, n_expected=None):
    """vocab TSV is `int_id<TAB>text` with a header row; fall back to the bare id when absent."""
    if not os.path.exists(path):
        return [str(i) for i in range(n_expected or 0)]
    out = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 2:
                continue
            try:
                out[int(parts[0])] = parts[1]
            except ValueError:
                continue          # header row
    n = (max(out) + 1) if out else 0
    return [out.get(i, str(i)) for i in range(max(n, n_expected or 0))]


def _read_int_triples(path):
    out = []
    if not os.path.exists(path):
        return out
    with open(path) as fh:
        for line in fh:
            p = line.split()
            if len(p) == 3:
                out.append((int(p[0]), int(p[1]), int(p[2])))
    return out


def _build(name, triples, ent_text, rel_text, heldout, device) -> Graph:
    if not triples:
        raise ValueError(f"{name}: no train triples")
    h = torch.tensor([t[0] for t in triples])
    r = torch.tensor([t[1] for t in triples])
    t = torch.tensor([t[2] for t in triples])
    n_ent = max(int(max(h.max(), t.max())) + 1, len(ent_text))
    n_rel = max(int(r.max()) + 1, len(rel_text))
    # ULTRA convention: both directions, the inverse of relation r encoded as r + num_relations.
    edge_index = torch.cat([torch.stack([h, t]), torch.stack([t, h])], dim=1)
    edge_type = torch.cat([r, r + n_rel])
    data = Data(edge_index=edge_index, edge_type=edge_type,
                num_nodes=n_ent, num_relations=n_rel * 2).to(device)
    data = tasks.build_relation_graph(data)
    known, known_h = {}, {}
    for a, b, c in triples:
        known.setdefault((a, b), set()).add(c)
        known_h.setdefault((c, b), set()).add(a)
    ent_text = list(ent_text) + [str(i) for i in range(len(ent_text), n_ent)]
    rel_text = list(rel_text) + [str(i) for i in range(len(rel_text), n_rel)]
    return Graph(name=name, data=data, ent_text=ent_text, rel_text=rel_text, known=known,
                 known_h=known_h, heldout=heldout, n_edges=len(triples))


def load_ultra_dataset(dataset_dir: str, device="cpu") -> Graph:
    """Load an ULTRA-format dataset written by training/to_ultra.py:
    <dir>/raw/{train,valid,test}.txt (integer ids) and <dir>/vocab/{entities,relations}.tsv."""
    raw = os.path.join(dataset_dir, "raw")
    triples = _read_int_triples(os.path.join(raw, "train.txt"))
    heldout = set(_read_int_triples(os.path.join(raw, "valid.txt")))
    heldout |= set(_read_int_triples(os.path.join(raw, "test.txt")))
    ent = _read_vocab(os.path.join(dataset_dir, "vocab", "entities.tsv"))
    rel = _read_vocab(os.path.join(dataset_dir, "vocab", "relations.tsv"))
    return _build(os.path.basename(os.path.normpath(dataset_dir)), triples, ent, rel, heldout, device)


def load_tsv(path: str, device="cpu") -> Graph:
    """Load a plain `head<TAB>relation<TAB>tail` file of string identifiers (no header)."""
    ents, rels, triples = {}, {}, []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            p = line.rstrip("\n").split("\t")
            if len(p) != 3:
                continue
            h, r, t = p
            hi = ents.setdefault(h, len(ents))
            ri = rels.setdefault(r, len(rels))
            ti = ents.setdefault(t, len(ents))
            triples.append((hi, ri, ti))
    ent_text = sorted(ents, key=ents.get)
    rel_text = sorted(rels, key=rels.get)
    return _build(os.path.basename(path), triples, ent_text, rel_text, set(), device)


def _facts(g: Graph, e: int, limit=4):
    """An entity's own edges as readable (relation, value) pairs: outgoing first, then incoming.
    Scientific graphs name entities with machine ids; their edges are what a reader can judge."""
    out = []
    for (h, r), ts in g.known.items():
        if h != e:
            continue
        for tt in sorted(ts)[:1]:
            out.append({"rel": g.rel_text[r], "val": g.ent_text[tt], "dir": "out"})
        if len(out) >= limit:
            return out
    for (tt, r), hs in g.known_h.items():
        if tt != e:
            continue
        for hh in sorted(hs)[:1]:
            out.append({"rel": g.rel_text[r], "val": g.ent_text[hh], "dir": "in"})
        if len(out) >= limit:
            break
    return out


@torch.no_grad()
def predict(model, g: Graph, head: int, rel: int, direction="tail", topk=20):
    """Score every entity for (head, rel, ?), or (?, rel, head) when direction='head'.

    Entities already linked to (head, rel) are masked: restating a fact is not a prediction.
    `prob` is the softmax over the returned top-k scores; its entropy is the label-free confidence
    signal of the deployment gate (evaluation/confidence_gate.py).
    """
    dev = g.data.edge_index.device
    n = g.data.num_nodes
    n_rel = g.data.num_relations // 2
    if direction not in ("tail", "head"):
        raise ValueError(f"direction must be 'tail' or 'head', got {direction!r}")
    if not 0 <= head < n:
        raise ValueError(f"entity id {head} out of range 0..{n - 1} for {g.name}")
    # ids n_rel..2*n_rel-1 are the inverse edges of the message-passing graph; only direct
    # relations are askable here.
    if not 0 <= rel < n_rel:
        raise ValueError(f"relation id {rel} out of range 0..{n_rel - 1} for {g.name}")
    topk = max(1, int(topk))
    t0 = time.time()

    if direction == "tail":
        batch = torch.tensor([[head, 0, rel]], device=dev)          # 0 = placeholder tail
        cand_batch, _ = tasks.all_negative(g.data, batch)
        seen = g.known.get((head, rel), set())
    else:
        batch = torch.tensor([[0, head, rel]], device=dev)          # 0 = placeholder head
        _, cand_batch = tasks.all_negative(g.data, batch)
        seen = g.known_h.get((head, rel), set())
    pred = model(g.data, cand_batch)[0]

    score = pred.clone().float()
    if seen:
        score[torch.tensor(sorted(seen), device=dev)] = float("-inf")
    score[head] = float("-inf")                                     # never answer with the query itself
    n_cand = int(torch.isfinite(score).sum().item())
    top = torch.topk(score, min(topk, n_cand))
    ids, raw = top.indices.tolist(), top.values.tolist()
    probs = torch.softmax(top.values, dim=0)
    entropy = float(-(probs * torch.log(probs.clamp_min(1e-12))).sum())

    def _is_heldout(e):
        return ((head, rel, e) if direction == "tail" else (e, rel, head)) in g.heldout

    return {
        "graph": g.name,
        "query": {"head": g.ent_text[head], "rel": g.rel_text[rel], "direction": direction},
        "elapsed_ms": round((time.time() - t0) * 1000, 1),
        "n_candidates": n_cand,
        "n_masked": len(seen),
        "top_k_entropy": round(entropy, 4),
        "results": [{"rank": i + 1, "id": e, "text": g.ent_text[e], "score": round(raw[i], 4),
                     "prob": round(float(probs[i]), 4), "heldout": _is_heldout(e),
                     "facts": _facts(g, e)} for i, e in enumerate(ids)],
    }


@torch.no_grad()
def _relation_reps(model, g: Graph, rel: int):
    """The relation-model output that EntityNBFNet.forward normally injects; visualize() needs it."""
    return model.relation_model(g.data.relation_graph,
                                query=torch.tensor([rel], device=g.data.edge_index.device))


def explain(model, g: Graph, head: int, rel: int, target: int, max_paths=8):
    """The paths through the graph that drive the score of (head, rel, target).

    NBFNet is a Bellman-Ford iteration, so a score is a sum over paths. ULTRA's visualize() recovers
    the strongest ones from the gradient of the score with respect to each edge weight and a beam
    search over that gradient field: the model's own evidence. Inverse relations print with a
    leading `~`.
    """
    ent = model.entity_model
    dev = g.data.edge_index.device
    nr = g.data.num_relations // 2
    rel_rep = _relation_reps(model, g, rel)
    ent.query = rel_rep
    for layer in ent.layers:
        layer.relation = rel_rep
    batch = torch.tensor([[head, target, rel]], device=dev)
    paths_, weights = ent.visualize(g.data, batch)

    def rtxt(rid):
        inv = rid >= nr
        b = rid - nr if inv else rid
        return ("~" if inv else "") + g.rel_text[b]

    seen, out = set(), []
    for p, w in zip(paths_, weights):
        key = tuple((int(a), int(b), int(r)) for a, b, r in p)
        if not key or key in seen:
            continue
        seen.add(key)
        out.append({"weight": round(float(w), 5),
                    "steps": [{"h": g.ent_text[a], "r": rtxt(r), "t": g.ent_text[b]} for a, b, r in key]})
        if len(out) >= max_paths:
            break
    return {"query": {"head": g.ent_text[head], "rel": g.rel_text[rel], "target": g.ent_text[target]},
            "paths": out}
