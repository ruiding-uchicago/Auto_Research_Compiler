#!/usr/bin/env python3
"""Routing strategies. Each takes a question and returns a decision.

A decision is either

    {"engine": "<id>", "params": {...}, "why": "..."}
    {"decline": "why nothing here can answer this"}

and is graded by `evaluate.py`, which runs it through the lane and lets the lane's own
verdict decide whether the route worked.

Three strategies ship here, and the point of having three is comparison. The interesting
one is `agent`, which is what a language model produces when handed the capability index;
the two mechanical ones exist so that the agent's score means something. A router that
scores no better than dimension-matching has not earned the tokens it cost.

`agent` does not call a model from inside this file. It writes the prompt, and the
decisions come back through `evaluate.py --decisions`. That separation is deliberate:
the grading path is then identical for a model, for a person, and for a heuristic, and
none of them can be scored on a different rubric from the others.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LANE = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(LANE / "src"))
sys.path.insert(0, str(LANE / "physlite"))

import capability  # noqa: E402
import physlite  # noqa: E402
from engines import ENGINES  # noqa: E402

INDEX = capability.index()


# ---------------------------------------------------------------- mechanical baselines

def dimensional(question: dict) -> dict:
    """Pick the engine whose observable has the dimension the question asked for.

    The weakest defensible baseline. It knows nothing about the physics — only that a
    question asking for seconds cannot be answered by something that returns volts. Where
    exactly one engine produces the right dimension it is unbeatable; where several do it
    picks the first and is right by luck.

    Everything runs on defaults, so this measures routing alone: no parameter extraction,
    no unit conversion, no judgement.
    """
    wanted = question["wants"]["unit"]
    hits = capability.engines_producing(wanted)
    if not hits:
        return {"decline": f"no engine produces a quantity with the dimension of "
                           f"{wanted!r}"}
    return {"engine": hits[0], "params": {},
            "why": f"{len(hits)} engine(s) produce [{physlite.dim_str(physlite.dimension_of(wanted))}]; "
                   f"took the first"}


_STOPWORDS = {
    "what", "is", "the", "a", "an", "of", "at", "in", "and", "to", "for", "with", "does",
    "do", "it", "this", "that", "how", "much", "many", "give", "gives", "get", "use",
    "under", "down", "out", "come", "comes", "same", "when", "per", "from", "its", "by",
}


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", text.lower())
            if len(w) > 2 and w not in _STOPWORDS}


def keyword(question: dict) -> dict:
    """Score every engine by word overlap between the question and its scope text.

    Still mechanical, but it reads the prose the registry already carries. Its failure
    mode is the interesting one: it matches on vocabulary rather than on physics, so a
    question about a "column" reaches both the gas and the liquid column engines and it
    cannot tell which.
    """
    asked = _tokens(question["ask"]) | _tokens(question["wants"]["quantity"])
    wanted_unit = question["wants"]["unit"]
    dimensionally_ok = set(capability.engines_producing(wanted_unit))

    scored = []
    for engine_id, entry in INDEX.items():
        haystack = _tokens(" ".join([
            engine_id.replace("_", " "), entry["title"], entry["domain"],
            entry["library"], entry["scope"], entry["answers"]["name"].replace("_", " "),
        ]))
        overlap = len(asked & haystack)
        # The dimension is a hard filter, not a tiebreak: an engine returning the wrong
        # kind of quantity is not a candidate however well its prose matches.
        if dimensionally_ok and engine_id not in dimensionally_ok:
            continue
        scored.append((overlap, engine_id))
    if not scored:
        return {"decline": f"nothing produces [{wanted_unit}] and matches the wording"}
    scored.sort(key=lambda t: (-t[0], t[1]))
    best, engine_id = scored[0]
    if best == 0:
        return {"decline": f"no engine's scope shares any vocabulary with the question"}
    return {"engine": engine_id, "params": {},
            "why": f"{best} shared terms with its scope, among "
                   f"{len(scored)} dimensionally admissible engines"}


# ------------------------------------------------------------------------- agent route

AGENT_INSTRUCTIONS = """\
You are routing one question to one physics solver.

Below is every engine this system has: what quantity it returns, the domain it models,
what it explicitly does NOT model, and its numeric parameters with units, defaults, hard
domains and recommended ranges.

Return exactly one JSON object and nothing else:

  {"engine": "<engine_id>", "params": {"<name>": <number>, ...}, "why": "<one sentence>"}

or, if nothing here can answer the question:

  {"decline": "<one sentence saying what is missing>"}

Rules that decide whether your route is any good:

1. The quantity you return must be the quantity that was asked for. An engine that
   returns a breakthrough time cannot answer a question about a loading, however close
   the subject matter. Check the ANSWERS line, and check its dimension.
2. Only set parameters the question actually specifies, plus any whose default is clearly
   wrong for it. Every parameter has a default; a parameter you do not set takes it.
3. Parameters are numbers only, in the unit shown. Convert if the question uses another.
   An enum code selects a variant and must be one of its listed integers -- do not
   interpolate one.
4. Respect the hard domain. A value outside it is refused before the solver runs, which
   wastes the call. A value outside the RECOMMENDED range is allowed and produces a
   warning; that is sometimes the right answer, and sometimes it means you should choose
   a different engine or a different model variant.
5. Read the DOES NOT lines. They are the most common reason a confident route is wrong:
   an engine will happily return a number for a case it declares it does not model, and
   in this system that returns `out_of_scope` rather than an answer.
6. Declining is a real answer and is scored as correct when nothing here fits. Guessing
   an engine that returns a plausible-looking number of the wrong kind is the worst
   outcome, because nobody downstream can tell.

QUESTION
--------
{question}

WANTED
------
quantity: {quantity}
unit:     {unit}   (your answer's dimension must match this)

ENGINES
-------
{engines}
"""


def agent_prompt(question: dict, engine_ids: list[str] | None = None) -> str:
    """The prompt an agent is given for one question. No model is called here."""
    # Plain substitution, not str.format: the template contains literal JSON braces.
    return (AGENT_INSTRUCTIONS
            .replace("{question}", question["ask"])
            .replace("{quantity}", question["wants"]["quantity"])
            .replace("{unit}", question["wants"]["unit"])
            .replace("{engines}", capability.as_prompt(engine_ids)))


def agent(question: dict) -> dict:
    """Placeholder so `--router agent` fails loudly rather than silently scoring zero."""
    raise SystemExit(
        "The agent strategy does not call a model from inside this file. Generate the "
        "prompts with `python3 -B router/strategies.py prompts`, have the agent answer "
        "each one, collect the answers into {question_id: decision}, and score them with "
        "`python3 -B router/evaluate.py --decisions <file>`. The grading path is then "
        "identical to the mechanical baselines'.")


_STRATEGIES = {"dimensional": dimensional, "keyword": keyword, "agent": agent}


def get(name: str):
    if name not in _STRATEGIES:
        raise SystemExit(f"unknown router {name!r}; have {sorted(_STRATEGIES)}")
    return _STRATEGIES[name]


def main(argv: list[str]) -> int:
    questions = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))["questions"]
    if argv and argv[0] == "prompts":
        out = {q["id"]: agent_prompt(q) for q in questions}
        target = HERE / "agent_prompts.json"
        target.write_text(json.dumps(out, indent=1), encoding="utf-8")
        print(f"wrote {len(out)} prompts to {target}")
        print(f"average prompt length: {sum(len(v) for v in out.values()) // len(out)} chars")
        return 0
    if argv and argv[0] == "prompt":
        wanted = argv[1] if len(argv) > 1 else questions[0]["id"]
        for q in questions:
            if q["id"] == wanted:
                print(agent_prompt(q))
                return 0
        print(f"no question {wanted!r}", file=sys.stderr)
        return 2
    print("usage: strategies.py prompts | prompt <question_id>", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
