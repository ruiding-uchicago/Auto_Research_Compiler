#!/usr/bin/env python3
"""Recompute the head-to-head benchmark summary from scores.csv and the 50 answers.

Prints the 25-brief and 22-brief means for ARC and the two frontier models, the four
outcome bands of Fig. 4a, the abstention count, self-reported confidence, and the
correlations reported in Section 4.2 and Appendix A.16.2. ``--markdown`` writes the
score table as Markdown (this is how ``scores.md`` is generated).

Usage::

    python score_summary.py
    python score_summary.py --markdown scores.md

Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import math
import os
import re
import statistics
from decimal import Decimal, ROUND_HALF_UP

HERE = os.path.dirname(os.path.abspath(__file__))
SCORES = os.path.join(HERE, "scores.csv")
ANSWERS = os.path.join(HERE, "answers")
METADATA = os.path.join(ANSWERS, "claude-fable-5", "run_metadata.tsv")

SYSTEMS = [("ours", "ARC"), ("gpt-5.6-sol", "gpt-5.6-sol"),
           ("claude-fable-5", "claude-fable-5")]
MODELS = ["gpt-5.6-sol", "claude-fable-5"]
#: rows that admit no objective ratio: two decision-scored studies and one study where
#: none of the three systems produced a valid ratio
NO_RATIO = ["orr_oh_screening_tier", "pfas_gc5a_receptor_screen",
            "pem_membrane_hydration_floor"]


def r2(x):
    return Decimal(repr(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def load_scores(path=SCORES):
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    data = [r for r in rows if r["application"] != "mean"]
    mean_row = next((r for r in rows if r["application"] == "mean"), None)
    return data, mean_row


def means(rows):
    return {col: statistics.fmean(float(r[col]) for r in rows) for col, _ in SYSTEMS}


def bands(rows):
    out = {"ARC leads": [], "tie": [], "frontier model leads": [], "no ratio": []}
    for r in rows:
        app = r["application"]
        if app in NO_RATIO:
            out["no ratio"].append(app)
            continue
        lead = float(r["ours"]) - max(float(r[m]) for m in MODELS)
        key = "ARC leads" if lead > 1e-9 else ("tie" if abs(lead) <= 1e-9
                                                else "frontier model leads")
        out[key].append(app)
    return out


def answer_field(text, name):
    m = re.search(r"^\s*%s:\s*[\"']?([A-Za-z0-9.+-]+)" % re.escape(name), text, re.M)
    return m.group(1) if m else None


def load_answers(apps):
    out = {}
    for model in MODELS:
        for app in apps:
            path = os.path.join(ANSWERS, model, app + ".md")
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            out[(model, app)] = {
                "confidence": float(answer_field(text, "confidence")),
                "abstain": (answer_field(text, "abstain") or "").lower(),
                "bytes": os.path.getsize(path),
            }
    return out


def pearson(x, y):
    mx, my = statistics.fmean(x), statistics.fmean(y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    return sxy / (sx * sy)


def load_metadata(path=METADATA):
    with open(path, newline="", encoding="utf-8") as fh:
        return {r["study"]: r for r in csv.DictReader(fh, delimiter="\t")}


def markdown(rows, mean_row):
    def esc(s):
        return (s or "").replace("|", "\\|")
    m25 = means(rows)
    m22 = means([r for r in rows if r["application"] not in NO_RATIO])
    out = [
        "# Normalized co-design scores, objective only",
        "",
        "Generated from `scores.csv` by `score_summary.py --markdown`.",
        "",
        "For every brief the best of the three systems scores 100 and the other two score "
        "their proportional fraction of it. Better-when-smaller objectives are inverted "
        "first, so a higher score is always better. A constraint violation is recorded in "
        "the note and does not zero the score. `orr_oh_screening_tier` and "
        "`pfas_gc5a_receptor_screen` are scored on the decision, because the "
        "evidence-supported answer is to promote nothing or to abstain. "
        "`co2_ch4_separation` and `lspr_index_sensor` are scored at the nearest feasible "
        "operating point. `pem_membrane_hydration_floor` admits no valid ratio for any of "
        "the three systems.",
        "",
        "| brief | objective (unit, direction) | claude-fable-5 | gpt-5.6-sol | ARC | note |",
        "|---|---|---:|---:|---:|---|",
    ]
    for r in rows:
        out.append("| `%s` | %s | %s | %s | %s | %s |" % (
            r["application"], esc(r["objective"]), r["claude-fable-5"], r["gpt-5.6-sol"],
            r["ours"], esc(r["note"])))
    out.append("| **mean, 25 briefs** | | **%s** | **%s** | **%s** | |" % (
        r2(m25["claude-fable-5"]), r2(m25["gpt-5.6-sol"]), r2(m25["ours"])))
    out.append("| **mean, 22 briefs with an objective ratio** | | **%s** | **%s** | **%s** | |"
               % (r2(m22["claude-fable-5"]), r2(m22["gpt-5.6-sol"]), r2(m22["ours"])))
    out.append("")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--markdown", metavar="PATH",
                    help="write the score table as Markdown to PATH")
    args = ap.parse_args(argv)

    rows, mean_row = load_scores()
    apps = [r["application"] for r in rows]
    assert len(rows) == 25, len(rows)

    m25 = means(rows)
    m22 = means([r for r in rows if r["application"] not in NO_RATIO])
    print("MEAN NORMALIZED SCORE")
    print("  %-16s %10s %10s" % ("system", "25 briefs", "22 briefs"))
    for col, name in SYSTEMS:
        print("  %-16s %10s %10s" % (name, r2(m25[col]), r2(m22[col])))
    if mean_row is not None:
        for col, name in SYSTEMS:
            assert r2(m25[col]) == Decimal(mean_row[col]), (name, m25[col], mean_row[col])
        print("  the mean row of scores.csv matches the recomputed 25-brief means")

    b = bands(rows)
    print("")
    print("OUTCOME BANDS (Fig. 4a)")
    for k, v in b.items():
        print("  %-22s %2d  %s" % (k, len(v), ", ".join(v)))

    ans = load_answers(apps)
    print("")
    print("FRONTIER RESPONSES")
    n_abstain = sum(1 for v in ans.values() if v["abstain"] != "no")
    print("  responses %d, abstentions %d" % (len(ans), n_abstain))
    for model in MODELS:
        c = [ans[(model, a)]["confidence"] for a in apps]
        size = sum(ans[(model, a)]["bytes"] for a in apps)
        print("  %-16s confidence mean %s (range %g-%g), %s bytes over 25 responses"
              % (model, r2(statistics.fmean(c)), min(c), max(c), format(size, ",")))
    x = [ans[(m, a)]["confidence"] for m in MODELS for a in apps]
    y = [float(r[m]) for m in MODELS for r in rows]
    print("  Pearson r, self-reported confidence vs normalized score (50 responses): %.3f"
          % pearson(x, y))

    meta = load_metadata()
    score = [float(r["claude-fable-5"]) for r in rows]
    wall = [float(meta[a]["wall_s"]) for a in apps]
    size = [float(meta[a]["bytes"]) for a in apps]
    print("")
    print("INSTRUMENTED RUN (claude-fable-5, 25 briefs)")
    print("  wall clock %s s total (min %d, median %d, max %d s)" % (
        format(int(sum(wall)), ","), min(wall), statistics.median(wall), max(wall)))
    for k, label in (("tool_total", "tool calls"), ("bash", "code executions"),
                     ("web", "web searches")):
        vals = [int(meta[a][k]) for a in apps]
        print("  %-16s %4d over %2d briefs" % (label, sum(vals), sum(1 for v in vals if v)))
    print("  output %s bytes" % format(int(sum(size)), ","))
    print("  Pearson r, score vs wall clock: %.3f; score vs response length: %.3f"
          % (pearson(wall, score), pearson(size, score)))

    if args.markdown:
        with open(args.markdown, "w", encoding="utf-8") as fh:
            fh.write(markdown(rows, mean_row))
        print("")
        print("wrote", args.markdown)


if __name__ == "__main__":
    main()
