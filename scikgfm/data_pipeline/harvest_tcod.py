"""Phase 0 harvest — Theoretical Crystallography Open Database (id="tcod").

Source
------
TCOD, https://www.crystallography.net/tcod/ — the theoretical/computed sibling
of COD.  Where COD holds experimentally determined crystal structures, TCOD
holds structures produced by calculation (DFT relaxations, molecular dynamics,
force-field optimisations), each deposited with its originating publication.

Access
------
TCOD exposes the same `result.php` CSV interface as COD.  A single wildcard
text query returns the FULL `data` table for every non-retracted,
non-duplicate entry:

    curl "https://www.crystallography.net/tcod/result.php?format=csv&text=%25" \
        -o data/raw/tcod/tcod_all.csv

('%25' is a URL-encoded SQL '%' wildcard.)  That is 7,490 entries — the whole
database, not a sample — cached at ~12 MB, so no subsampling is needed.
NB: the per-year form (`&year=<Y>`) misses the 150 entries with no publication
year, which is why the wildcard query is the canonical one here.

License
-------
CC0 (public domain dedication).  VERIFIED by reading the license block on
https://www.crystallography.net/tcod/ , which states verbatim:

    "All data in the TCOD and the database itself are dedicated to the public
     domain and licensed under the CC0 License. Users of the data should
     acknowledge the original authors of the structural data."

(The linked deed is https://creativecommons.org/publicdomain/zero/1.0/ .)
Accordingly every entry's own `doi` / `year` / `journal` IS carried onto its
edges — TCOD records real per-structure citations, so nothing is fabricated.

Relation to the existing `cod` KG
---------------------------------
Deliberately ORTHOGONAL and disjoint by construction: COD's query filter
excludes `method = 'theoretical'` rows, and TCOD is a physically separate
database with its own id space.  `cod` = experiment, `tcod` = calculation.
Some TCOD entries are *derived from* a COD entry (e.g. "Molecular dynamics
simulation of COD entry 1507756"), which is recorded in the entry title, but
the deposited coordinates are the computed ones.

KG design
---------
    (crystal)-[contains_element]->(elem:<sym>)
    (crystal)-[has_space_group]->(class:spacegroup_<H-M symbol>)
    (crystal)-[has_crystal_system]->(class:crystal_system_<system>)
    (crystal)-[has_bravais_centering]->(class:centering_<P|I|F|C|A|B|R>)
    (crystal)-[has_element_count]->(class:element_count_<n>)
    (crystal)-[published_in]->(class:journal_<name>)
    (crystal)-[has_compound_source]->(class:compound_source_<src>)   where given
    (crystal)-[has_cell_volume]->(bin:cell_volume_..._a3)            quintiles
    (crystal)-[has_formula_units]->(bin:formula_units_..._z)         discrete

Binning
-------
Cell volume -> QUINTILES fitted on the full 7,490-row table; the fitted edges
are printed at run time and embedded in the bin ids/labels.
Z (formula units per cell) -> EXPLICIT crystallographic bins (1 / 2 / 3-4 /
5-8 / >8).  Quantiles are wrong for Z: it is a small integer concentrated on
Z=4, so quintiles collapse into degenerate "4.0-4.0" buckets.
No raw floats are stored as tails.

Crystal system is DERIVED from the Hermann-Mauguin symbol (`sg`) — TCOD's data
table carries no space-group number and spglib/pymatgen are not dependencies
here.  The parser reads the symmetry directions of the symbol; it resolves all
181 distinct symbols present (verified), covering 7,490/7,490 rows.

Measurement events are NOT reified: every property emitted here is a property
of the deposited structure itself (its symmetry, its cell, its elements), not a
value measured under conditions, so plain triples are the honest encoding
(spec section 4, last line).

Run:
    python -m data_pipeline.harvest_tcod
"""
from __future__ import annotations

import os
import re
import urllib.request

import numpy as np
import pandas as pd

from data_pipeline.schema import COLUMNS, write_processed

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "tcod")
PROC = os.path.join(DATA_ROOT, "processed", "tcod")
CSV = os.path.join(RAW, "tcod_all.csv")

URL = "https://www.crystallography.net/tcod/result.php?format=csv&text=%25"
SOURCE_DOMAIN = "tcod"

_ELEM_RE = re.compile(r"([A-Z][a-z]?)")


def _norm(s) -> str:
    return re.sub(r"\s+", "_", str(s).strip().lower())


def _num(v):
    try:
        f = float(str(v).strip())
    except (TypeError, ValueError):
        return None
    return None if f != f else f


def _fetch() -> str:
    os.makedirs(RAW, exist_ok=True)
    if os.path.exists(CSV) and os.path.getsize(CSV) > 100_000:
        print(f"[skip] cached {CSV} ({os.path.getsize(CSV)/1e6:.1f} MB)")
        return CSV
    print(f"[get ] {URL}")
    req = urllib.request.Request(URL, headers={"User-Agent": "KGFM-harvest"})
    with urllib.request.urlopen(req, timeout=600) as r, open(CSV, "wb") as f:
        f.write(r.read())
    print(f"[done] {os.path.getsize(CSV)/1e6:.1f} MB -> {CSV}")
    return CSV


# ---------------------------------------------------------------------------
# Crystal system from the Hermann-Mauguin symbol
# ---------------------------------------------------------------------------
def crystal_system(sym: str) -> str | None:
    """Derive the crystal system from an H-M symbol, e.g. 'P 1 21/c 1' -> monoclinic.

    Reads the symmetry directions: a 3/-3 in the SECOND direction is the cubic
    body-diagonal triad; a 3/-3 or 6/-6 in the FIRST direction is the principal
    axis of a trigonal/hexagonal group; etc.  The ':1'/':2' origin-choice suffix
    (e.g. 'F d d d :2') is stripped first.
    """
    s = str(sym).strip().split(":")[0].strip()
    p = s.split()
    if len(p) < 2:
        return None
    cent, tok = p[0], p[1:]
    b = lambda t: t.lstrip("-")
    if len(tok) >= 2 and b(tok[1]).startswith("3"):
        return "cubic"
    if any(b(t).startswith("6") for t in tok):
        return "hexagonal"
    if b(tok[0]).startswith("3") or cent == "R":
        return "trigonal"
    if b(tok[0]).startswith("4"):
        return "tetragonal"
    if tok in (["1"], ["-1"]):
        return "triclinic"
    if len(tok) == 3 and tok[0] == "1" and tok[2] == "1":
        return "monoclinic"
    if len(tok) == 1:
        return "monoclinic"
    if len(tok) == 3:
        return "orthorhombic"
    return None


def _elements(formula: str) -> list[str]:
    """'- Ba O3 Ti -' -> ['Ba','O','Ti']."""
    out = set()
    for tokn in str(formula).replace("-", " ").split():
        m = _ELEM_RE.match(tokn)
        if m:
            out.add(m.group(1))
    return sorted(out)


# Z (formula units per cell) is a small integer massively concentrated on Z=4,
# so quantiles degenerate into empty 4.0-4.0 buckets. Explicit crystallographic
# bins instead: Z=1 (whole cell is one formula unit), Z=2, Z=3-4 (the common
# monoclinic/orthorhombic case), Z=5-8, Z>8 (large supercells).
_Z_BINS = [
    (1, 1, "formula_units_1_z", "Z = 1"),
    (2, 2, "formula_units_2_z", "Z = 2"),
    (3, 4, "formula_units_3_4_z", "Z = 3-4"),
    (5, 8, "formula_units_5_8_z", "Z = 5-8"),
    (9, 10**9, "formula_units_9_inf_z", "Z > 8"),
]


def z_bin(v):
    if v is None:
        return None
    z = int(round(v))
    for lo, hi, bid, txt in _Z_BINS:
        if lo <= z <= hi:
            return bid, txt
    return None


def _quintile_binner(vals, prop: str, unit_id: str, unit_txt: str, nd: int = 1):
    a = np.asarray([x for x in vals if x is not None], dtype=float)
    e = np.quantile(a, [0.2, 0.4, 0.6, 0.8])
    cuts = [float(a.min())] + [float(round(x, nd)) for x in e] + [float(a.max())]
    cuts = [round(c, nd) for c in cuts]

    def fn(v):
        if v is None:
            return None
        k = int(np.searchsorted(e, v, side="right"))
        lo, hi = cuts[k], cuts[k + 1]
        return (f"{prop}_{lo}_{hi}_{unit_id}".replace("-", "m").replace(".", "p"),
                f"{lo}-{hi} {unit_txt}")

    return fn, cuts


# ---------------------------------------------------------------------------
def build_triples(d: pd.DataFrame) -> pd.DataFrame:
    rows: list[tuple] = []

    vol_fn, vol_e = _quintile_binner([_num(v) for v in d["vol"]], "cell_volume", "a3", "A^3")
    print(f"[bins] cell volume quintile edges  = {vol_e}")
    print(f"[bins] Z: explicit discrete bins {[b[3] for b in _Z_BINS]}")

    C = "Crystal"

    for rec in d.to_dict("records"):
        tid_ = str(rec["file"]).strip()
        if not tid_:
            continue
        hid = f"mat:tcod{_norm(tid_)}"
        formula = str(rec.get("formula") or "").strip()
        htext = formula.strip("- ").strip() or f"TCOD {tid_}"
        prov = f"tcod#{tid_}"
        year = str(rec.get("year") or "").strip()
        doi = str(rec.get("doi") or "").strip()

        def emit(rel, rtext, tid, ttext, ttype):
            rows.append((hid, rel, tid, htext, rtext, ttext, C, ttype,
                         SOURCE_DOMAIN, prov, year, doi))

        for el in _elements(formula):
            emit("contains_element", "contains element", f"elem:{_norm(el)}", el, "Element")

        sg = str(rec.get("sg") or "").strip()
        if sg:
            emit("has_space_group", "has space group",
                 f"class:spacegroup_{_norm(sg)}", sg, "Class")
            cs = crystal_system(sg)
            if cs:
                emit("has_crystal_system", "has crystal system",
                     f"class:crystal_system_{cs}", cs, "Class")
            cent = sg.split()[0]
            if len(cent) == 1 and cent.isalpha():
                emit("has_bravais_centering", "has bravais centering",
                     f"class:centering_{_norm(cent)}", cent, "Class")

        nel = str(rec.get("nel") or "").strip()
        if nel.isdigit():
            emit("has_element_count", "has element count",
                 f"class:element_count_{nel}", f"{nel} elements", "Class")

        jr = str(rec.get("journal") or "").strip()
        if jr:
            emit("published_in", "published in", f"class:journal_{_norm(jr)}", jr, "Class")

        src = str(rec.get("compoundsource") or "").strip()
        if src:
            emit("has_compound_source", "has compound source",
                 f"class:compound_source_{_norm(src)}", src, "Class")

        b = vol_fn(_num(rec.get("vol")))
        if b:
            emit("has_cell_volume", "has cell volume", f"bin:{b[0]}", b[1], "Bin")

        b = z_bin(_num(rec.get("Z")))
        if b:
            emit("has_formula_units", "has formula units", f"bin:{b[0]}", b[1], "Bin")

    df = pd.DataFrame(rows, columns=COLUMNS + ["year", "doi"])
    df = df.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    df = df[df.head_id != df.tail_id].reset_index(drop=True)
    return df


def harvest_tcod() -> dict:
    path = _fetch()
    d = pd.read_csv(path, comment="#", dtype=str, keep_default_na=False)
    print(f"[load] {len(d)} TCOD entries")
    df = build_triples(d)
    os.makedirs(PROC, exist_ok=True)
    stats = write_processed(df, PROC)
    print(f"[tcod] triples={stats['n_triples']} entities={stats['n_entities']} "
          f"relations={stats['n_relations']}")
    for rel, n in df["relation_id"].value_counts().items():
        print(f"    {rel:26} {n}")
    nz = (df["doi"].str.strip() != "").sum()
    print(f"  edges carrying a real DOI: {nz}/{len(df)}")
    return stats


if __name__ == "__main__":
    harvest_tcod()
