#!/usr/bin/env python3
"""Cheap pre-flight: the 7-point Birch-Murnaghan leg only, for all six declared pairs on
both potentials.

The band is the expensive part of a run; the equation of state is seven single-point
energies. Running just that leg first answers, for the price of a couple of minutes, the
one question the engine's own exclusions say is unestablished -- "does a SUPPLIED cell fit
at cell_mode=0?" -- for every member of the declared pair set at once, and gives the
lattice-constant confrontation for all twelve pair/potential combinations before any band
is committed to.

It reproduces `run_tier`'s equation-of-state leg and nothing else. It is a probe, NOT
evidence: it emits no contract record and nothing in outputs/decision.json rests on it
except the pre-flight statement in PREREGISTERED.json.

Run with the uma interpreter:
    $PHYSROUTE_UMA_PYTHON -B tools/probe_pair_eos.py
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

STUDY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDY / "tools"))
sys.path.insert(0, str(STUDY.parents[1] / "workers"))

from pairs import PAIRS, DECLARED_ORDER                              # noqa: E402

# Reuse the worker's own constants and factories so this probe cannot drift from it.
import uma_solid_migration_v2 as W                                   # noqa: E402

from ase import Atoms                                                # noqa: E402
from ase.build import bulk                                           # noqa: E402


def cell_for(pair_id: str, scale: float) -> Atoms:
    pair = PAIRS[pair_id]
    crystal = pair["crystal"]
    if crystal is not None:
        vectors = [[v * scale for v in row] for row in crystal["lattice_vectors_A"]]
        return Atoms(symbols=list(crystal["symbols"]),
                     scaled_positions=[list(q) for q in crystal["positions_frac"]],
                     cell=vectors, pbc=True)
    spec = W.MATERIALS[pair["material_code"]]
    if spec.get("prototype") is None:
        edge = spec["a_experiment"] * scale
        return Atoms(symbols=list(spec["symbols"]),
                     scaled_positions=[list(q) for q in spec["positions_frac"]],
                     cell=[edge, edge, edge], pbc=True)
    return bulk(spec["name"], spec["prototype"], a=spec["a_experiment"] * scale, cubic=True)


def a_experiment(pair_id: str):
    crystal = PAIRS[pair_id]["crystal"]
    if crystal is not None:
        return crystal.get("a_experiment")
    return W.MATERIALS[PAIRS[pair_id]["material_code"]].get("a_experiment")


def main() -> int:
    rows = []
    for pair_id in DECLARED_ORDER:
        for code in (0, 1):
            started = time.time()
            make_calc = W.calculator_factory(code)
            strains = np.linspace(1.0 - W.EOS_STRAIN, 1.0 + W.EOS_STRAIN, W.EOS_POINTS)
            volumes, energies = [], []
            for s in strains:
                at = cell_for(pair_id, float(s))
                at.calc = make_calc()
                volumes.append(float(at.get_volume()))
                energies.append(float(at.get_potential_energy()))
            row = {"pair": pair_id, "potential_code": code,
                   "potential": W.POTENTIALS[code]["name"],
                   "volumes": volumes, "energies": energies}
            try:
                v0, e0, b_gpa, _ = W.birch_murnaghan_fit(volumes, energies)
                row.update({"fit": "ok", "v0": v0, "bulk_modulus_GPa": b_gpa})
                ref = cell_for(pair_id, 1.0)
                scale = (v0 / float(ref.get_volume())) ** (1.0 / 3.0)
                row["relaxed_scale"] = float(scale)
                row["a0"] = float(scale * np.linalg.norm(ref.get_cell()[0]))
                row["v0_inside_scanned_window"] = bool(min(volumes) <= v0 <= max(volumes))
                a_ref = a_experiment(pair_id)
                row["a_experiment"] = a_ref
                row["a_error_percent"] = (100.0 * (row["a0"] - a_ref) / a_ref
                                          if a_ref else None)
            except Exception as exc:                                 # noqa: BLE001
                row.update({"fit": "raised", "error": f"{type(exc).__name__}: {exc}"})
            row["seconds"] = round(time.time() - started, 2)
            rows.append(row)
            print(json.dumps({k: v for k, v in row.items()
                              if k not in ("volumes", "energies")}, sort_keys=True))
    out = STUDY / "results" / "preflight" / "equation_of_state_all_pairs.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "what": "the 7-point +-4 % Birch-Murnaghan leg of uma_solid_migration_v2 for all "
                "six declared pairs on both potentials; a pre-flight probe, not evidence",
        "eos_strain": W.EOS_STRAIN, "eos_points": W.EOS_POINTS,
        "rows": rows,
    }, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"-> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
