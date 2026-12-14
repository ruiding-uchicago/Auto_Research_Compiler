#!/usr/bin/env python3
"""Recompute the verdict census of the sweep records (paper Fig. 3a/3b, Appendix A.15.2).

Reads ``records.jsonl.gz`` next to this script (or the path given with ``--records``)
and prints:

  * the local census over the 26 cataloged sweeps: every record's verdict, plus the
    records that never reached the decision rule (gas-screen statuses, not_dispatched);
  * the census by study (Appendix Table A8 layout);
  * the named checks carried by every refused record (Fig. 3b, Appendix Table A10);
  * the GPU store: records by job and every check evaluation by status;
  * a side-by-side comparison with the counts printed in the paper.

Usage::

    python census.py                    # human-readable report
    python census.py --json             # machine-readable summary
    python census.py --view record      # per-record verdicts instead of per-candidate

Standard library only.
"""
from __future__ import annotations

import argparse
import collections
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_RECORDS = os.path.join(HERE, "records.jsonl.gz")

#: the five verdicts the decision rule can return, in the order its exits are applied
VERDICTS = ["out_of_scope", "budget_exceeded", "inconclusive", "contradicted", "supported"]
#: statuses of records that never reached the decision rule
GAS_SCREEN = ["screened", "gas_b_excluded", "refused_gas_a", "refused_gas_b"]
NOT_DISPATCHED = "not_dispatched"

#: the counts printed in the paper (Fig. 3a/3b, Appendix A.15.2, Table A11)
PUBLISHED = {
    "local.total": 11574,
    "local.supported": 9973,
    "local.out_of_scope": 834,
    "local.inconclusive": 62,
    "local.contradicted": 7,
    "local.budget_exceeded": 0,
    "local.never_reached": 698,
    "local.gas_screen": 670,
    "local.not_dispatched": 28,
    "local.studies": 13,
    "local.sweeps": 26,
    "local.out_of_scope.mems_pressure_diaphragm": 544,
    "local.out_of_scope.pemwe_mea_membrane_ptl": 271,
    "local.out_of_scope.rgo_fet_channel_selection": 12,
    "local.out_of_scope.pem_mea_cathode_gdl": 7,
    "local.refused_records": 903,
    "local.check_firings": 1156,
    "local.distinct_checks": 14,
    "gpu.records": 6664,
    "gpu.check_evaluations": 55503,
    "gpu.checks.passed": 50862,
    "gpu.checks.failed": 3502,
    "gpu.checks.not_applicable": 1063,
    "gpu.checks.warning": 76,
    "gpu.distinct_failed_checks": 24,
    "gpu.failed.the_scan_bracketed_its_minimum": 2979,
}


def load(path):
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def local_census(records, view="candidate"):
    """The Fig. 3a census over the local store.

    ``view="candidate"`` (default) uses ``verdict``: each record carries the verdict of
    the candidate it evaluates (a receptor's three poses share the receptor's verdict).
    ``view="record"`` uses ``record_verdict``: each pose or stage record on its own.
    """
    key = "verdict" if view == "candidate" else "record_verdict"
    local = [r for r in records if r["store"] == "local"]
    counts = collections.Counter(r[key] for r in local)
    reached = {v: counts.get(v, 0) for v in VERDICTS}
    gas = {s: counts.get(s, 0) for s in GAS_SCREEN}
    unknown = set(counts) - set(VERDICTS) - set(GAS_SCREEN) - {NOT_DISPATCHED}
    if unknown:
        raise ValueError("unrecognised verdicts in the store: %s" % sorted(unknown))
    out = {
        "view": view,
        "total": len(local),
        "reached": reached,
        "gas_screen": gas,
        "gas_screen_total": sum(gas.values()),
        "not_dispatched": counts.get(NOT_DISPATCHED, 0),
        "studies": len({r["study"] for r in local}),
        "sweeps": len({r["sweep"] for r in local}),
    }
    out["never_reached"] = out["gas_screen_total"] + out["not_dispatched"]
    out["non_supported"] = out["total"] - reached["supported"]
    return out


def by_study(records, view="candidate"):
    key = "verdict" if view == "candidate" else "record_verdict"
    rows = collections.OrderedDict()
    for r in records:
        if r["store"] != "local":
            continue
        rows.setdefault(r["study"], collections.Counter())[r[key]] += 1
    return sorted(rows.items(), key=lambda kv: -sum(kv[1].values()))


def refused_checks(records, view="candidate"):
    """Named checks on every record the decision rule did not return as supported."""
    key = "verdict" if view == "candidate" else "record_verdict"
    firings = collections.defaultdict(collections.Counter)
    studies = collections.defaultdict(set)
    with_check = 0
    refused = 0
    oos_by_study = collections.Counter()
    for r in records:
        if r["store"] != "local":
            continue
        v = r[key]
        if v not in ("out_of_scope", "inconclusive", "contradicted", "budget_exceeded"):
            continue
        refused += 1
        if v == "out_of_scope":
            oos_by_study[r["study"]] += 1
        names = r.get("failed_checks") or []
        if names:
            with_check += 1
        for name in names:
            firings[name][v] += 1
            studies[name].add(r["study"])
    ranked = sorted(firings.items(), key=lambda kv: (-sum(kv[1].values()), kv[0]))
    return {
        "refused_records": refused,
        "refused_records_with_named_check": with_check,
        "check_firings": sum(sum(c.values()) for c in firings.values()),
        "distinct_checks": len(firings),
        "checks": [{"name": n, "by_verdict": dict(c), "total": sum(c.values()),
                    "studies": sorted(studies[n])} for n, c in ranked],
        "out_of_scope_by_study": dict(oos_by_study.most_common()),
    }


def gpu_summary(records):
    gpu = [r for r in records if r["store"] == "gpu"]
    status = collections.Counter()
    failed = collections.Counter()
    for r in gpu:
        for c in r.get("checks") or []:
            status[c["status"]] += 1
            if c["status"] == "failed":
                failed[c["name"]] += 1
    by_job = collections.Counter(r["gpu_job"] for r in gpu)
    by_study = collections.Counter(r["study"] for r in gpu)
    return {
        "records": len(gpu),
        "by_job": dict(sorted(by_job.items())),
        "by_study": dict(by_study.most_common()),
        "verdicts": dict(collections.Counter(r["verdict"] for r in gpu)),
        "check_evaluations": sum(status.values()),
        "checks_by_status": dict(status),
        "distinct_failed_checks": len(failed),
        "failed_checks": dict(failed.most_common()),
    }


def summary(records, view="candidate"):
    lc = local_census(records, view)
    rc = refused_checks(records, view)
    gs = gpu_summary(records)
    got = {
        "local.total": lc["total"],
        "local.never_reached": lc["never_reached"],
        "local.gas_screen": lc["gas_screen_total"],
        "local.not_dispatched": lc["not_dispatched"],
        "local.studies": lc["studies"],
        "local.sweeps": lc["sweeps"],
        "local.refused_records": rc["refused_records"],
        "local.check_firings": rc["check_firings"],
        "local.distinct_checks": rc["distinct_checks"],
        "gpu.records": gs["records"],
        "gpu.check_evaluations": gs["check_evaluations"],
        "gpu.distinct_failed_checks": gs["distinct_failed_checks"],
        "gpu.failed.the_scan_bracketed_its_minimum":
            gs["failed_checks"].get("the_scan_bracketed_its_minimum", 0),
    }
    for v in VERDICTS:
        got["local." + v] = lc["reached"][v]
    for s, n in rc["out_of_scope_by_study"].items():
        got["local.out_of_scope." + s] = n
    for s in ("passed", "failed", "not_applicable", "warning"):
        got["gpu.checks." + s] = gs["checks_by_status"].get(s, 0)
    comparison = [{"quantity": k, "paper": PUBLISHED[k], "records": got.get(k),
                   "match": got.get(k) == PUBLISHED[k]} for k in PUBLISHED]
    return {"local": lc, "by_study": [{"study": s, **dict(c)} for s, c in
                                      by_study(records, view)],
            "refusals": rc, "gpu": gs, "comparison": comparison}


def _fmt(n):
    return format(n, ",")


def report(s):
    lc, rc, gs = s["local"], s["refusals"], s["gpu"]
    p = print
    p("LOCAL SWEEP STORE  (%s view)" % lc["view"])
    p("  records %s over %d studies and %d sweeps" % (_fmt(lc["total"]), lc["studies"],
                                                       lc["sweeps"]))
    for v in reversed(VERDICTS):
        n = lc["reached"][v]
        p("  %-16s %7s  %6.2f %%" % (v, _fmt(n), 100.0 * n / lc["total"]))
    p("  never reached the decision rule: %s  (gas screen %s: %s; not_dispatched %s)"
      % (_fmt(lc["never_reached"]), _fmt(lc["gas_screen_total"]),
         ", ".join("%s %d" % kv for kv in lc["gas_screen"].items()),
         _fmt(lc["not_dispatched"])))
    p("  not supported: %s (%.1f %%)" % (_fmt(lc["non_supported"]),
                                        100.0 * lc["non_supported"] / lc["total"]))
    p("")
    p("BY STUDY")
    cols = ["supported", "out_of_scope", "inconclusive", "contradicted"]
    p("  %-38s %7s %9s %8s %8s %8s  %s" % ("study", "records", "supported", "oos",
                                           "inconcl", "contra", "other"))
    for row in s["by_study"]:
        n = sum(v for k, v in row.items() if k != "study")
        other = ", ".join("%s %d" % (k, v) for k, v in row.items()
                          if k not in cols and k != "study")
        p("  %-38s %7s %9s %8s %8s %8s  %s" % (
            row["study"], _fmt(n), *(_fmt(row.get(c, 0)) for c in cols), other or "-"))
    p("")
    p("NAMED CHECKS ON REFUSED RECORDS")
    p("  %s refused records, %s carry at least one named check; %s firings over %d checks"
      % (_fmt(rc["refused_records"]), _fmt(rc["refused_records_with_named_check"]),
         _fmt(rc["check_firings"]), rc["distinct_checks"]))
    for c in rc["checks"]:
        p("  %5d  %-62s %s" % (c["total"], c["name"],
                               " + ".join("%d %s" % (n, v) for v, n in
                                          sorted(c["by_verdict"].items(),
                                                 key=lambda kv: -kv[1]))))
    p("  out_of_scope by study: %s" % ", ".join("%s %d" % kv for kv in
                                               rc["out_of_scope_by_study"].items()))
    p("")
    p("GPU STORE")
    p("  records %s; by job: %s" % (_fmt(gs["records"]), ", ".join(
        "%s %d" % kv for kv in gs["by_job"].items())))
    p("  check evaluations %s: %s" % (_fmt(gs["check_evaluations"]), ", ".join(
        "%s %s" % (k, _fmt(v)) for k, v in sorted(gs["checks_by_status"].items(),
                                                  key=lambda kv: -kv[1]))))
    top = next(iter(gs["failed_checks"].items()), ("-", 0))
    p("  %d distinct checks failed; most frequent %s (%s)" % (
        gs["distinct_failed_checks"], top[0], _fmt(top[1])))
    p("")
    p("COMPARISON WITH THE PAPER")
    for row in s["comparison"]:
        p("  %-52s paper %8s   records %8s   %s" % (
            row["quantity"], _fmt(row["paper"]),
            "-" if row["records"] is None else _fmt(row["records"]),
            "match" if row["match"] else "differs"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--records", default=DEFAULT_RECORDS)
    ap.add_argument("--view", choices=("candidate", "record"), default="candidate")
    ap.add_argument("--json", action="store_true", help="print the summary as JSON")
    args = ap.parse_args(argv)
    s = summary(load(args.records), args.view)
    if args.json:
        json.dump(s, sys.stdout, indent=1)
        sys.stdout.write("\n")
    else:
        report(s)


if __name__ == "__main__":
    main()
