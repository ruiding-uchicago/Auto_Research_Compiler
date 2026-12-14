"""The SciKGFM model: the unmodified ULTRA architecture at dim 64, 6 layers (168,705 parameters)."""
from __future__ import annotations

import os
import re

import torch

from . import paths

paths.add_ultra_to_path()

import easydict  # noqa: E402
from ultra.models import Ultra  # noqa: E402

FOLDS = ("A", "B", "C", "D", "E", "F")


def build_ultra(dim: int = 64, layers: int = 6) -> Ultra:
    """ULTRA with the exact configuration of the scikgfm_<fold>_full checkpoints."""
    hd = [dim] * layers
    common = {"input_dim": dim, "hidden_dims": hd, "message_func": "distmult",
              "aggregate_func": "sum", "short_cut": True, "layer_norm": True}
    rel = easydict.EasyDict({"class": "RelNBFNet", **common})
    ent = easydict.EasyDict({"class": "EntityNBFNet", **common})
    return Ultra(rel_model_cfg=rel, entity_model_cfg=ent)


def infer_dim_layers(state_dict: dict) -> tuple[int, int]:
    """Read (dim, layers) off a state dict, so non-default ULTRA checkpoints load too."""
    dim, layers = None, set()
    for k, v in state_dict.items():
        if dim is None and k.endswith("relation_model.layers.0.layer_norm.weight"):
            dim = int(v.shape[0])
        m = re.search(r"relation_model\.layers\.(\d+)\.", k)
        if m:
            layers.add(int(m.group(1)))
    return dim or 64, (max(layers) + 1 if layers else 6)


def checkpoint_path(fold_or_path: str) -> str:
    """'A'..'F' -> the fold checkpoint in SCIKGFM_CKPT_DIR; anything else is taken as a path."""
    if fold_or_path in FOLDS:
        path = os.path.join(paths.CKPT_DIR, f"scikgfm_{fold_or_path}_full.pth")
        if not os.path.exists(path):
            raise FileNotFoundError(
                f"{path} not found. This release ships the fold-F checkpoint; rebuild fold "
                f"{fold_or_path} with training/scikgfm_pretrain.py --fold {fold_or_path}.")
        return path
    return fold_or_path


def load_model(fold_or_path: str = "F", device: str | torch.device = "cpu") -> Ultra:
    """Load a SciKGFM fold checkpoint (or any ULTRA-format checkpoint) in eval mode."""
    st = torch.load(checkpoint_path(fold_or_path), map_location="cpu", weights_only=False)
    sd = st["model"] if "model" in st else st
    model = build_ultra(*infer_dim_layers(sd))
    model.load_state_dict(sd)
    return model.to(device).eval()


def count_parameters(model: torch.nn.Module) -> int:
    return sum(p.numel() for p in model.parameters())
