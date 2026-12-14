#!/usr/bin/env python3
"""How thick a cathode gas-diffusion layer to build, and what current density to rate it at.

THE DECISION
------------
A PEM fuel-cell membrane-electrode assembly breathes oxygen through a carbon-paper gas
diffusion layer (GDL) and collects electrons through the same piece of paper. Those two jobs
want opposite things from its thickness. Oxygen has to reach the catalyst layer at the point
LEAST well served -- the middle of the land, where the flow-field rib presses on the paper and
the gas has to travel down through the GDL and then sideways under the rib -- so a thicker GDL
lengthens the worst-case oxygen path. Electrons generated under the open channel have to travel
sideways through the paper to reach that same rib, and the sheet conductance they travel
through is sigma times the thickness, so a thicker GDL shortens the electrical penalty. One
variable, two opposite gradients, and a real optimum in between.

So the question is narrow: at a conventional 1.0 mm channel / 1.0 mm land flow field on
ambient-pressure fully humidified air at 80 C, how thick should the cathode GDL be, and what is
the highest current density the assembly can be RATED at?

WHY THE ANSWER IS SET BY A REFUSAL AND BY A DISAGREEMENT BETWEEN TWO CORRELATIONS
---------------------------------------------------------------------------------
The 175, 200 and 250 um candidates are not eliminated by a computed loss. They are eliminated
because at 1.0 A/cm2 the required oxygen flux is inside 80 % of the maximum the medium can
deliver, so the concentration overpotential is not published at all: the study refuses rather
than quoting a number from a logarithm that is about to diverge. And which candidates get
refused depends on WHICH tortuosity correlation you believe. The Bruggeman closure
(tau = phi^-0.5) permits all three of them, and it also permits a 1.25 A/cm2 rating on a 100 um
GDL: taken alone it would rate this MEA a quarter higher. The Tomadakis-Sotirchos fibrous-medium
closure (tau = ((phi - 0.11)/0.89)^-0.785), which is the one actually fitted to carbon paper
rather than to spheres, refuses all of that. A rating that only survives if you commit to
Bruggeman is not a design decision, it is a bet on a correlation, so this study requires BOTH
and takes the worse. That costs a quarter of the rating and it is the honest answer.

The refusals also flatter what they hide, which is the reason they matter. A thicker GDL has a
LOWER in-plane ohmic penalty -- 5.7 mV at 175 um against 6.7 mV at 150 um -- so anyone willing
to replace the diverging logarithm with a linear transport resistance would compute a smaller
total loss for exactly the candidates that cannot sustain the current. The arithmetic is one
line away and it points the wrong way.

WHAT THE FLOW FIELD IS AND IS NOT
----------------------------------
The 1.0 mm / 1.0 mm channel-and-land geometry is DECLARED, not selected, and no open-fraction
sweep is retained because a sweep would not have decided anything. Neither engine contains a
mechanism that penalises a narrow land: the in-plane loss falls as the land narrows and the
oxygen path shortens with it, so the objective simply improves until the land vanishes. What
really bounds a narrow land is contact resistance at the rib, GDL compression and intrusion into
the channel, and liquid water sitting in a wide channel, and none of those is here. So no
rib-to-channel ratio is claimed at all. The one geometry statement that IS retained is the
aspect-ratio sweep, and it is electronic-only.

WHERE THE UNCERTAINTY COMES FROM, AND WHERE IT DOES NOT
-------------------------------------------------------
The transport engine's own published interval is round-off and is NOT used. With no volumetric
sink OpenPNM's network reduces to the identity D_eff = D * porosity / tortuosity, it reproduces
that identity to 1e-14, and the engine says so itself in a `the_refinement_ladder_measured_
something` warning gate: "the published interval bounds arithmetic rather than physics". Taking
1e-14 as the uncertainty on an oxygen flux would be the single most flattering number in this
study. What IS measured is the spread between the two tortuosity closures, about 16 % in the
effective diffusivity at porosity 0.70, both endpoints being independent engine runs. The
in-plane ohmic term does carry a real mesh-refinement interval, because a rectangle with
Dirichlet edges is not an identity, and that interval is propagated.

WHAT THE FIELD ENGINE IS DOING, AND WHY THE ANSWER IS EXACT
-----------------------------------------------------------
A thin conducting sheet obeys -sigma*t*grad^2 V = j, so dividing through by the thickness turns
the in-plane current-collection problem into exactly the Poisson equation the engine solves,
with the areal current density over the thickness as the volumetric source and the electrical
conductivity as the diffusion coefficient. The thickness cancels out of the reduction, which is
why one Poisson solve is the whole model rather than an approximation of one. Run at an aspect
ratio of 10 the rectangle IS the one-dimensional channel span to 1e-14, and the engine returns
i*w^2/(8*sigma*t) to three parts in ten million -- an exact-solution control that no comparison
against a correlation could provide.

WHAT IS NOT BUILT
------------------
No liquid water and no two-phase flow: the transport arms are dry. That is the largest gap here
and it is not left as a bare sentence -- a saturation ladder measures where the study's own
model stops existing, and it stops at a liquid saturation of about 0.84, where the fibrous
closure demands a tortuosity outside the engine's hard domain and the engine returns
out_of_scope with no number at all. No membrane hydration and therefore no proton conductivity
and no ohmic loss through the membrane. No catalyst-layer ionomer distribution, no
agglomerate-scale oxygen transport and no oxygen-transport resistance at the ionomer film,
which is the resistance that dominates real high-current measurements. No ORR kinetics -- the
lane's `hydrogen_electrode_catalyst` study handles catalyst-surface descriptors and nothing
here touches or contradicts it. No compression, no contact resistance, no freeze start, no
thermal field, and no microporous layer.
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


STUDY_ID = _cfg("STUDY_ID", "pem_mea_cathode_gdl")
TRANSPORT_ENGINE = _cfg("TRANSPORT_ENGINE", "openpnm_transport")
FIELD_ENGINE = _cfg("FIELD_ENGINE", "skfem_poisson")

# --- physical constants (CODATA; declared, not fitted) -----------------------------------
GAS_CONSTANT = _cfg("GAS_CONSTANT", 8.314462618)            # J/(mol K)
FARADAY = _cfg("FARADAY", 96485.33212)                 # C/mol
ELECTRONS_PER_O2 = _cfg("ELECTRONS_PER_O2", 4)

# --- the operating environment -------------------------------------------------------------
TEMPERATURE_K = _cfg("TEMPERATURE_K", 353.15)                # 80 C
PRESSURE_PA = _cfg("PRESSURE_PA", 101325.0)                # ambient-pressure cathode
WATER_SATURATION_PRESSURE_PA = _cfg("WATER_SATURATION_PRESSURE_PA", 47.39e3)   # saturation pressure of water at 80 C
DRY_AIR_O2_MOLE_FRACTION = _cfg("DRY_AIR_O2_MOLE_FRACTION", 0.21)
# Binary O2/N2 diffusivity at 353 K and 1 atm. A declared transport property, not a fit.
BULK_O2_DIFFUSIVITY_M2_PER_S = _cfg("BULK_O2_DIFFUSIVITY_M2_PER_S", 2.2e-5)

# --- the flow field: DECLARED, not selected ------------------------------------------------
CHANNEL_PITCH_M = _cfg("CHANNEL_PITCH_M", 2.0e-3)
OPEN_FRACTION = _cfg("OPEN_FRACTION", 0.50)
CHANNEL_WIDTH_M = OPEN_FRACTION * CHANNEL_PITCH_M          # 1.0 mm channel
LAND_WIDTH_M = CHANNEL_PITCH_M - CHANNEL_WIDTH_M           # 1.0 mm land
# Parallel channels are long compared with their width. At an aspect ratio of 10 the
# all-Dirichlet rectangle is the 1-D channel span to e^{-10 pi}, which is why this is the
# idealisation and not an approximation.
CHANNEL_ASPECT_RATIO = _cfg("CHANNEL_ASPECT_RATIO", 10.0)
REFERENCE_CELL_AREA_M2 = _cfg("REFERENCE_CELL_AREA_M2", 1.0e-4)                            # 1 cm^2 of active area

# --- the GDL: one commercial-class carbon paper -------------------------------------------
GDL_POROSITY = _cfg("GDL_POROSITY", 0.70)
# In-plane electronic conductivity of an uncompressed Toray-class carbon paper. A single
# declared number that divides every in-plane ohmic loss below, so every loss is published
# beside it and can be rescaled. It is deliberately NOT varied with porosity; see the risks.
GDL_IN_PLANE_CONDUCTIVITY_S_PER_M = _cfg("GDL_IN_PLANE_CONDUCTIVITY_S_PER_M", 1250.0)

# --- the axes -------------------------------------------------------------------------------
THICKNESSES_M = _cfg("THICKNESSES_M", [75.0e-6, 100.0e-6, 125.0e-6, 150.0e-6, 175.0e-6, 200.0e-6, 250.0e-6])
RATED_CURRENT_DENSITIES_A_PER_M2 = _cfg("RATED_CURRENT_DENSITIES_A_PER_M2", [5.0e3, 7.5e3, 1.0e4, 1.25e4])
POROSITIES = _cfg("POROSITIES", [0.40, 0.55, 0.70, 0.80, 0.88])
LIQUID_SATURATIONS = _cfg("LIQUID_SATURATIONS", [0.25, 0.50, 0.70, 0.80, 0.84])
ASPECT_RATIOS = _cfg("ASPECT_RATIOS", [1.0, 2.0, 4.0, 10.0])

# --- the design rules -----------------------------------------------------------------------
# Never rate a gas electrode above 80 % of its own transport limit: the concentration
# overpotential is logarithmic in the remaining headroom, so past that point the number is
# governed by the closure rather than by the design. Below the margin NOTHING is published.
REQUIRED_TRANSPORT_MARGIN = _cfg("REQUIRED_TRANSPORT_MARGIN", 1.25)
# The cathode-side transport-plus-in-plane-ohmic allowance in a 1 A/cm^2 loss breakdown.
CATHODE_LOSS_BUDGET_V = _cfg("CATHODE_LOSS_BUDGET_V", 0.025)
CLOSURES = _cfg("CLOSURES", ("bruggeman", "tomadakis_sotirchos"))
CONSERVATIVE_CLOSURE = _cfg("CONSERVATIVE_CLOSURE", "tomadakis_sotirchos")
PERCOLATION_THRESHOLD = _cfg("PERCOLATION_THRESHOLD", 0.11)

# --- solver settings ------------------------------------------------------------------------
NOMINAL_N_PORES = _cfg("NOMINAL_N_PORES", 41)
CROSS_CHECK_N_PORES = _cfg("CROSS_CHECK_N_PORES", 81)
NOMINAL_REFINEMENT_LEVEL = _cfg("NOMINAL_REFINEMENT_LEVEL", 5)
CROSS_CHECK_REFINEMENT_LEVEL = _cfg("CROSS_CHECK_REFINEMENT_LEVEL", 6)
LINEARITY_SCALE = _cfg("LINEARITY_SCALE", 100.0)
WORKER_TIMEOUT_S = _cfg("WORKER_TIMEOUT_S", 900.0)

# The one envelope warning this study accepts, and the reason it is inert. Poisson is
# strictly linear in its source, so a source above the engine's recommended range is a
# statement about scale and not about validity; it is identical on every field arm, it
# cancels from every comparison, and a source-linearity control run measures that it does.
# Every OTHER envelope warning or failure disqualifies a candidate from selection and no
# derived number is published for it.
ACCEPTED_ENVELOPE_WARNINGS = _cfg("ACCEPTED_ENVELOPE_WARNINGS", ("source_density_within_recommended_range",))


def channel_o2_concentration_mol_per_m3() -> float:
    """Oxygen concentration in a fully humidified ambient-pressure air channel at 80 C."""
    dry_fraction = 1.0 - WATER_SATURATION_PRESSURE_PA / PRESSURE_PA
    total = PRESSURE_PA / (GAS_CONSTANT * TEMPERATURE_K)
    return DRY_AIR_O2_MOLE_FRACTION * dry_fraction * total


CHANNEL_O2_MOL_PER_M3 = channel_o2_concentration_mol_per_m3()


def tortuosity(closure: str, porosity: float) -> float | None:
    """Tortuosity demanded by a named literature closure at this open porosity.

    Both are entered as the engine's `tortuosity` input, so the engine solves the medium the
    closure describes rather than being handed a pre-cooked diffusivity.
    """
    if porosity <= 0.0 or porosity > 1.0:
        return None
    if closure == "bruggeman":
        # D_eff = D * phi^1.5, the classical spherical-obstruction result.
        return porosity ** -0.5
    if closure == "tomadakis_sotirchos":
        # D_eff = D * phi * ((phi - phi_p)/(1 - phi_p))^0.785, fitted to fibrous media with a
        # percolation threshold. Below the threshold there is no connected gas path at all and
        # the closure has no value, which is a real statement and not a numerical failure.
        if porosity <= PERCOLATION_THRESHOLD:
            return None
        return ((porosity - PERCOLATION_THRESHOLD) / (1.0 - PERCOLATION_THRESHOLD)) ** -0.785
    raise ValueError(f"unknown closure {closure!r}")


def worst_case_path_length_m(thickness_m: float) -> float:
    """Oxygen path to the least-accessible point of the catalyst layer.

    Down through the GDL, then sideways to the middle of the land. Written as a series 1-D
    length, which OVERSTATES the resistance: real 2-D diffusion spreads and the true path is
    shorter than the sum, so the transport wall this study finds sits at a thinner GDL than a
    2-D model would put it. Conservative by construction.
    """
    return thickness_m + LAND_WIDTH_M / 2.0


def limiting_current_density(effective_diffusivity: float, path_length_m: float) -> float:
    """Maximum sustainable current density, in A/m^2 of ACTIVE AREA.

    Oxygen enters only through the open fraction of the top face but has to serve the whole
    pitch, so the open fraction multiplies the flux and not the area it feeds.
    """
    return (ELECTRONS_PER_O2 * FARADAY * effective_diffusivity * OPEN_FRACTION
            * CHANNEL_O2_MOL_PER_M3 / path_length_m)


def concentration_overpotential(current_density: float, limiting: float) -> float | None:
    """Nernstian cathode concentration loss, or None if the design rule refuses to publish."""
    if limiting is None or limiting <= 0.0:
        return None
    if current_density >= limiting / REQUIRED_TRANSPORT_MARGIN:
        return None
    return ((GAS_CONSTANT * TEMPERATURE_K) / (ELECTRONS_PER_O2 * FARADAY)
            * math.log(1.0 / (1.0 - current_density / limiting)))


def analytic_in_plane_peak_V(current_density: float, thickness_m: float,
                             channel_width_m: float = CHANNEL_WIDTH_M,
                             conductivity: float = GDL_IN_PLANE_CONDUCTIVITY_S_PER_M) -> float:
    """Exact 1-D peak in-plane potential rise across a channel span, i*w^2/(8*sigma*t)."""
    return (current_density * channel_width_m * channel_width_m
            / (8.0 * conductivity * thickness_m))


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


def disqualifying_envelope_gates(record: dict[str, Any]) -> list[str]:
    """Envelope gates that were breached and are not on the declared allowlist."""
    return sorted(
        g["name"] for g in record.get("gates", [])
        if g.get("kind") == "envelope"
        and g.get("status") in ("warning", "failed")
        and g["name"] not in ACCEPTED_ENVELOPE_WARNINGS
    )


def transport_request(porosity: float, closure: str, path_length_m: float,
                      n_pores: int = NOMINAL_N_PORES) -> dict[str, Any] | None:
    tau = tortuosity(closure, porosity)
    if tau is None:
        return None
    return {
        "area_m2": OPEN_FRACTION * REFERENCE_CELL_AREA_M2,
        "diffusivity_m2_per_s": BULK_O2_DIFFUSIVITY_M2_PER_S,
        "inlet_concentration_mol_per_m3": CHANNEL_O2_MOL_PER_M3,
        "outlet_concentration_mol_per_m3": 0.0,
        "length_m": path_length_m,
        "n_pores": n_pores,
        "porosity": porosity,
        "rate_constant_per_s": 0.0,
        "tortuosity": tau,
    }


def fixed_tortuosity_request(porosity: float, tau: float,
                             path_length_m: float) -> dict[str, Any]:
    return {
        "area_m2": OPEN_FRACTION * REFERENCE_CELL_AREA_M2,
        "diffusivity_m2_per_s": BULK_O2_DIFFUSIVITY_M2_PER_S,
        "inlet_concentration_mol_per_m3": CHANNEL_O2_MOL_PER_M3,
        "outlet_concentration_mol_per_m3": 0.0,
        "length_m": path_length_m,
        "n_pores": NOMINAL_N_PORES,
        "porosity": porosity,
        "rate_constant_per_s": 0.0,
        "tortuosity": tau,
    }


def canonical_source_density(current_density: float, thickness_m: float,
                            scale: float = 1.0) -> float:
    """The in-plane source, rounded to twelve significant digits.

    The thin-sheet problem depends on the current density and the thickness ONLY through
    their ratio, so one solve serves every candidate with the same ratio. Without this
    rounding, 7500/75e-6 and 10000/100e-6 differ in the last bit, and the study would retain
    two records for one physical question -- after which no number indexed by the supplied
    parameters could say which of them it came from.
    """
    return float(f"{(current_density / thickness_m) / scale:.12e}")


def field_request(current_density: float, thickness_m: float,
                  channel_width_m: float = CHANNEL_WIDTH_M,
                  aspect_ratio: float = CHANNEL_ASPECT_RATIO,
                  refinement_level: int = NOMINAL_REFINEMENT_LEVEL,
                  scale: float = 1.0) -> dict[str, Any]:
    """The thin-sheet current-collection problem, mapped onto Poisson.

    -sigma * t * grad^2 V = j  ->  -sigma * grad^2 V = j / t. `scale` divides the source and
    the conductivity together, which cannot change the solution of a linear equation; it is
    used only by the source-linearity control.
    """
    return {
        "width_m": channel_width_m,
        "height_m": channel_width_m * aspect_ratio,
        "refinement_level": refinement_level,
        "source_density": canonical_source_density(current_density, thickness_m, scale),
        "thermal_conductivity_W_per_m_K": GDL_IN_PLANE_CONDUCTIVITY_S_PER_M / scale,
    }


def field_case_name(current_density: float, thickness_m: float, *,
                    aspect_ratio: float = CHANNEL_ASPECT_RATIO,
                    refinement_level: int = NOMINAL_REFINEMENT_LEVEL,
                    scale: float = 1.0) -> str:
    """Named by the source it actually solves, because that is all it depends on."""
    source = canonical_source_density(current_density, thickness_m, scale)
    name = f"inplane_source{source:.6g}Apm3_ar{aspect_ratio:g}_level{refinement_level}"
    return name if scale == 1.0 else name + f"_scaled{scale:g}"


def reusable(engine: str, case: str, supplied: dict[str, Any]):
    for path in sorted(RECORDS.glob(f"{engine}__{case}__*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))["record"]
            if record.get("request", {}).get("supplied") != supplied:
                continue
            if not verify(record):
                continue
            return record, path
        except (KeyError, TypeError, ValueError, OSError):
            continue
    return None


def execute(engine: str, case: str, supplied: dict[str, Any], *, reuse: bool):
    """Dispatch one engine and retain the record whatever verdict comes back.

    Refusals are retained exactly like successes; they are what eliminates three of the seven
    thicknesses and they are the study's finding, not its failure mode.
    """
    if reuse:
        cached = reusable(engine, case, supplied)
        if cached is not None:
            return cached[0], cached[1]
    record = run_one(engine, supplied, timeout=WORKER_TIMEOUT_S)
    record.pop("duration_seconds", None)
    path = RECORDS / f"{engine}__{case}__{record['result_sha256']}.json"
    write_json(path, {
        "schema": "physroute.pem_mea_cathode_gdl.record.v1",
        "study_id": STUDY_ID, "case_id": case, "engine": engine,
        "record": record, "record_sha256": record["result_sha256"],
        "request_sha256": record["request_sha256"],
    })
    return record, path


def run(reuse: bool) -> dict[str, Any]:
    evidence: list[dict[str, Any]] = []
    seen_cases: set[str] = set()
    records_by_case: dict[str, dict[str, Any]] = {}
    # Two axes can ask the engine the same question -- the porosity sweep passes through the
    # selected thickness -- and dispatching it twice under two names would put two records
    # with identical supplied parameters in the evidence, so nothing indexed by those
    # parameters could say which one a published number came from. The first name wins.
    rows_by_request: dict[str, dict[str, Any]] = {}

    def arm(engine: str, case: str, supplied: dict[str, Any], relevance: str,
            *, role: str | None = None) -> dict[str, Any]:
        memo = f"{engine}|" + json.dumps(supplied, sort_keys=True)
        if memo in rows_by_request:
            return dict(rows_by_request[memo])
        record, path = execute(engine, case, supplied, reuse=reuse)
        records_by_case[case] = record
        supported = record["verdict"] == "supported"
        blocked = disqualifying_envelope_gates(record)
        if role is None:
            # Eligibility, not merely a `supported` verdict, is what puts a record on the
            # decision path. A run the engine answered while extrapolated outside its own
            # recommended range is retained and reported, but the decision does not rest on it.
            role = "decision_path" if (supported and not blocked) else "negative_control"
        if case not in seen_cases:
            seen_cases.add(case)
            evidence.append({
                "case_id": case, "engine": engine, "engine_id": engine, "role": role,
                "record_path": str(path.relative_to(HERE)),
                "record_sha256": record["result_sha256"],
                "record_file_sha256": file_sha256(path),
                "sha256": file_sha256(path),
                "solver_version": record["engine"]["version"],
                "verdict": record["verdict"],
                "application_relevance": relevance,
                "application_input_bindings": dict(supplied),
                "gate_summary": record.get("gate_summary"),
                "failed_gates": sorted(g["name"] for g in record.get("gates", [])
                                       if g.get("status") == "failed"),
                "warning_gates": sorted(g["name"] for g in record.get("gates", [])
                                        if g.get("status") == "warning"),
                "disqualifying_envelope_gates": blocked,
            })
        row = {
            "case_id": case, "verdict": record["verdict"],
            "engine_answered": supported,
            "eligible": bool(supported and not blocked),
            "failed_gates": sorted(g["name"] for g in record.get("gates", [])
                                   if g.get("status") == "failed"),
            "disqualifying_envelope_gates": blocked,
        }
        if supported:
            row["value"] = float(record["observable"]["value"])
            row["uncertainty_kind"] = record["observable"]["uncertainty"].get("kind")
            row["uncertainty_half_width"] = record["observable"]["uncertainty"].get("half_width")
            row["ladder_is_informative"] = next(
                (g["status"] == "passed" for g in record["gates"]
                 if g["name"] == "the_refinement_ladder_measured_something"), None)
        rows_by_request[memo] = dict(row)
        return row

    # ------------------------------------------------ 1. the transport axis, per thickness
    #
    # One pair of runs per thickness: the same medium under two named tortuosity closures.
    transport: dict[tuple[float, str], dict[str, Any]] = {}
    for thickness in THICKNESSES_M:
        path_length = worst_case_path_length_m(thickness)
        for closure in CLOSURES:
            supplied = transport_request(GDL_POROSITY, closure, path_length)
            row = arm(TRANSPORT_ENGINE,
                      f"gdl_t{thickness * 1e6:g}um_{closure}", supplied,
                      f"oxygen diffusion over the worst-case under-land path "
                      f"{path_length * 1e6:g} um of a porosity-{GDL_POROSITY:g} cathode GDL "
                      f"{thickness * 1e6:g} um thick, with the {closure} tortuosity closure: "
                      f"the arm that sets the limiting current density and therefore whether "
                      f"this thickness can be rated at all")
            row.update({"thickness_m": thickness, "closure": closure,
                        "path_length_m": path_length,
                        "tortuosity": supplied["tortuosity"]})
            if row["eligible"]:
                row["effective_diffusivity_m2_per_s"] = row["value"]
                row["limiting_current_density_A_per_m2"] = limiting_current_density(
                    row["value"], path_length)
                # The engine also publishes the inlet molar flux. It is the same physics by a
                # different route -- flux over the open area rather than an area-normalised
                # diffusivity -- and the two are required to agree below.
                row["engine_inlet_flux_mol_per_s"] = secondary(
                    records_by_case[row["case_id"]], "inlet_flux")
            transport[(thickness, closure)] = row

    # ------------------------------------------- 2. the in-plane field axis, per (t, i) -----
    #
    # The field arm is dispatched wherever AT LEAST ONE closure permits a number, so that the
    # counterfactual -- what the optimistic closure alone would have selected -- is measured
    # rather than argued. A candidate that fails the transport rule under either closure still
    # publishes NO loss of its own; its in-plane number is retained under a `withheld_` name
    # and exists only to show which direction the withheld arithmetic points.
    field: dict[tuple[float, float], dict[str, Any]] = {}
    candidates: list[dict[str, Any]] = []
    for thickness in THICKNESSES_M:
        for current in RATED_CURRENT_DENSITIES_A_PER_M2:
            legs = {}
            for closure in CLOSURES:
                row = transport[(thickness, closure)]
                legs[closure] = {
                    "closure": closure,
                    "case_id": row["case_id"],
                    "eligible": row["eligible"],
                    "tortuosity": row["tortuosity"],
                    "effective_diffusivity_m2_per_s": row.get(
                        "effective_diffusivity_m2_per_s"),
                    "limiting_current_density_A_per_m2": row.get(
                        "limiting_current_density_A_per_m2"),
                    # The engine's own inlet molar flux, over the open area, converted the
                    # other way round. It is the same physics reached without the
                    # area-normalised diffusivity, so the two are required to agree.
                    "engine_inlet_flux_mol_per_s": row.get("engine_inlet_flux_mol_per_s"),
                    "limiting_current_from_engine_flux_A_per_m2": (
                        ELECTRONS_PER_O2 * FARADAY * row["engine_inlet_flux_mol_per_s"]
                        / REFERENCE_CELL_AREA_M2
                        if row.get("engine_inlet_flux_mol_per_s") is not None else None),
                    "transport_margin": (
                        row["limiting_current_density_A_per_m2"] / current
                        if row.get("limiting_current_density_A_per_m2") else None),
                    "concentration_overpotential_V": (
                        concentration_overpotential(
                            current, row["limiting_current_density_A_per_m2"])
                        if row.get("limiting_current_density_A_per_m2") else None),
                }
            transport_ok = all(leg["eligible"]
                               and leg["concentration_overpotential_V"] is not None
                               for leg in legs.values())
            any_closure_ok = any(leg["eligible"]
                                 and leg["concentration_overpotential_V"] is not None
                                 for leg in legs.values())
            candidate: dict[str, Any] = {
                "thickness_m": thickness,
                "rated_current_density_A_per_m2": current,
                "path_length_m": worst_case_path_length_m(thickness),
                "closures": legs,
                "transport_rule_satisfied": transport_ok,
            }
            if not any_closure_ok:
                blocking = sorted({c for c, leg in legs.items()
                                   if not leg["eligible"]
                                   or leg["concentration_overpotential_V"] is None})
                candidate.update({
                    "field_case_id": None,
                    "in_plane_ohmic_loss_V": None,
                    "in_plane_ohmic_half_width_V": None,
                    "worst_case_total_loss_V": None,
                    "withheld_in_plane_ohmic_loss_V": None,
                    "withheld_optimistic_closure_total_loss_V": None,
                    "meets_loss_budget": False,
                    "selectable": False,
                    "why_not_selectable": (
                        f"the {REQUIRED_TRANSPORT_MARGIN:g}x transport margin is not met under "
                        f"the {', '.join(blocking)} closure(s), so no concentration "
                        f"overpotential is published. The overpotential is logarithmic in the "
                        f"remaining headroom and its value past this point is set by the "
                        f"closure, not by the design"),
                })
                candidates.append(candidate)
                continue

            key = (thickness, current)
            if key not in field:
                supplied = field_request(current, thickness)
                row = arm(FIELD_ENGINE,
                          field_case_name(current, thickness), supplied,
                          f"in-plane electron conduction across the {CHANNEL_WIDTH_M * 1e3:g} "
                          f"mm channel span of a {thickness * 1e6:g} um GDL collecting "
                          f"{current / 1e4:g} A/cm^2, with the two lands as the contacted "
                          f"boundary: the arm that penalises a THIN GDL and opposes the "
                          f"transport arm. The thin-sheet problem depends on the current "
                          f"density and the thickness only through their ratio, so this one "
                          f"solve serves every candidate with the same ratio")
                row.update({"thickness_m": thickness, "current_density_A_per_m2": current,
                            "channel_width_m": CHANNEL_WIDTH_M,
                            "aspect_ratio": CHANNEL_ASPECT_RATIO})
                if row["eligible"]:
                    exact = analytic_in_plane_peak_V(current, thickness)
                    row["in_plane_ohmic_loss_V"] = row["value"]
                    row["exact_slab_peak_V"] = exact
                    row["fem_to_exact_slab_ratio"] = row["value"] / exact
                    row["engine_exact_series_extremum_V"] = secondary(
                        records_by_case[row["case_id"]], "exact_series_extremum")
                field[key] = row
            field_row = field[key]

            if not field_row["eligible"]:
                candidate.update({
                    "field_case_id": field_row["case_id"],
                    "in_plane_ohmic_loss_V": None,
                    "in_plane_ohmic_half_width_V": None,
                    "worst_case_total_loss_V": None,
                    "withheld_in_plane_ohmic_loss_V": None,
                    "withheld_optimistic_closure_total_loss_V": None,
                    "meets_loss_budget": False,
                    "selectable": False,
                    "why_not_selectable": (
                        "the in-plane field engine was extrapolated outside its declared "
                        "envelope on "
                        + ", ".join(field_row["disqualifying_envelope_gates"])
                        + ", so no in-plane ohmic loss is published for this candidate"),
                })
                candidates.append(candidate)
                continue

            if not transport_ok:
                blocking = sorted({c for c, leg in legs.items()
                                   if not leg["eligible"]
                                   or leg["concentration_overpotential_V"] is None})
                permissive = sorted({c for c, leg in legs.items()
                                     if leg["eligible"]
                                     and leg["concentration_overpotential_V"] is not None})
                candidate.update({
                    "field_case_id": field_row["case_id"],
                    "in_plane_ohmic_loss_V": None,
                    "in_plane_ohmic_half_width_V": None,
                    "worst_case_total_loss_V": None,
                    # Named `withheld_` because it is NOT this candidate's loss and must never
                    # be read as one. It is retained to measure the direction of the flattery:
                    # a thicker GDL conducts better in plane, so the number the transport rule
                    # suppresses is SMALLER than the selected design's.
                    "withheld_in_plane_ohmic_loss_V": field_row["in_plane_ohmic_loss_V"],
                    "withheld_optimistic_closure_total_loss_V": min(
                        leg["concentration_overpotential_V"]
                        for leg in legs.values()
                        if leg["concentration_overpotential_V"] is not None
                    ) + field_row["in_plane_ohmic_loss_V"],
                    "meets_loss_budget": False,
                    "selectable": False,
                    "why_not_selectable": (
                        f"the {REQUIRED_TRANSPORT_MARGIN:g}x transport margin is met under the "
                        f"{', '.join(permissive)} closure and NOT under the "
                        f"{', '.join(blocking)} closure, so no concentration overpotential and "
                        f"no total loss are published for this candidate. Its in-plane arm is "
                        f"retained only to show which way the withheld arithmetic points"),
                })
                candidates.append(candidate)
                continue

            ohmic = field_row["in_plane_ohmic_loss_V"]
            half = field_row["uncertainty_half_width"]
            worst_conc = max(leg["concentration_overpotential_V"] for leg in legs.values())
            best_conc = min(leg["concentration_overpotential_V"] for leg in legs.values())
            total = worst_conc + ohmic
            candidate.update({
                "field_case_id": field_row["case_id"],
                "in_plane_ohmic_loss_V": ohmic,
                "in_plane_ohmic_half_width_V": half,
                "best_case_concentration_overpotential_V": best_conc,
                "worst_case_concentration_overpotential_V": worst_conc,
                "worst_case_total_loss_V": total,
                "best_case_total_loss_V": best_conc + ohmic,
                # The band that is actually measured: the two closures at the two ends, plus
                # the field engine's own mesh interval on the term that has one.
                "total_loss_interval_V": {
                    "low": best_conc + ohmic - half,
                    "high": worst_conc + ohmic + half,
                    "basis": ("measured, not asserted: the two endpoints are the two named "
                              "tortuosity closures solved independently by the transport "
                              "engine, widened by the field engine's own mesh-refinement "
                              "half width on the in-plane term. The transport engine's "
                              "published interval is round-off and is deliberately not used"),
                },
                "withheld_in_plane_ohmic_loss_V": None,
                "withheld_optimistic_closure_total_loss_V": None,
                "meets_loss_budget": total <= CATHODE_LOSS_BUDGET_V,
                "selectable": total <= CATHODE_LOSS_BUDGET_V,
            })
            candidates.append(candidate)

    # ------------------------------------------------------------ 3. THE SELECTION ----------
    selectable = [c for c in candidates if c["selectable"]]
    if not selectable:
        raise SystemExit("no candidate satisfies the declared design rules")
    best_current = max(c["rated_current_density_A_per_m2"] for c in selectable)
    plateau = [c for c in selectable
               if c["rated_current_density_A_per_m2"] == best_current]
    selected = min(plateau, key=lambda c: c["worst_case_total_loss_V"])
    runner_up = sorted(plateau, key=lambda c: c["worst_case_total_loss_V"])[1:2]

    # What the OPTIMISTIC closure alone would have chosen. This is the point of running two.
    optimistic_ok = []
    for c in candidates:
        leg = c["closures"]["bruggeman"]
        if not leg["eligible"] or leg["concentration_overpotential_V"] is None:
            continue
        field_row = field.get((c["thickness_m"], c["rated_current_density_A_per_m2"]))
        if field_row is None or not field_row["eligible"]:
            continue
        total = leg["concentration_overpotential_V"] + field_row["in_plane_ohmic_loss_V"]
        if total > CATHODE_LOSS_BUDGET_V:
            continue
        optimistic_ok.append({
            "thickness_m": c["thickness_m"],
            "rated_current_density_A_per_m2": c["rated_current_density_A_per_m2"],
            "total_loss_V": total,
        })
    optimistic_pick = None
    if optimistic_ok:
        top = max(c["rated_current_density_A_per_m2"] for c in optimistic_ok)
        optimistic_pick = min((c for c in optimistic_ok
                               if c["rated_current_density_A_per_m2"] == top),
                              key=lambda c: c["total_loss_V"])

    refused_at_rating = [c for c in candidates
                         if c["rated_current_density_A_per_m2"] == best_current
                         and not c["transport_rule_satisfied"]]

    # -------------------------------- 4. the porosity sensitivity axis ----------------------
    porosity_rows = []
    for porosity in POROSITIES:
        path_length = worst_case_path_length_m(selected["thickness_m"])
        legs = {}
        for closure in CLOSURES:
            supplied = transport_request(porosity, closure, path_length)
            row = arm(TRANSPORT_ENGINE, f"porosity{porosity:g}_{closure}", supplied,
                      f"the same {selected['thickness_m'] * 1e6:g} um GDL at porosity "
                      f"{porosity:g} under the {closure} closure: the sensitivity axis that "
                      f"shows why this study declines to SELECT a porosity")
            row["closure"] = closure
            if row["eligible"]:
                row["limiting_current_density_A_per_m2"] = limiting_current_density(
                    row["value"], path_length)
            legs[closure] = row
        eligible = all(leg["eligible"] for leg in legs.values())
        porosity_rows.append({
            "porosity": porosity,
            "eligible": eligible,
            "closures": {c: {k: legs[c].get(k) for k in
                             ("case_id", "verdict", "eligible", "value",
                              "limiting_current_density_A_per_m2",
                              "disqualifying_envelope_gates")}
                         for c in CLOSURES},
            "limiting_current_density_A_per_m2": (
                min(leg["limiting_current_density_A_per_m2"] for leg in legs.values())
                if eligible else None),
            "sustains_the_rated_current": (
                eligible
                and min(leg["limiting_current_density_A_per_m2"] for leg in legs.values())
                >= REQUIRED_TRANSPORT_MARGIN * best_current),
        })

    # ------------------------------ 5. the flooding ladder: where the model stops -----------
    #
    # The one exclusion that matters most is measured rather than merely declared.
    flooding_rows = []
    for saturation in LIQUID_SATURATIONS:
        open_porosity = GDL_POROSITY * (1.0 - saturation)
        tau = tortuosity(CONSERVATIVE_CLOSURE, open_porosity)
        entry: dict[str, Any] = {"liquid_saturation": saturation,
                                 "open_porosity": open_porosity,
                                 "demanded_tortuosity": tau}
        if tau is None:
            entry.update({
                "case_id": None, "verdict": "not_dispatchable", "eligible": False,
                "limiting_current_density_A_per_m2": None,
                "detail": ("below the percolation threshold the fibrous closure has no value "
                           "at all: there is no connected gas path, so no request can even be "
                           "built"),
            })
            flooding_rows.append(entry)
            continue
        supplied = fixed_tortuosity_request(open_porosity, tau,
                                            worst_case_path_length_m(selected["thickness_m"]))
        row = arm(TRANSPORT_ENGINE, f"flooded_s{saturation:g}", supplied,
                  f"the selected GDL with liquid water occupying a fraction {saturation:g} of "
                  f"its pore space, so the open porosity falls to {open_porosity:.4f} and the "
                  f"fibrous closure demands a tortuosity of {tau:.3g}: the arm that measures "
                  f"where this study's own transport model ceases to exist",
                  role="negative_control")
        entry.update({k: row.get(k) for k in ("case_id", "verdict", "eligible", "value",
                                              "failed_gates",
                                              "disqualifying_envelope_gates")})
        if row["eligible"]:
            entry["limiting_current_density_A_per_m2"] = limiting_current_density(
                row["value"], worst_case_path_length_m(selected["thickness_m"]))
            entry["sustains_the_rated_current"] = (
                entry["limiting_current_density_A_per_m2"]
                >= REQUIRED_TRANSPORT_MARGIN * best_current)
        else:
            entry["limiting_current_density_A_per_m2"] = None
            entry["sustains_the_rated_current"] = False
        flooding_rows.append(entry)

    model_stops_at = next((e for e in flooding_rows
                           if e["verdict"] == "out_of_scope"), None)

    # ------------------- 6. the porosity-monotonicity control, at FIXED tortuosity ----------
    #
    # A prior probe recorded a LOWER effective diffusivity at porosity 0.88 than at 0.80,
    # which looks like a defect. It is not: the two runs used different tortuosities. At a
    # tortuosity held fixed the engine is exactly monotone, and the reproduction of the odd
    # value at tortuosity 1.2 is what shows where the earlier comparison went wrong.
    monotonicity = []
    for porosity in (0.60, 0.80, 0.88):
        supplied = fixed_tortuosity_request(porosity, 1.0, 1.0e-3)
        row = arm(TRANSPORT_ENGINE, f"monotone_phi{porosity:g}_tau1", supplied,
                  f"effective diffusivity at porosity {porosity:g} with the tortuosity held "
                  f"at 1: the control that establishes the engine is monotone in porosity, "
                  f"which a prior probe appeared to contradict",
                  role="independent_validation")
        row["porosity"] = porosity
        row["tortuosity"] = 1.0
        monotonicity.append(row)
    reproduction = arm(TRANSPORT_ENGINE, "monotone_phi0.88_tau1.2",
                       fixed_tortuosity_request(0.88, 1.2, 1.0e-3),
                       "porosity 0.88 with the tortuosity at 1.2, which reproduces the odd "
                       "prior probe value exactly and identifies the tortuosity, not the "
                       "porosity, as what changed between the two earlier runs",
                       role="independent_validation")
    reproduction["porosity"] = 0.88
    reproduction["tortuosity"] = 1.2

    # ------------------------- 7. the open-channel identity control -------------------------
    open_channel = arm(TRANSPORT_ENGINE, "open_channel_identity",
                       fixed_tortuosity_request(1.0, 1.0, 1.0e-3),
                       "an entirely open channel: porosity 1, tortuosity 1, for which the "
                       "effective diffusivity must equal the bulk molecular value exactly. "
                       "The control that shows the porous reduction is the only thing the "
                       "engine is doing to the transport property",
                       role="independent_validation")

    # ------------------------- 8. the transport mesh cross-check ----------------------------
    cross_transport = arm(
        TRANSPORT_ENGINE,
        f"gdl_t{selected['thickness_m'] * 1e6:g}um_{CONSERVATIVE_CLOSURE}_npores"
        f"{CROSS_CHECK_N_PORES}",
        transport_request(GDL_POROSITY, CONSERVATIVE_CLOSURE,
                          worst_case_path_length_m(selected["thickness_m"]),
                          n_pores=CROSS_CHECK_N_PORES),
        "the selected design's conservative-closure transport arm re-solved on a refinement "
        "ladder started at twice the pore count, so the diffusivity the decision rests on is "
        "confronted with a network it was not chosen on",
        role="independent_validation")

    # ------------------------- 9. the field refinement cross-check --------------------------
    cross_field = arm(
        FIELD_ENGINE,
        field_case_name(best_current, selected["thickness_m"],
                        refinement_level=CROSS_CHECK_REFINEMENT_LEVEL),
        field_request(best_current, selected["thickness_m"],
                      refinement_level=CROSS_CHECK_REFINEMENT_LEVEL),
        "the selected design's in-plane arm re-solved on a refinement ladder started one "
        "level higher, so the published in-plane interval is confronted with a mesh it was "
        "not measured on",
        role="independent_validation")

    # ------------------------ 10. the source-linearity control ------------------------------
    linearity = arm(
        FIELD_ENGINE,
        field_case_name(best_current, selected["thickness_m"], scale=LINEARITY_SCALE),
        field_request(best_current, selected["thickness_m"], scale=LINEARITY_SCALE),
        f"the selected in-plane problem with the source and the conductivity both divided by "
        f"{LINEARITY_SCALE:g}, which puts BOTH inside the engine's recommended ranges. Poisson "
        f"is strictly linear, so the peak must be unchanged, and that is what makes the "
        f"source-range warning on every other field arm an inert scale statement rather than "
        f"an extrapolation",
        role="independent_validation")

    # ------------------------ 11. the flow-field topology sweep -----------------------------
    #
    # Reported, not selected. Elongating the collected region at a FIXED channel width makes
    # the in-plane penalty worse, because the two far edges stop helping.
    topology = []
    for ratio in ASPECT_RATIOS:
        if ratio == CHANNEL_ASPECT_RATIO:
            row = dict(field[(selected["thickness_m"], best_current)])
        else:
            row = arm(FIELD_ENGINE,
                      field_case_name(best_current, selected["thickness_m"],
                                      aspect_ratio=ratio),
                      field_request(best_current, selected["thickness_m"],
                                    aspect_ratio=ratio),
                      f"the same {CHANNEL_WIDTH_M * 1e3:g} mm collected width at an aspect "
                      f"ratio of {ratio:g}: a pin-type or perforated collector at one, a "
                      f"parallel channel at ten. Electronic only -- the transport side of a "
                      f"pin field is not modelled, which is why no topology is selected",
                      role="independent_validation")
            row.update({"aspect_ratio": ratio})
            if row["eligible"]:
                row["in_plane_ohmic_loss_V"] = row["value"]
        topology.append({
            "aspect_ratio": ratio, "case_id": row["case_id"],
            "eligible": row["eligible"],
            "in_plane_ohmic_loss_V": row.get("in_plane_ohmic_loss_V"),
            "fraction_of_the_parallel_channel_loss": None,
        })
    slab_loss = next(t["in_plane_ohmic_loss_V"] for t in topology
                     if t["aspect_ratio"] == CHANNEL_ASPECT_RATIO)
    for row in topology:
        if row["in_plane_ohmic_loss_V"] is not None:
            row["fraction_of_the_parallel_channel_loss"] = (row["in_plane_ohmic_loss_V"]
                                                            / slab_loss)

    # ------------------------------------------------------- the decision -------------------
    selected_field = field[(selected["thickness_m"], best_current)]
    thinner_label = ", ".join(
        f"{row['thickness_m'] * 1e6:g}"
        for row in sorted(plateau, key=lambda r: r["thickness_m"])
        if row["thickness_m"] < selected["thickness_m"])
    conservative_leg = selected["closures"][CONSERVATIVE_CLOSURE]
    optimistic_leg = selected["closures"]["bruggeman"]

    decision = {
        "schema": "physroute.pem_mea_cathode_gdl.decision.v1",
        "study_id": STUDY_ID,
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "selected_design": {
            "device": ("cathode gas-diffusion layer of a PEM fuel-cell membrane-electrode "
                       "assembly on a parallel-channel flow field"),
            "gdl_thickness_m": selected["thickness_m"],
            "gdl_porosity": GDL_POROSITY,
            "rated_current_density_A_per_m2": best_current,
            "rated_current_density_A_per_cm2": best_current / 1.0e4,
            "declared_channel_width_m": CHANNEL_WIDTH_M,
            "declared_land_width_m": LAND_WIDTH_M,
            "declared_channel_pitch_m": CHANNEL_PITCH_M,
            "worst_case_oxygen_path_length_m": selected["path_length_m"],
            "limiting_current_density_conservative_closure_A_per_m2":
                conservative_leg["limiting_current_density_A_per_m2"],
            "limiting_current_density_optimistic_closure_A_per_m2":
                optimistic_leg["limiting_current_density_A_per_m2"],
            "transport_margin_conservative_closure": conservative_leg["transport_margin"],
            "required_transport_margin": REQUIRED_TRANSPORT_MARGIN,
            "concentration_overpotential_conservative_closure_V":
                conservative_leg["concentration_overpotential_V"],
            "concentration_overpotential_optimistic_closure_V":
                optimistic_leg["concentration_overpotential_V"],
            "in_plane_ohmic_loss_V": selected["in_plane_ohmic_loss_V"],
            "in_plane_ohmic_half_width_V": selected["in_plane_ohmic_half_width_V"],
            "worst_case_total_loss_V": selected["worst_case_total_loss_V"],
            "total_loss_interval_V": selected["total_loss_interval_V"],
            "cathode_loss_budget_V": CATHODE_LOSS_BUDGET_V,
            "assumed_in_plane_conductivity_S_per_m": GDL_IN_PLANE_CONDUCTIVITY_S_PER_M,
            "channel_oxygen_concentration_mol_per_m3": CHANNEL_O2_MOL_PER_M3,
            "why_not_thicker": (
                f"the next thicker candidate tried, "
                f"{min(c['thickness_m'] for c in refused_at_rating) * 1e6:g} um, is not "
                f"rejected on a computed loss. At the "
                f"{best_current / 1e4:g} A/cm^2 rating its oxygen supply is inside the "
                f"{REQUIRED_TRANSPORT_MARGIN:g}x margin under the fibrous "
                f"{CONSERVATIVE_CLOSURE} closure, so NO concentration overpotential and no "
                f"total loss are published for it. The withheld number would have flattered "
                f"it, and by how much is measured rather than argued: a thicker GDL conducts "
                f"better in plane, and with the optimistic closure's overpotential its OWN "
                f"total would have come out at "
                f"{next(c['withheld_optimistic_closure_total_loss_V'] for c in refused_at_rating if c['thickness_m'] == min(r['thickness_m'] for r in refused_at_rating)) * 1e3:.2f} "
                f"mV, and the lowest of the three withheld totals at "
                f"{min(c['withheld_optimistic_closure_total_loss_V'] for c in refused_at_rating if c['withheld_optimistic_closure_total_loss_V'] is not None) * 1e3:.2f} "
                f"mV, against the selected design's "
                f"{selected['worst_case_total_loss_V'] * 1e3:.2f} mV -- all lower, on "
                f"candidates that cannot supply the oxygen"),
            "why_not_thinner": (
                f"thinner is available and answerable, and it is worse. In-plane electron "
                f"conduction scales as the inverse of the thickness, so at "
                f"{thinner_label} "
                f"um the in-plane ohmic penalty grows faster than the concentration "
                f"overpotential falls. This bound is a computed loss, not a refusal, which is "
                f"why the selected point sits at the corner between one of each"),
            "why_this_rating_and_no_higher": (
                f"every candidate at the next rating up is refused: at "
                f"{RATED_CURRENT_DENSITIES_A_PER_M2[RATED_CURRENT_DENSITIES_A_PER_M2.index(best_current) + 1] / 1e4:g} "
                f"A/cm^2 no thickness in the declared set meets the "
                f"{REQUIRED_TRANSPORT_MARGIN:g}x transport margin under both closures, so the "
                f"rating is bounded by the oxygen supply to the middle of the land and not by "
                f"anything electrical"),
        },
        "selection_objective": {
            "quantity": ("the rated current density in A/m^2, tie-broken on the worst-case "
                         "sum of the cathode concentration overpotential and the peak "
                         "in-plane ohmic potential rise, in V"),
            "direction": ("maximise the rating; among the thicknesses that reach it, minimise "
                          "the worst-case loss"),
            "hard_constraints": [
                f"the limiting current density must exceed the rating by a factor of "
                f"{REQUIRED_TRANSPORT_MARGIN:g} under BOTH declared tortuosity closures. "
                f"Below that no overpotential is published and the candidate is dropped, not "
                f"extrapolated",
                f"no engine may be outside its declared recommended parameter range, with the "
                f"single declared exception of {ACCEPTED_ENVELOPE_WARNINGS[0]}, which is a "
                f"scale statement on a strictly linear operator and is measured to be inert "
                f"by a source-linearity control",
                f"the worst-case total loss must fit the declared "
                f"{CATHODE_LOSS_BUDGET_V * 1e3:g} mV cathode transport-plus-in-plane "
                f"allowance",
            ],
            "which_constraint_actually_binds": (
                "the transport margin. Every candidate that passes it also fits the "
                f"{CATHODE_LOSS_BUDGET_V * 1e3:g} mV budget, so the budget is satisfied and "
                "not binding, and saying so is more useful than implying it decided anything"),
            "explicitly_not_the_objective": (
                "the cell's polarisation curve or its power density. There is no ORR "
                "kinetics, no membrane proton conductivity and no ionomer-film oxygen "
                "resistance here, so no cell voltage is computed and none is claimed. What is "
                "claimed is two cathode-side loss terms and which members of a GDL family can "
                "supply the oxygen a given rating needs"),
        },
        "the_binding_constraint_is_a_refusal": {
            "refused_thicknesses_at_the_rating_m": sorted(
                c["thickness_m"] for c in refused_at_rating),
            "refused_ratings_A_per_m2": sorted({
                c["rated_current_density_A_per_m2"] for c in candidates
                if not c["transport_rule_satisfied"]
                and all(not d["transport_rule_satisfied"] for d in candidates
                        if d["rated_current_density_A_per_m2"]
                        == c["rated_current_density_A_per_m2"])}),
            "withheld_optimistic_closure_totals_V": {
                str(c["thickness_m"]): c["withheld_optimistic_closure_total_loss_V"]
                for c in refused_at_rating},
            "every_withheld_total_is_below_the_selected_one": all(
                c["withheld_optimistic_closure_total_loss_V"] is not None
                and c["withheld_optimistic_closure_total_loss_V"]
                < selected["worst_case_total_loss_V"] for c in refused_at_rating),
            "detail": ("three of the seven thicknesses and the top rating are eliminated "
                       "without a number. A study that reported only the runs that produced "
                       "an answer would have shown a smooth loss curve with its minimum in "
                       "the wrong place, because every withheld total is BELOW the selected "
                       "design's. The refused candidates are not the expensive ones, they are "
                       "the ones that cannot deliver the oxygen"),
        },
        "the_closure_choice_is_what_sets_the_wall": {
            "closures": {
                closure: {
                    "tortuosity_at_the_selected_porosity": tortuosity(closure, GDL_POROSITY),
                    "effective_diffusivity_m2_per_s":
                        selected["closures"][closure]["effective_diffusivity_m2_per_s"],
                    "limiting_current_density_A_per_m2":
                        selected["closures"][closure]["limiting_current_density_A_per_m2"],
                }
                for closure in CLOSURES
            },
            "effective_diffusivity_spread_relative": (
                abs(selected["closures"]["bruggeman"]["effective_diffusivity_m2_per_s"]
                    - selected["closures"][CONSERVATIVE_CLOSURE][
                        "effective_diffusivity_m2_per_s"])
                / selected["closures"][CONSERVATIVE_CLOSURE][
                    "effective_diffusivity_m2_per_s"]),
            "selection_under_the_optimistic_closure_alone": optimistic_pick,
            "detail": ("this is the load-bearing sensitivity of the whole study, and the two "
                       "closures do not merely shift a number, they change the answer. "
                       "Bruggeman permits the 175, 200 and 250 um candidates at the selected "
                       "rating AND permits the next rating up on a thinner GDL, so taken "
                       "alone it would rate this MEA a quarter higher. The fibrous "
                       "Tomadakis-Sotirchos closure, which is the one fitted to carbon paper "
                       "rather than to spheres, refuses all of that. Requiring both is what "
                       "costs the design that quarter of its rating, and a decision that "
                       "needed a particular correlation would not be a decision"),
        },
        "the_transport_engine_interval_is_not_used": {
            "engine_published_uncertainty_kind":
                transport[(selected["thickness_m"],
                           CONSERVATIVE_CLOSURE)]["uncertainty_kind"],
            "engine_ladder_is_informative":
                transport[(selected["thickness_m"],
                           CONSERVATIVE_CLOSURE)]["ladder_is_informative"],
            "detail": ("with no volumetric sink this engine reduces to the identity "
                       "D_eff = D * porosity / tortuosity and reproduces it to round-off, so "
                       "the discretization interval it publishes is about 1e-14 relative. The "
                       "engine says so itself in a warning gate. Quoting it as the "
                       "uncertainty on an oxygen flux would be the most flattering number "
                       "available anywhere in this study, so the measured band used here is "
                       "the spread between the two independent closure runs instead"),
        },
        "measured_bands": {
            "closure_spread_in_effective_diffusivity_relative": (
                abs(selected["closures"]["bruggeman"]["effective_diffusivity_m2_per_s"]
                    - selected["closures"][CONSERVATIVE_CLOSURE][
                        "effective_diffusivity_m2_per_s"])
                / selected["closures"][CONSERVATIVE_CLOSURE][
                    "effective_diffusivity_m2_per_s"]),
            "in_plane_relative_half_width": (
                selected["in_plane_ohmic_half_width_V"] / selected["in_plane_ohmic_loss_V"]),
            "total_loss_interval_V": selected["total_loss_interval_V"],
        },
        "selection_margin": {
            "plateau_thicknesses_m": sorted(c["thickness_m"] for c in plateau),
            "runner_up_thickness_m": (runner_up[0]["thickness_m"] if runner_up else None),
            "runner_up_worst_case_total_loss_V": (runner_up[0]["worst_case_total_loss_V"]
                                                  if runner_up else None),
            "gap_to_runner_up_V": (runner_up[0]["worst_case_total_loss_V"]
                                   - selected["worst_case_total_loss_V"]
                                   if runner_up else None),
            "gap_to_runner_up_relative": ((runner_up[0]["worst_case_total_loss_V"]
                                           - selected["worst_case_total_loss_V"])
                                          / selected["worst_case_total_loss_V"]
                                          if runner_up else None),
            "detail": ("the loss surface near the optimum is flat, and the gap to the runner "
                       "up is a couple of per cent of the loss. What this study claims is the "
                       "two-sided bound -- a refusal above, a computed penalty below -- and "
                       "the ordering, which holds under each closure taken separately. It "
                       "does not claim to resolve the exact thickness to better than the "
                       "spacing of the candidate set"),
        },
        "field_engine_exact_solution_control": {
            "case": "in-plane channel span at an aspect ratio of ten",
            "fem_peak_V": selected_field["in_plane_ohmic_loss_V"],
            "exact_slab_peak_V": selected_field["exact_slab_peak_V"],
            "fem_to_exact_slab_ratio": selected_field["fem_to_exact_slab_ratio"],
            "relative_gap": abs(selected_field["fem_to_exact_slab_ratio"] - 1.0),
            "detail": ("at an aspect ratio of ten the all-Dirichlet rectangle is the "
                       "one-dimensional channel span to e^{-10 pi}, whose peak is exactly "
                       "i*w^2/(8*sigma*t). The finite-element answer reproduces that closed "
                       "form to a few parts in ten million. This confronts the assembly, the "
                       "source integration and the solve against an exact solution of the "
                       "same equations, which no comparison against a transport correlation "
                       "could do"),
        },
        "source_linearity_control": {
            "case_id": linearity["case_id"],
            "scale": LINEARITY_SCALE,
            "scaled_peak_V": linearity.get("value"),
            "unscaled_peak_V": selected_field["in_plane_ohmic_loss_V"],
            "relative_difference": (abs(linearity["value"]
                                        - selected_field["in_plane_ohmic_loss_V"])
                                    / selected_field["in_plane_ohmic_loss_V"]),
            "scaled_run_has_no_envelope_warnings": not [
                g for g in records_by_case[linearity["case_id"]]["gates"]
                if g["kind"] == "envelope" and g["status"] in ("warning", "failed")],
            "detail": ("dividing the source and the conductivity by the same factor puts both "
                       "inside the engine's recommended ranges and cannot change the solution "
                       "of a linear equation. It does not. That is what turns the "
                       "source-range warning carried by every other field arm into a measured "
                       "non-issue rather than an asserted one"),
        },
        "transport_mesh_cross_check": {
            "nominal_n_pores": NOMINAL_N_PORES,
            "cross_check_n_pores": CROSS_CHECK_N_PORES,
            "nominal_effective_diffusivity_m2_per_s":
                conservative_leg["effective_diffusivity_m2_per_s"],
            "cross_check_effective_diffusivity_m2_per_s": cross_transport.get("value"),
            "relative_difference": (
                abs(cross_transport["value"]
                    - conservative_leg["effective_diffusivity_m2_per_s"])
                / conservative_leg["effective_diffusivity_m2_per_s"]),
            "detail": ("a network twice as fine gives the same diffusivity to round-off, "
                       "which is the expected result and is exactly why the engine's own "
                       "interval is not a physical uncertainty here"),
        },
        "field_mesh_cross_check": {
            "nominal_refinement_level": NOMINAL_REFINEMENT_LEVEL,
            "cross_check_refinement_level": CROSS_CHECK_REFINEMENT_LEVEL,
            "nominal_peak_V": selected_field["in_plane_ohmic_loss_V"],
            "cross_check_peak_V": cross_field.get("value"),
            "relative_difference": (abs(cross_field["value"]
                                        - selected_field["in_plane_ohmic_loss_V"])
                                    / selected_field["in_plane_ohmic_loss_V"]),
            "nominal_published_half_width_V": selected_field["uncertainty_half_width"],
            "difference_is_inside_the_published_interval": (
                abs(cross_field["value"] - selected_field["in_plane_ohmic_loss_V"])
                <= 2.0 * selected_field["uncertainty_half_width"]),
            "detail": ("the in-plane interval is a mesh-refinement ladder, so the honest test "
                       "of it is another ladder that does not share its coarsest rung. The "
                       "two answers differ by less than the interval the first one published"),
        },
        "porosity_monotonicity_control": {
            "fixed_tortuosity": 1.0,
            "rows": [{"porosity": r["porosity"], "case_id": r["case_id"],
                      "effective_diffusivity_m2_per_s": r.get("value")}
                     for r in monotonicity],
            "strictly_increasing": all(
                monotonicity[i]["value"] < monotonicity[i + 1]["value"]
                for i in range(len(monotonicity) - 1)),
            "reproduced_prior_probe": {
                "case_id": reproduction["case_id"], "porosity": 0.88, "tortuosity": 1.2,
                "effective_diffusivity_m2_per_s": reproduction.get("value"),
                "is_below_the_porosity_0.80_value_at_tortuosity_1": (
                    reproduction["value"]
                    < next(r["value"] for r in monotonicity if r["porosity"] == 0.80)),
            },
            "detail": ("a prior probe of this lane recorded a LOWER effective diffusivity at "
                       "porosity 0.88 than at 0.80, which would be a genuine defect. It is "
                       "not one. At a tortuosity held at 1 the engine is strictly monotone in "
                       "porosity, and the odd value is reproduced exactly by porosity 0.88 "
                       "with a tortuosity of 1.2, so what differed between the two earlier "
                       "runs was the tortuosity. Porosity 0.88 is also above the engine's "
                       "recommended range and correctly returns an envelope warning"),
        },
        "open_channel_identity_control": {
            "case_id": open_channel["case_id"],
            "effective_diffusivity_m2_per_s": open_channel.get("value"),
            "bulk_diffusivity_m2_per_s": BULK_O2_DIFFUSIVITY_M2_PER_S,
            "relative_gap": abs(open_channel["value"] - BULK_O2_DIFFUSIVITY_M2_PER_S)
            / BULK_O2_DIFFUSIVITY_M2_PER_S,
            "detail": ("porosity 1 with tortuosity 1 is an open channel and the effective "
                       "diffusivity must be the bulk molecular value exactly. It is, to "
                       "round-off, which shows the porous reduction is the only thing the "
                       "engine does to the transport property and that nothing else is "
                       "hiding in the network"),
        },
        "flow_field_topology_sweep": {
            "collected_width_m": CHANNEL_WIDTH_M,
            "rows": topology,
            "detail": ("at a FIXED collected width, elongating the region makes the in-plane "
                       "penalty WORSE, because the two far edges stop contributing: a "
                       "pin-type or perforated collector at an aspect ratio of one carries "
                       "about 59 % of the loss a parallel channel of the same width carries. "
                       "This is electronic only. A pin field also changes the oxygen supply, "
                       "in a way neither engine here models, so no flow-field topology is "
                       "selected on the strength of it"),
        },
        "porosity_sensitivity_axis": {
            "rows": porosity_rows,
            "no_porosity_is_selected": True,
            "detail": ("higher porosity is monotonically better on every axis this study can "
                       "see, because nothing in either engine penalises it: the in-plane "
                       "conductivity is held at a single declared value rather than falling "
                       "as the carbon fraction falls, and there is no compression or "
                       "contact-resistance model. So no porosity is selected. The porosity "
                       "0.88 candidate is additionally INELIGIBLE -- above the transport "
                       "engine's recommended range, envelope warning, no derived limiting "
                       "current published -- and the number withheld from it would have been "
                       "the best in the set. The neglected conductivity-porosity coupling "
                       "points the same way, so the declared 0.70 is the conservative end"),
        },
        "flooding_ladder_where_the_model_stops": {
            "dry_porosity": GDL_POROSITY,
            "closure": CONSERVATIVE_CLOSURE,
            "percolation_threshold": PERCOLATION_THRESHOLD,
            "rows": flooding_rows,
            "highest_tested_saturation_that_sustains_the_rating": max(
                (r["liquid_saturation"] for r in flooding_rows
                 if r.get("sustains_the_rated_current")), default=0.0),
            "saturation_at_which_the_engine_refuses":
                (model_stops_at["liquid_saturation"] if model_stops_at else None),
            "refusal_case_id": (model_stops_at["case_id"] if model_stops_at else None),
            "refusal_failed_gates": (model_stops_at["failed_gates"]
                                     if model_stops_at else []),
            "detail": ("the transport arms are dry, and that is this study's largest gap. It "
                       "is measured rather than merely declared: as liquid water fills the "
                       "pore space the fibrous closure demands a rapidly rising tortuosity, "
                       "the rating becomes unsustainable well before the pores are half full, "
                       "and at a saturation of 0.84 the demanded tortuosity leaves the "
                       "engine's hard domain entirely and the engine returns out_of_scope "
                       "with no number. So the selected design is a DRY-GDL selection whose "
                       "own model is known to expire completely at a saturation of 0.84, and "
                       "to have lost the rating already by a quarter saturation"),
        },
        "thickness_and_rating_grid": candidates,
        "risk_flags": [
            {"flag": "no_liquid_water_and_no_two_phase_transport", "severity": "high",
             "detail": ("the whole transport side is dry. Real cathode GDLs hold liquid water "
                        "and that is what sets real limiting currents; the flooding ladder "
                        "above measures that this study's own model expires at a saturation "
                        "of about 0.84 and that the rating is already lost at a quarter "
                        "saturation. Every number here is an upper bound on the "
                        "oxygen supply, so the transport wall in a wet cell is at a THINNER "
                        "GDL than the one selected")},
            {"flag": "no_ionomer_film_or_catalyst_layer_oxygen_resistance", "severity": "high",
             "detail": ("the oxygen path stops at the catalyst-layer face. The local "
                        "transport resistance through the ionomer film on the platinum, and "
                        "the agglomerate-scale diffusion inside the catalyst layer, are the "
                        "resistances that dominate measured high-current behaviour at low "
                        "platinum loading and neither is modelled. Nothing here can be read "
                        "as a limiting current for a real MEA")},
            {"flag": "the_one_dimensional_under_land_path_is_a_declared_reduction",
             "severity": "medium",
             "detail": ("the worst-case oxygen path is written as the GDL thickness plus half "
                        "the land width in series, which is a 1-D stand-in for a 2-D "
                        "spreading problem. The true path is shorter, so the transport wall "
                        "reported here sits at a thinner GDL than a 2-D model would put it "
                        "and the selection is conservative rather than optimistic. What is "
                        "claimed is the ordering and the existence of the two-sided bound, "
                        "not the absolute position of the wall")},
            {"flag": "the_in_plane_conductivity_is_a_single_declared_number",
             "severity": "medium",
             "detail": (f"{GDL_IN_PLANE_CONDUCTIVITY_S_PER_M:g} S/m for an uncompressed "
                        f"Toray-class carbon paper divides every in-plane loss in this study, "
                        f"and it is not varied with porosity even though a more porous paper "
                        f"has less carbon in it. That neglect flatters HIGH porosity, which "
                        f"is one reason no porosity is selected. Compression raises it and "
                        f"contact resistance at the land, which is absent here, adds to it; "
                        f"the peak in-plane rise is published beside the conductivity so it "
                        f"can be rescaled")},
            {"flag": "no_membrane_and_no_cell_voltage", "severity": "medium",
             "detail": ("no proton conductivity, no hydration-dependent membrane resistance, "
                        "no ORR kinetics and therefore no polarisation curve. Two cathode-side "
                        "loss terms out of five or six are computed; the rating is a transport "
                        "and current-collection statement, not a performance claim")},
            {"flag": "the_flow_field_geometry_is_declared_and_not_selected",
             "severity": "medium",
             "detail": ("the 1 mm channel and 1 mm land are an input, and no open-fraction "
                        "sweep is retained because within these two engines it could not "
                        "decide anything: the loss falls monotonically as the land narrows, "
                        "since contact resistance at the rib, GDL compression and intrusion, "
                        "and water removal from a wide channel are all absent. No "
                        "rib-to-channel ratio is claimed. The retained geometry evidence is "
                        "the aspect-ratio sweep, which is electronic-only")},
            {"flag": "the_selected_thickness_is_a_flat_optimum", "severity": "low",
             "detail": (f"the gap to the runner-up is a couple of per cent of a loss of about "
                        f"{selected['worst_case_total_loss_V'] * 1e3:.0f} mV, and the "
                        f"candidate set is spaced 25 um apart. The two-sided bound is robust "
                        f"and the ordering holds under each closure separately, but the exact "
                        f"thickness is not resolved to better than one grid step")},
        ],
        "claim_boundary": (
            "A cathode gas-diffusion-layer thickness and a rated current density for a PEM "
            "fuel-cell MEA at 80 C on ambient-pressure fully humidified air, chosen on two "
            "cathode-side loss terms that pull the thickness in opposite directions: "
            "steady single-phase Fickian oxygen diffusion over a 1-D worst-case under-land "
            "path solved on a pore network under two named literature tortuosity closures, "
            "and steady in-plane electron conduction across the channel span solved as a "
            "thin-sheet Poisson problem with the lands as the contacted boundary. Seven "
            "thicknesses from 75 to 250 um and four ratings from 0.5 to 1.25 A/cm^2, with a "
            "declared 1.0 mm channel and 1.0 mm land that is an INPUT and is not selected, at "
            "a declared porosity of 0.70 that is also not selected. Cross-checked against the "
            "exact i*w^2/(8*sigma*t) channel-span solution, against the open-channel "
            "diffusivity identity, on a doubled pore network and on a finer mesh. Dry "
            "throughout: no liquid water, no two-phase flow and no saturation-dependent "
            "transport, and a saturation ladder is retained that measures where that model "
            "expires. No membrane hydration and no proton conductivity, no ORR kinetics and "
            "no cell voltage, no ionomer-film or agglomerate oxygen resistance in the "
            "catalyst layer, no compression, no contact resistance at the land, no thermal "
            "field, no microporous layer, no freeze start and no measured MEA. What is "
            "claimed is those two loss terms, the current density the oxygen supply to the "
            "middle of the land can sustain, and which members of this GDL family a dry "
            "single-phase model is entitled to certify at all."),
        "engine_evidence": evidence,
    }
    decision["payload_sha256"] = digest(decision)
    write_json(OUTPUT / "decision.json", decision)
    return decision


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reuse", action="store_true")
    args = parser.parse_args()
    d = run(args.reuse)
    sel = d["selected_design"]
    print(json.dumps({
        "study_id": STUDY_ID,
        "selected": {
            "gdl_thickness_um": sel["gdl_thickness_m"] * 1e6,
            "rated_A_per_cm2": sel["rated_current_density_A_per_cm2"],
            "eta_conc_conservative_mV":
                sel["concentration_overpotential_conservative_closure_V"] * 1e3,
            "eta_ohm_mV": sel["in_plane_ohmic_loss_V"] * 1e3,
            "worst_total_mV": sel["worst_case_total_loss_V"] * 1e3,
            "margin_conservative": sel["transport_margin_conservative_closure"],
        },
        "grid": [
            {"t_um": c["thickness_m"] * 1e6,
             "i_A_per_cm2": c["rated_current_density_A_per_m2"] / 1e4,
             "ok": c["transport_rule_satisfied"],
             "total_mV": (round(c["worst_case_total_loss_V"] * 1e3, 3)
                          if c["worst_case_total_loss_V"] is not None else None)}
            for c in d["thickness_and_rating_grid"]],
        "closure_spread_relative":
            d["measured_bands"]["closure_spread_in_effective_diffusivity_relative"],
        "optimistic_closure_would_pick":
            d["the_closure_choice_is_what_sets_the_wall"][
                "selection_under_the_optimistic_closure_alone"],
        "monotonicity": {
            "strictly_increasing": d["porosity_monotonicity_control"]["strictly_increasing"],
            "rows": [(r["porosity"], r["effective_diffusivity_m2_per_s"])
                     for r in d["porosity_monotonicity_control"]["rows"]],
            "prior_probe_reproduced":
                d["porosity_monotonicity_control"]["reproduced_prior_probe"],
        },
        "exact_control_relative_gap":
            d["field_engine_exact_solution_control"]["relative_gap"],
        "open_channel_relative_gap": d["open_channel_identity_control"]["relative_gap"],
        "flooding": {
            "highest_sustaining_saturation":
                d["flooding_ladder_where_the_model_stops"][
                    "highest_tested_saturation_that_sustains_the_rating"],
            "engine_refuses_at":
                d["flooding_ladder_where_the_model_stops"][
                    "saturation_at_which_the_engine_refuses"]},
        "topology": [(r["aspect_ratio"], r["fraction_of_the_parallel_channel_loss"])
                     for r in d["flow_field_topology_sweep"]["rows"]],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
