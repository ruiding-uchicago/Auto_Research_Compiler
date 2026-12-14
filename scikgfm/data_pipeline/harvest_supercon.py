"""Phase 0 — SuperCon (NIMS MDR) superconductor KG harvest.

Source: NIMS Materials Data Repository, "MDR SuperCon Datasheet Ver.220808"
        DOI 10.48505/nims.3837 (data)  +  DOI 10.48505/nims.3740 (readme/codebook)
        Landing: https://mdr.nims.go.jp/collections/4c428a0c-d209-4990-ad1f-656d05d1cfe2
        License: CC-BY 4.0.

The datasheet ships the SuperCon "Oxide & Metallic" table as a wide TSV
(``MDR_OAndM.txt``, 33 407 material-sample records x 191 columns, latin-1 / mixed
Shift-JIS text).  Row 0 = column numbers, row 1 = long descriptions, row 2 = short
column codes, rows 3+ = data.  Coded columns (shape/str1/method/tcmeth) are decoded
with the codebook published in ``ReadmeTbl.xlsx`` (transcribed inline below so the
harvest has no spreadsheet dependency at runtime).

Raw files (cached under data/raw/supercon/, re-used on retry):
    MDR_OAndM.txt              main Oxide & Metallic table (from data.zip's sibling)
    ReadmeTbl.xlsx             codebook (shape/structure/method code -> text)
    supercon-mdr-schema.json   dataset metadata (license/version)
Download URLs are recorded in ``_SOURCES`` for reproducibility; ``_ensure_raw``
fetches any missing file with the stdlib (no external deps beyond pandas/pyarrow).

KG model (entity-attribute-value + relational), one head = one material formula:
    (Material) -[contains_element]->        (Element)      from ma1..mj1 + oxygen
    (Material) -[has_critical_temperature]->(Value  tc bin)  recommended Tc, col 'tc'
    (Material) -[has_structure_type]->      (Structure)    col 'str3' (Y123, Bi2212, ..)
    (Material) -[has_sample_form]->         (Class)        col 'shape' decoded
    (Material) -[has_crystal_system]->      (Class)        col 'str1' decoded
    (Material) -[has_preparation_method]->  (Process)      col 'method' decoded

Continuous Tc is binned into readable superconductor classes.  Provenance is per
record (``supercon#<num>``); year comes from the record's 'year' column; no DOI is
attached per record (the table carries only NIMS-internal reference codes) so
``doi`` is left "".  Nothing is fabricated.

Outputs (additive; touches only data/{raw,processed}/supercon/):
    processed/supercon/triples.parquet   12-column schema (matches battery/c2db)
    processed/supercon/entities.tsv      id, text, type
    processed/supercon/relations.tsv     relation_id, relation_text

Run:
    python -m data_pipeline.harvest_supercon
"""
from __future__ import annotations

import hashlib
import os
import re
import urllib.request

import pandas as pd

# The full Oxide & Metallic table yields ~213k triples (> the 200k target ceiling).
# We keep a REPRESENTATIVE, reproducible subset of records (deterministic hash on
# the record id, uniform across the whole DB & all years) to land ~110k triples —
# a real KG, not the entire dump.  Set SUBSAMPLE_PERMILLE=1000 to build the full set.
SUBSAMPLE_PERMILLE = 520   # keep records whose id-hash %1000 < this (~52%)


def _keep_record(num: str) -> bool:
    if SUBSAMPLE_PERMILLE >= 1000:
        return True
    h = int(hashlib.md5(f"supercon#{num}".encode()).hexdigest(), 16)
    return (h % 1000) < SUBSAMPLE_PERMILLE

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "supercon")
PROC = os.path.join(DATA_ROOT, "processed", "supercon")

_OANDM = os.path.join(RAW, "MDR_OAndM.txt")
_CODEBOOK = os.path.join(RAW, "ReadmeTbl.xlsx")

SOURCE_DOMAIN = "supercon"

# Canonical NIMS MDR fileset download URLs (Ver.220808).
_SOURCES = {
    _OANDM: "https://mdrs-external.nims.go.jp/filesets/"
            "871b1990-c5b5-4905-a4f0-8afb55e5d789/download",
    _CODEBOOK: "https://mdrs-external.nims.go.jp/filesets/"
               "28e52e3f-8f92-4656-abb6-354e4cef11a1/download",
    # data.zip (per-sample .dat/.csv figures) — cached for completeness/provenance
    os.path.join(RAW, "data.zip"): "https://mdrs-external.nims.go.jp/filesets/"
                                    "c62f6d3a-bac4-43d6-8ce6-c2c62e481e87/download",
}

# ---------------------------------------------------------------------------
# Codebooks (transcribed from ReadmeTbl.xlsx sheet "Oxide&Metal")
# ---------------------------------------------------------------------------
_SHAPE = {
    "1": "single-phase bulk",
    "2": "multi-phase bulk",
    "3": "single crystal",
    "4": "film",
    "5": "single-crystal film",
}
_CRYSTAL = {
    "1": "cubic", "2": "tetragonal", "3": "orthorhombic", "4": "monoclinic",
    "5": "triclinic", "6": "trigonal", "7": "hexagonal",
}
_METHOD = {
    "1": "powder sintering method", "2": "doctor blade method",
    "4": "extrusion method", "5": "flux method",
    "6": "top seeded solution growth method", "7": "floating zone method",
    "9": "melt-quench method", "11": "sol-gel method",
    "12": "organic acid base method", "13": "suspension method",
    "14": "spray coating method", "15": "plasma spray method",
    "16": "sputter deposition", "17": "vacuum deposition", "18": "CVD method",
    "19": "metal-organic chemical vapor deposition",
    "20": "vapor growth method", "21": "molecular beam epitaxy method",
}

_ELEM_COLS = ["ma1", "mb1", "mc1", "md1", "me1", "mf1", "mg1", "mh1", "mi1",
              "mj1", "mo1"]
_EMPTY = {"", ".", "-", "none", "None", "nan"}

# Real chemical element symbols (+ D = deuterium) — used to reject the handful of
# SuperCon placeholder/dopant-group codes (M, T, Dc, Gs, Ls, Pc, Py, Rr, ...).
_ELEMENTS = set((
    "H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni "
    "Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I "
    "Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt "
    "Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr D"
).split())

# Relations used, in emission order.
RELATIONS = {
    "contains_element": "contains element",
    "has_critical_temperature": "has critical temperature",
    "has_structure_type": "has structure type",
    "has_sample_form": "has sample form",
    "has_crystal_system": "has crystal system",
    "has_preparation_method": "has preparation method",
}


# ---------------------------------------------------------------------------
# Raw download / caching
# ---------------------------------------------------------------------------
def _ensure_raw() -> None:
    os.makedirs(RAW, exist_ok=True)
    for path, url in _SOURCES.items():
        if os.path.exists(path) and os.path.getsize(path) > 0:
            continue
        print(f"[supercon] downloading {os.path.basename(path)} <- {url}")
        req = urllib.request.Request(url, headers={"User-Agent": "kgfm-harvest/1.0"})
        with urllib.request.urlopen(req, timeout=180) as r, open(path, "wb") as fh:
            fh.write(r.read())
    # If someone deleted the raw txt but kept data.zip, we still need OAndM.txt;
    # it is a standalone fileset (not inside data.zip) so the loop above fetches it.


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _slug(text: str) -> str:
    """Lowercase id slug: keep alnum/±./-, collapse whitespace to single '-'."""
    t = text.strip().strip('"').strip().lower()
    t = re.sub(r"\s+", "-", t)
    t = re.sub(r"[^0-9a-z0-9+./\-]", "", t)
    return t.strip("-") or "unknown"


def _tc_class(kelvin: float) -> str | None:
    """Bin recommended Tc (K) into a readable superconductor class."""
    if kelvin <= 0 or kelvin > 600:      # 0 K / obvious garbage -> drop
        return None
    if kelvin < 10:
        return "low-Tc (<10K)"
    if kelvin < 30:
        return "moderate-Tc (10-30K)"
    if kelvin < 77:
        return "high-Tc (30-77K)"
    if kelvin <= 135:
        return "above-LN2 (77-135K)"
    return "record-high-Tc (>135K)"


def _load_oandm() -> tuple[list[str], list[list[str]]]:
    """Return (short_codes, data_rows) from the wide SuperCon TSV."""
    with open(_OANDM, "rb") as fh:
        text = fh.read().decode("latin-1")
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    codes = lines[2].split("\t")           # row 2 = short column codes
    rows = [ln.split("\t") for ln in lines[3:] if ln.strip()]
    return codes, rows


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def harvest_supercon() -> pd.DataFrame:
    _ensure_raw()
    codes, rows = _load_oandm()
    idx = {c: i for i, c in enumerate(codes)}

    def g(row: list[str], col: str) -> str:
        i = idx.get(col, -1)
        if i < 0 or i >= len(row):
            return ""
        v = row[i].strip()
        return "" if v in _EMPTY else v

    triples: list[dict] = []

    def add(hid, rid, tid, ht, rt, tt, hty, tty, prov, year):
        triples.append(dict(
            head_id=hid, relation_id=rid, tail_id=tid,
            head_text=ht, relation_text=rt, tail_text=tt,
            head_type=hty, tail_type=tty,
            source_domain=SOURCE_DOMAIN, provenance=prov,
            year=year, doi="",
        ))

    seen = set()   # (head_id, relation_id, tail_id, provenance) de-dup

    for row in rows:
        num = g(row, "num")
        if not _keep_record(num):
            continue
        formula = g(row, "element") or g(row, "name")
        if not formula:
            continue
        formula = formula.strip('"').strip()
        head_id = "mat:" + _slug(formula)
        prov = f"supercon#{num}" if num else "supercon#?"
        year = g(row, "year")
        if year and not re.fullmatch(r"(18|19|20)\d{2}", year):
            year = ""   # only keep plausible 4-digit years; never fabricate

        def emit(rid, tid, tail_text, tail_type):
            key = (head_id, rid, tid, prov)
            if key in seen:
                return
            seen.add(key)
            add(head_id, rid, tid, formula, RELATIONS[rid], tail_text,
                "Material", tail_type, prov, year)

        # --- elements (relational: Material -> Element) -------------------
        for c in _ELEM_COLS:
            el = g(row, c)
            if not el:
                continue
            # element-name cells are plain symbols (Y, La, Cu, O, ...)
            el = el.strip()
            if el not in _ELEMENTS:      # reject placeholder/dopant-group codes
                continue
            emit("contains_element", "elem:" + el.lower(), el, "Element")

        # --- critical temperature (attribute-value, binned) ---------------
        tc = g(row, "tc")
        if tc:
            try:
                cls = _tc_class(float(tc))
            except ValueError:
                cls = None
            if cls:
                emit("has_critical_temperature", "tc_class:" + _slug(cls),
                     cls, "Value")

        # --- structure type (str3, already human-readable names) ----------
        str3 = g(row, "str3")
        if str3:
            emit("has_structure_type", "structure:" + _slug(str3),
                 str3, "Structure")

        # --- sample form (shape code -> text) -----------------------------
        shp = _SHAPE.get(g(row, "shape"))
        if shp:
            emit("has_sample_form", "sample_form:" + _slug(shp), shp, "Class")

        # --- crystal system (str1 code -> text) ---------------------------
        sys_ = _CRYSTAL.get(g(row, "str1"))
        if sys_:
            emit("has_crystal_system", "crystal_system:" + _slug(sys_),
                 sys_, "Class")

        # --- preparation method (method code -> text) ---------------------
        meth = _METHOD.get(g(row, "method"))
        if meth:
            emit("has_preparation_method", "method:" + _slug(meth),
                 meth, "Process")

    cols = ["head_id", "relation_id", "tail_id", "head_text", "relation_text",
            "tail_text", "head_type", "tail_type", "source_domain",
            "provenance", "year", "doi"]
    df = pd.DataFrame(triples, columns=cols)
    return df


def _write(df: pd.DataFrame) -> None:
    os.makedirs(PROC, exist_ok=True)

    df.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)

    # entities.tsv --------------------------------------------------------
    ent = {}
    for _, r in df[["head_id", "head_text", "head_type"]].iterrows():
        ent.setdefault(r["head_id"], (r["head_text"], r["head_type"]))
    for _, r in df[["tail_id", "tail_text", "tail_type"]].iterrows():
        ent.setdefault(r["tail_id"], (r["tail_text"], r["tail_type"]))
    ent_df = pd.DataFrame(
        [(k, v[0], v[1]) for k, v in ent.items()],
        columns=["id", "text", "type"],
    ).sort_values("id")
    ent_df.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)

    # relations.tsv -------------------------------------------------------
    rel_df = (df[["relation_id", "relation_text"]]
              .drop_duplicates().sort_values("relation_id"))
    rel_df.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    return ent_df, rel_df


def main() -> None:
    df = harvest_supercon()
    assert len(df) > 0, "no triples produced — raw data missing?"
    assert df["head_type"].notna().all() and (df["head_type"] != "").all()
    assert df["tail_type"].notna().all() and (df["tail_type"] != "").all()
    ent_df, rel_df = _write(df)

    by_rel = df["relation_id"].value_counts().to_dict()
    yr = df["year"].str.len().gt(0).sum()
    print(f"[supercon] {len(df)} triples | {len(ent_df)} entities | "
          f"{len(rel_df)} relations | year {yr} ({100*yr/len(df):.0f}%)")
    for k, v in by_rel.items():
        print(f"    {k:28s} {v}")
    print("  entity types:", df["head_type"].value_counts().to_dict(),
          "+ tails", df["tail_type"].value_counts().to_dict())


if __name__ == "__main__":
    main()
