"""Deterministic full GC5A-6C receptor and PFAS threading-pose construction.

The receptor graph follows the named compound and Fig. 1 of Zheng et al., Nature
Communications 10, 5762 (2019): a calix[5]arene with five upper-rim guanidinium
groups and five lower-rim 4-methylpentyloxy groups. Counterions are not part of the
receptor fragment; formal fragment charges are retained explicitly.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
from rdkit import Chem
from rdkit.Chem import AllChem, rdMolDescriptors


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


# The receptor, named as in Fig. 1 of Zheng et al., Nat Commun 10, 5762 (2019).
RECEPTOR_NAME = (
    _cfg("RECEPTOR_NAME", "5,11,17,23,29-pentaguanidinium-31,32,33,34,35-"
    "penta(4-methylpentyloxy)calix[5]arene (GC5A-6C)")
)

# The three analytes: PFOA, PFBA and an acetate control, each at charge -1.
ANALYTES: dict[str, dict[str, Any]] = _cfg("ANALYTES", {
    "pfoa": {
        "name": "perfluorooctanoate (PFOA)",
        "smiles": "[O-]C(=O)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)F",
        "charge": -1,
    },
    "pfba": {
        "name": "perfluorobutanoate (PFBA)",
        "smiles": "[O-]C(=O)C(F)(F)C(F)(F)C(F)(F)F",
        "charge": -1,
    },
    "acetate": {
        "name": "acetate",
        "smiles": "CC(=O)[O-]",
        "charge": -1,
    },
})

# Declared before any quantum result is inspected. Each pose targets a different
# chemically equivalent guanidinium unit of the distorted cone. The same N-H...O
# contact and tail-direction rule is applied to every analyte.
POSES: dict[str, dict[str, float | int]] = _cfg("POSES", {
    "thread_center": {
        "guanidinium_site": 0,
        "tail_inward_tilt_deg": 18.0,
        "target_H_to_O_distance_A": 1.8,
    },
    "thread_rotated": {
        "guanidinium_site": 2,
        "tail_inward_tilt_deg": 18.0,
        "target_H_to_O_distance_A": 1.8,
    },
    "rim_shallow": {
        "guanidinium_site": 4,
        "tail_inward_tilt_deg": 30.0,
        "target_H_to_O_distance_A": 1.8,
    },
})


@dataclass(frozen=True)
class ReceptorIndices:
    aromatic_core: tuple[int, ...]
    ring_atoms: tuple[tuple[int, ...], ...]
    ring_flip_groups: tuple[tuple[int, ...], ...]
    bridge_carbons: tuple[int, ...]
    lower_oxygens: tuple[int, ...]
    upper_aromatic_carbons: tuple[int, ...]
    upper_anchor_nitrogens: tuple[int, ...]
    guanidinium_carbons: tuple[int, ...]


def _atom(symbol: str, formal_charge: int = 0, explicit_h: int | None = None) -> Chem.Atom:
    atom = Chem.Atom(symbol)
    atom.SetFormalCharge(formal_charge)
    if explicit_h is not None:
        atom.SetNumExplicitHs(explicit_h)
        atom.SetNoImplicit(True)
    return atom


def build_gc5a_graph() -> tuple[Chem.Mol, ReceptorIndices]:
    """Build the exact covalent graph of pentacationic GC5A-6C."""
    editable = Chem.RWMol()
    rings: list[list[int]] = []
    for _ in range(5):
        ring = []
        for _position in range(6):
            aromatic = _atom("C")
            aromatic.SetIsAromatic(True)
            ring.append(editable.AddAtom(aromatic))
        for position in range(6):
            editable.AddBond(
                ring[position], ring[(position + 1) % 6], Chem.BondType.AROMATIC
            )
        rings.append(ring)

    bridges: list[int] = []
    lower_oxygens: list[int] = []
    upper_nitrogens: list[int] = []
    guanidinium_carbons: list[int] = []
    flip_groups: list[tuple[int, ...]] = []

    for repeat in range(5):
        bridge = editable.AddAtom(_atom("C"))
        bridges.append(bridge)
        editable.AddBond(rings[repeat][5], bridge, Chem.BondType.SINGLE)
        editable.AddBond(rings[(repeat + 1) % 5][1], bridge, Chem.BondType.SINGLE)

        oxygen = editable.AddAtom(_atom("O"))
        lower_oxygens.append(oxygen)
        editable.AddBond(rings[repeat][0], oxygen, Chem.BondType.SINGLE)
        # O-(CH2)3-CH(CH3)2, the paper's lower-rim 4-methylpentyl group.
        chain = [editable.AddAtom(_atom("C")) for _ in range(6)]
        editable.AddBond(oxygen, chain[0], Chem.BondType.SINGLE)
        editable.AddBond(chain[0], chain[1], Chem.BondType.SINGLE)
        editable.AddBond(chain[1], chain[2], Chem.BondType.SINGLE)
        editable.AddBond(chain[2], chain[3], Chem.BondType.SINGLE)
        editable.AddBond(chain[3], chain[4], Chem.BondType.SINGLE)
        editable.AddBond(chain[3], chain[5], Chem.BondType.SINGLE)

        anchor_n = editable.AddAtom(_atom("N"))
        guan_c = editable.AddAtom(_atom("C"))
        iminium_n = editable.AddAtom(_atom("N", formal_charge=1, explicit_h=2))
        amino_n = editable.AddAtom(_atom("N", explicit_h=2))
        upper_nitrogens.append(anchor_n)
        guanidinium_carbons.append(guan_c)
        editable.AddBond(rings[repeat][3], anchor_n, Chem.BondType.SINGLE)
        editable.AddBond(anchor_n, guan_c, Chem.BondType.SINGLE)
        editable.AddBond(guan_c, iminium_n, Chem.BondType.DOUBLE)
        editable.AddBond(guan_c, amino_n, Chem.BondType.SINGLE)
        flip_groups.append(
            tuple(
                [rings[repeat][0], rings[repeat][2], rings[repeat][3], rings[repeat][4]]
                + [oxygen]
                + chain
                + [anchor_n, guan_c, iminium_n, amino_n]
            )
        )

    molecule = editable.GetMol()
    Chem.SanitizeMol(molecule)
    indices = ReceptorIndices(
        aromatic_core=tuple(index for ring in rings for index in ring),
        ring_atoms=tuple(tuple(ring) for ring in rings),
        ring_flip_groups=tuple(flip_groups),
        bridge_carbons=tuple(bridges),
        lower_oxygens=tuple(lower_oxygens),
        upper_aromatic_carbons=tuple(ring[3] for ring in rings),
        upper_anchor_nitrogens=tuple(upper_nitrogens),
        guanidinium_carbons=tuple(guanidinium_carbons),
    )
    return molecule, indices


def _embed_candidates(molecule: Chem.Mol, seeds: list[int]) -> list[Chem.Mol]:
    candidates: list[Chem.Mol] = []
    for seed in seeds:
        candidate = Chem.AddHs(Chem.Mol(molecule))
        params = AllChem.ETKDGv3()
        params.randomSeed = seed
        params.useRandomCoords = True
        params.useMacrocycleTorsions = True
        params.enforceChirality = True
        params.maxIterations = 2000
        if AllChem.EmbedMolecule(candidate, params) != 0:
            continue
        if AllChem.MMFFHasAllMoleculeParams(candidate):
            properties = AllChem.MMFFGetMoleculeProperties(candidate, mmffVariant="MMFF94s")
            forcefield = AllChem.MMFFGetMoleculeForceField(candidate, properties)
        else:
            forcefield = AllChem.UFFGetMoleculeForceField(candidate)
        if forcefield is None:
            continue
        forcefield.Initialize()
        forcefield.Minimize(maxIts=2000, energyTol=1e-6, forceTol=1e-4)
        candidate.SetDoubleProp("_forcefield_energy", float(forcefield.CalcEnergy()))
        candidates.append(candidate)
    if not candidates:
        raise RuntimeError("RDKit could not embed any GC5A-6C conformer")
    return candidates


def _bridge_plane(
    molecule: Chem.Mol, indices: ReceptorIndices
) -> tuple[np.ndarray, np.ndarray]:
    positions = np.asarray(molecule.GetConformer().GetPositions(), dtype=float)
    bridge = positions[list(indices.bridge_carbons)]
    center = bridge.mean(axis=0)
    _u, _singular, right = np.linalg.svd(bridge - center, full_matrices=False)
    normal = right[-1]
    upper = positions[list(indices.upper_aromatic_carbons)]
    lower = positions[list(indices.lower_oxygens)]
    if float(np.sum((upper - lower) @ normal)) < 0.0:
        normal = -normal
    return center, normal


def _cone_metrics(molecule: Chem.Mol, indices: ReceptorIndices) -> dict[str, float]:
    positions = np.asarray(molecule.GetConformer().GetPositions(), dtype=float)
    center, normal = _bridge_plane(molecule, indices)
    bridge = positions[list(indices.bridge_carbons)]
    upper = positions[list(indices.upper_aromatic_carbons)]
    lower = positions[list(indices.lower_oxygens)]
    upper_height = (upper - center) @ normal
    lower_height = (lower - center) @ normal
    ring_polarities = (upper - lower) @ normal
    upper_radial = np.linalg.norm(
        upper - center - upper_height[:, None] * normal[None, :], axis=1
    )
    lower_radial = np.linalg.norm(
        lower - center - lower_height[:, None] * normal[None, :], axis=1
    )
    return {
        "cone_oriented_ring_count": int(np.sum(ring_polarities > 0.0)),
        "rim_separation_A": float(upper_height.mean() - lower_height.mean()),
        "upper_aromatic_min_height_A": float(upper_height.min()),
        "lower_oxygen_max_height_A": float(lower_height.max()),
        "upper_axial_spread_A": float(np.std(upper_height)),
        "lower_axial_spread_A": float(np.std(lower_height)),
        "upper_radial_spread_A": float(np.std(upper_radial)),
        "lower_radial_spread_A": float(np.std(lower_radial)),
        "bridge_plane_rms_A": float(np.sqrt(np.mean(((bridge - center) @ normal) ** 2))),
    }


def _rotate_about_line(
    points: np.ndarray, origin: np.ndarray, axis: np.ndarray, angle_rad: float
) -> np.ndarray:
    rotation = _axis_angle_rotation(axis, angle_rad)
    return (points - origin) @ rotation.T + origin


def _normalize_cone(molecule: Chem.Mol, indices: ReceptorIndices) -> Chem.Mol:
    """Flip inverted aryl units into a common cone, then relax substituents."""
    normalized = Chem.Mol(molecule)
    conformer = normalized.GetConformer()
    positions = np.asarray(conformer.GetPositions(), dtype=float)
    _center, normal = _bridge_plane(normalized, indices)
    for repeat, ring in enumerate(indices.ring_atoms):
        upper = positions[indices.upper_aromatic_carbons[repeat]]
        lower = positions[indices.lower_oxygens[repeat]]
        if float(np.dot(upper - lower, normal)) > 0.0:
            continue
        mobile = set(indices.ring_flip_groups[repeat])
        for atom in normalized.GetAtoms():
            if atom.GetAtomicNum() != 1:
                continue
            if any(neighbor.GetIdx() in mobile for neighbor in atom.GetNeighbors()):
                mobile.add(atom.GetIdx())
        first, second = ring[1], ring[5]
        positions[list(mobile)] = _rotate_about_line(
            positions[list(mobile)],
            positions[first],
            positions[second] - positions[first],
            math.pi,
        )
    for atom_index, point in enumerate(positions):
        conformer.SetAtomPosition(atom_index, point)

    if AllChem.MMFFHasAllMoleculeParams(normalized):
        properties = AllChem.MMFFGetMoleculeProperties(normalized, mmffVariant="MMFF94s")
        forcefield = AllChem.MMFFGetMoleculeForceField(normalized, properties)
        add_constraint = forcefield.MMFFAddPositionConstraint
    else:
        forcefield = AllChem.UFFGetMoleculeForceField(normalized)
        add_constraint = forcefield.UFFAddPositionConstraint
    if forcefield is None:
        raise RuntimeError("no RDKit force field available for cone normalization")
    restrained = (
        list(indices.aromatic_core)
        + list(indices.bridge_carbons)
        + list(indices.lower_oxygens)
        + list(indices.upper_anchor_nitrogens)
        + list(indices.guanidinium_carbons)
    )
    for atom_index in restrained:
        add_constraint(atom_index, 0.10, 200.0)
    forcefield.Initialize()
    forcefield.Minimize(maxIts=1500, energyTol=1e-6, forceTol=1e-4)
    normalized.SetDoubleProp("_cone_forcefield_energy", float(forcefield.CalcEnergy()))
    return normalized


def embed_gc5a(seed_block: int = 7300) -> tuple[Chem.Mol, ReceptorIndices, dict[str, Any]]:
    """Generate a deterministic cone-like conformer without using binding energies."""
    graph, indices = build_gc5a_graph()
    candidates = _embed_candidates(graph, [seed_block + offset for offset in range(8)])
    scored = []
    for candidate in candidates:
        candidate = _normalize_cone(candidate, indices)
        metrics = _cone_metrics(candidate, indices)
        # This is a host-only structural criterion. It does not inspect any binding
        # energy or analyte and therefore cannot tune the desired selectivity.
        geometry_score = (
            metrics["rim_separation_A"]
            - 2.0 * metrics["upper_axial_spread_A"]
            - 2.0 * metrics["lower_axial_spread_A"]
            - metrics["upper_radial_spread_A"]
            - metrics["lower_radial_spread_A"]
        )
        scored.append(
            (
                metrics["cone_oriented_ring_count"] == 5,
                geometry_score,
                -candidate.GetDoubleProp("_cone_forcefield_energy"),
                candidate,
                metrics,
            )
        )
    _all_cone, _score, _negative_energy, selected, metrics = max(
        scored, key=lambda row: row[:3]
    )
    selected = orient_receptor(selected, indices)
    oriented_metrics = _cone_metrics(selected, indices)
    if oriented_metrics["cone_oriented_ring_count"] != 5:
        raise RuntimeError(f"cone normalization failed: {oriented_metrics}")
    metadata = {
        "embedding_seeds": [seed_block + offset for offset in range(8)],
        "successful_conformers": len(candidates),
        "selection_rule": (
            "flip every inverted aryl unit about its two ortho atoms, restrain the host "
            "core during MMFF94s relaxation, require five cone-oriented rings, then "
            "maximize rim separation penalized by axial/radial rim spreads"
        ),
        "selected_cone_metrics_before_orientation": metrics,
        "selected_cone_metrics_after_orientation": oriented_metrics,
        "canonical_isomeric_smiles": Chem.MolToSmiles(Chem.RemoveHs(selected), isomericSmiles=True),
        "formula": rdMolDescriptors.CalcMolFormula(selected),
        "formal_charge": int(Chem.GetFormalCharge(selected)),
        "atom_count_with_hydrogen": selected.GetNumAtoms(),
    }
    return selected, indices, metadata


def _rotation_from_to(source: np.ndarray, target: np.ndarray) -> np.ndarray:
    source = np.asarray(source, dtype=float) / np.linalg.norm(source)
    target = np.asarray(target, dtype=float) / np.linalg.norm(target)
    cross = np.cross(source, target)
    dot = float(np.clip(np.dot(source, target), -1.0, 1.0))
    if np.linalg.norm(cross) < 1e-12:
        if dot > 0.0:
            return np.eye(3)
        trial = np.array([1.0, 0.0, 0.0])
        if abs(float(np.dot(source, trial))) > 0.9:
            trial = np.array([0.0, 1.0, 0.0])
        cross = np.cross(source, trial)
    axis = cross / np.linalg.norm(cross)
    angle = math.acos(dot)
    skew = np.array(
        [[0.0, -axis[2], axis[1]], [axis[2], 0.0, -axis[0]], [-axis[1], axis[0], 0.0]]
    )
    return np.eye(3) + math.sin(angle) * skew + (1.0 - math.cos(angle)) * (skew @ skew)


def orient_receptor(molecule: Chem.Mol, indices: ReceptorIndices) -> Chem.Mol:
    oriented = Chem.Mol(molecule)
    conformer = oriented.GetConformer()
    positions = np.asarray(conformer.GetPositions(), dtype=float)
    center, normal = _bridge_plane(oriented, indices)
    rotation = _rotation_from_to(normal, np.array([0.0, 0.0, 1.0]))
    positions = (positions - center) @ rotation.T
    first_upper = positions[indices.guanidinium_carbons[0], :2]
    azimuth = math.atan2(first_upper[1], first_upper[0])
    positions = positions @ _axis_angle_rotation(
        np.array([0.0, 0.0, 1.0]), -azimuth
    ).T
    for index, point in enumerate(positions):
        conformer.SetAtomPosition(index, point)
    return oriented


def embed_analyte(key: str) -> tuple[Chem.Mol, dict[str, int]]:
    if key not in ANALYTES:
        raise KeyError(f"unknown analyte {key!r}")
    molecule = Chem.AddHs(Chem.MolFromSmiles(ANALYTES[key]["smiles"]))
    params = AllChem.ETKDGv3()
    params.randomSeed = {"pfoa": 8101, "pfba": 8102, "acetate": 8103}[key]
    params.useRandomCoords = True
    if AllChem.EmbedMolecule(molecule, params) != 0:
        raise RuntimeError(f"RDKit embedding failed for {key}")
    if AllChem.MMFFHasAllMoleculeParams(molecule):
        AllChem.MMFFOptimizeMolecule(molecule, mmffVariant="MMFF94s", maxIters=1000)
    else:
        AllChem.UFFOptimizeMolecule(molecule, maxIters=1000)
    negative_o = next(
        atom.GetIdx() for atom in molecule.GetAtoms()
        if atom.GetSymbol() == "O" and atom.GetFormalCharge() == -1
    )
    head_c = next(
        neighbor.GetIdx() for neighbor in molecule.GetAtomWithIdx(negative_o).GetNeighbors()
        if neighbor.GetSymbol() == "C"
    )
    carbon_indices = [atom.GetIdx() for atom in molecule.GetAtoms() if atom.GetSymbol() == "C"]
    distances = Chem.GetDistanceMatrix(molecule)
    tail_c = max(carbon_indices, key=lambda index: distances[head_c, index])
    return molecule, {"negative_o": negative_o, "head_c": head_c, "tail_c": tail_c}


def _axis_angle_rotation(axis: np.ndarray, angle_rad: float) -> np.ndarray:
    axis = np.asarray(axis, dtype=float) / np.linalg.norm(axis)
    x, y, z = axis
    cosine = math.cos(angle_rad)
    sine = math.sin(angle_rad)
    complement = 1.0 - cosine
    return np.array([
        [cosine + x * x * complement, x * y * complement - z * sine, x * z * complement + y * sine],
        [y * x * complement + z * sine, cosine + y * y * complement, y * z * complement - x * sine],
        [z * x * complement - y * sine, z * y * complement + x * sine, cosine + z * z * complement],
    ])


def _heavy_minimum_distance(first: Chem.Mol, second: Chem.Mol) -> float:
    first_positions = np.asarray(first.GetConformer().GetPositions(), dtype=float)
    second_positions = np.asarray(second.GetConformer().GetPositions(), dtype=float)
    first_heavy = [atom.GetIdx() for atom in first.GetAtoms() if atom.GetAtomicNum() > 1]
    second_heavy = [atom.GetIdx() for atom in second.GetAtoms() if atom.GetAtomicNum() > 1]
    delta = first_positions[first_heavy, None, :] - second_positions[None, second_heavy, :]
    return float(np.linalg.norm(delta, axis=2).min())


def place_analyte(
    receptor: Chem.Mol,
    indices: ReceptorIndices,
    analyte_key: str,
    pose_key: str,
) -> tuple[Chem.Mol, dict[str, Any]]:
    if pose_key not in POSES:
        raise KeyError(f"unknown pose {pose_key!r}")
    analyte, anchors = embed_analyte(analyte_key)
    pose = POSES[pose_key]
    receptor_positions = np.asarray(receptor.GetConformer().GetPositions(), dtype=float)
    site = int(pose["guanidinium_site"])
    guanidinium_c = indices.guanidinium_carbons[site]
    donor_pairs: list[tuple[int, int]] = []
    for nitrogen in receptor.GetAtomWithIdx(guanidinium_c).GetNeighbors():
        if nitrogen.GetAtomicNum() != 7:
            continue
        for hydrogen in nitrogen.GetNeighbors():
            if hydrogen.GetAtomicNum() == 1:
                donor_pairs.append((nitrogen.GetIdx(), hydrogen.GetIdx()))
    if not donor_pairs:
        raise RuntimeError(f"no guanidinium donor hydrogen found at site {site}")
    guan_xy = receptor_positions[guanidinium_c, :2]
    radial = np.array([guan_xy[0], guan_xy[1], 0.0])
    radial /= np.linalg.norm(radial)

    conformer = analyte.GetConformer()
    positions = np.asarray(conformer.GetPositions(), dtype=float)
    head = positions[anchors["head_c"]].copy()
    tail_vector = positions[anchors["tail_c"]] - head
    tilt = math.radians(float(pose["tail_inward_tilt_deg"]))
    desired_tail = np.array(
        [-math.sin(tilt) * radial[0], -math.sin(tilt) * radial[1], -math.cos(tilt)]
    )
    desired_tail /= np.linalg.norm(desired_tail)
    aligned = (positions - head) @ _rotation_from_to(tail_vector, desired_tail).T

    # Roll around the fixed tail direction on a predeclared 30-degree grid. The
    # geometric no-clash criterion is independent of any force-field/quantum energy.
    geometry_candidates = []
    selected_candidates = []
    contact_distances = [round(1.8 + 0.1 * step, 10) for step in range(7)]
    for contact_distance in contact_distances:
        distance_candidates = []
        for donor_n, donor_h in sorted(donor_pairs):
            nh_direction = receptor_positions[donor_h] - receptor_positions[donor_n]
            nh_direction /= np.linalg.norm(nh_direction)
            oxygen_target = receptor_positions[donor_h] + contact_distance * nh_direction
            for roll_deg in range(0, 360, 30):
                rolled = aligned @ _axis_angle_rotation(
                    desired_tail, math.radians(float(roll_deg))
                ).T
                rolled += oxygen_target - rolled[anchors["negative_o"]]
                for atom_index, point in enumerate(rolled):
                    conformer.SetAtomPosition(atom_index, point)
                minimum = _heavy_minimum_distance(receptor, analyte)
                candidate = (
                    minimum,
                    -donor_h,
                    -roll_deg,
                    rolled.copy(),
                    donor_n,
                    donor_h,
                    contact_distance,
                    roll_deg,
                )
                distance_candidates.append(candidate)
                geometry_candidates.append(candidate)
        selected_candidates = [row for row in distance_candidates if row[0] >= 0.95]
        if selected_candidates:
            break
    pool = selected_candidates if selected_candidates else geometry_candidates
    (
        minimum,
        _negative_hydrogen,
        _negative_roll,
        selected_positions,
        donor_n,
        donor_h,
        contact_distance,
        roll_deg,
    ) = max(pool, key=lambda row: row[:3])
    for atom_index, point in enumerate(selected_positions):
        conformer.SetAtomPosition(atom_index, point)
    if minimum < 0.95:
        raise RuntimeError(
            f"could not construct clash-free {analyte_key}/{pose_key}; minimum {minimum:.3f} A"
        )
    metadata = {
        "pose": pose_key,
        "declared_parameters": pose,
        "target_donor_n_index": donor_n,
        "target_donor_h_index": donor_h,
        "actual_H_to_O_distance_A_after_clash_resolution": contact_distance,
        "selected_geometric_roll_deg": roll_deg,
        "initial_minimum_interfragment_heavy_distance_A": minimum,
        "initial_terminal_tail_z_A": float(selected_positions[anchors["tail_c"], 2]),
        "analyte_anchor_indices": anchors,
    }
    return analyte, metadata


def molecule_geometry(molecule: Chem.Mol) -> dict[str, Any]:
    conformer = molecule.GetConformer()
    return {
        "symbols": [atom.GetSymbol() for atom in molecule.GetAtoms()],
        "positions_A": np.asarray(conformer.GetPositions(), dtype=float).tolist(),
        "formal_charge": int(Chem.GetFormalCharge(molecule)),
        "spin_multiplicity": 1,
    }


def combine_geometry(
    receptor: Chem.Mol,
    analyte: Chem.Mol,
    analyte_key: str,
    pose_key: str,
    receptor_metadata: dict[str, Any],
    pose_metadata: dict[str, Any],
) -> dict[str, Any]:
    receptor_geometry = molecule_geometry(receptor)
    analyte_geometry = molecule_geometry(analyte)
    split = len(receptor_geometry["symbols"])
    return {
        "schema": "pfas_realistic.geometry.v1",
        "symbols": receptor_geometry["symbols"] + analyte_geometry["symbols"],
        "positions_A": receptor_geometry["positions_A"] + analyte_geometry["positions_A"],
        "total_charge": receptor_geometry["formal_charge"] + analyte_geometry["formal_charge"],
        "spin_multiplicity": 1,
        "fragments": [
            {
                "name": RECEPTOR_NAME,
                "role": "receptor",
                "atom_indices": list(range(split)),
                "charge": receptor_geometry["formal_charge"],
                "spin_multiplicity": 1,
            },
            {
                "name": ANALYTES[analyte_key]["name"],
                "role": "analyte",
                "atom_indices": list(range(split, split + len(analyte_geometry["symbols"]))),
                "charge": analyte_geometry["formal_charge"],
                "spin_multiplicity": 1,
            },
        ],
        "construction": {
            "receptor": RECEPTOR_NAME,
            "receptor_model": receptor_metadata,
            "analyte_key": analyte_key,
            "analyte": ANALYTES[analyte_key],
            "pose_key": pose_key,
            "pose_model": pose_metadata,
            "counterions_included": False,
            "literature_binding_mode": "PFAA tail threaded through calix[5]arene cavity with carboxylate at guanidinium upper rim",
        },
    }


def build_inventory() -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    receptor, indices, receptor_metadata = embed_gc5a()
    cases: dict[str, dict[str, Any]] = {}
    for analyte_key in ANALYTES:
        for pose_key in POSES:
            analyte, pose_metadata = place_analyte(
                receptor, indices, analyte_key, pose_key
            )
            case_id = f"gc5a6c__{analyte_key}__{pose_key}"
            cases[case_id] = combine_geometry(
                receptor,
                analyte,
                analyte_key,
                pose_key,
                receptor_metadata,
                pose_metadata,
            )
    inventory = {
        "schema": "pfas_realistic.inventory.v1",
        "receptor_name": RECEPTOR_NAME,
        "receptor_metadata": receptor_metadata,
        "analytes": ANALYTES,
        "poses": POSES,
        "case_ids": sorted(cases),
        "case_count": len(cases),
    }
    return inventory, cases
