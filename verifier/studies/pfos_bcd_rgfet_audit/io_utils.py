"""Deterministic, workspace-confined records for the PFOS beta-CD branch."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent


def stable_bytes(value: Any) -> bytes:
    return (
        json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        )
        + "\n"
    ).encode("ascii")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def md5_file(path: Path) -> str:
    digest = hashlib.md5(usedforsecurity=False)
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def git_blob_sha1(path: Path) -> str:
    data = path.read_bytes()
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data, usedforsecurity=False).hexdigest()


def content_hash(value: Any) -> str:
    return sha256_bytes(stable_bytes(value))


def envelope(schema: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema": schema,
        "payload": payload,
        "payload_sha256": content_hash(payload),
    }


def verify_envelope(record: dict[str, Any]) -> bool:
    return (
        isinstance(record, dict)
        and isinstance(record.get("payload"), dict)
        and record.get("payload_sha256") == content_hash(record["payload"])
    )


def require_within(path: Path, root: Path = ROOT) -> Path:
    resolved = path.resolve()
    try:
        resolved.relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError(f"path leaves owned workspace {root}: {resolved}") from exc
    return resolved


def write_json(path: Path, value: Any) -> None:
    """Write canonical JSON atomically; never replace a conflicting record."""
    path = require_within(path)
    data = stable_bytes(value)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != data:
            raise FileExistsError(f"refusing to overwrite conflicting record: {path}")
        return
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def read_envelope(path: Path, schema: str | None = None) -> dict[str, Any]:
    record = json.loads(path.read_text(encoding="utf-8"))
    if not verify_envelope(record):
        raise ValueError(f"content envelope hash mismatch: {path}")
    if schema is not None and record.get("schema") != schema:
        raise ValueError(f"{path}: expected schema {schema}, got {record.get('schema')}")
    return record


def file_record(path: Path, base: Path = ROOT) -> dict[str, Any]:
    return {
        "path": str(path.resolve().relative_to(base.resolve())),
        "bytes": path.stat().st_size,
        "sha256": sha256_file(path),
    }
