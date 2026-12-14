"""Phase-0 harvester — SOMAS aqueous-solubility KG (id="somas").

Source
------
SOMAS — "A platform for data-driven predictive modeling of small molecule
solubility", figshare article 14552697, file `datasetv2.csv` (v2 of the dataset,
11,692 compounds).  Each row pairs a MEASURED aqueous solubility (mg/L) at a
stated temperature with DFT-computed electronic descriptors and cheminformatic
descriptors for the same molecule.

Licence (verified 2026-07-18 via `GET https://api.figshare.com/v2/articles/14552697`,
field `license`):

    {"value": 1, "name": "CC BY 4.0",
     "url": "https://creativecommons.org/licenses/by/4.0/"}

KG design
---------
Molecules are keyed by Standard InChIKey (`mol:<inchikey>`) — deliberately the
SAME namespace RedDB uses, so the experimental-solubility layer here is joinable
onto RedDB's computed redox layer on molecular identity.

Solubility measurements are REIFIED (harvest conventions §4): the reported solubility depends on
temperature (268–469 K in this dataset, 67 distinct values) and on which curated
source group the datum came from, so the value must not be hung directly off the
molecule:

    (Molecule)-[has_measurement]->(Measurement)
    (Measurement)-[measures_property]->(Class)     aqueous solubility
    (Measurement)-[at_temperature]->(Bin)          temperature bin
    (Measurement)-[has_value_bin]->(Bin)           solubility decade
    (Measurement)-[in_data_group]->(Class)         SOMAS curation group G1..G6

Unconditional molecular descriptors stay as plain triples:

    (Molecule)-[contains_element]->(Element)                bridging to materials KGs
    (Molecule)-[has_homo_energy|has_lumo_energy|has_homo_lumo_gap|has_dipole_moment
               |has_molar_mass|has_logp|has_polar_surface_area
               |has_solvation_energy|has_molecular_volume]->(Bin)

Binning
-------
* solubility  — PHYSICAL DECADES of mg/L (<0.1, 0.1–1, 1–10, ... , >10^5), because
  aqueous solubility spans 8 orders of magnitude here and decades are how the
  field reads it.  Reported zeros (below detection) go to the lowest bin.
* temperature — physically meaningful ranges around ambient
  (<288, 288–296, 296–300, 300–310, 310–340, >340 K); 75 % of the data sits at
  298.15 K, so equal-count quantiles would be degenerate.
* all other continuous descriptors — quintiles of this KG's own distribution.

Element parsing
---------------
rdkit is not a dependency of this repo, so elements are tokenised from the SMILES
with an explicit scanner (bracket atoms + the organic subset B/C/N/O/S/P/F/Cl/Br/I
and their aromatic lowercase forms).  Implicit hydrogens are NOT emitted — they
are not written in SMILES and would be a guess.

Provenance / year / doi
-----------------------
provenance = "somas#<row index>".  `year` is parsed from the free-text
`Experiment Reference` field (e.g. "HORVATH.AL (1982)"), which is the year of the
original solubility measurement; rows whose reference carries no year are left
null.  No per-row DOI exists in the source, so doi = "".

Run:
    python -m data_pipeline.harvest_somas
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

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
PROC = os.path.join(DATA_ROOT, "processed")
RAW = os.path.join(DATA_ROOT, "raw")

_KG = "somas"
_RAW_DIR = os.path.join(RAW, _KG)
_CSV = os.path.join(_RAW_DIR, "datasetv2.csv")
_OUT_DIR = os.path.join(PROC, _KG)
_URL = "https://ndownloader.figshare.com/files/44817652"  # datasetv2.csv

COLUMNS = ["head_id", "relation_id", "tail_id",
           "head_text", "relation_text", "tail_text",
           "head_type", "tail_type", "source_domain", "provenance", "year", "doi"]


def download() -> None:
    os.makedirs(_RAW_DIR, exist_ok=True)
    if os.path.exists(_CSV) and os.path.getsize(_CSV) > 1_000_000:
        return
    if requests is None:
        raise RuntimeError("requests unavailable and datasetv2.csv not cached")
    r = requests.get(_URL, timeout=600)
    r.raise_for_status()
    with open(_CSV, "wb") as f:
        f.write(r.content)


# ---------------------------------------------------------------------------
# Binning helpers
# ---------------------------------------------------------------------------

def _sig(x: float) -> str:
    if x == 0:
        return "0"
    a = abs(x)
    d = 2 if a >= 10 else (3 if a >= 1 else 4)
    return f"{x:.{d}g}".replace("+", "").replace("e0", "e")


def _slug(s) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(s).lower().replace("-", "neg")).strip("_")


def _edge_bins(v: pd.Series, edges, labels, prop: str, unit: str):
    """Bin with EXPLICIT physical edges; `labels` are the human-readable ranges."""
    idx = pd.cut(pd.to_numeric(v, errors="coerce"), bins=edges, labels=False,
                 include_lowest=True, right=False)
    uslug = re.sub(r"[^a-z0-9]+", "_", unit.lower()).strip("_")
    ids, texts = [], []
    for i in idx:
        if pd.isna(i):
            ids.append(None); texts.append(None); continue
        lo, hi = labels[int(i)]
        ids.append(f"bin:{prop}_{_slug(lo)}_{_slug(hi)}_{uslug}")
        texts.append(f"{prop.replace('_', ' ')} {lo} to {hi} {unit}")
    return ids, texts


def quantile_bins(series: pd.Series, prop: str, unit: str, n: int = 5):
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


# solubility: physical decades in mg/L
_SOL_EDGES = [-np.inf, 0.1, 1, 10, 1e2, 1e3, 1e4, 1e5, np.inf]
_SOL_LABELS = [("0", "0.1"), ("0.1", "1"), ("1", "10"), ("10", "100"),
               ("100", "1e3"), ("1e3", "1e4"), ("1e4", "1e5"), ("1e5", "max")]
# temperature: ranges around ambient
_T_EDGES = [-np.inf, 288, 296, 300, 310, 340, np.inf]
_T_LABELS = [("min", "288"), ("288", "296"), ("296", "300"),
             ("300", "310"), ("310", "340"), ("340", "max")]

# (column, relation_id, relation_text, bin property, unit)
_DESC = [
    ("HOMO", "has_homo_energy", "has homo energy", "homo_energy", "eV"),
    ("LUMO", "has_lumo_energy", "has lumo energy", "lumo_energy", "eV"),
    ("gap", "has_homo_lumo_gap", "has homo lumo gap", "homo_lumo_gap", "eV"),
    ("Dipole Moment", "has_dipole_moment", "has dipole moment", "dipole_moment", "D"),
    ("Molar Mass", "has_molar_mass", "has molar mass", "molar_mass", "g/mol"),
    ("Cal logP", "has_logp", "has logp", "logp", "log P"),
    ("TPSA", "has_polar_surface_area", "has polar surface area",
     "polar_surface_area", "A2"),
    ("Solvation Energy", "has_solvation_energy", "has solvation energy",
     "solvation_energy", "kcal/mol"),
    ("Molecular Volume", "has_molecular_volume", "has molecular volume",
     "molecular_volume", "A3"),
]

# ---------------------------------------------------------------------------
# SMILES -> element symbols (no rdkit in this venv)
# ---------------------------------------------------------------------------
_ORGANIC2 = {"Cl", "Br"}
_ORGANIC1 = set("BCNOSPFI")
_AROM = {"b": "B", "c": "C", "n": "N", "o": "O", "s": "S", "p": "P"}
_BRACKET = re.compile(r"\[(\d*)([A-Za-z][a-z]?)")


def smiles_elements(smi: str) -> list[str]:
    out, i, n = [], 0, len(smi)
    while i < n:
        ch = smi[i]
        if ch == "[":
            m = _BRACKET.match(smi, i)
            if m:
                sym = m.group(2)
                sym = _AROM.get(sym, sym if sym[0].isupper() else sym.capitalize())
                if sym != "H":
                    out.append(sym)
                j = smi.find("]", i)
                i = (j + 1) if j > 0 else i + 1
                continue
            i += 1
            continue
        if smi[i:i + 2] in _ORGANIC2:
            out.append(smi[i:i + 2]); i += 2; continue
        if ch in _ORGANIC1:
            out.append(ch); i += 1; continue
        if ch in _AROM:
            out.append(_AROM[ch]); i += 1; continue
        i += 1
    seen, uniq = set(), []
    for e in out:
        if e not in seen:
            seen.add(e); uniq.append(e)
    return uniq


# `Experiment Reference` is free text in several house styles:
#   "HORVATH.AL (1982)" · "WAUCHOPE.RD ET AL. (1991A)" · a full citation with a
#   bare year · or a bare database name ("OChem", "EPA") with no year at all.
# Prefer a parenthesised year, else the first plausible 4-digit year in the
# string; database-name-only references stay null rather than being guessed.
_YEAR_PAREN = re.compile(r"\((1[89]\d{2}|20[0-2]\d)[A-Za-z]?\)")
_YEAR_ANY = re.compile(r"(?<!\d)(1[89]\d{2}|20[0-2]\d)(?!\d)")


def _year(ref: str):
    m = _YEAR_PAREN.search(ref) or _YEAR_ANY.search(ref)
    return int(m.group(1)) if m else None


def parse() -> pd.DataFrame:
    s = pd.read_csv(_CSV)

    sol_ids, sol_texts = _edge_bins(s["Experimental Solubility in Water"],
                                    _SOL_EDGES, _SOL_LABELS, "aqueous_solubility", "mg/L")
    t_ids, t_texts = _edge_bins(s["Temperature"], _T_EDGES, _T_LABELS, "temperature", "K")
    desc = {rid: (rtext,) + quantile_bins(s[col], prop, unit)
            for col, rid, rtext, prop, unit in _DESC}

    rows: list[tuple] = []

    def emit(hid, htext, rid, rtext, tid, ttext, htype, ttype, prov, yr):
        rows.append((hid, rid, tid, htext, rtext, ttext, htype, ttype, _KG, prov, yr, ""))

    keys = s["Standard InChIKey"].astype(str).values
    names = s["Name"].astype(str).values
    smis = s["SMILES"].astype(str).values
    refs = s["Experiment Reference"].astype(str).values
    groups = s["Datagroup"].astype(str).values

    for n in range(len(s)):
        key = keys[n]
        hid = f"mol:{key.lower()}"
        htext = names[n] if names[n] and names[n] != "nan" else smis[n]
        prov = f"somas#{n}"
        yr = _year(refs[n])

        for e in smiles_elements(smis[n]):
            emit(hid, htext, "contains_element", "contains element",
                 f"elem:{e.lower()}", e, "Molecule", "Element", prov, yr)

        for rid, (rtext, ids, texts) in desc.items():
            if ids[n] is None:
                continue
            emit(hid, htext, rid, rtext, ids[n], texts[n], "Molecule", "Bin", prov, yr)

        # reified solubility measurement
        if sol_ids[n] is not None:
            mid = f"meas:somas_solubility_{n}"
            mtext = f"SOMAS aqueous solubility measurement {n}"
            emit(hid, htext, "has_measurement", "has measurement",
                 mid, mtext, "Molecule", "Measurement", prov, yr)
            emit(mid, mtext, "measures_property", "measures property",
                 "class:aqueous_solubility", "aqueous solubility",
                 "Measurement", "Class", prov, yr)
            emit(mid, mtext, "has_value_bin", "has value bin",
                 sol_ids[n], sol_texts[n], "Measurement", "Bin", prov, yr)
            if t_ids[n] is not None:
                emit(mid, mtext, "at_temperature", "at temperature",
                     t_ids[n], t_texts[n], "Measurement", "Bin", prov, yr)
            g = groups[n]
            if g and g != "nan":
                emit(mid, mtext, "in_data_group", "in data group",
                     f"class:somas_group_{g.lower()}", f"SOMAS curation group {g}",
                     "Measurement", "Class", prov, yr)

    out = pd.DataFrame(rows, columns=COLUMNS)
    out["year"] = out["year"].astype("Int64")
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


def harvest_somas() -> None:
    download()
    df = parse()
    assert len(df) > 0
    ent, rel = _write(df)
    yr = df["year"].notna().mean()
    print(f"[somas] triples={len(df):,}  entities={len(ent):,}  relations={len(rel)}"
          f"  year coverage {100*yr:.0f}%")
    print(df["relation_id"].value_counts().to_string())


if __name__ == "__main__":
    harvest_somas()
