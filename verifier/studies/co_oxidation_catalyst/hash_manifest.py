#!/usr/bin/env python3
"""Build a SHA-256 manifest without a self-referential manifest entry."""

from __future__ import annotations

import argparse
from pathlib import Path

from config import ROOT
from io_utils import sha256_file, write_json


EXCLUDED_PARTS = {"__pycache__", ".pytest_cache", "tmp"}
EXCLUDED_FILES = {"outputs/hash_manifest.json"}


def build_manifest() -> dict:
    files = {}
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(ROOT).as_posix()
        if relative in EXCLUDED_FILES or any(part in EXCLUDED_PARTS for part in path.parts):
            continue
        files[relative] = {
            "sha256": sha256_file(path),
            "bytes": path.stat().st_size,
        }
    return {
        "schema": "catalysis_v2.sha256_manifest.v1",
        "root_policy": "all listed paths are relative to catalysis_v2",
        "self_hash_policy": "outputs/hash_manifest.json is intentionally excluded",
        "file_count": len(files),
        "files": files,
    }


def verify_manifest(manifest: dict) -> list[str]:
    failures = []
    actual = build_manifest()["files"]
    expected_paths = set(manifest["files"])
    actual_paths = set(actual)
    failures.extend(
        f"unexpected:{relative}" for relative in sorted(actual_paths - expected_paths)
    )
    for relative, metadata in manifest["files"].items():
        path = ROOT / relative
        if not path.is_file():
            failures.append(f"missing:{relative}")
        elif sha256_file(path) != metadata["sha256"]:
            failures.append(f"hash:{relative}")
        elif path.stat().st_size != metadata["bytes"]:
            failures.append(f"size:{relative}")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    output = ROOT / "outputs" / "hash_manifest.json"
    if args.verify:
        import json

        manifest = json.loads(output.read_text(encoding="utf-8"))
        failures = verify_manifest(manifest)
        if failures:
            print("\n".join(failures))
            return 1
        print(f"verified {manifest['file_count']} files")
        return 0
    manifest = build_manifest()
    write_json(output, manifest)
    print(f"hashed {manifest['file_count']} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
