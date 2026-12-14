#!/usr/bin/env python3
"""Robust candidate selection and higher-fidelity escalation policy."""

from __future__ import annotations

import math
from typing import Any


class DesignDecisionError(ValueError):
    """A candidate interval or decision policy is malformed."""


def _validated(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not candidates:
        raise DesignDecisionError("at least one candidate is required")
    seen: set[str] = set()
    rows = []
    for raw in candidates:
        identifier = raw.get("id")
        if not isinstance(identifier, str) or not identifier or identifier in seen:
            raise DesignDecisionError("candidate ids must be unique non-empty strings")
        seen.add(identifier)
        try:
            value = float(raw["value"])
            low = float(raw["low"])
            high = float(raw["high"])
        except (KeyError, TypeError, ValueError) as exc:
            raise DesignDecisionError(
                f"candidate {identifier!r} needs numeric value/low/high"
            ) from exc
        if not all(math.isfinite(number) for number in (value, low, high)):
            raise DesignDecisionError(f"candidate {identifier!r} has a non-finite interval")
        if not low <= value <= high:
            raise DesignDecisionError(
                f"candidate {identifier!r} value {value} is outside [{low}, {high}]"
            )
        cost = float(raw.get("upgrade_cost", 1.0))
        if not math.isfinite(cost) or cost <= 0.0:
            raise DesignDecisionError(
                f"candidate {identifier!r} upgrade_cost must be finite and positive"
            )
        rows.append({
            **raw,
            "id": identifier,
            "value": value,
            "low": low,
            "high": high,
            "upgrade_cost": cost,
            "interval_width": high - low,
        })
    return rows


def robust_design_decision(
    candidates: list[dict[str, Any]],
    *,
    objective: str,
    feasibility_threshold: float | None = None,
    max_upgrades: int | None = None,
) -> dict[str, Any]:
    """Select only a robust winner; otherwise name the candidates worth upgrading.

    ``objective`` is ``maximize`` or ``minimize``.  A maximize threshold is a lower
    bound (the interval must lie at or above it); a minimize threshold is an upper bound.
    Intervals are treated as envelopes, not distributions, so no probability is invented.
    """
    if objective not in ("maximize", "minimize"):
        raise DesignDecisionError("objective must be 'maximize' or 'minimize'")
    if max_upgrades is not None and max_upgrades < 0:
        raise DesignDecisionError("max_upgrades cannot be negative")
    rows = _validated(candidates)
    threshold = None if feasibility_threshold is None else float(feasibility_threshold)
    if threshold is not None and not math.isfinite(threshold):
        raise DesignDecisionError("feasibility_threshold must be finite")

    def robust_feasible(row: dict[str, Any]) -> bool:
        if threshold is None:
            return True
        return row["low"] >= threshold if objective == "maximize" else row["high"] <= threshold

    def possibly_feasible(row: dict[str, Any]) -> bool:
        if threshold is None:
            return True
        return row["high"] >= threshold if objective == "maximize" else row["low"] <= threshold

    robust = [row for row in rows if robust_feasible(row)]
    possible = [row for row in rows if possibly_feasible(row)]
    selected = None
    for candidate in robust:
        others = [row for row in possible if row["id"] != candidate["id"]]
        dominates = all(
            candidate["low"] > other["high"]
            if objective == "maximize"
            else candidate["high"] < other["low"]
            for other in others
        )
        if dominates:
            selected = candidate
            break

    if selected is not None:
        status = "selected"
        upgrades: list[dict[str, Any]] = []
        reason = (
            f"{selected['id']} is feasible across its full interval and strictly "
            "dominates every other possibly feasible interval."
        )
    elif not possible:
        status = "no_feasible_design"
        upgrades = []
        reason = (
            "Every candidate is outside the feasibility threshold across its full "
            "reported interval; higher fidelity is not justified unless the model-form "
            "envelope itself is revised with new evidence."
        )
    else:
        status = "needs_higher_fidelity"
        frontier = possible
        if objective == "maximize":
            best_pessimistic = max(row["low"] for row in frontier)
            frontier = [row for row in frontier if row["high"] >= best_pessimistic]
        else:
            best_pessimistic = min(row["high"] for row in frontier)
            frontier = [row for row in frontier if row["low"] <= best_pessimistic]
        ranked = sorted(
            frontier,
            key=lambda row: (
                -(row["interval_width"] / row["upgrade_cost"]),
                row["id"],
            ),
        )
        if max_upgrades is not None:
            ranked = ranked[:max_upgrades]
        upgrades = [
            {
                "id": row["id"],
                "reason": "interval overlaps the robust decision frontier",
                "interval_width": row["interval_width"],
                "upgrade_cost": row["upgrade_cost"],
                "priority_width_per_cost": row["interval_width"] / row["upgrade_cost"],
            }
            for row in ranked
        ]
        reason = (
            "No candidate both satisfies the design constraint and strictly dominates "
            "the other possibly feasible intervals; only frontier candidates should be "
            "sent to a higher-fidelity method."
        )

    return {
        "schema": "physroute.robust_design_decision.v1",
        "status": status,
        "objective": objective,
        "feasibility_threshold": threshold,
        "selected_candidate": selected["id"] if selected else None,
        "reason": reason,
        "candidate_intervals": rows,
        "robustly_feasible": [row["id"] for row in robust],
        "possibly_feasible": [row["id"] for row in possible],
        "recommended_higher_fidelity_upgrades": upgrades,
        "interpretation": (
            "Intervals are deterministic uncertainty/model-discrepancy envelopes. The "
            "policy makes no probability or confidence claim."
        ),
    }
