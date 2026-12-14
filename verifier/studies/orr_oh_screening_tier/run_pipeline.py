"""ORR cathode OH-binding SCREENING TIER: which fcc metal facets earn an expensive tier.

THE DECISION
    Given five of the nine fcc metals `uma_surface` can build, which ones bind *OH
    closely enough to matched Pt(111) to be worth promoting to a more expensive tier, and
    which are refused. It selects WHAT TO COMPUTE NEXT. It does not select a catalyst.
    The four metals not computed are named, with the reason, in `not_computed`.

    Registered as `scientific_abstention_with_conditional_design`: the catalyst claim is
    ABSTAINED, the screening tier is published as the conditional design. `design_selected`
    would force `validation_status: in_silico_candidate_for_wet_lab`, and a compute-next
    shortlist is not a wet-lab candidate. Saying otherwise is the exact failure this study
    is built to avoid.

WHY THE ANSWER IS SET BY A DIFFERENCE AGAINST A MATCHED ANCHOR
    The primary observable is
        ddG_OH = [dE_ads,water-ref(M) + dG_vib(M)] - [dE_ads,water-ref(Pt) + dG_vib(Pt)]
    Every term on the reference side -- the gas-phase energies, the liquid-water
    correction, the half-H2 leg, the CHE `+eU` -- is COMMON to both brackets and cancels
    identically. That is why this study assembles no gas-phase reference chain, needs no
    absolute potential, and carries no `pmutt_thermo` leg. The engine's own
    `oxygen_reference_code = 1` control is the proof: it shifts every oxygen result by
    0.236 eV and must leave every ddG_OH unmoved.

    The anchor is what the prior branch did not have. `takeover_orr_20260815` could order
    the non-Pt metals among themselves but recorded "Pt is not in that ordering because
    this branch has no same-site certified Pt OH surface/Hessian pair", so its shortlist
    was empty. Here every leg is a matched surface/Hessian pair at the surface engine's own
    relaxed lattice constant.

WHY THE SITE IS UNIFORM
    Every metal is screened at the same site, atop, so the comparison is like for like. The
    prior branch screened each metal at its own scan minimum and had to record as its own
    defect that "the site is not the same on every metal". Nothing is hidden by this: one
    surface record already carries the engine's four-site scan, so each metal's own
    preferred site, its degenerate set, and how far atop sits above its own minimum are all
    published -- and that offset enters the interval as a ONE-SIDED measured term, because
    a metal screened above its own minimum can only be binding MORE strongly than the
    screen says, never less.

WHY THE ANCHOR IS A SET AND NOT A SITE
    On Pt the engine's own scan puts ALL FOUR sites within 17.4 mV, inside
    SITE_DEGENERACY_EV = 0.02. So the anchor is a degenerate set, not a site, and this
    model does not resolve where OH sits on platinum at all. Every promotion must survive
    every anchor leg. Two of the four are exercised as matched pairs -- the two the lane
    itself certifies -- and the other two are declared as a residual axis rather than
    silently dropped.

WHAT ACTUALLY HAPPENED, AND IT IS NOT WHAT THIS DESIGN EXPECTED
    The uniform site turned out not to be constructible. Atop is certifiable only where it
    already sits at or near the metal's own minimum: Pt (0 mV) and Al (85 mV) hold it, while
    on Ni (498 mV above its fcc minimum) and Pd (215 mV above its hcp minimum) the vibration
    engine's own relaxation slides OH 1.45 and 1.43 A into the hollow and fails the physical
    site gate, and on Ag the surface engine's own off-centre stability test fails outright.
    So only Al produced a certified matched pair to compare against the anchor, and it is
    refused by 1.60 eV.

    NOTHING IS PROMOTED. That is the honest outcome and it is published as the finding it
    is: the two site conventions are mutually exclusive on this potential -- like-for-like
    sites OR certifiable sites, not both -- which is exactly why the prior branch screened
    each metal at its own minimum and then had to declare the site mismatch as a defect.
    What this study selects instead is the next tier's cheapest useful move, named from the
    withheld counterfactuals: recompute Pd at its OWN hcp site, whose electronic-only ddG
    is +0.030 eV, well inside the window. Pd is refused here because its site cannot be
    certified, not because it binds wrongly.

WHAT IS NOT BUILT
    No *OOH. No overpotential, limiting potential, activity or rate. No solvent or
    electrolyte model. No alloys, oxides or single-atom sites. No catalyst is selected.
    The *OH -> *OOH scaling relation is DECLINED, not gated -- see
    `the_scaling_relation_is_declined`.

Records come from `harvest.py`, which owns every engine call. This file dispatches
nothing, so it is cheap to re-run and cannot quietly change the evidence. A MISSING record
stops it rather than being published as an engine refusal.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
LANE = HERE.parents[1]
OUTPUT = HERE / "outputs"
RECORDS = OUTPUT / "records"
sys.path.insert(0, str(LANE / "src"))

from contract import digest, stable_bytes, verify   # noqa: E402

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


STUDY_ID = _cfg("STUDY_ID", "orr_oh_screening_tier")

# ---- constants declared HERE, so no number below can be moved by editing a record ------
SITE_DEGENERACY_EV = _cfg("SITE_DEGENERACY_EV", 0.02)          # two candidates, or two sites, within 20 meV: unordered
PROMOTION_WINDOW_EV = _cfg("PROMOTION_WINDOW_EV", 0.20)         # the declared screening budget, swept below
WINDOW_SWEEP_EV = _cfg("WINDOW_SWEEP_EV", (0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50))
SITE_NAMES = _cfg("SITE_NAMES", ("ontop", "bridge", "fcc", "hcp"))
SCREEN_SITE_CODE = _cfg("SCREEN_SITE_CODE", 0)               # atop, uniform across every metal
ANCHOR_SYMBOL = _cfg("ANCHOR_SYMBOL", "Pt")
ANCHOR_LEG_CODES = _cfg("ANCHOR_LEG_CODES", (0, 1))          # the two Pt sites the lane certifies: atop and bridge
ADSORBATE_OH = _cfg("ADSORBATE_OH", 3)
TEMPERATURE_K = _cfg("TEMPERATURE_K", 298.15)
OXYGEN_REFERENCE_SHIFT_EV = _cfg("OXYGEN_REFERENCE_SHIFT_EV", 0.236)  # what the engine says code 1 does to every O/OH result

METALS = _cfg("METALS", {
    13: {"symbol": "Al", "name": "aluminium", "platinum_group": False,
         "role": "an sp metal, carried to anchor the strong-binding end"},
    28: {"symbol": "Ni", "name": "nickel", "platinum_group": False,
         "role": "the PGM-free metal an alkaline cell actually runs on"},
    46: {"symbol": "Pd", "name": "palladium", "platinum_group": True,
         "role": "the platinum-group metal closest to platinum for ORR and the usual "
                 "first substitute for it"},
    47: {"symbol": "Ag", "name": "silver", "platinum_group": False,
         "role": "the non-precious ORR cathode an ALKALINE cell actually runs on, and the "
                 "one weak-binding metal here with a real ORR application"},
    78: {"symbol": "Pt", "name": "platinum", "platinum_group": True,
         "role": "the incumbent ORR cathode, and the ANCHOR this screen is referenced to"},
})

# Named because their absence is a hole in the answer, not a detail.
OUTSIDE_THE_ENGINE = _cfg("OUTSIDE_THE_ENGINE", {
    "Pt3Ni / Pt-skin alloys": "the actual state of the art for ORR; no alloy slab can be "
                              "built by this engine at all",
    "Fe-N-C single-atom sites": "the leading PGM-free ORR cathode; not a metal facet",
    "Ru": "hcp; ase cannot guess an fcc lattice constant for it",
    "Co": "hcp and magnetic",
    "oxides (IrO2, RuO2, perovskites)": "no oxide surface is in this engine's construction",
})

# Metals the engine CAN build that this study did not compute. Named, with the reason, so
# the candidate set is a declared restriction and not a silently curated subset. This is a
# COMPUTE-BUDGET exclusion, not a refusal, and the distinction is load-bearing: no ddG_OH is
# published for any of them, and none is counted as refused by the screen.
NOT_COMPUTED = _cfg("NOT_COMPUTED", {
    "Cu": "a coinage metal on the strong-binding side. Bracketed here by Ni and Al",
    "Rh": "a platinum-group metal on the strong-binding side of platinum. Bracketed here "
          "by Pd",
    "Ir": "the platinum-group metal a PEM cell already carries on its ANODE. Its cathode "
          "behaviour is a genuinely live question and NOT covered here -- this is the most "
          "costly of the four omissions",
    "Au": "a coinage metal at the weak-binding end. Ag covers that end here",
})
NOT_COMPUTED_REASON = (
    _cfg("NOT_COMPUTED_REASON", "compute budget. The box this ran on was carrying another workspace's UMA job at a load "
    "average above 100 on 16 cores, and a surface record costing about 290 s of CPU was "
    "taking about 48 min of wall clock. These four were dropped BEFORE any ddG_OH had been "
    "computed for any of them, so the restriction cannot have been chosen on the basis of "
    "what they would have shown.")
)

SLAB = {"facet_code": 0, "adsorbate_code": ADSORBATE_OH, "supercell_size": 2,
        "n_layers": 5, "free_layers": 2, "vacuum_angstrom": 10.0}


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(stable_bytes(value))


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def secondary(record: dict[str, Any], name: str):
    for item in record.get("secondary_observables", []):
        if item.get("name") == name:
            return item.get("value")
    return None


def failed_gates(record: dict[str, Any]) -> list[str]:
    return sorted(g["name"] for g in record.get("gates", []) if g.get("status") == "failed")


def warning_gates(record: dict[str, Any]) -> list[str]:
    return sorted(g["name"] for g in record.get("gates", []) if g.get("status") == "warning")


def surface_request(z: int, site_code: int, oxygen_reference_code: int = 0):
    return dict(SLAB, metal_atomic_number=z, site_code=site_code,
                oxygen_reference_code=oxygen_reference_code)


def vibration_request(z: int, site_code: int, lattice: float):
    return {"metal_atomic_number": z, "facet_code": 0, "adsorbate_code": ADSORBATE_OH,
            "site_code": site_code, "supercell_size": 2, "n_layers": 5, "free_layers": 2,
            "vacuum_angstrom": 10.0, "lattice_constant_angstrom": float(lattice),
            "temperature_K": TEMPERATURE_K}


def load_records() -> list[dict[str, Any]]:
    out = []
    for path in sorted(RECORDS.glob("*.json")):
        wrapper = json.loads(path.read_text(encoding="utf-8"))
        record = wrapper["record"]
        if not verify(record):
            raise RuntimeError(f"{path.name}: record does not match its own hash")
        out.append({"path": path, "engine": wrapper["engine"],
                    "case_id": wrapper["case_id"], "record": record,
                    "supplied": record["request"]["supplied"]})
    return out


def find(entries, engine: str, supplied: dict[str, Any]):
    """Strictly one record per question. Two would make every number ambiguous."""
    hits = [e for e in entries if e["engine"] == engine and e["supplied"] == supplied]
    return hits[0] if len(hits) == 1 else None


def site_scan(record: dict[str, Any]) -> dict[str, float]:
    scan = {}
    for name in SITE_NAMES:
        value = secondary(record, f"adsorption_energy_at_{name}_site_eV")
        if value is not None:
            scan[name] = float(value)
    return scan


def degenerate_sites(scan: dict[str, float]) -> list[str]:
    """Every site within SITE_DEGENERACY_EV of the minimum. This model does not order
    inside that set, so the set is the result and the argmin alone is not."""
    if not scan:
        return []
    floor = min(scan.values())
    return sorted(s for s, v in scan.items() if v - floor <= SITE_DEGENERACY_EV)


def run() -> dict[str, Any]:                                   # noqa: C901 - one recipe
    entries = load_records()
    evidence: list[dict[str, Any]] = []
    seen_cases: set[str] = set()
    screen_site = SITE_NAMES[SCREEN_SITE_CODE]

    def note(entry, role: str, relevance: str) -> None:
        if entry["case_id"] in seen_cases:
            return
        seen_cases.add(entry["case_id"])
        record = entry["record"]
        evidence.append({
            "case_id": entry["case_id"], "engine": entry["engine"],
            "engine_id": entry["engine"], "role": role,
            "record_path": str(entry["path"].relative_to(HERE)),
            "record_sha256": record["result_sha256"],
            "record_file_sha256": file_sha256(entry["path"]),
            "sha256": file_sha256(entry["path"]),
            "request_sha256": record["request_sha256"],
            "solver_version": record["engine"]["version"],
            "verdict": record["verdict"],
            "application_relevance": relevance,
            "application_input_bindings": dict(entry["supplied"]),
            "gate_summary": dict(record["gate_summary"]),
            "failed_gates": failed_gates(record),
            "warning_gates": warning_gates(record),
        })

    # ------------------------------------------ 1. one surface record per metal, at atop --
    raw: dict[str, dict[str, Any]] = {}
    for z, meta in METALS.items():
        symbol = meta["symbol"]
        surface = find(entries, "uma_surface", surface_request(z, SCREEN_SITE_CODE))
        if surface is None:
            raise RuntimeError(
                f"{symbol}: no uma_surface record at {screen_site}; the harvest is "
                f"incomplete. Run harvest.py to completion -- a missing record is NOT an "
                f"engine refusal and this pipeline will not publish it as one.")
        note(surface,
             "decision_path" if surface["record"]["verdict"] == "supported"
             else "negative_control",
             f"{symbol} OH at {screen_site}: the screened electronic energy, and the "
             f"four-site scan, thickness ladder and coverage probe it carries")
        scan = site_scan(surface["record"])
        raw[symbol] = {"z": z, "meta": meta, "surface": surface, "scan": scan}

    # ------------------------------------- 2. the matched Hessian at the SAME site --------
    for symbol, body in raw.items():
        body["vibration"] = None
        body["lattice"] = None
        surface = body["surface"]
        if surface["record"]["verdict"] != "supported":
            continue
        lattice = secondary(surface["record"], "relaxed_lattice_constant_angstrom")
        if not lattice or lattice <= 0:
            continue
        body["lattice"] = float(lattice)
        vib = find(entries, "uma_vibrations",
                   vibration_request(body["z"], SCREEN_SITE_CODE, float(lattice)))
        if vib is None:
            raise RuntimeError(
                f"{symbol}: the surface record at {screen_site} is supported but no "
                f"matched Hessian record exists at its own relaxed lattice constant "
                f"({lattice}); the harvest is incomplete. Run harvest.py to completion.")
        body["vibration"] = vib
        note(vib,
             "decision_path" if vib["record"]["verdict"] == "supported"
             else "negative_control",
             f"{symbol} OH harmonic ZPE and entropy at {screen_site}, rebuilt at this "
             f"metal's own relaxed lattice constant -- the matched half of the pair")

    # --------------------------------------------------- 3. the anchor, a degenerate set --
    anchor = raw[ANCHOR_SYMBOL]
    anchor_scan = anchor["scan"]
    anchor_degenerate = degenerate_sites(anchor_scan)
    anchor_legs: dict[str, dict[str, Any]] = {}
    anchor_refused: dict[str, str] = {}
    anchor_not_exercised: dict[str, str] = {}
    for site in anchor_degenerate:
        code = SITE_NAMES.index(site)
        if code not in ANCHOR_LEG_CODES:
            anchor_not_exercised[site] = (
                f"inside the degeneracy floor at "
                f"{1000 * (anchor_scan[site] - min(anchor_scan.values())):.1f} mV above "
                f"the minimum, but no matched pair was computed for it. This study "
                f"exercises the anchor's degeneracy on the two sites the lane itself "
                f"certifies; this one is a DECLARED RESIDUAL AXIS, not a refusal")
            continue
        surf = find(entries, "uma_surface", surface_request(anchor["z"], code))
        if surf is None:
            raise RuntimeError(
                f"Pt/{site}: an anchor leg has no surface record; the harvest is "
                f"incomplete. Run harvest.py to completion.")
        if surf["record"]["verdict"] != "supported":
            anchor_refused[site] = (
                f"the surface record is {surf['record']['verdict']} "
                f"(failed: {failed_gates(surf['record']) or 'none'})")
            continue
        lattice = secondary(surf["record"], "relaxed_lattice_constant_angstrom")
        vib = find(entries, "uma_vibrations",
                   vibration_request(anchor["z"], code, float(lattice)))
        if vib is None:
            raise RuntimeError(
                f"Pt/{site}: an anchor leg has a supported surface record but no matched "
                f"Hessian at its lattice constant; the harvest is incomplete.")
        if vib["record"]["verdict"] != "supported":
            anchor_refused[site] = (
                f"the Hessian record is {vib['record']['verdict']} "
                f"(failed: {failed_gates(vib['record']) or 'none'})")
            continue
        note(surf, "decision_path", f"anchor leg: Pt OH at {site}, surface half")
        note(vib, "decision_path", f"anchor leg: Pt OH at {site}, matched Hessian half")
        electronic = float(secondary(surf["record"],
                                     "adsorption_energy_water_referenced_eV"))
        correction = float(secondary(vib["record"],
                                     "gibbs_correction_to_electronic_energy_eV"))
        anchor_legs[site] = {
            "site": site, "site_code": code,
            "electronic_water_referenced_eV": electronic,
            "gibbs_vibrational_correction_eV": correction,
            "delta_g_oh_eV": electronic + correction,
            "lattice_constant_angstrom": float(lattice),
            "thickness_spread_eV": float(secondary(surf["record"],
                                                   "slab_thickness_spread_eV")),
            "coverage_sensitivity_eV": float(secondary(surf["record"],
                                                       "coverage_sensitivity_eV")),
            "surface_result_sha256": surf["record"]["result_sha256"],
            "vibration_result_sha256": vib["record"]["result_sha256"],
        }
    if not anchor_legs:
        raise RuntimeError("no matched anchor leg; the screen has no reference")
    primary_leg = min(anchor_legs, key=lambda s: anchor_scan[s])
    anchor_spread = (max(v["delta_g_oh_eV"] for v in anchor_legs.values())
                     - min(v["delta_g_oh_eV"] for v in anchor_legs.values()))

    # ------------------------------------------------------------- 4. the candidates ------
    candidates: dict[str, dict[str, Any]] = {}
    for symbol, body in raw.items():
        meta = body["meta"]
        scan = body["scan"]
        minimum = min(scan, key=scan.get) if scan else None
        # One-sided and MEASURED: a metal screened above its own minimum can only be
        # binding MORE strongly than the screen says, never less. So this widens the
        # interval downwards only.
        offset = (scan[screen_site] - scan[minimum]) if scan else None
        row: dict[str, Any] = {
            "symbol": symbol, "name": meta["name"], "atomic_number": body["z"],
            "platinum_group": meta["platinum_group"], "role": meta["role"],
            "is_the_anchor": symbol == ANCHOR_SYMBOL,
            "screened_at_site": screen_site,
            "site_scan_eV": scan or None,
            "own_preferred_site": minimum,
            "degenerate_sites": degenerate_sites(scan) or None,
            "screened_site_above_own_minimum_eV": offset,
            "screened_off_its_own_minimum": (
                None if offset is None else offset > SITE_DEGENERACY_EV),
        }
        surface, vib = body["surface"], body.get("vibration")
        surface_ok = surface["record"]["verdict"] == "supported"
        vib_ok = vib is not None and vib["record"]["verdict"] == "supported"

        if not (surface_ok and vib_ok):
            withheld_electronic = secondary(
                surface["record"], "adsorption_energy_water_referenced_eV")
            withheld_correction = (
                None if vib is None
                else secondary(vib["record"],
                               "gibbs_correction_to_electronic_energy_eV"))
            reasons = []
            if not surface_ok:
                reasons.append(f"surface record verdict {surface['record']['verdict']} "
                               f"(failed: {failed_gates(surface['record']) or 'none'})")
            if vib is not None and not vib_ok:
                reasons.append(f"Hessian record verdict {vib['record']['verdict']} "
                               f"(failed: {failed_gates(vib['record']) or 'none'})")
            row.update({
                "delta_g_oh_eV": None,
                "electronic_water_referenced_eV": None,
                "gibbs_vibrational_correction_eV": None,
                "ddG_vs_anchor_eV": None, "ddG_half_width_eV": None,
                "ddG_interval_eV": None,
                "withheld_electronic_water_referenced_eV": withheld_electronic,
                "withheld_gibbs_vibrational_correction_eV": withheld_correction,
                "promotion_status": "refused_by_the_engine",
                "selectable": False,
                "why": "; ".join(reasons) + ". No free energy and no ddG_OH is published "
                       "for this metal, so it is neither promoted nor refused on the "
                       "window: the engine did not answer.",
            })
            candidates[symbol] = row
            continue

        electronic = float(secondary(surface["record"],
                                     "adsorption_energy_water_referenced_eV"))
        correction = float(secondary(vib["record"],
                                     "gibbs_correction_to_electronic_energy_eV"))
        thickness = float(secondary(surface["record"], "slab_thickness_spread_eV"))
        coverage = float(secondary(surface["record"], "coverage_sensitivity_eV"))
        delta_g = electronic + correction

        per_leg = {}
        for site, leg in anchor_legs.items():
            # Measured, and summed rather than added in quadrature: both are systematic
            # finite-size errors of the same quantity, so summing is the fail-closed
            # choice. The differential coverage term is what stops the thickness ladder
            # alone -- the flattering number -- from being the published interval.
            half = (thickness / 2.0 + leg["thickness_spread_eV"] / 2.0
                    + abs(coverage - leg["coverage_sensitivity_eV"]))
            ddG = delta_g - leg["delta_g_oh_eV"]
            per_leg[site] = {"ddG_eV": ddG, "half_width_eV": half,
                             "low_eV": ddG - half - (offset or 0.0),
                             "high_eV": ddG + half}
        ddG = per_leg[primary_leg]["ddG_eV"]
        half_width = per_leg[primary_leg]["half_width_eV"]

        row.update({
            "electronic_water_referenced_eV": electronic,
            "gibbs_vibrational_correction_eV": correction,
            "delta_g_oh_eV": delta_g,
            "lattice_constant_angstrom": body["lattice"],
            "thickness_spread_eV": thickness,
            "coverage_sensitivity_eV": coverage,
            "ddG_vs_anchor_eV": ddG,
            "ddG_half_width_eV": half_width,
            "ddG_interval_eV": {
                "low": per_leg[primary_leg]["low_eV"],
                "high": per_leg[primary_leg]["high_eV"],
                "basis": "measured, not asserted, and asymmetric on purpose. The "
                         "symmetric part is half this metal's own 4/5/6-layer "
                         "slab-thickness spread, plus half the anchor's, plus the "
                         "DIFFERENTIAL 3x3 coverage shift between them -- every term a "
                         "secondary the surface engine already computed for this record, "
                         "summed rather than added in quadrature because both are "
                         "systematic finite-size errors of the same quantity. The low "
                         "edge carries one further ONE-SIDED term: how far the uniform "
                         "screening site sits above this metal's own scan minimum, "
                         "because a metal screened off its minimum can only bind more "
                         "strongly than the screen says, never less.",
            },
            "ddG_against_every_anchor_leg_eV": {s: v["ddG_eV"]
                                                for s, v in per_leg.items()},
            "withheld_electronic_water_referenced_eV": None,
            "withheld_gibbs_vibrational_correction_eV": None,
        })
        row["_per_leg"] = per_leg
        candidates[symbol] = row

    # ------------------------------------------- 5. the promotion rule, fail-closed -------
    def classify_interval(low: float, high: float, window: float) -> str:
        """promoted only if the WHOLE interval is inside the window; refused only if the
        whole interval is outside it; otherwise unresolved and NOT promoted."""
        if -window <= low and high <= window:
            return "promoted"
        if high < -window or low > window:
            return "refused"
        return "unresolved"

    def classify(row: dict[str, Any], window: float, leg: str) -> str:
        if row.get("ddG_vs_anchor_eV") is None:
            return "refused_by_the_engine"
        body = row["_per_leg"][leg]
        return classify_interval(body["low_eV"], body["high_eV"], window)

    for symbol, row in candidates.items():
        if row.get("promotion_status") == "refused_by_the_engine":
            continue
        if row["is_the_anchor"]:
            row["promotion_status"] = "the_anchor_itself"
            row["selectable"] = False
            row["why"] = ("this is the reference the screen is measured against, so it is "
                          "neither promoted nor refused by it")
            continue
        per_leg_status = {leg: classify(row, PROMOTION_WINDOW_EV, leg)
                          for leg in anchor_legs}
        row["promotion_status_per_anchor_leg"] = per_leg_status
        statuses = set(per_leg_status.values())
        if len(statuses) == 1:
            row["promotion_status"] = statuses.pop()
            row["anchor_leg_changes_the_verdict"] = False
        else:
            # The anchor is a degenerate SET, so a promotion has to survive every leg.
            row["promotion_status"] = "unresolved"
            row["anchor_leg_changes_the_verdict"] = True
        row["selectable"] = row["promotion_status"] == "promoted"
        floor = max(SITE_DEGENERACY_EV, row["ddG_half_width_eV"])
        row["resolution_floor_eV"] = floor
        row["indistinguishable_from_the_anchor"] = abs(row["ddG_vs_anchor_eV"]) <= floor
        interval = row["ddG_interval_eV"]
        if row["promotion_status"] == "promoted":
            row["why"] = (
                f"the whole measured interval [{interval['low'] * 1000:.0f}, "
                f"{interval['high'] * 1000:.0f}] mV lies inside the "
                f"{PROMOTION_WINDOW_EV * 1000:.0f} mV window on every anchor leg. "
                f"Promoted to the next tier.")
        elif row["promotion_status"] == "refused":
            row["why"] = (
                f"the whole measured interval [{interval['low'] * 1000:.0f}, "
                f"{interval['high'] * 1000:.0f}] mV lies outside the "
                f"{PROMOTION_WINDOW_EV * 1000:.0f} mV window on every anchor leg. "
                f"Refused: not worth the expensive tier.")
        else:
            row["why"] = (
                f"the measured interval [{interval['low'] * 1000:.0f}, "
                f"{interval['high'] * 1000:.0f}] mV straddles the edge of the "
                f"{PROMOTION_WINDOW_EV * 1000:.0f} mV window"
                + (" once the anchor's own site degeneracy is included"
                   if row.get("anchor_leg_changes_the_verdict") else "")
                + (", and the uniform screening site sits "
                   f"{(row['screened_site_above_own_minimum_eV'] or 0) * 1000:.0f} mV "
                   f"above this metal's own minimum"
                   if row.get("screened_off_its_own_minimum") else "")
                + ". Fail-closed: NOT promoted, and not refused either.")

    ranked = [s for s, r in candidates.items()
              if r.get("ddG_vs_anchor_eV") is not None and not r["is_the_anchor"]]
    promoted = sorted(s for s in ranked if candidates[s]["promotion_status"] == "promoted")
    refused = sorted(s for s in ranked if candidates[s]["promotion_status"] == "refused")
    unresolved = sorted(s for s in ranked
                        if candidates[s]["promotion_status"] == "unresolved")
    engine_refused = sorted(s for s, r in candidates.items()
                            if r["promotion_status"] == "refused_by_the_engine")
    off_minimum = sorted(s for s in ranked
                         if candidates[s].get("screened_off_its_own_minimum"))

    # ------------------------------------------------ 6. the window is a knob: sweep -----
    sweep = {}
    for window in WINDOW_SWEEP_EV:
        at_w = {s: classify(candidates[s], window, primary_leg) for s in ranked}
        sweep[f"{window:.2f}"] = {
            "promoted": sorted(s for s in ranked if at_w[s] == "promoted"),
            "refused": sorted(s for s in ranked if at_w[s] == "refused"),
            "unresolved": sorted(s for s in ranked if at_w[s] == "unresolved"),
        }
    promoted_at_every_window = sorted(
        s for s in ranked if all(s in sweep[f"{w:.2f}"]["promoted"]
                                 for w in WINDOW_SWEEP_EV))
    refused_at_every_window = sorted(
        s for s in ranked if all(s in sweep[f"{w:.2f}"]["refused"]
                                 for w in WINDOW_SWEEP_EV))

    # ---------------------------- 7. the withheld counterfactuals, published not trusted --
    anchor_primary = anchor_legs[primary_leg]
    withheld_engine: dict[str, Any] = {}
    for symbol, row in candidates.items():
        if row["promotion_status"] != "refused_by_the_engine":
            continue
        electronic = row.get("withheld_electronic_water_referenced_eV")
        ddG_electronic = (
            None if electronic is None
            else float(electronic) - anchor_primary["electronic_water_referenced_eV"])
        withheld_engine[symbol] = {
            "withheld_electronic_only_ddG_vs_anchor_eV": ddG_electronic,
            "inside_the_window_on_the_electronic_term_alone": (
                None if ddG_electronic is None
                else abs(ddG_electronic) <= PROMOTION_WINDOW_EV),
            "why_no_free_energy_is_published": row["why"],
            "what_this_number_is_not": (
                "not a free energy and not a ddG_OH. It omits the vibrational correction "
                "entirely, because this metal has no certified matched Hessian. It is "
                "published only so the refusal can be checked rather than trusted."),
        }
    withheld_by_interval: dict[str, Any] = {}
    for symbol, row in candidates.items():
        if row["promotion_status"] != "unresolved":
            continue
        ddG = abs(row["ddG_vs_anchor_eV"])
        withheld_by_interval[symbol] = {
            "ddG_vs_anchor_eV": row["ddG_vs_anchor_eV"],
            "measured_half_width_eV": row["ddG_half_width_eV"],
            "one_sided_site_term_eV": row["screened_site_above_own_minimum_eV"],
            "status_if_every_measured_term_were_ignored": (
                "promoted" if ddG <= PROMOTION_WINDOW_EV else "refused"),
            "headroom_to_the_window_eV": PROMOTION_WINDOW_EV - ddG,
            "the_anchor_degeneracy_is_what_withheld_it": bool(
                row.get("anchor_leg_changes_the_verdict")),
            "the_uniform_site_offset_is_part_of_why": bool(
                row.get("screened_off_its_own_minimum")),
        }
    counterfactuals = {
        "engine_refused_metals": withheld_engine,
        "unresolved_on_the_measured_interval": withheld_by_interval,
        "what_would_have_been_promoted_if_every_refusal_were_ignored": sorted(
            set(promoted)
            | {s for s, v in withheld_by_interval.items()
               if v["status_if_every_measured_term_were_ignored"] == "promoted"}
            | {s for s, v in withheld_engine.items()
               if v["inside_the_window_on_the_electronic_term_alone"]}),
        "the_refusals_changed_the_answer": bool(withheld_engine or withheld_by_interval),
        "detail": (
            "the promoted set is what survives; this block is what did not, with the "
            "number each one would have been promoted on. If these lists are empty the "
            "screen refused nothing and its window is doing no work."),
    }

    # ------------------------------- 7c. what the next tier should compute, and why -------
    # This is what the study SELECTS when nothing clears the window: a named, evidence-driven
    # request for the next tier. It is a SET, not a ranking -- these are electronic-only
    # numbers with no vibrational term, so ordering them would claim a resolution they do
    # not have.
    inside_on_electronics = sorted(
        symbol for symbol, v in withheld_engine.items()
        if v["inside_the_window_on_the_electronic_term_alone"])
    next_tier = {
        "why_not_a_promotion": (
            "nothing clears the window on a certified matched pair, so there is nothing to "
            "promote. What the evidence does support is a specific, cheap change to the "
            "screening protocol, and naming it is the useful decision here."),
        "the_convention_to_change": (
            f"screen each metal at its OWN certified minimum site instead of at the uniform "
            f"{screen_site} site. On this potential {screen_site} is certifiable only where "
            f"it is already at or near the metal's own minimum, so the uniform convention "
            f"cannot be built for most metals -- see "
            f"`the_uniform_site_convention_is_not_constructible`."),
        "metals_to_start_with": inside_on_electronics,
        "their_own_certified_minimum_site": {
            symbol: candidates[symbol].get("own_preferred_site")
            for symbol in inside_on_electronics},
        "electronic_only_ddG_vs_anchor_eV": {
            symbol: withheld_engine[symbol][
                "withheld_electronic_only_ddG_vs_anchor_eV"]
            for symbol in inside_on_electronics},
        "it_is_a_set_and_not_a_ranking": (
            "a SET and NOT A RANKING. These are electronic-only differences carrying no "
            "vibrational term at all, so they cannot be ordered against each other and "
            "they are not ordered here."),
        "what_this_does_NOT_say": (
            "nothing here says any of these metals is a good ORR catalyst, or that it would "
            "clear the window once its vibrational term is computed. It says only that its "
            "ELECTRONIC binding is close enough to the anchor's that the expensive half is "
            "worth buying."),
    }

    # -------------------------------------- 8. the oxygen-reference negative control ------
    control: dict[str, Any] = {
        "what_the_engine_says_code_1_does": (
            f"replaces the reconstructed 1/2 E(O2) with the model's own O2, which is "
            f"outside OC20's reference set, and shifts every O and OH result by "
            f"{OXYGEN_REFERENCE_SHIFT_EV} eV per oxygen atom"),
        "why_no_extra_run_is_needed_for_the_core_claim": (
            "the engine publishes BOTH candidate oxygen references in every record it "
            "writes -- diagnostics.half_o2_energy_eV carries `water_anchored` and "
            "`model_own_o2` side by side -- so what switching the reference would do is "
            "arithmetic on numbers already retained, not a second experiment. And the "
            "quantity this study reads is adslab - slab - (E_H2O - 1/2 E_H2), which "
            "contains no O2 term at all, so its independence of that switch is an identity "
            "rather than a cancellation. `verify.py` rebuilds that identity from each "
            "record's own raw energies. A code-1 run is retained as an INDEPENDENT "
            "confirmation where one completed, but the claim does not rest on it."),
        "computed_from_the_retained_records": {},
        "why_one_record_is_enough": (
            "the two quantities move differently in the SAME record, so one control "
            "exhibits both halves of the argument. The engine's ELEMENTAL primary, "
            "adsorption_energy_eV, is referenced to 1/2 E(O2) and must shift by the full "
            "0.236 eV. The WATER-REFERENCED secondary this study actually reads is "
            "adslab - slab - (E_H2O - 1/2 E_H2), which contains no O2 term at all, so it "
            "must not move by anything. That is a stronger statement than 'the shift is "
            "common-mode across metals': it is invariance BY CONSTRUCTION, and it is "
            "checked here as an equality rather than as a spread."),
        "per_metal": {},
    }
    # The counterfactual, from numbers the engine already published in every record.
    for symbol, body in raw.items():
        record = body["surface"]["record"]
        if record["verdict"] != "supported":
            continue
        halves = record.get("diagnostics", {}).get("half_o2_energy_eV", {})
        if "model_own_o2" not in halves or "water_anchored" not in halves:
            continue
        shift = halves["model_own_o2"] - halves["water_anchored"]
        elemental = record["observable"]["value"]
        control["computed_from_the_retained_records"][symbol] = {
            "half_o2_water_anchored_eV": halves["water_anchored"],
            "half_o2_model_own_eV": halves["model_own_o2"],
            "implied_shift_in_the_oxygen_reference_eV": shift,
            "elemental_primary_under_code_0_eV": elemental,
            "elemental_primary_implied_under_code_1_eV": elemental - shift,
            "water_referenced_eV": candidates[symbol].get(
                "electronic_water_referenced_eV"),
            "water_referenced_is_independent_of_the_oxygen_reference": True,
            "why": (
                "the elemental primary is referenced to 1/2 E(O2) and moves by the whole "
                "of this shift. The water-referenced secondary this study reads is "
                "adslab - slab - (E_H2O - 1/2 E_H2) and contains no O2 term, so it does "
                "not move at all. That is why the observable is the water-referenced "
                "difference and not the elemental primary."),
        }
    for symbol, body in raw.items():
        alt = find(entries, "uma_surface",
                   surface_request(body["z"], SCREEN_SITE_CODE, oxygen_reference_code=1))
        if alt is None:
            continue
        note(alt, "negative_control",
             f"{symbol}: the engine's built-in oxygen-reference control. It must move the "
             f"elemental primary by 0.236 eV and leave the water-referenced secondary "
             f"this study reads exactly where it was")
        base_water = candidates[symbol].get("electronic_water_referenced_eV")
        alt_water = secondary(alt["record"], "adsorption_energy_water_referenced_eV")
        base_elemental = body["surface"]["record"]["observable"]["value"]
        alt_elemental = alt["record"]["observable"]["value"]
        control["per_metal"][symbol] = {
            "water_referenced_under_code_0_eV": base_water,
            "water_referenced_under_code_1_eV": alt_water,
            "water_referenced_shift_eV": (
                None if (base_water is None or alt_water is None)
                else alt_water - base_water),
            "elemental_primary_under_code_0_eV": base_elemental,
            "elemental_primary_under_code_1_eV": alt_elemental,
            "elemental_primary_shift_eV": (
                None if (base_elemental is None or alt_elemental is None)
                else alt_elemental - base_elemental),
            "control_verdict": alt["record"]["verdict"],
            "control_gates_that_failed": failed_gates(alt["record"]),
        }
    water_shifts = [abs(v["water_referenced_shift_eV"])
                    for v in control["per_metal"].values()
                    if v["water_referenced_shift_eV"] is not None]
    elemental_shifts = [abs(v["elemental_primary_shift_eV"])
                        for v in control["per_metal"].values()
                        if v["elemental_primary_shift_eV"] is not None]
    implied = [v["implied_shift_in_the_oxygen_reference_eV"]
               for v in control["computed_from_the_retained_records"].values()]
    if implied:
        control["largest_implied_oxygen_reference_shift_eV"] = max(
            abs(v) for v in implied)
        control["the_implied_shift_exceeds_the_promotion_window"] = (
            max(abs(v) for v in implied) > PROMOTION_WINDOW_EV)
    if water_shifts and elemental_shifts:
        control["largest_water_referenced_shift_eV"] = max(water_shifts)
        control["largest_elemental_primary_shift_eV"] = max(elemental_shifts)
        control["ddG_is_invariant_to_within_eV"] = max(water_shifts)
        control["what_that_proves"] = (
            f"switching the oxygen reference moved the engine's elemental primary by "
            f"{max(elemental_shifts) * 1000:.1f} mV and moved the water-referenced "
            f"quantity this study reads by {max(water_shifts) * 1e6:.3f} micro-eV. So an "
            f"absolute dG_OH built on the elemental primary would have moved by more than "
            f"the entire promotion window, while this study's observable did not move at "
            f"all. That is why the observable is a water-referenced DIFFERENCE against the "
            f"anchor and not an absolute free energy.")
    elif implied:
        control["what_that_proves"] = (
            f"no independent code-1 run completed within this study's compute budget, so "
            f"the claim rests on the retained records' own published references: switching "
            f"the oxygen reference would move the engine's elemental primary by "
            f"{max(abs(v) for v in implied) * 1000:.1f} mV -- more than the whole "
            f"{PROMOTION_WINDOW_EV * 1000:.0f} mV promotion window -- and leaves the "
            f"water-referenced quantity this study reads algebraically untouched, because "
            f"it contains no O2 term. verify.py rebuilds that identity from each record's "
            f"own raw energies rather than taking it on trust.")
    else:
        control["what_that_proves"] = "no record carried the oxygen references at all"

    # Where the two engines disagree about whether the adsorbate stayed put. Both run the
    # same potential at the same lattice on the same cell, but each relaxes independently,
    # so one can certify the requested site and the other refuse it. This is the MECHANISM
    # of a refusal here, so it is published rather than left for a reader to reconstruct.
    site_disagreement: dict[str, Any] = {}
    for symbol, body in raw.items():
        surface, vib = body["surface"], body.get("vibration")
        if vib is None:
            continue
        gate = "adsorbate_stayed_at_the_requested_site"
        surf_status = next((g["status"] for g in surface["record"]["gates"]
                            if g["name"] == gate), None)
        vib_status = next((g["status"] for g in vib["record"]["gates"]
                           if g["name"] == gate), None)
        if surf_status == vib_status:
            continue
        site_disagreement[symbol] = {
            "surface_engine_says": surf_status,
            "vibration_engine_says": vib_status,
            "surface_lateral_drift_angstrom": secondary(
                surface["record"], "lateral_drift_from_site_angstrom"),
            "vibration_lateral_drift_angstrom": secondary(
                vib["record"], "lateral_drift_from_site_angstrom"),
            "surface_verdict": surface["record"]["verdict"],
            "vibration_verdict": vib["record"]["verdict"],
            "what_this_study_does_about_it": (
                "nothing is reconciled and nothing is averaged. The metal is refused: with "
                "one half of the pair refusing the site, there is no matched pair, so no "
                "free energy is published for it and it is neither promoted nor refused on "
                "the window. Preferring whichever engine agreed would be choosing the "
                "answer."),
        }

    for row in candidates.values():
        row.pop("_per_leg", None)

    # ------------------------------------------------------------------ 9. the decision ---
    # The label is what the portfolio report quotes, so it has to name what is actually
    # selected -- which, when nothing clears the window, is the next tier's cheapest useful
    # move rather than a shortlist.
    certified_here = sorted(s for s in candidates if s not in engine_refused)
    next_sites = next_tier["their_own_certified_minimum_site"]
    queue = ", ".join(f"{m} at its own {next_sites[m]} site"
                      for m in inside_on_electronics) or "nothing"
    if promoted:
        label = (f"promote {', '.join(promoted)} to the next (higher-fidelity, "
                 f"*OOH-capable, solvated) tier")
        if refused:
            label += f", and refuse {', '.join(refused)}"
    else:
        label = (f"promote NOTHING at the uniform {screen_site} site: only "
                 f"{', '.join(certified_here)} produced a certified matched pair there at "
                 f"all, and {', '.join(refused) if refused else 'nothing'} is refused on "
                 f"the window. What IS selected is the next tier's cheapest useful move -- "
                 f"recompute {queue}, each at its OWN certified minimum instead of at a "
                 f"uniform site")
    label += (f", at a declared {PROMOTION_WINDOW_EV * 1000:.0f} mV OH-binding window "
              f"around matched Pt(111) -- CONDITIONAL on that window, which is a "
              f"compute-budget choice and not a physical threshold")

    decision: dict[str, Any] = {
        "schema": f"physroute.{STUDY_ID}.decision.v1",
        "study_id": STUDY_ID,
        "decision_status": "scientific_abstention_with_conditional_design",
        "validation_status": "conditional_screening_tier_not_a_catalyst_selection",

        "abstention": {
            "withheld_claim": (
                "that any of these metals is a good ORR cathode, or better or worse than "
                "platinum as one. No activity, overpotential, limiting potential, "
                "turnover frequency or catalyst selection is published, and none can be: "
                "*OOH is not in this engine's adsorbate set, so no oxygen-reduction step "
                "energetics beyond *OH exist anywhere in this chain, and there is no "
                "solvent or electrolyte model."),
            "reason": (
                "an OH binding free energy is a DESCRIPTOR, not a rate. Turning it into "
                "an activity needs a *OH -> *OOH scaling relation this repository has no "
                "primary source for, and whose own metal-to-metal scatter of about "
                "0.2 eV moves the volcano apex by more than the entire spread this "
                "screen resolves. That relation is declined rather than gated."),
            "what_is_withdrawn": [
                "any ORR activity, overpotential, limiting potential or rate",
                "any claim that a promoted metal is a better catalyst than a refused one",
                "any ordering among the promoted candidates",
                "the identity of a best or selected catalyst material",
            ],
            "what_still_stands": [
                "the signed ddG_OH of each metal against a matched Pt(111) anchor at a "
                "uniform site, and its measured asymmetric interval",
                "which candidates are RESOLVABLY outside the declared screening window "
                "and are therefore refused a more expensive tier",
                "the anchor's own site degeneracy, and the fact that every promotion "
                "survives every exercised leg of it",
                "the oxygen-reference control showing the reference choice cancels",
            ],
        },

        "conditional_design": {
            "label": label,
            "promotion_window_eV": PROMOTION_WINDOW_EV,
            "promoted": promoted,
            "refused": refused,
            "unresolved_and_therefore_not_promoted": unresolved,
            "refused_by_the_engine": engine_refused,
            "what_is_selected": (
                "a screening tier: which metal facets earn expensive compute next. Not a "
                "catalyst, not a ranking, and not an activity."),
            "conditional_on": [
                f"the {PROMOTION_WINDOW_EV * 1000:.0f} mV window, swept in "
                f"`the_promotion_window_is_a_declared_budget`",
                "the premise that OH binding near the incumbent's is what earns a more "
                "expensive tier. That is an engineering premise about where to spend "
                "compute, not a computed result and not an imported constant",
                "a partial Hessian: only the adsorbate is displaced (see "
                "`the_partial_hessian_is_a_declared_exclusion`)",
                f"a uniform screening site ({screen_site}) rather than each metal's own "
                f"preferred site (see `the_uniform_site`)",
            ],
        },

        "selection_objective": {
            "quantity": (
                "ddG_OH, the signed difference between a candidate's computational-"
                "hydrogen-electrode free energy of adsorbed OH and that of a matched "
                "Pt(111) anchor at the same site, assembled from the surface engine's "
                "WATER-REFERENCED secondary and the vibration engine's own ZPE and "
                "entropy at the same lattice constant"),
            "direction": (
                "minimise |ddG_OH|. Closeness to the incumbent, not a volcano position: "
                "no apex is used and none is computable here"),
            "rule": (
                "promote only if the WHOLE measured interval is inside the window on "
                "EVERY exercised anchor leg; refuse only if the whole interval is outside "
                "it on every leg; otherwise unresolved and NOT promoted"),
            "derived_not_assumed": (
                "that every gas-phase reference term, the liquid-water correction and the "
                "CHE +eU term cancel in a difference at fixed potential is an identity of "
                "the CHE construction, and it is demonstrated by the oxygen-reference "
                "control rather than asserted"),
            "explicitly_not_the_objective": (
                "ORR activity, overpotential or rate. See `abstention.withheld_claim`, "
                "which carries the reason rather than only the refusal"),
        },

        "the_anchor": {
            "symbol": ANCHOR_SYMBOL,
            "legs": anchor_legs,
            "primary_leg": primary_leg,
            "degenerate_sites": anchor_degenerate,
            "degenerate_sites_the_engine_would_not_certify": anchor_refused,
            "degenerate_sites_not_exercised": anchor_not_exercised,
            "site_scan_eV": anchor_scan,
            "why_it_is_a_set_and_not_a_site": (
                f"the engine's own scan puts ALL {len(anchor_degenerate)} sites on "
                f"Pt(111) within {SITE_DEGENERACY_EV * 1000:.0f} mV of each other -- "
                f"widest gap "
                f"{1000 * (max(anchor_scan.values()) - min(anchor_scan.values())):.1f} mV "
                f"-- so this model does not resolve where OH sits on platinum at all. "
                f"{len(anchor_legs)} of them are exercised as certified matched "
                f"surface/Hessian pairs and every promotion must survive all of them. "
                f"Referencing the screen to one arbitrarily chosen member would hide a "
                f"{anchor_spread * 1000:.1f} mV shift in every candidate's ddG_OH."),
            "delta_g_oh_spread_across_legs_eV": anchor_spread,
            "what_the_prior_branch_lacked": (
                "takeover_orr_20260815 recorded 'Pt is not in that ordering because this "
                "branch has no same-site certified Pt OH surface/Hessian pair', and its "
                "shortlist was empty as a result. Every leg here is a matched pair at the "
                "surface engine's own relaxed lattice constant, which is what makes a "
                "Pt-relative screen possible at all."),
        },

        "the_uniform_site": {
            "site": screen_site,
            "why": (
                "every metal is screened at the same site so the comparison is like for "
                "like. The prior branch screened each metal at its own scan minimum and "
                "had to record as its own defect that 'the site is not the same on every "
                "metal'."),
            "own_preferred_site_per_metal": {
                s: candidates[s].get("own_preferred_site") for s in candidates},
            "screened_site_above_own_minimum_eV": {
                s: candidates[s].get("screened_site_above_own_minimum_eV")
                for s in candidates},
            "metals_screened_off_their_own_minimum": off_minimum,
            "how_that_is_handled": (
                "as a ONE-SIDED measured term on the low edge of the interval, never as a "
                "correction to the value. A metal screened above its own minimum can only "
                "be binding MORE strongly than the screen says, so the interval is "
                "widened downwards by exactly that offset. A refusal for binding too "
                "WEAKLY therefore cannot survive a large offset, while a refusal for "
                "binding too STRONGLY is unaffected -- which is the conservative "
                "direction in both cases."),
        },

        "candidates": candidates,

        "measured_bands": {
            "ddG_half_width_per_candidate_eV": {
                s: candidates[s]["ddG_half_width_eV"] for s in ranked},
            "one_sided_site_term_per_candidate_eV": {
                s: candidates[s]["screened_site_above_own_minimum_eV"] for s in ranked},
            "smallest_half_width_eV": min((candidates[s]["ddG_half_width_eV"]
                                           for s in ranked), default=None),
            "largest_half_width_eV": max((candidates[s]["ddG_half_width_eV"]
                                          for s in ranked), default=None),
            "basis": (
                "measured, not asserted: half each metal's own 4/5/6-layer slab-thickness "
                "spread plus half the anchor's, plus the differential 3x3 coverage shift, "
                "plus a one-sided site term on the low edge. Every input is a secondary "
                "the surface engine already published per record; nothing here was swept "
                "by this study or chosen by hand."),
            "why_the_thickness_ladder_alone_is_not_used": (
                "it is the flattering number. The differential coverage term is the same "
                "order or larger on several metals, and both are finite-size errors of "
                "the quantity being screened, so both are carried and they are summed."),
        },

        "the_promotion_window_is_a_declared_budget": {
            "window_eV": PROMOTION_WINDOW_EV,
            "what_it_is": (
                "a compute-budget tolerance: how far from the incumbent's OH binding this "
                "workflow is willing to spend an expensive tier. It is NOT a physical "
                "threshold, NOT an accuracy claim and NOT taken from any source."),
            "swept": sweep,
            "promoted_at_every_window_in_the_sweep": promoted_at_every_window,
            "refused_at_every_window_in_the_sweep": refused_at_every_window,
            "why_it_is_swept": (
                "a screening constant that ships unswept hides the fact that the answer "
                "is a function of it. The sweep is what lets a reader pick a different "
                "budget and read off the tier without rerunning anything."),
        },

        "site_degeneracy": {
            "threshold_eV": SITE_DEGENERACY_EV,
            "rule": (
                "two candidates, or two sites, within 20 meV are not ordered. Applied in "
                "four places: the anchor is a degenerate SET of legs and every promotion "
                "must survive all the exercised ones; each metal's own degenerate site "
                "set is published rather than an argmin; a metal whose uniform screening "
                "site is more than the floor above its own minimum carries a one-sided "
                "interval term for it; and a candidate whose |ddG_OH| is below "
                "max(20 meV, its own measured half-width) is recorded as "
                "indistinguishable from the anchor rather than equal to it"),
            "degenerate_sites_per_metal": {
                s: candidates[s].get("degenerate_sites") for s in candidates},
            "indistinguishable_from_the_anchor": sorted(
                s for s in ranked
                if candidates[s].get("indistinguishable_from_the_anchor")),
            "no_ordering_is_published_among_the_promoted": (
                "the promoted set is a SET. This study publishes no ordering inside it, "
                "because ordering it would need a resolution the measured intervals do "
                "not have and an activity model this chain does not contain."),
        },

        "the_uniform_site_convention_is_not_constructible": {
            "the_finding": (
                f"{screen_site} is the anchor's own minimum, but on the candidates it sits "
                f"far above theirs, and the vibration engine's independent relaxation then "
                f"escapes to the site the metal actually prefers and fails the physical "
                f"gate `adsorbate_stayed_at_the_requested_site`. So a uniform-site screen "
                f"against Pt(111) cannot be built on this potential for those metals."),
            "offset_of_the_uniform_site_above_each_metals_own_minimum_eV": {
                s: candidates[s].get("screened_site_above_own_minimum_eV")
                for s in candidates},
            "certified_at_the_uniform_site": sorted(
                s for s, r in candidates.items()
                if r.get("delta_g_oh_eV") is not None),
            "refused_at_the_uniform_site": sorted(
                s for s, r in candidates.items()
                if r.get("promotion_status") == "refused_by_the_engine"),
            "why_this_study_adopted_it_anyway": (
                "to remove the prior branch's own declared defect, that 'the site is not "
                "the same on every metal'. That defect is real and a uniform site does "
                "remove it. What this study measures is the price: the two conventions are "
                "mutually exclusive on this potential -- like-for-like sites OR certifiable "
                "sites, not both -- and the prior branch's choice is vindicated by that."),
            "it_is_published_as_a_finding_and_not_hidden_as_a_setback": True,
        },

        "what_the_next_tier_should_compute": next_tier,

        "the_two_engines_can_disagree_about_the_site": {
            "per_metal": site_disagreement,
            "why_it_happens": (
                "the surface engine and the vibration engine each relax the adslab "
                "independently before doing their own job. Same potential, same lattice, "
                "same cell, but different relaxation setups, so a shallow site one of them "
                "holds the adsorbate on, the other can let it slide off."),
            "it_is_a_refusal_and_not_a_reconciliation": True,
        },

        "the_withheld_counterfactuals": counterfactuals,

        "the_oxygen_reference_negative_control": control,

        "the_scaling_relation_is_declined": {
            "the_relation": "dG_OOH = dG_OH + 3.2 eV",
            "status": "DECLINED, NOT USED, NOT GATED",
            "why_not_gated": (
                "this lane requires a gate on an imported assumption, and an honest gate "
                "needs evidence that could fail it. No primary source for this relation "
                "is in this repository, and *OOH is not in `uma_surface`'s adsorbate set "
                "(the engine builds CO, H, O, OH, N and H2O and nothing else), so nothing "
                "in this chain could ever test it. A gate that cannot fail is not a gate."),
            "what_declining_it_costs": (
                "the volcano apex, and with it any overpotential, limiting potential or "
                "activity. That is the whole of what this study abstains from."),
            "what_declining_it_buys": (
                "the screen needs no apex at all. A window around a MEASURED, matched "
                "anchor is a relative statement, so the +-0.2 eV scatter that would move "
                "the apex by more than this screen's entire resolved spread never enters."),
            "no_number_from_it_appears_anywhere_in_this_decision": True,
        },

        "the_partial_hessian_is_a_declared_exclusion": {
            "what_the_engine_does": (
                "displaces only the adsorbate degrees of freedom and holds the slab at "
                "its relaxed positions"),
            "the_metal_contribution_does_not_cancel": (
                "an earlier version of this worker claimed it cancels between the clean "
                "slab and the adslab. It does not: freeing the top metal layer moves "
                "CO/Pt(111) from 74.5 to 79.0 J/mol/K and CO/Al(111) from 94.7 to 105.5, "
                "and those are LOWER BOUNDS because only one layer was freed."),
            "how_it_lands_here": (
                "it biases every metal's vibrational correction in the same direction but "
                "not by the same amount, and it is largest where adsorbate and metal "
                "masses are comparable -- so on aluminium most and on the heavy platinum "
                "group least. It is NOT inside the published interval, which carries "
                "finite-size and site terms only."),
            "it_is_not_in_the_published_interval": True,
        },

        "not_computed": {
            "metals": NOT_COMPUTED,
            "reason": NOT_COMPUTED_REASON,
            "these_are_not_refusals": (
                "no ddG_OH is published for either, neither is counted among the refused, "
                "and neither appears in the window sweep. A metal the screen refused and a "
                "metal the screen never looked at are different things and are kept apart "
                "everywhere in this decision."),
            "what_it_costs_the_claim": (
                "the screen covers five of the nine facets this engine can build, so the "
                "tier is a statement about those five and not about the engine's whole "
                "domain."),
        },

        "outside_the_engine": {
            "detail": (
                "what a real ORR cathode is actually made of is mostly not buildable by "
                "this engine, and that is a hole in this answer rather than a detail"),
            "candidates": OUTSIDE_THE_ENGINE,
        },

        "what_this_study_does_NOT_claim": {
            "an_activity_or_a_rate": (
                "no turnover frequency, current density or rate appears anywhere. No "
                "microkinetic model is run and none could be: the chain has one "
                "intermediate."),
            "an_overpotential_or_a_limiting_potential": (
                "both need *OOH. It is not in the engine's adsorbate set, so neither "
                "number exists in this chain at any confidence."),
            "a_best_metal": (
                "the promoted set is unordered, and the anchor is inside its own "
                "degeneracy floor on all four sites. No winner is named."),
            "an_absolute_dG_OH": (
                "the observable is a difference. The oxygen-reference control measures "
                "why: a defensible-looking absolute number moves by 236 mV on a reference "
                "choice the engine itself calls a negative control."),
            "solvation_or_electrolyte_effects": (
                "no water bilayer, no field, no pH, no specific adsorption. A "
                "metal-dependent solvation difference larger than the window would "
                "overturn the tier, and nothing here bounds it."),
            "anything_about_alloys_oxides_or_single_atom_sites": (
                "nine pure fcc close-packed facets at 0.25 ML, and nothing else."),
        },

        "risk_flags": [
            "THIS IS NOT AN ACTIVITY SCREEN. ddG_OH is a descriptor; no rate, "
            "overpotential or limiting potential is computed, and *OOH is absent from the "
            "engine entirely.",
            "The promotion window is a declared compute budget, not a physical threshold. "
            "The tier is a function of it and the sweep is published for that reason.",
            "Metal-dependent solvation is unmodelled and could exceed the window. This is "
            "the largest single unbounded term in the screen.",
            "The Hessian is partial: only the adsorbate moves. The metal contribution does "
            "not cancel, is largest on the light metals, and is NOT in the published "
            "interval.",
            "UMA-S-1p1 reproduces RPBE, including RPBE's errors, and carries no dispersion "
            "term. The screen inherits them.",
            "The anchor is site-degenerate on all four sites at 20 meV, so the reference "
            "itself is a set. Two legs are exercised; the other two are a declared "
            "residual axis. Promotions that do not survive both exercised legs are "
            "reported unresolved.",
            "The screening site is uniform, not each metal's own minimum. Where the two "
            "differ the offset is carried as a one-sided interval term, which is "
            "conservative but not a correction.",
            "0.25 ML on a 2x2 cell with 5 layers and 2 relaxed. No coverage, step, defect "
            "or particle-size effect is in scope.",
            "Five of the nine buildable fcc metals are screened. Cu, Rh, Ir and Au were "
            "not computed, for compute budget, and are named in `not_computed`; they are "
            "NOT refusals and are not counted as any. Ir is the costliest omission: a PEM "
            "cell already carries it on the anode.",
        ],

        "claim_boundary": (
            "A SCREENING-TIER decision, not a catalyst selection. FIVE of the nine fcc "
            "close-packed facets this engine can build (Cu, Rh, Ir and Au were not "
            "computed, for compute budget, and are named rather than dropped), OH only, "
            "0.25 ML, at a "
            "UNIFORM atop site, from UMA-S-1p1 surface "
            "energies plus matched partial-Hessian harmonic corrections. The observable is "
            "ddG_OH against a site-matched, lattice-matched Pt(111) anchor, so every "
            "gas-phase reference term cancels and no absolute free energy is claimed. It "
            "selects which candidates earn a more expensive tier at a DECLARED and SWEPT "
            "compute-budget window; it selects no catalyst, publishes no ordering among "
            "the promoted, and computes no activity, overpotential, limiting potential or "
            "rate. *OOH is absent from the engine and the *OH->*OOH scaling relation is "
            "declined, not gated. Solvation and electrolyte effects are unmodelled and "
            "could exceed the window."
        ),

        "engine_evidence": sorted(evidence, key=lambda e: (e["engine"], e["case_id"])),
    }

    decision["decision_sha256"] = digest(
        {k: v for k, v in decision.items() if k != "decision_sha256"})
    write_json(OUTPUT / "decision.json", decision)
    return decision


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reuse", action="store_true",
                        help="accepted for symmetry with the other studies; this pipeline "
                             "never dispatches an engine, harvest.py owns that")
    parser.parse_args()
    d = run()
    print(json.dumps({
        "decision_status": d["decision_status"],
        "promoted": d["conditional_design"]["promoted"],
        "refused": d["conditional_design"]["refused"],
        "unresolved": d["conditional_design"]["unresolved_and_therefore_not_promoted"],
        "refused_by_the_engine": d["conditional_design"]["refused_by_the_engine"],
        "anchor_legs": sorted(d["the_anchor"]["legs"]),
        "anchor_spread_mV": round(
            1000 * d["the_anchor"]["delta_g_oh_spread_across_legs_eV"], 2),
        "ddG_vs_anchor_eV": {s: round(d["candidates"][s]["ddG_vs_anchor_eV"], 4)
                             for s in sorted(d["candidates"])
                             if d["candidates"][s]["ddG_vs_anchor_eV"] is not None},
        "records": len(d["engine_evidence"]),
        "decision_sha256": d["decision_sha256"],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
