#!/usr/bin/env python3
"""Frozen OPTIMADE JSON -> `crystal_structure` artifacts. Offline, stdlib only, rerunnable.

This reads `library/optimade/raw/*.json` -- the verbatim provider responses frozen once by
`fetch_optimade_snapshot.py` -- and writes:

    library/optimade/crystals.json    one bundle, {"schema":..., "entries":[artifact,...]}
    library/optimade/manifest.json    counts, hashes, cubicity bands, failure taxonomy

It opens no socket, imports no third-party package, and does its own 3x3 inverse, so it
runs on the lane interpreter (`python3`) exactly as it ran here. Given the same frozen raw
files it produces byte-identical output: every ordering is an explicit sort and every
selection tie is broken on a deterministic key.

    python3 library/tools/build_optimade_artifacts.py [--target 400] [--check]

WHAT IT REFUSES, AND WHY
------------------------
`structure_features` carrying "disorder", "assemblies" or "site_attachments" is dropped
outright: a site with fractional occupancy is not a set of atomic coordinates, and writing
one as if it were produces a cell that relaxes to something and has a barrier that means
nothing. The same goes for a `species` entry that is not one element at unit concentration
-- COD carries plenty of both.

Cells over 200 sites are hard-rejected: the artifact validator's nearest-contact check is
O(N^2) over 27 periodic images, and `uma_solid_migration` builds a 2x2x2 or 3x3x3
supercell on top of whatever arrives, so a 200-site input is a 5400-atom NEB.

CUBICITY, AND THE PRIMITIVE-CELL TRAP
-------------------------------------
`uma_solid_migration` fits a Birch-Murnaghan equation of state by scaling the cell
ISOTROPICALLY. For a cubic material that is the right relaxation. For a layered one it is
not: the real cell relaxes c/a, not the volume at fixed shape, so the fitted modulus and
the lattice constant it hands the supercell are both wrong. So each entry is scored on
cubicity and the selection prefers high scores.

The naive score -- a == b == c and all angles 90 degrees, computed straight off
`lattice_vectors` -- has a trap that would have inverted the whole selection. Providers
serve PRIMITIVE cells. Rocksalt LiF arrives from Materials Project as 2 sites with
a = b = c and all three angles 60 degrees: perfectly cubic material, naive score 0.33.
Meanwhile a genuinely layered orthorhombic cell can score 1.0 on angles alone. Ranking on
the naive score alone would systematically discard the cubic rocksalts and keep the
layered phases, which is the exact opposite of the requirement.

So two numbers are recorded per entry and both are reported honestly:

  `cubicity`               the asked-for score on the cell as delivered
  `cubicity_conventional`  the same score on a cubic conventional cell, when one exists

The second comes from an explicit search: build every lattice vector with integer
coefficients in [-2, 2], group by length, and look for a mutually orthogonal equal-length
triple whose determinant is a small integer multiple of the primitive volume. That finds
the conventional cube behind an fcc or bcc primitive cell and finds nothing for a lattice
that is not cubic. Selection ranks on the max of the two; the manifest bands on the same
max and reports the naive score beside it, so a consumer that wants only literally-cubic
input cells can filter on `cubicity` and ignore the correction.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LANE = HERE.parent.parent
OPTIMADE_DIR = LANE / "library" / "optimade"
RAW_DIR = OPTIMADE_DIR / "raw"
FETCH_LOG = OPTIMADE_DIR / "fetch_log.json"
BUNDLE = OPTIMADE_DIR / "crystals.json"
MANIFEST = OPTIMADE_DIR / "manifest.json"

sys.path.insert(0, str(LANE / "src"))
from artifacts import (ARTIFACT_SCHEMA, CRYSTAL_KIND, ArtifactError,  # noqa: E402
                       make_artifact)

CONVERTER_VERSION = "1.0"
ARTIFACT_ROLE = "source_structure"

# Cells above this are refused outright; see the module docstring.
HARD_SITE_LIMIT = 200
# Above this the validator's O(N^2)x27 contact check and the engine's supercell both start
# to hurt. Kept as a soft preference in the ranking rather than a cut, so a chemistry that
# has no small cell is not silently absent.
PREFERRED_SITE_LIMIT = 60
DISORDER_FEATURES = ("disorder", "assemblies", "site_attachments")

# Elements this library will not carry, and the reason is not squeamishness. The
# high-throughput sets these providers publish are prototype sweeps: every cubic prototype
# built on every element in the table, most of them never made. A cubicity-first ranking
# pulls them straight to the top, and the first build of the Li/Na conductor bucket came
# back as NaPmS2, AcF3Li, EuF3Li, F3LiPu, NaNpO3, Ac3LiO and Dy3LiO -- every one of them
# cubic, small, ternary and alkali-bearing, and not one of them a solid electrolyte.
#
#   - radioactive and synthetic elements: nothing in an SEI, a sensing layer or a
#     photovoltaic halide is made of them
#   - noble gases: they appear only as intercalants in hypothetical sweeps
#   - the lanthanides except La and Ce: La is kept because the garnet conductors
#     (Li7La3Zr2O12) need it and Ce because CeO2 is one of the named sensing oxides;
#     the rest appear here only as prototype filler
_RADIOACTIVE = {"Tc", "Po", "At", "Rn", "Fr", "Ra", "Ac", "Th", "Pa", "U", "Np", "Pu",
                "Am", "Cm", "Bk", "Cf", "Es", "Fm", "Md", "No", "Lr", "Rf", "Db", "Sg",
                "Bh", "Hs", "Mt", "Ds", "Rg", "Cn", "Nh", "Fl", "Mc", "Lv", "Ts", "Og"}
_NOBLE = {"He", "Ne", "Ar", "Kr", "Xe"}
_OFF_SCOPE_LANTHANIDES = {"Pr", "Nd", "Pm", "Sm", "Eu", "Gd", "Tb", "Dy", "Ho", "Er",
                          "Tm", "Yb", "Lu"}
EXCLUDED_ELEMENTS = _RADIOACTIVE | _NOBLE | _OFF_SCOPE_LANTHANIDES

# Cubicity band edges, on max(cubicity, cubicity_conventional).
BANDS = (("cubic", 0.98), ("near_cubic", 0.90), ("moderate", 0.60),
         ("low", 0.30), ("anisotropic", 0.0))

# Bucket priority when one structure is returned by queries in several buckets. The
# generic binary sweep is last because it is the catch-all: SnO2 found by both the sensing
# sweep and the binary-oxide sweep is a sensing oxide, not an anonymous binary.
BUCKET_PRIORITY = ["a_li_na_conductors", "d_halide_perovskites", "c_sensing_oxides",
                   "b_sei_binaries", "e_fill"]

_A_SITE = {"Cs", "Rb", "K", "Na", "Li"}
_B_SITE = {"Pb", "Sn", "Ge", "Bi", "Sb", "Ag", "In", "Cu"}
_X_SITE = {"Cl", "Br", "I"}
# The fill pass also swept Cs/Rb/K halide ternaries that carry no named B-site cation;
# they belong with the halides rather than in a nameless residue bucket.
_A_SITE_ALL = _A_SITE | {"Cs", "Rb", "K"}


# ------------------------------------------------------------------ small linear algebra
def _det3(m):
    return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
            - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))


def _inv3(m):
    """Explicit adjugate/determinant inverse. numpy is not importable on the lane python."""
    d = _det3(m)
    if abs(d) < 1e-12:
        raise ValueError(f"singular lattice, |det| = {abs(d):.3g}")
    c = [
        [m[1][1] * m[2][2] - m[1][2] * m[2][1], m[0][2] * m[2][1] - m[0][1] * m[2][2],
         m[0][1] * m[1][2] - m[0][2] * m[1][1]],
        [m[1][2] * m[2][0] - m[1][0] * m[2][2], m[0][0] * m[2][2] - m[0][2] * m[2][0],
         m[0][2] * m[1][0] - m[0][0] * m[1][2]],
        [m[1][0] * m[2][1] - m[1][1] * m[2][0], m[0][1] * m[2][0] - m[0][0] * m[2][1],
         m[0][0] * m[1][1] - m[0][1] * m[1][0]],
    ]
    return [[c[i][j] / d for j in range(3)] for i in range(3)]


def _matmul_vec(v, m):
    """Row vector times matrix: OPTIMADE lattice_vectors are rows, so r = f . L."""
    return [sum(v[k] * m[k][j] for k in range(3)) for j in range(3)]


def _norm(v):
    return math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])


def _angle_deg(u, v):
    c = sum(a * b for a, b in zip(u, v)) / (_norm(u) * _norm(v))
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def lattice_parameters(rows):
    a, b, c = (_norm(r) for r in rows)
    alpha = _angle_deg(rows[1], rows[2])
    beta = _angle_deg(rows[0], rows[2])
    gamma = _angle_deg(rows[0], rows[1])
    return a, b, c, alpha, beta, gamma


def cubicity_score(a, b, c, alpha, beta, gamma):
    """1.0 for a cube, 0.0 for a cell that is nothing like one.

    Two independent departures, multiplied so that either one alone can kill the score:
    the spread of the three edge lengths about their mean, and the largest departure of
    any angle from 90 degrees. 45 degrees is the angle scale, not 90, so that a hexagonal
    cell (gamma = 120) lands at 0.33 rather than at 0 -- it is a real penalty and not a
    saturation that would make every non-orthogonal cell indistinguishable.
    """
    lengths = (a, b, c)
    mean = sum(lengths) / 3.0
    spread = (max(lengths) - min(lengths)) / mean if mean > 0 else 1.0
    deviation = max(abs(alpha - 90.0), abs(beta - 90.0), abs(gamma - 90.0))
    return ((1.0 - min(1.0, spread)) * (1.0 - min(1.0, deviation / 45.0)),
            spread, deviation)


def cubic_conventional(rows):
    """Search for a cubic conventional cell in the lattice this cell spans.

    Returns (edge_length, multiple_of_primitive_volume) or None. See the module docstring
    for why this exists: without it the naive score discards every fcc/bcc primitive cell,
    which is most of the cubic materials the providers serve.
    """
    v0 = abs(_det3(rows))
    if v0 < 1e-9:
        return None
    shortest = min(_norm(r) for r in rows)
    candidates = []
    for i in range(-2, 3):
        for j in range(-2, 3):
            for k in range(-2, 3):
                if (i, j, k) == (0, 0, 0):
                    continue
                v = [i * rows[0][d] + j * rows[1][d] + k * rows[2][d] for d in range(3)]
                length = _norm(v)
                # A conventional cube of an fcc/bcc/simple-cubic lattice is at most about
                # twice the primitive edge; anything longer cannot be the smallest one.
                if length <= 2.6 * shortest:
                    candidates.append((length, v))
    candidates.sort(key=lambda item: item[0])
    groups, current = [], []
    for length, v in candidates:
        if current and abs(length - current[0][0]) > 1e-3 * max(1.0, length):
            groups.append(current)
            current = []
        current.append((length, v))
    if current:
        groups.append(current)
    for group in groups:
        vectors = [v for _, v in group]
        n = len(vectors)
        if n < 3:
            continue
        for x in range(n):
            for y in range(x + 1, n):
                if abs(_angle_deg(vectors[x], vectors[y]) - 90.0) > 0.05:
                    continue
                for z in range(y + 1, n):
                    if (abs(_angle_deg(vectors[x], vectors[z]) - 90.0) > 0.05
                            or abs(_angle_deg(vectors[y], vectors[z]) - 90.0) > 0.05):
                        continue
                    volume = abs(_det3([vectors[x], vectors[y], vectors[z]]))
                    ratio = volume / v0
                    if abs(ratio - round(ratio)) < 1e-3 and 1 <= round(ratio) <= 8:
                        return group[0][0], int(round(ratio))
    return None


# ------------------------------------------------------------------------------ helpers
def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _wrap(x):
    """Into [0, 1), with the -0.0 and the 0.9999999999 cases pinned to 0.0."""
    y = x - math.floor(x)
    if y >= 1.0 - 1e-12 or y < 1e-12:
        return 0.0
    return y


def _species_are_deterministic(species, species_at_sites):
    """Every named species is exactly one element, fully occupied, and actually used."""
    by_name = {}
    for entry in species or []:
        if not isinstance(entry, dict):
            return False, "a species entry is not an object"
        name = entry.get("name")
        symbols = entry.get("chemical_symbols") or []
        concentration = entry.get("concentration") or []
        if not isinstance(name, str):
            return False, "a species entry has no name"
        if len(symbols) != 1:
            return False, f"species {name!r} mixes {len(symbols)} chemical symbols"
        if symbols[0] in ("X", "vacancy"):
            return False, f"species {name!r} is a vacancy/unknown placeholder"
        if len(concentration) != 1 or abs(float(concentration[0]) - 1.0) > 1e-6:
            return False, f"species {name!r} is partially occupied ({concentration})"
        if entry.get("attached") or entry.get("nattached"):
            return False, f"species {name!r} carries site attachments"
        by_name[name] = symbols[0]
    missing = [s for s in species_at_sites if s not in by_name]
    if missing:
        return False, f"species_at_sites names {sorted(set(missing))[:3]} with no species entry"
    return True, by_name


def _band(score):
    for name, edge in BANDS:
        if score >= edge:
            return name
    return BANDS[-1][0]


_SENSING_METALS = {"Sn", "Zn", "In", "W", "Ti", "Fe", "Ni", "Cu", "Co", "Mo", "V", "Ga",
                   "Ce"}
# The thirteen chemiresistive sensing layers named in the library brief, written in
# OPTIMADE's `chemical_formula_reduced` convention: elements alphabetical, count dropped
# when it is 1. Without this list the ranking preferred CeO, InO and Mo2O -- hypothetical
# rocksalt prototypes that are cubic and tiny and are not what anybody means by "the
# sensing oxides".
_SENSING_TARGET_FORMULAS = {"O2Sn", "OZn", "In2O3", "O3W", "O2Ti", "Fe2O3", "NiO", "CuO",
                            "Co3O4", "MoO3", "O5V2", "Ga2O3", "CeO2"}
# At most this many entries per reduced formula in the shipped bundle, and never two from
# the same provider.
FORMULA_QUOTA = 2


def _bucket_fit(bucket, construction):
    """Does this structure look like what its bucket is actually for? 1 if yes, 0 if not.

    Dominant over cubicity in the ranking. Not a filter: an entry that scores 0 is still
    eligible, it just queues behind the ones that scored 1.
    """
    elements = construction["elements"]
    if bucket == "a_li_na_conductors":
        # A binary alkali halide is a bucket-(b) material that happens to contain lithium.
        # The conductors this bucket exists for -- garnets, NASICON, argyrodites,
        # thiophosphates, anti-perovskites -- are ternary and up.
        return 1 if len(elements) >= 3 else 0
    if bucket == "b_sei_binaries":
        return 1 if len(elements) == 2 else 0
    if bucket == "c_sensing_oxides":
        return 1 if construction["chemical_formula_reduced"] in _SENSING_TARGET_FORMULAS else 0
    if bucket == "d_halide_perovskites":
        return 1 if construction["abx3_stoichiometry"] else 0
    return 0
_SEI_ELEMENTS = {"Li", "Na", "Mg", "Al", "Si", "P", "S", "F", "O", "C", "K", "Ca", "Zn",
                 "Ti", "Mn", "Fe", "Ni", "Cu"}


def _reclassify(construction):
    """Which of (a)-(d) a fill-query hit actually belongs to, from its composition."""
    elements = set(construction["elements"])
    if elements & {"Li", "Na"}:
        return ("a_li_na_conductors",
                "found only by a fill query; filed on composition (carries Li or Na, so "
                "it is a candidate alkali conductor)")
    if (len(elements) == 3 and elements & _A_SITE and elements & _B_SITE
            and elements & _X_SITE):
        return ("d_halide_perovskites",
                "found only by a fill query; filed on composition (A/B/X halide ternary)")
    if "O" in elements and elements & _SENSING_METALS:
        return ("c_sensing_oxides",
                "found only by a fill query; filed on composition (oxide of one or more "
                "chemiresistive sensing metals)")
    if elements & _A_SITE_ALL and elements & _X_SITE:
        return ("d_halide_perovskites",
                "found only by a fill query; filed on composition (alkali halide, the "
                "same ABX3-type search space)")
    if (len(elements) == 2 and elements & {"O", "F", "S"}
            and elements <= _SEI_ELEMENTS):
        return ("b_sei_binaries",
                "found only by a fill query; filed on composition (binary of "
                "SEI-forming elements)")
    return ("e_fill",
            "found only by a fill query and matching no bucket definition by composition")


# ------------------------------------------------------------------------------ converter
def convert(attributes, entry_id, query, raw_sha, raw_file):
    """One OPTIMADE entry -> a `crystal_structure` content dict, or (None, reason)."""
    features = attributes.get("structure_features") or []
    bad = [f for f in features if f in DISORDER_FEATURES]
    if bad:
        return None, f"structure_features {bad}"

    lattice = attributes.get("lattice_vectors")
    positions = attributes.get("cartesian_site_positions")
    species_at_sites = attributes.get("species_at_sites")
    if not (isinstance(lattice, list) and len(lattice) == 3
            and all(isinstance(r, list) and len(r) == 3 for r in lattice)):
        return None, "lattice_vectors is not 3x3"
    if not isinstance(species_at_sites, list) or not species_at_sites:
        return None, "species_at_sites missing or empty"
    if not isinstance(positions, list) or len(positions) != len(species_at_sites):
        return None, "cartesian_site_positions does not match species_at_sites"
    if any(v is None for row in lattice for v in row):
        return None, "lattice_vectors carries a null"
    if any(p is None or len(p) != 3 or any(v is None for v in p) for p in positions):
        return None, "a cartesian site position is null or not a 3-vector"

    nsites = len(species_at_sites)
    if nsites > HARD_SITE_LIMIT:
        return None, f"nsites={nsites} above the hard limit {HARD_SITE_LIMIT}"

    ok, mapping = _species_are_deterministic(attributes.get("species"), species_at_sites)
    if not ok:
        return None, f"non-deterministic species: {mapping}"

    off_scope = sorted(set(mapping.values()) & EXCLUDED_ELEMENTS)
    if off_scope:
        return None, (f"element outside the library's scope: {off_scope} "
                      f"(radioactive, synthetic, noble-gas, or an off-scope lanthanide)")

    rows = [[float(v) for v in r] for r in lattice]
    try:
        inverse = _inv3(rows)
    except ValueError as exc:
        return None, str(exc)

    symbols = [mapping[name] for name in species_at_sites]
    frac_raw, worst_roundtrip = [], 0.0
    for point in positions:
        cart = [float(v) for v in point]
        f = _matmul_vec(cart, inverse)
        back = _matmul_vec(f, rows)
        worst_roundtrip = max(worst_roundtrip,
                              max(abs(back[d] - cart[d]) for d in range(3)))
        frac_raw.append(f)
    if worst_roundtrip > 1e-6:
        return None, (f"fractional round-trip error {worst_roundtrip:.3g} A -- the "
                      f"inverse lattice does not reproduce the cartesian positions")
    frac = [[_wrap(v) for v in f] for f in frac_raw]

    a, b, c, alpha, beta, gamma = lattice_parameters(rows)
    score, spread, deviation = cubicity_score(a, b, c, alpha, beta, gamma)
    conv = cubic_conventional(rows)
    if conv is not None:
        score_conv = 1.0
        conv_record = {"edge_A": round(conv[0], 6), "primitive_cells_per_cube": conv[1]}
    else:
        score_conv = score
        conv_record = None
    selection_score = max(score, score_conv)

    elements = sorted(set(symbols))
    counts = {e: symbols.count(e) for e in elements}
    migrating = "Li" if "Li" in counts else ("Na" if "Na" in counts else None)

    abx3 = False
    if len(elements) == 3:
        a_el = [e for e in elements if e in _A_SITE]
        b_el = [e for e in elements if e in _B_SITE]
        x_el = [e for e in elements if e in _X_SITE]
        if len(a_el) == 1 and len(b_el) == 1 and len(x_el) == 1 and len({*a_el, *b_el}) == 2:
            n_a, n_b, n_x = counts[a_el[0]], counts[b_el[0]], counts[x_el[0]]
            abx3 = (n_a == n_b and n_x == 3 * n_a)

    formula = attributes.get("chemical_formula_reduced") or "".join(
        f"{e}{counts[e] if counts[e] > 1 else ''}" for e in elements)

    construction = {
        "method": "frozen_optimade_snapshot",
        "converter": "library/tools/build_optimade_artifacts.py",
        "converter_version": CONVERTER_VERSION,
        # `uma_solid_migration` reads construction["name"] as the material label.
        "name": f"{formula} [{query['provider']}:{entry_id}]",
        "provider": query["provider"],
        "provider_name": query["provider_name"],
        "provider_base_url": query["provider_base_url"],
        "provider_entry_id": str(entry_id),
        "chemical_formula_reduced": formula,
        "chemical_formula_descriptive": attributes.get("chemical_formula_descriptive"),
        "elements": elements,
        "element_counts": counts,
        "nsites": nsites,
        "optimade_filter": query["optimade_filter"],
        "optimade_query_label": query["label"],
        "bucket": query["bucket"],
        "retrieved_utc": query["retrieved_utc"],
        "raw_file": raw_file,
        "raw_sha256": raw_sha,
        "lattice_parameters": {
            "a_A": round(a, 6), "b_A": round(b, 6), "c_A": round(c, 6),
            "alpha_deg": round(alpha, 4), "beta_deg": round(beta, 4),
            "gamma_deg": round(gamma, 4),
            "volume_A3": round(abs(_det3(rows)), 6),
        },
        "cubicity": round(score, 6),
        "cubicity_conventional": round(score_conv, 6),
        "cubicity_selection": round(selection_score, 6),
        "cubicity_band": _band(selection_score),
        "cubic_conventional_cell": conv_record,
        "edge_length_spread": round(spread, 6),
        "max_angle_deviation_deg": round(deviation, 4),
        "frac_roundtrip_max_error_A": float(f"{worst_roundtrip:.3e}"),
        "migrating_species": migrating,
        "abx3_stoichiometry": abx3,
        "structure_features": list(features),
        "provenance_note": (
            "coordinates are the provider's own, converted to fractional by the exact "
            "inverse of the delivered lattice and wrapped into [0,1); no relaxation, no "
            "symmetrisation and no cell transformation was applied here"),
    }

    content = {
        "lattice_vectors_A": rows,
        "periodic": [True, True, True],
        "symbols": symbols,
        "positions_frac": frac,
        "formula": formula,
        "construction": construction,
    }
    if migrating is not None:
        # `uma_solid_migration` gates on `migrating_species` being a string that is present
        # in `symbols`; a structure with no alkali carries no key at all rather than an
        # empty string, so the refusal reads "names no valid migrating species" instead of
        # looking like a typo.
        content["migrating_species"] = migrating
    return content, None


# ---------------------------------------------------------------------------------- main
def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--target", type=int, default=400,
                        help="how many artifacts to ship (default 400)")
    parser.add_argument("--check", action="store_true",
                        help="rebuild and compare against the shipped bundle instead of "
                             "writing it")
    args = parser.parse_args(argv)

    log = json.loads(FETCH_LOG.read_text(encoding="utf-8"))
    queries = [q for q in log["queries"] if q.get("ok")]

    stats = {
        "raw_files_read": 0, "rows_seen": 0,
        "skipped_before_validation": [], "validation_failures": [],
        "duplicates_merged": 0,
    }
    candidates = {}          # (provider, id) -> record
    raw_hashes = {}

    for query in sorted(queries, key=lambda q: (q["bucket"], q["label"], q["provider"])):
        path = OPTIMADE_DIR / query["raw_file"]
        payload = path.read_bytes()
        digest = _sha256_bytes(payload)
        if digest != query["raw_sha256"]:
            raise SystemExit(
                f"{path.name}: sha256 {digest} does not match the fetch log's "
                f"{query['raw_sha256']}. The frozen snapshot has been edited; refusing to "
                f"build an artifact bundle whose provenance is already wrong")
        raw_hashes[query["raw_file"]] = digest
        stats["raw_files_read"] += 1
        body = json.loads(payload.decode("utf-8"))
        for row in body.get("data", []) or []:
            stats["rows_seen"] += 1
            entry_id = row.get("id")
            attributes = row.get("attributes") or {}
            key = (query["provider"], str(entry_id))
            if key in candidates:
                stats["duplicates_merged"] += 1
                seen = candidates[key]
                if query["bucket"] not in seen["buckets"]:
                    seen["buckets"].append(query["bucket"])
                if query["label"] not in seen["labels"]:
                    seen["labels"].append(query["label"])
                continue
            content, reason = convert(attributes, entry_id, query, digest,
                                      query["raw_file"])
            if content is None:
                stats["skipped_before_validation"].append({
                    "provider": query["provider"], "entry_id": str(entry_id),
                    "formula": attributes.get("chemical_formula_reduced"),
                    "nsites": attributes.get("nsites"),
                    "elements": attributes.get("elements") or [],
                    "bucket": query["bucket"], "reason": reason,
                })
                continue
            candidates[key] = {
                "key": key, "content": content,
                "buckets": [query["bucket"]], "labels": [query["label"]],
                "nsites": len(content["symbols"]),
                "score": content["construction"]["cubicity_selection"],
            }

    # ------------------------------------------------------------------- primary bucket
    for record in candidates.values():
        ordered = sorted(record["buckets"],
                         key=lambda b: BUCKET_PRIORITY.index(b)
                         if b in BUCKET_PRIORITY else 99)
        construction = record["content"]["construction"]
        primary = ordered[0]
        basis = "matched by a query in that bucket"
        if primary == "e_fill":
            # `e_fill` is not a chemistry, it is the top-up pass. A structure the fill
            # queries found and no other query did is still one of (a)-(d) by composition,
            # and filing it under "fill" would hide that. Reclassify on the elements and
            # say so; `optimade_query_labels` still names the query that found it, so the
            # fill remains auditable.
            primary, basis = _reclassify(construction)
        record["primary_bucket"] = primary
        construction["bucket"] = primary
        construction["bucket_assignment_basis"] = basis
        construction["buckets_matched"] = sorted(record["buckets"])
        construction["optimade_query_labels"] = sorted(record["labels"])

    # ----------------------------------------------------------------------- selection
    #
    # Four criteria, in this order, then a round-robin across buckets so no bucket can eat
    # the target. Every one of them was put here by a specific way the previous ordering
    # failed, and the failures are worth writing down because they all look like success
    # from the outside:
    #
    #   1. BUCKET FIT. Ranking bucket (a) on cubicity alone filled it with NaBr, LiCl and
    #      LiI -- rocksalt binaries, perfectly cubic, and not solid electrolytes; the
    #      garnets and argyrodites this bucket exists for are ternary and up and never got
    #      near the cut. Bucket (c) filled with CeO, InO and Mo2O, which are hypothetical
    #      rocksalt prototypes out of the high-throughput sets, while SnO2, WO3 and V2O5 --
    #      the named sensing layers -- sat below them. So each bucket states what it is
    #      actually looking for and that dominates the ranking.
    #   2. CUBICITY, on max(naive, conventional). See the module docstring.
    #   3. SMALLNESS, as a preference and not a cut.
    #   4. A quota per reduced formula. Without it the snapshot came back with 209 distinct
    #      formulas across 400 entries -- 14 copies of ZnO, 8 of LiCl -- which is not a
    #      400-structure library, it is a 209-structure library with padding. Two entries
    #      per formula, and the second must come from a different provider, so a repeat
    #      buys a cross-provider comparison of the same compound instead of noise.
    #   5. PROVIDER INTERLEAVING, inside the cubicity band and not across it. Alexandria
    #      publishes some millions of relaxed structures against Materials Project's
    #      hundreds of thousands, so a ranking that breaks ties alphabetically hands it the
    #      whole deep tail: bucket (a) came back 96 Alexandria and 4 Materials Project. The
    #      band comes first and the exact score still orders within it, so this buys
    #      cross-provider coverage without letting a less cubic cell overtake a more cubic
    #      one.
    band_rank = {name: index for index, (name, _) in enumerate(BANDS)}

    def _primary(record):
        construction = record["content"]["construction"]
        return (-_bucket_fit(record["primary_bucket"], construction),
                band_rank[construction["cubicity_band"]],
                0 if record["nsites"] <= PREFERRED_SITE_LIMIT else 1,
                -round(record["score"], 6),
                record["nsites"], record["key"][1])

    by_bucket, by_bucket_provider = {}, {}
    for record in candidates.values():
        by_bucket.setdefault(record["primary_bucket"], []).append(record)
        by_bucket_provider.setdefault(
            (record["primary_bucket"], record["key"][0]), []).append(record)
    for records in by_bucket_provider.values():
        records.sort(key=_primary)
        for position, record in enumerate(records):
            record["provider_seq"] = position
    for records in by_bucket.values():
        records.sort(key=lambda r: (
            _primary(r)[:3] + (r["provider_seq"],) + _primary(r)[3:] + (r["key"][0],)))

    order = [b for b in BUCKET_PRIORITY if b in by_bucket]
    cursor = {b: 0 for b in order}
    per_formula, per_formula_provider = {}, set()

    def _take(record):
        """Claim a formula slot, or refuse. Quota state is shared across all buckets."""
        formula = record["content"]["construction"]["chemical_formula_reduced"]
        provider = record["key"][0]
        if per_formula.get(formula, 0) >= FORMULA_QUOTA:
            return False
        if (formula, provider) in per_formula_provider:
            return False
        per_formula[formula] = per_formula.get(formula, 0) + 1
        per_formula_provider.add((formula, provider))
        return True

    def _release(record):
        """Give a formula slot back when the validator refuses the entry that claimed it."""
        formula = record["content"]["construction"]["chemical_formula_reduced"]
        per_formula[formula] = max(0, per_formula.get(formula, 0) - 1)
        per_formula_provider.discard((formula, record["key"][0]))

    selection, exhausted = [], False
    while len(selection) < args.target and not exhausted:
        exhausted = True
        for bucket in order:
            if len(selection) >= args.target:
                break
            while cursor[bucket] < len(by_bucket[bucket]):
                record = by_bucket[bucket][cursor[bucket]]
                cursor[bucket] += 1
                if _take(record):
                    selection.append(record)
                    exhausted = False
                    break

    # ----------------------------------------------------------------------- validation
    entries, timings = [], []
    for record in sorted(selection, key=lambda r: (r["primary_bucket"], r["key"][0],
                                                   r["key"][1])):
        started = time.perf_counter()
        try:
            artifact = make_artifact(CRYSTAL_KIND, record["content"], role=ARTIFACT_ROLE)
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            entries.append(artifact)
            timings.append({"nsites": record["nsites"], "ms": round(elapsed_ms, 3),
                            "provider": record["key"][0], "id": record["key"][1]})
        except ArtifactError as exc:
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            construction = record["content"]["construction"]
            stats["validation_failures"].append({
                "provider": record["key"][0], "entry_id": record["key"][1],
                "formula": construction["chemical_formula_reduced"],
                "elements": construction["elements"],
                "nsites": record["nsites"], "bucket": record["primary_bucket"],
                "cubicity_selection": construction["cubicity_selection"],
                "error": str(exc), "ms": round(elapsed_ms, 3),
            })
            # A rejected slot is refilled from the same bucket so the shipped count is the
            # target rather than the target minus whatever the validator ate.
            bucket = record["primary_bucket"]
            _release(record)
            while cursor[bucket] < len(by_bucket[bucket]):
                spare = by_bucket[bucket][cursor[bucket]]
                cursor[bucket] += 1
                if not _take(spare):
                    continue
                spare_started = time.perf_counter()
                try:
                    artifact = make_artifact(CRYSTAL_KIND, spare["content"],
                                             role=ARTIFACT_ROLE)
                except ArtifactError as spare_exc:
                    spare_construction = spare["content"]["construction"]
                    stats["validation_failures"].append({
                        "provider": spare["key"][0], "entry_id": spare["key"][1],
                        "formula": spare_construction["chemical_formula_reduced"],
                        "elements": spare_construction["elements"],
                        "nsites": spare["nsites"], "bucket": bucket,
                        "cubicity_selection": spare_construction["cubicity_selection"],
                        "error": str(spare_exc),
                        "ms": round((time.perf_counter() - spare_started) * 1000.0, 3),
                    })
                    continue
                entries.append(artifact)
                timings.append({
                    "nsites": spare["nsites"],
                    "ms": round((time.perf_counter() - spare_started) * 1000.0, 3),
                    "provider": spare["key"][0], "id": spare["key"][1]})
                break

    entries.sort(key=lambda a: (a["content"]["construction"]["bucket"],
                                a["content"]["construction"]["provider"],
                                a["content"]["construction"]["provider_entry_id"]))

    # Two entries must not carry the same construction record.
    construction_hashes = {}
    for artifact in entries:
        digest = _sha256_bytes(json.dumps(artifact["content"]["construction"],
                                          sort_keys=True).encode())
        if digest in construction_hashes:
            raise SystemExit(f"duplicate construction record: {construction_hashes[digest]} "
                             f"and {artifact['content']['construction']['name']}")
        construction_hashes[digest] = artifact["content"]["construction"]["name"]

    bundle = {
        "schema": ARTIFACT_SCHEMA,
        "kind": CRYSTAL_KIND,
        "source": "frozen OPTIMADE snapshot, library/optimade/raw/",
        "built_by": "library/tools/build_optimade_artifacts.py",
        "converter_version": CONVERTER_VERSION,
        "retrieved_utc": log["retrieved_utc"],
        "count": len(entries),
        "entries": entries,
    }
    bundle_bytes = (json.dumps(bundle, indent=1, sort_keys=True, ensure_ascii=True,
                               allow_nan=False) + "\n").encode("utf-8")

    manifest = build_manifest(log, entries, timings, stats, raw_hashes, bundle_bytes,
                              candidates, by_bucket)
    manifest_bytes = (json.dumps(manifest, indent=1, sort_keys=True, ensure_ascii=True,
                                 allow_nan=False) + "\n").encode("utf-8")

    if args.check:
        current = BUNDLE.read_bytes() if BUNDLE.exists() else b""
        same = current == bundle_bytes
        print(f"crystals.json reproducible: {same}")
        print(f"  rebuilt sha256 {_sha256_bytes(bundle_bytes)}")
        print(f"  shipped sha256 {_sha256_bytes(current) if current else '(absent)'}")
        return 0 if same else 1

    BUNDLE.write_bytes(bundle_bytes)
    MANIFEST.write_bytes(manifest_bytes)
    print(f"{len(entries)} artifacts -> {BUNDLE}")
    print(f"manifest -> {MANIFEST}")
    print(f"crystals.json sha256 {_sha256_bytes(bundle_bytes)}")
    return 0


def build_manifest(log, entries, timings, stats, raw_hashes, bundle_bytes,
                   candidates, by_bucket):
    def tally(key):
        out = {}
        for artifact in entries:
            out[str(artifact["content"]["construction"][key])] = out.get(
                str(artifact["content"]["construction"][key]), 0) + 1
        return dict(sorted(out.items()))

    cross = {}
    for artifact in entries:
        construction = artifact["content"]["construction"]
        cross.setdefault(construction["bucket"], {})
        cross[construction["bucket"]][construction["provider"]] = cross[
            construction["bucket"]].get(construction["provider"], 0) + 1
    cross = {k: dict(sorted(v.items())) for k, v in sorted(cross.items())}

    # Failure taxonomy: group the reasons rather than listing 900 near-identical strings,
    # but keep every example addressable by provider and id.
    def taxonomy(records, reason_key):
        groups = {}
        for record in records:
            reason = record[reason_key]
            # Collapse the variable tail of a message so the CLASS is visible: the numeric
            # separation on a contact failure, the element list on a scope skip. Ungrouped,
            # the element-scope skips alone produced 30-odd near-identical rows and buried
            # everything else. The per-group `elements` tally and the examples below carry
            # what the tail said.
            head = reason
            for marker in (" at ", " -- ", ": ["):
                head = head.split(marker)[0]
            head = head[:110]
            slot = groups.setdefault(head, {
                "count": 0, "providers": {}, "buckets": {}, "elements": {},
                "examples": []})
            slot["count"] += 1
            slot["providers"][record["provider"]] = slot["providers"].get(
                record["provider"], 0) + 1
            slot["buckets"][record["bucket"]] = slot["buckets"].get(record["bucket"], 0) + 1
            for element in record.get("elements", []) or []:
                slot["elements"][element] = slot["elements"].get(element, 0) + 1
            if len(slot["examples"]) < 6:
                slot["examples"].append({
                    "provider": record["provider"], "entry_id": record["entry_id"],
                    "formula": record.get("formula"), "nsites": record.get("nsites"),
                    "message": reason,
                })
        for slot in groups.values():
            slot["providers"] = dict(sorted(slot["providers"].items()))
            slot["buckets"] = dict(sorted(slot["buckets"].items()))
            slot["elements"] = dict(sorted(slot["elements"].items(),
                                           key=lambda kv: (-kv[1], kv[0]))[:8])
        return dict(sorted(groups.items(), key=lambda kv: -kv[1]["count"]))

    skipped = [dict(r, entry_id=r["entry_id"]) for r in stats["skipped_before_validation"]]

    buckets = sorted({t["nsites"] for t in timings})
    cost_rows = {}
    for timing in timings:
        edge = 10 * ((timing["nsites"] - 1) // 10 + 1)
        slot = cost_rows.setdefault(f"{edge - 9}-{edge}", {"n": 0, "total_ms": 0.0,
                                                           "max_ms": 0.0})
        slot["n"] += 1
        slot["total_ms"] += timing["ms"]
        slot["max_ms"] = max(slot["max_ms"], timing["ms"])
    for slot in cost_rows.values():
        slot["mean_ms"] = round(slot["total_ms"] / slot["n"], 3)
        slot["total_ms"] = round(slot["total_ms"], 3)
        slot["max_ms"] = round(slot["max_ms"], 3)
    cost_rows = dict(sorted(cost_rows.items(), key=lambda kv: int(kv[0].split("-")[0])))

    n_validated = len(entries) + len(stats["validation_failures"])
    return {
        "schema": "physroute.library.optimade.manifest.v1",
        "note": ("A frozen OPTIMADE snapshot of inorganic crystals, written as "
                 "physroute.artifact.v1 crystal_structure artifacts. Nothing here touches "
                 "the network: library/tools/fetch_optimade_snapshot.py is a one-off "
                 "provenance record and library/tools/build_optimade_artifacts.py rebuilds "
                 "crystals.json from raw/ offline."),
        "known_limitations": [
            "NOT STABILITY FILTERED. OPTIMADE standardises no formation-energy or "
            "energy-above-hull field, and this snapshot requested none of the "
            "provider-specific ones, so what is shipped is whatever the providers publish "
            "-- and Alexandria, OQMD and to a lesser extent Materials Project publish "
            "prototype sweeps as well as known phases. AlO3, CaF3, Al4O and CuF3 are in "
            "here and none of them is a compound anybody has made. They are real, "
            "relaxed, self-consistent cells with correct provenance and they are fine as "
            "input to a migration barrier; they are not evidence that the compound "
            "exists. A consumer who needs only experimentally-known phases should filter "
            "on construction.provider == 'cod', which is the only experimental source "
            "here, or re-fetch with the provider-prefixed hull fields "
            "(_mp_energy_above_hull, _alexandria_energy_above_hull, _oqmd_stability).",
            "One page per query, in each provider's own default order, so a filter that "
            "matched thousands contributed only its first 100 (10 for COD). "
            "`counts.rows_seen_in_raw` against each query's "
            "`data_returned_reported_by_provider` in fetch_log.json shows exactly where "
            "that bit.",
            "Cubicity is a cell-shape metric computed here, not a spacegroup. It does not "
            "know that a tetragonally distorted perovskite is one small strain away from "
            "cubic, and it bands such a cell as `low`.",
        ],
        "retrieved_utc": log["retrieved_utc"],
        "converter_version": CONVERTER_VERSION,
        "artifact_role": ARTIFACT_ROLE,
        "bucket_definitions": log["buckets"],
        "counts": {
            "shipped": len(entries),
            "raw_files": stats["raw_files_read"],
            "rows_seen_in_raw": stats["rows_seen"],
            "duplicate_rows_merged": stats["duplicates_merged"],
            "unique_convertible_candidates": len(candidates),
            "candidates_by_bucket": {k: len(v) for k, v in sorted(by_bucket.items())},
            "skipped_before_validation": len(skipped),
            "validated": n_validated,
            "validation_passed": len(entries),
            "validation_failed": len(stats["validation_failures"]),
            "validation_pass_rate": (round(len(entries) / n_validated, 6)
                                     if n_validated else None),
        },
        "chemical_diversity": {
            "formula_quota_per_reduced_formula": FORMULA_QUOTA,
            "distinct_reduced_formulas": len({
                a["content"]["construction"]["chemical_formula_reduced"] for a in entries}),
            "distinct_element_sets": len({
                tuple(a["content"]["construction"]["elements"]) for a in entries}),
            "by_nelements": _tally_int(
                [len(a["content"]["construction"]["elements"]) for a in entries]),
            "bucket_fit_satisfied": {
                bucket: sum(
                    1 for a in entries
                    if a["content"]["construction"]["bucket"] == bucket
                    and _bucket_fit(bucket, a["content"]["construction"]))
                for bucket in sorted({a["content"]["construction"]["bucket"]
                                      for a in entries})},
        },
        "by_bucket": tally("bucket"),
        "by_provider": tally("provider"),
        "by_bucket_and_provider": cross,
        "by_cubicity_band": tally("cubicity_band"),
        "cubicity_band_edges": {name: edge for name, edge in BANDS},
        "cubicity_distribution_naive_cell": _histogram(
            [a["content"]["construction"]["cubicity"] for a in entries]),
        "cubicity_distribution_selection": _histogram(
            [a["content"]["construction"]["cubicity_selection"] for a in entries]),
        "cubic_conventional_cell_detected": sum(
            1 for a in entries
            if a["content"]["construction"]["cubic_conventional_cell"] is not None),
        "migrating_species": tally("migrating_species"),
        "abx3_stoichiometry_true": sum(
            1 for a in entries if a["content"]["construction"]["abx3_stoichiometry"]),
        "atom_count": {
            "min": min(buckets) if buckets else None,
            "max": max(buckets) if buckets else None,
            "mean": round(sum(t["nsites"] for t in timings) / len(timings), 2)
            if timings else None,
            "over_60": sum(1 for t in timings if t["nsites"] > PREFERRED_SITE_LIMIT),
        },
        "validation_cost_vs_atom_count": {
            "note": ("wall time of artifacts.make_artifact() per structure, which is "
                     "dominated by the O(N^2) minimum-image contact scan over 27 images"),
            "total_s": round(sum(t["ms"] for t in timings) / 1000.0, 3),
            "by_atom_count_decade": cost_rows,
        },
        "failure_taxonomy": {
            "note": ("Two stages fail for different reasons. `skipped_before_validation` "
                     "never reached artifacts.make_artifact: the OPTIMADE record itself "
                     "was not a set of deterministic atomic coordinates. "
                     "`validation_failed` was refused by src/artifacts.py."),
            "skipped_before_validation": taxonomy(skipped, "reason"),
            "validation_failed": taxonomy(stats["validation_failures"], "error"),
        },
        "hashes": {
            "crystals_json_sha256": _sha256_bytes(bundle_bytes),
            "crystals_json_bytes": len(bundle_bytes),
            "raw": dict(sorted(raw_hashes.items())),
        },
        "failed_queries": [
            {"provider": q["provider"], "bucket": q["bucket"], "label": q["label"],
             "optimade_filter": q.get("optimade_filter"),
             "error": str(q.get("error"))[:200]}
            for q in log["queries"] if not q.get("ok")
        ],
    }


def _tally_int(values):
    out = {}
    for value in values:
        out[str(value)] = out.get(str(value), 0) + 1
    return dict(sorted(out.items(), key=lambda kv: int(kv[0])))


def _histogram(values, width=0.1):
    out = {}
    for value in values:
        low = min(0.9, math.floor(value / width) * width)
        out[f"{low:.1f}-{low + width:.1f}"] = out.get(f"{low:.1f}-{low + width:.1f}", 0) + 1
    return dict(sorted(out.items()))


if __name__ == "__main__":
    raise SystemExit(main())
