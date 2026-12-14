#!/usr/bin/env python3
"""The data loader for Figure 3. Every number the figure draws is read here.

Panels (a) and (b): the verdict census and the named checks, recomputed from
``../sweeps/records.jsonl.gz`` with the functions of ``../sweeps/census.py``.

Panel (c): ``data/fig3_inputs.json``, which carries the 49 registered engines grouped into
nine presentation physics domains, the 38 registered studies grouped into nine application
families, and the 1,230 engine-study coverage records of the verifier portfolio report.

Panel (d): the hydrogen-crossover interval case in ``data/fig3_inputs.json``.

Import it and read the module-level names. It refuses to load if a source is missing or a
cross-check fails.
"""
from __future__ import annotations

import collections
import importlib.util
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
P_INPUTS = os.path.join(HERE, "data", "fig3_inputs.json")
P_CENSUS = os.path.join(REPO, "sweeps", "census.py")
P_RECORDS = os.environ.get("ARC_SWEEP_RECORDS",
                           os.path.join(REPO, "sweeps", "records.jsonl.gz"))

for _p in (P_INPUTS, P_CENSUS, P_RECORDS):
    if not os.path.exists(_p):
        raise SystemExit("radialdata: source not found: %s" % os.path.relpath(_p, REPO))

_spec = importlib.util.spec_from_file_location("arc_sweep_census", P_CENSUS)
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)

# ---------------------------------------------------------------------------
# (a) the verdict census, and (b) the named checks
# ---------------------------------------------------------------------------
_RECORDS = C.load(P_RECORDS)
_LOCAL = C.local_census(_RECORDS)
_REFUSED = C.refused_checks(_RECORDS)

TOTAL = _LOCAL["total"]
VERDICTS = {v: _LOCAL["reached"][v] for v in
            ("supported", "out_of_scope", "inconclusive", "contradicted", "budget_exceeded")}
REACHED = sum(VERDICTS.values())
PRESCREEN = _LOCAL["gas_screen_total"]
NOT_DISPATCHED = _LOCAL["not_dispatched"]
UNREACHED = PRESCREEN + NOT_DISPATCHED
assert REACHED + UNREACHED == TOTAL, "census must close on the record total"

#: decide_verdict(checks), in the order its exits are applied
EXITS = [
    ("out_of_scope",    [("1", "envelope check failed")]),
    ("budget_exceeded", [("2", "clock exhausted")]),
    ("inconclusive",    [("3", "no usable result"),
                         ("5", "numerical check failed"),
                         ("6", "no check passed at all")]),
    ("contradicted",    [("4", "physical check failed")]),
    ("supported",       [("7", "otherwise")]),
]

OOS_BY_STUDY = sorted(_REFUSED["out_of_scope_by_study"].items(), key=lambda kv: -kv[1])
assert sum(n for _, n in OOS_BY_STUDY) == VERDICTS["out_of_scope"]
BOUNDARY = OOS_BY_STUDY[0][1] + OOS_BY_STUDY[1][1]

#: the ten checks with the most firings, then the rest folded into one row
N_NAMED = 10
_CHECKS = _REFUSED["checks"]
CHECK_ROWS = [(c["name"], dict(c["by_verdict"])) for c in _CHECKS[:N_NAMED]]
_tail = collections.Counter()
for _c in _CHECKS[N_NAMED:]:
    _tail.update(_c["by_verdict"])
CHECK_TAIL = ("%d further named checks" % len(_CHECKS[N_NAMED:]), dict(_tail))

# ---------------------------------------------------------------------------
# (c) the coverage web
# ---------------------------------------------------------------------------
with open(P_INPUTS, encoding="utf-8") as _fh:
    _I = json.load(_fh)

DOMAINS = [(d["name"], list(d["engines"])) for d in _I["domains"]]
ENGINE_ORDER = [e for _, ids in DOMAINS for e in ids]
DOMAIN_OF = {e: d for d, ids in DOMAINS for e in ids}
N_ENGINE = len(ENGINE_ORDER)
N_DOMAIN = len(DOMAINS)
assert len(set(ENGINE_ORDER)) == N_ENGINE, "the domains must partition the engines"

STUDY_ORDER = list(_I["studies"])
N_STUDY = len(STUDY_ORDER)
FAMILIES = [(f["name"], list(f["studies"])) for f in _I["families"]]
FAMILY_OF = {s: n for n, ids in FAMILIES for s in ids}
N_FAMILY = len(FAMILIES)
assert sorted(FAMILY_OF) == sorted(STUDY_ORDER), "the families must partition the studies"

PAIR = collections.Counter()
PAIR_ROLE = collections.defaultdict(collections.Counter)
for _c in _I["coverage"]:
    assert _c["engine"] in DOMAIN_OF and _c["study"] in FAMILY_OF, _c
    PAIR[(_c["engine"], _c["study"])] += _c["records"]
    PAIR_ROLE[(_c["engine"], _c["study"])].update(_c["roles"])
N_RECORD = sum(PAIR.values())
N_PAIR = len(PAIR)

RECORDS_PER_STUDY = collections.Counter()
for (_e, _s), _n in PAIR.items():
    RECORDS_PER_STUDY[_s] += _n
COVERED_STUDIES = sorted(RECORDS_PER_STUDY)
NO_COVERAGE = sorted(set(STUDY_ORDER) - set(COVERED_STUDIES))
ABSTENTIONS = sorted(_I["conditional_abstentions"])
NEG_CONTROL = sorted(_I["negative_controls"])
assert NO_COVERAGE == sorted(ABSTENTIONS + NEG_CONTROL), NO_COVERAGE

# ---------------------------------------------------------------------------
# (d) the interval case: PEM water-electrolyzer anode hydrogen crossover
# ---------------------------------------------------------------------------
_IC = _I["interval_case"]
H2_CEILING = _IC["ceiling"]                                   # vol %
H2_4TO1 = _IC["refused_central"]                              # vol %
H2_HALFWIDTH_PCT = _IC["refused_half_width_percent_of_ceiling"]
H2_2TO1 = _IC["certified"]                                    # vol %


if __name__ == "__main__":
    print("census: %d records, %s, never reached %d (gas screen %d, not_dispatched %d)"
          % (TOTAL, VERDICTS, UNREACHED, PRESCREEN, NOT_DISPATCHED))
    print("out_of_scope by study: %s" % OOS_BY_STUDY)
    print("named checks: %d shown, tail %s" % (len(CHECK_ROWS), CHECK_TAIL))
    print("engines %d over %d domains; studies %d over %d families"
          % (N_ENGINE, N_DOMAIN, N_STUDY, N_FAMILY))
    print("coverage: %d records over %d engine-study pairs; no coverage: %s"
          % (N_RECORD, N_PAIR, ", ".join(NO_COVERAGE)))
