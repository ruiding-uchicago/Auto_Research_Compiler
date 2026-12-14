#!/usr/bin/env python3
"""Run and canonicalize UMA CO/O descriptor calculations on fcc(111)."""

from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path
from typing import Any

from config import ADSORBATES, CANDIDATES, LANE, ROOT, SURFACE_BASE
from io_utils import canonical_sha256, canonicalize, read_json, write_json


os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
os.environ.setdefault("TMPDIR", str(ROOT / "tmp"))
sys.path.insert(0, str(LANE / "src"))
from lane import run_one  # noqa: E402


SITE_NAMES = ("ontop", "bridge", "fcc", "hcp")


def _secondary_items(record: dict[str, Any]) -> list[dict[str, Any]]:
    items = list(record.get("secondary_observables") or [])
    items.extend((record.get("diagnostics") or {}).get("secondary_observables") or [])
    return items


def secondary(record: dict[str, Any], name: str) -> float | None:
    for item in _secondary_items(record):
        if item.get("name") != name:
            continue
        value = item.get("value")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            number = float(value)
            return number if math.isfinite(number) else None
    return None


def summarize(record: dict[str, Any], candidate: dict, adsorbate: str) -> dict:
    observable = record.get("observable") or {}
    requested_value = observable.get("value")
    site_values = {
        site: secondary(record, f"adsorption_energy_at_{site}_site_eV")
        for site in SITE_NAMES
    }
    finite_sites = {key: value for key, value in site_values.items() if value is not None}
    if finite_sites:
        stable_site = min(finite_sites, key=finite_sites.get)
        descriptor = float(finite_sites[stable_site])
    elif isinstance(requested_value, (int, float)):
        stable_site = None
        descriptor = float(requested_value)
    else:
        stable_site = None
        descriptor = None
    uncertainty = observable.get("uncertainty") or {}
    finite_size_half_width = float(uncertainty.get("half_width") or 0.0)
    site_selection_allowance = (
        abs(float(requested_value) - descriptor)
        if descriptor is not None and isinstance(requested_value, (int, float))
        else 0.0
    )
    half_width = finite_size_half_width + site_selection_allowance
    return {
        "candidate": candidate,
        "adsorbate": adsorbate,
        "verdict": record.get("verdict"),
        "result_sha256": record.get("result_sha256"),
        "canonical_record_sha256": canonical_sha256(record),
        "requested_site_descriptor_eV": requested_value,
        "site_descriptors_eV": site_values,
        "selected_minimum_site": stable_site,
        "selected_descriptor_eV": descriptor,
        "scenario_interval_eV": {
            "low": descriptor - half_width if descriptor is not None else None,
            "high": descriptor + half_width if descriptor is not None else None,
            "half_width": half_width,
            "finite_size_half_width": finite_size_half_width,
            "site_selection_allowance": site_selection_allowance,
            "status": "bounded_sensitivity_interval_not_confidence_interval",
        },
        "experimental_anchor_eV": secondary(record, "experimental_adsorption_energy_eV"),
        "lattice_constant_angstrom": secondary(record, "relaxed_lattice_constant_angstrom"),
        "coverage_monolayer": secondary(record, "coverage_monolayer"),
        "warnings": [
            item.get("detail")
            for item in record.get("gates", [])
            if item.get("status") == "warning"
        ],
    }


def run_surface(
    candidate: dict,
    adsorbate: str,
    records_dir: Path,
    *,
    reuse: bool,
    oxygen_reference_code: int = 0,
) -> tuple[dict, dict]:
    suffix = "negative_o2_reference" if oxygen_reference_code else adsorbate
    path = records_dir / f"{candidate['id']}_{suffix}.json"
    if reuse and path.exists():
        print(f"[UMA] reuse {candidate['id']} {suffix}", flush=True)
        record = read_json(path)
    else:
        print(f"[UMA] run {candidate['id']} {suffix}", flush=True)
        params = dict(SURFACE_BASE)
        params.update(ADSORBATES[adsorbate])
        params["metal_atomic_number"] = candidate["atomic_number"]
        params["oxygen_reference_code"] = oxygen_reference_code
        record = run_one("uma_surface", params, timeout=1200.0)
        record = canonicalize(record)
        write_json(path, record)
        print(
            f"[UMA] done {candidate['id']} {suffix}: {record.get('verdict')}",
            flush=True,
        )
    return record, summarize(record, candidate, adsorbate)


def run_screen(*, reuse: bool = False) -> dict:
    records_dir = ROOT / "outputs" / "surface_records"
    records_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for candidate in CANDIDATES:
        adsorbates = {}
        for adsorbate in ADSORBATES:
            record, summary = run_surface(
                candidate, adsorbate, records_dir, reuse=reuse
            )
            adsorbates[adsorbate] = summary
            if record.get("verdict") != "supported":
                adsorbates[adsorbate]["usable_for_screen"] = False
            else:
                adsorbates[adsorbate]["usable_for_screen"] = True
        rows.append({"candidate": candidate, "adsorbates": adsorbates})

    negative_candidate = next(row for row in CANDIDATES if row["symbol"] == "Pt")
    negative_record, negative_summary = run_surface(
        negative_candidate,
        "O",
        records_dir,
        reuse=reuse,
        oxygen_reference_code=1,
    )
    negative_control = {
        **negative_summary,
        "expected": "not_supported_or_explicit_failed_physical_gate",
        "observed_gate_failures": [
            gate
            for gate in negative_record.get("gates", [])
            if gate.get("status") == "failed"
        ],
        "control_passed": (
            negative_record.get("verdict") != "supported"
            or any(
                gate.get("status") == "failed"
                for gate in negative_record.get("gates", [])
            )
        ),
    }
    result = {
        "schema": "catalysis_v2.uma_surface_screen.v1",
        "engine": "physroute uma_surface / UMA-S-1p1 OC20 task head",
        "cpu_only": True,
        "candidate_count": len(rows),
        "descriptor_count": len(rows) * len(ADSORBATES),
        "candidates": rows,
        "negative_control": negative_control,
        "scope": (
            "Electronic adsorption-energy pre-screen only. Site, finite-size, "
            "functional, coverage, and missing free-energy limitations remain explicit."
        ),
    }
    write_json(ROOT / "outputs" / "surface_screen.json", result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reuse", action="store_true")
    args = parser.parse_args()
    result = run_screen(reuse=args.reuse)
    usable = all(
        adsorbate["usable_for_screen"]
        for row in result["candidates"]
        for adsorbate in row["adsorbates"].values()
    )
    return 0 if usable and result["negative_control"]["control_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
