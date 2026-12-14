#!/usr/bin/env python3
"""Run traceable pure and binary CO2/CH4 GCMC calculations with RASPA3."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from core import assert_within, read_json, sha256_file, write_json


HERE = Path(__file__).resolve().parent
_WORKSPACES = Path(os.environ.get("PHYSROUTE_WORKSPACES_ROOT", str(HERE.parents[2])))
RASPA_BINARY = Path(os.environ.get(
    "PHYSROUTE_RASPA3_BINARY", str(_WORKSPACES / "raspa3" / "bin" / "raspa3")
))
RASPA_RUNTIME = Path(os.environ.get(
    "PHYSROUTE_RASPA3_LIB", str(_WORKSPACES / "raspa3" / "lib")
))

MATERIALS: dict[str, dict[str, Any]] = {
    "MFI": {
        "framework": "MFI_SI",
        "cif": "MFI_SI.cif",
        "fixture": HERE / "fixtures" / "MFI",
        "unit_cells": [2, 2, 2],
        "helium_void_fraction": 0.30,
        "shortest_cell_A": 13.383,
        "crystal_density_kg_per_m3": 1796.4,
        "conventional_cell_formula": "Si96O192",
    },
    "IRMOF-1": {
        "framework": "IRMOF-1",
        "cif": "IRMOF-1.cif",
        "fixture": HERE / "fixtures" / "IRMOF-1",
        "unit_cells": [1, 1, 1],
        "helium_void_fraction": 0.81,
        "shortest_cell_A": 25.832,
        "crystal_density_kg_per_m3": 592.8,
        "conventional_cell_formula": "Zn32O104C192H96",
    },
}


def simulation_config(material: str, temperature_K: float, pressure_Pa: float,
                      fractions: dict[str, float], seed: int, production_cycles: int,
                      initialisation_cycles: int) -> dict[str, Any]:
    meta = MATERIALS[material]
    if not fractions or any(value <= 0.0 for value in fractions.values()):
        raise ValueError("component fractions must be positive")
    total = sum(fractions.values())
    fractions = {name: value / total for name, value in fractions.items()}
    components = []
    for name, fraction in fractions.items():
        component = {
            "Name": name,
            "MoleculeDefinition": "ExampleDefinitions",
            "TranslationProbability": 0.5,
            "RotationProbability": 0.5,
            "ReinsertionProbability": 0.5,
            "SwapProbability": 1.0,
            "WidomProbability": 1.0,
            "CreateNumberOfMolecules": 0,
        }
        if len(fractions) > 1:
            component["MolFraction"] = fraction
        components.append(component)
    return {
        "SimulationType": "MonteCarlo",
        "RandomSeed": int(seed),
        "NumberOfCycles": int(production_cycles),
        "NumberOfInitializationCycles": int(initialisation_cycles),
        "PrintEvery": max(int(production_cycles), 1),
        "Systems": [{
            "Type": "Framework",
            "Name": meta["framework"],
            "NumberOfUnitCells": meta["unit_cells"],
            "HeliumVoidFraction": meta["helium_void_fraction"],
            "ExternalTemperature": float(temperature_K),
            "ExternalPressure": float(pressure_Pa),
            "ChargeMethod": "Ewald",
            "ComputeDensityGrid": False,
        }],
        "Components": components,
    }


def parse_loading_report(text: str) -> dict[str, dict[str, float]]:
    if "LoadingData" not in text:
        raise RuntimeError("RASPA report contains no LoadingData section")
    section = text.split("LoadingData", 1)[1]
    pattern = re.compile(
        r"Component\s+\d+\s+\(([^)]+)\)(.*?)(?=\nComponent\s+\d+\s+\(|\Z)",
        re.S,
    )
    parsed: dict[str, dict[str, float]] = {}
    units = {
        "molecules_per_unit_cell": r"\[molecules/uc\]",
        "mol_per_kg_framework": r"\[mol/kg-framework\]",
        "mg_per_g_framework": r"\[mg/g-framework\]",
    }
    for match in pattern.finditer(section):
        component = match.group(1).strip()
        body = match.group(2)
        values: dict[str, float] = {}
        for key, unit_pattern in units.items():
            found = re.search(
                r"Abs\. loading average\s+([-+0-9.eE]+)\s+\+/-\s+"
                r"([-+0-9.eE]+)\s*" + unit_pattern,
                body,
            )
            if found:
                values[key] = float(found.group(1))
                values[f"{key}_block_uncertainty"] = float(found.group(2))
        if "mol_per_kg_framework" not in values:
            raise RuntimeError(f"no absolute mol/kg loading found for RASPA component {component}")
        parsed[component] = values
    if not parsed:
        raise RuntimeError("no component loadings were parsed from the RASPA report")
    return parsed


def _copy_fixture(material: str, run_dir: Path) -> dict[str, str]:
    fixture = Path(MATERIALS[material]["fixture"])
    names = ["force_field.json", "CO2.json", "methane.json", MATERIALS[material]["cif"]]
    hashes: dict[str, str] = {}
    for name in names:
        source = fixture / name
        target = run_dir / name
        shutil.copyfile(source, target)
        hashes[name] = sha256_file(target)
    return hashes


def _reusable_result(result_path: Path, run_dir: Path, material: str,
                     temperature_K: float, pressure_Pa: float,
                     fractions: dict[str, float], seed: int,
                     production_cycles: int, initialisation_cycles: int,
                     config: dict[str, Any]) -> dict[str, Any] | None:
    """Return a saved result only when its full auditable request still matches."""
    try:
        saved = read_json(result_path)
        total = sum(fractions.values())
        normalized = {name: value / total for name, value in fractions.items()}
        fixture = Path(MATERIALS[material]["fixture"])
        names = ["force_field.json", "CO2.json", "methane.json", MATERIALS[material]["cif"]]
        source_hashes = {name: sha256_file(fixture / name) for name in names}
        copied_hashes = {name: sha256_file(run_dir / name) for name in names}
        report = assert_within(HERE / saved["raw_report"], HERE)
        checks = [
            saved.get("ok") is True,
            saved.get("material") == material,
            float(saved.get("temperature_K")) == float(temperature_K),
            float(saved.get("total_pressure_Pa")) == float(pressure_Pa),
            saved.get("gas_fraction") == normalized,
            int(saved.get("seed")) == int(seed),
            int(saved.get("production_cycles")) == int(production_cycles),
            int(saved.get("initialisation_cycles")) == int(initialisation_cycles),
            saved.get("engine_binary_sha256") == sha256_file(RASPA_BINARY),
            saved.get("fixture_sha256") == source_hashes == copied_hashes,
            read_json(run_dir / "simulation.json") == config,
            saved.get("simulation_json_sha256") == sha256_file(run_dir / "simulation.json"),
            saved.get("raw_report_sha256") == sha256_file(report),
        ]
        return saved if all(checks) else None
    except (KeyError, TypeError, ValueError, OSError, json.JSONDecodeError):
        return None


def run_raspa(material: str, temperature_K: float, pressure_Pa: float,
              fractions: dict[str, float], seed: int, production_cycles: int,
              initialisation_cycles: int, run_dir: Path, reuse: bool = False,
              timeout_s: int = 3600) -> dict[str, Any]:
    if material not in MATERIALS:
        raise ValueError(f"unknown material {material!r}")
    if not RASPA_BINARY.is_file() or not os.access(RASPA_BINARY, os.X_OK):
        raise FileNotFoundError(f"pinned RASPA3 binary unavailable: {RASPA_BINARY}")
    run_dir = assert_within(run_dir, HERE)
    result_path = run_dir / "result.json"
    config = simulation_config(
        material, temperature_K, pressure_Pa, fractions, seed,
        production_cycles, initialisation_cycles,
    )
    if reuse and result_path.is_file():
        saved = _reusable_result(
            result_path, run_dir, material, temperature_K, pressure_Pa, fractions,
            seed, production_cycles, initialisation_cycles, config,
        )
        if saved is not None:
            return saved
    run_dir.mkdir(parents=True, exist_ok=True)
    fixture_hashes = _copy_fixture(material, run_dir)
    write_json(run_dir / "simulation.json", config)
    cache = HERE / "outputs" / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update({
        "DYLD_LIBRARY_PATH": str(RASPA_RUNTIME),
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "MPLCONFIGDIR": str(cache / "matplotlib"),
        "TMPDIR": str(cache / "tmp"),
        "XDG_CACHE_HOME": str(cache / "xdg"),
    })
    for path in (cache / "matplotlib", cache / "tmp", cache / "xdg"):
        path.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    proc = subprocess.run(
        [str(RASPA_BINARY)], cwd=run_dir, env=env, capture_output=True,
        text=True, timeout=timeout_s,
    )
    elapsed = time.monotonic() - started
    (run_dir / "raspa.stdout.log").write_text(proc.stdout, encoding="utf-8")
    (run_dir / "raspa.stderr.log").write_text(proc.stderr, encoding="utf-8")
    reports = sorted((run_dir / "output").glob("*.s0.txt"))
    if proc.returncode != 0 or not reports:
        raise RuntimeError(
            f"RASPA failed in {run_dir.name} (rc={proc.returncode}); "
            f"stderr tail: {proc.stderr[-800:]}"
        )
    report = reports[0]
    parsed = parse_loading_report(report.read_text(encoding="utf-8", errors="replace"))
    expected = set(fractions)
    if set(parsed) != expected:
        raise RuntimeError(f"RASPA components {set(parsed)} do not match requested {expected}")
    result = {
        "ok": True,
        "engine": "RASPA3",
        "engine_version": "v3.0.30 local pinned build",
        "engine_binary": str(RASPA_BINARY),
        "engine_binary_sha256": sha256_file(RASPA_BINARY),
        "material": material,
        "temperature_K": temperature_K,
        "total_pressure_Pa": pressure_Pa,
        "gas_fraction": {name: value / sum(fractions.values())
                         for name, value in fractions.items()},
        "seed": seed,
        "production_cycles": production_cycles,
        "initialisation_cycles": initialisation_cycles,
        "unit_cells": MATERIALS[material]["unit_cells"],
        "minimum_image": {
            "shortest_box_width_A": MATERIALS[material]["shortest_cell_A"]
                                      * min(MATERIALS[material]["unit_cells"]),
            "twice_vdw_cutoff_A": 24.0,
            "passed": MATERIALS[material]["shortest_cell_A"]
                      * min(MATERIALS[material]["unit_cells"]) >= 24.0,
        },
        "loading": parsed,
        "fixture_sha256": fixture_hashes,
        "simulation_json_sha256": sha256_file(run_dir / "simulation.json"),
        "raw_report": str(report.relative_to(HERE)),
        "raw_report_sha256": sha256_file(report),
        "elapsed_wall_s": elapsed,
    }
    if not result["minimum_image"]["passed"]:
        raise RuntimeError("simulation box violates the 2*cutoff minimum-image gate")
    write_json(result_path, result)
    return result
