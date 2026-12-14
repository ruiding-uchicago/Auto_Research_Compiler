#!/usr/bin/env python3
"""Candidate-lane self test: contract shape, envelope semantics, and reproduction
of a value the accepted verifier set already produced.

Runs every engine once on its defaults, then exercises the abstention paths.
No accepted workspace is written to.
"""

from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path

LANE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LANE / "src"))

from engines import ENGINES, engine_ids  # noqa: E402
from lane import save as archive_record  # noqa: E402

FAILURES: list[str] = []
LANE_CACHE: dict[tuple[str, ...], dict] = {}


def _source_build_id() -> str:
    digest = hashlib.sha256()
    paths = []
    for directory, pattern in (
        ("src", "*.py"), ("workers", "*.py"), ("router", "*.py"),
        ("physlite", "*.py"), ("tests", "*.py"), ("tools", "*.py"),
        ("schemas", "*.json"),
    ):
        paths += sorted((LANE / directory).glob(pattern))
    for path in paths:
        digest.update(str(path.relative_to(LANE)).encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()[:12]


TEST_BUILD_ID = _source_build_id()


def build_run_id(base: str) -> str:
    """Stamp a run id with the source build hash.

    NOT named `test_*`: pytest collects anything with that prefix, and a helper taking a
    required argument then errors as a test whose fixture cannot be resolved. This file is
    written to be run directly, but it also sits under tests/ where pytest sweeps it up.
    """
    return f"{base}_{TEST_BUILD_ID}"


def _rewrite_run_id(args: tuple[str, ...]) -> tuple[tuple[str, ...], str | None]:
    rewritten = list(args)
    run_id = None
    if "--run-id" in rewritten:
        index = rewritten.index("--run-id") + 1
        run_id = build_run_id(rewritten[index])
        rewritten[index] = run_id
    return tuple(rewritten), run_id


def _scientific_key(args: tuple[str, ...]) -> tuple[str, ...]:
    values = list(args)
    if "--run-id" in values:
        index = values.index("--run-id")
        del values[index:index + 2]
    return tuple(values)


def lane(*args, params=None, fresh: bool = False):
    rewritten, run_id = _rewrite_run_id(tuple(args))
    key = _scientific_key(rewritten)
    if not fresh and key in LANE_CACHE:
        record = copy.deepcopy(LANE_CACHE[key])
        if run_id is not None:
            archive_record(record, run_id)
        return record
    cmd = [sys.executable, "-B", str(LANE / "src" / "lane.py"), *rewritten]
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(LANE))
    if not proc.stdout.strip():
        raise RuntimeError(f"no output from {' '.join(args)}: {proc.stderr[-400:]}")
    record = json.loads(proc.stdout)
    LANE_CACHE[key] = copy.deepcopy(record)
    return record


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"[{'ok  ' if ok else 'FAIL'}] {name}" + (f"  — {detail}" if detail and not ok else ""))
    if not ok:
        FAILURES.append(name)


def required_shape(rec: dict) -> bool:
    top = {"contract", "engine", "request", "verdict", "verdict_reason", "observable",
           "gates", "gate_summary", "model_validity", "recommended_next_action",
           "result_sha256", "request_sha256"}
    if not top.issubset(rec):
        return False
    if rec.get("contract") != "physroute.candidate_result.v2":
        return False
    semantic_fields = {
        "quantity_id", "definition", "basis", "normalization",
        "thermodynamic_level", "state_variables", "context_requirements",
        "unit", "provenance",
    }
    for obs in all_observables(rec):
        if not {"name", "value", "unit", "uncertainty", "semantic"}.issubset(obs):
            return False
        if "kind" not in obs["uncertainty"]:
            return False
        if not semantic_fields.issubset(obs["semantic"]):
            return False
    return True


def all_observables(rec: dict) -> list[dict]:
    values = [rec.get("observable") or {}]
    values.extend(rec.get("secondary_observables") or [])
    return values


def dependency_engine_ids() -> set[str]:
    """Engines whose scientifically valid default requires upstream evidence."""
    return {
        engine_id for engine_id, spec in ENGINES.items()
        if spec.get("required_input_artifacts")
        or spec.get("required_handoff_parameters")
    }


def physlite_unit_coverage() -> None:
    """Every unit any engine declares must be parseable by the Tier -1 screen.

    PhysLite skips a quantity whose unit it cannot read. That is the right behaviour --
    an unknown symbol is ignorance, not a contradiction -- but it is also a silent
    false-negative channel: a typo in one unit string would quietly remove that quantity
    from every hard-law check for ever. This closes it at the only place it can be
    closed, which is here rather than inside PhysLite.
    """
    sys.path.insert(0, str(LANE / "physlite"))
    import physlite

    for eid, spec in ENGINES.items():
        for name, tup in spec["params"].items():
            unit = tup[0]
            try:
                physlite.parse_unit(unit)
                ok, why = True, ""
            except physlite.UnitError as exc:
                ok, why = False, str(exc)
            check(f"{eid}: PhysLite can read the unit of {name}", ok,
                  f"unit {unit!r}: {why}")

    # A law that never fires is decoration. The unit-coverage checks above prove PhysLite
    # can PARSE what the engines emit; they say nothing about whether it can RESOLVE the
    # quantity, and for a long time it could not: exactly one of twenty-five laws had ever
    # been evaluated on a real result, while `admissible` was being read as support.
    from physlite import screen as _screen
    impossible = _screen({"effective_diffusivity_m2_per_s": [5e-5, "m^2/s"],
                          "molecular_diffusivity": [2e-5, "m^2/s"],
                          "porosity": [0.4, "-"]})
    check("an effective diffusivity above the molecular one is refuted, not admitted",
          impossible["verdict"] == "refuted" and impossible["laws_applied"] >= 1,
          f"{impossible['verdict']}, laws={impossible['laws_applied']}")
    fired = 0
    for eid in engine_ids():
        if eid in dependency_engine_ids():
            continue
        rec = lane("run", "--engine", eid, "--run-id", "selftest_laws")
        fired += ((rec.get("diagnostics") or {}).get("physlite") or {}).get("laws_applied", 0)
    check("the Tier -1 laws fire on real engine output, not only on synthetic probes",
          fired >= 4,
          f"{fired} law evaluations across {len(ENGINES)} engines on their declared defaults. "
          f"Most engines publish no pair of quantities any law relates, which is honest; "
          f"zero would mean the screen is decoration")

    print("== the Tier -1 screen reads every observable an engine actually emits ==")
    for eid in engine_ids():
        rec = lane("run", "--engine", eid, "--run-id", "selftest_units")
        if eid in dependency_engine_ids():
            check(f"{eid}: missing upstream evidence abstains before PhysLite",
                  rec["verdict"] == "out_of_scope"
                  and rec.get("diagnostics", {}).get("solver_invoked") is False,
                  rec["verdict"])
            continue
        unparsed = []
        for record in all_observables(rec):
            unit = record.get("unit")
            if unit is None:
                continue
            try:
                physlite.parse_unit(unit)
            except physlite.UnitError as exc:
                unparsed.append(f"{record.get('name')} [{unit}]: {exc}")
        check(f"{eid}: every emitted unit parses", not unparsed, "; ".join(unparsed)[:200])
        screen = (rec.get("diagnostics") or {}).get("physlite") or {}
        # `implausible` is allowed: it means a bound with documented exceptions was
        # crossed, which is a flag for a human, not a contradiction. cantera's defaults
        # legitimately produce one -- the feed lies past equilibrium, so the reaction runs
        # backward and the conversion is negative. What must never happen on a declared
        # default is a REFUTATION.
        check(f"{eid}: the Tier -1 screen did not refute the default answer",
              screen.get("verdict") in ("admissible", "insufficient_input", "implausible"),
              f"{screen.get('verdict')}: {screen.get('refuted_by')}")
        if screen.get("verdict") == "implausible":
            check(f"{eid}: an implausible default is graded warning, never failed",
                  not any(g["name"].startswith("physlite") and g["status"] == "failed"
                          for g in rec["gates"]),
                  str([g["name"] for g in rec["gates"]
                       if g["name"].startswith("physlite") and g["status"] == "failed"]))


def schema_conformance() -> None:
    """Every record must validate against the contract this repo publishes.

    Three additions drifted past the schema in one round -- `sensitivity_interval`,
    `warning`, and `hash_excludes` -- and every record the lane emitted failed validation
    while nothing noticed, because nothing validated. This is that check.
    """
    schema = json.loads((LANE / "schemas" / "candidate_result.schema.json")
                        .read_text(encoding="utf-8"))

    validate = None
    try:
        import jsonschema

        def validate(record):
            errors = sorted(jsonschema.Draft202012Validator(schema).iter_errors(record),
                            key=lambda error: list(error.path))
            return [f"{list(error.path)}: {error.message}" for error in errors]
    except ImportError:
        script = (
            "import json,sys,jsonschema; "
            "s=json.load(open(sys.argv[1],encoding='utf-8')); d=json.load(sys.stdin); "
            "e=sorted(jsonschema.Draft202012Validator(s).iter_errors(d),"
            "key=lambda x:list(x.path)); "
            "print(json.dumps([f'{list(x.path)}: {x.message}' for x in e]))"
        )
        candidates = list(dict.fromkeys(
            [sys.executable] + [str(spec["interpreter"]) for spec in ENGINES.values()]
        ))
        validator_python = None
        for candidate in candidates:
            # An interpreter that is not installed on this machine is skipped, not fatal.
            try:
                probe = subprocess.run(
                    [candidate, "-B", "-c", "import jsonschema"],
                    capture_output=True, text=True,
                )
            except OSError:
                continue
            if probe.returncode == 0:
                validator_python = candidate
                break
        if validator_python is not None:
            schema_path = str(LANE / "schemas" / "candidate_result.schema.json")

            def validate(record):
                proc = subprocess.run(
                    [validator_python, "-B", "-c", script, schema_path],
                    input=json.dumps(record), capture_output=True, text=True,
                )
                if proc.returncode != 0:
                    return [f"validator process failed: {proc.stderr[-300:]}"]
                return json.loads(proc.stdout)

    check("a JSON-schema validator is available", validate is not None,
          "no lane interpreter can import jsonschema")
    if validate is None:
        return
    for eid in engine_ids():
        rec = lane("run", "--engine", eid, "--run-id", "selftest_schema")
        errors = validate(rec)
        check(f"{eid}: the record validates against the published schema", not errors,
              "; ".join(errors[:3]))
    rec = lane("run", "--engine", "pybamm_battery", "--params", '{"c_rate": 20.0}',
               "--run-id", "selftest_schema")
    errors = validate(rec)
    check("a record carrying a warning gate validates", not errors,
          "; ".join(errors[:3]))


def main() -> int:
    schema_conformance()
    physlite_unit_coverage()
    print("== every engine answers on its declared defaults ==")
    # A few engines cost more than the 900 s default worker budget on a busy machine, and
    # that is a machine fact rather than a physics one -- they now return `budget_exceeded`,
    # which would fail every check below for a reason that says nothing about the engine.
    # Buy them room here instead. Measured on a quiet machine: uma_solid_migration's default
    # LiF case is 181 s and its 215-atom rung is 1429 s.
    SLOW_ON_DEFAULTS = {"uma_solid_migration": "5400"}
    for eid in engine_ids():
        extra = (("--timeout", SLOW_ON_DEFAULTS[eid]) if eid in SLOW_ON_DEFAULTS else ())
        rec = lane("run", "--engine", eid, "--run-id", "selftest", *extra)
        check(f"{eid}: contract shape", required_shape(rec))
        if eid in dependency_engine_ids():
            check(f"{eid}: missing upstream evidence fails closed",
                  rec["verdict"] == "out_of_scope"
                  and rec.get("diagnostics", {}).get("solver_invoked") is False,
                  f"{rec['verdict']}: {rec['verdict_reason'][:160]}")
            continue
        check(f"{eid}: produced a number", rec["observable"]["value"] is not None,
              str(rec["verdict_reason"])[:160])
        check(f"{eid}: unit is declared", rec["observable"]["unit"] not in ("", "none"))
        # An engine whose observable is evaluated in closed form has no discretization
        # error to measure. Declaring `not_established` with a substantive basis is the
        # honest answer there; inventing an interval would not be.
        u = rec["observable"]["uncertainty"]
        if u["kind"] == "not_established":
            check(f"{eid}: absent uncertainty is justified, not silent",
                  len(u.get("basis", "")) > 60, u.get("basis", "")[:80])
        else:
            check(f"{eid}: uncertainty is a measured interval",
                  u.get("low") is not None and u.get("high") is not None
                  and len(u.get("basis", "")) > 30)
        check(f"{eid}: verdict is supported on defaults", rec["verdict"] == "supported",
              f"{rec['verdict']}: {rec['verdict_reason'][:160]}")

    print("\n== abstention semantics ==")
    rec = lane("run", "--engine", "cantera_kinetics", "--params",
               json.dumps({"temperature_K": 1e9}), "--run-id", "selftest")
    check("hard-domain violation abstains", rec["verdict"] == "out_of_scope", rec["verdict"])
    check("solver is not invoked when out of envelope",
          rec["diagnostics"].get("solver_invoked") is False)

    rec = lane("run", "--engine", "solcore_optics", "--params",
               json.dumps({"not_a_real_parameter": 1.0}), "--run-id", "selftest")
    check("unknown parameter is rejected", rec["verdict"] == "out_of_scope", rec["verdict"])

    rec = lane("run", "--engine", "solcore_optics", "--params",
               json.dumps({"wavelength_min_nm": 900.0, "wavelength_max_nm": 400.0}),
               "--run-id", "selftest")
    check("inverted range is rejected", rec["verdict"] == "out_of_scope", rec["verdict"])

    rec = lane("run", "--engine", "cantera_kinetics", "--params",
               json.dumps({"temperature_K": 1800.0}), "--run-id", "selftest")
    warned = [g for g in rec["gates"] if g["status"] == "warning"]
    check("soft-range violation still runs", rec["observable"]["value"] is not None)
    # The word WARNING inside a free-text detail is not a signal any consumer can act on.
    # It has to be a gate STATUS, because gate_summary is what a machine reads.
    check("soft-range violation is recorded as a warning status, not prose",
          bool(warned) and rec["gate_summary"].get("warning", 0) >= 1,
          str(rec["gate_summary"]))
    check("a soft-range violation forces escalation",
          rec["recommended_next_action"]["escalation_required"] is True,
          str(rec["recommended_next_action"]))

    print("\n== agrees with a value the accepted verifier set already produced ==")
    rec = lane("run", "--engine", "solcore_optics", "--run-id", "selftest")
    jsc = rec["observable"]["value"]
    unc = rec["observable"]["uncertainty"]
    accepted = 39.070321403571974      # Solcore -> ngspice reference run, results/summary.json
    # The lane integrates on its own non-commensurate grid, so the right claim is not
    # bit-equality with the accepted 701-point trapezoid but agreement within the
    # interval the lane itself publishes. That is a stronger test of the interval.
    check("the accepted P0 spectral Jsc lies inside the lane's published interval",
          unc.get("low") is not None and unc["low"] <= accepted <= unc["high"],
          f"{accepted!r} vs [{unc.get('low')!r}, {unc.get('high')!r}]")
    check("and agrees to better than 1e-6 relative",
          jsc is not None and abs(jsc - accepted) / accepted < 1e-6,
          f"{jsc!r} vs {accepted!r}")

    print("\n== the contradiction path has teeth ==")
    causal = lane("run", "--engine", "pyimpspec_eis", "--run-id", "selftest")
    check("a causal Randles spectrum is supported", causal["verdict"] == "supported",
          causal["verdict_reason"][:120])
    broken = lane("run", "--engine", "pyimpspec_eis", "--params",
                  json.dumps({"phase_permutation": 1}), "--run-id", "selftest")
    check("a phase-permuted non-causal spectrum is contradicted",
          broken["verdict"] == "contradicted", broken["verdict_reason"][:120])
    sec = {s["name"]: s["value"] for s in broken.get("secondary_observables", [])}
    causal_sec = {s["name"]: s["value"] for s in causal.get("secondary_observables", [])}
    check("the causality residual separates the two by >10x",
          (sec.get("kk_worst_relative_residual") or 0)
          > 10 * (causal_sec.get("kk_worst_relative_residual") or 1e-9),
          f"{causal_sec.get('kk_worst_relative_residual')} vs {sec.get('kk_worst_relative_residual')}")

    print("\n== degenerate inputs abstain instead of returning a fake number ==")
    degen = lane("run", "--engine", "openpnm_transport", "--params",
                 json.dumps({"inlet_concentration_mol_per_m3": 10.0,
                             "outlet_concentration_mol_per_m3": 10.0}), "--run-id", "selftest")
    check("zero driving force abstains", degen["verdict"] == "inconclusive", degen["verdict"])
    check("no value is invented for a degenerate input", degen["observable"]["value"] is None)

    print("\n== every saved result is strict JSON (no NaN/Infinity values) ==")
    import math as _math
    bad = []

    def _nonfinite(node):
        if isinstance(node, float):
            return not _math.isfinite(node)
        if isinstance(node, dict):
            return any(_nonfinite(v) for v in node.values())
        if isinstance(node, list):
            return any(_nonfinite(v) for v in node)
        return False

    for path in sorted((LANE / "runs" / build_run_id("selftest")).glob("*.json")):
        try:
            doc = json.loads(path.read_text(), parse_constant=lambda c: (_ for _ in ()).throw(
                ValueError(f"non-standard JSON constant {c}")))
        except ValueError as exc:
            bad.append(f"{path.name}: {exc}")
            continue
        if _nonfinite(doc):
            bad.append(f"{path.name}: non-finite value")
    check("saved results parse under strict JSON and hold no non-finite values",
          not bad, str(bad[:4]))

    print("\n== regressions for the second review round (2026-08-10) ==")

    # --- the reference gate must be capable of failing -------------------------------
    # It previously could not: widen_to() stretched the published interval to cover the
    # reference immediately before the gate asked whether the interval covered the
    # reference, so a 16.5 eV error passed a gate named "the published interval contains
    # the reference".
    sys.path.insert(0, str(LANE / "workers"))
    import _wire
    honest = {"kind": "discretization_interval", "low": 1.0, "high": 1.001,
              "half_width": 0.0005, "basis": "x" * 40}
    _wire.widen_to(honest, 2.0)
    check("widen_to preserves the pre-widening ladder",
          honest.get("ladder_low") == 1.0 and honest.get("ladder_high") == 1.001,
          str(honest))
    check("widen_to recomputes the relative half width",
          abs(honest["half_width"] - 0.5) < 1e-12,
          f"half_width={honest['half_width']}")
    verdict = _wire.reference_gate("g", honest, 2.0, "q", value=1.0)
    check("a ladder that misses its reference by 1000 half-widths fails the gate",
          verdict["status"] == "failed", verdict["detail"][:160])
    wide = {"kind": "discretization_interval", "low": -1e9, "high": 1e9,
            "half_width": 1e9, "basis": "x" * 40}
    verdict = _wire.reference_gate("g", wide, 1.0, "q", value=2.0)
    check("a diverging ladder is never a clean pass, even when it brackets",
          verdict["status"] == "warning", verdict["detail"][:160])
    for factor in (1.5, 2.0, 3.0, 4.0):
        half = 0.25 * factor
        probe = {"kind": "discretization_interval", "low": factor - half,
                 "high": factor + half, "half_width": half, "basis": "x" * 40,
                 "ladder": [{"level": "a", "value": factor - half},
                            {"level": "b", "value": factor + half}]}
        got = _wire.reference_gate("g", probe, 1.0, "q", value=factor)["status"]
        check(f"a reported value {factor}x the reference does not pass", got == "failed",
              got)
    tight = {"kind": "discretization_interval", "low": 0.999, "high": 1.001,
             "half_width": 0.001, "basis": "x" * 40}
    verdict = _wire.reference_gate("g", tight, 1.0, "q", value=1.0)
    check("a converged ladder that brackets its reference passes",
          verdict["status"] == "passed", verdict["detail"][:160])

    # The two geometries the earlier assertions did not cover. Both of this gate's
    # successive defects lived here: the ladders built by the loop above are of the form
    # [f-0.25f, f+0.25f], which never bracket the reference, so they tested the one
    # geometry in which the `brackets` escape cannot fire.
    bracketing = {"kind": "discretization_interval", "low": 0.5, "high": 1.5,
                  "half_width": 0.5, "basis": "x" * 40,
                  "ladder": [{"level": "a", "value": 0.5}, {"level": "b", "value": 1.5}]}
    verdict = _wire.reference_gate("g", bracketing, 1.0, "q", value=4.0)
    check("a ladder that brackets the reference does not pass a value four times away",
          verdict["status"] != "passed", verdict["detail"][:200])

    monotone = {"kind": "discretization_interval", "low": 1.001, "high": 1.016,
                "half_width": 0.0075, "basis": "x" * 40,
                "ladder": [{"level": "coarse", "value": 1.016},
                           {"level": "medium", "value": 1.004},
                           {"level": "fine", "value": 1.001}]}
    verdict = _wire.reference_gate("g", monotone, 1.0, "q", value=1.001)
    check("a monotone ladder whose last step predicts the residual passes",
          verdict["status"] == "passed", verdict["detail"][:200])

    # --- a refinement ladder may not swallow a diverged level ------------------------
    # A diverged rung must be dropped and NAMED, not silently swallowed: min/max over a
    # sequence containing NaN is order dependent, so it used to vanish from the published
    # interval unless it happened to come first. Raising outright was also wrong -- it
    # threw away a converged answer whenever only the coarsest rung diverged.
    survived = _wire.refinement_uncertainty([float("nan"), 5.0, 5.0],
                                            ["coarse", "medium", "fine"], "q")
    check("a diverged rung is dropped rather than poisoning the interval",
          survived["low"] == 5.0 and survived["high"] == 5.0,
          str({k: survived.get(k) for k in ("low", "high")}))
    check("the diverged rung is named in the record",
          survived.get("non_finite_levels") == ["coarse"],
          str(survived.get("non_finite_levels")))
    try:
        _wire.refinement_uncertainty([float("nan"), float("nan"), 5.0],
                                     ["a", "b", "c"], "q")
        raised = False
    except ValueError:
        raised = True
    check("a ladder with fewer than two finite levels is still fatal", raised,
          "one surviving rung is not a refinement ladder")

    # --- verdict logic fails closed --------------------------------------------------
    from contract import Gate, decide_verdict
    check("an empty gate list is inconclusive, not supported",
          decide_verdict([], engine_ok=True)[0] == "inconclusive",
          str(decide_verdict([], engine_ok=True)))
    only_skipped = [Gate("g", "physical", "not_applicable", "d")]
    check("a gate list with nothing evaluated is inconclusive",
          decide_verdict(only_skipped, engine_ok=True)[0] == "inconclusive",
          str(decide_verdict(only_skipped, engine_ok=True)))
    warned = [Gate("a", "physical", "passed", "d"),
              Gate("b", "envelope", "warning", "d")]
    v, reason = decide_verdict(warned, engine_ok=True)
    check("a soft-bound warning is reported in the verdict reason",
          v == "supported" and "extrapolated" in reason, f"{v}: {reason}")

    # --- a run outside its recommended range must be visible to a machine ------------
    r = lane("run", "--engine", "pybamm_battery", "--params", '{"c_rate": 20.0}',
             "--run-id", "selftest_warn")
    check("extrapolation appears in gate_summary, not only in prose",
          r["gate_summary"].get("warning", 0) >= 1, str(r["gate_summary"]))
    check("extrapolation forces escalation",
          r["recommended_next_action"]["escalation_required"] is True,
          str(r["recommended_next_action"]))

    # --- the record's own hash recipe must reproduce ---------------------------------
    from contract import verify
    r = lane("run", "--engine", "materials_gate", "--run-id", "selftest_hash")
    check("a saved record verifies against its own recorded hash recipe", verify(r),
          f"hash_excludes={r.get('hash_excludes')}")
    tampered = json.loads(json.dumps(r))
    tampered["verdict"] = "contradicted"
    check("tampering with a record is detected", not verify(tampered), "")
    forged = json.loads(json.dumps(r))
    forged["verdict"] = "supported"
    forged["hash_excludes"] = ["duration_seconds", "result_sha256", "hash_excludes",
                               "verdict", "verdict_reason"]
    from contract import digest, HASH_EXCLUDES
    forged["result_sha256"] = digest({k: v for k, v in forged.items()
                                      if k not in set(forged["hash_excludes"])})
    check("a record cannot widen its own hash recipe and re-stamp itself",
          not verify(forged),
          "trusting the record's declared recipe is a forgery path that needs no "
          "arithmetic")

    # a batch record must verify too: its case metadata is attached after the digest
    import subprocess as _sp
    probe = LANE / "runs" / "selftest_batch_probe.json"
    probe.parent.mkdir(parents=True, exist_ok=True)
    probe.write_text(json.dumps({"problems": [
        {"id": "probe", "title": "t", "engine": "materials_gate", "params": {}}]}),
        encoding="utf-8")
    _sp.run([sys.executable, "-B", str(LANE / "src" / "lane.py"), "batch",
             "--requests", str(probe), "--run-id", build_run_id("selftest_batch")],
            capture_output=True, text=True)
    written = sorted((LANE / "runs" / build_run_id("selftest_batch"))
                     .glob("*materials_gate*.json"))
    check("a batch produced a record", bool(written), "")
    if written:
        rec = json.loads(written[0].read_text(encoding="utf-8"))
        check("a batch record verifies against its own hash", verify(rec),
              "case metadata attached after build_result must be excluded from the digest")

    # --- engines that were wrong by a scale factor -----------------------------------
    # ruptura published RUPTURA's dimensionless time t*v/L as seconds, so every
    # breakthrough time was wrong by L/u. With no adsorption the answer must be the
    # transit time.
    r = lane("run", "--engine", "ruptura_column",
             "--params", '{"henry_coefficient_mol_per_kg_Pa": 1e-12}',
             "--run-id", "selftest_rupt")
    sec = {s["name"]: s["value"] for s in r.get("secondary_observables", [])}
    transit = sec.get("nominal_transit_time_L_over_u")
    value = r["observable"]["value"]
    check("with no adsorption the breakthrough time is the transit time",
          value is not None and transit and abs(value - transit) < 0.05 * transit,
          f"breakthrough {value} s against a transit time of {transit} s")

    # raspa3 published the per-simulation-box loading as a per-unit-cell loading, so it
    # scaled with the cube of a purely numerical convergence knob.
    # 2 vs 3 cells. Not 1, because a 1x1x1 MFI box violates the minimum-image convention
    # against a 12 A cutoff and is now refused by the registry before dispatch; not 4,
    # because 64 unit cells exceeds the worker's time budget. The 2-to-3 drift is a real
    # finite-size effect of about 3 %, far below the eightfold ratio a per-box loading
    # would show.
    small = lane("run", "--engine", "raspa3_gcmc",
                 "--params", '{"unit_cells_per_side": 2, "independent_seeds": 3}',
                 "--run-id", "selftest_raspa1")["observable"]["value"]
    large = lane("run", "--engine", "raspa3_gcmc",
                 "--params", '{"unit_cells_per_side": 3, "independent_seeds": 3}',
                 "--run-id", "selftest_raspa3")["observable"]["value"]
    check("the reported loading is intensive, not per simulation box",
          small and large and abs(large - small) < 0.5 * max(small, large),
          f"{small} molecules/uc in a 2x2x2 box against {large} in a 3x3x3 box; a "
          f"3.4-fold ratio would mean the loading is per simulation box")

    # pmutt hard-coded the rotational symmetry number, so the entropy of every symmetric
    # molecule was high by R ln(sigma). The defaults are N2, for which JANAF gives
    # S(500 K, 1 bar) = 206.739 J/(mol K).
    r = lane("run", "--engine", "pmutt_thermo", "--run-id", "selftest_pmutt")
    sec = {s["name"]: s["value"] for s in r.get("secondary_observables", [])}
    entropy = sec.get("entropy_J_per_mol_K")
    check("the default N2 entropy reproduces JANAF to better than 0.5 %",
          entropy is not None and abs(entropy - 206.739) < 1.0,
          f"S = {entropy} J/(mol K) against the JANAF 206.739")

    # pyEQL was declared physically contradicted above ~0.3 mol/L because the molar to
    # molal conversion divided by the pure-water density rather than the solvent mass.
    for concentration in (0.3, 1.0, 5.0):
        r = lane("run", "--engine", "solution_chemistry",
                 "--params", json.dumps({"concentration_mol_per_L": concentration}),
                 "--run-id", "selftest_pyeql")
        check(f"pyEQL is not accused of contradicting itself at {concentration} mol/L",
              r["verdict"] != "contradicted",
              f"{r['verdict']}: {r['verdict_reason'][:140]}")

    # grcwa reported the sum over all diffracted orders under the name of the zeroth
    # order, and its refinement ladder collapsed onto an identical discrete problem.
    r = lane("run", "--engine", "grcwa_grating", "--run-id", "selftest_grcwa")
    sec = {s["name"]: s["value"] for s in r.get("secondary_observables", [])}
    check("the zeroth order is reported separately from the summed orders",
          sec.get("total_transmittance_all_orders") is not None
          and abs(sec["total_transmittance_all_orders"]
                  - r["observable"]["value"]) > 1e-9,
          f"zeroth {r['observable']['value']} vs total "
          f"{sec.get('total_transmittance_all_orders')}")
    ladder_orders = [m.get("in_plane_orders")
                     for m in (r.get("diagnostics") or {}).get("order_ladder", [])]
    check("the refinement ladder actually refines the in-plane truncation",
          len(ladder_orders) >= 2 and ladder_orders[-1] > ladder_orders[-2],
          f"in-plane orders per rung: {ladder_orders}")

    # meep with k > 0. At the declared default k = 0.0 the buggy Medium(index=n, ...)
    # and the fixed Medium(epsilon=n^2-k^2, ...) constructions are BIT-IDENTICAL, and no
    # test anywhere ran this engine with loss -- so the largest published error in the
    # whole round, a factor of 7.6e7, had no coverage at all and could be reintroduced
    # with a green suite.
    rec = lane("run", "--engine", "meep_fdtd", "--params",
               json.dumps({"slab_refractive_index": 3.5, "slab_extinction_coefficient": 0.1,
                           "slab_thickness_um": 1.0, "wavelength_um": 1.0}),
               "--run-id", "selftest_meep_lossy")
    sec = {s["name"]: s["value"] for s in rec.get("secondary_observables", [])}
    airy = sec.get("exact_airy_transmission")
    value = rec["observable"]["value"]
    check("a lossy slab simulates the complex index that was declared",
          value is not None and airy and abs(value - airy) <= 0.05 * airy,
          f"FDTD {value} against the exact Airy transmission of n+ik, {airy}. The old "
          f"Medium(index=n, D_conductivity=...) form builds eps = n^2+2ink rather than "
          f"(n+ik)^2 and converges correctly on a different material")
    lossless = lane("run", "--engine", "meep_fdtd", "--params",
                    json.dumps({"slab_refractive_index": 3.5,
                                "slab_extinction_coefficient": 0.0,
                                "slab_thickness_um": 1.0, "wavelength_um": 1.0}),
                    "--run-id", "selftest_meep_lossless")
    lossless_airy = {s["name"]: s["value"]
                     for s in lossless.get("secondary_observables", [])}.get(
                         "exact_airy_transmission")
    check("the lossy reference is not the lossless one",
          airy and lossless_airy and abs(airy - lossless_airy) > 1e-6 * lossless_airy,
          f"k=0.1 gives {airy}, k=0 gives {lossless_airy}; if these are equal the "
          f"extinction coefficient is not reaching the material")

    print("\n== regressions for the independent reviewers' findings ==")

    # every published interval must contain the value it is attached to
    outside = []
    for eid in engine_ids():
        # Same arguments as the first pass, so the cached record is reused rather than a
        # second record with a different wall-clock budget written under the same run id.
        extra = (("--timeout", SLOW_ON_DEFAULTS[eid]) if eid in SLOW_ON_DEFAULTS else ())
        r = lane("run", "--engine", eid, "--run-id", "selftest", *extra)
        o = r["observable"]
        u = o["uncertainty"]
        if o["value"] is None or u["kind"] == "not_established":
            continue
        if u.get("low") is None or not (u["low"] <= o["value"] <= u["high"]):
            outside.append(f"{eid}: {o['value']} not in [{u.get('low')}, {u.get('high')}]")
    check("every published interval brackets its own value", not outside, str(outside[:3]))

    # a wavelength grid that cannot resolve the interference fringes must abstain
    aliased = lane("run", "--engine", "solcore_optics", "--params", json.dumps({
        "arc_thickness_nm": 0.0, "absorber_k": 1e-6, "absorber_thickness_nm": 1e7,
        "wavelength_min_nm": 1000.0, "wavelength_max_nm": 1010.0,
        "collection_efficiency": 1.0}), "--run-id", "selftest")
    check("quadrature aliasing is detected instead of reported as supported",
          aliased["verdict"] == "inconclusive", aliased["verdict"])

    # a slow reaction must not have its truncated state published as an equilibrium
    slow = lane("run", "--engine", "cantera_kinetics", "--params", json.dumps({
        "activation_energy_J_per_mol": 100000.0, "temperature_K": 400.0,
        "pre_exponential_A": 1e-3}), "--run-id", "selftest")
    check("an unfinished batch integration abstains rather than accusing the physics",
          slow["verdict"] == "inconclusive" and slow["observable"]["value"] is None,
          f"{slow['verdict']} value={slow['observable']['value']}")

    # a feed with no reactant cannot have a conversion
    nofeed = lane("run", "--engine", "cantera_kinetics", "--params",
                  json.dumps({"inlet_mole_fraction_A": 0.0}), "--run-id", "selftest")
    check("a zero-reactant feed abstains instead of returning a huge number",
          nofeed["verdict"] == "inconclusive" and nofeed["observable"]["value"] is None,
          f"{nofeed['verdict']} value={nofeed['observable']['value']}")

    # an IAST solution that violates its own defining condition must be rejected
    badiast = lane("run", "--engine", "pygaps_isotherm", "--params", json.dumps({
        "saturation_A_mol_per_kg": 20.0, "affinity_A_per_bar": 0.05,
        "saturation_B_mol_per_kg": 1.0, "affinity_B_per_bar": 20.0,
        "total_pressure_bar": 100.0, "bulk_fraction_A": 0.5}), "--run-id", "selftest")
    # The expectation changed deliberately. pyGAPS failing to converge its IAST root
    # finder is a SOLVER failure, and the contract maps that to `inconclusive`; nothing
    # about the adsorbent pair has been physically refuted. Reviewers showed the engine's
    # own spreading-pressure diagnostic is exactly right while pyGAPS's returned loadings
    # are nine orders of magnitude off, which is a numerical failure by any reading.
    check("an IAST solution with unequal spreading pressures does not claim support",
          badiast["verdict"] in ("inconclusive", "contradicted"), badiast["verdict"])

    print("\n== typed cross-engine semantics and naming honesty ==")
    pygaps = lane("run", "--engine", "pygaps_isotherm", "--run-id", "selftest")
    pygaps_secondary = {item["name"]: item for item in pygaps["secondary_observables"]}
    check("pyGAPS no longer publishes a one-state loading as working capacity",
          "working_capacity_total" not in pygaps_secondary)
    check("pyGAPS publishes an explicitly finite-pressure secant for component A",
          (pygaps_secondary.get("operating_secant_coefficient_A") or {})
          .get("semantic", {}).get("quantity_id")
          == "adsorption.operating_secant_coefficient.component_a")
    q_a = (pygaps_secondary.get("iast_loading_A") or {}).get("value")
    secant = (pygaps_secondary.get("operating_secant_coefficient_A") or {}).get("value")
    pressure = pygaps["request"]["params"]["total_pressure_bar"] * 1e5
    fraction = pygaps["request"]["params"]["bulk_fraction_A"]
    check("the finite-pressure secant equals q_A/(y_A P)",
          q_a is not None and secant is not None
          and abs(secant - q_a / (fraction * pressure))
          <= 1e-12 * max(abs(secant), 1e-30),
          f"secant={secant}, q/(yP)={q_a / (fraction * pressure) if q_a else None}")

    openpnm = lane("run", "--engine", "openpnm_transport", "--params",
                   json.dumps({"rate_constant_per_s": 20.0}), "--run-id", "selftest")
    openpnm_names = {item["name"] for item in openpnm["secondary_observables"]}
    check("the two-Dirichlet reaction ratio is not labelled as a generic pellet factor",
          "two_dirichlet_boundary_reaction_effectiveness_ratio" in openpnm_names
          and "catalytic_effectiveness_factor" not in openpnm_names)

    sys.path.insert(0, str(LANE / "router"))
    import capability
    capabilities = capability.index()
    pygaps_outputs = {item["name"] for item in capabilities["pygaps_isotherm"]["outputs"]}
    check("the router indexes secondary observables",
          "operating_secant_coefficient_A" in pygaps_outputs)
    check("continuous fractions are not described as enum codes",
          not capabilities["pygaps_isotherm"]["parameters"]["bulk_fraction_A"]["is_enum_code"]
          and not capabilities["solcore_optics"]["parameters"]["collection_efficiency"]["is_enum_code"])

    # This is the case that exposed a false physical contradiction: the old K/2K/3K probe
    # silently hit a 200k-step cap, returned two NaNs, and graded missing data as failed
    # Henry physics. It is intentionally a real, relatively heavy RUPTURA regression.
    #
    # The 900 s default worker budget is a machine fact, not a physics threshold. On a
    # busy machine this case blows it, comes back `inconclusive` with no diagnostics, and
    # used to take the whole suite down with a KeyError. Give it room, and read the probe
    # defensively so a budget miss reports as a failed check rather than a traceback.
    high_stanton = lane("run", "--engine", "ruptura_column", "--params", json.dumps({
        "axial_dispersion_m2_per_s": 0.00017,
        "column_length_m": 1.2,
        "grid_points": 40,
        "henry_coefficient_mol_per_kg_Pa": 0.00003145,
        "interstitial_velocity_m_per_s": 0.45,
        "mass_transfer_coefficient_per_s": 2.0,
        "particle_density_kg_per_m3": 1130.0,
        "target_mole_fraction": 0.4,
        "temperature_K": 298.0,
        "total_pressure_Pa": 400000.0,
        "void_fraction": 0.37,
    }), "--run-id", "selftest_ruptura_high_stanton", "--timeout", "2400")
    high_gates = {item["name"]: item["status"] for item in high_stanton["gates"]}
    crossings = (high_stanton["diagnostics"].get("scaled_henry_probe") or {}).get("crossings_s", [])
    check("the high-Stanton RUPTURA case is supported", high_stanton["verdict"] == "supported",
          high_stanton["verdict_reason"][:160])
    check("the scaled-Henry numerical probe completes before physical grading",
          high_gates.get("scaled_henry_probe_completed") == "passed")
    check("the completed probe verifies affine Henry retardation",
          high_gates.get("retardation_is_linear_in_the_henry_coefficient") == "passed"
          and len(crossings) == 3 and all(value is not None for value in crossings))

    # a sparse sweep is not evidence of non-causality
    sparse = lane("run", "--engine", "pyimpspec_eis", "--params",
                  json.dumps({"points_per_decade": 3}), "--run-id", "selftest")
    # The original finding was that a sparse CAUSAL spectrum came back `contradicted`.
    # It must still not be. It is now `out_of_scope` instead of `supported`, because a
    # sweep too sparse to carry a causality verdict leaves this engine with no causality
    # check at all -- and returning `supported` from that state is what let the module's
    # own non-causal negative control pass.
    check("a sparse but causal spectrum is not accused of violating causality",
          sparse["verdict"] in ("supported", "out_of_scope"),
          sparse["verdict_reason"][:110])
    check("a sweep too sparse for a causality verdict does not claim support",
          sparse["verdict"] != "supported"
          or all(g["status"] != "not_applicable"
                 for g in sparse["gates"] if g["name"] == "kramers_kronig_consistent"),
          "the only causality check did not run, so support cannot be claimed")

    # the intrinsic carrier density must follow temperature
    hot = lane("run", "--engine", "devsim_moscap", "--params",
               json.dumps({"temperature_K": 450.0}), "--run-id", "selftest")
    ni = {s["name"]: s["value"] for s in hot["secondary_observables"]}.get(
        "intrinsic_carrier_density_at_T")
    check("the intrinsic carrier density is temperature dependent",
          ni is not None and ni > 1e12, f"n_i(450 K) = {ni}")

    print("\n== determinism ==")
    a = lane("run", "--engine", "openpnm_transport", "--run-id", "selftest",
             fresh=True)
    b = lane("run", "--engine", "openpnm_transport", "--run-id", "selftest",
             fresh=True)
    check("repeated run is byte-identical", a["result_sha256"] == b["result_sha256"])

    print(f"\n{'PASS' if not FAILURES else 'FAIL'}: {len(FAILURES)} failing checks")
    for f in FAILURES:
        print("  -", f)
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
