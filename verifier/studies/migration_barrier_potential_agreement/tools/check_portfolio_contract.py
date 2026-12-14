#!/usr/bin/env python3
"""Run studies/portfolio.py's own validate() against THIS study alone, before the merge.

The merge step adds this study to `POSITIVE_STUDIES` and the engine to `src/engines.py`.
Neither has happened yet, so the real `portfolio.py` cannot see either. This harness makes
the check runnable now, without editing anything:

  * injects the registry fragment's ENTRY into `engines.ENGINES` in memory, so
    `engine_id in ENGINES` is true and the evidence is actually graded rather than skipped
  * narrows `portfolio.POSITIVE_STUDIES` to this study and empties the other two rosters
  * writes a one-entry index.json to a temp file from _registry_fragments/<study>.study.py
  * calls the REAL `portfolio.validate()` on it

It imports portfolio rather than reimplementing it, so it cannot drift from the thing that
will actually gate the merge. Exit 0 means this study satisfies every hard requirement
portfolio.py places on a design_selected study, and that `uma_solid_migration_v2` comes back
COVERED.

    <lane>/.venv-lane/bin/python -B tools/check_portfolio_contract.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

STUDY = Path(__file__).resolve().parents[1]
LANE = STUDY.parents[1]
STUDY_ID = STUDY.name
sys.path.insert(0, str(LANE / "src"))
sys.path.insert(0, str(LANE / "studies"))

import engines                                                       # noqa: E402

ENGINE_ID = "uma_solid_migration_v2"
_fragment = LANE / "_registry_fragments" / f"{ENGINE_ID}.py"
_g: dict = {"__file__": str(_fragment), "__name__": "_frag_v2"}
exec(compile(_fragment.read_text("utf-8"), str(_fragment), "exec"), _g)
engines.ENGINES.setdefault(ENGINE_ID, _g["ENTRY"])

# Only this engine, so `uncovered` reports on this study's job and not on the other 40.
only = {ENGINE_ID: engines.ENGINES[ENGINE_ID]}
engines.ENGINES.clear()
engines.ENGINES.update(only)

import portfolio                                                     # noqa: E402

_study_fragment = LANE / "_registry_fragments" / f"{STUDY_ID}.study.py"
_sg: dict = {"__file__": str(_study_fragment), "__name__": "_frag_study"}
exec(compile(_study_fragment.read_text("utf-8"), str(_study_fragment), "exec"), _sg)

portfolio.POSITIVE_STUDIES = (_sg["POSITIVE_STUDY"],)
portfolio.NEGATIVE_CONTROLS = ()
portfolio.CONDITIONAL_ABSTENTIONS = ()

with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
    json.dump({"schema": "physroute.candidate_studies.v1",
               "studies": [_sg["INDEX_ENTRY"]]}, handle)
    index_path = Path(handle.name)

try:
    report = portfolio.validate(index_path)
except portfolio.PortfolioError as exc:
    print(f"PORTFOLIO REFUSED THIS STUDY: {exc}", file=sys.stderr)
    raise SystemExit(1)
finally:
    index_path.unlink(missing_ok=True)

coverage = report["engine_coverage"].get(ENGINE_ID, [])
print(json.dumps({
    "covered_engines": sorted(report["engine_coverage"]),
    "coverage_rows_for_this_engine": coverage,
    "selected_design_keys": sorted(report["selected_designs"][STUDY_ID]),
}, indent=1, sort_keys=True))
if not coverage:
    print(f"FAIL: {ENGINE_ID} is registered but this study covers nothing", file=sys.stderr)
    raise SystemExit(1)
kinds = {row["verification_kind"] for row in coverage}
print(f"\nPASS: portfolio.validate() accepts {STUDY_ID} and counts {len(coverage)} "
      f"evidence row(s) for {ENGINE_ID} ({', '.join(sorted(kinds))})")
