#!/usr/bin/env python3
"""Run one declared pair through `uma_solid_migration_v2` and save the contract record.

WHY THIS FILE EXISTS RATHER THAN A `lane.py run` COMMAND. The engine is not in
`src/engines.py` yet, and it cannot be until this study exists -- `studies/portfolio.py`
refuses a registry in which any engine has no application evidence, so the engine and its
first application have to land in the same change. This script therefore injects the
registry fragment's own `ENTRY` into `engines.ENGINES` in memory and calls `lane.run_one`.
`lane` does `from engines import ENGINES`, which binds the same dict object, so the
injection is visible to the lane and to every gate it builds. NOTHING under src/ is
written. Verify that for yourself with `git status` -- there is no git here, so: compare
the mtimes of src/*.py before and after, which tools/verify_agreement.py does not do and a
reviewer should.

Usage:
    /path/to/lane/.venv-lane/bin/python -B tools/run_pair.py Li_in_LiF
    ... tools/run_pair.py Li_in_LiF --single      # one potential, for timing only
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

STUDY = Path(__file__).resolve().parents[1]
LANE = STUDY.parents[1]
sys.path.insert(0, str(LANE / "src"))
sys.path.insert(0, str(STUDY / "tools"))

import engines                                                       # noqa: E402
from artifacts import make_artifact                                  # noqa: E402
from pairs import PAIRS                                              # noqa: E402

ENGINE_ID = "uma_solid_migration_v2"

# The registry fragment IS the registry entry. Importing it rather than copying it means
# this study cannot drift from what gets merged into src/engines.py.
_fragment_path = LANE / "_registry_fragments" / f"{ENGINE_ID}.py"
_spec_globals: dict = {"__file__": str(_fragment_path), "__name__": "_frag_v2"}
exec(compile(_fragment_path.read_text(encoding="utf-8"), str(_fragment_path), "exec"),
     _spec_globals)
ENTRY = _spec_globals["ENTRY"]

if ENGINE_ID in engines.ENGINES:
    # It landed in src/engines.py while this study was being written. Use the real one.
    pass
else:
    engines.ENGINES[ENGINE_ID] = ENTRY

import lane                                                          # noqa: E402

assert lane.ENGINES is engines.ENGINES, "the lane did not bind the same registry dict"

# The study's fixed request. Every parameter is written out, so `request.supplied` in the
# record is the complete request and `application_input_bindings` in the decision can be
# byte-identical to it rather than a subset a reader has to reconcile against defaults.
BASE_PARAMS = {
    "material_code": 0,
    "neb_image_count": 5,
    "vacancy_fraction": 1.0e-4,
    "temperature_K": 298.15,
    "attempt_frequency_THz": 10.0,
    "coating_thickness_nm": 1.0,
    "potential_code": 0,
    "run_check_potential": 1,
    "cell_mode": 0,
    "supercell_a": 2,
    "supercell_b": 2,
    "supercell_c": 2,
    "supercell_atom_ceiling": 300,
    "split_double_hump": 0,
}


def params_for(pair_id: str, *, single: bool = False) -> dict:
    pair = PAIRS[pair_id]
    p = dict(BASE_PARAMS)
    p["material_code"] = pair["material_code"]
    if single:
        p["run_check_potential"] = 0
    return p


def artifacts_for(pair_id: str) -> list[dict]:
    crystal = PAIRS[pair_id]["crystal"]
    if crystal is None:
        return []
    return [make_artifact("crystal_structure", crystal, role="host_lattice")]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pair_id", choices=sorted(PAIRS))
    ap.add_argument("--single", action="store_true",
                    help="run_check_potential=0; a timing probe, not evidence")
    ap.add_argument("--timeout", type=float, default=21600.0)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    params = params_for(args.pair_id, single=args.single)
    artifacts = artifacts_for(args.pair_id)

    # The worker and the registry fragment are being EDITED CONCURRENTLY with this study by
    # other agents; measured, three distinct worker hashes inside one twelve-minute batch.
    # A contract record cannot say which code produced it -- `request` hashes the parameters
    # -- so the code is hashed immediately BEFORE the run and again immediately AFTER. If the
    # two agree, that file did not change while the run was in flight and the record can be
    # attributed to that version. If they differ, the record cannot be attributed at all and
    # says so under `code_changed_during_the_run`.
    watched = {
        "worker": Path(ENTRY["worker"]),
        "registry_fragment": _fragment_path,
        "contract": LANE / "src" / "contract.py",
        "lane": LANE / "src" / "lane.py",
        "engines": LANE / "src" / "engines.py",
    }

    def snapshot():
        return {label: hashlib.sha256(path.read_bytes()).hexdigest()
                for label, path in watched.items()}

    before = snapshot()
    started = time.time()
    record = lane.run_one(ENGINE_ID, params, timeout=args.timeout, artifacts=artifacts)
    elapsed = time.time() - started
    after = snapshot()

    suffix = "_single" if args.single else ""
    out = Path(args.out) if args.out else (
        STUDY / "results" / "two_potential_agreement" / f"{args.pair_id}{suffix}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    provenance = {
        "what": "which code produced the record beside this file, hashed before AND after "
                "the run because the engine is being edited concurrently",
        "pair_id": args.pair_id,
        "engine_id": ENGINE_ID,
        "record": out.name,
        "produced_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "wall_seconds": round(elapsed, 1),
        "code_changed_during_the_run": sorted(k for k in watched if before[k] != after[k]),
        "files": {
            label: {
                "path": str(watched[label].relative_to(LANE)),
                "sha256_before_the_run": before[label],
                "sha256_after_the_run": after[label],
                "stable_across_the_run": before[label] == after[label],
            }
            for label in sorted(watched)
        },
    }
    (out.parent / f"{out.stem}.provenance.json").write_text(
        json.dumps(provenance, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    if provenance["code_changed_during_the_run"]:
        print(f"  WARNING: {provenance['code_changed_during_the_run']} changed while this "
              f"run was in flight; the record cannot be attributed to one version")

    obs = record.get("observable", {})
    print(f"{args.pair_id}: verdict={record['verdict']} "
          f"barrier={obs.get('value')} {obs.get('unit')} "
          f"uncertainty={obs.get('uncertainty', {}).get('kind')} "
          f"wall={elapsed:.1f}s -> {out}")
    print("  " + record.get("verdict_reason", "")[:400])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
