#!/usr/bin/env python3
"""Rerun deterministic workers and compare every nonvolatile output byte hash."""

from __future__ import annotations

from pathlib import Path

from config import ROOT
from io_utils import canonical_sha256, sha256_file, write_json
from pipeline import run_pipeline


EXCLUDED = {
    "hash_manifest.json",
    "reproducibility.json",
}


def snapshot() -> dict[str, str]:
    output = {}
    for path in sorted((ROOT / "outputs").rglob("*")):
        if path.is_file() and path.name not in EXCLUDED:
            output[path.relative_to(ROOT / "outputs").as_posix()] = sha256_file(path)
    return output


def main() -> int:
    before = snapshot()
    summary = run_pipeline(
        reuse_surface=True,
        reuse_dft=True,
        skip_dft=False,
        reuse_reactor_design=True,
    )
    after = snapshot()
    paths = sorted(set(before) | set(after))
    mismatches = [
        {
            "path": path,
            "before_sha256": before.get(path),
            "after_sha256": after.get(path),
        }
        for path in paths
        if before.get(path) != after.get(path)
    ]
    result = {
        "schema": "catalysis_v2.reproducibility.v1",
        "command": (
            "python -B pipeline.py --reuse-surface --reuse-dft "
            "--reuse-reactor-design"
        ),
        "file_count_before": len(before),
        "file_count_after": len(after),
        "aggregate_before_sha256": canonical_sha256(before),
        "aggregate_after_sha256": canonical_sha256(after),
        "mismatches": mismatches,
        "passed": not mismatches,
        "run_summary_sha256": summary["canonical_result_sha256"],
        "scope": (
            "Recomputes audit, Cantera, BEP, six microkinetic roots, baseline "
            "reactors, uncertainty, selection, and decision; reuses hashed UMA, "
            "96-point design, and terminal PySCF attempt records."
        ),
    }
    write_json(ROOT / "outputs" / "reproducibility.json", result)
    print(f"matched {len(after)} output files" if result["passed"] else mismatches)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
