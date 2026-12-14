#!/usr/bin/env python3
"""Freeze the xTB screen summary and extract three local DFT calibration motifs."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path
from typing import Any

import numpy as np
from rdkit import Chem


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from io_utils import content_hash, envelope, sha256_file, verify_envelope, write_json  # noqa: E402
from pfas_model import ANALYTES, POSES, build_gc5a_graph  # noqa: E402


# --- local-motif capping, lifted 2026-08-18 for config.json ----------------------------
# The severed upper-rim aryl-N bond is replaced by an N-H cap of this length, along the
# original bond direction.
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


CAP_N_H_BOND_A = _cfg("CAP_N_H_BOND_A", 1.02)
# A substituted guanidinium motif must come out as C1N3H5.
EXPECTED_GUANIDINIUM_NITROGENS = _cfg("EXPECTED_GUANIDINIUM_NITROGENS", 3)
EXPECTED_GUANIDINIUM_HYDROGENS = _cfg("EXPECTED_GUANIDINIUM_HYDROGENS", 5)  # hydrogens a substituted guanidinium motif must have


def summarize_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize a complete 3-pose/analyte xTB matrix without statistical claims."""
    expected = {
        f"gc5a6c__{analyte}__{pose}"
        for analyte in ANALYTES
        for pose in POSES
    }
    by_id = {row["case_id"]: row for row in rows}
    missing = sorted(expected - set(by_id))
    unexpected = sorted(set(by_id) - expected)
    unsupported = sorted(
        case_id
        for case_id in expected & set(by_id)
        if by_id[case_id]["status"] != "supported"
    )
    complete = not missing and not unexpected and not unsupported

    analyte_rows: dict[str, list[dict[str, Any]]] = {key: [] for key in ANALYTES}
    for row in rows:
        if row.get("analyte_key") in analyte_rows and row.get("energy_eV") is not None:
            analyte_rows[row["analyte_key"]].append(row)

    summaries = {}
    for analyte, members in analyte_rows.items():
        members = sorted(members, key=lambda item: item["case_id"])
        values = [float(member["energy_eV"]) for member in members]
        if not values:
            summaries[analyte] = {"pose_count": 0, "values_eV": []}
            continue
        median = float(statistics.median(values))
        representative = min(
            members, key=lambda item: (abs(float(item["energy_eV"]) - median), item["case_id"])
        )
        summaries[analyte] = {
            "pose_count": len(values),
            "values_eV": values,
            "median_eV": median,
            "minimum_eV": min(values),
            "maximum_eV": max(values),
            "span_eV": max(values) - min(values),
            "representative_case_id": representative["case_id"],
            "representative_energy_eV": float(representative["energy_eV"]),
        }

    decision = {
        "status": "abstain",
        "reason": "incomplete or unsupported xTB pose matrix",
        "strongest_interferent": None,
        "nominal_margin_eV": None,
        "conservative_margin_eV": None,
        "optimistic_margin_eV": None,
    }
    if complete and all(summaries[key].get("pose_count") == 3 for key in ANALYTES):
        pfoa = summaries["pfoa"]
        competitors = ["pfba", "acetate"]
        margins = {
            competitor: summaries[competitor]["median_eV"] - pfoa["median_eV"]
            for competitor in competitors
        }
        strongest = min(competitors, key=lambda key: (margins[key], key))
        nominal = margins[strongest]
        conservative = min(
            summaries[key]["minimum_eV"] for key in competitors
        ) - pfoa["maximum_eV"]
        optimistic = min(
            summaries[key]["maximum_eV"] for key in competitors
        ) - pfoa["minimum_eV"]
        if optimistic <= 0.0:
            status = "failed"
            reason = "an interferent is favored through the full deterministic pose envelope"
        elif conservative > 0.0:
            status = "screening_supported"
            reason = "PFOA is favored at both median and all-pose conservative bounds"
        else:
            status = "abstain"
            reason = "the deterministic strongest-interferent pose envelope crosses zero"
        decision = {
            "status": status,
            "reason": reason,
            "strongest_interferent": strongest,
            "margins_by_interferent_eV": margins,
            "nominal_margin_eV": nominal,
            "conservative_margin_eV": conservative,
            "optimistic_margin_eV": optimistic,
            "sign_convention": (
                "competitor interaction minus PFOA interaction; positive favors PFOA"
            ),
        }

    return {
        "complete": complete,
        "missing_case_ids": missing,
        "unexpected_case_ids": unexpected,
        "unsupported_case_ids": unsupported,
        "analytes": summaries,
        "raw_xtb_decision": decision,
        "quantity": "GFN2-xTB ALPB-water frozen-fragment electronic interaction energy",
        "not_a_free_energy": True,
    }


def _extract_local_motif(full_geometry: dict[str, Any], analyte_key: str) -> dict[str, Any]:
    """Extract guanidinium plus analyte and cap the severed aryl-N bond with H."""
    graph, receptor_indices = build_gc5a_graph()
    hydrogenated = Chem.AddHs(graph)
    receptor_atom_count = len(full_geometry["fragments"][0]["atom_indices"])
    if hydrogenated.GetNumAtoms() != receptor_atom_count:
        raise ValueError("receptor atom ordering/count differs from the declared GC5A graph")
    expected_symbols = [atom.GetSymbol() for atom in hydrogenated.GetAtoms()]
    if expected_symbols != full_geometry["symbols"][:receptor_atom_count]:
        raise ValueError("receptor symbols differ from the declared GC5A graph")

    pose_key = full_geometry["construction"]["pose_key"]
    if full_geometry["construction"]["analyte_key"] != analyte_key:
        raise ValueError("requested analyte differs from full-geometry construction")
    site = int(POSES[pose_key]["guanidinium_site"])
    guan_c = receptor_indices.guanidinium_carbons[site]
    anchor_n = receptor_indices.upper_anchor_nitrogens[site]
    aryl_c = receptor_indices.upper_aromatic_carbons[site]
    nitrogens = sorted(
        neighbor.GetIdx()
        for neighbor in hydrogenated.GetAtomWithIdx(guan_c).GetNeighbors()
        if neighbor.GetAtomicNum() == 7
    )
    existing_hydrogens = sorted(
        neighbor.GetIdx()
        for nitrogen in nitrogens
        for neighbor in hydrogenated.GetAtomWithIdx(nitrogen).GetNeighbors()
        if neighbor.GetAtomicNum() == 1
    )
    local_receptor_indices = [guan_c] + nitrogens + existing_hydrogens
    if (len(nitrogens) != EXPECTED_GUANIDINIUM_NITROGENS
            or len(existing_hydrogens) != EXPECTED_GUANIDINIUM_HYDROGENS):
        raise ValueError(
            f"expected substituted guanidinium C1N3H5, got N={len(nitrogens)}, "
            f"H={len(existing_hydrogens)}"
        )

    positions = np.asarray(full_geometry["positions_A"], dtype=float)
    symbols = full_geometry["symbols"]
    local_symbols = [symbols[index] for index in local_receptor_indices]
    local_positions = [positions[index].tolist() for index in local_receptor_indices]
    cap_direction = positions[anchor_n] - positions[aryl_c]
    cap_direction /= np.linalg.norm(cap_direction)
    cap_position = positions[anchor_n] + CAP_N_H_BOND_A * cap_direction
    local_symbols.append("H")
    local_positions.append(cap_position.tolist())

    analyte_global = full_geometry["fragments"][1]["atom_indices"]
    analyte_start = len(local_symbols)
    local_symbols.extend(symbols[index] for index in analyte_global)
    local_positions.extend(positions[index].tolist() for index in analyte_global)
    receptor_local = list(range(analyte_start))
    analyte_local = list(range(analyte_start, len(local_symbols)))
    geometry = {
        "schema": "pfas_realistic.local_motif_geometry.v1",
        "symbols": local_symbols,
        "positions_A": local_positions,
        "total_charge": 0,
        "spin_multiplicity": 1,
        "fragments": [
            {
                "name": "guanidinium (capped local GC5A upper-rim motif)",
                "role": "local_receptor_motif",
                "atom_indices": receptor_local,
                "charge": 1,
                "spin_multiplicity": 1,
            },
            {
                "name": ANALYTES[analyte_key]["name"],
                "role": "analyte",
                "atom_indices": analyte_local,
                "charge": -1,
                "spin_multiplicity": 1,
            },
        ],
        "construction": {
            "source_full_case_id": f"gc5a6c__{analyte_key}__{pose_key}",
            "analyte_key": analyte_key,
            "pose_key": pose_key,
            "gc5a_site": site,
            "source_gc5a_atom_indices": local_receptor_indices,
            "cap_policy": (
                "replace the severed upper-rim aryl-N bond by a 1.02 A N-H bond "
                "along the N-minus-aryl-C direction; no local optimization"
            ),
            "scope": (
                "electronic-method delta for one guanidinium-carboxylate contact only; "
                "does not represent the GC5A aromatic cavity or lower alkyl chains"
            ),
        },
    }
    geometry["geometry_sha256"] = content_hash(
        {key: value for key, value in geometry.items() if key != "geometry_sha256"}
    )
    return geometry


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xtb-dir", type=Path, default=ROOT / "outputs" / "xtb")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs" / "dft_inputs")
    args = parser.parse_args(argv)

    records = []
    records_by_id = {}
    for path in sorted(args.xtb_dir.glob("gc5a6c__*.json")):
        record = json.loads(path.read_text())
        if not verify_envelope(record):
            raise ValueError(f"xTB envelope hash mismatch: {path}")
        payload = record["payload"]
        case_id = payload["case_id"]
        construction = payload.get("reviewed_geometry", {}).get("construction", {})
        energy = payload.get("result", {}).get(
            "aqueous_frozen_fragment_interaction_eV"
        )
        row = {
            "case_id": case_id,
            "status": payload["status"],
            "analyte_key": construction.get("analyte_key"),
            "pose_key": construction.get("pose_key"),
            "energy_eV": energy,
            "record_sha256": record["payload_sha256"],
        }
        records.append(row)
        records_by_id[case_id] = record

    screen = summarize_rows(records)
    motif_rows = []
    if screen["complete"]:
        for analyte_key in ANALYTES:
            case_id = screen["analytes"][analyte_key]["representative_case_id"]
            source_record = records_by_id[case_id]
            geometry = _extract_local_motif(
                source_record["payload"]["reviewed_geometry"], analyte_key
            )
            payload = {
                "motif_id": f"local_guanidinium__{analyte_key}",
                "analyte_key": analyte_key,
                "selection_rule": "pose nearest the analyte's three-pose xTB median",
                "source_case_id": case_id,
                "source_xtb_record_sha256": source_record["payload_sha256"],
                "geometry": geometry,
                "claim_boundary": (
                    "This capped local motif calibrates a gas-phase electronic-method "
                    "difference only; it is not a GC5A binding model."
                ),
            }
            motif_record = envelope("pfas_realistic.dft_input.v1", payload)
            output_path = args.output_dir / f"local_guanidinium__{analyte_key}.json"
            write_json(output_path, motif_record)
            motif_rows.append(
                {
                    "analyte_key": analyte_key,
                    "source_case_id": case_id,
                    "record": str(output_path.relative_to(ROOT)),
                    "record_sha256": motif_record["payload_sha256"],
                }
            )

    selection = envelope(
        "pfas_realistic.dft_selection.v1",
        {
            "screen": screen,
            "motifs": motif_rows,
            "selection_policy": (
                "one local motif per analyte, using the pose nearest its xTB median; "
                "three local motifs maximum and no full-host DFT"
            ),
            "code_sha256": {
                "prepare_dft.py": sha256_file(Path(__file__)),
                "pfas_model.py": sha256_file(ROOT / "pfas_model.py"),
                "io_utils.py": sha256_file(ROOT / "io_utils.py"),
            },
        },
    )
    write_json(ROOT / "outputs" / "DFT_SELECTION.json", selection)
    print(json.dumps(selection["payload"], indent=2, sort_keys=True))
    return 0 if screen["complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
