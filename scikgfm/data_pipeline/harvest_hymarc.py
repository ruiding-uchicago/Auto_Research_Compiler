"""Phase-0 harvester — HyMARC hydrogen-storage materials KG (id="hymarc").

Source
------
HyMARC (Hydrogen Materials Advanced Research Consortium) Data Hub, the
"HydStorMatDB" collection.  The comprehensive table is HydPark — the legacy
DOE Hydride Information Center database of ~2.7k metal-hydride / complex-hydride
records with hydrogen capacity, enthalpy of formation, desorption temperature
and equilibrium pressure.

    dataset ad580d95-e7e2-4ef4-a7f6-3b2f91a96eba
    resource 775e172f-9827-44bb-aebe-f5ae488d0419  (hydstormatdb-hydpark.csv)

The live datahub.hymarc.org CKAN site was migrated in 2026 to a JS single-page
app (datahub-hymarc.nlr.gov) whose old /download/*.csv URLs now 404 and whose
new API is not publicly documented.  The HydPark CSV is recovered from the
Internet Archive snapshot 20240708162849 (HTTP 200), which serves the byte-exact
original file.  It is cached under data/raw/hymarc/hydpark.csv and reused on
retry.  The three sibling files (chemicals / adsorbents / reversible_hydrides)
were never archived and are unreachable behind the new SPA, so they are not used.

KG design (entity-attribute-value, binned to shared category nodes)
-------------------------------------------------------------------
Each HydPark row is one material (composition_formula):

    (Material)-[member_of_class]->(MaterialClass)          material_class
    (Material)-[has_hydrogen_capacity]->(CapacityClass)    hydrogen_weight_percent
    (Material)-[has_enthalpy_of_formation]->(EnthalpyClass)heat_of_formation (kJ/mol)
    (Material)-[desorbs_at_temperature]->(TemperatureRange)temperature (deg C)
    (Material)-[has_equilibrium_pressure]->(PressureClass) pressure (atm)

Continuous properties are binned into readable, domain-meaningful classes so
tail nodes are shared across materials (useful for KGE).  Values corrupted by
the well-known Excel auto-date bug (e.g. pressure "5-Mar") carry alphabetic
characters and are dropped rather than guessed — no fabrication.

Provenance / year
-----------------
provenance = "hymarc#hydpark-<item_number>".
year is parsed from the free-text author_year field (e.g. "Lupu, 1982"), which
has 100 % coverage (1949-2002).  No DOI is present in the source, so doi="".

Run:
    python -m data_pipeline.harvest_hymarc
"""
from __future__ import annotations

import os
import re

import numpy as np
import pandas as pd

try:
    import requests
except Exception:  # pragma: no cover
    requests = None

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
PROC = os.path.join(DATA_ROOT, "processed")
RAW = os.path.join(DATA_ROOT, "raw")

_KG = "hymarc"
_RAW_DIR = os.path.join(RAW, _KG)
_RAW_CSV = os.path.join(_RAW_DIR, "hydpark.csv")
_OUT_DIR = os.path.join(PROC, _KG)

# Internet Archive snapshot of the original HyMARC HydPark CSV (HTTP 200).
_WAYBACK_URL = (
    "https://web.archive.org/web/20240708162849id_/"
    "https://datahub.hymarc.org/dataset/ad580d95-e7e2-4ef4-a7f6-3b2f91a96eba/"
    "resource/775e172f-9827-44bb-aebe-f5ae488d0419/download/hydstormatdb-hydpark.csv"
)

COLUMNS = [
    "head_id", "relation_id", "tail_id",
    "head_text", "relation_text", "tail_text",
    "head_type", "tail_type",
    "source_domain", "provenance", "year", "doi",
]

# ---------------------------------------------------------------------------
# Download (cache + reuse)
# ---------------------------------------------------------------------------

def download() -> None:
    os.makedirs(_RAW_DIR, exist_ok=True)
    if os.path.exists(_RAW_CSV) and os.path.getsize(_RAW_CSV) > 10_000:
        return
    if requests is None:
        raise RuntimeError("requests not available and CSV not cached")
    r = requests.get(_WAYBACK_URL, timeout=120)
    r.raise_for_status()
    with open(_RAW_CSV, "wb") as f:
        f.write(r.content)


# ---------------------------------------------------------------------------
# Value parsing / binning
# ---------------------------------------------------------------------------

def _num(x) -> float:
    """Parse a numeric cell; average of a 'a - b' range. NaN if it contains
    letters (text / Excel auto-date corruption) or no digits."""
    if pd.isna(x):
        return np.nan
    s = str(x).strip()
    if not s or re.search(r"[A-Za-z]", s):
        return np.nan
    nums = re.findall(r"-?\d+\.?\d*", s)
    if not nums:
        return np.nan
    vals = [float(z) for z in nums]
    return sum(vals) / len(vals)


def _capacity(v: float):
    if pd.isna(v):
        return None
    if v < 1:
        return "very-low"
    if v < 2:
        return "low"
    if v < 4:
        return "moderate"
    if v < 6:
        return "high"
    return "very-high"


def _enthalpy(v: float):
    """Absolute magnitude of formation enthalpy in kJ/mol -> hydride stability."""
    if pd.isna(v):
        return None
    a = abs(v)
    if a < 30:
        return "weak"
    if a < 50:
        return "moderate"
    if a < 75:
        return "strong"
    return "very-strong"


def _temperature(v: float):
    if pd.isna(v):
        return None
    if v < 100:
        return "low-T(<100C)"
    if v < 300:
        return "mid-T(100-300C)"
    if v < 500:
        return "high-T(300-500C)"
    return "very-high-T(>500C)"


def _pressure(v: float):
    if pd.isna(v):
        return None
    if v < 1:
        return "sub-atmospheric(<1atm)"
    if v < 10:
        return "low(1-10atm)"
    if v < 100:
        return "moderate(10-100atm)"
    return "high(>100atm)"


_YEAR_RE = re.compile(r"(1[89]\d{2}|20\d{2})")


def _year(x) -> str:
    if pd.isna(x):
        return ""
    m = _YEAR_RE.search(str(x))
    return m.group(1) if m else ""


# ---------------------------------------------------------------------------
# Build triples
# ---------------------------------------------------------------------------

# (column, relation_id, relation_text, tail_type, tail_prefix, binner)
_ATTRS = [
    ("hydrogen_weight_percent", "has_hydrogen_capacity", "has hydrogen capacity",
     "CapacityClass", "capacity", _capacity),
    ("heat_of_formation", "has_enthalpy_of_formation", "has enthalpy of formation",
     "EnthalpyClass", "enthalpy", _enthalpy),
    ("temperature", "desorbs_at_temperature", "desorbs at temperature",
     "TemperatureRange", "temperature", _temperature),
    ("pressure", "has_equilibrium_pressure", "has equilibrium pressure",
     "PressureClass", "pressure", _pressure),
]


def parse() -> pd.DataFrame:
    df = pd.read_csv(_RAW_CSV)
    df = df[df["composition_formula"].notna()].reset_index(drop=True)

    rows: list[tuple] = []

    def emit(hid, htext, rid, rtext, tid, ttext, htype, ttype, prov, yr):
        rows.append((hid, rid, tid, htext, rtext, ttext, htype, ttype,
                     _KG, prov, yr, ""))

    for _, r in df.iterrows():
        formula = str(r["composition_formula"]).strip()
        hid = f"mat:{formula.lower()}"
        prov = f"hymarc#hydpark-{r['item_number']}"
        yr = _year(r.get("author_year"))

        # material class (categorical, relational entity->entity)
        mclass = r.get("material_class")
        if pd.notna(mclass) and str(mclass).strip():
            c = str(mclass).strip()
            emit(hid, formula, "member_of_class", "member of material class",
                 f"class:{c.lower()}", c, "Material", "MaterialClass", prov, yr)

        # binned numeric attributes -> shared category value nodes
        for col, rid, rtext, ttype, pref, binner in _ATTRS:
            b = binner(_num(r.get(col)))
            if b is None:
                continue
            emit(hid, formula, rid, rtext,
                 f"{pref}:{b}", b, "Material", ttype, prov, yr)

    out = pd.DataFrame(rows, columns=COLUMNS)

    # De-duplicate identical triples: keep the earliest-reported occurrence
    # (smallest year) so provenance points at the first report.
    out["_y"] = pd.to_numeric(out["year"], errors="coerce").fillna(9999).astype(int)
    out = (out.sort_values("_y")
              .drop_duplicates(subset=["head_id", "relation_id", "tail_id"], keep="first")
              .drop(columns="_y")
              .reset_index(drop=True))
    return out


# ---------------------------------------------------------------------------
# Write outputs
# ---------------------------------------------------------------------------

def _write(df: pd.DataFrame) -> None:
    os.makedirs(_OUT_DIR, exist_ok=True)
    df.to_parquet(os.path.join(_OUT_DIR, "triples.parquet"), index=False)

    ent = pd.concat([
        df[["head_id", "head_text", "head_type"]].rename(
            columns={"head_id": "id", "head_text": "text", "head_type": "type"}),
        df[["tail_id", "tail_text", "tail_type"]].rename(
            columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"}),
    ], ignore_index=True).drop_duplicates(subset="id").sort_values("id")
    ent.to_csv(os.path.join(_OUT_DIR, "entities.tsv"), sep="\t", index=False)

    rel = (df[["relation_id", "relation_text"]]
           .drop_duplicates(subset="relation_id")
           .sort_values("relation_id"))
    rel.to_csv(os.path.join(_OUT_DIR, "relations.tsv"), sep="\t", index=False)

    return ent, rel


def harvest_hymarc() -> None:
    download()
    df = parse()
    assert len(df) > 0, "no triples produced"
    for c in COLUMNS:
        assert c in df.columns, f"missing column {c}"
    assert df["head_type"].notna().all() and df["tail_type"].notna().all()

    ent, rel = _write(df)

    yr_n = df["year"].astype(str).str.len().gt(0).sum()
    print(f"[hymarc] triples={len(df)}  entities={len(ent)}  relations={len(rel)}")
    print(f"  year coverage {100*yr_n/len(df):.0f}%  "
          f"span {df.loc[df['year'].str.len().gt(0),'year'].min()}-"
          f"{df.loc[df['year'].str.len().gt(0),'year'].max()}")
    print("  relations:", rel["relation_id"].tolist())
    print(df["relation_id"].value_counts().to_string())


if __name__ == "__main__":
    harvest_hymarc()
