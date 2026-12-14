"""Phase 0 harvest — semiconductor band-gap KG (id="bandgap").

Source
------
Auto-generated Database of Semiconductor Band Gaps, built with
ChemDataExtractor by Dong & Cole (Figshare article 14079863,
DOI 10.6084/m9.figshare.14079863, MIT license).  The archive
``Bandpgap_database_v2.zip`` ships ``Bandgap.csv`` with 100 236 text-mined
records.  Each row carries:

    Name           compound label as written in the paper (e.g. "TiO2")
    Composition    parsed stoichiometry dict  (e.g. "{'Ti':1.0,'O':2.0}")
    Value          band-gap value list in eV/meV (e.g. "[3.2]")
    Raw_unit       reported unit ("eV", "meV", plus parser noise "eV)", ...)
    DOI            source publication DOI (96 248 / 100 236 non-null)
    Temperature_raw_value / _unit   measurement temperature (4 560 rows)

There is NO publication-year column and the DOI string does not encode the
year deterministically for these publishers, so ``year`` is left "" (no
fabrication).  ``doi`` is populated from the row that first reports each edge.

KG schema  (entity-attribute-value + relational)
------------------------------------------------
    (Material)-[has_band_gap]->(bandgap_class)          value binned to eV class
    (Material)-[has_constituent_element]->(Element)     from Composition dict
    (Material)-[measured_at_temperature]->(TemperatureRange)  when T reported

Band-gap classes (eV):
    <0.5 near-zero | 0.5-1.5 narrow | 1.5-2.5 moderate |
    2.5-3.5 wide   | >3.5 ultra-wide

Deduplication: one row per unique (head_id, relation_id, tail_id) triple;
the DOI / provenance recorded is that of the first raw row producing it
(mirrors harvest_battery / harvest_thermoelectric).

Outputs (additive; only touches data/{raw,processed}/bandgap/):
    data/processed/bandgap/triples.parquet   (12 cols)
    data/processed/bandgap/entities.tsv      (id, text, type)
    data/processed/bandgap/relations.tsv     (relation_id, relation_text)

Run:
    python -m data_pipeline.harvest_bandgap
"""
from __future__ import annotations

import ast
import os
import re
import zipfile

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
PROC = os.path.join(DATA_ROOT, "processed", "bandgap")
RAW = os.path.join(DATA_ROOT, "raw", "bandgap")

_ZIP = os.path.join(RAW, "Bandpgap_database_v2.zip")
_CSV = os.path.join(RAW, "Bandpgap_database_v2", "Bandgap.csv")
_FIGSHARE_URL = "https://ndownloader.figshare.com/files/31781996"  # Bandpgap_database_v2.zip

SOURCE_DOMAIN = "bandgap"

# ---------------------------------------------------------------------------
# Relations
# ---------------------------------------------------------------------------
_RELATIONS = {
    "has_band_gap": "has band gap",
    "has_constituent_element": "has constituent element",
    "measured_at_temperature": "measured at temperature",
}

# Real periodic-table symbols only — text-mined Composition dicts also contain
# placeholder tokens ('A','R','X','Me','Ln',...) that must NOT become Element nodes.
_PERIODIC = {
    "H", "He", "Li", "Be", "B", "C", "N", "O", "F", "Ne", "Na", "Mg", "Al",
    "Si", "P", "S", "Cl", "Ar", "K", "Ca", "Sc", "Ti", "V", "Cr", "Mn", "Fe",
    "Co", "Ni", "Cu", "Zn", "Ga", "Ge", "As", "Se", "Br", "Kr", "Rb", "Sr",
    "Y", "Zr", "Nb", "Mo", "Tc", "Ru", "Rh", "Pd", "Ag", "Cd", "In", "Sn",
    "Sb", "Te", "I", "Xe", "Cs", "Ba", "La", "Ce", "Pr", "Nd", "Pm", "Sm",
    "Eu", "Gd", "Tb", "Dy", "Ho", "Er", "Tm", "Yb", "Lu", "Hf", "Ta", "W",
    "Re", "Os", "Ir", "Pt", "Au", "Hg", "Tl", "Pb", "Bi", "Po", "At", "Rn",
    "Fr", "Ra", "Ac", "Th", "Pa", "U", "Np", "Pu", "Am", "Cm", "Bk", "Cf",
    "Es", "Fm", "Md", "No", "Lr", "Rf", "Db", "Sg", "Bh", "Hs", "Mt", "Ds",
    "Rg", "Cn", "Nh", "Fl", "Mc", "Lv", "Ts", "Og",
}


# ---------------------------------------------------------------------------
# Raw acquisition (cached; reused on retry)
# ---------------------------------------------------------------------------
def _ensure_csv() -> str:
    if os.path.exists(_CSV):
        return _CSV
    if not os.path.exists(_ZIP):
        import urllib.request

        os.makedirs(RAW, exist_ok=True)
        print(f"[bandgap] downloading {_FIGSHARE_URL}")
        urllib.request.urlretrieve(_FIGSHARE_URL, _ZIP)
    print(f"[bandgap] extracting Bandgap.csv from {_ZIP}")
    with zipfile.ZipFile(_ZIP) as z:
        z.extract("Bandpgap_database_v2/Bandgap.csv", RAW)
    return _CSV


# ---------------------------------------------------------------------------
# Value / class helpers
# ---------------------------------------------------------------------------
def _parse_value(x) -> float:
    """Mean of the bracketed value list, e.g. '[3.2]' or '[3.1, 3.3]' -> float."""
    try:
        s = str(x).strip().strip("[]")
        parts = [float(t) for t in s.split(",") if t.strip()]
        return sum(parts) / len(parts) if parts else np.nan
    except Exception:
        return np.nan


def _bandgap_class(ev) -> str | None:
    if pd.isna(ev) or ev < 0 or ev > 20:  # >20 eV / negatives = parser noise
        return None
    if ev < 0.5:
        return "near-zero"
    if ev < 1.5:
        return "narrow"
    if ev < 2.5:
        return "moderate"
    if ev < 3.5:
        return "wide"
    return "ultra-wide"


def _temp_class(t, unit) -> str | None:
    if pd.isna(t):
        return None
    u = str(unit).lower()
    if "c" in u and "k" not in u:  # Celsius reported -> Kelvin
        t = t + 273.15
    if t <= 0 or t > 3000:  # physically implausible parse
        return None
    if t < 200:
        return "cryogenic(<200K)"
    if t < 350:
        return "room-T(200-350K)"
    if t < 700:
        return "elevated-T(350-700K)"
    return "high-T(>700K)"


def _norm(name: str) -> str:
    return re.sub(r"\s+", " ", str(name).strip()).lower()


# ---------------------------------------------------------------------------
# Main harvester
# ---------------------------------------------------------------------------
def harvest_bandgap() -> None:
    csv_path = _ensure_csv()
    df = pd.read_csv(csv_path, low_memory=False)

    # -- normalise value to eV --------------------------------------------------
    ev = df["Value"].map(_parse_value)
    is_mev = df["Raw_unit"].astype(str).str.contains("meV", case=False, na=False)
    ev = ev.where(~is_mev, ev / 1000.0)
    cls = ev.map(_bandgap_class)

    nid = df["Name"].map(_norm)
    name_txt = df["Name"].astype(str).str.strip()
    doi = df["DOI"].map(lambda d: "" if pd.isna(d) else str(d).strip())

    # triple key -> (head_text, head_type, tail_text, tail_type, provenance, doi)
    triples: dict[tuple, tuple] = {}

    def _add(idx, head_id, head_text, rel, tail_id, tail_text, tail_type):
        key = (head_id, rel, tail_id)
        if key not in triples:  # keep the first raw row that produced this edge
            triples[key] = (
                head_text, "Material", tail_text, tail_type,
                f"{SOURCE_DOMAIN}#{idx}", doi.iloc[idx],
            )

    # -- has_band_gap -----------------------------------------------------------
    for idx in np.where(cls.notna().values & nid.astype(bool).values & (nid != "nan").values)[0]:
        c = cls.iloc[idx]
        _add(idx, f"mat:{nid.iloc[idx]}", name_txt.iloc[idx],
             "has_band_gap", f"bandgap_class:{c}", c, "bandgap_class")

    # -- has_constituent_element (from parsed Composition dict) -----------------
    for idx in np.where(nid.astype(bool).values & (nid != "nan").values)[0]:
        try:
            comp = ast.literal_eval(str(df["Composition"].iloc[idx]))
        except Exception:
            continue
        if not isinstance(comp, dict):
            continue
        for el in comp:
            el = str(el).strip()
            if el not in _PERIODIC:
                continue
            _add(idx, f"mat:{nid.iloc[idx]}", name_txt.iloc[idx],
                 "has_constituent_element", f"elem:{el.lower()}", el, "Element")

    # -- measured_at_temperature ------------------------------------------------
    tval = pd.to_numeric(df["Temperature_raw_value"], errors="coerce")
    for idx in np.where(tval.notna().values & nid.astype(bool).values & (nid != "nan").values)[0]:
        tc = _temp_class(tval.iloc[idx], df["Temperature_raw_unit"].iloc[idx])
        if tc is None:
            continue
        _add(idx, f"mat:{nid.iloc[idx]}", name_txt.iloc[idx],
             "measured_at_temperature", f"temperaturerange:{tc}", tc, "TemperatureRange")

    # -- assemble DataFrame -----------------------------------------------------
    rows = []
    for (head_id, rel, tail_id), (h_txt, h_type, t_txt, t_type, prov, d) in triples.items():
        rows.append(dict(
            head_id=head_id, relation_id=rel, tail_id=tail_id,
            head_text=h_txt, relation_text=_RELATIONS[rel], tail_text=t_txt,
            head_type=h_type, tail_type=t_type,
            source_domain=SOURCE_DOMAIN, provenance=prov, year="", doi=d,
        ))
    out = pd.DataFrame(rows, columns=[
        "head_id", "relation_id", "tail_id", "head_text", "relation_text",
        "tail_text", "head_type", "tail_type", "source_domain", "provenance",
        "year", "doi",
    ])
    assert len(out) > 0, "no triples built — did the CSV schema change?"

    # -- entities.tsv -----------------------------------------------------------
    heads = out[["head_id", "head_text", "head_type"]].rename(
        columns={"head_id": "id", "head_text": "text", "head_type": "type"})
    tails = out[["tail_id", "tail_text", "tail_type"]].rename(
        columns={"tail_id": "id", "tail_text": "text", "tail_type": "type"})
    ents = pd.concat([heads, tails]).drop_duplicates("id").reset_index(drop=True)

    rels = pd.DataFrame(
        [(r, t) for r, t in _RELATIONS.items()
         if r in set(out["relation_id"])],
        columns=["relation_id", "relation_text"])

    # -- write ------------------------------------------------------------------
    os.makedirs(PROC, exist_ok=True)
    out.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    ents.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    rels.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)

    # -- report -----------------------------------------------------------------
    doi_n = out["doi"].str.len().gt(0).sum()
    print(f"[bandgap] triples={len(out)} entities={len(ents)} relations={len(rels)}")
    print(f"  by relation: {out['relation_id'].value_counts().to_dict()}")
    print(f"  entity types: {ents['type'].value_counts().to_dict()}")
    print(f"  doi coverage: {doi_n}/{len(out)} ({100*doi_n/len(out):.0f}%)  year: 0% (no year column)")


if __name__ == "__main__":
    harvest_bandgap()
