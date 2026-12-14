"""Phase-0 harvester — OBELiX solid-state-electrolyte KG (id="obelix").

Source
------
OBELiX — "An Experimental Ionic Conductivity Dataset for Solid State
Electrolytes", NRC / Mila.  https://github.com/NRC-Mila/OBELiX
File used: `data/downloads/all.csv` (599 records, the full released dataset).

Licence (verified 2026-07-18 from the repository's LICENSE / README):
CC-BY-4.0 — "OBELiX ... is licensed under a Creative Commons Attribution 4.0
International License."  Attribution: National Research Council Canada / Mila.

Every record is an EXPERIMENTALLY measured room-temperature ionic conductivity of
a solid Li-ion electrolyte, hand-checked against the primary publication (each
row carries that publication's DOI) and matched to a crystal structure
(lattice parameters, space group, Z, and where available an ICSD id).

Size caveat
-----------
599 records → ~7k triples.  This trips `validate_kg.py`'s "only N triples" warning
and that is FINE and intentional: OBELiX is small because hand-verified
experimental ionic conductivity is rare.  It is NOT padded to hit a size target.

KG design
---------
Composition is the material node; each row is a reified MEASUREMENT, because the
same composition is measured in several papers and because OBELiX distinguishes
total from bulk (grain-interior) conductivity — a condition that must not be
baked into relation ids (harvest conventions §4):

    (Material)-[contains_element]->(Element)          elemental bridge (shared elem: namespace)
    (Material)-[has_space_group]->(Class)             `class:spacegroup_<symbol>`, the
                                                     same id convention the qmof KG uses
    (Material)-[has_crystal_system]->(Class)          derived from the space-group number
    (Material)-[in_structural_family]->(Class)        NASICON / LISICON / garnet / ...
    (Material)-[has_formula_units_per_cell]->(Class)  Z
    (Material)-[has_unit_cell_volume]->(Bin)          computed from a,b,c,alpha,beta,gamma
    (Material)-[has_measurement]->(Measurement)
    (Measurement)-[measures_property]->(Class)        ionic / total ionic / bulk ionic conductivity
    (Measurement)-[has_value_bin]->(Bin)
    (Measurement)-[value_is_upper_bound]->(Class)     only for the 37 '<1E-10'-style entries

Binning
-------
* ionic conductivity — PHYSICAL DECADES of S/cm spanning the community's own
  scale (<1e-12 insulating ... >1e-3 superionic).  Log decades, not quantiles,
  because the field reads solid electrolytes in orders of magnitude.
* unit-cell volume — quartiles of this KG's own distribution (no canonical edges).

37 records report an upper bound ('<1E-10', '<1E-8').  The bound is placed in the
decade it falls in AND flagged with `value_is_upper_bound`, rather than being
silently treated as a measured value or dropped.

Provenance / year / doi
-----------------------
provenance = "obelix#<ID>" (OBELiX's own 3-character record id).
doi = the primary-publication DOI of that record (100 % coverage; where OBELiX
lists several pipe-separated DOIs the first is used).  The CSV has no publication
year field, so `year` is omitted rather than back-derived from the DOI.

Run:
    python -m data_pipeline.harvest_obelix
"""
from __future__ import annotations

import math
import os
import re

import numpy as np
import pandas as pd

try:
    import requests
except Exception:  # pragma: no cover
    requests = None

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
PROC = os.path.join(DATA_ROOT, "processed")
RAW = os.path.join(DATA_ROOT, "raw")

_KG = "obelix"
_RAW_DIR = os.path.join(RAW, _KG)
_CSV = os.path.join(_RAW_DIR, "all.csv")
_OUT_DIR = os.path.join(PROC, _KG)
_URL = "https://raw.githubusercontent.com/NRC-Mila/OBELiX/main/data/downloads/all.csv"

COLUMNS = ["head_id", "relation_id", "tail_id",
           "head_text", "relation_text", "tail_text",
           "head_type", "tail_type", "source_domain", "provenance", "doi"]


def download() -> None:
    os.makedirs(_RAW_DIR, exist_ok=True)
    if os.path.exists(_CSV) and os.path.getsize(_CSV) > 10_000:
        return
    if requests is None:
        raise RuntimeError("requests unavailable and all.csv not cached")
    r = requests.get(_URL, timeout=120)
    r.raise_for_status()
    with open(_CSV, "wb") as f:
        f.write(r.content)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _slug(s) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(s).lower().replace("-", "neg")).strip("_")


def _id_slug(s) -> str:
    """Slug for a chemical formula / symbol: keep it readable, keep '-' out of trouble."""
    return re.sub(r"[^a-z0-9.+-]+", "_", str(s).strip().lower()).strip("_")


def _symbol_slug(s) -> str:
    """Crystallographic symbol -> id fragment: lowercase, whitespace removed, but
    '-' and '/' PRESERVED ('P -1' -> 'p-1', 'P21/c' -> 'p21/c').  Squashing those
    would merge distinct space groups and would not join the qmof KG, which uses
    the same convention."""
    return re.sub(r"[^a-z0-9/_.-]+", "", str(s).strip().lower())


_FORMULA_RE = re.compile(r"([A-Z][a-z]?)")

# ionic conductivity, log decades of S/cm
_SIGMA_EDGES = [-np.inf, 1e-12, 1e-10, 1e-8, 1e-6, 1e-5, 1e-4, 1e-3, np.inf]
_SIGMA_LABELS = [("0", "1e-12"), ("1e-12", "1e-10"), ("1e-10", "1e-8"),
                 ("1e-8", "1e-6"), ("1e-6", "1e-5"), ("1e-5", "1e-4"),
                 ("1e-4", "1e-3"), ("1e-3", "max")]

# International Tables space-group number -> crystal system
_SYSTEMS = [(2, "triclinic"), (15, "monoclinic"), (74, "orthorhombic"),
            (142, "tetragonal"), (167, "trigonal"), (194, "hexagonal"),
            (230, "cubic")]


def _crystal_system(n):
    try:
        n = int(float(n))
    except (TypeError, ValueError):
        return None
    for hi, name in _SYSTEMS:
        if n <= hi:
            return name
    return None


def _sigma_bin(v: float):
    if v is None or not np.isfinite(v):
        return None, None
    i = int(np.searchsorted(_SIGMA_EDGES[1:-1], v, side="right"))
    lo, hi = _SIGMA_LABELS[i]
    return (f"bin:ionic_conductivity_{_slug(lo)}_{_slug(hi)}_s_cm",
            f"ionic conductivity {lo} to {hi} S/cm")


def _cell_volume(a, b, c, al, be, ga):
    """Triclinic (general) unit-cell volume in A^3."""
    try:
        a, b, c = float(a), float(b), float(c)
        al, be, ga = (math.radians(float(x)) for x in (al, be, ga))
    except (TypeError, ValueError):
        return np.nan
    t = (1 - math.cos(al) ** 2 - math.cos(be) ** 2 - math.cos(ga) ** 2
         + 2 * math.cos(al) * math.cos(be) * math.cos(ga))
    return a * b * c * math.sqrt(t) if t > 0 else np.nan


def _sig(x: float) -> str:
    if x == 0:
        return "0"
    a = abs(x)
    d = 2 if a >= 10 else (3 if a >= 1 else 4)
    return f"{x:.{d}g}".replace("+", "").replace("e0", "e")


def quantile_bins(series: pd.Series, prop: str, unit: str, n: int = 4):
    v = pd.to_numeric(series, errors="coerce")
    edges = np.unique(np.nanquantile(v.dropna(), np.linspace(0, 1, n + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    lab_lo = [_sig(e) for e in edges[:-1]]
    lab_hi = [_sig(e) for e in edges[1:]]
    lab_lo[0], lab_hi[-1] = "min", "max"
    idx = pd.cut(v, bins=edges, labels=False, include_lowest=True)
    uslug = re.sub(r"[^a-z0-9]+", "_", unit.lower()).strip("_")
    pretty = prop.replace("_", " ")
    ids, texts = [], []
    for i in idx:
        if pd.isna(i):
            ids.append(None); texts.append(None); continue
        lo, hi = lab_lo[int(i)], lab_hi[int(i)]
        ids.append(f"bin:{prop}_{_slug(lo)}_{_slug(hi)}_{uslug}")
        texts.append(f"{pretty} below {hi} {unit}" if lo == "min" else
                     f"{pretty} above {lo} {unit}" if hi == "max" else
                     f"{pretty} {lo} to {hi} {unit}")
    return ids, texts


# (column, property class id, property text)
_CONDUCTIVITIES = [
    ("Ionic conductivity (S cm-1)", "ionic_conductivity", "ionic conductivity"),
    ("IC (Total)", "total_ionic_conductivity", "total ionic conductivity"),
    ("IC (Bulk)", "bulk_ionic_conductivity", "bulk ionic conductivity"),
]


def parse() -> pd.DataFrame:
    o = pd.read_csv(_CSV, dtype=str)
    # itertuples mangles column names with spaces into positional _1/_7/... which is
    # brittle if upstream ever reorders columns; rename explicitly instead.
    o = o.rename(columns={"Reduced Composition": "comp", "Space group": "sg",
                          "Space group #": "sgnum", "Family": "family", "Z": "z",
                          "DOI": "doi", "ID": "rec"})
    vol = pd.Series([_cell_volume(*r) for r in
                     o[["a", "b", "c", "alpha", "beta", "gamma"]].itertuples(index=False)])
    vol_ids, vol_texts = quantile_bins(vol, "unit_cell_volume", "A3")

    rows: list[tuple] = []

    def emit(hid, htext, rid, rtext, tid, ttext, htype, ttype, prov, doi):
        rows.append((hid, rid, tid, htext, rtext, ttext, htype, ttype, _KG, prov, doi))

    for n, r in enumerate(o.itertuples(index=False)):
        comp = str(r.comp).strip()
        rec = str(r.rec).strip()
        hid, htext = f"mat:{_id_slug(comp)}", comp
        prov = f"obelix#{rec}"
        doi = str(r.doi or "").split("|")[0].strip()
        doi = "" if doi in ("", "nan") else doi

        for e in dict.fromkeys(_FORMULA_RE.findall(comp)):
            emit(hid, htext, "contains_element", "contains element",
                 f"elem:{e.lower()}", e, "Material", "Element", prov, doi)

        sg = str(r.sg or "").strip()
        if sg and sg != "nan":
            emit(hid, htext, "has_space_group", "has space group",
                 f"class:spacegroup_{_symbol_slug(sg)}", f"space group {sg}",
                 "Material", "Class", prov, doi)
        cs = _crystal_system(r.sgnum)
        if cs:
            emit(hid, htext, "has_crystal_system", "has crystal system",
                 f"class:crystal_system_{cs}", cs, "Material", "Class", prov, doi)

        fam = str(r.family or "").strip()
        if fam and fam != "nan":
            emit(hid, htext, "in_structural_family", "in structural family",
                 f"class:family_{_slug(fam)}", f"{fam} family", "Material", "Class", prov, doi)

        z = str(r.z or "").strip()
        if z and z != "nan":
            emit(hid, htext, "has_formula_units_per_cell", "has formula units per cell",
                 f"class:z_{_slug(z)}", f"Z = {z}", "Material", "Class", prov, doi)

        if vol_ids[n] is not None:
            emit(hid, htext, "has_unit_cell_volume", "has unit cell volume",
                 vol_ids[n], vol_texts[n], "Material", "Bin", prov, doi)

        for col, pid, ptext in _CONDUCTIVITIES:
            raw = str(o.iloc[n][col] or "").strip()
            if not raw or raw == "nan":
                continue
            bound = raw.startswith("<")
            try:
                val = float(raw.lstrip("<>").strip())
            except ValueError:
                continue
            bid, btext = _sigma_bin(val)
            if bid is None:
                continue
            mid = f"meas:obelix_{rec.lower()}_{pid}"
            mtext = f"OBELiX {ptext} measurement {rec}"
            emit(hid, htext, "has_measurement", "has measurement",
                 mid, mtext, "Material", "Measurement", prov, doi)
            emit(mid, mtext, "measures_property", "measures property",
                 f"class:{pid}", ptext, "Measurement", "Class", prov, doi)
            emit(mid, mtext, "has_value_bin", "has value bin",
                 bid, btext, "Measurement", "Bin", prov, doi)
            if bound:
                emit(mid, mtext, "value_is_upper_bound", "value is upper bound",
                     "class:upper_bound", "reported as an upper bound",
                     "Measurement", "Class", prov, doi)

    out = pd.DataFrame(rows, columns=COLUMNS)
    out = out[out.head_id != out.tail_id]
    out = out.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    return out


def _write(df: pd.DataFrame):
    os.makedirs(_OUT_DIR, exist_ok=True)
    df.to_parquet(os.path.join(_OUT_DIR, "triples.parquet"), index=False)
    ent = pd.concat([
        df[["head_id", "head_text", "head_type"]].rename(
            columns={"head_id": "id", "head_text": "text", "head_type": "type"}),
        df[["tail_id", "tail_text", "tail_type"]].rename(
            columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"}),
    ], ignore_index=True).drop_duplicates(subset="id").sort_values("id")
    ent.to_csv(os.path.join(_OUT_DIR, "entities.tsv"), sep="\t", index=False)
    rel = (df[["relation_id", "relation_text"]].drop_duplicates(subset="relation_id")
           .sort_values("relation_id"))
    rel.to_csv(os.path.join(_OUT_DIR, "relations.tsv"), sep="\t", index=False)
    return ent, rel


def harvest_obelix() -> None:
    download()
    df = parse()
    assert len(df) > 0
    ent, rel = _write(df)
    print(f"[obelix] triples={len(df):,}  entities={len(ent):,}  relations={len(rel)}"
          f"  doi coverage {100*(df.doi != '').mean():.0f}%")
    print(df["relation_id"].value_counts().to_string())


if __name__ == "__main__":
    harvest_obelix()
