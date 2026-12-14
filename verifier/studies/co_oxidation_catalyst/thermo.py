"""Safe subprocess wrapper around the isolated Cantera environment."""

from __future__ import annotations

import json
import os
import subprocess

from config import CANTERA_PYTHON, OPERATING_CONDITIONS, ROOT


def run_cantera_thermo() -> dict:
    conditions = OPERATING_CONDITIONS
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["TMPDIR"] = str(ROOT / "tmp")
    command = [
        str(CANTERA_PYTHON),
        "-B",
        str(ROOT / "thermo_worker.py"),
        "--temperature-K",
        str(conditions["temperature_K"]),
        "--pressure-Pa",
        str(conditions["pressure_Pa"]),
        "--composition-json",
        json.dumps(conditions["mole_fractions"], sort_keys=True),
    ]
    completed = subprocess.run(
        command,
        cwd=ROOT,
        env=environment,
        check=True,
        capture_output=True,
        text=True,
        timeout=120.0,
    )
    return json.loads(completed.stdout)

