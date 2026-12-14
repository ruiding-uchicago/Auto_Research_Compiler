#!/usr/bin/env python3
"""Turn the frozen 2-D sources into the two bulk shelves the sheet library reads.

    data/2dmatpedia/optimade_structures.jsonl  ->  workers/_sheet_library_bulk.tsv
    data/mc2d/optimade_structures.jsonl        ->  (same file)
    data/c2db/c2db_table.tsv                   ->  workers/_sheet_library_channels.tsv

plus `workers/_sheet_library_build_manifest.json`, which records every entry the crystal
validator refuses and why, so a bad cell is refused at request time with a reason instead
of blowing up inside a solver.

WHY A SHELF AND NOT MORE SIDE FILE
----------------------------------
`_sheet_library_extra.json` is where a person writes an entry by hand and annotates it with
a citation per number. Nine thousand imported cells are not that, and putting them there
would cost every worker start the JSON parse of a 12 MB object. The shelf is the format
`_complex_library` settled on for exactly this: tab-separated, one entry per line, merged
after the side file with the same collision rule. Measured on this data the difference is
in the module docstring of `workers/_sheet_library.py`.

CODES
-----
Built-ins and hand-written entries hold sheet codes 0-26 and channel codes 0-13 and are
hash-pinned into `studies/rgo_fet_channel_selection`. The shelf allocates strictly above
them, deterministically: rows are sorted by (source, source identifier) before numbering,
so re-running this tool on the same frozen files reproduces the same code for the same
material. A collision with anything already defined is refused by the library at import.

FAMILY IS DERIVED FROM COMPOSITION, AND NEVER `carbon`
------------------------------------------------------
`uma_sheet_adsorption` publishes its calibrated absolute binding energy only when
`family == "carbon"`, because the 0.76 ratio behind it was measured on the graphene basal
plane. An all-carbon row out of a database might be graphene, or it might be a carbyne
chain or a graphyne, and no import here has been checked against that calibration. So the
classifier below can emit `carbon_allotrope` and never `carbon`, and a test asserts it.
Every other family string is descriptive only -- the engine treats them all alike.

VALLEY DEGENERACY IS NOT IN THE SOURCE
--------------------------------------
C2DB's table gives a DOS effective mass at the band edge and the point group, but the CBM
crystal coordinates -- which is what turns a point group into a valley count -- live only
on the per-material HTML pages, which weigh 3.0 MB each because the band-structure plots
are inlined as base64, do not honour a Range request (measured: `Range: bytes=0-80000`
returns 200 and the whole 3 MB), and would be 51 GB and about eight hours for the 17,001
of them. So the shelf writes the valley degeneracy as UNKNOWN, `sheet_gate_capacitance`
declares a default of 1 and raises a warning gate, and nobody guesses.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import sys
import time
from collections import Counter

LANE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(LANE, "data")
WORKERS = os.path.join(LANE, "workers")
sys.path.insert(0, WORKERS)
sys.path.insert(0, os.path.join(LANE, "src"))

# Load the pinned base WITHOUT the shelves this tool is about to write, so that a rebuild
# allocates codes above the 27 hand-written sheets and 14 hand-written channels rather than
# above whatever the last run produced. Everything from `validate_every_sheet` onwards
# re-imports with the shelves on.
os.environ["PHYSROUTE_SHEET_SHELF"] = "off"
os.environ.setdefault("PHYSROUTE_LIBRARY_MANIFEST", "off")

import _sheet_library as library                                       # noqa: E402
from artifacts import ArtifactError, CRYSTAL_KIND, make_artifact       # noqa: E402

BULK_SHELF = os.path.join(WORKERS, "_sheet_library_bulk.tsv")
CHANNEL_SHELF = os.path.join(WORKERS, "_sheet_library_channels.tsv")
BUILD_MANIFEST = os.path.join(WORKERS, "_sheet_library_build_manifest.json")

SHEET_FIELDS = ("code", "name", "family", "formula", "reduced", "natoms", "source",
                "source_id", "space_group", "band_gap_eV", "lattice", "symbols",
                "positions")
CHANNEL_FIELDS = ("code", "name", "band", "effective_mass_m_e", "mass_edge",
                  "valley_degeneracy", "gap_pbe_eV", "gap_hse_eV", "gap_gw_eV",
                  "efermi_vacuum_eV", "work_function_eV", "point_group",
                  "layer_group_number", "space_group_number", "magnetic_state",
                  "dynamically_stable", "c2db_uid")

# ---------------------------------------------------------------------------- family
_D_BLOCK = frozenset(
    "Sc Ti V Cr Mn Fe Co Ni Cu Zn Y Zr Nb Mo Tc Ru Rh Pd Ag Cd "
    "Hf Ta W Re Os Ir Pt Au Hg".split())
_CHALCOGEN = frozenset(("S", "Se", "Te"))
_HALOGEN = frozenset(("F", "Cl", "Br", "I"))
_PNICTOGEN = frozenset(("P", "As", "Sb", "Bi"))


def classify(symbols: list[str]) -> str:
    """A composition-only family label. Descriptive, deterministic, never `carbon`."""
    counts = Counter(symbols)
    elements = frozenset(counts)
    if elements == {"C"}:
        return "carbon_allotrope"
    if len(elements) == 2:
        metals = [e for e in elements if e in _D_BLOCK]
        chalcogens = [e for e in elements if e in _CHALCOGEN]
        if (len(metals) == 1 and len(chalcogens) == 1
                and counts[chalcogens[0]] == 2 * counts[metals[0]]):
            return "tmd"
    if len(elements) == 1:
        return "pnictogen" if elements <= _PNICTOGEN else "elemental"
    if "O" in elements:
        return "oxide"
    if elements & _HALOGEN:
        return "halide"
    if elements & _CHALCOGEN:
        return "chalcogenide"
    if "N" in elements:
        return "nitride"
    if elements & _PNICTOGEN:
        return "pnictide"
    return "imported"


def formula_of(symbols: list[str]) -> str:
    counts = Counter(symbols)
    return "".join(f"{element}{counts[element]}" for element in sorted(counts))


def reduced_of(symbols: list[str]) -> str:
    """The composition key a person's spelling of a formula can be matched against.

    Nobody types `Cr2I6` or `Nb1Se2`; they type CrI3 and NbSe2. A cell formula carries the
    number of formula units in the cell, which is real information and stays in `formula`,
    but it makes the library unsearchable by the names its users actually know. So the
    reduced composition is written alongside it, alphabetical with explicit counts so that
    it is unambiguous to parse back, and `_sheet_library.find` reduces the query the same
    way before comparing. Order and multiplicity then stop mattering: CrI3, I3Cr and Cr2I6
    all land on `Cr1I3`.
    """
    counts = Counter(symbols)
    divisor = 0
    for value in counts.values():
        divisor = math.gcd(divisor, value)
    divisor = divisor or 1
    return "".join(f"{element}{counts[element] // divisor}" for element in sorted(counts))


# ------------------------------------------------------------------------- geometry
def _invert(matrix: list[list[float]]) -> list[list[float]] | None:
    (a, b, c), (d, e, f), (g, h, i) = matrix
    det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    if abs(det) < 1e-9:
        return None
    return [[(e * i - f * h) / det, (c * h - b * i) / det, (b * f - c * e) / det],
            [(f * g - d * i) / det, (a * i - c * g) / det, (c * d - a * f) / det],
            [(d * h - e * g) / det, (b * g - a * h) / det, (a * e - b * d) / det]]


class Rejected(Exception):
    """A source row that cannot become a sheet, with the reason as its message."""

    def __init__(self, reason: str, detail: str = ""):
        super().__init__(reason)
        self.reason = reason
        self.detail = detail


def _align_to_z(lattice: list[list[float]], cartesian: list[list[float]]):
    """Rotate the cell so the sheet plane is the xy plane and a3 is mostly z.

    Databases do not agree about orientation. 2DMatPedia mostly writes a3 = (0, 0, c) but
    229 of its rows carry a tilted third vector like (1.52, -1.41, 24.34), and a naive
    importer either refuses those or, worse, drops the in-plane part of a3 and shears every
    atom sideways by up to 1.5 A while reporting success. Rotating a1 x a2 onto z first
    makes the tilt a property of a3 alone, which the fractional unwrap below then handles
    exactly. A rigid rotation changes no distance and no angle, so nothing about the
    structure is altered by it.
    """
    a1, a2 = lattice[0], lattice[1]
    normal = [a1[1] * a2[2] - a1[2] * a2[1],
              a1[2] * a2[0] - a1[0] * a2[2],
              a1[0] * a2[1] - a1[1] * a2[0]]
    length = math.sqrt(sum(v * v for v in normal))
    if length < 1e-9:
        raise Rejected("degenerate_in_plane_cell", "a1 and a2 are parallel")
    normal = [v / length for v in normal]
    cosine = max(-1.0, min(1.0, normal[2]))
    if cosine > 1.0 - 1e-12:                                  # already aligned
        return [list(row) for row in lattice], [list(p) for p in cartesian]
    if cosine < -1.0 + 1e-12:                                 # anti-aligned: flip about x
        rotation = [[1.0, 0.0, 0.0], [0.0, -1.0, 0.0], [0.0, 0.0, -1.0]]
    else:
        # Rodrigues, rotating `normal` onto +z about their cross product.
        axis = [normal[1], -normal[0], 0.0]                   # normal x z
        norm = math.sqrt(sum(v * v for v in axis))
        axis = [v / norm for v in axis]
        sine = norm
        x, y, z = axis
        one = 1.0 - cosine
        rotation = [
            [cosine + x * x * one, x * y * one - z * sine, x * z * one + y * sine],
            [y * x * one + z * sine, cosine + y * y * one, y * z * one - x * sine],
            [z * x * one - y * sine, z * y * one + x * sine, cosine + z * z * one],
        ]

    def turn(vector):
        return [sum(rotation[j][k] * vector[k] for k in range(3)) for j in range(3)]

    return [turn(row) for row in lattice], [turn(point) for point in cartesian]


def _unwrap(fractions: list[float]) -> list[float]:
    """Shift a periodic coordinate so the slab is contiguous rather than split at the seam.

    The commonest thing wrong with a raw database cell here, and the one that cost 1,238
    entries before it was handled: a monolayer 3 A thick, written with half its atoms near
    f3 = 0.02 and half near f3 = 0.98. Measured from the cell mid-plane those atoms look
    12 A apart and the sheet looks thicker than its own vacuum, when in fact they are 0.5 A
    apart across the periodic boundary. Cutting the circle at its LARGEST gap puts the slab
    back together, and for a genuinely thick cell the largest gap is small and the entry is
    correctly refused further down.
    """
    wrapped = sorted((f % 1.0) for f in fractions)
    if len(wrapped) == 1:
        return [0.0 for _ in fractions]
    gaps = [(wrapped[i + 1] - wrapped[i], i + 1) for i in range(len(wrapped) - 1)]
    gaps.append((1.0 - wrapped[-1] + wrapped[0], 0))
    origin = wrapped[max(gaps)[1]]
    return [((f % 1.0) - origin) % 1.0 for f in fractions]


def normalise(lattice: list[list[float]], cartesian: list[list[float]],
              symbols: list[str]) -> tuple[list[list[float]], list[list[float]]]:
    """Re-express a database cell at this library's 24 A out-of-plane length.

    The same transformation `tools/sheet_entry.py` applies to a hand-imported structure,
    for the same reason: every entry has to present the same vacuum to the potential, or a
    binding energy becomes a function of which database row the sheet came from. In-plane
    vectors are kept as they are -- there is no measured lattice constant to rescale onto,
    which is exactly why `a_experiment` stays None for everything here.
    """
    if len(symbols) != len(cartesian):
        raise Rejected("site_count_mismatch",
                       f"{len(symbols)} species against {len(cartesian)} positions")
    if not symbols:
        raise Rejected("no_atoms", "the record carries an empty site list")
    for row in lattice:
        if len(row) != 3 or any(not math.isfinite(v) for v in row):
            raise Rejected("non_finite_lattice", f"{row}")
    for point in cartesian:
        if len(point) != 3 or any(not math.isfinite(v) for v in point):
            raise Rejected("non_finite_position", f"{point}")
    if _invert([list(row) for row in lattice]) is None:
        raise Rejected("degenerate_cell",
                       "the three lattice vectors are coplanar; there is no cell to invert")

    lattice, cartesian = _align_to_z(lattice, cartesian)
    inverse = _invert(lattice)
    if inverse is None:
        raise Rejected("degenerate_cell", "the rotated cell is singular")
    fractional = [[sum(point[k] * inverse[k][j] for k in range(3)) for j in range(3)]
                  for point in cartesian]
    unwrapped = _unwrap([f[2] for f in fractional])
    cartesian = [[sum(f[k] * lattice[k][j] for k in range(2)) + z * lattice[2][j]
                  for j in range(3)]
                 for f, z in zip(fractional, unwrapped)]

    heights = [point[2] for point in cartesian]
    thickness = max(heights) - min(heights)
    if thickness >= library.VACUUM_ANGSTROM:
        raise Rejected("thicker_than_the_24_A_cell",
                       f"the slab spans {thickness:.1f} A, which does not fit in this "
                       f"library's {library.VACUUM_ANGSTROM} A out-of-plane cell")
    new_lattice = [[lattice[0][0], lattice[0][1], 0.0],
                   [lattice[1][0], lattice[1][1], 0.0],
                   [0.0, 0.0, library.VACUUM_ANGSTROM]]
    determinant = (new_lattice[0][0] * new_lattice[1][1]
                   - new_lattice[0][1] * new_lattice[1][0])
    if abs(determinant) < 1e-9:
        raise Rejected("degenerate_in_plane_cell",
                       f"a1 = {lattice[0]}, a2 = {lattice[1]} span no area")
    middle = 0.5 * (max(heights) + min(heights))
    half = library.VACUUM_ANGSTROM / 2.0
    positions = []
    for point in cartesian:
        # In plane, solve the 2x2 in the NEW basis: a3 may have carried an in-plane part,
        # so the atom's x and y are not the old f1, f2.
        f1 = (point[0] * new_lattice[1][1] - point[1] * new_lattice[1][0]) / determinant
        f2 = (new_lattice[0][0] * point[1] - new_lattice[0][1] * point[0]) / determinant
        # Out of plane, the cartesian offset from the slab's own centre, so the buckling
        # survives the change of c and the sheet sits in the middle of the vacuum.
        positions.append([f1 % 1.0, f2 % 1.0,
                          (half + point[2] - middle) / library.VACUUM_ANGSTROM])
    return new_lattice, positions


def fingerprint(symbols: list[str], lattice: list[list[float]],
                positions: list[list[float]]) -> str:
    """A duplicate is the same composition in the same cell with the same sites.

    Composition and cell alone over-merge -- polymorphs of one formula at one lattice
    constant are different materials -- so the sorted fractional sites go in too. The
    tolerance was chosen by measuring it, because the two databases relaxed the same
    experimental parents with different codes and agree to about 0.05 A, not to machine
    precision. Matching cell lengths at 0.01 A finds 5 duplicates, at 0.1 A finds 41, at
    1 A finds 84 and has started merging things that are not the same material. 0.1 A on
    the cell and 0.01 on a fractional site is the setting here, and it errs towards keeping
    a near-duplicate rather than losing a material -- which is the right direction for a
    library whose whole purpose is that a name is on the shelf when you look for it.
    """
    a1 = math.hypot(lattice[0][0], lattice[0][1])
    a2 = math.hypot(lattice[1][0], lattice[1][1])
    cosine = ((lattice[0][0] * lattice[1][0] + lattice[0][1] * lattice[1][1])
              / max(a1 * a2, 1e-12))
    sites = sorted(f"{s}:{p[0] % 1.0:.2f},{p[1] % 1.0:.2f},{p[2]:.2f}"
                   for s, p in zip(symbols, positions))
    key = f"{formula_of(symbols)}|{a1:.1f}|{a2:.1f}|{cosine:.2f}|" + "|".join(sites)
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:20]


# ------------------------------------------------------------------------- sources
def _read_jsonl(path: str) -> list[dict]:
    with open(path, "r", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def _manifest(source: str) -> dict:
    path = os.path.join(DATA, source, "manifest.json")
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def collect_sheets() -> tuple[list[dict], dict]:
    """Every structure from both OPTIMADE feeds, normalised, deduplicated, in code order."""
    already = set()
    for entry in library.SHEETS.values():
        provenance = ((entry.get("construction") or {}).get("provenance") or {})
        if provenance.get("material_id"):
            already.add((provenance.get("database", "2DMatPedia"),
                         provenance["material_id"]))

    rejected: list[dict] = []
    seen: dict[str, str] = {}
    rows: list[dict] = []
    counts = {"read": Counter(), "kept": Counter(), "duplicate": Counter(),
              "already_hand_imported": Counter()}

    for source, filename, gap_key, group_key in (
            ("2dmatpedia", "optimade_structures.jsonl", "_twodmatpedia_band_gap", None),
            ("mc2d", "optimade_structures.jsonl", "_mcloud_band_gap",
             "space_group_symbol_hermann_mauguin")):
        records = _read_jsonl(os.path.join(DATA, source, filename))
        counts["read"][source] = len(records)
        database = {"2dmatpedia": "2DMatPedia", "mc2d": "MC2D"}[source]
        for record in sorted(records, key=lambda r: str(r.get("id"))):
            identifier = str(record.get("id"))
            if (database, identifier) in already:
                counts["already_hand_imported"][source] += 1
                continue
            symbols = list(record.get("species_at_sites") or [])
            try:
                lattice, positions = normalise(
                    [list(row) for row in (record.get("lattice_vectors") or [[], [], []])],
                    [list(p) for p in (record.get("cartesian_site_positions") or [])],
                    symbols)
            except Rejected as rejection:
                rejected.append({"source": source, "source_id": identifier,
                                 "stage": "normalise", "reason": rejection.reason,
                                 "detail": rejection.detail})
                continue
            print_key = fingerprint(symbols, lattice, positions)
            if print_key in seen:
                counts["duplicate"][source] += 1
                rejected.append({"source": source, "source_id": identifier,
                                 "stage": "deduplicate", "reason": "duplicate_structure",
                                 "detail": f"same cell and sites as {seen[print_key]}"})
                continue
            seen[print_key] = f"{source}:{identifier}"
            gap = record.get(gap_key)
            rows.append({
                "name": f"{formula_of(symbols)} ({identifier})",
                "family": classify(symbols),
                "formula": formula_of(symbols),
                "reduced": reduced_of(symbols),
                "natoms": len(symbols),
                "source": database,
                "source_id": identifier,
                "space_group": (record.get(group_key) or "") if group_key else "",
                "band_gap_eV": gap,
                "lattice": lattice,
                "symbols": symbols,
                "positions": positions,
            })
            counts["kept"][source] += 1

    rows.sort(key=lambda r: (r["source"], r["source_id"]))
    start = max(library.SHEETS) + 1
    for offset, row in enumerate(rows):
        row["code"] = start + offset
    return rows, {"counts": counts, "rejected": rejected, "first_code": start}


# ------------------------------------------------------------------------- channels
def _number(text: str):
    """A finite float, or None.

    `inf` is a value C2DB actually renders -- 262 of the 34,002 effective-mass cells in
    the frozen table say exactly that, and it is what its parabolic fit returns for a band
    flat enough that the curvature underflows. It is a statement that the fit did not
    converge, not a measurement of an infinite mass, so it is None here and the entry falls
    through to the other band edge or out of the channel table with that reason recorded.
    """
    text = (text or "").strip()
    if not text or text in ("-", "None"):
        return None
    try:
        value = float(text)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def collect_channels() -> tuple[list[dict], dict]:
    """Every C2DB row that carries a band parameter this engine can charge.

    Three outcomes, and the counts of all three are reported rather than only the first:

      parabolic  a DOS effective mass exists at the conduction-band minimum, or failing
                 that at the valence-band maximum -- a p-type channel is still a channel
                 and the quantum capacitance has the same closed form. Which edge it came
                 from is written on the entry.
      metallic   the PBE gap is zero. C2DB computes no effective mass for these and none is
                 needed: the quantum term drops out. Excluding them would have thrown away
                 every metallic 2-D channel, which is a real and popular class.
      skipped    no band parameter at all. Two populations, counted separately in the
                 manifest: 8,206 rows of the 17,001 carry no gap, no mass and no Fermi
                 level, because C2DB holds the structure and has not run the property
                 workflow on it; and a smaller set has a gap but no mass at either edge.
                 Neither is something a quantum capacitance can be computed from.

    No filter on the value of m*. A mass of 0.001 and a mass of 40 are both data and both
    ship; the engine's own `the_quantum_term_is_physically_sized` gate is what says when
    one of them is not describing a monolayer band edge, and it says it per request rather
    than by deleting the row here.
    """
    path = os.path.join(DATA, "c2db", "c2db_table.tsv")
    with open(path, "r", encoding="utf-8") as handle:
        header = handle.readline().rstrip("\n").split("\t")
        table = [line.rstrip("\n").split("\t") for line in handle if line.strip()]
    index = {name: position for position, name in enumerate(header)}

    rows: list[dict] = []
    skipped: list[dict] = []
    counts = Counter()
    for cells in table:
        get = lambda key: cells[index[key]] if key in index else ""    # noqa: E731
        uid = get("uid").strip()
        gap = _number(get("gap"))
        mass_cbm, mass_vbm = _number(get("emass_cbm")), _number(get("emass_vbm"))
        efermi = _number(get("efermi"))
        counts["rows"] += 1

        band, mass, edge = None, None, ""
        if gap is not None and gap <= 0.0:
            band = "metallic"
        elif mass_cbm is not None and mass_cbm > 0.0:
            band, mass, edge = "parabolic", mass_cbm, "conduction band minimum"
        elif mass_vbm is not None and mass_vbm > 0.0:
            band, mass, edge = "parabolic", mass_vbm, "valence band maximum"
        else:
            reason = ("no_properties_computed" if not get("gap").strip()
                      else "gapped_but_no_effective_mass_at_either_edge")
            counts[reason] += 1
            skipped.append({"c2db_uid": uid, "formula": get("formula"), "reason": reason,
                            "detail": f"gap {get('gap')!r}, emass_cbm {get('emass_cbm')!r}, "
                                      f"emass_vbm {get('emass_vbm')!r}"})
            continue
        counts[band] += 1

        # A work function is minus the Fermi level referred to the vacuum, and it is only
        # a work function when there is no gap. For a semiconductor the Fermi level sits
        # in the gap wherever the doping puts it, so the same arithmetic would produce a
        # number that means nothing. It is left empty there on purpose.
        work_function = (-efermi if (band == "metallic" and efermi is not None) else None)
        rows.append({
            "name": f"{get('formula')} ({uid})",
            "band": band,
            "effective_mass_m_e": mass,
            "mass_edge": edge,
            "valley_degeneracy": None,          # not derivable from this source; see above
            "gap_pbe_eV": gap,
            "gap_hse_eV": _number(get("gap_hse")),
            "gap_gw_eV": _number(get("gap_gw")),
            "efermi_vacuum_eV": efermi,
            "work_function_eV": work_function,
            "point_group": get("pointgroup").strip(),
            "layer_group_number": get("lgnum").strip(),
            "space_group_number": get("number").strip(),
            "magnetic_state": get("magstate").strip(),
            "dynamically_stable": get("dyn_stab").strip(),
            "c2db_uid": uid,
        })

    rows.sort(key=lambda r: r["c2db_uid"])
    start = max(library.CHANNELS) + 1
    for offset, row in enumerate(rows):
        row["code"] = start + offset
    return rows, {"counts": dict(counts), "skipped": skipped, "first_code": start}


# --------------------------------------------------------------------------- writing
def _floats(values, digits: int = 6) -> str:
    return ";".join(",".join(f"{v:.{digits}f}" for v in row) for row in values)


def write_sheet_shelf(rows: list[dict]) -> str:
    lines = ["\t".join(SHEET_FIELDS)]
    for row in rows:
        lines.append("\t".join([
            str(row["code"]), row["name"], row["family"], row["formula"], row["reduced"],
            str(row["natoms"]), row["source"], row["source_id"], row["space_group"],
            "" if row["band_gap_eV"] is None else f"{float(row['band_gap_eV']):.6g}",
            _floats(row["lattice"]), ",".join(row["symbols"]), _floats(row["positions"]),
        ]))
    text = "\n".join(lines) + "\n"
    with open(BULK_SHELF, "w", encoding="utf-8") as handle:
        handle.write(text)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write_channel_shelf(rows: list[dict]) -> str:
    lines = ["\t".join(CHANNEL_FIELDS)]
    for row in rows:
        def show(key, fmt="{:.6g}"):
            value = row[key]
            return "" if value is None else fmt.format(value)
        lines.append("\t".join([
            str(row["code"]), row["name"], row["band"], show("effective_mass_m_e"),
            row["mass_edge"], show("valley_degeneracy", "{:d}"), show("gap_pbe_eV"),
            show("gap_hse_eV"), show("gap_gw_eV"), show("efermi_vacuum_eV"),
            show("work_function_eV"), row["point_group"], row["layer_group_number"],
            row["space_group_number"], row["magnetic_state"], row["dynamically_stable"],
            row["c2db_uid"],
        ]))
    text = "\n".join(lines) + "\n"
    with open(CHANNEL_SHELF, "w", encoding="utf-8") as handle:
        handle.write(text)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ------------------------------------------------------------------------ validation
def validate_every_sheet(codes: list[int] | None = None) -> dict:
    """Push the whole merged sheet table through `src/artifacts.py::_validate_crystal`.

    This is the expensive one -- an O(N^2) minimum-image contact scan over 27 images per
    cell -- and it runs here, once, at build time, rather than on every request. What it
    finds is written into the build manifest so that a request for a bad code is refused
    with the recorded reason.
    """
    import importlib
    os.environ.pop("PHYSROUTE_SHEET_SHELF", None)      # now read what was just written
    os.environ["PHYSROUTE_LIBRARY_MANIFEST"] = "off"   # ... and not the stale verdicts
    importlib.reload(library)
    failures: list[dict] = []
    started = time.time()
    codes = sorted(library.SHEETS) if codes is None else codes
    for position, code in enumerate(codes):
        try:
            make_artifact(CRYSTAL_KIND, library.crystal_content(code), role="sheet")
        except ArtifactError as error:
            failures.append({"code": code, "name": library.SHEETS[code]["name"],
                             "reason": _taxon(str(error)), "detail": str(error)[:400]})
        except Exception as error:                                  # noqa: BLE001
            failures.append({"code": code, "name": library.SHEETS[code].get("name", "?"),
                             "reason": "unexpected_error",
                             "detail": f"{type(error).__name__}: {error}"[:400]})
        if position % 500 == 0:
            print(f"    validated {position}/{len(codes)}  "
                  f"{len(failures)} failing", flush=True)
    elapsed = time.time() - started
    return {"checked": len(codes), "failed": len(failures),
            "seconds": round(elapsed, 1),
            "seconds_per_cell": round(elapsed / max(len(codes), 1), 4),
            "by_reason": dict(Counter(f["reason"] for f in failures)),
            "failures": failures}


def _taxon(message: str) -> str:
    """One bucket per distinct defect the validator can report."""
    if "closest contact" in message:
        return "overlapping_atoms"
    if "degenerate" in message:
        return "degenerate_cell"
    if "outside [-1, 2]" in message:
        return "coordinates_are_not_fractional"
    if "construction record" in message:
        return "no_provenance"
    if "one entry per symbol" in message or "non-empty" in message:
        return "malformed_site_list"
    if "finite" in message:
        return "non_finite_number"
    return "other"


# ------------------------------------------------------------------------------ main
def main() -> None:
    print("sheets")
    sheets, sheet_report = collect_sheets()
    sheet_digest = write_sheet_shelf(sheets)
    print(f"  {len(sheets)} rows -> {os.path.relpath(BULK_SHELF, LANE)}  "
          f"{os.path.getsize(BULK_SHELF) / 1e6:.1f} MB  sha256 {sheet_digest[:16]}")

    print("channels")
    channels, channel_report = collect_channels()
    channel_digest = write_channel_shelf(channels)
    print(f"  {len(channels)} rows -> {os.path.relpath(CHANNEL_SHELF, LANE)}  "
          f"{os.path.getsize(CHANNEL_SHELF) / 1e6:.1f} MB  sha256 {channel_digest[:16]}")

    print("validating every sheet through src/artifacts.py::_validate_crystal")
    validation = validate_every_sheet()
    print(f"  {validation['checked'] - validation['failed']}/{validation['checked']} pass "
          f"in {validation['seconds']}s ({validation['seconds_per_cell']}s/cell); "
          f"failures by reason {validation['by_reason']}")

    manifest = {
        "generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "tool": "tools/build_sheet_shelf.py",
        "sources": {name: _manifest(name) for name in ("2dmatpedia", "mc2d", "c2db")},
        "sheet_shelf": {"file": os.path.relpath(BULK_SHELF, LANE),
                        "sha256": sheet_digest, "rows": len(sheets),
                        "first_code": sheet_report["first_code"],
                        "read": dict(sheet_report["counts"]["read"]),
                        "kept": dict(sheet_report["counts"]["kept"]),
                        "duplicates": dict(sheet_report["counts"]["duplicate"]),
                        "already_hand_imported":
                            dict(sheet_report["counts"]["already_hand_imported"]),
                        "rejected_by_reason":
                            dict(Counter(r["reason"] for r in sheet_report["rejected"])),
                        "rejected": sheet_report["rejected"][:500],
                        "families": dict(Counter(r["family"] for r in sheets))},
        "channel_shelf": {"file": os.path.relpath(CHANNEL_SHELF, LANE),
                          "sha256": channel_digest, "rows": len(channels),
                          "first_code": channel_report["first_code"],
                          "counts": channel_report["counts"],
                          "valley_degeneracy": "unknown for every row; see the docstring",
                          "skipped_examples": channel_report["skipped"][:200]},
        "crystal_validation": validation,
        # The codes a request must be refused for, with the reason, so that nothing has to
        # rerun the O(N^2) scan to find out.
        "sheet_failures": {str(f["code"]): {"reason": f["reason"], "detail": f["detail"]}
                           for f in validation["failures"]},
    }
    with open(BUILD_MANIFEST, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=1, sort_keys=True)
        handle.write("\n")
    print(f"  manifest -> {os.path.relpath(BUILD_MANIFEST, LANE)}")


if __name__ == "__main__":
    main()
