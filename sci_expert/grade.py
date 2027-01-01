#!/usr/bin/env python3
"""Three-stage grading ladder of the Sci-Expert held-out evaluation (ARC paper, Appendix A.20).

Every model is graded with the same ladder, first match wins:

  Stage 1  Normalized exact match. The final \\boxed{} span is extracted if present; "$",
           "\\left" and "\\right" are stripped, "\\text{}" is unwrapped, whitespace, commas
           and a trailing period are removed, and the result is lowercased. The normalized
           answer channel is compared directly with the normalized gold string.
  Stage 2  Tail hit. A gold string that normalizes to at most 20 characters is accepted when
           it appears inside the normalized last 300 characters of the response
           (reasoning channel followed by answer channel).
  Stage 3  Equivalence judge. google/gemma-4-26b-a4b-it at temperature 0 reads the question
           (first 1,200 characters), the reference answer (first 600 characters) and the last
           1,200 characters of the response, and answers YES or NO. A verdict that cannot be
           parsed is scored incorrect.

Exact match combines stages 1 and 2 (deterministic string logic, no model in the loop).
Judge-assisted grading runs all three stages. Every accuracy is reported on the intersection
of items that all compared models answered with a gradeable response.

Subcommands
-----------
grade       Grade one model's responses.

    python grade.py grade --items items.jsonl --responses responses.jsonl --out graded.jsonl

    items.jsonl      one object per item: {"id", "benchmark", "question", "answer"}
    responses.jsonl  one object per item: {"id", "content", "reasoning"}; "reasoning" holds a
                     separate reasoning channel when the model exposes one, and a response
                     that failed to return carries {"id", "error": "..."}
    graded.jsonl     one object per item: {"id", "benchmark", "how", "correct"}, where "how"
                     is exact, tail, judge, judge_fail or error

    Stage 3 calls an OpenAI-compatible chat-completions endpoint:
      ARC_JUDGE_API_KEY   API key (required for stage 3)
      ARC_JUDGE_BASE_URL  endpoint base URL (default https://openrouter.ai/api/v1)
      ARC_JUDGE_MODEL     judge model (default google/gemma-4-26b-a4b-it)
    --no-judge stops after stage 2; items that reach stage 3 are then written as judge_fail.

summarize   Compare graded files on their shared gradeable items.

    python grade.py summarize Sci-Expert=ft.jsonl DeepSeek=ds.jsonl Base=base.jsonl [...]

    Prints the per-model totals under both calibrations, the per-benchmark table, and the
    paired item-level comparison of the first model against each other model (exact
    two-sided binomial test on the discordant items). --markdown writes Markdown tables;
    --json writes the same summary as JSON.

Standard library only.
"""
import argparse
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from math import comb

JUDGE_MODEL = os.environ.get("ARC_JUDGE_MODEL", "google/gemma-4-26b-a4b-it")
JUDGE_BASE_URL = os.environ.get("ARC_JUDGE_BASE_URL", "https://openrouter.ai/api/v1")
BOX = re.compile(r"\\boxed\{")
EXACT_STAGES = ("exact", "tail")


# --------------------------------------------------------------------------- stages 1 and 2

def _boxed_spans(s):
    """Contents of every complete \\boxed{...} span, in order.

    A balanced-brace scan, because a non-greedy regex stops at the first
    closing brace and truncates an answer such as \\boxed{\\frac{1}{2}}
    to \\frac{1, which exact-matches \\boxed{\\frac{1}{3}}. Escaped
    braces (\\{ and \\}) do not change the nesting depth, and an unclosed
    \\boxed{ yields no span.
    """
    spans = []
    for m in BOX.finditer(s):
        depth, i = 1, m.end()
        while i < len(s) and depth:
            c = s[i]
            if c == "\\":
                j = i
                while j < len(s) and s[j] == "\\":
                    j += 1
                # An odd run of backslashes escapes the brace that follows.
                i = j + 1 if j < len(s) and s[j] in "{}" and (j - i) % 2 else j
                continue
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if not depth:
                    spans.append(s[m.end():i])
            i += 1
    return spans


def norm(s):
    """Normalize an answer string for stage 1 and stage 2 comparison."""
    s = (s or "").strip()
    b = _boxed_spans(s)
    if b:
        s = b[-1]
    s = s.replace("$", "").replace("\\left", "").replace("\\right", "")
    s = re.sub(r"\\text\{(.*?)\}", r"\1", s)
    return re.sub(r"[\s,]+", "", s).lower().strip(".")


def exact_hit(content, gold):
    """Stage 1: the normalized answer channel equals the normalized gold string."""
    n = norm(content)
    return bool(n) and n == norm(gold)


def tail_hit(full, gold):
    """Stage 2: a short gold string appears in the normalized last 300 characters."""
    g = norm(gold)
    return bool(g) and len(g) <= 20 and g in norm(full[-300:])


# --------------------------------------------------------------------------- stage 3

def judge_prompt(question, gold, full):
    return (f"Question:\n{question[:1200]}\n\nReference answer:\n{gold[:600]}\n\n"
            f"Candidate answer:\n{full[-1200:]}\n\n"
            "Is the candidate's final answer equivalent to the reference? "
            "Ignore formatting and length. Reply with exactly one word: YES or NO.")


def _chat(prompt, api_key, timeout=1800):
    body = json.dumps({"model": JUDGE_MODEL, "temperature": 0, "max_tokens": 1500,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(JUDGE_BASE_URL.rstrip("/") + "/chat/completions", data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": f"Bearer {api_key}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        msg = json.loads(r.read().decode())["choices"][0]["message"]
    # A judge that exposes a reasoning channel may place its verdict there.
    return (msg.get("content") or "") + " " + (msg.get("reasoning") or "")


def judge(question, gold, full, api_key, attempts=3):
    """Stage 3: True (equivalent), False (not equivalent) or None (no parseable verdict)."""
    prompt = judge_prompt(question, gold, full)
    for _ in range(attempts):
        try:
            hits = re.findall(r"\b(YES|NO)\b", _chat(prompt, api_key).upper())
            if hits:
                return hits[-1] == "YES"
        except (urllib.error.URLError, TimeoutError, KeyError, IndexError, ValueError):
            time.sleep(2)
    return None


# --------------------------------------------------------------------------- grading

def grade_item(item, resp, api_key=None, use_judge=True):
    """Run the ladder on one response. Returns {"id", "benchmark", "how", "correct"}."""
    out = {"id": item["id"], "benchmark": item.get("benchmark", "?")}
    if resp is None or resp.get("error"):
        return dict(out, how="error", correct=False)
    content = resp.get("content") or ""
    reasoning = resp.get("reasoning") or ""
    full = (reasoning + "\n" + content) if reasoning else content
    gold = item["answer"]
    if exact_hit(content, gold):
        return dict(out, how="exact", correct=True)
    if tail_hit(full, gold):
        return dict(out, how="tail", correct=True)
    v = judge(item["question"], gold, full, api_key) if use_judge else None
    return dict(out, how="judge" if v is not None else "judge_fail", correct=bool(v))


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def cmd_grade(a):
    api_key = os.environ.get("ARC_JUDGE_API_KEY")
    if not a.no_judge and not api_key:
        sys.exit("ARC_JUDGE_API_KEY is not set (or pass --no-judge to stop after stage 2)")
    items = read_jsonl(a.items)
    resps = {str(r["id"]): r for r in read_jsonl(a.responses)}
    lock, done = threading.Lock(), [0]

    def run(item):
        g = grade_item(item, resps.get(str(item["id"])), api_key, not a.no_judge)
        with lock:
            done[0] += 1
            if done[0] % 100 == 0:
                print(f"[{done[0]}/{len(items)}]", file=sys.stderr, flush=True)
        return g

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        graded = list(ex.map(run, items))
    with open(a.out, "w", encoding="utf-8") as f:
        for g in graded:
            f.write(json.dumps(g, ensure_ascii=False) + "\n")
    how = {k: sum(g["how"] == k for g in graded)
           for k in ("exact", "tail", "judge", "judge_fail", "error")}
    print(json.dumps({"items": len(graded), "correct": sum(g["correct"] for g in graded),
                      "how": how}, indent=1))


# --------------------------------------------------------------------------- summary

def mcnemar(a, b):
    """Exact two-sided binomial test on the discordant items of two paired grades."""
    n01 = sum(x and not y for x, y in zip(a, b))
    n10 = sum(y and not x for x, y in zip(a, b))
    n = n01 + n10
    k = min(n01, n10)
    p = 2.0 * sum(comb(n, j) for j in range(k + 1)) / 2.0 ** n if n else 1.0
    return n01, n10, min(p, 1.0)


def summarize(runs):
    """runs: list of (name, graded rows). Returns the summary dict."""
    rows = {name: {str(r["id"]): r for r in data if r["how"] != "error"} for name, data in runs}
    names = [name for name, _ in runs]
    shared = sorted(set.intersection(*(set(rows[n]) for n in names)))
    bench = {i: rows[names[0]][i]["benchmark"] for i in shared}
    judge_ok = {n: [bool(rows[n][i]["correct"]) for i in shared] for n in names}
    exact_ok = {n: [bool(rows[n][i]["correct"]) and rows[n][i]["how"] in EXACT_STAGES
                    for i in shared] for n in names}
    N = len(shared)
    totals = {n: {"judge_correct": sum(judge_ok[n]), "judge_pct": 100 * sum(judge_ok[n]) / N,
                  "exact_correct": sum(exact_ok[n]), "exact_pct": 100 * sum(exact_ok[n]) / N}
              for n in names}
    per = {}
    for j, i in enumerate(shared):
        p = per.setdefault(bench[i], {"n": 0, **{n: [0, 0] for n in names}})
        p["n"] += 1
        for n in names:
            p[n][0] += judge_ok[n][j]
            p[n][1] += exact_ok[n][j]
    table = []
    for b in sorted(per, key=lambda x: (-per[x]["n"], x)):
        p = per[b]
        table.append({"benchmark": b, "n": p["n"],
                      **{n: {"judge_pct": 100 * p[n][0] / p["n"],
                             "exact_pct": 100 * p[n][1] / p["n"]} for n in names}})
    ref = names[0]
    paired = []
    for n in names[1:]:
        for calib, vec in (("judge-assisted", judge_ok), ("exact match", exact_ok)):
            a, b = vec[ref], vec[n]
            n01, n10, p = mcnemar(a, b)
            both = sum(x and y for x, y in zip(a, b))
            paired.append({"comparator": n, "calibration": calib, "both": both,
                           "ref_only": n01, "comparator_only": n10,
                           "neither": N - both - n01 - n10,
                           "margin_pt": 100 * (sum(a) - sum(b)) / N, "p": p})
    return {"n_items": N, "n_benchmarks": len(per), "models": names, "totals": totals,
            "per_benchmark": table, "paired": paired}


def render(s, markdown):
    names = s["models"]
    lines = [f"{s['n_items']:,} shared items across {s['n_benchmarks']} benchmarks", ""]
    if markdown:
        lines += ["| Model | Judge-assisted | Exact match |", "|---|---:|---:|"]
        for n in names:
            t = s["totals"][n]
            lines.append(f"| {n} | {t['judge_correct']:,} ({t['judge_pct']:.1f}%) "
                         f"| {t['exact_correct']:,} ({t['exact_pct']:.1f}%) |")
        lines += ["", "| Benchmark | n | " + " | ".join(f"{n} J | {n} E" for n in names) + " |",
                  "|---|---:|" + "---:|" * (2 * len(names))]
        for r in s["per_benchmark"]:
            cells = " | ".join(f"{r[n]['judge_pct']:.1f} | {r[n]['exact_pct']:.1f}" for n in names)
            lines.append(f"| {r['benchmark']} | {r['n']} | {cells} |")
        lines += ["", f"| Comparator | Calibration | Both | {names[0]} only | Comparator only "
                      "| Neither | Margin (pt) | p |", "|---|---|---:|---:|---:|---:|---:|---:|"]
        for r in s["paired"]:
            lines.append(f"| {r['comparator']} | {r['calibration']} | {r['both']:,} | "
                         f"{r['ref_only']:,} | {r['comparator_only']:,} | {r['neither']:,} | "
                         f"{r['margin_pt']:+.1f} | {r['p']:.1e} |")
    else:
        for n in names:
            t = s["totals"][n]
            lines.append(f"{n:24s} judge-assisted {t['judge_correct']:5,} ({t['judge_pct']:5.1f}%)"
                         f"   exact match {t['exact_correct']:5,} ({t['exact_pct']:5.1f}%)")
        lines.append("")
        for r in s["per_benchmark"]:
            cells = "  ".join(f"{r[n]['judge_pct']:5.1f}/{r[n]['exact_pct']:5.1f}" for n in names)
            lines.append(f"{r['benchmark']:28s} {r['n']:5d}  {cells}")
        lines.append("")
        for r in s["paired"]:
            lines.append(f"{names[0]} vs {r['comparator']:24s} {r['calibration']:15s} "
                         f"both {r['both']:5,}  only-{names[0]} {r['ref_only']:4,}  "
                         f"only-comparator {r['comparator_only']:4,}  neither {r['neither']:5,}  "
                         f"margin {r['margin_pt']:+5.1f}  p {r['p']:.1e}")
    return "\n".join(lines)


def cmd_summarize(a):
    runs = []
    for spec in a.runs:
        name, _, path = spec.partition("=")
        if not path:
            sys.exit(f"expected NAME=PATH, got {spec!r}")
        runs.append((name, read_jsonl(path)))
    s = summarize(runs)
    print(json.dumps(s, indent=1) if a.json else render(s, a.markdown))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("grade", help="grade one model's responses")
    g.add_argument("--items", required=True)
    g.add_argument("--responses", required=True)
    g.add_argument("--out", required=True)
    g.add_argument("--workers", type=int, default=12)
    g.add_argument("--no-judge", action="store_true", help="stop after stage 2")
    g.set_defaults(func=cmd_grade)
    m = sub.add_parser("summarize", help="compare graded files on their shared items")
    m.add_argument("runs", nargs="+", metavar="NAME=PATH")
    m.add_argument("--markdown", action="store_true")
    m.add_argument("--json", action="store_true")
    m.set_defaults(func=cmd_summarize)
    a = ap.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
