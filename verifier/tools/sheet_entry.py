#!/usr/bin/env python3
"""Build a two-dimensional sheet entry: decorate it, defect it, import it, or prototype it.

RUN THIS WITH A RICHER INTERPRETER THAN THE ENGINE'S
----------------------------------------------------
    $PHYSROUTE_UMA_PYTHON tools/sheet_entry.py --base graphene \
        --decorate epoxide --coverage 0.125 --seed 7

Same arrangement as `tools/raspa_framework_entry.py`, and for the same reason: the workers
that consume this library have to stay stdlib-only, because they run on three different
interpreters with no shared site-packages. So structure BUILDING lives here, offline, run
once per entry, and the workers only ever read the data it writes.

WHY A GENERATOR AND NOT A DOWNLOAD
----------------------------------
Reduced graphene oxide is the material this lane's sensor studies are actually about, and
no database has it -- because it is not a compound. It is graphene carrying a stochastic
distribution of oxygen groups at 10-30 % coverage, plus whatever vacancies and Stone-Wales
pairs the reduction left behind. A structure for it has to be SAMPLED, and a sampled
structure is only science if it is reproducible, so every cell this tool emits carries the
decoration, the coverage, the seed and the placement rule in its `construction` record.
Same seed, same cell; different seed, a different draw from the same ensemble.

FOUR MODES
----------
  --decorate epoxide|hydroxyl|carboxyl   put oxygen groups on a base sheet at a coverage
  --defect stone-wales|monovacancy|chalcogen-vacancy
                                         make one defect in a base sheet
  --import-2dmatpedia 2dm-NNNN           lift a pristine structure out of the frozen
                                         2DMatPedia subset in data/2dmatpedia/
  --prototype NAME                       build a published prototype geometrically, for the
                                         materials 2DMatPedia does not have because they
                                         have no layered bulk parent: the Ti3C2 MXenes, C2N
                                         and graphdiyne

WHERE THE GUEST LANDS, AND WHY THAT DECIDES THE CELL
-----------------------------------------------------
`uma_sheet_adsorption` drops its guest at a FIXED point, (L/2, L/2) with L the shorter
in-plane cell vector. For a randomly decorated cell that is fine and is in fact the point --
the guest lands wherever the ensemble put it. For a SINGLE defect it is not: a monovacancy
at a random corner of the cell is a run on pristine graphene with extra atoms. So the
single-defect and edge modes translate the finished cell so that the defect sits under the
drop point, and say so in the construction record.

The same fixed geometry sets the cell SIZE. That engine refuses a guest with less than 5 A
of clear space from its own periodic image, measured against the guest's real in-plane
extent, and benzene spans 4.96 A -- so a cell shorter than about 10 A cannot be used with
the aromatics this lane screens, whatever else is right about it. The carbon cells below are
6x6 (14.77 A), which is the smallest hexagonal graphene supercell that both clears that gate
comfortably and divides exactly into 1/8 and 1/4 monolayer coverages.

And it sets which FACE the oxygen should go on, which is `--face`. That engine measures its
adsorption height from the single topmost atom of the slab, and cross-checks its rigid scan
against a free relaxation from 4.5 A. Both of those assume a FLAT sheet. Put oxygen on the
face the guest approaches from and the surface has valleys: measured here on a both-faces
1/8 ML cell, benzene relaxes to 1.86 A above the highest oxygen while the rigid scan sits at
2.93 A, the two disagree, and the engine returns `inconclusive` -- correctly, because its
recipe does not describe that surface. `--face bottom` puts the groups on the far side and
leaves a clean, gently dimpled sp2 face, which is both what the recipe needs and what a
supported rGO channel on a gate oxide actually presents to the water.

CONTACTS ARE CHECKED HERE, NOT DISCOVERED LATER
------------------------------------------------
Every cell is run through `src/artifacts.py`'s `_validate_crystal` before it is written --
the same validator the consuming engine runs on intake, including the minimum-image
contact floor over the 27 neighbouring images. A structure that does not pass is not
emitted. Placement itself is rejection-sampled against a minimum group-to-group separation,
because two epoxides on adjacent C-C bonds put their oxygens 2.1 A apart, which is not a
coverage, it is a peroxide.

RELAXATION
----------
On by default for the built modes, off for `--import-2dmatpedia` (those cells are already
DFT-relaxed). It uses UMA's `omat` head -- the inorganic-materials task, which is the head
`uma_sheet_adsorption` already trusts for in-plane lattice constants and which is measured
excellent at them (graphene +0.37 %, MoS2 +0.17 %). The cell is held fixed and the atoms
relax; nothing about the adsorption recipe downstream is touched by this, and the residual
force is written into the construction record.

An unrelaxed Stone-Wales defect is the case that makes this non-optional in practice: a
90-degree bond rotation leaves four bonds stretched past 1.8 A, and while that passes a
contact floor it is not a structure anybody should screen on.

USAGE
-----
    # the flagship: 1/8 monolayer basal epoxide on a 6x6 graphene cell, seed 7
    python tools/sheet_entry.py --base graphene --decorate epoxide --coverage 0.125 --seed 7

    # write it into the library and drop the artifact next to it
    python tools/sheet_entry.py --base graphene --decorate epoxide --coverage 0.125 \
        --seed 7 --write --artifact-dir data/sheets

    # the same draw with the oxygen on the far side, which is the one the adsorption
    # engine's flat-sheet height convention can actually score
    python tools/sheet_entry.py --base graphene --decorate epoxide --coverage 0.125 \
        --seed 7 --face bottom --write

    # a sulfur vacancy in MoS2 -- the functionalisation site in thiol-decorated sensors
    python tools/sheet_entry.py --base mos2-1h --defect chalcogen-vacancy --supercell 4 \
        --seed 1 --write
"""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
from pathlib import Path

LANE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LANE / "workers"))
sys.path.insert(0, str(LANE / "src"))

import _sheet_library as library                                          # noqa: E402
from artifacts import CRYSTAL_KIND, make_artifact                         # noqa: E402

SUBSET = LANE / "data" / "2dmatpedia" / "subset.json"

# ------------------------------------------------------------------- bond geometry
#
# One place for every length this tool builds with, each with the source it came from.
# Nothing below invents a distance.
GEOMETRY = {
    "C-C_graphene": (1.4210, "a/sqrt(3) with a = 2.4612 A, graphite's measured in-plane "
                             "lattice constant"),
    "C-O_epoxide": (1.44, "epoxide C-O on graphene; Boukhvalov & Katsnelson, "
                          "J. Am. Chem. Soc. 130 (2008) 10697"),
    "C-O_hydroxyl": (1.48, "basal hydroxyl C-O on graphene; Boukhvalov & Katsnelson, "
                           "J. Am. Chem. Soc. 130 (2008) 10697"),
    "O-H": (0.98, "hydroxyl O-H, the standard covalent value"),
    "C-H_aromatic": (1.09, "aromatic C-H"),
    "C-C_carboxyl": (1.48, "aryl to carboxyl carbon"),
    "C=O_carboxyl": (1.21, "carboxyl carbonyl"),
    "C-OH_carboxyl": (1.34, "carboxyl hydroxyl C-O"),
    "C-N_aromatic": (1.34, "aromatic C-N, as in pyrazine"),
    "C-C_sp2_sp": (1.43, "aryl to acetylenic carbon in graphdiyne"),
    "C#C": (1.22, "acetylenic triple bond"),
    "C-C_diyne": (1.34, "the single bond between the two triple bonds of a diyne"),
}
# Two decorating groups closer than this are not a coverage, they are a different molecule.
# 3.0 A is a little under the 3.35 A van der Waals contact between two oxygens and well
# above the 2.1 A that two epoxides on adjacent C-C bonds would produce.
MIN_GROUP_SEPARATION_A = 3.0
MAX_PLACEMENT_ATTEMPTS = 4000


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


# --------------------------------------------------------------------------- vectors
def _matmul(frac, cell):
    return [sum(frac[k] * cell[k][j] for k in range(3)) for j in range(3)]


def _to_frac(cart, cell):
    """Solve cart = f . cell for f, by 3x3 inversion. Cells here are never singular."""
    (a, b, c), (d, e, f), (g, h, i) = cell
    det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    inv = [[(e * i - f * h) / det, -(b * i - c * h) / det, (b * f - c * e) / det],
           [-(d * i - f * g) / det, (a * i - c * g) / det, -(a * f - c * d) / det],
           [(d * h - e * g) / det, -(a * h - b * g) / det, (a * e - b * d) / det]]
    # cell rows are the lattice vectors, so f = cart . cell^-1 with cell^-1 as built above
    return [sum(cart[k] * inv[k][j] for k in range(3)) for j in range(3)]


def _minimum_image(p, q, cell):
    """Shortest separation between two cartesian points over the 27 neighbouring images."""
    best = math.inf
    for i in (-1, 0, 1):
        for k in (-1, 0, 1):
            for m in (-1, 0, 1):
                shift = [i * cell[0][j] + k * cell[1][j] + m * cell[2][j] for j in range(3)]
                d = math.sqrt(sum((p[j] - q[j] - shift[j]) ** 2 for j in range(3)))
                best = min(best, d)
    return best


class Cell:
    """A working cell: cartesian positions, a lattice, and the bookkeeping around it."""

    def __init__(self, lattice, symbols, cart):
        self.lattice = [list(row) for row in lattice]
        self.symbols = list(symbols)
        self.cart = [list(p) for p in cart]

    @property
    def lateral(self) -> float:
        """The engine's own L: the shorter of the two in-plane cell vectors."""
        return min(math.sqrt(sum(v * v for v in self.lattice[0])),
                   math.sqrt(sum(v * v for v in self.lattice[1])))

    def add(self, symbol, position):
        self.symbols.append(symbol)
        self.cart.append(list(position))

    def remove(self, index):
        self.symbols.pop(index)
        self.cart.pop(index)

    def translate(self, delta):
        for p in self.cart:
            for j in range(3):
                p[j] += delta[j]

    def centre_on_drop_point(self, cartesian_point):
        """Move `cartesian_point` to (L/2, L/2), where the consuming engine drops its guest.

        z is untouched: the engine measures its adsorption height from the top of the sheet,
        so shifting the sheet vertically would only move both together.
        """
        target = self.lateral / 2.0
        self.translate([target - cartesian_point[0], target - cartesian_point[1], 0.0])

    def wrap(self):
        """Fold every atom back into [0,1) in plane, leaving z alone."""
        for p in self.cart:
            f = _to_frac(p, self.lattice)
            f = [f[0] - math.floor(f[0]), f[1] - math.floor(f[1]), f[2]]
            p[:] = _matmul(f, self.lattice)

    def fractional(self):
        return [_to_frac(p, self.lattice) for p in self.cart]

    def closest_contact(self):
        worst, pair = math.inf, ("", "")
        for i in range(len(self.cart)):
            for j in range(i + 1, len(self.cart)):
                d = _minimum_image(self.cart[i], self.cart[j], self.lattice)
                if d < worst:
                    worst, pair = d, (self.symbols[i], self.symbols[j])
        return worst, pair

    def counts(self):
        out = {}
        for s in self.symbols:
            out[s] = out.get(s, 0) + 1
        return out

    def formula(self):
        counts = self.counts()
        return "".join(f"{e}{counts[e]}" for e in sorted(counts))


def supercell_of(entry: dict, n: int) -> Cell:
    """An n x n lateral supercell of a library sheet, in cartesian coordinates."""
    lattice = library.lattice_of(entry)
    big = [[lattice[0][j] * n for j in range(3)],
           [lattice[1][j] * n for j in range(3)],
           list(lattice[2])]
    symbols, cart = [], []
    for i in range(n):
        for k in range(n):
            offset = [i * lattice[0][j] + k * lattice[1][j] for j in range(3)]
            for symbol, frac in zip(entry["symbols"], entry["positions_frac"]):
                base = _matmul(list(frac), lattice)
                symbols.append(symbol)
                cart.append([base[j] + offset[j] for j in range(3)])
    return Cell(big, symbols, cart)


# ------------------------------------------------------------------------ decoration
def carbon_bonds(cell: Cell, cutoff: float = 1.7):
    """Every C-C bond in the sheet, as index pairs, under the minimum image."""
    bonds = []
    for i in range(len(cell.cart)):
        if cell.symbols[i] != "C":
            continue
        for j in range(i + 1, len(cell.cart)):
            if cell.symbols[j] != "C":
                continue
            if _minimum_image(cell.cart[i], cell.cart[j], cell.lattice) < cutoff:
                bonds.append((i, j))
    return bonds


def _nearest_image_of(reference, point, lattice):
    """The image of `point` closest to `reference`, so a midpoint is not taken across a
    cell boundary -- which would place a group in the middle of the vacuum."""
    best, chosen = math.inf, list(point)
    for i in (-1, 0, 1):
        for k in (-1, 0, 1):
            shift = [i * lattice[0][j] + k * lattice[1][j] for j in range(3)]
            candidate = [point[j] + shift[j] for j in range(3)]
            d = math.sqrt(sum((reference[j] - candidate[j]) ** 2 for j in range(3)))
            if d < best:
                best, chosen = d, candidate
    return chosen


def decorate(cell: Cell, group: str, coverage: float, rng: random.Random,
             face_choice: str) -> dict:
    """Place `group` on the basal plane at `coverage`, by seeded rejection sampling.

    Coverage is per carbon atom -- 0.125 means one group for every eight carbons, which is
    the low end of the 10-30 % that reduced graphene oxide is characterised at.

    WHICH FACE IS NOT COSMETIC. `both` is the physical default: real graphene oxide carries
    oxygen on both sides. But `uma_sheet_adsorption` measures its adsorption height from the
    single topmost atom of the slab and drops the guest at one fixed lateral point, so a
    top face studded with oxygen gives it a corrugated surface with valleys its rigid scan
    cannot reach and its free-relaxation cross-check falls into. Measured here: benzene on
    a both-faces 1/8 ML cell relaxes to 1.86 A from a 4.5 A start against 2.93 A from the
    rigid scan, and the engine correctly returns `inconclusive`.

    `bottom` puts every group on the far side and leaves a clean, gently dimpled sp2 face
    for the guest -- which is also what a supported rGO channel on a gate oxide actually
    presents to the water.
    """
    if face_choice not in ("both", "top", "bottom"):
        raise SystemExit(f"--face must be both, top or bottom, not {face_choice!r}")
    carbons = [i for i, s in enumerate(cell.symbols) if s == "C"]
    if not carbons:
        raise SystemExit("the base sheet has no carbon to decorate")
    wanted = coverage * len(carbons)
    count = int(round(wanted))
    if abs(wanted - count) > 1e-9:
        raise SystemExit(
            f"coverage {coverage} on {len(carbons)} carbons asks for {wanted:.4f} groups. "
            f"Pick a supercell that divides exactly -- a 6x6 graphene cell has 72 carbons, "
            f"so 1/8 is 9 groups and 1/4 is 18 -- rather than silently rounding, which "
            f"would make the recorded coverage a different number from the one built")
    if count < 1:
        raise SystemExit("that coverage rounds to zero groups on this cell")

    sheet_z = sum(cell.cart[i][2] for i in carbons) / len(carbons)
    sites = carbon_bonds(cell) if group == "epoxide" else list(carbons)
    if not sites:
        raise SystemExit("no decoration sites found on the base sheet")

    placed, anchors, attempts = [], [], 0
    used_carbons: set[int] = set()
    while len(placed) < count:
        attempts += 1
        if attempts > MAX_PLACEMENT_ATTEMPTS:
            raise SystemExit(
                f"could not place {count} {group} groups with {MIN_GROUP_SEPARATION_A} A "
                f"between them after {MAX_PLACEMENT_ATTEMPTS} draws. That coverage does not "
                f"fit on this cell at this separation; use a larger supercell or a lower "
                f"coverage rather than accepting overlapping groups")
        site = rng.choice(sites)
        face = {"top": 1.0, "bottom": -1.0}.get(face_choice) or rng.choice([1.0, -1.0])
        if group == "epoxide":
            i, j = site
            if i in used_carbons or j in used_carbons:
                continue
            neighbour = _nearest_image_of(cell.cart[i], cell.cart[j], cell.lattice)
            midpoint = [(cell.cart[i][k] + neighbour[k]) / 2.0 for k in range(3)]
            half = _minimum_image(cell.cart[i], cell.cart[j], cell.lattice) / 2.0
            rise = math.sqrt(max(GEOMETRY["C-O_epoxide"][0] ** 2 - half ** 2, 0.01))
            anchor = [midpoint[0], midpoint[1], sheet_z + face * rise]
            new = [("O", anchor)]
            touched = {i, j}
        else:                                                   # hydroxyl
            i = site
            if i in used_carbons:
                continue
            oxygen = [cell.cart[i][0], cell.cart[i][1],
                      sheet_z + face * GEOMETRY["C-O_hydroxyl"][0]]
            # The hydrogen is tilted off the surface normal by a C-O-H angle near 109
            # degrees, in a random in-plane azimuth. A hydroxyl standing perfectly straight
            # would be a linear C-O-H, which is not a hydroxyl.
            azimuth = rng.uniform(0.0, 2.0 * math.pi)
            tilt = math.radians(70.0)
            hydrogen = [oxygen[0] + GEOMETRY["O-H"][0] * math.sin(tilt) * math.cos(azimuth),
                        oxygen[1] + GEOMETRY["O-H"][0] * math.sin(tilt) * math.sin(azimuth),
                        oxygen[2] + face * GEOMETRY["O-H"][0] * math.cos(tilt)]
            anchor = oxygen
            new = [("O", oxygen), ("H", hydrogen)]
            touched = {i}
        if any(_minimum_image(anchor, other, cell.lattice) < MIN_GROUP_SEPARATION_A
               for other in anchors):
            continue
        for symbol, position in new:
            cell.add(symbol, position)
        anchors.append(anchor)
        used_carbons |= touched
        placed.append({"group": group, "face": "top" if face > 0 else "bottom",
                       "carbons": sorted(touched)})

    return {"groups_placed": len(placed), "draws": attempts,
            "min_group_separation_A": MIN_GROUP_SEPARATION_A,
            "faces": {"both": "both faces, chosen per group",
                      "top": "every group on the face the guest approaches from",
                      "bottom": "every group on the far face, leaving a clean sp2 "
                                "adsorption face"}[face_choice],
            "placements": placed}


def edge_carboxyl(a: float, repeats: int, rows: int) -> tuple[Cell, dict]:
    """A hydrogen-terminated zigzag graphene nanoribbon with one -COOH on an edge.

    The one entry here that cannot be a basal decoration, because a carboxyl needs an edge
    and a periodic sheet does not have one. So the cell is a RIBBON: periodic along the
    ribbon axis, with vacuum across it inside the same cell. That still satisfies the
    engine's `periodic = [true, true, false]` -- the second axis is periodic, it just has
    twenty angstrom of nothing in it -- and it is what a real graphene-oxide flake edge is.
    """
    bond = a / math.sqrt(3.0)
    # The orthorhombic graphene cell: a along x, a*sqrt(3) along y, four atoms.
    height = a * math.sqrt(3.0)
    basis = [(0.0, 0.0), (a / 2.0, bond / 2.0), (a / 2.0, height / 2.0),
             (0.0, height / 2.0 + bond / 2.0)]
    symbols, cart = [], []
    for i in range(repeats):
        for k in range(rows):
            for (x, y) in basis:
                symbols.append("C")
                cart.append([x + i * a, y + k * height, 0.0])
    lattice = [[a * repeats, 0.0, 0.0], [0.0, 20.0 + rows * height, 0.0],
               [0.0, 0.0, library.VACUUM_ANGSTROM]]
    cell = Cell(lattice, symbols, cart)

    # The two zigzag edges are the lowest and highest rows of carbon; every atom on them has
    # one dangling bond, pointing straight out of the ribbon.
    ys = [p[1] for p in cell.cart]
    bottom, top = min(ys), max(ys)
    edge_top = [i for i, p in enumerate(cell.cart) if abs(p[1] - top) < 1e-6]
    edge_bottom = [i for i, p in enumerate(cell.cart) if abs(p[1] - bottom) < 1e-6]
    carboxyl_on = sorted(edge_top)[len(edge_top) // 2]

    for i in edge_top + edge_bottom:
        if i == carboxyl_on:
            continue
        direction = 1.0 if i in edge_top else -1.0
        cell.add("H", [cell.cart[i][0],
                       cell.cart[i][1] + direction * GEOMETRY["C-H_aromatic"][0], 0.0])

    # -COOH in the ribbon plane: carboxyl carbon out along the dangling bond, then a
    # carbonyl oxygen and a hydroxyl oxygen at the usual 120 degrees either side of it.
    anchor = cell.cart[carboxyl_on]
    c_pos = [anchor[0], anchor[1] + GEOMETRY["C-C_carboxyl"][0], 0.0]
    for length, key, angle in ((GEOMETRY["C=O_carboxyl"][0], "O", 60.0),
                               (GEOMETRY["C-OH_carboxyl"][0], "O", -60.0)):
        theta = math.radians(90.0 + angle)
        cell.add(key, [c_pos[0] + length * math.cos(theta),
                       c_pos[1] + length * math.sin(theta), 0.0])
    cell.add("C", c_pos)
    hydroxyl_oxygen = len(cell.cart) - 2                       # the -60 degree oxygen
    o = cell.cart[hydroxyl_oxygen]
    theta = math.radians(0.0)
    cell.add("H", [o[0] + GEOMETRY["O-H"][0] * math.cos(theta),
                   o[1] + GEOMETRY["O-H"][0] * math.sin(theta), 0.0])

    cell.centre_on_drop_point(c_pos)
    cell.wrap()
    record = {
        "edge": "zigzag, hydrogen terminated",
        "ribbon_repeats": repeats,
        "ribbon_rows": rows,
        "ribbon_width_A": round(top - bottom, 4),
        "vacuum_across_the_ribbon_A": 20.0,
        "carboxyl_count": 1,
        "centred": ("the carboxyl carbon is translated onto (L/2, L/2), where the consuming "
                    "engine drops its guest, so the run is about the edge group rather "
                    "than about a patch of pristine basal plane that happens to be under "
                    "the drop point"),
    }
    return cell, record


def defect(cell: Cell, kind: str, rng: random.Random) -> dict:
    """One point defect, translated under the engine's guest drop point."""
    if kind == "monovacancy":
        carbons = [i for i, s in enumerate(cell.symbols) if s == "C"]
        victim = rng.choice(carbons)
        where = list(cell.cart[victim])
        cell.remove(victim)
        cell.centre_on_drop_point(where)
        cell.wrap()
        return {"defect": "carbon monovacancy", "removed": 1,
                "note": ("one carbon removed. Relaxation reconstructs it into the "
                         "five-membered ring plus dangling bond that a real monovacancy "
                         "is; the unrelaxed cell is three dangling bonds in a hexagon")}

    if kind == "chalcogen-vacancy":
        chalcogens = [i for i, s in enumerate(cell.symbols) if s in ("S", "Se", "Te")]
        if not chalcogens:
            raise SystemExit("this base sheet has no chalcogen to remove")
        top_z = max(cell.cart[i][2] for i in chalcogens)
        upper = [i for i in chalcogens if abs(cell.cart[i][2] - top_z) < 0.3]
        victim = rng.choice(upper)
        element = cell.symbols[victim]
        where = list(cell.cart[victim])
        cell.remove(victim)
        cell.centre_on_drop_point(where)
        cell.wrap()
        return {"defect": f"{element} vacancy on the upper chalcogen plane", "removed": 1,
                "note": ("the actual functionalisation site in thiol-decorated TMD sensors: "
                         "a thiol anchors by filling the sulfur vacancy, so a screen that "
                         "only ever sees the pristine basal plane is looking at the wrong "
                         "surface")}

    if kind == "stone-wales":
        bonds = carbon_bonds(cell)
        if not bonds:
            raise SystemExit("no C-C bond to rotate")
        i, j = rng.choice(bonds)
        partner = _nearest_image_of(cell.cart[i], cell.cart[j], cell.lattice)
        midpoint = [(cell.cart[i][k] + partner[k]) / 2.0 for k in range(3)]
        for index, position in ((i, cell.cart[i]), (j, partner)):
            dx, dy = position[0] - midpoint[0], position[1] - midpoint[1]
            # 90 degrees in plane about the bond midpoint: (x, y) -> (-y, x).
            cell.cart[index] = [midpoint[0] - dy, midpoint[1] + dx, position[2]]
        cell.centre_on_drop_point(midpoint)
        cell.wrap()
        return {"defect": "Stone-Wales 5-7-7-5", "rotated_bond": [i, j],
                "note": ("one C-C bond rotated 90 degrees in plane about its midpoint, "
                         "which turns four hexagons into two pentagons and two heptagons. "
                         "The rotation leaves the four bonds to the rotated pair stretched, "
                         "so this defect in particular is not usable unrelaxed")}

    raise SystemExit(f"unknown defect {kind!r}")


# ------------------------------------------------------------------------ prototypes
def prototype(name: str) -> tuple[Cell, dict, dict]:
    """Build a published prototype that 2DMatPedia does not carry.

    2DMatPedia is built by exfoliating layered bulk entries out of the Materials Project,
    so a two-dimensional material with no layered bulk parent is simply absent from it. The
    five below are exactly that case: the Ti3C2 MXenes exist only as an etched product of
    Ti3AlC2, and C2N and graphdiyne are bottom-up organic syntheses.
    """
    if name.startswith("ti3c2"):
        termination = name[len("ti3c2"):]
        # Khazaei et al., Adv. Funct. Mater. 23 (2013) 2185: the terminated Ti3C2T2 MXenes,
        # 1T stacking, with the termination on the hollow site above the subsurface carbon.
        table = {
            "o2": ("Ti3C2O2", 3.035, 1.97, None),
            "f2": ("Ti3C2F2", 3.059, 2.15, None),
            "oh2": ("Ti3C2(OH)2", 3.082, 2.20, GEOMETRY["O-H"][0]),
        }
        if termination not in table:
            raise SystemExit(f"unknown MXene termination {termination!r}; "
                             f"try {sorted(table)}")
        label, a, ti_t, oh = table[termination]
        element = {"o2": "O", "f2": "F", "oh2": "O"}[termination]
        ti_c, hollow = 2.10, a / math.sqrt(3.0)
        z_c = math.sqrt(ti_c ** 2 - hollow ** 2)
        z_ti = 2.0 * z_c
        z_t = z_ti + math.sqrt(max(ti_t ** 2 - hollow ** 2, 0.01))
        lattice = [[a, 0.0, 0.0], [-a / 2.0, a * math.sqrt(3.0) / 2.0, 0.0],
                   [0.0, 0.0, library.VACUUM_ANGSTROM]]
        sites = [("Ti", (0.0, 0.0, 0.0)),
                 ("C", (1 / 3, 2 / 3, z_c)), ("C", (2 / 3, 1 / 3, -z_c)),
                 ("Ti", (2 / 3, 1 / 3, z_ti)), ("Ti", (1 / 3, 2 / 3, -z_ti)),
                 (element, (1 / 3, 2 / 3, z_t)), (element, (2 / 3, 1 / 3, -z_t))]
        if oh:
            sites += [("H", (1 / 3, 2 / 3, z_t + oh)), ("H", (2 / 3, 1 / 3, -z_t - oh))]
        symbols, cart = [], []
        for symbol, (f1, f2, z) in sites:
            base = _matmul([f1, f2, 0.0], lattice)
            symbols.append(symbol)
            cart.append([base[0], base[1], library.VACUUM_ANGSTROM / 2.0 + z])
        record = {
            "prototype": "Ti3C2T2 MXene, 1T stacking (P-3m1)",
            "termination_site": "the hollow above the subsurface carbon",
            "a_A": a,
            "bond_lengths_A": {"Ti-C": ti_c, f"Ti-{element}": ti_t,
                               **({"O-H": oh} if oh else {})},
            "source": ("M. Khazaei, M. Arai, T. Sasaki, C.-Y. Chung, N. S. Venkataramanan, "
                       "M. Estili, Y. Sakka, Y. Kawazoe, 'Novel electronic and magnetic "
                       "properties of two-dimensional transition metal carbides and "
                       "nitrides', Adv. Funct. Mater. 23 (2013) 2185"),
            "note": ("the termination IS the sensing chemistry here: -O, -F and -OH give "
                     "three different surfaces on the same Ti3C2 backbone, and which one a "
                     "synthesis produces is set by the etchant"),
        }
        return Cell(lattice, symbols, cart), record, {
            "name": f"{label} MXene monolayer", "family": "mxene", "a_experiment": None,
            "a_reference_A": a}

    if name == "c2n":
        # C2N-h2D: benzene rings fused to pyrazine rings, leaving a periodic hole.
        # Mahmood et al., Nat. Commun. 6 (2015) 6486.
        a = 8.33
        lattice = [[a, 0.0, 0.0], [-a / 2.0, a * math.sqrt(3.0) / 2.0, 0.0],
                   [0.0, 0.0, library.VACUUM_ANGSTROM]]
        z = library.VACUUM_ANGSTROM / 2.0
        ring = GEOMETRY["C-C_graphene"][0]
        centres = [_matmul([1 / 3, 2 / 3, 0.0], lattice),
                   _matmul([2 / 3, 1 / 3, 0.0], lattice)]
        symbols, cart = [], []
        for centre in centres:
            for k in range(6):
                theta = math.radians(60.0 * k)
                symbols.append("C")
                cart.append([centre[0] + ring * math.cos(theta),
                             centre[1] + ring * math.sin(theta), z])
        # Every carbon pair that faces across a ring-to-ring gap gets one bridging nitrogen.
        # Ring A's six carbons pair off two at a time with the three neighbouring images of
        # ring B, which is three fused pyrazines and therefore six nitrogens -- the C12N6
        # cell the structure is named for. The lattice shift is tracked alongside each pair,
        # because the nitrogen has to go on the OUTSIDE of its own pyrazine and that means
        # knowing where that pyrazine's centre is, which is the midpoint of ring A's centre
        # and the SHIFTED image of ring B's.
        carbons = list(cart)
        cn = GEOMETRY["C-N_aromatic"][0]
        for i in range(6):                                       # ring A
            for j in range(6, 12):                               # ring B
                for p in (-1, 0, 1):
                    for q in (-1, 0, 1):
                        shift = [p * lattice[0][k] + q * lattice[1][k] for k in range(3)]
                        partner = [carbons[j][k] + shift[k] for k in range(3)]
                        gap = math.dist(carbons[i], partner)
                        if not 2.2 < gap < 2.5:
                            continue
                        pyrazine = [(centres[0][k] + centres[1][k] + shift[k]) / 2.0
                                    for k in range(3)]
                        mid = [(carbons[i][k] + partner[k]) / 2.0 for k in range(3)]
                        axis = [(partner[k] - carbons[i][k]) / gap for k in range(3)]
                        normal = [-axis[1], axis[0], 0.0]
                        rise = math.sqrt(max(cn ** 2 - (gap / 2.0) ** 2, 0.01))
                        options = [[mid[k] + s * rise * normal[k] for k in range(3)]
                                   for s in (1.0, -1.0)]
                        symbols.append("N")
                        cart.append(max(options,
                                        key=lambda point: math.dist(point, pyrazine)))
        if symbols.count("N") != 6 or symbols.count("C") != 12:
            raise SystemExit(
                f"the C2N construction produced {symbols.count('C')} carbons and "
                f"{symbols.count('N')} nitrogens, not C12N6. The bridging search keys on a "
                f"2.2-2.5 A carbon-to-carbon gap across the hole, so a lattice constant that "
                f"moves the facing edges out of that window breaks it silently -- which is "
                f"why it is counted here rather than trusted")
        record = {
            "prototype": "C2N-h2D: benzene rings fused to pyrazine rings around a "
                         "periodic hole",
            "a_A": a,
            "bond_lengths_A": {"C-C(aromatic)": ring, "C-N(aromatic)": cn},
            "source": ("J. Mahmood, E. K. Lee, M. Jung, D. Shin, I.-Y. Jeon, S.-M. Jung, "
                       "H.-J. Choi, J.-M. Seo, S.-Y. Bae, S.-D. Sohn, N. Park, J. H. Oh, "
                       "H.-J. Shin, J.-B. Baek, 'Nitrogenated holey two-dimensional "
                       "structures', Nat. Commun. 6 (2015) 6486"),
            "note": "the hole is uniform and 5-6 A across, which is a different adsorption "
                    "geometry from a closed basal plane",
        }
        return Cell(lattice, symbols, cart), record, {
            "name": "C2N monolayer (nitrogenated holey graphene)", "family": "nitride",
            "a_experiment": None, "a_reference_A": a}

    if name == "graphdiyne":
        # gamma-graphdiyne: benzene rings on a triangular lattice, joined by -C#C-C#C-.
        # a is set so the transcribed bond lengths close exactly; the published range is
        # 9.44-9.48 A.
        ring = GEOMETRY["C-C_graphene"][0]
        r1 = ring + GEOMETRY["C-C_sp2_sp"][0]
        r2 = r1 + GEOMETRY["C#C"][0]
        a = 2.0 * r2 + GEOMETRY["C-C_diyne"][0]
        lattice = [[a, 0.0, 0.0], [-a / 2.0, a * math.sqrt(3.0) / 2.0, 0.0],
                   [0.0, 0.0, library.VACUUM_ANGSTROM]]
        z = library.VACUUM_ANGSTROM / 2.0
        symbols, cart = [], []
        for k in range(6):
            theta = math.radians(60.0 * k)
            for radius in (ring, r1, r2):
                symbols.append("C")
                cart.append([radius * math.cos(theta), radius * math.sin(theta), z])
        record = {
            "prototype": "gamma-graphdiyne: benzene rings on a triangular lattice joined "
                         "by butadiynyl links",
            "a_A": round(a, 4),
            "bond_lengths_A": {"C-C(aromatic)": ring,
                               "C(sp2)-C(sp)": GEOMETRY["C-C_sp2_sp"][0],
                               "C#C": GEOMETRY["C#C"][0],
                               "C-C(diyne)": GEOMETRY["C-C_diyne"][0]},
            "source": ("structure: R. Baughman, H. Eckhardt, M. Kertesz, J. Chem. Phys. 87 "
                       "(1987) 6687; synthesis: G. Li, Y. Li, H. Liu, Y. Guo, Y. Li, D. Zhu,"
                       " Chem. Commun. 46 (2010) 3256; the lattice constant here is set by "
                       "the transcribed bond lengths and lands inside the published "
                       "9.44-9.48 A"),
            "note": "an all-carbon sheet with a 2.5 A pore and a real band gap, which is "
                    "the property graphene does not have and a FET channel wants",
        }
        return Cell(lattice, symbols, cart), record, {
            "name": "graphdiyne monolayer", "family": "carbon_allotrope",
            "a_experiment": None, "a_reference_A": round(a, 4)}

    raise SystemExit(f"unknown prototype {name!r}; try ti3c2o2, ti3c2f2, ti3c2oh2, c2n, "
                     f"graphdiyne")


# --------------------------------------------------------------------------- import
def import_2dmatpedia(material_id: str, a_experiment: float | None) -> tuple[Cell, dict]:
    """Lift one structure out of the frozen 2DMatPedia subset.

    Two things happen to it on the way in. The out-of-plane cell length is re-expressed at
    this library's 24 A, keeping every cartesian z offset from the mid-plane, so that all
    entries present the same vacuum. And, when a measured in-plane lattice constant exists,
    the cell is rescaled in plane onto it -- because the consuming engine computes
    `a_relaxed = a_experiment * scale` from a scan of the cell it was handed, so a cell at a
    different constant from `a_experiment` makes that gate compare two different things
    while still reporting a percentage.
    """
    if not SUBSET.is_file():
        raise SystemExit(f"no frozen 2DMatPedia subset at {SUBSET}")
    payload = json.loads(SUBSET.read_text(encoding="utf-8"))
    record = payload["records"].get(material_id)
    if record is None:
        raise SystemExit(f"{material_id} is not in the frozen subset; it carries "
                         f"{sorted(payload['records'])}")
    structure = record["structure"]
    matrix = [list(row) for row in structure["lattice"]["matrix"]]
    a_database = math.sqrt(sum(v * v for v in matrix[0]))
    scale = (a_experiment / a_database) if a_experiment else 1.0
    lattice = [[matrix[0][j] * scale for j in range(3)],
               [matrix[1][j] * scale for j in range(3)],
               [0.0, 0.0, library.VACUUM_ANGSTROM]]
    c_database = matrix[2][2]
    symbols, cart = [], []
    for site in structure["sites"]:
        f1, f2, f3 = site["abc"]
        plane = _matmul([f1, f2, 0.0], lattice)
        # z stays cartesian, measured from the database cell's own mid-plane.
        symbols.append(site["species"][0]["element"])
        cart.append([plane[0], plane[1],
                     library.VACUUM_ANGSTROM / 2.0 + (f3 - 0.5) * c_database])
    cell = Cell(lattice, symbols, cart)
    cell.wrap()
    provenance = {
        "database": "2DMatPedia",
        "material_id": material_id,
        "source_id": record["source_id"],
        "space_group": record["sg_symbol"],
        "discovery_process": record["discovery_process"],
        "bandgap_eV_pbe": record["bandgap_eV_pbe"],
        "exfoliation_energy_eV_per_atom": record["exfoliation_energy_per_atom_eV"],
        "a_2dmatpedia_A": round(a_database, 4),
        "in_plane_rescaled_by": round(scale, 6),
        "frozen_at": str(SUBSET.relative_to(LANE)),
        "citation": payload["source"]["citation"],
        "downloaded_sha256": payload["source"]["downloaded_sha256"],
    }
    return cell, provenance


# -------------------------------------------------------------------------- relaxation
def relax(cell: Cell, fmax: float = 0.05, steps: int = 300) -> dict:
    """Relax the atoms at fixed cell on UMA's `omat` head.

    `omat` is the inorganic-materials task, which `uma_sheet_adsorption` already uses for
    in-plane lattice constants and is measured excellent at (graphene +0.37 %, MoS2
    +0.17 %). Nothing about the adsorption recipe is touched by this: it runs here, offline,
    on the bare sheet, and the result is a structure -- the engine downstream still freezes
    whatever it is handed and still scans the guest rigidly.
    """
    try:
        from ase import Atoms
        from ase.optimize import FIRE, LBFGS
        from fairchem.core import FAIRChemCalculator, pretrained_mlip
    except ImportError as error:
        raise SystemExit(
            f"{error}. --relax needs fairchem and ase; run this with "
            f"$PHYSROUTE_UMA_PYTHON, or pass --no-relax and accept an "
            f"unrelaxed cell")
    import numpy as np

    atoms = Atoms(symbols=cell.symbols, positions=cell.cart, cell=cell.lattice, pbc=True)
    atoms.calc = FAIRChemCalculator(
        pretrained_mlip.get_predict_unit("uma-s-1p1", device="cpu"), task_name="omat")
    before = float(atoms.get_potential_energy())

    def residual_force():
        forces = atoms.get_forces()
        return float(np.sqrt((forces ** 2).sum(axis=1)).max())

    optimiser = LBFGS(atoms, logfile=None)
    optimiser.run(fmax=fmax, steps=steps)
    residual = residual_force()
    history = [{"optimiser": "LBFGS", "steps": int(optimiser.get_number_of_steps()),
                "residual_force_eV_per_A": round(residual, 5)}]

    # LBFGS is quasi-Newton and assumes a well-behaved local quadratic. A Stone-Wales
    # defect is the case where that fails here: a 90-degree bond rotation in a stiff sp2
    # network, in a cell held at the PRISTINE lattice constant, leaves the defect wanting to
    # contract against a boundary it cannot move. Measured on this machine, LBFGS ran out at
    # 300 steps with 0.50 eV/A still on the atoms while having moved them only 0.25 A -- it
    # was thrashing, not converging. FIRE is a damped-dynamics minimiser and does not care
    # about curvature, so it is the right second try rather than simply more of the first.
    if residual > fmax:
        second = FIRE(atoms, logfile=None)
        second.run(fmax=fmax, steps=steps * 2)
        residual = residual_force()
        history.append({"optimiser": "FIRE", "steps": int(second.get_number_of_steps()),
                        "residual_force_eV_per_A": round(residual, 5),
                        "why": "LBFGS did not reach the force criterion"})

    moved = float(np.abs(np.asarray(atoms.get_positions())
                         - np.asarray(cell.cart)).max())
    cell.cart = [list(p) for p in atoms.get_positions()]
    return {"relaxed": True, "head": "omat", "fmax_eV_per_A": fmax,
            "steps": sum(item["steps"] for item in history),
            "residual_force_eV_per_A": round(residual, 5),
            "converged": residual <= fmax,
            "optimisers": history,
            "energy_before_eV": round(before, 4),
            "energy_after_eV": round(float(atoms.get_potential_energy()), 4),
            "largest_atom_displacement_A": round(moved, 4),
            "cell": "held fixed; atoms only"}


# ------------------------------------------------------------------------- assembly
def build_entry(cell: Cell, name: str, family: str, construction: dict,
                a_experiment: float | None, extra: dict) -> dict:
    cell.wrap()
    worst, pair = cell.closest_contact()
    entry = {
        "name": name,
        "family": family,
        "symbols": list(cell.symbols),
        "positions_frac": [[round(v, 8) for v in f] for f in cell.fractional()],
        "lattice_vectors_A": [[round(v, 8) for v in row] for row in cell.lattice],
        "a_experiment": a_experiment,
        "hexagonal": None,
        "construction": construction,
        "closest_contact_A": round(worst, 4),
        "closest_contact_pair": list(pair),
        "formula": cell.formula(),
        "atom_count": len(cell.symbols),
        "lateral_cell_A": round(cell.lateral, 4),
    }
    entry.update(extra)
    return entry


def crystal_artifact(entry: dict) -> dict:
    """Wrap an entry as a `crystal_structure` artifact, which runs the full validator.

    This is the gate every generated structure passes before it ships: `_validate_crystal`
    checks the cell is not degenerate, that the coordinates really are fractional, that no
    two atoms sit on top of each other under the minimum image, and that there is a
    construction record saying where the thing came from.
    """
    content = {
        "symbols": list(entry["symbols"]),
        "positions_frac": [list(p) for p in entry["positions_frac"]],
        "lattice_vectors_A": [list(row) for row in entry["lattice_vectors_A"]],
        "periodic": [True, True, False],
        "family": entry["family"],
        "construction": entry["construction"],
    }
    if entry.get("a_experiment") is not None:
        content["a_experiment"] = float(entry["a_experiment"])
    return make_artifact(CRYSTAL_KIND, content, role="sheet")


def write_side_file(code: int, entry: dict) -> str:
    path = Path(library.EXTRA_LIBRARY)
    payload = {}
    if path.exists():
        payload = json.loads(path.read_text(encoding="utf-8"))
    payload.setdefault("sheets", {})[str(code)] = entry
    path.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    import importlib
    importlib.reload(library)
    if code not in library.SHEETS:
        raise SystemExit(f"{path} was written but code {code} did not merge back")
    return str(path)


def resolve_base(token: str) -> tuple[int, dict]:
    for code, entry in sorted(library.SHEETS.items()):
        if slug(entry["name"]) == slug(token) or slug(entry["name"]).startswith(slug(token)):
            return code, entry
    raise SystemExit(f"no library sheet matches --base {token!r}; the library carries " +
                     ", ".join(slug(e["name"]) for e in library.SHEETS.values()))


def main() -> None:                                            # noqa: C901 - a CLI
    parser = argparse.ArgumentParser(
        description=__doc__.split("\n")[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", help="a library sheet to decorate or defect, by name")
    parser.add_argument("--decorate", choices=["epoxide", "hydroxyl", "carboxyl"])
    parser.add_argument("--coverage", type=float, default=0.125,
                        help="groups per carbon atom; 0.125 is 1/8 monolayer")
    parser.add_argument("--defect",
                        choices=["stone-wales", "monovacancy", "chalcogen-vacancy"])
    parser.add_argument("--import-2dmatpedia", dest="imported",
                        help="a 2dm-NNNN identifier in the frozen subset")
    parser.add_argument("--prototype",
                        help="ti3c2o2, ti3c2f2, ti3c2oh2, c2n or graphdiyne")
    parser.add_argument("--supercell", type=int, default=6,
                        help="lateral supercell of the base sheet (default 6, which is the "
                             "smallest graphene cell that both clears the guest-image gate "
                             "for benzene and divides exactly into 1/8 and 1/4 monolayer)")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--face", choices=["both", "top", "bottom"], default="both",
                        help="which face the groups go on. `both` is physical for "
                             "free-standing graphene oxide and is the default; `bottom` "
                             "leaves a clean sp2 face for the guest, which is what a "
                             "supported channel presents to the water and what the "
                             "consuming engine's flat-sheet height convention needs")
    parser.add_argument("--a-experiment", type=float, default=None,
                        help="MEASURED in-plane lattice constant, if one exists. Leave it "
                             "out and the consuming engine reports that none is on file, "
                             "which is the truth for anything with no layered bulk parent")
    parser.add_argument("--a-source", default=None, help="citation for --a-experiment")
    parser.add_argument("--name", default=None)
    parser.add_argument("--family", default=None)
    parser.add_argument("--code", type=int, default=None,
                        help="sheet code (default: the next free one)")
    parser.add_argument("--relax", dest="relax", action="store_true", default=None)
    parser.add_argument("--no-relax", dest="relax", action="store_false")
    parser.add_argument("--write", action="store_true",
                        help=f"merge into {library.EXTRA_LIBRARY}")
    parser.add_argument("--artifact-dir", default=None,
                        help="also write the crystal_structure artifact here")
    arguments = parser.parse_args()

    modes = [bool(arguments.decorate), bool(arguments.defect), bool(arguments.imported),
             bool(arguments.prototype)]
    if sum(modes) != 1:
        raise SystemExit("pick exactly one of --decorate, --defect, --import-2dmatpedia, "
                         "--prototype")

    rng = random.Random(arguments.seed)
    construction: dict = {"tool": "tools/sheet_entry.py", "seed": arguments.seed}
    extra: dict = {}
    a_experiment = arguments.a_experiment
    family = arguments.family
    name = arguments.name
    relax_default = True

    if arguments.imported:
        cell, provenance = import_2dmatpedia(arguments.imported, a_experiment)
        construction.update({"method": "imported", "provenance": provenance})
        relax_default = False
        name = name or provenance["material_id"]
        family = family or "supplied"
        extra["a_reference_A"] = provenance["a_2dmatpedia_A"]

    elif arguments.prototype:
        cell, record, defaults = prototype(arguments.prototype)
        construction.update({"method": "prototype", "prototype": record})
        name = name or defaults["name"]
        family = family or defaults["family"]
        a_experiment = a_experiment if a_experiment is not None else defaults["a_experiment"]
        extra["a_reference_A"] = defaults["a_reference_A"]

    elif arguments.decorate == "carboxyl":
        base_code, base = resolve_base(arguments.base or "graphene")
        cell, record = edge_carboxyl(float(base["a_experiment"]), arguments.supercell, 2)
        construction.update({"method": "edge decoration", "base": base["name"],
                             "base_sheet_code": base_code, "group": "carboxyl",
                             "ribbon": record})
        name = name or f"{base['name']} nanoribbon with an edge carboxyl"
        family = family or "graphene_oxide"

    else:
        base_code, base = resolve_base(arguments.base or "graphene")
        cell = supercell_of(base, arguments.supercell)
        if arguments.decorate:
            record = decorate(cell, arguments.decorate, arguments.coverage, rng,
                              arguments.face)
            construction.update({
                "method": "basal decoration by seeded rejection sampling",
                "base": base["name"], "base_sheet_code": base_code,
                "base_supercell": arguments.supercell,
                "group": arguments.decorate, "coverage": arguments.coverage,
                "placement": record,
                "geometry": {k: GEOMETRY[k] for k in
                             (("C-O_epoxide",) if arguments.decorate == "epoxide"
                              else ("C-O_hydroxyl", "O-H"))}})
            name = name or (f"{base['name']} + {arguments.decorate} "
                            f"{arguments.coverage:g} ML (seed {arguments.seed})")
            family = family or "graphene_oxide"
        else:
            record = defect(cell, arguments.defect, rng)
            construction.update({"method": "point defect", "base": base["name"],
                                 "base_sheet_code": base_code,
                                 "base_supercell": arguments.supercell, "defect": record})
            name = name or f"{base['name']} + {record['defect']} (seed {arguments.seed})"
            family = family or ("carbon" if base["family"] == "carbon"
                                else base["family"])
        if base.get("a_experiment") is not None:
            extra["a_reference_A"] = round(
                float(base["a_experiment"]) * arguments.supercell, 4)

    if arguments.a_source:
        extra["a_experiment_source"] = arguments.a_source
    construction["name"] = name

    do_relax = relax_default if arguments.relax is None else arguments.relax
    if do_relax:
        construction["relaxation"] = relax(cell)
    else:
        construction["relaxation"] = {"relaxed": False,
                                      "note": "the cell is used as it was built or imported"}

    entry = build_entry(cell, name, family, construction, a_experiment, extra)
    artifact = crystal_artifact(entry)                          # the validator runs here
    entry["artifact_sha256"] = artifact["content_sha256"]

    code = arguments.code
    if code is None:
        code = max(library.SHEETS) + 1
    if code in library.BUILTIN_SHEET_CODES:
        raise SystemExit(f"code {code} is a built-in sheet "
                         f"({library.SHEETS[code]['name']!r}) and is pinned into retained "
                         f"records; use a code above {max(library.BUILTIN_SHEET_CODES)}")

    print(f"{name}", file=sys.stderr)
    print(f"  formula                {entry['formula']}  ({entry['atom_count']} atoms)",
          file=sys.stderr)
    print(f"  in-plane cell          {entry['lateral_cell_A']:.4f} A (shorter axis)",
          file=sys.stderr)
    print(f"  closest contact        {entry['closest_contact_A']:.4f} A "
          f"({'-'.join(entry['closest_contact_pair'])})", file=sys.stderr)
    print(f"  a_experiment           {a_experiment}", file=sys.stderr)
    print(f"  artifact               VALID, sha256 {entry['artifact_sha256'][:16]}",
          file=sys.stderr)
    if do_relax:
        r = construction["relaxation"]
        print(f"  relaxation             {r['steps']} steps, residual "
              f"{r['residual_force_eV_per_A']} eV/A, moved "
              f"{r['largest_atom_displacement_A']} A", file=sys.stderr)

    if arguments.artifact_dir:
        directory = Path(arguments.artifact_dir)
        if not directory.is_absolute():
            directory = LANE / directory
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{slug(name)}.json"
        path.write_text(json.dumps(artifact, indent=1, sort_keys=True) + "\n",
                        encoding="utf-8")
        print(f"  wrote artifact         {path}", file=sys.stderr)
    if arguments.write:
        print(f"  merged into            {write_side_file(code, entry)} as code {code}",
              file=sys.stderr)

    json.dump({"sheets": {str(code): entry}}, sys.stdout, indent=1, sort_keys=True)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
