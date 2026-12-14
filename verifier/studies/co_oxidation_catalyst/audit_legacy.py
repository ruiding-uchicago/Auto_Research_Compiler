#!/usr/bin/env python3
"""Read-only audit of the vendored legacy catalysis prototype snapshot."""

from __future__ import annotations

from pathlib import Path

from config import ROOT
from io_utils import sha256_bytes, write_json


LEGACY = ROOT / "provenance" / "legacy_prototype"
TARGETS = ["bridge.py", "run_catalysis.py", "INTEGRATION.md", "ACCEPTANCE.md"]
REQUIRED_FINDINGS = {
    "synthetic_reaction": ["A<=>B", "A <=> B"],
    "uncalibrated_bridge": ["uncalibrated", "not_calibrated"],
    "synthetic_transport": ["synthetic one-dimensional", "synthetic network"],
}


def audit() -> dict:
    files = {}
    corpus = ""
    for name in TARGETS:
        path = LEGACY / name
        text = path.read_text(encoding="utf-8")
        corpus += "\n" + text
        files[name] = {
            "sha256": sha256_bytes(text.encode("utf-8")),
            "bytes": len(text.encode("utf-8")),
        }
    findings = {}
    for finding, needles in REQUIRED_FINDINGS.items():
        matches = [needle for needle in needles if needle.lower() in corpus.lower()]
        findings[finding] = {"present": bool(matches), "matched_phrases": matches}
    complete = all(item["present"] for item in findings.values())
    return {
        "schema": "catalysis_v2.legacy_audit.v1",
        "legacy_directory": str(LEGACY.relative_to(ROOT)),
        "read_only": True,
        "files": files,
        "findings": findings,
        "conclusion": (
            "not_scientifically_recommendatory: the legacy ranking joins a UMA "
            "electronic adsorption descriptor to an uncalibrated linear mapping, a "
            "synthetic reversible A<=>B worker, and a synthetic transport overlay."
        ),
        "audit_passed": complete,
    }


def main() -> int:
    result = audit()
    write_json(ROOT / "outputs" / "legacy_audit.json", result)
    return 0 if result["audit_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
