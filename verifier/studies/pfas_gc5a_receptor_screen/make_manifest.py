#!/usr/bin/env python3
"""Create a content-addressed inventory of durable files in this branch."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from io_utils import envelope, sha256_file, write_json  # noqa: E402


def durable_files(output: Path) -> list[Path]:
    excluded = {
        output.resolve(),
    }
    paths = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.resolve() in excluded:
            continue
        relative = path.relative_to(ROOT)
        if relative.parts[0] == "tmp" or "__pycache__" in relative.parts:
            continue
        if path.name in {".DS_Store"}:
            continue
        paths.append(path)
    return sorted(paths, key=lambda path: str(path.relative_to(ROOT)))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "outputs" / "MANIFEST.json")
    args = parser.parse_args(argv)
    files = [
        {
            "path": str(path.relative_to(ROOT)),
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        }
        for path in durable_files(args.output)
    ]
    manifest = envelope(
        "pfas_realistic.manifest.v1",
        {
            "root_policy": (
                "all durable files below this branch; tmp, __pycache__, .DS_Store, "
                "and the manifest itself excluded"
            ),
            "file_count": len(files),
            "total_bytes": sum(item["bytes"] for item in files),
            "files": files,
        },
    )
    write_json(args.output, manifest)
    print(json.dumps(manifest, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
