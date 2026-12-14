"""The six-fold rotation of the SciKGFM pretraining panel (single source of truth: configs/folds.json).

Each of the 150 graphs is held out by exactly one fold. A fold's checkpoint pretrains on that fold's
mix (the other folds' graphs minus near-twins of its held-out graphs) and is evaluated only on its
own held-out graphs, so every evaluation cell is zero-shot.

    python training/scikgfm_folds.py --list
    python training/scikgfm_folds.py --heldout A
    python training/scikgfm_folds.py --mix A
    python training/scikgfm_folds.py --check
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scikgfm import paths  # noqa: E402

_CFG = json.load(open(paths.FOLDS_JSON))
FOLDS: dict[str, list[str]] = {f: list(v["heldout"]) for f, v in _CFG["folds"].items()}
MIXES: dict[str, list[str]] = {f: list(v["mix"]) for f, v in _CFG["folds"].items()}
ALL_KGS: list[str] = sorted({k for ho in FOLDS.values() for k in ho})
HPARAMS: dict = dict(_CFG["pretraining_hparams"])
MAIN_FOLD = "A"

NEAR_TWINS: dict[str, list[str]] = {}
for _g in _CFG["near_twin_groups"]:
    for _k in _g:
        NEAR_TWINS.setdefault(_k, [])
        NEAR_TWINS[_k] = sorted(set(NEAR_TWINS[_k]) | {x for x in _g if x != _k})

# Graphs that the public data pipeline does not build. The device target graph of the panel is not
# public; its fold assignment is kept so the frozen folds match the released checkpoints exactly.
NOT_PUBLIC = {"fetkg"}


def heldout(fold: str) -> list[str]:
    assert fold in FOLDS, f"unknown fold {fold}; have {list(FOLDS)}"
    return list(FOLDS[fold])


def mix_for_fold(fold: str) -> list[str]:
    """The frozen pretraining mix of a fold, as recorded in its checkpoint manifest."""
    assert fold in MIXES, f"unknown fold {fold}; have {list(MIXES)}"
    return list(MIXES[fold])


def fold_of(kg: str) -> str | None:
    for f, ho in FOLDS.items():
        if kg in ho:
            return f
    return None


def fold_of_tag(tag: str) -> str | None:
    head = (tag or "").split("_", 1)[0]
    return head if head in FOLDS else None


def check() -> None:
    covered = []
    for f in FOLDS:
        ho, mix = set(FOLDS[f]), set(MIXES[f])
        assert not (ho & mix), f"fold {f}: held-out graph in mix: {ho & mix}"
        for h in ho:
            tw = set(NEAR_TWINS.get(h, [])) & mix
            assert not tw, f"fold {f}: near-twin of {h} in mix: {tw}"
        covered += FOLDS[f]
    assert len(covered) == len(set(covered)) == len(ALL_KGS) == _CFG["n_graphs"], "folds must partition the panel"
    print(f"OK: {len(ALL_KGS)} graphs, {len(FOLDS)} folds, each graph held out exactly once, twin-guarded")
    for f in FOLDS:
        print(f"  fold {f}: held out {len(FOLDS[f])}, mix {len(MIXES[f])}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--heldout", metavar="FOLD")
    ap.add_argument("--mix", metavar="FOLD")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.heldout:
        print(",".join(heldout(a.heldout)))
    elif a.mix:
        print(",".join(mix_for_fold(a.mix)))
    elif a.check:
        check()
    elif a.list:
        for f in FOLDS:
            print(f"fold {f}: held out ({len(FOLDS[f])}) {', '.join(FOLDS[f])}")
    else:
        ap.error("need --list, --heldout FOLD, --mix FOLD or --check")


if __name__ == "__main__":
    main()
