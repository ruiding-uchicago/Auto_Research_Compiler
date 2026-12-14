#!/usr/bin/env python3
"""Validate the application-study registry and run study-owned acceptance checks."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


STUDIES = Path(__file__).resolve().parent
LANE = STUDIES.parent
INDEX = STUDIES / "index.json"
SCHEMA = "physroute.application_studies.v1"
DECISION_STATUSES = {
    "design_selected",
    "scientific_abstention",
    "scientific_abstention_with_conditional_design",
}


class StudyIndexError(ValueError):
    """The study registry is malformed or points outside its owned directory."""


def _inside_study(study_root: Path, relative: str) -> Path:
    path = (study_root / relative).resolve()
    if path != study_root and study_root not in path.parents:
        raise StudyIndexError(f"path escapes study root: {relative!r}")
    return path


def load_index(path: Path = INDEX, *, require_outputs: bool = False) -> dict[str, Any]:
    document = json.loads(path.read_text(encoding="utf-8"))
    if document.get("schema") != SCHEMA:
        raise StudyIndexError(f"expected schema {SCHEMA!r}")
    studies = document.get("studies")
    if not isinstance(studies, list) or not studies:
        raise StudyIndexError("studies must be a non-empty list")
    seen: set[str] = set()
    for study in studies:
        study_id = study.get("id")
        if not isinstance(study_id, str) or not study_id or study_id in seen:
            raise StudyIndexError(f"invalid or duplicate study id: {study_id!r}")
        seen.add(study_id)
        study_root = (STUDIES / study_id).resolve()
        if not study_root.is_dir() or study_root.parent != STUDIES.resolve():
            raise StudyIndexError(f"study directory is missing or invalid: {study_id}")
        if study.get("decision_status") not in DECISION_STATUSES:
            raise StudyIndexError(f"invalid decision status for {study_id}")
        if not isinstance(study.get("scientific_solvers"), list) or not study["scientific_solvers"]:
            raise StudyIndexError(f"study {study_id} has no scientific solvers")
        output = _inside_study(study_root, study.get("primary_output", ""))
        if require_outputs and not output.is_file():
            raise StudyIndexError(f"primary output is missing for {study_id}: {output}")
        commands = study.get("verification")
        if not isinstance(commands, list) or not commands:
            raise StudyIndexError(f"study {study_id} has no verification commands")
        for command in commands:
            if command.get("runtime") not in {"bash", "lane_python", "uma_python"}:
                raise StudyIndexError(f"study {study_id} has an invalid runtime")
            if not isinstance(command.get("args"), list) or not all(
                isinstance(item, str) for item in command["args"]
            ):
                raise StudyIndexError(f"study {study_id} has invalid command arguments")
            timeout = command.get("timeout_seconds")
            if isinstance(timeout, bool) or not isinstance(timeout, int) or timeout <= 0:
                raise StudyIndexError(f"study {study_id} has an invalid timeout")
    return document


def runtime(name: str) -> str:
    if name == "bash":
        executable = shutil.which("bash")
    elif name == "lane_python":
        executable = os.environ.get(
            "PHYSROUTE_LANE_PYTHON", str(LANE / ".venv-lane" / "bin" / "python")
        )
    elif name == "uma_python":
        executable = os.environ.get(
            "PHYSROUTE_UMA_PYTHON",
            str(Path(os.environ.get("PHYSROUTE_WORKSPACES_ROOT", str(LANE.parent)))
                / "uma" / "bin" / "python"),
        )
    else:
        raise StudyIndexError(f"unknown runtime {name!r}")
    if not executable or not Path(executable).is_file():
        raise StudyIndexError(f"runtime is unavailable: {name} -> {executable}")
    return executable


def select(document: dict[str, Any], requested: list[str]) -> list[dict[str, Any]]:
    by_id = {study["id"]: study for study in document["studies"]}
    unknown = sorted(set(requested) - set(by_id))
    if unknown:
        raise StudyIndexError(f"unknown studies: {unknown}")
    return [by_id[study_id] for study_id in requested] if requested else document["studies"]


def execute(study: dict[str, Any]) -> bool:
    study_root = STUDIES / study["id"]
    for spec in study["verification"]:
        command = [runtime(spec["runtime"]), *spec["args"]]
        print(f"[{study['id']}] {' '.join(command)}", flush=True)
        environment = os.environ.copy()
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        try:
            completed = subprocess.run(
                command,
                cwd=study_root,
                env=environment,
                check=False,
                timeout=spec["timeout_seconds"],
            )
        except subprocess.TimeoutExpired:
            print(
                f"[{study['id']}] timed out after {spec['timeout_seconds']} s",
                file=sys.stderr,
            )
            return False
        if completed.returncode != 0:
            print(
                f"[{study['id']}] failed with exit {completed.returncode}",
                file=sys.stderr,
            )
            return False
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", action="append", default=[])
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--check-index", action="store_true")
    args = parser.parse_args(argv)
    try:
        document = load_index()
        selected = select(document, args.study)
        if not (args.check_index or args.list):
            # A primary output is required only for the studies being verified.
            for study in selected:
                output = _inside_study((STUDIES / study["id"]).resolve(),
                                       study.get("primary_output", ""))
                if not output.is_file():
                    raise StudyIndexError(
                        f"primary output is missing for {study['id']}: "
                        f"{output.relative_to(STUDIES)}")
    except StudyIndexError as exc:
        parser.error(str(exc))
    if args.list:
        for study in selected:
            print(f"{study['id']}: {study['decision_status']} - {study['title']}")
        return 0
    if args.check_index:
        print(f"validated {len(document['studies'])} application studies")
        return 0
    results = {study["id"]: execute(study) for study in selected}
    print(json.dumps({"schema": SCHEMA, "verification": results}, sort_keys=True))
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
