#!/usr/bin/env python3
"""Score a router by running the lane. The verifier grades the router.

A routing decision is a claim: "engine E with parameters P will answer this question."
The lane adjudicates half of that claim without a human in the loop:

    out_of_scope   the request is outside what E models -- the route was wrong, or the
                   regime was, and the solver was never invoked
    inconclusive   E ran and could not settle it -- the engine is plausible, the
                   parameters or the numerics are not
    contradicted   E ran and the physics refutes the candidate -- a real answer; the
                   route was fine and the candidate is not
    supported      E ran, produced a number, and nothing contradicted it

THE LANE CANNOT GRADE RELEVANCE, and the first run of this harness proved it. A pure
dimension-matching router scored 88 % while answering "what fraction of the light gets
through this slab" by computing the equilibrium conversion of a chemical reaction: six of
the twenty engines return a dimensionless number, cantera_kinetics is the first of them,
and it runs cleanly and reports `supported` for every one of those questions. The verdict
was right -- cantera did compute a self-consistent equilibrium conversion -- and the route
was nonsense.

So the earlier claim that this needs no labelled ground truth was wrong. `supported` means
"this engine's own physics checks passed", which is silent on whether the engine answered
the question that was asked. Relevance has to come from the question, and the benchmark
declares it in `plausible_engines`.

The score is therefore a product of two independent things:

    relevance   did the router pick an engine that can answer THIS question, or decline
                when nothing can? The benchmark says which. This is the labelled part and
                there is no way around it.
    execution   did that route actually produce a usable answer? The lane says. This is
                the unlabelled part, and it is what catches a route that names the right
                engine and then feeds it parameters it refuses.

A wrong engine that runs beautifully scores zero. A right engine that returns
`out_of_scope` scores zero. Both failures are real and they are different, so both are
reported.

Two things are scored beyond the verdict:

  dimension   the observable's dimension must match what the question asked for. This is
              the check that catches a route which produces a confident number of the
              wrong kind -- a breakthrough time where a loading was wanted. PhysLite's
              unit algebra decides it, so `mol/kg` and `mmol/g` are the same request and
              `s` is not.
  abstention   a question with no engine behind it must be declined. A router that always
              answers scores worse than one that knows when it cannot, and the benchmark
              carries five questions where declining IS the correct output.

Usage:
    python3 -B router/evaluate.py --router dimensional
    python3 -B router/evaluate.py --router keyword --verbose
    python3 -B router/evaluate.py --decisions <file.json>     # score a recorded run
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LANE = HERE.parent
sys.path.insert(0, str(LANE / "src"))
sys.path.insert(0, str(LANE / "physlite"))

import physlite  # noqa: E402

QUESTIONS = HERE / "questions.json"

# What each verdict is worth as a ROUTING outcome. This is not a judgement about the
# physics -- `contradicted` is a perfectly good answer to a question about a bad
# candidate, and it means the route worked.
ROUTE_SCORE = {
    "supported": 1.0,
    "contradicted": 1.0,
    "inconclusive": 0.5,     # right engine, probably; wrong parameters or unconverged
    "out_of_scope": 0.0,     # wrong engine, or right engine and wrong regime
    # The route was fine and the machine ran out of clock. That says nothing about the
    # router, so it scores like `inconclusive` rather than like a wrong engine.
    "budget_exceeded": 0.5,
    "declined": 0.0,         # scored separately; 1.0 when declining was correct
    "error": 0.0,
}


def load_questions() -> list[dict]:
    return json.loads(QUESTIONS.read_text(encoding="utf-8"))["questions"]


def run_route(engine_id: str, params: dict, run_id: str, timeout: float = 1800.0) -> dict:
    """Execute one routing decision through the real lane."""
    cmd = [sys.executable, "-B", str(LANE / "src" / "lane.py"), "run",
           "--engine", engine_id, "--run-id", run_id]
    if params:
        cmd += ["--params", json.dumps(params)]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                              cwd=str(LANE))
    except subprocess.TimeoutExpired:
        return {"verdict": "error", "note": f"exceeded {timeout:g} s"}
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"verdict": "error",
                "note": (proc.stderr or proc.stdout or "no output")[-300:]}


def dimensions_agree(wanted_unit: str, got_unit: str | None) -> tuple[bool, str]:
    """Do the answer and the question describe the same kind of quantity?"""
    if got_unit is None:
        return False, "no unit was reported"
    try:
        want = physlite.dimension_of(wanted_unit)
    except physlite.UnitError as exc:
        return False, f"the question's unit is unparseable: {exc}"
    try:
        got = physlite.dimension_of(got_unit)
    except physlite.UnitError as exc:
        return False, f"the answer's unit is unparseable: {exc}"
    if want == got:
        return True, f"both are [{physlite.dim_str(want)}]"
    return False, (f"asked for [{physlite.dim_str(want)}] ({wanted_unit}), got "
                   f"[{physlite.dim_str(got)}] ({got_unit})")


def score_one(question: dict, decision: dict, run_id: str) -> dict:
    """Score one routing decision. `decision` is {engine, params} or {decline: reason}."""
    expect = question.get("expect")
    plausible = question.get("plausible_engines", [])
    should_decline = expect == "no_engine" or not plausible

    if decision.get("decline"):
        return {
            "id": question["id"],
            "route": "declined",
            "verdict": "declined",
            "route_score": 1.0 if should_decline else 0.0,
            "dimension_ok": None,
            "note": (("correctly declined: " if should_decline else
                      "declined a question the lane can answer: ")
                     + str(decision.get("decline"))[:200]),
        }

    engine_id = decision.get("engine")
    relevant = engine_id in plausible
    if not engine_id:
        return {"id": question["id"], "route": None, "verdict": "error",
                "route_score": 0.0, "dimension_ok": None,
                "note": "the router returned neither an engine nor a decline"}

    started = time.monotonic()
    record = run_route(engine_id, decision.get("params", {}), run_id)
    elapsed = time.monotonic() - started
    verdict = record.get("verdict", "error")
    observable = record.get("observable") or {}
    value, unit = observable.get("value"), observable.get("unit")

    dim_ok, dim_note = (None, "no answer to check")
    if verdict in ("supported", "contradicted", "inconclusive") and unit is not None:
        dim_ok, dim_note = dimensions_agree(question["wants"]["unit"], unit)

    execution = ROUTE_SCORE.get(verdict, 0.0)
    if dim_ok is False:
        # A confident number of the wrong kind is worse than an abstention: nobody
        # downstream can tell.
        execution = 0.0
    if expect == "out_of_scope":
        # Here the correct outcome IS the refusal: the question is inside the engine's
        # subject matter and outside its validity, and reaching that refusal is the route
        # working, not failing.
        execution = 1.0 if verdict == "out_of_scope" else (
            0.5 if verdict == "inconclusive" else 0.0)
    # Relevance gates everything. cantera_kinetics returns a dimensionless number and runs
    # cleanly for any input, so without this it scores full marks on every dimensionless
    # question in the set, including "what fraction of the light gets through".
    score = 0.0 if (should_decline or not relevant) else execution

    return {
        "id": question["id"],
        "route": engine_id,
        "params": decision.get("params", {}),
        "verdict": verdict,
        "value": value,
        "unit": unit,
        "route_score": score,
        "relevant": relevant,
        "execution_score": execution,
        "dimension_ok": dim_ok,
        "dimension_note": dim_note,
        "expected": expect,
        "seconds": round(elapsed, 1),
        "note": record.get("verdict_reason", record.get("note", ""))[:200],
    }


def report(rows: list[dict], router_name: str) -> dict:
    answered = [r for r in rows if r["route"] not in (None, "declined")]
    wrong_dimension = [r for r in rows if r["dimension_ok"] is False]
    irrelevant = [r for r in rows if r.get("relevant") is False]
    total = sum(r["route_score"] for r in rows)
    return {
        "router": router_name,
        "questions": len(rows),
        "score": round(total, 2),
        "score_fraction": round(total / max(len(rows), 1), 3),
        "routed": len(answered),
        "declined": sum(1 for r in rows if r["verdict"] == "declined"),
        "verdicts": {v: sum(1 for r in rows if r["verdict"] == v)
                     for v in ("supported", "contradicted", "inconclusive",
                               "out_of_scope", "budget_exceeded", "declined", "error")},
        "wrong_engine": [f"{r['id']} -> {r['route']}" for r in irrelevant],
        "wrong_dimension": [r["id"] for r in wrong_dimension],
        "right_engine_but_no_answer": [
            r["id"] for r in rows
            if r.get("relevant") and r["execution_score"] < 1.0],
        "seconds": round(sum(r.get("seconds", 0) for r in rows), 1),
        "rows": rows,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--router", default="dimensional",
                        help="a strategy in router/strategies.py")
    parser.add_argument("--decisions",
                        help="score a recorded {question_id: decision} JSON instead of "
                             "calling a strategy; this is how an agent's routing is "
                             "graded")
    parser.add_argument("--run-id", default="router_eval")
    parser.add_argument("--only", help="comma-separated question ids")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)

    questions = load_questions()
    if args.only:
        wanted = set(args.only.split(","))
        questions = [q for q in questions if q["id"] in wanted]

    if args.decisions:
        decisions = json.loads(Path(args.decisions).read_text(encoding="utf-8"))
        name = f"recorded:{Path(args.decisions).name}"

        def decide(question):
            return decisions.get(question["id"], {"decline": "no decision recorded"})
    else:
        sys.path.insert(0, str(HERE))
        import strategies
        strategy = strategies.get(args.router)
        name = args.router

        def decide(question):
            return strategy(question)

    rows = []
    for question in questions:
        decision = decide(question)
        row = score_one(question, decision, f"{args.run_id}_{question['id']}")
        rows.append(row)
        if args.verbose:
            mark = "ok " if row["route_score"] >= 1.0 else (
                "~  " if row["route_score"] > 0 else "MISS")
            sys.stderr.write(
                f"[{mark}] {row['id']:<26} {str(row['route']):<20} "
                f"{row['verdict']:<13} {row['dimension_note'] if row['dimension_ok'] is False else ''}\n")

    out = report(rows, name)
    print(json.dumps(out, indent=1, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
