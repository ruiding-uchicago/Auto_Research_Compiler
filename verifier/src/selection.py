#!/usr/bin/env python3
"""Selection-level gates: did the answer come from inside the question?

Every engine in this lane declares envelope, physical and numerical gates, and those
answer "is this run trustworthy?". None of them answers the two questions that decided
nine independent expert reviews of the application studies:

  1. Did the selected candidate sit in the INTERIOR of the set it was selected from, or
     on its edge? Seven of nine studies picked the winner of an enumerated grid without
     ever asking, and in all seven the edge was the answer -- the separation objective is
     monotone in ln(P) so the pressure grid's lower bound was the optimum, the photonic
     period grid never sampled below the Rayleigh cutoff so the winner was simply the
     smallest period tried, the solar absorber sat on the top edge of a two-point grid
     leaking 11% of its photons out the back.

  2. Does each material-like input correspond to something REAL, or is it a literal
     someone typed? Five of nine rest on a fiction, and because the fiction is not
     uniform across candidates it moves rankings rather than values: substituting a
     tabulated crystalline silicon for the photonic study's n=3.5/k=0 moves the incumbent
     +13.0 points and its rival +0.1, against a rank-1-to-rank-2 gap of 8.3.

Both are cheap, mechanical, and would have fired before any of those reviews ran. They
belong in the contract, not in nine separate study pipelines.

A note on scope. These gates grade a SELECTION, which is a study-level act, whereas the
engine gates grade a single run. They are emitted in the same shape so a study can put
them in the same list and `decide_verdict` can weigh them, but nothing here reads or
writes an engine record.

Both gates are also available as a read-only auditor over the studies as they stand:

    python3 -B src/selection.py audit
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence

LANE = Path(__file__).resolve().parent.parent


class SelectionError(ValueError):
    """A selection record is malformed and cannot be graded."""


def _finite(value: Any) -> bool:
    """A real number that could be a design axis.

    Booleans are excluded even though `bool` is an `int` in Python. An adversarial review
    found that without this the CO-oxidation study's entire boundary warning was five
    pass/fail gate flags, each dutifully reported as "1 is the HIGH end of [0, 1]", while
    its two genuine axes were graded interior. A flag that is true at the chosen point is
    not a grid the optimum could have lain outside.
    """
    if isinstance(value, bool):
        return False
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def interior_optimum_gate(
    candidates: Sequence[dict],
    selected: dict,
    axes: Iterable[str],
    *,
    kind: str = "numerical",
) -> dict:
    """Did the winner sit inside the swept set, or on its boundary?

    `candidates` is every point that was actually evaluated, `selected` is the one that
    won, and `axes` names the parameters that were swept. An axis is graded only if it
    took more than one distinct value -- a parameter held fixed was never a choice, and
    calling its single value a boundary would fire on every study forever.

    A boundary hit is not proof the grid was wrong. It is proof the grid cannot say it was
    right: the optimum may lie past the edge, and nothing in the study looked. That is a
    `warning`, not a `failure`, because widening a grid is a decision for whoever owns the
    design, not something a gate can make on their behalf.
    """
    if not candidates:
        raise SelectionError("an interior-optimum gate needs the candidates that were evaluated")
    axes = list(axes)
    if not axes:
        raise SelectionError("an interior-optimum gate needs at least one swept axis")

    graded, on_edge, skipped, unusable, interpolated = [], [], [], [], []
    for axis in axes:
        present = [c[axis] for c in candidates if axis in c]
        values = sorted({float(v) for v in present if _finite(v)})
        dropped = len(present) - sum(1 for v in present if _finite(v))
        if not values:
            # Nothing numeric here at all -- a boolean flag, a label, a string. Not an
            # axis, so not a boundary, and silently skipping it is correct.
            skipped.append(f"{axis} (not a numeric axis)")
            continue
        if dropped:
            # A NUMERIC axis with holes is different: a candidate that failed to evaluate
            # must not be allowed to shrink the sweep. Without this, three levels of which
            # two came back NaN read as "held at a single value" and the axis retires
            # itself.
            unusable.append(f"{axis} ({dropped} of {len(present)} candidates non-numeric)")
        if len(values) < 2:
            skipped.append(f"{axis} (held at a single value)")
            continue
        if axis not in selected or not _finite(selected.get(axis)):
            # NOT "skipped". An axis the candidates swept and the winner does not carry
            # cannot be graded, and a rename between the sweep record and the decision
            # document would otherwise erase a boundary hit without saying so.
            unusable.append(f"{axis} (swept over {len(values)} levels but absent from, or "
                            f"non-numeric in, the selected candidate)")
            continue
        graded.append(axis)
        chosen = float(selected[axis])
        if chosen < values[0] or chosen > values[-1]:
            on_edge.append(f"{axis}={chosen:g} lies OUTSIDE the evaluated range "
                           f"[{values[0]:g}, {values[-1]:g}] ({len(values)} levels): the "
                           f"winner was never one of the candidates")
        elif not any(abs(chosen - v) <= 1e-12 for v in values):
            # Inside the range but not on it. That is a legitimate refined optimum and
            # also what a mis-transcribed winner looks like, so it is reported rather than
            # graded either way -- interiority is not the question when the point being
            # graded was never evaluated.
            interpolated.append(f"{axis}={chosen:g} is inside [{values[0]:g}, "
                                f"{values[-1]:g}] but was never one of the "
                                f"{len(values)} evaluated levels")
        elif chosen == values[0]:
            on_edge.append(f"{axis}={chosen:g} is the LOW end of [{values[0]:g}, "
                           f"{values[-1]:g}] ({len(values)} levels)")
        elif chosen == values[-1]:
            on_edge.append(f"{axis}={chosen:g} is the HIGH end of [{values[0]:g}, "
                           f"{values[-1]:g}] ({len(values)} levels)")

    # Interiority here is MARGINAL, one axis at a time. On a full tensor grid that is also
    # joint interiority; on a pruned, ragged or adaptive sweep it is not -- a point can be
    # interior on every axis and still sit at a corner of the region actually explored.
    # Say which case this is rather than letting the stronger reading be assumed.
    levels = {axis: len({float(c[axis]) for c in candidates
                         if axis in c and _finite(c.get(axis))})
              for axis in graded}
    expected = 1
    for count in levels.values():
        expected *= count
    tensor = expected == len(candidates) and expected > 0
    shape = ("the evaluated set is a full grid over these axes, so marginal interiority is "
             "joint interiority"
             if tensor else
             f"the evaluated set is NOT a full grid ({len(candidates)} candidates against "
             f"{expected} grid points), so interiority here is per-axis only: the winner "
             f"can still sit at a corner of the region actually explored")

    if unusable:
        return {
            "name": "selected_candidate_is_an_interior_optimum",
            "kind": kind,
            "status": "failed",
            "detail": ("the selection cannot be graded against the set it came from: "
                       + "; ".join(unusable)
                       + (f". Graded anyway: {', '.join(graded)}." if graded else ".")),
        }
    if not graded:
        return {
            "name": "selected_candidate_is_an_interior_optimum",
            "kind": kind,
            "status": "not_applicable",
            "detail": ("no axis varied across the evaluated candidates, so there was no "
                       "choice to grade: " + "; ".join(skipped)),
        }

    detail_tail = f" Skipped: {'; '.join(skipped)}." if skipped else ""
    if interpolated:
        detail_tail += (f" Not among the evaluated levels: {'; '.join(interpolated)}.")
    if on_edge:
        return {
            "name": "selected_candidate_is_an_interior_optimum",
            "kind": kind,
            "status": "warning",
            "detail": (f"the selection sits on the boundary of {len(on_edge)} of "
                       f"{len(graded)} swept axes, so the evaluated set cannot show the "
                       f"optimum is inside it: " + "; ".join(on_edge) + f". {shape}."
                       + detail_tail),
        }
    return {
        "name": "selected_candidate_is_an_interior_optimum",
        "kind": kind,
        "status": "passed",
        "detail": (f"the selection is strictly interior on all {len(graded)} swept "
                   f"axes ({', '.join(graded)}) across {len(candidates)} evaluated "
                   f"candidates. {shape}." + detail_tail),
    }


# Inputs that name a property of a substance rather than a choice about the experiment.
# A geometry, a temperature or a mesh count is the caller's to pick; a refractive index or
# a binding constant is nature's, and a bare literal for one of these is an assertion about
# a material that may not exist.
MATERIAL_LIKE_TOKENS = (
    "refractive_index", "extinction_coefficient", "permittivity", "dielectric",
    "band_gap", "bandgap", "electronegativity", "ionicity",
    "affinity", "binding_constant", "henry_coefficient", "equilibrium_constant",
    "saturation_", "interaction_eV", "adsorption_energy", "activation_energy",
    "delta_h_", "delta_s_", "diffusivity", "conductivity", "mobility",
    "lifetime", "work_function", "j01_", "j02_", "ideality_",
    # Added after an adversarial review found whole engines invisible to the list above.
    # An equivalent-circuit element is a material property wearing a circuit name: the
    # charge-transfer resistance of an electrode is a property of that electrode.
    "resistance_ohm", "capacitance_F", "cpe_exponent", "warburg_",
    # A density, a molar mass or a vibrational wavenumber identifies the substance as
    # surely as a refractive index does -- `ruptura_column.particle_density_kg_per_m3` is
    # the only thing distinguishing two sorbents in the separation study (444.6 vs 1347.3).
    "_density_kg_per_m3", "_density_cm3", "_density_per_nm2",
    "molecular_mass", "molar_mass", "wavenumber", "rotational_temperature",
    # A rate law is not complete without its prefactor, and flagging only the barrier
    # would let the other half of the same Arrhenius expression through unreferenced.
    "pre_exponential", "temperature_exponent",
    "tortuosity", "bound_charge",
)

# An optical constant is often carried under a name too short for a token to be safe: an
# `_n` suffix would also match `ideality_n` or `n_layers`. These are matched whole.
MATERIAL_LIKE_EXACT = frozenset({"arc_n", "absorber_n", "absorber_k"})


def material_like_parameters(params: Iterable[str]) -> list[str]:
    """Which of these parameter names assert a property of a substance?

    The test is deliberately by name rather than by unit. A refractive index and a fill
    factor are both dimensionless, and only the name says which one nature owns.
    """
    return sorted(name for name in params
                  if name in MATERIAL_LIKE_EXACT
                  or any(token in name for token in MATERIAL_LIKE_TOKENS))


def named_material_gate(
    params: dict,
    material_references: dict,
    *,
    kind: str = "numerical",
) -> dict:
    """Does every material-like input name where its value came from?

    `material_references` maps a parameter name to a citation for its value: a table entry,
    a database key, a published measurement. The reference is DATA, not an experiment --
    meep ships 626 Lorentz-fit materials, solcore ships the ASTM G173 spectrum, and a
    published constant is a table lookup. Nothing here requires a laboratory.

    Unreferenced values are a `warning`. A literal is sometimes the honest answer -- a
    hypothetical absorber in a sensitivity study is a legitimate object -- but then it
    should be declared as one rather than passing silently as if it were measured.
    """
    material_like = material_like_parameters(params)
    if not material_like:
        return {
            "name": "material_inputs_name_their_source",
            "kind": kind,
            "status": "not_applicable",
            "detail": "no parameter of this request asserts a property of a substance",
        }

    def cited(name: str) -> bool:
        """Is there a citation here, or only something that looks like one?

        An adversarial review passed this gate with "TODO", "n/a", 0, False and []. A
        placeholder that satisfies a check is worse than no check, because it converts an
        open question into a recorded answer.
        """
        reference = material_references.get(name)
        if reference is None or isinstance(reference, (bool, int, float)):
            return False
        if not isinstance(reference, str):
            return False
        text = reference.strip()
        return len(text) >= 4 and text.lower() not in {
            "todo", "none", "n/a", "na", "tbd", "guess", "fixme", "unknown",
            "assumed", "placeholder", "-", "?",
        }

    unreferenced = [name for name in material_like if not cited(name)]
    if unreferenced:
        return {
            "name": "material_inputs_name_their_source",
            "kind": kind,
            "status": "warning",
            "detail": (f"{len(unreferenced)} of {len(material_like)} material-like inputs "
                       f"are bare literals with no table entry, database key or published "
                       f"source behind them: {', '.join(unreferenced)}. A ranking computed "
                       f"across candidates on unreferenced material values can be decided "
                       f"by the values themselves."),
        }
    return {
        "name": "material_inputs_name_their_source",
        "kind": kind,
        "status": "passed",
        "detail": (f"all {len(material_like)} material-like inputs carry a source: "
                   + "; ".join(f"{k}={material_references[k]}" for k in material_like)),
    }


# ------------------------------------------------------------------ read-only auditor
#
# The auditor guesses nothing about a study's own file layout. It reads the per-candidate
# records the studies already keep under `outputs/records/`, each of which carries the
# request that produced it, and it finds the winner through `engine_evidence[].candidate_id`
# in the decision document. That is a structure every candidate-screening study here shares,
# so a study that screened candidates is auditable by construction.
#
# A study with no records directory screened nothing through the lane and is reported as
# `no_candidate_records`, not as passing. Silence is the failure mode this module exists for.

DECISION_FILES = ("outputs/decision.json", "outputs/selected_design.json")

# Studies that swept a design grid outside the lane's per-candidate records. The records
# path above is preferred because it is derived rather than declared, but a study whose
# screening happened in its own pipeline still made a selection, and a selection nobody can
# grade is exactly the gap this module closes. Each entry names where the evaluated set and
# the winner live; the auditor reports which path it used, so a declared entry can never be
# mistaken for a derived one.
DECLARED_SWEEPS = {
    "co2_ch4_separation": {
        "candidates_file": "outputs/design_screen.json", "candidates_path": [],
        "selected_file": "outputs/selected_design.json", "selected_path": ["selected_design"],
    },
    "co_oxidation_catalyst": {
        "candidates_file": "outputs/reactor_design.json", "candidates_path": ["points"],
        "selected_file": "outputs/decision.json",
        "selected_path": ["selected_design", "reactor_operating_point"],
    },
    "pfas_water_treatment_codesign": {
        "candidates_file": "outputs/FINAL_DECISION.json",
        "candidates_path": ["column_design_sweep", "candidates"],
        "selected_file": "outputs/FINAL_DECISION.json",
        "selected_path": ["column_design_sweep", "selected"],
    },
}


def _request_params(record: dict) -> dict:
    """The numeric request behind one candidate record, whatever envelope wraps it."""
    inner = record.get("record") if isinstance(record.get("record"), dict) else record
    request = inner.get("request") if isinstance(inner.get("request"), dict) else {}
    params = request.get("params")
    if isinstance(params, dict):
        return {k: v for k, v in params.items() if _finite(v)}
    params = record.get("params")
    return {k: v for k, v in params.items() if _finite(v)} if isinstance(params, dict) else {}


def _winning_ids(decision: dict) -> dict:
    """engine id -> candidate id the decision says won, from `engine_evidence`."""
    winners = {}
    evidence = decision.get("engine_evidence")
    if isinstance(evidence, list):
        for item in evidence:
            if isinstance(item, dict) and item.get("engine") and item.get("candidate_id"):
                winners.setdefault(item["engine"], item["candidate_id"])
    return winners


def _dig(document: Any, path: Sequence[str]) -> Any:
    for key in path:
        if not isinstance(document, dict) or key not in document:
            return None
        document = document[key]
    return document


def _flatten(candidate: Any) -> dict:
    """One level of flattening, so a nested operating point is still gradeable."""
    if not isinstance(candidate, dict):
        return {}
    flat = {k: v for k, v in candidate.items() if _finite(v)}
    for value in candidate.values():
        if isinstance(value, dict):
            flat.update({k: v for k, v in value.items()
                         if _finite(v) and k not in flat})
    return flat


def _worst(statuses: Iterable[str]) -> str:
    """The most serious of a set of gate statuses. `passed` only if everything passed."""
    order = ("failed", "warning", "no_declared_winner", "ungradeable", "unreadable",
             "not_applicable", "passed")
    seen = set(statuses)
    for status in order:
        if status in seen:
            return status
    return "passed"


# Where each study records the provenance of its material-like inputs. Empty means the
# study has never declared one, which is the finding rather than an oversight in this map:
# a run whose refractive index is a literal nobody sourced is exactly what the gate exists
# to surface. Populate an entry here when a study starts carrying references.
MATERIAL_REFERENCES: dict[str, dict[str, str]] = {}


def _material_references(study: str) -> dict:
    return MATERIAL_REFERENCES.get(study, {})


def _declared_sweep_result(study_dir: Path, spec: dict) -> dict:
    """Grade a study that screened outside the lane's per-candidate records."""
    try:
        source = json.loads((study_dir / spec["candidates_file"]).read_text(encoding="utf-8"))
        chosen_doc = json.loads((study_dir / spec["selected_file"]).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"status": "unreadable", "source": "declared", "detail": str(exc)[:160]}
    raw = _dig(source, spec["candidates_path"]) if spec["candidates_path"] else source
    selected = _dig(chosen_doc, spec["selected_path"])
    if not isinstance(raw, list) or not isinstance(selected, dict):
        return {"status": "unreadable", "source": "declared",
                "detail": "the declared candidate set or winner is not where it was declared"}
    candidates = [_flatten(c) for c in raw]
    chosen = _flatten(selected)
    axes = sorted({k for c in candidates for k in c} & set(chosen))
    if not axes:
        return {"status": "ungradeable", "source": "declared",
                "detail": "the winner shares no numeric field with the evaluated candidates"}
    # A declared sweep is only as good as its declaration, and nothing outside this file
    # verifies that the named list is the one the winner actually came from. Checking that
    # the winner IS among the candidates is the one cross-check available here, and a
    # declaration pointing at a wider "considered" list rather than the evaluated one
    # fails it rather than quietly reporting an interior optimum.
    present = any(all(abs(float(c[k]) - float(chosen[k])) <= 1e-12
                      for k in axes if k in c and k in chosen)
                  for c in candidates)
    if not present:
        return {"status": "failed", "source": "declared",
                "detail": ("the declared winner does not match any declared candidate on "
                           "the swept axes, so the two documents describe different "
                           "searches and neither can grade the other")}
    try:
        gate = interior_optimum_gate(candidates, chosen, axes)
    except SelectionError as exc:
        return {"status": "ungradeable", "source": "declared", "detail": str(exc)}
    return {"status": gate["status"], "source": "declared", "detail": gate["detail"],
            "candidates": len(candidates)}


def audit(root: Path | None = None) -> dict:
    """Grade every study that screened candidates. Read-only.

    Two paths, and the result says which was used: `records` is derived from the lane's own
    per-candidate records and needs nothing declared; `declared` reads a sweep the study
    kept in its own pipeline and is only as trustworthy as that declaration.
    """
    root = root or LANE
    results = {}
    for study_dir in sorted((root / "studies").iterdir()):
        if not study_dir.is_dir():
            continue
        study = study_dir.name
        records = sorted((study_dir / "outputs" / "records").rglob("*.json"))
        if not records:
            spec = DECLARED_SWEEPS.get(study)
            results[study] = (_declared_sweep_result(study_dir, spec) if spec else
                              {"status": "no_candidate_records", "source": "none",
                               "detail": "no outputs/records/ and no declared sweep — "
                                         "nothing here can be graded"})
            continue

        decision = {}
        for name in DECISION_FILES:
            try:
                decision = json.loads((study_dir / name).read_text(encoding="utf-8"))
                break
            except (OSError, json.JSONDecodeError):
                continue
        winners = _winning_ids(decision if isinstance(decision, dict) else {})
        if not winners:
            spec = DECLARED_SWEEPS.get(study)
            results[study] = (_declared_sweep_result(study_dir, spec) if spec else
                              {"status": "no_declared_winner", "source": "records",
                               "detail": "no engine_evidence[].candidate_id names a winner"})
            continue

        by_engine: dict[str, list[dict]] = {}
        chosen: dict[str, dict] = {}
        for path in records:
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            engine = record.get("engine")
            params = _request_params(record)
            if not engine or not params:
                continue
            by_engine.setdefault(engine, []).append(params)
            if record.get("candidate_id") == winners.get(engine):
                chosen[engine] = params

        gates = {}
        for engine, candidates in sorted(by_engine.items()):
            if engine not in chosen:
                gates[engine] = {"status": "no_declared_winner",
                                 "detail": f"no record matches candidate_id "
                                           f"{winners.get(engine)!r}"}
                continue
            axes = sorted({k for c in candidates for k in c})
            try:
                gate = interior_optimum_gate(candidates, chosen[engine], axes)
            except SelectionError as exc:
                gates[engine] = {"status": "ungradeable", "detail": str(exc)}
                continue
            material = named_material_gate(chosen[engine], _material_references(study))
            gates[engine] = {"status": gate["status"], "detail": gate["detail"],
                             "candidates": len(candidates),
                             "material_status": material["status"],
                             "material_detail": material["detail"]}

        # `.get`, not `[]`. The `no_declared_winner` and `ungradeable` branches above never
        # set `material_status`, so a single study in either state raised KeyError and killed
        # audit() for EVERY study, not just that one.
        worst = _worst({outcome["status"] for outcome in gates.values()}
                       | {outcome.get("material_status", "passed")
                          for outcome in gates.values()})
        results[study] = {"status": worst, "source": "records", "engines": gates}
    return results


def main(argv: list[str]) -> int:
    if argv and argv[0] == "audit":
        results = audit()
        for study, outcome in results.items():
            print(f"\n{study}  [{outcome['status']}]  via {outcome.get('source', '?')}")
            if outcome.get("detail"):
                print(f"    {outcome['detail']}")
            for engine, gate in (outcome.get("engines") or {}).items():
                print(f"    {engine}  [{gate['status']}]"
                      + (f"  {gate['candidates']} candidates" if "candidates" in gate else ""))
                print(f"        {gate['detail']}")
        graded = [o for o in results.values() if o["status"] in ("passed", "warning")]
        flagged = [s for s, o in results.items() if o["status"] == "warning"]
        print(f"\n{len(flagged)} of {len(graded)} graded studies selected on a boundary"
              f"{': ' + ', '.join(flagged) if flagged else ''}")
        return 0
    if argv and argv[0] == "json":
        print(json.dumps(audit(), indent=1))
        return 0
    print(__doc__)
    print("usage: selection.py audit | json", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
