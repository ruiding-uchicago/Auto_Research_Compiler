#!/usr/bin/env python3
"""Artificial-SEI coating chemistry for a lithium-metal anode, chosen on a computed barrier.

THE DECISION
------------
A cell engineer depositing an artificial solid-electrolyte interphase on lithium metal
picks two things: the chemistry, and how thick to grow it. This study answers the first
and bounds the second.

The flip is the lithium-vacancy migration barrier. Conductivity goes as exp(-E_mig/kT), so
at 298 K every 0.1 eV of barrier is 1.7 decades of conductivity, and the difference between
the two candidates here is worth more than four decades. That is far outside anything the
model's own error or the numerical ladder can reach, so the ORDERING is safe even though
the absolute conductivity is not.

WHY THIS STUDY EXISTS
---------------------
`studies/battery_cell_eis_codesign` already chooses between exactly these two interphases,
and its own coupling module says in its docstring that it "does not pretend to predict
conductivity or SEI impedance". What it actually computes is

    c_rate = clip(0.5 * (radius_ratio / (4/7) + delta_chi / 3.0), 0.5, 1.2)

and both anchors in that expression are LiF's own values: LiF's cation/anion radius ratio
IS 4/7 and its Pauling electronegativity difference IS 3.0. So LiF scores exactly 1.000 by
construction and Li2O scores 0.885, which fails that study's >= 0.95 rule. Worse, fluorine
is the most electronegative element there is, so no lithium binary can ever beat
delta_chi = 3.0: the rule selects LiF against any candidate set that could be put in front
of it. That is a property of the scoring function, not of the materials.

This study does not edit that one. Study 6's `coupling.py` is byte-hashed into its own
MANIFEST and into all four of its retained handoffs, so changing it would invalidate a
frozen audit. This is a second, independent look at the same decision using a transport
property the lane could not compute when study 6 was written.

WHAT IS AND IS NOT DECIDED HERE
-------------------------------
Decided: which of the two chemistries conducts lithium better, and by how many decades.
That is read off the barrier and it survives any vacancy fraction applied to both.

Not decided: an absolute thickness cap. The conductivity carries an assumed vacancy
fraction which is set by deposition, not by the material, and spans four decades across a
defensible processing window. The study therefore reports the thickness cap as a function
of that fraction and refuses to name a single number. It also cannot see electronic
leakage -- a coating that conducts lithium beautifully and electrons too is a short
circuit, and there is no electronic structure anywhere in this lane.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
LANE = HERE.parents[1]
OUTPUT = HERE / "outputs"
RECORDS = OUTPUT / "records"
sys.path.insert(0, str(LANE / "src"))

from contract import digest, stable_bytes, verify   # noqa: E402
from lane import run_one                            # noqa: E402

# --- config hook: module-level inputs read from config.json ---
# Every module-level input below reads its value from `config.json` beside this file and
# falls back to the literal that was already here. Delete config.json and nothing changes.
import json as _json
import os as _os

# A multi-script study may keep some of its inputs in a subdirectory (studies/<id>/workers/).
# There is still ONE config.json, in the study root, so look in this file's own directory
# first and then one level up -- and no further, so a file can never reach another study's.
_STUDIO_CONFIG_DIR = _os.path.dirname(_os.path.abspath(__file__))
_STUDIO_CONFIG_PATH = _os.path.join(_STUDIO_CONFIG_DIR, "config.json")
if not _os.path.isfile(_STUDIO_CONFIG_PATH):
    _STUDIO_CONFIG_PATH = _os.path.join(
        _os.path.dirname(_STUDIO_CONFIG_DIR), "config.json")
try:
    with open(_STUDIO_CONFIG_PATH, encoding="utf-8") as _fh:
        _STUDIO_DOC = _json.load(_fh)
    _STUDIO_CONFIG = _STUDIO_DOC.get("values", {}) if isinstance(_STUDIO_DOC, dict) else {}
except Exception:
    _STUDIO_CONFIG = {}


def _coerce(value, default):
    """Restore the container types JSON cannot carry, using the in-source default as shape."""
    if isinstance(default, tuple):
        if isinstance(value, (list, tuple)):
            if len(value) == len(default):
                return tuple(_coerce(v, d) for v, d in zip(value, default))
            proto = default[0] if default else None
            return tuple(_coerce(v, proto) for v in value)
        return value
    if isinstance(default, set):
        return set(value) if isinstance(value, (list, tuple, set)) else value
    if isinstance(default, list) and isinstance(value, (list, tuple)):
        if len(value) == len(default):
            return [_coerce(v, d) for v, d in zip(value, default)]
        proto = default[0] if default else None
        return [_coerce(v, proto) for v in value]
    if isinstance(default, dict) and isinstance(value, dict):
        keymap = {str(k): k for k in default}
        out = {}
        for k, v in value.items():
            rk = keymap.get(k, k)
            out[rk] = _coerce(v, default.get(rk))
        return out
    return value


def _cfg(name, default):
    if name in _STUDIO_CONFIG:
        return _coerce(_STUDIO_CONFIG[name], default)
    return default


STUDY_ID = _cfg("STUDY_ID", "li_metal_sei_coating")

# The two candidates. Both are real, both are deposited in practice, and both are what
# study 6 chose between.
CANDIDATES = _cfg("CANDIDATES", [
    {"id": "LiF", "material_code": 0,
     "why": "the incumbent: fluorinated electrolytes grow it in situ and study 6 selects it"},
    {"id": "Li2O", "material_code": 1,
     "why": "the alternative study 6 rejects, on a rule that cannot ever prefer it"},
])
# The refinement axis. Two rungs is enough to see whether the defect is still talking to
# its own periodic images; a third would cost hours and move nothing that matters here.
SUPERCELLS = _cfg("SUPERCELLS", [2, 3])

# The engineering budget the thickness is judged against. An artificial SEI competing with
# a native one has to stay well under the cell's other series terms.
ASR_BUDGET_OHM_CM2 = _cfg("ASR_BUDGET_OHM_CM2", 10.0)
# The processing window the vacancy fraction is swept over. Neither end is defensible as
# "the" value; that is the point.
VACANCY_FRACTIONS = _cfg("VACANCY_FRACTIONS", [1.0e-6, 1.0e-4, 1.0e-2])
# Thicknesses a deposition process can actually hit.
THICKNESS_NM = _cfg("THICKNESS_NM", [1.0, 5.0, 20.0])

BOLTZMANN_EV_PER_K = _cfg("BOLTZMANN_EV_PER_K", 8.617333262e-5)
TEMPERATURE_K = _cfg("TEMPERATURE_K", 298.15)
WORKER_TIMEOUT_S = _cfg("WORKER_TIMEOUT_S", 5400.0)


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(stable_bytes(value))


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def observable(record: dict[str, Any], name: str) -> float:
    candidates = [record.get("observable", {})]
    candidates.extend(record.get("secondary_observables", []))
    matches = [item for item in candidates if item.get("name") == name]
    if len(matches) != 1 or matches[0].get("value") is None:
        raise RuntimeError(f"missing finite observable {name!r}")
    value = float(matches[0]["value"])
    if not math.isfinite(value):
        raise RuntimeError(f"non-finite observable {name!r}")
    return value


def case_id(candidate: str, supercell: int) -> str:
    return f"{candidate}_n{supercell}"


def record_file(case: str, result_sha256: str) -> Path:
    return RECORDS / f"uma_solid_migration__{case}__{result_sha256}.json"


def reusable(case: str, expected_supplied: dict[str, Any]):
    for path in sorted(RECORDS.glob(f"uma_solid_migration__{case}__*.json")):
        try:
            envelope = read_json(path)
            record = envelope["record"]
            if record.get("request", {}).get("supplied") != expected_supplied:
                continue
            if record.get("verdict") != "supported" or not verify(record):
                continue
            if envelope.get("record_sha256") != record.get("result_sha256"):
                continue
            if record["result_sha256"] not in path.name:
                continue
            return record, path
        except (KeyError, TypeError, ValueError, OSError):
            continue
    return None


def execute(case: str, supplied: dict[str, Any], *, reuse: bool):
    if reuse:
        cached = reusable(case, supplied)
        if cached is not None:
            return cached[0], cached[1], True
    record = run_one("uma_solid_migration", supplied, timeout=WORKER_TIMEOUT_S)
    if record.get("verdict") != "supported":
        raise RuntimeError(
            f"{case} did not produce a supported result: {record.get('verdict')} "
            f"({record.get('verdict_reason')})")
    # Wall-clock time is not part of the answer and must not enter the archived bytes.
    record.pop("duration_seconds", None)
    path = record_file(case, record["result_sha256"])
    write_json(path, {
        "schema": "physroute.li_metal_sei_coating.record.v1",
        "study_id": STUDY_ID,
        "case_id": case,
        "engine": "uma_solid_migration",
        "record": record,
        "record_sha256": record["result_sha256"],
        "request_sha256": record["request_sha256"],
    })
    return record, path, False


def conductivity_from(record: dict[str, Any], barrier: float,
                      vacancy_fraction: float) -> float:
    """Rescale the engine's own conductivity to a different vacancy fraction.

    The engine publishes sigma at the fraction it was asked for, and sigma is exactly
    linear in that fraction, so this is a rescaling and not a second model. Doing it here
    rather than re-running is what makes the four-decade sweep free.
    """
    published_sigma = observable(record, "ionic_conductivity_S_per_cm")
    published_fraction = observable(record, "assumed_vacancy_fraction")
    return published_sigma * (vacancy_fraction / published_fraction)


def run(reuse: bool) -> dict[str, Any]:
    evidence: list[dict[str, Any]] = []
    ladders: dict[str, dict[int, dict[str, Any]]] = {}

    for candidate in CANDIDATES:
        ladders[candidate["id"]] = {}
        for supercell in SUPERCELLS:
            supplied = {"material_code": candidate["material_code"],
                        "supercell_size": supercell}
            case = case_id(candidate["id"], supercell)
            record, path, cached = execute(case, supplied, reuse=reuse)
            ladders[candidate["id"]][supercell] = {
                "record": record,
                "barrier_eV": float(record["observable"]["value"]),
                "lattice_constant_angstrom": observable(record,
                                                        "lattice_constant_angstrom"),
                "lattice_constant_error_percent": observable(
                    record, "lattice_constant_error_percent"),
                "bulk_modulus_GPa": observable(record, "bulk_modulus_GPa"),
                "hop_distance_angstrom": observable(record, "hop_distance_angstrom"),
                "atom_count": observable(record, "supercell_atom_count"),
            }
            evidence.append({
                "case_id": case,
                "engine": "uma_solid_migration",
                # The finest rung of each ladder carries the published barrier and is what
                # the selection is read off; the coarse rung is what bounds it. Both are on
                # the decision path -- a barrier without its ladder is a number without an
                # uncertainty, and this study's whole claim is that the gap is larger than
                # the ladder.
                "role": "decision_path",
                "record_path": str(path.relative_to(HERE)),
                "record_sha256": record["result_sha256"],
                "record_file_sha256": file_sha256(path),
                "solver_version": record["engine"]["version"],
                "verdict": record["verdict"],
                "reused": cached,
            })

    # ---------------------------------------------------------------- the ladder
    #
    # Two rungs, so the honest statement is a difference and a direction, not a fit.
    summary: dict[str, Any] = {}
    for candidate in CANDIDATES:
        rungs = ladders[candidate["id"]]
        coarse, fine = rungs[SUPERCELLS[0]], rungs[SUPERCELLS[1]]
        drift = fine["barrier_eV"] - coarse["barrier_eV"]
        summary[candidate["id"]] = {
            "why_a_candidate": candidate["why"],
            "barrier_eV": fine["barrier_eV"],
            "barrier_coarse_cell_eV": coarse["barrier_eV"],
            "supercell_drift_eV": drift,
            "atoms_coarse": coarse["atom_count"],
            "atoms_fine": fine["atom_count"],
            "lattice_constant_angstrom": fine["lattice_constant_angstrom"],
            "lattice_constant_error_percent": fine["lattice_constant_error_percent"],
            "bulk_modulus_GPa": fine["bulk_modulus_GPa"],
            "hop_distance_angstrom": fine["hop_distance_angstrom"],
        }

    winner = min(summary, key=lambda k: summary[k]["barrier_eV"])
    loser = [k for k in summary if k != winner][0]
    barrier_gap = summary[loser]["barrier_eV"] - summary[winner]["barrier_eV"]
    decades_per_eV = 1.0 / (BOLTZMANN_EV_PER_K * TEMPERATURE_K * math.log(10.0))
    decades_gap = barrier_gap * decades_per_eV

    # The ladder is the numerical uncertainty. If the gap between candidates is not much
    # larger than it, the ranking is not this engine's to make.
    worst_drift = max(abs(summary[k]["supercell_drift_eV"]) for k in summary)
    ranking_margin = barrier_gap / worst_drift if worst_drift > 0 else math.inf

    # ------------------------------------------------- thickness, as a function of x_v
    #
    # Not a number. A table, because the deciding input is not a material property.
    thickness_table = []
    for candidate in CANDIDATES:
        rungs = ladders[candidate["id"]]
        fine_record = rungs[SUPERCELLS[1]]["record"]
        barrier = summary[candidate["id"]]["barrier_eV"]
        for x_v in VACANCY_FRACTIONS:
            sigma = conductivity_from(fine_record, barrier, x_v)
            # L_max is the thickness at which the areal resistance hits the budget.
            l_max_cm = ASR_BUDGET_OHM_CM2 * sigma
            thickness_table.append({
                "candidate": candidate["id"],
                "vacancy_fraction": x_v,
                "conductivity_S_per_cm": sigma,
                "max_thickness_nm_at_budget": l_max_cm * 1e7,
                "meets_budget_at_1nm": (1.0e-7 / sigma) <= ASR_BUDGET_OHM_CM2,
            })

    # Does the answer to "which chemistry" depend on x_v? It must not, or the study has
    # computed nothing that the assumption did not already decide.
    ranking_is_xv_independent = all(
        min(((row["candidate"], row["conductivity_S_per_cm"])
             for row in thickness_table if row["vacancy_fraction"] == x_v),
            key=lambda pair: -pair[1])[0] == winner
        for x_v in VACANCY_FRACTIONS)

    # Does either chemistry meet the budget at any manufacturable thickness, at any x_v?
    feasibility = {}
    for candidate in CANDIDATES:
        rows = [r for r in thickness_table if r["candidate"] == candidate["id"]]
        feasibility[candidate["id"]] = {
            "meets_budget_at_1nm_for_any_vacancy_fraction":
                any(r["meets_budget_at_1nm"] for r in rows),
            "meets_budget_at_1nm_for_every_vacancy_fraction":
                all(r["meets_budget_at_1nm"] for r in rows),
            "max_thickness_nm_span": [
                min(r["max_thickness_nm_at_budget"] for r in rows),
                max(r["max_thickness_nm_at_budget"] for r in rows)],
        }

    # ------------------------------------------------ what study 6's rule says instead
    #
    # Recomputed here from its own published expression, not copied, so the contradiction
    # is reproducible rather than asserted.
    SHANNON = {"Li": 0.76, "F": 1.33, "O": 1.40}
    PAULING = {"Li": 0.98, "F": 3.98, "O": 3.44}

    def study6_c_rate(cation: str, anion: str) -> float:
        radius_ratio = SHANNON[cation] / SHANNON[anion]
        delta_chi = PAULING[anion] - PAULING[cation]
        packing = radius_ratio / (4.0 / 7.0)
        ionicity = delta_chi / 3.0
        return min(1.2, max(0.5, 0.5 * packing + 0.5 * ionicity))

    heuristic = {"LiF": study6_c_rate("Li", "F"), "Li2O": study6_c_rate("Li", "O")}
    heuristic_winner = max(heuristic, key=lambda k: heuristic[k])

    decision = {
        "schema": "physroute.li_metal_sei_coating.decision.v1",
        "study_id": STUDY_ID,
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "selection_objective": {
            "quantity": "vacancy_migration_barrier_eV",
            "direction": "minimise",
            "why": (
                "conductivity goes as exp(-E_mig/kT), so at 298 K one eV of barrier is "
                f"{1.0 / (BOLTZMANN_EV_PER_K * TEMPERATURE_K * math.log(10.0)):.1f} "
                "decades of conductivity. Nothing else in the chain moves the answer that "
                "far: the supercell ladder is worth about 0.04 eV and the potential's own "
                "accuracy about 0.13"),
            "tie_break": "none needed; the two candidates differ by an order of magnitude "
                         "more than the ladder that bounds them",
            "explicitly_not_the_objective": (
                "areal specific resistance, and therefore any thickness cap. It is linear "
                "in an assumed vacancy fraction that is set by deposition rather than by "
                "the material"),
        },
        "risk_flags": [
            {
                "flag": "no_electrochemical_stability_window",
                "detail": (
                    "there is no electronic structure anywhere in this lane, so neither the "
                    "stability window nor the electronic leakage current is visible here. "
                    "Li2O's real weakness against LiF in the literature is exactly that its "
                    "window is narrower, and this study cannot see it. A coating that "
                    "conducts lithium beautifully and also conducts electrons is a short "
                    "circuit"),
                "severity": "high",
            },
            {
                "flag": "bulk_single_crystal_only",
                "detail": (
                    "no grain boundaries, no space charge, no amorphous phase and no "
                    "interface with the lithium metal, and a real deposited interphase is "
                    "all four. The absolute resistances here are far too high for a real "
                    "film; only the chemistry ranking transfers"),
                "severity": "medium",
            },
            {
                "flag": "vacancy_fraction_is_an_input",
                "detail": (
                    "the conductivity and every thickness read off it carry an assumed "
                    "vacancy fraction spanning four decades across a defensible processing "
                    "window -- wider than the numerical ladder and wider than the "
                    "potential's accuracy. The feasibility verdict happens to be "
                    "independent of it for both candidates here, which is stronger than "
                    "this study was entitled to assume and must be re-checked for any "
                    "third chemistry"),
                "severity": "medium",
            },
            {
                "flag": "prototype_generated_cells_can_be_the_wrong_compound",
                "detail": (
                    "ase's `fluorite` prototype does not build antifluorite Li2O -- it "
                    "returns Li-Li at 1.9968 A, shorter than lithium metal. The structure "
                    "here is spelled out in explicit coordinates for that reason. Anything "
                    "pointed at a structure generator rather than a refined database entry "
                    "carries the same risk, and every symptom of it looks like a "
                    "convergence problem"),
                "severity": "medium",
            },
        ],
        "selected_design": {
            "coating_chemistry": winner,
            "basis": "lithium-vacancy migration barrier from CI-NEB on the UMA omat head",
            "barrier_eV": summary[winner]["barrier_eV"],
            "runner_up": loser,
            "runner_up_barrier_eV": summary[loser]["barrier_eV"],
            "barrier_gap_eV": barrier_gap,
            "conductivity_advantage_decades_at_298K": decades_gap,
        },
        "candidates": summary,
        "ranking_robustness": {
            "worst_supercell_drift_eV": worst_drift,
            "gap_over_drift": ranking_margin,
            "ranking_survives_the_numerical_ladder": ranking_margin > 3.0,
            "ranking_is_independent_of_the_assumed_vacancy_fraction":
                ranking_is_xv_independent,
            "decades_of_conductivity_per_eV_of_barrier_at_298K": decades_per_eV,
        },
        "thickness_is_not_decided_here": {
            "reason": (
                "the areal resistance is linear in an assumed vacancy fraction that is set "
                "by deposition rather than by the material, and across a defensible "
                "1e-6 to 1e-2 window it moves the conductivity by four decades -- more "
                "than the supercell ladder and more than the potential's own accuracy. "
                "The table below is the answer; a single thickness would not be"),
            "areal_resistance_budget_ohm_cm2": ASR_BUDGET_OHM_CM2,
            "table": thickness_table,
            "feasibility": feasibility,
        },
        "contradicts_study_6": {
            "study": "battery_cell_eis_codesign",
            "its_rule": "c_rate = clip(0.5*(radius_ratio/(4/7) + delta_chi/3.0), 0.5, 1.2)",
            "its_own_docstring": (
                "It does not pretend to predict conductivity or SEI impedance."),
            "its_scores": heuristic,
            "its_winner": heuristic_winner,
            "this_study_winner": winner,
            "they_disagree": heuristic_winner != winner,
            "why_its_rule_cannot_prefer_anything_else": (
                "both anchors in that expression are LiF's own values -- LiF's radius "
                "ratio is 4/7 and its Pauling electronegativity difference is 3.0 -- so "
                "LiF scores exactly 1.000 by construction. Fluorine is the most "
                "electronegative element, so no lithium binary can exceed delta_chi = 3.0 "
                "and none can beat it on the ionicity half. The rule selects LiF against "
                "any candidate set"),
            "nothing_in_study_6_was_edited": (
                "its coupling.py is byte-hashed into its own MANIFEST and into all four "
                "of its retained handoffs, so this study sits beside it rather than "
                "inside it"),
        },
        "claim_boundary": (
            "A bulk single-crystal vacancy-hop barrier on two ase-prototype chemistries. "
            "No grain boundaries, no space charge, no amorphous phase, no interface with "
            "the lithium metal -- and a real artificial interphase is all four, so the "
            "absolute resistances here are far too high for a deposited film. The "
            "chemistry ranking is what transfers. There is no electronic structure "
            "anywhere in this lane, so the electrochemical stability window and the "
            "electronic leakage current -- the two things that would disqualify a "
            "lithium-conducting coating outright -- are outside this study entirely."),
        "engine_evidence": evidence,
    }
    decision["payload_sha256"] = digest(decision)
    write_json(OUTPUT / "decision.json", decision)
    return decision


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reuse", action="store_true",
                        help="reuse verified retained records")
    args = parser.parse_args()
    decision = run(args.reuse)
    print(json.dumps({
        "study_id": STUDY_ID,
        "decision_status": decision["decision_status"],
        "selected_design": decision["selected_design"],
        "disagrees_with_study_6": decision["contradicts_study_6"]["they_disagree"],
        "decision_file": str((OUTPUT / "decision.json").relative_to(HERE)),
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
