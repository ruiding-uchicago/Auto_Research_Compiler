"""Canonical, content-addressed structured artifacts for cross-solver handoffs."""

from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any


ARTIFACT_SCHEMA = "physroute.artifact.v1"
GEOMETRY_KIND = "molecular_geometry"
CRYSTAL_KIND = "crystal_structure"

# Covalent radii, in angstrom, from Cordero et al., Dalton Trans. 2008, 2832.
#
# COVALENT, not ionic, and the distinction is the whole point of this table. An earlier
# version held Shannon six-coordinate ionic radii, which are right for an oxide contact and
# far too large for a bond. Applied as a floor they refused ordinary chemistry: sulfate S-O
# at 1.483 A against a 2.138 A floor, perchlorate Cl-O at 1.718 against 2.119, carbonyl C-O
# at 1.209 against 1.426, hydroxyl O-H at 0.970 against 1.129, and with them SF6, peroxides,
# persulfides, solid CO2 and every LiClO4-class electrolyte salt -- silently, as "the cell
# has overlapping atoms".
#
# A covalent bond is close to the sum of these radii, so two thirds of that sum sits below
# every real bond and above any genuine overlap: C=O 1.21 against a 0.94 floor, S-O 1.48
# against 1.13, Cl-O 1.72 against 1.11, O-H 0.96 against 0.64, Li-F 2.01 against 1.22.
# Ionic contacts are longer still and clear it by even more.
_CRYSTAL_RADIUS = {
    "H": 0.31, "He": 0.28, "Li": 1.28, "Be": 0.96, "B": 0.84, "C": 0.76, "N": 0.71,
    "O": 0.66, "F": 0.57, "Ne": 0.58, "Na": 1.66, "Mg": 1.41, "Al": 1.21, "Si": 1.11,
    "P": 1.07, "S": 1.05, "Cl": 1.02, "Ar": 1.06, "K": 2.03, "Ca": 1.76, "Sc": 1.70,
    "Ti": 1.60, "V": 1.53, "Cr": 1.39, "Mn": 1.50, "Fe": 1.42, "Co": 1.38, "Ni": 1.24,
    "Cu": 1.32, "Zn": 1.22, "Ga": 1.22, "Ge": 1.20, "As": 1.19, "Se": 1.20, "Br": 1.20,
    "Kr": 1.16, "Rb": 2.20, "Sr": 1.95, "Y": 1.90, "Zr": 1.75, "Nb": 1.64, "Mo": 1.54,
    "Tc": 1.47, "Ru": 1.46, "Rh": 1.42, "Pd": 1.39, "Ag": 1.45, "Cd": 1.44, "In": 1.42,
    "Sn": 1.39, "Sb": 1.39, "Te": 1.38, "I": 1.39, "Xe": 1.40, "Cs": 2.44, "Ba": 2.15,
    "La": 2.07, "Ce": 2.04, "Pr": 2.03, "Nd": 2.01, "Sm": 1.98, "Eu": 1.98, "Gd": 1.96,
    "Tb": 1.94, "Dy": 1.92, "Ho": 1.92, "Er": 1.89, "Tm": 1.90, "Yb": 1.87, "Lu": 1.87,
    "Hf": 1.75, "Ta": 1.70, "W": 1.62, "Re": 1.51, "Os": 1.44, "Ir": 1.41, "Pt": 1.36,
    "Au": 1.36, "Hg": 1.32, "Tl": 1.45, "Pb": 1.46, "Bi": 1.48, "Th": 2.06, "U": 1.96,
}
_DEFAULT_CRYSTAL_RADIUS = 1.4


def _element_of(symbol: str) -> str:
    """The element a site label names, or a refusal.

    CIFs label sites `O1`, `Hw`, `Fe2+`, not `O`, `H`, `Fe`, and a bare dict lookup sends
    every one of those to the 1.4 A default -- whose unknown-unknown floor of 1.85 A is
    above every real bond, so an ordinary water molecule labelled O1/H1/H2 is refused as
    "overlapping atoms". Substituting a default for a symbol nobody recognises is how that
    happens quietly; refusing is how it happens loudly.
    """
    stripped = str(symbol).strip()
    match = re.match(r"([A-Z][a-z]?)", stripped)
    element = match.group(1) if match else ""
    # Greedy two letters first, then fall back to one. `Cl1` is chlorine and `Co` is
    # cobalt, but `Ow` and `Hw1` are the water-oxygen and water-hydrogen labels CIFs use
    # constantly and there is no element `Ow`. Greedy-then-fallback is the usual reading;
    # its one ambiguity is that a site labelled `Co` meaning "carbon, site o" resolves to
    # cobalt, which is inherent to CIF labels and not something this can settle.
    if element not in _CRYSTAL_RADIUS and len(element) == 2:
        element = element[0]
    if element in ("D", "T"):                       # deuterium, tritium
        element = "H"
    if element not in _CRYSTAL_RADIUS:
        raise ArtifactError(
            f"site symbol {symbol!r} does not name an element this validator knows "
            f"({element!r} is not in its covalent-radius table). Defaulting it would give a "
            f"contact floor above every real bond and refuse the cell for the wrong reason")
    return element
_CONTACT_FLOOR = 0.66


class ArtifactError(ValueError):
    """An artifact is malformed, corrupted, or unsupported by the target engine."""


def _stable_bytes(value: Any) -> bytes:
    return (
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                   allow_nan=False) + "\n"
    ).encode("utf-8")


def content_sha256(content: Any) -> str:
    return hashlib.sha256(_stable_bytes(content)).hexdigest()


def make_artifact(kind: str, content: dict[str, Any], *, role: str) -> dict[str, Any]:
    artifact = {
        "schema": ARTIFACT_SCHEMA,
        "kind": kind,
        "role": role,
        "media_type": "application/json",
        "content_sha256": content_sha256(content),
        "content": content,
    }
    validate_artifact(artifact)
    return artifact


def _validate_geometry(content: dict[str, Any]) -> None:
    symbols = content.get("symbols")
    positions = content.get("positions_A")
    fragments = content.get("fragments")
    if not isinstance(symbols, list) or not symbols:
        raise ArtifactError("molecular geometry needs a non-empty symbols list")
    if (not isinstance(positions, list) or len(positions) != len(symbols)
            or any(not isinstance(row, list) or len(row) != 3 for row in positions)):
        raise ArtifactError("positions_A must be one three-vector per symbol")
    if any(not isinstance(symbol, str) or not symbol for symbol in symbols):
        raise ArtifactError("every atom symbol must be a non-empty string")
    for row in positions:
        for value in row:
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(float(value))):
                raise ArtifactError("all geometry coordinates must be finite numbers")
    if not isinstance(fragments, list) or not fragments:
        raise ArtifactError("molecular geometry needs fragment metadata")
    covered: list[int] = []
    for fragment in fragments:
        if not isinstance(fragment, dict):
            raise ArtifactError("each fragment must be an object")
        indices = fragment.get("atom_indices")
        if not isinstance(indices, list) or not indices:
            raise ArtifactError("each fragment needs atom_indices")
        if any(isinstance(i, bool) or not isinstance(i, int) for i in indices):
            raise ArtifactError("fragment atom indices must be integers")
        if any(i < 0 or i >= len(symbols) for i in indices):
            raise ArtifactError("fragment atom index is outside the geometry")
        if (isinstance(fragment.get("charge"), bool)
                or not isinstance(fragment.get("charge"), int)):
            raise ArtifactError("each fragment charge must be an integer")
        spin = fragment.get("spin_multiplicity")
        if isinstance(spin, bool) or not isinstance(spin, int) or spin < 1:
            raise ArtifactError("each fragment spin_multiplicity must be a positive integer")
        covered.extend(indices)
    if sorted(covered) != list(range(len(symbols))):
        raise ArtifactError("fragments must partition every atom exactly once")
    total_charge = content.get("total_charge")
    if (isinstance(total_charge, bool) or not isinstance(total_charge, int)
            or total_charge != sum(fragment["charge"] for fragment in fragments)):
        raise ArtifactError("total_charge must equal the sum of fragment charges")
    total_spin = content.get("spin_multiplicity")
    if isinstance(total_spin, bool) or not isinstance(total_spin, int) or total_spin < 1:
        raise ArtifactError("spin_multiplicity must be a positive integer")
    contact = content.get("contact_atom_indices")
    if (not isinstance(contact, list) or len(contact) != 2
            or any(isinstance(i, bool) or not isinstance(i, int) for i in contact)):
        raise ArtifactError("contact_atom_indices must be exactly two integer atom indices")
    if any(i < 0 or i >= len(symbols) for i in contact):
        raise ArtifactError("a contact atom index is outside the geometry")
    # The contact pair names the interfragment bond the consumers relax against and measure
    # their separation from. Two atoms inside one fragment describe an internal bond, which
    # no frozen-fragment interaction energy is defined on.
    fragment_of = {}
    for position, fragment in enumerate(fragments):
        for index in fragment["atom_indices"]:
            fragment_of[index] = position
    if fragment_of[contact[0]] == fragment_of[contact[1]]:
        raise ArtifactError("contact_atom_indices must name one atom in each of two "
                            "different fragments")
    construction = content.get("construction")
    if not isinstance(construction, dict) or not construction:
        raise ArtifactError("molecular geometry needs a non-empty construction record "
                            "describing how the coordinates were produced")


def _validate_crystal(content: dict[str, Any]) -> None:                # noqa: C901
    """A periodic cell, checked hard enough that a bad one cannot reach a solver.

    This is the inorganic counterpart of `_validate_geometry`, and it exists because the
    inorganic path has a failure mode the molecular one does not. A SMILES string has one
    right answer: RDKit turns it into a structure and that structure is either built or it
    is not. A crystal has to be handed over already built, and a cell that was built wrong
    -- at the wrong lattice constant, in the wrong prototype, with fractional coordinates
    fed in as cartesian ones -- still relaxes to something, and that something still has a
    lattice energy and a migration barrier. Nothing downstream would notice.

    So the checks here are the ones that catch a construction mistake rather than a
    physics disagreement: a cell with a real volume, coordinates that are actually
    fractional, no two atoms sitting on top of each other, and a written record of where
    the structure came from.
    """
    lattice = content.get("lattice_vectors_A")
    if (not isinstance(lattice, list) or len(lattice) != 3
            or any(not isinstance(row, list) or len(row) != 3 for row in lattice)):
        raise ArtifactError("lattice_vectors_A must be three rows of three numbers, in "
                            "angstrom")
    rows = []
    for row in lattice:
        values = []
        for value in row:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ArtifactError("lattice_vectors_A entries must be numbers")
            if not math.isfinite(float(value)):
                raise ArtifactError("lattice_vectors_A entries must be finite")
            values.append(float(value))
        rows.append(values)
    (a1, a2, a3) = rows
    volume = (a1[0] * (a2[1] * a3[2] - a2[2] * a3[1])
              - a1[1] * (a2[0] * a3[2] - a2[2] * a3[0])
              + a1[2] * (a2[0] * a3[1] - a2[1] * a3[0]))
    if abs(volume) < 1e-6:
        raise ArtifactError(
            f"the cell is degenerate: |det(lattice_vectors_A)| = {abs(volume):.3g} A^3. "
            f"Three coplanar or near-coplanar vectors are not a crystal")

    periodic = content.get("periodic", [True, True, True])
    if (not isinstance(periodic, list) or len(periodic) != 3
            or any(not isinstance(flag, bool) for flag in periodic)):
        raise ArtifactError("periodic must be three booleans")

    symbols = content.get("symbols")
    positions = content.get("positions_frac")
    if not isinstance(symbols, list) or not symbols:
        raise ArtifactError("crystal symbols must be a non-empty list")
    if not isinstance(positions, list) or len(positions) != len(symbols):
        raise ArtifactError("positions_frac must have one entry per symbol")
    for symbol in symbols:
        if not isinstance(symbol, str) or not symbol.strip():
            raise ArtifactError("every symbol must be a non-empty element string")
    cartesian = []
    for point in positions:
        if not isinstance(point, list) or len(point) != 3:
            raise ArtifactError("every position must be three fractional coordinates")
        coords = []
        for value in point:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ArtifactError("fractional coordinates must be numbers")
            if not math.isfinite(float(value)):
                raise ArtifactError("fractional coordinates must be finite")
            coords.append(float(value))
        # Fed cartesian coordinates by mistake, a structure looks fine to every other check
        # and is silently enormous. Fractional coordinates outside [-1, 2] are the tell:
        # a legitimate structure may sit slightly outside [0, 1) through a shift or a
        # periodic image, but not by an angstrom-scale factor.
        if any(abs(v) > 2.0 for v in coords):
            raise ArtifactError(
                f"positions_frac carries {coords}, which is outside [-1, 2] in at least "
                f"one direction. These must be FRACTIONAL coordinates; cartesian ones in "
                f"angstrom pass every other check here and produce a silently wrong cell")
        cartesian.append([sum(coords[k] * rows[k][j] for k in range(3)) for j in range(3)])

    # Minimum-image nearest contact. O(N^2) over the 27 neighbouring images, which is fine
    # for the cell sizes this lane runs and is the check that catches a hand-built cell.
    # EVERY pair against ITS OWN floor. Taking the globally closest contact and testing only
    # that one disables the check for any cell containing hydrogen: an ordinary C-H bond at
    # 0.96 A is the global minimum, its floor is 0.71 A, it passes -- and a Zr-Zr pair at
    # 1.00 A in the same cell, whose own floor is 2.31 A, is never looked at. That is every
    # MOF, every hydrate, every hydroxide and every organic linker, which is most of what
    # this validator exists for.
    count = len(cartesian)
    shifts = [[i * a1[j] + k * a2[j] + m * a3[j] for j in range(3)]
              for i in (-1, 0, 1) for k in (-1, 0, 1) for m in (-1, 0, 1)]
    radius = [_CRYSTAL_RADIUS[_element_of(symbol)] for symbol in symbols]
    worst, worst_pair, worst_floor = math.inf, ("", ""), 0.0
    for i in range(count):
        for j in range(i, count):
            floor = _CONTACT_FLOOR * (radius[i] + radius[j])
            for shift in shifts:
                if i == j and all(abs(s) < 1e-12 for s in shift):
                    continue
                separation = math.sqrt(sum(
                    (cartesian[i][d] - cartesian[j][d] - shift[d]) ** 2 for d in range(3)))
                if separation < floor and separation / floor < worst / max(worst_floor, 1e-9):
                    worst, worst_pair, worst_floor = separation, (symbols[i], symbols[j]), floor
    if worst_floor > 0.0:
        expected = worst_floor / _CONTACT_FLOOR
        raise ArtifactError(
            f"the worst overlap is {worst_pair[0]}-{worst_pair[1]} at {worst:.3f} A "
            f"against {worst_floor:.3f} A, {_CONTACT_FLOOR:.2f} of the covalent radius sum "
            f"{expected:.3f} A. A cell with overlapping atoms still relaxes and still "
            f"returns a lattice energy and a barrier, and none of them mean anything")

    construction = content.get("construction")
    if not isinstance(construction, dict) or not construction:
        raise ArtifactError(
            "a crystal structure needs a non-empty construction record saying where it "
            "came from -- a database identifier, a prototype and lattice constant, or a "
            "relaxation it is the output of. A structure with no provenance cannot be "
            "reproduced and cannot be checked against its source")


def validate_artifact(artifact: dict[str, Any]) -> None:
    if not isinstance(artifact, dict):
        raise ArtifactError("artifact must be an object")
    if artifact.get("schema") != ARTIFACT_SCHEMA:
        raise ArtifactError(f"artifact schema must be {ARTIFACT_SCHEMA!r}")
    if artifact.get("media_type") != "application/json":
        raise ArtifactError("only canonical JSON artifacts are accepted")
    if not isinstance(artifact.get("role"), str) or not artifact["role"]:
        raise ArtifactError("artifact role must be a non-empty string")
    content = artifact.get("content")
    if not isinstance(content, dict):
        raise ArtifactError("artifact content must be an object")
    actual = content_sha256(content)
    if artifact.get("content_sha256") != actual:
        raise ArtifactError(
            f"artifact content hash mismatch: {artifact.get('content_sha256')} != {actual}"
        )
    kind = artifact.get("kind")
    if kind == GEOMETRY_KIND:
        _validate_geometry(content)
    elif kind == CRYSTAL_KIND:
        _validate_crystal(content)
    elif not isinstance(kind, str) or not kind:
        raise ArtifactError("artifact kind must be a non-empty string")


def validate_inputs(
    artifacts: list[dict[str, Any]],
    accepted_kinds: list[str],
    required_roles: dict[str, str] | None = None,
) -> None:
    if not isinstance(artifacts, list):
        raise ArtifactError("artifacts must be a list")
    seen_roles: set[str] = set()
    for artifact in artifacts:
        validate_artifact(artifact)
        if artifact["kind"] not in accepted_kinds:
            raise ArtifactError(
                f"target does not accept artifact kind {artifact['kind']!r}; "
                f"accepted kinds are {accepted_kinds}"
            )
        if artifact["role"] in seen_roles:
            raise ArtifactError(f"duplicate artifact role {artifact['role']!r}")
        seen_roles.add(artifact["role"])
    by_role = {artifact["role"]: artifact for artifact in artifacts}
    for role, kind in (required_roles or {}).items():
        if role not in by_role:
            raise ArtifactError(
                f"target requires one {kind!r} artifact with role {role!r}"
            )
        if by_role[role]["kind"] != kind:
            raise ArtifactError(
                f"artifact role {role!r} must have kind {kind!r}, not "
                f"{by_role[role]['kind']!r}"
            )


def artifact_by_role(artifacts: list[dict[str, Any]], role: str) -> dict[str, Any]:
    matches = [artifact for artifact in artifacts if artifact.get("role") == role]
    if len(matches) != 1:
        raise ArtifactError(f"expected one artifact with role {role!r}, found {len(matches)}")
    validate_artifact(matches[0])
    return matches[0]
