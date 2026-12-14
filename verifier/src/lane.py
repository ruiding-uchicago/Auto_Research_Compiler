#!/usr/bin/env python3
"""PhysRoute candidate lane: submit an arbitrary candidate, get a physical number back.

This is deliberately the mirror image of the accepted verifier set:

  accepted set : fixed inputs, hash-pinned, answers "did anything drift?"
  candidate lane: arbitrary inputs, code pinned, answers "what does the physics say?"

Usage
-----
    python3 -B src/lane.py engines
    python3 -B src/lane.py describe --engine cantera_kinetics
    python3 -B src/lane.py run --engine cantera_kinetics --params '{"temperature_K": 900}'
    python3 -B src/lane.py run --request problem.json --run-id my_case
    python3 -B src/lane.py batch --requests problems.json --run-id sweep1
"""

from __future__ import annotations

import argparse
import concurrent.futures
import fcntl
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from contract import (Gate, build_result, digest, sanitize, stable_bytes,  # noqa: E402
                      uncertainty)
from engines import ENGINES, LANE, default_request, engine_ids  # noqa: E402
from artifacts import ArtifactError, validate_artifact, validate_inputs  # noqa: E402
from adapters import (ADAPTERS, validate_adapter_context,  # noqa: E402
                      validate_source_evidence)
from semantics import input_semantic, output_semantic, semantics_compatible  # noqa: E402

sys.path.insert(0, str(LANE / "physlite"))
import physlite  # noqa: E402

RUNS = LANE / "runs"
WORKER_TIMEOUT_DEFAULT = 900.0


def _handoff_semantics_and_context_valid(
    handoff: dict,
    source_semantic: dict,
    expected_semantic: dict,
    *,
    target_engine: str,
    target_parameter: str,
    target_params: dict,
    parameter_value: object,
) -> bool:
    """Validate direct identities and named model-form adapters without conflating them."""
    if not validate_source_evidence(handoff):
        return False
    evidence = handoff["source_record_evidence"]
    source_engine = handoff.get("source_engine")
    source_observable = handoff.get("source_observable")
    if ((evidence.get("engine") or {}).get("id") != source_engine):
        return False
    candidates = []
    if isinstance(evidence.get("observable"), dict):
        candidates.append(evidence["observable"])
    candidates.extend(
        value for value in evidence.get("secondary_observables", [])
        if isinstance(value, dict)
    )
    selected = [value for value in candidates if value.get("name") == source_observable]
    if len(selected) != 1:
        return False
    selected = selected[0]
    request = evidence.get("request") or {}
    pinned_source = output_semantic(
        str(source_engine), str(source_observable), str(selected.get("unit")), request
    )
    if (selected.get("semantic") != pinned_source
            or source_semantic != pinned_source
            or selected.get("value") != parameter_value):
        return False
    mode = handoff.get("mode")
    supplied_context = set(handoff.get("context_attestations", []))
    if mode == "direct_semantic_identity":
        if handoff.get("adapter_id") is not None:
            return False
        compatible, _ = semantics_compatible(source_semantic, expected_semantic)
        required_context = set(source_semantic.get("context_requirements", []))
        required_context.update(expected_semantic.get("context_requirements", []))
        return (
            compatible
            and source_semantic.get("unit") == expected_semantic.get("unit")
            and required_context <= supplied_context
        )
    if mode != "declared_model_form_adapter":
        return False
    adapter = ADAPTERS.get(handoff.get("adapter_id"))
    if adapter is None:
        return False
    if (source_engine != adapter["source_engine"]
            or source_observable != adapter["source_observable"]
            or target_engine != adapter["target_engine"]
            or target_parameter != adapter["target_parameter"]):
        return False
    source_params = request.get("params") or {}
    return (
        source_semantic.get("quantity_id") == adapter["source_quantity_id"]
        and expected_semantic.get("quantity_id") == adapter["target_quantity_id"]
        and source_semantic.get("unit") == adapter["source_unit"]
        and expected_semantic.get("unit") == adapter["target_unit"]
        and handoff.get("approximation") == adapter["approximation"]
        and set(adapter["required_attestations"]) <= supplied_context
        and validate_adapter_context(
            adapter, source_params, target_params, handoff.get("structured_context")
        )
    )


# ------------------------------------------------------------------- Tier -1 screen
def physlite_claim(resolved: dict, payload: dict, engine_id: str = "") -> dict:
    """Assemble everything an engine has said about the world into one PhysLite claim.

    The inputs, the primary observable and every secondary observable go in together.
    That is the point: a law such as the Shockley-Queisser current bound needs the band
    gap from the input side and the current density from the output side, and no single
    engine gate spans both. PhysLite silently ignores any name it does not recognise, so
    over-supplying is free.
    """
    renames = PHYSLITE_NAMES.get(engine_id, {})
    claim: dict = {}
    for name, value in resolved.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        unit = ENGINE_PARAM_UNITS.get(name)
        if unit is None:
            continue
        claim[renames.get(name, name)] = [float(value), unit]

    observable = payload.get("observable") or {}
    for record in [observable] + list((payload.get("diagnostics") or {})
                                      .get("secondary_observables", [])):
        name, value, unit = record.get("name"), record.get("value"), record.get("unit")
        if not name or unit is None or not isinstance(value, (int, float)):
            continue
        if isinstance(value, bool) or not math.isfinite(float(value)):
            continue
        claim.setdefault(renames.get(name, name), [float(value), unit])
    return claim


def physlite_gates(resolved: dict, payload: dict, engine_id: str = "") -> tuple[list[Gate], dict]:
    """Run the Tier -1 screen over an engine's own answer and turn it into gates.

    This is a cross-check, not a duplicate of the engine's gates. The engine checks its
    own internal consistency; PhysLite checks the answer against laws the engine never
    consulted, using a code path that shares nothing with the solver. A refutation here
    is a physical contradiction and is graded as one.
    """
    claim = physlite_claim(resolved, payload, engine_id)
    try:
        report = physlite.screen(claim)
    except Exception as exc:                             # noqa: BLE001
        return ([Gate("physlite_tier_minus_one_screen", "numerical", "not_applicable",
                      f"the Tier -1 screen could not read this result: {exc}")],
                {"verdict": "malformed_claim", "detail": str(exc)})

    # Only a multi-quantity LAW refutation is a physical contradiction. A dimension or
    # unit mismatch means PhysLite and the engine disagree about what a name means -- the
    # PDE engine's `conductivity` is thermal, PhysLite's is electrical -- and grading that
    # as `contradicted` told a caller their physics was refuted when the two subsystems
    # had merely collided in a namespace.
    REFUTATION_KIND = {"dimension": "envelope", "unit": "envelope", "ambiguous": "envelope",
                       "finite": "numerical"}
    gates: list[Gate] = []
    for record in report["checks"]:
        if record["status"] == "refuted":
            prefix = record["check"].split(":")[0]
            gates.append(Gate(f"physlite:{record['check']}",
                              REFUTATION_KIND.get(prefix, "physical"), "failed",
                              record["detail"]))
        elif record["status"] == "implausible":
            # A bound with documented exceptions. Loud, never fatal: the exception may be
            # exactly what the caller is working on.
            gates.append(Gate(f"physlite:{record['check']}", "physical", "warning",
                              record["detail"]))
    verdict = report["verdict"]
    if verdict == "refuted":
        laws = [c for c in report["refuted_by"] if ":" not in c or
                c.split(":")[0] not in ("dimension", "unit", "ambiguous", "finite")]
        summary = (f"the Tier -1 analytic screen refuted this answer on "
                   f"{len(report['refuted_by'])} check(s): "
                   + ", ".join(report["refuted_by"])
                   + (f". {len(laws)} of these are hard laws; the rest are dimension or "
                      f"naming mismatches, which are graded as envelope rather than "
                      f"physical" if len(laws) != len(report["refuted_by"]) else ""))
        gates.append(Gate("physlite_tier_minus_one_screen",
                          "physical" if laws else "envelope", "failed", summary))
    elif verdict == "implausible":
        gates.append(Gate(
            "physlite_tier_minus_one_screen", "physical", "warning",
            f"the Tier -1 screen crossed {len(report['implausible_by'])} bound(s) that "
            f"hold for ordinary materials but have documented exceptions: "
            + ", ".join(report["implausible_by"])
            + ". Each check names its exception. This is a flag for a human, not a "
              "contradiction"))
    elif verdict == "admissible":
        # NOT `passed`. An independent review found that grading this `passed` on a
        # `physical` gate made `decide_verdict` count it toward `supported` -- which is
        # exactly what this module's docstring says must never happen, and it happened on
        # 421 of 672 recorded runs. The screen surviving is the absence of evidence
        # against, and `not_applicable` is how this contract says that.
        gates.append(Gate(
            "physlite_tier_minus_one_screen", "physical", "not_applicable",
            f"{report['checks_run']} dimension and hard-law checks "
            f"({report['laws_applied']} multi-quantity laws) found nothing impossible, so "
            f"nothing here supports the answer either. "
            f"The screen's wall-clock time is deliberately absent from this string: it is "
            f"covered by result_sha256, and a timing would make the hash differ between "
            f"two runs of the same input. This is a screen, not a second opinion on the "
            f"physics: passing it means only that no law that admits no exceptions was "
            f"violated"))
    else:
        gates.append(Gate(
            "physlite_tier_minus_one_screen", "physical", "not_applicable",
            "no Tier -1 law applies to the quantities this engine reports, so the screen "
            "learned nothing; the engine's own gates are the only physical check here"))
    return gates, report


# Explicit PhysLite names. String surgery on an engine's own naming can resolve a
# quantity but still not reach a LAW, because a law names one specific alias:
# `D_eff <= D * porosity` requires `molecular_diffusivity`, and openpnm calls the same
# thing `diffusivity_m2_per_s`; the photovoltaic identity requires
# `power_conversion_efficiency`, and ngspice publishes `efficiency`. Guessing cannot fix
# that -- only the engine knows which of two same-dimension quantities it means. Measured
# before this map, exactly one of twenty-five laws had ever been evaluated on a real
# result, and a claim with an effective diffusivity 2.5 times the molecular one passed.
PHYSLITE_NAMES = {
    "openpnm_transport": {
        "diffusivity_m2_per_s": "molecular_diffusivity",
        "effective_diffusivity_m2_per_s": "effective_diffusivity",
    },
    "ngspice_circuit": {
        # The engine publishes `efficiency_at_1000_W_per_m2`; the two names previously
        # mapped here are emitted by nothing, so `photovoltaic_identity` -- which this
        # engine carries all four inputs for -- never fired.
        "efficiency_at_1000_W_per_m2": "power_conversion_efficiency",
        "open_circuit_voltage_V": "open_circuit_voltage",
        "fill_factor": "fill_factor",
    },
    "solcore_optics": {
        "spectral_Jsc_A_per_m2": "short_circuit_current_density",
        "mean_reflectance": "reflectance",
        "mean_transmittance": "transmittance",
    },
    "solution_chemistry": {
        "debye_length_nm": "debye_length",
        "ionic_strength_exact": "ionic_strength",
        "water_relative_permittivity": "relative_permittivity",
        "temperature_K": "temperature",
    },
    "pygaps_isotherm": {
        # (pygaps emits neither of the two names previously mapped here.)
    },
    "cantera_kinetics": {
        "temperature_K": "temperature",
        "pressure_Pa": "pressure",
    },
    "cadet_column": {
        # CADET's LINEAR-binding partition coefficient, dimensionless -- not a
        # thermodynamic equilibrium constant. Zero is an unretained tracer, the standard
        # hold-up calibration run of every chromatography column, and the registry
        # declares zero inside both the hard domain and the recommended range. PhysLite
        # aliased the name to its `equilibrium_constant` quantity, whose bound is
        # strictly positive, and a run accurate to 2 parts in 1e7 came back
        # `contradicted` with "reject this candidate".
        "linear_equilibrium_constant": "linear_partition_coefficient",
    },
    "devsim_moscap": {
        "oxide_relative_permittivity": "relative_permittivity",
    },
}

ENGINE_PARAM_UNITS = {}
for _spec in ENGINES.values():
    for _name, _tuple in _spec["params"].items():
        _unit = _tuple[0]
        # Dimensionless parameters were dropped, which removed porosity, void_fraction,
        # fill_factor and every mole fraction from the screen -- exactly the quantities
        # PhysLite has laws about. Only the enum-style codes are excluded now, because an
        # integer standing for "which functional" is not a physical quantity.
        if _unit and not _name.endswith(("_code", "_index")):
            ENGINE_PARAM_UNITS.setdefault(_name, _unit)


# --------------------------------------------------------------------------- gates
def envelope_gates(engine_id: str, params: dict) -> tuple[list[Gate], dict]:
    """Check every caller-supplied parameter against declared hard and soft bounds."""
    spec = ENGINES[engine_id]
    gates: list[Gate] = []
    resolved: dict = {}
    known = set(spec["params"])

    unknown = sorted(set(params) - known)
    gates.append(
        Gate(
            "no_unknown_parameters",
            "envelope",
            "failed" if unknown else "passed",
            f"unrecognised parameters: {unknown}" if unknown else "every supplied parameter is declared",
        )
    )

    for name, meta in spec["params"].items():
        unit, default, hard_lo, hard_hi, soft_lo, soft_hi, _desc = meta
        raw = params.get(name, default)
        try:
            # bool is a subclass of int, so float(True) is 1.0 with no complaint. For every
            # parameter whose domain contains 0 or 1 -- porosity, tortuosity, every mole
            # fraction, fill_factor -- a JSON `true` would become a physically meaningful
            # value with a fully green gate sheet. A string is refused for the same reason:
            # "9_00" parses to 900.0 in Python and to nothing anywhere else.
            if isinstance(raw, bool) or not isinstance(raw, (int, float)):
                raise TypeError(f"{type(raw).__name__} is not a number")
            value = float(raw)
        except (TypeError, ValueError):
            gates.append(Gate(f"{name}_is_numeric", "envelope", "failed", f"{name}={raw!r} is not a number"))
            resolved[name] = default
            continue
        if not math.isfinite(value):
            gates.append(Gate(f"{name}_is_finite", "envelope", "failed", f"{name}={raw!r} is not finite"))
            resolved[name] = default
            continue
        resolved[name] = value
        if not (hard_lo <= value <= hard_hi):
            gates.append(
                Gate(
                    f"{name}_within_physical_domain",
                    "envelope",
                    "failed",
                    f"{name}={value:g} {unit} is outside the hard domain [{hard_lo:g}, {hard_hi:g}]",
                )
            )
        elif not (soft_lo <= value <= soft_hi):
            # Judgement boundary: recorded, never silently fatal, caller decides. Graded
            # `warning` rather than `passed`, because `gate_summary` is what a machine
            # consumer reads: a 20 C discharge four times past the parameter set's
            # validated maximum previously appeared there as 15 of 15 passed with
            # escalation_required false. The word WARNING inside a free-text detail is
            # not a signal anything downstream can act on.
            gates.append(
                Gate(
                    f"{name}_within_recommended_range",
                    "envelope",
                    "warning",
                    f"{name}={value:g} {unit} is outside the recommended range "
                    f"[{soft_lo:g}, {soft_hi:g}]; the result is reported but the model is being "
                    f"extrapolated and this is a judgement boundary, not a physical limit",
                )
            )
        else:
            gates.append(
                Gate(f"{name}_within_recommended_range", "envelope", "passed", f"{name}={value:g} {unit}")
            )
    return gates, resolved


def cross_parameter_gates(engine_id: str, p: dict) -> list[Gate]:
    """Objective relations between parameters that a single-bound check cannot express."""
    g: list[Gate] = []

    def add(name, ok, detail):
        g.append(Gate(name, "envelope", "passed" if ok else "failed", detail))

    if engine_id == "solcore_optics":
        add(
            "wavelength_range_ordered",
            p["wavelength_max_nm"] > p["wavelength_min_nm"],
            f"[{p['wavelength_min_nm']:g}, {p['wavelength_max_nm']:g}] nm",
        )
    if engine_id == "pyimpspec_eis":
        add(
            "frequency_range_ordered",
            p["frequency_max_Hz"] > p["frequency_min_Hz"],
            f"[{p['frequency_min_Hz']:g}, {p['frequency_max_Hz']:g}] Hz",
        )
    if engine_id == "openpnm_transport":
        add(
            "inlet_above_outlet_concentration",
            p["inlet_concentration_mol_per_m3"] >= p["outlet_concentration_mol_per_m3"],
            "a diffusive driving force requires c_in >= c_out",
        )
        add("n_pores_is_integer", float(p["n_pores"]).is_integer(), f"n_pores={p['n_pores']}")
    if engine_id == "pygaps_isotherm":
        add(
            "bulk_fractions_sum_to_one",
            0.0 <= p["bulk_fraction_A"] <= 1.0,
            f"y_A={p['bulk_fraction_A']:g}, y_B={1.0 - p['bulk_fraction_A']:g}",
        )
    if engine_id == "cantera_kinetics":
        add(
            "inlet_fraction_leaves_room_for_B",
            0.0 <= p["inlet_mole_fraction_A"] <= 1.0,
            f"x_A={p['inlet_mole_fraction_A']:g}",
        )
    if engine_id == "devsim_moscap":
        add(
            "oxide_thin_relative_to_substrate",
            p["oxide_thickness_nm"] * 1e-3 < p["silicon_thickness_um"] * 1e3,
            "the oxide must be thinner than the substrate",
        )
    if engine_id == "devsim_fet":
        half = p["effective_gate_shift_half_width_V"]
        lower_shift = p["effective_gate_voltage_shift_V"] - half
        upper_shift = p["effective_gate_voltage_shift_V"] + half
        add(
            "gate_sweep_is_strictly_increasing",
            p["gate_sweep_min_V"] < p["gate_sweep_max_V"],
            f"gate sweep [{p['gate_sweep_min_V']:g}, {p['gate_sweep_max_V']:g}] V",
        )
        add(
            "entire_shift_interval_stays_inside_device_gate_range",
            p["gate_sweep_min_V"] + lower_shift >= -1.0
            and p["gate_sweep_max_V"] + upper_shift <= 1.0,
            f"shift interval [{lower_shift:g}, {upper_shift:g}] V applied to baseline "
            f"[{p['gate_sweep_min_V']:g}, {p['gate_sweep_max_V']:g}] V must remain in "
            "the fixture range [-1, 1] V",
        )
    return g


# --------------------------------------------------------------------------- driver
def budget_note(timeout: float) -> str:
    """The one place this sentence is written.

    The caller distinguishes "ran out of clock" from every other worker failure by
    comparing against this exactly, so the two must never drift apart.
    """
    return f"worker exceeded the {timeout:g} s budget"


def call_worker(engine_id: str, params: dict, timeout: float,
                artifacts: list[dict] | None = None) -> tuple[bool, dict, str]:
    spec = ENGINES[engine_id]
    interpreter = spec["interpreter"]
    worker = spec["worker"]
    if not Path(interpreter).exists():
        return False, {}, f"interpreter is missing: {interpreter}"
    if not Path(worker).exists():
        return False, {}, f"worker is missing: {worker}"
    payload = dict(params)
    if artifacts:
        payload["__artifacts__"] = artifacts
    if spec.get("native_binary"):
        payload["__native_binary__"] = spec["native_binary"]
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["MPLBACKEND"] = "Agg"
    env.setdefault("OMP_NUM_THREADS", "1")
    try:
        proc = subprocess.run(
            [interpreter, "-B", worker],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            # A native solver that writes one non-UTF-8 byte to stderr must not destroy an
            # answer that has already been computed.
            errors="replace",
            timeout=timeout,
            env=env,
            cwd=str(LANE),
        )
    except subprocess.TimeoutExpired:
        return False, {}, budget_note(timeout)
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout or "").strip().splitlines()
        return False, {}, f"worker exited {proc.returncode}: " + (" | ".join(tail[-3:]) if tail else "no output")
    bodies = [line[len("__RESULT__"):] for line in proc.stdout.splitlines()
              if line.startswith("__RESULT__")]
    if not bodies:
        return False, {}, "worker produced no __RESULT__ line"
    if len(bodies) > 1:
        # Taking the last line let a second emission silently overwrite the first,
        # including its failing gates: a spoof line flipped a `contradicted` run with a
        # violated conservation law into `supported`. A worker that says two different
        # things has not said anything.
        return False, {}, (f"worker emitted {len(bodies)} __RESULT__ lines; refusing to "
                           f"guess which is the answer")
    try:
        payload = json.loads(bodies[0])
    except json.JSONDecodeError as exc:
        return False, {}, f"worker emitted malformed JSON: {exc}"
    if not isinstance(payload, dict):
        return False, {}, (f"worker emitted a {type(payload).__name__} as its __RESULT__ "
                           f"payload; the contract is an object")
    # Solver libraries routinely warn on stderr about non-convergence, singular matrices
    # and fallback paths while still exiting 0. Discarding that discarded the solver's own
    # statement that it did not converge.
    stderr_tail = (proc.stderr or "")[-4000:]
    if stderr_tail.strip():
        # Top level, not inside diagnostics: it is listed in HASH_EXCLUDES so that solver
        # chatter carrying timestamps and pids cannot change result_sha256.
        payload["worker_stderr_tail"] = stderr_tail
    return True, payload, ""


def run_one(
    engine_id: str,
    params: dict,
    *,
    timeout: float = WORKER_TIMEOUT_DEFAULT,
    artifacts: list[dict] | None = None,
    handoff_provenance: list[dict] | None = None,
) -> dict:
    if engine_id not in ENGINES:
        raise SystemExit(f"unknown engine {engine_id!r}; known: {engine_ids()}")
    spec = ENGINES[engine_id]
    started = time.monotonic()

    gates, resolved = envelope_gates(engine_id, params)
    gates.extend(cross_parameter_gates(engine_id, resolved))

    input_artifacts = list(artifacts or [])
    artifact_error = None
    required_artifacts = dict(spec.get("required_input_artifacts", {}))
    try:
        validate_inputs(
            input_artifacts,
            list(spec.get("input_artifact_kinds", [])),
            required_artifacts,
        )
    except ArtifactError as exc:
        artifact_error = str(exc)
    gates.append(Gate(
        "input_artifacts_are_valid_and_supported", "envelope",
        "failed" if artifact_error else "passed",
        artifact_error or (
            f"{len(input_artifacts)} content-addressed artifact(s) validated; accepted "
            f"kinds are {list(spec.get('input_artifact_kinds', []))}; required roles are "
            f"{required_artifacts}"
        ),
    ))

    provenance = list(handoff_provenance or [])
    provenance_error = None
    provenance_parameters: set[str] = set()
    for item in provenance:
        if not isinstance(item, dict):
            provenance_error = "every handoff provenance entry must be an object"
            break
        parameter = item.get("parameter") or {}
        handoff = item.get("handoff") or {}
        name = parameter.get("name")
        source_semantic = handoff.get("source_semantic")
        if isinstance(name, str) and name in spec["params"]:
            expected_semantic = input_semantic(engine_id, name, str(spec["params"][name][0]))
        else:
            expected_semantic = None
        hashes = (
            str(handoff.get("source_result_sha256", "")),
            str(handoff.get("source_request_sha256", "")),
        )
        semantic_ok = False
        if isinstance(source_semantic, dict) and expected_semantic is not None:
            semantic_ok = _handoff_semantics_and_context_valid(
                handoff, source_semantic, expected_semantic,
                target_engine=engine_id,
                target_parameter=name,
                target_params=resolved,
                parameter_value=parameter.get("value"),
            )
        if (item.get("target_engine") != engine_id or not isinstance(name, str)
                or name not in spec["params"]
                or parameter.get("value") != resolved.get(name)
                or parameter.get("unit") != spec["params"][name][0]
                or parameter.get("semantic") != expected_semantic
                or not semantic_ok
                or any(not re.fullmatch(r"[0-9a-f]{64}", value) for value in hashes)
                or any(set(value) == {"0"} for value in hashes)):
            provenance_error = (
                "handoff provenance must match the resolved parameter, pinned input "
                "semantics and a compatible source semantic, and carry nonzero lowercase "
                "SHA-256 source request/result hashes"
            )
            break
        if name in provenance_parameters:
            provenance_error = f"duplicate handoff provenance for parameter {name!r}"
            break
        provenance_parameters.add(name)
    required_handoffs = set(spec.get("required_handoff_parameters", []))
    missing_handoffs = sorted(required_handoffs - provenance_parameters)
    if not provenance_error and missing_handoffs:
        provenance_error = (
            "missing typed, hash-addressed handoff provenance for parameters: "
            + "; ".join(missing_handoffs)
        )
    gates.append(Gate(
        "numeric_handoff_provenance_is_complete", "envelope",
        "failed" if provenance_error else "passed",
        provenance_error or (
            f"{len(provenance)} typed numeric handoff record(s) validated; required "
            f"parameters are {sorted(required_handoffs)}"
        ),
    ))

    request = {"engine": engine_id, "params": resolved, "supplied": params,
               "artifacts": input_artifacts}
    if provenance or required_handoffs:
        request["handoff_provenance"] = provenance

    if any(g.kind == "envelope" and g.status == "failed" for g in gates):
        # Fail fast: never run a solver outside its declared domain.
        return build_result(
            engine_id=engine_id,
            engine_version="not invoked",
            interpreter=spec["interpreter"],
            request=request,
            observable=None,
            gates=gates,
            engine_ok=False,
            engine_note="the solver was not invoked because the input is out of envelope",
            diagnostics={"solver_invoked": False},
            scope=spec["scope"],
            exclusions=spec["exclusions"],
            duration_seconds=time.monotonic() - started,
        )

    ok, payload, note = call_worker(engine_id, resolved, timeout, input_artifacts)
    if not ok:
        # A wall-clock timeout is not a physical or numerical finding, so it gets its own
        # verdict rather than sharing `inconclusive` with "the physics is unsettled".
        ran_out_of_clock = note == budget_note(timeout)
        return build_result(
            engine_id=engine_id,
            engine_version="unavailable",
            interpreter=spec["interpreter"],
            request=request,
            observable=None,
            gates=gates,
            engine_ok=False,
            engine_note=note,
            diagnostics={"solver_invoked": True, "failure": note,
                         "wall_clock_budget_seconds": timeout},
            scope=spec["scope"],
            exclusions=spec["exclusions"],
            duration_seconds=time.monotonic() - started,
            budget_exceeded=ran_out_of_clock,
        )

    raw_gates = payload.get("gates", [])
    if not isinstance(raw_gates, list):
        raw_gates = [raw_gates]
    for item in raw_gates:
        try:
            gates.append(Gate(item["name"], item["kind"], item["status"], item["detail"]))
        except (KeyError, ValueError, TypeError, AttributeError) as exc:
            # A malformed gate used to raise out of the lane with exit code 1 -- the same
            # code as `inconclusive` -- and no record was written at all. A caller could
            # not tell "the physics is unsettled" from "the tool is broken".
            gates.append(Gate("worker_gate_was_malformed", "numerical", "failed",
                              f"the worker emitted an uninterpretable gate {item!r}: "
                              f"{type(exc).__name__}: {exc}"))

    screen_gates, screen_report = physlite_gates(resolved, payload, engine_id)
    gates.extend(screen_gates)

    diagnostics = dict(payload.get("diagnostics") or {})
    diagnostics["physlite"] = {
        "verdict": screen_report.get("verdict"),
        "refuted_by": screen_report.get("refuted_by", []),
        "checks_run": screen_report.get("checks_run", 0),
        "laws_applied": screen_report.get("laws_applied", 0),
        "note": "an independent analytic screen that shares no code with the solver; its "
                "wall-clock time is deliberately not recorded here, because a result "
                "record must be reproducible byte for byte",
    }
    payload = dict(payload)
    payload["diagnostics"] = diagnostics
    output_artifacts = payload.get("artifacts", [])
    artifact_output_error = None
    if not isinstance(output_artifacts, list):
        artifact_output_error = "worker artifacts field is not a list"
        output_artifacts = []
    else:
        try:
            for artifact in output_artifacts:
                validate_artifact(artifact)
        except ArtifactError as exc:
            artifact_output_error = str(exc)
            output_artifacts = []
    gates.append(Gate(
        "output_artifacts_are_content_addressed", "numerical",
        "failed" if artifact_output_error else "passed",
        artifact_output_error or f"{len(output_artifacts)} output artifact(s) validated",
    ))

    return build_result(
        engine_id=engine_id,
        engine_version=str(payload.get("engine_version", "?")),
        interpreter=spec["interpreter"],
        request=request,
        observable=payload.get("observable"),
        gates=gates,
        engine_ok=bool(payload.get("ok", True)),
        engine_note=str(payload.get("note", "")),
        diagnostics=payload.get("diagnostics", {}),
        artifacts=output_artifacts,
        scope=spec["scope"],
        exclusions=spec["exclusions"],
        duration_seconds=time.monotonic() - started,
    )


# --------------------------------------------------------------------------- cli
def cmd_engines() -> int:
    rows = []
    for eid in engine_ids():
        s = ENGINES[eid]
        rows.append(
            {
                "id": eid,
                "domain": s["domain"],
                "title": s["title"],
                "library": s["library"],
                "observable": s["observable"][0],
                "unit": s["observable"][1],
                "parameters": len(s["params"]),
                "interpreter_present": Path(s["interpreter"]).exists(),
            }
        )
    sys.stdout.write(json.dumps({"engines": rows}, indent=1, sort_keys=True) + "\n")
    return 0


def cmd_describe(engine_id: str) -> int:
    s = ENGINES[engine_id]
    out = {
        "id": engine_id,
        "domain": s["domain"],
        "title": s["title"],
        "scope": s["scope"],
        "exclusions": s["exclusions"],
        "observable": {"name": s["observable"][0], "unit": s["observable"][1]},
        "required_numeric_handoffs": list(s.get("required_handoff_parameters", [])),
        "accepted_input_artifact_kinds": list(s.get("input_artifact_kinds", [])),
        "required_input_artifacts": dict(s.get("required_input_artifacts", {})),
        "output_artifacts": dict(s.get("output_artifacts", {})),
        "parameters": {
            n: {
                "unit": m[0],
                "default": m[1],
                "hard_domain": [m[2], m[3]],
                "recommended_range": [m[4], m[5]],
                "description": m[6],
            }
            for n, m in s["params"].items()
        },
        "example_request": {
            "engine": engine_id,
            "params": default_request(engine_id),
            **(
                {
                    "artifacts": [
                        {
                            "role": role,
                            "kind": kind,
                            "placeholder": "supply a valid physroute.artifact.v1 object",
                        }
                        for role, kind in s.get("required_input_artifacts", {}).items()
                    ]
                }
                if s.get("required_input_artifacts")
                else {}
            ),
            **(
                {
                    "handoff_provenance": [
                        {
                            "parameter": name,
                            "placeholder": (
                                "supply a typed handoff carrying the source request/result "
                                "SHA-256 and required context attestations"
                            ),
                        }
                        for name in s.get("required_handoff_parameters", [])
                    ]
                }
                if s.get("required_handoff_parameters")
                else {}
            ),
        },
    }
    sys.stdout.write(json.dumps(out, indent=1, sort_keys=True) + "\n")
    return 0


RUN_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


class ResultConflictError(RuntimeError):
    """A run collection already contains a different result for one request."""


def validate_run_id(run_id: str) -> None:
    if not RUN_ID_RE.fullmatch(run_id) or run_id in (".", ".."):
        raise ValueError(
            "run-id must be 1-128 characters from letters, digits, dot, underscore or "
            "hyphen, beginning with a letter or digit"
        )


def _atomic_write(path: Path, value: dict) -> None:
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    tmp.write_bytes(stable_bytes(value))
    os.replace(tmp, path)


GENERATED_RUN_JSON_FILES = frozenset({
    "RUN_MANIFEST.json",
    "batch_summary.json",
    "golden_summary.json",
    "GOLDEN_REPORT.json",
})


def _refresh_untracked_run_json(folder: Path, manifest: dict) -> None:
    tracked = {item["file"] for item in manifest.get("entries", [])}
    manifest["untracked_legacy_json"] = sorted(
        candidate.name for candidate in folder.glob("*.json")
        if candidate.name not in tracked | GENERATED_RUN_JSON_FILES
    )


def refresh_run_manifest(folder: Path) -> None:
    """Refresh derived run-inventory fields after a runner writes its summary."""
    manifest_path = folder / "RUN_MANIFEST.json"
    lock_path = folder / ".manifest.lock"
    with lock_path.open("a+", encoding="utf-8") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("schema") != "physroute.run_manifest.v1":
            raise ResultConflictError(f"{manifest_path} has an unknown manifest schema")
        _refresh_untracked_run_json(folder, manifest)
        _atomic_write(manifest_path, manifest)


def _update_run_manifest(folder: Path, record: dict, path: Path, index: int | None) -> None:
    manifest_path = folder / "RUN_MANIFEST.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("schema") != "physroute.run_manifest.v1":
            raise ResultConflictError(
                f"{manifest_path} has an unknown manifest schema"
            )
    else:
        manifest = {"schema": "physroute.run_manifest.v1", "entries": []}

    locator = (f"batch_index:{index:06d}" if index is not None
               else f"request:{record['request_sha256']}")
    entry = {
        "locator": locator,
        "file": path.name,
        "engine": record["engine"]["id"],
        "request_sha256": record["request_sha256"],
        "result_sha256": record["result_sha256"],
        "verdict": record["verdict"],
    }
    if record.get("case_id") is not None:
        entry["case_id"] = record["case_id"]

    entries = {item["locator"]: item for item in manifest.get("entries", [])}
    existing = entries.get(locator)
    if existing is not None and existing != entry:
        raise ResultConflictError(
            f"run locator {locator!r} already maps to a different result: "
            f"{existing.get('result_sha256')} != {entry['result_sha256']}"
        )
    entries[locator] = entry
    manifest["entries"] = [entries[key] for key in sorted(entries)]
    _refresh_untracked_run_json(folder, manifest)
    _atomic_write(manifest_path, manifest)


def save(record: dict, run_id: str, index: int | None = None) -> Path:
    validate_run_id(run_id)
    RUNS.mkdir(parents=True, exist_ok=True)
    folder = RUNS / run_id
    folder.mkdir(parents=True, exist_ok=True)
    request_tag = record["request_sha256"][:16]
    stem = (f"{record['engine']['id']}__{request_tag}" if index is None else
            f"{index:03d}_{record['engine']['id']}__{request_tag}")
    path = folder / f"{stem}.json"
    # Atomic: a crash or a full disk mid-write must not leave a truncated artifact that
    # still parses as JSON and is indistinguishable from a real result.
    # The temp name carries the pid. Two lane processes writing into the same run-id
    # both computed the same free filename, both wrote the same `.json.tmp`, and the
    # first `os.replace` removed it out from under the second, which then died with
    # FileNotFoundError after the physics had already been computed.
    lock_path = folder / ".manifest.lock"
    with lock_path.open("a+", encoding="utf-8") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        if path.exists():
            existing = json.loads(path.read_text(encoding="utf-8"))
            if (existing.get("request_sha256") != record.get("request_sha256")
                    or existing.get("result_sha256") != record.get("result_sha256")):
                raise ResultConflictError(
                    f"{path} already contains a different result for this request; "
                    "choose a new run-id instead of silently replacing evidence"
                )
        else:
            _atomic_write(path, record)
        _update_run_manifest(folder, record, path, index)
    return path


def cmd_run(args) -> int:
    if args.request:
        req = json.loads(Path(args.request).read_text(encoding="utf-8"))
        engine_id = req["engine"]
        params = req.get("params", {})
        artifacts = req.get("artifacts", [])
        handoff_provenance = req.get("handoff_provenance", [])
    else:
        engine_id = args.engine
        params = json.loads(args.params) if args.params else {}
        artifacts = []
        handoff_provenance = []
    record = run_one(
        engine_id,
        params,
        timeout=args.timeout,
        artifacts=artifacts,
        handoff_provenance=handoff_provenance,
    )
    path = save(record, args.run_id)
    # The same sanitized document that was hashed and saved. A bare json.dumps let bare
    # NaN/Infinity tokens onto stdout, so the printed document did not match the archived
    # one and did not match the result_sha256 printed beside it.
    sys.stdout.write(json.dumps(sanitize(record), indent=1, sort_keys=True,
                                allow_nan=False) + "\n")
    sys.stderr.write(f"saved: {path}\n")
    # Distinct exit codes so a shell caller can act without parsing JSON.
    return {"supported": 0, "inconclusive": 1, "contradicted": 3, "out_of_scope": 4,
            # Shares `inconclusive`'s code because both mean "no answer yet"; the record
            # says which, and only this one is fixed by raising --timeout.
            "budget_exceeded": 1}[
        record["verdict"]
    ]


def _execute_batch_problem(index: int, problem: dict, timeout: float) -> tuple[int, dict, float]:
    started = time.monotonic()
    engine_id = problem.get("engine")
    try:
        if engine_id not in ENGINES:
            raise ValueError(
                f"unknown engine {engine_id!r}; a batch case naming an engine that does not "
                f"exist is a finding about the batch, not a reason to lose every other case")
        record = run_one(
            engine_id,
            problem.get("params", {}),
            timeout=timeout,
            artifacts=problem.get("artifacts", []),
            handoff_provenance=problem.get("handoff_provenance", []),
        )
    # BaseException, not Exception. run_one raises SystemExit for an unknown engine, and
    # SystemExit is not an Exception -- so `except Exception` let it past the handler whose
    # whole purpose is "a lane-level crash is itself a finding", killing the pool and
    # throwing away every case that had already completed. A 200-case sweep with one typo
    # lost all 200 results and the summary.
    except BaseException as exc:  # a lane-level crash is itself a finding
        spec = ENGINES.get(engine_id)
        if spec is None:
            # No spec means no contract record can be built -- there is no observable name,
            # no unit and no gate vocabulary to build one from. It is marked instead, so the
            # summary can count it as a failure without pretending it produced a result.
            return index, {"lane_error": f"{type(exc).__name__}: {exc}",
                           "engine": engine_id}, time.monotonic() - started
        record = build_result(
            engine_id=engine_id,
            engine_version="?",
            interpreter=spec["interpreter"],
            request={
                "engine": engine_id,
                "params": problem.get("params", {}),
                "artifacts": problem.get("artifacts", []),
                "handoff_provenance": problem.get("handoff_provenance", []),
            },
            observable=None,
            gates=[Gate(
                "lane_execution_completed", "numerical", "failed",
                f"lane raised {type(exc).__name__}: {exc}",
            )],
            engine_ok=False,
            engine_note=f"lane raised {type(exc).__name__}: {exc}",
            diagnostics={"lane_exception": repr(exc)},
            scope=spec["scope"],
            exclusions=spec["exclusions"],
        )
    return index, record, time.monotonic() - started


def cmd_batch(args) -> int:
    # An empty problem list used to reach the summary write before save() had created the
    # directory, and crashed with FileNotFoundError -- exit 1, which a caller reads as
    # `inconclusive` rather than "nothing to do".
    # Validate before touching the filesystem. save() also validates, but batch creates
    # its summary directory before the first record exists; doing that first allowed a
    # malformed label such as ../case to create a directory outside runs/.
    validate_run_id(args.run_id)
    (RUNS / args.run_id).mkdir(parents=True, exist_ok=True)
    problems = json.loads(Path(args.requests).read_text(encoding="utf-8"))
    if isinstance(problems, dict):
        # KeyError, not `.get(..., [])`. The summary this same function writes calls them
        # "cases" and --run-id labels them case_id, so `{"cases": [...]}` is the natural
        # typo -- and with a silent default it ran zero problems and exited 0, which reads
        # in CI as "everything verified".
        if "problems" not in problems:
            raise SystemExit(
                f"batch requests object has no 'problems' key (found: "
                f"{sorted(problems)}); refusing rather than running nothing and "
                f"reporting success")
        problems = problems["problems"]
    if not isinstance(problems, list):
        raise SystemExit("batch requests must be a list or an object with a problems list")
    if not problems:
        raise SystemExit("batch requests list is empty; there is nothing to verify")
    if not 1 <= args.workers <= 16:
        raise SystemExit("--workers must be between 1 and 16")

    completed: dict[int, tuple[dict, float]] = {}
    if args.workers == 1:
        for i, problem in enumerate(problems):
            _, record, elapsed = _execute_batch_problem(i, problem, args.timeout)
            completed[i] = (record, elapsed)
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = [
                pool.submit(_execute_batch_problem, i, problem, args.timeout)
                for i, problem in enumerate(problems)
            ]
            for future in concurrent.futures.as_completed(futures):
                i, record, elapsed = future.result()
                completed[i] = (record, elapsed)

    summary = []
    lane_errors = 0
    for i, prob in enumerate(problems):
        engine_id = prob.get("engine")
        label = prob.get("id", f"case{i:03d}")
        record, elapsed = completed[i]
        if "lane_error" in record:
            # Counted and named, not saved and not silently dropped. Saving would require
            # inventing an observable this case never had.
            lane_errors += 1
            summary.append({"case_id": label, "engine": engine_id,
                            "verdict": "lane_error", "observable": None,
                            "value": None, "unit": None, "record": None,
                            "seconds": round(elapsed, 3),
                            "lane_error": record["lane_error"]})
            continue
        record["case_id"] = label
        record["case_title"] = prob.get("title", "")
        record["case_scenario"] = prob.get("scenario", "")
        path = save(record, args.run_id, index=i)
        obs = record["observable"]
        summary.append(
            {
                "case_id": label,
                "engine": engine_id,
                "verdict": record["verdict"],
                "observable": obs["name"],
                "value": obs["value"],
                "unit": obs["unit"],
                "uncertainty_kind": obs["uncertainty"]["kind"],
                "file": path.name,
            }
        )
        sys.stderr.write(
            f"[{i + 1}/{len(problems)}] {label:<28} {engine_id:<20} "
            f"{record['verdict']:<13} {obs['name']}={obs['value']} {obs['unit']} "
            f"({elapsed:.2f} s)\n"
        )
    out = {
        "run_id": args.run_id,
        "total": len(summary),
        "verdicts": {
            v: sum(1 for s in summary if s["verdict"] == v)
            for v in ("supported", "contradicted", "inconclusive", "out_of_scope",
                      "budget_exceeded")
        },
        # Cases the lane could not run at all -- an unknown engine, a malformed problem.
        # They are not a verdict: no physics was attempted. Counting them here rather than
        # folding them into `inconclusive` keeps "the machine could not start" distinct from
        # "the physics is unsettled", which is the same distinction budget_exceeded draws.
        "lane_errors": lane_errors,
        "produced_a_number": sum(1 for s in summary if s["value"] is not None),
        "cases": summary,
    }
    (RUNS / args.run_id / "batch_summary.json").write_bytes(stable_bytes(out))
    sys.stdout.write(json.dumps(sanitize(out), indent=1, sort_keys=True,
                                allow_nan=False) + "\n")
    # A CI job that runs a batch and reads the exit code was seeing green while every
    # candidate in the batch had been refuted.
    #
    # A lane error outranks every verdict: it means a case did not run, so the batch did not
    # cover what it was asked to cover, and no verdict count describes that. `out_of_scope`
    # was also being masked by any single `inconclusive`, so the three are ordered here by
    # how much they invalidate the run rather than by how bad they sound.
    if lane_errors:
        return 2
    if out["verdicts"]["contradicted"]:
        return 3
    if out["verdicts"]["inconclusive"] or out["verdicts"]["budget_exceeded"]:
        return 1
    if out["verdicts"]["out_of_scope"]:
        return 4
    return 0


def cmd_prescreen(args) -> int:
    """Screen a proposed answer before committing a solver to it."""
    if args.file:
        with open(args.file, encoding="utf-8") as fh:
            claim = json.load(fh)
    elif args.claim:
        claim = json.loads(args.claim)
    else:
        claim = json.load(sys.stdin)
    try:
        report = physlite.screen(claim)
    except Exception as exc:                             # noqa: BLE001
        print(json.dumps({"verdict": "malformed_claim", "detail": str(exc)}, indent=2))
        return 2
    print(json.dumps(report, indent=2, allow_nan=False))
    return {"refuted": 3, "implausible": 5, "admissible": 0,
            "insufficient_input": 1}[report["verdict"]]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="mode", required=True)
    sub.add_parser("engines")
    d = sub.add_parser("describe")
    d.add_argument("--engine", required=True, choices=engine_ids())
    r = sub.add_parser("run")
    r.add_argument("--engine", choices=engine_ids())
    r.add_argument("--params", help="JSON object of parameters")
    r.add_argument("--request", help="path to a JSON request file")
    r.add_argument("--run-id", default="adhoc")
    r.add_argument("--timeout", type=float, default=WORKER_TIMEOUT_DEFAULT)
    s = sub.add_parser("prescreen", help="Tier -1 analytic screen, no solver, milliseconds")
    s.add_argument("--claim", help="JSON object of quantity -> [value, unit]")
    s.add_argument("--file", help="path to such a JSON object")
    b = sub.add_parser("batch")
    b.add_argument("--requests", required=True)
    b.add_argument("--run-id", required=True)
    b.add_argument("--timeout", type=float, default=WORKER_TIMEOUT_DEFAULT)
    b.add_argument(
        "--workers", type=int, default=1,
        help="independent solver subprocesses to run concurrently (default: 1)",
    )
    args = parser.parse_args(argv)
    if args.mode == "engines":
        return cmd_engines()
    if args.mode == "describe":
        return cmd_describe(args.engine)
    if args.mode == "prescreen":
        return cmd_prescreen(args)
    if args.mode == "run":
        if not args.engine and not args.request:
            parser.error("run needs --engine or --request")
        return cmd_run(args)
    return cmd_batch(args)


if __name__ == "__main__":
    raise SystemExit(main())
