#!/usr/bin/env python3
"""Execute and record the registered candidate-lane engines for this study.

The co-design solver records in ``outputs/application_evidence`` are intentionally
retained as study-specific evidence.  This module adds a separate validation lane that
calls the registered ``src.lane.run_one`` API, which dispatches the registry-pinned
worker and returns the candidate-result contract.  The three registered engines have
different scopes from the full CO2/CH4 process, so every call is labelled as an
independent reduced-order validation with an explicit model-form adapter.

The output records are immutable at their stable paths: an existing record is reused
only when its request, selected-design bindings, source hashes, and candidate-result
contract all match.  A mismatch raises rather than silently replacing evidence.
"""

from __future__ import annotations

import argparse
import json
import shlex
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
LANE_ROOT = HERE.parents[1]
SRC = LANE_ROOT / "src"
sys.path.insert(0, str(SRC))

from contract import digest, verify as verify_candidate_result  # noqa: E402
from engines import ENGINES  # noqa: E402
from lane import run_one  # noqa: E402

from core import dump_json, read_json, sha256_file, write_json  # noqa: E402


STUDY_ID = "co2_ch4_separation"
VALIDATION_DIR = HERE / "outputs" / "registered_wrapper_validation"
INDEX_PATH = VALIDATION_DIR / "INDEX.json"
REGISTERED_ENGINE_IDS = ("raspa3_gcmc", "pygaps_isotherm", "ruptura_column")
STAGE_SCHEMA = "physroute.registered_wrapper_validation.v2"
LEGACY_STAGE_SCHEMA = "physroute.registered_wrapper_validation.v1"
INDEX_SCHEMA = "physroute.registered_wrapper_validation_index.v1"
RECORD_HASH_EXCLUDES = ("record_sha256", "hash_excludes")
WRAPPER_TIMEOUT_S = 900.0


def _study_relative(path: Path) -> str:
    return str(path.resolve().relative_to(HERE.resolve()))


def _lane_relative_or_absolute(path: Path) -> str:
    resolved = path.resolve()
    try:
        return str(resolved.relative_to(LANE_ROOT.resolve()))
    except ValueError:
        return str(resolved)


def _source(path: Path, role: str) -> dict[str, str]:
    resolved = path.resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"provenance source is missing: {path}")
    return {
        "path": _lane_relative_or_absolute(resolved),
        "role": role,
        "sha256": sha256_file(resolved),
    }


def _selected_design(selected_document: dict[str, Any]) -> dict[str, Any]:
    selected = selected_document.get("selected_design", selected_document)
    if not isinstance(selected, dict):
        raise ValueError("selected design document does not contain an object")
    required = {
        "label": "design_MFI_500000Pa_L0p5_u0p04",
        "material": "MFI",
        "temperature_K": 300.0,
        "adsorption_pressure_Pa": 500000.0,
        "desorption_pressure_Pa": 100000.0,
    }
    for key, expected in required.items():
        if selected.get(key) != expected:
            raise ValueError(
                f"selected design changed for {key}: {selected.get(key)!r} != {expected!r}"
            )
    geometry = selected.get("geometry")
    if not isinstance(geometry, dict):
        raise ValueError("selected design has no geometry object")
    geometry_expected = {
        "column_length_m": 0.5,
        "entrance_velocity_m_per_s": 0.04,
        "column_diameter_m": 0.05,
        "bed_void_fraction": 0.4,
        "particle_density_kg_per_m3": 1347.3000000000002,
        "particle_diameter_m": 0.002,
        "pellet_crystal_fraction": 0.75,
    }
    for key, expected in geometry_expected.items():
        if geometry.get(key) != expected:
            raise ValueError(
                f"selected design changed for geometry.{key}: "
                f"{geometry.get(key)!r} != {expected!r}"
            )
    process_metrics = selected.get("process_metrics")
    if not isinstance(process_metrics, dict):
        process_metrics = (selected.get("breakthrough") or {}).get("process_metrics")
    if not isinstance(process_metrics, dict):
        raise ValueError("selected design has no process metrics")
    if process_metrics.get("methane_recovery") != 0.7760313190550654:
        raise ValueError("selected methane recovery is not the retained design value")
    if process_metrics.get("methane_raffinate_purity_CO2_CH4_basis") != 0.9998569876697068:
        raise ValueError("selected methane purity is not the retained design value")
    return selected


def _feed(selected: dict[str, Any]) -> dict[str, float]:
    feed = ((selected.get("breakthrough") or {}).get("feed") or {}).get(
        "requested_binary_fraction"
    )
    if feed != {"CO2": 0.15, "methane": 0.85}:
        raise ValueError(f"selected feed changed: {feed!r}")
    return {"CO2": float(feed["CO2"]), "methane": float(feed["methane"])}


def selected_design_bindings(selected: dict[str, Any]) -> dict[str, Any]:
    """Return the exact selected-design values used by every adapter."""
    geometry = selected["geometry"]
    feed = _feed(selected)
    metrics = selected["process_metrics"]
    return {
        "design_label": selected["label"],
        "material": selected["material"],
        "temperature_K": selected["temperature_K"],
        "adsorption_pressure_Pa": selected["adsorption_pressure_Pa"],
        "desorption_pressure_Pa": selected["desorption_pressure_Pa"],
        "feed_mole_fraction": feed,
        "column_geometry": {
            "column_length_m": geometry["column_length_m"],
            "column_diameter_m": geometry["column_diameter_m"],
            # `entrance_velocity_m_per_s` is the INTERSTITIAL velocity: run_pipeline.py
            # computes `superficial_velocity = void_fraction * velocity_m_s` from it. Calling
            # it superficial here and then dividing by the void fraction again replayed the
            # bed at 1/eps = 2.5x the selected velocity.
            "interstitial_velocity_m_per_s": geometry["entrance_velocity_m_per_s"],
            "superficial_velocity_m_per_s": (geometry["entrance_velocity_m_per_s"]
                                             * geometry["bed_void_fraction"]),
            "bed_void_fraction": geometry["bed_void_fraction"],
            "particle_density_kg_per_m3": geometry["particle_density_kg_per_m3"],
            "particle_diameter_m": geometry["particle_diameter_m"],
            "pellet_crystal_fraction": geometry["pellet_crystal_fraction"],
        },
        "retained_final_process_metrics": {
            "methane_recovery": metrics["methane_recovery"],
            "methane_raffinate_purity_CO2_CH4_basis": metrics[
                "methane_raffinate_purity_CO2_CH4_basis"
            ],
        },
    }


def _registry_identity(engine_id: str) -> tuple[dict[str, Any], list[dict[str, str]]]:
    spec = ENGINES[engine_id]
    worker = Path(spec["worker"])
    interpreter = Path(spec["interpreter"])
    registry_source = SRC / "engines.py"
    sources = [
        _source(registry_source, "registered_engine_registry_source"),
        _source(worker, "registered_worker_source"),
        _source(interpreter, "registered_interpreter"),
    ]
    native_binary = spec.get("native_binary")
    if native_binary:
        sources.append(_source(Path(native_binary), "registered_native_binary"))
    identity = {
        "registered_engine_id": engine_id,
        "registry_source_path": _lane_relative_or_absolute(registry_source),
        "registry_source_sha256": sha256_file(registry_source),
        "registry_entry_sha256": digest(spec),
        "worker_path": _lane_relative_or_absolute(worker),
        "worker_sha256": sha256_file(worker),
        "interpreter_path": str(interpreter.resolve()),
        "interpreter_sha256": sha256_file(interpreter),
        "native_binary_path": str(Path(native_binary).resolve()) if native_binary else None,
        "native_binary_sha256": sha256_file(Path(native_binary)) if native_binary else None,
        "library": spec["library"],
        "declared_observable": {
            "name": spec["observable"][0],
            "unit": spec["observable"][1],
        },
        "registered_scope": spec["scope"],
        "registered_exclusions": list(spec["exclusions"]),
        "execution_entrypoint": "src/lane.py:run_one -> call_worker",
    }
    return identity, sources


def _case_definitions(
    selected: dict[str, Any],
    selected_binding: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    model_path = HERE / "outputs" / "models" / "MFI_equilibrium.json"
    model = read_json(model_path)
    if model.get("material") != "MFI":
        raise ValueError("MFI equilibrium model is not the selected material")
    fits = model["pygaps"]["fits"]
    co2_fit = fits["CO2"]
    methane_fit = fits["methane"]
    feed = selected_binding["feed_mole_fraction"]
    pressure_pa = selected_binding["adsorption_pressure_Pa"]
    temperature = selected_binding["temperature_K"]
    geometry = selected_binding["column_geometry"]

    # The registered RASPA3 wrapper is intentionally single-component methane/MFI.
    # Its pressure is the methane partial pressure of the selected binary feed.
    raspa_pressure = pressure_pa * feed["methane"]
    raspa_params = {
        "temperature_K": temperature,
        "pressure_Pa": raspa_pressure,
        "production_cycles": 100,
        "initialisation_cycles": 50,
        "unit_cells_per_side": 2,
        "independent_seeds": 3,
    }

    # pyGAPS is generic A/B.  Map the retained MFI Langmuir fits to A=CO2 and
    # B=methane, converting the selected pressure to the registered bar input.
    pygaps_params = {
        "temperature_K": temperature,
        "saturation_A_mol_per_kg": co2_fit["q_sat_mol_per_kg"],
        "affinity_A_per_bar": co2_fit["affinity_per_bar"],
        "saturation_B_mol_per_kg": methane_fit["q_sat_mol_per_kg"],
        "affinity_B_per_bar": methane_fit["affinity_per_bar"],
        "total_pressure_bar": pressure_pa / 1.0e5,
        "bulk_fraction_A": feed["CO2"],
    }

    # RUPTURA's registered wrapper is single adsorbate + inert carrier with a
    # linear Henry isotherm.  Use the retained methane zero-pressure derivative as
    # the declared linear coefficient; do not substitute a finite-pressure secant.
    # The methane component is the stable reduced-order case for the wrapper's
    # refinement ladder, and it is the majority component of the selected feed.
    ruptura_params = {
        "henry_coefficient_mol_per_kg_Pa": methane_fit[
            "zero_pressure_henry_slope_mol_per_kg_Pa"
        ],
        "column_length_m": geometry["column_length_m"],
        # No division. The value above is already interstitial, which is the basis
        # `workers/ruptura_column.py` declares for its `interstitial_velocity_m_per_s`.
        "interstitial_velocity_m_per_s": geometry["interstitial_velocity_m_per_s"],
        "void_fraction": geometry["bed_void_fraction"],
        "particle_density_kg_per_m3": geometry["particle_density_kg_per_m3"],
        "temperature_K": temperature,
        "total_pressure_Pa": pressure_pa,
        "target_mole_fraction": feed["methane"],
        "mass_transfer_coefficient_per_s": 2.0,
        "axial_dispersion_m2_per_s": 1.0e-5,
        "grid_points": 20,
    }
    return {
        "raspa3_gcmc": {
            "params": raspa_params,
            "adapter": {
                "id": "selected_binary_feed_to_registered_methane_partial_pressure.v1",
                "classification": "reduced_order_independent_validation",
                "description": (
                    "The registered RASPA3 wrapper is hard-coded to pure methane in MFI. "
                    "The selected MFI temperature is retained and the wrapper pressure is "
                    "the selected binary-feed methane partial pressure, 0.85 * 500000 Pa."
                ),
                "mapping": {
                    "selected_design_material": "MFI -> registered MFI_SI fixture",
                    "selected_design_temperature_K": "temperature_K",
                    "selected_design_adsorption_pressure_Pa": (
                        "pressure_Pa = adsorption_pressure_Pa * methane mole fraction"
                    ),
                    "selected_design_methane_component": "registered pure methane component",
                },
                "limitations": [
                    "No CO2 component or competitive mixture is represented.",
                    "The result is not the selected binary GCMC selectivity, recovery, purity, or final design metric.",
                ],
            },
            "source_records": [
                (HERE / "outputs" / "designs" / f"{selected['label']}.json", "selected_design_source"),
                (HERE / "outputs" / "raspa_binary_validation.json", "custom_binary_application_context"),
                (HERE / "fixtures" / "MFI" / "MFI_SI.cif", "study_MFI_fixture_context"),
            ],
        },
        "pygaps_isotherm": {
            "params": pygaps_params,
            "adapter": {
                "id": "selected_mfi_langmuir_fits_to_registered_generic_AB.v1",
                "classification": "reduced_order_independent_validation",
                "description": (
                    "The registered pyGAPS wrapper accepts generic Langmuir A/B inputs. "
                    "Retained MFI CO2 and methane fit parameters are mapped to A and B, "
                    "with the selected 5 bar state converted to bar."
                ),
                "mapping": {
                    "MFI_CO2_fit": "saturation_A_mol_per_kg and affinity_A_per_bar",
                    "MFI_methane_fit": "saturation_B_mol_per_kg and affinity_B_per_bar",
                    "selected_design_adsorption_pressure_Pa": "total_pressure_bar = Pa / 100000",
                    "selected_design_CO2_fraction": "bulk_fraction_A",
                },
                "limitations": [
                    "The registered wrapper generates noiseless Langmuir points and refits them; it does not consume the raw RASPA point list.",
                    "The result validates registered IAST execution, not the full selected-bed breakthrough or final process metrics.",
                ],
            },
            "source_records": [
                (HERE / "outputs" / "designs" / f"{selected['label']}.json", "selected_design_source"),
                (model_path, "retained_MFI_fit_source"),
                (HERE / "outputs" / "raspa_pure_isotherms.json", "custom_pure_isotherm_context"),
            ],
        },
        "ruptura_column": {
            "params": ruptura_params,
            "adapter": {
                "id": "selected_mfi_methane_zero_pressure_henry_to_registered_single_adsorbate.v1",
                "classification": "reduced_order_independent_validation",
                "description": (
                    "The registered RUPTURA wrapper accepts one Henry adsorbate and an inert carrier. "
                    "The retained MFI methane zero-pressure derivative and selected bed geometry are "
                    "bound to that reduced model at the selected 5 bar adsorption state."
                ),
                "mapping": {
                    "MFI_methane_zero_pressure_henry_slope": "henry_coefficient_mol_per_kg_Pa",
                    "selected_design_column_length_m": "column_length_m",
                    "selected_design_velocity": "interstitial_velocity_m_per_s = entrance_velocity_m_per_s = 0.04 (the selected value is ALREADY interstitial; run_pipeline.py derives the superficial one from it as eps*u)",
                    "selected_design_void_fraction": "void_fraction",
                    "selected_design_particle_density": "particle_density_kg_per_m3",
                    "selected_design_methane_fraction": "target_mole_fraction",
                    "registered_model_form_numerics": "mass_transfer_coefficient_per_s=2.0 is an explicit reduced-order numerical assumption, not a measured pellet parameter",
                },
                "limitations": [
                    "CO2 competition, nonlinear Langmuir adsorption, and the trace-carrier binary process are not represented.",
                    "The registered methane half-breakthrough time is not the selected CO2 5% breakthrough, methane recovery, methane purity, or final design metric.",
                    "The selected study velocity is INTERSTITIAL and is passed through unchanged. An earlier version of this wrapper labelled it superficial and divided by the void fraction again, replaying the bed at 1/eps = 2.5x the selected velocity.",
                    "Desorption pressure is carried as selected-design context only; this engine has no regeneration-cycle input.",
                ],
            },
            "source_records": [
                (HERE / "outputs" / "designs" / f"{selected['label']}.json", "selected_design_source"),
                (model_path, "retained_MFI_fit_source"),
                (HERE / "outputs" / "equilibrium_models.json", "custom_equilibrium_context"),
            ],
        },
    }


def _custom_application_entries() -> list[dict[str, Any]]:
    """Annotate the existing direct-solver evidence without relabelling it."""
    source = read_json(HERE / "outputs" / "decision.json")
    entries = source.get("custom_application_evidence") or source.get("engine_evidence") or []
    annotated = []
    for item in entries:
        value = dict(item)
        engine = value.get("engine")
        value["evidence_kind"] = (
            "study_custom_independent_analytic"
            if engine == "independent_equal_spreading_pressure_iast"
            else "study_custom_direct_solver"
        )
        value["registered_engine_execution"] = False
        value["record_path"] = str(value["record_path"])
        path = (HERE / value["record_path"]).resolve()
        if not path.is_file():
            raise FileNotFoundError(f"custom evidence record is missing: {path}")
        value["file_hash"] = sha256_file(path)
        annotated.append(value)
    if len(annotated) != 4:
        raise ValueError(f"expected four retained custom evidence entries, got {len(annotated)}")
    return annotated


def _annotate_custom_record_files() -> None:
    for path in sorted((HERE / "outputs" / "application_evidence").glob("*.json")):
        record = read_json(path)
        if record.get("evidence_kind") == "study_custom_direct_solver":
            if record.get("schema") == "physroute.study_custom_application_evidence.v1":
                continue
            record["schema"] = "physroute.study_custom_application_evidence.v1"
            write_json(path, record)
            continue
        record["schema"] = "physroute.study_custom_application_evidence.v1"
        record["evidence_kind"] = "study_custom_direct_solver"
        record["registered_engine_execution"] = False
        record["claim_boundary"] = (
            "This is study-specific direct-solver evidence, not an execution record from the registered candidate-lane wrapper."
        )
        write_json(path, record)


def _stage_command() -> str:
    return shlex.join([sys.executable, str(Path(__file__).resolve()), *sys.argv[1:]])


def _api_command(engine_id: str, params: dict[str, Any]) -> str:
    params_json = json.dumps(params, sort_keys=True, separators=(",", ":"))
    return f"imported API: lane.run_one(engine_id={engine_id!r}, params={params_json}, timeout={WRAPPER_TIMEOUT_S!r})"


def _record_path(engine_id: str) -> Path:
    if engine_id == "ruptura_column":
        # The first CO2-Henry attempt is retained as an immutable inconclusive
        # diagnostic, and the first methane run used the study velocity without
        # converting its superficial basis. A corrected supported validation gets a
        # new path rather than silently replacing either execution record.
        return VALIDATION_DIR / (
            "ruptura_column__methane_henry_superficial_velocity_"
            "portfolio_compatible.json"
        )
    return VALIDATION_DIR / f"{engine_id}__portfolio_compatible.json"


def _legacy_record_path(engine_id: str) -> Path:
    """Return the immutable v1 envelope that first captured the execution."""
    if engine_id == "ruptura_column":
        return VALIDATION_DIR / (
            "ruptura_column__methane_henry_superficial_velocity_supported.json"
        )
    return VALIDATION_DIR / f"{engine_id}.json"


def _build_record(
    engine_id: str,
    selected_binding: dict[str, Any],
    case: dict[str, Any],
    result: dict[str, Any],
    registry_identity: dict[str, Any],
    registry_sources: list[dict[str, str]],
) -> dict[str, Any]:
    if result.get("contract") != "physroute.candidate_result.v2":
        raise ValueError(f"{engine_id} did not return the candidate-result contract")
    if result.get("engine", {}).get("id") != engine_id:
        raise ValueError(f"registered result was relabelled: {result.get('engine')}")
    if result.get("request", {}).get("engine") != engine_id:
        raise ValueError("registered result request engine does not match registry id")
    if not verify_candidate_result(result):
        raise ValueError(f"registered result for {engine_id} failed its own result hash")
    # `request.params` is the RESOLVED dict -- every declared parameter, defaults filled in.
    # `case["params"]` is what this adapter chose to supply. Comparing them for equality only
    # held while the adapter happened to supply every parameter the engine declares, and it
    # stopped holding the moment the framework library grew and raspa3_gcmc gained
    # `framework_code` and `adsorbate_code` defaults. What this check is for is "the engine
    # was asked what this adapter says it asked", and that is `supplied`.
    if result["request"].get("supplied") != case["params"]:
        raise ValueError(f"registered result parameters do not match adapter for {engine_id}")

    source_records = list(registry_sources)
    for path, role in case["source_records"]:
        source_records.append(_source(path, role))
    record: dict[str, Any] = {
        "schema": STAGE_SCHEMA,
        "study_id": STUDY_ID,
        "record_id": f"{STUDY_ID}.{engine_id}.registered_wrapper_validation",
        "evidence_kind": "registered_wrapper_execution",
        "role": "independent_validation",
        "status": {
            "execution": "executed_registered_wrapper",
            "lane_verdict": result["verdict"],
            "engine_ok": result["verdict"] not in ("out_of_scope", "inconclusive") or bool(
                result.get("observable", {}).get("value") is not None
            ),
            "observable_produced": result.get("observable", {}).get("value") is not None,
            "candidate_result_hash_verified": True,
        },
        "engine_identity": registry_identity,
        "application_relevance": {
            "classification": case["adapter"]["classification"],
            "description": case["adapter"]["description"],
            "direct_final_design_metric": False,
            "model_form_adapter": case["adapter"],
        },
        "selected_design_bindings": selected_binding,
        "wrapper_request": {
            "engine": engine_id,
            "params": case["params"],
            "artifacts": result["request"].get("artifacts", []),
        },
        "observable": result["observable"],
        "secondary_observables": result["secondary_observables"],
        "uncertainty": result["observable"]["uncertainty"],
        "limitations": case["adapter"]["limitations"],
        "source_hashes": source_records,
        "commands": [_stage_command(), _api_command(engine_id, case["params"])],
        # ``record`` is the portfolio-recognized candidate-result entrypoint.
        # Keep ``registered_result`` as an exact alias for study-local consumers.
        "record": result,
        "registered_result": result,
    }
    record["hash_excludes"] = list(RECORD_HASH_EXCLUDES)
    record["record_sha256"] = digest(
        {key: value for key, value in record.items() if key not in RECORD_HASH_EXCLUDES}
    )
    return record


def _write_immutable(path: Path, record: dict[str, Any]) -> dict[str, Any]:
    if path.exists():
        existing = read_json(path)
        if existing != record:
            raise RuntimeError(
                f"immutable validation record already exists with different content: {path}"
            )
        return existing
    write_json(path, record)
    return record


def _verify_record(
    record: dict[str, Any],
    engine_id: str,
    expected_binding: dict[str, Any],
    case: dict[str, Any],
    *,
    allow_legacy: bool = False,
) -> None:
    allowed_schemas = {STAGE_SCHEMA}
    if allow_legacy:
        allowed_schemas.add(LEGACY_STAGE_SCHEMA)
    if record.get("schema") not in allowed_schemas:
        raise ValueError(f"{engine_id} has unexpected validation schema")
    if record.get("evidence_kind") != "registered_wrapper_execution":
        raise ValueError(f"{engine_id} is not registered-wrapper evidence")
    if record.get("role") != "independent_validation":
        raise ValueError(f"{engine_id} has an invalid validation role")
    if record.get("selected_design_bindings") != expected_binding:
        raise ValueError(f"{engine_id} selected-design bindings disagree")
    current_identity, registry_sources = _registry_identity(engine_id)
    if record.get("engine_identity") != current_identity:
        raise ValueError(f"{engine_id} registry or wrapper identity changed")
    expected_sources = list(registry_sources)
    for path, role in case["source_records"]:
        expected_sources.append(_source(path, role))
    if record.get("source_hashes") != expected_sources:
        raise ValueError(f"{engine_id} source hashes no longer match the bound inputs")
    if record.get("wrapper_request", {}).get("params") != case["params"]:
        raise ValueError(f"{engine_id} wrapper parameters disagree with adapter")
    registered = record.get("registered_result")
    if not isinstance(registered, dict) or registered.get("engine", {}).get("id") != engine_id:
        raise ValueError(f"{engine_id} registered result is missing or relabelled")
    compatible = record.get("record")
    if record.get("schema") == STAGE_SCHEMA:
        if not isinstance(compatible, dict) or compatible != registered:
            raise ValueError(
                f"{engine_id} portfolio candidate alias is missing or disagrees"
            )
    if registered.get("request", {}).get("engine") != engine_id:
        raise ValueError(f"{engine_id} registered request is relabelled")
    # Only `supplied`. The line that used to sit above this one compared the RESOLVED
    # parameter dict against the same declared set, which held only while the adapter
    # supplied every parameter the engine declares -- it stopped holding when the framework
    # library grew and raspa3_gcmc gained `framework_code` and `adsorbate_code` defaults.
    if registered.get("request", {}).get("supplied") != case["params"]:
        raise ValueError(f"{engine_id} registered supplied parameters disagree")
    if not verify_candidate_result(registered):
        raise ValueError(f"{engine_id} embedded candidate result hash is invalid")
    expected_record_hash = digest(
        {key: value for key, value in record.items() if key not in RECORD_HASH_EXCLUDES}
    )
    if record.get("record_sha256") != expected_record_hash:
        raise ValueError(f"{engine_id} immutable record hash is invalid")


def _upgrade_legacy_record(
    legacy: dict[str, Any],
    engine_id: str,
    legacy_path: Path,
) -> dict[str, Any]:
    """Create a new immutable envelope without repeating the engine execution."""
    upgraded = json.loads(json.dumps(legacy))
    upgraded["schema"] = STAGE_SCHEMA
    upgraded["record_id"] = (
        f"{STUDY_ID}.{engine_id}.registered_wrapper_validation.portfolio_compatible"
    )
    upgraded["record"] = upgraded["registered_result"]
    upgraded["compatibility_migration"] = {
        "source_schema": LEGACY_STAGE_SCHEMA,
        "source_record_path": _study_relative(legacy_path),
        "source_record_file_sha256": sha256_file(legacy_path),
        "source_record_sha256": legacy["record_sha256"],
        "engine_execution_repeated": False,
        "transformation": (
            "Copied the exact hash-verified candidate result from registered_result "
            "to the portfolio-compatible record key; scientific inputs and results "
            "were not changed."
        ),
    }
    upgraded["hash_excludes"] = list(RECORD_HASH_EXCLUDES)
    upgraded["record_sha256"] = digest(
        {
            key: value
            for key, value in upgraded.items()
            if key not in RECORD_HASH_EXCLUDES
        }
    )
    return upgraded


def _registered_entries(records: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    descriptions = {
        "raspa3_gcmc": "Actual registered raspa3_gcmc wrapper execution on the selected MFI methane partial-pressure adapter.",
        "pygaps_isotherm": "Actual registered pygaps_isotherm wrapper execution on retained selected-MFI Langmuir fit inputs.",
        "ruptura_column": "Actual registered ruptura_column wrapper execution on the selected geometry and methane Henry reduced-order adapter.",
    }
    output = []
    for engine_id in REGISTERED_ENGINE_IDS:
        path = _record_path(engine_id)
        candidate = records[engine_id]["record"]
        output.append({
            "engine": engine_id,
            "role": "independent_validation",
            "evidence_kind": "registered_wrapper_execution",
            "registered_engine_execution": True,
            "description": descriptions[engine_id],
            "application_relevance": records[engine_id]["application_relevance"][
                "description"
            ],
            "application_input_bindings": candidate["request"]["supplied"],
            "record_path": _study_relative(path),
            "file_hash": sha256_file(path),
            "direct_final_design_metric": False,
        })
    return output


def _annotate_abstention() -> None:
    path = HERE / "outputs" / "abstention.json"
    abstention = read_json(path)
    abstention["registered_wrapper_validation"] = {
        "status": "independent_reduced_order_validation",
        "record_directory": "outputs/registered_wrapper_validation",
        "claim_boundary": (
            "The registered raspa3_gcmc, pygaps_isotherm, and ruptura_column wrappers "
            "are executed on explicit adapters, but none directly produces the final "
            "binary breakthrough, recovery, purity, or selection objective."
        ),
    }
    write_json(path, abstention)


def _attach_to_decision(records: dict[str, dict[str, Any]], index_hash: str) -> None:
    _annotate_custom_record_files()
    _annotate_abstention()
    registered = _registered_entries(records)
    decision_path = HERE / "outputs" / "decision.json"
    selected_path = HERE / "outputs" / "selected_design.json"
    decision = read_json(decision_path)
    selected = read_json(selected_path)

    custom = _custom_application_entries()
    selected["custom_application_evidence"] = custom
    selected["engine_evidence"] = custom + registered
    selected["registered_wrapper_validation"] = {
        "schema": INDEX_SCHEMA,
        "index_path": _study_relative(INDEX_PATH),
        "index_sha256": index_hash,
        "claim_boundary": (
            "These are actual registered candidate-lane wrapper executions used for independent validation. "
            "They do not produce the final binary breakthrough, methane recovery, methane purity, or selection objective."
        ),
    }
    write_json(selected_path, selected)

    decision["custom_application_evidence"] = custom
    decision["engine_evidence"] = custom + registered
    decision["registered_wrapper_validation"] = selected["registered_wrapper_validation"]
    decision["evidence_boundary"] = {
        "engine_evidence": {
            "decision_path": "study_custom_direct_solver_or_independent_analytic",
            "independent_validation": "registered_wrapper_execution",
        },
        "custom_application_evidence": (
            "duplicate inventory of the four non-registered decision-path records"
        ),
    }
    write_json(decision_path, decision)


def run_registered_validation(
    *, selected_document: dict[str, Any] | None = None, reuse: bool = True
) -> dict[str, Any]:
    """Run or strictly reuse all three registered wrapper validations."""
    selected_document = selected_document or read_json(HERE / "outputs" / "selected_design.json")
    selected = _selected_design(selected_document)
    binding = selected_design_bindings(selected)
    cases = _case_definitions(selected, binding)
    records: dict[str, dict[str, Any]] = {}

    for engine_id in REGISTERED_ENGINE_IDS:
        identity, registry_sources = _registry_identity(engine_id)
        case = cases[engine_id]
        path = _record_path(engine_id)
        if reuse and path.is_file():
            record = read_json(path)
            _verify_record(record, engine_id, binding, case)
        elif reuse and _legacy_record_path(engine_id).is_file():
            legacy_path = _legacy_record_path(engine_id)
            legacy = read_json(legacy_path)
            _verify_record(
                legacy,
                engine_id,
                binding,
                case,
                allow_legacy=True,
            )
            record = _upgrade_legacy_record(legacy, engine_id, legacy_path)
            _verify_record(record, engine_id, binding, case)
            record = _write_immutable(path, record)
        else:
            result = run_one(
                engine_id,
                case["params"],
                timeout=WRAPPER_TIMEOUT_S,
            )
            record = _build_record(
                engine_id,
                binding,
                case,
                result,
                identity,
                registry_sources,
            )
            _verify_record(record, engine_id, binding, case)
            record = _write_immutable(path, record)
        records[engine_id] = record

    index = {
        "schema": INDEX_SCHEMA,
        "study_id": STUDY_ID,
        "evidence_kind": "registered_wrapper_execution",
        "selected_design_label": binding["design_label"],
        "selected_design_bindings_sha256": digest(binding),
        "records": [
            {
                "engine": engine_id,
                "record_path": _study_relative(_record_path(engine_id)),
                "record_sha256": records[engine_id]["record_sha256"],
                "file_sha256": sha256_file(_record_path(engine_id)),
                "lane_verdict": records[engine_id]["status"]["lane_verdict"],
                "observable": records[engine_id]["observable"],
            }
            for engine_id in REGISTERED_ENGINE_IDS
        ],
        "claim_boundary": (
            "Registered wrappers were actually dispatched through src/lane.py:run_one. "
            "Each result is independent reduced-order validation and is not the final selected-design metric."
        ),
    }
    superseded = []
    superseded_attempts = [
        (
            VALIDATION_DIR / "ruptura_column.json",
            "The initial CO2-Henry adapter executed the registered wrapper but its "
            "refinement ladder had fewer than two finite levels; it remains retained "
            "as an inconclusive diagnostic and was not overwritten.",
        ),
        (
            VALIDATION_DIR / "ruptura_column__methane_henry_supported.json",
            "This one was RIGHT, and an earlier version of this file recorded it as the "
            "mistake. It passed the selected study velocity unchanged to the registered "
            "interstitial-velocity parameter, which is correct: `entrance_velocity_m_per_s` "
            "is already interstitial and run_pipeline derives the superficial one from it "
            "as eps*u. The record that superseded it applied a superficial-to-interstitial "
            "conversion that was not owed, replaying the bed at 1/eps = 2.5x the selected "
            "velocity and publishing a 154.46 s breakthrough where the design's own "
            "velocity gives 386.84 s. It is retained here as the attempt that was correct "
            "before it was 'fixed'.",
        ),
    ]
    for path, reason in superseded_attempts:
        if path.is_file():
            old_record = read_json(path)
            superseded.append({
                "engine": "ruptura_column",
                "record_path": _study_relative(path),
                "record_sha256": old_record.get("record_sha256"),
                "lane_verdict": old_record.get("status", {}).get("lane_verdict"),
                "reason": reason,
            })
    if superseded:
        index["superseded_attempts"] = superseded
    predecessors = []
    for engine_id in REGISTERED_ENGINE_IDS:
        path = _legacy_record_path(engine_id)
        # A v1 envelope on disk is only this record's predecessor if this record was in fact
        # migrated from it. Once the wrapper is dispatched again -- which is what a registry
        # edit forces, because copied provenance cannot honestly carry the new registry hash
        # -- the retained v1 file is history rather than a source, and claiming otherwise
        # would put a migration relationship in the index that the successor does not carry.
        migrated_from = records[engine_id].get("compatibility_migration", {})
        if path.is_file() and migrated_from.get("source_record_path") == _study_relative(path):
            predecessor = read_json(path)
            predecessors.append({
                "engine": engine_id,
                "record_path": _study_relative(path),
                "record_sha256": predecessor["record_sha256"],
                "file_sha256": sha256_file(path),
                "successor_record_path": _study_relative(_record_path(engine_id)),
                "reason": (
                    "Retained immutable v1 execution envelope; the v2 successor adds "
                    "only the portfolio-compatible record alias."
                ),
            })
    retained = [
        _study_relative(_legacy_record_path(engine_id))
        for engine_id in REGISTERED_ENGINE_IDS
        if _legacy_record_path(engine_id).is_file()
        and _study_relative(_legacy_record_path(engine_id))
        not in {item["record_path"] for item in predecessors}
    ]
    if retained:
        index["retained_earlier_envelopes"] = {
            "record_paths": sorted(retained),
            "reason": (
                "Earlier immutable execution envelopes, kept as history. The records above "
                "were produced by dispatching the registered wrappers again against the "
                "current registry, so these files are not their provenance source."
            ),
        }
    if predecessors:
        index["compatibility_predecessors"] = predecessors
    write_json(INDEX_PATH, index)
    _attach_to_decision(records, sha256_file(INDEX_PATH))
    return index


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reuse",
        action="store_true",
        help="reuse existing immutable registered-wrapper records after strict verification",
    )
    args = parser.parse_args()
    result = run_registered_validation(reuse=args.reuse)
    print(dump_json(result), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
