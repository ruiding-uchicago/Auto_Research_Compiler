"""Path containment, stable JSON, and hashing helpers."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

from config import ROOT


VOLATILE_KEYS = {
    "created_at",
    "duration_seconds",
    "finished_at",
    "started_at",
    "wall_time_seconds",
    "worker_stderr_tail",
}


def require_inside_root(path: Path) -> Path:
    resolved = path.resolve()
    if resolved != ROOT and ROOT not in resolved.parents:
        raise ValueError(f"path escapes catalysis_v2: {resolved}")
    return resolved


def finite_json(value: Any) -> Any:
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {str(key): finite_json(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [finite_json(item) for item in value]
    return value


def stable_bytes(value: Any) -> bytes:
    return (
        json.dumps(
            finite_json(value),
            indent=2,
            sort_keys=True,
            separators=(",", ": "),
        )
        + "\n"
    ).encode("utf-8")


def write_json(path: Path, value: Any) -> None:
    destination = require_inside_root(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".tmp")
    temporary.write_bytes(stable_bytes(value))
    temporary.replace(destination)


def read_json(path: Path) -> Any:
    return json.loads(require_inside_root(path).read_text(encoding="utf-8"))


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(require_inside_root(path).read_bytes())


def canonicalize(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: canonicalize(item)
            for key, item in sorted(value.items())
            if key not in VOLATILE_KEYS
        }
    if isinstance(value, list):
        return [canonicalize(item) for item in value]
    return finite_json(value)


def canonical_sha256(value: Any) -> str:
    return sha256_bytes(stable_bytes(canonicalize(value)))

