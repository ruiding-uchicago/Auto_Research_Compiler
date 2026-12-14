"""Author-structure parsing and deterministic beta-CD host-guest pose construction."""

from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np

from io_utils import ROOT, content_hash, sha256_file


RAW_GITHUB = ROOT / "sources" / "raw" / "github"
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


COVALENT_RADII_A = _cfg("COVALENT_RADII_A", {"H": 0.31, "C": 0.76, "O": 0.66, "F": 0.57, "S": 1.05, "Cl": 1.02})  # covalent radii used for bond inference, angstrom
# The formula every parsed fragment must come out as, or the parse is rejected.
EXPECTED_FORMULAS = _cfg("EXPECTED_FORMULAS", {
    "beta-CD": {"C": 42, "H": 70, "O": 35},
    "PFOS": {"C": 8, "F": 17, "O": 3, "S": 1},
    "SDS": {"C": 12, "H": 25, "O": 4, "S": 1},
    "TCAA_source_neutral": {"C": 2, "Cl": 3, "H": 1, "O": 2},
    "TCAA_aqueous_anion": {"C": 2, "Cl": 3, "O": 2},
})

# --- geometry construction and gate limits, lifted 2026-08-18 for config.json ----------
# Two heavy atoms are bonded when their separation is under this multiple of the sum of
# their covalent radii.
BOND_CUTOFF_FACTOR = _cfg("BOND_CUTOFF_FACTOR", 1.25)
# Topology charge tolerance: beta-CD must come out neutral to this.
CHARGE_TOLERANCE_E = _cfg("CHARGE_TOLERANCE_E", 1.0e-5)
# Physical gates on a constructed pose.
MIN_INTERFRAGMENT_HEAVY_DISTANCE_A = _cfg("MIN_INTERFRAGMENT_HEAVY_DISTANCE_A", 0.75)   # no heavy-atom collapse
HOST_OH_MIN_A = _cfg("HOST_OH_MIN_A", 0.75)                        # host hydroxyl protons stay covalent
HOST_OH_MAX_A = _cfg("HOST_OH_MAX_A", 1.25)  # upper end of the host O-H range
COVALENT_BOND_RATIO_MIN = _cfg("COVALENT_BOND_RATIO_MIN", 0.70)              # the fragment covalent graph stays intact
COVALENT_BOND_RATIO_MAX = _cfg("COVALENT_BOND_RATIO_MAX", 1.35)  # upper end of the bond-length ratio gate
INCLUSION_HYDROPHOBIC_CENTER_MAX_A = _cfg("INCLUSION_HYDROPHOBIC_CENTER_MAX_A", 3.5)    # a declared inclusion pose keeps the cavity



def symbol_from_atom_name(name: str) -> str:
    normalized = re.sub(r"[^A-Za-z]", "", name)
    if normalized.upper().startswith("CL"):
        return "Cl"
    if not normalized:
        raise ValueError(f"cannot infer element from atom name {name!r}")
    symbol = normalized[0].upper()
    if symbol not in {"H", "C", "O", "F", "S"}:
        raise ValueError(f"unsupported atom-name element in {name!r}")
    return symbol


def parse_gro(path: Path) -> dict[str, Any]:
    lines = path.read_text(encoding="utf-8").splitlines()
    count = int(lines[1].strip())
    if len(lines) < count + 3:
        raise ValueError(f"truncated GRO file: {path}")
    atoms = []
    for line in lines[2 : 2 + count]:
        residue_number = int(line[:5])
        residue_name = line[5:10].strip()
        atom_name = line[10:15].strip()
        atom_number = int(line[15:20])
        coordinates_A = [10.0 * float(line[start : start + 8]) for start in (20, 28, 36)]
        atoms.append(
            {
                "residue_number": residue_number,
                "residue_name": residue_name,
                "atom_name": atom_name,
                "atom_number": atom_number,
                "symbol": symbol_from_atom_name(atom_name),
                "position_A": coordinates_A,
            }
        )
    return {"title": lines[0], "atoms": atoms, "source_sha256": sha256_file(path)}


def parse_itp_total_charge(path: Path) -> float:
    section = None
    charge = 0.0
    count = 0
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split(";", 1)[0].strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line.strip("[] ").lower()
            continue
        if section == "atoms":
            fields = line.split()
            if fields and fields[0].isdigit() and len(fields) >= 7:
                charge += float(fields[6])
                count += 1
    if count == 0:
        raise ValueError(f"no [ atoms ] charges found in {path}")
    return charge


def formula(symbols: list[str]) -> dict[str, int]:
    return dict(sorted(Counter(symbols).items()))


def _rotation_from_to(source: np.ndarray, target: np.ndarray) -> np.ndarray:
    source = np.asarray(source, dtype=float) / np.linalg.norm(source)
    target = np.asarray(target, dtype=float) / np.linalg.norm(target)
    cross = np.cross(source, target)
    dot = float(np.clip(np.dot(source, target), -1.0, 1.0))
    if np.linalg.norm(cross) < 1.0e-12:
        if dot > 0.0:
            return np.eye(3)
        axis = np.cross(source, np.array([1.0, 0.0, 0.0]))
        if np.linalg.norm(axis) < 1.0e-12:
            axis = np.cross(source, np.array([0.0, 1.0, 0.0]))
    else:
        axis = cross
    axis /= np.linalg.norm(axis)
    angle = math.acos(dot)
    skew = np.array(
        [[0.0, -axis[2], axis[1]], [axis[2], 0.0, -axis[0]], [-axis[1], axis[0], 0.0]]
    )
    return np.eye(3) + math.sin(angle) * skew + (1.0 - math.cos(angle)) * (skew @ skew)


def _axis_rotation(angle: float) -> np.ndarray:
    return np.array(
        [
            [math.cos(angle), -math.sin(angle), 0.0],
            [math.sin(angle), math.cos(angle), 0.0],
            [0.0, 0.0, 1.0],
        ]
    )


def _heavy_minimum(
    host_symbols: list[str], host_positions: np.ndarray, guest_symbols: list[str], guest_positions: np.ndarray
) -> float:
    host = np.array([index for index, symbol in enumerate(host_symbols) if symbol != "H"])
    guest = np.array([index for index, symbol in enumerate(guest_symbols) if symbol != "H"])
    distances = np.linalg.norm(
        host_positions[host, None, :] - guest_positions[None, guest, :], axis=2
    )
    return float(distances.min())


def _infer_bonds(symbols: list[str], positions: np.ndarray, indices: list[int]) -> list[list[int]]:
    bonds = []
    for offset, left in enumerate(indices):
        for right in indices[offset + 1 :]:
            if symbols[left] == symbols[right] == "H":
                continue
            cutoff = BOND_CUTOFF_FACTOR * (COVALENT_RADII_A[symbols[left]] + COVALENT_RADII_A[symbols[right]])
            distance = float(np.linalg.norm(positions[left] - positions[right]))
            if distance <= cutoff:
                bonds.append([left, right])
    return bonds


def _host() -> dict[str, Any]:
    source = parse_gro(RAW_GITHUB / "qMD4" / "bcd.gro")
    atoms = source["atoms"]
    symbols = [atom["symbol"] for atom in atoms]
    if formula(symbols) != EXPECTED_FORMULAS["beta-CD"]:
        raise ValueError(f"unexpected beta-CD formula: {formula(symbols)}")
    positions = np.asarray([atom["position_A"] for atom in atoms], dtype=float)
    narrow = np.mean(
        [atom["position_A"] for atom in atoms if atom["atom_name"] == "O6"], axis=0
    )
    wide = np.mean(
        [atom["position_A"] for atom in atoms if atom["atom_name"] in {"O2", "O3"}], axis=0
    )
    center = 0.5 * (narrow + wide)
    rotation = _rotation_from_to(narrow - wide, np.array([0.0, 0.0, 1.0]))
    positions = (positions - center) @ rotation.T
    narrow = (narrow - center) @ rotation.T
    wide = (wide - center) @ rotation.T
    fixed_names = {"C1", "C2", "C3", "C4", "C5", "O4", "O5"}
    fixed = [index for index, atom in enumerate(atoms) if atom["atom_name"] in fixed_names]
    oh_pairs = []
    for residue in sorted({atom["residue_number"] for atom in atoms}):
        by_name = {
            atom["atom_name"]: index
            for index, atom in enumerate(atoms)
            if atom["residue_number"] == residue
        }
        for oxygen, hydrogen in (("O2", "H2O"), ("O3", "H3O"), ("O6", "H6O")):
            oh_pairs.append([by_name[oxygen], by_name[hydrogen]])
    charge = parse_itp_total_charge(RAW_GITHUB / "qMD4" / "bcd.top")
    if abs(charge) > CHARGE_TOLERANCE_E:
        raise ValueError(f"beta-CD topology is not neutral: {charge}")
    return {
        "atoms": atoms,
        "symbols": symbols,
        "positions": positions,
        "fixed_indices": fixed,
        "oh_pairs": oh_pairs,
        "narrow_center": narrow.tolist(),
        "wide_center": wide.tolist(),
        "source_sha256": source["source_sha256"],
        "topology_charge": charge,
    }


def _guest(analyte: str) -> dict[str, Any]:
    specs = {
        "PFOS": {
            "path": RAW_GITHUB / "system_cd" / "pfos-f-acd" / "pfos-anion.gro",
            "charge": -1,
            "head": {"S1", "O1", "O2", "O3"},
            "hydrophobic": {f"C{i}" for i in range(2, 9)} | {f"F{i}" for i in range(1, 18)},
            "axis": ("S1", "C8"),
        },
        "SDS": {
            "path": RAW_GITHUB / "interferents_gaff" / "sds.gro",
            "topology": RAW_GITHUB / "interferents_gaff" / "sds-ff.itp",
            "charge": -1,
            "head": {"S1", "O1", "O2", "O3", "O4"},
            "hydrophobic": {f"C{i}" for i in range(2, 13)} | {f"H{i}" for i in range(1, 26)},
            "axis": ("S1", "C12"),
        },
        "TCAA": {
            "path": RAW_GITHUB / "interferents_gaff" / "TCAA.gro",
            "topology": RAW_GITHUB / "interferents_gaff" / "TCAA-ff.itp",
            "charge": -1,
            "head": {"C2", "O1", "O2"},
            "hydrophobic": {"C1", "CL1", "CL2", "CL3"},
            "axis": ("C2", "C1"),
            "remove": {"H1"},
        },
    }
    if analyte not in specs:
        raise ValueError(f"unknown analyte {analyte!r}")
    spec = specs[analyte]
    source = parse_gro(spec["path"])
    source_formula = formula([atom["symbol"] for atom in source["atoms"]])
    expected_source = EXPECTED_FORMULAS[
        "TCAA_source_neutral" if analyte == "TCAA" else analyte
    ]
    if source_formula != expected_source:
        raise ValueError(f"unexpected {analyte} source formula: {source_formula}")
    if "topology" in spec:
        source_charge = parse_itp_total_charge(spec["topology"])
        expected_charge = 0 if analyte == "TCAA" else -1
        if abs(source_charge - expected_charge) > 1.0e-5:
            raise ValueError(f"unexpected {analyte} topology charge: {source_charge}")
    else:
        source_charge = -1.0
    retained = [atom for atom in source["atoms"] if atom["atom_name"] not in spec.get("remove", set())]
    symbols = [atom["symbol"] for atom in retained]
    positions = np.asarray([atom["position_A"] for atom in retained], dtype=float)
    if formula(symbols) != EXPECTED_FORMULAS[
        "TCAA_aqueous_anion" if analyte == "TCAA" else analyte
    ]:
        raise ValueError(f"unexpected retained {analyte} formula: {formula(symbols)}")
    by_name = {atom["atom_name"]: index for index, atom in enumerate(retained)}
    return {
        "atoms": retained,
        "symbols": symbols,
        "positions": positions,
        "charge": int(spec["charge"]),
        "head_indices": [by_name[name] for name in sorted(spec["head"])],
        "hydrophobic_indices": [by_name[name] for name in sorted(spec["hydrophobic"])],
        "axis_indices": [by_name[name] for name in spec["axis"]],
        "source_formula": source_formula,
        "source_topology_charge": source_charge,
        "source_sha256": source["source_sha256"],
        "protonation_correction": (
            "Removed the authors' neutral TCAA hydroxyl H and declared trichloroacetate -1 for near-neutral tap water. The source-neutral graph is retained as a fail-closed negative control."
            if analyte == "TCAA"
            else "none"
        ),
    }


def _oriented_guest(host: dict[str, Any], guest: dict[str, Any], pose: str) -> tuple[np.ndarray, dict[str, Any]]:
    positions = guest["positions"].copy()
    head = np.mean(positions[guest["head_indices"]], axis=0)
    source_axis = positions[guest["axis_indices"][1]] - positions[guest["axis_indices"][0]]
    if pose == "wide_thread_head_out":
        target_axis = np.array([0.0, 0.0, 1.0])
        base_angle = 0.0
    elif pose == "narrow_thread_head_out":
        target_axis = np.array([0.0, 0.0, -1.0])
        base_angle = math.pi / 3.0
    elif pose == "external_wide_rim":
        target_axis = np.array([1.0, 0.0, 0.0])
        base_angle = 0.0
    else:
        raise ValueError(f"unknown pose {pose!r}")
    positions = (positions - head) @ _rotation_from_to(source_axis, target_axis).T

    host_positions = host["positions"]
    host_symbols = host["symbols"]
    if pose != "external_wide_rim":
        hydrophobic_center = np.mean(positions[guest["hydrophobic_indices"]], axis=0)
        positions -= hydrophobic_center
        best = None
        for step in range(12):
            angle = base_angle + step * math.pi / 6.0
            candidate = positions @ _axis_rotation(angle).T
            minimum = _heavy_minimum(host_symbols, host_positions, guest["symbols"], candidate)
            score = (minimum, -step)
            if best is None or score > best[0]:
                best = (score, candidate, angle)
        assert best is not None
        positions = best[1]
        selected_angle = float(best[2])
    else:
        wide = np.asarray(host["wide_center"], dtype=float)
        rim_candidates = [
            index
            for index, atom in enumerate(host["atoms"])
            if atom["atom_name"] in {"O2", "O3"}
        ]
        anchor_index = max(rim_candidates, key=lambda index: host_positions[index, 0])
        anchor = host_positions[anchor_index]
        radial = anchor.copy()
        radial[2] = 0.0
        radial /= np.linalg.norm(radial)
        target = anchor + 2.4 * radial
        positions += target - np.mean(positions[guest["head_indices"]], axis=0)
        steps = 0
        while _heavy_minimum(host_symbols, host_positions, guest["symbols"], positions) < 1.1:
            positions += 0.1 * radial
            steps += 1
            if steps > 30:
                raise RuntimeError("external pose clash resolution exceeded 3 A")
        selected_angle = None

    minimum = _heavy_minimum(host_symbols, host_positions, guest["symbols"], positions)
    if minimum < 0.75 or minimum > 5.0:
        raise RuntimeError(f"constructed {pose} heavy-atom contact {minimum:.3f} A is invalid")
    return positions, {
        "minimum_interfragment_heavy_distance_A": minimum,
        "selected_clash_only_axial_rotation_rad": selected_angle,
        "clash_rotation_grid_count": 12 if pose != "external_wide_rim" else 0,
    }


def build_complex(analyte: str, pose: str) -> dict[str, Any]:
    host = _host()
    guest = _guest(analyte)
    guest_positions, construction = _oriented_guest(host, guest, pose)
    split = len(host["symbols"])
    symbols = host["symbols"] + guest["symbols"]
    positions = np.vstack((host["positions"], guest_positions))
    host_indices = list(range(split))
    guest_indices = list(range(split, len(symbols)))
    content = {
        "schema": "pfos_bcd.molecular_geometry.v1",
        "candidate_id": f"{analyte.lower()}__{pose}",
        "analyte": analyte,
        "pose": pose,
        "symbols": symbols,
        "positions_A": positions.tolist(),
        "fragments": [
            {
                "name": "beta-cyclodextrin",
                "role": "host",
                "atom_indices": host_indices,
                "charge": 0,
                "spin_multiplicity": 1,
            },
            {
                "name": analyte,
                "role": "guest",
                "atom_indices": guest_indices,
                "charge": guest["charge"],
                "spin_multiplicity": 1,
            },
        ],
        "total_charge": guest["charge"],
        "spin_multiplicity": 1,
        "fixed_atom_indices": host["fixed_indices"],
        "host_oh_pairs": host["oh_pairs"],
        "covalent_bonds": _infer_bonds(symbols, positions, host_indices)
        + _infer_bonds(symbols, positions, guest_indices),
        "host_axis": {
            "wide_center_A": host["wide_center"],
            "narrow_center_A": host["narrow_center"],
            "unit_vector_wide_to_narrow": [0.0, 0.0, 1.0],
        },
        "construction": {
            **construction,
            "host_source": "authors' qMD4/bcd.gro",
            "guest_source_sha256": guest["source_sha256"],
            "host_source_sha256": host["source_sha256"],
            "host_formula": formula(host["symbols"]),
            "guest_formula": formula(guest["symbols"]),
            "guest_source_formula": guest["source_formula"],
            "guest_source_topology_charge": guest["source_topology_charge"],
            "protonation_correction": guest["protonation_correction"],
            "pose_rule": {
                "wide_thread_head_out": "hydrophobic group centered in cavity, charged head toward/outside broad secondary rim",
                "narrow_thread_head_out": "hydrophobic group centered in cavity, charged head toward/outside narrow primary rim",
                "external_wide_rim": "headgroup contacts exterior broad rim and hydrophobic group points radially away",
            }[pose],
        },
    }
    content["geometry_sha256"] = content_hash(
        {key: value for key, value in content.items() if key != "geometry_sha256"}
    )
    return content


def atoms_from_content(content: dict[str, Any]):
    from ase import Atoms

    atoms = Atoms(symbols=content["symbols"], positions=content["positions_A"])
    charges = [0.0] * len(atoms)
    charges[0] = float(content["total_charge"])
    atoms.set_initial_charges(charges)
    atoms.set_initial_magnetic_moments([0.0] * len(atoms))
    atoms.info.update({"charge": content["total_charge"], "spin": 1})
    return atoms


def fragment_atoms(content: dict[str, Any], full_atoms, fragment_index: int):
    fragment = content["fragments"][fragment_index]
    atoms = full_atoms[fragment["atom_indices"]]
    charges = [0.0] * len(atoms)
    charges[0] = float(fragment["charge"])
    atoms.set_initial_charges(charges)
    atoms.set_initial_magnetic_moments([0.0] * len(atoms))
    atoms.info.update({"charge": fragment["charge"], "spin": 1})
    return atoms


def geometry_diagnostics(content: dict[str, Any], positions: np.ndarray) -> dict[str, Any]:
    symbols = content["symbols"]
    first = content["fragments"][0]["atom_indices"]
    second = content["fragments"][1]["atom_indices"]
    first_heavy = [index for index in first if symbols[index] != "H"]
    second_heavy = [index for index in second if symbols[index] != "H"]
    minimum = float(
        np.linalg.norm(
            positions[first_heavy, None, :] - positions[None, second_heavy, :], axis=2
        ).min()
    )
    oh_lengths = [float(np.linalg.norm(positions[o] - positions[h])) for o, h in content["host_oh_pairs"]]
    bond_ratios = []
    initial = np.asarray(content["positions_A"], dtype=float)
    for left, right in content["covalent_bonds"]:
        before = float(np.linalg.norm(initial[left] - initial[right]))
        after = float(np.linalg.norm(positions[left] - positions[right]))
        bond_ratios.append(after / before)
    guest_hydrophobic = [
        index
        for index in second
        if symbols[index] in {"C", "F", "Cl"}
    ]
    hydrophobic_center = np.mean(positions[guest_hydrophobic], axis=0)
    return {
        "minimum_interfragment_heavy_distance_A": minimum,
        "host_OH_min_A": min(oh_lengths),
        "host_OH_max_A": max(oh_lengths),
        "covalent_bond_ratio_min": min(bond_ratios),
        "covalent_bond_ratio_max": max(bond_ratios),
        "guest_hydrophobic_center_radial_A": float(np.linalg.norm(hydrophobic_center[:2])),
        "guest_hydrophobic_center_axial_A": float(hydrophobic_center[2]),
    }


def geometry_gates(content: dict[str, Any], diagnostics: dict[str, Any]) -> list[dict[str, Any]]:
    inclusion = content["pose"] != "external_wide_rim"
    checks = [
        (
            "no_interfragment_heavy_atom_collapse",
            diagnostics["minimum_interfragment_heavy_distance_A"] >= MIN_INTERFRAGMENT_HEAVY_DISTANCE_A,
            f"minimum heavy-atom distance {diagnostics['minimum_interfragment_heavy_distance_A']:.6f} A",
        ),
        (
            "host_hydroxyl_protons_remain_covalent",
            diagnostics["host_OH_min_A"] >= HOST_OH_MIN_A
            and diagnostics["host_OH_max_A"] <= HOST_OH_MAX_A,
            f"host O-H range {diagnostics['host_OH_min_A']:.6f}..{diagnostics['host_OH_max_A']:.6f} A",
        ),
        (
            "fragment_covalent_graph_remains_intact",
            diagnostics["covalent_bond_ratio_min"] >= COVALENT_BOND_RATIO_MIN
            and diagnostics["covalent_bond_ratio_max"] <= COVALENT_BOND_RATIO_MAX,
            f"bond-length ratio range {diagnostics['covalent_bond_ratio_min']:.6f}..{diagnostics['covalent_bond_ratio_max']:.6f}",
        ),
        (
            "declared_inclusion_pose_retains_cavity_occupancy",
            (not inclusion) or diagnostics["guest_hydrophobic_center_radial_A"] <= INCLUSION_HYDROPHOBIC_CENTER_MAX_A,
            f"hydrophobic-center radial distance {diagnostics['guest_hydrophobic_center_radial_A']:.6f} A",
        ),
    ]
    return [
        {"name": name, "kind": "physical", "status": "pass" if passed else "fail", "detail": detail}
        for name, passed, detail in checks
    ]


def source_structure_audit() -> dict[str, Any]:
    host = _host()
    guests = {name: _guest(name) for name in ("PFOS", "SDS", "TCAA")}
    return {
        "host": {
            "name": "beta-cyclodextrin",
            "formula": formula(host["symbols"]),
            "atom_count": len(host["symbols"]),
            "charge": 0,
            "source_sha256": host["source_sha256"],
            "fixed_core_atom_count": len(host["fixed_indices"]),
            "hydroxyl_OH_gate_count": len(host["oh_pairs"]),
        },
        "guests": {
            name: {
                "formula": formula(guest["symbols"]),
                "atom_count": len(guest["symbols"]),
                "declared_charge": guest["charge"],
                "source_formula": guest["source_formula"],
                "source_topology_charge": guest["source_topology_charge"],
                "source_sha256": guest["source_sha256"],
                "protonation_correction": guest["protonation_correction"],
            }
            for name, guest in guests.items()
        },
        "negative_control": {
            "id": "authors_neutral_TCAA_at_near_neutral_tap_water",
            "status": "rejected_before_solver",
            "reason": "The authors' TCAA topology contains an acidic O-H and sums to charge 0. This branch requires trichloroacetate -1 for the declared near-neutral aqueous comparison.",
        },
    }
