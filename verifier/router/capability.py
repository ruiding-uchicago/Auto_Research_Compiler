#!/usr/bin/env python3
"""What each engine can answer, derived from the registry rather than written by hand.

A router — human, heuristic or agent — needs to know three things about every engine:
what quantity it produces, over what domain of inputs, and what it explicitly does not
model. All three are already in `src/engines.py`; this module reads them and presents
them in the two forms a router actually needs.

  index()          machine-readable: dimensions, bounds, units, one entry per engine
  as_prompt()      the same thing as compact text, for an agent to read

Nothing here is hand-maintained. If an engine's schema changes, this changes with it —
which matters, because the one thing four rounds of review established about this
codebase is that hand-written descriptions drift away from the code within hours.

The dimension of each observable is computed with PhysLite's unit algebra, so a router
can ask "which engines produce a quantity with the dimension of a length?" and get an
answer that is right by construction rather than by string matching.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

LANE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LANE / "src"))
sys.path.insert(0, str(LANE / "physlite"))

from engines import ENGINES, default_request  # noqa: E402
from semantics import (discover_worker_observables, input_semantic,  # noqa: E402
                       output_semantic)
import physlite  # noqa: E402


INTEGER_PARAMETERS = frozenset({
    "axial_cells", "grid_points", "independent_seeds", "initialisation_cycles",
    "n_layers", "n_pores", "points_per_decade", "production_cycles",
    "refinement_level", "supercell_size", "unit_cells_per_side", "free_layers",
    "cation_count", "anion_count", "unpaired_electrons",
})


def _dimension(unit: str):
    """Return (dimension tuple, human string) for a unit, or (None, reason)."""
    try:
        return physlite.dimension_of(unit), physlite.dim_str(physlite.dimension_of(unit))
    except physlite.UnitError as exc:
        return None, f"unparsed: {exc}"


def index() -> dict:
    """One entry per engine: what it answers, what it needs, where it stops."""
    out = {}
    for engine_id, spec in ENGINES.items():
        obs_name, obs_unit = spec["observable"]
        dim, dim_text = _dimension(obs_unit)
        request = {"engine": engine_id, "params": default_request(engine_id)}
        declared = set(discover_worker_observables(spec["worker"]))
        declared.add((obs_name, obs_unit))
        outputs = []
        for name, unit in sorted(declared, key=lambda item: (item[0] != obs_name, item[0])):
            odim, odim_text = _dimension(unit)
            outputs.append({
                "name": name,
                "unit": unit,
                "dimension": odim_text,
                "dimension_vector": [str(x) for x in odim] if odim else None,
                "role": "primary" if name == obs_name else "secondary",
                "semantic": output_semantic(engine_id, name, unit, request),
            })
        params = {}
        for name, tup in spec["params"].items():
            unit, default, hard_lo, hard_hi, soft_lo, soft_hi, description = tup
            pdim, pdim_text = _dimension(unit)
            params[name] = {
                "unit": unit,
                "dimension": pdim_text,
                "default": default,
                "hard_domain": [hard_lo, hard_hi],
                "recommended_range": [soft_lo, soft_hi],
                "description": description,
                "is_enum_code": name.endswith(("_code", "_index")),
                "is_integer": name in INTEGER_PARAMETERS,
                "semantic": input_semantic(engine_id, name, unit),
            }
        out[engine_id] = {
            "title": spec["title"],
            "domain": spec["domain"],
            "library": spec["library"],
            "answers": {
                "name": obs_name,
                "unit": obs_unit,
                "dimension": dim_text,
                "dimension_vector": [str(x) for x in dim] if dim else None,
            },
            "outputs": outputs,
            "scope": spec["scope"],
            "exclusions": list(spec["exclusions"]),
            "parameters": params,
            "required_numeric_handoffs": list(
                spec.get("required_handoff_parameters", [])
            ),
            "required_input_artifacts": dict(
                spec.get("required_input_artifacts", {})
            ),
            "output_artifacts": dict(spec.get("output_artifacts", {})),
        }
    return out


def engines_producing(unit: str) -> list[str]:
    """Every engine whose observable has the dimension of `unit`.

    Dimension, not unit string: an engine reporting mol/kg and a question asking for
    mmol/g are the same request, and one asking for a breakthrough time is not.
    """
    try:
        want = physlite.dimension_of(unit)
    except physlite.UnitError:
        return []
    hits = []
    for engine_id, entry in index().items():
        if any(_dimension(output["unit"])[0] == want for output in entry["outputs"]):
            hits.append(engine_id)
    return hits


def as_prompt(engine_ids: list[str] | None = None, with_parameters: bool = True) -> str:
    """The capability index as text, for an agent to read.

    Deliberately compact. The full registry is ~36 kB of Python; an agent asked to route
    a single question does not need the interpreter paths or the worker filenames, and
    burying the three lines that matter in thirty that do not is how routing decisions go
    wrong.
    """
    data = index()
    chosen = engine_ids or list(data)
    lines = []
    for engine_id in chosen:
        entry = data[engine_id]
        lines.append(f"## {engine_id}  [{entry['domain']}]  via {entry['library']}")
        lines.append(f"ANSWERS: {entry['answers']['name']} "
                     f"[{entry['answers']['unit']}] "
                     f"(dimension {entry['answers']['dimension']})")
        secondary = [o for o in entry["outputs"] if o["role"] == "secondary"]
        if secondary:
            lines.append("ALSO PUBLISHES:")
            for output in secondary:
                lines.append(
                    f"  {output['name']} [{output['unit']}] "
                    f"({output['semantic']['quantity_id']}; {output['semantic']['basis']})"
                )
        lines.append(f"SCOPE: {entry['scope']}")
        for exclusion in entry["exclusions"]:
            lines.append(f"  DOES NOT: {exclusion}")
        if entry["required_numeric_handoffs"]:
            lines.append(
                "REQUIRES TYPED NUMERIC HANDOFFS: "
                + ", ".join(entry["required_numeric_handoffs"])
            )
        if entry["required_input_artifacts"]:
            lines.append(
                "REQUIRES CONTENT-ADDRESSED ARTIFACTS: "
                + ", ".join(
                    f"{role} [{kind}]"
                    for role, kind in entry["required_input_artifacts"].items()
                )
            )
        if entry["output_artifacts"]:
            lines.append(
                "PUBLISHES CONTENT-ADDRESSED ARTIFACTS: "
                + ", ".join(
                    f"{role} [{kind}]"
                    for role, kind in entry["output_artifacts"].items()
                )
            )
        if with_parameters:
            lines.append("PARAMETERS (all numeric):")
            for name, p in entry["parameters"].items():
                kind = (" [enum code]" if p["is_enum_code"] else
                        " [integer]" if p["is_integer"] else "")
                lines.append(
                    f"  {name} [{p['unit']}] default {p['default']}, "
                    f"hard [{p['hard_domain'][0]:g}, {p['hard_domain'][1]:g}], "
                    f"recommended [{p['recommended_range'][0]:g}, "
                    f"{p['recommended_range'][1]:g}]{kind} — {p['description']}")
        lines.append("")
    return "\n".join(lines)


def summary_table() -> str:
    """One line per engine. What a router sees before it decides to look closer."""
    data = index()
    width = max(len(k) for k in data)
    lines = [f"{'engine':<{width}}  {'domain':<22}  answers"]
    for engine_id, entry in sorted(data.items(), key=lambda kv: kv[1]["domain"]):
        lines.append(f"{engine_id:<{width}}  {entry['domain']:<22}  "
                     f"{entry['answers']['name']} [{entry['answers']['unit']}]")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    if argv and argv[0] == "prompt":
        print(as_prompt(argv[1:] or None))
    elif argv and argv[0] == "producing":
        if len(argv) < 2:
            print("usage: capability.py producing '<unit>'", file=sys.stderr)
            return 2
        print(json.dumps(engines_producing(argv[1]), indent=2))
    elif argv and argv[0] == "table":
        print(summary_table())
    else:
        print(json.dumps(index(), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
