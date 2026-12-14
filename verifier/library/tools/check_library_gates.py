#!/usr/bin/env python3
"""Point the shipped library at the lane's own gates and report what breaks.

    $PHYSROUTE_UMA_PYTHON library/tools/check_library_gates.py --sample 60

Two intake paths, two gates, and they are not the same gate:

  * the CIF path -- `tools/raspa_framework_entry.py`, which is what a RASPA framework goes
    through. Cheap, and the whole reason the framework half of the library is thousands of
    entries rather than hundreds.
  * the ARTIFACT path -- `src/artifacts.py::validate_artifact` on a `crystal_structure`,
    which is what `uma_solid_migration` consumes. Its nearest-contact check is O(N^2) over
    27 periodic images, so it is seconds per structure at MOF sizes and that is a hard cap
    on how much can go through it.

Running the same structures through both is the point: it produces the per-structure cost
of each path, and the failure taxonomy of each, on real data rather than on fixtures.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import importlib.util
import json
import math
import sys
import time
from pathlib import Path

LANE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(LANE / "src"))
sys.path.insert(0, str(LANE / "tools"))

import artifacts as artifact_module            # noqa: E402
import raspa_framework_entry as generator      # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "_library_builder", str(LANE / "library/tools/build_core_mof_fixtures.py"))
builder = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(builder)


def sample(items: list, count: int) -> list:
    """Deterministic spread across the list rather than the first N."""
    if count >= len(items):
        return list(items)
    ordered = sorted(items, key=lambda v: hashlib.sha256(str(v).encode()).hexdigest())
    return ordered[:count]


def _atom_counts(files: list[Path]) -> list[int]:
    """Atom count per fixture CIF, read off the file rather than by expanding it -- these
    are already P1, one line per site."""
    counts = []
    for path in files:
        rows = 0
        reading = False
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("_atom_site_charge"):
                reading = True
                continue
            if reading and line.strip():
                rows += 1
        counts.append(rows)
    return counts


def lattice_from_cellpar(cellpar):
    """The standard lower-triangular lattice matrix from a, b, c, alpha, beta, gamma."""
    a, b, c, alpha, beta, gamma = cellpar
    ca, cb, cg = (math.cos(math.radians(v)) for v in (alpha, beta, gamma))
    sg = math.sin(math.radians(gamma))
    cx = cb
    cy = (ca - cb * cg) / sg
    cz = math.sqrt(max(1.0 - cx * cx - cy * cy, 0.0))
    return [[a, 0.0, 0.0], [b * cg, b * sg, 0.0], [c * cx, c * cy, c * cz]]


def as_crystal(cif: Path, migrating: str | None):
    """Read a shipped fixture CIF into `crystal_structure` content.

    Both fixture families are written as P1 by their builders, so this uses the same
    direct reader `library/tools/build_core_mof_fixtures.py` does rather than ase. That
    is not a shortcut for its own sake: ase costs 0.57 s at 252 atoms and minutes at a
    few thousand, which would dominate a measurement whose whole purpose is to time the
    VALIDATOR. The two agree to 1e-16 in fractional coordinates and 1e-14 in the cell.
    """
    symbols, fractional, cellpar, _ = builder.read_p1_cif(cif)
    content = {
        "lattice_vectors_A": lattice_from_cellpar(cellpar),
        "periodic": [True, True, True],
        "symbols": symbols,
        "positions_frac": fractional,
        "construction": {
            "source": "library gate check",
            "file": cif.name,
            "file_sha256": hashlib.sha256(cif.read_bytes()).hexdigest(),
        },
    }
    if migrating:
        content["migrating_species"] = migrating
    return content, len(content["symbols"])


def main() -> None:                                                     # noqa: C901
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--sample", type=int, default=60,
                        help="structures per family through the O(N^2) artifact path")
    parser.add_argument("--cif-sample", type=int, default=250,
                        help="structures per family through the cheap CIF path")
    parser.add_argument("--max-atoms", type=int, default=800,
                        help="atom-count ceiling for the O(N^2) artifact path; above it "
                             "the structure is reported as over budget rather than run")
    parser.add_argument("--out", default=str(LANE / "library/gate_report.json"))
    arguments = parser.parse_args()

    families = {}
    zeolite = LANE / "library/zeolites/fixture"
    mof = LANE / "library/core_mof/fixture"
    if zeolite.is_dir():
        families["iza_zeolite"] = sorted(zeolite.glob("IZA_*.cif"))
    if mof.is_dir():
        families["core_mof_2019"] = sorted(mof.glob("CoREMOF_*.cif"))

    report: dict = {"families": {}}
    for family, files in families.items():
        record: dict = {"population": len(files)}

        # ---------------------------------------------------------------- CIF path
        # The generator reads a CIF with ase, and ase is superlinear in atom count on
        # this data -- 0.57 s at 252 atoms, minutes at a few thousand. Same ceiling as the
        # artifact path, and for the same reason: measure what fits in the budget and
        # report what does not, rather than wait an hour for one structure.
        sized = dict(zip(files, _atom_counts(files)))
        chosen = [p for p in sample(files, arguments.cif_sample)]
        cif_over = [[p.name, sized[p]] for p in chosen if sized[p] > arguments.max_atoms]
        chosen = [p for p in chosen if sized[p] <= arguments.max_atoms]
        passed, failures, costs = 0, collections.Counter(), []
        for path in chosen:
            started = time.perf_counter()
            try:
                sites = generator.cif_sites(path)
                symbols, shortest, volume, natoms = generator.cell_metrics(path)
                for symbol in symbols:
                    generator.normalise_element(symbol)
                generator.force_field(sites)
                passed += 1
                costs.append((natoms, time.perf_counter() - started))
            except SystemExit as error:
                failures[str(error)[:120]] += 1
            except Exception as error:                                   # noqa: BLE001
                failures[f"{type(error).__name__}: {error}"[:120]] += 1
        record["cif_path"] = {
            "atom_budget": arguments.max_atoms,
            "over_atom_budget": len(cif_over),
            "over_atom_budget_examples": sorted(cif_over, key=lambda r: -r[1])[:6],
            "tested": len(chosen), "passed": passed,
            "pass_rate": round(passed / max(len(chosen), 1), 4),
            "failures": dict(failures),
            "seconds_per_structure_mean": round(
                sum(c for _, c in costs) / max(len(costs), 1), 4),
            "seconds_per_structure_max": round(max((c for _, c in costs), default=0.0), 4),
            "atoms_min_max": [min((n for n, _ in costs), default=0),
                              max((n for n, _ in costs), default=0)],
        }

        # ----------------------------------------------------------- artifact path
        # The artifact validator's nearest-contact check is O(N^2) x 27 images in pure
        # Python. Measured on this library it is ~10 us per pair, so a 4,320-atom zeolite
        # -- and this library ships several -- is over an hour in a single call. The cap
        # is not a convenience: it is the finding. Anything above it is reported as
        # over-budget rather than waited on.
        chosen = [path for path in sample(files, arguments.sample)]
        passed, failures, costs, over_budget = 0, collections.Counter(), [], []
        migrating = None if family == "iza_zeolite" else None
        for path in chosen:
            try:
                content, natoms = as_crystal(path, migrating)
            except Exception as error:                                   # noqa: BLE001
                failures[f"could not read: {type(error).__name__}"] += 1
                continue
            if natoms > arguments.max_atoms:
                over_budget.append([path.name, natoms])
                continue
            started = time.perf_counter()
            try:
                artifact_module.make_artifact(
                    artifact_module.CRYSTAL_KIND, content, role="structure")
                passed += 1
            except artifact_module.ArtifactError as error:
                failures[str(error)[:160]] += 1
            costs.append((natoms, time.perf_counter() - started))
        ladder = sorted(costs)
        attempted = len(chosen) - len(over_budget)
        # Fit seconds = k * N^2 on what was measured, and use it to say what the whole
        # family would cost if it all went through the artifact path.
        fit = (sum(c / (n * n) for n, c in costs) / len(costs)) if costs else 0.0
        record["artifact_path"] = {
            "selected": len(chosen),
            "over_atom_budget": len(over_budget),
            "over_atom_budget_examples": sorted(over_budget, key=lambda r: -r[1])[:6],
            "atom_budget": arguments.max_atoms,
            "tested": attempted, "passed": passed,
            "pass_rate": round(passed / max(attempted, 1), 4),
            "quadratic_fit_seconds_per_atom_squared": fit,
            "projected_seconds_for_whole_family": round(sum(
                fit * n * n for n in _atom_counts(files)), 1) if fit else None,
            "failures": dict(failures),
            "seconds_per_structure_mean": round(
                sum(c for _, c in costs) / max(len(costs), 1), 4),
            "seconds_per_structure_max": round(max((c for _, c in costs), default=0.0), 4),
            "cost_ladder_atoms_seconds": [[n, round(c, 3)] for n, c in
                                          ladder[::max(len(ladder) // 12, 1)]][:14],
            "total_seconds": round(sum(c for _, c in costs), 2),
        }
        report["families"][family] = record

    Path(arguments.out).write_text(json.dumps(report, indent=1, sort_keys=True) + "\n",
                                   encoding="utf-8")
    for family, record in report["families"].items():
        print(f"{family}  population {record['population']}")
        for path in ("cif_path", "artifact_path"):
            block = record[path]
            print(f"  {path:14s} {block['passed']}/{block['tested']} "
                  f"({block['pass_rate'] * 100:.1f} %)  "
                  f"{block['seconds_per_structure_mean']:.3f} s/structure mean, "
                  f"{block['seconds_per_structure_max']:.3f} s max"
                  + (f", {block['over_atom_budget']} over the "
                     f"{block['atom_budget']}-atom budget, whole family projected at "
                     f"{block['projected_seconds_for_whole_family']:.0f} s"
                     if block.get("over_atom_budget") is not None
                     and block.get("projected_seconds_for_whole_family") else ""))
            for reason, count in sorted(block["failures"].items(), key=lambda kv: -kv[1]):
                print(f"      {count:4d}  {reason}")
    print(f"wrote {arguments.out}")


if __name__ == "__main__":
    main()
