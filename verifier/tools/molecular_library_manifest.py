#!/usr/bin/env python
"""Build every entry in the shared molecular library and record what fails, and why.

WHY THIS EXISTS
---------------
The library went from twenty entries to forty-four thousand. At twenty, a candidate that
could not be constructed was found by trying it. At forty-four thousand that is a campaign
that dies halfway through on a molecule nobody looked at, and the two defects this lane has
already hit -- neutral guests raising StopIteration, boron having no MMFF parameters --
were both of exactly that shape. So the whole shelf is built once, offline, and the codes
that fail are written down where a planner can read them before it commits compute.

WHAT IT DOES
------------
Every analyte code is built against receptor 0 at pose 0, and every receptor code against
analyte 0 at pose 0, through `_complex_library.build_complex_content`. That function raises
`SystemExit` for some failures, so every exception is caught as `BaseException`. The result
is `workers/_complex_library_build_manifest.json`, which the library loads at import so a
recorded failure is refused up front with its reason instead of several seconds deep in
RDKit.

    python tools/molecular_library_manifest.py                  # full pass, all cores
    python tools/molecular_library_manifest.py --limit 500      # smoke test
    python tools/molecular_library_manifest.py --check          # exit 1 if stale
    python tools/molecular_library_manifest.py --verify-builtins  # the 144 pinned geometries

Needs an interpreter with rdkit, ase and numpy ($PHYSROUTE_UMA_PYTHON).
"""

from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import os
import signal
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LANE = os.path.dirname(HERE)
WORKERS = os.path.join(LANE, "workers")
MANIFEST = os.path.join(WORKERS, "_complex_library_build_manifest.json")

# The reference partners. Receptor 0 is guanidinium and analyte 0 is PFOA: both are
# built-in, both are known good, so a failure is attributable to the code under test.
REFERENCE_RECEPTOR = 0
REFERENCE_ANALYTE = 0

# Failure text -> category. Ordered, first match wins. The categories are the taxonomy the
# report is written in, so they are deliberately about causes rather than about messages.
TAXONOMY = (
    ("RDKit could not parse", "smiles_unparseable",
     "RDKit rejects the SMILES outright"),
    ("embedding failed", "embedding_failed",
     "distance geometry could not produce a 3D conformer"),
    ("Bad Conformer Id", "embedding_failed",
     "distance geometry produced no conformer"),
    ("no hydrogen that can be pointed", "no_donor_hydrogen",
     "receptor has neither a polar hydrogen nor a C-H on a charged atom"),
    ("no heavy atom to place", "no_heavy_atom",
     "the analyte is a bare proton or otherwise has no heavy atom"),
    ("formal charge does not match", "charge_mismatch",
     "the SMILES embeds at a different formal charge than the library declares"),
    ("interfragment clash", "pose_clash",
     "the constructed pose puts the fragments closer than 0.75 A"),
    ("KekulizeException", "kekulisation_failed",
     "RDKit cannot kekulise the aromatic system"),
    ("Explicit valence", "valence_error",
     "an atom carries more bonds than its valence allows"),
    ("exceeded the", "build_timeout",
     "construction did not finish inside the per-entry time budget"),
)

# Distance geometry on a large flexible molecule has no bound on how long it can take, and
# a pass over tens of thousands of entries WILL find one that does not come back. An entry
# that takes minutes to construct is unusable in a campaign for the same reason as one that
# raises, so it is timed out and recorded rather than allowed to stall the pass -- which is
# exactly what the first full run did, sitting at zero CPU with no output.
DEFAULT_TIMEOUT_S = 30


# The 144 built-in geometries -- 6 receptors x 8 analytes x 3 poses -- are hash-pinned into
# nine studies' retained records. Widening the library must not move one of them by a
# floating-point bit. This digest is over the sorted list of "receptor-analyte-pose:sha256"
# lines, each hash taken over json.dumps(content, sort_keys=True, separators=(",", ":")).
# It was measured before the shelf existed and must not change when the shelf grows.
BUILTIN_GEOMETRY_DIGEST = (
    "ae1adc08b704ba15947ecd9add67c28eff392cfce9bad15afc0bec89baf127a9")


def builtin_geometry_digest() -> tuple[str, dict]:
    import hashlib

    sys.path.insert(0, WORKERS)
    os.environ["PHYSROUTE_LIBRARY_MANIFEST"] = "off"
    import _complex_library as lib

    lines = []
    per_pair = {}
    for receptor in sorted(lib.BUILTIN_RECEPTOR_CODES):
        for analyte in sorted(lib.BUILTIN_ANALYTE_CODES):
            for pose in (0, 1, 2):
                content = lib.build_complex_content(receptor, analyte, pose)
                blob = json.dumps(content, sort_keys=True, separators=(",", ":"))
                digest = hashlib.sha256(blob.encode()).hexdigest()
                key = f"{receptor}-{analyte}-{pose}"
                per_pair[key] = digest
                lines.append(f"{key}:{digest}")
    combined = hashlib.sha256("\n".join(sorted(lines)).encode()).hexdigest()
    return combined, per_pair


def classify(text: str) -> tuple[str, str]:
    for needle, category, explanation in TAXONOMY:
        if needle.lower() in text.lower():
            return category, explanation
    return "other", "uncategorised construction failure"


_TIMEOUT_S = DEFAULT_TIMEOUT_S


def _alarm(signum, frame):
    raise TimeoutError(f"construction exceeded the {_TIMEOUT_S} s per-entry budget")


def _init(timeout: int) -> None:
    """Each worker imports the library with the manifest lookup disabled.

    Otherwise a stale manifest would be the thing under test: an entry recorded as broken
    last time would be refused up front and recorded as broken again forever.
    """
    os.environ["PHYSROUTE_LIBRARY_MANIFEST"] = "off"
    sys.path.insert(0, WORKERS)
    global _lib, _TIMEOUT_S                                           # noqa: PLW0603
    _TIMEOUT_S = timeout
    import _complex_library as _lib                                   # noqa: PLW0603
    from rdkit import RDLogger
    RDLogger.DisableLog("rdApp.*")
    signal.signal(signal.SIGALRM, _alarm)


def _build(task):
    role, code = task
    receptor, analyte = ((code, REFERENCE_ANALYTE) if role == "receptors"
                         else (REFERENCE_RECEPTOR, code))
    table = _lib.RECEPTORS if role == "receptors" else _lib.ANALYTES
    name = table[code]["name"]
    signal.alarm(_TIMEOUT_S)
    try:
        content = _lib.build_complex_content(receptor, analyte, 0)
    except BaseException as exc:                                      # noqa: BLE001
        text = f"{type(exc).__name__}: {exc}"
        category, _ = classify(text)
        return role, code, name, category, text[:300]
    finally:
        signal.alarm(0)
    if not content["symbols"]:
        return role, code, name, "empty_geometry", "built an empty atom list"
    return role, code, name, None, None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--limit", type=int, default=0,
                        help="build only the first N analytes (a smoke test)")
    parser.add_argument("--processes", type=int, default=0,
                        help="worker processes; 0 means one per core")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_S,
                        help="seconds allowed per entry before it is recorded as a "
                             "build_timeout")
    parser.add_argument("--check", action="store_true",
                        help="do not write; exit 1 if the manifest is missing or its "
                             "entry count disagrees with the library")
    parser.add_argument("--verify-builtins", action="store_true",
                        help="rebuild the 144 pinned built-in geometries and compare their "
                             "combined digest against the value in this file")
    parser.add_argument("--out", default=MANIFEST)
    args = parser.parse_args(argv)

    if args.verify_builtins:
        combined, per_pair = builtin_geometry_digest()
        ok = combined == BUILTIN_GEOMETRY_DIGEST
        print(json.dumps({"geometries": len(per_pair), "digest": combined,
                          "expected": BUILTIN_GEOMETRY_DIGEST,
                          "byte_identical": ok}, indent=1))
        return 0 if ok else 1

    sys.path.insert(0, WORKERS)
    os.environ["PHYSROUTE_LIBRARY_MANIFEST"] = "off"
    import _complex_library as lib

    if args.check:
        if not os.path.exists(args.out):
            print(f"no manifest at {args.out}; run this tool without --check")
            return 1
        with open(args.out, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
        covered = payload.get("summary", {}).get("analytes_tested", 0)
        if covered != len(lib.ANALYTES):
            print(f"manifest covers {covered} analytes, the library carries "
                  f"{len(lib.ANALYTES)}; re-run this tool")
            return 1
        print(f"manifest is current: {covered} analytes, "
              f"{payload['summary'].get('pass_rate')} pass rate")
        return 0

    analytes = sorted(lib.ANALYTES)
    if args.limit:
        analytes = analytes[:args.limit]
    tasks = ([("receptors", code) for code in sorted(lib.RECEPTORS)]
             + [("analytes", code) for code in analytes])

    processes = args.processes or (os.cpu_count() or 4)
    started = time.time()
    failures = {"receptors": {}, "analytes": {}}
    tested = {"receptors": 0, "analytes": 0}
    taxonomy = {}
    done = 0
    # maxtasksperchild recycles workers: each one holds the whole merged library plus an
    # RDKit heap, and 44k builds in one long-lived process is how a pass turns into swap.
    with mp.Pool(processes, initializer=_init, initargs=(args.timeout,),
                 maxtasksperchild=500) as pool:
        for role, code, name, category, detail in pool.imap_unordered(
                _build, tasks, chunksize=16):
            tested[role] += 1
            done += 1
            if category is not None:
                failures[role][str(code)] = {"name": name, "category": category,
                                             "detail": detail}
                taxonomy[category] = taxonomy.get(category, 0) + 1
            if done % 2000 == 0:
                rate = done / max(time.time() - started, 1e-9)
                print(f"  {done}/{len(tasks)}  {rate:.0f}/s  "
                      f"{sum(len(v) for v in failures.values())} failures", flush=True)

    elapsed = time.time() - started
    total = tested["receptors"] + tested["analytes"]
    failed = len(failures["receptors"]) + len(failures["analytes"])
    passed = total - failed
    summary = {
        "receptors_tested": tested["receptors"],
        "analytes_tested": tested["analytes"],
        "entries_tested": total,
        "entries_built": passed,
        "entries_failed": failed,
        "pass_rate": round(passed / total, 6) if total else None,
        "failure_taxonomy": dict(sorted(taxonomy.items(), key=lambda kv: -kv[1])),
        "wall_seconds": round(elapsed, 1),
        "processes": processes,
    }
    payload = {
        "schema": "physroute.molecular_library_build_manifest.v1",
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "reference_pair": {"receptor_code": REFERENCE_RECEPTOR,
                           "analyte_code": REFERENCE_ANALYTE, "pose_code": 0},
        "summary": summary,
        "taxonomy_explanations": {c: e for _, c, e in TAXONOMY},
        "receptor_failures": dict(sorted(failures["receptors"].items(),
                                         key=lambda kv: int(kv[0]))),
        "analyte_failures": dict(sorted(failures["analytes"].items(),
                                        key=lambda kv: int(kv[0]))),
    }
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=1, sort_keys=False)
        handle.write("\n")
    print(json.dumps(summary, indent=2))
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
