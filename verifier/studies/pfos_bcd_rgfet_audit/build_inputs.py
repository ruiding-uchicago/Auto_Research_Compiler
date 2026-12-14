#!/usr/bin/env python3
"""Build the source inventory and nine content-addressed molecular poses."""

from __future__ import annotations

import json
from pathlib import Path

from io_utils import (
    ROOT,
    envelope,
    file_record,
    git_blob_sha1,
    md5_file,
    sha256_file,
    write_json,
)
from molecular_model import build_complex, source_structure_audit
from source_data import verify_figshare_archive


RAW = ROOT / "sources" / "raw"


# --- the candidate set, lifted to module level 2026-08-18 for config.json --------------
# Nine content-addressed host/guest poses: three analytes x three declared beta-CD poses.
# Declared before any quantum result is inspected.
# --- config hook: module-level inputs read from config.json ---
# Every module-level input below reads its value from `config.json` beside this file and
# falls back to the literal that was already here. Delete config.json and nothing changes.
import json as _json
import os as _os

# A multi-script study may keep some of its inputs in a subdirectory (studies/<id>/workers/).
# There is still ONE config.json, in the study root, so look in this file's own directory
# first and then one level up -- and no further, so a file can never reach another study's.
_STUDIO_CONFIG_DIR = _os.path.dirname(_os.path.abspath(__file__))
_STUDIO_CONFIG_PATH = _os.path.join(_STUDIO_CONFIG_DIR, "config.json")
if not _os.path.isfile(_STUDIO_CONFIG_PATH):
    _STUDIO_CONFIG_PATH = _os.path.join(
        _os.path.dirname(_STUDIO_CONFIG_DIR), "config.json")
try:
    with open(_STUDIO_CONFIG_PATH, encoding="utf-8") as _fh:
        _STUDIO_DOC = _json.load(_fh)
    _STUDIO_CONFIG = _STUDIO_DOC.get("values", {}) if isinstance(_STUDIO_DOC, dict) else {}
except Exception:
    _STUDIO_CONFIG = {}


def _coerce(value, default):
    """Restore the container types JSON cannot carry, using the in-source default as shape."""
    if isinstance(default, tuple):
        if isinstance(value, (list, tuple)):
            if len(value) == len(default):
                return tuple(_coerce(v, d) for v, d in zip(value, default))
            proto = default[0] if default else None
            return tuple(_coerce(v, proto) for v in value)
        return value
    if isinstance(default, set):
        return set(value) if isinstance(value, (list, tuple, set)) else value
    if isinstance(default, list) and isinstance(value, (list, tuple)):
        if len(value) == len(default):
            return [_coerce(v, d) for v, d in zip(value, default)]
        proto = default[0] if default else None
        return [_coerce(v, proto) for v in value]
    if isinstance(default, dict) and isinstance(value, dict):
        keymap = {str(k): k for k in default}
        out = {}
        for k, v in value.items():
            rk = keymap.get(k, k)
            out[rk] = _coerce(v, default.get(rk))
        return out
    return value


def _cfg(name, default):
    if name in _STUDIO_CONFIG:
        return _coerce(_STUDIO_CONFIG[name], default)
    return default


ANALYTES = _cfg("ANALYTES", ("PFOS", "SDS", "TCAA"))
POSES = _cfg("POSES", ("wide_thread_head_out", "narrow_thread_head_out", "external_wide_rim"))  # the three declared beta-CD poses, fixed before any quantum result is seen


def source_inventory() -> dict:
    figshare = json.loads((RAW / "figshare_article_29906609.json").read_text())
    repository = json.loads((RAW / "github_repository.json").read_text())
    commit = json.loads((RAW / "github_commit_main.json").read_text())
    tree = json.loads((RAW / "github_tree_main.json").read_text())
    tree_blobs = {item["path"]: item for item in tree["tree"] if item["type"] == "blob"}
    github_root = RAW / "github"
    github_files = []
    for path in sorted(candidate for candidate in github_root.rglob("*") if candidate.is_file()):
        relative = str(path.relative_to(github_root))
        expected = tree_blobs[relative]["sha"]
        actual = git_blob_sha1(path)
        if actual != expected:
            raise ValueError(f"Git blob mismatch for {relative}: {actual} != {expected}")
        github_files.append({**file_record(path), "git_path": relative, "git_blob_sha1": actual})
    archive = RAW / "figshare_source_data_29906609_v1.zip"
    expected_md5 = figshare["files"][0]["computed_md5"]
    if md5_file(archive) != expected_md5:
        raise ValueError("Figshare archive MD5 does not match API metadata")
    return {
        "article": {
            "doi": "10.1038/s44221-025-00505-9",
            "url": "https://www.nature.com/articles/s44221-025-00505-9",
            "publisher_source_data_urls": [
                "https://media.springernature.com/original/springer-static/esm/art%3A10.1038%2Fs44221-025-00505-9/MediaObjects/44221_2025_505_MOESM2_ESM.xlsx",
                "https://media.springernature.com/original/springer-static/esm/art%3A10.1038%2Fs44221-025-00505-9/MediaObjects/44221_2025_505_MOESM3_ESM.xlsx",
                "https://media.springernature.com/original/springer-static/esm/art%3A10.1038%2Fs44221-025-00505-9/MediaObjects/44221_2025_505_MOESM4_ESM.xlsx",
            ],
        },
        "figshare": {
            "doi": figshare["doi"],
            "version": figshare["version"],
            "license": figshare["license"],
            "published_date": figshare["published_date"],
            "download_url": figshare["files"][0]["download_url"],
            "archive": file_record(archive),
            "archive_md5": md5_file(archive),
            "publisher_member_identity": verify_figshare_archive(),
        },
        "authors_github": {
            "repository": repository["full_name"],
            "url": repository["html_url"],
            "license": repository["license"]["spdx_id"],
            "commit": commit["sha"],
            "commit_url": commit["html_url"],
            "commit_date": commit["commit"]["committer"]["date"],
            "tree_truncated": tree["truncated"],
            "snapshot_files": github_files,
        },
        "metadata_files": [
            file_record(path)
            for path in sorted(RAW.glob("*.json"))
        ],
        "literature_claims": file_record(ROOT / "sources" / "literature_claims.json"),
        "lawful_minimal_snapshot": (
            "Three public source-data XLSX files, their 176 kB CC BY 4.0 Figshare archive, "
            "public API metadata, and selected MIT-licensed author-code/structure files. "
            "No publisher PDF is bundled."
        ),
    }


def input_inventory() -> dict:
    analytes = ANALYTES
    poses = POSES
    candidates = [build_complex(analyte, pose) for analyte in analytes for pose in poses]
    if len({candidate["geometry_sha256"] for candidate in candidates}) != 9:
        raise ValueError("molecular inventory geometry hashes are not unique")
    return {
        "receptor": "unmodified beta-cyclodextrin from the authors' simulation repository",
        "analytes": list(analytes),
        "poses": list(poses),
        "candidate_count": len(candidates),
        "source_structure_audit": source_structure_audit(),
        "candidates": candidates,
        "decision_role": (
            "Geometry/protonation/mechanism consistency only. No local electronic energy "
            "is a binding free energy or an input to the voltage adapter."
        ),
    }


def main() -> int:
    source_record = envelope("pfos_bcd.source_inventory.v1", source_inventory())
    input_record = envelope("pfos_bcd.input_inventory.v1", input_inventory())
    write_json(ROOT / "outputs" / "SOURCE_INVENTORY.json", source_record)
    write_json(ROOT / "outputs" / "INPUT_INVENTORY.json", input_record)
    print(
        json.dumps(
            {
                "source_inventory_payload_sha256": source_record["payload_sha256"],
                "input_inventory_payload_sha256": input_record["payload_sha256"],
                "candidate_count": input_record["payload"]["candidate_count"],
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
