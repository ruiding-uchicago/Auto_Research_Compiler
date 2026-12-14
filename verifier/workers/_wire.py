"""Stdlib-only wire helpers shared by every engine worker.

Workers run inside the accepted set's own virtual environments, which have
different Python versions and different installed packages, so this module must
stay dependency-free.
"""

from __future__ import annotations

import json
import math
import sys
import traceback


def read_params() -> dict:
    return json.loads(sys.stdin.read() or "{}")


def sanitize(value):
    """Replace non-finite floats with None so the payload is valid JSON everywhere."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {k: sanitize(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize(v) for v in value]
    return value


def emit(payload: dict) -> None:
    body = json.dumps(sanitize(payload), sort_keys=True, default=_default, allow_nan=False)
    sys.stdout.write("__RESULT__" + body + "\n")
    sys.stdout.flush()


def _default(obj):
    try:
        return float(obj)
    except Exception:
        return str(obj)


def gate(name: str, kind: str, ok: bool, detail: str,
         applicable: bool = True) -> dict:
    """One named gate. `applicable=False` emits `not_applicable` instead of a verdict.

    A gate that cannot logically be evaluated must not report `failed`. The case this was
    added for: `the_brightest_transition_is_not_the_tenth_state` asks whether the solved
    window closed on the bright band, and at `excited_states = 1` the brightest state is
    necessarily the last one, so the gate is unpassable by construction. It returned
    `failed` on all 161 records of a leg that only wanted ground-state quantities, turning
    a tautology into 161 `contradicted` verdicts and sending a reader to re-run 24 GPU-h
    for the identical answer. `not_applicable` is the honest third state.
    """
    if not applicable:
        return {"name": name, "kind": kind, "status": "not_applicable", "detail": detail}
    return {"name": name, "kind": kind, "status": "passed" if ok else "failed", "detail": detail}


def finite(*values) -> bool:
    for v in values:
        try:
            if not math.isfinite(float(v)):
                return False
        except (TypeError, ValueError):
            return False
    return True


def interval(values: list[float]) -> tuple[float, float, float]:
    """Return (best, low, high) from a refinement ladder: best is the finest value."""
    best = float(values[-1])
    lo = min(float(v) for v in values)
    hi = max(float(v) for v in values)
    return best, lo, hi


def refinement_uncertainty(values: list[float], labels: list[str], quantity: str,
                           value=None) -> dict:
    """Honest discretization uncertainty from a real refinement ladder.

    `value` is the number the engine actually reports. `relative_half_width` is normalised
    by it, because normalising by the last ladder rung -- which is not always the reported
    value -- made the two fields describe different quantities.
    """
    vals = [float(v) for v in values]
    if len(vals) < 2:
        raise ValueError("a refinement ladder needs at least two levels")
    non_finite = [(l, v) for l, v in zip(labels, vals) if not math.isfinite(v)]
    if non_finite:
        # min()/max() over a sequence containing NaN is order dependent, because every
        # comparison against NaN is False, so a level that diverged used to vanish from
        # the published interval unless it happened to come first. Raising instead threw
        # away a converged answer whenever only the COARSEST rung diverged, which is the
        # common case. The diverged rungs are dropped, named, and flagged; only a ladder
        # with fewer than two survivors is fatal.
        survivors = [(l, v) for l, v in zip(labels, vals) if math.isfinite(v)]
        if len(survivors) < 2:
            raise ValueError(f"refinement ladder has fewer than two finite levels: {vals}")
        labels = [l for l, _ in survivors]
        vals = [v for _, v in survivors]
        values = vals
    best, lo, hi = interval(values)
    if value is not None and finite(value):
        best = float(value)
    spread = hi - lo
    rel = abs(spread / best) if best not in (0.0,) else float("inf") if spread else 0.0
    return {
        "kind": "discretization_interval",
        "low": lo,
        "high": hi,
        "half_width": 0.5 * spread,
        "relative_half_width": (0.5 * rel) if math.isfinite(rel) else None,
        "ladder": [{"level": l, "value": float(v)} for l, v in zip(labels, values)],
        # A ladder that does not move at all is not a converged result; it is a knob that
        # had no effect, and a zero-width interval reads as perfect convergence.
        "degenerate": (hi - lo) == 0.0,
        "non_finite_levels": [l for l, _ in non_finite],
        "monotone": (all(a <= b for a, b in zip(vals, vals[1:]))
                     or all(a >= b for a, b in zip(vals, vals[1:]))),
        "value_hint": (float(value) if (value is not None and finite(value)) else best),
        "basis": f"{quantity} recomputed on {len(values)} refinement levels; "
                 f"the interval is the observed spread, not a statistical confidence interval",
    }


def reference_gate(name, uncert, reference, quantity, value=None,
                   reference_kind="exact_solution"):
    """Ask whether the refinement ladder is a trustworthy estimator of its own error.

    An independent review found the earlier version of this gate could not fail, and it
    was right. `widen_to` had already stretched the published interval to cover the
    reference before this function was handed that interval, so `low <= reference <= high`
    held by construction; with the reported value also inside, the gap could never exceed
    two half-widths, and the slack was twenty. The gate confirmed an arithmetic identity
    and was read as a benchmark confrontation.

    What is tested now is the honest, pre-widening ladder: does the spread across
    refinement levels actually bound the distance to the closed-form answer? A ladder
    whose half-width is a hundredth of its true error is not measuring error, whatever
    it converged to, and the run must abstain rather than publish that interval as an
    uncertainty. The widened interval is still published -- it is the honest *total*
    uncertainty -- but it is no longer what decides this gate.
    """
    if reference_kind not in ("exact_solution", "external_benchmark"):
        raise ValueError(f"unknown reference_kind {reference_kind!r}")
    if not isinstance(uncert, dict):
        raise TypeError("reference_gate now takes the uncertainty dict, not low/high; "
                        "it needs the pre-widening ladder interval that only the dict has")
    if uncert.get("kind") == "sensitivity_interval":
        return {"name": name, "kind": "numerical", "status": "not_applicable",
                "detail": (f"the published interval is the sensitivity to an INPUT, not a "
                           f"refinement ladder, so asking it to bound the distance to "
                           f"{quantity} compares two unrelated quantities.")}
    if reference is None or not finite(reference) or uncert.get("kind") == "not_established":
        return {"name": name, "kind": "numerical", "status": "not_applicable",
                "detail": f"no closed-form reference is available for {quantity}"}
    low = uncert.get("ladder_low", uncert.get("low"))
    high = uncert.get("ladder_high", uncert.get("high"))
    if low is None or high is None:
        return {"name": name, "kind": "numerical", "status": "not_applicable",
                "detail": f"no interval was published for {quantity}"}

    point = float(value) if (value is not None and finite(value)) else 0.5 * (low + high)
    half = 0.5 * abs(high - low)
    gap = abs(point - reference)
    rel = gap / max(abs(reference), 1e-300)
    # BOTH the reference and the reported point must lie inside the ladder. Testing only
    # the reference let a value four times the reference pass whenever the ladder happened
    # to bracket the reference -- `point` never entered the condition at all, and the gate
    # printed "the gap is 6 ladder half-widths" beside the word `passed`. The regression
    # added for the earlier version of this defect built ladders of the form
    # [f-0.25f, f+0.25f], which never bracket, so it tested the one geometry in which the
    # escape cannot fire.
    lo_l, hi_l = min(low, high), max(low, high)
    brackets = (lo_l <= reference <= hi_l) and (lo_l <= point <= hi_l)
    factor = (gap / half) if half > 0 else (0.0 if gap == 0 else float("inf"))
    # A ladder is only evidence about its own error if it has converged. Accepting
    # `brackets` on its own inverted the incentive: a ladder spanning [-1e9, 1e9] brackets
    # every reference and passed, while a tight ladder with a small systematic offset
    # failed. Measured on random probes with the engine 100 % wrong throughout, the pass
    # rate rose from 0 % at half-width 0.1 to 93 % at half-width 10 -- the gate rewarded
    # exactly the divergence it exists to catch.
    # `slack` is gone from the decision. A previous rewrite claimed to have removed it and
    # did not -- the docstring changed, the condition did not -- and an independent probe
    # showed the surviving `factor <= slack` branch passing a reported value 4.000 TIMES
    # the reference, with the whole band from 0.58x to 4.00x reachable. A gate that grows
    # more permissive as the ladder widens is anti-correlated with accuracy.
    #
    # What is tested now is the plain statement the gate's name makes: does the ladder
    # bracket the reference? The only escape is the reference's own precision -- below one
    # part in ten thousand the gap is smaller than the closed form's own quadrature and
    # constants, so the ladder cannot be asked to resolve it.
    below_reference_precision = rel <= 1e-4
    uninformative = half > 0.25 * abs(point)

    # A monotonically converging ladder never brackets its own limit, so "does it bracket"
    # alone is too strict and flagged correct answers. The honest question is whether the
    # ladder's own LAST STEP predicts the error that remains: for an O(h^p) sequence the
    # residual after the finest rung is of order that step. The step, not half the total
    # span, is what carries that information -- using the span was how the old `slack`
    # came to license a reported value four times the reference.
    rungs = [r["value"] for r in uncert.get("ladder", []) if finite(r.get("value"))]
    last_step = abs(rungs[-1] - rungs[-2]) if len(rungs) >= 2 else float("inf")
    step_converged = last_step <= 0.01 * abs(point)
    step_predicts = step_converged and gap <= 3.0 * last_step
    ok = brackets or below_reference_precision or step_predicts

    if reference_kind == "external_benchmark":
        # The reference is a measurement, or a calculation at a different level of theory.
        # A basis-set or mesh ladder measures how far the answer still moves as the
        # *discretization* is refined; it says nothing about how far the model itself is
        # from nature, and demanding that it bound the model error would fail every
        # correctly-converged approximate method. PySCF's def2-SVP -> def2-TZVP ladder
        # spans 0.004 eV on N2 while PBE misses the spectroscopic De by 0.65 eV: both
        # numbers are right, and they are answers to different questions.
        return {"name": name, "kind": "numerical", "status": "not_applicable",
                "detail": (f"{quantity} = {reference:.9g} is an external benchmark, not "
                           f"the exact solution of the equations this solver "
                           f"discretizes. The reported {point:.9g} differs from it by "
                           f"{gap:.3g} ({rel * 100:.3g}%), which is model error. The "
                           f"ladder spans [{low:.9g}, {high:.9g}], half-width {half:.3g}, "
                           f"which is the discretization error alone. Requiring the "
                           f"second to bound the first would be a category error, so "
                           f"this gate does not decide the verdict; the separate "
                           f"agreement gate does.")}

    detail = (("The answer agrees with the reference to "
               f"{rel:.3g} relative, which is at or below the precision of the reference "
               f"itself, so the ladder's own width is not tested here. " )
              if below_reference_precision else ""
              ) + (f"closed-form {quantity} = {reference:.9g}; reported {point:.9g}; gap "
              f"{gap:.3g}. The ladder itself spans [{low:.9g}, {high:.9g}], half-width "
              f"{half:.3g}, so the gap is {factor:.4g} ladder half-widths and the ladder "
              f"{'does' if brackets else 'does not'} bracket the reference. This is the "
              f"pre-widening ladder; the published interval is widened afterwards to "
              f"cover the reference and is not what this gate tests.")
    if not ok:
        detail += (f" The ladder neither brackets the reference, nor is the gap inside "
                   f"the reference's own precision, nor does its last step "
                   f"({last_step:.3g}) predict the {gap:.3g} that remains. It understates "
                   f"its own error and is not a usable uncertainty here.")
    if uninformative:
        detail += (f" The ladder's half-width {half:.3g} is more than a quarter of the "
                   f"reported value, so bracketing a reference with an interval that wide "
                   f"is not evidence of much; this is graded a warning rather than a pass.")
    status = "failed" if not ok else ("warning" if uninformative else "passed")
    return {"name": name, "kind": "numerical", "status": status, "detail": detail}


def widen_to(uncert, *values):
    """Extend a published interval to cover extra estimates (e.g. a closed-form limit).

    The pre-widening ladder interval is preserved under `ladder_*`, because that is the
    only thing that can answer "was the ladder a good error estimator" once this has run.
    `relative_half_width` is recomputed; leaving it stale made two fields of the same
    object disagree by up to two orders of magnitude.
    """
    if not isinstance(uncert, dict) or uncert.get("kind") == "not_established":
        return uncert
    lo, hi = uncert.get("low"), uncert.get("high")
    if lo is None or hi is None:
        return uncert
    uncert.setdefault("ladder_low", lo)
    uncert.setdefault("ladder_high", hi)
    uncert.setdefault("ladder_half_width", 0.5 * abs(hi - lo))
    for v in values:
        if v is None or not finite(v):
            continue
        lo, hi = min(lo, float(v)), max(hi, float(v))
    widened = (lo != uncert["ladder_low"] or hi != uncert["ladder_high"])
    uncert["low"], uncert["high"] = lo, hi
    uncert["half_width"] = 0.5 * (hi - lo)
    centre = uncert.get("value_hint")
    denominator = abs(centre) if (centre not in (None, 0.0)) else max(abs(lo), abs(hi))
    uncert["relative_half_width"] = (uncert["half_width"] / denominator
                                     if denominator > 0 else None)
    uncert["widened_beyond_the_ladder"] = bool(widened)
    if widened and "widened" not in uncert.get("basis", ""):
        uncert["basis"] += (" This interval was then widened beyond the ladder to cover an "
                            "independent closed-form estimate, so its width is the total "
                            "uncertainty and not the ladder's own spread; the ladder "
                            "interval is retained under ladder_low/ladder_high.")
    return uncert


def not_established(basis):
    return {"kind": "not_established", "basis": basis}


def guard_main(fn) -> None:
    """Run a worker body, converting any exception into a clean inconclusive payload."""
    try:
        fn()
    except Exception as exc:  # noqa: BLE001 - the lane must never see a raw traceback
        emit(
            {
                "ok": False,
                "note": f"{type(exc).__name__}: {exc}",
                "engine_version": "unknown",
                "observable": None,
                "gates": [],
                "diagnostics": {"traceback": traceback.format_exc()[-2000:]},
            }
        )
