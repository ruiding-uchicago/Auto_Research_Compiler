#!/usr/bin/env python3
"""Build and verify a bidirectional manifest for this study directory."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "outputs" / "MANIFEST.json"
sys_path = ROOT.parents[1] / "src"
import sys
sys.path.insert(0, str(sys_path))
from contract import digest, stable_bytes  # noqa: E402


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _role(path: Path) -> str:
    relative = path.relative_to(ROOT).as_posix()
    if relative.startswith("outputs/records/"):
        return "solver_run_record"
    if relative.startswith("outputs/handoffs/"):
        return "numeric_handoff"
    if relative.startswith("outputs/controls/"):
        return "negative_control_record"
    if relative == "outputs/decision.json":
        return "primary_decision"
    if relative.endswith(".py"):
        return "code_or_test"
    return "documentation_or_protocol"


def _payload() -> dict:
    files = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or path == MANIFEST or "__pycache__" in path.parts:
            continue
        files.append({
            "path": path.relative_to(ROOT).as_posix(),
            "bytes": path.stat().st_size,
            "sha256": _sha256(path),
            "role": _role(path),
        })
    return {
        "schema": "physroute.battery_cell_eis_codesign.manifest.v1",
        "root": ".",
        "file_count": len(files),
        "files": files,
        "excluded": ["outputs/MANIFEST.json", "__pycache__", ".DS_Store"],
        "required": [
            "outputs/decision.json",
            "outputs/records",
            "outputs/handoffs",
            "outputs/controls",
            "README.md",
            "ACCEPTANCE.md",
            "SOURCES.md",
        ],
    }


def write_manifest() -> dict:
    payload = _payload()
    record = dict(payload)
    record["payload_sha256"] = digest(payload)
    MANIFEST.write_bytes(stable_bytes(record))
    return record


def verify_manifest() -> None:
    record = json.loads(MANIFEST.read_text(encoding="utf-8"))
    expected = {k: v for k, v in record.items() if k != "payload_sha256"}
    if digest(expected) != record.get("payload_sha256"):
        raise AssertionError("manifest payload hash mismatch")
    listed = {item["path"]: item for item in record["files"]}
    actual = {}
    for path in ROOT.rglob("*"):
        if path.is_file() and path != MANIFEST and "__pycache__" not in path.parts:
            actual[path.relative_to(ROOT).as_posix()] = path
    if set(listed) != set(actual):
        raise AssertionError(f"manifest coverage mismatch: {set(actual) ^ set(listed)}")
    for relative, path in actual.items():
        item = listed[relative]
        if item["bytes"] != path.stat().st_size or item["sha256"] != _sha256(path):
            raise AssertionError(f"manifest hash mismatch: {relative}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.verify:
        verify_manifest()
        print("manifest verified")
    else:
        print(json.dumps(write_manifest(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
