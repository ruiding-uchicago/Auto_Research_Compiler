#!/usr/bin/env python3
"""Create the final bidirectional, content-addressed workspace manifest."""

from __future__ import annotations

import json
from pathlib import Path

from io_utils import ROOT, envelope, file_record, write_json


MANIFEST = ROOT / "MANIFEST.json"


def _role(relative: str) -> str:
    if relative.startswith("sources/raw/"):
        return "source_snapshot"
    if relative.startswith("sources/"):
        return "source_documentation"
    if relative.startswith("outputs/"):
        return "content_addressed_output"
    if relative.startswith("runs/"):
        return "solver_run_evidence"
    if relative.startswith("runtime/"):
        return "workspace_confined_runtime_file"
    if relative.startswith("tests/"):
        return "test"
    if relative.endswith(".md"):
        return "documentation"
    return "code_or_protocol"


def discover() -> list[Path]:
    return sorted(
        path
        for path in ROOT.rglob("*")
        if path.is_file()
        and path != MANIFEST
        and "__pycache__" not in path.parts
        and not path.name.startswith(".DS_Store")
    )


def main() -> int:
    files = []
    for path in discover():
        record = file_record(path)
        record["role"] = _role(record["path"])
        files.append(record)
    required = [
        "outputs/SOURCE_INVENTORY.json",
        "outputs/INPUT_INVENTORY.json",
        "outputs/PROTOCOL.json",
        "outputs/EMPIRICAL_DATA.json",
        "outputs/UMA_STAGE.json",
        "outputs/XTB_STAGE.json",
        "outputs/PYSCF_FEASIBILITY.json",
        "outputs/ADAPTER.json",
        "outputs/DEVICE_STAGE.json",
        "outputs/FINAL_DECISION.json",
        "outputs/RERUN_EVIDENCE.json",
        "outputs/PORTFOLIO_EVIDENCE.json",
        "RESULTS.md",
        "INTEGRATION_NOTES.md",
    ]
    present = {item["path"] for item in files}
    missing = [path for path in required if path not in present]
    if missing:
        raise FileNotFoundError(f"cannot finalize manifest; required files missing: {missing}")
    record = envelope(
        "pfos_bcd.workspace_manifest.v1",
        {
            "root": ".",
            "self_excluded": "MANIFEST.json (a file cannot contain its own cryptographic hash)",
            "excluded_ephemeral": ["__pycache__", ".DS_Store"],
            "coverage_rule": "every regular file under root except explicit exclusions appears exactly once, and every listed path must exist with matching bytes/hash",
            "file_count": len(files),
            "files": files,
            "required_contract_paths": required,
        },
    )
    write_json(MANIFEST, record)
    print(json.dumps(record, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
