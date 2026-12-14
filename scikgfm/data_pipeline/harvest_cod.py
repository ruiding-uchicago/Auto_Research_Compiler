"""Phase 0 — cod harvest (Crystallography Open Database, CC0).

Independent EXPERIMENTAL crystal source (not DFT) for the transferability
gradient.  COD (https://www.crystallography.net/cod/) holds ~535 k curated CIF
entries of experimentally determined small-molecule / inorganic / mineral /
metal-organic crystal structures.

Access strategy
---------------
The COD REST endpoint

    https://www.crystallography.net/cod/result.php?year=<Y>&format=csv

returns the *full ``data`` table row* for every entry published in year <Y>,
as CSV, WITHOUT needing to download+parse each CIF.  The server-side query
already filters to clean records:

    (status is null or status != 'retracted') AND duplicateof IS NULL AND
    (status is NULL or status != 'errors') AND (method is NULL or method != 'theoretical')

i.e. retracted / error / duplicate / *theoretical* rows are excluded — leaving
experimentally determined structures only.  Each row carries everything we
need for the KG: COD id (``file``), chemical ``formula``, space-group symbol
(``sg``) and number (``sgNumber``), ``journal``, ``year`` and ``doi``.

We harvest one CSV per publication year (1913..present), cache each under
``data/raw/cod/by_year/<Y>.csv`` and REUSE on retry, then concatenate to a
full metadata table (~500 k rows).  Because the full DB is >200 k, we take a
REPRESENTATIVE subset by uniform stride over COD id (spans the whole id range
== the whole chemistry/time space) sized so the resulting KG stays inside the
5 k–200 k triple budget.

Graph model (per crystal record)
--------------------------------
    (crystal)-[contains_element]->(Element)          one per distinct element
    (crystal)-[has_space_group]->(SpaceGroup)        Hermann-Mauguin symbol
    (crystal)-[has_crystal_system]->(CrystalSystem)  derived from sgNumber
    (crystal)-[published_in]->(Journal)              if journal present
    (crystal)-[has_cell_volume]->(Value)             unit-cell volume, binned

Every edge carries source_domain="cod", provenance="cod#<id>", and the record's
``year`` / ``doi`` (blank, never fabricated, when absent).

Outputs (additive; only touches data/{raw,processed}/cod/):
    data/processed/cod/triples.parquet   (12 cols, matches battery schema)
    data/processed/cod/entities.tsv      (id, text, type)
    data/processed/cod/relations.tsv     (relation_id, relation_text)

Run:
    python -m data_pipeline.harvest_cod
"""
from __future__ import annotations

import os
import re
import time
import urllib.request

import pandas as pd

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
PROC = os.path.join(DATA_ROOT, "processed", "cod")
RAW = os.path.join(DATA_ROOT, "raw", "cod")
_BY_YEAR = os.path.join(RAW, "by_year")
_COMBINED = os.path.join(RAW, "cod_metadata.csv")

os.makedirs(_BY_YEAR, exist_ok=True)
os.makedirs(PROC, exist_ok=True)

_BASE = "https://www.crystallography.net/cod/result.php"
_MAILTO = os.environ.get("SCIKGFM_CONTACT_EMAIL", "")

_YEAR_MIN = 1913
_YEAR_MAX = 2026

# Keep the KG a representative subset inside the triple budget.
_MAX_TRIPLES = 195_000

# ---------------------------------------------------------------------------
# Chemistry helpers
# ---------------------------------------------------------------------------
_ELEMENTS = {
    "H", "He", "Li", "Be", "B", "C", "N", "O", "F", "Ne", "Na", "Mg", "Al",
    "Si", "P", "S", "Cl", "Ar", "K", "Ca", "Sc", "Ti", "V", "Cr", "Mn", "Fe",
    "Co", "Ni", "Cu", "Zn", "Ga", "Ge", "As", "Se", "Br", "Kr", "Rb", "Sr",
    "Y", "Zr", "Nb", "Mo", "Tc", "Ru", "Rh", "Pd", "Ag", "Cd", "In", "Sn",
    "Sb", "Te", "I", "Xe", "Cs", "Ba", "La", "Ce", "Pr", "Nd", "Pm", "Sm",
    "Eu", "Gd", "Tb", "Dy", "Ho", "Er", "Tm", "Yb", "Lu", "Hf", "Ta", "W",
    "Re", "Os", "Ir", "Pt", "Au", "Hg", "Tl", "Pb", "Bi", "Po", "At", "Rn",
    "Fr", "Ra", "Ac", "Th", "Pa", "U", "Np", "Pu", "Am", "Cm", "Bk", "Cf",
    "Es", "Fm", "Md", "No", "Lr",
}
_TOKEN_RE = re.compile(r"([A-Z][a-z]?)")


def _parse_elements(formula: str) -> list[str]:
    """Return the distinct valid element symbols in a COD formula string.

    COD formulas look like ``- C2 H6 O -`` or ``H2 O1``; we extract the
    leading element-symbol of each whitespace token and keep only real
    elements (guards against junk / charge tokens)."""
    if not formula:
        return []
    seen: list[str] = []
    for tok in formula.replace("-", " ").split():
        m = _TOKEN_RE.match(tok)
        if not m:
            continue
        sym = m.group(1)
        if sym in _ELEMENTS and sym not in seen:
            seen.append(sym)
    return seen


def _crystal_system(sg_number: str) -> str:
    """Map a space-group number (1..230) to its crystal system."""
    try:
        n = int(float(sg_number))
    except (TypeError, ValueError):
        return ""
    if 1 <= n <= 2:
        return "triclinic"
    if 3 <= n <= 15:
        return "monoclinic"
    if 16 <= n <= 74:
        return "orthorhombic"
    if 75 <= n <= 142:
        return "tetragonal"
    if 143 <= n <= 167:
        return "trigonal"
    if 168 <= n <= 194:
        return "hexagonal"
    if 195 <= n <= 230:
        return "cubic"
    return ""


def _volume_class(vol: str) -> str:
    """Bin unit-cell volume (Å³) into readable size classes."""
    try:
        v = float(vol)
    except (TypeError, ValueError):
        return ""
    if v <= 0:
        return ""
    if v < 200:
        return "very-small"
    if v < 500:
        return "small"
    if v < 1000:
        return "medium"
    if v < 3000:
        return "large"
    return "very-large"


def _slug(text: str, maxlen: int = 80) -> str:
    """Lowercase, collapse to a compact id-safe token.

    The minus sign carries meaning in Hermann-Mauguin space-group symbols
    (it marks an inversion axis, e.g. ``P -1`` vs ``P 1``, ``P -3`` vs
    ``P 3``).  We therefore encode ``-`` as a distinct ``bar`` token BEFORE
    collapsing the remaining separators, so that a minus and a space never
    map to the same character and crystallographically distinct symbols keep
    distinct ids (each id -> exactly one text)."""
    s = text.strip().lower()
    s = s.replace("-", " bar ")  # inversion/minus marker, kept distinct from space
    s = re.sub(r"[^a-z0-9]+", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s[:maxlen]


# ---------------------------------------------------------------------------
# Download: one CSV per publication year, cached + reused
# ---------------------------------------------------------------------------
def _fetch_year(year: int) -> str:
    """Return path to the cached CSV for <year>, downloading if absent."""
    path = os.path.join(_BY_YEAR, f"{year}.csv")
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    url = f"{_BASE}?year={year}&format=csv"
    req = urllib.request.Request(url, headers={"User-Agent": f"KGFM-harvest ({_MAILTO})"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            with open(path, "wb") as f:
                f.write(data)
            return path
        except Exception as e:  # noqa: BLE001
            if attempt == 3:
                print(f"  [warn] year {year} failed after retries: {e}")
                return ""
            time.sleep(2 * (attempt + 1))
    return ""


def _download_all() -> pd.DataFrame:
    """Fetch (cached) every year CSV and return the combined metadata table."""
    if os.path.exists(_COMBINED) and os.path.getsize(_COMBINED) > 0:
        print(f"  Reusing combined metadata: {_COMBINED}")
        return pd.read_csv(_COMBINED, dtype=str, low_memory=False)

    frames: list[pd.DataFrame] = []
    for year in range(_YEAR_MIN, _YEAR_MAX + 1):
        path = _fetch_year(year)
        if not path:
            continue
        try:
            d = pd.read_csv(path, comment="#", dtype=str, low_memory=False)
        except Exception:  # noqa: BLE001  (empty year → no rows)
            continue
        if len(d):
            frames.append(d)
        print(f"  year {year}: {len(d):>6} rows", flush=True)
    df = pd.concat(frames, ignore_index=True)
    df.to_csv(_COMBINED, index=False)
    print(f"  Combined metadata cached: {_COMBINED} ({len(df)} rows)")
    return df


# ---------------------------------------------------------------------------
# Representative subset
# ---------------------------------------------------------------------------
def _estimate_edges_per_record(df: pd.DataFrame, n: int = 4000) -> float:
    sample = df.head(n)
    total = 0
    for _, r in sample.iterrows():
        e = len(_parse_elements(str(r.get("formula", ""))))
        if str(r.get("sg", "")).strip():
            e += 1
        if _crystal_system(r.get("sgNumber", "")):
            e += 1
        if str(r.get("journal", "")).strip():
            e += 1
        if _volume_class(r.get("vol", "")):
            e += 1
        total += e
    return total / max(1, len(sample))


def _select_representative(df: pd.DataFrame) -> pd.DataFrame:
    """Uniform stride over COD id → representative subset within triple budget."""
    df = df.copy()
    df["_id"] = pd.to_numeric(df["file"], errors="coerce")
    df = df.dropna(subset=["_id"]).drop_duplicates(subset=["_id"])
    df = df.sort_values("_id").reset_index(drop=True)
    n_total = len(df)

    per = _estimate_edges_per_record(df)
    target_records = int(_MAX_TRIPLES / max(1.0, per))
    print(f"  full clean records: {n_total} | ~{per:.2f} edges/record "
          f"| target records: {target_records}")

    if n_total <= target_records:
        return df.drop(columns=["_id"])
    stride = n_total / target_records
    idx = [int(round(i * stride)) for i in range(target_records)]
    idx = sorted({i for i in idx if 0 <= i < n_total})
    return df.iloc[idx].drop(columns=["_id"])


# ---------------------------------------------------------------------------
# Build triples
# ---------------------------------------------------------------------------
_REL = {
    "contains_element": "contains element",
    "has_space_group": "has space group",
    "has_crystal_system": "has crystal system",
    "published_in": "published in",
    "has_cell_volume": "has cell volume",
}


def _clean_formula(formula: str) -> str:
    return re.sub(r"\s+", " ", str(formula).replace("-", " ")).strip()


def _build(df: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    for _, r in df.iterrows():
        cod_id = str(r["file"]).strip()
        if not cod_id:
            continue
        formula = _clean_formula(r.get("formula", ""))
        head_id = f"cryst:{cod_id}"
        head_text = formula if formula else cod_id
        prov = f"cod#{cod_id}"
        year = str(r.get("year", "") or "").strip()
        if year in ("nan", "0"):
            year = ""
        doi = str(r.get("doi", "") or "").strip()
        if doi.lower() == "nan":
            doi = ""

        def emit(rel, tail_id, tail_text, tail_type):
            rows.append(dict(
                head_id=head_id, relation_id=rel, tail_id=tail_id,
                head_text=head_text, relation_text=_REL[rel], tail_text=tail_text,
                head_type="Crystal", tail_type=tail_type,
                source_domain="cod", provenance=prov, year=year, doi=doi,
            ))

        # elements
        for sym in _parse_elements(r.get("formula", "")):
            emit("contains_element", f"element:{sym.lower()}", sym, "Element")

        # space group
        sg = str(r.get("sg", "") or "").strip()
        if sg and sg.lower() != "nan":
            emit("has_space_group", f"sg:{_slug(sg)}", sg, "SpaceGroup")

        # crystal system
        system = _crystal_system(r.get("sgNumber", ""))
        if system:
            emit("has_crystal_system", f"system:{system}", system, "CrystalSystem")

        # journal
        journal = str(r.get("journal", "") or "").strip()
        if journal and journal.lower() != "nan":
            emit("published_in", f"journal:{_slug(journal)}", journal, "Journal")

        # cell volume class
        vclass = _volume_class(r.get("vol", ""))
        if vclass:
            emit("has_cell_volume", f"volume_class:{vclass}", vclass, "Value")

    return pd.DataFrame(rows)


def _canonicalize_text(triples: pd.DataFrame) -> pd.DataFrame:
    """Force every entity id to map to exactly ONE text everywhere.

    Different source spellings can normalise to the same id (e.g. the journals
    'ACS Nano' / 'ACS nano', or case/punctuation variants of the same title).
    Left unchecked, the same id would carry multiple ``*_text`` values across
    rows, which conflicts with entities.tsv (one text per id) and merges what
    should be a single entity into inconsistent labels.  We therefore pick a
    single canonical text per id (the most frequent spelling, lexicographic
    tie-break) and rewrite both head and tail text columns to it.  ids across
    the head/tail namespaces never overlap (cryst: vs element:/sg:/system:/
    journal:/volume_class:), so a single global map is unambiguous."""
    pairs = pd.concat([
        triples[["head_id", "head_text"]].rename(columns={"head_id": "id", "head_text": "text"}),
        triples[["tail_id", "tail_text"]].rename(columns={"tail_id": "id", "tail_text": "text"}),
    ], ignore_index=True)
    # most frequent spelling per id, deterministic lexicographic tie-break
    counts = (pairs.groupby(["id", "text"]).size().reset_index(name="n")
              .sort_values(["id", "n", "text"], ascending=[True, False, True]))
    canon = counts.drop_duplicates(subset=["id"], keep="first").set_index("id")["text"].to_dict()
    triples = triples.copy()
    triples["head_text"] = triples["head_id"].map(canon)
    triples["tail_text"] = triples["tail_id"].map(canon)
    return triples


def harvest_cod() -> None:
    meta = _download_all()
    print(f"  raw combined rows: {len(meta)}")

    subset = _select_representative(meta)
    print(f"  selected records: {len(subset)}")

    triples = _build(subset)
    triples = _canonicalize_text(triples)  # one text per id (entities-consistency)

    # If we still overshoot (edge estimate was low), trim whole crystals off
    # the tail so we never split a crystal's edge set.
    if len(triples) > _MAX_TRIPLES:
        keep_heads: list[str] = []
        running = 0
        for hid, grp in triples.groupby("head_id", sort=False):
            if running + len(grp) > _MAX_TRIPLES:
                break
            keep_heads.append(hid)
            running += len(grp)
        triples = triples[triples["head_id"].isin(set(keep_heads))].reset_index(drop=True)

    # enforce column order / dtypes to match battery schema
    cols = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
            "tail_text", "head_type", "tail_type", "source_domain",
            "provenance", "year", "doi"]
    triples = triples[cols]
    for c in cols:
        triples[c] = triples[c].astype(str).fillna("")

    assert triples["head_type"].str.len().gt(0).all(), "head_type must be populated"
    assert triples["tail_type"].str.len().gt(0).all(), "tail_type must be populated"
    assert 5_000 <= len(triples) <= 200_000, f"triple count {len(triples)} out of budget"

    # -- entities -------------------------------------------------------------
    heads = triples[["head_id", "head_text", "head_type"]].rename(
        columns={"head_id": "id", "head_text": "text", "head_type": "type"})
    tails = triples[["tail_id", "tail_text", "tail_type"]].rename(
        columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"})
    ents = pd.concat([heads, tails], ignore_index=True).drop_duplicates(
        subset=["id"]).sort_values("id").reset_index(drop=True)

    # -- relations ------------------------------------------------------------
    rels = (triples[["relation_id", "relation_text"]]
            .drop_duplicates().sort_values("relation_id").reset_index(drop=True))

    # -- write ----------------------------------------------------------------
    triples.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    # -- report ---------------------------------------------------------------
    n_cryst = triples["head_id"].nunique()
    yr_n = triples["year"].str.len().gt(0).sum()
    doi_n = triples["doi"].str.len().gt(0).sum()
    print(
        f"[cod] {len(triples)} triples | {n_cryst} crystals | "
        f"{len(ents)} entities | {len(rels)} relations | "
        f"year {100*yr_n/len(triples):.0f}% | doi {100*doi_n/len(triples):.0f}%"
    )
    print("  relations: " + ", ".join(rels["relation_id"].tolist()))
    print("  types: " + ", ".join(sorted(ents["type"].unique())))


if __name__ == "__main__":
    harvest_cod()
