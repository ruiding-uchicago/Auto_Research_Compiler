#!/usr/bin/env python3
"""Unified candidate-result contract for the PhysRoute candidate lane.

This is the "readout gauge" the accepted verifier set does not have: every run
returns a physical value, a unit, an explicit uncertainty statement, the
applicability gates that were evaluated, and a verdict that separates
"out of envelope" from "physically contradicted" from "supported".
"""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any

from semantics import annotate_observable


CONTRACT_ID = "physroute.candidate_result.v2"

VERDICTS = ("supported", "contradicted", "inconclusive", "out_of_scope",
            "budget_exceeded")
# `budget_exceeded` exists because a wall-clock timeout used to return `inconclusive`, the
# same verdict that means "the physics is unsettled". They are not the same thing: on a
# loaded machine an `openmm_solvation` run hit the 900 s budget with every gate passing and
# no observable, while the identical request had returned `supported` with a number a few
# hours earlier. One is a statement about the world; the other is a statement about the
# machine, and only the second is fixed by running it again with a larger --timeout.
GATE_STATUSES = ("passed", "failed", "warning", "not_applicable")
# `warning` exists because a recommended-range violation was previously recorded as
# `passed` with the word WARNING buried in free text. Every machine-readable consumer --
# `gate_summary`, `verdict`, `escalation_required` -- therefore saw a clean sweep for a
# run extrapolated four-fold past the model's validated regime. A soft-bound breach is
# not a pass.
UNCERTAINTY_KINDS = (
    "discretization_interval",   # from a real grid/tolerance refinement
    "replicate_interval",        # from independent repeats/seeds
    "fit_interval",              # from a fit covariance / bootstrap
    "model_discrepancy_interval",  # propagated model-form allowance, not sampling error
    # From perturbing an *input* rather than a numerical parameter. An engine whose
    # observable is analytic in its inputs has no discretization error to measure; what a
    # small input scan measures is the derivative of the answer with respect to that
    # input. Publishing that as a discretization interval told readers the solver was
    # converged to that width when it was converged to machine precision, which is the
    # opposite of the truth and in the flattering direction.
    "sensitivity_interval",
    "not_established",           # honestly declared absent
)


def sanitize(value: Any) -> Any:
    """Non-finite floats are not valid JSON; they become null and stay auditable.

    numpy scalars are handled first. Only some of them subclass `float` -- np.float64
    does, np.float32, np.int64 and np.bool_ do not -- and `stable_bytes` passes no
    `default=`, so an unconverted one raises TypeError instead of serialising. Anything
    that knows how to become a Python scalar is asked to.
    """
    if isinstance(value, bool):
        return value
    if hasattr(value, "item") and not isinstance(value, (str, bytes, bytearray,
                                                         dict, list, tuple)):
        try:
            return sanitize(value.item())
        except Exception:                                # noqa: BLE001
            pass
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {k: sanitize(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize(v) for v in value]
    return value


def stable_bytes(value: Any) -> bytes:
    return (
        json.dumps(sanitize(value), sort_keys=True, separators=(",", ":"),
                   ensure_ascii=True, allow_nan=False) + "\n"
    ).encode("utf-8")


def digest(value: Any) -> str:
    return hashlib.sha256(stable_bytes(value)).hexdigest()


class Gate:
    """One applicability or physical-consistency check."""

    __slots__ = ("name", "kind", "status", "detail")

    def __init__(self, name: str, kind: str, status: str, detail: str):
        if kind not in ("envelope", "physical", "numerical"):
            raise ValueError(f"bad gate kind {kind!r}")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"a gate name must be a non-empty string, got {name!r}")
        if not isinstance(detail, str):
            raise ValueError(f"a gate detail must be a string, got {type(detail).__name__}")
        if status not in GATE_STATUSES:
            raise ValueError(f"bad gate status {status!r}")
        self.name, self.kind, self.status, self.detail = name, kind, status, detail

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "kind": self.kind,
            "status": self.status,
            "detail": self.detail,
        }


def uncertainty(kind: str, **fields: Any) -> dict[str, Any]:
    if kind not in UNCERTAINTY_KINDS:
        raise ValueError(f"bad uncertainty kind {kind!r}")
    record: dict[str, Any] = {"kind": kind}
    record.update(fields)
    if kind == "not_established" and "basis" not in record:
        record["basis"] = "No refinement, replicate, or fit-covariance estimate was performed."
    return record


def decide_verdict(gates, engine_ok: bool, engine_note: str = "",
                   budget_exceeded: bool = False) -> tuple[str, str]:
    """Map gate outcomes onto the four verdicts.

    Fails closed. The earlier version asked only whether any gate had `failed`, so an
    empty gate list and a list of nothing but `not_applicable` both returned `supported`
    with the reason "All declared gates passed" -- a sentence that was false in both
    cases. A run in which the single independent confrontation with a reference did not
    happen was reported identically to one in which it happened and succeeded.
    """
    failed = [g for g in gates if g.status == "failed"]
    passed = [g for g in gates if g.status == "passed"]
    warned = [g for g in gates if g.status == "warning"]
    skipped = [g for g in gates if g.status == "not_applicable"
               and g.kind in ("physical", "numerical")]

    envelope_failed = [g for g in failed if g.kind == "envelope"]
    if envelope_failed:
        return "out_of_scope", ("Outside the declared domain of this engine: "
                                + "; ".join(g.name for g in envelope_failed))
    if not engine_ok:
        if budget_exceeded:
            # Separated from `inconclusive` on purpose: nothing here says the physics is
            # unsettled. Every gate that was reached may have passed. Re-run with a larger
            # --timeout, on a quieter machine, before concluding anything.
            return "budget_exceeded", (
                (engine_note or "The worker ran out of wall-clock budget").rstrip(".")
                + ". This is a machine limit, not a physical or numerical finding: no gate "
                  "refuted anything. Re-run with a larger --timeout before drawing any "
                  "conclusion from it.")
        return "inconclusive", (engine_note or "The engine did not produce a usable result.")
    physical_failed = [g for g in failed if g.kind == "physical"]
    if physical_failed:
        return "contradicted", ("Physical consistency check failed: "
                                + "; ".join(g.name for g in physical_failed))
    numerical_failed = [g for g in failed if g.kind == "numerical"]
    if numerical_failed:
        return "inconclusive", ("Numerical reliability check failed: "
                                + "; ".join(g.name for g in numerical_failed))
    if not passed:
        if not gates:
            return "inconclusive", "The gate list was empty, so nothing was verified."
        parts = []
        if warned:
            parts.append(f"{len(warned)} warning(s): "
                         + "; ".join(g.name for g in warned))
        if skipped:
            parts.append(f"{len(skipped)} not applicable: "
                         + "; ".join(g.name for g in skipped))
        other = [g for g in gates if g.status == "not_applicable" and g not in skipped]
        if other:
            parts.append(f"{len(other)} inapplicable envelope check(s)")
        return "inconclusive", (f"{len(gates)} gate(s) were recorded but none was a pass, "
                                f"so nothing was verified. " + "; ".join(parts) + ".")
    reason = f"All {len(passed)} evaluated envelope, physical and numerical gates passed."
    if skipped:
        reason += (f" {len(skipped)} check(s) did not run and therefore verified nothing: "
                   + "; ".join(g.name for g in skipped) + ".")
    if warned:
        reason += (" The model is extrapolated beyond its recommended range: "
                   + "; ".join(g.name for g in warned) + ".")
    return "supported", reason


def build_result(
    *,
    engine_id: str,
    engine_version: str,
    interpreter: str,
    request: dict[str, Any],
    observable: dict[str, Any] | None,
    gates: list[Gate],
    engine_ok: bool,
    engine_note: str = "",
    diagnostics: dict[str, Any] | None = None,
    artifacts: list[dict[str, Any]] | None = None,
    scope: str = "",
    exclusions: list[str] | None = None,
    duration_seconds: float | None = None,
    budget_exceeded: bool = False,
) -> dict[str, Any]:
    verdict, reason = decide_verdict(gates, engine_ok, engine_note, budget_exceeded)

    diagnostics = dict(diagnostics or {})
    secondary_observables = list(diagnostics.pop("secondary_observables", []))

    if observable is None:
        observable = {
            "name": "not produced",
            "value": None,
            "unit": "none",
            "uncertainty": uncertainty("not_established", basis="The solver produced no observable."),
        }
    for key in ("name", "value", "unit", "uncertainty"):
        if key not in observable:
            raise ValueError(f"observable is missing {key!r}")
    if observable["uncertainty"].get("kind") not in UNCERTAINTY_KINDS:
        raise ValueError("observable.uncertainty.kind is not declared")
    # A quantity that was never produced cannot carry a measured interval.
    if (observable["value"] is not None
            and (isinstance(observable["value"], bool)
                 or not isinstance(observable["value"], (int, float))
                 or not math.isfinite(float(observable["value"])))):
        # A NaN is not None, so the guard below used to let a non-finite value through
        # with a live interval attached; `sanitize` then wrote `"value": null` beside a
        # numeric low/high, which is exactly the record the guard exists to forbid.
        observable["value"] = None
    if observable["value"] is None and observable["uncertainty"]["kind"] != "not_established":
        observable = dict(observable)
        observable["uncertainty"] = uncertainty(
            "not_established",
            basis="No value was produced, so no interval can be attached to it.",
        )

    observable = annotate_observable(engine_id, observable, request)
    annotated_secondary = []
    for item in secondary_observables:
        if not isinstance(item, dict):
            raise ValueError(f"a secondary observable must be an object, got {item!r}")
        secondary = dict(item)
        for key in ("name", "value", "unit"):
            if key not in secondary:
                raise ValueError(f"secondary observable is missing {key!r}: {item!r}")
        secondary.setdefault(
            "uncertainty",
            uncertainty(
                "not_established",
                basis=("No independent interval is established for this diagnostic "
                       "secondary observable."),
            ),
        )
        annotated_secondary.append(
            annotate_observable(engine_id, secondary, request)
        )

    if verdict == "supported" and observable.get("value") is None:
        # Exit code 0 is this lane's machine-readable "the physics supports this".
        # Emitting it with no number lets a shell caller act on nothing.
        verdict = "inconclusive"
        reason = ("The engine reported success and every gate passed, but no finite value "
                  "was produced, so there is nothing for those gates to have supported.")

    if verdict == "supported":
        action = "use_within_declared_scope"
        escalate = False
    elif verdict == "contradicted":
        action = "reject_candidate_on_this_route"
        escalate = False
    elif verdict == "out_of_scope":
        action = "route_to_a_higher_fidelity_or_different_model"
        escalate = True
    else:
        action = "rerun_or_supply_missing_input"
        escalate = True

    record = {
        "contract": CONTRACT_ID,
        "engine": {
            "id": engine_id,
            "version": engine_version,
            "interpreter": interpreter,
        },
        "request": request,
        "request_sha256": digest(request),
        "verdict": verdict,
        "verdict_reason": reason,
        "observable": observable,
        "secondary_observables": annotated_secondary,
        "gates": [g.as_dict() for g in gates],
        "gate_summary": {
            status: sum(1 for g in gates if g.status == status) for status in GATE_STATUSES
        },
        "model_validity": {
            "scope": scope,
            "exclusions": exclusions or [],
            "calibration": "none; all parameters are caller-supplied or declared defaults",
            "experimental_validation": "not performed",
        },
        "diagnostics": diagnostics,
        "artifacts": artifacts or [],
        "recommended_next_action": {
            "action": action,
            # A warning means the model was extrapolated; a skipped physical or numerical
            # check means an independent confrontation did not happen. Either is a reason
            # for a human to look, so neither may be reported as needing no escalation.
            "escalation_required": bool(
                escalate
                or any(g.status == "warning" for g in gates)
                or any(g.status == "not_applicable"
                       and g.kind in ("physical", "numerical")
                       and g.name not in INAPPLICABLE_BY_DESIGN
                       for g in gates)),
            "reason": reason,
        },
    }
    if duration_seconds is not None:
        record["duration_seconds"] = round(duration_seconds, 4)
    # The recipe travels with the data. An auditor who has to guess which fields were
    # excluded will get a mismatch and conclude the artifact is corrupt; the obvious
    # guess -- exclude only `duration_seconds` -- is wrong, because `result_sha256`
    # itself must also be excluded once it has been written into the record.
    record["hash_excludes"] = list(HASH_EXCLUDES)
    record["result_sha256"] = digest(
        {k: v for k, v in record.items() if k not in HASH_EXCLUDES}
    )
    return record


HASH_EXCLUDES = ("duration_seconds", "result_sha256", "hash_excludes",
                 # Batch metadata is attached after the record is built, so it cannot be
                 # inside the digest. It is descriptive, not scientific: the case's
                 # identity is already fully determined by `request`, which IS hashed.
                 "case_id", "case_title", "case_scenario", "case_source",
                 "case_expectation",
                 # Solver chatter varies between runs of identical physics -- it carries
                 # timestamps, pids and absolute paths -- and hashing it made
                 # `result_sha256` a function of the environment rather than of the answer.
                 "worker_stderr_tail")

# Gates that report their own inapplicability as their normal, healthy outcome. A flag
# that fires on half of all clean runs is not a triage signal: nine dismissals train the
# tenth. These are excluded from `escalation_required` and named in the reason instead.
INAPPLICABLE_BY_DESIGN = frozenset({
    "physlite_tier_minus_one_screen",
    "refinement_ladder_is_a_usable_error_estimate",
    "uniform_limit_matches_exact_airy",
    "energy_conserved_for_a_lossless_grating",
    "lossy_slab_transmits_less_than_lossless",
    "absolute_retardation_reference",
    "agrees_with_spectroscopic_well_depth",
    "agrees_with_benchmark_interaction_energy",
})


def verify(record: dict) -> bool:
    """Recompute a saved record's `result_sha256`.

    True means the record has not been corrupted or naively edited. It does NOT mean the
    record is authentic: this is an unkeyed digest, so anyone who can edit the file can
    also recompute it. The recipe is pinned to this module rather than read from the
    record, because trusting the record's own `hash_excludes` let a forged file widen the
    recipe to exclude `verdict` and then re-stamp itself -- a second forgery path that
    needs no arithmetic at all.
    """
    if not isinstance(record, dict):
        return False
    declared = record.get("hash_excludes")
    if declared is not None and (not isinstance(declared, list)
                                 or tuple(declared) != HASH_EXCLUDES):
        return False
    try:
        return digest({k: v for k, v in record.items()
                       if k not in HASH_EXCLUDES}) == record.get("result_sha256")
    except (TypeError, ValueError):
        return False
